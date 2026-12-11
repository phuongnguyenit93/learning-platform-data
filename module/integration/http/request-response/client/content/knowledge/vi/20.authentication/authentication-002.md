# API key qua header và quản lý cấu hình bí mật

## 1. Mục tiêu của bài học

Trong chương **Xác thực** thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, client HTTP tin cậy phải không chỉ gửi URI, method, headers và body đúng; nó còn cần chứng minh quyền gọi API mà không để lộ credential trong log, URL, exception, retry hoặc redirect.

**API key** thường là một chuỗi bí mật do hệ thống đích cấp cho ứng dụng, đối tác hoặc tài khoản. Một hợp đồng API minh họa:

~~~http
GET /v1/items/SKU-17 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
X-API-Key: example-key-not-real
~~~

Chuỗi `example-key-not-real` chỉ dùng trong tài liệu, không có quyền truy cập. Không đưa API key thật vào bài viết, Git, source code, test snapshot, screenshot hoặc log.

Mục tiêu sau bài học:

1. Phân biệt API key, Bearer token và các hình thức xác thực khác.
2. Gửi key qua đúng header theo hợp đồng của upstream.
3. Quản lý nguồn bí mật theo môi trường, dependency, tenant và quyền truy cập.
4. Tạo client dùng chung kết nối nhưng không dùng nhầm key giữa hệ thống đích.
5. Hỗ trợ key rotation, revoke và kiểm soát cache mà không phải log secret.
6. Kiểm thử các lỗi 401, 403, 429, redirect, timeout và mạng bất thường.
7. Ghi metrics/log phục vụ vận hành mà không rò credential.

Ví dụ dùng Java 17+, Spring Framework 6.1/6.2 và Spring Boot 3.x; đoạn code vòng đời JDK HttpClient có ghi rõ khi chỉ dùng được trên Java 21.

## 2. API key là gì và không phải là gì?

API key có thể đóng vai trò **credential**: server chấp nhận request nếu key hợp lệ. Ở một số API, key chỉ dùng để nhận diện client/định mức quota, còn xác thực cần thêm OAuth, mTLS hoặc chữ ký request. Không suy rằng mọi chuỗi có tên API key đều là cơ chế xác thực hoàn chỉnh.

| Cơ chế | Ví dụ truyền | Khác biệt quan trọng |
| --- | --- | --- |
| API key | `X-API-Key: <key>` | Chuỗi opaque, scope/rotation tùy provider |
| Bearer token | `Authorization: Bearer <token>` | Thường có audience, scope, expiry theo protocol |
| HTTP Basic | `Authorization: Basic ...` | Username/password được Base64 encode, không phải encryption |
| mTLS | Client certificate trong TLS handshake | Quản lý private key, truststore và renewal |
| Signed request | HMAC hoặc chữ ký canonical request | Phải bảo vệ signing key và chống replay |

API key thường định danh **ứng dụng hoặc tài khoản đối tác**, không tự định danh người dùng cuối. Với hệ thống đa tenant, cần giữ quyền truy cập nghiệp vụ riêng thay vì coi key dùng chung là bằng chứng đủ cho mọi hành động.

### 2.1. Key là dữ liệu có thể bị dùng lại

Nếu chỉ cần biết key là có thể gọi API, ai lấy được key có thể gửi request từ máy khác. Các biện pháp giảm thiểu gồm key scope tối thiểu, quota, IP/network restriction nếu provider hỗ trợ, mTLS bổ sung, audit, rotation và revoke. Không một biện pháp riêng lẻ nào thay thế được việc bảo vệ giá trị key.

## 3. Vì sao nên gửi qua header?

Khi upstream chấp nhận header, không đặt API key trong query string hoặc path.

~~~http
# Không khuyến nghị nếu API có header tương đương:
GET /v1/items?api_key=example-key-not-real HTTP/1.1
Host: catalog.partner.example
~~~

~~~http
# Hợp đồng header minh họa:
GET /v1/items HTTP/1.1
Host: catalog.partner.example
X-API-Key: example-key-not-real
~~~

URL có thể xuất hiện trong reverse proxy access logs, APM, browser history, exception messages, copied links và cache keys. Đặt key vào header giảm một số bề mặt lộ dữ liệu nhưng **không tự biến header thành bí mật**: proxy, Feign FULL logger, OkHttp logging interceptor hoặc WebClient filter vẫn có thể ghi raw headers.

| Vị trí truyền | Nguy cơ | Khuyến nghị |
| --- | --- | --- |
| Query/path | Raw URL bị log, trace, chia sẻ | Tránh khi provider hỗ trợ header |
| HTTP header | Header logs, redirect, proxy | Đúng contract, redact và hạn chế redirect |
| Body | Body logs/payload archive, không áp dụng được mọi method | Chỉ dùng nếu provider yêu cầu |
| Cookie | Trạng thái session/cookie jar có thể lẫn tenant | Không tự chuyển API key thành cookie |

Dù key nằm ở header, vẫn phải dùng HTTPS/TLS và xác minh chứng chỉ/hostname. Nếu TLS bị terminate tại reverse proxy, proxy đó có thể thấy key; phải đặt nó trong trust boundary và kiểm soát logging.

## 4. Tên header và giá trị phải theo API contract

Không có một header API key duy nhất cho mọi provider:

~~~http
X-API-Key: example-key-not-real
~~~

~~~http
Api-Key: example-key-not-real
~~~

~~~http
Authorization: ApiKey example-key-not-real
~~~

Cách cuối chỉ đúng nếu provider tài liệu hóa scheme `ApiKey`; không tự đổi thành `Bearer` hoặc thêm prefix khi provider yêu cầu một chuỗi opaque.

Xác định trong contract: header name, value prefix, key scope, host/môi trường, quota, expiry, rotation, các response khi key sai hoặc thiếu quyền, và khả năng dùng hai key trong giai đoạn chuyển đổi.

Tên HTTP header không phân biệt chữ hoa/thường theo giao thức, nhưng key value thường phân biệt chữ hoa/thường. Không tự lower-case hoặc trim nội dung bí mật. Với header xác thực, ưu tiên thao tác thay giá trị, không thêm vô điều kiện nhiều header cùng tên.

