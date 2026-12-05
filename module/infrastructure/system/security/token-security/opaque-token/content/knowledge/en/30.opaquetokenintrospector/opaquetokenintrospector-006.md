# Creating Authentication Objects

In OAuth 2.0, the client calls the **Resource Server (RS)** using an **access token**. With an **opaque token**, the credential string is usually just a random secret and does not contain claims that can be self-verified like a JWT. The RS can call the **Authorization Server (AS)** via **OAuth 2.0 Token Introspection (RFC 7662)** to find out whether the token is `active`, which `aud` it was issued for, what `scope` it has, and when it expires.

When using **Spring Security OAuth2 Resource Server**, the question “**Creating Authentication**” is easily misunderstood: **`OpaqueTokenIntrospector` does not directly return an `Authentication` object**. Its interface has the method **`OAuth2AuthenticatedPrincipal introspect(String token)`**, meaning **checking the token and returning a verified principal**. Then **`OpaqueTokenAuthenticationProvider`** receives the result and uses **`OpaqueTokenAuthenticationConverter`** to create a **`BearerTokenAuthentication`** object (by default). Finally, **`BearerTokenAuthenticationFilter`** places the successful authentication into **`SecurityContextHolder`** so that Spring Security decides authorization.

This is the **“Creating Authentication”** topic belonging to the **OpaqueTokenIntrospector** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The lesson guides the mechanism by which Spring Security creates Authentication from an opaque access token verified by the AS, distinguishes principal/credentials/authorities, explains how to customize mapping at the right layer, read SecurityContext in controllers, protect audience/scope/tenant, handle expiration/revocation/cache, and write tests. The goal is to **understand and control the framework's built-in pipeline**, not to rewrite an OAuth authentication system from scratch.

> **Reference version:** The main examples use **Spring Boot 3.x / Spring Security 6.5** on Servlet/Spring MVC. Spring Security 7.x has detail changes such as supporting **authentication factors** (for example `FACTOR_BEARER`); you need to check the API of the running version when replacing the converter. WebFlux snippets are noted separately because they use a different reactive API. All URIs/credentials/example tokens are illustrative data and must not be used in production.

## 1. Three layers to distinguish: introspection, authentication, and authorization

| Layer | Question | Typical component |
|---|---|---|
| **Introspection/validation** | “Does the trusted AS confirm this token is still valid, and what is its metadata?” | `OpaqueTokenIntrospector` |
| **Authentication creation** | “From the verified token, which caller-identifying object does the framework create?” | `OpaqueTokenAuthenticationProvider`, `OpaqueTokenAuthenticationConverter` |
| **Authorization** | “Does the authenticated caller have permission to access a specific route/resource?” | `authorizeHttpRequests`, `@PreAuthorize`, domain authorization |

**`active:true` does not mean being allowed to do everything.** A still-valid token can still have the wrong audience, lack scopes, belong to the wrong tenant, or lack permission on a business object.

### 1.1. Opaque tokens and JWTs can use the same Authorization model

With JWT, Spring Security can use `JwtDecoder` to verify signature/issuer/claims and then create `JwtAuthenticationToken`. With an opaque token, it usually uses `OpaqueTokenIntrospector`, and then creates `BearerTokenAuthentication`. **Both give Spring an `Authentication`** so that rules like `authenticated()` or `hasAuthority(...)` work, though the trust source and principal type differ.

### 1.2. Do not confuse creating a Java object with successful authentication

Java code can perfectly well do `new UsernamePasswordAuthenticationToken(...)`, `new BearerTokenAuthentication(...)`, or create an `OAuth2AuthenticatedPrincipal`. **Creating an instance does not prove the token is valid**. Only an object that has gone through a trusted verification chain and been accepted by the provider/filter is an Authentication allowed to be used for granting permissions. Do not turn arbitrary client input into an authenticated principal.

## 2. Full flow: from Bearer header to SecurityContext

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager / ProviderManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContextHolder
    participant R as Controller / Service
    C->>F: GET /api/orders/123 + Authorization: Bearer AT1
    F->>F: Extract token, tạo BearerTokenAuthenticationToken (chưa xác thực)
    F->>M: authenticate(unauthenticated token)
    M->>P: Chọn provider phù hợp
    P->>I: introspect("AT1")
    I->>A: RFC 7662 introspection + RS credential
    A-->>I: active=true, scope, aud, sub, exp...
    I-->>P: OAuth2AuthenticatedPrincipal đã xác minh
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>M: Authentication thành công
    M-->>F: Authentication thành công
    F->>S: Lưu Authentication vào SecurityContext
    F->>R: Tiếp tục filter chain/authorization và handler
    R-->>C: Response sau khi kiểm tra quyền
```

**Important security point:** Spring does **not** pass the raw token into the controller and ask the controller to call the AS itself. Verification usually takes place in the **Spring Security filter chain**, before the request enters the controller. If verification fails, the filter does not put a fake Authentication into the SecurityContext.

### 2.1. Failure flow

```mermaid
flowchart TD
    A[Request đến RS] --> B{Có Bearer token hợp lệ về định dạng?}
    B -->|Không| X[Authentication challenge / từ chối]
    B -->|Có| C[BearerTokenAuthenticationToken]
    C --> D[OpaqueTokenAuthenticationProvider]
    D --> E{Introspection có kết quả đáng tin?}
    E -->|Không, timeout/5xx| U[Fail closed: lỗi dependency]
    E -->|Có| F{active=true và policy token đạt?}
    F -->|Không| X
    F -->|Có| G[Authentication thành công]
    G --> H[SecurityContext]
    H --> I{Route/scope/object policy đạt?}
    I -->|Không| Y[403/404 theo policy]
    I -->|Có| Z[Controller/service được chạy]
```

Do not treat an exception from an AS timeout as proof of `active:false`. **Fail closed** means not granting access when verification cannot succeed; the HTTP status may need to be standardized per the API contract (for example 503 for an AS outage) via security-layer failure handling.

## 3. Spring Security data types to know

| Type | Responsibility | Time of existence |
|---|---|---|
| `BearerTokenAuthenticationToken` | Holds the unauthenticated Bearer credential to pass into `AuthenticationManager` | Immediately after the filter extracts the token from the request |
| `OpaqueTokenIntrospector` | Contract that verifies `String token` and returns a verified principal | Inside the provider |
| `OAuth2AuthenticatedPrincipal` | Principal with name, attributes, and authorities accepted by a trusted introspector | After introspection |
| `OpaqueTokenAuthenticationProvider` | Authenticates `BearerTokenAuthenticationToken` using the introspector | Inside the provider chain |
| `OpaqueTokenAuthenticationConverter` | Converts the raw token + verified principal into an `Authentication` | After successful introspection |
| `BearerTokenAuthentication` | Default `Authentication` representing an accepted Bearer AT | After authentication |
| `OAuth2AccessToken` | Represents the credential/token type, issuedAt/expiresAt/scopes | Inside `BearerTokenAuthentication` |
| `SecurityContext` | Stores the Authentication of the request currently being processed | When the filter authenticates successfully |
| `GrantedAuthority` | Mapped permission unit (usually `SCOPE_...`) | In the principal/Authentication |

**Three non-identical data layers:** `OAuth2AuthenticatedPrincipal` contains attributes and authorities, `BearerTokenAuthentication` is the complete authentication object, and `OAuth2AccessToken` is the representation of the access token credential accepted by the framework. **Do not place the raw bearer token into API responses, JSON logging, or audit records just because `Authentication` may reference the token.**

## 4. Contract of `OpaqueTokenIntrospector`

The key interface in the package:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This snippet is a **shortened form illustrating the method signature**. A valid implementation:

1. Receives the raw token only in the trusted zone of the server.
2. Verifies the token with a **trusted** AS/introspection endpoint or token backing store.
3. Reads `active` and metadata according to the contract.
4. **Returns `OAuth2AuthenticatedPrincipal` only when the token is considered valid**.
5. **Throws an appropriate exception when the token is inactive, metadata is invalid, or the AS cannot verify it**; never returns a fake principal.

### 4.1. Returning a principal means verification succeeded

```text
OpaqueTokenIntrospector.introspect("AT1")
    -> OAuth2AuthenticatedPrincipal  : token được chấp nhận
    -> exception                     : token không được chấp nhận
                                        hoặc không thể kiểm tra đáng tin
