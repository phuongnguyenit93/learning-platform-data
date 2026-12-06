# OTLP/gRPC và OTLP/HTTP với protobuf

OpenTelemetry Protocol (OTLP) là giao thức chuẩn để gửi traces, metrics và logs từ SDK hoặc agent đến OpenTelemetry Collector hay backend hỗ trợ OTLP. OTLP có hai cách truyền phổ biến: **OTLP/gRPC** và **OTLP/HTTP với protobuf**. Cả hai dùng mô hình dữ liệu OpenTelemetry và protobuf schema, nhưng khác nhau ở transport, cách định tuyến request, endpoint và yêu cầu của hạ tầng mạng.

Với ứng dụng Java/Spring Boot, chọn đúng protocol giúp exporter kết nối đúng receiver, proxy và cổng mạng. Cần phân biệt endpoint gRPC với endpoint HTTP: gRPC gọi RPC method của OTLP service, còn HTTP gửi POST đến đường dẫn riêng cho từng tín hiệu như traces, metrics hoặc logs.

## 1. OTLP là gì?

OTLP định nghĩa cách mã hóa và truyền dữ liệu telemetry từ nguồn phát đến hệ thống nhận. Nó hỗ trợ ba tín hiệu:

- **Traces:** spans và quan hệ parent-child.
- **Metrics:** metric descriptors, data points, temporality và attributes.
- **Logs:** LogRecords, severity, body, attributes và trace context.

OTLP định nghĩa schema dữ liệu và các giao thức truyền tải. Khi dùng protobuf, các trường dữ liệu được serialize theo Protocol Buffers trước khi truyền qua gRPC hoặc HTTP.

Luồng phổ biến:

~~~mermaid
flowchart LR
    A[Java application / Java Agent] --> B[OTLP exporter]
    B --> C{OTLP transport}
    C -->|gRPC| D[Collector gRPC receiver]
    C -->|HTTP protobuf| E[Collector HTTP receiver]
    D --> F[Collector pipelines]
    E --> F
    F --> G[Telemetry backend]
~~~

Exporter là thành phần gửi telemetry. Receiver của Collector là thành phần tiếp nhận. Protocol, endpoint và cấu hình TLS ở hai phía phải tương thích.

## 2. Hai cách truyền cùng một mô hình dữ liệu

OTLP/gRPC và OTLP/HTTP với protobuf không phải hai định dạng telemetry khác nhau. Cả hai truyền cùng các cấu trúc OTLP cho traces, metrics và logs.

| Tiêu chí | OTLP/gRPC | OTLP/HTTP với protobuf |
| --- | --- | --- |
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Payload | Protobuf trong gRPC message framing | Protobuf binary |
| Content type | Thường là application/grpc | application/x-protobuf |
| Định tuyến | gRPC service và method | HTTP path theo tín hiệu |
| Endpoint mặc định thường dùng | Cổng 4317 | Cổng 4318 |
| Hạ tầng trung gian | Cần hỗ trợ HTTP/2 và gRPC | Thường tương thích với HTTP proxy hơn |
| Mã trạng thái | gRPC status và response message | HTTP status và OTLP response body |
| Tích hợp mạng | Phù hợp môi trường đã hỗ trợ gRPC | Hữu ích khi hạ tầng ưu tiên HTTP |

Cổng 4317 và 4318 là các cổng OTLP mặc định theo quy ước triển khai phổ biến. Collector có thể cấu hình cổng khác; exporter phải trỏ đúng địa chỉ receiver đang lắng nghe.

## 3. OTLP/gRPC hoạt động như thế nào?

OTLP/gRPC gọi các RPC service được định nghĩa trong OTLP protobuf schema. Ví dụ, trace export sử dụng RPC Export của TraceService; metrics và logs có service tương ứng.

gRPC dùng HTTP/2, có framing và cơ chế status riêng. Payload là protobuf message, nhưng không phải một HTTP POST đơn giản đến đường dẫn /v1/traces.

Mỗi tín hiệu được gửi qua RPC Export của service tương ứng:

| Tín hiệu | gRPC service/method |
| --- | --- |
| Traces | `opentelemetry.proto.collector.trace.v1.TraceService/Export` |
| Metrics | `opentelemetry.proto.collector.metrics.v1.MetricsService/Export` |
| Logs | `opentelemetry.proto.collector.logs.v1.LogsService/Export` |

