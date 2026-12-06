# Bật hoặc tắt xuất traces, metrics và logs riêng biệt

OpenTelemetry có ba tín hiệu chính: traces, metrics và logs. Một ứng dụng Java/Spring Boot có thể cần gửi cả ba tín hiệu, hoặc chỉ gửi một hay hai tín hiệu tùy mục tiêu vận hành. OpenTelemetry SDK cho phép cấu hình exporter theo từng tín hiệu để ứng dụng có thể xuất traces nhưng không xuất metrics, tiếp tục gửi logs trong khi tạm ngừng traces, hoặc tắt hoàn toàn một pipeline.

Cần phân biệt **tắt xuất dữ liệu**, **tắt instrumentation** và **tắt toàn bộ SDK**. Đây là ba thao tác có phạm vi khác nhau. Chọn đúng phạm vi giúp giảm lưu lượng và chi phí mà vẫn giữ các tín hiệu cần thiết để chẩn đoán hệ thống.

## 1. Ba pipeline độc lập

OpenTelemetry SDK quản lý pipeline riêng cho traces, metrics và logs. Mỗi pipeline có cơ chế xử lý và xuất dữ liệu phù hợp với mô hình của tín hiệu đó.

| Tín hiệu | API/nguồn tạo dữ liệu | Thành phần xử lý | Đích xuất thường gặp |
| --- | --- | --- | --- |
| Traces | Tracer, Span và instrumentation tự động/thủ công | Sampler, SpanProcessor | OTLP Collector hoặc trace backend |
| Metrics | Meter và các instrument như Counter, Histogram | Aggregation, View, MetricReader | OTLP Collector hoặc metrics backend |
| Logs | Log record API hoặc logging bridge | LogRecordProcessor | OTLP Collector hoặc log backend |

Mỗi pipeline có thể được cấu hình độc lập. Ví dụ, một dịch vụ có thể:

- Gửi traces và metrics bằng OTLP, không gửi logs qua OpenTelemetry.
- Gửi logs và traces, tạm ngừng metrics trong giai đoạn thử nghiệm.
- Chỉ gửi metrics để giám sát mức tải của một worker.
- Gửi cả ba tín hiệu trong production nhưng dùng endpoint hoặc credential riêng theo yêu cầu hạ tầng.

Việc tắt một pipeline không tự động tắt hai pipeline còn lại. Tuy nhiên, các pipeline vẫn có thể chia sẻ Resource và cấu hình chung như endpoint, protocol hoặc headers nếu cùng dùng OTLP.

## 2. Cấu hình exporter theo từng tín hiệu

Các biến môi trường chuẩn thường dùng để chọn exporter:

| Biến môi trường | Điều khiển |
| --- | --- |
| `OTEL_TRACES_EXPORTER` | Exporter cho traces |
| `OTEL_METRICS_EXPORTER` | Exporter cho metrics |
| `OTEL_LOGS_EXPORTER` | Exporter cho logs |

Giá trị `none` có nghĩa là không cấu hình exporter cho tín hiệu tương ứng. Giá trị `otlp` chọn exporter OTLP khi SDK hoặc agent có exporter tương thích trên classpath. Các giá trị exporter khác phụ thuộc implementation, phiên bản và module được đóng gói.

Ví dụ chỉ xuất traces và metrics:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

