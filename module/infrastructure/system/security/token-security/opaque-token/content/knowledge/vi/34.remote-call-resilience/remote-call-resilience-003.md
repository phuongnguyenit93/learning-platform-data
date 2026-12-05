# Read timeout khi Resource Server gọi OAuth 2.0 Token Introspection

## 1. Bài toán: API đang chờ một Authorization Server không phản hồi

Giả sử một ứng dụng `orders-api` viết bằng **Spring Boot / Spring Security** nhận **opaque access token** của OAuth 2.0:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

Với opaque token, Resource Server (RS) thường không thể tự đọc và kiểm mọi metadata từ chuỗi token. RS gọi **token introspection theo RFC 7662** tại Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "exp": 1893456000
}
```

Nhưng chuyện gì xảy ra nếu AS **đã nhận request, kết nối TCP/TLS vẫn tồn tại, nhưng chưa gửi dữ liệu response trong nhiều giây**? Nếu RS không có giới hạn thời gian đọc, nhiều request của người dùng có thể đồng loạt **kẹt tại bước xác thực**, chiếm worker threads/connections, tăng độ trễ API và dẫn tới lỗi dây chuyền.

Đó là lý do cần hiểu **read timeout**. Bài **“Read timeout”** thuộc chương **Remote call resilience** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là đặt giới hạn thời gian hợp lý cho **remote introspection call**, phân biệt timeout với **token inactive**, và phối hợp **scope, audience, expiry, revocation, caching và khả năng chịu lỗi** để giữ an ninh khi hệ thống phân tán gặp sự cố.

> **Bất biến bảo mật:** **Read timeout không chứng minh token sai hoặc đúng; nó chỉ chứng minh việc đọc dữ liệu không hoàn tất trong giới hạn của HTTP client.** Khi không thể xác minh token, RS **không được tạo Authentication có quyền hoặc tự coi `active:true`**.

## 2. Read timeout là gì?

**Read timeout** là giới hạn thời gian chờ **dữ liệu đọc từ kết nối/network I/O** theo cơ chế của HTTP client. Với nhiều HTTP client blocking, giá trị này tương ứng gần với **socket read inactivity timeout**: một thao tác đọc phải nhận được dữ liệu trong khoảng thời gian cho phép, nếu không ném lỗi timeout.

Ví dụ:

```text
RS mở kết nối tới AS:                 OK
RS gửi POST /introspect:             OK
AS nhận request:                     OK
AS chưa gửi byte response nào:       800 ms
HTTP client read timeout:            800 ms
Kết quả:                              đọc timeout, chưa xác minh token
```

**Chú ý:** Tùy thư viện và version, khái niệm `readTimeout` có thể được áp dụng cho **một lần đọc, khoảng trống giữa các byte/chunk, hoặc một giai đoạn response**. **Không mặc định rằng read timeout là deadline của toàn bộ HTTP request**. Cần kiểm semantics của HTTP client đang dùng và thiết lập **end-to-end deadline** riêng khi cần.

Read timeout có thể khiến HTTP client ném exception như **`SocketTimeoutException`**, hoặc được bọc trong các exception cấp cao của Spring/HTTP client. Lớp exception và điểm xử lý **phụ thuộc version, request factory và reactive/blocking stack**, không nên dựa vào một exception name duy nhất để thiết kế HTTP response.

## 3. Sơ đồ thời gian: timeout nằm tại chặng nào?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Resource Server
    participant H as HTTP client của RS
    participant A as Authorization Server
    C->>R: GET /api/orders/42 + Bearer T1
    R->>H: POST /introspect T1
    H->>A: Kết nối TLS + gửi request
    A-->>H: Chưa có response body / chậm xử lý
    Note over H,A: Read timeout hết hạn theo client semantics
    H--xR: Read timeout exception
    R-->>C: Từ chối truy cập; lỗi xác minh/availability theo policy
    Note over R,C: Không tạo principal giả; không gọi Controller có quyền
```

Tại điểm read timeout:

- **Không biết chắc** token `T1` active hay inactive.
- Có thể AS vẫn đang xử lý request sau khi RS bỏ chờ.
- Có thể AS trả kết quả **muộn**, nhưng RS đã hủy/lỗi request đó.
- Một client khác hoặc lần gọi sau có thể nhận kết quả khác vì **AS state/revocation thay đổi**.
- RS không được kết luận “timeout = token đã revoke” hoặc “timeout = token vẫn active”.

Timeout chỉ bảo vệ **ngân sách thời gian xử lý**, không tạo một nguồn sự thật mới về tình trạng token.

## 4. Phân biệt connect timeout, read timeout và deadline

| Giới hạn | Bắt đầu/áp dụng ở đâu? | Điều nó không đảm bảo |
| --- | --- | --- |
| **DNS resolution timeout** | Tra tên hostname AS qua resolver/hệ điều hành | Không phải mọi HTTP library đều cho cấu hình độc lập |
| **Connect timeout** | Chờ thiết lập TCP connection tới AS/proxy | Không chặn việc AS giữ kết nối rồi chậm trả response |
| **TLS handshake timeout** | Chờ bắt tay TLS/chứng chỉ, đôi khi gắn với connection/response settings | Không luôn được bao bởi connect timeout tùy client |
| **Connection pool acquire timeout** | Chờ lấy connection từ pool | Không giống TCP connect timeout |
| **Write timeout** | Gửi request headers/body | Không giống chờ AS trả response |
| **Read/socket timeout** | Chờ đọc dữ liệu/response theo transport semantics | Không nhất thiết là thời gian tối đa toàn bộ request |
| **Response timeout** | Một số client định nghĩa thời gian chờ response hoặc inactivity | Phải xem tài liệu/version để biết phạm vi |
| **Total request deadline** | Từ khi bắt đầu operation tới khi phải kết thúc | Cần tự quản nếu client chỉ có connect/read |
| **Caller/API deadline** | Hạn RS phải trả response cho Client | Không tự buộc upstream I/O dừng nếu không propagate cancellation |

**Ví dụ:** `connectTimeout=250 ms` và `readTimeout=800 ms` không có nghĩa một remote call chắc chắn kết thúc trong **1.050 ms**. DNS, pool wait, TLS, upload, nhiều lần đọc, retries và scheduler delay có thể làm tổng thời gian lớn hơn.

Để thiết kế **p99 API latency**, nên quy định một **tổng ngân sách** rồi phân bổ cho từng chặng. Nếu dùng blocking client chỉ có socket timeout, cần xác minh cách **hủy I/O** và thu hồi threads khi deadline tổng hết hạn.

## 5. Read timeout không phải thời gian phản hồi tối đa tuyệt đối

Giả sử AS gửi response từng mẩu:

```text
Read timeout = 800 ms
AS gửi 1 mẩu byte mỗi 700 ms
Tổng response hoàn tất sau 12 giây
```

Nếu HTTP client áp dụng read timeout như **inactivity gap trên từng lần đọc**, nó có thể **không timeout**, dù user đã chờ rất lâu. Tương tự, một HTTP response `200` trả rất nhiều dữ liệu từng chút một có thể chiếm bộ nhớ và thời gian nếu client không giới hạn.

Do đó, với introspection:

1. Đặt **connect timeout** và **read/response timeout** đúng semantics của client.
2. Bổ sung **total deadline** ở tầng request/operation khi SLO yêu cầu.
3. Giới hạn **kích thước response**, số redirects nếu có, HTTP connection pool và concurrent requests.
4. Không tự động đi theo redirect sang một **introspection URL không thuộc trusted AS allowlist**.
5. Kiểm proxy/gateway timeout không **vô hiệu** chính sách của ứng dụng.
6. Test **slow first byte, slow trickle và partial response**, không chỉ một server “ngủ 2 giây rồi trả 200”.

**Không được cố sửa bằng read timeout bằng 0 mà không hiểu framework.** Trong nhiều Java HTTP API, `0` có nghĩa **chờ vô hạn**; cần dùng giá trị hữu hạn theo tài liệu implementation.

## 6. Read timeout khác token expiration như thế nào?

Hai đại lượng có tên giống “timeout/expiration” nhưng hoàn toàn khác:

| Thuật ngữ | Đo cái gì? | Ví dụ |
| --- | --- | --- |
| **Read timeout** | RS chờ dữ liệu AS tối đa bao lâu theo HTTP client | 800 ms |
| **Token `exp`** | Mốc thời gian Unix token hết hạn | `1893456000` |
| **`expires_in`** | Thời lượng access token theo response cấp token | 600 giây |
| **Introspection cache TTL** | RS giữ snapshot kết quả xác minh bao lâu | 2 giây |
| **Revocation propagation SLO** | Thời gian tối đa cho việc ngừng chấp nhận token đã revoke theo thiết kế | 5 giây |
| **Session idle timeout** | Idle time của session riêng nếu có | 30 phút |
| **Circuit-breaker open duration** | Khoảng thời gian ngừng gọi AS sau lỗi vượt ngưỡng | 10 giây |

**Read timeout hết hạn không làm access token tự hết hạn**. Ngược lại, **token `exp` đã qua không có nghĩa HTTP client phải đợi tới read timeout** nếu AS có thể trả `active:false` ngay.

Đặc biệt, **`active:false` từ AS là kết quả trạng thái**, còn **read timeout là tình huống RS không có kết quả đáng tin**. Error classification khác nhau, dù cả hai đều **không cho phép request được truy cập**.

## 7. Luồng Spring Security: read timeout phát sinh ở đâu?

Trong **Spring Security Servlet Resource Server** sử dụng opaque token, luồng tiêu biểu:

```text
Client request
  -> DelegatingFilterProxy / FilterChainProxy
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> BearerTokenResolver
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> HTTP client POST /introspect  [CONNECT/READ TIMEOUT]
  -> AS trả RFC 7662 response
  -> Principal + GrantedAuthorities
  -> SecurityContext
  -> Request/method/business authorization
```

Nếu timeout ở HTTP client, nó xảy ra **trước khi RS có metadata mới đáng tin** để tạo principal, trừ khi có **cache còn hiệu lực** hoặc cơ chế kiểm độc lập đã được phê duyệt. **`BearerTokenResolver`** chỉ trích chuỗi token từ request; không thể tự giải quyết read timeout.

