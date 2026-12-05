# Parsing Custom Responses

An **OAuth 2.0 Resource Server (RS)** receiving an opaque access token cannot rely on the token string's contents to read permissions by itself. The RS typically calls the **Authorization Server (AS)** via the RFC 7662 **token introspection** endpoint to verify whether the token is active, which audience is permitted to use it, what scopes were granted, and when it expires. In Spring Security, **`OpaqueTokenIntrospector`** is the boundary turning a raw token into a **trusted `OAuth2AuthenticatedPrincipal`**.

In real-world systems, not every AS returns metadata formatted identically to the application's expectations. Some add `permissions` or `tenant_id`, some return `aud` as a string or a list, and some need an old scope mapped to a new authority. Therefore, developers need **custom response parsing**, yet **must not accidentally turn unverified data into a valid `Authentication`**.

The lesson **“Parsing Custom Responses”** belongs to the **Custom introspector** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module covers opaque tokens in OAuth 2.0, comparing them with JWTs and how RSs verify via introspection, while managing scope, audience, expiration, revocation, caching, and fault tolerance. This lesson focuses on **safe parser/adapter design**, choosing the right Spring Security extension point, building type-checked Java examples, distinguishing HTTP errors from `active:false`, and testing abnormal responses.

> **Invariant principle:** Customizing **metadata representation** is not customizing the **truth of token validity**. A custom parser must not turn `active:false` into `true`, fabricate scope/audience/expiration, swallow TLS/timeout errors, or create a principal when the AS has not confirmed the token.

**Technology scope:** Main examples follow **Spring Boot 3.x / Spring Security 6.5+** on Servlet/Spring MVC. For Spring Security 7 and Spring Boot 4, cross-check real packages/APIs and BOM; for WebFlux, use `ReactiveOpaqueTokenIntrospector`. All hostnames and credentials are fake data.

## 1. What does parsing custom responses actually mean?

This phrase has **three distinct levels**, each requiring a different extension point:

| Level | Need | Where to implement |
|---|---|---|
| **A. Normalizing verified metadata** | Convert string `aud` to a list, check `tenant_id`, retain only needed fields | `OpaqueTokenIntrospector` decorator after delegate succeeds |
| **B. Customizing principal/authority mapping** | Scope `order.read` to `SCOPE_orders:read` per allowlist; grounded principal rename | Decorator or `SpringOpaqueTokenIntrospector#setAuthenticationConverter` |
| **C. Parsing proprietary wire responses** | AS returns JSON wrapped in `data`/`payload`, non-RFC-7662 JSON, custom content-type | Prefer fixing/adapting at AS; only if impossible build client + parser + introspector |

**Do not start at level C when only level A or B is needed.** Rewriting the HTTP client, Basic/mTLS credentials, JSON parser, and exception mapping means taking on many security responsibilities the framework already handles.

### 1.1. Illustrative scenario

The AS returns a compliant response with extensions:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "permissions": ["order.view", "order.export"]
}
```

The RS needs to:

1. Verify `active=true` through a standard introspector.
2. Ensure `aud` contains `orders-api`.
3. Ensure `exp` has not expired per security contract.
4. Read `tenant_id` as a non-blank `String`.
5. Only map `order.view` to `SCOPE_orders:read` when permitted by policy (no granting new permissions beyond AS authorization).
6. Return principal/authorities with the fields actually needed by the Orders API.

This is **custom metadata parsing**, not necessarily a **custom wire protocol**.

## 2. RFC 7662 is the foundational contract

An introspection request typically looks like:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS-CLIENT-CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE-ACCESS-TOKEN>&token_type_hint=access_token
```

The AS returns HTTP 200 with JSON:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "scope": "orders:read orders:write",
  "sub": "employee-123",
  "aud": "orders-api",
  "iss": "https://auth.example.test",
  "iat": 1893451200,
  "exp": 1893456000
}
```

Under **RFC 7662**, `active` is a **required JSON boolean field**. `scope`, `client_id`, `token_type`, `sub`, `aud`, `iss`, `exp`, and many other metadata fields **are not all required by the RFC**. However, the AS and RS **may need a stricter contract than the RFC** when using audience, scope, expiration, or tenant for decisions.

### 2.1. Inactive response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

The AS may return inactive for expired tokens, revoked tokens, non-existent tokens, or tokens whose details the RS caller is not permitted to see. Per RFC 7662, when validly queried about an inactive token, the AS **should not return unnecessary metadata** to avoid leaking token/user state.

### 2.2. Do not equate HTTP 401 with an inactive token

| Result from AS | Interpretation | RS action |
|---|---|---|
| HTTP 200 + `{"active":true}` | Token accepted by AS at check time | Continue checking audience/scope/expiry and policy |
| HTTP 200 + `{"active":false}` | Token not confirmed active | Authentication failure, usually 401 at RS |
| HTTP 200 missing `active` | Invalid response | Grant no principal |
| HTTP 200 `"active":"true"` | Wrong type: string is not boolean | Grant no principal |
| HTTP 401 from introspection endpoint | **RS caller** is unauthenticated/unauthorized to AS | Report integration error; do not conclude user token is inactive |
| HTTP 429/5xx/timeout | AS did not provide trustworthy status | Fail closed; classify dependency failure |
| HTTP 200 + malformed JSON | Cannot parse reliably | Fail closed; log safe error code |

**Do not write `Boolean.parseBoolean(String.valueOf(value))` as a way to “accommodate” any `active` value** if the AS does not provide a proper boolean; it can mask contract bugs and turn the system into a permissive parser hard to audit.

## 3. Spring Security pipeline: where the parser participates

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as SpringOpaqueTokenIntrospector
    participant A as Authorization Server
    participant M as Custom Metadata Mapper
    participant S as SecurityContext
    C->>F: Authorization: Bearer AT1
    F->>P: BearerTokenAuthenticationToken (chưa xác thực)
    P->>I: introspect(AT1)
    I->>A: HTTP POST /introspect + RS credentials
    A-->>I: HTTP 200, active=true + metadata
    I-->>M: Verified OAuth2AuthenticatedPrincipal
    M->>M: Check aud/exp/tenant, map authorities
    M-->>P: Mapped OAuth2AuthenticatedPrincipal
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>F: Authentication thành công
    F->>S: Lưu authentication của request
```

`OpaqueTokenIntrospector` **returns a principal** rather than directly returning an `Authentication`. `OpaqueTokenAuthenticationProvider` uses the verified result to build `BearerTokenAuthentication` via a converter. Therefore, a metadata-parsing decorator should usually **return a normalized principal**, not replace the entire `AuthenticationProvider` or set `SecurityContextHolder` manually.

### 3.1. When the introspector fails

```mermaid
flowchart TD
    A[Bearer token từ request] --> B[Trusted introspector]
    B --> C{AS trả phản hồi đáng tin?}
    C -->|Không, lỗi transport/protocol| X[Fail closed: dependency error]
    C -->|Có| D{active boolean = true?}
    D -->|Không| Y[Authentication failure]
    D -->|Có| E[Verified principal]
    E --> F{aud/exp/tenant đủ theo policy?}
    F -->|Không| Y
    F -->|Có| G[Map metadata/authorities]
    G --> H[BearerTokenAuthentication]
    H --> I[Route/object authorization]
```

**There is no path `timeout → anonymous principal → private API`**. The anonymous option only makes sense when a request **presents no verified credential** and route policy permits it, not as a rescue for an unverifiable bearer credential.

## 4. Data types: raw JSON is not identical to a typed principal

A wire JSON response has:

```json
{
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

After Spring's introspector processes it, `principal.getAttribute(...)` values **may already be converted**:

- `scope`: may be a `Collection<String>` instead of a raw space-delimited `String`.
- `aud`: may have been normalized into a list.
- `exp`: may have become an `Instant` instead of a `Long`.
- `iss`: may be converted by a converter into a `URL` or profile-defined type.
- Extension fields: may still be `String`, `List<?>`, `Map<?,?>` from the JSON decoder.

**Do not cast all fields assuming their original JSON shapes**. What matters is separating **wire parser** (JSON → Java types), **claims converter** (types → canonical claims), and **policy validator** (canonical claims → accept/deny).

### 4.1. Recommended data-type matrix

| Field | Input RFC/contract | Expected type after normalization | When invalid |
|---|---|---|---|
| `active` | JSON boolean | Handled by trusted introspector | Reject; do not coerce from string/number |
| `scope` | Space-delimited JSON string per RFC 7662 | Collection of individual scopes | Reject/omit per policy; do not add scopes yourself |
| `aud` | Audience string or list per profile/AS | Set/list of audiences | Reject when missing or wrong on RS needing audience |
| `exp` | Unix epoch **seconds**, integer when present | `Instant` | Reject if required yet missing/wrong/expired |
| `iat` | Unix epoch seconds when present | `Instant` | Check abnormal future timestamps if policy requires |
| `nbf` | Unix epoch seconds when present | `Instant` | Reject prior to effective time |
| `sub` | String identifier | String within issuer namespace | Do not infer email or tenant |
| `client_id` | String | String | Do not infer audience from it |
| `tenant_id` | Approved extension String | Issuer-scoped String/identifier | Do not trust client-supplied headers instead |
| `permissions` | Extension list/enum per AS contract | Allowlisted `Set<String>` | Do not grant arbitrary permissions |
| `cnf` | Confirmation object per sender-constraint profile | Structured binding metadata | Does not replace DPoP/mTLS proof verification |

**Extension fields have no uniform meaning across ASs.** Only parsers understanding the agreed schema/contract version should use extensions to grant permissions.

## 5. Five principles for safe parser design

### 5.1. Parse only from authenticated sources

Metadata governing permissions must come from an **identified AS over verified TLS**, or a trusted backing store. Do not read `scope`, `aud`, `tenant_id`, or `role` from client-set HTTP headers and merge them into a verified principal.

### 5.2. Fail closed when permission-deciding types/fields are invalid

If the Orders API requires `aud=orders-api` yet the response lacks `aud`, the parser must **reject**, not assign a default audience. If `exp` is required and has the wrong type, do not guess “1 hour remaining” either.

### 5.3. Allow extensions in a controlled way

You do not necessarily have to reject every unfamiliar JSON field because RFC 7662 permits extensions. Yet **do not use unknown fields to create authorities**. Only whitelist fields whose version, type, and meaning have been agreed upon by AS/RS.

### 5.4. Do not self-elevate privileges

A `permissions` string from the AS can be mapped to an authority if the contract allows it. Do not use substring `contains("admin")` or self-assign `ROLE_ADMIN` because the response has a role-like field. Mappings must be explicit and guarded by necessary scope/audience/issuer/client checks.

### 5.5. Do not leak tokens in parser errors

Do not attach raw `token`, HTTP request bodies, Basic secrets, raw responses, or stack contexts containing credentials to exceptions/public responses. Use error codes like `INTROSPECTION_SCHEMA_INVALID`, `AUDIENCE_MISMATCH`, `AS_TIMEOUT`, and safe request IDs.

## 6. Choosing the right Spring Security extension point

| API / extension point | Used for | What to avoid |
|---|---|---|
| `OpaqueTokenIntrospector` | Verify tokens and return verified principals | Returning fake principals without calling a trusted source |
| Decorator implementing `OpaqueTokenIntrospector` | Check audience, exp, tenant; map verified authorities | Swallowing delegate exceptions and creating `active:true` |
| `SpringOpaqueTokenIntrospector#setAuthenticationConverter` | Customize `OAuth2TokenIntrospectionClaimAccessor` → principal | Confusing this with creating HTTP requests or `BearerTokenAuthentication` |
| `OpaqueTokenAuthenticationConverter` | Build `Authentication` from verified principal/token | Only changing metadata yet taking on all auth factors |
| `ReactiveOpaqueTokenIntrospector` | Equivalent in WebFlux | Blocking HTTP client on Reactor event loop |
| AS-side adapter/gateway | Convert legacy wire payloads into RFC 7662 | Hiding `active=false` errors or skipping authentication |

**Two easily confused converters:**

```text
SpringOpaqueTokenIntrospector.setAuthenticationConverter(
    Converter<OAuth2TokenIntrospectionClaimAccessor,
              ? extends OAuth2AuthenticatedPrincipal>
)
    -> tạo / tùy chỉnh principal từ claims đã xác minh

OpaqueTokenAuthenticationConverter.convert(
    String rawToken,
    OAuth2AuthenticatedPrincipal verifiedPrincipal
)
    -> tạo Authentication cho Spring Security Provider
```

When the goal is simply **parsing custom responses**, prefer a **decorator** or **principal-creating converter**, rather than replacing the authentication filter yourself.

## 7. Basic Spring Boot configuration before customizing

With Spring Boot 3.x:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_RS_INTROSPECTION_CLIENT_SECRET}
```

These are the **Resource Server's credentials to call AS introspection**, not the user's token. Use runtime secret injection; do not commit real secrets into the repo or logs.

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Attention:** This is an illustrative security chain; adjust CSRF/session/CORS for real APIs. `anyRequest().denyAll()` denies routes not explicitly opened. For **stateless Bearer-only APIs not relying on cookies**, stateless sessions and dedicated CSRF can be configured per threat model; do not disable CSRF out of habit on BFF/cookie-based apps.

## 8. Sample extension response for custom parser handling

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "permissions": ["order.view", "order.export"],
  "policy_version": "orders-v3"
}
```

**Orders Resource Server requirements:**

- Only accept tokens approved by the AS.
- `aud` must include `orders-api`.
- `exp` is required and unexpired.
- `tenant_id` must be a non-empty String.
- `permissions`, if present, must be a list of allowlisted Strings; mis-typed fields must reject.
- Only map `order.view` when the token has `SCOPE_orders:read`; `order.export` requires `SCOPE_orders:export`.
- Do not reflect raw metadata in public APIs or logs.

## 9. Decorator: normalizing verified principals and checking policy

This is the **preferred pattern** when the AS already returns a compliant RFC 7662 response with only **custom extension claims**. `delegate` remains responsible for verifying `active`/HTTP/credentials; the decorator only works on the already-verified principal.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersMetadataIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public OrdersMetadataIntrospector(
            OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = delegate;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Không được bỏ qua bước này.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        if (!hasOrdersAudience(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Instant exp = parseExpiration(verified.getAttribute("exp"));
        if (exp == null || !exp.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Object tenantValue = verified.getAttribute("tenant_id");
        if (!(tenantValue instanceof String tenant) || tenant.isBlank()) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(verified.getAuthorities());

        // Đây là extension field từ verified AS metadata.
        Object permissionsValue = verified.getAttribute("permissions");
        if (permissionsValue != null) {
            if (!(permissionsValue instanceof List<?> permissions)) {
                throw new BadOpaqueTokenException("invalid_token");
            }

            for (Object rawPermission : permissions) {
                if (!(rawPermission instanceof String permission)) {
                    throw new BadOpaqueTokenException("invalid_token");
                }
                switch (permission) {
                    case "order.view" -> {
                        if (hasAuthority(authorities, "SCOPE_orders:read")) {
                            authorities.add(
                                new SimpleGrantedAuthority("ORDER_VIEW"));
                        }
                    }
                    case "order.export" -> {
                        if (hasAuthority(authorities, "SCOPE_orders:export")) {
                            authorities.add(
                                new SimpleGrantedAuthority("ORDER_EXPORT"));
                        }
                    }
                    default -> {
                        // Không cấp quyền cho extension chưa được phê duyệt.
                    }
                }
            }
        }

        Map<String, Object> attributes = verified.getAttributes();
        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), attributes, authorities);
    }

    private static boolean hasOrdersAudience(Object value) {
        if ("orders-api".equals(value)) {
            return true;
        }
        if (value instanceof Collection<?> audiences) {
            return audiences.contains("orders-api");
        }
        return false;
    }

    private static Instant parseExpiration(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (value instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null;
    }

    private static boolean hasAuthority(
            Collection<? extends GrantedAuthority> authorities,
            String required) {
        return authorities.stream()
            .anyMatch(a -> required.equals(a.getAuthority()));
    }
}
```

### 9.1. Why is this pattern safer than parsing tokens yourself?

1. `delegate.introspect(token)` is the **trusted verification point**. If the token is inactive or the AS cannot verify it, the delegate throws an exception; the wrapper **creates no principal**.
2. Audience is mandatory; not inferred from `client_id` or the `Host` header.
3. Expiration is mandatory per **Orders policy** and compared against an injected `Clock`, enabling exact boundary tests. RFC 7662 does not mandate `exp` for every AS.
4. `tenant_id` is used only when properly typed; never take tenant from request queries.
5. `permissions` is an optional extension yet fails closed if present with the wrong type.
6. New authorities appear only when **both the permission extension and corresponding OAuth scope are present**.
7. No raw tokens or sensitive metadata are put into exceptions.

### 9.2. Conditions and limitations of the example

- Pattern suits **Java 17+** (pattern matching `instanceof` and arrow switches).
- `exp` after Spring processing may be `Instant`; the parser also supports `Integer`/`Long` from normalized sources, **not accepting strings** or coercing floats.
- If the AS returns `aud` with different values (e.g., resource indicator URLs), update the **API allowlist** per contract rather than removing the check.
- If `tenant_id` or `permissions` are inside nested JSON, an additional type-safe adapter is needed (see the next section).
- `DefaultOAuth2AuthenticatedPrincipal` retains attributes, so do not serialize the principal verbatim to public responses.
- An authority like `ORDER_VIEW` here is a **custom application permission**, not an OAuth scope. Do not let `ORDER_VIEW` automatically replace tenant/object checks.

## 10. Registering the custom introspector in Spring Boot

Spring Boot will use the application's `OpaqueTokenIntrospector` bean when a matching bean exists, instead of auto-creating the default bean. Therefore, the custom bean must **actively construct and invoke a verified delegate**, rather than assuming Spring “automatically introspects one more time”.

Spring Security **6.5+** example:

```java
package com.example.orders.security;

import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersMetadataIntrospector(delegate, Clock.systemUTC());
    }
}
```

**Version note:** The builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` is documented as of **Spring Security 6.5**; if the project is on Spring Security 6.0–6.4, use the compatible API of that version or the configuration supported by that version's official documentation. Do not manually upgrade a single security JAR outside the Spring Boot BOM.

