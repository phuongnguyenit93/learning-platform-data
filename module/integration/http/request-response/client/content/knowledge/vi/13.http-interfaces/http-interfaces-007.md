# Xử lý lỗi, timeout và quan sát thông qua client nền trong HTTP Interface

Trong Spring, **HTTP Interface** cho phép định nghĩa một đối tác HTTP bằng một Java interface: khai báo **@HttpExchange**, **@GetExchange**, **@PostExchange** và tham số URL, header, body thay vì viết lặp lại các lệnh gửi HTTP. Tuy nhiên, interface chỉ mô tả **hợp đồng gọi dịch vụ**, không phải một HTTP transport mới. Nếu upstream trả **429**, kết nối bị timeout hoặc connection pool cạn, kết quả vẫn phụ thuộc vào **client nền**: **RestClient**, **WebClient** và lớp transport mà những client đó sử dụng.

Bài học thuộc chương **HTTP Interface** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo phạm vi module, chúng ta thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Ở đây, trọng tâm là **đặt chính sách lỗi, timeout và observability đúng tầng** khi sử dụng declarative HTTP clients.

Sau bài học, bạn cần có khả năng:

1. Vẽ được đường đi từ **interface proxy → HttpServiceProxyFactory → adapter → RestClient/WebClient → HTTP transport**.
2. Phân biệt status lỗi HTTP, exception transport, lỗi deserialize và lỗi do chính nghiệp vụ phát sinh.
3. Cấu hình **RestClient.defaultStatusHandler**, **WebClient.defaultStatusHandler** hoặc chính sách tương đương ở client nền để proxy nhận lỗi nhất quán.
4. Chọn timeout đúng phạm vi: chờ pool, connect, TLS, response/read, và deadline tổng bao phủ retry.
5. Hiểu cách **return type đồng bộ** và **Mono/Flux** ảnh hưởng nơi nhận lỗi và thời điểm request thật sự chạy.
6. Bật và sử dụng observation/metrics/tracing đúng cách mà không ghi lộ token hoặc tạo metric cardinality quá lớn.
7. Thiết kế retry có giới hạn, idempotency, Retry-After và resource cleanup khi dùng interface proxy.
8. Kiểm thử proxy và chính sách client nền bằng Spring test, đồng thời nhận biết khi nào phải kiểm thử qua socket thật.

> **Phạm vi công nghệ:** Các ví dụ minh họa Java 17+ và Spring Framework **6.1+**, sử dụng API **HttpServiceProxyFactory**, **RestClientAdapter**, **WebClientAdapter** và Micrometer Observation khi được cấu hình. Tên method, package testing hoặc transport timeout cụ thể có thể thay đổi theo phiên bản Spring Boot/Framework, Reactor Netty hay Apache HttpClient; cần dùng bộ dependency tương thích. Tên miền **api.example.com** chỉ là địa chỉ minh họa.

## 1. HTTP Interface không thay thế HTTP client nền

Một interface khai báo hợp đồng:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1")
public interface CatalogHttpApi {

    @GetExchange("/products/{id}")
    ProductDto getProduct(
            @PathVariable("id") String productId,
            @RequestHeader("X-Request-Id") String requestId);
}

record ProductDto(String id, String name, long stock) {}
~~~

**CatalogHttpApi** không có code tự quản lý socket. **@HttpExchange** đặt prefix cho URI, **@GetExchange** khai báo HTTP method và path, còn **@PathVariable** và **@RequestHeader** chuyển đối số Java thành dữ liệu request. Để interface hoạt động, ứng dụng phải tạo một proxy với adapter phù hợp.

~~~mermaid
flowchart TD
    A["Service nghiệp vụ gọi CatalogHttpApi"] --> B["HTTP Interface proxy"]
    B --> C["HttpServiceProxyFactory"]
    C --> D{"Adapter"}
    D -->|"Đồng bộ"| E["RestClientAdapter"]
    D -->|"Reactive"| F["WebClientAdapter"]
    E --> G["RestClient"]
    F --> H["WebClient"]
    G --> I["ClientHttpRequestFactory"]
    H --> J["ClientHttpConnector"]
    I --> K["Apache HttpClient / JDK transport"]
    J --> L["Reactor Netty / transport khác"]
    K --> M["API gateway / upstream HTTP"]
    L --> M
~~~

**HttpServiceProxyFactory** sử dụng adapter để chuyển invocation của Java interface thành request. Adapter gọi client nền, và client nền dùng request factory/connector để giao tiếp HTTP. Khi proxy nhận lỗi, nó đã đi qua nhiều lớp; cần biết lỗi phát sinh ở lớp nào thay vì xử lý tất cả bằng một catch chung.

| Tầng | Nên đặt cấu hình gì? | Không nên kỳ vọng điều gì? |
| --- | --- | --- |
| **HTTP Interface** | HTTP method, path, path/query variables, headers, body, return type. | Không tự sinh kết nối, retry policy hay metrics registry. |
| **HttpServiceProxyFactory/adapter** | Chuyển lời gọi interface thành tương tác HTTP của client nền. | Không biến một upstream không ổn định thành tin cậy chỉ vì API declarative. |
| **RestClient/WebClient** | Status handlers, interceptors/filters, URI base, observation, codecs. | Không tự giải quyết idempotency của POST hoặc deadline của nhiều retry. |
| **Request factory/connector** | Connect, read/response timeout, proxy, TLS, pool, redirect. | Không biết một lỗi 409 có ý nghĩa gì trong nghiệp vụ. |
| **Gateway/service nghiệp vụ** | Error mapping cuối cùng, retry budget, idempotency, fallback, rate limiting. | Không nên giữ chi tiết transport ở mọi controller/service gọi gateway. |

### 1.1. Một lời gọi proxy có thể tạo nhiều network exchanges

Một lần gọi **getProduct(...)** không bắt buộc tương đương một socket hoặc đúng một request mạng:

- HTTP client có thể tái sử dụng connection đã mở hoặc dùng HTTP/2 multiplexing.
- Transport có thể theo redirect hoặc xử lý challenge xác thực theo cấu hình.
- Một số client có retry nội bộ ở các tình huống được phép.
- Ứng dụng có thể retry bằng cách gọi lại method proxy, gây thêm attempts.
- Nếu có cache/transport phù hợp, một số đường đi không cần request mạng mới.

Hãy đo và phân biệt **logical business operation**, **proxy invocation**, **HTTP attempt** và **network exchange**. Nếu proxy là **WebClient/Mono** và publisher được subscribe nhiều lần, số HTTP request có thể tăng dù Java method chỉ được gọi một lần để lấy Mono.

## 2. Tạo proxy đồng bộ bằng RestClientAdapter

Ví dụ một proxy đồng bộ cho ứng dụng imperative:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

HttpServiceProxyFactory proxyFactory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build();

CatalogHttpApi catalog = proxyFactory.createClient(CatalogHttpApi.class);

ProductDto product = catalog.getProduct(
        "SKU-42", "req-6c41");
~~~

