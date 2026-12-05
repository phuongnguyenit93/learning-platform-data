# Environment- and Origin-Specific Configuration for Deployment

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Designing HTTP and browser protection configuration across **local, development, staging, and production** environments and according to the **browser-visible origin**. Applies CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, cookie/session, and proxy diagnostics together for both **Servlet/Spring MVC** and **Reactive/WebFlux**.  
> **Reference date:** 2026-11-26. Configuration examples use the Lambda DSL; proxy-related property names may differ between Spring Boot 3.x and 4.x. Always use documentation for your active version and verify real responses.

## 1. Lesson objectives

After this lesson, learners can:

1. Distinguish **environment**, **origin**, **site**, **host**, **public URL**, and **internal backend URL**.
2. Separate invariant security policies from deployment values allowed to vary between `local`, `staging`, and `prod`.
3. Load and validate origin lists, CSP, and HSTS using Spring Boot configuration properties; reject dangerous configs instead of opening access when variables are missing.
4. Configure CORS/CSRF/security headers and sessions properly for both `HttpSecurity`/`SecurityFilterChain` and `ServerHttpSecurity`/`SecurityWebFilterChain`.
5. Understand how ingress/reverse proxies, TLS termination, `Forwarded`/`X-Forwarded-*`, hostnames, and URL rewrites affect security.
6. Use HTTP tests and deployment workflows to catch wrong origins, 401/403 preflights, blocked cookies, missing HSTS, broken UI from CSP, and URLs bypassing filter chains.

### Running scenario

An application has a frontend and backend using cookie/session authentication:

| Environment | User-facing frontend | User-facing backend API | Internal backend |
| --- | --- | --- | --- |
| Local | `http://localhost:5173` | `http://localhost:8080` | `http://localhost:8080` |
| Staging | `https://app.staging.example.com` | `https://api.staging.example.com` | `http://api:8080` |
| Production | `https://app.example.com` | `https://api.example.com` | `http://api:8080` |

The `example.com` domains are illustrative, not live endpoints you can call directly. In staging/production, browsers use **public HTTPS**, while the application may receive plain HTTP from a reverse proxy on an internal network. Protection layers must be evaluated against both the **browser-facing URL** and **how Spring receives requests internally**.

## 2. Threat model: what changes per environment?

### 2.1. Goals that should NOT be relaxed across environments

| Policy | Local | Staging | Production |
| --- | --- | --- | --- |
| `/admin/**` requires ADMIN | Keep | Keep | Keep |
| Other routes require auth except public list | Keep | Keep | Keep |
| CSRF for browsers using automatic credentials | Keep | Keep | Keep |
| CORS never reflects arbitrary origins | Keep | Keep | Keep |
| Deliberately defined CSP policy | Keep baseline | Test near-prod | Verified enforce |
| Strict HTTP firewall | Keep | Keep | Keep |
| Never log tokens/sessions/passwords | Keep | Keep | Keep |
| Evaluate cookies/sessions/logout | Keep | Keep | Keep |

**Do not create a `@Profile("dev")` with `anyRequest().permitAll()` and `csrf.disable()` just to make frontend API calls easier.** The wrong profile in production could strip the entire security policy. An app that runs in development with weakened configuration proves nothing about its safety when promoted.

### 2.2. Values that genuinely change

- Allowed frontend origins, local HTTP ports, and staging/prod HTTPS domains.
- Whether the system terminates TLS directly or behind a proxy, and the list of trusted proxies.
- Real external asset CSP entries: CDNs, fonts, media, reporting endpoints.
- Cookie `Domain`/`Path`/`Secure`/`SameSite` settings per cross-origin/cross-site architecture.
- Certificate provisioning, secrets, session stores, key lifecycles, and timeouts per operational needs.
- Domain/HSTS policy, especially `includeSubDomains`/`preload` and HTTPS readiness of subdomains.
- Real monitoring/health-check endpoints—whether they are public and properly authorized.

These changes must be **bounded by validation and testing**, never turned into switches that disable protections in other environments.

## 3. Understanding "origin", "site", and deployment addresses accurately

### 3.1. An origin is the tuple scheme + host + port

An *origin* consists of:

```text
origin = scheme (http/https) + hostname + port (explicit when non-default)
```

| URL | Origin | Different origin from `https://app.example.com`? |
| --- | --- | --- |
| `https://app.example.com/dashboard` | `https://app.example.com` | No |
| `https://app.example.com:443/a` | `https://app.example.com` semantically | No |
| `https://api.example.com/orders` | `https://api.example.com` | **Yes**: different hostname |
| `http://app.example.com` | `http://app.example.com` | **Yes**: different scheme |
| `https://app.example.com:8443` | `https://app.example.com:8443` | **Yes**: different port |
| `http://localhost:5173` | `http://localhost:5173` | **Yes** vs. `http://localhost:8080` |

**Never** list an origin containing a path like `https://app.example.com/dashboard` in a CORS allowlist. Nor append a trailing slash `https://app.example.com/` as if it were part of the origin. `Origin` has no path, query, or fragment; CORS matches scheme/host/port.

Do not trust `Origin` as proof of an authenticated user: non-browser clients can send any `Origin` header they like. CORS governs response access from **browser JavaScript**, not authorization.

### 3.2. "Same-site" is not the same as "same-origin"

Suppose the frontend is `https://app.example.com` and the backend is `https://api.example.com`:

- They are **cross-origin**, so JavaScript needs CORS when calling the API.
- They may be **same-site** under *schemeful same-site* rules: same HTTPS scheme and same registrable domain `example.com`.
- `SameSite=Lax` or `Strict` cookies can behave differently from genuinely **cross-site** cases, e.g., frontend `https://app.other-example.net` calling backend `https://api.example.com`.

