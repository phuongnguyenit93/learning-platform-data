# Calling via WebClient

A Resource Server written in **Spring Boot** receives an **opaque access token**:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_ACCESS_TOKEN
```

To know whether the token is active, intended for the Orders API, and which scopes it has, the Resource Server (RS) needs to query the **Authorization Server (AS)** per **OAuth 2.0 Token Introspection — RFC 7662**. For a **Spring WebFlux** application, `WebClient` is the reactive-model HTTP client suited for sending introspection requests. Instead of having Controllers make HTTP calls manually, Spring Security supports the **`ReactiveOpaqueTokenIntrospector`** extension point to keep the entire token verification step inside the authentication pipeline.

The lesson **“Calling via WebClient”** belongs to the **Custom introspector** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The lesson explains `WebClient` mechanics, how to send **HTTPS POST `application/x-www-form-urlencoded`**, authenticating the RS to the AS, handling `active`, creating `OAuth2AuthenticatedPrincipal` and `SCOPE_*` authorities, through timeouts, caching/revocation, HTTP contract testing, and incident troubleshooting. The content also distinguishes **WebFlux reactive** from **Spring MVC servlet**, **opaque tokens** from **JWTs**, and things **that cannot be solved by WebClient alone** such as object/tenant authorization or DPoP/mTLS proofs.

**Code scope:** Java 17+, Spring Boot 3.x, and Spring Security 6.x (APIs must be cross-checked against actual versions when deploying). Code marked *illustrative* or *pseudocode* is for teaching architecture, not a complete production library. Token values, hostnames, and secrets are all examples.

> **Key message:** `WebClient` is only the **transport** delivering the raw token to the right AS and receiving metadata. **The custom introspector itself** must enforce the security boundary: authenticating the caller, checking `active` as a boolean, audience, scope/expiry, and not “failing open” when the AS cannot be queried. **Do not call `block()` in the reactive authentication pipeline.**

## 1. Big picture

A request passes through these components:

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

Four concepts to separate:

| Component | Role | Does not guarantee by itself |
| --- | --- | --- |
| **`WebClient`** | Sends HTTPS POST, form body, caller auth headers, parses response | Valid `active`, token matches audience |
| **`ReactiveOpaqueTokenIntrospector`** | Turns token into a trusted principal or error | Object/tenant authorization |
| **`SecurityWebFilterChain`** | Guards endpoints, authenticates Bearer tokens, checks authorities | AS token revocation or instant cache updates |
| **Domain policy** | Decides whether subject/client has access to a specific order | Token authentication |

### 1.1. WebClient is not a token authentication mechanism

Wrong:

```text
WebClient HTTP 200
    => "Token hợp lệ"                   // SAI
```

Right:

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

Per RFC 7662, the AS can return **HTTP 200 + `{"active":false}`**. This is not an HTTP error, but a conclusion that the token is inactive.

## 2. Why use WebClient?

`WebClient` belongs to **Spring WebFlux / spring-webflux**. It supports:

- `Mono`/`Flux` APIs based on Reactor.
- Non-blocking HTTP requests/responses when using an appropriate reactive connector.
- POST, headers, content type, form encoding, and JSON decoding.
- Transport configurations like TLS, connection pools, timeouts, proxies, and codec limits.
- Integration with Spring Security's reactive authentication pipeline.

This is especially useful because **every introspection cache miss may require a network request to the AS**. On a reactive event loop, blocking threads while waiting for the AS reduces throughput and risks resource exhaustion.

### 2.1. WebClient vs RestClient/RestTemplate

| Aspect | WebClient | RestClient/RestTemplate |
| --- | --- | --- |
| Programming model | Reactive, `Mono`/`Flux` | Blocking/synchronous in typical cases |
| WebFlux event loop | Suitable when not calling `block()` | Do not call directly from the event loop |
| Servlet MVC | Can be used, but consider bridge/blocking boundary | Usually more natural |
| Custom opaque introspector | `ReactiveOpaqueTokenIntrospector` | `OpaqueTokenIntrospector` |
| Response errors | Reactive error signals | Exceptions/response handling |
| AS synchronization | Async subscription, timeout/backpressure | Blocking calls and thread pool |

**Do not add WebClient merely thinking it increases security by itself.** What matters is choosing the **runtime model and a proven implementation**.

### 2.2. Choosing a built-in or custom introspector?

If the AS uses **standard RFC 7662**, authenticates callers using a method Spring Security supports, and returns standard responses, **prefer the built-in/auto-configured introspector** for your version. Custom WebClient is reasonable when:

1. The AS requires special caller authentication such as mTLS, private-key JWT, or internal security tokens.
2. Specific timeouts, proxies, TLS trust, or HTTP client setup are needed.
3. A strict parser/validator per AS–RS contract is needed, e.g., requiring `aud`.
4. Instrumentation, cache control, or a trusted deny overlay is needed.
5. The AS uses an approved extension schema, header, or response profile.

Do not hand-write HTTP calls just to recreate built-in functionality that already suffices without reason; the more custom code at the authentication boundary, the more there is to test.

## 3. RFC 7662 introspection request

A valid request typically has:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_TEST_ACCESS_TOKEN&token_type_hint=access_token
```

| Part | Rule |
| --- | --- |
| `POST` | Introspection request method per RFC 7662 |
| `introspection-uri` | Configured trusted AS endpoint |
| `token` | Required parameter, containing the access token the RS needs to verify |
| `token_type_hint` | Optional parameter, e.g., `access_token` |
| `Content-Type` | `application/x-www-form-urlencoded` |
| `Accept` | `application/json` in the JSON profile |
| `Authorization` outbound | Credential of the RS itself, not the client's token |
| HTTPS | TLS authenticating the AS without exposing tokens/secrets |

### 3.1. Two Authorization headers in two directions

Client calling Orders:

```http
Authorization: Bearer opq_TEST_ACCESS_TOKEN
```

Orders calling AS:

```http
Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
```

**Outbound `Basic` is not inbound `Bearer`.** `client-id` and `client-secret` in the Resource Server configuration are for the RS when querying the AS, not the `client_id` of the dashboard app requesting tokens.

### 3.2. Do not send tokens in the URL

Wrong:

```text
GET https://auth.example/oauth2/introspect?token=opq_SECRET
```

Tokens can enter access logs, APM, proxy metrics, and URL history. Proper form bodies also need to be **redacted** if HTTP clients/proxies log request bodies.

### 3.3. WebClient must use a form encoder

Opaque tokens can contain special characters:

```text
Token gốc:
  opq+abc/def==&tail

Giá trị form-encoded:
  token=opq%2Babc%2Fdef%3D%3D%26tail
```

**Do not concatenate the body manually** with `"token=" + rawToken`. `+` can be decoded as a space, and `&` becomes another parameter. Spring `BodyInserters.fromFormData(...)` handles encoding per the form contract.

### 3.4. `token_type_hint` is not a trust condition

The AS may use the `access_token` hint to optimize lookup. It **does not prove** the token is actually an AT, and is **not required** by RFC 7662. To prevent refresh tokens from being presented as access tokens, **token type/profile validation** from AS metadata/trust contracts is needed, rather than trusting only the request hint sent by the RS.

