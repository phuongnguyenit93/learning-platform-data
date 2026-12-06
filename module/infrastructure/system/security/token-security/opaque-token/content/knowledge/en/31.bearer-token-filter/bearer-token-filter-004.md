# Custom Resolver

In a Spring Boot API protected by **OAuth 2.0 opaque access tokens**, requests usually carry:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SAMPLE_ACCESS_TOKEN
```

Spring Security needs to **locate the exact access token string in the HTTP request** before knowing where to verify that string. The part responsible for this is **`BearerTokenResolver`**, used inside the processing flow of **`BearerTokenAuthenticationFilter`**. After the token is extracted, the **Resource Server opaque token** mechanism passes the token to **`OpaqueTokenIntrospector`** to query the Authorization Server (AS) via **RFC 7662 Token Introspection**.

The **"Custom Resolver"** lesson, belonging to the **Bearer token filter** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, explains how to change or extend **how tokens are extracted from an HTTP request** while preserving the security principles of OAuth 2.0 Bearer Token Usage (**RFC 6750**). The lesson connects this topic to checking scopes, audience, expiration, revocation, caching, fail closed, gateways/proxies, and sender-constrained tokens.

**Example environment:** Spring Boot 3.x, Spring Security 6.x, Java 17+, Servlet/Spring MVC. API names may vary across versions; snippets labeled *pseudocode* are not complete implementations. For WebFlux, corresponding reactive APIs are needed; do not use a servlet resolver directly.

> **Important rule:** `BearerTokenResolver` **only determines which credential is being presented**. It **does not check** whether the token is still `active`, has the right `aud` or `scope`, has been revoked, or which tenant it was issued for. A safe custom resolver must preserve the **trust boundary** between the untrusted HTTP request and **token authentication** performed by Spring Security in the next step.

## 1. Why distinguish resolver, filter, and introspector?

An application may have **Bearer token extraction**, **Opaque Token Introspection**, and **authorization policy**. These are three distinct responsibilities.

| Component | Receives input | Main responsibility | Not responsible by default |
| --- | --- | --- | --- |
| **`BearerTokenResolver`** | `HttpServletRequest` | Find the exact raw Bearer token in the request | Verifying signature, `active`, `scope`, `aud` |
| **`BearerTokenAuthenticationFilter`** | HTTP request, resolver, and authentication manager | Initiate the Bearer authentication process | Defining all domain authorization |
| **`OpaqueTokenIntrospector`** | Raw token string | Query the AS/trusted delegate for principal metadata | Knowing which order belongs to which user/tenant |
| **`SecurityFilterChain`** | HTTP route/method | Coordinate filters, authentication, and access rules | Inferring all scopes/business permissions on its own |
| **`AuthorizationFilter`/method security** | `Authentication`/authorities | Check URL/method policy | Checking all object permissions if unconfigured |
| **Domain authorization service** | Principal, resource, action, tenant | Check owner/tenant/ACL | Replacing token authentication |

If you write a custom resolver returning the string `opq_123`, Spring Security **does not yet know** whether `opq_123` is valid. It only knows this is a **credential candidate** that requires verification.

### 1.1. Spring Security Servlet flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant M as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders Service

    C->>F: Authorization: Bearer T
    F->>R: resolve(request)
    R-->>F: T / null / authentication error
    alt token missing
        F->>F: Continue filter chain without Bearer Authentication
    else candidate token T
        F->>M: BearerTokenAuthenticationToken(T)
        M->>I: introspect(T)
        I->>AS: HTTPS POST /introspect
        AS-->>I: active, aud, scope, exp, cnf...
        I-->>M: Verified principal / error
        M-->>F: Authentication
        F->>F: Establish SecurityContext
    end
    F->>API: Continue authorization path
    API->>API: Scope + tenant + object policy
    API-->>C: Response hoặc 401/403
```

When **no token is present**, the resolver typically returns `null`. The filter continues the chain; a **protected route** will be blocked by security policy if no other valid form of authentication exists. Thus `null` **does not automatically mean the request is permitted**.

### 1.2. A resolver is not an OAuth client

`BearerTokenResolver` does not obtain tokens from the AS itself; nor does it manage the client's `refresh_token` or `client_secret`. In an opaque-token architecture, the RS **introspects** the extracted token using the **RS's own credentials**, usually `client-id` and `client-secret` for introspection.

```text
Client -> RS:
  Authorization: Bearer <access token T>

RS -> AS:
  Authorization: Basic <RS introspection caller credentials>
  token=<access token T>
```

Do not let the resolver extract the RS's Basic credentials or take a browser's `refresh_token` and treat it as an access token.

## 2. RFC 6750: where is the token presented?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** describes three ways to pass a Bearer access token. They are **not equivalent in security**.

| Transmission method | Example | Assessment |
| --- | --- | --- |
| **HTTP Authorization header** | `Authorization: Bearer T` | **Preferred** |
| **Form-encoded body** | `access_token=T` in POST body per RFC conditions | Only use with justification/contract; logging and compatibility risks |
| **URI query parameter** | `?access_token=T` | **Not recommended** due to leaks in logs, URL history, referrer, and analytics |

### 2.1. Authorization header — the standard way

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_EXAMPLE_TOKEN
```

Spring Security Resource Server typically uses `DefaultBearerTokenResolver` to handle this method.

### 2.2. Form-encoded body — only when conditions are met

```http
POST /api/legacy-operation HTTP/1.1
Host: api.orders.example
Content-Type: application/x-www-form-urlencoded

access_token=opq_EXAMPLE_TOKEN&action=preview
```

RFC 6750 restricts the body method with conditions such as a form-encoded body, an appropriate HTTP method, and not passing tokens in multiple locations in one request.

**Do not turn every JSON body, multipart upload, or GET body into an allowed carrier for access tokens** just for "compatibility". Tokens in bodies can also be logged by frameworks/APMs, and not all HTTP clients handle this method consistently.

### 2.3. URI query parameter — should be avoided

```http
GET /api/orders/ord-123?access_token=opq_SECRET HTTP/1.1
Host: api.orders.example
```

Tokens can appear in:

- Browser history and bookmarks.
- CDN/gateway/reverse proxy access logs.
- APMs and error trackers.
- HTTP request tracing and metric labels.
- Screenshots, copied URLs, or tickets.
- Referrer and URL forwarding paths depending on context.

**Do not enable query-token support just to make a poorly written frontend work.** Fix the client to use `Authorization: Bearer`.

### 2.4. A single request must not present multiple token methods

RFC 6750 stipulates that clients **must not use more than one method to transmit an access token in the same request**.

Example that must be rejected:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer opq_TOKEN_A
Content-Type: application/x-www-form-urlencoded

access_token=opq_TOKEN_B&action=create
```

If the server arbitrarily picks token A or B, gateways/proxies/backends may **interpret differently** the identity and permissions. A custom resolver must not try to be "clever" by choosing the more privileged token, the last token, or the token that looks valid.

## 3. What does `DefaultBearerTokenResolver` do?

In Spring Security Servlet, two key APIs are:

- `org.springframework.security.oauth2.server.resource.web.BearerTokenResolver`.
- `org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver`.

The interface means:

```java
public interface BearerTokenResolver {
    String resolve(jakarta.servlet.http.HttpServletRequest request);
}
```

Outcomes:

| `resolve(request)` result | Meaning |
| --- | --- |
| **`String token`** | There is an access-token candidate to pass to the authentication manager |
| **`null`** | No Bearer token found on the configured channel |
| **`OAuth2AuthenticationException`** | The request has a Bearer credential/syntax error or conflict that must be rejected |

**The resolver does not return `Authentication`, `OAuth2AuthenticatedPrincipal`, or a list of scopes.** Those objects belong to the subsequent verification phase.

### 3.1. Safe defaults

In standard configuration, `DefaultBearerTokenResolver` looks for the token in **`Authorization: Bearer ...`**. Support for **form body** and **URI query parameter** must be enabled explicitly if the application genuinely needs it.

