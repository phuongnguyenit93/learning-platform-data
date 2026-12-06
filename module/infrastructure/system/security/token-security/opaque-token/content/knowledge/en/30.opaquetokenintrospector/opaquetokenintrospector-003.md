# SpringOpaqueTokenIntrospector

## Learning Objectives

After completing the lesson **“SpringOpaqueTokenIntrospector”** in the **OpaqueTokenIntrospector** chapter, you will be able to:

- Explain the role of `SpringOpaqueTokenIntrospector` and the `OpaqueTokenIntrospector` interface in Spring Security's **OAuth 2.0 Resource Server**.
- Describe the **RFC 7662 Token Introspection** request/response and the processing path **BearerTokenAuthenticationFilter → authentication provider → introspector → authorization**.
- Distinguish the responsibilities of **SpringOpaqueTokenIntrospector**, **NimbusOpaqueTokenIntrospector**, **JwtDecoder**, the Authorization Server (AS), and the Resource Server (RS).
- Configure the `introspection-uri` endpoint, caller credentials, and `SecurityFilterChain` for Spring Boot, avoiding confusion with `issuer-uri`, JWKS, or the token endpoint.
- Understand how the `active`, `scope`, `aud`, `exp`, `iss`, `client_id`, and `sub` results can affect `OAuth2AuthenticatedPrincipal` and `SCOPE_` authorities.
- Build your own **decorator** to validate the audience and required metadata before returning a principal; do not assume `active:true` means authorization to access every API.
- Protect RS introspection credentials, trusted AS URLs, TLS, and token data from logs/traces.
- Distinguish an inactive/wrong-audience token from **AS timeout/caller 401/5xx/schema errors**; implement **fail closed** and testable error-handling policies.
- Weigh timeout, retry, rate limit, caching, revocation lag, multi-tenant/multi-issuer policies, and JWT/mTLS/DPoP.
- Test **the introspector layer directly** with a delegate stub, **HTTP integration directly** with an AS stub, and distinguish them from Spring Security Test `opaqueToken()`, which only tests policy.

> **Version note:** The class name `SpringOpaqueTokenIntrospector`, how instances are constructed, and builder/HTTP-client hooks **depend on the Spring Security version**. Some older Spring Security lines mainly introduce `NimbusOpaqueTokenIntrospector`, while newer lines have an implementation based on Spring's HTTP infrastructure. This lesson presents sample APIs to learn the design; **check the actual Javadoc and dependencies** before copying code into production. Do not assume that every Spring Boot 3.x/Spring Security 6.x release provides the same class, constructor, or builder. All URIs/tokens/secrets below are **mock values**.

## 1. Putting SpringOpaqueTokenIntrospector in the right place

In OAuth 2.0, the **Resource Server** is the API that receives access tokens to protect resources. The **Authorization Server** decides which Client a token was issued to, its active/revoked state, expiration, scope, audience, and other constraints.

An **opaque access token** can be an unpredictable random string:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

The opaque string itself **does not provide the RS with a trusted self-contained set of claims** to decode locally and decide permissions. The RS typically sends the token to the AS per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) to receive its state and metadata.

In Spring Security, the **`OpaqueTokenIntrospector`** interface represents the job: **accept a token string, verify it through a trusted source, and return a verified principal or report an error**. `SpringOpaqueTokenIntrospector` is an implementation serving the introspection call flow.

### 1.1. Responsibility boundaries

| Component | Responsibility | Should not be misassigned |
|---|---|---|
| **Client** | Requests a token and sends it to the API per Bearer usage. | Must not self-declare a token active via a custom HTTP header. |
| **AS** | Issues tokens, stores state, returns introspection metadata, revokes. | Does not directly control individual domain objects without a contract. |
| **SpringOpaqueTokenIntrospector** | Calls the configured AS endpoint and interprets the introspection response via the library contract. | Does not know all business policies of every endpoint. |
| **OpaqueTokenAuthenticationProvider** | Uses the introspector to complete authentication for the request. | Must not ignore token or AS errors. |
| **SecurityFilterChain / AuthorizationFilter** | Checks requests/authorities by route. | Does not replace object-level authorization. |
| **Domain service** | Checks user, client/workload, tenant, object, and business state. | Must not use the raw Bearer string as data authorization. |

**Key takeaway:** `SpringOpaqueTokenIntrospector` answers the question *is the token confirmed by the AS according to the contract?*; the application must still determine *is that token intended for this API and does it have sufficient permissions for the operation being called?*

### 1.2. Flow diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant I as SpringOpaqueTokenIntrospector
    participant AS as Authorization Server
    participant DB as Token State Store
    participant S as Order Service

    C->>RS: GET /api/orders/123 + Bearer opaque token
    RS->>I: introspect(rawToken)
    I->>AS: POST /introspect + token + RS credentials
    AS->>DB: Lookup token, expiry, revocation, grant
    DB-->>AS: State và metadata
    AS-->>I: active, scope, aud, exp... theo caller
    I-->>RS: OAuth2AuthenticatedPrincipal hoặc exception
    RS->>RS: Validate audience, scope, sender constraint nếu có
    RS->>S: Kiểm tra object/tenant và nghiệp vụ
    S-->>RS: Data được phép
    RS-->>C: 200 hoặc lỗi có kiểm soát
~~~

More precisely, the audience check can be performed **inside a decorator wrapping the introspector** before the principal reaches the authentication provider. The steps do not have to reside in the exact layer illustrated, but **must not be skipped**.

## 2. Introspection in RFC 7662: what does the AS return?

RFC 7662 defines a protocol for an authorized component to ask the AS about the state of a token.

### 2.1. Typical request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

- `token` is a **required** parameter of the introspection request.
- `token_type_hint` is an **optional** hint and does not replace the requirement for the AS to verify the token type.
- The AS must authenticate/authorize the **introspection caller** per contract. Basic is a common method, not the only one.
- `introspection-uri` is the actual endpoint provided by the AS; the RFC **does not mandate the path** `/oauth2/introspect`.
- Do not put the token in the query URL or log the request form/headers into debug/tracing.

### 2.2. Active response

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "iat": 1893492000,
  "token_type": "Bearer"
}
~~~

Unix timestamps are for illustration only; do not use them as real times for a test that runs later.

- **`active`** is a **required Boolean** field.
- **`scope`** per RFC 7662 is a string of space-delimited scopes when returned.
- **`aud`** is the audience (a string or list depending on the valid profile/serializer).
- **`exp`**, **`iat`**, **`nbf`**, if present, are time metadata per contract.
- **`sub`** may represent the user/subject; **`client_id`** identifies the OAuth Client.
- Some fields are **optional**, and the AS may restrict metadata per introspection caller.

**An active response does not prove the audience of a specific API** if the RS does not check the corresponding metadata or lacks an equivalent trusted AS–RS binding.

### 2.3. Inactive response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The AS may return `active:false` when the token does not exist, has expired, has been revoked, or the caller is not permitted to know about that token. **HTTP 200 means the HTTP introspection request succeeded, not that the token is active.**

### 2.4. Distinguishing three states from the RS perspective

| RS state | Evidence | Action |
|---|---|---|
| **ACTIVE per AS** | Valid response, `active === true`. | Further evaluate audience, scope, time, sender binding, and object authorization. |
| **INACTIVE per AS** | Valid response, `active === false`. | Reject the token, typically 401 invalid_token. |
| **UNVERIFIABLE** | Timeout, caller 401, 429/5xx, TLS failure, malformed JSON/schema mismatch. | Do not infer active/inactive on your own; use a valid cache entry if policy allows, otherwise fail closed. |

**Do not treat every introspector exception as evidence that the token was revoked by the AS.** Some exceptions reflect **dependency/infrastructure failures** that require different monitoring and HTTP handling.

## 3. Distinguishing the interface and implementations in Spring Security

### 3.1. `OpaqueTokenIntrospector`

A conceptual view of the contract:

~~~java
// PSEUDOCODE CONTRACT, không khai báo thay interface trong framework
interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

An implementation will:

1. Receive the raw token extracted by Spring Security from the Bearer request.
2. Verify the token using the AS or an equivalent trusted mechanism.
3. When the token is valid, build an `OAuth2AuthenticatedPrincipal` with attributes and granted authorities.
4. If the token is invalid or the AS cannot verify it, **do not return an authorized principal**.

The strength of the interface is that the application can **decorate** the default implementation to enforce audience, issuer/profile, and authority mapping per contract.

### 3.2. `SpringOpaqueTokenIntrospector`

This class is an implementation **for calling introspection via Spring-managed HTTP mechanisms** in the versions that provide it. In design, its core responsibilities are:

- Build an HTTP request to the configured URI.
- Authenticate the RS caller using a supported method.
- Send the token per RFC 7662.
- Process the response and the `active` state.
- Build the principal/attributes/authorities, or report an error to the authentication provider.

The API names used to construct the object, select the HTTP client, and handle errors **must be checked against your Spring Security version**. Do not assume the class always exists, that every builder supports all auth methods, or that it provides production-ready caching out of the box.

### 3.3. `NimbusOpaqueTokenIntrospector`

Spring Security also has an implementation named **`NimbusOpaqueTokenIntrospector`**, which commonly appears in documentation/examples across different version lines. It also serves RFC 7662 through the shared interface.

