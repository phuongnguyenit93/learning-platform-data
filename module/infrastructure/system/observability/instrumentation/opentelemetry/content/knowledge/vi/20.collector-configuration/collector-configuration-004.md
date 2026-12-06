# Receiver tiếp nhận dữ liệu và phân biệt mô hình đẩy với kéo

OpenTelemetry Collector nhận telemetry từ ứng dụng, agent hoặc hệ thống giám sát thông qua các receiver. Receiver mở endpoint để nhận dữ liệu được đẩy đến, hoặc chủ động truy vấn một nguồn dữ liệu theo chu kỳ. Hai mô hình phổ biến là **push** và **pull**: OTLP receiver thường nhận dữ liệu do SDK exporter gửi đến; Prometheus receiver chủ động scrape endpoint metrics của ứng dụng hoặc exporter.

Việc chọn mô hình ảnh hưởng đến cách cấu hình mạng, quyền truy cập, chu kỳ thu thập, khả năng phát hiện target ngừng hoạt động và cách scale Collector. Một ứng dụng Java/Spring Boot có thể gửi traces, metrics và logs qua OTLP push; đồng thời Collector có thể scrape metrics từ một endpoint Prometheus exposition. Điều quan trọng là hiểu rõ ai khởi tạo luồng dữ liệu và receiver nào phù hợp với từng signal.

Bài học thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, chương Cấu hình Collector. Nội dung tập trung vào vai trò receiver, cách phân biệt push/pull, cấu hình OTLP và Prometheus receiver, ghép receiver vào pipeline traces/metrics/logs, bind endpoint, bảo mật, kiểm thử và xử lý sự cố.

## 1. Receiver là điểm vào của Collector

Receiver là thành phần tiếp nhận telemetry từ một nguồn. Mỗi receiver hỗ trợ một hoặc nhiều signal và một giao thức hoặc định dạng cụ thể. Receiver không tự quyết định toàn bộ đường đi dữ liệu; nó phải được khai báo trong một pipeline thuộc service configuration.

Một pipeline cơ bản gồm:

- **Receiver:** nhận hoặc thu thập dữ liệu.
- **Processor:** xử lý dữ liệu sau khi tiếp nhận, ví dụ batch, memory limiter, attributes hoặc sampling.
- **Exporter:** gửi dữ liệu đến backend hoặc một đích khác.

~~~mermaid
flowchart LR
    A["Ứng dụng / exporter / target"] --> B["Receiver"]
    B --> C["Pipeline theo signal"]
    C --> D["Processors"]
    D --> E["Exporters"]
    E --> F["Backend"]
~~~

Collector có thể có nhiều receiver cùng lúc. Ví dụ, traces đến từ OTLP gRPC, metrics đến từ OTLP hoặc Prometheus scrape, còn logs đến từ OTLP hoặc filelog. Mỗi receiver cần được nối vào pipeline tương ứng.

### 1.1 Receiver không đồng nghĩa với exporter

Hai thành phần nằm ở hai đầu khác nhau:

| Thành phần | Vị trí | Vai trò |
|---|---|---|
| Receiver | Đầu vào | Nhận hoặc thu thập telemetry |
| Processor | Ở giữa | Biến đổi, lọc, batch, sampling hoặc bảo vệ tài nguyên |
| Exporter | Đầu ra | Gửi telemetry đến backend hoặc đích khác |

Ví dụ, OTLP receiver nhận span từ Java agent; OTLP exporter gửi span đã xử lý đến backend. Dù cùng dùng OTLP, chúng là hai component và hai hướng giao tiếp khác nhau.

## 2. Hai mô hình thu thập: push và pull

### 2.1 Push: nguồn chủ động gửi dữ liệu

Trong mô hình push, ứng dụng hoặc agent khởi tạo request gửi telemetry đến endpoint của Collector. Collector mở listener để nhận dữ liệu.

Ví dụ với Java/Spring Boot:

1. OpenTelemetry SDK ghi nhận spans, metrics hoặc logs.
2. Exporter gom dữ liệu theo batch/chu kỳ.
3. Exporter gửi OTLP đến Collector.
4. OTLP receiver nhận request và chuyển dữ liệu vào pipeline.

