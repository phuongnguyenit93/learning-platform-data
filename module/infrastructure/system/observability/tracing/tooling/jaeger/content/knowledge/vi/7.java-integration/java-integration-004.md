# Chọn endpoint và giao thức OTLP phù hợp với Java agent hoặc SDK đang dùng

Ứng dụng Java gửi distributed trace đến Jaeger v2 thông qua OpenTelemetry Protocol (OTLP). Khi cấu hình exporter, cần chọn đúng giao thức, địa chỉ receiver và endpoint theo cách Java agent hoặc OpenTelemetry SDK diễn giải cấu hình. Một cấu hình sai thường khiến ứng dụng vẫn chạy bình thường nhưng trace không xuất hiện trong Jaeger.

Jaeger v2 nhận OTLP qua hai giao thức chính: gRPC trên cổng 4317 và HTTP trên cổng 4318. Java agent và Java SDK đều có thể xuất trace qua OTLP/gRPC hoặc OTLP/HTTP Protobuf. Giao thức phù hợp phụ thuộc vào hạ tầng mạng, proxy, TLS, cách đóng gói ứng dụng và cấu hình receiver ở Jaeger. Bên cạnh đó, endpoint dùng chung và endpoint riêng cho traces có quy tắc nối đường dẫn khác nhau khi sử dụng HTTP.

Bài học này giúp bạn chọn giao thức cho Java agent hoặc SDK, cấu hình bằng biến môi trường và system property, khai báo exporter trong mã Java, chọn hostname đúng khi chạy bằng Docker/Kubernetes, kiểm tra TLS và xử lý các lỗi thường gặp khi trace không đến Jaeger.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt OTLP/gRPC và OTLP/HTTP Protobuf.
- Chọn cổng 4317 hoặc 4318 theo giao thức receiver của Jaeger v2.
- Cấu hình Java agent bằng biến môi trường hoặc system property.
- Phân biệt endpoint OTLP dùng chung với endpoint riêng cho traces.
- Cấu hình exporter OTLP trong OpenTelemetry Java SDK.
- Chọn địa chỉ phù hợp khi Java chạy trên host, Docker hoặc Kubernetes.
- Nhận biết các yêu cầu về HTTP/2, TLS, chứng thư và NetworkPolicy.
- Chẩn đoán lỗi sai giao thức, sai đường dẫn, DNS, port hoặc cấu hình sampling.

## 1. Luồng kết nối Java đến Jaeger

Java agent hoặc SDK tạo span và xuất chúng đến OTLP receiver. Jaeger tiếp nhận span qua pipeline collector, xử lý rồi ghi vào storage. Query API và Jaeger UI đọc dữ liệu từ storage để người vận hành tìm kiếm trace.

```mermaid
flowchart LR
    A["Java application"] --> B["OpenTelemetry Java Agent / SDK"]
    B -->|"OTLP/gRPC :4317"| C["Jaeger v2 OTLP receiver"]
    B -->|"OTLP/HTTP :4318/v1/traces"| C
    C --> D["Collector pipeline"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query / UI :16686"]
```

Cần phân biệt endpoint ingest và endpoint truy vấn:

| Endpoint | Mục đích |
|---|---|
| `localhost:4317` | Nhận OTLP/gRPC |
| `http://localhost:4318/v1/traces` | Nhận OTLP/HTTP cho traces |
| `http://localhost:16686` | Jaeger UI và HTTP Query API |
| `localhost:16685` | QueryService gRPC |

Java exporter phải gửi đến receiver OTLP, thường là cổng 4317 hoặc 4318. Cổng 16686 dùng để mở giao diện và truy vấn; không phải cổng nhận trace. Việc ứng dụng kết nối được đến UI không chứng minh exporter đã cấu hình đúng.

Trong cấu hình Jaeger v2, OTLP receiver phải được khai báo và kích hoạt trong traces pipeline. Nếu dùng cấu hình tùy chỉnh, hãy xác nhận receiver gRPC hoặc HTTP tương ứng đang lắng nghe và được publish qua Service, container port hoặc NetworkPolicy.

## 2. So sánh OTLP/gRPC và OTLP/HTTP

Hai giao thức cùng vận chuyển dữ liệu OTLP nhưng khác cách truyền tải và cách cấu hình endpoint.

