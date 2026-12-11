# Tái sử dụng client, builder và tài nguyên mạng theo vòng đời ứng dụng trong Spring WebClient

## 1. Vì sao vòng đời WebClient ảnh hưởng trực tiếp đến độ tin cậy?

Một dịch vụ tích hợp HTTP thường gửi nhiều request tới cùng upstream trong thời gian dài. Mỗi request có thể cần DNS, TCP connect, TLS handshake, truyền headers và body, nhận response, giải mã JSON rồi trả kết quả. Nếu ứng dụng khởi tạo bộ HTTP client và tài nguyên mạng riêng cho từng lần gọi, chi phí tạo/đóng kết nối, event-loop threads và quản lý socket có thể lớn hơn thời gian xử lý nghiệp vụ.

Ngược lại, nếu tái sử dụng client nhưng đóng connection pool quá sớm, các request đang chạy sẽ thất bại. Nếu thay đổi một builder đang dùng chung trong thời điểm runtime, client được xây về sau có thể mang sai base URL, token, filters hoặc cấu hình timeout. Nếu dùng client đúng nhưng không tiêu thụ response body, tài nguyên kết nối vẫn có thể bị giữ lại.

Bài học thuộc chương **Spring WebClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu module là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: quản lý URI, header, phương thức, response, xác thực, timeout, retry, connection reuse, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Bài này đi sâu vào câu hỏi: **đối tượng nào cần sống theo request, đối tượng nào sống theo service, và ai chịu trách nhiệm đóng tài nguyên?**

Sau bài học, bạn sẽ có thể:

- Phân biệt `WebClient`, `WebClient.Builder`, `ClientHttpConnector`, Reactor Netty `HttpClient`, `ConnectionProvider` và `LoopResources`.
- Tái sử dụng một `WebClient` đã build an toàn giữa nhiều request hoặc subscriber.
- Dùng builder do Spring Boot cung cấp, `clone()` và `mutate()` mà không làm lẫn cấu hình.
- Phân biệt tài nguyên Reactor Netty **global** với tài nguyên **do ApplicationContext sở hữu**.
- Cấu hình pool, thời gian chờ acquire và timeout có chủ đích; tránh hiểu pool size là giới hạn mọi request.
- Đảm bảo response body/cancellation và reactive pipeline không gây rò tài nguyên.
- Viết kiểm thử kiểm chứng reuse, overload, shutdown và restart.

**Ngữ cảnh phiên bản:** các ví dụ hướng đến Java 17, Spring Framework 6.1/6.2, Spring Boot 3.x, Reactor Netty 1.1/1.2; các API cụ thể và giá trị mặc định có thể thay đổi ở những phiên bản mới hơn. Các đoạn code tập trung vào nguyên tắc, và cần đối chiếu dependencies thực tế trước khi đưa vào production.

## 2. Mô hình sở hữu: sáu lớp không được đánh đồng

| Thành phần | Vai trò | Phạm vi vòng đời được khuyến nghị |
|---|---|---|
| `WebClient.Builder` | Đối tượng **có trạng thái** để lắp cấu hình; có thể thay đổi base URL, headers, filters, connector, codecs | Khởi tạo/cấu hình tại startup; không sửa từ nhiều thread khi đang build |
| `WebClient` | Client đã build, fluent API và cấu hình **immutable** | Bean singleton hoặc instance dùng chung cho một upstream/policy |
| `ClientHttpConnector` | Adapter đưa request reactive sang HTTP transport cụ thể | Dùng lại cùng client và tài nguyên transport mà nó tham chiếu |
| Reactor Netty `HttpClient` | Cấu hình transport: connect, TLS, response timeout, proxy, wiretap... | Cấu hình một lần; chia sẻ `ConnectionProvider` và event loops |
| `ConnectionProvider` | Pool/acquire/release các connection vật lý theo địa chỉ và protocol | Global hoặc ApplicationContext; không tạo theo request |
| `LoopResources` | Event-loop threads xử lý non-blocking I/O | Tài nguyên số lượng tương đối ổn định, dùng chung, đóng khi ứng dụng dừng |

Một số thành phần có thể được cung cấp bởi thư viện HTTP khác (Jetty reactive client, Apache hoặc JDK connector), nên các chi tiết `ConnectionProvider`/`LoopResources` phía dưới **áp dụng cho Reactor Netty**, không phải mọi `ClientHttpConnector`.

**Tách ba loại “dùng chung”:**

1. **Dùng chung `WebClient`:** nhiều service method sử dụng cùng cấu hình HTTP.
2. **Dùng chung connection pool:** nhiều WebClient có thể dùng chung connection provider/transport resources, dù base URL khác nhau.
3. **Dùng chung event loops:** nhiều HTTP exchange sử dụng cùng nhóm I/O threads thay vì tạo thread cho mỗi request.

Các khái niệm này liên quan nhưng không tương đương. Hai WebClient khác nhau vẫn có thể dùng chung pool; một WebClient được tạo mới cũng có thể sử dụng global resources, nên không phải mỗi `WebClient.create()` đều nhất thiết tạo một pool độc lập. Tuy vậy, tạo client mới theo mỗi request vẫn làm khó quản lý cấu hình, filter, telemetry và vòng đời; hãy ưu tiên reuse.

## 3. Vòng đời từ startup đến shutdown

```mermaid
flowchart TD
    A["ApplicationContext khởi tạo"] --> B["Tạo builder, config, connector"]
    B --> C["Tạo hoặc tham gia tài nguyên mạng dùng chung"]
    C --> D["Build WebClient bean"]
    D --> E["Nhiều request xây Mono/Flux"]
    E --> F{"Publisher được subscribe?"}
    F -->|Chưa| G["Chưa bắt đầu HTTP exchange"]
    F -->|Rồi| H["Acquire connection / tạo stream HTTP/2"]
    H --> I["Gửi request / nhận response"]
    I --> J["Decode, consume hoặc release body"]
    J --> K["Connection đủ điều kiện được tái sử dụng"]
    K --> E
    E --> L["Application bắt đầu shutdown"]
    L --> M["Ngừng nhận việc mới, chờ/hủy inflight theo policy"]
    M --> N["ApplicationContext đóng resources do nó sở hữu"]
    N --> O["Connection và event loops được giải phóng"]
```

Sơ đồ thể hiện đường đi phổ biến. Thực tế sẽ có DNS, proxy, TLS, timeout, retry, redirect, HTTP/2 multiplexing và cache tùy cấu hình transport.

### 3.1. Reactive publisher thường “cold”

`WebClient` trả `Mono` hoặc `Flux` đại diện cho công việc sẽ diễn ra **khi có subscription**. Chỉ tạo một pipeline không tự gửi request:

```java
Mono<BookDto> notExecutedYet = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

// Trong WebFlux, framework thường subscribe publisher mà controller trả về.
// Nếu không ai subscribe, thông thường sẽ không có HTTP exchange.
```

Hai subscription độc lập lên một cold publisher có thể tạo **hai lần HTTP call**. Đừng dùng cùng biến Mono rồi subscribe hai lần và kỳ vọng cùng một response. Nếu cố ý dùng `cache()` để chia sẻ kết quả, phải cân nhắc TTL, invalidation, lỗi được cache và tiêu thụ bộ nhớ; đây là cơ chế cache dữ liệu, không phải connection pooling.

### 3.2. Mỗi request tạo RequestSpec, không tạo WebClient mới

Đây là mẫu đúng:

```java
@Service
public class CatalogGateway {
    private final WebClient catalogClient;

    public CatalogGateway(WebClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    public Mono<BookDto> findById(String id) {
        return catalogClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .bodyToMono(BookDto.class);
    }
}
```

`WebClient` có thể dùng chung, còn các request spec được tạo theo từng request. URI variables, per-call headers và body được gắn trong pipeline của request tương ứng. Đừng lưu một `RequestHeadersSpec` có thể thay đổi rồi chia sẻ rộng như một reusable WebClient.

## 4. Cấu hình cơ bản bằng Spring Boot: inject builder, build một lần

Trong Spring Boot, `WebClient.Builder` thường được auto-configure với codecs, connector, observation và tài nguyên HTTP phù hợp theo classpath và cấu hình Boot. Spring Boot cung cấp builder với **prototype scope**, giúp điểm tiêm nhận builder có thể tùy biến riêng; không nên bỏ qua cấu hình này bằng `WebClient.create()` nếu muốn thừa hưởng chính sách HTTP đã chuẩn hóa của ứng dụng.

Ví dụ:

```java
@Configuration(proxyBeanMethods = false)
public class CatalogClientConfig {

    @Bean
    WebClient catalogWebClient(WebClient.Builder builder) {
        return builder
            .baseUrl("https://catalog.example")
            .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

Trong controller/service, inject **`WebClient` đã build** thay vì gọi `WebClient.builder()` trong từng method:

```java
@Service
public class BookService {
    private final WebClient catalogWebClient;

    public BookService(
            @Qualifier("catalogWebClient") WebClient catalogWebClient) {
        this.catalogWebClient = catalogWebClient;
    }

    public Mono<BookDto> load(String bookId) {
        return catalogWebClient.get()
            .uri("/api/books/{id}", bookId)
            .retrieve()
            .bodyToMono(BookDto.class);
    }
}
```

**Lưu ý DI:** nếu ứng dụng có nhiều `WebClient` beans, sử dụng `@Qualifier` hoặc tên bean nhất quán để tránh inject nhầm upstream. Trong Spring Boot, customization chung có thể đặt ở `WebClientCustomizer`; customization riêng cho từng upstream nên đặt tại bean tạo client tương ứng.

### 4.1. Vì sao không tạo client mới trong mỗi lần gọi?

**Không khuyến nghị:**

```java
public Mono<BookDto> load(String bookId) {
    return WebClient.builder()
        .baseUrl("https://catalog.example")
        .build()
        .get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .bodyToMono(BookDto.class);
}
```

Cách này phải lắp lại cấu hình mỗi lần: dễ bỏ sót auth filter, timeout, tracing, codec và base URL. Nó không nhất thiết tạo socket ngay hoặc mở pool mới nếu connector tham gia global Reactor Netty resources, nhưng vẫn gây allocation và làm quản lý lifecycle khó hơn. Tương tự, **không** dựng riêng `ConnectionProvider` hay `LoopResources` theo mỗi call.

### 4.2. WebClient.create() có dùng được không?

Có. `WebClient.create()` là một API hợp lệ để tạo client trong ứng dụng không có Spring Boot hoặc trường hợp cần cấu hình độc lập. Nhưng với Spring Boot, tạo trực tiếp có thể **bỏ qua các `WebClientCustomizer` và cấu hình builder do Boot cung cấp**, vì vậy cần kiểm tra codec, connector, SSL, observability và filter nếu dùng cách này.

Không nên diễn giải “WebClient.create() là sai” thành quy tắc tuyệt đối; điểm quan trọng là **nguồn cấu hình và vòng đời tài nguyên phải có chủ sở hữu rõ ràng**.

## 5. WebClient immutable, Builder mutable: clone() và mutate()

### 5.1. Sau build, WebClient không đổi cấu hình nội tại

Một `WebClient` đã build là immutable theo Spring Framework. Nhiều thread có thể dùng cùng instance để tạo request. Các giá trị thay đổi theo lời gọi như tenant, correlation ID và access token nên đặt trên **request spec riêng**, không thay đổi toàn bộ client hoặc builder trong lúc chạy.

`WebClient.Builder` lại có trạng thái: phương thức như `baseUrl(...)`, `defaultHeader(...)` hoặc `filter(...)` chỉnh cấu hình của builder đó. Nếu dùng một builder mutable chung và thay đổi nó liên tục, các client được build ở thời điểm khác nhau có thể nhận cấu hình ngoài ý muốn.

### 5.2. Dùng builder.clone() cho cấu hình nhiều upstream

```java
WebClient.Builder commonBuilder = WebClient.builder()
    .defaultHeader(
        HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE);

WebClient catalog = commonBuilder.clone()
    .baseUrl("https://catalog.example")
    .build();

WebClient billing = commonBuilder.clone()
    .baseUrl("https://billing.example")
    .build();
```

Mỗi nhánh clone cho phép tùy biến builder mà không làm thay đổi builder gốc. Trong Spring Boot, nên clone từ **builder đã được Boot cấu hình** thay vì tạo một builder gốc mới nếu cần dùng chung observation, codec và connector.

Đây là **copy cấu hình builder**, không có nghĩa tự tạo bản sao độc lập của pool/event loops. Chúng có thể tiếp tục chia sẻ underlying transport resources.

### 5.3. Dùng WebClient.mutate() để tạo client biến thể

```java
WebClient catalog = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

WebClient catalogForBatch = catalog.mutate()
    .defaultHeader("X-Caller", "batch-worker")
    .build();
```

`mutate()` bắt đầu từ cấu hình client đã build, rồi trả về một builder để tạo client mới. Client gốc không bị thay đổi. Nếu connector/pool không bị thay thế, biến thể thường dùng chung thành phần transport của client gốc.

**Không** lặp lại những filter đã tồn tại:

```java
// Nếu authFilter đã nằm trong catalog, thao tác này có thể thêm lần thứ hai:
WebClient duplicateAuth = catalog.mutate()
    .filter(authFilter)
    .build();
