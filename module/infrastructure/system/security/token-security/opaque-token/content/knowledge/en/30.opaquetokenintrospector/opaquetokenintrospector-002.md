# Invoking Token Introspection

**Chapter:** OpaqueTokenIntrospector  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When a **Resource Server (RS)** receives an OAuth 2.0 **opaque access token**, the token string does not tell the RS by itself who it was issued to, how long it remains valid, what scopes it carries, or whether it has been revoked. The RS usually must send the token to the **Authorization Server (AS)** via the **OAuth 2.0 Token Introspection Endpoint (RFC 7662)**. The AS checks the state against authoritative data and returns the result, in which the most important field is **`active`**.

In **Spring Security**, the **`OpaqueTokenIntrospector`** interface encapsulates that token-checking operation. Default implementations such as **`SpringOpaqueTokenIntrospector`** send an HTTP request to the AS, verify the response, and return an **`OAuth2AuthenticatedPrincipal`** when the token is valid. This flow is invoked automatically when a Spring Servlet application configures OAuth2 Resource Server in **opaque token** mode.

The lesson **“Invoking Token Introspection”** goes deep into **how to build the request, authenticate the RS with the AS, read the response, use Spring Security APIs, check audience/scope/expiration, manage timeouts, caching, and revocation, as well as integration testing**. Being able to call the endpoint is only a necessary condition; a complete design must protect both token secrets and access to business data.

> **Version scope:** The Java Servlet examples target Spring Security **6.5+ and 7.x**. The builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` appeared in **6.5**. The `RestClientOpaqueTokenIntrospector` class using Spring `RestClient` appeared in **7.1**, and **is not available across the entire 7.0 branch**. For Spring WebFlux, **`ReactiveOpaqueTokenIntrospector`** must be used; Servlet code cannot be copied as-is.

## 1. Goal of a single introspection call

We have Client `orders-web` calling:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_ACCESS_TOKEN
Accept: application/json
```

The RS needs to answer at minimum:

1. Is this token a credential recognized by a **trusted AS**?
2. Is the token still **`active`** according to the AS, not expired or revoked?
3. Is the token intended for the **audience** of `orders-api` or another API?
4. Does the token have a `scope` suitable for the `orders:read` operation?
5. If the API manages personal data, is the **subject/tenant** allowed to access order 42?
6. If the token is **sender-constrained**, has the current request proven that the sender possesses the bound key/certificate?

**RFC 7662 helps the RS query state and metadata**, but does not automatically solve all the remaining questions. `active: true` can be the token authentication step, while **authorization by route, tenant, object, and sender binding** requires explicit policies.

### Opaque token vs. JWT

| Aspect | Opaque token + introspection | Locally verified JWT access token |
|---|---|---|
| Token content | Usually a random string that does not self-contain human-readable claims. | Contains header/payload claims; signature, issuer, audience, and time must be verified. |
| Source deciding active | **AS** via introspection/authoritative state store. | Local signature and claims; learning about early revocation requires an additional state mechanism. |
| Cost per verification | May incur an HTTP call to the AS when there is no cache. | Usually requires no HTTP call per request once verification keys are obtained. |
| Early revocation | Can be reflected when the RS re-introspects; caching introduces delay. | Depends on revocation lists, short lifetimes, or supplemental introspection. |
| Token exposure | **An exposed Bearer token can still be replayed**. | An exposed JWT Bearer token can also be replayed. |

An access token in JWT format **can still be checked via introspection** according to AS policy. `OpaqueTokenIntrospector` means **checking via an introspection endpoint**, not requiring the input string to look like a specific character format.

## 2. Participating components and HTTP flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant DB as Token Store
    C->>F: Authorization: Bearer A
    F->>P: BearerTokenAuthenticationToken(A)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A + RS authentication
    AS->>DB: Lookup, revoked, expiry, grant, aud
    DB-->>AS: Trạng thái token + metadata
    AS-->>I: 200 application/json, active=true/false
    alt active=true và response hợp lệ
        I-->>P: OAuth2AuthenticatedPrincipal
        P-->>F: BearerTokenAuthentication
        F->>F: Gắn Authentication vào SecurityContext
    else inactive / invalid / không xác minh được
        I-->>P: Exception, không trả principal hợp lệ
        P-->>F: Authentication thất bại
    end
```

There are **two different credential paths** that must be clearly separated:

| Communication path | Credential carried | Purpose |
|---|---|---|
| **Client → RS** | Client's Bearer access token `A`. | Request access to a protected resource. |
| **RS → AS introspection** | Token `A` in the **form body** and **the RS's own credential** to authenticate to the AS. | Query the state and metadata of `A`. |
| **AS → RS** | Introspection JSON returned over TLS. | Provide the active conclusion and claims permitted to be disclosed. |

**Do not use raw access token A as the RS's “client secret”.** The system must separately configure a client ID/secret or an introspection authentication method permitted by the AS, such as mTLS, private key assertion, or a dedicated access token for the RS.

## 3. Standard RFC 7662 introspection request

**RFC 7662, Section 2.1**, defines the request as **HTTP POST** with **`application/x-www-form-urlencoded`** data.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_CREDENTIAL_RS_MINH_HOA>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_ACCESS_TOKEN&token_type_hint=access_token
```

**Values in the example are all placeholders.** Real tokens must be properly URL-encoded according to form rules. With HTTP Basic, the RS credential must be constructed according to the authentication contract and compatible OAuth implementation; do not concatenate bytes manually while ignoring encoding requirements.

### Parameter meanings

| Parameter | Required by RFC? | Content |
|---|---|---|
| **`token`** | **Yes** | The raw token the RS wants to inspect; for an access token this is the value presented by the Client. |
| **`token_type_hint`** | No | Hint for the token type, usually `access_token` or `refresh_token`. |
| **Extension fields** | Profile-dependent | Additional context for the AS to make a decision or filter metadata; must be designed and authorized separately. |

