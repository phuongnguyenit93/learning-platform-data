# AuthenticationManager

In the **Spring Security** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **AuthenticationManager** lesson explains Spring Security's central authentication coordinator and how to use it to protect a **Resource Server (RS)** that receives **opaque access tokens** in OAuth 2.0. The goal is to clearly understand **which class receives the bearer credential, which class calls the Authorization Server (AS) to introspect, which class builds the principal, and which class decides authorization**, as well as how to customize, test, and handle errors safely.

Module context: an opaque access token is not a JWT that the RS can decode or verify the signature of by default. The AS holds token state and manages **scope, audience, expiry, revocation, and client/grant state**; the RS typically verifies via **RFC 7662 Token Introspection**, may cache metadata within permitted bounds, and must handle AS errors **without failing open**.

**Version note:** the Java examples here use the **`SecurityFilterChain` bean configuration style and Servlet DSL common in Spring Security 6.x**. Class/API names, the presence of introspector implementations, and the DSL may change across Spring Security/Spring Boot versions; consult the Javadoc of your **actual project version** before using in production. This lesson does not assume a specific latest Spring Security version.

**After this lesson, you will be able to:**

1. Accurately define the role of `AuthenticationManager` and distinguish it from the AS, `AuthenticationProvider`, `OpaqueTokenIntrospector`, and `SecurityContext`.
2. Trace a request from `Authorization: Bearer ...` through the filter, manager, provider, and introspection to authorization.
3. Configure a Spring Boot + Spring Security OAuth2 Resource Server using opaque tokens.
4. Explain how `ProviderManager` selects a provider via `supports(...)` and returns an authenticated `Authentication`.
5. Validate issuer, audience, scope, expiry, revocation, and metadata binding without conflating authentication and authorization.
6. Know when a custom `OpaqueTokenIntrospector`, `AuthenticationProvider`, or `AuthenticationManagerResolver` is needed, and the risks of writing them yourself.
7. Distinguish inactive tokens, missing scopes, AS outages, rate limiting, and HTTP 401/403/429/503 responses.
8. Organize unit, integration, MockMvc, and fault-injection tests for the manager/filter/AS.
9. Apply rules for cache TTL, redaction, multi-issuer routing, metrics, and least privilege.

---

## 1. What is AuthenticationManager?

`AuthenticationManager` is Spring Security's **authentication coordination interface**. Its core method has the form:

```java
package org.springframework.security.authentication;

public interface AuthenticationManager {
    Authentication authenticate(Authentication authentication)
        throws AuthenticationException;
}
```

This is a **conceptual API shape**, not a full copy of the framework source.

- **Input:** an `Authentication` object describing an **unproven** credential/principal; for example, a `BearerTokenAuthenticationToken` containing a raw bearer token.
- **Successful output:** an `Authentication` representing the identity, attributes, and authorities proven by a provider.
- **Failure:** throws an `AuthenticationException` or appropriate errors in the authentication path; never returns "authenticated=true" by guesswork.
- **Not its default responsibility:** deciding whether the user is allowed to read `order_id=123`. That is **authorization** at the filter/handler/service/business layer.

### 1.1. Spring AuthenticationManager is not an OAuth Authorization Server

Both components contain the word "Authentication", but they sit on two different trust boundaries:

| Component | Where it runs | Job |
| --- | --- | --- |
| **Spring `AuthenticationManager`** | Inside the RS application or a Spring app needing authentication | Coordinates credential verification for the **incoming request** |
| **OAuth Authorization Server** | Separate AS or co-deployed depending on architecture | Issues tokens, manages grant/client/token state, serves introspection/revocation |
| **`AuthenticationProvider`** | Inside Spring Security | Executes one authentication method for a specific `Authentication` type |
| **`OpaqueTokenIntrospector`** | RS-side adapter | Queries the AS about an opaque token and converts metadata to `OAuth2AuthenticatedPrincipal` |
| **`AuthorizationManager` / request authorization** | RS/Spring Security | Evaluates authority/scope/role/policy for a route or method |
| **Business object authorization** | Service/handler/domain | Checks whether the principal has permission on a specific resource/tenant |

**Do not send a raw token directly to an AS "AuthenticationManager" API over the network.** `AuthenticationManager` is an internal Spring application Java interface; the HTTP introspection endpoint is the AS–RS interface.

## 2. Opaque token verification request architecture

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| F["BearerTokenAuthenticationFilter"]
    F --> RES["BearerTokenResolver"]
    RES --> TOK["BearerTokenAuthenticationToken - chưa xác thực"]
    TOK --> AM["AuthenticationManager / ProviderManager"]
    AM --> OP["OpaqueTokenAuthenticationProvider"]
    OP --> OTI["OpaqueTokenIntrospector"]
    OTI -->|"POST token=T + caller auth"| AS["Authorization Server / RFC 7662"]
    AS --> STORE[("Token / Grant State")]
    STORE --> AS
    AS -->|"active, scope, aud, exp, cnf..."| OTI
    OTI --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> OP
    OP --> AUTH["BearerTokenAuthentication - đã xác thực"]
    AUTH --> CTX["SecurityContext"]
    CTX --> AZ["Request / Method Authorization"]
    AZ --> OBJ["Business Object / Tenant Authorization"]
    OBJ --> API["API Handler"]
```

Main sequence:

1. The client sends the access token as a bearer credential to the RS.
2. `BearerTokenAuthenticationFilter` extracts the token via a `BearerTokenResolver`.
3. The filter creates an **unauthenticated** `BearerTokenAuthenticationToken` and calls `AuthenticationManager`.
4. `ProviderManager` selects a provider that supports that token type.
5. `OpaqueTokenAuthenticationProvider` uses `OpaqueTokenIntrospector` to query the AS per RFC 7662.
6. When introspection and required checks succeed, the provider creates an authenticated `Authentication`.
7. Spring places the result into the request's `SecurityContext` and moves to the **authorization** step.
8. If it fails, the filter/entry point handles the error; the business handler is **not executed** for a protected route.

**This path does not include the RS decoding an opaque token itself like a JWT.** If a project chooses a JWT resource server, the provider and verification mechanism differ.

## 3. Classes to remember

| Class / interface | Primary role | What not to misunderstand |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Extracts the Bearer credential at the HTTP layer and calls the manager | Does not decide scopes itself |
| `BearerTokenResolver` | Extracts the token from the request per rules | Does not prove the token is active |
| `BearerTokenAuthenticationToken` | Unauthenticated `Authentication` wrapper holding the bearer token | Not proof of identity |
| `AuthenticationManager` | Coordinates authentication | Not an HTTP introspection endpoint |
| `ProviderManager` | Manager implementation that delegates to providers | Does not know OAuth token state on its own |
| `AuthenticationProvider` | Verifies one credential type | Should not loosen permissions itself |
| `OpaqueTokenAuthenticationProvider` | Provider for opaque bearer tokens | Needs a trusted introspector |
| `OpaqueTokenIntrospector` | Returns a principal based on AS/token state | Does not protect every object by default |
| `OAuth2AuthenticatedPrincipal` | Holds attributes/authorities of a verified token | May contain PII; do not log carelessly |
| `BearerTokenAuthentication` | Successful authentication for a bearer token | Does not automatically grant access to every API |
| `SecurityContextHolder` | Accesses `SecurityContext` in the appropriate thread/context | Not a global immutable session store |
| `AuthenticationEntryPoint` | Commences the response when unauthenticated | Does not replace scope authorization |
| `AccessDeniedHandler` | Responds when authenticated but lacking permission | Does not replace introspection |
| `AuthenticationManagerResolver` | Selects a manager based on request context | Must not trust an unverified issuer/client header |

In the Spring ecosystem there are both **Servlet (Spring MVC)** and **Reactive (WebFlux)** stacks. This lesson uses **Servlet**. WebFlux has `ReactiveAuthenticationManager` and corresponding filters; **do not mix code from the two stacks**.

## 4. Distinguishing Authentication and Authorization

A request can **authenticate successfully** yet be **unauthorized**.

For example, AS introspection returns:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

`AuthenticationManager` can create a principal for the valid token, but a `POST /api/orders` request requiring `orders:write` will be blocked at the authorization layer.

| Question | Where it is resolved |
| --- | --- |
| "Was a token received?" | `BearerTokenResolver` / filter |
| "Did the AS verify the token is still active?" | `OpaqueTokenIntrospector` |
| "Do issuer/audience/token profile match the contract?" | Validation layer owned by AS/RS per design |
| "Who is calling?" | Authenticated principal/claims of the token |
| "Does it have `SCOPE_orders:write`?" | Request/method authorization |
| "Is it allowed to modify another tenant's order?" | Object-level/tenant authorization in the application |
| "What if the AS times out?" | Exception handling/fail-closed |
| "How long can token state be cached?" | Introspector/cache policy, `exp`, and revocation |

**Avoid the bug "`isAuthenticated()==true` so skip the ownership check"**. Authentication is a necessary condition, not unlimited permission.

## 5. Minimal Spring Boot Resource Server configuration with opaque tokens

### 5.1. Dependencies

A Spring Boot project uses the security and OAuth2 resource server starters:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

`spring-boot-starter-oauth2-resource-server` typically pulls in the needed Spring Security OAuth2 components according to Boot's dependency management. **Do not manually mix different `spring-security-*` versions** without checking the project's compatibility matrix.

### 5.2. Externalized properties configuration

Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: "REPLACE_WITH_SECRET_FROM_MANAGER"
```

