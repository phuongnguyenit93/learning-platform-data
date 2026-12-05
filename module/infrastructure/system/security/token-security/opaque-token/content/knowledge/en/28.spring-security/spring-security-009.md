# SecurityContext

**SecurityContext** is the authentication context that Spring Security uses when processing a request. In an **OAuth 2.0 Resource Server** application, the client sends an access token; Spring Security verifies the token, then creates an `Authentication` and places it into the `SecurityContext`. Controllers, services, and the authorization mechanism can read the context to know **which principal has been authenticated** and which **authorities** are in effect during that processing.

With an **opaque access token**, the Resource Server (RS) does not decode the token itself like a JWT. It verifies the token using **OAuth 2.0 Token Introspection (RFC 7662)** at the Authorization Server (AS), or an equivalent trusted verification source. The AS stores/checks validity, expiration, scope, audience, revocation, and grant state. After authentication, Spring Security typically creates a `BearerTokenAuthentication` with a principal of type `OAuth2AuthenticatedPrincipal`; the `SecurityContext` holds that result for the appropriate processing scope.

This lesson belongs to the **Spring Security** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, focusing on `SecurityContext` in **Spring MVC/Servlet Resource Server**, while connecting with introspection, scope, audience, expiration, revocation, caching, fail-closed behavior, and multithreaded processing. The code snippets are learning examples for **modern Spring Security**; places where APIs depend on the version are noted. **WebFlux** has a different context storage architecture.

> **Core principle:** `SecurityContext` is **not** an access token, HTTP session, introspection cache, or proof that the user is allowed to do everything. It is only trustworthy when `Authentication` is created by the **proper authentication workflow**, and the RS must still check **audience, scope, object/tenant authorization**, as well as token binding if applicable.

## 1. The big picture: how is a request processed?

An OAuth client calls the Orders API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Logical flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant H as SecurityContextHolder
    participant A as Controller / Service
    C->>F: HTTP request + Bearer opaque T1
    F->>I: introspect(T1)
    I->>AS: POST /introspect (RS authenticated)
    AS-->>I: active=true, scope, aud, sub, exp
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>H: Set SecurityContext(Authentication)
    F->>A: Tiếp tục authorization và xử lý request
    A->>H: Lấy principal / GrantedAuthority
    A->>A: Kiểm quyền đối với order 42
    A-->>C: Dữ liệu được phép hoặc lỗi
    Note over F,H: Context được dọn cuối lifecycle request
```

**Note:** the above only describes the successful flow. An invalid, expired, or revoked token, or an introspection error, will **not** be converted into a valid principal through the same flow.

## 2. Distinguishing SecurityContext, Authentication, Principal, and GrantedAuthority

| Component | Meaning | With opaque token |
| --- | --- | --- |
| **`SecurityContext`** | Container holding the `Authentication` object in the current context | Attached to the holder after successful authentication |
| **`SecurityContextHolder`** | How Spring Security accesses the context according to the storage strategy | Defaults to `ThreadLocal` in Servlet |
| **`Authentication`** | Authentication state, principal, credentials, authorities | Typically `BearerTokenAuthentication` |
| **`Principal`** | Identity of the authenticated user/client | Typically `OAuth2AuthenticatedPrincipal` |
| **`GrantedAuthority`** | General authority used during authorization | Scope typically becomes `SCOPE_orders.read` |
| **`SecurityContextRepository`** | Mechanism to load/save context per policy | Important for session persistence, not synonymous with token cache |
| **`OpaqueTokenIntrospector`** | Checks token via the AS or a trusted source | Returns principal when the token is accepted |

`Authentication` has important properties:

- `getPrincipal()`: the authenticated subject; **not always an end user**.
- `getName()`: principal name according to the authentication provider's mapping, usually from `sub` when present.
- `getAuthorities()`: the `GrantedAuthority` instances mapped from metadata/policy.
- `getCredentials()`: associated credentials, **may contain the raw bearer token**; do not log/serialize.
- `isAuthenticated()`: authentication flag of the object, **does not replace audience/scope/ownership checks**.
- `getDetails()`: provider-dependent information; IP or User-Agent does not automatically become access permission.

**Do not use** `Authentication.getName()` as the user identity if the token is only for a **Client Credentials grant**. In that case, the principal may represent a **service/client**, not a user who consented to permissions.

## 3. How to read SecurityContextHolder in Spring MVC

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

SecurityContext securityContext = SecurityContextHolder.getContext();
Authentication authentication = securityContext.getAuthentication();

if (authentication != null) {
    String principalName = authentication.getName();
    // Không trả authentication.getCredentials() ra HTTP/log.
    // Không tự kết luận caller có quyền đọc mọi đơn hàng.
}
```

