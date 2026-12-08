# Chuyển mã truy vết từ Jaeger client hoặc OpenTracing sang OpenTelemetry

## Mục tiêu

Các ứng dụng cũ có thể đang dùng Jaeger client hoặc API OpenTracing để tạo span, đặt tags, truyền baggage và gửi dữ liệu tới Jaeger Agent/Collector. Khi chuyển backend sang Jaeger v2, nên chuyển instrumentation sang OpenTelemetry (OTel) và dùng OTLP làm giao thức ingest chính. OTel cung cấp API, SDK, semantic conventions và instrumentation dùng chung; Jaeger v2 tiếp nhận trace, lưu trữ và phục vụ truy vấn.

Migration không chỉ là thay exporter. Cần giữ đúng quan hệ parent-child, Trace ID, Span ID, propagation qua service, sampling policy và ý nghĩa của attributes. Nếu thay SDK nhưng quên propagation, một request có thể bị tách thành nhiều trace. Nếu đổi sampling không có kế hoạch, trace lỗi có thể biến mất hoặc lưu lượng tăng vượt capacity.

Bài học tập trung vào:

- Kiểm kê Jaeger client, OpenTracing API và instrumentation đang sử dụng.
- Ánh xạ span, tags, logs, baggage, references và context sang OTel.
- Cấu hình OTel SDK với `service.name`, sampler và OTLP exporter.
- Kết nối ứng dụng tới Jaeger v2 trực tiếp hoặc qua OpenTelemetry Collector.
- Duy trì tương thích propagation trong giai đoạn chuyển đổi.
- Chuyển sampling strategy và kiểm thử trace completeness.
- Triển khai theo từng service, theo dõi lỗi và có phương án rollback.

## Kiến trúc sau migration

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Ứng dụng instrument bằng OTel SDK, export OTLP tới Jaeger v2 hoặc một OTel Collector gateway. Jaeger xử lý và ghi trace vào storage; Jaeger Query/UI phục vụ tìm kiếm và phân tích.

```mermaid
flowchart LR
    A[Ứng dụng OTel SDK] -->|OTLP gRPC/HTTP| B[Jaeger v2 Collector]
    C[Ứng dụng đang chuyển đổi] -->|OTel API qua bridge tạm thời| B
    D[Ứng dụng legacy chưa chuyển] -->|Protocol tương thích nếu được bật| E[Gateway/Adapter]
    E -->|OTLP| B
    B --> F[(Trace Storage)]
    F --> G[Jaeger Query / UI]
```

Trong môi trường lớn, nên đặt OTel Collector gateway giữa ứng dụng và Jaeger:

```mermaid
flowchart LR
    A[OTel SDK / Agent] -->|OTLP| B[OTel Collector Gateway]
    B -->|OTLP| C[Jaeger v2]
    C --> D[(Storage)]
    D --> E[Query API / UI]
```

Gateway có thể tập trung TLS, auth, batching, retry, filtering, routing và tail sampling. Nếu export trực tiếp, ứng dụng phải tự quản lý endpoint, TLS, retry và queue. Chọn một đường truyền thống nhất theo môi trường; tránh để mỗi service tự cấu hình exporter theo cách khác nhau.

## Kiểm kê trước khi thay mã

Trước khi sửa source code, lập danh sách những gì đang dùng trong từng service:

| Hạng mục | Câu hỏi cần trả lời |
|---|---|
| Jaeger client | Ngôn ngữ, phiên bản client, agent/collector endpoint và reporter đang dùng? |
| OpenTracing | Có gọi trực tiếp `Tracer`, `Span`, `ScopeManager`, `inject` hoặc `extract` không? |
| Instrumentation | HTTP server/client, database, messaging, RPC đang được instrument bởi thư viện nào? |
| Propagation | Đang dùng `uber-trace-id`, B3, W3C `traceparent` hay format riêng? |
| Sampling | Constant, probabilistic, rate limiting hay remote sampling? |
| Span data | Tags, logs, baggage, operation names và references quan trọng nào đang được ghi? |
| Lifecycle | Tracer được khởi tạo và shutdown ở đâu? Có flush khi process dừng không? |
| Export | Gửi UDP tới Jaeger Agent, Thrift tới Collector hay một gateway khác? |
| Runtime | Container, Kubernetes, VM hay serverless? Có proxy/sidecar không? |

