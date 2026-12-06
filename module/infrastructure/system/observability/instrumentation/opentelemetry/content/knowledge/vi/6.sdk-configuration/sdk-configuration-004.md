# OTEL_SERVICE_NAME và OTEL_RESOURCE_ATTRIBUTES

Một trace hoặc metric chỉ thực sự hữu ích khi người vận hành biết dữ liệu đến từ dịch vụ nào, phiên bản nào và môi trường nào. OpenTelemetry biểu diễn danh tính này bằng **Resource**. Trong Java/Spring Boot, hai biến môi trường thường dùng để cấu hình Resource là `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES`.

`OTEL_SERVICE_NAME` đặt tên dịch vụ thông qua thuộc tính chuẩn `service.name`. `OTEL_RESOURCE_ATTRIBUTES` bổ sung các thuộc tính Resource khác, chẳng hạn namespace, phiên bản, môi trường triển khai và định danh instance. Khi được cấu hình đúng, traces, metrics và logs có thể được nhóm theo cùng một service identity trong backend, giúp so sánh các replica và khoanh vùng sự cố.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào cách cấu hình hai biến này cho Java/Spring Boot, cách chúng được áp dụng bởi Java agent hoặc SDK autoconfigure, và cách đặt Resource khi ứng dụng tự khởi tạo SDK.

## 1. Resource cho biết telemetry đến từ đâu

Resource là tập thuộc tính mô tả thực thể phát ra telemetry. Một thực thể có thể là một dịch vụ đang chạy, một tiến trình, một container hoặc một thành phần hạ tầng. Resource được gắn vào telemetry trong suốt quá trình xuất, vì vậy người vận hành có thể lọc và nhóm dữ liệu theo nguồn phát.

Ví dụ, một ứng dụng thương mại điện tử có thể phát ra dữ liệu với Resource:

```text
service.name = orders-api
service.namespace = commerce
service.version = 1.4.0
deployment.environment.name = staging
service.instance.id = 8d6d...
```

Các thuộc tính này trả lời những câu hỏi khác nhau:

- `service.name`: dịch vụ logic nào đang phát telemetry?
- `service.namespace`: dịch vụ thuộc nhóm hoặc miền nào?
- `service.version`: phiên bản phần mềm nào đang chạy?
- `deployment.environment.name`: dịch vụ đang chạy trong môi trường nào?
- `service.instance.id`: instance cụ thể nào đã phát dữ liệu?

`service.name` thường giống nhau giữa các replica của cùng một dịch vụ. `service.instance.id` cần phân biệt từng instance đang chạy. Nếu mọi pod đều dùng một `service.instance.id` giống nhau, người vận hành khó phân biệt replica phát sinh lỗi. Ngược lại, nếu mỗi request tạo một instance ID mới, dữ liệu sẽ bị phân mảnh và không phản ánh đúng vòng đời của tiến trình.

### 1.1 Resource khác span attributes như thế nào?

Resource mô tả nguồn phát, còn span attributes mô tả một thao tác cụ thể. Hai lớp có mục đích khác nhau:

| Loại dữ liệu | Ví dụ | Phạm vi |
|---|---|---|
| Resource | `service.name=orders-api` | Mọi telemetry được phát bởi service resource đó |
| Resource | `service.version=1.4.0` | Phiên bản của tiến trình hoặc dịch vụ |
| Span attribute | `http.request.method=POST` | Một thao tác HTTP cụ thể |
| Span attribute | `checkout.result=success` | Kết quả của một bước nghiệp vụ |
| Metric attribute | `checkout.result=success` | Nhóm các phép đo theo một tập kết quả hữu hạn |

Không nên đưa dữ liệu thay đổi theo từng request như user ID, order ID, request ID hoặc session ID vào Resource. Những giá trị này không mô tả danh tính ổn định của tiến trình và có thể làm tăng cardinality khi dùng trong metrics. Hãy đặt chúng ở span hoặc log khi thực sự cần và đã kiểm soát dữ liệu nhạy cảm.

## 2. Vai trò của hai biến môi trường

### 2.1 OTEL_SERVICE_NAME

`OTEL_SERVICE_NAME` đặt giá trị cho thuộc tính Resource `service.name`. Đây là tên logic của dịch vụ mà người vận hành muốn nhận diện trong traces, metrics và logs.

