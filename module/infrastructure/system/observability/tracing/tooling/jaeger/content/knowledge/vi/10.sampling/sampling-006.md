# Cấu hình remote_sampling theo tệp và chính sách theo dịch vụ, thao tác

## Mục tiêu và bối cảnh

Trong hệ thống có nhiều dịch vụ, việc đặt sampler riêng trong từng ứng dụng khiến thay đổi sampling phải đi qua nhiều cấu hình và lần triển khai. Khi lưu lượng tăng hoặc cần điều tra một dịch vụ cụ thể, đội vận hành thường muốn thay đổi tỷ lệ lấy mẫu tập trung mà không phải sửa code của tất cả dịch vụ.

Jaeger v2 hỗ trợ **remote sampling**: SDK trong ứng dụng định kỳ lấy chính sách sampling từ Jaeger backend. Jaeger có thể tạo chính sách từ một tệp JSON được quản lý cùng cấu hình triển khai. Tệp này mô tả tỷ lệ hoặc giới hạn lấy mẫu theo `service.name`, đồng thời có thể đặt quy tắc riêng cho từng operation của dịch vụ.

Chủ đề này thuộc chương **Lấy mẫu** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là hiểu cách bật `remote_sampling` extension trong Jaeger v2, viết tệp chiến lược, xác định chính sách mặc định và chính sách theo dịch vụ/operation, kết nối SDK tương thích và kiểm chứng chính sách thực sự được áp dụng.

## Remote sampling hoạt động như thế nào?

Remote sampling là một dạng **head-based sampling**. Quyết định lấy mẫu được đưa ra khi trace bắt đầu, thường tại SDK của ứng dụng. SDK hỏi dịch vụ remote sampling để nhận chính sách phù hợp với tên dịch vụ, sau đó dùng chính sách đó cho các trace mới.

```mermaid
flowchart LR
    FILE[Sampling strategies JSON] --> EXT[Jaeger v2 remote_sampling extension]
    EXT --> API[HTTP /sampling hoặc gRPC API]
    SDK[OpenTelemetry SDK có JaegerRemoteSampler] -->|Poll theo chu kỳ| API
    SDK --> DEC[Sampler quyết định ở đầu trace]
    DEC -->|Span được chọn| OTLP[OTLP exporter]
    OTLP --> J[Jaeger v2 OTLP receiver]
    J --> PIPE[Trace pipeline và storage]
```

Các vai trò tách biệt:

- **Tệp JSON** định nghĩa chính sách mà Jaeger sẽ trả về.
- **`remote_sampling` extension** đọc chính sách và phục vụ Remote Sampling API qua HTTP/gRPC.
- **SDK sampler** gọi API theo chu kỳ và áp dụng chính sách cho các trace mới.
- **OTLP exporter** gửi span đã được ghi nhận đến Jaeger receiver. Đây là đường truyền trace, khác với endpoint remote sampling.

Chỉ bật extension trên Jaeger không làm ứng dụng tự động dùng chính sách đó. Ứng dụng phải sử dụng SDK hoặc extension sampler tương thích với giao thức remote sampling của Jaeger. Nếu SDK vẫn dùng `AlwaysOn`, `AlwaysOff` hoặc `TraceIdRatioBased` cục bộ thì chính sách trong tệp không điều khiển quyết định sampling của SDK đó.

Remote sampling không phải tail sampling. Nó không chờ toàn bộ trace hoàn tất để xem trace có lỗi hoặc chậm hay không. Nếu cần giữ trace theo trạng thái lỗi hoặc duration sau khi đã thu thập các span, hãy xem tail sampling processor trong Collector pipeline.

## Cấu trúc tệp chiến lược JSON

Tệp cấu hình có hai phần chính:

- `service_strategies`: danh sách chính sách riêng cho từng service.
- `default_strategy`: chính sách dự phòng cho service không có mục riêng; phần này cũng có thể khai báo các operation strategy dùng chung.

Một entry trong `service_strategies` gồm `service`, `type`, `param` và tùy chọn `operation_strategies`. `service` phải khớp chính xác với tên dịch vụ mà SDK gửi lên, thường là resource attribute `service.name`.

