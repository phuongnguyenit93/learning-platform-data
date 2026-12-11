# Giới hạn cardinality bằng URI template thay vì URL động

Khi một HTTP client gọi `GET /v1/customers/847231/orders/99211`, URL thực tế rất hữu ích cho định tuyến nhưng là **lựa chọn nguy hiểm cho metric label**. Nếu mỗi mã khách hàng, đơn hàng, phiên truy cập hoặc query string trở thành giá trị tag khác nhau, hệ thống giám sát phải lưu thêm hàng nghìn đến hàng triệu time series. Đây là hiện tượng **cardinality explosion**: ứng dụng, metrics backend và dashboard cùng chịu chi phí CPU, bộ nhớ, lưu trữ và truy vấn.

Giải pháp trung tâm là gắn metrics với **URI template ổn định**, ví dụ `/v1/customers/{customerId}/orders/{orderId}`, thay vì expanded URL. URL đầy đủ vẫn dùng để gửi request; không được mặc định biến nó thành nhãn đo đạc. Cách này giữ lại thông tin hữu ích: endpoint nào chậm, tỷ lệ lỗi theo operation, dependency nào timeout, trong khi không tạo series cho từng tài nguyên.

Bài thuộc chương **Quan sát lời gọi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy với JDK HttpClient, Spring RestClient/WebClient, phản hồi HTTP, timeout, retry, quản lý kết nối, TLS và quan sát mạng bất thường. Trọng tâm cụ thể là thiết kế tag `uri`, xây request để framework giữ template, xử lý các URL không có template và bảo vệ instrumentation khỏi tag biến thiên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cardinality và cách số time series tăng theo các tổ hợp label.
2. Phân biệt **URI template**, **expanded URI**, **URL đầy đủ** và **operation name**.
3. Xây URI bằng overload có template của Spring RestClient và WebClient.
4. Hiểu low-cardinality `uri` và high-cardinality `http.url` trong Micrometer Observation.
5. Tránh rò path ID, query value, tenant ID, trace ID và PII vào metric tags.
6. Biết trường hợp `uri(URI)` đã mở rộng có thể mất template và dùng fallback như `none`.
7. Thiết kế instrumentation thủ công cho JDK HttpClient với operation/route allowlist.
8. Dùng observation conventions, MeterFilter và giới hạn series đúng vai trò.
9. Kiểm thử nhiều ID khác nhau tạo ra một nhóm tag URI hữu hạn.
10. Lập dashboard và chính sách ứng phó khi cardinality tăng bất thường.

## 2. Cardinality nghĩa là gì?

Trong hệ thống metrics, mỗi tổ hợp label/tag khác nhau có thể tạo ra **một chuỗi thời gian riêng**. Xét metric HTTP client với các tag:

~~~text
http.client.requests
  method = GET
  uri = /v1/customers/{customerId}
  client.name = customer.partner.example
  status = 200
  outcome = SUCCESS
  error = none
~~~

Nếu có 5 method, 20 URI template, 6 nhóm trạng thái và 4 dependency, số tổ hợp lý thuyết là:

\[
5 \times 20 \times 6 \times 4 = 2\,400
\]

Không phải tất cả tổ hợp đều xuất hiện; đây chỉ là **ước lượng theo những chiều đang xét**, chưa tính các tags khác. Nếu thay 20 URI template bằng 100.000 URL thực với ID độc nhất, cùng công thức cho thấy tới **12 triệu** tổ hợp tiềm năng.

### Cardinality tăng gây hại ở đâu?

- **Ứng dụng:** nhiều meter/ID trong registry, tăng allocations, memory retention, GC và CPU.
- **Metrics backend:** tăng ingest, indexing, lưu trữ và chi phí truy vấn.
- **Dashboard:** nhiều series khiến biểu đồ chậm hoặc vượt query limits.
- **Alert:** grouping theo giá trị biến thiên tạo hàng nghìn nhóm hoặc che dấu tín hiệu.
- **Bảo mật:** user ID, email, token hoặc URL signed bị gửi tới hệ thống giám sát.

Một timer có thể xuất thành nhiều Prometheus series như `_count`, `_sum`, histogram buckets; số series thực phụ thuộc registry/backend, cấu hình histogram và tags. Vì thế 2.400 tổ hợp tag **không đồng nghĩa chỉ 2.400 time series**.

### Cardinality khác số lượng request

Một triệu request tới một route `/v1/items/{id}` vẫn có thể ghi vào một tập nhỏ series nếu các tag ổn định. Ngược lại, vài nghìn request có URL khác nhau và tag `uri` lưu nguyên URL có thể tạo vài nghìn series ngay. **Vấn đề là số giá trị label phân biệt, không chỉ traffic volume.**

## 3. URI template và expanded URL khác nhau

| Biểu diễn | Ví dụ | Phù hợp làm metric label? |
| --- | --- | --- |
| **URI template** | `/v1/customers/{customerId}/orders/{orderId}` | Có, nếu template hữu hạn |
| **Expanded path** | `/v1/customers/847231/orders/99211` | Không, có ID biến thiên |
| **URL đầy đủ** | `https://api.partner.example/v1/customers/847231?token=abc` | Không, có host/query/bí mật |
| **Query có giá trị** | `/v1/search?q=private-keyword&page=42` | Không, có query value tùy ý |
| **Operation name** | `partner.inventory.lookup` | Có, nếu được định nghĩa trước |
| **Đường dẫn nhóm** | `/v1/customers/{customerId}` | Có, nếu được chuẩn hóa |

Ví dụ request thực:

~~~http
GET /v1/products/ABC-104?region=ap-southeast-1 HTTP/1.1
Host: catalog.partner.example
~~~

Các phần cần phân biệt:

~~~text
Template:        /v1/products/{productId}
Expanded path:   /v1/products/ABC-104
Query string:    region=ap-southeast-1
Full URL:        https://catalog.partner.example/v1/products/ABC-104?region=ap-southeast-1
Operation name:  catalog.product.get
~~~

Trong metrics, `uri=/v1/products/{productId}` hoặc operation name hữu hạn là lựa chọn tốt. `region` **có thể** làm tag nếu là danh sách nhỏ được allowlist, nhưng không gắn mọi query param vì nhiều tham số là text tự do, session token hoặc dữ liệu cá nhân.

### Template là một contract vận hành

Một template tốt:

- Là chuỗi **cố định** trong code/config được review, không lấy nguyên văn từ user.
- Giữ cấu trúc route, thay phần định danh bằng placeholder.
- Không chứa ID, timestamp, UUID hoặc PII cụ thể.
- Không nhúng query value đã expand.
- Có ownership rõ khi API version hay endpoint đổi.

`/v1/products/{id}` và `/v1/products/{productId}` vẫn là **hai chuỗi label khác nhau**; chuẩn hóa cách đặt placeholder để không vô tình tách series.

## 4. Lỗi phổ biến: lấy URL thực làm tag

Giả sử có:

~~~text
GET /v1/orders/100001
GET /v1/orders/100002
GET /v1/orders/100003
...
GET /v1/orders/999999
~~~

Một custom timer sai:

~~~java
Timer.builder("integration.partner.latency")
        .tag("uri", requestUri.toString())  // Sai: full URL biến thiên
        .register(meterRegistry)
        .record(duration);
~~~

Nó có thể tạo meter mới cho từng URL. Nếu URL có `?access_token=...` hoặc `?email=...`, nó còn rò bí mật/PII vào metrics.

Đúng hơn:

~~~java
Timer.builder("integration.partner.latency")
        .tag("operation", "order.lookup")
        .tag("uri", "/v1/orders/{orderId}")
        .tag("dependency", "order-partner")
        .register(meterRegistry)
        .record(duration);
~~~