**Do not place real credentials in source**; the properties above should come from secret manager/environment injection. Restrict introspection caller permissions at the AS and protect TLS connections. If the AS requires mTLS or `private_key_jwt` instead of Basic, configure the corresponding HTTP client rather than assuming simple properties cover every client authentication method.

### 10.1. Multiple beans and multiple filter chains

If the application has multiple `OpaqueTokenIntrospector` beans, specify which bean/chain serves which API. If a filter chain uses `.introspector(custom)` in the DSL, it can **override** the auto-configured introspector. Test real requests to confirm Orders routes do not accidentally use the Payments introspector, and never let clients choose introspection URLs via request parameters (SSRF / untrusted issuer risk).

## 11. Customizing `OAuth2TokenIntrospectionClaimAccessor` with a converter

Spring Security adds an extension point directly on `SpringOpaqueTokenIntrospector`: the **`setAuthenticationConverter(...)`** method taking a converter from **`OAuth2TokenIntrospectionClaimAccessor`** to **`OAuth2AuthenticatedPrincipal`** (documented as of Spring Security 6.3).

The method name can be misleading: this converter **creates a principal**, not directly a `BearerTokenAuthentication`. `OpaqueTokenAuthenticationProvider` remains responsible for creating the Authentication from the verified principal.

### 11.1. When should you use this converter?

- Need to read `claims.getScopes()`, `claims.getAudience()`, `claims.getExpiresAt()` through a typed API.
- Need to map principal name from `sub` or `client_id` verified by the AS.
- Need to build authority lists from recognized metadata.
- Want to place policy inside principal creation rather than post-checking in a decorator.

**The converter is only invoked inside the verified introspection flow**, not as a public endpoint for clients to send raw claims. Still, **new decisions made by the converter must be tested and fail closed**.

### 11.2. Example of `setAuthenticationConverter`

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2TokenIntrospectionClaimAccessor;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

public final class ClaimsToPrincipal {

    private ClaimsToPrincipal() {
    }