Ví dụ:

```json
{
  "service_strategies": [
    {
      "service": "checkout-service",
      "type": "probabilistic",
      "param": 0.25,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.8
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment-service",
      "type": "ratelimiting",
      "param": 2
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05,
    "operation_strategies": [
      {
        "operation": "GET /health",
        "type": "probabilistic",
        "param": 0.0
      },
      {
        "operation": "GET /metrics",
        "type": "probabilistic",
        "param": 0.0
      }
    ]
  }
}
```

Trong ví dụ:

- `checkout-service` lấy mẫu xác suất 25% cho operation thông thường.
- `POST /checkout` của checkout được nâng lên 80%.
- `GET /health` của checkout bị tắt sampling với xác suất 0.
- `payment-service` dùng rate limiting tối đa khoảng 2 trace/giây.
- Service chưa có entry riêng dùng tỷ lệ mặc định 5%; `/health` và `/metrics` dùng chính sách operation mặc định với xác suất 0.

Tên operation là tên span mà SDK gửi trong yêu cầu remote sampling. Hãy kiểm tra operation name thực tế trong trace hoặc instrumentation; không mặc định nó luôn là URL thô hay HTTP route. Ví dụ `GET /health` chỉ đúng nếu instrumentation của ứng dụng đặt tên span như vậy.

## Hai loại chiến lược: probabilistic và ratelimiting

Jaeger remote sampling hỗ trợ hai loại strategy ở cấp service.

| Loại | Ý nghĩa của `param` | Ví dụ | Phù hợp khi |
|---|---|---|---|
| `probabilistic` | Xác suất lấy mẫu trong khoảng từ 0 đến 1 | `0.1` tương đương kỳ vọng khoảng 10% trace | Muốn giữ một tỷ lệ tương đối ổn định theo lưu lượng. |
| `ratelimiting` | Tốc độ lấy mẫu theo trace/giây, dùng bộ giới hạn kiểu leaky bucket | `5` giới hạn xấp xỉ 5 trace/giây | Muốn giới hạn số trace/giây khi lưu lượng tăng đột biến. |

Với xác suất `p`, số trace được giữ trong một khoảng dài có thể xấp xỉ `N × p`, nhưng kết quả thực tế có tính ngẫu nhiên. Ví dụ, nếu có 10.000 trace và `p=0.1`, kỳ vọng là khoảng 1.000 trace được lấy mẫu; không phải cam kết chính xác mỗi nhóm 10 trace sẽ có một trace được giữ.

Rate limiting dùng bộ giới hạn lưu lượng để kiểm soát tốc độ lấy mẫu. Nếu service có 100.000 request/giây và đặt `param: 5`, sampler hướng đến tối đa khoảng 5 trace/giây thay vì giữ 5% của toàn bộ lưu lượng. Khi tải thấp hơn giới hạn, số trace được giữ có thể thấp hơn 5 trace/giây.

**Lưu ý quan trọng:** `ratelimiting` không được hỗ trợ trong `operation_strategies`. Quy tắc theo operation chỉ dùng `probabilistic`. Nếu muốn giới hạn rate riêng cho một endpoint, cần cân nhắc chính sách ở cấp service, SDK sampler tùy chỉnh hoặc một cơ chế sampling khác phù hợp; không khai báo `type: ratelimiting` trong một operation entry rồi giả định nó có hiệu lực.

## Thứ tự áp dụng chính sách service và operation

Jaeger chọn strategy theo service, sau đó áp dụng operation strategy nếu có quy tắc khớp operation đó.

1. SDK gửi tên service khi yêu cầu sampling strategy.
2. Nếu service có entry trong `service_strategies`, Jaeger dùng strategy của service đó.
3. Nếu operation hiện tại có entry tương ứng trong `operation_strategies`, strategy operation được dùng cho operation đó.
4. Nếu service không có entry riêng, Jaeger dùng `default_strategy`.
5. Các `operation_strategies` trong `default_strategy` là quy tắc dùng chung cho service không được khai báo riêng và cũng áp dụng cho service có entry riêng, trừ khi service đó định nghĩa operation strategy ghi đè cho operation tương ứng.