Lưu lại một số trace mẫu trước migration: request thành công, request lỗi, request chậm, request đi qua nhiều service và một flow bất đồng bộ. Ghi Trace ID, span tree, operation names, service names, tags, baggage và sampling outcome để so sánh sau migration.

Không bắt đầu bằng việc xóa toàn bộ instrumentation cũ. Hãy xác định API nào do ứng dụng gọi trực tiếp, API nào do framework agent tự động tạo và API nào thuộc thư viện bên thứ ba.

## Ánh xạ OpenTracing và Jaeger client sang OpenTelemetry

OpenTracing tập trung vào tracer/span và scope. OTel tách API, SDK, context propagation và exporter; cách ánh xạ cần giữ nguyên ngữ nghĩa thay vì đổi tên máy móc.

| Jaeger client / OpenTracing | OpenTelemetry | Lưu ý migration |
|---|---|---|
| `Tracer` | `TracerProvider` và `Tracer` | Provider cấu hình SDK, resource, sampler và processor |
| `Span` | `Span` | Span được tạo qua OTel API và kết thúc bằng `end()` |
| `span.finish()` | `span.end()` | Kết thúc span; không đồng nghĩa exporter đã flush toàn bộ process |
| `span.setTag(key, value)` | Span attribute | Dùng semantic conventions cho HTTP, DB, RPC và messaging |
| `span.log(fields)` | Span event | Chuyển các mốc log có ý nghĩa thành event có timestamp/attributes |
| `setBaggageItem` / `getBaggageItem` | OTel Baggage | Chọn key được phép propagate; không đưa secret vào baggage |
| `childOf` | Parent span context | Duy trì quan hệ parent-child trong cùng trace |
| `followsFrom` | Span link trong trường hợp phù hợp | Link không tạo quan hệ parent-child; cần kiểm tra semantics của workflow |
| `Tracer.inject` / `Tracer.extract` | TextMapPropagator | W3C Trace Context thường là format mặc định |
| Active span / Scope | OTel Context và `Scope` | Phải attach/detach context đúng ở async boundary |
| `operationName` | Span name | Chọn tên ổn định, tránh đưa ID động vào span name |
| Error tag | Span status `ERROR` và exception event | Không chỉ đặt attribute `error=true` |
| Jaeger process tags | Resource attributes | Đặt `service.name`, version, namespace và deployment metadata ở resource |

### Tags và semantic conventions

OpenTracing thường cho phép tag tùy ý như `http.method`, `http.status_code`, `db.type`, `peer.service` hoặc các key riêng của ứng dụng. OTel có semantic conventions quy định tên và kiểu attribute cho các giao thức/phạm vi phổ biến. Không nên giữ nguyên mọi tag legacy nếu đã có key chuẩn tương ứng.

Ví dụ, thay vì tự đặt nhiều biến thể của HTTP status, dùng semantic convention phù hợp với phiên bản instrumentation đang chạy. Một số convention đã thay đổi qua các phiên bản, vì vậy hãy đồng bộ SDK/instrumentation và dashboard/alert theo cùng convention version.

Resource attributes mô tả service/process và được gắn vào các span của resource đó. Các key thường quan trọng:

| Attribute | Mục đích |
|---|---|
| `service.name` | Tên service ổn định, dùng để nhóm service trong Jaeger |
| `service.namespace` | Namespace logic hoặc nhóm service |
| `service.version` | Phiên bản ứng dụng |
| `service.instance.id` | Định danh instance nếu cần phân biệt replica |
| `deployment.environment.name` | Môi trường như `production`, `staging` |
| `k8s.namespace.name` | Kubernetes namespace |
| `k8s.pod.name` | Pod tạo telemetry |

Không đặt `service.name` bằng hostname ngẫu nhiên hoặc Pod UID nếu muốn Jaeger nhóm các replica thành một service. Dùng tên logic ổn định; đặt instance ID ở attribute riêng.

### Logs và events

