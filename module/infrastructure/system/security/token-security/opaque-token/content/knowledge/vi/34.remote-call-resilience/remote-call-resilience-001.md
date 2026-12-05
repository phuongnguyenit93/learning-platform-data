# Timeout introspection: thiết kế thời gian chờ an toàn cho opaque access token

**Chương:** Remote call resilience  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Timeout introspection** là giới hạn thời gian Resource Server (RS) dành cho việc gọi **OAuth 2.0 Token Introspection Endpoint** của Authorization Server (AS) để xác minh **opaque access token**. Trong OAuth 2.0, bearer token có thể là một chuỗi không tự mô tả: RS không thể chỉ nhìn vào chuỗi rồi suy ra token đã bị thu hồi, còn hạn, thuộc audience nào hoặc có scope gì. RS phải có **bằng chứng xác thực đáng tin**, thường là kết quả introspection theo **RFC 7662**.

Gọi introspection là một **remote call trên critical path** của request được bảo vệ. Nếu mạng chậm, DNS không phản hồi, connection pool hết chỗ, TLS handshake treo, AS trả response từng phần, hoặc AS thực sự quá tải, việc kiểm token có thể kéo dài và giữ nhiều thread/connection tại RS. **Đặt một timeout duy nhất không tự bảo vệ toàn bộ chuỗi gọi**: cần phân biệt timeout ở từng giai đoạn và **deadline end-to-end**.

Mục tiêu của bài là giải thích cách chọn **time budget**, cấu hình **Spring Security `OpaqueTokenIntrospector`**, phân loại timeout so với `active:false`, áp dụng **fail closed**, giới hạn retry, circuit breaker, bulkhead và cache, đo độ trễ/tải, cùng kiểm thử các kịch bản hỏng có kiểm soát. Bài liên kết timeout với **scope, audience, expiration, revocation, privacy và tính sẵn sàng**, vì một lỗi resilience không được trở thành một lỗi cấp quyền.

> **Phiên bản:** Các ví dụ Java hướng tới **Spring Security Servlet Resource Server, Spring Security 6.5+** và Spring Framework tương thích, sử dụng `SpringOpaqueTokenIntrospector`. API HTTP client, kiểu tham số timeout và builder có thể khác giữa Spring Framework/Spring Security 6.x và 7.x; cần đối chiếu Javadoc/BOM của ứng dụng trước khi triển khai. `RestClientOpaqueTokenIntrospector` là lựa chọn trong **Spring Security 7.1+**, không mặc định có ở 6.x/7.0. Với WebFlux, dùng `ReactiveOpaqueTokenIntrospector` và bộ timeout **non-blocking**, không dùng Servlet `RestTemplate` để chặn event loop.

## 1. Timeout introspection nằm ở đâu trong luồng xác thực?

Client gọi Resource Server:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_ACCESS_TOKEN
Accept: application/json
```

Trong Spring Security Servlet, chuỗi xử lý điển hình:

```text
OAuth Client
  -> HTTPS API Gateway
  -> Resource Server
       -> BearerTokenAuthenticationFilter
       -> OpaqueTokenAuthenticationProvider
       -> OpaqueTokenIntrospector
            -> HTTP POST /introspect -> Authorization Server
                 -> Token Store / grant state
            <- JSON {active: true/false, scope, aud, exp...}
       -> Authentication (chỉ khi có bằng chứng hợp lệ)
       -> authorization theo audience/scope/tenant/object
  <- API response
```

Điểm cần chú ý là **RS đang xác thực người gọi**, còn AS là **dependency cung cấp quyết định trạng thái token**. Chậm trễ của AS làm request tới API chậm, nhưng **không cho RS quyền tự suy token active**.

### Sơ đồ có nhánh timeout

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant RS as Resource Server
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    C->>G: GET /orders, Bearer A
    G->>RS: Forward authenticated transport
    RS->>I: introspect(A), within time budget
    I->>AS: POST /introspect, token=A + RS credential
    alt AS trả kết quả đúng hạn
        AS-->>I: 200, active=true/false, metadata
        I-->>RS: Principal hợp lệ hoặc lỗi token invalid
        RS-->>G: API result hoặc 401/403
    else AS quá hạn / không có kết quả tin cậy
        I--xRS: Timeout/dependency error
        RS->>RS: Fail closed, không tạo principal mới
        RS-->>G: Failure response theo API contract
    end
    G-->>C: Response cuối
```

Trong nhánh timeout, RS có thể dùng **introspection cache còn hiệu lực và được AS/policy cho phép** nếu kiến trúc có cache. Không được dùng principal cache đã hết TTL, không tự gia hạn `exp`, và không biến timeout thành `active:true`.

## 2. RFC 7662: `active:false` khác timeout

Introspection request theo **RFC 7662** là HTTP POST, `application/x-www-form-urlencoded`, chứa `token` trong body:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

**Credential Basic là của RS**, được AS xác thực/phân quyền để introspect, không phải access token Client đang yêu cầu kiểm. Request phải đi qua TLS an toàn, URL endpoint lấy từ cấu hình tin cậy; không đưa raw token vào query string hoặc log HTTP.

Khi AS kiểm token đang hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-demo-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Khi AS trả token inactive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**`active` là Boolean bắt buộc trong response introspection hợp lệ**. `active:false` là **một kết luận AS đã xử lý request**, còn **timeout là RS chưa nhận được kết luận hợp lệ**. HTTP 200 của endpoint introspection cũng **không tự đồng nghĩa token active**.

| Sự kiện | RS biết được gì? | Có được tạo `Authentication` hợp lệ? |
|---|---|---|
| HTTP 200, `active:true`, metadata đáp ứng policy | AS chấp nhận token tại thời điểm kiểm. | Có thể, sau kiểm audience/issuer/những điều kiện bắt buộc. |
| HTTP 200, `active:false` | AS không công nhận token hoặc RS không được quyền biết trạng thái. | **Không**. |
| TCP connect timeout | Chưa có kết nối tới AS. | **Không**, trừ cache còn hạn được phép. |
| Read/response timeout | Không có response introspection đầy đủ đúng hạn. | **Không**, trừ cache còn hạn được phép. |
| AS HTTP 401/403 | Credential/phân quyền RS→AS sai hoặc policy AS từ chối. | **Không**; đây không phải kết luận Client token expired. |
| AS HTTP 429 | Rate limit từ AS. | **Không**, nếu không có dữ liệu cache hợp lệ. |
| AS HTTP 500/502/503 | AS/dependency hỏng. | **Không**, nếu không có dữ liệu cache hợp lệ. |
| HTTP 200, JSON hỏng hoặc `"active":"true"` | Không có response hợp lệ theo schema. | **Không**. |
| Cache `active:true` còn hợp lệ theo `exp`/TTL/`no-store`/revocation policy | Có bằng chứng đã xác minh trong cửa sổ được chấp thuận. | Có thể, nhưng vẫn kiểm audience, scope và quyền mỗi request. |

**Nguyên tắc trung tâm: fail closed ≠ đánh đồng mọi lỗi thành “token invalid”**. Khi AS quá tải, RS không thể chứng minh token active; RS phải không cấp quyền, nhưng observability/HTTP error mapping cần phân biệt sự cố dependency với token bị từ chối.

## 3. Các loại timeout: một con số không đủ

Một lần gọi HTTPS tới AS có thể trải qua nhiều pha. Mỗi pha có giới hạn riêng hoặc dùng chung deadline:

```text
T0 ── DNS ── acquire pool ── TCP connect ── TLS ── write POST
                                             │
                                             └── wait first byte
                                                     │
                                                     └── read entire JSON
                                                             └── parse
                                                                 Tfinish
```

| Loại timeout | Đo giai đoạn nào? | Điều nó **không** bảo đảm |
|---|---|---|
| **DNS resolution timeout** | Phân giải hostname của AS. | `connectTimeout` của mọi client **không nhất thiết** bao phủ mọi vấn đề DNS/OS resolver. |
| **Connection-pool acquire timeout** | Chờ mượn một kết nối từ pool. | TCP/connect/read timeout không thay giới hạn chờ trong queue của pool. |
| **TCP connect timeout** | Mở kết nối TCP tới địa chỉ AS. | Không giới hạn toàn bộ TLS/read/body hoặc retry. |
| **TLS handshake timeout** | Xác thực kênh TLS, trao đổi handshake. | Không phải mọi HTTP client có option độc lập; có thể phụ thuộc connect/response/global deadline. |
| **Request-write timeout** | Gửi POST headers/body. | Read timeout không nhất thiết giới hạn upload nếu network mắc kẹt. |
| **Time to first byte / response timeout** | Chờ server gửi phản hồi. | Có thể chưa bao trọn đọc body khi server gửi chậm từng phần. |
| **Socket/read timeout** | Chờ dữ liệu khi đọc từ socket. | Với một số client, đây là **inactivity timeout**: nhiều chunk rải rác có thể kéo dài tổng thời gian. |
| **Total call deadline** | Từ lúc RS bắt đầu thao tác đến lúc có kết quả đầy đủ. | Cần cấu hình theo client/thư viện và propagation đúng; không tự có chỉ vì đã đặt read timeout. |
| **Request/API deadline** | Thời gian tối đa của toàn request RS, gồm authentication và business. | Không thể bắt buộc AS đã dừng xử lý chỉ vì Client/Gateway đã timeout. |