```mermaid
flowchart TD
    F[Bearer authentication filter] --> I[OpaqueTokenIntrospector]
    I --> C{Cache dương còn hiệu lực?}
    C -- Có --> V[Trusted metadata snapshot]
    C -- Không --> H[HTTP call tới AS]
    H --> Q{Có response hợp lệ trước deadline?}
    Q -- Có --> A[Validate active/issuer/aud/exp/scope]
    Q -- Không --> D[Verification unavailable: fail closed]
    A -->|Valid| V
    A -->|Inactive hoặc sai policy| X[Reject token]
    V --> Z[Authorization theo scope/object]
```

**Lưu ý tên lớp/API:** phần chính của bài dùng **Spring Boot 3.x / Spring Security 6.x Servlet MVC** theo các cấu hình phổ biến. Khi đổi phiên bản, kiểm API constructor và cấu hình HTTP client của `OpaqueTokenIntrospector` tương ứng; **không giả định timeout mặc định giống nhau ở mọi phiên bản**.

## 8. RFC 7662: read timeout không được chuyển thành `active:false` giả

AS khi trả lời đúng introspection có thể gửi:

```json
{
  "active": false
}
```

Theo **RFC 7662**, `active` là field **bắt buộc** trong response introspection thành công; `scope`, `iss`, `aud`, `exp`, `sub` và các field khác **tùy chọn theo RFC** nhưng có thể **bắt buộc theo hợp đồng AS–RS**.

Phân loại theo sự thật quan sát:

| Tín hiệu | Có bằng chứng về trạng thái token? | Quyết định |
| --- | --- | --- |
| HTTP 200 + `active:true`, metadata đạt policy | Có, tại thời điểm/nguồn AS trả | Tiếp tục scope/audience/authorization |
| HTTP 200 + `active:false` | Có, AS xem token inactive trong context caller | Không xác thực |
| HTTP 200 + thiếu `active` / JSON sai schema | Không có response hợp đồng hợp lệ | Từ chối và báo contract failure |
| Read timeout | Không có kết quả xác minh mới | Không xác thực; phân loại availability |
| DNS/TLS error | Không thể tin AS kết quả | Không xác thực |
| HTTP 5xx | AS gặp lỗi | Không xác thực từ response đó |
| HTTP 401/403 từ introspection endpoint | RS caller credential/authorization bị từ chối | Không quy thành token user inactive |

**Không bao giờ**:

```text
onReadTimeout:
    active = true    # nguy hiểm, fail open
    principal = previousUser
    allow = true
```

Một cache `active:false` có thể có semantics riêng và TTL rất ngắn; **không dùng cache âm** để biến mọi lỗi AS thành “người dùng bị revoke”.

## 9. Trường nào RS vẫn phải kiểm sau khi AS trả kịp?

Ngay cả khi **không timeout** và AS trả `active:true`:

| Trường/chính sách | Điều RS cần xác minh |
| --- | --- |
| `iss` | Issuer nằm trong trusted configuration/allowlist |
| `aud` | Access token được cấp cho Resource Server hiện tại |
| `scope` | Có `orders.read` thực sự được AS cấp |
| `exp` | Chưa hết hạn theo hợp đồng; cache không vượt expiry |
| `nbf` nếu áp dụng | Không dùng trước thời điểm hợp lệ |
| `sub` hoặc `client_id` | Chủ thể/Client identity đúng kiểu user/service |
| `token_type`/grant policy nếu áp dụng | RS không dùng refresh token như access token |
| `cnf` nếu sender-constrained | DPoP/mTLS proof/certificate được xác minh ở tầng request |
| Ownership/tenant | Principal có quyền với **order 42**, không chỉ có scope |

Việc thêm read timeout **không cho phép bỏ bất kỳ bước xác minh nào** để giảm độ trễ. Cũng không nên dùng **`getName()` của principal cũ** như bằng chứng trạng thái token mới khi AS chưa trả metadata.

**Tránh “timeout rồi decode token”**: opaque token không bắt buộc là JWT; việc thử Base64 decode hoặc bỏ qua chữ ký là **sai trust model**.

## 10. Cấu hình Spring Boot cơ bản trước khi tùy biến timeout

Với **Spring Boot 3.x, Spring Security 6.x, ứng dụng Servlet**:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

Các properties này mô tả **AS endpoint và credential của RS khi introspect token**, không phải **client secret của mobile Client** hay access token người dùng.

**Không giả định rằng đặt một property tên `read-timeout` bất kỳ dưới `spring.security.oauth2.resourceserver.opaquetoken` sẽ được Spring Boot tự hiểu.** Những property custom phải được **định nghĩa, bind và nối vào HTTP client thực sự dùng bởi introspector**.

Một cấu hình `application.yml` chỉ thay giá trị env var không tự thay **socket read timeout** nếu bean HTTP client không đọc thuộc tính đó.

## 11. HTTP client dùng timeout nào: đừng cấu hình nhầm RestTemplate

Trong một số phiên bản Spring Security Servlet, `NimbusOpaqueTokenIntrospector` hỗ trợ truyền **`RestOperations`** để tùy chỉnh HTTP call. Một ví dụ dựa trên **`RestTemplate` + `SimpleClientHttpRequestFactory`**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.http.client.support.BasicAuthenticationInterceptor;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration
class IntrospectionHttpTimeoutConfiguration {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String introspectionUri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
    requestFactory.setConnectTimeout(250); // ms - ví dụ, không phải chuẩn chung.
    requestFactory.setReadTimeout(800);    // ms - ví dụ.

    RestTemplate introspectionRestTemplate =
        new RestTemplate(requestFactory);
    introspectionRestTemplate.getInterceptors().add(
        new BasicAuthenticationInterceptor(clientId, clientSecret));

    // Dùng constructor nhận RestOperations nếu version Spring hỗ trợ.
    return new NimbusOpaqueTokenIntrospector(
        introspectionUri, introspectionRestTemplate);
  }
}
```

**Giá trị 250 ms và 800 ms chỉ là ví dụ**; phải dựa trên số đo mạng/AS/SLO thực tế. `SimpleClientHttpRequestFactory` thích hợp để minh họa connect/read timeout, **không phải lựa chọn có connection pooling/bulkhead tốt nhất cho mọi production workload**.

**Chú ý khi copy code:**

1. Kiểm **constructor/API thật của Spring Security version** đang dùng; một số phiên bản có **builder/`SpringOpaqueTokenIntrospector`** thay thế.
2. Đặt HTTP Basic credential trong request đến **trusted introspection URI qua TLS**. Với ký tự Client ID/secret đặc biệt, cần **kiểm profile `client_secret_basic` của AS và form-encoding theo RFC 6749**.
3. Bean **`RestTemplate` chung** không đủ: nó phải là **instance được đưa vào introspector** đang được filter chain gọi.
4. Đo và kiểm **socket read semantics, DNS, TLS, connection pool, response size, total deadline** riêng.
5. Không ghi Basic credentials hay form parameter `token=...` vào HTTP client debug logs.
6. Nếu custom bean thay Spring Boot auto-configuration, phải **chủ động cấu hình các thuộc tính bị bỏ qua**.

**Cách kiểm:** Gửi request test với Bearer token thật tới Spring filter chain và stub AS phản hồi chậm. Nếu timeout chỉ xảy ra ở một `RestTemplate` khác không được introspector dùng, cấu hình đó **không có hiệu lực**.

## 12. Đăng ký introspector đúng SecurityFilterChain

Nếu ứng dụng dùng nhiều chain, cách tường minh là **inject cùng bean** vào chain cần bảo vệ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApiSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector opaqueTokenIntrospector) throws Exception {

  return http
      .securityMatcher("/api/**")
      .csrf(AbstractHttpConfigurer::disable)
      .sessionManagement(session ->
          session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
      .authorizeHttpRequests(auth -> auth
          .requestMatchers(HttpMethod.GET, "/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(opaqueTokenIntrospector)))
      .build();
}
```

Ví dụ chỉ dành cho **stateless Bearer-header API**. Nếu app dùng browser cookie/session, không tự động disable CSRF. `securityMatcher("/api/**")` chỉ khớp nhóm path đó; cần protected fallback cho các route khác.

**Không nhầm**: cấu hình `RestTemplate` timeout chỉ chi phối network call AS, **không đổi điều kiện `SCOPE_orders.read`** và không tự kiểm audience/issuer/object rights. Nếu phải kiểm metadata bắt buộc, cần **decorator policy** xung quanh introspector hoặc validator tương đương.

Ở môi trường có hai `OpaqueTokenIntrospector` beans, cần tên/`@Qualifier` rõ, tránh chain A vô tình dùng introspector của AS B với timeout/credential khác.

## 13. Cấu hình timeout bằng application properties có version rõ

Thường nên tách **timeouts thuộc ứng dụng** khỏi các properties Spring Security có sẵn:

```yaml
app:
  security:
    introspection:
      connect-timeout-ms: 250
      read-timeout-ms: 800
      total-budget-ms: 1100
      max-in-flight: 80

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

Nhóm `app.security.introspection.*` là **custom properties do ứng dụng định nghĩa**, **không phải các knobs Spring Boot tự động áp dụng cho introspector**. Phải bind và dùng chúng khi tạo HTTP client/bulkhead/deadline.

Ví dụ record có validation:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.security.introspection")
public record IntrospectionTimeoutSettings(
    @Min(1) @Max(30_000) int connectTimeoutMs,
    @Min(1) @Max(30_000) int readTimeoutMs,
    @Min(1) @Max(60_000) int totalBudgetMs,
    @Min(1) int maxInFlight) {
}
```

Để Spring tạo bean properties này cần bật **`@ConfigurationPropertiesScan`** hoặc **`@EnableConfigurationProperties`**, có dependency Bean Validation phù hợp và cấu hình bootstrap đúng phiên bản Boot.

Sau khi bind, code tạo introspector **phải đọc `settings.readTimeoutMs()` và gọi setter thật trên request factory/HTTP client thật**. Không tạo một record `IntrospectionTimeoutSettings` rồi cho rằng runtime timeout đã thay.

### Guardrails khi review

- Reject giá trị `0` hoặc âm nếu implementation dùng chúng để chỉ “vô hạn/disabled”.
- Kiểm `totalBudgetMs` đủ cho normal network nhưng **không lớn hơn caller/API deadline**.
- Phân biệt unit milliseconds với seconds; không gõ 5.000 vào field giây khi tưởng là 5 giây.
- Kiểm mỗi môi trường/region có cấu hình phù hợp; **không copy ngưỡng từ local dev vào prod**.
- Tạo integration tests đo **timeout thực tế**, không chỉ assert property binding.

## 14. Reactive WebFlux: response timeout và total timeout khác nhau