| Tiêu chí | OTLP/gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Cổng Jaeger mặc định | 4317 | 4318 |
| Giao thức truyền tải | gRPC trên HTTP/2 | HTTP, thường dùng Protobuf nhị phân |
| Endpoint trace | Địa chỉ receiver, ví dụ `http://jaeger:4317` | Đường dẫn `/v1/traces`, ví dụ `http://jaeger:4318/v1/traces` |
| Yêu cầu mạng | Cần hỗ trợ HTTP/2 và gRPC | Dễ đi qua hạ tầng HTTP proxy hơn nếu proxy hỗ trợ endpoint |
| Đặc điểm vận hành | Một kết nối gRPC có thể phục vụ export liên tục | Request HTTP POST theo OTLP/HTTP |
| Trường hợp phù hợp | Mạng nội bộ hỗ trợ gRPC/HTTP2, kết nối collector ổn định | Hạ tầng ưu tiên HTTP, proxy hoặc gateway chỉ hỗ trợ HTTP |

### Khi nào chọn gRPC?

Chọn OTLP/gRPC khi:

- Java application và Jaeger collector nằm trong mạng nội bộ hỗ trợ HTTP/2.
- Hạ tầng proxy, ingress hoặc service mesh cho phép gRPC đi qua đúng cách.
- Bạn muốn dùng endpoint gRPC tiêu chuẩn của Jaeger trên cổng 4317.
- Các ứng dụng và thư viện đã được chuẩn hóa theo gRPC.

gRPC yêu cầu đường truyền HTTP/2 hoạt động xuyên suốt. Một proxy chỉ hỗ trợ HTTP/1.1 hoặc cấu hình ingress không bật gRPC có thể làm kết nối thất bại dù TCP port vẫn mở. Với kết nối không mã hóa trong môi trường local, endpoint thường có dạng `http://localhost:4317`; khi dùng TLS, cấu hình endpoint và chứng thư phải khớp với receiver.

### Khi nào chọn HTTP Protobuf?

Chọn OTLP/HTTP Protobuf khi:

- Hạ tầng đã có HTTP proxy hoặc gateway hỗ trợ POST đến OTLP endpoint.
- Muốn kiểm tra request bằng công cụ HTTP quen thuộc.
- Mạng không thuận tiện cho gRPC/HTTP2.
- Các nền tảng runtime và SDK đã được cấu hình chuẩn hóa theo OTLP/HTTP.

OTLP/HTTP Protobuf gửi dữ liệu Protobuf nhị phân qua HTTP. Đây không phải JSON tùy ý. Nếu tự tạo payload để kiểm thử, cần tuân theo ánh xạ OTLP Protobuf JSON; với ứng dụng Java, exporter chính thức sẽ tự serialize dữ liệu đúng định dạng.

Không có giao thức nào luôn tốt hơn trong mọi hệ thống. Điều quan trọng là Java exporter, receiver Jaeger và toàn bộ đường mạng phải thống nhất giao thức, endpoint và TLS.

## 3. Chọn endpoint: quy tắc quan trọng của OTLP

OpenTelemetry cung cấp cấu hình endpoint chung và endpoint riêng theo signal. Java exporter có thể gửi traces, metrics hoặc logs; Jaeger là backend tracing nên bài này tập trung vào traces.

Hai biến môi trường thường dùng:

- `OTEL_EXPORTER_OTLP_ENDPOINT`: endpoint gốc dùng chung cho các signal.
- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`: endpoint riêng cho traces.

Khi dùng OTLP/HTTP, hai biến này có cách xử lý đường dẫn khác nhau:

| Cấu hình | Giá trị ví dụ | Cách sử dụng cho traces |
|---|---|---|
| Endpoint chung | `http://jaeger:4318` | SDK tự nối `/v1/traces` |
| Endpoint riêng cho traces | `http://jaeger:4318/v1/traces` | Dùng nguyên endpoint đã khai báo |

Ví dụ, nếu đặt endpoint chung là `http://localhost:4318`, Java exporter sẽ tạo request đến `http://localhost:4318/v1/traces`. Nếu đặt `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, phải cung cấp URL đầy đủ có đường dẫn signal, ví dụ `http://localhost:4318/v1/traces`.

Với OTLP/gRPC, endpoint là địa chỉ receiver, không thêm đường dẫn HTTP `/v1/traces`. Ví dụ `http://localhost:4317`.

