# Quản lý bean, builder có trạng thái và vòng đời tài nguyên

Một HTTP client Java có thể chỉ cần vài dòng để tạo ra, nhưng cách khởi tạo và quản lý nó ảnh hưởng trực tiếp đến độ tin cậy của cả ứng dụng. Nếu mỗi request tạo mới HTTP client, connection pool và TLS session khó được tái sử dụng; nếu nhiều đối tác dùng chung một builder **đang bị thay đổi**, base URL, header, credential hoặc filter có thể bị cấu hình lẫn nhau; nếu không đóng pool và event loop, ứng dụng có thể giữ thread, socket hoặc file descriptor sau khi Spring context đã dừng.

Trong Spring Boot, cần phân biệt ba khái niệm: **scope của bean**, **tính biến đổi của builder** và **quyền sở hữu tài nguyên**. Một builder có trạng thái thường chỉ dùng trong giai đoạn cấu hình; một client đã build thường được tái sử dụng để gửi nhiều request; còn connector, connection pool, executor hoặc event loop có vòng đời riêng và phải được đóng bởi đúng chủ sở hữu.

Bài thuộc chương **Thiết kế tầng tích hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Các tình huống sử dụng Spring RestClient, WebClient, JDK HttpClient, Apache HttpClient 5 và Reactor Netty để làm rõ cấu hình bean, builder, timeout, retry, TLS/proxy, quản lý kết nối, observability và kiểm thử lỗi mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Spring singleton/prototype bean với builder/client/transport thực tế.
2. Giải thích vì sao `RestClient.Builder` và `WebClient.Builder` có trạng thái, còn client được build có cấu hình ổn định.
3. Tạo client riêng cho mỗi dependency bằng builder prototype hoặc `clone()`, không rò cấu hình.
4. Nhận diện bean nào sở hữu pool, event loop, executor, SSL/TLS material và tài nguyên response.
5. Quản lý Reactor Netty global resources, custom `ConnectionProvider` và lifecycle shutdown.
6. Áp dụng nguyên tắc ownership cho Apache HttpClient 5 và JDK HttpClient.
7. Truyền token, correlation ID, tenant và request metadata mà không sửa shared builder.
8. Thiết kế cleanup, timeout và cancellation để request lỗi không rò kết nối.
9. Kiểm thử isolation giữa client, resource reuse và đóng tài nguyên trong integration tests.

## 2. Bốn cấp vòng đời thường bị đánh đồng

| Cấp | Ví dụ | Khi nào tạo? | Khi nào kết thúc? |
| --- | --- | --- | --- |
| **Builder** | `RestClient.Builder`, `WebClient.Builder`, `HttpClient.Builder` | Khi cấu hình một client | Sau `build()`; không dùng tiếp cho request |
| **Client facade** | `RestClient`, `WebClient`, `java.net.http.HttpClient` | Thường tại Spring context startup | Khi component/context bị hủy theo ownership |
| **Transport resources** | Pool, event loops, connection manager, executor | Khi transport khởi tạo/được dùng | Theo chủ sở hữu transport/context |
| **Per-request resources** | Response body stream, DataBuffer, request subscription | Mỗi request | Khi đọc hết, đóng, giải phóng hoặc cancel |

Một đối tượng `WebClient` có thể rất nhỏ, chỉ tham chiếu connector, codecs và filters. Tạo một wrapper `WebClient` không đồng nghĩa đã tạo pool mới; ngược lại, tạo một `ConnectionProvider` mới cho mỗi request chắc chắn làm tăng tài nguyên không cần thiết.

~~~text
Spring ApplicationContext
        |
        +--> Catalog WebClient -------------+
        |                                   |
        +--> Pricing WebClient -----------+ |
        |                                 | |
        +--> HTTP Connector(s)            | |
                    |                     | |
                    v                     v v
             ConnectionProvider / Event loops
                    |
               TCP/TLS sockets
                    |
              Per-request bodies

Builder: cấu hình trước build
Client: facade để tái sử dụng
Pool/loops: tài nguyên có owner
Body: bắt buộc consume/release/cancel
~~~

**Không áp dụng cùng một cách `close()` cho mọi cấp.** Đóng `WebClient` hoặc `RestClient` như thể chúng luôn có phương thức close trực tiếp là hiểu sai API; tài nguyên thường nằm ở connector/request factory/client engine bên dưới.

## 3. Spring bean scope quyết định điều gì?

Mặc định, `@Bean` trong Spring có **singleton scope**: một instance cho mỗi bean definition trong một ApplicationContext. Prototype scope tạo instance mới khi container nhận yêu cầu lấy bean.

| Scope | Hành vi | Dùng trong tầng HTTP integration |
| --- | --- | --- |
| **singleton** | Một bean instance trong context | HTTP client hoàn chỉnh, connection manager, pool, adapter |
| **prototype** | Tạo bean instance mới khi resolve từ container | Builder có trạng thái để cấu hình từng client |
| **request** | Theo vòng đời HTTP inbound request | Hiếm khi cần cho outbound client; không tạo pool per request |
| **session** | Theo phiên inbound | Không phù hợp làm default cho outbound transport |

Điểm dễ nhầm: **inject prototype vào một singleton chỉ resolve prototype một lần tại thời điểm tạo singleton**, không biến field đó thành “tự tạo mới mỗi lần gọi method”.

~~~java
@Service
public class DangerousFactory {
    private final WebClient.Builder builder;

    public DangerousFactory(WebClient.Builder builder) {
        this.builder = builder; // Được inject một lần.
    }

    public WebClient create(String baseUrl) {
        // Mỗi call lại sửa CÙNG một builder.
        return builder.baseUrl(baseUrl).build();
    }
}
~~~

Factory trên dễ gây cấu hình lẫn nhau khi nhiều thread gọi `create` đồng thời hoặc khi builder tích lũy `defaultHeader`, `filter` và các tùy chọn khác. Prototype ở bean definition **không bảo đảm** field builder trong singleton tự làm mới.

## 4. Spring Boot cung cấp builder prototype nhưng builder vẫn có trạng thái

Spring Boot auto-configure một bean `RestClient.Builder` và một bean `WebClient.Builder` kiểu **prototype** khi các điều kiện classpath/auto-configuration phù hợp. Đây là các builder đã được cấu hình trước theo môi trường ứng dụng: message converters/codecs, request factory/connector và customizers.

