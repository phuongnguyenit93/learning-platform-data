# Enabling the Opaque Token Resource Server

In OAuth 2.0, the **Resource Server (RS)** is the service that protects resource APIs. The Client sends an **access token** to the RS; the RS decides whether the request is accepted or not. If the access token is an **opaque token**, the token string does not have a claims format that the application can read itself to determine `scope`, `aud`, `exp`, or revocation status. Instead of decoding the token itself like JWT, the RS can call the **Authorization Server (AS)** via **token introspection** under RFC 7662.

With **Spring Boot + Spring Security**, to **enable an opaque token resource server**, we usually only need to: **(1) add the OAuth2 Resource Server dependency, (2) configure the introspection URI and credentials dedicated to the RS, (3) enable `oauth2ResourceServer(...opaqueToken(...))` when defining a custom `SecurityFilterChain`**. Spring Security then receives `Authorization: Bearer ...`, sends the token to the introspection endpoint, and, if the AS confirms the token is active, creates a principal and authorities for the authorization layer.

However, **enabling introspection is not yet a complete secure configuration**. A real-world RS must also protect audience, scope, tenant/object authorization, client credentials, TLS connections, token expiration, caching, revocation, and behavior when the AS encounters errors. This lesson belongs to the **Spring Boot configuration** chapter and the topic **“Enabling the Opaque Token Resource Server”** in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: understanding OAuth 2.0 opaque access tokens, comparing JWT and verification via introspection, and designing scope, audience, lifetime, revocation, caching, and fault-tolerance management.

> **Version scope:** The main configuration section applies to Spring Boot 3.x/Spring Security 6.x in the familiar structure; items related to builder APIs explicitly state the **Spring Security 6.5+** requirement and points to check against **Spring Security 7.x/Spring Boot 4.x**. Always choose starters/APIs appropriate for the project's **actual BOM and version**, and do not randomly mix code snippets from different versions. Most examples are based on **Servlet/Spring MVC**; WebFlux has its own reactive APIs.

## 1. Diagram: What does a Spring Boot Resource Server do?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Boot Resource Server
    participant S as Spring Security Filter Chain
    participant A as Authorization Server
    participant T as Opaque Token Store
    C->>R: GET /api/orders/123 + Authorization: Bearer AT1
    R->>S: Chuyển request qua security filters
    S->>A: POST /introspect, token=AT1 + RS credentials
    A->>T: Tra cứu trạng thái token/grant/client
    T-->>A: Active, expiration, audience, scope
    A-->>S: RFC 7662: active=true và metadata
    S->>S: Tạo Authentication / SCOPE_ authorities
    S->>S: Kiểm tra quyền endpoint và policy bổ sung
    S->>R: Principal và SecurityContext hợp lệ
    R->>R: Kiểm tra quyền tenant/object nếu cần
    R-->>C: HTTP 200, nếu tất cả điều kiện đạt
```

This is the flow when introspection succeeds. When the AS returns `active:false`, the token is not accepted. When the AS times out or returns 5xx, infrastructure errors must not be turned into `active:true`. When a token is active but lacks the required scope, Spring Security must **reject** it according to the authorization policy.

### 1.1. Role of each component

| Component | Responsibility |
|---|---|
| **OAuth Client** | Holds a valid access token per grant and sends requests to the right API |
| **Authorization Server** | Issues tokens, stores state, evaluates expiration and revocation, and returns introspection |
| **Spring Boot Resource Server** | Protects routes, receives bearer tokens, verifies via AS, and makes access decisions |
| **`BearerTokenAuthenticationFilter`** | Reads the bearer token from the request per the Spring Security Resource Server flow |
| **`OpaqueTokenIntrospector`** | Calls/interprets introspection and returns `OAuth2AuthenticatedPrincipal` when the token is confirmed |
| **`SecurityFilterChain`** | Defines which routes are public and which routes require authentication/scope |
| **Service/business layer** | Checks whether the subject has permission on a specific object, order, or tenant |
| **Token/introspection store/cache** | Manages or caches state within security limits, without extending token lifetime |

**The RS is not the Authorization Server**. Configuring `opaquetoken` only helps **verify tokens sent to the API**; it does not create `/oauth2/token`, `/oauth2/authorize`, or `/oauth2/introspect` on the Spring Boot RS. Those endpoints belong to the AS (or a separately deployed AS component).

## 2. Prerequisites

Before enabling the RS, you need:

1. A **Spring Boot Web/MVC application** serving a REST API.
2. An **operational Authorization Server** providing an RFC 7662-compliant introspection endpoint.
3. **Dedicated credentials for the Resource Server** issued by the AS to authenticate during introspection (for example `client_id` and `client_secret`; the exact authentication method depends on the AS).
4. **Sample access tokens issued by the AS itself**, with scope/audience for testing.
5. **TLS trust and networking** from the RS to the AS; do not use plaintext HTTP over untrusted networks.
6. **Concrete authorization policies**: which routes require `orders:read`, which routes require `orders:write`, which audience is allowed, and who checks object/tenant permissions.

**Do not use a user's password as an introspection credential.** The RS's `client-id/client-secret` is used to **authenticate the RS to the AS**, which is different from the user's access token and different from the frontend application's client credentials.

### 2.1. Example conventions

| Example value | Meaning |
|---|---|
| `https://auth.example.test/oauth2/introspect` | Introspection endpoint on the AS side |
| `orders-api` | Allowed audience on the Orders RS |
| `orders-rs` | Dedicated Client ID of the RS used to call introspection |
| `orders:read` | Scope allowed to read orders |
| `orders:write` | Scope allowed to modify orders |
| `AT-opaque-example` | **Mock** bearer access token string |
| `/api/orders/{id}` | Protected API |

All credentials/hostnames under `example.test` are **placeholders**; do not copy them into production.

## 3. Step 1: Add the OAuth 2.0 Resource Server dependency

For a **Spring Boot 3.x** project managing dependencies via the Spring Boot BOM, add the starters:

### 3.1. Maven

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

### 3.2. Gradle (Groovy DSL)

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

There is no need to add a JWT decoder to **use introspection for an opaque Bearer AT**. If the project also has JWT support, define **a clear token validation strategy** for each filter chain, avoiding guessing the token type based on the token string's shape.

**Spring Boot 4 note:** some starters are reorganized across release lines; dependency names and BOMs must be checked against the Spring Boot 4 documentation matching the project. **Do not copy a Boot 3.x `pom.xml` verbatim to Boot 4.x** and manually bump the Spring Security version. The opaque-token properties in the following sections remain the core configuration points of Spring Boot OAuth2 Resource Server according to current documentation.

### 3.3. Dependency roles

