# Phân biệt retry ở transport, framework, resilience và ứng dụng

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy phải gửi đúng URI, method, headers và body; xác thực, đọc response, xử lý lỗi, thiết lập timeout, quản lý connection và kiểm thử các tình huống mạng bất thường. **Retry (thử lại)** là một trong những cơ chế dễ cấu hình sai nhất: cùng một HTTP request có thể được gửi lại bởi **HTTP transport**, **HTTP framework**, **thư viện resilience** và **mã ứng dụng** mà mỗi tầng không biết đầy đủ các lần thử của tầng khác.

Bài thuộc chương **Thử lại an toàn**, tập trung vào việc nhận diện **tầng nào thực sự phát lại HTTP exchange**, điều kiện kích hoạt, ngân sách thời gian/số lần thử và mức độ an toàn nghiệp vụ. Điểm quan trọng không phải “bật retry ở đâu cho tiện”, mà là **ai sở hữu tổng ngân sách retry, ai biết thao tác có tác dụng phụ, và làm sao chứng minh đã gửi bao nhiêu HTTP requests tới server**.

Các ví dụ minh họa Java 17+, JDK HttpClient, Apache HttpClient 5, OkHttp 4.x, Spring Framework 6.1+ (RestClient/WebClient), Reactor, Spring Cloud OpenFeign và Resilience4j 2.x. API có thể khác giữa release trains; luôn kiểm tra dependency/version của dự án trước khi áp dụng. URL `https://api.partner.example` chỉ là ví dụ.

> **Quy tắc cốt lõi:** Một lời gọi nghiệp vụ không đồng nghĩa một HTTP attempt. Retry ở nhiều tầng có thể **nhân số lần gửi**, và một lỗi timeout sau POST **không chứng minh server chưa xử lý**. Khi cần retry, hãy có một chính sách tổng thể về **idempotency, khả năng phát lại body, attempt budget và deadline**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **logical operation**, **client invocation**, **HTTP attempt/exchange**, **transport reconnect**, **redirect** và **resubscription**.
2. Chỉ ra trách nhiệm và phạm vi hiểu biết của retry ở transport, framework, resilience và application.
3. Giải thích vì sao một lời gọi bên ngoài có thể gây tới `2 × 3 × 2 = 12` lần gửi khi các tầng retry chồng nhau.
4. Phân biệt HTTP status `429`/`503` với `IOException`, lỗi codec và lỗi nghiệp vụ, đồng thời hiểu `RetryableException` không phải một giấy phép retry.
5. Chọn một điểm sở hữu retry, giới hạn attempts và deadline xuyên mọi tầng.
6. Quyết định an toàn retry cho GET, PUT, DELETE, POST, PATCH theo semantics HTTP, idempotency và replayability.
7. Cấu hình/vô hiệu hóa retry có chủ đích với Apache HC5, OkHttp, Spring RestClient/WebClient, OpenFeign và Resilience4j.
8. Xử lý `Retry-After`, backoff/jitter, cancellation và các kết quả **chưa xác định** sau mất response.
9. Viết test HTTP loopback kiểm tra **request count thực** khi status lỗi, retry lồng nhau và POST mất response.
10. Xây observability tách số lời gọi logic, lần thử ở từng tầng và số request tới upstream.

## 2. Một nghiệp vụ có thể đi qua bốn tầng retry

Giả sử application gọi dịch vụ đơn hàng:

~~~mermaid
flowchart TD
    A["Một nghiệp vụ: tra cứu đơn A-42"] --> B["Retry ở ỨNG DỤNG / orchestration"]
    B --> C["Retry ở RESILIENCE: Resilience4j, Spring Retry"]
    C --> D["Retry ở FRAMEWORK: Feign, WebClient pipeline / policy"]
    D --> E["Retry ở TRANSPORT: OkHttp / Apache / Netty / JDK"]
    E --> F["DNS / TCP / TLS / HTTP exchange"]
    F --> G["Gateway / server đối tác"]
    G --> H["HTTP status, body hoặc connection error"]
    H --> E
~~~

Các mũi tên không khẳng định thứ tự cố định của mọi ứng dụng. Có hệ thống gắn Resilience4j **bên ngoài** Feign proxy, có hệ thống dùng Spring Retry **trong** service, còn Reactor `retryWhen` là toán tử trên publisher. Tên tầng ở đây biểu thị **quyền sở hữu chính sách**, không phải mỗi thư viện chỉ nằm đúng một lớp duy nhất.

| Tầng retry | Ví dụ | Biết thông tin gì? | Rủi ro điển hình |
| --- | --- | --- | --- |
| **Transport** | OkHttp `retryOnConnectionFailure`, Apache HttpClient 5 retry strategy, một số recovery của engine | Socket, route, protocol, I/O, mức độ request có thể phát lại | Phát lại sau một lỗi mơ hồ mà nghiệp vụ chưa biết; nhiều exchange trong một call |
| **Framework/client integration** | Feign `Retryer`/`ErrorDecoder`, HTTP proxy/interceptor, Reactor `retryWhen` quanh WebClient | Method/headers, exception/status tùy API, request/response mapping | Cấu hình chung retry cả POST, 503 không được phân loại đúng, retry ẩn qua proxy |
| **Resilience** | Resilience4j Retry, Spring Retry `@Retryable`, policy kết hợp CB/rate limit | Exception/result của lần gọi được bọc, timeout và metric chung | Retry lồng tầng, nhân tải, tính sai circuit-breaker metrics |
| **Ứng dụng/nghiệp vụ** | Service orchestrator, payment workflow, job reconciler | Order ID, idempotency key, trạng thái server, SLA và tác dụng phụ | Tự viết vòng lặp không giới hạn; đổi key ở mỗi attempt; coi timeout là thất bại cuối |

**Framework retry** không phải một công tắc chung luôn bật trong Spring: `RestClient` chủ yếu cung cấp HTTP API và status handlers; retry có thể được gắn bởi code ứng dụng hoặc resilience. `WebClient` cũng không mặc nhiên retry mọi 503 chỉ vì dùng reactive. Trong Spring Cloud OpenFeign, chính sách Feign retry mặc định thường là `Retryer.NEVER_RETRY`, khác Feign core.

## 3. Định nghĩa rõ “một lần” là một lần nào

Từ “request” thường được dùng cho nhiều cấp, gây nhầm khi đọc metric:

- **Logical operation:** một hành động nghiệp vụ như “tạo thanh toán cho order A-42”. Có một operation ID duy nhất.
- **API method invocation:** Java gọi `paymentClient.create(...)` một lần.
- **Publisher subscription:** một lần subscribe `Mono`/`Flux` của WebClient; retryWhen có thể resubscribe.
- **HTTP attempt/exchange:** một bộ request headers/body được gửi để nhận một response. Redirect hoặc authentication follow-up có thể tạo thêm exchange.
- **TCP/TLS connection attempt:** mở socket/handshake, có thể diễn ra trước exchange hoặc được bỏ qua khi reuse connection.
- **Server receipt:** request đã tới server/gateway kiểm thử. Connection attempt trước khi gửi headers có thể không tạo recorded request.
- **Business side effect:** transaction đã commit hoặc job/event đã được tạo; có thể xảy ra một lần dù nhiều HTTP attempts nếu server chống trùng đúng.

Một `connectStart` không có nghĩa một HTTP request mới đã đến server. Ngược lại, một HTTP/2 connection có thể phục vụ nhiều request streams.

~~~text
operationId=OP-42
  applicationAttempt=1
    resilienceAttempt=1
      frameworkAttempt=1
        transportExchange=1 -> GET -> 503
        transportExchange=2 -> GET -> connection reset
      frameworkAttempt=2
        transportExchange=3 -> GET -> 503
    resilienceAttempt=2
      frameworkAttempt=3
        transportExchange=4 -> GET -> 200
=> 1 nghiệp vụ, 2 resilience attempts, 3 framework attempts,
   4 HTTP exchanges, và số lần mở TCP có thể còn khác.
~~~

Sơ đồ số đếm chỉ minh họa. Nếu chỉ ghi `client.getOrder() called=1` hoặc response cuối `200`, bạn sẽ **không phát hiện được** chuỗi thất bại trước đó.

## 4. Retry ở transport: phục hồi mạng nhưng thiếu ngữ cảnh nghiệp vụ

Transport tập trung vào **DNS/route, TCP, TLS, proxy, kết nối tái sử dụng và truyền bytes**. Nó có thể cố phục hồi lỗi kết nối hoặc theo HTTP follow-up tùy engine và cấu hình. Điểm mạnh là xử lý lỗi thấp tầng; hạn chế là nó không biết “POST thanh toán này đã tạo giao dịch chưa”.

### 4.1. Apache HttpClient 5

Apache HttpClient 5 classic có `HttpRequestRetryStrategy` và cấu hình qua `HttpClients.custom()`. Để cho tầng nghiệp vụ làm chủ các attempts, có thể tắt retry tự động:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// Trong ứng dụng, apache là client dùng chung, đóng khi shutdown.
~~~

Nếu muốn policy riêng ở transport, có thể dùng `setRetryStrategy(...)` với một strategy tương thích phiên bản HttpClient 5. **Không giả định mọi response `503` hay mọi IOException được mặc định retry**: strategy có tiêu chí status, method, loại exception và khả năng phát lại entity.

Một số API Apache có `HttpEntity.isRepeatable()` để đánh giá khả năng đọc lại entity. Nó trả lời câu hỏi **“có phát lại bytes không?”**, không trả lời câu hỏi **“lặp POST có tạo giao dịch trùng không?”**.