Trong một `@Bean` method, nhận builder qua tham số giúp Spring resolve builder phù hợp:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClients {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    @Bean
    RestClient pricingRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
~~~

Trong cấu hình này, Spring resolve builder prototype riêng khi gọi từng bean factory method. `catalogRestClient` và `pricingRestClient` là hai singleton client có base URL khác nhau. Việc chúng có **pool riêng** hay **chia sẻ pool** phụ thuộc request factory/transport mà Spring Boot lựa chọn, không suy ra chỉ từ số bean.

### Vì sao gọi `RestClient.create()` hoặc `WebClient.create()` có thể khác?

Các factory method tĩnh tạo client trực tiếp từ framework, không đi qua toàn bộ customizers do Spring Boot quản lý. Vì vậy ứng dụng có thể bỏ lỡ:

- HTTP message converters/codecs được auto-configure.
- SSL bundle hoặc cấu hình transport của ứng dụng.
- Observation/Micrometer và các customizers bổ sung.
- Một số tùy chỉnh serialization hoặc request factory.

Không có nghĩa factory tĩnh luôn sai; nhưng trong Spring Boot, **ưu tiên inject builder do Boot cung cấp** rồi build client trong lifecycle của ứng dụng.

## 5. Client đã build và builder đang thay đổi là hai loại đối tượng

Điều quan trọng là phân biệt hành vi:

~~~text
Builder A --baseUrl(catalog)--> build() --> RestClient catalog
    |
    +----baseUrl(pricing)---> build() --> RestClient pricing

Builder A giữ trạng thái tích lũy.
RestClient catalog đã build không trở thành pricing client.
Nhưng các tùy chỉnh mới của Builder A sẽ ảnh hưởng
những client build tiếp theo.
~~~

`RestClient` và `WebClient` được thiết kế để **sử dụng lại giữa các request** với cấu hình ổn định; với WebClient, Spring Framework nêu rõ client sau `build()` là immutable và có thể tạo biến thể bằng `mutate()`.

Tuy nhiên, việc facade được build có cấu hình ổn định **không có nghĩa mọi đối tượng được truyền vào facade đều bất biến hoặc thread-safe**. Một `ExchangeFilterFunction` tự viết giữ mutable field, một interceptor chứa Map dùng chung hoặc một token provider không thread-safe vẫn có thể gây race condition.

### Anti-pattern: thay default Authorization header của builder khi request đến

~~~java
public WebClient forRequest(String accessToken) {
    return sharedBuilder
            .defaultHeader("Authorization", "Bearer " + accessToken)
            .build();
}
~~~

Hậu quả có thể gồm token của user A trở thành default của client B, bộ nhớ tích lũy filter/header hoặc lỗi đua khi nhiều request đồng thời.

**Sửa đúng:** cấu hình client một lần; đặt token **trên request hiện tại** hoặc dùng authentication filter/provider phù hợp với context và tenant.

## 6. Cách dùng `clone()` để tách nhánh cấu hình

Khi một component thật sự cần tạo nhiều client từ cùng bộ thiết lập, clone builder trước mỗi nhánh:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

public final class PartnerClientFactory {
    private final WebClient.Builder template;

    public PartnerClientFactory(WebClient.Builder bootBuilder) {
        this.template = bootBuilder;
    }

    public WebClient createCatalogClient() {
        return template.clone()
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    public WebClient createPricingClient() {
        return template.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
~~~

Điều kiện:

- `template` chỉ đóng vai trò cấu hình gốc, **không tiếp tục bị mutate** sau khi đưa vào factory.
- Các nhánh dùng `clone()` rồi tùy chỉnh riêng; không mutate cùng builder từ nhiều thread.
- Clone builder **không hứa hẹn** deep copy mọi dependency do builder tham chiếu. Connector, filter instance hoặc registry có thể vẫn được chia sẻ.
- Factory tạo client **theo dependency tại startup hoặc lúc có thay đổi cấu hình được kiểm soát**; không dùng để tạo vô hạn client theo user/request.

Với `RestClient.Builder`, nguyên tắc tương tự:

~~~java
RestClient catalog = template.clone()
        .baseUrl("https://catalog.partner.example")
        .build();

RestClient pricing = template.clone()
        .baseUrl("https://pricing.partner.example")
        .build();
~~~

Nếu muốn builder mới thật sự từ container mỗi lần factory tạo client, cân nhắc `ObjectProvider<RestClient.Builder>` và gọi `getObject()`. Cách này khác với clone vì Spring có thể thực hiện các customizers theo vòng đời tạo builder; lựa chọn tùy nhu cầu và chi phí.

## 7. Dùng ObjectProvider khi cần builder prototype mới theo lần tạo

~~~java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class RestClientFactory {
    private final ObjectProvider<RestClient.Builder> builders;

    public RestClientFactory(
            ObjectProvider<RestClient.Builder> builders) {
        this.builders = builders;
    }

    public RestClient createFor(String baseUrl) {
        // Prototype mới được resolve mỗi lần getObject().
        return builders.getObject()
                .baseUrl(baseUrl)
                .build();
    }
}
~~~

Đây là công cụ cho **configuration time**, không phải lời mời tạo client per request. Nếu baseUrl đến từ input không đáng tin cậy, factory còn phải kiểm tra allowlist host, scheme, TLS policy và chặn SSRF.

### So sánh ba cách phổ biến

| Cách | Hành vi | Khi dùng |
| --- | --- | --- |
| Inject builder trực tiếp vào mỗi `@Bean` method | Prototype riêng cho mỗi bean creation | Tạo các named clients lúc startup |
| Inject một builder rồi `clone()` | Các nhánh từ template hiện tại | Muốn tái sử dụng template, template không bị mutate |
| Inject `ObjectProvider<Builder>` | Container resolve prototype mới theo yêu cầu | Factory tạo số lượng client hữu hạn hoặc theo config runtime có kiểm soát |

Không dùng `@Scope("prototype")` cho client facade chỉ nhằm “giải quyết thread safety”. Tạo client mới per request thường làm rối vòng đời pool và không giải quyết shared mutable filter/token provider.

## 8. Singleton client theo từng dependency

Một tổ chức thông dụng:

~~~text
InventoryGateway (application port)
           |
           v
InventoryHttpAdapter (singleton)
           |
           v
inventoryRestClient (singleton)
           |
           v
Configured request factory / connection pool

PriceGateway (application port)
           |
           v
PricingHttpAdapter (singleton)
           |
           v
pricingRestClient (singleton)
           |
           v
Configured request factory / connection pool
~~~

Đặt tên bean rõ ràng, ví dụ `inventoryRestClient`, `pricingWebClient`, giúp dependency injection không mơ hồ:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class InventoryHttpAdapter {
    private final RestClient client;

    public InventoryHttpAdapter(
            @Qualifier("inventoryRestClient") RestClient client) {
        this.client = client;
    }

    public String fetchRaw(String sku) {
        return client.get()
                .uri("/v1/inventory/{sku}", sku)
                .retrieve()
                .body(String.class);
    }
}
~~~

Đây là ví dụ bean selection; trong ứng dụng thực, không nên trả JSON raw trực tiếp vào domain. Adapter cần deserialize thành Integration DTO, validate/map, phân loại status và lỗi như bài về thiết kế tầng tích hợp.

### Không chia sẻ mọi cấu hình chỉ vì có chung runtime

Một số đối tác cần:

- Base URL, token và TLS client certificate riêng.
- Retry policy và deadline khác nhau.
- Proxy/no-proxy routes khác nhau.
- Connection pool limits theo upstream.
- Header và correlation propagation khác nhau.

Có thể chia sẻ codec/ObservationRegistry/event loops trong cùng ứng dụng, nhưng không vô tình chia sẻ credentials hoặc trust material giữa các dependency không cùng trust domain.

## 9. Mỗi request dùng request spec, không sửa global builder

Sau khi build client, mọi thứ phụ thuộc request nên nằm trên request:

~~~java
public String callInventory(
        RestClient inventoryClient,
        String sku,
        String bearerToken,
        String correlationId) {

    return inventoryClient.get()
            .uri("/v1/inventory/{sku}", sku)
            .headers(headers -> {
                headers.setBearerAuth(bearerToken);
                headers.set("X-Correlation-ID", correlationId);
            })
            .retrieve()
            .body(String.class);
}
~~~

Tương tự với WebClient:

~~~java
public Mono<String> callInventoryAsync(
        WebClient inventoryClient,
        String sku,
        String bearerToken) {

    return inventoryClient.get()
            .uri("/v1/inventory/{sku}", sku)
            .headers(headers -> headers.setBearerAuth(bearerToken))
            .retrieve()
            .bodyToMono(String.class);
}
~~~

Các đoạn code minh họa method body; cần các import tương ứng của Spring và Reactor. Không log bearerToken, không nhận token từ input chưa xác thực, và không chuyển Authorization qua redirect sang host khác nếu policy không cho phép.

### Request context trong reactive không tương đương ThreadLocal

Trong Reactor, execution có thể chuyển thread. Với correlation ID hoặc credential phụ thuộc subscriber, dùng Reactor Context hoặc một mechanism propagation được ứng dụng kiểm thử; không dựa vào ThreadLocal thuần để gắn đúng tenant cho mỗi request. Filter nên đọc context tại lúc subscription và tránh giữ request-specific state trong mutable field dùng chung.

## 10. Bean scope không quyết định connection pooling

Hai WebClient bean có thể dùng chung HTTP connector/event loops và có các connection pool do transport quản lý. Ngược lại, một WebClient bean có thể dùng connector riêng được tạo với custom provider.

| Đối tượng | Quyết định điều gì? |
| --- | --- |
| `@Bean` singleton | Có bao nhiêu facade instance trong context |
| `WebClient.Builder` | Cấu hình filters/codecs/default headers/connector |
| `ReactorClientHttpConnector` | Đưa WebClient xuống Reactor Netty |
| `ConnectionProvider` | Pool per endpoint/remote address theo policy |
| `LoopResources` | Nhóm event-loop threads |
| `HttpClient` của Reactor Netty | Transport config, proxy, TLS, timeouts |
| `ClientHttpRequestFactory` của RestClient | Cách thực hiện I/O và pooling tùy implementation |

**Client singleton không tự chứng minh là pool đã bounded.** Phải kiểm tra implementation, số kết nối, pending acquire limit, max idle, proxy, TLS và metrics.

## 11. Reactor Netty: mặc định dùng tài nguyên chia sẻ

Theo tài liệu Spring Framework, Reactor Netty `HttpClient` mặc định thường tham gia **global Reactor Netty resources** gồm event loops và connection pool. Đây là lựa chọn phù hợp cho nhiều ứng dụng vì threads/pool được tái sử dụng.

~~~text
WebClient catalog -----+
                       |
WebClient pricing -----+----> Reactor Netty global HttpResources
                       |          |
WebClient profile -----+          +--> Event loops
                                  +--> Connection pool(s)
                                  +--> TCP/TLS connections
~~~

Khi ứng dụng sống cùng JVM và process kết thúc cùng lifecycle, tài nguyên global thường được dừng theo process. Nhưng môi trường cho phép Spring ApplicationContext đóng/mở trong cùng JVM (WAR, integration test suite, plugin/container embedding) cần chú ý giải phóng tài nguyên thuộc context.

### ReactorResourceFactory do Spring quản lý

Spring Framework có `ReactorResourceFactory` để gắn lifecycle của Reactor Netty resources với ApplicationContext:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.ReactorResourceFactory;

@Configuration(proxyBeanMethods = false)
public class ReactorResourcesConfiguration {

    @Bean
    ReactorResourceFactory reactorResourceFactory() {
        ReactorResourceFactory factory = new ReactorResourceFactory();
        factory.setUseGlobalResources(true);
        return factory;
    }
}
~~~

Trong Spring Boot, **kiểm tra auto-configuration hiện có trước khi tự khai báo bean này** để tránh tạo manager trùng hoặc thay đổi lifecycle mà Boot đang quản lý. Ví dụ dùng để minh họa Spring quản lý tài nguyên global, không khuyến nghị copy nguyên vào mọi Boot project.

**Cảnh báo:** dừng global resources ảnh hưởng **mọi client đang dùng chúng trong JVM**, không chỉ một WebClient bean. Đừng gọi `HttpResources.disposeLoopsAndConnections()` từ một adapter riêng khi ứng dụng vẫn có client khác đang hoạt động.

## 12. Reactor Netty: custom ConnectionProvider có owner rõ

Khi một dependency cần pool riêng, có thể tạo bean provider và để Spring đóng nó:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class PartnerReactiveClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-outbound")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            ConnectionProvider partnerConnectionProvider) {

        HttpClient transport = HttpClient.create(partnerConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return builder
                .baseUrl("https://partner.example")
                .clientConnector(new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

Mẫu trên tạo **một pool dùng chung cho partnerWebClient**. `@Bean(destroyMethod="dispose")` yêu cầu Spring gọi `dispose()` khi context đóng. Theo Reactor Netty, `dispose()` là lời gọi không chờ; nếu cần quan sát việc đóng xong hoặc graceful drain, dùng `disposeLater()` và lifecycle callback phù hợp **ngoài event-loop thread**.

### Những tham số pool cần cân nhắc

| Tham số | Vai trò | Nếu cấu hình sai |
| --- | --- | --- |
| `maxConnections` | Số kết nối tối đa của pool | Quá cao: áp lực socket/upstream; quá thấp: xếp hàng |
| `pendingAcquireMaxCount` | Số request chờ lấy connection | Không giới hạn: hàng đợi lớn, tăng memory/latency |
| `pendingAcquireTimeout` | Thời gian chờ lấy connection | Quá dài: vượt caller deadline |
| `maxIdleTime` | Tuổi idle được phép | Vượt server idle timeout: dễ gặp stale connection |
| `maxLifeTime` | Tuổi tối đa của connection | Không giới hạn: TLS/session cũ tồn tại lâu |
| `evictInBackground` | Dọn connection idle theo lịch | Tốn chi phí, cần đo nhu cầu |
| `metrics` | Metric trạng thái pool | Bật thiếu quan sát: khó tìm pool exhaustion |

Con số 40/80/2 giây/30 giây là ví dụ để thảo luận, không phải thông số mặc định cho mọi hệ thống. Chọn bằng load testing, giới hạn upstream và latency budget. Pool trong HTTP/2 còn chịu semantics multiplexed streams, nên không suy số request đồng thời chỉ từ số connection.

### Khi dùng custom provider nhưng không custom loops

`HttpClient.create(provider)` gắn pool riêng nhưng vẫn có thể dùng event-loop resources được quản lý theo cấu hình Reactor Netty hiện tại. Đóng provider không đồng nghĩa đã dừng các global event loops; không tự đóng chúng nếu không sở hữu.

## 13. Ownership: ai tạo thì ai chịu trách nhiệm đóng?

Một tài nguyên được chia sẻ cần **một owner xác định** và các bên khác chỉ mượn:

~~~text
                 Spring ApplicationContext
                           |
                           v
                 ConnectionProvider bean
                           |
                     owns / disposes
                           |
          +----------------+----------------+
          |                                 |
          v                                 v
  WebClient A (borrows)            WebClient B (borrows)

Shutdown:
1. Ngừng nhận request mới
2. Cho request đang chạy hoàn tất/cancel theo deadline
3. Dừng client workers/observers
4. Dispose ConnectionProvider của owner
5. Spring context kết thúc
~~~

| Tài nguyên | Owner thông thường | Người dùng khác làm gì? |
| --- | --- | --- |
| Boot-managed global Reactor Netty resources | Boot/Spring context hoặc process lifecycle | Không tự dispose từng client |
| Custom `ConnectionProvider` bean | Context/service tạo bean | Client mượn, owner dispose một lần |
| Apache shared connection manager bean | Context tạo manager | Apache clients mượn, không tự đóng manager |
| `ExecutorService` custom | Bean cấu hình executor | Client sử dụng; owner shutdown |
| JDK `HttpClient` | Bean/module tạo client | Request dùng chung; owner shutdown trên JDK phù hợp |
| Response InputStream/DataBuffer | Lời gọi request | Consumer phải đọc/đóng/release/cancel |

**Có hai kiểu “chia sẻ” cần tách:** chia sẻ immutable-ish client facade được cấu hình phù hợp là bình thường; chia sẻ **mutable builder** giữa nhiều đường thực thi đồng thời là rủi ro; chia sẻ transport resource đòi hỏi chính sách và quyền sở hữu rõ ràng.

## 14. Apache HttpClient 5 và RestClient: shared connection manager

Với RestClient dùng Apache HttpClient 5, ta có thể quản lý rõ connection manager và `CloseableHttpClient` qua Spring beans.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class ApachePartnerClientConfiguration {

    @Bean(destroyMethod = "close")
    PoolingHttpClientConnectionManager partnerConnectionManager() {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create().build();
        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(30);
        return manager;
    }

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient(
            PoolingHttpClientConnectionManager partnerConnectionManager) {

        return HttpClients.custom()
                .setConnectionManager(partnerConnectionManager)
                .setConnectionManagerShared(true)
                .build();
    }

    @Bean
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        return builder
                .baseUrl("https://partner.example")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        partnerApacheClient))
                .build();
    }
}
~~~

`setConnectionManagerShared(true)` thông báo connection manager được quản lý bởi **bên ngoài** client; đóng client không tự đóng manager. Vì Spring tạo manager và client thành beans riêng, lifecycle đóng client trước manager phụ thuộc relationship giữa bean definitions và sự quản lý dependencies của container; cần giữ thứ tự đóng khi có custom lifecycle.

### Không đóng hai lần không cần thiết

Nếu bỏ `setConnectionManagerShared(true)`, `CloseableHttpClient` có thể sở hữu và đóng connection manager khi bị close. Khi đó không nên đồng thời để bean manager riêng tự đóng cùng tài nguyên nếu không có lý do/behavior được xác minh. Chọn **một trong hai mô hình ownership**, ghi rõ trong code review.

### Thêm timeout ở đúng tầng

Trong production cần chỉ rõ request-level connect/connection request/response timeout theo Apache HttpClient 5 API và Spring request factory mà ứng dụng sử dụng. Timeout phải nằm trong end-to-end budget; không giả định việc có pool giới hạn sẽ tự tạo timeout cho request.

## 15. JDK HttpClient: tái sử dụng và shutdown theo JDK version

`java.net.http.HttpClient` nên được tái sử dụng để tận dụng kết nối và thiết lập TLS. Ví dụ:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JdkOutboundClientConfiguration {

    @Bean
    HttpClient catalogJdkHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }
}
~~~

**Đặc biệt lưu ý tương thích JDK:** trong Java 21+, `HttpClient` có `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)` và `isTerminated()`. **Java 11/17 không có cùng lifecycle API này**. Không chép `@Bean(destroyMethod="close")` cho ứng dụng Java 17 rồi giả định compile hoặc đóng tài nguyên giống Java 21.

Với Java 21+, có thể xây chính sách shutdown có deadline:

~~~java
public static void stopClient(java.net.http.HttpClient client) {
    client.shutdown(); // Không nhận request mới.
    try {
        boolean finished =
                client.awaitTermination(java.time.Duration.ofSeconds(5));
        if (!finished) {
            client.shutdownNow(); // Best effort.
        }
    } catch (InterruptedException interrupted) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Code minh họa trên **chỉ áp dụng JDK 21+**; cần gắn `stopClient` vào lifecycle owner qua một wrapper/bean callback có kiểm soát. Không gọi stopClient từ từng request. `shutdownNow()` là best effort và không bảo đảm hủy mọi operation ngay lập tức.

### JDK response stream là tài nguyên per-request

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Đọc hoặc discard body theo contract.
}
~~~

Nếu `BodyHandlers.ofInputStream()` được dùng mà body không được đọc đến EOF hoặc đóng, JDK HttpClient có thể không giải phóng đúng mọi tài nguyên/connection; shutdown chờ request hoàn tất cũng có thể bị kẹt. Với `BodyHandlers.ofString()` hoặc `ofByteArray()`, body thường đã được tiêu thụ để tạo giá trị, nhưng cần giới hạn kích thước phù hợp.

## 16. Executor riêng và thread resources

Ngoài pool HTTP, một ứng dụng có thể tự tạo `ExecutorService` cho JDK HttpClient hoặc tác vụ blocking:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.net.http.HttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExecutorBasedHttpClientConfiguration {

    @Bean(destroyMethod = "shutdown")
    ExecutorService httpClientExecutor() {
        return Executors.newFixedThreadPool(8);
    }

    @Bean
    HttpClient asyncJdkHttpClient(ExecutorService httpClientExecutor) {
        return HttpClient.newBuilder()
                .executor(httpClientExecutor)
                .build();
    }
}
~~~

Đây là ví dụ minh họa, cần điều chỉnh shutdown sequencing: **client phải dừng nhận operation và hoàn tất tác vụ trước khi shutdown executor**. Nếu executor bị dừng sớm, các operation đang chạy có thể không hoàn thành. Trong JDK 21+, owner có thể dùng một lifecycle component/wrapper để orchestrate shutdown client rồi executor. Tránh tự tạo `Executors.newCachedThreadPool()` hoặc scheduler per request.

Trong reactive, không xử lý I/O blocking trên Reactor Netty event loops. Khi phải làm file I/O/JDBC/blocking, dùng scheduler hoặc tầng xử lý riêng có bounded concurrency và cancellation phù hợp, tránh tạo thread không giới hạn.

## 17. Vòng đời response: connection chỉ được tái sử dụng khi body được xử lý đúng

Một connection pool khỏe có thể vẫn bị cạn nếu application liên tục lấy response nhưng không tiêu thụ/giải phóng body.

~~~text
Request 1 -> acquire connection -> response headers
                                   |
                                   v
                           Body chưa consume
                                   |
                                   v
                         Connection chưa release

Request 2 -> acquire connection -> ...
Request 3 -> acquire connection -> ...
...
Pool active == maxConnections
Pending acquire queue tăng
Latency tăng, timeout hàng loạt
~~~

| Client API | Cách thông dụng để xử lý body | Rủi ro |
| --- | --- | --- |
| RestClient `retrieve().body(Class)` | Framework giải mã và kết thúc response | Không hợp với streaming rất lớn nếu decode vào byte[]/String |
| RestClient `exchange(...)` | Caller điều khiển raw response trong callback | Không trả stream ra ngoài callback khi response đã đóng |
| WebClient `retrieve().bodyToMono(T)` | Pipeline tiêu thụ body khi được subscribe | Không subscribe/cancel hoặc giữ stream sai cách |
| WebClient `exchangeToMono/Flux` | Xử lý response và body trong handler | Tránh giữ `ClientResponse` vượt ra ngoài lifecycle |
| JDK `BodyHandlers.ofInputStream()` | Đọc tới EOF hoặc đóng InputStream | Không đóng stream gây giữ connection và kẹt shutdown |
| Apache `executeOpen(...)` | Response có quyền quản lý thủ công | Phải đóng response; ưu tiên response handler khi phù hợp |

### WebClient: chọn API quản lý body rõ ràng

~~~java
public Mono<String> fetchName(WebClient client) {
    return client.get()
            .uri("/v1/name")
            .retrieve()
            .bodyToMono(String.class);
}
~~~

Nếu cần biết status để chọn cách giải mã:

~~~java
public Mono<String> fetchWithStatus(WebClient client) {
    return client.get()
            .uri("/v1/name")
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(String.class);
                }
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Partner HTTP " + response.statusCode())));
            });
}
~~~