Secret values are **placeholders**. Production should obtain them from a secret manager/environment injection with proper access controls; never commit real secrets to the repository.

Here:

- `introspection-uri` is a **trusted AS endpoint**, never chosen by the token/client request.
- `client-id` and `client-secret` are the **RS's credentials when calling introspection**, not those of the OAuth client sending the access token.
- TLS must be validated properly; never disable certificate checking just to "fix" AS connectivity.
- The AS must **authorize the RS caller** to introspect the appropriate tokens/resources, not merely recognize the client ID.

### 5.3. SecurityFilterChain

Servlet DSL example in Spring Security 6.x style:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(org.springframework.security.config.Customizer.withDefaults()))
            .build();
    }
}
```

This is an **illustrative configuration**: it requires the service to provide an `OpaqueTokenIntrospector` from valid Boot properties or a dedicated bean. A real project must verify other `SecurityFilterChain` beans to protect routes outside `/api/**`; `securityMatcher` does not automatically lock down the entire application.

**CSRF:** the example does not disable CSRF by default. For stateless APIs that only accept a bearer header and do not authenticate via browser cookies, many applications choose a specific CSRF configuration for those routes. If browser sessions/cookies exist, **do not copy `csrf.disable()` arbitrarily**.

### 5.4. Preliminary check

A valid request looks like:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

The RS will introspect the token via the AS or configured adapter. The client does not need to send a JWT/JWKS; an opaque token **does not expose claims on its own**.

## 6. Where does Spring build AuthenticationManager?

Spring Security supports an `AuthenticationManager` that can be created/scoped at the `HttpSecurity`/filter chain level. In standard resource server configuration, the framework can automatically register the provider that verifies bearer tokens depending on the DSL.

**You do not necessarily need to declare a global `AuthenticationManager` bean** just to enable opaque token authentication. When using `oauth2ResourceServer(...opaqueToken(...))`, Spring Security already has the mechanism to wire the appropriate filter, manager, and provider.

When learning or implementing customizations, understanding an explicit manager helps verify the architecture:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Bean
AuthenticationManager explicitOpaqueManager(
        OpaqueTokenIntrospector introspector) {
    OpaqueTokenAuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);
    return new ProviderManager(provider);
}
```

This snippet **only creates a manager**. You must configure the filter chain to use it in a real architecture, or write tests directly. Declaring a global bean **does not automatically prove** that every `SecurityFilterChain` is using that exact bean. In many applications, **prefer the standard resource server DSL** and a custom `OpaqueTokenIntrospector` rather than assembling the whole chain yourself.

## 7. ProviderManager and the AuthenticationProvider selection mechanism

`ProviderManager` is the standard implementation of `AuthenticationManager`. It holds a list of `AuthenticationProvider` instances and tries those that support the incoming `Authentication` type.

```mermaid
flowchart TD
    A["AuthenticationManager.authenticate(x)"] --> P["ProviderManager"]
    P --> CHECK{"Provider.supports(x.getClass())?"}
    CHECK -->|Không| NEXT["Xét provider tiếp theo"]
    CHECK -->|Có| RUN["Provider.authenticate(x)"]
    RUN --> OUT{"Kết quả"}
    OUT -->|Authenticated result| GOOD["Trả Authentication đã xác thực"]
    OUT -->|null / không xử lý| NEXT
    OUT -->|AuthenticationException| ERR["Theo quy tắc exception của ProviderManager"]
    NEXT --> END{"Còn provider?"}
    END -->|Có| CHECK
    END -->|Không| FAIL["Không xác thực thành công"]
```

The diagram illustrates the **supports/delegation** principle. `ProviderManager`'s exact rules for exceptions and parent managers have their own precedence; do not assume "any failing provider always stops immediately" or "always tries all of them and returns the last result" for every exception.

### 7.1. A manager can hold multiple providers

For example, an application has:

- A provider for `UsernamePasswordAuthenticationToken` in an interactive user flow.
- A provider for opaque bearer tokens on APIs.
- Another provider for an internal authentication mechanism.

However, **letting multiple providers run on the same unverified bearer token can create a dangerous fallback path**. Do not put a custom provider that returns `authenticated=true` for any value when introspection fails.

### 7.2. `supports(...)` does not mean the token is active

`supports(BearerTokenAuthenticationToken.class) == true` only means the provider **knows how to handle this object type**. It has **not verified the raw token**. Only the result of `authenticate` can prove identity.

### 7.3. A parent manager does not guarantee safety on its own

`ProviderManager` can reference a parent `AuthenticationManager` in some configurations. The parent manager must share the **same trust-boundary policy**; do not use a parent fallback that returns success for an arbitrary bearer token when the AS fails.

## 8. What does OpaqueTokenAuthenticationProvider do?

In the resource server opaque-token flow, `OpaqueTokenAuthenticationProvider` acts as the **AuthenticationProvider** for bearer tokens, typically:

1. Receives an unauthenticated `BearerTokenAuthenticationToken`.
2. Extracts the raw token to pass to `OpaqueTokenIntrospector`.
3. Receives `OAuth2AuthenticatedPrincipal` containing verified attributes and authorities.
4. Creates an authenticated representation, typically `BearerTokenAuthentication`.
5. Lets the filter/framework store it in SecurityContext and proceed to authorization.

**Do not invoke the provider directly inside a controller** to fabricate another authentication session. If you need custom metadata checks, it is usually better to wrap the introspector or configure validation/authorities via the appropriate extension point.

### 8.1. Inactive token

Per RFC 7662, the AS can return:

```json
{
  "active": false
}
```

This concludes that the **token is inactive**. The provider/introspector must reject authentication. Never build a default principal and let the request into the handler.

### 8.2. Introspection service errors

When the AS times out or returns HTTP 5xx, **there is no proof the token is active**. This is not necessarily an authoritative "invalid token". The application must ensure fail-closed behavior and distinguish **service unavailable** from genuinely invalid credentials in its telemetry/response contract.

**The exact HTTP status code on AS failure cannot be inferred from `AuthenticationManager` alone.** Default framework/extension handlers may map exceptions differently; if you want `503` instead of `401` when the AS is unreachable, you must design and test dedicated exception translation.

## 9. OpaqueTokenIntrospector is the boundary to the Authorization Server

The core interface has the form:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is a simplified interface for explanation purposes. A real implementation must:

- Call the **exact trusted AS introspection endpoint**.
- Authenticate the RS caller and protect the request over TLS.
- Send the token as form-urlencoded per RFC 7662.
- Check the response `active` result and required structure.
- Convert metadata into an `OAuth2AuthenticatedPrincipal` or signal an authentication error.
- Distinguish an inactive token from transport/protocol errors for appropriate operational handling.
- Avoid storing/logging raw tokens, secrets, and sensitive full responses.

### 9.1. Example HTTP request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

`token_type_hint` is a **hint** about token type, not proof that the access token is valid or that the caller is authorized. Never let an external client's HTTP request choose `introspectionUri`.

### 9.2. Minimal active response per contract

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "inventory-worker-prod",
  "exp": 1893456900
}
```

**RFC 7662 only requires `active`**; `iss`, `aud`, `scope`, `exp`, and other fields are optional per the standard. If the RS needs them for permission checks, the **AS–RS contract must guarantee equivalent evidence**. Not every AS returns the same schema.

## 10. Path of BearerTokenAuthenticationToken

`BearerTokenAuthenticationFilter` extracts the credential from the request via `BearerTokenResolver`, then creates:

```text
new BearerTokenAuthenticationToken(rawAccessToken)
```

This is an **unauthenticated request token** in the `Authentication` model, not an AS result.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant AM as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as Authorization Layer

    C->>F: GET /api/orders + Bearer T
    F->>AM: authenticate(BearerTokenAuthenticationToken(T))
    AM->>P: authenticate(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect + RS caller credential
    AS-->>I: active, scope, aud, exp...
    I-->>P: OAuth2AuthenticatedPrincipal
    P-->>AM: BearerTokenAuthentication
    AM-->>F: Authentication đã xác thực
    F->>F: Ghi SecurityContext trong request
    F->>AZ: Tiếp tục authorization
    AZ-->>C: 200 hoặc 403 theo quyền
```

If the token is not verified, the flow **does not** reach the business handler. If the token can be authenticated but lacks scope, authorization handles **403** per resource server conventions.

## 11. What do SecurityContext and the principal actually hold?

After successful authentication, application code can access `Authentication`:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    String principalName = authentication.getName();
    // Chỉ dùng dữ liệu cần thiết; không log raw Authentication.
}
```

**Note:** APIs can use multiple principal models; do not cast every `Authentication` to `UsernamePasswordAuthenticationToken` or `JwtAuthenticationToken`. In an opaque resource server flow it is typically `BearerTokenAuthentication`.

An illustrative controller:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeController {

    @GetMapping("/api/me")
    String me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
        // Chỉ hiển thị giá trị cần thiết cho API demo.
        return p == null ? "unknown" : p.getName();
    }
}
```

**This is not a production profile API.** If `getName()` is a correlated identifier/PII, do not echo it directly in public responses. Use a resource-specific subject/DTO and dedicated data policies.

### 11.1. Do not treat attributes as all safe to disclose

The principal may contain `sub`, `client_id`, `scope`, `aud`, `exp`, or `cnf`. Many fields are security metadata/PII. **Do not serialize the entire `Authentication` or `principal.getAttributes()` into logs/API responses.**

## 12. How are authorities mapped from scopes?

In common resource server configurations, scopes from the introspection response are mapped to `GrantedAuthority` instances prefixed with **`SCOPE_`**.

For example:

```text
Introspection scope: "orders:read orders:write"

Spring GrantedAuthority:
    SCOPE_orders:read
    SCOPE_orders:write
```

In the DSL:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .requestMatchers(HttpMethod.POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders:write")
    .anyRequest().authenticated())
```

### 12.1. Scope is not synonymous with role

- `hasAuthority("SCOPE_orders:read")` checks the **exact authority string**.
- `hasRole("ADMIN")` under Spring's role prefix rule typically relates to `ROLE_ADMIN`.
- A client with scope `orders:read` **does not automatically have the ADMIN role**.
- Do not automatically map every `scope=admin` to `ROLE_ADMIN` without an authorization policy reviewed against your threat model.

### 12.2. Custom authority mapping is a risk point

An AS may supply permissions as `permissions` or a custom profile, but custom mapping must ensure:

- Only map metadata verified by the AS.
- Do not trust `X-Roles` or self-asserted client request headers.
- Do not synthesize authorities outside granted scopes/audiences.
- Do not equate "has key `admin`" with a properly typed/sourced value.
- Unit tests include negative cases for similar-looking scopes and mistyped data.

**Scope strings should be parsed into distinct tokens**, rather than using `contains("read")`, which easily confuses `reports:reader` with `reports:read`.

## 13. Where to check issuer, audience, and expiration?

A common mistake is configuring the right introspection URL while believing **any `active:true` response is sufficient for every RS**.

### 13.1. Issuer

- The RS must trust only the **configured AS/issuer**.
- Do not choose the introspection endpoint from the raw token, an unverified field, or a client-sent header.
- RFC 7662 defines `iss` as **optional**; if the AS does not return `iss`, trust must be established via a trusted endpoint/caller contract and other evidence.
- If the contract **requires `iss`**, a missing or mismatched expected issuer must be rejected.

### 13.2. Audience

- An active token **is not necessarily issued for the Orders API**.
- If the AS provides `aud`, the RS must check the expected audience.
- If the AS uses resource-scoped introspection authorization without returning `aud`, there must be a **proven** equivalent contract, not inferred from `active:true`.
- Cross-audience token substitution is a privilege escalation risk.

### 13.3. Expiry

- Under RFC 7662 `exp` may be optional, though the AS must still evaluate state.
- If the RS needs `exp` to cap caching, the contract should return a timestamp with the right type/unit.
- Do not confuse **Unix seconds** with milliseconds.
- Do not retain a positive cache past `exp` or the permitted TTL.

### 13.4. Revocation

- A token can be revoked **before `exp`**.
- The AS is the authoritative source of state; if caching at the RS, revocation lag must be evaluated/bounded.
- Never "fix" an outage by using an expired `active:true` cache entry.

## 14. Example custom OpaqueTokenIntrospector blocking wrong audience

If the AS contract returns `aud`, you can wrap the introspector to ensure the token is meant for the right RS **before the provider creates a successful Authentication**.

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Object audiences = principal.getAttribute("aud");
        if (!containsAudience(audiences, this.expectedAudience)) {
            // Không tiết lộ aud thực hoặc token vào lỗi.
            throw new BadOpaqueTokenException("Token not valid for this resource");
        }
        return principal;
    }

    private static boolean containsAudience(
            Object audiences, String expected) {
        if (audiences instanceof String s) {
            return expected.equals(s);
        }
        if (audiences instanceof Collection<?> items) {
            return items.contains(expected);
        }
        return false;
    }
}
```

This example targets **Java with `instanceof` pattern matching** (such as Java 17). It does not additionally verify `iss` or the token profile; trusted issuer, policies, and dedicated tests must be configured.

### 14.1. Wiring the introspector into the resource server DSL

Assuming a **delegate introspector** has already been built from the trusted AS endpoint and credentials:

```java
@Bean
SecurityFilterChain ordersSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector delegateIntrospector) throws Exception {

    OpaqueTokenIntrospector scoped =
        new AudienceCheckingOpaqueTokenIntrospector(
            delegateIntrospector, "orders-api");

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(scoped)))
        .build();
}
```

**Wiring note:** the example assumes the `delegateIntrospector` bean is already configured without bean cycles; defining a custom `OpaqueTokenIntrospector` bean can alter Spring Boot's auto-configuration behavior. Do not declare duplicate beans of the same type and expect injection to guess which one is the delegate.

In production it is usually best to create a single bean/config clearly expressing **introspection transport + credentials + business validation wrapper**, and reference that bean in the filter chain.

### 14.2. Limitations of the custom wrapper

- Do not alter the `active` result yourself.
- Must not modify `aud` to make it "match" the current RS.
- Do not include the raw token in exception messages/logs.
- Do not treat a token lacking `aud` as valid by default.
- Do not take the expected audience from a self-asserted client header.
- With multiple issuers/tenants, trusted issuer/tenant mapping must also be checked.
- With sender-constrained tokens, `cnf` and the **current request's proof** must be verified at the appropriate layer.

## 15. Should you create a custom AuthenticationManager to add business checks?

Usually **no**. Before writing a custom manager, distinguish the needs:

| Need | Usually appropriate extension point |
| --- | --- |
| Change introspection endpoint, credentials, HTTP transport | Introspector/HTTP client configuration |
| Validate `aud`, `iss`, token profile metadata | `OpaqueTokenIntrospector` wrapper or contract-backed validation adapter |
| Customize authority mapping | Introspector/principal authority mapping |
| Choose AS/tenant by verified route | `AuthenticationManagerResolver` or separate security chains |
| Change how Bearer header is extracted | `BearerTokenResolver` per policy |
| Check endpoint scope | `authorizeHttpRequests` / method security |
| Check ownership of `order_id` | Domain/service authorization |
| Safe authentication success/failure logging | Filter events/handlers/metrics |
| Cache `active` | Introspection cache adapter with TTL/revocation policy |
| App uses both JWT and opaque tokens | Route-bound chains or resolver with strict rules; never guess type from an untrusted string |

**Start from the smallest extension point** to reduce the chance of introducing vulnerabilities in the authentication core.

### 15.1. When does a custom AuthenticationProvider make sense?

A dedicated provider may be needed when the system accepts a **custom credential type** with no standard provider, or for a specialized integration that cannot be wrapped in an introspector. In that case:

- `supports(...)` must be exact.
- Never return an authenticated principal when verification is unavailable.
- Distinguish auth failures from service outages.
- Do not loosen permissions or read self-asserted headers as trusted identity.
- Include tests for concurrency, validation, error handling, and fallback chains.
- Do not construct `BearerTokenAuthentication` via an arbitrary constructor and set authenticated=true without proof.

For standard RFC 7662 opaque tokens, **a full custom provider is usually not the first choice**.

## 16. When multiple AuthenticationProviders coexist

An application may have APIs accepting OAuth bearer tokens, interactive login (cookie/session), and internal machine auth.

### Common pitfalls

- An `/api/**` endpoint accidentally allows session auth even though policy requires a bearer token.
- A custom provider supports all `Authentication` types and returns a "guest" principal.
- A parent manager authenticates with a weaker mechanism on a sensitive route.
- A global `AuthenticationManager` bean gets replaced by an unintended configuration.
- Another filter chain intercepts the request before the intended chain and skips opaque token validation.

### Mitigations

1. Define **clear filter chains and `securityMatcher` rules**.
2. For protected APIs, require the exact **authentication mechanism** per contract.
3. Order chains (if multiple) using verifiable configuration.
4. Use minimal providers per chain when appropriate.
5. Do not rely on bean names to guess which manager a route uses.
6. Write integration tests for every route, not just provider unit tests.

## 17. AuthenticationManagerResolver for multi-API/multi-issuer setups

`AuthenticationManagerResolver<HttpServletRequest>` allows selecting a manager based on **request context**. It is useful when:

- A gateway/RS protects multiple API audiences.
- Each path/vhost uses an independent AS/issuer.
- There are different token profiles, e.g., one route requires mTLS-bound tokens.
- Tenant trust boundaries need isolation.

However, the resolver is a **sensitive point**: attackers can control path/Host/headers in some deployments.

### 17.1. Server-controlled route-based routing approach

```text
/api/orders/**  -> Manager A -> AS trusted for orders
/api/billing/** -> Manager B -> AS trusted for billing

Resolver quyết định từ route đã được gateway/RS chấp nhận.
Token từ Billing không tự đổi thành token Orders.
```

Avoid:

```text
issuer = request.header["X-Issuer"]
introspectionUrl = issuer + "/introspect"
return new AuthenticationManager(introspectionUrl)
```

This is an **SSRF + credential/token exfiltration** vulnerability. The request sender must never choose the introspection endpoint.

### 17.2. Resolver pseudocode

```java
// PSEUDOCODE — minh họa ranh giới tin cậy, không phải bản
// cấu hình AuthenticationManagerResolver đã hoàn chỉnh.
AuthenticationManager resolve(HttpServletRequest request) {
    String route = trustedRouteMapping(request);
    return switch (route) {
        case "orders-api" -> ordersManager;
        case "billing-api" -> billingManager;
        default -> rejectUnknownRoute();
    };
}
```

Managers must be pre-built from **trusted configuration**, not created per request from a caller-supplied URL. If the system requires a dynamic resolver, allowlist issuers, verify AS metadata, lock down trust config, and protect resources against tenant confusion.

### 17.3. Tokens do not self-declare a trustworthy issuer

With opaque tokens, the token string does not necessarily have claims to parse. Do not use a prefix/format as proof of which issuer a token belongs to. Even if a token has a technical routing hint, state must still be verified by the authoritative AS and bound to the right audience/client context.

## 18. AuthenticationManager and sender-constrained tokens

Spring resource server handles **Bearer tokens** by default according to the configured mechanism. If the application requires **mTLS certificate-bound** or **DPoP-bound access tokens**, an active token is **not enough**.

### 18.1. mTLS certificate-bound token

The AS may return introspection metadata:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT"
  }
}
```

The RS must compare `cnf.x5t#S256` against the certificate verified from the current request's **TLS client handshake** (or a trusted gateway assertion). Never use a self-asserted `X-Client-Cert`.

### 18.2. DPoP-bound token

The AS may return `cnf.jkt`, and the RS must verify the **DPoP proof JWT**: signature, `htm`, `htu`, `iat`, `jti` replay, `ath`, and nonce when required. These checks are per **RFC 9449**, and do not happen automatically just because Spring `AuthenticationManager` returns success after opaque introspection.

### 18.3. Do not downgrade when metadata is missing

```text
if route_requires_sender_binding:
    require active token + correct binding metadata
    require proof / verified certificate FOR THIS REQUEST
    otherwise reject

# Không viết:
if cnf exists:
    verify_sender_binding()
else:
    allow_as_bearer()
```

**The introspection cache may store `cnf`, but proof/certificate verification must happen on every request.**

## 19. HTTP outcomes: 401, 403, 429, and 503

A request can be rejected at different layers. `AuthenticationManager` does not decide every HTTP status on its own.

| Scenario | Primary layer | Usually appropriate HTTP behavior |
| --- | --- | --- |
| Missing Bearer token on a protected route | Filter/entry point | `401 Unauthorized` with appropriate Bearer challenge |
| Token genuinely inactive/expired/revoked | Introspector/provider/entry point | `401`, possibly `invalid_token` |
| Active token with wrong audience | Token validation policy | Reject; typically `401` when the token is invalid for the RS |
| Active token, right audience, missing scope | Authorization/AccessDeniedHandler | `403 Forbidden`, `insufficient_scope` when appropriate |
| Token with right scope but no object permission | Business authorization | `403` or `404` per data disclosure policy |
| Too many requests/validation budget exceeded | Rate limiter | `429`, optionally `Retry-After` |
| AS introspection HTTP 429 | AS→RS | **No conclusion about token**; RS must not let it through |
| AS introspection timeout/5xx | Introspector→exception handling | Do not grant access; `503` per API contract depending on config |
| Invalid mTLS/DPoP proof | Binding validation layer | Reject per token profile, never enter handler |

Invalid token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Missing scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

### 19.1. Do not confuse AuthenticationException with AccessDeniedException

- **`AuthenticationException`:** a problem authenticating the credential/principal.
- **`AccessDeniedException`:** the principal has been established in the security context, but is **not authorized** to perform the action.
- `ExceptionTranslationFilter` and the entry point/access-denied handler participate in mapping situations to HTTP responses, depending on where the exception occurs in the filter chain and configuration.

Not every exception from the HTTP client calling introspection will necessarily be mapped to **503** by Spring by default. To distinguish an outage from an invalid token, normalize error types and **test the real filter chain**.

## 20. Fail closed when introspection is unavailable

A dangerous anti-pattern:

```java
// SAI: hệ thống không biết token active nhưng vẫn cho qua.
try {
    return introspector.introspect(token);
} catch (RuntimeException ex) {
    return makeFakeAuthenticatedPrincipal();
}
```

This is **fail-open**. When the AS cannot verify the token, the RS does not have sufficient evidence to grant access.

### 20.1. Three outcomes that must be distinguished

| Status | Evidence | Decision |
| --- | --- | --- |
| **Verified active** | AS/unexpired cache proves token is active + right context | Continue checking issuer/audience/scope/binding/object |
| **Verified inactive** | AS confirms token is no longer active | Reject credential |
| **Indeterminate/unavailable** | AS timeout, transport error, invalid response schema, expired cache | **Do not grant access**; report temporary error where appropriate |

Do not cache `503` or HTTP 429 as an authoritative `active:false`. Do not cache an expired `active:true` entry and reuse it when the AS is unreachable.

### 20.2. Organizing error taxonomy

```text
introspection result:
    ACTIVE(principal)
    INACTIVE
    UNAVAILABLE(timeout | http_5xx | throttle | protocol_error)

AuthenticationManager:
    ACTIVE -> Authentication thành công (sau validation)
    INACTIVE -> Authentication failure
    UNAVAILABLE -> Không tạo Authentication thành công

HTTP boundary:
    invalid credential -> 401
    insufficient scope -> 403
    throttling -> 429
    unavailable -> 503 (nếu app đã cấu hình riêng phù hợp)
```

The diagram is an **architectural contract**, not a mandatory default across every Spring version. **Preserve error classification** in exception types/causes and provide an appropriate custom handler; avoid only inspecting `exception.getMessage()`, which is brittle and risks leaking sensitive information.

## 21. Introspection cache and AuthenticationManager

With opaque tokens, each cache miss can trigger a `POST /introspect` to the AS. Caching reduces latency and load, but introduces a **revocation window**.

### 21.1. Where does the cache sit?

You can wrap `OpaqueTokenIntrospector` with a **caching adapter**:

```text
BearerTokenAuthenticationFilter
    -> AuthenticationManager
        -> OpaqueTokenAuthenticationProvider
            -> CachingOpaqueTokenIntrospector
                -> AS-backed OpaqueTokenIntrospector
```

`ProviderManager` itself **is not a token state cache**.

### 21.2. Keys must be properly namespaced

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))
```

- Raw tokens must not serve as human-readable/loggable Redis keys.
- If different AS/RSs have different metadata projections, do not share a full-response cache.
- If audience/policy changes, invalidate or version the namespace.
- Never use a client-supplied issuer/header to select the cache namespace.

### 21.3. TTL is capped by expiry

```text
now = trusted_clock()
remaining = exp - now - safety_margin
ttl = max(0, min(configured_ttl, remaining))
```

If the RFC 7662 response omits `exp`, a TTL per the AS–RS contract is needed; omitting `exp` does not mean the token lives forever.

### 21.4. Revocation and eventual consistency

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant ST as Token Store

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>ST: Check T
    ST-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active trong TTL cho phép
    C->>AS: Revocation request hợp lệ
    AS->>ST: Commit revoked(T)
    ST-->>AS: Commit OK
    AS-->>C: 200 OK
    C->>RS: Gửi lại T
    Note over RS: Cache chưa hết hạn có thể stale
    RS->>AS: Introspect lại sau expiry cache
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**An HTTP 200 revocation response does not prove all RSs immediately stopped accepting the token.** Measure the latency from AS commit to enforcement at the RS, including replica lag and caches.

### 21.5. Negative caching

Very short `active:false` caching can reduce junk-token load, but must never:

- Cache network/`429`/`503` errors as authoritative inactive.
- Retain unbounded entries for random tokens, causing memory DoS.
- Mask read-after-write errors for newly issued tokens.
- Mix issuer/RS/tenant cache keys.

Bound memory/entry count, TTL, and eviction.

## 22. Rate limiting, single-flight, and AS overload

An RS hit by token spraying (every request carries a random token) can trigger thousands of introspection cache misses per second.

### Defense layers

| Location | Measure | Note |
| --- | --- | --- |
| Pre-auth gateway | Pre-auth rate limit, header size bound, source reputation | Do not use an unverified token as quota identity |
| RS before introspection | Validation budget + concurrency cap | Do not allow through when budget is exhausted |
| RS cache | TTL, bounded negative cache, single-flight | Single-flight only collapses requests for the **same token** |
| AS | Introspection caller authentication, per-RS fairness/quota | Prevents one RS from monopolizing capacity |
| HTTP client | Timeout, bounded retry/backoff/jitter, circuit breaker | Avoid retry storms |
| Token store | Proper indexes, connection pool bounds, read consistency | Revoked tokens must not resurrect due to stale replicas |

### 22.1. 429 from AS is not `active:false`

If `OpaqueTokenIntrospector` receives HTTP `429 Too Many Requests`, the system **has not received introspection JSON verifying the token**. Do not turn `429` into inactive to negative-cache it, and do not let the request reach the handler.

### 22.2. Do not retry the token endpoint indefinitely

A `401 invalid_token` due to an inactive token typically requires the client to re-run grant/token acquisition per policy. However, `429/503` is a **backoff** situation, not necessarily a reason to request a new token. Avoid creating loops that amplify AS load.

## 23. Opaque vs. JWT OAuth tokens: how does AuthenticationManager differ?

```mermaid
flowchart LR
    IN["Bearer credential ở Resource Server"] --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> MANAGER["AuthenticationManager"]
    MANAGER --> CHOICE{"AuthenticationProvider đã cấu hình"}
    CHOICE -->|"Opaque token"| OPAQUE["OpaqueTokenAuthenticationProvider"]
    OPAQUE --> INTROSPECT["OpaqueTokenIntrospector -> AS"]
    CHOICE -->|"JWT"| JWT["JwtAuthenticationProvider"]
    JWT --> DECODER["JwtDecoder + trusted keys"]
```

| Factor | Opaque token | JWT token |
| --- | --- | --- |
| How RS obtains metadata | RFC 7662 introspection or trusted state adapter | Reads claims after signature and validation |
| Common provider | `OpaqueTokenAuthenticationProvider` | `JwtAuthenticationProvider` |
| Verification component | `OpaqueTokenIntrospector` | `JwtDecoder` + validators |
| Revocation before expiry | AS state can decide upon re-introspection | Offline JWT needs separate state/denylist mechanisms for early revocation |
| Critical caches | Introspection response/cache TTL | JWKS/key cache; optional denylist state |
| Audience/scope | Still must be checked properly | Still must be checked properly |
| What not to do | Parse an opaque string as a JWT | Trust unsigned/unvalidated JWT claims |

**Spring `AuthenticationManager` is a coordination abstraction, not an automatic token-type converter**. If a route only supports opaque tokens, do not inspect the number of dots in the string and "try JWT first, then fall back to introspection" without designing a fallback trust policy. Doing so can lead to confusion or DoS.

## 24. AuthenticationManager does not replace business authorization

An endpoint that has authenticated a bearer token:

```java
@GetMapping("/api/orders/{orderId}")
OrderDto getOrder(@PathVariable String orderId) {
    // Cần lấy principal đã xác thực và xác minh
    // quyền đọc orderId/tenant trước khi trả DTO.
    return orderService.readAuthorized(orderId);
}
```

If the filter chain only enforces `hasAuthority("SCOPE_orders:read")` and the handler omits the owner/tenant check, user A can read user B's order by changing the path. This is **Broken Object Level Authorization (BOLA/IDOR)**.

Controls:

- Use the subject/client identity from the authenticated principal verified by the AS.
- Bind `tenant_id` from a trusted source, never from arbitrary query parameters/headers.
- Query data scoped by owner/tenant rather than loading an arbitrary row and forgetting to check.
- Test cross-tenant access with an active token and valid scope to verify failure **for the right reason**.
- Never equate "active token" with "ownership of every object".

## 25. Testing AuthenticationManager independently of HTTP filters

In unit tests, you can test `ProviderManager` and `OpaqueTokenAuthenticationProvider` directly. This proves **provider/introspector wiring**, but **does not prove the filter chain/HTTP challenge works**.

### 25.1. Testing the provider with a stub introspector

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class OpaqueAuthenticationManagerTest {

    private final OpaqueTokenIntrospector stub = token -> {
        if (!"synthetic-active-token".equals(token)) {
            throw new BadOpaqueTokenException("Inactive token");
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "test-subject",
            Map.of(
                "sub", "test-subject",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "exp", Instant.now().plusSeconds(300)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    };

    private final AuthenticationManager manager =
        new ProviderManager(new OpaqueTokenAuthenticationProvider(stub));

    @Test
    void authenticatesValidOpaqueToken() {
        Authentication result = manager.authenticate(
            new BearerTokenAuthenticationToken("synthetic-active-token")
        );

        assertNotNull(result);
        assertTrue(result.isAuthenticated());
        assertTrue(result.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsInactiveOpaqueToken() {
        assertThrows(
            org.springframework.security.core.AuthenticationException.class,
            () -> manager.authenticate(
                new BearerTokenAuthenticationToken("synthetic-inactive-token"))
        );
    }
}
```

**Test limitation:** the stub does not call a real AS; and because it returns authorities directly, this test **does not prove the default `scope` mapping of an AS-backed introspector**. Production tests must also check actual introspection response mapping, issuer/audience validation, token expiry, binding, and HTTP errors.

### 25.2. Testing for the right reason

If you want to prove the **audience check**, set `active=true`, valid scope, unexpired token, but `aud=billing-api`, and assert rejection due to audience—not because the stub accidentally threw an inactive error earlier.

If you want to prove **scope authorization**, let authentication succeed without `SCOPE_orders:write`, then test that the filter/method returns `403` and does not invoke the business handler.

## 26. MockMvc: testing the filter chain and HTTP responses

`AuthenticationManager` is only one piece. You must also test:

- Does the resolver extract the Bearer header properly?
- Are the manager/provider/introspector actually invoked?
- Is a missing-token response 401 rather than accidentally entering the handler?
- Does `active:false` return 401?
- Does `active:true` with a missing scope return 403?
- Is a `permitAll` endpoint accidentally misprotected or bypassing everything?
- Does an AS outage prevent the request from being processed by business logic?
- Does another `SecurityFilterChain` intercept the route first?

### 26.1. MockMvc sketch example

```java
// PSEUDOCODE/khung test; cần @SpringBootTest hoặc @WebMvcTest,
// bean/controller, test introspector và mock service phù hợp.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-readonly-token"))
    .andExpect(status().isForbidden());
```

**Avoid testing solely with `@WithMockUser` and concluding the opaque resource server is configured properly**: that annotation can pre-populate SecurityContext and **bypass the actual introspection path**. It is useful for testing authorization in isolation, not sufficient to prove bearer-token authentication.

### 26.2. Mocking introspection properly

- You can use a test HTTP server to return RFC 7662 JSON for different states.
- Verify the AS endpoint receives the RS's appropriate **client authentication**.
- Ensure client secrets are not leaked in logs/test reports.
- Test malformed JSON, HTTP 401/429/503, timeouts, and TLS failures.
- Never use raw production credentials for testing.
- With multiple RSs, test proper **response projection**/audience scoping per caller.

