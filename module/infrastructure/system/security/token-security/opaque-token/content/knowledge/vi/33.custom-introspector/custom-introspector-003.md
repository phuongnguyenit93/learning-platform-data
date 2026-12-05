# Gọi WebClient trong Custom Introspector của Spring Security

Một Resource Server viết bằng **Spring Boot** nhận **opaque access token**:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_ACCESS_TOKEN
```

Để biết token còn hoạt động, dành cho Orders API và có scope nào, Resource Server (RS) cần hỏi **Authorization Server (AS)** theo **OAuth 2.0 Token Introspection — RFC 7662**. Với một ứng dụng **Spring WebFlux**, `WebClient` là HTTP client theo mô hình reactive phù hợp để gửi request introspection. Thay vì để Controller tự tạo HTTP call, Spring Security hỗ trợ điểm mở rộng **`ReactiveOpaqueTokenIntrospector`** để giữ toàn bộ bước xác minh token trong authentication pipeline.

Bài **“Gọi WebClient”** thuộc chương **Custom introspector**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài giải thích từ cơ chế `WebClient`, cách gửi **HTTPS POST `application/x-www-form-urlencoded`**, xác thực RS với AS, xử lý `active`, tạo `OAuth2AuthenticatedPrincipal` và `SCOPE_*` authorities, cho tới timeout, cache/revocation, test HTTP contract và xử lý sự cố. Nội dung cũng phân biệt **WebFlux reactive** với **Spring MVC servlet**, **opaque token** với **JWT**, và những điều **không thể giải quyết chỉ bằng WebClient** như phân quyền object/tenant hoặc DPoP/mTLS proof.

**Phạm vi mã:** Java 17+, Spring Boot 3.x và Spring Security 6.x (API cần đối chiếu với phiên bản thực tế khi triển khai). Code có ghi *minh họa* hoặc *pseudocode* nhằm dạy kiến trúc, không phải thư viện production hoàn chỉnh. Giá trị token, hostname và secrets đều là ví dụ.

> **Thông điệp chính:** `WebClient` chỉ là **transport** đưa raw token tới đúng AS và nhận metadata. **Chính custom introspector** phải giữ ranh giới bảo mật: xác thực caller, kiểm tra `active` kiểu boolean, audience, scope/expiry và không “fail open” khi AS không thể truy vấn. **Không gọi `block()` trong reactive authentication pipeline.**

## 1. Bức tranh tổng thể

Một request đi qua các thành phần:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security WebFilterChain
    participant I as ReactiveOpaqueTokenIntrospector
    participant WC as WebClient
    participant AS as Authorization Server
    participant D as Orders Domain Service

    C->>F: Authorization: Bearer T
    F->>I: introspect(T)
    I->>WC: Build POST /introspect
    WC->>AS: HTTPS POST form token=T<br/>RS caller credentials
    AS->>AS: Authenticate RS, read token/grant state
    AS-->>WC: 200 JSON active, aud, scope, exp
    WC-->>I: Parsed metadata
    I->>I: Validate + map principal/authorities
    I-->>F: Mono<OAuth2AuthenticatedPrincipal>
    F->>D: Authorized principal + SCOPE_* gates
    D->>D: Tenant / owner / object authorization
    D-->>C: Response / rejection
```

Bốn khái niệm cần tách:

| Thành phần | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| **`WebClient`** | Gửi HTTPS POST, form body, header caller auth, parse response | `active` đúng, token đúng audience |
| **`ReactiveOpaqueTokenIntrospector`** | Biến token thành principal đáng tin hoặc lỗi | Object/tenant authorization |
| **`SecurityWebFilterChain`** | Kiểm soát endpoint, xác thực Bearer token, kiểm tra authority | AS tự revoke token hay cache tức thời |
| **Domain policy** | Quyết định subject/client có quyền với order cụ thể | Token authentication |

### 1.1. WebClient không phải cơ chế xác thực token

Sai:

```text
WebClient HTTP 200
    => "Token hợp lệ"                   // SAI
```

Đúng:

```text
AS returns HTTP 200 + JSON
    -> active must be boolean true
    -> audience must be intended resource
    -> expiration and token profile must pass
    -> scope must satisfy route policy
    -> sender constraint if required
    -> owner/tenant authorization for target object
    -> ALLOW or DENY
```

Theo RFC 7662, AS có thể trả **HTTP 200 + `{"active":false}`**. Đây không phải lỗi HTTP mà là kết luận token không active.

## 2. Vì sao dùng WebClient?

`WebClient` thuộc **Spring WebFlux / spring-webflux**. Nó hỗ trợ:

- API `Mono`/`Flux` theo Reactor.
- HTTP request/response không chặn luồng khi dùng connector reactive phù hợp.
- POST, headers, content type, form encoding và JSON decoding.
- Cấu hình transport như TLS, connection pool, timeout, proxy và codec limit.
- Tích hợp với Spring Security reactive authentication pipeline.

Điều này đặc biệt hữu ích vì **mỗi cache miss của introspection có thể cần network request tới AS**. Trên một reactive event loop, chặn thread để chờ AS gây giảm throughput và nguy cơ cạn tài nguyên.

### 2.1. WebClient khác RestClient/RestTemplate

| Khía cạnh | WebClient | RestClient/RestTemplate |
| --- | --- | --- |
| Programming model | Reactive, `Mono`/`Flux` | Blocking/synchronous trong trường hợp thông thường |
| WebFlux event loop | Phù hợp khi không `block()` | Không gọi trực tiếp từ event loop |
| Servlet MVC | Có thể dùng, nhưng cân nhắc bridge/blocking boundary | Thường tự nhiên hơn |
| Custom opaque introspector | `ReactiveOpaqueTokenIntrospector` | `OpaqueTokenIntrospector` |
| Response errors | Reactive error signals | Exceptions/response handling |
| Đồng bộ hóa AS | Async subscription, timeout/backpressure | Blocking call và thread pool |

**Không thêm WebClient chỉ vì nghĩ nó tự tăng bảo mật.** Điểm cần chọn là **runtime model và implementation đã được kiểm chứng**.

### 2.2. Chọn built-in hay custom introspector?

Nếu AS dùng **RFC 7662 chuẩn**, xác thực caller bằng method mà Spring Security hỗ trợ và response tiêu chuẩn, **ưu tiên introspector built-in/auto-configuration** của phiên bản bạn đang dùng. Custom WebClient là hợp lý khi:

1. AS yêu cầu cách xác thực caller đặc biệt như mTLS, private-key JWT hoặc security token nội bộ.
2. Cần timeout, proxy, TLS trust hay HTTP client setup riêng.
3. Cần parser/validator chặt theo AS–RS contract, ví dụ bắt buộc `aud`.
4. Cần instrumentation, kiểm soát cache hoặc trusted deny overlay.
5. AS sử dụng extension schema, header hoặc response profile được phê duyệt.

Không tự viết HTTP call để tái tạo một chức năng built-in đã đủ dùng mà không có lý do; càng nhiều custom code ở authentication boundary, càng nhiều thứ phải kiểm thử.

## 3. Request introspection của RFC 7662

Một yêu cầu hợp lệ thường có:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_TEST_ACCESS_TOKEN&token_type_hint=access_token
```

| Thành phần | Quy tắc |
| --- | --- |
| `POST` | Phương thức request introspection theo RFC 7662 |
| `introspection-uri` | Endpoint AS đáng tin đã cấu hình |
| `token` | Parameter bắt buộc, chứa access token mà RS cần xác minh |
| `token_type_hint` | Parameter tùy chọn, ví dụ `access_token` |
| `Content-Type` | `application/x-www-form-urlencoded` |
| `Accept` | `application/json` trong profile JSON |
| `Authorization` outbound | Credential của chính RS, không phải token client |
| HTTPS | TLS xác thực AS, không làm lộ token/secret |

### 3.1. Hai Authorization headers ở hai hướng

Client gọi Orders:

```http
Authorization: Bearer opq_TEST_ACCESS_TOKEN
```

Orders gọi AS:

```http
Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
```

**`Basic` outbound không phải `Bearer` inbound.** `client-id` và `client-secret` trong cấu hình Resource Server dành cho RS khi hỏi AS, không phải `client_id` của ứng dụng dashboard xin token.

### 3.2. Không gửi token trong URL

Sai:

```text
GET https://auth.example/oauth2/introspect?token=opq_SECRET
```

Token có thể đi vào access logs, APM, proxy metrics và URL history. Body form đúng chuẩn cũng cần được **redact** nếu HTTP client/proxy ghi lại request body.

### 3.3. WebClient phải dùng form encoder

Opaque token có thể chứa các ký tự đặc biệt:

```text
Token gốc:
  opq+abc/def==&tail

Giá trị form-encoded:
  token=opq%2Babc%2Fdef%3D%3D%26tail
