# Connection timeout khi gọi OAuth 2.0 Token Introspection: thiết kế Resource Server chịu lỗi mà không fail-open

**Connection timeout** (*thời gian chờ thiết lập kết nối*) là giới hạn thời gian mà HTTP client của **Resource Server (RS)** dành cho việc **thiết lập kết nối tới Authorization Server (AS)** hoặc tới một proxy trung gian, tùy HTTP transport. Khi kết nối không được thiết lập trong giới hạn, client phải dừng hoặc báo lỗi thay vì treo vô hạn. Với **opaque access token**, đây là một thành phần đặc biệt quan trọng vì RS thường phải gọi **token introspection theo RFC 7662** trước khi tin rằng token còn hiệu lực.

Bài học có đề mục **“Connection timeout”** thuộc chương **Remote call resilience**, trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Phạm vi module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, Resource Server xác minh hiệu lực bằng introspection, quản lý scope/audience/thời hạn/thu hồi/caching và thiết kế khả năng chịu lỗi an toàn.

> **Bất biến an toàn:** **Connection timeout không chứng minh token sai, hết hạn hay bị thu hồi; nó chỉ có nghĩa RS chưa nhận được kết quả xác minh đáng tin cậy.** Khi không có cache kết quả đã xác minh, còn thời hạn và được chính sách cho phép, RS **không được cấp `Authentication` hay `SCOPE_...`, không trả `active:true` giả và không bật `permitAll()` để vượt qua sự cố AS.**

Các ví dụ tập trung vào Spring Boot, Spring Security Servlet `OpaqueTokenIntrospector` và HTTP client; có phần riêng cho WebFlux. Các snippets với tham số thời gian chỉ là **giá trị minh họa**, không phải SLO hay khuyến nghị chuẩn cho mọi hệ thống. API HTTP client và cấu hình timeout thay đổi theo Spring Boot, Spring Security, Spring Framework và backend transport: cần kiểm tra phiên bản thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đúng **TCP connect timeout** trong chuỗi Bearer token → introspection → authorization.
2. Phân biệt **DNS resolution, pool-acquisition, TCP connect, proxy connect, TLS handshake, read/response và overall deadline**.
3. Hiểu `connectTimeout` không tự giới hạn toàn bộ một cuộc gọi HTTP.
4. Tính timeout budget từ API latency SLO và chuỗi downstream dependencies.
5. Cấu hình HTTP client dùng trong `OpaqueTokenIntrospector` thay vì giả định properties của Spring Boot tự bao phủ mọi loại timeout.
6. Đọc lỗi `connect timed out`, `connection refused`, `unknown host` và `read timed out` mà không gán sai nguyên nhân cho access token.
7. Thiết kế fail-closed policy, giới hạn retry, concurrency/bulkhead và circuit breaker an toàn.
8. Hiểu trade-off giữa caching introspection và độ trễ phát hiện revocation.
9. Viết test mô phỏng unreachable AS, server chậm, pool cạn và case HTTP AS phản hồi `active:false`.
10. Tạo observability không lộ raw Bearer token hoặc credentials của RS.

## 2. Đường gọi từ Resource Server đến Authorization Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Bearer Filter
    participant I as OpaqueTokenIntrospector
    participant N as DNS / Proxy / TCP / TLS
    participant A as Authorization Server
    participant R as HTTP Authorization & Domain ACL
    C->>F: GET /api/orders/42, Bearer T
    F->>I: introspect(T)
    I->>N: Lookup AS, acquire socket, connect, TLS
    alt Connect successful
        N->>A: Authenticated POST /introspect(token=T)
        A-->>I: active:true/false + metadata
        I-->>F: Valid principal or token invalid
        F->>R: Verify scope, audience, tenant, ACL
        R-->>C: Authorized data / deny
    else Connection cannot be established before deadline
        N--xI: Connect timeout / transport exception
        I--xF: Introspection unavailable (no verified token state)
        F-->>C: Deny/fail closed; dependency status by policy
    end
```

Đây là **mô hình luồng**, không phải cam kết cụ thể về status HTTP hoặc exception class mà mọi phiên bản Spring phải trả. Khi RS không nhận Bearer token, Bearer filter thường không gọi introspection; trường hợp ấy là **missing credential**, không phải connection timeout.

### Hai credential khác nhau

- **Client → RS**: access token (opaque Bearer credential).
- **RS → AS**: token ở tham số `token` của POST introspection; RS còn phải xác thực với AS bằng **client secret, mTLS hoặc credential khác theo hợp đồng**.

Khi timeout, **cả token được hỏi và credential RS đều cần được bảo vệ trong logs/traces**. Không in nguyên request chỉ để debug.

## 3. Kết nối xảy ra ở đâu trong một lời gọi HTTP?

Một request introspection không chỉ có một bước “gọi mạng”:

```text
[Application request arrives]
   |
   +-- Bearer token extraction
   |
   +-- Cache lookup (if configured) ----- cache hit? --> Verify TTL/policy
   |
   +-- Acquire connection from client pool (if pooled transport)
   |
   +-- Resolve AS hostname via DNS (if needed)
   |
   +-- Establish TCP connection to AS or proxy
   |
   +-- Negotiate TLS / validate certificate and hostname
   |
   +-- Write HTTP POST headers + form body
   |
   +-- Wait for AS first response byte / headers / body
   |
   +-- Parse RFC 7662 JSON, active, claims and policy
   |
   +-- Spring Security authentication / scope authorization
   |
   +-- Controller / domain authorization
```

**Connection timeout** ở nghĩa phổ biến tập trung vào **kết nối TCP mới**. Tùy HTTP client, **DNS, pool-acquisition và TLS handshake** có hoặc không nằm trong cùng budget. Đừng tin một tên property mà không test hành vi của transport hiện dùng.

### Bẫy keep-alive

Khi HTTP client **tái sử dụng một connection đã mở**, bước tạo TCP connection mới không xảy ra. Lúc đó **connect timeout không bảo vệ khỏi AS chậm đọc/trả lời**; read/response timeout và deadline toàn bộ vẫn cần có.

## 4. Bảng phân biệt các loại timeout

| Loại giới hạn | Đo từ đâu đến đâu | Lỗi/triệu chứng điển hình | Có được kết luận token inactive? |
|---|---|---|---|
| **DNS lookup** | Resolve hostname sang IP | `UnknownHostException`, DNS delay | **Không** |
| **Pool acquisition** | Chờ một connection rảnh trong pool | Pending connection acquisition timeout | **Không** |
| **TCP connect** | Bắt đầu kết nối tới IP:port đến khi TCP thiết lập | `ConnectException: timed out`, `SocketTimeoutException` tùy client | **Không** |
| **Proxy CONNECT** | Tạo tunnel qua proxy tới AS | Proxy timeout/407/5xx | **Không** |
| **TLS handshake** | Thương lượng TLS, verify cert/hostname | Handshake timeout, `SSLHandshakeException` | **Không** |
| **Write timeout** | Gửi headers/body tới peer | Write stall/timeout ở transport có hỗ trợ | **Không** |
| **Read/response timeout** | Chờ phản hồi hoặc dữ liệu sau kết nối | `SocketTimeoutException: Read timed out` | **Không** |
| **Total deadline** | Giới hạn mọi bước thuộc operation theo policy | Overall timeout/cancellation | **Không** |
| **Idle connection TTL** | Bao lâu connection trong pool được giữ | Connection close/re-establish | Không trực tiếp |
| **Positive introspection cache TTL** | Bao lâu metadata `active:true` được dùng | Stale auth/revocation window nếu quá dài | Không phải transport timeout |

**Đừng đánh đồng** socket timeout, TCP connect timeout, deadline HTTP request và token `exp`. Chúng thuộc **bốn chiều khác nhau**: vận chuyển mạng, vận hành request, trạng thái OAuth credential và policy cache.

## 5. Connect timeout không bao gồm mọi giai đoạn

Giả sử cấu hình:

```text
connect_timeout = 400 ms
read_timeout    = 1,200 ms
```

Không thể suy ra HTTP introspection chắc chắn kết thúc sau **1.600 ms**:

- DNS có thể tốn thời gian riêng.
- Chờ connection pool có thể có budget khác.
- Proxy hoặc TLS handshake có thể vượt riêng.
- Một số read-timeout là **timeout giữa các lần đọc**, không phải tổng độ dài response body.
- Retry có thể tạo nhiều attempts, mỗi attempt có timeout riêng.
- Một HTTP stack có thể có redirect/cơ chế connection reset/IPv6 fallback làm tổng thời gian khác.
- Thread scheduling/GC/backpressure có thể tăng end-to-end elapsed time.
- Server chậm gửi từng đoạn dữ liệu vẫn giữ socket “có tiến triển” nhưng tổng request kéo dài nếu không có overall deadline.

### Mô hình đơn giản

```text
total_introspection_latency ≈
  pool_wait + dns +
  connect + tls_handshake +
  request_write + response_wait + response_read +
  retries/backoff + application_overhead