An application using only the standard header **does not need to create a custom resolver**. Customizing without a specific requirement does not make the system safer.

### 3.2. Configuration methods

| Common API | Effect | Notes |
| --- | --- | --- |
| `setAllowFormEncodedBodyParameter(boolean)` | Enable/disable form body `access_token` | Typically `false` by default; only enable per RFC/policy |
| `setAllowUriQueryParameter(boolean)` | Enable/disable `?access_token=...` | Typically `false` by default; should stay off |
| `setBearerTokenHeaderName(String)` | Change the header read instead of `Authorization` | Only safe with sources/headers that have a clear trust boundary |

Verify each API against the **project's Spring Security version** before putting it into production.

### 3.3. Explicitly keeping header-only

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver headerOnlyBearerTokenResolver() {
    DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);

    return resolver;
}
```

This is an example bean to place in an application `@Configuration`. With a header-only policy, **ordinary default configuration is already sufficient**. Writing explicit configuration is useful when a team wants to ensure policy does not silently change when migrating away from legacy support.

## 4. Basic opaque-token Resource Server configuration

A Spring MVC/Spring Boot application with Maven dependencies:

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
</dependencies>
```

And `application.yml`:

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

**`client-secret` here is the RS → AS credential for calling introspection**, not the client's Bearer token in `Authorization`.

### 4.1. Default SecurityFilterChain using the Bearer filter

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ minh họa API Bearer stateless.
            // BFF/cookie-based app phải đánh giá CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

This configuration enables an **opaque-token Resource Server**, not JWT signature verification.

**Note:** The snippet does not yet implement full **audience validation** and **object/tenant authorization**. Those steps remain mandatory per the API contract.

## 5. When is a custom resolver truly needed?

Do not customize merely because the framework allows it. Legitimate requirements include:

1. **Rejecting multiple `Authorization` headers** right at token extraction to avoid proxy/container ambiguity.
2. **Gateway migration phase**: accepting tokens from an internal header, but only when requests are forwarded by an **authenticated** gateway.
3. **Per-endpoint token source policy**: accepting only one defined credential source and rejecting others.
4. **Standardizing token-extraction error handling** with the API contract without returning overly sensitive details.
5. **Input size/format restrictions** before causing introspection load, if done properly without breaking RFCs.
6. **Controlled legacy client integration** during a transition period, without opening the whole system to query tokens.

### 5.1. Security requirements before writing a custom resolver

| Question | Decision to document |
| --- | --- |
| Which header does the token come from? | Standard header or specific internal-only header |
| Who can set that header? | Internet clients or an authenticated gateway? |
| Are form/query accepted? | No by default |
| Can two tokens be present in the same request? | **No**; reject ambiguity |
| What if the token is malformed? | Authentication error; do not pull a token from another source to "rescue" it |
| What if there is no token? | `null`; protected routes remain guarded by authorization rules |
| What if the gateway cannot authenticate the source? | Do not use an internal header |
| What if AS introspection errors? | Resolver does not fall back to `active:true` |
| Are tokens logged? | **No** |
| Is DPoP/mTLS used? | Proof must be verified at the proper layer, not relying on the resolver alone |

### 5.2. Important invariants

```text
resolver output = zero or one candidate token

never:
  two conflicting token sources
  token chosen by "highest scope"
  token promoted to authenticated principal without verification
  token extracted from untrusted identity header
  credential silently downgraded when a validation step fails
```

If a custom resolver is only meant to skip invalid tokens or AS outages, that is **not a legitimate use case**.

## 6. Example 1 — Resolver rejecting multiple Authorization headers

In practice, reverse proxies, servlet containers, and HTTP libraries may handle duplicate headers differently. An explicit policy can reject requests sending **multiple `Authorization` fields**, instead of picking one inconsistently.

### 6.1. Java implementation

```java
package example.security;

import java.util.Enumeration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

/**
 * Chỉ nhận Bearer token từ Authorization header.
 * Từ chối duplicate Authorization headers trước khi parse.
 */
public final class StrictHeaderBearerTokenResolver
        implements BearerTokenResolver {

    private final DefaultBearerTokenResolver delegate =
            new DefaultBearerTokenResolver();

    public StrictHeaderBearerTokenResolver() {
        delegate.setAllowFormEncodedBodyParameter(false);
        delegate.setAllowUriQueryParameter(false);
    }

    @Override
    public String resolve(HttpServletRequest request) {
        if (headerCount(request, HttpHeaders.AUTHORIZATION) > 1) {
            throw invalidRequest(
                "Multiple Authorization headers are not allowed"
            );
        }

        return delegate.resolve(request);
    }

    private static int headerCount(
            HttpServletRequest request,
            String headerName
    ) {
        Enumeration<String> headers = request.getHeaders(headerName);
        int count = 0;

        while (headers != null && headers.hasMoreElements()) {
            headers.nextElement();
            count++;
        }

        return count;
    }

    private static OAuth2AuthenticationException invalidRequest(
            String description
    ) {
        return new OAuth2AuthenticationException(
            new OAuth2Error(
                "invalid_request",
                description,
                "https://datatracker.ietf.org/doc/html/rfc6750#section-3.1"
            )
        );
    }
}
```

**Strengths:**

- Delegates standard Bearer syntax handling to `DefaultBearerTokenResolver` instead of writing custom regex.
- Does not accept tokens from form/query.
- Returns an authentication error when multiple `Authorization` headers are present.
- Does not log raw tokens.
- Does not create `Authentication`; only returns the raw token for the filter/introspector to process.

**Limitations:** Some proxies/containers may **merge multiple headers into one string** before the Servlet sees them. In that case, checking `headerCount` sees only one header. **Gateway/ingress must still block or canonicalize duplicate credentials**, and testing over the real network path—not just `MockMvc`—is required.

### 6.2. Do not parse Bearer manually using `split(" ")`

Counter-example:

```java
// Không dùng:
String token = request.getHeader("Authorization").split(" ")[1];
```

Risks:

- Null/empty headers cause runtime errors.
- Does not check the authentication scheme.
- Does not constrain valid token characters.
- Multiple whitespaces/inconsistent syntax.
- Duplicate headers are not handled.
- A token in a Basic header could be extracted by mistake.
- A malformed token could go straight to AS introspection unnecessarily.

Prefer using `DefaultBearerTokenResolver` as a delegate when you only need stricter rules.

## 7. Wiring a custom resolver into `HttpSecurity`

Example bean and `SecurityFilterChain` using a custom resolver:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class StrictBearerSecurityConfiguration {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        return new StrictHeaderBearerTokenResolver();
    }

    @Bean
    SecurityFilterChain apiFilterChain(
            HttpSecurity http,
            BearerTokenResolver resolver
    ) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(resolver)
                .opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**This example is an alternative to the `SecurityFilterChain` in section 4**, not a requirement to register two chains with overlapping matchers. Choose one consistent configuration.

### 7.1. Why configure the resolver under `oauth2ResourceServer`?

