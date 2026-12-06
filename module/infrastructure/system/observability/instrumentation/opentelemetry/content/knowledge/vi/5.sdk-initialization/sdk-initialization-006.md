# Cấu hình tài nguyên dùng chung cho các tín hiệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích Resource trong OpenTelemetry và phân biệt nó với instrumentation scope và attributes của từng signal.
- Thiết kế service identity nhất quán cho ứng dụng Java/Spring Boot.
- Kết hợp default resource với các thuộc tính do ứng dụng hoặc môi trường triển khai cung cấp.
- Gắn cùng một Resource vào traces, metrics và logs khi các tín hiệu được tạo bởi OpenTelemetry SDK.
- Cấu hình resource qua Java agent, SDK autoconfigure hoặc mã Java; xác định đúng nguồn dữ liệu khi metrics/logs dùng đường tích hợp riêng.
- Kiểm thử resource attributes và tránh cardinality cao hoặc rò rỉ thông tin môi trường.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, đồng thời dùng spans, propagation, sampling, semantic conventions và Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Khi điều tra một trace, người vận hành cần biết trace thuộc dịch vụ nào, phiên bản nào và môi trường nào. Khi mở dashboard metrics hoặc tìm log, họ cũng cần nhận diện đúng dịch vụ và instance. Nếu mỗi signal dùng một bộ service attributes khác nhau, việc liên kết và lọc dữ liệu trở nên khó khăn. OpenTelemetry giải quyết phần nhận diện chung này bằng Resource.

## 1. Resource là gì?

Resource là tập thuộc tính mô tả thực thể tạo ra telemetry. Trong ứng dụng Java, thực thể đó thường là một service instance hoặc process đang chạy. Resource có thể mô tả tên dịch vụ, phiên bản, môi trường triển khai, runtime, host, container hoặc nền tảng điều phối.

Ví dụ một Resource cho `orders-api`:

```text
service.name = orders-api
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
service.instance.id = orders-api-pod-7f9c
telemetry.sdk.language = java
```

Resource được gắn vào telemetry khi signal được tạo. Các span, metric data point hoặc log record phát ra từ cùng provider có thể dùng chung Resource. Nhờ đó, backend có thể nhóm dữ liệu theo `service.name`, lọc theo môi trường hoặc so sánh các phiên bản ứng dụng.

Resource không mô tả một request cụ thể. Request ID, user ID, order ID, URL thực tế và kết quả xử lý thuộc phạm vi span hoặc log record. Đưa các giá trị thay đổi theo từng request vào Resource sẽ làm mất ý nghĩa của service identity và có thể tăng số nhóm dữ liệu rất lớn.

## 2. Phân biệt Resource, instrumentation scope và signal attributes

Ba lớp metadata này bổ sung cho nhau:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Resource | Thực thể nào phát telemetry? | `service.name=orders-api`, `deployment.environment.name=production` |
| Instrumentation scope | Thành phần instrumentation nào tạo telemetry? | Tên và phiên bản thư viện instrumentation Spring Web hoặc thư viện nghiệp vụ |
| Signal attributes | Thao tác hoặc sự kiện cụ thể có đặc điểm gì? | `http.request.method=POST`, `http.response.status_code=500`, `app.order.channel=web` |

Ví dụ, một span HTTP có thể có Resource `service.name=orders-api`, instrumentation scope của HTTP server instrumentation và attributes `http.request.method=POST`, `http.route=/orders`. Resource nhận diện dịch vụ; scope nhận diện thành phần tạo dữ liệu; span attributes mô tả request.

Resource thường được dùng chung trong suốt vòng đời provider. Signal attributes thay đổi theo từng span, metric data point hoặc log record. Không đưa thuộc tính request vào Resource chỉ để có thể lọc dashboard.

## 3. Các Resource attributes quan trọng

Semantic conventions định nghĩa tên và ý nghĩa của nhiều resource attributes. Với dịch vụ Java/Spring Boot, nên bắt đầu bằng nhóm service identity:

| Attribute | Ví dụ | Cách sử dụng |
|---|---|---|
| `service.name` | `orders-api` | Tên logic ổn định của dịch vụ; nên được đặt rõ ràng. |
| `service.namespace` | `commerce` | Nhóm các dịch vụ thuộc cùng miền hoặc hệ thống. |
| `service.version` | `2.4.1` | Phiên bản ứng dụng đang triển khai. |
| `service.instance.id` | `orders-api-pod-7f9c` | Phân biệt các instance chạy đồng thời khi cần. |
| `deployment.environment.name` | `production` | Môi trường như development, staging hoặc production. |

Có thể bổ sung metadata về runtime và nền tảng nếu có ích cho điều tra:

| Nhóm | Ví dụ | Lưu ý |
|---|---|---|
| SDK | `telemetry.sdk.name`, `telemetry.sdk.language`, `telemetry.sdk.version` | Thông tin SDK tạo telemetry; SDK có thể tự cung cấp. |
| Process/runtime | `process.pid`, `process.runtime.name`, `process.runtime.version` | Hữu ích khi phân tích khác biệt giữa runtime hoặc process. |
| Host/OS | `host.name`, `os.type`, `os.version` | Chỉ thu thập khi cần và phù hợp chính sách môi trường. |
| Container | `container.id`, `container.name` | Phụ thuộc detector và môi trường container. |
| Kubernetes | `k8s.namespace.name`, `k8s.pod.name`, `k8s.deployment.name` | Phụ thuộc detector, quyền truy cập metadata và phiên bản conventions. |
| Cloud | `cloud.provider`, `cloud.region`, `cloud.availability_zone` | Mô tả nơi workload chạy nếu cần phân tích theo vùng. |

Không phải mọi SDK, agent hoặc Resource detector đều tự động cung cấp cùng một tập thuộc tính. Hãy kiểm tra dữ liệu thực tế được phát ra và chỉ bật detector cần thiết.

### 3.1. Chọn `service.name` ổn định

`service.name` là định danh logic của dịch vụ, nên giữ ổn định giữa các replica. Ví dụ, tất cả pod của dịch vụ xử lý đơn hàng có thể dùng `orders-api`. Không đặt `service.name` thành tên pod, hostname hoặc process ID, vì như vậy mỗi replica sẽ bị hiểu thành một dịch vụ riêng.

`service.instance.id` dùng để phân biệt các instance của cùng dịch vụ. Giá trị này nên duy nhất trong phạm vi các instance có thể chạy đồng thời. Có thể dùng UID do nền tảng cấp hoặc một định danh được tạo lúc khởi động. Không tạo instance ID mới cho mỗi request.

### 3.2. Chọn `service.version` có thể đối chiếu

Giá trị `service.version` nên khớp với phiên bản artifact/container image hoặc release mà nhóm dùng trong triển khai. Tránh các giá trị chung chung như `latest` nếu chúng không giúp xác định chính xác bản mã đang chạy. Khi triển khai canary hoặc rolling update, version giúp so sánh lỗi và latency giữa các bản.

### 3.3. Chọn tên môi trường thống nhất

`deployment.environment.name` nên dùng một bộ giá trị nhất quán trên toàn hệ thống, ví dụ `development`, `staging` và `production`. Tránh để mỗi nhóm dùng một cách viết như `prod`, `prd`, `live` và `production` cho cùng một môi trường nếu dashboard cần lọc chung.

## 4. Resource dùng chung cho traces, metrics và logs

OpenTelemetry có các provider tương ứng với từng signal. Khi ứng dụng tự khởi tạo SDK, hãy tạo Resource một lần và gắn Resource đó vào từng provider.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;

Resource applicationResource = Resource.builder()
    .put(AttributeKey.stringKey("service.name"), "orders-api")
    .put(AttributeKey.stringKey("service.namespace"), "commerce")
    .put(AttributeKey.stringKey("service.version"), "2.4.1")
    .put(AttributeKey.stringKey("deployment.environment.name"), "staging")
    .put(AttributeKey.stringKey("service.instance.id"), instanceId)
    .build();