| Aspect | SpringOpaqueTokenIntrospector | NimbusOpaqueTokenIntrospector |
|---|---|---|
| Goal | Verify opaque tokens via introspection. | Also verifies opaque tokens via introspection. |
| Abstraction | `OpaqueTokenIntrospector`. | `OpaqueTokenIntrospector`. |
| HTTP integration | Version-line dependent; oriented toward Spring's HTTP client/infrastructure in newer implementations. | Has a different API/HTTP stack depending on version. |
| Enforcing AS contract | Must have an appropriate endpoint and caller authentication. | Same. |
| Business audience/scope | **Must not be assumed** to satisfy application-specific policies on its own. | Same. |
| Cache, failover, sender binding | Must be verified/configured per version & profile. | Same. |
| Which class to choose? | When the current dependency supports it and HTTP extensibility fits. | When the version/contract requires this implementation. |

**Do not choose just because the name `Spring` sounds “more official”**. Choose based on the actual support matrix, security patches, HTTP timeout/TLS, tests, and version-specific documentation. In sections with concrete class examples, API details are **version-aware** and must be verified in the project.

### 3.4. Different from `JwtDecoder`

A JWT Resource Server can verify signatures/issuer/claims locally. Opaque token introspection typically requires an **online** AS on cache misses. Both approaches must still check audience/scope and data permissions.

**Do not look at the token's shape to guess the mode.** An opaque token can contain dots; a JWT string can be chosen by the AS to be introspected per contract. The RS configuration and token contract determine the validator.

## 4. Starting a Spring Boot project

A **Servlet / Spring MVC** application can use the Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Testing:

~~~xml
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
~~~

**Use the Spring Boot BOM/parent to manage dependency versions**. Do not mix a newer Spring Security JAR containing `SpringOpaqueTokenIntrospector` into an incompatible older dependency set just to make an example compile.

### 4.1. Basic properties configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: orders-api
~~~

The main values:

| Property | Function | Mistakes to avoid |
|---|---|---|
| `introspection-uri` | AS endpoint that verifies tokens. | Using the issuer root, token endpoint, or a Client-supplied URL. |
| `client-id` | Identifies the **RS introspection caller**. | Confusing it with `shopping-web`'s `client_id`. |
| `client-secret` | The RS's own credential when the AS uses secret-based auth. | Hardcoding in Git/logs or sending it to an untrusted AS. |
| `security.expected-audience` | Application **custom property**, not a Boot standard. | Assuming Spring enforces the audience automatically just because the field exists. |

**`security.expected-audience` does not automatically activate validation**; code is needed in a decorator or equivalent authorization policy. It is an example of a custom-defined property, not default auto-configuration.

### 4.2. Introspection URI is not the issuer URI

~~~text
Issuer:              https://auth.example.test
Authorization:       https://auth.example.test/oauth2/authorize
Token endpoint:      https://auth.example.test/oauth2/token
Introspection:       https://auth.example.test/oauth2/introspect
Revocation:          https://auth.example.test/oauth2/revoke
JWKS endpoint:       https://auth.example.test/oauth2/jwks
~~~

The paths are illustrative only. **RFC 7662 does not impose a path**. In production, obtain it from the AS contract or trusted metadata (e.g., [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) when provided by the AS), rather than concatenating strings yourself.

### 4.3. Protecting the RS secret

- Retrieve the secret from a **secret manager** or runtime injection with explicit permissions.
- Do not commit real secrets into `application.yml` or CI artifacts.
- Do not print secret values in startup logs, Actuator `/env`, exceptions, or tracing.
- Use TLS, hostname verification, and an endpoint allowlist.
- Rotate the secret independently of access tokens and OAuth Client secrets.
- When the AS returns HTTP 401 due to wrong RS credentials, fix the credentials/deployment rather than forcing all users into endless token refreshes.

### 4.4. Servlet and Reactive do not share APIs

| Servlet / Spring MVC | Reactive / WebFlux |
|---|---|
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Blocking HTTP client per implementation | Reactor/async HTTP client per implementation |
| `@RestController` + Servlet filter chain | WebFilter/Reactive context |

The upcoming code exercises use the **Servlet stack**. If the project uses WebFlux, do not copy a blocking introspector class and block the event loop; choose the corresponding API.

## 5. Enabling Opaque Token Resource Server in SecurityFilterChain

Common Servlet DSL example:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())  // Chỉ API không dựa credential cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**In a specific Spring Security version**, the processing path extracts the Bearer token from the request, calls the configured `OpaqueTokenIntrospector`, and builds the Authentication. When the application provides a custom introspector bean, explicit wiring may be required depending on configuration/version.

### 5.1. Scope to GrantedAuthority

Introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

In a typical configuration, scopes are mapped to:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

That is why `hasAuthority("SCOPE_orders:read")` uses the **authority**, not the raw scope string.

**`SCOPE_` does not automatically equal `ROLE_`**. `hasRole("ADMIN")` typically follows the `ROLE_ADMIN` convention; it does not infer that `orders:read` is admin.

### 5.2. Matchers and routes are part of the policy

- Place specific rules before broad rules so you do not accidentally loosen the order-cancellation path.
- Test trailing slashes, path encoding, methods, and actual routes.
- Do not assume a new controller is properly protected merely because an introspection URI is configured.
- When there are multiple `SecurityFilterChain` beans, verify `securityMatcher`/`@Order` and fallbacks.
- CORS does not replace token validation.
- Disabling CSRF is only reasonable when the API does not rely on credentials automatically sent by the browser; BFF/cookie-based apps must be evaluated separately.

### 5.3. Responsibilities of the service layer

A user with `SCOPE_orders:read` still **must not be allowed to view every order**:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderDto get(@PathVariable String orderId,
                 Authentication authentication) {
        return service.findVisibleTo(orderId, authentication);
    }
}
~~~

`OrderQueryService.findVisibleTo` must check the subject, tenant, and object permissions according to business policy. The domain types/services in the example must be defined in the project.

**A principal returned by introspection does not mean all underlying data may be returned to that principal**.

## 6. Creating SpringOpaqueTokenIntrospector in code: contract and version notes

Some Spring Security versions provide a convenient builder/factory for `SpringOpaqueTokenIntrospector`. Mental model:

~~~java
// Ví dụ phiên bản có API builder tương ứng.
// Kiểm tra Spring Security Javadoc của dependency thực tế trước khi build.
OpaqueTokenIntrospector delegate =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(introspectionUri)
        .clientId(rsClientId)
        .clientSecret(rsClientSecret)
        .build();
~~~

This snippet focuses on illustrating **how to isolate the URI/RS credentials into an introspection delegate**. In some versions, how the class is instantiated, builder methods, or HTTP client types may differ; **do not treat this as unconditionally compatible source for every Boot 3.x version**.

### 6.1. When you need to customize the HTTP client

A production application needs:

- **Bounded** connect/read/request timeouts.
- Bounded pool/connection concurrency.
- TLS certificate-chain and hostname verification.
- A policy that does not automatically follow **cross-host redirects** carrying credentials.
- Egress allowlisting to the trusted AS when feasible.
- Header/body redaction, without writing raw tokens into traces.
- A retry budget, circuit breaker, and distinguishing an AS outage from an inactive token.

Because APIs for configuring `RestClient`/`RestOperations`/`WebClient` differ across Spring Security versions, **check the specific HTTP hooks** before implementing. Do not assume every builder has `restClient(...)` or built-in caching/retries.

### 6.2. Structural example for a custom HTTP client (pseudocode)

~~~text
uri = readTrustedConfig("introspection-uri")
rsAuth = secretManager.get("orders-rs-introspection")
httpClient = createHttpClient(
    connectTimeout = bounded,
    responseTimeout = bounded,
    TLS = verifyHostnameAndChain,
    redirects = rejectUnexpectedCrossHost,
    maxConnections = bounded
)
introspector = createSpringOpaqueIntrospector(
    introspectionUri = uri,
    rsCredentials = rsAuth,
    httpClient = httpClient
)
~~~

**This is pseudocode**, not standard Java/Spring API syntax. The wrapper layer will be wired with the implementation matching the actual dependencies. Separating the design from the constructor helps avoid hardcoding API names that do not exist in the version in use.

### 6.3. When are properties alone enough?

When the AS uses RFC 7662 introspection, caller authentication is compatible with auto-configuration, and the application does not need complex customization of responses/timeouts/caching, you can **just configure properties + SecurityFilterChain**.

## 7. Decorator checking audience after introspection

This is the most important example when extending `SpringOpaqueTokenIntrospector`: **right endpoint, `active=true`, but wrong Resource Server** must still be rejected.

### 7.1. Attack scenario

Suppose we have:

- **AS** issues tokens for multiple resources: `orders-api` and `payments-api`.
- The current **RS** is `orders-api`.
- For Token P, the AS returns introspection `active:true`, `aud=["payments-api"]`, `scope="orders:read"`.

If the RS only applies `hasAuthority("SCOPE_orders:read")` without checking the audience, **Token P can pass the route filter at orders-api**. This is an example of **cross-resource token substitution**.

### 7.2. Implementation-independent Java decorator pattern

One way is to **keep `SpringOpaqueTokenIntrospector` as the delegate** and put custom policy into an adapter class:

~~~java
package example.orders.security;

import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                        String expectedAudience) {
        if (delegate == null || expectedAudience == null
                || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Introspection policy is missing");
        }
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object audience = principal.getAttribute("aud");

        boolean matchingString = expectedAudience.equals(audience);
        boolean matchingCollection = audience instanceof Collection<?>
                && ((Collection<?>) audience).contains(expectedAudience);

        if (!matchingString && !matchingCollection) {
            throw new BadOpaqueTokenException("Token audience is not accepted");
        }
        return principal;
    }
}
~~~

**Step-by-step explanation:**