**Không nhất thiết mọi thư viện đều có từng option trong bảng**. Quan trọng là biết HTTP transport thực tế đang dùng (`RestTemplate`, `RestClient`, Apache HttpClient, JDK HttpClient, Netty...), kiểm ý nghĩa của từng setting và đo **end-to-end elapsed time**.

### Ví dụ: read timeout không phải tổng deadline

```text
readTimeout = 500ms
AS sends one JSON chunk every 400ms, repeatedly.
Socket stays "active" between chunks.

Potential total elapsed: many seconds, despite readTimeout=500ms.
```

Ứng dụng cần một **tổng deadline** hoặc giới hạn tổng response theo khả năng HTTP client, cùng **maximum response size** hợp lý và không parse JSON không giới hạn. Không nên dựng một `Future.get(timeout)` rồi tưởng socket bị cancel chắc chắn nếu underlying HTTP operation vẫn chạy.

## 4. Đo timeout theo đồng hồ nào?

**Wall clock** (thời gian lịch như `Instant.now()`) dùng cho `exp`, `nbf` và timestamp introspection. Nhưng để đo **elapsed latency** và timeout nội bộ, nên dùng **monotonic clock** hoặc deadline mechanism của HTTP client/framework:

```text
elapsed = monotonic_now - monotonic_start
remaining = overall_budget - elapsed
```

Wall clock có thể thay đổi do đồng bộ NTP/chỉnh giờ, làm phép đo duration sai nếu dùng trực tiếp. Với Java, `System.nanoTime()` phù hợp để đo khoảng thời gian trong cùng process, không phải timestamp lưu trữ hoặc chia sẻ giữa nhiều máy.

### Pseudocode về deadline

```text
deadline = monotonic_now + total_introspection_budget

for each stage:
    remaining = deadline - monotonic_now
    if remaining <= 0:
        raise IntrospectionDeadlineExceeded
    perform_stage_with_timeout_at_most(remaining)

if no_valid_complete_introspection_result:
    deny_protected_request
```

Đây là **mô hình nguyên tắc**, không phải hàm có sẵn trong `OpaqueTokenIntrospector`. Việc dùng HTTP client có cơ chế hủy, propagate deadline và giải phóng connection mới quyết định liệu timeout thực sự ngừng tiêu thụ tài nguyên hay chỉ ngừng chờ ở caller.

## 5. Phân bổ deadline từ Client tới AS

Một request có nhiều tầng time budget:

```text
Client timeout:       2,500 ms
API Gateway timeout:  2,000 ms
Resource Server budget: 1,600 ms
  - request filtering:    100 ms
  - introspection budget: 600 ms
  - business + database:  600 ms
  - response/margin:      300 ms
```

Các số trên là **ví dụ thiết kế**, không phải “giá trị chuẩn” của OAuth hay Spring Security. Budget thực tế phải dựa vào p95/p99 network latency, AS capacity, traffic, cache miss và SLO của API.

### Quy tắc chọn timeout

1. **Deadline phía trong nhỏ hơn phía ngoài**: để RS có cơ hội trả lỗi có kiểm soát trước khi Gateway đóng kết nối.
2. **Introspection không được ăn hết API budget**: sau xác thực vẫn phải chạy authorization và business.
3. **Kết nối AS khác mạng/region** cần cân nhắc RTT/TLS và tỷ lệ tail latency; không copy một giá trị từ môi trường local.
4. **Một lần retry phải nằm trong tổng deadline**, không được nhân đôi thời gian chờ API.
5. **Giới hạn queue/pool acquire**: không đặt read timeout 500ms rồi chờ 8 giây để mượn connection.
6. **Tính cho high percentile và overload**, không chọn chỉ từ trung bình response time.
7. Đảm bảo **cancellation và cleanup** sau timeout: socket, pool lease, CPU parsing và logging không tiếp tục tiêu tốn tài nguyên vô hạn.

### Ví dụ tính budget

Giả sử API cho phép 1.200ms, budget business là 400ms, HTTP response/serialization và margin 200ms:

```text
Available for authentication and authorization:
    1,200 - 400 - 200 = 600ms

Choose introspection total deadline:
    <= 500ms, leaving ~100ms for other security work

Potential stage limits:
    pool acquire: <= 50ms
    TCP connect:  <= 150ms
    TLS + response/body: bounded by remaining overall deadline
```

**Không cộng mọi per-stage timeout để đoán chính xác tổng latency**: có client đo connect và TLS chồng lên một số mốc; connection reuse bỏ qua connect/TLS; retry và queue thêm chi phí khác. **Tổng deadline** mới là giới hạn bao ngoài.

## 6. Spring Security gọi introspection bằng thành phần nào?

Với Servlet Resource Server:

```mermaid
flowchart TD
    A["Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken(A)"]
    C --> D["OpaqueTokenAuthenticationProvider"]
    D --> E["OpaqueTokenIntrospector.introspect(A)"]
    E --> F["HTTP client to AS introspection"]
    F --> G{"Có response hợp lệ trong deadline?"}
    G -->|"active=true"| H["OAuth2AuthenticatedPrincipal"]
    G -->|"active=false"| I["Invalid token / no authentication"]
    G -->|"timeout / malformed / AS error"| J["No trusted result -> fail closed"]
    H --> K["BearerTokenAuthentication"]
    K --> L["Route, audience, scope, tenant, object authorization"]
```

Giao diện:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// Chữ ký minh họa:
OAuth2AuthenticatedPrincipal introspect(String token);
```

**`OpaqueTokenIntrospector` không trả Boolean hoặc một kiểu “timeout nhưng cho qua”**. Nó trả principal của token hợp lệ, còn token không thể xác minh phải gây exception theo adapter/framework. Không viết custom introspector để trả `DefaultOAuth2AuthenticatedPrincipal` “guest” khi gặp socket timeout.

### Hai điểm mở rộng chính

- **HTTP transport của introspector**: cấu hình connection/read/request timeouts, TLS, pooling và error handling.
- **Decorator xung quanh `OpaqueTokenIntrospector`**: rate limiting, metrics, circuit breaker, cache policy và ràng buộc audience/issuer, với thứ tự bọc có chủ đích.

**Không tùy biến `OpaqueTokenAuthenticationProvider` để tự sửa HTTP client** nếu có thể cấu hình introspector/transport đúng tầng. Provider là thành phần xác thực Spring Security; không phải HTTP client mặc định.

## 7. Cấu hình Spring Boot opaque Resource Server cơ bản

Dependency:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Ví dụ biến môi trường:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-managed-outside-source>
```

**Ba properties trên cấu hình URI và credential introspection, không đồng nghĩa đã thiết lập connect/read/total timeout phù hợp hệ thống**. Spring Boot có thể tạo introspector mặc định nếu ứng dụng chưa khai báo custom bean. Muốn kiểm timeout theo SLO, cần biết bean và HTTP client nào thực sự được dùng.

### HTTP filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Không xem `http.sessionManagement(...STATELESS)` là lý do tự tắt mọi CSRF protection**: một ứng dụng còn dùng cookie/session browser phải có threat model riêng. `SCOPE_orders:read` không thay kiểm ownership, tenant và audience.

## 8. Cấu hình connect/read timeout cho `SpringOpaqueTokenIntrospector`

Với Spring Security **6.5+**, `SpringOpaqueTokenIntrospector` có builder `withIntrospectionUri(...)`. Một hướng triển khai trên **Spring Framework 6.x** là tạo `RestTemplate` dùng `ClientHttpRequestFactory` với timeout hữu hạn rồi cung cấp như `RestOperations`.