Ví dụ:

```bash
OTEL_SERVICE_NAME=orders-api
```

Một vài nguyên tắc đặt tên:

- Dùng tên ổn định và nhất quán trong tất cả replica của cùng một service.
- Dùng tên phân biệt giữa các dịch vụ có trách nhiệm khác nhau, ví dụ `orders-api`, `inventory-api`, `payment-api`.
- Không gắn hostname, pod ID, request ID hoặc môi trường vào `service.name` nếu các giá trị đó thay đổi theo instance hoặc deployment.
- Không dùng tên Collector làm `service.name` cho ứng dụng; Collector có Resource riêng của nó.

Nếu không cấu hình `service.name`, SDK hoặc instrumentation có thể dùng tên mặc định như `unknown_service` hoặc một biến thể chứa tên executable, tùy cách khởi tạo. Khi đó dashboard dễ gom nhiều ứng dụng vào một tên chung. Nên cấu hình tên dịch vụ tường minh và xác minh giá trị thực tế trong backend.

### 2.2 OTEL_RESOURCE_ATTRIBUTES

`OTEL_RESOURCE_ATTRIBUTES` nhận danh sách cặp `key=value`, phân tách bằng dấu phẩy. Mỗi cặp tạo một thuộc tính Resource. Ví dụ:

```bash
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

Kết hợp với `OTEL_SERVICE_NAME`:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

Kết quả mong muốn là Resource có `service.name=orders-api`, `service.namespace=commerce`, `service.version=1.4.0` và `deployment.environment.name=staging`.

Dấu phẩy là ký tự phân tách các cặp, vì vậy hãy giữ giá trị đơn giản, không chứa dấu phẩy chưa được mã hóa. Không đặt khoảng trắng tùy tiện quanh dấu `=` hoặc dấu phẩy. Với giá trị chứa ký tự đặc biệt, tuân thủ quy tắc percent-encoding của định dạng biến môi trường OpenTelemetry thay vì tự tách chuỗi trong mã ứng dụng.

### 2.3 Quy tắc ưu tiên giữa hai biến

Nếu `service.name` xuất hiện trong `OTEL_RESOURCE_ATTRIBUTES` đồng thời `OTEL_SERVICE_NAME` cũng được đặt, `OTEL_SERVICE_NAME` có độ ưu tiên cao hơn và quyết định giá trị `service.name`.

Ví dụ:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-orders,service.namespace=commerce
```

Trong cấu hình này, service name hiệu lực là `orders-api`; `service.namespace=commerce` vẫn được giữ lại. Dù có quy tắc ưu tiên, cách cấu hình dễ hiểu nhất là đặt `service.name` ở `OTEL_SERVICE_NAME` và dùng `OTEL_RESOURCE_ATTRIBUTES` cho các thuộc tính Resource còn lại. Tránh khai báo cùng một thuộc tính ở nhiều nơi nếu không có lý do tương thích cụ thể.

## 3. Thiết kế bộ thuộc tính Resource cho Java/Spring Boot

Một Resource tốt cần nhận diện dịch vụ logic, phiên bản, môi trường và instance mà không trộn các thông tin có vòng đời khác nhau.

| Thuộc tính | Ví dụ | Cách chọn |
|---|---|---|
| `service.name` | `orders-api` | Tên logic ổn định của service |
| `service.namespace` | `commerce` | Nhóm dịch vụ hoặc miền nghiệp vụ |
| `service.version` | `1.4.0` | Phiên bản ứng dụng đang triển khai |
| `deployment.environment.name` | `production` | Tên môi trường triển khai |
| `service.instance.id` | UUID hoặc Pod UID | Giá trị duy nhất cho từng instance |
| `host.name` | `node-17` | Host chạy tiến trình, nếu cần và được phát hiện đáng tin cậy |
| `k8s.namespace.name` | `commerce-prod` | Namespace Kubernetes |
| `k8s.pod.name` | `orders-api-7c9...` | Pod cụ thể, nếu có Kubernetes resource detector |

Không phải ứng dụng nào cũng cần khai báo tất cả các thuộc tính. Chỉ thêm thuộc tính khi nó giúp phân loại, chẩn đoán hoặc quản trị dữ liệu. Một số thuộc tính môi trường có thể được bổ sung bởi resource detector; cần kiểm tra để tránh khai báo trùng hoặc ghi đè ngoài chủ đích.