Nếu có nhiều operations, chọn operation/template từ **allowlist tĩnh**, không lấy request path thực hay input user làm label. Trong ứng dụng thật, ưu tiên Observation sẵn có thay vì tự tạo timer đo trùng một HTTP exchange.

**Phân biệt chính xác:** Spring Framework default observation convention dùng URI template cho low-cardinality `uri`, hoặc fallback `none` khi không có template. Do đó truyền expanded `java.net.URI` cho Spring client **không đồng nghĩa Spring sẽ tự gắn URL đầy đủ vào metric tag**. Rủi ro nổ cardinality rõ nhất khi:

- Nối sẵn ID thành **String** rồi truyền vào overload coi String như URI template.
- Custom timer lấy `request.getURI()`, `request.url()` hoặc `toString()` làm tag.
- Tự sửa ObservationConvention, biến `http.url`/raw path thành low-cardinality tag.
- Gắn query value, user ID, tenant hoặc hostname động vào các tag khác.

Mục tiêu là **đúng về ngữ nghĩa và an toàn với mọi instrumentation**, không dựa vào default của một Spring version.

## 5. Low và high cardinality trong Micrometer Observation

Micrometer Observation tách metadata thành:

- **Low-cardinality key-values:** tập giá trị nhỏ, hữu hạn; được dùng trong meter tags.
- **High-cardinality key-values:** chi tiết nhiều giá trị, không được đưa vào meters bởi handlers mặc định; có thể dùng cho trace/span tùy chính sách.

Spring HTTP client observation `http.client.requests` có các key thông dụng:

| Key | Nhóm theo Spring | Nội dung |
| --- | --- | --- |
| `method` | Low | HTTP method |
| `uri` | Low | URI template hoặc fallback `none` |
| `client.name` | Low | Hostname từ URI của request |
| `status` | Low | HTTP status, hoặc mã lỗi transport tương ứng |
| `outcome` | Low | Outcome của exchange |
| `error` | Low | Exception class hoặc none |
| `http.url` | High | Request URI đầy đủ |

**High cardinality không có nghĩa tự động được phép thu thập.** URL đầy đủ có thể chứa ID cá nhân, search terms hoặc signed token. Ngay cả khi nằm trong trace, hãy áp dụng sampling, redaction, retention và quy định privacy.

### Metrics và tracing phục vụ hai nhu cầu

~~~text
Request GET /v1/customers/842763/orders/6711
                    |
               Observation
                 /      \
                v        v
         Metrics         Traces
       (low-card)      (kiểm soát)
       uri=/v1/        Trace context
         customers/    URL chi tiết chỉ
         {customerId}/ nếu policy cho phép
         orders/{id}
                |        |
                v        v
         SLO, alert     Debug request
~~~

Trace ID có thể kết nối metrics tổng hợp với một request qua exemplar hoặc log lookup. **Không thêm trace ID làm label cho mọi time series** chỉ để hỗ trợ correlation.

## 6. Spring RestClient: template và giá trị phải tách riêng

Spring RestClient có overload `uri(String uriTemplate, Object... uriVariables)`. Để framework expand biến:

~~~java
import org.springframework.web.client.RestClient;

public final class ProductClient {
    private final RestClient client;

    public ProductClient(RestClient client) {
        this.client = client;
    }

    public String getRawProduct(String productId) {
        return client.get()
                .uri("/v1/products/{productId}", productId)
                .retrieve()
                .body(String.class);
    }
}
~~~

Khi client observability có ObservationRegistry, tag `uri` có thể giữ `/v1/products/{productId}` dù có hàng nghìn productId.

### Sai: nối giá trị vào URI String

~~~java
// Sai: input String đã chứa ID, có thể trở thành template khác nhau.
return client.get()
        .uri("/v1/products/" + productId)
        .retrieve()
        .body(String.class);
~~~

String truyền cho `uri(String)` có thể được Spring coi là **template chứa giá trị thực**, khiến low-cardinality `uri` khác nhau theo productId, dù URL gọi vẫn hợp lệ.

### Overload URI không tương đương String template

~~~java
import java.net.URI;

URI expanded = URI.create(
        "https://catalog.partner.example/v1/products/ABC-104");

String value = client.get()
        .uri(expanded)
        .retrieve()
        .body(String.class);
~~~

Với `uri(URI)`, framework thường không còn original template. Default convention có thể ghi `uri=none` thay vì expanded URL. Điều này tránh nổ cardinality nhưng **mất độ phân giải theo endpoint**. Nếu cần metrics theo route, hãy giữ template hoặc gắn stable operation label từ allowlist.

### Base URL không phải URI tag

~~~java
RestClient catalogClient = builder
        .baseUrl("https://catalog.partner.example")
        .build();

catalogClient.get()
        .uri("/v1/products/{productId}", "ABC-104")
        .retrieve()
        .toBodilessEntity();
~~~

`uri` mặc định chỉ mô tả route/template, không cần chứa scheme/host. Nhưng `client.name` thường bắt nguồn từ request host; nếu host do user hay tenant tạo động thì cardinality **vẫn có thể cao**. Hạn chế host bằng allowlist/egress policy và dùng tên dependency hữu hạn khi tự thiết kế instrumentation.

## 7. Spring WebClient: giữ template trong reactive HTTP

WebClient cũng hỗ trợ URI template:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveProductClient {
    private final WebClient client;

    public ReactiveProductClient(WebClient client) {
        this.client = client;
    }

    public Mono<String> getRawProduct(String productId) {
        return client.get()
                .uri("/v1/products/{productId}", productId)
                .retrieve()
                .bodyToMono(String.class);
    }
}
~~~

WebClient tạo observation khi reactive request được thực thi nếu được cấu hình ObservationRegistry. Template được đưa vào observation context khi dùng overload template, giúp giữ số giá trị `uri` nhỏ.

### Sai

