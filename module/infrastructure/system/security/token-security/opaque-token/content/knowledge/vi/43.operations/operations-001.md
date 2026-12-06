# Cấu hình production cho OAuth 2.0 opaque access token

> **Chương:** Operations  
> **Bài học:** Cấu hình production  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Bối cảnh:** Thiết kế và vận hành Resource Server (RS) nhận opaque access token trong OAuth 2.0, xác minh hiệu lực qua Authorization Server (AS) bằng introspection, thực thi scope và audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.  
> **Mục tiêu:** Xây dựng bộ cấu hình production có thể triển khai, kiểm chứng và vận hành an toàn cho **opaque access token**: chọn kiến trúc và hợp đồng AS–RS, hardening TLS và Client authentication, cấu hình Spring Security Servlet/WebFlux, kiểm metadata/scope/audience/tenant, timeouts/retries/bulkhead/circuit breaker, bounded positive cache và revocation, quản trị secrets, observability không lộ credentials, Kubernetes/CI/CD, canary/rollback, runbook và test release gates.

## 1. Production configuration khác bản demo ở đâu?

Một bản demo thường cần ba giá trị: introspection URI, Client ID và Client secret. Nhưng production còn phải xác định **tin ai, chấp nhận token nào, từ chối thế nào, khi nào phải gọi AS, khi nào cache còn đáng tin, xử lý outage ra sao, và ai được xem secret/telemetry**.

### 1.1. Ví dụ request cần được bảo vệ

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Resource Server gửi token tới Authorization Server qua giao thức introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.internal.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS có thể trả theo RFC 7662:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

**active=true chưa đủ** để cấp quyền. RS phải xác minh token dành cho API mình, còn trong thời gian được chấp nhận, đúng token class/sender binding nếu profile yêu cầu, đủ scope và đủ quyền trên bản ghi/domain.

### 1.2. Ba tiêu chí bất biến

1. **Fail closed:** Không có bằng chứng xác minh còn hiệu lực thì không tạo Authentication mới hoặc thực thi protected operation.
2. **Least privilege:** Chỉ cấp đúng quyền AS xác nhận, giới hạn scope/audience/tenant và object ownership; không mặc định một token hợp lệ dùng mọi API.
3. **Do not leak credentials:** Không log/tracing, lưu metrics labels hoặc xuất token, Client secret, introspection form body hay refresh token sang telemetry.

### 1.3. Không đồng nhất availability với bypass authentication

Nếu AS không trả lời, việc cho mọi requests đi qua để giữ uptime là **authentication bypass**. Khả năng chịu lỗi hợp lệ gồm AS HA, timeouts, throttling, bounded cache theo risk budget, nhưng **không** cấp quyền không có verified state.

### 1.4. Ngôn ngữ của vận hành

| Khái niệm | Ý nghĩa trong production |
|---|---|
| Trust boundary | Ai được phép xác nhận token và ai được phép truy cập metadata |
| Token validation | Active/profile/aud/exp/token class/sender proof |
| Scope authorization | Có quyền gọi loại operation này hay không |
| Domain authorization | Có quyền thao tác object/tenant/bản ghi này hay không |
| Revocation lag | Khoảng AS revoke đến khi RS ngừng chấp nhận token |
| Positive cache TTL | Giới hạn thời gian tái sử dụng kết quả introspection đã xác minh |
| Validation unavailable | Không thể xác minh token do lỗi AS/network, khác invalid token |
| Blast radius | Những APIs, tenants, tokens và Clients bị ảnh hưởng nếu một cấu hình sai |

## 2. Kiến trúc tham chiếu: các thành phần và trách nhiệm

~~~mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway / WAF"]
    G --> RS["Orders Resource Server"]
    RS --> K["Local verified introspection cache"]
    K -->|"miss/expired"| AS["Authorization Server introspection"]
    AS --> K
    RS --> P["Scope + audience + exp + tenant policy"]
    P --> D["Order domain service / database"]
    RS -.-> O["Structured metrics/traces/logs"]
    AS -.-> O
    S["Secret Manager + KMS"] -.-> RS
    N["Policy / configuration control"] -.-> RS
~~~

### 2.1. Gateway không được là lớp bảo mật duy nhất

Gateway có thể xác thực hoặc enforce rate limit, nhưng nếu RS có thể được gọi qua internal network, **RS vẫn phải có authentication/authorization phù hợp**. Không tin header như X-User, X-Scope hoặc X-Tenant-ID từ Client nếu chúng không được xác lập qua một trust boundary được bảo vệ.

### 2.2. Vai trò của AS

- Phát hành token đúng Client, scope, audience, grant và policy.
- Duy trì token active/revoked state theo thiết kế.
- Trả introspection response cho caller được phép, có thể giới hạn thông tin được tiết lộ theo RS caller.
- Bảo vệ endpoint introspection bằng TLS, client authentication và rate limits.
- Cung cấp capacity/availability tương xứng với lượng token validation requests.

### 2.3. Vai trò của RS

- Trích Bearer token an toàn.
- Xác minh bằng AS hoặc verified cached state còn hạn.
- Chỉ chấp nhận token phù hợp **đúng resource**, thời gian và loại token.
- Từ chối nếu không có scopes hoặc tenant/ownership đúng.
- Xử lý AS outage không fail-open.
- Không log bearer token/introspection credentials.
- Quan sát và test được quyết định 401/403/5xx.

### 2.4. Cache không là nguồn phát hành quyền

Cache chỉ tạm giữ **verified evidence** từ AS theo TTL/security policy. Nó không thể tự sửa scopes, gia hạn exp hoặc biến request chưa từng được xác minh thành authenticated principal.

### 2.5. Không tự đồng nhất opaque token với JWT

JWT có thể tự chứa claims/signature, RS có thể xác minh offline theo profile. Opaque token là giá trị mà RS không nên dựa vào cú pháp để suy quyền; mô hình thường dùng remote introspection và AS-controlled state. Chọn loại nào tùy trust model, latency, revoke/control và operational requirements.

## 3. Xác định hợp đồng AS–RS trước khi đặt biến môi trường

Một cấu hình production bền vững bắt đầu bằng **documented contract** thay vì viết code theo vài sample JSON.

### 3.1. Bảng hợp đồng cần thống nhất

| Chủ đề | Câu hỏi phải trả lời |
|---|---|
| Introspection endpoint | URI cố định nào? Có nhiều AS theo tenant/issuer không? |
| RS caller authentication | client_secret_basic, private_key_jwt, mTLS hay phương thức nào? |
| active semantics | active=false nghĩa là gì đối với RS caller này? |
| Scope | Chuỗi space-delimited? Danh sách tên scopes nào có thể xuất hiện? |
| Audience | Resource ID chuẩn là gì? Trường aud bắt buộc trong profile này không? |
| Expiration | exp bắt buộc? AS có thể trả token rất gần hết hạn không? |
| Token class | Chỉ access token? Cách chống refresh/ID token tại Resource API? |
| Sender constraint | Bearer, DPoP, mTLS-bound access token hay nhiều profiles? |
| Client/user grants | User-delegated vs Client Credentials scopes; policy theo Client? |
| Tenant | Tenant grant được lấy từ đâu, kiểu dữ liệu thế nào, freshness? |
| Revocation | Revoke/permission change có ảnh hưởng AS introspection tức thời không? |
| Failure taxonomy | active=false khác 401/403 của introspection caller, 429/5xx/timeouts ra sao? |
| Caching | TTL positive tối đa, có negative cache không, revoke-lag budget? |
| Audit | Ai được biết subject/tenant data, audit retention/PII policy? |
| Quotas | QPS, burst, connection limit, rate limit của introspection endpoint? |

### 3.2. RFC 7662 và trường bắt buộc

Theo RFC 7662, response thể hiện **active**; những trường như scope, client_id, sub, aud, exp có thể hiện diện theo loại token và AS policy. Production RS muốn **bắt buộc aud/exp** phải quy định điều đó trong **AS–RS profile** và test trường hợp thiếu/sai kiểu.

### 3.3. Token type hint không là bằng chứng

RS có thể gửi token_type_hint=access_token, nhưng AS vẫn phải xác minh token type thật. Không để refresh token hoặc OIDC ID token dùng như API access token chỉ vì chứa chữ scope.

### 3.4. Không coi scopes là hierarchy ngầm

orders:write không tự đồng nghĩa orders:cancel hay orders:read. Nếu tồn tại mapping role/scope, phải là explicit, versioned policy, có negative tests.

### 3.5. Cần tách AS identity khỏi Client identity

Client ID trong token metadata chỉ xác định Client đã được AS biết, **không thay** việc RS xác minh audience và scope cho từng request. Không cache authorization theo Client ID.

## 4. Lập security baseline và threat model

### 4.1. Tài sản cần bảo vệ

- Access tokens và refresh tokens.
- RS introspection caller secret/private key.
- Opaque-token AS active/revocation database.
- Verified scopes/audience/tenant metadata.
- Domain objects như orders, payments hoặc account records.
- Caches, diagnostic/telemetry pipelines và AS credentials rotation.
- Deployment configuration, policy rules và root certificates.

### 4.2. Attack paths điển hình

1. Stolen Bearer token được replay trước khi exp/revoke.
2. Token của payments-api được dùng gọi orders-api nếu RS bỏ audience check.
3. Invalid token được chấp nhận do AS outage fallback.
4. Scope prefix matching nâng quyền orders:read thành orders:admin.
5. Client gửi X-Tenant-ID để đọc tenant khác.
6. Introspection Client secret lộ qua debug HTTP logs.
7. Positive cache TTL quá lâu giữ permissions đã revoke.
8. Gateway nội bộ bypass do RS chỉ tin reverse proxy.
9. AS quá tải vì token spray tạo hàng triệu cache misses.
10. Sender-bound token được chấp nhận mà không kiểm proof/certificate.

### 4.3. Rủi ro luôn theo endpoint

Một endpoint read-only có thể chịu revoke-lag khác endpoint chuyển tiền/hủy đơn. Cân nhắc TTL thấp hơn hoặc no cache đối với actions nhạy cảm; không để general availability policy lấn át permission impact.

### 4.4. Xác lập chính sách trước tối ưu

Ví dụ baseline định hướng, **không phải chuẩn số bắt buộc**:

~~~yaml
security_policy_example:
  token_profile:
    require_audience: true
    require_expiration: true
    accept_only_access_token: true
  positive_cache:
    hard_ttl_max: "5s"
    never_exceed_exp: true
    revocation_lag_budget: "5s"
  remote_validation:
    fail_open: false
    total_timeout_budget: "800ms"
    bounded_retries: true
  telemetry:
    capture_authorization_headers: false
    capture_introspection_bodies: false
~~~

Những giá trị trên chỉ để thảo luận risk/capacity. Phải đo AS p95, request deadlines và compliance/revocation requirements thực trước chọn cấu hình.

## 5. Tách cấu hình production thành code, config, secret và policy

### 5.1. Bốn nhóm khác nhau

| Nhóm | Ví dụ | Lưu trữ/kiểm soát |
|---|---|---|
| Code | SecurityFilterChain, strict validator, retry guard | Source control + CI code review |
| Non-secret config | AS endpoint ID/URI, audience, connect/read timeouts | Versioned config, environment |
| Secrets | RS Client secret, private key, keystore passwords | Secret manager, workload identity |
| Authorization policy | Route-scopes, tenant constraints, risk tiers | Reviewed/versioned policy |
| Runtime security state | AS revoke status, positive cache | Controlled state + TTL |

### 5.2. Environment separation

Dev/staging/prod phải có AS URI, resource audience, Client credentials và token namespaces khác nhau. **Không** dùng production secrets để chạy integration tests hoặc copy active production tokens vào fixtures.

### 5.3. Configuration validation khi startup

Nếu biến bắt buộc thiếu hoặc URI dùng HTTP/plaintext không được phép, application nên **không khởi chạy thành healthy production service**. Một default fallback localhost/http hoặc empty Client secret trong prod có thể làm RS fail unsafe/misroute.

### 5.4. Versioned config

Khi thay route-scope mapping hoặc audience, lưu policy_version và triển khai có rollout/rollback; invalidate/version cached principal nếu mapping cũ làm authority thay đổi.

### 5.5. Không commit .env chứa secret

Template file có placeholders có thể lưu trong source. Giá trị thật chỉ được inject lúc deploy theo secret-manager policy. CI logs, Helm values, Terraform state, crash diagnostics và support bundles cũng là các sinks cần kiểm.

## 6. Spring Boot: cấu hình opaque token cho Servlet Resource Server

Một ứng dụng Spring MVC/Servlet với Spring Boot và Spring Security Resource Server thường có:

~~~yaml
# application-prod.yml — placeholder only, no live credentials.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  endpoint:
    health:
      probes:
        enabled: true
~~~

