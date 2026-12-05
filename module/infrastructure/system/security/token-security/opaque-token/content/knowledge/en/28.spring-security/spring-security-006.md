# OpaqueTokenAuthenticationProvider

**Chapter:** Spring Security  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

`OpaqueTokenAuthenticationProvider` is an `AuthenticationProvider` in **Spring Security OAuth 2.0 Resource Server (Servlet)**. It accepts an authentication request containing an **opaque Bearer access token**, delegates token verification to an `OpaqueTokenIntrospector`, and then creates an `Authentication` for Spring Security. When configuring a Resource Server using the official DSL, Spring Security can automatically assemble this provider into the authentication chain.

An opaque access token is typically just a high-entropy secret string. The Resource Server (RS) cannot read that string to determine `sub`, `scope`, `aud`, expiration, or revocation status on its own. The **Authorization Server (AS)** is the authoritative source; the RS typically calls the **RFC 7662 Token Introspection Endpoint** to check whether the token is still active. This is an important design difference compared to the JWT flow that verifies signatures and claims locally.

This lesson explains in detail the position of `OpaqueTokenAuthenticationProvider` in the **filter chain**, the `supports`/`authenticate` interface, how to use `OpaqueTokenIntrospector` and `OpaqueTokenAuthenticationConverter`, Spring Boot configuration, custom audience checking, scope mapping, error handling, caching, revocation, and testing. The goal is not only to make an API "accept a token", but also to design **proper authorization, fail-closed behavior, and control over token state freshness**.

> **Version scope:** Examples focus on **Spring Security Servlet 6.5+ and 7.x**. `OpaqueTokenAuthenticationProvider` has existed since 5.2; `setAuthenticationConverter` since 5.8; the `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder since 6.5. Spring Security WebFlux uses **ReactiveOpaqueTokenIntrospector** and the corresponding reactive components, rather than directly using the Servlet provider shown in this lesson. When using Spring Boot, let the BOM manage the compatible set of versions.

## 1. What does this provider solve?

A Client calls the orders API:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_TOKEN
```

The RS must not assume that every string prefixed with `opa_` is valid; that is just a dummy notation in the example. Unless there is another AS-authorized self-verification mechanism, the RS needs **introspection**:

```text
Bearer token từ Client
  -> Resource Server kiểm trạng thái qua AS
  -> nếu token active, lấy scope/audience/sub...
  -> xác thực token thành công
  -> kiểm quyền theo route và dữ liệu
  -> trả API response nếu được phép
```

`OpaqueTokenAuthenticationProvider` is part of the **credential authentication step**, and does not directly issue, revoke, or refresh access tokens.

| Task | Main Component | Provider's Responsibility? |
|---|---|---|
| Read the Bearer header from the HTTP request. | `BearerTokenAuthenticationFilter` and web-layer token resolver/converter. | **No**. |
| Select a suitable provider to authenticate. | `AuthenticationManager` / `ProviderManager`. | **No**. |
| Introspect the token and return verified metadata. | `OpaqueTokenIntrospector`. | **Delegated** to the introspector. |
| Create an authenticated `Authentication` from valid metadata. | `OpaqueTokenAuthenticationProvider` + converter. | **Yes**. |
| Place the authentication into `SecurityContextHolder`. | Authentication filter and security context infrastructure. | **No** directly in the Controller. |
| Check which scopes a route is granted. | Spring Security authorization rules. | **No**. |
| Check whether the user owns a specific order. | Business/domain-layer authorization. | **No**. |
| Issue tokens, handle refresh/revocation. | Authorization Server. | **No**. |

**Distinguish authentication from authorization:** The provider returning a successful authentication **does not mean** the user/token is allowed to access every endpoint.

## 2. APIs to identify accurately

| API | Package | Role |
|---|---|---|
| `OpaqueTokenAuthenticationProvider` | `org.springframework.security.oauth2.server.resource.authentication` | Provider that authenticates opaque Bearer tokens. |
| `BearerTokenAuthenticationToken` | `org.springframework.security.oauth2.server.resource.authentication` | **Unverified** authentication request containing the raw token. |
| `BearerTokenAuthentication` | `org.springframework.security.oauth2.server.resource.authentication` | Default successful authentication. |
| `OpaqueTokenIntrospector` | `org.springframework.security.oauth2.server.resource.introspection` | `introspect(String token)` returns `OAuth2AuthenticatedPrincipal` when the token is valid. |
| `SpringOpaqueTokenIntrospector` | `org.springframework.security.oauth2.server.resource.introspection` | Adapter that calls the AS introspection endpoint. |
| `OpaqueTokenAuthenticationConverter` | `org.springframework.security.oauth2.server.resource.introspection` | Converts the token + verified principal into an `Authentication`. |
| `OAuth2AuthenticatedPrincipal` | `org.springframework.security.oauth2.core` | Principal with attributes and authorities. |
| `BearerTokenAuthenticationFilter` | `org.springframework.security.oauth2.server.resource.web.authentication` | Servlet filter that initiates the Bearer request authentication flow. |
| `SecurityFilterChain` | `org.springframework.security.web` | Configures HTTP authentication/authorization. |
| `JwtAuthenticationProvider` / `JwtDecoder` | Resource Server and JOSE/JWT APIs | **JWT** flow, not the default opaque token introspection flow. |