```

There is no `Optional.empty` or `boolean active` return type in the standard contract. **A custom introspector that returns a principal without verifying `active` is a serious vulnerability.**

### 4.2. Distinguishing `DefaultOAuth2AuthenticatedPrincipal` from `BearerTokenAuthentication`

`DefaultOAuth2AuthenticatedPrincipal` is an implementation that helps create a **principal** with attributes and authorities. It is **not itself equivalent** to the Authentication accepted by the filter. The provider will use this principal to create an Authentication after validation is complete.

## 5. Enabling Resource Server so the framework creates Authentication automatically

With Spring Boot 3.x/Spring MVC, add the dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

### 5.1. Configuring `application.yml`

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: <INJECTED_FROM_SECRET_MANAGER>
```

`client-id/client-secret` here is the **credential of the RS to authenticate with the introspection endpoint**, not the user's token. The placeholder in YAML must be replaced by **runtime secret injection**, never committing a real secret into the repository or enabling actuator/logging that exposes it.

### 5.2. SecurityFilterChain (Servlet)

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
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Note:** The sample above **does not configure CSRF yet** because the policy depends on the threat model. If the application is a pure bearer-only stateless API, you may consider `sessionCreationPolicy(STATELESS)` and disabling CSRF **when you are certain browser cookies/sessions are not used as credentials**. If there is cookie-based authentication or a BFF, keep/design CSRF protection. Health and Actuator routes need their own policy; `denyAll` will block all other routes.

### 5.3. Controller code does not create Authentication

When the client sends `Authorization: Bearer AT1`, `BearerTokenAuthenticationFilter` goes through the provider chain and produces the authenticated object before the controller. The controller does not need to call `new BearerTokenAuthentication(...)` or call `introspect(...)` manually.

## 6. Illustrative token request and introspection response

Client calls:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-demo
```

RS/AS exchange according to RFC 7662, for example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS-CREDENTIAL-ONLY>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-demo&token_type_hint=access_token
```

AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "iat": 1796461200,
  "exp": 1796461800
}
```

The Unix timestamps in the example are **illustrative data** and must not be used to craft real requests. In RFC 7662, `active` is a required field; `scope`, `client_id`, `sub`, `aud`, `iat`, `exp`, etc. are optional metadata according to the standard, so the **AS–RS contract** must guarantee the fields that the API needs.

### 6.1. How are Principal and Authentication formed?

```text
Introspection result:
  active   = true
  sub      = employee-123
  scope    = orders:read orders:write
  aud      = orders-api

OpaqueTokenIntrospector trả OAuth2AuthenticatedPrincipal:
  name        = employee-123 (khi sub có mặt)
  attributes  = dữ liệu introspection theo contract
  authorities = SCOPE_orders:read, SCOPE_orders:write

OpaqueTokenAuthenticationProvider/Converter tạo Authentication:
  type           = BearerTokenAuthentication (mặc định)
  principal      = OAuth2AuthenticatedPrincipal
  credentials    = OAuth2AccessToken đã kiểm chứng
  authorities    = các quyền được map
  authenticated  = true
```

**Authentication may hold the raw token in the credential part** on the server side; do not serialize the entire Authentication into logs or JSON responses.

## 7. Distinguishing `principal`, `credentials`, `authorities`, and `details`

| Property of `Authentication` | In a typical opaque flow | What it must not be used to infer |
|---|---|---|
| `getPrincipal()` | `OAuth2AuthenticatedPrincipal` with name/attributes | “All attributes sent by the client are trustworthy” |
| `getCredentials()` / token accessor | Representation of the verified credential/token, usually `OAuth2AccessToken` | “It is allowed to log the entire token” |
| `getAuthorities()` | `GrantedAuthority` such as `SCOPE_orders:read` | “Scope replaces owner/tenant policy” |
| `isAuthenticated()` | `true` when the provider/filter authenticates successfully | “The access token remains active forever” |
| `getDetails()` | Request context or details attached by the framework/provider | “Details are always safe to output to logs” |
| `getName()` | Usually mapped from `sub` if present | “`sub` is itself an email or a global ID” |

For Spring Security versions with **factor-based authz**, the authority set may contain **`FACTOR_BEARER`** in addition to scope-based authorities. This is a model marker of the framework and **not a scope issued by the AS**. Do not rely on a fixed number of authorities between Spring Security 6.5 and 7.x.

### 7.1. Principal name may not match expectations if the AS omits `sub`

Spring Security documentation describes `Authentication#getName` as mapping to the `sub` claim **if present**. You should not assume every client-credentials token has a `sub` representing a user. For client credentials, the API can use `client_id` and a verified actor/service identity; a clear **principal naming policy** must be defined in the AS–RS contract to avoid assigning a username that could collide across tenants/issuers.

### 7.2. Token type is not a role

`token_type=Bearer` describes how the token is presented. `SCOPE_orders:read` is an authorization authority. `ROLE_ADMIN` has different semantics and should only appear if there is a trusted mapping from the AS/policy, not self-declared by a request header.

## 8. From `scope` to `GrantedAuthority`

For opaque introspection, Spring Security by default reads `scope` from the result verified by the AS and converts each scope into an authority with the prefix **`SCOPE_`**.

Example metadata:

```json
{
  "active": true,
  "sub": "employee-123",
  "scope": "orders:read orders:write",
  "aud": "orders-api"
}
```

Authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

| Token scope issued by AS | Typical Spring authority | Used in policy |
|---|---|---|
| `orders:read` | `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` |
| `orders:write` | `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` |
| `payments:refund` | `SCOPE_payments:refund` | Only when Payments API also matches the audience and policy |

**Do not use `hasRole("orders:read")` without a trusted role mapping**, because `hasRole` usually applies the `ROLE_` prefix. Scopes have no automatic hierarchy: `orders:write` **does not automatically imply** `orders:read`, and `orders:read-all` is not equivalent to `orders:read`.

### 8.1. Scope is usually a space-delimited string

In RFC 6749, scope requests/responses are usually represented by space-delimited tokens; RFC 7662 also uses `scope` accordingly. Spring Security converts the response into scope authorities depending on the implementation. When writing a custom mapper:

- Perform **strict exact match**, not `contains("read")`.
- Do not change case automatically if the AS contract does not allow it.
- Avoid authority name injection from claims outside the contract.
- Do not add scopes not issued by the AS when the token has the wrong audience or the client is not permitted.
- If `scope` is missing and the endpoint requires a scope, the `hasAuthority` requirement must reject it.

### 8.2. Principal authorities and authentication authorities

`OAuth2AuthenticatedPrincipal#getAuthorities()` are the permissions determined by the introspector/mapping; `BearerTokenAuthentication#getAuthorities()` are the permissions evaluated by the authorization framework. In the default flow, they usually correspond, but a **custom `OpaqueTokenAuthenticationConverter` can produce a different set of authorities**. When replacing the converter, you must check **both places** so you do not accidentally escalate privileges or drop an authority used for an authentication factor.

## 9. When is `BearerTokenAuthentication` created?

Spring Security officially describes the pipeline as follows:

1. `BearerTokenAuthenticationFilter` creates a `BearerTokenAuthenticationToken` containing the **unauthenticated** token.
2. `AuthenticationManager` selects `OpaqueTokenAuthenticationProvider`.
3. The provider calls `OpaqueTokenIntrospector.introspect(rawToken)`.
4. If introspection succeeds, the provider uses `OpaqueTokenAuthenticationConverter` to create the authenticated object.
5. The default type is **`BearerTokenAuthentication`**, containing `OAuth2AuthenticatedPrincipal` and `OAuth2AccessToken` credentials.
6. The filter updates `SecurityContextHolder` and proceeds to authorization/handler.

**Two classes both containing “BearerTokenAuthentication” must be distinguished:**

```text
BearerTokenAuthenticationToken
    = yêu cầu xác thực, có raw credential, chưa được tin cậy

BearerTokenAuthentication
    = kết quả xác thực sau introspection và provider conversion
```

Looking only at the class name can make developers think a request carrying a token is already authenticated; in reality, **the provider must verify it**.

### 9.1. `isAuthenticated()` has meaning within the request

For a `BearerTokenAuthentication` created properly in the provider pipeline, `isAuthenticated()` indicates that Spring considers the request authenticated. That **does not guarantee the token will remain active in the future**. For stateless APIs, a new request must go through the corresponding validation/caching policy; do not reuse a long-lived stored Authentication to replace introspection on all subsequent requests.

### 9.2. Credentials must not be carried arbitrarily to other systems