Đây là lỗi cấu hình phổ biến: dùng endpoint riêng cho traces nhưng bỏ mất `/v1/traces`, hoặc thêm đường dẫn đó vào endpoint gRPC. Hãy xác định rõ giao thức trước khi nhập URL.

## 4. Cấu hình OpenTelemetry Java Agent

Java agent tự động instrument nhiều framework và thư viện Java. Khi agent được gắn vào JVM, có thể cấu hình exporter mà không cần sửa mã nguồn ứng dụng.

### Chạy agent với OTLP/gRPC

Ví dụ trên Linux/macOS:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar checkout.jar
```

Ví dụ PowerShell trên Windows:

```powershell
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"

java -javaagent:C:\otel\opentelemetry-javaagent.jar -jar .\checkout.jar
```

Các biến môi trường cần được đặt trong cùng môi trường mà JVM được khởi chạy. `OTEL_SERVICE_NAME` đặt resource attribute `service.name`, giúp Jaeger nhóm span theo dịch vụ. Tên service nên ổn định qua các lần triển khai, ví dụ `checkout`, `payment` hoặc `inventory`.

### Chạy agent với OTLP/HTTP Protobuf

Chuyển protocol và endpoint:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar checkout.jar
```

Vì đây là endpoint chung, SDK tự nối `/v1/traces` khi xuất trace. Nếu muốn khai báo endpoint riêng cho traces, dùng:

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
```

Không cần đặt cả endpoint chung và endpoint riêng nếu không có lý do. Endpoint riêng cho traces có độ ưu tiên cao hơn endpoint chung đối với signal traces.

### Dùng system property thay biến môi trường

Có thể truyền cấu hình trực tiếp vào JVM:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://localhost:4317 \
  -jar checkout.jar
```

Tên system property tương ứng với tên biến môi trường bỏ tiền tố `OTEL_`, chuyển thành chữ thường và dùng dấu chấm. Ví dụ `OTEL_EXPORTER_OTLP_ENDPOINT` tương ứng `otel.exporter.otlp.endpoint`.

Tránh đặt cùng một thuộc tính ở nhiều nơi với giá trị khác nhau. Nếu cấu hình qua biến môi trường và system property cùng lúc, cần kiểm tra quy tắc ưu tiên của phiên bản Java agent đang dùng; tốt nhất chuẩn hóa một nguồn cấu hình cho mỗi môi trường.

### Chỉ bật trace exporter OTLP

Có thể đặt rõ `OTEL_TRACES_EXPORTER=otlp` để xác định exporter traces. Metrics và logs là các signal riêng; Jaeger không phải backend lưu trữ tổng quát cho cả ba. Nếu ứng dụng gửi metrics hoặc logs, hãy cấu hình thêm backend tương ứng hoặc định tuyến qua OpenTelemetry Collector.

## 5. Cấu hình OpenTelemetry Java SDK trong mã nguồn

Khi ứng dụng tự instrument bằng OpenTelemetry Java SDK, exporter được tạo trong mã Java hoặc thông qua autoconfiguration. Dependency exporter OTLP cần có trong build; nên quản lý các artifact OpenTelemetry bằng BOM để giữ các module cùng phiên bản tương thích.

### Exporter OTLP/gRPC

Ví dụ khởi tạo exporter:

```java
OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();
```

Exporter gửi span bằng OTLP/gRPC đến Jaeger receiver. Trong ứng dụng hoàn chỉnh, cần cấu hình resource có `service.name`, tạo OpenTelemetry instance sử dụng tracer provider, instrument thao tác và đóng provider đúng vòng đời khi ứng dụng dừng để flush dữ liệu còn trong batch.

### Exporter OTLP/HTTP

Nếu chọn HTTP Protobuf, dùng exporter HTTP:

```java
OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://localhost:4318/v1/traces")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();
```

Với API exporter trong Java SDK, `setEndpoint` của HTTP span exporter nhận endpoint trace đầy đủ. Hãy giữ đường dẫn `/v1/traces`. Nếu dùng autoconfiguration, áp dụng quy tắc endpoint chung và endpoint signal-specific như phần trước.

### Đặt tên service và resource attributes