## 4. Preparing a Spring WebFlux project

For the reactive Resource Server example, Maven dependencies:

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

If unit/integration tests are needed:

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

In many projects, starter test manages test dependency versions via the Spring Boot BOM. Do not pin an arbitrary Spring Security version outside the BOM.

### 4.1. Do not mix servlet and reactive configurations

| Stack | Resource-server security API | Introspector API |
| --- | --- | --- |
| Spring MVC / Servlet | `HttpSecurity`, `SecurityFilterChain` | `OpaqueTokenIntrospector` |
| Spring WebFlux | `ServerHttpSecurity`, `SecurityWebFilterChain` | `ReactiveOpaqueTokenIntrospector` |

The full example below uses **WebFlux**, so it returns **`Mono<OAuth2AuthenticatedPrincipal>`**. Do not use servlet `HttpServletRequest` or synchronous `OpaqueTokenIntrospector` in a reactive pipeline unless an explicit thread boundary has been designed.

### 4.2. If an MVC project merely wants to use WebClient

WebClient can be used for outbound HTTP in MVC, but **Spring Security Servlet requires a synchronous `OpaqueTokenIntrospector`**. Writing:

```java
// PHẢN VÍ DỤ khi bị copy sang WebFlux event loop:
return reactiveIntrospector.introspect(token).block();
```

inside a reactive pipeline can block the event loop and cause errors. For MVC, prefer **synchronous introspector / RestClient or a library-supported adapter**, or if bridging is truly necessary, run on a **bounded blocking thread pool**, with timeouts and load testing; never call `block()` casually in code shared across both stacks.

## 5. Configuring the AS and secret in Spring Boot

Example custom configuration for a **custom WebClient introspector**:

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

These are **application-specific properties**, not all Spring Boot auto-configuration properties.

### 5.1. Why use the `app.security` namespace?

There are two approaches:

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

If you manually create a `ReactiveOpaqueTokenIntrospector` and wire it via the DSL, you must **read and apply** the custom bean's properties. Do not assume Spring automatically wires `app.security.*` into the HTTP client. Conversely, once you replace the default bean, values under `spring.security.oauth2.resourceserver.opaquetoken.*` may **no longer be used by auto-config the way you expect**.

### 5.2. Do not hardcode secrets

No:

```yaml
app:
  security:
    introspection:
      caller-secret: production-secret-here
```

Supply secrets via a vault, secret manager, Kubernetes Secret, or restricted-access environment injection. **Do not log raw secrets, Basic headers, or process environments**.

### 5.3. The URI must be pinned and verified

The application should check:

- `https` scheme in production.
- Hostname belongs to the AS allowlist.
- No `userinfo` in the URL.
- No fragment.
- TLS certificate chain/hostname verification.
- Network egress only to allowed AS hosts.
- Redirects do not forward credentials to another host.

Do not take URIs from `X-Introspection-Url`, unverified JWT payloads, opaque token prefixes, or HTTP query parameters.

## 6. Calling WebClient: minimal snippet

This example teaches the **wire format**, not yet including principal mapping:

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

**Intentional limitations of the example:**

- Does not yet check AS HTTP error statuses for caller/auth/dependency.
- Does not yet set timeouts, TLS policy, or response-size bounds.
- Does not yet check `active`/`aud`/`exp`.
- Does not yet map `scope` to authorities.
- Does not yet check mis-typed response schemas.
- Does not yet define cache/revocation policy.
- Needs `client_secret_basic` encoding checks against actual character sets / AS contracts.
- `introspectionUri` **must come from trusted config**, not user input.

**Do not use this minimal snippet as a complete `ReactiveOpaqueTokenIntrospector` implementation.**

### 6.1. Why is `bodyToMono` not enough?

`bodyToMono(Map)` only parses JSON into a map. It does not automatically verify:

```json
{
  "active": false,
  "scope": "orders.admin"
}
```

The map still parses successfully, yet **the token must be rejected**. The custom code is responsible for checking semantics before creating a principal.

### 6.2. Why not call `subscribe()` manually?

Wrong:

```java
// PHẢN VÍ DỤ: fire-and-forget, không trả kết quả authentication.
webClient.post()
    .uri(introspectionUri)
    .retrieve()
    .bodyToMono(String.class)
    .subscribe();
return Mono.just(fakeAuthenticatedPrincipal);
```

The authentication pipeline needs the **result of that exact introspection request**. Return a `Mono` via `ReactiveOpaqueTokenIntrospector` so the framework subscribes/composes along the request lifecycle. Calling `subscribe()` manually can cause races, omit cancellation management, and drop error signals.

## 7. Implementing `ReactiveOpaqueTokenIntrospector` with WebClient

A more detailed example enforces these conditions:

- Only uses an HTTPS endpoint from trusted configuration.
- Form-urlencoded `POST` containing `token`.
- HTTP Basic authenticating the **RS caller** to the AS.
- Classifies HTTP errors without logging tokens/secrets.
- Requires `active` to be JSON boolean `true`.
- Checks the expected Orders audience.
- Requires numeric `exp` per the illustrative contract.
- Only grants authorities for Orders scopes in the allowlist.
- Does not treat `sub` as mandatory for machine-to-machine; allows falling back to `client_id`.
- Timeouts and no fail-open.

### 7.1. Illustrative WebFlux implementation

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

*This snippet illustrates a **custom reactive introspector**, not a replacement for all Spring Security infrastructure.*

### 7.2. Reading the security decisions in the code

| Snippet | Reason |
| --- | --- |
| HTTPS URI check | Prevents accidentally sending credentials over HTTP or URIs with userinfo |
| `setBasicAuth` | Authenticates the RS caller to the AS (if the AS uses Basic) |
| `fromFormData` | Safe token encoding for the form body |
| `onStatus` | AS 4xx/5xx must not be parsed into a principal |
| `switchIfEmpty` | Empty JSON body is not an active token |
| `timeout` | Protects the latency budget |
| `Boolean.TRUE.equals(active)` | Does not coerce `"true"` into true |
| `audienceMatches` | Prevents Billing tokens from being used at Orders |
| `exp` | Rejects expired tokens per the example contract |
| `ORDERS_SCOPES` | Does not grant authorities outside the resource allowlist |
| `client_id` fallback | Fits client credentials flows when user `sub` is absent |

### 7.3. Limitations you must know before production use

