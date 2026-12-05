# Managing Protection Configurations by Environment and Version

## Objectives and Context

In the **SPRING_SECURITY_HTTP_PROTECTION** module, a Spring Security application is protected by multiple layers: **CSRF**, **CORS**, **HTTP security headers**, **Content Security Policy (CSP)**, **HTTP Strict Transport Security (HSTS)**, **HTTP firewall**, and **session/cookie protection**. Writing a correct **SecurityFilterChain** in a development environment is not enough to guarantee that the application remains secure in staging, production, or after a Spring Boot/Spring Security upgrade.

This lesson, **"Managing Protection Configurations by Environment and Version"**, focuses on the operational lifecycle: **define policy → declare configuration → build/test → release → monitor → detect drift → remediate or rollback**. It applies to both **Servlet** and **Reactive/WebFlux**, while also accounting for proxy/gateway/CDN layers, TLS termination, and frontend browser configuration.

Learning objectives:

1. Build a **security control matrix** by environment (local, CI, staging, production) and by version.
2. Distinguish between **desired configuration** in Git, **effective configuration** at runtime, and **observed behavior** in the browser/edge.
3. Use Spring Boot externalized configuration and profiles without arbitrarily disabling critical defense mechanisms.
4. Configure CSRF, CORS, CSP, HSTS, cookies/sessions, and HTTP firewall on both **Servlet** and **WebFlux**.
5. Manage dependencies with a BOM, verify API changes across versions, and run regression tests before upgrading.
6. Design **fail-closed** tests that detect wildcard CORS, missing CSRF, missing security headers, and HTTPS proxy misconfigurations.
7. Monitor configuration drift, measure rollout quality, define alerts, and maintain incident runbooks and controlled rollbacks.
8. Avoid putting cookies, JWTs, CSRF tokens, or sensitive data into logs, metrics labels, and publicly exposed configurations.

### Terminology

| Term | Meaning |
| --- | --- |
| **Policy** | Desired security rules: who can access, how cookies are used, and how CSRF/CSP/HSTS are enabled |
| **Configuration** | How policy is expressed as properties, Java SecurityFilterChain, gateway rules, and manifests |
| **Effective configuration** | The configuration actually in effect after precedence, profiles, conditionals, filter-chain matchers, and the runtime environment |
| **Configuration drift** | Divergence between the approved standard configuration and the actual state on a pod/instance/gateway |
| **Version matrix** | Constraint table for Spring Boot, Spring Framework, Spring Security, Java, and test dependencies |
| **Fail closed** | If a required configuration is missing/invalid, refuse to start or deny the operation rather than opening access |
| **Canary rollout** | Deploying to a small fraction of traffic for observation before expanding |
| **Rollback** | Reverting to a known-good artifact/configuration; do not assume rollback automatically reverses mutated data or sessions |

## 1. Why Must Protection Configuration Be Managed Like an Operational Product?

An application may work locally yet run into the following situations upon deployment:

- **CSRF**: A developer disables CSRF for convenient Postman calls, and a production profile accidentally inherits that configuration.
- **CORS**: The initial version only allows the real frontend origin, while a hotfix opens a wildcard or reflects every Origin with credentials to "fix errors".
- **HSTS**: A proxy terminates HTTPS, so the backend sees HTTP and omits HSTS on HTTPS responses at the edge.
- **CSP**: Policy changes across CDNs or frontend releases; an external script change either breaks the website into a blank page or opens unreviewed script sources.
- **Session**: Cookie Secure/HttpOnly/SameSite attributes differ across instances; a user can log in on pod A, but logout or refresh fails on pod B.
- **HTTP firewall**: The gateway and Spring Security handle encoded slashes, semicolons, or URL normalization differently, resulting in 400/403 errors or matcher bypasses.
- **Dependency**: Spring Security is upgraded, but an older spring-security-config module remains on the runtime classpath, causing method errors or altering default protections.
- **Observability**: Enabling debug logging across the entire security chain accidentally logs tokens, Cookies, Authorization headers, or user request bodies.
- **Rollback**: Reverting to an older build without reverting the corresponding policy config/CDN leaves the system broken.

These issues rarely come down to a single line of code. A mechanism is needed to prove consistency across the **artifact, environment, runtime policy, security chain, and HTTP infrastructure**.

### 1.1. Four Layers to Reconcile

~~~mermaid
flowchart LR
    A["Approved policy"] --> B["Git and declarative config"]
    B --> C["Spring Security application"]
    C --> D["Proxy, CDN, and TLS infra"]
    D --> E["Real browser/mobile client"]
    E --> F["Tests, metrics, security events"]
    F --> G["Drift detection / alerts"]
    G --> A
~~~

A "correct" configuration must be verified across all layers:

1. **Source-of-truth**: Rules in Git and reviewed policy specifications.
2. **Resolved runtime**: Which property wins, which profiles are active, and which filter chain handles the request.
3. **Wire behavior**: Whether headers/cookies at the **real user entry point** are correct.
4. **Security outcome**: Whether forged, unauthorized, or wrong-origin requests are actually rejected without side effects.

### 1.2. Distinguishing Functional Bugs from Protection Vulnerabilities

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| SPA POST returns 403 | Wrong CSRF token, missing role, or mismatched chain | Exception type, token flow, auth state, matcher |
| OPTIONS returns 401 | CORS preflight blocked by authentication | Send OPTIONS without Cookie, inspect CORS filter |
| Production login loop | Cookie SameSite/Secure/Domain or reverse proxy | Browser Network/Storage and forwarded scheme |
| Missing HSTS | Backend/proxy emits wrong headers at HTTPS edge | Check response from the public domain |
| Browser reports CSP violation | Policy blocks needed resources or code violates CSP | Report-only, console, and resource inventory |
| Pod A differs from Pod B on CORS | Config or version drift | Config checksum/deployment revision and test each pod |
| Upgrade runs but loses CSRF | Default/DSL changed or different SecurityFilterChain | Regression test for requests missing token |
| 403s spike after release | Misconfiguration, token lifecycle, or attack wave | Correlate release, route, error class; do not relax rules immediately |

Do not turn a functional bug into an excuse to disable protection across the whole application. Classify the root cause first, then adjust the **narrowest possible scope**.

## 2. Defining a Policy Baseline and Environment Matrix

A **baseline** is the set of security requirements applied across every environment serving the same type of authentication flow. Dev may use localhost origins, internal certificates, or mock data; however, **you should not disable CSRF, authorization, or cookie protection just because you are in development** if doing so prevents testing production behavior.

### 2.1. Example Matrix

| Control | Local development | CI/integration | Staging | Production |
| --- | --- | --- | --- | --- |
| CSRF on cookie-authenticated routes | Enabled, using test tokens | Enabled, with negative tests | Enabled like production | Enabled and monitored for errors |
| Bearer-only API | Separate policy, no cookie fallback | Test invalid JWT/scope | Verify real auth | JWT validation, scope, authz |
| Credentialed CORS | Exact localhost HTTPS origin | Designated test origin | Exact staging frontend | **Exact production frontend allowlist** |
| CSP for HTML | Report-only while integrating | Validate syntax/sources | Report-only or enforce matching prod | Enforce with approved sources, scrubbed reports |
| HSTS | Optional local HTTPS hostname | Test in HTTPS environment | Verify HTTPS edge | Enabled after confirming HTTPS and subdomain readiness |
| Session cookie | HttpOnly; HTTPS/Secure when local HTTPS exists | Test attributes | Secure + HttpOnly, appropriate SameSite | Secure + HttpOnly, standard SameSite and rotation |
| HTTP firewall | Keep strict defaults | Negative tests for malformed URLs | Combined with gateway/proxy | Do not relax rules without analysis |
| Sensitive logging | No real token dumps | Synthetic canary, redaction | Safe log sampling | Metadata allowlist, retention, and access control |
| Dependency | Version pinned via BOM | Lock/resolve & scan | Same artifact as production | Verified releases only |
| Rollback | Known-good build | Simulated tests | Canaries and drills | Runbook + owner + health gates |

