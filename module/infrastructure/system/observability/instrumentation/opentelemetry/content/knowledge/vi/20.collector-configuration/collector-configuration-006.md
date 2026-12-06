# Exporter và cấu hình đích gửi dữ liệu

OpenTelemetry Collector nhận telemetry từ ứng dụng, xử lý dữ liệu theo pipeline rồi chuyển đến một hoặc nhiều hệ thống quan sát. Trong pipeline đó, **Exporter** chịu trách nhiệm gửi traces, metrics hoặc logs đến đích nhận như Jaeger/Tempo, Prometheus-compatible backend, hệ thống log hoặc một Collector khác.

Cấu hình exporter cần xác định đúng giao thức, địa chỉ đích, TLS, xác thực, timeout và chính sách gửi lại khi lỗi. Đồng thời, exporter phải được khai báo trong đúng pipeline của từng signal. Một exporter được định nghĩa trong YAML nhưng không được tham chiếu trong pipeline sẽ không nhận dữ liệu.

Bài này trình bày cách chọn OTLP gRPC hoặc OTLP/HTTP, cấu hình endpoint, bảo vệ kết nối, kiểm soát retry và sending queue, gửi đến nhiều backend, cũng như kiểm tra dữ liệu từ ứng dụng Java/Spring Boot qua Collector.

## 1. Vị trí của Exporter trong Collector pipeline

Collector pipeline thường có ba phần:

1. **Receiver** nhận telemetry từ ứng dụng hoặc upstream Collector.
2. **Processor** kiểm tra, biến đổi, lọc, gom batch hoặc áp dụng chính sách.
3. **Exporter** gửi dữ liệu ra backend hoặc một hệ thống tiếp nhận khác.

~~~text
Java / Spring Boot
       |
       | OTLP: traces, metrics, logs
       v
+-----------------------------+
| OpenTelemetry Collector     |
|                             |
| Receiver: OTLP              |
|       |                     |
| Processor: memory_limiter   |
|       |                     |
| Processor: batch            |
|       |                     |
| Exporter: OTLP / OTLP-HTTP  |
+-------|---------------------+
        |
        +------> Trace backend
        +------> Metrics backend
        +------> Logs backend
~~~

Một pipeline được khai báo riêng cho từng signal:

- `traces`: xử lý span và trace data.
- `metrics`: xử lý metric data.
- `logs`: xử lý log records.

Exporter có thể được dùng trong một hoặc nhiều pipeline nếu component hỗ trợ signal tương ứng. Tên exporter có dạng `type[/name]`, ví dụ `otlp/traces-backend` hoặc `otlphttp/logs-backend`. Phần `/name` giúp phân biệt nhiều cấu hình của cùng một exporter type.

### 1.1. Exporter phải được nối vào pipeline

Ví dụ tối giản:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  otlp/traces-backend:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces-backend]
~~~

Trong ví dụ, `otlp/traces-backend` vừa được định nghĩa ở `exporters`, vừa được tham chiếu trong `service.pipelines.traces.exporters`. Nếu bỏ tham chiếu cuối cùng, Collector không tự động gửi trace đến exporter đó.

### 1.2. Mỗi signal cần đường xuất phù hợp

Một ứng dụng có thể gửi đủ traces, metrics và logs, nhưng backend nhận từng signal có thể khác nhau. Vì vậy, cần kiểm tra ba pipeline độc lập. Chẳng hạn trace đi đến Tempo, metrics đi đến Prometheus-compatible endpoint và logs đi đến hệ thống log tập trung.

Không giả định một exporter nhận traces sẽ tự động nhận cả metrics và logs. Hãy kiểm tra capability của exporter trong bản phân phối Collector đang chạy và khai báo exporter ở đúng pipeline.

## 2. Chọn giao thức OTLP gRPC hoặc OTLP/HTTP

OTLP là giao thức chuẩn để truyền dữ liệu OpenTelemetry. Collector thường cung cấp hai lựa chọn:

| Đặc điểm | OTLP gRPC | OTLP/HTTP |
|---|---|---|
| Kết nối | HTTP/2 và gRPC | HTTP |
| Endpoint điển hình | `collector.example.net:4317` | `https://collector.example.net` |
| Signal path | Được xác định bởi gRPC service | Thường là `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Cấu hình exporter | `otlp` | `otlphttp` |
| Trường hợp phù hợp | Giao tiếp nội bộ giữa các service hỗ trợ gRPC | Môi trường ưu tiên HTTP, proxy hoặc gateway HTTP |

Các cổng `4317` và `4318` là cổng mặc định thường gặp cho OTLP gRPC và OTLP/HTTP. Triển khai có thể thay đổi cổng hoặc đường dẫn; hãy dùng địa chỉ thực tế của receiver và exporter.

### 2.1. OTLP gRPC exporter

Ví dụ gửi traces đến Collector hoặc backend có OTLP gRPC receiver:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    tls:
      insecure: true
    timeout: 10s
~~~

`endpoint` của gRPC thường là hostname cùng port. Không thêm `/v1/traces` vào endpoint gRPC. Khi dùng TLS, cấu hình chứng chỉ và xác thực theo yêu cầu của đích nhận.

`insecure: true` tắt bảo vệ TLS cho kết nối exporter. Chỉ dùng trong môi trường phát triển hoặc mạng nội bộ đã được kiểm soát, nơi đích nhận được cấu hình rõ ràng. Trong production, ưu tiên TLS có xác minh chứng chỉ.

### 2.2. OTLP/HTTP exporter

Ví dụ gửi logs qua OTLP/HTTP:

~~~yaml
exporters:
  otlphttp/logs:
    endpoint: https://logs.example.net
    compression: gzip
    timeout: 10s
~~~

Với cấu hình endpoint gốc, exporter OTLP/HTTP thường tự nối đường dẫn signal như `/v1/logs`. Có thể cấu hình endpoint riêng cho từng signal nếu cần; hãy kiểm tra schema của phiên bản exporter để tránh nối path hai lần.

Ví dụ:

- Base endpoint: `https://collector.example.net`
- Logs path: `/v1/logs`
- Traces path: `/v1/traces`
- Metrics path: `/v1/metrics`

Nếu gateway yêu cầu prefix riêng hoặc path tùy chỉnh, cần cấu hình endpoint tương ứng và xác nhận bằng request thực tế.

### 2.3. Chọn giao thức theo đường mạng

OTLP gRPC thường phù hợp khi ứng dụng và Collector giao tiếp trong hạ tầng nội bộ có hỗ trợ HTTP/2. OTLP/HTTP có thể thuận tiện hơn khi đi qua HTTP proxy, ingress hoặc gateway.

Kiểm tra các yếu tố sau trước khi chọn:

- Network policy và firewall cho phép cổng đích.
- Proxy có hỗ trợ giao thức và HTTP/2 cần thiết hay không.
- TLS termination nằm ở Collector, ingress hay gateway.
- Backend có hỗ trợ OTLP trực tiếp hay cần một Collector trung gian.
- Đích nhận có yêu cầu authentication headers hoặc tenant headers hay không.

## 3. Cấu hình endpoint và định tuyến đến backend

Endpoint phải trỏ đến địa chỉ mà **Collector process** có thể truy cập. Nếu Collector chạy trong Kubernetes, hostname thường được phân giải theo Service DNS trong cluster. Nếu Collector chạy ngoài cluster, cần dùng địa chỉ mạng mà máy chủ Collector có thể truy cập.

Ví dụ:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo.observability.svc.cluster.local:4317
    tls:
      insecure: true

  otlphttp/metrics:
    endpoint: https://metrics-gateway.example.net

  otlphttp/logs:
    endpoint: https://logs-gateway.example.net
~~~

Địa chỉ trong ví dụ chỉ minh họa. Thay bằng DNS, port và path thực tế của hệ thống.

### 3.1. Không dùng localhost để trỏ sang máy khác