In a request that has passed through Spring Security, **reading the context** is a normal operation. However, checking `authentication != null` is **not enough to determine that the request has a valid user**: Spring Security may use `AnonymousAuthenticationToken` for unauthenticated requests.

**The recommended approach** is to use:

- `authorizeHttpRequests(...).authenticated()` when a route requires authentication;
- `hasAuthority("SCOPE_orders.read")` when a route requires an authority;
- method security and domain authorization for each object;
- injecting `Authentication` or `@AuthenticationPrincipal` in the controller when the principal is needed.

Do not replace framework authorization with null checks or string name comparisons.

## 4. How Spring Security creates SecurityContext from an opaque token

On the Servlet stack, the involved components typically include `FilterChainProxy`, `SecurityContextHolderFilter`, `BearerTokenAuthenticationFilter`, `AuthenticationManager`, `OpaqueTokenAuthenticationProvider`, and `OpaqueTokenIntrospector`.

```mermaid
flowchart TD
    R["HTTP request"] --> F["SecurityFilterChain"]
    F --> H["SecurityContextHolderFilter\nload context theo policy"]
    H --> B["BearerTokenAuthenticationFilter\ntrích Bearer token"]
    B --> M["AuthenticationManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    I --> A["AS introspection"]
    A --> D{"Token được công nhận?"}
    D -- "Không" --> X["Authentication failure / từ chối"]
    D -- "Có" --> T["BearerTokenAuthentication\nOAuth2AuthenticatedPrincipal"]
    T --> S["SecurityContextHolder"]
    S --> Z["AuthorizationFilter / method security"]
    Z --> Q{"Đủ quyền?"}
    Q -- "Không" --> E["403 / deny"]
    Q -- "Có" --> C["Controller + Service"]
    C --> END["Kết thúc request / clear context"]
```

The diagram is a **conceptual model**, not the exact order of every filter or every version. CSRF, CORS, anonymous, exception translation, and async integration filters may be present depending on configuration.

**There is no need to write your own filter to extract `Authorization: Bearer` and assign a user ID**: built-in opaque Resource Server support already handles the token authentication flow. A filter that creates `Authentication` from an unverified header can defeat the entire purpose of `SecurityContext`.

## 5. How does introspection metadata turn into principal and authorities?

Suppose the AS returns JSON according to RFC 7662:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "exp": 1999999999
}
```

With the default opaque token configuration, Spring Security creates the principal from metadata and maps scopes into authorities:

```text
SecurityContext
  Authentication = BearerTokenAuthentication
    principal = OAuth2AuthenticatedPrincipal
      sub       = user-123
      client_id = sales-portal
      aud       = orders-api
      scope     = orders.read orders.write
    authorities:
      SCOPE_orders.read
      SCOPE_orders.write
    credentials:
      bearer credential (CẦN BẢO VỆ)
```

**`active` is a required field of the introspection response per RFC 7662**. Fields such as `aud`, `scope`, `sub`, `exp` are **optional per the standard**, though the RS may require them under the AS–RS contract. If metadata lacks a field the RS needs to decide permissions, it must **reject or fetch from another authorized source**, rather than inferring sufficient permissions from `active:true`.

`scope` is case-sensitive and scopes are separated by spaces. `SCOPE_orders.read` is **different from** `SCOPE_Orders.Read` and `SCOPE_orders.read.all`. Do not design substring-based matching.

### Comparison with SecurityContext when Resource Server uses JWT

Both JWT and opaque tokens can produce a `SecurityContext` containing an `Authentication` that controllers/method security use. **The difference lies in the verification path**: an `oauth2ResourceServer().jwt()` configuration typically uses `JwtDecoder` to verify signature, issuer, expiration, and required token conditions, then creates a `JwtAuthenticationToken`; an `opaqueToken()` configuration uses `OpaqueTokenIntrospector` and typically creates a `BearerTokenAuthentication`. Therefore, **do not cast the principal/JWT claims to JWT types when using opaque**, nor assume `JwtDecoder` can verify an arbitrary opaque token. Local JWT validation also does not automatically detect early revocation by the AS without an additional state mechanism.

## 6. Configuring a Spring Boot Resource Server to use introspection

Maven dependency example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

`application.yml` example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: REPLACE_WITH_SECRET_MANAGER_INJECTION
```