~~~java
public Mono<String> unsafe(WebClient client, String customerId) {
    return client.get()
            .uri("/v1/customers/" + customerId)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

### Đúng

~~~java
public Mono<String> safe(WebClient client, String customerId) {
    return client.get()
            .uri("/v1/customers/{customerId}", customerId)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

API template còn hỗ trợ URI expansion/encoding theo framework. Nhưng vẫn phải validate tham số, không để user quyết định base host/scheme hoặc đường đi nằm ngoài allowlist.

### URI builder lambda: kiểm tra trên version thực tế

~~~java
client.get()
        .uri(builder -> builder
                .path("/v1/products/{productId}")
                .queryParam("region", region)
                .build(productId))
        .retrieve()
        .bodyToMono(String.class);
~~~

Lambda `uri(Function<UriBuilder, URI>)` trả về URI đã expand. **Không mặc định** template cuối cùng được ghi lại giống `uri(String, ...)`. Cần kiểm tra tag `uri` thật với Spring version. Nếu chỉ ra `none`, cân nhắc overload template hoặc custom convention lấy stable operation.

## 8. Query parameters: giữ giá trị ngoài metric tags

Các URL này cùng một endpoint:

~~~text
/v1/search?q=alpha&page=1
/v1/search?q=bravo&page=2
/v1/search?q=secret-email@example.com&page=3
~~~

Nhóm lại thành:

~~~text
uri = /v1/search
operation = search
~~~

Một URI template chứa query:

~~~java
client.get()
        .uri("/v1/search?q={query}&page={page}", query, page)
        .retrieve()
        .body(String.class);
~~~

vẫn không chứa các **query values thực** trong chuỗi template. Tuy nhiên convention có thể giữ phần `?q={query}&page={page}` trong tag. Nếu mục tiêu **path-only**, cần chuẩn hóa qua convention/operation mapping và test thay vì mặc định framework tự bỏ mọi query.

### Query keys tùy chọn vẫn có thể tạo cardinality

Nếu client declarative sinh template khác nhau theo tập optional query params, với 10 params bật/tắt độc lập, có thể có tối đa:

\[
2^{10} = 1\,024
\]

tổ hợp template ngay cả khi **values được placeholder hóa**. Query keys hoàn toàn động còn nguy hiểm hơn.

Biện pháp:

- Giữ tag `uri` ở mức route path template nếu có thể.
- Dùng `operation` khi URI template thực không ổn định.
- Nếu cần phân tích query, định nghĩa nhóm hữu hạn như `search.mode=basic|advanced`.
- Kiểm thử các tổ hợp optional query fields, không chỉ request đơn giản.

## 9. Endpoint có URL động, file download và signed URL

| Pattern | URL thực | Tag/route đề xuất |
| --- | --- | --- |
| REST resource | `/v1/users/u-123` | `/v1/users/{userId}` |
| Nested resource | `/v1/orders/o-7/lines/l-23` | `/v1/orders/{orderId}/lines/{lineId}` |
| File name | `/downloads/report-2026-12-11.pdf` | `/downloads/{filename}` |
| Tenant prefix | `/tenant/acme/invoices` | `/tenant/{tenantId}/invoices` |
| Versioned path | `/v2/products/xyz` | `/v2/products/{productId}` |
| Search | `/v1/search?q=secret` | `/v1/search` |
| Signed URL | `/object/abc?X-Amz-Signature=...` | `artifact.download` |
| UUID path | `/jobs/451b4.../status` | `/jobs/{jobId}/status` |
| Date export | `/exports/2026-12-11/abc.csv` | `/exports/{date}/{filename}` |
| Dynamic plugin path | `/{arbitraryPath}` | Hữu hạn theo operation hoặc `unknown` |

Khi tải file bằng pre-signed URL, **không ghi URL đầy đủ** vào metrics, traces hoặc log nếu query có credential. Nếu path do object storage sinh và không có template ứng dụng kiểm soát, sử dụng operation tĩnh như `artifact.download`.

## 10. Không suy template từ regex tùy tiện

Đừng viết hàm “thay tất cả số bằng {id}” rồi coi là chuẩn hóa:

~~~text
/v1/products/2026         -> /v{n}/products/{n}       (sai)
/v2/reports/2025-12-11     -> /v{n}/reports/{n}-{n}-{n} (sai)
/v1/users/U101             -> /v1/users/U{n}          (sai)
~~~

Regex hóa có thể thay nhầm API version, không nhận ra UUID/slug/email, gộp hai route khác nhau, hoặc bỏ qua query/host. Ưu tiên **route catalog tĩnh** theo operation:

~~~text
PRODUCT_GET   -> /v1/products/{productId}
ORDER_GET     -> /v1/orders/{orderId}
ORDER_CANCEL  -> /v1/orders/{orderId}/cancel
SEARCH        -> /v1/search
OTHER         -> unknown
~~~

Không xác định được route thì dùng fallback hữu hạn `unknown`/`other`, và theo dõi tần suất fallback bằng metric đã kiểm soát. Đừng gắn expanded URL “để đỡ mất dữ liệu”.

## 11. Bật HTTP client observation đúng cách trong Spring Boot

Trong Spring Boot có Actuator/Micrometer, hãy inject **builder do Boot auto-configure** rồi build client có tên theo dependency. Builder mang theo nhiều customizers (bao gồm observability khi được cấu hình phù hợp).

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class OutboundClientsConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    @Bean
    WebClient ordersWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://orders.partner.example")
                .build();
    }
}
~~~

- RestClient và WebClient nên được tái sử dụng qua các requests.
- Dùng URI template tại chỗ gọi, không dựng URL rồi nối giá trị động.
- Bật và kiểm tra registry/metrics exporter của môi trường, đừng chỉ tạo dependency rồi giả định metrics sẽ có.
- Phân biệt Spring Boot auto-instrumentation với Reactor Netty transport metrics: hai tập metrics mô tả lớp khác nhau.
- Nếu dùng factory tĩnh như `RestClient.create()` hoặc `WebClient.create()`, có thể bỏ qua các customizers từ Boot.

### Khi xây client không qua Boot

Spring Framework cho phép gắn ObservationRegistry trực tiếp:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

WebClient tương tự:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

Các snippet trên giả định `observationRegistry` là dependency đã được cung cấp; muốn có timer metrics/traces thật, registry cần những ObservationHandlers tương ứng. Một ObservationRegistry rỗng không tự động gửi metrics đi đâu.

### Không tự sinh meter trùng một exchange

Nếu `http.client.requests` đã có sẵn, cân nhắc dashboard dựa trên nó. Tự đặt `partner.http.duration` đo cùng request có thể gây double-counting hoặc biến nghĩa thời gian nếu manual timer chỉ bọc HTTP headers còn framework đo tới body decode. Chỉ tạo thêm metric khi có nhu cầu nghiệp vụ khác biệt, ví dụ **overall operation latency** bao gồm retry/fallback, và đặt tên/semantics rõ ràng.

## 12. Client observation và transport metrics không cùng URI label

Một WebClient dựa trên Reactor Netty có thể phát hai nhóm:

| Lớp | Ví dụ metric/observation | Ý nghĩa |
| --- | --- | --- |
| Spring Framework HTTP client | `http.client.requests` | Thời gian HTTP exchange ở tầng framework |
| Reactor Netty connection pool | `reactor.netty.connection.provider.*` | Active, idle, pending connections/acquires |
| Reactor Netty HTTP transport | Các `reactor.netty.http.client.*` theo version | Kết nối, response, I/O hoặc transport timings |
| Application operation | `catalog.product.lookup.duration` | Thời gian logic nghiệp vụ (nếu thiết kế riêng) |

URI template ở Spring HTTP client không đảm bảo mọi metric transport tự biết tên route hoặc sẽ dùng cùng tag key. Một số transport instrumentation chỉ thấy **expanded URI** hoặc host/path sau khi framework đã tạo request. Phải xem tài liệu và **tag values thực tế** của Reactor Netty/Apache/JDK version đang dùng.

Nếu transport nhận được `URI_TAG_VALUE` custom mapper, chỉ trả về route/operation từ allowlist hoặc fallback hữu hạn, không lấy `request.uri()` rồi đưa nguyên vào tag `uri`. Không tùy tiện sửa transport metrics để dùng một URI placeholder sai với protocol semantics.

### Tại sao nên phân biệt?
 
Nếu pool acquire timeout cao nhưng `http.client.requests` time vẫn tăng, có thể pool saturation làm request chậm trước khi nhận response. Nếu HTTP error rate tăng nhưng pool khỏe, nhiều khả năng upstream xử lý lỗi hoặc contract thay đổi. Gộp hai lớp thành một nhãn động duy nhất làm dashboard kém hiệu quả và khó tìm nguyên nhân.

## 13. JDK HttpClient: instrument thủ công nhưng giữ tag hữu hạn

`java.net.http.HttpClient` cung cấp API request/response; không phải mọi ứng dụng JDK thuần đều có HTTP client observation tự động giống Spring RestClient/WebClient. Nếu xây manual timer, **không** lấy `request.uri().toString()` làm tag.

Một cách đơn giản là khai báo route catalog:

~~~java
package example.integration.observability;

public enum OutboundOperation {
    PRODUCT_GET("catalog", "/v1/products/{productId}", "GET"),
    ORDER_GET("orders", "/v1/orders/{orderId}", "GET"),
    ORDER_CANCEL("orders", "/v1/orders/{orderId}/cancel", "POST");

    private final String dependency;
    private final String uriTemplate;
    private final String method;

    OutboundOperation(
            String dependency, String uriTemplate, String method) {
        this.dependency = dependency;
        this.uriTemplate = uriTemplate;
        this.method = method;
    }