`localhost` luôn trỏ về network namespace của chính process đang chạy. Nếu Collector chạy trong container riêng, `localhost:4317` bên trong container Collector không phải địa chỉ của backend ở container khác.

Trong Docker Compose, có thể dùng service name làm hostname. Trong Kubernetes, dùng DNS của Service. Trên VM, dùng DNS hoặc IP có thể định tuyến từ máy chạy Collector.

### 3.2. Phân biệt địa chỉ receiver và exporter

Collector có thể vừa nhận OTLP từ ứng dụng vừa xuất OTLP sang backend. Hai địa chỉ này có vai trò khác nhau:

- Receiver endpoint: nơi ứng dụng kết nối đến Collector.
- Exporter endpoint: nơi Collector kết nối đến backend.

Ví dụ, ứng dụng gửi đến `otel-collector:4317`; Collector sau đó gửi đến `tempo:4317`. Không cấu hình exporter quay về receiver của chính nó trừ khi đang thiết kế một topology forwarding có chủ đích, vì có thể tạo vòng lặp dữ liệu.

## 4. TLS và xác minh chứng chỉ

Khi gửi telemetry qua mạng, nên mã hóa đường truyền bằng TLS. Exporter cần tin cậy chứng chỉ server của backend. Trong môi trường yêu cầu mutual TLS (mTLS), Collector cũng cần cung cấp client certificate.

Ví dụ dùng CA nội bộ:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo.example.net:4317
    tls:
      ca_file: /etc/otel/certs/backend-ca.pem
      cert_file: /etc/otel/certs/collector-client.pem
      key_file: /etc/otel/certs/collector-client-key.pem
~~~

Trong cấu hình mTLS, backend phải tin cậy client certificate do Collector cung cấp. Đường dẫn chứng chỉ phải tồn tại bên trong môi trường chạy Collector và process phải có quyền đọc.

### 4.1. Không bỏ xác minh chứng chỉ trong production

Không dùng chế độ bỏ qua xác minh chứng chỉ để chữa lỗi TLS trong production. Nếu handshake thất bại, kiểm tra:

- CA certificate có đúng với CA ký chứng chỉ backend không?
- Chứng chỉ còn hạn và có hostname/SAN phù hợp không?
- Collector có truy cập được file CA/client certificate không?
- Đồng hồ hệ thống có sai lệch đáng kể không?
- Backend có yêu cầu mTLS hay không?
- Proxy hoặc load balancer có thay chứng chỉ trên đường truyền không?

`insecure: true` và `insecure_skip_verify` không có cùng ý nghĩa. `insecure: true` thường dùng để thiết lập kết nối không TLS; `insecure_skip_verify` bỏ xác minh chứng chỉ trong kết nối TLS và làm giảm bảo vệ. Không dùng các thiết lập này thay cho cấu hình CA đúng.

## 5. Authentication và headers

Một số backend yêu cầu API key, bearer token hoặc tenant header. Có thể truyền headers trong cấu hình exporter nếu component hỗ trợ:

~~~yaml
exporters:
  otlphttp/traces:
    endpoint: https://telemetry.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_EXPORT_TOKEN}"
      X-Scope-OrgID: "team-checkout"
~~~

Collector hỗ trợ mở rộng biến môi trường theo cú pháp `${env:VARIABLE_NAME}` trong cấu hình. Biến môi trường phải có mặt trong process Collector trước khi khởi động. Không ghi token thật trực tiếp vào file cấu hình được commit.

### 5.1. Quản lý secret

Có thể cấp token qua secret store của nền tảng, Kubernetes Secret hoặc secret manager của hệ thống. File YAML chỉ nên tham chiếu biến môi trường hoặc cơ chế secret được triển khai hỗ trợ.

Ví dụ khai báo trong Kubernetes:

~~~yaml
env:
  - name: OTEL_EXPORT_TOKEN
    valueFrom:
      secretKeyRef:
        name: telemetry-export-credentials
        key: token
~~~