Resource mô tả tiến trình hoặc dịch vụ phát telemetry. Ít nhất nên đặt `service.name`. Có thể bổ sung phiên bản và môi trường triển khai:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=staging
```

Tránh đưa pod UID, request ID hoặc user ID vào `service.name`. Các giá trị thay đổi liên tục nên nằm ở thuộc tính phù hợp nếu thực sự cần thiết, đồng thời cân nhắc cardinality và dữ liệu nhạy cảm.

### Batch và shutdown

BatchSpanProcessor gom span trước khi export để giảm chi phí request. Khi ứng dụng shutdown, hãy đóng `SdkTracerProvider` hoặc gọi quy trình shutdown phù hợp để flush các span còn chờ. Nếu JVM bị kill ngay lập tức, batch chưa gửi có thể mất dù receiver Jaeger vẫn hoạt động bình thường.

## 6. Chọn địa chỉ theo nơi Java chạy

Cùng một Jaeger receiver có thể được truy cập bằng các hostname khác nhau tùy network namespace. `localhost` luôn trỏ đến máy hoặc container hiện tại, không tự động trỏ đến Jaeger.

| Vị trí Java application | Endpoint gRPC ví dụ | Endpoint HTTP ví dụ |
|---|---|---|
| Chạy trực tiếp trên máy host, Jaeger cũng ở host | `http://localhost:4317` | `http://localhost:4318` |
| Java trong Docker, Jaeger publish port lên host | `http://host.docker.internal:4317` (Docker Desktop) | `http://host.docker.internal:4318` |
| Java và Jaeger trong cùng Docker network | `http://jaeger:4317` | `http://jaeger:4318` |
| Java và Jaeger trong cùng Kubernetes namespace | `http://jaeger:4317` | `http://jaeger:4318` |
| Khác Kubernetes namespace | `http://jaeger.observability.svc.cluster.local:4317` | `http://jaeger.observability.svc.cluster.local:4318` |

Các tên service trong bảng là ví dụ; phải thay bằng DNS Service thực tế của môi trường. Với Kubernetes, dạng đầy đủ thường là `<service>.<namespace>.svc.cluster.local`; cluster domain có thể khác theo cấu hình cụm.

### Java và Jaeger cùng Docker network

Ví dụ tạo network và chạy Jaeger:

```bash
docker network create tracing-local

docker run -d --rm --name jaeger --network tracing-local \
  -p 16686:16686 -p 4317:4317 -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Chạy container Java trong cùng network và đặt endpoint là `http://jaeger:4317` hoặc `http://jaeger:4318` tùy protocol. Không dùng `localhost` trong container ứng dụng vì nó trỏ về container Java.

### Kubernetes Service

Ứng dụng Java trong cluster thường gửi đến một Service nội bộ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
    - name: otlp-http
      port: 4318
      targetPort: 4318
  type: ClusterIP
```

Selector phải khớp label của pod nhận OTLP. Service phải có endpoint sẵn sàng và NetworkPolicy phải cho phép traffic từ namespace hoặc pod Java đến cổng receiver. Nếu Java và Jaeger khác namespace, dùng DNS đầy đủ hoặc tên service kèm namespace.

## 7. TLS, chứng thư và bảo vệ kết nối

Trong local development, kết nối plain HTTP thường được dùng để đơn giản hóa thử nghiệm. Trong môi trường chia sẻ hoặc qua mạng không tin cậy, cần bảo vệ OTLP bằng TLS hoặc mTLS theo thiết kế hạ tầng.

Các điểm cần đồng bộ:

- Receiver Jaeger phải được cấu hình TLS với certificate và private key phù hợp nếu endpoint yêu cầu TLS.
- Java exporter phải tin cậy CA cấp certificate cho receiver.
- Tên DNS mà Java sử dụng phải khớp Subject Alternative Name (SAN) của certificate.
- Với mTLS, receiver và client cần certificate/key theo chính sách xác thực hai chiều.
- Proxy hoặc service mesh ở giữa phải hỗ trợ giao thức đang dùng và chuyển tiếp TLS theo đúng mô hình terminate hoặc passthrough.

Với Java exporter, cấu hình certificate và client certificate/key theo các thuộc tính OTLP exporter mà phiên bản Java agent/SDK hỗ trợ. Không tắt xác minh certificate để xử lý nhanh lỗi TLS trong production. Nếu dùng certificate tự ký ở local, hãy cấu hình trust store hoặc CA riêng cho ứng dụng thử nghiệm.

Dùng `https://` khi receiver được cấu hình TLS. Endpoint `http://` gửi dữ liệu không mã hóa; không nên gửi trace chứa thông tin nội bộ qua mạng công cộng theo cách này. Trace có thể chứa route, tên database, mã lỗi và thuộc tính request; cần áp dụng chính sách bảo vệ dữ liệu tương ứng.