`BearerTokenResolver` relates to token extraction in the **Resource Server authentication flow**. When configured via:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2
        .bearerTokenResolver(resolver)
        .opaqueToken(withDefaults())
)
```

Spring Security uses that resolver in the Bearer filter for the corresponding chain. `OpaqueTokenIntrospector` still operates independently after the token is extracted.

### 7.2. A custom bean is not necessarily used by every chain

An application with multiple `SecurityFilterChain`s:

- API chain using opaque tokens.
- Browser session chain using form login.
- Admin chain using mTLS or special policy.

Attaching a resolver to the **API chain** does not mean it automatically applies to every other chain. Check matchers/`@Order` and potential bypass paths. Do not assume that because a resolver bean exists, all endpoints are protected.

### 7.3. Creating a bean does not replace `AuthenticationManager`

A custom resolver returning `String token` does not give Spring Security an `OAuth2AuthenticatedPrincipal`. You still have to enable `opaqueToken(...)` and configure valid **AS introspection**, or use JWT mechanisms if your API actually accepts JWTs.

## 8. Example 2 — Internal header when passing through a trusted gateway

Some architectures have an **API gateway** that receives `Authorization` from the client and forwards the credential to the backend via another header, such as `X-Internal-Authorization`. This is a **sensitive trust boundary**: if the backend can be called directly, an attacker can inject that header themselves.

### 8.1. Architecturally sound flow

```mermaid
flowchart LR
    B["Client / Internet"] -->|"Authorization: Bearer T"| G["Gateway"]
    G -->|"Authenticated and authorized<br/>internal channel"| R["Spring Resource Server"]
    G -.->|"X-Internal-Authorization: Bearer T"| R
    X["Direct attacker"] -.->|"Forged X-Internal-Authorization"| R
    R -->|"Introspection T"| A["Authorization Server"]
```

**Conditions that must hold before trusting an internal header:**

1. The Gateway **strips or overwrites** internal headers sent by clients from the Internet.
2. Gateway→backend has **service authentication/integrity**, such as proper mTLS.
3. The backend has no unprotected public/direct bypass path.
4. Server-side middleware **has authenticated the gateway identity** before the resolver runs.
5. The resolver **does not infer a trusted gateway** solely from `X-Forwarded-For` or `request.getRemoteAddr()` when the proxy chain is uncontrolled.
6. When both `Authorization` and the internal header carry tokens, the request is **rejected**, not chosen arbitrarily.
7. Tokens from the internal header must still undergo normal **introspection and audience/scope/domain validation**.

### 8.2. Why changing only the header name is dangerous

Technically supported by Spring Security:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setBearerTokenHeaderName("X-Internal-Authorization");
```

If the backend accepts this header from any HTTP caller, an attacker can **forge the header via a bypass path**. Renaming the header **does not** authenticate the gateway.

**A trust contract outside the resolver is needed**: mTLS/mesh identity, network policy, header sanitization, and a verified flag created inside the server after checking the source.

### 8.3. Sample custom resolver for a migration phase

The example below accepts a token from `Authorization` **or** an internal header, but only accepts the internal header when a server-side component has authenticated the gateway and set the `verifiedGatewayIdentity` request attribute.

```java
package example.security;

import java.util.Enumeration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

/**
 * Chỉ dành cho gateway migration có trust boundary được enforce.
 */
public final class TrustedGatewayBearerTokenResolver
        implements BearerTokenResolver {

    private static final String INTERNAL_HEADER =
            "X-Internal-Authorization";
    private static final String VERIFIED_GATEWAY_ATTRIBUTE =
            "verifiedGatewayIdentity";

    private final DefaultBearerTokenResolver standard =
            new DefaultBearerTokenResolver();

    private final DefaultBearerTokenResolver internal =
            new DefaultBearerTokenResolver();

    public TrustedGatewayBearerTokenResolver() {
        standard.setAllowFormEncodedBodyParameter(false);
        standard.setAllowUriQueryParameter(false);

        internal.setBearerTokenHeaderName(INTERNAL_HEADER);
        internal.setAllowFormEncodedBodyParameter(false);
        internal.setAllowUriQueryParameter(false);
    }

    @Override
    public String resolve(HttpServletRequest request) {
        int standardHeaders =
                countHeaders(request, HttpHeaders.AUTHORIZATION);
        int internalHeaders =
                countHeaders(request, INTERNAL_HEADER);

        if (standardHeaders > 1 || internalHeaders > 1) {
            throw invalidRequest("Duplicate credential headers");
        }

        if (internalHeaders > 0 && !Boolean.TRUE.equals(
                request.getAttribute(VERIFIED_GATEWAY_ATTRIBUTE))) {
            throw invalidRequest("Untrusted internal credential header");
        }

        String fromStandard = standard.resolve(request);
        String fromInternal = internal.resolve(request);

        if (fromStandard != null && fromInternal != null) {
            throw invalidRequest("Multiple bearer token sources");
        }

        return fromStandard != null ? fromStandard : fromInternal;
    }

    private static int countHeaders(
            HttpServletRequest request, String name
    ) {
        Enumeration<String> headers = request.getHeaders(name);
        int count = 0;
        while (headers != null && headers.hasMoreElements()) {
            headers.nextElement();
            count++;
        }
        return count;
    }

    private static OAuth2AuthenticationException invalidRequest(
            String description
    ) {
        return new OAuth2AuthenticationException(
            new OAuth2Error(
                "invalid_request",
                description,
                "https://datatracker.ietf.org/doc/html/rfc6750#section-3.1"
            )
        );
    }
}
```

**Important:** This code **does not authenticate the gateway itself** and does not create the request attribute itself. Without a **tested** filter/middleware authenticating the gateway via mTLS/service identity, running **before** `BearerTokenAuthenticationFilter`, and only then setting `verifiedGatewayIdentity=true`, the internal header must be rejected.

Do not derive the flag from a client header:

```java
// PHẢN VÍ DỤ: client Internet có thể tự khai header.
request.setAttribute(
    "verifiedGatewayIdentity",
    "true".equals(request.getHeader("X-Gateway-Verified"))
);
```

This **does not authenticate the gateway**. Only server-side attestation from a trusted source can establish that state.

### 8.4. Standard path and internal path must not coexist indefinitely

A custom migration resolver increases the attack surface. Establish:

- Owner and migration deadline.
- List of routes/clients permitted to use the internal header.
- Metrics counting token sources **without logging token values**.
- Tests for direct-backend spoofing and duplicate sources.
- Procedure to remove the internal header after migration.
- Do not maintain two transmission methods once no longer needed.

### 8.5. An internal header is not verified identity

If the gateway forwards a **raw token**, the backend must still **introspect/validate** the token per the Resource Server model. If the gateway forwards a **verified principal context** instead of a token, that is a different architecture: the integrity/origin of the context must be verified and policy enforcement clearly defined. **Do not treat a custom header as proof of identity just because its name starts with `X-Verified-`.**

## 9. Cases where a custom Bearer token resolver should not be used

Some goals are commonly placed at the wrong layer.

### 9.1. Do not use a resolver to verify `scope`

Wrong:

```text
if token.startsWith("admin_"):
    return authenticationWithAdminRole()
```

An opaque token has no contract containing roles in a prefix. The token must go through AS introspection and policy. The resolver only returns a string; any claim or authority elevated from the request without verification carries a **privilege escalation** risk.

### 9.2. Do not use a resolver to choose the Authorization Server from the token

Wrong:

```text
issuerUrl = request.header("X-Issuer")
token = resolver.resolve(request)
POST issuerUrl + "/introspect" token=token
```

If the issuer URL is controlled by the client, the RS could **send raw Bearer tokens and introspection credentials to a fake AS**. Select the endpoint/issuer via a trusted registry, route configuration, or an authenticated multi-tenant mechanism.

### 9.3. Do not use a resolver to refresh tokens

`refresh_token` is used at the token endpoint in OAuth flows. The Resource Server should not extract an RT from a cookie/query on its own to exchange for a token when a request lacks a Bearer access token. Doing so mixes client and RS responsibilities and risks credential leakage and confused deputy issues.

### 9.4. Do not use a resolver to work around an AS outage

Wrong:

```text
if AS is down:
    resolver returns "trusted-local-token"
    bypass introspection
```

The resolver must not manufacture fake tokens to make authentication pass. When the AS cannot verify and there is no valid cache, **fail closed**.

### 9.5. Do not use a resolver to accept JWT, opaque, and session through one ambiguous path

JWT verification, opaque introspection, and cookie session authentication are different mechanisms. An app needing multiple mechanisms must configure corresponding **security chains and authentication managers/trust profiles**; do not guess based on header name or token length.

## 10. Rejecting duplicate credentials and canonicalization

Duplicate credentials can appear in several forms.