Đoạn trên là phần khai báo biến môi trường trong container Collector. Cần bảo đảm secret được mount/cấp cho đúng container và không bị in ra log khi debug cấu hình.

### 5.2. Authenticator extension

Với cơ chế xác thực phức tạp hơn, Collector có thể dùng authenticator extension nếu bản phân phối và exporter hỗ trợ. Extension có thể xử lý Basic Auth, bearer token hoặc cơ chế xác thực phù hợp hệ thống.

Khi dùng extension, cần khai báo extension, bật trong `service.extensions` và tham chiếu nó từ exporter theo schema của component. Không giả định mọi exporter hoặc mọi bản build Collector đều có cùng tập extension.

## 6. Timeout, retry và sending queue

Kết nối đến backend có thể chậm, tạm thời mất mạng hoặc bị giới hạn tốc độ. Exporter thường cung cấp các thiết lập để giới hạn thời gian gửi, thử lại và xếp hàng dữ liệu chờ gửi.

Ba khái niệm cần phân biệt:

- **Timeout** giới hạn thời gian một lần gửi được phép chờ.
- **Retry** thử gửi lại khi lỗi tạm thời có thể phục hồi.
- **Sending queue** giữ các batch đang chờ exporter gửi, giúp tách nhịp nhận telemetry khỏi nhịp backend tiếp nhận.

Ví dụ:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    tls:
      insecure: true
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
~~~

Các trường cụ thể và giá trị mặc định phụ thuộc phiên bản exporter helper trong bản phân phối Collector. Hãy xác nhận schema đúng với phiên bản đang triển khai.

### 6.1. Timeout

Timeout ngăn một lần gửi chờ vô hạn khi backend không phản hồi. Đặt timeout quá ngắn có thể gây retry không cần thiết khi backend chỉ đang xử lý chậm. Đặt quá dài có thể khiến queue bị chiếm dụng lâu và tăng độ trễ.

Chọn timeout dựa trên latency bình thường của backend, kích thước batch và đặc tính mạng. Theo dõi tỷ lệ timeout để điều chỉnh.

### 6.2. Retry on failure

Retry hữu ích với lỗi tạm thời như kết nối bị reset hoặc backend tạm thời quá tải. Không phải lỗi nào cũng nên retry vô hạn. Lỗi cấu hình, chứng chỉ sai hoặc authentication bị từ chối thường không tự hết nếu không sửa nguyên nhân.

`max_elapsed_time` giới hạn tổng khoảng thời gian exporter tiếp tục thử lại một batch. Khi vượt giới hạn, batch có thể bị loại bỏ và dữ liệu telemetry bị mất. Cần theo dõi exporter failure và queue saturation để biết tình trạng này.

### 6.3. Sending queue

Sending queue cho phép exporter tiếp nhận batch và gửi bất đồng bộ. `queue_size` là sức chứa theo đơn vị queue do exporter helper sử dụng; không nên hiểu nó luôn bằng số span hoặc số message gốc. Cách tính queue phụ thuộc cấu hình sizer và phiên bản.

Queue quá nhỏ có thể đầy khi backend gián đoạn ngắn. Queue quá lớn làm tăng bộ nhớ tiêu thụ và có thể trì hoãn việc nhận biết sự cố. Cần cân đối với:

- Lưu lượng telemetry trung bình và đỉnh.
- Kích thước batch.
- Thời gian backend có thể gián đoạn.
- Bộ nhớ cấp cho Collector.
- Chính sách retry và thời gian chấp nhận mất dữ liệu.

Sending queue trong bộ nhớ không bảo đảm dữ liệu tồn tại sau khi Collector process bị dừng đột ngột. Nếu cần độ bền cao qua restart, hãy đánh giá persistent queue/storage extension và cơ chế lưu trữ mà phiên bản Collector hỗ trợ.

## 7. Batch và memory limiter trước khi export