### 26.3. Difference between testing the manager and testing routes

| Test | What it proves | What it does not prove |
| --- | --- | --- |
| Direct `AuthenticationManager` unit test | Provider/introspector coordination by token type | Filter/resolver/HTTP errors |
| Custom introspector unit test | Audience/issuer/scope policy logic | AS TLS and client authentication |
| MVC integration | Filter chain, status codes, method authorization | Network path to AS if AS is mocked |
| Full E2E with test AS | Token issuance, introspection, RS policy | Production proxy/HA if environments differ |
| Chaos/concurrency | AS outage, cache lag, replica races | Threats outside test scope |

## 27. Test matrix for success and failure flows

| # | Condition | Expected result |
| ---: | --- | --- |
| 1 | Active Bearer token, right aud/scope | Manager creates authenticated principal |
| 2 | Missing Authorization header on protected API | 401, handler does not run |
| 3 | Bearer header with empty/malformed token | Not authenticated |
| 4 | Multiple ambiguous Bearer credentials | Rejected per resolver policy |
| 5 | Non-existent random opaque token | 401 invalid token |
| 6 | Introspection JSON `{"active":false}` | 401, no authenticated principal created |
| 7 | Expired token | 401, cache not used past `exp` |
| 8 | Revoked token | Not accepted once AS/RS observes revocation |
| 9 | AS returns HTTP 200 but wrong `active` type | Not allowed through |
| 10 | AS returns HTTP 200 missing `active` | Not allowed through |
| 11 | AS HTTP 401 due to wrong RS caller credentials | Do not grant access, alert config |
| 12 | AS HTTP 429 | Not treated as authoritative inactive token |
| 13 | AS timeout/503 | Do not create Authentication success |
| 14 | Token with `aud=billing-api` sent to Orders | Rejected |
| 15 | Token with wrong issuer per contract | Rejected |
| 16 | Token missing `iss` when policy requires it | Rejected |
| 17 | Token missing `iss` but contract based on trusted endpoint allows it | Considered only per proven trust policy |
| 18 | `scope=orders:read` for GET | Authenticated and authorized (if object policy permits) |
| 19 | `scope=orders:read` for POST requiring write | 403 insufficient scope |
| 20 | `scope=orders:reader` is not read | Not mapped to `SCOPE_orders:read` |
| 21 | Right scope but different tenant's object | 403/404 per domain policy |
| 22 | Self-asserted `client_id` in HTTP header | Does not alter principal |
| 23 | Active Bearer token but route requires mTLS-bound | Rejected due to missing binding |
| 24 | mTLS-bound token for cert A used with cert B | Rejected |
| 25 | DPoP-bound token without proof | Rejected |
| 26 | DPoP proof with `ath` not matching token | Rejected |
| 27 | DPoP proof `jti` replayed across two instances | Replay rejected per policy |
| 28 | Introspection cache hit, invalid sender proof on new request | Rejected |
| 29 | Introspection cache TTL expired, AS outage | Do not use stale active |
| 30 | Negative cache receives HTTP 503 | Do not cache as `active:false` |
| 31 | Cache key lacks issuer/RS policy | Test detects cross-context leak |
| 32 | Client continuously rotates raw tokens | Validation quota/concurrency protects AS |
| 33 | One RS hits a retry storm | Per-RS fair share preserves AS for other RSs |
| 34 | Bearer header enters access log | Secret redaction test must fail if leaked |
| 35 | Introspection body `token=...` enters APM | Secret redaction test must fail |
| 36 | Excess `username/email` in response | AS minimization contract test detects it |
| 37 | Manager has "allow all" fallback provider | Protected route test must detect bypass |
| 38 | Manager bean exists but filter chain does not use it | Integration route test detects it |
| 39 | Client sends `X-Issuer` to pick arbitrary AS | No SSRF/token exfiltration |
| 40 | Spring Boot/Security version changed | Contract and integration tests re-run |
| 41 | Multi-region request hits AS replica lag | Revoked token not resurrected per consistency policy |
| 42 | `SecurityContext` retained from another request | No principal leak across requests |
| 43 | Logger serializes full Authentication | Privacy test detects it |
| 44 | HTTP 401 and 403 swapped in cause | Entry point/access denied handler test |
| 45 | Issuer X, client ID collides with issuer Y | Principal namespaced to right trust context |
| 46 | Newly issued token not yet visible on AS read replica | Do not keep negative cache too long |
| 47 | Token revoked while active cache is still valid | Measure revocation lag against policy |
| 48 | Token binding `cnf` missing when endpoint requires it | Do not downgrade to Bearer |
| 49 | Filter chain wrong order/matcher | Protected route must not become permitAll |
| 50 | Tests use `@WithMockUser` without checking bearer filter | Test coverage flags missing integration |
| 51 | Untrusted authority mapping `ROLE_ADMIN` from scope | Do not escalate roles against policy |
| 52 | Introspection endpoint changes TLS certificate with wrong trust | Never disable peer verification to "fix" it |
| 53 | AS returns huge JSON response | Response size bounds/anti-memory DoS |
| 54 | Unlimited retries when AS unreachable | Bounded retries/backoff/circuit breaker |
| 55 | Many random tokens create unbounded negative-cache | Cache eviction and memory limit operate |
| 56 | Billing token used at Orders with `SCOPE_orders:read` due to mapping bug | Token audience check still blocks |
| 57 | HMAC cache key secret rotated | Read-through/cache policy does not skip validation |
| 58 | Access token has expiry under server clock skew | Boundary/clock policy test |
| 59 | Spring exception message contains raw token | Logging/error response must redact |
| 60 | Wrong `introspectionClientCredentials` config | Fail closed, operations alerted |