```

Dấu `≈` chỉ là mô hình định hướng. Các phần có thể overlap hoặc không phát sinh (ví dụ reused connection); phụ thuộc backend HTTP.

**Nếu API có latency SLO 400 ms, chỉ đặt `connectTimeout=5s` đã mâu thuẫn với ngân sách**, ngay cả khi read timeout thấp.

## 6. Connection timeout khác “connection refused”

Hai lỗi này thường bị gộp chung:

**Kết nối bị từ chối nhanh:**

```text
java.net.ConnectException: Connection refused
```

Ứng dụng tới được IP:port nhưng phía đích/middlebox trả reset/refusal hoặc không có listener; không nhất thiết đã chờ hết connect timeout. Kiểm tra AS listener, port, pod readiness, firewall/reset, route.

**Kết nối không hoàn tất trong thời gian chờ:**

```text
java.net.SocketTimeoutException: Connect timed out
```

Có thể SYN packets bị drop, packet loss, firewall drop, dead endpoint, routing issue, proxy tunnel hoặc network blackhole. Không khẳng định nguyên nhân chỉ từ exception message.

**Host không resolve:**

```text
java.net.UnknownHostException: auth.example.com
```

Đây là lỗi DNS name resolution, không phải AS trả `active:false`.

### Kết luận chắc chắn duy nhất cho authentication

Không có **introspection response đã được xác minh**. Không được tạo `OAuth2AuthenticatedPrincipal` với `SCOPE_orders:read` từ exception.

## 7. Connection timeout không phải OAuth `active:false`

**AS phản hồi đúng chuẩn cho token không active:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Theo **RFC 7662**, AS đã nhận và xử lý một truy vấn introspection được xác thực, rồi kết luận token không active hoặc không cho RS biết trạng thái cụ thể. Lúc này RS **không cấp quyền**, thường xử lý credential không hợp lệ.

**Khi connection timeout:**

```text
HTTP client -> AS: không thiết lập được kết nối trước deadline
HTTP response: KHÔNG CÓ
OAuth body: KHÔNG CÓ
Token active state: UNKNOWN
```

**Không làm:**

```java
// SAI: biến lỗi transport thành kết luận OAuth không có bằng chứng.
catch (ResourceAccessException ex) {
    return principalWithReadScope();
}
```

Cũng không nên cứ timeout là “user hết phiên, bắt đăng nhập lại”; client không thể tự sửa kết nối RS→AS bằng refresh token.

## 8. So sánh opaque token với JWT trong tình huống AS không kết nối được

| Yếu tố | Opaque access token + RFC 7662 | JWT self-contained khi có trust keys hợp lệ |
|---|---|---|
| Nguồn xác minh trạng thái | AS remote call hoặc cache verified | JWT signature/claims validated locally |
| Connect timeout đến introspection endpoint | Có thể quyết định request chưa authenticated | Thường không xuất hiện trên mỗi request |
| Revocation | AS có thể biết gần thời gian thực; cache có lag | Thường cần cơ chế bổ sung để phát hiện thu hồi sớm |
| Lúc AS unavailable | Chỉ dùng verified cache còn hạn nếu policy cho phép, khác thì fail closed | Có thể vẫn validate JWT offline theo keys/claims/policy |
| Scope/audience | Từ introspection + RS enforcement | Từ validated JWT + RS enforcement |
| Token string có dạng JWT | Không tự đổi cơ chế nếu RS chọn introspection | Cần `JwtDecoder` và trust profile cụ thể |

Một opaque token **không có cấu trúc phải được client/RS tự decode**. Không “thử parse JWT” làm fallback khi AS timeout, trừ khi có **một phương thức xác minh token đã được đặc tả rõ** với issuer/audience/trust keys và quyết định kiến trúc đã duyệt. Một fallback bất ngờ có thể trở thành authentication bypass.

## 9. Tại sao timeout quá dài dễ gây mất khả dụng?

Giả sử throughput tới Resource Server là `λ=1000 req/s` và 25% request cần introspection mới. Nếu AS network không reachable, mỗi call giữ worker servlet trung bình `W=10s`:

```text
new introspection attempts per second = 1000 × 0.25 = 250 /s
approximate in-flight blocked calls     = 250 × 10 = 2,500
```

Công thức gần đúng theo **Little's Law: L ≈ λ × W** khi đủ điều kiện ổn định. Trong thực tế server có thread/pool limits và queues, hệ thống có thể quá tải sớm hơn.

Giảm connect timeout chỉ là **một biện pháp**:

- Giới hạn số requests đồng thời tới AS.
- Bật rate limit/backpressure đối với caller gửi nhiều token khác nhau.
- Cấu hình pool wait timeout, response timeout và overall deadline.
- Cân nhắc cache metadata đã xác minh với TTL bảo thủ.
- Sử dụng retry budget/circuit breaker để giảm retry storm.
- Scale AS và kiểm tra network topology/availability zones.

**Không chọn `connectTimeout` quá thấp chỉ để mọi request thất bại thật nhanh.** Quá thấp trong mạng thực tế có jitter có thể làm authentication failure tăng đột biến.

## 10. Default timeout của Spring Security không nên được giả định bất biến

Tài liệu **Spring Security 6.5** mô tả mặc định **connection timeout và socket/read timeout 30 giây mỗi loại** cho việc phối hợp với AS, và cho phép thay bằng `RestOperations` custom. Tuy nhiên:

- Default có thể khác khi bạn cung cấp HTTP client riêng.
- Version Spring Security 7.x cung cấp `RestClientOpaqueTokenIntrospector` với cơ chế client khác.
- Spring Boot/Spring Framework request factory có thể chọn backend dựa trên classpath.
- Pool/proxy/DNS/TLS có timeout độc lập.
- Config của app có thể ghi đè default thông qua bean hoặc DSL.

**Vì vậy phải đo timeout thực tế qua test và quan sát network latency**, không suy rằng “Spring luôn timeout 30 giây” trên mọi version.

### Cấu hình chỉ có endpoint/credentials

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${RS_INTROSPECTION_SECRET}
```

Properties trên **không tự mô tả riêng connect timeout**. Nếu cần kiểm soát timeout, hãy cấu hình HTTP client thực sự được `OpaqueTokenIntrospector` sử dụng. Không tự tạo một `RestTemplate` có timeout rồi bỏ nó ngoài bean graph.

## 11. `OpaqueTokenIntrospector` là ranh giới cần cấu hình

Interface Spring Security:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Interface rút gọn để minh họa, không phải class cần tự khai báo lại. Bước introspection phải:

1. Gọi AS endpoint HTTPS tin cậy, xác thực caller RS.
2. Gửi token theo RFC 7662; endpoint nhận `application/x-www-form-urlencoded` `token`.
3. Nhận HTTP response và kiểm schema `active`.
4. Nếu `active:false`, không tạo authenticated principal.
5. Nếu `active:true`, lấy metadata đã xác minh, áp issuer/audience/expiry/tenant policy.
6. Nếu lỗi kết nối/response không thể tin, **ném lỗi và không cấp quyền**.

### Cấu hình custom bean

```java
@Bean
OpaqueTokenIntrospector introspector(
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
    String uri,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
    String clientId,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
    String clientSecret
) {
    return SpringOpaqueTokenIntrospector
        .withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();
}
```

Builder trên là mẫu **introspector chuẩn**, **chưa minh họa set timeout tùy biến**. Khi muốn đặt timeout chắc chắn, phải cung cấp HTTP transport tùy chỉnh hoặc API cấu hình của version tương ứng.

## 12. Spring Security 6.5/7.0: `RestOperations` + timeout có kiểm soát

Một cách làm theo API Spring Security **6.5/7.0** là tạo `RestTemplate` có request factory với connect/read timeout và Basic authentication dành cho RS, rồi truyền vào constructor **`SpringOpaqueTokenIntrospector(String, RestOperations)`**.

Ví dụ **Spring Framework 6.1+ và Spring Security version có constructor này**:

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class IntrospectionTransportConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${security.introspection.uri}") String uri,
        @Value("${security.introspection.client-id}") String clientId,
        @Value("${security.introspection.client-secret}") String clientSecret
    ) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofMillis(500));
        factory.setReadTimeout(Duration.ofSeconds(2));

        var rest = new RestTemplate(factory);
        rest.getInterceptors().add((request, body, execution) -> {
            request.getHeaders().setBasicAuth(
                clientId, clientSecret, StandardCharsets.UTF_8
            );
            return execution.execute(request, body);
        });

        return new SpringOpaqueTokenIntrospector(uri, rest);
    }
}
```

Cấu hình application:

```yaml
security:
  introspection:
    uri: https://auth.example.com/oauth2/introspect
    client-id: orders-rs
    client-secret: ${RS_INTROSPECTION_SECRET}
