# Vì sao nên tái sử dụng client và kết nối thay vì tạo theo từng request

## 1. Vấn đề: một request mới không nhất thiết cần một HTTP client mới

Trong chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, thiết kế một HTTP client tin cậy cần quan tâm cả nội dung request lẫn vòng đời tài nguyên mạng. Một ứng dụng có thể gọi cùng dịch vụ Catalog hàng trăm lần mỗi giây. Nếu mỗi lần gọi đều tạo mới `HttpClient`, `CloseableHttpClient`, `OkHttpClient` hoặc `WebClient`, ứng dụng thường phải trả lại chi phí cấu hình, tạo pool, thiết lập TCP/TLS và quản lý tài nguyên mà đáng ra có thể dùng chung.

Một request HTTPS mới có thể cần:

1. Phân giải DNS để tìm địa chỉ đích, tùy cache và đường đi.
2. Thiết lập TCP connection.
3. Thương lượng TLS, xác minh chứng chỉ và có thể thương lượng ALPN.
4. Thực hiện HTTP request và nhận response.
5. Đọc hoặc đóng response body.
6. Giữ connection ở trạng thái có thể dùng lại, hoặc đóng nó khi không còn phù hợp.

Khi một client được tái sử dụng, connection pool có thể giữ các kết nối phù hợp để request sau dùng lại. Với HTTP/2, một connection còn có thể phục vụ nhiều stream đồng thời. Ứng dụng tiết kiệm thời gian bắt tay, giảm số socket mới, giảm CPU và hạn chế áp lực lên upstream.

**Tái sử dụng client không có nghĩa mọi request chắc chắn dùng cùng một socket.** Client dùng chung cung cấp cơ hội dùng lại pool và cấu hình. Việc có reuse được hay không còn tùy host/port, proxy, TLS, HTTP version, keep-alive policy, trạng thái connection, response body, giới hạn pool và hành vi của server.

### 1.1. Một tình huống minh họa

Giả sử service xử lý 100 request nghiệp vụ mỗi giây. Mỗi request cần gọi Catalog qua HTTPS:

| Cách tổ chức | Điều thường xảy ra | Tác động |
| --- | --- | --- |
| Mỗi request tạo một HTTP client | Nhiều client/pool độc lập, khó tận dụng connection reuse | Tăng handshake, socket, bộ nhớ và chi phí khởi tạo |
| Một client dùng chung theo cấu hình Catalog | Các request có thể dùng chung pool/dispatcher/transport | Tăng khả năng reuse, giảm chi phí kết nối |
| Một client dùng chung cho mọi upstream nhưng không tách policy | Có thể lẫn timeout, auth, proxy, TLS hoặc pool settings | Khó cô lập sự cố và kiểm soát credential |
| Một client dùng chung theo từng upstream/policy tương thích | Mỗi đích có cấu hình rõ, dùng lại tài nguyên trong phạm vi phù hợp | Cân bằng hiệu năng, bảo mật và khả năng vận hành |

Điều cần tối ưu là **vòng đời của client và connection phù hợp với vòng đời ứng dụng**, đồng thời tách những hệ thống đích có chính sách khác nhau.

## 2. Phân biệt client, request, connection và connection pool

Các khái niệm này thường bị dùng thay thế cho nhau, nhưng chúng đại diện các lớp khác nhau:

| Thành phần | Vai trò | Vòng đời thường gặp |
| --- | --- | --- |
| HTTP client | Cấu hình transport, executor/dispatcher, connection pool, interceptors và policy | Theo ứng dụng hoặc theo upstream/policy |
| Request | Mô tả một thao tác HTTP: method, URI, headers, body | Theo từng lần gọi |
| Call/exchange | Thực thi request và xử lý follow-up/response | Theo một logical operation hoặc từng network exchange |
| Connection | Kênh TCP/TLS tới một route | Có thể phục vụ nhiều request liên tiếp |
| Connection pool | Giữ và cấp phát connection có thể dùng lại | Theo vòng đời client/manager |
| Response body | Dữ liệu phản hồi, có thể là stream | Theo response; phải tiêu thụ hoặc đóng |
| Retry attempt | Một lần thử lại khi có lỗi hoặc policy cho phép | Theo một logical operation |

~~~mermaid
flowchart TD
    A["Ứng dụng / Service"] --> B["HTTP client dùng chung"]
    B --> C["Connection pool"]
    A --> D["Request 1"]
    A --> E["Request 2"]
    A --> F["Request N"]
    D --> G["Lease connection"]
    E --> G
    F --> H["Chờ slot hoặc dùng connection khác"]
    G --> I["TCP/TLS connection"]
    H --> I
    I --> J["HTTP request/response exchange"]
    J --> K["Consume hoặc close response body"]
    K --> L["Release connection về pool nếu còn tái sử dụng được"]
~~~

Một HTTP client thường không tương ứng một connection. Một client có thể quản lý nhiều connection đến nhiều route. Một connection có thể được dùng lại qua nhiều exchange. Với HTTP/2, nhiều request stream có thể đồng thời chạy trên một connection, trong giới hạn giao thức và transport.

### 2.1. Connection pool không phải cache response

- **Connection pool** lưu các connection để gửi request tiếp theo.
- **HTTP response cache** lưu representation của response để có thể trả dữ liệu mà không cần gọi mạng theo quy tắc HTTP caching.
- **Application cache** lưu dữ liệu nghiệp vụ theo key/TTL do ứng dụng quy định.

Có connection pool không có nghĩa GET sẽ trả dữ liệu cũ; nó vẫn gửi request HTTP mới trên connection đã có. Có response cache mới có thể trả representation mà không gửi request ra mạng, nếu cache policy cho phép.

### 2.2. Keep-alive ở tầng HTTP và TCP keepalive

HTTP persistent connection cho phép tái sử dụng một kết nối sau khi response trước kết thúc đúng cách và server cho phép. Header như `Connection: close` có thể yêu cầu không giữ connection theo semantics của HTTP/1.1.