`BearerTokenAuthentication` may hold the raw access token (via `OAuth2AccessToken`). Do not:

- Serialize `Authentication` as an API response body.
- Put `getCredentials()` into application logs/exceptions.
- Forward `Authentication#getToken()` to downstream services with a different audience.
- Store the full `SecurityContext` in Redis/business cache just for convenience.
- Use the raw token as a metric label or queue message.

If you need to call a downstream API on behalf of the caller, design token exchange/delegation for the right audience or use a service credential authorized by the AS; do not grab the raw bearer from SecurityContext and automatically forward it to every service.

## 10. Reading the created Authentication in a controller

After the filter succeeds, the controller can receive `BearerTokenAuthentication` directly:

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WhoAmIController {

    @GetMapping("/api/whoami")
    public Map<String, String> whoAmI(BearerTokenAuthentication authentication) {
        return Map.of(
            "name", authentication.getName(),
            "authenticated", Boolean.toString(authentication.isAuthenticated())
        );
    }
}
```

**Note:** The SecurityFilterChain example in section 5 has `anyRequest().denyAll()` for unregistered routes. To execute `GET /api/whoami`, you must add a policy for this route (for example `requestMatchers(HttpMethod.GET, "/api/whoami").authenticated()`) before the `denyAll` rule.

### 10.1. Using `@AuthenticationPrincipal`

```java
package com.example.orders.api;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrincipalController {

    @GetMapping("/api/principal-name")
    String principalName(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return principal.getName();
    }
}
```

Return only the fields the caller is allowed to know; **do not return `principal.getAttributes()` verbatim**. Introspection metadata may contain `sub`, `client_id`, `scope`, subject/session IDs, or other internal information.

### 10.2. Using `SecurityContextHolder` in synchronous services

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication == null || !authentication.isAuthenticated()) {
    throw new IllegalStateException("AUTHENTICATION_REQUIRED");
}

String callerName = authentication.getName();
```

In a business service, it is usually better to **pass a verified authenticated caller ID/permission context** or use method security, rather than letting every layer arbitrarily read ThreadLocal. If using async tasks, the default `SecurityContextHolder` has thread-bound context; switching threads can lose the context unless an appropriate propagation mechanism is used.

### 10.3. `@PreAuthorize` method checks

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public void assertReadableByAuthenticatedCaller(String orderId) {
        // Vẫn kiểm tra tenant/owner của orderId trong service.
    }
}
```

For the annotation to take effect, you need to enable `@EnableMethodSecurity` and invoke it through the corresponding Spring-managed proxy. **Method security does not replace object-level permission checks on business data**.

## 11. Custom introspector: adding an audience guard in the right place

**Audience (`aud`) indicates which resource the token was issued for.** If Orders RS receives a token with `aud=payments-api`, the token might still be `active:true` and have a scope with a name similar to Orders, yet **must not be allowed for use at Orders**.

Default opaque introspection helps verify the AS and map scopes, but **do not assume it knows the required audience of each API**. You can write a **decorator** for the verified introspector:

```java
package com.example.orders.security;

import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String requiredAudience) {
        this.delegate = delegate;
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // BẮT BUỘC: delegate phải xác minh token với AS tin cậy.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object aud = verified.getAttribute("aud");
        boolean correctAudience =
                requiredAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(requiredAudience));

        if (!correctAudience) {
            // Không đưa token hoặc metadata nhạy cảm vào error message.
            throw new BadOpaqueTokenException("invalid_token");
        }
        return verified;
    }
}
```

**Why must the decorator call the delegate first?** `aud` in the principal is only trustworthy when the metadata comes from a verified AS. You cannot read `aud` from a client-supplied `X-Audience` header and create a principal with authorities.

### 11.1. Configuring the bean using `SpringOpaqueTokenIntrospector`

Spring Boot 3.x/Spring Security 6.5+ example:

```java
package com.example.orders.security;

import org.springframework.boot.autoconfigure.security.oauth2.resource.OAuth2ResourceServerProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueIntrospector(
            OAuth2ResourceServerProperties props) {
        var config = props.getOpaquetoken();

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(config.getIntrospectionUri())
                .clientId(config.getClientId())
                .clientSecret(config.getClientSecret())
                .build();

        return new AudienceCheckingIntrospector(delegate, "orders-api");
    }
}
```

**Version note:** The example structure illustrates how to obtain configuration from **Spring Boot 3.x**, with `OAuth2ResourceServerProperties` in the package `org.springframework.boot.autoconfigure.security.oauth2.resource`. In **Spring Boot 4.x**, the package of the properties class is reorganized; check the actual version. `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` was introduced in **Spring Security 6.5**; in 6.0–6.4, use the API available in that version or Boot auto-configuration.

**Important:** Defining `@Bean OpaqueTokenIntrospector` replaces the default auto-configured introspector that Spring Boot would create. If the custom bean forgets to delegate or creates a dummy principal, the application could accept tokens not issued by the AS. Do not add a second bean of the same type without clearly specifying bean selection.

## 12. Custom authority mapping: still keeping the validated principal

An AS may return scopes with custom names or include business permission claims. If you want to map authorities, you should usually **decorate the `OAuth2AuthenticatedPrincipal` returned by the delegate**, and then let the provider create the default `BearerTokenAuthentication`.

For example, mapping only one legacy scope to a new scope **approved by the RS itself**, while keeping existing authorities:

```java
package com.example.orders.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AuthorityMappingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public AuthorityMappingIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        List<GrantedAuthority> mapped =
            new ArrayList<>(verified.getAuthorities());

        boolean legacyScopePresent = mapped.stream()
            .anyMatch(a -> "SCOPE_order.read".equals(a.getAuthority()));

        if (legacyScopePresent) {
            // Alias đã được tổ chức phê duyệt; KHÔNG suy theo substring.
            mapped.add(new SimpleGrantedAuthority("SCOPE_orders:read"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), verified.getAttributes(), mapped);
    }
}
```

**Security boundary:** This is converting a permission **already issued by the AS** according to a specific mapping, not granting an admin role to anyone who happens to have an arbitrary `role=admin` claim. When changing audience/issuer, an alias on client A must not automatically turn into a permission on resource B. Mappings must be reviewed, tested, and versioned.

### 12.1. Do not overwrite and lose the original authorities

If a mapper creates a new list containing only `ROLE_USER`, it can stop `hasAuthority("SCOPE_orders:read")` from working, or cause the API to rely only on an overly broad role. Keep valid authorities, add whitelisted mappings, and test each endpoint precisely.

### 12.2. Using `OAuth2IntrospectionClaimNames`

Spring Security provides claim name constants such as `OAuth2IntrospectionClaimNames.SCOPE`, `EXP`, or `SUB` to avoid typos. When processing `scope`, understand that the implementation may already have normalized it into a **collection** in the principal; do not assume the value retrieved from `principal.getAttribute("scope")` is always a raw String like in the JSON response.

## 13. Replacing `OpaqueTokenAuthenticationConverter` when truly needed

**`OpaqueTokenAuthenticationConverter`** has the contract:

```java
// Rút gọn để làm rõ chữ ký API Spring Security 5.8+:
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

The converter is called **after the introspector confirms the token**. `introspectedToken` is the raw bearer AT value; `authenticatedPrincipal` is the verified metadata. It can create a custom `Authentication` if the application has a clear reason, but in most cases **only a custom introspector for principal/authority mapping** is enough.

### 13.1. When should you use a converter?

| Need | Which component should be replaced? |
|---|---|
| Add audience, tenant, or required `exp` checks | `OpaqueTokenIntrospector` decorator, before creating Authentication |
| Rename scope aliases / add approved authorities | Introspector decorator or converter depending on policy |
| Want to create a custom `Authentication` subtype with a clear contract | `OpaqueTokenAuthenticationConverter` |
| Only read user ID in a controller | No converter needed; use `BearerTokenAuthentication` / `@AuthenticationPrincipal` |
| Want to cache introspection | Introspector decorator with TTL/revocation policy; **do not use a converter** |
| Want to skip the active check and create a fake principal | **Never** |

### 13.2. Pseudocode for creating Authentication manually

```text
convert(raw_token, verified_principal):
    # Chỉ được gọi bởi provider sau verified introspection.
    require verified_principal is trusted and satisfies metadata contract
    issued_at = parse_trusted_iat(verified_principal)
    expires_at = parse_trusted_exp(verified_principal)
    require expires_at is later than now per policy

    credentials = OAuth2AccessToken(
        TokenType.BEARER,
        raw_token,
        issued_at,
        expires_at,
        approved_scopes
    )
    authorities = map_authorities_from_trusted_metadata()
    preserve_required_framework_authentication_factors()

    return BearerTokenAuthentication(
        verified_principal,
        credentials,
        authorities
    )
```

