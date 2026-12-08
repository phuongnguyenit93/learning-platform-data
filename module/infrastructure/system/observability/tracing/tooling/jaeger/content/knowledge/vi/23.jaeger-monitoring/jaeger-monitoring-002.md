# Cấu hình telemetry nội bộ cho metric, log và trace

## Mục tiêu và bối cảnh

Jaeger v2 vừa tiếp nhận và lưu trace của ứng dụng, vừa cần tự quan sát hoạt động của chính nó. Khi receiver từ chối span, exporter ghi storage thất bại, Query service chậm hoặc process bị quá tải, người vận hành cần telemetry của Jaeger để tìm ra lớp gây lỗi. Nếu chỉ theo dõi trace ứng dụng, có thể không nhìn thấy tình trạng bên trong collector, query service hoặc storage exporter.

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Vì vậy, cấu hình telemetry nội bộ nằm trong phần `service.telemetry` của cấu hình Collector-style. Ba tín hiệu có vai trò khác nhau:

- **Metrics:** số span nhận/gửi/từ chối, queue, lỗi export, tài nguyên process và thời gian request.
- **Logs:** sự kiện khởi động/dừng, lỗi cấu hình, lỗi component, dữ liệu bị drop và lỗi kết nối backend.
- **Traces:** các span được tạo khi một số thành phần Jaeger xử lý request của chính chúng; khả năng tự tracing của Collector vẫn là tính năng experimental.

Telemetry nội bộ giúp trả lời câu hỏi “Jaeger đang gặp vấn đề gì?”. Nó khác với trace, metric và log nghiệp vụ mà ứng dụng gửi đến Jaeger. Cũng cần phân biệt internal metrics endpoint của Jaeger với endpoint Prometheus exporter do SpanMetrics Connector tạo ra từ trace ứng dụng.

Bài học này thuộc chương **Giám sát Jaeger** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là cấu hình metrics, logs và traces nội bộ; gắn resource attributes để nhận diện instance/môi trường; xuất metrics cho Prometheus hoặc OTLP; tập trung log; hiểu giới hạn của self-tracing; và chẩn đoán khi một tín hiệu không xuất hiện.

## Phân biệt telemetry nội bộ và telemetry của ứng dụng

| Loại dữ liệu | Nguồn phát | Ví dụ | Nơi cấu hình |
|---|---|---|---|
| Internal metrics | Jaeger/Collector process và component | Receiver accepted/refused spans, exporter send failures, process memory | `service.telemetry.metrics` |
| Internal logs | Jaeger/Collector process và component | Startup, shutdown, lỗi pipeline, lỗi storage exporter | `service.telemetry.logs` |
| Internal traces | Một số request nội bộ của Jaeger/Collector | Query service xử lý request; Collector internal tracing nếu bật | `service.telemetry.traces` và cơ chế self-tracing của Jaeger |
| Application traces | Ứng dụng instrument bằng OpenTelemetry | HTTP server span, database span, Kafka producer/consumer span | Receiver và `service.pipelines.traces` |
| Application metrics | Ứng dụng hoặc SpanMetrics Connector | Request rate, error rate, duration histogram | `service.pipelines.metrics` hoặc metrics backend |
| Application logs | Ứng dụng | Business event, exception, audit log | Log pipeline/backend riêng; Jaeger không phải log storage mặc định |

Không đưa nhầm `service.telemetry` vào traces pipeline. `service.telemetry` cấu hình tín hiệu do chính Jaeger/Collector phát; `service.pipelines` cấu hình dữ liệu telemetry mà Jaeger nhận từ bên ngoài và xử lý.

## Cấu hình resource attributes chung

Internal telemetry tự gắn một số resource attributes như `service.name`, `service.version` và `service.instance.id`. Có thể bổ sung thông tin để phân biệt deployment, môi trường hoặc vùng:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
      service.namespace: observability
      cloud.region: ap-southeast-1