Batch processor gom nhiều telemetry records thành batch để giảm số lần gửi và tăng hiệu quả mạng. Memory limiter giúp Collector kiểm soát bộ nhớ khi lưu lượng tăng hoặc backend chậm.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    send_batch_size: 1024
    timeout: 5s
~~~

Trong pipeline, nên đặt memory limiter trước batch processor:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
~~~

`send_batch_size` là ngưỡng kích hoạt gửi batch; nếu cần giới hạn cứng kích thước batch, kiểm tra và cấu hình thêm `send_batch_max_size` theo schema phiên bản đang chạy.

Batch không thay thế sending queue. Batch processor gom dữ liệu trước khi chuyển tiếp; sending queue nằm trong exporter helper và giữ các batch chờ gửi.

## 8. Gửi một signal đến nhiều backend

Collector có thể fan-out một pipeline đến nhiều exporter. Ví dụ cùng một trace được gửi đến backend chính và một backend phục vụ phân tích:

~~~yaml
exporters:
  otlp/primary:
    endpoint: tempo-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: tempo-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

Hai exporter có queue, retry và tình trạng kết nối riêng. Nếu một backend lỗi, exporter đó có thể tiếp tục retry theo cấu hình trong khi exporter còn lại vẫn gửi được dữ liệu. Tuy nhiên, lỗi kéo dài vẫn có thể làm đầy queue và mất dữ liệu ở nhánh bị lỗi.

### 8.1. Không nhân đôi exporter không cần thiết

Mỗi exporter tạo thêm lưu lượng mạng, bộ nhớ queue và chi phí lưu trữ ở backend. Chỉ fan-out khi có yêu cầu rõ ràng như lưu trữ dự phòng, phân tích riêng hoặc chuyển tiếp dữ liệu giữa các vùng.

Nếu hai backend cần dữ liệu khác nhau, có thể dùng processor hoặc pipeline riêng để lọc/biến đổi dữ liệu trước khi export. Không gửi mọi dữ liệu đến mọi nơi rồi mới lọc ở backend nếu điều đó làm tăng chi phí hoặc phạm vi dữ liệu không cần thiết.

## 9. Cấu hình hoàn chỉnh cho traces, metrics và logs

Ví dụ sau minh họa Collector nhận OTLP qua gRPC/HTTP, áp dụng memory limiter và batch, rồi gửi từng signal đến đích riêng. Các hostname và token là giá trị giả định cần thay theo môi trường.

~~~yaml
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
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: tempo.observability.svc.cluster.local:4317
    tls:
      insecure: true
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000

  otlphttp/metrics:
    endpoint: https://metrics.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_METRICS_TOKEN}"
    compression: gzip
    timeout: 10s
    retry_on_failure:
      enabled: true
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 3000

  otlphttp/logs:
    endpoint: https://logs.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_LOGS_TOKEN}"
    compression: gzip
    timeout: 10s
    retry_on_failure:
      enabled: true
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 3000

  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces, debug]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
~~~

Trong ví dụ:

- Traces đi qua OTLP gRPC đến Tempo.
- Metrics và logs đi qua OTLP/HTTP đến hai endpoint riêng.
- Mỗi exporter có timeout, retry và queue phù hợp.
- Debug exporter giúp kiểm tra dữ liệu trong môi trường thử nghiệm.
- Health check extension cung cấp endpoint kiểm tra trạng thái Collector.

`debug` exporter thường chỉ nên dùng khi kiểm thử hoặc chẩn đoán có kiểm soát. Verbosity chi tiết có thể in nhiều dữ liệu, làm tăng log và để lộ attributes không nên hiển thị.

### 9.1. Kiểm tra endpoint OTLP/HTTP

Ví dụ dùng base endpoint `https://metrics.example.net` giả định backend chấp nhận đường dẫn OTLP/HTTP mặc định. Nếu backend yêu cầu prefix hoặc endpoint riêng, hãy cấu hình endpoint phù hợp với schema exporter. Không thêm `/v1/metrics` vào base endpoint nếu exporter tự nối path và cấu hình không dùng signal-specific endpoint.