1. **`delegate.introspect(token)`** calls the AS/trusted source. If the token is inactive or the AS fails, the exception is propagated: **do not catch and return a principal**.
2. Only after the delegate has provided a principal does the code read the `aud` attribute.
3. `expectedAudience` comes from **internal RS configuration**, not sent by the Client.
4. **Exact String equality or Collection membership** blocks look-alike values such as `orders-api-staging` or `orders-api-admin`.
5. Missing `aud` or wrong type → **reject** per the contract requiring an audience.
6. The exception contains a generic reason, **not the raw token**, Client secret, or sensitive subject.

**Note:** Whether the AS returns `aud` as a String, List, or another type depends on the library/AS claim normalization. Test against real responses and **reject out-of-contract data types**. If the app only allows a single audience, you can normalize the list to an explicit `List<String>` type before checking.

### 7.3. Wiring with SpringOpaqueTokenIntrospector

Example structural code, applicable when the current version provides the builder described in Section 6:

~~~java
// Đây là phương án lắp ghép theo version có SpringOpaqueTokenIntrospector
// và builder withIntrospectionUri; xem Javadoc version thực tế.
@Bean
OpaqueTokenIntrospector tokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${security.expected-audience}")
        String audience) {

    OpaqueTokenIntrospector delegate =
        SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

    return new AudienceCheckingIntrospector(delegate, audience);
}
~~~

In a real Java file, you need imports for the Spring annotations/bean and the introspector class, as well as checking that the builder exists in your version. **If the Spring Security version in use does not yet have `SpringOpaqueTokenIntrospector`**, you can use another `OpaqueTokenIntrospector` implementation supported by the framework, such as `NimbusOpaqueTokenIntrospector`, and **keep the audience-checking decorator unchanged**.

### 7.4. Wiring explicitly into SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector tokenIntrospector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(tokenIntrospector)));

    return http.build();
}
~~~

This is an **alternative variant** for the `apiSecurity` bean in Section 5, **not an additional filter chain with overlapping routes**. When bringing it into a real project, merge stateless/CSRF/CORS/matchers according to your chosen policy. If there are multiple beans of type `OpaqueTokenIntrospector`, specify the exact intended bean so Spring does not inject the wrong one.

### 7.5. What if the AS does not return an audience?

RFC 7662 treats `aud` as optional. The RS has three options:

1. **Require the AS to add `aud`** to the introspection response per contract.
2. Use an **equivalent** trusted RS/issuer/token namespace binding mechanism with an explicit, tested policy.
3. If there is no audience evidence or replacement mechanism, **deny**.

**Never write:** `if (aud == null) return principal;`. That is a **fail open bug for the audience policy**.

### 7.6. Multi-audience: having permission does not mean it should be issued

For example `aud=["orders-api","inventory-api"]`: `orders-api` may accept it at the audience step, but a leaked token will have **more targets** where it can be presented. Scope, object policy, issuer, and sender constraints must still be enforced independently at each RS. The AS should avoid issuing multi-audience tokens unless truly necessary.

## 8. Checking issuer, expiration, token type, and trust metadata

Audience is a necessary condition, not the entire policy. When a custom introspector returns a principal, inspect metadata fields **according to the AS contract and verified data**, not from a self-crafted HTTP header.

### 8.1. Issuer

An RS may trust a single production AS:

~~~text
Trusted AS:
    issuer = https://auth.example.test
    introspection URI = https://auth.example.test/oauth2/introspect
~~~

If the AS returns `iss` in the response, you can check for an **exact match** against the trusted issuer. However, **RFC 7662 does not require `iss`**, so the validation policy must be based on the contract:

- Single AS: the pre-configured HTTPS introspection endpoint is a trust boundary, which does not automatically mean every token returned by that AS is meant for the API.
- Multiple ASes: choose the right AS based on a **verified** registry/tenant context, avoiding checking a token from AS A with AS B's credentials.
- Do not build the introspection URI from an `iss` “read” from the opaque token string or from a Client-declared `X-Issuer`.

### 8.2. Expiration and timestamps

A response contains:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893492600,
  "iat": 1893492000
}
~~~

**`exp`** is the expiration time as a Unix timestamp. The AS is responsible for returning an accurate `active` state; if caching is used, the RS must ensure it does not continue accepting the token after `exp`.

~~~text
remainingSeconds = max(0, exp - trustedCurrentUnixSeconds)
cacheTtlSeconds = min(configuredMaxPositiveTtl, remainingSeconds)
~~~

If the AS does not return `exp`, `active:true` must not be cached indefinitely; a finite TTL per contract is required. `iat` only indicates the issuance time and **does not replace `exp` or `active`**.

### 8.3. Token type and grant

Do not treat a refresh token, authorization code, or other token as an access token merely because AS introspection returns some metadata. The AS–RS contract must restrict the token types accepted by the endpoint:

- The AS distinguishes token types and caller permissions.
- The RS checks `token_type`/profile or binding mechanisms when required by the AS.
- `token_type_hint` is a lookup parameter, **not proof** that the token is an access token.
- If the AS returns insufficient token-type information for the policy, **do not relax permissions on your own**.

### 8.4. Sender-constrained tokens

If the AS issues tokens bound to **mTLS** or **DPoP**, the RS must verify the sender proof according to the profile:

- mTLS: the Client certificate is verified by the TLS stack and the token is bound to the corresponding thumbprint.
- DPoP: the proof has a valid signature, matches the public key binding, and checks `htm`, `htu`, `ath`, `iat`, and `jti` replay detection/nonce when needed.
- Do not infer a valid proof merely because the introspection response contains `cnf`.
- Do not downgrade to plain Bearer when the proof is missing or invalid.

**`SpringOpaqueTokenIntrospector` is only the part that reads verification metadata**; proof validation requirements at the RS/gateway must be implemented using the appropriate feature/profile. Do not assume `cnf` in the response proves the Client holds the key.

## 9. Authority mapping: turning scopes into Spring Security authorities

In a typical configuration, scopes from the AS:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

can be converted into:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

That is the source for the rule:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

### 9.1. Common mapping mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing `hasAuthority("orders:read")` when the authority is `SCOPE_orders:read`. | 403 even with a valid token. | Keep the prefix or mapper consistent. |
| Using `hasRole("orders:read")`. | The framework looks for a different role convention. | Use the appropriate `hasAuthority`. |
| Using `scope.contains("read")`. | Falsely matches `payments:read` or `orders:read:any`. | Split scopes properly per RFC and exact-match. |
| Granting read permission by default when scope is missing. | Privilege escalation if the AS hides/omits metadata. | Do not grant authorities without evidence. |
| Converting `client_id` directly into `ROLE_ADMIN`. | Privilege escalation by Client. | Map with explicit policy and allowlist. |
| Assuming `orders:write` always implies `orders:read`. | May open permissions beyond the AS grant. | Only implement hierarchy when specified by the contract. |

### 9.2. Custom mapper when the AS returns custom claims

An AS may provide internal role metadata in addition to scopes. **Do not assume every custom claim is trustworthy for use as an authority**. You must:

1. Confirm the claim comes from a trusted AS endpoint.
2. Define a fixed data type/schema.
3. Restrict the list of allowed roles/authorities instead of accepting arbitrary strings and prepending `ROLE_`.
4. Map based on Client, issuer, audience, tenant, and token type if needed.
5. Test missing/unknown/duplicate/malformed values.
6. Audit changes to the mapping policy; do not log raw tokens.

### 9.3. Principals from user-grant and client-credentials grants

| Context | Subject/identity | Domain permissions to check |
|---|---|---|
| User-delegated authorization code | Usually has a user subject along with the OAuth Client. | User permissions, consent, tenant, and object. |
| Client credentials | May be a service/workload identity. | Service account, resource ownership, least privilege. |
| Token exchange | Subject/actor may differ depending on the profile. | Delegation chain, downstream audience, and policy. |

Do not assume `authentication.getName()` is always the user ID in the database, as it may be constructed by the introspector according to the contract and grant. **Map subject/tenant explicitly** in the domain layer.

## 10. Token verification errors and dependency errors must be distinguished

`OpaqueTokenIntrospector` can end with a principal or an exception. Rather than looking only at the exception class, the RS needs to **determine what evidence the AS actually provided**.

### 10.1. State classification

| Situation | Evidence | Appropriate outcome |
|---|---|---|
| No Bearer on a protected endpoint | Missing token. | **401** with Bearer challenge. |
| AS returns valid `active:false` | Inactive token. | **401 invalid_token**. |
| AS returns `active=true` but wrong audience. | Token is not intended for this RS. | Typically **401 invalid_token**. |
| Token is active and audience matches, but lacks route scope. | Insufficient permissions. | **403 insufficient_scope**. |
| Token has sufficient scope, object belongs to another tenant. | Insufficient business permissions. | **403/404** per policy. |
| AS returns HTTP 401 due to invalid RS caller credentials. | RS was not authenticated by the AS. | **Unverifiable**; fail closed, possibly HTTP 503. |
| AS returns HTTP 429/500/503. | AS error or rate-limited. | Do not assume inactive; fail closed if no valid cached entry exists. |
| DNS/TLS/timeout reaching the AS. | Source cannot be verified. | Fail closed; handle as dependency failure. |
| AS returns out-of-contract JSON. | No trustworthy verification data. | Fail closed, alert on schema issue. |
| Verified cache entry exists within TTL/matching context. | Temporary evidence per policy. | Re-evaluate audience/scope/exp/permissions before allowing. |

### 10.2. HTTP 401 from AS differs from HTTP 401 from RS

Suppose RS `orders-rs` sends rotated-out credentials:

~~~text
RS -> AS:
    POST /oauth2/introspect
    Authorization: Basic <STALE_RS_CREDENTIAL>

