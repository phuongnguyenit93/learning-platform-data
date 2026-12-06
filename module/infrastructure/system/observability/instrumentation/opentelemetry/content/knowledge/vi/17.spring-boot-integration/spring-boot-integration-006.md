# Đo HTTP server và HTTP client trong ứng dụng

Một request `GET /orders/{orderId}` đi vào ứng dụng Spring Boot có thể gọi thêm inventory service, payment service và database. Để hiểu toàn bộ hành trình, cần đo cả hai phía của giao tiếp HTTP: server span mô tả request mà ứng dụng nhận, client span mô tả lời gọi mà ứng dụng gửi đi. HTTP metrics bổ sung số lượng request, thời lượng và số request đang hoạt động để theo dõi xu hướng ở quy mô lớn.

OpenTelemetry Java Agent có thể tự động instrument các framework server và thư viện HTTP client được hỗ trợ. Khi agent đã tạo server/client spans và metrics, mã ứng dụng chỉ cần bổ sung span nghiệp vụ ở những ranh giới mang ý nghĩa riêng. Nếu tự instrument lại đúng cùng một request hoặc lời gọi HTTP, trace có thể có span trùng và metrics bị đếm hai lần.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tích hợp HTTP giúp nối traces, metrics và logs có ngữ cảnh thống nhất xuyên dịch vụ Java/Spring Boot. Bài này tập trung vào cách đo server/client, semantic conventions, propagation, xử lý lỗi và kiểm chứng dữ liệu thực tế.

## 1. Hai phía của một giao tiếp HTTP

Một request giữa hai dịch vụ tạo ra hai góc nhìn:

- **Server span** ở dịch vụ nhận mô tả thời gian xử lý request đến, route được khớp, method và response status.
- **Client span** ở dịch vụ gọi mô tả lời gọi HTTP đi, đích đến, method, status và lỗi kết nối hoặc phản hồi.

Ví dụ checkout-api nhận request từ trình duyệt, sau đó gọi inventory-api:

```mermaid
sequenceDiagram
    participant U as Browser
    participant C as checkout-api
    participant I as inventory-api
    U->>C: GET /orders/123
    Note over C: SERVER span
    C->>I: GET /inventory/sku-9
    Note over C: CLIENT span
    Note over I: SERVER span
    I-->>C: 200 OK
    C-->>U: 200 OK
```

Trong trace, client span của checkout-api thường là con của server span đang xử lý request. Server span của inventory-api tiếp tục từ trace context được inject trong request. Trace ID được giữ xuyên suốt; mỗi span có span ID riêng.

## 2. Java Agent tự động đo HTTP server trong Spring Boot

Khi Java Agent được nạp bằng `-javaagent`, các instrumentation tương thích có thể tự tạo server span cho HTTP request. Với Spring Boot, đường instrument phụ thuộc stack đang dùng:

- Spring MVC thường chạy trên Servlet container như Tomcat hoặc Jetty; instrumentation Servlet và framework liên quan có thể tạo server span.
- Spring WebFlux có pipeline reactive; instrumentation WebFlux/Reactor Netty tương ứng có thể tạo server span và truyền context qua publisher.
- Các embedded server và phiên bản framework phải nằm trong danh sách tương thích của bản Java Agent đang triển khai.

Ví dụ khởi động ứng dụng:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