OpenTracing `span.log()` thường ghi một mốc thời gian kèm fields. Trong OTel, chuyển thành span event với tên mô tả và attributes. Không chuyển mọi log dòng thành event nếu log volume lớn; chỉ giữ sự kiện có giá trị điều tra, ví dụ retry, cache miss hoặc trạng thái nghiệp vụ quan trọng.

Với exception, dùng recording phù hợp để ghi exception event và đặt span status là `ERROR`. Đừng chỉ chuyển exception message thành tag; stack trace có thể chứa dữ liệu nhạy cảm hoặc làm tăng kích thước trace.

### References và links

OpenTracing có `childOf` và `followsFrom`. Parent-child biểu diễn cấu trúc cây của trace; OTel span links biểu diễn quan hệ tới context khác mà không biến context đó thành parent. Trong workflow fan-in, batch processing hoặc messaging, links có thể mô tả nhiều input contexts tốt hơn việc chọn tùy tiện một parent. Không chuyển tất cả `followsFrom` thành parent-child.

## Thay Jaeger client bằng OTel SDK

Sau khi kiểm kê, thêm OTel API/SDK và OTLP exporter phù hợp với ngôn ngữ. Cấu hình SDK ở một nơi dùng chung, thường là bootstrap của ứng dụng hoặc module observability.

Các thành phần thường cần:

- OTel API để instrumentation gọi tracer.
- OTel SDK để tạo span, sampler và processor.
- OTLP exporter để gửi trace qua gRPC hoặc HTTP.
- Instrumentation libraries cho framework HTTP, database, messaging và RPC.
- Propagator cho W3C Trace Context và baggage.
- Resource detector hoặc resource attributes cho service identity.

Không cần một Jaeger client riêng để gửi trace tới Jaeger v2 nếu ứng dụng đã export OTLP. Jaeger v2 nhận OTLP; exporter của SDK gửi dữ liệu theo cấu hình endpoint và TLS.

### Ví dụ Java với OTLP gRPC exporter

Ví dụ khái niệm cho Java SDK:

```java
Resource resource = Resource.getDefault().merge(
    Resource.builder()
        .put("service.name", "checkout-api")
        .put("service.version", "2.4.0")
        .put("deployment.environment.name", "staging")
        .build()
);

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://jaeger-collector.observability:4317")
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(ContextPropagators.create(
        W3CTraceContextPropagator.getInstance()
    ))
    .build();
```

Đây là ví dụ minh họa cấu hình; cần thêm dependency và import theo phiên bản OTel Java đang dùng. Endpoint `4317` là cổng OTLP gRPC thường dùng, nhưng phải khớp listener Jaeger v2 hoặc gateway trong deployment. `http://` và TLS plaintext chỉ phù hợp với mạng lab/private được bảo vệ; production nên dùng TLS và cấu hình trust certificates.

Sampler `parentBased(traceIdRatioBased(0.10))` minh họa head sampling 10% cho root traces và tôn trọng quyết định của parent. Nếu dùng tail sampling ở gateway, cần cấu hình SDK upstream để gửi đầy đủ các trace cần được đánh giá; head sampling thấp sẽ loại trace trước khi tail sampler nhìn thấy. Không áp dụng đồng thời hai chính sách sampling mà chưa tính tỷ lệ hiệu dụng.

Khi shutdown, gọi `forceFlush()` nếu cần flush trước khi thoát, rồi đóng `SdkTracerProvider` theo lifecycle của ứng dụng. Nếu process bị kill ngay lập tức, batch còn trong memory có thể mất; graceful shutdown và exporter queue/persistent buffer cần được thiết kế theo yêu cầu durability.

### Instrumentation tự động và thủ công

Ưu tiên OTel instrumentation agent hoặc instrumentation library chính thức cho framework đang dùng. Chỉ tạo span thủ công cho logic nghiệp vụ mà auto-instrumentation không bao phủ. Nếu cùng một HTTP client được auto-instrument và cũng tạo span thủ công bọc cùng request, trace có thể xuất hiện span lồng không cần thiết hoặc duplicate instrumentation.

Với span thủ công, luôn:

1. Lấy tracer từ OTel API đã được bootstrap.
2. Tạo span với tên operation ổn định.
3. Đặt attributes theo semantic conventions.
4. Make span current trong đúng phạm vi đồng bộ/async.
5. Ghi status/event khi có lỗi.
6. Kết thúc span trong `finally` hoặc cấu trúc tương đương.

Ví dụ pseudocode:

```java
Span span = tracer.spanBuilder("orders.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", "standard");
    reserveInventory();
} catch (Exception error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Tên operation không nên chứa order ID hoặc user ID. Những giá trị có cardinality cao hoặc dữ liệu nhạy cảm cần được cân nhắc trước khi đưa vào attributes.

## Dùng OpenTracing shim trong giai đoạn chuyển tiếp

Một số hệ thống có nhiều thư viện vẫn yêu cầu OpenTracing `Tracer`. Nếu ngôn ngữ và phiên bản có OpenTracing-to-OTel bridge/shim tương thích, có thể cung cấp một OpenTracing facade được backed bởi OTel SDK. Khi đó instrumentation cũ tiếp tục gọi API quen thuộc, còn span được tạo trong OTel pipeline và export OTLP.

Ví dụ Java với OpenTracing shim:

```java
io.opentracing.Tracer legacyTracer =
    OpenTracingShim.createTracer(openTelemetry);