1. HTTP Basic in the example uses `HttpHeaders.setBasicAuth`; if client ID/secret contain special characters, check **OAuth client password encoding per RFC 6749 `2.3.1** and how your AS/framework implements it. Use a **standard client authentication adapter** supporting the exact contract instead of handling Basic manually.
2. `exp` is **optional** in RFC 7662; the example **actively requires** it per the AS–RS contract. If the AS does not return it, define another policy rather than implicitly accepting infinite tokens.
3. `scope` per RFC 7662 is a **space-delimited string**. Providers returning an `scp` array need a separate approved adapter.
4. The code only allowlists Orders scopes; **it does not yet check tenant/object ACLs**, DPoP/mTLS, token types, or issuer policies beyond pinning the endpoint.
5. `exp.longValue()` is a simple example. Production should strictly validate NumericDate/value ranges, avoiding fractional numbers/overflow or abnormal responses.
6. Response bytes, connection pool, rate limits, retries, body logging, and full egress proxy policies are not yet bounded.
7. `onStatus` collapses HTTP errors into a dependency exception; production should **classify** AS caller 401/403, 429, and 5xx for metrics, retries, and response mapping.
8. Some Spring Security implementations have dedicated error handling for `ReactiveOpaqueTokenIntrospector` exceptions. If clients are expected to receive `503` during an AS outage, a tested handler is required; do not assume a custom class guarantees the response status by itself.
9. Passing the entire metadata map into the principal requires evaluating **PII minimization** and the AS field schema.
10. For DPoP/mTLS-bound tokens, **do not rely only on `active:true` + scope**; the corresponding sender proof must be checked.

The code centers on the **WebClient request and trust boundary**, without claiming to be a complete security audit library.

## 8. Wiring the custom introspector into Spring Security WebFlux

Example using `SecurityWebFilterChain`:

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

Requirements to satisfy:

- Exactly one `ReactiveOpaqueTokenIntrospector` is wired per profile or using an explicit qualifier.
- The introspector bean is initialized with **trusted config** and a WebClient with proper TLS/caller auth.
- Endpoints do not have multiple filter chains with ambiguous matchers causing routes to bypass validation.
- `GET` routes require `SCOPE_orders.read`.
- `POST` routes require `SCOPE_orders.write`.
- Domain services still check **owner/tenant**.
- If the app uses cookies/browser sessions, analyze **CSRF** rather than assuming Bearer API config suffices.

### 8.1. Creating the introspector bean from configuration

Wiring pattern:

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

**This is illustrative wiring.** For production, extract config into immutable `@ConfigurationProperties` with validation; enforce AS URI allowlist, TLS trust store, timeouts, and connection pool; ensure secrets are not printed in bean `toString()` or Actuator.

### 8.2. Do not create a bean circular dependency

Wrong:

```java
@Bean
ReactiveOpaqueTokenIntrospector introspector(
        ReactiveOpaqueTokenIntrospector introspector
) {
    return new CustomWrapper(introspector);
}
```

A bean injecting the very type it is creating can lead to a **circular dependency** or select the wrong delegate. If a decorator is needed, build the delegate with a distinct name/qualifier or use a factory method per version.

### 8.3. Do not call `subscribe()` yourself inside a Bean

`ReactiveOpaqueTokenIntrospector` returns a `Mono` so Spring Security manages subscription on the request path. Do not call introspection during bean startup just to obtain a principal for a hardcoded production token; do not use a production token as a health check.

## 9. Caller authentication: client ID and client secret

AS introspection is a **protected endpoint**. The Resource Server needs proper permissions to query token state.

| Credential | Usage direction | Who owns it |
| --- | --- | --- |
| `Authorization: Bearer T` | Client → Orders API | OAuth client/holder |
| `token=T` in introspection body | Orders API → AS | RS forwarding credential to check |
| `Authorization: Basic ...` | Orders API → AS | RS introspection identity |
| `client_id` in AS response | AS → Orders API | Client issued the token, not necessarily the RS |

### 9.1. Do not use a frontend secret

SPAs/public OAuth clients have no way to keep a client secret confidential inside a JavaScript bundle. **The introspection client secret is a server-side credential**; never send it down to browsers, mobile apps, or frontend configurations.

### 9.2. Least-privilege introspection permissions

The AS should restrict the `orders-resource-server` caller to introspect only tokens/resources/issuers within its allowed scope, if supported by the AS. Caller authentication is **not** equivalent to permission to query all users/tokens across all tenants.

### 9.3. Secret rotation

If the RS uses secret A and the AS switches to B:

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

A replica still using A after the AS disables A will encounter AS HTTP 401. This is a **caller authentication error**, not proof the user's token was revoked.

If the AS supports only a **single secret**, do not claim zero-downtime rotation is possible; use a strategy/maintenance window or new caller registration per AS capability.

### 9.4. Basic and encoding

RFC 6749 describes passing client passwords via HTTP Basic with encoding rules. Spring's `setBasicAuth` is a common API representing HTTP Basic; when ID/secret contain special characters, check **RFC compatibility and the AS implementation**. Do not manually Base64-encode `clientId + ":" + secret` and assume every character is handled properly.

## 10. Distinguishing `retrieve()` and `exchangeToMono()`

WebClient supports several ways to read responses.

### 10.1. `retrieve()`

```java
webClient.post()
    .uri(trustedIntrospectionUri)
    .body(BodyInserters.fromFormData("token", token))
    .retrieve()
    .bodyToMono(new ParameterizedTypeReference<Map<String,Object>>() {});
```

Advantage: concise, easy to declare `onStatus(...)` for HTTP errors. However, actively **avoid logging error response bodies** if the AS includes sensitive metadata, and do not turn non-2xx into a principal.

### 10.2. `exchangeToMono()`

When per-status response control is needed:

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

**This snippet only illustrates API differences**, lacking caller auth/TLS validation/`active` checks, and is not a complete introspector. With `exchangeToMono()`, manage the body/resource lifecycle per WebClient and Spring version contracts; do not retain references to the response for use after the publisher finishes.

### 10.3. Which to choose?

| Need | Usually suitable |
| --- | --- |
| Normal JSON 200, predicate-based errors | `retrieve()` + `onStatus` |
| Classify across multiple statuses/content types | `exchangeToMono()` |
| AS returns a JWT introspection response per RFC 9701 | Separate profile parser/validator; do not just parse Map |
| Need to distinguish 401 caller auth and 429 rate limit | Either API, with safe error classification |

**Neither API solves authorization by itself**; `active` and policies still must be checked.

## 11. HTTP errors: do not confuse an AS 401 with an RS 401

Example AS response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

This may be due to a wrong or expired RS client ID/secret. It **does not prove** that Bearer access token T was revoked.

Comparison:

| Outcome | Meaning | Handling approach |
| --- | --- | --- |
| HTTP 200 + `active:true` | Token is active per AS | Continue validation and authorization |
| HTTP 200 + `active:false` | Token inactive | Reject token |
| HTTP 200 + `active:"true"` | Wrong `active` type | Reject |
| HTTP 200 missing `active` | Response missing required field | Reject |
| HTTP 400 | Introspection request violates contract | Do not grant access; fix integration |
| HTTP 401 | RS caller not validly authenticated | Rotate/fix RS credentials, do not fail open |
| HTTP 403 | RS caller lacks permission to introspect | Fix AS caller policy, do not escalate privileges indiscriminately |
| HTTP 429 | AS rate limit | Bounded backoff |
| HTTP 500/503 | AS/dependency unavailable | Do not grant access unless cache is fresh enough |
| Timeout/DNS/TLS error | No trusted response | Fail closed, observe dependency |
| Malformed JSON | Schema contract error | Do not create principal |

### 11.1. Useful error classification

A custom client can classify:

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

These are **illustrative internal codes**, not standard OAuth error codes. Do not put full stack traces/AS secrets into public responses.

### 11.2. Do not return 401 for every error unintentionally

If the client token is truly invalid, the RS typically returns `401 invalid_token`. But if the AS loses connectivity, the client cannot fix it by logging in again. An API may choose `503` for dependency outages via a tested handler.

**Default Spring Security may map custom exceptions differently depending on version and configuration**. Do not assert that throwing `IntrospectionUpstreamException` automatically produces HTTP 503; test the behavior in the filter chain.

### 11.3. Do not turn AS 401 into an inactive token cache

If RS credentials are rotated wrongly, the error repeats for **every token**, not just one user. Do not negative-cache all access tokens as revoked because the AS is rejecting the caller; that is an **RS→AS** error requiring operational alerting.

## 12. Timeouts and circuit breakers

### 12.1. `Mono.timeout` controls processing time

```java
return callIntrospectionWithWebClient(token)
    .timeout(Duration.ofSeconds(2));