Các đoạn code này minh họa method body; chúng cần import WebClient/Mono và được gọi trong reactive pipeline. Với `retrieve()`, mặc định HTTP error status được xử lý bằng WebClientResponseException nếu không có handler tùy chỉnh. Với `exchangeToMono`, application có quyền chọn cách đọc body, nhưng phải giữ trách nhiệm tiêu thụ hoặc release đúng.

### Cancellation cũng là đường giải phóng

Khi downstream cancel:

- Hủy subscription, không tiếp tục phát request nếu chưa cần.
- Đừng nuốt `CancellationException` rồi tự tạo fallback HTTP call mới.
- Trả lại/đóng connection theo transport semantics; có trường hợp stream HTTP/2 bị reset.
- Với DataBuffer được lấy ra để tự xử lý, release theo lifecycle và API version.
- Đóng stream/file/channel và dọn temporary resources.

**Khác biệt quan trọng:** client facade tái sử dụng lâu dài nhưng body stream **không** được chia sẻ giữa nhiều request hoặc giữ vô hạn qua cache/bean singleton.

## 18. Stateful filter và interceptor: thread-safe hay không?

Client được build có thể dùng chung; các filter/interceptor mà bạn cung cấp cũng sẽ được dùng lại, vì vậy trạng thái bên trong chúng cần được quản lý cẩn thận.