| Component | Why it is needed |
|---|---|
| Spring Web/MVC | REST controllers and HTTP routing in a Servlet application |
| Spring Security Resource Server | Bearer token extraction, authentication flow, opaque introspection |
| Spring Security configuration | `SecurityFilterChain`, `authorizeHttpRequests`, and 401/403 response mechanism |
| Spring Security Test | Mocking an authenticated opaque principal and testing authorization |
| Spring Boot Actuator (optional) | Health/metrics; requires its own security policy for endpoints |

**WebFlux** uses `SecurityWebFilterChain` and `ReactiveOpaqueTokenIntrospector`; do not bring Servlet `HttpSecurity`/`SecurityFilterChain` directly into a reactive stack.

## 4. Step 2: Declare `application.yml`

Three key properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

**This is Spring Boot's `opaquetoken` syntax**, written as one word in configuration: do not use `opaque-token`, and do not declare `jwt.issuer-uri` as a replacement for introspection.

### 4.1. Meaning of each property

| Property | Role | What can happen if wrong |
|---|---|---|
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | AS address the RS calls to verify the AT | 404/connection error, calling the wrong endpoint, timeout |
| `...opaquetoken.client-id` | RS client/caller name registered with the AS | AS returns 401/`invalid_client` to the RS |
| `...opaquetoken.client-secret` | Credential authenticating the RS to the introspection endpoint | AS rejects the call or credential leaks if logged |

**Do not put the real `client-secret` directly into Git**. Use a secret manager, volume secret, or environment injection appropriate for your infrastructure; restrict the process's secret read permissions and prevent the secret from appearing in crash reports, actuator `/env`, or debug logs.

### 4.2. Equivalent `application.properties` can be used

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

In local environments, provide mock environment variables for a test AS; in staging/production, provide credentials authorized by the AS with proper introspection permissions.

### 4.3. Do not use JWT's `issuer-uri` to replace introspection

| Spring Boot mode | Main property | Common verification mechanism |
|---|---|---|
| **Opaque introspection** | `resourceserver.opaquetoken.introspection-uri` | RS calls AS via RFC 7662 |
| **JWT validation** | `resourceserver.jwt.issuer-uri` or `jwk-set-uri` | RS verifies JWT signature/claims |

A JWT string **can also be sent through introspection** if the system intentionally configures opaque validation; the Spring Security opaque flow **does not require the string to look opaque**. The decision on the trust method lies in the AS–RS configuration, not in the number of dots in the token.

## 5. Step 3: Enable `SecurityFilterChain`

If the application has not declared its own security chain, Spring Boot can auto-configure the Resource Server when the dependencies/properties match. However, a real-world application should **explicitly define routes and scopes**.

Example for Servlet API using **Spring Security 6.x** with the corresponding filter-chain DSL structure:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ phù hợp với REST API thuần bearer, không xác thực bằng cookie.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Meaning of the key lines:**

1. `SecurityFilterChain` replaces the default policy, so you must **define all endpoints that need protection yourself**.
2. `sessionCreationPolicy(STATELESS)` suits a Bearer-only REST API, avoiding reliance on HTTP sessions to authenticate requests.
3. `csrf(disable)` is **only valid if the API truly does not rely on cookies/browser ambient credentials**. For web apps/BFFs with session cookies, CSRF must be evaluated and protected; do not disable it out of habit.
4. `permitAll` is only for approved health endpoints. If you do not have Actuator or do not want health public, change the route/policy accordingly.
5. `hasAuthority("SCOPE_orders:read")` checks the authority converted by Spring from the introspection scope metadata.
6. `anyRequest().denyAll()` **fails closed** for undeclared routes; review it when adding new endpoints.
7. `opaqueToken(Customizer.withDefaults())` enables the opaque token branch, using the introspector from Boot configuration or a specified bean.

**Common mistake:** Adding a custom `SecurityFilterChain` that only calls `authorizeHttpRequests` while **forgetting `oauth2ResourceServer(...opaqueToken(...))`**, causing Bearer tokens not to be processed through the expected introspection path.

### 5.1. Case where you only need to require authentication on all routes

Minimal example, **not recommended as a replacement for a full scope policy**:

```java
@Bean
SecurityFilterChain simpleChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

This is an **authentication-only** configuration. It does not guarantee that the token has the right audience, scope, or object permissions. In a teaching/learning context, it can be used to verify introspection integration first, after which adding a policy like section 5 is mandatory.

### 5.2. Why not force `@EnableWebSecurity` into every project?

`@EnableWebSecurity` helps illustrate Servlet configuration clearly, but Spring Boot already has Security auto-configuration. What matters is **that the filter chain is active and the matchers are correct**, not the number of annotations. With multiple chains, you need to understand `@Order`, `securityMatcher`, and how a request selects a chain; if an overly broad chain is placed earlier, it can prevent another chain from being applied.

## 6. Step 4: Send a request with `Authorization: Bearer`

The client obtains an AT from the AS according to the appropriate OAuth grant (Authorization Code + PKCE, client credentials, ...). Then it calls the RS:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-opaque-example
Accept: application/json
```

Spring Security processes the bearer credential from the request; it does not need to know whether `AT-opaque-example` has a JWT structure or not. **Do not pass an RT in `Authorization` to call the RS**; the RT is sent to the AS token endpoint under the refresh grant.

### 6.1. Introspection request from RS to AS

A typical call:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT-opaque-example&token_type_hint=access_token
```

**Do not log this request verbatim.** It contains both the Bearer AT to be checked in the form body and the RS's credentials for the AS in the header. In practice, an AS profile may have an introspection authentication mechanism other than Basic; you must follow the registered contract and the chosen Spring introspector mechanism.

### 6.2. Sample introspection response

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461200,
  "exp": 1796461800
}
```

In RFC 7662, **`active` is a required field**, while `client_id`, `scope`, `sub`, `aud`, `iat`, and `exp` are optional metadata per the standard. However, **if the Orders API needs audience/scope for authorization**, the AS–RS contract must require/guarantee those fields and the RS must **reject when they are missing**.

### 6.3. Spring creates Authentication and authorities

When introspection is accepted, Spring Security typically places a `BearerTokenAuthentication` containing an `OAuth2AuthenticatedPrincipal` into `SecurityContext`. The scope metadata:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

is mapped to:

```text
SCOPE_orders:read
SCOPE_orders:write
```

**Do not check `hasRole("orders:read")` by default**, because the role prefix `ROLE_` differs from the scope authority prefix `SCOPE_`. If the AS returns scopes in a different format or custom authorities, a compatible converter and clear tests are needed.