```

**Đừng ghép body thủ công** bằng `"token=" + rawToken`. `+` có thể bị giải thành space, `&` trở thành parameter khác. Spring `BodyInserters.fromFormData(...)` xử lý encoding theo form contract.

### 3.4. `token_type_hint` không phải điều kiện tin cậy

AS có thể dùng hint `access_token` để tối ưu tra cứu. Nó **không chứng minh** token thực tế là AT, và **không bắt buộc** theo RFC 7662. Nếu muốn chặn refresh token không được trình như access token, cần **token type/profile validation** từ metadata/trust contract của AS, không chỉ tin request hint do RS gửi.

## 4. Chuẩn bị dự án Spring WebFlux

Đối với ví dụ reactive Resource Server, Maven dependency:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Nếu cần unit/integration tests:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Trong nhiều dự án, starter test đã quản lý version/test dependencies qua Spring Boot BOM. Không gắn một Spring Security version tùy ý khác BOM.

### 4.1. Không trộn cấu hình servlet và reactive

| Stack | API resource-server security | API introspector |
| --- | --- | --- |
| Spring MVC / Servlet | `HttpSecurity`, `SecurityFilterChain` | `OpaqueTokenIntrospector` |
| Spring WebFlux | `ServerHttpSecurity`, `SecurityWebFilterChain` | `ReactiveOpaqueTokenIntrospector` |

Ví dụ đầy đủ phía dưới dùng **WebFlux**, nên return **`Mono<OAuth2AuthenticatedPrincipal>`**. Không dùng servlet `HttpServletRequest` hoặc sync `OpaqueTokenIntrospector` trong reactive pipeline trừ khi đã thiết kế thread-boundary rõ.

### 4.2. Nếu dự án MVC chỉ muốn dùng WebClient

Có thể dùng WebClient cho outbound HTTP trong MVC, nhưng **Spring Security Servlet yêu cầu `OpaqueTokenIntrospector` đồng bộ**. Tự viết:

```java
// PHẢN VÍ DỤ khi bị copy sang WebFlux event loop:
return reactiveIntrospector.introspect(token).block();
```

trong một reactive pipeline có thể block event loop và gây lỗi. Đối với MVC, ưu tiên **synchronous introspector / RestClient hoặc adapter đã được thư viện hỗ trợ**, hoặc nếu thật sự cần bridge thì chạy trên **blocking thread pool đã cấp hạn mức**, có timeout, đo khả năng chịu tải; không gọi `block()` tùy tiện trong code chia sẻ hai stack.

## 5. Cấu hình AS và secret ở Spring Boot

Ví dụ cấu hình riêng cho **custom WebClient introspector**:

```yaml
app:
  security:
    introspection:
      uri: https://auth.example/oauth2/introspect
      caller-id: orders-resource-server
      caller-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
      expected-audience: https://api.orders.example
      timeout: 2s
```

Đây là **application-specific properties**, không phải toàn bộ thuộc tính auto-configuration Spring Boot.

### 5.1. Vì sao dùng namespace `app.security`?

Có hai cách:

**Auto-configuration:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

**Custom:**

```yaml
app:
  security:
    introspection:
      uri: https://auth.example/oauth2/introspect
      caller-id: orders-resource-server
      caller-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
      expected-audience: https://api.orders.example
```

Nếu tự tạo một `ReactiveOpaqueTokenIntrospector` rồi gắn qua DSL, phải **đọc và áp dụng** các thuộc tính của custom bean. Đừng giả định Spring tự nối `app.security.*` vào HTTP client. Ngược lại, nếu đã thay bean mặc định thì các giá trị dưới `spring.security.oauth2.resourceserver.opaquetoken.*` có thể **không còn được auto-config dùng theo cách bạn kỳ vọng**.

### 5.2. Không hardcode secret

Không:

```yaml
app:
  security:
    introspection:
      caller-secret: production-secret-here
```

Nên cấp secret qua vault, secret manager, Kubernetes Secret hoặc environment injection có quyền đọc hạn chế. **Không log raw secret, Basic header hoặc process environment**.

### 5.3. URI phải được pin và kiểm chứng

Ứng dụng nên kiểm tra:

- Scheme `https` ở production.
- Hostname thuộc AS allowlist.
- Không có `userinfo` trong URL.
- Không có fragment.
- TLS certificate chain/hostname verification.
- Egress network chỉ tới host AS được phép.
- Redirect không làm forward credential sang host khác.

Không nhận URI từ `X-Introspection-Url`, JWT payload chưa verify, prefix opaque token hoặc query parameter HTTP.

## 6. Gọi WebClient: đoạn mã tối thiểu

Đây là ví dụ dạy **wire format**, chưa bao gồm principal mapping:

```java
import java.util.Map;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

public final class SimpleIntrospectionHttpClient {

    private final WebClient webClient;
    private final String introspectionUri;
    private final String callerId;
    private final String callerSecret;

    public SimpleIntrospectionHttpClient(
            WebClient webClient,
            String introspectionUri,
            String callerId,
            String callerSecret
    ) {
        this.webClient = webClient;
        this.introspectionUri = introspectionUri;
        this.callerId = callerId;
        this.callerSecret = callerSecret;
    }

    public Mono<Map<String, Object>> request(String rawToken) {
        return webClient.post()
            .uri(introspectionUri)
            .headers(headers ->
                headers.setBasicAuth(callerId, callerSecret)
            )
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .accept(MediaType.APPLICATION_JSON)
            .body(
                BodyInserters.fromFormData("token", rawToken)
                    .with("token_type_hint", "access_token")
            )
            .retrieve()
            .bodyToMono(
                new ParameterizedTypeReference<Map<String, Object>>() {}
            );
    }
}
```

**Giới hạn cố ý của ví dụ:**

- Chưa kiểm tra AS HTTP error status theo caller/auth/dependency.
- Chưa đặt timeout, TLS policy hoặc response-size bound.
- Chưa kiểm tra `active`/`aud`/`exp`.
- Chưa ánh xạ `scope` thành authority.
- Chưa kiểm tra response schema sai kiểu.
- Chưa xác định cache/revoke policy.
- Cần kiểm tra encoding `client_secret_basic` với tập ký tự/AS contract thực tế.
- `introspectionUri` **phải đến từ trusted config**, không phải user input.

**Đừng dùng đoạn tối thiểu này làm implementation hoàn chỉnh của `ReactiveOpaqueTokenIntrospector`.**

### 6.1. Vì sao `bodyToMono` chưa đủ?

`bodyToMono(Map)` chỉ parse JSON vào map. Nó không tự xác minh:

```json
{
  "active": false,
  "scope": "orders.admin"
}
```

Map vẫn parse thành công, nhưng **token phải bị từ chối**. Đoạn code custom chịu trách nhiệm kiểm tra semantics trước khi tạo principal.

### 6.2. Vì sao không gọi `subscribe()` thủ công?

Sai:

```java
// PHẢN VÍ DỤ: fire-and-forget, không trả kết quả authentication.
webClient.post()
    .uri(introspectionUri)
    .retrieve()
    .bodyToMono(String.class)
    .subscribe();
return Mono.just(fakeAuthenticatedPrincipal);
```

Authentication pipeline cần **kết quả của đúng request introspection**. Trả `Mono` qua `ReactiveOpaqueTokenIntrospector` để framework subscribe/compose theo lifecycle request. Gọi `subscribe()` thủ công có thể tạo race, không quản lý cancellation và mất error signal.

## 7. Triển khai `ReactiveOpaqueTokenIntrospector` với WebClient

Ví dụ chi tiết hơn áp các điều kiện:

- Chỉ dùng endpoint HTTPS từ cấu hình tin cậy.
- `POST` form-urlencoded có `token`.
- HTTP Basic xác thực **RS caller** với AS.
- Phân loại HTTP error không log token/secret.
- Yêu cầu `active` là JSON boolean `true`.
- Kiểm tra audience expected Orders.
- Yêu cầu `exp` numeric theo contract minh họa.
- Chỉ cấp authorities cho Orders scopes trong allowlist.
- Không coi `sub` là bắt buộc cho machine-to-machine; cho phép fallback sang `client_id`.
- Timeout và không fail open.

### 7.1. Implementation minh họa WebFlux

```java
package example.orders.security;

import java.net.URI;
import java.time.Clock;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeoutException;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;

import reactor.core.publisher.Mono;

/**
 * Example-only RFC 7662 adapter. Treat as a starting point;
 * add production transport controls, signed-response support,
 * trusted configuration validation, tests and observability.
 */
public final class WebClientReactiveOpaqueIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private static final Set<String> ORDERS_SCOPES =
            Set.of("orders.read", "orders.write", "orders.delete");

    private final WebClient client;
    private final URI introspectionUri;
    private final String callerId;
    private final String callerSecret;
    private final String expectedAudience;
    private final Duration requestTimeout;
    private final Clock clock;

    public WebClientReactiveOpaqueIntrospector(
            WebClient client,
            URI introspectionUri,
            String callerId,
            String callerSecret,
            String expectedAudience,
            Duration requestTimeout,
            Clock clock
    ) {
        if (!"https".equalsIgnoreCase(introspectionUri.getScheme())
                || introspectionUri.getHost() == null
                || introspectionUri.getUserInfo() != null
                || introspectionUri.getFragment() != null) {
            throw new IllegalArgumentException(
                "Introspection endpoint must be a trusted HTTPS URI"
            );
        }
        this.client = client;
        this.introspectionUri = introspectionUri;
        this.callerId = callerId;
        this.callerSecret = callerSecret;
        this.expectedAudience = expectedAudience;
        this.requestTimeout = requestTimeout;
        this.clock = clock;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        if (token == null || token.isBlank()) {
            return Mono.error(
                new BadOpaqueTokenException("Missing access token")
            );
        }

        return client.post()
            // Fixed, server-controlled endpoint; never from the token/client.
            .uri(introspectionUri)
            .headers(h -> h.setBasicAuth(callerId, callerSecret))
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .accept(MediaType.APPLICATION_JSON)
            .body(
                BodyInserters.fromFormData("token", token)
                    .with("token_type_hint", "access_token")
            )
            .retrieve()
            .onStatus(
                HttpStatusCode::isError,
                response -> Mono.error(
                    new IntrospectionUpstreamException(
                        "Introspection endpoint returned HTTP "
                        + response.statusCode().value()
                    )
                )
            )
            .bodyToMono(
                new ParameterizedTypeReference<Map<String, Object>>() {}
            )
            .switchIfEmpty(Mono.error(
                new IntrospectionUpstreamException("Empty AS response")
            ))
            .timeout(requestTimeout)
            .onErrorMap(
                WebClientRequestException.class,
                ex -> new IntrospectionUpstreamException(
                    "AS network request failed", ex
                )
            )
            .onErrorMap(
                TimeoutException.class,
                ex -> new IntrospectionUpstreamException(
                    "AS introspection timed out", ex
                )
            )
            .map(this::verifiedPrincipal);
    }

    private OAuth2AuthenticatedPrincipal verifiedPrincipal(
            Map<String, Object> attributes
    ) {
        if (!Boolean.TRUE.equals(attributes.get("active"))) {
            throw new BadOpaqueTokenException(
                "Access token is not active"
            );
        }

        if (!audienceMatches(attributes.get("aud"))) {
            throw new BadOpaqueTokenException(
                "Access token audience is not allowed"
            );
        }

        // AS–RS contract for this demo requires exp.
        Object rawExp = attributes.get("exp");
        if (!(rawExp instanceof Number exp)
                || exp.longValue() <= clock.instant().getEpochSecond()) {
            throw new BadOpaqueTokenException(
                "Access token has no valid expiration"
            );
        }

        String name = trustedName(attributes);
        Collection<GrantedAuthority> authorities =
                mapOrdersScopes(attributes.get("scope"));

        return new DefaultOAuth2AuthenticatedPrincipal(
            name,
            new LinkedHashMap<>(attributes),
            authorities
        );
    }

    private boolean audienceMatches(Object audience) {
        if (audience instanceof String one) {
            return expectedAudience.equals(one);
        }
        if (audience instanceof Collection<?> values) {
            return values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        }
        return false;
    }

    private static String trustedName(Map<String, Object> attributes) {
        Object sub = attributes.get("sub");
        if (sub instanceof String s && !s.isBlank()) {
            return s;
        }

        Object clientId = attributes.get("client_id");
        if (clientId instanceof String s && !s.isBlank()) {
            return s;
        }

        throw new BadOpaqueTokenException(
            "Missing required principal identity"
        );
    }

    private static Collection<GrantedAuthority> mapOrdersScopes(
            Object rawScopes
    ) {
        Collection<GrantedAuthority> authorities = new ArrayList<>();

        if (rawScopes == null) {
            // No OAuth scope -> no scope-based authority.
            return authorities;
        }

        if (!(rawScopes instanceof String scopeText)) {
            throw new BadOpaqueTokenException(
                "Invalid scope metadata type"
            );
        }

        for (String scope : scopeText.split(" +")) {
            if (ORDERS_SCOPES.contains(scope)) {
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope)
                );
            }
        }
        return authorities;
    }

    static final class IntrospectionUpstreamException
            extends RuntimeException {
        IntrospectionUpstreamException(String message) {
            super(message);
        }
        IntrospectionUpstreamException(
                String message, Throwable cause
        ) {
            super(message, cause);
        }
    }
}
```

*Đoạn này minh họa một **custom reactive introspector**, không phải thế chỗ toàn bộ security infrastructure của Spring Security.*

### 7.2. Đọc các quyết định bảo mật trong mã

| Đoạn | Lý do |
| --- | --- |
| Kiểm tra HTTPS URI | Ngăn vô ý gửi credential qua HTTP hoặc URI có userinfo |
| `setBasicAuth` | Xác thực RS caller với AS (nếu AS dùng Basic) |
| `fromFormData` | Encoding token an toàn cho form body |
| `onStatus` | AS 4xx/5xx không được parse thành principal |
| `switchIfEmpty` | JSON body trống không phải token active |
| `timeout` | Bảo vệ latency budget |
| `Boolean.TRUE.equals(active)` | Không ép kiểu `"true"` thành true |
| `audienceMatches` | Ngăn token của Billing được dùng ở Orders |
| `exp` | Không chấp nhận token quá hạn theo contract ví dụ |
| `ORDERS_SCOPES` | Không cấp các authorities ngoài resource allowlist |
| Fallback `client_id` | Phù hợp cả client credentials flow khi thiếu user `sub` |

### 7.3. Các giới hạn phải biết trước khi dùng production

1. HTTP Basic ở ví dụ dùng `HttpHeaders.setBasicAuth`; nếu client ID/secret chứa ký tự đặc biệt, cần kiểm tra **OAuth client password encoding theo RFC 6749 `2.3.1** và cách AS/framework thực thi. Nên dùng **client authentication adapter chuẩn** hỗ trợ đúng contract thay vì tự xử lý Basic.
2. `exp` là **optional** trong RFC 7662; ví dụ **chủ động yêu cầu** nó theo AS–RS contract. Nếu AS không trả, phải định nghĩa policy khác, không ngầm chấp nhận token vô hạn.
3. `scope` theo RFC 7662 là **space-delimited string**. Provider trả `scp` array cần một adapter riêng đã được phê duyệt.
4. Code chỉ allowlist Orders scopes, **chưa kiểm tra tenant/object ACL**, DPoP/mTLS, token type hoặc policy issuer ngoài việc pin endpoint.
5. `exp.longValue()` là ví dụ đơn giản. Production nên validate NumericDate/miền giá trị một cách chặt chẽ, tránh số lẻ/overflow hoặc response bất thường.
6. Chưa giới hạn response bytes, connection pool, rate limits, retries, body logging hoặc toàn bộ egress proxy policy.
7. `onStatus` gộp HTTP errors thành dependency exception; production nên **phân loại** AS caller 401/403, 429 và 5xx cho metrics, retry và response mapping.
8. Một số implementation Spring Security có error handling cho `ReactiveOpaqueTokenIntrospector` exceptions riêng. Nếu yêu cầu client nhận `503` khi AS outage, cần handler được kiểm thử; không giả định class custom tự đảm bảo response status.
9. Việc truyền nguyên map metadata vào principal cần đánh giá **PII minimization** và field schema của AS.
10. Với token DPoP/mTLS-bound, **không chỉ dựa vào `active:true` + scope** mà phải kiểm tra sender proof tương ứng.

Code đặt trọng tâm ở **request WebClient và trust boundary**, không tuyên bố là một thư viện kiểm toán bảo mật hoàn chỉnh.

## 8. Gắn custom introspector vào Spring Security WebFlux

Ví dụ dùng `SecurityWebFilterChain`:

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ResourceServerSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector introspector
    ) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll()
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

Các điều kiện cần đáp ứng:

- Có đúng một `ReactiveOpaqueTokenIntrospector` được wiring theo profile hoặc dùng qualifier rõ ràng.
- Bean introspector được khởi tạo bằng **trusted config** và WebClient đúng TLS/caller auth.
- Endpoint không có nhiều filter chains với matcher không rõ làm route bỏ qua validation.
- Route `GET` cần `SCOPE_orders.read`.
- Route `POST` cần `SCOPE_orders.write`.
- Domain service vẫn kiểm tra **owner/tenant**.
- Nếu app dùng cookies/browser session, phân tích **CSRF** thay vì mặc định coi cấu hình API Bearer là đủ.

### 8.1. Tạo bean introspector từ cấu hình

Mẫu wiring:

```java
import java.net.URI;
import java.time.Clock;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class IntrospectionClientConfiguration {

    @Bean
    ReactiveOpaqueTokenIntrospector customOpaqueIntrospector(
            WebClient.Builder webClientBuilder,
            @Value("${app.security.introspection.uri}") String uri,
            @Value("${app.security.introspection.caller-id}")
                String callerId,
            @Value("${app.security.introspection.caller-secret}")
                String callerSecret,
            @Value("${app.security.introspection.expected-audience}")
                String audience
    ) {
        // Build a client for this security boundary.
        // Configure TLS, connection pool and response limits separately.
        WebClient dedicatedClient = webClientBuilder.build();

        return new WebClientReactiveOpaqueIntrospector(
            dedicatedClient,
            URI.create(uri),
            callerId,
            callerSecret,
            audience,
            Duration.ofSeconds(2),
            Clock.systemUTC()
        );
    }
}
```

**Đây là wiring minh họa.** Để production, tách config vào immutable `@ConfigurationProperties` có validation; áp AS URI allowlist, TLS trust store, timeout và connection pool; đảm bảo không ghi secret trong Bean `toString()` hay Actuator.

### 8.2. Không tạo bean circular dependency

Sai:

```java
@Bean
ReactiveOpaqueTokenIntrospector introspector(
        ReactiveOpaqueTokenIntrospector introspector
) {
    return new CustomWrapper(introspector);
}
```

Bean tự inject chính kiểu mà nó đang tạo có thể dẫn tới **circular dependency** hoặc chọn sai delegate. Nếu cần decorator, xây delegate rõ tên/qualifier hoặc dùng factory method theo version.

### 8.3. Không tự `subscribe()` trong Bean

`ReactiveOpaqueTokenIntrospector` trả `Mono` để Spring Security quản lý subscription trên đường request. Không gọi introspection trong bean startup chỉ để lấy principal của một token production hardcoded; không dùng một token production làm health check.

## 9. Xác thực caller: client ID và client secret

AS introspection là **protected endpoint**. Resource Server cần quyền phù hợp để hỏi trạng thái token.