Đây là method path do gRPC client sử dụng trên kết nối HTTP/2. Ứng dụng chỉ cấu hình địa chỉ receiver; exporter tự gọi method tương ứng theo signal.

Các đặc điểm quan trọng:

- Kết nối đến địa chỉ gRPC receiver, thường là host và port 4317.
- Giao thức yêu cầu HTTP/2.
- TLS có thể được dùng để mã hóa và xác thực server/client.
- Proxy hoặc load balancer ở giữa phải hỗ trợ gRPC/HTTP2 đúng cách.
- Lỗi được thể hiện qua gRPC status và response của OTLP.
- Response có thể chứa partial success để báo một phần dữ liệu bị từ chối.

Không thêm hậu tố /v1/traces vào endpoint gRPC như cách cấu hình HTTP. gRPC client gọi RPC method tương ứng; đường dẫn method được xác định bởi service definition.

## 4. OTLP/HTTP với protobuf hoạt động như thế nào?

OTLP/HTTP dùng HTTP POST với protobuf binary trong request body. Mỗi tín hiệu có endpoint path riêng:

| Tín hiệu | HTTP path |
| --- | --- |
| Traces | /v1/traces |
| Metrics | /v1/metrics |
| Logs | /v1/logs |

Ví dụ request trace:

~~~http
POST /v1/traces HTTP/1.1
Host: otel-collector:4318
Content-Type: application/x-protobuf
Content-Length: ...

<protobuf binary payload>
~~~

Exporter gửi protobuf binary; Collector giải mã payload thành OTLP request. HTTP response trả mã trạng thái và có thể chứa OTLP response protobuf, bao gồm thông tin partial success.

OTLP/HTTP với protobuf không đồng nghĩa với gửi JSON qua REST API. Nếu cấu hình protocol là http/protobuf, payload là protobuf binary. Hãy kiểm tra đúng protocol thay vì chỉ nhìn thấy HTTP URL rồi giả định body là JSON.

## 5. Endpoint và đường dẫn theo từng tín hiệu

Với HTTP, endpoint phải trỏ đúng path cho signal. Nếu dùng endpoint chung, exporter autoconfigure có thể tự nối path tương ứng; nếu dùng endpoint riêng theo signal, giá trị cần chứa URL đầy đủ theo quy tắc cấu hình.

Ví dụ endpoint riêng cho traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
~~~

Metrics và logs có endpoint tương ứng:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

Với endpoint chung:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Trong cấu hình OTLP/HTTP của Java autoconfigure/Java Agent, endpoint chung là base URL; exporter thêm path theo tín hiệu. Ngược lại, endpoint riêng như OTEL_EXPORTER_OTLP_TRACES_ENDPOINT được dùng như URL hoàn chỉnh, nên cần có /v1/traces. Hành vi cụ thể cần được xác nhận theo phiên bản SDK/exporter đang triển khai.

Với gRPC, endpoint thường chỉ là địa chỉ receiver:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Không ghép /v1/traces vào địa chỉ gRPC. Đó là HTTP path, không phải endpoint gRPC.

## 6. Cấu hình Collector nhận cả gRPC và HTTP

OpenTelemetry Collector có thể mở cả hai protocol trên cùng OTLP receiver. Ví dụ cấu hình:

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
    limit_mib: 1024
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Cấu hình minh họa bật cả hai receiver protocol và ba signal pipeline. Debug exporter hữu ích khi thử nghiệm; production thường thay bằng exporter tới backend hoặc gateway tiếp theo.

Khi Collector chạy trong container, bind 0.0.0.0 cho phép nhận kết nối qua network interface của container. Cần giới hạn exposure bằng network policy, firewall hoặc service binding phù hợp; không nên công khai OTLP receiver ra Internet mà không có xác thực và bảo vệ mạng.

## 7. Dùng OTLP/gRPC exporter trong Java SDK

OpenTelemetry Java cung cấp OTLP gRPC exporter. Dependency thường dùng là artifact exporter OTLP, với version được quản lý bằng OpenTelemetry BOM.

Ví dụ cấu hình trace exporter:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

Exporter gửi span qua gRPC. BatchSpanProcessor gom span đã kết thúc thành batch trước khi export, giúp tránh mở một request export riêng cho từng span.

