# Di chuyển instrumentation và tránh chạy chồng các SDK

Di chuyển instrumentation là thay cách ứng dụng tạo telemetry mà vẫn giữ được khả năng quan sát hành vi cần thiết. Công việc này liên quan đến mã tạo span, thư viện tự động instrument, SDK quản lý context, đường export và các truy vấn đang sử dụng dữ liệu.

Trong module Datadog, mục tiêu của một lần chuyển đổi là tiếp tục điều tra được lỗi và độ trễ bằng metrics, logs, traces; đồng thời tránh ghi trùng dữ liệu, làm đứt context hoặc tăng chi phí thu thập ngoài dự kiến.

## 1. Phân biệt các thành phần trước khi thay đổi

OpenTelemetry API, SDK và instrumentation có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| API | Giao diện để mã ứng dụng ghi telemetry | Lấy tracer, tạo span, đặt attribute |
| Instrumentation | Quan sát một thao tác và gọi API hoặc cơ chế tương ứng | Instrument HTTP server, JDBC, Kafka |
| SDK | Triển khai việc ghi nhận, xử lý và quản lý telemetry | TracerProvider, sampler, processor |
| Exporter | Chuyển telemetry đến đích | OTLP exporter |
| Collector hoặc Agent | Nhận và xử lý dữ liệu ngoài tiến trình ứng dụng | Bổ sung metadata, định tuyến |
| Cơ chế cài hoặc inject | Đưa thư viện vào workload | Java agent, operator, startup wrapper |

Một ứng dụng có dependency `opentelemetry-api` chưa có nghĩa nó đang chạy thêm một SDK. Ngược lại, ứng dụng có thể không khai báo agent trong Dockerfile nhưng vẫn được nền tảng inject khi triển khai.