```

Filter trùng lặp có thể gửi header hai lần, ghi log hai lần hoặc làm tăng số trace span. Hãy kiểm tra filter chain khi dùng `clone()`/`mutate()`.

### 5.4. Headers thay đổi theo request, không theo singleton client

```java
public Mono<BookDto> load(String bookId, String accessToken) {
    return catalog.get()
        .uri("/api/books/{id}", bookId)
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(BookDto.class);
}
```

Đây là ví dụ minh họa; production nên cấp token qua service/token provider hoặc filter phù hợp, không để plain token đi qua nhiều API nội bộ không cần thiết. Không log token hoặc lưu access token của một người dùng làm default header trong singleton `WebClient` dùng cho nhiều tenant.

## 6. Reactor Netty global resources: lựa chọn mặc định

Khi dùng Reactor Netty, `HttpClient.create()` thường tham gia tài nguyên dùng chung trong `reactor.netty.http.HttpResources`: event-loop threads và connection pool. Spring Framework khuyến nghị chia sẻ số lượng tương đối cố định các tài nguyên I/O này thay vì tạo lại theo mỗi request.

### 6.1. Khi tiến trình sống cùng toàn bộ ứng dụng

Nếu ứng dụng chạy trong một JVM tiến trình riêng và kết thúc cùng JVM, global resources thường được giải phóng khi tiến trình thoát. Với trường hợp này, đa phần không cần tự `dispose` global resources cho từng WebClient.

Tuy nhiên, **không được gọi**:

```java
// KHÔNG gọi khi đóng một WebClient hay sau mỗi request:
// HttpResources.disposeLoopsAndConnections();
```

trong khi còn những client khác sử dụng global resources. Đóng global resources làm ảnh hưởng **tất cả** các client đang dùng chúng, kể cả những HTTP exchange vẫn hoạt động.

### 6.2. WAR, context được restart trong cùng JVM

Khi một Spring `ApplicationContext` có thể dừng và khởi động lại nhưng JVM vẫn sống (ví dụ WAR deploy/redeploy, test tạo nhiều context), global event loops và connections có thể tồn tại quá vòng đời context nếu không có lifecycle owner.

Có thể đăng ký `ReactorResourceFactory` được Spring quản lý:

```java
@Configuration(proxyBeanMethods = false)
class ReactorGlobalResourceConfig {

    @Bean
    ReactorResourceFactory reactorResourceFactory() {
        // useGlobalResources mặc định true.
        return new ReactorResourceFactory();
    }
}
```

Với Spring Framework 6.1+, `ReactorResourceFactory` thuộc package `org.springframework.http.client`. Bean này gắn việc stop global Reactor Netty resources với vòng đời `ApplicationContext`. **Điều kiện quan trọng:** cần xác định **chủ sở hữu duy nhất** của global resources. Nếu nhiều context sống song song mà một context tự đóng global resources, các context còn lại có thể bị ảnh hưởng. Không thêm bean này một cách mù quáng khi Spring Boot đã cấu hình lifecycle tương ứng.

### 6.3. Spring Boot thường quản lý HTTP resources giúp ứng dụng

Khi sử dụng builder và connector do Boot tự cấu hình, Spring Boot có thể chia sẻ HTTP resources giữa WebFlux server và WebClient, cùng các codec và observation config thích hợp. Một bean resource factory tùy chỉnh có thể tác động cả server lẫn client tùy version/configuration.

Vì vậy, trước khi thay global resources bằng pool riêng trong Spring Boot, cần trả lời:

1. Boot đang cấu hình connector nào: Reactor Netty, Jetty, Apache hay JDK?
2. Ai tạo `ConnectionProvider` và `LoopResources`?
3. Server và WebClient có đang chia sẻ chúng không?
4. Có bao nhiêu `ApplicationContext` cùng JVM?
5. Khi stop/restart, đối tượng nào thực sự thực hiện shutdown?

**Đừng áp dụng ví dụ Reactor Netty cho connector khác.** Cơ chế resource lifecycle của Jetty hoặc JDK HttpClient có API khác.

## 7. Khi cần tài nguyên riêng: ReactorResourceFactory không dùng global

Một số hệ thống cần cô lập một upstream có tải cao hoặc yêu cầu timeout/pool riêng, chẳng hạn gọi dịch vụ đối tác chậm mà không muốn cạnh tranh với những lời gọi nội bộ. Khi đó có thể dùng `ReactorResourceFactory` với `useGlobalResources(false)`.

Quan trọng: khi chọn chế độ không global, **ứng dụng chịu trách nhiệm bảo đảm các WebClient liên quan dùng cùng resource factory** và Spring đóng resources đúng thời điểm. Không tạo một factory mới cho từng client.

### 7.1. Cấu hình pool và event loops được Spring quản lý

Ví dụ Spring Framework 6.2 + Reactor Netty:

```java
@Configuration(proxyBeanMethods = false)
class PartnerHttpConfig {

    @Bean
    ReactorResourceFactory partnerResources() {
        ReactorResourceFactory factory = new ReactorResourceFactory();
        factory.setUseGlobalResources(false);

        factory.setConnectionProviderSupplier(() ->
            ConnectionProvider.builder("partner-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(20))
                .maxLifeTime(Duration.ofMinutes(5))
                .build()
        );

        return factory;
    }

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            @Qualifier("partnerResources") ReactorResourceFactory resources) {

        ReactorClientHttpConnector connector =
            new ReactorClientHttpConnector(
                resources,
                httpClient -> httpClient
                    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 800)
                    .responseTimeout(Duration.ofSeconds(3))
            );

        return builder.clone()
            .baseUrl("https://partner.example")
            .clientConnector(connector)
            .build();
    }
}
```

Imports chính:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.client.ReactorResourceFactory;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;
```

Ý nghĩa:

- `partnerResources` là Spring bean, quản lý cả connection provider lẫn loop resources trong ApplicationContext.
- `setUseGlobalResources(false)` yêu cầu resources độc lập với `HttpResources` global.
- `setConnectionProviderSupplier` tạo custom provider được factory quản lý; **không** dùng `setConnectionProvider(...)` với một provider tự quản lý rồi mặc định Spring luôn sở hữu nó.
- `ReactorClientHttpConnector(resources, mapper)` nhận factory dùng chung và hàm chỉnh `HttpClient` cho connector đó.
- `maxConnections(40)` giới hạn active connections trong phạm vi pool tương ứng, **không** phải toàn bộ request/HTTP/2 streams hoặc rate limit.
- `pendingAcquireMaxCount(80)` giới hạn số yêu cầu xin connection được phép chờ trong pool; không phải giới hạn global của mọi pending business task.
- `pendingAcquireTimeout(2s)` kiểm soát chờ connection trước khi acquire thất bại.
- Connect timeout và response timeout xử lý các giai đoạn network riêng, không thay tổng deadline nghiệp vụ.