```

On timeout, the publisher emits an error and can cancel the pending request. This is a **reactive chain limit**, while production also needs connection establishment, HTTP response timeout, and pool acquisition timeout configured at the transport.

### 12.2. Set timeouts according to the latency budget

Illustrative example:

| Component | Illustrative target |
| --- | --- |
| Gateway deadline | 3 seconds |
| RS business processing budget | 1 second |
| Introspection budget | 500 ms |
| Network/response margin | Remainder |

These numbers are **illustrative**, not an OAuth SLA. Measure actual P95/P99 AS latency and TLS/connection pool overhead.

### 12.3. Reactor Netty transport timeouts

If using Reactor Netty as the connector, options that can typically be configured:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;

HttpClient httpClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
    .responseTimeout(Duration.ofSeconds(2))
    .followRedirect(false);
```

This can be combined with `ReactorClientHttpConnector` and WebClient builder. **Pool, TLS, proxy, and DNS APIs/capabilities vary by version**; check the project BOM.

### 12.4. Bounded response body

AS metadata is usually small. Use an appropriate codec limit to prevent abnormal responses from consuming excessive memory:

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;

ExchangeStrategies strategies = ExchangeStrategies.builder()
    .codecs(codecs ->
        codecs.defaultCodecs().maxInMemorySize(16 * 1024)
    )
    .build();
```

**16 KiB is only an example** and must be tuned to the AS metadata contract; too low may fail valid tokens, too high increases risk from large responses.

### 12.5. Circuit breaker and bulkhead

A slow AS can cause thousands of requests to wait on introspection concurrently. Needed:

- Maximum concurrent introspection calls.
- Bounded connection pool.
- Bounded queue/backpressure.
- Per-issuer rate limits.
- Circuit breaker for an unhealthy AS.
- Metrics/alerts on cache misses and AS errors.

**An open circuit breaker does not mean the token is active**. When no valid cache remains, requests must fail closed or receive a dependency error.

## 13. Bounded retries: when are they allowed?

Introspection is a **POST** per RFC 7662, yet aims to **read state**. Retries must follow the **AS contract**, not assume every POST is safe in every implementation.

| Situation | Retry? | Reason |
| --- | --- | --- |
| HTTP 200 + `active:false` | **No** | Conclusive inactive token |
| HTTP 401/403 caller auth | **Not automatically** | Needs credential/permission fix |
| HTTP 400 schema error | **No** | Invalid request |
| HTTP 429 | Possibly, bounded and `Retry-After` if supported | Avoid overloading the AS |
| HTTP 5xx | Possibly, bounded/backoff | Transient error |
| Connect timeout | Possibly, bounded | Control total deadline |
| TLS certificate mismatch | **No** | Trust violation |
| Wrong audience/scope | **No** | Policy rejection, not a network failure |

### 13.1. Anti-pattern: retrying every Exception

Wrong:

```java
// PHẢN VÍ DỤ: retry vô hạn, cả lỗi token inactive và Basic 401.
callIntrospection(token).retry();
```

Consequences:

- AS outages cause request storms.
- Invalid tokens trigger unnecessary repeated calls.
- Increases latency and connection pool exhaustion.
- Can exceed gateway deadlines.

### 13.2. Retries bounded by error type

Pseudocode:

```text
if error == AS_RATE_LIMITED or error == AS_TEMPORARY_UNAVAILABLE:
    retry at most N times with backoff+jitter
    only while totalRequestDeadline not exceeded
else:
    do not retry
```

**N** is configured per latency budget, not a fixed constant. The application must limit overall concurrency; retries increase the **number of outbound AS calls** per inbound request.

### 13.3. Do not automatically fall back to an untrusted AS

Wrong:

```text
Primary AS down
  -> POST raw token + RS Basic secret
     to URL from X-Fallback-AS header
```

This is a path to **SSRF and token/credential exfiltration**. Failover only to governed, trusted AS endpoints matching the issuer and TLS policy.

## 14. Scope mapping: from response to `SCOPE_` authorities

AS returns:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "sub": "user-42"
}
```

Spring Resource Server typically uses authorities:

```text
SCOPE_orders.read
SCOPE_orders.write
```

This is a **Spring Security namespace**, not a prefix the AS must prepend to `scope`.

### 14.1. Exact scope match

A policy:

```java
.hasAuthority("SCOPE_orders.read")
```

must not be satisfied by:

```text
SCOPE_orders.readall
SCOPE_orders.read:all
SCOPE_Orders.Read
SCOPE_orders.write
```

Avoid `contains("read")` or prefix checking.

### 14.2. `scope` per RFC 7662 is a string

Common standard:

```json
{"scope": "orders.read orders.write"}
```

If a provider returns:

```json
{"scp": ["orders.read", "orders.write"]}
```

that is a different extension/contract; map it only after verifying the AS schema. Do not automatically merge every similarly named claim into authorities.

### 14.3. Do not infer scopes from client registration

An OAuth client may be **permitted to request** many scopes, while a specific token was granted fewer. Do not copy the scope list from the AS client registration onto every token of that client.

### 14.4. Do not grant roles from raw tokens

Wrong:

```java
// PHẢN VÍ DỤ:
if (rawToken.startsWith("admin_")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
```

Opaque tokens have no contract reflecting roles in prefixes. Only map from metadata/entitlements verified by an authoritative source.

## 15. Audience: a commonly missed step in custom WebClient

An AS may return:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

If Orders RS only checks `active` and scope, a token meant for Billing can be misused against the wrong target. **Expected audience validation is mandatory**.

### 15.1. String or collection

Per the introspection contract, `aud` can be:

```json
{"aud": "https://api.orders.example"}
```

or:

```json
{
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ]
}
```

Only accept the exact expected resource ID per policy.

### 15.2. Do not match by host prefix

Wrong:

```text
aud.startsWith("https://api.orders.example")
```

It could mistakenly accept:

```text
https://api.orders.example.attacker.test
```

Match by **exact resource identifier** or a normalization policy explicitly defined by AS–RS. Do not parse hostnames and strip paths/resource suffixes arbitrarily.

### 15.3. Do not rely solely on the AS caller being permitted to introspect