This is **pseudocode**, not a method you can paste verbatim into Java. With **Spring Security 7.x**, pay special attention to **`FACTOR_BEARER`** and the authentication factors managed by the default framework/provider. A custom converter that drops this marker may affect MFA/factor-based authorization policies. **Do not replace the converter just to change the principal name**; doing so creates unnecessary security responsibility.

### 13.3. Constructing a `BearerTokenAuthentication` in a unit test

To understand the object structure, you can manually construct a **fake authentication for isolated testing** with a **fake test token**, without putting this logic into production request handlers:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

var authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_orders:read"));

var principal = new DefaultOAuth2AuthenticatedPrincipal(
    "employee-123",
    Map.of("sub", "employee-123", "aud", "orders-api"),
    authorities);

var accessToken = new OAuth2AccessToken(
    OAuth2AccessToken.TokenType.BEARER,
    "FAKE_TOKEN_FOR_UNIT_TESTS_ONLY",
    Instant.parse("2030-01-01T00:00:00Z"),
    Instant.parse("2030-01-01T01:00:00Z"));

var authentication =
    new BearerTokenAuthentication(principal, accessToken, authorities);
```

**This is a snippet inside a Java test method (using `var`), not a complete source file.** It **does not perform introspection**, so it **cannot be used as proof of a valid token**. In production, let `OpaqueTokenAuthenticationProvider` create the Authentication after validation.

## 14. `SecurityContext` lifecycle: where is Authentication stored?

In the **Servlet stack**, after the provider authenticates successfully, `BearerTokenAuthenticationFilter` places `Authentication` into `SecurityContext` for the remainder of the request. `SecurityContextHolder` normally uses a mechanism that binds the context to the **current processing thread**, so controllers, method security, and subsequent filters can access the result.

```text
HTTP request 1:
  Bearer AT1
  -> introspection / trusted cache according to configured policy
  -> BearerTokenAuthentication
  -> SecurityContext for request 1
  -> controller / service / response

HTTP request 2:
  Bearer AT1 again
  -> authentication pipeline again or bounded validated-cache policy
  -> new request-scoped SecurityContext
```

### 14.1. A stateless Resource Server does not mean “no SecurityContext”

**Stateless** means the API does not rely on HTTP sessions to maintain login state across requests by design. Spring still needs a **`SecurityContext` for the current request** for method security/authorization to work. Do not infer that `SessionCreationPolicy.STATELESS` eliminates Authentication; it changes the session policy, not disable SecurityContext for the request.

### 14.2. Do not arbitrarily store the entire Authentication in a session/cache

`BearerTokenAuthentication` can contain the raw access token and personal metadata; serializing it into Redis or storing it indefinitely increases the token theft/privacy surface. If you need to hold authentication decisions temporarily, you must design TTL, encryption, audience/issuer binding, and revocation invalidation separately; by default, rely on the current filter chain.

### 14.3. Async, scheduler, and task executor

When handling `@Async`, `CompletableFuture`, or a task executor, work may move to another thread. **The default SecurityContext does not automatically follow every task**. Use `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextRunnable`, or Spring-supported integration **when needed** and evaluate data exposure/lifetime; do not copy the raw Bearer header into a custom ThreadLocal and forget to clear it.

A background job also should not necessarily run using a user's token from a finished request. If a job is long-running, it needs an appropriate identity/delegation and a token with a clearly granted audience, TTL, and permissions.

## 15. Invalid metadata and Authentication must fail

An RFC 7662 response for an opaque token may look like:

```json
{"active": false}
```

**`active:false` must lead to authentication failure**, not creating a principal with empty authorities and treating `isAuthenticated=true`. That is the difference between an “inactive token” and an “active token that lacks scopes”.

### 15.1. States to distinguish

| Input / incident | Meaning | Safe outcome |
|---|---|---|
| Missing Bearer token | No credential for protected route | 401/appropriate challenge |
| Malformed/ambiguous AT format | No valid credential | Reject |
| AS returns `200 {"active":false}` | Token not confirmed active | Authentication failure, usually 401 |
| AS returns `active:true`, insufficient scope | Authentication may succeed, but authorization is insufficient | Usually 403/`insufficient_scope` |
| AS returns `active:true`, wrong audience | Token is not intended for this API | Policy validation rejects, no usable Authentication created |
| AS returns `active:true` but lacks required metadata | Cannot evaluate API policy | Fail closed per contract |
| AS introspection HTTP 401 | Usually RS credential to AS was rejected | Integration error; do not treat user token as revoked |
| AS timeout/HTTP 5xx | No trustworthy fresh result | Valid cached entry if policy permits, otherwise fail closed |
| Malformed introspection JSON | Response cannot be trusted | Do not create Authentication |
| AS returns spoofed data not over TLS or trusted issuer | Trust boundary lost | Do not accept response |

**`active:true` and `exp` are two related metadata layers that do not replace each other.** The AS must compute status based on expiry/revoke/grant policy; if the RS needs `exp` to enforce TTL or cache, this field should be required by contract.

### 15.2. Checking `exp` in a decorator when required by the API

Some AS implementations return only `active` without returning `exp` because `exp` is an optional field in RFC 7662. If Orders RS requires a clear deadline to manage caching, a custom introspector can reject when metadata is insufficient:

```java
import java.time.Clock;
import java.time.Instant;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

static Instant parseInstantClaim(Object value) {
    if (value instanceof Instant instant) {
        return instant;
    }
    if (value instanceof Number number) {
        return Instant.ofEpochSecond(number.longValue());
    }
    return null;
}

// Trong decorator introspect(), CHỈ sau delegate.introspect(token):
OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
Instant expiration = parseInstantClaim(verified.getAttribute("exp"));
if (expiration == null || !expiration.isAfter(Clock.systemUTC().instant())) {
    throw new BadOpaqueTokenException("invalid_token");
}
return verified;
```

This is a **shortened code snippet inside a class**, not a complete Java source file; its purpose is to illustrate the policy. `iat` and `exp` may already have been converted to `Instant` by Spring depending on the implementation. Use an injected clock in unit tests to test time boundaries cleanly; do not convert milliseconds to epoch seconds automatically unless specified by the contract.

### 15.3. Do not invent an expiration time

Wrong:

```text
if principal.exp is missing:
    principal.exp = now + 24h
    authentication = success
```

If the contract lacks expiry, an approved rule on validation/TTL is needed; **the RS has no authority to issue a new lifetime for an AS token**.

## 16. Aud, scope, subject, and tenant: a valid Authentication is not enough

Suppose the AS returns:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

The framework creates an Authentication considered authenticated; the route `GET /api/orders/123` may pass the `SCOPE_orders:read` rule. However, questions remain:

- Is `employee-123` allowed to read order `123`?
- Which tenant does order `123` belong to?
- Does the token represent a user or a service account?
- Is `client_id` on the list of clients allowed to read Orders, if required by policy?
- Was the user/client/grant disabled after the AS evaluated the token?

Do not use `Authentication#getName()` to infer the tenant by default. The same `sub` string can exist across multiple issuers/tenants; determine identity by a trusted **issuer/tenant/sub mapping**. **Object-level authorization must still be enforced by service/domain policy**, alongside scopes.

### 16.1. Protecting against token substitution

If a client presents an AT with `aud=payments-api` to the Orders API and the RS does not check audience, an Authentication could be created from an active token that is **for the wrong resource**. The decorator in section 11 must reject it before the filter places the Authentication into SecurityContext.

### 16.2. ALL-of and ANY-of scopes

For example, an endpoint requiring `orders:read` and `orders:export`:

```text
ALL_OF required = orders:read, orders:export
token granted    = orders:read
result           = DENY
```