Giá trị các biến môi trường phải được secret/config system cung cấp; không hardcode credentials. Các chuỗi ${...} là Spring Boot property placeholders và sẽ được resolve khi ứng dụng tải cấu hình.

### 6.1. Biến môi trường là điểm nối, không phải secret manager

Ví dụ:

~~~text
OAUTH_INTROSPECTION_URI=https://auth.internal.example.vn/oauth2/introspect
OAUTH_RS_CLIENT_ID=orders-resource-server
OAUTH_RS_CLIENT_SECRET=(injected from secret manager, never printed)
~~~

Process environment vẫn có thể bị đọc bởi process/debug tools hoặc bị in ra khi dump config. Hạn chế quyền xem, tránh config endpoints tiết lộ credentials, ưu tiên secret mounts/workload identity khi platform hỗ trợ.

### 6.2. Introspection URL cố định

Không cho caller điều khiển introspection-uri bằng HTTP request header/query vì có thể gây SSRF, tenant confusion hoặc gửi token/Client secret tới endpoint kẻ tấn công. Multi-AS chỉ được route dựa **trusted issuer/tenant routing metadata đã kiểm**, allowlist và exact mapping.

### 6.3. Spring Boot auto-config là bước đầu, không phải toàn bộ policy

Các properties trên giúp framework cấu hình introspection. Chúng **không tự chứng minh** mọi deployment đã enforce đúng custom audience/expiration/token-class/tenant profile. Cần strict wrapper/policy và integration tests nếu contract yêu cầu.

### 6.4. Actuator health không làm lộ secrets

Liveness/readiness/metrics cần authentication/network restrictions, không expose env/configprops/heapdump/threaddump/loggers rộng qua Internet. Prometheus endpoint nên chỉ accessible từ monitoring plane được phép.

### 6.5. Chú ý khác biệt Spring versions

Tên introspector implementation/builder, bean wiring và HTTP client timeout customization thay đổi theo Spring Security version. Dùng Boot BOM/Javadoc đúng phiên bản; không trộn sample API từ Spring Security Servlet với WebFlux.

## 7. Spring Security Servlet: rule authorization và fail-closed

Một API chỉ nhận Bearer credential có thể dùng SecurityFilterChain như sau:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Only for a reviewed Bearer-only API without ambient cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/export")
                    .hasAuthority("SCOPE_orders:export")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
~~~

### 7.1. Cấu hình là skeleton, không phải security profile hoàn chỉnh

Rule GET /api/orders/export minh họa cần SCOPE_orders:export. Nếu contract yêu cầu **read AND export**, phải bổ sung condition read bằng AuthorizationManager hoặc method security, và test token export-only bị 403. Không kết luận hasAuthority(export) đã enforce AND.

### 7.2. securityMatcher("/api/**") chỉ bao phủ một chain