Ví dụ sai:

~~~java
public final class UnsafeTokenFilter {
    private String lastToken;

    public ExchangeFilterFunction filter() {
        return (request, next) -> {
            // Shared mutable state: token của user khác có thể thay thế.
            lastToken = request.headers().getFirst("Authorization");
            return next.exchange(request);
        };
    }
}
~~~

Filter trên ghi credential của request vào field dùng chung. Dù chỉ để log/debug, nó có nguy cơ leak, data race và giữ credential trong memory. Thay vì state dùng chung, làm việc với local variables và một token provider được thiết kế thread-safe.

### Ví dụ WebClient filter không giữ state request trong field

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

public static ExchangeFilterFunction correlationIdFilter() {
    return (request, next) -> {
        String existing =
                request.headers().getFirst("X-Correlation-ID");
        if (existing != null) {
            return next.exchange(request);
        }
        ClientRequest updated = ClientRequest.from(request)
                .header("X-Correlation-ID", "integration-default")
                .build();
        return next.exchange(updated);
    };
}
~~~

Đây là filter đơn giản để minh họa immutable request copy; **không dùng cùng một correlation ID cố định cho mọi request trong production**. Một hệ thống thực phải lấy ID hiện tại từ context/request hoặc tạo ID riêng, bảo đảm không trùng lặp và không làm lộ dữ liệu nhạy cảm.

