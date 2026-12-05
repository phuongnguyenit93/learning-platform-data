# Configuring via Properties

In the **Spring Boot configuration** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **Configuring via Properties** lesson explains how to declare and operate a Spring Boot **Resource Server (RS)** when the application receives an OAuth 2.0 **opaque access token** and must verify the token via **RFC 7662 Token Introspection** at the **Authorization Server (AS)**.

The goal of the module is to understand opaque access tokens, how they differ from JWTs, and how the RS checks **scope, audience, expiration, revocation status, caching, and fault tolerance**. This lesson focuses on **externalized configuration**: what Spring Boot understands out of the box from properties, what must be additionally written in the security chain/validators, how to pass secrets safely, and how to verify configuration in real environments.

> **Key takeaway:** simply declaring `introspection-uri`, `client-id`, and `client-secret` **does not mean the RS is fully protected**. These properties configure the introspection call path; **audience, authorization, sender binding, cache TTL, and error handling** still must be designed and tested according to the contract.

**Version scope:** the examples use **Java 17+, Spring Boot 3.x, and Spring Security 6.x on the Servlet stack** as a common architectural pattern. Not every API/DSL signature is guaranteed to be identical in newer versions; you must consult the Spring Security/Spring Boot Reference and Javadoc of the actual version before putting it into production.

**Learning outcomes:**

1. Correctly declare `spring.security.oauth2.resourceserver.opaquetoken.*` in `application.yml`, `application.properties`, and environment variables.
2. Distinguish **the RS's credentials for calling the AS** from the bearer access token that the client sends to the RS.
3. Use profiles, config precedence, secret injection, and safe startup validation.
4. Understand Spring Boot auto-configuration, `SecurityFilterChain`, and the consequences of declaring a custom `OpaqueTokenIntrospector` bean.
5. Check issuer/audience/scope/expiry/revocation with proper responsibility and fail closed when metadata is missing.
6. Design timeout, TLS trust, cache/retry, metrics, and protection against introspection overload without relying on invented properties.
7. Build a test matrix for dev/staging/prod environments, AS errors, data security, and config drift.

---

## 1. Why do opaque tokens require RS configuration to call introspection?

A client sends an opaque access token to the API:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

Unlike a JWT whose signature and claims can be verified locally by the RS, an opaque token is usually a string for which only the AS/authoritative state source knows which client/grant it belongs to and whether it is still active.

The RS calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "client_id": "inventory-worker"
}
```

`active` is a **required** field in the introspection response according to RFC 7662; `iss`, `aud`, `scope`, `exp`, and `client_id` are **optional according to the standard**, but may be required **by the AS–RS contract** to check permissions.

### Spring Security flow

```mermaid
flowchart TD
    C["OAuth client"] -->|"Bearer access token"| F["BearerTokenAuthenticationFilter"]
    F --> M["AuthenticationManager / ProviderManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    CONFIG["Spring Boot properties"] -.->|"Cấu hình URI + credential"| I
    I -->|"RFC 7662 POST introspect"| AS["Authorization Server"]
    AS --> STATE[("Token / Grant State")]
    STATE --> AS
    AS -->|"active, aud, scope, exp..."| I
    I --> P
    P --> CTX["SecurityContext"]
    CTX --> AUTH["Route + Method + Object Authorization"]
```

Spring Security's `AuthenticationManager` is an **internal Java object** that orchestrates authentication; it is **not the AS**. Properties tell the RS application **where to call the AS and how to authenticate with the AS**.

## 2. The three supported opaque token properties

The typical configuration group of Spring Boot OAuth2 Resource Server is:

| Full property | Purpose | Illustrative value |
| --- | --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | **Trusted** introspection endpoint of the AS | `https://auth.example.test/oauth2/introspect` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | `client_id` of the **RS when calling introspection** | `orders-resource-server` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | Secret used for caller authentication of the RS | Retrieved from secret manager |

The prefix syntax is **`opaquetoken` written together without a hyphen**, not an arbitrarily named `opaque-token` or `opaque-token-introspection`.

### 2.1. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

In the example, `${OAUTH2_RS_INTROSPECTION_SECRET}` is a placeholder replaced by Spring Boot with the value from the runtime environment; if a required secret is missing, the application must fail with a configuration error rather than using a weak default secret.

### 2.2. Equivalent application.properties

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_SECRET}
```

The two representations are semantically equivalent. There is no need to set both YAML and properties for the same values unless intentionally designing precedence.

### 2.3. Do not invent property names and assume Spring already uses them

These examples are **not general built-in opaque-token properties** of Spring Boot:

```properties
spring.security.oauth2.resourceserver.opaquetoken.expected-audience=orders-api
spring.security.oauth2.resourceserver.opaquetoken.required-scope=orders:read
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=15s
spring.security.oauth2.resourceserver.opaquetoken.allow-if-as-unavailable=true
spring.security.oauth2.resourceserver.opaquetoken.enforce-dpop=true
```

**Do not use them as effective configuration.** If policy is needed, define the application's **own** namespace, create a bean/config binder, and implement real checks. The line `allow-if-as-unavailable=true` in the example above is also an **anti-pattern**: access must not be granted when the token cannot be verified.

## 3. Four commonly confused endpoints

| Endpoint | Caller | Responsibility |
| --- | --- | --- |
| **Token endpoint** `/oauth2/token` | OAuth Client | Obtain access/refresh tokens from the AS |
| **Introspection endpoint** `/oauth2/introspect` | RS/authorized caller | Verify tokens according to RFC 7662 |
| **Revocation endpoint** `/oauth2/revoke` | Authorized caller | Revoke according to RFC 7009 |
| **JWKS endpoint** | JWT verifier | Download public signing keys to verify JWTs |
| **AS metadata (well-known)** | Caller with trust policy | Fetch endpoint/capability metadata according to RFC 8414 |

**`introspection-uri` must point to the correct introspection endpoint**, not the token endpoint or JWKS URL. Do not take a URL from `X-Issuer`/`X-Introspection-Url` self-declared by the request sender and forward raw tokens and client secrets to that host.

### 3.1. Why are client-id and client-secret easily misused?

In the introspection flow there are **two credentials**:

1. **OAuth client → Resource Server:** the bearer access token presented to call the API.
2. **Resource Server → Authorization Server:** the `client-id` and `client-secret` recognized by the AS for the RS to perform introspection.

These properties refer to **credential #2**. They are not the `client_id` of the token owner returned by the AS in the response.

### 3.2. What if the AS does not use Basic client-secret?

Some ASs require `private_key_jwt` or mTLS for the introspection caller instead of the common client secret mechanism. In that case, the three basic properties are **not necessarily sufficient**; an HTTP transport/introspector adapter supporting the proper client authentication method and contract is needed. **Do not put a PEM private key into `client-secret`** hoping Spring will automatically switch authentication mechanisms.

## 4. Spring Boot externalized configuration

Separating configuration from code allows deploying the same artifact to dev, staging, and production with separate AS endpoints/RS credentials. Spring Boot loads config from multiple **property sources**, then binds them into configuration objects.

Important points:

- The **runtime effective value** is what the HTTP client actually uses.
- Files in Git do not necessarily have the highest precedence.
- Do not treat **HTTP request data** as a trusted configuration source.
- Do not log secrets or dump the environment to inspect config.
- Config review must examine **deployment-level overrides** as well, not only `application.yml`.

### 4.1. Direct environment variables

According to Spring Boot's property-name binding rules, the variable names are typically:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

Do not add underscores inside `RESOURCESERVER` or `OPAQ...TOKEN` by guesswork; they are unhyphenated property groups. For a specific Boot version, check the binder and config metadata if a property is not recognized.

### 4.2. Use dedicated variables instead of overriding everything

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_RS_INTROSPECTION_URI}
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

This is a way to decouple **workload-specific environment variable names** from Boot's long prefix. Missing required variables should become a configuration error during binding/initialization or be caught by startup validation; do not silently fall back to an untrusted AS.

### 4.3. Why should secrets not be passed on the command line?

Not recommended:

```text
java -jar orders.jar --spring.security.oauth2.resourceserver.opaquetoken.client-secret=REAL_SECRET
```

The value may be stored in process lists, deployment history, CI logs, or support artifacts. Prefer a secret manager, protected file mount, or tightly permissioned injection mechanism. **Environment variables are also not immune to leakage** via diagnostics/memory dumps; protect runtime viewing permissions.

## 5. Dev, staging, and prod with profiles

An example has three environments, though only dev/prod need to be illustrated.

**`application.yml`:**

```yaml
spring:
  application:
    name: orders-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: ${OAUTH2_RS_CLIENT_ID}
          client-secret: ${OAUTH2_RS_CLIENT_SECRET}