### 27.1. Given–When–Then

```gherkin
Feature: Spring Security AuthenticationManager với opaque token

  Scenario: AuthenticationManager xác minh opaque token active
    Given Resource Server dùng OpaqueTokenAuthenticationProvider
    And introspector trả principal và SCOPE_orders:read hợp lệ
    When manager nhận BearerTokenAuthenticationToken của token đó
    Then manager trả Authentication đã xác thực
    And request còn phải qua audience/scope/object policy

  Scenario: Token inactive không tạo SecurityContext có quyền
    Given AS trả introspection JSON {"active":false}
    When client gọi protected Orders API với token đó
    Then Resource Server từ chối request
    And business handler không được chạy

  Scenario: Sai audience bị chặn trước khi cấp quyền
    Given token active có aud=billing-api
    And Orders API yêu cầu aud=orders-api
    When client trình bày token tại Orders API
    Then custom validation phải từ chối
    And không sinh authenticated principal cho Orders

  Scenario: AS mất kết nối không được fail open
    Given RS không có introspection cache còn hạn
    And AS introspection timeout
    When client gửi Bearer token tới protected API
    Then RS không tạo authenticated principal giả
    And RS không thực hiện business operation

  Scenario: Scope thiếu dù token active
    Given token active, aud=orders-api, scope=orders:read
    When client POST /api/orders yêu cầu orders:write
    Then request không được phép
    And response theo contract là 403

  Scenario: Không rò token qua audit
    Given client gửi một opaque token synthetic
    When AuthenticationManager xác thực hoặc từ chối
    Then logs không chứa raw Bearer credential
    And metrics chỉ chứa safe outcome/route dimensions
```