### Vấn đề filter order

Nếu đăng ký nhiều filters:

~~~text
Caller -> TraceFilter -> AuthFilter -> RetryFilter -> Transport
~~~

Trace có thể thấy một request logic gồm nhiều attempts, trong khi retry filter thấy từng attempt. Đổi thứ tự có thể khiến tracing/metrics khác nghĩa hoặc khiến retry replay request trước khi token được refresh. Cần ghi nhận thứ tự và test end-to-end; không tích lũy filters nhiều lần do builder bị tái sử dụng.

## 19. RestClient interceptor, observation và builder customization

Spring Boot hỗ trợ `RestClientCustomizer` hoặc `WebClientCustomizer` cho tùy chỉnh mang tính ứng dụng. Tùy chỉnh có thể áp dụng cho các builders do container cung cấp.

Ví dụ customizer RestClient **cho Spring Boot 3.2–3.5**:

~~~java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class GlobalRestClientConfiguration {

    @Bean
    RestClientCustomizer partnerUserAgentCustomizer() {
        return builder -> builder.defaultHeader(
                "User-Agent", "integration-service/1");
    }
}
~~~

**Lưu ý theo version:** Spring Boot 4 dùng package `org.springframework.boot.restclient.RestClientCustomizer`, khác với `org.springframework.boot.web.client.RestClientCustomizer` của Boot 3.2–3.5. Cần điều chỉnh import và dependencies đúng release; không trộn ví dụ hai major versions. Cùng nguyên tắc áp dụng cho các HTTP client customizer API khác.

### Chỉ dùng customizer global cho thuộc tính thật sự global

Phù hợp:

- User-Agent chung.
- ObservationRegistry hoặc trace propagation chung.
- Codec/JSON config đã được phê duyệt.
- Tùy chỉnh kết nối/timeout mặc định theo policy tổ chức.

Không phù hợp:

- Authorization của một đối tác riêng.
- Client certificate/key của một partner.
- Base URL cụ thể.
- Request ID hoặc tenant ID của caller hiện tại.
- Rate limit/retry riêng cho một endpoint có tác động ghi.

Một `RestClientCustomizer` áp dụng cho tất cả builder có thể khiến credential hoặc filter nhạy cảm xuất hiện ở client không liên quan. Ưu tiên tùy chỉnh **hẹp nhất có thể**.

## 20. Mutation sau build: client mới, không thay đổi client cũ

Spring Framework hỗ trợ `WebClient.mutate()`:

~~~java
WebClient original = WebClient.builder()
        .baseUrl("https://catalog.example")
        .build();

WebClient specialized = original.mutate()
        .defaultHeader("X-Client-Variant", "reporting")
        .build();
~~~

`specialized` là client khác; `original` không bị đổi cấu hình. Tuy nhiên, hai client có thể vẫn chia sẻ cùng connector, filters, resource factory hoặc pool được tham chiếu. Tạo biến thể client không đồng nghĩa tạo transport biệt lập.

Với RestClient, có cơ chế `mutate()` trong các phiên bản Spring Framework phù hợp; luôn kiểm tra API thực tế của version trước khi sử dụng. Nếu muốn tránh phụ thuộc vào mutate, có thể tạo named clients từ builder prototype đã được auto-configure.

### Anti-pattern: mutate/new client mỗi request

~~~java
public Mono<String> call(WebClient client, String token) {
    WebClient temporary = client.mutate()
            .defaultHeader("Authorization", "Bearer " + token)
            .build();
    return temporary.get()
            .uri("/v1/resource")
            .retrieve()
            .bodyToMono(String.class);
}
~~~

Nếu chỉ cần token của request, dùng `headers(...)` trên request hoặc filter đọc Reactor Context. Không tạo wrapper mỗi lần gọi và không đưa token người dùng thành cấu hình mặc định của client được lưu lại.

## 21. Shutdown: dừng nhận việc mới trước khi đóng pool

Một quy trình đóng ứng dụng đáng tin cậy:

~~~text
SIGTERM / Spring context closing
              |
              v
    Inbound traffic stop / readiness false
              |
              v
    Stop scheduling NEW outbound calls
              |
              v
    Drain/cancel in-flight work with deadline
              |
              v
    Close response bodies and client workers
              |
              v
    Dispose owned connection pools/executors
              |
              v
    Stop owned event loops / close context
~~~

Trong hệ thống có Kubernetes, graceful termination cần kết hợp thời gian drain của load balancer/ingress, Spring shutdown timeout và application-level deadline. Không đặt shutdown timeout ngắn hơn thời gian hệ thống cần để đóng và giải phóng kết nối, nhưng cũng không để shutdown treo vô hạn.

### SmartLifecycle, DisposableBean, @PreDestroy

Spring hỗ trợ nhiều cơ chế:

| Cơ chế | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| `@Bean(destroyMethod="close")` | Resource có close() rõ ràng | Owner bean phải duy nhất |
| `@Bean(destroyMethod="dispose")` | Reactor Netty provider dùng dispose() | dispose không nhất thiết chờ hoàn tất |
| `@PreDestroy` | Cleanup custom đơn giản | Đừng block event loop; giữ bounded wait |
| `DisposableBean` | Cần logic destroy có thứ tự nội bộ | Tránh duplicate cleanup với destroyMethod |
| `SmartLifecycle` | Cần quản lý start/stop và phase | Stop theo phase, test in-flight drain |
| `ReactorResourceFactory` | Gắn Reactor Netty resources với context | Kiểm tra global/custom config và Boot auto-config |

**Shutdown phải idempotent.** Resource có thể nhận cleanup khi Spring context đóng hoặc khi test thất bại; gọi close/dispose lần thứ hai không nên tạo lỗi làm che nguyên nhân ban đầu. Nhưng không mặc định mọi third-party API có idempotence giống nhau: kiểm tra docs/version.

### Đừng block Reactor event-loop để đợi dispose

Một số API như `disposeLater().block()` dùng trong shutdown thread có thể hợp lý nếu cần đợi bounded. Tuy nhiên, gọi `block()` từ thread Reactor Netty non-blocking sẽ gây lỗi hoặc deadlock. Trường hợp cần chờ shutdown, thực hiện trong callback lifecycle do Spring quản lý trên thread phù hợp.

## 22. Resource ownership khi có nhiều ApplicationContext

Trong integration tests hoặc môi trường nhúng, nhiều context có thể cùng sống trong một JVM:

~~~text
JVM process
   |
   +--> Spring Context A -- WebClient A --+
   |                                      |
   +--> Spring Context B -- WebClient B --+--> Reactor global resources
   |                                      |
   +--> Spring Context C -- WebClient C --+