~~~mermaid
sequenceDiagram
    participant App as Java / Spring Boot
    participant Exp as OTLP Exporter
    participant Rec as Collector OTLP Receiver
    participant Pipe as Collector Pipeline
    App->>Exp: Tạo telemetry
    Exp->>Rec: Push OTLP request
    Rec->>Pipe: Chuyển signal vào pipeline
    Pipe-->>Rec: Kết quả tiếp nhận
    Rec-->>Exp: Response
~~~

Đặc điểm của push:

- Nguồn gửi biết endpoint nhận dữ liệu.
- Dữ liệu thường được gửi theo batch hoặc chu kỳ export.
- Ứng dụng cần xử lý retry, timeout và queue theo khả năng SDK/exporter.
- Collector có thể nhận nhiều nguồn gửi đến cùng listener.
- Nếu Collector không sẵn sàng, exporter có thể retry hoặc drop khi queue đầy.

OTLP gRPC và OTLP/HTTP là các ví dụ điển hình của push từ SDK đến Collector.

### 2.2 Pull: Collector chủ động thu thập dữ liệu

Trong mô hình pull, Collector chủ động kết nối đến endpoint của target để lấy dữ liệu. Target không cần gửi request telemetry đến Collector; nó chỉ cần expose endpoint theo định dạng mà receiver hiểu.

Ví dụ Prometheus receiver:

1. Collector đọc danh sách target và scrape interval.
2. Đến chu kỳ, Collector gửi HTTP request đến endpoint metrics của target.
3. Target trả về dữ liệu Prometheus exposition.
4. Receiver chuyển dữ liệu thành metric data points.
5. Metrics đi tiếp qua pipeline và exporter.

~~~mermaid
sequenceDiagram
    participant Rec as Collector Prometheus Receiver
    participant App as Spring Boot /metrics
    participant Pipe as Metrics Pipeline
    loop Mỗi scrape interval
        Rec->>App: HTTP GET /actuator/prometheus
        App-->>Rec: Metrics exposition
        Rec->>Pipe: Chuyển thành metric data
    end
~~~

Đặc điểm của pull:

- Collector cần kết nối mạng đến từng target.
- Receiver kiểm soát scrape interval và timeout.
- Target không cần biết địa chỉ Collector.
- Target down hoặc không phản hồi sẽ làm scrape thất bại.
- Có thể phát hiện tình trạng scrape/target health thông qua metric scrape tương ứng.

Pull phù hợp với endpoint metrics có thể được truy cập từ Collector, đặc biệt khi hệ thống đã dùng Prometheus exposition.

### 2.3 So sánh push và pull

| Tiêu chí | Push | Pull |
|---|---|---|
| Ai khởi tạo kết nối? | Ứng dụng/agent/source | Collector |
| Endpoint chính | Listener của Collector | Endpoint của target |
| Ví dụ receiver | OTLP, Jaeger, Zipkin | Prometheus scrape |
| Cấu hình ở ứng dụng | Biết endpoint Collector | Expose endpoint cho Collector truy cập |
| Chu kỳ | Theo exporter/processor của source | Theo scrape interval |
| Phát hiện target ngừng phản hồi | Qua export errors/queue | Qua scrape failure/target health |
| Mạng cần mở | Source đến Collector | Collector đến target |
| Phù hợp | Traces, logs, OTLP metrics từ SDK | Scrape metrics exposition |

Không có mô hình nào luôn tốt hơn. Chọn theo giao thức nguồn, topology mạng, yêu cầu vận hành và cách hệ thống quản lý target.

## 3. OTLP receiver: tiếp nhận push từ Java/Spring Boot

OTLP receiver hỗ trợ nhận telemetry qua gRPC và HTTP. Cấu hình thường dùng cổng 4317 cho gRPC và 4318 cho HTTP, nhưng cổng thực tế phụ thuộc cấu hình triển khai.

Ví dụ cấu hình cả hai protocol:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Trong ví dụ, một OTLP receiver phục vụ cả ba signal. Mỗi pipeline khai báo receiver mà nó sử dụng. Nếu ứng dụng chỉ gửi traces, có thể chỉ cần pipeline traces; metrics và logs cần được khai báo khi muốn tiếp nhận các signal đó.