```

### Điều được minh họa

- `SimpleClientHttpRequestFactory` giới hạn **TCP connect** và **socket read** ở mức mà transport hỗ trợ.
- `RestTemplate` là `RestOperations` do `SpringOpaqueTokenIntrospector` sử dụng.
- Interceptor đặt **HTTP Basic** cho **RS client credentials**, không dùng Bearer token đầu vào như Basic secret.
- `SpringOpaqueTokenIntrospector` xây dựng request introspection và phân tích `active`.
- Bean gắn vào Resource Server pipeline nếu Spring Security config sử dụng nó.

### Những điều cần review trước production

- `setConnectTimeout(Duration)` và `setReadTimeout(Duration)` phụ thuộc Spring Framework version; ở bản cũ API nhận số milliseconds.
- `SimpleClientHttpRequestFactory` dùng JDK `HttpURLConnection`, không tương đương client có pool/timeout per-stage đầy đủ. Nó không cung cấp mọi tính năng pool/TLS/total deadline của ứng dụng tải cao.
- **Cấu hình connect timeout này không bao trùm chắc chắn DNS hoặc SSL handshake.** Kiểm tra behavior qua network test.
- `RestOperations` phải tự thực hiện authentication với AS. Nếu dùng mTLS/private_key_jwt, **không mặc định dùng Basic**: chọn phương thức xác thực đúng contract.
- Validate `uri` cố định/HTTPS, TLS trust/hostname; không bỏ certificate verification.
- Không cho `RestTemplate` tự redirect Basic header/token sang host không tin cậy. Kiểm tra transport redirect policy.
- Cấu hình `SecurityFilterChain` phải bật `opaqueToken` và dùng bean này thực sự; nhiều beans cần qualifier/DSL rõ.
- Không log `clientSecret`, token hoặc request/response body.

**Số 500 ms/2s chỉ minh họa**. Giá trị thật phải từ network baselines và deadline SLO.

## 13. Kết nối HTTP với `RestTemplateBuilder` trong Boot

Tài liệu Spring Security 6.5 còn minh họa khả năng tạo `RestOperations` từ `RestTemplateBuilder` với Basic authentication, connect/read timeout, sau đó truyền vào introspector. Ví dụ cấu hình ngắn:

```java
// Minh họa cho Boot API có setConnectTimeout/setReadTimeout.
// Kiểm tra exact RestTemplateBuilder methods của Boot đang dùng.
@Bean
OpaqueTokenIntrospector introspector(
    RestTemplateBuilder builder,
    OAuth2ResourceServerProperties props
) {
    var opaque = props.getOpaquetoken();

    var rest = builder
        .basicAuthentication(opaque.getClientId(), opaque.getClientSecret())
        .setConnectTimeout(Duration.ofMillis(500))
        .setReadTimeout(Duration.ofSeconds(2))
        .build();

    return new SpringOpaqueTokenIntrospector(
        opaque.getIntrospectionUri(), rest
    );
}
```

Imports `RestTemplateBuilder` và `OAuth2ResourceServerProperties` cần được chọn theo Spring Boot version thực tế; một số builder APIs có thể được đổi tên khi nâng major version. Đoạn này là **một biến thể thay thế** mục 12, không đăng ký đồng thời hai `OpaqueTokenIntrospector` beans rồi kỳ vọng framework chọn đúng.

### Precedence quan trọng

| Phương án | Kết quả |
|---|---|
| Chỉ `spring.security.oauth2.resourceserver.opaquetoken` | Boot tạo introspector mặc định khi điều kiện phù hợp |
| Tạo `@Bean OpaqueTokenIntrospector` | Có thể thay default introspector của Boot |
| Chain chỉ định `.opaqueToken(opaque -> opaque.introspector(X))` | Chain dùng **X trực tiếp** |
| Có nhiều introspector beans | Dùng `@Qualifier`/explicit DSL để tránh ambiguous selection |
| Tạo một `RestTemplate` không truyền vào introspector | **Không có bảo đảm** timeout ấy được dùng |

**Bài test integration phải xác nhận request introspection thật sử dụng transport đã cấu hình**. Không chỉ assert bean tồn tại.

## 14. Spring Security 7.1+: `RestClientOpaqueTokenIntrospector`

Spring Security 7.1 giới thiệu **`RestClientOpaqueTokenIntrospector`**. Javadoc xác nhận constructor:

```java
RestClientOpaqueTokenIntrospector(
    String introspectionUri,
    RestClient restClient
)
```

và ghi rõ **`RestClient` được truyền vào phải tự thực hiện client authentication** khi gọi introspection.

Mẫu cấu hình:

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Bean
OpaqueTokenIntrospector introspectorWithRestClient(
    IntrospectionSettings cfg
) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(cfg.connectTimeout());
    factory.setReadTimeout(cfg.readTimeout());

    RestClient http = RestClient.builder()
        .requestFactory(factory)
        .defaultHeaders(headers -> headers.setBasicAuth(
            cfg.clientId(), cfg.clientSecret(), StandardCharsets.UTF_8
        ))
        .build();

    return new RestClientOpaqueTokenIntrospector(
        cfg.introspectionUri().toString(), http
    );
}
```

`IntrospectionSettings` là **typed configuration class giả định**, cần được tự định nghĩa và bind (URI, client ID, secret, timeouts) theo `@ConfigurationProperties`. Đoạn này là một **phương án thay thế** cho mục 12–13. Dùng đúng Spring Security **7.1+**; không copy vào bản chưa có class.

### Vì sao vẫn phải kiểm tra request factory?

`RestClient` có thể chọn backend tùy classpath (Apache HttpClient, JDK HttpClient, Jetty...), vì vậy **timeout behavior không được suy từ tên `RestClient`**. Mẫu trên **chỉ rõ request factory** để minh họa connect/read limits, nhưng ở production có thể cần một client pooled với pool-acquisition, connection TTL, overall deadline riêng.

## 15. `SecurityFilterChain` phải sử dụng đúng introspector

Một cấu hình filter chain rõ ràng:

```java
import static org.springframework.http.HttpMethod.GET;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

**Ý nghĩa:**

- Request thiếu Bearer thường không cần kết nối introspection.
- Có Bearer thì RS dùng bean `introspector` có timeout đã cấu hình.
- AS xác nhận `active:true` mới có principal/authorities.
- HTTP `hasAuthority("SCOPE_orders:read")` chỉ là coarse-grained authorization: issuer/audience/tenant/object ACL còn phải kiểm tra.
- Nếu introspection kết nối thất bại, handler nghiệp vụ **không được chạy**.
- Không cấu hình một route `permitAll()` dự phòng chỉ vì AS bị lỗi.

**Đừng nghĩ `@Bean` tự bảo đảm mọi route dùng đúng HTTP client.** Test nhiều `SecurityFilterChain`, `@Order`, `securityMatcher`, multiple introspectors và custom DSL override.

## 16. Thiết lập deadline từ latency SLO thay vì chọn số tùy tiện

Một API có SLO end-to-end 600 ms tại p99 **không nên** dành 500 ms cho connect rồi 2 giây cho read mà không có giới hạn toàn cục; chỉ riêng authentication đã có thể phá SLO.

### Phân rã budget minh họa

```text
API request target:                  600 ms
HTTP edge + filters + dispatch:       30 ms
Introspection allowed total budget:  160 ms
  - DNS/pool/connect/TLS budget:       80 ms
  - HTTP response and parse budget:    60 ms
  - scheduling/variance margin:        20 ms
Domain service + DB:                 300 ms
Response serialization/network:       60 ms
Safety margin:                        50 ms
TOTAL:                               600 ms
```

**Đây là số minh họa, không phải cấu hình production**. Đối với liên vùng (cross-region) hoặc AS latency cao, budget 160 ms có thể quá thấp. Dựa trên:

1. Distribution latency của RS→AS theo region/AZ, network path và peak load.
2. Tỷ lệ keep-alive reuse vs cold connection.
3. DNS/proxy/TLS handshake p95/p99.
4. SLO API và service dependencies khác.
5. Rate of false authentication unavailability do timeout quá chặt.
6. Security requirements về revocation/cache.

### Quy tắc

**Total introspection deadline phải là budget hữu hạn**, và mọi sub-timeouts + retries không được bỏ qua budget đó.

Nếu chọn connect timeout 250 ms nhưng remaining end-to-end budget chỉ 90 ms, **một request mới nên dừng sau ≤90 ms theo deadline chính sách**; không chờ đủ 250 ms chỉ vì property cố định.

## 17. Liên hệ giữa per-attempt timeout và overall deadline

Giả sử có tối đa 2 attempts:

```text
connect timeout per attempt = 300 ms
read timeout per attempt    = 700 ms
retry backoff               = 100 ms
maximum retry attempts      = 2
```

Một upper bound đơn giản **bỏ qua DNS/TLS/queue** là:

```text
worst_case ≈ 2 × (300 + 700) + 100 = 2,100 ms
```

Điều này **không** bảo đảm thực tế ≤2.1 s, vì còn các giai đoạn ngoài timeout và một số timeout chỉ giới hạn thời gian chờ từng lần đọc.

### Dùng overall deadline

```text
deadline_at = monotonic_now() + request_budget

attempt 1:
  remaining = deadline_at - now()
  use min(configured per-stage timeouts, remaining)
  if verified active/inactive -> finish
  if transient connection error -> maybe retry only if budget remains

attempt 2:
  check remaining BEFORE connect
  if no remaining -> fail closed (unknown)
```

Pseudocode minh họa; cần HTTP client thực sự có **call timeout/cancellation** phù hợp. Một `Future.get(timeout)` ở thread khác **không bảo đảm hủy được socket/network operation** trừ khi transport hỗ trợ cancellation. Không dùng thread pool vô hạn để bọc blocking HTTP call trong một timeout bề ngoài.

## 18. Connection timeout của pool không phải TCP connect timeout

Khi sử dụng Apache HttpClient/Netty/connection pool:

```text
request -> wait for idle connection slot
            ├── pool exhausted: acquisition timeout
            └── slot available
                    ├── connection reused: skip TCP handshake
                    └── new connection: connect timeout applies