~~~java
// Spring HttpHeaders: thay giá trị hiện tại.
headers.set("X-API-Key", apiKey);
~~~

~~~java
// OkHttp Request.Builder: thay header theo tên.
requestBuilder.header("X-API-Key", apiKey);
~~~

Phải có một tầng chịu trách nhiệm rõ ràng về xác thực. Nếu cả service method và interceptor cùng thêm key, request có thể gửi trùng hoặc override không mong muốn.

## 5. Vòng đời bí mật: cấp phát, sử dụng, xoay vòng và thu hồi

~~~mermaid
flowchart LR
    A["Provider cấp key"] --> B["Lưu secret store"]
    B --> C["Workload đọc bằng quyền tối thiểu"]
    C --> D["Client gửi header tới origin được phép"]
    D --> E["Quan sát status / quota / usage"]
    E --> F["Rotation: tạo key mới"]
    F --> G["Cập nhật cache/deployment"]
    G --> H["Xác minh dùng version mới"]
    H --> I["Thu hồi key cũ"]
    I --> J["Audit và kiểm tra bản sao"]
~~~

| Bước | Trách nhiệm |
| --- | --- |
| Provision | Tạo key đúng đối tác, scope, quota và owner |
| Store | Mã hóa khi lưu, phân quyền và audit |
| Deliver | Workload identity có quyền đọc đúng secret |
| Use | Gửi key tới host/scheme/port cho phép |
| Rotate | Có version, chính sách refresh và overlap nếu upstream hỗ trợ |
| Revoke | Vô hiệu key cũ hoặc key đã lộ |
| Audit | Theo dõi usage/rotation mà không tiết lộ value |

Không đồng nhất rotation với sửa một biến môi trường. Client đang chạy có thể vẫn giữ header mặc định từ lúc startup, hoặc cache key cũ. Một rotation an toàn phải xác minh tất cả instances đã chuyển phiên bản trước khi revoke key cũ khi provider cho phép overlap.

## 6. Nơi lưu API key và rủi ro riêng

| Nguồn | Lợi ích | Giới hạn |
| --- | --- | --- |
| Secret manager / vault | Audit, RBAC, version, rotation integration | Phụ thuộc identity, network và refresh/cache |
| Secret file mount | Dễ cấp quyền filesystem và cập nhật qua volume | Cần reload/watch đúng cơ chế triển khai |
| Environment variable | Thuận tiện ở local hoặc container | Có thể lộ qua process inspection, dumps, CI diagnostics |
| Spring Environment property | Tích hợp tốt với configuration | Nguồn plaintext có thể lộ nếu không bảo vệ |
| Kubernetes Secret | Tích hợp workload | Base64 **không phải encryption**; cần RBAC/encryption at rest |
| Git/config file hardcoded | Dễ triển khai lúc thử nghiệm | **Không dùng key thật**: lộ lịch sử và bản sao |
| CLI argument | Dễ thao tác tay | Có thể hiện trong process list và shell history |

Trong production, ưu tiên secret manager hoặc cơ chế injection của nền tảng với identity có quyền tối thiểu, audit và rotation. Key của Catalog production không nên được cấp cho workload chỉ gọi Billing staging.

### 6.1. Không đưa key vào các bề mặt hiển thị

Những vị trí dễ bị bỏ sót:

- `toString()` tự sinh của `record ApiConfig(String apiKey)` hoặc Lombok `@Data`.
- Spring Actuator `env`/`configprops` nếu exposure/masking chưa đủ.
- HTTP request/response debug logging.
- Tracing spans chứa headers, URI query hoặc exception message.
- Heap/crash dumps, build artifacts, CI logs, file backup.
- Test report với assert thất bại in credential thật.

Nếu DTO/config chứa key, không cho log hoặc serialize nó theo mặc định. Dùng secret wrapper với `toString` đã redact, hạn chế scope và quản lý quyền truy cập. `String` immutable không có cơ chế xóa hoàn toàn khỏi heap; không tuyên bố `char[]` sẽ bảo đảm không có bản sao vì HTTP codecs còn có thể tạo String/bytes.

### 6.2. Environment variable chỉ thay khi process nhận giá trị mới

~~~java
String apiKey = System.getenv("CATALOG_API_KEY");
if (apiKey == null || apiKey.isBlank()) {
    throw new IllegalStateException(
            "Catalog API key is not configured");
}
~~~

Không thêm `System.out.println(apiKey)` để debug. Thay một Kubernetes Secret không đồng nghĩa env var của tiến trình đang chạy tự đổi. Nếu dùng env var, rotation có thể cần rolling restart; nếu muốn refresh runtime, dùng provider động/volume watcher được quản lý riêng.

## 7. Spring Boot: tách endpoint metadata với secret

Cấu hình minh họa không chứa key thật:

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    api-key-header: X-API-Key
    api-key: ${CATALOG_API_KEY}
    connect-timeout: 3s
    request-timeout: 8s
~~~

`${CATALOG_API_KEY}` là placeholder Spring, không phải giá trị secret. Nó chỉ an toàn khi nguồn cung cấp giá trị được bảo vệ và không bị in ra log. Nên fail fast nếu placeholder thiếu thay vì gửi giá trị literal hoặc chuỗi rỗng ra upstream.

### 7.1. Chỉ bind metadata không bí mật vào record có toString

~~~java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.catalog")
public record CatalogEndpointProperties(
        @NotBlank String baseUrl,
        @NotBlank String apiKeyHeader) {
}
~~~

Record không chứa API key, vì `toString()` mặc định của record có thể hiển thị tất cả field. Đăng ký bằng `@EnableConfigurationProperties(CatalogEndpointProperties.class)` hoặc cơ chế scanning. Khi dùng validation annotations, bổ sung validation dependency thích hợp cho Spring Boot.

Giá trị bí mật có thể tới từ `integration.catalog.api-key` trong Environment, nhưng tầng đọc nên là abstraction riêng. Điều đó cho phép thay env var bằng Vault/secret manager mà không sửa mọi HTTP gateway.