TCP keepalive là cơ chế probe ở tầng TCP của hệ điều hành, giúp phát hiện một số peer không còn phản hồi. Nó không thay thế HTTP keep-alive, connection TTL, idle timeout hay stale connection validation của pool.

## 3. Chi phí của việc tạo client và connection theo từng request

### 3.1. Chi phí thiết lập connection

Một HTTPS request có thể cần DNS, TCP và TLS. Khi mở connection mới thường xuyên:

- Thêm round trips trước khi gửi dữ liệu nghiệp vụ.
- Tăng CPU cho TLS handshake và xác minh chứng chỉ.
- Tạo nhiều socket và file descriptor.
- Tăng số connection ở proxy/load balancer/upstream.
- Có thể gặp giới hạn ephemeral ports, NAT table hoặc connection quotas.
- Làm latency dao động mạnh hơn khi network chậm hoặc upstream đang tải cao.

Connection reuse loại bỏ phần lớn chi phí thiết lập **khi connection còn hợp lệ và được phép dùng lại**. Nó không loại bỏ thời gian xử lý request, truyền body hay server latency.

### 3.2. Chi phí tạo client mới

Ngoài connection, mỗi client mới có thể tạo hoặc sở hữu:

- Một connection pool riêng.
- Executor hoặc dispatcher riêng.
- Thread, scheduler hoặc tác vụ eviction tùy implementation.
- Cache, cookie store hoặc interceptor state.
- TLS/proxy configuration và DNS-related state.
- Bộ đệm, metrics hooks và object graph cấu hình.

Nếu mỗi request tạo một client mới, các pool không chia sẻ connection với nhau. Ví dụ 100 request đồng thời tạo 100 client có thể dẫn đến 100 pool nhỏ, thay vì một pool có giới hạn và quan sát tập trung.

Không phải mọi thư viện đều tạo thread ngay khi constructor chạy, nhưng mỗi client độc lập vẫn làm tăng số đối tượng quản lý và có thể làm tăng tài nguyên khi được sử dụng.

### 3.3. Tác động lên upstream

Server/proxy cũng phải xử lý:

- TCP accept và socket lifecycle.
- TLS handshake và session management.
- Connection tracking, NAT và firewall state.
- Rate/concurrency limits.
- Log và metrics cho các lần connect/disconnect.

Tạo connection mới liên tục có thể làm tăng tải cho cả client lẫn server. Connection pooling giúp giảm churn và ổn định tải khi lượng request lặp lại cùng upstream.

## 4. Tái sử dụng client đúng phạm vi

Mô hình phổ biến là tạo client khi ứng dụng khởi động, dùng lại cho các lời gọi, và giải phóng tài nguyên khi ứng dụng dừng.

~~~mermaid
flowchart LR
    A["Application startup"] --> B["Tạo client Catalog"]
    A --> C["Tạo client Billing"]
    B --> D["Catalog pool"]
    C --> E["Billing pool"]
    F["Nhiều request Catalog"] --> B
    G["Nhiều request Billing"] --> C
    D --> H["Kết nối phù hợp tới Catalog"]
    E --> I["Kết nối phù hợp tới Billing"]
    J["Application shutdown"] --> K["Ngừng request mới"]
    K --> L["Đóng body/cancel call còn hoạt động"]
    L --> M["Đóng client và pool theo owner"]
~~~

### 4.1. Một client cho mỗi upstream hoặc policy tương thích

Không nhất thiết một client cho toàn bộ ứng dụng. Hãy chọn client theo một bộ cấu hình có thể chia sẻ an toàn:

- Base URL/host và proxy route.
- TLS truststore, mTLS identity và hostname policy.
- Authentication audience/credential policy.
- Timeout và retry semantics.
- Connection pool limits và idle/TTL policy.
- Cookie jar, cache và interceptor state.
- HTTP version và connector.

Nếu Catalog và Billing có token audience khác nhau, không nên gắn một interceptor toàn cục tự động đưa token vào mọi host. Tạo client riêng hoặc bảo đảm request interceptor xác định đúng đích và credential trước khi gửi.

### 4.2. Một client dùng chung không đồng nghĩa một trạng thái mutable dùng chung

Client có thể được thiết kế để sử dụng đồng thời, nhưng dữ liệu theo từng người dùng/request không được đưa vào biến mutable toàn cục.

Không lưu các giá trị sau trong field thay đổi trên singleton client:

- Access token của request vừa xử lý.
- Tenant ID/user ID hiện tại.
- Correlation ID của request hiện tại.
- Idempotency key của thao tác khác.
- Request body hoặc response body đang được đọc.

Các giá trị đó phải được truyền theo request hoặc qua context an toàn có scope rõ ràng.

### 4.3. Singleton theo ứng dụng, không phải singleton tuyệt đối

Một ứng dụng có thể có nhiều client singleton:

| Bean/client | Phạm vi | Lý do |
| --- | --- | --- |
| `catalogHttpClient` | Catalog | Token, base URL, timeout và pool của Catalog |
| `billingHttpClient` | Billing | TLS/auth/timeout riêng cho Billing |
| `shippingHttpClient` | Shipping | Rate limit, retry và connection quota riêng |
| `internalHttpClient` | Internal API | Proxy/DNS/trust policy của mạng nội bộ |

Mỗi client được tái sử dụng trong phạm vi policy của nó. Đừng ép tất cả hệ thống dùng chung một pool nếu việc chia sẻ làm mất khả năng cô lập sự cố hoặc ranh giới bảo mật.

## 5. Response body phải được đóng để connection quay về pool

Tái sử dụng client chỉ hữu ích khi response trước được xử lý đúng. Một response body còn mở có thể giữ connection ở trạng thái leased hoặc khiến transport không thể tái sử dụng socket theo cách mong muốn.

### 5.1. Ví dụ sai: nhận response rồi bỏ quên body

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    throw new IllegalStateException("Unexpected status");
}
// Stream chưa đọc hoặc đóng.
~~~

Ở ví dụ trên, response đã có `InputStream`, nhưng nhánh status lỗi ném exception mà không đóng stream. Điều này có thể giữ tài nguyên hoặc khiến exchange/connection không được giải phóng đúng lúc.

