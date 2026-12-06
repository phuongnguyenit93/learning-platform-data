# Configuring via YAML

## 1. Why is YAML configuration part of token security?

In a **Spring Boot** application acting as an **OAuth 2.0 Resource Server (RS)**, verifying an opaque access token usually requires contacting the **Authorization Server (AS)** via token introspection. The RS needs to know **which endpoint is trusted**, **which credentials are used to authenticate the RS to the AS**, whether the token is still valid, and whether the request has sufficient scope, the right audience, and the right business permissions.

The connection part is typically configured in `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

These are not merely configuration strings. If `introspection-uri` points to the wrong environment or is controlled by an attacker, the RS may send **raw bearer access tokens** to an untrusted server. If the RS's credentials are written into source, logs, or images, others can query the AS with the RS's privileges. If the application only checks `active=true` and omits audience/scope/tenant, a token valid for another API can be misused.

This lesson belongs to the **Spring Boot configuration** chapter, topic **Configuring via YAML**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module focuses on the opaque access token mechanism in OAuth 2.0, distinguishing it from JWTs, verifying via introspection, and designing safe management of scope, audience, expiration, revocation, caching, and fault tolerance.

> **Principle:** YAML declares **configuration inputs**; Spring Security and application code **enforce the security policy**. Not every property name invented in `application.yml` will cause the system to check audience, enable caching, or fail closed.

## 2. Lesson objectives and version scope

After this lesson, learners can:

1. Write the correct YAML properties for Spring Boot's opaque resource server.
2. Distinguish `application.yml`, profile-specific config, environment variables, container configuration, and secret stores.
3. Understand how Spring Boot **loads, prioritizes, and binds** configuration sources.
4. Connect YAML configuration to `SecurityFilterChain` and `OpaqueTokenIntrospector`.
5. Distinguish built-in properties from **custom properties requiring Java code**.
6. Avoid hardcoding secrets, use HTTPS, and implement secret rotation.
7. Set safe policies for audience, issuer, token type, expiry, scope, and resource permissions.
8. Handle timeouts/AS outages by **failing closed**, not treating dependency errors as a proven `active=false`.
9. Design caching and revocation SLOs responsibly, without assuming caching turns on automatically via YAML.
10. Test both **configuration binding** and the actual introspection flow, not only authorization unit tests.
11. Diagnose misconfigurations and write a pre-deployment checklist.

**Illustrative versions:** Java 17+, **Spring Boot 3.x and Spring Security 6.x**, **Servlet/MVC** application. Some builders/constructors may change or be deprecated in newer Spring Security versions; verify the actual version before using the code examples. **WebFlux** uses the reactive resource-server stack and `SecurityWebFilterChain`; do not copy the entire Java Servlet configuration.

## 3. Architecture: which layers does YAML pass through?

```mermaid
flowchart TD
    CFG[application.yml / ConfigData / Environment / Secrets] --> BIND[Spring Boot property binding]
    BIND --> OAUTH[Opaque Token Resource Server configuration]
    OAUTH --> CHAIN[SecurityFilterChain]
    CHAIN --> BEARER[BearerTokenAuthenticationFilter]
    BEARER --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[OpaqueTokenIntrospector]
    INTRO -->|Authenticated HTTPS POST| AS[Authorization Server introspection]
    AS --> STORE[(Token status, scope, audience, expiry)]
    INTRO --> PRINCIPAL[Verified principal + authorities]
    PRINCIPAL --> AUTHZ[Request authorization / method security]
    AUTHZ --> API[Business API + object/tenant policy]
```

A request follows this path:

```text
Client
  -- Authorization: Bearer <opaque-access-token> -->
Tasks Resource Server
  -- introspect(token, authenticated RS client) -->
Authorization Server
  -- active / aud / scope / exp / sub -->
Tasks Resource Server
  -- cho phép hay từ chối theo chính sách -->
Tasks API
```

Only authorized requests reach business logic. `SecurityFilterChain` must actually apply to that route; the mere presence of a property in YAML **does not prove every endpoint is protected**.

## 4. How do Resource Server, OAuth Client, and Authorization Server differ?

| Role | Access token usage | What needs to be configured? |
|---|---|---|
| **OAuth Client** | Obtains a token and sends it to an API. | Client registration/authorization flow, `client-id`, redirect URI, etc. per client type. |
| **Authorization Server** | Issues tokens, manages grants/state/revocation, implements introspection. | Token endpoint, introspection endpoint, Client authentication, and AS-owned policies. |
| **Resource Server** | Receives access tokens and checks validity/permissions to protect resources. | `resourceserver.opaquetoken.*`, `SecurityFilterChain`, authorization policy. |

**Do not equate the two kinds of "client-id":** an application can be both an OAuth Client calling another API and a Resource Server receiving tokens. In that case:

- `spring.security.oauth2.client.registration.*` belongs to **OAuth Client** configuration.
- `spring.security.oauth2.resourceserver.opaquetoken.client-id` is the **identity used by the RS to authenticate when calling introspection**.

Do not use a frontend public Client's credentials as server-to-server introspection credentials. Each RS should have its own appropriate identity and introspection permissions.

## 5. Dependencies: YAML does not replace required libraries

For Spring Boot MVC:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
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

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

If you want to use `/actuator/health` or metrics, you must add `spring-boot-starter-actuator` according to deployment scope:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-actuator")
```

Do not assume that merely adding `management.endpoints...` in YAML puts Actuator on the classpath. Manage dependencies via the corresponding Boot BOM/parent and check compatibility when upgrading.

## 6. Minimal `application.yml` configuration

Configuration example containing only what is needed for the RS:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Meaning:

| Property | Expected value | Consequence if wrong |
|---|---|---|
| `spring.application.name` | Application name used for operations. | Wrong tagging/logging; does not replace token verification. |
| `...opaquetoken.introspection-uri` | HTTPS URL to the introspection endpoint of a **trusted AS**. | Calls wrong AS/environment, sends raw bearer token to wrong destination. |
| `...opaquetoken.client-id` | RS identity when authenticating to the AS, per contract. | Not permitted to introspect or mixes privileges across RSs. |
| `...opaquetoken.client-secret` | Secret of the RS introspection client. | AS rejects it or secret leaks on misconfiguration. |

`introspection-uri` is the **URI to the token introspection endpoint** per RFC 7662, not:

- The user login page.
- The OAuth authorization endpoint `/authorize`.
- The OAuth token issuance endpoint `/token`.
- The JWT JWK Set URI.
- The Resource Server/Tasks API URL.

### 6.1. Do not put secrets directly in version-controlled YAML

Avoid:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: tasks-rs
          client-secret: "production-real-secret-here" # KHÔNG LÀM
```

A secret committed to Git can remain in repository history, CI artifacts, and caches even after removal in a later commit. If exposed, perform **credential rotation/incident handling** rather than just editing the YAML line.

### 6.2. Do not leave secret variables with an accidental empty default

Avoid in production:

```yaml
client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET:}
```

An empty default can hide configuration errors or let the application run in a state where integration is not guaranteed. When the system requires credentials, configuration should **fail fast** if missing or invalid, along with appropriate startup validation.

## 7. YAML: indentation, colons, data types, and strings

Spring Boot YAML is a hierarchical structure based on **whitespace**, unlike `application.properties` which uses flat keys.

### 7.1. Equivalent flat properties

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=${OAUTH2_INTROSPECTION_URI}
spring.security.oauth2.resourceserver.opaquetoken.client-id=${OAUTH2_INTROSPECTION_CLIENT_ID}
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Equivalent to the `spring → security → oauth2 → resourceserver → opaquetoken` hierarchy in YAML.

### 7.2. Wrong indentation prevents properties from binding properly

**Wrong** example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
        introspection-uri: https://auth.example.com/oauth2/introspect
```

Here `introspection-uri` is a sibling of `opaquetoken`, not a child of it. Spring may fail to bind the value to the expected property.

**Do not look at YAML "having the words introspection-uri" and conclude it is configured correctly.** Check property binding/conditions in startup tests.

### 7.3. Be careful with tabs and duplicate keys

- Use **spaces**, not tabs, for indentation.
- Do not repeat the same key in one mapping; duplicate YAML keys can cause errors or unexpected behavior depending on the parser/setup, so linters should detect them.
- Watch out for `:`, `#`, `{ }`, and values containing special characters: quote strings when needed.
- Do not change hyphens in a way that alters the property name so it no longer matches.

### 7.4. Exact name `opaquetoken`

The standard property path in the Spring Boot 3.x examples is:

```text
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri
spring.security.oauth2.resourceserver.opaquetoken.client-id
spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

Do not arbitrarily turn the segment into `opaque-token` and expect every arbitrary variant to be recognized by Spring Boot. For security-impacting configuration, prefer the **canonical property name** and verify actual metadata/binding.

### 7.5. Number, Boolean, and Duration

```yaml
server:
  port: 8080

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s
      deny-on-introspection-error: true
```

The fields under `app.security.opaque-token` here are **custom application properties**, **not Spring Security built-ins**. They only take effect if Java code binds/validates and uses them; for instance, `deny-on-introspection-error: true` **does not automatically enforce fail closed**.

## 8. Configuration paths: built-in vs. custom

| Group | Key | Automatically understood by the framework? |
|---|---|---|
| Built-in opaque introspection | `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Yes, with the right dependencies/configuration. |
| Built-in opaque introspection | `...opaquetoken.client-id` | Yes. |
| Built-in opaque introspection | `...opaquetoken.client-secret` | Yes. |
| Custom resource authorization | `app.security.opaque-token.expected-audience` | **No**, code must be written. |
| Custom HTTP timeout | `app.security.opaque-token.connect-timeout` | **Not** automatically applied to the HTTP introspection client. |
| Custom cache | `app.security.opaque-token.positive-cache-ttl` | **Does not** automatically enable caching. |
| Custom revocation target | `app.security.opaque-token.revocation-staleness-budget` | **Does not** automatically emit events/invalidations. |
| Custom tenant policy | `app.security.opaque-token.allowed-issuers` | **Does not** automatically implement multi-AS trust. |
| Built-in server port | `server.port` | Yes, for the HTTP server when supported by Boot. |
| Built-in Actuator exposure | `management.endpoints.web.exposure.include` | Yes, when Actuator is installed and the corresponding endpoint is available. |

A YAML file can be completely valid syntactically and loaded by Spring Boot, yet a **custom property with no code reading it** provides no security control whatsoever.

## 9. Does YAML configuration mean opaque token authentication is enabled?

**Not in every case.** Auto-configuration behavior depends on the Spring Boot version, dependencies, and beans declared by the user.

If the application **defines its own `SecurityFilterChain` bean**, ensure the API chain declares Resource Server:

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
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Dành cho REST API dùng Bearer header, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.POST, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

This is a chain without a restricting `securityMatcher`, so it acts as a fallback protecting HTTP requests of the servlet app (unless higher-priority chains exist). `permitAll` applies strictly to GET health.

### 9.1. Note on CSRF

`csrf.disable()` can be appropriate for a **stateless API that only accepts bearer tokens via the Authorization header**, because browsers do not automatically attach that header as a credential the way cookies work. However, if an API/BFF uses session cookies, **do not disable CSRF unconditionally**; a threat model and separate configuration are required.

### 9.2. Scopes into Spring authorities

When introspection returns:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write",
  "aud": "https://tasks-api.example.com"
}
```

Spring Security opaque token support typically maps scopes to authorities `SCOPE_tasks:read` and `SCOPE_tasks:write` via the default converter. `hasAuthority("SCOPE_tasks:read")` is a Spring check, not the raw scope string. If the application customizes the converter, test against the new contract.

### 9.3. Route authorization does not replace object permissions

A bearer token with `SCOPE_tasks:read` does not necessarily permit reading `task-42` belonging to another user/tenant. Method/service/database authorization is still needed for **subject, tenant, object ownership, and action**.

## 10. HTTP introspection: what request does this configuration actually generate?

A request to the RS:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo_token
```

The RS may query the AS (illustrating the RFC 7662 protocol):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_token&token_type_hint=access_token
```

`token_type_hint` is optional per RFC 7662, not a self-verification condition for token type. An introspection HTTP client may send the token without a hint; the AS must determine the token type and policy.

Example response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

**The AS confirms token status, while the RS decides whether the token is valid and authorized for the specific resource.** `active=true` does not prove on its own that the presenter holding the bearer token is the Client originally issued the token.

### 10.1. Fields to understand

| Field | Common meaning | Precautions |
|---|---|---|
| `active` | Boolean token status per AS/caller policy. | Do not accept string `"true"` or malformed responses. |
| `iss` | Issuer if provided by the AS. | AS trust may come from the configured endpoint; do not trust unverified input. |
| `client_id` | Associated OAuth Client. | Not a user ID; does not prove the bearer presenter. |
| `sub` | Subject/principal per token profile. | May be a service principal, not always a human. |
| `aud` | Intended audience/resource. | Must be compared against the RS's expected audience. |
| `scope` | Granted scopes. | Match exact tokens, not substring matching. |
| `exp` | Expiration, typically Unix epoch seconds in protocol JSON. | Libraries may convert types on the principal; do not extend validity via caching. |
| `token_type` | Token type per response/profile. | Do not accept refresh/ID tokens as access tokens. |

Not all metadata above is required to appear in every introspection response under RFC 7662. For **fields required for the RS to make a safe decision**, the AS–RS contract must guarantee the information or an equivalent binding mechanism; otherwise, reject.

## 11. Three introspection outcomes to distinguish

```text
A. HTTP 200: {"active":true, ...}
B. HTTP 200: {"active":false}
C. HTTP 401/403/5xx/timeout/TLS error/malformed response
```

| Outcome | Interpretation | Proper action |
|---|---|---|
| **A** | Token is accepted by the AS for the introspection caller; metadata still must be validated. | Check issuer/trust, audience, scope, expiry, sender binding, and business rights. |
| **B** | Token is not confirmed active by the AS. | Reject, do not guess the specific reason. |
| **C** | No trustworthy verification result. | **Fail closed** if no unexpired verified cache exists; classify dependency/config error. |

- AS HTTP 401 may indicate **wrong RS introspection client credentials**, not a conclusion that the bearer token was revoked.
- Timeout/HTTP 5xx means **unable to verify**; the token must not be treated as active.
- Spring's default HTTP status for dependency errors depends on the implementation/exception handler; do not assert that every case returns `503` unless configured and tested.
- Error responses to the Client must not disclose tokens, secrets, the full introspection endpoint, or reasons containing PII.

## 12. Audience and issuer validation: do not assume built-in YAML does enough

Suppose Tasks API receives a token from a valid AS, but:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

This token may be active **for Billing API**, not intended for Tasks. If Tasks relies only on `active=true` and scope while ignoring audience, there is a risk of **token substitution/cross-resource access**.

### 12.1. Expected audience can be declared in custom YAML

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      expected-issuer: "https://auth.example.com"
```

**Warning:** these are **not built-in Spring Boot OAuth2 opaque properties**. They **only become security policy if Java code binds and enforces them**.

### 12.2. Exact audience check

```text
Expected: https://tasks-api.example.com

Actual:   https://tasks-api.example.com
  => có thể hợp lệ, khi các điều kiện khác đạt

Actual:   https://tasks-api.example.com.attacker.test
  => từ chối

Actual:   https://billing-api.example.com
  => từ chối

Actual:   [https://tasks-api.example.com, https://reports-api.example.com]
  => phụ thuộc policy về multi-audience, vẫn phải có exact match
```

Do not use `String.startsWith`/`contains` to verify resource identifiers.

### 12.3. Does issuer always need to be in the response?

`iss` is metadata that the AS may provide under RFC 7662. In a single-AS model statically trusted by the RS via an HTTPS introspection endpoint and authenticated RS credentials, the **issuer trust context can be determined from configuration** per contract even if the AS does not return `iss`. If the RS requires `iss`, make it a contract requirement and reject when missing/wrong. Never take a self-declared `iss` from the caller as evidence.

## 13. Binding custom YAML with `@ConfigurationProperties`

Suppose you want to check audience and control configurable timeouts:

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s
```

Java record with Spring Boot 3.x:

```java
package example.tasks.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.opaque-token")
public record OpaqueTokenPolicyProperties(
    String expectedAudience,
    Duration connectTimeout,
    Duration readTimeout,
    Duration positiveCacheTtl
) {}
```

Register in configuration:

```java
package example.tasks.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(OpaqueTokenPolicyProperties.class)
public class TokenPolicyConfiguration {
}
```

**However, this is only binding.** You must use this record in the bean building `OpaqueTokenIntrospector`, cache policy, and validation. Without code consuming `positiveCacheTtl`, caching does not turn on by itself.

### 13.1. Validate at startup

For security-impacting properties, verify:

- `expectedAudience` is non-empty and matches the defined resource ID.
- Timeouts are positive and within the API's budget.
- Introspection URI is HTTPS and its host is on the trusted list.
- `client-id` and secret are provisioned for the right environment.
- Cache TTL does not exceed revocation staleness policy or remaining token life.
- Resource/issuer policy is completely declared before opening traffic.

Jakarta Bean Validation can be used on `@ConfigurationProperties` (requiring the appropriate validation dependency) or fail-fast validation code. Do not set default values like `expected-audience: "*"` to avoid startup errors.

## 14. Custom introspector: wiring YAML timeout and audience into Java code

### 14.1. Why is Java code needed?

Spring Boot lets you declare the URI and RS credentials with built-in properties, but parameters like **HTTP connect/read timeout**, **resource audience validation**, or **custom cache** typically need additional configuration on the introspection client/decorator. Custom YAML **does not automatically affect** network requests.

### 14.2. Servlet example, Spring Boot 3.x / Spring Security 6.x

An illustrative pattern using Spring Boot's `RestTemplateBuilder` to configure the connection:

```java
package example.tasks.security;