**Two different converters:** `OpaqueTokenAuthenticationConverter` turns the **introspection result** into an `Authentication`. In Spring Security 7.x, `BearerTokenAuthenticationConverter` at the **web** layer has the job of turning an **HTTP request** into a `BearerTokenAuthenticationToken`. Their names look similar, but they are two different extension points; they do not replace each other.

### A design principle

Do not parse an opaque token as a JWT, build an authenticated principal from the string's contents, and skip the AS. **An unguessable string is not proof that a token is active**, and early revocation will not work if the RS only checks the format.

## 3. Detailed flow from HTTP to SecurityContext

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as ProviderManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / API
    C->>F: GET /orders/42; Authorization: Bearer A
    F->>F: Tạo BearerTokenAuthenticationToken(A)
    F->>M: authenticate(request)
    M->>P: authenticate(BearerTokenAuthenticationToken)
    P->>I: introspect(A)
    I->>AS: POST /introspect với credential riêng của RS
    AS-->>I: active=true, scope, aud, sub, exp...
    I-->>P: OAuth2AuthenticatedPrincipal
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>M: Authentication thành công
    M-->>F: Authentication thành công
    F->>F: Lưu Authentication vào SecurityContext
    F->>A: Tiếp tục filter chain
    A->>A: Kiểm scope, audience và quyền dữ liệu
    A-->>C: Response được phép
```

If the AS returns the token as inactive or cannot verify it, the pipeline **must not** create a successful authentication and proceed into the protected resource as an authenticated user.

### Five important scenarios

1. **Missing Bearer token:** routes requiring authentication typically reject with HTTP 401.
2. **AS returns `active: true`:** the provider creates an `Authentication`; authorization rules must still be evaluated.
3. **AS returns `active: false`:** the token is rejected, typically resulting in HTTP 401.
4. **Token is active but lacks scope:** authentication succeeded, but authorization fails, typically HTTP 403.
5. **AS times out or returns HTTP 5xx:** there is no valid conclusion about the token; **fail closed**. The specific HTTP status depends on exception handling; not every Spring Security version returns 503 by default.

**HTTP 200 from the introspection endpoint does not mean the token is valid** if the body is `{"active": false}`. The boolean `active` field is the status field per RFC 7662.

## 4. Constructor, `supports`, and `authenticate`

`OpaqueTokenAuthenticationProvider` implements `AuthenticationProvider` and is a `final` class. To customize it, **compose** via the introspector/converter rather than subclassing the provider to override it.

Constructor:

```java
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// introspector là bean/instance đã được cấu hình từ nguồn AS đáng tin.
AuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);
```

**`supports(Class<?>)`** indicates that the provider can handle `BearerTokenAuthenticationToken`, **not** proof that the token is valid:

```java
var provider = new OpaqueTokenAuthenticationProvider(introspector);

boolean supported =
        provider.supports(BearerTokenAuthenticationToken.class); // true

boolean unsupported =
        provider.supports(UsernamePasswordAuthenticationToken.class); // false
```

Class names in the short snippet assume corresponding imports are present. `supports` returning `true` only indicates that the **Authentication request type** is supported.

**`authenticate(Authentication)`** receives the request, extracts the raw bearer token, calls `introspector.introspect(token)`, and then delegates to the converter to build an `Authentication`. When the introspector signals an invalid token, the provider **does not let it through**.

```text
BearerTokenAuthenticationToken(raw token)
  -> OpaqueTokenIntrospector.introspect(raw token)
  -> OAuth2AuthenticatedPrincipal (nếu hợp lệ)
  -> OpaqueTokenAuthenticationConverter.convert(raw token, principal)
  -> BearerTokenAuthentication (mặc định)
```

## 5. AS introspection and token states

Typical request from the RS to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_RANDOM_ACCESS_TOKEN&token_type_hint=access_token
```

**The Basic credentials belong to the RS for calling introspection**, not the user's password and not the raw bearer token being introspected. The AS must authenticate/authorize the caller and must not leak token metadata beyond its permissions.