Các paths **ngoài /api/** cần chain hoặc network policy riêng. Nếu một request không match bất kỳ SecurityFilterChain nào, có thể không chịu các rules mong muốn. Test exposed routes, actuator, admin, internal endpoints và alternative base paths. Không dùng cấu hình này như bảo đảm tất cả URL đều protected.

### 7.3. CSRF disabled chỉ khi threat model cho phép

Một Resource API thực sự stateless, chấp nhận Bearer header và không dựa trên cookies/session ambient có thể chọn tắt CSRF. Nếu có browser cookie auth, WebSocket handshake hoặc session endpoints, phải xem lại CSRF theo thực tế. **Không tắt CSRF chỉ vì muốn POST tests pass.**

### 7.4. HTTP Basic/Form login và session

Nếu RS chỉ là Bearer API, tránh vô tình bật formLogin/HTTP Basic trên cùng protected API routes; quyết định theo app configuration thực. Stateless session policy giảm rủi ro session security context lưu qua requests, nhưng không thay AS token check.

### 7.5. Negative tests tối thiểu

- Không Authorization header → 401.
- Token active=false → 401 invalid_token.
- Token active đúng audience nhưng thiếu orders:cancel → 403.
- Token đúng scope nhưng wrong tenant/order owner → deny 403/404.
- Token đúng scope/tenant/owner → operation được phép.
- Unknown path/method không rơi vào permitAll.
- AS unavailable → fail closed, không principal fallback.

## 8. WebFlux production: ReactiveOpaqueTokenIntrospector

WebFlux sử dụng Reactive Resource Server, với **SecurityWebFilterChain** và **ReactiveOpaqueTokenIntrospector**. Không sao chép Servlet OpaqueTokenIntrospector đồng bộ vào event loop.

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain reactiveApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .authorizeExchange(ex -> ex
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .pathMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyExchange().denyAll())
            // CSRF policy only after separate browser/session threat review.
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(org.springframework.security.config.Customizer
                    .withDefaults()))
            .build();
    }
}
~~~

### 8.1. Cẩn trọng thứ tự matcher

Nếu có GET /api/orders/export cần scope export, phải đặt rule riêng trước GET /api/orders/**. Mã trên chỉ minh họa read/cancel; bổ sung các routes còn thiếu và explicit policy trước production.

### 8.2. Non-blocking introspection

Reactive HTTP client nên có connect/read/response timeouts thực, bounded concurrency và không gọi Mono.block() trong WebFlux event loop. Nếu dùng synchronous client ở adapter, cần một scheduler phù hợp nhưng phải đo backpressure; ưu tiên đúng Reactive implementation.

### 8.3. Reactive error mapping

Một exception từ Mono introspect có thể phát **sau subscribe**, trước controller. Không giả định @RestControllerAdvice luôn bắt mọi lỗi authentication từ SecurityWebFilterChain. Chọn reactive Security exception handlers/entry point theo version và test raw Bearer header.

### 8.4. Mẫu CSRF khác với Servlet

WebFlux sử dụng ServerHttpSecurity.csrf(...) theo security profile. Nếu business API có cookie/session auth, không đơn giản disable chỉ vì nhận Bearer cho một số routes.

### 8.5. Config parity

Dev/staging/prod dùng đúng auth rules, strict profile checks, AS routing và trust roots; khác biệt chỉ ở endpoint/credentials/capacity/telemetry sampling theo môi trường. Test full network path vì test-only principal injection không phản ánh production authn.

## 9. Kiểm soát config drift và startup failure

### 9.1. Config sources ưu tiên

Tách:

~~~text
Git-reviewed Security code + policy
  + environment-specific nonsecret config
  + protected secret manager reference
  + trusted deployment identity
  => immutable release configuration
~~~

### 9.2. Fail startup khi secret rỗng hoặc endpoint không an toàn

Preflight triển khai cần reject:

- AS URI rỗng, malformed hoặc không khớp trusted allowlist.
- Production AS URI dùng HTTP plaintext ngoài test exceptions.
- Client secret/key không được cấp hoặc đã hết hạn.
- Resource audience ID không được cấu hình khi contract yêu cầu.
- Profile version không tương thích với AS.
- TLS truststore thiếu CA chain đã phê duyệt.
- Một cấu hình debug logging headers/bodies đang bật.
- Caching TTL vượt token exp hoặc revocation budget theo config.

### 9.3. Đừng tự tạo default permissive

Sai khi thiếu config:

~~~text
if (introspectionUriMissing) {
    authenticationEnabled = false;
    permitAll = true;
}
~~~

Đúng: không cho Pod vào ready hoặc fail startup, thông báo lỗi config **không in secret**.

### 9.4. Secrets rotation phải có kế hoạch

Trong giai đoạn đổi Client secret/credential, AS và RS cần cửa sổ chuyển đổi theo cơ chế được AS hỗ trợ. Không thay một key đột ngột trên mọi replicas rồi để introspection 401/403 hàng loạt.

### 9.5. Config checksum và release annotation

Ghi non-secret policy/config version vào deployment/telemetry để dễ xác định rollout gây 401/403 spike. Không tính checksum từ raw secret rồi công bố trong logs nếu nó giúp liên kết hoặc brute-force.
## 10. RS introspection caller authentication: không chỉ có Client secret

Introspection endpoint cần xác thực **Resource Server hoặc caller được ủy quyền** để ngăn người ngoài dò token và thu thập metadata. Phương thức phù hợp phụ thuộc AS và profile.

### 10.1. Các phương thức thường gặp

| Phương thức | Điểm mạnh | Rủi ro vận hành |
|---|---|---|
| client_secret_basic | Dễ tích hợp, phổ biến | Shared secret phải rotate và bảo vệ |
| client_secret_post | Một số AS profiles hỗ trợ | Body chứa secret, không log; cân nhắc phương thức mạnh hơn |
| private_key_jwt | Xác thực caller bằng chữ ký asymmetric | Quản lý private key/key IDs/clock skew/JWKS rotation |
| mTLS client authentication | Xác thực bằng TLS certificate | Cert lifecycle, trust anchors, proxy termination |
| Workload identity/adapter | Ít static secrets nếu AS hỗ trợ | Contract và trust infrastructure đầy đủ |

mTLS cho RS → AS introspection caller **không** tự khiến end-user access token thành mTLS-bound token tại Resource API.

### 10.2. Quyền tối thiểu

RS caller chỉ được introspect tokens thuộc AS/resource context cần thiết. Không cấp token issuance, revoke hoặc admin permissions nếu không yêu cầu. Với nhiều APIs, cân nhắc caller identity riêng để giới hạn blast radius.

### 10.3. Rotation có kiểm soát

1. Tạo credential/key mới trong AS và secret manager.
2. Nếu AS hỗ trợ, tạo cửa sổ overlap old+new.
3. Canary một RS replica, kiểm AS HTTP 200 và token active/inactive behavior.
4. Roll out theo batches và monitor RS–AS caller 401/403.
5. Disable credential cũ, xóa copies không còn cần thiết.
6. Ghi credential version, rollback plan; không ghi secret value.

### 10.4. Secret exposure

Base64-encoded Basic credential vẫn là secret, không phải encryption. Không bật HTTP interceptor/debug instrumentation ghi Authorization, Client secret, POST body/AS response. Giới hạn quyền xem memory/process env/config endpoints.

### 10.5. RS caller 401/403 là integration failure

HTTP 401/403 từ AS vì RS caller auth sai không chứng minh end-user Bearer token inactive hay thiếu scope. Fail closed, ops alert và error taxonomy đúng.

### 10.6. Security context trong cache

Nếu introspection caller credential bị revoke do sự cố, positive cache entries có thể còn TTL. Xem việc invalidate theo trust-context/security policy; không kéo dài cache khi AS không thể xác minh token.

## 11. TLS, DNS, egress và redirect hardening

### 11.1. Các yêu cầu căn bản

- Chỉ gọi **trusted AS URI**, HTTPS/TLS với certificate chain và hostname validation.
- Không sử dụng trust-all SSLContext hoặc disable hostname verification.
- Quản lý CA/truststore/cert rollover theo platform.
- Introspection URI nằm trong static allowlist, không lấy từ token/header untrusted.
- Egress RS hạn chế tới AS/DNS/approved dependencies bằng network policy/firewall.
- Có connect/response timeout, connection pool và bounded retry.
- Không tự follow redirects mang token/Client secret tới host không được phép.
- Pin một trust domain cho AS identity, tránh DNS rebinding/SSRF.

### 11.2. mTLS termination

Nếu mTLS terminate ở API Gateway hoặc service mesh, cần biết thành phần nào **thật sự** xem peer client certificate và tạo signed/trusted identity context. Header X-Client-Cert do Client tự gửi không phải bằng chứng mTLS.

### 11.3. Certificate rotation

Canary trust mới/trust cũ trong approved window; alert trước cert expiration; không để liveness probe phụ thuộc AS TLS khiến Pod restart hàng loạt khi AS có sự cố.

### 11.4. DNS và load balancing

AS endpoint có thể dùng HA service. Test DNS changes, stale pooled connections, failover và retry. Không ngầm gửi bearer token và Client secret qua HTTP 302/307 tới arbitrary host.

### 11.5. Certificate pinning cần kế hoạch

Pinning có thể tăng bảo mật nhưng gây outage khi rotation. Chỉ dùng khi threat model yêu cầu và có multi-key overlap, emergency rotation, monitoring.

### 11.6. Network isolation không thay caller authentication

Firewall/mesh chỉ giới hạn reachability; vẫn cần RS caller credentials và authorization tại AS introspection endpoint.

## 12. Strict token profile: active, audience, exp và token class

AS có thể trả active=true cho một token hợp lệ trong AS namespace, nhưng token chưa chắc dùng được cho **Resource API hiện tại**.

### 12.1. Điều kiện chấp nhận

~~~text
Accept token at orders-api iff:
  trusted AS confirms active=true
  AND token class is accepted access token
  AND audience includes orders-api
  AND current time is inside accepted token lifetime
  AND sender binding is satisfied if profile uses it
  AND verified metadata freshness is within budget
THEN:
  evaluate required scopes + domain authorization
~~~

### 12.2. Profile không phải đặc tả mặc định của RFC 7662

RFC 7662 không bắt buộc mọi AS response có aud/exp/iss. Nếu orders-api cần chúng, AS–RS private profile phải ghi rõ format; thiếu trường bắt buộc phải fail closed. Không giả định Spring default introspector tự enforce all custom audience, exp, token class, tenant conditions.

### 12.3. Audience

RS kiểm exact allowlisted resource ID (ví dụ orders-api); token chỉ dành payments-api phải bị từ chối, dù scope string có vẻ đúng. Nếu aud là một danh sách, xác định profile semantics cho scopes bị ràng buộc theo resource.

### 12.4. Expiration

- So exp với server-controlled Clock.
- now >= exp nghĩa token hết hạn theo profile.
- Đồng bộ giờ RS/AS bằng NTP/chrony, giám sát drift.
- Leeway nếu có phải bounded và có risk review.
- Cache không sống quá accepted token expiration.

### 12.5. Java strict wrapper (Servlet) — kiểm aud và exp

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector remote;
    private final Clock clock;

    public StrictOrdersIntrospector(
            OpaqueTokenIntrospector remote, Clock clock) {
        this.remote = remote;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            remote.introspect(token);

        Object audience = principal.getAttribute("aud");

        boolean audOk = "orders-api".equals(audience)
            || (audience instanceof Collection<?> values
                && values.contains("orders-api"));

        if (!audOk) {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        Object exp = principal.getAttribute("exp");
        Instant expiresAt;

        if (exp instanceof Instant instant) {
            expiresAt = instant;
        } else if (exp instanceof Number seconds) {
            expiresAt = Instant.ofEpochSecond(
                seconds.longValue());
        } else {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        if (!clock.instant().isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        // Separate policies must validate token class, issuer,
        // tenant and sender binding if the AS-RS contract requires.
        return principal;
    }
}
~~~

**Giới hạn:** Ví dụ chỉ enforce aud và exp, **không** phải validator token-class/issuer/DPoP/mTLS đầy đủ. Delegate phải tự xác minh active bằng AS. Test converted claim types, malformed data và expiration boundaries với Clock.injected. Không log raw token hoặc metadata trong exceptions.

### 12.6. Bean wiring

~~~text
TrustedRemoteIntrospector
  -> StrictOrdersIntrospector
      -> BoundedPositiveCacheDecorator (optional)
         -> effective SecurityFilterChain
~~~

**Thứ tự decorator quan trọng:** đặt cache trước/sau strict wrapper thay đổi checks chạy khi cache hit. Cache phải giữ verified evidence, enforce hard TTL/exp/context, không bypass aud hoặc policy updates. Với nhiều beans, tránh circular dependency và ambiguity giữa @Primary/@Qualifier; integration test xác minh chính xác chain dùng instance nào.

### 12.7. WebFlux

Reactive wrapper implement ReactiveOpaqueTokenIntrospector và trả Mono<OAuth2AuthenticatedPrincipal>. Không dùng synchronous remote call/Mono.block trên event loop. Có thể tái sử dụng pure validation logic cho aud/exp.

## 13. Scope và HTTP/method authorization

Spring Security thường chuyển granted OAuth scopes thành authorities có prefix **SCOPE_**.

### 13.1. Rule mapping

| Method/route | Scopes required | Domain check |
|---|---|---|
| GET /api/orders/{id} | orders:read | Tenant + owner |
| POST /api/orders | orders:write | Tenant create permission |
| PATCH /api/orders/{id} | orders:write | Editor permission |
| POST /api/orders/{id}/cancel | orders:cancel | Owner + cancellable state |
| GET /api/orders/export | orders:read **AND** orders:export | Export approval |
| DELETE /api/orders/{id} | orders:delete | Admin approval |
| Unknown /api/** | Deny | No fallback |

### 13.2. Exact-match scope names

Sai:

~~~java
authority.getAuthority().startsWith("SCOPE_orders:");
~~~

Đúng:

~~~java
"SCOPE_orders:cancel".equals(authority.getAuthority());
~~~

Không cho orders:cancel-preview hoặc orders:read tự khớp orders:cancel.

### 13.3. AND khác OR

- hasAnyAuthority dùng **OR**, ví dụ read OR audit.
- Export cần read **AND** export, dùng combined AuthorizationManager hoặc @PreAuthorize:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public ExportResult exportOrders() {
    // Still enforce tenant and domain permissions.
}
~~~

Bật @EnableMethodSecurity trên Servlet và @EnableReactiveMethodSecurity trên WebFlux, gọi qua Spring-managed proxy; return type reactive khi dùng reactive method security.

### 13.4. Route matcher ordering

GET /api/orders/export có thể match /api/orders/**. Rule đặc biệt phải ở trước, test read-only/export-only token không lách AND requirement.

### 13.5. Policy versioning

Khi đổi mapping scope→permission, ghi policy version, rollout đồng bộ AS grant changes và invalidate/re-map cache nếu cached authorities chứa mapping cũ.

### 13.6. HTTP 403 khi thiếu quyền

Token valid nhưng thiếu required scope thường trả 403 Forbidden và có thể Bearer error="insufficient_scope" theo RFC 6750. Không trả 401 invalid_token nếu token đã được xác minh hợp lệ chỉ thiếu scope.

## 14. Tenant, subject và object ownership

### 14.1. Scope không cấp quyền trên mọi row

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

tenant_id là metadata profile riêng, không phải field bắt buộc RFC 7662.

### 14.2. BOLA example

Token user-42 tenant Alpha có read scope, gọi GET /api/tenants/beta/orders/987. Domain phải deny; path beta không chứng minh permission.

### 14.3. Không tin Client header là grant

X-Tenant-ID: beta do Client gửi chỉ là requested tenant. Verified tenant grants phải đến từ AS hoặc trusted domain policy. Row tenant trên database cũng phải được kiểm.

### 14.4. Example domain check

~~~java
if (!verifiedActor.canAccessTenant(requestedTenant)) {
    throw new AccessDeniedException("Denied");
}

Order order = repository
    .findByIdAndTenantId(orderId, requestedTenant)
    .orElseThrow(OrderNotFoundException::new);

authorizationPolicy.requireCanView(
    verifiedActor, order);
~~~

Các types/hàm là application-defined. Không quên ownership/delegation trong cùng tenant.

### 14.5. 403 vs 404 concealment

Có thể trả 403 hoặc 404 để che sự tồn tại object theo policy. Domain denial không đồng nghĩa missing_scope. Test response không lộ object/tenant data và không có side effect.

### 14.6. Multi-AS routing

Nếu nhiều AS/tenant issuers, không chọn AS chỉ dựa một chuỗi tự khai từ Client hoặc raw opaque token không đáng tin. Cần trust mapping/routing allowlist theo deployment profile, không để AS-A token được chấp nhận theo context AS-B.
## 15. Expiration, nbf, lifecycle và token revocation

### 15.1. exp có thể vắng mặt trong introspection RFC 7662

Nếu profile yêu cầu exp, thiếu trường đó phải bị từ chối. Nếu AS chỉ quản lý lifetime server-side và không trả exp, phải có policy được document về max age/freshness khác; không tự bịa exp xa tương lai để cache.

### 15.2. nbf và iat

AS có thể gửi not-before và issued-at theo token profile. Nếu xử lý nbf, kiểm now < nbf chưa hợp lệ. iat giúp đánh giá tuổi token khi policy yêu cầu nhưng không tự chứng minh authenticity.

### 15.3. Access token và refresh token

Refresh token dùng với token endpoint để xin access token mới theo grant; OIDC ID token dành cho Client identity context. Resource API không chấp nhận hai loại này như access token chỉ vì chúng có scopes/claims.

### 15.4. Revocation

AS revoke token có thể làm introspection trả active=false. Nhưng RS có positive cache có thể vẫn giữ state cũ trong hard TTL. RFC 7009 không có phép màu khiến mọi RS cache tự invalid ngay.

### 15.5. Rotation

Access token mới có state/permissions riêng với access token trước đó. Không dùng cache theo sub/client_id khiến hai tokens khác nhau mượn cùng authorities.

### 15.6. Clock monitoring

NTP drift lớn ảnh hưởng exp/nbf/DPoP iat, audit và TLS certificate validity. Theo dõi sync status và quyết định fail closed khi đồng hồ không đáng tin theo security policy.

## 16. Sender-constrained access token: DPoP và mTLS

### 16.1. Bearer thuần

Ai lấy được Bearer token có thể trình nó tới RS trong khoảng usable. TLS, token handling, short lifetime, revocation và no-logging rất quan trọng; không có cơ chế proof-of-possession để phân biệt người giữ token.

### 16.2. DPoP-bound token

RFC 9449 cho phép ràng buộc access token với public key thông qua confirmation metadata như cnf.jkt. RS phải kiểm:

- Authorization scheme và DPoP proof header đúng profile.
- Signed proof JWT signature và public JWK.
- htm/htu khớp HTTP method/target URI.
- ath hash đúng access token được trình.
- iat trong freshness window, jti unique/replay cache.
- nonce nếu profile yêu cầu.
- cnf.jkt khớp proof public key.

Một token có orders:read vẫn bị reject nếu DPoP proof sai.

### 16.3. mTLS-bound access token

RFC 8705 có thể dùng cnf.x5t#S256 để bind token với client certificate. RS kiểm certificate từ trusted TLS session, **không** tin X-Client-Cert tự do từ Internet caller.

### 16.4. Cache hit không miễn proof

Có thể cache AS-verified token metadata, nhưng **mỗi request** sender-bound vẫn phải chứng minh possession đúng key/certificate; DPoP jti replay phải được phát hiện dù cache hit.

### 16.5. Spring default opaque không tự đảm bảo DPoP

Không giả định cấu hình oauth2ResourceServer opaqueToken mặc định thực hiện toàn bộ DPoP proof hoặc mTLS token binding. Cần middleware/AS–RS contract/profile và tests chuyên biệt.

### 16.6. Phân biệt RS→AS mTLS

mTLS để RS xác thực khi gọi introspection endpoint là caller authentication **khác** cơ chế Client→RS certificate-bound access token.

## 17. Introspection remote-call budgets, timeouts và pool

### 17.1. Vì sao timeout bắt buộc

Mỗi cache miss phải gọi AS trước khi cấp Authentication; AS call treo có thể giữ Servlet thread hoặc reactive chain, làm tăng p95/p99 latency và queue/backpressure.

### 17.2. Deadline model

~~~text
Gateway request deadline
  > RS authentication + authorization + domain + response budget

RS authentication budget:
  AS connect + response wait + bounded retries + backoff
  <= allocated RS validation deadline
~~~

Có network jitter, DNS, TLS handshake và connection-pool queue, cần dành margin. Không chỉ đặt read timeout mà bỏ pool-acquire/connect/total deadlines.

### 17.3. Số liệu minh họa, không phải mặc định

~~~yaml
example_budgets:
  api_deadline_ms: 2000
  authn_total_budget_ms: 700
  as_connect_timeout_ms: 150
  as_response_timeout_ms: 400
  additional_retries_max: 1
  backoff_initial_ms: 40
  as_total_time_ms: 700
~~~

Không áp trực tiếp: nếu hai attempts mỗi lần 550ms cộng backoff thì tổng đã vượt 700ms; implementation phải tính **remaining deadline** và dừng đúng hạn. Chọn values từ AS latency distribution và SLO thật.

### 17.4. Connection pool

- Max connections per AS host/zone.
- Keepalive và idle timeout theo AS/proxy support.
- Max pending acquisition và bounded wait.
- Test stale pooled connection sau failover/DNS rotation.
- Giám sát pool queue wait, connection errors, AS HTTP time.
- Không dùng debug interceptors ghi bearer/Client credentials.

### 17.5. Servlet và WebFlux

Servlet client block worker threads → thread/circuit/bulkhead capacity. WebFlux cần reactive client và không gọi Mono.block() trên event loop. Dùng đúng timeout APIs theo Spring/BOM, không giả định spring.security.oauth2.resourceserver.opaquetoken.* có sẵn mọi timeout properties.

### 17.6. Retry phải xét idempotency và AS contract

Introspection thường là read-only query qua POST; retry transport errors có thể hợp lý khi AS contract cho phép, nhưng không retry active=false hoặc missing scope. Hạn retries/budget để tránh amplification khi AS đã overload.

## 18. Lỗi authentication vs validation unavailable

### 18.1. Error taxonomy production

| Tình huống | Bằng chứng | Kết quả hợp lý |
|---|---|---|
| Missing Bearer token | Credential absent | 401 challenge |
| Malformed token presentation | Invalid request form | Reject theo RFC 6750 |
| AS active=false | Authoritative invalid state | 401 invalid_token |
| Expired/revoked | Token invalid theo verified policy | 401 invalid_token |
| Wrong audience/class | Token không dùng được cho RS | Reject, thường 401 theo token profile |
| Token valid, thiếu scope | Authorization deny | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain deny | 403 hoặc 404 concealment |
| AS timeout/TLS/429/5xx | Không có authoritative new state | Fail closed; infrastructure error mapping |
| AS 401/403 RS caller | Caller auth/permission failure | Fail closed, ops alert |
| Cache backend down | Không truy xuất được cache | Fresh AS call nếu safe, hoặc fail closed |

### 18.2. Sai: mọi exception thành invalid_token

AS timeout không phải active=false. Nếu map 401 invalid_token cho dependency outage, Client có thể refresh/re-login vô ích. Dùng typed errors theo trust boundary.

### 18.3. Sai hơn: fail-open

~~~java
try {
    return remote.introspect(token);
} catch (Exception ex) {
    return defaultAuthenticatedPrincipal();
}
~~~

Không bao giờ cấp Authentication từ catch-all. Một principal cache theo subject cũng không phải proof cho raw token mới.

### 18.4. 503 là lựa chọn theo API contract

RS có thể trả HTTP 503 khi không thể validate do AS outage, nhưng Spring Security không tự mặc định map mọi introspection exception ra 503. Cần typed authentication error handling ở security filter/entry-point đúng Servlet/WebFlux và integration tests qua raw Bearer.

### 18.5. AS HTTP 200 active=false là dependency success

Metric và trace phải ghi AS call success, token invalid. AS HTTP 401 vì caller credential sai thuộc integration failure, không thuộc end-user insufficient_scope.

### 18.6. Safe exception reporting

Không log nguyên HTTP header, introspection POST body, Client secret hoặc stacktrace chứa token. Chỉ ghi category, static AS ID, request ID/trace ID, status và bounded duration.

## 19. Retry, circuit breaker, bulkhead và backpressure

### 19.1. Phân nhóm lỗi có thể retry

| Outcome | Retry? | Giải thích |
|---|---|---|
| AS active=false | Không | Authoritative token invalid |
| Valid token thiếu scope | Không | Thay AS call không đổi grant |
| HTTP 401/403 caller credential | Không tự retry nhiều lần | Cần sửa config/rotate secret |
| HTTP 429 | Có thể bounded theo Retry-After/capacity | Tránh vượt AS quota |
| HTTP 500/502/503/504 | Có thể bounded | Nếu còn budget |
| Connect/read timeout | Có thể bounded | Nhưng AS overload dễ gây retry storm |
| TLS trust error | Thường không | Không cố bypass TLS hoặc route tùy tiện |
| Invalid AS JSON | Không blindly retry | Cần contract alert |
| Circuit open | Không gửi remote | Fail closed nếu không có verified cached state |

### 19.2. Circuit breaker

Circuit breaker có thể mở khi tỷ lệ dependency failures cao. Khi open, RS không gọi AS mới; tokens chưa có cached verified state phải bị từ chối theo **validation unavailable**, không được nhận principal mặc định.

### 19.3. Bulkhead

Giới hạn concurrent AS introspection requests/tenant/AS pool. Một attacker có thể gửi vô số random unique tokens → cache miss cho tất cả; single-flight per token không giúp unique-token flood.

### 19.4. Retry storms

Nếu 100 RS replicas cùng retry 3 lần khi AS HTTP 503, request rate tới AS có thể tăng mạnh. Dùng jitter backoff, max attempts, circuit/bulkhead, global quotas và load shedding.

### 19.5. Backpressure trong WebFlux

Reactive code có thể xây unbounded queues khi AS slow. Dùng concurrency limits và bounded wait, cancel đúng khi Client deadline kết thúc; không block event loop.

### 19.6. Không nhập retry policy với HTTP client response 403

Một Client gặp 403 insufficient_scope không nên tự refresh token vô hạn hoặc spam AS; đó là authorization policy, không phải transient infra failure.

## 20. Introspection positive cache: performance vs security

### 20.1. Cache dùng để làm gì?

RS tái sử dụng **đã xác minh active/metadata** trong một khoảng ngắn để giảm latency và AS load. Cache có thể nằm ở application/in-memory, shared cache hoặc gateway; vị trí nào cũng cần security controls riêng.

### 20.2. Phương trình giới hạn TTL

~~~text
positiveTTL = max(0, min(
    configuredPositiveMaxTTL,
    tokenExpiration - now - safetyMargin,
    approvedRevocationLagBudget
))
~~~

Đây là mô hình, phải thực thi đúng khi exp thiếu/không hợp lệ, overflow và Clock drift. Nếu không có exp contract, không tự dùng một TTL tùy ý dài.

### 20.3. Hard TTL, không sliding vô hạn

Nếu cache expireAfterAccess kéo dài sau mọi request, hot token có thể giữ authority cũ sau revoke không giới hạn. Dùng **hard security freshness deadline** từ lần verified introspection; cache eviction policy có thể độc lập nhưng không kéo dài hard TTL.

### 20.4. Positive cache và negative cache

- Positive cache: chỉ lưu state đã được AS xác minh đủ profile.
- Negative cache: có thể ngắn, có giới hạn khi AS authoritative active=false; cân nhắc token reuse/AS state changes.
- **Không negative-cache AS outage/timeout như active=false**.
- Không cache response 401/403 của AS caller thành invalid-token state của Client.

### 20.5. Cache entry không đồng nghĩa authorization allow

Một cached principal có orders:read vẫn phải qua required scope và tenant/ownership/domain checks ở request hiện tại. Policy version change có thể yêu cầu invalidate/re-map cached authorities.

### 20.6. Cache storage và memory

Giữ entry nhỏ, bounded size và eviction; xem raw token có bị lưu làm key trong heap dump/diagnostics không. HMAC-derived opaque fingerprint làm key có thể giảm raw token exposure nhưng vẫn là sensitive correlation material; không log fingerprint. Mọi cache data chứa PII/scopes cần TTL/RBAC/compromise review.

### 20.7. Distributed cache

Shared cache giúp hit ratio nhưng tăng network hop, compromise blast radius và tenant/AS key-mixing risk. Không mặc định Redis là tốt hơn local Caffeine; chọn theo QPS/TTL/risk và test cache outage policy.

## 21. Cache key partitioning và authority isolation

### 21.1. Bad key

~~~text
Bad:
  key = sub
  key = client_id
  key = tenant_id

Problem:
  T1: same sub, scope=orders:read orders:cancel
  T2: same sub, scope=orders:read
  T2 may inherit T1 cancel permission.
~~~

### 21.2. Một cấu trúc key có kiểm soát

~~~text
tokenFingerprint = HMAC-SHA256(cacheKeySecret, rawOpaqueToken)

cacheKey = unambiguousEncode(
    trustedASIdentity,
    rsIntrospectionCallerIdentity,
    resourceAudience,
    tokenProfileVersion,
    policyMappingVersion,
    tokenFingerprint
)
~~~

Tất cả context fields phải từ trusted config/validated routing, không từ arbitrary request header. HMAC key phải được bảo vệ và rotate theo kế hoạch, không đưa fingerprint/token vào logs, traces hay metrics labels.

### 21.3. Two-token isolation tests

T1 và T2 cùng sub nhưng khác scopes: T2 không được lấy cancel từ T1. Cùng Client khác tenant/AS cũng không được chia sẻ attributes hoặc authorities.

### 21.4. Single-flight

Nhiều requests cùng token và cache miss đồng thời có thể gom một remote introspection load **trên một instance**, tránh stampede. Test cancellation, leader timeout, followers và không chia sẻ response giữa cache keys khác nhau.

### 21.5. Multi-replica limitations

Single-flight local không coalesce trên cả cluster. 20 replicas cùng cold cache vẫn có thể tạo 20 AS calls. Dùng AS capacity planning, jitter, bounded retries, cautious shared cache nếu cần.

### 21.6. Cache invalidation theo trust events

Secret compromise, policy mapping change, audience change, AS migration hoặc revoke campaign có thể cần invalidating affected partitions. Không dựa mãi vào TTL khi risk level cao; xây targeted purge/flush runbook.

## 22. Revocation propagation và kiểm tra bounded stale acceptance

### 22.1. Timeline minh họa

~~~text
t=0   AS introspection: active=true, scope=orders:cancel.
      RS caches positive entry for hard TTL 6 seconds.
t=2   AS revokes token.
t=3   RS cache hit may still allow cancel under approved risk budget.
t=6   Cache entry expires.
t=7   New request must introspect.
      AS active=false -> RS denies; no domain side effect.
~~~

Đây là accepted eventual consistency **chỉ khi** security risk budget cho phép. Endpoint high-risk có thể yêu cầu no cache hoặc shorter TTL.

### 22.2. Đừng hứa revoke tức thời nếu cache vẫn bật

SLA/UX và incident runbook phải ghi rõ worst-case propagation delay và cache flush strategy. Test fake Clock/Ticker để đo sau hard TTL. Không coi AS revoke API success là bằng chứng mọi RS đã ngừng ngay.

### 22.3. Scope downgrade khác revoke toàn token

AS có thể thay permissions hoặc issue token mới theo grant policies. Một token cũ đã phát hành có thể tiếp tục mang scopes cũ cho đến expiration/revocation. Muốn giảm quyền sớm phải có AS revoke hoặc RS policy/data-level check tương ứng.

### 22.4. High-risk operations

Đối với money transfer, key rotation, account deletion, export dữ liệu, cân nhắc fresh introspection hoặc additional authorization controls, vì risk of stale grant có thể cao.

### 22.5. Outage sau cache hết hạn

AS không truy cập được tại t=7 → không fresh verified state. Không kéo dài stale cache để phục vụ high-risk request. Fail closed, báo validation unavailable.

### 22.6. Bắt buộc đo revoke lag

Chạy synthetic revoke probes trong staging/prod-approved test tenant, đo thời gian từ AS revoke đến RS denial, so với chính sách. Không dùng production customer token hoặc lộ raw token trong test artifacts.
## 23. Secret management và credential rotation ở production

Introspection Client credentials là **machine credentials của RS**, không phải token mà API Client gửi. Việc lộ chúng có thể cho attacker dò introspection metadata hoặc lợi dụng permissions của caller theo AS policy.

### 23.1. Nguồn secrets ưu tiên

- Cloud secret manager/enterprise vault với workload identity và RBAC.
- Kubernetes Secret được mã hóa khi lưu trữ (encryption at rest) và giới hạn RBAC; không mặc định Secret base64 là encryption.
- CSI Secret Store hoặc sidecar injector nếu platform phù hợp.
- Short-lived Client authentication credentials/certificates khi AS hỗ trợ.

### 23.2. Không commit secrets vào Git

Tránh:

~~~yaml
# ANTI-PATTERN — NEVER COMMIT
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-secret: "real-production-secret"
~~~

Đúng hướng: placeholder/env hoặc secret mount, giá trị được secret manager cấp sau deploy.

### 23.3. Phạm vi truy cập

- Runtime chỉ có quyền đọc secret của chính service và môi trường.
- CI/CD deployer không mặc nhiên được xem secret plaintext nếu có phương thức reference.
- Không cho developer bất kỳ export prod Secret hoặc mở Actuator env/configprops.
- Debug/heapdump/logging không capture secrets.
- Audited access và rotation SLA cho credential.

### 23.4. Hot reload vs rolling restart

Nếu ứng dụng đọc secret tại startup, rotate cần rolling restart hoặc mechanism reload có test. Không giả định thay Kubernetes Secret mount/env là mọi running Java process tự refresh credential; env thường cố định từ lúc process start.

### 23.5. Rotation playbook

~~~text
Provision new secret at AS
 -> grant temporary overlap if AS supports
 -> update secret manager version
 -> deploy canary RS replica
 -> verify introspection caller success/failure metrics
 -> roll remaining replicas
 -> revoke old secret
 -> check old secret no longer works
 -> remove old copies/support artifacts
~~~

Nếu AS không hỗ trợ overlap, cần quy trình cutover với rollback/short outage budget rõ.

### 23.6. Emergency secret compromise

- Cô lập nguồn rò và quyền truy cập telemetry/CI.
- Rotate hoặc revoke RS caller credentials.
- Xem có access tokens/refresh tokens nào cũng lộ, cần revoke riêng.
- Kiểm cache positive còn lưu verified token state và AS caller trust domain.
- Theo dõi AS unauthorized caller attempts, phê duyệt incident communications.

### 23.7. Configuration fingerprint không thay access control

Ghi secret version/reference ID có kiểm soát để biết rollout nào đang dùng secret mới; không công bố hash của low-entropy secrets hoặc metadata đủ để tấn công offline.

## 24. Kubernetes deployment baseline cho Resource Server

Kubernetes không tự cung cấp OAuth security. Nó giúp triển khai workload với liveness/readiness, secret injection, NetworkPolicy và controlled rollout.

### 24.1. Deployment skeleton

~~~yaml
# MINIMAL ILLUSTRATION: adapt API server, namespace and platform controls.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      # Set automountServiceAccountToken according to actual
      # workload identity integration; avoid needless mounting.
      containers:
        - name: orders-api
          image: registry.example.vn/orders-api@sha256:REPLACE_WITH_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH_INTROSPECTION_URI
              value: https://auth.internal.example.vn/oauth2/introspect
            - name: OAUTH_RS_CLIENT_ID
              value: orders-resource-server
            - name: OAUTH_RS_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "1500m"
              memory: 768Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

Mẫu này **không tự chạy ở mọi cluster**: image digest là placeholder, readOnlyRootFilesystem có thể yêu cầu các emptyDir mounts cho writable directories, serviceAccount/RBAC và probes phải phù hợp app. Không có Secret object thật trong bài.

### 24.2. Không hardcode secret value

secretKeyRef chỉ là reference; Secret vẫn cần encryption-at-rest, RBAC và lifecycle/rotation. Nếu dùng CSI/Vault/workload identity, thay cách inject theo platform security policy.

### 24.3. Probes không nên gọi AS mỗi lần

- **Liveness:** app process vẫn sống và xử lý event loop/thread pool; không nên phụ thuộc AS khỏe để tránh restart storm khi AS outage.
- **Readiness:** Pod sẵn sàng phục vụ request theo local prerequisites. Việc có cần kiểm AS dependency health phải được cân nhắc để tránh toàn bộ pool unready khi AS tạm lỗi.
- **Startup:** ứng dụng hoàn tất init cần thiết trước khi liveness/readiness hoạt động.

Nếu AS đang down, những requests cần fresh introspection sẽ fail closed; việc restart 100% Pods không giải quyết AS.

### 24.4. Health endpoint security

Expose liveness/readiness chỉ tới kubelet/internal plane; không public full health details hoặc Actuator environment/config properties. Đối với nhiều SecurityFilterChains, đảm bảo /actuator/** không accidental permitAll.

### 24.5. PodDisruptionBudget và topology spread

Phân bổ replicas across zones/nodes và PDB phù hợp availability goals. Một cluster chỉ có một node không thể đạt multi-zone availability dù có 3 Pods.

### 24.6. NetworkPolicy / service mesh

NetworkPolicy có thể giới hạn pod ingress/egress theo labels/namespaces/IP, nhưng Kubernetes NetworkPolicy chuẩn **không match FQDN**. Nếu AS external, dùng egress gateway, firewall, CNI policy hoặc service mesh hỗ trợ domain-based allowlist; test DNS/TLS trust.

### 24.7. CPU/memory limits

Authentication path có thể tăng CPU/memory khi bị flood random tokens hoặc chậm AS. Load test heap, thread pool, HTTP connection pool, pending retries và tracing exporter queues; giá trị resources trong YAML chỉ minh họa.

## 25. API Gateway, CORS, WAF và forwarded headers

### 25.1. Bảo vệ cả external và internal paths

Không dựa duy nhất vào Gateway scope check nếu backend RS có thể bị gọi trực tiếp. RS phải enforce đúng token/profile/domain policy trừ khi có documented, authenticated trusted-proxy architecture với bảo đảm không bypass.

### 25.2. Authorization header forwarding

Gateway phải truyền Authorization header theo chính sách, không log value và không inject arbitrary Bearer string. Tránh header ambiguity, duplicate Authorization và case-sensitive sanitizer bị bỏ qua.

### 25.3. Forwarded identity headers

Nếu Gateway gửi X-User, X-Tenant hay X-Scope, RS chỉ tin chúng khi có mTLS/authenticated hop và stripping/replacement từ proxy; Internet Client tự gửi cùng header phải bị loại. Ưu tiên RS xác minh token độc lập nếu khả thi.

### 25.4. CORS không phải authentication

Browser preflight OPTIONS có thể không gửi Bearer token; CORS phải đúng origin/method/headers nhưng không cấp access. Không mở Access-Control-Allow-Origin:* kết hợp credentials một cách không hợp lệ hoặc làm lộ resource qua misconfig.

### 25.5. 401/403 và WWW-Authenticate

Nếu frontend cần đọc WWW-Authenticate ở cross-origin response, CORS có thể cần Access-Control-Expose-Headers: WWW-Authenticate. Không đặt raw token/sensitive scopes vào error challenge; test browser behavior thay vì chỉ curl.

### 25.6. WAF 403 khác Spring 403

Một HTTP 403 có thể đến từ WAF/IP allowlist/CSRF/tenant domain. Observability phải phân biệt denial_source và request ID, không gắn mọi 403 thành insufficient_scope.

### 25.7. Cache-Control cho protected responses

Đảm bảo shared proxies không cache/mix private object responses của users/tenants. Cache-Control policy nên phù hợp tính nhạy cảm, không để Gateway cache 200/403 theo URL bỏ qua Authorization.

### 25.8. Redirect, URL và token leakage

Không nhận access_token trong URL query nếu API profile yêu cầu Authorization header; query tokens dễ bị log vào analytics/referrer/proxy. Tránh redirect từ HTTP sang HTTPS sau khi token đã xuất hiện trong cleartext.

## 26. Logging và distributed tracing không lộ credentials

Một cấu hình production an toàn phải giúp debug mà không sao chép access tokens.

### 26.1. Safe structured event

~~~json
{
  "event": "oauth2_validation",
  "service": "orders-api",
  "route_template": "/api/orders/{id}",
  "request_id": "req-27af",
  "validation_outcome": "valid",
  "authorization_outcome": "deny",
  "deny_reason": "missing_required_scope",
  "policy_version": "orders-v4",
  "http_status": 403
}
~~~

### 26.2. Tuyệt đối tránh

~~~text
Authorization: Bearer <raw token>
Authorization: Basic <RS Client credential>
http.request.body: token=<raw token>
http.response.body: {full introspection JSON}
access_token=<token> in URL/query/log/trace
refresh_token, DPoP proof or private key
full user email, tenant membership list, customer record ID
~~~

### 26.3. Không ghi token fingerprint thành metric label

HMAC-derived token fingerprint có thể là internal cache key, nhưng vẫn là stable correlator và high-cardinality. Không đưa vào tracing, Prometheus labels hoặc dashboard URL.

### 26.4. W3C traceparent và baggage

traceparent là correlation metadata, không là user authentication. Incoming baggage/tracestate từ Client là untrusted; không propagate access token/user email/tenant grants qua baggage tới AS hoặc vendors.

### 26.5. Bộ metric tối thiểu

| Signal | Mục tiêu |
|---|---|
| auth.validation.outcomes | valid/invalid/unavailable theo route/service |
| auth.authorization.denied | missing_scope/tenant/owner |
| introspection.http.latency | AS p50/p95/p99 |
| introspection.http.errors | timeout, 429, 5xx, TLS, caller auth |
| introspection.cache.hit_ratio | Cache effectiveness và AS load |
| introspection.cache.expired | Fresh verification nhu cầu |
| bulkhead.rejected | Saturation |
| circuit.open | Dependency health |
| API HTTP p95/p99 | User-visible SLO |
| revoked-token probe lag | Freshness/revocation compliance |

Metric names là đề xuất nội bộ, không mặc định Spring/OTel tạo sẵn. Gắn route templates và stable low-cardinality dimensions; không label theo raw token/user/tenant ID.

### 26.6. Sampling không thay metrics

Trace sampling có thể bỏ nhiều 401/403, nên aggregate counters/histograms phải độc lập và đầy đủ mức được thiết kế. Security audit data có pipeline và retention riêng, không coi sampled traces là audit record hoàn chỉnh.

### 26.7. Collector và APM vendor

Disable capture sensitive headers/bodies **từ source**; collector sanitize là defense-in-depth. Nếu token từng vào SDK buffer/collector/vendor, UI masking không xóa được copies. RBAC, retention, region, export audit và incident purge procedure phải được định nghĩa.

## 27. Capacity planning: AS QPS, cache và burst

### 27.1. Mô hình đơn giản

Giả sử Resource API nhận R requests/second và tỉ lệ cache miss là m:

\[
Q_{\mathrm{AS}} \approx R \times m
\]

Đây là xấp xỉ nếu mỗi miss tạo đúng một AS call. Retry, concurrent duplicate misses và multi-replica cold starts làm AS QPS thực có thể lớn hơn.

### 27.2. Ví dụ số liệu

~~~text
API request rate: 2,000 requests/s
Verified cache hit ratio: 90%
Cache miss ratio: 10%

Estimated introspection: ~200 AS requests/s
If each miss retries once:
  worst-case AS calls could approach ~400/s
  during transient errors, before limits/circuit apply.
~~~

Nên capacity-plan theo p95/p99/burst, không chỉ average. Với token spray tỉ lệ cache hit có thể gần 0, khiến AS load tăng tới số request được phép vào auth pipeline.

### 27.3. Concurrency Little's Law (xấp xỉ)

~~~text
In-flight AS calls ≈ AS QPS × average AS response seconds

200 calls/s × 0.15 s ≈ 30 concurrent calls
~~~

Khi latency lên 1 giây, in-flight có thể tăng ~200 nếu QPS chưa bị giới hạn. Dùng connection pool/bulkhead/deadline, không tăng unbounded thread pool.

### 27.4. Cold start / rolling deployment

Một rollout đồng thời nhiều replicas làm local caches rỗng, AS introspection QPS tăng ngay. Dùng gradual rollout, canary, connection pool warmup có kiểm soát; không pre-introspect user tokens từ log.

### 27.5. Cache churn và token entropy

Nếu nhiều short-lived unique tokens, cache hit thấp và churn cao; cache size lớn không chắc giúp. Đo unique-token rate một cách aggregate, không log token IDs để đếm.

### 27.6. Rate limit trước AS

Gateway có thể hạn chế per-IP/Client requests trước khi RS cần introspect, nhưng đừng tin unverified client_id từ token/raw request để xác thực quota. Multi-layer rate limiting + circuit breaker bảo vệ AS khỏi token spray.

### 27.7. SLO budget

SLO cho API latency/availability phải tách:
- Cache-hit traffic.
- Cache-miss traffic.
- AS dependency availability.
- Security denial traffic (401/403 không mặc định là server failure).
- Validation unavailable do AS outage.

## 28. Canary rollout, blue/green và policy migration

### 28.1. Vì sao cần rollout từng phần?

Sai audience, client secret, route matcher, truststore hoặc timeout có thể khiến toàn bộ requests 401/403/5xx. Canary giảm blast radius và cung cấp telemetry cho rollback.

### 28.2. Trình tự đề xuất

1. Đóng băng versioned security config và AS–RS contract.
2. Chạy unit/policy/AS HTTP stub tests.
3. Triển khai một replica/canary với đúng production-like AS trust.
4. Synthetic probe token hợp lệ, token inactive, wrong scope/audience.
5. So các signals 401 invalid, 403 missing_scope, AS errors và p95 với baseline.
6. Tăng traffic theo từng bước khi guardrails pass.
7. Theo dõi cold-cache QPS, connection pools, auth errors và memory.
8. Kết thúc rollout rồi revoke old creds theo rotation plan.
9. Nếu lỗi, rollback cả code/config/policy và xem cache invalidation.

### 28.3. Policy migration cần phối hợp AS

Ví dụ orders:write cũ không còn đủ cancel; API mới yêu cầu orders:cancel. Nếu AS chưa cập nhật Client allowed/granted scopes, 403 sẽ tăng. Không giải quyết bằng tự map mọi write→cancel; cần documented rollout/consent/grants migration.

### 28.4. Backward compatibility có thời hạn

Nếu cần overlap policies, quyết định rõ sunset date và người chịu trách nhiệm. Một permissive compatibility rule kéo dài vô hạn có thể làm mất mục tiêu least privilege.

### 28.5. Rollback không được bypass security

Rollback giúp trở lại known-good policy nhưng không được bật permitAll hoặc bỏ audience validation. Chuẩn bị last-known-good artifact/version đã được security review.

## 29. Liveness, readiness và degraded mode khi AS outage

### 29.1. Định nghĩa ba health layers

| Layer | Câu hỏi | Cách xử lý |
|---|---|---|
| Liveness | JVM/WebFlux thread/event-loop còn đáp ứng? | Không restart vì external AS outage |
| Readiness | Pod đủ local prerequisites để nhận traffic? | Theo traffic and reliability policy |
| Dependency health | AS/DB/cache có đáp ứng không? | Metrics/alerts và load shedding |

### 29.2. Khi AS downtime

Nếu RS có verified positive cache entries còn TTL, một số requests có thể vẫn pass. Cache misses/expired tokens không thể xác minh mới và phải fail closed. Readiness toàn fleet phụ thuộc policy; đừng làm tất cả Pods unready chỉ vì AS down rồi tạo cascading outage.

### 29.3. External dependency health probe phải có limits

Không gửi real production tokens trong health checks. Probe AS connectivity/caller authentication nếu có contract an toàn, rate-limit, không query quá thường xuyên. Một health check token trong code/config cũng là secret nếu có thể cấp quyền.

### 29.4. App start với AS unavailable

App có thể start ở degraded state với authn fail closed, hoặc fail startup nếu initialization cần trusted config/credential. Quyết định theo reliability model; **không** mặc định permitAll khi AS unreachable.

### 29.5. Hysteresis và alert thresholds

Để tránh readiness flapping, dùng stable thresholds/circuit state theo policy. AS health recovery không được làm RS chấp nhận một token chưa verify.

### 29.6. Planned AS maintenance

Phối hợp capacity/failover windows, thông báo ảnh hưởng, giảm cold-cache rollout và kiểm degrade-mode behavior trong staging trước bảo trì.

## 30. Backup, disaster recovery và operational boundaries

### 30.1. Tách RS khỏi AS security database

RS có thể lưu verified cache ngắn hạn; authoritative token state nằm tại AS. Không tự dựng local long-lived token database nhằm thay AS mà không có thiết kế trust/revocation cụ thể.

### 30.2. AS disaster recovery

- Có HA AS endpoints và replica data consistency strategy.
- Đồng bộ revocation state/Client registration giữa regions.
- TLS trust và caller auth hoạt động ở failover region.
- Thử failover trước khi xảy ra sự cố.
- Không redirect introspection bearer token tùy tiện sang region không nằm trong allowlist.
- Đặt DR RPO/RTO và security rollback expectations.

### 30.3. Secrets DR

Nếu secret manager unavailable, RS đang chạy có thể còn credential trong memory; fresh Pods có thể không khởi động. Cần availability strategy cho secrets, rotation audit và recovery, không copy plaintext secrets vào Git/config maps.

### 30.4. Cache trong DR

Một shared cache failover có thể làm lộ cross-region/tenant data nếu key partition không chuẩn. Cache invalidation/hard TTL phải giữ nguyên qua DR; không cho long stale entries sống lại sau restore.

### 30.5. Telemetry DR

Khi APM/Collector bị lỗi, RS vẫn phải enforce authentication và authorization. Exporter queues cần bounded, dropped telemetry được báo metrics, không để trace exporter block request pipeline.

### 30.6. Thử nghiệm restore

Test config/secret rehydration, AS caller auth, token active/invalid, current audience, cache expiry và default deny, không chỉ test Pod lên 200 tại /health.
## 31. Release gates: không đưa cấu hình vào production nếu chưa test

Một môi trường staging giống production phải xác minh cả **authentication** và **authorization** với AS stub/staging, TLS, policy, caching và error mappings.

### 31.1. Phân loại bộ test

| Test layer | Tại sao cần |
|---|---|
| Unit policy | Exact scopes, AND/OR, audience/exp, tenant/owner rules |
| Spring Security Web/MockMvc | Request matcher, CSRF, 401/403, method-security enforcement |
| Raw Bearer integration | Đi qua filter và OpaqueTokenIntrospector thật/fake có kiểm soát |
| AS HTTP contract | POST form, caller auth, RFC 7662 active/scope metadata conversion |
| AS staging | Issuance/grant/real caller trust/rotate/revoke |
| Resilience/chaos | Timeout/TLS/5xx/429, retry, breaker, cache hard TTL |
| Deployment E2E | Gateway route, production-like TLS/network/secrets |
| Load/security | Introspection QPS, unique-token flood, cache stampede, tenant isolation |
| Observability | No raw token/Client secret in traces/logs, correct error taxonomy |

### 31.2. Golden positive path

~~~text
AS active=true, aud=orders-api, exp=future,
scope=orders:read, tenant=alpha
GET /api/tenants/alpha/orders/123 (owned)
=> HTTP 200 and expected data
~~~

### 31.3. Negative controls

~~~text
No Authorization:
  protected GET -> 401

AS active=false:
  protected GET -> 401 invalid_token

Valid but wrong audience:
  protected GET -> reject as invalid for RS

Valid but only read scope:
  POST cancel -> 403 insufficient_scope

Valid scope but tenant mismatch:
  protected GET -> 403/404, no cross-tenant data

AS timeout, cache miss:
  no verified principal; fail closed
~~~

### 31.4. Vì sao 403-only test nguy hiểm?

Một POST test có thể trả 403 do CSRF chưa hợp lệ, không do thiếu scope. Với Spring test cần CSRF fixture đúng hoặc stateless profile được review, positive control có cancel scope pass. Kiểm service/DB side effects.

### 31.5. Expiration boundaries

Test now trước exp, đúng exp và sau exp; claim thiếu/sai kiểu/giá trị lớn, Clock drift. Không dùng fixed timestamp tình cờ hết hạn sau vài tháng khiến CI flaky.

### 31.6. AS caller credential failures

Mock AS trả HTTP 401/403 khi RS dùng wrong client credentials. Test fail closed, không gắn end-user insufficient_scope; alert đúng dependency failure class và không leak credentials.

### 31.7. Reject raw debug instrumentation

Chạy synthetic token/secret canary, assert không xuất hiện trong logs, spans, traces, vendor exporter payload, CI logs và errors. Nếu có secret, block release.

## 32. Pre-production AS contract và synthetic smoke test

### 32.1. Một AS stub phải cho đúng profile

~~~json
{
  "active": true,
  "sub": "test-subject",
  "client_id": "test-client",
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Dùng synthetic token và test-only AS credentials. Fixed exp năm 2100 chỉ để test parsing, **không** định hướng token lifetime production.

### 32.2. Kiểm request outbound

- RS gửi POST tới đúng introspection URI.
- Body là application/x-www-form-urlencoded với token value và optional token_type_hint.
- Caller authentication theo AS contract.
- TLS host/certificate validation ở integration suite.
- Content-Type và response limit hợp lệ.
- Redirect không dẫn token/credentials ra host lạ.
- HTTP status 200 + active=false được phân biệt HTTP 200 + active=true.

### 32.3. Khi scope mapping khác mong đợi

Spring Security thường tạo SCOPE_ authorities từ scope string. Một custom mapper có thể quên conversion hoặc cấp role quá rộng. Test thực với Spring introspection adapter; không chỉ test mockOpaqueToken/opaqueToken injection vì helper bỏ qua mapping từ AS JSON.

### 32.4. Token type and audience profile

AS HTTP 200 active=true nhưng aud=payments-api phải fail ở orders-api, dù scope=orders:read. Refresh/ID token không được làm access token tại RS. Test token class nếu AS có profile metadata để phân biệt.

### 32.5. AS HTTP transport errors

Mock AS 429, 500, 503, bad JSON, timeout, TLS mismatch và caller HTTP 401. Mỗi case phải chứng minh không principal mới, no business side effects và đúng typed dependency outcome.

### 32.6. Scope policy migration smoke

Nếu release đổi orders:write→orders:cancel cho POST cancel, staging phải có token cũ/mới giả lập, test đúng denied/allowed behavior trước khi deploy; không tự suy backward compatibility.

### 32.7. Synthetic prod probe giới hạn

Nếu tổ chức cho phép automated smoke test ở production, dùng dedicated test Client/tenant và minimal grants, fixed allowlisted endpoints, không gây mutation thật, rate limit thấp, audit rõ và không lưu test token trong telemetry. Bảo đảm test grants không truy cập customer records.

## 33. Runbook: tăng 401 Unauthorized sau deploy

### 33.1. Mục tiêu

Phân biệt lỗi Client token từ lỗi RS config/AS response mà không cần raw token.

### 33.2. Các bước điều tra

1. Xác định affected routes/regions/policy version.
2. Kiểm Gateway có truyền Authorization header không.
3. Xem validation outcome: missing/malformed/inactive/expired/wrong_audience.
4. Nếu AS caller HTTP 401/403, kiểm secret version/rotation và AS caller permissions.
5. Nếu AS HTTP 200 active=false, điều tra Client grant, token issuance, revoke campaign, token class.
6. Nếu wrong_audience tăng, kiểm AS audience issuance và RS expected resource config.
7. Nếu expired tăng, kiểm AS token lifetime và host Clock drift.
8. Kiểm release config checksum không secret và rollout cohort.
9. Reproduce bằng synthetic token trên staging.
10. Không log/in token thật để debug, chỉ dùng request ID/traces safe.

### 33.3. Signature: AS caller credentials hỏng

~~~text
Before deploy:
  AS introspection HTTP 200
  RS protected requests mostly success

After deploy:
  AS introspection HTTP 401
  Validation unavailable / caller_unauthorized
  Client protected requests fail closed
~~~

Đây là **RS→AS machine authentication failure**, không chứng minh mọi user tokens invalid. Roll back secret version/rotate theo approved playbook, không disable authentication.

### 33.4. Signature: token active=false

~~~text
AS HTTP 200 rate normal
AS response active=false rate rises
401 invalid_token rises
AS network p95 remains normal
~~~

Xem token revoke, Client gửi wrong token class/old tokens, AS policy hoặc issuer routing.

### 33.5. Không dùng 401 rate đơn độc làm SLO outage

Nhiều random invalid tokens từ scanners làm 401 tăng, nhưng API vẫn enforce security đúng. Dùng availability error budget định nghĩa rõ 5xx, validation_unavailable và synthetic success paths.

## 34. Runbook: 403 sau policy rollout và tenant isolation

### 34.1. Khi thiếu scope tăng đột biến

- Xem policy version mới và route matcher ordering.
- So AS scopes được phát và required scopes của endpoint.
- Test AND/OR, exact SCOPE_ authorities, method-security enabled.
- Kiểm Client registration/grants có được cập nhật.
- Kiểm cached principal mapping version/invalidation.
- Không tự cấp rộng hơn chỉ để giảm số 403.

### 34.2. Khi domain denial tăng

- Scope check pass hay fail?
- Verified tenant/membership claims có đổi?
- Domain repository còn tenant-filtered query?
- Owner/delegation policy có thay?
- Response 403/404 có lộ object existence?
- Có đường alternate API action bỏ object authorization không?

### 34.3. 403 không chỉ đến từ Spring scope

WAF, CSRF, Gateway IP ACL và CORS có thể khiến frontend nhìn thấy 403/preflight failure. Phân biệt deny source qua safe trace/request ID và test positive control.

### 34.4. Khắc phục

Nếu bug nằm ở policy mapping, rollback to known-good version hoặc roll forward với reviewed corrective rule. Không bỏ audience check, không dùng authenticated thay required scope.

### 34.5. Verification

Test token read-only, write-only, cancel-only, wrong audience, wrong tenant/owner và no side effects ở denied writes. Theo dõi metrics theo route template và rule ID, không theo raw token.

## 35. Runbook: AS outage, throttling và cache pressure

### 35.1. Biểu hiện

~~~text
AS timeout/HTTP 429/5xx rises
RS validation_unavailable rises
cache_miss traffic is most affected
API p95/p99 increases
invalid_token rate may remain stable
~~~

### 35.2. Hành động theo thứ tự

1. Phân loại AS DNS/TLS/latency/rate limit/caller credentials.
2. Xác định scope vùng ảnh hưởng (one AS, one region, one RS caller, all tenants).
3. Kiểm retry amplification/circuit breaker/Bulkhead/connections.
4. Giảm unnecessary cache misses/token spray bằng rate limits nếu có thể.
5. Cho AS scale/failover theo documented HA policy.
6. Chỉ dùng verified cache entries **còn hard TTL và exp**, không gia hạn stale.
7. Xem health probe có tạo restart storm không.
8. Đừng nâng max positive cache TTL khẩn cấp vượt revoke-lag budget.
9. Đo recovery: AS HTTP latency, error rate, cache hit/miss và RS request success.
10. Ghi incident timeline và regression chaos tests.

### 35.3. Lựa chọn fail closed

Request không có verified state còn hạn phải không được thực thi; API có thể trả 503 theo custom error mapping, không tự 403 thiếu scope hoặc tạo fallback principal.

### 35.4. Nếu token spray là nguyên nhân

Nhiều random unique tokens khiến cache miss ~100%; single-flight không giúp. Bảo vệ bằng ingress quotas/AS-specific bulkhead, bounded rejections và deny invalid tokens. Không log raw tokens để xác định scanner.

### 35.5. Recovery validation

AS trở lại healthy chưa đủ; kiểm revoked/expired tokens đang bị reject, cache policy không bị tăng TTL, Client retries không tạo second wave và RS caller secret hợp lệ.

## 36. Runbook: token hoặc Client secret rò qua telemetry

### 36.1. Rủi ro

Một middleware HTTP debug ghi Authorization: Bearer hoặc form POST /introspect khiến token vào APM/Collector, CI logs hoặc support exports. Một RS caller Basic secret leak có thể cho attacker truy cập AS introspection theo quyền caller.

### 36.2. Đường rò giả định

~~~mermaid
flowchart LR
    A["RS outbound introspection"] --> B["HTTP body/header capture"]
    B --> C["APM SDK buffer"]
    C --> D["Collector exporter queue"]
    D --> E["Vendor raw trace storage"]
    E --> F["Dashboard/support export"]
~~~

### 36.3. Trình tự xử lý

1. Dừng producer capture/sanitize code ngay.
2. Hạn chế quyền truy cập các sinks và chặn exports không cần thiết.
3. Tìm exposure window và token/secret **class**, không đưa raw values vào ticket.
4. Đánh giá revoke/rotate access/refresh tokens, RS caller secrets/private keys theo mức lộ.
5. Xem RS cached revocation lag và APIs chịu ảnh hưởng.
6. Inventory SDK buffers, queues, dead-letter, vendor storage, backups và exports.
7. Purge theo quyền/retention với transparency về immutable/legal-hold limitations.
8. Dùng synthetic canaries kiểm nguồn capture và mọi sinks sau fix.
9. Đưa tests vào CI và review access logs/vendor policies.
10. Document incident owner, containment, credential rotation và verification.

### 36.4. Dashboard masking không phải purge

Che nội dung trên UI không chắc đã xóa khỏi raw storage, exporter queues hoặc backups. Ưu tiên never collect ngay từ app/HTTP instrumentation; collector sanitization là defense-in-depth.

### 36.5. Không biến incident thành lý do tắt auth

Nếu RS caller secret bị leak, rotate theo plan; không cho token pass mà không introspect chỉ vì AS Client credential phải thay. An toàn và availability cần được xử lý riêng.

## 37. Ba case study production: cấu hình sai và hậu quả

### 37.1. Case A — token payments-api được chấp nhận ở orders-api

**Bối cảnh:** AS có nhiều resources, cùng phát scope tên read. Orders RS chỉ kiểm active=true và SCOPE_orders:read, bỏ aud.

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

**Sai:** RS coi token dành payments-api là hợp lệ cho orders-api. Đây là cross-resource token use, có thể dẫn tới unauthorized API access nếu grants mâu thuẫn.

**Khắc phục:** AS–RS contract yêu cầu aud chứa orders-api; strict wrapper kiểm aud trên mọi fresh introspection, cached state cũng gắn target resource và không thể reuse từ payments-api. Test token đúng scope nhưng aud sai phải reject. Không dùng scope name trùng làm bằng chứng resource identity.

**Bài học:** AS active=true là một phần của authentication, không thay validation profile; audience là boundary.

### 37.2. Case B — AS outage, app gia hạn cache và token đã revoke vẫn hủy đơn

**Bối cảnh:** RS cache active=true và orders:cancel 10 giây. AS revoke token sau 2 giây, rồi AS outage. Implementation dùng stale-while-revalidate không có hard security deadline.

~~~text
t0  AS active=true, orders:cancel. RS caches.
t2  AS revokes.
t10 AS unavailable; RS extends stale cache.
t30 Request POST cancel still accepted.
~~~

**Sai:** Bảo đảm revocation lag 10 giây bị phá vỡ. Một Bearer token đã lộ và revoke vẫn có thể thao tác.

**Khắc phục:** Hard TTL không gia hạn khi cache hit/AS outage; check exp, tenant, scope trên trusted state; no principal trên expired entry. Tăng AS HA, capacity, token spray protection thay vì fail-open. Test bằng fake Clock/Ticker.

**Bài học:** Availability không được mở rộng quyền truy cập ngoài risk budget.

### 37.3. Case C — Secret rotation làm toàn bộ API trả lỗi vì thiếu overlap

**Bối cảnh:** AS vô hiệu old introspection Client secret trước khi RS rolling update. Tất cả replicas vẫn dùng credential cũ; AS trả HTTP 401.

~~~text
AS caller auth HTTP 401 rises
RS token validation unavailable rises
No active=false evidence
Protected API requests fail closed
~~~

**Sai khi debug:** Đội ứng dụng coi mọi token users invalid và đề nghị Client đăng nhập lại. Điều này không chữa caller authentication.

**Khắc phục:** Rotate theo handshake/overlap nếu AS cho phép; canary secret mới trước revoke secret cũ. Triển khai last-known-good config, metric caller_unauthorized, không log secret. Test rotation/runbook định kỳ.

**Bài học:** AS caller credentials là machine identity có lifecycle riêng, khác end-user access token.

### 37.4. Case D — endpoint export bị matcher tổng quát che

**Bối cảnh:** GET /api/orders/export yêu cầu read AND export, nhưng rule GET /api/orders/** ở trước chỉ yêu cầu read.

~~~text
Token: SCOPE_orders:read
Request: GET /api/orders/export
Expected: DENY (missing export)
Actual with bad matcher order: ALLOW
~~~

**Khắc phục:** Đặt specific matcher trước general matcher; enforcement của AND rõ ràng tại HTTP/method layer; unit + integration test export-only/read-only/combined. Kiểm owner/tenant và data classification trước export.

**Bài học:** Một cấu hình đúng syntax vẫn có thể cấp quyền sai vì precedence.

## 38. Ma trận kiểm thử cấu hình production

| Kịch bản | Expected behavior |
|---|---|
| No Bearer token protected GET | 401 challenge, không gọi AS |
| Bearer malformed/multiple transports | Reject theo RFC 6750 |
| AS HTTP 200 active=true và đúng profile | Tiếp tục scope/domain checks |
| AS HTTP 200 active=false | 401 invalid_token, không tạo principal |
| Expired token | Không authorize dù có scopes |
| Missing exp khi profile yêu cầu | Fail closed |
| Exp giờ đúng bằng now | Reject theo exp boundary |
| nbf in future khi profile áp dụng | Reject |
| Token class là refresh token | Reject tại RS |
| OIDC ID token trình như access token | Reject |
| Token active nhưng aud=payments-api | Reject tại orders-api |
| aud missing khi profile yêu cầu | Reject |
| aud wrong type | Profile-invalid, no principal |
| Same string token from two AS namespaces | Không chia sẻ trust/cache sai |
| Scope orders:read gọi GET order được phép | Pass scope; domain vẫn kiểm |
| Scope orders:read gọi POST cancel | 403 insufficient_scope |
| Scope orders:cancel-other | Không exact-match cancel |
| Scope orders:Cancel | Không exact-match cancel nếu case-sensitive |
| Scope orders:* | Không tự wildcard |
| ROLE_ADMIN nhưng thiếu required scope | Deny nếu không có explicit mapping |
| GET export chỉ read | Deny vì thiếu export |
| GET export chỉ export | Deny vì thiếu read |
| GET export read + export | Pass scopes, domain check tiếp |
| Unknown route/method | Default deny |
| Protected path không match SecurityFilterChain | Test phải phát hiện |
| Actuator public configprops/heapdump | Block exposure |
| Tenant Alpha token vào Beta path | Deny 403/404 |
| Token Alpha path Alpha, DB row Beta | Tenant-filtered query reject |
| Đúng scope/tenant, wrong owner | Domain deny |
| Denied POST mutates order | Test FAIL: unauthorized side effect |
| Request có X-Scope: admin | Không nâng authority |
| Request có X-Tenant-ID: beta | Không tự cấp Beta rights |
| Missing RS caller Client secret at startup | Startup/readiness fail safe |
| AS URI HTTP plaintext ở prod | Config validation reject |
| AS URI từ caller header | Reject SSRF/untrusted routing |
| AS TLS cert/hostname invalid | No trusted connection |
| AS redirect tới unknown host | Không forward credential |
| AS caller HTTP 401 | Infrastructure failure, không user invalid |
| AS caller HTTP 403 | Infrastructure failure, không insufficient_scope |
| AS HTTP 429 | Bounded backoff/circuit; fail closed |
| AS HTTP 500/503 | Bounded retry/circuit; fail closed |
| AS timeout | No principal/new success |
| Invalid AS JSON/missing active | No principal, typed error |
| Connection pool exhausted | Bounded queue/capacity reject |
| Unique invalid token spray | Rate limits/Bulkhead |
| Many requests same token | Single-flight nếu cấu hình |
| Cache hit within hard TTL | Dùng verified metadata theo policy |
| Cache expired | Fresh validation required |
| AS revoked T but positive cache within budget | Behavior theo documented lag |
| AS revoked T, hard TTL đã qua | Deny sau revalidate |
| AS outage sau TTL | Không mở rộng stale authority |
| Cache key = sub/client_id | Isolation test phát hiện bug |
| Two tokens same user, different scopes | Không mượn authority |
| Two tenants same Client, same scope | Không mượn tenant |
| Cache exceeds token exp | Test FAIL |
| Cache sliding TTL extends indefinitely | Test FAIL |
| Scope policy version change | Re-map/invalidate verified cache |
| DPoP-bound token no proof | Reject |
| DPoP proof wrong ath/jti replay | Reject |
| mTLS-bound token wrong cert | Reject |
| RS→AS mTLS configured, no Client→RS binding | Không tự coi access token sender-bound |
| CSRF-on POST thiếu CSRF token | Từ chối do CSRF, không coi scope |
| API Gateway drops Authorization | Protected RS không anonymous allow |
| Gateway WAF 403 | Tách khỏi OAuth missing_scope |
| Browser CORS preflight | Theo origin/method policy, không cấp quyền |
| API protected response cached shared | Không leak user/tenant data |
| Rotation overlap success | Zero or bounded caller 401 spike |
| Rotation old credential revoked | Old no longer works |
| Wrong Secret version rollout | Canary rollback, no permitAll |
| Kubernetes probes AS outage | Không liveness restart storm |
| AS cold-cache rollout | Giới hạn QPS và latency |
| Multi-zone AS failover | TLS/identity/active state đúng |
| Secret manager unavailable on Pod start | Không log/fallback secret plaintext |
| Telemetry exporter unavailable | Không thay đổi auth decision |
| Logs contain Bearer token | Security test FAIL |
| APM POST introspection body captured | Security test FAIL |
| CI artifact contains RS Client secret | Security test FAIL |
| Alert metric has token ID label | Privacy/cardinality test FAIL |
| 401 inactive tăng nhưng AS khỏe | Không nhầm thành dependency outage |
| 403 missing_scope tăng sau policy deploy | Alert đúng rule/policy version |
| AS timeout tăng và validation_unavailable tăng | Incident AS/RS dependency |
| Production includes fake all-active test introspector | Release blocked |
| Rollback changes expected audience/grants | Validate compatibility before traffic |
| RFC/AS custom profile fields type drift | Contract test catches regression |
| High risk operation uses stale permission | Risk test enforces stronger policy |

### 38.1. Những test là release blockers

Không release khi không chứng minh được:
- Token inactive/wrong audience/expired bị reject.
- Thiếu scope, wrong tenant/owner bị deny.
- AS unavailable không tạo principal.
- Secret không xuất hiện trong telemetry.
- Positive cache không vượt exp/hard TTL.
- AS caller authentication và TLS không bị bypass.
- Negative path không gây side effect.
- Đúng SecurityFilterChain/route matcher.

### 38.2. Test theo deployment boundary

MockMvc/opaqueToken helper với principal giả kiểm HTTP scope, **không kiểm remote introspection**. Raw Bearer header + AS HTTP stub kiểm filter, caller auth, conversion. HTTPS live/staging kiểm trust/network; security controls cần nhiều layers.

### 38.3. Mutation tests

Thử cố tình bỏ audience check, đổi AND thành OR, bỏ tenant DB filter, cho cache sống theo expireAfterAccess, tắt TLS hostname verification hoặc thay anyRequest().denyAll bằng authenticated. Bộ test phải fail ở từng mutation nguy hiểm.

## 39. Checklist production readiness

### 39.1. Contract và identity

- [ ] AS–RS RFC 7662 contract có owner/version.
- [ ] Introspection URI static allowlist, HTTPS only.
- [ ] Caller authentication method được xác minh.
- [ ] RS caller privileges ít nhất có thể.
- [ ] AS authorized introspection theo RS resource context.
- [ ] Required token metadata (aud/exp/type/tenant) được định nghĩa và test.
- [ ] active=false, no-scope, missing-field behavior rõ.
- [ ] Audience exact match và resource isolation.
- [ ] Access token class verified; reject refresh/ID token use.
- [ ] DPoP/mTLS sender binding enforced nếu profile sử dụng.
- [ ] Multi-AS routing và tenant mapping không phụ thuộc untrusted header.

### 39.2. Spring Security policies

- [ ] Servlet dùng HttpSecurity/SecurityFilterChain; WebFlux dùng ServerHttpSecurity/SecurityWebFilterChain.
- [ ] App có Spring Boot/Spring Security BOM được pin và kiểm.
- [ ] Bean/wrapper introspector effective được xác minh bằng raw Bearer tests.
- [ ] Unknown routes/methods deny by default.
- [ ] API chains bảo vệ đầy đủ external/internal/admin paths.
- [ ] GET export matcher đứng trước GET general matcher.
- [ ] AND/OR scope semantics được test.
- [ ] Không dùng prefix match hoặc wildcard ngầm.
- [ ] @PreAuthorize method security bật nếu sử dụng.
- [ ] Scope không thay domain tenant/owner policies.
- [ ] CSRF/CORS được quyết định theo browser/session threat model.
- [ ] 401/403/404/5xx mapping đúng source.
- [ ] No auth side effects xảy ra sau deny.

### 39.3. TLS, secrets và deployment

- [ ] Không dùng trust-all TLS hoặc disable hostname verification.
- [ ] AS TLS cert/CA rollover có plan và alert.
- [ ] Redirect AS không được gửi token/credentials sang unknown host.
- [ ] Egress và ingress network policies theo trust zone.
- [ ] Client secret/private key không trong Git, YAML values hoặc image.
- [ ] Secret-manager RBAC và audit được review.
- [ ] Kubernetes Secret encryption-at-rest nếu dùng.
- [ ] Rotation có overlap/canary hoặc documented cutover.
- [ ] Pods dùng non-root/least privilege/immutable digest khi khả thi.
- [ ] Actuator env/configprops/heapdump không public.
- [ ] Liveness không phụ thuộc AS external health.
- [ ] Readiness không gây restart/empty-pool storm khi AS outage.
- [ ] Image/OS/CVE scanning và SBOM có release gate.
- [ ] Deploy có policy/config version, rollback artifact.

### 39.4. Performance, cache và resilience

- [ ] AS connect/response/total timeout có explicit deadline.
- [ ] Connection pool/concurrency/queue bounded.
- [ ] Retry bounded, có jitter, không retry invalid token.
- [ ] Circuit breaker/Bulkhead fail closed.
- [ ] Cache hard TTL không vượt exp/revoke-lag budget.
- [ ] Không sliding positive TTL vô hạn.
- [ ] Cache key per token + AS/caller/resource/policy context.
- [ ] AS timeout không negative-cache như active=false.
- [ ] Có cache invalidation/policy-version strategy.
- [ ] Có unique-token flood/load test.
- [ ] Cold-cache rollout QPS được ước lượng và canary.
- [ ] Sender-proof verification vẫn chạy trên cache hit.
- [ ] AS multi-zone/DR failover được thử nghiệm.
- [ ] Token revoke propagation có đo synthetic lag.

### 39.5. Observability, compliance và incidents

- [ ] 401 invalid_token tách AS validation_unavailable.
- [ ] 403 missing_scope tách tenant/owner/CSRF/WAF.
- [ ] AS caller HTTP 401/403 có dependency alarm riêng.
- [ ] AS latency, cache hit ratio, p95 API được quan sát.
- [ ] Trace spans không capture Authorization/POST introspection body.
- [ ] Không log raw access/refresh token, Basic secret, DPoP proof.
- [ ] Token fingerprint, arbitrary user/tenant/object IDs không làm metric labels.
- [ ] Collector/vendor retention/RBAC/data residency có policy.
- [ ] Synthetic canary tests bao phủ SDK/collector/exporter.
- [ ] Runbooks 401/403/AS outage/secret leak được review.
- [ ] Incident revoke/rotate/purge limits được định nghĩa.
- [ ] Release CI chạy security regression suite.
- [ ] Risk owner ký xác nhận TTL/revocation lag budget.
- [ ] Không thực hiện deploy nếu release blockers còn tồn tại.

## 40. Câu hỏi và bài tập thực hành

### 40.1. Câu hỏi lý thuyết

1. Cấu hình production của opaque token Resource Server cần hơn URI/Client secret những gì?
2. AS active=true đã đủ để RS cho phép endpoint không?
3. RFC 7662 có yêu cầu mọi response có aud/exp không?
4. Vì sao AS–RS profile riêng phải quy định token class, aud và exp?
5. Khi nào RS cần strict OpaqueTokenIntrospector wrapper?
6. Vì sao scope orders:read không cho phép orders:cancel?
7. hasAnyAuthority biểu diễn AND hay OR?
8. Thứ tự GET /api/orders/export và GET /api/orders/** có ý nghĩa gì?
9. Với API có browser cookies, có nên disable CSRF chỉ vì API nhận Bearer token không?
10. Không có SecurityFilterChain match một route sẽ gây rủi ro gì?
11. AS caller HTTP 401 nghĩa gì, khác end-user invalid_token thế nào?
12. client_secret_basic khác private_key_jwt/mTLS về vận hành?
13. HTTPS URL đã đủ nếu code tắt hostname verification không?
14. Vì sao không cho raw token/client request chọn introspection URI?
15. Audience mismatch khác missing scope như thế nào?
16. Tenant ID trong request path có phải permission grant không?
17. Opaque token có thể bị dùng như refresh token ở RS không?
18. Token revocation liên quan positive cache TTL ra sao?
19. Hard TTL khác sliding TTL thế nào?
20. Cache key theo sub/client_id có thể làm lộ quyền thế nào?
21. AS timeout có phải bằng chứng token inactive không?
22. Khi nào HTTP 503 hợp lý cho validation unavailable?
23. Retry AS HTTP 429 có thể gây retry storm như thế nào?
24. Circuit breaker open cho token chưa verified phải xử lý ra sao?
25. Single-flight same-token giải quyết unique-token spray được không?
26. Vì sao WebFlux không nên dùng Mono.block() trong auth filter?
27. Khi nào mTLS ở RS→AS không chứng minh Client→RS sender binding?
28. Cache hit có thể bỏ qua DPoP proof verification không?
29. Vì sao liveness probe không nên gọi AS?
30. Readiness phụ thuộc AS có thể gây cascading outage như thế nào?
31. Kubernetes Secret base64 có phải encryption không?
32. Khi rotate RS Client secret, tại sao cần overlap/canary?
33. Vì sao response 403 không tự là insufficient_scope?
34. Gateway cache protected API responses có thể gây lỗi gì?
35. Làm sao đo AS QPS từ API QPS và cache hit ratio?
36. Vì sao tailing raw Authorization logs trong production là nguy hiểm?
37. Mục đích của synthetic canary leak test là gì?
38. Cần gì trước khi rollback security policy đang lỗi?
39. Nếu AS downtime, có thể kéo dài cache hết hạn để giữ uptime không?
40. Kết quả nào của một test khiến release phải dừng ngay?

### 40.2. Bài tập 1 — tạo production configuration checklist

Một API chỉ có ba properties: introspection-uri, client-id và client-secret. Hãy bổ sung:
- Required audience và strict exp profile.
- Scope/route policy với deny-by-default.
- AS TLS trust, caller authentication, secret manager.
- Timeout/pool/retry/bulkhead budgets.
- Positive cache TTL và revocation budget.
- Logs/trace redaction, readiness/liveness và rollback.

Giải thích vì sao từng cấu hình cần tồn tại và điều gì xảy ra nếu thiếu.

### 40.3. Bài tập 2 — thiết kế strict audience validator

AS có các tokens:

~~~text
T1 active=true, aud=orders-api, scope=orders:read, exp=future
T2 active=true, aud=payments-api, scope=orders:read, exp=future
T3 active=true, aud=orders-api, scope=orders:read, exp=past
T4 active=true, aud missing, scope=orders:read, exp=future
T5 active=false, aud=orders-api, scope=orders:read
~~~

Thiết kế unit/integration tests chứng minh chỉ T1 vượt token profile checks; T2–T5 bị reject đúng lý do, không dựa vào scope string để chấp nhận token sai.

### 40.4. Bài tập 3 — cấu hình timeout cho AS

API có request deadline 1500ms, domain handler cần tối thiểu 500ms và overhead tối thiểu 100ms. Đề xuất AS validation budget còn lại; chọn connect/read timeout, retries và circuit limits sao cho tổng thời gian không vượt budget. Nêu assumptions và cách kiểm actual p95/p99 của AS; đừng tự chọn các số vô hạn.

### 40.5. Bài tập 4 — token revoke và cache

AS xác nhận token có cancel scope tại t=0; RS positive cache hard TTL 6s; token bị revoke tại t=2s. Hãy mô tả hành vi ở t=3/t=7, trường hợp AS unavailable ở t=7 và kế hoạch test bằng fake Clock/Ticker. Giải thích khác biệt giữa accepted revoke lag và fail-open.

### 40.6. Bài tập 5 — thiết kế Kubernetes deployment

Từ Deployment skeleton mục 24, mô tả cách:
- Inject AS URI, Client ID và secret reference.
- Không công bố secret ở ConfigMap/log/Actuator.
- Tạo readiness/liveness tách AS dependency.
- Áp serviceAccount/NetworkPolicy/TLS trust.
- Rolling update/canary và secret rotation.
- Test cold-cache AS QPS khi rollout.

Không tạo hoặc gửi production Client secret thật trong bài nộp.

### 40.7. Bài tập 6 — xử lý 401 sau deploy

Giả định AS HTTP 401 caller authentication tăng mạnh sau release, trong khi AS HTTP 200 active=false không đổi. Viết runbook, phân biệt Client invalid tokens với RS machine secret failure; nêu recovery/rollback và test xác minh.

### 40.8. Bài tập 7 — kiểm security regression

Thực hiện mutation tests trong môi trường cô lập:
- Bỏ audience validation.
- Đổi AND scopes thành OR.
- Bỏ tenant filter trong repository.
- Đổi cache hard TTL sang sliding access TTL.
- AS timeout trả fallback principal.
- Bật debug HTTP Authorization body capture.

Với mỗi mutation, xác định một test bảo đảm fail. Không thử trên production traffic thật.

### 40.9. Bài tập 8 — thiết kế dashboard production

Đề xuất dashboard với:
- API p95/p99 by route template.
- AS HTTP latency, 429/5xx/timeout/TLS.
- active=false vs validation_unavailable.
- 401 missing/invalid vs 403 missing_scope/tenant denied.
- Positive cache hit/miss/expiry.
- Introspection circuit/bulkhead metrics.
- Revocation lag probes.
- Trace sampling và no-token canary alerts.

Nêu vì sao metric labels không được chứa raw token hoặc user/tenant IDs tùy ý.

**Ghi nhớ:** **Cấu hình production** của hệ thống OAuth 2.0 dùng opaque token không thể dừng ở ba properties của introspection. RS phải có trusted AS–RS contract, TLS/caller credentials, strict profile acceptance (active, audience, expiration, token class/sender binding), scope và domain authorization, hard positive-cache freshness, bounded remote call resilience, secrets rotation, network isolation, telemetry an toàn và release/incident controls. Khi AS không xác minh được token mới, **fail closed**; khi token valid nhưng thiếu scope, từ chối đúng HTTP semantics; khi scope đủ nhưng sai tenant/owner, vẫn phải deny. Cấu hình chỉ sẵn sàng khi negative tests, rollback, canary, revocation lag và no-credential-leak tests chứng minh được hành vi an toàn.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access token, Client roles and OAuth flows.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, caller authentication, AS–RS introspection response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer Authorization, invalid_token and insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation implications.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource target and audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): caller mTLS and certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof of possession, sender binding, nonce and replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security baseline.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, caching and resource responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe structured error response contracts.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OAuth2 introspection for Servlet stack.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): introspection in WebFlux.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matcher authorization rules.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize and Spring proxy enforcement.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): env variables, placeholders, configuration precedence.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health/readiness/metrics and exposure controls.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, security caveats and consumption.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network isolation constraints.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): deployment health semantics.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): safe instrumentation and traces.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): telemetry pipeline and processing.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, object access.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secrets storage, rotation, incident response.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging without credentials.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization and API risks.

**Lưu ý phiên bản và phạm vi:** Các ví dụ Spring Security/Boot, Kubernetes, cache formulas và runtime policy là mô hình học thuật, cần hiệu chỉnh theo **đúng Spring Boot/Spring Security BOM, AS introspection contract, workload platform và security risk budget**. Mọi số timeout/TTL/CPU-memory/replica đều minh họa, không mặc định phù hợp production. Không coi class helper hoặc bean skeleton là giải pháp đầy đủ cho DPoP/mTLS, multi-AS và secret rotation khi chưa test theo chuẩn/AS profile. Tài liệu được viết trong **STEP 4**; vòng Content QA/refactor chuyên môn thuộc STEP 6 chưa được thực hiện.