| Credential | Hướng sử dụng | Ai sở hữu |
| --- | --- | --- |
| `Authorization: Bearer T` | Client → Orders API | OAuth client/holder |
| `token=T` ở body introspection | Orders API → AS | RS chuyển credential cần kiểm tra |
| `Authorization: Basic ...` | Orders API → AS | RS introspection identity |
| `client_id` trong AS response | AS → Orders API | Client được cấp token, không nhất thiết là RS |

### 9.1. Không dùng secret của frontend

SPA/public OAuth client không có cách giữ bí mật một client secret trong JavaScript bundle. **Introspection client secret là server-side credential**, không bao giờ gửi xuống browser, mobile app hoặc frontend configuration.

### 9.2. Quyền introspection tối thiểu

AS nên giới hạn caller `orders-resource-server` để chỉ introspect token/resource/issuer trong phạm vi cho phép, nếu AS hỗ trợ. Caller authentication **không** tương đương quyền truy vấn toàn bộ user/token của mọi tenant.

### 9.3. Rotation secret

Nếu RS dùng secret A và AS đổi sang B:

```text
Before:
  AS accepts A
  RS uses A

Safe overlap when supported:
  AS accepts A and B
  RS rolls out B to all replicas

After:
  AS accepts B
  RS uses B
```

Một replica còn dùng A sau khi AS tắt A sẽ gặp AS HTTP 401. Đây là **lỗi caller authentication**, không chứng minh token người dùng bị revoke.

Nếu AS chỉ hỗ trợ **một secret duy nhất**, không được khẳng định có thể rotation zero downtime; cần strategy/maintenance window hoặc caller registration mới theo capability AS.

### 9.4. Basic và encoding

RFC 6749 mô tả cách truyền client password qua HTTP Basic với quy tắc encoding. `setBasicAuth` của Spring là API biểu diễn HTTP Basic thông dụng; khi ID/secret chứa ký tự đặc biệt, phải kiểm tra **khả năng tương thích RFC và AS implementation**. Không tự Base64 ghép `clientId + ":" + secret` rồi cho rằng mọi ký tự đều xử lý đúng.

## 10. Phân biệt `retrieve()` và `exchangeToMono()`

WebClient hỗ trợ nhiều cách đọc response.

### 10.1. `retrieve()`

```java
webClient.post()
    .uri(trustedIntrospectionUri)
    .body(BodyInserters.fromFormData("token", token))
    .retrieve()
    .bodyToMono(new ParameterizedTypeReference<Map<String,Object>>() {});
```

Ưu điểm: gọn, dễ khai báo `onStatus(...)` cho HTTP error. Tuy nhiên cần chủ động **không log error response body** nếu AS có metadata nhạy cảm, và không biến non-2xx thành principal.

### 10.2. `exchangeToMono()`

Khi cần kiểm soát response theo status:

```java
return webClient.post()
    .uri(trustedIntrospectionUri)
    .body(BodyInserters.fromFormData("token", rawToken))
    .exchangeToMono(response -> {
        if (!response.statusCode().is2xxSuccessful()) {
            return Mono.error(
                new IllegalStateException("AS introspection HTTP error")
            );
        }
        return response.bodyToMono(
            new ParameterizedTypeReference<Map<String, Object>>() {}
        );
    });
```

**Đoạn này chỉ minh họa khác biệt API**, thiếu caller auth/TLS validation/`active` check và không phải introspector hoàn chỉnh. Với `exchangeToMono()`, cần xử lý body/resource lifecycle theo contract của WebClient và Spring version; không tự giữ reference tới response để dùng sau khi publisher kết thúc.

### 10.3. Chọn cách nào?

| Nhu cầu | Thường phù hợp |
| --- | --- |
| JSON 200 bình thường, lỗi theo predicate | `retrieve()` + `onStatus` |
| Phân loại theo nhiều status/content types | `exchangeToMono()` |
| AS trả JWT introspection response theo RFC 9701 | Parser/validator profile riêng; không chỉ parse Map |
| Cần phân biệt 401 caller auth và 429 rate limit | Either API, với error classification an toàn |

**Không có API nào tự giải quyết authorization**; `active` và policy vẫn cần được kiểm tra.

## 11. HTTP error: đừng nhầm 401 của AS với 401 của RS

Ví dụ AS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Có thể do RS client ID/secret sai hoặc hết hạn. Đây **không tự chứng minh** Bearer access token T đã bị revoke.

So sánh:

| Kết quả | Nghĩa | Hướng xử lý |
| --- | --- | --- |
| HTTP 200 + `active:true` | Token đang active theo AS | Tiếp tục validation và authorization |
| HTTP 200 + `active:false` | Token inactive | Từ chối token |
| HTTP 200 + `active:"true"` | Sai kiểu `active` | Từ chối |
| HTTP 200 thiếu `active` | Response thiếu field bắt buộc | Từ chối |
| HTTP 400 | Introspection request sai contract | Không cấp quyền; sửa integration |
| HTTP 401 | Caller RS chưa xác thực hợp lệ | Rotate/sửa credential RS, không fail open |
| HTTP 403 | Caller RS không có quyền introspect | Sửa AS caller policy, không nâng admin bừa bãi |
| HTTP 429 | AS rate limit | Backoff có giới hạn |
| HTTP 500/503 | AS/dependency không hoạt động | Không cấp quyền nếu cache không đủ mới |
| Timeout/DNS/TLS lỗi | Không có response tin cậy | Fail closed, quan sát dependency |
| JSON malformed | Schema contract lỗi | Không tạo principal |

### 11.1. Error classification có ích

Một custom client có thể phân loại:

```text
AS_CALLER_AUTH_FAILED
AS_CALLER_NOT_AUTHORIZED
AS_RATE_LIMITED
AS_UNAVAILABLE
AS_TIMEOUT
AS_PROTOCOL_ERROR
TOKEN_INACTIVE
TOKEN_AUDIENCE_MISMATCH
TOKEN_SCOPE_MISSING
TOKEN_EXPIRED
```

Đây là **mã nội bộ minh họa**, không phải OAuth error codes chuẩn. Đừng đưa cả stack trace/AS secrets vào response công khai.

### 11.2. Không trả 401 cho mọi lỗi một cách vô ý

Nếu client token thật sự không hợp lệ, RS thường trả `401 invalid_token`. Nhưng nếu AS mất kết nối, client không thể tự sửa bằng việc đăng nhập lại. Một API có thể chọn `503` cho dependency outage bằng một handler được kiểm thử.

**Spring Security mặc định có thể map custom exceptions khác nhau tùy version và configuration**. Không khẳng định rằng ném `IntrospectionUpstreamException` tự động làm HTTP response 503; cần kiểm thử behavior trong filter chain.

### 11.3. Không biến AS 401 thành token inactive cache

Nếu RS credential bị rotate sai, lỗi sẽ lặp lại cho **mọi token**, không chỉ một user. Không negative-cache mọi access token như revoked vì AS đang từ chối caller; đó là lỗi **RS→AS** cần alert vận hành.

## 12. Timeout và circuit breaker

### 12.1. `Mono.timeout` kiểm soát thời gian xử lý

```java
return callIntrospectionWithWebClient(token)
    .timeout(Duration.ofSeconds(2));
```

Khi timeout, publisher phát error và có thể cancel request đang chờ. Đây là **giới hạn ở reactive chain**, nhưng production còn cần cấu hình connection establishment, HTTP response timeout và pool acquisition timeout tại transport.

### 12.2. Đặt timeout theo latency budget

Ví dụ giả định:

| Thành phần | Mục tiêu minh họa |
| --- | --- |
| Gateway deadline | 3 giây |
| RS business processing budget | 1 giây |
| Introspection budget | 500 ms |
| Network/response margin | Phần còn lại |

Các số trên là **minh họa**, không phải SLA của OAuth. Cần đo P95/P99 AS latency và overhead TLS/connection pool thực tế.

### 12.3. Reactor Netty transport timeout

Nếu dùng Reactor Netty làm connector, các tùy chọn thường có thể cấu hình:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;

HttpClient httpClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
    .responseTimeout(Duration.ofSeconds(2))
    .followRedirect(false);
```

Có thể kết hợp với `ReactorClientHttpConnector` và WebClient builder. **API/khả năng pool, TLS, proxy và DNS tùy version**, phải kiểm tra project BOM.

### 12.4. Bounded response body

AS metadata thường nhỏ. Dùng codec limit phù hợp để tránh response bất thường gây tốn memory:

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;

ExchangeStrategies strategies = ExchangeStrategies.builder()
    .codecs(codecs ->
        codecs.defaultCodecs().maxInMemorySize(16 * 1024)
    )
    .build();
```

**16 KiB chỉ là ví dụ**, cần điều chỉnh theo AS metadata contract; quá thấp có thể làm thất bại token hợp lệ, quá cao làm tăng risk từ response lớn.

### 12.5. Circuit breaker và bulkhead

AS chậm có thể khiến hàng nghìn requests cùng chờ introspection. Cần:

- Maximum concurrent introspection calls.
- Connection pool giới hạn.
- Bounded queue/backpressure.
- Per-issuer rate limit.
- Circuit breaker cho AS unhealthy.
- Metrics/cảnh báo ở cache miss và AS error.

**Circuit breaker open không đồng nghĩa token active**. Khi không còn cache hợp lệ, request phải fail closed hoặc nhận dependency error.

## 13. Retry có giới hạn: khi nào được phép?

Introspection là **POST** theo RFC 7662 nhưng có mục tiêu **đọc trạng thái**. Việc retry cần theo **AS contract**, không mặc định POST nào cũng an toàn trong mọi implementation.