An AS may restrict an RS introspection caller to viewing only Orders tokens; that is a helpful layer of defense. However, unless the contract guarantees this, the **custom introspector must still check audience**; valid AS credentials alone do not prove a token is intended-for-Orders.

## 16. Expiration and clock skew

An introspection response may include:

```json
{
  "active": true,
  "exp": 1893456000,
  "iat": 1893455700
}
```

`exp` is **Unix epoch seconds**, not milliseconds. Some ASs only return `active` without sending `exp`. Under RFC 7662 `exp` is optional; if the application needs TTL/expiry directly, agree on this field or define another policy.

### 16.1. Blocking expired tokens

```text
nowSeconds = trustedWallClockUtcSeconds()
if expSeconds <= nowSeconds:
    DENY
```

The AS should already factor expiration into `active`, yet the RS may add checks per policy especially when caching metadata.

### 16.2. Do not inadvertently extend access with clock skew

A small skew margin may be necessary in some profiles. For tokens with `exp`, do not apply an arbitrarily large skew allowing acceptance long after expiration. When strict security is prioritized, reject when `exp <= now`.

### 16.3. Do not rely on `iat` instead of `exp`

`iat` indicates when the token was issued, **not when it expires**. Do not compute `expiry = iat + arbitraryLifetime` unless the AS–RS contract is explicit and the policy has been tested.

## 17. Caching WebClient introspection: conditional optimization

Every request could make the RS send an HTTP POST to the AS. Caching metadata lowers latency and AS load, but can hold stale `active:true` after token revocation.

### 17.1. Properly scoped cache structure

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

**Do not use raw tokens** as metric labels/log keys. If internal cache keys must involve the raw token, memory and telemetry still need protection; using a keyed HMAC fingerprint reduces token leakage via cache diagnostics.

### 17.2. TTL must not exceed `exp`

```text
remaining = max(
    0,
    expSeconds - trustedNowSeconds - skewMargin
)

positiveTtl = min(configuredMaxTtl, remaining)
```

If `exp` is missing, use a finite TTL per the AS–RS contract or do not cache on sensitive paths. Do not assume active tokens have infinite lifetime.

### 17.3. Revocation and stale allows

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

**RFC 7009** revocation HTTP 200 does not itself prove every RS has evicted cached allows. A **revoke-to-deny SLO** and real testing across multiple replicas are required.

### 17.4. Late active response arriving after deny

```text
T0: AS reads active=true for T.
T1: AS revokes T.
T2: RS receives trusted deny event version=42.
T3: Old active=true WebClient response arrives after T2.

Expected:
  deny marker wins
  old active response must not revive T
```

If events/versions exist from the AS or a trusted control plane, ensure **deny precedence**, idempotency, handling of out-of-order events, and cache fencing. Merely `cache.evict(T)` without considering races may be insufficient.

### 17.5. Do not cache error `Mono`s indefinitely

In Reactor, a cached publisher may store **success, empty, and error signals** depending on the operator. If an error `Mono` from an AS 500 or old caller credential is cached indefinitely, the RS can keep rejecting requests after the dependency recovers. Design separate **TTLs for positive/negative/error**; avoid turning transient exceptions into token state.

## 18. Do not cache domain authorization by token scope alone

A token has `scope=orders.read` yet the user may be removed from the tenant afterward. A cached `SCOPE_orders.read` principal does not prove the user is still allowed to read `ord-123`.

```text
Token gate:
  active, aud, scope, exp

Domain gate:
  subject/client, tenant, object, operation, current ACL/policy
```

**Do not return every order in a tenant just because the scope matches**. Filter data in the service/repository by verified identity and policy.

## 19. DPoP and mTLS: WebClient introspection is not proof of the token holder

### 19.1. DPoP-bound access tokens (RFC 9449)

A token may have:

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

To accept a DPoP request, the RS must also check the client proof:

- DPoP proof JWT signature.
- Public JWK thumbprint matching `cnf.jkt`.
- `htm`/`htu` matching the request.
- `ath` matching the access token.
- Valid and non-replayed `iat`/`jti`.
- Nonce if required by the server.

**The RS's `WebClient` sending POST introspection** only queries the AS; it **does not verify the DPoP proof on the client→RS request**. If the profile requires DPoP and the app only enables opaque introspection, additional validation config/filters per Spring version are needed.

### 19.2. mTLS certificate-bound tokens (RFC 8705)

The AS may return:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

Compare against the thumbprint of the **client certificate authenticated in inbound TLS**. If TLS terminates at a gateway, the RS may only trust verified certificate context over an authenticated trusted hop/gateway identity with header sanitization.

**RS→AS mTLS** for calling introspection and **Client→RS mTLS** for proving the token holder can be **two different certificate/key pairs**. Do not take WebClient's outbound certificate as proof of the token holder.

### 19.3. Do not downgrade sender-constrained tokens to Bearer

If a token requires proof, `active:true` and `SCOPE_orders.read` are not enough. Reject requests missing proof/certificate; do not fall back to `Authorization: Bearer` just for compatibility.

## 20. Securing WebClient filters, logs, and tracing

Custom WebClients are often instrumented with filters:

```java
WebClient.builder()
    .filter((request, next) -> {
        // Logging policy must redact secrets.
        return next.exchange(request);
    })
    .build();
```

This is a useful extension point for metrics but extremely dangerous if developers log raw HTTP requests/responses.

### 20.1. Things you must NEVER log

- RS's `Authorization: Basic ...`.
- `token=...` in the form body.
- Inbound `Authorization: Bearer ...`.
- Refresh tokens, session cookies, DPoP proofs.
- Client private keys, mTLS key/cert secrets.
- Full introspection JSON containing `sub` or sensitive metadata when unneeded.
- Traces with URL queries containing tokens.
- Config dumps/Actuator `/env` containing secrets.

### 20.2. Minimal log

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

Data is illustrative. `callerAlias` and route metadata can also be sensitive and must follow log access policies.

### 20.3. Error paths easily leak secrets

When the AS returns 401, developers often turn on “wire logging” to debug the Basic header. **Basic Base64 is decodable**. Log only the **secret version reference**, safe caller ID, and error class, not credentials.

### 20.4. Minimize response data

If only `sub`, `aud`, `scope`, `exp`, and `cnf` are needed, do not store the entire response with PII in caches/tracing. Select metadata fields per the AS–RS contract and retention requirements.

## 21. Multi-issuer and multi-resource when using WebClient

An Orders RS may trust two ASs:

```text
AS-A: https://auth-a.example/oauth2/introspect
AS-B: https://auth-b.example/oauth2/introspect
```

However, opaque tokens **do not carry an issuer verifiable offline**, so do not:

```java
// PHẢN VÍ DỤ:
String url = request.getHeader("X-Issuer-Url");
webClient.post().uri(url).bodyValue(rawToken);
```

Consequence: sending raw tokens/RS caller secrets to an attacker-controlled host (**SSRF/token exfiltration**).

### 21.1. Trusted routing

Only select endpoints from:

- Configured issuer registry/allowlist.
- Authenticated gateway/service identity.
- Governed route/resource context.
- Tenant context verified per trust contract.