**Staging must be sufficiently close to production in policy**, not just in UI and database. If staging skips WAF, TLS proxy, cookie domain, or CSRF, critical failures will only surface after release.

### 2.2. Invariants That Must Not Be Broken by Profiles

Choose **security invariants** that can be tested automatically:

- Any route that accepts **cookie authentication** and mutates state must have **CSRF enabled** unless specifically approved as an exception.
- Never use wildcard **Access-Control-Allow-Origin** with credentialed CORS.
- Production authentication cookies must have **Secure** and **HttpOnly**; SameSite must fit the browser architecture.
- HTML pages requiring CSP must clearly identify **which origin serves the HTML**; CSP configured on a different-origin API does not protect the SPA page itself.
- Never log session IDs, JWTs, access/refresh tokens, CSRF tokens, or sensitive request bodies.
- Admin and internal actuator routes must not become public simply by switching profiles.
- Runtime Spring Security dependencies must be consistent, without mixing major/minor modules outside the approved BOM.
- The application must fail to start if required production origins are missing or if configuration contains disallowed wildcards.

### 2.3. When Are Exceptions Allowed?

Some practical exceptions:

- **localhost HTTP** for limited testing: still test HTTPS in parallel; do not weaken production config for dev.
- **CSP Report-Only** during a new policy rollout: must have an expiry, owner, and criteria to switch to enforce.
- **CSRF exception** for a machine-to-machine webhook that **genuinely uses no cookies/browser credentials** and has its own authentication mechanism: apply only to the exact path/method, with tests and audit.
- **HSTS includeSubDomains** deferred if some legacy subdomains do not yet support HTTPS: schedule remediation, do not claim full domain protection is complete.

Every exception must record its **reason, scope, owner, expiration date, and verification method**. Never use the "temporary" label for configurations that remain indefinitely.

## 3. Practical Configuration: Git, Spring Boot Properties, Profiles, and Secret Managers

**Spring Boot externalized configuration** lets the same artifact run across multiple environments. However, profiles and property precedence change the effective value: an environment variable, command-line argument, or mounted config can override `application.yaml`.

### 3.1. Separating Configuration by Nature

| Category | Examples | Appropriate Storage |
| --- | --- | --- |
| Non-secret security policy | Allowed CORS origins, CSP directives, public HSTS max-age | Git + review + deploy config |
| Secrets | Confidential client OAuth client secret, signing keys, database passwords | Secret manager/KMS/vault with least privilege |
| Public identifiers | JWT issuer, JWK Set URL, API hostname | Environment-validated config |
| Gateway rules | TLS redirect, cache bypass, header normalization | Infra as Code under release control |
| Feature flags | CSP Report-Only rollout, audit verbosity | Flag with TTL, owner, and guardrails |
| Emergency overrides | Disabling a failing integration, controlled allowlist update | Change management process, audit, and auto-expiry |

**Do not store secrets in public Git, logs, or configs exposed via Actuator.** Environment variables can also leak via dumps, process inspection, or admin tools; highly sensitive data should use a secret manager with rotation and access control.

### 3.2. Precedence Principles

An application can receive configuration from many sources such as config files, environment variables, Java system properties, or CLI args. **Do not guess by only reading application.yaml.** You must verify the resolved effective value in the running environment through a controlled mechanism.

Example:

~~~text
Git application.yaml:      app.security.allowed-origins=[https://app.example.com]
Deployment environment:    APP_SECURITY_ALLOWED_ORIGINS=...
Command-line override:    --app.security.allowed-origins=...
Actual policy in runtime:  value with highest precedence according to Spring Boot
~~~

**Do not publicly expose the entire Spring Environment or /actuator/env** to debug precedence: those endpoints can reveal sensitive configuration or internal metadata. If Actuator is enabled, restrict network access, authentication, RBAC, and allow only the operational info actually needed.

### 3.3. Avoid Toggling Protection with a Single Global Boolean

A flag like **security.enabled=false** is a dangerous smell: it can disable authentication, CSRF, CORS validation, and headers all at once.

Instead:

- Keep **invariant policy** on routes that require protection.
- Separate the **authentication contract** properly if a route is genuinely Bearer-only or machine-to-machine.
- Configure per-environment only values **permitted to vary**: specific origins, host URLs, trusted proxies, CSP report endpoints.
- Allow exceptions only with security review; add negative tests to prove the rest remains protected.
- Fail fast when production config is empty or malformed; never fall back to "allow all".

## 4. A Secure-by-Default Multi-Environment application.yaml Template

The example below targets a **Spring Boot 3.x / Spring Security 6.x application using session cookies for browsers**. This is a **starter template**; replace hostnames and evaluate it against your actual architecture.

~~~yaml
# application.yaml -- reviewed baseline and profile overrides
spring:
  application:
    name: protection-service

server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax

app:
  security:
    allowed-origins:
      - "https://app.example.com"
    csp-policy: "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
---
spring:
  config:
    activate:
      on-profile: dev

app:
  security:
    allowed-origins:
      - "https://localhost:5173"
    csp-policy: "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
---
spring:
  config:
    activate:
      on-profile: staging

app:
  security:
    allowed-origins:
      - "https://app.staging.example.com"
---
spring:
  config:
    activate:
      on-profile: prod

app:
  security:
    allowed-origins:
      - "https://app.example.com"
~~~

**Key points to note:**

1. **The baseline does not disable CSRF**, leaves no CORS wildcards, and puts no secrets in YAML.
2. Dev uses **HTTPS localhost** to test Secure cookies and browser behavior close to production.
3. **Staging differs only in hostname**, not in CSRF policy.
4. Production safety cannot rely on profile name alone: the deployment pipeline must also verify origin allowlists, cookie attributes, chain matchers, and TLS readiness.
5. **server.servlet.session.cookie...** properties are for Servlet. WebFlux/WebSession has a different mechanism for configuring session cookies; do not copy Servlet properties and assume WebFlux is protected.
6. **CSP on the backend only affects responses served by the backend.** If SPA HTML is served from a separate domain/CDN, configure CSP on the **HTML origin** or the gateway serving that HTML.
7. HSTS is only sent when the HTTPS response actually applies; if a proxy terminates TLS, check headers on responses from the **public edge**, not just backend localhost.
8. When the same app has multiple CORS origins, review each trusted origin individually; never add a wildcard to quickly fix preflight errors.

### 4.1. Properties Are Inputs, Not the Complete Policy

YAML only supplies parameters. At runtime you still need to verify:

- Does the right **CorsConfigurationSource** use those allowed-origins?
- Does the CORS filter run **before authentication** for OPTIONS?
- Do browser routes have **CsrfFilter**, or are they matched earlier by another SecurityFilterChain?
- Is CSP actually attached to real HTML responses?
- Do Secure/SameSite appear in **Set-Cookie at the edge**?
- Does the gateway override Access-Control-Allow-Origin or Cache-Control?
- Does any SecurityFilterChain accidentally miss sensitive requests?

That is why real tests are required, not just YAML string checks.

## 5. Defining Typed and Fail-Fast Policy in Spring Boot

To reduce typos and empty configurations, bind allowed origins/CSP with **@ConfigurationProperties** instead of duplicating raw strings across multiple SecurityFilterChains.

### 5.1. Configuration Properties Record

~~~java
import java.net.URI;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security")
public record WebProtectionProperties(
        List<String> allowedOrigins,
        String cspPolicy) {

    public WebProtectionProperties {
        if (allowedOrigins == null || allowedOrigins.isEmpty()) {
            throw new IllegalArgumentException(
                "CORS allowedOrigins must not be empty");
        }
        for (String origin : allowedOrigins) {
            if (origin == null || origin.isBlank()
                    || "*".equals(origin)
                    || origin.contains("*")
                    || !isAbsoluteHttpOrigin(origin)) {
                throw new IllegalArgumentException(
                    "Invalid CORS allowed origin configuration");
            }
        }
        if (cspPolicy == null || cspPolicy.isBlank()) {
            throw new IllegalArgumentException(
                "CSP policy must not be blank");
        }
    }

    private static boolean isAbsoluteHttpOrigin(String value) {
        try {
            URI uri = URI.create(value);
            String scheme = uri.getScheme();
            return uri.getHost() != null
                && ("https".equalsIgnoreCase(scheme)
                    || "http".equalsIgnoreCase(scheme))
                && (uri.getRawPath() == null
                    || uri.getRawPath().isEmpty())
                && uri.getRawQuery() == null
                && uri.getRawFragment() == null
                && uri.getUserInfo() == null;
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }
}
~~~

This is **baseline validation**, not a substitute for comprehensive RFC-compliant parsing/validation: you should restrict permitted hostnames in production, normalize IPv6/punycode/ports, disallow HTTP outside localhost if policy requires, and reject null origins. What matters is that **when policy is empty/invalid, the application fails startup** instead of defaulting to allow-all.

In real systems, you can use **Jakarta Bean Validation** with **@Validated** and a custom validator checking exact origin allowlists.

### 5.2. Wiring Typed Policy into Servlet Configuration

The `WebProtectionProperties` bean can be registered via **@EnableConfigurationProperties(WebProtectionProperties.class)** on a configuration class. Then create the CORS source and SecurityFilterChain sharing one validated parameter source.

Avoid keeping three copies of the origin list in **application.yaml, @CrossOrigin, and a custom filter**: when one source changes without the others, CORS behavior becomes unpredictable. Pick one place as the single source of truth for browser-facing APIs.

## 6. Servlet: Wiring Policy into CORS, CSRF, Headers, and HTTP Firewall

The examples use **Spring Security 6.x, Spring Boot 3.x, Java 17+** for Servlet and browser authentication via session cookies. Actual minor-version APIs must be built and tested against the locked BOM.

### 6.1. CORS Source Using a Validated Allowlist

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableConfigurationProperties(WebProtectionProperties.class)
class ServletCorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource(
            WebProtectionProperties policy) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(policy.allowedOrigins());
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/logout", cors);
        return source;
    }
}
~~~