**Do not commit real secrets** into configuration files. The `client-id` and `client-secret` in this configuration are credentials **the RS uses to call the AS introspection endpoint**, not necessarily the `client_id` of the application sending the Bearer token.

| Identifier | Example | Role |
| --- | --- | --- |
| OAuth client requesting token | `sales-portal` | Application issued a token by the AS |
| Introspection client | `orders-api-introspection` | RS authorized by the AS to query token state |
| Resource Server audience | `orders-api` | Target for which the access token was issued |
| Subject | `user-123` | Subject represented by the AS in the token, if present |

The AS must authenticate/authorize the introspection caller, use TLS, appropriate timeouts, and not log the raw token in the form body. When no `OpaqueTokenIntrospector` bean is explicitly declared, Spring Boot can auto-configure the introspector from the corresponding properties.

## 7. Minimal SecurityFilterChain with scope control and stateless policy

Example protecting the **entire** application, with only a defined health endpoint public:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp nếu API KHÔNG xác thực bằng cookie trình duyệt.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Key points to understand:**

1. `oauth2ResourceServer().opaqueToken()` enables the opaque Bearer token processing flow, not the JWT decoder.
2. `SessionCreationPolicy.STATELESS` does not mean `SecurityContext` disappears immediately while the handler runs; it still exists **during the request**, but is not used as a long-lived login session.
3. `csrf.disable()` is only appropriate for APIs that do not rely on **cookie/session authentication**. BFF/cookie-authenticated endpoints must have proper CSRF protection.
4. `anyRequest().denyAll()` prevents new routes from becoming public automatically.
5. `hasAuthority("SCOPE_orders.read")` matches the default scope mapping; `hasRole("orders.read")` uses different semantics (typically the `ROLE_` prefix).
6. The example **does not yet guarantee audience checking** or object ownership. Those are steps that must be added.

Do not copy the configuration into production without checking dependency versions, TLS, CORS, route policy, Actuator exposure, and multiple `SecurityFilterChain`s if the application has different authentication paths.

## 8. Reading Authentication in a controller, avoiding token leaks

Spring MVC supports injecting `Authentication` into handlers:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CurrentSessionController {

    @GetMapping("/api/whoami")
    Map<String, Object> whoAmI(Authentication authentication) {
        boolean canRead = authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));
        return Map.of("authenticated", true, "canReadOrders", canRead);
    }
}
```

With default opaque tokens, `BearerTokenAuthentication` can be used:

```java
import java.util.Map;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TokenSubjectController {

    @GetMapping("/api/token-subject")
    Map<String, Object> subject(BearerTokenAuthentication authentication) {
        Object sub = authentication.getTokenAttributes().get("sub");
        return Map.of("hasUserSubject", sub instanceof String);
    }
}
```

**Do not return** `Authentication`, the entire `getTokenAttributes()`, or `getCredentials()` for debugging. The result may contain the raw token or user/client/tenant information that must be restricted.

## 9. `@AuthenticationPrincipal` and user identity

Instead of accessing the static holder, you can obtain the principal provided by the framework:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MyProfileController {

    @GetMapping("/api/profile")
    String profile(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object rawSub = principal.getAttribute("sub");
        if (!(rawSub instanceof String sub) || sub.isBlank()) {
            throw new AccessDeniedException("End-user identity required");
        }
        // Lấy profile từ service bằng danh tính đã xác minh, không dùng header.
        return "Profile is available";
    }
}
```

**Important distinctions:**

