# Kiểm chứng dữ liệu đầu tiên tại điểm nhận

Sau khi ứng dụng Java/Spring Boot đã được cấu hình OpenTelemetry (OTel) và Collector đã khởi động, bước tiếp theo là chứng minh telemetry thực sự đi hết đường từ ứng dụng tới điểm nhận. Việc JVM khởi động thành công hoặc Collector mở cổng OTLP chưa chứng minh ứng dụng đã gửi dữ liệu. Cần tạo một thao tác có instrumentation, gửi request, quan sát dữ liệu ở receiver/exporter và đối chiếu các trường nhận diện.

Bài này tập trung vào lần kiểm chứng đầu tiên: dùng OpenTelemetry Collector làm điểm nhận OTLP và debug exporter để in dữ liệu đã nhận ra log. Cách kiểm tra này giúp tách biệt ba tình huống thường bị nhầm lẫn: ứng dụng chưa tạo telemetry, ứng dụng không gửi được dữ liệu, hoặc Collector nhận dữ liệu nhưng pipeline không xuất nó tới nơi kiểm tra.

## Điều kiện để một lần kiểm chứng có ý nghĩa

Trước khi gửi request, cần xác nhận bốn điều kiện:

| Điều kiện | Bằng chứng cần có |
| --- | --- |
| Ứng dụng có instrumentation | Java agent được nạp hoặc OTel SDK đã được khởi tạo; thao tác kiểm tra đi qua thành phần được instrument. |
| Ứng dụng biết điểm nhận | Endpoint OTLP, protocol và cổng khớp với receiver của Collector. |
| Collector có pipeline nhận tín hiệu | Pipeline tương ứng khai báo receiver, processor và exporter. |
| Có cách quan sát dữ liệu nhận được | Debug exporter được cấu hình và log của Collector có thể đọc được. |

Một request HTTP chỉ tạo span nếu HTTP server/framework đang được instrument. Nếu ứng dụng tự quản lý SDK nhưng chưa tạo span thủ công và chưa instrument server, request có thể hoàn tất bình thường mà không có trace. Vì vậy, trước khi chẩn đoán mạng, hãy xác định chính xác thao tác nào được kỳ vọng tạo telemetry.

## Cấu hình Collector làm điểm nhận thử nghiệm

Trong môi trường local, Collector có thể nhận OTLP qua gRPC ở cổng `4317` hoặc HTTP ở cổng `4318`. Ví dụ cấu hình sau mở cả hai protocol, gom dữ liệu theo batch và in chi tiết các tín hiệu đã nhận:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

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
```

Mỗi pipeline có ba phần: receiver nhận dữ liệu, processor xử lý và exporter chuyển tiếp. Khai báo pipeline `traces` không tự tạo trace; nó chỉ cho phép Collector nhận trace do ứng dụng gửi. Tương tự, pipeline `metrics` và `logs` sẵn sàng tiếp nhận hai tín hiệu đó nhưng ứng dụng vẫn phải có instrumentation và exporter tương ứng.

Với Docker Compose, publish cổng về loopback của máy phát triển:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:${OTEL_COLLECTOR_VERSION:?set OTEL_COLLECTOR_VERSION}
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector-config.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

Đặt `OTEL_COLLECTOR_VERSION` trong file `.env` bằng một tag Collector đã chọn và pin rõ ràng. Dùng bản `contrib` trong ví dụ vì cấu hình dựa vào các component có trong bản phân phối đó. Khi thay image hoặc phiên bản, xác minh receiver và exporter vẫn có sẵn.

Khởi động Collector và mở log:

```bash
docker compose up -d
docker compose logs -f otel-collector
```

Khi Collector khởi động, log cho biết tiến trình và các receiver đã được cấu hình. Đây mới là bằng chứng Collector sẵn sàng; bằng chứng dữ liệu đã tới chỉ xuất hiện sau khi có telemetry được gửi và debug exporter in ra nội dung tương ứng.

## Cấu hình ứng dụng gửi đúng endpoint

Nếu ứng dụng chạy trực tiếp trên máy host, có thể dùng Java agent với OTLP/gRPC:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=development
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar target/order-service.jar
```

Đường dẫn agent và JAR phải khớp môi trường thực tế. Nếu ứng dụng và Collector chạy trong cùng Docker Compose network, dùng hostname service, ví dụ `http://otel-collector:4317`; `localhost` trong container ứng dụng chỉ trỏ về chính container ứng dụng.

Nếu chọn OTLP/HTTP, cấu hình protocol tương ứng và endpoint HTTP của Collector, thường là cổng `4318`. Không gửi gRPC tới receiver HTTP hoặc ngược lại. Với endpoint HTTP chung, exporter có thể tự thêm đường dẫn theo từng tín hiệu; nếu cấu hình endpoint riêng cho từng signal, hãy kiểm tra đường dẫn OTLP tương ứng của exporter đang dùng.

Nếu ứng dụng tự quản lý SDK, endpoint được đặt ở exporter trong cấu hình SDK hoặc qua autoconfiguration. Ví dụ với Java SDK:

```java
OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();
```