AS -> RS:
    401 Unauthorized
~~~

This does not prove the user's token was revoked. It only proves **the RS caller was not accepted**. If the RS returns `401 invalid_token` to all Clients, Clients may trigger a **refresh/relogin storm**, while existing tokens are still active.

**Do not write `catch (Exception e) { throw new BadOpaqueTokenException(...); }`** and erase all distinctions. Ensuring fail closed must go hand in hand with **identifying the true cause**.

### 10.3. HTTP error handling in Spring Security is version-sensitive

The framework has entry points and handlers for Bearer authentication/authorization errors. When introspection hits an infrastructure error, some implementations may route the exception to the authentication failure branch by default.

If the product wants **503 Service Unavailable** when the AS fails but **401 invalid_token** when the token is genuinely inactive:

1. Design a **classifier** separating invalid-token vs unavailable.
2. Preserve the classification across the HTTP client, introspector, and authentication layer.
3. Customize the entry point/filter/exception handling in the right place for your **specific Spring Security version**.
4. Test AS HTTP 401/429/5xx, TLS errors, malformed responses, and timeouts.
5. Do not open endpoints on error.
6. Avoid leaking internal AS/RS credentials via the response body.

**There is no fixed 503 body mandated by RFC 7662**. The JSON below is only an illustrative API convention:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

When scope is missing:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

When the token is inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

### 10.4. JSON schema and type validation

These responses are **not trustworthy** to allow access:

~~~json
{"active": "true", "scope": "orders:read", "aud": ["orders-api"]}
~~~

~~~json
{"scope": "orders:read", "aud": ["orders-api"]}
~~~

~~~json
{"active": null, "scope": "orders:read"}
~~~

**Do not coerce `"true"` to `true`, and do not default to active when the field is missing.** If the current library has parsing behavior that does not match the security contract, reject or validate in the appropriate protective layer and test it in practice.

## 11. Ensuring the AS endpoint and credentials are not abused

Because the introspector sends raw tokens and RS credentials to the AS, **the URL configuration is also a security asset**.

### 11.1. The URI must come from a trusted source

Do not use:

~~~text
introspectionUri = request.headers["X-Introspection-URI"]
introspectionUri = request.query["as_url"]
introspectionUri = parseHostFromOpaqueToken(rawToken)
~~~

An attacker could point to their own HTTPS endpoint so the RS itself exfiltrates raw Bearer tokens and introspection credentials. This is an **SSRF/credential exfiltration** risk.

Use a fixed/configured URI or an approved trusted registry. With multiple issuers/tenants, select only from an allowlist after verifying tenant context, never from an arbitrary URL in the request.

### 11.2. TLS and redirects

- HTTPS, verifying certificate chain/hostname and CA.
- Do not disable TLS verification just because the AS is on an internal network.
- Block or strictly handle cross-host redirects when requests carry Basic credentials and raw tokens.
- Restrict network egress from the RS to the trusted AS/endpoint when feasible.
- Do not embed `user:password@host` or tokens in URIs/queries.
- Verify that proxies/service meshes do not log Basic/Bearer headers and form token bodies.
- Do not fall back to `http://` if TLS fails.

### 11.3. RS credential differs from Client secret

| Secret | Used by | If leaked |
|---|---|---|
| Client access token | Client calling RS. | Bearer replay possible at the matching audience. |
| Client refresh token | Client calling AS token endpoint. | Can obtain new access tokens. |
| OAuth confidential Client secret | Client authenticating to AS to request tokens. | Can impersonate the Client to request tokens within its permissions. |
| **RS introspection credential** | RS authenticating to AS introspection endpoint. | Can abuse token state/metadata lookups within caller permissions. |
| mTLS/DPoP private key | Sender proving possession. | Weakens token binding if the key is leaked. |

**Rotating the RS introspection secret does not automatically revoke Client access tokens**. If an incident exposes multiple credential types at once, evaluate/revoke/rotate **each asset independently**.

### 11.4. Introspection caller authorization

The AS should restrict `orders-rs` to introspecting only the tokens/audiences/metadata that `orders-api` needs, rather than allowing every RS to read every subject/tenant in the system. In addition:

- Rate limit introspection per caller.
- Audit query counts/types and caller errors.
- Do not expose raw tokens in audit logs.
- Separate staging/prod and tenant permissions.
- Have a procedure to rotate/revoke credentials if an RS is compromised.

## 12. Performance and timeouts of SpringOpaqueTokenIntrospector

Opaque-token introspection turns the AS into a **direct dependency** on the API processing path during cache misses. If every request requires an HTTP round-trip to the AS, latency and AS load can scale with RS traffic.

### 12.1. Latency model

~~~text
T_total_request ≈
    T_gateway
  + T_extract_bearer
  + T_introspection_or_cache
  + T_route_authorization
  + T_object_authorization
  + T_business_and_database
~~~

For example, if `orders-api` processes business logic in an average of 8 ms while AS introspection takes 35 ms on a cache miss, the verification step can dominate total latency. Numbers are illustrative only; measure p50/p95/p99 by **region, RS instance, cache status, and AS error class**.

### 12.2. Timeouts to configure

| Timeout / limit | Objective |
|---|---|
| **Connect timeout** | Avoid hanging for long when the AS/DNS/network cannot connect. |
| **Read/response timeout** | Avoid waiting indefinitely for an AS response after connecting. |
| **Overall request deadline** | Prevent introspection from consuming the entire API request budget. |
| **Connection-pool acquisition timeout** | Avoid unbounded queuing when many requests need the AS concurrently. |
| **Max concurrent introspections** | Bound concurrent requests to protect threads and the AS. |
| **Circuit-breaker open duration** | Stop adding load to the AS while it is failing, without granting access lacking evidence. |

**Do not assume** `SpringOpaqueTokenIntrospector` uses safe timeouts in every version. Verify the actual HTTP client attached to the builder/constructor in use, and test connect/read timeouts.

### 12.3. Retries and overload

A slow AS or one returning 429/5xx can cause many RS instances to retry simultaneously, creating a **retry storm**. Better approach:

- **Bounded** retries with **backoff/jitter** for errors classified as transient.
- Respect the overall **deadline** and avoid retrying when the original request's budget is exhausted.
- Do not retry `active:false` as if it were a network error.
- Do not redirect to another introspection URI suggested by the Client.
- Consider **single-flight/coalescing** for the same token/context when many identical requests arrive together.
- Measure AS concurrency, 429/5xx rates, retry counts, and p99 latency.

### 12.4. Circuit breaker must not turn into fail open

~~~mermaid
flowchart TD
    A["Opaque access token được trình"] --> B{"Cache có metadata tin cậy còn hạn?"}
    B -->|"Có"| C["Kiểm tra issuer/audience/scope/exp hiện tại"]
    B -->|"Không"| D{"Circuit AS cho phép gọi?"}
    D -->|"Không"| X["Fail closed / dependency unavailable"]
    D -->|"Có"| E["SpringOpaqueTokenIntrospector gọi AS"]
    E --> F{"Kết quả AS tin cậy?"}
    F -->|"active=true"| C
    F -->|"active=false"| I["401 invalid_token"]
    F -->|"timeout/5xx/401 caller/schema lỗi"| X
    C --> G{"Route + object policy đạt?"}
    G -->|"Có"| H["Cho phép request"]
    G -->|"Không"| J["401/403/404 theo nguyên nhân"]
~~~

Seriously flawed code:

~~~java
// ANTIPATTERN: tuyệt đối không làm
try {
    return delegate.introspect(token);
} catch (Exception ignored) {
    return createFakePrincipalWithAllScopes();
}
~~~

Even if the AS is down, **without evidence, do not grant permissions**. With a verified cache entry still within TTL, the RS must still evaluate policy and expiration at the time of use.

## 13. Caching introspection and revocation lag

### 13.1. Caching has trade-offs

- **No cache:** RS generally sees fresher token state, but increases AS dependency and latency.
- **Positive cache:** reduces AS load, but a revoked token may continue to be accepted until its TTL expires.
- **Negative cache:** reduces token-guessing load, but may delay newly issued tokens if there is AS replica lag or synchronization delay.
- **Distributed cache:** shares results across instances, but increases risks around cache keys/context, stale data, and cache access control.

**Do not assume** `SpringOpaqueTokenIntrospector` always includes built-in caching. Caching should be verified in the implementation and explicitly designed in a decorator/gateway if needed.

### 13.2. Positive TTL must be capped by `exp`

If introspection returns `exp`:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(approvedMaxTTL, remainingLifetime)
~~~

When `exp` is not returned by the AS, there must be a finite TTL per the security contract, accepting the revocation risk. Do not let `active:true` results live forever or extend past expiry.

### 13.3. Distinguish metadata cache from authorization-decision cache

**Metadata cache:** stores introspection responses `active`, `aud`, `scope`, `exp` for a finite interval.

**Authorization-decision cache:** stores results like “user-42 is allowed to read order-123” under the current policy. The latter must be bound to:

- Subject/Client/workload identity.
- Action and object ID.
- Tenant boundary.
- Policy version.
- Object ownership/state version when applicable.
- Expiration and revocation/entitlement changes.

Do not reuse a cached `allow` decision from an old policy merely because the token is still active.

### 13.4. Cache keys must protect credentials and context

A conceptual key:

~~~text
namespace = (
    trustedIssuerId,
    resourceServerCallerIdentity,
    tenantContext,
    tokenTypePolicy,
    introspectionPolicyVersion
)

cacheKey = HMAC_SHA256(cacheSecret, encode(namespace, rawToken))
~~~