| Tình huống | Ý nghĩa đối với transport |
| --- | --- |
| DNS thất bại | Thường chưa có HTTP request đến origin, nhưng có thể liên quan proxy/route khác |
| Socket cũ bị server đóng | Engine có thể thử connection mới nếu policy cho phép |
| POST body đã gửi, response mất | **Không thể kết luận** side effect chưa xảy ra |
| Response 503 + `Retry-After` | Cần policy status cụ thể và ngân sách; không tự suy mặc định |
| Response body chưa đóng | Có thể giữ connection và làm retry mới chờ pool |

**Không nên** để Apache retry tự động và Resilience4j cùng retry mà không biết trần tổng số attempts.

### 4.2. OkHttp

OkHttp có hỗ trợ phục hồi một số lỗi kết nối qua `retryOnConnectionFailure(...)`. Ví dụ cấu hình theo hướng giao quyền điều phối retry cho tầng ngoài:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .retryOnConnectionFailure(false)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .callTimeout(4, TimeUnit.SECONDS)
        .build();
~~~

- `retryOnConnectionFailure(false)` tắt một nhóm **network recovery retries** bên trong OkHttp.
- `followRedirects(false)`/`followSslRedirects(false)` là **redirect policies**, không phải resilience retry. Redirect có thể tạo thêm HTTP exchanges với method/body khác.
- `callTimeout` giới hạn **một OkHttp Call**, không tự giới hạn một workflow có nhiều Calls do service tạo.
- `Call` là one-shot: một attempt mới do application quản lý cần tạo `newCall(request)` mới.
- `RequestBody.isOneShot()`/body streaming và phiên bản OkHttp ảnh hưởng replayability; không assume body nào cũng có thể replay.

Tắt retries **không có nghĩa** tất cả hoạt động handshake, proxy authentication hoặc transport follow-up đã biến mất; xác minh trên HTTP server đích và phiên bản OkHttp thực.

### 4.3. JDK HttpClient

JDK `java.net.http.HttpClient` (Java 17+) không cung cấp một API tương đương `Retryer.Default` cho policy nghiệp vụ “retry `503` ba lần”. Thông thường ứng dụng phải tự quản lý loop hoặc dùng resilience. JDK HttpClient có những cơ chế nội bộ về kết nối/protocol theo implementation; đừng khẳng định một lời gọi luôn là một physical exchange.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

`connectTimeout` không giới hạn **toàn bộ request**; `HttpRequest.timeout(...)` giới hạn một request, không tự bao phủ backoff và các lần gửi mới của vòng retry ứng dụng.

### 4.4. Reactor Netty / WebClient connector

Trong Spring WebClient, `ReactorClientHttpConnector` thường gắn Reactor Netty `HttpClient`, nơi quản lý connection pool, timeout, redirects và behavior I/O. Những logic phục hồi network tùy connector/version **không phải** chính sách nghiệp vụ đầy đủ cho retry 429/503.

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(3))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

Với reactive client, response body và cancellation là một phần lifecycle của exchange. Không trả raw `ClientResponse` ra ngoài `exchangeToMono/Flux` rồi đọc sau khi body đã được release. Retry tạo subscriptions mới có thể giữ pool/buffer lâu nếu nhánh lỗi không dọn body.

Khi **chỉ cần status** và chủ động bỏ response body, hãy thể hiện việc dọn body ngay trong callback của `exchangeToMono`:

~~~java
import reactor.core.publisher.Mono;

Mono<Integer> statusOnly = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));
~~~

Đây là ví dụ **status-only**, không phải retry policy. Nếu muốn phát lỗi cho `retryWhen` khi HTTP 503, cần chuyển status thành tín hiệu `onError` trong callback hoặc dùng `retrieve()` với default status handling; nếu không thì retry operator không có lỗi để nhận diện. Đừng vừa giải mã `bodyToMono(...)` vừa cố đọc lại cùng response body sau khi đã release.

## 5. Retry ở framework: Feign, RestClient, WebClient

Tầng framework thường biết **HTTP method, URI, status, serializer/decoder, exception** hơn transport, nhưng vẫn không tự có trạng thái business transaction của đối tác. Cần phân biệt khả năng xử lý status với việc **thực sự gửi lại**.

### 5.1. Spring RestClient không tự retry mọi status lỗi

~~~java
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

String result = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(String.class);
~~~

Theo mặc định, `retrieve()` có thể chuyển response 4xx/5xx thành exception như `HttpClientErrorException` hoặc `HttpServerErrorException`. **Ném exception không đồng nghĩa retry**. Retry chỉ xảy ra nếu tầng ngoài bắt và gọi lại, thư viện resilience có policy, hoặc transport phía dưới retry.

Nếu ứng dụng dùng Apache HC5 dưới `RestClient`, phải kiểm tra cả Apache `HttpRequestRetryStrategy`. Một `RestClient` bean mới **không tự tạo** một chính sách retry hoặc pool độc lập nếu các bean chia sẻ request factory/HTTP engine.

### 5.2. Spring WebClient và retryWhen

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> order = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error ->
                        error instanceof
                                WebClientResponseException.ServiceUnavailable))
        .timeout(Duration.ofSeconds(4));
~~~

Trong ví dụ:

- `retryWhen` là **Reactor operator**, không phải retry tự động của transport. Khi nguồn publisher cold được resubscribe, có thể phát một HTTP request mới.
- `Retry.backoff(2, ...)` cho tối đa **hai retries bổ sung** sau attempt đầu, khác ý nghĩa một số `maxAttempts` của các thư viện khác.
- `filter(...)` chỉ cho retry **HTTP 503** đã được `retrieve()` chuyển thành `WebClientResponseException.ServiceUnavailable`. Không retry mọi lỗi JSON/authorization.
- `timeout(...)` đặt **bên ngoài** `retryWhen` để giới hạn cả chuỗi retry/backoff trong pipeline đó.
- Nếu đặt `timeout(...)` **trước** `retryWhen`, mỗi subscription có thể có timeout riêng, khiến tổng thời gian dài hơn.

**Cảnh báo:** nếu dùng `exchangeToMono(...)` và **không** chuyển response 503 thành `Mono.error(...)`, `retryWhen` sẽ không thấy một lỗi 503 để retry. Chọn status handling và retry filter nhất quán.

### 5.3. Spring Cloud OpenFeign khác Feign core

Feign core sử dụng `feign.Retryer`, `RetryableException` và `ErrorDecoder`. Trên các phiên bản Feign core thông dụng, `Retryer.Default` có khả năng thử lại một số lỗi retryable. **Spring Cloud OpenFeign theo cấu hình mặc định thông dụng khai báo `Retryer.NEVER_RETRY`** để vô hiệu hóa retry tự động tại tầng Feign.

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

// Fragment của cấu hình @FeignClient cụ thể:
@Bean
Retryer retryer() {
    // Chủ động không thử lại ở tầng Feign.
    return Retryer.NEVER_RETRY;
}
~~~

Nếu chọn retry tại Feign cho một client chỉ đọc:

~~~java
@Bean
Retryer retryer() {
    // Ví dụ: tối đa 3 attempts khi Feign tạo RetryableException.
    return new Retryer.Default(200, 1000, 3);
}
~~~

**Không coi `503` luôn tạo `RetryableException`.** `ErrorDecoder.Default` có thể ánh xạ response status lỗi thành `FeignException` thường; khi `Retry-After` hợp lệ, một số Feign versions có thể trả `RetryableException`. Chỉ những lỗi Feign coi là retryable mới đi qua Retryer. Nhiều tầng như Spring Retry/Resilience4j bao quanh `@FeignClient` vẫn có thể gửi lại request dù Retryer là `NEVER_RETRY`.

### 5.4. Spring Retry ở service layer

`@Retryable` là cách khai báo retry bằng Spring proxy/AOP; nó **không phải mặc định của Spring RestClient**.

~~~java
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;

@Service
public class OrderQueryService {
    private final RestClient client;

    public OrderQueryService(RestClient client) {
        this.client = client;
    }

    @Retryable(
            retryFor = HttpServerErrorException.ServiceUnavailable.class,
            maxAttempts = 3,
            backoff = @Backoff(delay = 200))
    public String findOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .body(String.class);
    }
}
~~~

Cần bật Spring Retry theo cấu hình dự án (thường `@EnableRetry` và dependency phù hợp). Spring AOP proxy chỉ bắt được lời gọi **đi qua proxy**, nên **self-invocation** `this.findOrder(...)` trong cùng bean không kích hoạt retry theo cách thông thường. Cũng cần đảm bảo status exception thực sự khớp `retryFor`, và không đặt annotation này lên POST tạo side effect chỉ vì tiện.

**Lưu ý số lần:** `maxAttempts = 3` trong ví dụ Spring Retry thường tính **cả lần đầu**; trong Reactor `Retry.backoff(2, ...)` là **hai retries bổ sung**. Đọc semantics thật, đừng trộn hai loại tham số.

## 6. Retry ở resilience: Resilience4j, CircuitBreaker, RateLimiter, Bulkhead

Thư viện resilience thường nằm quanh một `Supplier`, `Callable`, `CompletionStage` hoặc reactive publisher. Nó có thông tin về **lần gọi được trang trí và kết quả/exception**, đồng thời hỗ trợ metrics và cấu hình chính sách nhất quán; nhưng nó không tự biết mọi protocol retry nội bộ hoặc business side effects.

### 6.1. Resilience4j Retry cho một GET đồng bộ

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;
import org.springframework.web.client.HttpServerErrorException;

