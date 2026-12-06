# Kết nối dữ liệu từ receiver Prometheus hoặc filelog

OpenTelemetry Collector có thể tiếp nhận metrics bằng cách scrape các endpoint Prometheus hoặc tiếp nhận logs bằng cách đọc file trên máy/container. Hai receiver này tạo ra hai loại telemetry khác nhau: `prometheus` receiver đưa metric data vào metrics pipeline, còn `filelog` receiver đưa log records vào logs pipeline. Để dữ liệu đến backend, mỗi receiver phải được tham chiếu trong pipeline signal phù hợp, đi qua các processor cần thiết và được nối với exporter.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot có thể expose metrics qua Spring Boot Actuator/Micrometer hoặc OpenTelemetry Prometheus endpoint, đồng thời ghi structured logs ra file. Bài này hướng dẫn cấu hình scrape Prometheus, đọc file bằng `filelog`, nối từng receiver vào pipeline, xử lý service discovery, parsing, checkpoint, Resource metadata và kiểm chứng đường đi của dữ liệu.

## 1. Hai receiver, hai loại dữ liệu

| Receiver | Cách tiếp nhận | Signal đầu ra | Pipeline cần nối |
|---|---|---|---|
| `prometheus` | Collector chủ động scrape HTTP metrics endpoint theo lịch | Metrics | `service.pipelines.metrics` |
| `filelog` | Collector tail file và parse từng dòng/event | Logs | `service.pipelines.logs` |

`prometheus` receiver không biến metrics thành traces hoặc logs. `filelog` receiver không tự tạo metrics từ nội dung log. Nếu cần tạo metrics từ logs hoặc spans, phải dùng processor/connector phù hợp với mục đích và semantics của dữ liệu.

```mermaid
flowchart TD
    A[Spring Boot / Micrometer metrics endpoint] --> B[Prometheus receiver]
    B --> C[Metrics pipeline]
    C --> D[Metrics processors]
    D --> E[OTLP exporter]
    E --> F[Metrics backend]

    G[Application JSON log file] --> H[filelog receiver]
    H --> I[Logs pipeline]
    I --> J[Logs processors]
    J --> K[OTLP exporter]
    K --> L[Logs backend]
```

Hai receiver có thể chạy trong cùng một Collector process và dùng chung exporter type, nhưng mỗi receiver cần pipeline đúng signal. Một pipeline không tự xuất hiện chỉ vì receiver đã được khai báo.

## 2. Chuẩn bị endpoint metrics cho Prometheus receiver

Prometheus receiver hoạt động theo mô hình pull: Collector gọi HTTP endpoint của target theo `scrape_interval`, đọc Prometheus exposition format rồi chuyển samples thành OpenTelemetry metrics.

Ứng dụng Spring Boot có thể expose endpoint metrics theo một trong hai hướng thường gặp:

- Spring Boot Actuator với Micrometer Prometheus registry, ví dụ `/actuator/prometheus`.
- OpenTelemetry Java Prometheus exporter, ví dụ endpoint `/metrics`.

Hai endpoint này có thể đến từ hai pipeline metrics khác nhau. Không giả định `/actuator/prometheus` tự động chứa mọi metric do OpenTelemetry SDK tạo ra; cần kiểm tra bridge/registry được cấu hình trong ứng dụng.

Trước khi cấu hình scrape, xác nhận:

1. Endpoint trả về Prometheus exposition format khi gọi từ network của Collector.
2. Port và path chính xác, ví dụ `9464/metrics` hoặc `8080/actuator/prometheus`.
3. Endpoint không yêu cầu authentication mà Collector chưa được cấu hình, hoặc đã có cách xác thực phù hợp.
4. Target có DNS name ổn định và Collector có thể truy cập qua network.
5. Metrics endpoint không bị expose rộng hơn phạm vi vận hành cần thiết.

## 3. Cấu hình Prometheus receiver với static targets

Với một số ít target ổn định, có thể khai báo `static_configs`:

```yaml
receivers:
  prometheus/app:
    config:
      global:
        scrape_interval: 15s
        scrape_timeout: 10s
      scrape_configs:
        - job_name: checkout-api
          metrics_path: /actuator/prometheus
          static_configs:
            - targets:
                - checkout-api:8080
```

Trong ví dụ:

- `prometheus/app` là component ID của receiver.
- `job_name` định danh nhóm scrape trong cấu hình Prometheus.
- `metrics_path` là đường dẫn endpoint trên target.
- `targets` là hostname/port có thể truy cập từ Collector.
- `scrape_interval` xác định tần suất Collector lấy metrics.
- `scrape_timeout` giới hạn thời gian cho một lần scrape và phải nhỏ hơn hoặc bằng interval.

Nếu dùng OpenTelemetry Prometheus endpoint thay vì Actuator, thay target thành port/path thực tế, ví dụ `checkout-api:9464` và `/metrics`.

### 3.1. Nối receiver vào metrics pipeline

Chỉ khai báo receiver chưa đủ. Thêm component ID vào `receivers` của metrics pipeline:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Luồng dữ liệu là: Prometheus receiver scrape target, metrics đi qua `memory_limiter` rồi `batch`, cuối cùng exporter gửi OTLP đến backend. Exporter phải hỗ trợ metrics và endpoint/protocol/TLS phải khớp hệ thống nhận.

## 4. Service discovery thay cho danh sách target tĩnh

Khi số lượng instance thay đổi thường xuyên, danh sách `static_configs` nhanh chóng lỗi thời. Prometheus receiver hỗ trợ cấu hình scrape theo cơ chế service discovery của Prometheus, tùy component và phiên bản Collector.

Trong Kubernetes, có thể dùng `kubernetes_sd_configs` để tìm pods/services theo namespace và labels. Ví dụ khung:

```yaml
receivers:
  prometheus/kubernetes:
    config:
      scrape_configs:
        - job_name: spring-boot-pods
          kubernetes_sd_configs:
            - role: pod
              namespaces:
                names: [commerce]
          relabel_configs:
            - source_labels: [__meta_kubernetes_pod_label_app]
              action: keep
              regex: checkout-api
            - source_labels: [__meta_kubernetes_pod_ip]
              target_label: __address__
              replacement: $1:8080
            - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
              target_label: __metrics_path__
              action: replace
```

Đây là ví dụ minh họa, cần hoàn thiện relabeling theo labels/annotations thật của workload. Nếu pod annotation không có, `__metrics_path__` có thể cần default rõ ràng. Cần kiểm tra Collector có quyền đọc Kubernetes API và có RBAC cho pods/endpoints/services tương ứng. Không sao chép cấu hình discovery từ một cluster khác mà chưa kiểm tra metadata labels, port và policy.

Service discovery giúp phát hiện target mới và loại target đã biến mất. Nó không tự bảo đảm endpoint được scrape thành công; vẫn cần kiểm tra target health, DNS/network, port và authentication.

## 5. Chú ý Resource và labels khi scrape metrics

Prometheus samples có labels như `job`, `instance` và labels của ứng dụng. Khi receiver chuyển đổi sang OpenTelemetry metrics, một số thông tin target có thể được biểu diễn trong Resource hoặc datapoint attributes tùy receiver/version và cấu hình. Hãy kiểm tra dữ liệu thực tế ở Collector/backend trước khi viết query phụ thuộc vào một mapping cụ thể.

Không thêm một `service.name` tĩnh vào pipeline scrape chứa nhiều service khác nhau. Nếu pipeline chỉ scrape một service, Resource processor có thể bổ sung environment/namespace chung. Nếu scrape nhiều service, cần giữ identity theo target/job hoặc dùng metadata mapping có điều kiện, tránh gắn mọi metrics thành cùng một service.

Cardinality phụ thuộc số lượng series và tổ hợp labels. Tránh labels có giá trị gần như duy nhất như user ID, request ID, session ID hoặc raw URL. Với HTTP server, ưu tiên route template như `/orders/{id}` thay vì path chứa ID thực tế.

## 6. Cấu hình filelog receiver

`filelog` receiver đọc file theo include patterns, theo dõi nội dung mới và tạo log records. Component này thường có trong Collector Contrib hoặc distribution tùy chỉnh; cần xác nhận binary đang chạy có hỗ trợ `filelog`.

Ví dụ đọc file JSON một event trên mỗi dòng:

```yaml
receivers:
  filelog/app:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level
      - type: move
        from: attributes.message
        to: body
```