Illustrative scenario, not runnable Gherkin steps without real fixtures, HTTP test server, and assertions.

## 28. Common configuration mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Missing resource-server dependency | DSL/provider unavailable | Use starter compatible with Boot |
| Misplaced `opaquetoken` properties | RS does not call the right AS endpoint | Check active config profile |
| Confusing RS introspection secret with OAuth client secret | AS returns 401 unauthorized caller | Register dedicated credentials for the RS |
| AS accepts only JSON body while RS sends form | HTTP 415/400 | Align on RFC 7662/custom contract |
| Missing `OpaqueTokenIntrospector` when config requires it | Bean/startup error | Check auto-config and custom bean |
| Created another global manager while chain still uses the old one | Unit passes, HTTP route fails | Integration-test the filter chain |
| Not checking `aud` | Token from another API works | Custom validation/AS policy |
| Using `hasRole("orders:read")` | Scope authority does not match | `hasAuthority("SCOPE_orders:read")` |
| Scope parser using `contains` | Similar-looking scope granted by mistake | Tokenize scopes properly |
| Introspection times out when AS is slow | API 401/5xx spikes | Timeouts/AS capacity/circuit breaker |
| Ignoring introspection errors to "stabilize API" | Fail-open privilege bypass | Never grant access without evidence |
| Caching principal without `cnf` | Sender binding downgraded | Cache sufficient metadata/binding checks |
| Disabling TLS validation for testing | Can leak tokens and AS credentials | Use an appropriate test CA |
| Logging full Authentication | Raw token/PII leak | Structured logging allowlist |
| `securityMatcher` configured too narrowly | API routes unprotected | Check every route and chain ordering |
| Using MockUser for all tests | Introspection/provider untested | Add E2E bearer requests |

