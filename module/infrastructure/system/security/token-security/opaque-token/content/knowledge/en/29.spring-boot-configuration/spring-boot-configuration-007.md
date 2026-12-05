# Profile-Specific Configuration

> **Chapter:** Spring Boot configuration  
> **Lesson:** Profile-specific configuration  
> **Scope:** Spring Boot + Spring Security Resource Server using OAuth 2.0 opaque access tokens. The Resource Server (RS) verifies tokens via the Authorization Server (AS) using RFC 7662 introspection, checking scope, audience, lifetime, revocation, and tenant boundaries.  
> **Objective:** Design consistent `local`/`dev`/`test`/`staging`/`prod` configurations, understand PropertySource precedence, use `application-{profile}.yml`, `spring.config.activate.on-profile`, `@Profile`, and externalized configuration, protect introspection credentials, keep authentication fail-closed, and test without downgrade paths across environments.

## 1. What is profile-specific configuration?

A **Spring Profile** is the name of a set of Spring configuration conditions: when the profile is active, Spring Boot can load the corresponding configuration documents and Spring Framework can instantiate beans with a matching `@Profile` condition.

For example, the same Java artifact is deployed across environments:

```text
local   -> AS /introspect chạy trên máy developer
dev     -> AS development, dùng test account
test    -> AS mock/fixture hoặc test container, token giả
staging -> AS staging, identity/credential riêng
prod    -> AS production, mTLS/TLS, secret manager, monitoring thật
```

The goal is not to create five codebases. A single **application codebase and a unified set of security controls** are used across multiple environments, while values that legitimately differ are provided per profile.

For example, three standard Spring Boot properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

The values in this lesson are **illustrative**. Do not create or store real production secrets in committed configuration documents.

## 2. Why do profiles matter for opaque access tokens?

An opaque access token differs from a JWT that an RS verifies locally with a public key: for introspection, the RS typically needs to **call an AS endpoint with its own credential** and receive dynamic metadata.

Profiles can differ in:

| Aspect | Can differ by environment | Must never be inferred |
| --- | --- | --- |
| Introspection URI | Environment-appropriate host/port/issuer | "If the AS is unreachable, accept the token" |
| RS client credential | Separate ID/secret/cert per environment | Sharing the production secret locally |
| Timeout/retry/circuit breaker | Performance policy per SLO | Skipping token verification on timeout |
| Cache TTL | Bounded to fit the revocation SLA | Caching `active:true` indefinitely |
| Audience and scope namespace | Resource/issuer name per environment | Disabling audience checks in dev/staging |
| Logging/metrics | Different operational verbosity | Logging raw bearer tokens or client secrets |
| TLS/trust anchors | Internal CA in test, standard PKI in production | `trust-all-certificates` in production |
| Test introspector | Only in isolated test environments | Mock `active:true` leaking into deployment |

**Profiles control configuration, not an authorization mechanism.** A `dev` configuration may use a mock AS for fake data, but it must never have a blanket rule like `if (dev) return authenticated` on all unchecked requests.

Because an access token is a bearer secret if not sender-constrained, **the wrong profile** does not merely cause connection errors: it can cause production tokens to be sent to a mock AS or cause the application to use an overly permissive authentication configuration.

## 3. Architecture diagram: same code, different PropertySource

```mermaid
flowchart TD
    JAR[Một Spring Boot application artifact] --> ENV[Spring Environment]
    BASE[application.yml] --> ENV
    PROFILE[application-{profile}.yml] --> ENV
    EXTERNAL[Env vars / external config / secret provider] --> ENV
    ACT[spring.profiles.active] --> ENV
    ENV --> BIND[Boot property binding]
    BIND --> SEC[SecurityFilterChain - authentication/authorization cố định]
    BIND --> INT[OpaqueTokenIntrospector - endpoint/credential theo môi trường]
    SEC --> REQ[HTTP API request + Bearer token]
    REQ --> INT
    INT --> AS[Authorization Server của môi trường]
    AS -->|active, scope, aud, exp| SEC
    SEC --> AUTHZ[API authorization + owner/tenant ACL]
```

The security model uses **two layers**:

- **Fixed:** enable OAuth Resource Server, protect endpoints, verify Bearer token/introspection, and check scope/audience/ACL.
- **Deployment-variable:** AS address, credentials, trust store, timeouts, cache SLO, metrics endpoints, log levels.

If a business policy genuinely differs by environment, that difference must be explicitly documented and tested, rather than using a profile to implicitly grant extra permissions.

## 4. Distinguishing profiles, properties, and secrets

| Component | Example | Role |
| --- | --- | --- |
| **Profile name** | `prod` | Selects the active set of configurations/beans |
| **Property key** | `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Value Spring Boot uses to configure the AS |
| **Config data** | `application-prod.yml` | A source of values for properties |
| **OS environment variable** | `OAUTH_INTROSPECTION_CLIENT_SECRET` | Deployment configuration source, suitable for providing secrets under control |
| **Secret manager/volume** | Mount file from Kubernetes Secret/Vault | Supplies credentials without embedding them in Git |
| **`@Profile`** | `@Profile("test")` | Bean creation condition |
| **`@ActiveProfiles`** | `@ActiveProfiles("test")` | Selects profiles when running Spring Test |

Do not use a profile name as a secret: any component with permission to read runtime configuration can usually tell which profile is active. Do not use `spring.profiles.active` in place of authentication or tenant routing.

### Two different questions

1. **Which environment is the application running in?** — profile, external config, and deployment environment.
2. **Which resources is the request allowed to access?** — bearer token, introspection, scope, audience, owner/tenant, and authorization rules.

A request in the `prod` environment **does not automatically become trusted** just because the application has the prod profile enabled.

## 5. Sound configuration structure

A Spring Boot application may use:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml

src/test/resources/
  application-test.yml
```

The names here are a **recommended pattern**, not a mandatory set of filenames required by Spring Boot.

Spring Boot looks for `application.yml`/`application.yaml`/`application.properties`, then evaluates `application-{profile}.*` variants when the corresponding profile is active. Test files should reside in `src/test/resources` so they are **not packaged into the production artifact**.

Design priorities:

- `application.yml` holds common **safe and non-secret** values.
- Profile-specific files hold environment-specific URIs, non-secret tuning, and logical resource IDs.
- Real secrets are received from environment variables or a secret manager.
- Test/mock profiles do not create "accept all" beans in the main artifact.
- `SecurityFilterChain` still enforces security in every environment.
- Production has no default secret or default introspection URL pointing to localhost.

## 6. How to activate profiles properly

Common mechanisms:

### Environment variable

```bash
export SPRING_PROFILES_ACTIVE=prod
java -jar orders-api.jar
```

### Command-line argument

```bash
java -jar orders-api.jar --spring.profiles.active=staging
```

### Java system property

```bash
java -Dspring.profiles.active=dev -jar orders-api.jar
```

### In a common configuration file

```yaml
spring:
  profiles:
    active: dev
```

The last option can be valid in a **profile-independent configuration document**, but **committing `active: dev` into a production artifact is discouraged**. During deployment, profile selection should be placed in the deployment config/launcher so it does not rely on defaults in source.