Ví dụ chỉ xuất logs:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=otlp
```

Ví dụ chỉ xuất metrics:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

Nếu muốn gửi cả ba tín hiệu qua OTLP:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Các ví dụ trên giả định phiên bản Java agent hoặc SDK đang dùng hỗ trợ các giá trị đã chọn và có exporter cần thiết. Hãy kiểm tra tài liệu đúng phiên bản, đặc biệt với Logs API và Logs SDK vì mức độ hỗ trợ có thể khác giữa các bản phát hành.

Không nên dựa vào giá trị mặc định khi mục tiêu là chủ động bật hoặc tắt một tín hiệu. Hãy khai báo rõ exporter của từng tín hiệu trong cấu hình môi trường để kết quả nhất quán giữa local, staging và production.

## 3. Phân biệt tắt exporter, tắt instrumentation và tắt SDK

Đây là điểm quan trọng nhất khi điều chỉnh cấu hình.

| Thao tác | Phạm vi | Ví dụ |
| --- | --- | --- |
| Tắt exporter của một tín hiệu | Không cấu hình đường xuất cho tín hiệu đó | `OTEL_TRACES_EXPORTER=none` |
| Tắt một instrumentation module | Ngăn một integration tự động tạo telemetry | `otel.instrumentation.jdbc.enabled=false` |
| Tắt toàn bộ SDK | Tắt SDK cho các tín hiệu | `OTEL_SDK_DISABLED=true` |

### 3.1 Tắt exporter

Ví dụ:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Cấu hình này ngừng xuất traces qua exporter được cấu hình, trong khi metrics và logs vẫn có thể được gửi. Nó không có nghĩa là mọi instrumentation trace trong ứng dụng đã bị gỡ hoặc các lời gọi Trace API đã biến mất. Mã ứng dụng và thư viện vẫn có thể gọi API; tác động thực tế lên việc tạo và xử lý dữ liệu phụ thuộc SDK, agent và pipeline đang dùng.

Nếu mục tiêu là giảm network traffic đến Collector, tắt exporter tại nguồn có thể ngăn dữ liệu của tín hiệu đó rời khỏi ứng dụng. Nếu chỉ lọc ở Collector, dữ liệu vẫn đi qua network từ ứng dụng đến Collector trước khi bị loại bỏ.

### 3.2 Tắt instrumentation cụ thể

Java agent hỗ trợ bật/tắt một số instrumentation module riêng lẻ. Ví dụ, tắt instrumentation JDBC:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Khi đó, traces từ các instrumentation khác vẫn có thể được xuất; integration JDBC cụ thể bị tắt. Tên property chính xác và khả năng điều khiển phụ thuộc module cùng phiên bản agent. Có thể dùng system property tương đương:

```bash
-Dotel.instrumentation.jdbc.enabled=false
```

Đây là thao tác điều chỉnh nguồn tạo telemetry cho một loại thư viện. Nó khác với việc giữ instrumentation nhưng không xuất traces.

### 3.3 Tắt toàn bộ SDK

```bash
OTEL_SDK_DISABLED=true
```

Cấu hình này có phạm vi toàn cục hơn và không phù hợp nếu ứng dụng vẫn cần gửi một tín hiệu. Chỉ sử dụng khi muốn tắt SDK theo cơ chế hỗ trợ của implementation đang chạy. Kiểm tra tài liệu Java agent hoặc SDK version để xác nhận hành vi cụ thể.

Nếu mục tiêu chỉ là ngừng logs hoặc metrics, hãy dùng biến exporter riêng của tín hiệu thay vì tắt toàn bộ SDK.

## 4. Cấu hình endpoint và protocol

Khi một hoặc nhiều tín hiệu dùng OTLP, có thể dùng endpoint chung:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Hoặc cấu hình OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Cổng mặc định thường dùng của Collector là 4317 cho OTLP/gRPC và 4318 cho OTLP/HTTP. Endpoint thực tế phải khớp với receiver đang chạy và network của ứng dụng.

Nếu mỗi tín hiệu cần một endpoint riêng, có thể dùng biến cấu hình theo tín hiệu:

| Biến | Phạm vi |
| --- | --- |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Endpoint traces |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Endpoint metrics |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Endpoint logs |

Các biến endpoint theo tín hiệu có độ ưu tiên cao hơn endpoint chung tương ứng theo quy tắc cấu hình OTLP. Với OTLP/HTTP, endpoint riêng có thể là URL đầy đủ cho đường dẫn của tín hiệu; hãy tuân thủ quy tắc endpoint của exporter đang dùng để tránh nối thêm đường dẫn hai lần.

Ví dụ traces gửi đến Collector A, metrics gửi đến Collector B, còn logs bị tắt:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none

OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-collector:4317
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-collector:4317
```