Resource resource = Resource.getDefault().merge(applicationResource);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    // Add sampler, span processor and exporter for the deployment.
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    // Add metric reader and exporter for the deployment.
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    // Add log record processor and exporter when using OTel Logs SDK.
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
```

Đây là khung cấu hình minh họa cho phiên bản OpenTelemetry Java SDK có hỗ trợ Logs SDK. Cần thêm exporter, processor, metric reader và cấu hình lifecycle phù hợp trước khi dùng trong ứng dụng thật. Nếu ứng dụng không dùng OpenTelemetry Logs SDK mà ghi log ra stdout để Collector thu gom, `loggerProvider` không phải đường tạo log của ứng dụng; Resource cho log sẽ được gắn ở bước thu gom theo cấu hình Collector hoặc nền tảng.

`Resource.getDefault()` cung cấp các thuộc tính mặc định mà SDK hỗ trợ, chẳng hạn thông tin telemetry SDK. `merge(applicationResource)` kết hợp Resource mặc định với thuộc tính ứng dụng; khi cùng một key xuất hiện ở cả hai Resource, giá trị từ Resource được merge vào sau sẽ được ưu tiên. Do đó, ví dụ trên cho phép ứng dụng đặt service identity rõ ràng.

### 4.1. Không nhầm Resource SDK với Resource của mọi đường telemetry

Một ứng dụng có thể có nhiều đường dữ liệu:

- Traces được tạo bởi OpenTelemetry SDK và xuất qua OTLP.
- Metrics được tạo qua Micrometer `MeterRegistry` và xuất bằng registry riêng.
- Logs được ghi qua SLF4J/Logback ra stdout rồi Collector thu gom.

Resource gắn vào OpenTelemetry tracer provider không tự động áp dụng cho Micrometer registry độc lập hoặc log được Collector đọc từ stdout. Cần cấu hình service identity tương ứng ở mỗi đường. Khi Collector thu gom log hoặc metric ngoài SDK, có thể gắn Resource tại receiver hoặc processor theo kiến trúc; hãy bảo đảm các giá trị cuối cùng nhất quán với traces.

## 5. Cấu hình Resource qua biến môi trường

OpenTelemetry định nghĩa các biến môi trường chuẩn để cấu hình service identity và resource attributes trong các thành phần hỗ trợ cấu hình môi trường, chẳng hạn Java agent hoặc SDK autoconfigure.

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` đặt tên dịch vụ. Nếu `service.name` cũng được khai báo trong `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME` có độ ưu tiên cao hơn theo quy ước cấu hình OpenTelemetry.

`OTEL_RESOURCE_ATTRIBUTES` chứa các cặp key-value phân tách bằng dấu phẩy. Hãy dùng tên attribute đúng theo semantic conventions và kiểm tra cách escape giá trị nếu value chứa ký tự phân tách. Tránh đưa secret hoặc dữ liệu cá nhân vào biến resource.

### 5.1. Java agent

Khi chạy ứng dụng bằng OpenTelemetry Java agent, có thể truyền các biến môi trường trên vào process. Agent đọc cấu hình, kết hợp Resource mặc định và các resource detector được hỗ trợ rồi gắn Resource vào telemetry mà agent tạo.

Ví dụ khởi chạy:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Các biến exporter ở đây chỉ minh họa cách gửi telemetry đến Collector. Hãy kiểm tra protocol và các giá trị được phiên bản agent hỗ trợ. Endpoint không mã hóa chỉ phù hợp cho môi trường thử nghiệm được kiểm soát; production cần TLS, xác thực, quản lý secret và network policy.

### 5.2. SDK autoconfigure

Nếu ứng dụng tự quản lý SDK nhưng muốn dùng cấu hình môi trường, có thể dùng cơ chế OpenTelemetry SDK autoconfigure tương thích. Cơ chế này đọc các thuộc tính và biến môi trường được hỗ trợ để cấu hình Resource, sampler, exporter và provider.

Điểm cần phân biệt: các biến `OTEL_*` không tự động được đọc chỉ vì ứng dụng gọi `OpenTelemetrySdk.builder()` thủ công. Với SDK builder thuần, ứng dụng phải tạo Resource từ cấu hình của mình hoặc chủ động dùng autoconfigure. Không giả định biến môi trường đã có hiệu lực nếu chưa xác minh cách khởi tạo SDK.