**Lưu ý Spring Boot:** khi định nghĩa một `ReactorResourceFactory` bean, Boot có thể áp dụng resource factory đó cho cả client và server tùy auto-configuration. Nếu cần cô lập nghiêm ngặt mà không làm đổi server, phải kiểm tra cấu hình Boot và tách ownership/connector cho đúng. Ví dụ trên trình bày nguyên lý bean lifecycle, không bảo đảm luôn độc lập khỏi mọi server trong mọi phiên bản Boot.

### 7.2. Vòng đời của supplier và restart context

`ReactorResourceFactory` có lifecycle: khi context stop, resources do nó quản lý được dừng; khi start lại, có thể tạo các instance mới từ supplier. Tránh giữ trực tiếp `factory.getConnectionProvider()`/`getLoopResources()` trong singleton khác rồi mặc định reference vẫn còn hợp lệ sau restart. Hãy để `ReactorClientHttpConnector` và Spring lifecycle quản lý việc tham chiếu trong cấu trúc được tài liệu hỗ trợ.

Nếu cần quản lý thủ công `ConnectionProvider`, phải gọi `dispose()`/`disposeLater()` vào lúc **không còn client nào sử dụng provider đó**. Không đóng provider từ code xử lý HTTP response.

## 8. Connection pool không phải số request đang được phép xử lý

Có ít nhất ba giới hạn khác nhau:

| Giới hạn | Đo gì? | Không thay thế |
|---|---|---|
| `maxConnections` | Số connection được pool quản lý cho địa chỉ/protocol liên quan | Giới hạn logical request, HTTP/2 streams, rate limit |
| `pendingAcquireMaxCount` | Số tác vụ chờ acquire connection trong pool | Backpressure từ đầu pipeline hoặc tổng hàng đợi nghiệp vụ |
| `pendingAcquireTimeout` | Thời gian tối đa chờ acquire theo provider config | Timeout connect/TLS/response hoặc toàn thao tác |

Các thuộc tính `maxIdleTime`, `maxLifeTime` và background eviction ảnh hưởng connection được giữ lại bao lâu, giúp tránh dùng connection idle/stale. Không nên đặt thời gian idle quá dài nếu server/load balancer có idle timeout thấp hơn; mạng có thể reset các connection đã bị upstream đóng.

### 8.1. HTTP/1.1 và HTTP/2

Trong HTTP/1.1 thông dụng, một connection thường phục vụ một request/response đang hoạt động tại một thời điểm. Khi tăng concurrency, số TCP connection có thể tăng.

Trong HTTP/2, nhiều request có thể multiplex qua nhiều stream trên **một connection**. Reactor Netty có logic quản lý connection/stream dành riêng cho HTTP/2, gồm những giới hạn stream từ peer. Vì thế, dashboard có `active connections=1` vẫn có thể tương ứng nhiều request đang xử lý.

Đừng suy `maxConnections=40` là luôn chỉ được phép có 40 request đang chạy. Hãy đo **logical request concurrency** ở adapter riêng và dùng bulkhead/semaphore/rate limiter nếu downstream có quota theo request.

### 8.2. Concurrency và rate limit cũng khác nhau

- **Concurrency limit:** có bao nhiêu request đồng thời đang xử lý tại thời điểm này.
- **Rate limit:** được gửi bao nhiêu request trong một khoảng thời gian (ví dụ request/giây).
- **Pool size:** có bao nhiêu connection vật lý có thể được cấp phát.

Một API đối tác giới hạn 100 request/giây có thể vẫn bị vượt quota dù pool chỉ có 10 connection. Ngược lại, một server chỉ chịu được 10 request concurrent vẫn có thể bị quá tải với HTTP/2 dù pool có 2 TCP connections.

Đặt admission/backpressure theo **hợp đồng upstream**; không dùng pool làm bộ điều tiết tải duy nhất.

## 9. Event loops là tài nguyên quý: tránh thao tác blocking

Reactor Netty sử dụng event-loop threads để xử lý socket non-blocking. Một event loop có thể phục vụ nhiều connection/request, nên giữ thread đó chờ database, file, `Thread.sleep` hoặc `block()` có thể làm nhiều HTTP exchange cùng chậm.

### 9.1. Không block trong reactive chain

Không nên:

```java
public Mono<BookDto> loadAndEnrich(String id) {
    return catalogWebClient.get()
        .uri("/api/books/{id}", id)
        .retrieve()
        .bodyToMono(BookDto.class)
        .map(book -> {
            // SAI: I/O blocking trong map có thể giữ event loop quá lâu.
            return slowBlockingLookup(book);
        });
}
```

Mã minh họa hành vi sai; `slowBlockingLookup` là hàm blocking giả định do ứng dụng định nghĩa, không dùng cách tổ chức này trong production. `map` nên thực hiện xử lý nhanh, không blocking. Một đoạn tính toán CPU nhỏ thường chấp nhận được, nhưng thao tác tốn lâu cần chuyển khỏi event loop.

### 9.2. Bao công việc blocking bằng boundedElastic

Khi bắt buộc gọi thư viện blocking:

```java
Mono<EnrichedBook> enriched = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .flatMap(book ->
        Mono.fromCallable(() -> blockingLegacyLookup(book))
            .subscribeOn(Schedulers.boundedElastic())
    );
```

`blockingLegacyLookup` là hàm đồng bộ giả định và `EnrichedBook` là DTO ví dụ. `boundedElastic` cho phép cách ly công việc blocking khỏi I/O event loops, nhưng vẫn có giới hạn thread/queue và không phải giải pháp cho throughput vô hạn. Nếu có thể, ưu tiên client thật sự non-blocking.

### 9.3. Không dùng block() trong luồng WebFlux

`block()` có thể phù hợp tại ranh giới một chương trình imperative/CLI có lifecycle và deadline rõ, nhưng **không** gọi trong WebFlux controller/filter hoặc callback trên Reactor event-loop. Nó có thể gây deadlock, exception liên quan blocking hoặc giảm hiệu năng nghiêm trọng.

Nếu toàn ứng dụng là imperative Spring MVC và không cần reactive composition, `RestClient` hoặc JDK HttpClient đôi khi đơn giản hơn. Quyết định dùng WebClient nên dựa vào concurrency và semantics thật, không chỉ vào kiểu API fluent.

## 10. Response body, DataBuffer và connection reuse

WebClient dùng reactive codec để giải mã response. Với đường dùng thông thường:

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class);
```

Spring/connector quản lý body decode và giải phóng tài nguyên tương ứng khi pipeline kết thúc đúng cách. Nếu dùng API thấp hơn, trách nhiệm tiêu thụ hoặc giải phóng body có thể thuộc về application.

### 10.1. Ưu tiên retrieve() khi chỉ cần DTO

`retrieve()` cộng `bodyToMono`/`bodyToFlux` phù hợp đa số trường hợp. Mặc định response 4xx/5xx được chuyển thành `WebClientResponseException`; `onStatus(...)` cho phép ánh xạ lỗi theo hợp đồng.

### 10.2. exchangeToMono() và release body

Khi cần xử lý tùy status:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .exchangeToMono(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(BookDto.class);
        }
        if (response.statusCode().value() == 404) {
            return Mono.empty(); // Chỉ khi API cho phép not-found -> empty.
        }
        return response.createError();
    });
```