import example.tasks.config.OpaqueTokenPolicyProperties;
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        RestTemplateBuilder builder,
        OpaqueTokenPolicyProperties policy,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        var restOperations = builder
            .basicAuthentication(clientId, clientSecret)
            .setConnectTimeout(policy.connectTimeout())
            .setReadTimeout(policy.readTimeout())
            .build();

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri,
                restOperations
            );

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!audienceIncludes(
                aud,
                policy.expectedAudience()
            )) {
                throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                        "invalid_token",
                        "Token is not intended for this resource",
                        null
                    )
                );
            }

            return principal;
        };
    }

    private static boolean audienceIncludes(
        Object aud, String expected
    ) {
        if (expected == null || expected.isBlank()) {
            return false;
        }
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

**Version limitations:** `NimbusOpaqueTokenIntrospector` and `RestTemplateBuilder` have APIs/constructors that may change or be deprecated in newer versions. The example shows an option commonly used in Spring Security 6.x; when upgrading, use the introspector/client API recommended by the current version's documentation while preserving security invariants. The code snippet does not yet set up full issuer/type/exp/tenant validation, sender binding, caching, retry/circuit breaker, or production-grade error mapping.

### 14.3. Common pitfalls when customizing the bean

When providing your own `OpaqueTokenIntrospector` bean:

- You may **replace the default introspector** created by auto-configuration.
- Ensure the custom client **actually uses credentials from YAML** and connects to the right AS.
- Do not create a `RestTemplate` lacking Basic/mTLS/Client authentication and assume the AS received the identity.
- Test `active=false` and error responses; do not map HTTP 5xx errors into an authenticated principal.
- Do not write the raw `token` into exceptions/logs.
- If policy configuration requires `iss` or `token_type`, add intentional validation instead of trusting implicitly.

### 14.4. Why check audience after `delegate.introspect`?

Because `aud` must come from a **verified authoritative source**, not a string declared by the Client. Use data already authenticated by the AS to enforce policy for the RS itself.

### 14.5. `positiveCacheTtl` is not yet used

In the example, `positiveCacheTtl` is only bound, with **no cache implementation yet**. That is intentional: illustrating the difference between configuration and executing code. Do not claim the system has a 5s positive-cache TTL without actually building a cache, integrating it, measuring revocation SLO, and testing key isolation.

## 15. Spring Boot configuration source order and security implications

A Spring Boot application can receive properties from multiple sources:

- Defaults and packaged `application.yml`.
- External YAML files alongside the deployment.
- `application-{profile}.yml`.
- Environment variables.
- Java system properties.
- Command-line arguments.
- ConfigData imports, config server/secret integration if configured.
- Test properties during test runs.

**Precedence cannot be inferred merely from "which file is declared first".** Spring Boot has a specific `PropertySource` and ConfigData order by version. In many cases, environment variables/command-line arguments will **override** values in `application.yml`. Check effective config in the real environment using safe tools.

### 15.1. An override can switch the AS

Example packaged YAML:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth-prod.example.com/oauth2/introspect
```

Yet the environment sets:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI=https://auth-staging.example.com/oauth2/introspect
```

When the override takes effect, the production RS may send raw tokens to the **staging AS**. This is a potential security incident even if both hosts belong to the organization.

### 15.2. Preventing wrong-environment overrides

- Allowlist issuer/AS hostnames per deployment environment.
- Startup validation of HTTPS and expected identity.
- Infrastructure-as-code/review for critical environment variables.
- Separate secrets and config between production/staging.
- Do not log secrets when printing effective config; log only fingerprints/config versions and non-sensitive URLs per policy.
- Have negative tests for wrong-environment introspection URIs.

## 16. Relaxed binding and environment variables

Spring Boot supports relaxed binding to map kebab-case properties to uppercase underscore-separated environment variables.

Some examples:

| YAML/Property key | Environment variable |
|---|---|
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET` |
| `server.port` | `SERVER_PORT` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

It is not strictly necessary to use these long environment variable names; short placeholders like `OAUTH2_INTROSPECTION_URI` seen in the first example can be used. **However, you must understand the difference:** a variable matching the official property name can **override directly**; a placeholder variable substitutes at the declaration site.

### 16.1. Placeholders can have defaults

```yaml
server:
  port: ${SERVER_PORT:8080}
```

A default port of `8080` is usually reasonable for development environments. Conversely, unsafe defaults should not be set for production **client-secret, trusted issuer, audience, or introspection URI**.

### 16.2. Be careful when setting both a placeholder and a direct override

If the application has:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
```

while the environment also sets `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI`, the effective value may come from the direct property override, not the `OAUTH2_INTROSPECTION_URI` value you assumed. Reduce the number of configuration sources for a security property and enforce clear validation.

## 17. Profiles: development, staging, and production

Spring Boot allows separating configuration by environment, for example:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-prod.yml
```

This is an **illustrative diagram**, not requiring workers to create extra files. In a real application, common properties can go in `application.yml` and non-secret overrides in profile-specific files.

### 17.1. `application.yml` — shared section

```yaml
spring:
  application:
    name: tasks-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}

server:
  port: ${SERVER_PORT:8080}
```

### 17.2. `application-dev.yml` — non-secret customization for dev

```yaml
logging:
  level:
    org.springframework.security: INFO

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.dev.example.com"
      connect-timeout: 1s
      read-timeout: 2s
```

Dev still uses a **dev AS + dev credentials**; do not borrow production secrets as a quick workaround. Do not enable HTTP localhost introspection for production.

### 17.3. `application-prod.yml` — production policy

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never
```

**Note:** timeout/cache/expected audience under `app.security.opaque-token` only take effect when code uses them. `management.*` requires the Actuator dependency. YAML cannot install a caching/revocation system by itself.

### 17.4. Selecting profiles externally

```text
SPRING_PROFILES_ACTIVE=prod
```

Do not set `spring.profiles.active` inside a profile-activated document in a way unsupported by Boot. Manage profiles via controlled deployment configuration/CLI/environment.

### 17.5. Do not use profiles as the sole authorization boundary

`prod` is not a security authentication mechanism. If an attacker/operator has permission to alter environment variables, the profile can be changed. Production must have IAM, deployment approval, network/TLS trust, and independent validation.

## 18. Multi-document YAML and `spring.config.activate.on-profile`

Besides separate files, multiple documents can be used within the same `application.yml`, separated by `---`:

```yaml
spring:
  application:
    name: tasks-api

---
spring:
  config:
    activate:
      on-profile: dev

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.dev.example.com"

---
spring:
  config:
    activate:
      on-profile: prod

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
```

**Distinguish**:

- `---` is the YAML document separator.
- `spring.config.activate.on-profile` determines the condition for activating the document.
- `spring.profiles.active` is typically supplied via deployment environment or a valid location, not placed inside an already profile-activated document.
- A multi-document file must be binding-tested to avoid unintended values from ordering/overrides.

Do not use multi-document files to embed production secrets.

## 19. ConfigData import and external configuration

Spring Boot supports the `spring.config.import` mechanism to import configuration from external sources, depending on version/integration.

### 19.1. Importing an external config file

Illustrative example:

```yaml
spring:
  config:
    import: "file:/etc/tasks-api/config/application-secure.yml"
```

The path must reside within a managed deployment/trust boundary. If a required file does not exist, it should **fail startup**, not silently skip security configuration.

### 19.2. `optional:` should not be used casually for mandatory secrets

```yaml
spring:
  config:
    import: "optional:file:/etc/tasks-api/config/application-secure.yml"
```

`optional:` can be handy in local development, but if this file holds production **introspection credentials or trusted AS policy**, a missing file should be a detected error, not a reason to use an unsafe fallback.

### 19.3. Avoiding config drift

A configuration may come from:

```text
application.yml
    + application-prod.yml
    + external ConfigData
    + environment overrides
    + Kubernetes Secret / configuration injection
```

If you do not know the **final source of an effective property**, investigating an AS mismatch, secret rotation failure, or audience error becomes very difficult. Record config version/deployment revision in a controlled manner (without logging secrets) and test source precedence.

## 20. File-mounted secrets and `configtree:`