Ở **Spring WebFlux**, thành phần introspection tương ứng là **`ReactiveOpaqueTokenIntrospector`**. Khi dùng Reactor Netty làm HTTP client, có thể định nghĩa network timeouts bằng API của chính Netty:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 250)
    .responseTimeout(Duration.ofMillis(800));

WebClient introspectionWebClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(nettyClient))
    .build();
```

Đây là **mẫu transport configuration**, **chưa phải** một `ReactiveOpaqueTokenIntrospector` hoàn chỉnh. Muốn áp dụng cho Resource Server, phải đưa đúng `WebClient`/reactive HTTP client vào **introspector implementation/builder có hỗ trợ của Spring Security version**, hoặc adapter có contract đã được kiểm thử. Tạo một `WebClient` bean không đồng nghĩa default introspector sẽ tự dùng nó.

**`responseTimeout` của Reactor Netty không nên được đồng nhất vô điều kiện với deadline tổng của một `Mono`**. Muốn budget cho toàn bộ việc xử lý reactive, có thể áp dụng một **`timeout(Duration)` operator** ở ranh giới operation thích hợp:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

// Minh họa cho một publisher đại diện TOÀN BỘ remote call.
Mono<String> responseBody = introspectionWebClient.post()
    .uri("https://auth.example.test/oauth2/introspect")
    // Trong ứng dụng thật: gửi form token, xác thực RS caller
    // và parse/validate RFC 7662 bằng introspector đáng tin.
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofMillis(1100));
```

**Không copy đoạn POST bên trên làm token introspector production**: nó cố ý **không gửi token form/credential, không xác thực `active`, không xử lý status**; đoạn này chỉ minh họa cách gắn deadline vào `Mono`. Khi triển khai, dùng **reactive introspector đáng tin + timeout của HTTP client và toàn operation**; kiểm việc cancellation có giải phóng connection thực sự không.

Reactive không miễn nhiễm với queue exhaustion. Nếu HTTP calls chậm, hàng nghìn pending subscribers vẫn tiêu tốn memory, connection pool và tài nguyên AS. **Bulkhead/backpressure/limit concurrency** vẫn cần thiết.

## 15. Phân bổ ngân sách thời gian từ SLO API

Read timeout không nên là một con số chọn theo cảm tính. Bắt đầu từ **end-to-end API SLO** và dependency latency thực đo.

Ví dụ mục tiêu thiết kế (giả định để luyện tập):

| Chặng | Ngân sách ví dụ | Ghi chú |
| --- | ---: | --- |
| Gateway/network trước RS | 100 ms | Latency khác nhau theo region |
| Introspection & authentication | 1.100 ms | Gồm pool wait, connect, TLS, read/response và policy |
| Business authorization + database | 500 ms | Không lấy hết ngân sách của AS |
| Serialization/response | 100 ms | Thay đổi theo payload |
| Buffer cho scheduler/jitter | 200 ms | Không phải thời gian “miễn phí” |
| **Tổng** | **2.000 ms** | Budget ví dụ, không phải SLO được RFC quy định |

Trong ngân sách introspection 1.100 ms, một thiết kế có thể đặt **connect timeout 250 ms**, **read timeout 700–800 ms** và **tổng remote call deadline thấp hơn 1.100 ms**. Nhưng các ngưỡng **không cộng thành upper bound** khi client có thể chờ pool/DNS/TLS/multiple reads.

### Công thức khái niệm

```text
API_deadline
  >= gateway_budget
   + authentication_budget
   + authorization_and_business_budget
   + response_budget
   + safety_margin

authentication_budget
  >= pool_acquire
   + DNS/connect/TLS
   + request_write
   + AS_processing_and_response
   + bounded_retry_overhead_if_any
```

Nếu upstream gateway timeout sau 1 giây mà RS cho introspection read timeout 30 giây, Client đã bỏ cuộc nhưng RS có thể tiếp tục giữ thread/network, làm **tài nguyên lãng phí** và tăng nguy cơ cascade.

**Không tự chọn timeout chỉ bằng latency p50**: phải đo p95/p99, lỗi theo region, TLS handshake, token-cache miss và sự kiện AS dưới tải. Mục tiêu là cân bằng **latency, false timeout, throughput và bảo mật**, không ép timeout ngắn nhất có thể.

## 16. Đọc số liệu trước khi đặt read timeout

Một baseline nên đo:

- **Introspection latency** p50, p95, p99 và histogram; tách **cache miss** khỏi cache hit.
- **TCP connect/TLS handshake duration** ở các region.
- **Time to first byte (TTFB)** và **response body duration**.
- **HTTP status distribution** 200/401/403/429/5xx, tách timeout.
- **AS queue/CPU/database delay** và token state lookup latency.
- **RS thread pool và connection pool occupancy**, pending queue length.
- **Token issuance vs introspection timing**, nhất là vừa phát token.
- **Replica consistency/revocation visibility** khi AS phân vùng.
- **Tải ở giờ cao điểm** và lưu lượng bất thường do token guessing.

Nếu normal p99 của introspection là 700 ms, đặt read timeout 200 ms có thể làm hệ thống **từ chối nhiều request hợp lệ**. Ngược lại đặt 60 giây để “không bao giờ timeout” khiến hệ thống **khó cô lập lỗi**.

### Không có “giá trị đúng” cho mọi hệ

Timeout phụ thuộc **khoảng cách mạng, vùng triển khai, SLA AS, HTTP client, thread model và API sensitivity**. Đừng biến ví dụ `800 ms` thành quy định chung của OAuth/Spring. Cần **benchmark môi trường thật** và change management.

## 17. DNS, TLS, proxy và pool wait: những khoảng trễ read timeout không kiểm

Các tình huống thường thấy:

| Chặng | Biểu hiện | Kiểm soát |
| --- | --- | --- |
| **DNS** | Lookup AS hostname chậm hoặc fail | Resolver/caching policy, metrics, deadline tổng |
| **TCP connect** | SYN retries, không mở được socket | Connect timeout và network diagnostics |
| **TLS handshake** | Certificate chain, OCSP/network hoặc mutual TLS chậm | TLS timeout/trust config, không tắt verification |
| **Proxy connect/tunnel** | Gateway chờ upstream hoặc CONNECT | Proxy-specific timeout, trusted proxy policy |
| **Connection acquire** | Pool hết connection, request xếp hàng | Pool acquire timeout, max connections, bulkhead |
| **Request write** | Socket backpressure, proxy chậm nhận body | Write/operation deadline |
| **Response first byte** | AS đang queue, DB token lookup chậm | Read/response timeout |
| **Slow body/trickle** | AS/proxy gửi từng mẩu | Total deadline + max response size |
| **Cancellation** | Client đã bỏ cuộc nhưng I/O vẫn chạy | Propagated cancellation/test driver behavior |

Vì vậy, **chỉ set read timeout nhưng không giới hạn pool acquire** vẫn có thể làm request chờ rất lâu trước khi bắt đầu đọc response.

**TLS là điều kiện bảo mật** cho RS→AS. Nếu certificate không hợp lệ, đừng sửa bằng `trustAll`, tắt hostname verifier hoặc fallback HTTP. Introspection request chứa **raw access token và credential của RS**; gửi nó tới endpoint giả mạo sẽ nguy hiểm hơn một timeout.

## 18. Connection pooling và keep-alive trong luồng introspection

Nếu mỗi request HTTP đến RS cần introspection, pool phải đủ khả năng phục vụ lưu lượng **cache miss**, nhưng không được đẩy quá nhiều requests vào AS khi hệ thống bị tấn công:

```text
1000 request/s tới orders-api
cache miss ratio = 0.30
=> khoảng 300 introspection requests/s

Nếu thời gian chờ trung bình tăng từ 50 ms lên 800 ms:
  số call đồng thời tăng đáng kể theo Little's Law
  (L = arrival_rate * average_service_time).
```

Với 300 call/s, 50 ms mean latency tương ứng gần **15 in-flight calls**; 800 ms mean latency gần **240 in-flight calls**, nếu coi tải ổn định và không có thêm chờ/queues. Đây chỉ là **phép tính minh họa**, không phải benchmark hoặc dự báo p99.

Những kiểm soát cần cân nhắc:

1. **Connection pool per AS/issuer**, không vô hạn.
2. **Max idle/lifetime/keep-alive** phù hợp AS và load balancer.
3. **Pool acquisition timeout** ngắn hơn tổng caller deadline.
4. **Max in-flight introspections** và queue length hữu hạn.
5. **Metrics** cho acquired/idle/pending/connections timeout.
6. **Rate limits** cho token guessing và thác lũ cache miss.
7. **Separate pools** cho AS quan trọng thay vì dùng chung với business HTTP calls dễ gây contention.

Một lỗi cấu hình thường gặp: tạo `RestTemplate` mới trên **mỗi incoming HTTP request**, kéo theo TLS handshakes liên tục, khó reuse connections và không chia sẻ những giới hạn được kiểm soát. Nên cấu hình **client/introspector lâu sống** theo lifecycle ứng dụng, nhưng secret rotation cần cơ chế rebuild/reload theo policy.

## 19. Retry sau read timeout: có nên không?

Retry có thể giúp với **mất gói ngắn hạn** hoặc một AS replica tạm chậm, nhưng read timeout không tự bảo đảm retry an toàn/hữu ích:

- AS có thể **đã nhận và xử lý** introspection request đầu tiên.
- Repeated POST introspection có thể tạo **audit/rate-counter load**, dù đây thường là lookup/read operation.
- Hai lần introspection có thể thấy **token state khác nhau** nếu revoke xảy ra giữa chúng.
- Retry kéo dài **latency** và tiêu thụ thêm thread/connection.
- Nếu nhiều RS cùng retry khi AS chậm, dễ tạo **retry storm** khiến outage nặng hơn.

Quy tắc đề xuất:

| Tình huống | Retry policy điển hình |
| --- | --- |
| `active:false` | **Không retry** để chờ token “hồi sinh” |
| Token sai issuer/audience/exp | **Không retry**; đó là policy rejection |
| Missing/invalid Bearer header | **Không retry** AS |
| HTTP 400 do request introspection sai | Sửa request/contract, không retry |
| HTTP 401/403 do RS caller credential | Sửa secret/IAM, không retry tự động |
| AS timeout/connection reset ngắn | Có thể retry **rất ít lần** nếu còn deadline và AS policy cho phép |
| HTTP 429 `Retry-After` | Tôn trọng rate-limit và budget, không flood |
| AS 5xx transient | Bounded retry/backoff/jitter nếu có ích, còn deadline |
| TLS trust error | **Không retry sang HTTP/untrusted endpoint** |