    public String dependency() { return dependency; }
    public String uriTemplate() { return uriTemplate; }
    public String method() { return method; }
}
~~~

Wrapper đo JDK call:

~~~java
package example.integration.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class MeasuredJdkClient {
    private final HttpClient client;
    private final MeterRegistry meters;

    public MeasuredJdkClient(HttpClient client, MeterRegistry meters) {
        this.client = client;
        this.meters = meters;
    }

    public HttpResponse<String> send(
            HttpRequest request, OutboundOperation operation)
            throws IOException, InterruptedException {

        Timer.Sample sample = Timer.start(meters);
        String statusClass = "IO_ERROR";

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            statusClass = (response.statusCode() / 100) + "xx";
            return response;
        } finally {
            sample.stop(Timer.builder("integration.http.client.duration")
                    .description("JDK HTTP call until body read")
                    .tag("dependency", operation.dependency())
                    .tag("uri", operation.uriTemplate())
                    .tag("method", operation.method())
                    .tag("status_class", statusClass)
                    .register(meters));
        }
    }
}
~~~

Đây là ví dụ dành cho **response nhỏ** vì `ofString()` tích lũy body trong bộ nhớ. Nếu dùng `BodyHandlers.ofInputStream()`, sample ở `finally` của `client.send()` chỉ đo đến thời điểm nhận response/header và **chưa đo toàn bộ body consumption**. Muốn đo full download phải đóng/hoàn tất stream và dừng timer ở đúng ranh giới. Với `sendAsync()`, dừng sample trong completion/cancellation handler thay vì sau khi tạo CompletableFuture.

### Tính đúng của ví dụ

- Chỉ những giá trị trong enum `OutboundOperation` mới được làm `uri` tag.
- Request URI thật vẫn chứa productId; tag chỉ chứa template.
- `status_class` được phân nhóm `2xx`, `4xx`, `5xx`, hoặc `IO_ERROR`.
- Exception transport không bị che; sample được stop trong `finally`.
- `InterruptedException` được truyền cho caller; tầng caller quyết định xử lý interrupt/stop công việc.
- Nếu request method có thể khác `operation.method()`, validate mapping giữa operation và request để không tạo metrics sai.
- Manual timer không tự tạo distributed tracing spans; nếu muốn trace propagation cần instrumentation chuyên biệt.

Không sử dụng `OutboundOperation.OTHER` có template gắn lại URL thực. Giá trị fallback phải là hằng số như `unknown`.

## 14. Custom ObservationConvention khi cần path-only hoặc allowlist

Spring Framework cung cấp `ClientRequestObservationConvention` để thay đổi metadata. Khi URI template không đủ ổn định (ví dụ query keys thay đổi), có thể áp dụng **convention theo allowlist**, thay vì chuẩn hóa bằng regex tự do trên expanded path.

Ví dụ dưới đây dành cho **Spring Framework 6.2**, RestClient/RestTemplate blocking observation:

~~~java
package example.integration.observability;

import io.micrometer.common.KeyValue;
import org.springframework.http.client.observation.ClientRequestObservationContext;
import org.springframework.http.client.observation.DefaultClientRequestObservationConvention;

public final class BoundedClientObservationConvention
        extends DefaultClientRequestObservationConvention {

    @Override
    protected KeyValue uri(ClientRequestObservationContext context) {
        String template = context.getUriTemplate();

        if (template == null) {
            return KeyValue.of("uri", "unknown");
        }

        // Chấp nhận đúng các route được application sở hữu.
        // Template query/absolute URL ngoài danh sách -> unknown.
        return switch (template) {
            case "/v1/products/{productId}" ->
                    KeyValue.of("uri", "/v1/products/{productId}");
            case "/v1/orders/{orderId}" ->
                    KeyValue.of("uri", "/v1/orders/{orderId}");
            case "/v1/search" ->
                    KeyValue.of("uri", "/v1/search");
            default -> KeyValue.of("uri", "unknown");
        };
    }
}
~~~

Áp dụng vào builder:

~~~java
RestClient client = builder
        .baseUrl("https://catalog.partner.example")
        .observationConvention(new BoundedClientObservationConvention())
        .build();
~~~

Điều cần hiểu:

- `DefaultClientRequestObservationConvention.uri(...)` là extension point của Spring Framework 6.2 blocking client. Kiểm tra API tương ứng nếu dự án dùng version khác.
- WebClient có `DefaultClientRequestObservationConvention` và context **khác package** ở `org.springframework.web.reactive.function.client`; phải viết convention reactive tương ứng, không dùng nhầm blocking context.
- Allowlist chính xác làm số giá trị hữu hạn nhưng **cũng có thể gom route mới vào unknown**; tăng metric `unknown` là tín hiệu cần cập nhật code/config.
- Đừng dùng `context.getCarrier().getURI().getPath()` hay raw request URL làm low-card tag thay cho template.
- Nếu cần chấp nhận query template path-only, xây phép mapping **đã định nghĩa** từ operation hoặc template catalog; không đơn giản cắt chuỗi raw URL chưa được review.

### Khi cần thêm tag low-cardinality

Nếu muốn `dependency=catalog` hoặc `operation=lookup`, phải chọn chúng từ danh sách quản lý. Tránh thêm `tenant`, `userId`, `requestId`, `sku`, `exceptionMessage`, `http.url`, `target.host` với giá trị tùy ý vào `getLowCardinalityKeyValues()`.

Một `ObservationConvention` tùy chỉnh phải giữ thông tin method, status, outcome và error khi chúng còn hữu ích, tránh vô tình làm thay đổi metric schema mà dashboard/SLO đang dùng.

## 15. Metric tag `client.name`: host cũng có thể làm nổ series

Mặc định Spring HTTP client observation có `client.name` bắt nguồn từ hostname của request. Với một số service, host cố định theo dependency; với hệ thống multi-tenant hoặc request proxy động, mỗi tenant có thể dùng subdomain riêng:

~~~text
tenant-001.provider.example
tenant-002.provider.example
tenant-003.provider.example
...
~~~

Ngay cả khi tag `uri=/v1/orders/{id}` hoàn toàn ổn định, `client.name` vẫn có thể tạo hàng nghìn giá trị.

Giải pháp đúng không chỉ là thay metrics:

1. **Validate/allowlist egress host** để tránh SSRF, redirect credential leak và rủi ro mạng.
2. Nếu nghiệp vụ có nhiều hosts tương đương, xem có thể quan sát theo `dependency=order-provider` và giới hạn `client.name` ở một nhóm hữu hạn không.
3. Nếu cần phân tích per-tenant, dùng logs/traces được quản lý quyền riêng, aggregate theo plan/region hoặc một chiều hữu hạn; không gắn tenant ID vào toàn bộ metrics.
4. Khi thay default convention, document và test metric schema vì dashboard cũ đang dùng `client.name` có thể thay đổi.

Đừng “sửa cardinality” bằng cách che hostname mà vẫn cho user nhập URL tự do. **Bảo mật egress và thiết kế metrics là hai lớp bổ sung nhau.**

## 16. Metric naming và semantic conventions theo phiên bản

Trong Spring Framework/Micrometer, tên observation thường là `http.client.requests`. Khi xuất sang Prometheus, tên meter được chuyển theo naming convention của registry và loại meter; không mặc định query PromQL là nguyên chuỗi Java observation name.

Một stack OpenTelemetry khác có thể dùng semantic convention như `http.request.method`, `url.template`, `server.address`, `http.response.status_code`, hoặc các key/metric names đã thay đổi theo phiên bản. **Không trộn tên tag của Spring với OpenTelemetry semconv mà chưa kiểm tra exporter/convention thực tế.**

Lập bảng mapping trong hệ thống:

| Ý nghĩa | Spring/Micrometer | Với nền tảng khác |
| --- | --- | --- |
| HTTP method | `method` | Có thể là `http.request.method` |
| URI template | `uri` | Có thể là `url.template` hoặc route/operation mapping |
| Response status | `status` | Có thể là `http.response.status_code` |
| Dependency/host | `client.name` | Có thể là `server.address` hoặc service label |
| HTTP URL thực | `http.url` (high) | Có thể là `url.full` (hạn chế thu thập) |
| Request outcome | `outcome` | Có thể cần rule derivation hoặc attribute khác |

Bảng này là **đối chiếu khái niệm**, không cam kết mọi OpenTelemetry SDK/exporter dùng đồng thời các key đó. Dựa trên dữ liệu telemetry được xuất trong ứng dụng và version thực tế để viết dashboard.

## 17. Retry, redirect và URI template

Một lời gọi nghiệp vụ có thể trải qua nhiều HTTP attempts:

~~~text
Application operation: catalog.getProduct(productId)
              |
              +--> Attempt 1: GET /v1/products/{productId} -> 503
              |
              +--> Backoff
              |
              +--> Attempt 2: GET /v1/products/{productId} -> 200
              |
              v
          Success
~~~

Cả hai HTTP attempts nên mang cùng route template, nhưng metric có thể ghi hai request với status khác nhau. Một **overall operation metric** khác (nếu có) có thể ghi thời gian tổng gồm retry/backoff/fallback.

Cẩn thận:

- Không gắn `retryAttempt=1`, `2`, `3`, ... nếu attempts không được giới hạn; có thể gom thành `first`, `retry`, `exhausted` hoặc count histogram.
- Không thêm dynamic exception message làm tag; dùng error class/category đã kiểm soát.
- Redirect có thể thay host/path; cần chính sách credentials và egress, không suy URI template ban đầu luôn đúng cho mọi hop.
- Retry phải an toàn theo method/idempotency và vẫn trong total deadline.
- Tách rõ metrics per attempt và per business operation, tránh đếm một lỗi nhiều lần trong SLO.

### URI theo status lỗi

Dù HTTP trả 404/429/500, route label nên vẫn là `/v1/products/{productId}` nếu client đã biết operation. Không thay `uri` bằng raw error URL hoặc exception message. Nếu lỗi xảy ra trước khi tạo request, fallback `none`/`unknown` là hợp lý và phải có dashboard riêng.

## 18. Giới hạn tại MeterRegistry: phòng vệ cuối cùng

Micrometer `MeterFilter` có thể giới hạn registration hoặc loại bỏ tags nguy hiểm. Ví dụ:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

public static void addSafetyFilters(MeterRegistry registry) {
    registry.config().meterFilter(
            MeterFilter.maximumAllowableTags(
                    "http.client.requests",
                    "uri",
                    100,
                    MeterFilter.deny()));
}
~~~

Ý nghĩa:

- Áp giới hạn số giá trị tag `uri` trên nhóm metric có tên bắt đầu bằng `http.client.requests`.
- Khi vượt ngưỡng, `MeterFilter.deny()` từ chối đăng ký meter mới thuộc giới hạn đó.
- Nó **không sửa instrumentation sai**, và metrics của các route mới có thể biến mất sau khi chạm ngưỡng.
- `100` chỉ là giá trị minh họa; chọn theo số route thật, environment, team ownership và headroom.
- Ngưỡng meter count/tag value được áp tại registry; kiểm tra cách hoạt động nếu ứng dụng có nhiều registry, composite registry hoặc tạo MeterFilter sau khi meter đã đăng ký.

**Cảnh báo:** đừng dùng `MeterFilter.replaceTagValues` như một bộ regex chữa cháy trên raw URL nếu mapping có thể tạo nhãn vẫn biến thiên hoặc làm gộp các route khác nhau. Sửa tại nguồn tạo tag trước; MeterFilter là lưới an toàn.

### Khi tag không mong muốn đã lan tới production

Có thể dùng `MeterFilter.ignoreTags("userId", "requestId")` hoặc rule chỉ áp dụng với họ metric liên quan. Tuy nhiên, bỏ tag không xóa các time series đã được backend lưu; retention/compaction và quy trình vận hành backend vẫn quyết định tuổi thọ dữ liệu cũ. Nếu có PII/secret trong metrics, xử lý như một sự cố bảo mật, không chỉ như vấn đề chi phí.

## 19. Cân bằng giữa độ phân giải và số series

“Cardinality càng thấp càng tốt” cũng không hoàn toàn đúng. Nếu tất cả request được gắn `uri=unknown`, dashboard không xác định được endpoint nào có vấn đề. Cần đủ chi tiết để xử lý incident, nhưng không chi tiết tới từng user/resource.

| Cấp nhãn | Độ phân giải | Rủi ro |
| --- | --- | --- |
| `uri=unknown` | Chỉ có tổng | Quá ít thông tin để debug |
| `uri=/v1/orders/{id}` | Theo route | Cân bằng tốt |
| `operation=order.cancel` | Theo nghiệp vụ | Tốt nếu operation catalog ổn định |
| `uri=/v1/orders/8123` | Theo resource | Cardinality cao |
| `uri=/v1/orders/8123?token=...` | Có query nhạy cảm | Cardinality + rò bí mật |

Giữ route/operation cho metrics; dùng traces/logs có access control để đi sâu từng request. Với dependency có hàng nghìn routes khác nhau thật, có thể nhóm theo service hoặc operation class, nhưng cần giữ metadata phục vụ chẩn đoán ở kênh phù hợp.

## 20. Không đồng nhất lỗi khách hàng và lỗi upstream

Ví dụ:
 
- HTTP upstream 404 với `uri=/v1/items/{id}`: có thể là not-found hợp lệ.
- HTTP upstream 429: rate limit, có thể retry với budget.
- HTTP upstream 503: availability problem.
- Connect timeout: chưa có HTTP status; dùng error category tương ứng.
- JSON decode fail sau HTTP 200: có thể cần một **contract/deserialize error metric** ngoài HTTP exchange observation.
- Retry thành công sau một 503: HTTP requests có một lần lỗi, business operation có thể thành công nhưng ở degraded latency.

Metrics nên tách rõ:

~~~text
http.client.requests              -> Mỗi HTTP exchange
integration.contract.errors       -> Schema/mapper violations
integration.operation.duration    -> End-to-end operation (nếu có)
integration.retry.attempts        -> Retry behavior có kiểm soát
reactor.netty.connection.provider -> Connection pool state
~~~

Tất cả các metric bổ sung cũng phải dùng **operation/route hữu hạn**, không dùng URL động hay nội dung exception.

## 21. Unit test: một template cho nhiều ID

Mục tiêu test là chứng minh hàng chục request tới các URL khác nhau **chỉ tạo cùng một giá trị tag uri**. Ví dụ dưới dùng JUnit 5, Spring Test và Micrometer; không truy cập mạng thật.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientUriCardinalityTest {

    @Test
    void manyProductIdsShareOneUriTemplateTag() {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observationRegistry =
                    ObservationRegistry.create();
            observationRegistry.observationConfig()
                    .observationHandler(
                            new DefaultMeterObservationHandler(meters));

            RestClient.Builder builder = RestClient.builder()
                    .baseUrl("https://catalog.partner.example")
                    .observationRegistry(observationRegistry);

            MockRestServiceServer server =
                    MockRestServiceServer.bindTo(builder).build();
            RestClient client = builder.build();

            for (int i = 0; i < 50; i++) {
                String id = "P-" + i;
                server.expect(requestTo(
                                "https://catalog.partner.example/v1/products/" + id))
                        .andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
            }

            for (int i = 0; i < 50; i++) {
                String id = "P-" + i;
                client.get()
                        .uri("/v1/products/{productId}", id)
                        .retrieve()
                        .body(String.class);
            }

            server.verify();

            Set<String> uriTags = meters.getMeters().stream()
                    .filter(m -> m.getId().getName()
                            .equals("http.client.requests"))
                    .map(m -> m.getId().getTag("uri"))
                    .collect(Collectors.toSet());

            assertEquals(Set.of("/v1/products/{productId}"), uriTags);
        }
    }
}
~~~