### 5.2. Ví dụ đúng: try-with-resources

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Chỉ đọc error body trong giới hạn cần thiết nếu thật sự cần.
        throw new IllegalStateException(
                "Unexpected HTTP status " + response.statusCode());
    }

    byte[] content = body.readNBytes(64 * 1024);
    process(content);
}
~~~

Ví dụ trên giới hạn dữ liệu đọc vào mảng ở 64 KiB; nếu body có thể lớn hơn, cần streaming sang file hoặc consumer với ngân sách byte/time rõ ràng. Đóng stream sớm có thể khiến connection bị loại thay vì reuse, nhưng vẫn tốt hơn giữ tài nguyên vô thời hạn.

Với response body dạng `String`/`byte[]` đã được thu thập hoàn chỉnh bởi BodyHandler, không có InputStream do caller sở hữu. Tuy nhiên, cần giới hạn kích thước dữ liệu ở tầng phù hợp để tránh buffer quá lớn.

### 5.3. Đóng body ở mọi nhánh

Dùng `try-with-resources` cho `Response`, `CloseableHttpResponse`, `InputStream` hoặc `Stream<String>` khi API yêu cầu. Trong reactive stack, tiêu thụ hoặc cancel publisher đúng lifecycle. Không chỉ đóng body ở nhánh thành công; nhánh HTTP 4xx/5xx, decode lỗi và cancellation cũng phải được kiểm tra.

## 6. JDK HttpClient: tạo một lần và dùng lại

`java.net.http.HttpClient` được thiết kế để gửi nhiều request và quản lý connection reuse. Tạo instance khi khởi tạo service thay vì tạo mới trong từng method.

### 6.1. Ví dụ tạo client dùng chung

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class CatalogTransport {
    private final HttpClient client;

    public CatalogTransport() {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }

    public HttpClient client() {
        return client;
    }
}
~~~

Đối tượng `CatalogTransport` được tạo ở application lifecycle và inject vào adapter. Các request khác nhau dùng cùng một `HttpClient`, nhờ đó implementation có thể quản lý kết nối và tái sử dụng tài nguyên.

Không tạo như sau:

~~~java
// Anti-pattern: tạo client mới cho từng request.
public String getItem(URI uri) throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    // ...
}
~~~

### 6.2. Dùng lại cho nhiều request

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public String fetch(HttpClient client, URI uri)
        throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .GET()
            .build();

    return client.send(
            request, HttpResponse.BodyHandlers.ofString())
            .body();
}
~~~

Method trên nhận client đã được tạo từ bên ngoài. Nó chỉ tạo request mới, không tạo transport mới và không đóng client dùng chung.

### 6.3. Java 21 và vòng đời HttpClient

Từ Java 21, `HttpClient` triển khai `AutoCloseable` và cung cấp các phương thức vòng đời như `shutdown()`, `awaitTermination(...)`, `shutdownNow()` và `close()`. Nếu ứng dụng sở hữu client, hãy đóng nó ở giai đoạn shutdown, sau khi ngừng nhận request mới và xử lý các response stream đang mở.

~~~java
HttpClient client = HttpClient.newBuilder().build();

// Application dùng client trong suốt vòng đời.
// Khi dừng service:
client.shutdown();
if (!client.awaitTermination(Duration.ofSeconds(10))) {
    client.shutdownNow();
}
~~~

Đoạn minh họa này dùng API Java 21. Với Java 17, `HttpClient` chưa có cùng lifecycle API `close()`; không áp dụng mã trên cho Java 17. Trong mọi phiên bản, không tạo và đóng client sau mỗi request nếu mục tiêu là tận dụng connection reuse.

## 7. Apache HttpClient 5: pool tường minh và giới hạn concurrency

Apache HttpClient 5 classic cung cấp `PoolingHttpClientConnectionManager` để quản lý connection theo route. Ứng dụng có thể đặt giới hạn tổng và giới hạn cho từng route, đồng thời quản lý TTL, idle cleanup và timeout theo policy.

### 7.1. Tạo một pool dùng chung

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(8))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

Đây là client classic dùng chung. Giới hạn `maxConnTotal=100` và `maxConnPerRoute=20` chỉ là số minh họa; không lấy các con số này làm mặc định production. Pool sizing phải dựa trên concurrency, latency, upstream quota và số route thực tế.

### 7.2. Sử dụng response handler để giải phóng response

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;

int status = client.execute(
        new HttpGet("https://catalog.partner.example/health"),
        response -> response.getCode());
~~~

Response handler giúp thư viện quản lý việc tiêu thụ/đóng response entity theo contract của API. Nếu dùng raw `CloseableHttpResponse` hoặc stream, caller phải đóng trong mọi nhánh.

### 7.3. Quan sát pool

~~~java
var stats = manager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `leased` | Kết nối đang được request sử dụng | Tăng cao kéo dài, response không được đóng |
| `available` | Kết nối nhàn rỗi có thể được xem xét reuse | Pool giữ nhiều socket không còn cần |
| `pending` | Request đang chờ lease connection | Pool saturation, timeout chờ connection |
| `max` | Giới hạn pool | Cần cân với concurrency và upstream quota |

Khi ứng dụng dừng, owner đóng `CloseableHttpClient`. Nếu manager được chia sẻ bởi nhiều client qua cấu hình shared, cần có một owner riêng đóng manager; không để một component đóng pool khi component khác vẫn sử dụng.

## 8. OkHttp: một OkHttpClient dùng chung

OkHttp khuyến nghị tái sử dụng `OkHttpClient` vì mỗi instance có connection pool và dispatcher riêng. `newBuilder()` có thể tạo client mới kế thừa các thành phần dùng chung khi cần một biến thể cấu hình tương thích, nhưng không nên tạo một client độc lập cho từng request.

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .writeTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

Gửi nhiều request qua cùng instance:

~~~java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://catalog.partner.example/health")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println(response.code());
    // Đọc body theo contract nếu cần.
}
~~~

