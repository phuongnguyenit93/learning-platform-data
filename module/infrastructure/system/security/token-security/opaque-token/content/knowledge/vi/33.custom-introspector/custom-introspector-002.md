# Gọi HTTP client trong Custom OpaqueTokenIntrospector của Spring Security

## 1. Bối cảnh: vì sao introspector cần HTTP client?

Trong OAuth 2.0, **opaque access token** là một chuỗi token mà **Resource Server (RS)** không được giả định có thể giải mã hoặc tự xác minh như JWT đã được ký. Để kiểm tra token, RS thường gọi **Authorization Server (AS)** qua **token introspection endpoint** theo RFC 7662.

Ví dụ một Client gửi yêu cầu:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

Ứng dụng Tasks API sử dụng Spring Security. Trong quá trình authentication, một `OpaqueTokenIntrospector` gửi HTTP request đến AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-tasks-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

AS trả một JSON response:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Nếu token không được AS xác nhận active, response có thể chỉ là:

```json
{
  "active": false
}
```

Vậy **HTTP client** là ranh giới quan trọng: nó chuyển bearer credential tới đúng AS, xác thực chính RS với AS, nhận response đáng tin và **không biến lỗi mạng thành quyền truy cập**.

Bài học thuộc chương **Custom introspector**, đề mục **Gọi HTTP client**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module là hiểu opaque access token, so sánh với JWT và thiết kế introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi an toàn.

> **Ý chính:** Tạo một HTTP POST thành công chưa đồng nghĩa token hợp lệ. `HTTP 200` có thể mang `active=false`. Ngược lại, `HTTP 401` từ chính AS có thể chỉ báo **introspection caller credential của RS sai**, không chứng minh bearer token của người gọi đã hết hạn.

## 2. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Mô tả chính xác request HTTP gửi tới token introspection endpoint của AS.
2. Phân biệt OAuth Client → RS **Bearer credential** với RS → AS **introspection client authentication**.
3. Tạo HTTP client phù hợp cho Spring Security 6.x / Spring Boot 3.x.
4. Chọn lúc nên dùng introspector được Spring cung cấp thay vì tự viết HTTP và JSON parser.
5. Mã hóa body `application/x-www-form-urlencoded` và credentials đúng contract.
6. Cố định HTTPS endpoint, xác minh TLS certificate/hostname và ngăn SSRF/token exfiltration.
7. Thiết lập connect/read/request timeout, connection pool và giới hạn tài nguyên.
8. Diễn giải `active=false`, `active=true` và lỗi HTTP/protocol đúng cách.
9. Phân loại AS HTTP 401/403/429/5xx, network timeout và malformed JSON.
10. Giữ **fail-closed authentication** với mọi trường hợp không có bằng chứng hợp lệ.
11. Kiểm issuer, audience, token type, expiration, scope và object permissions sau introspection.
12. Thiết kế retry, caching, revocation SLO và multi-region failover an toàn.
13. Quan sát HTTP client mà không ghi raw access token, Client secret hay PII.
14. Viết unit test và HTTP integration test với fake AS.
15. Chẩn đoán sự cố TLS, AS credential, serialization, timeout, pool exhaustion và cache.

### 2.1. Phạm vi phiên bản

Code minh họa dành cho **Java 17+, Spring Boot 3.x, Spring Security 6.x, Servlet/MVC**. Các API của `RestTemplateBuilder` và một số introspector constructors có thể bị deprecated/thay thế ở Spring Boot/Security phiên bản mới: đối chiếu API với version đã khóa trước khi đưa vào production.

Đối với **WebFlux**, authentication dùng reactive stack (ví dụ `ReactiveOpaqueTokenIntrospector`), không copy trực tiếp Java `HttpSecurity` hoặc synchronous HTTP call vào reactive event loop.

### 2.2. Hai cách triển khai sẽ được phân biệt

- **Ưu tiên khi có thể:** Dùng introspector của Spring Security để xử lý protocol, chỉ **tùy biến HTTP client và bọc thêm validation**.
- **Tự viết HTTP transport:** Dùng khi AS có đặc thù thực sự hoặc muốn kiểm soát protocol, nhưng cần tự xử lý strict parsing, security và compatibility.

Bài tập trung vào cách gọi HTTP **đúng và đáng tin**, không khuyến khích tự xây OAuth 2.0 framework từ đầu.

## 3. Sơ đồ trust boundary

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server / Bearer filter
    participant INT as Custom OpaqueTokenIntrospector
    participant HTTP as Outbound HTTPS HTTP client
    participant AS as Authorization Server
    participant API as Tasks business service

    C->>RS: Authorization: Bearer opaque-T
    RS->>INT: introspect(T)
    INT->>HTTP: POST trusted introspection URI + RS identity
    HTTP->>AS: form token=T; authenticate RS
    AS-->>HTTP: HTTP status + active/metadata
    HTTP-->>INT: response hoặc verified transport failure

    alt active=false
        INT-->>RS: Authentication failure
        RS-->>C: 401 invalid_token
    else AS unavailable / malformed response
        INT-->>RS: Verification unavailable (không principal)
        RS-->>C: Fail closed; HTTP mapping theo policy
    else active=true
        INT->>INT: Validate expected aud/issuer/type/expiry
        INT-->>RS: OAuth2AuthenticatedPrincipal + authorities
        RS->>RS: Route/scope authorization
        RS->>API: Forward nếu đạt policy
        API->>API: Check object ownership/tenant
        API-->>C: Business result / denied
    end
```

Những ranh giới cần nhớ:

| Ranh giới | Dữ liệu đáng tin từ đâu? | Nguy cơ |
|---|---|---|
| Client → RS | Bearer token là **đầu vào chưa được xác minh**. | Token rác, stolen token, header injection. |
| RS → AS | Trusted AS URI, TLS và credential của RS. | Gửi raw token sang AS giả, SSRF, secret leakage. |
| AS → Introspector | Response của AS đã được xác thực qua transport và caller authorization. | Malformed response, mixed-up issuer, quá nhiều claims. |
| Introspector → Spring Security | Authenticated principal **chỉ khi xác minh thành công**. | Fail open, authority escalation, sai audience. |
| SecurityFilterChain → business API | Principal cùng scope đã xác minh. | BOLA/IDOR, cross-tenant access. |

## 4. Phân biệt hai cặp credentials

**Request 1 — Client gọi Resource Server:**

```http
Authorization: Bearer <opaque-access-token-cua-client>
```

**Request 2 — Resource Server gọi Authorization Server introspection:**

```http
Authorization: Basic <resource-server-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-can-kiem>
```

Đây là **hai loại credentials khác nhau**.

- Bearer token là đối tượng cần xác minh, thường đặt trong **form body** của introspection request.
- RS credentials xác thực **introspection caller** với AS, thường qua HTTP Basic, mTLS hoặc một phương thức Client authentication khác do AS hỗ trợ.
- **Không chuyển nguyên header `Authorization: Bearer` của Client sang AS thành auth credential của RS**.
- **Không dùng public Client secret không tồn tại** của SPA/mobile làm RS introspection credential.
- **Không hardcode RS secret** hoặc đặt nó vào exception, URL, log hay metric labels.

### 4.1. AS phải xác thực và ủy quyền introspection caller

RFC 7662 yêu cầu introspection endpoint được bảo vệ và caller được xác thực/ủy quyền. Một Client có credential introspection hợp lệ không nhất thiết được xem metadata của **mọi token, mọi audience, mọi tenant**.

### 4.2. HTTP Basic không phải lựa chọn duy nhất

Một AS triển khai có thể yêu cầu Client authentication bằng **mTLS, private_key_jwt hoặc cơ chế khác** tùy profile. Cấu hình `client-id`/`client-secret` built-in thường phù hợp một số hình thức authentication mặc định, nhưng không có nghĩa mọi AS custom profile đều hỗ trợ nó.

### 4.3. Đừng suy người trình bearer từ `client_id`

`client_id` trong response introspection liên quan OAuth Client/grant, không chứng minh người hiện đang cầm token chính là Client ban đầu. Với token Bearer, ai giữ chuỗi token đều có thể trình nó trừ khi token được ràng buộc sender proof.

## 5. RFC 7662: endpoint, method, content type

Một token introspection request chuẩn dùng:

- **HTTP POST** đến introspection endpoint do AS cung cấp.
- **`Content-Type: application/x-www-form-urlencoded`** cho body.
- Form parameter **`token`** chứa token cần kiểm.
- **`token_type_hint`** là tùy chọn, không phải bằng chứng token type.
- Authentication/authorization cho introspection caller theo AS profile.
- HTTPS/trusted TLS channel.
- Response JSON chứa Boolean `active`.

### 5.1. Ví dụ dùng cURL, chỉ với synthetic token

```bash
curl --fail-with-body --request POST \
  --url "https://auth.example.com/oauth2/introspect" \
  --user "tasks-rs:<synthetic-test-secret>" \
  --header "Accept: application/json" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=opq_SYNTHETIC_TEST_TOKEN" \
  --data-urlencode "token_type_hint=access_token"
```

**Cảnh báo:** Không chạy lệnh này với production secret/token rồi chia sẻ shell history, CI output hoặc screen recordings. `--user` trên command line có thể lộ credential trong process lists/shell history tùy môi trường. Với môi trường thật, dùng client/secret injection được bảo vệ và test tooling có chính sách bảo mật phù hợp.

### 5.2. Vì sao không đặt token trong URL?

Không làm:

```http
GET /oauth2/introspect?token=opq_REAL_TOKEN HTTP/1.1
```

URL có thể bị ghi tại proxy, access log, monitoring, browser history hoặc Referer. HTTP form POST qua TLS giảm những kênh leak đó, nhưng body **vẫn có thể bị ghi log** nếu instrumentation bật sai.

### 5.3. Vì sao `token_type_hint` chỉ là hint?

AS có thể bỏ qua hint hoặc xác định type dựa trên token store. RS không được tin "tôi đã gửi hint access_token" như bằng chứng token thật là access token; token type policy và AS implementation phải tránh refresh/ID-token confusion.

### 5.4. Header `Accept: application/json`

Có thể gửi `Accept: application/json` để mô tả response mong đợi. Dù HTTP status là 200, parser còn phải kiểm cấu trúc JSON và `active`. Không tin server chỉ vì response body parse thành JSON object.

## 6. Form encoding: đừng nối chuỗi không escape

Một opaque token có thể chứa ký tự như `+`, `/`, `=` hoặc những ký tự khác tùy token format. Nối chuỗi:

```java
// PHẢN VÍ DỤ
String body = "token=" + rawToken + "&token_type_hint=access_token";
```

sẽ sai nếu token chứa `&` hoặc `+`. Trong `application/x-www-form-urlencoded`, các ký tự reserved có ý nghĩa cú pháp.

### 6.1. Sử dụng form encoder

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encodedToken =
    URLEncoder.encode(rawToken, StandardCharsets.UTF_8);

String body =
    "token=" + encodedToken +
    "&token_type_hint=access_token";
```

Ví dụ:

```text
Raw token:    abc+def/ghi==
Form value:   abc%2Bdef%2Fghi%3D%3D
```

`URLEncoder` được thiết kế cho URL-encoded form components, **không dùng để encode toàn bộ URI hay path**. Nếu dùng Spring `MultiValueMap` với phù hợp HTTP message converter, Spring có thể thực hiện encoding cho form body.

### 6.2. Đúng charset

UTF-8 là mặc định an toàn cho nhiều trường hợp. Token thường là chuỗi ASCII được AS phát; dù vậy phải theo profile đã thỏa thuận và tránh tự chuyển đổi/normalize token khi không có yêu cầu. **Không trim/lowercase/token-decode thủ công** làm đổi exact opaque value.

### 6.3. Giới hạn token length

Attacker có thể gửi token hàng MB để ép RS xây HTTP body lớn, dùng CPU/memory hoặc tràn header limits. Lớp bearer resolver/edge/RS nên có giới hạn hợp lý, consistent với AS contract; một custom HTTP client cũng có thể giới hạn token length trước khi gửi.

## 7. HTTP Basic theo OAuth 2.0: chú ý encoding Client ID/secret