## 7. A controller reading the authenticated principal

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {

    @GetMapping("/api/me")
    public Map<String, String> me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of("subject", principal.getName());
    }
}
```

**Note:** The filter chain in section 5 uses `denyAll` for undeclared routes; for `/api/me` to work, you must add the rule:

```java
.requestMatchers(HttpMethod.GET, "/api/me").authenticated()
```

before `.anyRequest().denyAll()`. The controller only illustrates how to read the principal; `principal.getName()` usually relies on `sub` when published by the AS. **Do not return all of `principal.getAttributes()` to the client**: introspection may contain internal metadata or unnecessary personal information.

### 7.1. Object/tenant checks at the business layer

Even when `GET /api/orders/123` has `SCOPE_orders:read`, reading **just any** order cannot yet be allowed. The service needs to check the principal's subject/tenant:

```text
canReadOrder(principal, orderId):
    require principal authenticated by trusted AS
    require SCOPE_orders:read
    load order with tenant and owner metadata
    require principal.tenant_id matches order.tenant_id
    require subject has object-level permission
    otherwise deny
```

Do not use `scope` as a substitute for resource ownership or tenant boundaries. **Successful authentication is different from object-level authorization**.

## 8. Configuring audience: a part that should not be skipped

**RFC 7662 introspection returning `active:true` does not automatically mean the token is intended for the Orders API**. An AT can be active for the AS yet issued to call `payments-api`. If the RS only checks `active` and a generic authority, a token from another service could be misused on the wrong resource.

### 8.1. Why simply enabling `opaqueToken()` is not enough

Spring Security provides introspection and scope/authority mapping; **resource-specific audience enforcement must be explicitly defined by the application's contract and configuration**. Do not assume a starter knows the audience of every API.

For example:

```json
{
  "active": true,
  "aud": "payments-api",
  "scope": "orders:read",
  "client_id": "payments-client",
  "exp": 1796461800
}
```

The token above has the `orders:read` scope but the wrong `aud`. **The Orders API must reject it** even though `active:true` and the corresponding authority exist.

### 8.2. An `OpaqueTokenIntrospector` bean that checks audience

Example for **Spring Security 6.5+ or 7.x** having the `SpringOpaqueTokenIntrospector.withIntrospectionUri` builder. This pattern uses the same three declared Boot properties, delegates `active` verification to Spring, and then **adds an audience guard**.

```java
package com.example.orders.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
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
            var principal = delegate.introspect(token);
            Object aud = principal.getAttribute("aud");

            boolean audienceAllowed =
                    "orders-api".equals(aud)
                    || (aud instanceof Collection<?> values
                        && values.contains("orders-api"));

            if (!audienceAllowed) {
                // Không đưa raw token hoặc giá trị aud vào exception.
                throw new BadOpaqueTokenException("invalid_token");
            }
            return principal;
        };
    }
}
```

**This is a minimal guard example**, not a universal library for every AS. If the AS returns `aud` in another form, a **tested contract and parser** are needed; do not skip the check just because the field is missing. An RS with multiple resource audiences can use an allowlist tied to **request routes** or individual security chains, rather than a fixed constant.

**Important regarding auto-configuration:** When an `OpaqueTokenIntrospector` bean is defined, Spring Boot will use that bean instead of the default auto-configured introspector. **The custom bean must perform actual delegated introspection**, not merely construct a principal from unverified token values or HTTP headers. If the DSL specifies `.introspector(custom)`, it also overrides the introspector configuration.

### 8.3. Why not blindly assume `client_id` is the audience?

`client_id` identifies the client to which the token was issued; `aud` identifies the resource allowed to receive the token. One client can be issued ATs for multiple resources, and one resource can accept tokens from multiple valid clients.

```text
client_id = orders-portal
aud       = payments-api
```

**You cannot infer `aud=orders-api` from `client_id=orders-portal`**. If the AS does not support audience in the introspection response, an equivalent trust mechanism defined by the AS is required, such as token resource binding via separate profiles/endpoints; do not use a client-supplied hostname as proof.

## 9. Scope and method security

Spring Security typically maps introspection scopes to authorities with the `SCOPE_` prefix. There are two places for enforcement:

1. **Filter-chain authorization:** specific routes/methods use `hasAuthority("SCOPE_...")`.
2. **Method-level authorization:** annotate critical business methods to avoid relying solely on a single URL matcher.

### 9.1. Enabling method security

```java
package com.example.orders.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

Then:

```java
import org.springframework.security.access.prepost.PreAuthorize;

public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public void readOrder(String orderId) {
        // Luồng nghiệp vụ; vẫn phải kiểm tra owner/tenant của orderId.
    }
}
```

The class snippet **illustrates how to annotate**; in real usage, the service must be Spring-managed (`@Service` or an equivalent bean) and the method-security proxy must be applied. If a method is called directly internally on the same instance (self-invocation), verify whether the proxy mechanism enforces the annotation.

### 9.2. Do not treat scope as object permission

| Input | Filter/method security | Service authorization |
|---|---|---|
| AT has `orders:read` | Passes the read scope step | Only allows reading orders matching the right tenant/permissions |
| AT only has `orders:read`, calls POST | 403 due to missing `orders:write` | Operation is not executed |
| AT has `orders:write`, but subject is locked | Scope may pass | Subject/client/grant policy must block |
| AT has right scope but wrong `aud` | **Rejected before** the business layer | Returns no data |
| AT has right scope/audience but different owner | Authentication valid | 403 or 404 per anti-enumeration policy |

Spring Security does not automatically know which tenant `orders/123` belongs to. Services/controllers must use domain data and the verified authenticated subject.

## 10. RFC 7662 response: which fields are needed?

The AS may return metadata:

| Field | RFC 7662 | How the RS should use it |
|---|---|---|
| `active` | Required in introspection response | Token is valid according to the AS at the time of inspection |
| `scope` | Optional | Application permissions, mapped to `SCOPE_...`; reject if the scope required for the endpoint is missing |
| `client_id` | Optional | Apply client policy when needed; does not replace audience |
| `username` | Optional | Do not use as the principal by default unless needed |
| `token_type` | Optional | Token presentation/profile; check when required by contract |
| `exp` | Optional | Expiration boundary, especially with positive caching |
| `iat` | Optional | Audit, token age policy if needed; does not replace `exp` |
| `nbf` | Optional | Not-before if provided and required by profile |
| `sub` | Optional | User/subject identity for object-level access |
| `aud` | Optional | **Must be present or have an equivalent trusted source if the RS requires audience** |
| `iss` | Optional | Issuer context if required by the AS/RS contract |
| `cnf` | Profile-specific | DPoP/mTLS sender-bound token if implemented |

**`active:true` is not synonymous with sufficient permission.** The goal is to verify “whether the token is valid and allowed to be used **at this API, for this operation, with this subject**”.

### 10.1. Disabled accounts and revoked grants

The AS needs to determine `active` based on the token record **and current grant status** per policy: `exp`, revoked state, disabled grant/session/client, security epoch, etc. If the AS returns `active:true` for a revoked token due to replica lag, the Spring RS may still rely on the stale result. This is an AS consistency/contract issue, not a bug where “Spring cannot decode the opaque token”.

## 11. Which verification mechanisms does Spring actually perform?

**Default opaque mode** in Spring Security:

1. Reads the Bearer token from the request via the filter.
2. Uses the corresponding `OpaqueTokenIntrospector`.
3. Sends the token to the introspection endpoint with the configured credentials.
4. Determines from the response whether the token is active.
5. Creates an `Authentication` containing the principal and mapped authorities.
6. Enforces the declared URL/method authorization.

**Do not assume the system automatically does more**:

- Enforcing `aud=orders-api` if no audience policy is configured.
- Checking tenant/object permissions in the business database.
- Binding the token to a device IP.
- Enforcing DPoP proof or mTLS client certificates solely from the three `opaquetoken` properties.
- Revoking all tokens of a grant when the client secret changes.
- Caching introspection results according to a defined revocation SLO.
- Returning a standardized HTTP 503 when the AS times out across every version/configuration.

Those are policies that must be actively designed and tested.

## 12. Customizing the introspector: when should you do it?

The Spring Boot default introspector is usually sufficient for basic token verification. A custom bean is needed when:

- **Audience validation** differs from the default configuration.
- Adding checks for `tenant_id` or required claims per contract.
- Normalizing AS-specific scopes/authorities.
- Adjusting transport timeout/TLS/mTLS/proxy and error classification.
- Adding caching **with revocation/expiration constraints**.
- Distinguishing multiple issuers/ASs that are **clearly defined and have trust isolation**.

Do not customize the introspector to “parse the token yourself”, “trust the token if the AS is unreachable”, or “recover JWT claims” based on intuition.

### 12.1. Bean and DSL precedence order

| Configuration method | Effect |
|---|---|
| Only declaring `application.yml` + starter | Boot creates an appropriate introspector when no other bean exists |
| Adding `SecurityFilterChain` with `opaqueToken(Customizer.withDefaults())` | Uses the opaque branch and available introspector |
| Creating `@Bean OpaqueTokenIntrospector` | Replaces the auto-configured introspector per bean policy |
| Specifying `.introspector(custom)` in the DSL | Selects an explicit introspector in the opaque branch configuration |
| Specifying URI/credentials in the DSL | Can override the corresponding property configuration |

**A project with multiple `OpaqueTokenIntrospector` beans must resolve bean selection explicitly**; do not leave ambiguity that causes startup failure or uses the wrong AS.

### 12.2. For Spring Security older than 6.5

`SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build()` is a builder marked in the API documentation as introduced in **6.5**. If the project is on **6.0–6.4**, do not copy the new builder and think the compile error is due to missing Spring Boot configuration. Use **Boot auto-configuration via properties** (no builder needed), or check the introspector API supported by that version.

When using Spring Security 7, the builder also instructs passing **client ID/secret in non-URL-encoded form**, letting the framework perform appropriate encoding. Do not double-encode credentials before passing them to the builder.

## 13. Timeouts, AS errors, and fail-closed

### 13.1. If the AS responds `active:false`

```json
{"active": false}
```

The RS must reject the request. The cause may be that the token does not exist, is expired, is revoked, or the AS intentionally does not disclose status to the caller; there is no need to reveal details in public errors. With the Bearer flow, **401/`invalid_token` when appropriate** is the expected result.

### 13.2. If the AS returns an HTTP error or times out

```text
Spring RS -> AS introspection:
  TCP connection timeout
  TLS validation error
  HTTP 401 do credential RS sai
  HTTP 429 rate limit
  HTTP 500/503 unavailable
  Malformed introspection response
```

These cases are **not the same as a verified `active:false`**. When the RS does not have a valid, trusted token result, it must **fail closed**: do not execute the business request. Regarding the API contract, you may want to return `503 Service Unavailable` when a dependency fails, rather than marking the user token invalid.

**Important:** Do not assume every Spring Security version automatically distinguishes 401/503 exactly as your API contract desires. Exception translation of the authentication filter/provider must be **tested in practice**; if 503 classification is needed, customize failure handling/entry points at the **security filter layer**, not only `@ControllerAdvice` (exceptions may occur before the controller).

### 13.3. Do not use `catch (Exception) -> permitAll`

Antipattern:

```text
try:
    introspect(token)
catch:
    return Principal("trusted-user")  # NGUY HIỂM
```

An AS error **does not prove the token is active**. Without an unexpired cache entry under an approved policy, the RS must reject and return an appropriate error. Do not disable the filter chain or switch to `anyRequest().permitAll()` just to maintain availability.

### 13.4. Connection/read timeouts and retry budget

Spring Security documentation notes default timeouts for the introspection client in some implementations; **do not rely on defaults** to meet latency SLOs. Design:

- Measure `introspection_latency_p95/p99`.
- Choose connection/read timeouts according to the API budget and actual RTT.
- Retry with bounded backoff only when safe and sufficient deadline remains.
- Prevent retry storms during AS outages; consider bulkheads/circuit breakers.
- Do not log raw `Authorization`, tokens in the form body, or client secrets on errors.
- Distinguish `invalid_token` from `AS_UNAVAILABLE` in metrics.

To tune transport precisely, check the API of `SpringOpaqueTokenIntrospector` / `RestClientOpaqueTokenIntrospector` and the REST client configuration of the version in use. This is not something solved by increasing `expires_in` or extending tokens at the RS.

## 14. Is introspection caching safe?

**A typical opaque resource server calls AS introspection for requests without a verified result**, and Spring Security's default configuration should not be assumed to already include a **distributed positive cache compliant with revocation SLOs**. If implementing a custom cache, it is a **security architecture decision**:

| Concern | Needs design |
|---|---|
| Cache key | Token fingerprint/HMAC + issuer/AS + resource/audience/policy context |
| Cache value | Only metadata needed for verification; do not store raw token in key |
| Positive TTL | Must not exceed token `exp`; bounded by revocation policy |
| Negative caching | Very cautious: AS/replicas may lag after issuance |
| Revocation | Event invalidation and finite TTL; measure revocation-to-denial |
| Multi-instance/region | Consistency/timing; protect against stale `active:true` |
| Failover | Do not use expired positive cache entries when AS is unavailable |
| DPoP/mTLS | Cached token metadata **does not replace** checking the proof/cert on new requests |

### 14.1. Conservative TTL formula

```text
positive_cache_ttl_seconds =
    min(configured_positive_ttl_seconds,
        max(0, exp_epoch_seconds - now_epoch_seconds))
```

For example, if the token has 4 seconds left until `exp` and the cache policy is 15 seconds: **do not cache active for 15 seconds**. Only use at most the remaining time and account for clock skew/required metadata. If the introspection response has no `exp`, the cache policy must have very strict rules or reject cases lacking sufficient lifetime proof per the API contract.

### 14.2. Revocation-to-denial