```

Các giá trị này giúp Prometheus labels, log attributes và internal spans nhận diện đúng thành phần. Nếu chạy nhiều Jaeger role, có thể đặt tên rõ theo role, ví dụ `jaeger-collector`, `jaeger-query` hoặc `jaeger-ingester`, miễn là nhất quán với dashboard và alert.

Không dùng `service.name` của Jaeger giống tên service ứng dụng. Nếu internal telemetry mang tên `checkout-service`, dashboard có thể nhầm hoạt động của Jaeger với hoạt động của ứng dụng. `service.instance.id` giúp phân biệt các replica; không xóa attribute này nếu cần điều tra một Pod cụ thể.

## Cấu hình internal metrics

### Prometheus pull endpoint

OpenTelemetry Collector mặc định cung cấp internal metrics bằng Prometheus interface trên port `8888`, thường bind loopback `127.0.0.1`. Trong container hoặc Kubernetes, Prometheus ở Pod/host khác không thể scrape loopback của Jaeger. Hãy cấu hình reader để bind vào interface mà Prometheus có thể truy cập:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
```

`level` điều khiển mức chi tiết của internal metrics:

| Level | Ý nghĩa |
|---|---|
| `none` | Không thu thập internal metrics. |
| `basic` | Các chỉ số cốt lõi về hoạt động của Collector. |
| `normal` | Mức mặc định, bổ sung các chỉ số vận hành thông dụng. |
| `detailed` | Mức chi tiết nhất, có thêm dimensions và views. |

`detailed` hữu ích khi điều tra receiver/exporter theo component, nhưng có thể tạo thêm series và cardinality. Nên bắt đầu với `normal`, bật `detailed` khi cần phân tích sâu hoặc khi đã biết dashboard cần những label nào.

Một số cấu hình Collector cũ dùng `service.telemetry.metrics.address: "0.0.0.0:8888"`. Từ OpenTelemetry Collector v0.123.0, trường `address` này bị bỏ qua; cấu hình mới dùng `metrics.readers` như ví dụ trên. Jaeger v2 được đóng gói cùng phiên bản Collector cụ thể, vì vậy khi dùng bản cũ hãy đối chiếu schema đi kèm bản phát hành, không trộn `address` và `readers` theo suy đoán.

### Prometheus scrape config

Ví dụ Prometheus scrape endpoint internal metrics của Jaeger:

```yaml
scrape_configs:
  - job_name: jaeger-internal
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - jaeger-collector.observability.svc.cluster.local:8888
```

Tên DNS phải khớp Service và namespace thực tế. Chỉ mở port `8888` trong mạng monitoring cần thiết; không publish endpoint này ra Internet. Nếu dùng Kubernetes ServiceMonitor/PodMonitor, cấu hình selector và port name theo chart/operator đang triển khai.

### Những internal metrics cần theo dõi

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver chấp nhận | Tăng đột biến có thể làm tăng áp lực xử lý/storage. |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối | Tăng liên tục có thể báo payload không hợp lệ, capacity hoặc backpressure. |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công | Nên tăng tương ứng với lượng span được xử lý và ghi. |
| `otelcol_exporter_send_failed_spans` | Số span exporter gửi thất bại | Tăng có thể do storage, network, timeout hoặc auth. |
| `otelcol_exporter_queue_size` | Số lượng dữ liệu đang chờ trong exporter queue | Tăng liên tục cho thấy exporter drain không kịp. |
| `otelcol_exporter_queue_capacity` | Dung lượng queue | Queue gần đầy làm tăng nguy cơ enqueue failure/backpressure. |
| `otelcol_process_uptime` | Thời gian process hoạt động | Reset bất ngờ có thể chỉ ra restart. |
| `otelcol_process_memory_rss` | Bộ nhớ resident của process | Tăng kéo dài có thể là memory pressure hoặc workload tăng. |

Tên metric, label và suffix phụ thuộc phiên bản Collector và Prometheus exporter. Ví dụ counter có thể có hậu tố `_total` nếu bật type suffix; metric có unit có thể thêm `_seconds`. Hãy kiểm tra endpoint thực tế trước khi viết PromQL, thay vì giả định mọi bản Jaeger đều xuất đúng một tên.

Ví dụ kiểm tra nhanh:

```bash
curl -sS http://jaeger-collector:8888/metrics \
  | grep -E 'otelcol_receiver_.*spans|otelcol_exporter_.*spans|otelcol_exporter_queue'
```