Giả định mỗi dòng JSON có các trường `timestamp`, `level` và `message`, ví dụ:

```json
{"timestamp":"2026-12-05T10:15:30.123+0700","level":"INFO","message":"Order accepted","order.status":"accepted"}
```

`json_parser` phân tích nội dung JSON thành attributes. `timestamp` và `severity` map các trường tương ứng vào LogRecord; `move` chuyển message thành body. Cần điều chỉnh timestamp layout theo đúng định dạng file thực tế. Nếu ứng dụng ghi text thường thay vì JSON, dùng parser phù hợp như `regex_parser` hoặc giữ body nguyên dạng nếu chưa cần tách trường.

### 6.1. start_at: đọc từ đầu hay theo dõi phần mới

`start_at` xác định vị trí bắt đầu khi receiver chưa có offset được lưu:

- `beginning`: đọc từ đầu file, phù hợp khi cần ingest nội dung lịch sử.
- `end`: bắt đầu từ cuối file, phù hợp khi chỉ muốn thu log mới kể từ lúc receiver bắt đầu theo dõi.

Khi đã có checkpoint, receiver có thể tiếp tục từ offset đã lưu thay vì áp dụng lại điểm bắt đầu ban đầu. Nếu storage bị xóa hoặc không bền vững, receiver có thể đọc lại dữ liệu cũ hoặc bỏ qua dữ liệu tùy `start_at` và trạng thái file. Hãy lựa chọn theo yêu cầu ingest lịch sử và kiểm thử khi restart.

### 6.2. Include patterns và quyền truy cập file

`include` xác định file paths/globs cần đọc. Có thể dùng `exclude` để loại file không thuộc phạm vi. Collector process cần quyền đọc file và quyền traverse các thư mục cha.

Với container, file của ứng dụng phải được mount vào filesystem mà Collector nhìn thấy. Nếu app và Collector ở hai container riêng, file path của app không tự xuất hiện trong container Collector; cần shared volume, sidecar/agent phù hợp hoặc chọn thu stdout bằng receiver khác.

Không mount toàn bộ filesystem ứng dụng nếu chỉ cần một thư mục log. Giới hạn volume và include patterns để giảm nguy cơ thu nhầm secrets, file audit ngoài phạm vi hoặc log của workload khác.

## 7. Checkpoint và file rotation

`filelog` cần theo dõi offset để biết đã đọc đến đâu. Storage extension có thể lưu trạng thái này qua restart khi receiver hỗ trợ cấu hình storage tương ứng.

Ví dụ:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/filelog-state