### 10.1. Two Authorization headers

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_A
Authorization: Bearer opq_B
```

Depending on the proxy/container, the backend may see two header values or one merged value. There must be policies at **ingress** and in the **resolver** so different systems do not pick different tokens.

### 10.2. One header containing two values

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_A, Bearer opq_B
```

This is not a valid single Bearer token under standard usage. Do not take the part before or after the comma and try to authenticate it.

### 10.3. Tokens in both header and query

```http
GET /api/orders?access_token=opq_B HTTP/1.1
Authorization: Bearer opq_A
```

In header-only mode, `DefaultBearerTokenResolver` typically **ignores the query token** if the query option is off. However, the system should still have an **edge policy** rejecting or scrubbing query credentials because tokens in URLs carry leakage risks even when the backend ignores them.

If enabling query/form support for migration, a custom resolver or framework must **reject cases with simultaneous multiple methods**, never silently picking a token.

### 10.4. Credential conflicts with Basic, cookies, and API keys

A request may contain:

```http
Authorization: Basic <basic-credentials>
Cookie: session=...
X-Api-Key: ...
```

`BearerTokenResolver` does not by itself decide how all authentication mechanisms coordinate. If the API only allows Bearer, the route/filter chain should enforce the right scheme. If the app supports sessions and Bearer in parallel, a clear architecture for **principal precedence, CSRF, and authorization consistency** is required.

**Do not let a request carry cookie user A and Bearer user B where the system picks a principal via an unpredictable filter order.**

## 11. Why is a token in a Cookie not equivalent to a Bearer header?

Sometimes developers want a custom resolver to read:

```http
Cookie: access_token=opq_T
```

The common reason is that browsers send cookies automatically. However, **browsers automatically attaching cookies to requests** leads to the **CSRF** threat model, unlike tokens intentionally placed in the Authorization header by JavaScript or an OAuth client.

### 11.1. A custom cookie resolver must address many issues

- Appropriate `Secure`, `HttpOnly`, `SameSite` cookie attributes.
- CSRF protection for state-changing requests.
- Session fixation and invalidation.
- Token leakage if Cookies are logged or sent across domains/paths.
- Rules when both an Authorization header and a cookie carry tokens.
- CORS is not authentication and not full CSRF protection.
- Token refresh/logout and AS revocation state.
- Browser XSS can still call APIs using the cookie session even if JS cannot read the value directly.

### 11.2. BFF is often a more suitable choice

In **Backend for Frontend (BFF)**:

```text
Browser:
  HttpOnly session cookie

BFF:
  Session store -> OAuth access/refresh tokens

BFF -> Resource Server:
  Authorization: Bearer opaque access token
```

In that model, **session cookie authentication belongs to the BFF**, while the Resource Server still uses the standard Bearer header. There is no need to turn `BearerTokenResolver` into a session-cookie parser just to serve browsers.

## 12. `DefaultBearerTokenResolver` and body/query toggles

Spring Security provides options to support legacy clients.

### 12.1. Intentionally enabling form-encoded body

```java
DefaultBearerTokenResolver resolver =
        new DefaultBearerTokenResolver();

resolver.setAllowFormEncodedBodyParameter(true);
resolver.setAllowUriQueryParameter(false);
```

Only use when a client/endpoint **genuinely requires it** and security review approves:

- Appropriate HTTP method/content type.
- Token does not simultaneously appear in header/query.
- Request bodies containing tokens are not logged.
- Multipart/JSON bodies are not misinterpreted.
- CSRF and browser credential behavior are evaluated.
- A migration plan back to the Authorization header exists.
- Framework/container handling of body parsing and form data is properly tested.

**Do not treat this as a default recommended configuration.**

### 12.2. Enabling URI query parameter — an anti-pattern to recognize

At the API level:

```java
// KHÔNG KHUYẾN NGHỊ cho production mới.
resolver.setAllowUriQueryParameter(true);
```

This increases token leakage risk. If a legacy system is forced to maintain compatibility short-term, there must be route/client restrictions, log redaction, suitable cache-control, a migration deadline, and a security assessment. **Do not open query tokens for the entire API.**

### 12.3. Body/query is transport, not token validation

Even when the resolver extracts `access_token=...` from a form body, Spring Security must still introspect the opaque token via the AS and check policies. Do not use the validity of the token's placement to infer that the token is active.

## 13. Error handling: should the resolver return `null` or throw an exception?

This is one of the most important decisions when writing a resolver.

| Situation | Reasonable handling | Consequence |
| --- | --- | --- |
| No Bearer credential on allowed channel | Return `null` | Filter continues; protected route may return 401 |
| Bearer scheme present with malformed token | Throw authentication exception | Request is blocked rather than treated as having no credential |
| Two Authorization headers | Throw `invalid_request` | No ambiguous token selection |
| Both standard and internal headers have tokens | Throw `invalid_request` | Prevents credential confusion |
| Internal header from unauthenticated caller | Throw authentication exception | Blocks gateway spoofing |
| Syntactically valid token but AS returns inactive | Resolver returns token; introspector rejects | Preserves separation of concerns |
| AS timeout | Resolver does not handle; introspection layer fails closed | No fake principal created |

### 13.1. Do not hide a malformed Bearer token by returning null

Wrong example:

```java
// PHẢN VÍ DỤ:
try {
    return delegate.resolve(request);
} catch (Exception ex) {
    return null; // Ẩn lỗi Bearer và có thể rơi sang cơ chế khác.
}
```

If a request attempts to present a credential but it is malformed, turning it into "no token" can cause **another session/cookie authentication** to be used instead, making the application pick a principal unpredictably.

Preserve authentication errors when a token source is presented improperly or causes ambiguity; do not "fall back" to another credential without an explicit contract.

### 13.2. OAuth Bearer errors per RFC 6750

Common error codes:

- `invalid_request`: token request is malformed or uses multiple transmission methods against rules.
- `invalid_token`: token is expired, revoked, malformed per validation, or invalid.
- `insufficient_scope`: authenticated token lacks sufficient required scope.

Examples:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Actual HTTP status codes depend on error handling/filter chain and profile**; do not hardcode assumptions that every `OAuth2AuthenticationException` automatically returns 400/401/403 without integration tests.

## 14. Resolver and `OpaqueTokenIntrospector` process differently

An **opaque token** is typically verified:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "sub": "user-42",
  "client_id": "dashboard-app",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

The resolver only hands the string `opq_EXAMPLE_ACCESS_TOKEN` to the authentication flow. **`OpaqueTokenIntrospector`** is responsible for retrieving AS-verified metadata. Yet the RS may still need custom validation per the AS–RS contract.

### 14.1. `active` is a boolean, not HTTP 200

Per RFC 7662:

```json
{
  "active": false
}
```

with **HTTP 200** means the token is **not active**. A custom resolver must not take a 200 status from an internal request and grant access.

### 14.2. Audience and scope are not decided by the resolver

Token intended for Billing:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Orders API must reject due to the wrong `aud`, even though the scope looks right. `BearerTokenResolver` should not look for the substring `orders` in the token string to "prove" audience.

### 14.3. Domain authorization after token validation

Even a valid token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

does not grant permission to read `ord-999` belonging to user-99/another tenant. Domain services check ownership, tenant/ACL, and requested action.

### 14.4. Can JWT and opaque tokens both use the Bearer header?

Yes at the **credential placement** level. Both JWT Bearer tokens and opaque Bearer tokens can be presented via `Authorization: Bearer`. However, **validation strategies differ**:

- Opaque: AS introspection/trusted state.
- JWT: signature and claims per issuer/audience/profile.

**The resolver does not decide on its own that a token is a trusted JWT just because it has two dots.** If an application accepts multiple token profiles, use a well-designed authentication manager/trust configuration, never reading an unverified payload directly.

## 15. Preventing token leakage right at the resolver

A custom resolver often sits at the earliest place where HTTP request tokens appear in Java code; the risk of accidental logging is very high.