~~~

Nếu Context A tự gọi `HttpResources.disposeLoopsAndConnections()` khi đóng, nó có thể làm B và C mất tài nguyên dù vẫn hoạt động. Đây là lý do cần phân biệt **process-owned global resources** và **context-owned custom resources**.

Hướng xử lý:

- Ưu tiên để framework/Boot quản lý global resources khi phù hợp.
- Nếu nhiều context cần độc lập, tạo `ReactorResourceFactory` với `useGlobalResources=false` và cấp resources riêng cho từng context theo Spring docs.
- Đảm bảo connector thực sự sử dụng resource factory do context đó sở hữu.
- Test việc đóng một context không làm hỏng client của context khác.
- Không dùng static singleton tùy ý để giữ pool ngoài vòng đời Spring context nếu không có owner process rõ ràng.

### Custom resource factory độc lập với global

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.ReactorResourceFactory;

@Bean
ReactorResourceFactory isolatedReactorResources() {
    ReactorResourceFactory factory = new ReactorResourceFactory();
    factory.setUseGlobalResources(false);
    return factory;
}
~~~

Ví dụ trên chỉ cho thấy cách **tạo resource factory**; để có isolation thật, phải wiring `ReactorClientHttpConnector(resourceFactory, mapper)` tới client cần cô lập, và tránh cấu hình Boot global factory trùng. Nếu dùng mapper để tạo HttpClient, cần bảo đảm nó không vô tình quay lại global provider.

## 23. Configuration refresh, TLS certificate rotation và pool

Khi base URL, CA/truststore, client certificate hoặc proxy thay đổi, việc chỉ thay property trong Spring Environment **không bảo đảm** mọi connection hiện có lập tức dùng cấu hình mới.

### Những lớp có thể giữ cấu hình cũ

- Builder đã build ra client singleton.
- RestClient request factory hoặc WebClient connector.
- Apache/Netty connection pool.
- SSLContext, key manager và cached TLS sessions.
- Proxy routes và DNS cache.
- Token provider giữ secret đã cache.

Ví dụ, thay client certificate nhưng tiếp tục reuse TCP/TLS session cũ có thể khiến request gửi đi mà không handshake lại. Muốn rotation có hiệu lực, cần kế hoạch tạo TLS context mới, cập nhật client/transport và drain connection cũ theo chính sách.

### Quy trình rotation khuyến nghị

1. Chuẩn bị trust overlap/certificate mới, phối hợp với upstream.
2. Tạo hoặc cập nhật TLS material theo cơ chế framework hỗ trợ.
3. Nếu connector không hỗ trợ reload in place, tạo client/transport resource mới.
4. Chuyển request mới sang client mới bằng cơ chế an toàn và giới hạn.
5. Cho request cũ hoàn tất hoặc cancel theo deadline.
6. Dispose **chỉ** pool cũ do component sở hữu.
7. Quan sát handshake failure, error rate và pool metrics trong thời gian chuyển.

Không cần tạo client mới cho **mỗi request** để “bắt” certificate mới. Cần một workflow rotation rõ ràng theo vòng đời resource.

## 24. Không để tài nguyên sống lâu hơn hoặc ngắn hơn consumer

Hai lỗi đối xứng:

**Resource chết quá sớm:** đóng ConnectionProvider trong một adapter, nhưng một WebClient khác vẫn đang dùng. Request sau đó lỗi acquire connection dù client bean vẫn tồn tại.

**Resource sống quá lâu:** tạo provider/executor trong constructor mà không đăng ký destroy callback. Sau khi context test đóng, socket/thread vẫn còn, test suite dần dùng hết file descriptors hoặc giữ JVM không thoát.

~~~text
Quá sớm:
WebClient A ------+
                  +--> Shared pool -- closed by A while B is alive
WebClient B ------+                           X

Quá muộn:
Spring context CLOSED
       |
       +--> Unmanaged pool still alive
       +--> Unmanaged executor still alive
       +--> Idle sockets still open
~~~

**Cách kiểm tra ownership:** với mỗi resource, trả lời được: Ai tạo? Ai được sử dụng? Ai gọi close/dispose? Khi nào? Nếu close thất bại thì ai ghi nhận? Có thể tạo lại không? Nếu chưa trả lời được, lifecycle chưa rõ.

## 25. Không lẫn lộn lazy initialization, lazy HTTP execution và subscription

Có nhiều kiểu “lazy”:

- **Spring lazy bean:** client bean chưa được tạo tới khi được resolve.
- **JDK HttpClient sendAsync:** tạo asynchronous HTTP operation sau khi được gọi.
- **WebClient Mono/Flux:** mô tả tác vụ, thường chỉ gọi HTTP khi được subscribe.
- **Connection pool lazy:** connector/pool có thể chưa mở socket cho tới request đầu tiên.

~~~text
Spring @Bean created
        |
        v
WebClient built
        |
        v
Mono<?> request description
        |
      subscribe()
        |
        v
Transport acquires connection
        |
        v
HTTP request sent
~~~

**Xây một bean WebClient không chứng minh endpoint đã khỏe.** Nếu cần kiểm tra readiness hoặc eager connection, thực hiện health check riêng với timeout và không phụ thuộc constructor/bean creation vô hạn. Đừng gửi HTTP request trong singleton constructor vì nó có thể làm cả Spring context startup bị giữ lại khi upstream chậm.

### Không subscribe bên trong adapter chỉ để kích hoạt request

~~~java
// Anti-pattern: tạo công việc nền không gắn với cancellation của caller.
public void start(WebClient client) {
    client.get().uri("/v1/status")
            .retrieve().bodyToMono(String.class)
            .subscribe();
}
~~~

Nếu tác vụ thực sự là background refresh, nó cần owner riêng, scheduler, metrics, retry/deadline, cancellation và shutdown. Với request-response bình thường, trả Mono cho caller để caller quyết định subscription và quản lý lifecycle.

## 26. Backpressure, streaming và body buffer limits

Khi nhận file lớn hoặc stream dài:

- Tránh `bodyToMono(byte[].class)` nếu size không được giới hạn.
- Dùng DataBuffer streaming khi cần, release đúng một lần.
- Thiết lập codec buffer limit phù hợp; không nâng maxInMemorySize lên rất lớn để che thiếu streaming.
- Không collectList() vô hạn trên Flux có thể không kết thúc.
- Với SSE/streaming dài, quản lý cancellation khi client ngắt kết nối.
- Phân biệt idle timeout, response timeout và overall deadline cho stream.

Một WebClient bean singleton có thể xử lý nhiều stream cùng lúc; memory pressure phụ thuộc số stream đang hoạt động và chiến lược buffering. Pool đủ lớn mà consumer xử lý chậm vẫn có thể gây OOM nếu không có backpressure/concurrency limit.

### HTTP/2 multiplexing thay đổi cách tính “kết nối”

HTTP/2 cho phép nhiều stream trên một connection. Khi thiết kế pool và metrics, số connection không luôn tương ứng số request đồng thời. Một số thư viện có allocation strategy riêng cho HTTP/2; cần theo dõi active streams, pending acquisitions và limits từ server, không chỉ `maxConnections`.

## 27. Metrics và dấu hiệu rò tài nguyên

Các dấu hiệu đáng quan sát:

| Chỉ số/triệu chứng | Khả năng nguyên nhân |
| --- | --- |
| Active connections tăng liên tục | Response body không release, request quá chậm, upstream treo |
| Pending acquires tăng | Pool quá nhỏ, body giữ connection, upstream quá chậm |
| Pool acquire timeout | Pool exhaustion hoặc concurrency vượt budget |
| Idle connections tăng không giảm | maxIdle/eviction chưa phù hợp |
| Thread count tăng theo request | Tạo executor/event loop mới per request |
| Open file descriptors tăng | Socket/stream/file không đóng hoặc pool không dispose |
| Context tests chạy càng lâu càng chậm | Pool/executor từ context cũ còn sống |
| 5xx/timeout tăng sau TLS rotation | Socket TLS cũ, client/pool chưa cập nhật |
| CPU cao dù traffic thấp | Scheduler/evict tasks/loops còn sống |
| Same partner rate limit xảy ra đồng loạt | Quá nhiều client/pool không có bulkhead chung |

