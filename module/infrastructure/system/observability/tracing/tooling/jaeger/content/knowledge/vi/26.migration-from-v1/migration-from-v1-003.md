# Thay exporter Jaeger cũ bằng OTLP khi thư viện yêu cầu

Các ứng dụng dùng Jaeger v1 thường được instrument bằng Jaeger client hoặc exporter gắn trực tiếp với một giao thức Jaeger-specific. Khi thư viện đó ngừng được duy trì, bị loại khỏi SDK mới hoặc không còn tương thích với runtime hiện tại, hướng chuyển đổi phù hợp là dùng OpenTelemetry SDK và exporter OTLP. Jaeger v2 tiếp nhận OTLP như một giao thức ingest chuẩn, vì vậy ứng dụng không cần phụ thuộc vào exporter riêng của Jaeger để gửi trace.

Thay exporter là một phần của migration, không chỉ là đổi hostname hoặc port. Cần kiểm tra cách ứng dụng tạo span, resource attributes, context propagation, sampling, batching, TLS và shutdown. Nếu chỉ thay exporter mà không giữ trace context qua các service, trace có thể bị tách thành nhiều trace độc lập. Nếu đổi sampler không có kế hoạch, số span lưu trữ và khả năng điều tra lỗi cũng có thể thay đổi đáng kể.

## 1. Vì sao chuyển từ Jaeger exporter sang OTLP?

Exporter Jaeger-specific thường gắn ứng dụng với một client library, model hoặc transport riêng. OTLP là giao thức telemetry trung lập của OpenTelemetry, được nhiều SDK và Collector hỗ trợ. Dùng OTLP mang lại một số lợi ích:

- Ứng dụng dùng OpenTelemetry API/SDK thống nhất thay vì phụ thuộc client Jaeger riêng.
- Cùng một exporter có thể gửi đến Jaeger v2, OpenTelemetry Collector hoặc gateway tương thích OTLP.
- Có thể chọn OTLP/gRPC hoặc OTLP/HTTP tùy môi trường mạng và SDK.
- Resource attributes và semantic conventions nhất quán hơn giữa các ngôn ngữ.
- Có thể thêm processor, routing, sampling hoặc buffering ở Collector mà không thay đổi instrumentation của ứng dụng.
- Giảm rủi ro khi thư viện Jaeger exporter cũ bị deprecated, archived hoặc không hỗ trợ runtime mới.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector. Nó có thể nhận trace qua OTLP receiver được bật và cấu hình trong deployment. Hãy xác minh receiver, port, protocol và TLS của đúng Jaeger v2 binary/configuration đang chạy; không giả định rằng mọi listener đã được mở chỉ vì container sử dụng image Jaeger v2.

## 2. Luồng cũ và luồng mới

Một luồng Jaeger v1 phổ biến có thể trông như sau:

```text
Ứng dụng
  instrumentation / Jaeger client
          |
          | Jaeger Thrift hoặc transport đặc thù
          v
      Agent / Collector v1
          |
          v
       Jaeger storage
```

Sau khi chuyển sang OpenTelemetry và Jaeger v2:

```text
Ứng dụng
  OpenTelemetry API + SDK
          |
          | OTLP/gRPC :4317
          | hoặc OTLP/HTTP :4318
          v
      Jaeger v2 OTLP receiver
          |
          v
     Collector pipeline
  processors / sampling / batch
          |
          v
       Trace storage
          |
          v
       Jaeger Query/UI
```

Các port `4317` và `4318` là giá trị phổ biến cho OTLP/gRPC và OTLP/HTTP. Cấu hình thực tế có thể khác; hãy đọc listener config và Kubernetes Service của môi trường. Nếu ứng dụng gửi qua OpenTelemetry Collector trung gian, endpoint của SDK sẽ là Collector, sau đó Collector export OTLP đến Jaeger v2 hoặc storage pipeline đã thiết kế.

## 3. Xác định thư viện Jaeger cũ đang được dùng

Trước khi sửa code, tìm đúng thành phần tạo span và gửi span. Một ứng dụng có thể đồng thời có instrumentation library, API abstraction và exporter độc lập.