### 9.2. Kiểm tra exporter có trong bản build Collector

Collector core, contrib và các distribution tùy chỉnh không nhất thiết chứa cùng component. Nếu cấu hình báo exporter không tồn tại, kiểm tra tên component và bản build đang chạy. Có thể cần dùng distribution có exporter tương ứng hoặc xây dựng Collector custom chứa component đó.

## 10. Cấu hình exporter cho Java/Spring Boot

Ứng dụng Java thường chỉ gửi telemetry đến Collector. Collector chịu trách nhiệm định tuyến đến backend. Cách này giúp ứng dụng không cần biết backend cuối cùng đang dùng là gì.

Ví dụ Java Agent gửi OTLP gRPC đến Collector:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Nếu ứng dụng gửi bằng OTLP/HTTP:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Đây là cấu hình phía ứng dụng. Endpoint này trỏ đến receiver của Collector, không phải exporter endpoint đến backend cuối cùng. Tên service và Resource attributes cần được cấu hình nhất quán để backend phân biệt các ứng dụng.

### 10.1. Endpoint theo signal

Có thể cấu hình endpoint riêng cho traces, metrics và logs ở phía SDK/agent khi cần. Tuy nhiên, nếu dùng Collector làm gateway chung, thường chỉ cần một endpoint receiver và để Collector định tuyến theo pipeline.

Không cấu hình ứng dụng gửi trực tiếp đến backend đồng thời gửi cùng dữ liệu qua Collector nếu không có chủ đích; có thể tạo bản ghi trùng và tăng chi phí.

### 10.2. Collector làm ranh giới cấu hình backend

Khi backend thay đổi, ứng dụng có thể tiếp tục gửi OTLP đến cùng Collector endpoint. Chỉ cần cập nhật exporter phía Collector và kiểm thử pipeline. Cách này giảm việc phân phối lại cấu hình endpoint, credential và TLS đến từng service.

## 11. Kiểm tra và chẩn đoán exporter

Một file YAML hợp lệ chưa chứng minh Collector gửi dữ liệu thành công. Cần kiểm tra từ cấu hình đến kết nối mạng và backend.

Quy trình cơ bản:

1. Xác nhận Collector khởi động với đúng file cấu hình.
2. Kiểm tra log khởi động để phát hiện component không tồn tại hoặc field sai schema.
3. Kiểm tra health check endpoint nếu đã bật extension.
4. Gửi một request qua ứng dụng Java/Spring Boot.
5. Xác nhận Collector nhận telemetry ở receiver.
6. Xác nhận exporter gửi dữ liệu và không có lỗi retry liên tục.
7. Tìm service name, trace ID hoặc metric/log record ở backend.
8. Kiểm tra queue và memory khi tăng tải.

### 11.1. Dùng debug exporter trong môi trường kiểm thử

`debug` exporter có thể hiển thị telemetry đã qua receiver và processor. Nếu dữ liệu xuất hiện ở debug exporter nhưng không có trong backend, vấn đề có thể nằm ở exporter đích, endpoint, TLS, authentication hoặc backend ingest.

Nếu không thấy dữ liệu ở debug exporter, kiểm tra ứng dụng có gửi đúng endpoint, receiver có bật protocol tương ứng và pipeline có nhận đúng signal hay không.

### 11.2. Theo dõi Collector internal telemetry

Collector có thể cung cấp telemetry nội bộ để quan sát số lượng dữ liệu đã nhận/xuất, lỗi exporter, queue và dung lượng bộ nhớ. Tên metric và cách bật phụ thuộc phiên bản Collector.

Các dấu hiệu nên theo dõi:

- Số spans, metric points và log records đã nhận.
- Số records exporter đã gửi thành công.
- Số records gửi thất bại hoặc bị loại bỏ.
- Exporter queue size và queue capacity.
- Retry count và send latency.
- Memory usage và số lần memory limiter từ chối dữ liệu.