Không cần đặt endpoint ở cả agent và một SDK riêng cùng lúc nếu chưa có chủ đích kiến trúc. Chọn một nơi sở hữu SDK/exporter cho tiến trình để tránh gửi trùng hoặc khó xác định nguồn telemetry.

## Tạo một request có thể quan sát

Với Java agent, một endpoint Spring MVC được hỗ trợ thường tạo server span khi nhận HTTP request. Có thể dùng endpoint kiểm tra sẵn có của ứng dụng hoặc tạo một endpoint thử nghiệm không làm thay đổi dữ liệu nghiệp vụ:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TelemetryProbeController {

    @GetMapping("/demo/otel")
    public String probe() {
        return "OpenTelemetry probe";
    }
}
```

Gọi endpoint:

```bash
curl -i http://localhost:8080/demo/otel
```

Nếu server instrumentation hoạt động, agent tạo span cho request đến endpoint. Nếu chỉ dùng SDK thủ công mà chưa instrument Spring MVC/Servlet, controller trên không tự tạo span OTel. Trong trường hợp đó, thêm một span thủ công quanh thao tác hoặc cấu hình instrumentation server phù hợp trước khi thực hiện kiểm tra.

Một lần kiểm chứng nên tạo một request có thể nhận diện, chạy khi log Collector đang được theo dõi. Sau đó tìm bản ghi trace mới trong output của debug exporter thay vì chỉ dựa vào HTTP response `200 OK`: response thành công chứng minh ứng dụng xử lý request, nhưng không chứng minh telemetry đã được xuất.

## Đọc dữ liệu trong debug exporter

Khi nhận trace, debug exporter in thông tin tương tự cấu trúc sau (giá trị ID và thời gian chỉ mang tính minh họa):

```text
ResourceSpans
  Resource
    service.name: "order-service"
    service.namespace: "commerce"
  ScopeSpans
    Scope
      Name: "io.opentelemetry..."
    Span
      Name: "GET /demo/otel"
      SpanContext
        TraceID: 4bf92f3577b34da6a3ce929d0e0e4736
        SpanID: 00f067aa0ba902b7
      Kind: Server
      Status: Unset
