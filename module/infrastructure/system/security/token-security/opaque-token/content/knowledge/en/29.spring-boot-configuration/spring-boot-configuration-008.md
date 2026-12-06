# Bean-Based Configuration

**Bean-based configuration** is a way to define Spring Boot security infrastructure through `@Configuration`, `@Bean`, and dependency injection rather than relying solely on properties in `application.yml`. For an **OAuth 2.0 Resource Server** using **opaque access tokens**, bean-based configuration provides direct control over **`SecurityFilterChain`**, **`OpaqueTokenIntrospector`**, issuer/audience/tenant validation policies, mapping scopes to `GrantedAuthority`, the HTTP client calling introspection, error handling, and anti-abuse measures.

This lesson belongs to the **Spring Boot configuration** chapter, section **“Bean-based configuration”** in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on **OAuth 2.0 opaque access token** systems: the Resource Server (RS) verifies token status at the Authorization Server (AS) via **RFC 7662**, distinct from JWT, enforcing scopes, audience, expiration, revocation, caching, and fault tolerance.

> **Important invariant:** **Do not create an authenticated principal or grant `GrantedAuthority` solely from an unverified token string.** Custom beans must call a trusted AS or an equivalent well-designed verification system. When evidence that the token is still valid is missing, **fail closed**; do not turn AS errors into `active:true` or `permitAll()`.

**Technical scope:** Primary examples use the **modern Spring Boot + Spring Security servlet stack**. Spring Security 6.5+ supports the `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder; an implementation using `RestClient` named `RestClientOpaqueTokenIntrospector` appears from Spring Security 7.1. APIs may differ by version; verify the actual release/BOM before deploying to production. Illustrative code samples clearly note where imports, domain implementations, or test fixtures need to be added.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between **Boot auto-configuration**, **properties**, **bean definition**, and **DSL override**.
2. Declare a `SecurityFilterChain` for an API with method/scope-based rules.
3. Declare an `OpaqueTokenIntrospector` using AS introspection and the RS's own client credentials.
4. Explain **bean precedence**, `@Qualifier`, `@Primary`, and cases with multiple filter chains.
5. Create an introspector wrapper that **validates issuer/audience/expiration** per contract.
6. Only add roles/authorities from trusted metadata and an allowlist.
7. Configure TLS, timeouts, retries, limits, and classify AS errors.
8. Understand the impact of caching on revocation and authority freshness.
9. Test both authorization rules and the Bearer → actual introspector bean path.
10. Avoid configuration mistakes that cause **privilege escalation**, **token leaks**, and **fail-open** behavior.

## 2. Where Beans Sit in an API Request

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector Bean
    participant A as Authorization Server
    participant Z as AuthorizationManager
    participant D as Orders Service / ACL
    C->>F: GET /api/orders/42 + Bearer opaque-T
    F->>I: introspect(opaque-T)
    I->>A: POST /introspect, auth của Resource Server
    A-->>I: active:true, scope, aud, iss, exp, ...
    I->>I: Validate thêm issuer/audience/tenant
    I-->>F: OAuth2AuthenticatedPrincipal + authorities
    F->>Z: Có SCOPE_orders:read?
    Z-->>F: Allow coarse-grained / Deny
    F->>D: Check owner/tenant/ACL cho Order 42
    D-->>C: Dữ liệu được phép / 403 / 404
```

These three layers **must not be merged into one**:

| Layer | Common components | Responsibility | Does not replace |
|---|---|---|---|
| **Authentication** | `OpaqueTokenIntrospector`, Resource Server authentication provider | Verifies the token and creates the principal | Does not decide whether the user has permission on Order 42 |
| **HTTP/method authorization** | `SecurityFilterChain`, `AuthorizationManager`, `@PreAuthorize` | Requires authorities/scopes | Does not verify ownership of every record |
| **Domain authorization** | `OrderAccessPolicy`, repository, tenant boundary | Checks business permissions on records | Does not replace token verification at the AS |

**Client → RS** carries the raw Bearer token. **RS → AS** may include the same token in `token=...` but must use **the RS's own credentials** to introspect; these are two different kinds of credentials.

## 3. How Does Bean Configuration Differ from `application.yml`?