| Dấu hiệu trong project | Vai trò | Hướng chuyển đổi |
|---|---|---|
| Jaeger client SDK | Tạo span, context và gửi dữ liệu theo API Jaeger | Chuyển instrumentation sang OpenTelemetry API/SDK hoặc dùng bridge tạm thời có hỗ trợ |
| Jaeger exporter cho OpenTracing/OpenTelemetry | Chuyển span sang giao thức Jaeger | Thay exporter bằng OTLP exporter tương ứng ngôn ngữ |
| Jaeger Agent endpoint | Nhận dữ liệu từ ứng dụng/SDK cũ | Chuyển endpoint đến OTLP receiver hoặc Collector gateway |
| Jaeger Thrift exporter | Gửi Thrift payload | Dùng OTLP/gRPC hoặc OTLP/HTTP; không đổi port mà giữ nguyên payload cũ |
| Jaeger-specific remote sampler | Lấy sampling strategy từ Jaeger backend | Thiết kế lại sampler theo OpenTelemetry SDK hoặc Collector policy |

Đọc dependency tree/lockfile và cấu hình runtime để xác định thư viện nào thực sự được khởi tạo. Đừng chỉ tìm chuỗi `jaeger` trong tên package: một số package chỉ chứa model hoặc propagator, trong khi exporter thực tế có thể đã là OTLP.

Với ứng dụng dùng OpenTracing API, cần đánh giá bridge tương thích trong hệ sinh thái ngôn ngữ trước khi thay instrumentation. Bridge có thể giúp chuyển đổi theo từng bước, nhưng không nên duy trì hai SDK độc lập cùng instrument một request vì có thể tạo span trùng hoặc context không tương thích. Mục tiêu dài hạn là một OpenTelemetry SDK và một pipeline export rõ ràng.

## 4. Xác minh Jaeger v2 OTLP receiver trước khi đổi client

Trước khi rollout ứng dụng, xác nhận phía nhận:

1. Jaeger v2 đang chạy đúng release và config dự kiến.
2. OTLP receiver được khai báo trong cấu hình.
3. Protocol gRPC hoặc HTTP được bật tương ứng.
4. Listener bind trên địa chỉ mà ứng dụng/Collector có thể truy cập, thường là interface Pod thay vì chỉ `127.0.0.1`.
5. Kubernetes Service hoặc endpoint mạng công bố đúng port.
6. TLS/authentication được cấu hình nhất quán giữa client và receiver.
7. Trace thử nghiệm có thể được tìm thấy qua Jaeger Query.

Ví dụ cấu hình receiver OTLP tối giản trong cấu trúc Collector:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là đoạn minh họa pipeline; exporter, extension và storage config phải là component được hỗ trợ trong Jaeger v2 distribution đang triển khai. Nếu receiver đã được cấu hình sẵn, không cần khai báo trùng. Kiểm tra log khởi động để xác nhận port thực sự lắng nghe và pipeline traces được tạo thành công.

## 5. Chọn OTLP/gRPC hay OTLP/HTTP

Hai giao thức đều gửi OTLP protobuf nhưng khác transport:

| Tiêu chí | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Port phổ biến | `4317` | `4318` |
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Trace path | gRPC service/method | `/v1/traces` |
| Phù hợp | Service-to-service trong mạng hỗ trợ HTTP/2 | Proxy, firewall hoặc môi trường ưu tiên HTTP |
| Cấu hình proxy | Cần upstream gRPC/HTTP2 đúng cách | Cần giữ đúng path và body POST |
| Chọn lựa | Tốt khi SDK và network hỗ trợ gRPC ổn định | Hữu ích khi gRPC bị hạn chế hoặc HTTP routing dễ vận hành hơn |

Không gửi Thrift payload đến port OTLP. Việc đổi `4317` thành port Jaeger cũ không biến payload thành OTLP; exporter và protocol phải được thay trong ứng dụng.

## 6. Cấu hình bằng biến môi trường

Các OpenTelemetry SDK phổ biến hỗ trợ cấu hình exporter OTLP qua environment variables. Ví dụ dùng OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4317
OTEL_PROPAGATORS=tracecontext,baggage
```

Với OTLP/HTTP protobuf:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318
OTEL_PROPAGATORS=tracecontext,baggage
```