### 3.1 Cấu hình endpoint và địa chỉ bind

Trường endpoint xác định địa chỉ và cổng listener của receiver.

- `127.0.0.1:4317` hoặc `localhost:4317`: chỉ nhận kết nối loopback trên cùng network namespace.
- `0.0.0.0:4317`: lắng nghe trên mọi IPv4 interface.
- `[::]:4317`: có thể dùng cho IPv6 tùy môi trường và cấu hình hệ điều hành.

Trong container, bind vào localhost bên trong Collector container thường khiến container khác không thể kết nối. Nếu ứng dụng chạy ở container hoặc host khác, cần bind trên interface phù hợp và cấu hình firewall/network policy để giới hạn nguồn truy cập.

Bind `0.0.0.0` không có nghĩa endpoint tự động an toàn hoặc có thể truy cập từ Internet. Khả năng truy cập còn phụ thuộc port publishing, routing, firewall, service exposure và authentication.

### 3.2 Gửi từ Java agent

Ví dụ ứng dụng Java gửi OTLP gRPC:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Nếu dùng OTLP/HTTP Protobuf:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Tên host `otel-collector` phải phân giải được từ môi trường chạy ứng dụng, ví dụ Docker Compose service DNS hoặc Kubernetes Service DNS. Không dùng localhost khi Collector ở container hoặc pod khác, trừ khi có sidecar/local listener trong cùng network namespace.

## 4. Prometheus receiver: scrape metrics theo pull

Prometheus receiver chủ động scrape endpoint cung cấp Prometheus exposition. Đây là pull receiver thường dùng để thu thập metrics từ ứng dụng, exporter hoặc hệ thống đã expose endpoint HTTP.

Ví dụ Collector scrape một ứng dụng Spring Boot:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: orders-api
          scrape_interval: 15s
          scrape_timeout: 10s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets:
                - orders-api:9464

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [debug]
~~~

Đây là cấu hình minh họa. Port và path phải khớp endpoint thực tế mà ứng dụng expose. Nếu Spring Boot Actuator Prometheus endpoint chạy ở cổng management riêng, dùng đúng cổng đó thay vì suy ra từ cổng HTTP chính.

### 4.1 Scrape interval và timeout

- `scrape_interval`: khoảng thời gian giữa các lần scrape.
- `scrape_timeout`: thời gian tối đa chờ một lần scrape hoàn tất.
- `metrics_path`: đường dẫn HTTP của metrics endpoint.
- `targets`: danh sách host/port mà Collector truy cập.

Thông thường scrape timeout không được vượt scrape interval. Interval quá ngắn làm tăng request và CPU ở cả Collector lẫn target; interval quá dài khiến dashboard cập nhật chậm và có thể bỏ lỡ biến động ngắn.

Chọn interval dựa trên nhu cầu vận hành và năng lực target. Không cần scrape mỗi giây nếu metrics chỉ phục vụ xu hướng dài hạn.

### 4.2 Static targets và service discovery

Static target phù hợp với môi trường nhỏ hoặc danh sách endpoint ổn định. Trong hệ thống có instance thay đổi liên tục, có thể dùng service discovery mà Prometheus scrape configuration hỗ trợ, ví dụ Kubernetes service discovery hoặc file-based discovery tùy phiên bản receiver và môi trường.

Khi dùng service discovery, kiểm tra:

- Collector có quyền đọc API/discovery source không.
- Target labels và relabeling có giữ đúng service identity không.
- Endpoint được phát hiện có thể truy cập từ network namespace của Collector không.
- Instance cũ được loại khỏi target list khi workload kết thúc.
- Số target và scrape interval không tạo tải quá lớn.

Không khai báo từng pod thủ công trong cấu hình production nếu danh sách instance thay đổi thường xuyên.

## 5. Không nhầm Prometheus receiver với Prometheus exporter

Hai component có hướng dữ liệu ngược nhau:

| Component | Vai trò | Hướng |
|---|---|---|
| Prometheus receiver | Collector scrape endpoint Prometheus exposition | Pull vào Collector |
| Prometheus exporter | Collector expose metrics endpoint để Prometheus server scrape | Pull từ Prometheus server |