Trong đường **RestClientAdapter**, method trả **ProductDto** thực thi theo kiểu đồng bộ: thread gọi chờ tới khi có kết quả hoặc exception. Các tùy chỉnh quan trọng như **defaultStatusHandler**, **observationRegistry**, request factory, timeout, interceptors và authentication cần được cấu hình **trên RestClient trước khi tạo adapter**.

### 2.1. Proxy không tự kiểm tra dữ liệu nghiệp vụ

Nếu upstream trả **200** cùng JSON hợp cú pháp nhưng thiếu trường quan trọng, client có thể deserialize được thành một DTO chứa null. Không có annotation nào ở HTTP Interface tự bảo đảm:

- ID sản phẩm tồn tại hoặc đúng tenant.
- Response có schema/field và giá trị business hợp lệ.
- Bearer token đã được cấp đúng scope.
- HTTP status 2xx đồng nghĩa giao dịch thanh toán đã hoàn tất.

Ứng dụng vẫn cần validate domain output và định nghĩa chính sách cho **201**, **202**, **204**, **206**, **304** cũng như các lỗi 4xx/5xx.

### 2.2. Proxy reactive có return type khác

Với WebClient, một interface thích hợp thường trả Mono/Flux:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1")
public interface ReactiveCatalogHttpApi {

    @GetExchange("/products/{id}")
    Mono<ProductDto> getProduct(
            @PathVariable("id") String id);

    @GetExchange("/events")
    Flux<EventDto> streamEvents();
}

record EventDto(String id, String type) {}
~~~

Không tự chuyển cùng một method đồng bộ trả ProductDto thành Mono mà vẫn giữ **RestClientAdapter** rồi kỳ vọng có reactive networking. **Return type** phải tương thích adapter; **WebClientAdapter** là lựa chọn thích hợp cho Mono/Flux, còn **RestClientAdapter** phù hợp cho các lời gọi đồng bộ.

## 3. Lỗi HTTP status khác lỗi transport và lỗi codec

Một lời gọi có thể thất bại tại nhiều điểm:

~~~mermaid
flowchart TD
    A["Invocation qua HTTP Interface"] --> B["Build URI / headers / body"]
    B --> C["DNS / chờ pool / TCP / TLS"]
    C -->|"Thất bại"| N["Transport exception: có thể chưa có HTTP response"]
    C -->|"Thành công"| D["Gửi HTTP request"]
    D -->|"Mất kết nối / timeout"| N
    D -->|"Có HTTP response"| E{"Status"}
    E -->|"2xx"| F["Decode body"]
    E -->|"4xx/5xx"| G["Status handler của client nền"]
    G --> H["Exception HTTP có status/headers"]
    F -->|"Lỗi JSON, schema, I/O body"| I["Lỗi decode / body consumption"]
    F -->|"Hợp lệ"| J["DTO / Mono / ResponseEntity"]
~~~

| Ví dụ | Có status thật từ upstream? | Cách phân loại |
| --- | --- | --- |
| **404 Not Found** | Có | HTTP response và business not-found tùy API. |
| **409 Conflict / 412** | Có | Lỗi trạng thái hoặc điều kiện phiên bản. |
| **429 Too Many Requests** | Có | Lỗi quota; thường cần Retry-After và giảm tải. |
| **502/503/504** | Có | Gateway/server không phục vụ; cân nhắc retry an toàn. |
| **ConnectTimeoutException / DNS failure** | Thường không | Transport/network failure, không có HTTP status chắc chắn. |
| **Pool acquire timeout** | Thường không | Local resource contention; chưa chắc request được gửi. |
| **200 + JSON malformed** | Có status 200 | Lỗi decode hoặc hợp đồng dữ liệu. |
| **200 rồi ngắt body** | Đã có headers | Lỗi I/O khi tiêu thụ body; không được báo thành công. |

Điểm cần nhớ: **không tự ánh xạ lỗi connect timeout thành HTTP 408/504**. **408** và **504** là status do HTTP peer thực sự trả; client-side timeout không chứng minh server đã bỏ qua request. Với POST tạo đơn, có thể request đã được xử lý dù response bị mất.

### 3.1. Mặc định ở RestClient

Khi proxy dùng RestClientAdapter, đường thực thi các lời gọi HTTP thông thường dựa vào **RestClient** và cơ chế đọc response của nó. Với xử lý status mặc định, **4xx/5xx** thường được thể hiện bằng **RestClientResponseException**, gồm các lớp con như **HttpClientErrorException** và **HttpServerErrorException**.

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ProductDto product = catalog.getProduct("SKU-42", "req-6c41");
    // Validate và sử dụng product.
} catch (RestClientResponseException ex) {
    int upstreamStatus = ex.getStatusCode().value();
    String requestId = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("X-Request-Id");
    // HTTP response lỗi: status/header có thể dùng để phân loại.
} catch (ResourceAccessException ex) {
    // Transport I/O: connect/read timeout, DNS, TLS...
    // Không tự tạo một HTTP status không có thật.
}
~~~

**ResourceAccessException** là ví dụ loại lỗi truy cập tài nguyên/transport; trong hệ thống thực còn có wrapper và cause cụ thể theo request factory. Không dựa duy nhất vào tên class cấp cao để kết luận request đã/chưa được gửi.

### 3.2. Mặc định ở WebClient

Với proxy qua WebClientAdapter, nhiều 4xx/5xx trên đường **retrieve** được biểu diễn bằng **WebClientResponseException**; lỗi gửi request mà không có response thường là **WebClientRequestException** hoặc exception do transport phát ra. Lỗi decode có nhóm exception riêng.

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .doOnError(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            // Ghi metrics theo status, không log body/token nhạy cảm.
        })
        .doOnError(WebClientRequestException.class, ex -> {
            // Phân loại lỗi request/network.
        });
~~~

**doOnError** là side effect để ghi nhận/quan sát, không tự “bắt rồi bỏ” exception. Caller vẫn nhận tín hiệu lỗi nếu không có bước phục hồi như **onErrorResume**. Cần thận trọng khi dùng onErrorResume: một fallback rỗng cho mọi exception có thể giấu mất 401/403, 429 hoặc sự cố thanh toán.

### 3.3. HTTP Interface annotation không phải status policy

**@GetExchange**, **@PostExchange** và **@HttpExchange** khai báo method/path/headers, **không phải** chỗ khai báo đầy đủ retry, mapper 429, circuit breaker hoặc timeout network. Muốn một chính sách chung cho các method proxy, đặt trên **client nền** hoặc một **gateway wrapper** có thông tin nghiệp vụ.

## 4. Cấu hình status handler ở RestClient trước khi tạo proxy

Một upstream trả **429** với Retry-After hoặc **503** cần được ánh xạ thành exception giữ metadata. Định nghĩa exception của tầng tích hợp:

~~~java
public final class PartnerHttpException extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final String upstreamRequestId;

    public PartnerHttpException(
            int status, String retryAfter, String upstreamRequestId) {
        super("Partner HTTP status " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.upstreamRequestId = upstreamRequestId;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }

    public String upstreamRequestId() {
        return upstreamRequestId;
    }
}
~~~

**Không nhúng nguyên error body, Authorization, Cookie, signed URL hoặc PII vào message của exception.** Exception có thể bị ghi vào log, tracing hoặc hệ thống theo dõi lỗi.