**Cách đọc test:**

- Phần `server.expect` đăng ký đủ 50 kỳ vọng **trước** khi gửi bất kỳ request nào.
- Request sử dụng overload URI template với 50 ID khác nhau.
- Kết quả quan sát là tập giá trị tag `uri`, không phải tập URL thực.
- Một tag duy nhất chứng minh *route isolation* trong cấu hình test, không chứng minh production không có tag khác như client.name hay tenant gây cardinality.
- Các package/API `DefaultMeterObservationHandler` và `MockRestServiceServer` cần dependency tương ứng; nếu dùng Micrometer/Spring version khác, kiểm tra API hiện hành.

### Test đối chiếu: tự gắn raw path tạo nhiều meters

Phương thức dưới đây có thể thêm vào cùng test class phía trên (dùng các import JUnit, Timer và SimpleMeterRegistry đã khai báo):

~~~java
@Test
void rawUrlTagCreatesManyDifferentMeters() {
    try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
        for (int i = 0; i < 20; i++) {
            Timer.builder("unsafe.example")
                    .tag("uri", "/v1/products/P-" + i)
                    .register(meters)
                    .record(java.time.Duration.ofMillis(5));
        }

        long meterCount = meters.getMeters().stream()
                .filter(m -> m.getId().getName()
                        .equals("unsafe.example"))
                .count();

        assertEquals(20L, meterCount);
    }
}
~~~

Test thứ hai là **minh họa cơ chế sai**, không phải code cần đưa vào ứng dụng. Nó chứng minh cùng một tên metric nhưng tag `uri` khác nhau sẽ đăng ký nhiều meters.

## 22. Ma trận kiểm thử cardinality trong HTTP integration

| Kịch bản | Input | Kỳ vọng |
| --- | --- | --- |
| 100 product IDs | `/v1/products/{productId}` | Một URI tag cho endpoint |
| Chuỗi concatenation | `"/v1/products/" + id` | Test phát hiện tag động hoặc mất template |
| `uri(URI)` | URI đầy đủ đã expand | Tag fallback hữu hạn; không full URL |
| Query values khác nhau | `?q=alpha`, `?q=beta` | Không lộ query value vào metric |
| 10 query params optional | Nhiều tổ hợp keys | Không quá số route/operation đã định nghĩa |
| 500 tenants | Path `/tenant/{tenantId}/...` | Không gắn tenant ID vào tag |
| Dynamic hostname | Tenant subdomains | client.name/operation policy giới hạn |
| 404/429/503 cùng endpoint | Status khác nhau | URI template giữ nguyên, status phản ánh lỗi |
| Timeout chưa có response | Connect timeout | Error/status fallback hữu hạn |
| Retry hai lần | 503 rồi 200 | Theo 2 HTTP attempts nhưng không tạo URI mới |
| Redirect cross-host | Response 302 | Không lộ token; host/URI tags theo policy |
| Pre-signed URL | Query có secret | Không có signature trong metrics hoặc logs |
| Unicode/special chars | SKU có ký tự cần encode | URI expansion đúng; template không đổi |
| URI không xác định | Plugin tự do | Fallback `unknown`, không raw path |
| Schema/operation đổi | Từ v1 sang v2 | Route catalog được cập nhật, drift được review |
| Tracing bật | Span/URL metadata | Không lộ PII và không sinh metric tags từ span attributes tùy ý |

### Tại sao cần HTTP integration test thật?

Unit test của formatter route chứng minh allowlist hoạt động nhưng không nói Spring/Netty version thực sự tạo tag gì. Cần mock HTTP server hoặc server nội bộ để xem **meter IDs sau request thật**, bao gồm status handlers, retries, filters, query building và redirect. Với WebClient, fake `ExchangeFunction` hữu ích để test request metadata; vẫn cần một integration test theo connector thật để phát hiện khác biệt trong network/transport metrics.

## 23. Kiểm tra metrics trong hệ thống đang chạy

Sau khi ứng dụng phát request với ID khác nhau, quan sát endpoint metrics do Spring Boot Actuator hỗ trợ, nếu endpoint được bật và quản lý quyền truy cập phù hợp.

Ví dụ ý tưởng:

~~~text
GET /actuator/metrics/http.client.requests

Result:
 - availableTags: method, uri, client.name, status, outcome, error
 - uri values: /v1/products/{productId}, /v1/orders/{orderId}, ...
~~~

Shape đầu ra chính xác tùy actuator version và các meter đã được đăng ký. Tên route có thể xuất hiện dưới key `uri` hoặc metric schema tùy custom convention. **Không mở public actuator metrics endpoint** mà không có authentication/network policy.

### Truy vấn Prometheus — xác minh tên thực trước

Micrometer Prometheus registry thường xuất HTTP client timer dưới các tên như:

~~~promql
http_client_requests_seconds_count
http_client_requests_seconds_sum
~~~

Đây là **ví dụ**, phải xem exporter thực tế; không dùng nguyên tên này nếu custom meter naming hoặc conventions đã đổi. Đếm số giá trị URI khác nhau:

~~~promql
count(count by (uri) (http_client_requests_seconds_count))
~~~

Top URI tags có nhiều chuỗi:

~~~promql
topk(
  20,
  count by (uri) (http_client_requests_seconds_count)
)
~~~

Tốc độ request theo template:

~~~promql
sum by (uri) (
  rate(http_client_requests_seconds_count[5m])
)
~~~

Nếu histogram đã bật cho metric phù hợp, có thể tính phân vị latency theo URI:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
~~~

Không có histogram buckets thì truy vấn `_bucket` không hoạt động. Thêm label filter `job`, `service` hoặc `client_name` nếu dashboard có nhiều ứng dụng; tránh wildcard query quá rộng khi backend đã gặp sự cố cardinality.

### Khi phát hiện /v1/products/P-123 trong tag

Nếu query trả kết quả:
 
~~~text
uri=/v1/products/P-101
uri=/v1/products/P-102
uri=/v1/products/P-103
...
~~~

điều tra caller đang dùng `uri(String động)` hay custom timer/convention sao chép URL thực. Đừng chỉ tăng backend retention/ingest limit để bỏ qua vấn đề.

## 24. Ước lượng cardinality budget trước khi triển khai

Ví dụ một dịch vụ có:

- 15 operation templates.
- 4 HTTP methods.
- 6 status/outcome groups.
- 5 dependencies.
- 3 regions.

Số tổ hợp lý thuyết tối đa khi mọi chiều độc lập:

\[
15 \times 4 \times 6 \times 5 \times 3 = 5\,400
\]

Đây không phải dự báo series chính xác: cùng một operation có thể chỉ hỗ trợ một method, không phải mọi status đều xảy ra, và thêm timer histogram làm số series backend cao hơn. Tuy nhiên phép nhân giúp đặt ngân sách ban đầu và hỏi liệu có một tag vô hạn nào đang bị đưa vào hay không.

### Quy trình budget

1. Liệt kê meter names liên quan outbound HTTP.
2. Với từng meter, lập **tag key inventory** và nguồn dữ liệu của từng tag.
3. Đặt danh sách giá trị hợp lệ hoặc giới hạn thực tế cho từng key.
4. Ước lượng số tổ hợp và số backend series theo exporter.
5. Đặt guardrail trong code/test, meter filter và monitoring.
6. Theo dõi số active series, churn và tốc độ tăng theo deployment.
7. Review budget mỗi khi thêm endpoint, tenant routing hoặc lỗi mới.