### 7.2. Giao diện provider

~~~java
public interface ApiKeyProvider {
    String currentKey();
}

public final class StaticApiKeyProvider implements ApiKeyProvider {
    private final String key;

    public StaticApiKeyProvider(String key) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException(
                    "API key is not configured");
        }
        this.key = key;
    }

    @Override
    public String currentKey() {
        return key;
    }
}
~~~

Provider tĩnh chỉ thích hợp nếu key được cập nhật bằng rolling restart hoặc lifecycle tương đương. Nó không tự refresh khi secret manager thay đổi. Không tạo `toString()` làm lộ field `key`. Provider production cần version/cache/expiry/audit và không được trả key rỗng một cách im lặng.

## 8. JDK HttpClient: gắn key trên từng HttpRequest

`java.net.http.HttpClient` có thể tái sử dụng kết nối, nhưng request và key nên được xây cho mỗi lần gọi:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogJdkGateway {
    private final HttpClient client;
    private final ApiKeyProvider keyProvider;

    public CatalogJdkGateway(
            HttpClient client, ApiKeyProvider keyProvider) {
        this.client = client;
        this.keyProvider = keyProvider;
    }

    public HttpResponse<String> health()
            throws java.io.IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://catalog.partner.example/health"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("X-API-Key", keyProvider.currentKey())
                .GET()
                .build();

        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Mỗi request lấy key hiện tại nhưng dùng lại `HttpClient`. Không đưa key vào URI hoặc query. Với identifier trong path, dùng URI template/encoding đúng hợp đồng, không nối raw input thành URL.

### 8.1. Redirect và hostname

Khi request có key nhận redirect tới host khác, không giả định transport sẽ luôn bảo vệ credential theo chính sách ứng dụng. Một lựa chọn dễ kiểm thử là không tự follow redirect:

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

Nếu phải follow redirect, kiểm tra scheme, host/port, TLS, allowlist và policy chuyển credential trên từng follow-up. Không tự copy key sang domain mới chỉ vì Location trả về từ server cũ.

`HttpClient` nên tồn tại theo vòng đời ứng dụng/đích. Trên Java 21, API hỗ trợ `close()`/`shutdown()`; không đóng client sau mỗi request. Với BodyHandler tạo stream, caller phải consume/close response body theo ownership.

## 9. Spring RestClient: dùng interceptor để lấy key theo request

Nếu cần rotation khi process đang chạy, không đặt `defaultHeader("X-API-Key", keyAtStartup)` rồi cho rằng client tự cập nhật. `ClientHttpRequestInterceptor` có thể đọc snapshot của secret provider trước mỗi outbound request.

~~~java
import java.net.URI;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

URI allowedOrigin = URI.create("https://catalog.partner.example");

ClientHttpRequestInterceptor apiKeyInterceptor =
        (request, body, execution) -> {
            if (!sameOrigin(request.getURI(), allowedOrigin)) {
                throw new IllegalStateException(
                        "Catalog target origin is not allowed");
            }

            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IllegalStateException(
                        "Catalog API key unavailable");
            }

            request.getHeaders().set("X-API-Key", key);
            return execution.execute(request, body);
        };

RestClient catalog = RestClient.builder()
        .baseUrl(allowedOrigin.toString())
        .requestInterceptor(apiKeyInterceptor)
        .build();
~~~

`keyProvider` được inject hoặc khởi tạo từ nguồn secret đã được bảo vệ. Hàm kiểm tra origin:

~~~java
static boolean sameOrigin(URI target, URI allowed) {
    return "https".equalsIgnoreCase(target.getScheme())
            && target.getHost() != null
            && target.getHost().equalsIgnoreCase(allowed.getHost())
            && target.getPort() == allowed.getPort()
            && target.getRawUserInfo() == null;
}
~~~

Ví dụ so khớp scheme/host/port rõ ràng; nếu dùng port chuẩn được ghi tường minh, cần chính sách chuẩn hóa port phù hợp. **So khớp hostname không đủ chống SSRF/DNS rebinding**. Hãy bổ sung egress network policy, TLS validation, proxy policy và kiểm soát redirects.

### 9.1. Base URL không phải hàng rào bảo mật

`RestClient.baseUrl(...)` chỉ là base cho URI tương đối. Một URI tuyệt đối có thể bỏ qua base URL:

~~~java
// Chỉ để minh họa rủi ro nếu thiếu origin validation:
catalog.get()
        .uri("https://untrusted.example/data")
        .retrieve()
        .body(String.class);
~~~

Nếu interceptor không chặn target trước khi thêm key, credential có thể đi nhầm domain. Không cho đầu vào người dùng tự do quyết định absolute URL cho client có API key.

### 9.2. Redirect ở tầng transport

Một số HTTP transport follow redirect bên dưới interceptor, khiến interceptor không chạy lại trên từng follow-up. Vì vậy policy redirect phải đặt tại `ClientHttpRequestFactory`/underlying transport, không chỉ ở request interceptor. Với JDK request factory, có thể cấu hình JDK HttpClient `Redirect.NEVER`. Với Apache HC5, cấu hình redirect strategy tương ứng.

Test bằng hai HTTP test servers: server A trả 302 Location tới server B, server B không được thấy key của A.

### 9.3. Khi nào defaultHeader vẫn hợp lệ?

Nếu rotation chỉ thực hiện qua rolling restart, `defaultHeader` với key được nạp lúc startup có thể là lựa chọn có chủ đích. Nhưng sau khi key đổi ở secret store, một singleton chứa key cũ không tự refresh. Ghi rõ đó là **rotation bằng deployment** hay **runtime rotation**, không pha trộn hai cách.

## 10. WebClient: reactive secret lookup và filter

`ExchangeFilterFunction` cho phép gắn header khi gửi request reactive. Khi secret provider có API không blocking, dùng publisher thay vì gọi blocking secret I/O trên event loop.

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

interface ReactiveApiKeyProvider {
    Mono<String> currentKey();
}