### 5.3. Cấu hình trong Spring Boot

Trong Spring Boot, Resource có thể được cấu hình qua Java agent, OpenTelemetry autoconfigure hoặc cơ chế cấu hình của starter đang dùng. Tên property, cách tạo bean và thứ tự ưu tiên phụ thuộc phiên bản Spring Boot và thư viện tích hợp.

Nên chọn một nơi sở hữu service identity chính, ví dụ biến môi trường tại deployment hoặc cấu hình SDK tập trung. Nếu vừa cấu hình `service.name` trong agent vừa đặt tên khác trong bean SDK riêng, telemetry có thể chia thành hai nhóm service. Hãy kiểm tra resource ở cả traces, metrics và logs sau khi ứng dụng khởi động.

## 6. Resource detectors và metadata từ môi trường

Resource detector thu thập metadata từ runtime hoặc môi trường triển khai. Tùy SDK/agent và module được cài đặt, detector có thể đọc thông tin process, host, container, Kubernetes hoặc cloud.

### 6.1. Process và runtime

Thông tin process/runtime giúp nhận diện phiên bản JVM, process hoặc hệ điều hành. Chúng hữu ích khi điều tra sự cố chỉ xuất hiện trên một runtime hoặc node cụ thể. Cần nhớ process ID có thể được tái sử dụng và không thay thế một instance ID duy nhất trong toàn bộ hệ thống.

### 6.2. Container và Kubernetes

Trong môi trường container, các thuộc tính như container ID, pod name, namespace và deployment có thể giúp liên kết telemetry với workload. Detector có thể cần quyền truy cập metadata hoặc biến môi trường được nền tảng cung cấp. Chỉ bật các detector thực sự cần thiết; tránh cấp quyền quá rộng cho ứng dụng chỉ để lấy một vài thuộc tính.

### 6.3. Cloud và host

Cloud provider, region, availability zone hoặc host identity giúp phân tích sự cố theo vùng triển khai. Tuy nhiên, tên host, topology và metadata hạ tầng có thể là thông tin nội bộ. Cần xem xét phạm vi người dùng backend telemetry và chính sách chia sẻ dữ liệu trước khi xuất các thuộc tính này.

### 6.4. Tránh gắn metadata không đáng tin cậy

Không lấy các giá trị resource từ request header do client tùy ý gửi, query parameter hoặc payload. Những giá trị này không phải nguồn tin cậy cho service identity. Nếu cần ghi thông tin tenant hoặc khách hàng, hãy đặt ở signal attribute có kiểm soát và tuân thủ chính sách dữ liệu; không dùng chúng để thay thế `service.name`.

## 7. Resource trong kiến trúc nhiều dịch vụ

Mỗi dịch vụ nên có `service.name` riêng và nhất quán. Các dịch vụ cùng một miền có thể dùng chung `service.namespace`. Ví dụ:

| Dịch vụ | `service.namespace` | `service.name` | `service.version` |
|---|---|---|---|
| API đơn hàng | `commerce` | `orders-api` | `2.4.1` |
| Quản lý kho | `commerce` | `inventory-api` | `1.8.0` |
| Thanh toán | `commerce` | `payment-api` | `3.1.2` |

Khi request đi qua ba dịch vụ, trace context liên kết các span thành một trace. Resource của từng span vẫn nhận diện dịch vụ phát span đó. Không gán Resource của `orders-api` cho span do `inventory-api` tạo; mỗi process/service phải phát telemetry với identity của chính nó.

Trong môi trường canary, hai phiên bản của cùng service có thể cùng chạy. Giữ `service.name` giống nhau và thay `service.version` để so sánh hành vi giữa các phiên bản. `service.instance.id` phân biệt replica; không cần tạo service name mới cho từng pod.

## 8. Resource và Collector

Collector có thể nhận telemetry đã mang Resource hoặc bổ sung metadata tại pipeline. Resource processor thường được dùng để insert, update, upsert hoặc delete resource attributes theo chính sách của Collector distribution/version.

Ví dụ cấu hình minh họa thêm environment nếu nguồn chưa cung cấp:

```yaml
processors:
  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
```