### Mã cấu hình minh họa cho Spring Framework 6.x

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration
public class IntrospectionHttpClientConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        SimpleClientHttpRequestFactory http =
                new SimpleClientHttpRequestFactory();
        http.setConnectTimeout(300); // milliseconds
        http.setReadTimeout(700);    // milliseconds

        RestTemplate restTemplate = new RestTemplate(http);

        return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .restOperations(restTemplate)
                .build();
    }
}
```

**Phạm vi ví dụ:** setter nhận `int` milliseconds trong nhiều phiên bản **Spring Framework 6.x**; trên Spring Framework 7.x hoặc khi dùng Apache/JDK connector, có thể dùng API `Duration`/HTTP client khác. Cần kiểm phương thức có sẵn và những thuộc tính bị deprecated/removed trong **BOM cụ thể**. `SpringOpaqueTokenIntrospector` builder `restOperations(...)` cấu hình HTTP transport; code vẫn phải được **integration test** để chứng minh nó thật sự dùng timeout mong muốn, gửi auth header đúng và parse `active` hợp lệ.

### Không xem hai timeout này là end-to-end deadline

`http.setConnectTimeout(300)` và `http.setReadTimeout(700)` **không chứng minh tổng introspection luôn ≤1.000ms**. DNS, pool acquire, TLS, redirects, upload, partial reads hoặc retries có thể làm thời gian thực tế khác xa phép cộng đó.

**Production cần thêm:** total deadline đúng HTTP stack, pool/queue timeout khi dùng pooling client, giới hạn response size, các TLS policies, cancellation, monitoring và tests dưới fault injection.

### Hạn chế của `SimpleClientHttpRequestFactory`

Ví dụ trên phù hợp **trình bày cơ chế timeout**, không phải khuyến nghị connector cho tải lớn. Với throughput cao, nên cân nhắc HTTP client có **connection pooling, pool acquire timeout, resource limits và telemetry** (ví dụ Apache HttpClient thích hợp với Spring Framework version của ứng dụng). Pooling client phải được cấu hình/đóng đúng lifecycle, và không dùng một pool vô hạn.

## 9. Spring Security 7.1+: `RestClientOpaqueTokenIntrospector`

Các phiên bản mới cung cấp `RestClientOpaqueTokenIntrospector`, dựa trên Spring `RestClient`. Class này có từ **Spring Security 7.1**; không giả định có ở **7.0 hoặc 6.x**.

**Nguyên tắc cấu hình:** cung cấp một `RestClient` được cấu hình với `ClientHttpRequestFactory` có connect/response/pool/total timeout theo API version, rồi dùng phương thức builder/constructor được **Javadoc version đó** hỗ trợ.

```text
Trusted introspection URI / RS credential
      |
      v
RestClient with timeouts, pooling and TLS verification
      |
      v
RestClientOpaqueTokenIntrospector (Spring Security 7.1+)
      |
      v
OAuth2AuthenticatedPrincipal or verified exception
```

**Không tự đoán builder method giống `SpringOpaqueTokenIntrospector`** khi chưa kiểm Javadoc; extension point HTTP có thể khác. Chỉ chuyển sang RestClient vì đã lựa chọn đúng Spring Security + Spring Framework versions và có test chứng minh thời hạn thực.

### WebFlux khác Servlet

Trong WebFlux, dùng `ReactiveOpaqueTokenIntrospector`, `WebClient` hoặc reactive HTTP connector theo hướng dẫn của version phù hợp. Áp dụng **Reactor timeout/operator cancellation/backpressure** cẩn trọng; không gọi blocking `RestTemplate` trên Netty event loop, vì một AS outage có thể khóa event loop và kéo theo nhiều requests khác.

## 10. Phân biệt timeout transport và timeout ở tầng caller

Ví dụ:

```text
Transport connect timeout:  300 ms
Transport read timeout:     700 ms
Introspection total budget: 900 ms
API Gateway timeout:     1,500 ms
Client timeout:          2,000 ms
```

**Transport timeouts** giới hạn các bước network cụ thể. **Total introspection budget** là thời gian RS được phép chờ quyết định xác thực; nếu hết, không có authentication thành công. **Gateway/client deadlines** giới hạn thời gian chờ đáp ứng API, nhưng **không tự ngắt mọi request nội bộ**.

### Lỗi khi chỉ set timeout ở Gateway

```text
Client -> Gateway (timeout 1s) -> RS (introspection read timeout 30s)

After 1s:
  Gateway returns 504 to Client.
  RS threads may still wait on AS for up to 30s.
  New requests keep arriving -> thread/pool exhaustion.
```

Gateway đóng kết nối không bảo đảm Servlet thread hoặc HTTP introspection call tự dừng ngay. RS cần **deadline ở chính mình**, hủy/cancel khi khả thi và giới hạn concurrency.

### Lỗi khi chỉ set `Future.get(timeout)`

```java
// KHÔNG phải cách bảo đảm transport đã dừng:
Future<Principal> pending = executor.submit(() -> introspect(rawToken));
Principal principal = pending.get(900, TimeUnit.MILLISECONDS);
```

`get` hết hạn có thể khiến caller không chờ nữa nhưng **task/HTTP call vẫn chạy** nếu không cancel hoặc thư viện không hỗ trợ interrupt. Dùng một thread mới cho mỗi request còn có thể **tạo thread storm** khi AS outage. Ưu tiên tổng deadline/cancellation ở HTTP stack, pool/bulkhead hữu hạn và test đo tài nguyên thực.

## 11. Bản đồ lỗi: 401, 403, 503 và 504

| Lỗi | Điều xảy ra | HTTP response thường hợp lý ở RS/gateway |
|---|---|---|
| Không có bearer token tại protected route. | Chưa có credential. | **401** Bearer challenge theo cấu hình. |
| AS trả `active:false`. | Token invalid/expired/revoked/unknown. | **401** `invalid_token` thường gặp. |
| AS trả `active:true`, thiếu scope. | Credential hợp lệ nhưng authorization thiếu. | **403** `insufficient_scope` nếu thích hợp. |
| AS trả active nhưng sai audience. | Token không dành cho RS này. | Từ chối theo policy; thường lỗi credential tại RS. |
| AS credential của RS sai (AS HTTP 401). | RS→AS authentication/configuration lỗi. | **Không cấp quyền**; không khẳng định user token expired. |
| AS timeout/HTTP 5xx. | Không có kết luận active đáng tin. | Fail closed; **có thể dùng 503** nếu custom exception handling phù hợp. |
| Gateway hết deadline trong khi RS chưa trả. | Upstream timeout ở Gateway. | Gateway thường trả **504**, tùy infrastructure. |
| Introspection JSON sai schema. | Protocol contract thất bại. | Không cấp quyền; phân loại lỗi integration. |

**Spring Security không tự bảo đảm AS timeout luôn thành HTTP 503.** Ngoại lệ từ `OpaqueTokenIntrospector` có thể được dịch qua các lớp authentication/entry point khác nhau tùy version. Để báo 503 rõ ràng, thiết kế một **exception taxonomy + handler an toàn** riêng, kiểm rằng không làm token invalid thành 503 hoặc AS outage thành principal success.

### Hai định nghĩa dễ nhầm

- **Fail closed**: protected resource **không cho phép truy cập** khi không có bằng chứng xác thực đủ tin cậy.
- **Fail fast**: kết thúc sớm khi dependency không thể phản hồi kịp; giảm tải và độ trễ thất bại.

Một hệ thống có thể **fail closed nhưng vẫn chờ 30 giây**, tức chưa fail fast. Cần cả hai, kết hợp **thông báo lỗi vận hành đúng nghĩa**.

### Bearer challenge minh họa

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Chỉ dùng `invalid_token` khi hợp đồng xác định credential invalid; **đừng tự gửi challenge “token expired” trên một AS timeout không có kết quả**. Tránh response body chứa URL introspection, raw token, RS client secret hoặc chi tiết TLS nội bộ.

## 12. Retry introspection: ít hơn thường an toàn hơn

Introspection là HTTP **POST**, nhưng logic dùng để **hỏi trạng thái**. Việc retry khi transport timeout có thể hữu ích trong sự cố ngắn, song phải theo **hợp đồng AS** và **toàn bộ deadline**.

### Những điều cần phân biệt

| Lỗi | Có nên retry tự động? | Lý do |
|---|---|---|
| `active:false` hợp lệ | **Không**. | AS đã đưa quyết định; retry làm lãng phí và không làm token active. |
| Token sai audience/scope | **Không**. | Authorization policy fail, không phải transient dependency. |
| AS 401 do RS credential sai | **Không retry vòng lặp**. | Lỗi cấu hình/quyền; cần rotate/fix credential. |
| AS 429 `Retry-After` | Có thể **defer/backoff**, nhưng trên auth critical path thường phải fail closed. | Retry ngay có thể làm tăng tải, cần global budget và rate limits. |
| AS 500/502/503 | Có thể retry tối đa rất ít theo policy. | Chỉ khi còn budget và AS/retry load được phép. |
| Connect reset trước response | Có thể retry rất hạn chế. | Cần biết transport có an toàn để retry và tránh nhân tải. |
| Read timeout hoặc partial response | Hết budget thì **không retry**. | Retry sau deadline chỉ giữ thêm tài nguyên. |
| JSON sai schema | **Không retry tràn lan**. | Thường là lỗi contract/integration, cần sửa AS/adapter. |

### Ví dụ budget có một lần retry

```text
Total introspection budget = 900ms

Attempt 1:
    deadline <= 350ms
    fails transiently at 350ms
Backoff:
    jittered 50ms
Attempt 2:
    <= min(400ms, remaining deadline)
Cleanup/metrics:
    <= remaining 100ms