receivers:
  filelog/app:
    include:
      - /var/log/checkout/*.json
    start_at: end
    storage: file_storage

service:
  extensions: [file_storage]
```

Trong cấu hình hoàn chỉnh, `filelog/app` còn phải được tham chiếu trong logs pipeline. Directory cần có quyền ghi và nên nằm trên volume bền vững nếu muốn giữ offset qua việc thay thế Collector container/pod.

Khi ứng dụng rotate file, receiver cần nhận diện file cũ đã rename và file mới được tạo. Kiểm tra:

- Glob có khớp cả file hiện tại và file rotated không.
- Rotation dùng rename/create hay copy-truncate.
- Có hai receiver hoặc hai Collector cùng đọc một file không.
- Checkpoint có được lưu bền vững không.
- `include` và `exclude` có chồng lấn không.

File rotation không được cấu hình đúng có thể gây đọc lặp, mất đoạn hoặc tạo log records trùng. Cần thử restart và rotate trong staging trước khi áp dụng production.

## 8. Multiline logs và stack traces

Java exception stack trace thường trải trên nhiều dòng. Nếu mỗi dòng được đọc như một log record độc lập, backend có thể nhận một bản ghi cho dòng exception và nhiều bản ghi riêng cho các dòng stack trace.

Với ứng dụng có thể thay đổi logging format, ưu tiên structured JSON một event trên một dòng và lưu stack trace trong một field. Nếu cần đọc text multiline, cấu hình `recombine` operator hoặc multiline parser phù hợp để nối các dòng tiếp theo vào event bắt đầu bằng timestamp/severity mới.

Không bật multiline rule chung cho mọi file nếu định dạng các ứng dụng khác nhau. Một regex bắt đầu event sai có thể gộp nhiều log độc lập thành một record lớn hoặc tách stack trace thành nhiều phần.

## 9. Nối filelog vào logs pipeline

Tạo logs pipeline riêng và tham chiếu đúng component ID:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/logs-backend:
    endpoint: logs-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [filelog/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
```

`filelog/app` phải khớp ID đã khai báo ở top-level. Nếu receiver được khai báo là `filelog/checkout`, pipeline phải tham chiếu `filelog/checkout`, không phải `filelog/app`.

Nếu muốn thêm Resource metadata cho logs, có thể đặt resource processor trước batch:

```yaml
processors:
  resource/log-source:
    attributes:
      - key: service.name
        value: checkout-api
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert
```

Chỉ dùng `service.name` tĩnh khi receiver/file thực sự chỉ chứa logs của một service. Nếu file chứa nhiều service, parse identity từ từng event hoặc tách file/receiver theo nguồn thay vì gắn sai cùng một service name.

## 10. Kết hợp Prometheus và filelog trong cùng Collector

Một Collector process có thể chạy cả metrics và logs pipelines. Ví dụ tổng hợp:

```yaml
receivers:
  prometheus/app:
    config:
      scrape_configs:
        - job_name: checkout-api
          scrape_interval: 15s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets: ["checkout-api:8080"]

  filelog/app:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level
      - type: move
        from: attributes.message
        to: body

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [filelog/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Trong cấu hình này:

1. Prometheus receiver scrape `/actuator/prometheus` và đưa samples vào metrics pipeline.
2. Filelog receiver đọc JSON log file, parse timestamp/severity/body và đưa LogRecords vào logs pipeline.
3. Mỗi signal đi qua processors tương ứng.
4. Cả hai pipeline dùng exporter OTLP, nhưng backend vẫn nhận hai signal type riêng biệt.

Đây là cấu hình minh họa. Cần thêm `file_storage` nếu muốn checkpoint bền vững, cấu hình TLS/authentication thật cho backend, xác nhận shared volume, RBAC nếu dùng Kubernetes service discovery và component availability của Collector distribution.

## 11. Phân biệt scrape Prometheus với nhận OTLP metrics

Có hai cách phổ biến để đưa metrics vào Collector:

| Cách | Receiver | Hướng dữ liệu | Trường hợp |
|---|---|---|---|
| Ứng dụng push OTLP | `otlp` | App chủ động gửi đến Collector | Java SDK/agent export OTLP |
| Collector scrape endpoint | `prometheus` | Collector chủ động gọi endpoint | Micrometer/Actuator hoặc Prometheus exposition |

Không cấu hình cùng một metric source theo cả OTLP push và Prometheus scrape nếu không muốn backend nhận duplicate series. Nếu cả hai pipeline cùng tồn tại, xác định metric nào thuộc từng nguồn và kiểm tra metric names/labels/Resource tại backend.

Tương tự, logs có thể đến qua OTLP appender hoặc `filelog` receiver. Nếu cùng một event được gửi qua cả hai đường, backend có thể nhận hai bản ghi. Chọn một nguồn sở hữu cho mỗi log stream hoặc tách rõ các tập sự kiện không giao nhau.

## 12. Bảo mật khi scrape và đọc file

Prometheus receiver và filelog receiver đều cần quyền truy cập đến nguồn dữ liệu:

- Giới hạn network access đến metrics endpoint; không expose Actuator/Prometheus endpoint ra Internet.
- Nếu target yêu cầu TLS hoặc authentication, cấu hình client phù hợp với scrape target.
- Với Kubernetes discovery, cấp RBAC tối thiểu cho ServiceAccount của Collector.
- Mount chỉ thư mục log cần thiết và cấp quyền đọc tối thiểu.
- Không ingest file chứa secrets, tokens, credentials hoặc payload nhạy cảm nếu chưa có chính sách lọc/redaction.
- Kiểm soát labels, log attributes và cardinality để tránh lộ dữ liệu định danh hoặc làm tăng chi phí.

Collector có quyền đọc file thường có thể đọc mọi file mà container user được cấp quyền. Vì vậy, quyền volume và filesystem permissions cần được thiết kế cùng với include patterns.

## 13. Troubleshooting Prometheus receiver

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Target DOWN | DNS, port, path hoặc network policy sai | Kiểm tra từ network của Collector và target status |
| HTTP 404 | Sai `metrics_path` | Kiểm tra `/metrics` hoặc `/actuator/prometheus` |
| HTTP 401/403 | Endpoint yêu cầu auth | Cấu hình credentials/TLS phù hợp |
| Scrape timeout | Target chậm hoặc timeout quá ngắn | Kiểm tra target latency và scrape timeout |
| Metrics không đến backend | Receiver chưa nối vào metrics pipeline hoặc exporter lỗi | Kiểm tra `service.pipelines.metrics` và exporter logs |
| Metrics trùng | Cùng source vừa scrape vừa push OTLP | Xác định một pipeline chính cho từng metric source |
| Labels/Resource không như mong đợi | Mapping Prometheus-to-OTel khác giả định | Inspect metric data sau receiver và điều chỉnh relabeling |

## 14. Troubleshooting filelog receiver

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có log records | Sai include path, file không mount hoặc thiếu quyền đọc | Kiểm tra path từ container Collector và permissions |
| Chỉ nhận log mới | `start_at: end` khi chưa có checkpoint | Dùng `beginning` nếu cần ingest lịch sử |
| Log cũ bị đọc lại sau restart | Checkpoint không bền vững hoặc storage bị xóa | Cấu hình file_storage và persistent volume |
| Timestamp sai | Layout không khớp chuỗi timestamp | Sửa parser timestamp theo định dạng thật |
| Severity không được nhận | Trường level không map hoặc tên field khác | Kiểm tra JSON schema và severity parser |
| Body trống | Chưa move message field hoặc parse mapping sai | Kiểm tra operator order và source field |
| Stack trace bị tách | Chưa có multiline/recombine parsing | Dùng JSON một dòng hoặc cấu hình recombine |
| Log bị trùng sau rotation | Glob overlap, nhiều receiver hoặc copy-truncate | Rà soát rotation, include patterns và checkpoint |
| Backend không nhận logs | `filelog` chưa được nối vào logs pipeline | Kiểm tra `service.pipelines.logs` và exporter |

## 15. Quy trình kiểm chứng end-to-end

1. Xác nhận Collector distribution có `prometheus` và `filelog` receivers.
2. Kiểm tra target metrics endpoint từ network của Collector.
3. Kiểm tra file log có tồn tại trong filesystem Collector và process có quyền đọc.
4. Validate cấu hình bằng đúng binary/version Collector.
5. Xác nhận `prometheus/app` nằm trong `service.pipelines.metrics.receivers`.
6. Xác nhận `filelog/app` nằm trong `service.pipelines.logs.receivers`.
7. Xác nhận processors và exporter IDs được khai báo, tham chiếu chính xác.
8. Gửi một metric test và ghi một log marker không nhạy cảm.
9. Kiểm tra backend nhận metric trong metrics signal và log trong logs signal.
10. Restart Collector và rotate file trong staging để xác nhận checkpoint/rotation không gây mất hoặc duplicate.
11. Theo dõi scrape failures, receiver errors, log parse errors, exporter failures và queue.

## 16. Những điểm cần ghi nhớ

- Prometheus receiver scrape endpoint và đưa metrics vào metrics pipeline; filelog receiver đọc file và đưa log records vào logs pipeline.
- Receiver phải được tham chiếu trong pipeline đúng signal qua `service.pipelines`.
- Prometheus scrape interval, target discovery, metrics path và network access quyết định việc scrape thành công.
- Filelog cần include paths, permissions, parser operators, `start_at` và checkpoint phù hợp.
- File của app không tự xuất hiện trong container Collector; cần shared volume hoặc topology thu thập thích hợp.
- Checkpoint và file rotation cần được kiểm thử để tránh đọc lại hoặc bỏ sót log.
- Prometheus scrape và OTLP push có thể tạo duplicate metrics nếu cùng thu một nguồn.
- OTLP appender và filelog có thể tạo duplicate logs nếu cùng đọc một event.
- Một Collector có thể chạy metrics và logs pipelines riêng, dùng chung exporter nhưng vẫn giữ signal type.
- Kiểm chứng dữ liệu thực tế ở backend sau khi validate cấu hình; process Collector chạy không đồng nghĩa receiver/pipeline đã hoạt động đúng.