- `@AuthenticationPrincipal` is the principal from `Authentication` in `SecurityContext`, **not an arbitrary field sent by the client**.
- `getName()` is typically based on `sub` if returned by the AS, but must not be assumed to be an email or a system-wide stable username.
- With **Client Credentials**, do not assume the principal is an end user; policies need to use the client's identity/authorities.
- With token exchange or delegation, subject/actor may differ; AS–RS must clearly define mapping and permissions by contract.
- If an endpoint requires user identity and the token carries no corresponding proof, **reject** instead of defaulting to `anonymous-user` and allowing access.

## 10. Scope mapping and method security

From the response:

```json
{"active": true, "scope": "orders.read orders.write", "aud": "orders-api"}
```

Spring Security opaque token maps by default:

```text
orders.read  -> GrantedAuthority("SCOPE_orders.read")
orders.write -> GrantedAuthority("SCOPE_orders.write")
```

`authorizeHttpRequests` checks permissions by URL/method. When deeper checks at the service layer are desired, enable method security:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Then use `@PreAuthorize` in a Spring-managed service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read') and "
                + "@orderAuthorization.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return findAuthorizedOrder(orderId);
    }
}
```

`OrderDto`, `findAuthorizedOrder`, and the `orderAuthorization` bean are **domain placeholders** that must be implemented. `canRead` needs to check user/tenant/ownership based on the **verified principal** and server-side data. Do not infer order ownership from `scope` alone.

Note on Spring AOP: calling a `@PreAuthorize` method **from another method within the same bean** (self-invocation) may bypass the security proxy. When using SpEL `#orderId`, ensure parameter names are discoverable by Spring Security (e.g., compiled with appropriate parameter information), or declare names using a supported annotation. You must design service boundaries and run real integration tests.

## 11. Audience does not automatically become an authority

A token may have:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "billing-api"
}
```

`orders-api` **must not accept** a token just because the scope matches an operation name. Audience identifies the **target Resource Server**; scope identifies the **granted operation permissions**.

The default `OpaqueTokenIntrospector` verifies the token per the AS contract. **Do not assume the Resource Server automatically validates the audience appropriate for your application** just by enabling `opaqueToken()`. If the RS requires an audience, add validation at the introspector/authorization layer with an **expected audience from server configuration**.

An illustrative decorator:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                 String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> c && c.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }
        return principal;
    }
}
```

Pass the decorator into `oauth2ResourceServer().opaqueToken().introspector(...)` or declare a bean according to your actual configuration, **avoiding having the bean wrap itself and cause a circular dependency**. The example handles `aud` as a string/collection per profile; production needs to check issuer, data types, multiple ASs, client/grant state, and error mapping.

**Do not take `expectedAudience` from an `X-Audience` header, an unnormalized `Host`, or a client-supplied parameter**. If the AS times out, do not turn a dependency error into `BadOpaqueTokenException` just to get a 401; doing so loses the ability to distinguish a rejected token from an unavailable verification service.

## 12. Lifecycle of SecurityContext within a Servlet request

`SecurityContextHolder` defaults to `ThreadLocal` on the Servlet stack. The framework binds the context to the request-handling thread and clears it at the end of the lifecycle when the filter chain is used properly.

```text
Request #1
  Authorization: Bearer T_READ
  -> xác thực T_READ
  -> SecurityContext(Authentication có SCOPE_orders.read)
  -> Controller / service
  -> clear context

Request #2
  không có Authorization
  -> KHÔNG tự có lại Authentication của Request #1
  -> protected endpoint phải từ chối
```

This is why you should not put `SecurityContext` into a singleton field or `static` variable, nor rely on a custom `ThreadLocal` that is not cleaned up in a thread pool.

| Mechanism | Role | Caveat |
| --- | --- | --- |
| `SecurityContextHolder` | Context of the current execution | Not a cross-request token cache |
| `SecurityContextRepository` | Loads/saves context per policy | May involve session-based authentication |
| HTTP session | Web state that can persist between requests | Not normally desired in a stateless Bearer API |
| Introspection cache | Caches token validity/metadata by TTL | Distinct from context; must consider revocation |
| AS token/grant store | Authoritative source of token state | Not replaced by `SecurityContext` |