Ví dụ, `/health` có xác suất 0 trong `default_strategy`. Điều đó áp dụng cho các service mới và cả `checkout-service`, `payment-service`, trừ khi một service định nghĩa operation strategy riêng cho `/health`. Nếu một service không có operation override, quy tắc dùng chung vẫn có hiệu lực.

| Tình huống | Strategy được chọn |
|---|---|
| `checkout-service`, operation `POST /checkout` | Operation override 80% |
| `checkout-service`, operation khác | Service strategy 25% |
| `checkout-service`, operation `GET /health` | Operation override 0% |
| `payment-service`, operation bất kỳ | Service rate limit 2 trace/giây, trừ operation được default rule áp dụng nếu không có override riêng |
| `catalog-service` chưa khai báo | `default_strategy` 5%, với operation defaults cho `/health` và `/metrics` |

Nên thiết kế default policy rõ ràng. Một default rate quá cao có thể làm tăng chi phí lưu trữ khi một service mới xuất hiện; một default quá thấp có thể khiến service mới gần như không có trace trong lúc cần điều tra. Hãy chọn tỷ lệ mặc định có chủ đích và kiểm tra danh sách service đang gửi dữ liệu.

## Bật remote_sampling extension trong Jaeger v2

Jaeger v2 cấu hình bằng YAML theo định dạng OpenTelemetry Collector. `remote_sampling` là extension cung cấp HTTP/gRPC Remote Sampling API. Để extension hoạt động, cần khai báo trong `extensions` và thêm tên extension vào `service.extensions`.

Ví dụ cấu hình Jaeger v2 all-in-one tối giản, dùng tệp JSON ở `/etc/jaeger/sampling-strategies.json`:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http:
      endpoint: 0.0.0.0:5778
    grpc:
      endpoint: 0.0.0.0:5779

service:
  extensions: [jaeger_storage, jaeger_query, remote_sampling]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Các phần cần xác nhận:

- `remote_sampling.file.path` trỏ đến đúng file JSON trong filesystem của tiến trình Jaeger.
- `remote_sampling.http` bật HTTP API, mặc định thường dùng cổng `5778` và đường dẫn `/sampling`.
- `remote_sampling.grpc` bật gRPC Sampling API, mặc định thường dùng cổng `5779`.
- `service.extensions` phải liệt kê `remote_sampling`; chỉ khai báo block extension chưa đủ để khởi động nó.
- OTLP receiver `4317`/`4318` là cổng nhận trace; `5778`/`5779` là cổng cung cấp chính sách sampling. Hai nhóm cổng không thay thế nhau.

Trong production, thay `dev_memory` bằng storage bền vững phù hợp. Tệp sampling JSON nên được mount read-only từ ConfigMap, volume hoặc cơ chế quản lý cấu hình có kiểm soát. Không đặt tệp chính sách vào image nếu cần cập nhật thường xuyên.

## Đặt tệp JSON và cập nhật chính sách

Tệp JSON cần hợp lệ về cú pháp và schema. Có thể đặt trong thư mục cấu hình của Jaeger, ví dụ:

```text
/etc/jaeger/
  config.yaml
  sampling-strategies.json
```

Khi chạy container, mount file vào đúng đường dẫn mà YAML tham chiếu. Ví dụ Docker:

```bash
docker run --rm --name jaeger \
  -v ./config.yaml:/etc/jaeger/config.yaml:ro \
  -v ./sampling-strategies.json:/etc/jaeger/sampling-strategies.json:ro \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -p 5778:5778 \
  -p 5779:5779 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

Jaeger tự reload file strategy khi nội dung thay đổi theo cơ chế reload của extension. Vì vậy, có thể cập nhật chính sách mà không cần restart backend trong trường hợp file được thay thế đúng cách và Jaeger đọc được phiên bản mới. Client SDK vẫn có chu kỳ polling riêng; nó sẽ nhận chính sách mới ở lần polling tiếp theo, không nhất thiết ngay thời điểm file được ghi.

Khi cập nhật file trong môi trường production:

1. Tạo nội dung JSON mới ở file tạm.
2. Kiểm tra cú pháp JSON và rà soát các service/operation strategy.
3. Thay file theo cách atomic để Jaeger không đọc phải file ghi dở.
4. Xác nhận container có quyền đọc file và Jaeger đã nạp chính sách mới.
5. Gọi sampling API cho một service kiểm thử để xem strategy được trả về.
6. Chờ ít nhất một chu kỳ polling của SDK rồi xác minh sampling behavior bằng trace mới.

Nếu mount ConfigMap qua Kubernetes, lưu ý cách cập nhật projected volume và cách ứng dụng quan sát thay đổi file. Một số kiểu `subPath` không phản ánh bản cập nhật ConfigMap vào container đang chạy; hãy chọn cách mount phù hợp và kiểm tra file bên trong Pod.

## Kiểm tra Remote Sampling API

Jaeger v2 cung cấp hai dạng API mặc định:

| Cổng | Giao thức | Endpoint | Mục đích |
|---:|---|---|---|
| `5778` | HTTP | `/sampling?service=<service-name>` | Lấy sampling strategy dạng JSON/protobuf mapping. |
| `5779` | gRPC | `jaeger.api_v2.SamplingManager` | Lấy strategy bằng Jaeger Remote Sampling Protocol. |

Ví dụ gọi HTTP endpoint:

```bash
curl "http://localhost:5778/sampling?service=checkout-service"
```

Response có thể chứa `strategyType`, `probabilisticSampling` hoặc `rateLimitingSampling` cùng các operation strategy tương ứng. Đây là response của Remote Sampling API, không phải response OTLP ingest.

Nếu tên service chứa ký tự đặc biệt, cần URL-encode query parameter. Service name nên ngắn, ổn định và không chứa dữ liệu theo request. Hãy kiểm tra response với đúng `service.name` mà SDK phát ra, không chỉ kiểm tra một tên service bất kỳ.

## Tích hợp OpenTelemetry Java SDK

Remote sampling cần sampler ở phía ứng dụng có khả năng gọi Jaeger Remote Sampling API. Với OpenTelemetry Java SDK, có extension `opentelemetry-sdk-extension-jaeger-remote-sampler` cung cấp `JaegerRemoteSampler`. Extension này được cấu hình trong SDK; nó không tự xuất hiện chỉ vì ứng dụng đã dùng OTLP exporter.

Khai báo dependency theo cùng phiên bản OpenTelemetry SDK mà ứng dụng đang dùng, tốt nhất quản lý phiên bản qua OpenTelemetry BOM:

```xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-extension-jaeger-remote-sampler</artifactId>
</dependency>
```

Ví dụ tạo sampler:

```java
import io.opentelemetry.sdk.extension.trace.jaeger.sampler.JaegerRemoteSampler;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import java.time.Duration;

Sampler remoteSampler = JaegerRemoteSampler.builder()
    .setServiceName("checkout-service")
    .setEndpoint("http://jaeger:5778")
    .setPollingInterval(Duration.ofSeconds(60))
    .setInitialSampler(Sampler.traceIdRatioBased(0.10))
    .build();
```

Ý nghĩa:

- `setServiceName` phải khớp với `service` trong JSON.
- `setEndpoint` trỏ đến Remote Sampling API của Jaeger, không phải OTLP receiver `4317`/`4318`.
- `setPollingInterval` xác định chu kỳ SDK hỏi chính sách mới.
- `setInitialSampler` là sampler dùng trước khi SDK nhận được chính sách đầu tiên. Chọn giá trị an toàn theo lưu lượng và chi phí; không mặc định `AlwaysOn` trong production có lưu lượng lớn.

Đặt sampler này vào `SdkTracerProvider` của ứng dụng cùng OTLP exporter:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(remoteSampler)
    .addSpanProcessor(BatchSpanProcessor.builder(otlpSpanExporter).build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .buildAndRegisterGlobal();
```