ExchangeFilterFunction apiKeyFilter = (request, next) ->
        provider.currentKey()
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Catalog API key unavailable")))
                .flatMap(key -> {
                    if (key.isBlank()) {
                        return Mono.error(
                                new IllegalStateException(
                                        "Catalog API key unavailable"));
                    }

                    requireAllowedCatalogTarget(request.url());

                    ClientRequest secured = ClientRequest.from(request)
                            .headers(h -> h.set("X-API-Key", key))
                            .build();

                    return next.exchange(secured);
                });
~~~

`provider` có kiểu `ReactiveApiKeyProvider`, còn `requireAllowedCatalogTarget(URI)` là hàm validation của ứng dụng. Filter không tự chạy network request nếu caller chưa subscribe; không biến secret provider trả `Mono.empty()` thành một lời gọi HTTP thiếu key.

~~~java
WebClient catalog = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .filter(apiKeyFilter)
        .build();
~~~

Nếu secret manager chỉ có API blocking, dùng async wrapper/scheduler có giới hạn và cache TTL; đừng làm blocking I/O trực tiếp trên Reactor event-loop. Không tạo một subscription nền bằng `subscribe()` bên trong filter: cancellation từ caller phải được truyền tới lookup và request.

Một logging filter chạy sau filter gắn key có thể nhìn thấy header. Redact ở **mọi tầng** thay vì chỉ dựa vào thứ tự filters.

## 11. OkHttp: gắn key qua interceptor với origin policy

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;

OkHttpClient catalog = new OkHttpClient.Builder()
        .followRedirects(false)
        .addInterceptor(chain -> {
            Request original = chain.request();

            if (!original.url().isHttps()
                    || !"catalog.partner.example"
                            .equalsIgnoreCase(original.url().host())) {
                throw new IOException(
                        "Catalog target not allowed");
            }

            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IOException(
                        "Catalog API key unavailable");
            }

            Request secured = original.newBuilder()
                    .header("X-API-Key", key)
                    .build();

            return chain.proceed(secured);
        })
        .build();
~~~

Đây là **application interceptor**: nó chạy theo logical call và có thể không thấy từng follow-up ở tầng network. Tắt redirect trong ví dụ để tránh vô tình gửi key tới domain khác. Nếu cần redirect, cấu hình allowlist và test thực tế.

~~~java
okhttp3.Request req = new okhttp3.Request.Builder()
        .url("https://catalog.partner.example/health")
        .get()
        .build();

try (okhttp3.Response response =
             catalog.newCall(req).execute()) {
    int status = response.code();
    // Không log body và headers nhạy cảm.
}
~~~

Dùng lại OkHttpClient theo lifecycle để tận dụng connection pool; đóng Response của từng call. Không dùng chung cookie jar chứa session giữa những tenant không cùng trust boundary.

## 12. Spring Cloud OpenFeign: interceptor theo client, không áp toàn cục

Feign hỗ trợ `RequestInterceptor` thêm header vào request template:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class CatalogFeignConfiguration {
    @Bean
    RequestInterceptor catalogKeyInterceptor(
            ApiKeyProvider keyProvider) {
        return template -> {
            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IllegalStateException(
                        "Catalog API key unavailable");
            }
            template.header("X-API-Key", key);
        };
    }
}
~~~

Gắn cấu hình vào một Feign interface:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${integration.catalog.base-url}",
        configuration = CatalogFeignConfiguration.class)
public interface CatalogFeignClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

`ItemDto` là DTO minh họa. Lớp `CatalogFeignConfiguration` nên đặt ngoài package component scan mặc định nếu không muốn interceptor thành bean chung cho các clients khác. Nếu nhiều `ApiKeyProvider`, dùng `@Qualifier` hoặc provider gắn định danh rõ, tránh inject nhầm key Billing vào Catalog.

`name` không phải hostname bắt buộc; khi có `url`, Feign gọi target URL trực tiếp. Nếu URL cấu hình sai, key vẫn có thể đi nhầm host nếu không có validation/egress policy. Logging Feign ở `HEADERS`/`FULL` có thể làm lộ secret; kiểm tra cấu hình logging và redact.

## 13. Rotation: snapshot atomically, version và grace window

Khi key cần thay trong lúc application chạy, provider phải tránh race condition và quản lý expiry.

| Tiêu chí | Static provider | Refreshable provider |
| --- | --- | --- |
| Nạp key | Lúc startup | Theo cache TTL, watcher hoặc refresh |
| Rotation | Rolling restart | Không nhất thiết restart |
| Độ phức tạp | Thấp | Version, expiry, concurrency, fallback |
| Nguy cơ | Giữ key cũ đến khi restart | Cache stale, refresh storm, outage |
| Phù hợp | Release-based rotation | Rotation thường xuyên hoặc theo sự cố |

Một snapshot bất biến có thể được thay nguyên khối:

~~~java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

record KeySnapshot(String value, String version, Instant expiresAt) {
    KeySnapshot {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid snapshot");
        }
    }

    @Override
    public String toString() {
        return "KeySnapshot(value=[REDACTED])";
    }
}

final class RefreshableKeyProvider implements ApiKeyProvider {
    private final AtomicReference<KeySnapshot> current;

    RefreshableKeyProvider(KeySnapshot initial) {
        current = new AtomicReference<>(initial);
    }

    @Override
    public String currentKey() {
        KeySnapshot snapshot = current.get();
        if (!Instant.now().isBefore(snapshot.expiresAt())) {
            throw new IllegalStateException("API key expired");
        }
        return snapshot.value();
    }

    void install(KeySnapshot next) {
        current.set(next);
    }
}
~~~

Đoạn này minh họa atomic replacement, **chưa** triển khai secret manager, automatic refresh hoặc failover. `toString` chỉ chặn một bề mặt lộ secret; giá trị vẫn ở trong heap và có thể bị serializer/inspector khác đọc. Không log hoặc serialize snapshot.

### 13.1. Quy trình rotation có overlap nếu provider hỗ trợ