Theo Spring Framework, sau khi publisher do `exchangeToMono`/`exchangeToFlux` trả về hoàn tất, body chưa tiêu thụ sẽ được kiểm tra và giải phóng để tránh memory/connection leak. Vì vậy, **không** giữ `ClientResponse` để đọc body về sau ở downstream khác. Nếu cần body lỗi để tạo exception, đọc body **bên trong callback** hoặc dùng `response.createError()`.

### 10.3. DataBuffer thủ công là vùng cần đặc biệt chú ý

Với `Flux<DataBuffer>`, buffer có thể là pooled/ref-counted. Nếu application nhận từng `DataBuffer` rồi bỏ qua hoặc lưu sang queue riêng, phải hiểu chính sách release. Không được gọi `DataBufferUtils.release(buffer)` trên buffer mà tầng khác vẫn cần đọc; ngược lại, cũng không được bỏ release khi application sở hữu buffer cuối cùng.

Với file lớn, dùng API streaming phù hợp và ví dụ chính thức của `DataBufferUtils`, kiểm tra cancellation/error và cleanup. Không giả định đọc mọi response bằng `bodyToMono(byte[].class)` là an toàn về memory.

### 10.4. Streaming/SSE giữ connection lâu hơn

Một `bodyToFlux(EventDto.class)` hoặc SSE stream có thể chạy nhiều phút/giờ. Connection và các tài nguyên xử lý tương ứng sẽ gắn với subscription còn hoạt động. Vì thế, một ứng dụng có hàng trăm stream cần:

- Giới hạn số subscription/stream đồng thời.
- Kiểm soát slow consumer/backpressure.
- Cơ chế idle heartbeat, timeout và reconnect theo contract.
- Hủy subscription khi người dùng rời phiên.
- Cleanup đúng khi upstream đóng stream hoặc context shutdown.

Không đặt một timeout ngắn của request JSON thông thường áp nguyên xi cho SSE nếu nó được thiết kế giữ mở liên tục.

## 11. Timeout, cancellation và retry theo cùng ngân sách

Cấu hình connection pool tốt không bảo vệ client khỏi server chậm, token sai hoặc retry quá mức. Cần tách rõ các timeout:

| Timeout / giới hạn | Giai đoạn chính | Cách cấu hình minh họa |
|---|---|---|
| Pool acquire | Chờ connection từ provider | `pendingAcquireTimeout(Duration)` |
| TCP connect | Thiết lập socket mới | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| TLS handshake | Thiết lập TLS | Cấu hình SSL ở Reactor Netty |
| Response timeout | Chờ dữ liệu response theo semantics transport | `HttpClient.responseTimeout(Duration)` |
| Per-operation reactive timeout | Chờ publisher hoàn tất | Reactor `Mono.timeout(Duration)` |
| Tổng business deadline | Từ nhận yêu cầu đến kết quả, gồm các thao tác ngoài HTTP | Budget ở service/adapter |
| Retry count / backoff | Số attempt và khoảng chờ | Reactor Retry hoặc resilience layer |

Ví dụ dùng timeout ở hai tầng:

```java
Mono<BookDto> response = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofSeconds(4));
```

`timeout(Duration)` ở đây giới hạn việc chờ publisher kết thúc, **không** thay cấu hình TCP connect, TLS handshake hoặc pending acquire. Nó hủy subscription khi timeout; điều này không bảo đảm server chưa nhận hoặc xử lý request.

### 11.1. Retry có giới hạn

Retry cần đi kèm idempotency và phân loại lỗi. Ví dụ retry **GET** khi upstream trả 503:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(error ->
                error instanceof WebClientResponseException ex
                    && ex.getStatusCode().value() == 503
            )
    )
    .timeout(Duration.ofSeconds(5));
```

Ở ví dụ này, `retryWhen` có thể tạo tối đa hai **retry** sau lần đầu; `timeout` đặt phía sau áp ngân sách timeout cho chuỗi retry theo semantics của Reactor operator. Các thông số chỉ minh họa. Thực tế phải tính cả server quota, backoff jitter, tổng deadline, loại body có thể replay và request đã có side effect hay chưa.

Không lặp lại POST/PATCH bị timeout một cách mù quáng. Server có thể đã xử lý lệnh trước khi response mất; cần idempotency key, đối soát hoặc cơ chế deduplication do API công bố.

### 11.2. Không nhầm cancellation với rollback

Khi downstream hủy subscription, connector có thể hủy trao đổi mạng và trả/đóng tài nguyên khi có thể. Nhưng **cancel không đảo ngược giao dịch** đã được xử lý ở upstream. Nếu response bị mất sau khi đặt đơn hàng, việc retry phải theo hợp đồng nghiệp vụ.

## 12. Một số cấu hình builder cần chuẩn hóa

Ngoài network resources, cấu hình của `WebClient.Builder` còn quyết định tính nhất quán của giao tiếp HTTP:

| Thuộc tính builder | Mục đích | Rủi ro nếu cấu hình tùy tiện |
|---|---|---|
| `baseUrl(...)` | Host/path gốc | Trộn upstream, sai tenant hoặc SSRF |
| `defaultHeader(...)` | Header mặc định | Dùng sai token giữa các người dùng |
| `filter(...)` | Auth, tracing, error mapping | Duplicated filter, đọc body rồi không trả lại |
| `clientConnector(...)` | Network transport | Pool/event loop mới không được quản lý |
| `codecs(...)` | JSON, buffering và media types | Memory spike hoặc decode sai schema |
| `observationRegistry(...)` | Micrometer Observation/traces | Mất telemetry hoặc trace trùng |
| `uriBuilderFactory(...)` | Encoding và URI template | Double encoding/sai raw path |

### 12.1. Giới hạn decode buffer

Với các codec Spring WebFlux phổ biến, giá trị mặc định cho lượng dữ liệu được buffer trong bộ nhớ là **256 KiB** (cần xác minh trên phiên bản Spring đang dùng). Khi vượt giới hạn, có thể gặp `DataBufferLimitException`.

Ví dụ có chủ đích tăng giới hạn để nhận JSON đã xác minh kích thước:

```java
WebClient reports = builder.clone()
    .baseUrl("https://reports.example")
    .codecs(configurer ->
        configurer.defaultCodecs()
            .maxInMemorySize(2 * 1024 * 1024))
    .build();