```

**`application-dev.yml`:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.test/oauth2/introspect
```

**`application-prod.yml`:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
```

The deployment selects `SPRING_PROFILES_ACTIVE=prod` and injects separate production credentials.

### 5.1. Common pitfalls when using profiles

- AS secrets must not be shared between dev and production.
- Do not arbitrarily set `spring.profiles.active` inside a profile-activated document.
- A `debug` profile must not expose bearer tokens, introspection credentials, or full responses.
- `application-prod.yml` can be overridden by environment/command-line overrides depending on precedence; you must verify the **effective config**.
- Test/staging must not point to the production token store merely because of a shared host prefix.
- Do not treat the profile name as proof of the tenant/issuer of a token sent to the API.

### 5.2. Multi-document YAML

If you want to keep them in one file:

```yaml
spring:
  application:
    name: orders-resource-server
---
spring:
  config:
    activate:
      on-profile: dev
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.test/oauth2/introspect
---
spring:
  config:
    activate:
      on-profile: prod
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
```

Choose one reviewable organizational style; there is no need to maintain both profile-specific files and overlapping multi-document sections in parallel just to configure three keys.

## 6. Property precedence, overrides, and config drift

For the same key, Spring Boot can receive values from:

- Application config packaged with the app.
- Application config external to the artifact.
- Profile-specific config or imports.
- Environment variables, system properties, command-line args.
- Platform-managed secret/config injection.

The **exact order** and exceptions depend on the Boot version; use the documentation for the exact version to confirm. What must be checked is that **the final value comes from a trusted source**.

Example:

```text
application-prod.yml:
  introspection-uri = https://auth.example.test/oauth2/introspect

runtime env:
  SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
    = https://old-auth.example.test/oauth2/introspect
```

The repo shows the right AS, yet the actual process may call the old AS. Consequences: `401` due to wrong credentials, a different issuer identity, the old AS returning policy-violating metadata, or request timeouts.

### Safely checking effective config

- Check the active profile and the **endpoint hostname/path against an allowlist**.
- Verify the secret is **present** and matches the deployment identity, **without printing its value**.
- Protect Spring Boot Actuator `env`/`configprops`; do not expose sensitive endpoints publicly.
- Record the deployment/config revision and rotation timestamp in an authorized audit log.
- Verify the actual `SecurityFilterChain` is using the approved introspection config.

## 7. Secret management for the RS introspection caller

Credentials in `client-id`/`client-secret` must be treated as **service-to-service authentication credentials**, not "low-importance config passwords".

### 7.1. Principles

1. Provision separate credentials for each RS or a defined trust domain.
2. The AS must restrict **token audiences/tenants** that the caller is allowed to introspect.
3. Secrets travel over TLS; the AS peer must be verified.
4. Store in a secret manager with RBAC, auditing, and rotation.
5. Never commit secrets into YAML/properties, Docker images, READMEs, or CI logs.
6. Never place secrets in query strings, exception messages, trace tags, or metric labels.
7. Rotate immediately upon suspected exposure; have a procedure to revoke old credentials.
8. Test the wrong caller auth case → **no token metadata is received**, and the RS does not grant access.

### 7.2. Phased rotation

```mermaid
sequenceDiagram
    autonumber
    participant Ops as Platform / Secret Manager
    participant AS as Authorization Server
    participant RS as Resource Server

    Ops->>AS: Đăng ký credential C2
    AS-->>Ops: C1/C2 hợp lệ trong cửa sổ chuyển
    Ops->>RS: Rollout cấu hình C2
    RS->>AS: Introspection dùng C2
    AS-->>RS: Authenticated response
    Ops->>Ops: Kiểm mọi RS instances đã chuyển
    Ops->>AS: Thu hồi credential C1
    AS-->>Ops: C1 không còn hiệu lực
```

**Changing an env value/Secret mount does not necessarily cause an already-created `OpaqueTokenIntrospector` to refresh credentials automatically.** A rolling restart or a specifically designed reload adapter may be needed. Do not invalidate C1 before all instances are using C2.

### 7.3. Do not confuse types of rotation

- Introspection client-secret rotation changes how the RS calls the AS.
- Access-token reissue/refresh token rotation changes the OAuth client's credentials.
- mTLS certificate/DPoP key rotation changes proof-of-possession binding.
- Token store/HMAC lookup key rotation changes AS lookup/state logic.

The RS properties **do not automatically perform** those other operations.

## 8. TLS, endpoint trust, and network egress

The three opaque-token keys **do not fully describe** trust stores, HTTP client timeouts, proxies, and mTLS client authentication.

Requirements:

- The introspection URI uses **HTTPS** with a valid certificate chain.
- The certificate hostname/SAN matches the approved host.
- The RS does not automatically follow redirects to an unknown host with the token and client credentials.
- DNS/network egress is appropriately restricted to avoid SSRF/exfiltration.
- If using a private CA, configure trust for the actual **introspector HTTP client**.
- If the AS requires mTLS for the introspection caller, use an implementation/client auth matching the contract.
- Configure appropriate connect/read timeouts, connection/concurrency limits, and backoff.
- Never disable TLS peer verification just to "make it work".

**Warning:** configuring SSL for the **embedded server** or a **Spring Boot SSL bundle** does not automatically mean every introspector's HTTP client uses the right trust material. You must verify the actual version's wiring and run TLS handshake tests.

### Negative tests

| Fault | Expected behavior |
| --- | --- |
| AS cert has wrong hostname | Connection is rejected |
| AS CA is not trusted | Credentials are not sent over an unverified channel |
| Network egress to AS is blocked | Access is not granted when no unexpired cache exists |
| DNS points to a host outside the allowlist | Token/secret is not sent to an unknown host |
| Invalid AS credential | Cannot introspect, reports configuration error |
| TLS/mTLS handshake failure | Does not skip token verification to preserve availability |

## 9. Opaque properties differ from JWT and OAuth client properties

| Prefix | When to use |
| --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.*` | RS receives opaque tokens and introspects |
| `spring.security.oauth2.resourceserver.jwt.*` | RS verifies JWTs/issuer/JWK validators |
| `spring.security.oauth2.client.registration.*` | Application acts as an OAuth client for login/authorized client |
| `spring.security.oauth2.client.provider.*` | Provider metadata for OAuth client |
| Authorization Server config | Component that issues, stores/revokes/introspects tokens; different from RS |

**JWT resource server's `issuer-uri`/`jwk-set-uri` does not substitute for opaque token's `introspection-uri`**. An application can be both an OAuth client and a resource server, but the two types of credentials and policies must be separated.

## 10. SecurityFilterChain: properties do not replace route authorization

Example for **Spring Security 6.x Servlet, Java 17**, using a stateless API **accepting only Bearer headers, not relying on cookies/sessions**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            // Chỉ áp dụng vì ứng dụng ví dụ KHÔNG dùng cookie/session.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**CSRF:** only disable for APIs that use bearer headers and have no credentials automatically sent by browsers. With form login or cookies/browser sessions, CSRF must be evaluated separately; do not copy `csrf.disable()` indiscriminately.

**Routes:** `anyRequest().denyAll()` helps illustrate **default deny**. If there are multiple `SecurityFilterChain`s and `securityMatcher`s, routes outside a matcher are not protected by that chain; chain ordering and route coverage must be tested.

### 10.1. `SCOPE_` and `hasAuthority`