Ví dụ Prometheus receiver lấy metrics từ ứng dụng và đưa vào Collector pipeline. Ngược lại, Prometheus exporter mở endpoint ở Collector để Prometheus server đọc metrics đã xử lý.

~~~mermaid
flowchart LR
    A["Spring Boot /metrics"] -->|"Collector scrape"| B["Prometheus Receiver"]
    B --> C["Metrics Pipeline"]
    C --> D["Prometheus Exporter"]
    D -->|"Prometheus server scrape"| E["Prometheus Server"]
~~~

Tên component gần giống nhau nhưng vai trò và cấu hình khác nhau. Khi đọc sơ đồ, luôn xác định ai là client khởi tạo HTTP request.

## 6. Các receiver phổ biến theo signal

Collector distribution có thể đóng gói các receiver khác nhau. Không phải mọi bản Collector đều có cùng danh sách component.

| Receiver | Signal thường hỗ trợ | Mô hình điển hình | Nguồn dữ liệu |
|---|---|---|---|
| OTLP | Traces, metrics, logs | Push | OpenTelemetry SDK/agent |
| Prometheus | Metrics | Pull | Prometheus exposition endpoint |
| Jaeger | Traces | Push | Jaeger instrumentation/client |
| Zipkin | Traces | Push | Zipkin instrumentation/client |
| Filelog | Logs | Đọc/tail file theo cấu hình | File log trên filesystem |
| Hostmetrics | Metrics | Thu thập định kỳ | CPU, memory, disk, network của host |

Filelog và hostmetrics có cách thu thập riêng, không nên ép mọi receiver vào một nhãn push/pull đơn giản như OTLP và Prometheus. Hãy đọc component documentation để hiểu receiver đọc file, poll hệ thống hay nhận request.

### 6.1 Một receiver có thể phục vụ nhiều pipeline

OTLP receiver có thể được khai báo trong cả traces, metrics và logs pipeline. Mỗi pipeline xác định processor/exporter riêng. Điều đó không có nghĩa receiver biến một signal thành signal khác; nó chỉ tiếp nhận loại telemetry tương ứng rồi chuyển vào pipeline đúng loại.

Ví dụ:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp, prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp, filelog]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
~~~

Các component exporter ở ví dụ phải được khai báo trong phần exporters của cấu hình đầy đủ. Receiver chỉ được khởi tạo khi được tham chiếu bởi pipeline. Component ID có thể có tên instance như `otlp` hoặc `otlp/edge`; tên sau dấu slash giúp cấu hình nhiều instance của cùng loại component.

## 7. Bảo vệ receiver endpoint

Receiver có thể mở cổng mạng và tiếp nhận dữ liệu từ nhiều nguồn. Nếu endpoint không được bảo vệ, một client không mong muốn có thể gửi telemetry giả, làm tăng chi phí hoặc đưa dữ liệu không tin cậy vào backend.

Các biện pháp phổ biến:

- Bind vào interface phù hợp và chỉ mở mạng cần thiết.
- Dùng TLS để bảo vệ dữ liệu trên đường truyền.
- Dùng mTLS hoặc authentication extension khi cần xác thực client.
- Đặt receiver sau private network, service mesh hoặc gateway phù hợp.
- Áp dụng firewall, security group và Kubernetes NetworkPolicy.
- Giới hạn request/message size và tài nguyên.
- Không để endpoint nhận telemetry mở công khai nếu không có kiểm soát truy cập.

Ví dụ cấu hình TLS cho OTLP gRPC receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

Đường dẫn certificate/key phải tồn tại trong filesystem của Collector container hoặc host. Nếu dùng mTLS, cấu hình CA/client authentication theo schema của phiên bản Collector và quản lý certificate rotation.

### 7.1 Authentication extension

Collector có thể tích hợp authenticator extension với receiver nếu component hỗ trợ. Ví dụ minh họa cấu hình basic auth server:

~~~yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Ví dụ cần khớp component authenticator có trong Collector distribution và phiên bản đang triển khai. File htpasswd phải được mount và bảo vệ đúng quyền truy cập. Không lưu mật khẩu hoặc token trực tiếp trong cấu hình được commit vào repository.

## 8. Scale receiver và định tuyến dữ liệu

Khi có nhiều Collector instance, cần xác định nguồn push hoặc pull được phân phối thế nào.