```

**Pool acquisition timeout** xuất hiện khi quá nhiều request đồng thời, connection leak hoặc pool size quá nhỏ. TCP connect timeout thấp không giải quyết queue chờ trong pool.

### Các giới hạn cần cân nhắc

| Giới hạn | Tác dụng |
|---|---|
| `max_connections_total` | Không để HTTP client mở vô hạn sockets |
| `max_connections_per_route` | Giới hạn tới AS endpoint/host |
| `pending_acquire_timeout` | Không treo lâu chờ một connection rảnh |
| `connect_timeout` | Giới hạn thiết lập TCP connection mới |
| `response_timeout` | Giới hạn chờ server/data |
| `connection_idle_ttl` | Giảm reuse stale connections |
| `request_total_deadline` | Buộc toàn bộ lời gọi kết thúc trong budget |

**Không sao chép một đoạn Apache HttpClient builder bất kỳ**: tên API timeout/connect/lease thay đổi theo HttpClient 4.x/5.x minor versions. Chọn một client backend, kiểm tra Javadoc tại phiên bản dự án và test đúng các timeout đã đặt.

### Security implication

Pool cạn do token flood có thể ảnh hưởng **mọi request hợp lệ**. Rate limit và concurrency cap đặt trước dependency giúp tránh resource exhaustion; nhưng không được coi “không còn connection” là token active.

## 19. DNS lookup: một điểm mù khi chỉ đặt connect timeout

Một FQDN như `auth.example.com` cần DNS resolution. Với HTTP client khác nhau:

- Một kết nối mới có thể phải tra DNS trước connect.
- DNS có thể cache kết quả ở JVM/OS/resolver.
- Kết quả có thể là nhiều địa chỉ IPv4/IPv6.
- DNS server có thể timeout hoặc trả NXDOMAIN.
- HTTP client có thể thử nhiều IP/route.
- Proxy có thể thực hiện DNS resolution thay RS.

**Một số JVM/network API không giới hạn toàn bộ DNS lookup bằng TCP connect timeout.**

### Quan sát chẩn đoán

```text
AS hostname: auth.example.com
DNS success rate: ?
DNS lookup p99: ?
Resolved IP family/address: ?
Connection attempt target: ?
TCP connect p99: ?
```

Không đưa danh sách IP chi tiết vào public error body; telemetry nội bộ phải tuân thủ chính sách về thông tin hạ tầng.

### Hành động

- Dùng DNS resolver ổn định và có SLO.
- Kiểm soát cache TTL và quy tắc thay IP, không hardcode địa chỉ IP AS tĩnh rồi quên certificate/SNI.
- Ưu tiên region-local AS endpoint khi contract cho phép.
- Khi DNS lỗi: **unknown validation**, fail closed; không retry lookup vô hạn.
- Test DNS stale/wrong resolution/IPv6 blackhole riêng với TCP connect timeout.

## 20. TLS handshake và xác minh hostname

Sau khi TCP connection được thiết lập, AS introspection qua HTTPS còn phải hoàn tất TLS handshake.

Các lỗi phổ biến:

| Lỗi | Khả năng nguyên nhân | Hành động |
|---|---|---|
| TLS handshake timed out | AS/proxy không phản hồi TLS hoặc packet loss | Kiểm tra network, TLS latency budget |
| `SSLHandshakeException` | Certificate/trust, protocol hoặc client cert | Sửa trust store/cert/AS config |
| Hostname mismatch | Cert không khớp FQDN | Sửa certificate/URI/SNI |
| mTLS client cert expired | RS không còn credential hợp lệ | Rotate credential theo AS contract |
| HTTP 401 từ introspection endpoint | AS từ chối RS caller credentials | Không suy token hết hạn |

**Không dùng insecure `trustAllCertificates` hoặc disable hostname verification** để “sửa” connection timeout/SSL error. Đây là đường làm lộ **Bearer token đầu vào và RS introspection credential**.

### Kiểm soát giới hạn

- Client HTTPS phải xác minh **certificate chain và hostname**.
- Endpoint cố định bằng trusted configuration; không lấy URI introspection từ token/header.
- Cấu hình TLS handshake timeout nếu backend hỗ trợ, cùng overall deadline.
- Giới hạn redirect/credential forwarding tới host lạ.
- Nếu AS dùng mTLS, quản lý key/cert riêng của RS.
- Mọi lỗi TLS đều **không tạo `OAuth2AuthenticatedPrincipal`**.

## 21. HTTP read timeout khác AS xử lý token chậm

Nếu TCP/TLS thành công, AS có thể mất thời gian đọc token store, kiểm revocation hoặc phát hành response. Khi vượt response/read timeout:

```text
TCP connected:       yes
TLS established:     yes
HTTP POST sent:      yes
AS response received: no, or incomplete
Result:              unknown
```

**Không gọi đây là connect timeout** trong monitoring. Có thể bottleneck là AS database/query, overloaded worker threads, network response hoặc HTTP proxy.

### Phân loại

- `connect_timeout`: lỗi thiết lập connection.
- `read_timeout`: chờ dữ liệu từ connection đã mở.
- `total_deadline_exceeded`: tổng thời gian xác thực đã vượt budget.
- `as_http_5xx`: AS có response server error; không đồng nghĩa timeout.
- `as_http_401`: introspection caller authentication failure, không phải token invalid.
- `token_inactive`: AS trả `200 {"active":false}` theo RFC 7662.

Chúng đều có thể khiến request **không được cấp quyền**, nhưng cần **metrics và runbook khác nhau**.

## 22. HTTP response errors và OAuth token state

Theo RFC 7662, một cuộc gọi introspection được phép thành công với:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": true, "scope": "orders:read", "aud": "orders-api"}
```

hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Trong khi:

```http
HTTP/1.1 401 Unauthorized
```

**ở AS introspection endpoint** có thể là lỗi **RS credentials để gọi AS**, không được tự kết luận client access token inactive.

| RS → AS outcome | Token state RS biết? | Hành động RS |
|---|---|---|
| AS 200, `active:true`, metadata đúng contract | Verified active | Tiếp tục scope/domain authorization |
| AS 200, `active:false` | Verified inactive | Không cấp quyền |
| TCP connect timeout | **Unknown** | Fail closed, dependency classification |
| DNS error | Unknown | Fail closed |
| TLS error | Unknown | Fail closed |
| HTTP read timeout | Unknown | Fail closed |
| HTTP 401 RS credential sai | Unknown về caller token | Fix RS/AS client authentication |
| HTTP 429/5xx | Unknown | Throttle/retry budget, không cấp quyền |
| Malformed `active`/JSON | Không có kết luận tin cậy | Reject, protocol error |

**`active:false` là dữ liệu OAuth do AS cung cấp; connection timeout là lỗi transport không mang dữ liệu OAuth.** Đây là ranh giới ngữ nghĩa quan trọng nhất của bài.

## 23. Connection timeout và response HTTP phía client: 401 hay 503?

Một request của client tới RS có thể nhận:

- **401 Unauthorized** vì thiếu Bearer credential.
- **401 `invalid_token`** khi AS xác nhận token inactive.
- **403 Forbidden** khi token active nhưng thiếu scope/ACL.
- **503 Service Unavailable** (nếu thiết kế custom error mapping) khi RS không thể xác minh token vì AS network outage.

**Không có cam kết rằng Spring Security mặc định map mọi `ResourceAccessException` thành HTTP 503.** Trong nhiều pipeline, lỗi introspection có thể bị gói thành authentication failure và trả mã theo entry point. Muốn client nhận 503 thay vì 401 trong dependency outage, cần:

1. Phân loại exception của **transport** tại introspector/adapter.
2. Giữ token invalid và AS unknown là hai error classes khác nhau.
3. Kết nối error handler/`AuthenticationEntryPoint`/filter phù hợp.
4. Không tiết lộ internal URLs, secret, raw token.
5. Integration test status và `WWW-Authenticate`.
6. Không cấp authenticated principal như “fallback”.

### Vì sao phân biệt hữu ích?

Nếu client nhận 401 khi AS tạm ngừng, nó có thể xóa session hoặc refresh vô hạn. Một 503 có thể giúp retry có budget, nhưng **không được công bố availability chi tiết hơn security policy cho phép**. Status policy là quyết định thiết kế, **không thay tính đúng đắn của authorization**.

## 24. Fail closed nhưng không gộp “unknown” vào “invalid”

Xét ba loại kết luận:

```mermaid
flowchart TD
    T["Bearer T arrives"] --> I["Introspect via trusted AS or valid verified cache"]
    I --> Q{"Có kết quả đã xác minh?"}
    Q -- "Không: connect/read/DNS/TLS/error" --> U["UNKNOWN"]
    Q -- "Có" --> V{"active=true và resource policy đúng?"}
    V -- "Không" --> N["VERIFIED INVALID / POLICY DENIED"]
    V -- "Có" --> A["VERIFIED ACTIVE"]
    U --> D["FAIL CLOSED: no principal, dependency error"]
    N --> E["DENY: token invalid or insufficient policy"]
    A --> Z["Check scope, audience, tenant & ACL"]
```

**Không được làm:**

```java
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "temporary-user",
        Map.of("sub", "anonymous"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
```

Đây là **authentication bypass**; bất kỳ kẻ tấn công nào cũng có thể gửi token tùy ý đúng lúc AS gặp sự cố để có quyền.

### Cũng không nên gán token inactive khi AS timeout

```text
timeout != AS returned {"active":false}
timeout != expired
timeout != revoked
timeout != no token
```

Trong telemetry phân biệt `dependency_unknown` khỏi `invalid_token`. **Cả hai không được truy cập tài nguyên** khi không đủ điều kiện xác thực.

## 25. Retry: khi nào hữu ích và khi nào gây thảm họa?

Một retry ngắn có thể hữu ích nếu lỗi là kết nối tạm thời và có nhiều endpoint AS HA. Nhưng retry phải tuân thủ **authentication deadline** và không làm AS quá tải.

### Công thức tải

Giả sử:

```text
API requests = 8,000 / giây
Introspection miss rate = 25%
Initial AS calls = 2,000 / giây
Max attempts = 3 (1 initial + 2 retries)
Potential AS calls = 6,000 / giây
```

Con số này chưa tính client retry, middleware retry, mesh retry, DNS fallback, circuit breaker half-open, và caller gửi nhiều token unique.

### Khi nào cân nhắc retry?

- Connection timeout/reset là transient **sau khi đã xác định dependency error**.
- Có **remaining budget** cho request.
- AS HA endpoint/route hợp lệ và retries có tác dụng.
- Có jitter/backoff nhỏ, giới hạn attempts và **global retry budget**.
- AS không đang báo overload rõ ràng mà mình vẫn tiếp tục tăng tải.
- Quan sát retries per request / amplification ratio.

### Khi nào không retry?

- AS đã trả `active:false`.
- Token sai issuer/audience/scope theo policy.
- RS credentials bị từ chối (HTTP 401) cho đến khi được sửa.
- AS trả lỗi schema/protocol mang tính ổn định.
- Không còn overall request budget.
- Circuit breaker đã mở vì dependency outage.
- Token request bị chặn bởi local rate limit.