An introspection response:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read orders:write"
}
```

In the standard mapping mechanism, Spring Security creates authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

`hasAuthority("SCOPE_orders:read")` is not the same as `hasRole("orders:read")`; default role mapping typically uses the `ROLE_` prefix. Do not treat scope `admin` as automatically becoming an admin role. Scopes must be parsed as distinct tokens, not checked via substring `contains("read")`.

### 10.2. Object/tenant authorization is not a property

`SCOPE_orders:read` only states what kind of action is granted; it does not state that the principal is allowed to read `order_id=123` belonging to another tenant. Handlers/services still must check ownership, tenant, and object policies.

## 11. Boot auto-configuration and custom bean precedence

Normally Spring Boot together with Spring Security can create/wire the introspection infrastructure from properties and the opaque resource server DSL.

However, **a valid YAML file does not prove the actual HTTP path uses the right bean**.

Reasons:

- Missing dependency.
- `SecurityFilterChain` has been customized and does not enable opaque resource server.
- The chain for the route is matched earlier by another chain.
- A custom `OpaqueTokenIntrospector` bean exists, causing auto-configuration to back off conditionally.
- A custom manager/resolver bean uses a different issuer/AS.
- Tests use mock authentication and thus bypass the entire bearer token verification filter.

### 11.1. Smallest extension point

| Need | Typically appropriate approach |
| --- | --- |
| Change URI/RS Basic credentials | Built-in opaque-token properties |
| Check `aud`, `iss`, required metadata | Wrapper `OpaqueTokenIntrospector` |
| Change transport, timeout, mTLS RS caller | Custom AS-backed introspector/HTTP client |
| Customize authorities | Principal/authority mapping adapter |
| Require scope at route | `authorizeHttpRequests` or method security |
| Order/tenant authorization | Business service authorization |
| Multiple issuers with separate trust policies | Separate chains/verified `AuthenticationManagerResolver` |
| Cache introspection | Caching adapter with TTL/issuer/RS/policy keys |

**Avoid writing `AuthenticationProvider` or `AuthenticationManager` from scratch** if you only need to add audience validation. Every custom extension increases the risk of bypass when the AS fails.

### 11.2. Be careful with bean auto-configuration

If you define a custom `OpaqueTokenIntrospector` bean, some Boot auto-configs will **not create the default bean** due to missing-bean conditions. Therefore, do not create a wrapper bean and `@Autowired` the same bean type without distinguishing the delegate, as circular dependencies or unintended wiring may occur.

Design clearly:

```text
trusted AS URL + caller credentials
   -> explicitly constructed AS-backed introspector
   -> validation wrapper
   -> optional caching wrapper
   -> SecurityFilterChain opaque token config
```

When a project only uses the standard path, prefer letting Boot manage the base bean and **run integration tests** instead of unnecessary customization.

## 12. Issuer, audience, and expiry: do not assume they are built-in

The three default properties **do not describe the Orders audience**. For example, a token that is active but intended for Billing:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "billing:read",
  "exp": 1893456900
}
```

The Orders API must still reject it.

- **Issuer:** the AS endpoint is chosen from trust config; if the contract requires `iss`, verify the exact expected issuer.
- **Audience:** verify `aud` contains the right resource ID, or an equivalent AS–RS verification contract is proven. Do not treat `active:true` as sufficient.
- **Scope:** check the exact authorities/grants for the route; do not grant full access if the response lacks `scope`.
- **Expiry:** `exp`, if provided, is in Unix seconds; the RS cache must not outlive expiry.
- **Revocation:** the AS can invalidate a token before `exp`; RS cache/AS replicas can introduce revocation lag.
- **Sender binding:** mTLS/DPoP requires `cnf` and proof of the **current request**, and must not be downgraded to Bearer.

RFC 7662 only requires `active`; if the AS does not provide a field that the RS needs, there must be **another authoritative evidence source contract** or the request must be rejected.

## 13. Application custom namespace for business policy

Custom policies should use an `app.*` namespace rather than assuming `spring.security.oauth2.resourceserver.opaquetoken.*` will automatically read them:

```yaml
app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      cache-ttl: 5s
      max-inflight-introspection: 40
```

**Important:** the keys above **have no effect** if the project has not implemented binding + validators + caching/concurrency.

Spring Boot example:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.oauth")
public record OAuthPolicyProperties(
    String expectedIssuer,
    String expectedAudience,
    Duration cacheTtl,
    int maxInflightIntrospection
) {}
```

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OAuthPolicyProperties.class)`. Validate that issuer/audience are non-empty, TTL is finite, and max inflight is positive. Do not just create the record and assume the policy is enforced; the fields must actually be used in security/caching components.

## 14. Example custom OpaqueTokenIntrospector checking audience

Assume the AS–RS contract returns `aud`. The wrapper below shows a **policy check independent** of the connection properties.

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expected;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expected = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");

        boolean valid = aud instanceof String text
            ? expected.equals(text)
            : aud instanceof Collection<?> values && values.contains(expected);

        if (!valid) {
            throw new BadOpaqueTokenException("Wrong audience for resource");
        }
        return principal;
    }
}
```

**Note:** the wrapper only checks audience; AS trust, issuer, scope, expiry/revocation, binding, and object policy must be maintained at the appropriate layers. Do not log the raw token or actual audience in exceptions.

### 14.1. Contract wiring example

```java
// Giả định bean asBackedIntrospector được xây tường minh từ
// trusted AS endpoint/client credentials trong phiên bản hiện dùng.
@Bean
SecurityFilterChain ordersChain(
        HttpSecurity http,
        @Qualifier("asBackedIntrospector")
        OpaqueTokenIntrospector asBackedIntrospector,
        OAuthPolicyProperties policy) throws Exception {

    OpaqueTokenIntrospector checked =
        new AudienceCheckingIntrospector(
            asBackedIntrospector, policy.expectedAudience());

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(checked)))
        .build();
}
```

This is an **illustrative wiring snippet**, omitting imports, delegate construction, policy bean registration, CSRF/session settings, or chains protecting other routes. `asBackedIntrospector` must be created with a mechanism compatible with the Spring Security version in use; **do not assume Boot auto-generates it after declaring a custom bean of the same type**.

## 15. What properties cannot replace

| Concern | Are built-in opaque properties sufficient? | What must be added |
| --- | --- | --- |
| AS introspection endpoint and RS client secret | **Yes, in supported profiles** | TLS/AS caller authorization |
| Token `active` and principal | Combined with auto-config/introspector | An HTTP filter chain that actually runs |
| Issuer/audience | **Not guaranteed automatically for every app** | AS trust, validators, and contract tests |
| Method/route scope | No | `authorizeHttpRequests`/method security |
| Object/tenant authorization | No | Domain authorization |
| Per-request mTLS/DPoP proof | No | Sender-binding adapter and `cnf` |
| Revocation propagation SLA | No | AS state consistency, RS TTL/invalidation |
| Introspection caching | No single common built-in key | Cache wrapper, TTL/eviction |
| Introspection timeout/retry/pool | Depends on client implementation | Appropriate custom HTTP client |
| Rate/concurrency limits | No | Gateway/RS/AS rate guards |
| Secrets, logs, APM redaction | No | Secret manager/observability policy |

**A property line named "security" with no bean reading it is a false assurance risk**, not a real protection control.

## 16. Effective configuration must be verified at runtime

At startup/deploy:

```text
1. Kiểm active profile.
2. Kiểm introspection endpoint thuộc AS allowlist.
3. Kiểm HTTPS + trusted CA và credentials của RS được cung cấp.
4. Kiểm SecurityFilterChain có opaque-token filter trên mọi protected route.
5. Kiểm OpaqueTokenIntrospector thực sự được dùng.
6. Kiểm issuer/audience/scope/expiry/binding policies đang được thực thi.
7. Kiểm AS trả active true/false đúng hợp đồng.
8. Kiểm lỗi AS khiến request protected bị từ chối, không fail open.
9. Kiểm không có secret xuất hiện trong logs/Actuator/diagnostics.
10. Ghi deployment revision và config policy version không nhạy cảm.
```

**Do not print `client-secret` to logs to "see if it bound"**. If troubleshooting is needed, use a dedicated probe checking presence/nonblank, allowlisted hostname, and AS connectivity using a **test-environment synthetic token**.

## 17. Introspection states and HTTP semantics

The opaque token verification path is not merely "success/failure". **AS verifying a token as inactive** is different from **AS being unable to serve the request**.

| Event | AS → RS | Conclusion about token | RS handling of protected API |
| --- | --- | --- | --- |
| Valid introspection | HTTP 200 + `{"active":true}` | Token is considered active by the AS in the appropriate context | Continue checking metadata, binding, and permissions |
| Non-existent/expired/revoked token | HTTP 200 + `{"active":false}` | Verified inactive | Reject, typically 401 `invalid_token` |
| Wrong RS caller credentials | HTTP 401/403 at AS depending on auth mechanism | Cannot verify token | Do not grant access; investigate config/credentials |
| Introspection JSON missing `active` or wrong type | HTTP 200 but schema error | No valid evidence | Do not grant access; report protocol error |
| RS exceeds AS call quota | HTTP 429 at AS | No conclusion on token | Do not grant access; backoff/shed load |
| AS/DB timeout/5xx | Timeout/HTTP 5xx | Unknown if token is still active | Do not grant access, transient error per policy |
| Active token but wrong `aud` | HTTP 200 + metadata | Token is invalid for this RS | Reject, typically 401 |
| Active token, right audience, missing `scope` | HTTP 200 + metadata | Authenticated but insufficient permissions for operation | Typically 403 `insufficient_scope` |
| Right scope but wrong tenant/object | HTTP 200 + metadata | No permission on the business resource | 403/404 per policy |
| mTLS/DPoP proof does not match token binding | Active metadata but wrong proof | Does not satisfy token presentation conditions | Reject per sender-constrained profile |

**The Resource Server's HTTP status code on AS errors depends on Spring Security exception mapping and application configuration.** Do not claim that merely setting properties turns a timeout into `503`. If you want to distinguish `invalid_token` from `verification_unavailable`, you must create an error taxonomy and test the actual HTTP filter chain.

### 17.1. Do not confuse HTTP 200 with `active=true`

```json
{
  "active": false
}
```

is a valid RFC 7662 response with HTTP 200. Spring must check the boolean `active`, not infer "2xx means valid token".

### 17.2. Do not use a fake `active:false` to mask an outage

If the AS returns HTTP 503 and the HTTP client automatically translates it into `{"active":false}`, a long negative cache could wrongly block newly issued tokens. Conversely, if the AS times out and the RS creates a fake principal, that is **fail-open**.

## 18. Fail-closed and fault-tolerant configuration

Serious anti-pattern:

```java
// SAI: không biết token còn active nhưng tự cấp quyền.
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makeFakePrincipalWithReadScope();
}
```

Correct in principle:

```text
Request có bearer token
    |
    +-- fresh trusted introspection cache? --> dùng metadata, vẫn kiểm policy
    |
    +-- cache miss --> AS introspection
         |
         +-- verified active --> kiểm issuer/aud/scope/exp/cnf/object
         +-- verified inactive --> từ chối token
         +-- unavailable / throttled / protocol error --> không cấp quyền