**Spring Security 6+** introduced `SecurityContextHolderFilter` and an explicit-save model into the modern persistence flow. If you want to **persist context across requests** in a session-based app, you must design `SecurityContextRepository`/saving according to the exact version. In a stateless Resource Server, **do not turn a bearer token's Authentication into a session login** to avoid introspection.

## 13. Anonymous authentication and the `!= null` check pitfall

Spring Security has an **anonymous authentication** mechanism for unauthenticated requests; therefore:

```java
// KHÔNG dùng làm điều kiện bảo mật:
boolean seemsLoggedIn =
    SecurityContextHolder.getContext().getAuthentication() != null;
```

An anonymous principal can make the check above evaluate to true even though no token has been verified. Use `authenticated()` and `hasAuthority(...)` through Spring Security authorization instead of inferring "logged in" yourself.

| Request | Possible Authentication/context seen | Safe policy |
| --- | --- | --- |
| Valid Bearer present | BearerTokenAuthentication | Check aud/scope/object |
| No credentials | Null or anonymous depending on filter chain | Deny on protected route |
| Revoked token | Bearer authentication fails | 401 |
| Active token but missing scope | Auth may succeed, permission missing | 403 |
| Public route `permitAll` | No principal required | Do not allow private data access just because handler runs |

Do not use `principalName == "anonymousUser"` as an ad-hoc security rule; the principal name and how anonymous is applied can depend on configuration.

## 14. ThreadLocal, @Async, and context propagation

When leaving the request thread, `SecurityContextHolder` by default **does not automatically follow every new thread**. How to handle it:

| Context | What happens | Design |
| --- | --- | --- |
| Same request thread | Context is normally available | Read via holder/injection |
| `new Thread` | Context is normally absent | Do not assume a principal |
| `Executor`/thread pool | Context is not safely propagated by default | Propagate in a controlled manner when truly needed |
| `@Async` | Depends on TaskExecutor and integration | Check configuration and lifecycle |
| Delayed worker/job | Context from old request is stale | Use dedicated service identity/delegation |

Spring Security provides the `DelegatingSecurityContextExecutor` wrapper:

```java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

// executor là thread-pool do ứng dụng quản lý lifecycle.
Executor secureExecutor = new DelegatingSecurityContextExecutor(executor);

secureExecutor.execute(() -> {
    // Chỉ dùng SecurityContext tại đây nếu task được phép
    // thừa hưởng ngữ cảnh khi submit.
    performShortScopedTask();
});
```

`executor` and `performShortScopedTask()` are placeholders. **Do not pass bearer tokens, contexts, or user permissions into long-lived queues** just for the convenience of calling a service hours later. When a delayed job runs, the grant/token may have been revoked; authenticate the service/job principal and check authorization against policy at execution time.

**Do not set `SecurityContextHolder.MODE_GLOBAL` in a web server** to "fix missing authentication across threads": risk of sharing identity across requests. `MODE_INHERITABLETHREADLOCAL` also carries risks with pooled threads; prefer propagation mechanisms with explicit cleanup.

## 15. Creating SecurityContext manually: special cases

In integrations with trusted custom authentication, it may be necessary to create a new context:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

void inVerifiedContext(Authentication verified, Runnable action) {
    // 'verified' phải là Authentication đã xác minh thực sự.
    SecurityContext previous = SecurityContextHolder.getContext();
    SecurityContext current = SecurityContextHolder.createEmptyContext();
    current.setAuthentication(verified);
    try {
        SecurityContextHolder.setContext(current);
        action.run();
    } finally {
        SecurityContextHolder.setContext(previous);
    }
}
```

The example above is for a **controlled synchronous processing scope**, not a pattern to replace the production filter chain/session management. Watch out for context snapshots/references if running concurrently. **Do not do the following**:

```java
// SAI: header Internet không chứng minh được identity hay role.
String requestedUser = request.getHeader("X-User-ID");
Authentication auth = createAdminAuthentication(requestedUser);
SecurityContextHolder.getContext().setAuthentication(auth);
```

If going through a trusted gateway with internal identity assertions, you must protect mTLS/the transport channel, strip spoofed headers sent by clients, and have a clear authorization policy; only then may an `Authentication` be created per contract.

## 16. How do revocation and introspection cache differ from SecurityContext?

Suppose the AS recognizes T1 at 10:00, then revokes it at 10:05:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request #1 Bearer T1
    RS->>AS: Introspect T1
    AS-->>RS: active=true
    RS->>RS: SecurityContext cho Request #1
    RS-->>C: Response #1
    Note over RS: Context #1 được clear
    AS->>AS: Revoke T1 (commit)
    C->>RS: Request #2 Bearer T1
    RS->>Cache: Kiểm result còn TTL?
    alt Cache cũ còn hạn theo policy
        Cache-->>RS: active=true từ trước revoke
    else Hết TTL / bị invalidated
        RS->>AS: Introspect lại
        AS-->>RS: active=false
        RS-->>C: 401 invalid_token
    end
```