### 4.1. RestClient.Builder.defaultStatusHandler

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient configured = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new PartnerHttpException(
                            429,
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .defaultStatusHandler(
                status -> status.value() == 502
                        || status.value() == 503
                        || status.value() == 504,
                (request, response) -> {
                    throw new PartnerHttpException(
                            response.getStatusCode().value(),
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .build();

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(configured))
        .build();

CatalogHttpApi catalog = factory.createClient(CatalogHttpApi.class);
~~~

**Client được cấu hình trước khi tạo proxy**, vì HTTP Interface dựa trên adapter và RestClient đã cấp. Những method interface sử dụng client này thường thừa hưởng cùng cách phân loại status trên đường đọc response do adapter hỗ trợ.

Khi upstream trả 429, caller nhận **PartnerHttpException(429, Retry-After, requestId)**. Khi trả 502/503/504, caller nhận exception cùng kiểu nhưng mã status vẫn đúng. Các status không khớp tiếp tục đi qua error handler còn lại hoặc mặc định của RestClient, tùy cấu hình.

### 4.2. Thứ tự default handlers quan trọng

Nếu viết:

~~~java
RestClient client = RestClient.builder()
        .defaultStatusHandler(
                code -> code.is4xxClientError(),
                (request, response) -> {
                    throw new IllegalStateException("Any 4xx");
                })
        .defaultStatusHandler(
                code -> code.value() == 429,
                (request, response) -> {
                    throw new IllegalStateException("Rate limited");
                })
        .build();
~~~

Handler 4xx **rộng** khớp 429 trước, nên handler 429 ở sau không được dùng. Với **defaultStatusHandler**, nên đăng ký **cụ thể trước, tổng quát sau**. Nếu một endpoint cần phân loại 404 khác các endpoint khác, có thể xử lý tại gateway wrapper, tạo client/adapter riêng, hoặc chọn một đường gọi có status handling riêng khi hợp đồng yêu cầu.

### 4.3. Proxy không cung cấp onStatus theo từng lời gọi một cách trực tiếp

Ở RestClient bình thường, **retrieve().onStatus(...)** có thể gắn handler cho một request. Với **HTTP Interface**, caller chỉ gọi method đã khai báo; method proxy không trực tiếp lộ ra ResponseSpec để thêm **onStatus** vào giữa luồng thực thi.

Vì vậy, lựa chọn rõ ràng thường là:

1. **Chính sách chung** của upstream đặt trên RestClient.Builder.defaultStatusHandler.
2. **Quy tắc theo endpoint** đặt trong một gateway wrapper gọi method proxy và bắt exception theo status.
3. Nếu 404 là dữ liệu bình thường mà policy chung không phù hợp, thiết kế return type/status có chủ đích hoặc sử dụng RestClient trực tiếp qua **exchange(...)** cho trường hợp đó.
4. Không đổi chính sách chung của client đang dùng đồng thời chỉ để phục vụ một request đặc biệt.

Ví dụ 404 là not-found bình thường, với handler mặc định của RestClient:

~~~java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;

public final class CatalogGateway {
    private final CatalogHttpApi api;

    public CatalogGateway(CatalogHttpApi api) {
        this.api = api;
    }

    public Optional<ProductDto> findProduct(String id, String requestId) {
        try {
            return Optional.ofNullable(api.getProduct(id, requestId));
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
~~~

**Ví dụ này chỉ đúng nếu 404 chưa bị defaultStatusHandler chung ánh xạ sang một exception khác.** Nếu bạn đã có handler mặc định **bắt toàn bộ 4xx**, nhánh NotFound không còn khớp; cần bắt kiểu custom và kiểm tra status hoặc điều chỉnh thiết kế policy. Không bắt mọi exception rồi trả Optional.empty, vì hành vi ấy giấu 401/429/503 và lỗi mạng.

## 5. Cấu hình status handler ở WebClient trước khi tạo proxy

Với reactive interface, có thể gắn handler mặc định thông qua **WebClient.Builder.defaultStatusHandler**:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429
                        || status.value() == 503,
                response -> Mono.just(new PartnerHttpException(
                        response.statusCode().value(),
                        response.headers().asHttpHeaders()
                                .getFirst("Retry-After"),
                        response.headers().asHttpHeaders()
                                .getFirst("X-Request-Id"))))
        .build();

HttpServiceProxyFactory proxyFactory = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build();

ReactiveCatalogHttpApi reactiveCatalog = proxyFactory
        .createClient(ReactiveCatalogHttpApi.class);
~~~

Với WebClient, status handler dạng này **trả một Mono chứa Throwable** để WebClient phát tín hiệu lỗi, thay vì sử dụng callback **void ném exception** như RestClient. Đó là khác biệt quan trọng khi chuyển từ client đồng bộ sang reactive.

Khi một method proxy trả **Mono&lt;ProductDto&gt;**, nó thường chưa phát request cho đến lúc publisher được subscribe. Status HTTP 429/503 được biến thành **onError** trong pipeline; không thể chỉ bọc lời gọi tạo Mono bằng try/catch rồi mong bắt được response đến sau:

~~~java
Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .onErrorMap(PartnerHttpException.class, ex ->
                new CatalogUpstreamException(
                        ex.status(), ex.retryAfter(), ex));
~~~

**CatalogUpstreamException** là exception nghiệp vụ do ứng dụng định nghĩa; đoạn code chỉ minh họa vị trí ánh xạ lỗi reactive. **onErrorMap** không tự retry hoặc phục hồi.

### 5.1. Không trộn status handler của hai client

| Vấn đề | RestClient | WebClient |
| --- | --- | --- |
| Kiểu thực thi | Đồng bộ, chặn thread gọi. | Publisher reactive, non-blocking I/O theo connector. |
| Xử lý status chung | **RestClient.Builder.defaultStatusHandler** | **WebClient.Builder.defaultStatusHandler** |
| Giá trị từ handler | Callback xử lý response, thường ném exception. | Function tạo **Mono&lt;? extends Throwable&gt;**. |
| Exception HTTP mặc định | **RestClientResponseException** và lớp con. | **WebClientResponseException** và lớp con. |
| Lỗi I/O thường gặp | **ResourceAccessException**/cause transport. | **WebClientRequestException**/cause transport. |
| Nơi nhận lỗi | try/catch quanh invocation đồng bộ. | **onErrorMap/onErrorResume/retryWhen**, subscriber hoặc framework. |
| Timeout cấp pipeline | Thường quản lý qua client/transport + caller deadline. | Có thể dùng **Mono.timeout** ở pipeline, cùng timeout transport. |

Giữ chính sách nghiệp vụ chung ở một đối tượng **ErrorPolicy/RetryPolicy** thuần Java nếu cần, nhưng adapter tới RestClient/WebClient phải phù hợp với error model và thời điểm phát lỗi của mỗi client. **Không gán cùng một class exception transport cho cả hai** nếu runtime không thực sự ném class đó.

## 6. Chọn return type để không đánh mất status và header

Một method proxy trả **ProductDto** thuận tiện, nhưng nếu phải đọc **ETag**, **Retry-After**, **Location** hoặc phân biệt **201/202/204**, đôi khi cần return type cung cấp metadata.

Ví dụ đồng bộ:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1")
public interface ProductMetadataApi {

    @GetExchange("/products/{id}")
    ResponseEntity<ProductDto> getProductResponse(
            @PathVariable("id") String id);
}
~~~

Ví dụ reactive tương ứng:

~~~java
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.bind.annotation.PathVariable;

@HttpExchange(url = "/v1")
public interface ReactiveProductMetadataApi {

    @GetExchange("/products/{id}")
    Mono<ResponseEntity<ProductDto>> getProductResponse(
            @PathVariable("id") String id);
}
~~~

**ResponseEntity** có thể mang status, headers, body khi quá trình đọc response thành công. Nhưng **return type ResponseEntity không vô hiệu hóa status handling mặc định 4xx/5xx**. Nếu client nền ném exception cho 404, caller không đương nhiên nhận **ResponseEntity(status=404)**.

Một số trường hợp cần đọc mọi status như dữ liệu, ví dụ **404 là kết quả tìm kiếm bình thường** hoặc **202 cần poll status**, nên được thiết kế có chủ đích:

- Xử lý exception của client nền tại gateway và chuyển thành giá trị domain.
- Có thể cấu hình status handler riêng cho client/endpoint nhưng không làm mất quy tắc bảo mật chung.
- Với logic response đặc biệt, dùng **RestClient.exchange** hoặc **WebClient.exchangeToMono/Flux** trực tiếp, vì đây là API thích hợp để tự đọc status; không cố làm mọi biến thể thông qua một return type interface duy nhất.

## 7. Timeout phải cấu hình ở đúng tầng

**@HttpExchange không đặt connect timeout hoặc connection pool limit.** Timeout phải được cấu hình tại client nền/transport, và **deadline tổng** thường thuộc gateway hoặc request workflow.

~~~text
Invocation proxy / subscription
    |
    +-- Chờ connection trong pool ----> pool/acquire timeout
    |
    +-- DNS / TCP connect ------------> connect timeout
    |
    +-- TLS handshake ----------------> TLS-specific timeout
    |
    +-- Gửi headers/body -------------> write/upload timeout
    |
    +-- Chờ response headers/body ----> response/read timeout
    |
    +-- Deserialize / xử lý ----------> codec/application budget
    |
    +-- Retry + backoff nhiều attempts -> overall deadline
~~~

| Loại giới hạn | Ai thường sở hữu? | Lỗi nào cần phân biệt? |
| --- | --- | --- |
| **Pool acquire timeout** | Apache HttpClient/Reactor Netty connection provider. | Cạn local connection, chưa chắc upstream nhận request. |
| **Connect timeout** | Transport/connector. | Kết nối TCP chậm, không phải HTTP 408. |
| **TLS handshake timeout** | SSL/TLS configuration. | Không tạo status 503 giả. |
| **Read/response timeout** | Transport/connector. | Body chậm/ngắt; server có thể đã xử lý thao tác ghi. |
| **Overall deadline** | Caller/gateway/pipeline. | Hết tổng thời gian kể cả retry/backoff. |
| **HTTP 408/504** | Status từ HTTP peer. | Có HTTP response thật; xử lý bằng status policy. |

### 7.1. RestClient qua SimpleClientHttpRequestFactory

Ví dụ tối giản cho GET/POST trong môi trường demo:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(2_000);
requestFactory.setReadTimeout(5_000);

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(requestFactory)
        .build();
~~~

**setConnectTimeout** và **setReadTimeout** dùng mili giây ở request factory này. Chúng **không phải một deadline tổng cho mọi attempt**. Factory dựa trên HTTP stack JDK truyền thống có giới hạn khả năng hỗ trợ một số HTTP method như PATCH; nếu ứng dụng cần PATCH, pooling sâu hoặc cấu hình TLS/timeout riêng, cân nhắc **HttpComponentsClientHttpRequestFactory** với Apache HttpClient tương thích phiên bản Spring.

Trong production, cần kiểm soát thêm:

- Giới hạn connection per-route/total và **thời gian chờ lấy connection từ pool**.
- Response timeout và write/upload timeout theo transport.
- TLS truststore/hostname verification và proxy policy.
- Redirect policy, đặc biệt khi bearer token không được chuyển sang host mới.
- Vòng đời của pool: không tạo một connection manager mới cho từng invocation proxy.

### 7.2. WebClient qua Reactor Netty HttpClient

Ví dụ đặt connection pool và timeout:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("partner-api")
        .maxConnections(32)
        .pendingAcquireMaxCount(64)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**32 connections / 64 pending / 1 giây acquire** chỉ là giá trị ví dụ; cần đo lưu lượng, P95/P99 latency và quota upstream trước khi tuning. **pendingAcquireTimeout** không giống connect timeout; còn **responseTimeout** không bao phủ toàn bộ thời gian xử lý nghiệp vụ.

**ConnectionProvider** phải được quản lý theo vòng đời ứng dụng, ví dụ Spring bean với **destroyMethod = "dispose"**, chứ không dispose sau từng request. Tạo provider trong từng lời gọi proxy sẽ phá connection reuse, tăng bộ nhớ/socket và khiến số lượng pool không kiểm soát.

### 7.3. Đặt deadline tổng ở reactive gateway

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ProductDto> bounded = reactiveCatalog.getProduct("SKU-42")
        .timeout(Duration.ofSeconds(8));
~~~

Operator **timeout** giới hạn publisher kể từ lúc subscribe và phát lỗi timeout nếu hết thời gian. Nếu pipeline có retry, vị trí của timeout quan trọng:

~~~java
Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(8)); // Bao phủ attempts và backoff.
~~~

**retryPolicy** ở đây là đối tượng **Retry** đã được định nghĩa riêng theo status và budget. Nếu đặt timeout chỉ *trước* retryWhen, mỗi attempt có thể được cấp lại thời gian, làm tổng thời gian nhiều attempts vượt deadline caller.

Đối với method proxy đồng bộ qua RestClient, cần giới hạn thời gian ở transport và **quản lý deadline tổng riêng** nếu có vòng retry phía ngoài. Một HTTP request đồng bộ bị caller ngắt không tự bảo đảm server đã rollback một POST.

## 8. Retry không thuộc annotation của HTTP Interface

**Retry là quyết định theo logical operation**, không chỉ theo số status:

| Trường hợp | Có thể retry? | Điều kiện |
| --- | --- | --- |
| **GET + HTTP 502/503/504** | Có thể | Tạm thời, còn deadline, có backoff+jitter và giới hạn attempts. |
| **GET + HTTP 429** | Có thể | Tôn trọng Retry-After và quota, không gửi lại tức thì. |
| **GET + HTTP 401/403/404** | Thường không | Sửa token/quyền/đầu vào; 404 có thể là kết quả bình thường. |
| **HTTP 501/505** | Thường không | Chờ không làm server tự hỗ trợ method/protocol. |
| **PUT/DELETE** | Có điều kiện | Idempotency theo HTTP và hành vi thực tế; kiểm tra concurrent update. |
| **POST tạo đơn/thanh toán** | Không tự động | Cần idempotency key và cơ chế đối soát rõ ràng. |
| **Client timeout sau khi gửi request** | Rất thận trọng | Không biết server đã commit hay chưa. |
| **Local pool acquire timeout** | Không mặc định | Điều tra quá tải client trước khi nhân request. |

### 8.1. Ví dụ retry có giới hạn ở WebClient proxy

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry policy = Retry.backoff(2, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(error ->
                error instanceof PartnerHttpException ex
                        && (ex.status() == 502
                        || ex.status() == 503
                        || ex.status() == 504));

Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .retryWhen(policy)
        .timeout(Duration.ofSeconds(8));
~~~

Ở đây **Retry.backoff(2, ...)** cho tối đa **hai retry sau lần đầu**, tức tối đa ba attempts. Cách filter bảo đảm **400/401/404 hoặc lỗi decode** không bị retry như transient error. Tuy nhiên, ví dụ chưa xử lý **Retry-After**, chưa có rate limiter và chỉ nên áp dụng với thao tác GET đã xác nhận an toàn.

### 8.2. Retry-After và deadline

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Retry-After** có thể là **delay-seconds** (số giây nguyên không âm) hoặc **HTTP-date**. Tầng status handler nên giữ header; tầng retry parse/validate và quyết định:

\[
\text{delay}=\max(\text{local backoff với jitter},\ \text{Retry-After hợp lệ})
\]

Nếu Retry-After yêu cầu chờ **30 giây** nhưng deadline còn **5 giây**, đừng rút xuống 1 giây để thử lại sớm. Dừng logical call và trả lỗi có ngữ nghĩa hoặc đưa công việc vào deferred job có cơ chế lưu trạng thái, nếu nghiệp vụ hỗ trợ. Các giá trị sai như **-1, 1.5, never** hoặc số cực lớn cần được xử lý an toàn; không để overflow thành delay bằng 0.

### 8.3. Retry proxy invocation có thể phát lại thao tác ghi

Với interface:

~~~java
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange("/v1/orders")
OrderDto createOrder(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest payload);
~~~

Đây là **một chữ ký method minh họa**, cần nằm trong một HTTP interface phù hợp. Nếu một POST nhận HTTP 504 hoặc mất response, caller **không biết chắc** server đã tạo đơn. Khi retry, dùng **cùng Idempotency-Key cho cùng logical order** nếu upstream hỗ trợ, không tạo key mới mỗi lần thử và không tái sử dụng key giữa hai đơn độc lập.

**Có header Idempotency-Key không tự bảo đảm chống trùng**: server phải triển khai và công bố phạm vi/thời hạn key, cách nhận diện body khác nhau, response khi trùng và cơ chế đối soát trạng thái.

### 8.4. Reactive publisher có thể phát request lại khi subscribe

~~~java
Mono<OrderDto> create = reactiveOrderApi.createOrder(key, payload);

// Hai lần subscribe độc lập có thể gây hai lần gửi POST
// nếu publisher là cold HTTP publisher thông thường.
~~~

Không dùng **share/cache/retry** một cách tùy tiện để che vấn đề idempotency. **cache()** thay đổi vòng đời publisher và giữ kết quả theo chính sách cache, không phải một cơ chế giao dịch chống trùng phía server. Với các thao tác ghi, thiết kế rõ **khi nào tạo request**, **ai là chủ sở hữu subscription** và **có được phát lại hay không**.

## 9. Observability: gắn instrumentation ở client nền

HTTP Interface chỉ thể hiện endpoint dưới dạng method Java. Để biết thời gian gọi API, status, lỗi và trace correlation, cần instrument **RestClient/WebClient và transport** bằng Micrometer/Spring Observation hoặc hệ thống quan sát tương đương.

~~~mermaid
flowchart TD
    A["Business operation / span"] --> B["HTTP Interface proxy"]
    B --> C["RestClient / WebClient observations"]
    C --> D["Connector / transport metrics"]
    D --> E["DNS/TCP/TLS/pool/HTTP exchange"]
    C --> F["HTTP status + elapsed + error tags"]
    D --> G["Pool active/idle/pending + connect latency"]
    A --> H["Overall retry/deadline metrics"]
~~~

Một dashboard chỉ đo **logical proxy method calls** chưa giải thích được connection pool bị cạn; một dashboard chỉ đo **socket** cũng chưa cho biết tác vụ nghiệp vụ có thành công hay không. Cần nhiều tầng số liệu bổ trợ nhau.

### 9.1. ObservationRegistry trên RestClient

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

**observationRegistry** ở đây là bean **ObservationRegistry** được cung cấp bởi ứng dụng hoặc hệ thống Micrometer đã cấu hình. Việc gắn registry cho phép các observation được phát qua handler đã đăng ký; **không có nghĩa tự động có tracing/export metrics đầy đủ** nếu chưa có observation handlers, tracing bridge hoặc registry backend phù hợp.

Trong Spring Boot có autoconfiguration cho observability tùy starters/phiên bản; nếu tự tạo RestClient ngoài Spring, cần kiểm tra mình đã gắn cùng registry và handler hay chưa. Không tạo một registry riêng không có listener rồi giả định dashboard sẽ có dữ liệu.

### 9.2. ObservationRegistry trên WebClient

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.reactive.function.client.WebClient;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

Khi xây proxy qua **WebClientAdapter.create(webClient)**, các request của interface sử dụng instrumented WebClient. Với reactive pipeline, observation phải được thực thi trên đường subscription thực tế, không chỉ lúc Java method trả một Mono.

### 9.3. Metric labels phải ổn định

Nên nhóm dữ liệu theo:

- **Tên upstream**: catalog, payment, identity.
- **HTTP method**: GET/POST/PUT/DELETE.
- **Route template**: ví dụ **/v1/products/{id}**, không phải URL có ID thật.
- **Nhóm status hoặc status cụ thể**: 2xx, 404, 429, 503.
- **Failure kind**: http_status, connect_timeout, pool_acquire_timeout, decode_error.
- **Retry attempt** và **deadline_exhausted** nếu là metrics riêng của gateway.

Không dùng **product ID, email, API key, raw query string hoặc full URL có signed token** làm high-cardinality labels. Nếu có route template từ annotation/interface, dùng thông tin đó thay vì ghi URL đã mở rộng chứa ID biến thiên.

### 9.4. Ghi nhận cả thời gian có và không có HTTP response

| Chỉ số | Điều giúp phát hiện |
| --- | --- |
| **Logical operation duration** | Tổng thời gian ứng dụng chờ một nghiệp vụ gồm retry/backoff. |
| **HTTP attempt duration** | Thời gian một request cụ thể; không nhất thiết bằng toàn nghiệp vụ. |
| **Time to response headers** | Upstream phản hồi status chậm hay nhanh. |
| **Response body completion time** | Streaming/deserialize kéo dài, body bị ngắt. |
| **Connection pool active/idle/pending** | Pool căng hay có cơ hội tái sử dụng. |
| **Acquire time / connect latency / TLS time** | Local capacity, DNS/TCP/TLS bottleneck. |
| **HTTP 429/503 rate** | Upstream quota hoặc sự cố dịch vụ. |
| **Transport/decode error rate** | Lỗi mạng hoặc hợp đồng payload không hợp lệ. |
| **Retry count / exhausted budget** | Phát hiện retry storm và lỗi kéo dài. |

Phải phân biệt **status 503 thực sự từ server** với **pool acquisition timeout tại client**. Cả hai đều có thể khiến caller thất bại, nhưng giải pháp rất khác: 503 có thể yêu cầu giảm tải theo Retry-After; pool timeout có thể cần sửa concurrency, giải phóng response body hoặc xem xét pool sizing.

## 10. Tracing và correlation ID

Một HTTP Interface method có thể nhận **request ID** như tham số header:

~~~java
@GetExchange("/v1/products/{id}")
ProductDto getProduct(
        @PathVariable("id") String productId,
        @RequestHeader("X-Request-Id") String requestId);
~~~

**requestId** phải được tạo/tạo tiếp ở tầng ứng dụng có quy tắc rõ; không dùng một giá trị cố định cho mọi request. Nếu có distributed tracing với Micrometer Tracing/OpenTelemetry bridge, trace context có thể được inject vào outbound request theo instrumentation; **đừng giả định header X-Request-Id tự động tương đương traceparent**.

Hướng xử lý phù hợp:

1. Giữ một **logical operation ID** xuyên suốt các attempts.
2. Tạo/giữ **trace/span IDs** qua observability framework, không tự phát minh định dạng khác khi không cần.
3. Nếu upstream trả **X-Request-Id** hoặc correlation header riêng, lấy lại từ response/exception để đối soát.
4. Không ghi access token, session cookie, full signed URL vào tracing attributes.
5. Nếu hệ thống có nhiều retries, phân biệt **logical operation span** và từng **HTTP attempt span**; không tính retry count bằng số business operations.

### 10.1. Không log request/response body mặc định

Body có thể chứa thông tin khách hàng, giao dịch hoặc credential. Logging filter và wiretap thường có phạm vi rộng hơn status handler, nên cần đặc biệt thận trọng.

| Dữ liệu | Nên ghi? | Lưu ý |
| --- | --- | --- |
| Upstream name, route template | Có | Không chứa ID động/sensitive query. |
| Method, status, latency | Có | Có thể gắn metrics. |
| Retry count, timeout kind | Có | Giúp phân biệt nguồn lỗi. |
| Sanitized upstream request ID | Có điều kiện | Giới hạn độ dài và escape ký tự lạ. |
| Authorization/Cookie/API key | Không | Redact/loại bỏ khỏi log/trace. |
| Full request/response body | Thường không | Nếu debug đặc biệt, phải áp size cap và data policy. |
| Full URL có signed query | Không | Có nguy cơ chứa thông tin truy cập. |

## 11. Interceptors, filters và quan sát nghiệp vụ

Ngoài observationRegistry, client nền cho phép thêm lớp xử lý request/response.

### 11.1. RestClient request interceptor

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor clientTag = (request, body, execution) -> {
    request.getHeaders().set("X-Client-Id", "integration-catalog");
    return execution.execute(request, body);
};

RestClient client = RestClient.builder()
        .requestInterceptor(clientTag)
        .build();
~~~

Interceptor có thể thêm header có giá trị ổn định hoặc ghi nhận các mốc kỹ thuật, nhưng **không nên đọc toàn bộ response body để log**. Với các response error lớn, việc buffer có thể làm mất tính streaming và giữ connection lâu. Nếu interceptor gọi transport nhiều lần, phải hiểu rõ idempotency và response cleanup.

### 11.2. WebClient filter

~~~java
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ExchangeFilterFunction traceTag =
        (request, next) -> next.exchange(request)
                .doOnNext(response -> {
                    int status = response.statusCode().value();
                    // Ghi thống kê status, không tiêu thụ body ở đây.
                    recordHttpStatus(status);
                });

WebClient client = WebClient.builder()
        .filter(traceTag)
        .build();
~~~

**recordHttpStatus** là hàm do ứng dụng định nghĩa. Một filter chỉ đọc status không cần giữ DataBuffer hoặc can thiệp body. Nếu filter tự đọc body, phải bảo đảm body được tiêu thụ/đóng đúng lifecycle, và caller vẫn có dữ liệu hợp lệ khi cần.

**ObservationRegistry** phù hợp để có metric/span thống nhất; interceptor/filter phù hợp với những trường hợp cần gắn header, policy có kiểm soát hoặc thông tin custom. Không tự viết nhiều lớp logging trùng nhau khiến dữ liệu request/body bị đọc nhiều lần.

### 11.3. Lỗi nên được chuẩn hóa ở gateway, không rải trong controller

Nếu 10 service khác nhau trực tiếp bắt **WebClientResponseException** và ghi log theo cách riêng, policy dễ phân mảnh. Có thể thiết kế:

~~~text
Service nghiệp vụ
    -> CatalogGateway
       -> HTTP Interface proxy
          -> RestClient / WebClient
             -> Transport
    <- ProductDto / DomainNotFound / PartnerHttpException
~~~

Gateway chuyển HTTP status có ý nghĩa sang domain error và giữ metadata tối thiểu. Trên client nền, policy chung xử lý status rõ ràng; ở gateway, rule phụ thuộc method/idempotency quyết định fallback và retry. Controller không cần biết chi tiết Apache HttpClient hay Reactor Netty.

## 12. Error body, body rỗng và giới hạn dữ liệu

Một response lỗi có thể là:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-94c2

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

Không nên mặc định parse error body thành DTO của response 200. Proxy method trả ProductDto không có nghĩa body trong 503 cũng là ProductDto. Một response có thể:

- Trả HTML từ reverse proxy.
- Không có body.
- Trả JSON sai cú pháp hoặc content type khác.
- Trả body quá lớn hoặc nén có tỉ lệ phình lớn.
- Đến chậm hoặc bị ngắt sau khi đã nhận status.

Nên ưu tiên phân loại từ **status, Retry-After, X-Request-Id**. Khi cần lưu error summary, áp giới hạn số byte, charset/schema rõ ràng và không ghi thông tin nhạy cảm.

### 12.1. Streaming giữ tài nguyên lâu hơn status

Với WebClient proxy trả **Flux&lt;EventDto&gt;**, HTTP request có thể duy trì nhiều phút. **Nhận status 200** mới chỉ là giai đoạn đầu. Cho tới khi Flux hoàn tất, bị cancel hoặc lỗi, HTTP stream/connection vẫn có thể giữ tài nguyên.

Không đặt **collectList()** trên luồng không giới hạn rồi gọi là streaming; nó có thể tích lũy vô hạn. Không chuyển DataBuffer sang thread khác mà không quản lý ownership/release. Nếu downstream chậm, cần backpressure, queue bounded và cancellation lan tới nguồn.

Ở RestClient proxy trả DTO/byte[], phần lớn body conversion có thể buffer dữ liệu. Nếu tải file lớn, cân nhắc API streaming phù hợp (ví dụ RestClient.exchange hoặc WebClient bodyToFlux/DataBuffer) thay vì giữ một mảng byte khổng lồ.

## 13. Xác thực, redirect và đường dẫn đích

Interface giúp đưa dữ liệu vào URI nhưng không bảo đảm tất cả đích nhận đều an toàn.

~~~java
@GetExchange("/v1/products/{id}")
ProductDto findById(@PathVariable("id") String id);
~~~

**id** là dữ liệu nghiệp vụ, không phải full URL tùy ý. Khi tạo base URL, xác định scheme/host/port từ cấu hình tin cậy; dùng URI template/encoding đúng nghĩa path segment theo phiên bản. Với ID có dấu slash, percent hoặc Unicode, cần test URI được gửi thực sự tới upstream.

Các quy tắc bảo vệ:

1. Không nhận full URL từ user khi business chỉ yêu cầu một ID.
2. Không đặt bearer token/API key trong URL query string.
3. Credential thuộc một upstream phải không được tự động chuyển sang origin khác.
4. Nếu transport tự theo redirect, cần bảo đảm chính sách **kiểm tra lại scheme/host/port và IP trước từng hop** khi endpoint có rủi ro SSRF.
5. Không coi final URL sau khi request đã hoàn thành là bằng chứng an toàn, vì request đã được gửi trước đó.
6. Duy trì TLS hostname verification/truststore đúng chuẩn; không bật trust-all vì lỗi certificate.
7. Không coi **onStatus/defaultStatusHandler** là cơ chế ngăn redirect sang host lạ: handler hoạt động khi response đã đến, có thể đã muộn.

Nếu ứng dụng có nhiều upstream dùng các token/TLS policy khác nhau, nên có **nhiều configured clients/proxies riêng** theo ranh giới tin cậy.

## 14. Kiểm thử HTTP Interface và client nền

Nên có hai lớp kiểm thử:

1. **Mock-level Spring test** để kiểm tra mapping annotation → URI/method/headers, status handler và DTO.
2. **Transport integration test** chạy qua socket thật để xác minh timeout, TLS, proxy, pooling, redirect, body ngắt và cancellation.

**MockRestServiceServer** thích hợp với proxy được xây bằng RestClientAdapter, vì nó gắn với RestClient.Builder. Nhưng mock request factory không mở TCP socket, do đó **không chứng minh connect timeout hoặc pool acquisition timeout**.

### 14.1. Test RestClient-backed HTTP Interface với MockRestServiceServer

Ví dụ JUnit 5 theo Spring 6.1+:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class CatalogHttpInterfaceTest {

    @Test
    void maps503AndPreservesRetryAfter() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        status -> status.value() == 503,
                        (request, response) -> {
                            throw new PartnerHttpException(
                                    503,
                                    response.getHeaders().getFirst(
                                            "Retry-After"),
                                    response.getHeaders().getFirst(
                                            "X-Request-Id"));
                        });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        CatalogHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build()
                .createClient(CatalogHttpApi.class);

        server.expect(requestTo(
                    "https://api.example.com/v1/products/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Request-Id", "logical-42"))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
                        .header("Retry-After", "5")
                        .header("X-Request-Id", "partner-81"));

        PartnerHttpException error = assertThrows(
                PartnerHttpException.class,
                () -> proxy.getProduct("SKU-42", "logical-42"));

        assertEquals(503, error.status());
        assertEquals("5", error.retryAfter());
        assertEquals("partner-81", error.upstreamRequestId());
        server.verify();
    }
}
~~~

Test này kiểm tra từ **annotation interface** đến URL/header và **defaultStatusHandler** thực thi qua proxy. Nó không khẳng định Spring/Apache/Reactor Netty xử lý HTTP/2, DNS, connection pool hoặc real network timeout ra sao.

### 14.2. Test thành công và body validation

Một test 200 nên xác minh:

- URI path variable **được mở rộng đúng**, kể cả ký tự đặc biệt theo hợp đồng.
- Method, Accept, Content-Type, Authorization/Idempotency-Key được gửi đúng.
- HTTP 200 JSON hợp lệ giải mã đúng ProductDto.
- 204 không có body không bị parse như JSON object.
- 201 có Location/ETag được đọc đúng nếu proxy method trả ResponseEntity.
- Body JSON sai schema/kiểu gây lỗi conversion hoặc validation, **không bị retry như 503**.

### 14.3. Test WebClient proxy qua server thật

Với **WebClientAdapter**, có thể dùng **MockWebServer**, **WireMock** hoặc **Reactor Netty HttpServer** để chạy một server local, rồi:

1. Cấu hình WebClient với base URL local và client connector giống production.
2. Tạo proxy qua **HttpServiceProxyFactory.builderFor(WebClientAdapter.create(webClient))**.
3. Server trả 503 kèm Retry-After và request ID.
4. Assert **Mono** phát error có type/status/headers mong đợi.
5. Server trả 200 rồi cố ý ngắt body để chứng minh đây là lỗi body consumption.
6. Với cancellation, xác minh không có request/stream tiếp tục chạy ngoài ý muốn.

Nếu dùng StepVerifier, có thể kiểm tra tín hiệu onNext/onError và timeout mà không gọi **block()** trong Netty event-loop thread. Không cần mở network thật để unit test logic **RetryAfterParser** hay policy thuần Java, nhưng phải dùng socket để xác minh transport.

### 14.4. Ma trận kiểm thử bắt buộc

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| **GET 200 + JSON đúng** | Proxy gọi đúng URL/method/headers; DTO hợp lệ. |
| **GET 404** | Domain not-found hoặc exception đúng policy, không biến thành 503. |
| **POST 409/412** | Conflict, không retry vô điều kiện. |
| **HTTP 429 + Retry-After** | Giữ status/header; retry không gửi sớm hơn thời điểm cho phép. |
| **HTTP 502/503/504** | Ánh xạ đúng mã; chỉ retry method/operation an toàn. |
| **HTTP 501** | Không tự retry vì thuộc 5xx. |
| **HTTP 200 + malformed JSON** | Decode error riêng, không biến thành HTTP 5xx. |
| **200 rồi body bị cắt** | Không báo thành công chỉ vì đã nhận status. |
| **Connect timeout** | Có transport exception, không có HTTP status giả. |
| **Pool acquire timeout** | Phát hiện local contention, không retry storm. |
| **Response timeout** | Dừng request/cleanup theo deadline, không giữ resource vô hạn. |
| **Reactive Mono subscribe hai lần** | Số HTTP attempts khớp subscription và policy; POST không tạo trùng. |
| **Retry + deadline tổng** | Dừng đúng max attempts/overall deadline. |
| **Redirect sang host không phép** | Không có request/credential nào tới host bị cấm. |
| **Metrics/trace** | Có nhãn route template ổn định, không rò token. |
| **Proxy dùng cùng client nền** | Status/timeout/observability config được kế thừa nhất quán. |

### 14.5. Vì sao không chỉ kiểm tra exception?

Test trả exception 503 đúng type vẫn có thể bỏ sót:

- HTTP client đã theo một redirect nguy hiểm trước khi nhận lỗi.
- Retry tự động gửi nhiều lần một POST tạo đơn hàng.
- Error body bị đọc và buffer quá lớn.
- Request tiếp tục chạy sau khi caller cancel.
- Pool connection bị giữ vì response body không được tiêu thụ.
- Metrics ghi route thực tế chứa ID hoặc token.

Do đó, ở integration test phải **đếm số request upstream nhận**, đo thời gian và kiểm tra tình trạng tài nguyên; chỉ kiểm tra message exception là chưa đủ.

## 15. Tình huống thiết kế: một proxy cho catalog và một proxy cho thanh toán

Giả sử ứng dụng tích hợp hai API:

~~~text
Catalog:
  GET /v1/products/{id}      -> 404 có thể là không tìm thấy.
  GET /v1/inventory/{sku}    -> 429 khi vượt quota.

Payments:
  POST /v1/payments          -> có tác dụng phụ, cần idempotency.
  GET  /v1/payments/{id}     -> đối soát khi kết quả không rõ.
~~~

Không nên dùng một **RestClient/WebClient có default Authorization chung** cho cả hai origin. Thay vào đó:

| Thành phần | Catalog | Payments |
| --- | --- | --- |
| HTTP Interface | CatalogHttpApi | PaymentHttpApi |
| Client nền | Catalog RestClient/WebClient | Payment RestClient/WebClient |
| Base URL và credential | Catalog host/token | Payment host/token riêng |
| Status policy | 404 domain, 429 quota, 503 transient | 409 conflict, 5xx/timeout có thể là kết quả chưa rõ |
| Retry | GET có điều kiện, rate limit | POST chỉ khi idempotency được server hỗ trợ |
| Timeout | Đọc JSON nhỏ, SLA ngắn | Theo deadline giao dịch/đối soát |
| Observability | Product lookup, quota | Logical payment ID, idempotency attempts, reconciliation |
| Resource boundary | Pool/bulkhead phù hợp catalog | Pool/bulkhead riêng nếu cần isolation |

Khi catalog bị 429, gateway tôn trọng Retry-After và giảm tải; không để logic retry của một service nhỏ làm tăng quota toàn hệ thống. Khi payment trả 504, không tự gọi lại POST vì **server có thể đã tạo giao dịch**. Hãy giữ cùng logical key và đối soát qua payment ID hoặc idempotency API do đối tác cung cấp.

### 15.1. Một cách tổ chức lớp ứng dụng

~~~mermaid
flowchart TD
    A["OrderService"] --> B["PaymentGateway / CatalogGateway"]
    B --> C["HTTP Interface proxy có kiểu rõ ràng"]
    C --> D["Client nền riêng theo upstream"]
    D --> E["Status handler, observation, timeout"]
    E --> F["Transport: TLS, connection pool, redirect"]
    B --> G["Domain error + idempotency + retry budget"]
    G --> H["Caller nhận kết quả có ngữ nghĩa"]
~~~

Gateway là nơi ghép **HTTP semantics** với **contract nghiệp vụ**. Annotation giữ method/path/body rõ ràng, client nền giữ quy tắc I/O, còn gateway giữ quyết định quan trọng như not-found, conflict, retry và reconciliation.

## 16. Checklist triển khai production

1. **Biết adapter đang dùng**: RestClientAdapter đồng bộ hay WebClientAdapter reactive; không trộn cách bắt lỗi.
2. **Cấu hình client nền trước khi tạo proxy**: base URL, credential, status handlers, observation, transport.
3. **Phân biệt status và transport**: 408/429/5xx từ server khác timeout không có HTTP response.
4. **Giữ nguyên status/header quan trọng** trong error model, đặc biệt Retry-After và upstream request ID.
5. **Không dùng một default handler quá rộng** khiến luật 404/429 riêng bị che; kiểm tra thứ tự và exception type.
6. **Chọn return type hợp lý**: DTO khi chỉ cần body, ResponseEntity khi cần metadata, Mono/Flux cho reactive adapter.
7. **Không coi ResponseEntity là cách tự động bỏ qua 4xx/5xx**; error handler vẫn có thể ném exception.
8. **Đặt timeout theo tầng**: pool acquire, connect, TLS, response và deadline tổng.
9. **Giới hạn retry và tải**: idempotency, replayable body, Retry-After, backoff+jitter, max attempts, circuit breaker/rate limiter.
10. **Không block Netty event loop**; dùng reactive operators phù hợp và chỉ chạy blocking work trên executor/scheduler có giới hạn.
11. **Giải phóng response body/stream** và lan truyền cancellation để connection được trả về pool khi có thể.
12. **Quan sát qua ObservationRegistry và transport metrics**, phân biệt logical call với network attempt.
13. **Dùng route template/low-cardinality tags**, không ghi ID động, Authorization, Cookie, signed URL hay payload nhạy cảm.
14. **Kiểm tra URI/redirect/TLS**, tránh gửi credential sang origin mới và phòng SSRF khi có URL động.
15. **Kiểm thử proxy cùng client nền thực tế**, sau đó thêm test socket cho timeout, pool, redirect, TLS và body ngắt.
16. **Tách client theo upstream/rào chắn nghiệp vụ** khi quota, credential, timeout hoặc chính sách lỗi khác nhau.

### Câu hỏi tự kiểm tra

1. Nếu khai báo **@GetExchange** nhưng không cấu hình connect timeout cho client nền, annotation có tự giới hạn thời gian kết nối không?
2. Vì sao **toEntity/ResponseEntity** không bảo đảm nhận được status 404 dưới dạng giá trị?
3. RestClient-backed proxy và WebClient-backed proxy khác nhau thế nào về exception và thời điểm thực thi?
4. Nếu server trả 429 với Retry-After 30 giây nhưng deadline caller còn 5 giây, retry policy phải quyết định thế nào?
5. Một **Mono&lt;OrderDto&gt;** được subscribe hai lần có thể gây điều gì với POST?
6. Khi thấy nhiều pool acquire timeout nhưng không có HTTP 503, cần điều tra ở lớp nào?
7. Vì sao một metric gắn raw product ID vào nhãn có thể gây vấn đề vận hành?
8. MockRestServiceServer kiểm tra được phần nào của proxy, và vì sao vẫn cần test qua socket?

**Kết luận:** **HTTP Interface chỉ khai báo hợp đồng gọi HTTP**, còn **client nền quyết định status handling, timeout, connection pooling, metrics và tracing**. Để tích hợp tin cậy, hãy cấu hình RestClient/WebClient đúng ranh giới, chuẩn hóa lỗi mà vẫn giữ status thực, quản lý deadline/retry theo nghiệp vụ và quan sát cả logical operation lẫn network attempts. Proxy giúp code gọn hơn, nhưng **không tự thay thế các nguyên tắc an toàn mạng và idempotency**.

### Tài liệu tham khảo

- [Spring Framework — REST Clients and HTTP Interface](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface) — annotation, proxy, adapter và các mô hình client.
- [Spring Framework — HTTP Service Client](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface) — cách dùng @HttpExchange và tạo proxy.
- [Spring Framework — HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — xây proxy từ HTTP exchange adapter.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — status handling, observation, request factory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, status, body, observation.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — connector, codecs, timeout và Reactor Netty resources.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — kiểm thử client/proxy mà không cần socket.
- [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — ObservationRegistry, handlers, tracing và metrics.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool, connect/response timeout và telemetry.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status, Retry-After, method, redirect và idempotency.