**`token_type_hint` is only a hint**, not the source that determines whether a token is valid. According to RFC 7662, if the AS does not find the token under the hinted type, it should search across other supported token types; the AS may also ignore the hint. Do not build policies relying on a self-declared hint from the Client/RS without verifying the token kind.

### Why not use GET?

```http
GET /oauth2/introspect?token=opa_DEMO_RANDOM_ACCESS_TOKEN HTTP/1.1
Host: auth.example.test
```

This is an **anti-pattern**: query strings can be recorded in reverse proxy logs, browser history, monitoring, or URL analytics systems. Because introspection accepts a bearer credential, **send the token in the POST form body over HTTPS**, and do not put the token in the URL. The form body can also be logged by APM or debug instrumentation, so redaction is still required.

### Protecting the RS → AS channel

- The introspection URI must point to a **configured trusted AS**, using HTTPS with certificate verification.
- The RS credential must have permission to **introspect the right token types and audience**; do not use a single shared “root” secret unnecessarily.
- Do not accept an introspection endpoint from `iss` or a Client-supplied header without an issuer allowlist and protected routing.
- Configure connect/read timeouts, connection pool, and a bounded retry policy.
- Do not write `token=...` or `Authorization: Basic ...` into logs or traces.

**The AS must not become an open metadata lookup service for the Internet**. RFC 7662 requires the endpoint to check the caller's authorization; when an RS is not authorized to view a token, the AS should not disclose the token's state or identity.

## 4. Introspection response: `active` is core

Valid response for an active token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-mobile",
  "sub": "ord_user_2f0ab",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000600
}
```

`Cache-Control: no-store` is an **illustrative AS policy**, not a mandatory JSON field of RFC 7662. If the server instructs not to store the response, the RS or intermediate caches must obey it.

Response for an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Both can return HTTP 200**. HTTP status does **not** replace checking `active`. Conversely, an HTTP 401 from the AS due to invalid RS introspection credentials is an **RS permission/credential error**, not the same semantics as `active:false`.

### Fields and privacy

| Field | Per RFC 7662 | Purpose |
|---|---|---|
| `active` | **Required, Boolean** | Whether the AS recognizes the token as still active. |
| `scope` | Optional, space-separated string | Granted scopes. |
| `client_id` | Optional | OAuth Client that requested the token. |
| `username` | Optional | Human-readable username; may disclose PII and is often unnecessary for the RS. |
| `sub` | Optional | Subject identifier, which may be an audience-specific pseudonym. |
| `aud` | Optional | Token audience; may be a string or a list depending on the profile. |
| `iss` | Optional | Issuer, if returned by contract. |
| `exp` | Optional, epoch seconds | Time when the token expires. |
| `iat`, `nbf` | Optional, epoch seconds | Issuance time and not-before time. |
| `token_type` | Optional | Token type if provided by the AS. |
| `cnf` | Per extension/profile | Binding information for DPoP/mTLS when the token is sender-constrained. |

Optional fields **do not appear by default** in every AS. If the RS requires audience or `sub` for authorization checks, **there must be an AS–RS contract requiring the appropriate fields or another trusted authorization source**; do not let requests pass because metadata is missing.

### The `active` field must have the right type

```json
{ "active": "true" }
```

**Invalid schema**: the value is a string, not a Boolean. A safe implementation does not use truthiness or implicit type coercion to turn a malformed response into a valid token.

### Inactive tokens should not include PII

RFC 7662 recommends that the AS return only `{"active": false}` when a token does not exist, is inactive, or the RS is not authorized to know about the token. Do not return `username`, email, lock reasons, or internal metadata alongside an inactive token; doing so creates **token enumeration/information disclosure**.

## 5. What is `OpaqueTokenIntrospector` in Spring Security?

Main interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is an **abbreviated API for illustration**, not a full copy of the source code/Javadoc. Contract meaning:

- **Input:** raw token as a `String`.
- **Success:** returns an `OAuth2AuthenticatedPrincipal` containing attributes/authorities verified against a trusted source. **Returning a principal is the signal that the token is valid according to the introspector**.
- **Failure:** throws an exception, **never returning a fake authenticated principal**.
- **Does not return `Boolean`:** the API already combines calling the AS, checking the result, and mapping metadata.

A common implementation is `SpringOpaqueTokenIntrospector`. It calls the OAuth 2.0 introspection endpoint using the configured URI/credentials. Spring Security also provides `RestClientOpaqueTokenIntrospector` in the **7.1+** branch, using Spring `RestClient` for HTTP communication.

**Do not conflate `OpaqueTokenIntrospector` with `OpaqueTokenAuthenticationProvider`.** The Introspector fetches/returns **the principal of a token verified by the AS**; the Provider receives `BearerTokenAuthenticationToken`, calls the introspector, and creates an `Authentication` for the Spring Security filter chain.

## 6. When does Spring Security call the introspector?

In the default Servlet Resource Server:

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken(A)"]
    C --> D["AuthenticationManager / ProviderManager"]
    D --> E["OpaqueTokenAuthenticationProvider"]
    E --> F["OpaqueTokenIntrospector.introspect(A)"]
    F --> G{"Token hợp lệ?"}
    G -->|"Không"| H["Authentication thất bại: không cấp quyền"]
    G -->|"Có"| I["OAuth2AuthenticatedPrincipal"]
    I --> J["BearerTokenAuthentication"]
    J --> K["SecurityContext"]
    K --> L["Authorization rules + business permission"]
```

