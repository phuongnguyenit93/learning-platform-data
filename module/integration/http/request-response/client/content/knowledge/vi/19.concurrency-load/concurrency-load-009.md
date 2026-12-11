# Tránh tạo executor, scheduler hoặc client mới trong mỗi vòng lặp

Một job đồng bộ dữ liệu mỗi 200 mili giây lại gọi HTTP API đối tác. Mã nguồn nhìn có vẻ hợp lý: tạo `HttpClient`, tạo `ExecutorService`, gửi request bất đồng bộ rồi kết thúc lượt. Sau một giờ, JVM có hàng trăm thread, số connection/TLS handshake tăng, bộ nhớ và file descriptor biến động mạnh. Khi upstream chậm, job còn bắt đầu chồng nhiều lượt, khiến hệ thống phát sinh nhiều request hơn tốc độ đối tác xử lý.

Nguyên nhân thường gặp là **tạo các tài nguyên có vòng đời dài bên trong vòng lặp hoặc bên trong mỗi lời gọi**. Các đối tượng như HTTP client, connection pool, thread pool, scheduler hoặc event-loop resources thường nên được **khởi tạo một lần ở phạm vi sở hữu rõ ràng**, tái sử dụng qua nhiều request, rồi đóng theo đúng vòng đời. Ngược lại, **request, response, future và correlation ID** là dữ liệu ngắn hạn, phải tạo/giải phóng đúng từng lần gọi.

Bài thuộc chương **Đồng thời và tải** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu module là thiết kế HTTP client tin cậy từ URI, header, HTTP method và response tới xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường, gồm JDK HttpClient, Spring RestClient/WebClient và các thư viện transport. Ví dụ tập trung Java 17 và Spring Boot 3.x; các API/library được ghi rõ phạm vi khi sử dụng. **Không áp dụng quy tắc “singleton toàn hệ thống” một cách mù quáng**: quyền sở hữu, tenant isolation, credential, TLS, proxy, cấu hình timeout và khả năng shutdown vẫn quyết định phạm vi tái sử dụng phù hợp.

## 1. Chẩn đoán phản mẫu: mỗi request lại sinh một “hạ tầng” mới

Đoạn code sau cố ý minh họa **điều không nên làm**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

// PHẢN MẪU, KHÔNG ĐƯA VÀO PRODUCTION.
for (String id : orderIds) {
    ExecutorService executor = Executors.newFixedThreadPool(8);
    HttpClient http = HttpClient.newBuilder()
        .executor(executor)
        .build();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/" + id))
        .GET()
        .build();

    var response = http.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());
    response.thenAccept(r -> processResult(id, r.body()));
}
```

Đoạn này có ít nhất năm vấn đề:

1. **Mỗi phần tử tạo một executor mới**; 1.000 phần tử có thể dẫn tới 1.000 pool với cấu hình tối đa 8 worker mỗi pool, chưa tính thread transport khác.
2. **Mỗi phần tử tạo một HTTP client mới**; việc tái sử dụng connection/TLS session giữa các calls giảm hoặc biến mất, tùy transport.
3. **Không shutdown executor** theo ownership nên tài nguyên có thể sống lâu hơn tác vụ, gây rò thread và ngăn ứng dụng kết thúc sạch.
4. **Không đợi/quan sát future**: callback bị lỗi có thể không được xử lý; vòng lặp có thể kết thúc khi network còn chạy. `thenAccept` không tự báo lỗi cho thread tạo request.
5. **URI nối trực tiếp input** có thể sai encoding và gây path/query injection; ví dụ này không kiểm tra HTTP status hay response body trước khi gọi `processResult`.

Ngay cả khi thêm `executor.shutdown()` **trong mỗi vòng lặp**, thiết kế vẫn tạo hạ tầng lặp, nhiều handshake và queue ngắn hạn, đồng thời shutdown có thể xảy ra trước khi pipeline kết thúc. Vấn đề là **đặt đối tượng sai phạm vi vòng đời**, không chỉ thiếu một dòng cleanup.

### 1.1. Một phản mẫu nguy hiểm khác: scheduler lồng nhau

```java
// PHẢN MẪU: hàm có thể bị gọi định kỳ bởi một scheduler khác.
void syncOnce() {
    ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    scheduler.scheduleAtFixedRate(
        this::callPartner, 0, 1, TimeUnit.SECONDS);
}
```

Nếu `syncOnce()` được gọi 30 lần, chương trình đã tạo **30 scheduler và 30 recurring jobs**. Mỗi job tiếp tục gọi HTTP mỗi giây; scheduler bên ngoài đã tạo một **lớp lịch thứ hai** mà không ai sở hữu để dừng. Đừng sửa bằng cách “đặt period dài hơn”: phải **schedule một lần**, lưu `ScheduledFuture` nếu cần hủy và quản lý lifecycle.

## 2. Phân biệt tài nguyên dài hạn và dữ liệu ngắn hạn

| Đối tượng | Vòng đời thích hợp thường gặp | Có nên tạo ở từng lần lặp? | Ai giải phóng? |
| --- | --- | --- | --- |
| `HttpClient` của JDK | Client/service/ứng dụng hoặc một nhóm cấu hình độc lập | **Không**, trừ nhu cầu cô lập đặc biệt | Chủ sở hữu runtime; API đóng phụ thuộc JDK |
| Spring `RestClient` | Bean theo đối tác/cấu hình, dùng lại nhiều lần | **Không** | Request factory/transport/pool do cấu hình sở hữu |
| Spring `WebClient` | Bean có cấu hình connector/filters/base URL theo đối tác | **Không** | Connector/`ConnectionProvider`/resources theo owner |
| OkHttp `OkHttpClient` | Client được chia sẻ, với connection pool và dispatcher | **Không** | Chủ sở hữu client, pool và dispatcher theo lifecycle |
| Apache HC5 `CloseableHttpClient` | Bean/adapter với pool, giới hạn connection | **Không** | Bean `close()` hoặc owner của manager |
| `ExecutorService` / `ThreadPoolExecutor` | Một pool cho loại workload/nhóm downstream | **Không** | Application owner khi shutdown |
| `ScheduledExecutorService` | Một scheduler/nhóm lịch của module | **Không** | Module owner; hủy job rồi shutdown |
| Reactor Netty `ConnectionProvider` | Pool dùng chung hoặc riêng theo partner/isolation | **Không** | Owner gọi dispose ở shutdown khi không còn consumer |
| Reactor `Scheduler` tùy chỉnh | Shared scheduler theo nhóm công việc | **Không** | Owner gọi dispose khi ngừng ứng dụng |
| `HttpRequest`, URI đã encode | Mỗi call có method/path/headers/body riêng | **Có** | GC sau khi call hoàn tất, tránh giữ dữ liệu nhạy cảm |
| `Response`, body stream, `DataBuffer` | Mỗi network exchange | **Có** | Caller/codec đóng hoặc release theo API |
| `CompletableFuture`, `Mono` result, cancellation handle | Mỗi logical call hoặc stage | **Có** | Theo complete/cancel/cleanup của operation |
| Correlation ID, idempotency key | Theo request hoặc **ý định nghiệp vụ**, tùy hợp đồng | **Có**, nhưng key retry phải giữ nguyên | Application policy; không đặt làm global mutable state |

**Tư duy chính:** tách **tài nguyên sở hữu hạ tầng** (thread/socket/pool/scheduler) khỏi **trạng thái của một operation** (URI, headers, body, future, timeout). Các request có thể đồng thời đi qua cùng một client bất biến/thread-safe; không được đặt token người dùng A hoặc request body đang thay đổi vào mutable field của client dùng cho B.

### 2.1. Sơ đồ ownership đúng

```mermaid
flowchart TD
    L["Application lifecycle"] --> H["HTTP client / request factory"]
    L --> E["Bounded executor"]
    L --> S["Shared scheduler"]
    H --> P["Connection pool / event loops"]
    S --> J["Một scheduled task có handle"]
    J --> R1["Request 1: request + future"]
    J --> R2["Request 2: request + future"]
    J --> RN["Request n: request + future"]
    R1 --> H
    R2 --> H
    RN --> H
    L --> X["Shutdown theo thứ tự"]
    X --> J
    X --> E
    X --> H
    X --> P