```mermaid
sequenceDiagram
    participant R as Resource Server
    participant C as Introspection Cache
    participant A as Authorization Server
    Note over R: AT1 trước đó active=true
    R->>C: positive cache hit
    A->>A: revoke AT1
    Note over C: cache positive có thể còn TTL
    R->>C: request mới với AT1
    C-->>R: stale active=true nếu chưa invalidate
    R->>A: introspection sau TTL / invalidation
    A-->>R: active=false
    Note over R: Từ chối AT1, đo revocation-to-denial
```

**Revocation at the AS does not guarantee immediate blocking at the RS if positive caching exists**. Set and measure revocation SLOs along the actual request path. Do not claim “opaque tokens revoke instantaneously” while ignoring TTL/replication.

## 15. Distinguishing tokens, grants, and client credentials

| Type | Who holds it? | Where is it used? |
|---|---|---|
| **Access token** | OAuth client | Calls RS via `Authorization: Bearer ...` or token-bound profile |
| **Refresh token** | Authorized client/token manager | Calls AS token endpoint to request a new AT |
| **Introspection client ID/secret** | Resource Server | RS authenticates with AS introspection endpoint |
| **Client credentials for client_credentials grant** | Confidential OAuth client | Calls AS token endpoint to request an AT |
| **RS service identity** | RS/gateway/mTLS mesh | Authenticates RS/internal hops per architecture |

**Sharing one secret across frontend clients, backend clients, and RS introspection** increases the blast radius if one component is compromised. The AS should issue RS credentials with least privilege, **allowed to introspect only the necessary token/resource types**, with a separate rotation lifecycle.

### 15.1. Protecting secrets and TLS

- Always use **HTTPS with verified AS certificates** in trusted environments.
- Never put an introspection endpoint URL containing tokens/secrets in a query string.
- Never log raw form `token=...` or `Authorization: Basic ...`.
- Protect env vars/Kubernetes Secrets/secret managers with proper permissions; secrets can leak via process dumps or Actuator configuration if mismanaged.
- Have a procedure to rotate RS introspection credentials **without breaking introspection permissions across all nodes simultaneously**.
- Ensure outbound network from the RS can only call the right AS endpoint; never take `introspection-uri` from user HTTP requests.
- When the AS requires mTLS/private_key_jwt instead of Basic, a suitable connector/introspector transport is needed; do not assume the three default properties automatically support every authentication method.

## 16. Token binding: DPoP/mTLS is not automatically enabled by `opaquetoken`

**The three `opaquetoken` properties only configure introspection**. For sender-constrained tokens, the RS must also verify possession of the key or certificate:

| Token profile | Commonly seen value | Additional steps required |
|---|---|---|
| Bearer opaque | `Authorization: Bearer AT` | Introspection + aud/scope/exp/object policy |
| DPoP-bound opaque (RFC 9449) | `Authorization: DPoP AT` + `DPoP` proof | Signature/JWK, `cnf.jkt`, `htm`/`htu`/`iat`/`jti`/`ath`/nonce per profile |
| mTLS-bound opaque (RFC 8705) | May still be `Authorization: Bearer AT` | Client TLS cert, `cnf["x5t#S256"]`, and channel trust |

**Do not assume the default Spring Security opaque starter automatically enforces DPoP/mTLS token binding**. Depending on version/architecture, specific framework support or verification at the gateway/RS via a well-designed integration is required. Do not downgrade a DPoP-bound token to plain bearer because the parser does not yet support proofs.

### 16.1. Controls at the gateway

If TLS terminates at the gateway, the backend does not directly see the client certificate. Never trust a header like `X-Client-Cert` set by an Internet client; only trust information verified by the gateway, transmitted over an authenticated internal channel, and block gateway bypass. With DPoP, `htu` must match the external URI under trusted canonicalization, not rely on a spoofable client host header.

## 17. How does enabling an opaque token Resource Server on WebFlux differ?

The `spring.security.oauth2.resourceserver.opaquetoken.*` properties serve a similar purpose on Servlet and reactive stacks, but the code is **typed differently**:

| Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `BearerTokenAuthenticationFilter` in Servlet pipeline | Reactive authentication WebFilter pipeline |
| `@EnableWebSecurity` | `@EnableWebFluxSecurity` |

Illustrative Reactive configuration example:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

**This code only demonstrates how to enable authentication in WebFlux**; it does not yet enforce scope/audience. If the project is Spring MVC, do not add `ServerHttpSecurity` and expect the two security stacks to work together automatically. When writing a reactive custom introspector, you must use `ReactiveOpaqueTokenIntrospector` and the proper asynchronous model without blocking the event loop with synchronous I/O.

## 18. Quick testing with cURL

After starting the application with a test AS where introspection credentials are registered, run:

### 18.1. Without an access token

```bash
curl -i https://orders.example.test/api/orders/123
```

Expected: **401 Unauthorized** when the route is protected, unless matchers are configured otherwise. The response may include `WWW-Authenticate: Bearer` per RFC 6750.

### 18.2. With a valid access token

```bash
curl -i \
  -H 'Authorization: Bearer <VALID_OPAQUE_AT_FOR_ORDERS_API>' \
  https://orders.example.test/api/orders/123
```

Expected: only allowed when the token is **active**, has the right audience/scope, and the business object and route are permitted. Note that a valid test token must be issued by a **real test AS** or set up via a controlled stub; the placeholder above is not a usable token.

### 18.3. Invalid or revoked token

```bash
curl -i \
  -H 'Authorization: Bearer <INVALID_OR_REVOKED_TEST_AT>' \
  https://orders.example.test/api/orders/123
```

Expected: cannot enter the controller, typically returning **401** when introspection confirms inactive.

### 18.4. Active token missing scope

```bash
curl -i \
  -H 'Authorization: Bearer <ACTIVE_READ_ONLY_TEST_AT>' \
  -X POST https://orders.example.test/api/orders
```

Expected: **403 Forbidden** if the endpoint requires `SCOPE_orders:write` and the token only has `orders:read`. If the POST endpoint also requires a body, the test harness should provide a valid body so a 400 validation error is not confused with an authorization error.

### 18.5. Do not put real tokens into shared documentation

- Do not attach raw `curl -v`/HAR containing Authorization headers to tickets, logs, or chats.
- Do not put tokens in URL queries; only use Bearer headers when the profile allows.
- If test evidence is needed, use **fake/canary credentials**, request IDs, and expected HTTP statuses.
- Do not use production tokens to demonstrate security incidents.

## 19. Testing authorization with `spring-security-test`

Spring Security Test provides the `opaqueToken()` request post-processor to **mock an authenticated opaque principal** in MVC tests. This is a fast way to check routes/authorities, but it **does not perform real HTTP introspection**: it skips calling the AS.

### 19.1. Example testing scope rules on MockMvc

