# BearerTokenAuthenticationFilter

> **Chapter:** Spring Security  
> **Lesson:** BearerTokenAuthenticationFilter  
> **Context:** OAuth 2.0 services using opaque access tokens; the Authorization Server (AS) stores token state, and the Resource Server (RS) verifies tokens via RFC 7662 introspection.  
> **Objective:** Precisely understand the position and responsibilities of `BearerTokenAuthenticationFilter`, master the flow extraction → authentication → introspection → `SecurityContext` → authorization; configure Spring Security Servlet safely; distinguish JWT/opaque tokens, handle errors, customize resolvers/converters, check scopes/audience, protect caching, and write integration tests.

## 1. What is BearerTokenAuthenticationFilter?

`BearerTokenAuthenticationFilter` is a **Spring Security Servlet stack** filter used to authenticate HTTP requests carrying an **OAuth 2.0 Bearer access token**. The class resides in package:

```java
org.springframework.security.oauth2.server.resource.web.authentication
    .BearerTokenAuthenticationFilter
```

It extends `org.springframework.web.filter.OncePerRequestFilter`, integrates into the Spring Security `SecurityFilterChain`, and is usually configured via:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
);
```

When a request includes the header:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

the filter extracts the Bearer token, converts it into an **unauthenticated** `Authentication`, delegates to `AuthenticationManager`, and upon success places an **authenticated** `Authentication` into `SecurityContext` for the remainder of the request.

**The filter itself does not call the introspection endpoint or decode JWTs.** That work belongs to the `AuthenticationProvider` selected by `AuthenticationManager` according to the resource server configuration.

## 2. Three layers of responsibility: extraction, authentication, authorization

It is easy to mistakenly assume one layer handles everything, but Spring Security separates them clearly:

| Responsibility | Component | Question |
| --- | --- | --- |
| **Extraction** | `BearerTokenAuthenticationFilter` and `BearerTokenResolver`/`AuthenticationConverter` | Does the request carry a Bearer token? Where is the token taken from? |
| **Authentication** | `AuthenticationManager` and `OpaqueTokenAuthenticationProvider` or `JwtAuthenticationProvider` | Is the token valid and can it produce a principal/authorities? |
| **Authorization** | `AuthorizationFilter`, `AuthorizationManager`, method security, business service | Is this principal allowed to call this specific endpoint/operation/resource? |

For example, an active token that only has `orders:read`:

- **Authentication:** token is valid, principal is authenticated.
- **Authorization:** `GET /api/orders/123` may pass the scope check; `POST /api/orders` requires `orders:write` and is blocked.
- **Business authorization:** even for `GET` with the right scope, order 123 may belong to someone else; the API must still deny based on owner/tenant/ACL.

**The filter does not replace endpoint or database authorization.** A request passing `BearerTokenAuthenticationFilter` does not mean it is allowed to read every resource.

## 3. OAuth 2.0 opaque access token context

An opaque access token is a credential string that normally does not self-contain claims the RS can read directly. The AS may store:

```text
opaque token T (client giữ) 
    |
    +--> AS token state:
         token_hash / token_ref
         active/revoked
         issuer, client_id, grant_id
         sub, scope, audience
         nbf, exp
         optional sender binding
```

The RS receives T, calls the AS introspection endpoint, and receives metadata such as:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

In Spring Security, **`OpaqueTokenIntrospector` performs introspection**. `OpaqueTokenAuthenticationProvider` uses the result to create an `Authentication` accepted by `AuthenticationManager`.

`BearerTokenAuthenticationFilter` sits **before** this step: it only turns the request into an authentication request. Thus the same filter can be used for JWT or opaque tokens; the difference lies in the provider behind it.

## 4. Path diagram of an HTTP request

```mermaid
flowchart TD
    REQ[HTTP GET /api/orders/123] --> PROXY[Trusted ingress / reverse proxy]
    PROXY --> SFC[FilterChainProxy - matching SecurityFilterChain]
    SFC --> BTF[BearerTokenAuthenticationFilter]
    BTF --> RES[BearerTokenResolver / AuthenticationConverter]
    RES -->|Không tìm thấy token| NEXT[Tiếp tục chain chưa được Bearer-authenticate]
    RES -->|Malformed token| ERR[BearerTokenAuthenticationEntryPoint]
    RES -->|Tìm thấy opaque T| BTAT[BearerTokenAuthenticationToken]
    BTAT --> AM[AuthenticationManager]
    AM --> OTP[OpaqueTokenAuthenticationProvider]
    OTP --> INT[OpaqueTokenIntrospector]
    INT --> AS[Authorization Server RFC 7662]
    AS -->|active=false / lỗi| ERR
    AS -->|active=true + metadata| OTP
    OTP -->|BearerTokenAuthentication| BTF
    BTF --> CTX[SecurityContextHolder]
    CTX --> AUTHZ[AuthorizationFilter / method security]
    NEXT --> AUTHZ
    AUTHZ -->|Thiếu quyền| DENIED[401/403 tùy ngữ cảnh]
    AUTHZ -->|Đủ quyền| CONTROLLER[Controller -> business ACL]