### 3.1 Chọn service.name

Tên dịch vụ phải phản ánh đơn vị triển khai logic mà nhóm vận hành quản lý. Nếu `orders-api` có nhiều replica, tất cả replica nên dùng cùng tên này. Khi một request đi qua `orders-api`, `inventory-api` và `payment-api`, trace sẽ chứa span từ nhiều service resource khác nhau nhưng có thể cùng một Trace ID nhờ context propagation.

Không nên đặt tên service theo instance, chẳng hạn `orders-api-pod-1`, `orders-api-pod-2`. Cách đó làm backend coi từng replica là một service riêng và khiến biểu đồ tổng hợp toàn bộ dịch vụ khó sử dụng. Dùng `service.instance.id` hoặc thuộc tính Kubernetes để phân biệt instance.

### 3.2 Chọn service.version

`service.version` nên phản ánh phiên bản phần mềm đang chạy, chẳng hạn phiên bản phát hành, build version hoặc image tag đã được chuẩn hóa. Không nên thay đổi nó theo mỗi lần khởi động nếu mã nguồn và artifact không thay đổi. Khi rollout nhiều phiên bản song song, Resource cho phép so sánh lỗi và latency theo version.

### 3.3 Chọn deployment.environment.name

Dùng các tên môi trường ổn định như `development`, `test`, `staging`, `production`. Tên phải được thống nhất giữa các service để dashboard và truy vấn có thể lọc cùng một môi trường. Không dùng tên pod hoặc hostname làm tên môi trường.

Semantic convention hiện hành dùng `deployment.environment.name`. Nếu hệ thống cũ đang phát thuộc tính `deployment.environment`, cần xem đó là quy ước cũ/deprecated và có kế hoạch chuyển đổi đồng bộ giữa instrumentation, Collector, backend và dashboard. Không phát cả hai thuộc tính với ý nghĩa khác nhau.

### 3.4 Chọn service.instance.id

`service.instance.id` phân biệt các instance của cùng một service. Giá trị cần duy nhất trong phạm vi các instance của service và ổn định trong vòng đời instance. Trong Kubernetes, Pod UID thường là nguồn phù hợp hơn Pod name vì tên pod có thể được tái sử dụng sau khi pod bị xóa. Trong ứng dụng độc lập, có thể tạo UUID một lần khi tiến trình khởi động và giữ nguyên trong suốt vòng đời đó.

Không dùng một giá trị mới cho mỗi request. Cũng không nên dùng một giá trị cố định chung cho mọi replica.

## 4. Cấu hình biến môi trường khi chạy Java

Biến môi trường phải tồn tại trong môi trường của tiến trình Java trước khi SDK hoặc Java agent khởi tạo. Việc gán biến trong một terminal không tự cập nhật các tiến trình đã chạy từ trước.

### 4.1 Linux hoặc macOS

```bash
export OTEL_SERVICE_NAME="orders-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"

java -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Java agent đọc cấu hình môi trường khi khởi tạo. Nếu dùng SDK autoconfigure trong ứng dụng, các biến này cũng được đọc trong quá trình autoconfigure.

### 4.2 Windows PowerShell

```powershell
$env:OTEL_SERVICE_NAME = "orders-api"
$env:OTEL_RESOURCE_ATTRIBUTES = "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"

java -javaagent:C:\otel\opentelemetry-javaagent.jar -jar app.jar
```

Cú pháp `$env:` chỉ đặt biến trong phiên PowerShell hiện tại và các tiến trình con được khởi chạy từ phiên đó. Nếu chạy ứng dụng qua IDE hoặc Windows Service, cần đặt biến trong cấu hình chạy hoặc cấu hình service tương ứng.

### 4.3 Docker Compose

Có thể khai báo Resource trực tiếp trong môi trường container:

```yaml
services:
  orders-api:
    image: example/orders-api:1.4.0
    environment:
      OTEL_SERVICE_NAME: orders-api
      OTEL_RESOURCE_ATTRIBUTES: "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"
    ports:
      - "8080:8080"