Đối chiếu receiver accepted/refused với exporter sent/failed trong cùng khoảng thời gian. Counter tích lũy cần được phân tích bằng `rate()` hoặc `increase()`, không so sánh trực tiếp giá trị tuyệt đối giữa các lần restart.

Ví dụ PromQL:

```promql
sum by (receiver) (rate(otelcol_receiver_accepted_spans[5m]))
```

```promql
sum by (exporter) (rate(otelcol_exporter_send_failed_spans[5m]))
```

```promql
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

Query cuối là tỷ lệ queue đang sử dụng, giả định metric có cùng kiểu/đơn vị và được scrape từ các instance Jaeger tương ứng. Với nhiều replica, cần cân nhắc grouping theo `service_instance_id` để không che một Pod bị đầy queue trong khi các Pod khác vẫn bình thường.

### Phân biệt internal metrics với SpanMetrics Connector

Hai endpoint có thể cùng được scrape bởi Prometheus nhưng phục vụ mục đích khác nhau:

| Port ví dụ | Nguồn | Dữ liệu |
|---:|---|---|
| `8888` | Jaeger/Collector internal telemetry | Sức khỏe process, receiver, processor, exporter, queue và component. |
| `8889` | Prometheus exporter nhận output từ SpanMetrics Connector | RED metrics được tạo từ span ứng dụng, như calls và duration histogram. |

Nếu Monitor của Jaeger không có RED metrics, scrape `8888` không thay thế được `8889`. Ngược lại, nếu muốn biết Jaeger exporter có đang gửi lỗi hay queue có bị đầy không, cần internal metrics chứ không chỉ SpanMetrics Connector.

## Cấu hình internal logs

### Log ra stderr/stdout

Mặc định Collector phát internal logs ra `stderr` với định dạng console/plain text. Trong production, nên dùng mức `info` hoặc `warn` và định dạng JSON để hệ thống log tập trung có thể parse:

```yaml
service:
  telemetry:
    logs:
      level: info
      encoding: json
      output_paths: [stderr]
      error_output_paths: [stderr]
      disable_caller: false
      disable_stacktrace: false
```

Các lựa chọn thường dùng:

- `level`: `debug`, `info`, `warn` hoặc `error`; không giữ debug ở production nếu không cần điều tra.
- `encoding`: `console` hoặc `json`.
- `output_paths`: nơi ghi log thông thường; trong container nên ưu tiên stdout/stderr để runtime thu thập.
- `error_output_paths`: nơi ghi lỗi của logger.
- `disable_caller`: tắt thông tin file/function tạo log nếu muốn giảm metadata.
- `disable_stacktrace`: tắt stack trace tự động; chỉ thay đổi khi hiểu tác động điều tra.
- `sampling`: cấu hình sampling log để hạn chế lượng log lặp lại ở hệ thống có volume lớn.

Không ghi log vào file trong filesystem ephemeral của container nếu chưa có volume và log rotation rõ ràng. Khi Kubernetes quản lý container logs, stdout/stderr thường được runtime chuyển đến node log collector.

### Chuyển internal logs qua OTLP

Nếu cần gửi internal logs đến một OpenTelemetry backend thay vì chỉ thu thập stderr, Collector hỗ trợ cấu hình log processor/exporter trong `service.telemetry.logs`:

```yaml
service:
  telemetry:
    logs:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

Đây là cấu hình internal telemetry logs, không phải `logs` pipeline nhận log ứng dụng. Endpoint cần hỗ trợ OTLP/HTTP protobuf và có TLS/auth phù hợp. Nếu backend yêu cầu token hoặc tenant header, dùng secret/config injection theo cơ chế exporter được phiên bản Collector hỗ trợ; không commit token vào YAML.

Nếu muốn đồng thời giữ log trên stderr và gửi qua OTLP, kiểm tra khả năng fan-out/output của schema Collector trong phiên bản đang chạy. Không giả định `output_paths` và `processors` tự động tạo hai nhánh độc lập nếu schema chỉ định một đường xuất. Hãy xác minh bằng cách gửi một sự kiện thử nghiệm và kiểm tra cả hai nơi nhận.

### Log sampling và mức log

`debug` có thể hữu ích khi cần xem chi tiết pipeline, nhưng cũng có thể tăng đáng kể lượng log và lộ metadata. Sampling log giúp giảm lặp, song có thể làm mất một số bản ghi lặp lại hữu ích để đếm chính xác. Vì vậy:

- Dùng `info`/`warn` làm baseline production.
- Bật `debug` trong thời gian điều tra có giới hạn.
- Không bật sampling quá mạnh cho log báo crash, cấu hình sai hoặc lỗi ghi dữ liệu.
- Đảm bảo log backend có retention và quyền truy cập phù hợp.
- Redact URL, credentials, payload hoặc attributes nhạy cảm trước khi xuất.

## Cấu hình internal traces

### Collector internal tracing

Collector không xuất internal traces mặc định. Có thể bật bằng `service.telemetry.traces`, nhưng đây là tính năng experimental; tên span và attributes có thể thay đổi giữa các phiên bản. Ví dụ gửi internal traces đến một OTLP/HTTP backend:

```yaml
service:
  telemetry:
    traces:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

Internal traces này giúp quan sát hoạt động bên trong Collector theo khả năng instrumentation của phiên bản/component. Không nên xây dashboard hoặc alert production phụ thuộc vào tên span/attribute experimental nếu chưa chấp nhận rủi ro thay đổi khi nâng cấp.

### Jaeger self-tracing

Jaeger có thể tạo trace cho một số hoạt động nội bộ, đáng chú ý là request đến Query service. Khi self-tracing được bật và trace được export vào một backend có thể truy vấn, service `jaeger` có thể xuất hiện trong danh sách service của Jaeger UI. Đây là instrumentation của một số thành phần Jaeger, không có nghĩa mọi goroutine, receiver hoặc storage operation đều đã được trace.

Có thể tắt Jaeger self-tracing bằng biến môi trường:

```bash
OTEL_TRACES_SAMPLER=always_off
```

Chỉ dùng cấu hình này khi muốn ngừng tạo self-traces. Nếu cần điều tra latency của Query service, hãy bảo đảm sampler và exporter được cấu hình phù hợp, đồng thời xác minh trace thực sự được gửi đến nơi lưu trữ. Không kết luận self-tracing hoạt động chỉ vì internal metrics hoặc logs đang có dữ liệu.

### Tránh vòng lặp và tải tự quan sát

Khi export internal traces, logs hoặc metrics đến một OpenTelemetry backend, hãy xác định rõ đích nhận và đường truyền:

- Ưu tiên một Collector/gateway monitoring riêng hoặc backend telemetry đã có.
- Không cấu hình exporter gửi tín hiệu trở lại cùng pipeline theo cách có thể quan sát chính request export của nó và tạo vòng lặp.
- Dùng endpoint, credentials và network policy riêng cho telemetry nội bộ.
- Giới hạn sampling, batch và timeout để self-observability không làm quá tải Jaeger.
- Theo dõi lỗi export internal telemetry; không để lỗi gửi telemetry che lấp lỗi nghiệp vụ chính.

Nếu internal traces được lưu trong chính Jaeger đang quan sát, kiểm tra kỹ đường export và đảm bảo việc nhận internal trace không tạo thêm một chuỗi self-tracing vô hạn. Trong hệ thống nhạy tải, một backend riêng giúp cô lập sự cố và giảm phụ thuộc vòng tròn.

## Cấu hình tổng hợp tham khảo

Ví dụ dưới đây bật internal metrics qua Prometheus pull, logs JSON ra stderr và Collector internal traces qua OTLP. Phần `receivers`, `processors`, `exporters`, `extensions` và `service.pipelines` của Jaeger cần được giữ theo cấu hình deployment thực tế; đoạn này chỉ minh họa phần `service.telemetry`:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
      service.namespace: observability
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
    logs:
      level: info
      encoding: json
      output_paths: [stderr]
      error_output_paths: [stderr]
    traces:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

Nếu không cần Collector internal traces, bỏ hẳn phần `traces` để tránh bật một tính năng experimental không cần thiết. Nếu chỉ cần internal metrics và logs, cấu hình đơn giản hơn sẽ giảm chi phí vận hành.

### Đẩy internal metrics qua OTLP thay vì Prometheus pull

Một lựa chọn khác là push metrics định kỳ qua OTLP:

```yaml
service:
  telemetry:
    metrics:
      readers:
        - periodic:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