`spring.profiles.default` can be set to rename the default profile when no active profile is present; the default is `default`. However, **a default profile is not a mechanism that guarantees a safe production setup**: deployment boundaries and validation must be checked.

## 7. A critical configuration mistake: placing active profile in the wrong place

Since Spring Boot 2.4, the properties:

- `spring.profiles.active`
- `spring.profiles.default`
- `spring.profiles.include`
- `spring.profiles.group`

must be placed in **profile-independent documents**; do not place them in `application-prod.yml` or a document activated via `spring.config.activate.on-profile`.

**Wrong** example:

```yaml
# application-prod.yml (KHÔNG HỢP LỆ)
spring:
  profiles:
    active: metrics
```

Another **wrong** example:

```yaml
# application.yml, tài liệu thứ hai kích hoạt theo profile.
spring:
  application:
    name: orders-api
---
spring:
  config:
    activate:
      on-profile: prod
  profiles:
    active: staging
```

A valid configuration has activation supplied by the environment:

```bash
SPRING_PROFILES_ACTIVE=prod java -jar orders-api.jar
```

and `application-prod.yml` only contains properties for that profile, without activating additional profiles inside the file itself.

**Consequence:** the application may fail startup with a configuration error instead of implicitly selecting a profile as the author assumed. A "quick fix" that disables validation or changes configuration to an unsafe default is not a solution.

## 8. Configuration precedence order: what overrides what?

Spring Boot applies a `PropertySource` ordering. Key points:

1. Application default values have low precedence.
2. Config data (`application.yml` and profile-specific files) can be overridden by higher-precedence sources.
3. Within config data, profile-specific files generally override the common file at the same location type.
4. Configuration files **outside the JAR** can override files packaged inside the JAR.
5. OS environment variables, Java system properties, and command-line arguments generally have higher precedence than config files.
6. If multiple profiles are active, for overlapping properties **last-wins** may apply according to profile order.
7. Tests also have high-precedence sources such as `@DynamicPropertySource` and `@TestPropertySource`.

Example:

```yaml
# application.yml
app:
  token:
    max-cache-ttl-seconds: 15
```

```yaml
# application-prod.yml
app:
  token:
    max-cache-ttl-seconds: 5
```

If deployment runs:

```bash
java -jar orders-api.jar \
  --spring.profiles.active=prod \
  --app.token.max-cache-ttl-seconds=0
```

`0` from the command line can override `5` in `application-prod.yml`. This may be desirable to disable caching during an incident, but it also proves that **a profile file is not an absolute source of values**.

**Never assume the prod configuration is definitely in effect just because `application-prod.yml` exists.** Verify the **effective configuration** and override sources at runtime without exposing secrets.

## 9. Sample application.yml: common security baseline

Keep the common file minimal, requiring env values for information that cannot safely have defaults:

```yaml
spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
    expected-issuer: ${OAUTH_EXPECTED_ISSUER}
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 2s
      read-timeout: 3s
```

Distinguish **standard** and **custom-defined**:

- The `spring.security.oauth2.resourceserver.opaquetoken.*` prefix consists of built-in **Spring Boot properties**.
- The `app.security.*` prefix consists of **application-specific properties**, which must have `@ConfigurationProperties` code and adapters/validators using them. **Setting YAML does not automatically make Spring Security check `expected-audience`, issuer, timeouts, or cache TTL**.

Do not use the syntax:

```yaml
client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET:default-secret}
```

in a production application. A default secret value creates the risk that an environment missing the secret still starts up with a weak credential.

**Do not commit production secret contents**; even in `application-prod.yml`, only placeholders should be kept, not real values.

## 10. Local profile: allow testing without accepting arbitrary tokens

Example `application-local.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:9090/oauth/introspect
          client-id: orders-rs-local
          client-secret: ${LOCAL_INTROSPECTION_SECRET}

app:
  security:
    expected-audience: http://127.0.0.1:8080/api/orders
    expected-issuer: http://127.0.0.1:9090
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 1s
      read-timeout: 2s

logging:
  level:
    org.springframework.security: INFO
```

**HTTP is only illustrated for a genuinely isolated local loopback scope**, not as a template for staging/prod or a network-shared dev server.

Local requirements:

- Use fake tokens/a local AS; **do not send production tokens** to a local endpoint.
- Do not use production client secrets, certs, or production user data.
- A fake AS may be used that responds `active:true` **only for known test tokens**, not for every string.
- The local API must still verify the bearer token and scope/audience in the normal flow.
- Do not enable `permitAll` for `/api/**` for the sake of a quick demo.
- Do not disable HTTP client TLS verification in a bean packaged into production.

**Docker infrastructure must be described clearly:** when the application runs in a container, `127.0.0.1` is the container's loopback namespace, not the developer host; an environment-appropriate service address is needed while keeping the network restricted.

## 11. Dev profile: use a dedicated development AS

Example `application-dev.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.com/oauth/introspect
          client-id: orders-rs-dev
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: https://api.dev.example.com/orders
    expected-issuer: https://auth.dev.example.com
    introspection:
      max-cache-ttl: 5s
      connect-timeout: 2s
      read-timeout: 3s
```

Dev principles:

- Issuer, RS registration, client secret, token audience, and token state are **dev-only**.
- Test users may exist, but do not use PII or production access tokens.
- Allows measuring the revocation flow and cache TTL with a real AS in dev.
- The API still enforces authentication/authorization; only the endpoint configuration changes, not the policy into `acceptAll`.
- Connect to the dev AS over HTTPS, verifying hostname/trust chain.
- Do not hardcode secrets to "make dev easy to run": use dev env/secret store.

If dev integrates an additional sandbox AS, clearly separate issuer/tenant to avoid token confusion.

## 12. Test profile: HTTP mock with RFC 7662 contract

`src/test/resources/application-test.yml` may contain:

```yaml
app:
  security:
    expected-audience: https://api.test.example/orders
    expected-issuer: https://auth.test.example
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 500ms
      read-timeout: 1s
```

The test introspection URI is supplied via `@DynamicPropertySource` or test properties when the mock server starts on a random port. Illustrative example:

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class OpaqueOrdersProfileIT {

    @DynamicPropertySource
    static void dynamicProperties(DynamicPropertyRegistry registry) {
        // TEST_INTROSPECTION_URL do test fixture/mock server cấp;
        // source thật phải lấy từ mock server đang chạy trong test.
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> TestIntrospectionFixture.url()
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-credential"
        );
    }
}
```

**This is a skeleton**; `TestIntrospectionFixture` is a hypothetical abstraction, not a built-in class. Do not automatically use test-only credentials in production.

A sufficiently strong test must verify:

- The RS sends an RFC 7662 `POST` introspection request with the fake token in the body.
- `active:true` only for valid fixture tokens.
- `active:false` is rejected.
- Insufficient scope/audience is rejected even when `active:true`.
- Introspection HTTP 401/500/timeout does not cause the request to be accepted.
- Raw access tokens/credentials are not leaked into logs.

## 13. Staging profile: how is it similar to production?

Staging is where production-like configuration is verified; it should not be "dev with broader permissions."

```yaml
# application-staging.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.staging.example.com/oauth/introspect
          client-id: orders-rs-staging
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.staging.example.com
    expected-audience: https://api.staging.example.com/orders
    introspection:
      max-cache-ttl: 5s
      connect-timeout: 2s
      read-timeout: 3s