```

### 18.1. Options when the AS is unavailable

- **Security:** never return an authenticated principal without evidence.
- **Availability:** cached evidence **still valid per contract** may be used; do not use stale cache past TTL.
- **Performance:** timeouts, concurrency caps, and circuit breakers prevent RS resources from being held indefinitely.
- **Client experience:** transient errors provide retry/backoff guidance rather than turning every error into "request a new token".
- **Operations:** distinguish AS 429, 5xx, TLS error, credential 401, and token active false.

### 18.2. A decision table is needed before coding

| Cache | Introspection | Result |
| --- | --- | --- |
| Fresh and right issuer/RS/policy | No need to call AS | May proceed to verify metadata/proof |
| No cache | Active true | Proceed to authorization |
| No cache | Active false | Reject |
| No cache | 429/503/timeout | Do not grant access |
| Cache past TTL | AS unavailable | Do not grant access |
| Cache within TTL but `exp` passed | Regardless of AS state | Do not use cache |
| Cache within TTL, DPoP-bound token | Missing/invalid proof | Reject even though active token is cached |

**Security must not become an "enabled if AS is healthy" switch.**

## 19. Timeout, HTTP client, and retry: no magic properties

The three built-in `opaquetoken.*` keys **are not a complete HTTP transport configuration**. When dedicated timeouts/pooling/retries are needed, you must choose an adapter/HTTP client supported by the current Spring Security version.

Custom namespace example:

```yaml
app:
  security:
    oauth:
      introspection:
        connect-timeout: 1s
        read-timeout: 2s
        max-inflight: 64
        max-attempts: 2
```

**The keys above are application assumptions**, and have no effect if not bound and wired into the HTTP client.

### 19.1. HTTP client configuration should include

1. Connection/TLS handshake timeout.
2. Response/read timeout and total deadline per protected request.
3. Max connection pool, per-host pool, and idle eviction.
4. Max number of in-flight introspection calls.
5. Retry budget for defined **transient errors**; do not retry inactive tokens.
6. Backoff/jitter with a total time bound.
7. Circuit breaker with a degraded state; do not alter the token verdict.
8. TLS trust/hostname validation and redirect restrictions.
9. Response body size, JSON parser bounds, and charset/schema checks.
10. Safe metrics, not recording raw `token` form bodies or Basic credentials.

### 19.2. How does a retry storm happen?

```text
500 cache misses/s tại RS
  x 3 retries do AS chậm
  x 5 RS instances cùng cấu hình
  => AS có thể nhận nhiều cuộc gọi bổ sung, không chỉ request gốc
```

The model above illustrates **retry amplification** risk, not a universal throughput formula. You must measure real traffic, cache hit rate, single-flight, and timeouts.

**Do not retry `active:false`**, and do not blindly retry every HTTP 429 immediately. If a valid `Retry-After` is present, the client/RS must respect it within the request deadline budget and circuit-breaker policy.

## 20. Caching introspection with Spring Boot

Caching can reduce requests to the AS but introduces **revocation lag**. `ProviderManager` itself is not a token state store; one approach is wrapping `OpaqueTokenIntrospector` with a cache adapter.

```text
BearerTokenAuthenticationFilter
   -> AuthenticationManager
      -> OpaqueTokenAuthenticationProvider
         -> CachingOpaqueTokenIntrospector
            -> AS-backed OpaqueTokenIntrospector
```

### 20.1. Do not assume caching comes from properties

Do not assume:

```properties
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=60s
```

is a standard Spring Boot key. You need a dedicated cache implementation, clear TTL/policy data, and tests. **Do not add caching just to make latency look good if the business requires near-real-time revocation**.

### 20.2. Positive cache TTL

If the AS returns `exp` as Unix seconds:

\[
TTL_{\text{effective}}=\max(0,\min(TTL_{\text{configured}}, exp-now-safetyMargin))
\]

Suppose a token only has 4 seconds left, configured cache is 30 seconds, and safety margin is 1 second → maximum cache is about **3 seconds**. Do not keep an active verdict past expiry.

If `exp` is absent, RFC 7662 still allows that; the RS must have a **TTL policy based on the AS–RS contract**, or reject if `exp` is specified as mandatory.

### 20.3. Context-correct cache key that does not leak credentials

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  expected_audience + ":" +
  validation_policy_version + ":" +
  HEX(HMAC_SHA256(local_cache_secret, raw_opaque_token))
```

- Do not use the raw bearer token as a Redis key, log, trace tag, or metric label.
- The HMAC secret has a dedicated purpose and is stored securely.
- Do not use an issuer/tenant from an unverified header to select the cache.
- Limit TTL, entry count, memory, and eviction.
- If the AS returns **per-caller metadata projection**, the cache must be partitioned by RS caller/tenant/policy.

### 20.4. Negative cache

`active:false` may be cached very briefly per contract to limit repeated junk tokens, but do not cache:

- HTTP 429/503 or network timeouts as `active:false`.
- Schema-invalid responses.
- Millions of random tokens with unbounded entries.
- False inactive due to an AS read replica taking too long to converge.

### 20.5. Single-flight does not replace rate limits

500 requests for **the same token** right after cache expiry can wait together on **one** in-flight introspection. However, 500 different random tokens still produce many cache misses; concurrency caps, pre-auth rate limits, and AS fair-share are still required.