**Không có yêu cầu RFC rằng Resource Server phải retry introspection sau timeout.** Với API latency nhạy cảm, **zero retry** thường là lựa chọn hợp lý hơn một retry vượt deadline.

## 20. Tính tổng ngân sách khi có retry

Giả sử một request có ngân sách authentication 1.100 ms, read timeout 800 ms:

```text
Attempt 1:
  pool + connect/TLS + read wait
  kết thúc timeout gần 900 ms

Retry delay:
  jitter 100 ms

Attempt 2:
  còn 100 ms trước khi hết authentication budget
  => không đủ thời gian cho một attempt có ích.
```

**Bắt đầu retry vô điều kiện** có thể khiến endpoint vượt API deadline rồi trả lỗi muộn. Quyết định retry nên dựa trên **remaining deadline**:

```text
remaining = authentication_deadline - now_monotonic

if remaining <= minimum_budget_for_useful_attempt:
    fail_closed_without_retry
else:
    retry_once_if_transient_and_authorized_by_policy
```

Với **monotonic clock** cho duration, các thay đổi wall clock do NTP không làm giá trị remaining deadline nhảy bất thường. Trái lại, so `exp` của token phải dùng **wall clock đã đồng bộ**.

Một policy có thể chọn **retry tối đa 1 lần**, jitter và ngưỡng còn lại nhất định; giá trị phải dựa trên đo lường. **Retry không phải fallback authorization** và **không được trả response cũ thay cho AS đã timeout nếu cache hết hạn**.

## 21. Circuit breaker: cắt thác lũ call, không cắt bước bảo mật

Circuit breaker đánh dấu dependency AS đang unhealthy sau một số lỗi/slow calls rồi **tạm không gửi tiếp request introspection**. Mục tiêu:

- Giảm in-flight load và retry storm.
- Giúp thread/connection của RS phục hồi.
- Phản hồi lỗi nhanh, có thể giữ API còn hoạt động với **những request không cần AS** hoặc **cache validation còn hạn**.
- Khi half-open, cho **một số probe hữu hạn** kiểm AS đã phục hồi.

```mermaid
flowchart TD
    A[Incoming protected request] --> C{Cache validation còn tin cậy?}
    C -- Có --> Z[Authorization per request]
    C -- Không --> B{Circuit breaker state?}
    B -- Closed --> I[Call AS introspection with timeouts]
    B -- Open --> F[Verification unavailable - deny]
    B -- Half-open --> P[Controlled probe / limited calls]
    I --> V{Response hợp đồng?}
    V -- Có --> Z
    V -- Không --> F
    P --> V
```

**Cần phân biệt circuit breaker metrics:** một token `active:false` là **kết quả nghiệp vụ hợp lệ** của AS, **không nên được tính như AS outage**. Sai issuer/audience là policy rejection của RS, không phải TCP/network failure. Ngưỡng circuit breaker nên phản ánh **transport/AS availability** và slow-call rate, không chỉ `401` do token của user.

**Trạng thái Open phải fail closed**, không đồng nghĩa “bỏ qua token verification”. Với cache còn hiệu lực, ứng dụng có thể chọn dùng theo chính sách TTL/revocation đã định; **không kéo dài TTL khi breaker open**.

## 22. Bulkhead: bảo vệ worker threads và connection pool

Trong Spring MVC Servlet, một request đang chờ remote introspection bằng blocking HTTP client có thể giữ một **request worker thread**. Nếu AS chậm, hàng trăm/hàng nghìn request có thể cùng bị treo:

```mermaid
flowchart TD
    U[Incoming requests] --> Q[Admission/Rate limits]
    Q --> S{Introspection bulkhead còn capacity?}
    S -- Có --> C[Bounded HTTP call to AS]
    C --> R[Principal hoặc fail-closed]
    S -- Không --> D[Reject quickly: dependency unavailable]
    D --> M[Retry-After/error contract nếu phù hợp]
```

Các kỹ thuật:

- **Concurrency semaphore** giới hạn số introspection đang thực thi.
- **Bounded queue** thay vì hàng đợi vô hạn.
- **Separate pool** cho AS so với HTTP client khác.
- **Timeout khi chờ slot** phải nằm trong tổng deadline.
- **Rate limiting** sớm cho token guessing và abusive Clients.
- **Backpressure** trong Reactive pipeline; đừng tạo unbounded `flatMap` calls.
- **Lưu ý cache hit:** request dùng validation cache còn hạn có thể không cần chiếm remote-call bulkhead, nhưng vẫn phải kiểm business authorization.

Khi bulkhead đầy, kết quả **không phải token inactive**: RS **không có bằng chứng xác minh mới**. Phản hồi có thể là `503` (upstream verification unavailable) hoặc mã phù hợp với contract/rate limit; **không được cấp principal giả chỉ để tránh lỗi**.

## 23. Caching introspection: read timeout và cache hit

Cache là một cách giảm số lần RS phải chờ AS:

```text
Request A + token T1:
    cache miss -> introspect -> active:true
    RS lưu snapshot hợp lệ TTL 2s

Request B + cùng T1 trong TTL:
    cache hit -> dùng snapshot đã xác minh
    vẫn kiểm request-specific scope/object/binding

Request C sau TTL:
    cache expired -> gọi AS mới
    AS timeout -> FAIL CLOSED, không tái dùng snapshot cũ
```

Thiết kế cache:

| Yêu cầu | Lý do |
| --- | --- |
| Key theo **token + trust context** | Một `sub` có nhiều token, scope/issuer/audience khác nhau |
| HMAC fingerprint/key nội bộ | Không lộ raw token trong cache key/log |
| Positive TTL hữu hạn | Giới hạn staleness khi token revoke |
| Cap TTL bởi `exp` | Không cho token vượt thời hạn hợp đồng |
| Cap TTL bởi revocation budget | Không nhận token đã revoke quá cửa sổ chấp thuận |
| Tách RS/issuer/tenant/caller policy | Tránh reuse metadata disclosure khác trust context |
| Cache minimal metadata | Giảm privacy/PII exposure |
| Không cache timeout như active/inactive | Timeout không nói gì về token state |
| Sender binding per request | Một proof/cert request không thể cache theo token chung |

**Cache dương còn hạn** có thể cho phép RS tiếp tục xử lý theo một chính sách đã phê duyệt khi AS outage. Nhưng **cần xác định rõ mức chấp nhận stale state ngay từ thiết kế**: nếu endpoint yêu cầu **revocation gần tức thời**, cache 2 giây có thể vẫn không được phép.

**Không dùng “stale-if-error” để gia hạn quyền** vượt TTL. HTTP caching semantics cho nội dung công khai không tự áp dụng cho **security decision**.

## 24. Read timeout ảnh hưởng revocation freshness như thế nào?

AS có thể đã revoke token `T1`, nhưng RS chưa nhận metadata mới:

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Client
    participant A as AS token state
    participant R as Spring RS
    participant K as Positive cache
    O->>A: Revoke T1
    A->>A: Commit revoked state
    R->>K: Lookup T1
    alt Cache hit còn hạn
        K-->>R: active:true snapshot cũ
        Note over R: Có thể stale trong TTL đã chấp thuận
    else Cache miss
        R->>A: Introspect T1
        alt AS kịp phản hồi
            A-->>R: active:false
            R-->>O: Từ chối
        else Read timeout
            A--xR: No timely response
            R-->>O: Không xác minh được, từ chối
        end
    end
```

**Read timeout không tự làm revocation chậm hơn nếu RS fail closed khi chưa có response.** Tuy nhiên, **positive cache TTL**, replication lag hoặc retry/fallback thiếu kiểm soát có thể khiến RS tiếp tục nhận token đã revoke.

Để đánh giá đúng:

1. Đo thời gian **AS commit revoked state → AS replica trả inactive**.
2. Đo thời gian **AS commit → mọi RS ngừng chấp nhận**.
3. Phân tích TTL/cache invalidation/event delivery.
4. Đo số request bị từ chối vì timeout và số request từ positive cache.
5. Không “cải thiện availability” bằng **kéo dài TTL** khi AS chậm mà không đánh giá security SLO.
6. Kiểm clock skew khi dùng `exp`/`nbf`; read timeout không phải clock skew.

**Một access token có thể còn nguyên chuỗi sau revoke**; `BearerTokenResolver` vẫn trích ra T1 như cũ. Việc quyết định token có được phép dùng là trách nhiệm của AS/introspection và policy RS.

## 25. Negative caching và read timeout: đừng trộn hai khái niệm

**Positive caching:** AS đã trả một response hợp lệ xác nhận token đang active và metadata đạt policy. RS có thể giữ snapshot trong TTL.

**Negative caching:** RS tạm giữ kết quả xác minh **token không active** hoặc **không đạt policy** để tránh query liên tục; thiết kế phải thận trọng vì có thể gây **false rejection** khi token vừa được cấp, data replication chưa đồng bộ hoặc AS context thay đổi.

**Read timeout:** Không phải một negative token result. Nó chỉ cho biết **không có response đủ để xác minh**.

```text
HTTP 200 {"active": false}
  -> Có thông tin "token inactive" từ AS.
  -> Có thể cân nhắc negative caching TTL rất ngắn.

HTTP timeout / DNS failure / AS 503
  -> Không có kết quả "active" hay "inactive".
  -> Không tạo negative token state trong cache.
  -> Theo dõi dependency failure/circuit breaker riêng.