Therefore, **cross-origin does not automatically mean `SameSite=None`**. Before changing cookie settings, determine whether requests are same-site or cross-site under browser rules, where cookies are set, Domain/Path scope, and how fetch/XHR sends credentials.

When session cookies truly must be sent cross-site, you typically need `SameSite=None; Secure`, HTTPS, and proper `credentials` settings. Browser restrictions blocking third-party cookies may still interfere; `SameSite=None` **does not guarantee** browsers will always attach the cookie.

### 3.3. Public origin and backend origin can differ

```text
Browser
  https://api.example.com/orders
        |
        | TLS, Host, Origin, Cookies
        v
Edge / CDN / Ingress
  - terminate TLS
  - route by Host
  - may rewrite path /api -> /
  - add Forwarded or X-Forwarded-Proto
        |
        | HTTP inside trusted network
        v
Spring Boot backend http://api:8080/orders
        |
        +-- Spring Security chain
        +-- CSRF / CORS / headers / authorization
        +-- handler/controller
```

Do not put `http://api:8080` as a frontend origin in CORS when browsers only see `https://api.example.com`. Browsers send `Origin` from the frontend page, such as `https://app.example.com`; the user-facing API origin is `https://api.example.com`. Internal URLs are only for routing and proxy diagnostics.

## 4. Designing environment-based Spring Boot configuration

### 4.1. Invariants live in Java; deployment values live in properties

An organization can keep fixed rules:

```text
/public/**    -> permitAll
/admin/**     -> hasRole("ADMIN")
all other URLs -> authenticated
CSRF for browser cookies -> enabled
no wildcard origin with credentials
firewall -> strict
```

Meanwhile, only certain values vary by environment:

```yaml
# application.yml — shared defaults (ILLUSTRATIVE)
security:
  http:
    allowed-origins: []          # Do not open any origin by default
    allow-credentials: true
    csp: "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
    hsts-include-subdomains: false
    hsts-max-age: 365d
```

**Note:** if the app requires a browser frontend, an empty origins list in shared config should fail startup via validation (section 5), or reflect an intentional CORS-denying policy for services without cross-origin clients. Never fall back to wildcard `*` when config is missing.

Profile-specific files only illustrate deployment values; never add weakened security beans for a specific environment:

```yaml
# application-local.yml — local environment over HTTP example
security:
  http:
    allowed-origins:
      - "http://localhost:5173"
    hsts-include-subdomains: false
```

```yaml
# application-staging.yml — staging over public HTTPS
security:
  http:
    allowed-origins:
      - "https://app.staging.example.com"
    hsts-include-subdomains: false
```

```yaml
# application-prod.yml — production
security:
  http:
    allowed-origins:
      - "${SECURITY_FRONTEND_ORIGIN}"  # Supplied by deployment; no permissive default
    hsts-include-subdomains: false      # Enable true only after auditing all subdomains
```

Here `SECURITY_FRONTEND_ORIGIN` is an example environment variable that must be set to a value like `https://app.example.com`. An unresolved placeholder string is **not** a valid URL; validation must fail deployment before serving traffic.

**Select profiles from the deployment environment**, never hardcode `spring.profiles.active` inside `application-prod.yml`:

```bash
# Unix shell example; on Windows use the corresponding environment variable syntax.
export SPRING_PROFILES_ACTIVE=prod
export SECURITY_FRONTEND_ORIGIN=https://app.example.com
java -jar app.jar
```

Spring Boot loads properties from many sources (classpath, environment, external config, command line, etc.) with precedence rules. Inspect the **effective configuration** and key override sources; reading `application.yml` in source code alone does not prove runtime values. `spring.profiles.active` must reside in non-profile-specific sources (or environment variables/command line), not inside a document gated by `spring.config.activate.on-profile`.

### 4.2. Do not use profiles as a trust boundary

URL authorization/CSRF/header rules must not depend solely on whether a profile named `prod` is active. Deploying with the wrong profile must **not** turn an API into `permitAll`. Even if a production service starts with profile `local`, we still expect:

1. `/admin/**` keeps requiring ADMIN.
2. CSRF stays enabled.
3. CORS accepts only configured origins and is rejected by validators/deployment guards if a localhost HTTP origin leaks into public environments.
4. HTTPS security headers/CSRF/sessions do not vanish.

You can add a policy refusing startup if a production deployment lacks the expected profile or signed environment identity; **never rely on profile names alone as infrastructure authentication**. CI/CD/Kubernetes admission controls, secret access, RBAC, immutable deployment manifests, and response testing are also required.

### 4.3. Composite profile configuration

Spring Boot supports profile groups, e.g., a `staging` group activating several configs. However, `spring.profiles.active`, `spring.profiles.default`, and `spring.profiles.group` definitions have constraints requiring them in non-profile-specific documents. If properties fail to load, inspect property placement and precedence before modifying security filters.

Do not split configs into `cors-off`, `csrf-off`, `headers-off` profiles as a debugging shortcut; combining multiple profiles can create unintended security states. When testing an unusual setup locally, use an isolated test context rather than creating switches easily activated by mistake in staging/prod.

## 5. Startup configuration constraints: fail closed

A `@ConfigurationProperties` record binds and validates values before the application accepts requests.

### 5.1. Configuration record validating origins and CSP