### 15.1. Do not do this

```java
// PHẢN VÍ DỤ:
String token = delegate.resolve(request);
log.info("Bearer token: {}", token);
return token;
```

Do not log:

- Raw Bearer tokens.
- The `Authorization` header.
- Tokens in form/query/cookies.
- Intact DPoP proof JWTs.
- Raw introspection responses if they contain PII/sensitive metadata.
- Introspection client secrets, Basic headers.

### 15.2. Minimal information that can be logged

```json
{
  "component": "BearerTokenResolver",
  "route": "/api/orders/{id}",
  "credentialSource": "AUTHORIZATION_HEADER",
  "result": "EXTRACTED",
  "requestId": "req-example",
  "tokenValue": "REDACTED"
}
```

Only include route and request ID when security policy permits. Do not turn `credentialSource` into a way to expose externally that an endpoint supports legacy token sources.

### 15.3. Safe fingerprinting

If correlating tokens between RS and AS/incident logs is needed:

```text
fingerprint = HMAC(secureInternalKey, rawToken)
```

Use fingerprints only under restricted access. **Do not use a plain hash of the raw token as a substitute secret**, and do not use a fingerprint as a replayable credential. The HMAC key must be managed separately; rotation and cross-service correlation must follow contract.

## 16. A custom resolver does not solve AS failures

Once a token is extracted, the Spring Security opaque Resource Server must verify it via introspection or a valid cached metadata source.

| Situation | Resolver handles | Introspection/policy handles |
| --- | --- | --- |
| Missing Authorization | Returns `null` | Protected route requires authentication |
| Malformed Bearer header | Throws exception | No need to call AS |
| Syntactically valid opaque token | Returns raw string | Calls AS or cache |
| AS returns `active:false` | Does not intervene | Rejects token |
| AS HTTP 401 caller authentication | Does not intervene | Dependency/config error, does not grant access |
| AS timeout | Does not intervene | Valid cache per policy or fail closed |
| Token missing scope | Does not intervene | Authorization denies |
| Token wrong audience | Does not intervene | Token validation denies |
| Token revoked, stale cache | Does not intervene | Cache invalidation/deny overlay |
| Wrong DPoP/mTLS proof | Does not resolve itself | Sender constraint validator denies |

### 16.1. Why fail closed?

A very dangerous mistake:

```text
AS unavailable
  -> use custom resolver to return a trusted username
  -> skip token validation
  -> allow API request
```

An AS error is not proof that a token is valid. **Do not allow a request without sufficiently trustworthy authentication evidence.** You can return `503` when verification fails due to a dependency error if the application has suitable error mapping; do not treat every AS timeout as a revoked token.

## 17. DPoP/mTLS and the limitations of BearerTokenResolver

**OAuth DPoP** (RFC 9449) and **mTLS certificate-bound tokens** (RFC 8705) add constraints on the token presenter.

### 17.1. DPoP is not just a custom header name

A DPoP request may have:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_DPOP_BOUND_TOKEN
DPoP: eyJ...SIGNED_PROOF...
```

`Authorization: DPoP` is a **different authentication scheme from Bearer**, and the request also carries a DPoP proof JWT. Changing `setBearerTokenHeaderName(...)` **does not turn DefaultBearerTokenResolver into a DPoP validator**.

To accept a DPoP-bound token, the RS must check:

1. Proof JWT has a valid signature using the public JWK.
2. JWK thumbprint per RFC 7638 matches `cnf.jkt` in token metadata.
3. `htm` and `htu` match the method/URL.
4. `ath` matches the access token.
5. `iat`/`jti`/nonce per anti-replay policy.
6. Token is active, and audience/scope/domain authorization are valid.

Check whether the exact Spring Security/extension version supports the DPoP profile, or use a separately tested filter/validator. **Do not accept a DPoP-bound token as Bearer when proof is missing.**

### 17.2. mTLS certificate-bound tokens

AS introspection may return:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERTIFICATE"
  }
}
```

The RS/gateway must verify the client TLS certificate, compute the SHA-256 thumbprint of the DER leaf certificate, and compare it to `cnf["x5t#S256"]`.

A custom resolver that only extracts the Bearer string **does not know** whether the client certificate matches. If TLS terminates at the gateway, the verified cert context must cross an authenticated trust boundary; do not trust `X-Client-Cert` from the Internet.

### 17.3. Introspection credentials are not DPoP/mTLS holder proofs

There are two channels:

```text
Client -> RS:
  access token + holder proof/certificate if required

RS -> AS:
  introspection caller credential
```

Even if the RS uses mTLS to call introspection, that **does not prove** the holder of the access token presented its own certificate.

## 18. Multi-tenant and multi-issuer: the resolver must not pick the AS itself

A Resource Server may accept tokens from multiple Authorization Servers. Opaque tokens do not carry an issuer that can be verified offline, so clients must not be allowed to send:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_T
X-Issuer-Uri: https://attacker.example
```

and have a custom resolver/introspector send T to `X-Issuer-Uri`. That is an **SSRF/token exfiltration** vector.

### 18.1. Trusted routing strategy

Proper approach:

- Issuer registry managed by security/platform.
- Route, authenticated tenant context, or trusted gateway trust contract.
- Each AS has its own introspection endpoint and caller credentials.
- Cache namespaced by issuer/resource/caller context.
- Do not send raw tokens of issuer A to an arbitrary client-chosen AS.
- Do not automatically merge subject IDs of two issuers without explicit identity mapping.

`BearerTokenResolver` still only extracts the token from the HTTP source; **`AuthenticationManagerResolver` or a policy layer** can be used in a well-designed multi-tenant architecture to select the verification strategy. Do not cram issuer conclusions into `String token`.

### 18.2. Tenant ID in path is not permission

```http
GET /api/tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer opq_VALID_FOR_TENANT_A
```

A custom resolver should not read the tenant from the URL and append it to the token or forge scopes. Domain policy must verify the principal has rights in tenant-b.

## 19. Performance: token resolver and introspection have different costs

A standard resolver typically only parses headers and is fairly lightweight. **Introspection** via the AS incurs network latency and can be resource-intensive.

### 19.1. Do not turn the resolver into a second network client

Counter-example:

```text
custom BearerTokenResolver:
    call AS to validate token
    return token

OpaqueTokenIntrospector:
    call AS again to validate same token
```

That generates **two introspection requests** per HTTP call and makes cache/error semantics harder to manage. The resolver should retain extraction responsibility; the introspector and authentication layer manage validation.

### 19.2. Token spraying

An attacker can send thousands of random token strings:

```text
Authorization: Bearer random-1
Authorization: Bearer random-2
Authorization: Bearer random-3
...
```

If every string reaches the AS, the system risks an **introspection storm**. Solutions:

- Limit token/header size at ingress/servlet.
- Rate limit by client/IP/route with NAT-appropriate policy.
- Authentication request concurrency cap/bulkhead.
- Bounded AS timeouts and retries.
- Bounded cache / short negative cache if contract permits.
- Investigate 401 spikes and anomalous QPS.
- Do not log raw tokens to "track the attacker".

**Do not create overly simplistic rules like requiring tokens to start with `opq_`** if the AS does not guarantee format; opaque tokens can change, and validation still belongs to the AS.

### 19.3. Do not cache resolver output as a principal

The `Resolver` can extract `String token`, but subsequent caching of `Authentication` must be designed around issuer/caller context, expiration, and revocation. Do not keep an "authenticated" principal indefinitely just because the header matches a prior request.

## 20. Caching introspection, expiration, and revocation

In an opaque-token system, the AS may return:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

The RS can cache results for a short TTL to reduce AS calls. However, **caching does not belong in `BearerTokenResolver`**, unless you design a shared component very carefully (usually not recommended).

### 20.1. Cache key

```text
tokenFingerprint = HMAC(cacheSecret, rawAccessToken)