```

Đây không phải lời khuyên “tăng vô hạn để tránh lỗi”. Nếu body có thể lớn hàng trăm MB, hãy dùng pagination/streaming và giới hạn kích thước từ contract; tăng `maxInMemorySize` chỉ dời vấn đề memory về sau.

### 12.2. Tránh thay đổi cấu hình runtime

Một builder chung bị sửa trong callback request có thể ảnh hưởng client build về sau, kể cả header mặc định và filter order. Hãy chuẩn hóa cấu hình ở startup, build các WebClient beans immutable, và đặt dữ liệu theo request trên RequestSpec.

Khi có thay đổi credential hoặc endpoints theo thời gian, dùng token provider, service discovery/URI policy có kiểm soát và cơ chế refresh cấu hình được thiết kế rõ. Không liên tục xây lại toàn bộ pool chỉ để thay access token.

## 13. Khi nào nên cô lập pool cho từng upstream?

Không phải tất cả WebClient đều nên dùng một pool custom, cũng không nên mỗi upstream một bộ event loop riêng theo mặc định.

### 13.1. Mặc định nên chia sẻ tài nguyên

Lợi ích của global/shared resources:

- Số event loops được kiểm soát.
- Ít bộ connection pool hơn, connection reuse tốt hơn.
- Dễ thu thập metrics và kiểm soát shutdown.
- Ít nguy cơ thread/file descriptor bùng nổ.

### 13.2. Cô lập khi có yêu cầu thực tế

Cân nhắc pool/connector riêng nếu:

- Upstream có quota kết nối khác hẳn.
- Có proxy/TLS/security settings riêng.
- Một loại traffic streaming giữ connection lâu, có thể ảnh hưởng traffic ngắn.
- Cần giới hạn pending acquire độc lập để tránh noisy neighbor.
- Có nhu cầu tách mạng hoặc vòng đời thực sự độc lập.

Tuy nhiên, pool riêng vẫn có thể dùng chung event loops khi phù hợp. Chia pool không tự bảo đảm bulkhead toàn ứng dụng; cần limit logical concurrency và retries ở tầng adapter.

### 13.3. Ma trận lựa chọn

| Bối cảnh | Phương án gợi ý |
|---|---|
| Một Spring Boot WebFlux app, nhiều REST call thông thường | Inject builder được Boot config, build WebClient bean dùng chung |
| Nhiều upstream cùng policy | Nhiều WebClient beans, dùng builder clone/mutate, giữ shared connector/resources |
| Một upstream có connection quota rất nhỏ | Custom ConnectionProvider/connector có số connection và pending acquire hữu hạn |
| Ứng dụng WAR/context restart trong một JVM | Quản lý global resources qua Spring lifecycle owner rõ |
| Cần isolated resources không global | ReactorResourceFactory dùng `useGlobalResources(false)` và quản lý chung bởi context |
| Tool command-line chạy một lần | Tạo client/resources tại startup, dispose khi workload hoàn tất và JVM exit |
| Tích hợp streaming dài hạn | Giới hạn subscription riêng, cancellation/heartbeat/cleanup, tài nguyên phù hợp |

## 14. Quan sát connection, pending acquire, event loops và latency

### 14.1. Các metric nên có

Reactor Netty hỗ trợ metrics tích hợp với Micrometer khi được bật và registry phù hợp. Các tên thường gặp:

| Metric | Ý nghĩa |
|---|---|
| `reactor.netty.connection.provider.total.connections` | Tổng connection trong provider/pool |
| `reactor.netty.connection.provider.active.connections` | Connection được acquire và đang sử dụng |
| `reactor.netty.connection.provider.idle.connections` | Connection nhàn rỗi |
| `reactor.netty.connection.provider.pending.connections` | Những yêu cầu xin connection đang chờ |
| `reactor.netty.connection.provider.pending.connections.time` | Thời gian chờ acquire |
| `reactor.netty.connection.provider.max.connections` | Giới hạn connection của pool |

Tùy Reactor Netty version, HTTP version và cấu hình instrument, metric name/tag có thể thay đổi. Theo dõi thêm HTTP client request duration, status, retries, timeouts, circuit breaker, số pending business tasks và saturation của event loops.

Ví dụ bật provider metrics trong config pool:

```java
ConnectionProvider provider =
    ConnectionProvider.builder("catalog-pool")
        .maxConnections(40)
        .metrics(true)
        .build();
```

Đoạn code minh họa cách tạo provider **khi ứng dụng đã có ownership rõ ràng**; nếu provider được tạo thủ công, phải đăng ký shutdown/`dispose` đúng lifecycle. Không tự tạo provider này trong mỗi request.

### 14.2. Phân biệt pool saturation với upstream slowness

| Quan sát | Khả năng | Việc kiểm tra tiếp |
|---|---|---|
| Pending acquire tăng, active gần max | Pool bão hòa hoặc upstream chậm giữ connection | Upstream p95/p99, concurrency, response body lifecycle |
| Active thấp, pending cao | Có thể có pool theo host khác hoặc metric chưa đủ scope | Pool tags/host, provider/connector thực tế |
| Idle connections lớn, tỷ lệ timeout vẫn cao | Lỗi connect/TLS/response hoặc validator stale | Transport spans, connect/response timeout |
| Event-loop CPU cao, latency tăng | Blocking work/CPU trên event loop | Thread dump, BlockHound trong test, scheduler |
| Connection count ổn nhưng số request rất cao | HTTP/2 multiplexing hoặc pooling hiệu quả | Stream concurrency và HTTP request metrics |
| Rất nhiều client instances và filter trùng | Tạo client khi gọi hoặc mutate không kiểm soát | Startup configuration, Bean scope, filter chain |
| Sau redeploy còn thread/socket | Resources ngoài ApplicationContext lifecycle | Global ownership, custom provider dispose |

Đừng suy ra throughput trực tiếp từ số socket. Số logical HTTP exchanges, HTTP/2 stream và TCP connection là ba số đo khác nhau.

### 14.3. Log/tracing an toàn

Ghi các chiều có cardinality hữu hạn như upstream name, HTTP method, route template, status class và error category. Không dùng request ID, user ID, URL đầy đủ có query, Authorization hoặc body nhạy cảm làm metric label.

Dùng trace ID để liên kết request xuyên dịch vụ. Nếu bổ sung filter tự log hoặc tự instrument, kiểm tra không tiêu thụ body làm mất dữ liệu ở downstream, không ghi trùng observation và không lộ token.

## 15. Kiểm thử reuse và lifecycle

Chỉ mock `WebClient` trả một `Mono.just(book)` không chứng minh client sử dụng connection pool đúng. Nên có test ở hai tầng: test hành vi ứng dụng bằng stub response, và integration test transport/lifecycle bằng HTTP server thật như MockWebServer/WireMock.

### 15.1. Test một WebClient dùng nhiều lời gọi

Một test thực tế có thể:

1. Dựng một HTTP stub server cục bộ.
2. Tạo một `WebClient` duy nhất với base URL trỏ tới stub.
3. Gọi hai request nối tiếp và tiêu thụ hết body.
4. Assert hai request đã tới server và dữ liệu được giải mã.
5. Khi HTTP/1.1 keep-alive được hỗ trợ, dùng transport instrumentation/server connection ID để kiểm chứng reuse nếu hợp đồng test yêu cầu.
6. Đóng resources khi test kết thúc theo đúng ownership.

**Quan trọng:** hai request thành công chưa tự chứng minh chúng dùng cùng socket; kiểm tra connection-level event nếu cần xác nhận reuse.

### 15.2. Test tính “cold” của publisher

```java
Mono<BookDto> operation = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