```

Một sai lầm thường gặp: cache `active:false` cho **mọi timeout** với TTL 5 phút. Khi AS phục hồi, user có token hợp lệ vẫn bị từ chối vì RS đang tin một **trạng thái không hề được AS xác nhận**. Ngược lại, cache `active:true` khi timeout còn nguy hiểm hơn vì tạo **authorization bypass**.

Nếu muốn giảm introspection storm với chuỗi token đoán ngẫu nhiên, có thể dùng **rate limiting, HMAC fingerprint, token format/length limits ở edge và negative cache rất ngắn** theo threat model. Không cần cho phép token chưa xác minh chỉ để tiết kiệm một remote call.

## 26. Phản hồi HTTP cho Client: 401, 403 hay 503?

Một read timeout khi AS introspection không phản hồi là **lỗi khả năng xác minh**, khác với **credential user invalid** và **permission bị thiếu**.

| Tình huống | Bằng chứng có được | Hành động RS | HTTP thường phù hợp |
| --- | --- | --- | --- |
| Không có Bearer token cho protected route | Chưa có credential | Authentication chưa đạt | **401** Bearer challenge |
| AS trả `active:false` | Token inactive trong context caller | Không xác thực | **401 `invalid_token`** khi phù hợp |
| Token active, thiếu `orders.read` | Authentication có thể hợp lệ nhưng authorization thất bại | Từ chối quyền | **403 `insufficient_scope`** khi phù hợp |
| Token đúng scope, sai order owner | Object authorization từ chối | Không trả dữ liệu | **403** hoặc **404** theo contract |
| Introspection read timeout | Không xác minh được | **Fail closed** | **503** khi có phân loại lỗi/handler phù hợp |
| Introspection AS HTTP 5xx | Dependency failure | **Fail closed** | **503/502** tùy gateway/contract |
| AS từ chối **RS caller credential** | RS không được phép introspect | Không coi token user invalid | **5xx hoặc service failure** theo thiết kế |
| RS bulkhead/circuit breaker mở | Hạ tầng xác minh tạm không phục vụ | Không cấp principal | **503** hoặc mã vận hành đã định nghĩa |

Ví dụ response cho lỗi availability theo **contract tự định nghĩa**, không phải quy định Spring mặc định:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://docs.example.test/problems/token-verification-unavailable",
  "title": "Authentication service temporarily unavailable",
  "status": 503,
  "requestId": "req-77a2"
}
```

**`Retry-After: 2` chỉ là giá trị minh họa**, phù hợp khi server có căn cứ đề xuất thời gian. Đừng thêm khi không thể ước lượng hoặc khi nó khiến Client retry đồng loạt. Response **không được lộ raw token, Client secret, hostname nội bộ không cần thiết hoặc full AS error body**.

### Spring default không tự bảo đảm status 503

Các exception do `OpaqueTokenIntrospector`, HTTP client hoặc `AuthenticationManager` có thể được wrap/translate khác nhau giữa Spring Security versions. Một **`AuthenticationEntryPoint` đơn lẻ** có thể không nhận biết nguyên nhân sau khi exception bị chuyển loại.

Muốn phân biệt read timeout với invalid token, phải thiết kế **typed failure ở đúng tầng**, error mapping/filter handling, và **integration test HTTP thực**. Không khẳng định chỉ cần `catch(SocketTimeoutException)` ở Controller là giải quyết được, vì controller có thể **chưa được gọi**.

## 27. Hướng xử lý ở Client: không refresh vô hạn khi RS trả timeout

Client thường áp dụng quy tắc “HTTP 401 → thử refresh access token”. Nhưng nếu AS introspection lỗi và RS **map nhầm timeout thành 401 `invalid_token`**, Client có thể:

- Dùng refresh token xin access token mới dù token cũ vẫn active.
- Nhiều tab/device cùng refresh, tạo **refresh token rotation race**.
- Tăng tải AS đang chậm, kéo dài outage.
- Logout user sai lý do hoặc xóa session không cần thiết.
- Bộc lộ refresh token qua các luồng retry/debug không phù hợp.

Đối với một **503 verification unavailable** đã định nghĩa, Client có thể **retry có backoff/jitter theo tổng deadline, giới hạn số lần và hiển thị lỗi tạm thời**, không tự suy token đã revoked.

**Không cố làm Client retry mãi**, dù 503 hay 401. Phải đặt retry budget, single-flight refresh khi phù hợp và giới hạn tài nguyên.

Refresh token thuộc **Client↔AS token endpoint**, **không đưa refresh token tới RS** để “thay access token khi introspection timeout”. RS không có nhiệm vụ dùng refresh grant thay cho Client.

## 28. AS caller secret sai và read timeout có thể cùng biểu hiện lỗi

Read timeout thường liên quan **mạng/AS latency**, nhưng trong một chuỗi sự cố:

1. RS deploy secret mới để gọi `/introspect`.
2. AS chưa active secret v2 hoặc từ chối RS caller.
3. Client/HTTP library retry không giới hạn do coi 401/403 của AS là transient.
4. Pool và threads RS đầy; từ góc nhìn API cuối cùng là **timeout**.

Nếu chỉ tăng `readTimeout` từ 800 ms lên 30 giây, sự cố **không được chữa**; nó có thể thành thread exhaustion.

Nên phân loại:

| Lỗi tại AS call | Nguồn điều tra |
| --- | --- |
| HTTP 401/403 của `/introspect` | Introspection credential/version, AS caller IAM, Client registration |
| HTTP 429 | AS rate limit, request burst, retry storm |
| HTTP 5xx | AS service/backend, deploy, database |
| TLS handshake/certificate | Trust store, hostname, mTLS certificate rotation |
| Connection refused/connect timeout | AS listener, LB, routing, network policy |
| Read timeout | AS queue/processing, response path, proxy, TCP |
| Malformed response | AS deployment/schema/serialization, intermediary |
| `active:false` | Token/grant state và caller disclosure policy |

**Đừng log secret để “so từng ký tự”.** Dùng secret version reference, deployment audit, AS caller authentication outcome và kiểm tra cấu hình mà không xuất giá trị.

Khi rotation **RS introspection client secret**, access/refresh token đã cấp **không mặc định bị revoke**; đây là các vòng đời riêng. Nếu AS token state bị compromise, cần xử lý theo incident phạm vi rộng hơn.

## 29. Đối chiếu opaque token với JWT khi AS chậm

Một quyết định kiến trúc là **opaque introspection** hay **JWT tự xác minh cục bộ**:

| Tiêu chí | Opaque access token | JWT access token |
| --- | --- | --- |
| Bước xác minh chính | RS hỏi AS/introspection (cache miss) | RS kiểm chữ ký và claims qua trusted keys |
| Read timeout tại `/introspect` | Ảnh hưởng trực tiếp khả năng xác minh khi cache miss | Không cần introspection nếu không dùng |
| AS offline | RS có thể không xác minh mới được | Có thể verify locally nếu trust/key có sẵn |
| Revocation trước `exp` | AS trả inactive với độ trễ cache/replication | Cần state/denylist/introspection khác để biết revoke sớm |
| Scope/audience | Dựa trên metadata được AS công bố + RS policy | Dựa trên verified claims + RS validators |
| PII trong raw token | Opaque reference không lộ trực tiếp | JWS payload thường đọc được dù đã ký |
| Key refresh | Thường không cần JWT verification key cho opaque | JWK/JWKS retrieval/caching có availability riêng |
| DPoP/mTLS | Binding metadata + proof verifier | Claims `cnf` đã verify + proof verifier |

**Không chuyển opaque sang “tự đoán JWT” như cơ chế fallback khi introspection timeout**. Việc dùng token loại nào phải theo **issuer/resource trust contract**, không dựa trên tình huống mạng tạm thời.

Nếu quyết định chuyển kiến trúc sang JWT để giảm remote dependency, phải đánh giá lại **revocation guarantees, key rotation, audience validation, token privacy và sender constraints**; đó là **quyết định sản phẩm bảo mật**, không chỉ chỉnh timeout.

## 30. DPoP và mTLS: timeout không cho phép bỏ sender proof

Một opaque access token có thể là **sender-constrained**:

- **DPoP (RFC 9449):** access token gắn public key, request có DPoP proof JWT, RS kiểm `ath`, `htm`, `htu`, `iat`, `jti`, signature, nonce và replay detection theo profile.
- **mTLS certificate-bound token (RFC 8705):** token gắn certificate thumbprint `cnf["x5t#S256"]`, RS đối chiếu với authenticated TLS client certificate.

Nếu AS introspection **read timeout**, RS chưa có binding metadata mới đáng tin và **không được fallback “cứ có Bearer token thì cho vào”**.

Ngay cả khi introspection positive cache còn hiệu lực, **sender-proof verification thường là request-specific**. Không lấy “request trước đã có DPoP proof đúng” làm lý do chấp nhận request hiện tại thiếu proof.

```text
Cached token state:
  active=true, aud=orders-api, cnf.jkt=key-thumbprint-K

Incoming request:
  DPoP proof signature invalid

Decision:
  DENY  # Cache token state không thay request-specific proof.
```

Một `OpaqueTokenIntrospector` chỉ nhận raw token string thường không có đủ **HTTP method, URL, proof hoặc peer cert** để xác minh DPoP/mTLS hoàn chỉnh. Phải có sender-verifier ở **request/TLS authentication layer**, không viết timeout fallback trong introspector.

## 31. AS nhiều region: có được chuyển endpoint khi timeout?

Giả sử RS ở region A gọi:

```text
https://auth-a.example.test/oauth2/introspect
```

và muốn fallback tới region B khi read timeout. Điều này **chỉ an toàn** khi:

1. B là **endpoint thuộc cùng trust domain hoặc một domain được ủy quyền rõ**, có certificate/TLS được xác minh.
2. RS credential có quyền introspection ở B theo AS contract.
3. Token/grant state ở B **được đồng bộ đủ nhanh**, đặc biệt **revocation visibility**.
4. `iss`, audience và caller disclosure policy nhất quán; B không trả metadata rộng hơn vì lỗi cấu hình.
5. Request routing không lấy URL từ **raw token/Client headers**.
6. Bounded retry/failover nằm trong **total deadline**.
7. Có test failover trong thời điểm **token vừa được cấp/revoked**, không chỉ test token cũ.

**Không gửi bearer token và RS Basic secret tới một URL chưa được phê duyệt** chỉ vì region A timeout. Đây có thể là **credential exfiltration và SSRF**. Một endpoint B kịp phản hồi nhưng trả **stale active:true sau revoke** cũng có thể nguy hiểm hơn fail closed tại A.

Load balancer/failover có thể là trách nhiệm của **AS/platform**, không nhất thiết cần Spring code custom. Dù đặt ở đâu, RS phải **giữ trust policy và revocation SLO**.

## 32. Observability: đo đúng read timeout mà không làm lộ credential

Gợi ý những số liệu nội bộ:

| Metric (tên minh họa) | Mục đích |
| --- | --- |
| `introspection_requests_total` | Tải AS theo region/result class |
| `introspection_read_timeout_total` | Lỗi đọc phản hồi chậm |
| `introspection_connect_timeout_total` | Lỗi kết nối TCP |
| `introspection_pool_acquire_timeout_total` | Pool hết capacity |
| `introspection_total_deadline_exceeded_total` | Deadline tổng vượt |
| `introspection_latency_ms` p50/p95/p99 | Độ trễ AS call và phân phối |
| `introspection_time_to_first_byte_ms` | Phân biệt processing với response-body delay |
| `introspection_http_5xx_total` | AS operational failure |
| `introspection_inactive_total` | Token inactive thực tế, không gộp outage |
| `introspection_policy_rejected_total` | Sai issuer/audience/exp/scope theo policy |
| `introspection_circuit_breaker_open_total` | Bảo vệ khỏi cascade |
| `introspection_bulkhead_rejected_total` | Admission/concurrency limit |
| `introspection_cache_hit_ratio` | Hiệu quả cache và đánh đổi freshness |
| `revocation_commit_to_enforced_ms` | Thời gian chặn thực tế sau revoke |

Đây **không phải tên metric Spring/Micrometer bắt buộc**. Chỉ dùng các dimensions có cardinality kiểm soát: **AS reference, RS, region, status/error class, token type đã được tin cậy, config version**.

**Không dùng raw token, `sub`, email, RS secret hoặc token fingerprint làm metric label**. Fingerprint dùng cho audit correlation cũng phải có quyền truy cập/retention riêng; không coi nó là dữ liệu ẩn danh tuyệt đối.

### Cần tách thời gian và lỗi theo chặng

Nếu chỉ có một metric `authentication_failed_total`, khó biết thất bại do:

- Client gửi token revoked.
- Token active nhưng thiếu audience/scope.
- AS xử lý chậm/read timeout.
- Pool acquire hết capacity.
- RS Basic credential bị từ chối.

Khi sự cố, **nguyên nhân phân loại đúng** giúp không bắt user logout/refresh liên tục hoặc tự tăng timeout vô hạn.

## 33. Logging và privacy khi introspection call chậm

Khi read timeout xảy ra, developer thường bật **HTTP wire logging** để quan sát requests. Đây có thể là **bề mặt rò token nghiêm trọng**:

```text
RS -> AS request có:
  Authorization: Basic <RS-client-credential>
  body: token=<raw-bearer-access-token>

AS -> RS response nếu thành công có thể có:
  sub, client_id, scope, aud, iss, exp, cnf
  và metadata nhạy cảm khác.
```

Một log không an toàn:

```java
// KHÔNG DÙNG: raw bearer token và secret có thể bị công bố.
// log.error("AS timeout. token={}, introspectionConfig={}",
//     token, introspectionClientSecret);
```

Một event tốt hơn:

```json
{
  "event_id": "evt-7b19",
  "request_id": "req-1ac3",
  "resource_server": "orders-api",
  "authorization_server_ref": "auth-primary",
  "region": "r1",
  "stage": "introspection_read",
  "reason_code": "READ_TIMEOUT",
  "configured_read_timeout_ms": 800,
  "decision": "VERIFICATION_UNAVAILABLE"
}
```

**Các giá trị chỉ là ví dụ**. Sự kiện này không ghi **token, Client secret, raw `sub`/email, URL query hoặc full introspection body**.

Kiểm logs ở mọi hop:

- Reverse proxy / API gateway phía Client→RS.
- `BearerTokenAuthenticationFilter` và custom resolver.
- HTTP client của RS→AS, kể cả Basic header và form body.
- Tracing/APM tự capture headers/request parameters.
- Error handler/stacktrace/heap dumps, support diagnostics.
- AS audit logs và load balancer.

Nếu cần correlate sự kiện theo token, chỉ dùng **HMAC fingerprint với khóa telemetry riêng**, được giới hạn retention/ACL; vẫn là **pseudonymous tracking data**, không phải dữ liệu ẩn danh tuyệt đối.

**Đừng bật ghi full HTTP traffic để “đo byte response đầu tiên”**. Dùng **timers/metrics từ client instrumentation** hoặc trace spans đã loại bỏ dữ liệu nhạy cảm.

## 34. Những anti-pattern về read timeout và remote resilience

1. **“Read timeout là tổng thời gian tối đa của HTTP request.”** Không bảo đảm; có thể là inactivity per read.
2. **“Connect timeout đủ để tránh introspection treo.”** Không: socket kết nối thành công nhưng AS đọc/trả chậm.
3. **“Đặt read timeout 0 là an toàn vì không có timeout bất ngờ.”** Nhiều HTTP API hiểu 0 là chờ vô hạn.
4. **“Client.setReadTimeout trên RestTemplate bất kỳ sẽ đổi introspector mặc định.”** Sai nếu introspector không sử dụng instance đó.
5. **“Timeout 800 ms và connect 250 ms bảo đảm tổng ≤1.050 ms.”** Sai do DNS, TLS, pool, retries, multiple reads.
6. **“Giảm timeout thật ngắn để luôn nhanh hơn.”** Gây false timeout và lỗi cho token hợp lệ nếu AS p99 cao.
7. **“Tăng timeout 60 giây để hết 503.”** Có thể che giấu AS lỗi và làm cạn servlet threads.
8. **“Mỗi timeout nghĩa token revoked.”** Sai: không có kết quả xác minh.
9. **“Timeout thì cho qua vì AS có vẻ đang bảo trì.”** Sai: fail-open.
10. **“Timeout thì cache active:true vô hạn.”** Sai: phá revocation/expiry guarantees.
11. **“Timeout thì cache active:false 10 phút.”** Sai: biến lỗi hạ tầng thành token state không có căn cứ.
12. **“Retry 5 lần không ảnh hưởng SLO API.”** Sai: retry cộng chờ và tăng AS load.
13. **“Retry mọi HTTP 401/403 của AS introspection.”** Sai: credential caller sai thường cần sửa config.
14. **“Retry `active:false` cho tới khi active.”** Sai: làm sai token-state semantics.
15. **“Circuit breaker open nghĩa bỏ qua authentication.”** Sai: giảm calls, nhưng protected requests phải fail closed nếu thiếu trusted validation.
16. **“Bulkhead đầy nghĩa Client chưa login.”** Sai: đó là dependency saturation.
17. **“Read timeout chặn được slow-trickle response.”** Không chắc; cần total deadline/response size limit.
18. **“Gateway timeout tự hủy I/O đang chờ trong RS.”** Không mặc định mọi HTTP client/cancellation path.
19. **“AS region B phản hồi được nên tự động an toàn để fallback.”** Không nếu trust/token state chưa thống nhất.
20. **“Token `active:true` đủ để gọi mọi API.”** Sai: issuer, audience, scope, expiry và object rights.
21. **“Với DPoP/mTLS, có cached token state thì không cần proof mới.”** Sai: sender proof là per request.
22. **“Read timeout khác nhau giữa app instances là không sao.”** Có thể gây error inconsistency và overload.
23. **“JWT fallback bằng decode raw opaque token sẽ cứu AS outage.”** Sai: sai trust model.
24. **“HTTP 503 từ RS luôn được Spring tự xử lý khi introspector timeout.”** Không mặc định; cần test exception mapping.
25. **“Read timeout metric nên có raw token làm label để debug.”** Sai: lộ credential/cardinality cao.
26. **“Chỉ test AS ngủ 2 giây là đủ.”** Chưa đủ DNS/connect/pool acquire/partial body/slow drip.
27. **“TLS lỗi thì tắt hostname verification rồi tăng timeout.”** Sai: có thể gửi bearer token/secret tới peer giả.
28. **“Mọi loại lỗi phải trả 401 để tránh thông tin.”** Có thể làm Client refresh storm và che incident, tùy error policy.
29. **“Đã rotate RS secret thì mọi access token cũ bị revoke.”** Không mặc định: credential lifecycles khác nhau.
30. **“Cache hit không cần authorization nữa.”** Sai: user/tenant/object rights và sender proof vẫn cần.
31. **“Reactive WebFlux tự tránh queue exhaustion.”** Không: backpressure và limits vẫn cần.
32. **“Introspection p50 tốt là đủ đặt timeout.”** Không: p95/p99 và region-dependent long tails quan trọng.

## 35. Kiểm thử read timeout với test AS chậm

Không nên test bằng cách gọi AS production hoặc cố tình làm nghẽn môi trường thật. Dùng **AS stub/test server** trên loopback hoặc network kiểm soát.

Một phương án với **WireMock 3.x** (test dependency được dự án quản lý) để mô phỏng AS chậm trả **first byte**:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Mẫu fixture, giả định WireMockServer đã khởi động trên port test.
stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withFixedDelay(1800) // ms: chậm hơn read timeout 800 ms.
        .withBody("""
            {
              "active": true,
              "iss": "https://auth.example.test",
              "aud": ["https://orders-api.example.test"],
              "scope": "orders.read",
              "sub": "orders-user-7c2"
            }
            """)));
```

**Đoạn trên là fixture, không phải test độc lập**: cần tạo `WireMockServer`, cấu hình `stubFor` đúng instance/server, khai báo test AS URI cho introspector, và controller/security chain của ứng dụng. JSON fixture cố ý chưa có `exp`; nếu hợp đồng RS yêu cầu, cần thêm `exp` hợp lệ tại thời điểm test, **không dùng một timestamp cố định đã hết hạn**.

### Tại sao cần test HTTP thật?

`@WithMockUser` hoặc Spring Security Test `opaqueToken()` có thể **tạo Authentication giả**, bỏ qua **HTTP introspection**; hai cách này **không chứng minh read timeout đã được áp dụng**.

Một integration test có:

1. MockMvc gửi request thực có `Authorization: Bearer test-token`.
2. Spring Security filter chain đọc Bearer credential.
3. `OpaqueTokenIntrospector` thật tạo HTTP request tới test AS.
4. WireMock/test AS chậm phản hồi.
5. Client HTTP timeout, RS **không vào protected controller**.
6. Error response được kiểm theo **đúng handler/contract đã triển khai**.
7. Test instrumentation bảo đảm request không log raw token/caller secret.

**Nếu chỉ gọi trực tiếp `restTemplate.getForObject(...)` trong một unit test**, bạn chỉ chứng minh timeout của RestTemplate riêng, không chứng minh Spring Resource Server đang sử dụng nó.

### Một kiểm thử giới hạn thời gian

```text
Given:
  connect timeout = 250 ms
  read timeout = 800 ms
  stub AS waits 1.800 ms before first response
  no positive cache for test-token

When:
  GET /api/orders/42 with Authorization: Bearer test-token

Then:
  AS introspection call times out
  protected orderService is NOT invoked
  no Authentication with orders.read is established
  response follows operational error contract (e.g. 503 if configured)
  metric introspection_read_timeout_total increments
  logs do not contain test-token or client secret
