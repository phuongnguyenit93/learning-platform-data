# Configuring Per-Environment Origin CORS

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security across CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; configuring and testing both Servlet and Reactive stacks and diagnosing deployment failures.  
> **Practice Task:** A single backend serves an SPA across **local**, **staging**, and **production**. Design a **CORS allowlist based on each environment's public origin**, keep localhost out of production, never reflect arbitrary `Origin` headers, and prove the policy still holds behind a CDN/ingress.

## 1. Real-World Scenario

A development team deploys an order management system:

- The SPA frontend runs on Vite at `http://localhost:5173` during development.
- The Spring Boot backend runs on `http://localhost:8080` locally.
- Staging frontend runs at `https://app.staging.example.test`, API at `https://api.staging.example.test`.
- Production frontend runs at `https://app.example.test`, API at `https://api.example.test`.
- A production admin console at `https://admin.example.test` has its own API and should only be allowed by route/role if a real use case exists.
- The browser logs in with session cookies, calling `GET /csrf`, `POST /login`, `GET/PATCH /api/web/profile`, and `POST /logout`.
- The backend also exposes `/api/m2m/**` for Bearer-only service clients: **do not open CORS on this zone merely because callers are on another domain**.
- A CDN/WAF/ingress sits in front of the API in staging and production.

Current bug: A developer allowed `http://localhost:5173` and carried it into production; the staging browser hit CORS errors, so someone temporarily added `allowedOriginPatterns("*")` with `allowCredentials(true)`. When the proxy cached responses, another frontend received the wrong `Access-Control-Allow-Origin`, while POST requests missing CSRF tokens were misdiagnosed as "CORS errors."

**Goal:** Build per-environment configurations with clear trust boundaries, positive/negative tests, a rollout workflow, and layer-accurate troubleshooting.

### 1.1. Deliverables Learners Must Produce

1. A **public origin** table per environment distinguishing scheme/host/port.
2. A `@ConfigurationProperties` class holding allowed origins with **fail-closed** validation when empty, malformed, or overly broad.
3. Three config files `application-local.yml`, `application-staging.yml`, `application-prod.yml` (or equivalent environment-injected config).
4. A Servlet `CorsConfigurationSource` wired into `HttpSecurity.cors(...)` scoped to browser URLs.
5. A WebFlux equivalent using reactive `CorsConfigurationSource`/`ServerHttpSecurity.cors(...)`.
6. A test matrix covering `OPTIONS` preflight, actual requests, cookies, CSRF, and authorization on both stacks.
7. Real browser tests: allowed origin accesses the API; disallowed origins cannot read credentialed responses.
8. CDN verification covering `Vary: Origin`, cache key/HIT/MISS, edge-generated responses, and forwarded trust.
9. Deployment checks catching accidental localhost/staging origins, wildcards, `Origin: null`, or unapproved preview domains in production.
10. Incident response and rollback procedures that **never** weaken CSRF, cookie security, or open site-wide CORS.

**Core rule:** A CORS policy answers **"Which origin's JavaScript is permitted by the browser to read API responses?"** It **does not** answer "Who is authenticated?", "Who may edit an order?", or "Did the account owner intend this request?"

## 2. Where Does CORS Operate?

```mermaid
sequenceDiagram
    participant SPA as Browser SPA<br/>https://app.example.test
    participant Edge as CDN/WAF/Ingress
    participant Spring as Spring Security + CORS
    participant API as Controller

    SPA->>Edge: OPTIONS /api/web/profile<br/>Origin: https://app.example.test<br/>ACR-Method: PATCH<br/>ACR-Headers: content-type,x-csrf-token
    Edge->>Spring: Forward OPTIONS + Origin + preflight headers
    Spring-->>Edge: 200 + exact origin ACAO<br/>ACAC true + allowed methods/headers
    Edge-->>SPA: Preflight response
    Note over SPA: Browser decides whether actual request can proceed
    SPA->>Edge: PATCH /api/web/profile<br/>Cookie: session<br/>X-CSRF-TOKEN: token
    Edge->>Spring: Actual request
    Spring->>API: Authenticated + CSRF + authorization passed
    API-->>Spring: 204/no-store
    Spring-->>SPA: Actual response + CORS headers
```

Acronyms:

- **Origin**: the triple *scheme + host + port*. Paths are not part of an origin.
- **SOP (Same-Origin Policy)**: browser mechanism restricting JavaScript from reading cross-origin responses.
- **CORS**: header protocol permitting selected cross-origin reads per server and browser decisions.
- **Preflight**: `OPTIONS` request asking upfront about allowed methods/headers.
- **ACAO**: `Access-Control-Allow-Origin`.
- **ACAC**: `Access-Control-Allow-Credentials`.
- **ACR**: `Access-Control-Request-*` headers in preflight.
- **CDN**: cache/proxy that may serve responses without calling Spring.

### 2.1. Origins Never Contain a Path

| URL | Origin Used by Browser |
|---|---|
| `https://app.example.test/home` | `https://app.example.test` |
| `https://app.example.test/settings?tab=profile` | `https://app.example.test` |
| `https://app.example.test:8443/login` | `https://app.example.test:8443` |
| `http://localhost:5173/account` | `http://localhost:5173` |
| `http://127.0.0.1:5173/account` | `http://127.0.0.1:5173` |
| `https://app.example.test` | `https://app.example.test` |

**Never configure** `https://app.example.test/home` or `https://app.example.test/` as an allowed origin; those strings contain paths or trailing slashes and do not match what browsers send.

### 2.2. Scheme and Port Matter

- `http://localhost:5173` **differs from** `https://localhost:5173`.
- `http://localhost:5173` **differs from** `http://localhost:3000`.
- `localhost` **differs from** `127.0.0.1` as an origin.
- `https://app.example.test` **differs from** `https://app.example.test:8443`.
- An origin using the default HTTPS port is normally serialized without `:443`; test with a real browser instead of guessing strings.

A broad localhost allowlist like `http://localhost:*` can unintentionally allow another app on a developer's machine to read API data. Open only required ports and only locally.

### 2.3. Same-Site Does Not Mean Same-Origin

`https://app.example.test` and `https://api.example.test` are **cross-origin**. They may be **same-site** under schemeful-site semantics (matching registrable domain and scheme), yet `fetch` still requires CORS because the hosts differ.

`SameSite=Lax/Strict/None` governs cookie transmission by *site*; CORS governs JavaScript response reads by *origin*. They are two independent mechanisms.

### 2.4. Some Requests Do Not Trigger Preflight

A GET with standard headers can be a CORS "simple" request sent straight to the server; the response still needs a matching ACAO header for JavaScript to read it.

A JSON `PATCH` or a `POST` carrying `X-CSRF-TOKEN` typically triggers a preflight. **Never treat an `OPTIONS` 200 as proof that `POST`/`PATCH` passes authentication, CSRF, and authorization.**

### 2.5. CORS Does Not Apply to Server-to-Server Clients Like Browsers

`curl`, Postman, and batch services **do not enforce browser CORS policies**. They can send any `Origin` and still read the response body even without ACAO. Therefore the API must still enforce authentication, authorization, credential-appropriate CSRF, rate limiting, and input validation.

## 3. Per-Environment Deployment Contract

`example.test` is an **illustrative domain**; replace it with real hostnames owned by your system with valid TLS when running the lab.

| Environment | Allowed Frontend/Browser Origin | API Public Origin | Credential Mode |
|---|---|---|---|
| Local | `http://localhost:5173` | `http://localhost:8080` | Session cookie + CSRF for web API |
| Optional local | `http://127.0.0.1:5173` | `http://127.0.0.1:8080` | Open only if frontend actually uses it |
| Staging | `https://app.staging.example.test` | `https://api.staging.example.test` | Session cookie + CSRF |
| Production | `https://app.example.test` | `https://api.example.test` | Session cookie + CSRF |
| Production admin | `https://admin.example.test` | `https://api.example.test` or dedicated admin API | **Open only required routes**, dedicated roles/permissions |
| CI preview | A **provisioned and revoked preview hostname** | Matching staging/preview API | Only when explicitly approved |

**One environment must never carry another environment's allowlist.** Production must not allow localhost, staging, or all `*.example.test` subdomains just because they belong to the same organization.

### 3.1. Route CORS Matrix

| Backend Route | Client | CORS? | Notes |
|---|---|---|---|
| `/api/web/**` | Cross-origin SPA | Yes, exact frontend origin | Browser session + CSRF |
| `GET /csrf` | Cross-origin SPA | Yes | JSON token, `no-store`, CDN bypass |
| `POST /login` | Cross-origin SPA | Yes | May preflight due to CSRF header |
| `POST /logout` | Cross-origin SPA | Yes | CSRF token + session |
| `/api/admin/**` | Cross-origin Admin SPA | Yes if reviewed, **dedicated admin origin/routes** | Never expose to regular frontend just because it shares the API |
| `/api/m2m/**` | Service clients | Normally **not needed** | Bearer-only, no cookie fallback |
| `/actuator/**` | Internal monitoring | Normally **no** | Separate network/auth |
| `/assets/**` same-origin with SPA | Same-origin browser | Not needed separately | CORS is not a caching/static delivery mechanism |
| Unclassified paths | None | **Never grant CORS** | Still default deny in Security |

The CORS allowlist must also align with authorization: letting a frontend read responses **never** grants admin roles or permission to view another user's resources.