```

Giữ danh sách trên một dòng để tránh khoảng trắng ngoài ý muốn quanh các cặp `key=value`.

Nếu dùng Java agent trong image, bảo đảm file agent tồn tại và lệnh khởi chạy thực sự nạp agent. Chỉ khai báo hai biến môi trường không tự tạo telemetry nếu ứng dụng chưa có SDK hoặc instrumentation.

### 4.4 Kubernetes Deployment

Ví dụ sau đặt tên service và các thuộc tính triển khai trong Pod template. Pod UID được lấy từ Downward API để làm instance identity:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: example/orders-api:1.4.0
          env:
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: OTEL_SERVICE_NAME
              value: orders-api
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production,service.instance.id=$(POD_UID)"
```

Kubernetes hỗ trợ tham chiếu biến môi trường đã khai báo trước bằng cú pháp `$(VAR_NAME)` trong giá trị env. Vì vậy, `POD_UID` được đặt trước `OTEL_RESOURCE_ATTRIBUTES`. Khi triển khai thực tế, cần kiểm tra cấu hình agent/SDK và Resource đầu ra để xác nhận Pod UID đã được thay thế đúng.

Không cần đưa Pod name vào `service.name`. Nếu cần tra cứu theo Kubernetes namespace, pod hoặc node, dùng resource detector hoặc khai báo các thuộc tính Kubernetes tương ứng, tránh nhồi tất cả thông tin instance vào service name.

## 5. Hai cách áp dụng biến môi trường trong Java

Điểm quan trọng là biến môi trường được đọc bởi thành phần khởi tạo SDK. Java agent và SDK autoconfigure thường đọc cấu hình này; một SDK được tạo thủ công bằng builder thuần không tự động phân tích mọi biến môi trường.

### 5.1 Java agent

Khi chạy với OpenTelemetry Java agent, agent khởi tạo SDK và instrumentation. Các biến `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` là một phần cấu hình runtime của agent.

```bash
export OTEL_SERVICE_NAME="orders-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector:4317"

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Agent sử dụng service identity để gắn Resource cho telemetry do các instrumentation được agent quản lý phát ra. Nếu mã ứng dụng dùng global OpenTelemetry API, telemetry thủ công cũng có thể đi vào cùng SDK và dùng cùng cấu hình Resource.

Không tạo một `OpenTelemetrySdk` độc lập bên trong ứng dụng chỉ để đọc lại các biến này nếu agent đã sở hữu SDK. Làm như vậy có thể khiến telemetry tự động và telemetry thủ công đi vào hai pipeline khác nhau.

### 5.2 SDK autoconfigure

Nếu không dùng Java agent nhưng muốn SDK đọc cấu hình từ environment, có thể dùng OpenTelemetry SDK autoconfigure. Ví dụ khởi tạo:

Thành phần này được cung cấp bởi artifact `opentelemetry-sdk-extension-autoconfigure`; quản lý phiên bản bằng OpenTelemetry BOM cùng dòng với API, SDK và exporter.

```java
import io.opentelemetry.sdk.autoconfigure.AutoConfiguredOpenTelemetrySdk;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk sdk =
    AutoConfiguredOpenTelemetrySdk.initialize()
        .getOpenTelemetrySdk();
```

SDK autoconfigure đọc các thuộc tính cấu hình như service name, resource attributes, exporter, sampler và propagator theo cấu hình được hỗ trợ bởi phiên bản thư viện. Vì vậy, hai biến môi trường có thể được sử dụng mà không cần tự phân tích chuỗi trong mã ứng dụng.

Khi dùng autoconfigure, cần quản lý vòng đời SDK và đóng SDK khi ứng dụng dừng. Trong Spring Boot, có thể đăng ký instance này thành bean và cấu hình destroy method để shutdown đúng lúc. Tránh gọi `initialize()` nhiều lần trong cùng một tiến trình.

### 5.3 SDK builder thuần và Resource khai báo trong mã

Nếu ứng dụng tự ghép các provider bằng `OpenTelemetrySdk.builder()`, các biến môi trường không tự động được đọc chỉ vì chúng tồn tại trong process environment. Cần tự tạo Resource và gắn nó vào từng provider, hoặc chuyển sang SDK autoconfigure.

Ví dụ tạo Resource bằng API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

Sau đó gắn cùng Resource vào các provider:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(serviceResource)
    .addSpanProcessor(spanProcessor)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(serviceResource)
    .registerMetricReader(metricReader)
    .build();
```