## 29. Distinguishing data leakage from principal correctness

`OAuth2AuthenticatedPrincipal` is an **internal object** trusted by the RS in the authentication context, yet not every field is safe to:

- Log to console.
- Return via `/api/me`.
- Attach to `MDC`/distributed traces.
- Put into cache keys outside proper control.
- Serialize into business events.
- Use as a Prometheus label.

Good log example:

```json
{
  "event": "oauth.authentication_completed",
  "service": "orders-api",
  "outcome": "active",
  "route_group": "orders-read",
  "duration_ms": 17,
  "request_id": "req-1024"
}
```

Bad example:

```json
{
  "event": "oauth.authentication_failed",
  "authorization": "Bearer <RAW_ACCESS_TOKEN>",
  "introspection_secret": "<SECRET>",
  "principal": {
    "username": "real-user@example.test",
    "scope": "payroll:admin"
  }
}
```

Even an opaque token is a **credential**; it is not "safe to log" merely because humans cannot decode it.

## 30. Checklist for deploying AuthenticationManager safely

### Configuration and trust

- [ ] Use the right Spring Servlet/Reactive stack and version-compatible APIs.
- [ ] Configure the opaque token resource server with the corresponding `SecurityFilterChain`.
- [ ] Introspection URI points to a trusted AS over TLS, never taken from user input.
- [ ] Introspection credentials are dedicated to the RS, least privilege, managed in a secret manager.
- [ ] No "allow all" fallback provider or unauthenticated bypass.
- [ ] Verify chain ordering/filter matchers for every protected route.
- [ ] Custom `AuthenticationManager` or introspector bean is actually used by the filter.