Do not select by client-sent hostnames or a parser reading unverified opaque payloads.

### 21.2. Each AS has separate caller credentials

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

A shared `WebClient` having a **default Basic Authorization header** used for both AS-A and AS-B could leak secret A to B. Use **dedicated per-issuer clients/configs** or attach auth headers per request to pinned URIs.

### 21.3. Caches must separate issuer/resource

Do not treat `active:true` metadata from AS-A as proof for a token at AS-B. Token string collisions, subject collisions, and scope-name collisions must all be prevented via trusted context.

## 22. WebClient and TLS: configuring the proper trust boundary

An outbound HTTPS request may pass through an egress proxy, service mesh, or load balancer. Verify:

1. Where does DNS for the AS endpoint point?
2. At which hop is TLS certificate/hostname verification performed?
3. Is there an HTTP CONNECT proxy or TLS interception?
4. Does the proxy see/log Basic auth and form bodies?
5. Does WebClient follow redirects? Are credentials forwarded outside the AS host?
6. Which client certificate is used if the AS requires mTLS?
7. How are caller credentials loaded/reloaded at runtime?
8. What AS response size/MIME types are permitted?

### 22.1. Do not disable hostname verification

Wrong:

```text
Trust all certificates
Disable hostname validation
Send Basic Authorization and opaque token anyway
```

Connecting over HTTPS without verifying the real AS identity exposes you to MITM and leaks both tokens and client secrets.

### 22.2. Do not put secrets in the URL

Wrong:

```text
https://client:secret@auth.example/oauth2/introspect
https://auth.example/oauth2/introspect?client_secret=SECRET
```

URLs can enter config dumps, logs, and metrics. Use AS-supported client authentication, with secrets from a secret manager.

### 22.3. Do not attach global Basic credentials to a multi-purpose WebClient

Wrong architecture:

```text
Application-wide WebClient:
  default Authorization: Basic orders-rs-secret
  used for AS introspection + arbitrary outbound HTTP URLs
```

An unrelated call can send the secret to another host. **Separate a dedicated WebClient** or control credentials per-request on fixed AS URIs; avoid untrusted redirects/URLs.

## 23. Test the real HTTP contract, not just mock principals

A unit test using `mockOpaqueToken()`/mock principals can bypass WebClient; it only proves Security rules, not that the HTTP POST is right.

At minimum, you need:

1. **Unit tests** for metadata parsers/validators.
2. **HTTP contract tests** for WebClient requests to a mock AS.
3. **Reactive security integration tests** with `WebTestClient`.
4. **End-to-end tests** through gateway/network if production has proxies/meshes.
5. **Revocation/cache tests** to measure the stale-allow window.

### 23.1. Expected request contract

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <TEST_RS_CREDENTIAL>

token=opq_SYNTHETIC_TEST_TOKEN&token_type_hint=access_token
```

Tests verify:

- Method POST.
- Exact configured path/host.
- Form Content-Type.
- Decoded form token **matches the synthetic raw token**.
- Optional hint if the code sends it.
- Caller authentication matches test ID/secret.
- No token in the URL.
- No forwarding of Basic header on redirects.
- Timeout/error semantics.

### 23.2. Test form encoding with special characters

```text
Given raw token:
  opq+abc/def==&suffix

When WebClient introspects it

Then AS mock receives:
  form field "token" exactly equals "opq+abc/def==&suffix"

And URL does not contain token.
```

Opaque tokens can contain characters needing encoding; use a mock AS to inspect the **decoded value**, not just compare raw body strings.

### 23.3. Test active AS response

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

Expected principal has `SCOPE_orders.read`, right audience, and valid expiration. **Do not hardcode a fixed `exp` in tests running against the real clock**; use a fake clock/`Clock.fixed` for stable testing.

### 23.4. `StepVerifier` test

Test structure pseudocode:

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

This test requires a **mock AS HTTP fixture** and configured constructor/settings, not a standalone test method runnable by copying verbatim. `StepVerifier` does not itself confirm WebClient sent form/Basic properly; assertions on the mock server's recorded request are needed.

### 23.5. `WebTestClient` test

```java
webTestClient.get()
    .uri("/api/orders/ord-123")
    .headers(headers ->
        headers.setBearerAuth("opq_SYNTHETIC_TEST_TOKEN")
    )
    .exchange()
    .expectStatus().isOk();