Đây là đoạn cấu hình rút gọn để minh họa nguyên tắc; receiver, exporter và các component phải được khai báo đầy đủ theo bản phân phối Collector thực tế. `upsert` ghi hoặc thay thế giá trị của key; nếu môi trường đã được cấu hình ở ứng dụng, cần xác định nguồn nào là source of truth để tránh Collector vô tình ghi đè một giá trị chính xác.

Collector phù hợp để bổ sung metadata môi trường hoặc chuẩn hóa Resource khi thu gom nhiều nguồn. Tuy nhiên, service identity cốt lõi nên được cấu hình ngay tại ứng dụng/agent để dữ liệu có ý nghĩa từ lúc được tạo và vẫn đúng nếu gửi qua một đường khác.

## 9. Resource, cardinality và quyền riêng tư

Resource attributes thường có phạm vi rộng: mỗi tổ hợp Resource có thể tạo một nhóm dữ liệu riêng trong backend. Nếu thêm quá nhiều thuộc tính có giá trị thay đổi liên tục, dữ liệu sẽ khó nhóm và có thể làm tăng chi phí.

Các nguyên tắc thực hành:

- Dùng `service.name`, `service.namespace`, `service.version` và `deployment.environment.name` làm service identity cơ bản.
- Chỉ thêm `service.instance.id` khi cần phân biệt instance; dùng giá trị ổn định trong vòng đời instance.
- Không đưa request ID, user ID, order ID, email, token hoặc session ID vào Resource.
- Tránh dùng raw URL, query string, exception message hoặc payload làm Resource attributes.
- Kiểm tra host/container/Kubernetes/cloud metadata có cần thiết và có được phép xuất hay không.
- Giữ cùng quy ước service identity trên traces, metrics và logs.

Resource không phải nơi lưu tất cả thông tin để lọc dữ liệu. Dữ liệu theo request nên được ghi ở span/log attributes và được bảo vệ theo đúng chính sách; metric dimensions cần có cardinality thấp.

## 10. Kiểm thử Resource trên cả ba tín hiệu

Một cấu hình Resource chỉ được xem là đúng khi dữ liệu thực tế thể hiện đúng service identity. Hãy kiểm tra riêng từng đường.

### 10.1. Unit test cho Resource

Với SDK tự cấu hình, có thể tạo Resource trong test và xác minh các key quan trọng:

- `service.name` đúng với tên logic của ứng dụng.
- `service.namespace`, `service.version` và `deployment.environment.name` đúng theo môi trường test.
- `service.instance.id` có giá trị nếu thiết kế yêu cầu.
- Các giá trị theo request không xuất hiện trong Resource.
- Merge giữa default Resource và application Resource cho kết quả theo đúng ưu tiên mong muốn.

### 10.2. Integration test cho traces

Tạo một span, xuất qua in-memory exporter hoặc Collector test và kiểm tra Resource gắn với span. Kiểm tra `service.name`, version, environment và instrumentation scope. Khi bật Java agent, kiểm tra Resource agent tạo ra có bị xung đột với cấu hình ứng dụng hay không.

### 10.3. Integration test cho metrics

Ghi một phép đo và kiểm tra Resource đi kèm metric data point/resource metric. Nếu metrics dùng Micrometer registry, xác minh registry có cấu hình service identity tương đương. Đừng suy ra metrics đã đúng Resource chỉ vì traces có `service.name`.

### 10.4. Integration test cho logs

Nếu dùng OpenTelemetry Logs SDK, kiểm tra Resource gắn với log record được export. Nếu Collector thu gom stdout hoặc file, kiểm tra Resource được gắn tại receiver/processor và thống nhất với traces/metrics. Kiểm tra trace ID/span ID là log attributes/context; chúng không thay thế Resource.

### 10.5. Kiểm tra qua nhiều instance và phiên bản

Khởi chạy hai instance của cùng service và xác minh `service.name` giống nhau, `service.instance.id` khác nhau khi cần. Triển khai hai phiên bản để xác minh `service.version` phân biệt được bản chạy. Thực hiện truy vấn trên backend để bảo đảm traces, metrics và logs có thể lọc theo cùng service identity.

## 11. Quy trình cấu hình Resource cho dịch vụ Spring Boot