Example of an active token:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-demo-123",
  "scope": "orders:read orders:write",
  "aud": ["api://orders"],
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000600
}
```

Example of an expired/revoked/unknown token:

```json
{
  "active": false
}
```

**RFC 7662 only requires the boolean `active` field** in a valid introspection response; fields such as `scope`, `aud`, `exp`, `sub`, `client_id`, etc. are optional per the RFC, though an **RS–AS contract** may require some of them to enforce authorization properly.

**Do not coerce** `"active": "true"` to `true` if the response schema is invalid. HTTP 401/500 or a timeout **is not** a trustworthy `active: false`; it is an RS→AS authentication error or an infrastructure error.

### `scope` to authorities

Per RFC 7662, `scope` is a **space-separated string**. Spring Security typically maps each scope to a `GrantedAuthority` prefixed with `SCOPE_`:

```text
Introspection: "scope": "orders:read orders:write"

Authentication authorities:
  SCOPE_orders:read
  SCOPE_orders:write
```

Do not use `String.contains("read")` to check scopes manually; match the **exact** authority name to avoid confusing a token that has a scope for a different API.

## 6. Resulting authentication and principal

After valid introspection, Spring Security creates a `BearerTokenAuthentication` by default, where:

- `getPrincipal()` is typically an `OAuth2AuthenticatedPrincipal`.
- `getTokenAttributes()` provides access to the token attributes returned by the introspector.
- `getAuthorities()` contains the authorities mapped from scopes and other authorities depending on version/configuration.
- `SecurityContextHolder` stores the authentication in the request context via the filter chain, not via a line written manually in a Controller.

Example Controller reading `sub` provided by the AS:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SubjectController {

    @GetMapping("/me")
    String currentSubject(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        String subject = principal.getAttribute("sub");
        return subject != null ? subject : "no-subject";
    }
}
```

**The sole purpose of the example is to illustrate reading an attribute**. A real API must explicitly decide whether it is permitted to return `sub`; never return the raw token or the full `principal.attributes` as a debug endpoint.

### Do not assume `Authentication#getName()` is a username

In the default configuration, the authentication name is typically taken from `sub` when present. `sub` may be a pairwise/audience-scoped pseudonym, internal user ID, or another subject, **not necessarily a login name/email**. With the `client_credentials` grant, the principal may even represent a Client rather than a user.

### Version 7.x note

Per current reference documentation, some Spring Security 7.x branches add an authentication factor authority such as **`FACTOR_BEARER`**. Therefore:

- Do not write a test asserting `authorities.size() == 2` just because there are two scopes.
- When writing a custom converter, do not accidentally drop factors/authorities that security rules rely on.
- Check the behavior of the Spring Security version you are running; do not rely on assumptions from older articles.

## 7. Dependencies and minimal Spring Boot configuration

With Gradle:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

Maven equivalent:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Do not force an individual dependency version that conflicts with the corresponding Spring Boot BOM.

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

Example values (not real secrets):

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<managed-secret>
```

**Do not commit real secrets** to Git; provision the RS's own credentials via Secret Manager/KMS/runtime. The introspection endpoint requires HTTPS, and the RS must be authorized to view token metadata within the proper scope.

If the application does not yet have an `OpaqueTokenIntrospector` bean, Spring Boot can provide a default bean based on properties. Likewise, Boot can configure a default filter chain when the application does not define a custom `SecurityFilterChain`. **Write rules for the actual endpoints**, rather than assuming "having the starter means every route is protected properly".

## 8. `SecurityFilterChain` with explicit scope checks

A Servlet API configuration for an orders service:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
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

The code snippet illustrates **one** `SecurityFilterChain`. Additional methods (`PUT`, `PATCH`, `DELETE`), internal routes, and health endpoints must be declared according to actual requirements; `anyRequest().denyAll()` prevents accidentally leaving undesigned endpoints open.

**`hasAuthority("SCOPE_orders:read")` only checks the scope.** For `GET /orders/42`, the business layer must also check whether the subject/tenant is authorized to read **order 42**. An active token with a scope to read orders **must not be allowed to read everyone else's orders**.

**CSRF:** A stateless API authenticating via a Bearer header has a different threat model from an application using automatically sent cookies. Do not blindly copy `csrf.disable()` if browser sessions or cookies also authenticate requests.

## 9. Customizing `OpaqueTokenIntrospector` with a bean

To customize the HTTP client and metadata checks, declare an `OpaqueTokenIntrospector` bean or pass an introspector into the DSL.

### Builder from Spring Security 6.5

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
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

`withIntrospectionUri(...)` is provided starting in **6.5**. For 6.0–6.4, consult the constructor/builder API actually present in that version; do not copy newer code assuming all branches are identical.

**The builder accepts un-URL-encoded `clientId` and `clientSecret`.** Do not manually double-encode the secret or place RS credentials in the introspection URI query string.

### A configuration variant via DSL

```java
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http.authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o
            .opaqueToken(t -> t.introspector(introspector)));
    return http.build();
}
```

The `SecurityFilterChain` examples are **independent options**, not instructions to create multiple chains that all match every request in one application. With multiple chains, matchers and order must be configured explicitly, and tests must verify which route is actually selected.

## 10. Using the provider directly in `ProviderManager`

Most applications only need the Resource Server DSL; **there is no need to manually instantiate the provider in a Controller**. However, manual instantiation is useful for unit tests or integration adapters with a custom `AuthenticationManager`.

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ProviderExample {

    public static Authentication authenticate(
            OpaqueTokenIntrospector introspector, String rawToken) {

        OpaqueTokenAuthenticationProvider provider =
                new OpaqueTokenAuthenticationProvider(introspector);
        AuthenticationManager manager = new ProviderManager(provider);
        Authentication request =
                new BearerTokenAuthenticationToken(rawToken);

        return manager.authenticate(request);
    }
}
```