RFC 6749 `2.3.1 quy định khi dùng HTTP Basic, `client_id` và `client_secret` trước tiên được encode theo quy tắc **`application/x-www-form-urlencoded`**, rồi dùng để tạo Basic credentials.

Ví dụ hai thành phần có ký tự đặc biệt:

```text
Client ID:     tasks+rs
Client secret: a:b&c
```

Không nên chỉ ghép thẳng `tasks+rs:a:b&c` rồi Base64 encode và mặc định AS sẽ hiểu đúng. Với profile OAuth 2.0 Basic, cần tuân server/client authentication contract.

### 7.1. Hàm minh họa encoding OAuth Basic

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String oauth2BasicHeader(
    String clientId,
    String clientSecret
) {
    String encodedId =
        URLEncoder.encode(clientId, StandardCharsets.UTF_8);
    String encodedSecret =
        URLEncoder.encode(clientSecret, StandardCharsets.UTF_8);

    String pair = encodedId + ":" + encodedSecret;
    String b64 = Base64.getEncoder().encodeToString(
        pair.getBytes(StandardCharsets.UTF_8)
    );

    return "Basic " + b64;
}
```

**Hàm này là ví dụ cho form-encoding credentials theo RFC 6749**, không phải hàm cung cấp mọi phương thức Client authentication. `Base64` là **encoding, không phải encryption**; credential chỉ được bảo vệ khi truyền qua TLS đã xác thực và không bị ghi log.

### 7.2. Điều gì cần test với AS thật?

- Client ID/secret có `+`, `:`, `&`, `%`.
- AS có hiểu Basic đúng theo RFC 6749 hay có vendor-specific behavior?
- Client authentication bằng Basic có được phép hay AS yêu cầu mTLS/private_key_jwt?
- Credential rotation khi RS vẫn giữ pooled HTTP connections.
- AS HTTP 401 với `WWW-Authenticate` có được phân loại là caller-auth error?

### 7.3. Không tái dùng Client auth header sang host khác

Một HTTP client có Basic interceptor nên **chỉ dùng cho trusted introspection endpoint**, không phải một RestTemplate singleton dùng gọi mọi URL do request quyết định. Không tự follow redirects tới host khác khi body chứa token và Authorization chứa RS credential.

## 8. Kết quả HTTP: tuyệt đối phân biệt trạng thái request và trạng thái token

### 8.1. HTTP 200, `active=true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"tasks:read","aud":"https://tasks-api.example.com"}
```

AS đã phản hồi về trạng thái token. Introspector còn cần kiểm policy của RS (aud, issuer/trust, type, expiry, v.v.) trước khi đưa principal vào Spring Security.

### 8.2. HTTP 200, `active=false`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Đây là **negative token-state result có thẩm quyền** theo AS/caller policy. RS phải từ chối token, không tạo authenticated principal. **Không suy chính xác expired/revoked/unknown** từ `active=false`.

### 8.3. HTTP 401/403 từ AS

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-introspection"
```

Thường liên quan **RS introspection caller authentication/authorization**. Không phải token-state Boolean, vì AS chưa cung cấp introspection result đáng tin.

### 8.4. HTTP 429 từ AS

RS bị rate limited có thể nhận `429 Too Many Requests`. Đây là **dependency throttling**, không phải token inactive. Retry logic phải bounded và tôn trọng `Retry-After` nếu policy/latency budget cho phép.

### 8.5. HTTP 5xx, network timeout và TLS failure

Không có bằng chứng token active. Nếu không có **verified positive cache entry còn hạn đúng policy**, phải fail closed. Không đổi thành authenticated principal hoặc `active=true` để giữ uptime.

### 8.6. HTTP 200 nhưng JSON không hợp lệ

```json
{"active":"true"}
```

```json
{"scope":"tasks:read"}
```

```json
{"active":null}
```

Các response trên **không cung cấp Boolean `active=true` hợp lệ**. Không dùng truthiness, string conversion lỏng lẻo hoặc giả định HTTP 200 là đủ.

## 9. Bảng phân loại đầy đủ HTTP client outcome

| AS / transport outcome | Ý nghĩa | Hành động an toàn của RS | Telemetry gợi ý |
|---|---|---|---|
| HTTP 200 `active=true`, metadata hợp lệ. | AS xác nhận token active. | Kiểm resource policy, tạo principal nếu đạt. | `TOKEN_ACTIVE` |
| HTTP 200 `active=false`. | AS không xác nhận active. | Từ chối token. | `TOKEN_INACTIVE` |
| HTTP 200 thiếu `active`. | Protocol/schema sai. | Không xác thực. | `MALFORMED_RESPONSE` |
| HTTP 200 `active="true"`. | Sai kiểu Boolean. | Không xác thực. | `MALFORMED_RESPONSE` |
| HTTP 200 HTML từ reverse proxy. | Không phải JSON introspection response. | Fail closed, xử lý dependency/protocol. | `INVALID_CONTENT_TYPE` |
| HTTP 400 do AS từ chối request form. | Có thể lỗi request/Client integration. | Fail closed, review encoder. | `INTROSPECTION_REQUEST_INVALID` |
| HTTP 401/403 từ AS. | Caller auth/permission issue. | Fail closed; alert credential. | `CALLER_AUTH_ERROR` |
| HTTP 404/405 từ AS. | URI/method/config sai. | Fail closed; sửa deployment. | `ENDPOINT_MISCONFIGURED` |
| HTTP 408/429 từ AS/gateway. | Timeout/throttling. | Fail closed; retry bounded nếu hợp lý. | `THROTTLED_OR_TIMEOUT` |
| HTTP 5xx. | AS/gateway error. | Fail closed; circuit breaker policy. | `DEPENDENCY_ERROR` |
| DNS/connection refused. | Không đến được AS. | Fail closed, kiểm network. | `CONNECT_ERROR` |
| TLS certificate/hostname mismatch. | Kênh không đáng tin. | Fail closed; không tắt TLS verification. | `TLS_TRUST_ERROR` |
| Read/request timeout. | Không nhận được result đúng hạn. | Fail closed nếu không có verified cache hợp lệ. | `HTTP_TIMEOUT` |
| Response quá lớn. | Nguy cơ DoS/AS bug. | Giới hạn bytes, reject. | `RESPONSE_SIZE_EXCEEDED` |
| Cache hit còn hạn. | Có verified metadata theo policy. | Có thể dùng, vẫn kiểm aud/scope/exp. | `VERIFIED_CACHE_HIT` |
| Cache hit đã hết hạn. | Không còn bằng chứng được chấp nhận. | Không dùng, gọi AS/fail closed. | `EXPIRED_CACHE_ENTRY` |

**Một lỗi response ở Tasks API** có thể có mã HTTP khác với **HTTP status của AS introspection call**. Không trộn hai status nguồn trong logs/metrics.

## 10. Chọn HTTP client: delegate framework hay tự triển khai?

| Phương án | Phù hợp khi | Cần cẩn thận |
|---|---|---|
| Built-in `OpaqueTokenIntrospector` theo Spring version. | AS hỗ trợ chuẩn RFC 7662 và client auth profile tương thích. | Kiểm timeout/transport defaults và custom audience. |
| `NimbusOpaqueTokenIntrospector` với custom `RestOperations` (Spring Security 6.x hỗ trợ). | Muốn tùy biến connection/Basic auth/tracing mà giữ parser của Spring. | Constructor/version compatibility, credential encoding. |
| `SpringOpaqueTokenIntrospector` hoặc API thay thế nếu version có. | Framework version cung cấp implementation/builder mới. | Không đoán class/builder signature; xem docs của version khóa. |
| Custom `OpaqueTokenIntrospector` dùng `RestClient`/`RestTemplate`. | AS vendor có protocol/client auth đặc biệt. | Bạn chịu trách nhiệm strict parser/error mapping. |
| Java `java.net.http.HttpClient`. | Muốn kiểm soát HTTP core theo JDK hoặc SDK nội bộ. | Không tự có OAuth parser/principal mapping, response limits. |
| `WebClient`/reactive introspector. | WebFlux hoặc async/reactive architecture. | Không block event loop, reactive cancellation/backpressure. |

Một **custom introspector** không nhất thiết phải tự viết socket/HTTP stack. Có thể **decorate** introspector chuẩn, chỉ thêm validation và chọn HTTP client phù hợp.

## 11. Cấu hình Spring Boot `application.yml`

Ví dụ cho **Servlet Resource Server**:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Các property `spring.security.oauth2.resourceserver.opaquetoken.*` là cấu hình built-in thường dùng trong Spring Boot 3.x.

**Đừng tạo đường dẫn sai** như `resourceserver.opaque-token.introspection-uri` rồi mặc định mọi biến thể có hiệu lực. Test actual property binding.

### 11.1. Không commit secret

`OAUTH2_INTROSPECTION_CLIENT_SECRET` phải được inject qua secret manager/Kubernetes Secret/configtree hoặc cơ chế an toàn tương đương. Không đặt literal production secret vào YAML, Dockerfile, CI output hay log.

### 11.2. URI introspection là cấu hình tin cậy

Tuyệt đối không lấy URI introspection từ:

```text
X-Introspection-URI
?introspection_url=
unverified claim inside a token
client-supplied tenant name without trusted binding
```

Đó có thể trở thành **SSRF và raw bearer-token exfiltration**.

### 11.3. Custom network policy properties

```yaml
app:
  oauth2:
    introspection:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      response-timeout: 3s
      max-response-bytes: 16384
      max-positive-cache-ttl: 5s
```

Đây là **application-specific properties**, **không phải Spring Security built-ins**. Chúng **chỉ có tác dụng** nếu Java code bind/validate và sử dụng thực sự. Ví dụ giá trị timeout/cache là giả định cần hiệu chỉnh theo hệ thống.

## 12. Cấu hình `SecurityFilterChain` sử dụng opaque token

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            // Chỉ thích hợp API stateless thuần Bearer;
            // cookie-based browser app cần CSRF policy khác.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Quan trọng:** Nếu ứng dụng tự định nghĩa `SecurityFilterChain`, phải bảo đảm chain bảo vệ API **thực sự kích hoạt opaque Resource Server mode**. `application.yml` không thay việc khai báo filter chain khi defaults đã bị custom chain thay thế.

### 12.1. Đảm bảo request match chain

Nếu có nhiều chains, `FilterChainProxy` chọn chain đầu tiên phù hợp. Một API chain hẹp `/api/**` có thể cần fallback default-deny cho các đường khác. Không để route mới ngoài tất cả chains và mặc nhiên không được Spring Security bảo vệ.

### 12.2. Khi có token invalid, controller không chạy

Bearer token chưa hợp lệ hoặc AS không thể xác minh không được dẫn đến authenticated principal. Chỉ sau đó authorization rules mới được đánh giá để cho phép business controller.

## 13. Tùy biến HTTP client của introspector có sẵn

Đối với Spring Security 6.x có `NimbusOpaqueTokenIntrospector` và constructor nhận `RestOperations`, có thể truyền một HTTP client được cấu hình cụ thể.

```java
package example.tasks.security;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Configuration
class IntrospectionHttpConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        RestTemplateBuilder builder,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        RestOperations restOperations = builder
            .basicAuthentication(clientId, clientSecret)
            .setConnectTimeout(Duration.ofSeconds(2))
            .setReadTimeout(Duration.ofSeconds(3))
            .build();

        return new NimbusOpaqueTokenIntrospector(
            introspectionUri,
            restOperations
        );
    }
}
```

**Phạm vi/giới hạn:**