## 21. Revocation, AS replicas, and cache TTL config

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Lookup T
    DB-->>AS: active=true
    AS-->>RS: active=true, exp, scope, aud
    Note over RS: Cache trong TTL cho phép
    C->>AS: Yêu cầu revoke hợp lệ
    AS->>DB: Commit revoked(T)
    DB-->>AS: Commit thành công
    AS-->>C: Response theo RFC 7009
    C->>RS: Dùng lại T
    Note over RS: Có thể còn active cache hợp lệ
    RS->>AS: Introspect lại khi cache hết hạn
    AS-->>RS: active=false
    RS-->>C: Từ chối
```

**HTTP 200 on revocation at the AS does not guarantee the RS rejects the token at the exact same millisecond**. End-to-end enforcement also depends on:

- Cache TTL and invalidation at the RS.
- Token/Grant state consistency at the AS.
- AS read replicas and partition/failover.
- Clock skew and expiry.
- RS instances and regions.

### 21.1. Choosing TTL by business sensitivity

| Resource | Illustrative strategy | Trade-off |
| --- | --- | --- |
| Protected public read-only metadata | Short controlled TTL | Reduces AS calls, accepts revocation lag per policy |
| Orders API with customer data | Low TTL, measure revoke propagation | Increases AS load |
| Billing or sensitive operations | Very low TTL or more frequent introspection per risk appetite | Higher dependency on AS availability |
| DPoP/mTLS-bound route | Cache `cnf` metadata, **still verify proof per request** | Must not cache a "previous proof was valid" decision |

These strategies are **examples**, not universal TTL standards applicable everywhere. If an AS replica is stale for 60 seconds, lowering RS TTL from 30 to 5 seconds **does not automatically achieve a 5-second revoke lag**.

## 22. Multi-issuer/multi-tenant: when are properties insufficient?

If an RS serves two different issuers or audiences, a single `introspection-uri`/`client-id`/`client-secret` tuple may not be sufficient to describe the trust policy.

```text
/api/orders/**  -> Trusted AS A / audience orders-api
/api/billing/** -> Trusted AS B / audience billing-api
```

You can use **separate per-route `SecurityFilterChain`s** or an `AuthenticationManagerResolver<HttpServletRequest>` designed around verified route sources. However, do not let the client self-declare:

```http
X-Introspection-URI: https://attacker.example.test/collect
X-Issuer: https://attacker.example.test
Authorization: Bearer <TOKEN>
```

and have the RS use those headers to send the raw token and RS credentials outside the trust boundary.

### 22.1. Protection rules

1. Every AS is selected from a trusted server-side allowlist/registry.
2. Do not infer a trusted issuer from the prefix/format of an opaque token.
3. Cache namespaces include issuer, RS caller, tenant, and policy version.
4. Identical `client_id` values across two issuers do not mean the same principal.
5. Test that a token from issuer A is rejected at route B.
6. The gateway must sanitize/verify `Host` and `X-Forwarded-*` when they affect routing.
7. Do not let a fallback to an old AS accept tokens of a new AS due to an availability issue.

## 23. Kubernetes: ConfigMap, Secret, and rollback

Illustrative deployment example: non-sensitive config via direct environment, credentials via Kubernetes Secret.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-resource-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-rs
  template:
    metadata:
      labels:
        app: orders-rs
    spec:
      containers:
        - name: orders-rs
          image: example.registry.test/orders-rs:sample-version
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH2_RS_INTROSPECTION_URI
              value: https://auth.example.test/oauth2/introspect
            - name: OAUTH2_RS_INTROSPECTION_CLIENT_ID
              value: orders-resource-server
            - name: OAUTH2_RS_INTROSPECTION_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
```

**Sample limitations:** this is only a Deployment config snippet, lacking readiness/liveness, service account/RBAC, securityContext, network policy, CPU/memory limits, secret manager integration, rollout policy, or full Kubernetes metadata. Do not treat the sample as a complete production manifest.

### 23.1. Necessary steps

- Only the production AS receives production credentials.
- Secrets are protected by RBAC and appropriate encryption/secret provider mechanisms.
- Do not grant broad `get/list secrets` permissions to every workload/admin.
- Have egress policies to the right AS.
- Rolling deploy/restart to actually update the introspection client if the adapter does not live-reload.
- Verify all three RS instances/regions after rotation.
- Do not roll back a binary together with old credential config already revoked by the AS; choose a safe rollback plan.
- Use synthetic test tokens in health/security checks; do not write tokens to probes or logs.

### 23.2. Do not use readiness to leak credentials to logs

A health check must not print `client-secret` or raw introspection responses. If a dependency check queries the AS too frequently, the health check itself can cause a DoS while marking all pods unhealthy when the AS is temporarily slow.

Readiness policy needs to distinguish **invalid startup config** from **transient AS outage**; do not turn a shared AS incident into a restart storm across all RS instances.

## 24. Testing properties at startup

There are at least three layers:

1. **Binding test:** YAML/properties/env values are loaded accurately.
2. **Wiring test:** Spring uses the right `OpaqueTokenIntrospector`/`SecurityFilterChain`.
3. **Behavior test:** on active/inactive tokens and AS outages, HTTP routes respond properly.

### 24.1. Checking configuration via test Environment

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = {
    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=" +
        "https://as.test.example.test/introspect",
    "spring.security.oauth2.resourceserver.opaquetoken.client-id=rs-test",
    "spring.security.oauth2.resourceserver.opaquetoken.client-secret=fake-test-only"
})
class OpaquePropertiesBindingTest {

    @Autowired Environment environment;

    @Test
    void loadsExpectedIntrospectionConfig() {
        assertEquals(
            "https://as.test.example.test/introspect",
            environment.getProperty(
                "spring.security.oauth2.resourceserver." +
                "opaquetoken.introspection-uri"));

        assertEquals("rs-test", environment.getProperty(
            "spring.security.oauth2.resourceserver." +
            "opaquetoken.client-id"));

        assertNotNull(environment.getProperty(
            "spring.security.oauth2.resourceserver." +
            "opaquetoken.client-secret"));
        // Không in secret ra test output.
    }
}
```

This is a **property-reading** test; it does not prove the RS calls the AS or that a token has access permissions. Both the domain and secret are **synthetic**.

### 24.2. Use a test server for introspection

A real suite should use WireMock/MockWebServer or an isolated test AS to simulate:

- POST to the exact path.
- Proper `token` form field; not sent in URL query.
- RS caller authentication matching the profile.
- HTTP 200 `active:true` with valid `aud/scope/exp`.
- HTTP 200 `active:false`.
- HTTP 401 due to wrong RS credentials.
- HTTP 429, HTTP 503, timeout, malformed JSON.
- Active response missing required audience or sender binding.
- Error paths not echoing raw tokens into logs/test reports.

### 24.3. @DynamicPropertySource

With a test AS endpoint on a dynamic port, JUnit/Spring Test can bind the endpoint when the context initializes:

```java
// PSEUDOCODE: giả định test HTTP server đã được startup.
@DynamicPropertySource
static void resourceServerProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
        () -> testAsServer.baseUrl() + "/oauth2/introspect");
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.client-id",
        () -> "rs-integration-test");
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
        () -> "fake-test-secret");
}
```

Attention must be paid to `testAsServer` lifecycle and context caching when multiple tests run in parallel. This is an illustrative scaffold, not a standalone copy-and-run class.

## 25. Testing the real HTTP filter: MockMvc and E2E

A unit test reading `Environment` does not prove a protected API has a bearer filter. On the Servlet stack, use `MockMvc` with Spring Security filters or HTTP integration tests.

### 25.1. Basic assertion pattern

```java
// PSEUDOCODE: cần khởi tạo MockMvc đã áp SecurityFilterChain,
// AS test server/introspector, controller và test service phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-readonly-token"))
    .andExpect(status().isForbidden());
```

**If POST has CSRF protection and no CSRF token, a 403 response may appear due to CSRF rather than missing scope.** Design tests to verify the **exact cause**.

### 25.2. Why is @WithMockUser not enough?

`@WithMockUser` presets a security identity in the test. It is useful for testing controller authorization in isolation, but **does not prove a raw bearer token passes through `BearerTokenAuthenticationFilter` and AS introspection**.

At least one test request with a real `Authorization: Bearer ...` against a test AS is needed to confirm the path.

### 25.3. Full E2E should verify

1. The test AS issues an opaque token with specified state and aud/scope.
2. The RS uses runtime properties to call the right AS.
3. The RS's credentials are authenticated by the AS.
4. The RS receives `active:true` and builds a principal.
5. The RS checks scope/audience and object authorization.
6. Revoke the token at the AS and measure RS enforcement after cache TTL.
7. AS timeout/503 causes the RS **not to grant access**.
8. No raw token/secret in logs, traces, or error responses.

## 26. Test matrix: configuration, verification, and resilience

| # | Test scenario | Expected result |
| ---: | --- | --- |
| 1 | Correct three `opaquetoken` properties, right dependencies | RS has the proper introspection path |
| 2 | `introspection-uri` key misspelled | Config test detects missing/incorrect wiring |
| 3 | Token endpoint URL set instead of introspection | Cannot verify; fail closed |
| 4 | JWKS URI set in `introspection-uri` | Does not automatically switch to JWT validation |
| 5 | `client-id` is OAuth client instead of RS caller | AS rejects unauthorized caller |
| 6 | Empty/missing client secret | Startup/config check fails or auth fails closed |
| 7 | Real secret committed in YAML | Security scan/review fails |
| 8 | Secret printed to logs/env dump | Privacy test fails |
| 9 | Dev profile uses dev AS | Does not touch prod AS |
| 10 | Prod profile uses prod AS | Does not fall back to dev |
| 11 | Environment overrides URL in YAML | Effective config test detects drift |
| 12 | App runs default profile with no URI | Does not silently use an untrusted endpoint |
| 13 | Env var `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID` | Binds the right value |
| 14 | Env var prefix misspelled | Config validation detects it |
| 15 | AS HTTPS cert has wrong hostname | Does not connect |
| 16 | AS CA not in trust policy | Does not connect |
| 17 | Redirect from AS to unknown host | Does not send bearer token/RS secret outward |
| 18 | AS DNS/network unavailable | Does not create a fake authenticated principal |
| 19 | Wrong RS introspection client credentials | Does not receive token metadata |
| 20 | AS requires mTLS but HTTP client only has Basic | Integration test detects auth mismatch |
| 21 | HTTP 200 + `{"active":true}` with complete metadata | Continues authorization |
| 22 | HTTP 200 + `{"active":false}` | 401/deny, does not enter handler |
| 23 | HTTP 200 missing `active` | Fail closed |
| 24 | HTTP 200 `active:"true"` as string | Fail closed |
| 25 | Expired token | Not accepted or cache used past `exp` |
| 26 | Revoked token | Not accepted once revocation state is observed |
| 27 | Token with Billing audience at Orders | Rejected |
| 28 | Token missing audience in mandatory policy | Rejected |
| 29 | Different token issuer | Rejected per trust contract |
| 30 | Scope `orders:reader` vs `orders:read` | Does not grant wrong authority |
| 31 | GET needs read, token has read | Passes route policy if object is valid |
| 32 | POST needs write, token only has read | 403 due to missing scope |
| 33 | Right scope but order belongs to another tenant | Domain authorization rejects |
| 34 | HTTP 401 due to RS caller credentials at AS | Not confused with authoritative inactive token |
| 35 | AS returns HTTP 429 | Not cached as `active:false` |
| 36 | AS returns HTTP 503 | Does not grant access if no unexpired cache exists |
| 37 | AS timeout and cache past TTL | Does not use stale active |
| 38 | Very large introspection response body | HTTP client has body-size bound |
| 39 | Positive cache TTL > token remaining lifetime | TTL capped by `exp` |
| 40 | Token revoked while cache active | Measure revocation enforcement lag |
| 41 | AS replica returns stale active after revoke | Test detects lag and policy violation |
| 42 | Negative cache stores unbounded junk tokens | Size bounds/eviction work |
| 43 | 500 requests same token after cache miss | Single-flight reduces duplicate calls when enabled |
| 44 | 500 requests with different tokens | Rate/concurrency budget limits AS load |
| 45 | HMAC cache key uses raw bearer token | Security test detects leak |
| 46 | Cache key mixes AS issuer or RS policy | Does not use cross-context metadata |
| 47 | DPoP token sent as Bearer without proof | Binding-enforced route rejects |
| 48 | mTLS-bound token uses different cert | Rejected despite `active:true` |
| 49 | Introspection cache hit, DPoP proof `jti` replay | Replay protection still rejects |
| 50 | Server allows arbitrary `X-Introspection-URL` selection | No SSRF/exfiltration |
| 51 | Spring Security custom bean replaces Boot auto-config | Wiring test confirms actual bean |
| 52 | Multiple `SecurityFilterChain`s with wrong matcher | Protected route does not become public |
| 53 | Test only uses `@WithMockUser` | Coverage not counted as introspection E2E |
| 54 | Production secret rotated C1→C2 | All instances switch before retiring C1 |
| 55 | Old secret revoked but pod rollback reuses it | Fail closed, rollback plan exists |
| 56 | Public Actuator env/configprops | Security review/test fails |
| 57 | Client Credentials token has no user `sub` | Does not auto-fabricate a human principal |
| 58 | API logs echo introspection response | Privacy test fails |
| 59 | `no-store` HTTP but separate app cache has policy | Cache is checked for TTL/retention |
| 60 | Spring Boot/Security upgrades | Regression check on properties, DSL, and provider |
| 61 | Redis/caching backend outage | Does not make token validation fail-open |
| 62 | Wrong HTTP scheme `http://` in prod | Config trust validation rejects |
| 63 | Deployment secret lacks read permission | Startup/readiness and alerts reflect error |
| 64 | Env vars exist but properties file overrides unexpectedly | Effective config test detects |
| 65 | Spring app is both OAuth client and RS | Does not misuse OAuth client credentials |
| 66 | AS introspection only returns `active:true` but RS needs scope | RS rejects if required evidence is missing |
| 67 | Valid DPoP proof but revoked token | Still rejects token |
| 68 | Cache TTL expires and AS returns 429 | Does not pass based on stale cache |
| 69 | Client retries continuously while AS returns 503 | Retry budget/backoff reduces amplification |
| 70 | AS serves multiple RSs, one RS is flooded | Per-caller fair share maintains capacity |

**Do not only test HTTP status.** For instance, to prove scope is rejected, the token must be active, aud/exp valid, and object policy permitting; if a request returns 403 due to CSRF or 401 due to an expired token, scope logic has not been proven.

## 27. Given–When–Then for configuring via properties

```gherkin
Feature: Spring Boot properties cho opaque token Resource Server

  Scenario: RS đọc đúng introspection endpoint và credentials
    Given Boot app có opaquetoken.introspection-uri và RS client credentials
    And AS test đang phục vụ endpoint tin cậy
    When client gọi GET /api/orders với opaque access token active
    Then RS gửi introspection tới AS test endpoint
    And AS nhận đúng identity của RS caller
    And business authorization kiểm đúng scope/audience

  Scenario: Token inactive không được đăng nhập thành công
    Given AS trả HTTP 200 và {"active": false}
    When client trình bày bearer token ở protected API
    Then Resource Server từ chối request
    And handler không được thực thi

  Scenario: Đổi URI bằng environment override phải được phát hiện
    Given application-prod.yml khai báo AS production
    And runtime environment override URI bằng một host ngoài allowlist
    When ứng dụng khởi tạo
    Then policy validation phải phát hiện sai AS
    And ứng dụng không gửi token tới host ngoài trust

  Scenario: AS unavailable không làm bật quyền
    Given RS không có introspection cache còn hạn
    And AS introspection timeout
    When client gọi protected API với bearer token
    Then RS không tạo Authentication thành công
    And RS trả lỗi phù hợp API contract

  Scenario: Audience của token không khớp API
    Given token active có aud=billing-api
    And Orders API yêu cầu aud=orders-api
    When client gọi Orders với token đó
    Then audience validator từ chối
    And không có business operation được thực hiện

  Scenario: Secret rotation an toàn qua rolling deployment
    Given AS tạm hỗ trợ credential C1 và C2 của RS
    And platform thay runtime secret của mỗi RS instance sang C2
    When AS logs chứng minh mọi RS instance đã dùng C2
    Then platform có thể retire C1 theo change policy
    And RS không dùng C1 sau khi đã bị revoke

  Scenario: Custom introspector không bỏ binding
    Given route yêu cầu DPoP hoặc mTLS-bound access token
    And AS introspection có active=true nhưng thiếu cnf bắt buộc
    When client gửi token tới protected route
    Then RS từ chối theo sender-binding contract
    And không tự coi token là bearer thuần

  Scenario: Schema và logs không làm lộ credential
    Given AS test response có scope, aud, sub và exp
    When RS introspect token và ghi audit
    Then logs không chứa raw Authorization header
    And logs không chứa RS client secret
    And metrics không có raw token hoặc subject làm label
```

This is a **scenario specification**, not an executable test unless a test server, fixtures, setup/teardown, and proper-layer assertions are added.

## 28. Troubleshooting: common errors

| Symptom | Common cause | Safe check |
| --- | --- | --- |
| `401` for every token, no request at AS | Wrong prefix, bean/chain not calling introspection, gateway blocking | Check effective URI, active bean/filter |
| AS reports 401 caller | Wrong RS `client-id`/secret, expired credentials | Check AS registration and rotation, do not print secret |
| AS reports 400/415 | Wrong endpoint/method/content type | RFC 7662 POST form vs custom contract |
| TLS handshake error | Private CA/cert hostname/chain | Trust store of the introspector HTTP client |
| 404 at introspection URL | Token/revoke endpoint or wrong path configured | Verify AS endpoint metadata |
| `active:true` yet API returns 403 | Missing scope, method security, CSRF, or object policy | Test exact reason in filter/service |
| Billing token works at Orders | Missing audience validation | Wrapper/contract test for `aud` |
| Revoked token still works briefly | Positive cache TTL, AS replica lag | Measure revocation enforcement lag |
| Dev works, prod fails | Profiles/env overrides, different CA/secret | Check runtime config safely |
| Some pods verify, some return 401 | Unsynchronized secret rotation or AS partition | Check rollout revision, caller identity |
| AS p99 spikes on cold cache | Many introspection misses, no single-flight | Cache/AS/inflight metrics |
| Retries overload the AS | Unbounded HTTP client retries | Deadline, retry budget, backoff |
| API returns 401 during AS outage | Default exception translation classifies differently | Custom handler and tests, do not grant access |
| Unit tests pass yet API is public | Test mock principal skips filter, wrong chain matcher | MockMvc/HTTP E2E with Bearer header |
| `@ConfigurationProperties` fails to bind app keys | Missing scan/enable, wrong prefix | Check bean registration and startup validation |
| `introspection-cache-ttl` has no effect | Custom key not used by code | Trace wiring/cache adapter |
| Spring Security version upgrade breaks API | DSL/implementation changed | Recheck Javadoc, upgrade regression |
| Actuator exposes config publicly | Poorly protected management endpoints | RBAC/network restriction/sanitization |

### 28.1. Distinguish three error classes when investigating

- **Configuration error:** wrong URI/credentials/profile/trust store.
- **Token/authorization error:** inactive token, wrong audience, insufficient scope, bad sender proof.
- **Infrastructure error:** timeout, AS overload, DNS, DB state lag, TLS outage.

If a dashboard only has a single "authentication failed" counter for all three, on-call staff will easily **tell clients to keep refreshing tokens while the AS is down**, making the outage worse.

## 29. Observability: configuring properly without leaking data

Useful metrics:

- `oauth_introspection_requests_total` by safe outcome and RS route group.
- `oauth_introspection_latency_seconds` p50/p95/p99.
- `opaque_token_authentication_denied_total` by reason enum.
- `introspection_cache_hit_ratio` and cache sizes.
- `introspection_http_status_total` by AS code/status.
- `introspection_inflight` and concurrency rejections.
- `credential_rotation_current_revision` as a non-sensitive config ID.
- `revocation_enforcement_lag_seconds` by policy/route, without raw token labels.
- `security_chain_route_test_status` from appropriate canary tests.

### Good structured log

```json
{
  "event": "oauth.introspection_unavailable",
  "service": "orders-resource-server",
  "route_group": "orders-read",
  "reason": "as_timeout",
  "request_id": "req-727",
  "retryable": true
}
```

**Do not log** `Authorization`, raw bearer tokens, RS client secrets, DPoP proof JWTs, full introspection requests/responses, or personally identifying attributes unnecessarily. Do not push raw tokens/HMAC fingerprints or `sub` into Prometheus labels: it both increases cardinality and can link user activity.

**Privacy note:** an opaque token is not automatically safe to log just because its payload cannot be read; a still-active string copy remains a bearer credential.

## 30. Case study: Orders, Billing, and Reports sharing an AS

**Illustrative model:**

- Orders API has `aud=orders-api`, `scope=orders:read/write`.
- Billing API uses `aud=billing-api` and mandates mTLS sender constraint.
- Reports API has `aud=reports-api`, mostly Client Credentials flow.
- The AS serves RFC 7662 at `https://auth.example.test/oauth2/introspect`.
- Each RS has its **own introspection client identity** with minimal metadata permissions.
- Opaque access token TTL is about 15 minutes per AS policy; RS caches vary by route.

### 30.1. Shared configuration

Each application uses the same **property prefix** but **different `client-id` and secret values**. The AS may return per-RS metadata projections; the RS must separate cache namespaces and check audience.

| RS | Illustrative introspection caller ID | Required audience | Permission layer |
| --- | --- | --- | --- |
| Orders | `orders-rs` | `orders-api` | Scope + order owner/tenant |
| Billing | `billing-rs` | `billing-api` | Scope + mTLS cert binding + transaction policy |
| Reports | `reports-rs` | `reports-api` | Scope + service identity/quota |

### 30.2. Incident 1: Billing token used at Orders

The AS may return `active:true` because the token is still active. If Orders does not check `aud`, an attacker can try using a token outside its intended audience. **Mitigation:** field contract and audience validation; test that a Billing token is rejected at Orders even if scope strings happen to look similar.

### 30.3. Incident 2: RS cache lives too long

Orders caches `active:true` for 10 minutes while the token only has 2 minutes remaining. After `exp`, if the cache is not bounded by token expiration, the RS may wrongly allow access.

**Mitigation:** min TTL by token expiry, boundary test `now>=exp`, revocation lag metrics, and invalidation when policy changes.

### 30.4. Incident 3: rotating secrets in Kubernetes

Platform rotates the `billing-rs` secret; the AS accepts C2, yet one pod is still using the revoked C1. That pod starts receiving HTTP 401 on introspection.

**Mitigation:** rolling restart, AS overlap window, completion barrier, per-RS-instance monitoring, and safe rollback. Do not switch to using Orders' secret to "save" Billing.

### 30.5. Incident 4: AS hit by token spraying

An attacker sends many random tokens, spiking cache misses at Orders. The AS exceeds capacity, preventing Billing/Reports from introspecting.

**Mitigation:** pre-auth budget, rate/concurrency limits at RS, fair-share by RS introspection caller at AS, cache/single-flight, bounded retry, fail closed. **Do not** skip introspection when the AS is slow.

### 30.6. Rollout acceptance evidence

- Profiles/env effective config points to the right AS.
- Each RS has separate credentials, authenticated per granted permissions.
- 401/403 are clearly distinguished; outages do not enter handlers.
- Audience/scope/object policies are tested.
- Billing mTLS binding works properly and does not downgrade to bearer.
- Revoke lag is measured within approved thresholds.
- Logs/metrics contain no raw tokens or secrets.

## 31. Runbook when changing properties

### Before rollout

1. Identify AS endpoint, caller ID, audience, scope, and trust policy.
2. Confirm the secret manager has provisioned RS credentials in the target environment.
3. Check TLS CA/hostname and egress rules.
4. Check Spring Boot/Security versions and behavior of custom beans.
5. Run unit/contract tests, test AS integration, and config binding tests.
6. If rotating credentials, configure C1/C2 overlap at the AS when supported by the mechanism.
7. Confirm rollback does not require already-revoked credentials.
8. Do not log secret variables for debugging.

### During canary

1. Roll out to a subset of RS instances.
2. Confirm the actual `SecurityFilterChain` calls the right introspector.
3. Test active, inactive, wrong-audience, and missing-scope tokens.
4. Test AS 429/503/timeout when there is no fresh cache.
5. Monitor 401/403/429/503, AS p99, client-auth failures, and cache misses.
6. Check APM, access logs, and error traces contain no credentials.
7. Only increase rollout percentage when metrics and tests meet criteria.

### After rollout

1. Verify every instance/profile uses the new revision/credentials.
2. Revoke old credentials after the consistency barrier.
3. Measure revocation enforcement lag across regions if applicable.
4. Review HTTPS trust and expiration/rotation calendar.
5. Record owner, change ID, test results, runbook, and review timestamp.
6. Periodically check production config drift and after Spring upgrades.

**During incidents:** do not resolve by setting `permitAll()` or returning a fake successful principal in the introspector. Prioritize fixing endpoint/credentials/capacity and keep protected APIs fail closed.

## 32. Production deployment checklist

### Properties & profiles

- [ ] Correct `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.
- [ ] `client-id` and `client-secret` of the **RS caller**, not confused with OAuth client.
- [ ] `introspection-uri` points to a trusted RFC 7662 endpoint over HTTPS.
- [ ] Do not confuse JWT `issuer-uri`/`jwk-set-uri` with opaque introspection.
- [ ] No real secrets stored in `application.yml`, `application.properties`, or images.
- [ ] Dev/staging/prod have separate ASs and credentials.
- [ ] Environment overrides, property precedence, and active profile are verified.
- [ ] Startup validation exists for URI allowlist, secret presence, and required app policy.

### Spring Security & authorization

- [ ] A `SecurityFilterChain` protects all protected routes.
- [ ] Opaque token DSL and `OpaqueTokenIntrospector` are actually wired.
- [ ] Custom introspector bean does not unintentionally disable auto-configuration.
- [ ] No authentication provider/fallback `permitAll` when the AS fails.
- [ ] `active` is checked as a proper boolean; HTTP 200 is not treated as active.
- [ ] Issuer/audience/scope/expiry are checked per contract.
- [ ] Revoked/expired tokens cannot access after the enforcement window.
- [ ] `SCOPE_` mapping is not confused with roles.
- [ ] Object/tenant authorization is checked independently.
- [ ] mTLS/DPoP metadata and proof are checked per request if used.

### Resilience, cache, and data security

- [ ] AS TLS trust/hostname/proxy/redirect are properly checked.
- [ ] HTTP connect/read timeout and concurrency guard are configured via a real client.
- [ ] Retries are bounded with backoff; `active:false` is not retried.
- [ ] HTTP 429/503/timeouts are not cached as `active:false`.
- [ ] Positive cache TTL does not exceed `exp` and policy.
- [ ] Negative cache has size/TTL bounds.
- [ ] Cache keys are scoped by issuer/RS/tenant/policy, without using raw tokens.
- [ ] AS/RS outages do not cause requests to be granted access.
- [ ] Fair-share/limiting exists to defend against token spraying.
- [ ] Actuator/logs/tracing do not expose raw tokens/secrets/PII.

### Testing & operations

- [ ] Property binding tests and effective config tests exist.
- [ ] Integration tests exist for AS introspection requests and caller credentials.
- [ ] HTTP tests go through the real Bearer filter, not only `@WithMockUser`.
- [ ] Tests exist for active false, wrong audience, scope, and object policy.
- [ ] Tests exist for AS 401/429/503/timeout/TLS errors.
- [ ] Tests exist for caching, token expiry, revocation lag, and key rotation.
- [ ] Tests exist for config drift, multi-profile, secret rotation, and rollback.
- [ ] Runbook, owner, metrics, and credential-free alerts exist.
- [ ] Regression tests exist after changing Spring Boot/Security versions.

## 33. Self-check questions

1. What are the three standard properties for a Spring Boot opaque resource server?
2. Why are `client-id`/`client-secret` in `opaquetoken` not the credentials of the OAuth client calling the API?
3. How does `introspection-uri` differ from `token endpoint`, `revocation endpoint`, and JWKS?
4. Can `jwt.issuer-uri` be used to automatically verify opaque tokens?
5. How do `application.yml` and `application.properties` differ in the meaning of their keys?
6. When can environment variables make runtime values differ from repo files?
7. Why should effective `client-secret` not be printed to startup logs?
8. Are separate credentials needed for dev and prod? Why?
9. Why does setting `spring.security.oauth2.resourceserver.opaquetoken.expected-audience` not automatically enable audience checking?
10. What roles do `AuthenticationManager`, `OpaqueTokenAuthenticationProvider`, and `OpaqueTokenIntrospector` play?
11. Why does merely adding properties not prove every route is protected?
12. Where does `SCOPE_orders:read` differ from `ROLE_orders:read`?
13. Why is `active:true` insufficient for the Orders API if the token has `aud=billing-api`?
14. If the AS does not return `exp` yet the RS needs cache expiry, what must be done?
15. When a custom `OpaqueTokenIntrospector` bean replaces auto-config, what wiring problem can occur?
16. Should `csrf.disable()` from a bearer-only API be copied to an application with cookie sessions?
17. Can a revoked token still be accepted by the RS within the cache TTL?
18. When the AS returns HTTP 429, may it be cached as `active:false`?
19. Why must an AS timeout not create a fake authenticated principal?
20. If an app needs a 2-second timeout, is there a general `opaquetoken.read-timeout` key guaranteed to be supported by Boot?
21. Why can each introspection request place load on multiple AS/storage layers?
22. How do you prevent 500 requests with the same token from causing 500 introspection calls?
23. Why do 500 different junk tokens still require a rate limit/concurrency guard?
24. When a Kubernetes Secret is updated, does the introspector reliably reload the secret automatically?
25. Can a DPoP-bound token be used as plain Bearer if `cnf` is absent?
26. Why does `@WithMockUser` not prove the bearer introspection path?
27. What test is needed to distinguish 403 due to missing scope from 403 due to CSRF?
28. Should clients be allowed to set `X-Issuer` for the RS to choose an arbitrary AS?
29. Which metrics help detect AS caller auth failures and config drift?
30. Which steps must be completed before retiring credential C1 after rotation?
31. When upgrading the Spring Security version, which parts need to be rechecked?
32. Under what proven conditions is a deployment called fail closed?

## 34. Takeaways

**Spring Boot provides three core properties** to configure an OAuth2 Resource Server to verify opaque access tokens:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_SECRET}
```

These properties set up **the AS endpoint and how the RS authenticates when calling introspection**; they do not automatically solve all issuer/audience/scope/expiry/binding/object authorization.

**Protecting the API requires a real SecurityFilterChain**, a properly wired opaque provider/introspector, complete validation, and route- and object-level permission checks. **When the AS cannot verify a token, no successful Authentication may be created**; HTTP 429/503/timeout are operational conditions, distinct from an authoritative `active:false`.

**Externalized configuration is part of security**, not just a deployment convenience: profiles and overrides must be right, secrets protected/rotated, AS TLS trusted, caches kept within expiry, revocation lag measured, and logs free of raw bearer tokens.

A trustworthy implementation requires combining **properties + code policy + tests + operations**. Only when all four are consistent can the Resource Server be said to verify opaque tokens in alignment with system goals.

### Standards and reference guides

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token configuration, introspection, and authority mapping.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, `AuthenticationProvider`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matchers, scope authorities, and access policies.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, and config binding.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): dev/prod config and profile activation.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration and resource server integration.
- [Spring Boot Reference — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): type-safe binding and validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, token, grants, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller authentication/authorization, and response metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiry.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting the audience/resource of access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, sender-constrained access tokens, and proof replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.

*The endpoints, YAML/Kubernetes manifests, TTLs, timeouts, Java/JUnit code, test tokens, and additional `app.*` configurations in this lesson are examples. Do not assume that a custom property or API shown in the examples exists in every Spring Boot version. In real-world usage, consult the exact version's documentation, run tests against a test AS, and perform specialized Content QA in STEP 6.*