```

The diagram highlights two independent layers:

- **Token authentication** determines the principal and granted authorities.
- **Request authorization** checks the endpoint, scope, and specific object permissions.

If there is no bearer token, the filter normally **does not immediately return 401**; it continues the chain. An endpoint requiring `authenticated()` will be rejected by downstream authorization/exception-handling components.

## 5. Key classes to remember and their relationships

| Class/interface | Abbreviated package | Role |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | `...resource.web.authentication` | Servlet filter initiating Bearer authentication |
| `BearerTokenResolver` | `...resource.web` | Interface extracting the token string from `HttpServletRequest` |
| `DefaultBearerTokenResolver` | `...resource.web` | Default resolver, preferring Bearer in the Authorization header |
| `BearerTokenAuthenticationConverter` | `...resource.web.authentication` | Spring Security 7: converts request into `Authentication` |
| `BearerTokenAuthenticationToken` | `...resource.authentication` | Unauthenticated token authentication request |
| `AuthenticationManager` | `...security.authentication` | Coordinates authentication providers |
| `OpaqueTokenAuthenticationProvider` | `...resource.authentication` | Authenticates via opaque token introspection |
| `OpaqueTokenIntrospector` | `...resource.introspection` | Contract to introspect tokens |
| `SpringOpaqueTokenIntrospector` | `...resource.introspection` | Modern default HTTP introspection implementation |
| `BearerTokenAuthentication` | `...resource.authentication` | Successful authentication for opaque resource servers |
| `OAuth2AuthenticatedPrincipal` | `...oauth2.core` | Principal and attributes/authorities from AS |
| `BearerTokenAuthenticationEntryPoint` | `...resource.web` | Turns authentication failure into HTTP Bearer challenge |
| `BearerTokenAccessDeniedHandler` | `...resource.web.access` | Handles insufficient permissions, supports `insufficient_scope` |
| `SecurityContextHolder` | `...security.core.context` | Holds Authentication state for the current request |

Package names in the table are abbreviated for readability; when writing Java, import the full names matching your API and version.

**Important:** `BearerTokenAuthenticationToken` is the **unauthenticated input**, whereas `BearerTokenAuthentication` is the typical **authentication result** of the opaque-token provider. Do not confuse the two types because of their similar names.

## 6. Why does the filter extend OncePerRequestFilter?

`OncePerRequestFilter` ensures the filter executes per request/dispatch cycle using Spring Web's marking mechanism. This avoids certain unwanted duplicate filtering within the same dispatch.

However, **"once per request" does not mean the AS receives introspection only once across the token's entire lifetime**. Two independent HTTP requests can carry the same T and both pass through the filter.

Also keep in mind:

- Servlet async/error dispatches have their own rules.
- Multiple `SecurityFilterChain`s may be declared, while a request is routed to a matching chain according to matcher order.
- If a developer accidentally registers **two identical filters** via both the Servlet container and Spring Security, behavior can become unpredictable.
- The filter does not cache introspection across separate requests; caching is a separate decision of the introspector/RS.

Do not assume `OncePerRequestFilter` solves bearer token replay protection. An attacker holding a stolen token can still send a **new HTTP request** with the same Bearer T.

## 7. Minimal Spring Boot configuration with opaque tokens

For a Servlet application using Spring Boot, the convenient dependency is the Resource Server starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Or Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

**Do not pin arbitrary Spring Security versions** if using Spring Boot's BOM/dependency management; align Java, Spring Boot, and Spring Security according to the supported version set.

Example configuration in `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

`OAUTH_INTROSPECTION_CLIENT_SECRET` must be supplied via a secure environment/secret manager mechanism; **never commit real secrets into source**.

Spring Boot can auto-create an `OpaqueTokenIntrospector` from properties if no custom bean exists. However, **never rely on auto-config to protect endpoints per business requirements**: inspect the application's `SecurityFilterChain` and authorization rules.

## 8. Explicitly configured SecurityFilterChain

Java Servlet API example based on the modern Spring Security DSL:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

Conditions for the example to work:

- Compatible Spring Boot/Resource Server dependencies.
- Corresponding introspection URI, client ID/secret, or `OpaqueTokenIntrospector` bean.
- AS returns `active=true` and appropriate `scope` when the token is valid.
- RS is authorized to call the introspection endpoint.
- **Paths outside `/api/**` need another `SecurityFilterChain`** if the system serves web pages, health endpoints, or actuator.

### Why use `SessionCreationPolicy.STATELESS`?

APIs using bearer access tokens typically want to authenticate each HTTP request independently, without relying on browser login sessions. `STATELESS` instructs Spring Security not to use `HttpSession` to obtain `SecurityContext` for the API.

Do not turn `STATELESS` into "caches may never exist": an introspection cache may exist with a clear TTL, whereas end-user session state should not be used as a source of bearer authentication across requests.

## 9. Where does Spring Security create the filter?