1. **Xác định service identity.** Chọn `service.name`, namespace, version và environment theo quy ước chung của tổ chức.
2. **Xác định nguồn cấu hình.** Chọn biến môi trường, Java agent, SDK autoconfigure hoặc bean SDK làm nguồn sở hữu chính.
3. **Kết hợp default Resource.** Giữ metadata SDK/runtime hữu ích và bổ sung service attributes do ứng dụng kiểm soát.
4. **Chia sẻ Resource giữa providers.** Nếu tự cấu hình SDK, gắn cùng Resource vào tracer, meter và logger provider.
5. **Cấu hình đường tích hợp riêng.** Đặt service identity cho Micrometer registry hoặc log collection nếu chúng không dùng cùng OTel SDK provider.
6. **Đánh giá detectors.** Chỉ bật process, host, container, Kubernetes hoặc cloud detector cần thiết.
7. **Kiểm tra Collector.** Xác định processor nào bổ sung hoặc ghi đè Resource; giữ một source of truth cho mỗi key.
8. **Kiểm thử dữ liệu đầu cuối.** Đối chiếu Resource của traces, metrics và logs trong backend ở staging trước khi triển khai rộng.

## 12. Những nhầm lẫn thường gặp

- **Resource và span attributes giống nhau.** Resource mô tả thực thể phát dữ liệu; span attributes mô tả thao tác cụ thể.
- **`service.name` phải khác nhau giữa các pod.** `service.name` là tên logic chung; `service.instance.id` phân biệt các instance.
- **Đặt Resource cho tracer provider là đủ cho mọi signal.** Micrometer registry độc lập và logs thu gom từ stdout cần được cấu hình Resource trên đường riêng.
- **Biến môi trường luôn được SDK builder đọc.** SDK builder thủ công không tự động đọc mọi biến `OTEL_*`; cần dùng autoconfigure hoặc tạo Resource bằng mã.
- **Collector nên là nơi duy nhất đặt service identity.** Nên cấu hình identity ở nguồn; Collector có thể bổ sung hoặc chuẩn hóa metadata theo chính sách.
- **Có thể đưa request ID hoặc user ID vào Resource để dễ tìm.** Những giá trị này thuộc phạm vi request và không phù hợp với Resource.
- **Resource detector luôn có sẵn mọi metadata.** Detector phụ thuộc thành phần, phiên bản, quyền truy cập và môi trường triển khai.

## 13. Checklist tự đánh giá

- [ ] Tôi phân biệt được Resource, instrumentation scope và signal attributes.
- [ ] Tôi có `service.name` ổn định cho từng dịch vụ.
- [ ] `service.version` và `deployment.environment.name` có giá trị nhất quán.
- [ ] `service.instance.id` phân biệt instance khi cần và không thay đổi theo request.
- [ ] Tôi kết hợp default Resource với application Resource có kiểm soát.
- [ ] Traces, metrics và logs có cùng service identity dù có thể dùng các đường export khác nhau.
- [ ] Tôi hiểu sự khác nhau giữa Java agent, SDK autoconfigure và SDK builder thủ công.
- [ ] Resource detectors chỉ thu thập metadata cần thiết và được phép.
- [ ] Collector không ghi đè nhầm service identity từ ứng dụng.
- [ ] Tôi đã kiểm tra Resource trên dữ liệu thực tế của cả ba signal.

## Kết luận

Resource cung cấp danh tính và metadata chung của thực thể phát telemetry. Trong ứng dụng Java/Spring Boot, cần cấu hình service name, namespace, version và environment ổn định; kết hợp default Resource với metadata từ ứng dụng hoặc runtime; và gắn cùng Resource vào các provider của OpenTelemetry SDK. Khi metrics dùng Micrometer registry hoặc logs được thu gom từ stdout, cần cấu hình service identity trên đường riêng thay vì giả định Resource của tracer provider tự lan sang mọi tín hiệu. Kiểm thử Resource trong backend cho traces, metrics và logs giúp bảo đảm dữ liệu có thể được nhóm, lọc và đối chiếu nhất quán khi chẩn đoán hệ thống nhiều dịch vụ.