`otlpSpanExporter` trong ví dụ là OTLP exporter được cấu hình riêng để gửi span đến Jaeger receiver, ví dụ `http://jaeger:4318/v1/traces` hoặc gRPC `jaeger:4317`. Remote sampler và exporter dùng hai endpoint khác nhau.

Trong Spring Boot hoặc ứng dụng đã có auto-configured SDK, không tạo thêm một `SdkTracerProvider` thứ hai chỉ để bật remote sampler. Hãy tích hợp sampler vào đúng provider đang được framework sử dụng hoặc chọn một cơ chế cấu hình SDK duy nhất. Nhiều provider có thể làm span từ các instrumentation khác nhau đi theo sampler và exporter khác nhau.

## SDK nào hỗ trợ remote sampling?

Không phải mọi OpenTelemetry SDK đều có Jaeger remote sampler tích hợp. Cần kiểm tra thư viện và phiên bản của từng ngôn ngữ. Jaeger đã nghỉ hưu các client SDK riêng và khuyến nghị dùng OpenTelemetry SDK; remote sampler có thể được cung cấp qua extension của từng SDK.

Với Java, OpenTelemetry có artifact `opentelemetry-sdk-extension-jaeger-remote-sampler`. Với ngôn ngữ khác, cần xác nhận khả năng hỗ trợ và cách cấu hình riêng; không giả định biến `OTEL_TRACES_SAMPLER` có thể kích hoạt Jaeger remote sampling trong mọi SDK hoặc mọi Java agent.

Nếu ứng dụng không có sampler tương thích, có thể dùng sampling cục bộ trong SDK hoặc đặt Collector tail sampling theo yêu cầu. Chỉ bật server remote sampling mà client không polling thì chính sách trong file sẽ không tác động đến ứng dụng.

## Phân biệt remote sampling, head sampling và tail sampling

| Cơ chế | Quyết định ở đâu/thời điểm nào | Chính sách điển hình | Giới hạn chính |
|---|---|---|---|
| Local head sampling | SDK khi trace bắt đầu | `AlwaysOn`, `AlwaysOff`, tỷ lệ theo trace ID | Cấu hình phân tán theo từng ứng dụng. |
| Jaeger remote sampling | SDK khi trace bắt đầu, nhưng lấy policy từ Jaeger | Probabilistic hoặc rate limiting theo service; probabilistic theo operation | Cần client SDK tương thích và kết nối đến Remote Sampling API. |
| Tail sampling | Collector sau khi nhận đủ span của trace | Giữ trace lỗi, trace chậm, trace theo thuộc tính | Cần buffer, memory, routing theo trace ID và độ trễ quyết định. |

Remote sampling tập trung hóa **cấu hình head sampler**. Nó giúp thay tỷ lệ theo dịch vụ/operation mà không phải triển khai lại ứng dụng, nhưng không thể biết một request sẽ thất bại ở cuối trace nếu quyết định đã được đưa ra ở đầu. Tail sampling phù hợp hơn khi chính sách phụ thuộc vào kết quả cuối cùng của trace.

## Vận hành chính sách theo dịch vụ và operation

### Chọn service name ổn định

Service name là khóa để Jaeger tìm chính sách. Nếu một deployment phát `service.name=checkout` nhưng JSON khai báo `checkout-service`, SDK sẽ không lấy được entry dự kiến và có thể dùng `default_strategy`.

Nên thống nhất service name giữa:

- `OTEL_SERVICE_NAME` hoặc resource configuration của SDK.
- `service.name` hiển thị trong Jaeger UI.
- Trường `service` trong `service_strategies`.
- Dashboard, alert và tài liệu vận hành.

Không đưa pod name, request ID hoặc phiên bản vào service name. Những giá trị thay đổi theo instance làm số lượng service tăng không cần thiết và khiến việc quản lý policy khó khăn.

### Chọn operation name ổn định

Operation strategy khớp theo tên operation/span. Nếu instrumentation thay đổi từ `GET /orders/{id}` sang `HTTP GET`, policy cũ có thể không còn khớp. Hãy xem tên span thực tế trong trace và kiểm tra các route template được instrumentation tạo ra.