- Ví dụ cho **API Spring Security 6.x có constructor nêu trên**. Một số phương thức `RestTemplateBuilder` có thể bị deprecated/thay bằng API khác ở Spring Boot version mới hơn; kiểm docs của version khóa.
- `basicAuthentication(clientId, clientSecret)` dùng Basic auth. Ví dụ giả định credential compatible với cách Spring HTTP client encode; **test credentials chứa ký tự đặc biệt theo RFC 6749 `2.3.1** hoặc dùng interceptor/client-auth mechanism đúng AS profile, thay vì chắc chắn mọi Basic helper đều form-encode sẵn.
- Không có **connection pool** hoặc **circuit breaker** được chứng minh chỉ vì hai timeout được khai báo.
- Không có **audience validation** hoặc cache mặc định do snippet này tự bổ sung.
- HTTP request client ở đây **chỉ nên dùng cho trusted introspection endpoint**; không reuse secret-bearing RestTemplate cho arbitrary URLs.
- Nếu AS yêu cầu mTLS/private_key_jwt, cần cấu hình HTTP client/authentication đúng profile thay vì áp Basic.

### 13.1. Tại sao nên tận dụng framework?

`NimbusOpaqueTokenIntrospector` xử lý phần giao tiếp và chuyển response thành `OAuth2AuthenticatedPrincipal` theo implementation. Việc tự làm lại tất cả parsing/form/exception handling thường tăng rủi ro, trong khi nhu cầu thực tế chỉ là timeout, TLS, metrics hoặc post-validation.

### 13.2. Khi nào cần custom `RestOperations`?

- Thiết lập proxy/TLS trust/certificate theo môi trường.
- Dùng connection pool với size/max-per-route.
- Đặt timeout/bulkhead/circuit breaker phù hợp.
- Thêm correlation ID, tracing và log **đã sanitize**.
- Dùng một Client authentication method đặc biệt nếu AS yêu cầu.
- Chặn redirect hoặc egress không tin cậy.
- Dùng compatible wire mock để test request đúng.

### 13.3. Không cấu hình HTTP client bằng hiệu ứng phụ toàn ứng dụng

Một RestTemplate có Basic introspection credential không nên vô tình được inject vào payment/notification SDK hoặc gọi URL từ request input. Hãy tách bean/qualified transport cho AS, giới hạn base URL và quyền egress.

## 14. Decorator: thêm validation sau HTTP call

Một introspector có thể **delegate** việc gọi AS rồi kiểm audience trước khi trả principal.

```java
package example.tasks.security;