### Validation and authorization

- [ ] Right `BearerTokenResolver` and token parser profile.
- [ ] Introspection concludes `active===true` before building the principal.
- [ ] Issuer/audience/scope/expiry are validated per the AS–RS contract.
- [ ] Missing required metadata → reject, never guess.
- [ ] Revoked/expired token → not allowed through.
- [ ] Authorities from scopes are not mistakenly turned into admin roles.
- [ ] mTLS/DPoP `cnf` and proof are verified per request if required by the route.
- [ ] Resource object/tenant authorization sits after authentication.
- [ ] Never return the raw token or full principal attributes in business responses.

### Resilience and privacy

- [ ] Introspection timeout/429/5xx never creates a fake principal.
- [ ] 401, 403, and 503 are classified properly per contract; do not assume 503 by default if unconfigured.
- [ ] Positive cache TTL is capped by `exp` and revocation policy.
- [ ] Cache keys include trusted issuer/RS/policy, HMAC of raw token, never log the token.
- [ ] Negative cache, request body, and response size have bounds.
- [ ] Rate limit/concurrency/single-flight in place where appropriate.
- [ ] Do not write raw tokens, credentials, or full introspection JSON into logs/APM.
- [ ] Metrics exist for introspection, token failures, authz denials, and revoke lag.