Reactor Netty có các metrics `reactor.netty.connection.provider.*` khi bật integration Micrometer. Theo dõi active, idle, total, pending và pending acquire time. Với Apache HttpClient, có thể lấy stats từ connection manager. Với JDK HttpClient, public API không cung cấp cùng một bộ pool metrics như Reactor Netty; cần dùng JFR/OS metrics và telemetry ứng dụng theo khả năng runtime.

### Metric tag phải có cardinality thấp

Nên dùng `dependency`, `endpointTemplate`, `clientName`, `statusClass`, `errorCategory`; tránh gắn userId, SKU, URL đầy đủ chứa query, token hoặc tenant ID không được phê duyệt. Resource leak debugging không nên làm lộ secret.

## 28. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tạo WebClient/RestClient + pool mới cho mỗi request | Dư thread/socket và mất connection reuse | Tạo client bean theo dependency, pool có owner |
| Inject prototype builder vào singleton rồi mutate liên tục | Cấu hình lẫn nhau, race condition | Clone hoặc ObjectProvider, build một lần |
| Cho client A và B chia sẻ token default mutable | Rò credential cross-tenant/dependency | Header per request/token provider đúng scope |
| Coi mọi client bean là pool riêng | Dự báo tải sai | Xác định actual connector/provider/manager |
| Tự dispose global HttpResources từ một adapter | Làm hỏng những client khác | Để context/process owner quản lý |
| Custom provider không có destroy callback | Rò pool và socket sau shutdown | @Bean destroyMethod hoặc lifecycle owner |
| Đóng Apache manager khi còn client đang dùng | Request sau lỗi | Shared manager có owner riêng, close đúng thứ tự |
| Dùng JDK 21 close API trên Java 17 | Không compile | Kiểm tra JDK version và lifecycle API |
| Không đóng InputStream/JDK body | Kẹt connection và shutdown | try-with-resources/consume body |
| Không release DataBuffer khi tự quản lý | Rò pooled/direct memory | Dùng DataBufferUtils và test cancel |
| Tạo executor trong constructor không đăng ký Spring | JVM giữ thread sau context close | Executor bean với shutdown chính xác |
| Chỉ dùng connect timeout | Response body có thể treo | Response + total deadline + cancellation |
| Bật retry tại nhiều tầng không tính tổng | Request amplification | Một retry budget end-to-end |
| Tắt TLS validation để “fix” lỗi | Có nguy cơ MITM | Cấu hình CA/SAN/mTLS đúng |
| Refresh property mà không thay client/pool | TLS/proxy/URL cũ vẫn được sử dụng | Rotation workflow có drain |
| Dùng @RequestScope cho outbound pool | Tạo tài nguyên theo inbound request | Singleton resource owner |
| Không kiểm tra close khi test | Leak ẩn qua nhiều test contexts | Lifecycle tests và metrics |

## 29. Kiểm thử builder isolation và lifecycle

Một test tốt cần xác minh **cấu hình của client A không ảnh hưởng client B**, đồng thời kiểm tra ownership/resource cleanup.

### Unit test WebClient builder clone không lẫn base URL

Test dưới dùng fake `ExchangeFunction`; không gửi request ra mạng:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

class WebClientBuilderIsolationTest {
    @Test
    void clientsBuiltFromClonesKeepDifferentBaseUrls() {
        List<URI> visited = new CopyOnWriteArrayList<>();
        ExchangeFunction fake = request -> {
            visited.add(request.url());
            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .body("ok")
                    .build());
        };

        WebClient.Builder template =
                WebClient.builder().exchangeFunction(fake);

        WebClient catalog = template.clone()
                .baseUrl("https://catalog.example")
                .build();

        WebClient pricing = template.clone()
                .baseUrl("https://pricing.example")
                .build();

        assertEquals("ok", catalog.get().uri("/v1/items")
                .retrieve().bodyToMono(String.class).block());
        assertEquals("ok", pricing.get().uri("/v1/prices")
                .retrieve().bodyToMono(String.class).block());

        assertEquals(
                URI.create("https://catalog.example/v1/items"),
                visited.get(0));
        assertEquals(
                URI.create("https://pricing.example/v1/prices"),
                visited.get(1));
    }
}
~~~

Ở đây `block()` chỉ được dùng trong **unit test** chạy thread test bình thường, không phải gợi ý block trong reactive production event loop. Test này chứng minh base URL isolation, không chứng minh TLS/pool lifecycle hoặc concurrency trong thực tế.

### Ma trận integration test gợi ý

| Kịch bản | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| RestClient prototype builder | Tạo hai named client beans | Base URL/headers riêng |
| Shared mutable builder | Cố tình build A/B từ builder bị mutate | Test phát hiện cấu hình B làm sai behavior dự kiến |
| WebClient filter isolation | Fake ExchangeFunction ghi request headers | Không có Authorization của tenant khác |
| Concurrent requests | N request A/B xen kẽ | Không đua cấu hình hoặc rò context |
| Connection reuse | Mock server giữ keep-alive | Không tạo TCP mới không cần thiết |
| Pool saturation | maxConnections nhỏ, slow responses | Pending acquire limit/timeout được áp |
| Body leak | Không tiêu thụ response có chủ đích trong test lỗi | Metric active/pending phản ánh, test behavior cleanup |
| Cancellation | Cancel Mono giữa response stream | DataBuffer/connection được giải phóng |
| Context close | Đóng ApplicationContext | Custom pool/executor không còn hoạt động |
| Two contexts | Đóng context A trong khi B còn sống | B tiếp tục request được nếu sở hữu resource độc lập |
| TLS rotation | Thay CA/client certificate | Kết nối mới dùng TLS context mới |
| Apache shared manager | Hai client cùng manager, đóng một client | Manager sống đến owner close |
| JDK 21 shutdown | Request đang chạy + body stream | Termination đúng deadline theo policy |
| Retry/fallback | 503 rồi retry/fallback | Không làm breaker đếm success giả |

### Đừng dùng mock đơn thuần cho mọi lifecycle test

Fake `ExchangeFunction` kiểm tra URL/filter/map rất tốt nhưng không mở socket, không tạo pool và không thể phát hiện leak connection thật. Cần một mock HTTP server hoặc local TLS server và đo resources thực tế trong integration tests. Với Reactor Netty, có thể dùng metrics từ ConnectionProvider; với JDK/Apache, kiểm tra kết thúc request, đóng stream và release manager qua API tương ứng.

## 30. Checklist trước khi production

- [ ] Xác định named client theo từng upstream dependency.
- [ ] Client facade là bean được tái sử dụng; không tạo mới per request.
- [ ] Builder stateful chỉ dùng khi cấu hình; dùng prototype, clone hoặc ObjectProvider đúng cách.
- [ ] Không mutate cùng builder giữa các thread; không giữ token/tenant trong defaultHeader dùng chung.
- [ ] Phân biệt Bean singleton và thực tế pool/event loops có thể được chia sẻ.
- [ ] Mỗi pool/connection manager/executor có owner rõ ràng và cleanup callback.
- [ ] Không dispose global Reactor Netty resources từ adapter riêng.
- [ ] Nếu dùng custom provider, giới hạn maxConnections, pendingAcquireMaxCount và acquire timeout.
- [ ] Nếu dùng Apache shared manager, setConnectionManagerShared và close theo đúng ownership.
- [ ] Nếu dùng JDK client, kiểm tra API shutdown theo version JDK.
- [ ] Response InputStream/DataBuffer được consume/close/release cả khi error/cancel.
- [ ] Connect, response, pool acquire và overall deadlines được thiết lập nhất quán.
- [ ] Retry/circuit breaker/fallback có budget và không nhân attempts ngoài kiểm soát.
- [ ] TLS/SSL bundle, proxy, credential và base URL đúng trust domain của dependency.
- [ ] ApplicationContext shutdown có drain, bounded wait và stop resource đúng thứ tự.
- [ ] Rotation certificate/proxy/URL có plan thay/đóng transport resources.
- [ ] Quan sát active/idle/pending connections, open sockets, thread count và latency.
- [ ] Có test concurrency, tenant isolation, body cleanup, context close và resource leak.