```

Định dạng log chính xác có thể khác theo phiên bản Collector và exporter, nhưng cần tìm được các trường có ý nghĩa sau:

- **Resource:** `service.name` xác định dịch vụ; `service.namespace`, `service.version` và `deployment.environment.name` bổ sung phạm vi và môi trường nếu đã cấu hình.
- **Instrumentation scope:** tên thư viện hoặc thành phần đã tạo telemetry.
- **Span name:** tên thao tác đang được quan sát, ví dụ request HTTP hoặc thao tác nghiệp vụ.
- **Trace ID và Span ID:** định danh trace và span; span ID cần có giá trị hợp lệ.
- **Kind và Status:** loại span và trạng thái kết quả theo dữ liệu đã tạo.
- **Attributes và Events:** thuộc tính hoặc sự kiện được instrumentation ghi nhận.

Nếu có nhiều span trong một trace, đối chiếu Trace ID và quan hệ parent để xác định chúng thuộc cùng luồng xử lý. Nếu chỉ có một server span, điều đó có thể đúng với endpoint đơn giản chưa gọi dịch vụ phụ thuộc. Nếu endpoint có gọi HTTP client hoặc JDBC, hãy kiểm tra instrumentation của thư viện tương ứng và cấu hình context propagation.

## Xác minh từng tín hiệu

### Traces

Đây là tín hiệu dễ kiểm chứng nhất cho request đầu tiên. Tạo một request HTTP, tìm `ResourceSpans` trong log Collector, xác nhận Resource, tên span, trace ID và span ID. Nếu ứng dụng có thao tác con, kiểm tra quan hệ cha-con và việc truyền context.

### Metrics

Pipeline metrics ở Collector không đồng nghĩa ứng dụng đã phát metric. Cần có metric reader/exporter trong SDK hoặc metric instrumentation từ agent/bridge tương ứng. Tạo một thao tác làm metric tăng, sau đó tìm `ResourceMetrics` và tên metric trong debug output. Kiểm tra kiểu instrument, giá trị và attributes; đặc biệt tránh nhãn có ID người dùng hoặc mã đơn hàng làm cardinality tăng không kiểm soát.

### Logs

Pipeline logs cũng cần nguồn log được cấu hình. Ứng dụng Java thường dùng SLF4J với Logback hoặc Log4j; việc xuất log qua OTel phụ thuộc bridge, appender, agent hoặc Logs API được chọn. Khi đã cấu hình, tìm `ResourceLogs`, body, severity và các trường trace context nếu có. Không giả định log ứng dụng tự động được xuất chỉ vì Collector có pipeline logs.

## Đối chiếu kết quả đầu cuối

Một checklist ngắn giúp xác định dữ liệu đã tới đúng điểm nhận:

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Collector có khởi động và mở receiver đúng protocol/cổng? | Có log khởi động thành công và không có lỗi bind cổng. |
| Request có đi qua thành phần được instrument? | Có response từ ứng dụng và thao tác dự kiến đã chạy. |
| Debug exporter có in telemetry mới sau request? | Có `ResourceSpans`, `ResourceMetrics` hoặc `ResourceLogs` tương ứng. |
| Resource nhận diện đúng dịch vụ? | `service.name` và các thuộc tính đã cấu hình có giá trị mong đợi. |
| Span có thể nhận diện? | Có tên thao tác, Trace ID, Span ID và loại span phù hợp. |
| Dữ liệu có được xuất một lần? | Không có hai pipeline cùng gửi một bản ghi giống nhau ngoài dự kiến. |

Nếu chỉ cần kiểm tra traces ở bước đầu, hãy hoàn tất đường traces trước. Sau khi đã xác minh được một span tại receiver, mở rộng lần lượt sang metrics và logs để mỗi tín hiệu có thể được chẩn đoán riêng khi phát sinh lỗi.

## Chẩn đoán khi Collector không hiển thị telemetry

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Collector chạy nhưng không có output mới | Chưa có thao tác tạo span, agent chưa được nạp hoặc SDK chưa có provider hoạt động. | Xác nhận `-javaagent` thực sự có trong lệnh JVM; kiểm tra SDK/provider và tạo một thao tác được instrument. |
| Ứng dụng báo connection refused | Collector chưa chạy, sai hostname/cổng hoặc cổng chưa publish. | Kiểm tra log Collector, port mapping và địa chỉ nhìn từ network của ứng dụng. |
| Lỗi protocol hoặc HTTP status không phù hợp | Dùng nhầm OTLP/gRPC và OTLP/HTTP. | Ghép đúng protocol với receiver và endpoint. |
| Collector nhận traces nhưng không thấy metrics/logs | Ứng dụng chưa cấu hình reader/exporter hoặc log bridge tương ứng. | Kiểm tra từng pipeline SDK và nguồn tạo tín hiệu. |
| Output xuất hiện trễ | Batch processor hoặc batch span processor đang gom dữ liệu. | Chờ batch flush; trong test, đóng SDK hoặc flush trước khi kết thúc. |
| Span có tên dịch vụ mặc định | Resource chưa được cấu hình đúng hoặc cấu hình không được áp dụng. | Kiểm tra `OTEL_SERVICE_NAME`, resource attributes và thứ tự khởi tạo SDK. |
| Có span trùng | Agent và SDK/starter cùng instrument một thao tác hoặc có nhiều đường xuất. | Chọn cơ chế sở hữu SDK và loại bỏ instrumentation/exporter trùng. |

Khi cần khoanh vùng, kiểm tra theo thứ tự từ ứng dụng tới receiver: thao tác có tạo span không; exporter có đúng endpoint/protocol không; Collector có nhận request không; pipeline có gắn exporter debug không. Cách này giúp tránh thay đổi đồng thời nhiều lớp khiến nguyên nhân khó xác định.

## Phân biệt receiver, exporter và backend

Trong lần kiểm chứng đầu tiên, Collector đóng vai trò receiver OTLP và debug exporter đóng vai trò đầu ra quan sát. Receiver chỉ nhận telemetry; processor có thể biến đổi hoặc lọc dữ liệu; exporter gửi dữ liệu ra ngoài. Backend lưu trữ và truy vấn dữ liệu ở quy mô vận hành.

Việc thấy span trong debug exporter chứng minh ứng dụng đã gửi dữ liệu tới Collector và pipeline đã xử lý đến exporter debug. Nó chưa chứng minh backend production đã nhận, lưu trữ hoặc lập chỉ mục dữ liệu. Khi chuyển sang backend thật, cần kiểm tra thêm endpoint exporter, xác thực, TLS, retry, queue, giới hạn lưu trữ và khả năng truy vấn.

Debug exporter nên chỉ bật trong môi trường thử nghiệm. Output chi tiết có thể chứa URL, thuộc tính nghiệp vụ hoặc thông tin nhạy cảm. Không để cấu hình này ghi telemetry chi tiết trong production; thay bằng exporter phù hợp và áp dụng chính sách lọc dữ liệu trước khi xuất.

## Tiêu chí hoàn tất lần kiểm chứng đầu tiên

Có thể xem đường gửi traces đầu tiên đã hoạt động khi một request xác định được tạo qua ứng dụng, Collector nhận một batch trace mới, debug exporter hiển thị Resource đúng và span có tên cùng định danh hợp lệ. Nếu bài kiểm tra mở rộng sang metrics hoặc logs, mỗi tín hiệu cần có bằng chứng tương ứng trong output của Collector.

Sau khi xác minh, lưu lại cấu hình endpoint, protocol, Resource và thao tác kiểm thử trong quy trình triển khai của nhóm. Trước khi dùng trong môi trường chung, chuyển debug exporter sang backend phù hợp, cấu hình TLS/xác thực, sampling và lọc dữ liệu. Khi đã có bằng chứng dữ liệu đi tới receiver, nhóm có thể tiếp tục instrument các thao tác nghiệp vụ, kiểm tra propagation xuyên dịch vụ và thiết kế dashboard/cảnh báo trên telemetry đã thu thập.