```

Staging should have:

- HTTPS/TLS/trust store and network policy similar to production.
- Identity/credentials independent of production.
- Secret rotation and deployment mechanisms like production.
- The same `SecurityFilterChain`, Bean validation, audience/scope checks, and failure handling.
- Tests for revocation, AS outage, cache stale, tenant routing, and wrong-issuer tokens.
- No mock introspector returning `active:true` for every token.
- Security logging equivalent to production; do not use DEBUG that could expose bearer tokens.

Staging does **not** necessarily copy production user data. Use synthetic or authorized data.

## 14. Production profile: mandatory safety requirements

```yaml
# application-prod.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs-prod
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
    introspection:
      max-cache-ttl: 2s
      connect-timeout: 1s
      read-timeout: 2s

logging:
  level:
    org.springframework.security: WARN
```

The `2s` value is a **hypothetical example**; cache policy must be based on the revocation SLO and actual load. There is no default recommendation of "2 seconds for every API."

Minimum production checklist:

- Active profile is confirmed from deployment manifest/config, not inferred from hostname.
- AS URI uses TLS, hostname verification, and approved trust roots.
- Client credentials are injected from a secret manager; secret rotation has a runbook.
- No mock/test classes or fake AS are deployed.
- AS token audience/issuer match production; do not accept dev/staging tokens in prod.
- Filter chain protects `/api/**`, checking scope/tenant/owner.
- Introspection failure **fails closed**; protect the AS with timeouts, retry budgets, and rate limiting.
- Do not log raw tokens, secrets, introspection responses, or unnecessary user details.
- Health/readiness/actuator paths must have separate access policies.

## 15. Multi-document YAML and `spring.config.activate.on-profile`

Splitting into multiple files is not mandatory. Spring Boot supports multiple YAML documents separated by `---`:

```yaml
# application.yml, phần chung
spring:
  application:
    name: orders-api

app:
  security:
    introspection:
      max-cache-ttl: 0s

---
spring:
  config:
    activate:
      on-profile: "local"

app:
  security:
    introspection:
      max-cache-ttl: 0s

---
spring:
  config:
    activate:
      on-profile: "staging | prod"

app:
  security:
    introspection:
      connect-timeout: 2s
      read-timeout: 3s
```

Profile expressions in `on-profile` can use Spring profile expression operators: `staging | prod` means either one, `prod & cloud` means both are active. Be careful when combining expressions because a property can be overridden by multiple documents.

**Do not place `spring.profiles.active` in a document with `on-profile`**. Activate profiles from the launcher/deployment or a profile-independent common config document.

Multi-document is suitable when differences are small. If there are many environments and many properties, `application-{profile}.yml` files are usually easier to review and audit.

## 16. Profile groups: operationally convenient but easy to create dangerous combinations

Spring Boot supports `spring.profiles.group` in **non-profile-specific config**:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
      local-stack:
        - local
        - docker
```

When running `--spring.profiles.active=production`, Boot also activates the profiles in the group. This is a way to bundle configuration by workload.

But for security:

- Avoid a `production` group accidentally including `test-mock-introspection`.
- Avoid `local` and `prod` being active simultaneously.
- Use one profile to represent **lifecycle stage** and feature profiles only when there is a clear reason.
- Test combinations that deployment tooling might activate.
- `spring.profiles.group` must not be placed in `application-prod.yml` or an `on-profile` document.

**Trap:** groups are not a security denylist. If `prod,test` is accidentally activated and a test bean has `@Profile("test")`, Spring can instantiate the mock in a production process. A guard is needed to disallow dangerous combinations.

## 17. Multiple simultaneously active profiles and the "last wins" rule

Suppose:

```yaml
# application-dev.yml
app:
  security:
    expected-audience: https://api.dev.example.com/orders
```

```yaml
# application-prod.yml
app:
  security:
    expected-audience: https://api.example.com/orders
```

Running:

```bash
java -jar orders-api.jar --spring.profiles.active=dev,prod
```

For the same property, a later profile can override an earlier profile (`last-wins`). However, this is **not a valid way to compose environments**: one property may be overridden to prod while another remains dev, creating a **mixed AS URI/issuer/credential/audience** state.

Example:

```text
introspection-uri = auth.dev.example.com
expected-audience = api.example.com/orders
client-secret = secret production
=> RS có thể gửi production credential/token sai AS.
```

Solution: validate **exactly one stage** in the set `local/dev/test/staging/prod`; supplementary profiles such as `observability` can be independent if reviewed.

Do not rely on file load order to protect credentials from the wrong AS. Startup guards + integration tests must detect configuration mixes before receiving traffic.

## 18. Environment guard: rejecting missing or mixed profiles

An application guard can check the stage when Spring creates beans:

```java
package com.example.orders.security;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class OAuthDeploymentProfileGuard {

    public OAuthDeploymentProfileGuard(Environment environment) {
        Set<String> active = Arrays.stream(environment.getActiveProfiles())
            .collect(Collectors.toSet());

        Set<String> stages = Set.of("local", "dev", "test", "staging", "prod");
        long selected = active.stream().filter(stages::contains).count();

        if (selected != 1) {
            throw new IllegalStateException(
                "Exactly one OAuth deployment-stage profile must be active"
            );
        }

        if (active.contains("prod") && active.contains("test")) {
            throw new IllegalStateException(
                "Test profile is forbidden together with prod"
            );
        }
    }
}
```

This example checks **direct active names**. If profile groups or aliases are used, `Environment#getActiveProfiles()` must be tested in the specific Boot version to confirm groups are expanded as expected. Do not treat this as the sole defense against misdeployment.

Key risks:

- When no profile is active, Spring Boot uses the default profile; this guard intentionally rejects if no stage is explicitly specified.
- With some `@WebMvcTest` or test slices, the guard might not be scanned; there must be an integration test that starts the full app.
- Additional validation can be built to verify that URI/issuer/audience belong to the same environment and HTTPS is mandatory in staging/prod.
- **Do not use ApplicationRunner** if you need to fail early before the application is ready to receive traffic; a guard instantiated during context construction is more appropriate.

`@Profile` cannot replace a full "mutually exclusive stages" guard if it only controls individual bean creation.

## 19. @Profile and conditional beans: where to use them?

Example of a bean used only in tests:

```java
@TestConfiguration(proxyBeanMethods = false)
@Profile("test")
public class TestOnlyIntrospectionConfiguration {

    @Bean
    @Primary
    OpaqueTokenIntrospector testIntrospector() {
        return token -> {
            if (!"test-token-orders-read".equals(token)) {
                throw new BadOpaqueTokenException("Invalid test token");
            }

            return new DefaultOAuth2AuthenticatedPrincipal(
                "test-subject",
                Map.of(
                    "sub", "test-subject",
                    "scope", "orders:read",
                    "aud", List.of("https://api.test.example/orders")
                ),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )
            );
        };
    }
}
```

**This is a test-only skeleton**; it requires imports, test dependencies, and explicit import in the test context. Place the class in `src/test/java` so it is not packaged into the JAR.

Do not do this:

```java
@Profile("!prod")
@Bean
OpaqueTokenIntrospector unsafeIntrospector() {
    return token -> acceptAnyTokenAsAuthenticated(token);
}
```

Because `!prod` can also be active in `staging`, `dev`, `default`, and unintended profiles. Moreover, `acceptAnyTokenAsAuthenticated` is not a built-in Spring API; it merely represents an extremely dangerous anti-pattern.

**`@Profile` is a bean creation condition**, not a security policy for HTTP requests. Even with a test bean, it must never escape the test environment and fake test tokens.

## 20. Common SecurityFilterChain configuration, never disabled in local/dev

Recommend a security baseline without `@Profile`:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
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

**This is an example for a Servlet MVC/API-only chain.** An application with `/actuator/**`, `/health`, or a web UI must have separate chains if served outside `/api/**`. A security matcher does not automatically protect all other URLs.

In the example, `oauth2ResourceServer().opaqueToken(...)` stays enabled in local, dev, staging, and production. **Only the introspection endpoint/credential configuration changes per profile**; if a token is invalid, the provider rejects it rather than the controller allowing it because of `dev`.

Pay attention to CSRF/CORS according to architecture: stateless bearer APIs have different characteristics from web session cookies, but do not arbitrarily enable `csrf.disable()` if the same app serves browser cookie-authenticated endpoints.

## 21. Spring Boot auto-configuration and custom introspector

When the OAuth2 Resource Server dependency and the three properties are present:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot can auto-configure `OpaqueTokenIntrospector` (Servlet) or `ReactiveOpaqueTokenIntrospector` (WebFlux) if not overridden by a bean or custom DSL.

**Common override cases:**

- The application defines its own `OpaqueTokenIntrospector` bean.
- `oauth2ResourceServer(...opaqueToken(...introspector(custom)))` uses an introspector directly.
- The application uses an `AuthenticationManagerResolver` selecting a provider per route/tenant.

When overridden, **do not assume the three properties still govern the actual HTTP client**. A custom bean might hardcode an AS endpoint/dev credential; a new profile file will not help if that bean does not bind from `Environment`.

Default Spring Security mapping usually converts `scope="orders:read"` to `SCOPE_orders:read`; however, audience/issuer/tenant validation must be guaranteed by the **AS introspection contract** or an RS validator.

## 22. Configuring custom features with @ConfigurationProperties

Properties under `app.security.*` need a binder class/bean. Dedicated example for non-sensitive data:

```java
package com.example.orders.security;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

@Validated
@ConfigurationProperties(prefix = "app.security")
public record OrdersSecurityProperties(
    @NotBlank String expectedIssuer,
    @NotNull URI expectedAudience,
    @NotNull IntrospectionSettings introspection
) {
    public record IntrospectionSettings(
        @NotNull Duration maxCacheTtl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout
    ) {}
}
```

Enable scanning/binding with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(OrdersSecurityProperties.class)` on configuration.

**An appropriate Bean Validation dependency is required** if you want `@Validated` to perform annotation validation at runtime. In addition to `@NotNull`/`@NotBlank`, logical checks must be added:

- `expectedAudience` is an HTTPS URI in staging/prod.
- `maxCacheTtl` is non-negative and does not exceed the revocation policy.
- `connectTimeout` and `readTimeout` are positive with reasonable upper bounds.
- `expectedIssuer` belongs to an allowlist/environment.
- Whether the real secret/introspection URI is bound and used by Spring Security.

Spring Boot itself **does not automatically check audience** just because the application has `app.security.expected-audience`. The property must be passed into a custom validator/authorization decision.

## 23. Introspection client secret is not a user's OAuth access token

The Resource Server uses a separate credential to call the AS introspection endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-authentication>
Content-Type: application/x-www-form-urlencoded

token=<opaque-user-access-token-T>
```

Two kinds of secrets:

| Credential | Who holds it? | Where is it used? |
| --- | --- | --- |
| **Opaque access token T** | OAuth client and RS when receiving a request | RS uses T to query the AS; this token is not the RS client secret |
| **Introspection client secret/cert** | RS deployment | RS authenticates to the AS to be allowed to introspect tokens |
| **Refresh token** | OAuth client or BFF if issued | Client requests a new access token from the AS, should not be used at the RS |
| **Profile name** | App/deployment | Selects configuration, not a credential |

Each environment must have its **own introspection credential**; there is no reason for a production secret to appear in `application-local.yml` or `application-test.yml`.

If the RS's introspection credential is invalidated, the AS may return `401` to the RS caller itself; that is an infrastructure integration error, **not proof that the user token is `active:false`**.

## 24. Secrets management: env vars, mounted files, and configtree

An env injection pattern:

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

Spring Boot also supports **relaxed binding** of environment variables. An equivalent name for the standard property is:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

Do not mix two secret sources uncontrollably: if both a YAML placeholder and a direct env override are set differently, determine source precedence and how to audit non-secret metadata.

If secrets are mounted as Kubernetes files or a secret volume, Spring Boot can use `configtree:` in config data when the path/file layout matches:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/oauth/"
```

Example mount structure (illustrative only, do not create real files):

```text
/run/secrets/oauth/
  spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

**Note on `optional:`:** for mandatory credentials, `optional:` can allow a missing secret mount while the app still proceeds past config loading. Use mandatory `configtree:...` and validation when **fail fast** is needed, rather than choosing optional mechanically.

Secret manager/Vault/KMS/Kubernetes Secret need RBAC, rotation, encryption, and log redaction. **A mounted or injected Kubernetes Secret does not by itself guarantee it will not leak via env dumps, debug endpoints, or process access**; runtime access permissions must still be protected.

## 25. spring.config.location and additional-location: be careful replacing source files

Spring Boot has properties to load config data from other places:

```bash
java -jar orders-api.jar \
  --spring.config.additional-location=file:/etc/orders-config/ \
  --spring.profiles.active=prod
```

Important to know:

- `spring.config.location` can **replace** the default search locations.
- `spring.config.additional-location` adds locations and can override values from earlier locations by precedence.
- `spring.config.name`, `spring.config.location`, and `additional-location` are read early; provide them via env/system property/command line.
- For a **directory location**, there must be a trailing `/` in the path according to Boot syntax.
- `optional:` prevents missing config from blocking startup; unsuitable for mandatory secrets/config.
- Files outside the JAR can override the packaged `application-prod.yml`.

Risk: an external config map could set `OAUTH_INTROSPECTION_URI` to the dev AS or alter `expected-audience`. **Profile validation and effective-config checks must verify the value sources, not just file names.**

## 26. Checking issuer and audience: profiles cannot decide permissions alone

Suppose prod receives an introspection response:

```json
{
  "active": true,
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

The RS still needs to verify:

- `active:true` confirmed by a trusted AS.
- Audience matches the Orders resource of the current environment.
- Issuer/tenant per trust contract; do not accept staging AS tokens for prod.
- Scope sufficient for the endpoint; e.g., `GET` requires `orders:read`.
- `nbf`, `exp`, revoked/grant policy per contract.
- Sender binding `cnf`/DPoP/mTLS when applicable.
- Owner/tenant/ACL at the business layer.

**Do not write `if (profile == "dev") skipAudienceCheck()`**; dev needs to test the exact policy to catch token confusion bugs before production.

### Custom introspector wrapping based on properties

An illustrative logic snippet:

```java
final class AudienceValidation {
static OpaqueTokenIntrospector withAudienceValidation(
        OpaqueTokenIntrospector remote,
        OrdersSecurityProperties properties) {
    return token -> {
        OAuth2AuthenticatedPrincipal principal = remote.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = aud instanceof java.util.Collection<?> values
                && values.contains(properties.expectedAudience().toString());
        if (!matches) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }
        return principal;
    };
}
}
```

**This is an illustrative helper method, not a standalone `@Bean`.** It accepts a previously created delegate and returns an audience-checking wrapper. When registering a real bean, create the delegate via the builder from effective properties or use a named bean/`@Qualifier` to avoid circular dependencies; see the complete structure in the next section. Besides audience, issuer/tenant and the `aud` type—which may be a string or collection per the AS contract—must also be handled. Do not use this snippet as an untested drop-in bean.

**To avoid circular dependencies**, a clearer approach is a `@Bean OpaqueTokenIntrospector` that constructs its own delegate from URI/credentials and returns the validated wrapper. When using a custom bean, review how Spring Boot auto-configuration is overridden.

## 27. Safe Java bean introspector pattern with profile validation

An illustrative structure for modern Spring Security:

```java
// Spring Boot 4.x. Spring Boot 3.x cần đổi import theo release.
import org.springframework.boot.security.oauth2.server.resource.autoconfigure.OAuth2ResourceServerProperties;
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(OrdersSecurityProperties.class)
class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            OAuth2ResourceServerProperties bootProperties,
            OrdersSecurityProperties ordersProperties) {

        var opaque = bootProperties.getOpaquetoken();

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(opaque.getIntrospectionUri())
                .clientId(opaque.getClientId())
                .clientSecret(opaque.getClientSecret())
                .build();

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            String expected =
                ordersProperties.expectedAudience().toString();

            boolean allowed =
                (aud instanceof String value && value.equals(expected)) ||
                (aud instanceof java.util.Collection<?> values &&
                    values.contains(expected));

            if (!allowed) {
                throw new BadOpaqueTokenException("Invalid audience");
            }

            return principal;
        };
    }
}
```

**To use in a project, import according to the chosen Spring Boot/Security version**, for example:

- **Spring Boot 4.x:** `org.springframework.boot.security.oauth2.server.resource.autoconfigure.OAuth2ResourceServerProperties`.
- **Spring Boot 3.x:** `org.springframework.boot.autoconfigure.security.oauth2.resource.OAuth2ResourceServerProperties`. The two packages must not be mixed across versions.
- `org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector`.
- `org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector`.
- `org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal`.
- `org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException`.

The code uses Java pattern matching syntax; it requires a compatible JDK. **No compilation is run in this lesson**, so verify the API against the actual Spring Boot/Security BOM before putting it into production.

The key takeaway of the example is not the specific package, but that **properties are bound per profile and the delegate is built directly from effective properties**, instead of ignoring configuration and hardcoding another AS.

## 28. Timeouts and connection pools: setting YAML alone does not make them work

In the example:

```yaml
app:
  security:
    introspection:
      connect-timeout: 2s
      read-timeout: 3s
```

These are **custom-defined properties**, not standard properties that Spring Security uses by default. Without a custom builder/callback or an HTTP client configured with corresponding deadlines, these values are **just text in the Environment**.

Must be implemented using:

- A builder customizer/HTTP client appropriate for the Spring Security version.
- `RestClient`/HTTP connector with connection timeout and response timeout.
- Connection pooling, max pending requests, and concurrency limits.
- Bounded circuit breaker/backoff during an AS outage.
- Fail-closed mode if a valid token result is not received.

Do not configure infinite retries for `POST /introspect`; when the AS loses connectivity, thousands of RS requests can amplify the outage.

### Profile-specific timeouts must not decide validity

Local timeouts may be shorter than production for easier testing. However, **the authorization decision remains the same**:

```text
AS trả active=true theo contract  -> tiếp tục scope/audience/ACL.
AS trả active=false              -> từ chối token.
AS timeout/không xác minh được     -> fail closed; không tự nhận token hợp lệ.
```

## 29. Profile-specific caching: do not accidentally extend revocation

Some systems disable caching in test/dev and enable bounded caching in staging/prod to reduce AS QPS.

```yaml
# application-prod.yml (application-specific property)
app:
  security:
    introspection:
      max-cache-ttl: 2s
```

However, **Spring Boot does not automatically cache introspection just because this property exists**. An `OpaqueTokenIntrospector` wrapper with designed cache semantics is required.

Constraints:

- TTL ≤ remaining token validity time.
- TTL ≤ acceptable staleness per the revocation SLO.
- Do not retain `active:true` indefinitely.
- Cache key must not contain the raw token (use an HMAC fingerprint when needed).
- Partition by issuer, RS, tenant, and policy version.
- Do not use staging introspection responses in production.
- Invalidate the cache when audience/scope policies change.
- During an AS outage, only use cache if the contract permits and the entry is unexpired; do not default to `active:true` fallback.

**Running `local` must not make the cache implementation differ so much that integration tests miss production bugs.** Use a test profile with dedicated cache tests if caching is enabled in production.

## 30. Revocation and state: profiles may change SLOs, not semantics

An opaque token can be revoked by the AS before `exp`. The RS observes the state via introspection or cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant Cache as Introspection cache
    participant AS as Authorization Server

    C->>RS: Bearer T
    RS->>AS: Introspect T (cache miss)
    AS-->>RS: active=true
    RS->>Cache: Cache T với TTL giới hạn
    AS->>AS: Revoke T
    C->>RS: Bearer T sau revoke
    RS->>Cache: Cache lookup
    Cache-->>RS: active=true nếu TTL chưa hết
    Note over RS,AS: Stale window phải được đo và giới hạn
    RS->>AS: Introspect sau TTL/invalidation
    AS-->>RS: active=false
    RS-->>C: Từ chối token
```

Depending on the API and threat model:

- Local/test may have TTL = 0 to confirm revocation is reflected immediately.
- Staging should test the same TTL/notification mechanics as production.
- Production has a short TTL or event-based invalidation per SLO; there is no single mandatory standard number.
- Do not use `@Profile("prod")` to skip revoked-state checking and rely solely on `exp`.

When changing `max-cache-ttl` via a high-precedence source like command-line/env, audit and alert to know the effective value.

## 31. TLS, issuer, and DNS: preventing sending tokens/secrets to the wrong AS

An introspection request contains:

1. The user's raw opaque bearer token in the form body.
2. The RS's credential to call the AS (secret/mTLS cert).

If `introspection-uri` is misconfigured, **both types of credentials can go to the wrong destination**.

Specifically verify:

- HTTPS is mandatory for shared dev servers, staging, and prod; only local/test loopback may have an explicit exception.
- Hostname verification and CA chain; do not use a trust-all custom TLS client.
- Egress allowlist to the registered AS hostname/port.
- HTTP client redirect policy: do not forward form body/Authorization credentials to another origin.
- Do not use externally uncontrolled DNS aliases.
- Verify the URI is absolute and in the allowlist at startup.
- Never put the prod AS in local/dev/test profiles.
- Do not infer the URI from the `Host` header/issuer inside an unverified token.

**Profile switching must be accompanied by verifying the matching AS/RS environment.** A YAML file merely containing `prod` in its filename does not prove the URI points to the prod AS.

## 32. Spring Security filter chain does not change automatically per profile

Resource Server mechanism on Servlet:

```text
HTTP request
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS /introspect
  -> OAuth2AuthenticatedPrincipal + authorities
  -> AuthorizationFilter / method security / owner ACL
```

**Profile-specific configuration changes URIs/credentials or optional adapters**, not the essence of the authentication chain.

Do not use:

```java
@Bean
@Profile("prod")
SecurityFilterChain secureOnlyInProd(HttpSecurity http) throws Exception {
    // ...
}
```

while having no secure security chain for local/dev/staging. If no matching bean exists, the system may fall back to auto-configuration or another chain with an unintended policy. Even more dangerous is a developer writing a `permitAll` chain for `!prod` and forgetting to test staging.

By default, there should be **one fixed security baseline**, while exceptions for health/actuator/public endpoints are described precisely via matchers, not merely by environment name.

## 33. Distinguishing Servlet and Reactive in configuration

Spring Boot `opaquetoken` properties are used for both Servlet and Reactive resource servers, but the Java APIs are not the same.

| Aspect | Servlet MVC | WebFlux Reactive |
| --- | --- | --- |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Default introspector | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Context propagation | `SecurityContextHolder`/Servlet request | Reactor SecurityContext |
| HTTP connectors | Blocking RestClient/HTTP client | Reactive WebClient/HTTP client |

WebFlux example:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Do not use Servlet's `BearerTokenAuthenticationFilter` or `OpaqueTokenIntrospector` directly as a Reactive equivalent implementation. When upgrading Boot/Security, verify dependency BOMs, auto-config, and HTTP client builders for the right stack.

## 34. Protecting Actuator and runtime configuration

Actuator can help diagnose "why is the prod profile using the dev AS?" via endpoints such as:

- `/actuator/env`: PropertySources values and property origins.
- `/actuator/configprops`: bound configuration properties.
- `/actuator/health`, `/actuator/info`: operational status when configured.

**However, this is also a configuration exposure surface.** Do not expose `env` or `configprops` publicly to the Internet; separate authentication/authorization and an appropriate sanitization/`show-values` policy are required.

Minimal startup logging is recommended:

```json
{
  "event": "oauth_resource_server_configuration_validated",
  "stage": "prod",
  "introspection_host": "auth.example.com",
  "expected_audience": "https://api.example.com/orders",
  "cache_ttl_seconds": 2,
  "tls_required": true,
  "credential_present": true
}
```

Do not log:

- Client secrets, private keys, or mTLS cert private material.
- Bearer tokens, refresh tokens, or raw introspection form bodies.
- Introspection responses containing `sub`, `username`, or full scopes.
- Arbitrary values of all environment variables.
- URLs with query strings containing credentials.

`credential_present:true` only indicates configuration was provided; **it does not verify the AS credential is still valid**. Readiness can use a controlled health check without sending real production tokens to "probe."

## 35. Testing @ActiveProfiles and effective configuration

Spring Test supports:

```java
@SpringBootTest
@ActiveProfiles("prod")
class ProductionProfileConfigurationIT {

    @Autowired
    Environment environment;

    @Test
    void usesProductionAudience() {
        assertEquals(
            "https://api.example.com/orders",
            environment.getProperty("app.security.expected-audience")
        );
    }
}
```

This is a **skeleton**, requiring imports and **test-only secrets/config** for the context to start. Do not inject production secrets into CI just to test the prod profile; substitute dummy credentials in a test PropertySource (and mock the network), while still asserting that the effective prod endpoint/issuer/audience do not point to the wrong target.

Profile checks:

1. `@ActiveProfiles("local")` uses a local AS/endpoint fixture, not prod.
2. `@ActiveProfiles("dev")` matches dev issuer/audience.
3. `@ActiveProfiles("staging")` matches staging trust boundaries.
4. `@ActiveProfiles("prod")` matches prod host/URI, fails if secret is missing.
5. No active stage → app fails startup per guard.
6. `dev,prod` or `test,prod` → fails startup.
7. Env override pointing to an AS of the wrong stage → guard/validation fails.
8. Only one expected `SecurityFilterChain` protects the API, with no global `permitAll`.

### One test context does not prove runtime correctness

`@ActiveProfiles` sets profiles for tests. Production results may differ due to Kubernetes env, system properties, or command-line overrides. Therefore, add a **deployment smoke check of effective properties** and egress/trust validation in the real environment.

## 36. Testing OpaqueTokenIntrospector over HTTP in each profile

A key test suite sends a Bearer token to the RS and uses an HTTP stub AS with varying responses:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.test.example
Authorization: Bearer valid-orders-token
```

The HTTP mock AS is expected to receive:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=valid-orders-token
```

Responses:

```json
{"active":true,"sub":"test-sub","scope":"orders:read","aud":["https://api.test.example/orders"]}
```

```json
{"active":false}
```

```text
Timeout, AS 401 (RS credential invalid), AS 500, malformed JSON.
```

Tests must assert:

- Request goes to the exact AS URI of the profile, not just any AS.
- Token is sent in the POST body, not the URL query.
- RS introspection credential is correct and does not leak into logs.
- `active:false` is rejected.
- Wrong scope/audience is rejected even when `active:true`.
- AS timeout/HTTP 5xx does not result in `permitAll`/fail-open.
- Cached results from another tenant/issuer are not reused.

**Do not rely solely on `@WithMockUser` to conclude opaque introspection works**: this annotation can bypass the `Authorization` → filter → mock AS path completely.

## 37. Kubernetes/containers deployment: profiles are not enough if egress is wrong

A container deployment may set:

```yaml
# Trích đoạn Kubernetes Deployment minh họa, không phải manifest đầy đủ
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: example/orders-api:release-tag
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH_INTROSPECTION_URI
              value: https://auth.example.com/oauth/introspect
            - name: OAUTH_INTROSPECTION_CLIENT_ID
              value: orders-rs-prod
            - name: OAUTH_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-api-introspection
                  key: client-secret
```

This is a **structural excerpt**; object metadata, selectors, resource limits, probes, service accounts, and network policies must be added separately.

Common issues:

- `SPRING_PROFILES_ACTIVE=prod` but secret ref points to the staging namespace.
- Dev AS URI is overridden by a leftover env var.
- Container has arbitrary DNS/egress to the Internet, so a wrong URI sends credentials to another host.
- Kubernetes Secret is exposed via Pod debug dumps/logs.
- Multiple replicas use different secret versions during rotation.
- Pod `readiness` stays green even though the introspection caller credential has lost permission.

Have deployment validation, egress allowlists, secret rotation overlap/rollout, pod startup guards, and smoke tests for `active:true/false` with **legitimate test tokens** for the exact environment.

## 38. Typical failure scenario: deploying prod with the test profile

Suppose Orders API has:

```text
SecurityFilterChain:
  /api/** requires Bearer authentication.

Production expectation:
  AS = https://auth.example.com
  audience = https://api.example.com/orders
  credential = orders-rs-prod

Test-only introspector:
  accepts "test-token-orders-read" without AS network.
```

A bad deployment assigns:

```text
SPRING_PROFILES_ACTIVE=prod,test
```

If the test introspector is packaged in the main JAR and annotated with `@Profile("test")`, it **can** exist in the same context as the production security chain. Depending on how bean overriding/DSL is configured, production may use fake validation or fail startup.

**How to prevent:**

1. Do not package the test introspector into the artifact (place in `src/test/java`).
2. Have a guard allowing exactly one stage.
3. Have a CI test where `prod,test` must fail.
4. For prod, verify AS URI/audience/issuer and TLS at startup.
5. Have contract tests ensuring the RS only accepts tokens confirmed by the production AS.
6. Track the credential source and how the real introspector is created, rather than only looking at `spring.profiles.active`.

**Consequence to avoid:** letting a test bean returning `active:true` for any fake token run on endpoints with real data. This is a severe security downgrade, not a minor configuration mistake.

## 39. Configuration error table and remediation

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Startup fails "could not resolve placeholder" | Missing env secret/URI | Supply environment-appropriate credential, do not use weak defaults |
| Startup fails "property not allowed in profile document" | `spring.profiles.active` placed in `application-prod.yml`/`on-profile` | Move activation to common/deployment source |
| Prod app calls dev AS | Wrong profile override/env or hardcoded bean | Check effective URI/issuer/egress, shut down deployment |
| Prod app accepts test token | Mock introspector leaked into artifact/bean override | Revoke/remove mock, validate stage, investigate |
| Active bearer token with wrong audience still passes | Only checks `active`, lacks validator/AS policy | Add fail-closed audience contract |
| `403` when token is active | Missing scope/ACL | Do not turn off authorization; check authorities and policy |
| `401` when token is expired/revoked | AS confirms inactive | Require a valid token, do not cache active indefinitely |
| AS caller credential returns `401` | Wrong environment/rotation secret | Fix RS–AS credential, do not report user token revoked |
| AS timeout/5xx | TLS/DNS/AS outage/timeout too short | Fail closed, tune SLO, do not accept any |
| Local running in Docker cannot reach localhost AS | `127.0.0.1` points to container | Use controlled local service network endpoint |
| Staging accepts bearer query token | Dangerous custom resolver | Disable query token, require header |
| API 404/401 behaves differently from test | Wrong `SecurityFilterChain` matcher/chain order | Test chain selection with real requests |
| Actuator env exposes client secret | Overly broad exposure/wrong sanitization | Restrict RBAC/network, audit secret logs |
| Production cache stale after revocation | TTL too long/lost event | Reduce TTL, add invalidation, measure revocation lag |
| Profile groups enable local together with prod | Misconfigured group/combined profiles | Check groups, startup guard rejects |
| `app.security.expected-audience` has no effect | Not bound/validator does not use property | `@ConfigurationProperties` + custom validator |
| Custom introspector points to hardcoded AS | Bean overrides auto config | Use effective properties to build delegate |
| Prod cert treated with trust-all | Custom TLS client in shared bean | Remove and test hostname/trust chain |
| `@ActiveProfiles("prod")` test passes but deployment is wrong | Higher precedence env/CLI in cluster | Check effective deployment properties and network |

## 40. Profile-based test matrix

| Test | Expected result |
| --- | --- |
| No stage profile | Startup fails per guard |
| Local only | Local AS URI and local audience |
| Dev only | Dev AS URI, dev RS credential |
| Test only | Test mock/fixture AS; no production secrets |
| Staging only | Staging HTTPS AS, staging audience |
| Prod only | Production HTTPS AS, production audience |
| `dev,prod` active together | Startup fails |
| `test,prod` active together | Startup fails |
| `production` group | Expands properly to prod/observability, no test |
| `spring.profiles.active` in profile doc | Invalid config, detected by test |
| `spring.profiles.group` in `on-profile` document | Invalid config, detected by test |
| File outside JAR overrides file inside JAR | Detected via effective-config test |
| Command line overrides cache TTL | Effective value follows precedence |
| Test `@DynamicPropertySource` overrides introspection URL | RS calls the right mock server |
| Test with unconfigured introspection secret | Startup fails or strict validation fails |
| Prod missing production env secret | Startup fails |
| Prod with dev AS env | Fails URI/issuer/stage validation |
| Prod using HTTP introspection | Fails TLS policy |
| Local loopback HTTP allowed under control | Only with local tokens/AS |
| API without Bearer token | 401 if endpoint requires authentication |
| Invalid/expired/revoked Bearer token | Rejected |
| AS `active:true`, sufficient scope, right audience | Passes auth, proceeds to owner ACL |
| AS `active:true`, insufficient scope | 403 if appropriate |
| AS `active:true`, wrong audience | Rejected |
| AS HTTP 401 caller credential | Does not fail open |
| AS HTTP 500/timeout | Does not fail open |
| AS returns malformed JSON | Does not authenticate successfully |
| Cache TTL greater than remaining token lifetime | Capped |
| Cached revoked token before TTL | Window measured per SLO |
| Cache of another tenant | Not mistakenly retrieved |
| Test introspector bean in prod artifact | Disallowed by static/build validation |
| `/actuator/env` from Internet | Not public |
| Logs containing Authorization/token/secret | Redaction test fails if present |
| Proxy redirects introspection HTTP request | Does not forward credentials to another host |
| Misconfigured service mesh/TLS trust | Request is not accepted by skipping verification |
| Multi-replica secret rotation | No replica uses revoked credential outside rollout policy |
| Browser CORS preflight test | Does not bypass Bearer security, preflight handled properly |
| Invalid securityMatcher `/api/**` | Test detects unprotected endpoint |

### Designing tests to detect downgrades

Do not test only valid `200` requests. Consistently run negative tests in **every environment**: dev token to prod, Billing token to Orders, token missing scope, revoked token, mock token in prod, introspection timeout, credential rotation. If an environment "only uses mocks so revocation cannot be tested," add an integration environment with a suitable AS.

## 41. Pre-production deployment checklist

### Spring Boot config and profiles

- [ ] A clear active deployment-stage profile is set.
- [ ] No `spring.profiles.active`/`include`/`group` in profile-specific config.
- [ ] `application.yml` keeps the security baseline; profile files do not disable authentication.
- [ ] Protected against `dev,prod`/`test,prod` active simultaneously.
- [ ] PropertySource precedence is understood; external/env/CLI overrides are controlled.
- [ ] `app.security.*` are custom properties and actually bound/used by code.
- [ ] No local AS URI used in staging/prod.
- [ ] Startup validation checks issuer/audience, HTTPS URL, and credential presence.

### Introspection and credentials

- [ ] Correct `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.
- [ ] RS–AS credentials separated per environment, no committed secrets.
- [ ] TLS hostname/trust/egress checked and does not follow wrong-destination redirects.
- [ ] AS returns `active`, `scope`, `aud` per contract, RS checks them properly.
- [ ] Filter chain is not mistakenly turned into `permitAll` by a profile.
- [ ] AS timeout/5xx does not create an authenticated principal.
- [ ] If using a custom introspector, it reads effective properties rather than hardcoding.
- [ ] Sender-constrained tokens (DPoP/mTLS) are checked separately if applicable.
- [ ] Revoked tokens are rejected within the defined SLO.

### Tests and operations

- [ ] `@ActiveProfiles` tested across all stages, especially prod failure scenarios.
- [ ] `@DynamicPropertySource`/HTTP mock AS in tests to verify RFC 7662.
- [ ] Tests for token replay/copy, invalid/expired/audience/scope, cross-tenant, and AS outage.
- [ ] Introspection cache TTL/partition/revocation matches policy.
- [ ] Logs/metrics/Actuator do not expose raw bearer tokens/RS secrets.
- [ ] Secret rotation, rollback, network policies, and readiness rehearsed.
- [ ] Test-only mock introspector not packaged into the JAR.
- [ ] Deployment smoke check verifies effective AS host/profile/audience without printing secrets.
- [ ] Runbook exists for profile mismatch and wrong-AS token/credential incidents.

## 42. Self-check questions

**1. What does a Spring Profile determine?**  
It selects configuration documents and conditional beans; it does not authenticate users or grant API permissions on its own.

**2. What is the configuration filename for the prod profile?**  
Usually `application-prod.yml` or `application-prod.yaml`; Boot also supports multi-document `on-profile`.

**3. Can `spring.profiles.active=dev` be placed in `application-prod.yml`?**  
No. `active` must be in profile-independent config or supplied by deployment/launcher.

**4. Why should `spring.profiles.active=dev` not be committed into `application.yml` for a production artifact?**  
It could accidentally run the wrong stage; profiles should be explicitly selected by the deployment environment and verified by a guard.

**5. If the prod profile has a client secret but an env var differs for the same property, which value wins?**  
It depends on PropertySource order; env vars usually take precedence over config data. Effective configuration must be checked.

**6. Is `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` a standard Spring Boot property?**  
Yes. It specifies the AS introspection endpoint for an opaque token resource server.

**7. Is `app.security.expected-audience` automatically checked by Spring Security?**  
No. It is an application-defined property; binding and a validator using it are required.

**8. Why are different secrets needed between dev and prod?**  
To isolate introspection permissions, reduce blast radius, and prevent sending production credentials to dev/test ASs.

**9. Why should `@Profile("!prod")` not be used for a mock introspector?**  
Because that condition can evaluate to true in staging/default/unknown profiles; the mock risks leaking into environments with real data.

**10. What does `@ActiveProfiles("test")` guarantee?**  
It selects profiles for the Spring test context; it does not prove a production deployment has the same effective properties.

**11. Should the test profile rely on `@WithMockUser` to confirm RFC 7662?**  
Not sufficient. `@WithMockUser` can bypass the Bearer filter/introspection; HTTP mock/integration tests are needed.

**12. If AS introspection returns `active:false`, how does the RS handle it?**  
Rejects the token, regardless of the introspection request's HTTP status being 200.

**13. Does an AS timeout mean the token is revoked?**  
No. It is an indeterminate result; the RS must fail closed and classify it as an infrastructure error.

**14. Why is audience checking needed even in dev?**  
To detect token confusion before production and maintain the same security invariants.

**15. Should profile groups be used to combine `prod` and `test`?**  
No. Dangerous stage combinations must be guarded against and test-only beans kept out of production.

**16. Are mTLS or DPoP automatically enabled just by opaque token properties?**  
No. Sender constraints require separate client/AS/RS profiles and proof/certificate verification.

**17. Can active tokens be cached indefinitely to improve availability?**  
No. Revocation/expiry must bound cache TTL, partitioned by issuer/resource/tenant.

**18. What is a safer way to pass secrets to production?**  
Use a secret manager, env injection, or protected configtree mounts, without writing plaintext production secrets to Git.

**19. Why should a custom introspector not hardcode a localhost URI in the main JAR?**  
Because when prod is active it can ignore profile config and call the wrong environment's AS/mock.

**20. When switching the production AS to a new URL, what else must be checked besides the profile name?**  
TLS/hostname/egress, caller credentials, issuer/audience, token responses, fail-closed behavior, revocation, and tests without leaking raw tokens/secrets.

## 43. References

- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `spring.profiles.active`/`default`/`include`/`group`, profile-specific files, and `@Profile`; activation properties disallowed in profile-specific documents.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `PropertySource` ordering, `application-{profile}.yml`, config locations, placeholders, multi-document YAML, and `configtree`.
- [Spring Boot — OAuth2 Resource Server Auto-configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html): the three standard `opaquetoken` properties and introspector auto-config for Servlet/Reactive.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RFC 7662 introspection, Bearer support, `SCOPE_` mapping, custom introspector.
- [Spring Security — Servlet OAuth 2.0 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token extraction and customizations.
- [Spring Boot — Properties and Configuration](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html): multi-document profile expressions, default profile, and config patterns.
- [Spring Framework — `@Profile`](https://docs.spring.io/spring-framework/reference/core/beans/environment.html#beans-definition-profiles): bean activation by environment and profile conditions.
- [Spring Framework Test — `@ActiveProfiles`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html): test context profiles.
- [Spring Framework Test — `@DynamicPropertySource`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): dynamic properties from test fixtures/containers.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, caller authentication, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, bearer access token, and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP bearer authentication and token leakage considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): scope/audience/sender constraint, replay, and lifecycle defenses.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secure OAuth design, least privilege, and token handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, authorizing, and rotating secrets.

> **Remember:** **Profile-specific configuration in Spring Boot allows a Resource Server to use different AS introspection endpoints and credentials across local/dev/test/staging/prod while preserving the same security guarantees**. Place safe common configuration in `application.yml`, environment details in `application-{profile}.yml` or `spring.config.activate.on-profile`; activate profiles from deployment, not from profile-specific documents. **A test/mock profile must never leak into production**, env/CLI can override YAML files, and custom `app.security.*` properties only take effect when code actually binds/validates them. Opaque tokens must be introspected via a trusted AS, checking `active`, scope, audience, expiry, revocation, and owner/tenant; AS timeouts **fail closed**, caches have TTL/partitioning, and secrets are separated per environment. Profiles choose **where and how to check**, never turning the dev environment into **skipping checks**.