If still no valid result -> fail closed.
```

**Đây là ví dụ phân bổ, không phải mặc định khuyến nghị retry.** Nhiều hệ thống chọn **0 retry** trên đường introspection để tránh amplification khi AS đang quá tải; hãy đo thực tế rồi quyết định.

### Vì sao retry storm nguy hiểm?

Nếu 200 Resource Servers đồng thời thấy AS chậm và mỗi request introspection retry thêm hai lần, AS có thể chịu **gấp ba số HTTP calls** đúng lúc đang suy yếu. Kết hợp **retry budget, exponential backoff + jitter, circuit breaker và rate limiting**, hoặc bỏ retry cho hot path.

## 13. Circuit breaker: bảo vệ dependency, không cấp quyền

Circuit breaker chặn các calls tới AS khi error rate/latency vượt ngưỡng, giúp RS không tiếp tục làm nghẽn AS và threads.

```mermaid
flowchart LR
    A["CLOSED: AS calls được phép"] -->|"Timeout / failure threshold"| B["OPEN: chặn calls mới"]
    B -->|"Sau cool-down"| C["HALF_OPEN: số probe giới hạn"]
    C -->|"Probe thành công"| A
    C -->|"Probe tiếp tục lỗi"| B
```

**Nhánh OPEN không trả `active:true`.** Nó chỉ nói **không nên tiếp tục gọi dependency lúc này**:

```text
if valid_permitted_positive_cache(token, context, now):
    use_verified_metadata_then_run_authorization()
else:
    deny_protected_request_with_dependency_error()
```

### Những tiêu chí cấu hình

- Error budget và **sliding window** đủ mẫu để không mở breaker chỉ vì một timeout đơn lẻ.
- Tỷ lệ **dependency failure** tách khỏi token inactive hợp lệ (`active:false` không phải AS outage).
- `HALF_OPEN` có **probe concurrency giới hạn** để tránh spike.
- Tách breaker theo **AS/issuer/region** nếu các miền lỗi khác nhau; không gom mọi AS vào một “global breaker” gây cascading failures.
- Observability cần có state change, open duration và số request fail-fast, nhưng **không đưa raw token vào metric labels**.
- Health readiness/liveness rõ ràng, không auto restart hàng loạt RS chỉ vì AS outage tạm.

**Không thiết kế “circuit open → default allow”**, dù API đang chịu áp lực uptime. Với bearer access token, đó là lỗ hổng authentication.

## 14. Bulkhead, pool và queue: bảo vệ thread của RS

Một timeout dài kết hợp request rate cao tạo nhiều calls cùng lúc. Có thể ước lượng tải theo Little's Law:

\[
\text{concurrent introspection calls}\ \approx\
\text{introspection calls/sec} \times \text{avg latency in sec}
\]

Ví dụ:

```text
API traffic:           500 requests/second
Introspection cache miss rate: 60%
Calls to AS:           300 calls/second
Normal average latency: 0.10s
Expected in flight:    ~30 calls

During outage:
Average latency until timeout: 0.90s
Expected in flight:    ~270 calls
```

Với một RS có thread pool 200, **270 concurrent blocking introspections** có thể vượt capacity và kéo theo cả health/other traffic. Đây là **ước tính minh họa** dùng latency trung bình; p99, burst traffic và retries có thể tệ hơn.

### Những van an toàn

1. **Bulkhead/concurrency cap** cho introspection, tách khỏi DB và các downstream requests khác.
2. **Pool acquire timeout** đủ ngắn; không để callers xếp hàng vô hạn khi connections bị chiếm.
3. **Queue bounded** và reject sớm khi quá tải; rejected auth request không được cho qua.
4. **Per-client/IP/API rate limiting** đối với token guessing, tránh biến RS thành proxy DDoS AS.
5. **Connection reuse/pooling** ở mức có kiểm soát để tránh TCP/TLS handshake overhead trên từng call.
6. **Metrics** in-flight, queued, rejected, pool leased/available và timeout counts.
7. **Cancellation và cleanup** sau caller deadline để giải phóng tài nguyên.

**Bulkhead là kiểm soát capacity**, không phải một hình thức xác thực. Nếu bulkhead từ chối request introspection do quá tải, hệ thống **không có kết luận token active**, phải fail closed trừ trường hợp cache hợp lệ theo policy.

## 15. Caching và timeout: hai bài toán khác nhau

Caching introspection có thể giảm độ trễ và cải thiện availability trong giới hạn, nhưng đồng thời có thể làm **token đã revoked vẫn được chấp nhận đến khi entry hết TTL hoặc được invalidated**.

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A -> active=true; cache cho 20 giây
T2: AS revoke A sau T1+5
T3: AS timeout, RS nhận request dùng A
T4: RS có thể còn positive cache A theo TTL/policy
T5: Cache expires/invalidation -> AS thấy active=false
T6: RS từ chối A
```

Điểm đánh đổi: **không thể cache active 20 giây mà cam kết mọi revoke có hiệu lực trong 2 giây**, trừ khi có invalidation/consistency đủ mạnh đáp ứng cam kết.

### TTL dương giới hạn bởi `exp` và policy

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_cache_ttl = min(
    locally_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_http_response_has_no_store:
    do_not_cache()
```

`AS_permitted_ttl` và `revocation_freshness_budget` là **chính sách hoặc hợp đồng**, không phải các trường response RFC 7662 bắt buộc. `safety_margin` được trừ khi muốn **hết cache trước token expiration** để giảm sai lệch đồng hồ; không tự cộng leeway cho phép token hết hạn truy cập.

### “Stale-if-error” có an toàn không?

Chỉ được dùng metadata trong **cửa sổ freshness đã phê duyệt**. Một entry hết TTL tại `T1+20` **không được tự gia hạn thêm 10 phút vì AS timeout**, trừ khi hợp đồng xác minh token xác định rõ một policy đặc biệt và chấp nhận rủi ro. Trong security-sensitive systems, mặc định **không dùng stale-while-error sau TTL**.

### Cache key và privacy

- Gắn key với **issuer/AS, tenant, Resource Server/audience, loại token và quyền introspection caller** khi ảnh hưởng metadata.
- Dùng lookup tag có bảo vệ (ví dụ HMAC với key nội bộ) để tránh raw token xuất hiện ở log/metrics; opaque token vẫn là secret.
- Không dùng một response audience `orders-api` để tạo principal có quyền tại `payments-api`.
- Không cache `active:false` cho **lỗi timeout/5xx/429**; đó không phải quyết định invalid token.
- Nếu AS trả `Cache-Control: no-store`, **không lưu response hoặc derived metadata trái policy**.

### Cache hit vẫn phải kiểm quyền

Ngay cả khi cache cho phép metadata:

```text
cache hit -> verified active metadata within TTL
         -> audience / issuer policy
         -> scope authorities
         -> tenant and object ownership
         -> DPoP/mTLS sender binding per request (if required)
```

Cache token active **không thay** kiểm user có còn sở hữu object hoặc có DPoP proof mới, và không chứng minh token chưa bị revoke sau lần introspection gần nhất.

## 16. Revocation, expiration và tính nhất quán đa node

**Timeout không xóa bỏ các ràng buộc thời gian của access token.** Một token có thể:

- **Expired** khi `now >= exp` (nếu không áp dụng leeway được định nghĩa).
- **Revoked** trước `exp` do logout, response sự cố hoặc Client bị khóa.
- **Not yet valid** khi `now < nbf`.
- **Active ở AS A nhưng chưa nhìn thấy trạng thái mới ở replica AS B** do replication lag.
- **Đã revoked ở AS**, nhưng RS khác vẫn giữ metadata `active:true` trong cache còn TTL.

### Ba mốc thời gian phải tách riêng

```text
exp:
    Thời điểm cuối cùng token được phép sử dụng theo hợp đồng.

lastVerifiedAt:
    Thời điểm RS nhận được bằng chứng active từ introspection.

cacheValidUntil:
    Mốc cuối cùng metadata đã xác minh được phép tái sử dụng.
```

Không cho `cacheValidUntil` vượt `exp` sau khi đã trừ margin theo policy, và **không tự đổi `lastVerifiedAt` khi chỉ có cache hit**. Một cache hit không phải lần xác minh mới tại AS.

### Timeline token bị revoke khi AS timeout

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant R1 as RS node 1
    participant R2 as RS node 2
    participant AS as Authorization Server
    C->>R1: Bearer A
    R1->>AS: introspect(A)
    AS-->>R1: active=true, exp=Texp
    Note over R1: Cache valid until Tcache
    AS->>AS: Revoke A
    C->>R2: Bearer A
    R2->>AS: introspect(A)
    AS--xR2: Timeout
    Note over R2: No valid cache -> deny
    C->>R1: Bearer A before Tcache
    Note over R1: May use cache only if policy allows
    C->>R1: Bearer A after Tcache
    R1->>AS: introspect(A) again
    AS-->>R1: active=false
    Note over R1: Deny
```

**Cửa sổ cache là một quyết định bảo mật có chủ đích**, không phải “hiệu ứng phụ kỹ thuật không cần đo”. Nếu yêu cầu thu hồi gần tức thì, cần **invalidation/push state/short TTL** hoặc introspection online với trạng thái AS đủ nhất quán.

### Clock skew

`exp`/`nbf` trong RFC 7662 là Unix epoch seconds; lệch đồng hồ giữa RS và AS ảnh hưởng kiểm thời gian và TTL. Chính sách leeway phải:

1. Được định nghĩa rõ trong AS–RS contract, không do từng RS tự đoán.
2. Không làm cache tiếp tục cấp quyền khi token chắc chắn đã expired.
3. Không “cộng thêm vài phút” vì AS timeout để giữ uptime.
4. Dùng **monotonic clock** để đo timeout nhưng **wall clock chuẩn hóa** để so `exp`.

## 17. Khả năng chịu lỗi không thay được authorization policy

Ngay cả khi AS trả introspection đúng hạn:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "sub": "ord_sub_alice",
  "exp": 2000000600
}
```

Resource Server vẫn phải kiểm:

| Điều kiện | Vì sao cần? | Nơi kiểm phù hợp |
|---|---|---|
| **Issuer/AS đáng tin** | Không nhận metadata từ AS giả hoặc sai miền tin cậy. | Introspector configuration, trusted issuer routing. |
| **`active:true` Boolean** | AS là nguồn xác minh; HTTP 200 chưa đủ. | Introspection adapter. |
| **Audience exact match** | Token của `payments-api` không được dùng ở `orders-api`. | Decorator/validator trước authorization. |
| **Scope authorities** | `orders:read` không tương đương `orders:write`. | HTTP route và method security. |
| **Subject/tenant** | Cùng scope nhưng khác tenant không được truy cập nhau. | Principal policy / domain authorization. |
| **Ownership của object** | Một user có scope đọc không có nghĩa đọc mọi order. | Repository/policy bean/row-level predicate. |
| **Sender binding** | Opaque bearer token bị đánh cắp có thể replay. | DPoP/mTLS validation khi áp dụng. |
| **Expiration/revocation freshness** | Metadata active có thể stale. | AS introspection + cache policy. |

**Không dùng timeout fallback để giảm mức kiểm quyền.** Ví dụ “AS quá chậm nên chỉ cần token có prefix `opa_` và scope từ header” là **fail open**.

### Kiểm audience sau introspection

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object aud = p.getAttribute("aud");

        boolean accepted = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                    "Token is not intended for this Resource Server");
        }
        return p;
    }
}
```