In some deployments, a secret manager/Kubernetes may provide credentials as mounted files instead of environment variables. Spring Boot has `configtree:` to bind filenames to properties.

An example:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/tasks-api/"
```

The secret mount may contain files named:

```text
/run/secrets/tasks-api/
    spring.security.oauth2.resourceserver.opaquetoken.client-id
    spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

Spring Boot can bind file contents by property name. You must check **readability, ownership, filesystem permissions, line endings/newlines, rotation**, and the platform's ConfigData priority.

### 20.1. Do not put secrets in `application.yml` as a "fallback"

When using configtree, avoid simultaneously writing literal production secrets into packaged YAML. If the secret mount fails, the application must error out / the deployment process must reject traffic per policy.

### 20.2. Reloading issues when secrets change

Do not assume Spring Boot will **automatically re-read all secrets/configtree and recreate the introspector at runtime** when files change. For many applications, a restart/rollout or dedicated refresh mechanism is required.

If the AS rotates the introspection client secret, design both:

- How the AS accepts the new credential and revokes the old credential.
- How the RS rolls out/reloads the new config in a controlled manner.
- Monitoring AS HTTP 401s for the introspection caller.
- Not failing open during the transition window.

## 21. Kubernetes: separating ConfigMap and Secret

A deployment may use:

- **ConfigMap** for the AS introspection URL, service name, expected audience, and non-secret timeouts.
- **Secret** or external secret integration for RS introspection credentials.
- Network policy/service identity so only the RS can call the AS per policy.
- Admission/deployment validation disallowing wrong-environment settings.

### 21.1. Illustrative environment injection

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tasks-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tasks-api
  template:
    metadata:
      labels:
        app: tasks-api
    spec:
      containers:
        - name: tasks-api
          image: registry.example.com/tasks-api:release-tag
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "prod"
            - name: OAUTH2_INTROSPECTION_URI
              valueFrom:
                configMapKeyRef:
                  name: tasks-api-auth-config
                  key: introspection-uri
            - name: OAUTH2_INTROSPECTION_CLIENT_ID
              valueFrom:
                secretKeyRef:
                  name: tasks-api-rs-credential
                  key: client-id
            - name: OAUTH2_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: tasks-api-rs-credential
                  key: client-secret
```

**This is an illustrative Kubernetes snippet**, not a complete production manifest: it lacks resources, probes, serviceAccount, network policies, securityContext, image digest, scheduling, and deployment controls. Do not store manifests containing secret values in plaintext.

### 21.2. Environment variables containing secrets are still sensitive data

`valueFrom.secretKeyRef` is better than hardcoding literals, but once injected, the secret can exist in process environment/memory and be read by sufficiently privileged actors. Protect pod exec, debugging dumps, crash reports, operator RBAC, and read permissions on K8s Secrets.

### 21.3. Do not use a plain ConfigMap for secrets

A ConfigMap is not a secrets store. Information such as `client-secret`, private keys, and mTLS keys must reside in a Secret/external store with appropriate encryption, RBAC, auditing, and lifecycle controls.

### 21.4. Startup and rollout configuration checks

When rolling out a new image:

1. Verify the right environment/profile.
2. Verify AS endpoint TLS.
3. Check that the RS introspection caller is accepted by the AS.
4. Run a synthetic token validation smoke test.
5. Confirm wrong audience/scope is rejected.
6. Check health/readiness matching the dependency strategy.
7. Do not admit a new pod to receive traffic if fail-closed security config is not right.

Readiness strategy needs to balance AS dependency and availability: a transient timeout should not necessarily kill the entire RS; yet protected requests must not be served when tokens cannot be verified and no valid cache exists.

## 22. Containers and environment variables

A container can receive environment variables at runtime:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-injected-securely>
SPRING_PROFILES_ACTIVE=prod
```

Do not put secrets in Dockerfile `ENV`, image layers, or misused `docker build --build-arg`. Docker Compose `environment` can also be committed/logged; prefer an appropriate secret source.

### 22.1. Untrusted environments

Do not mix dev/staging/prod OAuth Client identities and secrets. An opaque token is usually bound to a specific AS/issuer; **pointing to the wrong AS** not only causes `401` but can also leak tokens if the endpoint lies outside the approved trust domain.

### 22.2. Egress controls

If the RS can call any Internet host, a misconfigured introspection URL has a larger blast radius. Network policies/egress allowlists do not replace HTTPS identity verification, but serve as an additional layer of protection.

## 23. TLS, certificates, and reverse proxies

### 23.1. Where is HTTPS used?

- OAuth Client → RS uses HTTPS.
- RS → AS introspection uses HTTPS with certificate validation.
- If TLS terminates at a gateway/ingress, the upstream hop to the RS must be protected according to the threat model.
- Secret manager/config sources are accessed over authenticated and authorized channels.

### 23.2. Avoid "trust all" configurations

Do not disable hostname/certificate verification just because QA/prod environments hit truststore errors. Fix the certificate chain, CA bundle, hostname, mTLS setup, or trust configuration properly.

### 23.3. When the AS requires mTLS for the introspection caller

The built-in `client-id`/`client-secret` properties fit client authentication methods supported and configured by the introspector; if the AS requires **mTLS, private-key JWT, or a custom method**, a custom `RestOperations`/HTTP client or different integration may be needed.

**Do not assume filling in the three built-in properties automatically satisfies every OAuth client-authentication method.** Check the AS profile, certificate/private key lifecycle, and test the actual handshake/authorization.

### 23.4. Forwarded headers

If the RS sits behind a reverse proxy, `X-Forwarded-*`/`Forwarded` headers must be trusted in a controlled manner. Config such as `server.forward-headers-strategy` must be reviewed alongside proxy sanitization; do not trust Client-supplied verified identity or certificate headers.

## 24. Scope, authorization, and YAML are only part of the policy

Suppose a token:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

The RS can configure `hasAuthority("SCOPE_tasks:read")` for GET. However, if user 42 calls `GET /api/tasks/task-owned-by-user-77`, the business layer still must check ownership/tenant.

### 24.1. Do not automatically map scope to an admin role

`scope=tasks:read` does not mean `ROLE_ADMIN`; `client_id` does not mean user identity. If a custom claim-to-authority converter is needed, it must use introspection metadata **verified by the AS** and an allowlist policy.

### 24.2. Policy in YAML can be used, but must be enforced

Example:

```yaml
app:
  security:
    routes:
      tasks-read:
        required-scope: "tasks:read"
      tasks-delete:
        required-scope: "tasks:delete"
```

This is a **custom policy**, not Spring Security's default authorization configuration. If the application does not bind and connect this policy to an `AuthorizationManager` or `SecurityFilterChain`, it **does not protect requests**.

### 24.3. Risk of permitAll via conditional configuration

Do not have a production YAML flag like `security.enabled: false` that disables all auth via a mere environment override. If feature flags exist for testing, prevent them from activating in production via build/startup checks and access controls.

## 25. CSRF and CORS: what does YAML do?

### 25.1. CSRF

CSRF protection in Spring Security must primarily be decided in `HttpSecurity`, depending on credential types and browser behavior. For a **stateless Bearer-only API**, it can be disabled in the **API chain**. For a **cookie-based BFF**, CSRF protection is usually required.

A custom key such as:

```yaml
app:
  security:
    csrf-enabled: false
```

**does not automatically enable/disable Spring Security CSRF** unless code uses the property to build the chain. Nor should an arbitrary flag be created allowing production to disable CSRF app-wide.

### 25.2. CORS

CORS requires checking allowed origins/methods/headers and credentials policy. CORS config can live in a Java `CorsConfigurationSource`, MVC config, or custom application-bound properties.

Example custom app config:

```yaml
app:
  cors:
    allowed-origins:
      - "https://app.example.com"
    allowed-methods:
      - "GET"
      - "POST"
      - "DELETE"
```

**It is not a built-in Spring Security CORS policy merely because it sits in YAML.** You must configure `http.cors(...)`/`CorsConfigurationSource` or the corresponding integration and test preflight.

### 25.3. CORS does not authenticate tokens

CORS restricts browser scripts from reading cross-origin responses; it does not prevent someone holding a Bearer token from sending requests from cURL/backend. Do not move tokens to URL queries to bypass CORS preflight.

## 26. HTTP timeouts and connection budgets

Introspection can be a dependency on the critical path of every request when uncached. If the AS takes several seconds to respond, the RS is affected too.

### 26.1. Timeouts must be clearly defined