With opaque-token Resource Server configuration, the framework **automatically calls `introspect` during authentication**. There is no need to write a Controller that uses `RestTemplate` to call `/introspect` on every request and manually populate `SecurityContextHolder`. Doing so easily bypasses filters, exception translation, and security policies.

### Scope to Spring GrantedAuthority

AS returns:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

By default, Spring Security may produce authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

On **current Spring Security 7.x versions**, the authentication pipeline may also add `FACTOR_BEARER`. **Do not test the authorities list by fixed length** or assume only scopes are present. And `SCOPE_orders:read` is not enough to read every order; resource tenant/ownership must also be checked.

### Values a Controller can access

A default `BearerTokenAuthentication` holds an `OAuth2AuthenticatedPrincipal` and token attributes. `Authentication#getName()` typically uses `sub` if the AS returns this field, **not necessarily username/email**.

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SubjectController {
    @GetMapping("/me")
    String subject(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        String sub = principal.getAttribute("sub");
        return sub == null ? "unknown-subject" : sub;
    }
}
```

The example only illustrates reading an attribute. In production, do not return the entire principal/claims/secrets via a debug endpoint without clear authorization and purpose.

## 7. Configuring Spring Boot to invoke introspection automatically

For a Spring Boot Resource Server, typical dependency:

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

Illustrative environment variables:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-do-secret-manager-cap>
```

**Do not store real secrets in source code, READMEs, or logs.** Use runtime environment/Secret Manager according to your infrastructure. The AS needs to register and **authorize the RS credential** to call the introspection endpoint.

### Explicit `SecurityFilterChain` configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**This is an example for a stateless API using Bearer headers.** Routes still need permission checks on individual orders, not just scopes; other HTTP methods need corresponding rules. CSRF policy must be evaluated according to the actual authentication mechanism: if the application uses auto-attached cookies or browser sessions, do not blindly copy advice to disable CSRF.

When no custom `OpaqueTokenIntrospector` is defined, Spring Boot can provide a default introspector from `opaquetoken.*` properties. When an application defines a bean/custom DSL, it **may override** the auto-configuration path; you must know which bean is actually used by the security chain.

## 8. Using `SpringOpaqueTokenIntrospector` directly

If explicit configuration or additional validation wrapping is needed, declare an `OpaqueTokenIntrospector` bean:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {
        return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
    }
}
```

`withIntrospectionUri` and the builder have existed since **Spring Security 6.5**. In branches prior to 6.5, consult the corresponding constructors/APIs instead of copying the builder and running into compile errors.

**The builder automatically encodes the client ID and client secret you pass**, so use **raw values that are not yet URL-encoded**; pre-encoding them manually can cause double-encoding and RS authentication failures with the AS. Credentials must be sent over an authentication channel supported by the AS.

### Do we need both the bean and the DSL configuring the introspector?

Not necessarily. If the application uses only one qualifying `OpaqueTokenIntrospector` bean, Spring Boot/Resource Server can use it. For clarity and to avoid ambiguity when multiple beans exist, the DSL can specify it explicitly:

```java
@Bean
SecurityFilterChain filterChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)));
    return http.build();
}
```

**This is a standalone configuration variant** relative to the filter chain in Section 7, not an instruction to create two chains handling the same URL in one app. If multiple chains exist, matchers and order must be checked to avoid accidentally bypassing authentication on a route.

## 9. Calling `introspect(String token)` in Java

Even though the HTTP filter can invoke the introspector automatically, you can still call the interface **in unit tests, authorized background verification, or an adapter**.

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TokenInspector {
    private final OpaqueTokenIntrospector introspector;

    public TokenInspector(OpaqueTokenIntrospector introspector) {
        this.introspector = introspector;
    }

    public OAuth2AuthenticatedPrincipal verifyToken(String rawToken) {
        // Throw exception nếu token invalid hoặc AS không xác minh được.
        return introspector.introspect(rawToken);
    }
}
```

**Do not catch all exceptions and return an “anonymous yet authenticated” principal.** In the introspector contract, a returned principal signals that the token **passed verification according to the introspector**, not an error container.

### An HTTP request should not call introspection twice unnecessarily

If the filter chain has already introspected the token and created an `Authentication`, the Controller should not call `introspect` again just to read `sub` or `scope`. Verified metadata can be retrieved from `SecurityContext`, unless the business logic has an explicit **revalidation at use time** requirement that is specifically designed and latency-measured.

### Introspection is not a user profile API

The RS may receive `sub`, `client_id`, `scope`, `aud`, and some metadata, but introspection **does not replace a UserInfo/profile API or personal-data authorization workflows**. Do not automatically send username/email in every response if the RS only needs to know scopes.

## 10. Error classification: an inactive token is different from an AS failure

This is one of the most important security requirements of invoking introspection:

| Event | Meaning | RS action |
|---|---|---|
| HTTP 200 + `{"active": true}` | The AS recognizes the token as active at the time of inspection. | Continue checking metadata/authorization. |
| HTTP 200 + `{"active": false}` | The token is inactive, does not exist, or the RS is not allowed to know its state. | Reject the credential. |
| AS HTTP 401/403 | The RS is not authorized to use the introspection endpoint or RS credentials are wrong. | Do not grant access; alert operations of RS configuration/permission error. |
| AS HTTP 429 | The AS is rate-limiting. | Do not grant access when no valid cache exists; handle backoff/overload. |
| AS HTTP 5xx/timeout | No reliable state conclusion available. | **Fail closed**, classify as dependency failure. |
| Network/TLS/certificate failure | No trusted channel to the AS. | Do not fall back to plaintext, do not grant access. |
| HTTP 200 but malformed JSON schema/wrong `active` type | Invalid protocol response. | Do not grant access; monitor integration error. |
| AS active but `aud` does not match | Token is not intended for the target RS. | Reject according to audience policy. |
| AS active but missing scope | Token lacks permission for the operation. | Authentication may succeed; authorization returns 403 per policy. |