```java
package com.example.security;

import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "security.http")
public record HttpProtectionProperties(
        List<String> allowedOrigins,
        boolean allowCredentials,
        String csp,
        boolean hstsIncludeSubdomains,
        Duration hstsMaxAge) {

    public HttpProtectionProperties {
        allowedOrigins = List.copyOf(
            Objects.requireNonNull(allowedOrigins, "allowedOrigins required"));
        if (allowedOrigins.isEmpty()) {
            throw new IllegalArgumentException(
                "A browser frontend origin must be explicitly configured");
        }
        for (String origin : allowedOrigins) {
            if (!origin.equals(origin.trim()) || origin.equals("*")) {
                throw new IllegalArgumentException("Invalid CORS origin: " + origin);
            }
            URI uri = URI.create(origin);
            String scheme = uri.getScheme();
            if (scheme == null
                    || !(scheme.equalsIgnoreCase("https")
                         || scheme.equalsIgnoreCase("http"))
                    || uri.getHost() == null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || uri.getUserInfo() != null) {
                throw new IllegalArgumentException(
                    "Expected exact origin: scheme://host[:port]");
            }
        }
        if (csp == null || csp.isBlank()) {
            throw new IllegalArgumentException("CSP must not be blank");
        }
        Objects.requireNonNull(hstsMaxAge, "hstsMaxAge required");
        if (hstsMaxAge.isNegative()) {
            throw new IllegalArgumentException(
                "HSTS max-age must not be negative");
        }
    }
}
```

This model is **for an application with an authorized cross-origin frontend**; if a service has no browser clients at all, design a separate model/validator allowing an empty CORS list and **emitting no CORS allow-origin**. Do not assume every Spring Boot API needs at least one CORS origin.

`List.copyOf` prevents modifying the allowlist after binding. The basic validator requires exact origins (no path, query, fragment, or userinfo). In production, extend checks to ports, IDN, avoiding wildcard `allowedOriginPatterns`, hostnames owned by the organization, and rejecting unresolved placeholders. Notice the code here **permits** HTTP origins for localhost; blocking HTTP origins in production is handled by the guardrail in section 5.3.

### 5.2. Registering properties with a configuration class

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(HttpProtectionProperties.class)
class HttpProtectionPropertyConfig {
}
```

In apps with appropriately scoped `@ConfigurationPropertiesScan`, Spring Boot can also discover the record automatically, though you should not accidentally register two beans for the same prefix. In Spring Boot 3/4, records support constructor binding; verify exact binding/validation behavior against your Boot version and starters.

### 5.3. Production-specific guardrail

You can add a check before the application becomes ready to serve traffic:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;

@Configuration
class ProductionOriginGuard {

    @Bean
    ApplicationRunner rejectInsecureProductionOrigins(
            HttpProtectionProperties properties,
            Environment environment) {

        return args -> {
            if (!environment.acceptsProfiles(Profiles.of("prod"))) {
                return;
            }
            for (String origin : properties.allowedOrigins()) {
                if (!origin.startsWith("https://")) {
                    throw new IllegalStateException(
                        "Production CORS origins must use HTTPS");
                }
                if (origin.contains("localhost")
                        || origin.contains("127.0.0.1")) {
                    throw new IllegalStateException(
                        "Localhost origins are forbidden in production");
                }
            }
        };
    }
}
```

This guardrail illustrates the **fail closed** principle and should be strengthened with trusted domain allowlists/manifests; substring checks like `contains("localhost")` are **not** enough to replace DNS/URI/IP validation or deployment boundaries. `ApplicationRunner` runs before Spring Boot signals readiness under its standard lifecycle, though the embedded web server may already have bound its port during context refresh. Configure ingress to route only to **ready** instances, and move critical checks directly into property-binding validation if you need to guarantee zero requests are ever served. Guardrails do not replace ingress/CI/CD controls.

Staging environments should also verify **HTTPS and staging domains**. Never switch to `allowedOrigins("*")` just to work around a configuration error.

## 6. Servlet: configuring CORS, CSRF, CSP, and HSTS from properties

The example below targets **Spring MVC/Servlet** using a `SecurityFilterChain` bean. User stores/authentication must be configured separately; only HTTP protection is shown here.

```java
package com.example.security.servlet;

import com.example.security.HttpProtectionProperties;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
class ServletHttpProtection {

    @Bean
    UrlBasedCorsConfigurationSource servletCorsSource(
            HttpProtectionProperties p) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(p.allowedOrigins());
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(p.allowCredentials());

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain browser(
            HttpSecurity http,
            UrlBasedCorsConfigurationSource servletCorsSource,
            HttpProtectionProperties p) throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .cors(cors -> cors.configurationSource(servletCorsSource))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(p.csp()))
                .httpStrictTransportSecurity(hsts -> hsts
                    .includeSubDomains(p.hstsIncludeSubdomains())
                    .maxAgeInSeconds(p.hstsMaxAge().toSeconds()))
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

Notes:

- `UrlBasedCorsConfigurationSource` here belongs to **`org.springframework.web.cors`** (Servlet), not the reactive package.
- `cors.configurationSource(...)` selects a policy source **explicitly**, which helps when an app has multiple CORS sources. If relying on Spring MVC CORS config, verify how Security auto-detects it in your version.
- `csrf(Customizer.withDefaults())` preserves CSRF when browsers auto-send session cookies; it should not be toggled by profile.
- CSP is declared explicitly; Spring Security **does not add a default CSP**.
- The HSTS header is added by Spring Security on **HTTPS** as recognized for the request; `hstsMaxAge` is a configured value and does not enable preload by default.
- A `SecurityFilterChain` without its own `securityMatcher` covers remaining requests. With multiple chains, verify CSP/CORS/CSRF on every chain.

**Do not copy this straight to production before tuning CSP and cookie policies.** `default-src 'self'` can block off-origin JS/CSS/CDNs, breaking functionality rather than indicating a Security bug.

## 7. Reactive: same policy, different beans for WebFlux

WebFlux uses `ServerHttpSecurity`/`SecurityWebFilterChain` and a **reactive CORS source**.

```java
package com.example.security.reactive;