Nếu có LoggerProvider, cũng gắn cùng Resource vào provider đó. Cách này giúp traces, metrics và logs có cùng service identity. Khi cấu hình Resource trong code, nên lấy giá trị từ cấu hình ứng dụng hoặc deployment environment theo một nguồn có kiểm soát; tránh hard-code giá trị production trong mã nguồn dùng chung cho mọi môi trường.

### 5.4 Tránh trộn nhiều nguồn cấu hình

Một ứng dụng có thể nhận cấu hình từ environment, file cấu hình, system properties và mã Java. Nếu nhiều nguồn cùng khai báo `service.name` hoặc các thuộc tính khác, cần hiểu thứ tự ưu tiên của thành phần autoconfigure đang dùng. Không nên giả định thứ tự merge của SDK builder thuần giống với Java agent hoặc autoconfigure.

Quy tắc thực tế:

- Chọn một nơi chịu trách nhiệm chính cho service identity.
- Đặt `OTEL_SERVICE_NAME` trong môi trường triển khai.
- Dùng `OTEL_RESOURCE_ATTRIBUTES` cho các thuộc tính Resource bổ sung.
- Nếu dùng SDK builder thuần, tạo Resource rõ ràng và gắn vào từng provider.
- Tránh đặt cùng một thuộc tính ở nhiều lớp cấu hình nếu không có mục tiêu override cụ thể.
- Xác minh Resource thực tế sau khi ứng dụng khởi động.

## 6. Resource detector và thuộc tính từ runtime

Ngoài hai biến môi trường, SDK hoặc Java agent có thể dùng resource detector để thu thập thông tin từ runtime. Ví dụ có thể phát hiện process, host, container hoặc Kubernetes metadata tùy instrumentation và detector được bật.

Resource detector giúp bổ sung thông tin môi trường mà không cần mã ứng dụng tự đọc từng biến. Tuy nhiên, không phải mọi detector đều được bật mặc định hoặc có sẵn trong mọi bản phân phối. Cần kiểm tra tài liệu của phiên bản Java agent/autoconfigure đang dùng và xác nhận Resource thực tế.

Một số nguyên tắc khi kết hợp detector với environment attributes:

- Dùng `OTEL_SERVICE_NAME` để xác định service name rõ ràng.
- Dùng `OTEL_RESOURCE_ATTRIBUTES` cho namespace, version, environment và instance ID nếu deployment cung cấp chúng.
- Dùng detector cho thông tin host/container/Kubernetes khi cần và khi detector có hỗ trợ.
- Tránh tạo hai giá trị mâu thuẫn cho cùng một thuộc tính.
- Không đưa biến bí mật, credential hoặc token vào Resource.

Resource là metadata đi kèm dữ liệu telemetry và có thể được lưu trữ, lập chỉ mục hoặc hiển thị trong backend. Vì vậy, chỉ đưa các giá trị phù hợp để chia sẻ trong hệ thống quan sát.

## 7. Xác minh Resource sau khi khởi tạo

Không nên chỉ kiểm tra biến môi trường đã được khai báo hay chưa. Cần xác minh giá trị cuối cùng mà SDK phát ra.

Có thể kiểm tra qua một span thử nghiệm và xem Resource của SpanData trong unit test:

```java
SpanData spanData = exporter.getFinishedSpanItems().get(0);

String serviceName = spanData.getResource()
    .getAttribute(AttributeKey.stringKey("service.name"));

assertThat(serviceName).isEqualTo("orders-api");
```

Với môi trường chạy thật, có thể xác minh bằng các cách:

1. Gửi một request thử để ứng dụng tạo span.
2. Xem span trong backend hoặc trace explorer.
3. Kiểm tra Resource attributes có `service.name`, `service.namespace`, `service.version` và môi trường đúng không.
4. Kiểm tra các replica có cùng service name nhưng instance ID khác nhau.
5. Kiểm tra metric và log có cùng service identity với trace.

Khi dùng Collector, có thể tạm thời dùng exporter debug trong môi trường phát triển để quan sát Resource sau receiver/processor. Trong production, tránh in toàn bộ telemetry chứa dữ liệu nhạy cảm vào log; chỉ bật chẩn đoán phù hợp và có thời hạn.