| Tình huống | Retry? | Lý do |
| --- | --- | --- |
| HTTP 200 + `active:false` | **Không** | Kết luận token inactive |
| HTTP 401/403 caller auth | **Không tự động** | Cần sửa credential/permission |
| HTTP 400 schema error | **Không** | Sai request |
| HTTP 429 | Có thể, bounded và `Retry-After` nếu hỗ trợ | Tránh làm quá tải AS |
| HTTP 5xx | Có thể, bounded/backoff | Lỗi tạm thời |
| Connect timeout | Có thể, bounded | Kiểm soát total deadline |
| TLS certificate mismatch | **Không** | Trust violation |
| Wrong audience/scope | **Không** | Policy reject, không phải network failure |

### 13.1. Anti-pattern retry mọi Exception

Sai:

```java
// PHẢN VÍ DỤ: retry vô hạn, cả lỗi token inactive và Basic 401.
callIntrospection(token).retry();
```

Hậu quả:

- AS outage gây request storm.
- Token invalid bị gọi nhiều lần không cần thiết.
- Tăng latency và connection pool exhaustion.
- Có thể làm quá hạn gateway deadline.

### 13.2. Retry giới hạn theo lỗi

Pseudocode:

```text
if error == AS_RATE_LIMITED or error == AS_TEMPORARY_UNAVAILABLE:
    retry at most N times with backoff+jitter
    only while totalRequestDeadline not exceeded
else:
    do not retry
```

**N** là cấu hình theo latency budget, không phải số bất biến. Ứng dụng cần giới hạn concurrency tổng thể; retry làm tăng **số outbound AS calls** trên mỗi inbound request.

### 13.3. Không tự fallback sang AS không tin cậy

Sai:

```text
Primary AS down
  -> POST raw token + RS Basic secret
     to URL from X-Fallback-AS header
```

Đây là đường **SSRF và token/credential exfiltration**. Failover chỉ sang endpoint AS được quản trị tin cậy, đúng issuer và TLS policy.

## 14. Scope mapping: từ response sang `SCOPE_` authorities

AS trả:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "sub": "user-42"
}
```

Spring Resource Server thường dùng authorities:

```text
SCOPE_orders.read
SCOPE_orders.write
```

Đây là **namespace Spring Security**, không phải prefix bắt buộc AS thêm vào `scope`.

### 14.1. Exact scope match

Một policy:

```java
.hasAuthority("SCOPE_orders.read")
```

không được thỏa bởi:

```text
SCOPE_orders.readall
SCOPE_orders.read:all
SCOPE_Orders.Read
SCOPE_orders.write
```

Tránh `contains("read")` hoặc prefix checking.

### 14.2. `scope` theo RFC 7662 là string

Chuẩn thường dùng:

```json
{"scope": "orders.read orders.write"}
```

Nếu provider trả:

```json
{"scp": ["orders.read", "orders.write"]}
```

đó là extension/contract khác; chỉ ánh xạ khi đã xác minh schema của AS. Không tự merge mọi claim tên gần giống thành authorities.

### 14.3. Không suy scope từ client registration

Một OAuth client có thể **được phép yêu cầu** nhiều scopes nhưng token cụ thể chỉ được cấp ít hơn. Không lấy danh sách scopes trong AS client registration để gắn vào mọi token của client.

### 14.4. Không cấp role từ raw token

Sai:

```java
// PHẢN VÍ DỤ:
if (rawToken.startsWith("admin_")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
```

Opaque token không có hợp đồng phản ánh role ở prefix. Chỉ ánh xạ từ metadata/entitlement đã được nguồn có thẩm quyền xác minh.

## 15. Audience: bước thiếu phổ biến trong custom WebClient

Một AS có thể trả:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Nếu Orders RS chỉ check `active` và scope, token dành cho Billing có thể bị dùng sai đối tượng. **Phải có expected audience validation**.

### 15.1. String hoặc collection

Theo introspection contract, `aud` có thể là:

```json
{"aud": "https://api.orders.example"}
```

hoặc:

```json
{
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ]
}
```

Chỉ chấp nhận đúng expected resource ID theo policy.

### 15.2. Không match theo prefix host

Sai:

```text
aud.startsWith("https://api.orders.example")
```

Nó có thể nhận nhầm:

```text
https://api.orders.example.attacker.test
```

So khớp theo **resource identifier chính xác** hoặc policy chuẩn hóa được AS–RS định nghĩa rõ. Không tự parse hostname rồi bỏ path/resource suffix tùy ý.

### 15.3. Đừng dựa vào việc AS caller được phép introspect

Một AS có thể giới hạn RS introspection caller chỉ nhìn token của Orders; đó là lớp bảo vệ hữu ích. Tuy nhiên, nếu contract không bảo đảm điều này, **custom introspector vẫn phải check audience**; chỉ có credential AS hợp lệ không tự chứng minh token intended-for-Orders.

## 16. Expiration và clock skew

Introspection response có thể có:

```json
{
  "active": true,
  "exp": 1893456000,
  "iat": 1893455700
}
```

`exp` là **Unix epoch seconds**, không phải milliseconds. Một số AS chỉ trả `active` và không gửi `exp`. Theo RFC 7662 `exp` là optional; nếu ứng dụng yêu cầu TTL/expiry trực tiếp, phải thỏa thuận field này hoặc định nghĩa policy khác.

### 16.1. Chặn token hết hạn

```text
nowSeconds = trustedWallClockUtcSeconds()
if expSeconds <= nowSeconds:
    DENY
```

AS nên đã xét expiration khi tạo `active`, nhưng RS có thể thêm kiểm tra theo policy đặc biệt khi cache metadata.

### 16.2. Không vô ý kéo dài quyền khi cho clock skew

Một khoảng skew nhỏ có thể cần trong một số profile. Với token có `exp`, đừng dùng skew lớn tùy tiện làm token còn được chấp nhận lâu sau expiration. Nếu bảo mật ưu tiên nghiêm ngặt, reject khi `exp <= now`.

### 16.3. Không dựa vào `iat` thay `exp`

`iat` cho biết token được cấp lúc nào, **không phải thời điểm hết hạn**. Không tính `expiry = iat + arbitraryLifetime` trừ khi AS–RS contract rõ và policy đã kiểm thử.

## 17. Cache WebClient introspection: tối ưu có điều kiện

Mỗi request có thể làm RS gửi HTTP POST tới AS. Cache metadata giảm latency và AS load, nhưng có thể giữ `active:true` cũ khi token đã revoke.

### 17.1. Cấu trúc cache đúng ngữ cảnh

Pseudocode:

```text
fingerprint = HMAC(cacheKeySecret, rawOpaqueToken)

cacheKey = (
    trustedIssuer,
    introspectionCallerOrResourceContext,
    fingerprint
)

if trustedDenyOverlay.contains(cacheKey):
    REJECT

if cacheEntryExistsAndIsFresh(cacheKey):
    return cachedVerifiedMetadata

response = callTrustedAsWithWebClient(rawOpaqueToken)
validate(response)
cacheVerifiedMetadataWithBoundedTtl(cacheKey, response)
return response
```

**Không dùng raw token** làm metric label/log key. Nếu cache key phải chứa raw token nội bộ, bộ nhớ và telemetry vẫn cần bảo vệ; dùng fingerprint HMAC có khóa riêng giúp giảm việc rò token qua cache diagnostics.

### 17.2. TTL không vượt `exp`

```text
remaining = max(
    0,
    expSeconds - trustedNowSeconds - skewMargin
)

positiveTtl = min(configuredMaxTtl, remaining)
```

Nếu `exp` thiếu, dùng TTL hữu hạn theo AS–RS contract hoặc không cache trên đường nhạy cảm. Đừng giả định active token có thời hạn vô hạn.

### 17.3. Revocation và stale allow

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client / Attacker
    participant RS as Spring RS
    participant C as Introspection Cache
    participant AS as Authorization Server
    CL->>RS: Bearer T
    RS->>AS: POST /introspect T
    AS-->>RS: active=true
    RS->>C: Cache T active=true
    Note over AS: T is revoked
    CL->>RS: Bearer T again
    RS->>C: Lookup
    C-->>RS: Cached active=true may be stale
    AS-->>C: Trusted deny/invalidate event if supported
    C->>C: Evict active; store deny marker
    CL->>RS: Bearer T again
    RS-->>CL: DENY after fresh state
```

**RFC 7009** revocation HTTP 200 không tự chứng minh mọi RS đã loại cached allow. Cần **revoke-to-deny SLO** và test thực tế nhiều replicas.

### 17.4. Response active đến muộn sau deny

```text
T0: AS reads active=true for T.
T1: AS revokes T.
T2: RS receives trusted deny event version=42.
T3: Old active=true WebClient response arrives after T2.

Expected:
  deny marker wins
  old active response must not revive T
```

Nếu có event/version từ AS hoặc control plane tin cậy, đảm bảo **deny precedence**, idempotency, handling of out-of-order events và cache fencing. Chỉ `cache.evict(T)` mà không xét race có thể chưa đủ.

### 17.5. Đừng cache `Mono` lỗi vô hạn

Trong Reactor, một cached publisher có thể lưu cả **success, empty và error signal** tùy operator. Nếu cache `Mono` lỗi AS 500 hoặc caller credential cũ vô thời hạn, RS có thể tiếp tục từ chối request sau khi dependency đã phục hồi. Thiết kế **TTL cho positive/negative/error** riêng; tránh biến exception tạm thời thành trạng thái token.

## 18. Không cache domain authorization theo token scope đơn lẻ

Token có `scope=orders.read` nhưng user có thể bị gỡ khỏi tenant sau đó. Một cached principal `SCOPE_orders.read` không chứng minh user vẫn có quyền đọc `ord-123`.