In Spring Security, invalid token errors typically pass through introspection exceptions such as `BadOpaqueTokenException`; AS/HTTP/protocol errors may pass through the `OAuth2IntrospectionException` group or exception chain depending on version/adapter.

**Do not assert that every AS error is converted to HTTP 503 by Spring by default**. The specific status depends on filter/exception translation and configuration. If an API wants to distinguish 401 invalid token from 503 AS unavailable, it must check and configure this explicitly **without turning any error into authenticated success**.

### Dangerous anti-pattern

```text
try:
    principal = introspect(token)
catch any_error:
    principal = previous_known_principal_or_guest
    principal.authenticated = true
return principal
```

This is **fail open**: a revoked, expired, or completely unknown token could be used during an AS outage. When verification fails and no valid unexpired cache entry exists, you must **reject**.

## 11. Checking audience at the RS: `active: true` is not enough

An active token may have been issued by the AS for `payments-api`. If `orders-api` only looks at `active:true` and accepts the token, an attacker can **try using a token on the wrong resource**.

### Decorator for `OpaqueTokenIntrospector`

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
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Gọi AS qua delegate trước khi tin metadata.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException(
                    "Access token audience does not match this API");
        }
        return principal;
    }
}
```

**Assumption:** The AS/adapter provides `aud` as a string or a `Collection`, and the RS has **one fixed audience**. For a gateway routing to multiple RSs, the audience of **the trusted matched target route** must be determined, not by taking `expectedAudience` from a self-declared header.

### Bean configuration with the decorator

```java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret) {
    OpaqueTokenIntrospector base =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                    .clientId(clientId)
                    .clientSecret(clientSecret)
                    .build();
    return new AudienceCheckingIntrospector(base, "api://orders");
}
```

**This is a replacement bean** for the simple bean in Section 8, not adding multiple beans with the same name in one configuration. Java imports are used as in Section 8 and the decorator class.

### Do not check audience by substring

```text
SAI:  "api://orders-private".contains("orders") -> true
ĐÚNG: expectedAudience.equals(actualAudience)
```

Similarly, check `scope` via exact authorities, **do not use `scope.contains("read")`** to allow a similarly named scope. Do not mistake `client_id` for audience; the Client issued a token does not itself determine which API is allowed to accept the token.

## 12. Scope, subject, tenant, and object-level authorization

After introspection, Spring Security typically maps scopes:

```text
scope = "orders:read orders:write"
  -> "SCOPE_orders:read"
  -> "SCOPE_orders:write"
```

Applied at the route:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

However, if the endpoint is `GET /orders/42`, the business layer still needs to check:

```text
token active = true
aud = api://orders
scope contains orders:read
sub = user-123

order 42 belongs to user-999
  -> DENY (dù 3 kiểm tra đầu đạt)
```

**Scope is an operation permission boundary, not a replacement for object authorization**. If multi-tenant, the `tenant` and trusted issuer must be bound before looking up resources. With the `client_credentials` grant there may **not be a user `sub`** in the way the application expects; check the principal appropriately for the token type.

### When `sub` is missing

`sub` is optional in RFC 7662. If an RS processes orders per user and the subject is missing, **never assign all orders to a default account**. There must be an appropriate identity/authorization contract or the operation requiring a principal must be rejected.

### PII and `username`

The AS does not need to return `username`/email if the RS only needs a pseudonymous subject to check ownership. The more metadata returned, the more copies can end up in logs, caches, or traces. **Introspection supports privacy when the AS filters responses per RS**, but Spring must also avoid logging all of `principal.getAttributes()`.

## 13. Time claims and revocation: avoid inferring active yourself

The AS may use `exp`, `nbf`, token state, and grant revocation to determine `active`.

| Field/condition | Meaning | Note |
|---|---|---|
| `exp` | Token expires at epoch seconds. | If `now >= exp` (without leeway), do not allow the token even if the DB record still exists. |
| `nbf` | Token is not yet valid before this time. | `now < nbf` must not be used. |
| `iat` | Issuance time, not expiration. | Do not use `iat + assumed TTL` in place of `exp`/authoritative AS state. |
| `revoked` | Internal state stored by the AS; may not appear in the response. | A token can become inactive **before** `exp`. |
| `active` | AS conclusion combining the conditions it applies. | The RS still checks audience/scope and its own contract. |

### Java data types differ from raw JSON

Over HTTP, RFC 7662 uses integer epoch seconds. `SpringOpaqueTokenIntrospector` may **normalize claims into appropriate Java types** when creating the principal. Do not blindly cast `principal.getAttribute("exp")` to `Long`/`Instant` without checking the Javadoc and contract of the running version.

### Why is time checking still needed at the RS?

If the AS by contract already guarantees `active` includes expiry, the RS can trust the conclusion under the online model. However, when the RS **caches a positive response**, it must know `exp`/TTL and not use active metadata past expiration. Systems with strict policies may additionally check `nbf`/issuer/tenant at the RS layer, but must avoid diverging from the AS's interpretation.

### Revocation endpoint is not introspection endpoint

- **RFC 7009:** The Client has the right to ask the AS to revoke a token/grant.
- **RFC 7662:** The RS asks the AS whether a token is currently active.

HTTP 200 from a revocation endpoint is not proof that every RS already knows the token is inactive. **Caching and replication can delay** state propagation; end-to-end revocation SLA must be measured.

## 14. Customizing outgoing HTTP requests: proceed with caution

`SpringOpaqueTokenIntrospector` has an extension point `setRequestEntityConverter(...)` to change how a token string is converted into a Spring `RequestEntity<?>` sent to the AS, useful when the AS requires **request extensions** per profile.

Example asking the AS to receive additional verified context:

```text
POST /oauth2/introspect
Authorization: Basic <RS-credential>
Content-Type: application/x-www-form-urlencoded