**The code only illustrates the pipeline at method scope.** Production should not create a new `ProviderManager` on every HTTP request; let Spring Security manage beans/filters/entry points. If `authenticate` fails, the API must not fall back to a "temporarily authenticated" principal.

## 11. What is `OpaqueTokenAuthenticationConverter` for?

After the introspector verifies that the token is valid, the provider calls `OpaqueTokenAuthenticationConverter` to build an `Authentication`.

Interface:

```java
Authentication convert(
        String introspectedToken,
        OAuth2AuthenticatedPrincipal authenticatedPrincipal);
```

The provider has a setter:

```java
OpaqueTokenAuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);

provider.setAuthenticationConverter(customConverter);
```

`customConverter` in the example is an already-defined instance of `OpaqueTokenAuthenticationConverter`; this is **API setter illustration code**, not a complete standalone class without declaring the variable.

| When customization is needed | Appropriate place | Reason |
|---|---|---|
| Change how `Authentication` or authorities are built after valid introspection. | `OpaqueTokenAuthenticationConverter`. | That is the converter's job. |
| Check audience/issuer/tenant from token metadata. | `OpaqueTokenIntrospector` decorator or trusted policy before authorization. | A token for the wrong domain must be **rejected**, not merely changed in type. |
| Check the HTTP Bearer header, where the token is extracted from. | Servlet filter/request converter/resolver. | Does not belong to the post-introspection stage. |
| Check permission on a specific order. | Authorization manager, method security, or domain service. | Scope/principal alone is not enough. |
| Cache introspection results. | Introspector wrapper + managed cache. | Allows separate control over TTL, `no-store`, revocation, and AS errors. |

### Risks of a custom converter

- Do not map `ROLE_ADMIN` or elevated privileges from Client-supplied headers/bodies.
- Do not write `introspectedToken` into attributes/logs; it is the raw bearer credential.
- Do not drop required scopes, issuer/tenant, principal, or authentication factors.
- Do not turn an exception from the AS into a successful `Authentication`.
- Verify converter output against the **Spring Security version** being run, especially when using factors/MFA models.

**Using a converter for a business-specific principal is optional**, not a mandatory step for every Resource Server.

## 12. Customizing audience checking with an introspector decorator

Suppose the AS issues a token with `aud=["api://payments"]`, but the request goes to `orders-api`. Even when `active:true`, the token **is not meant for this Resource Server**.