### Churn quan trọng như cardinality hiện tại

Một metrics backend có thể nhìn thấy 20.000 active series tại một thời điểm nhưng hàng triệu series **mới** mỗi ngày nếu request IDs thay đổi nhanh. Vì vậy ngoài active series, nên theo dõi **series churn** và metric ingestion rate nếu backend hỗ trợ.

## 25. Những tag khác ngoài URI cần quản lý

| Tag | Tập giá trị nên có | Sai lầm thường gặp |
| --- | --- | --- |
| `dependency` | Tên upstream hữu hạn | Lấy full host URL động |
| `operation` | Tên use case định nghĩa trước | Lấy raw path |
| `method` | GET/POST/PUT/DELETE... | Lấy tên method tùy ý từ user |
| `status` | 200, 404, 429, 503 hoặc nhóm finite | Thêm status + error message |
| `status_class` | 2xx/3xx/4xx/5xx/IO_ERROR | Dùng thời điểm lỗi thay status |
| `error` | Class/category có kiểm soát | Lấy exception.getMessage() |
| `retry` | first/retry/exhausted hoặc bounded count | Unlimited attempt number |
| `region` | Danh sách vùng được phê duyệt | Lấy toạ độ/IP hoặc zone random |
| `tenant_tier` | free/basic/pro/enterprise | Gắn tenantId |
| `uri` | Route catalog | Expanded URL |
| `client.name` | Host/dependency hữu hạn khi phù hợp | Subdomain động vô hạn |
| `trace_id` | **Không làm metric tag** | Một series mỗi request |
| `user_id` | **Không làm metric tag** | Cardinality và privacy |
| `query` | **Không làm metric tag** | Text tự do/PII |
| `http.url` | **Không làm metric tag** | Signed URL/secret + nổ series |

### Không gắn lỗi HTTP body vào labels

Upstream có thể trả:
 
~~~json
{
  "error": "Order 827334 for customer alice@example.com not found"
}
~~~

Đây là dữ liệu có thể chứa PII và ID động. Hãy map về `error_category=NOT_FOUND` hoặc `contract_error=INVALID_RESPONSE` với tập giá trị hữu hạn. Nếu cần log nguyên lỗi để điều tra, phải có quy định redaction, retention, quyền truy cập và audit rõ ràng.

## 26. Logging, traces và correlation không phải metrics labels

Ba loại telemetry phục vụ ba câu hỏi:

| Loại | Câu hỏi | Dữ liệu nên có |
| --- | --- | --- |
| **Metrics** | Tỷ lệ lỗi/latency tăng ở endpoint nào? | Route template, status class, dependency |
| **Traces** | Lời gọi cụ thể đi qua dịch vụ nào và chậm ở đâu? | Trace/span IDs, service dependency, sanitized attributes |
| **Logs** | Lỗi cụ thể là gì? | Correlation ID, error code, context đã lọc PII |

Một log JSON an toàn:

~~~json
{
  "event": "outbound_http_failure",
  "dependency": "catalog",
  "operation": "product.get",
  "uriTemplate": "/v1/products/{productId}",
  "statusClass": "5xx",
  "errorCategory": "UPSTREAM_UNAVAILABLE",
  "correlationId": "trace-42"
}
~~~

`correlationId` trong log có thể có nhiều giá trị nhưng **không được sao chép thành metric tag**. Đối với trace attributes có URL thực, nên lọc query tokens và các ID nhạy cảm theo policy thay vì mặc định thu thập tất cả.

### Metric exemplar giúp không phải đưa trace ID vào label

Với backend hỗ trợ exemplars, một điểm dữ liệu metrics có thể liên kết tới trace cụ thể. Sử dụng exemplar/tracing integration đúng chuẩn thay vì tạo tag `traceId` trên từng timer. Không phải mọi exporter, registry hoặc dashboard đều hỗ trợ exemplars; hãy kiểm thử stack của hệ thống.

## 27. Khi cardinality đã nổ ở production

Thứ tự ứng phó:

1. **Nhận diện meter và tag gây tăng:** xem registry cardinality, top label values, series churn.
2. **Khoanh vùng thay đổi:** deployment mới, template dynamic, interceptor, generated client, custom ObservationConvention.
3. **Kiểm tra rò bí mật/PII:** nếu URL chứa token/email/user info, kích hoạt quy trình xử lý dữ liệu nhạy cảm.
4. **Giảm thiểu tại nguồn:** gỡ raw URL tag, dùng template/allowlist operation.
5. **Bật guardrail ngắn hạn:** MeterFilter ignore/deny cho đúng metric/tag, tránh tắt toàn bộ metrics cần thiết.
6. **Triển khai kiểm thử:** chạy test kiểm tra nhiều IDs tạo số URI tags hữu hạn.
7. **Đánh giá tồn dư ở backend:** các series cũ có thể còn tới hết retention; xử lý theo policy lưu trữ.
8. **Điều chỉnh dashboard/alert:** tránh bị mất tín hiệu khi tạm gom route `unknown`.
9. **Bổ sung static check/code review:** chặn các mẫu gắn `request.getURI()`/`url.toString()` trực tiếp làm tag.

**Không xóa bừa toàn bộ metrics database** chỉ để giảm series nếu dữ liệu đó còn phục vụ điều tra sự cố và yêu cầu kiểm toán. Phải theo quy trình vận hành của backend, ưu tiên sửa nguồn phát metrics và xử lý rủi ro rò dữ liệu.

## 28. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `uri("/v1/items/" + id)` | Mỗi ID có thể thành template riêng | Dùng `uri("/v1/items/{id}", id)` |
| Dùng raw full URL trong Timer tag | Một meter/series mỗi resource | Dùng URI template/operation |
| Coi `uri(URI)` luôn giữ template | Có thể chỉ còn `none` | Dùng API template hoặc operation mapping |
| Coi query placeholder tự đảm bảo path-only | URI tag có thể chứa các query keys | Test và chuẩn hóa convention |
| Gắn tenantId/userId/traceId | Nổ series, rủi ro privacy | Chỉ logs/traces được kiểm soát |
| Chỉ sửa `uri`, bỏ qua `client.name` | Host động vẫn làm nổ series | Egress allowlist + dependency grouping |
| Gắn exception message | Giá trị vô hạn và có thể chứa PII | Error category hoặc exception class |
| Dùng regex thay số để đoán route | Mapping sai/thiếu UUID và slug | Catalog route có owner |
| Tạo global timer mới đo trùng HTTP request | Double-count, semantic mismatch | Dùng Observation chuẩn hoặc định nghĩa metric khác biệt |
| Bỏ toàn bộ URI tags | Không biết endpoint nào chậm | Allowlist route và fallback bounded |
| Tin MeterFilter giải quyết tận gốc | Metrics mới có thể bị drop | Sửa instrumentation nguồn |
| Export high-card URL sang metrics | Backend cost và privacy risk | Giữ high-card ở trace/log có policy |
| Bật histogram cho mọi tổ hợp tag | Tăng số bucket series | Budget histograms theo use case |
| Không test route đổi theo API version | Metric schema drift | Review/fixture contract |
| Mỗi retry attempt có requestId tag | Series mới cho mỗi attempt | Một route, bounded attempt category |

## 29. Checklist production