Khi dùng `OTEL_EXPORTER_OTLP_ENDPOINT` ở mức chung, OTLP/HTTP exporter thường tự thêm signal path `/v1/traces`. Nếu dùng biến endpoint riêng cho traces, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, giá trị là endpoint chính xác và cần bao gồm `/v1/traces`, ví dụ:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318/v1/traces
```

Environment variables phải được hỗ trợ bởi SDK/auto-instrumentation đang dùng. Một số thư viện có cấu hình riêng hoặc chỉ hỗ trợ một tập con của OTEL environment variables; kiểm tra tài liệu đúng phiên bản. Không đặt đồng thời endpoint chung và endpoint traces riêng nếu không có chủ đích, vì biến theo signal có thể ghi đè cấu hình chung.

## 7. Ví dụ chuyển đổi Java

Ứng dụng Java cũ có thể dùng Jaeger client hoặc Jaeger exporter. Khi chuyển sang OpenTelemetry, thêm OTLP exporter artifact tương ứng với cùng phiên bản OpenTelemetry BOM/SDK mà project đang dùng. Ví dụ Maven dependencies:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
```

`${otel.version}` là version được quản lý tập trung trong project; hãy chọn một release tương thích với JDK, framework và instrumentation libraries, không trộn các artifact OTel ở nhiều version tùy ý.

Nếu ứng dụng dùng OpenTelemetry Java agent, có thể cấu hình exporter mà không cần tự khởi tạo SDK trong code:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger-otlp.observability.svc:4317 \
  -jar checkout.jar
```

Không cài Java agent đồng thời với một SDK được khởi tạo thủ công nếu cả hai cùng instrument cùng framework/request mà chưa cấu hình rõ quyền sở hữu instrumentation. Trường hợp có agent, kiểm tra các system properties và environment variables được agent version hỗ trợ.

Nếu dùng OTLP/HTTP, đặt protocol `http/protobuf` và endpoint port `4318`; endpoint semantics cần khớp exporter. Sau migration, loại dependency exporter Jaeger cũ khi không còn class/reference sử dụng và kiểm tra dependency tree để tránh giữ hai exporter cùng hoạt động.

## 8. Ví dụ chuyển đổi Python

Trong Python, thay Jaeger exporter package bằng OpenTelemetry OTLP exporter package tương ứng. Với auto-instrumentation, cài distro và exporter OTLP theo hướng dẫn của phiên bản đang dùng:

```bash
pip install opentelemetry-distro opentelemetry-exporter-otlp
```

Chạy ứng dụng với OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=checkout \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc:4317 \
opentelemetry-instrument python app.py
```

Nếu project tự khởi tạo `TracerProvider`, cần đăng ký `BatchSpanProcessor` với `OTLPSpanExporter` tương ứng. Tránh đăng ký đồng thời Jaeger exporter và OTLP exporter trong production trừ giai đoạn dual-export có thời hạn và mục tiêu so sánh rõ ràng.

## 9. Ví dụ chuyển đổi Node.js

Với Node.js, chọn OTLP exporter theo transport:

```bash
npm install @opentelemetry/sdk-node \
  @opentelemetry/api \
  @opentelemetry/exporter-trace-otlp-grpc
```

Hoặc dùng package OTLP/HTTP protobuf nếu muốn HTTP transport. Một cấu hình SDK rút gọn với gRPC:

```javascript
const { NodeSDK } = require('@opentelemetry/sdk-node');
const { OTLPTraceExporter } = require('@opentelemetry/exporter-trace-otlp-grpc');
const { Resource } = require('@opentelemetry/resources');

const traceExporter = new OTLPTraceExporter({
  url: 'http://jaeger-otlp.observability.svc:4317',
});

const sdk = new NodeSDK({
  traceExporter,
  resource: new Resource({
    'service.name': 'checkout',
    'service.version': '2.8.0',
    'deployment.environment.name': 'production',
  }),
});

sdk.start();

process.on('SIGTERM', async () => {
  await sdk.shutdown();
  process.exit(0);
});
```