RetryConfig config = RetryConfig.custom()
        .maxAttempts(3) // 1 attempt đầu + tối đa 2 retries
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof
                        HttpServerErrorException.ServiceUnavailable)
        .build();

Retry retry = Retry.of("partner-orders-get", config);

Supplier<String> oneGet = () -> restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(String.class);

String order = Retry.decorateSupplier(retry, oneGet).get();
~~~

Ở ví dụ Resilience4j 2.x này:

- `maxAttempts(3)` tính **tổng lần gọi supplier tối đa**.
- Retry chỉ áp dụng cho `HttpServerErrorException.ServiceUnavailable`, không retry 400/401/JSON decode error hoặc mọi exception.
- Nếu Apache request factory bên dưới cũng retry, **mỗi supplier invocation có thể chứa nhiều HTTP exchanges**; Resilience4j count không phản ánh tổng physical attempts.
- `waitDuration` của ví dụ là cố định, **chưa có Retry-After, jitter hoặc deadline tổng**. Production có thể cấu hình `IntervalFunction`/`IntervalBiFunction` theo phiên bản và policy.
- `Retry.decorateSupplier` không tự buộc upstream server thực thi idempotency.

### 6.2. CircuitBreaker và Retry không thể tùy tiện đổi thứ tự

Hai cấu hình sau **không giống nhau**:

~~~java
// A: CircuitBreaker ở BÊN TRONG Retry.
// Mỗi lần Retry gọi supplier sẽ đi qua CircuitBreaker.
Supplier<String> a = Retry.decorateSupplier(
        retry,
        CircuitBreaker.decorateSupplier(circuitBreaker, oneGet));

// B: CircuitBreaker ở BÊN NGOÀI Retry.
// CircuitBreaker nhìn kết quả tổng của chuỗi retries.
Supplier<String> b = CircuitBreaker.decorateSupplier(
        circuitBreaker,
        Retry.decorateSupplier(retry, oneGet));
~~~

Đoạn này là **fragment**, giả định đã có biến `circuitBreaker` kiểu `io.github.resilience4j.circuitbreaker.CircuitBreaker`. Trong phương án A, một logical operation có thể đóng góp nhiều lần gọi vào circuit-breaker metrics; trong phương án B, breaker có thể chỉ nhìn kết quả tổng của chuỗi retry. Hệ quả liên quan ngưỡng mở circuit, độ trễ, phân loại lỗi và khả năng tiếp tục gọi khi breaker đã OPEN.

Khi CircuitBreaker OPEN, `CallNotPermittedException` thông thường **không nên được retry ngay** vì sẽ lặp việc bị từ chối, tăng CPU/log. Retry filter phải loại lỗi này nếu wrapper khiến nó đi qua retry.

### 6.3. RateLimiter và Bulkhead cũng cần vị trí đúng

- **RateLimiter ngoài Retry:** một operation có thể chỉ lấy một permit mặc dù bên trong tạo nhiều HTTP attempts; dễ vi phạm QPS upstream.
- **RateLimiter trong Retry:** mỗi attempt cần xin permit, giúp tính quota theo request thật hơn, nhưng tổng latency tăng.
- **Bulkhead ngoài Retry:** giữ slot cho toàn chuỗi, kể cả backoff, có thể làm giảm concurrency hữu ích.
- **Bulkhead trong Retry:** chỉ giữ slot cho từng attempt, nhưng cần chính sách fairness/queue và không phát lại ngay khi pool bão hòa.
- **TimeLimiter:** timeout của future/publisher có thể ngừng chờ hoặc gửi cancellation signal; **không chứng minh server đã dừng/rollback**.

Không có một thứ tự luôn đúng cho mọi dịch vụ. **Định nghĩa rõ mỗi limiter đo logical operation hay physical attempts** rồi kiểm thử với lỗi chậm, concurrency và cancellation.

## 7. Retry ở ứng dụng: nơi hiểu idempotency và kết quả nghiệp vụ

Tầng ứng dụng thường là nơi biết rõ:

- Đây là **GET tra cứu** hay **POST thanh toán**?
- Request này có tạo side effect không?
- Đối tác có hỗ trợ **Idempotency-Key** và cách đối soát không?
- Có thể kiểm tra trạng thái theo `operationId` hoặc `externalTransactionId` không?
- Ngân sách SLA còn bao nhiêu và caller đã hủy chưa?
- Khi kết quả chưa rõ, trạng thái nên là `PENDING_VERIFICATION` hay thất bại cuối?

Tầng ứng dụng có thể trực tiếp retry, hoặc **chỉ quy định policy** rồi ủy thác thực hiện cho resilience. Điều quan trọng là **một chủ sở hữu ngân sách tổng**.

### 7.1. Một kết quả chưa rõ không đồng nghĩa thất bại

~~~mermaid
sequenceDiagram
    participant A as Application
    participant C as HTTP client
    participant S as Payment server
    participant DB as Transaction store
    A->>C: POST payment(operationId=OP-42)
    C->>S: POST + Idempotency-Key=OP-42
    S->>DB: COMMIT payment P-100
    DB-->>S: Thành công
    S--xC: Response 201 bị mất
    C-->>A: IOException / timeout
    Note over A: Không được kết luận payment FAILED
    A->>S: GET status theo OP-42
    S-->>A: SUCCEEDED, paymentId=P-100
~~~

**Client timeout không chứng minh server chưa xử lý.** Retry một POST mới với key khác có thể tạo thanh toán trùng. Nếu đối tác có idempotency contract bền vững, có thể gửi lại **cùng key và cùng semantics payload** trong giới hạn; nếu không, cần truy vấn trạng thái/đối soát thay vì retry mù.

### 7.2. Mô hình trạng thái cho thao tác có side effect

| Trạng thái phía caller | Điều đã biết | Hành động hợp lý |
| --- | --- | --- |
| `CREATED` | Chuẩn bị thao tác, chưa gửi | Gửi khi đủ điều kiện |
| `IN_FLIGHT` | Đã bắt đầu gửi | Theo dõi deadline và correlation ID |
| `SUCCEEDED` | Có bằng chứng server xác nhận thành công | Ghi kết quả, không gửi lại |
| `FAILED_CONFIRMED` | Server/status contract xác nhận lỗi cuối và chưa có effect tương ứng | Kết thúc hoặc sửa input theo nghiệp vụ |
| `OUTCOME_UNKNOWN` | Timeout/reset sau khi có thể đã gửi | Tra cứu, idempotent retry nếu contract cho phép |
| `PENDING_VERIFICATION` | Chưa xác định được, cần đối soát | Theo dõi trạng thái qua cơ chế nghiệp vụ |
| `CANCEL_REQUESTED` | Caller muốn hủy workflow | Gọi API hủy nghiệp vụ nếu có; không coi socket cancel là rollback |

Tránh gộp `CALL_FAILED` và `BUSINESS_FAILED`. Có thể đồng thời **client call timeout** nhưng **server đã commit**. Muốn có tính đúng đắn cuối cùng, cần trạng thái bền vững/transactional outbox/inbox hoặc quy trình đối soát phù hợp.

## 8. Công thức retry amplification: tại sao 2 × 3 × 2 đáng sợ?

Giả sử một workflow vô tình có:

- **Application:** tối đa 2 invocations khi lỗi.
- **Resilience4j:** tối đa 3 supplier attempts mỗi invocation.
- **Transport:** tối đa 2 physical HTTP attempts cho mỗi supplier attempt nếu lỗi thuộc loại được phục hồi.

Trong trường hợp xấu **mọi tầng đều kích hoạt hết giới hạn**, số HTTP attempts tối đa có thể là:

\[
N_{\text{HTTP}} \le N_{\text{app}} \times N_{\text{resilience}} \times N_{\text{transport}}
= 2 \times 3 \times 2 = 12
\]

**Dấu “≤” rất quan trọng:** không phải mọi lỗi/engine cho phép cả ba vòng retry chạy hết; ví dụ response 400 thường không tạo transport retry, và một số lần thử có thể thất bại trước khi gửi HTTP. Công thức là **giới hạn trên giả định**, hữu ích để phát hiện ngân sách vô tình bị nhân.

| Tầng | Attempt count cấu hình | Số invocations tối đa tích lũy |
| --- | ---: | ---: |
| Application | 2 | 2 |
| Resilience trong application | 3 mỗi lần | 6 |
| Transport trong resilience | 2 mỗi lần | **12** |

Nếu có 100 nghiệp vụ/giây và mọi tầng retry hết, upstream có thể bị đề nghị xử lý tới **1.200 HTTP attempts/giây** chỉ từ nguồn đó, thay vì 100. Cộng nhiều instances, gateway retries và traffic khác, retry storm có thể kéo dài sự cố upstream.

### 8.1. Retry không phải redirect, nhưng cả hai tạo thêm exchanges

- **Retry:** gửi lại request/follow-up theo policy sau lỗi hoặc kết quả không mong muốn.
- **Redirect:** gửi request tới URI khác theo `3xx Location`; `301/302/303` có thể đổi method, `307/308` có semantics giữ method/body nếu follow.
- **Authentication follow-up:** thêm Authorization/credentials sau challenge.
- **Hedged request:** chủ động gửi song song bản sao trước khi biết attempt đầu thất bại.
- **WebClient resubscribe:** mỗi subscription vào cold source có thể tạo HTTP exchange mới, kể cả khi không gọi tên là “retry”.

Tất cả có thể làm **actual request count khác logical operation count**. Hãy đo request ở server/gateway và phân biệt loại nguyên nhân, thay vì gom mọi exchange bổ sung vào một metric `retry_count`.