## 8. Sampling và context propagation ở phía Java

Cấu hình endpoint đúng chỉ giải quyết việc chuyển dữ liệu từ Java đến Jaeger. Nếu SDK không tạo span hoặc sampling loại trace trước khi export, Jaeger không thể hiển thị trace đó.

Hai vấn đề cần kiểm tra:

**Sampling:** Java SDK hoặc agent có thể áp dụng sampler trước khi gửi span. Trong quá trình thử nghiệm, hãy bảo đảm sampler cho phép request mẫu được ghi nhận. Trong production, chọn head sampling hoặc remote sampling theo chính sách hệ thống; đừng tăng sampling vô hạn chỉ để kiểm tra một trace.

**Context propagation:** Khi request đi từ service Java này sang service khác, instrumentation cần inject và extract trace context, thường là W3C Trace Context qua header `traceparent`. Nếu service downstream không nhận hoặc không truyền header, Jaeger có thể hiển thị các trace riêng rẽ thay vì một hành trình xuyên dịch vụ.

Với ứng dụng Java dùng HTTP client, framework hoặc messaging library, kiểm tra thư viện đó có instrumentation tương thích hay không. Nếu dùng agent, xác nhận thư viện nằm trong phạm vi auto-instrumentation của phiên bản agent; nếu dùng SDK, có thể cần instrument thủ công hoặc bổ sung instrumentation module.

## 9. Chẩn đoán lỗi kết nối và export

Khi trace không xuất hiện, đi từ Java exporter đến receiver rồi đến storage/query. Không nên bắt đầu bằng việc thay đổi sampling hoặc storage nếu chưa xác nhận ứng dụng đã gửi request đến đúng endpoint.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused | Jaeger không chạy, receiver chưa bind hoặc port chưa publish | Kiểm tra container/pod, log, Service và port 4317/4318 |
| UnknownHostException | DNS hostname sai hoặc Java ở network namespace khác | Kiểm tra DNS từ chính container/pod Java |
| gRPC UNAVAILABLE | Kết nối, TLS, proxy hoặc HTTP/2 có vấn đề | Kiểm tra receiver gRPC, TLS, ingress và hỗ trợ HTTP/2 |
| HTTP 404 | Sai path hoặc gửi đến endpoint không phải OTLP receiver | Dùng `/v1/traces` cho OTLP/HTTP traces |
| HTTP 400 | Payload không đúng OTLP hoặc endpoint không nhận loại dữ liệu gửi | Dùng exporter OpenTelemetry chính thức và kiểm tra receiver |
| TLS handshake failure | CA không tin cậy, SAN không khớp hoặc TLS mode không tương thích | Kiểm tra certificate chain, hostname, trust store và cấu hình receiver |
| Kết nối thành công nhưng UI không có trace | Sampling, processor, exporter, storage hoặc query có vấn đề | Kiểm tra SDK sampling, collector log/metrics và cấu hình storage/query |
| Trace bị chia thành nhiều phần | Context propagation không hoạt động giữa các service | Kiểm tra inject/extract header và instrumentation downstream |
| Chỉ mất một số span khi shutdown | Batch chưa flush hoặc JVM dừng đột ngột | Đóng tracer provider đúng vòng đời và kiểm tra shutdown timeout |

### Quy trình kiểm tra đề xuất

1. **Xác nhận Java tạo span.** Kiểm tra agent đã được nạp hoặc SDK đã khởi tạo, `service.name` đúng và sampler cho phép trace.
2. **Kiểm tra cấu hình exporter.** Xác minh `OTEL_EXPORTER_OTLP_PROTOCOL`, endpoint chung và endpoint riêng cho traces. Đối chiếu path nếu dùng HTTP.
3. **Kiểm tra vị trí mạng.** Thử phân giải DNS và kết nối từ đúng host/container/pod đang chạy Java.
4. **Kiểm tra receiver Jaeger.** Xác nhận OTLP/gRPC hoặc OTLP/HTTP được bật, cổng lắng nghe và Service publish đúng targetPort.
5. **Đọc lỗi export.** Xem log JVM/agent, lỗi gRPC hoặc HTTP response; phân biệt lỗi kết nối với lỗi từ chối payload.
6. **Kiểm tra pipeline.** Quan sát receiver accepted/refused spans, processor dropped spans và exporter send failures nếu các metric này được bật.
7. **Kiểm tra storage và query.** Xác nhận exporter ghi đúng backend mà Query đọc, tìm theo service và khoảng thời gian phù hợp.
8. **Gửi request kiểm thử mới.** Ghi lại thời điểm và Trace ID để đối chiếu sau mỗi thay đổi.