// Không có subscription thì thông thường request chưa đi ra.
// Khi StepVerifier subscribe, một HTTP exchange mới bắt đầu.
StepVerifier.create(operation)
    .expectNextMatches(book -> "b-42".equals(book.id()))
    .verifyComplete();
```

Đoạn code dùng Reactor Test và DTO giả định; fixture server cần cung cấp JSON đúng định dạng. Nếu muốn assert số request trước/sau subscription, kiểm tra request count ở stub thay vì chỉ assert kết quả DTO.

### 15.3. Kiểm tra hai WebClient có thể chia sẻ resources

Tạo hai bean WebClient với base URL khác nhau nhưng cùng `ReactorResourceFactory` hoặc connector sử dụng chung resources. Dùng instrumentation để xác minh connection provider và event loops có lifecycle phù hợp. **Không** đòi hai host khác nhau dùng chung một TCP socket; “sharing provider” không có nghĩa “sharing every connection”.

### 15.4. Test hàng đợi acquire và timeout

1. Tạo custom pool có `maxConnections=1`, `pendingAcquireMaxCount=1` và pending timeout ngắn.
2. Dựng stub server giữ response đầu bằng latch/barrier.
3. Mở đồng thời ít nhất ba request, bảo đảm cùng destination/pool.
4. Kiểm tra request thứ hai chờ acquire và request vượt hàng đợi nhận failure phù hợp.
5. Giải phóng response đầu, xác minh response body được tiêu thụ và connection có thể tái sử dụng.
6. Assert số request thực nhận ở server, loại lỗi, thời gian có biên và metrics pending.
7. Cuối cùng hủy subscription, đóng context/factory, bảo đảm test không treo.

Không dùng `Thread.sleep(100)` làm điều kiện đồng bộ chính, vì scheduler và CI có biến động. Dùng latch, StepVerifier và timeout bảo vệ test.

### 15.5. Test shutdown và context restart

Đây là trọng tâm của vòng đời:

| Kịch bản | Điều cần kiểm chứng |
|---|---|
| Spring context kết thúc | Resource factory managed resources được dừng |
| Context restart trong cùng JVM | Connection provider/loops mới hợp lệ; request chạy lại |
| Hai client chia sẻ cùng custom resources | Đóng một bean client không làm đóng resources đang cần |
| Global resources bị dispose khi còn client dùng | Thấy rõ tác động và không làm việc đó trong production |
| Tắt ứng dụng khi còn request đang chạy | Có drain/cancel và deadline shutdown rõ ràng |
| Test dựng nhiều context tuần tự | Không để thread/socket tồn dư không mong muốn |

Nếu sử dụng Spring Boot auto-configuration, đừng viết integration test kết luận lifecycle đã đúng chỉ vì bean WebClient bị destroy. Cần quan sát provider/loops và shutdown thật.

### 15.6. Network fault injection

Các tình huống nên thử:

- DNS thất bại, TCP connect refused.
- TLS handshake chậm/chứng chỉ sai.
- Proxy/Load balancer đóng idle connection trước client.
- Server gửi headers nhưng body truyền chậm hoặc bị cắt.
- Upstream trả 429/503 và retry có backoff.
- Caller hủy subscription khi đang chờ acquire.
- JSON body quá lớn tạo `DataBufferLimitException`.
- 1000 request đến cùng upstream với concurrency limit nhỏ.

Điều cần đo: outcome, exception type, pending queue, active/idle connections, duration, number of retries, cancellation và leak after shutdown.

## 16. Ví dụ kiến trúc: hai upstream, một application lifecycle

Giả sử hệ thống gọi:

- **Catalog API:** GET JSON ngắn, lưu lượng đều, có thể tái sử dụng global connector.
- **Partner API:** POST tạo booking, quota connection chặt, response đôi khi chậm, cần pool riêng và idempotency key.

Thiết kế hợp lý:

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Catalog WebClient singleton"]
    A --> C["Partner WebClient singleton"]
    B --> D["Boot-managed/global Reactor Netty resources"]
    C --> E["Partner ReactorResourceFactory (non-global)"]
    E --> F["Partner ConnectionProvider bounded"]
    E --> G["Partner LoopResources"]
    H["Service methods"] --> B
    H --> C
    H --> I["Business deadline / retry / idempotency"]
    A --> J["Context shutdown"]
    J --> D
    J --> E
```

Quy tắc vận hành:

1. Không tạo client trong từng service method.
2. Catalog dùng builder Boot và shared resources.
3. Partner dùng custom connector/resource ownership rõ ràng; kiểm tra Boot không vô tình thay resources của server.
4. Booking POST có idempotency key và không retry blind sau timeout.
5. Admission theo request concurrency/rate, không chỉ theo TCP connection.
6. Observability tách upstream name và error category, nhưng không dùng booking ID làm metric label.
7. Shutdown dừng nhận booking mới, drain/cancel inflight theo deadline, rồi đóng resource factory.

## 17. Những hiểu lầm thường gặp