API khởi tạo `Resource` có thể thay đổi giữa các phiên bản OpenTelemetry JS; kiểm tra tài liệu package đã pin. Đảm bảo khởi tạo SDK trước khi import module cần auto-instrumentation và gọi `shutdown()` trong lifecycle để flush span cuối cùng.

## 10. Ví dụ chuyển đổi Go

Trong Go, thay Jaeger exporter bằng OTLP trace exporter. Với gRPC, package thường dùng là `go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc`; với HTTP là `otlptrace/otlptracehttp`. Cần đồng bộ version các module `go.opentelemetry.io/otel` và exporter.

Ví dụ cấu hình qua biến môi trường theo SDK/runtime hỗ trợ:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc:4317
```

Nếu khởi tạo SDK thủ công, tạo OTLP exporter, thêm `sdktrace.NewBatchSpanProcessor(exporter)` vào `TracerProvider`, đặt resource `service.name` và gọi `TracerProvider.Shutdown(ctx)` khi ứng dụng kết thúc. Đóng SDK trước khi process thoát để exporter có cơ hội flush các span đang chờ.

## 11. Giữ nguyên service identity và resource attributes

Một migration exporter thành công phải giữ service identity nhất quán. Trong OpenTelemetry, `service.name` là resource attribute quan trọng để Jaeger nhóm trace theo service. Nên chuẩn hóa thêm:

| Attribute | Ví dụ | Mục đích |
|---|---|---|
| `service.name` | `checkout` | Tên service hiển thị trong Jaeger |
| `service.namespace` | `commerce` | Phân nhóm service theo miền nghiệp vụ |
| `service.version` | `2.8.0` | Phân biệt phiên bản triển khai |
| `deployment.environment.name` | `production` | Phân biệt môi trường |
| `service.instance.id` | Pod UID hoặc instance ID | Nhận diện instance khi điều tra |

Không dùng Pod name làm `service.name`; mỗi lần rollout sẽ tạo service name mới và làm phân mảnh service map. Dùng `service.name` ổn định, còn Pod/instance đặt trong `service.instance.id` hoặc resource attributes phù hợp.

Kiểm tra operation name, span kind, status, events và attributes sau migration. Jaeger có thể hiển thị span dù semantic attributes thay đổi, nhưng dashboard, query filter hoặc cảnh báo dựa trên tag cũ có thể không còn khớp. Lập bảng ánh xạ tag Jaeger cũ sang semantic conventions OpenTelemetry và cập nhật truy vấn liên quan.

## 12. Bảo toàn trace context qua các service

Exporter không tự quyết định trace có nối đúng giữa các service hay không. Context propagation mới là phần truyền Trace ID, Span ID và sampling flags qua process boundary.

OpenTelemetry thường dùng W3C Trace Context (`traceparent`, `tracestate`) và W3C Baggage. Một số hệ thống Jaeger cũ dùng header `uber-trace-id`; B3 hoặc format khác cũng có thể tồn tại ở gateway/service mesh.

Trong giai đoạn mixed estate:

1. Liệt kê các header propagation hiện có ở ingress, message broker và service-to-service client.
2. Xác định SDK cũ và mới hỗ trợ propagator nào.
3. Cấu hình composite/dual propagator nếu SDK và runtime hỗ trợ, hoặc chuyển đổi tại gateway theo kế hoạch.
4. Tránh để một service inject W3C nhưng downstream chỉ đọc `uber-trace-id`.
5. Kiểm tra trace từ service cũ sang service mới và ngược lại.
6. Chỉ loại propagator cũ sau khi không còn workload cần tương thích.

Ví dụ environment phổ biến cho W3C:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Nếu cần Jaeger propagation trong thời gian chuyển đổi, chỉ cấu hình `jaeger` propagator khi SDK/auto-instrumentation đã cài extension tương ứng và hỗ trợ giá trị đó. Không giả định mọi runtime đều có Jaeger propagator chỉ vì OpenTelemetry API được cài. Hãy kiểm thử header thực tế qua từng hop.

## 13. Sampling không tự động được giữ nguyên

Jaeger client cũ có thể dùng constant, probabilistic, rate-limiting hoặc remote sampling strategy. Khi chuyển sang OpenTelemetry SDK, sampling config cần được ánh xạ rõ ràng. OTLP exporter chỉ gửi các span SDK đã ghi nhận; nó không tự mang theo cơ chế remote sampler cũ.

Ví dụ cấu hình head sampling qua environment variables ở các SDK hỗ trợ:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Ví dụ này giữ khoảng 10% trace mới theo ratio và tôn trọng sampling decision của parent theo parent-based sampler. Hành vi chính xác cần xác minh ở SDK/runtime. Nếu hệ thống dùng remote sampling trước đây, cần quyết định thay bằng sampler SDK, Collector tail sampling hoặc một control plane khác.

Phân biệt:

- **Head sampling:** quyết định sớm tại SDK; tiết kiệm network/storage nhưng không thể dựa vào lỗi cuối trace nếu chưa biết kết quả.
- **Tail sampling:** quyết định sau khi nhận đủ span tại Collector; có thể giữ trace lỗi/chậm nhưng cần gom span cùng trace và cấp bộ nhớ/traffic phù hợp.
- **Parent-based sampling:** cố gắng giữ quyết định nhất quán xuyên service bằng sampling flag trong propagated context.

Trong migration, không thay sampler và exporter cùng lúc nếu chưa có baseline. Nếu số trace giảm sau rollout, cần phân biệt sampling decision với lỗi OTLP, filter processor hoặc storage write.

## 14. Batching, retry và shutdown

SDK nên dùng batch span processor thay vì export đồng bộ từng span trong request path. Batch giảm overhead mạng nhưng giữ dữ liệu tạm trong bộ nhớ, vì vậy cần cấu hình queue, batch size, schedule delay và export timeout theo SDK.

Các điểm cần kiểm tra:

- Batch queue có đủ cho burst nhưng không vượt giới hạn memory không.
- Export timeout có tương thích latency mạng và receiver không.
- Retry có được SDK/exporter hỗ trợ và giới hạn phù hợp không.
- Khi process nhận SIGTERM, SDK có flush/shutdown trước khi container thoát không.
- Kubernetes `terminationGracePeriodSeconds` có đủ cho shutdown không.
- Khi receiver unavailable, SDK queue đầy sẽ drop span theo semantics nào và metric nào báo điều đó.

Ví dụ Java SDK cần gọi `SdkTracerProvider.close()` hoặc shutdown tương ứng; Node SDK cần `sdk.shutdown()`; Go SDK cần `TracerProvider.Shutdown(ctx)`. Tên API cụ thể tùy SDK. Không chỉ dựa vào `process.exit()` hoặc kill cưỡng chế rồi kỳ vọng batch được gửi hết.

## 15. TLS và xác thực khi export OTLP

Trong cluster nội bộ, endpoint có thể dùng HTTP nếu network được cô lập và chính sách cho phép. Qua network boundary hoặc môi trường production có yêu cầu bảo mật, dùng TLS và xác thực client phù hợp.

Kiểm tra:

- Client xác minh CA và hostname của receiver/gateway.
- Nếu dùng mTLS, client certificate được cấp cho workload identity và được rotate.
- Bearer token/API key được truyền qua header bảo mật, không đặt trong URL.
- Gateway không ghi credential vào access log.
- OTLP receiver không bị public rộng hơn nhu cầu.
- gRPC client và ingress hỗ trợ HTTP/2 nếu dùng OTLP/gRPC.

Environment variables hỗ trợ certificate/header có thể khác theo SDK và exporter version. Ưu tiên cấu hình được tài liệu SDK công bố; không tự đặt biến tùy ý và cho rằng exporter sẽ đọc chúng. Không tắt TLS verification để giải quyết certificate lỗi.

## 16. Tránh dual-export lâu dài và span trùng

Trong giai đoạn so sánh, một ứng dụng có thể tạm thời export cùng trace đến backend cũ và Jaeger v2 OTLP. Chỉ thực hiện nếu có mục tiêu, thời hạn và kiểm soát rõ ràng:

- Đảm bảo hai exporter không cùng ghi vào một storage/index theo cách tạo bản ghi trùng.
- Theo dõi chi phí network và storage tăng thêm.
- Dùng Trace ID/Span ID để so sánh completeness, không chỉ đếm tổng span.
- Ghi rõ đường export nào là nguồn chính thức.
- Có ngày kết thúc dual-write và bước loại cấu hình cũ.

Không để Jaeger exporter cũ và OTLP exporter cùng hoạt động vô thời hạn. Điều này có thể làm tăng tải gấp đôi, tạo duplicate hoặc khiến người vận hành không biết trace nào là bản chính. Sau khi canary OTLP đạt tiêu chí, chuyển dần traffic và gỡ exporter cũ.

## 17. Lộ trình migration theo từng nhóm service

Một rollout an toàn có thể chia thành các giai đoạn:

### Giai đoạn A — Inventory

- Liệt kê service, ngôn ngữ, runtime, Jaeger client/exporter và version.
- Xác định transport hiện tại: Agent/Thrift, Collector/Thrift hay exporter khác.
- Ghi nhận service name, tag, operation, sampling và propagation format.
- Xác định service nào đang dùng OpenTracing hoặc API cũ.

### Giai đoạn B — Chuẩn bị Jaeger v2

- Bật OTLP receiver gRPC/HTTP theo nhu cầu.
- Tạo Service/DNS nội bộ hoặc Collector gateway endpoint.
- Kiểm tra TLS/auth và NetworkPolicy.
- Gửi trace canary bằng OTLP trước khi đổi ứng dụng.
- Xác nhận trace có thể tìm và mở trong Jaeger Query.

### Giai đoạn C — Chuyển một service canary

- Thay exporter Jaeger cũ bằng OTLP exporter.
- Giữ nguyên `service.name` và context propagation trong lần rollout đầu.
- Giữ sampling ratio tương đương nếu có thể và ghi nhận mọi khác biệt.
- Theo dõi accepted/sent/refused spans, export errors và trace completeness.
- Kiểm tra trace đi qua service cũ và service mới có cùng Trace ID.

### Giai đoạn D — Mở rộng

- Chuyển từng nhóm service theo mức độ quan trọng và khả năng rollback.
- Theo dõi throughput, storage write, Query latency và chi phí.
- Cập nhật dashboard/query dựa trên tag hoặc semantic attributes cũ.
- Loại bỏ Jaeger Agent/endpoint cũ khi không còn client phụ thuộc.

### Giai đoạn E — Dọn dẹp

- Gỡ Jaeger exporter/client dependencies không còn dùng.
- Gỡ secret, port, Service và config cũ sau khi xác nhận không còn traffic.
- Loại propagator cũ sau khi mixed estate kết thúc.
- Cập nhật runbook và tài liệu vận hành.

## 18. Rollback và tiêu chí hoàn tất

Trước rollout, giữ lại artifact/config cũ và xác định cách rollback. Rollback không chỉ đổi endpoint; cần khôi phục exporter dependency, propagation và sampling config tương thích với backend cũ nếu chúng đã thay đổi.

Tiêu chí canary có thể gồm:

- OTLP export success ổn định và refused spans không tăng bất thường.
- Trace ID và parent-child relationships được bảo toàn qua service boundary.
- `service.name`, version và environment hiển thị đúng trong Jaeger.
- Tỷ lệ span/trace không giảm ngoài sampling policy dự kiến.
- Trace có thể tìm và mở trong thời gian mục tiêu.
- Không có lỗi TLS, auth, gRPC protocol hoặc HTTP path.
- CPU, memory, network và storage load không vượt baseline cho phép.
- Rollback đã được thử hoặc có thể thực hiện trong thời gian cam kết.

Nếu OTLP export lỗi, trước tiên kiểm tra receiver listener, DNS/Service, protocol, TLS/auth và endpoint path. Nếu export thành công nhưng trace tách rời, kiểm tra propagator và instrumentation. Nếu trace ít hơn, kiểm tra sampler/filter. Nếu trace mới chậm, kiểm tra Collector queue, Kafka lag và storage indexing.

## 19. Bài thực hành: thay exporter Jaeger bằng OTLP

Thực hiện trong staging với một service thử nghiệm:

1. Ghi lại dependency Jaeger exporter/client, service name, sampling config và propagation headers hiện tại.
2. Xác nhận Jaeger v2 OTLP receiver hoạt động trên port/protocol đã chọn.
3. Gửi một trace canary từ SDK OpenTelemetry độc lập và tìm nó trong Jaeger UI.
4. Thay Jaeger-specific exporter bằng OTLP exporter cùng ngôn ngữ/runtime.
5. Cấu hình `OTEL_SERVICE_NAME`, OTLP endpoint, protocol và propagator.
6. Khởi động service canary; tạo request đi qua ít nhất hai service có instrument.
7. Mở trace và xác nhận Trace ID, parent/child span, service names, status và attributes.
8. So sánh accepted/sent spans, sampling rate và latency với baseline.
9. Thử receiver unavailable trong thời gian ngắn ở staging; quan sát exporter retry/queue/drop và shutdown flush.
10. Gỡ Jaeger exporter cũ khỏi canary sau khi đạt tiêu chí; kiểm tra dependency tree và không còn dual-export.
11. Thực hiện rollback thử nghiệm để xác nhận đường quay lại hoạt động.

Kết quả đạt yêu cầu khi service gửi OTLP đến Jaeger v2, trace được nối đúng qua các service, resource attributes và sampling được giữ theo kế hoạch, không có exporter cũ gửi trùng và nhóm vận hành có thể quan sát lỗi export.

## 20. Checklist production

- [ ] Đã xác định chính xác Jaeger client/exporter cũ và nơi khởi tạo nó.
- [ ] Jaeger v2 OTLP receiver đã bật và được xác minh bằng trace thử.
- [ ] SDK/runtime dùng OTLP exporter đúng transport và endpoint.
- [ ] OTLP/gRPC dùng HTTP/2 phù hợp; OTLP/HTTP giữ đúng `/v1/traces`.
- [ ] `service.name`, namespace, version và environment không bị đổi ngoài kế hoạch.
- [ ] Propagation tương thích giữa workload cũ và mới.
- [ ] Sampling được ánh xạ rõ ràng; remote sampler cũ không bị bỏ quên.
- [ ] Batch processor/SDK queue và shutdown flush được cấu hình.
- [ ] TLS/authentication và secret rotation đáp ứng chính sách.
- [ ] Có metric/log để phát hiện receiver refused và exporter failures.
- [ ] Đã kiểm tra trace completeness và parent-child relationships.
- [ ] Không dual-export vô thời hạn hoặc ghi trùng storage.
- [ ] Có rollout theo canary, tiêu chí dừng và rollback.
- [ ] Jaeger exporter/client cũ chỉ được gỡ sau khi không còn consumer phụ thuộc.
- [ ] Runbook, dashboard và dependency inventory được cập nhật.

Khi thư viện Jaeger exporter cũ không còn phù hợp, thay bằng OpenTelemetry SDK và OTLP exporter là hướng chuyển đổi giúp ứng dụng dùng giao thức chuẩn mà Jaeger v2 tiếp nhận trực tiếp. Việc migration cần bảo toàn service identity, context propagation và sampling, đồng thời xác minh receiver, transport, TLS, batching và shutdown. Chuyển từng service qua canary, so sánh trace completeness và loại exporter cũ sau khi đường OTLP ổn định sẽ giảm nguy cơ mất span, trace bị tách hoặc dữ liệu bị ghi trùng.

## Tài liệu tham khảo

- [Jaeger v2 - Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry - SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry - Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Java - OTLP exporter](https://opentelemetry.io/docs/languages/java/exporters/)
- [OpenTelemetry Python - OTLP exporter](https://opentelemetry.io/docs/languages/python/exporters/)
- [OpenTelemetry JavaScript - OTLP exporter](https://opentelemetry.io/docs/languages/js/exporters/)
- [OpenTelemetry Go - OTLP exporter](https://opentelemetry.io/docs/languages/go/exporters/)