Không nên dùng việc mở được `http://localhost:16686` làm bằng chứng rằng OTLP receiver hoạt động. UI và ingest là hai endpoint độc lập. Tương tự, TCP port mở không chứng minh gRPC hoặc HTTP payload đúng giao thức.

## 10. Ví dụ cấu hình cho ba môi trường

### Local development

Java chạy trực tiếp trên máy, Jaeger cũng chạy local:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
```

Đây là cấu hình dễ kiểm tra bằng HTTP và dùng endpoint chung; exporter tự thêm `/v1/traces`.

### Docker Compose

Nếu service Java và Jaeger nằm trong cùng network Compose, dùng tên service:

```yaml
services:
  checkout:
    image: example/checkout:dev
    environment:
      OTEL_SERVICE_NAME: checkout
      OTEL_TRACES_EXPORTER: otlp
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
    depends_on:
      - jaeger

  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
```

Trong Compose, tên service `jaeger` được phân giải qua DNS nội bộ. `depends_on` kiểm soát thứ tự khởi tạo container cơ bản, nhưng không thay thế health check hoặc cơ chế retry nếu Jaeger chưa sẵn sàng nhận request.

### Kubernetes

Nếu Jaeger Service nằm trong namespace `observability`, Java có thể dùng:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
```

Endpoint chung sẽ được exporter nối thêm `/v1/traces`. Nếu cấu hình `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` thay thế, cần khai báo URL đầy đủ có path `/v1/traces`.

Trong production, không nên hard-code endpoint, certificate hoặc credential theo môi trường vào image. Dùng cấu hình deployment, Secret và DNS service; bảo đảm NetworkPolicy cho phép Java pod gửi đến Jaeger collector.

## 11. Checklist trước khi phát hành

- [ ] Jaeger v2 OTLP receiver được bật cho giao thức đã chọn.
- [ ] Java agent hoặc SDK dùng exporter OTLP.
- [ ] `service.name` được đặt ổn định và dễ nhận biết.
- [ ] Protocol khớp cổng receiver: gRPC 4317 hoặc HTTP 4318.
- [ ] OTLP/HTTP dùng đúng path `/v1/traces`.
- [ ] Endpoint chung và endpoint riêng cho traces không bị nhầm lẫn.
- [ ] Hostname phù hợp network namespace của Java process.
- [ ] Docker/Kubernetes Service publish đúng port và selector.
- [ ] Proxy/Ingress hỗ trợ gRPC và HTTP/2 nếu chọn OTLP/gRPC.
- [ ] TLS, CA, SAN và mTLS được cấu hình tương ứng nếu kết nối bảo mật.
- [ ] Sampling cho phép trace kiểm thử được export.
- [ ] Context propagation hoạt động qua các ranh giới dịch vụ.
- [ ] SDK flush span khi ứng dụng shutdown.
- [ ] Có request thử nghiệm và xác nhận trace trong Jaeger UI.
- [ ] Log và metric exporter/receiver được theo dõi sau triển khai.

## Kết luận

Java agent và OpenTelemetry Java SDK đều có thể gửi trace đến Jaeger v2 qua OTLP/gRPC hoặc OTLP/HTTP Protobuf. Chọn đúng giao thức, cổng, endpoint và hostname theo môi trường chạy là điều kiện để dữ liệu đến receiver. Với HTTP, cần phân biệt endpoint chung tự nối `/v1/traces` và endpoint riêng cho traces phải chứa path đầy đủ. Sau khi cấu hình, hãy xác nhận receiver, sampling, context propagation, TLS và khả năng tìm trace trong Query/UI.

## Tài liệu tham khảo

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Java — Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java — OTLP Exporter](https://opentelemetry.io/docs/languages/java/exporters/)
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