### 8.1 Scale với push

Với OTLP push, ứng dụng có thể gửi đến một load balancer hoặc service đứng trước nhiều Collector. Cần chú ý:

- Load balancer phải hỗ trợ protocol đang dùng, đặc biệt HTTP/2 cho gRPC.
- Các Collector cần cấu hình pipeline tương đương.
- Retry từ SDK phải có giới hạn và backoff.
- Nếu dùng tail sampling, các span cùng Trace ID phải đến đúng tail-sampling instance hoặc được định tuyến theo trace ID bằng cơ chế phù hợp.
- Không giả định load balancing ngẫu nhiên bảo đảm các span của cùng trace đến cùng Collector.

Tail sampling cần gom đủ span của một trace trước khi quyết định. Nếu load balancer phân tán span cùng trace sang nhiều Collector độc lập, mỗi instance có thể nhìn thấy trace không đầy đủ. Có thể dùng gateway/agent tier và trace-aware routing để đưa cùng Trace ID đến cùng nhóm xử lý.

### 8.2 Scale với pull

Với Prometheus receiver, nếu nhiều Collector instance scrape cùng một target, target sẽ nhận nhiều request và metrics có thể bị ingest trùng. Cần phân chia target hoặc scrape ownership rõ ràng.

Một số chiến lược:

- Chia target theo shard.
- Dùng service discovery và relabeling để phân phối target.
- Chạy một Collector scrape target group và export đến backend dùng chung.
- Dùng cơ chế leader election hoặc sharding phù hợp nếu nền tảng hỗ trợ.

Không nhân bản nguyên cấu hình scrape trên mọi replica mà không tính đến duplicate scraping.

## 9. Push OTLP và pull Prometheus trong cùng một hệ thống

Một ứng dụng Java/Spring Boot có thể dùng cả hai mô hình:

- Java agent push traces qua OTLP.
- SDK push metrics/logs qua OTLP.
- Prometheus receiver scrape endpoint metrics của ứng dụng hoặc exporter khác.

Điều này hữu ích khi có nguồn telemetry legacy hoặc muốn thu thập metrics từ component chỉ hỗ trợ Prometheus exposition. Tuy nhiên, nếu cùng một metric được phát qua OTLP và đồng thời scrape từ Prometheus endpoint, có thể tạo dữ liệu trùng.

~~~mermaid
flowchart TD
    A["Spring Boot application"] -->|"OTLP push traces"| B["OTLP Receiver"]
    A -->|"OTLP push metrics/logs"| B
    A -->|"Expose /actuator/prometheus"| C["Prometheus Receiver"]
    B --> D["Collector pipelines"]
    C --> D
    D --> E["Backend"]
~~~

Trước khi bật cả hai đường, xác định metric nào đi qua đường nào. So sánh metric name, Resource, attributes và timestamps để phát hiện duplicate series.

## 10. Quan sát chính receiver

Collector cần có telemetry nội bộ để theo dõi receiver:

- Số lượng request hoặc scrape attempts.
- Accepted/refused telemetry.
- Failed scrape và scrape duration.
- Receiver errors và decode failures.
- Queue pressure sau receiver.
- Process memory và CPU.
- Network connections và request rate.

Tên metric nội bộ thay đổi theo Collector version và component. Kiểm tra telemetry nội bộ của bản đang chạy và dashboard tương ứng. Đừng giả định một metric name từ bản cũ tồn tại ở bản mới.

Với Prometheus receiver, các chỉ số scrape giúp phân biệt target không phản hồi với pipeline exporter bị lỗi. Với OTLP receiver, accepted/refused data và receiver errors giúp khoanh vùng sự cố trước khi dữ liệu đi qua processor.

## 11. Kiểm thử cấu hình receiver

Trước khi deploy, cần xác minh cấu hình hợp lệ và receiver có thể kết nối đến đúng nguồn.

### 11.1 Validate cấu hình Collector

Dùng lệnh validate của đúng distribution và phiên bản đang triển khai. Ví dụ:

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

Tên binary có thể là `otelcol`, `otelcol-contrib` hoặc tên distribution khác. Một số bản build có component khác nhau; validate thành công chỉ xác nhận cấu hình và component được build nhận diện, không chứng minh network connectivity hay dữ liệu thực sự đến backend.