Datadog khuyến nghị chạy một SDK trong mỗi tiến trình ứng dụng để tránh instrumentation trùng. DDOT SDK và upstream OpenTelemetry SDK đều có thể sử dụng instrumentation viết bằng OpenTelemetry API. [Instrument your applications](https://docs.datadoghq.com/opentelemetry/instrument/).

“Một SDK” không có nghĩa chỉ được có một đối tượng provider cho mọi tín hiệu. Traces, metrics và logs có các provider riêng. Điều quan trọng là biết thành phần nào sở hữu việc khởi tạo và xuất từng tín hiệu, tránh hai hệ thống độc lập cùng nhận trách nhiệm cho cùng dữ liệu.

### Những tình huống khác nhau cần phân biệt

| Tình huống | Ý nghĩa |
|---|---|
| OpenTelemetry API trong mã, một SDK được agent cung cấp | Một cách triển khai hợp lệ khi được hỗ trợ |
| Hai SDK tracing độc lập trong cùng tiến trình | Có nguy cơ context và instrumentation cạnh tranh |
| SDK cũ ở instance A, SDK mới ở instance B | Có thể dùng cho canary hoặc rollout |
| Một SDK xuất đến Collector, Collector phân phối đến hai backend | Thay đổi định tuyến, không tự tạo thêm SDK trong ứng dụng |
| Datadog Agent chạy ngoài tiến trình cùng OpenTelemetry SDK | Cần kiểm tra vai trò nhận dữ liệu, không mặc định là hai SDK |
| Span nghiệp vụ thủ công nằm trong span HTTP tự động | Có thể có chủ đích, cần kiểm tra ý nghĩa từng span |

Không quyết định gỡ thư viện chỉ dựa vào tên có chữ “OpenTelemetry”. Hãy xác định nó là API, SDK, instrumentation, bridge hay exporter, và nó có thực sự được kích hoạt không.

## 2. Tách ba mục tiêu chuyển đổi

Có ba thay đổi thường bị gộp vào cùng một công việc:

1. Thay backend hoặc đường gửi dữ liệu.
2. Thay SDK thực thi.
3. Thay instrumentation và quy ước dữ liệu.

Ví dụ, ứng dụng đã dùng upstream OpenTelemetry SDK có thể gửi dữ liệu đến Datadog mà không thay SDK. Cài SDK và định tuyến telemetry là hai lựa chọn riêng. [Using upstream OpenTelemetry SDKs](https://docs.datadoghq.com/opentelemetry/instrument/upstream_otel_sdks/).

Nếu mục tiêu chỉ là đổi đích nhận OTLP, trước hết xem có thể giữ nguyên instrumentation và SDK, rồi đổi pipeline xuất hay không. Thay thêm SDK trong cùng đợt sẽ tạo nhiều nguyên nhân có thể giải thích một thay đổi trên biểu đồ.

Nếu mục tiêu là dùng một tính năng cần DDOT SDK, hãy lập kế hoạch thay SDK và xác nhận tính năng đó theo ngôn ngữ, phiên bản cùng các thành phần phụ thuộc. Không suy rằng gửi được OTLP đồng nghĩa mọi tính năng Datadog đều có sẵn. [Feature compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

### Một bản mô tả mục tiêu đủ rõ

```text
Dịch vụ: checkout-api
Hiện trạng: upstream OpenTelemetry Java agent
Mục tiêu: đổi SDK, giữ custom spans dùng OpenTelemetry API
Giữ ổn định: service, environment, routes cần quan sát
Đích telemetry: Collector hiện tại đã được xác nhận tương thích
Phạm vi đợt đầu: một nhóm instance canary
Thành công: không trùng spans, trace liên dịch vụ đúng, logs liên kết được
Rollback: artifact và cấu hình khởi động trước chuyển đổi
```

Đây là mẫu ghi quyết định, không phải chỉ dẫn rằng mọi hệ thống cần đổi sang cùng một SDK.

## 3. Kiểm kê trạng thái thực tế

Trước khi chỉnh sửa, lập sơ đồ đường đi cho từng tín hiệu:

```mermaid
flowchart LR
    I[Instrumentation tự động và thủ công] --> S[SDK đang sở hữu tín hiệu]
    S --> P[Processor và exporter]
    P --> R[Agent hoặc Collector]
    R --> D[Datadog]
    C[Build và cơ chế inject] --> S
    E[Cấu hình hiệu lực] --> S
```

Cấu hình hiệu lực là cấu hình tiến trình nhận được sau khi kết hợp mã nguồn, biến môi trường, tham số khởi động, image nền, framework và cơ chế inject.

Hướng dẫn chuyển cấu hình của Datadog yêu cầu kiểm kê nơi đăng ký TracerProvider, MeterProvider, LoggerProvider, exporters và các tính năng chủ đích trước khi thay đổi. [Adapt an existing setup to DDOT](https://github.com/DataDog/opentelemetry-examples/blob/main/guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/ADAPT-EXISTING-CONFIG.md).

### Bảng kiểm kê tối thiểu

| Hạng mục | Thông tin cần ghi |
|---|---|
| Runtime | Ngôn ngữ, phiên bản, framework |
| SDK | Tên distribution, phiên bản, cách nạp |
| Tự động instrument | Thư viện hoặc integration đang bật |
| Mã thủ công | API, annotation, wrapper nghiệp vụ |
| Providers | Ai khởi tạo từng provider và thời điểm |
| Export | Protocol, endpoint, batch, retry |
| Context | Định dạng inject/extract và truyền bất đồng bộ |
| Nhận diện | Service, môi trường, phiên bản, resource attributes |
| Sampling | Quyết định ở SDK, Collector hay nơi khác |
| Logs | Appender/bridge, stdout, đường thu thập |
| Metrics | SDK, Micrometer, JMX, scrape hoặc DogStatsD |
| Tính năng bổ sung | Profiling, debugger, bảo mật, giám sát database |
| Cấu hình chủ đích | Integration đã tắt, redaction, filters |

Không lưu secret hoặc giá trị header xác thực vào bảng kiểm kê. Ghi tên secret và nơi cung cấp là đủ cho việc xác định quyền sở hữu.

### Các nguồn kích hoạt dễ bị bỏ sót

- Java: `-javaagent`, `JAVA_TOOL_OPTIONS`, cấu hình ứng dụng server, image nền và code khởi tạo SDK.
- Node.js: preload qua `NODE_OPTIONS`, bootstrap `dd-trace`, module khởi tạo OpenTelemetry và thứ tự import.
- Python: startup wrapper, auto-instrumentation, thư viện distro, site customization và khởi tạo SDK trong ứng dụng.
- .NET: profiler do cơ chế tự động instrument cài đặt và cấu hình OpenTelemetry trong host/DI.
- Go: SDK và wrappers được biên dịch vào binary, công cụ instrument tại build và cấu hình khởi tạo.
- Kubernetes: annotations, operator, admission webhook, init container, volume chứa thư viện và biến môi trường được chèn.

Không dùng checklist này như danh sách biến phải xóa hàng loạt. Mỗi mục chỉ là nơi cần tìm bằng chứng.

## 4. Xác định một chủ sở hữu cho mỗi thao tác được instrument

Một SDK duy nhất vẫn có thể ghi trùng nếu hai instrumentation cùng quan sát một thao tác. Ví dụ HTTP client đã được agent instrument nhưng mã còn bọc lời gọi bằng một integration khác mô tả cùng request.

Datadog nêu yêu cầu chỉ dùng một instrumentation cho mỗi integration khi kết hợp thư viện instrumentation OpenTelemetry với Datadog SDK. Mức tương thích còn tùy ngôn ngữ và thư viện. [Using upstream OpenTelemetry instrumentation libraries](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/instrumentation_libraries/).

Bảng quyết định có thể như sau:

| Thao tác | Chủ sở hữu dự kiến | Instrumentation bổ sung |
|---|---|---|
| Nhận HTTP request | Agent được chọn | Không thêm middleware tracing thứ hai cho cùng request |
| Gọi HTTP downstream | Integration của SDK được chọn | Không bọc lại bằng integration tương đương |
| Gọi JDBC | Instrumentation JDBC | Giữ span nghiệp vụ riêng nếu có ý nghĩa |
| Kiểm tra chính sách mua hàng | Mã thủ công dùng API | Giữ vì mô tả bước nghiệp vụ |
| Đọc message | Integration messaging được chọn | Xác nhận context và semantics của consumer |

Không đánh đồng mọi cặp span lồng nhau với bản ghi trùng. Một server span và một business span có thể mô tả hai phạm vi khác nhau. Một HTTP call thực sự có retry cũng có thể tạo nhiều lần gọi có ý nghĩa.

Trước khi tắt instrumentation, viết ra “span này đại diện cho thao tác nào” và “đã có span nào khác mô tả cùng thao tác đó chưa”.

## 5. Chọn một đường chuyển đổi cụ thể

### Giữ SDK hiện tại, đổi đường export

Áp dụng khi SDK và instrumentation hiện tại đã đáp ứng nhu cầu. Việc chính là kiểm tra receiver, protocol, metadata và đường export đến Datadog.

Trong trường hợp này, không thêm một SDK mới chỉ để có exporter thứ hai. Nếu cần so sánh hai backend, có thể thiết kế phân phối dữ liệu từ một nguồn đã chọn, có kiểm soát chi phí và bảo mật.

### Giữ OpenTelemetry API, thay implementation

Mã nghiệp vụ tiếp tục gọi API chuẩn; thay đổi tập trung vào bootstrap, package hoặc agent cung cấp SDK, cùng cấu hình đặc thù của implementation.

Với Java dùng Datadog trace provider qua OpenTelemetry API, tài liệu hướng dẫn chỉ phụ thuộc API, không khởi tạo thêm OpenTelemetry SDK, và bật hỗ trợ API bằng `DD_TRACE_OTEL_ENABLED=true`. [OpenTelemetry API support cho Java](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/api_support/).

Đây là API interoperability. Chỉ bật cờ này không đủ để kết luận traces đã đổi sang OTLP hoặc tất cả tín hiệu đã đổi đường gửi.

### Chuyển giữa upstream SDK và DDOT SDK

Tài liệu hiện hành mô tả DDOT SDK đang ở Preview. Đường chuyển đổi có thể thay package, image auto-instrumentation hoặc công cụ instrument tại build, đồng thời giữ instrumentation OpenTelemetry API. Cấu hình providers, processors và exporters đặc thù cần được xem lại. [Using DDOT SDKs](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/).

Bởi vậy, lập danh sách thứ được giữ và thứ được thay:

| Giữ khi tương thích | Xem lại hoặc thay |
|---|---|
| Custom span bằng API chuẩn | Đoạn tự đăng ký SDK/provider |
| Thuộc tính nghiệp vụ đã chuẩn hóa | SDK-specific span processor |
| Tên service và environment đã thống nhất | Exporter khởi tạo thủ công |
| Quyết định integration nào cần tắt | Agent hoặc auto-instrumentation image |
| Kịch bản kiểm chứng | Các tính năng chỉ implementation cũ cung cấp |

Khi chuyển ngược sang upstream SDK, mã phụ thuộc API riêng của Datadog cũng cần đánh giá. API chuẩn giúp giảm phạm vi sửa nhưng không bảo đảm mọi extension đều chuyển nguyên trạng.

## 6. Ví dụ Java: giữ custom span và bỏ bootstrap chồng

Giả sử `checkout-api` đang chạy agent do nền tảng inject. Một bản thay đổi lại thêm code tạo `SdkTracerProvider`, `OpenTelemetrySdk` và exporter vào ứng dụng để tạo custom spans.

Cấu trúc có vấn đề:

```text
Agent tự động instrument HTTP/JDBC và quản lý SDK
                     +
Ứng dụng tự tạo SDK/provider/exporter tracing khác
                     +
Instrumentation nghiệp vụ không rõ đang lấy provider nào
```

Để bổ sung span nghiệp vụ, có thể dùng API mà agent hỗ trợ thay vì khởi tạo SDK độc lập. OpenTelemetry Java agent cung cấp GlobalOpenTelemetry để mã API truy cập implementation đang hoạt động. [Extending instrumentations with the API](https://opentelemetry.io/docs/zero-code/java/agent/api/).

### Custom instrumentation chỉ dùng API

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutInstrumentation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("checkout.business");

    private CheckoutInstrumentation() {
    }

    public static void validateCart(Runnable validation) {
        Span span = TRACER.spanBuilder("checkout.validate_cart").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.validation.type", "policy");
            validation.run();
        } catch (RuntimeException error) {
            span.setStatus(StatusCode.ERROR, "validation_failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Ví dụ tạo một span cho bước kiểm tra nghiệp vụ, đưa nó thành context hiện hành trong phạm vi đồng bộ, rồi kết thúc span. Nó không tạo provider, không đăng ký global SDK và không cấu hình exporter.

Mô tả lỗi ở đây là giá trị hữu hạn, tránh tự ghi toàn bộ nội dung lỗi có thể chứa dữ liệu nhạy cảm. Nếu cần exception event, chỉ thêm sau khi xác định chính sách dữ liệu phù hợp.

Đây là ví dụ Java đồng bộ. Nếu `validation` chỉ khởi động công việc bất đồng bộ rồi trả về ngay, span trên sẽ kết thúc trước công việc thật. Khi đó phải instrument theo vòng đời bất đồng bộ và truyền context đúng.

### Các thay đổi ở bootstrap

Đối với mục tiêu “agent sở hữu tracing”, kiểm tra và loại bỏ phần khởi tạo tracing SDK độc lập không còn cần:

```text
Cần xem lại:
- Tạo SdkTracerProvider riêng trong application startup
- Đăng ký OpenTelemetrySdk global từ application
- Tạo BatchSpanProcessor và exporter tracing thứ hai
- Đăng ký instrumentation HTTP/JDBC lặp với agent

Tiếp tục giữ khi phù hợp:
- OpenTelemetry API dependency
- Custom span nghiệp vụ
- Attributes đã định nghĩa
- Một cơ chế nạp agent được chọn
```

Việc gỡ dependency SDK/exporter phải theo tín hiệu và dependency graph. Nếu một thư viện còn dùng package đó cho logs hoặc metrics được hỗ trợ theo kiến trúc hiện tại, cần giải quyết đường phụ thuộc trước khi xóa.

Không thay `buildAndRegisterGlobal()` bằng một kiểu đăng ký global khác chỉ để bỏ thông báo lỗi “already registered”. Cần sửa quyền sở hữu bootstrap thực sự.

## 7. Tránh nạp hai Java tracing agent

Một cấu hình minh họa cần tránh:

```text
-javaagent:/opt/telemetry/dd-java-agent.jar
-javaagent:/opt/telemetry/opentelemetry-javaagent.jar
```

Hai tracing agent này có thể cùng instrument các thư viện phổ biến. Chuyển vị trí hai cờ không phải phương pháp kiểm soát trùng dữ liệu.

Chọn một trong hai cấu hình mục tiêu, sau khi xác định compatibility:

```text
Mục tiêu dùng Datadog Java agent:
java -javaagent:/opt/telemetry/dd-java-agent.jar -jar checkout-api.jar

Mục tiêu dùng upstream OpenTelemetry Java agent:
java -javaagent:/opt/telemetry/opentelemetry-javaagent.jar -jar checkout-api.jar
```

Đường dẫn là ví dụ; đây chưa phải cấu hình export hoàn chỉnh. Chọn phiên bản được tổ chức phê duyệt, endpoint, credentials và signal settings theo implementation.

Kiểm tra cả cờ trong lệnh và cờ được môi trường chèn vào. Xóa một dòng trong entrypoint chưa đủ nếu `JAVA_TOOL_OPTIONS` hoặc operator tiếp tục nạp agent còn lại.

Một agent dùng cho mục đích khác, như công cụ chẩn đoán riêng, không tự động là SDK tracing thứ hai. Đánh giá tương thích theo chức năng thực tế thay vì cấm mọi tiến trình có hơn một Java agent.

### Tắt instrumentation có chọn lọc

Upstream OpenTelemetry Java agent hỗ trợ cấu hình `otel.instrumentation.[name].enabled=false` để tắt integration cụ thể. Tên integration phải đối chiếu danh sách của phiên bản đang dùng. [Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/).

Ví dụ property dạng minh họa:

```text
-Dotel.instrumentation.jdbc.enabled=false
```

Chỉ áp dụng khi JDBC instrumentation có chủ sở hữu khác và đã kiểm chứng không tạo khoảng trống. Không sao chép property này sang Datadog SDK rồi giả định nó có cùng hiệu lực.

Tắt toàn bộ instrumentation của một agent cũng chưa giải quyết đầy đủ package, provider, exporter và context độc lập. Kiến trúc mục tiêu nên thể hiện rõ cơ chế nào còn tồn tại sau chuyển đổi.

## 8. Các runtime khác cũng cần một nơi bootstrap rõ ràng

### Node.js

Tránh để preload của nền tảng khởi tạo tracing rồi ứng dụng lại tạo `NodeSDK` độc lập cho cùng đường tracing. Đồng thời kiểm tra instrumentation có được nạp trước thư viện cần instrument không.

Một lỗi chuyển đổi có thể xuất hiện theo hai hướng:

- Giữ cả bootstrap cũ và mới: hai hệ thống cùng patch hoặc tạo spans.
- Gỡ bootstrap cũ nhưng đưa bootstrap mới sau khi framework đã import: có thể thiếu instrumentation.

Thứ tự khởi tạo và API hỗ trợ phụ thuộc phiên bản. Chọn hướng dẫn đúng distribution, không ghép đoạn khởi tạo của hai hướng dẫn riêng vào một file.

### Python

Kiểm tra ứng dụng được chạy qua wrapper nào và liệu mã startup còn gọi cấu hình SDK riêng hay không. Worker của task queue, web server và process fork có thể có vòng đời khởi tạo khác nhau.

Cần ghi nhận provider được tạo trước hay sau khi process worker được hình thành và ai quản lý shutdown. Không dùng một lần chạy web request để kết luận mọi background worker đã chuyển đúng.

### .NET

Phân biệt auto-instrumentation bằng profiler với OpenTelemetry registration trong ứng dụng. Ghi rõ instrumentation, Activity sources, meter và exporters nào được cấu hình tại host.

Nếu thay implementation, kiểm tra registration cũ còn hoạt động không. Không gỡ mọi package OpenTelemetry chỉ vì profiler mới đã xuất hiện; xác định chức năng của từng package.

### Go

Kiểm tra wrappers, middleware, global provider và công cụ instrument tại build. Một binary mới có thể vẫn chứa instrumentation cũ dù manifest chỉ thay biến môi trường.

Với runtime biên dịch, rollback cần artifact phù hợp. Chỉ đổi biến môi trường chưa chắc đảo ngược instrumentation đã được đưa vào binary.

## 9. Kiểm soát injection trên Kubernetes

OpenTelemetry Operator có thể inject và cấu hình thư viện auto-instrumentation cho workload thông qua tài nguyên `Instrumentation` và annotations. Vì vậy cần kiểm tra Pod thực tế sau mutation, cùng cấu hình nguồn. [Injecting auto-instrumentation](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/).

Một tình huống minh họa:

```text
Image nền đã có tracing bootstrap A
          +
Workload annotation yêu cầu operator inject B
          +
Admission policy khác vẫn chèn thư viện A
```

Để chuyển có kiểm soát:

1. Xác định controller hoặc nhóm sở hữu từng cơ chế inject.
2. Chọn đúng một cơ chế cho workload canary.
3. Kiểm tra init containers, volumes, command, args và environment sau mutation.
4. Đối chiếu startup log và SDK version thực tế.
5. Tạo workload mới theo cơ chế rollout; không giả định Pod cũ tự đổi SDK.

Không thay một annotation rồi kết luận thư viện trong tiến trình đã đổi. Cần xác nhận image hoặc thư viện được nạp thật.

Cũng không tắt cơ chế inject trên toàn cluster để sửa một dịch vụ. Giới hạn phạm vi workload và dùng cấu hình của nền tảng đã được xác định.

## 10. Giữ trace context xuyên qua giai đoạn chuyển đổi

Trong rolling deployment, các instance có thể chạy SDK khác nhau. Chúng cần trao đổi context theo định dạng tương thích.

Datadog hỗ trợ nhiều định dạng propagation, gồm Datadog và W3C Trace Context; cấu hình inject và extract có thể khác nhau. Các biến Datadog chuyên biệt có precedence so với `OTEL_PROPAGATORS`, nên phải kiểm tra cấu hình hiệu lực. [Trace context propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/).

Ví dụ dịch vụ:

```mermaid
flowchart LR
    G[Gateway] --> A[Checkout instance cũ]
    G --> B[Checkout instance mới]
    A --> P[Payment]
    B --> P
    B --> Q[Hàng đợi]
    Q --> W[Worker]
```

Tập thử phải bao gồm:

| Đường đi | Điều cần xác nhận |
|---|---|
| Gateway → instance cũ | Mốc hành vi trước chuyển đổi |
| Gateway → instance mới | Trace tiếp tục đúng |
| Instance mới → payment cũ | Context hai chiều tương thích |
| Instance cũ → dependency mới | Không mất parent khi downstream đổi |
| Producer → queue → consumer | Context nằm trong message đúng cách |
| Tác vụ bất đồng bộ nội bộ | Context không mất khi chuyển luồng |

Với mỗi request, so trace ID, parent span ID và cấu trúc quan hệ theo semantics mong đợi. Không chỉ so chuỗi ID hiển thị ở hai log vì định dạng hiển thị có thể khác.

Không tự chuyển sampling bằng cách sửa cờ trong header mà không hiểu SDK. Context propagation và quyết định sampling liên quan nhau nhưng vẫn là hai phần cần kiểm chứng riêng.

Đừng đặt thông tin định danh khách hàng hoặc secret vào baggage để thuận tiện cho migration. Baggage có thể đi qua nhiều lời gọi và vượt ranh giới dịch vụ.

## 11. Bảo toàn hợp đồng dữ liệu đang được sử dụng

Hợp đồng telemetry là tập ý nghĩa mà dashboards, monitors, truy vấn điều tra và người vận hành đang dựa vào.

Một lần chuyển SDK có thể thay tên thao tác, tên attribute, span kind, resource, đơn vị hoặc cách tổng hợp. Hãy tách thay đổi hợp lệ do semantics mới khỏi lỗi thu thập.

| Thành phần hợp đồng | Câu hỏi cần đối chiếu |
|---|---|
| Service | Có bị đổi thành unknown hoặc tên khác không? |
| Environment | Canary có rơi vào production query ngoài ý muốn không? |
| Version | Có phân biệt được rollout cũ và mới không? |
| HTTP route | Có còn route chuẩn hóa hay trở thành URL chứa ID? |
| Lỗi | Lỗi thử có được ghi nhận theo kỳ vọng không? |
| Duration | Đơn vị và phạm vi đo có còn tương đương không? |
| Database | Còn nhìn được lời gọi cần thiết, có tránh dữ liệu nhạy cảm không? |
| Metrics | Tên, loại, dimensions và temporality thế nào? |
| Logs | Trace context có vào record và được đọc đúng không? |

Datadog khuyến nghị không đặt đồng thời các biến `DD_*` và `OTEL_*` mô tả cùng một khái niệm theo cách tạo giá trị trùng. Chọn một quy ước và xác nhận mapping theo SDK. [OpenTelemetry environment variable interoperability](https://docs.datadoghq.com/opentelemetry/config/environment_variable_support/).

Ví dụ cấu hình cần làm rõ:

```text
DD_SERVICE=checkout
OTEL_SERVICE_NAME=checkout-api

DD_ENV=production
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=staging
```

Không đoán giá trị thắng theo thứ tự xuất hiện trong file. Hãy chuẩn hóa nguồn cấu hình và xem giá trị thực tế của tiến trình, rồi xác nhận dữ liệu sau ingestion.

Nếu semantics thay đổi buộc phải sửa monitor, chuẩn bị monitor mới theo dữ liệu đã quan sát. Không thay mọi query bằng phép đổi tên hàng loạt khi chưa xác định hai metric có cùng ý nghĩa.

## 12. Metrics và logs cần được chuyển riêng

Thay tracing SDK không chứng minh logs và metrics đã đi đúng đường. Một dịch vụ có thể có nhiều nguồn đo hợp lệ, nhưng mỗi nguồn cần chủ sở hữu và mục đích rõ.

### Tránh ghi trùng metrics

Ví dụ counter số checkout có thể tồn tại trong cả Micrometer và OpenTelemetry API. Nếu cả hai cùng ghi mỗi request rồi được đổi về cùng tên ở backend, tổng có thể tăng gấp đôi.

Bảng nguồn đo minh họa:

| Phép đo | Nguồn được chọn | Việc cần kiểm tra khi chuyển |
|---|---|---|
| Số checkout hoàn tất | Một instrument nghiệp vụ | Không tăng ở cả wrapper cũ và mới |
| Duration HTTP | Instrumentation được chọn | Đơn vị, dimensions và phạm vi đo |
| JVM memory | Nguồn runtime đã xác định | Không vô tình bật thêm đường tương đương |
| Số message xử lý | Consumer instrumentation hoặc metric nghiệp vụ đã chọn | Retry được tính theo ý nghĩa nào |

Một counter nghiệp vụ và APM request metric có thể cùng hữu ích vì trả lời những câu hỏi khác nhau. Vấn đề là không cộng chúng như cùng một nguồn rồi gọi đó là throughput.

### Tránh ghi trùng logs

Ví dụ Logback có appender cũ xuất OTLP, appender mới cũng xuất OTLP, trong khi stdout tiếp tục được nền tảng thu. Cần xác định dữ liệu nào thật sự trùng và đường nào cần giữ.

Khi thay provider hoặc appender:

- Kiểm tra logger bridge có đăng ký hai lần không.
- Xác nhận log trong active span có context mong đợi.
- Kiểm tra exception nhiều dòng hoặc JSON body sau pipeline.
- Thử log ngoài request để biết hành vi khi không có span.
- Kiểm tra flush ở shutdown và tác vụ ngắn.

Không loại một appender chỉ vì không thấy log liên kết trace. Lỗi có thể nằm ở context bị mất hoặc parsing mapping sau ingestion.

## 13. Nhận diện trùng dữ liệu bằng bằng chứng

Các biểu hiện cần điều tra:

| Biểu hiện | Giả thuyết | Bằng chứng bổ sung |
|---|---|---|
| Hai server span gần như cùng thời gian | Hai instrumentation nhận cùng request | Scope, SDK metadata, lệnh khởi động |
| Một thao tác xuất thành hai trace | Hai context/provider độc lập | Headers, trace IDs và bootstrap |
| Số span tăng mạnh sau rollout | Instrumentation chồng hoặc phạm vi quan sát rộng hơn | So các loại span trên cùng kịch bản |
| Metric gần gấp đôi | Hai nơi ghi hoặc hai đường export | Đối chiếu nguồn instrument và tải đã biết |
| Log giống nhau xuất hai lần | Appender hoặc collector path lặp | Timestamp, nội dung, nguồn và pipeline |
| Cảnh báo “provider already registered” | Nhiều nơi khởi tạo global | Stack/bootstrap và thứ tự startup |
| Thiếu spans sau khi gỡ SDK | Gỡ nhầm chủ sở hữu instrumentation | Kiểm tra integration được bật và lifecycle |

Scope và metadata là manh mối, không phải điều kiện luôn có hoặc luôn đủ để kết luận. Kết hợp quan sát runtime với dữ liệu.

### Một phép so sánh có kiểm soát

Giả sử kịch bản thử gửi 40 request, không retry, mỗi request:

- Một server span.
- Một span nghiệp vụ kiểm tra giỏ hàng.
- Một HTTP client span gọi payment.

Kỳ vọng minh họa là 120 spans thuộc ba vai trò đó nếu instrumentation, sampling và toàn bộ đường export giữ đủ dữ liệu. Sau chuyển đổi, nếu có 160 spans, tìm loại span tăng thêm. Nếu mỗi request có hai HTTP client spans cho cùng một lời gọi, đó là một hướng điều tra cụ thể.

Con số trên không áp dụng mặc định cho mọi ứng dụng. Framework có thể tạo thêm spans nội bộ hợp lệ. Trước tiên cần xác định tập span mong đợi cho kịch bản của mình.

Đừng chữa trùng spans bằng cách giảm sampling hoặc xóa ngẫu nhiên một nửa dữ liệu ở Collector. Cách đó có thể che biểu hiện và giữ nguyên overhead của hai instrumentation trong ứng dụng.

## 14. Canary theo nhóm instance, không cài hai SDK để so sánh

Một phương án chuyển đổi thực tế:

### Giai đoạn 1: ghi nhận mốc ban đầu

Dùng phiên bản hiện tại tạo tải thử gồm request thành công, lỗi, request chậm và xử lý bất đồng bộ. Ghi lại số liệu ứng dụng, cấu trúc trace, log correlation, CPU, bộ nhớ và độ trễ.

### Giai đoạn 2: chuẩn bị artifact mới

Thay đúng bootstrap hoặc image instrumentation đã chọn. Gỡ đăng ký provider/exporter chồng, giữ API instrumentation phù hợp và cấu hình chủ đích. Kiểm tra cấu hình sau inject.

### Giai đoạn 3: chuyển một nhóm nhỏ

Instance cũ chạy SDK cũ; canary chạy SDK mới. Dùng version hoặc metadata triển khai hữu hạn để phân biệt, đồng thời giữ service theo mô hình đã thống nhất.

Chạy cùng kịch bản và so sánh hành vi. Trong môi trường production, tải hai nhóm có thể khác nhau nên cần chuẩn hóa theo số request, loại request và cửa sổ thời gian.

### Giai đoạn 4: mở rộng theo bằng chứng

Chỉ mở rộng khi đã giải thích các chênh lệch quan trọng. Sau mỗi bước, xác nhận cả telemetry và sức khỏe ứng dụng.

### Giai đoạn 5: hoàn tất dọn cấu hình

Gỡ cấu hình cũ không còn sử dụng tại đúng nơi sở hữu: bootstrap, dependency, deployment và cơ chế inject. Cập nhật sơ đồ đường gửi, người phụ trách và artifact rollback.

Thử nghiệm so sánh trên các instance riêng giúp tránh việc hai SDK cùng thay đổi một tiến trình. Nếu cần hai backend nhận cùng nguồn, thiết kế đó ở lớp định tuyến với trách nhiệm rõ ràng.

## 15. Tiêu chí hoàn thành và rollback

Một checklist nghiệm thu nên có bằng chứng cụ thể:

| Nhóm kiểm tra | Điều kiện hoàn thành minh họa |
|---|---|
| Khởi tạo | Có một SDK được chọn, không còn bootstrap cạnh tranh |
| Integration | Mỗi thao tác quan trọng có instrumentation được xác định |
| Traces | Request thử có cấu trúc và quan hệ parent mong đợi |
| Propagation | Luồng qua dịch vụ cũ/mới và queue hoạt động |
| Metrics | Tổng thử, đơn vị và dimensions đúng |
| Logs | Log lỗi tìm được và liên kết phù hợp |
| Metadata | Service, môi trường, version nhất quán |
| Tính năng | Những tính năng cần giữ đã được xác minh riêng |
| Tài nguyên | Overhead nằm trong mức nhóm đã đặt |
| Chi phí | Lưu lượng thu thập thay đổi có giải thích |
| Rollback | Có artifact, cấu hình và phạm vi áp dụng xác định |

Không đặt một ngưỡng overhead chung cho mọi hệ thống. Nhóm phải chọn ngưỡng dựa trên tài nguyên, SLO và tải thực tế.

### Dấu hiệu cần dừng rollout

- Trace quan trọng bị tách hoặc mất quan hệ qua dịch vụ.
- Số bản ghi tăng ngoài dự kiến chưa giải thích được.
- Thiếu tín hiệu dùng cho cảnh báo đang vận hành.
- Lỗi startup hoặc provider registration lặp lại.
- Ứng dụng tăng lỗi, tăng độ trễ hoặc dùng tài nguyên vượt mức.
- Tính năng bắt buộc không hoạt động với tổ hợp mới.

Rollback là triển khai lại artifact và cấu hình đã xác định trước. Cần khôi phục cả cơ chế inject liên quan; không chỉ đổi một biến trong container rồi giả định binary hoặc agent đã trở về phiên bản cũ.

Không xóa dữ liệu lịch sử để làm dashboard trông liên tục. Ghi lại thời điểm đổi instrumentation và giải thích điểm chuyển trong phân tích.

## 16. Case study: trùng HTTP spans sau khi đổi nền tảng triển khai

Nhóm checkout chuyển sang cluster mới. Image ứng dụng chứa bootstrap OpenTelemetry. Cluster mới lại inject Datadog tracing vào cùng workload.

Sau triển khai, nhóm thấy:

- Một số request có hai server spans gần như trùng thời gian.
- Số HTTP client spans tăng dù số lời gọi payment ổn định.
- Log đôi khi liên kết tới trace khác với trace đang xem.
- CPU tăng cùng thời điểm rollout.

### Điều tra

Nhóm đối chiếu command và environment trong Pod thực tế, tìm thấy hai cơ chế nạp. Đồng thời xác nhận code còn đăng ký một exporter riêng.

Các quan sát này mạnh hơn giả thuyết “Datadog tự nhân đôi trace”, vì chúng chỉ ra nhiều chủ sở hữu ngay trong tiến trình.

### Phương án sửa

1. Chọn implementation mục tiêu theo yêu cầu tính năng.
2. Tắt cơ chế inject còn lại cho workload canary.
3. Giữ custom spans dùng API đã tương thích.
4. Loại bootstrap tracing SDK và exporter độc lập không còn cần.
5. Xác nhận metadata, propagation và integrations.
6. Chạy lại tải thử trước khi mở rộng.

### Đối chiếu

Nhóm không chỉ kiểm tra số span giảm. Họ xác nhận request vẫn có span nghiệp vụ, HTTP client call vẫn nối vào payment, log lỗi dùng đúng context và metric nghiệp vụ vẫn khớp tải thử.

Đó là khác biệt giữa “ít dữ liệu hơn” và “đã chuyển instrumentation đúng”.

## 17. Bài tập thiết kế một lần di chuyển

Một dịch vụ Spring Boot đang có:

- Agent tự động instrument HTTP và JDBC.
- Custom spans viết bằng OpenTelemetry API.
- Một starter tự cấu hình OpenTelemetry SDK.
- Micrometer gửi metric nghiệp vụ.
- Logback ghi stdout, đồng thời có OTLP appender.
- Kubernetes operator có khả năng inject instrumentation.

Nhóm muốn đổi SDK để đồng nhất với nền tảng mới.

Hãy tạo bảng phương án cho từng thành phần:

| Thành phần | Giữ, thay hoặc gỡ | Chủ sở hữu sau chuyển đổi | Bằng chứng cần có |
|---|---|---|---|
| Agent hiện tại | Tự quyết định theo mục tiêu | Nêu rõ | SDK thực tế được nạp |
| Starter SDK | Xem lại bootstrap | Nêu rõ | Provider không đăng ký chồng |
| Custom spans API | Đánh giá compatibility | Mã nghiệp vụ | Span còn trong trace |
| Micrometer | Giữ hoặc chuyển theo kế hoạch riêng | Nguồn metric đã chọn | Tổng và đơn vị đúng |
| Logback/appender | Xác định đường log | Đường export đã chọn | Không trùng, context đúng |
| Operator injection | Chọn phạm vi áp dụng | Nhóm nền tảng | Pod sau mutation đúng |

Sau đó thiết kế kịch bản có request thành công, request lỗi, dependency chậm, retry và tác vụ bất đồng bộ. Ghi rõ kỳ vọng trước khi chạy, cách nhận diện canary, ngưỡng dừng rollout và artifact rollback.

Một phương án đầy đủ phải trả lời được bốn câu: thành phần nào tạo dữ liệu, implementation nào xử lý nó, đường nào đưa nó đến Datadog và bằng chứng nào cho thấy mỗi thao tác được ghi đúng một lần theo ý nghĩa đã chọn.