```java
package com.example.orders.api;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://as.example.test/introspect",
    "spring.security.oauth2.resourceserver.opaquetoken.client-id=test-rs",
    "spring.security.oauth2.resourceserver.opaquetoken.client-secret=fake-only-for-tests"
})
@AutoConfigureMockMvc
class OrdersSecurityTest {

    @Autowired
    private MockMvc mvc;

    @Test
    void requestWithoutTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingWriteScopeIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Explanation of test boundaries:**

- Mocked an authenticated token to check route authorization; **does not prove the AS actually returned `active:true`**.
- The test assumes corresponding controllers/mappings and the security configuration from section 5 exist.
- If the code uses `@EnableMethodSecurity`, add separate service/controller tests for those annotations.
- `@SpringBootTest` loads the full context; dependencies and auto-configuration may differ between Boot 3/4, requiring test imports to be adjusted per version.

### 19.2. What MockMvc `opaqueToken()` does not test

| Item | Does `opaqueToken()` mock prove it? |
|---|---|
| `GET` route requires `SCOPE_orders:read` | **Yes**, when using matching mock authorities |
| `POST` route missing `SCOPE_orders:write` must return 403 | **Yes**, when controller/rules are right |
| AS introspection URL/credentials are right | **No** |
| AS returning `active:false` is rejected by Spring | **No** |
| Lost connection to AS fails closed | **No** |
| Custom audience introspector actually runs on AS response | **No**, if mock bypasses authentication |
| RS cache obeys expiration/revocation SLO | **No** |
| DPoP/mTLS proof is verified | **No** |

Therefore, there must also be **integration tests over the real HTTP path**, not just fake authority tests.

## 20. Integration testing with an AS stub

An HTTP mock server (such as WireMock or MockWebServer in the test environment) can act as the introspection endpoint. Configure `application-test.yml` to point to a **loopback/test network endpoint**, never using production credentials.

### 20.1. Stub active response

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "exp": 1893456000
}
```

Scenario: client sends a test AT, the stub receives **POST form `token=...`** with test Basic credentials, the Spring introspector accepts it, and the GET route can succeed if the domain policy also passes.

### 20.2. Stub inactive response

```json
{"active": false}
```

Scenario: the same request must be rejected at the authentication layer. The test ensures the controller is not invoked.

### 20.3. Stub wrong audience response

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "payments-api",
  "exp": 1893456000
}
```

Expected: the **audience-checking introspector** from section 8 rejects it. This is an important test to prevent token substitution vulnerabilities, since `active:true` and the right scope are not enough.

### 20.4. Stub outage/timeout

Return 500/503/429, delay the response past the timeout, or return malformed schema JSON. Expected:

- The request **must not reach the controller** without an unexpired trusted token result.
- Do not log raw AT/RS client secret from HTTP error objects.
- Metrics distinguish AS outage from inactive token.
- The HTTP status returned to the client follows the **configured/tested error handling contract**, without assuming Spring always uses 503 by default.

### 20.5. Testing the real pipeline

```mermaid
flowchart LR
    T[Integration Test] --> H[Spring Security HTTP Filter]
    H --> I[OpaqueTokenIntrospector]
    I --> M[Mock Introspection Server]
    M --> I
    I --> G[Audience and Scope Guards]
    G --> C[Controller / Service]
    T --> O[Assert HTTP status, no token leakage]
```

Do not mock `OpaqueTokenIntrospector` in integration tests meant for introspection; if mocked from the start, you cannot catch `client-id`/`client-secret`/URI configuration errors or response parser bugs.

## 21. Debugging and troubleshooting by symptom

| Symptom | Common cause | Check direction |
|---|---|---|
| API returns 401 despite having a token | AT inactive/expired/revoked, wrong AS, wrong header | Verify token at test AS, right `Authorization`, request ID |
| 401 when calling introspection | **RS-to-AS** credentials wrong or lacking permission | `client-id`/`client-secret`, AS client auth policy |
| 403 when using an active AT | Missing `SCOPE_...` or domain permission | Scope from AS, authority mapping, matchers/method security |
| 404 because API does not exist | Undeclared route/controller | Do not confuse with a token error |
| All APIs accessible without AT | Filter chain does not protect routes, `permitAll`, or wrong matcher | Dump security chain via safe diagnostics, check order |
| `opaqueToken()` does not work | Missing starter, confused with JWT config, custom chain omitted opaque branch | Dependency tree, active properties, filter chain |
| Startup fails due to missing credentials | Env var not injected | Secret manager/env mapping, exact property names |
| SSL handshake error | Wrong certificate/TLS trust/hostname | Truststore, CA, SAN/hostname, mTLS requirements |
| High AS latency slows requests | Every request needs introspection or AS overloaded | Timeout budget, AS p99, approved caching |
| Invalid token right after AS issuance | Replica lag, wrong issuer, AS store not synced | Read-after-write, token state consistency |
| Token for Payments still works on Orders | RS does not check `aud` | Add audience guard and negative tests |
| AT with right scope can read another tenant | Missing object-level authorization | Check service owner/tenant ACL |
| Exception contains raw token | Logger records request/HTTP config | Redact by allowlist, test APM/tracing |
| Wrong 401/503 on AS timeout | Error translation lacks classification | Test security filter exception handling |
| `SCOPE_orders:read` missing | AS returns `scope` off-contract or custom converter wrong | Check response shape and mapper |
| Rotating AS credentials breaks all RS nodes | No overlap/canary or skewed rollout | Manage rotation/secret versions |
| Revoked AT still allowed by RS | Positive cache or replica lag | Measure revocation-to-denial, invalidation/TTL |

### 21.1. Distinguishing 401 from user token vs 401 from AS

```text
Client -> RS -> AS introspection
               AS HTTP 200 {"active":false} -> Token bị từ chối.
               AS HTTP 401                -> Caller RS chưa được xác thực.
               AS HTTP 503                -> Introspection service lỗi.