Spring Security can use an expression/method policy combining `hasAuthority(...)`:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "hasAuthority('SCOPE_orders:export')"
)
public void exportOrders() {
    // Thực hiện business action sau object/tenant checks.
}
```

Do not mistake `hasAnyAuthority(...)` for ALL-of; it is OR/ANY-of. Scope `orders:read-all` does not automatically include `orders:read` unless explicitly defined by policy.

## 17. Opaque introspection vs. JWT decoder in Authentication creation

| Item | Opaque introspection | JWT validation |
|---|---|---|
| Typical Spring verification tool | `OpaqueTokenIntrospector` | `JwtDecoder` |
| Metadata source | AS response via RFC 7662 or trusted backing store | JWT claims/issuer/keys per profile |
| Provider | `OpaqueTokenAuthenticationProvider` | `JwtAuthenticationProvider` |
| Default Authentication | `BearerTokenAuthentication` | `JwtAuthenticationToken` |
| Default Principal | `OAuth2AuthenticatedPrincipal` | `Jwt` |
| Typical scope authority | `SCOPE_...` | `SCOPE_...` |
| Revocation before `exp` | Can query AS status; cache has latency | Requires extra state/denylist/epoch/short TTL if immediate revocation is needed |
| Exposure risk of leaked token | Bearer AT can be replayed | Bearer JWT can be replayed |
| Does the Authentication object have access to it? | Yes, after validation | Yes, after validation |

**Opaque is not automatically a PoP token**, and JWT is not automatically bearer or sender-constrained in all cases. The token profile, presentation method, and proof of key possession must be agreed upon by AS/RS.

### 17.1. Do not guess token type by dot count

`BearerTokenAuthenticationFilter` receives the Bearer string. If you configure opaque introspection, Spring will send that string to the AS per the contract, **even if the string looks like a JWT**. A system may introspect JWTs to obtain revocation status, but it must not parse claims itself and bypass the AS when introspection times out.

### 17.2. Do not use an ID token as an access token

An OpenID Connect **ID token** serves identity authentication context at the client, not as a general OAuth access credential for the RS. If the RS turns an ID token into a bearer Authentication simply because it sees familiar `sub` and `scope` fields, token confusion can occur. Only accept token types permitted by the AS–RS contract/token typing.

## 18. Revocation and caching: Authentication does not live forever

**Opaque tokens often have an advantage** because the AS can mark a token `REVOKED` and return `active:false` via introspection before `exp`. However, the RS may use a **positive introspection cache** to reduce latency.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, scope, aud
    R->>K: Cache verified principal trong TTL
    Note over A: Security revokes AT1
    C->>R: Bearer AT1 lần nữa
    R->>K: Cache lookup
    K-->>R: Stale active=true nếu còn TTL
    R->>A: Introspect sau TTL/invalidation
    A-->>R: active=false
    R-->>C: Từ chối request
```

### 18.1. What to cache?

You should cache the **token verification result/verified principal metadata** (if policy allows), not cache the `Authentication` object “forever” containing raw credentials and permissions across every context.

| Component | What can be stored? | Limits |
|---|---|---|
| `OpaqueTokenIntrospector` cache wrapper | Active metadata, scope, aud, exp, principal | TTL, revoke invalidation, issuer/resource context |
| Request `SecurityContext` | Authentication of the current request | Not identical to a distributed positive cache |
| RS authorization cache | Short-lived object permissions if needed | Tenant/ACL/grant changes and revocation |
| DPoP replay cache | Used `jti` | Proof time window, atomic replay check |

**Caching introspection does not replace checking the DPoP proof/mTLS certificate on a new request** if the token is sender-constrained.

### 18.2. Bounding the TTL

```text
positive_cache_ttl =
    min(configured_ttl, max(0, token_exp - now))
```

For example, with a 15-second cache policy and 4 seconds remaining on the token: the positive cache **must not exceed 4 seconds**. If `exp` is missing and the RS requires a hard deadline, a fail-closed policy or another trusted deadline source is needed; do not guess from the length of the opaque token.

### 18.3. AS timeout and expired cache

When the AS is unavailable and there is no valid cached entry, `OpaqueTokenIntrospector` cannot confirm a new principal. **Do not return a fake principal** to preserve availability. Return an appropriate service error and observe `AS_UNAVAILABLE`; do not log raw tokens/RS credentials in exceptions.

### 18.4. Cache must separate issuer/resource

If Orders and Payments have different ASes, audiences, or rules, **do not reuse a verified principal entry just because the token string matches**. The cache key should bind the token fingerprint/HMAC, trusted AS/issuer, resource/audience, and policy version when appropriate. Avoid storing the raw bearer token as a key in Redis/logs whenever possible.

## 19. DPoP/mTLS: default Bearer Authentication is not enough

DPoP (RFC 9449) and mTLS certificate-bound access tokens (RFC 8705) can be used with **opaque tokens**. The AS can return confirmation metadata via introspection:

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

**Default opaque `BearerTokenAuthentication` does not prove DPoP key ownership.** With DPoP, the client uses `Authorization: DPoP ...` and a proof header; the RS must verify the signature, thumbprint, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if applicable. Spring Security 7 adds related components/profiles, but you must check the actual version/support; do not use `opaqueToken()` alone to replace full proof validation.

With an mTLS-bound token, the HTTP header may still be `Authorization: Bearer ...`, but the RS/gateway must verify the **client certificate on the TLS connection** and match the `cnf["x5t#S256"]` thumbprint. Only trust the certificate context from an authenticated proxy/gateway; do not trust an `X-Client-Cert` header self-set by an Internet client.

**Do not downgrade a sender-constrained token to plain bearer** when proof/certificate is missing. An `OAuth2AuthenticatedPrincipal` returned from the AS only contains binding metadata; the RS must verify the proof of the **current request**.

## 20. How does Reactive/WebFlux create Authentication?

WebFlux uses a separate reactive chain:

| Spring MVC/Servlet | Spring WebFlux |
|---|---|
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `SecurityContextHolder` thread context | Reactor context / reactive security context |
| `@AuthenticationPrincipal` in MVC | `@AuthenticationPrincipal` in WebFlux handler |

A minimal Reactive implementation looks like:

```java
import java.util.Collection;
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class ReactiveAudienceCheckingIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public ReactiveAudienceCheckingIntrospector(
            ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token).flatMap(principal -> {
            Object aud = principal.getAttribute("aud");
            boolean allowed = "orders-api".equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains("orders-api"));
            return allowed ? Mono.just(principal)
                : Mono.error(new BadOpaqueTokenException("invalid_token"));
        });
    }
}
```

**This is a sample implementation of a reactive decorator**, without a bean configuring `delegate` from the AS; you must provide `SpringReactiveOpaqueTokenIntrospector` or a trusted implementation for the version in use. In WebFlux, **do not block the event loop with synchronous HTTP introspection** or use Servlet `SecurityContextHolder` as the primary context propagation mechanism.

### 20.1. Configuring the WebFlux security chain

```java
@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

This snippet **only confirms authentication**; it does not yet include scope/audience/tenant policy and needs the appropriate imports/`@Configuration`. Do not mix `SecurityFilterChain` and `SecurityWebFilterChain` in the same example without identifying the project's stack.

## 21. Unit test: the provider actually returns `BearerTokenAuthentication`

To test the **Authentication creation process**, you can test `OpaqueTokenAuthenticationProvider` directly with a fake `OpaqueTokenIntrospector` **used only in unit tests**.

JUnit 5, Spring Security 6.5 example:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OpaqueAuthenticationProviderTest {

    @Test
    void verifiedPrincipalBecomesBearerTokenAuthentication() {
        OAuth2AuthenticatedPrincipal verified =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "sub", "employee-123",
                    "aud", "orders-api",
                    "scope", List.of("orders:read")
                ),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            );

        // FAKE verified result for UNIT TEST ONLY.
        // Trong production không được trả principal mà chưa introspect AS.
        OpaqueTokenIntrospector trustedStub = token -> verified;
        var provider = new OpaqueTokenAuthenticationProvider(trustedStub);

        Authentication result = provider.authenticate(
            new BearerTokenAuthenticationToken("FAKE_AT_UNIT_TEST"));

        assertInstanceOf(BearerTokenAuthentication.class, result);
        assertTrue(result.isAuthenticated());
        assertEquals("employee-123", result.getName());
        assertTrue(result.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
        assertSame(verified, result.getPrincipal());
    }
}
```

**Value of the test:** it confirms the provider creates the right Authentication type and preserves the supplied principal/authority. **Limitation:** the stub returns a principal already “assumed to be verified”, so it **does not test HTTP introspection, `active`/`exp`, revocation, AS credentials, or the audience guard**.

### 21.1. Unit test for the decorator rejecting the wrong audience

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

OpaqueTokenIntrospector verifiedStub = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "employee-123",
        Map.of("sub", "employee-123", "aud", "payments-api"),
        List.of());