Nếu dùng endpoint riêng cho từng tín hiệu, hãy kiểm tra Collector đích có receiver cho đúng protocol và tín hiệu. Không cấu hình endpoint cho một tín hiệu đã đặt exporter là `none` vì endpoint đó sẽ không tạo ra pipeline xuất dữ liệu.

## 5. Cấu hình Resource dùng chung cho các tín hiệu

Dù bật hoặc tắt pipeline riêng lẻ, các tín hiệu còn lại vẫn cần Resource attributes chính xác để backend nhận diện nguồn phát dữ liệu.

Ví dụ:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production,service.namespace=commerce
```

Resource mô tả dịch vụ hoặc instance tạo telemetry. Khi traces và metrics cùng được gửi, chúng nên có Resource nhất quán để backend có thể nhóm theo `service.name`, `service.version` và môi trường.

Không dùng Resource để biểu diễn trạng thái của một request hoặc một lần ghi log. Các giá trị đó thuộc span attributes, log attributes hoặc metric attributes tương ứng.

## 6. Ví dụ cấu hình theo nhu cầu vận hành

### 6.1 Chỉ traces và metrics

Một API service cần trace để điều tra request và metrics để theo dõi tải, nhưng logs vẫn được gửi bằng hệ thống logging hiện có:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Logs không đi qua OpenTelemetry exporter của ứng dụng. Nếu hệ thống logging hiện có vẫn gửi logs trực tiếp đến log backend, pipeline đó tiếp tục hoạt động theo cấu hình riêng.

### 6.2 Chỉ metrics cho worker nền

Một worker xử lý hàng đợi có thể chỉ cần metrics về số tác vụ đang chờ, throughput và lỗi. Traces và logs qua OpenTelemetry được tắt:

```bash
OTEL_SERVICE_NAME=queue-worker
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Cấu hình này phù hợp khi metric đủ để giám sát trạng thái chung của worker. Nếu cần điều tra một message cụ thể, có thể bật traces có sampling hoặc dùng một pipeline khác theo chính sách vận hành.

### 6.3 Chỉ logs qua OpenTelemetry

Một dịch vụ đang thử nghiệm log correlation có thể gửi logs qua OTLP, trong khi traces và metrics tiếp tục được xử lý bởi công cụ khác:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Cần bảo đảm logging bridge hoặc instrumentation phù hợp thực sự chuyển log record vào OpenTelemetry Logs SDK. Chỉ bật `OTEL_LOGS_EXPORTER=otlp` không tự động bảo đảm mọi log của Logback, Log4j hoặc JUL đều được thu thập.

### 6.4 Bật cả ba tín hiệu ở production

```bash
OTEL_SERVICE_NAME=payment-service
OTEL_RESOURCE_ATTRIBUTES=service.version=3.1.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.internal:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

Endpoint production cần TLS và cơ chế xác thực tương ứng. Nếu Collector yêu cầu headers hoặc token, truyền qua secret manager hoặc secret của nền tảng. Không ghi credential trực tiếp trong source code hoặc image.

## 7. Cấu hình trong Docker Compose

Có thể khai báo các biến exporter trong phần `environment` của service:

```yaml
services:
  order-service:
    image: order-service:1.4.0
    environment:
      OTEL_SERVICE_NAME: order-service
      OTEL_RESOURCE_ATTRIBUTES: service.version=1.4.0,deployment.environment.name=staging
      OTEL_TRACES_EXPORTER: otlp
      OTEL_METRICS_EXPORTER: otlp
      OTEL_LOGS_EXPORTER: none
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector:latest
```

Đây là đoạn minh họa cấu hình môi trường; service Collector cần có cấu hình receiver và pipeline phù hợp trong triển khai thực tế. Nên ghim image Collector theo phiên bản đã kiểm thử thay vì dùng tag thay đổi theo thời gian.

Docker Compose truyền biến môi trường vào container, nhưng ứng dụng phải thực sự dùng Java agent, SDK autoconfigure hoặc starter hỗ trợ các biến đó. Nếu ứng dụng chỉ có OpenTelemetry API mà không có SDK hoạt động, các biến exporter không tự tạo pipeline.

## 8. Cấu hình trong Kubernetes

Trong Kubernetes, có thể đặt các biến môi trường trong Pod template. Ví dụ dưới đây bật traces và metrics, tắt logs:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: order-service:1.4.0
          env:
            - name: OTEL_SERVICE_NAME
              value: order-service
            - name: OTEL_TRACES_EXPORTER
              value: otlp
            - name: OTEL_METRICS_EXPORTER
              value: otlp
            - name: OTEL_LOGS_EXPORTER
              value: none
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: http://otel-collector.observability.svc:4317
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
```