```

200 is expected only if the **mock AS returns an active token, right audience/scope, and the order fixture belongs to the principal**. To test real authentication, go through the WebFlux filter chain and WebClient introspection, without injecting a mock Authentication.

### 23.6. Mock HTTP AS is not production AS

Use synthetic secrets and tokens. Do not send production tokens to WireMock/mock servers/public converter websites. If the mock server runs plaintext HTTP localhost in isolated tests, production code must still **enforce HTTPS** with production config; avoid disabling security checks with a flag that could accidentally be turned on in production.

## 24. Test matrix: custom WebClient introspector

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 01 | Bearer token to protected route | Introspector receives token |
| 02 | Missing Bearer token | Protected route rejects |
| 03 | WebClient sends POST to fixed AS | Contract correct |
| 04 | WebClient sends GET instead of POST | Contract test catches |
| 05 | Form contains `token` | Complies with RFC 7662 |
| 06 | JSON body instead of form-urlencoded | Test blocks |
| 07 | Token contains `+`, `&`, `=` | Form encoder preserves value |
| 08 | Token placed in URL query | Test catches leakage |
| 09 | `token_type_hint` missing | Not automatically treated as invalid unless AS contract requires |
| 10 | Wrong hint `refresh_token` sent | Hint not used as proof of token type |
| 11 | Valid AS Basic caller secret | AS processes request |
| 12 | Wrong AS Basic caller secret | Caller auth fails, no principal created |
| 13 | RS caller lacks permission to introspect | No access granted |
| 14 | WebClient forwards Basic secret to redirected host | Test blocks |
| 15 | Introspection URI comes from client HTTP header | Blocks SSRF |
| 16 | URI uses HTTP in production | Rejects config |
| 17 | Invalid TLS certificate chain | Rejects connection |
| 18 | TLS hostname mismatch | Rejects connection |
| 19 | Proxy logs Basic Authorization header | Redaction test catches |
| 20 | AS returns HTTP 200 + `active:true` | Continues validation |
| 21 | AS returns HTTP 200 + `active:false` | Bad token, deny |
| 22 | AS returns `active:"true"` | Does not coerce to true |
| 23 | AS returns `active:1` | Not treated as boolean true |
| 24 | AS returns missing `active` | Deny |
| 25 | AS returns malformed JSON | No principal created |
| 26 | AS returns empty body | Dependency/protocol error |
| 27 | AS returns oversized response | Bounded memory, deny |
| 28 | AS HTTP 400 | Do not retry indefinitely |
| 29 | AS HTTP 401 | Distinguish caller auth from inactive token |
| 30 | AS HTTP 403 | Do not elevate caller privileges |
| 31 | AS HTTP 429 | Bounded backoff, no fail open |
| 32 | AS HTTP 503 | Fail closed without valid cache |
| 33 | DNS/connection timeout | No principal granted |
| 34 | Mono timeout | Error propagated properly |
| 35 | Infinite `.retry()` enabled | Test catches request storm |
| 36 | 1000 random tokens concurrently | Concurrency/rate limits protect AS |
| 37 | Token with right Orders audience | Continues gate |
| 38 | Token with Billing audience | Orders denies |
| 39 | Token audience string similar to Orders | Exact match denies |
| 40 | Token audience array containing Orders | Proceeds if profile supports |
| 41 | Metadata `aud` missing per mandatory contract | Deny |
| 42 | `scope="orders.read"` | Has `SCOPE_orders.read` |
| 43 | `scope="orders.read orders.write"` | Both right authorities |
| 44 | `scope="orders.readall"` | Does not generate `SCOPE_orders.read` |
| 45 | Scope is a JSON number | Reject or grant no privileges per policy |
| 46 | Scope only has `billing.admin` | Grants no Orders authority |
| 47 | Token active yet missing scope | Blocked from route needing scope |
| 48 | Token missing `sub`, valid `client_id` | Appropriate client-credentials policy |
| 49 | Token missing both `sub` and `client_id` per contract | Deny |
| 50 | Token `exp` just expired | Deny |
| 51 | Token `exp` is milliseconds mistaken for seconds | Schema/clock tests catch |
| 52 | Token `exp` missing per demo contract | Deny |
| 53 | Token `exp` non-integer/overflow Number | Strict metadata test denies |
| 54 | HTTP caller Basic authenticated yet token wrong aud | Deny |
| 55 | Bearer token right scope yet different tenant | Domain policy denies |
| 56 | User token right scope yet object belongs to another user | Domain policy denies |
| 57 | AS revokes T, new introspection active=false | Deny |
| 58 | AS revokes T, stale positive cache | Measure revoke-to-deny |
| 59 | Deny event arrives before old active response | Deny still wins |
| 60 | Cache TTL exceeds `exp` | Reject cache policy |
| 61 | Cache key ignores issuer | Disallow cross-use |
| 62 | Mono cache stores AS 500 error indefinitely | Test catches |
| 63 | AS-B chosen via X-Issuer-Url | Blocks SSRF/exfiltration |
| 64 | Shared WebClient has Basic secret for unrelated host | Does not leak secret |
| 65 | AS caller secret rotates A→B, one pod uses A | Ops alert; fail closed |
| 66 | AS outage + expired cache | No ALLOW |
| 67 | AS outage + fresh cache per documented policy | Handled per policy |
| 68 | WebFlux introspector calls `block()` on event-loop | Test/architecture review blocks |
| 69 | Code calls `subscribe()` and returns fake principal | Security test blocks |
| 70 | `onErrorResume` returns `active:true` | Fail-open test blocks |
| 71 | DPoP token has scope yet missing proof | Deny |
| 72 | DPoP proof `cnf.jkt` mismatch | Deny |
| 73 | DPoP `jti` replay | Anti-replay denies |
| 74 | mTLS-bound token with wrong cert | Deny |
| 75 | RS outbound mTLS cert mistaken for inbound holder cert | Trust-boundary test catches |
| 76 | Signed introspection JWT response RFC 9701 | Verify signature/issuer/audience per profile |
| 77 | Custom introspector parses signed response as JSON | Protocol test blocks |
| 78 | PII metadata logged verbatim | Logging test blocks |
| 79 | Basic header logged in Base64 inside exception | Redaction test blocks |
| 80 | Trace URL contains raw token | Test blocks |
| 81 | Codec buffer smaller than metadata contract | Test determines appropriate limit |
| 82 | WebClient response body read multiple times | Reactive lifecycle test |
| 83 | Request canceled on client disconnect | In-flight call managed properly |
| 84 | Retry 429 exceeds total deadline | Test blocks |
| 85 | Wrong AS content type | Schema/contract policy rejects |
| 86 | API route only `authenticated()` yet needs `orders.read` | Test catches missing scope gate |
| 87 | Missing `@EnableMethodSecurity` | Test catches unexecuted method policy |
| 88 | Spring MVC calls reactive introspector.block() uncontrollably | Architecture/performance review |
| 89 | Spring Security upgrade changes HTTP client/config API | Contract regression test |
| 90 | Mock principal test passes while real HTTP Basic is wrong | AS contract test catches |

The matrix covers **token authentication**, **HTTP contract**, and **authorization**, though this does not mean all checks are already provided by the illustrative implementation. Missing items (such as strict NumericDate parsing, DPoP proofs, mTLS certificate binding, and retry policies) must be implemented as separate components per profile.

## 25. Runbook when WebClient introspection encounters incidents

### 25.1. All requests return 401 after deployment

Check:

1. Does the inbound Bearer token reach the right filter chain?
2. Is the custom `ReactiveOpaqueTokenIntrospector` bean wired?
3. Does the AS URI match the environment, issuer, and resource?
4. Does WebClient send the right Basic caller auth?
5. Are Caller ID/secret fetched from vault/env at the right version?
6. Did the AS return HTTP 401 caller auth or HTTP 200 `active:false`?
7. Is metadata missing `aud`/`exp` per the custom contract?
8. Does the security route use the exact `SCOPE_orders.read`?
9. Does domain policy block the tenant/owner?

**Do not turn on `permitAll` or remove introspection** to fix 401s.

### 25.2. After rotation, only one replica fails

Likely cause: the old pod still holds secret A. Check deployment revision, environment/secret version reference, and caller-auth failures per instance; do not print secrets.

If the AS already disabled A and A was compromised, do not re-enable A just to keep one pod working. Roll out B or handle availability per playbook.

### 25.3. AS 200 yet RS still rejects

Inspect **safe verification outcomes**:

- Is `active` boolean true?
- Does audience match Orders?
- Does `scope` have `orders.read`?
- Is `exp` still valid?
- Are `sub`/`client_id` sufficient per profile?
- Are `SCOPE_` authorities mapped properly?
- Does tenant/order ACL permit it?
- Does sender proof/cert match?

Do not log full production introspection payloads if they contain PII.

### 25.4. AS 5xx/timeouts slow down the entire API

- Measure P95/P99 WebClient latency and QPS.
- Check connection pool, DNS, TLS, proxies.
- Check for token spraying / invalid credentials storms.
- Configure bounded timeouts/concurrency/backoff.
- Cache metadata per TTL/exp/revocation SLO if appropriate.
- Block new requests when verification evidence is lost instead of failing open.
- Separate AS and RS SLOs/health to remediate at the right layer.

### 25.5. Revoked token can still make calls

- Does the AS actually return `active:false` for token T?
- Does a custom cache retain principal/authorities past TTL?
- Did the WebClient request send the right token to the AS?
- Did a stale response overwrite a deny marker?
- Is there a gateway/region/backend bypass?
- Is there a new token on the same grant from a refresh race?
- Does domain policy enforce dynamic permissions outside the token?

Measure **AS-revoke-to-RS-deny latency**, not just revocation endpoint HTTP 200.

### 25.6. Enabled WebClient wiretap to debug and saw tokens in APM

This is a **token leakage incident**. Necessary steps:

1. Stop/mask the source logging raw Authorization/bodies.
2. Restrict access to logs/traces.
3. Revoke leaked tokens per incident scope if needed.
4. Rotate the RS caller secret if Basic credentials leaked.
5. Verify the new source stops leaking.
6. Investigate misuse and store evidence in a protected area.
7. Add regression tests for success/error paths.

## 26. Step-by-step practice workflow

Assume:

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

### Step 1 — Configure AS properly

Declare a fixed HTTPS URI, caller ID, and secret reference. Do not put real client secrets into Git.

### Step 2 — Enable WebFlux Resource Server

Add WebFlux and OAuth Resource Server starters. Use `SecurityWebFilterChain` with `opaqueToken(...introspector(...))`.

### Step 3 — Create a dedicated WebClient

Enforce TLS trust, timeouts, response size, and no credential forwarding. Do not use a global WebClient with a default Basic header for all hosts.

### Step 4 — Build POST form

Send:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <TEST_RS_CREDENTIAL>

token=opq_SYNTHETIC_TEST_TOKEN
```