Nếu queue tăng liên tục trong khi backend không nhận dữ liệu, cần kiểm tra tốc độ ingest, lỗi xác thực và network. Nếu queue đầy, Collector có thể phải từ chối dữ liệu mới hoặc làm tăng backpressure về receiver.

## 12. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector báo exporter không tồn tại | Distribution không chứa component hoặc sai tên | Kiểm tra bản build và component registry |
| Pipeline không xuất dữ liệu | Exporter chưa được tham chiếu trong pipeline | Kiểm tra `service.pipelines.<signal>.exporters` |
| Kết nối gRPC thất bại | Sai host/port, DNS hoặc firewall | Kiểm tra endpoint từ môi trường Collector |
| OTLP/HTTP trả 404 | Sai base path hoặc nối signal path hai lần | Kiểm tra endpoint và `/v1/<signal>` |
| TLS handshake lỗi | CA, hostname, certificate hoặc mTLS không khớp | Kiểm tra chain và quyền đọc file cert |
| Backend trả 401/403 | Token thiếu, hết hạn hoặc thiếu quyền | Kiểm tra secret và header auth |
| Dữ liệu chỉ đến một signal | Pipeline khác chưa cấu hình hoặc exporter không hỗ trợ signal | Kiểm tra traces/metrics/logs riêng |
| Queue tăng đến capacity | Backend chậm, mất kết nối hoặc retry kéo dài | Kiểm tra exporter errors, queue và ingest rate |
| Dữ liệu mất sau khi Collector restart | Queue chỉ lưu trong bộ nhớ | Đánh giá persistent queue/storage |
| Dữ liệu trùng ở backend | Ứng dụng gửi trực tiếp và qua Collector hoặc fan-out lặp | Kiểm tra các đường export |
| Collector dùng nhiều bộ nhớ | Batch/queue lớn hoặc backend không tiêu thụ kịp | Điều chỉnh memory limiter, batch và queue |
| Debug exporter in quá nhiều dữ liệu | Verbosity cao trong môi trường tải lớn | Giảm verbosity hoặc tắt sau khi chẩn đoán |

## 13. Checklist triển khai exporter production

- [ ] Chọn exporter có trong distribution Collector đang dùng.
- [ ] Khai báo exporter riêng cho từng backend hoặc signal cần gửi.
- [ ] Nối exporter vào đúng traces, metrics hoặc logs pipeline.
- [ ] Dùng endpoint mà Collector process có thể truy cập.
- [ ] Chọn OTLP gRPC hoặc OTLP/HTTP đúng với backend và network.
- [ ] Kiểm tra signal path của OTLP/HTTP.
- [ ] Bật TLS và xác minh CA/hostname trong production.
- [ ] Dùng mTLS khi backend yêu cầu client certificate.
- [ ] Cấp authentication token qua secret manager hoặc environment variable.
- [ ] Đặt timeout phù hợp với latency và kích thước batch.
- [ ] Cấu hình retry có giới hạn thời gian.
- [ ] Bật sending queue và sizing theo lưu lượng, bộ nhớ, thời gian gián đoạn dự kiến.
- [ ] Đặt memory limiter trước batch processor.
- [ ] Chỉ fan-out đến nhiều backend khi có mục đích rõ ràng.
- [ ] Không để debug exporter verbosity cao trong production.
- [ ] Kiểm tra exporter failures, queue saturation, memory và backend ingest.
- [ ] Kiểm thử trace, metric và log từ một request thực tế.

## Kết luận

Exporter quyết định Collector gửi telemetry đến đâu và bằng cách nào. Cấu hình đúng cần có endpoint có thể truy cập, giao thức OTLP phù hợp, TLS và authentication hợp lệ, timeout/retry có giới hạn cùng sending queue được sizing hợp lý. Mỗi exporter phải được tham chiếu trong pipeline của đúng signal. Khi Collector nhận traces, metrics và logs từ Java/Spring Boot rồi định tuyến đến các backend, ứng dụng có thể giữ một điểm gửi ổn định trong khi cấu hình đích nhận được quản lý tập trung ở Collector.