Simple properties configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${AS_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot, if dependencies and auto-config conditions match, can automatically set up a Resource Server to verify opaque Bearer tokens using introspection. Beans provide a more explicit customization layer.

| Requirement | Are properties usually enough? | Is a bean usually needed? |
|---|---|---|
| Standard introspection endpoint/credentials | Yes | Not mandatory |
| GET read scope, POST write scope | Not sufficient | `SecurityFilterChain` |
| Resource-specific issuer/audience validation | Not every claim by default | Introspector wrapper or policy |
| Map `app_role` extension to authorities | No | Custom mapper/introspector |
| Custom HTTP timeout/TLS/cert/transport | Depends on version | Custom HTTP client/introspector |
| Multiple route groups with different policies | Difficult | Multiple `SecurityFilterChain`s |
| Multiple AS/issuers per trust domain | Not with a single URL | Explicit beans/routing policy |
| Token revocation SLO with caching | Not fully by default | Controlled cache/invalidation |
| Domain ACL/ownership | No | Domain service/authorization bean |
| Separating auth failures and dependency failures | Depends on default | Custom error handling |

**Do not create custom beans when unnecessary.** Custom beans replace the framework's default path; an incorrect implementation can accidentally bypass authentication.

## 4. Opaque Tokens and JWTs Do Not Use the Same Verification Bean

| Aspect | Opaque/introspection | Offline JWT |
|---|---|---|
| DSL | `oauth2ResourceServer(...opaqueToken(...))` | `oauth2ResourceServer(...jwt(...))` |
| Verification bean | `OpaqueTokenIntrospector` | `JwtDecoder` |
| Source of token info | AS response via RFC 7662 | JWT payload after signature/claims verification |
| Early revocation | AS can return `active:false`; caching introduces lag | Needs additional state/denylist/introspection |
| Runtime dependency | Usually must call AS | Can work offline when keys/trust are available |
| Authority mapping | `scope` → `SCOPE_...` | JWT claims/scope via converter |

Choosing **`opaqueToken`** means the framework will **introspect the bearer string** as configured, even if the string looks like a JWT. Do not use a `JwtDecoder` from another filter chain to infer that an opaque token has been verified.

**Proper policies for issuer, audience, scope, and business authorization remain mandatory in both models.**

## 5. Dependencies and Prerequisites

An MVC application using Maven/Boot dependency management:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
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
</dependencies>
```

Do not mix standalone Spring Security releases with the BOM without evaluating compatibility. With **WebFlux**, use the corresponding reactive dependencies/beans; do not run a blocking `OpaqueTokenIntrospector` on the Reactor event loop.

Before configuring, you need:

- An AS with an RFC 7662 introspection endpoint and trusted TLS server identity.
- An RS provisioned with `client-id`/`client-secret` or other credentials per the AS contract.
- The AS aware of the scopes and audience intended for this API.
- A token store with clear expiration/revocation semantics.
- Secrets not stored in the repository or logs.
- A staging AS/mock AS environment to test both active and inactive tokens.

## 6. First Bean: `SecurityFilterChain`

Here is a relatively complete sample Servlet configuration for Orders routes:

```java
package com.example.orders.security;

import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Explanation:**

- `@Configuration(proxyBeanMethods=false)` declares definitions that do not require Spring to proxy calls to bean factory methods.
- `@Bean` registers `SecurityFilterChain` in the application context.
- `GET` requires `SCOPE_orders:read`, `POST` requires `SCOPE_orders:write`.
- `anyRequest().denyAll()` is the default for routes not listed in the rule chain.
- `opaqueToken` selects introspection, not JWT.
- An active token with scope `billing:read` **does not have permission** to GET Orders.
- Business handlers still need to check the tenant and owner of Order 42.

**This snippet does not fully configure health, actuator, CORS, CSRF, or session strategy.** For APIs using browser cookies, do not disable CSRF merely because you are using Spring Security Resource Server. A pure bearer-only stateless API may have a different policy; a dedicated threat model is needed.

## 7. Second Bean: `OpaqueTokenIntrospector`

Core Spring Security interface:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is only an **illustrative signature**: the actual interface is already provided by Spring; do not redeclare it yourself.

A standard implementation via builder:

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class IntrospectionBeans {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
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
}
```

**Read carefully:**

- The bean **reads the URI and RS credentials from trusted configuration**.
- Whenever verification is needed, the introspector sends the token to the AS using the transport/protocol implemented by Spring.
- When the token is inactive or a protocol/transport error occurs, no valid `OAuth2AuthenticatedPrincipal` is produced.
- `clientId` and `clientSecret` are **the Resource Server's credentials to call the AS**, not the token brought by the client to the Orders API.
- Do not log bean config, `clientSecret`, `token`, or introspection HTTP requests/responses.
- If the URI/credentials are missing, prefer failing fast at startup; do not fall back to a default secret or point to an insecure HTTP endpoint.

**Version:** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` is available from Spring Security 6.5. If using an older version, look up the appropriate API instead of copying the new builder and skipping token verification.

## 8. Wiring Beans via Method-Parameter Injection

Spring Security allows specifying the introspector explicitly in the chain:

```java
@Configuration(proxyBeanMethods = false)
class ExplicitOpaqueSecurity {

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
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

Imports are omitted because they were introduced in sections 6–7. **Use only one `SecurityFilterChain` variant in a sample application**; do not register both section 6 and section 8 for the same routes without controlling ordering.

### Why Does Injection Matter?

In `@Configuration(proxyBeanMethods=false)`, calling a `@Bean`-annotated method directly like a plain Java method **does not guarantee retrieving the singleton managed by the Spring container**:

```java
// TRÁNH:
SecurityFilterChain api(HttpSecurity http) {
    var introspector = opaqueTokenIntrospector(); // plain method call
    // ...
}
```

Use **method parameter injection** or constructor injection. This also helps tests verify that the bean is wired and avoids creating two separate HTTP clients unintentionally.

## 9. Spring Boot Auto-Configuration and “Back Off” Conditions

Spring Security describes that Spring Boot typically auto-configures two components for an opaque token Resource Server when conditions match:

1. A default `SecurityFilterChain` using opaque token authentication.
2. An `OpaqueTokenIntrospector` based on `opaquetoken` configuration.

When the application explicitly provides a bean in the same role, Boot can **back off** accordingly.

```mermaid
flowchart TD
    P["YAML / environment properties"] --> A["Boot auto-configuration"]
    C{"Custom SecurityFilterChain bean?"} -- "Không" --> D["Default chain do Boot tạo"]
    C -- "Có" --> E["Dùng chain của ứng dụng theo match/order"]
    I{"Custom OpaqueTokenIntrospector bean?"} -- "Không" --> J["Default introspector từ properties khi phù hợp"]
    I -- "Có" --> K["Dùng introspector của ứng dụng khi được chọn"]
    E --> R["Resource Server Bearer pipeline"]
    D --> R
    J --> R
    K --> R
```

**The diagram is a conceptual model**, not a substitute for the actual auto-config condition documentation of each Spring Boot release; classpath, servlet/reactive, and specific configuration conditions may differ.

**Consequence:** Creating a custom `SecurityFilterChain` but forgetting `oauth2ResourceServer(...opaqueToken...)` can cause the app to stop authenticating Bearer tokens as expected. Creating a custom introspector but omitting delegation to the AS can **allow any token**.

## 10. Precedence Rules: Properties, Beans, and DSL

| Declaration | Meaning |
|---|---|
| `application.yml` only | Boot may create the default chain/introspector |
| `@Bean SecurityFilterChain` | App controls HTTP rules; the default chain may be replaced |
| `@Bean OpaqueTokenIntrospector` | App replaces the default introspector implementation when the context uses that bean |
| DSL `opaqueToken(opaque -> opaque.introspector(X))` | Directly specifies **X** for the chain |
| DSL `introspectionUri` / credentials | Overrides the chain's parameters when supported by the API |
| Two introspector beans of the same type | Requires deliberate selection with `@Qualifier`/`@Primary` or DSL |
| Two filter chains | Requires `@Order`/`securityMatcher` and fallback protection |

### Confusing Example

YAML declares a URI at AS-A, while the DSL uses `.introspector(asBIntrospector)`. **Do not assume AS-A is still called** just because properties exist. Explicit DSL can override Boot's bean choice.

**Do not hardcode two different URIs and “wait for the framework to pick.”** Put the source of truth in explicit config and write integration tests verifying that actual requests go to the intended endpoint.

## 11. One Bean Configuration with Multiple Introspectors

When a system has separate AS instances for Orders and Billing, two beans may be needed, each holding **its own trust anchor**.

```java
@Configuration(proxyBeanMethods = false)
class MultipleIntrospectionSources {

    @Bean("ordersIntrospector")
    OpaqueTokenIntrospector orders(
        OrdersIntrospectionSettings cfg
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(cfg.uri())
            .clientId(cfg.clientId())
            .clientSecret(cfg.clientSecret())
            .build();
    }

    @Bean("billingIntrospector")
    OpaqueTokenIntrospector billing(
        BillingIntrospectionSettings cfg
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(cfg.uri())
            .clientId(cfg.clientId())
            .clientSecret(cfg.clientSecret())
            .build();
    }
}
```

`OrdersIntrospectionSettings`/`BillingIntrospectionSettings` are **hypothetical classes** that need to be defined in the application and bound from a secure config/secret source.

Using a qualifier:

```java
@Bean
SecurityFilterChain ordersApi(
    HttpSecurity http,
    @Qualifier("ordersIntrospector")
    OpaqueTokenIntrospector introspector
) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read")
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(introspector)
            )
        )
        .build();
}
```

**Do not use another AS's introspector just because two AS instances share the same `client_id` or scope string.** An opaque token does not inherently provide a trusted issuer from its string alone, and trying to introspect a token sequentially across all AS instances can leak tokens and increase load.

## 12. Multiple `SecurityFilterChain`s: `securityMatcher` and `@Order`

A service with multiple groups of routes needs to avoid “gaps outside matchers”:

```java
@Configuration(proxyBeanMethods = false)
class MultipleChains {