Đoạn mã là phần cấu hình trace provider; ứng dụng hoàn chỉnh cần gắn provider vào OpenTelemetrySdk, cấu hình Resource, sampler, propagators và quản lý shutdown. Nếu Java Agent hoặc Spring Boot starter đã sở hữu SDK, không tạo thêm provider độc lập chỉ để đổi exporter.

## 8. Dùng OTLP/HTTP exporter trong Java SDK

OTLP HTTP exporter dùng protobuf binary qua HTTP POST. Ví dụ:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

Trong ví dụ programmatic này, endpoint HTTP là URL đầy đủ của trace export path. Không chỉ truyền base URL nếu builder đang yêu cầu endpoint signal-specific. Đọc Javadoc của phiên bản exporter để xác nhận endpoint behavior trước khi đưa vào cấu hình dùng chung.

Với HTTP exporter, các đường dẫn cho metrics và logs cũng khác nhau. Dùng exporter tương ứng cho từng tín hiệu nếu tự cấu hình SDK.

## 9. Cấu hình Java Agent bằng environment variables

Khi dùng OpenTelemetry Java Agent, có thể chọn protocol và endpoint mà không thay đổi mã nguồn.

Cấu hình gRPC:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Cấu hình HTTP/protobuf:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Cấu hình endpoint riêng cho traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Có thể cấu hình exporter riêng cho metrics và logs nếu ứng dụng bật các pipeline đó. Không mặc định rằng chỉ cấu hình traces exporter sẽ tự bật cả ba tín hiệu.

Ví dụ chạy Spring Boot:

~~~bash
java   -javaagent:/opt/otel/opentelemetry-javaagent.jar   -Dotel.service.name=order-service   -Dotel.exporter.otlp.protocol=http/protobuf   -Dotel.exporter.otlp.endpoint=http://otel-collector:4318   -Dotel.traces.exporter=otlp   -jar application.jar
~~~

Có thể dùng biến môi trường thay system property. Trong Docker/Kubernetes, cấu hình cần được đưa vào đúng container và tiến trình JVM. Ghim phiên bản agent để tránh thay đổi hành vi exporter ngoài dự kiến khi rollout.

## 10. Dependency Maven và quản lý phiên bản

Khi tự cấu hình SDK, ứng dụng cần SDK và exporter phù hợp. Ví dụ dependency exporter OTLP:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
~~~

Nên quản lý version bằng OpenTelemetry BOM để API, SDK và exporter tương thích:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>1.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Giá trị 1.x.y chỉ là placeholder; hãy chọn phiên bản phát hành đã được kiểm thử với JDK, agent hoặc starter của ứng dụng. Không copy placeholder vào build file. Nếu Java Agent đã cung cấp SDK/exporter runtime, dependency programmatic có thể không cần thiết trừ khi ứng dụng chủ động tự cấu hình SDK.

## 11. Headers, authentication và metadata

OTLP có thể cần headers để xác thực hoặc định tuyến qua gateway. Java exporter cho phép cấu hình headers; autoconfigure có thể dùng biến môi trường headers theo quy ước exporter.

Ví dụ minh họa:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=api-key=REPLACE_WITH_SECRET
~~~

Không commit API key hoặc token vào repository. Dùng secret manager hoặc Kubernetes Secret và hạn chế quyền đọc. Với HTTP, headers được gửi trong HTTP request; với gRPC, thông tin tương ứng được truyền dưới dạng metadata.

Nếu gateway yêu cầu nhiều header, hãy xác nhận cách encode danh sách key-value theo phiên bản exporter. Tránh đặt giá trị có dấu phẩy hoặc ký tự đặc biệt mà không encode theo quy tắc cấu hình.

## 12. Compression và timeout

Payload telemetry có thể lớn khi ứng dụng phát nhiều spans, metric data points hoặc log records. OTLP exporters có thể hỗ trợ nén gzip để giảm băng thông, đổi lại tốn CPU để nén/giải nén.

Ví dụ cấu hình:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Timeout được tính bằng millisecond trong cấu hình môi trường phổ biến. Hãy kiểm tra đơn vị và giới hạn của phiên bản SDK/exporter đang dùng.