### Tests and rollout

- [ ] Unit tests for manager/provider/introspector and failure cases.
- [ ] Integration tests for filter chain and bearer header.
- [ ] Test AS response `active:false`, wrong aud/scope, expired/revoked tokens.
- [ ] Test outage/timeout/429/503 and cache TTL.
- [ ] Test mTLS/DPoP downgrade if the profile uses sender constraints.
- [ ] Test cross-tenant/object authorization.
- [ ] Test anti-SSRF with multi-AS routing.
- [ ] Canary when changing filter chains, introspector, cache, or Spring Security version.
- [ ] Runbook ready for AS incidents, credential rotation, revoked tokens, and false inactive.

## 31. Self-check questions

1. Is `AuthenticationManager` in Spring an OAuth Authorization Server?
2. How do the input and output of `authenticate(Authentication)` differ?
3. Which filter handles Bearer tokens in Spring Security Servlet resource server?
4. How does `BearerTokenAuthenticationToken` differ from `BearerTokenAuthentication`?
5. What does `ProviderManager` use a provider's `supports(...)` for?
6. Why does `supports(...)==true` not yet mean the token is valid?
7. What does `OpaqueTokenAuthenticationProvider` need `OpaqueTokenIntrospector` for?
8. Which JSON field does RFC 7662 require to always be present?
9. Why is HTTP 200 from introspection insufficient for authentication success?
10. What authority name does `scope=orders:read` usually map to?
11. When should you use `hasAuthority` instead of `hasRole`?
12. Does an `active:true` token still need an audience check at the RS?
13. If the AS does not return `iss`, what trust conditions must hold?
14. Why must the RS not choose the introspection URI from a client-supplied header?
15. When the AS times out and the cache has expired, should you create a "guest" principal to preserve availability?
16. Why is an outage/HTTP 429 different from `{"active":false}`?
17. Does authentication success with a missing scope typically correspond to 401 or 403?
18. Why must the business handler still check owner/tenant after `SCOPE_orders:read` passes?
19. What trust boundary must `AuthenticationManagerResolver` enforce?
20. Does a `SecurityFilterChain` with `securityMatcher("/api/**")` also protect `/admin/**`?
21. Does declaring a custom manager bean guarantee the filter chain is using it?
22. Does `@WithMockUser` prove that the opaque introspection path works?
23. Why must the positive cache be capped by `exp`?
24. When a token is revoked, why might an RS with an active cache still temporarily accept it per policy?
25. Are DPoP proof/mTLS certificate binding automatically verified just because the manager returned success?
26. Is an opaque token safe to log verbatim because it is "unreadable"?
27. When upgrading Spring Security versions, what kinds of tests should be re-run?
28. When is a custom provider more necessary than an `OpaqueTokenIntrospector` wrapper?

## 32. Key takeaways

**`AuthenticationManager` is the authentication coordinator inside Spring Security, not the Authorization Server.** For a resource server receiving **opaque access tokens**, the typical path is:

```text
BearerTokenAuthenticationFilter
    -> BearerTokenAuthenticationToken (chưa xác thực)
    -> AuthenticationManager / ProviderManager
    -> OpaqueTokenAuthenticationProvider
    -> OpaqueTokenIntrospector
    -> Authorization Server (RFC 7662)
    -> OAuth2AuthenticatedPrincipal
    -> BearerTokenAuthentication (đã xác thực)
    -> SecurityContext
    -> Request/method/object authorization
```

**Authentication success does not imply access permission.** The RS must still verify **issuer, audience, scope, expiry, revocation, sender binding if required, and object/tenant policy**. RFC 7662 fields beyond `active` are not guaranteed to be present by default, so the AS–RS contract must be sufficiently strict.

**When introspection cannot verify, never create a successful authentication principal.** HTTP 429/5xx/timeouts differ from an `active:false` token; caching may only be used within TTL and never past `exp`. If you need to distinguish 401/403/503 at the HTTP boundary, you must implement and test that explicitly rather than assuming it is automatic behavior of `AuthenticationManager`.

**Prefer the standard Spring resource-server DSL** and customize at the smallest extension point, especially `OpaqueTokenIntrospector` for metadata validation. Only build custom managers/providers/resolvers when there is a clear requirement and thorough tests covering trust boundaries, route matching, error handling, caching, privacy, and resiliency.

### Standards and reference guides

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring opaque tokens, introspector, and authorities.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, `AuthenticationProvider`, and SecurityContext.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization, authorities, and matchers.
- [Spring Boot Reference — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html): security auto-configuration and properties per Boot version.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, clients, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, 401/403, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, client authentication/authorization, metadata, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting tokens by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, proofs, and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.

*The Spring Security, JUnit, MockMvc, introspection URL, Java code, TTL, and test data examples in this lesson are illustrative for learning architecture. Always verify APIs against your Spring Security/Spring Boot version, validate with a test AS, and conduct professional quality assurance before applying to production.*