Controller có thể giữ nguyên code nghiệp vụ:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable String orderId) {
        return orderService.findOrder(orderId);
    }
}
```

Khi server instrumentation hoạt động, request vào controller sẽ có server span mà không cần tạo một server span thủ công trong controller. Hãy kiểm tra trace để xác nhận span được tạo đúng một lần và có `SpanKind.SERVER`.

## 3. Route template quan trọng hơn URL cụ thể

Server instrumentation nên ghi route template như `/orders/{orderId}` thay vì path thực tế `/orders/123`. Route template giúp nhóm request cùng endpoint và giữ cardinality thấp.

Các thuộc tính HTTP thường gặp:

| Attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| `http.request.method` | HTTP method | `GET`, `POST` |
| `http.route` | Route template đã được framework khớp | `/orders/{orderId}` |
| `http.response.status_code` | Mã trạng thái HTTP | `200`, `404`, `503` |
| `url.scheme` | Scheme của request | `http`, `https` |
| `server.address` | Địa chỉ server/peer theo ngữ cảnh | `inventory-api` |
| `server.port` | Port của server/peer | `8080` |
| `network.protocol.version` | Phiên bản giao thức mạng | `1.1`, `2` |
| `error.type` | Loại lỗi đã chuẩn hóa khi có lỗi | `TimeoutException` |

Không dùng URL đầy đủ hoặc path có ID động làm metric dimension hay span name. Những giá trị như `/orders/123`, `/orders/124` tạo ra nhiều chuỗi khác nhau dù cùng một endpoint. Với request không khớp route, instrumentation có thể không có `http.route`; không tự điền path thô vào thuộc tính này.

## 4. HTTP server metrics

HTTP semantic conventions định nghĩa metric để quan sát lưu lượng và thời lượng request. Các metric phổ biến gồm:

| Metric | Instrument/Unit thường dùng | Ý nghĩa |
|---|---|---|
| `http.server.request.duration` | Histogram, giây (`s`) | Phân bố thời lượng xử lý request ở server |
| `http.server.active_requests` | UpDownCounter, `{request}` | Số request đang được xử lý |
| `http.server.request.body.size` | Histogram, byte (`By`) | Kích thước request body nếu được hỗ trợ và thu thập |
| `http.server.response.body.size` | Histogram, byte (`By`) | Kích thước response body nếu được hỗ trợ và thu thập |

`http.server.request.duration` hữu ích cho latency percentiles và SLO. `http.server.active_requests` cho biết tải đồng thời. Body size có thể hữu ích khi điều tra payload lớn nhưng cần cân nhắc overhead và quyền riêng tư.

Các metric HTTP có thể được phát tự động bởi instrumentation. Tên và mức độ hỗ trợ cụ thể phụ thuộc phiên bản Java Agent, semantic conventions và cấu hình instrumentation. Trước khi tự tạo metric cùng tên, hãy kiểm tra dữ liệu đang xuất để tránh ghi trùng.

## 5. Đo HTTP client trong ứng dụng

Khi ứng dụng gọi một dịch vụ khác, client instrumentation có thể tạo span `SpanKind.CLIENT`, inject trace context và ghi HTTP client metrics. Java Agent hỗ trợ nhiều thư viện HTTP phổ biến, nhưng danh sách cụ thể thay đổi theo phiên bản agent và client library.

Các stack thường gặp trong Spring Boot:

- `RestTemplate` và `RestClient` trong Spring Framework.
- `WebClient` trong Spring WebFlux.
- Reactor Netty HTTP client.
- JDK `HttpClient`.
- Apache HttpClient hoặc các client library được agent hỗ trợ.

Hãy kiểm tra tài liệu tương thích của đúng bản Java Agent và phiên bản thư viện. Nếu client chưa được hỗ trợ hoặc instrumentation bị tắt, cần dùng integration phù hợp hoặc instrument thủ công tại ranh giới client.

Ví dụ dùng `RestTemplate`:

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Configuration
public class HttpClientConfiguration {
    @Bean
    RestTemplate restTemplate(RestTemplateBuilder builder) {
        return builder
                .setConnectTimeout(Duration.ofSeconds(2))
                .setReadTimeout(Duration.ofSeconds(5))
                .build();
    }
}

@Service
public class InventoryClient {
    private final RestTemplate restTemplate;

    public InventoryClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public InventoryItem findItem(String sku) {
        return restTemplate.getForObject(
                "http://inventory-api/items/{sku}",
                InventoryItem.class,
                sku);
    }
}
```

Nếu `RestTemplate` và phiên bản tương ứng được agent instrument, lời gọi trên sẽ có client span và propagation tự động. Không thêm interceptor tạo client span thứ hai trước khi xác minh agent đã tạo span hay chưa.