1. Cấp key mới với scope và quota đúng.
2. Ghi key mới vào secret manager với version mới.
3. Cho instances refresh/rolling restart; quan sát request mới đang dùng version mới.
4. Kiểm tra authentication failures, traffic còn dùng key cũ và readiness.
5. Revoke key cũ sau khi điều kiện an toàn được thỏa mãn.
6. Test key cũ bị từ chối; lưu audit metadata mà không lưu raw key.

Nếu upstream chỉ cho một key hoạt động, phải lên kế hoạch cutover/maintenance window; không tự giả định có hai key hợp lệ song song.

### 13.2. Secret manager outage

| Tình huống | Chiến lược phù hợp |
| --- | --- |
| Secret store chậm, cached key vẫn còn hợp lệ | Dùng cache trong TTL chính sách cho phép |
| Key đã hết hạn | Fail closed, không gửi key cũ vô hạn |
| Key bị thu hồi khẩn cấp | Invalidate cache càng nhanh càng tốt |
| Hàng trăm request cùng refresh | Single-flight refresh, TTL jitter |
| Provider trả snapshot không hợp lệ | Từ chối install, báo sự cố |
| Startup thiếu key | Fail fast/readiness fail, không gửi placeholder |

Đừng retry secret lookup vô hạn. Tổng deadline của logical HTTP operation phải tính cả secret retrieval, pool acquire, network request và backoff.

## 14. Cô lập theo upstream, môi trường và tenant

| Phạm vi | Ví dụ | Yêu cầu |
| --- | --- | --- |
| Catalog staging/production | Hai origins khác nhau | Hai secret versions/permissions riêng |
| Catalog/Billing | Hai đối tác khác nhau | Không gửi chung key hoặc interceptor |
| Tenant A/B | Hai key cho một API đa tenant | Key chọn theo tenant đã xác thực |
| Workload read/write | Hai workloads có scopes khác nhau | Không cấp quyền quá rộng |
| Payment operation | Idempotency key | Khác hoàn toàn API key xác thực |

Một abstraction theo tenant:

~~~java
public interface TenantApiKeyProvider {
    String currentKeyFor(AuthorizedTenant tenant);
}
~~~

`AuthorizedTenant` phải là đối tượng đã được tầng auth của ứng dụng xác minh, không phải chuỗi tenant ID từ input chưa đáng tin cậy. Nếu cache key theo tenant, giới hạn entries, TTL, eviction và quyền truy cập. Không lưu key của tenant hiện tại trong field mutable của singleton HTTP client.

Có thể chia sẻ transport khi các policy tương thích và không lẫn cookie, headers, cache/auth state; nếu cần mTLS identity hoặc proxy khác nhau, phải cân nhắc tách transport/pool.

## 15. Phân biệt 401/403, 429 và lỗi mạng

Không có chuẩn chung bắt buộc provider phải dùng 401 cho key sai và 403 cho thiếu scope. Luôn kiểm tra provider contract.

| Kết quả | Nhóm | Hành động |
| --- | --- | --- |
| HTTP 401 theo contract là key sai/hết hạn | AUTHENTICATION_FAILURE | Xem config/rotation; refresh có giới hạn |
| HTTP 403 theo contract là không đủ quyền | AUTHORIZATION_FAILURE | Kiểm tra scope, không retry vô hạn |
| HTTP 429 | RATE_LIMIT | Tôn trọng Retry-After, deadline và quota |
| HTTP 503 | UPSTREAM_HTTP_ERROR | Có thể retry có backoff nếu an toàn |
| DNS/TCP/TLS error | TRANSPORT | Không gán HTTP status giả |
| HTTP 200 nhưng body sai schema | DECODE/CONTRACT | Không coi là lỗi auth |
| Timeout sau POST | UNKNOWN_REMOTE_OUTCOME | Đối soát hoặc dùng idempotency |

Ví dụ phân loại RestClient response:

~~~java
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientResponseException;

public Item find(String sku) {
    try {
        return catalogClient.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(Item.class);
    } catch (HttpClientErrorException.Unauthorized ex) {
        throw new CatalogCredentialRejectedException();
    } catch (HttpClientErrorException.Forbidden ex) {
        throw new CatalogAccessDeniedException();
    } catch (RestClientResponseException ex) {
        throw new CatalogHttpFailure(
                ex.getStatusCode().value());
    }
}
~~~

Các exception domain là thành phần ứng dụng tự định nghĩa. Giữ cause/metadata nội bộ có kiểm soát, **không in raw response body/header hoặc exception message** khi provider có thể phản chiếu credential hay PII. Lỗi HTTP status không tương đương lỗi TCP/TLS.

### 15.1. Retry sau 401/403 có được không?

Chỉ khi provider có rotation/refresh flow đã xác nhận và request an toàn mới cân nhắc refresh một lần với giới hạn rõ. Không retry 401/403 mãi, không đổi key để né 429 và không “thử hàng loạt keys” để tìm credential hợp lệ.

## 16. API key và retry/cancellation

Giả sử attempt đầu bị connection reset; giữa backoff, provider cập nhật key v2. Attempt thứ hai có thể dùng key mới nếu interceptor/provider đọc theo attempt. Tuy nhiên:

- API key dùng xác thực; **idempotency key** dùng định danh thao tác có side effect. Hai loại key hoàn toàn khác nhau.
- Giữ nguyên idempotency key giữa attempts của cùng logical operation khi upstream hỗ trợ.
- POST timeout/cancel không chứng minh server chưa commit.
- Request body upload phải replayable; không gửi lại InputStream đã đọc.
- Retry policy xét loại lỗi, method, Retry-After, deadline và quota.
- Nếu caller cancel trong secret lookup hoặc backoff, không bắt đầu HTTP attempt mới.
- Không để secret provider tự subscribe tạo background work không có owner.

Trong observability, có thể ghi credential version nội bộ nếu version không nhạy cảm, nhưng không log key, prefix key hay raw hash như fingerprint. Một logical operation có thể có hai credential versions giữa rotation; ghi số attempt giúp đối soát mà không làm lộ bí mật.

## 17. Logging, tracing và diagnostic: redact theo allowlist

Các lớp sau có thể nhìn thấy API key:

- Feign logger ở mức `HEADERS` hoặc `FULL`.
- OkHttp logging interceptor ở mức headers/body.
- WebClient filter hoặc Reactor Netty wiretap.
- RestClient/Apache HTTP debug logging.
- Reverse proxy, API gateway hoặc service mesh.
- Tracing span attributes và error reporters.
- Spring Actuator `env`/`configprops` nếu exposure/masking chưa phù hợp.
- Heap dumps, crash dumps, screenshots, CI artifacts.

Không ghi tất cả headers rồi lọc sau. **Chỉ ghi những trường được phép**:

~~~json
{
  "dependency": "catalog-provider",
  "operation": "findItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 200,
  "durationMillis": 84,
  "credentialKind": "API_KEY",
  "credentialVersion": "catalog-v7",
  "attempt": 1,
  "failureKind": null
}
~~~

`credentialVersion` chỉ là metadata version không chứa secret. Không lấy prefix/substring hoặc raw hash của key để làm version; một phần key vẫn là thông tin bí mật và hash có thể bị lạm dụng như fingerprint.

### 17.1. Header redaction policy

Các header cần xem là nhạy cảm, tùy provider contract:

~~~text
Authorization
Proxy-Authorization
X-API-Key
Api-Key
X-Client-Secret
Cookie
Set-Cookie
~~~

Đối với header tùy biến của upstream, bổ sung tên tương ứng. Redact value thành `[REDACTED]` hoặc loại hoàn toàn khỏi log. Không dùng raw URL có query tokens làm metric label, và không ghi operation ID có cardinality cao vào metric labels; dùng trace/log có retention và quyền truy cập phù hợp.

### 17.2. Chẩn đoán lỗi auth mà không cần key

Khi HTTP 401/403 tăng, các trường hữu ích gồm dependency, allowed origin, credential version (nếu không nhạy cảm), thời điểm refresh gần nhất, status, attempt, trace ID và kết quả secret provider. Không cần in key, toàn bộ exception stack trace công khai hoặc raw response body.

Một lỗi auth sau rotation có thể do config sai environment, thiếu scope, secret store chậm, process chưa refresh hoặc provider revoke key cũ sớm. Ghi metadata để phân biệt nguyên nhân thay vì lộ credential khi bật debug.

## 18. Threat model: API key có thể đi sai hoặc lộ ở đâu?

| Mối đe dọa | Ví dụ | Biện pháp |
| --- | --- | --- |
| Secret trong source/Git | Commit key vào YAML | Secret manager, scanning, revoke khi lộ |
| CI/build artifacts | Runner in env hoặc .env | Mask logs, giới hạn artifacts và quyền |
| Proxy/access logs | Proxy log raw headers | Redaction, access control, retention |
| Redirect ngoài origin | 302 sang attacker host | Disable follow redirect hoặc allowlist |
| URI tuyệt đối bỏ qua baseUrl | Caller truyền host tùy ý | Origin validation trước khi gắn key |
| DNS rebinding/SSRF | Host hợp lệ resolve địa chỉ cấm | Network egress controls và DNS policy |
| Token contamination | Key Billing được gắn cho Catalog | Provider và interceptor per-client |
| Multi-tenant leakage | Shared header/cookie context | Chọn key theo tenant đã xác thực |
| Key hết hạn mà client vẫn dùng | Static defaultHeader | Rotation/refresh hoặc rolling restart |
| Secret provider outage | Client không lấy được key | Cache TTL/fail-safe, budget, alert |
| TLS trust-all trong production | Chấp nhận certificate giả | Truststore/hostname verification đúng |
| Header injection | Credential được lấy từ input raw | Nguồn secret tin cậy, kiểm tra giá trị |
| Logs chứa error body | Provider phản chiếu request | Bounded diagnostics, allowlist fields |

### 18.1. Ba tầng kiểm soát origin

1. **Application-level:** adapter chỉ chấp nhận host/scheme/port đã cấu hình.
2. **Transport-level:** cấu hình TLS, proxy và redirect theo policy, không tự chuyển key qua origin lạ.
3. **Network-level:** egress policy chặn IP/dải mạng/đích không được phép dù DNS hoặc input bị lợi dụng.

Không chỉ dựa vào một kiểm tra chuỗi hostname ở interceptor. Khi URL xuất phát từ user input hoặc cấu hình có thể bị sửa, phải giới hạn đích ở nhiều lớp.

### 18.2. TLS và header bảo mật

HTTPS là điều kiện cần nhưng không tự tạo quyền truy cập. Nếu API dùng mTLS, key trong HTTP header vẫn phải được bảo vệ ở tầng log và lifecycle. Không tắt TLS certificate validation hoặc hostname verification để “chữa” lỗi handshake. Với corporate proxy terminate TLS, xác định rõ proxy có quyền thấy credential hay không.

## 19. Kiểm thử API key bằng MockRestServiceServer

Unit/integration-style test phải dùng **fake key**. Không gọi production API hoặc yêu cầu tải secret thật vào test runner.

### 19.1. Key đúng và cập nhật giữa hai request

Ví dụ Spring với `MockRestServiceServer`:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogAuthTest {
    @Test
    void picksUpRotatedKeyOnNextRequest() {
        AtomicReference<String> key =
                new AtomicReference<>("fake-key-v1");

        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.test")
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set("X-API-Key", key.get());
                    return execution.execute(request, body);
                });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo("https://catalog.test/health"))
                .andExpect(header("X-API-Key", "fake-key-v1"))
                .andRespond(withSuccess());

        server.expect(requestTo("https://catalog.test/health"))
                .andExpect(header("X-API-Key", "fake-key-v2"))
                .andRespond(withSuccess());

        RestClient client = builder.build();

        client.get().uri("/health").retrieve().toBodilessEntity();

        key.set("fake-key-v2");

        client.get().uri("/health").retrieve().toBodilessEntity();

        server.verify();
    }
}
~~~

`bindTo(builder)` phải thực hiện **trước** `builder.build()`. Test này chứng minh interceptor đọc snapshot mỗi request; không chứng minh DNS, TLS, redirect hoặc socket thực hoạt động như production.

### 19.2. Key không được đưa vào URL