cacheKey = (
  configuredIssuer,
  introspectionCallerOrResourceContext,
  tokenFingerprint
)
```

Do not use raw tokens in metric labels or cache logs. Do not use a token prefix as a key; two tokens can share a prefix yet differ in state/permissions.

### 20.2. TTL must not exceed `exp`

```text
remainingSeconds = max(0, tokenExp - trustedNow - skewMargin)
positiveTtl = min(configuredMaxPositiveTtl, remainingSeconds)
```

`exp` in introspection is optional per RFC 7662. If missing, TTL must be bounded per the AS–RS contract. Do not cache `active:true` indefinitely.

### 20.3. Revocation and stale allow

A token may be revoked by the AS before `exp`. If the RS caches active for 30 seconds, the token can continue to be accepted during the stale window until TTL expiry or invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: Bearer T
    R->>A: Introspect T
    A-->>R: active=true
    R->>K: Cache T, TTL 30s
    Note over A: Token T revoked
    C->>R: Replay T
    R->>K: Lookup T
    K-->>R: Stale active=true nếu chưa invalidated
    A-->>K: Trusted invalidation event nếu có
    K->>K: Deny overlay / evict
    C->>R: Replay T
    R-->>C: 401
```

**RFC 7009** describes the revocation endpoint; the AS returning HTTP 200 does not prove all RSs have dropped their caches. A **revoke-to-deny SLO** and multi-region testing are needed.

### 20.4. Newer deny wins over older allow

```text
T0: RS introspects T, response active=true đang trên mạng.
T1: AS revokes T.
T2: RS nhận deny event version=42.
T3: Response active=true từ T0 đến trễ.
Expected: RS vẫn deny T.
```

A deny marker/version emitted by the AS or a trusted control plane must take precedence; do not let a late cached allow "resurrect" the token.

## 21. Servlet and WebFlux: do not confuse resolver APIs

The previous examples are **Servlet/Spring MVC**.

| Stack | Security configuration | Bearer credential conversion point |
| --- | --- | --- |
| **Servlet/MVC** | `HttpSecurity` / `SecurityFilterChain` | `BearerTokenResolver` / `DefaultBearerTokenResolver` |
| **WebFlux/reactive** | `ServerHttpSecurity` / `SecurityWebFilterChain` | `ServerAuthenticationConverter`, typically with the corresponding Bearer token converter |

### 21.1. WebFlux has its own mechanism

In the reactive stack, look at **`ServerBearerTokenAuthenticationConverter`** or the corresponding API for your Spring Security version; do not pass a servlet `BearerTokenResolver` with an `HttpServletRequest` parameter directly into `ServerHttpSecurity`.

Example reactive Resource Server configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

If a custom converter is needed, choose the right **`ServerAuthenticationConverter`** and hook for the version in use, configured as non-blocking where appropriate.

### 21.2. Note on CSRF in reactive apps

The WebFlux example only illustrates opaque authentication, not CSRF policy. If the app uses cookies/browser sessions, CSRF protection is needed. If purely Bearer tokens, decide based on the threat model rather than mechanically disabling all default protections.

## 22. Multi-layer testing of a custom resolver

Testing must distinguish:

1. **Unit tests** directly on `resolve(HttpServletRequest)`.
2. **Spring MVC integration tests** through `SecurityFilterChain`.
3. **AS introspection contract tests** for opaque-token validation.
4. **End-to-end ingress tests** through the real gateway/proxy.

A unit test proving the resolver returns a `String` does not automatically prove the API route is protected. A `MockMvc` test with a mocked principal does not prove HTTP Basic introspection is properly configured.

### 22.1. Unit testing the resolver with a mock request

Simple structure example:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;

class StrictHeaderBearerTokenResolverTest {

    private final StrictHeaderBearerTokenResolver resolver =
            new StrictHeaderBearerTokenResolver();

    @Test
    void readsBearerAuthorizationHeader() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");
        request.addHeader("Authorization", "Bearer opq_TEST_123");

        assertThat(resolver.resolve(request))
                .isEqualTo("opq_TEST_123");
    }

    @Test
    void returnsNullWhenNoBearerToken() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");

        assertThat(resolver.resolve(request)).isNull();
    }

    @Test
    void rejectsDuplicateAuthorizationHeaders() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/api/orders");
        request.addHeader("Authorization", "Bearer opq_A");
        request.addHeader("Authorization", "Bearer opq_B");

        assertThatThrownBy(() -> resolver.resolve(request))
                .isInstanceOf(OAuth2AuthenticationException.class);
    }
}
```

Add `spring-boot-starter-test`/`spring-security-test` dependencies compatible with your Spring Boot version. Note that mock servlets may handle duplicate headers differently from real containers; **production-like proxy+server testing remains mandatory**.

### 22.2. Testing that form/query do not become token sources

```java
@Test
void ignoresQueryAccessTokenWhenHeaderOnly() {
    MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders");
    request.setQueryString("access_token=opq_QUERY_TOKEN");
    request.addParameter("access_token", "opq_QUERY_TOKEN");

    assertThat(resolver.resolve(request)).isNull();
}
```

This only confirms **the resolver does not extract tokens from the query**. A stricter security policy can still require the gateway/API to **reject URLs containing `access_token`** to prevent leakage, rather than merely ignoring them.

### 22.3. Unit testing internal gateway headers

```text
Given:
  X-Internal-Authorization: Bearer opq_INTERNAL
  verifiedGatewayIdentity attribute absent
When:
  resolve(request)
Then:
  authentication error

Given:
  trusted gateway verification has populated
  request attribute verifiedGatewayIdentity=true
  no standard Authorization token
When:
  resolve(request)
Then:
  return opq_INTERNAL

Given:
  both standard and internal headers carry tokens
When:
  resolve(request)
Then:
  invalid_request, even with verified gateway identity
```

**Note:** A test that sets the request attribute to true itself **only tests resolver logic**, not that gateway identity is verified. There must be a separate integration test for the verification middleware and blocking bypass paths.

### 22.4. Testing the real Resource Server via `MockMvc`

An integration test should use a request:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer opq_VALID_TEST_TOKEN
```

and a mock/delegate introspector returning:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Then verify:

- Resolver extracts the exact token.
- Introspector is called **once**, not twice because a custom resolver also introspects.
- Authorities `SCOPE_orders.read` are mapped per config.
- Audience matches.
- Domain service only returns objects belonging to the user/tenant.
- Invalid token/active false/missing scope → appropriate 401/403.

**Mock `Authentication`/`opaqueToken()` from `spring-security-test` can bypass the real resolver.** Therefore, if the main goal of a test is **token extraction**, go through the HTTP header and filter chain with a mocked introspector; do not rely solely on a request post-processor that pre-injects an authenticated principal.