### 8.2. Một hoạt động mạng có thể không thành request server

Khi DNS/TCP/TLS thất bại trước khi HTTP headers được gửi, transport có thể đã “attempt” kết nối nhưng server HTTP **không ghi nhận** request. Vì vậy:

\[
N_{\text{logical}} \ne N_{\text{HTTP exchanges}} \ne N_{\text{server received}}
\]

Trong test, `MockWebServer.getRequestCount()` đếm request được server ghi nhận; nó **không** đếm mọi lần TCP connect fail. Kết hợp metrics ở client transport và server mới đủ để giải thích các khoảng chênh.

## 9. Phân loại lỗi: retry hay sửa request?

| Kết quả/lỗi | Có khả năng retry? | Chính sách cần xem |
| --- | --- | --- |
| HTTP `200–299` | Không | Decode body theo contract, không gửi lại vì “muốn chắc” |
| HTTP `301–308` | Là vấn đề redirect, không mặc nhiên retry | Target/origin/method/body/credentials, hop limit |
| HTTP `400` / `415` | Thường **không** | Sai JSON/media type, phải sửa request |
| HTTP `401` / `403` | Không retry y nguyên | Xác thực/quyền; token refresh phải có policy riêng |
| HTTP `404` | Thường không | Có thể là kết quả nghiệp vụ bình thường |
| HTTP `409` / `412` | Không retry mù | Conflict/optimistic concurrency, cần đọc lại trạng thái |
| HTTP `408` | Có thể xét | Request đã/ chưa được xử lý tùy timing/server; idempotency |
| HTTP `425` | Phụ thuộc semantics early data | Không đánh đồng với mọi transient status |
| HTTP `429` | Có thể | Rate limit, `Retry-After`, quota, budget |
| HTTP `500` | Không mặc nhiên | Chỉ khi contract xác nhận lỗi tạm thời/an toàn retry |
| HTTP `502` / `503` / `504` | Có thể | Gateway/upstream, deadline, effect state chưa rõ |
| DNS tạm thời / ConnectException | Có thể với GET | Phân biệt lỗi cấu hình cố định, proxy, còn budget |
| SSL certificate/hostname invalid | **Không retry mù** | Sửa trust store/certificate/destination |
| Connection reset sau gửi body | Kết quả **không chắc chắn** | POST cần idempotency/reconciliation |
| Read timeout khi chờ response | Kết quả **không chắc chắn** | Không kết luận server đã dừng |
| JSON decoder/schema error | Không retry y nguyên | Kiểm tra Content-Type, schema, phiên bản API |
| Pool acquire timeout | Thường cần giảm tải/fail fast | Retry ngay thường làm pending queue lớn hơn |
| Circuit breaker OPEN | Không retry ngay | Trả lỗi có kiểm soát; chờ recovery policy |
| User cancellation/deadline hết | Không tiếp tục attempts | Dừng workflow gọi mạng, tách đối soát nghiệp vụ |

**Retryability không là thuộc tính riêng của status code.** Nó phụ thuộc **method + lỗi + contract + body replayability + ngân sách + khả năng bảo vệ side effect**. Với HTTP 503 sau POST, server vẫn có thể đã commit trước khi gateway trả 503.

## 10. Idempotency và body replayability là hai điều kiện độc lập

| Method/tình huống | HTTP semantics điển hình | Retry cần điều kiện gì? |
| --- | --- | --- |
| GET/HEAD | Safe, idempotent | Lỗi transient, ngân sách và contract hợp lệ |
| PUT thay thế tài nguyên | Idempotent về hiệu ứng mong muốn | Body replayable, ETag/If-Match, xử lý concurrency |
| DELETE | Idempotent về hiệu ứng mong muốn | Response có thể khác (204 rồi 404); hợp đồng phải rõ |
| POST tạo đơn/giao dịch | Không mặc nhiên idempotent | Idempotency key ở server, truy vấn trạng thái hoặc đối soát |
| PATCH phép cộng/trừ | Không mặc nhiên idempotent | Chống trùng/ETag hoặc lệnh có operation ID |
| PATCH gán giá trị cố định | Có thể idempotent tùy semantics | Xem contract và điểm commit của server |
| Streaming upload | Method không quyết định replayability | Nguồn bytes có thể mở lại, kích thước/boundary/checksum nhất quán |

### 10.1. Repeatable body trả lời câu hỏi về bytes

**Repeatable** có nghĩa client có thể cung cấp lại nội dung body khi làm attempt khác. Ví dụ:

- String/byte array hoặc DTO được serialize ổn định thường dễ phát lại.
- `Apache HttpEntity.isRepeatable()` cho biết một entity có hỗ trợ phát lại.
- OkHttp `RequestBody.isOneShot()` và cơ chế body streaming phụ thuộc version/implementation.
- `InputStream` đã tiêu thụ một lần, publisher phát dữ liệu live, multipart từ nguồn không rewind có thể **không** phát lại.
- Một file có thể mở lại nhưng đã **bị sửa giữa hai attempts**, nên bytes không còn tương đương.
- JSON có timestamp, nonce hoặc ID sinh lại tại mỗi attempt có thể thay đổi semantics dù body vẫn serialize được.

**Replayable không đồng nghĩa safe:** một POST có thể tạo hai đơn hàng với cùng bytes.

### 10.2. Server idempotency contract phải thực sự tồn tại

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-v1

{"orderId":"A-42","amount":1000,"currency":"VND"}
~~~

Để header `Idempotency-Key` giúp chống trùng, **server** phải thực thi hợp đồng:

1. Một key xác định một logical operation trong scope/tenant phù hợp.
2. Cùng key và cùng payload semantics không tạo side effect mới.
3. Concurrent requests với cùng key được xử lý nguyên tử hoặc có trạng thái rõ ràng.
4. Khi thao tác đã hoàn tất, server trả trạng thái/kết quả đã lưu hoặc cho tra cứu.
5. Cùng key nhưng payload khác bị từ chối theo contract.
6. TTL/retention phải đủ để xử lý retries và đối soát.
7. Cơ chế ghi idempotency record và side effect phải tránh lỗ hổng crash giữa các bước.

Chỉ đặt header ở client **không tự làm POST idempotent**. Khi một client bị timeout sau commit, ứng dụng phải giữ cùng key nếu retry theo contract, hoặc tra cứu trạng thái trước khi thử tiếp.

### 10.3. Không sinh idempotency key mới cho mỗi attempt

Sai:

~~~java
for (int attempt = 1; attempt <= 3; attempt++) {
    String key = java.util.UUID.randomUUID().toString();
    // Mỗi attempt bị coi là nghiệp vụ mới: nguy hiểm.
    sendPayment(command, key);
}
~~~

Đúng về mặt ranh giới logic:

~~~java
String operationKey = createStableOperationKey(command.operationId());

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    // Chỉ chạy loop khi server hỗ trợ idempotency, body replayable,
    // đã kiểm tra lỗi retryable và còn deadline.
    sendPayment(command, operationKey);
}
~~~

Hai đoạn là **pseudocode minh họa chính sách**: `sendPayment` và `createStableOperationKey` là các hàm của ứng dụng. Đoạn thứ hai **không** có đủ các điều kiện kiểm soát để chạy production một mình; một vòng lặp “retry tất cả” vẫn nguy hiểm dù giữ cùng key nếu server không hỗ trợ đúng.

## 11. Retry-After, backoff, jitter và deadline

Một downstream có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