A decorator that checks exact audience before the provider creates an authentication:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String requiredAudience) {
        this.delegate = delegate;
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object audiences = principal.getAttribute("aud");

        boolean accepted = requiredAudience.equals(audiences)
                || (audiences instanceof Collection<?> values
                    && values.contains(requiredAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                    "Token audience does not match this resource");
        }
        return principal;
    }
}
```

**This is a decorator for an RS with a fixed audience**, assuming `aud` from the AS is a string or a `Collection`. Production must validate schema, issuer/tenant, and other route constraints; a space/comma-containing `aud` string must not be matched by substring. Do not take `requiredAudience` from arbitrary Client HTTP input.

Register it in place of the introspector bean in section 9:

```java
@Bean
OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret) {

    OpaqueTokenIntrospector base =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                    .clientId(clientId).clientSecret(clientSecret).build();

    return new AudienceCheckingIntrospector(base, "api://orders");
}
```

**Do not add both beans with the same name in the same configuration.** This example **replaces** the simple bean; the Java imports are used similarly to section 9. For a gateway verifying multiple APIs, the audience policy must be based on the **trusted resolved target route**, not one global audience for every backend.

### Why throw `BadOpaqueTokenException`?

An incorrect audience means the token is **invalid for use at this RS**. `BadOpaqueTokenException` is Spring Security's exception type for an invalid opaque token. Do not catch every `OAuth2IntrospectionException` and turn it into an inactive token, because timeout, TLS, or AS credential errors can be **infrastructure verification failures**.

## 13. Checking expiration, issuer, and AS state

Per RFC 7662, `exp`/`nbf`/`iat` in JSON mean Unix epoch seconds. However, Java introspectors may **normalize attribute types**, for example to temporal types; therefore check the contract and Javadoc before casting.

| Condition | Risk | Required check |
|---|---|---|
| `active:false` | Token is inactive, revoked, expired, or unrecognized. | Reject the token; do not guess the reason if the AS does not disclose it. |
| `now >= exp` | Token has expired if there is no leeway. | Do not grant access or cache success past `exp`. |
| `now < nbf` | Token is not yet valid. | Disallow per policy. |
| Wrong `aud` | Token is intended for a different API. | Exact audience match. |
| Wrong issuer/tenant | Token is from another trust domain. | Bind to the configured AS and verified context. |
| Grant or Client disabled | Token may become inactive before `exp`. | AS reflects state via introspection. |
| Token lacks `exp` but RS needs an expiry to cache | No basis to determine TTL. | Clear AS/RS contract or do not cache. |
| Wrong metadata type | May be cast incorrectly and misgrant access. | Validate schema; do not grant access by guesswork. |

**Do not use `iat + assumed configured TTL` in place of the authoritative expires_at**. A token may be revoked or have a different TTL depending on Client/scope/audience. The RS must not "extend" a token after the AS considers it inactive.

### Revocation and cleanup

An expired/revoked token **may still have a record in the database** for auditing or later cleanup. The record existing does not mean the token is `active`. Conversely, a token that has not yet reached `exp` but has been revoked by the AS must be treated as inactive once the authoritative state is observed.

## 14. HTTP 401, 403, and dependency failures

| Scenario | Meaning | Appropriate RS behavior |
|---|---|---|
| Missing Bearer token | No accepted credential provided. | 401 on protected routes. |
| Non-existent, expired, revoked, or inactive token | Invalid credential. | Typically 401, Bearer `invalid_token`. |
| Token active but wrong audience | Not issued for this RS. | Do not grant access; typically a credential error at the RS. |
| Token active, right aud, missing `orders:write` | Authenticated but lacking scope. | Typically 403, `insufficient_scope` where appropriate. |
| Right scope but wrong ownership/tenant | Business authorization failure. | 403 or 404 per anti-enumeration policy. |
| AS introspection returns 401 due to wrong RS credentials | Error between RS and AS. | Do not grant access; classify as dependency/configuration error. |
| AS timeout/5xx/corrupted schema | No trustworthy authentication evidence. | Fail closed; status code per config, can customize 503. |

Sample Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

**Do not claim that Spring Security returns 503 by default for every AS error.** Specific exception mapping depends on version/handler; integration tests must verify both **no data returned** and **the HTTP status matching the API contract**.

### Do not lump every error into `invalid_token`

If the AS experiences an outage, the RS does not know whether the token is active or inactive. Returning "token expired" in all cases causes the Client to refresh/re-login improperly and hides infrastructure incidents. However, **distinguishing errors** must not turn into **allowing requests**; fail closed remains mandatory when fresh evidence or a permitted unexpired cache entry is missing.

## 15. Introspection caching and revocation lag

The AS is a dependency on the request path. Introspecting every request can increase latency and AS load. Caching can help, **but do not assume `OpaqueTokenAuthenticationProvider` provides positive caching out of the box per the application's SLA**. Typically an introspector wrapper or equivalent infrastructure is needed.

Example:

```text
T0:    AS phát A, exp=T0+600
T0+10: RS introspect A -> active=true
T0+20: AS revoke A
T0+21: RS có thể còn positive cache A
T0+N:  TTL hết hoặc invalidation tới -> RS thấy active=false
```

Even a policy-compliant positive cache can introduce **revocation visibility lag**. If the revocation SLA is 5 seconds but a 60-second cache has no invalidation, the system fails the SLA.

### Positive TTL must be bounded

```text
remaining_token_lifetime = max(0, exp - now)
effective_positive_ttl = min(
    local_cache_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_response_has_no_store:
    do_not_cache()
```

The limits `AS_permitted_ttl` and `revocation_freshness_budget` are **policy/contract**, not mandatory RFC 7662 fields. Without `exp`, use a finite TTL confirmed by the AS/RS or do not cache; **do not treat the token as living forever**.

### Cache key considerations

- Trusted issuer/AS and tenant.
- Token represented by a safe lookup tag, avoiding logging the raw credential.
- Audience/RS or introspection caller permissions when the AS filters metadata per caller.
- Token type/binding context if required by the architecture.

**Do not carry over cached metadata for `orders-api` as authorization at `payments-api`**. Even with a valid `active:true` cache hit, each request must still check scope, audience, object authorization, and DPoP/mTLS proof if the token is sender-constrained.

## 16. Timeouts, throughput, and resiliency

When AS introspection is slow or unreachable, opaque token authentication is affected. Operational design needs:

1. **Finite connect/read timeouts** and appropriate connection pool capacity.
2. **HTTPS, certificate validation, and credential rotation** for RS→AS.
3. **Bounded circuit breaker/backoff**, avoiding retry storms during an AS outage.
4. **Rate limiting/bulkhead**, preventing an attacker from forcing the RS to introspect floods of random tokens and exhaust the AS.
5. **Latency/5xx/timeout/cache-hit metrics**, using bounded-cardinality labels without raw tokens.
6. **Outage policy**: permitted still-valid cache entries or reject; never synthesize a fake authenticated principal.
7. **Separate liveness from readiness**, preventing an AS outage from causing all RS instances to restart endlessly.

Newer Spring Security branches also offer `RestClientOpaqueTokenIntrospector` if you want to configure a `RestClient`; `SpringOpaqueTokenIntrospector` is also a supported adapter. **Do not assume default timeouts fit your SLO** and never place the RS client secret in the URL/query.

Anti-pattern example:

```text
try:
    introspect(token)
catch (any network error):
    return authenticatedPrincipal("system")  # SAI: FAIL OPEN
```

If the token cannot be verified via a trusted source or a permitted unexpired cache entry, **do not grant access**.

## 17. Sender-constrained tokens: what the Provider does not guarantee on its own

`OpaqueTokenAuthenticationProvider` is designed for **opaque Bearer tokens**. An introspection response containing `cnf` does not automatically cause the provider to verify a DPoP proof or mTLS certificate binding on **every HTTP request**.

Example of a key-bound token:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "jkt": "JWK_THUMBPRINT_DEMO"
  }
}
```

With **DPoP (RFC 9449)**, the RS must verify the proof JWT signed by the right private key, `htm`, `htu`, `ath`, `iat`, `jti`/nonce, and match the proof key thumbprint against `cnf.jkt` bound by the AS. **`active:true` does not prove the sender possesses the private key**.

With an **mTLS-bound access token (RFC 8705)**, the RS must verify that the authenticated Client TLS certificate thumbprint matches the token's `cnf["x5t#S256"]`. A self-asserted `X-Client-Cert` header from the Internet is not TLS proof.

| Check | Default Opaque Bearer pipeline | Needs to be added when applicable |
|---|---|---|
| Introspection `active` | Yes, via introspector. | RS permission to call AS, timeouts, and AS policy. |
| Scope authorities | Yes via mapping/default. | Exact scope and business authorization. |
| Route-based audience/tenant | Should not be assumed always right. | Decorator/policy with trusted audience. |
| DPoP proof per request | **Not just because of `cnf.jkt`**. | DPoP-aware middleware, `jti` anti-replay, and key binding. |
| mTLS certificate binding | **Not just because of `cnf["x5t#S256"]`**. | TLS identity, thumbprint verification at RS/gateway. |
| Cache/revocation policy | Does not broadcast revocations automatically. | AS state, TTL/invalidation, and SLA tests. |

**Do not downgrade a DPoP/mTLS-bound token to a bearer token** when the proof/certificate is missing. If binding cannot be verified per policy, the request must be rejected.

## 18. Privacy, secrets, and observability

Opaque tokens avoid exposing claims in the **credential string**; however, `BearerTokenAuthentication`, the principal, and the introspection response can still contain sensitive metadata.

**Do not log by default:**

- The `Authorization` header and raw access/refresh tokens.
- Basic credentials and the `token=...` request body at the introspection endpoint.
- The entire `Authentication`, `principal.getAttributes()`, username/email, and unnecessary `sub` mappings.
- Full URLs containing tokens, sensitive query parameters, or bearer tokens in exceptions.

**Safer to log:**

| Field | Purpose | Limit |
|---|---|---|
| Random `request_id` | Correlate logs for a single request. | Not a long-lived user ID. |
| Route/service ID | Categorize endpoints. | No raw token needed. |
| Authentication/authorization outcome | Success/invalid/scope-denied/AS-error. | Do not include secrets or PII in messages. |
| Introspection latency, timeout rate | SLO, capacity, and dependency errors. | Metric labels without token/user identifiers. |
| Verified issuer/tenant | Investigate trust-boundary issues. | Do not expose sensitive mappings. |

The AS may use a **pseudonymous `sub`** instead of a username, but the RS still has to check object authorization. A leaked Bearer token can be replayed regardless of whether a username can be read from it.

## 19. Unit testing `OpaqueTokenAuthenticationProvider`

**Unit tests** do not need to call a real AS. Use a fake `OpaqueTokenIntrospector` returning an `OAuth2AuthenticatedPrincipal` for fixture tokens.

### Valid case

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OpaqueProviderTest {

    @Test
    void successCreatesBearerTokenAuthentication() {
        OpaqueTokenIntrospector fake = token -> {
            assertEquals("opa_DEMO", token);
            return new DefaultOAuth2AuthenticatedPrincipal(
                    "demo-user",
                    Map.of(
                        "sub", "demo-user",
                        "scope", List.of("orders:read"),
                        "aud", List.of("api://orders")),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
        };

        var provider = new OpaqueTokenAuthenticationProvider(fake);
        Authentication authenticated = new ProviderManager(provider).authenticate(
                new BearerTokenAuthenticationToken("opa_DEMO"));

        assertNotNull(authenticated);
        assertTrue(authenticated.isAuthenticated());
        assertInstanceOf(BearerTokenAuthentication.class, authenticated);
        assertEquals("demo-user", authenticated.getName());
        assertTrue(authenticated.getAuthorities().stream()
                .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }
}
```

**Do not assert that the exact number of authorities equals the number of scopes**: Spring Security may add `FACTOR_BEARER` or other authorities depending on version. Assert that **expected authorities are present** and disallowed authorities **do not appear on their own**.

### Inactive token case

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InvalidOpaqueTokenTest {

    @Test
    void inactiveTokenIsNotAuthenticated() {
        OpaqueTokenIntrospector fake =
                token -> { throw new BadOpaqueTokenException("inactive token"); };
        var manager = new ProviderManager(
                new OpaqueTokenAuthenticationProvider(fake));

        assertThrows(AuthenticationException.class, () ->
                manager.authenticate(
                        new BearerTokenAuthenticationToken("opa_REVOKED")));
    }
}
```

This tests **provider + fake introspector** behavior, not a replacement for HTTP tests. Verify exact exception mapping in the running version. Do not put real tokens in fixtures or traces.

### Checking `supports`

```java
assertTrue(provider.supports(BearerTokenAuthenticationToken.class));
assertFalse(provider.supports(UsernamePasswordAuthenticationToken.class));
```

The fragment above assumes `provider` and the corresponding imports exist. `supports` only proves that the **request type** is supported, not that the token has been verified by the AS.

## 20. Integration testing and fault injection

A Spring Boot/MockMvc or HTTP-level test with a fake AS must verify the **actual SecurityFilterChain** and status/side effects, not just returning an `Authentication` object.

| Scenario | AS/RS State | Expectation |
|---|---|---|
| Valid token | `active:true`, right aud/scope/tenant. | GET allowed **if** object permission is valid. |
| No Authorization | Missing bearer token. | 401 on protected routes. |
| Non-existent token | Introspection HTTP 200, `active:false`. | Rejected, typically 401. |
| Expired or revoked token | AS returns inactive once state updates. | Must not grant access. |
| Valid expiry but wrong audience | `active:true`, `aud=api://payments`. | Audience decorator rejects. |
| Missing scope | `orders:read` used for POST requiring `orders:write`. | 403; no side effects. |
| Right scope but wrong tenant/owner | Subject does not own the resource. | No data returned. |
| Wrong `active` type in response | `"active":"true"`. | Authentication does not succeed. |
| Wrong RS introspection credentials | AS HTTP 401/403. | Fail closed; do not confuse with expired user token. |
| AS outage | HTTP 5xx/timeout/connection reset. | No access granted; classify as infrastructure error. |
| Cache past `exp` | Stale active cache entry. | Not used to authorize expired token. |
| AS `Cache-Control: no-store` | Response forbids caching. | Wrapper honors policy. |
| DPoP-bound token missing proof | Has `cnf.jkt` but client sends only raw bearer. | Sender-constrained route rejects. |
| Multiple RSs/tenants | Token/API with different audiences. | Do not share cached principal against policy. |
| Spring Security version upgrade | Authorities/filter behavior changes. | Tests still enforce scopes/factors and correct status. |

**Beyond HTTP status, test for zero side effects.** A rejected POST must not insert an order, issue a refund, or emit unauthorized business messages/events. Tests should track introspection call counts, cache hit/miss, and `WWW-Authenticate` contents without logging raw tokens.

### A test must know the decision timestamp

A token may still be valid when the Client starts sending the request, yet already expired when the AS/RS verifies it. Tests should control a **fake clock** or explicit verification timestamp, avoiding `sleep` and unreliable inferences at the `exp` boundary.

## 21. Anti-patterns when using the provider

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking the provider parses claims from the opaque token string itself. | No trusted verification source. | Understand the role of `OpaqueTokenIntrospector`. |
| Treating `supports=true` as proof of a valid token. | Bypasses real authentication. | `supports` only checks the request type. |
| Manually instantiating provider/manager in every Controller. | Bypasses Servlet filters and exception translation. | Use `SecurityFilterChain`. |
| Parsing opaque tokens as JWTs or trusting prefixes. | Fails to check state/expiry/revocation. | Introspect per AS contract. |
| Creating a temporary authenticated principal when AS errors. | Fail open. | Do not grant access without valid evidence. |
| Checking only `active:true`, skipping audience/tenant. | API A token works at API B. | Exact audience validation. |
| Checking scopes via substring `contains("read")`. | Can misgrant access. | Exact `SCOPE_...` authority match. |
| Having scope and skipping object-level authorization. | BOLA/IDOR, leaking other users' data. | Tenant/ownership/ACL checks. |
| Putting the introspection client secret in the URL. | Leaks RS credentials. | Secret management + separate HTTPS Basic/auth. |
| Logging raw tokens, full `Authentication`, or introspection responses. | Leaks bearer tokens/PII. | Redaction + controlled auditing. |
| Caching active past `exp` or `no-store`. | Expired/revoked tokens remain usable. | TTL, AS cache policy, and revocation budget. |
| Reusing expired cache when AS times out. | Opens a path to replay revoked tokens. | Fail closed. |
| Assuming `cnf.jkt` makes the provider check DPoP automatically. | Bypasses sender binding. | Proof validation at RS/gateway. |
| Custom converter drops authorities/factors. | Broken authorization/MFA. | Test output against the actual version. |
| Copying the 6.5 builder into older Spring Security. | Compile error. | Check API/version compatibility. |
| Using the Servlet provider in WebFlux. | Wrong reactive model. | Use reactive introspector/config. |
| Running only unit tests and claiming the API is secure. | Misses HTTP, proxy, cache, and ownership bugs. | Integration/end-to-end + fault injection. |

## 22. Implementation checklist and key takeaways

1. **Choose the right stack**: Servlet uses `OpaqueTokenAuthenticationProvider` and `OpaqueTokenIntrospector`; WebFlux uses reactive APIs.
2. **Keep versions compatible** via the Spring Boot BOM; introspector builder 6.5+, converter extension since 5.8.
3. **Configure `.oauth2ResourceServer(...opaqueToken(...))`** instead of unnecessary custom filters.
4. **Use an HTTPS introspection endpoint**, dedicated RS credentials, and never hardcode secrets.
5. **Know the flow**: Filter → AuthenticationManager → Provider → Introspector → Authentication → SecurityContext.
6. **Never treat `active:true` as sufficient**: verify exact audience, tenant, scope, expiration, revocation, and business permissions.
7. **Understand `scope` → `SCOPE_...` mapping**, avoiding substring checks.
8. **Use an introspector decorator for mandatory validation**, rather than stuffing every policy into the converter.
9. **Custom converters must preserve trust boundaries and factors**, never fabricating admin privileges or dropping required metadata.
10. **Bound timeouts and AS load**; AS errors must never fabricate an authenticated principal.
11. **If caching**, honor `no-store`, finite TTL, `exp`, and the revocation SLA.
12. **If using DPoP/mTLS**, the RS must verify the proof/certificate; the opaque Bearer provider does not replace sender-binding validation.
13. **Protect raw tokens and metadata** from logs, URLs, analytics, and debug dumps.
14. **Test unit/provider, HTTP filters, AS integration, and outages**, including audience, scope, expired/revoked, and ownership.

**Core takeaway:** `OpaqueTokenAuthenticationProvider` is the **authentication provider on the Spring Security Servlet Resource Server side**, not an Authorization Server and not a JWT decoder. It **delegates to `OpaqueTokenIntrospector`** to verify opaque bearer tokens against AS state and turns the result into a Spring Security `Authentication`. A secure API also requires purposefully designed and tested **scope, audience, object authorization, expiration/revocation, caching, privacy, sender binding, and fail-closed behavior** rules.

### Standards and API references

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenAuthenticationProvider](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — OpaqueTokenAuthenticationConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html)
- [Spring Security — Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
- [Spring Security — OAuth2 Servlet Migration](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