Chọn pull khi Prometheus quản lý scrape target và cần kiểm tra trực tiếp endpoint. Chọn periodic OTLP khi tổ chức đã có gateway nhận telemetry tập trung hoặc môi trường không thuận tiện cho inbound scrape. Đảm bảo endpoint, TLS, authentication, timeout và retry phù hợp với topology.

## Triển khai trên Kubernetes

### Mở port internal metrics có kiểm soát

Nếu Prometheus scrape qua Pod IP hoặc Service, container cần bind `0.0.0.0:8888`. Có thể khai báo container port và Service port nội bộ:

```yaml
ports:
  - name: internal-metrics
    containerPort: 8888
    protocol: TCP
```

Không bắt buộc phải tạo Service riêng nếu Prometheus dùng PodMonitor/ServiceMonitor theo cách khác. Nếu tạo Service, chỉ cho phép traffic từ namespace/identity monitoring qua NetworkPolicy. Không công bố internal metrics qua Ingress công khai.

### Logs trong container

Giữ log trên stdout/stderr để Kubernetes runtime và node log agent thu thập. Tránh mount volume chỉ để ghi log nếu nền tảng đã có log pipeline. Đặt log level, JSON encoding và retention ở hệ thống log tập trung; không dùng debug lâu dài khi không cần.

### Internal traces

Nếu export internal traces qua OTLP, dùng endpoint DNS nội bộ của Collector/gateway, TLS và Secret riêng. Không nhúng token vào ConfigMap. Có thể dùng NetworkPolicy để chỉ cho phép Jaeger kết nối tới gateway telemetry cần thiết.

## Chẩn đoán khi thiếu một trong ba tín hiệu

### Không thấy internal metrics

1. Kiểm tra `service.telemetry.metrics.level` không phải `none`.
2. Xác nhận có pull reader Prometheus hoặc periodic OTLP reader.
3. Với pull, xác nhận endpoint bind `0.0.0.0:8888` nếu scrape từ ngoài Pod.
4. Gọi `/metrics` trực tiếp bằng `curl` từ mạng có quyền.
5. Kiểm tra Prometheus target health, DNS, NetworkPolicy và port mapping.
6. Xác nhận metric name/suffix đúng phiên bản Collector.
7. Kiểm tra cardinality/label filters nếu metric có trên endpoint nhưng không có trong dashboard.

### Không thấy internal logs

1. Kiểm tra process logs từ `kubectl logs` hoặc runtime log collector.
2. Xác nhận `output_paths` và `error_output_paths` trỏ tới stdout/stderr hợp lệ.
3. Kiểm tra log level; `error` sẽ loại bỏ thông tin `info` và `warn`.
4. Nếu dùng JSON, xác nhận log backend parse JSON đúng.
5. Nếu export OTLP, kiểm tra endpoint, TLS, auth và log processor exporter errors.
6. Kiểm tra sampling policy có loại log lặp lại hay không.

### Không thấy internal traces

1. Xác định đang tìm Collector internal traces hay Jaeger Query self-tracing.
2. Với Collector internal traces, xác nhận `service.telemetry.traces` đã cấu hình; nhớ đây là experimental.
3. Kiểm tra OTLP exporter endpoint và network/TLS/auth.
4. Xác nhận sampler không tắt trace; kiểm tra `OTEL_TRACES_SAMPLER` nếu đang dùng Jaeger self-tracing.
5. Kiểm tra backend đích có nhận trace và retention có giữ dữ liệu.
6. Mở trace backend và tìm service/instance tương ứng; không chỉ dựa vào service dropdown.

### Metrics có nhưng không phản ánh lỗi ghi trace

Kiểm tra `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`. Nếu accepted tăng nhưng sent không tăng tương ứng, xem exporter queue, storage connectivity, backend 429/5xx và retry. Nếu accepted không tăng, xem OTLP receiver, endpoint, authentication và ứng dụng gửi dữ liệu.

## Cảnh báo và dashboard đề xuất