token=A&token_type_hint=access_token&resource=api%3A%2F%2Forders
```

**This is an illustrative extension**; `resource` in an introspection request **is not a required RFC 7662 field** and the AS should only trust it when the RS is authenticated/authorized for the corresponding resource. `resource` in an authorization request under **RFC 8707** also has its own semantics/usage point; do not conflate the two contracts unconditionally.

When using a custom request converter, you must:

1. **Keep HTTP POST**, the correct `Content-Type`, and the `token` parameter.
2. Ensure **the RS's own client authentication** and TLS, without accidentally dropping headers.
3. Properly encode form values, without placing the raw token in the URI or logged headers.
4. Include only **trusted resource context** (matched route, issuer/tenant), rather than forwarding unverified self-declared data.
5. Test that the AS supports the extension and responds appropriately; do not create a token introspection oracle for an unauthorized RS.

**A custom request converter is not required in standard configurations.** Default configuration via introspection URI/credentials is sufficient for common RFC 7662 usage.

### Customizing claims differs from customizing the HTTP request

`SpringOpaqueTokenIntrospector#setAuthenticationConverter` (in the introspector API) maps claims returned by the AS into an `OAuth2AuthenticatedPrincipal`, unlike the provider's **`OpaqueTokenAuthenticationConverter`** which converts **principal + token into an `Authentication`**. The two converters operate at **two different layers**.

Do not use either converter to legitimize an inactive/unknown token or self-grant `ROLE_ADMIN` when authoritative data is missing.

## 15. When to use `RestClientOpaqueTokenIntrospector`?

**Spring Security 7.1+** provides `RestClientOpaqueTokenIntrospector` using Spring `RestClient`. This is the choice when a project wants to integrate with the RestClient HTTP client stack and customize connectors and timeouts using supported APIs.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;

// Chỉ dành cho Spring Security 7.1+.
@Bean
OpaqueTokenIntrospector restClientIntrospector(
        String introspectionUri, String clientId, String clientSecret) {
    return RestClientOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();
}
```

This is an **illustrative method snippet**: the three parameters must be injected by the application from configuration or defined beans, and do not automatically exist in the Spring context if unconfigured. **Do not use this class on Spring Security 7.0 or 6.x**.

| Option | Relevant version | Things to note |
|---|---|---|
| `SpringOpaqueTokenIntrospector` | Available since 5.x branch (Javadoc notes since 5.6). | Builder since 6.5; HTTP API uses `RestOperations` in configuration options. |
| `RestClientOpaqueTokenIntrospector` | Since **7.1**. | Communicates via `RestClient`; HTTP client customization depends on version capabilities. |
| Custom/decorator `OpaqueTokenIntrospector` | Per the interface in the Resource Server module. | Must uphold the contract: return a principal only when the token is **actually verified**. |
| `ReactiveOpaqueTokenIntrospector` | Spring WebFlux. | Reactive types/non-blocking pipeline; do not mix with Servlet provider. |

**Do not create two introspector beans of the same type without specifying a qualifier/config** and expect the filter chain to pick the right one automatically. Test the Spring context and verify which bean the Resource Server actually uses.

## 16. Caching introspection: optimizes performance but introduces revocation delay

Every online introspection call increases **latency** and AS load. Caching results can help throughput and availability within an allowed window, but **reduces freshness** of token state.

### Example of the problem

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A, nhận active=true
T2: RS cache active=true trong 60 giây
T3: AS revoke A tại thời điểm T1+10 giây
T4: Client/attacker dùng A, cache vẫn cho phép (nếu policy cho phép)
T5: Cache hết TTL hoặc nhận invalidation, RS hỏi lại AS
T6: AS trả active=false, RS từ chối A
```

**You cannot both cache state for 60 seconds and guarantee revocation takes effect in under 5 seconds** without an invalidation/consistency mechanism meeting that threshold.

### Bounding positive TTL

```text
remaining_lifetime = max(0, exp - now)
allowed_cache_ttl = min(
    local_cache_ttl,
    AS_permitted_ttl,
    remaining_lifetime,
    revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

The names `AS_permitted_ttl` and `revocation_freshness_budget` are **deployment policies/contracts**, not standard RFC 7662 JSON fields. If `exp` is missing and no other contract guarantees TTL, do not cache indefinitely.

### Cache keys must include trust context

| Cache key component | Why |
|---|---|
| Trusted issuer/AS | Identical tokens from two ASs must not be mixed. |
| Tenant/policy | Prevent reading metadata belonging to another tenant. |
| Safe token lookup tag | Avoid storing/logging raw tokens in multiple unnecessary places. |
| Resource Server/audience or introspection caller permission | The AS may return different metadata for different RSs. |
| Token kind/binding context | Preserve the right token profile and DPoP/mTLS verification requirement. |

**Do not cache “DPoP request already had a valid proof” to skip checking a new proof** on subsequent requests. An active token cache may be used for metadata, but sender binding, proof freshness, and object permissions must still be verified on the current request.

### Negative caching?

If the AS returns `active:false`, short caching can reduce token-scanning load, but newly issued tokens/replica lag, policy, and how negative caching may affect data must be considered. **Do not turn a timeout or AS HTTP 5xx into a fake “invalid token” negative cache entry**.

## 17. Timeouts, retries, bulkheads, and circuit breakers

Introspection is a **network dependency on the API request path**, so fault tolerance must be designed:

1. **Finite connect/read timeouts**, smaller than or compatible with the API latency budget.
2. **Connection pool and concurrency limits** so the number of requests waiting on the AS does not grow unboundedly.
3. **Very cautious retry/backoff:** many RSs retrying together can cause a cascading load storm when the AS is degraded; avoid unbounded retries.
4. **Circuit breaker/bulkhead** to limit the blast radius of an AS outage on the entire API.
5. **Rate-limit token probing** so an attacker cannot force the AS to introspect thousands of random strings.
6. **Circuit-open fallback:** use only a policy-permitted unexpired cache entry or **reject**, never assume a token is active.
7. **Observe metrics** for latency, 2xx/4xx/5xx, errors/cache hits with bounded label cardinality, excluding raw tokens.

### Do not mask dependency errors

```text
AS returns 401 for RS credential:
    -> CONFIGURATION / AUTHENTICATION TO AS FAILURE
    -> do not return principal