```

Sơ đồ mô tả **quyền sở hữu logic**, không yêu cầu một ứng dụng phải tạo đồng thời cả ba client, executor và scheduler nếu thư viện đã cung cấp cơ chế quản lý tương ứng.

## 3. Tại sao tạo mới liên tục gây sự cố tải?

Một HTTP client thường sở hữu hoặc tham chiếu một số tài nguyên không rẻ: connection pool, dispatcher, transport connector, event loop/threads, cache/route database, TLS configuration và metrics. Mức độ sở hữu phụ thuộc library: **không phải mọi lần `new HttpClient` đều lập tức tạo đủ thread/socket**, nhưng tạo nhiều đối tượng độc lập khiến tái sử dụng kém và tăng rủi ro cấp phát tài nguyên lúc có request.

Xét mô hình đơn giản:

- Job xử lý `500` order IDs trong mỗi lượt.
- Mỗi ID tạo một client mới và bắt đầu một GET.
- Job chạy mỗi `30` giây.
- Mỗi client/pool có thể giữ connection idle một khoảng thời gian do transport quyết định.

Sau `10` lượt, code đã tạo **5.000 client instances**. Không đồng nghĩa có chính xác 5.000 sockets đang mở, nhưng số instances hạ tầng và lượng cơ hội mở socket/worker đã tăng theo khối lượng công việc thay vì giữ ổn định theo cấu hình.

### 3.1. Hệ quả thường quan sát được

| Triệu chứng | Cơ chế có thể xảy ra | Điều cần đo |
| --- | --- | --- |
| Số threads tăng sau mỗi lượt job | Executors/schedulers không được shutdown | Thread count và thread names qua thời gian |
| TCP/TLS handshake tăng mạnh | Client/pool mới không tái sử dụng connection | New connections, handshakes/s và p95 connect time |
| File descriptors/sockets tăng | Connection giữ idle, response chưa đóng hoặc pool rò | Open FD, established/TIME_WAIT, connection pool stats |
| Heap/GC tăng khi backlog | Mỗi executor có queue, future giữ callback/payload | Heap, allocation, pending queue depth |
| p99 tăng khi downstream chậm | Fan-out không giới hạn, pool acquisition hoặc queue wait | Queue wait, leased/pending connections, latency |
| App shutdown chậm/hang | Worker hoặc scheduled tasks còn sống | Thread dumps và trạng thái executor |
| API đối tác thấy RPS tăng bất thường | Recurring jobs bị schedule nhiều lần hoặc nested retry | Request attempts per logical operation |
| Đã có timeout nhưng worker vẫn chạy | Chỉ timeout future, không cancel transport | In-flight calls sau timeout, cleanup metrics |

**Đừng kết luận lỗi chỉ từ tổng số TCP connections.** HTTP/2 dùng multiplexing; `TIME_WAIT` có thể tăng do nhiều TCP connections ngắn hạn hợp lệ; các HTTP clients khác nhau có cách pool/keep-alive khác nhau. Kết hợp metrics, thread dump, code ownership và kiểm thử để tìm nguyên nhân.

### 3.2. Lãng phí không chỉ là hiệu năng

Client được tạo trong mỗi lần gọi có thể vô tình bỏ qua:

- TLS trust/hostname verification/mTLS đã cấu hình cho partner.
- Default headers, token refresh filter và credential scope.
- Connection pool/per-route limits và proxy cấu hình chung.
- Connect/read timeout, overall deadline hoặc circuit breaker.
- Micrometer/Observation/trace interceptors.
- Chính sách retry/idempotency được định nghĩa ở một adapter duy nhất.

Tức là **vấn đề độ tin cậy và bảo mật**, không chỉ là CPU/memory. Một lời gọi “tự tạo client” có thể dùng transport mặc định không giống client đã được kiểm định.

## 4. JDK HttpClient: tạo một lần, tạo request mỗi lần

Với Java 17, `java.net.http.HttpClient` được thiết kế để có thể **chia sẻ và tái sử dụng cho nhiều request đồng thời**. Cấu hình builder (version, proxy, TLS, redirects, timeout thiết lập kết nối, executor nếu cần) được xác lập lúc xây client; từng `HttpRequest` mới mang URI, method và headers riêng.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class PartnerOrderGateway {
    private final HttpClient http;
    private final URI baseUri;

    public PartnerOrderGateway(HttpClient http, URI baseUri) {
        this.http = java.util.Objects.requireNonNull(http);
        this.baseUri = java.util.Objects.requireNonNull(baseUri);
    }

    public CompletableFuture<String> getOrder(String orderId) {
        // Production: validate orderId theo grammar của partner,
        // dùng URI builder/encoding đúng contract (không nối raw input).
        if (!orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            return CompletableFuture.failedFuture(
                new IllegalArgumentException("Invalid order ID"));
        }

        URI uri = baseUri.resolve("/v1/orders/" + orderId);
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    throw new PartnerHttpStatusException(
                        response.statusCode());
                }
                String body = response.body();
                if (body == null || body.isBlank()) {
                    throw new InvalidPartnerResponseException();
                }
                return body;
            });
    }

    public static final class PartnerHttpStatusException
            extends RuntimeException {
        private final int status;
        public PartnerHttpStatusException(int status) {
            super("Partner HTTP " + status);
            this.status = status;
        }
        public int status() { return status; }
    }

    public static final class InvalidPartnerResponseException
            extends RuntimeException {
        public InvalidPartnerResponseException() {
            super("Partner HTTP 200 missing required JSON body");
        }
    }
}
```

Client được xây **ngoài vòng lặp**:

```java
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .version(HttpClient.Version.HTTP_2)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

PartnerOrderGateway gateway = new PartnerOrderGateway(
    http, URI.create("https://api.partner.example"));

for (String orderId : orderIds) {
    CompletableFuture<String> result = gateway.getOrder(orderId);
    // Đưa vào một coordinator có giới hạn in-flight
    // thay vì tạo vô hạn futures không được theo dõi.
}
```

**Quan trọng:** ví dụ trên chỉ sửa **vòng đời client**, chưa giới hạn số requests đồng thời. Nếu `orderIds` có 100.000 phần tử, việc gọi `sendAsync` cho tất cả ngay lập tức vẫn có thể gây quá tải. Cần admission control/concurrency limit và quan sát futures, trình bày ở các phần sau.

### 4.1. Không truyền executor mới vào builder mỗi request

```java
// PHẢN MẪU:
HttpClient http = HttpClient.newBuilder()
    .executor(Executors.newCachedThreadPool())
    .build();
```

Nếu dòng này chạy trong method gọi theo từng request, mỗi client có một executor riêng không được shutdown. Nếu cần cấu hình executor, hãy tạo/shared executor theo lifetime và biết ai sở hữu việc đóng. **Không phải mọi JDK HttpClient đều bắt buộc phải truyền executor**: để JDK sử dụng executor mặc định thường tốt hơn việc tạo một pool mới không kiểm soát. Việc lựa chọn executor phải dựa trên profile ứng dụng, khả năng blocking callback, JDK version và test.

### 4.2. Khác biệt vòng đời theo JDK version

Ở Java 17, các convenience lifecycle methods như `HttpClient.close()`/`shutdown()` không có cùng hợp đồng API như các JDK mới hơn. Không viết `try (HttpClient c = ...)` rồi cho rằng source Java 17 sẽ biên dịch. Khi dùng JDK mới hơn, xem tài liệu version để hiểu shutdown/close và tương tác với các requests còn in-flight.

Với Java 17, nên **tái sử dụng client xuyên suốt lifetime ứng dụng**, giới hạn request/response, và shutdown **executor do chính ứng dụng tạo** khi ứng dụng dừng. Không dùng reflection để “đóng” internals của JDK client.

## 5. OkHttp: client và pool dùng chung, Call tạo mỗi request

OkHttp `OkHttpClient` được thiết kế để chia sẻ: các calls có thể dùng chung connection pool, thread dispatcher và route configuration. Một `Call` mới được tạo cho mỗi HTTP request; `Response` phải được đóng.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

ConnectionPool connectionPool =
    new ConnectionPool(10, 45, TimeUnit.SECONDS);
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(64);
dispatcher.setMaxRequestsPerHost(16);

OkHttpClient shared = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .dispatcher(dispatcher)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

for (String path : approvedPaths) {
    Request request = new Request.Builder()
        .url("https://api.partner.example" + path)
        .get()
        .build();
    try (Response response = shared.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException("Partner HTTP " + response.code());
        }
        // Body nhỏ: đọc hết trong scope response.
        String body = response.body() == null
            ? "" : response.body().string();
        process(body);
    }
}
```

Đây là code minh họa đặt trong một method có `throws IOException`, `approvedPaths` đã được allowlist và `process` là logic của ứng dụng. **Không lấy path từ user rồi nối raw** như một cơ chế URI builder production. Vòng lặp ở đây **tuần tự**; nếu cần song song, dùng `enqueue(...)` hoặc điều phối calls qua bounded concurrency phù hợp.

### 5.1. Ba bộ giới hạn khác nhau

| Cơ chế OkHttp | Tác dụng | Không có nghĩa |
| --- | --- | --- |
| `ConnectionPool(10,45s)` | Giữ tối đa 10 **idle** connections theo ví dụ | Không giới hạn tất cả active connections bằng 10 |
| `Dispatcher.setMaxRequests(64)` | Giới hạn requests async đang được dispatcher thực thi | Không tự chặn số thread blocking `execute()` của caller |
| `Dispatcher.setMaxRequestsPerHost(16)` | Giới hạn async requests theo host | Không tự thay rate limit toàn cluster/tenant |

Trong OkHttp, các giới hạn dispatcher trên chủ yếu điều phối **asynchronous calls**; không nên hiểu `maxRequests` là bộ chặn đáng tin cậy cho bất kỳ số lượng callers đồng bộ dùng `execute()`. Với synchronous calls, chính ứng dụng cần quản lý concurrency/thread pool.

### 5.2. Đóng đúng thứ cần đóng

```java
try (Response response = shared.newCall(request).execute()) {
    // Đọc/stream và đóng response tại đây.
}
```

Không gọi `shared.connectionPool().evictAll()` hay `shared.dispatcher().executorService().shutdown()` **sau mỗi call**, bởi đó là tài nguyên chung có thể còn phục vụ calls khác. `evictAll()` chỉ loại idle connections; shutdown dispatcher có thể ngăn những asynchronous calls tiếp theo.

Khi ứng dụng dừng và **sở hữu độc quyền** OkHttp client/pool/dispatcher, có thể thực hiện cleanup theo hướng dẫn của version: ngừng nhận calls mới, chờ/hủy active calls theo policy, dọn idle connections và shutdown dispatcher/executor do ứng dụng sở hữu nếu phù hợp. Nếu nhiều clients `newBuilder()` cùng chia sẻ pool, **không để một client bất kỳ đóng pool khi các client khác còn dùng**.

### 5.3. Khi cần nhiều cấu hình client

```java
OkHttpClient withShorterTimeout = shared.newBuilder()
    .callTimeout(2, TimeUnit.SECONDS)
    .build();
