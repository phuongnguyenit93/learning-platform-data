# Health check thành công nhưng dữ liệu vẫn không được xử lý

Một endpoint health trả HTTP 200 chỉ chứng minh thành phần được kiểm tra đang phản hồi theo điều kiện health đã cấu hình. Điều đó không chứng minh traces, metrics hoặc logs đã đi hết đường từ ứng dụng Java/Spring Boot qua OpenTelemetry Collector tới backend. Ứng dụng có thể healthy nhưng Java Agent không tạo span; Collector có thể healthy nhưng receiver không nằm trong pipeline; processor có thể lọc dữ liệu; exporter có thể retry hoặc queue bị đầy; backend có thể nhận dữ liệu nhưng truy vấn không đúng tenant hoặc khoảng thời gian.

Khi gặp tình huống này, cần lần theo từng chặng và xác định **điểm cuối cùng có bằng chứng dữ liệu đã đi qua**. Không nên kết luận pipeline hoạt động chỉ từ health check, cũng không nên tăng queue hoặc restart Collector trước khi biết dữ liệu dừng ở đâu.

## Health check đang kiểm tra điều gì?

Trong một hệ thống OpenTelemetry thường có nhiều endpoint health khác nhau:

| Endpoint/tín hiệu | Điều nó xác nhận | Điều nó không tự xác nhận |
| --- | --- | --- |
| Spring Boot Actuator `/actuator/health` | Ứng dụng và các health indicator đã cấu hình đang đáp ứng. | Java Agent đã instrument đúng, SDK đã export hoặc Collector đã nhận telemetry. |
| Collector `health_check` extension | Collector health endpoint phản hồi theo cấu hình extension. | Mọi receiver, processor, exporter và backend đều xử lý thành công dữ liệu. |
| Kubernetes liveness probe | Container/process cần được giữ sống theo tiêu chí probe. | Telemetry được gửi và lưu ở backend. |
| Kubernetes readiness probe | Pod được xem là sẵn sàng nhận traffic theo tiêu chí probe. | Mọi pipeline telemetry hoặc mọi backend dependency đều khỏe. |
| OTLP success response | Receiver/pipeline đã xử lý lời gọi theo semantics của giao thức và implementation. | Dữ liệu đã được lưu bền vững, index xong và truy vấn được ở backend. |
| Backend health endpoint | Backend đáp ứng health check của chính nó. | Dữ liệu của service cụ thể đã được ingest vào đúng tenant/index. |

Health check thường được thiết kế nhẹ và nhanh để phục vụ orchestration. Nếu probe phải chờ toàn bộ backend telemetry mới trả healthy, một sự cố ở backend có thể khiến Kubernetes restart Collector liên tục, làm tình trạng mất dữ liệu nặng hơn. Vì vậy, process health, readiness và end-to-end telemetry delivery nên được quan sát bằng các tín hiệu riêng.

## Sơ đồ lần theo đường đi telemetry

```mermaid
flowchart LR
    A[Spring Boot request] --> B[Java Agent / SDK]
    B --> C[SDK processor and exporter]
    C --> D[Network / OTLP]
    D --> E[Collector receiver]
    E --> F[Collector processors]
    F --> G[Exporter queue and retry]
    G --> H[Backend ingest]
    H --> I[Query / dashboard]
    J[Health endpoint] -. process check only .-> E
```

Ở mỗi bước cần một bằng chứng tương ứng: span được tạo, exporter SDK gửi request, receiver accepted tăng, processor không drop ngoài ý muốn, exporter sent tăng, backend ingest tăng và cuối cùng dữ liệu truy vấn được. Health endpoint không thay thế các bằng chứng này.

## Bước 1: xác nhận ứng dụng thực sự tạo telemetry

Trước khi kiểm tra Collector, hãy xác nhận thao tác trong ứng dụng có chạy và instrumentation tạo dữ liệu.

Với traces:

- Kiểm tra Java Agent có được nạp vào đúng JVM qua `-javaagent` hay không.
- Kiểm tra startup log của agent để xác nhận phiên bản và exporter được khởi tạo.
- Xác nhận request đi qua framework/client được instrument hoặc có manual instrumentation.
- Kiểm tra sampler có loại trace hay không.
- Kiểm tra span đã kết thúc; span còn mở chưa được export như một span hoàn chỉnh.

Với metrics:

- Xác nhận instrument thực sự được cập nhật.
- Kiểm tra MeterProvider, MetricReader và export interval.
- Kiểm tra aggregation, temporality và cardinality limit.
- Nếu dùng Micrometer, xác định metrics đang đi qua OTel bridge hay Prometheus scrape riêng.

Với logs:

- Xác nhận Logback/Log4j appender hoặc OpenTelemetry Logs bridge đã được cấu hình.
- Kiểm tra severity, filter và logger level.
- Xác nhận log record có được gửi qua OTLP hay chỉ ghi vào stdout/file.

Ví dụ cấu hình Java Agent gửi OTLP/gRPC tới Collector:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Nếu dùng OTLP/HTTP protobuf, protocol và endpoint cần khớp với receiver HTTP; không dùng cổng gRPC 4317 cho HTTP. Khi đặt endpoint chung, Java Agent tự tạo đường dẫn signal theo cấu hình exporter. Khi đặt endpoint riêng cho signal, kiểm tra đường dẫn như `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` theo exporter đang dùng.

Đừng giả định Actuator `UP` có nghĩa Java Agent đã hoạt động. Ứng dụng vẫn có thể phục vụ request bình thường khi agent không được nạp hoặc exporter không kết nối được.

## Bước 2: xác minh SDK exporter và đường mạng

Nếu SDK đã tạo telemetry nhưng Collector không nhận, kiểm tra chặng từ JVM tới OTLP receiver:

1. Endpoint và port có đúng không?
2. Protocol có khớp giữa client và receiver không?
3. DNS/service discovery có trỏ tới Collector dự kiến không?
4. NetworkPolicy, firewall hoặc service mesh có chặn kết nối không?
5. TLS certificate, CA, hostname/SAN và mTLS có khớp không?
6. Authentication header/token có hợp lệ không?
7. Timeout và retry có làm request thất bại hoặc kéo dài không?

Các lỗi thường gặp gồm gRPC client gửi tới cổng HTTP, HTTP exporter gửi tới receiver chỉ bật gRPC, endpoint trỏ nhầm namespace, chứng chỉ hết hạn, token sai hoặc NetworkPolicy chỉ cho phép một số pod.

Đối với OTLP/HTTP, xác minh cả path theo signal. Đối với OTLP/gRPC, xác minh receiver có bật protocol gRPC và client dùng đúng endpoint. Kiểm tra log exporter phía JVM để phân biệt DNS/TLS/authentication với lỗi Collector xử lý request.

## Bước 3: xác nhận receiver được bật trong pipeline

Khai báo receiver trong mục `receivers` chưa đủ để nó hoạt động. Receiver phải được tham chiếu trong `service.pipelines` của đúng signal. Ví dụ cấu hình cơ bản:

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
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

Ví dụ dùng `debug` exporter để kiểm tra dữ liệu trong môi trường test. Trong production, thay bằng exporter tới backend và bảo vệ endpoint bằng TLS/authentication/network policy. Nếu ứng dụng gửi logs nhưng pipeline logs không khai báo OTLP receiver, logs sẽ không đi theo pipeline traces hoặc metrics một cách tự động.

Kiểm tra chính xác signal và component ID. Pipeline `traces` cần receiver hỗ trợ traces; pipeline `metrics` cần receiver hỗ trợ metrics; pipeline `logs` cần receiver hỗ trợ logs. Một receiver có thể hỗ trợ nhiều signal, nhưng mỗi signal vẫn phải được khai báo trong pipeline tương ứng.

## Bước 4: đọc receiver accepted và refused

Collector internal telemetry giúp biết dữ liệu đã tới receiver hay chưa. Các metric thường gặp gồm:

| Metric | Ý nghĩa |
| --- | --- |
| `otelcol_receiver_accepted_spans` | Số spans receiver chấp nhận. |
| `otelcol_receiver_refused_spans` | Số spans receiver từ chối. |
| `otelcol_receiver_accepted_metric_points` | Số metric data points được chấp nhận. |
| `otelcol_receiver_refused_metric_points` | Số metric data points bị từ chối. |
| `otelcol_receiver_accepted_log_records` | Số log records được chấp nhận. |
| `otelcol_receiver_refused_log_records` | Số log records bị từ chối. |

Tên metric, suffix và labels có thể thay đổi theo Collector version/distribution. Hãy kiểm tra internal telemetry thực tế của binary đang chạy trước khi tạo dashboard hoặc alert.

Diễn giải cơ bản:

- **Accepted không tăng:** dữ liệu chưa đến receiver/pipeline được theo dõi, sai endpoint, sai signal hoặc đang scrape nhầm Collector instance.
- **Refused tăng:** receiver không chấp nhận dữ liệu; kiểm tra authentication, protocol, payload, rate limit, memory pressure và receiver logs.
- **Accepted tăng:** dữ liệu đã qua bước receiver theo semantics của implementation; tiếp tục kiểm tra processors và exporters.

Không so sánh counter tuyệt đối giữa hai lần scrape nếu Collector đã restart. Dùng `rate()` hoặc `increase()` theo cửa sổ thời gian và lọc đúng receiver, signal, service/instance labels.

## Bước 5: kiểm tra processor có loại dữ liệu không

Collector có thể healthy và receiver accepted vẫn tăng trong khi dữ liệu không tới exporter vì processor lọc hoặc drop có chủ đích/ngoài ý muốn.

Các nguyên nhân thường gặp:

- `filter` loại span/log record theo điều kiện không khớp dữ liệu thực tế.
- `tail_sampling` không giữ trace theo policy hoặc trace đến muộn sau `decision_wait`.
- `memory_limiter` từ chối dữ liệu khi Collector vượt soft limit.
- `transform` đổi attribute hoặc body khiến truy vấn backend không còn khớp.
- Routing processor/connector chuyển dữ liệu sang pipeline hoặc exporter khác.
- Batch hoặc processor stateful đang chờ đủ dữ liệu để flush/ra quyết định.
- Processor chỉ được khai báo nhưng không nằm trong pipeline, hoặc thứ tự processor khác với dự kiến.

Đọc cấu hình pipeline theo đúng thứ tự:

```text
receiver -> memory_limiter -> filter/transform/sampling -> batch -> exporter
```

Processor chạy theo thứ tự khai báo. `memory_limiter` thường nên đứng sớm; filter và sampling cần được kiểm tra điều kiện; batch thường đặt gần exporter. Nếu có connector, xác minh connector là exporter của pipeline nguồn và receiver của pipeline đích.

Khi nghi ngờ filter, tạm thời thử trong staging bằng pipeline tối giản chỉ gồm receiver và debug exporter. Nếu dữ liệu xuất hiện ở debug exporter, thêm lại từng processor để tìm thành phần làm thay đổi hoặc loại dữ liệu. Không vô hiệu hóa filter bảo mật trong production chỉ để kiểm tra.

## Bước 6: kiểm tra exporter, queue và retry

Nếu receiver accepted tăng nhưng backend không có dữ liệu, kiểm tra exporter:

- Exporter có nằm trong pipeline đúng signal không?
- Endpoint backend, port, protocol và tenant có chính xác không?
- TLS/authentication có thành công không?
- Exporter có retry lỗi transient hoặc bị rate limit không?
- Sending queue có tăng liên tục hoặc gần capacity không?
- Queue có enqueue failure hoặc exporter send failure không?
- Persistent storage có đầy, lỗi quyền hoặc không mount đúng không?

Các internal metrics thường dùng gồm `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_queue_size` và `otelcol_exporter_queue_capacity`; metrics tương ứng cho metrics/logs có thể có tên khác. Xác minh tên và sự hiện diện theo phiên bản.

Nếu queue tăng, backend có thể chậm hoặc không sẵn sàng. Nếu send failures tăng, đọc exporter logs để phân biệt 401/403, 429/503, DNS, TLS, timeout và payload error. Queue lớn hơn không sửa được credential sai hoặc endpoint sai; nó chỉ trì hoãn thời điểm queue đầy.

## Bước 7: xác minh backend ingest và truy vấn

Ngay cả khi exporter báo gửi thành công, cần xác minh dữ liệu có thể truy vấn ở backend. Kiểm tra:

- Tenant, project, namespace hoặc datasource đang truy vấn.
- Khoảng thời gian và timezone của query.
- `service.name`, environment và resource attributes thực tế.
- Retention, indexing delay, ingest quota và rejected records.
- Sampling hoặc transform ở backend sau khi nhận dữ liệu.
- Quyền truy cập của user đang xem dashboard.

Dùng một marker canary duy nhất, không chứa dữ liệu nhạy cảm, ví dụ attribute `deployment.environment.name=staging` hoặc một tên span thử nghiệm có quy ước. Gửi request canary rồi tìm theo service, thời điểm và marker ở backend. Nếu backend có ingest counter nhưng query không thấy dữ liệu, điều tra index/tenant/retention/query trước khi thay cấu hình Collector.