## 4. Define Security Invariants Before Coding

Invariants that must always hold:

1. Only official origins of the active environment receive ACAO on credentialed routes.
2. ACAO is never `*` when using `Access-Control-Allow-Credentials: true`.
3. Raw `Origin` headers are never echoed blindly just because the header is present.
4. `Origin: null` is denied by default.
5. Production rejects localhost, staging, and preview origins unless explicitly approved as an exception.
6. Missing or malformed CORS configuration → **startup fails**, never silently falling back to a wildcard.
7. CORS never replaces authentication: cookies/sessions or Bearer tokens must still be validated.
8. Unsafe browser-cookie methods still pass through CSRF.
9. Preflight must be handled **before authentication**, as it usually carries no auth cookies.
10. CDNs never shared-cache private/token responses and never serve Origin A's ACAO to Origin B.
11. Edge/WAF-injected headers must never broaden CORS beyond Spring's policy.
12. Preview or temporary public origin changes must be tested and time-bound for revocation.

The test suite turns these invariants into release-blocking assertions.

## 5. Profile-Based Configuration: Separating Local, Staging, Production

A clean, auditable approach is keeping the Java code identical and injecting the origin list via **Spring Boot Configuration Properties**.

### 5.1. Illustrative File Layout

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml
```

In real applications, endpoint configs may come from a config server, Kubernetes ConfigMap, environment variables, or deployment parameters; the rule remains **explicit deployment-time allowlists**, never reading client `Origin` headers into config.

### 5.2. `application.yml` — No Default Origins

```yaml
# application.yml
spring:
  application:
    name: order-protection-demo

# Intentionally DO NOT define app.security.cors.allowed-origins here.
# If an environment with an allowlist is not activated,
# @ConfigurationProperties validation will fail startup.
```

**Never put**:

```yaml
# ANTI-PATTERN: dangerous fallback
app:
  security:
    cors:
      allowed-origins:
        - "*"
```

With configurable origin lists, Spring may reject wildcard + credentials or someone might "fix" it into an overly broad pattern. It is safer to have **no default origin**.

### 5.3. `application-local.yml`

```yaml
app:
  security:
    cors:
      allowed-origins:
        - "http://localhost:5173"
        # Enable only when the second hostname is genuinely used:
        # - "http://127.0.0.1:5173"
```

Do not use `http://localhost:*`, `http://127.0.0.1:*`, or `*` just to "avoid changing ports" unless you truly control those ports.

### 5.4. `application-staging.yml`

```yaml
app:
  security:
    cors:
      allowed-origins:
        - "https://app.staging.example.test"
```

If a staging admin frontend needs API access, add that origin **in its own route policy** or separate config source; do not treat this global `allowed-origins` as an admin grant.

### 5.5. `application-prod.yml`

```yaml
app:
  security:
    cors:
      allowed-origins:
        - "https://app.example.test"
```

Never copy `http://localhost:5173` or `https://app.staging.example.test` into production. The `https` scheme is mandatory for public production origins in this design.

### 5.6. Selecting Profiles at Deployment

Example starting locally with an explicit profile:

```bash
java -jar order-app.jar --spring.profiles.active=local
```

Staging and production should set profiles via version-controlled, reviewed deployment configuration—never controlled by client requests.

On Kubernetes or environments using config injection, you can write:

```yaml
app:
  security:
    cors:
      allowed-origins:
        - "${SPA_PUBLIC_ORIGIN}"
```

When `SPA_PUBLIC_ORIGIN` is unset, **never default** to `*` or localhost. Using an un-defaulted placeholder ensures Spring Boot fails startup if the variable is unresolved or fails validation.

### 5.7. Can One File Replace Three Profiles?

Yes, if deployment supplies a **reviewed per-environment origin list** from a secure config system. Even then, enforce:

- Startup validation.
- HTTPS/host/port constraints.
- Deployment provenance: where the config came from and who approved it.
- CI checks diffing staging vs. production.
- Smoke tests verifying real ACAO behind the edge.
- Zero wildcard fallback when env vars are empty.

## 6. Binding + Validation: Fail Closed at Startup

The example below targets **Spring Boot 3.x / Spring Security 6.x**, Java 17+, and `spring-boot-starter-validation`. Verify compatible packages and APIs on other versions.

### 6.1. Record-Based `@ConfigurationProperties`

```java
package example.security.cors;

import java.net.URI;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.security.cors")
public record CorsOriginProperties(
        @NotEmpty List<@NotBlank String> allowedOrigins) {

    public CorsOriginProperties {
        if (allowedOrigins == null || allowedOrigins.isEmpty()) {
            throw new IllegalArgumentException(
                "CORS allowed origins must be configured");
        }

        Set<String> unique = new HashSet<>();

        for (String value : allowedOrigins) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException(
                    "CORS origin must not be blank");
            }
            if (!unique.add(value)) {
                throw new IllegalArgumentException(
                    "Duplicate CORS origin: " + value);
            }
            if (value.contains("*")) {
                throw new IllegalArgumentException(
                    "Wildcard CORS origins are not allowed");
            }

            URI uri;
            try {
                uri = URI.create(value);
            } catch (IllegalArgumentException ex) {
                throw new IllegalArgumentException(
                    "Malformed CORS origin", ex);
            }

            String scheme = uri.getScheme();
            String host = uri.getHost();

            if (scheme == null || host == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())) {
                throw new IllegalArgumentException(
                    "CORS requires scheme://host[:port] only");
            }

            boolean https = scheme.equalsIgnoreCase("https");
            boolean loopbackHttp =
                scheme.equalsIgnoreCase("http")
                && (host.equalsIgnoreCase("localhost")
                    || host.equals("127.0.0.1")
                    || host.equals("[::1]"));

            if (!https && !loopbackHttp) {
                throw new IllegalArgumentException(
                    "Non-HTTPS CORS origin is only allowed for loopback");
            }
        }

        allowedOrigins = List.copyOf(allowedOrigins);
    }
}
```

**Sample code note:** This validation checks origin syntax, forbids wildcards, and restricts HTTP to localhost/loopback for lab convenience. Production also needs an **environment policy** forbidding localhost, enforced via CI/deployment gates and staging smoke tests later (or an environment-aware validator). This validator alone does **not** know whether `prod` is active and thus cannot catch a misconfigured localhost entry in prod by itself.

Syntactically valid entries like `http://127.0.0.1:9999` still must never reach production; verify that with a dedicated policy test.

### 6.2. Why Not Auto-Trim Origins?

If the config has whitespace, a path, or a wrong scheme, **fail** so operators fix it instead of silently normalizing into another origin. Never check only `URI.create(...).getHost()`, because matching hosts do not guarantee matching schemes or ports.