| Timeout/budget | Effect |
|---|---|
| Connect timeout | Prevents hanging indefinitely when unable to connect to the AS. |
| Read/response timeout | Bounds how long to wait for the AS to return a response. |
| Connection pool limits | Prevents every request from opening unbounded connections simultaneously. |
| Total request budget | RS needs enough time for introspection + business logic. |
| Retry policy | Prevents retry storms; does not retry indefinitely during AS outages. |
| Circuit breaker/bulkhead | Reduces cascading failures while still failing closed. |

### 26.2. Illustrative values

```yaml
app:
  security:
    opaque-token:
      connect-timeout: 2s
      read-timeout: 3s
```

These are **examples**, not standard SLOs. Values should be based on system latency/fault-tolerance targets and **must be used by a custom HTTP client** as shown in the `RestTemplateBuilder` section.

### 26.3. Timeout differs from invalid token

```text
AS trả {"active":false}       => token không được xác nhận active
AS timeout                   => chưa xác minh được token
AS HTTP 401 cho RS credential => sai caller auth/config
```

Do not lump all of them together as "token revoked" in logs/dashboards or silently allow the API to proceed.

## 27. Caching introspection: YAML does not enable caching by default

A team may want to reduce the number of introspection calls:

```yaml
app:
  security:
    opaque-token:
      positive-cache-ttl: 5s
      negative-cache-ttl: 1s
      max-cache-entries: 50000
```

**This is custom configuration**. Without a verified cache implementation/decorator properly integrated with `OpaqueTokenIntrospector`, these properties are just text.

### 27.1. Cache key

Do not use the raw bearer token as a Redis key or log label. Example:

```text
cache_key = HMAC_SHA256(
    cacheSecret,
    trustedIssuer + "|" +
    authenticatedRecipient + "|" +
    tokenType + "|" +
    rawToken
)
```

Keys must be partitioned by the appropriate trust domain; the HMAC secret is protected. Do not cache Billing's introspection response and reuse it for Tasks when metadata projections/authorization differ.

### 27.2. TTL and expiration

```text
positive_TTL <= min(
    configured_TTL,
    remaining_token_lifetime,
    revocation_staleness_budget
)
```

This is a **design principle**, not a mandatory RFC formula. Do not let a stale `active=true` extend a token past `exp` or past revocation commitments.

### 27.3. Negative cache

A negative cache can mitigate DoS, but an attacker sending millions of random tokens can inflate cardinality. Bound admission, size, and TTL; do not store raw junk tokens indefinitely.

### 27.4. Cache invalidation race

```text
T0: RS đọc active=true từ cache miss, chuẩn bị ghi.
T1: AS revoke và phát invalidation.
T2: RS xóa cache key.
T3: T0 ghi active=true cũ trở lại.
```

Merely doing `DEL` on a key is insufficient; versioning/tombstones/CAS or an architecture guaranteeing bounded staleness is needed. YAML TTL alone does not solve this race.

### 27.5. Do not cache object-level authorization indefinitely

Scopes and audiences can be cached briefly per token, whereas a user's permission on a specific task can change independently. Business policy needs its own data/TTL/versioning.

## 28. Revocation SLO and safe configuration

The AS can transition token T from `active=true` to `active=false` upon revocation. However, if the RS holds a positive cache, T may still be accepted until the cache expires or invalidation updates.

### 28.1. Illustrative timeline

```text
10:00:00 RS introspect T => active=true, cache valid until 10:00:10.
10:00:04 AS commit revoke T.
10:00:06 RS vẫn có thể dùng cached result nếu cache policy cho phép.
10:00:10 RS cache hết hạn, hỏi lại AS => active=false.
```

**Hypothetical SLO:** "The RS blocks a revoked token within at most 5 seconds". This is a product example, not an RFC default. With a 10-second cache TTL, the system can violate the promised SLO.

### 28.2. End-to-end checks required

- AS authoritative commit timestamp.
- AS cache/replica consistency.
- RS positive-cache valid-until.
- Event invalidation delay if present.
- Token expiration.
- Multi-region/routing and the time of the RS authorization decision.

### 28.3. A refresh token is not an access token

When a refresh token family is revoked, the AS must stop issuing successors per policy. For access tokens already issued from the grant, cascading revocation/invalidation at the RS depends on policy and implementation. Do not declare `status: revoked` in YAML as if it were a standard built-in feature.

## 29. Multi-issuer and multi-tenant: YAML configures trust, never takes trust from requests

An RS may have multiple Authorization Servers by tenant or partner. Major risk: taking `issuer`/`introspection_uri` from an unauthenticated request and sending the raw token to a Client-controlled host.

### 29.1. Illustrative trust registry configuration

```yaml
app:
  security:
    trusted-issuers:
      auth-main:
        issuer: "https://auth.example.com"
        introspection-uri: "https://auth.example.com/oauth2/introspect"
        expected-audience: "https://tasks-api.example.com"
      auth-partner:
        issuer: "https://auth.partner.example"
        introspection-uri: "https://auth.partner.example/oauth2/introspect"
        expected-audience: "https://tasks-api.example.com"
```

This is a **custom schema**. It does not cause Spring Boot to instantiate multiple introspectors or verify issuer routing; code is required to bind, validate, select the AS by **trusted context**, and partition caches.

### 29.2. Do not do this

```text
POST /api/tasks
X-Introspection-URI: https://attacker.test/introspect
Authorization: Bearer T

Resource Server:
  POST T tới URL từ X-Introspection-URI
```

This is a **credential exfiltration/SSRF** path.

### 29.3. Proper trust context

- Use verified route/tenant mappings from domain/service policy.
- Configure the trusted issuer registry in controlled deployments.
- Each AS has its own introspection credentials.
- Do not let Client input override the AS endpoint.
- Check response issuer/audience per contract and caller policy.
- Separate caches/logs/tenant metadata.
- Test that a token from issuer A is not automatically valid on a resource trusting only issuer B.

### 29.4. Is one `SecurityFilterChain` needed per issuer?

Not mandatory. Separate chains can be used if routes/hosts are distinct, or a custom authentication manager/introspector with trustworthy routing. The choice depends on architecture, but do not let a Bearer token that does not safely self-identify its issuer cause the RS to **try sending it to every AS** without policy: doing so can both leak tokens and create an oracle or uncontrolled traffic.

## 30. Spring Boot Actuator and the risk of exposing effective configuration

Actuator is useful for observing a service, yet configuration/environment endpoints may contain **infrastructure addresses, Client IDs, issuer/audience configurations, or secrets** depending on permissions/sanitization.