```

`newBuilder()` có thể chia sẻ connection pool/dispatcher của client gốc tùy thiết kế OkHttp, phù hợp cho một số biến thể cấu hình. Nhưng **không tạo một biến thể mới trên mỗi vòng lặp** chỉ để đổi header/token. Đặt header ở `Request.Builder` cho từng call. Với những đối tác có TLS, proxy hoặc credential isolation khác, cân nhắc pool/client riêng có ownership rõ thay vì chia sẻ mọi thứ.

## 6. Spring RestClient: cấu hình bean, không `RestClient.create()` trong loop

`RestClient` là API HTTP **blocking** từ Spring Framework 6.1. Trong Spring Boot 3.2+, có thể inject `RestClient.Builder` do Boot quản lý để thừa hưởng những customizations được cấu hình (khi có) và xây một client theo đối tác. `RestClient` sau `build()` phù hợp chia sẻ cho nhiều calls; **builder** là đối tượng cấu hình mutable, không phải nơi chứa state request đồng thời.

```java
import java.net.URI;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestConfiguration {
    @Bean("partnerRestClient")
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
            .baseUrl("https://api.partner.example")
            .build();
    }
}

public final class SpringOrderGateway {
    private final RestClient rest;

    public SpringOrderGateway(RestClient rest) {
        this.rest = rest;
    }

    public ResponseEntity<String> find(String orderId) {
        if (!orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }
        return rest.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .toEntity(String.class);
    }
}
```

Ví dụ có thể đăng ký `SpringOrderGateway` làm bean với constructor injection bằng `@Qualifier("partnerRestClient")` (hoặc tên bean/typed config phù hợp). `@ConfigurationProperties` nên cung cấp base URL/timeout theo environment; literal trong ví dụ chỉ để dễ đọc. **Dùng `RestClient.Builder` từ Boot không tự bảo đảm HTTP pooling**; mức tái sử dụng sockets phụ thuộc `ClientHttpRequestFactory` thực tế.

### 6.1. Gắn Apache HttpClient 5 có pool vào RestClient

Khi cần giới hạn total/per-route, TTL và quản lý stale connections, có thể dùng Apache HC5:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerApacheConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(45))
            .build();
    }

    @Bean("partnerApacheRestClient")
    RestClient partnerApacheRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheHttpClient) {
        return builder
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    partnerApacheHttpClient))
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

Bean `CloseableHttpClient` được đóng **khi ứng dụng dừng**, không phải cuối mỗi vòng lặp; manager/pool được tạo một lần khi bean hình thành. Đây là ví dụ cấu hình pool, **chưa** đủ connect/read/acquisition timeout, TLS/mTLS, proxy, circuit breaker và overall deadline. Những thông số đó phải được cấu hình/kiểm thử theo phiên bản Apache HC5/Spring Boot đang dùng.

**Đừng đăng ký hai bean cùng tên** `partnerRestClient` và `partnerApacheRestClient` từ hai ví dụ khác nhau nếu chúng cùng chỉ đến một đối tác mà không rõ nơi sử dụng. Trong production, chọn một cách wire duy nhất và xác minh transport thật ở integration test.

### 6.2. RestTemplate và các client cũ

`RestTemplate` cũng có thể được chia sẻ trong phạm vi cấu hình đã hoàn thiện và request factory thread-safe, nhưng đừng sửa các cấu hình mutable như interceptors/message converters trong khi nhiều threads đang dùng. Tránh `new RestTemplate()` hoặc `new HttpComponentsClientHttpRequestFactory(...)` trong mỗi iteration, nhất là khi mỗi instance lại tạo manager riêng.

Một pool dùng chung có thể cung cấp hiệu năng tốt; nhưng khi các đối tác dùng proxy/TLS policies khác nhau, cần client/factory tương ứng và ownership rõ để tránh rò thông tin xác thực hoặc trộn trust configuration.

## 7. Spring WebClient: không tạo event loop và ConnectionProvider trong mỗi lượt

`WebClient` là HTTP client reactive. Bản thân việc gọi `WebClient.builder().build()` trong mỗi lần lặp có thể tạo nhiều đối tượng cấu hình thừa; **nguy hiểm nhất** là mỗi lần lại tạo một `ConnectionProvider`/`LoopResources`/`Reactor Netty HttpClient` và không dispose. Reactor Netty thường có tài nguyên chia sẻ mặc định; không suy ra mỗi `WebClient.create()` tự tạo một thread pool mới, nhưng không được dùng điều đó để bỏ qua quản lý pool.

### 7.1. Một WebClient với provider riêng theo đối tác

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-api")
            .maxConnections(80)
            .pendingAcquireMaxCount(160)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .maxIdleTime(Duration.ofSeconds(45))
            .maxLifeTime(Duration.ofMinutes(5))
            .evictInBackground(Duration.ofSeconds(15))
            .build();
    }

    @Bean("partnerWebClient")
    WebClient partnerWebClient(
            WebClient.Builder builder,
            ConnectionProvider partnerConnectionProvider) {
        HttpClient transport =
            HttpClient.create(partnerConnectionProvider)
                .responseTimeout(Duration.ofSeconds(4));

        return builder
            .clientConnector(new ReactorClientHttpConnector(transport))
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

`ConnectionProvider` được tạo **một lần** cho partner rồi dispose khi Spring context shutdown. Code chỉ minh họa cấu hình cơ bản; cần validate API của Reactor Netty version và quản lý shutdown không làm ngắt các operations đang cần drain. Nếu ứng dụng dùng global Reactor Netty resources, **không dispose global event loops** từ một adapter riêng khi các WebClients khác vẫn đang hoạt động.

### 7.2. Reactive composition tạo pipeline mỗi call, không tạo client mới

```java
import reactor.core.publisher.Mono;

public final class ReactiveOrderGateway {
    private final WebClient webClient;