Operation name nên ổn định và tránh ID động. Với HTTP, ưu tiên route template thay vì URL đầy đủ có path parameter. Khi thay instrumentation hoặc nâng phiên bản framework, hãy kiểm tra lại danh sách operation trước khi cập nhật policy.

### Ví dụ chính sách theo môi trường

Một cách tổ chức là dùng các file policy riêng theo môi trường:

```text
sampling/
  dev.json
  staging.json
  production.json
```

Development có thể lấy mẫu 100% để thuận tiện debug. Staging có thể dùng 50% hoặc 100% tùy lưu lượng. Production nên chọn tỷ lệ hoặc rate limit theo service, với default đủ thấp để kiểm soát chi phí và operation quan trọng được override có chủ đích.

Không nên sao chép nguyên chính sách production sang môi trường có lưu lượng khác mà không tính lại. Một tỷ lệ 10% trên dịch vụ có 10 request/giây và cùng tỷ lệ trên dịch vụ có 100.000 request/giây tạo ra tải backend rất khác nhau.

## Chẩn đoán khi remote sampling không có hiệu lực

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tất cả service dùng tỷ lệ mặc định 0.1% | File chưa được cấu hình hoặc extension không được bật | Kiểm tra `remote_sampling.file.path`, `service.extensions` và log khởi động. |
| Service không nhận policy riêng | `service.name` không khớp JSON | So sánh resource `service.name` với trường `service`. |
| Operation override không áp dụng | Tên operation không khớp span name hoặc policy bị đặt sai cấp | Kiểm tra operation thực tế trong Jaeger và `operation_strategies`. |
| SDK không kết nối được sampling server | Sai endpoint, DNS, port, protocol hoặc network policy | Kiểm tra endpoint HTTP/gRPC và khả năng truy cập từ namespace của ứng dụng. |
| File đã đổi nhưng sampling không đổi | Jaeger chưa reload hoặc SDK chưa polling lại | Kiểm tra nội dung file trong container, log extension và chu kỳ polling của SDK. |
| Ứng dụng vẫn lấy mẫu 100% | SDK không dùng remote sampler hoặc initial sampler vẫn đang có hiệu lực | Kiểm tra cấu hình `SdkTracerProvider` và dependency remote sampler. |
| Một số ngôn ngữ áp dụng, ngôn ngữ khác không | SDK hỗ trợ khác nhau | Xác nhận remote sampling implementation của từng ngôn ngữ. |
| Rate limit không áp dụng theo endpoint | `ratelimiting` không hỗ trợ ở operation strategy | Dùng `probabilistic` cho operation hoặc thiết kế policy khác. |
| Tỷ lệ thực tế không bằng đúng `param` | Probabilistic là xác suất, không phải quota chính xác | Đo trên tập request đủ lớn và so sánh theo khoảng thời gian. |

### Quy trình kiểm tra từng lớp

1. **Kiểm tra tệp:** xác nhận JSON hợp lệ, đúng path và có quyền đọc.
2. **Kiểm tra extension:** xác nhận `remote_sampling` được khai báo và bật trong `service.extensions`.
3. **Kiểm tra API:** gọi `http://<jaeger-host>:5778/sampling?service=<service-name>` hoặc kiểm tra gRPC endpoint phù hợp.
4. **Kiểm tra service name:** xác nhận giá trị trong request đúng với resource `service.name` của SDK.
5. **Kiểm tra SDK:** xác nhận ứng dụng dùng `JaegerRemoteSampler` hoặc implementation tương đương, đúng endpoint và polling interval.
6. **Kiểm tra operation:** so sánh operation name trong trace với entry `operation_strategies`.
7. **Kiểm tra exporter:** xác nhận span đã được SDK giữ lại vẫn được gửi qua OTLP đến Jaeger receiver.
8. **Kiểm tra kết quả:** tạo đủ request mẫu, quan sát số trace được lưu và đối chiếu với policy.

Không nên kết luận remote sampling hoạt động chỉ vì cổng `5778` mở. Cần kiểm tra response API và xác nhận SDK thật sự polling, sau đó đánh giá các trace mới. Cũng không thể dùng một vài request để chứng minh chính xác xác suất probabilistic do quyết định có tính ngẫu nhiên.