## 8. Chẩn đoán lỗi cấu hình

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Backend hiển thị `unknown_service` | Thiếu `OTEL_SERVICE_NAME` hoặc cấu hình không được thành phần khởi tạo SDK đọc | Kiểm tra process environment và loại SDK/agent đang chạy |
| Service name khác giá trị mong muốn | `OTEL_SERVICE_NAME` ghi đè `service.name` trong resource attributes hoặc có nguồn cấu hình khác | Kiểm tra precedence và Resource đầu ra |
| Không thấy namespace/version/environment | Chuỗi `OTEL_RESOURCE_ATTRIBUTES` sai cú pháp hoặc biến không được truyền vào container | Kiểm tra danh sách key=value và environment của tiến trình |
| Tất cả replica hiện thành các service khác nhau | Đưa pod/hostname vào `service.name` | Dùng một service name chung, phân biệt replica bằng `service.instance.id` |
| Không phân biệt được replica | `service.instance.id` bị bỏ trống hoặc dùng chung | Dùng ID duy nhất theo vòng đời instance |
| Resource của traces và metrics khác nhau | Các provider được cấu hình với Resource khác nhau | Dùng cùng Resource khi tạo các provider |
| Biến môi trường đã đặt nhưng Resource không đổi | SDK builder thuần không tự đọc environment | Dùng autoconfigure hoặc tự tạo Resource và gắn vào provider |
| Thuộc tính bị trùng hoặc không thống nhất | Environment, detector và code cùng đặt một key | Chọn một nguồn sở hữu và kiểm tra thứ tự merge |

Một số lệnh kiểm tra process environment có thể hỗ trợ chẩn đoán:

Linux/macOS:

```bash
printenv OTEL_SERVICE_NAME
printenv OTEL_RESOURCE_ATTRIBUTES
```

PowerShell:

```powershell
$env:OTEL_SERVICE_NAME
$env:OTEL_RESOURCE_ATTRIBUTES
```

Những lệnh này chỉ xác nhận giá trị trong môi trường shell hiện tại. Nếu ứng dụng được khởi chạy bởi IDE, container runtime, Kubernetes hoặc service manager, cần kiểm tra cấu hình môi trường tại đúng nơi tạo tiến trình.

## 9. Quy trình cấu hình cho một dịch vụ Spring Boot

Khi đưa một dịch vụ vào hệ thống quan sát, có thể thực hiện theo trình tự sau:

1. **Đặt service identity.** Chọn `service.name` ổn định và không phụ thuộc replica.
2. **Xác định metadata triển khai.** Chọn `service.namespace`, `service.version`, `deployment.environment.name` và `service.instance.id` khi cần.
3. **Chọn cơ chế khởi tạo.** Dùng Java agent, SDK autoconfigure hoặc SDK builder thuần; xác định rõ ai sở hữu SDK.
4. **Truyền cấu hình đúng môi trường.** Đặt biến ở shell, IDE, container hoặc Pod template nơi tiến trình Java được khởi chạy.
5. **Kiểm tra precedence.** Đảm bảo `OTEL_SERVICE_NAME` là nguồn chính của `service.name`; không khai báo trùng nếu không cần override.
6. **Kiểm tra Resource thực tế.** Quan sát span, metric và log record để xác nhận các thuộc tính được áp dụng.
7. **So sánh giữa replica.** Các instance của cùng service dùng chung `service.name`, nhưng có `service.instance.id` riêng.
8. **Duy trì tính nhất quán.** Đồng bộ tên service, namespace, version và environment giữa các dịch vụ để truy vấn xuyên hệ thống dễ hiểu.

Khi Resource được thiết kế tốt, người vận hành có thể lọc telemetry theo dịch vụ, môi trường, phiên bản và instance mà không phải suy đoán nguồn phát. `OTEL_SERVICE_NAME` cung cấp danh tính logic của service; `OTEL_RESOURCE_ATTRIBUTES` bổ sung metadata triển khai. Cả hai cần được áp dụng bởi đúng cơ chế khởi tạo SDK và được xác minh ở dữ liệu đầu ra để traces, metrics và logs của Java/Spring Boot có ngữ cảnh thống nhất.