Đây là **decorator cho RS có một audience cố định**. `expectedAudience` là **cấu hình đáng tin**, không lấy từ header do Client tự gửi. Ví dụ hỗ trợ `aud` ở dạng String hoặc Collection; với hợp đồng khác, validate schema rõ ràng. Decorator **không phải timeout implementation**: nó bảo đảm token active còn phải đúng resource, dù được lấy từ remote call hay cache hợp lệ.

## 18. Token binding, DPoP và mTLS trong tình huống timeout

Opaque access token có thể là **Bearer thuần** hoặc **sender-constrained**. AS có thể trả:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "DEMO_BASE64URL_JWK_THUMBPRINT"
  }
}
```

Với **DPoP (RFC 9449)**, RS phải kiểm **JWT proof** được Client ký, key thumbprint, `htm`, `htu`, `ath`, `iat` và `jti`/nonce chống replay theo profile. Với **mTLS-bound access token (RFC 8705)**, RS phải kiểm chứng chỉ Client TLS đã xác thực và đối chiếu thumbprint binding `cnf["x5t#S256"]`.

**Introspection `active:true` không chứng minh sender possession.** Ngược lại, có DPoP proof hợp lệ nhưng **không thể xác minh token active do AS timeout** cũng không được tự cho phép request chỉ dựa vào proof.

### Timeout và sender-constrained fallback

```text
DPoP-bound token A
    |
    +-- DPoP proof verified
    |
    +-- Introspection timeout
           |
           +-- Valid permitted cache? yes -> verify all binding rules
           |
           +-- no -> deny / dependency error
```

**Không downgrade thành bearer-only authentication** khi thiếu proof, không tắt DPoP để “đỡ chậm”, và không cache kết quả **proof có `jti`** để bỏ qua kiểm anti-replay của request tiếp theo.

## 19. API Gateway, proxy và timeout theo nhiều hop

Trong hệ thống nhiều tầng:

```text
Client -> Edge Gateway -> API Gateway -> Resource Server
                                      -> Auth Service / Introspection AS
                                      -> Token Store
```

Một lỗi timeout có thể bị phát hiện ở bất kỳ hop nào.

| Hop | Điều cần giới hạn | Lỗi thường gặp |
|---|---|---|
| Client → Edge | Request deadline của Client. | Client đóng kết nối khi RS vẫn chạy. |
| Edge → Gateway | Connect/response timeout, retry của proxy. | Proxy tự retry non-idempotent API call; side effects có thể lặp. |
| Gateway → RS | Upstream timeout, queue, max concurrent requests. | Gateway 504 trong khi RS vẫn chờ AS. |
| RS → AS | DNS, pool acquire, connect, TLS, read, total call deadline. | Blocking thread exhaustion, retry storm. |
| AS → Token Store | Query deadline, DB pool, replicas. | AS treo dù HTTP listener vẫn alive. |

### Không tự nhân retries giữa các tầng

```text
Gateway retry: 2 attempts
RS introspection retry: 3 attempts
AS internal DB retry: 2 attempts

Potential work amplification:
    2 x 3 x 2 = 12 downstream operations