Với WebClient, cấu hình builder do Spring quản lý để các customizer/integration có cơ hội áp dụng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveHttpClientConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("http://inventory-api")
                .build();
    }
}
```

```java
public Mono<InventoryItem> findItem(String sku) {
    return inventoryWebClient.get()
            .uri("/items/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryItem.class);
}
```

Khi WebClient/Reactor Netty và phiên bản agent được hỗ trợ, client span và context propagation được tạo tự động qua pipeline reactive. Không tự giữ `Scope` quanh `Mono`; nếu cần span nghiệp vụ riêng, hãy gắn vòng đời span với subscription và terminal signal như phần bất đồng bộ đã trình bày.

## 6. HTTP client metrics

Các metric HTTP client giúp phân biệt độ trễ của dịch vụ gọi với độ trễ tổng thể của request:

| Metric | Instrument/Unit thường dùng | Ý nghĩa |
|---|---|---|
| `http.client.request.duration` | Histogram, giây (`s`) | Phân bố thời lượng lời gọi HTTP client |
| `http.client.request.body.size` | Histogram, byte (`By`) | Kích thước request body gửi đi nếu được hỗ trợ |
| `http.client.response.body.size` | Histogram, byte (`By`) | Kích thước response body nhận về nếu được hỗ trợ |
| `http.client.open_connections` | Instrument theo semantic convention của phiên bản | Số kết nối client đang mở nếu thư viện cung cấp |

Các metric body size và connection có thể không được phát bởi mọi client instrumentation. `http.client.request.duration` là metric quan trọng để theo dõi latency phụ thuộc. Khi request đầu cuối chậm, so sánh server duration với các client duration để xác định thời gian nằm ở ứng dụng hay ở downstream.

Không cộng client duration của nhiều dependency rồi coi đó luôn là thời gian request. Các lời gọi có thể chạy song song hoặc lồng nhau; tổng duration của các client span có thể lớn hơn thời gian thực tế của request.

## 7. Semantic conventions giúp các dịch vụ có cùng cách đo

Semantic conventions quy định tên span, metric, attributes và ý nghĩa của chúng. Khi các dịch vụ dùng cùng quy ước, dashboard có thể nhóm theo method, route, status và peer mà không cần biết từng nhóm phát triển đặt tên ra sao.

Một số nguyên tắc:

- Dùng `http.request.method` cho method.
- Dùng `http.route` cho route template phía server.
- Dùng `http.response.status_code` cho response status khi đã biết.
- Dùng `server.address` và `server.port` để mô tả peer phù hợp với ngữ cảnh.
- Dùng `error.type` có cardinality thấp để phân loại lỗi.
- Dùng unit giây cho duration và byte cho body size.
- Không tự đặt attribute trùng ý nghĩa với semantic convention đã có.

Tên metric và attribute có thể thay đổi giữa các phiên bản semantic conventions hoặc instrumentation. Khi nâng cấp Java Agent, hãy kiểm tra migration notes và dữ liệu thực tế trước khi sửa dashboard/alert.

## 8. W3C Trace Context nối server và client spans

Khi server nhận request có `traceparent`, server instrumentation extract remote context và tạo server span làm con của span ở upstream. Khi ứng dụng gọi downstream, client instrumentation inject context hiện tại vào HTTP headers.

Với W3C Trace Context, các header thường gặp là:

- `traceparent`: trace ID, parent span ID và trace flags.
- `tracestate`: trạng thái vendor tùy chọn.
- `baggage`: metadata bổ sung nếu được cấu hình.

Ví dụ cấu hình propagator:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Trong một trace xuyên ba dịch vụ:

```mermaid
flowchart TD
    A[API Gateway server span] --> B[orders-api server span]
    B --> C[orders-api client span]
    C --> D[inventory-api server span]
    D --> E[inventory-api client span]
    E --> F[warehouse-api server span]
```

Trace ID được giữ xuyên suốt, còn parent span ID thay đổi theo từng hop. Nếu một dịch vụ không extract hoặc inject context, trace sẽ bị tách thành nhiều phần. Nếu header bị proxy loại bỏ hoặc ghi đè, kiểm tra tại từng ranh giới HTTP.

Không tự truyền trace ID bằng header nghiệp vụ riêng khi W3C propagation đã được cấu hình. Cũng không dùng trace headers để xác thực hoặc phân quyền; client bên ngoài có thể tự gửi metadata này.

## 9. Tạo span nghiệp vụ bổ sung mà không trùng HTTP spans

HTTP server/client spans mô tả giao tiếp. Chúng không nhất thiết giải thích các bước nghiệp vụ bên trong. Có thể tạo span `INTERNAL` cho công việc như kiểm tra đơn hàng, tính giá hoặc áp dụng chính sách tồn kho.

Ví dụ với xử lý đồng bộ trong Spring MVC:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.orders", "1.0.0");
    private final InventoryClient inventoryClient;

    public OrderService(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public OrderView findOrder(String orderId) {
        Span span = tracer.spanBuilder("order.lookup")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Order order = loadOrder(orderId);
            InventoryItem item = inventoryClient.findItem(order.sku());
            return OrderView.from(order, item);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Trong ví dụ, server span do HTTP instrumentation tạo vẫn là parent của `order.lookup`. Lời gọi `RestTemplate` được agent instrument sẽ tạo client span bên trong span nghiệp vụ. Mỗi span có một trách nhiệm riêng: server span đo request, business span đo thao tác lookup, client span đo lời gọi inventory.

`GlobalOpenTelemetry` lấy API instance đã được agent khởi tạo. Nếu ứng dụng dùng Spring Boot OpenTelemetry starter/SDK autoconfiguration thay cho agent, có thể inject `OpenTelemetry` hoặc `Tracer` từ bean do integration đó cung cấp; không tự tạo SDK thứ hai chỉ để lấy tracer.

Không tạo thêm span `SERVER` thủ công trong controller nếu server instrumentation đã hoạt động. Cũng không tạo client span thủ công quanh một thư viện đã được agent instrument, trừ khi đã tắt instrumentation tự động có chủ đích.

## 10. Khi nào cần instrument HTTP thủ công?

Chỉ cân nhắc instrumentation thủ công khi:

- HTTP server/client library không được agent hỗ trợ.
- Instrumentation tự động bị tắt theo chủ đích.
- Một wrapper nội bộ che khuất ranh giới HTTP khỏi agent.
- Cần bổ sung ngữ nghĩa mà instrumentation tự động không cung cấp, nhưng không cần tạo lại cùng span.

Nếu phải instrument thủ công, cần làm đúng cả span và propagation:

1. Server: extract context từ request headers trước khi tạo server span.
2. Client: tạo client span từ context hiện tại và inject context vào outbound headers.
3. Dùng `SpanKind.SERVER` hoặc `SpanKind.CLIENT` tương ứng.
4. Ghi method, route/peer, status và error attributes theo semantic conventions.
5. Kết thúc span ở mọi đường complete/error/cancel.
6. Bảo đảm context được kích hoạt trong phạm vi xử lý và khôi phục sau đó.

Không chỉ tạo span rồi bỏ qua inject/extract. Khi đó trace có thể có span nhưng không nối được qua ranh giới tiến trình. Với WebFlux, cần chú ý context propagation qua Reactor và scheduler; không giữ `Scope` qua toàn bộ publisher bất đồng bộ.

## 11. HTTP status và exception

Không phải mọi response không phải 2xx đều là lỗi hệ thống. Ví dụ `404` có thể là kết quả hợp lệ của truy vấn một tài nguyên không tồn tại; `400` có thể là validation rejection theo hợp đồng API. Việc đặt span status cần tuân theo HTTP semantic conventions và ngữ nghĩa thực tế của thao tác.

Quy tắc thực hành:

- Server span thường được đánh dấu `ERROR` với response 5xx.
- Client span thường được đánh dấu `ERROR` khi nhận response 4xx hoặc 5xx theo semantic conventions.
- Exception không được xử lý khiến thao tác thất bại cần được ghi nhận bằng exception event và status `ERROR`.
- Redirect hoặc response nghiệp vụ dự kiến không tự động là lỗi.
- Nếu fallback phục hồi thành công, span attempt có thể lỗi nhưng span nghiệp vụ tổng thể vẫn có thể thành công.

Khi agent đã tự ghi status và exception theo quy ước, không cần lặp lại cùng dữ liệu bằng custom code. Nếu ứng dụng bắt exception rồi trả response có kiểm soát, hãy kiểm tra server span có phản ánh response cuối cùng đúng không.

## 12. Timeout, retry và cancellation ở HTTP client

HTTP client có thể thất bại do DNS, connection refused, TLS handshake, timeout, reset hoặc response lỗi. Các tình huống này nên được phân biệt qua span status, `error.type`, exception event và client metrics.

Timeout nên được cấu hình rõ ràng ở connect, response/read và tổng thời gian thao tác. Không để client chờ vô hạn. Với retry:

- Mỗi attempt HTTP có thể tạo một client span riêng nếu thư viện và instrumentation thể hiện từng lần gọi.
- Span nghiệp vụ bao quanh retry mô tả kết quả cuối cùng.
- Ghi số attempt bằng attribute có giới hạn hoặc event, không đưa ID động vào span name.
- Nếu retry cuối cùng thành công, không đánh dấu span nghiệp vụ `ERROR` chỉ vì attempt trước thất bại.

Với WebClient/WebFlux, cancellation có thể xảy ra khi client ngắt kết nối hoặc publisher bị hủy. Không mặc định coi mọi cancellation là lỗi HTTP; kiểm tra terminal signal và ngữ nghĩa request.

## 13. Bảo vệ dữ liệu trong HTTP telemetry

HTTP instrumentation có thể ghi method, route, status, peer và một số thuộc tính URL. Cần kiểm soát việc capture headers và body:

- Không capture `Authorization`, `Cookie`, `Set-Cookie`, API key hoặc session token.
- Không đưa query parameter nhạy cảm vào URL attributes.
- Không dùng raw path chứa user ID/order ID làm metric dimension.
- Chỉ capture header nằm trong allowlist và đã được phân loại dữ liệu.
- Không ghi toàn bộ request/response body chỉ để debug nếu chưa có redaction.
- Không đưa baggage từ client không tin cậy vào log hoặc metric mà không kiểm tra.

Nếu cần correlation theo request ID, dùng một attribute được phê duyệt và cân nhắc cardinality; không thay trace ID bằng request ID.

## 14. Kiểm tra server và client instrumentation

Sau khi bật agent, gửi một request qua ứng dụng và kiểm tra trace trong backend:

1. Có đúng một server span cho request đến không?
2. Server span có `SpanKind.SERVER`, method, route template và status phù hợp không?
3. Mỗi lời gọi HTTP downstream có client span tương ứng không?
4. Client span có `SpanKind.CLIENT`, peer address/port và response status không?
5. Trace ID có giữ nguyên qua request outbound và server span downstream không?
6. Parent span ID có phản ánh đúng quan hệ giữa server, business và client spans không?
7. Có metric `http.server.request.duration` và `http.client.request.duration` không?
8. Metric có unit giây và attributes có cardinality hợp lý không?
9. Request lỗi, timeout và retry có được thể hiện đúng ở attempt và thao tác đầu cuối không?
10. Có span hoặc metric nào bị nhân đôi do instrumentation thủ công không?

Đối với Spring MVC, thử request đồng bộ và một response lỗi. Đối với WebFlux, thử request có `publishOn`/`subscribeOn`, cancellation và downstream WebClient call. Với client library, thử cả success, timeout và HTTP error response.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có server span | Agent chưa nạp hoặc server/framework không được hỗ trợ | Kiểm tra agent startup, version và instrumentation compatibility |
| Có server span nhưng thiếu client span | HTTP client library không được instrument hoặc bị disable | Kiểm tra client type, dependency và agent configuration |
| Hai server spans cho một request | Agent và filter thủ công cùng tạo span | Chọn một cơ chế sở hữu server span |
| Hai client spans cho một lời gọi | Agent và interceptor thủ công cùng instrument | Loại phần instrumentation trùng |
| Trace bị tách ở downstream | `traceparent` không được inject/extract hoặc proxy xóa header | Kiểm tra propagator và headers tại từng hop |
| Route cardinality tăng cao | Ghi raw path thay vì route template | Dùng `http.route` đã chuẩn hóa |
| Latency metric tăng gấp đôi | Nhiều instrumentation hoặc export path cùng ghi | So sánh Resource, scope, metric stream và pipeline |
| Server 4xx bị báo lỗi nội bộ | Đánh đồng validation rejection với server failure | Kiểm tra HTTP semantic conventions và response semantics |
| WebFlux mất context sau scheduler switch | Reactor/OTel context bridge chưa hoạt động | Kiểm tra agent integration và context propagation |
| Log không liên kết được với HTTP span | Context chưa được kích hoạt ở callback hoặc async task | Kiểm tra propagation và logging integration |

## 16. Quy trình triển khai cho Spring Boot

1. Xác định stack server: Spring MVC/Servlet hay Spring WebFlux/Reactor Netty.
2. Liệt kê HTTP client thực tế: RestTemplate, RestClient, WebClient, JDK hoặc client bên thứ ba.
3. Kiểm tra đúng phiên bản Java Agent có instrumentation tương thích.
4. Bật agent và cấu hình `service.name`, OTLP endpoint, protocol và propagator.
5. Gửi request thử và xác nhận server span xuất hiện một lần.
6. Gọi downstream và xác nhận client span cùng trace context được truyền.
7. Kiểm tra HTTP server/client metrics theo semantic conventions.
8. Chỉ thêm custom business spans ở các bước nghiệp vụ chưa được thể hiện.
9. Xử lý status, exception, timeout, retry và cancellation theo kết quả thực tế.
10. Kiểm tra route cardinality, headers nhạy cảm và duplicate instrumentation.
11. Kiểm tra dữ liệu tại Collector và backend trước khi triển khai rộng.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, HTTP server spans cho biết request đi vào ứng dụng ra sao; HTTP client spans cho biết ứng dụng phụ thuộc dịch vụ nào và chờ bao lâu; HTTP metrics cho thấy lưu lượng và phân bố latency theo thời gian. Khi Java Agent instrument đúng stack Spring Boot, semantic conventions được áp dụng nhất quán và propagation giữ trace context qua mỗi hop, nhóm vận hành có thể lần theo request xuyên dịch vụ mà không phải tạo lại những span đã có.