Đóng `Response` là việc cần làm cho từng call. Không đóng/evict connection pool sau mỗi response; connection được quản lý để dùng lại. Khi ứng dụng dừng, xử lý resource do ứng dụng sở hữu như `Cache` hoặc custom executor theo lifecycle tương ứng. Không áp dụng một lệnh shutdown chung cho mọi instance nếu chúng chia sẻ tài nguyên với client khác.

### 8.1. Vì sao tạo client mới trong mỗi method lại gây hại?

Nếu mỗi method gọi `new OkHttpClient()`, mỗi client có pool và dispatcher độc lập. Kết quả là:

- Connection từ request A không sẵn sàng cho client B reuse.
- Có thể tạo thêm thread/executor resource.
- Metrics và quản lý lifecycle bị phân tán.
- Dễ bỏ quên cache hoặc cookie store và mở nhiều file handles.
- Khi đóng pool hoặc executor nhầm, các call khác có thể bị ảnh hưởng.

Tạo client mới chỉ hợp lý khi cần **một cấu hình transport thực sự khác biệt** và có owner/lifecycle riêng; không phải chỉ vì request URL khác nhau.

## 9. Spring RestClient và WebClient: tái sử dụng bean/client

Spring cung cấp API cấp cao, nhưng underlying request factory hoặc connector mới là nơi quyết định transport và pool.

### 9.1. RestClient dùng chung trong Spring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class CatalogClientConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

Spring Boot có thể cung cấp `RestClient.Builder` đã được auto-configure và có thể tùy biến. Tạo `RestClient` một lần thành bean rồi inject vào gateway/service. Không gọi `RestClient.builder().build()` trong mỗi method nghiệp vụ.

Nếu cần nhiều upstream, tạo các bean riêng với base URL, auth, timeout và request factory tương ứng. Không đặt token thay đổi theo user vào `defaultHeader` của singleton dùng nhiều identity.

### 9.2. WebClient dùng chung trong reactive service

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class CatalogWebClientConfiguration {

    @Bean
    WebClient catalogWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

`WebClient` là immutable sau khi build và có thể dùng lại cho nhiều request. Các lời gọi tạo request specification mới; connection pool thuộc connector bên dưới (ví dụ Reactor Netty) và thường được quản lý theo provider/lifecycle của connector.

### 9.3. Không tạo WebClient trong mỗi request

Anti-pattern:

~~~java
public Mono<Item> find(String sku) {
    WebClient client = WebClient.builder()
            .baseUrl("https://catalog.partner.example")
            .build();

    return client.get()
            .uri("/v1/items/{sku}", sku)
            .retrieve()
            .bodyToMono(Item.class);
}
~~~

Cách này tạo nhiều client và có thể tạo nhiều connection provider/pool. Nên inject bean:

~~~java
public final class CatalogGateway {
    private final WebClient client;

    public CatalogGateway(WebClient catalogWebClient) {
        this.client = catalogWebClient;
    }

    public Mono<Item> find(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(Item.class);
    }
}
~~~

### 9.4. Connection pool của connector

Nếu WebClient dùng Reactor Netty, có thể cấu hình `ConnectionProvider` riêng và gắn vào `ReactorClientHttpConnector`. Việc tạo provider riêng cần đi cùng lifecycle disposal; không tạo provider cho từng request.

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("catalog-pool")
        .maxConnections(100)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient reactorClient = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(8));

WebClient catalogClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(new ReactorClientHttpConnector(reactorClient))
        .build();
~~~

Đây là cấu hình minh họa cho Reactor Netty. Nếu dùng JDK HttpClient hoặc connector khác, các API và pool semantics sẽ khác. Khi owner của ứng dụng tạo `ConnectionProvider`, phải dispose nó trong lifecycle shutdown sau khi request đang hoạt động đã được xử lý theo chính sách.

## 10. Spring Cloud OpenFeign: proxy cũng nên được dùng lại