**Preflight OPTIONS requests do not carry session cookies like actual POST requests.** CORS must be integrated before authentication. An exact origin allowlist with credentials is mandatory; never use **Access-Control-Allow-Origin: \*** or reflect arbitrary Origins.

If the SPA calls login/logout cross-origin, the CORS source must cover the exact paths of those endpoints; registering only `/api/**` does not automatically protect/support `/login` or `/logout`. Do not layer `@CrossOrigin`, a custom `CorsFilter`, a Gateway, and Spring Security so that every tier sets a different Allow-Origin set without a single owner.

### 6.2. SecurityFilterChain with CSRF and Approved Headers

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHttpSecurityPolicy {

    @Bean
    SecurityFilterChain browserChain(
            HttpSecurity http,
            WebProtectionProperties policy) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(policy.cspPolicy()))
                .httpStrictTransportSecurity(hsts -> hsts
                    .includeSubDomains(true)
                    .maxAgeInSeconds(31536000))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
~~~

**This is illustrative code**, not the complete policy of a real system:

- **CSRF:** Kept for unsafe methods on cookie-authenticated browsers; never disable it across the whole chain to fix SPA POST 403 errors.
- **CORS:** Uses the validated source. With multiple SecurityFilterChains or multiple CorsConfigurationSources, bind the right source/chain and test OPTIONS.
- **CSP:** Headers on a JSON API **do not protect an SPA HTML page served from a different origin**. Deploy CSP on the origin that actually serves the HTML document.
- **HSTS:** Enable `includeSubDomains` only when every subdomain in scope is HTTPS-ready; verify responses at the public HTTPS edge.
- **Security headers:** Spring Security provides many default headers, but CSP is an application-chosen policy; do not assume a starter resolves every directive automatically.
- **Authorization:** `anyRequest().denyAll()` demonstrates fail-closed behavior. A real site must declare public/static/actuator paths and granular business permissions.
- **formLogin:** Supports form submission and redirects by default; an SPA using JSON login needs different authentication handlers and contract.
- **Token cache:** `GET /api/csrf` must use `Cache-Control: no-store` and proxy bypass, not rely solely on default headers.

### 6.3. Per-Session Token Endpoint Without Public Caching

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("CSRF filter not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                token.getHeaderName(), token.getToken()));
    }
}
~~~

In Spring Security 6.x, the request attribute may contain an **XOR-masked token**. An SPA reading the JSON token must send the exact value back in the right header and use a compatible handler. Do not mix masked JSON tokens with a handler that only accepts raw tokens from cookies without aligning the contract.

**GET permitAll does not grant authentication.** The session cookie requires HttpOnly/Secure/SameSite, and the browser sends it on GET/POST depending on credentials/cookie policy. Never log JSON CSRF tokens, and never place tokens in query strings or trace IDs.

### 6.4. StrictHttpFirewall, Path Matching, and Proxy Normalization

Spring Security Servlet uses an HTTP firewall to inspect anomalous requests. **Do not relax StrictHttpFirewall in production** just because one legacy route has encoded slashes, semicolons, or path normalization differing from the gateway.

When 400/403 occurs:

1. Verify the URL sent by the browser, the URL after gateway rewrite, and the URL received by Spring.
2. Compare canonicalization, encoded segments, and Servlet MVC matchers.
3. Assess the risk of path traversal or securityMatcher/authorization bypass.
4. Prefer fixing the path/encoding contract; if firewall customization is truly required, mandate a security review and negative tests.
5. Deploy the same policy across all instances; do not let pod A accept a URL that pod B blocks.

**StrictHttpFirewall is a Servlet component**; do not copy it into WebFlux as an equivalent API. On Reactive, evaluate the HTTP parser, route matching, and gateway normalization separately.

### 6.5. Servlet Cookie/Session Settings

~~~properties
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
~~~

SameSite=Lax suits many cases where the SPA and API are **cross-origin yet same-site** over HTTPS. If the two sides are cross-site, cookies may require SameSite=None; Secure, though they remain subject to third-party cookie restrictions.

Real environments must also account for login/logout session rotation, distributed session stores, TTL, cookie Domain/Path, HTTPS proxies, and specific browsers. Never set `HttpOnly=false` on a session cookie just so the frontend can read a CSRF token.

## 7. Reactive/WebFlux: Same Policy, Different API, Session, and HTTP Stack

WebFlux uses **ServerHttpSecurity**, **SecurityWebFilterChain**, **CsrfWebFilter**, **ServerWebExchange**, **WebSession**, and **Mono\<CsrfToken\>**. Do not copy `HttpServletRequest`/`StrictHttpFirewall` or `server.servlet.session.cookie` properties into a Reactive app and assume they take effect.

### 7.1. Reactive CorsConfigurationSource

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveWebCorsConfiguration {

    @Bean
    CorsConfigurationSource reactiveCorsSource(
            WebProtectionProperties policy) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(policy.allowedOrigins());
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/logout", cors);
        return source;
    }
}
~~~