**The `SecurityContext` of request #1 is not the primary cause of staleness in request #2** when the framework cleans up properly. The delay mainly comes from the **introspection cache**, AS grant-state cache, replica lag, or slow invalidation.

An introspection cache should be keyed by **issuer/AS, token fingerprint, and RS/caller context**, with a TTL not exceeding token expiration and compatible with the **revocation SLO**. Do not cache the entire `SecurityContext` by `sub` and reuse it for another token; the same user can have another token with different **scope/aud/exp/binding**.

## 17. AS unavailable: fail-closed without conflating states

| Introspection result | Meaning | Outcome at RS |
| --- | --- | --- |
| HTTP 200 with `active:true` and sufficient metadata | Token is recognized by the AS for the caller at check time | Can create Authentication, proceed to authorization |
| HTTP 200 with `active:false` | Token is not recognized | Do not authenticate; typically 401 |
| AS timeout, TLS error, storage error | **Token validity is uncertain** | Do not grant access; dependency error may be 503 |
| Metadata missing audience required by RS | No proof of correct target | Reject token |
| Positive cache TTL expired | Old proof expired per policy | Do not extend TTL just because of an outage |

**Do not create an `Authentication` "to let it pass temporarily" when introspection times out**; a `SecurityContext` set up that way only masks an authentication failure. At the same time, do not store network errors as a negative introspection result `active:false` causing prolonged rejections. Distinguish **invalid credential** from **verification unavailable** in logging, metrics, and HTTP mapping.

When a cached response with remaining TTL is allowed by policy during an AS outage, you must account for revocation latency and ensure audience/scope/permissions are still checked. Availability must not rely on fail-open.

## 18. Sender-constrained tokens: SecurityContext does not replace DPoP/mTLS proof

Spring Security supports opaque **Bearer** tokens; a `SecurityContext` containing `BearerTokenAuthentication` after introspection does not by itself prove the client performed **proof of possession**.

With a DPoP-bound token (RFC 9449), the AS may return `cnf.jkt`. The RS also needs to verify:

- The DPoP proof JWT is signed with the corresponding private key;
- `htm`/`htu` match the method/URI, `iat` is sufficiently fresh, `jti` prevents replay, and nonce when required;
- `ath` matches the presented access token;
- The proof's public JWK thumbprint matches `cnf.jkt` from the AS.

With an mTLS certificate-bound token (RFC 8705), the RS must obtain the **certificate actually verified by the TLS stack/trusted ingress**, compare `cnf["x5t#S256"]`, and not trust self-asserted certificate headers from the Internet.

**Do not silently downgrade a DPoP/mTLS-bound token to Bearer** when proof or certificate is missing. You need to integrate an authentication/validation layer appropriate for the active profile before treating `Authentication` as complete and allowing business processing.

## 19. HTTP 401/403 and protecting metadata in error messages