Do not store raw tokens in observable cache keys/logs/metrics. `encode` must be **unambiguous** to limit collisions and cross-namespace reuse. The HMAC secret must be protected and managed for rotation.

**Specifically:** the AS may return different metadata depending on the introspection caller. Results issued to `orders-rs` do not automatically apply to `payments-rs`. A global cache keyed solely by token string **without caller context** can break audience and data boundaries.

### 13.5. Revocation timeline

Suppose positive cache TTL is 30 seconds:

~~~text
10:00:00  orders-rs introspect Token A; AS active=true; RS cache 30s.
10:00:05  AS revoke Token A.
10:00:18  RS vẫn có thể xem metadata active cũ.
10:00:30  Cache hết hạn; RS hỏi AS; AS trả active=false.
~~~

In this simple model, cache-induced revocation lag can be nearly **25 seconds** after AS revocation. Actual SLOs are also affected by AS caches, DB replication, queue invalidation, multiple regions, and in-flight requests.

**Measure end-to-end revocation propagation**, rather than just taking the TTL and claiming instant revocation.

### 13.6. Cached principals and expiration

A decorator caching `OAuth2AuthenticatedPrincipal` must store and re-evaluate expiration/metadata. A `principal` constructed in the past **does not prove the token remains active** after TTL/`exp` has elapsed. Returning a stale principal regardless of time can defeat the entire purpose of introspection.

## 14. Protecting metadata and user data

An introspection response may contain:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
~~~

**The AS may limit metadata per caller** so an RS only sees what it needs. When a custom introspector receives a response, do not print `principal.getAttributes()` into logs, exceptions, or spans.

### 14.1. Why are custom attributes sensitive?

- `sub` can be a user ID.
- `tenant_id` reveals organization/user relationships.
- `client_id` and `scope` reveal registration models and permissions.
- `aud` indicates which APIs are permitted to accept the token.
- `exp` and `iat` can be used to correlate activity.
- Custom data may contain PII if the AS is misimplemented.

**The absence of `access_token` in the response does not mean the response is harmless to log.**

### 14.2. Safe logging and tracing

A safer span example:

~~~text
span.name = "POST /oauth2/introspect"
http.request.method = "POST"
http.route = "/oauth2/introspect"
http.response.status_code = 200
security.introspection.outcome = "active"
security.introspection.duration_bucket = "10-50ms"
security.resource = "orders-api"
~~~

The `security.*` fields are illustrative custom names. Do not record raw tokens, Authorization Basic headers, form bodies, full responses, `principal` objects, or request dumps.

Leak-prone channels:

- Spring/HTTP client DEBUG logs.
- Custom `setAttribute("token", token)` in tracing.
- Exception messages containing form `token=...`.
- Proxy/service mesh access logs.
- Retry diagnostics in request/response interceptors.
- Persistent queues/backups in APM exporters.

### 14.3. Minimal security events

Instead of raw tokens, you can log:

~~~json
{
  "event": "oauth2_introspection_result",
  "rs": "orders-api",
  "outcome": "denied",
  "reason_class": "wrong_audience",
  "dependency": "authorization-server",
  "latency_bucket": "25-100ms",
  "policy_version": "v3"
}
~~~

Do not use raw tokens as metric labels. If you need to correlate a token across multiple systems, use an internal ID or a keyed fingerprint with clear permissions and retention.

## 15. Multi-issuer, multi-tenant, and multiple Resource Servers

### 15.1. Multi-issuer is a trusted-source selection problem

An RS may accept tokens from multiple ASes per contract, but **opaque tokens should not be decoded to extract an issuer**. Do not let the Client send `X-Introspection-URL` for the RS to query at that URL.

Safe model:

1. Valid ASes are pre-registered on the server.
2. Select the AS based on a **verified** tenant/route context, not an arbitrary URL.
3. Each AS has its own introspection URI and caller credentials.
4. Each issuer + RS + tenant combination has its own expected audience/policy.
5. Caches do not share metadata across unauthorized callers/tenants.
6. Test that a token from AS A sent in AS B's context is rejected.
7. Have an audited process for adding/removing ASes and rolling back config.

### 15.2. Same issuer does not mean same audience

One AS may issue tokens for:

~~~text
orders-api    : scope orders:read
payments-api  : scope payments:read / payments:refund
inventory-api : scope inventory:write
~~~

An `active:true` token issued for `inventory-api` must still **not** be accepted by `orders-api`. `SpringOpaqueTokenIntrospector` helps query state; **an RS decorator or policy** enforces audience boundaries.

### 15.3. Gateway and backend

If an API Gateway performs introspection on behalf of the backend, the backend may trust the identity/authorization context from the gateway only when:

- The gateway has verified the token, the **actual backend target** audience, and scope/profile.
- The gateway–backend channel has authentication/integrity protection.
- Client-supplied headers are stripped to prevent spoofing.
- There is no uncontrolled direct-to-backend bypass.
- The backend still enforces object/tenant authorization.

**Do not use `X-Authenticated-User` sent by an Internet Client as a principal**. Spring Security RS at the backend can introspect directly or trust a properly designed identity delegation; there is no shortcut of “trust every header”.

### 15.4. Service-to-service and token exchange

When `orders-api` needs to call `payments-api`, do not forward the same token whose audience is only `orders-api`. The AS can issue a separate token via a valid grant or token exchange ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)), with the right audience, scope, and delegation policy.

## 16. Is SpringOpaqueTokenIntrospector an anti-replay mechanism?

**Not by itself.** Introspection lets the RS check whether a token is active and its metadata; it **does not prove the Client holds a key** merely because a Bearer token was presented.

### 16.1. Bearer replay at the right Resource Server

If a raw token is leaked via logs/traces or a Client device:

~~~text
Token O:
    active=true
    aud=orders-api
    scope=orders:read
    token_type=Bearer

Attacker gửi Token O tới chính orders-api:
    Token có thể được AS introspect active=true.
    Audience và scope có thể đều đúng.
    Request có thể thành công nếu không có sender constraint
    và object authorization cũng cho phép.
~~~

**Audience restriction** prevents Token O from being misused at `payments-api`; it **does not prevent same-audience Bearer replay**.

### 16.2. When are DPoP or mTLS-bound tokens needed?

In high-risk threat models, the AS can issue **sender-constrained tokens**:

- **mTLS-bound:** bound to a certificate thumbprint ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)).
- **DPoP-bound:** bound to a public key, with the Client sending a DPoP proof ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)).

The Resource Server must verify the proof, `ath`, `htm`, `htu`, `jti`, and timestamp/nonce when the profile applies. If the system only switches tokens to DPoP while **`SpringOpaqueTokenIntrospector` returns a principal without the RS verifying the proof**, the sender constraint is not enforced.

### 16.3. Business replay differs from token replay

Even when a request carries a completely valid token and sender proof, an operation like `POST /payments/refund` can be sent **twice** due to retries or repeated user clicks.

You need **idempotency keys, transaction state, and once-only refund logic**, independent of token introspection. Do not assume that having OAuth on an API automatically prevents duplicate payments.

## 17. Testing at the right layer: decorator unit, HTTP integration, and MockMvc policy

Three kinds of tests prove **three different things**:

| Test type | Proves | Does not prove on its own |
|---|---|---|
| **Decorator unit test** | Audience/metadata policy is applied on a mock principal. | Real AS HTTP, TLS, or client authentication. |
| **AS stub integration test** | `SpringOpaqueTokenIntrospector` calls the right endpoint/auth and parses responses and HTTP errors. | That the production AS has valid state/consistency beyond the contract. |
| **MockMvc `opaqueToken()`** | `SecurityFilterChain` route/scope/object authorization with a test Authentication. | Real URI/AS network, caller credentials, or custom introspection. |

### 17.1. Decorator unit tests without network

A test can use a stub `OpaqueTokenIntrospector` returning an `OAuth2AuthenticatedPrincipal` with a controlled `aud`:

~~~java
OpaqueTokenIntrospector delegate = token -> {
    Map<String, Object> claims = Map.of(
        "sub", "user-test",
        "aud", List.of("orders-api"),
        "scope", "orders:read"
    );
    return new DefaultOAuth2AuthenticatedPrincipal(
        claims,
        AuthorityUtils.createAuthorityList("SCOPE_orders:read"));
};

AudienceCheckingIntrospector policy =
    new AudienceCheckingIntrospector(delegate, "orders-api");

OAuth2AuthenticatedPrincipal principal =
    policy.introspect("NOT_A_REAL_ACCESS_TOKEN");
~~~

Imports appropriate to your Spring Security version, `Map`/`List`, `DefaultOAuth2AuthenticatedPrincipal`, and `AuthorityUtils` are needed. `NOT_A_REAL_ACCESS_TOKEN` is a placeholder, not a token with real privileges.

### 17.2. Audience unit test matrix

| `aud` in mock principal | Expected audience | Result |
|---|---|---|
| `"orders-api"` | `orders-api` | Passes audience check. |
| `["orders-api"]` | `orders-api` | Passes audience check. |
| `["orders-api","inventory-api"]` | `orders-api` | Passes audience check if AS policy allows multi-audience. |
| `"payments-api"` | `orders-api` | Rejected. |
| `"orders-api-staging"` | `orders-api` | Rejected; no prefix match. |
| `null` | `orders-api` | Rejected. |
| `123` | `orders-api` | Rejected. |
| `["orders-api "]` | `orders-api` | Rejected unless contract canonicalization permits it. |

**Passing the audience check does not mean the request is fully authorized**. Scope/subject/object policies must still be checked at the appropriate layer.

### 17.3. Integration tests with an AS stub

Use WireMock, MockWebServer, or a local mock HTTP server in the test environment:

1. Configure `introspection-uri` to the trusted stub endpoint.
2. Configure **mock** RS credentials and verify the HTTP authentication method.
3. Send the Bearer request **through the real Resource Server filter chain**.
4. Have the stub return `active:true` with matching audience/scope.
5. Verify the request body contains `token` (without printing raw values).
6. Switch the stub to return `active:false`: the RS rejects it.
7. Set a wrong `aud`: the decorator rejects it.
8. Simulate AS timeout/caller 401/5xx/malformed JSON: fail closed and classify errors.
9. Ensure logs/traces do not contain tokens or credentials.
10. If caching is enabled, assert the HTTP introspection call count and revocation TTL.

### 17.4. Integration test flow diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant Test as Spring Boot Integration Test
    participant RS as Resource Server + Filters
    participant I as SpringOpaqueTokenIntrospector
    participant AS as Stub Authorization Server

    Test->>RS: GET /api/orders/123 + Bearer test_token_A
    RS->>I: introspect(test_token_A)
    I->>AS: POST /introspect + form token + RS auth
    AS-->>I: active=true, aud=orders-api, scope=orders:read
    I-->>RS: principal đã kiểm tra audience
    RS-->>Test: 200 nếu business fixture cho phép

    Test->>RS: GET /api/orders/123 + Bearer test_token_B
    RS->>I: introspect(test_token_B)
    I->>AS: POST /introspect
    AS-->>I: active=true, aud=payments-api
    I-->>RS: audience exception
    RS-->>Test: 401 invalid_token / deny

    Test->>RS: GET /api/orders/123 + Bearer test_token_C
    RS->>I: introspect(test_token_C)
    I->>AS: POST /introspect
    AS-->>I: active=false
    RS-->>Test: 401 invalid_token
~~~

The `exp` value in the stub should come from a **test clock** or a relative offset, rather than a hardcoded timestamp in the past that makes tests flaky.

### 17.5. MockMvc `opaqueToken` helper has its own scope

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

The example only succeeds with 200 if the controller/service fixture also allows `order-123`; if the domain policy denies it, 403/404 may be the right outcome. More importantly, **the test helper may bypass HTTP introspection and the audience decorator**. Do not treat it as proof that `SpringOpaqueTokenIntrospector` called the AS properly.


## 18. Case study: two Resource Servers sharing an Authorization Server

### 18.1. Context

A platform has:

- AS `https://auth.example.test` issuing opaque access tokens.
- `orders-api` using Spring Security, expected audience `orders-api`.
- `payments-api` using Spring Security, expected audience `payments-api`.
- `orders-rs` and `payments-rs` having **separate introspection credentials**.
- Token O has `aud=["orders-api"]`, `scope="orders:read"`.
- Token P has `aud=["payments-api"]`, `scope="payments:read"`.

### 18.2. Correct verification flow

~~~text
shopping-web -> orders-api:
  Authorization: Bearer TokenO

SpringOpaqueTokenIntrospector -> AS:
  POST /introspect + TokenO + orders-rs credential

AS:
  active=true, aud=["orders-api"], scope="orders:read"

AudienceCheckingIntrospector:
  expected=orders-api -> PASS

SecurityFilterChain:
  SCOPE_orders:read -> PASS

OrderService:
  kiểm tra user/tenant có quyền trên order-123 -> PASS/DENY
~~~

When Token O is sent to `payments-api`, **the right AS is still not enough**. `payments-api`'s audience is absent from the metadata, so `payments-api` must reject it even if the AS returns `active=true` for the caller.

### 18.3. Omitting the audience check creates cross-resource substitution

If a token has `active:true`, `scope=orders:read`, but `aud=["payments-api"]`, an `orders-api` relying only on `SCOPE_orders:read` may let it pass the route check. That is an example of **token substitution**: scope does not prove the token was issued for the right resource.

**Fix:** Use a decorator checking `aud` at the proper RS, exact-match it, and never accept `X-Audience` from the Client.

### 18.4. An AS outage must not fabricate a principal

Dangerous code:

~~~java
// ANTIPATTERN
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makeAdministrativePrincipal();
}
~~~

This creates a vulnerability: **the more the AS fails, the weaker access control becomes**. Without valid evidence, fail closed; if the system uses a verified cache, it must still enforce current TTL/expiration/audience.

### 18.5. Token leakage via tracing

A bad custom span:

~~~text
logger.debug("introspection token={}, principal={}", rawToken, principal)
~~~

can leak the **Bearer token**, `sub`, scope, audience, tenant, and permission data. On the same request, HTTP client debug logs may also record `orders-rs`'s Basic credentials.

Fix this with **data minimization**: record outcome, latency, route template, and reason class, without raw tokens, credentials, or introspection responses.

### 18.6. After RS secret rotation

If the AS invalidates an old secret while an RS pod is still using the old credentials, the AS may return HTTP 401 for introspection. Conclude that **RS caller authentication failed**, not that all user tokens were revoked. Fail closed, classify the dependency error, fix the secret version/rollout, and curb Client refresh storms.

## 19. SpringOpaqueTokenIntrospector test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| **T01** | URI is the right introspection endpoint. | RS sends POST with form `token` and approved caller credentials. |
| **T02** | URI is the issuer root/HTML login page. | Not parsed into a valid principal. |
| **T03** | URI is mistakenly the token endpoint or JWKS URI. | Responses outside the RFC 7662 schema are not accepted. |
| **T04** | URI is taken from a Client HTTP header. | Not used; prevents SSRF/token exfiltration. |
| **T05** | HTTPS certificate has wrong hostname. | TLS fails; no HTTP fallback. |
| **T06** | AS returns a cross-host redirect. | Does not send the token/RS secret to an untrusted host. |
| **T07** | AS returns 200 `active:true`. | Passes `active` check, proceeds to `aud`/scope/expiry. |
| **T08** | AS returns 200 `active:false`. | Does not return an active principal; `401 invalid_token`. |
| **T09** | AS returns `active:"true"` as a string. | Reject schema; no type coercion. |
| **T10** | AS response is missing `active`. | Reject schema. |
| **T11** | AS returns malformed JSON or HTML response. | Do not grant access; report dependency/schema issue. |
| **T12** | AS returns 401 due to wrong RS secret. | Fail closed, classify as caller auth failure. |
| **T13** | AS returns 429/500/503. | Retry within budget if appropriate, never fail open. |
| **T14** | AS times out, no cache or stale cache. | Fail closed, never generate a fake principal. |
| **T15** | AS times out, valid cache entry with matching context exists. | Still check `aud`/scope/`exp`/domain policy. |
| **T16** | Token has `aud` `orders-api`. | Passes `orders-api` audience step. |
| **T17** | Token has `aud` `payments-api`. | `orders-api` rejects wrong audience. |
| **T18** | Token lacks `aud` when policy requires it. | Reject. |
| **T19** | Token has `aud` `orders-api-staging`. | Does not prefix-match `orders-api`. |
| **T20** | Token has integer/object `aud` outside contract. | Reject. |
| **T21** | Token has multi-audience including `orders-api`. | Passes `aud` when AS/policy permits; still check scope. |
| **T22** | Token has right `aud`, scope `orders:read`. | Authority mapped per contract. |
| **T23** | Token has right `aud`, only scope `payments:read`. | `403 insufficient_scope`. |
| **T24** | Scope `orders:read:any` when `orders:read` is required. | Does not match by substring. |
| **T25** | Scope is missing. | Do not add permissions automatically. |
| **T26** | Token has right scope, but order belongs to another tenant. | `403`/`404` per domain policy. |
| **T27** | Token is active, but `exp` has passed. | Not accepted per time policy. |
| **T28** | AS revokes a token cached by the RS. | Blocked after TTL/invalidation SLO. |
| **T29** | Caching `active:true` past `exp`. | Does not extend token validity. |
| **T30** | Metadata cached by `orders-rs` is used at `payments-rs`. | Prevent cross-caller/cross-issuer confusion. |
| **T31** | Client credentials token without a user `sub`. | Do not grant user permissions automatically; check workload. |
| **T32** | DPoP-bound token without proof. | RS rejects, does not downgrade. |
| **T33** | mTLS-bound token with mismatched certificate. | RS rejects binding. |
| **T34** | Gateway receives a forged `X-User`. | Do not trust Client identity headers. |
| **T35** | Backend is called directly bypassing the gateway. | Do not bypass RS policy. |
| **T36** | Tracing captures Bearer header. | Do not store raw tokens. |
| **T37** | Debug captures introspection Basic/form. | Do not store RS credentials/tokens. |
| **T38** | RS secret rotated, one node still has old secret. | Node fails closed; alert on caller 401. |
| **T39** | Spring Boot property overridden by environment to staging AS. | Production does not accept tokens/credentials for the wrong issuer. |
| **T40** | MockMvc `opaqueToken()` passes despite wrong URI. | AS stub integration test catches the wrong URI. |
| **T41** | Custom introspector bean is not used by the filter chain. | Integration test detects decorator/AS is not called as expected. |
| **T42** | HTTP client lacks connect/read timeouts. | Policy test fails; must have finite timeouts. |
| **T43** | Circuit breaker open, no valid cache entry. | Reject, never `permitAll`. |
| **T44** | AS returns out-of-contract `iss` data. | Reject per issuer trust policy. |
| **T45** | Authorization callback/token exchange token mistakenly used as API token at RS. | Token type/policy protects against admitting inappropriate tokens to the API. |
| **T46** | Error handler translates AS outage into `invalid_token` for all users. | Reclassify as dependency failure as required, avoiding a login storm. |
| **T47** | Test refresh token reuse/incident outside API scope. | AS/RS does not accept a refresh token as an API access token. |
| **T48** | App switches to WebFlux while using blocking introspector on the event loop. | Architecture test detects it; use the corresponding Reactive stack. |