```

Do not log “User token invalid” just because the AS returned **HTTP 401 to the introspection caller**. This causes logout storms and masks client-secret rotation failures.

### 21.2. Scoping health checks properly

`/actuator/health` returning 200 **does not prove** a real bearer request will introspect successfully. You may need an additional synthetic probe using test credentials and a protected endpoint in a controlled environment. Avoid putting Bearer tokens/Basic credentials in health responses, actuator `/env`, `/configprops`, or logs.

## 22. Advanced configuration and production-readiness

### 22.1. Multiple ASs / issuers

If an RS accepts tokens from multiple ASs, **do not accept a client-supplied issuer and call the corresponding introspection URI**. That can create SSRF or trust an unauthorized AS. You need an **allowlisted trust registry** with clear issuer/resource policies, distinct credentials, and no cross-issuer token confusion.

### 22.2. Rate limiting and backpressure

An invalid bearer request can still trigger an introspection call. If an attacker sends a flood of fake tokens, the AS and RS can be overloaded. Apply:

- Rate limiting/abuse controls at the gateway and RS.
- Timeouts, bounded concurrency, and connection pooling for the HTTP client.
- Dependency circuit breakers, without switching to allow-all.
- **Very cautious** bounded negative caching when AS issuance has replication lag.
- AS-side quotas and log codes that do not contain raw tokens.

### 22.3. CORS, CSRF, and cookies

**CORS does not authenticate Bearer tokens**; it is a browser access policy. If the API allows direct browser calls, only configure allowed origins, methods, and headers as needed. Do not treat `Access-Control-Allow-Origin: *` as an OAuth solution.

**CSRF:** A stateless REST API authenticating **solely via an explicitly attached bearer token in a header** has a different threat model from a BFF using cookies. `csrf.disable()` is only an option **after verifying** there are no cookie/browser ambient credential flows needing CSRF protection.

### 22.4. Environments and secret injection

| Environment | Expectation |
|---|---|
| Local | AS stub/test IdP, fake credentials, no production tokens |
| CI | Inject short-lived test secrets, do not echo env, test redaction |
| Staging | Production-like TLS/AS endpoint, load/revocation tests |
| Production | Secret manager, access audit, credential rotation, no debug headers |

Do not bake `OAUTH2_RS_INTROSPECTION_CLIENT_SECRET` into a Docker image or a committed `application.yml` file. Runtime configuration must verify that the secret is actually supplied and does not appear in actuator/logging endpoints.

## 23. Orders API architecture example

The Orders API is deployed with:

- **Spring Boot Resource Server:** receives opaque ATs.
- **Authorization Server:** issues ATs and provides RFC 7662 introspection.
- **OAuth client:** Orders Portal obtains ATs via Authorization Code + PKCE, or a backend worker obtains ATs via `client_credentials` as appropriate.
- **Orders DB:** holds orders tied to tenant/owner; does not hold raw access tokens to make authorization decisions.
- **Gateway:** TLS termination, rate limiting, does not log `Authorization`.

### 23.1. An order read request

```text
1. Client gửi GET /api/orders/123 với Bearer AT1.
2. Spring Security nhận AT1 và gọi AS /introspect.
3. AS xác nhận active=true, aud=orders-api, scope=orders:read.
4. Custom audience guard xác nhận aud đúng Orders.
5. Filter-chain rule xác nhận SCOPE_orders:read.
6. OrderService kiểm tra subject/tenant có quyền đọc #123.
7. API trả nội dung được phép, không trả token/introspection metadata raw.
```

### 23.2. An order write request

The client sends AT1 containing only `orders:read` to POST `/api/orders`. Even though introspection returns `active:true` and the audience is right, the filter chain rejects it due to missing `SCOPE_orders:write`, typically returning **403**. There is no need to query the database to “check whether the user has write permission”.

### 23.3. Revoking a token after an incident

The AS marks AT1 revoked; a fresh introspection returns `active:false`. If the RS does not cache, the next request calls the AS and is rejected. If positive caching is implemented, there is a **TTL window** that must be controlled/measured. Do not try to make a “token expire immediately” by changing `expires_in` on the client; the RS relies on the AS/actual expiration policy.

### 23.4. When the AS experiences an outage

If the RS lacks unexpired trusted metadata, it must not let AT1 through. Exception handling configuration must return an appropriate service error; APM/logs should only record `request_id`, `AS_UNAVAILABLE`, latency, and code, never logging AT1 or introspection secrets.

## 24. Complete test matrix

| Test case | Input condition | Expected |
|---|---|---|
| Missing Authorization | GET protected endpoint | 401 |
| Fake bearer token | AS returns `active:false` | 401, controller does not run |
| Active AT | Right aud/scope/tenant | API allows per policy |
| `scope=orders:read` | GET read route | Proceeds to service check |
| `scope=orders:read` | POST write route | 403 |
| Scope without prefix | AS returns `orders:read` | Spring maps `SCOPE_orders:read` when contract matches |
| Only `ROLE_orders:read` | Matcher uses `SCOPE_orders:read` | Not treated as equivalent automatically |
| Wrong audience | `aud=payments-api` on Orders | Rejected by custom introspector |
| Missing `aud` | API requires aud | Rejected |
| `aud` as array | Contains/does not contain `orders-api` | Matches membership policy |
| Right `client_id`, wrong `aud` | Client belongs to system but wrong resource | Rejected |
| Expired AT | AS returns inactive | Rejected |
| Revoked AT | AS returns inactive | Rejected |
| AS returns `active=true` off-contract | Missing other required metadata | Custom policy rejects |
| Token in query | `?access_token=...` | Not supported / raw token not logged |
| Calling RS with refresh token | RT is not a valid AT | Rejected |
| Duplicate Authorization headers | Ambiguous HTTP request | Parser/filter rejects safely |
| Wrong AS introspection credentials | AS 401 caller auth | Does not allow through; reports integration error |
| AS rate limit | HTTP 429 | Does not bypass filter; bounded retry budget |
| AS timeout | No unexpired cache | Fail closed |
| AS TLS error | Wrong cert/CA | Fail closed, fix trust config |
| AS malformed JSON | Missing valid boolean `active` | Not accepted |
| Test token only has JWT format | RS is in opaque mode | Follows introspection contract; does not self-decode |
| RS cache has 5s left, `exp` has 2s left | Custom caching enabled | Do not use positive past `exp` |
| AT revoked during cache TTL | AS state changes | Measure revocation-to-denial, invalidation |
| Multi-AS registry | Client sends non-allowlisted issuer/URL | Disallow arbitrary introspection endpoint selection |
| Leaked client secret | RS credential compromise | Rotate/disable, assess caller permissions |
| DPoP-bound AT without proof | RS policy requires DPoP | Do not downgrade to Bearer |
| mTLS-bound AT with wrong cert | `cnf` mismatch | Rejected |
| Object-level denial | Same scope but different tenant | 403/404 per policy |
| Public actuator endpoint | Only health path allowed | Sensitive actuators blocked |
| CSRF + cookie auth | Mixed session/BFF app | Do not disable CSRF arbitrarily |
| APM request dump | Introspection/token request | Do not log bearer/RT/secret |
| Security chain ordering | Multiple filter chains | Route uses the right chain |
| Boot profile mismatch | `application-test.yml` vs production | Right AS URI/credentials per environment |
| Bean override | Custom `OpaqueTokenIntrospector` present | Does not bypass AS; has audience guard |
| MockMvc `opaqueToken()` | Bypasses network introspection | Only confirms authorization/matchers |
| End-to-end stub | RS calls test AS via HTTP | Shows right form/body/credentials and response handling |

## 25. Common misconceptions

**“Just installing `spring-boot-starter-security` automatically introspects tokens.”** Not enough. OAuth2 Resource Server support and opaque configuration are required.

**“The Spring Boot RS itself is the server that issues tokens.”** False. The RS verifies; the AS issues/revokes and manages tokens.

**“An opaque token is an encrypted JWT.”** Not necessarily. Opaque is usually a reference/secret token with metadata at the AS.

**“Opaque tokens always have a fixed format so `exp` can be parsed at the RS.”** False. The RS queries the AS or uses an appropriate contract.

**“`jwt.issuer-uri` and `opaquetoken.introspection-uri` are interchangeable.”** No. They are two different validation strategies.

**“With `active:true`, any route is allowed.”** False. The RS still needs audience, scope, and object/tenant permissions.

**“Spring automatically checks `aud` matches the API if client ID is declared.”** Not by default. You must declare an audience policy, typically via a custom introspector or authorization component.

**“`SCOPE_orders:read` and `ROLE_orders:read` are the same.”** False. Their prefixes and semantics differ.

**“Adding a `SecurityFilterChain` still lets Boot automatically apply all old rules.”** Do not assume so. A custom filter chain replaces the default security policy and its matchers must be reviewed.

**“Not using `@EnableWebSecurity` is always insecure.”** Not true. What matters is the effective bean/filter chain in the actual Spring Boot application.

**“Enabling `opaqueToken()` makes the RS automatically verify DPoP/mTLS.”** Not by default. Separate sender-constraint integration is required.

**“HTTP 401 from introspection means the user's AT was revoked.”** False. Usually the RS's credentials with the AS are invalid; `200 active:false` is the standard inactive-token response.

**“If the AS times out, let the user through to avoid disruption.”** False. Without reliable token validity, you must fail closed.

**“A `@ControllerAdvice` will handle every authentication exception.”** Not guaranteed. Authentication errors can occur in the security filter chain **before the controller**.

**“Opaque introspection has safe default caching for every revocation SLO.”** No. Caching and invalidation must be actively designed if added.

**“A token revoked at the AS is always rejected instantaneously by every RS.”** Not when there is positive caching, replica lag, or requests already past the checkpoint.

**“MockMvc `opaqueToken()` proves the introspection URI configuration is right.”** False. It mocks authentication without calling the AS.

**“The RS client-secret can be committed to `application.yml` because only the backend reads it.”** Insecure. Repos, logs, and runtime diagnostics can expose the secret.

**“OAuth2 resource server completely blocks CSRF and XSS.”** No. OAuth Bearer API authentication does not replace web and session controls.

**“Disabling CSRF is mandatory for every REST API.”** No. Examine cookies, browsers, and CSRF threats before disabling it.

## 26. Checklist from configuration to production

1. Confirm which **Spring Boot/Spring Security version** the project uses, Servlet or WebFlux.
2. Add the right **Resource Server starter** per BOM; do not mix Spring Security jars/versions manually.
3. AS has an RFC 7662 introspection endpoint protected by TLS.
4. Issue **dedicated credentials for the RS** with minimal introspection permissions.
5. Configure `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` properly.
6. Inject `client-id` and `client-secret` via secret management; do not commit/echo them.
7. Have a `SecurityFilterChain` that explicitly enables `oauth2ResourceServer(...opaqueToken(...))` if customizing configuration.
8. Protect routes by `SCOPE_` or stricter policy; `denyAll` for unapproved matchers.
9. Keep public/health routes **as minimal as possible**; protect Actuator endpoints.
10. Only `csrf.disable()` if certain this is a bearer-only stateless API with no cookie-based auth.
11. Verify `active` and required metadata per RFC 7662; do not infer from token shape.
12. **Enforce audience checks** for APIs requiring an audience; reject missing/wrong `aud`.
13. Maintain **object/tenant authorization** in the service layer.
14. Test `GET` read vs `POST` write, missing/invalid tokens, and exact authority prefixes.
15. Do not treat AS introspection HTTP 401 as `active:false` for the bearer AT.
16. Set reasonable timeouts/retry budgets; **fail closed** when the AS cannot verify.
17. Distinguish invalid token 401, insufficient permission 403, and AS outage per the API error contract.
18. If caching introspection, positive TTL **must not exceed `exp`**, with revocation invalidation/SLO.
19. Do not log `Authorization`, introspection form bodies, HTTP client exception configs, or raw tokens.
20. Restrict access/retention for logging, tracing, APM, and secret-containing diagnostics.
21. Evaluate DPoP/mTLS separately if the system uses sender-constrained tokens; **do not downgrade**.
22. With multiple filter chains/AS issuers, verify route matching and the trusted issuer registry.
23. Run **MockMvc authorization tests** and **HTTP integration tests** with a mock AS.
24. Test revocation, disabled clients, expired tokens, AS rate limits/timeouts, and multi-region consistency.
25. Have runbooks for rotating RS introspection credentials/certs and recovering from AS outages.
26. Measure `introspection_latency`, 401/403 by reason code, AS error rate, cache hits, and revocation-to-denial latency.
27. Do not declare completion just because the app starts; **prove real requests are blocked/allowed properly**.

## 27. Minimal configuration summary

A Spring Boot 3.x project that already has an AS introspection endpoint can start from three components:

**Dependency:**

```groovy
implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
```

**Application configuration:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_CLIENT_SECRET}
```