```

Đây là ví dụ minh họa sự nhân tải. Mỗi tầng cần **retry ownership** rõ; đặc biệt **không retry các API calls có side effect** nếu không có idempotency key/contract đúng. Introspection có thể retry có giới hạn, nhưng vẫn làm AS/Token Store tăng tải.

### Context propagation

Nếu dùng trace ID, chỉ gửi **opaque request ID** không nhạy cảm qua các hop. Không dùng raw token trong trace baggage hoặc log headers. Nếu Gateway thực hiện introspection thay RS, backend chỉ được tin identity assertions qua **authenticated internal transport** và phải có audience/tenant policy rõ, không tin `X-Verified-User` do Internet tự khai.

## 20. Đo lường SLO và phân loại lỗi vận hành

Timeout chỉ được cấu hình tốt khi có **dữ liệu thực tế**. Cần tách độ trễ **remote introspection** khỏi toàn bộ latency API.

### Metrics nên có

| Metric | Đơn vị | Ý nghĩa |
|---|---|---|
| `introspection_http_duration_seconds` | Giây, histogram | Thời gian một HTTP call tới AS. |
| `introspection_total_duration_seconds` | Giây, histogram | Toàn bộ thao tác kể cả pool/queue/retry trong RS. |
| `introspection_timeout_total` | Count | Hết hạn theo loại: connect, read, total, pool, nếu phân biệt được. |
| `introspection_outcome_total` | Count | `active`, `inactive`, `as_error`, `timeout`, `protocol_error`. |
| `introspection_inflight` | Gauge | Số calls đang chạy. |
| `introspection_pool_wait_seconds` | Giây | Chờ mượn HTTP connection. |
| `introspection_bulkhead_rejected_total` | Count | Calls bị từ chối do overload. |
| `introspection_cache_hits_total` / `misses_total` | Count | Tính hiệu quả cache. |
| `introspection_cache_entry_age_seconds` | Giây | Tuổi metadata, liên quan revocation freshness. |
| `introspection_circuit_state` | Enum/Gauge | CLOSED/OPEN/HALF_OPEN theo AS. |
| `token_revocation_effective_delay_seconds` | Giây | Từ lúc AS commit revoke tới khi RS từ chối token. |

**Các tên metric là gợi ý**, không phải metric mặc định Spring Security nào cũng phát. Dùng Micrometer/OpenTelemetry hoặc stack phù hợp để triển khai.

### Không tạo metric có cardinality vô hạn

**Không gắn** raw access token, `sub`, username, email, `jti`, request ID hoặc full URL vào **metric labels**. Chỉ dùng những nhãn ít giá trị khác nhau, chẳng hạn:

```text
outcome = {active, inactive, timeout, as_error, protocol_error}
service = {orders-api, payments-api}
as_cluster = {auth-primary, auth-secondary}
stage = {pool, connect, read, overall}
```

Issuer/tenant ID có thể rất nhiều và nhạy cảm; nên cân nhắc **allowlist/buckets** thay vì label trực tiếp.

### Percentile và cache hit

Theo dõi p50/p95/p99 của:

- **Requests có cache hit** và **requests phải introspect qua network**.
- AS HTTP latency so với toàn bộ authentication latency.
- Failures theo stage, không chỉ một counter `introspection_failed`.
- HTTP client connection pool utilization và queued calls.
- Business latency sau authentication; đôi khi introspection nhanh nhưng DB authorization chậm.

**Cần một dashboard đủ để trả lời “API chậm do AS, pool hay DB?”** mà không phải bật log chứa raw tokens.

### SLA revocation và latency có thể mâu thuẫn

Để giảm AS calls, cache TTL dài làm latency tốt hơn nhưng làm chậm phát hiện revoke. Để thu hồi nhanh, TTL ngắn tăng traffic AS, dễ timeout khi spike. Vì vậy thiết kế cần **cân bằng latency, availability và revocation freshness** bằng một ngân sách chấp nhận rủi ro rõ ràng, không chọn TTL theo cảm tính.

## 21. Thiết kế test: chia tầng thay vì một bài kiểm thử “mọi thứ”

Test timeout introspection cần chứng minh **không cấp quyền** và **không rò tài nguyên**, chứ không chỉ chứng minh socket ném exception.

| Tầng test | Nhiệm vụ | Không tự chứng minh |
|---|---|---|
| **Unit test timeout/TTL policy** | Tính deadline còn lại và TTL giới hạn bởi `exp`/policy. | HTTP client thực sự hủy socket. |
| **HTTP client test** | Connect/read/response timeout hoạt động trước fake AS. | Spring Security filter mapping HTTP status và quyền object. |
| **Introspector integration test** | `active:true/false`, AS errors, malformed JSON, exception propagation. | Mọi request API được bảo vệ. |
| **Resource Server / MockMvc test** | Filter chain, provider và protected endpoints không fail open. | Reverse proxy timeouts và network thật. |
| **Gateway/E2E test** | Deadline nhiều hop, TLS, retries, AS deployment. | Đồng hồ cache/replicas ở mọi region nếu không chủ động mô phỏng. |
| **Chaos/fault injection** | AS unavailable, packet loss, partial body, pool saturation. | Thu hồi nhanh nếu không đo commit→deny. |

### Điều tối thiểu phải assert

1. **Không có `Authentication` thành công từ một timeout** khi không có cache hợp lệ.
2. **Không có side effect nghiệp vụ**: POST/UPDATE bị từ chối không tạo order, event, tiền chuyển hoặc bản ghi trái quyền.
3. **Không có raw token/RS credential trong log, trace hoặc exception response**.
4. **HTTP status phân loại đúng theo policy** và không làm Client vào vòng refresh vô hạn vì AS outage.
5. **Độ trễ thực tế nằm trong ngân sách mong muốn** dưới fake AS latency/fault conditions.
6. **In-flight calls và pool leases giảm sau timeout**, không tích tụ zombie operations.
7. **Cache không kéo dài quá hạn hoặc trái `no-store`** và không chia sẻ metadata sai AS/audience.

## 22. Ví dụ test timeout với HTTP introspection server giả

Ví dụ dùng **WireMock** làm endpoint introspection giả để chậm phản hồi. Trong dự án test cần dependency WireMock, JUnit 5, Spring Web và Spring Security Resource Server tương thích với BOM.

### Test HTTP timeout của introspector

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;
import com.github.tomakehurst.wiremock.WireMockServer;

class IntrospectionTimeoutHttpTest {

    @Test
    void slowAsDoesNotProduceVerifiedPrincipal() {
        WireMockServer as = new WireMockServer(options().dynamicPort());
        as.start();
        try {
            as.stubFor(post(urlEqualTo("/introspect"))
                .willReturn(aResponse()
                    .withHeader("Content-Type", "application/json")
                    .withFixedDelay(1_500)
                    .withBody("{\"active\":true}")));

            SimpleClientHttpRequestFactory http =
                    new SimpleClientHttpRequestFactory();
            http.setConnectTimeout(200);
            http.setReadTimeout(300);

            RestTemplate transport = new RestTemplate(http);
            OpaqueTokenIntrospector introspector =
                    SpringOpaqueTokenIntrospector
                        .withIntrospectionUri(as.baseUrl() + "/introspect")
                        .clientId("test-rs")
                        .clientSecret("test-only-secret")
                        .restOperations(transport)
                        .build();

            RuntimeException failure = assertThrows(
                    RuntimeException.class,
                    () -> introspector.introspect("opa_FAKE_TEST_TOKEN"));

            assertNotNull(failure);
            // Không có đường trả OAuth2AuthenticatedPrincipal thành công.
        }
        finally {
            as.stop();
        }
    }
}
```

**Giới hạn và điều kiện:** Đây là integration test **HTTP client/introspector**, dùng HTTP không TLS tới localhost để fault injection. Production phải dùng HTTPS/TLS đúng cấu hình. `assertThrows(RuntimeException.class)` cố ý không đóng đinh một concrete exception wrapper vốn có thể đổi theo version; **cần bổ sung assertion loại lỗi/causal chain theo adapter cụ thể** sau khi khóa dependency version. Mẫu trên chỉ test **read timeout khi AS chậm**, không chứng minh total deadline/connection-pool timeout hoặc HTTP response 503 tại Resource Server. Kiểm behavior `restOperations(...)` và các API builder trong Spring Security version đang dùng.

### Đo elapsed time trong test?

Đo `System.nanoTime()` trước/sau để kiểm **không mất 1,5 giây chờ AS** trong ví dụ, nhưng tránh assert giới hạn quá sát như `elapsed < 301ms` khiến test flaky do scheduling/GC/CI. Nên:

- Có **upper bound thực tế** đủ slack, ví dụ thấp hơn nhiều so với delay của AS.
- Cặp tests khác nhau cho **connect failure** và **response stall**.
- Test cả **cleanup**, không có in-flight operations tiếp tục tăng khi lặp nhiều requests.
- Không dùng `Thread.sleep` như công cụ duy nhất để kiểm boundary chính xác của expiry/cache; dùng fake clock cho policy.

## 23. Unit test TTL/deadline bằng fake clock

Để kiểm cache freshness, dùng đồng hồ được inject, không đọc wall clock ở nhiều chỗ rồi cố đoán kết quả.

### Hàm tính TTL giới hạn

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public final class SafeIntrospectionCacheTtl {

    public static Duration positiveTtl(
            Instant now,
            Instant expiresAt,
            Duration localMax,
            Duration asMax,
            Duration revokeBudget,
            Duration safetyMargin) {

        Duration remaining =
                Duration.between(now, expiresAt.minus(safetyMargin));

        if (remaining.isNegative() || remaining.isZero()) {
            return Duration.ZERO;
        }

        return List.of(
                remaining, localMax, asMax, revokeBudget).stream()
                .min(Duration::compareTo)
                .orElse(Duration.ZERO);
    }
}
```

Đây là **mô hình tính TTL cho metadata đã xác minh**, giả sử các `Duration` đầu vào được cấu hình **không âm**, `expiresAt` có nguồn có thẩm quyền và response **không có `no-store`**. Production cần validate tất cả duration/configuration và quyết định **không cache** nếu field/hợp đồng hết hạn thiếu.

### JUnit test ranh giới

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class SafeIntrospectionCacheTtlTest {

    @Test
    void ttlIsCappedByRevocationBudget() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = now.plusSeconds(60);

        Duration ttl = SafeIntrospectionCacheTtl.positiveTtl(
                now, exp,
                Duration.ofSeconds(30),
                Duration.ofSeconds(15),
                Duration.ofSeconds(10),
                Duration.ofSeconds(2));

        assertEquals(Duration.ofSeconds(10), ttl);
    }

    @Test
    void ttlBecomesZeroBeforeTokenExpiration() {
        Instant start = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = start.plusSeconds(60);

        Duration ttl = SafeIntrospectionCacheTtl.positiveTtl(
                start.plusSeconds(58),
                exp,
                Duration.ofSeconds(30),
                Duration.ofSeconds(15),
                Duration.ofSeconds(10),
                Duration.ofSeconds(2));

        assertEquals(Duration.ZERO, ttl);
    }
}
```

**Lưu ý:** `exp` trong RFC 7662 là epoch seconds trên HTTP; khi Spring chuyển thành Java attributes có thể dùng `Instant` hoặc kiểu khác. Mã policy nhận `Instant` đã được chuẩn hóa, không tự ép mọi `getAttribute("exp")` thành `Long`.

### Fake monotonic clock cho deadline

Đối với elapsed timeout, test tốt hơn có một **monotonic time source** hoặc bộ scheduler có thể điều khiển, để xác minh:

```text
start elapsed:         0ms
overall deadline:    900ms
connect phase ends:  150ms
remaining:           750ms
first attempt ends:  500ms
remaining:           400ms
retry backoff:        75ms
remaining:           325ms
second attempt must stop at or before 900ms
```

Đừng dùng `Instant.now()` rồi `Thread.sleep(...)` trong hàng trăm unit tests; dễ chậm, flaky và không chứng minh chính xác invariant deadline.

## 24. Kiểm thử fail-closed ở Spring Resource Server