### 6.3. Registering with `@EnableConfigurationProperties`

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(CorsOriginProperties.class)
class CorsPropertiesConfiguration {}
```

If the project already uses `@ConfigurationPropertiesScan`, register the record via scanning instead of `@EnableConfigurationProperties` to avoid duplicate bean registration.

### 6.4. Fail Startup Instead of "Silently Disabling CORS"

For deployments confirmed to **require a cross-origin SPA**, missing config should fail startup. Conversely, for an intentionally same-origin app **that needs no CORS**, a different design may allow an empty list deliberately and omit CORS registration; do not apply this lab rule blindly to every app.

## 7. Servlet Spring Security: Creating CorsConfigurationSource

Servlet + Spring MVC example for browser routes:

```java
package example.security.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ServletCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource(
            CorsOriginProperties properties) {

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        CorsConfiguration browserApi = base(properties);
        browserApi.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE"));
        browserApi.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        browserApi.setExposedHeaders(List.of("X-Request-ID"));

        source.registerCorsConfiguration(
            "/api/web/**", browserApi);

        CorsConfiguration tokenEndpoint = base(properties);
        tokenEndpoint.setAllowedMethods(List.of("GET"));
        tokenEndpoint.setAllowedHeaders(List.of("Content-Type"));
        source.registerCorsConfiguration("/csrf", tokenEndpoint);

        CorsConfiguration login = base(properties);
        login.setAllowedMethods(List.of("POST"));
        login.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        source.registerCorsConfiguration("/login", login);

        CorsConfiguration logout = base(properties);
        logout.setAllowedMethods(List.of("POST"));
        logout.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        source.registerCorsConfiguration("/logout", logout);

        // No CORS registration for /api/m2m/**,
        // /actuator/**, or unapproved routes.
        return source;
    }

    private static CorsConfiguration base(
            CorsOriginProperties properties) {
        CorsConfiguration c = new CorsConfiguration();
        c.setAllowedOrigins(properties.allowedOrigins());
        c.setAllowCredentials(true);
        c.setMaxAge(600L);
        return c;
    }
}
```

### 7.1. Explaining Each Option

| Setting | Meaning | Risk If Misconfigured |
|---|---|---|
| `setAllowedOrigins` | Exact allowlist | Wildcards or broad patterns expose credentialed APIs |
| `setAllowCredentials(true)` | Browser lets JS read credentialed responses for allowed origins | Incompatible with `*` |
| `setAllowedMethods` | Methods permitted in preflight | Allowing unused methods increases API exposure |
| `setAllowedHeaders` | Custom request headers allowed | Omitting CSRF headers breaks preflight |
| `setExposedHeaders` | Response headers JS is allowed to read | Not how CSRF request headers are permitted |
| `setMaxAge(600)` | Browser preflight cache duration in seconds | Revoked origins may remain cached for a window |
| `registerCorsConfiguration("/api/web/**")` | Registers CORS only on the browser zone | Registering `/**` can expose admin or m2m routes |
| Unregistered routes | Grants no cross-origin read permission outside contract | Does not mean those routes skip authentication |

**CORS route config is not HTTP authorization.** `PATCH /api/web/profile` must still verify session, CSRF, principal, and owner; browser CORS "allowing" it only means the browser may send the request and read the response per policy.

### 7.2. Separating Admin CORS Properly

If the admin SPA lives at `https://admin.example.test`:

- Never simply add the admin origin to `/api/web/**`'s global `allowedOrigins`.
- Create a dedicated `AdminCorsProperties` or separate policy map allowlisting `/api/admin/**`.
- Register that `CorsConfiguration` strictly on admin paths.
- Still enforce `ROLE_ADMIN`/permissions in `SecurityFilterChain` and services.
- Verify `app.example.test` gets no CORS permission to read admin responses, and only admin sessions with the proper role succeed.

CORS does not replace RBAC; even from the valid admin origin, a user lacking the role receives 403.

## 8. Integrating Servlet CORS into HttpSecurity

Registering the source is not enough if Spring Security does not wire the right source/filter into the chain. Example browser chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserSecurityConfig {

    @Bean
    SecurityFilterChain browserSecurity(
            HttpSecurity http,
            UrlBasedCorsConfigurationSource corsSource)
            throws Exception {

        http
            .cors(cors -> cors.configurationSource(corsSource))
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/", "/csrf", "/assets/**").permitAll()
                .requestMatchers("/api/web/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

**Assumptions:** This is Servlet Spring Security 6.x config, omitting controllers, auth providers, custom AJAX status handlers, password encoders, and business services. Although `/login` and `/logout` are provided by Spring Security, the CORS source from Section 7 must still cover the exact routes called by the frontend.

### 8.1. CORS Must Handle Preflight Before Authentication

Preflight requests usually **do not carry session cookies**. If the authorization filter returns 401/302 before `CorsFilter`, the browser cannot call the API even when the user is logged in.

`HttpSecurity.cors(...)` integrates CORS in the proper filter order inside the security chain. **Never** work around this with a blanket `permitAll()` on `OPTIONS /**` without CORS rules: permitting authorization does not emit ACAO/ACAM/ACAH headers.

### 8.2. Multiple SecurityFilterChains

In a multi-chain setup:

- Machine chain `@Order(1)` with `securityMatcher("/api/m2m/**")`: bearer-only, no browser CORS unless a reviewed use case exists.
- Browser chain `@Order(2)`: cookie + CSRF, CORS using the browser allowlist.

Verify which chain handles preflight. `securityMatcher` selects the security chain **before** `authorizeHttpRequests`. If the machine chain captures a web route or vice versa, configuring `http.cors` on "the right chain on paper" will not help.

On chains needing CORS, bind the `configurationSource` **explicitly** to avoid ambiguity when multiple CORS beans exist. Do not register multiple `CorsFilter`s across app and gateway with uncontrolled ordering.

### 8.3. Should SPA Login/Logout Return JSON/Status or Redirect?

Default `formLogin` suits HTML form flows and returns 302; SPAs using `fetch` often prefer 204/401 per contract. Configure custom `AuthenticationSuccessHandler`/`FailureHandler` and logout success handlers as needed, **noting that CORS itself never changes the authentication response format**.

Test not only preflight, but also the actual `POST /login` with valid CSRF and browser cookie receipt; when using 302, verify redirect origin, cookies, security headers, and browser behavior.

### 8.4. Do Not Open `/api/m2m/**` Just Because Backend Services Send Bearer

Server-to-server clients are not subject to browser CORS. Resource Server JWT still validates signature, issuer, audience, and scope. CORS on machine APIs is a separate policy only if an approved browser bearer client exists, never a default.

## 9. WebFlux Reactive: Configuring CORS with the Same Policy

WebFlux uses `ServerHttpSecurity`/`SecurityWebFilterChain` and the **reactive** `UrlBasedCorsConfigurationSource`. Never force Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource` into Reactive.

### 9.1. Reactive CorsConfigurationSource

```java
package example.security.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource reactiveCorsSource(
            CorsOriginProperties properties) {

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        CorsConfiguration web = new CorsConfiguration();
        web.setAllowedOrigins(properties.allowedOrigins());
        web.setAllowCredentials(true);
        web.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE"));
        web.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        web.setExposedHeaders(List.of("X-Request-ID"));
        web.setMaxAge(600L);

        source.registerCorsConfiguration("/api/web/**", web);

        CorsConfiguration csrf = new CorsConfiguration(web);
        csrf.setAllowedMethods(List.of("GET"));
        source.registerCorsConfiguration("/csrf", csrf);

        CorsConfiguration login = new CorsConfiguration(web);
        login.setAllowedMethods(List.of("POST"));
        source.registerCorsConfiguration("/login", login);
        source.registerCorsConfiguration("/logout", login);

        return source;
    }
}
```

**This code is for a standalone WebFlux app**; never register both Servlet and Reactive beans in the same application and leave bean resolution to chance.

### 9.2. Reactive SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Bean
SecurityWebFilterChain reactiveWeb(
        ServerHttpSecurity http,
        UrlBasedCorsConfigurationSource reactiveCorsSource) {

    return http
        .cors(cors -> cors.configurationSource(reactiveCorsSource))
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET,
                "/", "/csrf", "/assets/**").permitAll()
            .pathMatchers("/api/web/**").authenticated()
            .anyExchange().denyAll())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
```

### 9.3. Reactive CSRF and Sessions

WebFlux uses `CsrfWebFilter`, `WebSession`, and reactive token repositories—never Servlet's `HttpSessionCsrfTokenRepository`. Preflight carries no authenticated `WebSession`, so CORS must be ordered properly inside `SecurityWebFilterChain`/reactive filters.

Browser cookie sessions and CSRF tokens remain **two independent requirements**. A reactive API returning JSON does not automatically become a stateless bearer-only API.

### 9.4. Avoid Double CORS Processing

If an app has a global `CorsWebFilter`, Spring Security CORS integration, and a gateway emitting ACAO, designate **one owner**. Overlapping layers cause:

- Duplicate `Access-Control-Allow-Origin` values.
- Edge ACAO mismatching the backend.
- Preflight bypassing security route configuration.
- CDN responses carrying another origin's headers.
- Correct headers on 200 but missing on 401/403/redirects.

Never let every layer "add CORS just to be safe."

## 10. Preflight: Sequence from Browser to Spring

Example frontend `https://app.staging.example.test` sending a JSON PATCH to the staging API:

```http
OPTIONS /api/web/profile HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
```

Valid CORS response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.staging.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PATCH,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
```

Exact header formatting, merging, or status codes vary across Spring versions, servers/edges, and policies. Assert **semantics** rather than rigid header order or casing.

### 10.1. What Preflight Does Not Do

- Does not prove the user is logged in.
- Does not submit a valid CSRF token for the actual PATCH.
- Does not grant owner/tenant authorization.
- Does not set `Set-Cookie` to "log in."
- Does not guarantee the browser will attach cookies on the actual request.
- Does not replace TLS/HSTS/CSP.

### 10.2. Outcome When the Origin Is Disallowed

If the request `Origin` is `https://evil.example.test`:

- No ACAO is emitted for the evil origin.
- Browser denies JS read access to credentialed responses.
- Spring's CORS processor may return 403 "Invalid CORS request."
- Do not rely solely on status codes; assert **no CORS headers are granted** outside the allowlist.

### 10.3. Preflight Cache Is Not CDN Cache

`Access-Control-Max-Age` tells the browser how long it may cache preflight permissions within browser limits. That caches permission decisions, **not** API response bodies. CDNs have independent cache keys/TTLs and may cache `OPTIONS` or actual responses per edge rules.

Lower `Max-Age` ahead of sensitive rollouts, and **never** assume updating the server allowlist immediately revokes preflight decisions already cached by browsers.

## 11. Actual Request: Cookies, CSRF, and Authorization

After preflight succeeds, the browser sends:

```http
PATCH /api/web/profile HTTP/1.1
Origin: https://app.staging.example.test
Cookie: JSESSIONID=<valid-session>
Content-Type: application/json
X-CSRF-TOKEN: <session-token>

{"displayName":"Learner"}
```

Inside Spring Security, the request must pass:

1. CORS for origin/method/headers.
2. Authentication: is the session cookie valid?
3. CSRF: does the token match the session/repository?
4. Authorization: can the principal access this route?
5. Service authorization: does the user own this object?
6. Validation and business rules.
7. Private caching and response header policy.

An actual request can pass CORS and still return 401/403 from downstream layers. That is not a reason to broaden ACAO.

### 11.1. Common Statuses

| Status | Likely Cause | What to Check |
|---|---|---|
| 200/204 OPTIONS | Preflight accepted | Do allowed origin/method/headers/credentials match? |
| 403 OPTIONS | CORS origin/method/header rejected, WAF, or filter order | CORS source, CDN/WAF, filter ordering |
| 200 GET | API returned data | Authz valid? Does actual response include ACAO? |
| 401 actual | Invalid/expired session or API contract | Was the cookie sent? |
| 403 actual | CSRF, missing role, owner mismatch, or WAF | Identify rejecting layer and check side effects |
| 302 actual | `formLogin` entry point or proxy redirect | Target `Location`, cookies, cross-origin redirect |
| 404 | Ingress path/handler/route | Prefix rewrite and selected chain |
| Browser "CORS error" | Failed preflight, missing ACAO, network/TLS, redirect, 401 lacking CORS, CDN | DevTools + edge logs + server traces |

**Never assume** every browser "CORS error" stems from `setAllowedOrigins`. TLS, DNS, WAF, proxy redirects, or CSP `connect-src` failures can look nearly identical from the frontend.

## 12. Frontend Fetch: Credentials Matching Origin Topology

### 12.1. Cross-Origin SPA and API

```javascript
const API_BASE = "https://api.staging.example.test";

async function readProfile() {
  const response = await fetch(API_BASE + "/api/web/profile", {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("Unable to load profile");
  }
  return response.json();
}
```

For cross-origin `fetch`, `credentials: "include"` tells the browser to send cookies and process credentialed responses per cookie and CORS rules. It does **not** bypass `SameSite` restrictions, blocked third-party cookies, or origin allowlists.

### 12.2. POST Login with CSRF

A session-cookie SPA should fetch a token before logging in:

```javascript
async function getCsrfToken() {
  const response = await fetch(API_BASE + "/csrf", {
    credentials: "include",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Missing CSRF token");
  return response.json(); // { token, headerName, parameterName }
}

async function signIn(username, password) {
  const csrf = await getCsrfToken();

  const response = await fetch(API_BASE + "/login", {
    method: "POST",
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body: new URLSearchParams({ username, password })
  });

  if (!response.ok) throw new Error("Sign in failed");

  // Spring Security may clear the old CSRF token on auth success.
  return getCsrfToken();
}
```

**Preconditions:** The backend exposes anonymous `GET /csrf` and a consistent login success contract. Default `formLogin` expects form parameters, not JSON credentials; if login returns 302 redirects, the frontend must handle status/redirects accordingly. Never put passwords or CSRF tokens in query strings or telemetry.

### 12.3. Do Not Use `credentials: "same-origin"` When the API Is on Another Subdomain

`same-origin` omits cookies when an SPA at `https://app.example.test` calls `https://api.example.test`. Server CORS may succeed while requests arrive anonymous. Use `"include"` for cross-origin cookie designs, and confirm browser cookie policies permit sending them.

### 12.4. SameSite and Path Are Independent Constraints

- `SameSite=Lax` can allow cookies between two **same-site** subdomains on the same scheme, while cross-origin `fetch` still requires CORS/`credentials: "include"`.
- If the SPA and API are truly **cross-site**, cookies may require `SameSite=None; Secure`; some browsers still restrict third-party cookies.
- Cookie `Path` must match the URLs the browser calls after any public prefix.
- `Secure` fits public HTTPS even when the internal hop to the backend is HTTP.
- Session `HttpOnly` does not stop the browser from sending cookies; it only blocks JS from reading them.

**Never blindly switch to `SameSite=None` to "fix CORS"** when the real bug is `credentials`, the allowlist, or a path prefix.

## 13. CORS Never Replaces CSRF

An attacker page can submit an HTML form to the API; scripts may be blocked from reading the response, yet the browser can still send the request depending on cookie policy. Therefore cookie-session apps still require CSRF tokens on unsafe methods.

| Case | CORS | CSRF | Auth/Authorization |
|---|---|---|---|
| GET public catalog from allowed SPA | Yes | Not needed for safe GET | Per public route |
| GET private profile from allowed SPA | Yes | Not needed for safe GET | **Requires session/owner** |
| POST login with cookie session | Yes if cross-origin | **Token required** | Spring authentication |
| PATCH profile with cookie session | Yes if cross-origin | **Token required** | Session + owner |
| POST logout with cookie session | Yes if cross-origin | **Token required** | Session lifecycle |
| POST bearer-only server-to-server API | Browser CORS not needed | Exemptible if **zero cookie fallback** | Bearer JWT/opaque, scope/tenant |
| HTTP HMAC webhook | Browser CORS not needed | Narrowly exempt if no browser session | Signature + anti-replay |

### 13.1. Why Include Login/Logout in CORS Config?

If the SPA is cross-origin and login/logout POSTs carry a custom CSRF header, the browser will preflight both routes. Registering CORS only on `/api/web/**` leaves business APIs working on paper while login/logout fail—even though `CsrfFilter` and authentication are configured properly.

### 13.2. `Origin` Can Be Spoofed by Non-Browser Clients

Server-side tools can send `Origin: https://app.example.test` without running at that origin. Never treat an "allowed Origin" as proof of an authenticated user, role, tenant, or write permission.

### 13.3. Fetch Metadata Is a Supplementary Layer

`Sec-Fetch-Site`/`Sec-Fetch-Mode`/`Origin`/`Referer` can assist in detecting cross-site requests under policy, but they do not replace synchronizer CSRF tokens and must not be trusted as an authentication factor.

## 14. CORS Anti-Patterns to Recognize

### 14.1. Arbitrary Origin Reflection

```java
// INCORRECT: any Origin is echoed back.
response.setHeader(
    "Access-Control-Allow-Origin",
    request.getHeader("Origin"));
response.setHeader(
    "Access-Control-Allow-Credentials",
    "true");
```

For browser clients, this grants credentialed response read access to unintended sites. Even though authentication is still required, attackers can abuse an active browser session.

### 14.2. `allowedOriginPatterns("*")` with Credentials

Spring echoes back the matched origin rather than literal `*`, so valid syntax **does not imply a safe policy**. Every origin is permitted when the pattern is `*`.

**Wildcards are forbidden in this lab.** If a business needs dynamic origins, build an explicit domain registration/approval flow with lifecycle limits.

### 14.3. `Access-Control-Allow-Origin: *` with Credentials

Browsers forbid JavaScript from reading credentialed responses when ACAO is `*`. "Fixing" it by switching to `*` pattern reflection surrenders origin control. Use an exact allowlist.

### 14.4. Opening `/**` to Every Route

`source.registerCorsConfiguration("/**", config)` can accidentally grant browser read access to:

- `/api/admin/**`.
- `/actuator/**`.
- `/api/m2m/**`.
- Newly added internal routes.
- Debug/test-only controllers.

CORS does not grant authorization by itself, but it widens the browser-readable surface. Open only routes with an actual frontend use case.

### 14.5. Allowing `Origin: null`

Browsers serialize `Origin: null` in opaque-origin contexts (file URLs, sandboxed iframes, data URLs, and redirects). Accepting literal `null` opens an untrusted class of origins—it does **not** mean "header absent."

Consider it only for a reviewed special case with compensating controls. **Deny by default.**

### 14.6. Using Host or `X-Forwarded-Host` as an Allowlist

`Host`/`Forwarded`/`X-Forwarded-Host` represent target/public authority across trust boundaries—**not** allowed JavaScript origins. Never write:

```java
// INCORRECT: treating Host/request metadata as a CORS allowlist source.
cors.setAllowedOrigins(
    List.of(request.getHeader("Origin")));
```

The allowlist must come from reviewed deployment configuration, never request headers.

### 14.7. Enabling All Methods/Headers to "Fix Preflight"

`allowedMethods("*")` / `allowedHeaders("*")` do not substitute for backend authorization. Allow only methods and headers the frontend actually sends; review and test new headers per environment.

### 14.8. Mixing Staging and Production Lists

Staging origins may run unreviewed code, and preview hosts may be controlled by other teams or face takeover risks. Production APIs must not trust them. Every environment requires its own owner, scope, and cleanup policy.

## 15. CSP: The Frontend Can Block Connections Before CORS

An SPA at `https://app.example.test` may receive a CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.example.test; object-src 'none'; base-uri 'self'
```

If `connect-src` omits the API origin, the browser blocks the request inside the frontend context; there will be no preflight and no backend logs. Never loosen CORS to fix a CSP failure.

### 15.1. CSP and CORS Are Different Checks

- CSP `connect-src`: which origins may the SPA **connect out to**?
- CORS ACAO: does the API allow JavaScript at that origin to **read the response**?
- CSRF: does an unsafe request carry a valid token?
- Authentication: is the session cookie or Bearer token valid?
- Authorization: does the principal have permission on the route/object?

A request can fail at any layer; inspect logs and DevTools to tell them apart.

### 15.2. HSTS/HTTPS and Origins

`http://app.example.test` differs from `https://app.example.test` even when HSTS upgrades connections in the browser. Production should declare **explicit HTTPS origins** with valid TLS certificates; avoid allowlisting HTTP merely for legacy redirects.

### 15.3. Security Headers Do Not Automatically Protect CORS

`X-Content-Type-Options: nosniff`, HSTS, frame protections, `Referrer-Policy`, and CSP belong in the security configuration, but they never replace origin allowlists, CSRF tokens, or RBAC.

## 16. CDN, Vary, and Caching: Origin-Only CORS Is Not Enough

Example:

```text
Request A: Origin https://app.staging.example.test
    → Spring returns ACAO A
    → CDN caches response by path, omitting Origin

Request B: Origin https://other.example.test
    → CDN HIT returns ACAO A
    → Browser B receives wrong header

Or the edge "rewrites" ACAO to origin B regardless of Spring policy
    → Risk of unintended access
```

### 16.1. `Vary: Origin` Is Required by Cache Semantics

If responses vary by `Origin`, the backend should emit `Vary: Origin`. For preflights, responses also depend on `Access-Control-Request-Method` and `Access-Control-Request-Headers`.

However, CDNs with custom cache keys or policies **may not honor `Vary` as expected**. Verify provider settings and test HIT/MISS behavior rather than trusting origin headers alone.

### 16.2. Private Responses Must Bypass, Not Just Add `Vary`

These routes:

- `GET /csrf`, login/logout/OAuth state.
- `GET /api/web/profile` or private user data.
- `PATCH /api/web/profile` and unsafe operations.
- Cookie-authenticated API responses.
- Bearer-authenticated private API responses.

Require `Cache-Control: no-store` at the origin **and** CDN shared-cache bypass. Never cache `GET /api/web/profile` just because `Cookie` was added to the cache key.

### 16.3. Public Cacheable Resources Need Variant-Key Tests

If a public catalog is genuinely cacheable and CORS headers vary by `Origin`:

1. Request from Origin A → MISS, ACAO A.
2. Request from Origin A → HIT, ACAO A.
3. Request from valid Origin B → ACAO B (proper variant) or bypass.
4. Request from invalid Origin X → no ACAO for X.
5. Reverse order B→A→X and confirm no bleed.
6. Test GET and preflight if the CDN caches OPTIONS.
7. Test 304/ETag revalidation and edge errors per policy.

### 16.4. Never Store `Set-Cookie` in Shared Cache Objects

CDNs differ in how they treat `Set-Cookie`; never assume every CDN automatically skips caching when `Set-Cookie` is present. Check real route policies and cache status headers, and purge any stale cached objects after policy updates.

### 16.5. Behavior on WAF/CDN-Generated Responses

WAF 403s, edge 404s, ingress 301/302s, and proxy 5xx responses may never reach Spring's CORS filter. If an allowed frontend needs to read error statuses/bodies per contract, configure an approved, non-wildcard edge CORS policy without leaking internals or credentials.

Never configure the edge to blindly reflect raw `Origin` on every error response.

## 17. Reverse Proxies: Origin and Forwarded Metadata Serve Different Roles

`Origin` identifies **the source of a JavaScript request**. `Host`/`X-Forwarded-Host` identify **the target public/backend authority** across hops. Never substitute one for the other.

Example:

```text
Browser:
  Origin: https://app.staging.example.test
  URL:    https://api.staging.example.test/api/web/profile

CDN / LB / ingress:
  Host: api.staging.example.test
  X-Forwarded-Proto: https
  X-Forwarded-Host: api.staging.example.test

Spring:
  CORS compares Origin against app.security.cors.allowed-origins
  URL building trusts forwarded metadata ONLY behind trusted edge
```

### 17.1. Illustrative Nginx Edge

```nginx
server {
    listen 443 ssl;
    server_name api.staging.example.test;

    # TLS certificate, default vhost deny, WAF/network policies
    # are fully configured outside this snippet.

    location / {
        proxy_pass http://spring-internal:8080;

        proxy_set_header Host api.staging.example.test;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.staging.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not add Access-Control-Allow-Origin at the edge.
        # Forward Origin to Spring per reviewed policy.
    }
}
```

This is not a complete production Nginx configuration. If Nginx sits behind a CDN, `$remote_addr` is usually the CDN/LB IP; use a trusted real-IP chain to record client IPs accurately, while **never using IP addresses as a CORS allowlist or authentication factor**.

### 17.2. Block Direct-Origin Bypass

Even with a sound CORS source, if the backend is directly reachable, clients can bypass CDN/WAF controls or forge forwarded metadata. Enforce network ACLs/security groups/NetworkPolicies/mTLS per topology. CORS is not a firewall.

### 17.3. Do Not Strip or Mutate `Origin` When Proxying

If a proxy strips `Origin` or rewrites it to the API host, the CORS filter treats the request as non-cross-origin or omits expected headers. Inspect **viewer requests** and **origin requests** to spot where headers are altered.

### 17.4. Public Prefixes and Path Matching

If the frontend calls `https://api.example.test/platform/api/web/profile` and the ingress strips `/platform`, Servlet/WebFlux CORS sources must match the **effective backend path**. `registerCorsConfiguration("/api/web/**", ...)` may fail to match if path/context/prefix handling diverges from design.

Verify both selected Spring Security chain and CORS mapping through the real public entry point.

### 17.5. Header Spoofing

```bash
# Only run tests against an authorized staging environment.
curl -i \
  -H 'Origin: https://app.staging.example.test' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  'https://api.staging.example.test/api/web/profile'
```

The edge must strip/overwrite client forwarded metadata; CORS decisions come from the configured allowlist, never `X-Forwarded-Host`. The request still requires session/authorization, so a 401 alone does not prove CORS mapping is right—check headers and per-layer logs.

## 18. MockMvc: Testing Preflight and Actual CORS on Servlet

Use `spring-boot-starter-test` + `spring-security-test` with a test context applying `CorsOriginProperties`/`ServletCorsConfig` and the full `SecurityFilterChain`.

### 18.1. Allowing the Expected Origin

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest(properties = {
    "app.security.cors.allowed-origins[0]=https://app.example.test"
})
@AutoConfigureMockMvc
class ServletCorsIT {

    @Autowired MockMvc mvc;

    @Test
    void allowedOriginCanPreflightPatchWithCsrfHeader()
            throws Exception {
        mvc.perform(options("/api/web/profile")
                .header(HttpHeaders.ORIGIN,
                    "https://app.example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                    "PATCH")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.test"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS,
                "true"));
    }
}
```

**Assumptions:** The Spring MVC/Servlet security context registers the CORS bean cleanly and test URLs exist; Spring's default preflight status may be 200. If your app/gateway returns 204, assert that contract while keeping header assertions.

### 18.2. Unknown Origins Must Be Rejected

```java
@Test
void unknownOriginIsNotGrantedCorsPermission()
        throws Exception {
    mvc.perform(options("/api/web/profile")
            .header(HttpHeaders.ORIGIN,
                "https://evil.example.test")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                "PATCH")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
}
```

In this default Spring CORS config, disallowed preflights typically return 403. Do not hardcode a 403 status assertion across all CDNs/WAFs; verify **no ACAO is granted** and inspect the response source on staging.

### 18.3. Localhost Is Disallowed in the Production Fixture

```java
@Test
void productionDoesNotGrantLocalhostOrigin()
        throws Exception {
    mvc.perform(options("/api/web/profile")
            .header(HttpHeaders.ORIGIN,
                "http://localhost:5173")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                "PATCH"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
}
```

This test boots with a **test allowlist containing only the production origin**. For real deployment acceptance, run equivalent probes against a production-like staging environment and inspect `SPRING_PROFILES_ACTIVE`/injected config.

### 18.4. Must Test Scheme and Port

Repeat tests for:

```text
https://app.example.test:8443        -> reject if not in allowlist
http://app.example.test              -> reject
https://app.staging.example.test      -> reject in prod
http://localhost:3000                -> reject in prod
https://evil.example.test             -> reject
null                                  -> reject
https://app.example.test              -> allow
```

Also check a missing `Origin`: that represents a same-origin or non-browser request and receives no CORS ACAO; **never** assume the API should reject every request lacking `Origin`, since server-to-server calls and normal navigations omit it.

### 18.5. Negative Method/Header Cases

- `Access-Control-Request-Method: TRACE` → rejected.
- `Access-Control-Request-Method: PATCH` with allowed origin → permitted on `/api/web/**`.
- `Access-Control-Request-Headers: x-csrf-token` → permitted.
- Arbitrary unreviewed header `x-debug-admin` → rejected in preflight.
- `POST /login` with CSRF header → matches CORS method/header contract.
- `PATCH /login` → preflight must reject per route policy.

### 18.6. Passing CORS Does Not Replace CSRF Tests

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;

@Test
void allowedOriginDoesNotBypassCsrf() throws Exception {
    mvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .header(HttpHeaders.ORIGIN,
                "https://app.example.test")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

**Only when** `POST /api/web/orders` has a matching handler/rule and CSRF enabled does this prove the filter cannot be bypassed. `with(user())` is only a test auth fixture, not a real cookie test. Also assert **zero side effects** in the service/repository.

### 18.7. A Valid CSRF Token Still Requires Role/Owner

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

@Test
void validCsrfDoesNotReplaceBusinessAuthorization()
        throws Exception {
    mvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .with(csrf())
            .header(HttpHeaders.ORIGIN,
                "https://app.example.test")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`201 Created` assumes an authorized user and valid payload; adjust if your handler returns a different status. Add tests verifying Alice cannot view/modify Bob's resources (403/404 per policy) even when both origin and CSRF are valid.

## 19. WebTestClient: Testing CORS on Reactive

In a WebFlux test context with `ReactiveCorsConfig` and `SecurityWebFilterChain` (not controller-only binding):

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

@Test
void reactiveAllowedPreflightSucceeds() {
    webTestClient.options().uri("/api/web/profile")
        .header(HttpHeaders.ORIGIN,
            "https://app.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
            "PATCH")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://app.example.test");
}

@Test
void reactiveUnknownOriginGetsNoPermission() {
    webTestClient.options().uri("/api/web/profile")
        .header(HttpHeaders.ORIGIN,
            "https://evil.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
            "PATCH")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
}
```

### 19.1. WebFlux Also Needs Positive/Negative CSRF Tests

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

@Test
void reactiveAllowedOriginCannotSkipCsrf() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/api/web/orders")
        .header(HttpHeaders.ORIGIN,
            "https://app.example.test")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveAllowedOriginWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .header(HttpHeaders.ORIGIN,
            "https://app.example.test")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

**Limitations:** `mockUser()`/`csrf()` inject Security test fixtures. They do not verify browser cookie flags, browser preflight caching, reverse proxy rewrites, or real `WebSession` cookies. Supplement with staging browser E2E.

### 19.2. When Reactive Tests Bind Only a Controller

`WebTestClient.bindToController(...)` bypasses `SecurityWebFilterChain`. To verify CORS integration, auth, and CSRF, bind to the application context with security web filters or run HTTP server integration tests.

## 20. Origin Config Validation: Testing Fail-Closed

### 20.1. Values That Must Fail at Startup

```text
[]
""
"*"
"https://*.example.test"
"https://app.example.test/"
"https://app.example.test/api"
"https://app.example.test?feature=1"
"https://app.example.test#fragment"
"http://app.example.test"
"javascript:alert(1)"
"null"
"ftp://app.example.test"
```

For local `http://localhost:5173`, the validation snippet permits loopback HTTP. Still, **production policy tests** must forbid all localhost origins.

### 20.2. Direct Unit Tests on the Validation Constructor

```java
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CorsOriginPropertiesTest {

    @Test
    void validProductionOrigin() {
        var props = new CorsOriginProperties(
            List.of("https://app.example.test"));
        assertEquals("https://app.example.test",
            props.allowedOrigins().get(0));
    }

    @Test
    void refusesWildcard() {
        assertThrows(IllegalArgumentException.class,
            () -> new CorsOriginProperties(List.of("*")));
    }

    @Test
    void refusesPathAndTrailingSlash() {
        assertThrows(IllegalArgumentException.class,
            () -> new CorsOriginProperties(
                List.of("https://app.example.test/login")));
        assertThrows(IllegalArgumentException.class,
            () -> new CorsOriginProperties(
                List.of("https://app.example.test/")));
    }

    @Test
    void refusesHttpOnPublicHost() {
        assertThrows(IllegalArgumentException.class,
            () -> new CorsOriginProperties(
                List.of("http://app.example.test")));
    }
}
```

### 20.3. Per-Environment Policy Tests Beyond Bean Binding

An allowlist with `http://localhost:5173` is valid for `local` but **must never** enter `prod`. Verify in CI:

- Load the effective `app.security.cors.allowed-origins` for production config (including overrides).
- Assert every entry is HTTPS and belongs to the approved production list.
- Assert **no** `localhost`, `127.0.0.1`, `[::1]`, staging, or preview hosts are present.
- Assert no wildcards, trailing slashes, `null`, paths, or queries exist.
- Assert origin counts and owner changes require code review/approval.
- Assert the backend **fails startup** if `prod` is missing the config.

Do not just grep a single YAML file if deployment uses environment overrides or a config server; inspect the **effective runtime configuration** without exposing secrets.

## 21. Browser E2E: Verifying Real CORS Behavior

`curl` can spoof `Origin` and ignores browser SOP; real browsers are required to prove CORS, credentials, cookies, and CSP.

### 21.1. Testing Allowed Origins with Playwright

TypeScript example with a staging SPA running at `https://app.staging.example.test`:

```typescript
import { test, expect } from '@playwright/test';

const APP = process.env.E2E_APP_ORIGIN ?? '';
const API = process.env.E2E_API_ORIGIN ?? '';

test('allowed SPA origin reads CSRF bootstrap', async ({ page }) => {
  if (!APP || !API) {
    throw new Error('Missing E2E_APP_ORIGIN/E2E_API_ORIGIN');
  }

  await page.goto(APP);

  const result = await page.evaluate(async (api) => {
    const response = await fetch(api + '/csrf', {
      credentials: 'include',
      cache: 'no-store'
    });

    return {
      status: response.status,
      ok: response.ok,
      contentType: response.headers.get('content-type')
    };
  }, API);

  expect(result.ok).toBe(true);
  expect(result.status).toBe(200);
  expect(result.contentType).toContain('application/json');
});
```

**Preconditions:** The SPA and anonymous `GET /csrf` endpoint are deployed per contract. Tests must not store tokens in reports; cookies must still be sent/received per `SameSite`/Domain/Path/Secure rules. If CSP `connect-src` omits the API origin, the request fails **before CORS**.

### 21.2. Testing a Disallowed Origin

Use a real fixture page at `https://untrusted.staging.example.test` owned by the team and authorized for testing. The browser loads that page and executes `fetch` to the API:

- The `fetch` promise rejects in the browser when CORS denies read access.
- Browser DevTools logs a CORS policy error.
- Never assume the server did not receive a GET; for simple requests, the browser may send the request while blocking JS from reading the response.
- Never place real user credentials on the untrusted fixture page; use synthetic accounts.
- Never run `page.goto(APP)` while overriding the `Origin` header and call that a "different browser origin": the execution origin is still `APP`.

### 21.3. Testing CSP Independently

If the allowed SPA has CSP `connect-src 'self'` while the API sits on another subdomain, `fetch` fails **without ever reaching the API**. Inspect browser console CSP violations and update frontend CSP for the exact API origin rather than changing the backend CORS allowlist.

### 21.4. Essential Cookie Checks

- Log in on staging and inspect `Set-Cookie` and browser storage.
- Confirm requests to `https://api.staging.example.test` carry the session cookie.
- Confirm `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` match policy.
- Confirm POST with CSRF header clears preflight and passes CSRF validation.
- Confirm logout invalidates the session.
- Confirm JS at an untrusted origin cannot read `/csrf` or private API bodies.

## 22. Manual Verification with curl (Headers Only)

### 22.1. Preflight from a Valid Origin

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.staging.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token' \
  'https://api.staging.example.test/api/web/profile'
```

Expect ACAO matching the staging origin, ACAC true, and valid methods/headers. Never use 200 status alone as proof that browser cookies or CSRF work.

### 22.2. Preflight from Localhost to Staging

```bash
curl -i -X OPTIONS \
  -H 'Origin: http://localhost:5173' \
  -H 'Access-Control-Request-Method: PATCH' \
  'https://api.staging.example.test/api/web/profile'
```

Expect **no ACAO** granted for localhost when staging disallows it. Spring's default processor typically returns 403.

### 22.3. Preflight from Staging to Production

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.staging.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  'https://api.example.test/api/web/profile'
```

Expect production to deny staging origins from reading credentialed responses. Run only authorized read-only/OPTIONS checks per organizational policy with rate limiting respected.

### 22.4. Testing `Origin: null`

```bash
curl -i -X OPTIONS \
  -H 'Origin: null' \
  -H 'Access-Control-Request-Method: PATCH' \
  'https://api.staging.example.test/api/web/profile'
```

Expect `Origin: null` to be rejected. This tests the literal string `null`, not a missing header.

### 22.5. Actual GET with Origin but No Cookie

```bash
curl -i \
  -H 'Origin: https://app.staging.example.test' \
  'https://api.staging.example.test/api/web/profile'
```

Expect 401 or a login redirect because no session is attached; the response may still include ACAO if CORS ran properly. `curl` **does not prove** JavaScript can read the response or that browsers attach session cookies, so browser E2E remains mandatory.

## 23. Minimum Test Matrix Per Environment

| Case | Local | Staging | Production |
|---|---|---|---|
| `http://localhost:5173` allowed | **Yes** | No | No |
| `http://127.0.0.1:5173` allowed | Only if declared | No | No |
| `https://app.staging.example.test` allowed | No unless needed | **Yes** | No |
| `https://app.example.test` allowed | No unless needed | No | **Yes** |
| `https://admin.example.test` allowed | Not by default | Not by default | Per admin-route policy |
| `Origin: null` | No | No | No |
| `Origin: https://evil.example.test` | No | No | No |
| Wildcard `*` | No | No | No |
| Origin with path/trailing slash in config | Startup fail | Startup fail | Startup fail |
| Wrong-scheme origin | No match/fail per policy | No | No |
| Wrong-port origin | No match | No match | No match |
| Allowed PATCH with CSRF header | CORS pass | CORS pass | CORS pass |
| Disallowed TRACE/preflight headers | Reject | Reject | Reject |
| Allowed origin + missing CSRF | 403/no side effects | 403/no side effects | 403/no side effects |
| Allowed origin + no session | 401/redirect per contract | Same | Same |
| Private CDN response HIT | N/A or BYPASS | **BYPASS** | **BYPASS** |
| No CORS on `/api/m2m/**` | Yes | Yes | Yes |
| Edge error headers | Test if proxy present | Test | Test |
| HTTPS/TLS/SameSite/HSTS | Controlled local policy | HTTPS mandatory | HTTPS mandatory |

This table reflects the **example contract**; if an environment has another approved frontend origin, update expected values per reviewed contract—never add wildcards to make the matrix "pass."

## 24. CI/CD and Configuration Provenance

### 24.1. Pipeline Stages

```mermaid
flowchart TD
    A["Pull request config or code"] --> B["Origin syntax/duplicates validation"]
    B --> C{"PASS?"}
    C -- "No" --> X["Block release"]
    C -- "Yes" --> D["Load effective local/staging/prod config"]
    D --> E["Assert environment separation"]
    E --> F{"PASS?"}
    F -- "No" --> X
    F -- "Yes" --> G["MockMvc/WebTestClient CORS + CSRF tests"]
    G --> H{"PASS?"}
    H -- "No" --> X
    H -- "Yes" --> I["Deploy staging with public CDN/ingress"]
    I --> J["Browser E2E + curl negative matrix"]
    J --> K{"PASS?"}
    K -- "No" --> X
    K -- "Yes" --> L["Review + controlled production rollout"]
    L --> M["Safe production smoke + monitoring"]
```

### 24.2. Governance for Origin Changes

Every change must record:

- Target environment and origin URL(s) added/removed.
- Owner of hostname, DNS/TLS, and frontend app.
- Exact routes requiring cross-origin calls.
- Credential mode: cookie/session vs. bearer.
- CORS scope and CORS-exposed headers.
- Impact on frontend CSP `connect-src`.
- Expiration date for preview or temporary origins.
- Security review results, negative tests, and rollback plan.

**Never** build a "click to allow a new origin" feature on an unapproved/unaudited public endpoint.

### 24.3. Preview Deployments

Preview URLs like `https://pr-183.preview.example.test` change constantly. Two relatively safe options:

1. Provision a dedicated preview backend/namespace configured with the **exact preview origin** via CI-verified deployment parameters with strict TTL/cleanup.
2. If using a wildcard pattern for previews, enforce strong isolation boundaries and explicit risk approval; never let preview wildcards hit production session APIs.

Never enable `allowedOriginPatterns("https://*.preview.example.test")` in production just for convenient UI reviews.

### 24.4. Rollback for CORS and Caching

When a disallowed origin is accidentally permitted:

1. Revoke the origin from the active runtime/deployment allowlist.
2. Check for any CDN/edge CORS overrides.
3. If tokens or private responses were cached, disable caching and purge objects.
4. Account for browser preflight caches (`Access-Control-Max-Age`) remaining active until TTL expiry; verify in practice.
5. Determine whether sensitive credentialed cross-origin reads occurred per incident process.
6. Roll back app, config, CDN, and ingress synchronously as needed.
7. Re-run allowed/denied origin smoke tests alongside auth and CSRF tests.

Changing ACAO does not alter session or token permissions. If data exposure is possible, investigate access logs and correlation IDs under security incident procedures rather than treating it as a "UI bug."

## 25. Observability: Pinpointing Where CORS Failed

| Layer | What to Collect | Avoid Logging |
|---|---|---|
| Browser | URL, execution origin, preflight/actual status, CSP/CORS console | Raw sessions, CSRF tokens, passwords |
| CDN/WAF | Edge rule, cache HIT/MISS, viewer status, request ID | `Authorization`/`Cookie`/header tokens |
| Ingress | Whether `Origin` was forwarded, effective path, upstream status | Raw credentials |
| Spring CORS | Origin allowed/denied, route, method, header names | Token values/PII |
| Spring Security | Auth/CSRF/authorization failure category | Session IDs/passwords |
| Controller/Service | Side effects, owner/tenant outcome | Sensitive body data |
| CI | Matrix status and config version | Secrets / full-credential HARs |

### 25.1. "CORS Errors" Do Not Always Produce Spring Logs

When browser CSP blocks a call, DNS/TLS fails, a CDN serves a HIT, or a WAF blocks before ingress, Spring never sees the request. Use gateway-standardized request IDs and timestamps, and distinguish **viewer responses** from **origin responses**.

### 25.2. Should 401/403 Include CORS Headers?

An allowed SPA may need to read a 401 to redirect the user to login. Without ACAO on the error response, the browser reports an opaque CORS error and JS cannot read the status. With Spring CORS integration, allowed origins can receive ACAO even on auth/CSRF rejections; inspect edge-generated errors separately.

Never emit ACAO for all origins at the WAF just to "ensure the frontend can read errors." Only allowlisted origins may read per policy.

### 25.3. Never Log Unbounded Raw `Origin` Values

`Origin` can be spoofed, arbitrarily long, or contain odd characters; if logged, enforce length limits and sanitization, and never treat it as verified identity. Base CORS allowlists on reviewed configuration—never a habit of "adding whatever origin shows up frequently in logs."

## 26. Common Errors and Fixes

### 26.1. Works Locally, Staging Preflight Returns 403

**Likely causes:** Staging origin missing from allowlist, profile not active, different API path rewrite, CDN/WAF stripping `Origin` or `Access-Control-Request-Headers`, or wrong security chain matched.

**Check:** Effective config, serialized browser origin, methods/headers, Spring/edge traces, and final response. Never use `*`.

### 26.2. Staging Works, Production Allows Localhost

**Likely causes:** Production fell back to default profile, env var overrode CORS list, local ConfigMap reused, or edge broadly echoed `Origin`.

**Check:** Effective property values (with secrets redacted), production negative probes for localhost and staging, and CDN response policies. Block release if failing.

### 26.3. OPTIONS Returns 200, but POST Returns 403

**Likely causes:** Preflight CORS passed, while the actual POST lacked a session, CSRF token, or role. These are **two independent layers**.

**Check:** Browser Cookie/CSRF headers, selected `SecurityFilterChain`, auth/session state, and no-side-effect evidence; never widen allowed methods to "fix CSRF."

### 26.4. Browser Reports CORS, curl GET Returns 200

**Likely causes:** `curl` ignores SOP/CORS, browser hit CSP, preflight failed, cookies were not sent, or ACAO was missing on the actual response.

**Check:** Browser DevTools Network, CSP console, preflight headers, `credentials`, and edge-returned responses.

### 26.5. Cookies Not Sent Between App and API Subdomains

**Likely causes:** `fetch` defaults to `credentials: "same-origin"`, cookie host/`Path`/`SameSite`/`Secure` mismatch, browser third-party restrictions, or proxy rewrites.

**Check:** Browser Storage/Network panels and server session cookie config. CORS `allowCredentials` does not force the browser to send cookies on its own.

### 26.6. Duplicate ACAO Header Values

**Likely causes:** Spring Security, MVC `@CrossOrigin`, global `CorsFilter`, ingress, and CDN are all adding ACAO.

**Fix:** Pick **one owner** and remove duplicate layers. Never add `Access-Control-Allow-Origin` in Nginx if Spring already owns the policy unless ownership is explicitly designed.

### 26.7. Adding `@CrossOrigin("*")` on a New Controller

**Risk:** Local annotations can punch holes in global policy; security CORS sources and MVC CORS mappings interact differently across versions.

**Fix:** Review/remove ad-hoc annotations; centralize CORS via deployment config and per-route policies. Verify new controllers do not expose unauthorized origins.

### 26.8. Private API Cache Returns Wrong Origin's ACAO

**Likely causes:** CDN cached responses without keying on `Origin` or edge overwrote headers. For private routes, **bypass shared caches** first; public cacheable routes need proper cache keys/`Vary` and HIT/MISS A/B/A testing.

### 26.9. Origin `https://app.example.test/` Fails to Match

The `Origin` header contains serialized scheme/host/port with no trailing slash. Remove trailing slashes from config; startup validators should fail early to catch this.

### 26.10. `Origin: null` Allowed Accidentally

Often caused by default wildcards/patterns or assuming `null` means "header missing." Remove `null` from allowlists, test opaque origins, and review file/sandboxed-iframe use cases.

### 26.11. `PATCH` Blocked While `GET` Works

JSON `PATCH` and custom CSRF headers require preflight; simple `GET` may not. Inspect `Access-Control-Request-Method`, `Access-Control-Request-Headers`, and route-specific lists. Never widen methods to `*` unnecessarily.

### 26.12. Error Statuses Unreadable from SPA

Allowed origins may receive ACAO on success while WAF 401/403 responses lack ACAO. Configure edge error CORS strictly for approved allowlisted origins—never wildcard ACAO and never leak internal error details.

### 26.13. Cross-Origin SPA Calling `/csrf` Redirects to Login

Anonymous access on the bootstrap endpoint was not permitted, or the proxy mis-redirected. If POST login is CSRF-protected, the SPA needs a token before login; allow anonymous `GET /csrf` with `no-store` and CDN bypass per threat model.

### 26.14. Switching to `SameSite=None` Still Fails

`SameSite` governs cookie sending, CORS governs browser JS reads, and browsers also enforce third-party cookie restrictions. Trace app/API URLs, site vs. origin, `credentials`, ACAO/ACAC, cookie flags, and CSP methodically instead of changing everything at once.

## 27. Integrated Exercise

Current system layout:

```text
Local SPA:       http://localhost:5173
Local API:       http://localhost:8080

Staging SPA:     https://app.staging.example.test
Staging API:     https://api.staging.example.test

Production SPA:  https://app.example.test
Production API:  https://api.example.test

Additional:
  https://admin.example.test   -> admin routes only
  https://pr-123.preview.example.test -> preview environment only
  /api/m2m/** -> service-to-service bearer
```

Mistakes made by the team:

1. `setAllowedOriginPatterns(List.of("*"))` and `setAllowCredentials(true)`.
2. Registered CORS only on `/api/web/**`, forgetting `/csrf`, `/login`, and `/logout`.
3. Copied localhost origin into production.
4. CDN caches all GETs by host/path, including `/csrf`.
5. Frontend cross-origin `fetch` uses `credentials: "same-origin"`.
6. `POST /api/web/orders` failed with missing CSRF, so devs want `csrf.disable()`.
7. Admin origin was added to every web API instead of just admin routes.
8. Both Spring and the ingress echo `Access-Control-Allow-Origin`.
9. Browser reports a "CORS error" when CSP `connect-src 'self'` blocks the API.
10. Preview wildcards were enabled in production.

### 27.1. Learner Tasks

Redesign:

- Local/staging/prod profile configs with fail-closed startup validation.
- CORS sources scoped to the right routes and browser origins.
- Spring Security integration for Servlet or Reactive.
- SPA login/CSRF/logout flows with proper `credentials`.
- Admin CORS policy and keeping machine APIs closed to browser CORS by default.
- Clear CDN caching, CSP, and edge ownership.
- Test matrix for 401/403/OPTIONS, valid/invalid origins, credentials, CSRF, and proxies.
- Rollback plan if production already exposed a wrong origin.

### 27.2. Suggested Solution

1. Use exact origins: localhost only in local, staging only in staging, prod only in prod.
2. Configure `CorsOriginProperties` to fail on missing/wildcard/path URLs; CI verifies prod has zero loopbacks.
3. Register only `/api/web/**` plus cross-origin browser auth/token endpoints; scope the admin origin separately.
4. Wire `http.cors(...)` or reactive equivalent so preflight runs before authentication; never permit all OPTIONS blindly instead of configuring CORS.
5. Keep `csrf(defaults)` on the cookie zone; browser sends session + token; never disable for JSON APIs.
6. Cross-origin frontend uses `credentials: "include"` with proper cookie domain/path/`SameSite`/`Secure`; CSP `connect-src` allows the exact API.
7. CDN bypasses `/csrf`/login/logout/private APIs; origin sends `no-store`; public cacheable variants test keys/`Vary`.
8. Pick Spring as the single CORS owner; remove ACAO reflection at ingress/WAF.
9. Test allowed/denied/localhost/staging/port/null origins via MockMvc, WebTestClient, curl, and real browsers.
10. Expire temporary/preview origins on schedule; roll back config, cache rules, edge header injections, and purge objects as needed.

**Key grading note:** A 403 from a missing CSRF token **must never** be misclassified as "broken CORS." Identify whether preflight passed and which filter rejected the actual request.

## 28. Grading Rubric

| Category | Weight | Criteria |
|---|---:|---|
| Understanding origin/SOP/CORS | 10% | Scheme/host/port, preflight vs. actual, browser vs. curl |
| Environment matrix | 15% | Local/staging/prod isolated, preview/admin scoped |
| Fail-closed config | 15% | Origin validation, missing config fails startup |
| Servlet/Reactive integration | 15% | Stack-matched source, CORS before auth |
| Cookie/CSRF/CORS | 15% | Credentials, no wildcards, unsafe requests keep CSRF |
| CDN/CSP/proxy | 10% | No-store/bypass/Vary, edge ownership, and CSP |
| Positive/negative testing | 15% | MockMvc/WebTestClient/browser/negative origins |
| Operational ownership | 5% | Review, expiry, rollback, and safe logs |
| **Total** | **100%** | No wildcards or localhost exposed in production |

**Critical failure:** Credentialed API allowing wildcards/all origins; unreviewed localhost/staging in production; accidental `Origin: null` allowance; disabling CSRF to "fix" CORS; tokens/private data shared-cached across users; proxy/edge echoing `Origin` without an allowlist.

## 29. Implementation Checklist

- [ ] Mapped frontend origins and API public origins for local, staging, and prod.
- [ ] Documented that same-site ≠ same-origin and cookie `SameSite` ≠ CORS.
- [ ] All allowlisted origins contain exact scheme/host/port with no paths or trailing slashes.
- [ ] Missing, empty, wildcard, or malformed configs fail startup.
- [ ] Local HTTP is restricted to loopback and approved ports.
- [ ] Production lists only required HTTPS browser origins; no `localhost`/`127.0.0.1`.
- [ ] Production rejects staging, preview, and test origins by default.
- [ ] `Origin: null` and unknown origins never receive ACAO.
- [ ] Neither `allowedOriginPatterns("*")` nor raw `Origin` reflection is used with credentials.
- [ ] `Host`/`X-Forwarded-Host` are never used as a CORS allowlist.
- [ ] CORS is registered only on `/api/web/**` and required browser auth/token endpoints.
- [ ] Admin CORS is scoped independently by both origin **and** route.
- [ ] Bearer-only machine APIs do not open browser CORS merely for cross-domain service calls.
- [ ] `setAllowCredentials(true)` is paired strictly with exact trusted origins.
- [ ] Allowed methods/headers match actual use cases, including CSRF headers.
- [ ] Exposed response headers include only what JS needs to read.
- [ ] `Access-Control-Max-Age` fits policy change velocity.
- [ ] Servlet uses `org.springframework.web.cors.UrlBasedCorsConfigurationSource`.
- [ ] Reactive uses `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`.
- [ ] Spring Security `cors(...)` is wired into the right chain before auth rejection.
- [ ] No duplicate `CorsFilter`/`CorsWebFilter`/ingress ACAO injections exist.
- [ ] Preflight `OPTIONS` requests are never redirected to login unintentionally.
- [ ] An allowed `Origin` never bypasses session, CSRF, or authorization.
- [ ] Login/logout/profile POSTs use valid CSRF tokens with cookie auth.
- [ ] Cross-origin frontend `fetch` uses `credentials: "include"` when sessions are needed.
- [ ] Cookies have `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` matching public URLs.
- [ ] CSP `connect-src` allows the exact API origin without broad wildcards.
- [ ] CDN bypasses `/csrf`/login/logout/session/private APIs.
- [ ] Origin and viewer responses apply proper `Vary`/cache policies.
- [ ] Public cacheable routes are A/B/A tested on both HIT and MISS.
- [ ] Error responses (401/403/404/WAF) enforce owner-consistent CORS policies.
- [ ] Reverse proxies preserve `Origin` accurately and sanitize forwarded headers.
- [ ] Direct-origin bypass is network-blocked; Host/SNI/TLS are valid.
- [ ] Public prefixes/path rewrites do not misalign CORS mappings or security chains.
- [ ] MockMvc tests cover allowed, denied, localhost, staging/prod, null, scheme, port, method, and header cases.
- [ ] WebTestClient tests reactive CORS and CSRF when using WebFlux.
- [ ] Browser E2E proves allowed origins read the API and denied origins cannot.
- [ ] CORS verification does not rely solely on `curl`, since `curl` ignores SOP.
- [ ] Authenticated actual requests are tested separately from preflights.
- [ ] Data owner, tenant, and roles are never inferred from `Origin`.
- [ ] Config changes and preview origins have clear owners, approvals, expiries, and cleanup.
- [ ] CI validates **effective production configuration**, not just raw YAML source.
- [ ] Logs exclude session cookies, JWTs, CSRF tokens, passwords, and sensitive bodies.
- [ ] Rollback covers app/config/CDN/WAF/ingress CORS rules and cache purging when needed.

## 30. Version-Matched References

Match documentation to the exact Spring Boot/Spring Security/Spring Framework and CDN versions in use; never assume illustrative snippets compile/pass unchanged on every release.

1. [Spring Framework — CORS MVC](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): `CorsConfiguration`, `@CrossOrigin`, MVC mappings.
2. [Spring Framework — CORS WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux-cors.html): reactive CORS mappings.
3. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS before Spring Security auth and `CorsConfigurationSource`.
4. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): WebFlux CORS integration.
5. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): cookie-session CSRF, token repositories, and login/logout.
6. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `WebSession`.
7. [Spring Security — HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS/CSP/cache control.
8. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): profiles, env overrides, and configuration properties.
9. [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): validated config bindings.
10. [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser SOP, credentials, preflight.
11. [MDN — Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): serialized origins, opaque origins.
12. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure/HttpOnly/SameSite/Domain/Path.
13. [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): `connect-src` and browser protections.
14. [Fetch Standard](https://fetch.spec.whatwg.org/): Origin, CORS-preflight, credentials, and response tainting.
15. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, shared caches, private/no-store.
16. [OWASP — CORS Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Origin_Resource_Sharing_Cheat_Sheet.html): origin validation, credentialed access.
17. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): CORS vs. CSRF, browser cookie threat model.
18. [Playwright — Browser Testing](https://playwright.dev/docs/intro): E2E tests with real browsers.

**Remember:** **CORS must be configured to match each environment's actual public origins**—local separate from staging, staging separate from production—and **only on routes the browser needs**. Use exact allowlists and fail-closed binding, never reflecting `Origin` or using wildcard patterns with credentials. Integrate CORS into the right Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain` so preflight is not blocked by authentication. After preflight, actual requests must still pass cookies/sessions, CSRF tokens, roles, and data ownership checks. Finally, verify across **browser, Spring, and CDN/ingress**: a passing ACAO header in a unit test does not prove a deployment is safe if edge rewrites or caches serve the wrong variant.