Đây là ví dụ rút gọn. Deployment cần có cấu hình container, image, Collector service và network policy thực tế. Nếu endpoint hoặc headers chứa thông tin nhạy cảm, dùng Kubernetes Secret thay vì ghi trực tiếp trong manifest.

Thay đổi biến môi trường thường cần rollout Pod để tiến trình JVM nhận cấu hình mới. Hãy theo dõi rollout và xác minh dữ liệu tại Collector sau khi cập nhật.

## 9. Tắt xuất tại ứng dụng hay lọc tại Collector?

Có hai vị trí phổ biến để loại bỏ một tín hiệu:

| Vị trí | Hành vi | Tác động |
| --- | --- | --- |
| Ứng dụng/SDK | Không cấu hình exporter cho tín hiệu | Dữ liệu không được gửi từ tiến trình qua pipeline đó |
| Collector | Nhận dữ liệu rồi lọc hoặc bỏ qua pipeline | Dữ liệu vẫn tiêu thụ network và tài nguyên tiếp nhận trước khi bị loại |

Tắt ở ứng dụng phù hợp khi một dịch vụ không cần gửi tín hiệu đó hoặc muốn giảm lưu lượng ngay từ nguồn. Lọc ở Collector phù hợp khi chính sách tập trung cần áp dụng cho nhiều ứng dụng hoặc cần thay đổi định tuyến mà không sửa từng deployment.

Collector có thể có nhiều pipeline độc lập cho traces, metrics và logs. Nếu muốn dừng một tín hiệu từ tất cả nguồn, có thể thay đổi pipeline Collector tương ứng. Nhưng phải xem xét các ứng dụng khác vẫn đang gửi tín hiệu đó hay không trước khi loại bỏ receiver/exporter dùng chung.

Không nên dùng processor lọc tại Collector như biện pháp bảo mật duy nhất cho dữ liệu nhạy cảm. Nếu dữ liệu không được phép rời khỏi ứng dụng, hãy ngăn phát hoặc loại bỏ ngay tại nguồn trước khi gửi đi.

## 10. Kiểm tra kết quả sau khi thay đổi

Sau khi bật hoặc tắt một exporter, hãy xác minh cả cấu hình lẫn dữ liệu nhận được:

1. Kiểm tra biến môi trường thực tế của tiến trình JVM.
2. Xác nhận ứng dụng khởi động và SDK/autoconfigure không báo lỗi.
3. Gửi request thử để tạo trace, metric hoặc log.
4. Kiểm tra Collector chỉ nhận những tín hiệu dự kiến từ dịch vụ.
5. Xác nhận Resource của tín hiệu còn bật vẫn có `service.name` và môi trường đúng.
6. Kiểm tra log của exporter và Collector để phát hiện lỗi endpoint, protocol hoặc authentication.
7. Kiểm tra backend để xác nhận tín hiệu cần bật xuất hiện và tín hiệu cần tắt không còn được gửi từ pipeline ứng dụng.
8. Đánh giá CPU, bộ nhớ và network sau thay đổi.

Không kết luận một tín hiệu đã tắt chỉ vì dashboard không hiển thị dữ liệu. Có thể dashboard đang truy vấn sai Resource, Collector chưa chuyển tiếp, hoặc backend chưa nhận dữ liệu. Hãy kiểm tra từ ứng dụng đến Collector và backend để xác định đúng điểm dừng.