**RFC 7662 dùng POST introspection**. Cần xem xét transport retry và tính idempotent của endpoint theo AS contract; introspection thường là **read-like operation** nhưng không được suy rằng mọi intermediary có thể replay an toàn (mTLS, nonce, monitoring, side effects, quotas).

## 26. Circuit breaker và bulkhead không quyết định token hợp lệ

**Circuit breaker** giúp giảm traffic tới AS khi tỷ lệ lỗi mạng quá cao, không phải cơ chế xác minh token.

```text
CLOSED:
  AS calls allowed, collect outcomes

OPEN:
  reject new introspection attempts quickly
  do NOT grant authority
  verified cache allowed only by explicit TTL policy

HALF_OPEN:
  limited probe attempts
  allow real tokens only after valid verified result
```

**Bulkhead** giới hạn concurrent calls:

```text
max_concurrent_introspections = K
additional_queue_limit       = Q
pool_wait_deadline            = bounded
over_limit                    = reject/fail closed
```

Giá trị `K`/`Q` phụ thuộc throughput, AS capacity và p95/p99 latency; không có con số universal.

### Không để token inactive làm mở circuit

Một AS phản hồi nhanh `{"active":false}` cho token rác **là hoạt động đúng**, không phải AS outage. Circuit breaker cần đo **transport errors/5xx/timeouts**, tránh đếm mọi 401 do token invalid làm health dependency suy giảm và gây DoS theo token flood.

### Thực thi with resilience framework

`Resilience4j` hoặc tương đương có thể wrap `OpaqueTokenIntrospector`, nhưng cần:

- Chỉ wrap đúng bean được Resource Server dùng.
- Phân loại exceptions/outcomes.
- Xác định timeout/cancellation semantics của blocking client.
- Cấu hình concurrency theo thread pool.
- Đảm bảo lỗi vẫn propagate, **không có principal fallback**.
- Test state transitions khi AS hồi phục.

Đừng thêm `@CircuitBreaker(fallbackMethod="allowUser")`.

## 27. Caching introspection: tối ưu latency với chi phí revocation lag

Theo RFC 7662, RS **có thể cache introspection response** để giảm tải; đổi lại thông tin trạng thái token có thể không còn mới.

### Ví dụ

```text
10:00:00  T introspect -> active:true, exp=10:10, cache positive 30s
10:00:05  AS revoke T
10:00:20  RS cache hit -> vẫn có thể xem active:true
10:00:30  Cache TTL hết
10:00:31  RS gọi AS -> active:false
```

**Connection timeout không phải lý do tự gia hạn cache TTL.** Nếu AS unreachable lúc 10:00:31, trạng thái không thể xác minh; RS không thể kết luận token vẫn valid vì một response đã hết hạn chính sách.

### Điều kiện của cache dương

- Metadata từng được **AS tin cậy** xác minh.
- TTL dương hữu hạn theo threat model, không vượt `exp` tin cậy.
- Scope, audience, issuer, tenant/resource context vẫn phù hợp.
- Cache key phân vùng theo AS/RS policy khi response có thể phụ thuộc RS caller context.
- Không dùng raw access token làm shared cache key hoặc metrics label; cân nhắc HMAC fingerprint với key bảo vệ riêng.
- Cache không biến `active:false` hoặc timeout thành `active:true`.
- Sender-constrained tokens (mTLS/DPoP) vẫn cần verify sender proof **ở request hiện tại**.
- Object ACL, tenant membership có thể cần freshness/invalidation độc lập.

### Công thức TTL tham khảo

```text
remaining_token_lifetime = trusted_exp - trusted_now
positive_cache_ttl = max(0, min(
    max_policy_ttl,
    remaining_token_lifetime - clock_skew_safety
))
```

Nếu AS không cung cấp `exp`, phải có hợp đồng cho lifetime/TTL; không đặt cache vô hạn. **Thời gian cache ảnh hưởng revocation SLO**, là trade-off bảo mật được phê duyệt chứ không chỉ tuning performance.

## 28. Connection timeout trong môi trường multi-region

Một RS ở region A có AS ở region B có thể trải qua cross-region RTT, peering outages hoặc firewall/network policy.

### Một thiết kế có cân nhắc

```mermaid
flowchart LR
    R["Resource Server region A"] --> E["Trusted AS endpoint / service discovery"]
    E --> A["AS replica in region A"]
    E --> B["AS replica in region B"]
    A --> S["Shared, consistent token status"]
    B --> S
```

Chỉ sử dụng AS replicas/endpoints **khi chúng được phép introspect cùng token theo hợp đồng** và có semantics nhất quán về revocation, audience, caller permissions.

### Không chuyển AS tùy ý để “né timeout”

- Opaque token không tự khai issuer đáng tin.
- Một AS khác có thể không biết token hoặc có policy khác.
- Token state replication có thể chậm.
- Failover có thể làm introspection trả `active:false` không phải vì token hết hạn mà vì replica thiếu state.
- Thử token lần lượt vào mọi AS có thể làm rò token và vi phạm phân vùng trust.
- DNS failover không tự sửa AS credentials/TLS trust/hostname.
- Khi cache/AS replica không nhất quán, cần SLO về revocation propagation.

**HA phải bảo vệ cùng trust domain**, không làm downgrade xác thực.

## 29. Observability: đo đúng tầng bị timeout

Một số metrics hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `introspection_connect_timeout_total` | Số lần không kết nối kịp |
| `introspection_dns_error_total` | Lỗi resolve AS |
| `introspection_tls_failure_total` | TLS/hostname/trust error |
| `introspection_pool_acquire_timeout_total` | Không lấy được connection từ pool |
| `introspection_read_timeout_total` | Connection có nhưng chờ response quá lâu |
| `introspection_total_deadline_total` | Vượt end-to-end introspection budget |
| `introspection_http_5xx_total` | AS trả HTTP server errors |
| `introspection_verified_inactive_total` | AS trả valid `active:false` response |
| `introspection_latency_seconds` | Latency histogram p50/p95/p99 |
| `introspection_inflight` | Concurrent calls |
| `introspection_retry_total` | Retry amplification |
| `introspection_cache_hit_ratio` | Hiệu quả cache |
| `token_revocation_enforcement_delay` | Revocation propagation đến RS thực |

**Metric names mang tính gợi ý**, không bắt buộc Spring/AS cung cấp sẵn. Quan trọng là **labels thấp cardinality**, phân loại theo AS logical ID/region/operation, không token/`sub`/full URLs.

### Structured audit event

```json
{
  "event": "oauth.introspection.failure",
  "resource_server": "orders-api",
  "as_id": "auth-main",
  "failure_type": "connect_timeout",
  "attempt": 1,
  "duration_ms": 503,
  "result": "unknown",
  "request_id": "req-d13f"
}
```

**Không đưa** raw `Authorization: Bearer`, HTTP Basic RS credentials, `token=...` form body, cookies, signed JWT/client assertions hoặc principal map vào logs. Nếu cần correlation, dùng request ID ngẫu nhiên và sampling/pseudonymization theo chính sách.

### Cẩn trọng với sampling

Một đợt outage ngắn có thể bị sampling bỏ sót. Hãy đếm lỗi/latency bằng metrics aggregate, dùng traces đã redaction và chỉ sampling payload **không có credentials**.

## 30. Runbook chẩn đoán connection timeout

### Bước A — Xác nhận lỗi thực sự thuộc connection establishment

```text
Is bearer present at RS?
  no -> missing credential; not AS connect timeout
  yes -> check introspector invocation and outcomes

Did AS return an authenticated RFC 7662 response?
  yes -> active true/false, resource policy
  no -> transport / AS HTTP / parsing failure classification
```

### Bước B — Xác định tầng nào bị lỗi

1. DNS hostname có resolve đúng trong runtime/pod/network namespace không?
2. Lỗi xảy ra trên cold connection hay keep-alive reused connection?
3. Địa chỉ/port AS từ trusted config có đúng không?
4. Network route/security groups/firewall/egress policy có thay đổi không?
5. AS listener/pod/service proxy/load balancer có healthy không?
6. TCP connect time histogram hay SYN retransmissions có tăng không?
7. Connection pool có cạn/connection leak không?
8. TLS handshake và CA/cert/hostname có đúng không?
9. AS application/database có chậm trả response không?
10. HTTP client backend/version có thật sự dùng timeout properties đã đặt không?

### Bước C — Hành động an toàn

- Fix AS/network topology/credentials/trust, không disable TLS verification.
- Giảm retry storm, tăng hữu hạn concurrency capacity theo chứng cứ.
- Điều chỉnh connect timeout theo latency data và deadline budget.
- Nếu cần cache, phê duyệt TTL/revocation SLO, không stale-while-error vô hạn.
- Đảm bảo unknown requests fail closed; không tăng `permitAll()`.
- Theo dõi AS hồi phục, cache expiry và auth outcomes.
- Rollback một config transport lỗi về **policy an toàn đã kiểm chứng**, không về fake introspector.
- Không debug bằng cách ghi raw tokens hay copy production secrets vào ticket.

## 31. Chiến lược kiểm thử: chia thành bốn lớp

Một bài test **chỉ mock `OpaqueTokenIntrospector`** không chứng minh connect timeout đã được cấu hình đúng. Cần phân biệt:

| Tầng test | Công cụ ví dụ | Bằng chứng |
|---|---|---|
| **Pure policy unit test** | JUnit/Mockito | Timeout exception không dẫn tới principal/authority |
| **Spring filter integration** | MockMvc + raw Bearer + test introspector | Bean wiring, authorization, handler không chạy khi auth fail |
| **HTTP transport integration** | Local AS stub + client factory / network fault injector | Connect/read/pool timeout được áp dụng trên network |
| **System/chaos test** | Staging AS, proxy/network policy, test traffic | Deadline, HA, bulkhead, retry, cache, revocation, telemetry |