### 19.1. Do not assert HTTP status alone

An integration test must verify:

- The AS stub **receives POST at the right URI**.
- The request form contains `token`, and caller credentials use the right method.
- Active/inactive responses are distinguished properly.
- The audience decorator actually runs, rather than just mocking `Authentication`.
- Scope mapping and domain authorization are correct.
- Timeouts, TLS, redirects, and AS caller errors are handled safely.
- No raw tokens/secrets appear in logs/traces.
- If caching is present, introspection call counts and TTL/`exp` behave as expected.

### 19.2. Self-check API version before building

Check via your project's Javadoc/changelog/version BOM:

1. Is `SpringOpaqueTokenIntrospector` provided by your version?
2. What are the builder/constructor signatures and client-auth capabilities?
3. What HTTP client customization hooks exist for timeouts, TLS, and redirects?
4. Which `OpaqueTokenIntrospector` bean is the filter chain using?
5. How are scope conversion and audience types normalized?
6. Are Servlet and Reactive APIs being mixed?
7. Are there default behavior changes when upgrading Spring Security major versions?

**A builder example with a version caveat is not proof that it compiles across every Spring release.**

## 20. Introspection error response runbook

| Symptom | Likely cause | Action |
|---|---|---|
| All requests start returning 401/503 after deploy | Wrong introspection URI, RS secret, bean wiring, or TLS. | Compare config version, AS responses, error classes. |
| AS 401/403 on introspection | RS caller is unauthenticated/unauthorized. | Check registration/secret; do not bulk-refresh Client tokens. |
| AS 200 `active:false` for new tokens | Different AS issuer, replica lag, inactive token/grant. | Verify AS source and token state; never `permitAll`. |
| Payments token passes orders | Missing audience check or wrong cache context. | Enforce `aud` and test gateway/backend. |
| API 403 despite valid token | Scope mapping/route policy/domain rights. | Check `SCOPE_` authorities and business permissions. |
| p99 latency increases | Slow AS, cache misses, pool exhaustion. | Measure RTT; tune timeouts/pool/caching SLOs. |
| Revoked token still accepted | Stale cache, AS replica lag, revocation propagation. | Measure end-to-end pipeline, invalidation/TTL. |
| Token/RS credential leaked in traces | Debug headers/bodies, custom spans. | Stop capture, revoke/rotate per risk, audit copies. |
| One region fails after rotation | Secret/config drift. | Canary, rolling deploy, revoke old secret. |
| DPoP/mTLS token used without proof | Sender binding not enforced. | Add proof validation and security tests. |

### 20.1. 10-step troubleshooting procedure

1. Isolate the environment/RS/region, timestamp, and deployment version.
2. Confirm the **correct introspection URI** from a trusted registry.
3. Check TLS, DNS, proxy, redirect policy, and egress.
4. Separate **`active:false`** from **AS caller 401/429/5xx/timeouts**.
5. Check **RS credentials** and AS caller permissions without printing secrets.
6. Inspect the filter chain and the actual introspector bean being injected.
7. Check audience, scope, issuer, token type, `exp`, and object permissions.
8. Check cache/AS replica/revocation lag; do not serve stale data indefinitely.
9. Fix config via canary, test with mock valid and wrong-audience tokens, and monitor rollout.
10. Post-mortem root cause, metrics/alerts, redaction, and regression tests.

### 20.2. If the introspection URL was changed to an untrusted host

This can be **credential exfiltration**, not just an outage:

- Stop sending raw tokens and RS credentials to that host.
- Identify the misconfiguration window and affected instances.
- Rotate/revoke RS credentials if there are signs of exposure.
- Assess still-active access tokens that were sent for risk-based revocation.
- Audit proxies/logs/APM/queues/backups and abnormal token API usage.
- Preserve evidence via access-restricted IDs/correlation rather than pasting tokens into tickets.
- Restore the URI and config under change control with regression tests.

## 21. Metrics, ownership, and security SLOs

| Metric | Meaning |
|---|---|
| Introspection request rate | Detects spikes and AS pressure. |
| Latency p50/p95/p99 | Shows impact on the API path. |
| Active/inactive/unverifiable counts | Distinguishes token state from AS errors. |
| RS caller 401/403 | Tracks caller secret/policy errors. |
| AS 429/5xx/timeouts | Measures availability/rate limiting. |
| Cache hit ratio/TTL distribution | Monitors performance and freshness. |
| Wrong-audience rejection | Measures cross-resource boundary hits. |
| Scope/authorization deny | Tracks permissions and route configuration. |
| End-to-end revocation lag | Shows when the RS stops accepting revoked tokens. |
| Sender proof failures | Detects mTLS/DPoP binding failures. |

Metric names are suggestions, not mandatory Spring Security requirements. **Do not place raw tokens, Client secrets, subjects, or user emails in metric labels**.

SLOs must balance AS/RS availability, latency budgets, and **revocation propagation**, while **never turning an outage into `permitAll`**. The Identity team owns the AS/credentials, the API team owns audience/scope/object policy, SRE owns reliability, and Security Operations coordinates audits/incidents.

## 22. Step-by-step integration lab

The goal of this lab is to observe **both the HTTP introspection path and the audience decorator**, avoiding tests that only use a mock principal.

### 22.1. Setup

Set up a Spring Boot servlet project with:

- The Spring Security OAuth2 Resource Server dependency.
- An API endpoint `GET /api/orders/{id}`.
- Introspection URI configured to point to a local **AS stub**.
- `security.expected-audience=orders-api`.
- An `AudienceCheckingIntrospector` class as in Section 7.
- A Resource Server `SecurityFilterChain` with the `SCOPE_orders:read` rule.
- Mock order business fixtures for `user-test`; no real data.

**Do not test against a production AS with mock tokens or real Client secrets**. The AS stub uses dedicated test credentials/tokens and can mock controlled failures.

### 22.2. Three AS stub responses

**Token A with matching audience and scope:**