Test that the decoded body matches the token and no token is in the URL.

### Step 5 — Validate `active`

AS returns:

```json
{"active": false}
```

**Expected:** token is rejected, no principal created.

### Step 6 — Validate audience/scope

AS returns:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

**Expected:** `SCOPE_orders.read` is mapped and the route evaluates domain policy next. Set the fake clock to match the fixture's `exp`.

### Step 7 — Negative test wrong audience

Change `aud` to Billing while keeping scope `orders.read`. **Expected: DENY**.

### Step 8 — Negative test AS timeout

Mock AS does not respond. `Mono.timeout`/transport timeout must emit an error; **do not create a principal**.

### Step 9 — Negative test credential rotation

AS rejects secret A. RS must not grant access, and metrics distinguish **caller auth failure** from invalid token. After rolling out B, verify all replicas.

### Step 10 — Revocation/cache test

AS initially returns active=true, then commits revoke and returns active=false. If cached, verify TTL/deny overlay/revoke-to-deny.

### Step 11 — Test owner/tenant

Token has right scope/aud yet the order belongs to another tenant. Domain service must **DENY**, returning no data.

### Step 12 — Test secret redaction

Verify AS 401/5xx, WebClient timeouts, and JSON errors **do not print raw tokens, Basic headers, client secrets, or sensitive metadata**.

## 27. Production deployment checklist

1. **Choose the right stack:** reactive WebFlux uses `ReactiveOpaqueTokenIntrospector`.
2. **Prefer built-in introspector** if RFC 7662 contract fits; customize only when needed.
3. **Use a dedicated WebClient** or control credentials per request to a pinned AS URI.
4. **Send HTTPS POST** with `application/x-www-form-urlencoded`.
5. **Use `BodyInserters.fromFormData`** to encode tokens accurately.
6. **Do not send tokens in query URLs** or to client-selected endpoints.
7. **Authenticate the RS caller to the AS** using a supported method.
8. **Manage secrets in a secret manager/vault**, with rotation/ACLs.
9. **Verify Basic encoding per OAuth contract**, especially special characters.
10. **Do not disable TLS hostname/certificate verification**.
11. **Do not forward Authorization/secrets on redirects to other hosts**.
12. **Do not use a WebClient with a default Basic header to call arbitrary hosts**.
13. **Do not call `block()` on the reactive event loop**.
14. **Do not call `subscribe()` manually and return a fake principal**.
15. **Require `active` to be boolean true**; HTTP 200 is not enough.
16. **Check audience matches the RS**, no prefix matching.
17. **Map exact scopes from verified metadata** into `SCOPE_*`.
18. **Do not default to admin/roles** if the response lacks scopes.
19. **Enforce expiration policy and validate NumericDate per contract**.
20. **Distinguish user tokens from client credentials tokens**.
21. **Check object/tenant ownership** after the scope gate.
22. **DPoP/mTLS must have separate proof validation** when required by token profile.
23. **Set connect/response/reactive timeouts and bounded buffers**.
24. **Have connection pools, bulkheads, and rate limiting** against introspection storms.
25. **Retry only transient errors, bounded with backoff**.
26. **AS 401/403/429/5xx must not become `active:true`**.
27. **Separate dependency errors and token-invalid errors** for metrics/responses.
28. **Do not cache positive metadata past `exp`** or past the revoke-to-deny SLO.
29. **Have invalidation/deny overlays** when rapid revocation is needed.
30. **Do not let stale active responses overwrite newer denies**.
31. **Cache keys isolate issuer/resource/caller context**.
32. **Do not cache error signals indefinitely**.
33. **Do not log raw tokens, Basic headers, secrets, and PII** on any HTTP paths.
34. **Have HTTP mock AS contract tests**, not just mock principals.
35. **Use `StepVerifier` and `WebTestClient`** to test the reactive flow properly.
36. **Test multi-region, egress proxies, and TLS trust** in a production-like environment.
37. **Cross-check Spring Security/WebClient APIs against the version in use**.
38. **Have runbooks for AS outages, secret compromises, and token leakage**.
39. **Track latency/error/cache/revoke-to-deny metrics** without raw token labels.
40. **Do not equate a working custom HTTP client with completed security QA**.

**Conclusion:** **“Calling via WebClient” in a custom introspector** is the step of building an **RFC 7662 introspection request** from a Spring Resource Server to an Authorization Server in the reactive model: **HTTPS POST**, form field `token`, dedicated RS caller authentication, and JSON response. `ReactiveOpaqueTokenIntrospector` provides the proper extension point to receive that result, verify `active`/audience/expiration, and map scopes to Spring authorities. Making a successful HTTP call **does not itself prove the token is allowed to access the API**; object/tenant authorization, sender constraints, caching/revocation, and fail-closed policies remain architectural responsibilities. When implementing, avoid `block()` on the event loop, avoid sending credentials to untrusted URIs, bound timeouts/retries, and test the **real HTTP contract** instead of testing only mock principals.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth actors, client authentication, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer tokens in requests to the Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** POST form `token`, optional `token_type_hint`, protected endpoint, and JSON `active`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens prior to expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client mTLS and certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, proofs, and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for protecting tokens and grants.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection JWT profile.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server / Opaque Token:** `ReactiveOpaqueTokenIntrospector` and SecurityWebFilterChain.
- **Spring Security Reference — OAuth 2.0 Resource Server:** Bearer token authentication, authority mapping, and AS introspection.
- **Spring Framework Reference — WebClient:** form bodies, `retrieve()`, `exchangeToMono()`, error handling, and codecs.
- **Project Reactor Reference:** `Mono`, timeouts, backpressure, cancellation, and reactive errors.
- **Spring Boot Reference — WebFlux and Resource Server Configuration:** dependencies and runtime configuration.
- **OWASP API Security Top 10:** object-level authorization and API controls.
- **OWASP Logging Cheat Sheet:** credential redaction in logs/traces.
- **OWASP Secrets Management Cheat Sheet:** client secret lifecycle and rotation.