### Ba mục tiêu đo độc lập

1. **Correctness:** Không bao giờ cho phép token chưa xác minh hoặc policy sai.
2. **Timing:** Timeout thực tế nằm trong budget theo test conditions.
3. **Availability:** Lượng tải lỗi không làm cạn worker threads/connection pool và hệ thống hồi phục khi AS ổn định.

**Không trộn ba mục tiêu thành một assertion `status().isUnauthorized()`**: một API có thể từ chối an toàn nhưng vẫn treo 30 giây, hoặc trả 503 nhanh nhưng vẫn chạy side effects.

## 32. Kiểm thử connection timeout đúng nghĩa

### Test sai thường gặp

Khởi động test tới một cổng localhost không có listener:

```text
http://127.0.0.1:59999/introspect
```

Nhiều hệ điều hành sẽ báo **`Connection refused` gần như ngay lập tức**, **không chờ** `connectTimeout`. Nếu test chỉ assert exception và thời gian `<1s`, nó **không chứng minh connect timeout hoạt động**.

Một server TCP đã **accept** kết nối nhưng cố tình không gửi HTTP response chủ yếu kiểm tra **read/response timeout**, không phải TCP connect timeout.

### Cách kiểm tra đúng trong môi trường kiểm soát

- Dùng network fault injector ở namespace/container test có thể mô phỏng SYN không được hoàn tất hoặc outbound connection bị **DROP** có kiểm soát.
- Đảm bảo kết nối mới, không dùng pooled/keep-alive socket cũ.
- Xác nhận DNS đã resolve ổn định và TLS chưa đến giai đoạn handshake.
- Bắt đầu đo bằng monotonic timer quanh HTTP operation.
- Kiểm tra exception category/stage từ transport và duration trong phạm vi dung sai đã định.
- Có **outer test deadline** để không treo test runner nếu timeout property không có hiệu lực.
- Cleanup network rules/fault injector trong `finally`/test teardown.
- Chỉ dùng **synthetic token/credentials** và AS test endpoint.

### Test case pseudocode

```text
Given:
  test hostname/IP resolved to a controlled route
  TCP SYN packets to AS test IP:port are silently dropped
  HTTP client connectTimeout = 300ms
  no reused pooled connection
  outer test deadline = 3s

When:
  OpaqueTokenIntrospector.introspect("synthetic-token")

Then:
  invocation fails with a transport/connect-timeout category
  elapsed time approximates configured connect budget
    (within OS/JVM/network tolerance, not an exact millisecond)
  no OAuth2AuthenticatedPrincipal is returned
  no SCOPE_orders:read is granted
  no business handler side effect
  structured metric records connect_timeout, not token_inactive
```

**Lưu ý:** Không chọn public IP “có thể blackhole” làm test fixture, không tùy tiện sửa firewall production. Một backend HTTP có thể bao gồm DNS, proxy hay OS TCP timeout khác cấu hình, nên test phải ghi **client version, JVM, OS và request factory**.

## 33. Kiểm thử read timeout: AS accept TCP nhưng không trả lời

Khác với connect timeout, test này có thể được mô phỏng bằng một **local TCP server** (hoặc AS stub) chấp nhận kết nối rồi cố tình không gửi response.

```text
Client connects -> success
Server accepts TCP connection -> success
Client sends HTTP POST /introspect
Server reads/request held open; sends no response
After configured response/read timeout:
    HTTP client throws read timeout
```

**Điều chứng minh:**

- `connectTimeout` không phải cơ chế quyết định khi TCP đã được thiết lập.
- `readTimeout`/`responseTimeout` là budget cần thiết.
- Spring Resource Server không được tạo principal từ một request chưa có kết quả.
- Traces phân loại `read_timeout`, không đánh nhãn `connect_timeout`.

### Hai biến thể cần test

**Không gửi byte nào:** AS nhận request nhưng chậm tạo response; dễ phát hiện bằng response timeout.

**Drip response:** AS gửi từng mẩu response trước khi read timeout chạm ngưỡng, nhưng hoàn tất sau rất lâu. Đây là cách phơi bày sự khác biệt giữa **read-idle timeout** và **total deadline**.

```text
server sends 1 byte every 400 ms
read-idle timeout = 500 ms
total request budget = 1500 ms

Without overall deadline:
    response might continue much longer than 1500 ms.
```

Phải kiểm tra backend thực tế, bởi `responseTimeout` ở một thư viện có semantics khác `Socket#setSoTimeout`. Không giả định mọi read timeout là idle-timeout hoặc hard cap mà không đo.

## 34. Kiểm thử Spring Security pipeline: không có principal khi AS không kết nối

Một test `MockMvc` có thể thay introspector bằng mock ném lỗi để đảm bảo **filter không cho controller chạy**. Nó kiểm tra **wiring/security behavior**, **không kiểm tra TCP timeout thật**.

```java
// PSEUDOCODE: cần Spring Test context, Mockito, controller fixture,
// @MockitoBean hoặc TestConfiguration tương thích với Boot version.

@Test
void authDependencyFailureNeverRunsOrdersHandler() throws Exception {
    when(introspector.introspect("opaque-test-token"))
        .thenThrow(new OAuth2AuthenticationException(
            new OAuth2Error(
                "temporarily_unavailable",
                "Introspection dependency unavailable",
                null
            )
        ));

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer opaque-test-token"))
        .andExpect(result -> {
            int status = result.getResponse().getStatus();
            assertThat(status).isBetween(400, 599);
        });

    verify(introspector).introspect("opaque-test-token");
    verify(orderService, never()).readOrder(anyString());
}
```

**Không ép status chính xác trong ví dụ tổng quát** vì entry point và AS-outage error mapping phụ thuộc application. Bài test application thật phải assert **mã contract thực tế** (ví dụ 503 nếu custom mapping, hoặc security entry-point status được chấp thuận) và nội dung `WWW-Authenticate` nếu phù hợp.

**`@MockitoBean` và các helper `orderService`, `assertThat`** chỉ là placeholders trong skeleton test, không phải đoạn runnable độc lập. Một số phiên bản Spring Boot dùng annotation mocking khác.

### Test no-token khác test timeout

```text
Request: no Authorization header
Expected:
  protected Bearer route -> usually 401
  introspector calls = 0
  AS connection attempts = 0
```

Nếu không có Bearer, không nên khởi tạo lời gọi introspection chỉ để trả 401. **Missing token không phải connect timeout**.

## 35. Mock AS responses: kiểm thử phân loại lỗi

Cần có **một test AS stub** phục vụ request introspection sau khi TLS/connection đã thiết lập. Dùng các outcomes:

| AS mock outcome | Kết quả cần kiểm tra |
|---|---|
| `200 {"active":true,"scope":"orders:read"}` | Principal hợp lệ khi metadata/policy đủ |
| `200 {"active":false}` | Token inactive; **không** dependency error |
| `200 {"active":"true"}` | Sai type; **không** được coerce thành valid |
| HTTP 401 do RS Basic client secret sai | Caller credential failure, không mặc định user token expired |
| HTTP 429 | Rate limit; có bounded backoff hoặc deny |
| HTTP 500/503 | Dependency unknown, fail closed |
| JSON lỗi/truncated body | Protocol/decode unknown |
| AS accept TCP nhưng không trả | Read timeout |
| Proxy trả error | Proxy/dependency failure, không token state |
| TLS handshake fail | Trust/transport error |

### Với `active:true`

Hãy bổ sung test `aud`, `iss`, `exp`, `scope`, `tenant_id` theo AS–RS contract. Chỉ nhận `active:true` không tự chứng minh token dành cho Orders API hoặc có quyền trên một Order cụ thể.

### Các trường hợp AS trả 200 nhưng body chậm

- Valid JSON đến sau `total_deadline`: không tự “khôi phục” response để cho phép request đã bị hủy.
- Không được thực thi domain handler hai lần do retry timeout.
- Response cũ đến sau khi user/token bị revoke: policy freshness vẫn phải được kiểm tra.
- Không cache một partial/malformed response.

## 36. Thí nghiệm chịu lỗi có kiểm soát

Trong staging, một test matrix nhỏ nhưng có giá trị:

| Fault injection | Lớp bị tác động | Kết quả cần đạt |
|---|---|---|
| DNS NXDOMAIN/timeout | Resolver | Fail closed, phân loại DNS |
| TCP SYN drop | Connection establishment | Connect timeout, finite duration |
| Immediate RST/refused | TCP listener | Connection refused nhanh, không gán connect timeout sai |
| AS accept rồi stall | HTTP response | Read timeout |
| Chậm TLS handshake | TLS | Handshake/deadline, không bỏ TLS verification |
| Certificate sai hostname | TLS trust | SSL failure, không dùng trust-all |
| Connection pool bị cạn | HTTP client pool | Bounded acquisition/queue |
| AS HTTP 429 | AS throttling | Không retry storm |
| AS HTTP 500 | AS failure | Unknown, fail closed |
| AS `active:false` | OAuth state | Deny invalid, không mở circuit như AS down |
| AS revoke T trong positive cache TTL | Cache freshness | Đo revocation lag theo SLO |
| AS hồi phục | Dependency recovery | Circuit breaker half-open trở lại an toàn |

### Ba điều kiện thí nghiệm

1. **Synthetic test credentials**: không gửi production access tokens hay Basic secrets vào network fault lab.
2. **Bounded experiment time**: có outer test timeout và rollback network controls.
3. **Conclusive assertions**: trạng thái auth, side effects, calls, timeout category và duration, không chỉ một HTTP 5xx.