### 22.5. Contract test with real AS or mock HTTP AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth-mock.test
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TEST_TOKEN
```

This is an **RS→AS Request**, not an inbound request to the resolver. This test proves **`OpaqueTokenIntrospector` works properly after the resolver**, not that the resolver rejects conflicting query/headers. Both test layers are needed.

## 23. Custom resolver test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| 01 | Missing `Authorization` on protected route | Resolver `null`; route returns 401 if no other auth |
| 02 | `Authorization: Bearer opq_T` | Resolver returns `opq_T` |
| 03 | `Authorization: Basic ...` | Not treated as a Bearer token |
| 04 | `Authorization: Bearer` missing token | Rejected on syntax per policy |
| 05 | Bearer token with invalid characters | Does not send invalid token to AS |
| 06 | Header containing two comma-separated Bearer tokens | Reject |
| 07 | Two `Authorization` header values | Reject |
| 08 | Proxy merges duplicate Authorization into one string | Both ingress and backend reject |
| 09 | `Authorization` with unusual whitespace | Handled per parser/contract, not arbitrary `split(" ")` |
| 10 | Query `?access_token=T` only, header-only config | Resolver does not use query |
| 11 | Form body `access_token=T` only, header-only config | Resolver does not use body |
| 12 | Header token A + query token B, legacy mode on | Reject multiple transport methods |
| 13 | Header token A + form token B, legacy mode on | Reject multiple transport methods |
| 14 | Form body support enabled only for POST form | Respects RFC/profile conditions |
| 15 | Token in JSON body | Does not automatically become Bearer token |
| 16 | Token in multipart upload | Does not automatically become Bearer token |
| 17 | Token appears in URL/CDN logs | Detection/redaction/prevent query tokens |
| 18 | Internal header from Internet without gateway attestation | Reject |
| 19 | Internal header via verified mTLS gateway | Can extract if trust contract holds |
| 20 | Attacker sends `X-Gateway-Verified: true` | Does not create trusted server attribute from header |
| 21 | Both standard and internal headers have tokens | Reject |
| 22 | Two internal headers simultaneously | Reject |
| 23 | Internal header without proper Bearer scheme | Do not accept token |
| 24 | Gateway fails to strip client-sent header | Integration test detects |
| 25 | Backend has direct public bypass | Network/auth test detects |
| 26 | Changing header via `setBearerTokenHeaderName` only, no gateway trust | Security review blocks |
| 27 | Resolver returns `null` on malformed Bearer | Regression test catches fail-soft |
| 28 | Resolver logs raw Bearer token | Redaction check blocks |
| 29 | Resolver calls AS first then introspector calls again | Test detects double introspection |
| 30 | Resolver returns `Authentication` instead of `String` | Architecture check catches wrong responsibility |
| 31 | `OpaqueTokenIntrospector` returns `active:false` | Token rejected |
| 32 | AS returns HTTP 200 + `active:"true"` | Not treated as active |
| 33 | AS HTTP 401 due to wrong RS caller secret | Do not grant access |
| 34 | AS HTTP 403 caller lacks permission | Do not grant access |
| 35 | AS 5xx/timeout, cache expired | Fail closed |
| 36 | Active token with Billing audience sent to Orders | Reject |
| 37 | Token `orders.readall` missing `orders.read` | Scope exact match, reject |
| 38 | Token with right scope but object belongs to another tenant | Domain policy rejects |
| 39 | Token past `exp`, cached active | Do not accept |
| 40 | Token revoked while cache active | Measure revoke-to-deny |
| 41 | Old active introspection arrives after new deny | New deny wins |
| 42 | AS-A token introspected at wrong AS-B due to forged header | Do not send token to untrusted host |
| 43 | Issuer A cache used for B | Do not share metadata across issuers |
| 44 | Client tries to control `introspection-uri` | Reject SSRF |
| 45 | DPoP-bound access token missing proof | Do not fall back to Bearer |
| 46 | DPoP `cnf.jkt` differs from proof public key | Reject |
| 47 | DPoP `jti` replayed | Reject per policy |
| 48 | mTLS-bound token cert differs from `cnf.x5t#S256` | Reject |
| 49 | Gateway relies on caller-supplied `X-Client-Cert` | Do not trust |
| 50 | App has session cookie and Bearer with different users | Policy determines one principal, unambiguous |
| 51 | BFF cookie auth uses custom Bearer cookie parser | CSRF threat model evaluated |
| 52 | CSRF disabled on cookie-based app | Test detects missing protection |
| 53 | Custom resolver not wired to the right chain | Integration test detects |
| 54 | Admin/debug route outside SecurityFilterChain | Integration test detects |
| 55 | Query token ignored by resolver but still in gateway log | Logging check detects |
| 56 | Abnormally long token triggers many introspection calls | Header size/rate limit |
| 57 | Token spraying from many IPs/clients | Concurrency/backpressure/AS rate limiting |
| 58 | `BearerTokenAuthenticationFilter` fails to call introspector for valid token | End-to-end test detects |
| 59 | Mock `opaqueToken()` passes while resolver skips | Real HTTP header test added |
| 60 | Mock AS receives request without Basic caller auth | Contract test detects |
| 61 | Mock AS receives bearer token in URL query | Contract test detects |
| 62 | WebFlux app uses servlet BearerTokenResolver | Architecture review detects |
| 63 | Proxy canonicalizes headers differently between staging and prod | Gateway integration tests detect |
| 64 | Custom error handler returns raw token in response | Security test blocks |
| 65 | OAuth `invalid_request` yet app returns 200 | Negative test detects |
| 66 | OAuth `invalid_token` mapped to `insufficient_scope` | Error classification test detects |
| 67 | No token + optional endpoint | Only public endpoints allowed per route policy |
| 68 | No token + protected endpoint | 401 |
| 69 | Internal header allowed only on migration route | Rejected outside route |
| 70 | Legacy query support config without a deadline | Security governance review |
| 71 | AS caller secret accidentally logged by custom resolver | Logging check blocks |
| 72 | Opaque token not matching `opq_` format yet AS active | Do not reject due to assumed prefix |
| 73 | Authorization Bearer header with valid `+`/`/`/`=` token chars | Parser conforms to RFC and contract |
| 74 | Cookie user A + Bearer user B | Do not pick principal uncontrollably |
| 75 | Spring Security upgrade changes parser behavior | Contract regression tests detect |
| 76 | AS outage yet custom resolver returns fallback admin | Fail-open test blocks |
| 77 | Token revocation events arrive out of order | Deny marker/version preserves |
| 78 | Tenant data changes after cached authentication | Domain authorization still enforces current state |
| 79 | Authorization header passed to outbound AS as caller Basic | HTTP contract test detects |
| 80 | Resolver does not print raw credentials even on exception paths | Redaction test passes |

**Do not use real leaked tokens to test requests against unauthorized APIs.** Tests should use synthetic tokens, mocked ASs, and authorized environments; gateway/proxy tests must traverse the intended network path.

## 24. Scenario-based practice

### Scenario A — A new Spring API, accepting only Bearer headers

**Goal:** Keep defaults; do not add legacy attack surface.