## An toàn và quản lý thay đổi

Sampling policy có thể thay đổi lượng dữ liệu được giữ, chi phí storage và khả năng điều tra sự cố. Quyền sửa file strategy vì vậy là một quyền vận hành quan trọng.

- Quản lý file trong source control hoặc hệ thống cấu hình có audit trail.
- Review thay đổi tỷ lệ lớn, đặc biệt thay `param` từ nhỏ lên `1.0`.
- Giới hạn quyền ghi file và quyền gọi endpoint quản trị nếu môi trường có yêu cầu.
- Không đưa dữ liệu bí mật vào tên service, operation hoặc file strategy.
- Dùng default strategy có kiểm soát để service mới không vô tình gửi quá nhiều trace.
- Ghi nhận người thay đổi, thời gian, lý do, giá trị trước/sau và kế hoạch rollback.
- Khi điều tra sự cố, có thể tăng sampling tạm thời cho một service/operation rồi khôi phục sau khi thu đủ bằng chứng.

Remote sampling API cung cấp chính sách cho SDK; nó không thay thế xác thực, phân quyền hoặc network policy. Chỉ cho phép workload cần thiết truy cập endpoint sampling và bảo vệ đường truyền theo mô hình bảo mật của hệ thống.

## Checklist triển khai

- [ ] Đã xác định SDK/ngôn ngữ có hỗ trợ Jaeger Remote Sampling hay chưa.
- [ ] `service.name` trong SDK khớp chính xác với trường `service` trong JSON.
- [ ] Đã có `default_strategy` với tỷ lệ phù hợp cho service mới.
- [ ] Đã định nghĩa service strategy cho dịch vụ có lưu lượng hoặc yêu cầu khác biệt.
- [ ] Operation name khớp span name thực tế và không chứa ID động.
- [ ] `ratelimiting` chỉ được dùng ở cấp service, không đặt trong operation strategy.
- [ ] Jaeger v2 đã khai báo và bật `remote_sampling` extension.
- [ ] Tệp JSON được mount đúng path và Jaeger đọc được.
- [ ] HTTP/gRPC Remote Sampling API chỉ được mở cho mạng cần thiết.
- [ ] SDK dùng remote sampler, đúng endpoint và polling interval.
- [ ] Initial sampler có giá trị an toàn trước lần polling đầu tiên.
- [ ] Đã gọi API để kiểm tra policy trả về cho từng service mẫu.
- [ ] Đã xác nhận trace mới được export qua OTLP và xuất hiện trong Jaeger.
- [ ] Có quy trình review, audit và rollback cho thay đổi sampling policy.

## Ghi nhớ

Jaeger v2 `remote_sampling` extension phục vụ Remote Sampling API từ một tệp chiến lược JSON. `service_strategies` định nghĩa policy riêng theo `service.name`; `operation_strategies` ghi đè theo operation; `default_strategy` xử lý service chưa khai báo và có thể cung cấp operation policy dùng chung. Strategy hỗ trợ `probabilistic` và `ratelimiting` ở cấp service, nhưng operation strategy chỉ hỗ trợ `probabilistic`.

Để chính sách có hiệu lực, phải bật extension trong Jaeger, đặt đúng file path, bảo đảm SDK tương thích đang polling đúng endpoint và thống nhất service/operation name. Remote sampling là head-based sampling; nó tập trung hóa quyết định ở đầu trace, còn tail sampling mới có thể chọn trace dựa trên kết quả sau khi các span đã được thu thập.

## Tài liệu tham khảo

- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): remote sampling, file-based strategy, probabilistic/rate-limiting và operation policy.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): khai báo `remote_sampling` extension và cấu hình YAML.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): HTTP `/sampling` port 5778 và gRPC SamplingManager port 5779.
- [Jaeger – Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/): tình trạng hỗ trợ remote sampler trong các OpenTelemetry SDK.
- [OpenTelemetry Java – Manage telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/): `JaegerRemoteSampler`, dependency và cấu hình sampler bằng Java.