| Nhóm | Tín hiệu | Câu hỏi vận hành |
|---|---|---|
| Process | Uptime, CPU, memory, goroutines nếu có | Jaeger có restart bất thường hoặc cạn tài nguyên không? |
| Receiver | Accepted/refused spans | Có đang nhận dữ liệu và có từ chối span không? |
| Processor | Incoming/outgoing/dropped items | Có processor drop hoặc saturation không? |
| Exporter | Sent/failed spans, queue size/capacity | Storage có nhận dữ liệu và exporter có bị backlog không? |
| Query | Request count, latency, errors | UI/API có truy vấn thành công không? |
| Logs | Error rate, panic/crash, config failures | Có lỗi khởi động, pipeline hoặc backend nào không? |
| Internal traces | Query request duration và error path nếu được instrument | Query service chậm ở đoạn nào? |

Các alert nên có cửa sổ thời gian và ngưỡng dựa trên baseline. Ví dụ, cảnh báo khi exporter send failure tăng liên tục, queue sử dụng gần đầy trong nhiều phút, receiver refused spans khác 0 kéo dài hoặc query error rate vượt SLO. Không alert chỉ vì một counter tích lũy khác 0 từ nhiều ngày trước.

## Bảo mật và cardinality

Internal telemetry có thể tiết lộ hostname, endpoint storage, service topology, lỗi backend và metadata của deployment. Vì vậy:

- Giới hạn port `8888` trong mạng monitoring.
- Không expose health/metrics endpoint công khai.
- Dùng TLS và authentication khi push telemetry qua mạng không tin cậy.
- Không gắn trace ID, request ID, user ID hoặc URL động thành metric label.
- Không ghi token, password hoặc payload nhạy cảm trong logs.
- Dùng resource attributes có cardinality thấp như environment, region, namespace và service instance.
- Áp dụng RBAC/retention cho hệ thống metrics/logs/traces nhận internal telemetry.

## Checklist triển khai

- [ ] `service.telemetry.resource` nhận diện đúng `service.name`, version, instance và environment.
- [ ] Internal metrics có reader phù hợp; Prometheus endpoint bind đúng interface/port.
- [ ] Prometheus scrape đúng port `8888`, không nhầm với SpanMetrics exporter `8889`.
- [ ] Metric level được chọn theo nhu cầu và cardinality.
- [ ] Logs có level phù hợp, JSON nếu cần parse tập trung và output path hợp lệ.
- [ ] Container runtime thu thập stdout/stderr và có retention.
- [ ] Collector internal traces chỉ bật khi cần, vì đây là tính năng experimental.
- [ ] Jaeger Query self-tracing được phân biệt với Collector internal tracing.
- [ ] OTLP exporter endpoint có TLS/auth và không tạo đường telemetry vòng lặp.
- [ ] Queue, receiver, exporter và query errors có dashboard/alert.
- [ ] Không có high-cardinality hoặc dữ liệu nhạy cảm trong labels/logs.
- [ ] Đã kiểm tra từng tín hiệu từ Jaeger đến backend nhận telemetry.

## Ghi nhớ

Jaeger v2 dùng `service.telemetry` để cấu hình telemetry của chính Jaeger/Collector. Internal metrics mặc định được expose qua Prometheus trên port `8888`, logs mặc định đi ra `stderr`; có thể cấu hình log level và JSON encoding. Collector internal traces không bật mặc định và hiện là tính năng experimental. Jaeger cũng có self-tracing cho một số hoạt động như request Query service; có thể tắt bằng `OTEL_TRACES_SAMPLER=always_off`.

Hãy phân biệt internal metrics `8888` với SpanMetrics Connector exporter `8889`, internal logs với log nghiệp vụ và internal traces với application traces. Gắn resource attributes rõ ràng, giới hạn endpoint trong mạng monitoring, tránh high-cardinality và không export telemetry theo cách tạo vòng lặp. Khi thiếu dữ liệu, kiểm tra riêng cấu hình, endpoint, scrape/export, sampler, TLS/auth và backend đích của từng signal.

## Tài liệu tham khảo

- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): metrics, logs, traces mà Jaeger phát về chính nó và ví dụ Prometheus scrape.
- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): phân biệt internal metrics endpoint với SpanMetrics Connector endpoint.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): cấu hình internal metrics, logs, traces, resource attributes và metric levels.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): cấu trúc `service`, `service.telemetry` và pipelines.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queue, retry và theo dõi tình trạng exporter.