```

**Đừng assert thời gian chính xác bằng một số tuyệt đối cứng trên CI quá tải**. Thay vào đó, kiểm timeout xảy ra trong **một khoảng hợp lý** và đo phân phối qua nhiều lần chạy khi đánh giá performance.

## 36. Test matrix: timeout, kết quả token và ranh giới bảo mật

| ID | Điều kiện test | Kết quả cần chứng minh |
| --- | --- | --- |
| T01 | Token active, AS trả nhanh | Authentication được xây, còn kiểm scope/object |
| T02 | Token inactive, AS trả nhanh | Không tạo principal; thường 401 |
| T03 | AS không gửi byte đầu tới hết read timeout | Fail closed, error availability |
| T04 | AS gửi vài byte rồi dừng quá inactivity timeout | Không chấp nhận response không hoàn tất |
| T05 | AS gửi byte nhỏ giọt trong nhiều giây | **Total deadline** chặn nếu socket timeout không chặn |
| T06 | DNS lookup trì hoãn | Deadline tổng/OS semantics được hiểu rõ |
| T07 | TCP connect timeout | Không bị nhầm thành read timeout |
| T08 | TLS handshake/certificate failure | Không tắt verify để hồi phục |
| T09 | Pool acquire hết thời gian | Không xếp hàng vô hạn |
| T10 | AS trả HTTP 429 | Rate-limit/backoff, không coi token inactive |
| T11 | AS trả HTTP 5xx | Fail closed, breaker có thể ghi nhận failure |
| T12 | RS introspection Basic credential sai | Không map thành user token revoked |
| T13 | HTTP 200 thiếu `active`/body malformed | Từ chối do contract violation |
| T14 | Token active nhưng issuer sai | Từ chối bằng RS trust validator |
| T15 | Token active nhưng audience sai | Từ chối token của API khác |
| T16 | Token active nhưng scope thiếu | Thường 403 sau authentication |
| T17 | Token scope đúng nhưng order owner sai | Business policy từ chối |
| T18 | Token vừa hết `exp` | Không cấp quyền, cache không vượt expiry |
| T19 | AS revoke token, cache positive còn 2 s | Đo stale window đúng budget |
| T20 | Cache hết hạn và AS read timeout | Không dùng stale-if-error không được duyệt |
| T21 | Negative cache `active:false` có TTL ngắn | Không tạo false active, lifecycle rõ |
| T22 | AS timeout, retry budget không còn | Không retry vượt caller deadline |
| T23 | AS lỗi nhiều, breaker open | Không gửi thác lũ; protected request fail closed |
| T24 | Bulkhead đạt capacity | Không tạo request queue vô hạn |
| T25 | AS region failover nhưng replica lag | Không chấp nhận token đã revoke ở region khác ngoài SLO |
| T26 | DPoP-bound token thiếu proof | Reject dù cache introspection còn hạn |
| T27 | mTLS-bound token sai peer cert | Reject, không fallback bearer-only |
| T28 | User/Client có cùng `sub` ở hai issuer | Không trộn identity/cache key |
| T29 | Read timeout config chỉ được bind nhưng không được dùng | Integration test phát hiện timeout không có hiệu lực |
| T30 | Client nhận 503 verification unavailable | Bounded retry, không refresh vô hạn |
| T31 | Read timeout config đổi qua rollout | Mọi pod dùng đúng phiên bản/giá trị |
| T32 | Proxy/APM debug trong sự cố | Không xuất raw token/RS secret |

**Tối thiểu phải có negative tests T03, T05, T12, T14, T15, T20, T23, T26/T27 nếu áp dụng và T29**; chúng kiểm các lỗi dễ dẫn đến fail-open hoặc timeout cấu hình nhưng không có tác dụng.

## 37. Chaos testing: mô phỏng AS chậm ở nhiều lớp

Một test server có `Thread.sleep(2000)` trước khi trả HTTP 200 chỉ bao phủ **delay trước response**, chưa đủ để kết luận hệ thống chịu lỗi tốt. Chaos scenarios nên gồm:

- **Delay first byte**: AS queue/DB chậm; read timeout.
- **Slow-drip body**: gửi từng chunk trước mỗi read timeout; kiểm total deadline/response size.
- **Partial response rồi close**: không parse JSON thiếu `active` thành hợp lệ.
- **Connection reset**: phân loại transport failure.
- **Connect blackhole**: connect timeout, không chỉ read timeout.
- **DNS resolution failure**: kiểm OS/HTTP client behavior thực.
- **TLS certificate mismatch**: giữ fail-closed, không trust-all.
- **Connection pool saturation**: nhiều cache misses đổ vào AS.
- **AS HTTP 429**: kiểm retry budget, `Retry-After` và rate limits.
- **Replica inconsistency**: token vừa issue/revoke, một region trả state cũ.
- **Circuit breaker half-open**: probe hữu hạn, không stampede.
- **Client cancellation**: Client bỏ request, upstream I/O có được hủy/giải phóng không.
- **Rolling secret rotation**: một số pods dùng RS credential cũ và bị AS từ chối.

### Các chỉ số pass/fail trong chaos test

```text
Security invariants:
  - Không chấp nhận token chưa xác minh.
  - Không tạo principal có quyền khi AS call fail.
  - Không chấp nhận wrong audience/expired/insufficient scope.
  - Không dùng stale cache ngoài TTL/revocation budget.
  - Không bypass DPoP/mTLS proof.

Resilience invariants:
  - In-flight calls/pool queues vẫn hữu hạn.
  - Deadline/response policy được tuân thủ.
  - Breaker giảm call storm mà không fail open.
  - Metrics phân biệt timeout với inactive.
  - Service phục hồi khi AS trở lại bình thường.
```

**Kiểm ở staging/test** với AS không chứa token production. Không tạo “thử nghiệm tải” nhắm AS thật nếu chưa có phép thử kiểm soát và phối hợp vận hành.

## 38. Case study: orders-api và AS chậm do token state database

Một hệ thống giả định:

- **Spring Boot 3.x / Spring Security 6.x Servlet MVC** chạy 6 RS pods.
- AS có 3 replicas, token/grant state lưu trong database.
- Client gọi `GET /api/orders/{id}` bằng opaque access token.
- RS dùng introspection qua HTTPS với credential riêng.
- Route yêu cầu `SCOPE_orders.read`; service kiểm ownership/tenant.
- Positive introspection cache TTL tối đa **2 giây**, giả định đã được security review.
- API response SLO mục tiêu **2 giây**, ngân sách authentication 1.100 ms.
- **Connect timeout 250 ms, read timeout 800 ms** được cấu hình trong HTTP client thực.

### Giai đoạn 1 — bình thường

```text
Introspection p50: 40 ms
Introspection p99: 180 ms
Cache hit ratio: 65%
AS errors: rất thấp
RS request concurrency: trong ngưỡng cho phép
```

Các số trên **chỉ là giả định case study**, không phải benchmark Spring.

### Giai đoạn 2 — AS database bị chậm

Một AS replica mất 1.500 ms để truy vấn token state. Những introspection cache misses rơi vào replica này **chạm read timeout**. Nếu RS không cấu hình deadline/pool, request threads tích tụ.

Giải pháp sai:

```text
Increase readTimeout to 60s
Disable circuit breaker
Accept any token when timeout
Keep last active:true forever
```

Giải pháp đúng hướng:

1. **Phân loại** lỗi read timeout riêng với `active:false`.
2. **Fail closed** cho request không có cache tin cậy còn hạn.
3. **Tách tải** qua bounded pool/bulkhead; không retry vô hạn.
4. **Circuit breaker** giới hạn call khi lỗi AS tăng.
5. **AS team** điều tra database query/index/pool/replica routing, không chỉ sửa RS.
6. **Theo dõi** API availability, AS p99, cache freshness và revocation SLO.
7. Chỉ chỉnh timeout qua **canary** nếu có bằng chứng latency/SLO cho phép, không bỏ validator.

### Giai đoạn 3 — AS phục hồi

Breaker chuyển half-open với số probes giới hạn, các RS làm mới introspection khi cache miss; không “hồi sinh” các token từng bị AS trả `active:false`. Nếu các token có metadata sai issuer/audience, RS tiếp tục từ chối, dù AS đã nhanh lại.

### Giai đoạn 4 — user token bị revoke trong outage

Giả sử AS revoke T1 trong lúc một RS đã cache dương. RS có thể chấp nhận T1 **tối đa trong cửa sổ freshness đã được cho phép** nếu chưa invalidation; sau TTL khi cần introspection nhưng AS vẫn timeout thì **phải từ chối**. Đừng hứa “read timeout = revoke lập tức”; đó là **cơ chế fail-closed khi xác minh mới thất bại**, còn cửa sổ cache cũ do TTL quyết định.

### Học được gì?

**Read timeout là một giới hạn vận hành, không phải bộ kiểm token.** Muốn vừa an toàn vừa đủ availability cần thiết kế cùng **AS performance, budget, cache TTL, revocation propagation, error classification, client retry và quyền nghiệp vụ**.

## 39. Runbook sự cố và checklist production

### 39.1. Khi `introspection_read_timeout_total` tăng đột biến

**Bước 1 — Xác nhận triệu chứng.**

1. Xác định những **RS/region/AS endpoints** bị ảnh hưởng, thời điểm bắt đầu, tỷ lệ cache misses.
2. So sánh **p95/p99 introspection, TTFB, pool wait, connect/TLS time** với baseline.
3. Đo số **in-flight HTTP calls, servlet threads bị giữ, connection pool pending, breaker state**.
4. Phân biệt **read timeout** với `active:false`, AS 401 do RS credential, 429, 5xx và TLS failure.

**Bước 2 — Cô lập nguồn.**

5. Kiểm **network/proxy/LB** có thêm latency, DNS hoặc đổi định tuyến.
6. Đối chiếu **AS deployment, database token lookup, replication lag, rate limits**.
7. Kiểm **thay đổi cấu hình RS HTTP client**: bean có thật dùng request factory đang đặt timeout không?
8. Kiểm thời điểm **secret rotation** và introspection caller authentication.
9. Phân biệt AS bị chậm toàn diện với một replica/region bị suy giảm.

**Bước 3 — Bảo vệ an ninh và tài nguyên.**

10. Xác nhận **protected API fail closed** khi cache không còn hợp lệ.
11. Giữ bounded **retry, pool, bulkhead, circuit breaker**; không bật allow-all.
12. Không tự tăng positive cache TTL hoặc chấp nhận stale token vượt **revocation SLO**.
13. Nếu AS failover, chỉ dùng **trusted endpoint** có token/grant state và revocation consistency được phê duyệt.
14. Theo dõi **Client retry/refresh storm**; trả lỗi availability theo HTTP contract đã kiểm thử.

**Bước 4 — Khôi phục và hậu kiểm.**

15. AS team xử lý nguyên nhân gốc; RS canary kiểm latency/response/timeouts khi AS hồi phục.
16. Nếu chỉnh read timeout, chạy load/chaos tests ở mức an toàn và quan sát **p99, connection concurrency, false timeouts**.
17. Đảm bảo mọi RS instance dùng **cùng policy version** và secrets hợp lệ.
18. Kiểm revoke được thực thi trong SLO sau outage.
19. Kiểm logs/APM trong lúc debug **không bị lộ Bearer token hoặc introspection credential**.
20. Cập nhật runbook, cảnh báo và test cho failure mode đã gặp.

### 39.2. Checklist kỹ thuật trước khi phát hành

| Kiểm tra | Tiêu chí PASS |
| --- | --- |
| HTTP client thực sự có read timeout? | Test AS delayed response chứng minh timeout hoạt động |
| Connect timeout được tách? | Connect failure test phân biệt với read failure |
| Pool acquire timeout có giới hạn? | Test pool saturation |
| TLS handshake/transport deadline được hiểu? | TLS/DNS/proxy failure tests |
| Có total request/authentication deadline? | Slow-drip/cancellation tests |
| Timeout dựa trên SLO thực đo? | Latency p95/p99 và budget được review |
| HTTP client không dùng timeout 0 vô hạn? | Config validation và runtime check |
| Đúng Spring introspector/`SecurityFilterChain`? | Integration test filter thực, không chỉ bean unit test |
| AS URL là trusted config qua HTTPS? | Không có Client-controlled URL/SSRF |
| RS caller secret an toàn? | Secret manager, audit, không lộ log |
| `active:false` phân biệt outage? | Contract tests và metrics |
| Sai issuer/audience/exp/scope bị chặn? | Negative token validation tests |
| Có object/tenant authorization? | Cross-user/cross-tenant tests |
| Read timeout fail closed? | Không gọi protected Controller/service |
| 401/403/503 phân loại đúng? | Error mapping/Client behavior tests |
| Retry count/budget hữu hạn? | Load và fault injection |
| Circuit breaker không mở quyền? | Test breaker open không tạo principal |
| Bulkhead/pool bounded? | Concurrency saturation test |
| Cache TTL không vượt expiry/revoke budget? | Token revoke/expire tests |
| Cache hết hạn không được hồi sinh khi outage? | Stale-if-error negative test |
| DPoP/mTLS proof vẫn phải kiểm? | Binding/replay tests |
| AS failover không đi tới endpoint lạ? | Trusted routing + consistency tests |
| Logs/trace an toàn? | Không có raw token/Client secret/PII không cần |
| Reactive stack có timeout/cancellation đúng? | WebTestClient + client instrumentation |
| Rollout và rollback không giảm bảo mật? | Canary, alerts, security invariants |

### 39.3. Những điều tuyệt đối không làm trong sự cố

```text
Không:
  - disable token introspection cho protected API rồi allow all;
  - biến timeout thành active:true hoặc refresh token;
  - lấy raw opaque token parse như JWT để tự cấp quyền;
  - dùng cached active:true sau TTL trừ khi có cơ chế tin cậy
    đã được thiết kế riêng và được phê duyệt phù hợp threat model;
  - tắt TLS certificate verification;
  - gửi token/RS secret sang AS URL do Client chọn;
  - tăng retry hoặc read timeout vô giới hạn;
  - log raw Authorization/Basic credential để debug.