import com.example.security.HttpProtectionProperties;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveHttpProtection {

    @Bean
    UrlBasedCorsConfigurationSource reactiveCorsSource(
            HttpProtectionProperties p) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(p.allowedOrigins());
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(p.allowCredentials());

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain browser(
            ServerHttpSecurity http,
            UrlBasedCorsConfigurationSource reactiveCorsSource,
            HttpProtectionProperties p) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/error").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(reactiveCorsSource))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(p.csp()))
                .hsts(hsts -> hsts
                    .includeSubdomains(p.hstsIncludeSubdomains())
                    .maxAge(p.hstsMaxAge()))
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Parts that **cannot** be copied verbatim from Servlet:

- The CORS source lives in `org.springframework.web.cors.reactive`.
- Reactive CSRF uses `CsrfWebFilter` and `WebSessionServerCsrfTokenRepository` by default, not `HttpSessionCsrfTokenRepository`.
- Reactive request matchers use `ServerWebExchangeMatcher`/`pathMatchers`, not Servlet `RequestMatcher`.
- Sessions and security context use `WebSession`/`ServerSecurityContextRepository`.
- The HSTS API is `.hsts(...).maxAge(Duration)`, unlike Servlet's `.httpStrictTransportSecurity(...).maxAgeInSeconds(long)`.

This is an **example for a standalone WebFlux app** and should not be registered alongside identically named Servlet configs in one context. If an application includes both Spring MVC and WebFlux dependencies, verify which `WebApplicationType` Boot actually selects rather than guessing from classpath libraries.

## 8. CORS by deployment origin: decisions and test workflow

### 8.1. CORS is not "allowing the internet"

Most APIs can receive requests from `curl` or mobile apps without CORS, because CORS is enforced by browsers. An unknown origin being unable to read responses from JavaScript does not mean requests cannot reach the server or mutate state. Authentication, authorization, CSRF, and abuse prevention remain independent mechanisms.

**Minimum rules** for a cookie-using frontend:

1. List exact origins (scheme/host/port); never use `*`.
2. Enable `allowCredentials=true` only when cross-origin cookies/credentials are actually needed.
3. Restrict HTTP methods and request headers.
4. For valid preflights, return the specific allow-origin, allowed methods/headers, and credentials as appropriate.
5. Distinguish frontend **origins** from API domains or internal service DNS names.
6. Test disallowed origins and error responses; responses must never grant CORS access to unknown origins.

### 8.2. Real preflight check

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Browsers may send preflights **without session cookies**. Therefore CORS must run before authentication; otherwise the app can reject preflights with 401/403. In Spring Security, configure the stack-matched `CorsConfigurationSource` and verify which filter chain serves the URL.

Check CDN/proxy caching: CORS responses varying by `Origin` must be cached under an appropriate policy, typically including `Vary: Origin` (and potentially preflight request headers). Misconfigured caches can serve one origin's allow-origin response to a different origin.

### 8.3. Vulnerability-prone configurations

| Mistake | Problem | Better approach |
| --- | --- | --- |
| `allowedOrigins("*")` + credentials | Invalid under standard credentialed CORS rules | Specific origins, validate allowlist |
| Reflecting any `Origin` header | Any website can read responses if credentials are allowed | Accept only pre-approved origins |
| `allowedOriginPatterns("https://*.example.com")` for all subdomains | One compromised subdomain gains API read access | Prefer exact origins; audit control of every subdomain |
| Using backend hostname `api:8080` as allowed origin | Real browsers never send internal backend origins | Configure public frontend origins |
| `@CrossOrigin("*")` scattered across controllers | Fragmented CORS rules easily bypassing central policy | Centralize policy source and test |
| Giving OPTIONS `permitAll` and skipping CORS filters | Passes authorization yet browser still blocks response | Wire proper CORS source |
| Disabling CSRF to "fix CORS" | Exposes cookie sessions to CSRF | Separate preflight, CORS, auth, and CSRF |

## 9. CSRF across environments: cookies, tokens, and sessions

CSRF is dangerous when browsers **automatically attach** credentials such as session cookies to requests triggered from another website. Changing domains between local/staging/prod affects cookies and tokens, but does not eliminate the threat model.

### 9.1. Do not judge CSRF solely by HTTP API style

| Authentication method | CSRF risk and configuration approach |
| --- | --- |
| Form login + session cookie | **Keep CSRF**; form POSTs and logout POSTs must carry tokens |
| SPA + session cookie | **Keep CSRF**; provide token issuance/refresh after login/logout |
| Bearer token explicitly sent in `Authorization`, no auth cookies | Can evaluate CSRF exemption on the API chain per threat model |
| HTTP Basic cached and auto-sent by browser | Still evaluate CSRF; never assume safe by default |
| Webhook with HMAC signature, timestamp, no session cookies | May exclude CSRF on that exact route, while validating signatures and anti-replay |

In Spring Security 6+, CSRF tokens use **deferred loading** and **BREACH masking**; SPAs reading raw tokens from cookies may need version-appropriate request handlers/SPA integration. Old tokens may be cleared on login/logout; the browser must fetch a fresh token before the next POST. Never disable CSRF app-wide just to silence 403 errors.

### 9.2. Cookie `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`

Session cookies must be verified against the **actual deployment origin**:

- `Secure`: transmitted only over HTTPS; public staging/prod need proper HTTPS handling.
- `HttpOnly`: blocks JavaScript from reading the session cookie; generally keep enabled for auth sessions.
- `SameSite`: controls cookie sending on same-site vs. cross-site requests; does not replace CSRF tokens.
- `Domain`: host-only cookies are narrower than `.example.com` cookies shared across all subdomains.
- `Path`: scopes where cookies are sent by path, though it does not create a security boundary between apps on the same origin.
- `Max-Age`/session timeout: defines session lifetime, expiration handling, and logout behavior.

**Do not set `HttpOnly=false` on the session cookie just so JavaScript can read it.** If an SPA needs to read an `XSRF-TOKEN` cookie, that is a **separate CSRF cookie** under an evaluated design, distinct from the authentication session cookie.

### 9.3. Spring Boot properties differ in namespace for Servlet and Reactive

**Servlet (illustrative `application-prod.yml`):**

```yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

**Reactive (`application-prod.yml` for a standalone WebFlux app):**

```yaml
server:
  reactive:
    session:
      timeout: 30m
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

These are **two separate applications**; cookie names, supported properties, and how servlet containers/WebSession adapters apply them can vary across Boot versions. For a genuinely cross-site frontend, you may need `same-site: none` with `secure: true` plus browser testing; do not switch to `none` merely because frontend and API live on different subdomains.

Locally over HTTP, `Secure` may prevent cookies from being sent in some setups (localhost has browser-specific exceptions depending on platform). Prefer running local HTTPS when mimicking production, or configure **bounded, tested** local cookie overrides without altering the production profile.

### 9.4. Session store when deploying multiple replicas

A successful login on pod A followed by a request routed to pod B can lose authentication/CSRF tokens if sessions live only in pod memory without sticky routing. Choose an explicit session strategy: a shared session store (e.g., Spring Session), bounded sticky sessions, or a non-session token design.

Every option must verify logout, timeouts, session fixation, rotation, cookie scope, and store resilience. Never assume two deployments with identical Security config have identical session behavior when their topology differs.

## 10. CSP and HSTS: deployment differences to avoid confusing

### 10.1. CSP must reflect assets the page actually loads

Baseline example:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'
```

This policy can block scripts on CDNs, font hosts, iframes, or cross-origin API calls if the app uses them; the goal is **controlling sources**, not breaking features. Understand directives such as `script-src`, `style-src`, `connect-src`, `img-src`, `font-src`, `frame-ancestors`, and nonces/hashes for dynamic scripts.

An SPA at `https://app.example.com` calling `https://api.example.com` must inspect CSP `connect-src` on the **frontend document**. **CORS is a backend policy**, whereas CSP `connect-src` is enforced by the browser based on the **frontend page** response. Tweaking backend API CORS does not fix a frontend CSP violation.

If the frontend is served from a web server/CDN independent of the Spring Security API, configuring CSP **on Spring API responses** does not replace CSP on CDN-served HTML pages. Attach policies where each response is served. In staging, use `Content-Security-Policy-Report-Only` to observe violations before enforcing in production when needed, with a clear deadline and regression tests so it doesn't stay report-only forever.

### 10.2. HSTS is not a profile toggle

Spring Security can emit HSTS by default over **HTTPS**; HSTS should not be expected over local HTTP. A production policy might look like:

```http
Strict-Transport-Security: max-age=31536000
```

or add `includeSubDomains` when every subdomain supports HTTPS. `preload` has strict requirements and is slow to reverse. If staging runs on a subdomain of a production domain that sets HSTS with `includeSubDomains`, browsers may still force HTTPS on staging; "turning off HSTS in staging" will not clear the parent policy already cached by browsers.

**Never put `max-age=0` in a local profile that could accidentally reach production**: that value tells browsers to delete HSTS state for the host, which is completely different from local HTTP simply omitting HSTS.

### 10.3. Security headers vs. CDN configuration

Spring Security supports `X-Content-Type-Options`, cache control, frame options, and HSTS per defaults/version. CSP **has no universal default**. CDNs/proxies may add/strip headers or serve static assets without requests ever hitting Spring. Clarify who owns:

1. CSP on HTML/frontend pages.
2. CORS for API origins.
3. `Cache-Control` for static assets vs. private data.
4. HSTS at the public HTTPS edge or on a backend configured with trusted forwarding.
5. Cookie flags at the app, session infrastructure, or ingress layer.

A header present in `MockMvc` yet missing on `https://app.example.com` does not prove Spring Security is broken; the CDN may be serving that resource. Conversely, a header emitted by a CDN does not prove Spring Security authorization ever ran.

## 11. Reverse proxies, TLS termination, and Forwarded headers

### 11.1. Why does Spring Security see HTTP while browsers see HTTPS?

```text
Client HTTPS :443 -----------------> Ingress / proxy
                                       |
                                       | HTTP :8080
                                       v
                                 Spring application

Client sees: scheme=https, host=api.example.com
Backend sees: scheme=http, host=api:8080
```

Certain logic (redirects, absolute URLs, secure-request checks, cookie flags, HSTS) needs the real public scheme/host. Proxies may send `Forwarded: proto=https;host=api.example.com` or `X-Forwarded-Proto: https`. However, if the app **trusts headers sent by arbitrary external clients**, attackers can spoof host/proto or trigger malicious redirects.

### 11.2. Define the trust boundary

- Ingress must **strip/overwrite** client-supplied `Forwarded`/`X-Forwarded-*` headers.
- The backend accepts traffic only from trusted proxies/networks and restricts trusted proxy/IP lists.
- Configure a forwarded-header strategy matching your Boot version, container, and deployment.
- Do not stack multiple forwarded-header processors that process headers twice or double prefixes.
- Test login/redirect URLs, HSTS, `Secure` cookies, Host validation, `X-Forwarded-Prefix`, and URL rewrites over public HTTPS.

### 11.3. Property names changed across Boot lines

In Spring Boot 3.x, documentation uses:

```yaml
# Spring Boot 3.x (verify exact patch branch)
server:
  forward-headers-strategy: framework
```

In newer Spring Boot documentation, the namespace may be:

```yaml
# Some newer Spring Boot lines: check exact application-properties
server:
  request:
    header:
      forwarded:
        strategy: framework
```

Do not paste both properties into the same YAML and guess which takes effect; verify the exact property name against your **resolved Spring Boot BOM** and inspect binding/condition logs. When using `framework`, Spring Framework handles forwarded headers via `ForwardedHeaderFilter` in Servlet and `ForwardedHeaderTransformer` in Reactive. With containers offering native support, you can use the version-appropriate native/web-server strategy alongside proper proxy trust to prevent header spoofing.

Never treat an `X-Forwarded-Proto: https` header sent straight from a browser as proof of real HTTPS. Only headers injected by a trusted proxy are meaningful at the backend.

### 11.4. URL rewrites and security matchers

A service exposed publicly at `/portal/api/orders` whose ingress rewrites `/portal/api` to `/` before forwarding to the backend means Spring Security usually matches the **backend path**. If a chain only specifies `securityMatcher("/portal/api/**")`, requests may not be handled as intended.

Test public URLs alongside backend paths, context paths, servlet paths, and filter-chain matchers. In Spring Security 7 Servlet, `PathPatternRequestMatcher` expects application-relative paths without the context root; when a servlet path exists, include the right prefix. Never loosen `/**` with `permitAll` to "fix" a mismatch.

## 12. HTTP firewall and security chains across infrastructures

When proxies or containers normalize URLs differently, variants such as `/admin//report`, encoded slashes `%2F`, semicolons `;`, or path traversal `..` can cause route handlers and authorization matchers to disagree. Spring Security Servlet uses `StrictHttpFirewall` by default; Reactive uses `StrictServerWebExchangeFirewall`.

**Invariant across local/staging/prod:** do not relax the firewall just to bypass a 400 error on staging. Trace where URL encoding happens (frontend, CDN, proxy, container), align path interpretation, and verify whether requests can be routed to sensitive handlers.

Keep a fallback `SecurityFilterChain`/`SecurityWebFilterChain` protecting remaining URLs. If one chain matches only `/api/**` while ingress strips the `/api` prefix, lacking a fallback can leave requests unprotected outside Spring Security.

Test scenarios:

| Input | Goal |
| --- | --- |
| `/admin/report` | USER denied, ADMIN permitted |
| `/admin/report/` | No bypass via trailing slash |
| `/admin//report` | Rejected or safely normalized, no bypass |
| `/admin/%2e%2e/public` | Cannot bypass authorization rules |
| `/admin;v=1/report` | Handled per strict firewall/parser policy |
| `/portal/api/orders` via public ingress | Hits intended chain after rewrite |
| `OPTIONS /orders` from unknown origin | Does not receive CORS allow-origin |

In WebFlux, never pull Servlet's `StrictHttpFirewall` into the Reactive pipeline. In Servlet, never disable the entire `FilterChainProxy` via `web.ignoring()` for static/public URLs if you still want Spring Security to write response headers.

## 13. Reusable tests across environments

### 13.1. First validate configuration after binding

Write tests for `HttpProtectionProperties` to ensure:

- Empty `allowedOrigins` or `*` → rejected when the service requires a frontend.
- `https://app.example.com/path` → rejected because an origin cannot have a path.
- `https://app.example.com/` → rejected as not an exact origin.
- `http://localhost:5173` accepted in local (if local config permits).
- `http://localhost:5173` in prod → rejected by the prod guardrail.
- Blank CSP or negative HSTS duration → rejected.
- Missing `SECURITY_FRONTEND_ORIGIN` in prod → service fails to become ready.

Run these tests in CI under **fixed environments/profiles**, independent of variables on developer machines.

### 13.2. Servlet: test Spring Security, not just controllers

With `MockMvc` wired with Spring Security, assuming `POST /orders` returns 200 with a valid CSRF token and user:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void servletProtectionContract() throws Exception {
    mvc.perform(get("/public/ping"))
        .andExpect(status().isOk())
        .andExpect(header().exists("Content-Security-Policy"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"));

    mvc.perform(get("/admin/report")
            .with(user("viewer").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("viewer").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("viewer").roles("USER"))
            .with(csrf()))
        .andExpect(status().isOk());
}
```

This is a test skeleton inside a class with `MockMvc mvc`, controllers, and appropriate fixtures. If POST returns 201/204, adjust expectations to match the HTTP contract rather than changing the CSRF policy. Always apply `springSecurity()` when building `MockMvc` manually; testing controllers without filters produces misleading results.

### 13.3. Reactive: test the same contract with WebTestClient

With `WebTestClient client` bound to `ApplicationContext` and `springSecurity()` applied:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveProtectionContract() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists("Content-Security-Policy");

    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

The test assumes handlers exist and user permissions match. `mockUser()` only simulates a user in bind-to-context tests; it is not real remote HTTP authentication.

### 13.4. Testing preflight and public HTTPS with curl

```bash
# Allowed-origin CORS (use a real endpoint in your test environment)
curl -i -X OPTIONS "https://api.staging.example.com/orders" \
  -H "Origin: https://app.staging.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

# Disallowed origin must receive no CORS grant
curl -i -X OPTIONS "https://api.staging.example.com/orders" \
  -H "Origin: https://untrusted.example" \
  -H "Access-Control-Request-Method: POST"

# Public headers over TLS/ingress
curl -i "https://api.staging.example.com/public/ping"
```

Replace `example.com` with endpoints you own; avoid placing real cookies/tokens in shared logs. On PowerShell, use `curl.exe` if `curl` is aliased to `Invoke-WebRequest`. When verifying HSTS, **never** call only internal `http://api:8080`. Test spoofed forwarded headers only in authorized test environments and never against out-of-scope systems.

### 13.5. Acceptance matrix to apply for every release

| Case | Local | Staging | Production |
| --- | --- | --- | --- |
| Public URL has CSP/nosniff headers | Test | Test | Smoke test |
| USER cannot read `/admin/**` | Test | Test | Smoke test with dedicated account |
| POST missing/invalid CSRF token | 403 | 403 | Authorized verification |
| POST valid CSRF token | Passes CSRF | Passes CSRF | Avoid mutating real data outside test scope |
| Preflight valid Origin | Allows localhost origin | Allows staging origin | Allows prod origin |
| Preflight invalid Origin | Denied | Denied | Denied |
| Session cookie flags | Suitable for local | `Secure` and HTTPS | `Secure` and HTTPS |
| HSTS on public HTTPS | Optional if local HTTP | Present per policy | Present per policy |
| Frontend/CDN page CSP | Test dev UX | Report-only/enforce per plan | Appropriate enforce |
| URL rewrite/encoded path | Unit/integration | End-to-end via ingress | Controlled smoke test |
| Logout/session expiry/replicas | Test | Multi-instance test | Monitoring/regression |

## 14. Troubleshooting environment-specific configuration issues

### Issue A — Works locally, fails CORS on staging

**Symptom:** frontend `https://app.staging.example.com` sends preflight, API returns missing `Access-Control-Allow-Origin` or 403.

**Check:** whether bound `security.http.allowed-origins` holds the exact staging origin; whether `Origin` differs in port/scheme; whether Servlet/Reactive CORS source uses the right package; whether the URL's filter chain configures `cors(...)`; whether ingress blocks OPTIONS. Never "fix" with `allowedOrigins("*")` or disabling CSRF.

### Issue B — `Access-Control-Allow-Origin` is present, yet browser still omits cookies

**Possible causes:** `fetch` omits `credentials: "include"`, server omits `Access-Control-Allow-Credentials: true`, cookie has wrong Domain/Path/Secure/SameSite, browser third-party cookie policy, or expired session.

**Check:** Network tab in the actual browser and request/response cookies, not just cURL. CORS credential approval is distinct from whether the browser has a valid cookie eligible to send.

### Issue C — HTTPS login redirects back to HTTP

**Possible causes:** backend does not know the public scheme because TLS terminates at the proxy, forwarded headers are unhandled or processed multiple times incorrectly.

**Check:** `Location` header, proxy trust, Boot forwarded strategy for your version, `Secure` cookies, and redirect URLs. Never trust client-supplied `X-Forwarded-Proto`.

### Issue D — HSTS differs between staging and production

**Possible causes:** public HTTPS vs. backend HTTP, CDN-specific policy, parent-domain HSTS `includeSubDomains`, multiple header writers, or edge rollout mismatch.

**Check:** `curl -i https://...` along the real path, source writing `Strict-Transport-Security`, parent-domain HSTS policy, and caching/TTLs. Do not infer from localhost HTTP tests.

### Issue E — CSP blocks API calls even though CORS is right

**Symptom:** browser console logs "Refused to connect ... violates connect-src".

**Cause:** CSP `connect-src` on the frontend response does not allow the API origin. Server CORS may already be fine. **Fix:** deliberately update frontend CSP with the exact API origin, keep backend CORS allowlist intact, and test the real call path.

### Issue F — CSP is missing only on static assets or CDN pages

**Cause:** responses do not pass through Spring Security; ingress/CDN serves them directly or Servlet uses `web.ignoring()`. Configure headers where responses are emitted and check `permitAll()` vs. `ignoring()`.

### Issue G — POST returns 403 after a second login

**Cause:** old tokens cleared/rotated, deferred CSRF loading, SPA hasn't fetched the fresh token, cookie/session mismatch across domains, or multi-replica load balancing.

**Check:** CSRF repository, token request handler, cookie scope, session store, login/logout lifecycle; distinguish CSRF denials from authorization denials.

### Issue H — Sensitive URLs become public in a new environment

**Cause:** ingress strips a prefix, different servlet context/servlet path, or missing fallback chain; `securityMatcher("/api/**")` fails to cover rewritten backend URLs.

**Check:** `@Order` and matchers of every chain, selected chain logs, actual backend request paths, firewall/normalization; test USER/ADMIN through ingress.

### Issue I — Production accidentally receives a localhost origin

**Cause:** wrong profile, CI reusing local properties, env vars overriding config files, or missing validation.

**Fix:** fail-closed guardrails, production domain allowlists in deployment manifests, inspect effective configuration, and run post-promote smoke tests. Never rely solely on the name `prod`.

## 15. Security configuration change and release workflow

1. **Identify resolved versions.** Record Spring Boot, Spring Framework, Spring Security, JDK, and Servlet/WebFlux; check BOM/dependency overrides. Property names and DSL APIs can differ across Boot 3/4 and Security 6/7.
2. **Map public request paths.** Record public frontend/API origins, ports, path rewrites, TLS termination, and trusted proxy ranges.
3. **Classify by environment.** Only origins and infrastructure parameters may vary; authorization, CSRF, strict firewall, and core rules remain invariant.
4. **Externalize sensitive config.** Never store passwords/private keys/tokens in source YAML; use a secret manager/store with least-privilege access.
5. **Validate at startup.** Reject wildcard origins, URLs with paths, blank CSP, non-HTTPS origins in prod, and domain/port/credential constraints.
6. **Configure per-stack adapters.** Servlet `SecurityFilterChain` + Servlet CORS source; WebFlux `SecurityWebFilterChain` + Reactive CORS source.
7. **Run CI tests across configurations.** Test local/staging/prod bindings, valid/invalid origins, CSRF tokens, authorization, CSP/HSTS, and sessions.
8. **Deploy to production-like staging.** Match ingress/TLS, session store, cookie policy, and proxy trust; test multi-replica behavior.
9. **Canary/promote with observability.** Monitor 401/403 spikes, preflight failures, CSP violations, logout/session anomalies, and header regressions; never log tokens/cookies.
10. **Maintain rollback plans.** Rollback covers not only code, but also config, secret rotation, CDN caches, cookie/domain settings, and long-lived HSTS.

**Never treat "started cleanly with `SPRING_PROFILES_ACTIVE=prod`" as security verification.** Verify HTTP responses, chain selection, proxies, browsers, and credential lifecycles in public environments.

## 16. Practice exercises

### Exercise 1 — Validating origins across three environments

Create `application-local.yml`, `application-staging.yml`, and `application-prod.yml` with origins matching the table in section 1. Define `HttpProtectionProperties` and add tests for:

- `https://app.example.com` → valid for prod.
- `http://localhost:5173` → valid for local, rejected by prod guardrail.
- `https://app.example.com/dashboard` and `https://app.example.com/` → rejected as not exact origins.
- `*` → rejected.
- missing `SECURITY_FRONTEND_ORIGIN` → service fails readiness in prod.

Explain why validation is superior to falling back to wildcards when config is missing.

### Exercise 2 — Valid CORS yet cookies are still blocked

Suppose frontend `https://app.other-example.net` calls `https://api.example.com` using `fetch(..., {credentials: "include"})`. The server returns valid CORS allow-origin/allow-credentials, yet the browser omits the session cookie. Analyze `SameSite=None; Secure`, cookie Domain/Path, third-party cookie restrictions, and scheme/port mismatches.

Contrast this with frontend `https://app.example.com` calling `https://api.example.com`: different origins, yet potentially same-site.

### Exercise 3 — HSTS and reverse proxies

Staging uses public HTTPS with an HTTP backend. Calling localhost omits HSTS; calling the public URL sometimes includes it. Design three independent checks to identify the HSTS source, trusted forwarded headers, proxy redirects, and scheme detection while ensuring spoofed client headers are rejected.

### Exercise 4 — Two stacks, one policy

Create an independent Servlet app and WebFlux app sharing `HttpProtectionProperties`. Both expose `/public/ping` publicly, require ADMIN for `/admin/report`, require CSRF with session cookies on `POST /orders`, and enforce the staging CORS allowlist. Write MockMvc/WebTestClient tests and cURL preflights proving equivalent policy despite different implementations.

### Exercise 5 — Frontend CSP vs. backend CORS

`https://app.example.com` loads from a CDN and calls `https://api.example.com`. The browser reports a CSP `connect-src` violation with no CORS error. Identify who owns the CSP header, add the API origin to `connect-src` in a controlled way, and keep backend CORS unchanged. Explain why changing backend CORS alone cannot fix the error.

### Exercise 6 — Load balancing and CSRF/sessions

Deploy two replicas where each pod stores sessions in memory. Login succeeds on pod A; the next POST hits pod B and fails with 403 because the session/token is missing. Propose a shared session store or suitable strategy, and add multi-replica login/logout/token-refresh tests.

## 17. Pre-go-live checklist

- [ ] Public origins (scheme/host/port) and internal backend addresses are documented; no paths appear in CORS allowlists.
- [ ] Same-origin/same-site/cross-site relationships are verified; `SameSite=None` is not enabled merely for differing subdomains.
- [ ] No profile disables CSRF, auth, headers, or firewall in public deployments.
- [ ] Missing/invalid properties (wildcards, HTTP in prod, blank CSP) fail startup or readiness.
- [ ] Secrets/credentials never appear in source YAML, build artifacts, or logs.
- [ ] Correct Servlet/Reactive CORS source selected; allowed/disallowed origins verified with real preflights.
- [ ] CSRF tokens and session/login/logout work with browser cookies, including across multiple replicas.
- [ ] CSP is accurate on **frontend HTML responses**, `connect-src` allows required APIs, and report-only/enforce rollout is planned.
- [ ] HSTS is verified over public HTTPS; `includeSubDomains`/`preload` are operationally reviewed.
- [ ] Proxy forwarded-header handling matches the Boot version and trusts only verified proxies; URLs/redirects are safe from host/proto spoofing.
- [ ] Firewall and fallback chains protect encoded/rewritten paths, admin routes, and sensitive operational endpoints.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` are verified in browsers and HTTP responses.
- [ ] CI tests and staging/prod smoke tests cover 401/403, CORS, CSRF, CSP, HSTS, and sessions.
- [ ] Monitoring, rollback plan, and ownership for updating allowlists/domains/HSTS are in place.

## Official references

1. [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html) — profile activation, profile-specific config, profile groups, and property source precedence.
2. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property sources, environment variables, configuration binding, and runtime values.
3. [Spring Boot — Embedded Web Servers / Reverse Proxy](https://docs.spring.io/spring-boot/how-to/webserver.html) — forwarded headers and strategies for detecting public scheme/host; check against your active Boot branch.
4. [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html) — `server.forward-headers-strategy` for the 3.x line.
5. [Spring Boot — Servlet Web Applications](https://docs.spring.io/spring-boot/reference/web/servlet.html) — session cookies, `SameSite`, and embedded container customization.
6. [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — version-accurate reference for `server.servlet.session.*` / `server.reactive.session.*`.
7. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — CORS sources, preflights, and per-chain configuration.
8. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) and [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — sessions, CSRF token repositories, SPA/BREACH, and login/logout.
9. [Spring Security — Servlet Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) and [Reactive Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — CSP, HSTS, caching, and clickjacking.
10. [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) and [Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — request normalization and handling malformed URLs.

**Self-assessment:** Which `Origin` header does the browser send when the frontend is at `https://app.example.com` and the internal backend is `http://api:8080`? Why can two distinct origins still be same-site? Why does a successful CORS response not guarantee the browser will send cookies? Where must HSTS be measured when TLS terminates at ingress? And what prevents local configuration from accidentally opening permissions in production?