### 30.1. Narrow config exposure

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never
```

This is only a suggested configuration, not a substitute for network/admin access permissions. If metrics/Prometheus are desired, configure endpoints and authorization separately; do not expose all `/actuator/**` publicly.

### 30.2. Do not rely solely on secret sanitization

Some environments mask secret values on `env`/`configprops`, yet that is still no reason to let every user view those endpoints. Key names, values not recognized as secrets, endpoint host/Client metadata, or topology can still be exposed.

### 30.3. Health endpoint and AS outages

Health checks can:

- Check that the RS process is alive/liveness.
- Evaluate readiness when unable to serve protected traffic.
- Separately observe introspection dependency status.

Do not promise that **health 200** means every Bearer token can be introspected or that the AS is online. Depending on risk/availability, pods may be kept alive while protected APIs fail closed during an AS outage.

## 31. Logging configuration and protecting tokens/secrets

### 31.1. Logging level does not equal log redaction

```yaml
logging:
  level:
    org.springframework.security: INFO
    org.springframework.web: INFO
```

Reducing DEBUG may limit data, yet it **does not exclude** another proxy/application interceptor still logging the raw Authorization header. Redaction/field allowlisting must be applied at every hop.

### 31.2. Data that should not be logged

- Raw `Authorization: Bearer T`.
- Raw `client-secret`/Basic credentials of the introspection caller.
- Complete token responses or refresh tokens.
- Full introspection responses with unnecessary `sub`/PII.
- URL paths/queries containing tokens/authorization codes.
- TLS private keys, sensitive DPoP proofs.
- Unsanitized effective configuration objects.

### 31.3. Minimal safe audit record

```json
{
  "request_id": "req-demo-21",
  "resource_server": "tasks-api",
  "route_template": "/api/tasks/{id}",
  "auth_decision": "DENY_WRONG_AUDIENCE",
  "introspection_outcome": "SUCCESS_ACTIVE",
  "configured_issuer": "auth-main",
  "cache_source": "MISS"
}
```

If events need to be correlated by token, use a protected HMAC fingerprint with retention/access control; do not retain raw tokens or push high-cardinality fingerprints into public metric labels.

## 32. Testing YAML: from binding to real introspection

There are three distinct testing levels:

1. **Configuration-binding test:** does Spring read the right URI/Client credentials/custom expected audience/timeouts?
2. **Authorization unit/MockMvc test:** are HTTP methods/paths/scopes blocked properly?
3. **Integration test with a mock AS:** does the RS actually send introspection to the right endpoint/credentials and handle responses/trust/timeouts properly?

Do not conclude "OAuth introspection is integrated" just because `@WithMockUser` or `opaqueToken()` in `spring-security-test` returns HTTP 200. Those test helpers can create a fake authenticated principal and **skip the network call**.

### 32.1. Testing property binding

```text
Given:
  OAUTH2_INTROSPECTION_URI=https://auth-test.example/oauth2/introspect
  OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs-test
  OAUTH2_INTROSPECTION_CLIENT_SECRET=<synthetic-test-secret>
  app.security.opaque-token.expected-audience=https://tasks-api.test.example

When:
  Boot application context được khởi động với test profile

Then:
  Spring bind đúng giá trị
  Custom policy expectedAudience đúng
  Introspector dùng đúng URI và credential
  Không in secret trong startup logs
```

### 32.2. Integration test with a local mock AS

An HTTP mock server or WireMock/MockWebServer can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-test"
}
```

Send to the RS:

```http
GET /api/tasks/me HTTP/1.1
Authorization: Bearer synthetic-test-token
```

Verify that the mock server **receives POST introspection with the right Client authentication** and the API accepts the request when all policies pass. The sample token is synthetic test data, not a production access token.

### 32.3. AS errors to simulate

```text
A: HTTP 200, active=true, aud đúng, scope đúng
B: HTTP 200, active=false
C: HTTP 200, active=true, aud sai
D: HTTP 200, active=true, scope thiếu
E: HTTP 401, introspection caller credential sai
F: HTTP 500
G: timeout
H: malformed JSON hoặc "active": "true"
I: response thiếu metadata bắt buộc
```

Expected: A may pass, B rejected, C rejected, D returns 403 per HTTP policy, E–I fail closed/do not permit; HTTP status codes for dependency errors depend on custom mapping.

### 32.4. Testing precedence

Start the application context with `application.yml`, `application-prod.yml`, and controlled environment overrides. Assert that **effective introspection URI/audience/Client ID** match production expectations. Do not log raw secrets in assertion errors.

## 33. Testing with MockMvc: what is and is not proven?

Example:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void getTasksWithReadScopeIsAllowed() throws Exception {
    mvc.perform(get("/api/tasks/me")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_tasks:read")
            )))
        .andExpect(status().isOk());
}
```

The snippet **illustrates one test method**; it must be placed in a test class with `MockMvc`, importing `@Test` and the `spring-security-test` dependency. It tests request authorization rules using **simulated OAuth2 authentication**, and does not itself test AS introspection, YAML URI, TLS, or Client secret.

To verify that YAML configuration actually works, add integration tests sending a **raw synthetic Bearer header** to the RS against a mock AS with the right endpoint/config.

## 34. YAML configuration test matrix for opaque Resource Server

| # | Scenario | Expectation |
|---|---|---|
| 1 | YAML has valid `opaquetoken.introspection-uri`. | Boot binds the right trusted endpoint. |
| 2 | YAML has wrong indentation putting URI outside `opaquetoken`. | Startup/config test detects it, does not silently accept insecure state. |
| 3 | YAML misspells property segment `opaque-token`. | Binding test fails or reports unexpected configuration. |
| 4 | Missing required `client-secret`. | Fails fast/config validation; no fallback to anonymous introspection. |
| 5 | Literal secret in tracked `application.yml`. | Secret-scanning/review fails. |
| 6 | Environment overrides URI from prod to staging. | Startup trust allowlist/check detects mismatch. |
| 7 | `OAUTH2_INTROSPECTION_URI` missing. | Does not succeed startup with empty/wrong trusted URI. |
| 8 | Prod profile activated. | Production audience/issuer policy is effective accurately. |
| 9 | Dev profile accidentally active in prod. | Deployment assertion fails. |
| 10 | Multi-document YAML has wrong profile. | Configuration binding tests catch it. |
| 11 | Duplicate key for `spring.security`. | YAML linter/config review detects it. |
| 12 | Required `spring.config.import` file missing. | Startup does not ignore required secret/config. |
| 13 | `configtree:` secret mount has exact name. | Binds the right Client credentials. |
| 14 | Secret mount has permission error. | Does not accept insecure fallback. |
| 15 | Secret rotation while pod is running. | Clear rollout/reload exists, live reload is not assumed. |
| 16 | Kubernetes Secret does not exist. | Deployment/startup fails per policy. |
| 17 | Secret appears in container logs. | Security test/redaction fails. |
| 18 | Introspection URI is HTTP in production. | Startup trust/TLS policy rejects. |
| 19 | Invalid AS certificate. | TLS failure; RS does not bypass validation. |
| 20 | AS returns active=true, valid aud/scope. | Request may be permitted if object policy passes. |
| 21 | AS returns active=false. | RS rejects. |
| 22 | AS returns HTTP 401 due to wrong RS credentials. | Dependency caller auth failure, fail closed. |
| 23 | AS timeout. | Does not permit when no unexpired verified cache exists. |
| 24 | AS HTTP 5xx. | Does not permit, does not treat as verified inactive token. |
| 25 | AS returns malformed JSON. | Reject/fail closed. |
| 26 | `active="true"` as a string. | Does not accept malformed active field. |
| 27 | Active token yet Billing `aud`. | Tasks rejects via explicit audience policy. |
| 28 | Audience URL has attacker-spoofed prefix. | Exact matching rejects. |
| 29 | Token missing `aud` under mandatory policy. | Rejects, unless a clearly defined trusted equivalent binding exists. |
| 30 | Active token, missing scope. | HTTP authorization denies. |
| 31 | Scope `tasks:read-all`, requires `tasks:read`. | Does not substring match. |
| 32 | Expired token yet active cache still has entry. | Rejects due to expiry. |
| 33 | Token revoked by AS. | RS denies within revocation SLO. |
| 34 | Custom cache TTL declared yet unused in code. | Test/architecture review detects cache is inactive. |
| 35 | Cache key uses raw token. | Disallowed in production; use protected digest/namespace. |
| 36 | Tasks' cached response reused for Billing. | Isolation by RS/issuer/audience works. |
| 37 | Negative cache flooded with random tokens. | Bounded cache/cardinality/rate limiting. |
| 38 | Stale active=true overwrites invalidation after revoke. | Versioning/tombstone/consistency prevents it. |
| 39 | Multi-AS trust map accepts Client-sent URL. | SSRF/token exfiltration is prevented. |
| 40 | Issuer A token sent to RS trusting only issuer B. | Rejects per issuer/trust contract. |
| 41 | Client Credentials principal treated as a user. | Domain authorization denies. |
| 42 | Right scope yet user has wrong tenant/object. | Business authorization denies. |
| 43 | Custom SecurityFilterChain forgets `opaqueToken()`. | Integration test detects Bearer auth is not running. |
| 44 | Multiple chains with no fallback. | Security test detects bypassed routes. |
| 45 | Broad `permitAll` before protected routes. | Negative tests fail, fix order. |
| 46 | Valid browser CORS preflight. | Preflight succeeds without opening all protected APIs. |
| 47 | Cookie-based BFF copies `csrf.disable()`. | Security review/test blocks missing CSRF protection. |
| 48 | Public Actuator `env/configprops`. | Deployment security test fails. |
| 49 | Actuator health allows tokenless GET. | Matches policy without leaking details. |
| 50 | Proxy logs raw `Authorization` or query token. | Log redaction test detects and blocks. |
| 51 | Boot logs effective YAML containing client-secret. | Sanitization/privacy test fails. |
| 52 | Wrong-alg JWT token sent to opaque RS. | Not auto-accepted because token has JWT structure. |
| 53 | Refresh token sent to RS as access token. | RS/AS policy rejects token type. |
| 54 | Mock `opaqueToken()` test passes yet AS integration unconfigured. | CI requires separate integration test. |
| 55 | Test changes AS `client-secret` on mock server. | RS fails properly on old credential and works after rotation. |
| 56 | Multi-node RS with stale cache and AS revoke. | Revoke SLO measured end-to-end across regions. |
| 57 | Startup has empty expected-audience custom property. | Fails fast, does not default to accept-all. |
| 58 | YAML timeout is `3s` yet custom client does not use it. | Timeout-measuring test detects mismatch. |
| 59 | AS outage makes ops toggle `permitAll` via flag. | No production fail-open path exists. |
| 60 | Full synthetic flow issue → call API → revoke → deny. | Verifies token/aud/scope/object policy and cache behavior. |

### 34.1. "No token" testing is mandatory

If the API returns `200` without a Bearer token, the cause may be a non-matching chain, overly broad `permitAll`, or a test injecting mock authentication. Direct negative request testing catches this early.

### 34.2. Separate "wrong audience" testing

`active=true` is not enough. Integration tests must have the AS return `aud=billing-api` to Tasks and assert rejection. If the test still gets `200`, the YAML expected audience may **not yet be enforced in code**.

### 34.3. Testing secret rotation

Using test credentials, have the AS accept the new secret and reject the old secret; roll out RS config and verify introspection still works. Do not use raw production secrets in logs or test reports.

## 35. Troubleshooting: finding the wrong property from symptoms

| Symptom | Possible cause | What to check |
|---|---|---|
| Startup fails due to missing URI/credentials. | Placeholder missing env, wrong key, ConfigData import error. | Check binding and environment injection. |
| API returns 401 despite valid token. | Wrong AS/secret/TLS, active=false, aud policy rejection. | AS audit and classified HTTP outcomes; do not log token. |
| API returns 403 despite `tasks:read`. | `SCOPE_` authority mapping, method rule, business policy. | Spring Authentication authorities and route. |
| AS introspection returns HTTP 401. | Wrong RS client-id/secret or not allowed to introspect by AS. | Credentials/profile/registration. |
| AS times out, RS hangs for seconds. | HTTP client timeouts not bound/used. | Custom HTTP client and connection budget. |
| YAML declares `positive-cache-ttl` yet AS receives every request. | No cache implementation/decorator. | Inspect wiring and cache metrics. |
| After revoke, API still returns 200 for a few seconds. | RS/AS cache, replication, invalidation. | Measure SLO from commit to RS deny. |
| Billing token accepted by Tasks. | Audience validation not enforced. | Check custom introspector/authorization policy. |
| Prod queries staging AS. | Environment override, profile/config drift. | Inspect safe effective URI and config provenance. |
| Browser preflight fails. | CORS not wired or security filter blocks OPTIONS. | Test CORS/chain matching. |
| `/api/v2` unexpectedly public. | Narrow `securityMatcher`, missing fallback. | Check matchers/default deny. |
| Actuator endpoints expose configuration. | Broad exposure, missing auth/access restrictions. | `management.endpoints.web.exposure.*` and network policy. |
| Pod restarts and loses AS connectivity. | Secret mount permissions/configtree path or TLS trust. | Redacted pod startup logs, file ACLs, AS client auth. |
| Dev app reads production secrets. | Wrong ConfigData/secret manager scope. | IAM, namespaces, environment validation. |
| Valid YAML yet custom property has no effect. | No `@ConfigurationProperties` or consumer code. | Test binding and functional behavior. |
| MockMvc passes yet production Bearer request gets 401. | Mock bypasses introspection, wrong AS config. | Integration test with test introspection endpoint. |

**Do not use `permitAll()`, disable TLS verification, or hardcode a fallback secret** to fix configuration errors. Those options turn an operational incident into a security vulnerability.

## 36. Runbook when a YAML change breaks OAuth security

### Step 1 — Identify the change

Record the deployment revision, changes to `application.yml`/profiles/external config, and environment variables **by name**, without recording raw secrets. Check which config source is overriding the value.

### Step 2 — Classify the failure

- Wrong host/environment for introspection URI?
- Wrong caller `client-id`/secret?
- TLS trust or certificate rotation?
- Timeout/connection pool?
- Audience/issuer/scope custom policy?
- SecurityFilterChain not enabling opaque token?
- Stale cache/replica after revoke?

### Step 3 — Stay safe while remediating

Protected endpoints **fail closed** without trustworthy token verification; do not change rules to `permitAll`. During a major outage, apply controlled rollout/rollback and rate limiting/bulkheads, without dropping authorization.

### Step 4 — Restore trusted configuration

Fix the effective URI/credentials/truststore/timeouts/custom policy; if a secret leaked, rotate and revoke within scope. Verify source provenance, not just the packaged YAML file.

### Step 5 — Verify behavior

Send synthetic valid tokens, unknown tokens, wrong-audience tokens, and missing-scope tokens to the RS. Verify the real/mock AS endpoint receives the right requests and client identity, and the API returns proper allow/deny.

### Step 6 — Verify revocation/caching

If the change involves caching, measure AS revoke commit → RS denial and check for stale writes/overdue positive cache. Do not promise "instant revocation" solely from an HTTP 200 on an admin endpoint.

### Step 7 — Review sensitive data

Check whether logs/APM/Actuator/CI/CD ever contained raw secrets/Authorization headers/effective config. Apply retention/redaction and incident handling if a leak occurred.

### Step 8 — Add regression tests

Add configuration binding tests, integration introspection tests, security chain negative tests, and deployment preflight validation for the root cause.

## 37. Pre-production-deployment checklist

1. Does the application have the right Spring Boot/Spring Security versions, dependencies, and Servlet/WebFlux stack?
2. Does `application.yml` use the exact keys `spring.security.oauth2.resourceserver.opaquetoken.*`?
3. Is `introspection-uri` a trusted AS HTTPS endpoint, not taken from requests?
4. Are `client-id`/`client-secret` the credentials of the **RS introspection caller**, not a public Client?
5. Are secrets injected securely from a secret manager/K8s Secret/configtree, not committed to Git?
6. Is there a source precedence/override audit and check of the right environment profile/issuer?
7. Does a custom `SecurityFilterChain` explicitly enable `opaqueToken()`?
8. Is there a **default deny/fallback** and proper chain ordering?
9. Is scope mapping using `SCOPE_` properly and exact authority checks?
10. Is there exact audience and issuer trust validation per the AS–RS contract?
11. Are token type/expiry/sender binding checked if required by the profile?
12. Is there object-level/tenant authorization after the filter chain?
13. Are custom `@ConfigurationProperties` validated and backed by real **consumer code**?
14. Are timeouts attached to the HTTP introspection client with proper backpressure/circuit breaker?
15. Is there no fail-open on AS timeout/5xx/malformed/RS credential errors?
16. Does caching (if any) use a protected digest, context partitioning, and bounded TTL?
17. Is the revocation SLO defined and measured in practice across multi-region RSs?
18. Are TLS/mTLS certificates valid without disabling hostname verification?
19. Do CORS/CSRF policies match a Bearer-only API vs. a BFF cookie app?
20. Are Actuator `env/configprops` non-public and health details free of internal data leaks?
21. Are logs/traces/CI/CD free of raw tokens, Client secrets, or full introspection payloads?
22. Are there tests for missing token, wrong audience, insufficient scope, wrong tenant/object, and active=false?
23. Are there tests for AS HTTP 401/timeout/5xx verifying fail-closed behavior?
24. Are there tests for profile overrides/ConfigData/secret rotation?
25. Is there an integration test actually calling a test introspection endpoint, not just MockMvc mocked `opaqueToken()`?
26. Is there a rollback/containment runbook that does not disable security on bad deploys?
27. Are there assigned owners for config, secret rotation, AS trust registry, and security audits?

## 38. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Having `application.yml` means Spring automatically protects every route." | Requires the right dependencies, proper SecurityFilterChain, matchers, and negative tests. |
| "`client-id`/`client-secret` belong to the frontend OAuth Client." | Under `resourceserver.opaquetoken`, those are the RS introspection caller credentials. |
| "`introspection-uri` can be `/oauth2/token`." | It must be the introspection endpoint per the AS contract. |
| "An opaque token is an undecodable JWT." | Opaque tokens do not require JWT structure; the RS relies on the AS/contract. |
| "Spring automatically checks every opaque token's audience from YAML." | Do not assume this; explicit audience policy/binding and tests are needed. |
| "`app.security.expected-audience` is built-in." | Custom properties have no effect unless bound and used. |
| "Adding `positive-cache-ttl: 5s` automatically enables introspection caching." | An integrated cache implementation is required. |
| "`active=true` is enough to permit any endpoint." | Issuer, aud, scope, exp, sender proof, and object/tenant authorization still apply. |
| "AS returning 401 means the Bearer token is inactive." | The caller introspection client credentials may be wrong. |
| "On timeout, just let it through to avoid an outage." | Fail open is a vulnerability; use an unexpired verified cache or fail closed. |
| "Spring stateless means no form/cookie CSRF is ever needed." | CSRF depends on browser auto-sent credentials and the specific chain. |
| "One narrow `SecurityFilterChain` is enough for the app." | Requests not matching any chain can bypass protection; a fallback is needed. |
| "`SPRING_PROFILES_ACTIVE=prod` is an IAM mechanism." | Profile is config selection, not a guarantee of deployment integrity. |
| "Mounting a Kubernetes Secret means nobody can read the secret." | Secrets can still exist in process/memory and need RBAC/operational controls. |
| "`configtree:` reloads secrets live automatically." | Not by default; a restart/refresh strategy must be defined. |
| "JWT can replace opaque without changing RS config." | JWT and opaque have different verification modes and revocation tradeoffs. |
| "Lowering logging level guarantees no token leaks." | Every proxy/collector/custom interceptor still needs redaction. |
| "An `opaqueToken()` test proves AS connectivity is right." | The test helper can bypass introspection; an integration test is needed. |
| "Once a token expires, caches/logs delete it automatically." | Expiry and data retention/cache TTL are separate lifecycles. |
| "Revoking at the AS takes effect instantaneously at every RS." | Caches/replicas/event delays and revocation SLOs must be verified. |

## 39. Self-check questions

**1.** Which property declares the introspection endpoint for a Spring Boot opaque Resource Server?  
**Answer:** `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.

**2.** Whose secret is `...opaquetoken.client-secret`?  
**Answer:** The credential the RS uses to authenticate itself when calling AS introspection, not automatically the OAuth Client secret of a browser/mobile app.

**3.** Can you configure `app.security.opaque-token.expected-audience` and consider Tasks API to already be checking audience?  
**Answer:** No. This is a custom property; Java code is required to bind, validate, and enforce audience, along with integration tests.

**4.** Why should production `client-secret` not be hardcoded in `application.yml`?  
**Answer:** The secret can leak through Git history, CI artifacts, images, and config access. Use a secret manager/secure injection; if exposed, rotate it.

**5.** Both `application.yml` and environment variables declare the introspection URI. Which value is used?  
**Answer:** It depends on Spring Boot's precedence; environment variables can often override ConfigData. Check effective properties and trust policy rather than guessing from files.

**6.** Does the Spring Boot `prod` profile automatically prevent staff from running the app with a dev secret?  
**Answer:** No. Profiles only select config; deployment IAM, secret isolation, and startup verification must protect it.

**7.** Is `spring.config.import: "optional:file:..."` suitable for required secrets?  
**Answer:** Usually not for production; a missing critical file should fail startup rather than being silently skipped.

**8.** A custom `SecurityFilterChain` has the opaque YAML properties but lacks `oauth2ResourceServer().opaqueToken()`. Is the token guaranteed to be introspected?  
**Answer:** No. The Resource Server DSL/wiring must be properly declared and integration tested.

**9.** AS introspection returns HTTP 200 `active=false`. Can you conclude the token was revoked?  
**Answer:** Not necessarily. The token could be unknown, expired, revoked, or undisclosed; the RS only knows the AS does not accept the token.

**10.** AS returns HTTP 401 because the RS introspection client secret is wrong. Should the RS grant API access?  
**Answer:** No. This is a dependency caller-authentication failure; it must fail closed when no unexpired verified cache exists.

**11.** Why is `active=true` insufficient for Tasks API to allow a Billing token?  
**Answer:** Tasks must check **expected audience**; tokens valid yet intended for another resource must be rejected.

**12.** What authority does Spring's default typically map `scope=tasks:read` to?  
**Answer:** `SCOPE_tasks:read`.

**13.** Why is checking scope by substring wrong?  
**Answer:** `tasks:read-all` may contain `tasks:read` as a substring yet is a different scope; scope tokens must be parsed and exact-matched.

**14.** Should `positive-cache-ttl: 1h` be set to reduce AS load?  
**Answer:** Not automatically. If a cache implementation exists, TTL must respect remaining expiration, revocation staleness SLO, and privacy/security policies.

**15.** A token is revoked, the AS has committed, yet the RS still accepts it within the cache window. What needs to be examined?  
**Answer:** AS commit time, RS cached valid-until, AS cache/replicas, invalidation delay, token `exp`, and end-to-end revocation SLO.

**16.** Does mounting a K8s Secret with `env.valueFrom.secretKeyRef` automatically protect against all secret leaks?  
**Answer:** No. The secret still resides in process environment/memory; RBAC, namespace isolation, debug/export controls, and rotation are needed.

**17.** Does CORS replace checking the Bearer token?  
**Answer:** No. CORS only governs browser cross-origin behavior; it neither authenticates tokens nor blocks server-side Clients.

**18.** Is it appropriate for an RS to accept Bearer tokens from URL `?access_token=...` for download convenience?  
**Answer:** Not recommended; URLs easily leak in logs/history/analytics. Prefer the Authorization header or a reviewed short-lived resource-specific ticket architecture.

**19.** Why should Clients not be allowed to decide the introspection URL via an HTTP header?  
**Answer:** An attacker can make the RS send raw bearer tokens to a host they control, causing exfiltration/SSRF.

**20.** Does a MockMvc `opaqueToken()` test verify the real YAML introspection URI?  
**Answer:** No. The test helper creates an authenticated principal; integration tests calling a mock AS are needed to verify endpoint/credentials/response/error behavior.

**21.** If YAML specifies a 2s timeout yet code does not use it, what is the actual timeout?  
**Answer:** It cannot be inferred from custom YAML; the HTTP client uses defaults or other settings. Measure/test and inspect bean wiring.

**22.** What risks exist when Boot Actuator `/env` or `/configprops` are publicly enabled?  
**Answer:** They can expose configuration/property names/metadata or improperly sanitized secrets. Exposure and viewing permissions must be restricted.

**23.** Why should audience be validated at startup?  
**Answer:** To avoid an empty, wrong-environment, or "*" expected audience unintentionally opening RS permissions; tokens still must be checked on every incoming request.

**24.** Should a multi-AS opaque token system select the introspection endpoint from a Client-declared `iss`?  
**Answer:** No. Trusted routing/registry and issuer policy are needed; do not send raw tokens to unverified URLs.

**25.** What is the most important thing when reviewing a Resource Server's `application.yml`?  
**Answer:** Distinguish **bound configuration** from **enforced security controls**; verify the right AS/credentials and secret hygiene, SecurityFilterChain, audience/scope/issuer/object policies, fail-closed behavior, cache/revocation SLOs, and integration tests.

## 40. Suggested hands-on exercises

### 40.1. Exercise A — Configuring a local mock AS

Create a Boot 3.x MVC app, `application.yml` using placeholders, and a mock introspection server in tests. Write routes:

```text
GET /api/tasks/me       -> requires tasks:read
POST /api/tasks         -> requires tasks:write
Other API endpoints     -> deny
```

Verify:

- Missing Bearer → 401.
- `active=true`, right aud/scope → allow.
- `active=false` → reject.
- `active=true` yet wrong aud → reject.
- Missing scope → 403.
- AS timeout → fail closed.

### 40.2. Exercise B — Switching from literal secret to injected secret

Replace `client-secret: "..."` with `${OAUTH2_INTROSPECTION_CLIENT_SECRET}` and configure a test environment. Ensure startup fails if the secret is missing, with no raw secret in logs.

### 40.3. Exercise C — Profiles and precedence

Create two profiles `dev`/`prod` with different expected audiences. Apply an unexpected environment override and prove startup validation catches the wrong environment.

### 40.4. Exercise D — Cache with revocation SLO

Design a cached introspector (without assuming Spring caches automatically). Verify revoked tokens across regions are blocked before the committed deadline, including cache invalidation races.

### 40.5. Exercise E — Secret rotation without fail-open

Have the test AS server require a new secret and roll out the new RS config. Verify the secret-mismatch window returns an authentication dependency error without opening the API without tokens. After rollout, verify authorized requests succeed again.

## 41. References

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): sources, property precedence, YAML, profiles, ConfigData, `configtree:`.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `application-{profile}.yml`, activating profiles, and profile-specific configuration.
- [Spring Boot Reference — Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): security auto-configuration and Resource Server support.
- [Spring Boot Reference — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): management endpoint exposure and security concerns.
- [Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, custom introspector, and OAuth scopes.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`, `FilterChainProxy`, and matching.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers, authorization policy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, scope, Client authentication, and access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, error responses, and URI-token leakage risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, and introspection caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and grant-related considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh rotation/sender constraints and modernizing OAuth security.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT vs opaque validation differences.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender binding, not auto-enabled via opaque YAML.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication/sender-bound tokens.

**Conclusion:** **Configuring via YAML** helps a Spring Boot Resource Server determine the **AS introspection endpoint and the identity used to authenticate the RS**, yet an `application.yml` file **does not automatically guarantee every OAuth policy**. For opaque access tokens, the system requires a **proper SecurityFilterChain**, metadata validation (`active`, issuer/trust, audience, scope, expiration, token type), object/tenant permissions, secret management, TLS, startup validation, timeouts, and fail-closed behavior. Caching and revocation SLOs must be actually implemented/measured, and **cannot be declared merely through custom properties**. Use profiles, ConfigData, environment/Kubernetes secrets, and controlled configuration precedence; verify with **integration introspection tests, security-negative tests, and operations that do not leak credentials**.