Không đặt timeout quá ngắn khiến batch export thường xuyên thất bại khi Collector bận. Cũng không đặt timeout quá dài nếu ứng dụng cần shutdown nhanh. Cần cân bằng timeout, batch size, export interval, retry và thời gian shutdown của tiến trình.

## 13. TLS và bảo vệ đường truyền

Trong môi trường production, OTLP nên được truyền qua network tin cậy hoặc kết nối TLS. Với HTTPS/gRPC TLS, exporter cần trust CA của Collector/gateway. Nếu dùng mutual TLS, cần cấu hình client certificate và private key theo khả năng exporter.

Các nguyên tắc:

- Dùng HTTPS hoặc gRPC TLS khi telemetry đi qua mạng không tin cậy.
- Kiểm tra hostname và certificate chain.
- Quản lý CA/client certificate qua secret hoặc volume được bảo vệ.
- Không tắt xác minh certificate trong production.
- Không gửi credentials trong URL query string.
- Giới hạn receiver bằng firewall, network policy hoặc private network.
- Dùng authentication extension hoặc gateway nếu Collector cần xác thực client.

HTTP/protobuf không tự an toàn hơn gRPC và gRPC không tự an toàn hơn HTTP. Bảo mật phụ thuộc TLS, authentication, network exposure và cách quản lý secrets.

## 14. Proxy và load balancer

OTLP/HTTP thường dễ đi qua HTTP reverse proxy hơn vì sử dụng POST và path chuẩn. Proxy có thể định tuyến /v1/traces, /v1/metrics và /v1/logs đến backend hoặc Collector tương ứng.

OTLP/gRPC yêu cầu proxy hỗ trợ HTTP/2 và gRPC end-to-end hoặc có khả năng terminate/forward gRPC đúng cách. Nếu proxy chỉ hỗ trợ HTTP/1.1, gRPC có thể thất bại dù cổng TCP mở.

Khi dùng load balancer, kiểm tra:

- Protocol negotiation và HTTP/2 support.
- Timeout idle connection và request.
- Request/body size limits.
- TLS termination và certificate chain.
- Health check của receiver.
- Retry behavior và khả năng xử lý duplicate delivery.
- Routing đúng path với HTTP hoặc RPC method với gRPC.

Một cổng mở không chứng minh protocol đã hoạt động. Hãy kiểm tra request export thực tế và phản hồi của Collector.

## 15. Partial success và lỗi export

OTLP receiver có thể chấp nhận một phần dữ liệu và từ chối phần còn lại. Response có thể báo partial success cùng số lượng rejected spans/data points/log records và thông điệp giải thích.

Do đó, HTTP 200 hoặc gRPC OK không nhất thiết có nghĩa mọi record đều được lưu. Exporter và Collector log cần được kiểm tra khi response chứa partial success.

Các lỗi thường gặp:

- Endpoint sai cổng hoặc sai path.
- Dùng HTTP exporter nhưng Collector chỉ mở gRPC receiver.
- Dùng gRPC nhưng proxy không hỗ trợ HTTP/2.
- TLS trust hoặc hostname không khớp.
- Authentication header thiếu hoặc sai.
- Payload vượt giới hạn của proxy/receiver.
- Collector quá tải hoặc memory limiter từ chối dữ liệu.
- Exporter timeout hoặc queue đầy.
- Partial success khiến một phần record bị loại.

Không coi mọi lỗi export là lỗi instrumentation. Span có thể được tạo đúng nhưng không đến backend do transport, endpoint, TLS hoặc receiver.

## 16. Chọn gRPC hay HTTP/protobuf?

| Bối cảnh | Lựa chọn thường phù hợp |
| --- | --- |
| Hạ tầng đã hỗ trợ HTTP/2 và gRPC ổn định | OTLP/gRPC |
| Môi trường dùng HTTP reverse proxy tiêu chuẩn | OTLP/HTTP protobuf |
| Gateway định tuyến theo URL path | OTLP/HTTP protobuf |
| Service mesh hỗ trợ gRPC đầy đủ | OTLP/gRPC có thể phù hợp |
| Mạng giới hạn hoặc proxy chỉ hỗ trợ HTTP/1.1 | OTLP/HTTP protobuf |
| Hệ thống có yêu cầu tương thích transport cụ thể | Chọn theo receiver và gateway hỗ trợ |