```

## 40. Câu hỏi tự kiểm tra và tổng kết

### 40.1. Câu hỏi lý thuyết

1. **Read timeout** là gì trong một HTTP client blocking, và nó khác **connect timeout** như thế nào?
2. Vì sao read timeout **không đồng nghĩa** total request deadline?
3. Một response gửi **mỗi 700 ms một chunk** có thể tránh read timeout 800 ms bằng cách nào?
4. Tại sao cần giới hạn cả **response size** khi gọi token introspection?
5. Những chặng **DNS, TLS handshake và pool acquisition** có thể nằm ngoài read timeout ra sao?
6. Trong Spring Security Servlet, remote introspection được gọi từ thành phần nào?
7. Vì sao `BearerTokenResolver` không thể tự phân loại token đã revoke khi AS timeout?
8. Tạo một bean `RestTemplate` có read timeout đã đủ bảo đảm `OpaqueTokenIntrospector` dùng timeout mới chưa?
9. Khi tự định nghĩa `app.security.introspection.read-timeout-ms`, ứng dụng cần làm những bước binding/wiring nào?
10. Trong WebFlux, tại sao `responseTimeout` của Netty không nên tự được coi là deadline toàn bộ `Mono`?
11. Nếu read timeout của AS là 800 ms và API deadline là 2.000 ms, làm sao phân bổ ngân sách cho DB/business work?
12. Khi AS trả `{"active":false}`, đó có phải lỗi timeout không?
13. Khi AS timeout, RS có thể mặc định coi token inactive hoặc active không? Vì sao?
14. Trong RFC 7662, trường response nào bắt buộc? Các metadata issuer/audience/scope/exp có thể được yêu cầu thêm theo contract ra sao?
15. Vì sao `active:true` của token cấp cho `billing-api` không đủ để dùng tại `orders-api`?
16. Read timeout có ảnh hưởng trực tiếp tới `exp` của token không?
17. Positive introspection cache cần giới hạn TTL theo những đại lượng nào?
18. Khi cache đã hết TTL và AS timeout, RS phải xử lý như thế nào?
19. Vì sao cache theo `sub` thay vì token + trust context có thể sai?
20. Negative cache `active:false` khác việc cache lỗi read timeout ra sao?
21. AS revoke token, RS có positive cache 2 giây: rủi ro stale state là gì?
22. Khi AS timeout, có nên tự động retry 5 lần không? Cần xét deadline nào?
23. Khi nào circuit breaker nên tính một lần thất bại vào failure rate, và tại sao `active:false` không phải lỗi AS?
24. Bulkhead giúp gì cho **Servlet thread starvation**?
25. Vì sao một AS endpoint fallback phải được nằm trong trust allowlist và có revocation consistency?
26. Khi introspection HTTP 401/403 do RS caller secret sai, vì sao không được quy thành user token revoked?
27. Vì sao API trả 503 do xác minh không sẵn sàng có thể hợp lý hơn 401 `invalid_token` trong một số hợp đồng?
28. Một HTTP 503 có nên khiến Client tự động dùng refresh token liên tục không?
29. Nếu token DPoP/mTLS-bound còn trong positive cache, những kiểm tra request-specific nào vẫn phải chạy?
30. Trong Spring Security Test, vì sao `opaqueToken()` post-processor không chứng minh HTTP read timeout?
31. Test **slow first byte** khác test **slow body trickle** thế nào?
32. Vì sao cần kiểm hủy upstream I/O khi Client đã disconnect?
33. Những metrics nào giúp phân biệt AS read timeout với pool acquire timeout và TCP connect timeout?
34. Những trường nào tuyệt đối không nên log khi AS timeout?
35. Trong case study orders-api, vì sao tăng read timeout từ 800 ms lên 60 giây có thể làm outage lan rộng?

### 40.2. Bài tập thiết kế

Cho một **Spring Boot orders-api** có:

```text
Peak rate: 1.000 requests/second
Introspection cache miss ratio: 30%
AS p50 latency: 40 ms
AS p99 latency: 700 ms
API target p99: 2.000 ms
Revocation staleness budget: tối đa 5 giây
Deployment: 2 regions; AS có token state replication
```

Hãy xây:

1. **Bảng phân bổ latency budget** cho edge, authentication, business logic, serialization và margin.
2. **Cấu hình read/connect/pool/deadline** cho HTTP client thực dùng bởi introspector, không chỉ một property không được bind.
3. **Con số in-flight introspection** theo Little's Law với latency trung bình giả định, kèm chú thích giới hạn phép tính.
4. **Retry/circuit breaker/bulkhead policy** không vượt API deadline, không fail open.
5. **Positive cache key + TTL + invalidation** phù hợp `exp` và revocation budget.
6. **Error contract 401/403/503** phân biệt inactive token, missing scope và AS read timeout.
7. **Ma trận test** cho slow first byte, slow drip, pool saturation, AS 5xx, revoked token và wrong audience.
8. **Runbook** theo dõi AS p99/read timeout, xác định sự cố region, đảm bảo TLS/secret không lộ.
9. **DPoP/mTLS extension** giữ sender proof per request, không chỉ dựa vào cached token state.
10. **Canary rollout plan** cho timeout policy cùng số đo xác nhận/rollback không mở quyền.

**Tiêu chí đạt:** Chỉ ra được **read timeout kiểm soát chờ I/O chứ không xác minh token**, có **deadline tổng và giới hạn đồng thời** bảo vệ RS, không cho token chưa xác minh đi vào protected service, phân biệt lỗi AS với token state, và không làm giảm **issuer/audience/scope/expiry/revocation/sender-binding/object authorization**.

**Ghi nhớ:** **Read timeout** là giới hạn thời gian đọc từ kết nối khi **Spring Resource Server** gọi **AS introspection cho opaque OAuth 2.0 access token**; nó **không phải token expiration, không phải kết quả `active:false` và không luôn là deadline toàn bộ request**. Cần kết hợp **connect/TLS/pool wait timeout, total deadline, bounded retry/jitter, circuit breaker, bulkhead và metrics**. Phải bảo đảm HTTP client **thực sự được `OpaqueTokenIntrospector` sử dụng**; một property chưa bind hoặc một `RestTemplate` khác không có tác dụng. Khi AS chậm hoặc không trả phản hồi, **fail closed** nếu không có cached validation còn hiệu lực theo policy; **không giả lập principal, không gia hạn stale `active:true`, không bỏ issuer/audience/scope/expiry và quyền trên đối tượng**. Cache giúp hiệu năng nhưng ảnh hưởng **revocation freshness**; sender-constrained token vẫn cần **DPoP/mTLS proof theo từng request**. **Resilience an toàn nghĩa bảo vệ cả độ sẵn sàng lẫn ranh giới xác thực, không đánh đổi một bên bằng việc bỏ bên kia.**