```text
Token gate:
  active, aud, scope, exp

Domain gate:
  subject/client, tenant, object, operation, current ACL/policy
```

**Không trả toàn bộ order trong tenant chỉ vì scope đúng**. Lọc dữ liệu ở service/repository theo identity và policy đã xác minh.

## 19. DPoP và mTLS: WebClient introspection không phải proof của token holder

### 19.1. DPoP-bound access token (RFC 9449)

Một token có thể có:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

Để chấp nhận request DPoP, RS còn phải kiểm tra client proof:

- Chữ ký DPoP proof JWT.
- Public JWK thumbprint khớp `cnf.jkt`.
- `htm`/`htu` đúng request.
- `ath` khớp access token.
- `iat`/`jti` hợp lệ và không replay.
- Nonce nếu server yêu cầu.

**`WebClient` của RS gửi POST introspection** chỉ hỏi AS; nó **không tự verify DPoP proof ở request client→RS**. Nếu profile yêu cầu DPoP mà ứng dụng chỉ bật opaque introspection, cần cấu hình/filter validation bổ sung theo Spring version.

### 19.2. mTLS certificate-bound token (RFC 8705)

AS có thể trả:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

Phải so với thumbprint certificate của **client đã được xác thực trong TLS inbound**. Nếu TLS terminate ở gateway, RS chỉ được tin verified certificate context qua kênh/gateway identity đã xác thực.

**mTLS RS→AS** để gọi introspection và **mTLS Client→RS** để chứng minh token holder có thể là **hai cặp certificate/khóa khác nhau**. Đừng lấy certificate outbound của WebClient làm bằng chứng token holder.

### 19.3. Không downgrade sender-constrained token sang Bearer

Nếu token yêu cầu proof, `active:true` và `SCOPE_orders.read` chưa đủ. Reject request thiếu proof/certificate; không fallback sang `Authorization: Bearer` chỉ để giữ compatibility.

## 20. Bảo mật WebClient filters, logs và tracing

Custom WebClient thường được instrument bằng filter:

```java
WebClient.builder()
    .filter((request, next) -> {
        // Logging policy must redact secrets.
        return next.exchange(request);
    })
    .build();
```

Đây là một extension point hữu ích cho metrics nhưng cực kỳ nguy hiểm nếu developer ghi nguyên HTTP request/response.

### 20.1. Những thứ tuyệt đối không log

- `Authorization: Basic ...` của RS.
- `token=...` trong form body.
- `Authorization: Bearer ...` inbound.
- Refresh token, session cookie, DPoP proof.
- Client private key, mTLS key/cert secret.
- Full introspection JSON chứa `sub` hoặc metadata nhạy cảm nếu không cần.
- Traces có URL query chứa token.
- Config dump/Actuator `/env` có secret.

### 20.2. Log tối thiểu

```json
{
  "component": "OAuthIntrospectionWebClient",
  "asAlias": "primary-auth",
  "callerAlias": "orders-resource-server",
  "result": "ACTIVE",
  "httpStatus": 200,
  "elapsedMs": 41,
  "cache": "MISS",
  "traceId": "trace-example",
  "credential": "REDACTED"
}
```

Các dữ liệu là giả định. `callerAlias` và route metadata cũng có thể nhạy cảm, phải theo log access policy.

### 20.3. Error path dễ rò secret

Khi AS trả 401, developer thường bật “wire logging” để debug Basic header. **Basic Base64 giải mã được**. Chỉ ghi **secret version reference**, caller ID an toàn và error class, không ghi credential.

### 20.4. Hạn chế dữ liệu phản hồi

Nếu chỉ cần `sub`, `aud`, `scope`, `exp` và `cnf`, đừng lưu toàn bộ response có PII vào cache/tracing. Chọn metadata fields theo AS–RS contract và retention requirements.

## 21. Multi-issuer và multi-resource khi dùng WebClient

Một Orders RS có thể tin hai AS:

```text
AS-A: https://auth-a.example/oauth2/introspect
AS-B: https://auth-b.example/oauth2/introspect
```

Nhưng opaque token **không tự mang issuer có thể verify offline**, nên không được:

```java
// PHẢN VÍ DỤ:
String url = request.getHeader("X-Issuer-Url");
webClient.post().uri(url).bodyValue(rawToken);
```

Hậu quả: gửi raw token/RS caller secret tới host attacker kiểm soát (**SSRF/token exfiltration**).

### 21.1. Trusted routing

Chỉ chọn endpoint từ:

- Configured issuer registry/allowlist.
- Gateway/service identity đã xác thực.
- Route/resource context được quản trị.
- Tenant context đã được verify theo trust contract.

Không chọn theo hostname do client gửi hoặc parser đọc payload opaque chưa xác minh.

### 21.2. Mỗi AS có caller credential riêng

```text
AS-A:
  uri = trusted A URI
  caller = orders-rs-at-A
  secret = secret-A

AS-B:
  uri = trusted B URI
  caller = orders-rs-at-B
  secret = secret-B
```

Một shared `WebClient` có **default Basic Authorization header** rồi được dùng cho AS-A và AS-B có thể làm lộ secret A sang B. Hãy dùng **dedicated per-issuer client/config** hoặc gắn authentication header trên đúng request với URI đã pin.

### 21.3. Cache phải tách issuer/resource

Không dùng metadata `active:true` của AS-A làm bằng chứng cho một token ở AS-B. Token string collision, subject collision và scope-name collision đều cần được loại trừ bằng trusted context.

## 22. WebClient và TLS: cấu hình đúng trust boundary

Một outbound HTTPS request có thể đi qua egress proxy, service mesh hoặc load balancer. Hãy xác định:

1. DNS AS endpoint trỏ tới nơi nào?
2. TLS certificate/hostname verification được thực hiện ở hop nào?
3. Có HTTP CONNECT proxy hay TLS interception không?
4. Proxy có nhìn thấy/log Basic auth và form body không?
5. WebClient có follow redirect không? Credential có bị forward ngoài AS host không?
6. Client certificate nào được dùng nếu AS yêu cầu mTLS?
7. Caller credential được nạp/reload thế nào trong runtime?
8. AS response size/mime type nào được cho phép?

### 22.1. Không tắt hostname verification

Sai:

```text
Trust all certificates
Disable hostname validation
Send Basic Authorization and opaque token anyway
```

Kết nối HTTPS mà không verify đúng AS identity có thể chịu MITM và rò cả token lẫn client secret.

### 22.2. Không đưa secret vào URL

Sai:

```text
https://client:secret@auth.example/oauth2/introspect
https://auth.example/oauth2/introspect?client_secret=SECRET
```

URL có thể đi vào config dumps, logs và metrics. Dùng client authentication được AS hỗ trợ, với secret từ secret manager.

### 22.3. Không gắn Basic credentials toàn cục cho WebClient đa mục đích

Sai kiến trúc:

```text
Application-wide WebClient:
  default Authorization: Basic orders-rs-secret
  used for AS introspection + arbitrary outbound HTTP URLs
```

Một call không liên quan có thể gửi secret đến host khác. Hãy **tách dedicated WebClient** hoặc kiểm soát credentials per-request tại fixed AS URI; không sử dụng untrusted redirect/URL.

## 23. Test HTTP contract thực, không chỉ mock principal

Một unit test dùng `mockOpaqueToken()`/mock principal có thể bỏ qua WebClient; nó chỉ chứng minh Security rule, không chứng minh HTTP POST đúng.

Cần ít nhất:

1. **Unit test** cho parser/validator metadata.
2. **HTTP contract test** cho WebClient request tới AS mock.
3. **Reactive security integration test** với `WebTestClient`.
4. **End-to-end test** qua gateway/network nếu production có proxy/mesh.
5. **Revocation/cache test** để đo stale-allow window.

### 23.1. Contract request expected

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <TEST_RS_CREDENTIAL>

token=opq_SYNTHETIC_TEST_TOKEN&token_type_hint=access_token
```

Test kiểm tra:

- Method POST.
- Exact path/host configured.
- Content-Type form.
- Decoded form token **trùng raw token synthetic**.
- Optional hint nếu code gửi.
- Caller authentication đúng test ID/secret.
- Không có token ở URL.
- Không forward Basic header khi redirect.
- Timeout/error semantics.

### 23.2. Test form encoding với ký tự đặc biệt

```text
Given raw token:
  opq+abc/def==&suffix

When WebClient introspects it

Then AS mock receives:
  form field "token" exactly equals "opq+abc/def==&suffix"