    public static OAuth2AuthenticatedPrincipal map(
            OAuth2TokenIntrospectionClaimAccessor claims,
            Clock clock) {

        List<String> audience = claims.getAudience();
        if (audience == null || !audience.contains("orders-api")) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Instant expiration = claims.getExpiresAt();
        if (expiration == null || !expiration.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String subject = claims.getSubject();
        String clientId = claims.getClientId();
        if ((subject == null || subject.isBlank())
                && (clientId == null || clientId.isBlank())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String principalName = subject != null && !subject.isBlank()
            ? subject
            : "service:" + clientId;

        List<GrantedAuthority> authorities = new ArrayList<>();
        List<String> scopes = claims.getScopes();
        if (scopes != null) {
            for (String scope : scopes) {
                if (scope == null || scope.isBlank()) {
                    throw new BadOpaqueTokenException("invalid_token");
                }
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // claims.getClaims() đã được trusted introspection xử lý.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName,
            claims.getClaims(),
            authorities);
    }
}
```

Example attaching the converter to `SpringOpaqueTokenIntrospector`:

```java
SpringOpaqueTokenIntrospector introspector =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();

introspector.setAuthenticationConverter(
    claims -> ClaimsToPrincipal.map(claims, Clock.systemUTC()));

return introspector;
```

The variables `uri`, `clientId`, `clientSecret` are values securely injected from configuration into the bean factory method, not globals or client HTTP inputs. The last snippet is the **body of a bean factory method**, not a standalone Java class.

### 11.3. Why must default scope authorities be respected?

When using `setAuthenticationConverter` yourself, you are responsible for **creating authorities fitting the system**. If the code only returns `ROLE_USER` and drops `SCOPE_orders:read`, every `hasAuthority("SCOPE_orders:read")` will fail. If the code assigns `ROLE_ADMIN` to any `client_id` containing `admin`, it can cause unauthorized privilege escalation.

**Simpler alternative:** If you only need to check a field or add a whitelisted authority, use a **decorator returning a verified principal** as in section 9 and keep Spring's default conversion.

### 11.4. Spring Security 7 and authentication factors

Some newer Spring Security versions include **authentication factor authorities** like `FACTOR_BEARER`. Customizing principal authorities or replacing `OpaqueTokenAuthenticationConverter` can affect rules using factors. When upgrading from Security 6.x to 7.x:

- Do not assume the authority list contains only `SCOPE_...`.
- Check factor handling in the actual version used.
- Test authorization rules before/after changing converters.
- Do not convert identity strength into business permissions.

## 12. Non-RFC-standard introspection JSON: how to handle it?

Suppose a legacy AS returns:

```json
{
  "active": true,
  "data": {
    "subject": {
      "id": "employee-123",
      "tenant": "tenant-blue"
    },
    "resource": "orders-api",
    "scopes": ["orders:read", "orders:export"],
    "expires_at": "2030-01-01T01:00:00Z"
  },
  "meta": {
    "schema_version": "legacy-v2"
  }
}
```

This **is not a complete RFC 7662 response in metadata structure** expected by default Spring: `sub`/`scope`/`aud`/`exp` are placed inside `data` with custom names and types. `active` is still at the top level, yet the default parser cannot know the meaning of `data.subject.tenant` or `data.resource` to enforce policies.

### 12.1. Three options in order of preference

1. **Modify the AS to also return top-level RFC fields**: `sub`, `scope` (space-delimited string), `aud`, `exp` (Unix seconds) while retaining the `data` extension if backward compatibility is needed.
2. **Use a trusted adapter/gateway near the AS** converting legacy responses into RFC 7662, preserving `active` and enforcing introspection caller authorization.
3. **Write a custom HTTP introspector and strict parser in the RS** if neither AS nor adapter can be changed; the organization must accept added responsibility for TLS, client credentials, retries, JSON parsers, limits, error mapping, and contract versioning.

**Do not suggest fixing Spring Security by always returning `new DefaultOAuth2AuthenticatedPrincipal(...)` from arbitrary JSON.** If level C is needed, the parser must be called **only after** connection, AS authentication, HTTP status, and schema validation pass.

### 12.2. Adapter diagram

```mermaid
flowchart LR
    RS[Orders Resource Server] --> A[Trusted AS Adapter]
    A --> Legacy[Legacy Introspection Service]
    Legacy -->|Nested JSON| A
    A -->|RFC7662 active + canonical claims| RS
    RS --> V[Verified principal + policy]
    V --> Auth[BearerTokenAuthentication]
```

The adapter must be treated as **part of the trust boundary**. It needs authentication/authorization, TLS, caller audience scoping, and must not turn `active:false` into `active:true` just because the legacy payload still carries subject data. Placing an unauthenticated adapter on a public gateway creates a token info exposure surface.

## 13. Pure parser for nested responses: strict schema checks

You can extract **converting JSON objects → canonical metadata** into a pure function for unit testing. This function **does not call the AS itself**; therefore it must only be called from a transport layer that **already verified the response came from a trusted AS**. Using it on bodies sent by public clients is unsafe.

### 13.1. Java 17: Parsing a legacy envelope to a principal

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

public final class LegacyIntrospectionResponseParser {

    private final Clock clock;

    public LegacyIntrospectionResponseParser(Clock clock) {
        this.clock = clock;
    }

    public OAuth2AuthenticatedPrincipal parse(Map<?, ?> response) {
        // KHÔNG ép Boolean.parseBoolean(String.valueOf(...)).
        if (!Boolean.TRUE.equals(response.get("active"))) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Map<?, ?> data = requireMap(response.get("data"));
        Map<?, ?> subject = requireMap(data.get("subject"));

        String subjectId = requireString(subject.get("id"));
        String tenant = requireString(subject.get("tenant"));
        String audience = requireString(data.get("resource"));
        if (!"orders-api".equals(audience)) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String expirationText = requireString(data.get("expires_at"));
        Instant expiration;
        try {
            expiration = Instant.parse(expirationText);
        } catch (DateTimeParseException e) {
            throw new BadOpaqueTokenException("invalid_token");
        }
        if (!expiration.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        List<String> scopes = requireStringList(data.get("scopes"));
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopes) {
            authorities.add(new SimpleGrantedAuthority("SCOPE_" + scope));
        }

        // Chỉ đưa những canonical fields cần thiết vào principal.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("sub", subjectId);
        attributes.put("tenant_id", tenant);
        attributes.put("aud", List.of("orders-api"));
        attributes.put("scope", List.copyOf(scopes));
        attributes.put("exp", expiration);

        return new DefaultOAuth2AuthenticatedPrincipal(
            subjectId, attributes, authorities);
    }

    private static Map<?, ?> requireMap(Object value) {
        if (value instanceof Map<?, ?> map) {
            return map;
        }
        throw new BadOpaqueTokenException("invalid_token");
    }

    private static String requireString(Object value) {
        if (value instanceof String str && !str.isBlank()) {
            return str;
        }
        throw new BadOpaqueTokenException("invalid_token");
    }

    private static List<String> requireStringList(Object value) {
        if (!(value instanceof List<?> list)) {
            throw new BadOpaqueTokenException("invalid_token");
        }
        List<String> result = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof String str) || str.isBlank()) {
                throw new BadOpaqueTokenException("invalid_token");
            }
            result.add(str);
        }
        return List.copyOf(result);
    }
}
```

### 13.2. What the parser gets right

- **`active` must be `Boolean.TRUE`**, never coercing strings/numbers into booleans.
- `data` and `data.subject` must be objects; null is never treated as an empty object.
- `sub`, `tenant_id`, `resource` must be non-blank Strings.
- `resource` must match the Orders audience before granting a principal.
- `expires_at` must parse as ISO-8601 via `Instant.parse` and be unexpired.
- `scopes` must be a list of Strings; never accept maps/nulls/numbers or nested objects.
- Authorities come solely from the scope list of the **trusted AS response**.
- Canonical principal retains only approved fields, omitting all of `meta`, raw payloads, and unneeded extensions.

### 13.3. What the parser does **not** do by itself

The function above **does not prove**:

- The HTTP response came from a trusted AS over TLS and was properly authenticated.
- The RS caller was permitted by the AS to introspect that token.
- The response was JSON decoded with size/depth limits.
- HTTP 401/429/5xx were accurately distinguished.
- Tokens/RS secrets were not leaked in HTTP client logs.
- The legacy AS's `schema_version` is an accepted version.
- `exp`/`tenant` remain valid when AS policy changes later or caches go stale.

**Only call `LegacyIntrospectionResponseParser.parse(...)` inside an `OpaqueTokenIntrospector` implementation that has built a complete trust boundary.** The code is not a complete HTTP client and does not replace AS validation. If the legacy AS truly has a schema version, confirm `meta.schema_version` in the adapter before parsing.

## 14. Pseudocode of a custom HTTP introspector

To avoid hiding security steps behind a few lines of copy-prone HTTP client code, below is **process pseudocode**, not a production network implementation:

```text
introspect(rawOpaqueAT):
    require rawOpaqueAT passes token format/length limits

    endpoint = configured_allowlisted_https_AS_endpoint
    callerIdentity = secret_manager.get_introspection_credential()

    response = http.post(
        endpoint,
        contentType = application/x-www-form-urlencoded,
        form = {"token": rawOpaqueAT, "token_type_hint": "access_token"},
        authenticate = callerIdentity,
        timeout = bounded,
        redirects = disabled_or_strictly_allowlisted,
        tlsVerification = mandatory
    )

    if response.status == 401:
        raise AS_CALLER_UNAUTHORIZED  // Không coi rawOpaqueAT invalid.
    if response.status == 429 or response.status >= 500:
        raise AS_UNAVAILABLE
    if response.status != 200:
        raise AS_PROTOCOL_ERROR

    require contentType is expected JSON media type
    require response byte size and nesting depth within limits
    json = parse_json_with_strict_schema_limits(response.body)
    require json is object
    require json.active is JSON boolean

    if json.active == false:
        raise INVALID_ACCESS_TOKEN

    require json.meta.schema_version is allowed
    principal = legacyParser.parse(json)
    require issuer/tenant/client/audience/expiration policies pass
    return principal
```

### 14.1. Do not follow redirects arbitrarily

If the HTTP client automatically follows a `302` from a trusted introspection endpoint to an attacker-controlled hostname, it can leak the **AT in the form body** or RS credentials, depending on library/proxy behavior. Accept only fixed configured endpoints, TLS, and explicit redirect policies, and never let user requests supply URLs to the introspector.

### 14.2. Do not treat `token_type_hint` as a binding conclusion

Per RFC 7662, `token_type_hint` is a hint. The AS may ignore it or use it to optimize lookups. **The RS still must verify the right access token type/profile via the AS contract**, rather than treating the hint as certification that the token is genuinely an AT. Do not let refresh tokens or ID tokens be accepted as API Bearer ATs.

### 14.3. Do not log raw HTTP bodies

The request sends `token=<opaque AT>` and RS credentials. The response may contain subject/scope/audience/tenant/PII. Do not enable full-payload wire logging when debugging; use `request_id`, `AS_HTTP_STATUS_CLASS`, `INTROSPECTION_SCHEMA_INVALID`, duration/latency, and approved response sizes.

## 15. Time normalization policy

Three fields most prone to bugs when parsing:

| Field | RFC 7662 when present | Example bug |
|---|---|---|
| `exp` | Unix epoch seconds | Client/AS sends milliseconds yet RS treats as seconds |
| `iat` | Unix epoch seconds | Negative or future numbers violating policy |
| `nbf` | Unix epoch seconds | RS ignores tokens not yet effective |

**Do not use timezone-less `LocalDateTime.parse`** to represent token expiry from the AS. Normalize to UTC `Instant` and document the contract:

```java
Instant expiresAt = Instant.ofEpochSecond(1893456000L);
boolean stillValid = Instant.now().isBefore(expiresAt);
```

If a legacy AS uses `"expires_at":"2030-01-01T01:00:00Z"`, parse with `Instant.parse` **strictly for that specific legacy field**. Do not accept an ISO string from standard `exp` or assume it can parse like a numeric Unix value, as the standard does not specify that.

### 15.1. Expiration boundary

```text
now < exp  -> có thể còn hiệu lực nếu các điều kiện khác đạt.
now = exp  -> hết hạn.
now > exp  -> hết hạn.
```

**Do not extend tokens by adding 5 minutes yourself when `exp` has expired.** If the system needs clock skew handling, it must have a vetted policy/contract and must not allow the RS to arbitrarily accept tokens beyond the AS-defined lifetime.

### 15.2. Overflow / oversized numbers

JSON parsers can receive very large time numbers; `Instant.ofEpochSecond(...)` can throw `DateTimeException` on unrepresentable values. Production parsers should:

- Bound `exp` to a reasonable range per token policy.
- Catch type/range errors and reject with a safe error code.
- Not put raw values into exceptions or logs.
- Test 0, negative, huge values, decimals, strings, null, and other numeric types.

## 16. Scope, audience, and principal name are three distinct concepts

```json
{
  "active": true,
  "sub": "employee-123",
  "client_id": "orders-portal",
  "scope": "orders:read",
  "aud": "payments-api"
}
```

A token can still be **active** with `scope=orders:read` yet **not be permitted into the Orders API** because `aud=payments-api`. A custom parser must not look only at scope and skip audience.

### 16.1. Do not infer audience from client ID

`client_id` identifies the application that requested the token, whereas `aud` identifies the resource allowed to receive the token. One client may have multiple audiences. There is no rule “`client_id` contains orders → `aud=orders-api`”.

### 16.2. `sub` and machine-to-machine tokens

`client_credentials` tokens may lack a user `sub` per AS contract. For service tokens:

- Verify `client_id` and audience per workload policy.
- Do not fabricate a fake user `sub` like `anonymousUser` to bypass object authorization.
- If a principal name is needed, use an AS-verified service identity with an appropriate namespace.
- Do not bypass user-context requirements for APIs that mandate acting on behalf of a user.

### 16.3. Do not parse scopes by substring

```text
Granted scopes: ["orders:read-all"]
Required scope: "orders:read"
```

`"orders:read-all".contains("orders:read")` is **true**, yet the two permissions are not equivalent. Apply exact scope matching, allowlist mapping, and defined ALL-of/ANY-of rules. Do not infer `orders:write` includes `orders:read` unless the AS/policy defines it.

## 17. Extension claims for multi-tenant and business permissions

An AS may provide:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "sub": "employee-123",
  "tenant_id": "tenant-blue",
  "department": "sales"
}
```

The parser can normalize `tenant_id` for service use, yet:

1. `tenant_id` must come from the **verified introspection response**, not a client-asserted `X-Tenant-ID`.
2. The Resource Server still must check whether order `123` belongs to `tenant-blue`.
3. `department=sales` does not automatically create `ROLE_ADMIN`.
4. If the AS has multiple issuers, subject/tenant IDs must be identified within a trusted **issuer namespace**.
5. Changes to tenant membership, grants, or account status can make cached metadata stale; have a revocation/refresh policy.

### 17.1. Avoiding attribute collisions

When normalizing legacy field `data.tenant` into canonical `tenant_id`:

- If the response also has a top-level `tenant_id` with a different value, **reject** or handle per versioned rule; never silently pick one.
- Do not let clients override `tenant_id` via query/header.
- Do not use a generic merge `attributes.putAll(untrustedJson)`.
- Whitelist fields placed into the principal to limit PII/secret exposure.

### 17.2. Should unused extensions be dropped?

Yes. `OAuth2AuthenticatedPrincipal#getAttributes()` may be read by multiple services/controllers and logged accidentally. If the RS only needs `sub`, `aud`, `exp`, `scope`, `tenant_id`, create a minimal canonical attribute map. Keep fields used by the framework or other converters (e.g., `iat`, `token_type`, or `cnf` when required by profile), without dropping security data needed for verification.

## 18. `cnf` and sender-constrained tokens: parsing does not replace verification

The AS may return confirmation metadata per extension profiles. For instance, a DPoP-bound access token has:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "cnf": {
    "jkt": "<JWK-THUMBPRINT>"
  }
}
```

**Reading `cnf.jkt` does not prove the caller holds the corresponding private key.** For DPoP (RFC 9449), the RS must verify the proof **of the current request**: JWS signature/key, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required by the profile, while matching `cnf.jkt` against the proof's key thumbprint. `Authorization` may use the `DPoP` scheme, not always Bearer.

With mTLS certificate-bound tokens (RFC 8705), the AS may return `cnf["x5t#S256"]`; the RS/gateway must verify the real TLS client certificate and compare thumbprints. **A custom introspector parser must not turn a sender-constrained token into a plain bearer token** just because the application lacks a proof-checking filter.

### 18.1. When must `cnf` be preserved?

If sender constraints are enforced in a downstream filter or gateway, principal metadata must retain `cnf` in an explicit schema, or pass binding info to the right security component. Conversely, do not expose `cnf` in public API responses or log raw proofs/certificates for debugging.

### 18.2. Do not treat the token string as claims

Opaque tokens may be random strings. Do not Base64-decode, count dots, or regex-extract `sub`/`aud` from the raw token to replace introspection. **A JWT-like string can still be routed through opaque introspection** when the profile designs it so; the validation source is AS–RS configuration, not format guessed from client input.

## 19. Classifying parser errors and verification errors

Custom parsers sit right at the authn boundary, so misreporting errors can cause clients to **log out needlessly**, trigger retry storms, or miss infrastructure issues.

| Error | Meaning | Policy outcome |
|---|---|---|
| `active:false` | Token not confirmed active | `BadOpaqueTokenException` / invalid credential |
| `active` wrong type/missing | Invalid response | Protocol/schema error, no principal created |
| Missing `exp` in mandatory profile | Insufficient data to check lifetime | Fail closed, classify contract violation |
| Wrong `aud` value | Token not intended for RS | Reject credential per policy |
| Wrong `tenant_id` type | Untrustworthy metadata for tenant authz | Fail closed |
| `permissions` contains unusual objects | Extension field violates schema | Fail closed, grant no authorities |
| HTTP 401 from AS introspection | Wrong RS caller auth/client secret | Integration/dependency error; do not infer token inactive |
| HTTP 403 from AS | Caller lacks introspection permission | Integration/authorization error |
| HTTP 429 | AS rate limit | Bounded retry/backoff or 503 per contract |
| HTTP 5xx | AS server error | Grant no access, handle availability |
| Connect/read timeout | No trusted state received | Fail closed; do not switch to anonymous |
| TLS trust/hostname mismatch | AS identity unassured | Block request and report security/config error |
| Malformed UTF-8/JSON/depth | Response cannot be safely parsed | Create no principal; bound resource usage |
| Oversized response | AS/gateway returned payload exceeding limit | Reject, prevent memory/CPU DoS |

### 19.1. Why not use `BadOpaqueTokenException` for every error?

`BadOpaqueTokenException` represents an invalid opaque token in Spring Security's API. Using it for **AS timeouts** or **wrong RS credentials** leads operators to think user access tokens were revoked when it is an AS/RS integration issue. An **internal taxonomy** and security-layer exception mapping are needed, still ensuring fail closed.

Spring Security provides `OAuth2IntrospectionException` and `BadOpaqueTokenException`, yet how each error reaches the HTTP response also depends on the version's provider/filter/entry point. **Do not claim a given exception class always returns HTTP 503 automatically**; test real behavior on the deployed stack.

### 19.2. Minimal public responses

When the Bearer token is inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

When the AS is unavailable:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"code":"AUTH_SERVICE_UNAVAILABLE","request_id":"req-123"}
```

The HTTP 503 above is the **desired API contract in the example**, not a default guarantee of `SpringOpaqueTokenIntrospector`/Spring Boot. Achieving this response requires custom error handling **inside the security filter chain** if errors arise before the controller. Do not log raw tokens, Basic secrets, or full exception contexts.

## 20. Response parsers and fault tolerance

Opaque introspection typically adds an HTTP round-trip to the authentication path. Custom parsing can increase latency or fragility if it:

- Re-parses the same JSON multiple times.
- Makes extra synchronous identity/profile API calls to enrich claims per request.
- Retries indefinitely when the AS returns 500/429.
- Caches every response including parser errors.
- Catches all exceptions and **returns a fake principal**.
- Reads unbounded response payloads into memory.

### 20.1. Designing a timeout budget

Suppose the API's SLO is 300 ms:

```text
HTTP request total deadline     300 ms
  TLS/network/introspection      <= budget đã phê duyệt
  JSON parse + validation        <= budget hợp lý
  authorization + business call  <= phần còn lại
```

Do not copy a default timeout into production without measuring. Choose connection/read timeouts, bounded concurrency, circuit breakers, and retry budgets based on real AS latency; **retries must not exceed the request deadline** or create amplification during an AS outage.

### 20.2. Do not use an AS outage as an excuse to fail open

```text
try:
    principal = introspector.introspect(token)
catch Timeout:
    return principalWithAllScopes()  # NGUY HIỂM
```

**Without valid verification evidence, do not create an authenticated principal.** If a policy-valid positive cache exists, the verified result may be used within allowed TTL; never use expired stale caches.

## 21. Caching after parsing: right authorities yet possibly stale

A custom introspector cache may store normalized principals:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant K as Positive Cache
    participant A as Authorization Server
    C->>R: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, aud, scope, exp, permissions
    R->>R: Parse + normalize verified principal
    R->>K: Cache chính sách, TTL hữu hạn
    Note over A: AT1 bị revoke / đổi quyền
    C->>R: Bearer AT1 lần nữa
    R->>K: Cache lookup
    K-->>R: Có thể còn principal cũ
    R->>A: Introspection sau TTL/invalidation
    A-->>R: active=false
    R-->>C: Từ chối
```

**The issue is not only stale `active`:** `scope`, `permissions`, `tenant_id`, and policy versions can change. A cache with `active:true` and old `ORDER_EXPORT` can keep granting excessive permissions after the AS revokes a grant.

### 21.1. Positive TTL

```text
positive_cache_ttl_seconds =
    min(configured_ttl_seconds,
        max(0, token_exp_epoch_seconds - current_epoch_seconds))
```

This is a conservative bounding formula when `exp` is present and trusted. If `exp` is absent, do not assume infinite caching is allowed. For the example Orders parser, `exp` is mandatory; if missing, the token is rejected.

### 21.2. Scoping cache keys

Do not use raw tokens as Redis keys/logs when an HMAC fingerprint can be generated. Cache keys must reflect factors that alter verification outcomes:

- Trusted AS/issuer.
- Token fingerprint with domain separation and key management.
- Audience/resource and introspection caller context when the AS scopes metadata by caller.
- Parser's policy/schema version.
- Mandatory binding attributes when required by the design.

**Do not reuse a Payments API verified principal at the Orders API just because token strings match**. Do not let clients pick AS endpoints or cache namespaces.

### 21.3. Cache invalidation is not instantaneous

The AS revokes a token and returns `active:false`, yet RS caches may hold the principal until TTL expires or an invalidation event arrives. Measure the **revocation-to-denial SLO** on the real API path; invalidation by grant/client/session/security epoch may be needed. Do not claim “opaque always revokes instantaneously” while caches remain unpurged.

### 21.4. Parser changes invalidate cached schemas

When upgrading a parser from `orders-v2` to `orders-v3` and changing `permissions` semantics, old cached principals may become invalid. Invalidation/TTL or cache keys containing the **parser/policy version**, along with a safe rollout plan across RS instances, are needed.

## 22. Privacy: the parser is a data-minimization point

AS introspection responses can contain `sub`, `username`, `email` (extension), client ID, device, tenant, roles, and transaction/session metadata. A single controller serializing `principal.getAttributes()` can expose info not meant for the client.

### 22.1. Which fields should be kept?

| Field | Needed for Orders API? | Policy |
|---|---|---|
| `sub` | Yes if token represents a user | Keep issuer/tenant-scoped identifier |
| `aud` | Yes | Keep to verify resource |
| `scope` | Yes | Keep canonical list for authorization |
| `exp` | Yes | Keep Instant for TTL/lifetime |
| `tenant_id` | Yes if multi-tenant | Keep and authorize |
| `cnf` | Yes when sender-constrained | Pass only to proof-verifying component |
| `username`/`email` | Usually no | Drop if service does not need it |
| `device_info` | Policy-dependent | Minimize, keep out of telemetry |
| `raw_token` | Not response metadata to store | Never put in attributes |

**Opaque tokens do not automatically create perfect privacy.** The raw string holds no readable claims, yet AS responses and principals/caches/logs can still link to users. Parsers can enforce **data minimization**, though they cannot erase copies already emitted in logs or at the AS.

### 22.2. Do not treat hash/HMAC as anonymous

An HMAC fingerprint of a token used for correlation/caching can still be linked back to a subject/grant across systems. Properly designed, it is not a bearer credential, yet still requires appropriate access controls and retention policies. Never use raw tokens as metric labels.

## 23. Unit tests: right types, audience, and authorities

Safe parser functions need tests for **both acceptance and rejection branches**. For the `OrdersMetadataIntrospector` decorator, a fake verified delegate can be used strictly in unit tests.

### 23.1. JUnit 5 example for the decorator

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersMetadataIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC);

    @Test
    void mapsVerifiedPermissionsWithoutGrantingUncheckedScope() {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "sub", "employee-123",
                    "aud", List.of("orders-api"),
                    "exp", Instant.parse("2030-01-01T01:00:00Z"),
                    "tenant_id", "tenant-blue",
                    "permissions", List.of("order.view", "order.export")
                ),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

        OpaqueTokenIntrospector fakeVerified = token -> principal;
        var parser = new OrdersMetadataIntrospector(fakeVerified, CLOCK);

        var result = parser.introspect("FAKE_UNIT_TEST_AT");
        assertEquals("employee-123", result.getName());
        assertTrue(has(result, "ORDER_VIEW"));
        assertFalse(has(result, "ORDER_EXPORT"));
    }

    @Test
    void rejectsWrongAudience() {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "aud", List.of("payments-api"),
                    "exp", Instant.parse("2030-01-01T01:00:00Z"),
                    "tenant_id", "tenant-blue"
                ),
                List.of());

        var parser = new OrdersMetadataIntrospector(
            token -> principal, CLOCK);

        assertThrows(BadOpaqueTokenException.class,
            () -> parser.introspect("FAKE_UNIT_TEST_AT"));
    }

    private static boolean has(
            OAuth2AuthenticatedPrincipal principal, String authority) {
        return principal.getAuthorities().stream()
            .anyMatch(a -> authority.equals(a.getAuthority()));
    }
}
```

**This is a unit test for mapping logic**, not an AS test. `fakeVerified` assumes the principal was already verified; never use this lambda in production. Exact assertions: `ORDER_VIEW` is added because of `order.view` + `SCOPE_orders:read`; `ORDER_EXPORT` is not added despite `order.export` in the extension, because `SCOPE_orders:export` is missing.

### 23.2. Testing expiration boundaries

- `exp` after clock → acceptable if other policies pass.
- `exp == now` → reject.
- `exp` before clock → reject.
- `exp` null/missing/wrong type → reject per Orders contract.
- `exp` is milliseconds mistaken for seconds → caught via schema/range policy and tests.

Use `Clock.fixed(...)` so tests do not depend on execution time and avoid flaky tests. If a custom parser receives `Instant`, do not add extra lifetime to the token.

## 24. Unit testing the nested legacy schema

The parser pattern in section 13 injects `Clock`, making it easy to test:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class LegacyIntrospectionResponseParserTest {

    private final LegacyIntrospectionResponseParser parser =
        new LegacyIntrospectionResponseParser(
            Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC));