- [ ] Các HTTP operations có URI template ổn định hoặc operation catalog hữu hạn.
- [ ] Spring RestClient/WebClient dùng overload URI template khi có path ID.
- [ ] Không nối URL động rồi truyền như template hoặc làm metric tag.
- [ ] Có registry/ObservationHandler/Actuator config thực sự tạo metrics.
- [ ] Xác nhận `uri` được export ở dạng template hoặc fallback hữu hạn.
- [ ] Custom ObservationConvention không dùng raw path/URL hoặc query values.
- [ ] `client.name`, `dependency` và các tags khác có số giá trị được kiểm soát.
- [ ] Không đưa userId, tenantId, traceId, token, email, signed query vào metric tags.
- [ ] Query optional/HTTP interface/declarative clients được test cho template drift.
- [ ] JDK HttpClient manual metrics lấy route từ enum/allowlist.
- [ ] Response status, timeout và retry attempts có nhãn hữu hạn.
- [ ] Traces/logs có redaction và privacy policy, không tự cho phép `http.url`.
- [ ] MeterFilter/cardinality detector được đặt làm phòng vệ bổ sung.
- [ ] Có metric/alert cho fallback `unknown` tăng bất thường.
- [ ] Dashboard phân biệt HTTP attempts, overall operation và pool metrics.
- [ ] Monitoring đo active series/series churn và ngân sách ingest nếu backend hỗ trợ.
- [ ] Có test 100+ ID chỉ tạo số URI tag hữu hạn và test query/tenant/redirect.
- [ ] Sửa đổi route hoặc convention có review về metric schema compatibility.

## 30. Bài tập thực hành

**Tình huống:** Một ứng dụng Java 17 + Spring Boot gọi ba dependency:

- Catalog: 50.000 product IDs, route `/v1/products/{productId}`, RestClient.
- Orders: 2.000 tenant IDs, route `/tenant/{tenantId}/orders/{orderId}`, WebClient.
- Export: tải file bằng pre-signed URLs của object storage, JDK HttpClient.

Một pull request thay code RestClient thành `uri("/v1/products/" + productId)`; WebClient metrics gắn `tenantId` và `client.name` là subdomain theo tenant; JDK manual timer gắn `request.uri().toString()`. Monitoring backend tăng từ vài nghìn lên hàng trăm nghìn series và có dấu hiệu query token xuất hiện trong labels.

**Yêu cầu:**

1. Xác định ba nguyên nhân cardinality chính và ít nhất một rủi ro bảo mật.
2. Đề xuất URI template hoặc operation name cho từng dependency.
3. Chọn một chiến lược tag `client.name` cho hostname tenant động.
4. Viết test đảm bảo Catalog với 1.000 IDs chỉ xuất một URI tag.
5. Thiết kế metric fallback khi route không nhận diện được.
6. Đề xuất MeterFilter tạm thời và cách biết metrics bị drop.
7. Thiết kế dashboard latency/error rate sau khi sửa.
8. Đề xuất quy trình xử lý query tokens đã rò vào metrics backend.

**Hướng giải:**

- Catalog dùng `.uri("/v1/products/{productId}", productId)`; tag uri là template.
- Orders dùng `uri=/tenant/{tenantId}/orders/{orderId}` hoặc stable `operation=orders.lookup`, không gắn tenantId; host được kiểm soát theo route/dependency hoặc group có allowlist.
- Export JDK timer dùng `operation=artifact.download`/`uri=unknown` từ enum, không dùng signed URL.
- Error/status tags theo nhóm hữu hạn, không chứa exception message hoặc ID.
- Test chạy nhiều IDs và kiểm tra `MeterRegistry.getMeters()`/Actuator tags, không chỉ test chuỗi formatter.
- MeterFilter được dùng để giảm áp lực tạm thời nhưng phải giám sát số URI labels xuất hiện, unknown fallback, total requests và monitoring agent logs.
- Triage dữ liệu nhạy cảm đã lộ theo policy: giới hạn truy cập, đánh giá token compromise, rotation nếu cần, xử lý retention/deletion chính thức và audit.

## 31. Câu hỏi tự kiểm tra

1. Cardinality của metric là gì?
2. Vì sao cùng 1.000 request có thể chỉ tạo vài series hoặc tạo 1.000 series?
3. URI template khác expanded URL ở điểm nào?
4. Vì sao `.uri("/v1/orders/" + id)` có thể gây rủi ro?
5. Nếu dùng `.uri(URI)` thì Spring mặc định có chắc lấy raw URL làm `uri` tag không?
6. `http.url` trong Spring client observation thuộc nhóm nào?
7. Vì sao high-cardinality trace attributes vẫn phải bảo vệ privacy?
8. Query values có được tự động thành tag khi dùng URI template không?
9. Vì sao query keys tùy chọn vẫn có thể tăng cardinality?
10. Khi dynamic hostname có nhiều tenant, chỉ sửa `uri` đã đủ chưa?
11. Khi nào nên dùng stable operation name thay URI template?
12. Vì sao không nên dùng regex thay chữ số thành `{id}`?
13. Nếu dùng JDK HttpClient, lấy route label từ đâu?
14. Tại sao MeterFilter.maximumAllowableTags không thay thế sửa instrumentation?
15. Có nên gắn exception message hoặc trace ID làm metric label không?
16. HTTP retry ba lần sẽ có ba HTTP observations hay một business observation?
17. Vì sao status 503 không làm URI label phải đổi?
18. Một test với MockRestServiceServer kiểm tra được điều gì, và không kiểm tra được điều gì?
19. Khi bật Prometheus histogram, cardinality ảnh hưởng số series như thế nào?
20. Nếu thấy signed URL trong metrics, xử lý đó chỉ là performance incident hay còn là security incident?

**Đáp án gợi ý:** (1) Số tổ hợp label values khác nhau. (2) Tag ổn định hay chứa ID riêng mỗi lần. (3) Template có placeholder, expanded URL có giá trị thực. (4) String động có thể thành “template” động. (5) Không; có thể về `none`. (6) High. (7) URL/PII/tokens có thể lộ trong trace. (8) Không nên; phải xác minh actual convention, không copy raw query. (9) Số tổ hợp query template keys tăng. (10) Chưa; `client.name` có thể còn động. (11) Signed URLs/dynamic unknown routes hoặc client không giữ template. (12) Dễ thay nhầm và bỏ sót. (13) Enum/allowlist operation do ứng dụng sở hữu. (14) Nó chỉ drop/giới hạn meter mới và có thể mất visibility. (15) Không. (16) Theo framework có thể có ba attempts; overall operation metric tùy thiết kế. (17) URI template mô tả operation, không phải status. (18) Kiểm tra request+meter tags nhưng không đo socket/pool thật nếu mock transport. (19) Mỗi tổ hợp tag có thêm nhiều bucket/sum/count series. (20) Cả security/privacy, cần quy trình incident response.

## Tài liệu tham khảo

- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `http.client.requests`, low-cardinality `uri`, `client.name`, `http.url` và conventions.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): URI template expansion, builder, message conversion và HTTP client.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive URI building, observation và client lifecycle.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP client instrumentation qua builders, metrics names và registry.
- [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high cardinality, handlers và metadata.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): phát hiện meter có nhiều tag values.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): ignoreTags, replaceTagValues và maximumAllowableTags.
- [Spring Framework — DefaultClientRequestObservationConvention API](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/http/client/observation/DefaultClientRequestObservationConvention.html): extension points dùng để thay tag `uri`.
- [Micrometer — Core Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meter IDs, tag conventions và registry.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): semantic conventions và mapping giữa telemetry systems.
- [RFC 6570 — URI Template](https://www.rfc-editor.org/rfc/rfc6570): khái niệm URI template và expansion.

**Ghi nhớ:** URL thật để **gửi HTTP request**; URI template/operation ổn định để **đo metrics**. Giới hạn cardinality không chỉ nằm ở tag `uri`, mà ở **mọi** tag chứa dữ liệu động — nhất là host, tenant, query và error message. Hãy giữ ranh giới low/high cardinality, kiểm thử metrics thật và dùng MeterFilter như biện pháp bảo vệ bổ sung, không thay thế thiết kế instrumentation đúng.