And URL does not contain token.
```

Token opaque có thể chứa ký tự cần encode; dùng mock AS kiểm tra **giá trị đã decode**, không chỉ so raw body string.

### 23.3. Test AS response active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Expected principal có `SCOPE_orders.read`, audience đúng, expiration hợp lệ. **Đừng hardcode `exp` cố định trong test chạy theo đồng hồ thật**; dùng fake clock/`Clock.fixed` để kiểm thử ổn định.

### 23.4. Test `StepVerifier`

Pseudocode cấu trúc test:

```java
StepVerifier.create(
        introspector.introspect("opq_SYNTHETIC_TEST_TOKEN")
    )
    .assertNext(principal -> {
        assertThat(principal.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("SCOPE_orders.read");
    })
    .verifyComplete();
```

Test này yêu cầu một **mock AS HTTP fixture** và constructor/config đã setup, không phải method test standalone chạy được khi copy nguyên. `StepVerifier` không tự khẳng định WebClient gửi form/Basic đúng; cần assert trên mock server's recorded request.

### 23.5. Test `WebTestClient`

```java
webTestClient.get()
    .uri("/api/orders/ord-123")
    .headers(headers ->
        headers.setBearerAuth("opq_SYNTHETIC_TEST_TOKEN")
    )
    .exchange()
    .expectStatus().isOk();
```

Chỉ được kỳ vọng 200 nếu **mock AS trả token active, đúng audience/scope và order fixture thuộc quyền principal**. Muốn test authentication thật, hãy đi qua WebFlux filter chain và WebClient introspection, không chèn sẵn một Authentication mock.

### 23.6. AS mock HTTP không phải AS production

Dùng synthetic secrets và token. Không gửi token production sang WireMock/mock server/public converter website. Nếu mock server chạy HTTP plaintext localhost trong isolated test, production code vẫn phải **enforce HTTPS** với production config; tránh tắt security check bằng một flag vô tình có thể được bật production.

## 24. Ma trận kiểm thử: custom WebClient introspector

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Bearer token tới protected route | Introspector nhận token |
| 02 | Thiếu Bearer token | Protected route từ chối |
| 03 | WebClient gửi POST tới fixed AS | Contract đúng |
| 04 | WebClient gửi GET thay POST | Contract test phát hiện |
| 05 | Form có `token` | Đúng RFC 7662 |
| 06 | Body JSON thay form-urlencoded | Test chặn |
| 07 | Token chứa `+`, `&`, `=` | Form encoder giữ nguyên giá trị |
| 08 | Token bị đưa vào URL query | Test chặn leakage |
| 09 | `token_type_hint` thiếu | Không tự coi là invalid nếu AS contract không yêu cầu |
| 10 | Hint `refresh_token` được gửi nhầm | Không dùng hint làm bằng chứng token type |
| 11 | AS Basic caller secret đúng | AS xử lý request |
| 12 | AS Basic caller secret sai | Caller auth fail, không tạo principal |
| 13 | RS caller không có quyền introspect | Không cấp quyền |
| 14 | WebClient forward Basic secret tới redirected host | Test chặn |
| 15 | Introspection URI đến từ HTTP header client | Chặn SSRF |
| 16 | URI sử dụng HTTP ở production | Reject config |
| 17 | TLS certificate chain invalid | Reject connection |
| 18 | TLS hostname mismatch | Reject connection |
| 19 | Proxy ghi Basic Authorization header | Redaction test chặn |
| 20 | AS trả HTTP 200 + `active:true` | Tiếp tục validation |
| 21 | AS trả HTTP 200 + `active:false` | Bad token, deny |
| 22 | AS trả `active:"true"` | Không ép kiểu thành true |
| 23 | AS trả `active:1` | Không coi là boolean true |
| 24 | AS trả thiếu `active` | Deny |
| 25 | AS trả JSON malformed | Không tạo principal |
| 26 | AS trả body trống | Dependency/protocol error |
| 27 | AS trả response quá lớn | Bound memory, deny |
| 28 | AS HTTP 400 | Không retry vô hạn |
| 29 | AS HTTP 401 | Phân biệt caller auth với token inactive |
| 30 | AS HTTP 403 | Không nâng caller privilege |
| 31 | AS HTTP 429 | Bounded backoff, không fail open |
| 32 | AS HTTP 503 | Fail closed nếu không có cache hợp lệ |
| 33 | DNS/connection timeout | Không cấp principal |
| 34 | Mono timeout | Error được propagates đúng |
| 35 | Bật `.retry()` vô hạn | Test phát hiện request storm |
| 36 | 1000 token random đồng thời | Concurrency/rate limit bảo vệ AS |
| 37 | Token đúng audience Orders | Tiếp tục gate |
| 38 | Token audience Billing | Orders deny |
| 39 | Token audience string gần giống Orders | Exact match deny |
| 40 | Token audience array gồm Orders | Cho xét tiếp nếu profile hỗ trợ |
| 41 | Metadata `aud` thiếu theo contract bắt buộc | Deny |
| 42 | `scope="orders.read"` | Có `SCOPE_orders.read` |
| 43 | `scope="orders.read orders.write"` | Hai authorities đúng |
| 44 | `scope="orders.readall"` | Không tự sinh `SCOPE_orders.read` |
| 45 | Scope là JSON number | Reject hoặc không cấp quyền theo policy |
| 46 | Scope chỉ có `billing.admin` | Không cấp Orders authority |
| 47 | Token active nhưng thiếu scope | Không qua route cần scope |
| 48 | Token `sub` thiếu, `client_id` hợp lệ | Client-credentials policy phù hợp |
| 49 | Token thiếu cả `sub` và `client_id` theo contract | Deny |
| 50 | Token `exp` vừa hết hạn | Deny |
| 51 | Token `exp` là milliseconds nhầm seconds | Schema/clock tests phát hiện |
| 52 | Token `exp` thiếu theo demo contract | Deny |
| 53 | Token `exp` Number không nguyên/overflow | Strict metadata test deny |
| 54 | HTTP caller Basic authenticated nhưng token wrong aud | Deny |
| 55 | Bearer token đúng scope nhưng tenant khác | Domain policy deny |
| 56 | Token user đúng scope nhưng object không thuộc user | Domain policy deny |
| 57 | AS revoke T, introspection mới active=false | Deny |
| 58 | AS revoke T, positive cache stale | Đo revoke-to-deny |
| 59 | Deny event tới trước response active cũ | Deny vẫn thắng |
| 60 | Cache TTL vượt `exp` | Reject cache policy |
| 61 | Cache key không phân biệt issuer | Không cho dùng chéo |
| 62 | Mono cache lưu error AS 500 vô hạn | Test phát hiện |
| 63 | AS-B được chọn bằng X-Issuer-Url | Chặn SSRF/exfiltration |
| 64 | WebClient chung có Basic secret cho unrelated host | Không làm lộ secret |
| 65 | AS caller secret rotate A→B, một pod dùng A | Alert vận hành; fail closed |
| 66 | AS outage + expired cache | Không ALLOW |
| 67 | AS outage + fresh cache theo documented policy | Xử lý đúng policy |
| 68 | WebFlux introspector gọi `block()` event-loop | Test/architecture review chặn |
| 69 | Code gọi `subscribe()` rồi return principal giả | Security test chặn |
| 70 | `onErrorResume` trả `active:true` | Fail-open test chặn |
| 71 | DPoP token có scope nhưng proof thiếu | Deny |
| 72 | DPoP proof `cnf.jkt` mismatch | Deny |
| 73 | DPoP `jti` replay | Anti-replay deny |
| 74 | mTLS-bound token với wrong cert | Deny |
| 75 | RS mTLS outbound cert bị nhầm holder cert inbound | Trust-boundary test phát hiện |
| 76 | Signed introspection JWT response RFC 9701 | Verify signature/issuer/audience đúng profile |
| 77 | Custom introspector parse signed response như JSON | Protocol test chặn |
| 78 | Metadata PII được log nguyên | Logging test chặn |
| 79 | Basic header bị log Base64 trong exception | Redaction test chặn |
| 80 | Trace URL chứa raw token | Test chặn |
| 81 | Codec buffer nhỏ hơn metadata contract | Test xác định limit phù hợp |
| 82 | WebClient response body được đọc nhiều lần | Reactive lifecycle test |
| 83 | Request bị cancel khi client disconnect | In-flight call được quản lý đúng |
| 84 | Retry 429 vượt total deadline | Test chặn |
| 85 | Wrong AS content type | Schema/contract policy reject |
| 86 | API route chỉ `authenticated()` nhưng cần `orders.read` | Test phát hiện thiếu scope gate |
| 87 | Missing `@EnableMethodSecurity` | Test phát hiện method policy không chạy |
| 88 | Spring MVC gọi reactive introspector.block() không kiểm soát | Architecture/performance review |
| 89 | Spring Security upgrade thay HTTP client/config API | Contract regression test |
| 90 | Test mock principal pass nhưng HTTP Basic thực sai | AS contract test phát hiện |

Ma trận bao trùm cả **token authentication**, **HTTP contract** và **authorization**, nhưng không đồng nghĩa mọi check đã được implementation minh họa tự cung cấp. Các trường hợp thiếu (như strict NumericDate parsing, DPoP proof, mTLS certificate binding và retry policy) cần triển khai thành component riêng theo profile.

## 25. Runbook khi WebClient introspection gặp sự cố

### 25.1. Mọi request trả 401 sau deploy

Kiểm tra:

1. Inbound Bearer token có tới đúng filter chain không?
2. Custom `ReactiveOpaqueTokenIntrospector` bean có được wiring không?
3. AS URI có đúng môi trường, đúng issuer/resource không?
4. WebClient có gửi đúng Basic caller auth không?
5. Caller ID/secret có được lấy từ vault/env đúng version không?
6. AS trả HTTP 401 caller auth hay HTTP 200 `active:false`?
7. Metadata có thiếu `aud`/`exp` theo custom contract không?
8. Security route dùng đúng `SCOPE_orders.read` chưa?
9. Domain policy có chặn tenant/owner không?

**Đừng bật `permitAll` hoặc bỏ introspection** để chữa 401.

### 25.2. Sau rotation, chỉ một replica bị lỗi

Khả năng: pod cũ vẫn giữ secret A. Kiểm tra deployment revision, environment/secret version reference và caller-auth failures theo instance; không in secret.

Nếu AS đã disable A và A bị lộ, không bật lại A chỉ để giữ một pod hoạt động. Rollout B hoặc xử lý availability theo playbook.

### 25.3. AS 200 nhưng RS vẫn không cho qua

Đọc **kết quả xác minh an toàn**:

- `active` có boolean true?
- Audience có đúng Orders?
- `scope` có `orders.read`?
- `exp` còn hạn?
- `sub`/`client_id` có đủ theo profile?
- `SCOPE_` authority map đúng?
- Tenant/order ACL có cho phép?
- Sender proof/cert có khớp?

Không log full introspection payload production nếu chứa PII.

### 25.4. AS 5xx/timeout làm toàn API chậm

- Đo P95/P99 WebClient latency và QPS.
- Kiểm tra connection pool, DNS, TLS, proxy.
- Xem có token spraying/invalid credentials storm không.
- Cấu hình bounded timeouts/concurrency/backoff.
- Cache metadata theo TTL/exp/revocation SLO nếu phù hợp.
- Chặn request mới khi mất bằng chứng xác thực thay vì fail open.
- Phân biệt SLO/health của AS và RS để khắc phục đúng tầng.

### 25.5. Token đã revoke vẫn gọi được

- AS có thực sự trả `active:false` cho token T không?
- Custom cache có giữ principal/authorities quá TTL?
- WebClient request có gửi đúng token vào AS không?
- Có stale response ghi đè deny marker không?
- Có gateway/region/backend bypass?
- Có token mới cùng grant từ refresh race?
- Domain policy có xử lý quyền động ngoài token không?

Đo **AS-revoke-to-RS-deny latency**, không chỉ nhìn revocation endpoint HTTP 200.

### 25.6. Bật WebClient wiretap để debug rồi thấy token trong APM

Đây là **token leakage incident**. Cần:

1. Dừng/mask nguồn ghi raw Authorization/body.
2. Hạn chế quyền truy cập log/trace.
3. Revoke token bị lộ theo scope incident nếu cần.
4. Rotate caller secret RS nếu Basic credentials bị lộ.
5. Xác minh nguồn mới không tiếp tục rò.
6. Điều tra misuse và ghi evidence trong khu vực bảo vệ.
7. Thêm regression test cho success/error paths.

## 26. Quy trình thực hành từng bước

Giả sử:

```text
AS:
  https://auth.example/oauth2/introspect

Resource Server:
  https://api.orders.example

Expected audience:
  https://api.orders.example

Required scope:
  GET /api/orders/{id} -> orders.read

Caller introspection:
  orders-resource-server
```

### Bước 1 — Cấu hình đúng AS

Khai báo fixed HTTPS URI, caller ID và secret reference. Không đưa client secret thật vào Git.

### Bước 2 — Bật WebFlux Resource Server

Thêm starter WebFlux và OAuth Resource Server. Dùng `SecurityWebFilterChain` với `opaqueToken(...introspector(...))`.

### Bước 3 — Tạo dedicated WebClient

Áp TLS trust, timeout, response size và policy không forward credentials. Không dùng một WebClient global với default Basic header cho mọi host.

### Bước 4 — Tạo POST form

Gửi:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <TEST_RS_CREDENTIAL>

token=opq_SYNTHETIC_TEST_TOKEN
```

Test body đã decode khớp token, không có token ở URL.

### Bước 5 — Validate `active`

AS trả:

```json
{"active": false}
```

**Expected:** token bị từ chối, không tạo principal.

### Bước 6 — Validate audience/scope

AS trả:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

**Expected:** `SCOPE_orders.read` được ánh xạ và route xét tiếp domain policy. Đặt fake clock phù hợp với `exp` của fixture.

### Bước 7 — Negative test wrong audience

Đổi `aud` sang Billing và giữ scope `orders.read`. **Expected: DENY**.

### Bước 8 — Negative test AS timeout

AS mock không trả response. `Mono.timeout`/transport timeout phải phát error; **không tạo principal**.

### Bước 9 — Negative test credential rotation

AS từ chối secret A. RS phải không cấp quyền, metrics phân biệt **caller auth failure** với token invalid. Sau rollout B, xác minh mọi replicas.

### Bước 10 — Revocation/cache test

AS ban đầu trả active=true, sau đó commit revoke và trả active=false. Nếu có cache, kiểm tra TTL/deny overlay/revoke-to-deny.

### Bước 11 — Test owner/tenant

Token có đúng scope/aud nhưng order thuộc tenant khác. Domain service phải **DENY**, không trả dữ liệu.

### Bước 12 — Test secret redaction

Kiểm tra AS 401/5xx, WebClient timeout và JSON errors **không in raw token, Basic header, client secret hoặc metadata nhạy cảm**.

## 27. Checklist triển khai production

1. **Chọn đúng stack:** WebFlux reactive dùng `ReactiveOpaqueTokenIntrospector`.
2. **Ưu tiên built-in introspector** nếu RFC 7662 contract phù hợp; custom chỉ khi cần.
3. **Dùng dedicated WebClient** hoặc kiểm soát credentials per request tới AS URI đã pin.
4. **Gửi HTTPS POST** với `application/x-www-form-urlencoded`.
5. **Dùng `BodyInserters.fromFormData`** để encode token chính xác.
6. **Không gửi token trong query URL** hoặc đến endpoint do client chọn.
7. **Xác thực RS caller với AS** bằng method được hỗ trợ.
8. **Quản lý secret trong secret manager/vault**, có rotation/ACL.
9. **Kiểm tra Basic encoding theo OAuth contract**, đặc biệt special characters.
10. **Không disable TLS hostname/certificate verification**.
11. **Không forward Authorization/secret theo redirect sang host khác**.
12. **Không dùng một WebClient default Basic header để gọi host tùy ý**.
13. **Không gọi `block()` trên reactive event loop**.
14. **Không gọi `subscribe()` thủ công rồi trả principal giả**.
15. **Yêu cầu `active` là boolean true**; HTTP 200 chưa đủ.
16. **Kiểm tra audience đúng RS**, không prefix matching.
17. **Ánh xạ scope exact từ metadata đã verify** thành `SCOPE_*`.
18. **Không mặc định admin/role** nếu response thiếu scope.
19. **Áp expiration policy và validate NumericDate theo contract**.
20. **Phân biệt user token và client credentials token**.
21. **Kiểm tra object/tenant ownership** sau scope gate.
22. **DPoP/mTLS phải có proof validation riêng** khi token profile yêu cầu.
23. **Đặt connect/response/reactive timeout và bounded buffers**.
24. **Có connection pool, bulkhead và rate limiting** chống introspection storm.
25. **Retry chỉ lỗi tạm thời, có giới hạn và backoff**.
26. **AS 401/403/429/5xx không được trở thành `active:true`**.
27. **Phân loại dependency errors và token-invalid errors** cho metrics/response.
28. **Không cache positive metadata quá `exp`** hoặc quá revoke-to-deny SLO.
29. **Có invalidation/deny overlay khi cần thu hồi nhanh**.
30. **Không để stale active response ghi đè deny mới**.
31. **Cache key tách issuer/resource/caller context**.
32. **Không cache error signal vô hạn**.
33. **Không log raw token, Basic header, secret và PII** trong mọi HTTP paths.
34. **Có HTTP mock AS contract test**, không chỉ mock principal.
35. **Dùng `StepVerifier` và `WebTestClient`** kiểm thử reactive flow đúng.
36. **Kiểm thử multi-region, egress proxy và TLS trust** ở production-like environment.
37. **Đối chiếu API Spring Security/WebClient theo version hiện dùng**.
38. **Có runbook AS outage, secret compromise và token leakage**.
39. **Theo dõi latency/error/cache/revoke-to-deny metrics** không gắn raw token labels.
40. **Không đánh đồng custom HTTP client hoạt động với security QA hoàn tất**.

**Kết luận:** **“Gọi WebClient” trong custom introspector** là công đoạn xây dựng **RFC 7662 introspection request** từ Spring Resource Server đến Authorization Server theo mô hình reactive: **HTTPS POST**, form field `token`, caller authentication riêng của RS và JSON response. `ReactiveOpaqueTokenIntrospector` cung cấp điểm mở rộng đúng để nhận kết quả đó, xác minh `active`/audience/expiration và ánh xạ scope thành Spring authorities. Việc gọi HTTP thành công **không tự chứng minh token được phép truy cập API**; object/tenant authorization, sender constraints, caching/revocation và fail-closed policy vẫn là trách nhiệm của kiến trúc. Khi triển khai, tránh `block()` trên event loop, tránh gửi credential tới URI không đáng tin, giới hạn timeout/retry và phải test **HTTP contract thật** thay vì chỉ test mock principal.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth actors, client authentication và scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token trong request tới Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** POST form `token`, optional `token_type_hint`, protected endpoint và JSON `active`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token trước expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client mTLS và certificate-bound token.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token, proof và replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị bảo vệ token và grant.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection JWT profile.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server / Opaque Token:** `ReactiveOpaqueTokenIntrospector` và SecurityWebFilterChain.
- **Spring Security Reference — OAuth 2.0 Resource Server:** Bearer token authentication, authority mapping và AS introspection.
- **Spring Framework Reference — WebClient:** form bodies, `retrieve()`, `exchangeToMono()`, error handling và codecs.
- **Project Reactor Reference:** `Mono`, timeouts, backpressure, cancellation và reactive errors.
- **Spring Boot Reference — WebFlux and Resource Server Configuration:** dependencies và runtime configuration.
- **OWASP API Security Top 10:** object-level authorization và API controls.
- **OWASP Logging Cheat Sheet:** credential redaction ở logs/traces.
- **OWASP Secrets Management Cheat Sheet:** client secret lifecycle và rotation.