~~~json
{
  "active": true,
  "sub": "user-test",
  "client_id": "shopping-web-test",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**Token B active but wrong audience:**

~~~json
{
  "active": true,
  "sub": "user-test",
  "client_id": "shopping-web-test",
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**Token C inactive:**

~~~json
{"active": false}
~~~

**Important:** `exp` is illustrative only. For long-lived tests, generate `exp` from a **test Clock** or a relative future timestamp rather than relying on a fixed expiration date.

### 22.3. Expected outcomes

~~~text
GET /api/orders/123 + Bearer test-token-A
    -> AS POST /introspect
    -> active=true, aud=orders-api, scope=orders:read
    -> audience decorator PASS
    -> SCOPE_orders:read PASS
    -> business fixture PASS
    -> 200

GET /api/orders/123 + Bearer test-token-B
    -> AS POST /introspect
    -> active=true, aud=payments-api
    -> audience decorator REJECT
    -> 401 invalid_token (theo handler thích hợp)

GET /api/orders/123 + Bearer test-token-C
    -> AS POST /introspect
    -> active=false
    -> Authentication không thành công
    -> 401 invalid_token
~~~

### 22.4. Additional security tests to run

1. AS stub returns caller 401 when RS secret is wrong → RS fails closed, does not grant a principal.
2. AS stub times out → does not hang indefinitely and never `permitAll`.
3. AS returns `{"active":"true"}` → reject schema.
4. AS returns `active=true` but `aud` is missing → reject per contract.
5. AS returns matching `aud` but different scope → 403.
6. Subject/tenant does not own the order → 403 or 404.
7. Change expected audience to `orders-api-staging` → production tokens are no longer accepted.
8. Enable controlled HTTP debugging → verify logs/traces do not contain raw tokens/Basic credentials.
9. If caching is active, verify TTL does not exceed `exp` and revocation is reflected within SLO.
10. If the API requires DPoP/mTLS, tokens without proof must be rejected.

### 22.5. Extension exercise

Design a **custom mapping policy**:

- Read `scope` only from the trusted AS principal.
- Only allow scopes belonging to `orders-api`'s catalog.
- Never grant `ROLE_ADMIN` automatically.
- Deny any permission outside the registered resource/issuer.
- Record the `security.introspection.outcome` metric as an enum, without raw tokens.

When implementing, include a test verifying that **a Client cannot escalate privileges by sending `X-Scope` or `X-Role` headers**.

## 23. Checklist for implementing and securing SpringOpaqueTokenIntrospector

### 23.1. Dependencies and wiring

- [ ] Know your exact Spring Security version and whether `SpringOpaqueTokenIntrospector` is available.
- [ ] Constructors/builders checked against the version's Javadoc.
- [ ] Spring Boot dependency versions aligned via BOM/parent.
- [ ] Selected the right Servlet `OpaqueTokenIntrospector` or Reactive equivalent.
- [ ] `SecurityFilterChain` enables `oauth2ResourceServer(...opaqueToken(...))`.
- [ ] Actual introspector bean is used by the chain, not overridden by another auto-configuration.
- [ ] No `SecurityFilterChain`/matcher causes API routes to be bypassed.
- [ ] CSRF/CORS/session policies match a Bearer-only or hybrid cookie model.

### 23.2. Endpoints and credentials

- [ ] Introspection URI is the right RFC 7662 endpoint, not issuer/token/JWKS/revoke URI.
- [ ] URI uses HTTPS, with hostname/certificate verified.
- [ ] Endpoint comes from a trusted config registry; never from Client input.
- [ ] HTTP redirects to other hosts are not followed with raw tokens/RS credentials.
- [ ] Caller authentication method matches AS registration.
- [ ] RS introspection secret/private key is protected by a secret manager.
- [ ] Secret is not in source, images, CI logs, Actuator, or traces.
- [ ] Rotation/revocation procedure exists for RS credentials.
- [ ] AS restricts metadata per RS caller/audience when possible.
- [ ] Network egress, proxies, and telemetry protect raw tokens/secrets.

### 23.3. Token validation and authorization

- [ ] Response `active` is checked for Boolean type and schema.
- [ ] Missing/malformed metadata never lets a token pass.
- [ ] Audience matches the current RS exactly, or has equivalent trusted binding proof.
- [ ] Issuer/AS source is configured as trusted; arbitrary ASes are rejected.
- [ ] Scope mapping to `SCOPE_` follows the contract without substring matching.
- [ ] Route scope policies are tested per method/path.
- [ ] Time constraints, token type, and revocation are handled per AS contract.
- [ ] DPoP/mTLS sender proofs are verified if required by the token/API.
- [ ] Service layer checks subject/Client/tenant/object permissions.
- [ ] Tokens for another API are not automatically accepted just because they share the AS.
- [ ] Multi-audience, multi-issuer, and client credentials have explicit policies.

### 23.4. Reliability, caching, and incidents

- [ ] HTTP introspection has finite timeouts and proper connection pooling.
- [ ] Retry/backoff/circuit breaker has an overall deadline and never fails open.
- [ ] AS caller 401 is distinguished from `active:false`.
- [ ] AS outages never turn into `permitAll`.
- [ ] Cache (if any) caps TTL and never exceeds token `exp`.
- [ ] Cache key includes the right issuer/RS caller/tenant/policy context.
- [ ] Revocation propagation and security SLOs are measured.
- [ ] Metrics classify active/inactive/unverifiable and `aud`/scope denials.
- [ ] Logs/traces contain no tokens, RS secrets, or full metadata.
- [ ] Runbooks exist for AS outage, secret rotation, and token/credential leakage.

### 23.5. Testing

- [ ] Unit tests for the audience decorator covering valid/wrong/missing/multi-aud/malformed `aud`.
- [ ] MockMvc policy tests use `opaqueToken()` without treating them as HTTP tests.
- [ ] AS stub integration tests make real HTTP calls with test RS credentials.
- [ ] Test `active:false`, caller 401, 429/5xx, TLS, timeout, and malformed JSON.
- [ ] Test wrong audience even when `scope` matches the endpoint name.
- [ ] Test object/tenant access, not just route scopes.
- [ ] Test expiry/revocation/cache TTL and AS replica lag.
- [ ] Test direct backend calls, gateway, and header spoofing.
- [ ] Test DPoP/mTLS if the profile is implemented.
- [ ] Regression tests when upgrading Spring Security/HTTP client versions.

## 24. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “`SpringOpaqueTokenIntrospector` is an Authorization Server.” | It is an introspection implementation on the **Resource Server**; it does not issue tokens. |
| “An opaque token is like an encrypted JWT.” | Opaque is a token handle/string without self-contained claims for local RS verification the way JWTs work. |
| “Using `SpringOpaqueTokenIntrospector` alone makes an API secure.” | You must still verify audience, scope, expiry, sender binding, and object permissions. |
| “HTTP 200 on introspection means the token is active.” | The Boolean `active` field can be false. |
| “`active=true` works on every API that trusts that AS.” | Each RS must accept only its matching audience/resource. |
| “Spring always validates the audience against the application name by default.” | Do not assume this; define and test your own policy. |
| “Missing `aud` means there is no audience restriction.” | Missing evidence must be rejected or replaced with equivalent trusted binding. |
| “Scope `orders:read` proves the token is meant for `orders-api`.” | Scope and audience are independent. |
| “`SCOPE_orders:read` is equivalent to `ROLE_ADMIN`.” | They are different authority conventions. |
| “One read permission grants access to every object.” | The domain layer must check subject/tenant/ownership. |
| “Client ID alone is enough to authenticate a Client.” | Client ID is an identifier; confidential client auth requires proper credentials. |
| “The RS introspection secret is the user's Client secret.” | It is typically the RS caller's own credential. |
| “A JWT decoder can verify any opaque token locally.” | Opaque introspection and local JWT verification are distinct. |
| “`SpringOpaque` and `Nimbus` have the same constructor.” | APIs vary by version; program to the interface and check the Javadoc. |
| “Default constructors/`RestClient` surely have safe timeouts.” | You must verify and configure/test the actual HTTP client. |
| “AS 401 on introspection means the Client token was revoked.” | It may mean wrong RS credentials—a dependency/caller failure. |
| “AS timeout means the token can be treated as inactive.” | That state is **unverifiable**, not an RFC 7662 conclusion. |
| “When AS is down, return a temporary principal for convenience.” | That is fail open and can cause privilege escalation. |
| “Cached `active` results can be used forever during an AS outage.” | TTL must be finite, never past `exp`, and bound to caller/context. |
| “Revoking in the DB means every RS blocks immediately.” | Caches/replicas/events/in-flight requests introduce lag. |
| “DPoP/mTLS only needs `cnf` from introspection.” | You must also verify the **sender proof** on the request. |
| “Opaque tokens don't need protection against log leaks.” | Leaked raw Bearer tokens can still be replayed. |
| “MockMvc `opaqueToken()` already tests `SpringOpaqueTokenIntrospector`.” | The helper can create an `Authentication` without calling the AS over HTTP. |
| “CORS is enough to protect an API.” | CORS is a browser policy, not a substitute for Bearer validation. |
| “If a token is active, idempotency isn't needed.” | A valid token can still replay business requests; transaction/idempotency controls are needed. |
| “Rotating the RS secret automatically revokes Client tokens.” | Token lifecycle and RS caller credentials are two separate state systems. |

## 25. Self-check questions

1. What does the `OpaqueTokenIntrospector` interface do? Where does `SpringOpaqueTokenIntrospector` sit in the RS pipeline?
2. How do the roles of the AS and RS differ when handling an opaque Bearer token?
3. Why must the RS not infer permissions solely from the shape of an opaque token string?
4. In RFC 7662, what are the key fields of an introspection request?
5. How does `active:false` with HTTP 200 differ from HTTP 401 from AS introspection?
6. Why is HTTP 200 alone insufficient to prove a token is active?
7. Compare `SpringOpaqueTokenIntrospector`, `NimbusOpaqueTokenIntrospector`, and `JwtDecoder`.
8. Why is it necessary to check APIs/constructors/builders against your Spring Security version?
9. Which three Boot properties typically configure the RS's introspection URI, client ID, and secret?
10. Why is that secret not the Client secret of a public SPA?
11. Why does `security.expected-audience` in the example not make Spring check the audience automatically?
12. A token with `active=true`, `aud=payments-api`, `scope=orders:read` arrives at `orders-api`: what must the RS do?
13. Why must decorator code not swallow exceptions from the delegate?
14. Why must audience be exact-matched instead of using `startsWith`?
15. If `aud` is not returned by the AS, what verification options can be used?
16. Distinguish AS issuer, RS audience, endpoint scope, user/Client subject, and object permissions.
17. How are scopes converted into `SCOPE_` authorities? How does `ROLE_` differ?
18. How can a client-credentials principal differ from a user-delegated principal?
19. In a multi-issuer model, is it acceptable to pick an arbitrary introspection URL from a Client header?
20. Why can cross-host redirects leak the RS secret and Bearer token?
21. What timeouts/limits should be set on the HTTP client calling the AS?
22. Does retrying `active:false` make sense? When might retrying `5xx` be appropriate?
23. When the circuit breaker is open and the cache is expired, why must the RS fail closed?
24. How should positive cache TTL be bounded by `exp`?
25. If the AS revokes after 5 seconds and the RS positive cache TTL is 30 seconds, how much detection lag can remain in the simplified example?
26. Why must metadata caches be partitioned by introspection caller, issuer, and tenant?
27. The AS returns 401 due to a wrong RS secret: should all Clients be asked to refresh their access tokens?
28. A token has `cnf.jkt` but no DPoP proof: what must the RS do?
29. Why does an mTLS-bound token not automatically stop a user from accessing an object in the wrong tenant?
30. When a token is written to traces, besides the AT, what other credentials must be checked?
31. What does MockMvc `opaqueToken()` prove, and what does it skip?
32. Design an AS stub integration test proving `SpringOpaqueTokenIntrospector` calls the right URI/caller credentials.
33. Write unit tests for the decorator with `aud` as String, List, null, and malformed types.
34. When a token has the right `aud`/scope but gets 403 at the service layer, what business causes should be checked?
35. When upgrading Spring Security major versions, what compatibility points should be verified before rollout?

**Key takeaway:** `SpringOpaqueTokenIntrospector` is an **implementation for a Resource Server to perform RFC 7662 introspection on opaque access tokens** according to the capabilities of the Spring Security version in use. It helps turn an AS-verified token into a principal/authorities for Spring Security to process requests; **it does not replace the full authorization policy**. The application must verify **issuer/AS trust, audience, scope, expiration, revocation, sender binding, and subject/tenant/object permissions**, while protecting the **introspection URI and RS credentials**. When the AS fails and there is no valid cached evidence, **fail closed**; when caching is used, measure TTL and revocation lag. Test **real HTTP integration + the audience decorator**, rather than relying solely on MockMvc mock tokens.

## References

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Opaque Token Resource Server, Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html#oauth2resourceserver-opaque-architecture)
- [Spring Security API Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security/OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 mTLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