## 31. Bài tập thực hành

**Tình huống:** Một ứng dụng Spring Boot gọi ba dịch vụ:

- **Catalog API:** 200 requests/giây, response nhỏ, public read-only, cần connection reuse.
- **Payment API:** 20 requests/giây, mTLS client certificate riêng, yêu cầu timeout nghiêm ngặt và retry thận trọng.
- **Recommendation API:** 100 requests/giây, WebClient reactive, có thể fallback khi upstream unavailable.

Hiện tại nhóm triển khai một singleton `WebClient.Builder` trong `@Service`, mỗi request gọi `baseUrl(...)`, `defaultHeader("Authorization", ...)`, `filter(...)` rồi `build()`. Đồng thời, mỗi request tạo `ConnectionProvider.builder("pool").build()`. Sau vài giờ, số threads và open sockets tăng mạnh; một số request payment dùng sai token của catalog.

**Yêu cầu:**

1. Phân tích ít nhất ba nguyên nhân kỹ thuật của sự cố.
2. Thiết kế bean/transport/pool ownership cho từng dependency.
3. Chỉ ra phần nào nên global customizer và phần nào phải riêng theo partner.
4. Thiết kế authentication propagation và TLS isolation tránh lẫn credential.
5. Đề xuất max pool/pending queue ban đầu và các metrics dùng để điều chỉnh sau load test.
6. Viết chính sách shutdown context và rotation client certificate.
7. Đề xuất tối thiểu năm test tự động để ngăn tái diễn lỗi.

**Hướng giải:**

- Nguyên nhân chính: builder bị mutate giữa các request, token mặc định bị tích lũy/ghi đè, pool mới per request không có owner/lifecycle.
- Tạo ba named client beans từ prototype builders tại startup. WebClient/RestClient facade được tái sử dụng; payment dùng TLS bundle riêng, token provider đúng scope; catalog không nhận credential payment.
- Catalog/recommendation có thể chia sẻ event loops do Spring quản lý; payment cân nhắc pool riêng với giới hạn được đo bằng tải thật.
- Correlation ID và user/tenant token đưa vào request hoặc Reactor Context, không đưa vào mutable field của builder/filter.
- Pool limits không có một số đúng chung; chọn giới hạn ban đầu theo request concurrency, upstream capacity và latency, sau đó đo active/idle/pending/acquire timeout.
- Tại shutdown, ngừng request mới, drain/cancel, đóng response bodies, dispose đúng pool owner; không dừng global resources trong adapter.
- Tests gồm base URL isolation, token isolation concurrent, pool saturation, body cancellation, context close và TLS rotation.

## 32. Câu hỏi tự kiểm tra

1. Singleton bean và connection pool có phải cùng một khái niệm không?
2. Vì sao WebClient.Builder là prototype nhưng inject vào singleton field vẫn có thể gây race?
3. Khác biệt giữa clone builder và ObjectProvider.getObject() là gì?
4. Tại sao RestClient/WebClient sau build thường được tái sử dụng?
5. Tại sao không gắn bearer token của caller vào defaultHeader của shared builder?
6. Khi nào WebClient.create() có thể bỏ lỡ cấu hình Spring Boot?
7. Đóng custom ConnectionProvider có đồng nghĩa đóng global event loops không?
8. Ai nên gọi dispose khi nhiều WebClient cùng mượn một pool?
9. Apache setConnectionManagerShared(true) thay đổi ownership như thế nào?
10. Java 17 có cùng HttpClient.close()/shutdown() như Java 21 không?
11. Vì sao BodyHandlers.ofInputStream() đòi hỏi close/consume body?
12. Một response 200 có thể vẫn gây pool exhaustion không?
13. Vì sao filter có mutable field giữ token là không an toàn?
14. Khi Spring context A đóng, chuyện gì xảy ra nếu nó dispose global Reactor resources mà B cũng dùng?
15. Tại sao cập nhật SSL bundle không tự thay certificate cho connection đang mở?
16. Khi nào cần SmartLifecycle thay vì destroyMethod đơn giản?
17. Vì sao unit test bằng fake ExchangeFunction chưa phát hiện được socket leak?
18. Nên theo dõi các metric nào để tìm pool exhaustion?
19. Vì sao không nên subscribe() bên trong adapter request-response chỉ để kích hoạt HTTP call?
20. Tại sao HTTP/2 làm số connection không phản ánh trực tiếp concurrency?

**Đáp án gợi ý:** (1) Không; bean scope quyết định facade instance, pooling thuộc transport. (2) Prototype chỉ resolve một lần khi inject vào singleton; field vẫn cùng một builder bị mutate. (3) Clone tạo nhánh từ template hiện tại; ObjectProvider yêu cầu container tạo builder prototype mới. (4) Để giữ cấu hình ổn định và tái dùng connector/pool/TLS sessions. (5) Dễ rò token cross-tenant hoặc race. (6) Không dùng builder Boot auto-configure/customizers. (7) Không; pool và event loops có owner khác nhau. (8) Owner của resource, thường Spring context, không phải từng consumer. (9) Client không sở hữu/đóng shared manager; caller/owner quản lý. (10) Không; các lifecycle API đó được giới thiệu ở JDK 21. (11) Giải phóng connection và tránh shutdown bị chặn. (12) Có, nếu body không được consume/release. (13) Dữ liệu request chạy xen kẽ có thể ghi đè nhau. (14) Có thể làm B mất tài nguyên trong khi B còn chạy. (15) Existing TLS session/socket vẫn sống và cần refresh/drain có kế hoạch. (16) Khi cần stop theo phase hoặc drain/cancellation có thứ tự. (17) Không dùng socket/pool thật. (18) Active, idle, total, pending, pending acquisition time, thread/open descriptors. (19) Mất ownership, cancellation và error handling của caller. (20) HTTP/2 multiplex nhiều streams trên một connection.

## Tài liệu tham khảo

- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): builder prototype, stateful customizations, RestClient/WebClient và SSL.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): immutable WebClient, mutate, connector và Reactor resources.
- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): ExchangeFilterFunction, filter ordering và resource lifecycle.
- [Spring Framework — WebClient Exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `retrieve()`, `exchangeToMono()` và response body.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): ConnectionProvider, pooling metrics, dispose và timeouts.
- [Reactor Netty — ConnectionProvider API](https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html): `dispose()`, `disposeLater()` và pool owner.
- [Apache HttpClient 5 — HttpClientBuilder](https://hc.apache.org/components/httpcomponents-client-5.5.x/5.5.2/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): shared connection manager ownership.
- [Oracle JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connection reuse, `close()`, `shutdown()` và body stream warnings.
- [Spring Framework — Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html): singleton/prototype lifecycle và injection semantics.

**Ghi nhớ:** Builder là đối tượng **có trạng thái dùng trong cấu hình**, client đã build là facade **được tái sử dụng**, còn pool, executor, event loop và response body là **tài nguyên cần ownership và lifecycle rõ ràng**. Chia sẻ đúng mức giúp giảm TCP/TLS handshakes và áp lực tài nguyên; chia sẻ sai builder/credential hoặc đóng nhầm pool có thể làm lỗi lan giữa nhiều dependency. Mọi đường đi thành công, lỗi, cancellation, context shutdown và certificate rotation đều phải được thiết kế và kiểm thử.