```yaml
# Ví dụ cấu hình token validation, không tự cần custom resolver
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Steps:

1. Enable `oauth2ResourceServer(...opaqueToken...)`.
2. Use `Authorization: Bearer` only.
3. Test missing token → protected route denies.
4. Test valid token → AS introspection.
5. Test active=false, wrong audience, missing scope, and wrong tenant.
6. Test that logs contain no credentials.
7. Measure introspection latency and revocation SLO.

**Conclusion:** No custom resolver is needed if there is no requirement to alter extraction.

### Scenario B — Blocking duplicate Authorization headers

**Goal:** Standardize behavior across proxy/container layers.

1. Create `StrictHeaderBearerTokenResolver`.
2. Wire into `oauth2ResourceServer(...bearerTokenResolver(...))`.
3. Test with `MockHttpServletRequest`.
4. Test real gateway/proxy with duplicate headers.
5. Verify error responses do not expose tokens.
6. Do not change `OpaqueTokenIntrospector` if only changing extraction.

### Scenario C — Internal header from API gateway

**Goal:** Migrate to `X-Internal-Authorization` internally.

1. Gateway strips/overwrites client-supplied headers.
2. Backend blocks direct access and authenticates service identity.
3. Middleware that authenticated the gateway creates the internal request attribute.
4. Custom resolver only accepts the internal header after attestation.
5. Reject when both standard+internal carry tokens.
6. Token is still introspected normally.
7. Test header spoofing via direct backend, Internet, and other proxy paths.
8. Set a deadline to remove the custom header once migration completes.

**If those conditions cannot be established, do not deploy a custom header resolver.**

### Scenario D — Legacy client sending `access_token` in form body

**Goal:** Temporary support, without opening the entire system.

1. Identify exact clients/endpoints and migration deadline.
2. Verify RFC 6750 HTTP method/content type rules.
3. Restrict routes and protect body logs.
4. Do not accept header+form tokens simultaneously.
5. Test the parser with tokens containing special characters.
6. Monitor legacy traffic without logging raw tokens.
7. Migrate clients to `Authorization: Bearer` and disable the legacy option.

### Scenario E — DPoP token sent via a legacy Bearer endpoint

**Goal:** Do not lose the sender constraint.

1. Identify the token profile and authentication scheme.
2. Do not treat `Authorization: DPoP ...` as Bearer just to reuse the resolver.
3. Verify DPoP proof, `cnf.jkt`, `ath`, `htm`/`htu`, `iat`/`jti`.
4. Do not fall back to Bearer if a bound token requires proof.
5. Verify gateway URL reconstruction/proof nonce and anti-replay state.
6. Test leaked token string without the holder key → reject.

## 25. Troubleshooting runbook for custom resolvers

### 25.1. "Valid token yet API returns 401"

Check in order:

1. Did the request actually send `Authorization` or a different header?
2. Was the custom resolver wired into the right `SecurityFilterChain`?
3. Are there two headers or conflicting token sources?
4. Did the parser reject the token for any syntax reason?
5. If the resolver returned a token, did `OpaqueTokenIntrospector` call the AS?
6. Did the AS return HTTP 200 `active:false` or an HTTP 401 caller authentication error?
7. Do audience/issuer/token type/expiration match?
8. Is a cache/deny overlay blocking it?
9. Did the gateway strip/replace the header before the backend received it?

**Do not enable `permitAll` or accept tokens from query** just to avoid 401s.

### 25.2. "POST gets 403, GET still works"

Possible causes:

- GET requires `SCOPE_orders.read` while POST requires `SCOPE_orders.write`.
- Domain policy prohibits the write operation.
- App uses cookies/sessions and CSRF is active.
- Method security annotations block it.
- Token is active, but the token profile lacks write permissions.

Changing the resolver usually **cannot fix missing scope/CSRF/domain authorization errors**.

### 25.3. "Internal gateway works, calling backend directly also works"

If the backend accepts `X-Internal-Authorization` supplied by an external caller, that is a trust boundary vulnerability. Must:

- Block network bypass paths.
- Authenticate gateway identity.
- Strip/overwrite inbound headers.
- Reject internal headers lacking attestation.
- Check debug/admin routes as well.
- Measure tests on real ingress/proxies, not just resolver unit tests.

### 25.4. "Revoked token still works"

The resolver only extracts the token; it does not own revocation state. Check:

- Did the AS actually mark the token inactive?
- Does the AS support revoking ATs or only RTs/grants?
- Is the RS `active:true` cache still within TTL?
- Has the revocation event reached every replica?
- Did a stale allow response overwrite the deny?
- Is there a gateway/backend bypass?
- Does the client have another token from the same grant that is still active?

Measure **revoke-to-deny** and only close the incident after the affected scope is verified.

### 25.5. "AS overloaded after changing the resolver"

A custom resolver can increase introspection requests if it begins accepting tokens in body/query or causes faulty retries. Check:

- Token candidate QPS per route.
- Unique token count, size, and invalid-input rate.
- AS HTTP status/latency.
- Is the resolver calling the AS directly outside the introspector?
- Are cache TTL/invalidation configured properly?
- Rate limit/concurrency/backpressure at ingress.

Do not fix with **fail-open authentication**.

## 26. Production checklist for custom Bearer token resolvers

1. **Know the exact responsibility:** the resolver extracts the raw token; it does not perform token authentication/authorization.
2. **Prefer `Authorization: Bearer`**, no need for custom code without a requirement.
3. **Only use `BearerTokenResolver` on the Servlet stack** for the matching Spring Security version.
4. **Keep form/query support off by default** unless there is a legacy contract.
5. **Do not transmit tokens in URLs**; have controls preventing token leakage.
6. **Do not accept multiple Bearer token sources** in one request.
7. **Reject duplicate Authorization/internal headers** at ingress and application when needed.
8. **Do not parse Bearer manually with incomplete `split`/regex**; use `DefaultBearerTokenResolver` as delegate.
9. **Do not log raw tokens, cookies, DPoP proofs, or introspection credentials**.
10. **When token is missing, protected routes must still deny** per `SecurityFilterChain`.
11. **Malformed bearer credentials must not become a loose anonymous fallback**.
12. **Wire the custom resolver into the right security chain**; check multiple chains/order.
13. **Custom internal headers are trusted only from an authenticated gateway**, not by header name.
14. **Block direct backend bypasses** with network/service authentication.
15. **Gateway strips client-sent headers** and canonicalizes duplicate/conflicting credentials.
16. **Do not use source headers/URLs to choose the AS endpoint**; prevent SSRF/exfiltration.
17. **Do not mix Cookie session and Bearer principals** without defining trust/CSRF.
18. **Separate BFF session cookies from Resource Server Bearer headers** when appropriate.
19. **Opaque tokens still need RFC 7662 introspection** and RS→AS caller authentication.
20. **Check `active` boolean true**, not merely relying on HTTP 200 from the AS.
21. **Check audience and scope exact**, not substring/prefix.
22. **Domain owner/tenant/ACL authorization** is still required after token validation.
23. **Sender-constrained DPoP/mTLS must verify proofs**; the resolver is not enough.
24. **Do not guess JWT/opaque from the string** to bypass validation profiles.
25. **Metadata caches must be bounded**, never exceeding `exp` and never letting stale allows beat revocations.
26. **Fail closed when AS is disconnected**, never returning fake principals.
27. **Timeouts/rate limits/connection pools** to prevent introspection storms.
28. **Unit tests for `resolve`**: missing, malformed, duplicate, internal headers.
29. **Integration tests through Spring filter chain**: 401/403, aud/scope/object.
30. **AS HTTP contract tests**: RFC 7662 requests, caller auth, errors, and revoked state.
31. **Gateway/proxy end-to-end tests**: direct bypass, canonicalization, forwarded headers.
32. **Verify WebFlux uses a reactive converter**, without importing Servlet APIs.
33. **Monitor extraction error metrics without exposing tokens**.
34. **Have a plan to remove compatibility code** after migration.
35. **Review APIs against the actual Spring Boot/Security version** before merging/deploying.

**Conclusion:** **A custom resolver in the Bearer token filter** is a tool for changing **how Spring Security extracts an access token from an HTTP request**, not a new way to verify tokens. In a Resource Server using **opaque access tokens**, the extracted string must still go through **`OpaqueTokenIntrospector`**, AS introspection (RFC 7662), and checks for audience, scope, expiration, revocation, sender proof, and domain authorization. A custom resolver is valuable when handling duplicate headers or migrating through a trusted gateway, but it can also create vulnerabilities if it reads tokens from URLs/cookies/self-declared headers, arbitrarily chooses among multiple credentials, or ignores errors. **Keeping one clear token source, avoiding credential leaks, protecting trust boundaries, and testing the real HTTP path** are the core of secure design.

### References

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `Authorization: Bearer`, form/query token transport, `invalid_request`/`invalid_token`/`insufficient_scope`.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client/AS/RS roles, grants, scopes, and token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata, and authoritative state source for opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and relation to RS cached state.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token audience/resource binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS and sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP authorization scheme, proof, and replay checks.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** thumbprint used in DPoP key binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token security and recommendations for protecting OAuth.
- **RFC 9110 — HTTP Semantics:** authentication fields and HTTP semantic details.
- **Spring Security Reference — OAuth 2.0 Resource Server / Bearer Tokens:** Bearer token resolution and filter chain.
- **Spring Security API — `BearerTokenResolver` / `DefaultBearerTokenResolver`:** extension points of the Servlet stack.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** introspection and principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ServerBearerTokenAuthenticationConverter` and WebFlux.
- **OWASP API Security Top 10:** Broken Object Level Authorization and API controls.
- **OWASP Logging Cheat Sheet:** avoiding access token leakage through logs and traces.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** when using cookies/sessions in browsers.
- **OWASP Secrets Management Cheat Sheet:** protecting introspection caller credentials.