    @Bean
    @Order(1)
    SecurityFilterChain orders(
        HttpSecurity http,
        @Qualifier("ordersIntrospector")
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll()
            )
            .build();
    }
}
```

Imports for `GET`/`POST`/`@Order`/`@Qualifier` are omitted. This is an **alternative variant** to the single-chain example, not a snippet to add alongside an existing app that already has chains with overlapping routes.

- **`securityMatcher`** determines **whether a request enters this chain**.
- **`requestMatchers`** selects **authorization rules inside the chain**.
- Spring Security chooses **the first matching chain** in order.
- A **fallback deny chain** prevents routes outside `/api/orders/**` from accidentally being left unprotected.
- If a health endpoint needs to be exposed, configure a narrow and explicit open path; do not use a broad `permitAll`.

**Must test** GET/POST, PATCH/DELETE, OPTIONS, actuator, path variations, routes matching no chain, and endpoints where multiple chains overlap.


## 13. `@ConfigurationProperties` and Typed Configuration Binding

A project with many AS parameters should group them into **typed configuration** instead of scattering `@Value` annotations:

```yaml
acme:
  security:
    introspection:
      uri: https://auth.example.com/oauth2/introspect
      client-id: orders-rs
      client-secret: ${AS_INTROSPECTION_CLIENT_SECRET}
      expected-issuer: https://auth.example.com
      expected-audience: https://api.example.com/orders
      connect-timeout: 2s
      read-timeout: 3s
```

Declare a configuration record:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "acme.security.introspection")
public record IntrospectionSettings(
    URI uri,
    String clientId,
    String clientSecret,
    String expectedIssuer,
    String expectedAudience,
    Duration connectTimeout,
    Duration readTimeout
) {}
```

Register property binding:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(IntrospectionSettings.class)
class OrdersBeanConfiguration {
    // Bean methods inject IntrospectionSettings qua tham số.
}
```

**Benefits:**

- Provides **a single typed configuration source**, easy to verify across environments.
- Easy to add mandatory validation for URI/credentials/audience.
- Beans do not have to hardcode URIs or read environment variables directly in multiple places.
- Allows testing different staging/prod properties.
- Clear key names while keeping timeout/security properties together.

**Especially:** `record.toString()` can automatically print **`clientSecret`**. Do not log `IntrospectionSettings`, raw configuration/environment, or full failure diagnostics containing secrets.

### Fail-Fast Validation

Consider Bean Validation or validating via a factory bean:

```text
REJECT STARTUP if:
  uri is absent or not an approved HTTPS URL
  OR clientId/clientSecret required by the AS contract are empty
  OR expectedIssuer/expectedAudience are missing
  OR readTimeout/connectTimeout not within approved bounds
```

Allowed bounds and validation methods should match the actual configuration. Do not add a default test secret to production just to make the context start successfully.

## 14. Issuer and Audience Validation: Not Automatic When Only Mapping `scope`

The AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

Spring Security maps `scope=orders:read` to the authority `SCOPE_orders:read`. However, **this authority alone is not enough to prove the token was issued for the Orders API**.

### Minimum Conditions

```text
valid_for_orders =
    authenticated_introspection_from_trusted_as
    AND active is strictly true
    AND expected issuer/trust context
    AND audience includes Orders API
    AND token within validity period
    AND sender proof valid when token bound
    AND appropriate scope
    AND tenant and domain ACL match
```

RFC 7662 only requires `active` in a successful introspection response; `iss`, `aud`, `exp`, and the extension `tenant_id` **are not mandatory fields in every response**. Therefore, **the AS and RS must have a clear metadata contract**:

| Metadata | If RS requires it but AS does not provide it | What not to do |
|---|---|---|
| `iss` | Use the configured AS trust anchor source or reject per contract | Trust an issuer claimed by the caller |
| `aud` | Reject if there is no evidence the token is intended for RS | Default to accepting all audiences |
| `exp` | Apply a special lifetime/cache policy or reject per contract | Cache the token indefinitely |
| `tenant_id` | Add a trusted tenant binding source or reject | Trust `X-Tenant` from the Internet |
| `cnf` with sender-constrained token | Disallow on routes requiring binding | Downgrade to plain bearer |
| `scope` | Do not fabricate required permissions missing from metadata | Self-grant `SCOPE_orders:read` |

## 15. `OpaqueTokenIntrospector` Wrapper: AS First, Resource Policy Second

A safe customization approach is to **delegate to the standard introspector** and then check claims:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    public ResourceBoundIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedIssuer,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate đã thực hiện authenticated introspection trước.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object issuer = principal.getAttribute("iss");
        if (!(issuer instanceof String value)
                || !expectedIssuer.equals(value)) {
            throw new BadOpaqueTokenException("Issuer policy mismatch");
        }

        Object audience = principal.getAttribute("aud");
        if (!containsAudience(audience, expectedAudience)) {
            throw new BadOpaqueTokenException("Audience policy mismatch");
        }

        return principal;
    }

    private static boolean containsAudience(Object actual, String expected) {
        if (actual instanceof String value) {
            return expected.equals(value);
        }
        if (actual instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }
}
```

**Security point:** When the delegate throws an exception because the token is inactive or the AS cannot verify it, the wrapper **does not return a principal**. When issuer/audience is wrong, the wrapper throws `BadOpaqueTokenException` instead of keeping mapped authorities.

**Example limitations:** The wrapper does not yet enforce `exp`, `nbf`, tenant, sender constraint/`cnf`, or ACL on its own. These checks must be designed according to the AS–RS contract and tested separately. If the AS does not publish `iss` but the trust anchor is already pinned by the authenticated AS endpoint and API contract, a different policy can be built; do not arbitrarily patch the check with `if (issuer == null) allow`.

### Avoiding Leaks in Exceptions

Do not include raw tokens, `client_secret`, `sub`, or the full introspection response in the `BadOpaqueTokenException` message. Only record the error category and correlation ID in a separate audit log.

## 16. Composing Beans Consistently

This snippet wires `IntrospectionSettings` and `ResourceBoundIntrospector` from the sections above:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(IntrospectionSettings.class)
public class OrdersResourceServerBeans {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        IntrospectionSettings settings
    ) {
        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri().toString())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new ResourceBoundIntrospector(
            delegate,
            settings.expectedIssuer(),
            settings.expectedAudience()
        );
    }

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            );
        return http.build();
    }
}
```

Imports appeared in earlier examples. **This is a structurally complete wiring**, though you must add domain authorization, validation for other claims, actuator/health policy, and secure transport appropriate to the application. Do not register two beans with the same function without clearly defining precedence.

**Intended processing chain:**

```text
Bearer token T
  -> ResourceBoundIntrospector
    -> SpringOpaqueTokenIntrospector
      -> AS authenticated introspection
      -> active check, AS token metadata
    -> issuer/audience validation
  -> OAuth2AuthenticatedPrincipal + SCOPE_ authorities
  -> HTTP / method security
  -> tenant / ownership ACL
```

## 17. HTTP Client Bean and Introspection Timeouts

The introspection path is a network dependency. If the AS is slow, an RS can exhaust its thread pool/connections before the application can return an error. You can bound:

- **Connect timeout**: time spent waiting to establish a connection.
- **Read timeout**: time spent waiting for response data.
- **Overall request budget**: total time the API can spend on authentication.
- **Concurrency cap / bulkhead**: number of concurrent requests calling the AS.
- **Retry budget**: number of attempts and total duration, with backoff/jitter when appropriate.
- **Circuit breaker**: prevents cascading overload, **never allowing tokens when the AS fails**.

The example `2s` connect and `3s` read timeouts are only **samples**; you must measure real AS p95/p99 and SLOs.

### Spring Security 7.1+ Variant with `RestClient`

**`RestClientOpaqueTokenIntrospector`** appears from **Spring Security 7.1** and uses `RestClient`. This example **replaces** `opaqueTokenIntrospector` in section 16; you should not create two beans of the same type simultaneously without specifying how to choose:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Bean
OpaqueTokenIntrospector introspectorWithTimeouts(
    IntrospectionSettings settings
) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(settings.connectTimeout());
    factory.setReadTimeout(settings.readTimeout());

    RestClient client = RestClient.builder()
        .requestFactory(factory)
        .defaultHeaders(headers ->
            headers.setBasicAuth(
                settings.clientId(),
                settings.clientSecret()
            )
        )
        .build();

    OpaqueTokenIntrospector delegate =
        new RestClientOpaqueTokenIntrospector(
            settings.uri().toString(), client
        );

    return new ResourceBoundIntrospector(
        delegate,
        settings.expectedIssuer(),
        settings.expectedAudience()
    );
}
```

**Version guard:** The `RestClientOpaqueTokenIntrospector` class does not exist in Spring Security 6.x/7.0. For earlier versions, use `SpringOpaqueTokenIntrospector` and `RestOperations`/`RestTemplate` per that version's API; older constructors may be deprecated in newer releases.

### Avoid Accidentally Sending Credentials to Another Host

The HTTP client must verify the TLS server certificate and hostname. Do not use “trust all”, and do not follow redirects that forward `Authorization: Basic` and the raw token to an arbitrary host from an untrusted caller/AS response. If the AS uses mTLS, manage client certificates/truststores under a dedicated policy.

## 18. Resources and Retry Budgets When the AS Is Slow

Suppose the Orders API receives:

```text
Incoming API requests:       10,000 requests/giây
Introspection cache miss:    30%
AS calls trước retry:        3,000 requests/giây

Nếu mỗi request retry thêm 2 lần (tổng 3 attempts):
    AS calls có thể tăng tới ~9,000 requests/giây
```

This is an illustrative load example, excluding stampedes, client retries, and anomalous traffic. When the AS is already overloaded, unbounded retries usually make the situation worse.

### Principles

1. Rate-limit at the RS edge before introspecting massive numbers of random tokens.
2. Cap concurrency; do not grant access when the circuit breaker is open.
3. Have finite retries with backoff when **the request actually still has budget**.
4. Do not retry `active:false`: that is a verified decision.
5. Single-flight per identical token/context helps reduce stampedes but does not solve scanning with unique tokens.
6. Do not treat timeout/HTTP 5xx/429 as `active:false`.
7. Do not log the `token=...` request body in retry/circuit breaker diagnostics.

**Availability must never be bought at the expense of authentication correctness.**

## 19. Error Handlers: 401, 403, and Dependency Failures

| Case | Evidence | Usually appropriate outcome |
|---|---|---|
| No Bearer on protected route | Unauthenticated | 401 + Bearer challenge |
| Malformed Bearer | Malformed credential | 400/401 per contract |
| AS returns `active:false` | Token verified inactive | 401 `invalid_token` |
| Active token but missing scope | Authenticated, authorization denied | 403 `insufficient_scope` |
| Token has scope but wrong audience | Token not intended for RS | Deny, usually 401 per policy |
| Token has sufficient scope but wrong owner/tenant | No permission on resource | 403 or 404 per policy |
| AS timeout/5xx on cache miss | Unknown | Fail closed, possibly 503 |
| Invalid RS introspection credentials | RS–AS error | Do not conclude the user token is expired |
| Malformed introspection response schema | No trusted data | Deny, classify as protocol error |

Spring Security provides handlers for Bearer resource servers, such as `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler`. They can be defined as beans:

```java
@Bean
BearerTokenAuthenticationEntryPoint bearerEntryPoint() {
    return new BearerTokenAuthenticationEntryPoint();
}

@Bean
BearerTokenAccessDeniedHandler bearerDeniedHandler() {
    return new BearerTokenAccessDeniedHandler();
}
```

Then **inject them via method parameters** into the chain and wire them:

```java
http.exceptionHandling(ex -> ex
    .authenticationEntryPoint(bearerEntryPoint)
    .accessDeniedHandler(bearerDeniedHandler)
);
```

**Important:** Simply defining handler beans **does not guarantee replacing handlers for every chain**; wiring must be explicit. To return **503 specifically for AS timeouts**, classify dependency exceptions reliably and register a version-appropriate handler. **Do not turn an AS error into a valid principal to force HTTP 200.**

Avoid returning the full introspection response, sensitive expected scopes, tokens, or client secrets in error responses.

## 20. Do Not Generate a Principal Without `active` Evidence

RFC 7662 introspection may return:

```json
{"active": true, "scope": "orders:read"}
```

or:

```json
{"active": false}
```

**`active:false` does not necessarily mean the token is expired**; it may be unknown, revoked, or the caller may not be allowed to introspect in that context.

### Extremely Dangerous Anti-Pattern

```java
// KHÔNG AN TOÀN:
@Bean
OpaqueTokenIntrospector allowAnyToken() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "fake-subject",
        Map.of("sub", "fake-subject"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
```

The method above **grants permissions for any token string**, including random tokens never issued by the AS. This is an authentication bypass.

**Correct:** Create a bean that calls `delegate.introspect(token)` first; if the delegate throws an exception, there is no valid `Authentication`. Caches may only hold **verified** metadata within an appropriate TTL/contract.

## 21. Authority Mapping Bean from Trusted Metadata

Under default opaque configuration, an AS response:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

typically produces:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Do not use `hasRole("orders:read")` to check scopes: `hasRole` by default implies the `ROLE_` prefix, not `SCOPE_`.

### Adding Application Roles via an Allowlist

If the AS genuinely provides a trusted `app_role` extension claim, you can wrap it:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersRoleMapper implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    public OrdersRoleMapper(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        if ("orders_auditor".equals(principal.getAttribute("app_role"))) {
            authorities.add(
                new SimpleGrantedAuthority("ROLE_ORDERS_AUDITOR"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(), principal.getAttributes(), authorities
        );
    }
}
```

**Do not do this:**

```java
// KHÔNG AN TOÀN nếu không có contract/allowlist:
new SimpleGrantedAuthority("ROLE_" + principal.getAttribute("role"))
```

Because `role=superadmin` in metadata not approved by an issuer/tenant-specific policy could turn into a global privilege. If a role is tenant-scoped, check a **tenant-aware business policy** instead of creating a system-wide `ROLE_ADMIN`.

## 22. Authentication Converter Is a Different Extension Point from Introspector

Spring Security may allow customizing **`OpaqueTokenAuthenticationConverter`**, converting the pair of raw token and **verified** `OAuth2AuthenticatedPrincipal` into an appropriate `Authentication`.

| Extension point | Input | Output | When to use |
|---|---|---|---|
| `OpaqueTokenIntrospector` | Token string | Authenticated principal/metadata | Call AS, validate, map attributes |
| `OpaqueTokenAuthenticationConverter` | Token + verified principal | `Authentication` | Custom authentication representation |
| `AuthorizationManager` | Authentication + request/method context | Access decision | Scope/route/method authorization |
| `OrderAccessPolicy` | Principal + Order/tenant | Decision | Object-level ACL |

**A converter must not return a successful authentication if introspection failed.** When the goal is only to add a few authorities, a wrapper introspector is usually simpler.

**Version caveat:** The DSL/bean wiring location for converters varies across Spring Security releases. Check your project version's API and write tests to confirm the converter is actually invoked; do not create a bean and assume the framework will definitely auto-discover it.

## 23. Sender-Constrained Tokens and `cnf`: More Than Fixing One Bean

The AS may issue access tokens bound to an **mTLS certificate** per RFC 8705 or a **DPoP key** per RFC 9449. Introspection may provide:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-certificate>"
  }
}
```

**Checking the token** and **proving sender possession** are two separate steps:

1. The introspector calls the AS and receives `active`, `cnf`, and metadata.
2. The RS verifies the proof on the **current request**:
   - mTLS: the client certificate is verified by the TLS stack, comparing the SHA-256 of the **certificate's DER** with `cnf.x5t#S256`.
   - DPoP: signature, `htm`/`htu`/`iat`/`jti`/nonce when required by the profile, and `cnf.jkt`.
3. If the proof is invalid/missing, **deny**, even if the token is active and the scope matches.

**`OpaqueTokenIntrospector#introspect(String token)` does not directly receive the TLS peer certificate or full HTTP request context.** Appropriate gateway/filter/authorization integration is required; **do not accept a self-asserted `X-Client-Cert` header** as proof.

## 24. Secrets Configuration, Profiles, and Rotation

### Secret Injection via Environment

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${AS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

The expressions above are **placeholders**; production uses a secret manager/platform secrets with clear access controls and rotation.

### Distinguish Three Lifecycles

| Operation | Subject | Should not assume |
|---|---|---|
| Rotate RS introspection secret | RS → AS credential | Does not revoke all access tokens by default |
| Rotate RS TLS client certificate | RS → AS workload/channel auth | Does not automatically change client → RS access-token binding |
| Revoke OAuth access token | Credential currently used by client | May not be seen immediately by every RS if cached |
| Rotate AS endpoint/issuer | Trust anchor and metadata | Do not just swap the URL without validating the security contract |

**Profiles:** `application-dev.yml`, staging/prod may use different AS endpoints and credentials. You must test that **production can never enable a fake allow-all introspector** via an accidental profile or condition.

**Do not record raw secrets** in startup logs, exceptions, config dumps, APM, or incident tickets. On errors, log `missing_secret`, `introspection_caller_auth_failed`, and correlation IDs instead of secrets.

## 25. Introspection Caching and Revocation Window

A positive cache can reduce AS traffic, but creates a window where a revoked token is still seen as active by the RS:

```text
10:00:00  RS introspect T -> active:true; cache 30s
10:00:06  AS revoke T
10:00:15  RS có thể vẫn dùng cached metadata T
10:00:30  Cache hết TTL
10:00:31  RS introspect T -> active:false
```

**A standard introspector does not imply having a distributed cache/revocation solution.** If adding a cache bean/wrapper, you must write a dedicated contract and tests.

### Safe Caching Policy

- Cache **only metadata verified by the AS**; do not cache raw HTTP responses from untrusted sources.
- Keep positive TTL small per threat model, **never exceeding trusted `exp`**.
- Do not serve stale cache past TTL merely because the AS timed out.
- Include issuer, RS identity, tenant/audience, and policy version in the cache key **when required by the response contract**.
- Do not use the raw Bearer token as a Redis key or log it; consider an HMAC fingerprint with a dedicated key.
- Cache must retain `scope`, `aud`, `exp`, and `cnf` when required by policy.
- New requests with mTLS/DPoP-bound tokens **must still verify proof**, even on a cache hit.
- Changes to scope/role policy or tenant membership must invalidate entries per policy.
- Monitor the delay from AS revocation to **actual RS rejection**.

### Sample TTL

```text
positive_ttl = max(0, min(
    configured_max_ttl,
    trusted_exp - trusted_now - safety_margin
))
```

If the AS does not return `exp`, use a conservative TTL per contract or disallow caching under sensitive policies. Do not extend lifetimes by guesswork.

## 26. When the AS Is Unavailable: Fail Closed

A service must distinguish three states:

| State | Evidence | Action |
|---|---|---|
| **Verified valid** | `active:true`, metadata/trust policy satisfied | Proceed to scope and domain ACL |
| **Verified invalid** | `active:false`, wrong issuer/aud/exp | Deny |
| **Unknown** | AS timeout/HTTP 5xx/429, malformed response, cache miss | **Deny/fail closed**, possibly 503 |

### Anti-Pattern

```java
// KHÔNG AN TOÀN:
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return principalWithReadScope(); // biến AS outage thành auth bypass
}
```

Or modifying the filter chain:

```java
// KHÔNG AN TOÀN:
.anyRequest().permitAll()
```

to “fix 401 errors”. The consequence is turning an AS outage into a window where attackers can use invalid tokens.

**Proper resilience:** timeouts, bulkheads, retry budgets, caching verified results within TTL, circuit breakers purely for load shedding, observability, and AS capacity planning. Without valid evidence, do not grant access.

### Valid Cache During AS Outages

You may use a **verified cached result still within its TTL** if policy allows, but do not use it past `exp`, do not skip sender proof, and do not extend TTL based on timeout counts.


## 27. Method Security and Domain Authorization Under Bean Configuration

HTTP authorization gates by route, but domain logic may be invoked from multiple controllers, event listeners, or other services. Spring Security supports **method authorization** with `@EnableMethodSecurity` and `@PreAuthorize`.

```java
@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId) {
        // Gọi domain policy/check ownership trước khi trả dữ liệu.
        return loadOnlyOrderAuthorizedForCurrentPrincipal(orderId);
    }
}
```

`OrderDto` and `loadOnlyOrderAuthorizedForCurrentPrincipal` are **domain placeholders** that need to be implemented. `@PreAuthorize` by itself only checks scope; it does not automatically know whether the user is allowed to view this order ID.

### Object-Level Authorization via Policy Bean

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderPolicy.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) {
    return orderRepository.getOrderVisibleForCurrentPrincipal(orderId);
}
```

`orderPolicy` is an application-defined bean checking principal/tenant/ownership against a trusted source. Do not infer the tenant from a client-sent `X-Tenant` header unless validated against the principal policy. Especially with the **client credentials grant**, `sub` may not represent a user; business policy must understand `client_id` and workload identity.

### Proxy/Self-Invocation Note

Interception/proxy-based method security can be bypassed when calling a method inside the same bean via `this.method()`. Design bean boundaries properly, test at the method level, and enforce authorization at the data layer when needed.

## 28. Logging and Metrics: Debuggable Without Leaking Tokens

Custom beans can easily end up containing lines like:

```java
log.info("introspect token={}", token); // KHÔNG AN TOÀN
log.debug("introspection config={}", settings); // có clientSecret!
```

The token may still be valid; introspection settings may contain the RS's credentials. Neither may appear in logs/traces/APM.

### Audit Events That Should Be Logged

```json
{
  "event": "oauth.introspection.result",
  "resource_server": "orders-rs",
  "issuer_id": "auth-main",
  "outcome": "verified_inactive",
  "duration_ms": 23,
  "request_id": "req-e12d"
}
```

If the AS times out, `outcome` should be `dependency_unavailable`, **not** labeled `expired`. `active:false` does not necessarily mean expired.

### Useful Metrics

| Metric | Purpose |
|---|---|
| `introspection_requests_total` | Count AS calls by RS/caller |
| `introspection_latency_seconds` | Detect p95/p99 increases |
| `introspection_invalid_total` | Tokens verified inactive |
| `introspection_unknown_total` | Dependency/timeouts/protocol errors |
| `api_authorization_denied_total` | 403 missing scope/domain ACL |
| `introspection_cache_hit_ratio` | Understand cache offloading of AS |
| `revocation_enforcement_delay` | Time until RS starts rejecting revoked tokens |
| `introspection_caller_auth_failure_total` | Invalid/expired RS credentials |
| `sender_constraint_failure_total` | mTLS/DPoP mismatch |

**Do not use access tokens, refresh tokens, the `Authorization` header, `client_secret`, or full HMAC fingerprints as metric labels**: this leaks secrets and creates extreme cardinality.

## 29. Unit/MockMvc Tests with `opaqueToken()`

Spring Security Test supports `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readScopeCanPassHttpRule() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )
        )
    ).andExpect(status().isOk());
}

@Test
void billingScopeCannotReadOrders() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_billing:read")
            )
        )
    ).andExpect(status().isForbidden());
}
```

**This code assumes a controller fixture and Domain ACL that allow GET Order 42** for the principal in the test; without such fixtures, expecting 200 is inappropriate. This test primarily verifies **HTTP authorization rules** and does not call the AS.

### Limitations

`opaqueToken()` **creates a simulated Authentication** and does not prove:

- The introspection URI is correct.
- `clientSecret` is correct and does not leak.
- The AS returns `active:true`.
- The issuer/audience validation wrapper runs.
- TLS verification and dependency timeouts work.
- Cache/revocation updates properly.
- Multi-bean configuration picks the right introspector.

Separate integration tests are needed for **raw Bearer header → filter → introspector → AS stub**.

## 30. Testing Bean Wiring with a Raw Bearer Header

An integration test can use a mock AS (e.g., an internal HTTP stub) or a **test-specific `OpaqueTokenIntrospector`** injected into the chain, then send a request:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer opaque-test-token
```

If using a mock introspector, confirm that `introspect("opaque-test-token")` is actually called.

### Test Pseudocode

```java
// PSEUDOCODE: cần @SpringBootTest, @AutoConfigureMockMvc,
// mock/test configuration, controller fixture và imports thích hợp.

@Test
void apiUsesConfiguredIntrospectorBean() throws Exception {
    when(testIntrospector.introspect("opaque-test-token"))
        .thenReturn(principalWithScopeAndAudience(
            "orders:read", "https://api.example.com/orders"
        ));

    mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer opaque-test-token"))
        .andExpect(status().isOk());

    verify(testIntrospector).introspect("opaque-test-token");
}
```

**This is an illustrative test skeleton**, not a built-in method named `principalWithScopeAndAudience`. The test-specific introspector must be registered without creating two beans of the same type lacking a qualifier; newer Spring Boot/Spring Test versions may have different mock bean annotations than older versions.

### Real Test with an AS Stub

To test the HTTP client and response parsing, the AS stub should return:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "exp": 1924992000
}
```

and variants:

```json
{"active": false}
```

```json
{"active": "true", "scope": "orders:read"}
```

**Note on `exp`:** The example timestamp must be in the future relative to the test's fake clock; do not hardcode a past timestamp and expect 200. Tests need consistent clocks and fixtures. For malformed `active`, do not coerce the string `"true"` into boolean true and allow access.

## 31. Verifying Bean Precedence with Integration Tests

Some projects combine Spring Boot properties, a custom introspector, and a `SecurityFilterChain` with explicit DSL, making it hard to know **which bean is actually used**.

**Required assertions:**

1. The app starts under the right profile with the **expected AS endpoint/credentials**.
2. `SecurityFilterChain` is registered and matches the routes needing protection.
3. The right `OpaqueTokenIntrospector` bean is selected when multiple implementations exist.
4. DSL `.introspector(X)` calls **X**, not Y by mistake.
5. The issuer/audience validation wrapper actually runs.
6. When AS returns inactive, Spring does not create an authenticated principal.
7. When AS times out or returns malformed responses, Spring grants no access; HTTP outcomes are classified.
8. When a fallback chain exists, all routes fall under an intentional policy.
9. The production profile cannot enable a test `allowAnyToken` bean.
10. The condition/bean graph still meets expectations after upgrading Spring Boot/Spring Security.

**A useful testing technique:** create two mock AS instances with different URIs in staging, mark a token active only at the allowed AS, and verify the service **does not hit the other endpoint**. Do not use production tokens.

### Actuator/Bean Diagnostics

You can use the bean graph/auto-configuration condition report in protected environments, but **do not expose actuator bean/config endpoints publicly** just for debugging; these endpoints can reveal structure, property names, and infrastructure details.

## 32. Matrix of 80 Bean Configuration Test Cases

The cases below form a suggested test plan. Some HTTP statuses/scopes depend on the application's contract; **always assert no business side effects occur when authorization is insufficient**.

| # | Scenario | Expected Result |
|---:|---|---|
| 1 | Properties only, no custom beans | Boot creates Resource Server via appropriate auto-config |
| 2 | Custom `SecurityFilterChain` with `opaqueToken` | Proper Bearer introspection |
| 3 | Custom chain forgets `opaqueToken` | Test detects Bearer authentication is not working |
| 4 | Custom introspector bean calls delegate | AS is called and metadata is verified |
| 5 | Custom introspector returns principal without calling delegate | Security test fails |
| 6 | Properties AS-A, DSL explicit introspector AS-B | Test verifies the right bean/URI is selected |
| 7 | Two introspectors without qualifier | Context fails clearly or selection is explicitly defined |
| 8 | `@Qualifier("ordersIntrospector")` | Orders chain calls Orders AS |
| 9 | `@Qualifier("billingIntrospector")` | Billing chain calls Billing AS |
| 10 | Broad chain placed before narrow chain | Test detects route getting wrong policy |
| 11 | A route matches no chain | Must not bypass protection |
| 12 | Fallback deny chain removed | Test detects uncovered route |
| 13 | `GET /api/orders/**` with `orders:read` | Passes coarse-grained rule |
| 14 | GET with only `billing:read` | 403 when token is valid |
| 15 | POST with only read scope | 403 |
| 16 | POST with write scope | Passes coarse-grained rule |
| 17 | PATCH/DELETE without rule | Denied per policy |
| 18 | `scope=admin` | Does not automatically grant `ROLE_ADMIN` |
| 19 | Token with `active:false` | 401 and no business side effects |
| 20 | Expired token | Deny |
| 21 | Revoked token | Deny per AS/cache SLO |
| 22 | AS response `active:"true"` | Rejected |
| 23 | AS response missing `active` | No valid principal created |
| 24 | AS response malformed JSON | Fail closed |
| 25 | Oversized AS response | Bounded response/deny |
| 26 | AS timeout and cache miss | Fail closed, possibly 503 |
| 27 | AS HTTP 503 | Fail closed |
| 28 | AS HTTP 429 | Backpressure, no access granted |
| 29 | AS rejects RS introspection credentials | Do not infer user token is expired |
| 30 | HTTPS endpoint changed to HTTP | Policy test blocks it |
| 31 | Untrusted AS hostname certificate | TLS verification rejects |
| 32 | Redirect to attacker host | Do not send token/RS credentials |
| 33 | Client secret missing at startup | Fail fast, no fallback |
| 34 | Secret written to config dump | Redaction test fails |
| 35 | Wrong `iss` in introspection response | Wrapper denies |
| 36 | Missing `iss` per contract | Deny or explicit trust-anchor policy |
| 37 | Wrong `aud` | Wrapper denies |
| 38 | Missing `aud` per contract | Deny |
| 39 | `aud` array includes Orders API | Wrapper continues policy |
| 40 | `aud` array excludes Orders API | Deny |
| 41 | Expired `exp` | Deny |
| 42 | Future `nbf` when required by profile | Deny |
| 43 | Token has right scope but wrong tenant | Domain ACL denies |
| 44 | User does not own Order 42 | Domain ACL denies |
| 45 | Client credentials token without user subject | Workload policy validates properly |
| 46 | Request sends `X-Role=ADMIN` | Does not add ROLE_ADMIN |
| 47 | Request sends `X-Scope=orders:write` | Does not add scope |
| 48 | `app_role` has non-allowlisted value | Does not add new authority |
| 49 | Extension claim has wrong type | Does not escalate privileges |
| 50 | Role mapping from another issuer | Do not misuse across trust contexts |
| 51 | Servlet app uses reactive introspector type | Architecture/wiring test fails |
| 52 | WebFlux app uses blocking introspector | Test detects incompatibility |
| 53 | `@Configuration(proxyBeanMethods=false)` calls bean factory directly | Test detects non-DI instance |
| 54 | HTTP client timeout config not applied | Integration test deadline fails |
| 55 | AS outage causes retry storm | Retry budget caps it |
| 56 | Cache miss storm on same token | Appropriate single-flight/budget |
| 57 | Invalid token flood across many keys | Rate/size limits prevent DoS |
| 58 | Positive cache outlives `exp` | No access granted |
| 59 | Revoked token still cached as active | Measure enforcement lag against SLO |
| 60 | Cache mixes issuer A/B metadata | Never cross-used |
| 61 | Cache mixes tenant A/B | Never cross-used |
| 62 | Cache uses raw token key and logs Redis key | Security test fails |
| 63 | AS outage retries from expired-TTL stale cache | No access granted |
| 64 | mTLS-bound token used with another cert | Deny even if `active:true` |
| 65 | DPoP-bound token missing proof | Deny |
| 66 | Spoofed `X-Client-Cert` HTTP header | Not treated as TLS proof |
| 67 | CSRF/cookie-based app has CSRF blindly disabled | Security test fails |
| 68 | Health endpoint accidentally exposes actuator details | Policy test fails |
| 69 | `@PreAuthorize` not enabled | Method security test fails |
| 70 | Self-invocation bypasses method interceptor | Test detects domain bypass |
| 71 | `opaqueToken()` test passes but URI is wrong | Raw-header/AS-stub test catches error |
| 72 | Mock principal unit test passes but delegate returns inactive | AS-stub test catches error |
| 73 | Version upgrade removes old introspector API | Compile/integration test detects |
| 74 | `RestClientOpaqueTokenIntrospector` on Spring Security prior to 7.1 | Do not use unavailable class |
| 75 | Test checks non-scope factor authority | Do not confuse `FACTOR_*` with `SCOPE_` |
| 76 | Logs/traces contain `Authorization: Bearer` | Redaction test fails |
| 77 | Logs/traces contain RS Basic secret | Redaction test fails |
| 78 | Invalid token still triggers handler side effect | Security integration test fails |
| 79 | AS recovers after outage | Resumes verification without stale data |
| 80 | Prod profile enables fake `allowAnyToken` bean | Startup/security test blocks |

**For critical negative tests**, assert: HTTP response exposes no sensitive data, domain handlers commit no side effects, no raw tokens/secrets appear in logs, and custom beans do not synthesize a valid `Authentication`.

## 33. Given–When–Then Test Case: Valid Scope but Wrong Audience

```text
Given:
  RS Orders yêu cầu scope orders:read
  Expected audience là https://api.example.com/orders
  AS mock trả:
    active:true
    scope:orders:read
    aud:https://api.example.com/billing
    iss:https://auth.example.com

When:
  Client gửi Authorization: Bearer opaque-test
  Custom SecurityFilterChain gọi ResourceBoundIntrospector
  Delegate introspect qua AS mock

Then:
  ResourceBoundIntrospector từ chối audience mismatch
  Không tạo authentication được dùng để đọc Orders
  GET /api/orders/42 không trả order data
  Không có business handler side effect
  HTTP/logs không chứa raw token hoặc AS client secret
```

**Significance:** `SCOPE_orders:read` is insufficient if the token is meant for another resource. This test simultaneously verifies that **the bean is actually wired**, not just that `hasAuthority` works.

## 34. Case Study: Migrating from Properties-Only to Bean Configuration

### Phase A — Initial Deployment

An API starts with only:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/introspect
          client-id: orders-rs
          client-secret: ${AS_INTROSPECTION_SECRET}
```

The default configuration may only require **authenticated()**; the application does not yet distinguish read and write scopes.

### Phase B — Adding `SecurityFilterChain`

- GET requires `SCOPE_orders:read`.
- POST requires `SCOPE_orders:write`.
- Unknown routes are denied.
- Method/domain ACLs exist for tenant and ownership.
- Test old clients with insufficient scopes receive 403; **do not relax the rule to `authenticated()` to mask the issue**.

### Phase C — Adding an `OpaqueTokenIntrospector` Wrapper

- Delegate still calls the AS.
- Validate issuer and audience.
- Do not use the caller's `client_id` as the audience.
- Test raw Bearer headers and a mock AS returning active/inactive/wrong audience.

### Phase D — Transport Hardening

- TLS/hostname verification.
- Secret injection and rotation.
- Timeouts/backoff/concurrency.
- Monitoring without logging raw tokens.
- Short cache TTL and revocation enforcement SLO per threat model.

### Phase E — Rollout

- Staging tests before production; never use real production tokens in fixtures.
- Confirm `SecurityFilterChain` has the right matcher/order/bean.
- Monitor 401/403/unknown separately.
- Have a rollback **to the nearest safe policy**, never rolling back to “allow all”.

## 35. Common Pitfalls in Bean-Based Configuration

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `SecurityFilterChain` and forgetting `opaqueToken` | Bearer auth does not work as expected | Explicit wiring + tests |
| Creating an introspector that returns an arbitrary principal | Authentication bypass | Delegate to AS |
| Using `JwtDecoder` by mistake on an opaque path | Incorrect validation | Use `OpaqueTokenIntrospector` |
| A `@Bean` calls another bean method directly when proxies are off | Instance differs from DI | Method/constructor injection |
| Using `@Primary` when DSL already explicitly sets X | Misunderstood precedence | Test actual chain |
| Two beans of the same type without qualifier | Ambiguity/startup issues | `@Qualifier`/explicit DSL |
| Multiple chains missing fallback | Routes outside matchers left unprotected | Catch-all deny |
| Broad `permitAll` placed before scope rules | Authorization bypass | Rule ordering/tests |
| `hasRole("orders:read")` for scopes | Does not match `SCOPE_` | `hasAuthority("SCOPE_orders:read")` |
| `authenticated()` only | Missing scope authorization | HTTP/method rules |
| Not validating issuer/audience | Cross-resource token misuse | AS–RS contract + wrapper |
| Mapping any role claim to `ROLE_ADMIN` | Privilege escalation | Allowlist + tenant context |
| Not checking object ACL | Cross-tenant data leak | Domain policy |
| TLS trust-all | Leaks bearer + RS credentials | Verify TLS/hostname |
| HTTP client with no timeouts | Exhausts threads/pool | Bounded timeouts/resources |
| Unbounded retries | Worsens AS outage | Retry budget/circuit breaker |
| Fail-open on AS timeout | API accepts invalid tokens | Fail closed |
| Positive cache past `exp` | Expired tokens still accepted | Bounded TTL |
| Not handling revocation lag | Revoked tokens remain usable | TTL/invalidation/SLO |
| Debug-logging raw requests | Token/secret leaks | Structured safe logs |
| Using MockMvc `opaqueToken()` as AS proof | No network call made | Raw Bearer integration test |
| Copying Spring Security 7.1 API to 6.x | Compilation fails | Pick matching version |
| Mixing servlet and reactive beans | Wiring/event loop bugs | Matching stack |

## 36. Servlet and WebFlux: Which Beans Correspond?

| Item | Servlet stack | Reactive WebFlux |
|---|---|---|
| HTTP builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector bean | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Default implementation | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Rule DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Request context | Servlet/Spring Security context | Reactor context |
| Scope mapping | `SCOPE_...` | `SCOPE_...` |

### Reactive Bean Example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration(proxyBeanMethods = false)
class ReactiveApiConfiguration {

    @Bean
    ReactiveOpaqueTokenIntrospector introspector(
        IntrospectionSettings settings
    ) {
        return SpringReactiveOpaqueTokenIntrospector
            .withIntrospectionUri(settings.uri().toString())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }

    @Bean
    SecurityWebFilterChain api(
        ServerHttpSecurity http,
        ReactiveOpaqueTokenIntrospector introspector
    ) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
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

**This is an ALTERNATIVE variant to the Servlet sample; do not declare both in the same sample application.** Reactive request processing must not block on a synchronous HTTP client; use `ReactiveOpaqueTokenIntrospector`, the matching context, and corresponding integration tests.

## 37. Spring Boot Bean Configuration Implementation Checklist

### Initialization

- [ ] Identified servlet/WebFlux stack and Spring Boot/Spring Security versions.
- [ ] Using a compatible dependency BOM without copying APIs from another release.
- [ ] Have `SecurityFilterChain`/`SecurityWebFilterChain` covering protected routes.
- [ ] DSL uses **`opaqueToken`** for the introspection path.
- [ ] `OpaqueTokenIntrospector` bean delegates to a real AS, not a fake allow-all.
- [ ] Understand precedence of properties vs custom bean vs explicit DSL.
- [ ] With multiple beans/AS instances, use qualifiers and explicit trust contexts.
- [ ] With multiple chains, test ordering and fallback deny.
- [ ] Use DI; do not call factory methods directly without appropriate bean proxy semantics.
- [ ] Verified startup under the production profile with no test stubs.

### Security

- [ ] Introspection endpoint is a trusted HTTPS URI, never taken from user requests.
- [ ] RS introspection credentials come from a secure secret source, never committed to repo/logs.
- [ ] AS returns `active:true` with valid schema; inactive tokens are rejected.
- [ ] Issuer, audience, exp/nbf, tenant, and binding policies are checked per contract.
- [ ] `scope` → `SCOPE_...`; routes require exact `hasAuthority`.
- [ ] Custom role mapping uses an allowlist and is not applied globally across wrong tenants.
- [ ] Domain authorization checks ownership/ACL.
- [ ] mTLS/DPoP sender-bound tokens verify proof on the current request.
- [ ] No tokens/secrets/PII leak into APM, logs, or test reports.
- [ ] Never fail-open on AS/IdP/network/protocol errors.

### Operations

- [ ] HTTP client has TLS verification, timeouts/budgets, bounded retries, and concurrency caps.
- [ ] Metrics exist for AS availability/latency and invalid vs unknown outcomes.
- [ ] Introspection cache, if used, has a finite TTL never exceeding `exp`.
- [ ] Cache keys are partitioned by issuer/tenant/RS context without leaking tokens.
- [ ] Realistic revocation propagation/enforcement SLO is defined.
- [ ] RS credentials are rotated independently of the access token lifecycle.
- [ ] Custom error handling distinguishes 401/403/503 when required by policy.
- [ ] Health/actuator endpoints have dedicated public/trusted policies.
- [ ] Incident runbook exists for AS outages and credential compromise.

### Testing

- [ ] MockMvc `opaqueToken()` tests authority rules.
- [ ] Raw Bearer + mock AS/stub introspector tests bean wiring.
- [ ] Tests cover AS `active:false`, wrong aud/iss/exp/tenant, and ACL denials.
- [ ] Tests cover timeouts/429/5xx/malformed responses and fail-closed behavior.
- [ ] Tests verify no business side effects on all rejection paths.
- [ ] Tests cover multiple chains/beans/qualifiers and profile isolation.
- [ ] Tests cover cache revocation lag/sender-binding proof if applicable.
- [ ] Tests verify logs/traces do not leak tokens or RS credentials.
- [ ] Compile/integration tests run when upgrading Spring Security/Spring Boot versions.

## 38. Self-Check Questions

**1. What are the two central beans when using opaque tokens in Spring Boot?**

`SecurityFilterChain` defines HTTP security/authorization; `OpaqueTokenIntrospector` verifies bearer tokens via the AS and supplies the principal/attributes.

**2. When are properties sufficient and when are beans needed?**

Properties can suffice to specify the URI/RS credentials and enable auto-config. Beans are needed for custom routes, validators, role mapping, HTTP timeouts/TLS, or multiple trust domains.

**3. Why can creating `@Bean SecurityFilterChain` change security behavior?**

It can replace Boot's default chain; forgetting `opaqueToken` or missing rules/fallback can cause requests to be handled improperly or bypass protection.

**4. Does `.introspector(X)` in the DSL take precedence over a `@Primary` bean `Y`?**

When a chain specifies X directly, the chain uses **X**. Test the actual wiring rather than guessing which bean will be used.

**5. How does `@Configuration(proxyBeanMethods=false)` affect calling a `@Bean` method directly?**

It becomes a plain Java method call, which may create an instance different from the singleton in the Spring context. Use method/constructor injection to receive the container-managed bean.

**6. Why is creating an `OAuth2AuthenticatedPrincipal` with `SCOPE_orders:read` upon AS timeout dangerous?**

That is an **authentication bypass** because there is no proof the token is active; you must fail closed.

**7. What authority does `scope=orders:read` receive under default mapping?**

`SCOPE_orders:read`. Use `hasAuthority("SCOPE_orders:read")`, not `hasRole("orders:read")`.

**8. What if a token has the right Orders scope but a Billing audience?**

Reject it. Scope does not make a token acceptable at a resource outside its audience.

**9. Does the introspector bean have enough data to verify an mTLS-bound token?**

Not necessarily. It receives the token string; mTLS requires the client certificate/proof on the current request or a trusted gateway context. Appropriate integration must be added.

**10. What if the AS times out while a verified cache entry is still within TTL?**

The cache may be used per policy, within `exp`, scope/aud/tenant, and current proof limits. Do not auto-extend TTL or grant access from stale data.

**11. Does `opaqueToken()` in a MockMvc test call a real AS?**

No. It creates a simulated authentication. To test bean/HTTP introspection, send a raw Bearer header and use a mock AS or test-specific introspector.

**12. If there are two `OpaqueTokenIntrospector` beans, will Spring always know which one to pick?**

No. You need `@Qualifier`/`@Primary`/explicit DSL by design and tests. Picking a bean for the wrong AS can cause trust confusion or token leakage.

**13. Why is a fallback chain needed with multiple `SecurityFilterChain`s?**

So routes that do not match specialized chains still receive an intentional policy—usually deny—rather than remaining unprotected.

**14. Which conditions must be checked besides `SCOPE_orders:read`?**

Issuer, audience, token validity, tenant, sender binding when present, and business ACL/ownership of each order.

**15. Can `RestClientOpaqueTokenIntrospector` be used on all Spring Security 6.x versions?**

No. This class appeared in Spring Security 7.1. Older projects use `SpringOpaqueTokenIntrospector`/`RestOperations` or version-compatible APIs.

**16. Why should you not log the entire `IntrospectionSettings`?**

Because the record can contain the client secret; `toString()` may print all fields.

**17. Why must you distinguish between `active:false` and an AS timeout?**

`active:false` is the AS's conclusion that the token is inactive; a timeout is **unknown** and must not be inferred as expired. Neither grants access without a valid cache entry, but operations and error handling differ.

**18. Is having a `SecurityFilterChain` bean protecting GET Orders enough to block reading another tenant's order?**

No. HTTP rules are coarse-grained; domain ACLs and tenant filtering remain mandatory.

**19. Does rotating the RS introspection secret automatically revoke all clients' access tokens?**

Not by default. That is the credential for the RS to query the AS; token lifecycle and revocation have separate mechanisms.

**20. What should be tested after a Spring upgrade?**

Bean auto-config/precedence, imports/APIs, multiple chains, scope mapping, factor authorities, error handlers, HTTP client timeouts, token/issuer/audience validation, and security regressions.

## Key Takeaways

**Bean-based configuration** in Spring Boot gives explicit control over **`SecurityFilterChain` (HTTP rules)** and **`OpaqueTokenIntrospector` (verifying opaque Bearer tokens with the AS)**. When declaring custom beans, Spring Boot may back off for the application's config; explicit DSL can further specify an implementation in place of the default bean. Therefore, you must understand **bean selection, matchers, and ordering**, not just write valid Java syntax.

**Only grant authorities after introspection with a trusted AS succeeds.** `active:true` does not replace checking issuer, audience, expiration, tenant, mTLS/DPoP proof, or domain ACLs. Scopes are mapped to `SCOPE_...`, while permissions on specific resources remain governed by domain policy. **An AS outage is never a reason to accept unverified tokens**; timeouts, retry budgets, cache TTLs, and revocation SLOs must be designed with strict bounds. Secrets/tokens must never leak into logs or config dumps.

### References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): custom beans, precedence, scope mapping, HTTP clients.
- [Spring Security — Resource Server Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive equivalents.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `securityMatcher`, `requestMatchers`.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`.
- [Spring Security — `SpringOpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html).
- [Spring Security — `RestClientOpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): Spring Security 7.1+.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Note on versions and examples:** These snippets demonstrate how to compose Spring beans; domain classes, test harnesses, and some imports are intentionally omitted. Production configuration must rely on the actual BOM/version and run integration/security tests. In particular, **`RestClientOpaqueTokenIntrospector` requires Spring Security 7.1+**, while the `SpringOpaqueTokenIntrospector` builder is available from 6.5+.