    private Map<String, Object> validResponse() {
        return Map.of(
            "active", true,
            "data", Map.of(
                "subject", Map.of(
                    "id", "employee-123",
                    "tenant", "tenant-blue"
                ),
                "resource", "orders-api",
                "scopes", List.of("orders:read"),
                "expires_at", "2030-01-01T01:00:00Z"
            )
        );
    }

    @Test
    void acceptsStrictValidEnvelope() {
        var principal = parser.parse(validResponse());
        assertEquals("employee-123", principal.getName());
        assertEquals("tenant-blue", principal.getAttribute("tenant_id"));
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsInactiveToken() {
        assertThrows(BadOpaqueTokenException.class,
            () -> parser.parse(Map.of("active", false)));
    }

    @Test
    void rejectsStringActiveInsteadOfBoolean() {
        assertThrows(BadOpaqueTokenException.class,
            () -> parser.parse(Map.of("active", "true")));
    }
}
```

Add negative cases for `data=null`, non-object `subject`, string/map `scopes`, missing or invalid `expires_at`, wrong `resource`, boundary timestamps, and oversized JSON (at the transport/parser boundary).

**Note:** `parser.parse(Map)` does not verify the origin of the response. Its tests **only verify schema mapping**, not that the RFC 7662 HTTP exchange is secure.

## 25. HTTP integration tests: do not mock away the trust boundary

The unit tests above do not answer: **does the RS actually send the token to the AS, authenticate the client, receive JSON, parse active, and reject on AS outages?**

Using WireMock, MockWebServer, or an equivalent HTTP stub in a test environment, run the **real HTTP filter/provider/introspector**:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Test Client
    participant F as Bearer Filter
    participant I as Actual Custom Introspector
    participant M as Mock AS Endpoint
    participant V as Parsed Principal + Policy
    T->>F: GET /api/orders/123 + Bearer FAKE_AT
    F->>I: introspect(FAKE_AT)
    I->>M: POST /introspect, token=FAKE_AT + RS test credential
    M-->>I: HTTP 200, active=true + JSON fields
    I->>V: Normalize/validate response
    V-->>F: Principal with approved authorities
    F-->>T: HTTP result sau authorization
```

### 25.1. Important assertions

1. Request `Authorization: Bearer FAKE_AT` to the RS triggers introspection on the **exact test AS endpoint**.
2. Outbound request uses `POST` form `token=FAKE_AT` and the **RS's own credentials**.
3. HTTP 200 `active:true` with complete metadata creates a verified principal with proper audience/scope.
4. HTTP 200 `active:false` creates **no** principal and protected controllers do not run.
5. HTTP 401 at the AS is **not** treated as `active:false` for the user's AT.
6. HTTP 5xx/timeouts/invalid JSON create no authenticated principal and do not use expired stale caches.
7. JSON `active:"true"`/`active:1`/missing `active` are rejected.
8. Legacy schemas are converted only when version/contract match, never parsing arbitrary payloads automatically.
9. No raw tokens or RS client secrets leaked in logs, traces, exceptions/public responses.
10. Scope/audience and domain object authorization still run **after** authentication.

### 25.2. Do not confuse with `MockMvc opaqueToken()`

`spring-security-test` provides `opaqueToken()` to construct an authenticated principal in MVC tests. It is useful for authorization rules, **yet does not call HTTP introspection**. To test custom response parsers, write tests **directly against the parser** and tests of **filter + actual introspection client against an AS stub**, not solely `mvc.perform(...with(opaqueToken()))`.

## 26. Scenario 1: AS changes `scope` type from string to array

Before upgrade, the AS returned:

```json
{"active":true,"scope":"orders:read orders:write","aud":"orders-api"}
```

After upgrade, the AS returns:

```json
{"active":true,"scope":["orders:read","orders:write"],"aud":"orders-api"}
```

**This is a breaking schema change.** RFC 7662 defines `scope` as a space-delimited **string** of scopes. An array is an extension/legacy convention, not the standard representation for the `scope` field.

**Preferred handling:** fix the AS or adapter to return the standard string and verify contract version. Do not silently convert `scope` from any value type, avoiding mis-granting authorities on unexpected payloads.

If a migration window must be supported:

- Define **two permitted profile versions**, rather than accepting arbitrary shapes.
- Ensure both only contain scopes matching valid grammar/allowlists.
- Add canaries/metrics detecting legacy vs canonical response counts.
- Time-box support for the legacy schema.
- Test that mixed types/unknown scopes **do not elevate privileges**.

## 27. Scenario 2: nested tenant claims and conflicting metadata

The AS returns:

```json
{
  "active": true,
  "sub": "employee-123",
  "tenant_id": "tenant-red",
  "data": {
    "tenant": "tenant-blue"
  }
}
```

A permissive parser using `data.tenant` while another authorization service reads top-level `tenant_id` can cause **tenant confusion**. The same authenticated principal holds two conflicting “tenant” sources.

**Remediation:** specify the canonical source per AS contract, versioning, and validation. If both appear and differ, **fail closed** or require the AS to fix the data; do not “pick the first non-null value”. Do not let callers set `X-Tenant-ID` to override verified results.

Even when tenant metadata is valid, the service must still verify which tenant owns object `order-123`. **A tenant from a token does not automatically make the caller the owner of every object**.

## 28. Scenario 3: introspection HTTP 401 parsed as invalid token

The RS just rotated its introspection `client_secret` yet some pods still use the old secret. The AS returns **HTTP 401** to the RS caller. The custom parser has logic:

```text
if status != 200:
    throw BadOpaqueTokenException("invalid_token")
```

Consequence: all users get 401s, clients refresh or re-login, AS load spikes; logs report “invalid_token” without revealing the broken secret deployment config.

**Fix:** separate `AS_CALLER_UNAUTHORIZED` from `TOKEN_INACTIVE`, roll out secret rotation with overlap/canarying, and do not print secrets in logs. Authentication still fails closed; outward status must be tested per error contract, potentially `503` instead of 401 for AS credential/config errors.

## 29. Scenario 4: Cache retains old permissions after revocation

The RS caches the principal:

```text
AT1 verified:
  aud = orders-api
  scope = orders:read
  permissions = [order.view, order.export]
  exp = 12:00

11:55  AS revoke AT1 hoặc bỏ order.export
11:56  RS cache cũ còn TTL -> vẫn cấp ORDER_EXPORT
```

The parser may have been right at introspection time, yet the **cached principal decision is no longer fresh**. Solutions include:

- Short positive TTL bounded by `exp`.
- Revocation/invalidation by grant/client/subject or policy epoch.
- Granting minimal supplementary permissions.
- Testing revocation-to-denial across all RS instances.
- Never treating a cached `active:true` as eternal truth.

## 30. Scenario 5: AS returns a payload with thousands of permissions

A buggy AS/gateway returns a JSON `permissions` list with tens of thousands of items, deep nesting, and odd objects. If the parser calls `String.valueOf(...)` to convert every object into authorities, it can cause:

- CPU and memory pressure, increasing authentication latency.
- High-cardinality authority sets and logs/metrics.
- Unexpected creation of unapproved authorities.
- DoS when fake Bearer requests trigger repeated introspection.

**Countermeasures:**

1. Bound response byte size and JSON depth **before deserialization**.
2. Bound the number of scopes/permissions and string lengths inside the parser.
3. Enforce schema/allowlist checks; unknown permissions grant no authorities.
4. Do not append the entire raw response to exceptions/logs.
5. Rate-limit abnormal Bearer requests and bound concurrency to the AS.
6. Write integration tests exceeding size/depth/element counts to prove fail-closed behavior.

## 31. Observable parsing: logs containing no credentials

A safe event when the parser rejects metadata:

```json
{
  "event_code": "INTROSPECTION_SCHEMA_INVALID",
  "request_id": "req-123",
  "resource_server": "orders-api",
  "issuer_alias": "trusted-as",
  "schema_version": "legacy-v2",
  "reason_category": "INVALID_AUDIENCE_TYPE",
  "latency_ms": 42
}
```

Do not log:

```text
Authorization: Bearer <RAW_ACCESS_TOKEN>
Authorization: Basic <RS_CREDENTIAL>
token=<RAW_ACCESS_TOKEN>
full_introspection_response={"sub":"...","tenant_id":"..."}
```

### 31.1. Recommended metrics

| Metric/event | Purpose |
|---|---|
| `introspection_requests_total` | Count of RS calls to AS |
| `introspection_latency_p95/p99` | Analyze authentication latency |
| `introspection_active_false_total` | Track inactive tokens |
| `introspection_transport_error_total` | AS timeouts/TLS/5xx |
| `introspection_schema_invalid_total` | Contract drift / malformed JSON |
| `introspection_legacy_schema_total` | Migration from legacy format |
| `introspection_audience_denied_total` | Token substitution attempts / misconfig |
| `introspection_expired_total` | Tokens expired per policy |
| `introspection_permissions_ignored_total` | Unknown extensions ignored |
| `introspection_cache_hit_total` | Only when custom cache exists |
| `revocation_to_denial_seconds` | Revoke delay on RS |
| `raw_token_telemetry_leak_test_failed` | Sentinel/secret redaction test violation |

Do not use raw AT/RT, `sub`, email, client secrets, JSON payloads, or HMAC fingerprints as arbitrary metric labels. Allowlisted `schema_version` and `reason_code` can be used to avoid cardinality and privacy risks.

## 32. Response parser test matrix

The matrix below covers **wire protocol**, **schema/type validation**, **principal/authority mapping**, **OAuth policy**, and **fault tolerance**. Do not test only the `active:true` happy path.

| Test case | Input or condition | Expected |
|---|---|---|
| `active:true` JSON boolean | HTTP 200 from trusted AS | Proceed to parse further metadata |
| `active:false` JSON boolean | HTTP 200 | Return no principal |
| Missing `active` | HTTP 200 `{"scope":"orders:read"}` | Fail closed |
| `active:"true"` | Wrong String type | Reject; do not coerce to boolean |
| `active:1` | Wrong Number type | Reject |
| `active:null` | Null field | Reject |
| `active:true` yet other empty body | Incomplete JSON | Do not fabricate required fields |
| JSON root array | `[{"active":true}]` | Reject schema |
| JSON root scalar | `true` or `"ok"` | Reject schema |
| JSON duplicate `active` | Two conflicting keys | Parser policy rejects / disallows ambiguity |
| Malformed JSON | Missing braces, bad encoding | Reject; do not log raw body |
| JSON exceeds byte size | Oversized payload | Blocked prior to deserialization |
| JSON nesting too deep | Huge nested map/list | Blocked per parser limits |
| Wrong HTTP Content-Type | `text/html` or binary | Reject or handle explicitly per contract |
| HTTP 401 AS | Wrong RS caller client-secret | Do not assign user token invalid |
| HTTP 429 AS | Rate limit | Fail closed, bounded retry/backoff |
| HTTP 500/503 AS | Dependency outage | Create no principal |
| TLS hostname mismatch | Connection to untrusted AS | Fail closed |
| Client-chosen AS URL | Introspection URI from header | Reject dangerous config / SSRF |
| Redirect to another host | AS returns 302 | Do not forward token/secret outside allowlist |
| Standard `scope` string | `orders:read orders:write` | Map exact `SCOPE_...` authorities |
| Non-standard `scope` array | `["orders:read"]` | Accept only when legacy adapter/version permits |
| `scope` number/null/map | Wrong type | Reject/deny per contract |
| `scope` containing substring | `orders:read-all` | Do not automatically grant `orders:read` |
| Scope alias | `order.read` with approved mapping | Map alias only per allowlist |
| Duplicate `scope` | Duplicate values | Deduplicate or clear policy, add no privileges |
| Excessively long `scope` | Thousands of scopes | Reject per size/count limit |
| `aud` string | `orders-api` | Accept if matching |
| `aud` list | `["orders-api","other-api"]` | Membership check per contract |
| `aud` wrong audience | `payments-api` | Reject |
| Missing `aud` | Orders requires audience | Reject |
| `aud` wrong type | `42`/map/null | Reject |
| Valid `client_id`, wrong `aud` | Known client | Reject; the two fields are not equivalent |
| `exp` Instant | After test time | Accept if other policies pass |
| `exp` equals test time | Boundary | Reject |
| Past `exp` | Expired | Reject |
| Missing `exp` | Orders mandates it | Reject |
| `exp` string | Violates canonical profile | Reject, except matching-version legacy parser |
| `exp` milliseconds | 13-digit number | Detect contract drift/range violation |
| `exp` overflow | Huge epoch | Reject with safe error code |
| Unusual future `iat` | Per AS policy | Reject/alert when policy requires |
| Future `nbf` | Per token profile | Do not accept early |
| Valid String `tenant_id` | `tenant-blue` | Used for tenant authorization |
| Missing `tenant_id` | Mandatory in multi-tenant API | Reject |
| `tenant_id` map/list/number | Wrong type | Reject |
| Conflicting duplicate `tenant_id` | Top-level and nested differ | Reject/schema conflict |
| Valid `permissions` list | `["order.view"]` | Map only allowed permissions |
| `permissions` string | `"order.view"` instead of list | Reject when contract requires list |
| `permissions` contains object | Mixed types | Reject |
| Unknown `permissions` | `admin.everything` | Grant no authorities |
| `permissions` present yet scope missing | `order.export`, missing `orders:export` | Do not grant `ORDER_EXPORT` |
| Both `permissions` and scope valid | Both include export | Grant `ORDER_EXPORT` if policy permits |
| `permissions` too many items | 10000 entries | Reject/quota |
| `sub` present | Valid user token | Principal name per contract |
| `sub` missing in service token | Valid `client_id` present | Service identity per policy, no fabricated user |
| ID token sent to RS by mistake | OIDC ID token, wrong AT contract | Reject |
| Refresh token sent to RS by mistake | RT is not AT | Reject |
| `cnf.jkt` present | DPoP-bound AT | RS must still verify request proof |
| `cnf["x5t#S256"]` present | mTLS-bound AT | RS must still verify client certificate |
| `cnf` missing when profile requires | Sender-constrained endpoint | Reject |
| `active:false` with extra metadata | AS returns unneeded PII | Do not use/expose metadata |
| Valid legacy `data` | Approved `schema_version` | Parser builds canonical principal |
| Legacy `data` wrong type | String instead of map | Reject |
| Legacy expired ISO time | `expires_at` equals test time | Reject |
| Legacy unknown version | `legacy-v999` | Reject/alert; do not guess schema |
| Decorator bypassed | Bean/chain uses default introspector | Integration test must catch missing audience check |
| Custom converter drops authorities | Only `ROLE_USER` remains | Test must catch missing `SCOPE_...` |
| AS revokes token | `active:false` on new call | RS denies |
| Positive cache after revoke | TTL unexpired | Measure revocation-to-denial SLO |
| Cache exceeds `exp` | Expired positive result | Must not be used |
| AS timeout not cached | Unable to verify | Fail closed |
| Parser logs | Sentinel raw token | Must not appear in any sink |
| Multi-AS | Token from non-allowlisted issuer | Reject |
| Public route without token | No Authorization | Do not call introspection |

### 32.1. Why are two test layers needed?

**Unit tests** verify the parser against Java values across all mis-typed branches; **HTTP integration tests** prove real AS responses flow through the authentication filter, client credentials, network transport, and exception translation. When changing Spring Security/BOM, rerun both suites; never rely on a simulated `MockMvc opaqueToken()` test to claim the real parser works.

## 33. Common misconceptions

**“Parsing custom responses means you can skip `active`.”** False. `active` is the core condition per RFC 7662; custom parsing must not grant access when the AS says inactive.

**“RFC 7662 requires every response to have `aud`, `sub`, `exp`.”** False. They are optional metadata per the RFC; **the RS may require them under its own contract**.

**“HTTP 200 from introspection means the token is active.”** False. HTTP 200 can carry `active:false`.

**“HTTP 401 from introspection proves the user's bearer AT expired.”** False. It is usually an RS caller error with the AS.

**“Response `active:"true"` is equivalent to boolean `active:true`.”** Not compliant with JSON/RFC standards; permissive coercion hides contract errors.

**“Scope is a list in every standard JSON response.”** False. RFC 7662 uses a space-delimited string; Spring may normalize to a collection in the principal.

**“`exp` is always a Java `Long`.”** False. After Spring's claims converter it may be an `Instant`; understand each layer's representation.

**“`Instant.parse` should be used for all `exp`.”** No. RFC `exp` is Unix epoch seconds; ISO strings belong only to specific legacy contracts.

**“`client_id` can replace `aud` because both are strings.”** False. Client and resource identities differ.

**“Every extension claim is trustworthy to grant ROLE.”** False. Data from a trusted AS still requires schema, allowlist, and authorization policy checks.

**“`permissions` contains `admin` so `ROLE_ADMIN` can be assigned.”** No. Rights granted for the proper issuer/audience/scope and an approved mapping are needed.

**“The AS returned `tenant_id`, so checking `order.owner` is unnecessary.”** False. Scope/audience/tenant from a token do not prove object-level rights.

**“Opaque access tokens can be decoded into JSON to get claims.”** Do not assume so; opaque tokens are typically secrets/references, and the AS governs metadata.

**“A custom `OpaqueTokenIntrospector` is automatically wrapped by Spring's default introspector.”** Not by default. A custom bean can **replace the default**; it must delegate to a trusted source.

**“`setAuthenticationConverter` creates `BearerTokenAuthentication` directly.”** False. It customizes the principal; another provider/converter creates the Authentication.

**“To map an authority, you must replace the Bearer filter yourself.”** No. Using a decorator or claims converter at the right layer is simpler.

**“JSON parsing in the controller is safe too because the Bearer header is present.”** No. Controllers should not treat raw payloads as verified principals.

**“On AS timeout, creating a temporary principal with fewer scopes is safe.”** No. Without verification results, the caller cannot arbitrarily be treated as authenticated.

**“All AS errors should report `invalid_token`.”** No. That hides TLS/secret/outage issues and causes retry/relogin storms.

**“Simply adding a positive cache solves AS outages.”** No. Caches have a stale window and require TTL, revoke SLO, and issuer/resource binding.

**“Deleting cache keys is unrelated to privacy.”** No. Cached principals can contain subject/tenant/PII.

**“DPoP/mTLS only needs parsing `cnf`.”** False. The current request's proof/cert still must be verified.

**“`OAuth2AuthenticatedPrincipal#getAttributes()` is safe to return from an API.”** No. Attributes may contain internal claims and personal data.

**“Unit tests creating fake principals prove the HTTP AS config is right.”** False. AS stub integration is needed.

**“For debugging, logging the entire introspection response is faster.”** Dangerous. It can expose tokens/client secrets/PII and replicate into APM/alerts.

**“Unknown JSON fields must always make RFC introspection fail.”** Not necessarily; the RFC permits extensions. **Unknown fields must not be used to elevate privileges**; mis-typed policy-deciding fields must be handled strictly.

**“When `schema_version` is unknown, guess the latest version.”** No. Schema drift must be detected and handled via an allowlist, not fail-open.

## 34. Checklist for implementing a custom introspection parser

1. Identify which **AS/issuer/resource** is permitted to verify tokens; never take the introspection URI from client input.
2. **Understand the RFC 7662 contract**: `active` is mandatory boolean; inactive is often just `active:false`.
3. Separate **HTTP errors** from token `active:false` right at the transport layer.
4. Prefer **default `SpringOpaqueTokenIntrospector`** and decorators before writing an HTTP client yourself.
5. With a custom bean, **delegate to a real trusted introspector** before returning a principal.
6. Use `setAuthenticationConverter` when needing to **build principals from typed claim accessors**, without confusing it with authentication converters.
7. When the AS returns legacy JSON, **prefer normalizing at AS/adapter**; if forced to parse yourself, define a versioned schema.
8. **Block on TLS hostname/cert verification failures**; do not disable TLS verification.
9. Issue **dedicated RS introspection credentials**, stored in a secret manager with a rotation policy.
10. Do not log raw Bearer ATs, form `token=...`, Basic secrets, or full HTTP requests/responses.
11. Bound response byte size, JSON nesting depth, and claim count prior to deserialization.
12. Accept `active` only as **JSON boolean true**; `false` or wrong types grant no principal.
13. For mandatory policy fields (`aud`, `exp`, `tenant_id`), **fail closed when missing or mis-typed**.
14. Normalize scopes accurately: `SCOPE_` mapping, exact match, no substrings.
15. **Do not fabricate roles from unknown permissions** or client-asserted attributes.
16. Distinguish `sub` from `client_id`; service tokens must not become user tokens.
17. Audience uses a resource-exact allowlist, not inferred from client ID.
18. Expiry uses `Instant`/epoch seconds with exact units; test overflow, null, boundaries, and skew policy.
19. Do not skip `nbf`/issuer/sender constraints when required by the profile.
20. For `cnf`, deploy separate **DPoP/mTLS proof verification** with no downgrading.
21. Guard tenant/object permissions in the service layer, not relying on scopes alone.
22. Separate taxonomy: `INVALID_ACCESS_TOKEN`, `AS_CALLER_UNAUTHORIZED`, `AS_UNAVAILABLE`, `SCHEMA_INVALID`.
23. **Fail closed on all AS/JSON/parser errors** when no valid unexpired verified cache exists.
24. If caching, positive TTL must not exceed `exp` and must satisfy a revocation-to-denial SLO.
25. Cache keys must bind issuer/resource/parser version; do not store raw ATs as keys/logs.
26. Invalidate/reconcile caches when the AS revokes or parser/authorization policies change.
27. Retain only minimal principal attributes to limit privacy leakage.
28. Have safe error responses and logging allowlists; keep tokens/sensitive claims out of exceptions.
29. **Unit test mappers** with `Clock.fixed`, active true/false, audience, scope, exp, tenant, and mis-typed permissions.
30. **Unit test legacy parsers** with malformed/missing nested JSON fields, schema versions, time, and size.
31. **Real HTTP integration tests** via mock AS, not substituted with `opaqueToken()`.
32. Test 401/403/429/5xx/timeouts/TLS and ensure no principal is granted when unverifiable.
33. Test multi-AS/multi-tenant, duplicate JSON keys, and downgrades/redirects.
34. Measure metrics for schema drift, parser errors, AS latency, and revocation SLO without storing raw tokens.
35. Review Spring Security 6.5/7.x APIs and Boot BOM on upgrades; run regression tests before rollout.

## 35. Conclusion

**Parsing custom responses** in a **Custom OpaqueTokenIntrospector** is not merely converting JSON into Java objects. It is the **security boundary** between AS-verified token data and an `OAuth2AuthenticatedPrincipal` that Spring Security will use to build `BearerTokenAuthentication`. A proper parser must preserve **`active`, scope, audience, expiration, issuer/tenant, and sender-constraint semantics**, validate schemas/types/ranges intentionally, never fabricate permissions when metadata is missing, and never let unverified tokens reach business APIs.

**Implementation choices should move from least privilege to greater responsibility:** use `SpringOpaqueTokenIntrospector` for RFC 7662, write a **decorator** to validate/normalize verified principals, use **`setAuthenticationConverter`** if typed-claims mapping is needed, and only build a **custom HTTP client + strict wire parser** when a legacy AS truly cannot normalize responses. Together with an error taxonomy, TLS/credential management, cache TTL/revocation SLOs, and thorough unit/integration tests, a Resource Server can handle custom responses **without trading away OAuth 2.0 correctness and safety**.

**Official references:**

- [Spring Security 6.5 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security 7 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html) — `withIntrospectionUri`, `introspect`, `setAuthenticationConverter`.
- [Spring Security — OAuth2TokenIntrospectionClaimAccessor Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2TokenIntrospectionClaimAccessor.html) — `getScopes`, `getAudience`, `getExpiresAt`.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html).
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional claims, HTTP errors, and caching risks.
- RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 8705 (mTLS Certificate-Bound Access Tokens); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