**Security chain:**

```java
@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

After verifying minimal integration, move to a production configuration with **scope matchers, audience guards, object-level authorization, secure secrets, timeouts, error handling, and security tests**. **These three components only enable the opaque Resource Server; they do not replace the full threat model**.

## 28. Conclusion

To **enable an opaque token Resource Server in Spring Boot**, install OAuth2 Resource Server support, configure `spring.security.oauth2.resourceserver.opaquetoken` with **the introspection URI + RS credentials**, and enable `oauth2ResourceServer(...opaqueToken(...))` when a custom `SecurityFilterChain` is present. Spring Security will handle Bearer tokens, call the AS per **RFC 7662**, create an `Authentication`, and convert `scope` into `SCOPE_` authorities to enforce authorization.

What determines security does not lie in a single configuration line, but in a **chain of conditions**: the token is confirmed active by a trusted AS, has the right **audience**, has sufficient **scope**, is neither expired nor revoked, has **sender proof** if token-bound, and the subject is permitted to act on the specific object/tenant. When the AS is unavailable, the RS must **fail closed**; if caching is added, it must be bounded by `exp` and revocation targets. Combining **secret management, real integration tests, token-free logging, and measuring revocation-to-denial**, a Spring Boot application truly operates as a secure Resource Server rather than merely “receiving a Bearer header”.

**Official references:** [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html); [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/); [Spring Boot — OAuth2 Security configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html); [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html); [Spring Security 6.5 — OAuth2 migration to 7](https://docs.spring.io/spring-security/reference/6.5/migration-7/oauth2.html). **RFC 6749** (OAuth 2.0 Framework); **RFC 6750** (Bearer Token Usage); **RFC 7009** (Token Revocation); **RFC 7662** (Token Introspection); **RFC 8705** (mTLS); **RFC 9449** (DPoP); **RFC 9700** (OAuth 2.0 Security BCP).