Không có protocol tốt nhất cho mọi môi trường. Chọn theo năng lực của Collector, gateway, proxy, service mesh, chính sách TLS và cách vận hành. Giữ protocol nhất quán trong từng deployment để giảm nhầm lẫn khi debug.

## 17. Kiểm thử end-to-end

Có thể xác minh exporter bằng một trace thử:

1. Khởi chạy Collector với receiver đúng protocol.
2. Xác nhận receiver lắng nghe đúng cổng.
3. Cấu hình Java Agent hoặc SDK trỏ đến endpoint.
4. Gửi request tạo một span có tên dễ nhận diện.
5. Kiểm tra log Collector cho biết đã nhận telemetry.
6. Xác nhận trace đến backend.
7. Kiểm tra partial success, exporter timeout và TLS/authentication.
8. Thử restart Collector để xác nhận ứng dụng xử lý lỗi tạm thời theo cấu hình.
9. Kiểm tra shutdown ứng dụng có flush telemetry trong giới hạn thời gian.

Với HTTP/protobuf, xác nhận path theo signal. Với gRPC, xác nhận client gọi đúng gRPC receiver và proxy hỗ trợ HTTP/2. Không dùng một phép thử TCP đơn giản để kết luận OTLP export thành công.

## 18. Bảng lỗi và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| HTTP 404 | Thiếu hoặc sai /v1/traces, /v1/metrics, /v1/logs | Kiểm tra endpoint đầy đủ và path routing |
| HTTP 415 | Content type hoặc payload không đúng protocol | Xác nhận exporter dùng http/protobuf và receiver OTLP HTTP |
| Connection refused | Sai host/port hoặc receiver chưa bind | Kiểm tra cấu hình receiver và network |
| gRPC unavailable | Receiver/proxy không hỗ trợ gRPC hoặc HTTP/2 | Kiểm tra gRPC service, TLS/ALPN và proxy |
| TLS handshake failed | CA, hostname hoặc client certificate sai | Kiểm tra trust chain và mTLS |
| Unauthorized/Forbidden | Header hoặc credential không hợp lệ | Kiểm tra authentication config và secret |
| Không thấy metric/log | Chỉ bật traces exporter hoặc pipeline chưa cấu hình | Kiểm tra exporter/receiver/pipeline theo signal |
| Một phần span bị mất | Partial success hoặc giới hạn receiver | Kiểm tra response và Collector logs |
| Export chậm | Timeout, queue hoặc Collector quá tải | Theo dõi batch processor, queue và memory |
| HTTP hoạt động nhưng gRPC lỗi | Proxy chỉ hỗ trợ HTTP/1.1 | Bật HTTP/2/gRPC hoặc chuyển HTTP/protobuf |

## 19. Checklist triển khai

- [ ] Xác định exporter dùng OTLP/gRPC hay OTLP/HTTP protobuf.
- [ ] Xác nhận Collector mở đúng receiver và port.
- [ ] Với gRPC, dùng endpoint host:port và bảo đảm HTTP/2.
- [ ] Với HTTP, dùng POST path đúng theo signal.
- [ ] Phân biệt endpoint chung và endpoint riêng theo signal.
- [ ] Cấu hình protocol khớp với exporter và receiver.
- [ ] Dùng protobuf binary cho http/protobuf.
- [ ] Quản lý TLS, authentication và headers an toàn.
- [ ] Cấu hình timeout và compression theo tải.
- [ ] Kiểm tra proxy/body limit/idle timeout.
- [ ] Theo dõi partial success, exporter queue và Collector errors.
- [ ] Xác nhận traces, metrics và logs được bật riêng theo nhu cầu.
- [ ] Kiểm tra dữ liệu đến backend sau một request thực tế.
- [ ] Ghim phiên bản Java Agent, SDK và exporter đã kiểm thử.

OTLP/gRPC và OTLP/HTTP protobuf truyền cùng mô hình telemetry nhưng có quy tắc transport và endpoint khác nhau. gRPC dùng HTTP/2 và RPC service method; HTTP/protobuf dùng POST đến path riêng cho traces, metrics và logs. Khi cấu hình đúng protocol, endpoint, TLS và receiver, ứng dụng Java/Spring Boot có thể xuất telemetry ổn định qua Collector và phân biệt rõ lỗi tạo dữ liệu với lỗi vận chuyển dữ liệu.