## Ví dụ cấu hình health check riêng với telemetry pipeline

Collector có thể bật health endpoint và các pipeline OTLP độc lập:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch: {}

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Health endpoint ở cổng 13133 và OTLP receiver ở cổng 4317 phục vụ hai mục đích khác nhau. `insecure: true` chỉ dùng cho mạng test; production cần TLS và authentication phù hợp. Nếu health endpoint trả 200 nhưng exporter backend lỗi, process vẫn có thể healthy trong khi telemetry không được giao tới đích.

Không expose health/debug endpoint ra public network. Trong Kubernetes, chọn bind address và probe path theo topology cluster; health endpoint không nên trở thành một đường quản trị mở rộng.

## Kubernetes liveness và readiness

Liveness và readiness có mục đích khác nhau:

- Liveness xác định process có cần restart hay không. Nếu dùng kiểm tra backend làm liveness, outage backend có thể gây restart loop không cần thiết.
- Readiness xác định pod có nên nhận traffic theo tiêu chí đã chọn hay không. Có thể kiểm tra receiver đã khởi tạo, nhưng không nên mặc định readiness đồng nghĩa backend ingest thành công.
- Startup probe cho ứng dụng/Collector khởi động chậm, tránh liveness can thiệp quá sớm.

Ví dụ fragment probe:

```yaml
livenessProbe:
  httpGet:
    path: /
    port: 13133
  initialDelaySeconds: 10
  periodSeconds: 10
readinessProbe:
  httpGet:
    path: /
    port: 13133
  initialDelaySeconds: 5
  periodSeconds: 5
```

Đây là ví dụ cơ bản; endpoint và hành vi response phụ thuộc health extension/version. Nếu cần readiness phản ánh trạng thái pipeline, phải cấu hình cơ chế hỗ trợ rõ ràng ở phiên bản đang dùng và thử nghiệm outage. Không tự thêm logic khiến Collector bị restart liên tục chỉ vì backend tạm thời không sẵn sàng.

## Dùng debug exporter để khoanh vùng

Trong staging, có thể tạm thêm debug exporter vào pipeline để xác nhận dữ liệu sau processors:

```yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug, otlp/backend]
```

Nếu debug exporter thấy spans nhưng backend không có, vấn đề nằm ở exporter/backend hoặc bước sau. Nếu receiver accepted tăng nhưng debug exporter không thấy dữ liệu, kiểm tra processor, pipeline reference và batch flush. `verbosity: detailed` có thể in attributes nhạy cảm; chỉ dùng dữ liệu giả lập trong staging và tắt sau khi kiểm tra.

Không để debug exporter chi tiết hoạt động lâu dài trong production. Việc in toàn bộ telemetry có thể làm tăng CPU/I/O, tạo log volume lớn và làm lộ PII, SQL, URL hoặc token bị ghi nhầm trong attributes.

## Canary để kiểm tra end-to-end

Một canary telemetry là record thử nghiệm được tạo định kỳ và truy vấn ở backend. Nó giúp xác nhận toàn tuyến độc lập với process health:

1. Một job hoặc endpoint test phát một span/log/metric có marker không nhạy cảm.
2. SDK export tới Collector theo cấu hình production tương tự.
3. Collector receiver accepted tăng.
4. Pipeline xử lý và exporter gửi record.
5. Backend ingest và cho phép query marker trong thời gian mục tiêu.
6. Monitoring cảnh báo nếu canary không xuất hiện sau một cửa sổ xác định.

Canary cần tránh tạo volume lớn hoặc cardinality không giới hạn. Dùng service/marker cố định và trace riêng cho từng lần chạy nếu cần. Nếu canary thất bại, kết hợp health check, receiver/exporter metrics và logs để xác định hop bị lỗi.

## Bảng chẩn đoán nhanh