**MockMvc `opaqueToken()`** của Spring Security Test **dựng authentication giả** và thường **không gọi HTTP introspection**. Nó hữu ích kiểm scope/Controller, nhưng **không phù hợp để chứng minh AS timeout** khi dùng độc lập.

Muốn test đường timeout thật:

1. Bật `oauth2ResourceServer(...opaqueToken(...))` trong Spring test context.
2. Cung cấp `OpaqueTokenIntrospector` với HTTP client timeout và fake AS có delay.
3. Gửi `Authorization: Bearer opa_FAKE_TEST_TOKEN` qua `MockMvc` hoặc HTTP test client.
4. Xác minh fake AS nhận **POST form-urlencoded** và credential RS test, nhưng phản hồi bị trì hoãn.
5. Assert **protected controller/service không chạy**, không ghi database hoặc event.
6. Assert **không tạo `Authentication` thành công** từ lỗi timeout; HTTP response tuân theo exception handling policy đã cấu hình.
7. Test cả response `active:false` (invalid token) để chứng minh lỗi này **khác** timeout.

### HTTP status cần kiểm thực tế

```text
Case A:
  AS response HTTP 200 {"active":false}
  -> RS refuses token
  -> typically HTTP 401 with invalid_token challenge

Case B:
  AS stalls then transport timeout
  -> RS has no trusted active result
  -> RS refuses protected access
  -> HTTP status depends on actual framework/error handler

Case C:
  AS response HTTP 200 {"active":true}, correct aud/scope
  -> RS may authenticate
  -> object authorization still required
```

Không viết test `AS timeout -> always 503` nếu chưa có custom handler. **Framework có thể map exception khác nhau theo version**. Chính sách mong muốn là: không trả dữ liệu, không làm side effect, đồng thời trả lỗi phân loại đúng theo API contract.

## 25. Ma trận fault injection cho introspection

| ID | Kịch bản mô phỏng | Kỳ vọng bảo mật và resilience |
|---|---|---|
| **T01** | AS phản hồi `active:true` ngay. | Authentication thành công nếu audience/scope/policy đạt. |
| **T02** | AS trả `active:false` đúng hạn. | Token bị từ chối; không retry vô ích. |
| **T03** | AS trả HTTP 200 `{"active":"true"}`. | Response sai schema, không cấp quyền. |
| **T04** | DNS hostname AS không phân giải được. | Fail closed; không treo vô hạn. |
| **T05** | TCP connect bị drop/blackhole. | Connect/global deadline có hiệu lực. |
| **T06** | TCP connection refused. | Không cấp quyền; phân loại lỗi network. |
| **T07** | TLS handshake treo. | Deadline đủ bao phủ TLS, release resources. |
| **T08** | TLS certificate không tin cậy. | Không bỏ certificate validation để “khắc phục”. |
| **T09** | AS nhận request nhưng không gửi first byte. | Response/read timeout, fail closed. |
| **T10** | AS gửi một byte định kỳ, body không hoàn tất. | Total deadline/response size chặn kéo dài vô hạn. |
| **T11** | AS gửi JSON thiếu `active`. | Không tạo principal hợp lệ. |
| **T12** | AS trả HTTP 401/403 do RS credential sai. | Không đánh đồng Client token expired; cảnh báo cấu hình. |
| **T13** | AS trả HTTP 429 + `Retry-After`. | Backoff/rate limit theo budget, fail closed nếu hết thời gian. |
| **T14** | AS trả HTTP 503, một retry được cấu hình. | Không vượt deadline/đẩy retry storm. |
| **T15** | Pool acquire queue đầy. | Bounded wait, reject sớm, giải phóng threads. |
| **T16** | Circuit breaker OPEN. | Fail fast hoặc valid cache, **không default allow**. |
| **T17** | HALF_OPEN nhiều probes cạnh tranh. | Probe concurrency bị giới hạn. |
| **T18** | Cache miss, AS outage. | Không tạo cached principal giả. |
| **T19** | Cache hit còn TTL, AS outage. | Chỉ được dùng nếu policy/`no-store`/`exp` cho phép. |
| **T20** | Cache entry hết TTL, AS outage. | Không stale-if-error vô hạn; fail closed. |
| **T21** | Cache active nhưng token `exp` đã qua. | Không được cấp quyền. |
| **T22** | AS revoke token, RS node A/B cache khác nhau. | Đo revoke→deny, tuân thủ SLA. |
| **T23** | AS replica chậm hội tụ revoke. | Bảo vệ theo consistency/replication policy. |
| **T24** | Token active đúng hạn nhưng sai audience. | Từ chối, không bỏ audience check. |
| **T25** | Token active thiếu scope. | 403 authorization, không side effect. |
| **T26** | Token đúng scope nhưng sai owner/tenant. | BOLA/IDOR bị chặn. |
| **T27** | Nhiều issuers, token AS A bị gửi nhầm AS B. | Không lộ token/credential, đúng routing. |
| **T28** | Gateway deadline ngắn hơn RS và trả 504. | RS có deadline/cancellation riêng, không giữ zombie calls. |
| **T29** | Retry được bật đồng thời ở Gateway, RS, AS. | Có retry budget, tránh multiplication. |
| **T30** | DPoP-bound token thiếu proof; AS timeout. | Không dùng proof thiếu hoặc stale principal để cấp quyền. |
| **T31** | mTLS-bound token có cert thumbprint sai. | Từ chối dù metadata active cached. |
| **T32** | Request/trace logger ghi `Authorization` hoặc introspection body. | Redaction; không lưu credential/PII. |
| **T33** | Token guessing 1.000 requests/s đến RS. | Rate limit/bulkhead bảo vệ AS. |
| **T34** | RS restart khi AS outage. | Health/restart policy không gây restart storm. |
| **T35** | AS timeout chỉ ở một region. | Circuit/cache/metrics cô lập theo miền lỗi. |
| **T36** | AS request hoàn thành sau khi Client/Gateway đã timeout. | Không trả response cho caller đã đóng, giải phóng worker/socket. |

### Ưu tiên các test có hậu quả nghiêm trọng

Nếu thời gian test hạn chế, bắt buộc kiểm **T02, T05, T09, T10, T12, T16, T18, T20, T21, T22, T24, T26 và T28**. Chúng bắt lỗi **fail-open, stale authentication, timeout không hiệu lực, credential confusion và cascading resource exhaustion**.

## 26. Runbook khi introspection timeout tăng đột biến

Khi dashboard cho thấy p99 introspection tăng và timeout rate vượt ngưỡng, cần làm theo thứ tự có tính bảo mật:

### Bước 1: Xác định miền lỗi

- AS nào/region nào bị ảnh hưởng? Có phải mọi service hay chỉ một RS?
- Lỗi đang ở DNS, pool acquire, connect, TLS, read hay overall deadline?
- AS trả `active:false` bình thường nhưng RS hiểu sai, hay thực sự là `timeout`?
- Tỷ lệ **cache miss** hoặc token guessing có tăng bất thường?
- Có deployment/rotation secret/TLS certificate/config thay đổi gần thời điểm sự cố?

### Bước 2: Đo sự cố phụ thuộc

- AS CPU/thread pool/DB connection pool có quá tải?
- Token Store query latency, hot partitions, replica lag và throttling?
- Network packet loss, connection resets, DNS failures và routing?
- Gateway retries hoặc circuit breakers đã mở đồng loạt?
- RS có queue/pool acquire wait kéo dài trước cả lúc connect AS?

### Bước 3: Hạn chế tác động, không nới authentication

1. **Không tắt token validation** hoặc trả authenticated principal mặc định.
2. Bật/giữ **rate limits, bounded queues và circuit breaker** theo chính sách đã kiểm.
3. Chỉ dùng cache metadata **còn hợp lệ và được phép**, không tự nới TTL quá `exp` hoặc revocation SLA.
4. Cân nhắc **định tuyến tới AS replica/region đã được cấu hình tin cậy**, không chuyển raw token tới URL động do Client cung cấp.
5. Giảm retry amplification nếu có dấu hiệu AS đang bị quá tải.
6. Khi cần, **throttle một phần traffic** an toàn thay vì cho qua protected APIs.

### Bước 4: Điều tra và khôi phục

- Xem trace/request IDs **không chứa token** để phân tích timing.
- Sau khi AS hồi phục, đo breaker half-open/circuit close và backlog drain.
- Test lại 401 invalid token, 403 insufficient scope, no-cache outage và stale cache behavior.
- Kiểm các token revoked trong thời gian outage đã bị từ chối sau giới hạn freshness.
- Làm postmortem gồm latency histogram, failed auth rates, TTL, timeout budget và cải tiến.

**Không “khắc phục” tạm bằng cách đặt read timeout vô hạn** hoặc thay `active:false` với principal được đánh dấu success. Đây là thay đổi ngữ nghĩa an ninh, không chỉ thay parameter vận hành.

## 27. Những anti-pattern và hậu quả bảo mật