import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
    implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Nếu delegate xác nhận inactive hoặc lỗi, phải propagate failure.
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        if (!hasExactAudience(
            principal.getAttribute("aud"),
            expectedAudience
        )) {
            throw new BadOpaqueTokenException(
                "Token is not intended for this resource"
            );
        }
        return principal;
    }

    private static boolean hasExactAudience(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

**Đây là class decorator thông thường, không phải một bean mới.** Để ghép với cấu hình HTTP client ở mục 13, thay câu lệnh `return new NimbusOpaqueTokenIntrospector(...)` trong **cùng một** phương thức `@Bean` bằng:

```java
OpaqueTokenIntrospector delegate =
    new NimbusOpaqueTokenIntrospector(introspectionUri, restOperations);
return new AudienceCheckingOpaqueTokenIntrospector(
    delegate,
    "https://tasks-api.example.com"
);
```

Như vậy chỉ có **một bean** `OpaqueTokenIntrospector` cuối cùng và không có vòng phụ thuộc giữa hai beans cùng loại. Resource audience trong sản phẩm thật nên được nạp từ cấu hình đã validate, không hardcode cho mọi môi trường.

### 14.1. Why after `delegate.introspect(token)`?

Vì các metadata như `aud` phải đến từ **AS response đã được xác minh**, không phải một HTTP header/JSON tự xưng của Client. Nếu AS trả `active=false`, delegate không được tạo principal rồi cho chạy `hasAuthority`.

### 14.2. Audience exact match

`https://tasks-api.example.com` **không** bằng `https://tasks-api.example.com.attacker.test`; không so `startsWith` hoặc substring. `aud` có thể là String hoặc Collection tùy response mapping.

### 14.3. Những validation còn thiếu trong snippet

- Trusted issuer/AS context và token type.
- Expiration/revocation policy, cache TTL.
- Tenant/principal type và OAuth Client restrictions.
- Sender-bound proof cho DPoP/mTLS khi yêu cầu.
- Domain object authorization (Task ownership/tenant).
- Error handling và observability production-grade.

**`active=true` không có nghĩa token được phép gọi mọi API**.

## 15. Tự viết transport Java 17: cấu trúc đúng trước khi parsing

Khi AS yêu cầu custom wire-level behavior, có thể dùng JDK `java.net.http.HttpClient`. Ví dụ này chỉ thực hiện **outbound request**, không tự biến HTTP 200 thành authenticated principal.

```java
package example.tasks.security;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class IntrospectionHttpTransport {

    private final HttpClient http;
    private final URI introspectionUri;
    private final String basicAuthorization;
    private final Duration requestTimeout;

    public IntrospectionHttpTransport(
        URI introspectionUri,
        String rsClientId,
        String rsClientSecret
    ) {
        if (!"https".equalsIgnoreCase(introspectionUri.getScheme())) {
            throw new IllegalArgumentException(
                "Trusted introspection endpoint must use HTTPS"
            );
        }
        if (introspectionUri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                "Introspection URI must not carry credentials"
            );
        }

        this.introspectionUri = introspectionUri;
        this.requestTimeout = Duration.ofSeconds(4);

        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            // Không tự follow 302 sang host khác cùng token/secret.
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        String encodedId = URLEncoder.encode(
            rsClientId, StandardCharsets.UTF_8
        );
        String encodedSecret = URLEncoder.encode(
            rsClientSecret, StandardCharsets.UTF_8
        );
        String pair = encodedId + ":" + encodedSecret;
        this.basicAuthorization = "Basic " +
            Base64.getEncoder().encodeToString(
                pair.getBytes(StandardCharsets.UTF_8)
            );
    }

    public HttpResponse<String> send(String rawToken)
        throws IOException, InterruptedException {

        String encoded = URLEncoder.encode(
            rawToken, StandardCharsets.UTF_8
        );
        String formBody =
            "token=" + encoded + "&token_type_hint=access_token";

        HttpRequest request = HttpRequest
            .newBuilder(introspectionUri)
            .timeout(requestTimeout)
            .header("Authorization", basicAuthorization)
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                formBody, StandardCharsets.UTF_8
            ))
            .build();

        return http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );
    }
}
```

### 15.1. Cái ví dụ này đã làm đúng

- Dùng HTTPS, không lấy URI từ request.
- Giới hạn connect/request timeout.
- Không tự follow redirects.
- Gửi `POST` với body form encoded.
- Phân biệt RS Basic credential và token ở body.
- Encode Basic credentials theo OAuth 2.0 client authentication.
- Trả `HttpResponse<String>` **để tầng khác phân tích status/body**; không tạo principal chỉ từ HTTP 200.

### 15.2. Cái ví dụ này **chưa** làm đủ cho production

- Chưa có **response body size limit**: `BodyHandlers.ofString` có thể đọc body lớn vào memory.
- Chưa có network egress allowlist/SSRF defense cho DNS rebinding và host/IP resolution.
- Chưa có custom TLS trust/mTLS, proxy constraints, pool/resource metrics.
- Chưa xử lý `IOException`, `InterruptedException`/cancellation và phân loại lỗi.
- Chưa parse `active` Boolean, metadata types và content-type.
- Chưa tạo `OAuth2AuthenticatedPrincipal` hoặc implement `OpaqueTokenIntrospector`.
- Chưa kiểm issuer/audience/scope/expiry/tenant/sender binding.
- Chưa có retry budget, circuit breaker hoặc caching.
- Chưa có response sanitization và secure audit.

**Đây là transport demonstration, tuyệt đối không coi nguyên class là full secure introspector.** Đặc biệt, production nên giới hạn body bytes trước khi tích lũy toàn bộ và bảo đảm không rò Basic credential qua redirects, interceptors hoặc HTTP diagnostics.

### 15.3. Vì sao chọn `HttpClient.Redirect.NEVER`?

Nếu AS trả 302 sang `https://attacker.test/introspect`, không nên tự POST raw token và RS credentials tới host khác. Xử lý **redirect như lỗi cấu hình/protocol**, xác định trusted endpoint mới qua configuration approval, không follow một cách tự động.

### 15.4. Request timeout khác read-idle timeout

`HttpRequest.timeout(Duration)` của Java HTTP client là timeout cho request theo client API, không nhất thiết giống read/idle timeout của mọi HTTP libraries. Kiểm semantics và đo thực tế trong test, không tự gắn nhãn "3 giây read timeout" nếu chỉ cấu hình một timeout khác.

## 16. Phân tích response của HTTP client ở tầng nào?

Một kiến trúc rõ nhiệm vụ:

```text
IntrospectionHttpTransport:
    URI, TLS, POST form encoding, RS credentials,
    timeout, response size, HTTP status.

ProtocolIntrospectionParser:
    JSON schema, active boolean, metadata types,
    invalid vs dependency/protocol errors.

ResourceTokenPolicy:
    trusted AS/issuer, audience, token type, exp,
    allowed scopes and sender constraints.

SpringOpaqueTokenIntrospector:
    return verified OAuth2AuthenticatedPrincipal
    or throw authentication/verification failure.

SecurityFilterChain / Service:
    HTTP method/route/authority + object/tenant access.
```

Việc tách lớp giúp test dễ hơn, và tránh một phương thức bắt `Exception` rồi return "anonymous-but-authenticated" để giữ availability.

### 16.1. Pseudocode xử lý strict response

```text
function parseIntrospectionResponse(httpResponse):
    status = httpResponse.status

    if status == 401 or status == 403:
        fail CALLER_AUTH_OR_PERMISSION_ERROR

    if status == 429:
        fail INTROSPECTION_THROTTLED

    if status >= 500:
        fail INTROSPECTION_DEPENDENCY_ERROR

    if status != 200:
        fail INTROSPECTION_PROTOCOL_OR_CONFIG_ERROR

    ensure responseContentTypeIsJsonAndBodyIsBounded()

    json = parseJsonStrictly()
    ensure json is object
    ensure json.active is BOOLEAN

    if json.active == false:
        fail BAD_OPAQUE_ACCESS_TOKEN

    validate trustedIssuerOrTrustedEndpointBinding
    validate exactResourceAudience
    validate accessTokenTypeAndExpiration
    validate metadataTypes/tenant/senderConstraints

    return verifiedPrincipalWithLeastPrivilegeAuthorities
```

Đây là **giả mã**, không phải cú pháp Java runnable. Những metadata ngoài `active` là tùy chọn theo RFC 7662, nhưng **nếu một RS cần chúng để đưa ra quyết định an toàn thì contract phải có nguồn tin cậy**; không default grant khi thiếu.

### 16.2. Không dùng exception string để phân loại status

Có thể giữ internal error classes `CALLER_AUTH_ERROR`, `AS_TIMEOUT`, `MALFORMED_RESPONSE` nhưng không parse `exception.getMessage().contains("401")`. Sử dụng typed status từ HTTP transport/exception mapping phù hợp.

### 16.3. Không trả toàn bộ metadata cho Client

Response introspection có thể chứa `sub`, `client_id`, `aud`, roles hoặc PII. RS dùng metadata để quyết định, không tự xuất toàn bộ principal dưới `/debug/me` công khai.

## 17. HTTP status của AS và status của RS là hai việc khác nhau

```mermaid
sequenceDiagram
    participant Client as OAuth Client
    participant RS as Tasks Resource Server
    participant AS as Authorization Server

    Client->>RS: GET /api/tasks, Bearer T
    RS->>AS: POST /introspect(T), Basic RS credentials

    alt AS returns HTTP 200, active=false
        AS-->>RS: HTTP 200 {"active":false}
        RS-->>Client: HTTP 401 invalid_token
    else AS rejects RS credential
        AS-->>RS: HTTP 401 (RS client unauthorized)
        RS-->>Client: Fail closed; status by safe error mapping
    else AS returns active true but scope is insufficient
        AS-->>RS: HTTP 200 {"active":true,"scope":"tasks:read"}
        RS-->>Client: HTTP 403 insufficient_scope on DELETE
    end
```

**Đừng đặt một metric tên `oauth_401_total` rồi trộn AS 401 và RS 401**. Cần nhãn `emitter=AS|RS|EDGE` hoặc các metrics riêng, với cardinality được giới hạn.

### 17.1. 401 cho invalid token

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Đây là Bearer authentication failure từ RS cho Client, không phải HTTP status của AS introspection call.

### 17.2. 403 cho thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

Áp dụng khi token hợp lệ nhưng không có authority cần thiết. Business object denial có thể trả 403 hoặc safe 404 tùy domain policy.

### 17.3. 503 có thể phù hợp với AS outage

Khi AS timeout/5xx, RS không có cache verified còn hạn, có thể trả `503 Service Unavailable` nếu error contract yêu cầu để Client phân biệt dependency outage với invalid token. **Spring Security mặc định không nhất thiết tự map mọi introspection timeout thành 503**; phải tự wiring và test exception translation.

Không đổi dependency failure thành "token revoked" hay cho qua request chỉ để tăng uptime.

## 18. Fail closed là invariant quan trọng nhất

Giả sử transport trả exception:

```java
// PHẢN VÍ DỤ - KHÔNG SỬ DỤNG
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return fakeAuthenticatedAdminPrincipal();
}
```

Đây là lỗi bảo mật nghiêm trọng: khi AS bị outage, mọi Bearer token (kể cả token giả) có thể được cấp quyền.

### 18.1. Quy tắc

- `active=false` → reject.
- JSON malformed → reject.
- AS 401/403 cho RS → reject/fail closed.
- AS 5xx/timeout/TLS failure → reject/fail closed nếu không có verified cache hợp lệ.
- Cached principal đã quá `exp` hoặc revocation TTL → **không** dùng.
- Không tạo principal từ HTTP response chỉ vì status 200.
- Không bắt all-exceptions rồi `return null` hay `permitAll`.

### 18.2. Circuit breaker không phải permission grant

Một circuit breaker có thể dừng gọi AS khi AS đang lỗi, nhưng khi circuit open phải **trả không thể xác minh** hoặc dùng verified cached evidence còn hạn. Không có "circuit open => skip introspection, allow".

### 18.3. Retry không thay authentication

Nếu retry thứ ba vẫn timeout, kết luận vẫn là **không có bằng chứng hợp lệ**. Bounded retry, backoff và circuit breaker chỉ bảo vệ availability, không cấp thêm scope.

## 19. Response size, time budget và memory safety

Một custom HTTP client cần đối phó cả **lỗi của AS** lẫn **response bất thường** (reverse proxy trả trang HTML lớn, AS bug, compromised endpoint).

### 19.1. Giới hạn response body

Ví dụ một contract quy định body introspection tối đa **16 KiB** cho Tasks API; đây là số minh họa, không phải RFC limit. Nếu response vượt giới hạn, hủy đọc/close stream và fail closed; đừng đưa nguyên body vào log.

```text
max_response_bytes = 16384
if receivedBytes > max_response_bytes:
    close response stream
    record RESPONSE_TOO_LARGE
    fail verification
```

`HttpResponse.BodyHandlers.ofString` trong ví dụ JDK **không tự thực thi giới hạn bytes này**; cần sử dụng bounded stream/subscriber/parser tương ứng.

### 19.2. Giới hạn response JSON complexity

Không chấp nhận metadata cực kỳ sâu, collection nhiều triệu phần tử hoặc giá trị string quá dài nếu không cần. Configure parser limits và schema validation, nhất là khi AS response đi qua proxy hoặc extensible claims.

### 19.3. HTTP compression

Compressed response có thể nhỏ trên wire nhưng phình lớn sau giải nén. Nếu bật compression, giới hạn **decoded bytes** và ratio hợp lý, không chỉ `Content-Length`.

### 19.4. Thread/connection pool

Introspection synchronous trong Servlet request có thể chiếm thread cho tới khi HTTP call xong. Tăng latency AS sẽ tăng số threads/connections đang chờ, dễ gây queueing/cascading failure. Cần cân đối:

```text
Max concurrently authenticated requests
≈ incoming arrival rate * average introspection waiting time
```

Đây là Little's Law dạng gần đúng cho một stage ổn định, không phải công thức tự chọn max pool. Thực tế cần tính cache hit, request bursts, timeout, retry và load shedding.

### 19.5. Connection pool phải có giới hạn

- Max total connections/host.
- Connection acquisition timeout.
- Idle connection eviction, keep-alive policy.
- TLS session lifecycle.
- Max in-flight introspection requests.
- Metrics cho pool wait/acquisition failures.
- Không để 1000 requests cùng lúc tạo 1000 sockets khi AS chậm.

## 20. Timeout: connect, read/response, pool-acquisition và tổng deadline

| Tham số | Giải quyết | Không giải quyết |
|---|---|---|
| DNS resolution policy | Fail/latency khi resolve AS. | Không tự đảm bảo redirect/trust. |
| Connect timeout | Chờ TCP connection quá lâu. | Không đảm bảo AS trả response nhanh. |
| TLS handshake timeout/policy | Chậm/lỗi xác thực kênh TLS. | Không xác minh token metadata. |
| Pool acquisition timeout | Không chờ connection pool vô hạn. | Không thay total request budget. |
| Response/read timeout | AS chậm hoặc ngừng gửi response. | Không tự tạo retries/bulkhead. |
| Overall deadline | Giới hạn tổng thời gian validation. | Không thay authentication evidence. |
| Retry budget | Tránh storm/không kéo dài vô hạn. | Không làm token invalid thành active. |

### 20.1. Ví dụ phân bổ budget

Giả sử Tasks API muốn p99 latency request `<500 ms`. Nếu introspection riêng đã timeout ở 3 giây, yêu cầu p99 sẽ không thể đạt trong cache-miss outage. Cần dựa vào SLO thực tế để phân bổ timeout, cache và capacity.

Không sao chép số `2s/3s` vào production mà không đo AS latency, network RTT, backend latency và peak concurrency.

### 20.2. Retry sẽ cộng thêm latency

Ba lần request 2 giây mỗi lần có thể chiếm trên 6 giây chưa tính backoff. Retry cần tổng deadline, không chỉ per-attempt timeout.

### 20.3. InterruptedException/cancellation

Với synchronous `HttpClient.send`, cần xử lý `InterruptedException` bằng cách phục hồi interrupt flag ở tầng thích hợp hoặc propagate theo contract, không nuốt interrupt và tiếp tục cấp principal.

### 20.4. Connection leak

Nếu dùng streaming response handler để enforce body size, bảo đảm đóng body stream ngay cả khi parser lỗi; nếu không, connection pool có thể cạn. Test file descriptor/socket counts dưới malformed/timeout load.

## 21. HTTP redirects, DNS và egress security

### 21.1. Redirect là failure mặc định

Introspection endpoint chuyển 301/302/307/308 cần review. Với Bearer token trong body và RS credential trong header, **không tự follow redirect tới host khác**. Chỉ thay URL sau khi trusted AS configuration được kiểm lại.

### 21.2. DNS resolution và host allowlist

Chỉ kiểm `url.startsWith("https://auth.example.com")` có thể bị lừa bởi `https://auth.example.com.attacker.test`. Kiểm URI scheme/hostname chính xác và trust policy theo deployment; hệ thống egress/proxy/AS DNS cần bảo vệ khỏi SSRF/DNS rebinding theo mô hình đe dọa.

### 21.3. Certificate pinning có phải luôn bắt buộc?

Không. TLS certificate chain/hostname verification với truststore và chính sách PKI phù hợp là nền tảng. Pinning có thể giảm một số rủi ro nhưng tăng nguy cơ outage khi rotate certificate; nếu dùng pinning cần lifecycle/backup plan riêng.

### 21.4. Proxy authentication

Nếu RS gọi AS qua HTTP proxy, proxy có thể yêu cầu credential riêng; không trộn proxy credentials với AS introspection credentials. HTTPS tunnel phải xác thực đích và không làm lộ token tại proxy không được phép theo trust model.

### 21.5. Request headers không được ghi lại toàn bộ

Apm/HTTP logging interceptors, curl verbose, test recorders, reverse proxies có thể log `Authorization` và body `token`. Chỉ log method, **host alias đã allowlist**, HTTP status, latency, request ID; không log raw header/body.

## 22. Sender-constrained access token và giới hạn của HTTP introspection

Một token DPoP/mTLS-bound có thể được AS introspection trả `active=true` kèm metadata `cnf`. Nhưng RS còn phải xác minh **proof/key/certificate binding** từ request Client→RS.

### 22.1. DPoP

Trong DPoP, proof cần signature, key thumbprint binding, `htm`/`htu`, `iat`, `jti`, `ath` và nonce/replay policy theo profile. **HTTP client RS→AS introspection không tự xác minh DPoP proof** chỉ vì nó đã gửi token và đọc metadata.

### 22.2. mTLS-bound tokens

Nếu access token bound với Client certificate, RS phải có verified certificate context, đối chiếu với token binding. Nếu TLS terminate ở gateway, forwarded certificate headers chỉ được tin qua authenticated trusted hop và header sanitization.

### 22.3. Khi cần tránh Bearer token replay

Opaque token không tự chống replay chỉ vì không đọc được nội dung; bearer presenter có token vẫn có thể gọi API. Sender-constrained tokens, token TTL ngắn, AS revoke và anomaly detection cung cấp các lớp bảo vệ khác nhau.

## 23. Multi-issuer/tenant: không tạo dynamic introspection URL từ token

Một custom introspector đôi khi cần hỗ trợ hai AS:

```text
AS-A: https://auth-a.example.com/oauth2/introspect
AS-B: https://auth-b.example.com/oauth2/introspect
```

Không làm:

```text
POST /api/tasks
X-Introspection-URL: https://attacker.test/introspect
Authorization: Bearer T

RS: send T to X-Introspection-URL
```

Đây là exfiltration/SSRF.

### 23.1. Routing tin cậy

- Trusted issuer registry từ configuration/IAM.
- Tenant routing dựa trên thông tin **đã được xác thực**.
- Credentials riêng cho từng AS.
- TLS/host allowlist cho từng endpoint.
- Cache key có issuer/tenant/recipient context.
- AS metadata phản hồi theo quyền của authenticated introspection caller.
- Không gửi cùng T lần lượt tới mọi AS cho đến khi tìm được `active=true`.

### 23.2. Opaque token không có issuer rõ ràng để decode

Vì opaque token là reference/handle, RS không nên tự parse substring để đoán issuer trừ khi AS đã cung cấp format/routing contract tin cậy và đủ kiểm soát. Ưu tiên tenant/resource context từ routing đã kiểm chứng hoặc thiết kế AS tách biệt.

### 23.3. Không dùng một HTTP client Basic cho nhiều AS

Một client với Basic credentials của AS-A mà gửi sang AS-B có thể làm lộ secret và khiến caller auth sai. Phân tách HTTP clients/credentials theo trust domain.

## 24. Audit và observability của outbound HTTP call

Các thông tin có thể ghi:

| Field | Mục đích |
|---|---|
| `request_id` | Nối request Client→RS→AS. |
| `resource_server` | Biết RS instance/service nào. |
| `issuer_partition` | Định danh tin cậy của AS từ config, không raw dynamic URL. |
| `introspection_http_status` | Phân biệt AS 200/401/403/429/5xx. |
| `active_result_class` | `ACTIVE`/`INACTIVE` khi status 200 + JSON hợp lệ. |
| `duration_ms` | Latency toàn bộ outbound call. |
| `connect_timeout_count` | Sự cố network. |
| `pool_acquisition_wait_ms` | Pool exhaustion. |
| `response_size_class` | Phát hiện response quá lớn. |
| `cache_source` | HIT/MISS/STALE_REJECTED. |
| `authz_denied_reason_class` | Wrong aud/scope/object. |

Ví dụ log an toàn:

```json
{
  "event": "oauth.introspection_http_result",
  "request_id": "req-test-401",
  "resource_server": "tasks-api",
  "issuer_partition": "auth-main",
  "as_http_status": 401,
  "outcome": "CALLER_AUTH_FAILURE",
  "latency_ms": 36,
  "cache_source": "MISS"
}
```

**Không** đặt raw access token, token tail/prefix, Basic credentials, full response body, `sub`/email, full IP hoặc token fingerprint làm metric label.

### 24.1. Protected fingerprint

Nếu forensic correlation thật sự cần xác định cùng token xuất hiện ở nhiều requests, cân nhắc HMAC fingerprint với khóa riêng, retention và access control. Fingerprint vẫn có thể liên kết request/user, không phù hợp metric labels công khai.

### 24.2. HTTP wire logging

Các thư viện có thể bật request/response tracing; cần **redact both outbound body token and Authorization header**. Chỉ che header mà log `token=...` ở form body vẫn rò bearer credential.

### 24.3. Correlation ID

Có thể truyền `X-Request-ID` hoặc chuẩn trace headers tới AS theo contract, nhưng không đưa user/tenant raw PII vào trace baggage không được bảo vệ. AS cũng cần sanitize body và Basic auth logs.

## 25. Tại sao không tự cache mọi HTTP response?

Một custom HTTP client có thể được bọc cache để tránh gọi AS liên tục. Nhưng không phải mọi response đều có cùng semantics:

```text
HTTP 200 {"active":true}  -> verified positive result theo policy
HTTP 200 {"active":false} -> confirmed inactive, có thể negative-cache bounded
AS HTTP 401/403            -> RS caller auth issue, không cache như token inactive
AS HTTP 429/5xx/timeout    -> dependency failure, không cache như token inactive
HTTP 200 malformed JSON    -> protocol failure, không cache như token inactive
```

### 25.1. Positive caching

Cache verified principal/metadata với TTL không vượt remaining `exp` và revocation staleness budget. Dù cache hit, Resource Server vẫn cần kiểm audience, scope, tenant/authorization theo policy.

### 25.2. Negative caching

Chỉ cân nhắc negative cache cho **confirmed `active=false`** với bounded TTL và cardinality. Attacker có thể gửi hàng triệu token giả khác nhau để gây memory DoS nếu cache mọi negative response.

### 25.3. Cache key

Không dùng raw token. Có thể dùng protected HMAC digest của token kèm issuer/RS audience/trust context. Một cache entry do Billing introspection caller được phép xem không tự hợp lệ cho Tasks caller.

### 25.4. Expiry vs revoke

- `exp` là deadline token.
- `revoked` là token/grant bị vô hiệu trước hạn.
- RS cache có thể còn positive entry sau AS revoke commit.
- AS token store/replica cũng có lag.

Để có bảo đảm "revoke có hiệu lực sau tối đa X giây", phải đo **end-to-end revoke propagation SLO**, không chỉ `/revoke` trả HTTP 200.

## 26. Revocation propagation: HTTP client không thể tự bảo đảm ngay lập tức

Một token đang active có thể bị AS thu hồi sau khi RS đã cache kết quả introspection.

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Security Admin
    participant AS as Authorization Server
    participant RS as Resource Server
    participant Cache as RS Verified Cache
    Admin->>AS: Revoke access token T
    AS->>AS: Commit revoked state
    AS-->>Admin: Revoke processed
    Note over Cache: Có thể còn cache active=true
    RS->>Cache: Lookup T
    Cache-->>RS: Cached active=true (TTL còn)
    Note over RS: Có thể còn chấp nhận theo budget cache
    AS-->>Cache: Invalidation/version event, nếu có
    RS->>Cache: Lookup T sau invalidation
    Cache-->>RS: Miss/tombstone
    RS->>AS: POST introspect(T)
    AS-->>RS: active=false
    Note over RS: Từ chối token
```

### 26.1. Không đánh đồng revoke commit và RS denial

HTTP client đúng có thể hỏi AS ngay, nhưng **RS positive cache**, **AS internal cache**, **database replica lag** và event propagation đều ảnh hưởng lúc mọi RS bắt đầu từ chối T.

### 26.2. Một ví dụ về revocation SLO

Nếu sản phẩm yêu cầu "token bị thu hồi phải bị mọi RS chặn trong 5 giây", đây là **yêu cầu giả định của hệ thống**, không phải mặc định RFC 7662. Cần đo từ **AS authoritative revoke commit** đến **RS cuối cùng ngừng chấp nhận token**, kể cả các region.

### 26.3. Stale-write race

```text
T0: RS-A bắt đầu introspection T trên AS replica (active=true).
T1: AS commit revoke(T), version=12.
T2: Event invalidation xóa cache(T).
T3: AS response cũ active=true/version=11 về RS-A.
T4: RS-A ghi active=true cũ vào cache nếu không có fencing.
```

Giải pháp có thể cần token/grant version, epoch, tombstone, compare-and-swap hoặc kênh authoritative phù hợp. Không tự cho rằng `DEL Redis key` là đủ.

### 26.4. Khi AS outage đúng lúc revoke

Nếu RS cache `active=true` vẫn còn hạn theo policy, RS **có thể** tiếp tục chấp nhận token trong budget cho phép; nhưng action cực kỳ nhạy cảm có thể cần on-demand fresh verification. Mức đánh đổi này phải được threat-model, không tự quyết bằng một dòng YAML `allow-stale=true`.

## 27. Cache stampede và single-flight introspection

Một token T có thể được trình trong hàng trăm requests đồng thời. Nếu RS cache vừa hết hạn, 500 threads có thể cùng gọi AS:

```text
500 simultaneous API requests for T
  -> 500 cache misses
  -> 500 outbound HTTP POST /introspect
  -> AS connection pool exhaustion
  -> more timeouts/retries
  -> cascading failure
```

### 27.1. Single-flight/coalescing

Có thể giới hạn một introspection đang chạy cho mỗi **trusted token cache key**, để những request khác chờ kết quả theo deadline.

### 27.2. Đừng chia sẻ kết quả qua trust domain

Nếu Tasks/Billing introspection caller có metadata view khác nhau, single-flight key cũng cần recipient/issuer context. Không dùng `rawToken` duy nhất làm global key rồi trả metadata của Billing cho Tasks.

### 27.3. Bounded waiter count

Một token hot quá mức vẫn có thể bị lạm dụng làm nhiều requests chờ cùng Future. Giới hạn in-flight/queue/waiters, timeouts và rate limits. Không cho một Client làm cạn thread pool của toàn bộ RS.

### 27.4. Đọc kết quả sau cancellation

Nếu request đến từ Client đã disconnect, không mặc định response AS vẫn cần được đưa vào cache; tùy policy có thể hoàn tất shared-flight, nhưng phải tránh race và stale writes khi revoke.

### 27.5. Negative cache chống token enumeration DoS

Nếu attacker gửi 100.000 token strings khác nhau, single-flight cho **cùng token** không giúp nhiều. Cần global per-client/IP/risk rate limit và cache admission policy; tuyệt đối không in token strings vào logs.

## 28. Retry matrix cho HTTP introspection

| Tình huống | Có retry ngay không? | Lý do |
|---|---|---|
| HTTP 200 `active=false` | **Không**. | Kết quả token-state đã được AS trả đúng. |
| HTTP 200 `active=true`, metadata đủ | **Không**. | Đã có result, chuyển sang authorization. |
| AS HTTP 400 malformed form | **Không tự retry giống cũ**. | Sửa encoder/request contract. |
| AS HTTP 401/403 caller auth | **Không lặp vô hạn**. | Credentials/permissions có thể sai, cần rotation/ops. |
| AS HTTP 429 | Có thể retry **có giới hạn** nếu budget/`Retry-After` phù hợp. | AS đang throttle, retry ngay có thể làm nặng hơn. |
| AS HTTP 500/502/503 | Có thể retry ngắn, có backoff/circuit breaker. | Transient dependency failure, nhưng phải tuân deadline. |
| Connect timeout | Có thể thử lại có giới hạn nếu trusted endpoint và policy cho phép. | Không có token-state result, tránh retry storm. |
| Read timeout | Cần cân nhắc idempotency/side effects của introspection implementation. | Không tự mặc định không có side effects ở AS. |
| TLS certificate/hostname mismatch | **Không retry với TLS disabled**. | Trust issue không được giải bằng bỏ xác minh. |
| JSON malformed/schema mismatch | **Không lặp vô hạn**. | Có thể là bug/protocol error; cần điều tra. |
| Wrong audience/issuer | **Không**. | Resource policy từ chối, retry không tạo đúng audience. |
| Token expired/revoked | **Không**. | Client cần refresh/reauthorize theo grant, không request loop. |

### 28.1. Introspection là read-like operation nhưng vẫn có cost

Protocol request không nhằm thay đổi token state, nhưng AS có thể log/audit/rate-limit mỗi lần gọi. Retry vô hạn vẫn có side effects vận hành và có thể làm AS bị quá tải.

### 28.2. Backoff và jitter

Khi nhiều RS đồng thời gặp AS lỗi, fixed retry interval gây **thundering herd**. Dùng exponential backoff có jitter và total time budget, giới hạn concurrent retries.

### 28.3. Không retry tới "AS khác trả active=true"

Nếu token thuộc AS-A, gửi token cho AS-B để thử xem ai công nhận không phải HA hợp lệ và có thể rò bearer token. Failover chỉ nằm giữa **trusted endpoints của cùng issuer/auth domain** có contract và credentials tương ứng.

## 29. Rate limit và `Retry-After` ở introspection endpoint

AS có thể bảo vệ endpoint bằng rate limiting theo RS Client identity.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"error":"slow_down"}
```

Đoạn này là **ví dụ HTTP vendor/profile**, không phải một response body bắt buộc của RFC 7662. `Retry-After` có thể là số giây hoặc HTTP date theo HTTP semantics.

### 29.1. RS phải làm gì?

- Không xem HTTP 429 là confirmed `active=false`.
- Không trả authenticated principal trên cache miss.
- Throttle new introspection calls theo budget.
- Dùng verified cache nếu còn valid/đúng policy.
- Nếu không xác minh được, fail closed.
- Ghi metric AS throttling và alert capacity/dependency.

### 29.2. Client không nên phản ứng bằng refresh storm

Nếu RS trả 503 vì AS throttling, OAuth Client không nên ngay lập tức refresh token hàng chục lần. Với endpoint token, AS cũng có thể áp rate limit, gây cascade.

### 29.3. Cân đối preload/cache

Không pre-introspect hàng triệu tokens chưa được trình chỉ để "warm cache" khi AS đang throttle. Cache policy phải tôn trọng privacy/retention và không tạo lưu lượng nền không cần thiết.

## 30. Pool isolation và bulkhead

Một Java application có thể gọi nhiều dependencies: introspection AS, tasks database, payment service, analytics. Nên **tách tài nguyên** có thể gây cascade.

### 30.1. HTTP client riêng cho introspection

- Endpoint và Client authentication giới hạn trong một trusted domain.
- Connection pool và timeout riêng.
- Circuit breaker/bulkhead riêng.
- Metrics latency/outcome riêng.
- Secret rotate/redeploy độc lập.

### 30.2. Không để introspection làm cạn API thread pool

Khi AS chậm, đồng thời nhiều requests chưa auth có thể chiếm servlet threads. Biện pháp: request admission, rate limiting, bounded HTTP client pool, bulkhead và cache ngắn có kiểm soát.

### 30.3. Không dùng shared Basic auth interceptor

Nếu một HTTP client mặc định gắn Basic credentials cho **mọi outbound call**, một request gọi URL bất kỳ có thể làm rò RS Client secret. Dùng qualified clients với base URI/allowlist rõ.

### 30.4. ThreadLocal và security context

Trong Servlet stack, Spring Security quản lý security context theo request. Nếu custom introspector chạy trong executor riêng, không tự sao chép `SecurityContextHolder` rồi cho rằng đã có authenticated identity trước khi token được xác minh. Tách transport correlation context khỏi authorization context.

## 31. Lấy lỗi ở Spring từ đâu?

Một custom HTTP client có nhiều loại exception:

- HTTP 4xx/5xx response có status code.
- Network/DNS/connect exceptions.
- SSL/TLS handshake/trust exceptions.
- Request timeout/cancellation.
- JSON parsing/response schema exceptions.
- Domain validation exceptions sau khi parse `active=true`.

### 31.1. Không bắt `Exception` rồi gộp hết thành "invalid token"

```java
// PHẢN VÍ DỤ
try {
    return introspect(token);
} catch (Exception ex) {
    throw new BadOpaqueTokenException("Token revoked");
}
```

Trường hợp AS hết hạn certificate hoặc Client secret sai sẽ bị ghi sai là token revoked. Điều này làm sự cố khó phát hiện và có thể khiến Client cố refresh/login lại vô ích.

### 31.2. Không bắt rồi return principal giả

```java
// PHẢN VÍ DỤ NGHIÊM TRỌNG
catch (Exception ex) {
    return authenticatedPrincipal("guest", "SCOPE_tasks:read");
}
```

Đây là **fail-open**.

### 31.3. Classification nên được dựa trên typed outcomes

Ở transport layer có thể giữ các lớp **kết quả nội bộ**:

```text
ACTIVE_VERIFIED
INACTIVE_CONFIRMED
CALLER_AUTH_ERROR
MALFORMED_INTROSPECTION_REQUEST
THROTTLED
DEPENDENCY_5XX
CONNECT_TIMEOUT
RESPONSE_TIMEOUT
TLS_TRUST_ERROR
BAD_RESPONSE_SCHEMA
OVERSIZED_RESPONSE
WRONG_AUDIENCE
WRONG_ISSUER
EXPIRED_OR_WRONG_TYPE
```

Đây không phải exact Spring exception names; đó là taxonomy **tự định nghĩa cho telemetry và safe error mapping**.

### 31.4. Spring Security exception names có thể khác theo version

Có thể gặp `BadOpaqueTokenException`, `OAuth2IntrospectionException`, `OAuth2AuthenticationException` hoặc HTTP client exception. **Đừng viết handler production dựa vào chuỗi message** hoặc giả định một class luôn được throw cho mọi lỗi; test trên version khóa.

## 32. Mapping outbound failure sang API response

| HTTP client outcome | RS authentication state | Response tới Client thường hợp lý |
|---|---|---|
| `active=false`. | Unauthenticated/invalid token. | **401** Bearer `invalid_token`. |
| Missing Bearer trên protected endpoint. | Không có credential. | **401**, có thể `WWW-Authenticate: Bearer`. |
| Bearer transport malformed. | Request/credential không hợp lệ. | **400 `invalid_request`** hoặc behavior theo resolver/contract. |
| `active=true`, scope thiếu. | Authenticated nhưng forbidden. | **403 `insufficient_scope`**. |
| `active=true`, object policy deny. | Authenticated nhưng forbidden. | **403** hoặc safe 404 theo domain. |
| AS HTTP 401/403 cho RS. | Không thể xác minh do caller config/permission. | Fail closed; có thể map **503** theo contract. |
| AS 429/5xx/timeout/TLS. | Không thể xác minh. | Fail closed; có thể map **503** theo contract. |
| AS HTTP 200 JSON malformed. | Không thể xác minh theo protocol. | Fail closed; lỗi dependency/protocol theo contract. |
| Wrong audience/issuer/token type. | Token không được RS chấp nhận. | Thường **401 invalid_token**, theo policy. |

**Không có bảo đảm rằng Spring Security mặc định tự chuyển mọi HTTP 5xx của AS thành HTTP 503 của RS**. Nếu muốn phân biệt invalid token với dependency outage ở phía Client, cần custom exception handling/failure mapping phù hợp Spring version và test integration.

### 32.1. Bearer challenge không được leak nội bộ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Không thêm `error_description` chứa full URL AS, Client secret, user email hay thời điểm revoke chi tiết.

### 32.2. Public response và protected audit khác nhau

Client chỉ cần biết request chưa được chấp nhận và cách phục hồi an toàn. Operator/SRE mới cần AS status, transport category, latency và config version. AS security team mới có quyền tra sâu token/grant audit.

## 33. Kiểm thử HTTP request bằng `MockRestServiceServer`

Với `RestTemplate`, Spring Test có `MockRestServiceServer` cho phép **kiểm request outbound ở tầng HTTP client abstraction** mà không mở socket thật.

Ví dụ test theo cấu trúc Spring Security 6.x có `NimbusOpaqueTokenIntrospector(String, RestOperations)`:

```java
package example.tasks.security;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class IntrospectionHttpClientTest {

    @Test
    void inactiveResponseRejectsToken() {
        String endpoint =
            "https://auth.example.test/oauth2/introspect";

        RestTemplate restTemplate = new RestTemplate();
        MockRestServiceServer server =
            MockRestServiceServer.createServer(restTemplate);

        server.expect(requestTo(endpoint))
            .andExpect(method(HttpMethod.POST))
            .andRespond(withSuccess(
                "{\"active\":false}",
                MediaType.APPLICATION_JSON
            ));

        var introspector = new NimbusOpaqueTokenIntrospector(
            endpoint, restTemplate
        );

        assertThrows(
            BadOpaqueTokenException.class,
            () -> introspector.introspect("synthetic-token")
        );

        server.verify();
    }
}
```

**Giới hạn:** Test này chỉ kiểm protocol parser và request method của delegate với một fake HTTP response. Nó **không kiểm AS Client Basic authentication**, vì `restTemplate` minh họa chưa gắn credentials. Trong application thật, cần test Basic/mTLS theo AS profile và TLS/network integration riêng.

### 33.1. Test form-encoded body

Có thể bổ sung assertion tại test server cho:

```text
Content-Type: application/x-www-form-urlencoded
Form field token == exact original token
Optional token_type_hint == access_token
```

Test với tokens chứa `+`, `/`, `=`, `&` để phát hiện sai encoding. **Không in raw production tokens trong assertion failures**; dùng synthetic string.

### 33.2. Test Basic auth

Mock AS nên kiểm RS Client ID/secret test-only; dùng request matcher cho `Authorization` header theo cấu hình client, không log full header. Test credentials có special characters để bảo đảm tuân RFC 6749 encoding.

### 33.3. Test không follow redirect

Mock AS trả HTTP 302/307 với `Location: https://attacker.test/introspect`. Xác minh transport **không gửi token/Basic credential** sang host khác và request bị fail closed.

### 33.4. Test size limit

Fake AS trả JSON response lớn hơn cap. Introspection phải reject/close stream, không cố parse cả body, không ghi body vào log.

## 34. Test integration trên TCP thực bằng fake AS

`MockRestServiceServer` phù hợp để test `RestTemplate` internals, nhưng không chứng minh DNS/TCP/TLS, connection pool, redirects và proxies ngoài đời.

Dùng fake HTTP server cục bộ (ví dụ WireMock, MockWebServer hoặc tương đương), chạy RS với endpoint test-only:

```text
Resource Server
    spring.security.oauth2.resourceserver.opaquetoken.introspection-uri
        = https://trusted-local-mock-as.test/introspect
        (or controlled localhost HTTP in test-only environment)

Fake AS
    checks POST + form token + authorized RS credentials
    returns planned status/body/latency
```

**Test-only localhost HTTP** có thể dùng khi không có credentials/token thật, nhưng production configuration phải dùng HTTPS/trusted TLS. Không đem bypass TLS verification từ test vào production.

### 34.1. Kiểm request thực có đi qua filter không

Gửi:

```http
GET /api/tasks/me HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_TEST_TOKEN
```

Xác minh:

- SecurityFilterChain match route.
- Bearer token filter tìm token.
- RS gửi POST tới đúng introspection URL.
- Fake AS nhận đúng Client authentication + form token.
- RS parse `active` và metadata đúng.
- Controller chỉ chạy khi token và authorization đều đạt.

### 34.2. `spring-security-test.opaqueToken()` khác raw Bearer HTTP test

`opaqueToken()` MockMvc request postprocessor tạo **simulated authenticated principal**, giúp kiểm scope/request authorization. Nó **không bảo đảm custom HTTP client đã gọi AS thật**. Để kiểm HTTP call phải dùng raw `Authorization: Bearer T` cùng mock AS hoặc HTTP transport test.

### 34.3. Kiểm startup configuration

Một custom `OpaqueTokenIntrospector` bean có thể thay default auto-configuration. Test Spring context đã inject đúng bean/URI/client credentials/call timeout, không chỉ `application.yml` có chữ `introspection-uri`.

### 34.4. TLS/mTLS test

Với production AS yêu cầu TLS/mTLS, integration test cần kiểm certificate chain/hostname trust và Client certificate binding. Một mock server plaintext không thể chứng minh production handshake an toàn.

## 35. Bộ test HTTP status cho fake AS

```text
A. 200 {"active":true, "aud":"Tasks", "scope":"tasks:read"}
B. 200 {"active":false}
C. 200 {"active":"true"}
D. 200 {} / null / array
E. 200 HTML (Content-Type:text/html)
F. 200 JSON body exceeding size cap
G. 400 malformed request
H. 401 invalid RS client credentials
I. 403 RS not authorized to introspect
J. 404 incorrect endpoint
K. 405 wrong HTTP method
L. 429 Retry-After: 2
M. 500 / 502 / 503
N. TCP connection refused
O. TLS certificate invalid/hostname mismatch
P. Connect/read/request timeout
Q. 302 Location: attacker host
R. 200 active=true, audience Billing
S. 200 active=true, token expired
T. 200 active=true, scope missing
U. 200 active=true, enough scope, wrong tenant/object
```

**Kỳ vọng:** A có thể permit sau đầy đủ policy; B invalid token; C–Q fail closed theo nhóm; R/S bị RS validation từ chối; T/U bị authorization/domain policy từ chối. Không viết `if status == 200 -> allow`.

## 36. Ma trận 64 kiểm thử cho Custom Introspector HTTP client

| # | Nhóm | Tình huống | Kết quả cần kiểm |
|---|---|---|---|
| 1 | Transport | RS gửi **POST** đến đúng trusted introspection URI. | Đúng URL và method. |
| 2 | Transport | Form body có `token` exact value. | AS nhận nguyên token, không bị đổi. |
| 3 | Transport | Token chứa `+`. | Encode thành `%2B`, AS decode đúng. |
| 4 | Transport | Token chứa `/` hoặc `=`. | Form encoding/decoding chính xác. |
| 5 | Transport | Token chứa `&`. | Không bị tách thành form field khác. |
| 6 | Transport | Optional `token_type_hint` vắng. | AS vẫn xử lý theo contract. |
| 7 | Transport | `token_type_hint` được gửi. | Không coi hint là bằng chứng type. |
| 8 | Transport | `Content-Type` sai. | Test fail hoặc AS rejects safely. |
| 9 | Transport | Client token ở URL query. | RS không dùng đường rò credential. |
| 10 | Transport | URI introspection do request header đưa vào. | Không cho attacker chọn AS host. |
| 11 | Transport | URI có hostname prefix giả. | Exact trusted-host validation reject. |
| 12 | Transport | HTTP scheme trong production. | Startup/config validation reject. |
| 13 | Transport | 302 sang attacker host. | Không follow hoặc gửi token/secret. |
| 14 | Transport | 307 redirect giữ POST/body. | Không follow redirect mặc định. |
| 15 | Client auth | Basic credentials cho RS đúng. | AS nhận và cho introspect. |
| 16 | Client auth | Client ID có `+`. | OAuth Basic encoding đúng contract. |
| 17 | Client auth | Secret có `:`/`&`. | AS kiểm đúng credentials. |
| 18 | Client auth | AS yêu cầu mTLS, RS chỉ gửi Basic. | Fail closed; config/profile test phát hiện. |
| 19 | Client auth | AS trả HTTP 401. | Caller auth error, không coi token inactive. |
| 20 | Client auth | AS trả HTTP 403. | Caller permission error, fail closed. |
| 21 | Client auth | Secret rotate giữa rollout. | Không fail open, alert/rollout đúng. |
| 22 | AS response | HTTP 200, `active=true` Boolean. | Qua parsing; tiếp tục policy. |
| 23 | AS response | HTTP 200, `active=false` Boolean. | Reject token, không principal. |
| 24 | AS response | `active="true"` string. | Reject malformed response. |
| 25 | AS response | Thiếu `active`. | Không default true. |
| 26 | AS response | `active=null`. | Reject protocol/schema. |
| 27 | AS response | JSON array thay object. | Reject schema. |
| 28 | AS response | HTML body/invalid content-type. | Reject, không login redirect. |
| 29 | AS response | Empty response body. | Reject protocol failure. |
| 30 | AS response | Body vượt `max-response-bytes`. | Abort/close, không memory DoS. |
| 31 | AS response | JSON quá sâu/trường metadata cực lớn. | Parser limits và schema checks. |
| 32 | AS response | AS HTTP 400. | Transport/protocol failure; fail closed. |
| 33 | AS response | AS HTTP 404/405. | Sai URI/method, fail closed. |
| 34 | Dependency | AS HTTP 429. | Throttled, không negative-cache inactive. |
| 35 | Dependency | AS HTTP 500/502/503. | Fail closed, bounded retry. |
| 36 | Dependency | DNS failure. | Fail closed, alert network. |
| 37 | Dependency | TCP connect timeout. | Bounded wait, no principal. |
| 38 | Dependency | Read/response timeout. | Bounded wait, no stale permit. |
| 39 | Dependency | TLS cert expired. | Fail closed, không trust-all. |
| 40 | Dependency | TLS hostname mismatch. | Fail closed, không disable hostname verify. |
| 41 | Dependency | Connection pool exhausted. | Bounded queue/wait and deny or 503. |
| 42 | Dependency | 500 concurrent cache misses. | Single-flight/bulkhead chịu tải. |
| 43 | Dependency | Circuit open. | Không tự tạo authenticated principal. |
| 44 | Dependency | Retry vượt deadline. | Requests kết thúc có kiểm soát. |
| 45 | Dependency | Retry đối với `active=false`. | Không retry. |
| 46 | Trust | Token `active=true` aud Billing tại Tasks. | Reject wrong audience. |
| 47 | Trust | Audience có URL prefix `.attacker.test`. | Exact match reject. |
| 48 | Trust | Metadata `aud` thiếu theo contract. | Reject hoặc verified binding tương đương. |
| 49 | Trust | Issuer không trusted. | Reject. |
| 50 | Trust | Refresh token bị trình như access token. | Reject token type. |
| 51 | Trust | Token hết hạn nhưng `active=true` cũ trong cache. | Reject expiration. |
| 52 | Trust | DPoP-bound token thiếu proof. | RS không chấp nhận. |
| 53 | Trust | mTLS-bound token thiếu cert binding. | RS không chấp nhận. |
| 54 | Trust | Scope thiếu `tasks:delete`. | 403 trên DELETE. |
| 55 | Trust | Scope đúng, object thuộc tenant khác. | Domain deny 403/safe 404. |
| 56 | Cache | HTTP 200 active false được negative-cache bounded. | Không permit, TTL/size đúng. |
| 57 | Cache | AS timeout bị cache như inactive. | Test fail; sửa classification. |
| 58 | Cache | Positive TTL vượt `exp`. | Test fail; không kéo dài token. |
| 59 | Cache | Positive TTL vượt revoke SLO. | Test đo propagation fail. |
| 60 | Cache | Stale write sau AS revoke invalidation. | Version/tombstone/fencing ngăn. |
| 61 | Privacy | HTTP logs có outbound form `token=...`. | Redaction test chặn leak. |
| 62 | Privacy | HTTP logs có `Authorization: Basic ...`. | Redaction test chặn secret. |
| 63 | Test | MockMvc `opaqueToken()` pass nhưng HTTP client sai. | Raw Bearer + mock AS integration bắt lỗi. |
| 64 | E2E | Issue → introspect active → revoke → RS deny đa vùng. | Đo end-to-end revocation SLO. |

### 36.1. Kiểm từng tầng, không chỉ mã HTTP

Một integration test nên xác minh:

- **AS request count** (0 nếu không có Bearer, 1 nếu cache miss và không retry).
- HTTP method/URI và **form encoding**.
- RS authentication với AS.
- Response type/body strict validation.
- Token principal/authorities được tạo hay không.
- Route + domain object authorization.
- Latency budget, retries, circuit breaker.
- Không token/Client secret ở logs/traces.
- Revoke consistency sau cache invalidation.

### 36.2. Không dùng live token trong unit tests

Dùng `synthetic-token-T` cùng mock AS do test kiểm soát. Không đưa production tokens/RS secret vào assertion error, snapshot tests hay CI logs.

## 37. Case study A — Token có dấu `+` bị form encoding sai

### 37.1. Bối cảnh

AS phát opaque token có `+`. Developer tự xây form bằng `"token=" + rawToken`.

### 37.2. Hiện tượng

AS nhận chuỗi token với dấu cách thay cho `+` và trả `active=false`. Dashboard báo token revoked dù token thật đang active.

### 37.3. Nguyên nhân

`application/x-www-form-urlencoded` giải mã `+` thành khoảng trắng. Body chưa được escape.

### 37.4. Sửa

Dùng `URLEncoder.encode(rawToken, UTF_8)` hoặc Spring form converter đúng, không normalize token. Test `+`, `&`, `=`, `/`, Unicode nếu AS contract cho phép.

### 37.5. Bài học

**Lỗi HTTP encoding có thể trông giống token invalid.** Đừng điều tra AS revocation trước khi kiểm wire contract.

## 38. Case study B — Redirect làm lộ Bearer token và RS secret

### 38.1. Bối cảnh

AS vừa đổi URL. Proxy trả 307 Location sang host chưa được phê duyệt. HTTP client cấu hình tự follow redirect cùng form body và Authorization header.

### 38.2. Tác động

Raw token trong form body và RS Basic credentials **có nguy cơ bị chuyển sang host không tin cậy** nếu client có hành vi forward chúng qua redirect.

### 38.3. Sửa

Không auto-follow redirect trên introspection. Dùng trusted endpoint allowlist, chặn network egress ngoài domain, review TLS/hostname và rotate credentials nếu có bằng chứng đã lộ.

### 38.4. Bài học

**HTTP redirect là thay đổi trust boundary**, không chỉ một response 3xx bình thường.

## 39. Case study C — AS đổi secret, mọi token bị xem là invalid

### 39.1. Bối cảnh

AS rotate RS introspection Client secret. Các pods RS chưa reload/rollout secret mới.

### 39.2. Hiện tượng

`POST /introspect` nhận HTTP 401 cho mọi request. RS có thể trả 401/500/503 tùy handler. Khách hàng tưởng access token hết hạn đồng loạt.

### 39.3. Root cause

**RS caller-authentication failure** với AS, khác hoàn toàn `HTTP 200 {"active":false}`.

### 39.4. Sửa

- Kiểm secret manager, deployment revision và AS Client registration.
- Không cho qua protected API.
- Phân biệt AS 401 từ RS 401 trong metrics.
- Run synthetic smoke test sau secret rotation.
- Không log old/new secret.

## 40. Case study D — AS timeout, retry storm cạn Servlet threads

### 40.1. Bối cảnh

AS có p99 latency tăng đột ngột. Mỗi protected API request gọi introspection 3 lần, không có deadline chung.

### 40.2. Tác động

RS mở nhiều HTTP connections, Servlet threads bị chặn, queue tăng, AS bị tải nặng thêm và Clients liên tục retry.

### 40.3. Sửa

Timeout đúng budget, bounded retry/backoff, connection pool, circuit breaker, bulkhead, rate limit, single-flight/caching verified ngắn. Trên cache miss khi AS không thể xác minh, **fail closed**.

### 40.4. Bài học

HTTP client resilience phải được thiết kế như **admission control**, không phải thêm retries không giới hạn.

## 41. Case study E — Token revoked nhưng RS cache còn `active=true`

### 41.1. Bối cảnh

AS commit revoke lúc 10:00:05. RS có cache positive TTL 30 giây, trong khi security SLO yêu cầu reject trong 5 giây.

### 41.2. Tác động

Access token bị đánh cắp có thể tiếp tục dùng sau revoke commit đến khi TTL hết hoặc invalidation đến.

### 41.3. Sửa

Bounded TTL phù hợp SLO, event invalidation có version/tombstone, AS authoritative consistency, per-region e2e tests. Với action nhạy cảm có thể yêu cầu fresh introspection.

### 41.4. Bài học

**HTTP call đúng không bù được cache staleness sai chính sách.**

## 42. Case study F — Multi-tenant endpoint bị client điều khiển

### 42.1. Bối cảnh

RS triển khai multi-AS và nhận `X-Tenant` từ Client để chọn introspection URI trong một mapping không được xác minh.

### 42.2. Nguy cơ

Attacker điều khiển tenant/URI hoặc đưa token vào trust domain khác, gây credential exfiltration hoặc cross-tenant principal confusion.

### 42.3. Sửa

Trusted AS registry, tenant context binding được xác thực, Client credentials riêng, exact issuer/audience verification và cache partition. Không dùng raw request header để quyết định host.

## 43. Runbook khi custom introspector HTTP call thất bại

### Bước 1 — Phân biệt failure source

Xác định API response đến từ **edge/WAF**, **Spring Security**, hay business controller. Ghi request ID, route template, status class và vùng triển khai, không ghi token.

### Bước 2 — Kiểm Spring chain có thực sự gọi introspector

Nếu request không có Bearer hoặc route `permitAll`/không match chain, AS có thể không được gọi. Đừng debug HTTP client khi no-token path chưa hề đến nó.

### Bước 3 — Kiểm trusted endpoint

Xem effective introspection URI từ cấu hình trusted, profile/env overrides, TLS host và certificate chain. Không dùng URL từ Client để thử lại.

### Bước 4 — Kiểm outbound request schema

AS có nhận `POST`, form encoded token, `Content-Type` đúng và Client authentication hợp lệ không? Test với synthetic token và sanitized logs.

### Bước 5 — Phân loại HTTP result

```text
HTTP 200 active=true  -> kiểm audience/scope/expiry tiếp
HTTP 200 active=false -> token không được AS xác nhận active
AS HTTP 401/403        -> RS Client credential/permission error
AS 429                 -> throttling
AS HTTP 5xx            -> dependency error
TLS/timeout/connection -> transport failure
JSON malformed         -> protocol failure
```

### Bước 6 — Kiểm timeouts/pool/circuit breaker

Quan sát p95/p99 latency, số in-flight, connection pool wait, retry rate và circuit state. Phân biệt connect timeout với read timeout và timeout tổng.

### Bước 7 — Kiểm response parsing/metadata

Nếu AS HTTP 200 nhưng RS reject, kiểm `active` Boolean, response types, exact audience, issuer/trust, type/expiration và authority mapping. Đừng bật parser lỏng để cho qua JSON sai kiểu.

### Bước 8 — Kiểm positive/negative cache

Xác định cache hit/miss/entry age, issuer/recipient partition, TTL, `exp` và revocation consistency. Không negative-cache AS outage thành inactive.

### Bước 9 — Khôi phục an toàn

Sửa Client secret/URL/network/TLS/AS capacity hoặc rollback có kiểm soát. **Không tắt certificate validation, đổi `anyRequest().permitAll()` hay tự cấp principal**.

### Bước 10 — Smoke test sau khôi phục

Dùng synthetic token active, inactive, wrong audience, missing scope, AS timeout, revoked token. Assert no controller side effects cho failures và đúng HTTP challenge/mapping.

### Bước 11 — Đánh giá thông tin đã lộ

Nếu logs/APM có body `token=...`, Authorization Basic header hoặc redirect tới host sai, xử lý theo incident policy: restrict access, rotate/revoke credentials, kiểm audit/retention và thông báo chủ sở hữu theo quyền.

### Bước 12 — Postmortem

Ghi root cause thuộc **HTTP transport**, **caller auth**, **AS state**, **resource policy**, **cache**, hay **domain authorization**. Bổ sung regression test và ownership cho từng control.

## 44. Checklist code review cho custom HTTP introspection client

1. RS gọi **POST** đúng endpoint RFC 7662, không dùng URL query?
2. Token được encode bằng form encoding, không concatenate raw value?
3. `Content-Type` được đặt đúng?
4. `token_type_hint` có được xem chỉ là hint, không là proof type?
5. RS Client authentication theo AS profile chính xác?
6. Basic credentials special chars được encode/test theo RFC 6749?
7. URI là trusted HTTPS endpoint, không lấy từ request?
8. HTTP client có chặn redirects ngoài trust boundary?
9. TLS certificate/hostname verification có được giữ bật?
10. Nếu có mTLS/private_key_jwt, credentials/cert lifecycle đúng?
11. Connection pool có bounded size và acquisition timeout?
12. Có connect, response và total time budget?
13. Có giới hạn response bytes/JSON complexity?
14. Có bounded retries, jitter/backoff và circuit/bulkhead policy?
15. AS 429/5xx/timeout có được phân loại khác `active=false`?
16. AS HTTP 401/403 cho RS được xem là caller-auth issue?
17. HTTP 200 `active` có parse Boolean strict?
18. `active=false` có không tạo authenticated principal?
19. Metadata `aud`/`iss`/`exp`/`token_type` được kiểm theo contract?
20. `scope` có map exact `SCOPE_` authorities và object policy?
21. AS outage/cache miss có fail closed?
22. Positive cache TTL không vượt `exp` và revocation SLO?
23. Negative cache chỉ giữ confirmed inactive với bounded cardinality?
24. Cache/flight keys có issuer/recipient/tenant namespace an toàn?
25. Có xử lý stale write sau revoke invalidation?
26. Không log Bearer token ở request body hay Basic credential ở header?
27. Không lộ token metadata/PII trong error response?
28. Có unit test form encoding/client auth/status parsing?
29. Có integration test raw Bearer → RS → mock AS?
30. Có TLS/redirect/timeout/429/connection pool tests?
31. Có e2e revoke propagation tests trên nhiều RS nodes?
32. Có dependency-version review cho constructor/RestTemplateBuilder API?
33. Khi thay implementation có giữ exact trust/security contract?
34. Có runbook/synthetic probes và owner on-call rõ ràng?

## 45. Những sai lầm hay gặp

| Sai lầm | Vì sao sai |
|---|---|
| “Opaque token phải được giải mã như JWT để kiểm.” | Opaque token là reference; introspection qua AS có thẩm quyền. |
| “HTTP 200 là token hợp lệ.” | HTTP 200 có thể chứa `active=false`. |
| “AS HTTP 401 chứng minh token bị revoke.” | Có thể Client credential của RS sai. |
| “`active=true` cho mọi API.” | Còn issuer, audience, type, expiry, scope và object rights. |
| “URL introspection lấy từ token header cũng ổn.” | Gây SSRF và token exfiltration. |
| “Chỉ Base64 Client ID:secret thô luôn chuẩn OAuth Basic.” | RFC 6749 yêu cầu form encoding components trước Basic; test special chars. |
| “Ghép `"token=" + rawToken` là an toàn.” | Các ký tự `+`/`&`/`=` có thể hỏng form encoding. |
| “Gửi raw token trong query để debug dễ.” | URL dễ leak vào logs/history/analytics. |
| “Tắt TLS verify để AS chạy.” | Phá trust boundary và có nguy cơ lộ token/secret. |
| “Tự follow 307 vẫn an toàn vì method không đổi.” | Body token và credentials có thể bị gửi tới host khác. |
| “Chỉ đặt timeout trong YAML custom là đủ.” | Phải bind và áp vào HTTP client cụ thể. |
| “`RestTemplateBuilder.basicAuthentication` tự hỗ trợ mọi OAuth Basic profile.” | Kiểm encoding và AS auth method, đặc biệt special chars/mTLS. |
| “Có timeout là không thể hết threads.” | Retry/pool/queue còn có thể quá tải. |
| “Retry càng nhiều càng tốt.” | Gây retry storm và latency vượt deadline. |
| “429 tức token inactive.” | 429 là throttling/dependency, không có token state result. |
| “Cache mọi non-200 như `active=false`.” | Outage/caller auth error không phải confirmed inactive. |
| “Positive cache sống bao lâu cũng được.” | Không được vượt `exp` và revocation SLO. |
| “Chỉ xóa cache key là revoke tức thì.” | In-flight stale write/replica lag có thể hồi sinh state. |
| “Spring có sẵn cache introspection tối ưu.” | Không giả định nếu chưa build/deploy/test cache. |
| “`opaqueToken()` MockMvc helper kiểm network call.” | Helper tạo simulated principal; cần HTTP mock AS integration. |
| “Custom parser có thể nhận `active="true"`.” | Không đúng Boolean schema và dễ thành fail open. |
| “HTTP client có thể dùng singleton Basic cho mọi URL.” | Rò RS secret khi gọi host khác. |
| “Đã introspect thì DPoP/mTLS proof tự verified.” | Sender-bound proof là kiểm tra riêng tại RS. |
| “Client secret rotate tự reload từ env/file.” | Cần xác định refresh/restart/rollout thực tế. |
| “Logs chỉ chứa opaque token nên không nhạy cảm.” | Raw opaque bearer là credential có thể dùng lại. |

## 46. Câu hỏi tự kiểm tra

**1.** Vì sao Custom `OpaqueTokenIntrospector` cần HTTP client?  
**Trả lời:** Để gửi opaque access token tới AS introspection endpoint, xác thực RS caller, nhận token state/metadata đã được kiểm và xây principal theo policy.

**2.** RFC 7662 request thường dùng method và body format gì?  
**Trả lời:** HTTP POST, `application/x-www-form-urlencoded` với tham số `token` và tùy chọn `token_type_hint`.

**3.** `Authorization: Bearer` trong request Client→RS có phải header Basic của RS→AS không?  
**Trả lời:** Không. Bearer là token cần kiểm; Basic/mTLS/private_key_jwt là caller authentication của RS tại AS.

**4.** Vì sao token có `+` phải được form encode?  
**Trả lời:** Trong form encoding, dấu `+` có nghĩa khoảng trắng, nên không encode sẽ làm AS nhận token sai.

**5.** OAuth Basic có thể yêu cầu xử lý Client ID và secret trước Base64 thế nào?  
**Trả lời:** Form-encode từng component theo RFC 6749 `2.3.1, rồi ghép `id:secret` đã encode và Base64.

**6.** AS trả HTTP 200 `{"active":false}` có nghĩa gì?  
**Trả lời:** AS không xác nhận token active; RS reject, không tạo principal.

**7.** AS trả HTTP 401 cho POST introspection có chứng minh access token sai không?  
**Trả lời:** Không. Có thể RS Client authentication hoặc permission lỗi, chưa có token-state result đáng tin.

**8.** HTTP 429 của AS có nên negative-cache như inactive không?  
**Trả lời:** Không. Đây là throttling, không chứng minh token inactive.

**9.** Khi AS TLS cert mismatch, có nên disable hostname verification để giảm outage không?  
**Trả lời:** Không. Sửa endpoint/certificate/truststore, fail closed.

**10.** Vì sao không auto-follow 307 redirect?  
**Trả lời:** Redirect có thể chuyển token body và RS credentials sang một host ngoài trust boundary.

**11.** Có nên parse response `{"active":"true"}` như token active không?  
**Trả lời:** Không; phải kiểm Boolean schema.

**12.** Vì sao cần response size limit?  
**Trả lời:** AS/proxy bug hoặc malicious response lớn có thể làm cạn memory/JSON parser; reject bounded.

**13.** Khi dùng `NimbusOpaqueTokenIntrospector` với `RestOperations` custom, vì sao vẫn phải kiểm audience?  
**Trả lời:** Token `active=true` có thể dành cho resource khác; RS có expected audience riêng.

**14.** `RestTemplateBuilder.setReadTimeout` có đảm bảo entire end-to-end authentication deadline không?  
**Trả lời:** Không nhất thiết. Pool wait, connect, retries, TLS và business stage cũng tiêu thời gian; cần overall budget.

**15.** Circuit breaker open có nghĩa "cho qua Bearer auth" không?  
**Trả lời:** Không. Không có verified cache hợp lệ thì fail closed.

**16.** Positive cache được phép sống lâu hơn token `exp` không?  
**Trả lời:** Không, và còn bị giới hạn bởi revocation staleness policy.

**17.** Vì sao negative cache không được lưu AS timeout thành `active=false`?  
**Trả lời:** Timeout là lỗi dependency, không phải authoritative token-state result; sẽ gây false negatives và giấu outage.

**18.** Vì sao cache key phải có issuer/recipient context?  
**Trả lời:** Để không dùng metadata đã xác minh cho AS/RS khác hoặc tiết lộ thông tin xuyên tenant/resource.

**19.** Một test `MockRestServiceServer` chứng minh TLS handshake thật không?  
**Trả lời:** Không. Nó kiểm HTTP abstraction bằng fake responses; cần integration test qua socket/TLS phù hợp.

**20.** Test `opaqueToken()` MockMvc có chứng minh custom HTTP introspection không?  
**Trả lời:** Không. Helper inject principal; cần raw Bearer header + fake AS integration.

**21.** DPoP-bound token active true có đủ để cho request vào API không?  
**Trả lời:** Không. RS còn phải kiểm DPoP proof/key/ath/method/URI/replay binding theo profile.

**22.** Một request 401 của RS và 401 của AS có khác nhau không?  
**Trả lời:** Có. AS 401 có thể vì RS caller unauthorized; RS 401 là response RS trả Client về authentication/token failure.

**23.** Tại sao tự chọn introspection URI từ `X-Tenant` không được xác thực là nguy hiểm?  
**Trả lời:** Có thể làm RS gửi raw bearer token sang host không tin cậy và làm sai issuer/tenant trust.

**24.** Khi AS revoke token, RS có nhất thiết reject ngay request kế tiếp không?  
**Trả lời:** Không nếu có positive cache/replication lag. Hệ thống cần bounded TTL, invalidation consistency và đo SLO end-to-end.

**25.** Điều quan trọng nhất khi gọi HTTP client trong Custom Introspector?  
**Trả lời:** **Gửi chính xác request RFC 7662 đến AS HTTPS tin cậy với RS authentication phù hợp, diễn giải `active` strict, không tạo principal khi lỗi xác minh, kiểm resource authorization và giữ timeout/cache/revoke/logging trong security budget.**

## 47. Bài thực hành đề xuất

### 47.1. Thực hành A — Form encoding và OAuth Basic

Tạo fake AS với test token `abc+def/ghi==` và RS credentials chứa `+`/`:`/`&`. Viết integration test xác minh fake AS nhận đúng form values và caller authentication.

### 47.2. Thực hành B — Delegate vs custom transport

Triển khai một RestOperations-based introspector theo Spring version khóa, rồi một standalone Java `HttpClient` transport theo ví dụ. So sánh việc ai đảm trách response parser, exception mapping, TLS/tracing và audience validation.

### 47.3. Thực hành C — 200 active false, 401 AS, 429, 5xx

Fake AS luân phiên trả các responses này. RS phải không cấp quyền khi không có verified evidence; telemetry phân biệt đúng nhóm.

### 47.4. Thực hành D — Timeout và pool exhaustion

Mô phỏng AS delay, concurrency cao và bounded HTTP pool. Đo threads, queue, p95/p99, in-flight và circuit breaker outcomes; không để retry storm.

### 47.5. Thực hành E — Redirect và TLS trust

Cho fake AS trả 307 tới untrusted host và certificate sai trong test. Xác nhận RS không gửi token/Basic credentials sang host mới và không disable TLS checks.

### 47.6. Thực hành F — Revoke và stale cache

Phát synthetic token, introspect active, cache result, AS revoke rồi tạo delayed active response từ in-flight request. Kiểm cache fencing và đo revoke SLO trên hai RS nodes.

### 47.7. Thực hành G — Privacy và forensic

Bật HTTP logging theo cấu hình test, chạy synthetic requests và kiểm traces/logs không chứa outbound form `token=` raw values, Basic headers, secret hay PII không cần.

### 47.8. Thực hành H — Multi-AS trust boundaries

Cấu hình hai trusted AS endpoints trong test. Xác minh RS không gửi token của AS-A sang AS-B theo request input, Client credentials không lẫn và wrong issuer/audience bị reject.

## 48. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint, `POST` form request, `active`/metadata và authentication/authorization của introspection caller.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, Client authentication, đặc biệt `2.3.1` về HTTP Basic và form-encoding credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer transport, `invalid_token`, `insufficient_scope` và rủi ro token trong URL.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): grant/token revocation và propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token leakage, refresh tokens và sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience scoping.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof/key/replay verification cho sender-constrained tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT vs opaque access-token validation strategy.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, defaults, customization và authorities.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` và request processing.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token resolution và authentication handling.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): OAuth2 Resource Server auto-configuration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): YAML, variables, profiles và secret injection.
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`/`RestTemplate`/`WebClient` và HTTP client customization theo phiên bản.
- [Spring Framework Reference — Spring MVC Test, MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): mock HTTP requests/responses cho REST clients và testing approaches.

**Kết luận:** **Gọi HTTP client trong Custom `OpaqueTokenIntrospector`** không chỉ là gửi `POST` và parse JSON. Đó là một **security boundary**: chuyển opaque bearer token đúng dạng `application/x-www-form-urlencoded` đến **trusted HTTPS introspection endpoint**, xác thực **Resource Server caller** theo đúng AS profile, bảo vệ token/secret khỏi redirect, URL, logs và proxy. HTTP client phải có **timeout, pool, response limit, bounded retry, TLS/host verification** và phân loại **`active=false` khác AS caller 401/403, 429, 5xx, timeout hoặc malformed response**. Chỉ tạo principal sau **verified `active=true` và resource policy** gồm issuer/audience/type/expiry/scope, tiếp tục domain authorization; mọi trường hợp không có bằng chứng tin cậy phải **fail closed**. Positive/negative caching và revocation propagation cần chính sách TTL/consistency riêng, được kiểm chứng bằng **unit, HTTP integration và end-to-end tests**.