AS returns 200 {"active":false}:
    -> TOKEN INACTIVE / UNKNOWN
    -> do not return principal

AS timeout:
    -> NO TRUSTED VALIDATION RESULT
    -> do not return principal, unless valid permitted cache applies
```

**Fail closed** means **not granting access when required authentication evidence is missing**, not necessarily always returning HTTP 401. An API may return 503 for AS unavailable, but exception mapping and tests must be designed according to the actual Spring Security version.

### SLO measurement suggestions

Measure introspection latency at p50/p95/p99 percentiles, number of calls per API request, concurrency, cache age, and **revoke commit → RS starts rejecting** time. If AS timeouts exhaust Servlet threads, increasing the thread count is not a long-term solution; wait times must be bounded and the dependency protected.

## 18. Multiple ASs, tenants, and API Gateways

A system may have multiple ASs/issuers or a gateway serving multiple backends. Do not use an introspection URL supplied directly by the Client:

```text
Client sends:
    Authorization: Bearer A
    X-Introspection-Url: https://attacker.example/introspect

SAI:
    RS introspects A at X-Introspection-Url
    -> raw token A có thể bị tiết lộ cho attacker
```

### Trusted architecture

- **Issuer/tenant routing** is based on internal configuration, trusted API domain/route, or token context already verified by the AS, **never trusting a raw opaque token's self-declared issuer**.
- Use a **per-AS introspector** with separate credentials; do not send AS A's credentials to AS B.
- Verify the audience matches the **target API**, not just the gateway hostname.
- The AS must **authorize introspection callers**; RS A must not freely query sensitive metadata of RS B's tokens.
- The gateway checks token/binding per route and forwards internal identity context over an authenticated channel; backends must not trust `X-Verified-Subject` sent directly from the Internet.

### Wrong-audience token example

```json
{
  "active": true,
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

`orders-api` must **reject**, even if the AS returns `active:true`. This is an **authorization boundary failure**, which cannot be solved merely by increasing introspection call frequency.

### Tokens with multiple audiences

The AS may issue a token allowed at multiple RSs, but **metadata disclosure**, cross-service correlation, and scope policy must be considered. Where strong isolation is required, consider narrow-audience tokens or token exchange per AS policy; do not use multi-audience as an excuse to skip per-route authorization.

## 19. Sender binding and replay: what to check after introspection?

A DPoP-bound or mTLS-bound token can still be an **opaque string**. The AS returns binding metadata via a supported profile:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

**`active:true` and `cnf.jkt` do not themselves prove that the request presenter holds the private key.** With **DPoP (RFC 9449)**, the RS must verify the request-bound JWT proof (`htm`, `htu`, `iat`, `ath`, `jti`/nonce), signature, and that the key thumbprint matches `cnf.jkt`. With an **RFC 8705** mTLS-bound token, the RS compares the authenticated TLS certificate thumbprint against `cnf["x5t#S256"]`.

**The default Spring opaque Bearer pipeline must not be treated as a full DPoP/mTLS validator**. If a route requires a sender-constrained token, middleware/adapters must be added to validate the proof/certificate according to the corresponding profile and **never downgrade a bound token to Bearer** when proof is missing.

### Bearer replay even when introspection succeeds

```text
Client uses token A legitimately -> introspection active=true
Attacker steals same Bearer token A -> introspection active=true again
```

The AS may still recognize the token as active; introspection does not identify who is holding the Bearer string. Narrow scopes, exact audience, short TTL, revocation, and sender binding are independent layers that reduce risk.

## 20. Unit testing an introspector with a fake delegate

To test **business logic around introspection**, a fake `OpaqueTokenIntrospector` can be created in JUnit. There is no need to call a real AS for decorator unit tests.

### Creating a valid fake principal

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionDelegationTest {
    @Test
    void returnsVerifiedSubjectAndScope() {
        OpaqueTokenIntrospector fake = token -> {
            assertEquals("opa_TEST_TOKEN", token);
            return new DefaultOAuth2AuthenticatedPrincipal(
                    "user-123",
                    Map.of(
                        "sub", "user-123",
                        "aud", List.of("api://orders"),
                        "scope", "orders:read"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
        };

        var principal = fake.introspect("opa_TEST_TOKEN");
        assertEquals("user-123", principal.getAttribute("sub"));
        assertTrue(principal.getAuthorities().stream()
                .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }
}
```

**The fake above constructs a principal directly** and does not prove the AS can authenticate such a token. It only tests the **Java API contract and logic**. Integration tests must use a mock HTTP AS or a real test AS.

### Testing the decorator rejecting a wrong audience

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceDecoratorTest {
    @Test
    void deniesTokenIntendedForAnotherResource() {
        OpaqueTokenIntrospector fake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-123",
                    Map.of("sub", "user-123", "aud", List.of("api://payments")),
                    List.of());

        var checked = new AudienceCheckingIntrospector(
                fake, "api://orders");

        assertThrows(BadOpaqueTokenException.class, () ->
                checked.introspect("opa_TEST_PAYMENTS_TOKEN"));
    }
}
```

This test assumes `AudienceCheckingIntrospector` from Section 11 already exists in source. Do not use production tokens as fixtures and do not log raw tokens on assertion failure.

## 21. Integration test: fake AS returning HTTP introspection

Unit testing a fake introspector does not verify:

- The actual URL/method/request body Spring sends to the AS.
- RS authentication via Basic/mTLS or the mechanism required by the AS.
- JSON parsing, types, and scope mapping.
- Timeout/TLS/HTTP error handling.
- Spring Servlet filter, `SecurityContext`, and HTTP 401/403.

Therefore, integration tests with a mock HTTP server/WireMock or a test AS instance are needed. **There is no need to hit a production AS** to trigger simulated errors.

### Example HTTP contract to assert

```text
Incoming RS request:
    GET /orders/42
    Authorization: Bearer opa_CANARY_VALID

Outgoing AS request:
    POST /oauth2/introspect
    Authorization: Basic <test-rs-credential>
    Content-Type: application/x-www-form-urlencoded
    body contains token=opa_CANARY_VALID

Mock AS response:
    HTTP 200
    {"active":true,"scope":"orders:read","aud":["api://orders"]}

Expected:
    Authentication created
    SCOPE_orders:read present
    route authorization reaches business check
```

When testing **metadata returned by the AS**, also test `scope` as a string, `aud` as a string and collection, `exp` at time boundaries, pseudonymous subject, and the absence of username if required by the privacy contract.

### Testing HTTP invalid token

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

The RS is expected **not to grant access** and typically returns 401 with a Bearer challenge per configuration. AS HTTP 200 is the **success of the introspection request**, not the success of the credential.

### Testing HTTP errors

Simulate 401, 429, 503, slow responses, connection resets, and malformed JSON at the AS. In all cases **without a valid cache entry**, the protected API must not return data. HTTP status code classification must follow the application's **actual** exception handlers, not assert based on the assumption that Spring always returns 503 by default.

## 22. Complete test matrix

| Group | Test case | Expected |
|---|---|---|
| **HTTP request** | AS receives form-encoded POST with the right `token`. | RS does not send raw token via URL/GET. |
| **RS credential** | Valid introspection credential. | AS processes the request per RS permissions. |
| **Invalid RS credential** | AS HTTP 401/403. | No authenticated principal created; configuration error detected. |
| **Token active** | Response `active:true` with valid metadata. | Spring creates principal/authorities; continues to authorization. |
| **Token inactive** | `active:false`. | Reject access token; do not return sensitive metadata. |
| **Schema** | `active="true"` as a string. | Do not coerce to Boolean and grant access. |
| **Token type hint** | With or without `token_type_hint` per client config. | AS still handles hint per RFC; RS does not treat hint as authentication. |
| **Scope** | `scope="orders:read orders:write"`. | Corresponding authorities `SCOPE_orders:read`/`SCOPE_orders:write`. |
| **Missing scope** | POST requires `orders:write` but token only has `orders:read`. | Reject, usually 403, no side effects. |
| **Correct audience** | `aud=api://orders`. | May proceed if all other conditions pass. |
| **Wrong audience** | `aud=api://payments`. | Reject even if `active:true`. |
| **Missing audience** | RS requires aud but AS does not return it. | Fail closed per contract; do not infer from `client_id`. |
| **Tenant** | Tenant A token calls tenant B API. | No access to another tenant's data. |
| **Subject/ownership** | Token has read scope but object belongs to another subject. | Object authorization rejects. |
| **Expired** | `exp` past due or AS returns inactive. | Reject even if Token Store record still exists. |
| **Revoked** | AS commits revoke, RS re-introspects. | Receives `active:false` after cache policy window. |
| **Stale cache** | Positive cache exceeds `exp`/allowed TTL. | Do not use to grant access. |
| **AS no-store** | Response `Cache-Control: no-store`. | Do not create cache violating the directive. |
| **AS outage** | Timeout/5xx, no valid cache. | Fail closed, do not grant access. |
| **AS returns malformed JSON** | Missing `active` or wrong type. | Do not create successful Authentication. |
| **Multi-AS** | Token/issuer of AS A goes through AS B's introspector. | Do not leak token to wrong destination, do not grant access against policy. |
| **Token binding** | DPoP/mTLS-bound token missing proof/cert. | Binding-required route rejects. |
| **Privacy** | Introspection does not return username. | RS still verifies scope/subject alias sufficiently; does not log raw token. |
| **Replay** | Attacker has an active raw Bearer token. | Threat model recognizes introspection limitations; separate mitigation. |
| **Performance** | Many concurrent requests or token guessing. | Rate limit/bulkhead and metrics; do not exhaust AS resources. |

### Testing time with a fake clock

```text
T0: token active, exp=T0+600
T1: introspection active=true, cache until T1+TTL
T2: AS revoke token
T3: cache hit có thể còn dùng theo policy
T4: TTL/invalidation hội tụ, introspect lại -> active=false
T5: RS phải từ chối
```

Measure actual **revocation commit → RS denial** across multiple nodes/regions; do not only check that the AS returns `active:false` in a single test. Do not use `sleep` to infer exact boundaries when a fake clock can be injected and the cache controlled.

## 23. Common design mistakes

| Anti-pattern | Harm | Remediation |
|---|---|---|
| Putting raw token in GET introspection query. | Token leaked via URL/logs/history. | POST form body + HTTPS, redact body/logs. |
| Using Client bearer token as RS password to call introspection. | Confuses trust boundary and may leak token. | RS has separate credentials authorized by the AS. |
| Trusting HTTP 200 without checking `active`. | Inactive tokens could still be granted access. | Check Boolean `active:true`. |
| Coercing `active="true"` string as valid. | Schema flaw leads to false authentication. | Strict validation. |
| Treating `token_type_hint` as token verification result. | Fooled by self-declared token type. | Real AS lookup and token kind policy. |
| Configuring introspection URI from Client header. | SSRF, sending raw token to attacker server. | Trusted internal URI/issuer allowlist. |
| Checking only scope, skipping audience/tenant. | Valid token used against the wrong API. | Exact audience and tenant checks. |
| Checking only `active:true` then reading any object. | BOLA/IDOR. | Object-level authorization. |
| Catching all exceptions and returning a successful principal. | **Fail open** during AS outage. | Do not grant access without evidence. |
| Returning 401 “token expired” for all AS 5xx. | Masks dependency errors and causes login/refresh storms. | Classify errors per API contract. |
| Caching `active:true` past `exp` or `no-store`. | Expired/revoked tokens remain usable. | TTL/invalidation and measure SLA. |
| Caching metadata without distinguishing AS/tenant/RS. | Cross-tenant/cross-resource privilege. | Namespaced cache key/trust context. |
| Logging introspection `Authorization`/request body. | Leaks bearer tokens and RS credentials. | Redaction + safe audit reference. |
| Treating `sub` as a fixed username/email. | Privacy violation, wrong principal mapping. | Pseudonymous subject and authoritative contract. |
| Assuming `cnf.jkt` automatically checks DPoP proof. | Sender-bound token gets downgraded. | DPoP/mTLS middleware at RS/gateway. |
| Creating two introspector beans without clarity on which is used. | Security filter chain may use the wrong AS/policy. | Explicit bean/qualifier and integration tests. |
| Using 7.1 RestClient introspector on Spring Security 7.0. | Class-not-found/compile error. | Check version Javadoc, use Spring introspector. |
| Mixing Servlet `OpaqueTokenIntrospector` with WebFlux. | Wrong reactive API, prone to blocking. | `ReactiveOpaqueTokenIntrospector` matching the stack. |
| Unit testing only fake principals, without testing HTTP AS. | Misses form/credential/timeout/schema bugs. | Integration tests with a fake AS. |

## 24. Production readiness checklist and self-check questions

1. **Choose the right stack and version**: Servlet `OpaqueTokenIntrospector`; Spring builder 6.5+, RestClient introspector 7.1+.
2. **Identify trusted AS/issuer** and HTTPS introspection URI; do not let the Client choose the endpoint.
3. **RS has dedicated introspection credentials**, authenticated and authorized by the AS to view tokens/audiences.
4. **HTTP POST `application/x-www-form-urlencoded` with `token`**, never putting credentials in the URL.
5. **Strict response validation**: Boolean `active`, metadata per contract; HTTP 200 can accompany inactive.
6. **Configure Spring Resource Server properly** and verify the filter chain/provider/introspector is called when a Bearer header is received.
7. **Use scope-derived authorities accurately**, without substrings; also check business/object authorization.
8. **Check audience/tenant/issuer** per target route/RS, rejecting tokens that are active but for the wrong resource.
9. **Distinguish token errors from AS errors**; every unverified case must fail closed.
10. **Timeouts, circuit breaker/rate limit, and cache policy** per SLO; never let cache exceed `exp` or violate `no-store`.
11. **Measure end-to-end revocation SLA**, including caches/replicas/nodes/regions.
12. **Do not log tokens, Basic credentials, or PII**; limit metadata responses per RS permissions.
13. **Verify DPoP/mTLS separately when tokens are bound**, without falling back to Bearer.
14. **Include unit + HTTP integration + fault-injection tests**, covering active/inactive, schema, audience, scope, expired/revoked, AS outage, and ownership.

### Review questions

**1. If introspection returns HTTP 200 but the body is `{"active":false}`, may the RS allow the request?**  
No. HTTP 200 only states that the introspection request was processed according to protocol; whether the token is recognized by the AS is determined by `active`.

**2. What does `OpaqueTokenIntrospector.introspect(String)` return on success?**  
An `OAuth2AuthenticatedPrincipal` with the verified token's attributes/authorities; it does not return just a Boolean.

**3. What must the RS authenticate to the AS with?**  
With credentials or a mechanism accepted and authorized by the AS **specifically for introspection**; do not use a user's access token as the RS client secret.

**4. Why is `active:true` not enough for `GET /orders/42`?**  
The token may have the wrong audience, lack scope, have the wrong tenant, or the subject may not own the order. Authentication and authorization must be separated.

**5. When the AS times out, should a last-known-principal with an expired cache TTL be used?**  
No. If there is no valid verification result still within TTL/policy, you must fail closed.

**6. Does a DPoP-bound opaque token need additional checks beyond introspection?**  
Yes. You must verify the proof JWT, key binding, request binding, and anti-replay; merely seeing `cnf.jkt` in metadata does not prove sender possession.

**7. Can Spring Security 7.0 use `RestClientOpaqueTokenIntrospector`?**  
No. That class has been available since **7.1**. In 7.0/6.5, `SpringOpaqueTokenIntrospector` can be used with the corresponding API.

### Key takeaway

**`OpaqueTokenIntrospector` is the trusted bridge between the Resource Server and the Authorization Server's token state.** It sends the token via **form-encoded HTTP POST over TLS**, with **the RS's own credentials**, verifies that the response has **`active:true`**, and converts metadata into an **`OAuth2AuthenticatedPrincipal`** for Spring Security. For an API to be secure, there must also be **exact audience/scope, object permissions, expiration/revocation, cache freshness, resilience/fail-closed behavior, privacy, and sender binding when required**. Introspection answers **whether a token is valid according to the AS**, not by itself **who is presenting a stolen Bearer token**.

### Standards and official references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector.Builder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.Builder.html)
- [Spring Security API — RestClientOpaqueTokenIntrospector (7.1+)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