Khi test circuit breaker, **không sử dụng việc AS trả `active:false` để mô phỏng outage**. Điều đó là hoạt động hợp lệ của AS khi token không active.

## 37. Case study: firewall đổi sang DROP khiến RS treo

**Bối cảnh:** Orders Resource Server chạy ở region A. Sau khi triển khai network policy mới, AS port 443 từ một số pods bị silently dropped. Token hợp lệ vẫn tồn tại trong AS nhưng các lần introspection mới không kết nối được.

### Triệu chứng

```text
Before:
  AS TCP connect p99: 25 ms
  Introspection p99:   90 ms

After:
  Connect timeout configured: 5,000 ms
  API latency spikes near/above 5,000 ms
  No AS HTTP 200 active:false response for affected requests
  Worker threads accumulating; queue growing
```

Số liệu là **case study giả định**, không phải benchmark của framework.

### Hai cách xử lý sai

- Thêm `catch (Exception) return principalWithReadScope()` để giữ API available.
- Bỏ `oauth2ResourceServer` hoặc đổi protected routes thành `permitAll()`.

Cả hai tạo **authentication bypass** đúng lúc AS gặp sự cố.

### Cách xử lý đúng

1. Xác minh network policy/SYN drops và trust route.
2. Rollback/sửa security group, service mesh egress, network policy cho AS **đúng endpoint đã phê duyệt**.
3. Đặt connect timeout dựa trên SLO, không chờ 5s nếu budget thấp hơn.
4. Bật bounded concurrency, pool wait limit và retry budget; circuit breaker giảm overload.
5. Chỉ sử dụng cache `active:true` đã xác minh **còn TTL** nếu threat model cho phép.
6. Phân loại lỗi `dependency/connect_timeout` thay vì token expired/revoked.
7. Không log token/RS secret; chỉ log request ID, AS logical ID và outcome.
8. Thực hiện integration test với synthetic token qua cùng network path.
9. Theo dõi AS hồi phục và revocation enforcement delay.

**Kết luận:** Connectivity failure là lỗi hạ tầng cần xử lý tại network/client/resilience, **không phải lý do thay OAuth authorization semantics**.

## 38. Case study: tăng timeout làm cạn connection pool

**Bối cảnh:** Khi AS latency tăng, đội vận hành đổi connect timeout từ 300 ms lên 15s, nhưng không thay concurrency limit hoặc AS capacity. Cùng lúc 2.000 requests/giây với nhiều token unique khiến cache miss tăng.

### Điều xảy ra

- Các connection attempts giữ worker lâu hơn khi network blackhole.
- Pool không đủ, pending acquisition queue tăng.
- Retry tại gateway và app nhân lên lượng request.
- Requests không cần introspection cũng chậm vì thread starvation.
- AS vừa hồi phục vẫn nhận lượng retry backlog lớn.

**Không phải lúc nào tăng connect timeout cũng giúp availability.**

### Hướng giải quyết

- Đo riêng **connect latency**, **pool wait**, **read latency** và **total deadline**.
- Sizing concurrency bằng latency distribution, không chỉ RPS trung bình.
- Giữ bounded queue và explicit shedding/fail-closed path.
- Rate limit token spray traffic trước introspection.
- Cân nhắc keep-alive/reuse và các AS replicas trong **cùng trust domain**.
- Dùng **exponential backoff + jitter có budget** khi retry hợp lệ.
- Dừng retries khi deadline không còn hoặc circuit breaker mở.
- Không tự dùng stale cache vô hạn.
- Theo dõi auth error breakdown, không gộp tất cả thành `invalid_token`.

**Bài học:** Connection timeout là một bộ phận của **resource budget**; nếu thiếu queue/pool/concurrency controls, “chữa” một stage có thể làm stage khác sụp.

## 39. Ma trận 72 test cases cho Connection timeout

Mỗi trường hợp là mục tiêu kiểm thử, **không phải cam kết HTTP status cụ thể của mọi version**. Những ca dành cho transport cần fault injection thật; mock introspector **không thay thế test connect timeout**.

| # | Tình huống | Kết quả cần đạt |
|---:|---|---|
| 1 | TCP connection được thiết lập ngay | Không có connect timeout |
| 2 | TCP SYN drop trong network test | Connect timeout bounded |
| 3 | Closed localhost port trả RST | Phân loại connection refused, không gọi là timeout |
| 4 | AS hostname không resolve | DNS error, không token inactive |
| 5 | DNS lookup kéo dài ngoài TCP timeout | Được phát hiện qua overall deadline |
| 6 | IPv6 blackhole, IPv4 healthy | Fallback/duration theo backend đã test |
| 7 | Wrong AS port | Fail closed, network/config category |
| 8 | Wrong AS URI do env profile | Test property/wiring phát hiện |
| 9 | TLS handshake stall | Bounded theo TLS/call budget |
| 10 | TLS hostname mismatch | Reject, không disable verification |
| 11 | mTLS client cert thiếu/hết hạn | Reject, không tạo principal |
| 12 | Proxy CONNECT 407 | Proxy credential failure |
| 13 | Proxy tunnel timeout | Không suy access token expired |
| 14 | Connection pool cạn | Bounded acquisition/queue |
| 15 | Pool reuse không tạo TCP connection mới | Read/deadline vẫn bảo vệ |
| 16 | Reused socket stale/reset | Retry bounded hoặc fail closed |
| 17 | AS accepts nhưng không phản hồi | Read timeout |
| 18 | AS phản hồi drip bytes | Overall deadline chặn request kéo dài |
| 19 | HTTP response body quá lớn | Bounded parser/size, fail closed |
| 20 | Connect 300 ms, read 700 ms, retry x2 | Total budget có giới hạn hữu hạn |
| 21 | Per-attempt timeout lớn hơn remaining budget | Global deadline thắng |
| 22 | Future timeout nhưng underlying socket chưa hủy | Test phát hiện background resource leak |
| 23 | Circuit breaker OPEN khi AS down | Deny, không tạo principal |
| 24 | Circuit breaker HALF_OPEN | Probe giới hạn, không bypass |
| 25 | AS trả `active:false` | Không coi là AS outage |
| 26 | AS trả `active:true` đúng schema | Chỉ cấp quyền sau policy checks |
| 27 | AS trả `active:"true"` sai type | Không coerce thành verified active |
| 28 | AS trả HTTP 401 do RS secret sai | Dependency auth error, không báo caller token expired |
| 29 | AS trả HTTP 429 | Bounded backoff/rate limit |
| 30 | AS trả HTTP 500 | Unknown, fail closed |
| 31 | AS trả HTTP 503 | Unknown, fail closed |
| 32 | AS malformed JSON | Protocol error, no principal |
| 33 | Bearer header missing | Không gọi AS, không connect |
| 34 | Bearer malformed | Parser reject/no fake principal |
| 35 | Bearer invalid, AS trả inactive | 401 invalid token theo policy |
| 36 | Bearer active nhưng thiếu scope | Deny 403 theo policy |
| 37 | Bearer active nhưng wrong audience | Không vào domain handler |
| 38 | Bearer active nhưng wrong issuer | Deny |
| 39 | Bearer active nhưng `exp` quá hạn | Deny |
| 40 | Bearer active nhưng tenant khác | Domain ACL deny |
| 41 | Token bị revoke khi cache còn TTL | Đo revocation lag |
| 42 | Cache positive TTL vượt `exp` | Test security fail |
| 43 | AS outage sau cache TTL hết | Không dùng stale verified metadata |
| 44 | Cache lookup theo raw token ở metrics label | Test privacy fail |
| 45 | Cache trộn issuer/resource context | Không dùng chéo |
| 46 | Sender-constrained token qua cache hit, proof sai | Deny |
| 47 | Retry khi AS `active:false` | Test fail nếu retry vô ích |
| 48 | Retry khi RS credentials sai | Không storm |
| 49 | Retry khi không còn deadline | Không retry |
| 50 | AS down gây 3 attempts/req cùng gateway retries | Amplification bị giới hạn |
| 51 | Token spray tạo nhiều cache misses | Rate/bulkhead bảo vệ AS |
| 52 | Thay HTTP client backend | Timeout semantics regression test |
| 53 | Custom `RestTemplate` không được introspector dùng | Wiring integration test bắt lỗi |
| 54 | DSL explicit introspector khác bean | Test phát hiện precedence |
| 55 | Nhiều `SecurityFilterChain` overlap | Đúng chain/matcher được chọn |
| 56 | URI HTTP thay HTTPS | Trust policy reject |
| 57 | SSL trust-all được bật để sửa outage | Security test fail |
| 58 | Redirect sang host không tin cậy | Không forward RS credentials/token |
| 59 | Logs ghi `Authorization: Bearer` | Redaction test fail |
| 60 | Logs ghi `Authorization: Basic` | Redaction test fail |
| 61 | Logs ghi `token=...` introspection form | Redaction test fail |
| 62 | Traces phân loại connect_timeout | Không gán thành token_inactive |
| 63 | Metrics label dùng token/PII | Test privacy/cardinality fail |
| 64 | RS server thread count cao khi AS down | Bulkhead/queue bounds giữ ổn định |
| 65 | AS hồi phục khi circuit breaker OPEN | Half-open probes, recovery |
| 66 | AS replica B không có token state nhất quán | Không failover thiếu trust contract |
| 67 | AS token store replica chưa nhận revoke | Test revocation propagation |
| 68 | M2M token có `client_id` không `sub` | Không tạo fake user |
| 69 | Client nhận dependency 503 theo custom mapping | Không refresh/login loop vô hạn |
| 70 | Client nhận 401 `invalid_token` thật | Client thực thi policy phù hợp |
| 71 | Production profile bật fake introspector during outage | Startup/security test chặn |
| 72 | Integration test TCP blackhole bị thiếu teardown | Test isolation cleanup bắt buộc |