1. **“WebClient là một connection.”** Sai: WebClient chứa cấu hình và tạo request; connection do connector/provider quản lý.
2. **“Dùng một WebClient thì chỉ có một TCP connection.”** Sai: pool có thể chứa nhiều connection, HTTP/2 có nhiều streams.
3. **“Mỗi WebClient.create() tạo event loops riêng.”** Không nhất thiết: Reactor Netty mặc định dùng global resources.
4. **“Vì global resources có sẵn nên tạo WebClient mỗi request là tốt.”** Không: lặp cấu hình, filter và object, khó kiểm soát lifecycle.
5. **“WebClient.Builder immutable và dùng chung tùy ý.”** Sai: builder có trạng thái, khác với WebClient đã build.
6. **“mutate() sửa WebClient gốc.”** Sai: tạo builder biến thể; bản gốc không đổi.
7. **“clone() làm clone TCP pool độc lập.”** Sai: clone cấu hình builder, không tự tách tài nguyên vật lý.
8. **“maxConnections là giới hạn số request HTTP/2.”** Sai: concurrency streams khác số connection.
9. **“Tăng maxConnections luôn giảm latency.”** Sai: upstream quá tải và số pending lớn có thể tệ hơn.
10. **“Chỉ cần pendingAcquireTimeout là có business deadline.”** Sai: còn connect, response, decode và retry.
11. **“Tự dispose global HttpResources khi một request kết thúc.”** Sai: phá các client khác đang chia sẻ.
12. **“Reactive là không bao giờ có blocking.”** Sai: code application vẫn có thể `block()` hoặc gọi thư viện blocking sai chỗ.
13. **“Cancel Mono nghĩa là POST đã rollback.”** Sai: upstream có thể đã thực hiện thao tác.
14. **“exchangeToMono có thể trả ClientResponse để đọc body ở nơi khác.”** Không nên: body chưa consume được auto release sau publisher callback.
15. **“Tăng maxInMemorySize vô hạn xử lý tốt mọi file lớn.”** Sai: cần streaming và memory budget.
16. **“Mock client trả Mono.just đủ kiểm thử pooling.”** Sai: phải kiểm chứng transport thật.
17. **“Đóng ApplicationContext luôn đóng mọi custom resource do code tự tạo.”** Sai: chỉ resources có ownership/lifecycle hook đúng mới được quản lý.

## 18. Checklist đưa WebClient vào production

- [ ] Mỗi upstream/policy dùng `WebClient` đã build và có vòng đời rõ.
- [ ] Spring Boot app ưu tiên inject auto-configured `WebClient.Builder` khi phù hợp.
- [ ] Không mutate một builder đang được chia sẻ với concurrent code.
- [ ] Dùng `clone()`/`mutate()` có chủ đích, tránh duplicate filters.
- [ ] Không lưu user token vào default header của singleton multi-tenant client.
- [ ] Xác định HTTP connector thực tế: Reactor Netty/Jetty/Apache/JDK.
- [ ] Connection provider, event loops và resource factory có owner duy nhất.
- [ ] Không dispose shared/global resources trước khi các client ngừng sử dụng.
- [ ] Custom resource factory có `useGlobalResources(false)` khi thật sự cần cô lập.
- [ ] Đã kiểm tra tác động của resource factory tùy chỉnh tới Boot server auto-config.
- [ ] Pool có max connections, pending queue và acquire timeout theo capacity.
- [ ] Có concurrency/rate admission limit độc lập với pool khi upstream yêu cầu.
- [ ] Event loops không chạy I/O blocking; thư viện blocking được offload đúng cách.
- [ ] Response body được consume/release, kể cả error/cancel và streaming.
- [ ] Codec buffering có memory limit rõ; file lớn dùng streaming.
- [ ] Timeout phân tầng connect/response/acquire/operation/deadline.
- [ ] Retry có giới hạn, backoff và idempotency cho thao tác ghi.
- [ ] Có metrics active/idle/pending connections, latency và timeout.
- [ ] Không ghi secrets/PII vào logs, traces và metric labels.
- [ ] Test subscription, reuse, pool saturation, cancellation, resource shutdown/restart.
- [ ] Test network fault thực, không chỉ mock `Mono.just`.

## 19. Câu hỏi tự kiểm tra

1. Khác biệt giữa `WebClient` và `WebClient.Builder` về mutability và thread safety là gì?
2. Vì sao inject builder do Spring Boot auto-configure lại thường thích hợp hơn `WebClient.create()` thuần?
3. `builder.clone()` và `webClient.mutate()` tạo ra đối tượng nào? Có tự mở TCP socket mới không?
4. `ConnectionProvider` và `LoopResources` khác nhau như thế nào?
5. Nếu ba WebClient dùng chung global Reactor Netty resources, một component có nên gọi `HttpResources.disposeLoopsAndConnections()` khi chính nó ngừng dùng client không?
6. Một WAR app redeploy nhiều lần trong cùng JVM có nguy cơ gì khi global resources không được gắn với context lifecycle?
7. `ReactorResourceFactory.setUseGlobalResources(false)` thay đổi quyền sở hữu resources ra sao? Ai dispose chúng?
8. `maxConnections=10` có chặn đúng 10 HTTP/2 request đồng thời không? Giải thích.
9. `pendingAcquireMaxCount` khác `pendingAcquireTimeout` thế nào?
10. Vì sao gọi `block()` trong WebFlux event-loop là nguy hiểm? Nếu bắt buộc làm I/O blocking thì offload bằng cơ chế nào?
11. Tại sao chỉ tạo một `Mono<BookDto>` chưa đủ chứng minh request đã gửi?
12. Với `exchangeToMono`, điều gì xảy ra với response body không được consume sau publisher hoàn tất?
13. POST booking timeout và subscription bị cancel: có thể retry ngay không? Cần hợp đồng nghiệp vụ nào?
14. Hãy đề xuất cách test pool có `maxConnections=1` và pending queue 1 mà không dựa trên `Thread.sleep` cố định.
15. Nếu sau khi tắt context mà vẫn còn event-loop threads, bạn sẽ kiểm tra những lớp tài nguyên và ownership nào?

## 20. Tài liệu tham khảo

- **Spring Framework — WebClient Configuration:** builder, immutable WebClient, mutate, codec và Reactor Netty resources. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux`, tiêu thụ và tự release response body. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Retrieve:** bodyToMono/bodyToFlux, status handlers và lỗi mặc định. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html
- **Spring Boot — Calling REST Services:** auto-configured prototype WebClient.Builder, customization và resource sharing. https://docs.spring.io/spring-boot/reference/io/rest-client.html
- **Spring Framework — ReactorResourceFactory Javadoc:** quản lý `LoopResources` và `ConnectionProvider` theo ApplicationContext. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/ReactorResourceFactory.html
- **Spring Framework — ReactorClientHttpConnector Javadoc:** connector dùng Reactor Netty, constructor nhận resource factory. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/reactive/ReactorClientHttpConnector.html
- **Reactor Netty — HTTP Client Reference:** connection pooling, HTTP/2, metrics, timeout và disposal. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Project Reactor — Reactor Core Reference:** cold publishers, cancellation, scheduler, `boundedElastic` và retry. https://projectreactor.io/docs/core/release/reference/
- **Spring Framework — WebClient Testing:** kiểm thử response, connector và HTTP client. https://docs.spring.io/spring-framework/reference/testing.html

**Kết luận:** Dùng lại **`WebClient` immutable**, cấu hình **`WebClient.Builder` lúc khởi tạo**, chia sẻ hoặc cô lập **connection pool và event loops có chủ đích**, và trao quyền **shutdown cho đúng vòng đời ApplicationContext/process**. Muốn HTTP client thực sự tin cậy còn phải kiểm soát response body, backpressure, timeout, retry, observability và kiểm thử các tình huống mạng lỗi.