| Situation | Typical response | Notes |
| --- | --- | --- |
| No token when route requires auth | `401 Unauthorized` | Appropriate challenge |
| Opaque token revoked/expired | `401 invalid_token` | Do not disclose internal reasons |
| Valid token but missing scope | `403 insufficient_scope` | Authenticated but lacks permissions |
| Active token but wrong audience | Reject, typically `401 invalid_token` | Additional validation per RS contract |
| Token has sufficient scope but object does not belong to caller | `403` or `404` per policy | Object-level authorization |
| AS introspection unavailable, no valid cache | Do not grant access; may be `503` | Needs HTTP exception mapping configuration/testing |
| DPoP token but missing proof | Reject per token-type/DPoP policy | Do not fall back to Bearer |

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Do not put `sub`, `client_id`, raw token, `Authentication.getCredentials()`, or the entire `SecurityContext` into public error bodies and logs**. Use correlation ID, route template, error category, latency, and controlled security audit. Exact HTTP status codes depend on exception handlers and framework versions; do not assume every AS timeout defaults to 503 without testing.

## 20. MockMvc: testing authorization with a simulated context

`spring-security-test` provides the `opaqueToken()` `RequestPostProcessor` to create a `BearerTokenAuthentication` in MockMvc without needing a real AS.

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Example (the controller and order test fixture must exist in the application):

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderEndpointSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void permitsReadScope() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void rejectsMissingReadScope() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_unrelated"))))
            .andExpect(status().isForbidden());
    }
}
```

**Test boundary:** `with(opaqueToken())` **does not call the introspection endpoint**, nor does it prove a real raw token, audience, expiry, revocation, or DPoP/mTLS proof. It is suitable for testing **controller authorization / method security when `Authentication` is simulated**.

When a controller returns 404 because an order fixture is missing, `isOk()` requires fixing the test data properly, not turning off permissions "to make the test pass". When testing AS/token integration, use a **mock/stub introspection server** and real Bearer HTTP requests through the Spring Security filter chain.

## 21. Required integration tests and negative tests

| Test | Expectation |
| --- | --- |
| Bearer T1 active, right audience, read scope | Creates `BearerTokenAuthentication`, allows read endpoint if object is valid |
| Token returns `active:false` | Does not let request reach protected handler, 401 |
| Active token but different audience | Reject even if scope matches |
| Active token but missing scope | 403, do not treat as AS error |
| Scope with different casing than `orders.read` | Does not match exactly |
| Same user but order belongs to another tenant | Reject at service/query |
| Client Credentials token calls API requiring end-user | Do not fake a user `sub` |
| No Authorization sent on next request | Does not inherit SecurityContext from previous request |
| `permitAll` request without token | Cannot read private data just because route is public |
| Custom filter trusting `X-User-ID` | Security test detects and eliminates bypass |
| AS timeout with no valid cache | Does not create Authentication granting access |
| AS returns 200 but `active:false` | Does not misinterpret HTTP 200 as a valid token |
| Wrong introspection client secret | Does not fail-open or log secret |
| RS introspection cache expires after revoke | Requires fresh verification, token is blocked |
| Cache keyed by user ID instead of token fingerprint | Test detects authority/audience mix-up between T1 and T2 |
| Spring Security test `opaqueToken()` | Confirmed to cover only mock context, not prove AS behavior |
| Thread pool reused between user A and B | No context/authority leakage |
| `@Async` without propagation | Does not silently act as anonymous/null or user A |
| Context runs in background too long after revoke | Has reauthorization/service identity per policy |
| DPoP token missing proof when AS requires it | Reject; do not downgrade to Bearer |
| mTLS token without verified cert | Reject sender constraint |
| Log/trace serializing Authentication | No bearer token, client secret, or unauthorized subject metadata |

Separate **unit tests** for mapping/authorization, **MockMvc tests** for request protection, and **integration tests** simulating AS introspection, proxy, cache, and revocation. Do not use production tokens/secrets in testing and do not run tests directly against systems outside the authorized scope.

## 22. End-to-end scenario: one user, multiple tokens, and different contexts

The AS has issued:

```text
T_ORDERS:
  sub=user-123, aud=orders-api, scope=orders.read, active=true

T_BILLING:
  sub=user-123, aud=billing-api, scope=billing.read, active=true