    public ReactiveOrderGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> load(String orderId) {
        return webClient.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

Việc tạo **một `Mono` mới cho mỗi logical call** là bình thường; đó là mô tả asynchronous work. `WebClient`/connector/pool phải tái sử dụng. Không dùng `block()` trên Reactor Netty event-loop, cũng không viết một vòng `subscribe()` vô hạn không giữ handle/cancellation hoặc không giới hạn in-flight.

### 7.3. `retryWhen` không đòi một Scheduler mới mỗi lần

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(String.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(150))
            .maxBackoff(Duration.ofMillis(600))
            .jitter(0.5))
    .timeout(Duration.ofSeconds(2));
```

`Retry.backoff` dùng cơ chế scheduling của Reactor theo version/config; không cần tạo `Schedulers.newParallel("retry-...")` cho từng request chỉ để chờ delay. Nếu phải dùng một scheduler tùy chỉnh, tạo nó **một lần ở vòng đời ứng dụng**, và dispose khi không còn work. Lưu ý `retryWhen` không nên retry mọi lỗi theo mặc định trong production: cần filter status/exception, budget, idempotency và deadline.

## 8. ExecutorService: dùng chung nhưng phải hữu hạn

Việc sửa “tạo `newFixedThreadPool` mỗi request” thành “một `newFixedThreadPool` duy nhất” là bước đầu; **chưa bảo đảm chịu tải**. `Executors.newFixedThreadPool(16)` sử dụng work queue không giới hạn theo thiết kế, có thể tích tụ rất nhiều tasks nếu downstream chậm. Một pool dùng chung nhưng queue vô hạn vẫn có thể gây OOM hoặc tăng latency nhiều phút.

### 8.1. Khởi tạo bounded executor một lần

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor partnerBlockingExecutor =
    new ThreadPoolExecutor(
        16, 16,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

Ý nghĩa:

- **16** workers tối đa đồng thời, dành cho blocking workload của nhóm đối tác.
- **64** tác vụ có thể chờ; khi đầy, `AbortPolicy` từ chối bằng `RejectedExecutionException`.
- Queue có giới hạn để tránh tích tụ không thể kiểm soát.
- Đây **không phải** HTTP connection pool; transport có thể còn giới hạn `max connections`/`pending acquire` riêng.
- Tỷ lệ RPS và concurrency phải được tính theo downstream latency/quota, không mặc định 16/64 là an toàn với mọi hệ thống.

### 8.2. Sử dụng từ CompletableFuture

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;

CompletableFuture<String> result;
try {
    result = CompletableFuture.supplyAsync(
        () -> partnerRestClient.get()
            .uri("/v1/orders/{id}", "order-42")
            .retrieve()
            .body(String.class),
        partnerBlockingExecutor);
} catch (RejectedExecutionException ex) {
    result = CompletableFuture.failedFuture(ex);
}

result.whenComplete((value, error) -> {
    if (error != null) {
        recordFailure(error);
    } else {
        process(value);
    }
});
```

`partnerRestClient`, `recordFailure` và `process` là thành phần ứng dụng. Không để callback xử lý chậm/blocking trên thread completion ngoài kiểm soát; nếu hậu xử lý tốn CPU, dùng executor phù hợp và bảo đảm shutdown.

`CompletableFuture.supplyAsync` chỉ chuyển **blocking** operation sang worker, **không biến RestClient thành non-blocking transport**. Khi phải hỗ trợ rất nhiều concurrent requests, cân nhắc `HttpClient.sendAsync` hoặc `WebClient` có giới hạn in-flight và backpressure.

### 8.3. Không dùng ThreadPoolExecutor như một “chỗ chứa vô hạn”

```java
// PHẢN MẪU nếu đặt trong một endpoint với tải lớn:
ExecutorService executor = Executors.newCachedThreadPool();
for (Request r : requests) {
    executor.submit(() -> blockingCall(r));
}
```

`newCachedThreadPool` có khả năng mở rộng số worker rất lớn khi tasks bị block. Dù nó có thể tái sử dụng threads khi workload giảm, **không có trần concurrency nhỏ cố định** như một bulkhead. Dùng đúng khi thiết kế và đo được tải, không mặc định cho tích hợp HTTP chậm.

### 8.4. `CallerRunsPolicy` có thể phá SLA

Khi queue đầy, `CallerRunsPolicy` khiến **thread submit** chạy task. Nếu caller là HTTP server event-loop hoặc servlet thread đang phải trả response nhanh, một blocking downstream call bị đẩy về caller có thể làm cả server mất khả năng phục vụ. Không dùng policy này chỉ để tránh exception; chọn phương thức load shedding phù hợp.

## 9. ScheduledExecutorService: schedule một lần, không nhân job

Scheduler phù hợp cho polling định kỳ, refresh token có kiểm soát, cleanup cache hoặc chạy maintenance theo module. **Nó không phải HTTP client và không thay thế timeout của request.**

### 9.1. Một scheduler và một recurring task

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PartnerPollingJob implements AutoCloseable {
    private final ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean started = new AtomicBoolean();
    private final PartnerOrderGateway gateway;
    private ScheduledFuture<?> periodicTask;

    public PartnerPollingJob(PartnerOrderGateway gateway) {
        this.gateway = gateway;
    }

    public void start() {
        if (!started.compareAndSet(false, true)) {
            return; // start() được gọi lại: không schedule lần thứ hai.
        }
        periodicTask = scheduler.scheduleWithFixedDelay(
            this::safePollOnce,
            0, 30, TimeUnit.SECONDS);
    }

    private void safePollOnce() {
        try {
            // Polling cụ thể do ứng dụng định nghĩa:
            // tránh fire-and-forget một lượng future không giới hạn.
            enqueueBoundedPollingWork(gateway);
        } catch (RuntimeException ex) {
            recordPollingFailure(ex);
        }
    }

    @Override
    public void close() {
        if (periodicTask != null) {
            periodicTask.cancel(false);
        }
        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`enqueueBoundedPollingWork` và `recordPollingFailure` là các method thuộc ứng dụng cần được triển khai (đây là khung minh họa, không phải class biên dịch độc lập khi chưa có hai method). `PartnerOrderGateway` ở mục 4 là adapter dùng client chung. Trong code thực, tốt hơn hãy **inject scheduler/shared service** theo framework thay vì để mỗi instance `PartnerPollingJob` tự tạo scheduler nếu có khả năng tạo nhiều instances. Ở đây instance chính là **owner duy nhất** của scheduler và phải được quản lý/đóng đúng vòng đời.

### 9.2. Chọn fixed rate hay fixed delay?

| API | Lịch bắt đầu lần kế tiếp | Khi tác vụ chạy quá lâu |
| --- | --- | --- |
| `scheduleAtFixedRate` | Dựa trên lịch lý tưởng `t0, t0+p, t0+2p...` | Các lượt bị trễ có thể chạy sát nhau khi worker rảnh; với **cùng một recurring task**, các lần thực thi kế tiếp không chạy chồng nhau |
| `scheduleWithFixedDelay` | Đợi **delay** sau khi lần trước kết thúc | Khoảng nghỉ đều sau công việc; hữu ích cho polling không cần bám lịch cố định |
| `schedule(...)` | Chạy một lần sau delay | Muốn lặp phải tự schedule tiếp có kiểm soát |

**Điểm tinh tế:** cùng một recurring `ScheduledFuture` do `scheduleAtFixedRate` tạo **không chạy đồng thời hai lần chính nó** theo hợp đồng `ScheduledThreadPoolExecutor`, nhưng nó có thể “đuổi kịp” lịch bằng những lần chạy sát nhau. **Các scheduled tasks khác nhau** có thể chạy đồng thời trên pool nhiều threads.

Với polling HTTP, `scheduleWithFixedDelay` thường tránh áp lực “đuổi lịch” hơn. Nhưng nếu body của job chỉ `sendAsync(...)` rồi return ngay, scheduler coi task đã xong dù HTTP request vẫn chạy; khi đó fixed delay **không tự giới hạn in-flight HTTP calls**. Cần tracking/bulkhead hoặc thiết kế worker chờ hoàn tất với timeout có kiểm soát.

### 9.3. Exception có thể dừng recurring schedule

Theo hợp đồng scheduled executor, nếu execution của recurring task ném exception chưa được xử lý, các lần thực thi sau có thể bị **suppress**. Vì vậy `safePollOnce` nên bắt và ghi nhận lỗi **theo phạm vi cần thiết**, không nuốt `InterruptedException` hoặc che dấu fatal errors tùy tiện. Ghi metric số lần chạy thành công/lỗi và cảnh báo khi scheduler không chạy theo kế hoạch.

### 9.4. Spring @Scheduled không cần tự tạo scheduler trong method

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class StockRefreshTask {
    private final StockRefreshService refreshService;

    public StockRefreshTask(StockRefreshService refreshService) {
        this.refreshService = refreshService;
    }

    @Scheduled(fixedDelayString = "30000")
    public void refresh() {
        refreshService.refreshWithBoundedConcurrency();
    }
}
```

`StockRefreshService` là service của ứng dụng có phương thức minh họa. Cần bật scheduling theo cấu hình Spring của dự án (ví dụ `@EnableScheduling`), đặt concurrency/timeout trong service và quan sát job duration/failure. Không viết `new ScheduledThreadPoolExecutor(...)` ngay trong `refresh()`: Spring đã sở hữu cơ chế kích hoạt lịch, không cần tạo scheduler con cho mỗi lượt.

Nếu triển khai nhiều replica/pod, **mỗi pod** có thể chạy `@Scheduled`. Muốn chỉ một instance thực thi job toàn cụm, phải có distributed lock/leader election/queue hoặc cơ chế lập lịch tập trung phù hợp; singleton bean **không tương đương singleton toàn cluster**.

## 10. Cạm bẫy async polling: schedule một lần vẫn có thể chồng request

Giả sử scheduler gọi một method mỗi 500 ms:

```java
// PHẢN MẪU nếu không giới hạn công việc đang chạy.
void pollOnce() {
    gateway.getOrder("snapshot-42")
        .thenAccept(this::updateLocalCache);
}
```

`getOrder` trả `CompletableFuture` ngay sau khi bắt đầu HTTP call; `pollOnce` kết thúc trước khi network request hoàn tất. Nếu phía đối tác chậm 5 giây, job có thể đã phát **10 requests** trong thời gian đó dù recurring task tự nó không chạy chồng phần thân Java.

**Schedule duy nhất không đủ**: còn phải định nghĩa có cho phép nhiều HTTP operations song song cùng mục tiêu hay không. Với polling trạng thái, thường nên **bỏ qua một tick khi lượt trước chưa xong**, hoặc xếp tối đa một lượt pending.

### 10.1. Một gate dùng chung chống chồng lượt polling

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Supplier;

public final class AsyncPollingGate {
    private final Supplier<CompletableFuture<?>> operation;
    private final AtomicBoolean inFlight = new AtomicBoolean();
    private final AtomicLong skippedTicks = new AtomicLong();

    public AsyncPollingGate(Supplier<CompletableFuture<?>> operation) {
        this.operation = Objects.requireNonNull(operation);
    }

    public void trigger() {
        if (!inFlight.compareAndSet(false, true)) {
            skippedTicks.incrementAndGet();
            return;
        }

        try {
            CompletableFuture<?> future =
                Objects.requireNonNull(operation.get());
            future.whenComplete((value, error) -> {
                try {
                    if (error != null) {
                        recordPollingFailure(error);
                    }
                } finally {
                    inFlight.set(false);
                }
            });
        } catch (RuntimeException error) {
            inFlight.set(false);
            throw error;
        }
    }

    public boolean isInFlight() {
        return inFlight.get();
    }

    public long skippedTicks() {
        return skippedTicks.get();
    }

    private void recordPollingFailure(Throwable error) {
        // Trong ứng dụng thật: log/metric đã redact và không block.
        // Không log raw URL, token, cookie hay response body.
    }
}
```

Trong ví dụ trên, `operation` có thể là lambda gọi `gateway.getOrder("snapshot-42")`. `trigger()` được scheduler hoặc `@Scheduled` gọi, nhưng **không tự tạo thread, scheduler hoặc HTTP client**. Khi một network future chưa hoàn tất, tick mới tăng `skippedTicks` và bỏ qua thay vì tạo thêm request.

Một số giới hạn cần hiểu:

- Nếu future **never-complete**, gate sẽ giữ `inFlight=true` mãi. Phải đặt HTTP timeout và deadline end-to-end, đồng thời có cơ chế shutdown/cancellation.
- `CompletableFuture.orTimeout` có thể làm future hoàn tất nhưng không bảo đảm transport đã đóng; nếu trả permit/gate chỉ theo timeout wrapper, một request cũ có thể vẫn chiếm socket. Với cần giới hạn **network thật**, gate nên theo dõi future/handle gốc và cleanup của transport.
- `AsyncPollingGate` chỉ chống overlap trong **một instance**. Nhiều pod có các gate độc lập; yêu cầu “đúng một job toàn cụm” phải dùng distributed coordination.
- Nếu `recordPollingFailure` ném exception, `finally` vẫn reset cờ, nhưng callback hoàn tất exceptionally. Trong production, observer nên non-blocking và chống lỗi để không che mất lỗi gốc.
- Một gate cho **một loại polling target**; đừng dùng một global boolean khiến mọi đối tác phải chờ nhau nếu chúng có quota/lifecycle độc lập.

### 10.2. Vì sao không tự tạo Timer trong mỗi callback?

```java
// PHẢN MẪU: mỗi lần lỗi lại tạo một timer/scheduler mới.
void retryLater() {
    Executors.newSingleThreadScheduledExecutor()
        .schedule(this::pollOnce, 1, TimeUnit.SECONDS);
}
```

Mỗi lỗi có thể để lại một scheduler mới nếu không được shutdown. Với 10.000 lỗi, có thể tạo 10.000 schedulers; mỗi lịch không còn được chủ sở hữu theo dõi. Hãy schedule **lên một scheduler đã được tạo và quản lý từ trước**, hoặc dùng cơ chế retry có backoff chuẩn từ HTTP/reactive library. Nếu hủy operation, cần có handle tới scheduled retry để ngăn phát sinh request sau khi caller không còn cần kết quả.

## 11. Scheduler dành cho delay/backoff: dùng chung và giữ handle hủy

Không dùng `Thread.sleep(...)` trên một event-loop thread để “đợi retry”, và cũng không tạo một `ScheduledExecutorService` mới trong mỗi attempt. Một scheduler shared có thể phục vụ nhiều delayed tasks nhẹ nếu được quản lý concurrency.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class SharedDelay {
    private final ScheduledExecutorService scheduler;

    public SharedDelay(ScheduledExecutorService scheduler) {
        this.scheduler = scheduler;
    }

    public ScheduledFuture<?> schedule(
            Runnable action, long delayMillis) {
        if (delayMillis < 0) {
            throw new IllegalArgumentException("Negative delay");
        }
        return scheduler.schedule(
            action, delayMillis, TimeUnit.MILLISECONDS);
    }
}
```

Lời gọi:

```java
ScheduledFuture<?> retryTask =
    sharedDelay.schedule(
        () -> startPermittedRetry(),
        250);

// Khi logical operation bị hủy trước lúc retry bắt đầu:
retryTask.cancel(false);
```

`sharedDelay` và `startPermittedRetry` là thành phần của ứng dụng. `ScheduledFuture.cancel(false)` chỉ cố ngăn **scheduled action chưa bắt đầu**, không bảo đảm dừng HTTP call đã khởi chạy. Trước khi action thực sự gửi request phải **kiểm tra lại** cancellation, deadline, retry budget, `Retry-After`, concurrency permit và idempotency. Không schedule một retry cho mọi HTTP error một cách vô điều kiện.

### 11.1. Reactor đã có cơ chế trì hoãn

Trong `WebClient`, `Retry.backoff(...)`, `Mono.delay(...)` và các operators của Reactor quản lý scheduling theo mô hình của library. Không cần tạo `Schedulers.newBoundedElastic(...)` hay `Schedulers.newParallel(...)` trong mỗi lần gọi method HTTP để chờ backoff.

Khi có scheduler riêng cho workload thật sự blocking, inject một bean/single owner, sử dụng chung và dispose một lần lúc shutdown. Tránh `Schedulers.boundedElastic()` rồi tự gọi `dispose()` như thể đó là tài nguyên thuộc riêng một HTTP request: nó có thể được chia sẻ.

### 11.2. Không có scheduler nào thay overall deadline

Một retry timer đã được schedule để chạy sau 5 giây nhưng caller chỉ còn deadline 2 giây phải bị hủy hoặc tự bỏ qua khi thức dậy. Scheduler là cơ chế hẹn giờ; **không quyết định thao tác có đáng chạy hay an toàn để retry**. Để tránh đồng bộ tất cả retries của nhiều clients, dùng backoff có jitter và giới hạn budget/attempts.

## 12. Vòng đời tài nguyên trong Spring Boot: owner đóng, consumer không đóng

Trong Spring Boot, dependency injection giúp tách **configuration lifetime** khỏi **request lifetime**. Một bean singleton theo ApplicationContext có thể sở hữu executor, scheduler hoặc connection provider. Các controller/service inject bean đó, không tạo tài nguyên mới.

### 12.1. Cấu hình executor/scheduler thành bean

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PartnerExecutionConfiguration {

    @Bean(name = "partnerBlockingExecutor", destroyMethod = "shutdown")
    ThreadPoolExecutor partnerBlockingExecutor() {
        return new ThreadPoolExecutor(
            16, 16, 0, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64),
            new ThreadPoolExecutor.AbortPolicy());
    }

    @Bean(name = "partnerScheduler", destroyMethod = "shutdown")
    ScheduledExecutorService partnerScheduler() {
        return Executors.newScheduledThreadPool(2);
    }
}
```

Đây là **mẫu cấu hình cơ bản**, chưa hoàn chỉnh về thời gian graceful drain. Spring sẽ gọi `shutdown()` theo bean destroy method; nếu cần đợi đến khi tất cả công việc kết thúc và cancel đúng HTTP calls, cần thêm một lifecycle coordinator hoặc sử dụng cấu hình `ThreadPoolTaskExecutor`/`ThreadPoolTaskScheduler` phù hợp theo Spring version và shutdown policy.

**Không** để mỗi singleton service tự gọi `partnerScheduler.shutdown()` khi hoàn tất một request, vì scheduler là bean được nhiều consumers sử dụng. Người sở hữu là ApplicationContext/lifecycle coordinator; consumer chỉ tạo/hủy **scheduled task của chính nó**.

### 12.2. Phân biệt bean singleton với global singleton

| Phạm vi | Ý nghĩa | Nguy cơ hiểu nhầm |
| --- | --- | --- |
| Singleton bean trong một Spring ApplicationContext | Một instance theo context và bean name | Không phải một instance trên cả cluster |
| Một HTTP client theo partner | Cùng URL/TLS/proxy/auth configuration của partner | Không nên dùng chung cho đối tác khác với trust/credential khác |
| HTTP request | Headers/body/correlation/idempotency per-call | Không được giữ mutable state này trong singleton |
| Một scheduled job theo replica | Một `ScheduledFuture` trong process | Mỗi pod khác vẫn có thể schedule cùng job |
| Distributed job ownership | Một owner hoạt động toàn cụm theo khóa/leader/queue | Cần lease/fencing và recovery khi pod chết |

Nếu nhiều modules cùng dùng một transport pool, phải làm rõ **ai được quyền close/dispose**, ai sở hữu limits và ai được thay timeout/TLS configuration. Một module gọi `shutdownNow()` trên shared executor khi module khác còn dùng có thể tạo outage do chính ứng dụng gây ra.

### 12.3. Không thay đổi mutable builder đồng thời

`RestClient.Builder`, `WebClient.Builder` hoặc `OkHttpClient.Builder` là đối tượng cấu hình, không nhất thiết thread-safe khi bị nhiều threads gọi setter/mutator cùng lúc. Tạo immutable/configured client **khi startup**, rồi để các threads gọi API của client; không dùng một builder singleton mutable trong request handler để sửa `baseUrl`, `Authorization` hoặc timeout theo user.

Đặc biệt:

- Token của **user A** không được đặt vào mutable global `defaultHeader("Authorization", ...)` rồi đổi thành token của user B khi request khác đang chạy.
- URI host do user kiểm soát không được đổi vào client dùng chung có credential, vì có thể gây SSRF và lộ token/cookie.
- Nếu token cần refresh, dùng một token provider/interceptor/filter thread-safe và scope theo account/tenant; không tự tạo client mới sau mỗi lần token đổi.

## 13. Khi nào thật sự cần nhiều HTTP clients hoặc executors?

“Không tạo trong mỗi vòng lặp” **khác** với “mọi thứ phải dùng đúng một global client”. Một số trường hợp nên có tài nguyên tách biệt:

| Yêu cầu | Phạm vi tách biệt có thể hợp lý |
| --- | --- |
| Đối tác A và B có TLS truststore/mTLS certificate khác | Hai HTTP transports/clients được cấu hình riêng |
| Một đối tác phải dùng HTTP proxy riêng | Client/request factory riêng |
| Quota thấp cho Payments, cao cho Catalog | Pool/concurrency/rate limiter riêng theo partner |
| Jobs batch có thể chạy lâu, API online cần latency thấp | Executors/bulkheads khác nhau |
| Scheduler bảo trì chậm không được chặn token refresh | Schedulers có ownership độc lập theo workload |
| Yêu cầu cô lập tenant hoặc user session | State credentials per request hoặc client theo isolation boundary có quản lý lifecycle |
| Tài nguyên dùng chỉ trong một tác vụ batch **hữu hạn, chạy một lần** | Tạo một client/pool cho cả batch rồi đóng khi kết thúc theo API phù hợp |

Điểm mấu chốt là **số lượng instances tăng theo các ranh giới cấu hình/ownership hữu hạn**, chứ không tăng tuyến tính theo số request/tick/iteration.

### 13.1. Tiêu chí chọn pool chia sẻ hay pool riêng

Chọn pool dùng chung khi:

- Cùng chính sách TLS/proxy/transport và có cơ chế tránh lộ credential.
- Quota và traffic patterns tương thích, không có downstream một bên thường xuyên quá tải.
- Owner rõ ràng, shutdown cùng ApplicationContext.

Chọn pool riêng khi:

- Cần bảo đảm một partner không chiếm connection quota của partner khác.
- Trust/security boundary khác nhau.
- Cần quan sát/timeout/pool limits riêng để đáp ứng SLA.

**Pool riêng không phải lý do tạo mới cho từng request.** Mỗi pool riêng vẫn phải được khởi tạo một lần theo cấu hình và được giám sát.

## 14. Timeout và cancellation: dừng logical request không đủ để dọn mọi tài nguyên

Một phương thức HTTP có thể trải qua các giai đoạn:

```mermaid
flowchart LR
    A["Caller"] --> Q["Executor/queue"]
    Q --> P["Acquire pool connection"]
    P --> C["DNS + TCP/TLS connect"]
    C --> S["Send request + wait response"]
    S --> B["Consume/decode body"]
    B --> R["Release response/connection"]
    X["Timeout / cancel"] -. "best effort" .-> Q
    X -. "HTTP cancellation<br/>nếu adapter hỗ trợ" .-> C
    X -. "cleanup body / handler" .-> R
```

**Không dùng một timeout để thay tất cả:**

| Thời gian | Bảo vệ | Tác động tới ownership |
| --- | --- | --- |
| Executor queue timeout | Không chờ task slot vô hạn | Không làm mất task đã chạy nếu không có cancel |
| Connection acquire timeout | Không chờ pool slot vô hạn | Pool shared vẫn tồn tại để phục vụ calls sau |
| Connect timeout | Không chờ TCP/TLS connect quá lâu | Không dọn toàn bộ pool/shared client |
| Response/read timeout | Không chờ server/body vô hạn | Response/stream phải cleanup |
| Overall deadline | Thời gian hữu ích của **logical operation**, gồm retry/backoff | Ngừng attempt mới, hủy theo handle nếu có |

`Future.get(timeout)` chỉ giới hạn thời gian **caller chờ**, không tự hủy socket hoặc worker. `CompletableFuture.cancel(true)` không bảo đảm interrupt supplier blocking. `OkHttp Call.cancel()`, cancel subscription của WebClient hoặc API hủy exchange của transport là cơ chế khác, với hiệu lực và giới hạn khác nhau.

### 14.1. Đóng response chứ không đóng shared client

Với OkHttp, dùng `try (Response response = ...)`. Với Apache HC5 hoặc raw response stream, đọc/đóng entity/stream theo API. Với WebClient, dùng `bodyToMono`/`exchangeToMono` đúng contract và đảm bảo release `DataBuffer` nếu tự quản lý dữ liệu cấp thấp.

Không có connection pool nào cứu được lỗi **giữ response body mở vô hạn**: connection có thể bị leased không trả về pool, khiến pending acquire tăng. Lỗi này thường đi kèm với việc tạo client lặp và làm sự cố tải khó phân tích hơn.

### 14.2. Hủy POST không phải rollback

Nếu một POST thanh toán đã tới server và tạo giao dịch, client timeout rồi cancel future/socket vẫn **không chứng minh server chưa commit**. Không retry với key mới chỉ vì worker đã dừng. Dùng idempotency key do server hỗ trợ hoặc API đối soát, giữ key cho **cùng ý định nghiệp vụ**.

Việc tái sử dụng HTTP client không quyết định POST có idempotent hay không; nó chỉ giúp quản lý connection tốt hơn. Chính sách retry cần đồng thời xét method, body replayability, status, overall deadline, quota và business contract.

## 15. Thứ tự shutdown: ngừng phát sinh việc mới trước khi đóng hạ tầng

Khi ứng dụng shutdown:

1. **Ngừng nhận logical requests mới** từ ingress/scheduler (hoặc chuyển trạng thái không sẵn sàng theo hạ tầng).
2. **Hủy recurring scheduled tasks** để không phát sinh HTTP calls mới.
3. **Ngừng submit công việc** vào executor và drain theo deadline.
4. **Chờ các HTTP calls đang chạy** đủ thời gian cho cleanup theo policy; nếu cần, cancel từng Call/subscription đúng ownership.
5. **Đóng HTTP transport/connection pool** do module sở hữu; không đóng tài nguyên đang được module khác dùng.
6. **Shutdown executor/scheduler/event loops** do module sở hữu, kiểm tra worker nào vẫn sống.

```mermaid
flowchart TD
    A["SIGTERM / ApplicationContext shutdown"] --> B["Stop ingress + new schedules"]
    B --> C["Cancel ScheduledFuture / stop enqueue"]
    C --> D["Drain in-flight calls within deadline"]
    D --> E{"Deadline còn?"}
    E -->|Có| F["Close responses + complete tasks"]
    E -->|Không| G["Cancel owned calls / interrupt workers"]
    F --> H["Close owned HTTP client/pool"]
    G --> H
    H --> I["Shutdown owned executor/scheduler/resources"]
```

### 15.1. Ví dụ helper graceful shutdown cho executor

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public static void shutdownOwnedExecutor(
        ExecutorService executor) {
    executor.shutdown(); // Không nhận tasks mới.
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow(); // Best effort interrupt.
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                reportWorkersStillRunning();
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`reportWorkersStillRunning()` là hàm thuộc hệ thống giám sát của ứng dụng; ví dụ cần được đặt trong class phù hợp. `shutdownNow()` chỉ **cố gắng interrupt** workers, không bảo đảm mọi blocking I/O thoát ngay. Transport phải có timeouts hữu hạn và cancellation handle phù hợp. Không shutdown executor được Spring hoặc subsystem khác sở hữu chỉ vì một service bean không còn cần dùng.

### 15.2. Với Kubernetes/containers

Nếu container có termination grace period giới hạn, toàn bộ quy trình drain và shutdown phải **nằm trong thời hạn đó**, với khoảng dự phòng cho request I/O dở dang. Đừng đặt tổng timeout của mọi lời gọi lớn hơn grace period rồi cho rằng job sẽ luôn cleanup. Khi scale down, nhiều instances có thể đồng thời dừng và gây spike retry/connection establishment tại các instances còn lại; cần readiness, load balancing và retry policy hợp lý.

## 16. Observability: phát hiện tạo mới trong loop trước khi outage

Chỉ số tài nguyên cần theo dõi **theo thời gian và theo partner**, không chỉ nhìn một thời điểm:

| Chỉ số | Cách hiểu | Dấu hiệu bất thường |
| --- | --- | --- |
| JVM live/daemon threads | Threads đang sống theo nhóm executor | Tăng theo số request/tick dù lưu lượng không tăng |
| Executor active/queued/rejected | Áp lực workers và backlog | Queue tăng liên tục, rejected tăng |
| Scheduled tasks registered | Số recurring schedules và owner | Sau mỗi vòng job, tổng schedules tăng |
| HTTP clients/pools created | Số đối tượng hạ tầng thực sự khởi tạo | Tăng theo logical requests thay vì cấu hình |
| Pool leased/available/pending | Connections bận/rảnh/chờ | Pending cao khi leased đạt max |
| New TCP/TLS connections/s | Chi phí kết nối mới | Handshake tăng sau refactor tạo client |
| Open file descriptors/sockets | Tài nguyên OS | Tăng dài hạn không quay về baseline |
| HTTP attempt rate | Lưu lượng đến đối tác | Tăng do duplicate polling/retry |
| Cancellation/timeout and in-flight | Tác vụ đã quá hạn còn đang chạy? | In-flight cũ không giảm sau cancel |
| GC allocation rate/heap | Chi phí object/queue/callback | Churn và retained futures tăng |

Metric đếm object “created” **không phải mặc định mọi thư viện đều cung cấp**. Nếu cần, instrument ở factory/bean configuration của chính ứng dụng hoặc dùng profiler/tracing thích hợp. Không tự gán `pool_created=1` nếu không có phép đo.

### 16.1. Một log cấu trúc hữu ích

```text
partner=orders-api
operation=poll-orders
route=/v1/orders/{id}
job_instance=orders-poll-v1
http_client_scope=application
schedule_registered=true
inflight_calls=12
pool_pending=2
executor_active=8
executor_queued=10
retry_attempt=1
http_status=absent
trace_id=<trace-id>
```

Đây là **định dạng minh họa**, không phải field OpenTelemetry/Micrometer được bảo đảm tồn tại. `http_status=absent` chỉ hợp lệ khi **chưa có HTTP response**; nếu đã nhận `429` hoặc `503` thì giữ status thật, không đổi thành lỗi kết nối. Không dùng raw order ID, user ID, URL query, token hoặc cookie làm metric labels; dùng route template và partner name đã kiểm soát.

### 16.2. So sánh hai đồ thị trong incident

**Kịch bản A: tạo client mới liên tục.**

Threads/FD/handshakes tăng theo số iterations. Pool metrics của từng client nhỏ lẻ khó quan sát; client idle lâu không dùng. Điều tra `new HttpClient`/`new OkHttpClient`/`WebClient.Builder` và factory tạo pool trong vòng lặp.

**Kịch bản B: có một client chung nhưng mất kiểm soát fan-out.**

Số client vẫn ổn định, nhưng pool leased/pending, executor queued và in-flight requests tăng khi upstream chậm. Cần bulkhead/rate limit/deadline, không chỉ đổi cách tạo client.

Hai kịch bản có thể cùng xảy ra; sửa client lifecycle **chưa hoàn thành** nhiệm vụ ổn định tải.

## 17. Kiểm thử: xác minh resource được tạo một lần và số HTTP calls thật

Mock một method `fetch()` không đủ để biết ứng dụng có tạo pool/executor lặp. Kiểm thử nên kết hợp:

1. **Unit test deterministic** cho factory/owner, scheduler registration, admission control.
2. **HTTP stub integration test** dùng client thật để xác minh calls và request count.
3. **Load/fault-injection test** để đo thread, connection, queue và cleanup sau timeout/reset.

### 17.1. JUnit 5 + MockWebServer: nhiều calls đi qua một Gateway instance

Ví dụ test dùng JDK `HttpClient`, `PartnerOrderGateway` từ mục 4 và `MockWebServer` của OkHttp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.net.http.HttpClient;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class SharedHttpClientTest {
    @Test
    void reusesGatewayAndClientAcrossMultipleCalls() throws Exception {
        MockWebServer server = new MockWebServer();
        for (int i = 0; i < 5; i++) {
            server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("{\"ok\":true}"));
        }
        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI baseUri = server.url("/").uri();
            PartnerOrderGateway gateway =
                new PartnerOrderGateway(client, baseUri);

            for (int i = 0; i < 5; i++) {
                String body = gateway.getOrder("order-" + i)
                    .get(3, TimeUnit.SECONDS);
                assertEquals("{\"ok\":true}", body);
            }

            assertEquals(5, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test chứng minh **wiring của code đang dùng một client/gateway trong cả lượt**, và server thật nhận 5 HTTP requests. Nó **không tự chứng minh 5 requests dùng cùng một TCP connection**; keep-alive, HTTP/2, server policy và transport có thể quyết định đóng/mở kết nối. Muốn chứng minh actual connection reuse, cần event listener, network trace hoặc server connection metrics phù hợp.

### 17.2. Unit test deterministic: một scheduler không đăng ký cùng job nhiều lần

Ví dụ có thể test lịch một lần **không cần chờ 30 giây** bằng cách lập lịch với initial delay dài, quan sát queue của chính scheduler owner:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class ScheduleOnceTest {
    @Test
    void repeatedStartDoesNotRegisterMoreTasks() {
        ScheduledThreadPoolExecutor scheduler =
            new ScheduledThreadPoolExecutor(1);
        AtomicBoolean started = new AtomicBoolean(false);

        try {
            Runnable registerOnce = () -> {
                if (started.compareAndSet(false, true)) {
                    scheduler.scheduleWithFixedDelay(
                        () -> {}, 1, 1, TimeUnit.HOURS);
                }
            };

            registerOnce.run();
            registerOnce.run();
            registerOnce.run();

            assertEquals(1, scheduler.getQueue().size());
        } finally {
            scheduler.shutdownNow();
        }
    }
}
```

Đây là test **pattern** đăng ký một lần, không phải unit test trực tiếp `PartnerPollingJob` ở mục 9. Với class production, nên inject scheduler/tách phần registration để đo số `scheduleWithFixedDelay` calls bằng fake/mock. Nếu hủy `ScheduledFuture`, cần cấu hình phù hợp để các canceled tasks bị loại khỏi queue khi cần (ví dụ `setRemoveOnCancelPolicy(true)` trên `ScheduledThreadPoolExecutor`).

### 17.3. Unit test: gate chặn các tick khi HTTP future chưa xong

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AsyncPollingGateTest {
    @Test
    void skipsTicksUntilPreviousFutureCompletes() {
        CompletableFuture<Void> first = new CompletableFuture<>();
        AtomicInteger startedCalls = new AtomicInteger();

        AsyncPollingGate gate = new AsyncPollingGate(() -> {
            startedCalls.incrementAndGet();
            return first;
        });

        gate.trigger();
        gate.trigger();
        gate.trigger();
        assertEquals(1, startedCalls.get());
        assertEquals(2, gate.skippedTicks());
        assertTrue(gate.isInFlight());

        first.complete(null);
        assertFalse(gate.isInFlight());

        gate.trigger();
        assertEquals(2, startedCalls.get());
    }
}
```

Không cần `Thread.sleep` hoặc race với scheduling để test. Test điều khiển trạng thái future bằng `complete(...)`. Khi tích hợp HTTP thật, bổ sung test timeout/network cancellation để biết underlying socket có còn đang hoạt động sau khi future bị đánh dấu hoàn tất hay không.

### 17.4. Unit test: bounded executor từ chối khi đầy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedExecutorTest {
    @Test
    void rejectsThirdTaskWhenWorkerAndQueueAreFull()
            throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.AbortPolicy());
        CountDownLatch running = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                running.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(running.await(2, TimeUnit.SECONDS));
            executor.execute(() -> {}); // Task thứ hai ở queue.

            assertThrows(
                RejectedExecutionException.class,
                () -> executor.execute(() -> {}));
            assertEquals(1, executor.getQueue().size());
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
```

Test xác nhận pool không tiếp nhận vô hạn backlog. Trong HTTP adapter production, `RejectedExecutionException` cần map thành **local overload/admission rejection** chứ không giả mạo HTTP `503` từ server đối tác.

### 17.5. Ma trận test bổ sung

| Tình huống | Điều phải xác minh |
| --- | --- |
| 1.000 iterations, 1 shared client | Số client/pool instance không tăng theo số lần gọi |
| 100 parallel calls | Concurrency/pool pending không vượt các ngưỡng thiết kế |
| Scheduler `start()` gọi 10 lần | Chỉ một recurring job được đăng ký |
| Polling tick nhanh hơn HTTP latency | Gate/bulkhead chặn overlap hoặc queue hữu hạn |
| Periodic task ném exception | Tính ổn định lịch và alert phản ánh lỗi |
| Executor queue đầy | Có rejection/throttle, không tạo thread pool phụ vô hạn |
| Mất connection sau idle | Client có thể mở connection mới; không tái tạo toàn client trên mọi lỗi |
| HTTP `429`/`503` | Phân biệt status thật, tuân thủ Retry-After/deadline |
| Connect/read timeout | Worker/future eventually hoàn tất hoặc được cancel đúng transport |
| Response body chưa đóng | Phát hiện leased connection/pool exhaustion |
| Cancel future khi HTTP vẫn chạy | Không tạo retry mới; đo cleanup network thực |
| Shutdown giữa lúc batch đang chạy | Dừng lịch mới, drain/cancel owned calls, đóng pool đúng owner |
| Nhiều Spring ApplicationContexts trong test | Không lẫn singleton theo context hoặc shared resources |
| Multi-pod `@Scheduled` | Không có duplicate business work nếu yêu cầu single cluster-wide owner |
| TLS/mTLS và redirect | Không gửi credential sang origin sai khi shared client |
| Token refresh và nhiều tenants | Không rò Authorization/Cookie giữa requests |
| HTTP/2 multiplexing | Đo streams/concurrency, không suy ra từ số TCP sockets |
| Fallback + retry + polling | Không khuếch đại attempts ngoài budget |

## 18. Quy trình xử lý sự cố: thread count và outbound calls tăng dần

**Tình huống:** sau deploy, ứng dụng có thêm 50 live threads sau mỗi 5 phút, outgoing HTTP connections tăng, p99 chậm và server đối tác báo quota sắp cạn.

1. **Kiểm tra tuyến request:** có job polling, consumer hoặc endpoint nào chạy đúng chu kỳ 5 phút không? Đếm logical executions và network attempts.
2. **Đọc thread dump/profiler:** nhóm thread names, stack traces và owner; tìm `ScheduledThreadPoolExecutor`, `ThreadPoolExecutor`, OkHttp dispatcher, Reactor Netty resources đang tăng.
3. **Xem đường tạo tài nguyên:** `HttpClient.newBuilder().build()`, `new OkHttpClient.Builder().build()`, `Executors.new...`, `ConnectionProvider.builder(...)` trong loop/callback/filter/retry handler.
4. **Xác minh cleanup:** executor/scheduler/client có owner và destroy hook không? Có response/stream chưa đóng không?
5. **Đo backlog:** pool leased/pending, executor active/queued, in-flight futures và time-to-acquire; tách leak tài nguyên với thiếu năng lực dưới tải.
6. **Tạm giảm tải an toàn:** giới hạn số job/concurrency và retries theo policy, không tạo nhiều clients hơn như một giải pháp.
7. **Refactor ownership:** di chuyển client/pool/executor/scheduler sang cấu hình khởi tạo một lần, inject vào jobs; thêm gate chống overlap.
8. **Thêm timeout/deadline và cancellation handle:** tránh future sống vô hạn giữ tài nguyên.
9. **Chạy HTTP stub + load test:** kiểm tra số instances được tạo, số requests, connection reuse, CPU/TLS handshakes, shutdown và trường hợp mạng bất thường.
10. **Rollout có quan sát:** so sánh p95/p99, live threads, sockets, GC allocation, pool pending, rejected tasks và request/attempt rate; có rollback nếu gây nghẽn mới.

**Không mặc định tăng max threads và connections.** Nếu root cause là một scheduler mới trên mỗi lượt, tăng giới hạn sẽ chỉ trì hoãn sự cố. Nếu root cause là downstream chậm/pool saturated, sửa vòng đời client chưa đủ: còn cần bulkhead, timeout, rate limit và retry policy.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `Executors.newFixedThreadPool(...)` trong mỗi HTTP call | Rò thread/queue, khó shutdown | Một bounded executor có owner |
| `Executors.newSingleThreadScheduledExecutor()` trong mỗi retry | Tích tụ timers/threads | Shared scheduler với task handle |
| `@Scheduled` method tự tạo scheduler recurring | Duplicate jobs không dừng được | Để Spring schedule một lần |
| `scheduleAtFixedRate` tưởng không thể tạo overlap HTTP | Callback fire-and-forget xong trước I/O | Gate/bulkhead theo future |
| Scheduler singleton nhưng queue vô hạn | Backlog tăng khi downstream chậm | Admission control và deadline |
| Dùng `newCachedThreadPool` không trần cho blocking HTTP | Thread bùng nổ | Bounded ThreadPoolExecutor |
| Dùng `CallerRunsPolicy` trong server event-loop | Chặn event-loop | Chọn rejection/load shedding phù hợp |
| `new HttpClient`/`new OkHttpClient` mỗi iteration | Mất reuse, nhiều pool/handshakes | Client shared theo config |
| Tạo `ConnectionProvider` mỗi `WebClient` call | Pool/event-loop resource churn | Một provider bean có lifecycle |
| Đóng shared pool sau một request | Các calls khác bị lỗi | Consumer chỉ đóng response/Call riêng |
| Không đóng `Response`/body stream | Pool exhausted, leak memory/socket | Try-with-resources hoặc release đúng API |
| Dùng global client với mutable token/header của user | Lộ thông tin giữa threads/tenants | Headers per-call, token provider scoped |
| Để builder mutable cho threads cùng sửa | Request sai base URL/credential | Build client một lần, cấu hình immutable |
| Tạo client mới mỗi lần token refresh | Churn connection | Refresh provider, không thay toàn client |
| Chỉ đặt `Future.orTimeout` mà không cancel transport | Late I/O vẫn tiêu thụ pool | Timeout/cancel handle và cleanup |
| Retry mọi `5xx` từ nhiều tầng | Khuếch đại outbound traffic | Một retry owner, budget/deadline |
| Global singleton scheduler trong mỗi pod nhưng muốn chạy một job toàn cụm | Duplicate business work | Distributed lock/leader election/queue |
| Đo connectionCount mà không xem HTTP/2 streams | Chọn pool size sai | Đo in-flight/stream/queue theo transport |
| Unit test chỉ mock phương thức fetch | Không thấy resource construction trong loop | Instrument factory, HTTP stub và load test |

## 20. Bài tập tình huống

**Tình huống A.** Một for-loop xử lý 2.000 items, mỗi item gọi `Executors.newSingleThreadExecutor()` rồi submit một GET và không shutdown. Có phải chỉ tăng CPU?

**Đáp án:** Không. Số executors/threads và queues có thể tăng theo items, gây cạn tài nguyên OS/JVM, shutdown khó và khó kiểm soát số requests đồng thời. Cần một shared bounded executor; tốt hơn nữa dùng HTTP async API nếu phù hợp, có concurrency limit.

**Tình huống B.** Team đã sửa dùng một `ScheduledExecutorService`; nhưng mỗi 100 ms gọi `sendAsync` và HTTP response cần 2 giây. Vẫn thấy nhiều requests chồng nhau. Vì sao?

**Đáp án:** Scheduled task kết thúc sau khi khởi động async call, không chờ call hoàn tất. Một scheduler duy nhất không tự hạn chế in-flight requests. Dùng gate/permit/queue hữu hạn theo completion của network call.

**Tình huống C.** OkHttp `ConnectionPool(10, 45, SECONDS)` có phải chỉ cho tối đa 10 calls đang chạy?

**Đáp án:** Không. Tham số `10` là số **idle connections** được giữ, không phải giới hạn mọi active synchronous/async calls. Dùng dispatcher/điều phối concurrency riêng và hiểu HTTP/2 multiplexing.

**Tình huống D.** Spring `RestClient.Builder` được inject, nhưng code gọi `builder.baseUrl(urlFromUser).build()` trong mỗi incoming request. Có hai vấn đề gì?

**Đáp án:** Builder mutable có thể bị nhiều threads thay đổi cấu hình; client tạo mới làm churn resource và có nguy cơ SSRF/lộ credential nếu base URL từ input chưa kiểm soát. Tạo client theo partner ở startup và truyền URI/headers per-call đã validate/encode.

**Tình huống E.** Một @Scheduled job chạy trên 6 pods. Mỗi pod chỉ đăng ký đúng một recurring schedule, nhưng đối tác nhận 6 requests giống hệt tại mỗi mốc. Đây có phải lỗi tạo scheduler trong loop?

**Đáp án:** Không nhất thiết. Mỗi pod có một singleton của riêng nó; sáu pods sẽ thực thi sáu jobs nếu không có distributed coordination. Nếu chỉ một job toàn cluster được phép chạy, cần lock/leader/queue hoặc workflow scheduler tập trung.

**Tình huống F.** `Future.get(2, SECONDS)` timeout, gọi `future.cancel(true)` rồi shutdown executor. Có chắc đối tác chưa xử lý POST?

**Đáp án:** Không. Future timeout/cancel không chứng minh transport đã dừng hoặc server chưa commit. Cần timeout/cancel handle của HTTP client và idempotency key/đối soát cho POST có side effect.

**Tình huống G.** Sau refactor, số client giảm từ 1.000 xuống 1; nhưng `pool_pending` và p99 vẫn cao dưới tải. Nên tạo 10 clients để hết pending?

**Đáp án:** Không vội. Kiểm tra pool limits, downstream latency/quota, response body lifecycle, retries và concurrency. Thêm clients có thể chỉ nhân pool limits và gây overload. Cân nhắc giới hạn concurrency, batching, rate limiter và thiết kế thêm pool riêng khi cần isolation thực.

**Tình huống H.** Một khách hàng có token khác, có nên build một OkHttpClient mới cho từng request để gắn token?

**Đáp án:** Không mặc định. Đặt header Authorization per-request hoặc dùng authenticator/token provider thread-safe với isolation đúng; không giữ token người dùng trong mutable global default header. Chỉ chọn client riêng khi security boundary/transport thực sự yêu cầu và có quản lý lifecycle.

**Tình huống I.** Một recurring task ném exception ở lượt chạy thứ ba rồi không chạy nữa. Có thể do gì?

**Đáp án:** Theo hợp đồng `ScheduledExecutorService`, exception không được xử lý trong recurring execution có thể làm những lần sau bị ngừng. Cần bao error handling có kiểm soát, log/metric/alert và không nuốt tín hiệu interruption/shutdown.

## 21. Checklist triển khai production

### Ownership và lifetime

- [ ] Từng HTTP client, connection pool, executor, scheduler và Reactor resources có **một owner rõ ràng**.
- [ ] Không tạo các tài nguyên dài hạn này trong vòng `for`/`while`, request handler, callback, interceptor, retry handler hoặc mỗi `@Scheduled` tick.
- [ ] Request, headers, future, retry key và response có vòng đời riêng theo operation; không giữ trong mutable field global.
- [ ] Những đối tác khác truststore/proxy/credential/pool quotas được tách đúng isolation boundary.
- [ ] Không gọi `shutdown()`/`dispose()`/`evictAll()` trên shared resources sau mỗi HTTP call.
- [ ] Đã xác minh API shutdown của đúng Java/Spring/OkHttp/Reactor/HC5 version.

### Concurrency và timeout

- [ ] Bounded executor có giới hạn workers và queue; có rejection/admission policy phù hợp.
- [ ] Scheduled job chỉ đăng ký một lần trên một owner; giữ `ScheduledFuture` để hủy.
- [ ] Async polling có gate/bulkhead hoặc queue hữu hạn, không phát request không giới hạn khi partner chậm.
- [ ] Không block event-loop bằng `join()`, `get()` hoặc `Thread.sleep()`.
- [ ] Có connection/pool acquire, connect/read, overall deadline, cancellation và cleanup.
- [ ] Retry có single owner, bounded attempts, retry budget, jitter và tôn trọng `Retry-After`.
- [ ] POST/PATCH có side effect không retry tùy tiện sau timeout, có idempotency/đối soát.
- [ ] Shutdown: stop new work, cancel schedules, drain/hủy owned calls, đóng response/pool và executor đúng thứ tự.

### Bảo mật, đo lường và kiểm thử

- [ ] Không dùng builder mutable thay `baseUrl` hoặc token theo user trên client shared.
- [ ] URI/headers/body được validate, encode và scope theo partner; không phát sinh SSRF hoặc lộ Authorization/Cookie.
- [ ] Metric theo client factory/pool/thread/scheduler, active/queued/pending, TCP/TLS handshakes, memory và retry attempts.
- [ ] HTTP stub kiểm tra request thật và resource factory chỉ khởi tạo một lần theo ownership.
- [ ] Unit tests xác minh schedule once, async polling gate, bounded executor rejection.
- [ ] Integration/fault tests mô phỏng HTTP `429`/`503`, reset, slow response, TLS, stale socket và shutdown.
- [ ] Load test xác minh p95/p99, throughput, retries và resource counts **ổn định qua nhiều vòng job**, không chỉ trong 30 giây đầu.

**Ghi nhớ:** **HTTP client, executor, scheduler, connection pool và event-loop resources là hạ tầng có vòng đời**, không phải dữ liệu của từng iteration. Tạo chúng **một lần theo ranh giới cấu hình/ownership**, tái sử dụng với concurrency/queue hữu hạn, tạo **request/future riêng cho từng call** và dọn theo đúng vòng đời. Một scheduler duy nhất cũng không ngăn async calls chồng nhau; cần **gate/bulkhead, timeout, cancellation, backpressure và metric**. Bền vững dưới tải không có nghĩa nhiều threads hơn, mà là **kiểm soát rõ tài nguyên được tạo, công việc được nhận và thời điểm phải dừng**.