Spring Cloud OpenFeign tạo proxy bean từ interface `@FeignClient`. Các proxy này được Spring quản lý và thường được inject, dùng lại trong service.

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogFeignClient {

    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

Service chỉ inject proxy:

~~~java
@Service
public class CatalogService {
    private final CatalogFeignClient client;

    public CatalogService(CatalogFeignClient client) {
        this.client = client;
    }

    public ItemDto find(String sku) {
        return client.find(sku);
    }
}
~~~

Không tạo Feign proxy hoặc `Feign.builder()` thủ công mỗi lần gọi. Client configuration, transport, load balancer và pool cần được tạo ở application lifecycle. Nếu có nhiều upstream hoặc hai client cùng service ID nhưng policy khác nhau, dùng `contextId` và cấu hình tách biệt.

## 11. HTTP/1.1 và HTTP/2: reuse khác nhau thế nào?

### 11.1. HTTP/1.1 persistent connection

Trong HTTP/1.1, một connection persistent thường phục vụ các exchange tuần tự; không nên giả định mọi request trên cùng socket được xử lý song song. Connection pool có thể giữ nhiều socket tới cùng route để đáp ứng concurrency.

Nếu có 30 request đồng thời đến một upstream và mỗi connection chỉ xử lý một exchange tại một thời điểm, pool cần đủ connection hoặc request sẽ chờ. Khi body chưa đọc/đóng, connection có thể vẫn leased và không được cấp cho request khác.

### 11.2. HTTP/2 multiplexing

HTTP/2 hỗ trợ nhiều stream đồng thời trên một connection. Điều này giảm nhu cầu mở một socket riêng cho từng request, nhưng vẫn có giới hạn:

- `SETTINGS_MAX_CONCURRENT_STREAMS` của peer.
- Flow control ở connection và stream.
- Tài nguyên server, CPU, buffer và network.
- Connection health, TLS session và policy của client.
- Pool có thể mở thêm connection nếu stream capacity hoặc route policy yêu cầu.

**Một connection HTTP/2 không có nghĩa concurrency vô hạn.** Nếu server chỉ cho một số stream đồng thời, request có thể vẫn pending dù chỉ có một socket. Metrics cần đo cả stream/request concurrency nếu transport cung cấp.

### 11.3. Không thể ép HTTP/2 bằng cách chỉ đặt một con số

JDK HttpClient có thể chọn HTTP/2 khi hai bên hỗ trợ và negotiation cho phép; proxy/server và ALPN ảnh hưởng kết quả. Nếu server chỉ hỗ trợ HTTP/1.1, client có thể dùng HTTP/1.1. Cấu hình version là mong muốn/ưu tiên theo API, không thay thế kiểm tra protocol thực tế.

## 12. Chọn kích thước pool dựa trên concurrency

Tăng `maxConnections` không tự làm hệ thống nhanh hơn. Pool quá nhỏ khiến request chờ; pool quá lớn có thể đẩy quá nhiều request tới upstream, tăng socket/CPU và làm đối tác quá tải.

### 12.1. Ước lượng concurrency ban đầu

Một cách ước lượng thô dựa trên định luật Little:

\[
L \approx \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang in-flight.
- \(\lambda\): throughput (request/giây).
- \(W\): thời gian trung bình một request (giây).

Ví dụ upstream xử lý 120 request/giây và latency trung bình 250 ms:

\[
L \approx 120 \times 0.25 = 30
\]

Hệ thống cần khoảng 30 request in-flight trung bình để duy trì tải đó. Với HTTP/1.1, pool có thể cần xấp xỉ số connection đồng thời tương ứng cộng headroom; với HTTP/2, nhiều stream có thể dùng một connection. Đây chỉ là ước lượng ban đầu, không phải giá trị cấu hình cuối.

### 12.2. Các yếu tố cần đưa vào sizing

| Yếu tố | Tác động |
| --- | --- |
| Throughput | Request/giây càng cao, concurrency cần thiết có thể tăng |
| Latency | Response chậm làm request giữ connection lâu hơn |
| Burst | Lưu lượng tăng đột ngột có thể tạo hàng đợi |
| HTTP version | HTTP/1.1 và HTTP/2 có concurrency per connection khác nhau |
| Upstream quota | Giới hạn request/connection của đối tác |
| Body size | Upload/download lớn giữ connection và buffer lâu hơn |
| Retry | Một logical operation có thể tạo nhiều attempts |
| Số route | Pool tổng phải phục vụ nhiều host/proxy khác nhau |
| Timeout | Chờ quá lâu có thể giữ lease và làm pending tăng |

### 12.3. Không dùng pool để che nghẽn upstream

Nếu `pending` tăng, chỉ tăng pool có thể làm upstream nhận thêm nhiều request và tệ hơn. Trước khi tăng limit, kiểm tra:

- Response latency có tăng không?
- Response body có được đóng không?
- Có request bị treo hoặc streaming không giới hạn không?
- Có retry storm không?
- Upstream có rate/concurrency quota không?
- Có route nào chiếm phần lớn pool không?

Khi cần, dùng bulkhead/concurrency limiter, rate limiter, circuit breaker hoặc queue có giới hạn. Pool chỉ là một lớp quản lý kết nối, không thay thế kiểm soát tải nghiệp vụ.

## 13. Timeout liên quan đến connection reuse

Một HTTP client có thể có nhiều loại timeout khác nhau:

| Timeout | Bắt đầu khi nào? | Mục đích |
| --- | --- | --- |
| Pool acquire / connection request timeout | Khi request chờ connection từ pool | Giới hạn thời gian xếp hàng |
| Connect timeout | Khi thiết lập TCP/TLS connection mới | Tránh chờ kết nối vô hạn |
| Response/read timeout | Khi chờ response hoặc dữ liệu đọc theo semantics transport | Tránh chờ dữ liệu quá lâu |
| Write timeout | Khi gửi request body theo transport hỗ trợ | Giới hạn thời gian ghi |
| Call/request timeout | Tổng thời gian một call/request theo client | Giới hạn một lần gọi |
| Logical deadline | Toàn bộ nghiệp vụ gồm retries/backoff/đối soát | Giữ tổng thời gian trong SLO |

Nếu connection đã được reuse, có thể không cần tạo TCP/TLS mới; connect timeout không giới hạn thời gian chờ pool. Nếu pool đầy, request có thể timeout khi acquire dù server vẫn khỏe.

Đừng chỉ đặt connect timeout rồi nghĩ mọi request đều có deadline. Hãy đặt response/read timeout, pool acquire timeout (nếu transport hỗ trợ) và deadline tổng ở tầng điều phối.

## 14. Retry, idempotency và connection reuse

Retry có thể tạo thêm request exchange. Nó cần được thiết kế dựa trên **tính an toàn của thao tác**, không chỉ dựa vào lỗi socket.

| Tình huống | Có nên retry? | Lưu ý |
| --- | --- | --- |
| GET bị connection reset | Có thể | Có deadline, giới hạn attempts |
| GET trả 503 | Có thể theo contract | Backoff, jitter, Retry-After |
| POST timeout sau khi gửi body | Không retry mù | Server có thể đã commit |
| POST có idempotency key được hỗ trợ | Có thể theo contract | Giữ cùng key cho cùng logical operation |
| HTTP 400/422 | Thường không | Cần sửa input/hợp đồng |
| HTTP 401 | Không retry vô hạn | Refresh credential theo flow có giới hạn |
| Body stream không thể replay | Không tự gửi lại | Cần body source có thể phát lại hoặc dừng |
| Pool acquire timeout | Có thể là quá tải nội bộ | Tìm nguyên nhân pending/leased trước khi retry |

Tái sử dụng client không làm retry tự an toàn. Một request gửi lại trên connection mới vẫn có thể tạo side effect trùng. Nếu kết quả phía server chưa xác định, dùng idempotency key hoặc API tra cứu operation trước khi thử lại.

## 15. DNS, route và thay đổi địa chỉ upstream

Connection reuse làm giảm số lần phân giải DNS vì request có thể dùng connection đã mở. Đây là lợi ích hiệu năng, nhưng cũng có trade-off khi backend hoặc DNS record thay đổi.

Ví dụ DNS của upstream chuyển từ IP A sang IP B, trong khi client vẫn giữ connection TCP mở tới A. Các request dùng lại connection đó có thể tiếp tục tới A cho đến khi connection đóng hoặc policy của pool loại nó.

Cần phân biệt:

- DNS TTL/caching của resolver.
- Connection TTL của pool.
- HTTP keep-alive duration.
- Idle timeout và stale validation.
- Service discovery/load balancer cập nhật instances.

Connection TTL không phải DNS TTL. Nếu yêu cầu failover nhanh, cần phối hợp policy DNS/discovery, connection lifetime và health checks. Không tạo client mới cho mỗi request chỉ để hy vọng DNS được refresh; đó là cách tốn tài nguyên và không bảo đảm semantics resolver.

## 16. Security và isolation khi tái sử dụng

Dùng client chung giúp pool reuse, nhưng cần tách dữ liệu nhạy cảm:

### 16.1. Credential theo upstream

Không tạo interceptor toàn cục thêm một bearer token cho mọi host nếu ứng dụng gọi nhiều đối tác. Token phải gắn đúng audience, origin và quyền. Khi client được tái sử dụng, token provider có thể lấy token mới theo request; không giữ token hết hạn trong một header default bất biến.

### 16.2. CookieJar và cache

Cookie jar có thể giữ session state. Không dùng một jar chung giữa nhiều user/tenant nếu cookie có thể bị gửi nhầm. HTTP cache cũng cần phân tách dữ liệu theo chính sách; không giả định `Cache-Control: private` tự tạo cách ly giữa các account trong cùng một process.

### 16.3. TLS và proxy

Một client/pool gắn với TLS context, proxy và route policy nhất định. Nếu hai upstream cần mTLS identity khác nhau hoặc proxy khác nhau, hãy tạo client/transport riêng. Không tái sử dụng pool giữa các chính sách bảo mật không tương thích.

### 16.4. Không log bí mật trong request/response

Log method, dependency, route template, status và latency. Tránh log Authorization, Cookie, query token, body nhạy cảm hoặc URL đầy đủ có PII. Reuse client không nên đồng nghĩa dùng một interceptor logging toàn cục ghi mọi request.

## 17. Quản lý lifecycle và shutdown

Tạo client một lần chỉ là nửa công việc. Ứng dụng cần đóng đúng tài nguyên ở đúng thời điểm.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Gate as Request admission
    participant Client as HTTP client
    participant Pool as Connection pool
    App->>Gate: Stop accepting new work
    Gate-->>App: No new logical calls
    App->>Client: Wait for in-flight calls
    Client->>Pool: Complete or release exchanges
    App->>Client: Cancel remaining calls by deadline
    App->>Client: Close/shutdown (owner only)
    Client->>Pool: Release sockets and resources
    App-->>App: Shutdown complete / report timeout
~~~

### 17.1. Ai là owner?

| Tài nguyên | Owner điển hình | Hành động khi shutdown |
| --- | --- | --- |
| Spring `RestClient` | Spring bean/application context | Dừng request mới; đóng transport nếu bean sở hữu resource closeable |
| Spring `WebClient` | Application bean + connector/provider | Dispose provider/connector do ứng dụng tạo |
| Apache `CloseableHttpClient` | Application bean hoặc factory | Close client; đóng manager nếu client sở hữu |
| JDK `HttpClient` Java 21 | Application bean | `shutdown`, `awaitTermination`, fallback theo deadline |
| OkHttp client | Application singleton | Đóng cache/custom executor do app sở hữu; xử lý calls còn hoạt động |
| Response body | Method/callback nhận response | Consume hoặc close/cancel ở mọi nhánh |
| Custom scheduler/executor | Thành phần tạo nó | Shutdown riêng, theo thứ tự lifecycle |

Không đóng resource mà component khác sở hữu. Với connection manager được chia sẻ giữa nhiều client, chỉ owner chung được đóng manager. Với Spring Boot auto-configuration, xác định rõ bean nào tạo transport và framework nào quản lý shutdown.

### 17.2. Graceful shutdown theo deadline

Một quy trình hợp lý:

1. Đánh dấu service không nhận request mới.
2. Chờ logical operations đang chạy trong một khoảng thời gian giới hạn.
3. Đóng response streams đang được sở hữu hoặc cancel các call còn lại theo deadline.
4. Đóng client/pool/provider do ứng dụng sở hữu.
5. Dừng scheduler/executor do ứng dụng tạo.
6. Ghi nhận số call chưa kết thúc và lý do shutdown quá hạn.

Không gọi `close()` blocking trên event-loop thread nếu hành động đó có thể chặn việc hoàn tất những response đang cần chính event loop xử lý.

## 18. Quan sát: đo reuse và pool saturation

Chỉ đo tổng HTTP latency không đủ để biết client có tận dụng pool tốt không. Nên theo dõi các chỉ số:

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| Request count | Logical calls hoặc network exchanges | Có retry/redirect làm tăng attempts không? |
| Connection create count | Số connection mới | Có handshake churn bất thường không? |
| Connection reuse rate | Tỷ lệ exchange dùng connection cũ nếu transport cung cấp | Pool có mang lại lợi ích không? |
| Leased/active | Kết nối đang được dùng | Có response chưa đóng hoặc request treo không? |
| Available/idle | Kết nối sẵn sàng reuse | Có quá nhiều socket nhàn rỗi không? |
| Pending/acquire wait | Request chờ lease | Pool có bị cạn không? |
| Connect/TLS latency | Chi phí tạo connection mới | DNS/proxy/TLS có chậm không? |
| Response latency | Thời gian nhận/đọc response | Upstream có chậm không? |
| Timeout/cancel count | Lời gọi bị dừng | Deadline hay hạ tầng gây ra? |
| Retry attempts | Số lần thử lại | Có retry storm hoặc side effect risk không? |

Không phải mọi HTTP client đều công khai một metric connection reuse giống nhau. Apache pool cung cấp leased/available/pending/max; các transport khác có thể cần EventListener, metrics hooks, JFR hoặc proxy telemetry. Nêu rõ phạm vi của metric, đừng tự gọi mọi request count là connection count.

### 18.1. Phân biệt logical call và network exchange

Một logical call có thể tạo nhiều exchange do:

- Redirect.
- Authentication challenge.
- Retry/recovery khi connection lỗi.
- Conditional cache validation (nếu có cache).

Ngược lại, một response có thể được trả hoàn toàn từ cache mà không có network exchange mới. Metrics cần đặt tên rõ: `logical_operations_total`, `http_exchanges_total`, `connection_created_total`, không gộp chúng thành một số request duy nhất.

### 18.2. Structured log an toàn

~~~json
{
  "dependency": "catalog-provider",
  "operation": "findItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 200,
  "elapsedMillis": 84,
  "connectionReused": true,
  "attempt": 1,
  "failureKind": null
}
~~~

Đây là ví dụ metadata; trường `connectionReused` chỉ ghi khi transport thực sự cung cấp tín hiệu đáng tin cậy. Không tự suy ra từ việc dùng singleton client. Không ghi token, cookie, raw query, customer ID hoặc response body.

## 19. Kiểm thử để chứng minh client và connection được tái sử dụng

Một unit test mock `HttpClient` hoặc `WebClient` không chứng minh connection TCP thực sự được reuse. Cần kiểm thử ở nhiều tầng.

### 19.1. Các test quan trọng

| Test | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| Client singleton | Gọi gateway nhiều lần và xác minh cùng bean/client được inject | Không tạo client mới theo request |
| HTTP/1.1 keep-alive | Gửi nhiều request đến test server giữ connection | Có thể quan sát cùng socket/connection phục vụ nhiều request |
| `Connection: close` | Server đóng connection sau response | Request sau mở connection mới |
| Response body chưa đóng | Giữ response stream rồi gửi thêm request | Quan sát leased/pending hoặc không reuse như mong đợi |
| Response body đóng | Đọc hết/close rồi gửi tiếp | Connection có cơ hội quay về pool |
| Pool limit | Đặt pool nhỏ và tạo concurrency cao | Pending/acquire wait tăng có thể quan sát |
| Slow upstream | Server trì hoãn response | Đo pool occupancy và timeout |
| Idle server close | Server đóng connection sau idle period | Client xử lý stale/reconnect có kiểm soát |
| HTTP/2 multiplexing | Test server hỗ trợ HTTP/2 và nhiều calls đồng thời | Nhiều stream có thể dùng chung connection |
| Shutdown | Dừng app khi còn calls/streams | Graceful deadline và cleanup đúng owner |
| Nhiều upstream | Hai fake servers với auth khác nhau | Không trộn credential hoặc pool policy |
| Retry | Server nhận request rồi ngắt response | Idempotency bảo vệ side effect |

### 19.2. Kiểm tra số connection, không chỉ status

Với MockWebServer, WireMock hoặc HTTP server test, hãy quan sát số socket accepted/connection ID nếu công cụ hỗ trợ. Gửi nhiều request tuần tự qua cùng client, đảm bảo response body được consume/close và server cho phép keep-alive. Sau đó so sánh với một client mới cho mỗi request.

Không kết luận reuse chỉ từ việc tất cả request trả 200. Một server có thể đóng socket sau mỗi response mà vẫn trả 200; một proxy có thể terminate connection; HTTP/2 có thể multiplex nên số socket và số request không tương ứng một-một.

### 19.3. Benchmark công bằng

So sánh hai phương án trong cùng điều kiện:

- Cùng upstream, TLS, payload và số request.
- Cùng concurrency và thời gian warm-up.
- Cùng timeout, retry và HTTP version.
- Cùng cách tiêu thụ response body.
- Ghi p50/p95/p99 latency, throughput, CPU, heap, số connection và handshake.

Đừng chỉ chạy một lần rồi kết luận. Kết quả phụ thuộc JVM warmup, TLS session resumption, DNS cache, server load và network. Tách số liệu cold-start với steady-state.

## 20. Anti-patterns và cách sửa

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Tạo `HttpClient` trong mỗi method | Không dùng chung transport/pool | Inject client singleton theo policy |
| Tạo `CloseableHttpClient` mỗi request | Tạo nhiều pool và tài nguyên | Quản lý một client/pool trong application lifecycle |
| Tạo `OkHttpClient` trong mỗi call | Pool/dispatcher phân tán | Dùng một instance dùng chung |
| Tạo `WebClient.builder().build()` trong mỗi service method | Nhiều connector/provider/pool | Đăng ký WebClient bean |
| Tạo `RestClient` cho mỗi request | Lặp cấu hình và có thể tạo request factory/transport mới | Tạo bean theo upstream |
| Tạo Feign proxy thủ công mỗi call | Mất lifecycle/config consistency | Inject proxy Spring-managed |
| Không đóng response body | Giữ connection/resource | Consume hoặc close trong mọi nhánh |
| Đóng client sau mỗi request | Phá reuse và có thể ảnh hưởng calls khác | Chỉ owner lifecycle đóng khi shutdown |
| Một pool chung cho credential/TLS khác nhau | Rủi ro bảo mật/cấu hình và cô lập kém | Tách client theo policy tương thích |
| Tăng pool vô hạn khi pending cao | Đẩy upstream quá tải | Đo latency/quota, giới hạn concurrency |
| Retry mọi IOException | Duplicate side effects hoặc retry storm | Policy theo idempotency, deadline và loại lỗi |
| Coi connect timeout là pool acquire timeout | Request vẫn có thể chờ slot | Cấu hình timeout chờ pool riêng |
| Dùng collectList() với stream vô hạn | Bộ nhớ tăng hoặc không hoàn tất | Xử lý Flux incrementally, giới hạn |
| Coi singleton client bảo đảm một socket | Hiểu sai pooling/protocol | Đo connection reuse thật |
| Dùng TCP keepalive thay HTTP pool policy | Không giải quyết stale/TTL/idle reuse | Cấu hình đúng tầng và xử lý I/O errors |

## 21. Tình huống thực hành: tối ưu service gọi ba upstream

Một ứng dụng tích hợp đơn hàng gọi:

- Catalog: 120 request/giây, latency trung bình 250 ms.
- Billing: 20 request/giây, latency trung bình 400 ms.
- Shipping: 40 request/giây, latency trung bình 150 ms.
- Billing yêu cầu token audience riêng và có quota thấp.
- Shipping có thể trả `202 Accepted` và stream trạng thái qua SSE.
- Các upstream có timeout/keep-alive policy khác nhau.

Nhiệm vụ:

1. Tạo một HTTP client dùng chung cho Catalog, Billing và Shipping theo ba policy riêng.
2. Không tạo client/connection pool mới cho từng request; inject bean hoặc proxy vào gateway.
3. Ước lượng concurrency bằng Little's Law: Catalog khoảng 30 in-flight, Billing khoảng 8, Shipping khoảng 6 ở mức latency trung bình đã cho. Bổ sung headroom dựa trên burst và percentile latency.
4. Đặt giới hạn pool/concurrency theo quota upstream; không dùng số 30/8/6 làm cấu hình cuối nếu chưa test.
5. Đảm bảo response body được consume/close và SSE có timeout/cancel/lifecycle rõ.
6. Cấu hình connect, response, pool acquire và logical deadline riêng.
7. Gắn Billing token chỉ cho Billing; không chia cookie/cache state giữa tenant.
8. Theo dõi connection created/reused, leased/available/pending, acquire wait, timeout, retries và p95/p99 latency.
9. Dùng test server để xác nhận connection reuse khi server giữ HTTP/1.1 persistent, và reconnect khi server đóng idle.
10. Mô phỏng POST Billing bị mất response sau khi server đã commit; dùng idempotency key/đối soát để tránh hóa đơn trùng.
11. Đóng client/pool/provider đúng owner trong shutdown; ghi nhận những calls chưa kết thúc khi quá deadline.

**Tiêu chí đạt:** cùng một client/pool được tái sử dụng trong phạm vi cấu hình phù hợp, giảm connection churn, pool không bị rò response, upstream không bị quá tải, credential được cách ly và hệ thống dừng đúng lifecycle.

## 22. Checklist review trước production

1. Client được tạo ở application lifecycle hay bị tạo lại trong từng request?
2. Mỗi upstream/policy có client riêng khi cần cách ly auth, TLS, proxy, timeout hoặc pool không?
3. Có tái sử dụng connection pool và HTTP/2 streams khi transport hỗ trợ không?
4. Response body có được đọc/đóng ở mọi nhánh thành công, lỗi, timeout và cancellation không?
5. Pool có giới hạn tổng/per-route và pending acquire timeout phù hợp không?
6. Sizing có dựa trên throughput, latency, burst, HTTP version và upstream quota không?
7. Có tách connect timeout, pool acquire timeout, response/read timeout và logical deadline không?
8. Retry có xét idempotency, body replayability, Retry-After và deadline không?
9. DNS/connection TTL/keep-alive/idle policy có phù hợp hạ tầng upstream không?
10. Cookie/cache/Authorization có được cách ly theo user, tenant và origin không?
11. Có quan sát leased/available/pending, connection creation/reuse và latency không?
12. Client, pool, provider, executor, cache và response body có owner rõ không?
13. Shutdown có ngừng request mới, xử lý calls đang chạy và giải phóng tài nguyên đúng thứ tự không?
14. Test có quan sát connection ID/socket và body cleanup, thay vì chỉ assert HTTP 200 không?
15. Benchmark có warm-up và đo p50/p95/p99, throughput, CPU và số handshake không?

## 23. Tài liệu tham khảo

- [JDK HttpClient — Java API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client lifecycle, send/sendAsync và HTTP version.
- [Apache HttpClient 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pooling, lease, TTL, idle eviction và route limits.
- [OkHttp — Project documentation](https://square.github.io/okhttp/): khuyến nghị tái sử dụng client, connection pool và response lifecycle.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, WebClient và cấu hình request factory/connector.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response và lifecycle.
- [Reactor Netty — HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection provider, pool, timeout và metrics.
- [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): Feign client configuration và transport integration.

## 24. Ghi nhớ

1. **HTTP client và connection là hai cấp tài nguyên khác nhau.** Một client có thể quản lý nhiều connection; một connection có thể phục vụ nhiều exchange.
2. **Tạo client một lần theo vòng đời ứng dụng/upstream** giúp tận dụng pool, dispatcher và cấu hình; tạo client mỗi request làm tăng connection churn và tài nguyên.
3. **Client dùng chung không có nghĩa dùng chung mọi state.** Token, cookie, tenant, request ID và idempotency key phải có scope phù hợp.
4. **Response body phải được consume hoặc close.** Bỏ quên body có thể giữ lease và làm pool cạn dù max connections lớn.
5. **HTTP/1.1 và HTTP/2 có cách concurrency khác nhau.** Một HTTP/2 connection có thể multiplex nhiều streams, nhưng vẫn chịu flow control và giới hạn peer.
6. **Pool sizing dựa trên throughput, latency, burst và quota.** Tăng pool không tự giải quyết upstream chậm hoặc retry storm.
7. **Timeout và retry là các policy riêng.** Pool acquire, connect, response và logical deadline không thay thế nhau; retry POST cần idempotency/đối soát.
8. **DNS, keep-alive và connection TTL là các khái niệm khác nhau.** Reuse có thể tiếp tục tới backend cũ cho đến khi connection được thay thế.
9. **Mỗi tài nguyên cần owner và shutdown rõ ràng.** Đóng client/pool/provider ở application shutdown, không sau từng request.
10. **Đo lường connection reuse thật.** Status 200 không chứng minh socket đã được dùng lại; hãy quan sát connection, pool stats, latency và test network thực.

Tái sử dụng HTTP client và connection đúng phạm vi giúp ứng dụng giảm chi phí thiết lập kết nối, ổn định latency và kiểm soát tài nguyên khi tải tăng. Khi kết hợp với response lifecycle, timeout, retry, security isolation và observability, connection pooling trở thành một phần nền tảng của HTTP client tin cậy cho hệ thống tích hợp dịch vụ.