## 11. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Cả ba tín hiệu đều biến mất | Dùng `OTEL_SDK_DISABLED=true` hoặc cấu hình SDK toàn cục | Kiểm tra phạm vi disable; chỉ dùng biến exporter theo tín hiệu |
| Tắt logs nhưng logs vẫn xuất hiện | Một logging pipeline khác vẫn gửi logs trực tiếp | Kiểm tra appender, agent logging integration và log collector riêng |
| Tắt traces nhưng vẫn thấy span ở backend | Dữ liệu đến từ dịch vụ khác hoặc pipeline khác | Lọc theo Resource/service instance và xác định nguồn |
| Metrics không xuất hiện | Exporter metrics bị đặt none, reader chưa được cấu hình hoặc Collector thiếu pipeline | Kiểm tra MeterProvider, exporter và Collector |
| Exporter báo không tìm thấy implementation | Chọn `otlp` nhưng thiếu exporter dependency | Thêm exporter tương thích hoặc dùng agent/starter đã đóng gói |
| Không gửi được đến Collector | Endpoint, port, protocol, TLS hoặc DNS không khớp | Đối chiếu cấu hình receiver và exporter |
| Logs không có trace ID | Chưa có logging bridge hoặc log phát ngoài context | Kiểm tra instrumentation và context propagation |
| Thay đổi cấu hình không có hiệu lực | Pod/JVM chưa được restart hoặc cấu hình bị ghi đè | Kiểm tra environment thực tế và rollout |

Một số SDK hoặc agent có thể ghi log cảnh báo khi exporter không được cấu hình hoặc khi một tín hiệu không được hỗ trợ. Cần xem log khởi động của đúng phiên bản thay vì giả định mọi implementation phản ứng giống nhau.

## 12. Quy trình thay đổi cấu hình an toàn

Khi cần thay đổi tín hiệu được xuất trong production, nên thực hiện theo một quy trình có thể kiểm chứng:

1. Xác định tín hiệu cần tắt hoặc bật và lý do vận hành.
2. Kiểm tra các dashboard, cảnh báo và quy trình điều tra đang phụ thuộc vào tín hiệu đó.
3. Thay đổi đúng biến `OTEL_*_EXPORTER` của ứng dụng hoặc pipeline Collector.
4. Triển khai ở một môi trường hoặc nhóm instance nhỏ trước.
5. Xác minh dữ liệu tại Collector và backend.
6. Theo dõi lỗi, chi phí và khả năng chẩn đoán sau thay đổi.
7. Ghi lại cấu hình mới và phương án rollback.

Nếu thay đổi chỉ áp dụng cho một dịch vụ, ưu tiên cấu hình tại deployment của dịch vụ đó. Nếu thay đổi là chính sách chung cho toàn hệ thống, đánh giá pipeline Collector và các nguồn gửi trước khi cập nhật.

## 13. Checklist bật/tắt từng tín hiệu

- [ ] Xác định rõ traces, metrics hoặc logs cần gửi.
- [ ] Khai báo exporter riêng cho từng tín hiệu.
- [ ] Dùng `none` khi không muốn cấu hình exporter cho tín hiệu đó.
- [ ] Không nhầm tắt exporter với tắt instrumentation hoặc tắt toàn bộ SDK.
- [ ] Kiểm tra exporter dependency và khả năng hỗ trợ của phiên bản agent/SDK.
- [ ] Cấu hình endpoint và protocol phù hợp với receiver Collector.
- [ ] Giữ Resource attributes nhất quán cho các tín hiệu còn bật.
- [ ] Kiểm tra logging pipeline khác để tránh gửi trùng.
- [ ] Xác minh dữ liệu ở Collector và backend sau rollout.
- [ ] Có phương án rollback và theo dõi dashboard/cảnh báo liên quan.

Việc cấu hình exporter riêng cho traces, metrics và logs giúp ứng dụng Java/Spring Boot kiểm soát chính xác dữ liệu đi ra khỏi tiến trình. Khi phân biệt rõ exporter, instrumentation và SDK, nhóm có thể điều chỉnh từng tín hiệu theo nhu cầu quan sát, giảm lưu lượng không cần thiết và vẫn duy trì các dữ liệu quan trọng để chẩn đoán request xuyên dịch vụ.