Với một HTTP test server, hãy assert:

- Request target chỉ gồm path và query không chứa key.
- Request có đúng một header API key theo contract.
- Không có header Authorization ngoài ý muốn.
- Các request của Catalog và Billing không nhận credential của nhau.
- Server trả 401 khi fake key không hợp lệ và client phân loại đúng lỗi.
- Log thử nghiệm không chứa `fake-key-v1` hoặc `fake-key-v2` ở nơi không cho phép.

Khi secret rỗng/không có, assert **không có network request nào**. Một client tự bỏ header rồi gửi request trống chưa đáp ứng mục tiêu fail fast.

## 20. Kiểm thử redirect, TLS và rotation bằng HTTP test server thật

Một test có hai servers A và B:

1. A là origin hợp lệ mà client đang có API key.
2. B mô phỏng origin khác và ghi mọi request.
3. A trả HTTP 302 Location tới B.
4. Client được cấu hình không follow redirect, hoặc policy chỉ cho follow trong allowlist.
5. Assert B không nhận API key của A.
6. Kiểm tra metrics/status và không có raw key trong application/proxy logs.

Nếu dùng MockRestServiceServer ở tầng RestClient, test có thể không đi qua transport nên **không đủ chứng minh behavior redirect**. Cần test với connector thật, chẳng hạn Reactor Netty/Apache/JDK/OkHttp đi qua test servers.

### 20.1. Ma trận kiểm thử đề xuất

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Key từ secret provider hợp lệ | Header đúng contract, không nhiều giá trị |
| Key null/rỗng | Fail trước HTTP exchange |
| Key rotate v1 → v2 | Request mới dùng v2 theo provider policy |
| Cached key hết hạn | Không gửi key quá hạn |
| Secret manager tạm lỗi | Cache/fail-safe đúng TTL, có alert |
| Key bị revoke khẩn cấp | Invalidate cache và ngừng dùng key cũ |
| Catalog/Billing hai clients | Key không lẫn giữa dependencies |
| Hai tenants dùng cùng transport | Mỗi call nhận key của tenant được phép |
| Staging/prod profile | Đúng host và credential môi trường |
| Absolute URL ngoài base URL | Reject trước khi gửi key |
| Redirect sang origin khác | Không leak header |
| TLS certificate lỗi | Fail TLS, không trust-all |
| HTTP 401/403 | Lỗi auth/permission, không retry vô hạn |
| HTTP 429 | Rate limit và Retry-After, không đổi key để né quota |
| HTTP 503 và DNS timeout | Lỗi upstream/transport, không giả 401 |
| POST mất response | Idempotency và reconciliation, không retry mù |
| Feign/OkHttp debug log | Secret redaction |
| Error body phản chiếu request | Không log PII/secret/raw body |
| Spring Actuator config/env | Key không lộ qua endpoint quản trị |
| Caller cancel khi secret lookup | Không khởi tạo HTTP request muộn |

### 20.2. Kiểm thử rotation nhiều instances

Trong một deployment có nhiều pods/instances, thay secret manager version không có nghĩa tất cả instances dùng version mới cùng lúc. Cần test/canary:

- Refresh hoặc rolling restart có kiểm soát.
- Mỗi instance nhận version mới trong một khoảng thời gian đo được.
- Provider hỗ trợ overlap đủ lâu nếu có.
- Lưu lượng còn dùng version cũ giảm về mức chấp nhận trước khi revoke.
- Khi revoke, 401/403 không tăng bất thường.
- Key cũ thực sự không còn có quyền.

Có thể dùng metadata version hoặc chỉ số per-instance được phép quan sát, không dùng raw key hay hash/prefix làm nhãn.

## 21. Quy trình xử lý khi API key bị lộ

Nếu phát hiện secret trong Git, CI logs, screenshot, tracing hoặc một HTTP response:

1. **Xác định phạm vi:** key thuộc dependency/môi trường/scope nào, có quyền gì, bị lộ từ khi nào.
2. **Thu hồi hoặc rotate:** theo runbook khẩn cấp, không chỉ xóa dòng chứa key.
3. **Cập nhật secret store:** cấp version mới, dùng identity và quyền tối thiểu.
4. **Triển khai/cập nhật workload:** kiểm chứng request thực sự dùng key mới.
5. **Kiểm tra usage bất thường:** origin, thời gian, request volume, quota, chi phí và status auth.
6. **Tìm bản sao:** Git history, forks/clones, CI artifacts, logs, dumps, backups và hệ thống giám sát.
7. **Khắc phục nguyên nhân:** scanner, redaction, origin policy, review permissions, sửa config.
8. **Xác minh key cũ đã vô hiệu:** kiểm tra tài liệu và phép thử được provider cho phép.
9. **Ghi incident report:** chỉ chứa metadata an toàn, không dán key thật vào ticket/chat.

Xóa key khỏi commit mới nhất không làm mất nó khỏi Git history hoặc những bản clone đã tồn tại. Với key bị công khai, **revocation là biện pháp cần thiết**, còn cleanup artifacts là bước tiếp theo.

## 22. Thực hành tổng hợp: Catalog, Billing và Shipping

Một ứng dụng tích hợp ba hệ thống:

- **Catalog:** `GET /v1/items/{sku}`, API key qua `X-API-Key`, rotation định kỳ.
- **Billing:** `POST /v1/invoices`, header `Api-Key` riêng, mTLS và idempotency key.
- **Shipping:** `POST /v2/labels`, cần cả API key và Bearer token, có thể trả 202 hoặc 429.

Yêu cầu thiết kế:

1. Ghi rõ credential contract, header name, prefix, scope, origin và quota của từng provider.
2. Đặt secret trong secret manager, cấp quyền đọc riêng cho workloads tương ứng.
3. Không hardcode key trong YAML/source/CI và không dùng production key khi test.
4. Tạo RestClient/WebClient/Feign adapter riêng theo upstream; dùng lại connection nhưng tách credential provider.
5. Catalog dùng refreshable provider; test v1 → v2 không cần tạo HTTP client mới mỗi request.
6. Billing gắn mTLS và key riêng; POST giữ idempotency key qua attempts theo contract.
7. Shipping phân biệt API key với Bearer token; không tự chuyển thành một header.
8. Validate origin, chặn redirect ngoài allowlist và URL tuyệt đối không được phép.
9. Mô phỏng secret missing, key expired, provider outage, 401/403, 429/503, TLS/DNS lỗi và timeout.
10. Kiểm tra structured logs, metrics, tracing, Actuator và proxy không chứa raw secret.
11. Thực hiện rotation qua nhiều instances, giám sát và revoke key cũ.
12. Viết runbook phản ứng khi key lộ trong Git hoặc log.

**Tiêu chí đạt:** request gửi key đúng header và đúng origin; dữ liệu bí mật có owner, rotation và revoke; không leak trong log/redirect; xử lý lỗi auth có giới hạn; retry POST có idempotency và kết quả nghiệp vụ rõ.

## 23. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Hardcode key thật trong Java/YAML | Lộ Git/build, khó rotate | Secret manager/injection có kiểm soát |
| Đưa key vào query/path | Lộ access logs/tracing | Header theo API contract |
| Dùng Bearer scheme khi provider yêu cầu API key riêng | Request bị từ chối | Đúng tên/value format |
| Interceptor toàn cục gắn một key | Gửi key nhầm upstream | Per-client provider và origin policy |
| Coi baseUrl là security boundary | Absolute URI có thể đổi host | Validate origin và egress policy |
| Follow redirect tùy ý | Credential có thể sang host khác | Disable/allowlist redirects |
| Dùng `add` nhiều lần cho credential | Duplicate headers | `set`/replace header |
| Dùng defaultHeader với key cần rotate runtime | Credential stale | Dynamic provider hoặc rolling restart |
| Gọi secret manager blocking trên event-loop | Nghẽn WebFlux | Async secret API hoặc scheduler phù hợp |
| Cache key vô hạn | Dùng key hết hạn/revoked | TTL/refresh/invalidation |
| Coi Kubernetes Secret Base64 là encryption | Đọc trộm manifest/backup | RBAC/encryption at rest/egress |
| Record chứa key bị log với toString | Lộ raw credential | Không serialize, redacted wrapper |
| Bật Feign FULL/OkHttp BODY logging | Log toàn bộ headers/body | Redaction và allowlist |
| Retry 401/403 liên tục | Che lỗi secret, gây thêm tải | Refresh có giới hạn hoặc fail/alert |
| Đổi key để né 429 | Vi phạm governance/quota | Backoff và quota policy |
| Retry POST timeout không idempotency | Duplicate transactions | Key thao tác riêng và reconciliation |
| Chỉ xóa key khỏi repository sau leak | Key cũ vẫn hợp lệ | Revoke/rotate và dọn bản sao |

## 24. Checklist trước production

1. Header name/value format có đúng API contract và được test không?
2. Key có scope tối thiểu, chủ sở hữu và expiry/rotation policy không?
3. Key được lưu ở secret manager hoặc nguồn được bảo vệ đúng quyền không?
4. Có chắc không có raw key trong Git, YAML plaintext, CI logs, builds, image, dumps không?
5. HTTP transport dùng TLS/hostname validation, proxy/mTLS đúng contract không?
6. Chỉ gắn key cho origin được phép và kiểm soát redirects ở transport thật không?
7. Credentials có được cách ly theo upstream, environment và tenant không?
8. Provider có fail fast khi key thiếu/rỗng không?
9. Nếu rotate runtime, có TTL, version, atomic swap và overlap/revoke policy không?
10. Secret store outage có cache/fail-safe hợp lệ và alert không?
11. Secret I/O có tránh blocking event loop không?
12. HTTP 401/403, 429 và DNS/TLS/timeout có được phân loại riêng không?
13. Retry POST có idempotency/reconciliation không?
14. Logging, tracing, Actuator, proxy và exception messages đã redact key chưa?
15. Có test với hai origins để chứng minh key không đi sang host lạ không?
16. Có test rotation nhiều instances và key cũ bị revoke không?
17. Có runbook xử lý key lộ và quyền revoke khẩn cấp không?

## 25. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, status và authentication semantics.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, storage, access, rotation và incident response.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, API security, credential transport và logging.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và request interception.
- [Spring WebFlux — WebClient filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): ExchangeFilterFunction và request filtering.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): Environment, configuration property binding.
- [JDK HttpClient API — Java 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): transport, redirect policy và lifecycle.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/): application/network interceptor và follow-ups.
- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): named clients, RequestInterceptor và configuration.

## 26. Ghi nhớ

1. **API key là credential theo hợp đồng**, không tự đồng nghĩa Bearer token hoặc user identity.
2. **Gửi key trong header** khi upstream hỗ trợ; không đưa vào URL/query và không coi header tự an toàn nếu logger vẫn ghi raw value.
3. **Lưu bí mật ở nguồn được bảo vệ** với quyền đọc tối thiểu; placeholder không tự biến plaintext property thành secret manager.
4. **Một client dùng chung, một auth policy đúng scope.** Không gửi key Catalog sang Billing hay tenant khác.
5. **Provider động hỗ trợ rotation runtime**; defaultHeader/key tại startup có thể tiếp tục dùng version cũ.
6. **Giới hạn origin và redirect trước khi gắn key**; base URL không phải allowlist bảo mật.
7. **Phân biệt 401/403, 429 và lỗi mạng.** Không retry vô hạn lỗi auth hay đổi key để né quota.
8. **POST retry cần idempotency** kể cả khi API key đã rotate; timeout/cancel không chứng minh server chưa commit.
9. **Redact ở mọi tầng:** application logs, client interceptors, proxy, tracing, Actuator, CI và artifacts.
10. **Rotation và incident response là một phần thiết kế:** tạo key mới, xác minh, revoke key cũ và audit.

Khi API key được gắn đúng header, chỉ gửi tới hệ thống đích được phép và được quản lý như một bí mật có vòng đời rõ, HTTP client có thể tận dụng connection pooling, timeout, retry và observability mà vẫn bảo vệ credential và an toàn nghiệp vụ.