| Triệu chứng | Bằng chứng tiếp theo cần xem | Nguyên nhân thường gặp |
| --- | --- | --- |
| Actuator UP, không có spans | Java Agent startup log, sampler, server span thử nghiệm | Agent không nạp, instrumentation thiếu hoặc sampling loại trace. |
| Agent export error, receiver accepted không tăng | OTLP endpoint, DNS, port, TLS, auth | Sai endpoint/protocol hoặc network bị chặn. |
| Receiver accepted tăng, exporter sent không tăng | Processor drops, batch, routing, exporter queue | Filter/sampling, memory limiter hoặc pipeline sai. |
| Exporter queue tăng, send failure tăng | Backend response, retry logs, queue capacity | Backend unavailable, rate limit hoặc credential sai. |
| Exporter sent tăng, query không thấy record | Tenant, time range, resource attributes, retention | Query sai, indexing delay hoặc backend reject sau ingest. |
| Health 200 nhưng một signal mất | Accepted/refused theo signal và pipeline riêng | Health check không kiểm tra toàn bộ signal pipeline. |
| Chỉ một Collector replica có dữ liệu | Load balancer, service routing, per-pod metrics | Request tới replica khác hoặc scrape nhầm instance. |

## Quy trình xử lý sự cố

Khi health check xanh nhưng telemetry không được xử lý, thực hiện theo thứ tự:

1. Ghi lại signal bị thiếu, service, thời điểm, Collector instance và backend/tenant.
2. Gửi một request hoặc canary có thể tái hiện; xác nhận ứng dụng tạo telemetry.
3. Kiểm tra Java Agent/SDK exporter logs và queue/drop behavior.
4. Xác minh endpoint, protocol, DNS, TLS, authentication và network policy.
5. Kiểm tra receiver accepted/refused cho đúng signal và đúng replica.
6. Đọc pipeline config theo thứ tự receiver → processors → exporter/connector.
7. Kiểm tra processor filtering/sampling, memory limiter, routing và batch.
8. Kiểm tra exporter queue, retry, send failures và backend response.
9. Truy vấn backend bằng service, timestamp và marker canary; kiểm tra tenant/index/retention.
10. Sau khi sửa, xác nhận canary end-to-end và theo dõi các counter phục hồi.

Trong quá trình điều tra, chỉ thay một yếu tố mỗi lần và ghi lại bằng chứng trước/sau. Tránh restart hoặc tăng queue liên tục vì có thể xóa state tạm thời, làm mất dấu nguyên nhân hoặc chỉ che triệu chứng.

## Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Coi health 200 là pipeline healthy | Bỏ sót lỗi exporter, processor hoặc backend. | Theo dõi accepted/refused, sent/failed và canary. |
| Dùng backend dependency làm liveness | Backend outage gây restart loop Collector. | Giữ liveness ở mức process; theo dõi backend riêng. |
| Chỉ kiểm tra traces | Metrics/logs có thể thiếu pipeline riêng. | Kiểm tra từng signal và từng pipeline. |
| Chỉ xem accepted counter | Không biết processor/exporter có chuyển tiếp dữ liệu. | Đọc processor, exporter và backend ingest. |
| Tăng queue trước khi tìm nguyên nhân | Tăng RAM/disk và trì hoãn queue overflow. | Đọc send failures, backend response và throughput. |
| Bật debug exporter detailed trong production | Tăng I/O và có thể lộ dữ liệu nhạy cảm. | Dùng staging, payload giả lập và tắt sau điều tra. |
| Dùng query sai tenant/time range | Kết luận nhầm rằng backend không có dữ liệu. | Xác nhận resource, tenant, timestamp và retention. |

## Checklist xác nhận end-to-end

- Spring Boot request đã chạy và tạo telemetry.
- Java Agent/SDK được nạp, sampler và exporter đúng cấu hình.
- SDK exporter gửi tới đúng OTLP endpoint/protocol.
- Collector receiver được khai báo trong pipeline đúng signal.
- Receiver accepted tăng và refused không tăng bất thường.
- Processor không filter/drop ngoài ý muốn; batch được flush.
- Exporter queue không bị đầy và retry không kéo dài bất thường.
- Exporter sent tăng, send failures được kiểm soát.
- Backend ingest và query được record theo đúng tenant/time range.
- Canary end-to-end hoạt động và có alert khi dữ liệu biến mất.
- Health, liveness và readiness được dùng đúng mục đích.

Health check thành công chỉ là một tín hiệu về trạng thái thành phần được probe. Để chứng minh telemetry được xử lý, cần xác nhận dữ liệu được tạo ở JVM, gửi qua OTLP, receiver chấp nhận, processors chuyển tiếp, exporter gửi và backend ingest/query được. Kết hợp self-telemetry theo từng signal với canary end-to-end sẽ giúp phân biệt lỗi process health với lỗi pipeline, đồng thời chỉ ra chính xác chặng cần khắc phục.