**The reactive package matters**: do not import the MVC/Servlet `UrlBasedCorsConfigurationSource` class when configuring `ServerHttpSecurity`. The `WebProtectionProperties` record must be bound/enabled in the Reactive context, not only in the Servlet example.

### 7.2. Reactive SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Bean
SecurityWebFilterChain browserReactiveChain(
        ServerHttpSecurity http,
        WebProtectionProperties policy,
        CorsConfigurationSource reactiveCorsSource) {

    return http
        .cors(cors -> cors.configurationSource(reactiveCorsSource))
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(policy.cspPolicy()))
        )
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/assets/**").permitAll()
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

Like the Servlet example, this illustrates an application with WebSession/form login. WebFlux uses its own headers API to configure HSTS, and WebSession cookies must be verified according to the corresponding session manager/container.

**CSP still must be placed on the origin serving the real HTML.** If the frontend is deployed on a separate CDN domain, protections on the JSON API do not automatically apply to the frontend document.

### 7.3. Reactive CSRF Bootstrap

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF WebFilter not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

**Do not call `block()` in a Reactive controller** to create the token; the `Mono` is subscribed in the response pipeline. The JSON token may be masked depending on the active `ServerCsrfTokenRequestHandler`. Both GET and POST must maintain the appropriate WebSession/cookie.

### 7.4. Runtime and Monitoring Comparison

| Aspect | Servlet | WebFlux |
| --- | --- | --- |
| HTTP security chain | SecurityFilterChain | SecurityWebFilterChain |
| CSRF | CsrfFilter | CsrfWebFilter |
| CORS | Servlet CorsConfigurationSource | Reactive CorsConfigurationSource |
| Request context | HttpServletRequest | ServerWebExchange |
| Session | HttpSession | WebSession |
| CSRF deferred representation | DeferredCsrfToken/Supplier | Mono\<CsrfToken\> |
| Firewall | Servlet's StrictHttpFirewall | Reactive parser/matcher/gateway |
| HTTP testing | MockMvc | WebTestClient |

Even when the baseline policy is identical, you must **test each stack** in a real running environment. A WebFlux gateway and a Servlet service may have two different security boundaries; identify the **browser-facing** layer so CSRF is not placed in the wrong location.

## 8. Managing Spring Boot, Security, Framework, and Java Versions

A dependency upgrade can alter **protection behavior** even when the `SecurityFilterChain` code is unchanged. Version management is therefore part of the operational policy.

### 8.1. Dependency Matrix Requiring Approval

| Component | What to Check on Update |
| --- | --- |
| **Spring Boot** | BOM, starters, auto-configuration, Actuator, and default properties |
| **Spring Security** | CsrfFilter/CsrfWebFilter, token handler, SecurityFilterChain, headers, and matchers |
| **Spring Framework** | MVC/WebFlux route matching, CORS, proxy/forwarded headers |
| **JDK** | Toolchain, runtime baseline, TLS ciphers, certificate handling |
| **spring-security-test** | Version alignment with runtime and MockMvc/WebTestClient helpers |
| **Servlet container / Reactor Netty** | HTTP parser, TLS, cookies, redirects, and URL normalization |
| **Ingress/Gateway/CDN** | TLS termination, OPTIONS, header rewrites, caching |
| **Browser/frontend** | SameSite, credentials mode, CSP, HSTS, and SPA token bootstrap |
| **Security advisories** | CVEs, supported versions, and official upgrade guides |

Key transition milestones:

- **Spring Security 5.x → 6.x on Servlet**: Spring Boot 3 applications migrate from **javax.servlet** to **jakarta.servlet**; deferred CSRF tokens and default XOR masking in 6.x can break SPAs reading raw XSRF cookies.
- **Spring Security 6.x → 7.x**: new utilities/DSLs such as **CsrfConfigurer.spa() on Servlet starting in 7.0**; code calling this helper will not compile on 6.x. Reactive has its own API; do not copy Servlet DSL.
- **Changes between minor releases**: methods, deprecated APIs, request matchers, and default behaviors must be verified against the JavaDoc/upgrade notes of the exact version.
- **TLS/cookie infrastructure**: not necessarily tied directly to the Spring Security version; a container, proxy, or CDN change can also strip Secure/HttpOnly/SameSite or HSTS.

**Do not pair Spring Boot/Spring Security versions from memory.** Consult the BOM compatibility matrix and upgrade guide for the chosen version, inspect the dependency tree, and run regression tests on the final artifact.

### 8.2. Prefer the BOM; Do Not Pin Individual Spring Security Jars Separately

Maven example using the Spring Boot parent:

~~~xml
<!-- Version 3.x.y is just a placeholder: replace with an approved specific release. -->
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Here **3.x.y is not a resolvable Maven version**; it reminds you to lock a **specific version** through dependency governance. Gradle can use the Spring Boot plugin/BOM and dependency locking per project convention.

Example commands to inspect dependencies in a real project:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.security

./gradlew dependencyInsight --dependency spring-security-config --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
~~~

Inspect **runtimeClasspath**, not just source dependencies. A module transitively pulling an older Spring Security version into runtime can trigger **NoSuchMethodError**, **ClassNotFoundException**, or silently override a default protection.

### 8.3. Regression Tests Must Observe Behavior, Not Just Compilation

An upgrade can compile cleanly yet break:

- Which CORS source is selected when multiple beans or filter chains exist.
- Raw/XOR CSRF token handling and deferred loading after a GET bootstrap.
- SecurityFilterChain selection when paths sit behind gateway rewrites.
- Default security headers or custom header overrides.
- HSTS when TLS terminates at ingress.
- Session cookies when the container or framework version changes.
- HTTP firewall behavior with path encoding; proxy and Spring matchers drifting out of sync.
- Audit event names/metric labels changing, causing dashboards to go silent without throwing errors.

Therefore the release gate must include **unit + integration + browser/edge behavior**, not compilation alone.

### 8.4. Operational Version Metadata Management

Each release should carry a **secret-free manifest**:

~~~yaml
release:
  application: protection-service
  artifact-digest: "sha256:<artifact-hash>"
  config-revision: "git:<reviewed-commit>"
  dependency-sbom-revision: "sbom:<artifact-id>"
  security-policy-revision: "policy:<approved-version>"
  gateway-policy-revision: "infra:<approved-commit>"
~~~

The placeholders above are not real runtime values. During an incident, SREs need to know which **artifact + config + gateway policy** pods A and B are running in order to separate functional bugs from drift.

## 9. TLS Termination, Forwarded Headers, and Cookies at the Edge

When TLS terminates at a reverse proxy, the browser connects over HTTPS while the backend request may arrive over internal HTTP. This affects redirect URLs, Secure cookies, HSTS, and the scheme observed by the app.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant EDGE as HTTPS gateway/ingress
    participant APP as Spring Security
    B->>EDGE: HTTPS request with cookie
    EDGE->>APP: Internal HTTP + trusted forwarded metadata
    APP-->>EDGE: Response and security headers
    EDGE-->>B: HTTPS response after header normalization
    Note over B,EDGE: Verify cookie + HSTS + CSP + CORS at public edge
~~~

### 9.1. Trust Boundary with X-Forwarded-*

A Spring Boot Servlet configuration may use:

~~~properties
# Only when the application sits behind a controlled reverse proxy.
server.forward-headers-strategy=framework
~~~

The exact setting depends on your proxy/container and Boot version. **Do not trust unfiltered X-Forwarded-Host/Proto headers from internet clients**: attackers can spoof host/scheme if the gateway fails to strip/overwrite incoming headers.

Verification steps:

1. The gateway must define trusted proxies and **sanitize forwarded headers**.
2. Spring Boot only uses the strategy appropriate for the actual deployment path.
3. Redirect `Location` uses the exact HTTPS host and never generates an HTTP URL when the user connects over HTTPS.
4. Session cookies have proper **Secure/HttpOnly/SameSite** on `Set-Cookie` at the edge.
5. HSTS appears on **public HTTPS responses**; do not treat internal HTTP tests as sufficient proof.
6. CSP appears on the **HTML document origin**, not just the JSON API.
7. OPTIONS preflight includes proper CORS headers even on auth errors or through the gateway.

### 9.2. Comparing Checks Across Three Layers

| Check Location | Purpose |
| --- | --- |
| Directly on the Spring application | Verify filter chains, response headers written by the app, and no-store CSRF endpoint |
| Internal ingress/gateway | Verify rewrites, forwarded headers, TLS semantics, and CORS/cache overrides |
| Public HTTPS endpoint | Observe real browser behavior: cookies, CSP, HSTS, redirects, OPTIONS, caching |

If results differ, do not immediately patch Spring code. Compare **headers emitted by the app** against **headers returned to the client by the edge** before assigning ownership of the issue.

### 9.3. HSTS and CSP Require Careful Rollout

HSTS with a long `max-age` **can persist in browser caches after a server rollback**. `includeSubDomains` applies to every subdomain in scope, so inventory any legacy non-HTTPS apps before enabling it.

CSP Enforce can block scripts/styles, iframes, and `connect-src` and break the UI. Use **Content-Security-Policy-Report-Only** to observe real resource sources before rollout, then expand via canary. **The CSP report endpoint must scrub sensitive data** from URIs and payloads and never send cookies/tokens to telemetry.

Do not turn on a CSP just to "have the header": the policy must be grounded in actual resource origins and the goal of mitigating XSS/clickjacking.

## 10. Treating Policy Changes Like Protocol Migrations

Changing `allowed-origins`, cookie `SameSite`, the CSRF handler, or CSP can break older frontend/mobile/client builds even when JSON API responses have not changed.

### 10.1. Classifying Changes by Blast Radius

| Change | Risk | Appropriate Rollout |
| --- | --- | --- |
| Adding an origin to CORS | Allows a new origin to read credentialed responses | Verify ownership, negative-origin tests, and approval |
| Removing an old origin | Older frontend fails with CORS errors | Measure traffic, canary, and deprecation plan |
| CSP Report-Only → Enforce | Blocks scripts/styles/frames or SPA API calls | Observe reports, browser tests, canary |
| HSTS max-age/includeSubDomains | Impacts non-HTTPS subdomains, hard to roll back immediately | Domain inventory, gradual policy ramp |
| Cookie SameSite/Domain/Path | Affects SSO, sessions, iframes, multi-tab | Browser matrix, login/logout, phased rollout |
| CSRF repository/handler | Raw-XOR mismatch, stale tokens, and 403s after login | Test GET token + POST, compatibility plan |
| Changing HTTP firewall | Can open bypasses or block valid URLs | Security review, path-encoding tests |
| Spring Security major upgrade | API/default changes, Java/Boot compatibility | BOM + version matrix + regression |
| Enabling security TRACE | Secret logging risk and performance hit | Limited scope/TTL, redaction before capture |

### 10.2. Gated Deployment Workflow

~~~mermaid
flowchart LR
    A["Propose policy change"] --> B["Review, threat model, and owner"]
    B --> C["Build with BOM/version pin"]
    C --> D["CI security tests"]
    D --> E["Staging through real TLS/gateway"]
    E --> F["Canary subset"]
    F --> G{"SLO and security gates PASS?"}
    G -->|Yes| H["Broad rollout"]
    G -->|No| I["Rollback artifact + config"]
    H --> J["Monitor drift/incidents"]
    I --> B
~~~

Before starting a canary, define **rollback triggers**, for example: an abnormal spike in 403s on valid-token POSTs; CSP violations blocking core UI; rising login/logout errors; or CORS preflight failures on an approved origin.

**Do not use total 403 count spikes as a naive trigger**: blocked attacks can raise 403s while the system is defending properly. Combine **route, exception class, release correlation, and success rate of legitimate user flows**.

### 10.3. Rollback Is Not an Absolute Undo Button

A rollback should consider all of the following together:

- **Artifact digest** and code migrations.
- **Config revision** of profiles/properties/secret references.
- **Ingress/CDN/CSP/CORS policy revision**.
- **Session store**, token encoding, cookie domain, and CSRF token lifecycle.
- **HSTS browser cache** and CORS preflight cache retaining the old policy for a period.
- **Data/schema migrations** and business operations that do not automatically revert.
- **Mobile/browser client versions** outside backend simultaneous-update control.

For operational stability, a release record should bundle a verified **artifact + config + gateway policy** together. If a rollback is required, monitor whether users must re-authenticate or bootstrap fresh tokens, and never assume all existing sessions remain valid.

## 11. Mandatory Servlet Regression Tests with MockMvc

Never test only that an endpoint returns 200. A security test suite must prove **requests are rejected when preconditions fail**, while still letting valid requests through. The examples below assume **Spring Boot 3.x**, a test context wired with the SecurityFilterChain from section 6, and a **POST /api/orders** endpoint returning 2xx for an authorized user with valid data.

### 11.1. CSRF on Browser Cookie Routes Must Remain Active

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletBrowserSecurityRegressionTests {

    @Autowired MockMvc mvc;

    @Test
    void unsafeRequestWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfStillRequiresBusinessAuthorization() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Do not misinterpret the second test name**: the `csrf()` helper only lets the request pass the CSRF filter. The test receives 2xx only when the **real controller and business authorization** permit it. Add tests for low-privilege users lacking scopes and object-ownership tests to prove a CSRF token **does not grant authorization**.

Most importantly: the 403 test must assert **no order was created**. Status code alone does not guarantee data was untouched before rejection.

### 11.2. OPTIONS Preflight Must Not Require a Login Cookie

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;

@Test
void allowedCorsPreflightNeedsNoSessionCookie() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://app.example.com"))
        .andExpect(header().string(
            "Access-Control-Allow-Credentials",
            "true"));
}
~~~

This snippet is a **test method body** inside a class with a `MockMvc` field. Omitting the session cookie on preflight is intentional. Another test must try an **Origin outside the allowlist** and verify the backend does not allow JS from that origin to read credentialed responses. If a proxy/gateway handles OPTIONS before the app, test through the **public edge** as well, not only MockMvc.

### 11.3. Testing Security Headers and Token No-Store

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

@Test
void csrfEndpointHasNoStoreAndCsp() throws Exception {
    mvc.perform(get("/api/csrf").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL, containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")))
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=31536000")));
}
~~~

**Testing a GET JSON endpoint proves the header is written, not that CSP protects a cross-origin SPA HTML page.** The HSTS test `secure(true)` simulates an HTTPS request at the Servlet layer; public edge tests must verify the final header returned after TLS termination.

### 11.4. Fail-Fast Test for Typed Config

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void wildcardOriginCannotBeLoaded() {
    assertThrows(IllegalArgumentException.class, () ->
        new WebProtectionProperties(
            List.of("*"),
            "default-src 'self'; object-src 'none'"));
}
~~~

This is a regression test for **policy validation**, not a replacement for real browser tests. In production, also test resolved config to verify it **does not** accept `http://evil.example.test` or an unapproved origin, rather than only rejecting `"*"`.

### 11.5. Limitations of MockMvc

MockMvc does not fully simulate:

- SameSite, third-party cookie policies, and browser DevTools behavior.
- Actual TLS/ingress forwarding, CDN header overrides, and caching.
- Cookie migration across real login sessions when only using the `user()` helper.
- Older frontend builds sending a different raw/XOR CSRF token format.
- Gateway URL normalization, WAF, and browser CSP enforcement.
- Distributed session stores across multiple instances.

**App unit/integration tests must be paired with browser/edge tests.** Never treat a green MockMvc run as proof that all environments are safe.

## 12. WebFlux Regression Tests with WebTestClient

### 12.1. CSRF Remains Enabled for Unsafe Methods

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet: webTestClient is bound to SecurityWebFilterChain.
// java.util.Map and the POST /api/orders endpoint must exist.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

**`mockUser()`/`csrf()` are test helpers**; they do not verify real cookies/WebSession or JSON tokens. Add an integration test for **GET /api/csrf → retain WebSession cookie → POST missing/invalid/valid token → login/logout**, and verify state remains unchanged on rejected requests.

### 12.2. Reactive Preflight and No-Store

~~~java
import org.springframework.http.HttpHeaders;

// Test body snippet, with WebTestClient bound to an app that has a CORS source.
webTestClient.options().uri("/api/orders")
    .header(HttpHeaders.ORIGIN, "https://app.example.com")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.com");

webTestClient.get().uri("/api/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        HttpHeaders.CACHE_CONTROL, ".*no-store.*");
~~~

This test verifies CorsWebFilter/Spring Security integration and the bootstrap endpoint. For untrusted users, add a test ensuring origins outside the allowlist cannot read credentialed responses in the browser.

**Do not copy Servlet tests verbatim to Reactive.** Filter chains, session repositories, `Mono` attributes, and cookie behaviors differ; maintain regression tests for the exact stack deployed.

## 13. Testing Real Browsers, Gateways, and Client Versions

The following tests should run in a staging environment whose **hostnames, certificates, gateway/CDN, and cookie policies** match production closely:

| Scenario | Signals to Observe | Expected Outcome |
| --- | --- | --- |
| GET SPA HTML on frontend origin | CSP, content type, static assets | CSP takes effect and trusted resources work |
| GET /api/csrf | Cache-Control, session cookie | no-store, valid token for session |
| Browser POST without CSRF header | Status and database | Rejected, no side effects |
| Browser POST with wrong token | Exception class | Invalid token blocked |
| Browser POST with valid token and role | Business outcome | Succeeds |
| POST valid token, insufficient role | Authorization | Rejected |
| CORS preflight without cookie | OPTIONS + allow headers | Allowed before authentication |
| CORS untrusted origin | Browser console/Network | Blocked from reading credentialed response |
| Cookie Secure/HttpOnly/SameSite | Set-Cookie at HTTPS edge | Matches policy |
| Redirected HTTPS URL | Location/scheme | Never wrongly redirects to HTTP |
| Public HTTPS HSTS | Response header | max-age and scope match policy |
| CSP Report-Only/Enforce | Violations and UI flows | Legitimate features unblocked, external sources restricted |
| Anomalous path encoding | Gateway + Spring matcher | No role/security matcher bypass |
| Session timeout/login/logout | Cookie/token lifecycle | Fresh token after auth transition |
| Multiple instances/pods | Cookies and CSRF across pods | No unexpected state loss |
| CDN caching HTML/JSON tokens | Age/X-Cache and per-session body | No shared-cached tokens |
| Old SPA vs new API | Header/cookie/raw-XOR contract | Does not break supported clients |
| Blue/green framework versions | Test both release paths | No unintended protection difference |

### 13.1. Do Not Treat a Successful curl Call as Proof of Correct Browser Behavior

Curl and Postman generally do not enforce **CORS, SameSite, CSP, or HSTS** the way browsers do. An HTTP 200 response from curl does not prove SPA JavaScript can read the body, the browser saves the cookie, or CSP blocks untrusted scripts.

When a browser reports a CORS error, a **simple** request may still have been processed by the server before the response was blocked. Therefore, for attack/negative tests, inspect **database state** or audit events to prove no side effect occurred.

### 13.2. Testing Across Every Security Chain

If the same backend has two routes:

~~~text
/api/mobile/**  -> OAuth2 Resource Server Bearer-only (stateless)
/api/web/**     -> Cookie session + CSRF + CORS
~~~

do not test only one chain. You must prove:

- Mobile accepts only valid Bearer tokens and cannot authenticate using a browser `JSESSIONID`.
- Browser cookie routes cannot bypass CSRF by accidentally matching the mobile chain.
- Credentialed CORS policy does not open wildcards to untrusted origins.
- Authentication/authorization and business validation operate independently of CSRF.
- The gateway does not rewrite paths in a way that drops a route into the wrong chain.

A multi-chain design must have a **per-matcher test matrix**, especially when upgrading Spring Security or changing path parsers.

## 14. Detecting Configuration Drift Between Git, Pods, and the Edge

**Configuration drift** occurs when what the runtime actually serves differs from the approved policy revision. It can happen due to manual hotfixes, environment overrides, secret reloads, partial service rollouts, CDN rules differing across clusters, or an un-restarted pod.

### 14.1. Three Comparison Tiers

| Tier | Example Evidence | How to Verify |
| --- | --- | --- |
| **Desired** | Git policy commit, Helm/Kustomize revision, signed release manifest | Review and CI |
| **Resolved runtime** | Active profiles, sanitized configuration fingerprint, artifact digest, Spring module versions | Internal checks without exposing secrets |
| **Observed behavior** | CORS/HSTS/CSP/cookie headers, blocked requests, security metrics | Synthetic probes, browser/edge tests |

**Do not broadcast full Environment/Actuator configs on public endpoints** for comparison. If a fingerprint is needed, compute it only from **normalized non-secret policy fields**, store it in internal deployment metadata, and protect access. Do not hash secrets and publish the hash, as low-entropy values can still be guessed.

### 14.2. Real-World Drift Example

~~~text
Git approved:
    prod allowed origins = https://app.example.com
    CSRF enabled for /api/web/**
    CSP enforce = object-src 'none'

Pod A:
    app origin correct; CSP correct

Pod B:
    env override adds https://debug.example.com
    CSP config empty, startup did not fail

Gateway:
    Access-Control-Allow-Origin response reflects arbitrary Origin
~~~

If you only read Git, the system looks secure. If you only query Pod A, drift goes undetected. You must check **individual instances/canaries and the public edge**, especially during rollouts.

### 14.3. Implementing Drift Detection

1. Store an approved release manifest containing **artifact digest, config revision, and policy revision**.
2. On startup, validate required properties; fail startup if CSP is empty, origins are invalid, or credentialed wildcards appear.
3. In deployment, use immutable images and GitOps/Infrastructure as Code; restrict direct edits in production.
4. Probe **browser-facing routes** through the public edge and **sample individual pods** with synthetic requests that reveal no secrets.
5. Compare runtime versions and config fingerprints against the manifest; flag mismatched instances.
6. When drift is detected, investigate the owner, manual changes, precedence, and rollout timestamp.
7. Resynchronize configuration through a reviewed pipeline; never use an undocumented shell hotfix to "sync" temporarily.
8. After remediation, re-test CORS/CSRF/headers/cookies and monitor metrics.

### 14.4. Dynamic Configuration and Feature Flags

If using a central config server or dynamic flags, ensure:

- **Versioned, atomic updates** whenever possible: avoid half new, half old config inside the same pod.
- **Schema validation** and fail-closed behavior for invalid security values.
- **Rollout/rollback and owner audit** for every change.
- **TTL/expiry** for temporary exceptions such as CSP Report-Only or elevated log verbosity.
- **Race conditions across instances**: do not leave pod A on a new origin/token mode while pod B stays on the old mode outside a planned transition window.

Do not treat a remote config flag as exempt from code review. CSP/CORS/CSRF changes can alter security posture immediately.

## 15. Monitoring Security Posture and Designing Meaningful Alerts

Security operations are not just "are there 403s or not". You must distinguish **blocked attack requests** from **legitimate requests failing after a rollout**.

### 15.1. Signals Worth Collecting

| Group | Example Signals | Interpretation |
| --- | --- | --- |
| **CSRF** | Count of unsafe requests blocked for missing/invalid token by route | Could be a frontend bug, session mismatch, or an attack wave |
| **CORS** | Preflight failure rate for approved origins | Possible rollout/gateway issue; unknown origins being blocked is expected |
| **Authentication** | 401s, login failures, expired tokens | Possible login loop, cookie TTL issue, or attack |
| **Authorization** | 403s due to role/scope/ownership | Must not be conflated with CSRF 403s |
| **Security headers** | Synthetic checks for CSP/HSTS/X-Content-Type-Options | Detects dropped headers at the public edge |
| **Session** | Session creation/expiry, login/logout success, invalid session cookies | Detects cookie/cluster/session store faults |
| **CSP** | Violation reports by directive/route | Detects new script sources, XSS indicators, or false positives |
| **HTTP firewall** | `RequestRejectedException` or blocked anomalous requests | Distinguish scanner traffic from valid URLs being rejected |
| **Config drift** | Pod/release revision mismatch vs expected, startup validation failures | Closely tied to policy changes |
| **Client UX** | Login success rate, form submit/checkout success rate | Validates that security is not breaking legitimate flows |
| **Secrets hygiene** | Whether a synthetic canary appears in logs/APM | Fails if secret canary leaks outside allowed boundaries |

**No single metric name automatically applies across every Spring Security version.** The metrics below are **semantic suggestions** for operations teams to instrument or map from Micrometer/Actuator/observations supported by their actual stack.

### 15.2. Safe Counters and Labels

~~~text
security_csrf_denied_total{
  environment="prod",
  route="/api/orders",
  reason="invalid",
  release="r42"
}

security_cors_preflight_total{
  environment="prod",
  route="/api/orders",
  decision="denied",
  origin_class="untrusted"
}

security_header_probe_success{
  environment="prod",
  host_group="public-web",
  policy="csp",
  release="r42"
}

security_config_revision_match{
  environment="prod",
  workload="protection-service",
  expected_revision="policy-r42"
}
~~~

These are **application-defined label/metric examples**, not built-in Spring Security metric names.

Prefer **low-cardinality labels**:

- Route **template**, not raw URLs containing orderId/session tokens.
- HTTP method, error class/category, stable filter chain label.
- Finite-cardinality environment, release revision, and workload name.
- **Categorized** origin (`trusted`/`untrusted`) rather than recording every arbitrary internet Origin as a label.

**Never use CSRF tokens, JWTs, JSESSIONID, arbitrary userIds, raw IPs, unbounded full Origins, request bodies, or query strings as metric labels.** That leaks secrets and causes cardinality explosions.

### 15.3. Useful Dashboard Layout

An HTTP protection operations dashboard should answer:

1. **Which release is running?** Artifact digest, config revision, gateway revision per workload.
2. **Where is CSRF rejecting requests?** Route and missing/invalid reason, without showing token values.
3. **Are legitimate users impacted?** Completion rates for login, refresh, checkout, or form submissions.
4. **Is CORS blocking approved origins?** Synthetic preflight results from valid origins after each rollout.
5. **Is CSP breaking functionality?** Violation reports and browser error rates alongside releases.
6. **Do HSTS/CSP/cookies reach the edge?** Probe results from public HTTPS endpoints.
7. **Do all pods share the same policy?** Config revision match, failed-startup validations, version mismatches.
8. **Are there signs of data leakage?** Staging redaction test and canary results, without storing raw production canaries.

### 15.4. Alert on Baseline and Behavior, Not a Single Static Threshold

Suggested alerts:

- **Critical:** A synthetic test confirms a browser route mutates data without CSRF; block rollout/respond immediately.
- **Critical:** A public HTTPS endpoint loses HSTS after a release requiring HSTS, or session cookies lose Secure/HttpOnly.
- **High:** Credentialed CORS returns a wildcard or allows an unknown Origin to read session responses.
- **High:** A pod reports a config revision mismatching the production manifest.
- **High:** Valid POST requests failing with CSRF invalid spike suddenly right after a Spring Security upgrade.
- **Medium:** Preflight for a trusted origin fails; CSP report-only shows unreviewed new script sources.
- **Investigate:** `RequestRejectedException` spikes, but only from scanners while legitimate flows remain unchanged.

**Specific thresholds** must reflect system baselines, traffic seasonality, and SLOs. A burst of 403s from blocked attacks can mean defenses are working; do not automatically loosen CSRF/CORS simply because 403 rates rise.

## 16. Logging and Incident Runbooks

### 16.1. Diagnostic Metadata Without Leaking Secrets

A safe audit record:

~~~text
timestamp=... environment=prod release=r42
correlationId=req-5bd2 method=POST route=/api/orders
status=403 errorCategory=CSRF_INVALID chain=browser
~~~

Do not log:

~~~text
Cookie: JSESSIONID=...
Authorization: Bearer eyJ...
X-XSRF-TOKEN: ...
csrfExpected=...
csrfProvided=...
requestBody={"_csrf":"..."}
~~~

Especially when enabling DEBUG/TRACE for `org.springframework.security`, know what the logger or HTTP middleware in your exact version actually captures. Prefer a **logging allowlist** for route template, status, exception class, and correlation ID; never dump full requests/responses.

Limit log retention, restrict access, redact before APM upload, and disable body sampling on sensitive endpoints. **`Cache-Control: no-store` does not protect APM or logs.**

### 16.2. Runbook A — CSRF 403 Spike After Release

1. Identify when and with which release/config revision the increase began.
2. Break down by route, method, **MissingCsrfTokenException/InvalidCsrfTokenException**, and separate authz 403s.
3. Check whether `GET /api/csrf` still issues a token with `no-store` and whether the session cookie is valid.
4. Check whether the frontend sends the **headerName/raw/XOR format** expected by the active version's `CsrfTokenRequestHandler`.
5. Verify that after login/logout old tokens are reset and the SPA bootstraps a new token.
6. Check whether the gateway altered cookies, CORS, or path matchers.
7. Run a negative test: POST without a token must be blocked. Never "fix" it with `csrf.disable()`.
8. If the canary fails, roll back compatible code + config; monitor affected user sessions.

### 16.3. Runbook B — Browser Suddenly Reports CORS Errors

1. Check whether the actual request involves an **OPTIONS preflight**; OPTIONS normally carries no session cookie.
2. Inspect `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and `Allow-Credentials`.
3. Compare the frontend's `Origin` against the **approved allowlist**; never accept a wildcard to fix errors.
4. Check security filter ordering and whether ingress returns 401/redirects before CORS.
5. Check whether a proxy cache or CDN is mixing CORS responses across Origins.
6. Correlate new frontend/origin deployments with the API policy revision.
7. Verify 401/403 responses also carry appropriate CORS headers so the frontend understands errors without leaking data.
8. Keep CSRF and authorization independent, as CORS does not replace server-side protection.

### 16.4. Runbook C — HSTS/CSP Dropped After Proxy Change

1. Use a public HTTPS endpoint to check headers on the **HTML origin**, not only internal backend HTTP.
2. Check headers emitted by the app and whether ingress/CDN overrides them.
3. Verify forwarded proto/host headers are sanitized and trusted properly from the proxy.
4. For HSTS, evaluate `includeSubDomains` and current `max-age` before rolling back.
5. For CSP, inspect Report-Only/Enforce and blocked script sources; never open `script-src *`.
6. Run browser smoke tests and synthetic probes; compare canary against the previous release.
7. Add regression checks for edge header loss and document the root cause.

### 16.5. Runbook D — Configuration Drift Between Pods

1. Confirm actual drift: artifact digest, active profile, config revision, runtime dependencies.
2. Check for env/CLI overrides or manual modifications.
3. If drift widens permissions, isolate the instance/roll back per runbook and drain traffic from that instance.
4. Redeploy the approved immutable artifact/config through the pipeline.
5. Re-run CORS, CSRF, cookie, header, and negative-path tests.
6. Investigate why CI/GitOps/synthetic probes missed it early; add guardrails.

### 16.6. Runbook E — Token or Session ID Appears in Logs

1. Identify the secret type and which systems ingested the data; **do not paste raw values into tickets**.
2. Stop the logging/collection source and restrict access to logs/APM.
3. As appropriate, rotate/invalidate affected tokens/sessions or credentials.
4. If the CDN cached a sensitive body, fix bypass rules and purge/invalidate the cache.
5. Coordinate with security and system owners on retention, data deletion, and required notifications.
6. Verify staging redaction with a **synthetic canary** and add pipeline tests.
7. Never treat "a CSRF token isn't a password" as an excuse to ignore an incident that may also leak cookies/JWTs.

## 17. Hands-On Exercises

**Exercise A — Environment Matrix:** Write a baseline policy for dev, CI, staging, and production covering CSRF, CORS, HSTS, CSP, firewall, session cookies, logging, and version pinning. Specify invariants that cannot be disabled and exceptions with expiries.

**Exercise B — Fail-Fast Properties:** Use `WebProtectionProperties` from section 5 and run with a CORS wildcard or empty CSP. Verify the application **fails startup** rather than allowing all origins.

**Exercise C — Profiles and Precedence:** Set different allowed origins in `application.yaml`, an env var, and a command-line override in a test environment. Determine the effective value per Spring Boot precedence, then add a production gate rejecting debug origins.

**Exercise D — Servlet HTTP Headers:** Implement `SecurityFilterChain`, `no-store` GET token, CSP, and HSTS. Use MockMvc and an HTTPS browser to verify; prove CSP on a JSON API does not protect a different-origin HTML frontend.

**Exercise E — WebFlux Parity:** Create an equivalent `SecurityWebFilterChain` and `WebTestClient` tests for CSRF, OPTIONS, and `no-store`. Compare `WebSession` with `HttpSession` and explain why Servlet config does not apply to Reactive.

**Exercise F — CORS Hotfix Review:** A pull request switches an exact CORS allowlist to a wildcard because the frontend failed. State the security impact, fix the exact origin, run a negative-origin preflight, and verify cookies/CSRF.

**Exercise G — 5.8/6.x/7.x Upgrade:** Build a version matrix for your project. Identify Javax/Jakarta, raw/XOR/deferred tokens, Servlet's `spa()` convenience API, and test dependency compatibility; write regression tests that do not rely on defaults that may change.

**Exercise H — Firewall Normalization:** Send test URLs with encoded slashes, semicolons, and anomalous paths through ingress and then directly to the Servlet app in a test environment. Verify no `securityMatcher`/role bypass exists.

**Exercise I — Canary Rollout:** Set up gates for login, checkout, CSP violations, successful preflight, and CSRF negative tests. Pick rollback triggers, monitor session/cookie migration, and store the artifact+config manifest.

**Exercise J — Drift Drill:** Intentionally give a staging pod an origin override differing from baseline (within a test scope). Detect it using config revision and public edge probes; roll back via the pipeline, not a permanent manual edit.

**Exercise K — Sensitive Telemetry:** Inject a synthetic token in staging and verify no token/cookie appears in APM, logs, session replay, or metric labels. Keep correlation ID and `errorCategory` sufficient for diagnostics.

**Exercise L — Incident Tabletop:** Simulate a release that drops HSTS at the public edge while simultaneously increasing CSRF errors due to a raw/XOR handler mismatch. Present triage order, owners, canary halt, rollback, and postmortem.

## 18. Pre-Release Checklist and Core Principles

### 18.1. Release Readiness Checklist

| Category | PASS Criteria |
| --- | --- |
| **Source of truth** | Policy revision reviewed; exceptions have owner, scope, and expiry |
| **Profiles** | Dev/staging/prod resolved configs validated; no wildcard credentialed CORS |
| **Secrets** | Keys/passwords/credentials in secret manager, not in Git/public Actuator |
| **CSRF** | Browser cookie-auth unsafe requests require tokens; not leaked via cache/logs |
| **Authorization** | Requests with wrong role/scope denied; every chain/matcher has negative tests |
| **CORS** | OPTIONS needs no session cookie; exact origin allowlist; proper error responses |
| **CSP** | Enforced on HTML origin; browser flows pass; Report-Only → Enforce planned |
| **HSTS/TLS** | Public HTTPS edge returns HSTS per readiness; forwarded headers sanitized |
| **Session** | Secure/HttpOnly/SameSite, rotation, timeout, multi-tab, and cluster behavior tested |
| **HTTP firewall** | Parsing/URL normalization not unreasonably relaxed; no matcher bypasses |
| **Dependencies** | BOM, Spring Security modules, Java, and runtime versions consistent |
| **Tests** | MockMvc/WebTestClient, browser, and edge regressions pass |
| **Observability** | Low-cardinality metrics, token-free audit logs, dashboards distinguish errors from attacks |
| **Drift** | Artifact/config/gateway revisions aligned; startup validation and probes active |
| **Rollout** | Canary gates, owners, escalation, and rollback manifest defined |
| **Post-deploy** | Synthetic probes + user-flow smoke tests + negative security tests pass |

### 18.2. Twelve Principles to Remember

1. **Manage protection configuration as versioned, owned code**, not as a bag of runtime hotfix tricks.
2. **Dev/staging/prod baselines must preserve security invariants**; only hostnames/origins, certificates, and approved values should vary by environment.
3. **Never use a global `security.enabled=false` boolean** or disable CSRF globally to quick-fix one endpoint.
4. **Spring Boot profiles and precedence can override YAML**, so always test resolved runtime config.
5. **CORS, CSP, HSTS, and cookies must be verified at the public edge**, not only in `SecurityFilterChain` code.
6. **Servlet and WebFlux have different APIs/filters/sessions**; test parity on the actual target stack.
7. **BOM/version pinning and the runtime dependency tree are part of security posture**; upgrades can change default protections.
8. **CSRF token/raw-XOR, session rotation, CORS preflight, and matcher semantics require regression tests** when upgrading the framework.
9. **CSP Report-Only and HSTS have distinct rollout/rollback characteristics**; do not treat them like instant config flags.
10. **Metrics must use only non-sensitive low-cardinality labels**; never log CSRF tokens, JWTs, session IDs, or full request bodies.
11. **Drift detection must compare desired, resolved, and observed behavior** across pods and gateways, not just read Git.
12. **Rollbacks must pair known-good artifact, config, and gateway policy**, backed by synthetic probes and user-flow metrics.

**Conclusion:** Good Spring Security configuration does not end with turning on a few filters. It must exist as an **explainable, versioned, tested, monitored, and recoverable policy** across every environment. Keeping CSRF/CORS/security headers/CSP/HSTS/firewall/session protections consistent, controlling dependencies, and verifying behavior at the browser/edge lets development teams ship fast without accidentally opening vulnerabilities when switching profiles or upgrading versions.

## Official References and Supplementary Practices

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Security 6.5 — Servlet CSRF and SPA](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Reactive Security Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Security 7.0 — CsrfConfigurer JavaDoc](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html)
- [Spring — Security Advisories](https://spring.io/security)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