```

Tên artifact/package và khả năng tương thích cần kiểm tra theo phiên bản thư viện. Shim là cầu nối migration, không phải đích cuối cùng:

- Nó giúp giảm số thay đổi source code ban đầu.
- Nó không tự thay thế instrumentation cũ bằng OTel instrumentation native.
- Một số API hoặc semantics của OpenTracing không có ánh xạ một-một.
- Baggage, references, logs và error conventions vẫn cần được kiểm thử.
- Không nên duy trì shim vô thời hạn nếu thư viện đã có OTel instrumentation.

Lập danh sách thư viện còn dùng shim và tạo kế hoạch loại bỏ từng thư viện. Khi mọi instrumentation đã dùng OTel API, có thể gỡ OpenTracing API và shim dependency.

Nếu một ngôn ngữ không có shim được hỗ trợ, lựa chọn an toàn hơn là chuyển instrumentation theo từng thư viện hoặc dùng OTel Collector/gateway adapter ở ranh giới protocol. Không giả định một shim Java có thể áp dụng cho Go, Python, .NET hay Node.js.

## Propagation: duy trì trace xuyên qua service

Propagation quyết định cách Trace ID, Span ID, flags và baggage đi qua HTTP/gRPC/message headers. Trong OTel, W3C Trace Context thường là lựa chọn mặc định:

- `traceparent`: Trace ID, Parent Span ID, version và trace flags.
- `tracestate`: vendor-specific tracing state.
- `baggage`: context metadata được truyền theo quy tắc baggage.

Jaeger client cũ có thể dùng `uber-trace-id`; một số hệ thống dùng B3 hoặc format riêng. Nếu một service chuyển sang W3C trong khi service bên cạnh chỉ hiểu Jaeger propagation, trace sẽ bị tách ở ranh giới đó.

### Giai đoạn tương thích kép

Trong rollout nhiều service, có thể cấu hình composite propagator để tạm thời đọc/ghi các format cần thiết, nếu OTel SDK và runtime có propagator tương ứng. Một chiến lược thường dùng:

1. Ưu tiên W3C Trace Context cho các service mới.
2. Tạm bật Jaeger hoặc B3 propagator tại boundary còn legacy.
3. Xác định thứ tự extract khi request có nhiều propagation headers.
4. Tránh ghi nhiều format không cần thiết trên mọi hop.
5. Theo dõi tỷ lệ request còn dùng legacy header.
6. Gỡ Jaeger/B3 propagator sau khi mọi producer/consumer đã chuyển đổi.

Không để hai format mang các Trace ID khác nhau cùng tồn tại trong một request rồi chọn tùy tiện. Quy định rõ precedence và kiểm thử khi cả `traceparent` lẫn `uber-trace-id` có mặt. Nếu thư viện không hỗ trợ Jaeger propagator, dùng adapter ở ranh giới hoặc hoàn thành chuyển đổi hai đầu trước khi tắt format cũ.

### Async và messaging

Với Kafka, RabbitMQ hoặc message broker khác, inject trace context vào message headers khi publish và extract khi consume. Trong consumer batch hoặc fan-in, một message có thể liên kết tới nhiều upstream traces; span links thường biểu diễn tốt hơn việc gán một parent duy nhất.

Với thread pool, coroutine, reactive stream hoặc callback, đảm bảo OTel Context được propagate qua async boundary. Nếu context không được truyền, span downstream có thể trở thành root mới dù HTTP/message header đã đúng.

### Baggage

Baggage có thể mang tenant, request class hoặc business correlation data, nhưng mọi giá trị đều có thể được propagate qua nhiều service. Chỉ dùng key cần thiết, giới hạn kích thước và không truyền access token, session ID, email hoặc dữ liệu nhạy cảm. Không mặc định baggage được lưu như span attribute; nếu cần query trong Jaeger, chỉ copy các giá trị được phép vào attributes có kiểm soát.

## Chuyển sampling policy

Jaeger client cũ có thể dùng constant, probabilistic, rate-limiting hoặc remote sampling. OTel SDK có sampler API riêng; các policy cũ không tự chuyển đổi chỉ vì thay exporter.

| Sampling cũ | Hướng ánh xạ | Điều cần xác minh |
|---|---|---|
| Constant sample all | OTel AlwaysOn | Tăng ingest/storage nếu trước đây có sampling |
| Constant drop all | OTel AlwaysOff | Chỉ dùng trong trường hợp chủ đích |
| Probabilistic | Trace ID ratio-based sampler | Tỷ lệ và parent-based behavior |
| Parent-based | ParentBased sampler | Tôn trọng sampled flag từ upstream |
| Rate limiting | Sampler/collector policy tương ứng | Rate semantics và giới hạn theo process/tenant |
| Remote sampling | Remote strategy provider tương thích OTel hoặc cấu hình quản lý tập trung | Endpoint, refresh interval, fallback và cache behavior |
| Error/latency tail policy | Tail sampling processor ở Collector gateway | Cần đủ span của trace và trace-aware routing |

Không giả định Jaeger remote sampling endpoint được mọi OTel SDK hỗ trợ trực tiếp. Kiểm tra SDK extension hoặc remote sampler implementation của ngôn ngữ đang dùng. Nếu không có, chuyển policy sang sampler được hỗ trợ hoặc dùng tail sampling ở Collector.

### Head sampling và tail sampling

Head sampling quyết định tại SDK khi span bắt đầu. Nó giảm lượng dữ liệu gửi đi nhưng không thể biết kết quả cuối cùng của request. Tail sampling đợi các span tới Collector, sau đó chọn trace dựa trên lỗi, latency, attributes hoặc xác suất; đổi lại phải giữ trace trong memory và định tuyến mọi span cùng Trace ID tới một sampler.

Nếu cần giữ mọi trace lỗi bằng tail sampling, SDK phải gửi đủ dữ liệu để Collector đánh giá. Đặt head sampling 10% rồi tail sampling phía sau không thể giữ các trace lỗi đã bị SDK loại trước đó. Hãy tính capacity, `decision_wait`, active trace count và memory budget trước khi bật tail sampling.

## Cấu hình OTLP exporter và Collector

### Export trực tiếp tới Jaeger v2

Nếu Jaeger v2 mở OTLP receiver, ứng dụng có thể export trực tiếp tới endpoint gRPC hoặc HTTP đã cấu hình. Cổng thường gặp là gRPC `4317` và HTTP `4318`, nhưng phải kiểm tra config thực tế của Jaeger v2 và Kubernetes Service. Không dùng cổng mặc định như một giả định khi endpoint đã được tùy chỉnh.

### Export qua OTel Collector gateway

Collector gateway có thể nhận OTLP, xử lý memory limiter/batch và export tới Jaeger:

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
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true # Chỉ cho lab/private network; production cần TLS phù hợp

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

Đây là cấu hình mẫu cho OpenTelemetry Collector; cần xác minh exporter/receiver components có trong distribution và schema đúng phiên bản. `tls.insecure: true` chỉ minh họa môi trường lab/private được bảo vệ, không phải cấu hình production. Production cần TLS, xác thực, retry và queue phù hợp với yêu cầu durability. Jaeger v2 phải có OTLP receiver được bật và endpoint khớp với cấu hình exporter.

## Mapping dữ liệu và kiểm soát chất lượng trace

Sau migration, không chỉ so sánh số trace. Kiểm tra các khía cạnh sau:

| Tiêu chí | Trước migration | Sau migration cần xác nhận |
|---|---|---|
| Service identity | Jaeger process/service tags | `service.name` và resource attributes |
| Trace continuity | `uber-trace-id`/B3/custom headers | W3C hoặc composite propagator theo kế hoạch |
| Parent-child | OpenTracing references | OTel parent context và span links |
| Error | `error=true`, log fields | Span status ERROR và exception event |
| HTTP/DB/RPC tags | Custom/legacy keys | Semantic conventions nhất quán |
| Baggage | Jaeger/OpenTracing baggage | OTel Baggage và allowlist |
| Sampling | Jaeger client sampler | OTel SDK sampler hoặc tail sampling policy |
| Export | Jaeger Agent/Thrift reporter | OTLP exporter và queue/retry |
| Lifecycle | Reporter flush/close | Batch processor flush và SDK shutdown |

Đặt một service migration pilot có traffic đại diện. So sánh trace tree, số span, service name, operation, error status, duration, parent-child, links và baggage. Số trace tổng có thể thay đổi do sampling, vì vậy cần so sánh theo sampling policy tương đương.

## Rollout từng bước

### Giai đoạn 1: chuẩn hóa backend

1. Bật OTLP receiver ở Jaeger v2 hoặc OTel Collector gateway.
2. Xác nhận endpoint, TLS, authentication và storage write.
3. Gửi một trace canary từ OTel SDK.
4. Tìm lại trace trong Jaeger Query/UI bằng Trace ID.

### Giai đoạn 2: chuyển một service pilot

1. Chọn service ít phụ thuộc hoặc có test tốt.
2. Thêm OTel SDK/exporter và resource attributes.
3. Chuyển một instrumentation path trước, ví dụ HTTP server/client.
4. Duy trì propagation tương thích với các service chưa chuyển.
5. Kiểm tra sampling, baggage và error semantics.
6. Đo CPU, memory, export failures và trace completeness.

### Giai đoạn 3: chuyển theo nhóm dependency

Chuyển các service theo từng nhánh request hoặc domain. Ưu tiên các boundary có thể kiểm thử end-to-end. Nếu một service gọi service legacy, bảo đảm cả hai bên hiểu propagation format đang dùng. Tránh đổi propagation, sampling và exporter cùng lúc nếu không cần thiết; chia thay đổi để dễ khoanh vùng.

### Giai đoạn 4: loại bỏ client cũ

1. Kiểm tra không còn Jaeger client tracer được khởi tạo.
2. Kiểm tra không còn `uber-trace-id` hoặc protocol cũ ngoài các boundary đã thống nhất.
3. Gỡ Jaeger Agent/legacy reporter nếu không còn consumer.
4. Gỡ OpenTracing shim khi instrumentation native đã thay thế.
5. Gỡ dependency cũ và cấu hình sampler/reporter không còn dùng.
6. Cập nhật runbook, dashboard và semantic convention queries.

## Rollback và tương thích trong thời gian chuyển đổi

Giữ khả năng rollback theo service, không rollback toàn bộ tracing backend chỉ vì một service pilot có lỗi. Một số nguyên tắc:

- Không xóa Jaeger client dependency trước khi OTel path đã được xác nhận.
- Giữ endpoint cũ trong giai đoạn pilot nếu kiến trúc cho phép, nhưng không export duplicate cùng một span sang hai backend trừ khi đã tính tác động.
- Định nghĩa rõ propagator precedence khi cả legacy và W3C headers cùng xuất hiện.
- Ghi lại phiên bản SDK, exporter, instrumentation và config sampling trong release.
- Nếu OTel exporter lỗi, dùng retry/queue phù hợp; không âm thầm tạo root trace mới để che propagation failure.
- Có thể quay lại bản ứng dụng trước nếu OTel instrumentation gây lỗi, nhưng giữ dữ liệu trace đã ghi trong Jaeger storage.

Nếu dual-write trong một thời gian, cần tránh tạo hai span khác nhau cho cùng operation hoặc tăng gấp đôi ingest. Dual-write chỉ nên là bước so sánh có thời hạn và có metric phân biệt nguồn dữ liệu.

## Chẩn đoán lỗi migration

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace bị tách tại service boundary | Legacy và W3C propagation không tương thích | Kiểm tra `traceparent`, `uber-trace-id`, propagator precedence |
| Trace ID mới xuất hiện ở mỗi service | Context không được extract hoặc async context bị mất | Kiểm tra HTTP/message instrumentation và context propagation |
| Jaeger không nhận span | Sai OTLP endpoint, protocol, TLS hoặc auth | Kiểm tra exporter logs, receiver endpoint và network path |
| Export timeout hoặc queue tăng | Jaeger/Collector/storage chậm hoặc retry không đủ | Kiểm tra exporter queue, receiver errors và storage latency |
| Service hiển thị tên khác | Thiếu hoặc sai `service.name` | Kiểm tra Resource attributes và SDK bootstrap |
| Trace thiếu span sau migration | Head sampling, policy khác hoặc sampler capacity | So sánh sampling config và processor decision metrics |
| Trace lỗi không được giữ | SDK đã head-drop hoặc error status không được ghi | Kiểm tra sampler upstream, span status và error events |
| Span cha/con sai | `childOf`/`followsFrom` ánh xạ sai hoặc context scope lỗi | Kiểm tra parent context và links |
| Span trùng lặp | Auto-instrumentation và manual span bọc cùng operation hoặc dual-write | Kiểm tra instrumentation coverage và exporter paths |
| Baggage không tới downstream | Propagator chưa bật hoặc key bị lọc | Kiểm tra baggage propagator và allowlist |
| Attributes không tìm được | Semantic convention key/type thay đổi | Mở span detail và cập nhật query/dashboard |
| Ứng dụng mất span khi shutdown | Batch processor chưa flush/close | Kiểm tra shutdown hook và forceFlush |
| Trace volume tăng đột biến | Head sampler chuyển sang AlwaysOn hoặc policy bị thay đổi | So sánh sampling ratio, trace rate và tail sampler |
| Shim không tạo span | API mapping/bridge version không tương thích | Kiểm tra artifact, supported APIs và SDK registration |

Quy trình khoanh vùng:

1. Xác nhận exporter endpoint và Jaeger OTLP receiver.
2. Kiểm tra exporter errors, retry, queue và TLS/auth.
3. Dùng một Trace ID canary xuyên qua ít nhất hai service.
4. So sánh propagation headers ở từng boundary.
5. Kiểm tra parent span, links và async context.
6. Kiểm tra `service.name`, attributes, status và events.
7. Đối chiếu sampling decisions trước/sau migration.
8. Kiểm tra flush/shutdown và các duplicate instrumentation paths.

## Thực hành có hướng dẫn

### Bài 1: thay exporter Jaeger bằng OTLP

1. Tạo OTel SDK tracer provider cho service test.
2. Đặt `service.name`, version và environment resource attributes.
3. Cấu hình OTLP gRPC exporter tới Jaeger v2 hoặc Collector gateway.
4. Tạo một span root và một span child.
5. Tìm trace trong Jaeger UI bằng Trace ID.

### Bài 2: chuyển OpenTracing instrumentation bằng shim

1. Giữ một thư viện instrumentation đang yêu cầu OpenTracing API.
2. Tạo OTel SDK và cung cấp shim tương thích.
3. Gửi request qua thư viện cũ.
4. Xác nhận span được export bằng OTLP và xuất hiện trong Jaeger.
5. Kiểm tra tags, events, baggage và parent-child semantics.

### Bài 3: tương thích propagation

1. Chạy service A dùng W3C Trace Context và service B còn dùng legacy propagation.
2. Cấu hình composite propagator/adapter theo thư viện hỗ trợ.
3. Gửi request xuyên qua A → B.
4. Kiểm tra hai service cùng Trace ID và parent-child đúng.
5. Tắt legacy propagator sau khi cả hai đầu đã chuyển đổi.

### Bài 4: so sánh sampling

1. Ghi lại Jaeger client sampler cũ.
2. Cấu hình OTel sampler có semantics tương đương.
3. Gửi workload có trace thành công, lỗi và chậm.
4. So sánh số trace được giữ và phân bố theo policy.
5. Nếu thử tail sampling, gửi đủ trace từ SDK và định tuyến theo Trace ID.

### Bài 5: shutdown và flush

1. Gửi batch trace liên tục trong service test.
2. Thực hiện graceful shutdown.
3. Gọi force flush/close theo lifecycle SDK.
4. Kiểm tra các trace cuối cùng đã xuất hiện trong Jaeger.
5. So sánh với trường hợp kill process đột ngột để hiểu giới hạn durability.

## Checklist migration

- [ ] Đã kiểm kê Jaeger client, OpenTracing API, instrumentation và propagation formats.
- [ ] Đã lưu trace mẫu và sampling behavior trước migration.
- [ ] OTel SDK/API/exporter phù hợp với ngôn ngữ và phiên bản runtime.
- [ ] `service.name` ổn định và resource attributes được cấu hình.
- [ ] OTLP endpoint, protocol, TLS và authentication được kiểm tra.
- [ ] Tags được ánh xạ sang semantic conventions phù hợp.
- [ ] Logs được ánh xạ thành span events có chọn lọc.
- [ ] `childOf` và `followsFrom` được ánh xạ đúng parent/links.
- [ ] Baggage có allowlist và không chứa secret/PII không cần thiết.
- [ ] W3C và legacy propagation có precedence rõ trong giai đoạn chuyển tiếp.
- [ ] Async context được propagate qua thread pool/coroutine/message boundaries.
- [ ] Sampling policy mới tương đương hoặc có thay đổi được phê duyệt.
- [ ] Tail sampling có capacity, memory budget và trace-aware routing nếu sử dụng.
- [ ] Batch processor được flush khi shutdown.
- [ ] Không có duplicate instrumentation hoặc dual-write ngoài kế hoạch.
- [ ] Trace canary xuyên nhiều service có cùng Trace ID và parent-child đúng.
- [ ] Dashboard/alerts được cập nhật theo semantic convention mới.
- [ ] Có rollback plan và tiêu chí kết thúc giai đoạn shim.
- [ ] Đã gỡ Jaeger client/OpenTracing dependency chỉ sau khi xác nhận không còn sử dụng.

## Nguyên tắc ghi nhớ

Migration từ Jaeger client hoặc OpenTracing sang OTel cần giữ nguyên ngữ nghĩa trace, không chỉ thay exporter. Ánh xạ tags thành attributes, logs thành events, baggage sang OTel Baggage, parent-child thành context và `followsFrom` thành links khi phù hợp. Dùng `service.name` ổn định, OTLP exporter tới Jaeger v2, W3C Trace Context và sampling policy đã được kiểm chứng. Shim có thể hỗ trợ giai đoạn chuyển tiếp nhưng nên có kế hoạch loại bỏ. Chuyển từng service, kiểm tra Trace ID/parent span xuyên boundary, flush khi shutdown và chỉ gỡ client cũ sau khi trace canary cùng sampling behavior đã đạt yêu cầu.

## Tài liệu tham khảo

- [Jaeger Migration Guide](https://www.jaegertracing.io/docs/2.23/migration/) — định hướng chuyển từ Jaeger client sang OpenTelemetry.
- [OpenTelemetry Migration](https://opentelemetry.io/docs/migration/) — hướng dẫn migration API, SDK và instrumentation.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — tracer, span, context, events và links.
- [OpenTelemetry Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — sampler, span processor, resource và lifecycle.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — W3C Trace Context và baggage propagation.
- [OpenTracing Compatibility Shim for OpenTelemetry Java](https://github.com/open-telemetry/opentelemetry-java/tree/main/opentracing-shim) — bridge OpenTracing instrumentation trong Java.
- [OpenTelemetry OTLP Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — OTLP exporter behavior, retry và timeout.