Hoặc:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` có thể biểu diễn **số giây chờ** hoặc **HTTP-date**. Một policy production cần:

- Parse cả hai định dạng được hỗ trợ; xử lý giá trị sai theo fallback an toàn.
- Tôn trọng giới hạn `Retry-After` của server trong ngân sách nghiệp vụ.
- Nếu server yêu cầu chờ lâu hơn deadline/SLA, **không retry sớm hơn khuyến nghị chỉ để đủ số attempts**; dừng hoặc chuyển trạng thái phù hợp.
- Dùng **exponential backoff** và **jitter** cho lỗi tạm thời để tránh retry đồng bộ theo cụm.
- Có **max attempts**, **max elapsed time**, **max concurrency** và tổng quota.
- Không sleep trên Reactor event loop; dùng non-blocking delay operator.
- Không giữ connection/response body đang mở trong khi backoff.

Công thức exponential backoff:

\[
d_n = \min(d_{\max},\; d_0 \times 2^{n-1})
\]

Một cách thêm **full jitter** là lấy ngẫu nhiên từ khoảng `[0, d_n]` cho mỗi lần thử. Ví dụ `d0=200ms`, `dmax=2s` cho các trần lần lượt 200, 400, 800, 1600, 2000 ms.

### 11.1. Tổng thời gian không chỉ là tổng read timeout

Nếu một attempt có read timeout 5 giây, ba attempts cộng hai khoảng backoff có thể vượt 15 giây. `callTimeout`/`requestTimeout` của client thường giới hạn một call; khi service tạo nhiều Calls, tổng budget vẫn cần quản lý ở application/resilience.

~~~text
Business deadline: 8s
  Attempt 1: pool wait 0.2s + connect 0.5s + response 2.5s = 3.2s
  Backoff: 0.4s
  Attempt 2: response timeout 3.0s = 3.0s
  Backoff: 0.8s
  Còn 0.6s -> không nên bắt đầu attempt mới cần >0.6s
~~~

Các con số chỉ minh họa. Khi tính deadline trên một process, dùng `System.nanoTime()` hoặc cơ chế monotonic time, không dùng wall-clock chênh lệch có thể nhảy do NTP. Với `Retry-After` HTTP-date, phải parse theo UTC và xét clock skew.

### 11.2. Một policy có đủ hai ngân sách

Cần tách:

- **Attempt budget:** tối đa bao nhiêu lần đưa một request mới ra mạng? Tính cả lần đầu.
- **Time budget:** tối đa bao lâu cho toàn logical operation, gồm pool wait, connect, body, backoff, retries, cancellation handling.

Một policy chỉ đặt `maxAttempts=3` có thể vẫn treo lâu khi mỗi attempt chậm; chỉ đặt deadline mà thiếu attempt cap có thể gây bão retry cực nhanh với lỗi tức thời.

## 12. Ví dụ JDK HttpClient: retry status có giới hạn, không lồng transport retry của ứng dụng

Ví dụ dưới đây là một **retry policy cho GET JSON nhỏ**, dùng JDK HttpClient và các status tạm thời `429`/`503`. Nó cố ý **không retry IOException** để tránh tuyên bố quá rộng khi chưa phân loại exception. Nó không phải policy cho POST và không áp dụng cho response body lớn.

### 12.1. Implementation có deadline và Retry-After

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.OptionalLong;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedGetRetrier {
    private final HttpClient client;
    private final int maxAttempts;
    private final Duration totalBudget;
    private final Duration perAttemptTimeout;

    public BoundedGetRetrier(
            HttpClient client, int maxAttempts,
            Duration totalBudget, Duration perAttemptTimeout) {
        if (maxAttempts < 1 || maxAttempts > 10
                || totalBudget.isZero() || totalBudget.isNegative()
                || perAttemptTimeout.isZero()
                || perAttemptTimeout.isNegative()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
        this.client = client;
        this.maxAttempts = maxAttempts;
        this.totalBudget = totalBudget;
        this.perAttemptTimeout = perAttemptTimeout;
    }

    public HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {

        // Caller phải validate scheme/host/port/allowlist trước khi gọi.
        long deadline = System.nanoTime() + totalBudget.toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new HttpTimeoutException("Total retry deadline");
            }

            Duration timeout = Duration.ofNanos(
                    Math.min(remaining, perAttemptTimeout.toNanos()));
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(timeout)
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            // BodyHandlers.ofString() dùng cho response body NHỎ.
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            boolean transientStatus = status == 429 || status == 503;
            if (!transientStatus || attempt == maxAttempts) {
                return response;
            }

            long maxDelay = TimeUnit.SECONDS.toNanos(2);
            long exponential = TimeUnit.MILLISECONDS.toNanos(200)
                    << Math.min(attempt - 1, 10);
            long jitter = ThreadLocalRandom.current().nextLong(
                    Math.min(maxDelay, exponential) + 1);

            // Nếu có Retry-After hợp lệ, không thử lại sớm hơn.
            OptionalLong retryAfter = retryAfterNanos(
                    response.headers());
            long delay = retryAfter.isPresent()
                    ? Math.max(jitter, retryAfter.getAsLong())
                    : jitter;

            // Không chờ và retry sau khi hết deadline.
            if (delay >= deadline - System.nanoTime()) {
                return response; // Trả status cuối để caller xử lý.
            }

            TimeUnit.NANOSECONDS.sleep(delay);
        }

        throw new AssertionError("Unreachable");
    }

    private static OptionalLong retryAfterNanos(
            HttpHeaders headers) {
        var value = headers.firstValue("Retry-After");
        if (value.isEmpty()) {
            return OptionalLong.empty();
        }

        String text = value.get().trim();
        try {
            if (text.matches("[0-9]{1,9}")) {
                return OptionalLong.of(
                        Duration.ofSeconds(Long.parseLong(text))
                                .toNanos());
            }

            Instant date = ZonedDateTime.parse(
                    text, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration duration = Duration.between(Instant.now(), date);
            return OptionalLong.of(
                    Math.max(0L, duration.toNanos()));
        } catch (DateTimeParseException
                | NumberFormatException | ArithmeticException invalid) {
            return OptionalLong.empty();
        }
    }
}
~~~

Sử dụng:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

BoundedGetRetrier retrier = new BoundedGetRetrier(
        client, 3, Duration.ofSeconds(5),
        Duration.ofSeconds(2));

HttpResponse<String> response = retrier.get(
        URI.create("https://api.partner.example/v1/orders/A-42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "GET failed, HTTP " + response.statusCode());
}

String json = response.body();
~~~

**Chính sách mà ví dụ chứng minh:**

1. Chỉ **GET** được đưa vào retrier; không phát lại POST do reuse code.
2. Retry có giới hạn **tối đa ba attempts tổng**.
3. Chỉ status **429/503** được thử lại; các response status khác trả ngay cho caller.
4. `Retry-After` hợp lệ là **thời gian chờ tối thiểu**; nếu không còn đủ deadline, trả response cuối thay vì retry sớm.
5. Backoff có jitter và trần 2 giây, không giữ response stream mở vì `ofString` đọc body xong.
6. Thời gian `totalBudget` bao gồm calls và backoff của **vòng này**, nhưng không ngăn client/transport tạo mọi loại HTTP exchange phụ trợ nội bộ; redirect đã bị tắt.
7. IOException, TLS failure, connection reset **được propagate** để tầng cao quyết định; không gán nhãn mọi IOException là transient.
8. Hàm có thể trả `429/503` nếu hết attempts/deadline; caller **không được** coi response đó là thành công.
9. `Thread.sleep` qua `TimeUnit.sleep` ở đây là blocking: phù hợp worker/thread đồng bộ, **không dùng trên Reactor event loop**.

**Giới hạn:** đây là mẫu giảng dạy, không phải thư viện production hoàn chỉnh. Nó chưa có metrics, structured logging, cancellation token, byte-size limits thực sự, rate limiter, circuit breaker, robust validation cho mọi HTTP-date/clock skew, hay doanh nghiệp hỗ trợ status query. Nếu `totalBudget.toNanos()` quá lớn cũng phải kiểm soát overflow khi cộng deadline; production thường chuẩn hóa một ngân sách thời gian nhỏ/hợp lý và kiểm tra input cấu hình.

## 13. Spring RestClient + Resilience4j: một chính sách retry do resilience sở hữu

Nếu dùng Spring RestClient với Apache HC5, một thiết kế dễ theo dõi là:

1. Tạo `CloseableHttpClient` riêng cho downstream.
2. Tắt **automatic transport retries** và redirects ngoài policy.
3. Đặt pool acquire/response timeout tại HTTP engine.
4. Dùng **một Retry** của Resilience4j ở tầng service cho GET idempotent.
5. Ghi metric per-attempt và có deadline tổng cho logical operation.

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

var apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient rest = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

RetryConfig config = RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof
                        HttpServerErrorException.ServiceUnavailable)
        .build();

Retry retry = Retry.of("orders-get", config);

Supplier<String> getOnce = () -> rest.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .body(String.class);

String json = Retry.decorateSupplier(retry, getOnce).get();

// apache là tài nguyên chung, đóng khi ứng dụng shutdown.
~~~

**Không có deadline tổng trong snippet này**; cần thêm theo SLA, đồng thời cấu hình transport timeouts và rate limit. Nếu người học copy `RetryConfig.maxAttempts(3)` rồi đồng thời bật retry tự động ở Apache, tổng HTTP exchanges có thể vượt 3. Response 503 của `retrieve()` sẽ được chuyển thành `HttpServerErrorException.ServiceUnavailable` theo behavior mặc định; nếu custom status handler thay đổi exception, predicate phải được cập nhật.

Một ứng dụng có cả Spring Retry `@Retryable` và Resilience4j cho cùng method cần xem lại để loại retry lặp chức năng.

## 14. Spring WebClient: retry một publisher không đồng nghĩa retry an toàn cho mọi method

Với WebClient, publisher HTTP thường là **cold**. `retryWhen` yêu cầu subscribe lại nguồn khi có error và predicate cho phép; điều đó thường tạo một HTTP request mới.

### 14.1. GET có budget

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(ex ->
                        ex instanceof
                            WebClientResponseException.ServiceUnavailable))
        .timeout(Duration.ofSeconds(4));
~~~

`maxBackoff`/`jitter` là ví dụ Reactor Retry API (dùng version phù hợp). Điều quan trọng:

- `timeout` ở ngoài `retryWhen` bao phủ toàn publisher retry này.
- `retryWhen` không tự giải thích 503 nếu bạn dùng `exchangeToMono` mà bỏ qua status.
- `timeout` hủy upstream subscription khi hết hạn, **không chứng minh server ngừng xử lý hoặc rollback**.
- Nếu publisher chứa thao tác phát sinh side effect trong `doOnSubscribe` hoặc tự sinh idempotency key mỗi lần subscribe, retry có thể làm thay đổi request.
- Một `Flux` streaming bị cancel sớm có thể vẫn để lại side effect phía server; cần đóng/release body và định nghĩa policy.

### 14.2. Đừng retry POST thanh toán chỉ bằng toán tử

~~~java
// CẢNH BÁO: Ví dụ anti-pattern, không copy vào production.
webClient.post()
        .uri("/v1/payments")
        .bodyValue(payment)
        .retrieve()
        .bodyToMono(PaymentResult.class)
        .retryWhen(Retry.max(3)); // Có thể gửi lại POST nhiều lần.
~~~

`Retry.max(3)` là tối đa **ba retries bổ sung** của Reactor; không tự yêu cầu idempotency key, kiểm tra body có phát lại được hoặc query server status. Nếu response 201 bị mất, pipeline có thể gửi lại POST và tạo giao dịch trùng.

Tốt hơn: ứng dụng tạo **stable operation ID** trước khi bắt đầu, dùng idempotency contract và xử lý lỗi mơ hồ thành trạng thái chờ xác minh; chỉ retry các trường hợp được server chấp nhận.

### 14.3. Thứ tự operators cũng ảnh hưởng timeout

~~~java
// Mỗi attempt có timeout 2 giây, tổng có thể vượt 2 giây.
Mono<String> perAttempt =
        source.timeout(Duration.ofSeconds(2))
              .retryWhen(retryPolicy);

// Toàn chuỗi source + retries tối đa 5 giây trong pipeline này.
Mono<String> wholeOperation =
        source.retryWhen(retryPolicy)
              .timeout(Duration.ofSeconds(5));
~~~

Hai đoạn là **fragment** giả định `source` và `retryPolicy` đã tạo. Một nguồn publisher có thể được subscribe lại và phát thêm request. Dù đặt timeout ngoài retry, nếu tầng service bên ngoài còn gọi lại cả pipeline, total business deadline vẫn có thể bị vượt; định nghĩa owner chung.

## 15. Case study: GET báo lỗi 503, hai tầng retry chồng nhau

Một đội vận hành cấu hình:

- Apache automatic retry hoặc custom transport retry: 2 physical attempts mỗi lần gọi wrapper.
- Resilience4j Retry: 3 invocations.
- Application handler cũng thử lại toàn operation 2 lần.

Ở điều kiện đủ để mọi tầng retry, request count có thể tăng đến **12**. Tuy nhiên, **status 503 không tự động khiến transport retry trong mọi cấu hình**. Để kiểm thử phép nhân một cách quyết định, có thể mô phỏng hai loop riêng bằng một client không có retry status tự động.

~~~java
// Demo SỐ LẦN GỬI, không phải production retry policy.
int networkAttempts = 0;

for (int app = 1; app <= 2; app++) {
    for (int resilience = 1; resilience <= 3; resilience++) {
        for (int transport = 1; transport <= 2; transport++) {
            // Mỗi send = một physical HTTP request trong test này.
            client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());
            networkAttempts++;
        }
    }
}

if (networkAttempts != 12) {
    throw new AssertionError("Sai phép tính");
}
~~~

**Bối cảnh:** `client` là JDK HttpClient không tự follow redirects; `request` là GET tới một server test và đoạn code cố ý **không dừng ở success** để minh họa giới hạn trên. Đây không phải một retry algorithm đúng: ứng dụng thật phải dừng ngay khi thành công, phân loại lỗi, backoff, deadline và không loop qua toàn bộ attempts vô điều kiện.

Nếu dùng MockWebServer, có thể enqueue 12 response `503` rồi assert `getRequestCount() == 12`; test như vậy cho thấy **amplification theo lớp**, không tuyên bố Apache mặc định sẽ retry 503.

### 15.1. Khi một tầng không kích hoạt thì phép nhân thay đổi

Nếu transport không retry HTTP 503 và resilience cho ba attempts, application cho hai, số physical HTTP requests tối đa là **6** chứ không phải 12. Nếu lần thứ hai nhận 200, workflow thường dừng sớm. Nếu connect fail trước khi gửi headers, server count có thể thấp hơn số attempts nội bộ. Chỉ số cần đo bao gồm **attempts theo từng tầng và actual exchanges**.

## 16. Kiểm thử bằng MockWebServer: số HTTP request mới là dữ liệu quan trọng

Dưới đây dùng Java 17+, JUnit 5 và `com.squareup.okhttp3:mockwebserver:4.12.0`. Test server hoạt động qua **loopback socket thật**, ghi nhận requests, không chỉ mock một method Java. Đối với OkHttp 5.x, package/artifact MockWebServer có thể khác; hãy dùng đúng version và imports của build.

### 16.1. Test BoundedGetRetrier: 503 rồi 200 tạo đúng hai requests

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class LayeredRetryTest {

    @Test
    void explicitGetRetryUsesTwoRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("busy"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\"}"));

            HttpClient raw = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            BoundedGetRetrier retrier = new BoundedGetRetrier(
                    raw, 3, Duration.ofSeconds(5),
                    Duration.ofSeconds(2));

            URI url = URI.create(
                    server.url("/v1/orders/A-42").toString());

            var response = retrier.get(url);
            assertEquals(200, response.statusCode());
            assertEquals("{\"id\":\"A-42\"}", response.body());
            assertEquals(2, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                    1, TimeUnit.SECONDS);
            RecordedRequest second = server.takeRequest(
                    1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
            assertEquals("/v1/orders/A-42", first.getPath());
            assertEquals("/v1/orders/A-42", second.getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Đây là test status-based retry với **một tầng retry ứng dụng tường minh**. Nó xác minh response cuối `200` **và** server đã nhận hai GETs. Chỉ kiểm tra status cuối sẽ không phát hiện 503 trước đó.

### 16.2. Test không retry response 400

~~~java
// Trong một @Test với MockWebServer server riêng:
server.enqueue(new MockResponse()
        .setResponseCode(400)
        .setBody("bad input"));

var response = retrier.get(
        URI.create(server.url("/bad").toString()));

assertEquals(400, response.statusCode());
assertEquals(1, server.getRequestCount());
~~~

Đoạn này là **fragment** sử dụng biến `server` và `retrier` đã khởi tạo, phù hợp một test riêng. Bởi `BoundedGetRetrier` chỉ retry 429/503, 400 được trả ngay để caller xử lý; **không** sửa lỗi 400 bằng cách tăng số lần gửi cùng request.

### 16.3. Test công thức 3 × 2 = 6 requests

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class RetryAmplificationTest {

    @Test
    void nestedLoopsProduceSixHttpRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            for (int i = 0; i < 6; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(503)
                        .setBody("unavailable"));
            }

            HttpClient raw = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(server.url("/orders").toString()))
                    .GET()
                    .build();

            // Mô phỏng resilience tối đa 3 invocations,
            // và một policy bên trong tối đa 2 attempts.
            for (int resilience = 0; resilience < 3; resilience++) {
                for (int inner = 0; inner < 2; inner++) {
                    var response = raw.send(
                            request,
                            HttpResponse.BodyHandlers.discarding());
                    assertEquals(503, response.statusCode());
                }
            }

            assertEquals(6, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Đây là **negative demonstration**, không phải cách implement retry tốt: các loops cố ý gửi đủ sáu lần, không có deadline/backoff, để minh họa **hậu quả của nhiều ngân sách attempt độc lập**. Khi vận hành thật, cần dừng sớm khi success và có policy thống nhất, không giữ hai vòng retry không giới hạn.

### 16.4. Test lỗi sớm không đồng nghĩa server đã nhận

Nếu request gặp connect refused hoặc DNS fail trước khi tới HTTP server, `getRequestCount()` có thể bằng 0 dù client đã thực hiện một nỗ lực kết nối. Vì vậy hãy bổ sung telemetry ở transport như DNS/connect/timing và phân biệt **network attempt** với **server-received HTTP request**.

## 17. Kiểm thử POST đã ghi side effect nhưng response thất lạc

Một case không thể thiếu là **POST tạo thanh toán**, nơi server nhận request và ghi trạng thái trước khi response đến client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Mock payment server
    participant L as Ledger/idempotency store
    C->>S: POST /payments, key=K
    S->>L: Ghi giao dịch T cho K
    L-->>S: Commit OK
    S--xC: Delay/drop response, client timeout
    Note over C: Outcome UNKNOWN
    C->>S: GET /payments/by-key/K
    S-->>C: SUCCEEDED, transaction=T
    Note over L: Chỉ có một side effect
~~~

Bài test nên ghi riêng:

- `HTTP attempt count` (server đã nhận bao nhiêu POST).
- `sideEffectCount` (đã tạo bao nhiêu giao dịch).
- `Idempotency-Key` và hash payload theo từng request.
- Trạng thái server sau khi client timeout.
- Kết quả tra cứu trạng thái/đối soát.
- Phản ứng của client khi retry key khác hoặc cùng key.

### 17.1. Dispatcher giả lập idempotency và response trễ

Ví dụ dưới đây dùng MockWebServer 4.12.x và JDK HttpClient. **Đây là demo test state trong bộ nhớ**, không phải implementation idempotency bền vững cho production.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;

class PaymentIdempotencyTest {

    @Test
    void lostResponseDoesNotUndoServerSideEffect() throws Exception {
        MockWebServer server = new MockWebServer();
        AtomicInteger effects = new AtomicInteger();
        AtomicInteger requests = new AtomicInteger();
        var ledger = new ConcurrentHashMap<String, String>();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                String key = request.getHeader("Idempotency-Key");
                if (key == null || key.isBlank()) {
                    return new MockResponse().setResponseCode(400);
                }

                String transactionId = ledger.computeIfAbsent(
                        key, ignored -> "TX-" + effects.incrementAndGet());

                MockResponse response = new MockResponse()
                        .setResponseCode(201)
                        .setBody(transactionId);
                if (requests.incrementAndGet() == 1) {
                    // Server đã ghi ledger nhưng giữ response lần đầu.
                    response.setHeadersDelay(800, TimeUnit.MILLISECONDS);
                }
                return response;
            }
        });

        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            URI endpoint = URI.create(
                    server.url("/payments").toString());

            HttpRequest first = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofMillis(150))
                    .header("Idempotency-Key", "OP-A42")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> client.send(
                            first, HttpResponse.BodyHandlers.ofString()));

            // Server đã nhận và ghi dù client không có response.
            assertEquals(1, effects.get());

            HttpRequest second = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(2))
                    .header("Idempotency-Key", "OP-A42")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            var result = client.send(
                    second, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, result.statusCode());
            assertEquals("TX-1", result.body());
            assertEquals(2, requests.get());
            assertEquals(1, effects.get());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Giả định để test diễn ra ổn định:** server dispatch lần đầu và cập nhật ledger trước khi client hết `150ms`, còn response headers được giữ `800ms`. Trong CI rất chậm, timing có thể flaky; bản kiểm thử nghiêm ngặt nên dùng **CountDownLatch** báo server đã commit và giữ response đến khi test cho phép, hoặc tăng biên thời gian hợp lý.

**Điểm được chứng minh:** có thể có **hai HTTP POST attempts** nhưng **chỉ một side effect** khi server dùng idempotency key đúng. Không có dedup store hoặc nếu client tạo **key mới**, có thể có hai side effects. Một `ConcurrentHashMap.computeIfAbsent` trong test không thay thế transaction log, durability, payload hash và crash recovery của production.

## 18. Bài toán timeout/cancellation: không được lấy “call failed” làm “business failed”

Giả sử client gặp `HttpTimeoutException`/`SocketTimeoutException`/`WebClientRequestException` sau khi gửi POST. Client biết **chưa nhận xác nhận đúng hạn**, nhưng không biết server đã commit chưa. Vì thế:

~~~text
CALL_STATUS = TIMED_OUT
BUSINESS_STATUS = OUTCOME_UNKNOWN
next_step = query_by_operation_id / reconciliation / safe retry by contract
~~~

Không nên:

~~~java
try {
    paymentGateway.pay(order);
    markPaid(order);
} catch (Exception e) {
    markPaymentFailed(order); // Có thể sai khi response thất lạc!
    paymentGateway.pay(order); // Retry mù còn nguy hiểm hơn.
}
~~~

Nên mô hình hóa ranh giới nghiệp vụ (pseudocode):

~~~java
try {
    PaymentReceipt receipt = paymentGateway.payOnce(command, stableKey);
    recordSuccess(command.operationId(), receipt);
} catch (UncertainTransportFailure uncertain) {
    recordPendingVerification(command.operationId(), stableKey);
    // Tra cứu trạng thái qua workflow có chủ sở hữu rõ ràng.
}
~~~

Đây là mã **minh họa domain**, các class/hàm không phải API có sẵn của Spring. Quyết định retry sau mất response **phải dùng kết quả trạng thái từ server hoặc idempotency contract**, không dựa vào tên exception riêng lẻ.

### 18.1. Cancel cũng không phải rollback

- `OkHttp Call.cancel()`: hủy client call/transport theo implementation, **không xóa transaction server**.
- `CompletableFuture.cancel(...)` của JDK `sendAsync`: có thể cố hủy HTTP exchange, nhưng server có thể đã xử lý.
- `Mono.timeout`/Reactor cancellation: subscriber ngừng chờ hoặc nguồn bị cancel, không tự hoàn tác DB.
- HTTP/2 `RST_STREAM`: hủy một stream, không phải business cancellation.
- Gateway `504` hoặc Nginx `499`: tín hiệu ở một hop, không xác nhận backend chưa commit.

Muốn hủy nghiệp vụ thật, cần API hoặc trạng thái nghiệp vụ `CANCEL_REQUESTED/CANCELLED` và cơ chế server kiểm tra cancellation trước điểm commit; sau commit có thể cần compensation.

## 19. Bảo vệ retry bằng pool, concurrency và rate limits

Retry an toàn về nghiệp vụ vẫn có thể **không an toàn về vận hành** nếu nhân tải lúc upstream quá tải. Cần phối hợp:

| Cơ chế | Vai trò | Hạn chế |
| --- | --- | --- |
| Connection pool cap | Giới hạn connections/sockets tương ứng | HTTP/2 cho nhiều streams trên một connection |
| Per-upstream bulkhead | Giới hạn logical calls/in-flight operations | Nếu retry trong bulkhead cần xét thứ tự permit |
| Bounded pending queue | Không giữ quá nhiều yêu cầu chờ | Pending lớn vẫn tăng latency |
| Pool acquire timeout | Từ chối sớm khi thiếu connection | Không tự biết nghiệp vụ retryable |
| Rate limiter | Giới hạn QPS/attempts tới upstream | Đặt ngoài retry có thể tính thiếu physical attempts |
| Circuit breaker | Từ chối nhanh khi downstream không khỏe | Không chữa request đã gửi, không rollback side effect |
| Retry budget | Giới hạn số attempts và elapsed time | Không thay thế idempotency |
| Adaptive concurrency/load shedding | Giảm áp lực khi upstream chậm | Cần metric và policy nhất quán |

Nếu có ba systems Orders, Payments, Documents, nên tách connection/concurrency budgets theo **logical dependency** để Payments 503/retry storm không chiếm hết pool của Orders. Một per-route cap trong cùng pool **không luôn là reservation** cho các hệ thống khác.

### 19.1. Không retry ngay khi pool đã bão hòa

Khi `pendingAcquire` tăng và `pool leased` chạm max, các retry tức thời thường làm quá tải thêm. Hãy:

1. Fail fast hoặc chờ trong một bounded queue rất ngắn.
2. Hạn chế concurrent attempts/requests per dependency.
3. Bật backoff/jitter và respect `Retry-After`.
4. Không giữ connection/body/permit vô hạn trong backoff.
5. Dừng khi hết business deadline.
6. Tách pools khi upstream quan trọng có risk profiles khác nhau.

**Tăng maxConnections không phải giải pháp đầu tiên** nếu upstream đã chậm hoặc client quên đóng response body.

## 20. Observability: phải đếm theo từng tầng

Một dashboard có `http_client_requests_total=1` nhưng server ghi 6 attempts thường phản ánh **đếm logical invocation**, không phải số HTTP requests. Hãy chuẩn hóa tên:

| Metric/trường | Ý nghĩa | Nên ghi ở đâu |
| --- | --- | --- |
| `logical_operations_total` | Số nghiệp vụ người dùng/job phát sinh | Application |
| `application_attempts_total` | Số invocations của orchestration | Service |
| `resilience_retry_attempts_total` | Resilience4j/Spring Retry attempts | Resilience metrics/events |
| `framework_attempts_total` | Số retry trong framework/client proxy | Feign/Retry operators instrumentation |
| `transport_exchanges_total` | Số HTTP exchanges do transport gửi | HTTP engine events/tracing |
| `server_received_requests_total` | Số HTTP requests tới upstream | Gateway/server access logs |
| `business_side_effects_total` | Số commits/transitions đã xảy ra | Business service/transaction store |
| `retry_delay_seconds` | Backoff và Retry-After thực | Retry owner |
| `pool_pending`/`acquire_duration` | Nghẽn connection pool | Transport metrics |
| `outcome_unknown_total` | Nghiệp vụ chưa xác định sau lost response | Application/reconciliation |
| `retry_budget_exhausted_total` | Deadline hoặc attempt cap chặn retry | Retry owner |

Định danh nên dùng:

- **Operation ID** ổn định cho cả nghiệp vụ.
- **Attempt number** và **layer name** (application/resilience/framework/transport) cho từng attempt.
- **Trace/span IDs** liên kết client, gateway và server.
- **URI template** (`/v1/orders/{id}`), method, downstream name và status class.
- **Không** dùng raw order ID, email, token, idempotency key hoặc full URI có query secret làm metric label.

### 20.1. Mỗi layer thấy một góc sự thật

- Resilience4j biết số lần gọi supplier, nhưng không biết transport gửi bao nhiêu HTTP follow-ups bên trong.
- OkHttp `EventListener` biết DNS/connect/request/response phases, nhưng không tự biết số payment transactions đã commit.
- Feign `Retryer` biết `RetryableException` ở Feign, không chắc thấy retry ở proxy/gateway.
- Gateway có thể thấy số requests nhưng không biết application logical operation identity nếu thiếu correlation headers.
- Server database/outbox mới biết **side effect thật**.

Một thiết kế tracing tốt kết hợp các nguồn, thay vì chỉ dựa vào một bộ đếm.

### 20.2. Giữ logs an toàn

Đừng bật HTTP full-body logging trên traffic chứa `Authorization`, cookie, payment data, access token hoặc PII. Retry có thể ghi lặp payload nhiều lần, tăng rủi ro lộ dữ liệu. Khi cần phân tích retry, log **method, URI template, status, exception class, elapsed, attempt, layer, correlation ID**; che body và thông tin nhạy cảm theo policy.

## 21. Những lỗi thiết kế dễ gặp

**“Retry là chức năng của HTTP client nên chỉ cần bật mặc định.”** Không. Transport thiếu thông tin side effect và deadline nghiệp vụ.

**“Framework ném HttpServerErrorException nghĩa đã tự retry.”** Không. Mapping status sang exception khác với gửi lại request.

**“Feign core và Spring Cloud OpenFeign cùng retry mặc định.”** Không. Spring Cloud OpenFeign thường tạo `NEVER_RETRY` tại tầng Feign.

**“Bật Apache retry, Resilience4j Retry và @Retryable để chắc hơn.”** Có thể nhân số requests, tạo retry storm hoặc trùng giao dịch.

**“maxAttempts=3 luôn có nghĩa ba lần retry thêm.”** Sai. Reactor `Retry.backoff(2, ...)` là hai retries bổ sung; Resilience4j `maxAttempts(3)` tính tổng attempts; đọc semantics của từng API.

**“HTTP 503 luôn bị transport retry.”** Không. Cần xem retry strategy, status, method, exception/Retry-After và body.

**“IOException chứng minh server chưa nhận request.”** Không. Lỗi đọc response có thể đến sau khi server commit.

**“Có thể retry POST vì JSON body phát lại được.”** Repeatable không đồng nghĩa idempotent.

**“Idempotency-Key ở header tự giải quyết duplicate.”** Server phải thực thi contract chống trùng bền vững; cùng key khác payload cần xử lý rõ.

**“JDK HttpRequest.timeout là deadline cả workflow.”** Nó giới hạn một request, không tự áp dụng cho nhiều requests do service retry.

**“Mono.timeout chỉ đổi giá trị trả về, không liên quan cancellation.”** Timeout reactive có thể cancel upstream, nhưng không làm server rollback.

**“Retry-After=10s nhưng deadline=2s thì cứ ngủ 2s rồi retry.”** Sai nếu server yêu cầu tối thiểu 10s: phải dừng/defer, không cố gửi sớm.

**“Circuit breaker nên bọc ở đâu cũng như nhau.”** Không. Đảo vị trí Retry/CB thay đổi metrics và số calls breaker thấy.

**“Rate limiter ngoài Retry luôn kiểm soát QPS HTTP thật.”** Không nhất thiết: một permit có thể chứa nhiều attempts.

**“Một kết quả 200 cuối đủ chứng minh client ổn.”** Không. Nó có thể được đổi bằng nhiều 503/timeout attempts trước đó.

**“Mock một exception là đủ để kiểm thử retry.”** Không. Cần HTTP server thật và request count/body/state để xác minh behavior.

**“Không đóng response body không liên quan retry.”** Sai. Leak/đọc body kéo dài có thể cạn pool, khiến retries tiếp theo bị nghẽn.

## 22. Checklist kiểm tra policy trước production

- [ ] Xác định đúng HTTP **logical operation** và side effects.
- [ ] Phân loại policy theo GET/PUT/DELETE/POST/PATCH và contract thực.
- [ ] Có **một tầng chịu trách nhiệm tổng** attempts và elapsed deadline.
- [ ] Đã xem transport automatic retries, redirects và connection recovery.
- [ ] Đã xem Spring RestClient/WebClient, Feign Retryer/ErrorDecoder, Spring Retry và Resilience4j.
- [ ] Không có retry chồng tầng ngoài ngân sách dự tính.
- [ ] Biết chính xác `maxAttempts` là tổng hay retries bổ sung trong mỗi thư viện.
- [ ] Có filter cho status/exception; không retry 400/401/415/TLS trust failure.
- [ ] Retry cho 429/503/502/504 chỉ khi phù hợp contract/idempotency.
- [ ] Parse/tuân thủ `Retry-After`, có backoff/jitter và deadline.
- [ ] Body của mọi attempt thật sự **replayable** và semantics không thay đổi.
- [ ] POST có side effect được server bảo vệ bằng idempotency hoặc status query.
- [ ] Khi outcome chưa rõ, ghi `OUTCOME_UNKNOWN/PENDING_VERIFICATION` thay vì `FAILED`.
- [ ] Response body được tiêu thụ/đóng; streaming/cancellation không để pool leak.
- [ ] Bounded queue/concurrency/rate limits bảo vệ upstream khi retry storm.
- [ ] Retry không tiếp tục sau khi caller hủy hoặc business deadline hết.
- [ ] Có metrics riêng cho logical operations, retry layer attempts và server-received requests.
- [ ] Có test 503 rồi 200 với request count; 400 không retry; 429 Retry-After.
- [ ] Có test nested policy tính đúng worst-case attempts.
- [ ] Có test POST commit rồi mất response và idempotency server.
- [ ] Có test nhiều instances/concurrent retries và downstream quota.
- [ ] Logs/traces đã che credential/body/PII, sử dụng URI template.

## 23. Bài thực hành tổng hợp

Bạn đang triển khai hai clients:

- **Orders:** `GET /v1/orders/{id}`, latency-sensitive, cho phép retry lỗi tạm thời.
- **Payments:** `POST /v1/payments`, tạo giao dịch, kết quả có thể chưa xác định sau timeout.

Hãy thực hiện theo thứ tự:

1. Vẽ bốn tầng retry hiện có trong kiến trúc của bạn: transport, HTTP framework, resilience, application. Ghi class/config của từng tầng.
2. Với Apache HC5/Spring RestClient, tắt automatic transport retries rồi dùng một Resilience4j Retry cho GET 503. Đo số attempts thật.
3. Với WebClient, dùng `retrieve().bodyToMono(...)` + `retryWhen` chỉ cho 503; đặt deadline ở ngoài retries, kiểm tra khác biệt khi đổi thứ tự operators.
4. Dùng Feign core và Spring Cloud OpenFeign so sánh effective `Retryer` và response 503 có/không `Retry-After`.
5. Tạo test MockWebServer: 503 rồi 200, assert hai requests; 400 rồi 200, assert chỉ một request.
6. Tạo một negative test có hai loops 3 × 2; xác nhận 6 physical HTTP attempts ngay cả khi một logical operation chỉ được gọi một lần.
7. Thêm RateLimiter và CircuitBreaker, thử đảo thứ tự decorator với Retry; giải thích metric/permit khác nhau thế nào.
8. Thiết kế `Idempotency-Key` giữ nguyên qua nhiều attempts của một POST. Dùng server test ghi ledger, làm chậm response attempt đầu và xác minh side effects vẫn bằng 1.
9. Thử POST với key khác ở mỗi attempt, quan sát duplicate trong server không chống trùng; giải thích vì sao đây là lỗi thiết kế.
10. Bật lỗi DNS, TLS certificate invalid, connection reset, read timeout, 429/502/503/504; ghi rõ case nào retryable theo contract.
11. Đặt deadline tổng ngắn hơn tổng per-attempt timeouts; chứng minh không có retry sau deadline.
12. Ghi dashboard gồm logical operation count, per-layer retry attempts, server request count, pool pending, business committed effects và reconciliation outcomes.

### Câu hỏi tự kiểm tra

**Câu 1.** Retry ở transport và ứng dụng khác nhau chính thế nào?  
**Đáp án:** Transport tập trung vào lỗi mạng, socket và khả năng phát lại request; ứng dụng biết operation ID, idempotency, kết quả nghiệp vụ và deadline tổng.

**Câu 2.** `RestClient.retrieve()` ném exception cho 503 có nghĩa RestClient tự retry chưa?  
**Đáp án:** Chưa. Đó là status-to-exception mapping; phải có retry policy ở transport hoặc tầng ngoài mới gửi lại.

**Câu 3.** Một application retry 2 lần, resilience tối đa 3 attempts, transport tối đa 2 attempts thì worst-case có bao nhiêu HTTP attempts?  
**Đáp án:** Trong giả định các tầng đều dùng hết ngân sách, tới `2 × 3 × 2 = 12` attempts. Thực tế phụ thuộc loại lỗi và điểm thất bại.

**Câu 4.** `Retry.backoff(2, ...)` khác `Resilience4j.maxAttempts(3)` thế nào về con số?  
**Đáp án:** Reactor cấu hình hai **retries bổ sung**, còn Resilience4j cấu hình ba **attempts tổng**; trong tình huống tương ứng, cả hai đều có thể dẫn đến tối đa ba subscriptions/invocations.

**Câu 5.** Vì sao không tự retry POST khi đọc response bị timeout?  
**Đáp án:** Server có thể đã commit; cần idempotency do server hỗ trợ hoặc truy vấn/đối soát trạng thái.

**Câu 6.** Repeatable body có đảm bảo idempotent operation không?  
**Đáp án:** Không. Có thể phát lại cùng bytes nhưng tạo hai bản ghi nếu server không chống trùng.

**Câu 7.** CircuitBreaker bên trong Retry khác bên ngoài ở điểm nào?  
**Đáp án:** Bên trong có thể thấy từng retry attempt; bên ngoài thường thấy kết quả tổng của chuỗi. Metrics và ngưỡng circuit sẽ khác.

**Câu 8.** Nếu `Retry-After` yêu cầu chờ lâu hơn deadline, client nên làm gì?  
**Đáp án:** Không cố retry trước thời điểm server cho phép; dừng/defer theo contract và báo trạng thái phù hợp.

**Câu 9.** MockWebServer request count có đếm mọi connect attempt không?  
**Đáp án:** Không. Nó ghi HTTP requests đến server; TCP/DNS failures trước khi gửi HTTP có thể không xuất hiện ở server count.

**Câu 10.** Một logical operation cuối cùng trả 200 có nghĩa upstream không từng lỗi không?  
**Đáp án:** Không. Cần đo HTTP attempts và các response trung gian để phát hiện nhiều 503/timeout trước thành công.

> **Ghi nhớ:** Retry phải được phân biệt theo **tầng sở hữu**, không chỉ theo tên thư viện. **Transport** hiểu mạng, **framework** hiểu HTTP mapping, **resilience** quản lý chính sách và sức chịu lỗi, còn **ứng dụng** hiểu tác dụng phụ và trạng thái nghiệp vụ. Chỉ bật retry khi lỗi đáng thử lại, body phát lại được, operation an toàn/idempotent theo contract, và mọi attempts nằm trong **một tổng ngân sách** được đo bằng **HTTP request count thực**.