var guarded = new AudienceCheckingIntrospector(
    verifiedStub, "orders-api");

assertThrows(BadOpaqueTokenException.class,
    () -> guarded.introspect("FAKE_TOKEN"));
```

This is a snippet inside a test method. If the implementation returns a principal with the wrong `aud`, the decorator **does not** turn it into a valid Authentication. Besides negative tests, add positive tests with `aud` as a string or collection containing `orders-api`.

### 21.2. Testing principal shape and authorities separately

| Part to assert | How to check |
|---|---|
| Introspector returns principal | `getName()`, `getAttributes()`, `getAuthorities()` |
| Provider returns Authentication | `instanceof BearerTokenAuthentication` |
| Successful Authentication | `isAuthenticated() == true` |
| Scope permissions | Has `SCOPE_orders:read`, does not have `SCOPE_orders:write` if AS did not grant it |
| Name mapping | Matches `sub` or approved identity policy |
| Audience policy | Wrong `aud` makes introspector throw an exception |
| Expiration policy | Missing/expired `exp` is rejected when contract requires it |
| No raw leak | Logger/response does not contain `FAKE_AT_UNIT_TEST` |

If upgrading to Spring Security 7, **asserting permissions by scope and factor authorities** may need adjustment; do not write brittle tests expecting “exactly one authority” across all versions.

## 22. MockMvc `opaqueToken()`: convenient but different from real introspection

`spring-security-test` provides the `opaqueToken()` request post-processor to simulate authentication in MVC tests:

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
class OrderRouteSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void canReadWithScope() throws Exception {
        mvc.perform(get("/api/orders/123").with(
                opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**This test assumes the `/api/orders/123` endpoint exists, the fixture's business layer permits reading, and the test context is properly configured**. If the controller returns another status per business logic, adjust the assertion. It **does not** go through real HTTP introspection, so it does not prove that `client-secret`, AS URL, response parser, `active:false`, and the custom introspector's policy are executed.

### 22.1. Checking 401/403 properly

- A request **without a Bearer token** to a protected route usually gets a **401** challenge.
- An authenticated token that **lacks scope** is usually rejected with **403**.
- An **inactive/revoked** token must not be turned into a principal only to return 403; that is an **authentication failure**.
- An AS timeout does not prove the token is inactive; the outward status may need to be **503** per contract configured/tested by a security-layer handler.

**Do not write a single “200 OK with `opaqueToken()`” test and conclude the Resource Server is secure.**

## 23. HTTP integration test: running through filter, provider, and AS stub

An important integration test must send a **real Bearer header** to the test application and let `OpaqueTokenIntrospector` call an **AS stub/mocked HTTP server** over the test network.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test Client
    participant F as Spring Security Filter
    participant P as Opaque Token Provider
    participant I as Real Introspector
    participant M as Mock AS /introspect
    T->>F: Authorization: Bearer FAKE-AT
    F->>P: BearerTokenAuthenticationToken
    P->>I: introspect(FAKE-AT)
    I->>M: POST /introspect + test RS credential
    M-->>I: HTTP 200, active=true, aud, scope, sub, exp
    I-->>P: Verified principal
    P-->>F: BearerTokenAuthentication
    F-->>T: Protected HTTP result / status
```

### 23.1. A successful AS stub response

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

The test should prove:

1. The AS stub receives **POST** to the exact `/introspect` path.
2. The form body contains `token=FAKE-AT`, not confused with the RS Bearer credential.
3. The request uses the **introspection client authentication** per test configuration.
4. `OpaqueTokenIntrospector` returns a principal with trusted `sub`/scope/audience.
5. The provider creates `BearerTokenAuthentication` and the `SCOPE_orders:read` route is evaluated.
6. No raw token or RS credential appears in logs/tracing/public responses.

### 23.2. Inactive AS stub response

```json
{"active": false}
```

The test ensures the provider does not create an accepted Authentication, the controller does not execute, and the protected request returns the appropriate error.

### 23.3. Wrong-audience AS stub response

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "payments-api",
  "exp": 1893456000
}
```

The test must reject the request at **`AudienceCheckingIntrospector`**. If it still enters the controller, one of two bugs may have occurred: the custom bean was not wired into the filter chain or the guard code was not called.

### 23.4. Missing-scope AS stub response

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

The GET read route can proceed; the POST route requiring `SCOPE_orders:write` must be denied by authorization. This is the easiest **distinction between authentication and authorization** to verify.

### 23.5. Infrastructure-error AS stub

Simulate HTTP `401` due to invalid RS credentials, `429` rate limit, `500/503`, network timeout, and malformed JSON. Goals:

- Do not create an authenticated principal without a trustworthy introspection result.
- Clear error classification between inactive token vs. AS caller auth failure vs. outage.
- Do not retry infinitely or cause a request storm.
- Do not log raw AT/`client_secret` in HTTP client exceptions.
- Test the outward status according to custom security error handling; do not assume the default framework always returns 503.

## 24. Real-world case: Orders API has the client's role, but the token has the wrong audience

Suppose the same AS serves **Orders** and **Payments**. A token has:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "payments-api",
  "scope": "orders:read"
}
```

If the introspector only checks `active:true` and the provider creates `SCOPE_orders:read`, the Orders API might let the request pass the URL matcher **if there is no audience policy**. This illustrates the risk of **token substitution**.

**Fix at the right layer:** The decorator checks `aud=orders-api` before returning the principal. `OAuth2AuthenticatedPrincipal` is emitted only when the token can be used at this resource. The provider then creates `BearerTokenAuthentication`, and Spring authorization proceeds to check scopes.

Do not handle this by creating `ROLE_ORDERS` for every token with `client_id=orders-portal`: client identity does not replace the AT's audience.

## 25. Real-world case: a service principal without a user `sub`

A backend job uses `client_credentials` and the AS returns:

```json
{
  "active": true,
  "client_id": "warehouse-sync",
  "aud": "inventory-api",
  "scope": "inventory:read",
  "exp": 1893456000
}
```

In some AS contracts, a service-to-service token **does not carry a user subject**. Therefore:

- Do not fake `sub=user-unknown` and treat it as a valid user.
- Check `client_id` as a workload identity when required by policy.
- Define a clear application principal naming convention if business logic needs display/audit organization.
- Do not grant real-user object permissions from a client ID alone.
- If downstream needs to act “on behalf of the user”, use proper token exchange/delegation; do not rewrite Authentication into a user identity yourself.

A custom introspector can build an appropriate principal name **after verified metadata** (for example `client:warehouse-sync`), but that name is a **policy-scoped identity label**, not proof of a user principal or automatic permissions.

## 26. Real-world case: token is revoked while positive cache still hits

The AS sets `AT1.status=REVOKED` because the token was compromised. An RS is caching the verified principal for 20 seconds:

```text
t0:  introspect AT1 -> active=true -> cache principal 20s
t5:  AS revoke AT1
t6:  RS vẫn lấy cached principal -> có thể tạo Authentication
t20: cache TTL hết, introspect AT1 -> active=false -> reject
```

**Creating Authentication from a cached verified principal does not mean the current AS state is still active**. The system must define a **revocation-to-denial SLO**, an appropriate TTL, and invalidation when needed. When using DPoP/mTLS, you must still verify the sender on every request; principal caching does not replace proof checking.

For high-privilege APIs, you can choose a very short cache or direct introspection on every request, trading off latency/AS availability; that is an operational decision, not a default for every system.

## 27. Observing the pipeline without leaking credentials

### 27.1. Useful metrics

| Metric/event | Diagnostic value |
|---|---|
| `introspection_requests_total` | How many requests actually call the AS |
| `introspection_latency_p95_p99` | Bottlenecks in creating Authentication |
| `introspection_active_false_total` | Tokens evaluated by the AS as inactive |
| `introspection_transport_error_total` | Timeout/TLS/5xx errors |
| `introspection_caller_unauthorized_total` | RS credentials rejected by the AS |
| `authentication_success_total` | Provider successfully created Authentication |
| `authentication_failure_total` | Filter/provider rejected credential |
| `authorization_scope_denied_total` | Authentication passed, but scope insufficient |
| `authorization_audience_denied_total` | Token active, but wrong resource |
| `authorization_object_denied_total` | Caller has the right scope, but lacks object permission |
| `positive_cache_hit_total` | Only when the RS has custom caching |
| `revocation_to_denial_seconds` | Delay before a revoked token is blocked on a real RS |
| `sender_proof_failure_total` | DPoP/mTLS verification failures when applied |