When configuring:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
);
```

the DSL creates/integrates resource-server authentication components into the corresponding `SecurityFilterChain`, including the Bearer filter and introspection provider.

**No need to write:**

```java
http.addFilterBefore(
    new BearerTokenAuthenticationFilter(authenticationManager),
    SomeOtherFilter.class
);
```

just to enable opaque tokens. Manually registering the filter when the DSL already adds it can lead to duplicate configurations, broken bypass/custom entrypoints, or hard-to-predict ordering. Only do it manually when there is a genuine architectural reason and filter order/tests are thoroughly verified.

Spring Security `FilterChainProxy` selects a chain by `RequestMatcher`. Declaring only a `SecurityFilterChain` with matcher `/api/**` does not mean other routes are protected automatically.

## 10. Detailed flow inside BearerTokenAuthenticationFilter

Modeling the filter algorithm:

```text
1. Nhận HttpServletRequest/HttpServletResponse/FilterChain.
2. Dùng converter/resolver để lấy Bearer token.
3. Nếu không có token:
     chain.doFilter(request, response)
     return
4. Nếu token malformed/transport không hợp lệ:
     xử lý lỗi theo BearerTokenAuthenticationEntryPoint
     return
5. Tạo Authentication request (thường BearerTokenAuthenticationToken).
6. Lấy AuthenticationManager phù hợp và authenticate(...).
7. Nếu thành công:
     SecurityContext context = createEmptyContext()
     context.setAuthentication(authenticationResult)
     SecurityContextHolderStrategy.setContext(context)
     (lưu context nếu cấu hình SecurityContextRepository thích hợp)
     chain.doFilter(request, response)
8. Nếu authentication thất bại:
     clear security context
     gọi AuthenticationFailureHandler/EntryPoint phù hợp.
```

This is **conceptual pseudocode**, not an exact copy of source code for every patch version; internals vary across versions.

Key points:

- The filter can use a fixed `AuthenticationManager` or an `AuthenticationManagerResolver<HttpServletRequest>` for multi-tenant/multi-issuer setups.
- A successful result is an `Authentication` with principal/authorities, not just a boolean.
- `SecurityContextHolder` should be used per request; do not hold raw tokens in static/global variables.
- By default the filter **does not persist SecurityContext long-term** into a repository; persisting it must be intentional per the corresponding API/Javadoc.

## 11. Where does DefaultBearerTokenResolver get the token from?

`DefaultBearerTokenResolver` is used by default for Bearer token extraction per RFC 6750.

Valid example:

```http
Authorization: Bearer abcd1234opaque
```

By default:

| Location | Default behavior | Notes |
| --- | --- | --- |
| `Authorization: Bearer T` | Supported | Standard path that should be used |
| `Authorization: Basic ...` | Not a Bearer token | This filter does not authenticate Basic |
| `?access_token=T` in query | **Disabled** | Avoids token leakage via URLs, logs/referrer |
| `access_token=T` in form body | **Disabled** | Enable only with compatibility need and risk assessment |
| Custom `Proxy-Authorization` header | Only when configured | Do not blindly trust headers from Internet clients |

Customizable APIs:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
// Giữ Authorization header mặc định.
```

Do not enable query tokens just to "let legacy clients work": OAuth bearer tokens in URIs easily leak via access logs, browser history, proxy caches, and referrers. If an exception must be supported, keep scope/expiry narrow, verify transport ambiguity, and plan deprecation.

### Multiple token sources

If a request carries tokens in multiple locations (e.g., header and query), the resolver must enforce rules to prevent ambiguity per RFC 6750. Never pick whichever token is "convenient" and ignore abnormal request structure warnings.

## 12. Spring Security 7: BearerTokenAuthenticationConverter

A notable API change starting in Spring Security 7 is `BearerTokenAuthenticationConverter`, package:

```java
org.springframework.security.oauth2.server.resource.web.authentication
    .BearerTokenAuthenticationConverter
```

This converter takes `HttpServletRequest` and returns `Authentication`, typically `BearerTokenAuthenticationToken` when the request has a bearer token.

Example **solely to understand the API**, not requiring manual filter registration:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

class ManualFilterExample {
    static BearerTokenAuthenticationFilter build(
            AuthenticationManager authenticationManager) {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        BearerTokenAuthenticationConverter converter =
            new BearerTokenAuthenticationConverter();
        converter.setBearerTokenResolver(resolver);

        return new BearerTokenAuthenticationFilter(authenticationManager, converter);
    }
}
```

This is a Java example using the converter constructor **from Spring Security 7**, not a Spring bean recommended for manual registration. In typical applications, the resource server DSL remains the preferred choice.

### How do 6.x and 7.x differ?

| Topic | Spring Security 6.x | Spring Security 7.x |
| --- | --- | --- |
| Enable resource server | `oauth2ResourceServer(...opaqueToken(...))` | Similar DSL, DSL recommended |
| Default resolver | `DefaultBearerTokenResolver` | Still present |
| Customize extraction on filter | Has setter `setBearerTokenResolver` | Setter **deprecated**; prefer `BearerTokenAuthenticationConverter` |
| Authentication details source | Has setter on filter | Setter on filter **deprecated**; set on converter |
| Converter constructor | Not a core 6.x API | Available since 7.0 |
| Stable approach for apps | Customize via DSL `bearerTokenResolver` | **Still prefer DSL** over manually building filter |

**Do not copy the 7.x converter-constructor API into a project running 6.x without checking the version's Javadoc.** This guide uses official knowledge from Spring Security 7 documentation and should be verified against the actual version your application uses.

## 13. Customizing the resolver via DSL: the preferred option

If a custom resolver is needed, DSL configuration is safer than replacing the filter directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerResolverConfiguration {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(false);
        resolver.setAllowFormEncodedBodyParameter(false);
        return resolver;
    }

    @Bean
    SecurityFilterChain api(HttpSecurity http,
                            BearerTokenResolver bearerTokenResolver)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(bearerTokenResolver)
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

This is an example `SecurityFilterChain` for an API-only app. If the app has a web UI/session login or separate public paths, appropriate matchers/chains must be added.

Configuring via DSL keeps `AuthenticationEntryPoint`, `AuthenticationManager`, and filter ordering more consistent than inserting a manually constructed filter outside the resource-server configurer.

## 14. How does AuthenticationManager process BearerTokenAuthenticationToken?

After the filter creates the authentication request, `AuthenticationManager` dispatches to a provider that can handle that type.

```mermaid
sequenceDiagram
    autonumber
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    F->>M: authenticate(BearerTokenAuthenticationToken T)
    M->>P: supports type? -> authenticate(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect(token=T), RS credential
    AS-->>I: active=true + metadata
    I-->>P: OAuth2AuthenticatedPrincipal
    P->>P: Authorities từ scope / converter
    P-->>M: BearerTokenAuthentication đã xác thực
    M-->>F: Authentication result
    F->>F: Set SecurityContext
```

If the AS returns `active:false` or cannot verify the token, the provider must not produce a successful `Authentication`. Error handling processes the failure according to type and configuration.

`ProviderManager` is a common `AuthenticationManager` implementation; however, the filter is programmed against the `AuthenticationManager`/resolver interface, not forcing a single provider.

## 15. How do OpaqueTokenAuthenticationProvider and Introspector differ?

`OpaqueTokenAuthenticationProvider` is responsible for:

- Receiving `BearerTokenAuthenticationToken`.
- Calling `OpaqueTokenIntrospector`.
- Converting principal/claims/scope into authorities and `BearerTokenAuthentication`.
- Reporting failure if the token is not confirmed valid by the AS.

`OpaqueTokenIntrospector` is the abstraction:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

`SpringOpaqueTokenIntrospector` is the modern default HTTP implementation; it calls the AS, interprets the introspection response, and returns the principal or appropriate error.

**Do not put HTTP introspection call logic directly inside a custom Servlet filter.** If you need additional issuer/audience/tenant/sender binding, extend/wrap `OpaqueTokenIntrospector` or use controlled authentication conversion; that preserves the standard filter architecture.

## 16. HTTP example to an RFC 7662 introspection endpoint

Suppose Orders RS receives opaque T. The introspector may send:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-T>
```

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Or:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**HTTP 200 from the introspection endpoint does not mean the token is valid.** Under RFC 7662, `active:false` can be returned for expired, revoked, unknown tokens, or tokens outside what the caller is permitted to view.

An RS's AS credential being rejected (e.g., HTTP 401 from the introspection endpoint) differs from an **inactive user token**. They must be classified and monitored separately, without returning AS secret details to the client.

## 17. From scope to GrantedAuthority

Spring Security normally maps each scope confirmed by the AS into a `GrantedAuthority` with the `SCOPE_` prefix.

Example:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "customer-42"
}
```

Typical default authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

When configuring:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

Spring Security checks authorities at the authorization stage after authentication; **it is not the filter analyzing business permissions**.

Do not write `hasRole("orders:read")` expecting it to equal `SCOPE_orders:read`. `hasRole` and `hasAuthority` have different prefix conventions; apply the exact mapped authority type.

## 18. The Authentication object after successful introspection

For opaque tokens, the default result is typically `BearerTokenAuthentication`. Related members:

- `Authentication#getPrincipal()`: `OAuth2AuthenticatedPrincipal` from introspection.
- `Authentication#getAuthorities()`: e.g., `SCOPE_orders:read`, plus any authorities added by version/provider.
- `Authentication#getName()`: usually based on `sub` if present, per default mapping.
- `BearerTokenAuthentication#getTokenAttributes()`: token metadata confirmed and converted by the AS.

A controller can receive the principal:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CurrentSubjectController {

    @GetMapping("/api/me")
    Object me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        // Không trả toàn bộ principal.getAttributes() ra public API.
        return java.util.Map.of("subject", principal.getName());
    }
}
```

In production, verify `principal` is non-null and `sub` matches the contract; the endpoint is protected by authentication before invocation. Never use a global `sub` as authority to read another user's resources without checking owner/tenant/ACL.

**Do not serialize the entire `BearerTokenAuthentication` or token attributes into a JSON response** for debugging; it can expose claims beyond what the user should see.

## 19. Method security and business authorization

HTTP rules checking scopes at the route level are the first layer:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {
}
```

A service may require:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    // Trong implementation thật cần kiểm owner/tenant/ACL.
    return orderRepository.findAuthorizedOrder(orderId);
}
```

Note: `findAuthorizedOrder` is an **illustrative method name**. Real methods must accept verified identity/tenant, parameterize queries, and prevent IDOR/BOLA.

A proper pattern is:

```text
Opaque token T -> introspection active=true
  -> SCOPE_orders:read
  -> request GET /api/orders/123
  -> tenant/subject từ principal đã xác thực
  -> DB query WHERE id=123 AND tenant_id=? AND owner_id=?
  -> trả 200 hoặc 404/403 theo privacy policy.
```

**A valid principal and the right scope are still not enough** to access a specific record.

## 20. Why must audience and issuer also be verified?

Spring Security docs describe basic opaque token support as:

1. Introspect token.
2. Check `active:true`.
3. Map scopes to authorities.

However, the AS may issue tokens for **multiple Resource Servers**. If the AS does not restrict tokens per caller/resource and the RS relies only on `active:true`, a Billing token risks being accepted at Orders.

Implementation requirements:

- Verify **issuer** from the configured AS and/or trusted contract metadata.
- Verify **audience/resource** matches Orders.
- Verify scope fits the endpoint.
- Verify `exp`/`nbf` if present/required; rely on AS `active` only per explicit contract.
- Verify **tenant** and subject per domain authorization.
- Verify `cnf` sender binding if the token is DPoP/mTLS-bound.

**Do not rely on resource server defaults to assume it automatically validates audience for every AS vendor.** Build an AS–RS contract or custom introspector/authorization manager to verify it.

## 21. Custom OpaqueTokenIntrospector checking audience

Spring Security allows configuring a custom `OpaqueTokenIntrospector` via bean or DSL.

Example wrapper checking audience **against an allowlist**:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    private static final String EXPECTED_AUDIENCE =
        "https://api.example.com/orders";

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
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

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!hasAudience(aud, EXPECTED_AUDIENCE)) {
                throw new BadOpaqueTokenException("Unacceptable token audience");
            }

            return principal;
        };
    }

    private static boolean hasAudience(Object aud, String expected) {
        if (aud instanceof String) {
            return Objects.equals(aud, expected);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

The example uses modern Java syntax (`instanceof` pattern variable). A Java environment compatible with the chosen Spring stack is required; there is no compile/test output because this lesson does not run a build.

**Wrapper scope:**

- Must ensure the URI points only to a trusted AS over TLS.
- `aud` must be present with the exact data type per contract; if missing, **fail closed**.
- `BadOpaqueTokenException` describes a token failing RS rules; do not include sensitive data in the error message.
- If the AS has tenant-specific issuers/audiences, validate tenant/issuer per trust config instead of accepting one shared audience for all tenants.
- If a client sends a JWT while `opaqueToken` is configured, the token still goes through introspection; token format does not remove the audience check obligation.

## 22. Customizing authorities must not grant extra privileges

Spring Security allows customizing `OpaqueTokenIntrospector` or `OpaqueTokenAuthenticationConverter` to alter authority mapping.

For example, AS returns scope:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "storefront-web"
}
```

RS may map to:

```text
SCOPE_orders:read
SCOPE_orders:write
```

However, you **must not** treat every `active:true` token as `ROLE_ADMIN`, nor take arbitrary roles from a client-sent `X-User-Roles` header.

If system-specific permission names must be mapped:

- Base them on metadata verified by the AS.
- Use an allowlist mapping and versioned policy.
- Never expand privileges beyond the actual grant/entitlement.
- Test missing scope, wrong type, empty string, and unknown permissions.
- Keep tenant/owner checks in the business layer rather than folding them into generic scope mapping.

## 23. 401 and 403: where do they differ?

For a Bearer resource server:

| Scenario | Detection layer | Expected HTTP |
| --- | --- | --- |
| No Bearer token, endpoint requires auth | Authorization/exception handling | Usually `401` |
| Malformed Bearer token or invalid transport | Resolver/converter/filter | Usually `400 invalid_request` or `401` depending on error per RFC 6750 |
| Inactive/expired/revoked token | Provider/introspector/filter failure handling | Usually `401 invalid_token` |
| Active token but missing `orders:write` | AuthorizationManager/AccessDeniedHandler | Usually `403 insufficient_scope` when appropriate |
| Active token but not owner | Business authorization | `403` or `404` per anti-resource-enumeration policy |
| Wrong RS introspection endpoint credentials | RS ↔ AS integration | **Infrastructure/caller error**, not automatically an invalid user token |
| AS timeout or network outage | Introspector | **Fail closed**, exact response depends on error mapping |

Do not claim every introspection error returns HTTP 401: if the AS is unavailable, that is not proof the user's token expired. Separate metrics and handle infrastructure errors cleanly without failing open.

## 24. BearerTokenAuthenticationEntryPoint and authentication errors

`BearerTokenAuthenticationEntryPoint` supports `WWW-Authenticate` responses per [RFC 6750 Section 3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3).

Invalid token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Missing token example (depends on chain/entrypoint config):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

**Never return raw tokens in error descriptions.** If attaching a correlation ID, use a header or minimal JSON body with a non-sensitive error code. Internal logs for AS timeouts may differ from public errors; avoid letting clients probe token/grant state via overly detailed responses.

This class does not perform introspection itself; it **formats the response** when authentication cannot proceed.

## 25. BearerTokenAccessDeniedHandler and insufficient scope

`BearerTokenAccessDeniedHandler` is used when a request has a valid `Authentication` but lacks permission to perform the action.

Example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
```

Sometimes `scope` may indicate the required scope per RFC 6750, depending on configuration and case.

Distinguish:

- **Invalid token:** the client must obtain a valid token, not "add scopes" to the old string.
- **Insufficient scope:** the token may be valid, but lacks permission for the operation.
- **Business ACL:** scope is sufficient, but the resource does not belong to the user/tenant, so the server denies access.

`AccessDeniedHandler` does not replace business policy, nor is it proof that the AS granted the token access to every resource.

## 26. What happens to a request without a Bearer token?

Suppose the client sends:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
```

The filter finds no Bearer token and normally **lets the chain continue**. Then:

- If the route is `permitAll()`, the request may proceed per security policy.
- If the route is `authenticated()`, the authorization layer requires authentication and usually returns `401`.
- If another authentication mechanism was established by another filter in the same chain, the outcome depends on chain policy and ordering.

**Do not write a custom filter that blindly "returns 401 whenever Authorization is missing"** if the application has `permitAll`, CORS preflights, health endpoints, or multiple authentication mechanisms. Deciding which routes require auth belongs to authorization config.

### What if `permitAll` receives an invalid Bearer token?

The filter may still **attempt to authenticate the token present in the request** before the authorization stage evaluates `permitAll`. Consequently, an invalid token on a public endpoint can cause an authentication failure depending on the chain. If you want public routes to completely skip the Bearer resource-server filter, configure appropriate **`SecurityFilterChain` matchers** rather than assuming `permitAll` bypasses all filters.

## 27. SecurityContextHolder and request lifecycle

After successful authentication, Spring Security uses `SecurityContextHolder` so downstream layers see the principal/authorities.

```text
Request R1:
  Bearer T1 -> Authentication(subject=A)
  SecurityContext của R1 -> A
  Controller xử lý -> kết thúc / context cleanup

Request R2:
  Bearer T2 -> Authentication(subject=B)
  SecurityContext của R2 -> B
```

Principles:

- Do not manually store `Authentication` in a static field, mutable singleton variable, or application-managed thread-local with an improper lifecycle.
- Servlet requests usually run on a thread pool; the framework manages context lifecycle, and the application must not leak the principal from a prior request.
- Async work requires controlled security context propagation; do not assume the request's `SecurityContextHolder` is always available in a background thread/worker.
- `SecurityContextRepository` is used to persist context only when configured and needed; stateless Bearer resource servers usually **do not store authentication in HTTP session**.

Per current Javadoc, `BearerTokenAuthenticationFilter` has `setSecurityContextRepository` and **by default does not automatically save context**. Any context-persistence configuration must be reviewed so it does not accidentally create sticky sessions or retain bearer auth across requests.

## 28. Common mistake: duplicate filter registration

A real-world problem:

```java
@Component
public class CustomBearerFilter extends OncePerRequestFilter {
    // Tự parse Authorization, tự gọi AS, tự set SecurityContext...
}
```

And still keeping:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults()));
```

The system ends up with **two authentication paths**, making it hard to tell:

- Which filter runs first?
- Is `Authentication` overwritten?
- Which filter returns the 401 error?
- Is context cleared after an exception?
- Does a revoked token pass through an older cached path?
- Does one filter bypass audience/tenant checks?

**Recommendation:** use the resource-server DSL and customize the proper extension points (`BearerTokenResolver`, `OpaqueTokenIntrospector`, authorities converter, authorization manager). Only create a manual filter when there is a genuine requirement not supported by Spring Security and it is fully designed and tested.

## 29. Multiple SecurityFilterChains: matcher order matters

A system may have both a web UI and a REST API:

```text
Chain A (order ưu tiên cao):
  matcher = /api/**
  stateless
  bearer resource-server auth
  audience = Orders API

Chain B:
  matcher = /web/**
  session login
  CSRF protections phù hợp

Chain C:
  matcher = /health/**
  phù hợp yêu cầu health/internal probe
```

`FilterChainProxy` selects the first chain matching the request in configuration order. If an overly broad chain matches before the API chain, the bearer filter may not run as expected. Conversely, if the API chain captures `/api/**` while an endpoint `/internal/orders` lies outside the matcher, it may lack protection.

Test:

- `/api/orders/**` enters the right bearer chain.
- `/web/**` does not mix session and token logic.
- `/actuator/**` and health are not unintentionally public.
- HTTP method restrictions and URL normalization.
- Security context does not leak across chains.

**A `securityMatcher` defines the scope of the chain, whereas `requestMatchers` inside `authorizeHttpRequests` defines authorization rules within the chain.** The two matchers are not synonymous.

## 30. CORS preflight and Authorization header

A browser SPA calling an API cross-origin may issue:

```http
OPTIONS /api/orders HTTP/1.1
Host: orders.example.com
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight **does not send the Bearer access token like the actual resource request**. If the API configures all `OPTIONS` requests to require authentication without proper CORS handling, the browser will fail before sending the main request.

Design:

- Use appropriate Spring and gateway CORS configuration to handle preflights under your trust policy.
- Allow only required origins, methods, and headers.
- Do not enable `Access-Control-Allow-Origin: *` alongside credentials improperly.
- Do not treat CORS as token authentication or authorization.
- Actual GET/POST requests must still require a Bearer token and proper authorization.

A browser error like "CORS blocked" does not mean `BearerTokenAuthenticationFilter` failed to extract the token; the browser may have **never sent the main request** to the RS.

## 31. Introspection caching: not a filter responsibility

`BearerTokenAuthenticationFilter` is not responsible for deciding how long to cache `active:true`. With opaque tokens, the RS may use a caching `OpaqueTokenIntrospector` wrapper if the threat model allows.

However, caching introduces tradeoffs:

| Goal | Caching benefit | Risk |
| --- | --- | --- |
| Low latency | Avoids an AS round trip per request | Stale metadata when token is revoked |
| Load handling | Reduces introspection QPS | Cache stampede on simultaneous misses |
| Availability | Reduces AS dependency within TTL | May keep accepting revoked tokens |
| Privacy | Fewer AS tracking requests | `sub`/scope metadata copied in RS/cache |
| Multi-tenant | Context-scoped cache saves lookups | Cross-tenant projection mix-up if key is wrong |

Suggested key:

```text
cache_key =
  HMAC(K_cache, raw_token)
  + "|" + trusted_issuer
  + "|" + resource_server_id
  + "|" + tenant_id
  + "|" + policy_version
```

**Never include raw tokens in cache keys/logs.** Cache TTL must be bounded by `exp` if present, revocation SLA, maximum TTL, and security policy; invalidation is needed when the AS signals revocation/policy changes.

Never return a cached `active:true` result from Orders RS for Billing RS if the two RSs have different projections.

## 32. Losing connectivity to AS: fail closed properly

Scenario:

```text
10:00  Orders API nhận Bearer T.
10:00  Orders API gọi /introspect.
10:00  Network timeout, AS không trả lời.
```

**Having no proof the token is valid** ≠ **the AS stated the token is inactive**.

The RS must:

1. Never synthesize a successful `BearerTokenAuthentication` from an unverified raw token.
2. If a designed security cache exists, use it only when the entry is unexpired and allowed by contract.
3. When unable to verify, **reject/refuse to process the protected request**.
4. Classify infrastructure errors, alert, and apply controlled circuit breakers/rate limits.
5. Never log raw tokens or introspection client secrets.
6. Never retry infinitely and worsen the AS outage.
7. Never return error bodies containing stack traces, tokens, or confidential AS URLs/credentials.

The HTTP status returned may be `503` or another security error depending on implementation and exception mapping; verify against the real product. **Do not promise a fixed 401 for every timeout**, because that is not an invalid token confirmed by the AS.

**Never fail open** by "authenticating any Bearer string during an AS outage"; that is a severe authorization bypass.

## 33. Token revocation and observable delay

Opaque tokens normally have the advantage that the AS knows revocation state. Yet the RS only sees it when introspecting or refreshing its cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant Cache as RS Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer T
    RS->>Cache: Lookup T
    Cache-->>RS: active=true (TTL còn hạn)
    RS-->>C: Có thể trả response theo policy
    AS->>AS: Revoke T
    C->>RS: Bearer T sau revoke
    RS->>Cache: Lookup T
    Cache-->>RS: active=true (stale nếu chưa invalidated)
    Note over RS,AS: Revocation không xuất hiện tức thì khi cache còn TTL
    RS->>AS: Introspect T sau TTL/invalidation
    AS-->>RS: active=false
    RS-->>C: Không cho phép
```

If the product requires "logout/revoke must take effect near-instantly", long cache TTLs are unsuitable. Measure revocation propagation and define a clear SLO instead of assuming revocation is immediate simply because opaque tokens are used.

## 34. DPoP/mTLS: limits of the default Bearer filter

`BearerTokenAuthenticationFilter` handles **Bearer token extraction and authentication requests**. It does not automatically prove private-key possession for all sender-constrained tokens.

If the AS issues:

- **DPoP-bound opaque token**: the client needs `Authorization: DPoP <T>` and a DPoP proof JWT; the RS must verify `jti`, `htm`, `htu`, `ath`, signature, and `cnf.jkt` per RFC 9449.
- **mTLS certificate-bound opaque token**: the RS must verify certificate thumbprint `cnf.x5t#S256` against the real client certificate per RFC 8705; even though the request may use `Authorization: Bearer`, binding checks must not be skipped.

**Do not assume a system with `BearerTokenAuthenticationFilter` and `active:true` automatically supports DPoP/mTLS.** Dedicated profiles and implementations are required, along with verifying Spring Security version, gateway/TLS trust, and every endpoint.

Within this lesson's scope, the filter is explained for **opaque Bearer access tokens**. If implementing sender constraints, extend the entire AS–client–RS flow cohesively, not just headers.

## 35. WebFlux does not use Servlet BearerTokenAuthenticationFilter

Spring Security has two architectures:

| Stack | Security chain | Opaque token introspection |
| --- | --- | --- |
| **Spring MVC/Servlet** | `SecurityFilterChain` / `HttpSecurity`; `BearerTokenAuthenticationFilter` | `OpaqueTokenIntrospector` |
| **Spring WebFlux/Reactive** | `SecurityWebFilterChain` / `ServerHttpSecurity`; reactive authentication web filter | `ReactiveOpaqueTokenIntrospector` |

Do not copy the Servlet `BearerTokenAuthenticationFilter` class into a WebFlux app expecting it to act as a `WebFilter`. The reactive stack uses different interfaces, lifecycles, and context propagation; the principal ties into the Reactor context.

WebFlux DSL example:

```java
@Bean
SecurityWebFilterChain reactiveApi(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

The example above uses `ServerHttpSecurity` and requires appropriate imports and dependencies/config. It does not mean `BearerTokenAuthenticationFilter` is used in the reactive stack.

## 36. Integration testing: go through the real filter instead of mocking Authentication

Controller unit tests with `@WithMockUser` or `opaqueToken()` test support can help check authorization, but **they do not necessarily exercise the production Bearer header → filter → introspector path**.

To test `BearerTokenAuthenticationFilter`, send a real Bearer header to `MockMvc`/test server and replace the AS with a controlled fake `OpaqueTokenIntrospector`.

Illustrative integration-test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersAuthenticationIT {

    @Autowired
    MockMvc mvc;

    @TestConfiguration
    static class FakeAsConfig {

        @Bean
        @Primary
        OpaqueTokenIntrospector testIntrospector() {
            return token -> {
                if (!"test-active-orders-token".equals(token)) {
                    throw new BadOpaqueTokenException("Inactive token");
                }

                Map<String, Object> attributes = Map.of(
                    "sub", "test-user-42",
                    "scope", "orders:read",
                    "aud", List.of("https://api.example.com/orders")
                );

                return new DefaultOAuth2AuthenticatedPrincipal(
                    "test-user-42",
                    attributes,
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
                );
            };
        }
    }

    @Test
    void rejectsInvalidBearerToken() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer invalid-token"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectsMissingWriteScope() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Authorization", "Bearer test-active-orders-token"))
            .andExpect(status().isForbidden());
    }
}
```

**This is an illustrative skeleton**; a real project needs imports, controller mappings, and test configuration. If `POST` uses CSRF protection, the outcome also depends on the chain's CSRF policy; stateless Bearer-only APIs can define dedicated CSRF rules per threat model.

Do not mix `@TestConfiguration` fake introspectors into production. Tests must actually assert the fake bean is used by the DSL; if Boot auto-config has multiple beans/chains, verify injection explicitly.

## 37. An HTTP mock AS test to verify the RFC 7662 contract

A fake introspector tests the filter/provider, but **does not test the HTTP call to the AS**. A deeper integration test runs an HTTP mock server in the test environment and points the introspection URI at the mock.

Input:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer test-token-T
```

Mock AS expects to receive:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-RS-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-T
```

Mock AS returns one of three groups:

```json
{"active":true,"sub":"test-user","scope":"orders:read","aud":["https://api.example.com/orders"]}
```

```json
{"active":false}
```

```text
Network timeout / HTTP 5xx / caller auth rejected.
```

The test must verify:

- Spring sends **POST body**, without placing raw tokens in the URL.
- RS credentials are correct and not leaked in application responses.
- `active:true` with matching scope/audience passes authentication.
- `active:false` is rejected.
- Invalid AS caller credentials and network timeouts are classified separately, **never failing open**.
- Proxies/logs/caches do not retain raw tokens.

The HTTP mock must be confined to a test-only profile; never configure a production `introspection-uri` to point to a mock.

## 38. BearerTokenAuthenticationFilter test matrix

| Case | Expectation |
| --- | --- |
| Missing `Authorization` on auth-required API | 401 via authorization/entrypoint |
| Missing token on `permitAll` endpoint in matching chain | Not blocked by filter solely for missing token |
| Valid Bearer token, AS active true | Authentication succeeds |
| `Authorization: Basic` to Bearer-only API | Not authenticated as Bearer |
| Malformed Bearer token | Resolver/entrypoint rejects per RFC 6750 |
| Token in URL query (default) | Not accepted as Bearer credential |
| Token in form body (default) | Not accepted as Bearer credential |
| Request with multiple invalid token sources | Ambiguous tokens rejected |
| AS `active:false` | 401 invalid token per handler |
| AS HTTP 200 but `active:false` | Do not treat HTTP 200 as valid token |
| AS introspection credential 401 | RS does not fail open; logs AS integration error |
| AS timeout | RS does not create an unverified authenticated principal |
| Active token but missing scope | 403 insufficient_scope as appropriate |
| Active token, right scope, wrong audience | Rejected by AS policy/custom introspector |
| Active token, right scope/aud, wrong tenant | Rejected by business authorization |
| Expired/revoked token | Access denied once new state is visible |
| Cached active token after revocation | Measure lag / fix TTL/invalidation |
| Multiple AS issuers | AuthenticationManagerResolver/trust policy does not confuse issuers |
| Customized resolver opening query params | Regression warning for token leakage channel |
| Unauthenticated `BearerTokenAuthenticationToken` | Never appears as success principal when provider rejects |
| Result principal `BearerTokenAuthentication` | Accurate authorities and attributes |
| `SCOPE_orders:read` from AS | `GET` granted per HTTP rule |
| `SCOPE_orders:read` lacks `orders:write` | `POST` denied |
| Missing `sub` when API owner check needs it | Fail closed per business policy |
| Required `cnf` missing on bound token | Never skip sender-binding check |
| DPoP request sent to Bearer-only config | Never treated as DPoP-verified |
| mTLS-bound token missing cert | Disallowed when policy requires binding |
| Overlapping `SecurityFilterChain` matchers | Correct chain priority, no bypass |
| `/health` or `/actuator` | Public only per explicit config |
| CORS preflight OPTIONS | Not wrongly blocked by demanding token before CORS |
| Duplicate filter registration | Duplication caught by integration test |
| Logs for Authorization/opaque token | No raw credentials |
| RS cache lacking tenant partition | Test catches cross-tenant metadata leak |
| Spring Security 6.x→7.x upgrade | Resolver/converter API compatible |
| WebFlux app | Uses reactive stack, not Servlet filter |
| Authentication context across two requests | Principal A never leaks to request B |
| High-concurrency introspection | Load/timeout/connection pool does not fail open |

Tests should execute real HTTP requests through the Spring filter chain, not just mock `SecurityContextHolder` or call controller methods directly.

## 39. Observability and operations

Log **redacted** events:

```json
{
  "event": "resource_server_authentication_result",
  "service": "orders-api",
  "route": "/api/orders/{id}",
  "result": "denied",
  "reason_category": "invalid_token",
  "introspection_duration_ms": 24,
  "correlation_id": "req-3d5b",
  "token_fingerprint": "hmac-short-controlled"
}
```

`token_fingerprint` should be used only if correlation is truly necessary, generated via HMAC/protected key, with restricted read access and retention. Never log raw Bearer tokens, AS client secrets, raw introspection responses, `Authorization` headers, or exception messages containing tokens.

Useful metrics:

- Count of requests missing Bearer tokens on protected APIs.
- Rate of malformed Bearer tokens.
- Introspection success / active false / error / timeout counts.
- Introspector p50/p95/p99 latency and connection pool usage.
- Scope/audience/tenant authorization failures.
- AS outages and fail-closed rates.
- Cache hit/miss and revocation stale window.
- Count of requests hitting unexpected chains.
- Filter invocations / duplicate filter registrations after deploys.
- Authentication/authorization error rates by service/client class (without raw token labels).

**Do not log partial credentials such as token prefixes** if they can still aid guessing or correlation. Prefer non-secret correlation IDs, event codes, and HMAC fingerprints when needed.

## 40. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Thinking the filter introspects tokens itself | Responsibility belongs to provider/introspector | Model filter → manager → provider completely |
| Building Bearer filter manually despite DSL | Prone to duplicate filters and bypass | Use `oauth2ResourceServer` |
| Checking only `active:true`, forgetting audience | Token can be misused on wrong RS | Per-RS AS contract or custom validator |
| Checking scope without checking owner | IDOR/BOLA | Business ACL/tenant check |
| Using `hasRole` for `SCOPE_` | Different authority naming | `hasAuthority("SCOPE_...")` |
| Accepting on HTTP 200 from AS | `active:false` also returns HTTP 200 | Check JSON `active` properly |
| Allowing through during AS outage | Authentication bypass | Fail closed with valid cache if policy permits |
| Treating AS 401 as revoked user token | RS credential error | Separate service errors from invalid tokens |
| Caching active indefinitely | Delayed revocation, stale metadata | TTL/invalidation |
| Keying cache by raw token alone | Cross-tenant/RS projection leak | Key by issuer/RS/tenant/policy |
| Enabling query tokens for client convenience | URL leaks bearer secrets | Keep header-only |
| Logging `Authorization` while debugging | Leaks bearer token | Structured/redacted logs |
| Assuming `permitAll` skips the filter | Filter usually runs before authorization rules | Separate chains if needed |
| Registering Servlet filter outside Spring chain | Ordering/multiple execution | Manage via SecurityFilterChain |
| Using `SecurityContext` like a permanent session | Stateless APIs need per-request auth | `SessionCreationPolicy.STATELESS` |
| Confusing Servlet filter with WebFlux filter | Reactive stack differs | `SecurityWebFilterChain` |
| Using Spring 7 converter constructor on 6.x | API version mismatch | DSL and check migration docs |
| Assuming DPoP/mTLS comes free with Bearer filter | Sender binding needs proof/cert checks | Integrate dedicated profile |
| Exposing all token attributes on `/me` | Can leak PII/tenant | Minimal response DTO |
| Trying both JWT/opaque providers by token string shape | Risk of token confusion | Explicit issuer/audience/trust routing |

## 41. Production checklist

### Filter chain and extraction

- [ ] Exactly one resource-server Bearer filter per required chain.
- [ ] `SecurityFilterChain` matchers and ordering tested for all routes.
- [ ] Use `oauth2ResourceServer().opaqueToken(...)` instead of manual token parsing.
- [ ] `DefaultBearerTokenResolver` keeps query/form tokens disabled except for approved exceptions.
- [ ] No Bearer tokens logged by proxy/Servlet/filter/exception loggers.
- [ ] CORS preflight handled before required endpoint authentication.
- [ ] No custom filter deciding which endpoints are `permitAll`.

### Authentication and introspection

- [ ] AS introspection endpoint uses HTTPS and dedicated RS credentials.
- [ ] RS checks `active`, issuer/audience/time per contract.
- [ ] Authorities from `scope` mapped properly with `SCOPE_`.
- [ ] Missing mandatory RS metadata fails closed.
- [ ] Sender-constrained tokens have dedicated proof/cert validation per spec.
- [ ] AS outages never authenticate arbitrary Bearer tokens.
- [ ] Client secrets/certificates/introspection caller credentials managed securely.
- [ ] Timeouts, retries, connection pools, circuit breakers, and cache TTLs have concrete policies.
- [ ] Caching properly partitioned by issuer, resource, tenant, and policy version.

### Authorization, operations, and testing

- [ ] HTTP/method authorization grants coarse permissions; business services check owner/tenant/ACL.
- [ ] 401/403 distinguished, no secrets returned in `WWW-Authenticate`/error bodies.
- [ ] `SecurityContextHolder` never leaks across requests or async tasks.
- [ ] Never store bearer authentication in session for stateless APIs.
- [ ] Tests exercise Bearer header → filter → introspection/provider → authorization.
- [ ] Negative tests included: invalid/expired/revoked/audience mismatch/AS timeout.
- [ ] Tests cover revocation propagation and cache freshness.
- [ ] When upgrading Spring Security 6→7, review `BearerTokenAuthenticationConverter` changes.
- [ ] On WebFlux, use reactive interfaces instead of Servlet filters.
- [ ] Privacy-preserving metrics and audits in place with zero raw tokens.

## 42. Self-check questions

**1. Is `BearerTokenAuthenticationFilter` in the Servlet stack or WebFlux?**

In the **Servlet stack**. WebFlux uses `SecurityWebFilterChain`/reactive authentication components.

**2. Does this filter call the HTTP introspection endpoint directly?**

No. It creates an authentication request; `OpaqueTokenAuthenticationProvider` and `OpaqueTokenIntrospector` handle that step.

**3. Which Authentication type does the filter create to request authentication?**

Typically `BearerTokenAuthenticationToken`, unauthenticated.

**4. When the opaque token is confirmed by the AS, what is the successful Authentication?**

Typically `BearerTokenAuthentication`, holding `OAuth2AuthenticatedPrincipal` and `GrantedAuthority` instances.

**5. With `scope="orders:read"`, what is the default authority?**

`SCOPE_orders:read`.

**6. Why does `hasRole("orders:read")` not match by default?**

`hasRole` uses a separate role-name convention; `hasAuthority("SCOPE_orders:read")` is needed for scope mapping.

**7. When a request has no Bearer token, must the filter always return 401 immediately?**

No. It normally continues the chain; the endpoint's authorization rule may require auth and return 401.

**8. Can a token with `active:true` and Billing audience be used by Orders?**

No. Orders needs an audience/resource check matching its trust contract.

**9. Are `active:true` and `orders:read` enough to read someone else's order?**

No. Owner/tenant/ACL checks are needed.

**10. Does `DefaultBearerTokenResolver` accept access tokens in the query string by default?**

No. It is disabled by default due to token leakage risks.

**11. When the AS returns HTTP 200 with `{"active":false}`, what does the RS do?**

Rejects the token. HTTP 200 only means the introspection request was processed, not that the token is active.

**12. Where does Spring Security 7 recommend customizing the resolver?**

Via the resource-server DSL or `BearerTokenAuthenticationConverter`, instead of deprecated setters on the filter.

**13. Does a successful filter save SecurityContext into HTTP session by default?**

Do not assume so. Javadoc states the filter does not save context into `SecurityContextRepository` by default; stateless APIs typically do not store bearer auth in sessions.

**14. Why might `permitAll` not skip the Bearer filter?**

The filter runs before authorization rules and may attempt to authenticate a present header. To bypass it completely, configure `SecurityFilterChain` matchers.

**15. Does an AS timeout mean the token is expired?**

No. It is an inability to verify; the RS must fail closed rather than assuming active or always reporting the token as revoked.

**16. Should `BearerTokenAuthenticationFilter` be expected to perform DPoP verification by default?**

Not by default. DPoP requires proof, `ath`, `jti`, key binding, and separate RFC 9449 checks.

**17. Why is caching introspection solely by raw token risky?**

It can leak credentials in keys and serve wrong-RS/tenant metadata; use HMAC and partition by trust context.

**18. How do you test that the filter actually extracts the token from the HTTP header?**

Send `Authorization: Bearer T` through `MockMvc`/test HTTP server with a fake/mock introspector, rather than only mocking `SecurityContext`.

**19. Can opaque token configuration be used for a token string formatted like a JWT?**

Yes. `opaqueToken` is an **introspection** strategy, not a regex inspecting token format.

**20. When upgrading to Spring Security 7, why review custom Bearer filters?**

Because resolver/details-source setters on the filter were deprecated in favor of `BearerTokenAuthenticationConverter`; the DSL remains preferred for applications.

## 43. References

- [Spring Security — BearerTokenAuthenticationFilter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): class, `OncePerRequestFilter`, constructors, entry point, failure handler, context repository.
- [Spring Security — BearerTokenAuthenticationConverter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationConverter.html): request conversion, resolver/details source, and API since Spring Security 7.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html): introspection, AS configuration, provider, authorities, and custom introspector.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/bearer-tokens.html): Bearer extraction and `DefaultBearerTokenResolver`.
- [Spring Security — OAuth 2.0 Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html): migrating from filter setters to `BearerTokenAuthenticationConverter` in Spring Security 7.
- [Spring Security — OpaqueTokenAuthenticationProvider API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html): authentication provider using introspection.
- [Spring Security — DefaultBearerTokenResolver Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html): query/form bearer token defaults.
- [Spring Security — BearerTokenAuthenticationEntryPoint Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): HTTP 401 challenge and `WWW-Authenticate`.
- [Spring Security — BearerTokenAccessDeniedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): HTTP 403/`insufficient_scope` handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer syntax, HTTP challenge, and token handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` and introspection caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant, access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation and token lifecycle.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): token replay, scope, audience, and client defenses.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof-of-possession not included in the default Bearer filter.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender constraints.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secure OAuth implementation and scope/least privilege.

> **Remember:** `BearerTokenAuthenticationFilter` is the **entry point for Bearer authentication in Spring Security Servlet**: it extracts the access token from the HTTP request, creates a `BearerTokenAuthenticationToken`, invokes `AuthenticationManager`, receives the authenticated provider result, and places `Authentication` into `SecurityContext`. For opaque access tokens, **`OpaqueTokenAuthenticationProvider` + `OpaqueTokenIntrospector` perform the actual RFC 7662 introspection**; an active token does not replace audience, scope, expiry, or tenant/owner/ACL checks. **Configure via `oauth2ResourceServer().opaqueToken(...)`**, keep header-only token extraction, handle `401/403`, timeouts, and caching safely, use `BearerTokenAuthenticationConverter` when deep customization is needed in Spring Security 7, avoid duplicate filters, and never confuse Servlet filters with WebFlux or DPoP/mTLS proof verification.