| Anti-pattern | Hậu quả | Cách thay thế |
|---|---|---|
| Không cấu hình timeout HTTP client. | Blocking threads lâu khi AS treo. | Hữu hạn connect/read/pool + tổng deadline. |
| Coi read timeout bằng total call timeout. | Slow streaming/queue kéo dài ngoài SLO. | Kiểm toàn bộ elapsed và client cancellation. |
| Đặt Gateway timeout ngắn nhưng RS timeout rất dài. | 504 tăng, RS zombie work/connection exhaustion. | Hierarchical deadlines và cleanup. |
| Mỗi timeout spawn một thread mới để gọi AS. | Thread storm, memory exhaustion. | HTTP transport timeout, bounded pool/bulkhead. |
| Retry tất cả exceptions ba lần. | Amplify AS outage, Client chờ lâu. | Selective retry nhỏ dưới deadline, hoặc zero retry. |
| Retry `active:false`. | Tải không cần, che lỗi token invalid. | Từ chối credential sau kết quả AS hợp lệ. |
| Bắt mọi exception rồi trả principal giả. | **Fail open**, token unknown/revoked truy cập được. | Không cấp quyền nếu thiếu bằng chứng hợp lệ. |
| AS outage → trả “token expired” luôn. | Client refresh storm, che hạ tầng. | Tách dependency error và invalid token. |
| Chắc chắn AS timeout luôn được Spring mapping 503. | Sai HTTP contract/test. | Custom handler và HTTP integration tests. |
| Circuit OPEN → cho phép token bất kỳ. | Bypass authentication hàng loạt. | Fail fast closed hoặc valid permitted cache. |
| Cache active không có TTL/`exp`. | Token hết hạn/thu hồi vẫn active tại RS. | TTL bounded, invalidation và no-store compliance. |
| Stale-while-error vô hạn. | Revoke/expiry SLA vô hiệu. | Không dùng quá validity window. |
| Cache metadata chung cho mọi audience/tenant. | Cross-service/cross-tenant privilege escalation. | Namespaced cache keys và per-route validation. |
| Chỉ kiểm `active:true` không kiểm audience. | Token API khác dùng được sai nơi. | Exact audience/issuer policy. |
| Dùng `sub`/scope từ HTTP header Client tự khai. | Identity/permission spoofing. | Metadata từ introspection đáng tin. |
| AS timeout → tắt DPoP/mTLS checks. | Sender-bound token bị downgrade. | Proof/cert validation độc lập. |
| Cho Client chọn introspection URI. | SSRF, raw token gửi tới attacker. | Static allowlisted trusted AS routing. |
| Log raw token để tra timeout. | Lộ credential ở telemetry. | Request ID, outcome codes và redacted logs. |
| Metric labels chứa user/token/request ID. | Cardinality explosion + privacy leak. | Low-cardinality labels. |
| Chỉ unit test fake principal, bỏ HTTP AS. | Không thấy DNS/TLS/read/pool errors. | HTTP mock server + fault injection. |
| Coi cache hit là lần introspection mới. | Sai age/revocation metrics. | Giữ `lastVerifiedAt` và `cacheValidUntil` riêng. |
| Bỏ object-level authorization khi AS chậm. | BOLA/IDOR ngay cả khi token hợp lệ. | Scope + tenant + owner checks luôn chạy. |

## 28. Checklist production cho Timeout introspection

1. **Xác định ngữ nghĩa**: timeout là **không có quyết định active hợp lệ**, khác `active:false` và khác thiếu scope.
2. **Chọn trusted AS/introspection endpoint** bằng cấu hình, HTTPS và credential riêng của Resource Server.
3. **Có tổng introspection deadline**, không chỉ connect/read timeout.
4. **Bảo đảm timeout từng giai đoạn**: DNS/pool/connect/TLS/write/first-byte/read trong phạm vi HTTP client hỗ trợ.
5. **Đặt deadline RS nhỏ hơn Gateway/Client** và chừa budget cho business/authorization.
6. **Có cancellation/cleanup**, xác minh thread/connection pool không tích tụ sau timeout.
7. **Giới hạn retry**, backoff/jitter có budget, không retry token inactive hoặc sai policy.
8. **Có bulkhead, pool và queue bounded**, chống token guessing và AS overload.
9. **Circuit breaker không fail open**, chỉ giúp fail fast hoặc dùng cache còn hạn theo policy.
10. **Caching tuân thủ `no-store`, `exp` và revocation freshness SLA**, không stale-while-error vô hạn.
11. **Phân biệt HTTP 401/403/503/504** theo lớp lỗi và framework/config thực tế; không khẳng định mapping mặc định sai.
12. **Audience/issuer/scope/tenant/object authorization** phải được áp dụng ngay cả khi introspection/cache hoạt động.
13. **Sender-bound tokens cần DPoP/mTLS proof checks**, không chỉ đọc `cnf` trong metadata.
14. **Metrics p50/p95/p99**, timeout by stage, in-flight, pool wait, cache age và circuit state đủ để debug.
15. **Không log raw token, RS secret, PII**, không đưa chúng vào metric labels hoặc tracing baggage.
16. **Chạy HTTP integration và chaos tests**: DNS/connect/read/TLS, response partial, AS 429/5xx, invalid active, gateway timeout và cache stale.
17. **Kiểm không có side effects khi auth fail**, thay vì chỉ nhìn response status.
18. **Có runbook, alert và postmortem** cho AS outage, revocation SLA và rollover credentials/TLS.

### Câu hỏi tự kiểm tra

**1. AS timeout có đồng nghĩa token bị expired hoặc revoked?**  
Không. Timeout nghĩa là RS không nhận được quyết định đáng tin trong thời hạn. Không được cấp quyền khi thiếu bằng chứng hợp lệ, nhưng không kết luận nguyên nhân token inactive.

**2. `connectTimeout=200ms` và `readTimeout=500ms` có bảo đảm mỗi introspection luôn hoàn thành trong 700ms?**  
Không. Pool queue, DNS, TLS, chunked response, retries và library semantics có thể kéo dài tổng thời gian. Cần một **total deadline** được thực thi và test.

**3. Nếu AS outage và circuit breaker mở, có được trả principal mặc định đã xác thực?**  
Không. Chỉ dùng metadata đã xác minh còn cache hợp lệ theo policy, nếu có; nếu không phải fail closed.

**4. Vì sao token `active:true` trong cache vẫn có thể không đủ để truy cập đơn hàng?**  
Vì token có thể sai audience/scope, thuộc tenant khác, không sở hữu object hoặc thiếu DPoP/mTLS proof; còn rủi ro bị revoke trong cửa sổ cache.

**5. Retry hai lần sau timeout có luôn làm hệ thống tốt hơn?**  
Không. Nó có thể nhân tải AS đúng lúc AS quá tải và vượt request deadline. Cần selective retry theo ngân sách hoặc chọn không retry.

**6. AS trả HTTP 200 với `{"active":false}` có phải AS outage?**  
Không. Đây là introspection response hợp lệ biểu thị token inactive. Token bị từ chối, thường không nên retry.

**7. Tại sao cần phân biệt Gateway 504 và Resource Server 503?**  
504 có thể do Gateway chờ upstream quá lâu; 503 có thể là response RS chủ động trả khi dependency không khả dụng theo custom contract. Chúng phát sinh ở các tầng khác nhau và không nói trực tiếp token invalid.

**8. Bài test dùng Spring Security `opaqueToken()` trong MockMvc có chứng minh HTTP timeout introspection không?**  
Không. Nó dựng authentication fixture và thường bypass HTTP AS; cần fake introspection server và test filter/transport thật.

**9. Timeout có làm `@PreAuthorize` tự bỏ qua scope không?**  
Không nên. Nếu authentication không thành công thì protected method không được chạy; nếu cache còn hợp lệ được phép dùng thì method authorization vẫn kiểm scope, tenant và object như bình thường.

**10. Giá trị timeout “đúng” là bao nhiêu?**  
Không có con số chung cho mọi AS/region/traffic. Chọn từ **API SLO**, latency phân vị cao, network/pool/AS capacity, retry policy và revocation budget; sau đó kiểm bằng fault injection.

**Ghi nhớ cốt lõi:** **Timeout introspection là ranh giới chờ xác minh credential, không phải phép thay thế quyết định `active` của Authorization Server**. Một Resource Server an toàn cần **deadline tổng và timeout theo stage, fail closed, retry có ngân sách, bounded concurrency/circuit breaker, cache freshness có kiểm soát, metrics và chaos tests**. Khi AS chậm hoặc không sẵn sàng, hệ thống có thể **giảm khả năng phục vụ protected requests**, nhưng **không được giảm tiêu chuẩn xác thực**. Thao tác được phép vẫn phải đạt **audience, scope, expiration, revocation và object authorization**, cùng sender binding nếu có.

### Tài liệu tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — OpaqueTokenAuthenticationProvider](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html)
- [Spring Framework — SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html)
- [Spring Framework — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html)
- [Spring Security — Opaque Token Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)