**Acceptance criteria cốt lõi:** Connection timeout phải xảy ra trong **budget được kiểm chứng**; RS không tạo principal/authority chưa được xác minh, không làm business side effect trái quyền, không ghi raw token/credentials, và error telemetry phân loại đúng tầng.

## 40. Checklist production cho connection timeout

### Nguồn token và AS trust

- [ ] Xác định service dùng **opaque token introspection** hay JWT offline validation.
- [ ] Introspection endpoint/issuer/trust anchor thuộc **trusted configuration**, không lấy từ caller.
- [ ] AS URI dùng HTTPS, verify server certificate chain và hostname.
- [ ] RS caller credentials bảo vệ bằng secret manager/certificate lifecycle, không log.
- [ ] RFC 7662 `active:false` được phân biệt với connection errors.
- [ ] Scope/audience/expiry/tenant/domain ACL được kiểm tra sau khi có metadata tin cậy.

### Transport and timeout budgets

- [ ] Biết HTTP client thực tế do `OpaqueTokenIntrospector` sử dụng.
- [ ] Cấu hình connect timeout hữu hạn theo p95/p99 network baseline.
- [ ] Cấu hình read/response timeout riêng.
- [ ] Có pool acquisition timeout khi dùng connection pool.
- [ ] Có **total operation deadline**/cancellation được test.
- [ ] Kiểm tra DNS/TLS/proxy nằm trong budget thực tế.
- [ ] Keep-alive/stale connection và retries có test riêng.
- [ ] Timeout và capacity không vượt SLO API.
- [ ] Những lần AS timeout không làm cạn servlet threads, event loops hoặc pool.

### Resilience / authentication correctness

- [ ] Connection errors → **unknown**, không `active:false` hoặc fake `active:true`.
- [ ] Khi AS unavailable/cache miss, fail closed.
- [ ] Circuit breaker/bulkhead/retry có hạn và metrics.
- [ ] Không retry `active:false` hoặc policy-denied tokens.
- [ ] Positive cache TTL ngắn, không vượt token `exp`.
- [ ] Có SLO về **revocation enforcement lag** nếu cache.
- [ ] Không dùng stale cache vô hạn chỉ vì outage.
- [ ] mTLS/DPoP token vẫn verify sender proof hiện tại.
- [ ] Lỗi AS caller credentials được xử lý khác invalid end-user token.
- [ ] Không thêm `permitAll()`/fake introspector làm outage workaround.

### Observability / tests

- [ ] Log/metric phân biệt DNS, connect, TLS, pool-acquire, read, HTTP AS error và token inactive.
- [ ] Dùng AS logical IDs và route templates, không dùng raw token/full query trong labels.
- [ ] Không xuất `Authorization` headers, `client_secret`, `token=...` form body vào traces.
- [ ] Có test immediate refused vs true connect timeout.
- [ ] Có test AS accepts rồi stall (read timeout).
- [ ] Có test overall deadline khi AS gửi dữ liệu lắt nhắt.
- [ ] Có test client factory/bean wiring trên raw Bearer HTTP path.
- [ ] Có test HTTP 401/403/503 mapping đúng app contract.
- [ ] Có test AS recovery, cache expiry, token revocation và concurrent load.
- [ ] Fault injection chạy trong isolated staging với rollback/teardown.
- [ ] Test no principal/no business side effect ở tất cả failure paths.
- [ ] Test lại trên mỗi Spring Boot/Security/HTTP backend upgrade.

## 41. 20 câu hỏi tự kiểm tra

**1. Connection timeout trong lời gọi introspection là gì?**

Giới hạn thiết lập kết nối HTTP transport tới AS/proxy; phổ biến là TCP connect timeout. Nó không bao trùm mặc định mọi giai đoạn DNS, pool, TLS, response và total deadline.

**2. Connection timeout có nghĩa token `active:false` không?**

Không. Không có response đã xác minh từ AS; trạng thái token là **unknown**.

**3. `Connection refused` có cần chờ hết connect timeout không?**

Không nhất thiết. Cổng đóng thường trả RST/refusal rất nhanh, khác một TCP SYN blackhole.

**4. Nếu AS accept TCP rồi không gửi HTTP, loại timeout nào thường xảy ra?**

**Read/response timeout**, không phải TCP connect timeout.

**5. Vì sao `connectTimeout=500ms` và `readTimeout=2s` không bảo đảm request kết thúc sau 2.5s?**

Vì còn DNS, pool wait, TLS, retry, redirect và các timeout có thể chỉ giới hạn idle giữa các lần đọc; cần total deadline.

**6. Với HTTP keep-alive reused connection, connect timeout có được sử dụng ở mọi request không?**

Không. Kết nối đã có thì thường không mở TCP mới; read/response và total deadline quan trọng hơn.

**7. Spring Boot properties `opaquetoken.introspection-uri` có tự bảo đảm mọi timeout phù hợp SLO không?**

Không. Cần biết introspector bean, HTTP client/request factory và version thực tế.

**8. Trong Spring Security 6.5/7.0, có thể tùy chỉnh HTTP transport introspection bằng gì?**

`SpringOpaqueTokenIntrospector(String, RestOperations)` dùng `RestTemplate` có connect/read timeout và AS caller authentication theo contract.

**9. Trong Spring Security 7.1+ có implementation dựa trên RestClient tên gì?**

`RestClientOpaqueTokenIntrospector`. HTTP `RestClient` truyền vào phải tự thực hiện RS caller authentication.

**10. Có thể tắt TLS verification để sửa connect timeout không?**

Không. Việc này tạo nguy cơ lộ Bearer token và RS credentials; phải sửa network/cert/trust đúng.

**11. AS trả HTTP 401 tại introspection endpoint có luôn nghĩa user token expired không?**

Không. Theo RFC 7662 nó có thể là RS caller credentials sai/hết hiệu lực.

**12. Nếu AS outage, có được trả principal với `SCOPE_orders:read` tạm để tăng availability không?**

Không. Đó là fail-open và authentication bypass.

**13. Circuit breaker OPEN có nên cho request được quyền không?**

Không. Nó chỉ tránh gọi AS đang lỗi; không xác minh token.

**14. Vì sao không retry `active:false`?**

Đó là kết luận hợp lệ của AS rằng token không active trong caller/resource context, không phải lỗi transport tạm thời.

**15. Cache kết quả `active:true` có nhược điểm gì?**

Có thể làm token bị revoke còn được dùng trong TTL; phải có cache policy và revocation SLO.

**16. Khi cache hết TTL mà AS vẫn unavailable có thể dùng stale metadata tiếp không?**

Không mặc định. Nếu không có dữ liệu verified còn trong hạn được policy chấp thuận thì fail closed.

**17. Tại sao test localhost port đóng không chứng minh connect timeout?**

Nó thường trả `Connection refused` ngay lập tức. Cần fault injection mô phỏng connect không hoàn tất.

**18. Vì sao không dùng `MockMvc opaqueToken()` để chứng minh connect timeout?**

Nó mô phỏng Authentication và bỏ qua network introspection; cần transport integration test với HTTP client thật.

**19. Nếu một token có scope đúng nhưng `aud` sai, connect nhanh có giúp cấp quyền không?**

Không. Dù AS trả active, RS vẫn phải enforce resource audience, issuer, expiration, tenant và ACL theo contract.

**20. Phải đo gì sau khi sửa connection timeout?**

Connect/read/pool/DNS/TLS latency, total introspection duration, retry amplification, API p95/p99, AS errors, resource saturation, token invalid vs unknown, cache TTL và revocation enforcement delay.

## Ghi nhớ

**Connection timeout là một cơ chế giới hạn thời gian thiết lập kết nối tới Authorization Server, không phải kết luận về trạng thái OAuth access token.** Trong opaque token Resource Server, introspection qua RFC 7662 chỉ xác nhận token khi có phản hồi đáng tin và AS/resource policy thỏa điều kiện. **Connect timeout, read timeout, DNS error, TLS error, AS HTTP 5xx và `active:false` là các sự kiện khác nhau** — phải đo, phân loại và xử lý riêng.

Để hệ thống vững, thiết kế **finite connect/read/pool limits, overall deadline, bounded retry, bulkhead, circuit breaker và cache có TTL bảo thủ** theo SLO. **Không tạo authenticated principal hoặc gắn `SCOPE_...` khi AS unavailable**, không tắt TLS verification hay nới `permitAll()` để vượt sự cố. Positive cache có thể giúp availability nhưng phải giữ expiry, issuer/audience, sender proof và revocation enforcement SLO. Kiểm thử bằng **network fault injection thật** để phân biệt TCP connect timeout với connection refused/read timeout; đồng thời test **không có business side effect và không rò credentials**.

### Tài liệu tham khảo

- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): mục *Configuring Timeouts*, `RestOperations` và `RestTemplateBuilder`.
- [Spring Security 7.x — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, bean override, `RestClientOpaqueTokenIntrospector`.
- [Spring Security API — `SpringOpaqueTokenIntrospector`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): constructor `RestOperations`, builder và token validation.
- [Spring Security API — `RestClientOpaqueTokenIntrospector`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): Spring Security 7.1+ constructor `RestClient`.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestTemplate`, `RestClient`, request factories và backend selection.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain` và `SCOPE_` policies.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` response, AS caller authentication, caching/security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport/challenge.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection và OAuth security.
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Ghi chú triển khai:** Các API Spring Boot/Security/Framework/HTTP backend cần được đối chiếu với BOM và version của ứng dụng. Các lớp config giả định, test fixtures và snippets đánh dấu pseudocode phải được bổ sung dependencies/imports/test setup trước khi chạy. Đây là bài viết kiến thức **STEP 4**, chưa phải đánh giá học thuật chuyên sâu của **STEP 6**.