```

| Step | Request | Expectation |
| --- | --- | --- |
| 1 | GET `/api/orders/42` with T_ORDERS | AS confirms, context has `SCOPE_orders.read` |
| 2 | Order 42 belongs to user-123 | Service checks ownership, allows |
| 3 | GET order 99 belonging to user-999 with T_ORDERS | Scope is still sufficient, but **object-level authorization** denies |
| 4 | GET Orders with T_BILLING | Wrong audience; RS rejects token |
| 5 | Orders request without Bearer token | Does not inherit Authentication from step 1 |
| 6 | AS revokes T_ORDERS | New requests are rejected once RS observes revocation per cache SLO |
| 7 | Background job processes order hours later | Does not use old user context as permanent permission |

**Key takeaway:** `SecurityContext` represents the **authentication result of the current processing**, not "permanently logged in". Two tokens with the same `sub` still have different **audience, scope, expiry, and binding**.

## 23. Checklist for implementing SecurityContext for opaque tokens

- Use the right stack (**Spring MVC/Servlet** or **WebFlux/Reactor**); do not mix context storage strategies.
- Configure Resource Server `oauth2ResourceServer().opaqueToken()` and a trusted AS introspection endpoint.
- Introspection credentials are the **RS's** identity, kept in a secret manager/TLS and not logged.
- Do not create `Authentication` from caller-supplied headers like `X-User-ID`, `X-Role`, `X-Client-ID`.
- Understand `SecurityContext → Authentication → Principal/GrantedAuthority`, and default `BearerTokenAuthentication`.
- Check token `active`, audience, and scope per contract; do not rely solely on introspection HTTP status 200.
- Scopes are mapped with `SCOPE_` accurately; do not confuse `hasRole` with `hasAuthority`.
- Handle Client Credentials differently from end-user delegation; do not assume `sub` is always a user.
- Check object/tenant authorization at the service/database layer; use method security where appropriate.
- Stateless Bearer APIs must not save context into an HTTP session just to avoid introspection.
- Context is cleared per request; async/thread-pool must propagate in a controlled manner or use a service identity.
- Do not cache `SecurityContext` by user; cache introspection by issuer/token/caller with TTL and revoke SLO.
- When the AS is unavailable, **fail closed** and distinguish dependency errors from invalid tokens.
- If sender-constrained, check DPoP/mTLS proof **on the current request**, do not rely solely on `cnf`.
- Do not log raw `Authentication`, `getCredentials()`, raw access/refresh tokens, or sensitive metadata.
- Have MockMvc tests for simulated contexts and real integration tests for AS/revoke/cache/audience.

### Self-check questions

1. How does `SecurityContext` differ from an access token, an HTTP session, and an introspection cache?
2. In an opaque Resource Server, which component calls the AS and what type is the default `Authentication` object usually?
3. How does `SecurityContextHolder` store context in default Spring MVC/Servlet?
4. Why is `authentication != null` not sufficient to determine that a user is logged in?
5. What authority is `scope=orders.read` typically mapped to? Is `hasRole` equivalent to `hasAuthority`?
6. Why must a token with `active:true` and the right scope still be rejected if the audience is wrong?
7. Where does `@AuthenticationPrincipal` get the principal from? With a Client Credentials token, is there always an end-user?
8. Why can't you just check scope to ensure user-123 can view user-999's order?
9. In a stateless API, does the next request reuse the context from the previous request?
10. What needs to be handled when running `@Async` or an `Executor` that needs identity?
11. Why does `with(opaqueToken())` in MockMvc not prove that a real token is accepted by the AS?
12. When AS introspection times out, why is setting an authenticated context yourself a security flaw?
13. If a token is revoked while the RS still has a positive cache, where does the revocation lag come from?
14. When a token is DPoP/mTLS-bound, is looking only at `BearerTokenAuthentication` enough to verify proof?

**Remember:** **`SecurityContext` is the authentication state bound to request processing**. An opaque Bearer token is verified via **`OpaqueTokenIntrospector`**, Spring Security creates `OAuth2AuthenticatedPrincipal` and usually `BearerTokenAuthentication`, then applies authorities like `SCOPE_orders.read`. Proper security also requires checking **audience, scope, grant/expiry/revocation, data/tenant, sender binding when applicable, context lifecycle, async propagation, and fault tolerance**. **Do not equate `SecurityContext` with the Authorization Server's token source of truth.**

**Official documentation and RFC references:**

- Spring Security — *Servlet Authentication Architecture / SecurityContext*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authentication Persistence and Session Management*: https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html
- Spring Security — *Concurrency Support*: https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