### 11.2 Kiểm tra OTLP push

- Xác nhận Collector lắng nghe đúng port.
- Xác nhận ứng dụng phân giải được hostname Collector.
- Kiểm tra protocol và endpoint trùng khớp.
- Gửi một request thử và kiểm tra receiver logs/metrics.
- Xác nhận dữ liệu đi vào đúng signal pipeline.
- Kiểm tra exporter downstream và backend.

### 11.3 Kiểm tra Prometheus pull

- Xác nhận endpoint target trả HTTP 200.
- Kiểm tra metrics path và port.
- Kiểm tra target có thể truy cập từ Collector network namespace.
- Đối chiếu scrape interval và timeout.
- Kiểm tra scrape status và target health.
- Xác nhận metric data được chuyển vào pipeline metrics.

Có thể dùng curl từ môi trường Collector hoặc một debug container có cùng network policy để kiểm tra endpoint. Lệnh chạy được từ laptop host chưa chắc chạy được từ Collector container.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Java exporter không kết nối OTLP receiver | Sai endpoint, port hoặc protocol | Đối chiếu gRPC 4317 / HTTP 4318 và receiver config |
| Connection refused | Receiver không bind đúng interface hoặc chưa mở port | Kiểm tra endpoint bind và port publishing |
| Collector chỉ nhận dữ liệu từ localhost | Bind loopback trong container | Bind interface phù hợp và giới hạn truy cập bằng network policy |
| Prometheus target DOWN | Sai target DNS, port, path hoặc network | Kiểm tra từ network namespace của Collector |
| Scrape timeout | Target chậm hoặc timeout quá ngắn | Đo latency endpoint và điều chỉnh interval/timeout |
| Metric bị duplicate | Nhiều Collector scrape cùng target hoặc cùng metric đi qua OTLP và Prometheus | Chia target ownership và chọn một đường ingestion |
| Pipeline báo receiver không tồn tại | Component không có trong distribution hoặc sai ID | Dùng đúng distribution/component ID |
| Receiver nhận được nhưng backend không có dữ liệu | Processor drop/filter hoặc exporter lỗi | Kiểm tra từng stage và exporter queue |
| TLS handshake failure | Certificate, hostname, CA hoặc protocol mismatch | Kiểm tra trust chain và SAN |
| Tail sampling thiếu span | Span cùng trace đến nhiều Collector độc lập | Dùng trace-aware routing |
| Không có metrics scrape trong pipeline | Receiver chưa được tham chiếu ở metrics pipeline | Thêm receiver vào đúng signal pipeline |

## 13. Quy trình chọn và cấu hình receiver

Khi tích hợp một nguồn telemetry mới:

1. Xác định signal cần nhận: traces, metrics hay logs.
2. Xác định nguồn hỗ trợ OTLP, Prometheus exposition, Jaeger, Zipkin, file hoặc giao thức khác.
3. Xác định mô hình push hay pull bằng cách xem ai khởi tạo kết nối.
4. Chọn receiver có trong Collector distribution.
5. Cấu hình endpoint bind, port, protocol hoặc scrape target.
6. Gắn receiver vào đúng pipeline signal.
7. Cấu hình processor và exporter phù hợp.
8. Bảo vệ endpoint bằng TLS/authentication/network policy.
9. Kiểm tra scale, duplicate ingestion và routing.
10. Validate cấu hình và kiểm thử kết nối từ đúng network namespace.
11. Theo dõi receiver errors, scrape status, accepted/refused data và downstream export.
12. Ghi lại ownership và cách vận hành receiver để tránh nhiều Collector thu thập trùng.

Receiver quyết định cách telemetry đi vào Collector. Push phù hợp khi ứng dụng hoặc agent chủ động gửi OTLP đến listener; pull phù hợp khi Collector cần scrape endpoint như Prometheus exposition. Khi chọn đúng receiver, cấu hình nó trong pipeline signal phù hợp, kiểm soát network/security và phân phối target rõ ràng, Collector có thể tiếp nhận traces, metrics và logs từ Java/Spring Boot cùng các hệ thống khác một cách nhất quán và dễ vận hành.