### 27.2. Do not log the entire Authentication object

Unsafe:

```java
log.info("authentication={}", authentication);
log.info("principal={}", authentication.getPrincipal());
log.info("credentials={}", authentication.getCredentials());
```

These statements can expose raw ATs or identifying metadata depending on the implementation/formatter. Better:

```java
log.info(
    "event=AUTHORIZATION_DECISION code={} route={} requestId={}",
    safeDecisionCode,
    approvedRouteTemplate,
    verifiedRequestId
);
```

`safeDecisionCode`, `approvedRouteTemplate`, and `verifiedRequestId` are values **controlled by the application**; do not use unsanitized raw input to populate logs.

If you need to correlate a token across multiple requests, use an internal HMAC fingerprint with key management and retention; **do not log the raw token** or use the fingerprint as a new bearer credential.

## 28. Diagnosing common issues

| Symptom | What to check |
|---|---|
| `OpaqueTokenIntrospector` bean does not run | Filter chain has not enabled `opaqueToken(...)` or DSL uses a different introspector |
| After creating a custom bean, all ATs are accepted | Custom introspector does not delegate to the AS, returning a principal unconditionally |
| `Authentication` is null in controller | Request did not pass through the authenticated filter or SecurityContext was not propagated |
| `Authentication` is an unauthenticated `BearerTokenAuthenticationToken` | Reading the token request instead of the authentication result |
| Principal name is null/unexpected | AS omitted `sub` or identity mapping is undefined |
| `SCOPE_orders:read` does not appear | AS scope field differs from contract, converter maps incorrectly, or principal was replaced |
| `ROLE_USER` is present, but scope check returns 403 | `ROLE_` does not replace `SCOPE_` |
| AS `active:true`, but route still returns 403 | Scope or object/method security permissions are not satisfied |
| Payments token gets into Orders | Missing audience guard or guard is not wired into the filter chain |
| AS introspection HTTP 401 | RS client ID/secret or introspection caller policy is wrong |
| AS timeout causes API to return 401 | Error translation may conflate outages; need to test/fix security-layer handling |
| Revoked access token still passes | Positive cache, replica lag, or token is still active according to the AS |
| Using `JwtDecoder` when the token is opaque | Wrong validation mode; introspection contract is required |
| `@PreAuthorize` is not applied | Method security is not enabled or self-invocation is occurring |
| Spring Security 7 factor policy fails after replacing converter | Custom converter did not preserve markers/authorities per factor contract |
| Reactive handler has no Authentication | Using Servlet ThreadLocal instead of Reactor context or running on the wrong stack |
| Custom introspector fails to compile | Using newer builder API on older Spring Security; check BOM |

### 28.1. Order of checks when the API does not work

```text
1. Request có đúng một Bearer Authorization header?
2. Route có match đúng SecurityFilterChain?
3. Opaque mode có được bật không?
4. OpaqueTokenIntrospector đang dùng bean nào?
5. AS introspection endpoint có nhận request đúng URI/credential?
6. AS trả active=true hay lỗi/inactive?
7. Audience guard có chạy và field có đúng contract?
8. Principal name/attributes/authorities sau introspect ra sao?
9. Provider có tạo BearerTokenAuthentication không?
10. Filter có đưa nó vào SecurityContext không?
11. Endpoint/method scope policy có đạt không?
12. Object/tenant permission có đạt không?
```

**Do not enable full HTTP wire logging containing `Authorization` or `token=...` to debug production**. Use fake tokens in test environments and safe event codes/request IDs.

## 29. Comprehensive test matrix: from raw token to Authentication and authorization

Every test case must clearly define **whether it is testing the introspector, provider, filter chain, or business policy**. A single passing Authentication test does not prove all business permissions are correct.

| Test case | Condition | Expected |
|---|---|---|
| Missing Bearer token | GET protected route, no Authorization | 401/appropriate challenge |
| Malformed Authorization | Wrong scheme/ambiguous format | Reject, do not create Authentication |
| Duplicate headers | Two Authorization credentials | Reject safely per Bearer resolver policy |
| Valid opaque AT | AS returns `active:true` | `OpaqueTokenIntrospector` returns principal |
| Invalid opaque AT | AS returns `active:false` | Do not return principal; request rejected |
| Expired AT | AS returns inactive or `exp` policy rejects | Do not create usable Authentication |
| Revoked AT | Token state revoked at AS | Introspection inactive; RS blocks within SLO |
| Revoked grant | AS no longer recognizes grant | `active:false` per AS policy |
| Disabled client | AS applies client policy to token state | Prevent old tokens from continuing to grant access when policy requires |
| Single-value scope | `scope=orders:read` | Has `SCOPE_orders:read` |
| Multi-value scope | `scope=orders:read orders:write` | Has both authorities |
| Empty scope | Token active, insufficient scope | Authentication may exist, but scope authorization fails |
| Scope exact match | `orders:read-all` vs `orders:read` | Do not allow if only prefix/substring matches |
| Role-prefix confusion | `ROLE_orders:read` instead of `SCOPE_orders:read` | Scope rule does not accept it automatically |
| Wrong audience | `aud=payments-api` calling Orders | Decorator rejects |
| Collection audience | `aud` with or without `orders-api` | Exact membership comparison |
| Missing audience | Orders contract requires `aud` | Fail closed |
| Right `client_id`, wrong audience | Active token of a known client | Do not substitute client ID for aud |
| User `sub` | User token with subject | `Authentication#getName` per contract |
| Missing `sub` | `client_credentials` service token | Do not assign an unsubstantiated user identity |
| `tenant_id` mismatch with object | Scope and aud both valid | Domain authorization rejects |
| Introspector returns safe principal | Verified `active:true` | Provider creates `BearerTokenAuthentication` |
| Introspector returns fake principal from raw input | Does not call AS | **Security test must detect dangerous configuration** |
| Custom principal name | Mapper based on trusted metadata | Does not escalate privileges or cause issuer/tenant collisions |
| Custom authorities | Whitelisted scope aliases | Does not grant unsubstantiated authorities |
| Custom converter | Explicitly configured | Result has the right type and factor authorities for the version |
| `BearerTokenAuthenticationToken` | Before provider | Not yet considered authenticated |
| `BearerTokenAuthentication` | After successful provider | Authentication has principal, authorities, credentials |
| `SecurityContextHolder` | Servlet controller after filter | Authentication belongs to the current request |
| Async task | Switched to another executor | Do not leak context; propagate via supported mechanism if needed |
| MockMvc `opaqueToken()` | Test scope rule | Does not call real AS; document limitation |
| HTTP integration stub | AS returns `active:true` | Filter/provider/introspector actually invoked |
| HTTP integration inactive | AS returns `active:false` | 401 when appropriate, controller does not run |
| Introspection 401 | Wrong RS credentials | Integration error, do not infer bearer AT revoked |
| Introspection 429 | AS overloaded | Fail closed or bounded retry per policy |
| Introspection 500/timeout | No valid unexpired trusted cache | Do not create Authentication; service error |
| Malformed JSON | AS response lacks boolean `active` | Reject, do not invent metadata |
| Positive cache before revoke | AS revokes while cache still has TTL | Measure revocation-to-denial |
| Positive TTL near `exp` | 4 seconds left on token | TTL does not exceed `exp` |
| Cross-resource cache | Orders cache used for Payments | Do not allow cross-resource acceptance |
| DPoP-bound token missing proof | Only leaked raw token | Do not downgrade to Bearer |
| mTLS-bound token wrong cert | Introspection active and `cnf` has another cert | Reject sender mismatch |
| Spring Security 7 factor | Has `FACTOR_BEARER` per framework | Custom converter does not break factor policy |
| JWT in opaque mode | Token string with dots | Verify per introspection contract, do not switch to JWT decoder |
| ID token mistaken for AT | Client sends OIDC ID token to API | Reject per token type/audience/profile |
| Do not log credentials | Request with fake token sentinel | No raw token/RS secret in logs/APM |
| Private response | Controller reads principal | Do not serialize raw attributes or Authentication |
| Startup config | Missing AS URI/RS secret | Do not silently pick another AS or allow all |
| Multiple security chains | Route has multiple matchers | Select the right chain and provider |

### 29.1. Test suite to run on the Spring version in use

Classes and APIs change across Spring Security lines. When changing the Boot/Security BOM:

1. Run unit tests of custom introspectors (audience/expiration/authority mapping).
2. Run provider tests confirming `Authentication` type/authorities.
3. Run security filter integration tests with an AS stub.
4. Run negative authorization tests for scope and object/tenant.
5. Check authentication factors and converters on Spring Security 7.
6. Test timeouts, TLS errors, and revocation/cache behavior.
7. Compare actual error status/`WWW-Authenticate`, do not infer from error codes in `@ControllerAdvice`.

## 30. Common misconceptions

**“`OpaqueTokenIntrospector` returns `Authentication`.”** False. Its contract returns `OAuth2AuthenticatedPrincipal`; the provider/converter creates the authenticated object.

**“`OAuth2AuthenticatedPrincipal` and `BearerTokenAuthentication` are the same class.”** False. One represents the principal/metadata, the other is Spring Security's authentication result.

**“Calling `new DefaultOAuth2AuthenticatedPrincipal(...)` makes a token valid.”** False. That is just creating a Java object; accepting a token requires verification via a trusted AS/backing store.

**“`BearerTokenAuthenticationToken` is an authenticated token.”** False. It is an authentication request holding a bearer credential; the provider returns the authenticated result.

**“Having `active:true` means Spring automatically grants all permissions.”** False. Scope, audience, and object/tenant permissions still must be checked.

**“`client_id` equals audience.”** False. The client issued the token is different from the resource the token is allowed to access.

**“Spring Security always checks the right API `aud` just by configuring `opaquetoken`.”** Not by default. Specific policies are needed in a custom introspector/authorization.

**“If you want to check aud, you must replace the entire Authentication converter.”** No. An introspector decorator is more appropriate because it can reject before creating Authentication.

**“A custom introspector can return a fake principal on AS timeout.”** Never. That is a dangerous fail-open.

**“`@AuthenticationPrincipal` creates a user from any request header.”** False. It only retrieves the principal from the SecurityContext authenticated by the filter/provider.

**“`SCOPE_orders:read` and `ROLE_orders:read` are the same.”** False. Scope and role are two different authority models.

**“`orders:write` automatically implies `orders:read`.”** Not automatically; if a hierarchy is desired, an explicit policy is needed.

**“A `client_credentials` token definitely has a user `sub`.”** No. It may be a machine-to-machine credential; do not turn a service identity into a fake user.

**“Spring already placed Authentication into SecurityContext, so all subsequent requests are valid.”** False. Authentication is usually per-request context; token validity and revocation can change.

**“`isAuthenticated()` proves the token has never been revoked.”** No. It reflects the authentication result of the current context, and caching policy can lag.

**“Caching `BearerTokenAuthentication` indefinitely improves performance.”** Dangerous. It can hold credentials/PII and stale authorization.

**“An introspection 401 error means the user's access token is invalid.”** Not necessarily; usually the RS caller was not authenticated by the AS.

**“If the AS doesn't respond, let the controller run anyway.”** No. Without trustworthy validation, you must fail closed.

**“MockMvc `opaqueToken()` proves the introspection config and client-secret are right.”** False. It usually bypasses HTTP AS validation.

**“Replacing `OpaqueTokenAuthenticationConverter` in Spring Security 7 does not affect authentication factors.”** Do not assume so; you need to preserve/test `FACTOR_BEARER` and factor policies.

**“Opaque tokens cannot leak personal information.”** False. The introspection response and `OAuth2AuthenticatedPrincipal` can contain sensitive subject/metadata.

**“The entire `Authentication` is safe to log.”** False. The raw access token may reside inside credentials.

**“Having `SCOPE_orders:read` allows reading every order.”** False. Object and tenant permissions are decided by the business layer.

**“DPoP/mTLS is automatically enabled when turning on `opaqueToken()`.”** Not by default. Sender proof/certificates require corresponding enforcement mechanisms.

**“Using JWT decoder and opaque introspector is the same because both return a principal.”** No. The validation source, provider, and Authentication type are different.

## 31. Design and implementation checklist

1. **Choose the right stack/version:** Spring MVC or WebFlux, Boot 3/Security 6.5 or Boot 4/Security 7.
2. **Understand the boundary:** the introspector verifies and returns a principal; the provider/converter creates Authentication.
3. **Configure the Resource Server starter, `opaquetoken.introspection-uri`, and RS client credentials** accurately.
4. **Do not hard-code or log the introspection secret**; use secret management/TLS.
5. **Enable `SecurityFilterChain` and `opaqueToken()`** if using custom security configuration.
6. **Define `anyRequest().denyAll()` or a safe fallback rule** after approved matchers.
7. **Verify AS `active:true`** before any principal is considered valid.
8. **Do not create a trusted principal from raw tokens/unverified headers** in a custom introspector.
9. **If audience is needed, use a trusted decorator** checking `aud` strictly; missing aud must fail closed per contract.
10. **Require necessary metadata** (`sub`/`client_id`, `exp`, `aud`, `scope`) per token type and endpoint.
11. **Map scopes to `SCOPE_` authorities** and test missing permissions, avoiding unapproved substrings/hierarchies.
12. **Separate service identity and user identity**; do not assign a fake user `sub` for `client_credentials`.
13. **Keep the default `OpaqueTokenAuthenticationConverter`** unless there is a clear reason for a custom Authentication type.
14. **If using a custom converter, test principal/credentials/authorities/factors**, especially with Spring Security 7.
15. **Do not serialize `BearerTokenAuthentication`/`OAuth2AccessToken` into logs/responses**.
16. **Controllers use only needed fields** from `OAuth2AuthenticatedPrincipal`.
17. **Enforce object/tenant authorization** after scope/audience pass.
18. **Evaluate `SecurityContext` across async/thread/reactive boundaries**; propagate safely only when truly needed.
19. **Distinguish inactive token, missing scope, AS caller 401, and AS outage** in logic/error metrics.
20. **Fail closed when introspection has no trustworthy result**; do not return a fake principal.
21. **Cache introspection with a finite TTL not exceeding `exp`**, bound to issuer/resource/policy.
22. **Have revocation invalidation/SLO**; measure real requests blocked after revocation.
23. **Do not downgrade sender-constrained tokens**; DPoP/mTLS require dedicated proof/cert verification.
24. **Test `OpaqueTokenAuthenticationProvider` with a stub principal**, separate from AS validation tests.
25. **Test MockMvc authorization** using `opaqueToken()` and document that it does not perform HTTP introspection.
26. **Test against a real AS stub** for `active=true/false`, audience, scope, timeout, and malformed responses.
27. **Check multi-chain and bean overrides** so filters do not bypass the intended introspector.
28. **Observe latency/401/403/AS outage** via logs/metrics without raw bearer tokens.
29. **Review Boot/Security BOM and packages/APIs when upgrading**; do not mix 6.5 and 7.x code arbitrarily.
30. **Prove end-to-end:** valid tokens create the right Authentication, invalid tokens do not create Authentication, and unauthorized permissions are denied.

## 32. Conclusion

In Spring Security, **creating `Authentication` from an opaque access token** consists of multiple steps with clear boundaries: **`BearerTokenAuthenticationFilter` receives the raw token → `OpaqueTokenAuthenticationProvider` uses `OpaqueTokenIntrospector` to verify the token via AS/RFC 7662 → `OAuth2AuthenticatedPrincipal` holds trusted metadata → `OpaqueTokenAuthenticationConverter` creates `BearerTokenAuthentication` → `SecurityContext` stores the result for authorization**.

**Do not return `OAuth2AuthenticatedPrincipal` before verifying `active`**, do not create an authenticated object in a controller from a bearer header, and do not treat `isAuthenticated=true` as permission to access every API. Critical policies such as **audience, scope, expiration, tenant/object permissions, sender constraints, and revocation/caching** must be attached at the right layer. In most projects, you should **keep the default converter** and extend via a **custom introspector decorator** that delegates AS validation when metadata checks or authority mappings are needed. Conclude with separate tests for **principal → provider Authentication → SecurityContext → authorization → AS integration**, especially on denial and infrastructure-error branches.

**Official references:** [Spring Security 6.5 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html); [Spring Security 7 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html); [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html); [Spring Security — OpaqueTokenAuthenticationProvider API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html); [Spring Security — OpaqueTokenAuthenticationConverter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html); [Spring Security — BearerTokenAuthentication API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html); [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html). RFC 6749 (OAuth 2.0 Framework), RFC 6750 (Bearer Token Usage), **RFC 7662 (Token Introspection)**, RFC 7009 (Token Revocation), RFC 8705 (mTLS Certificate-Bound Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security BCP).
