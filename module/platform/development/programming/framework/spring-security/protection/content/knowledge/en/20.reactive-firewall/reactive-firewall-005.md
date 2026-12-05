# Customizing the Firewall Bean in WebFlux Configuration

## 1. Scenario: Why Change the Default Firewall?

A Spring WebFlux application serves public APIs and private data:

- `GET /public/ping`: system health probe;
- `GET /api/profile`: requires authentication;
- `POST /api/documents`: creates a document;
- `OPTIONS /api/documents`: CORS preflight from a cross-origin frontend;
- `/admin/**`: administrators only.

Spring Security can reject requests carrying abnormal paths or HTTP methods **before they are used to select a security chain**. However, deployment environments sometimes have specific requirements: restricting permitted HTTP methods, handling URLs using matrix variables, validating hostnames behind a reverse proxy, applying custom criteria to headers or query parameters, and deciding the status returned when a request is rejected by the firewall.

With **Spring Security Reactive 6.4+**, the appropriate API is `ServerWebExchangeFirewall` and its default implementation `StrictServerWebExchangeFirewall`. The standard way to customize it is to **declare a firewall Bean** for the Spring Security infrastructure to use inside `WebFilterChainProxy`; there is no need to write a new WebFilter to replace the entire security chain.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module teaches how to implement HTTP and browser defenses with Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection — across both **Servlet** and **Reactive**. This lesson focuses on **customizing the firewall Bean in WebFlux configuration** with sound security reasoning, correct APIs, application compatibility, thorough testing, and without accidentally disabling default checks.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why `StrictServerWebExchangeFirewall` is attached at `WebFilterChainProxy`, distinct from `SecurityWebFilterChain` and `ServerHttpSecurity`.
2. Write a `StrictServerWebExchangeFirewall` Bean and verify the application uses **that exact configured instance**.
3. Restrict HTTP methods safely while keeping `OPTIONS` when the application requires CORS preflight.
4. Evaluate whether to relax `setAllowSemicolon(true)`, host allowlists, or encoded-path rules.
5. Use header/parameter predicates without disabling default checks.
6. Customize `ServerExchangeRejectedHandler` and distinguish firewall errors from authentication, authorization, CSRF, or router errors.
7. Test directly with `StepVerifier`, integrate with `WebTestClient`, and verify the real path through an HTTP server/proxy.
8. Recognize limitations: a firewall Bean does not replace tenant/record authorization, the HTTP parser, rate limiting, or a WAF.

## 2. Version Scope: Do Not Copy APIs by Name While Ignoring Dependencies

The official Javadoc specifies **`Since: 6.4`** for `StrictServerWebExchangeFirewall` and `ServerWebExchangeFirewall`; `WebFilterChainProxy.setFirewall(ServerWebExchangeFirewall)` is also marked since 6.4. `WebFilterChainProxy` existed earlier, yet that does not mean older versions have this Reactive firewall API.

| Spring Security Branch | How to Apply |
| --- | --- |
| 5.x | Do not assume `StrictServerWebExchangeFirewall` exists; check the project's actual API |
| 6.0–6.3 | Do not treat examples in this lesson as guaranteed-present APIs |
| 6.4 | Starting milestone of the Reactive firewall API discussed here; verify patch version |
| 6.5.x | Has Reactive firewall documentation and Javadoc matching the 6.x examples |
| 7.x | Continues providing related APIs, but verify compatibility and signatures for the exact branch |

**Do not directly infer the Spring Security version from the Spring Boot version.** Boot manages dependencies via a BOM; overrides can alter the versions of `spring-security-web` and `spring-security-config`. If imports fail to compile or a Bean has no effect, check the resolved dependencies before modifying code.

### 2.1. A Difference Between Reference Examples and Javadoc Signatures

The Reactive firewall guide shows an example calling `setAllowedHttpMethods` with strings `"GET"`, `"POST"`. In Spring Security 6.5.x/7.x Javadoc, the published signature is:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

With this signature, pass `org.springframework.http.HttpMethod` objects:

```java
firewall.setAllowedHttpMethods(
    List.of(HttpMethod.GET, HttpMethod.HEAD, HttpMethod.POST));
```

Do not take a guide snippet from a different version to override the signature of your running dependency. This is also why examples in this lesson explicitly assume **Spring Security 6.4+, especially the 6.5.x/7.x branches**.

## 3. Where Is the Firewall Bean Used?

Spring Security Reactive uses `WebFilterChainProxy` to coordinate multiple `SecurityWebFilterChain` instances. In versions supporting the firewall API, the proxy uses `ServerWebExchangeFirewall` to inspect exchanges before finding a matching chain.

```mermaid
flowchart TD
    A["HTTP client"] --> B["CDN / Reverse proxy / HTTP server"]
    B --> C["WebFilterChainProxy"]
    C --> D{"ServerWebExchangeFirewall"}
    D -- "Reject" --> E["ServerExchangeRejectedHandler"]
    E --> F["Response: default 400"]
    D -- "Accept" --> G["Firewalled ServerWebExchange"]
    G --> H["Select first matching SecurityWebFilterChain"]
    H --> I{"Chain matched?"}
    I -- "Yes" --> J["Run security WebFilters"]
    J --> K["WebFlux handler"]
    I -- "No" --> L["Delegate to original WebFilterChain"]
    L --> K
```

### 3.1. Distinct API Names and Responsibilities

| Component | Role | What It Does Not Do |
| --- | --- | --- |
| `ServerWebExchangeFirewall` | Contract for inspecting and optionally wrapping `ServerWebExchange` | Does not decide user permissions per record |
| `StrictServerWebExchangeFirewall` | Strict implementation, rejecting suspicious requests by default | Is not a WAF handling all attack classes |
| `WebFilterChainProxy` | Applies firewall then selects a security chain | Does not automatically deny valid URLs if no chain matches |
| `SecurityWebFilterChain` | Set of WebFilters running for matching requests | Does not determine global firewall policy |
| `ServerHttpSecurity` | DSL configuring authentication/authorization/CSRF/CORS/security headers | Is not the API to toggle every strict firewall setter |
| `ServerExchangeRejectedHandler` | Handles requests rejected by the firewall | Does not replace handlers for all `401`/`403` responses |
| Method security/service | Enforces permissions on operations, users, tenants, and records | Does not fix ambiguous raw URLs/parsers |

**A firewall Bean takes effect at the proxy level**, not configured **per security chain** by default. When multiple chains exist for API, admin, and website, the same `WebFilterChainProxy` inspects requests before chain selection. Do not design firewall Beans expecting "this route uses firewall A, that route uses firewall B" without building custom proxy infrastructure and fully evaluating risks.

### 3.2. What If No Chain Matches?

The firewall may accept a completely valid URL, yet when **no security chain matches**, `WebFilterChainProxy` may delegate to the original chain without executing security filters from the intended chains. Therefore, you must:

- Cover every sensitive URL with an appropriate security chain.
- Order chains from most specific to most general.
- Use a **catch-all chain** with `anyExchange().denyAll()` when policy requires default-deny.
- Enforce authorization in services/methods, especially for owner/tenant-scoped data.

**The firewall does not replace default-deny authorization.**

## 4. Standard WebFlux Configuration: Keep the Default Firewall Unless Changes Are Needed

Example security chain for a demo API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().denyAll())
            .build();
    }
}
```

With a standard setup and compatible version, Spring Security uses the strict firewall by default. It is **not required** to declare a `StrictServerWebExchangeFirewall` Bean solely to obtain default behavior.

This example focuses on route authorization. A real application must declare an authentication mechanism (bearer token, HTTP Basic, form login, session, etc.), CORS, CSRF, logout, content headers, and method security according to its security model. `authenticated()` on `/api/**` does not verify that the caller owns a document with a given ID.

### 4.1. When Is a Custom Bean Truly Needed?

Consider one only when there is a testable requirement:

- Restrict the whole system to a smaller set of HTTP methods than the default.
- Require legitimate matrix variables/semicolons under an evaluated URL design.
- Validate hostnames according to a controlled topology.
- Enforce a shared contract on header values or query parameter values.
- Grant an extremely narrow exception for a legacy client that cannot be fixed immediately.
- Return a rejection status other than the default 400 per API contract.

Do not create a custom Bean merely to mask widespread 400 statuses whose source has not been diagnosed, as the error may lie in the proxy/HTTP server or URI design.

## 5. How to Declare a StrictServerWebExchangeFirewall Bean

Declare a Bean inside a `@Configuration` scanned by Spring Security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        return new StrictServerWebExchangeFirewall();
    }
}
```

The Bean above repeats default behavior and is usually unnecessary, yet it illustrates the **official extension point**: the Spring Security Reactive reference recommends customizing the firewall by exposing it as a Bean.

Points to remember:

1. The Bean must reside in the **ApplicationContext** managing Spring Security WebFlux.
2. The application must genuinely run WebFlux Security with `WebFilterChainProxy`, rather than accidentally switching to the Servlet stack.
3. Never declare multiple firewall Beans simultaneously expecting the framework to merge them automatically.
4. When using dedicated test configurations, verify the test context picks up **the intended Bean**.
5. Customizing the Bean does not alter `authorizeExchange(...)` rules.
6. If the application manually instantiates `WebFilterChainProxy` instead of using auto-configuration, you must ensure the proxy is configured with the right firewall; avoid building the proxy manually when unnecessary.

### 5.1. No Need to Replace WebFilterChainProxy Manually

A common anti-pattern is copying `WebFilter` instances from security chains, manually instantiating `WebFilterChainProxy`, and registering it again as a new WebFilter just to tweak a firewall setter. Doing so can cause:

- Security filters running twice or missing filters.
- Incorrect ordering of `SecurityWebFilterChain` instances.
- Bypassed CSRF/CORS/authentication configurations.
- Default rejection handler no longer behaving as expected.
- Certain URLs accidentally matching no chain and going unprotected.

For standard needs, **expose a strict firewall Bean** or **a rejection handler Bean**, letting Spring Security infrastructure perform the wiring.

## 6. Complete Example: Restricting HTTP Methods via a Bean

By default, the strict firewall permits:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

If an application uses only **GET, HEAD, POST, OPTIONS**, it can restrict methods as follows:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class RestrictedMethodFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS
        ));

        return firewall;
    }
}
```

Expected outcome table **when requests actually reach the firewall**:

| Request | Strict Default | Custom Bean Above | Reason |
| --- | --- | --- | --- |
| `GET /public/ping` | Allowed by method | Allowed by method | Used for reading |
| `HEAD /public/ping` | Allowed | Allowed | Retrieves metadata |
| `OPTIONS /api/documents` | Allowed | Allowed | CORS preflight |
| `POST /api/documents` | Allowed | Allowed | Creates data |
| `PUT /api/documents/1` | Allowed by method | **Rejected** | Not in custom allowlist |
| `PATCH /api/documents/1` | Allowed by method | **Rejected** | Not in custom allowlist |
| `DELETE /api/documents/1` | Allowed by method | **Rejected** | Not in custom allowlist |
| `TRACE /public/ping` | **Rejected** | **Rejected** | Not in defaults |

**Important:** "Allowed by method" means only that the request passes the firewall's method check; it may still be blocked by path/header checks, authentication, authorization, CSRF, CORS, or a handler not supporting that method.

### 6.1. Impact on CORS Preflight

A cross-origin frontend may send:

```http
OPTIONS /api/documents HTTP/1.1
Origin: https://frontend.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

If a custom Bean omits `OPTIONS`, the request can be rejected by the firewall **before the CORS mechanism is processed**. Conversely, adding `OPTIONS` to the allowlist **does not automatically allow every origin**; you still need to configure allowed origins, methods, headers, and credentials in CORS.

Do not disable `CSRF` merely to get CORS preflight running. With cookie/session-based logins, a `POST` accepted by the firewall may still require a CSRF token per application policy. CORS and CSRF address two distinct risk categories.

### 6.2. Do Not Disable HTTP Method Validation

Do not "fix errors" with:

```java
// NOT recommended for production:
firewall.setUnsafeAllowAnyHttpMethod(true);
```

Javadoc warns that this skips HTTP method validation and can widen the attack surface for HTTP Verb Tampering/Cross-Site Tracing. If a method outside the allowlist is needed, evaluate that method, update the allowlist, and add tests rather than enabling all methods.

## 7. Customizing Semicolons and Matrix Variables

By default, the strict firewall rejects semicolons in URLs due to path-matching ambiguity risks. Some applications have legacy routes or matrix variables:

```text
GET /catalog;color=red/products;year=2026
```

If there is a genuine requirement and the API cannot be changed, you can use:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class MatrixVariableFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        firewall.setAllowSemicolon(true);

        return firewall;
    }
}
```

**This is an alternative to the Bean example in section 6**; do not register both in the same context. If both method restriction and semicolon allowance are needed, invoke both setters **on a single instance**.

### 7.1. Why Relaxing Semicolons Must Be Tested Per Route

A path containing semicolons may be handled differently across:

- CDN and reverse proxy;
- HTTP server / WebFlux parser;
- `StrictServerWebExchangeFirewall`;
- `SecurityWebFilterChain.matches(exchange)`;
- `authorizeExchange(...).pathMatchers(...)`;
- WebFlux annotated/functional handlers.

Suppose `/admin/**` requires ADMIN. After allowing semicolons, you must verify that `/admin;mode=public/users` and similar variants are never interpreted by routes/matchers as public URLs. Spring Security documentation mentions stripping path parameters for matching, yet the strict default **rejects `;`**; do not interpret that normalization description as permitting suspicious requests.

### 7.2. Is There a Simpler Solution?

Usually yes: convert matrix variables into validated query parameters, or use opaque IDs in the path. **Do not place session IDs in the URL**; URLs can leak via browser history, logs, copy-paste, and referrers. Critical data decisions must rely on authentication and service-level authorization, not client-supplied path fragments.

## 8. Customizing the Hostname Allowlist

Javadoc provides `setAllowedHostnames(Predicate<String>)`. By default, no separate hostname allowlist is enforced; if a deployment is served only via specific hosts, you can configure:

```java
import java.util.Locale;
import java.util.Set;

Set<String> allowedHosts =
    Set.of("api.example.com", "internal-api.example.com");

firewall.setAllowedHostnames(host ->
    host != null
    && allowedHosts.contains(host.toLowerCase(Locale.ROOT)));
```

This is a **snippet inside a Bean configuration method**, using an already instantiated `firewall`; do not create a second Bean.

### 8.1. Caution with Reverse Proxies and Forwarded Headers

A WebFlux application behind a gateway may receive a `Host` header different from the public hostname depending on configuration. `Forwarded` or `X-Forwarded-Host` is trustworthy only when written/sanitized by an authoritative proxy and Spring is configured for that trusted topology.

- Never blindly treat any client-sent `X-Forwarded-Host` as truth.
- Identify the exact `Host` the firewall actually sees at origin.
- Test the public hostname, internal hostname, and disallowed hosts.
- Do not use a hostname allowlist as a substitute for tenant/owner checks; even with a valid `Host`, services must still verify the principal.
- If a reverse proxy rewrites `Host`, align the allowlist with the real deployment path, not just local environments.

Note that an overly strict configuration on localhost can cause integration tests to fail because the default test `Host` differs from production. Tests must simulate an appropriate host or use a managed-environment policy rather than arbitrarily disabling the predicate altogether.

## 9. Header and Parameter Predicates: Extending Without Disabling the Baseline

`StrictServerWebExchangeFirewall` allows configuring:

```java
setAllowedHeaderNames(Predicate<String>)
setAllowedHeaderValues(Predicate<String>)
setAllowedParameterNames(Predicate<String>)
setAllowedParameterValues(Predicate<String>)
```

These predicates receive **name or value strings already provided by the HTTP server/WebFlux**. They do not automatically validate object-level authorization, header occurrence counts, JSON bodies, or raw HTTP framing.

### 9.1. Defaults per Category

| Category | Notable Default |
| --- | --- |
| Header names | Blocks ISO control characters and undefined Unicode code points |
| Header values | Blocks ISO control characters and undefined Unicode code points |
| Parameter names | Blocks ISO control characters and undefined Unicode code points |
| Parameter values | **Allows all values by default** per the corresponding predicate |
| Hostnames | **Allows all hostnames by default** per the corresponding predicate |

Constraints of the HTTP parser, URL syntax, Netty, or proxy can still reject a request before these predicates run. Parameter values defaulting to "allow any" **does not** mean arbitrary raw HTTP bytes or business inputs are accepted.

### 9.2. Composing with the Default Predicate

If a contract requires all header values to stay within a length limit, append the condition while **keeping the baseline**:

```java
import java.util.function.Predicate;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

// Snippet inside @Bean.
Predicate<String> baseline =
    StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES;

firewall.setAllowedHeaderValues(value ->
    value != null
    && baseline.test(value)
    && value.length() <= 8192);
```

Do not mechanically copy this limit into production: cookies, JWTs, trace metadata, or valid integration headers can exceed it; `String.length()` counts **UTF-16 code units**, not HTTP byte length. True header section size limits should be configured and tested at the **HTTP server/proxy**. When unneeded, keep the default.

An anti-pattern:

```java
// DANGEROUS: replacing validation with accept-all.
firewall.setAllowedHeaderNames(value -> true);
firewall.setAllowedHeaderValues(value -> true);
firewall.setAllowedParameterNames(value -> true);
```

Official documentation illustrates replacing predicates to disable checks, yet that is **not a default configuration recommendation**. If a legacy client is blocked due to a `User-Agent` containing an unusual code point, inspect client/proxy encoding and add a narrowly scoped, tested exception rather than turning everything off.

### 9.3. Parameter Values: Global Policy vs. Business Validation

An application may set a broad limit:

```java
firewall.setAllowedParameterValues(value ->
    value != null
    && value.length() <= 1024
    && value.chars().noneMatch(
        c -> c == 0 || c == '\r' || c == '\n'));
```

However, understand:

- The rule applies to **every query parameter value** inspected by the firewall, which can break long full-text search features.
- It does not validate whether `limit` is an integer 1–100, `sort` is in an allowlist, or `tenant` belongs to the user.
- It does not reject `?tenant=a&tenant=b` simply because the same key appears twice.
- Form/multipart/JSON bodies have separate parsers and validation.
- If the app processes Unicode or percent-encoding, validate decoded data and avoid manual double-decoding.

For `limit`, `sort`, and `tenant`, enforce validation in handlers/services; for keys that must appear once, use a dedicated WebFilter or request validation per contract.

### 9.4. Duplicate Headers and Request Smuggling Are Not Solved by Setters

`setAllowedHeaderNames(...)` checks **each name individually**; it does not decide whether a header may appear multiple times. An `Authorization` header carrying multiple credentials requires a dedicated authentication/gateway policy. `Accept` can validly carry multiple field values; do not blindly forbid all duplicate fields.

For HTTP/1.1 `Content-Length` and `Transfer-Encoding`, parsing differences between proxy and origin can lead to request smuggling. This is a **framing responsibility at the HTTP server/gateway per RFC 9112**; a WebFilter running after the parser cannot reconstruct raw framing to replace that configuration.

## 10. Other URL Options: Why Not Enable Them in Bulk?

Javadoc exposes several setters allowing individual relaxations, such as:

```java
setAllowUrlEncodedSlash(boolean)
setAllowUrlEncodedDoubleSlash(boolean)
setAllowUrlEncodedPeriod(boolean)
setAllowUrlEncodedPercent(boolean)
setAllowBackSlash(boolean)
setAllowNull(boolean)
setAllowUrlEncodedCarriageReturn(boolean)
setAllowUrlEncodedLineFeed(boolean)
```

URLs/paths to watch closely:

| URL/Path | Concern |
| --- | --- |
| `/api/../admin` | Dot segments and path traversal |
| `/api//private` | Slash normalization discrepancies |
| `/api%2Fprivate` | Encoded slash may decode into a separator |
| `/api%252Fprivate` | Double encoding, `%25` |
| `/api/%2E%2E/admin` | Encoded period and traversal after decoding |
| `/api\private` | Backslash may be treated as a separator |
| `/api;v=1/private` | Semicolon and path parameters |
| `/api/%00/private` | Null/control characters |

**Do not set all setters to `true`** to make legacy URLs work, as doing so can cause security matchers and routers to interpret paths differently. Certain URL normalization/non-printable checks are strict constraints with no disable toggle; do not treat relaxing multiple setters as disabling all checks.

### 10.1. Redesign URLs Instead of Opening Encoded Slashes

If a filename or object key contains slashes, use a URL with an opaque identifier:

```text
GET /api/documents/2b60b3bb-81e3-4ed8-b239-3e9f9504cf40
```

Then have the service look up the storage key by ID and enforce permissions. Do not try to embed file paths like `team/finance/report.pdf` directly in the URL path and enable `setAllowUrlEncodedSlash(true)`.

### 10.2. Do Not Apply Servlet Solutions Directly to WebFlux

Some Javadoc passages mention workarounds using `DefaultHttpFirewall` or `servletPath` due to Servlet documentation history. **`DefaultHttpFirewall` is a Servlet API**, not an equivalent replacement Bean for Reactive's `ServerWebExchangeFirewall`. In WebFlux, always use the `org.springframework.security.web.server.firewall` package.

## 11. A Single Bean with Multiple Intentional Changes

If you need to combine a **method allowlist** and **parameter value restrictions**, apply them on the same Bean:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class UnifiedReactiveFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        // Apply only when the real API contract uses these methods.
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET, HttpMethod.HEAD,
            HttpMethod.POST, HttpMethod.OPTIONS));

        // Example general policy defined by the application.
        firewall.setAllowedParameterValues(value ->
            value != null && value.length() <= 2048);

        // Keep remaining strict rules intact.
        // Do NOT enable unsafeAllowAnyHttpMethod and do not use INSECURE_NOOP.
        return firewall;
    }
}
```

This is a **standalone alternative configuration**; do not declare it alongside the Bean classes in sections 5–7. An application must choose **one** `StrictServerWebExchangeFirewall` with evaluated setters. If behavior must vary by profile or environment, control Bean creation deliberately via configuration and verify uniqueness in the ApplicationContext.

### 11.1. Questions Before Adding a Setter

1. Which input is being blocked, and **which layer** is returning the error?
2. Can the client URL/encoding be fixed instead of relaxing the firewall?
3. Does this setter impact **all security chains**?
4. Are there breaking changes for CORS, HEAD, file downloads, or routes?
5. Might it cause public/private matchers to interpret URLs differently?
6. Are tests through the gateway/proxy needed to catch path rewrites?
7. Do negative tests prove dangerous inputs **remain rejected**?
8. Who owns the exception, what is its review deadline, and under what conditions is it removed?

## 12. Customizing ServerExchangeRejectedHandler via a Bean

When the strict firewall rejects a request, it throws `ServerExchangeRejectedException`. `WebFilterChainProxy` uses `ServerExchangeRejectedHandler` to produce the HTTP response; by default, `HttpStatusExchangeRejectedHandler` returns **400 Bad Request**.

Example custom status `404 Not Found` if genuinely required by the API contract:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveFirewallRejectionConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);
    }
}
```

This Bean is **independent** of the firewall Bean: one Bean decides which requests are rejected, and the other decides the response upon rejection. When no status change is needed, **keep the default 400** for clear error observability.

### 12.1. Distinguishing Status Codes

| Status | Typical Source | Meaning |
| --- | --- | --- |
| `400` | Strict firewall, HTTP server parser, or proxy rejection | Tracing is required to pinpoint the exact rejecting layer |
| `401` | Authentication entry point | Does not prove the firewall rejected it |
| `403` | Authorization or CSRF | Request may have validly passed the firewall |
| `404` | No matching route or custom rejected handler | Distinguish via exceptions/logs/traces |
| `405` | Handler does not support HTTP method | Firewall may have allowed that method through |
| `502`/`503` | Gateway/upstream | Do not infer directly as a Spring firewall error |

Never return raw exception messages, raw request-targets, or headers containing credentials in error bodies. For observability, record **rejection counts, failure category, request ID**, and sanitized metadata; avoid log injection from CR/LF or control characters.

### 12.2. A Custom Handler Does Not Replace Other Entry Points

`ServerExchangeRejectedHandler` handles `ServerExchangeRejectedException` from the firewall; it does not automatically handle:

- `AuthenticationException` → `ServerAuthenticationEntryPoint` or other authentication config;
- `AccessDeniedException` → access denied handler;
- CSRF failure → corresponding Spring Security flow;
- non-existent route → WebFlux handler mapping;
- HTTP parser rejection before WebFlux → server/proxy response.

Do not overhaul all security error handling merely to make one firewall test return 404.

## 13. When an Application Has Multiple SecurityWebFilterChain Beans

A system may need:

- a chain for `/api/**` using bearer tokens/stateless auth;
- a chain for the website using sessions/form login;
- a chain for `/admin/**` with strict permissions;
- a catch-all chain to prevent unprotected URLs.

`StrictServerWebExchangeFirewall` runs **before chain selection** in `WebFilterChainProxy`. Consequently, a standard firewall Bean **is not scoped solely to `/api/**`** — if `PUT` is forbidden globally, a valid website route using `PUT` will also be blocked.

### 13.1. Ordering Chains and Fallback

Pseudo-configuration:

```text
Global firewall
  |
  +-- SecurityWebFilterChain #1: /api/** (bearer/API policy)
  +-- SecurityWebFilterChain #2: /admin/** (admin policy)
  +-- SecurityWebFilterChain #3: remainder (public allowlist + denyAll)
```

Use `@Order` and `securityMatcher(...)` from most specific to most general, with a fallback covering remaining URLs. If no chain matches, `WebFilterChainProxy` can forward the firewalled request to the application **without applying the intended chains' filters**. Thus, "having the strict firewall enabled" is not proof that every route requires authentication.

### 13.2. When Different Rules Are Needed per Route

Avoid embedding complex per-endpoint logic inside firewall predicates by trying to guess routes inside `setAllowedHeaderValues(Predicate<String>)`, since this predicate **receives only the value string**, not the exchange or path. If a requirement states "`limit` on `/api/search` must not exceed 100 while another endpoint allows 1000," use handler validation or a business WebFilter inside the appropriate chain; **do not turn the global firewall into a business validator**.

## 14. Direct Testing of the Firewall Bean with JUnit and StepVerifier

Unit tests verify which setters are applied without depending on a gateway/HTTP server. Requires Spring Security with the Reactive firewall API, `spring-test`, JUnit 5, and `reactor-test`.

### 14.1. Default Test for Valid Request and TRACE

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveFirewallUnitTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void normalGetPasses() {
        var request = MockServerHttpRequest
            .get("/public/ping")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .assertNext(exchange ->
                assertEquals(HttpMethod.GET,
                    exchange.getRequest().getMethod()))
            .verifyComplete();
    }

    @Test
    void traceIsRejectedByDefault() {
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE, "/public/ping")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

### 14.2. Testing a Custom Instance

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class RestrictedMethodFirewallUnitTest {

    private StrictServerWebExchangeFirewall createFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET, HttpMethod.HEAD,
            HttpMethod.POST, HttpMethod.OPTIONS));
        return firewall;
    }

    @Test
    void optionsIsAllowed() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.OPTIONS, "/api/documents")
                .build());

        StepVerifier.create(createFirewall().getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void putIsRejectedByCustomAllowlist() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.PUT, "/api/documents")
                .build());

        StepVerifier.create(createFirewall().getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

These unit tests use **instances created inside the test**. They prove the strict firewall's own logic, **not that the application Bean was injected into `WebFilterChainProxy`**. The next step must test the ApplicationContext.

### 14.3. Testing Requests with Semicolons

If the application does not enable `setAllowSemicolon(true)`, you can test:

```java
var exchange = MockServerWebExchange.from(
    MockServerHttpRequest
        .get("/public;mode=1/ping")
        .build());

StepVerifier.create(firewall.getFirewalledExchange(exchange))
    .expectError(ServerExchangeRejectedException.class)
    .verify();
```

This is a **test snippet** with a `firewall` variable as a strict instance. If the HTTP/mock URI parser processes the URL before calling the firewall, the test must record that behavior; do not assume every raw payload reaches the application intact.

## 15. Testing the WebFlux Application with WebTestClient

### 15.1. A Simple Observation Endpoint

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PingController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

### 15.2. Integration Test for the Method Allowlist Bean

Assuming the test application configures a Bean restricting methods to **GET, HEAD, POST, OPTIONS** as in section 6, along with a security chain permitting `/public/**`:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.web.server.firewall.ServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveFirewallIntegrationTest {

    @Autowired WebTestClient client;
    @Autowired ServerWebExchangeFirewall firewall;

    @Test
    void configuredBeanHasExpectedType() {
        assertInstanceOf(StrictServerWebExchangeFirewall.class, firewall);
    }

    @Test
    void normalGetWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void putIsRejectedByCustomFirewall() {
        client.put().uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

**Test conditions:** The project must have a `ServerWebExchangeFirewall` Bean injectable by interface, no competing Beans, and `WebTestClient` traversing Spring Security integration. If `@Autowired ServerWebExchangeFirewall` does not exist because the application only uses the internal default instance, omit the Bean assertion; this example applies when you **have exposed a custom Bean**.

With **the non-customized strict default**, `PUT` is allowed by the firewall; a handler with only `@GetMapping` may return `405` or another security/CSRF status, so **do not** assert `400` expecting the default firewall to block PUT. Asserting `400` here makes sense only with **a custom Bean excluding PUT** and a test path that genuinely reaches the Spring firewall.

### 15.3. Verifying the Exact Cause of Rejection

A `400` in `WebTestClient` is not absolute proof of firewall rejection: Netty or the WebFlux parser may reject early. To isolate the cause:

1. Invoke the Bean directly with `StepVerifier` and the same input.
2. Run integration tests through `WebFilterChainProxy`/ApplicationContext.
3. Inspect traces or telemetry from the rejected handler.
4. If running over an HTTP server, inspect server/proxy logs.
5. For a custom-policy `400`, compare the same request without method restrictions in a test environment; default `PUT` may reach the handler and return 405.

If a custom rejected handler returns 404, update assertions accordingly and confirm the real handler is wired.

## 16. Testing with curl Through HTTP Server and Reverse Proxy

A mock HTTP exchange cannot prove a CDN or reverse proxy preserves paths verbatim. Use an authorized test environment without sending real login credentials:

```bash
curl -i \
  'http://localhost:8080/public/ping'

curl -i -X PUT \
  'http://localhost:8080/public/ping'

curl -i --path-as-is \
  'http://localhost:8080/public;mode=1/ping'

curl -i --path-as-is \
  'http://localhost:8080/api/../admin/users'

curl -i --path-as-is \
  'http://localhost:8080/api%2Fprivate/me'

curl -i -X OPTIONS \
  -H 'Origin: https://frontend.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  'http://localhost:8080/api/documents'
```

**Do not draw conclusions from status 400 alone.** `curl --path-as-is` prevents the client from collapsing path segments automatically, yet the proxy, HTTP server, or WebFlux parser can still normalize or reject before Spring. Compare the same request at origin and through the gateway.

### 16.1. Layer-by-Layer Test Matrix

| Checkpoint | Question |
| --- | --- |
| Client | Are method and raw request-target exactly what the test intended? |
| CDN/reverse proxy | Did it rewrite/decode/collapse slashes or strip semicolons? |
| HTTP server | Did the request reach WebFlux or fail with a parse error? |
| WebFilterChainProxy | Was the configured firewall Bean applied? |
| Strict firewall | Which rule rejected the request? |
| Rejected handler | Default 400 or custom status? |
| SecurityWebFilterChain | Which chain matched after the firewall? |
| Authentication/authorization | Is the caller authorized for the route and record? |
| Handler/service | Did it execute when the request should have been rejected? |

### 16.2. Notes When Testing Hostnames

If the Bean sets `setAllowedHostnames(...)`, local requests commonly use `Host: localhost`. If only `api.example.com` is allowed, local tests may be rejected even with valid paths/methods. Configure an appropriate test hostname in a managed environment, or send requests with a `Host` matching the topology — **never widen the hostname predicate in production simply because tests were not configured properly**.

## 17. Servlet and Reactive: Same Goal, Completely Different Beans

| Aspect | Reactive — Spring WebFlux | Servlet — Spring MVC |
| --- | --- | --- |
| Firewall interface | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Strict class package | `org.springframework.security.web.server.firewall` | `org.springframework.security.web.firewall` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Security chain | `SecurityWebFilterChain` | `SecurityFilterChain` |
| Configuration DSL | `ServerHttpSecurity` | `HttpSecurity` |
| Request type | `ServerWebExchange` | `HttpServletRequest` |
| Rejection exception | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Rejected handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |
| Testing focus | `StepVerifier`, `WebTestClient` | `MockMvc`/Servlet filter tests |

Do not swap imports with a similarly named class:

```java
// NOT a Reactive firewall Bean:
import org.springframework.security.web.firewall.StrictHttpFirewall;

// Use on WebFlux:
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
```

A Spring Boot project containing both `spring-boot-starter-web` and `spring-boot-starter-webflux` may boot as a **Servlet application** via auto-detection; verify the actual application type, security chains, and HTTP server rather than assuming WebFlux Security is active just because the WebFlux dependency is present.

## 18. Dangerous Configurations to Avoid

| Anti-pattern | Risk | Alternative |
| --- | --- | --- |
| `ServerWebExchangeFirewall.INSECURE_NOOP` | Bypasses HTTP firewall inspection | Keep strict and relax only small exceptions |
| `setUnsafeAllowAnyHttpMethod(true)` | Allows every HTTP method at the firewall | Allowlist only the exact methods actually used |
| Allowing semicolon + encoded slash + backslash + percent together | Opens multiple ways to parse paths | Redesign URLs, test paths across layers |
| `setAllowedHeaderValues(x -> true)` | Removes baseline header validation | Keep default predicate, add narrow exceptions |
| Multiple strict firewall Beans simultaneously | No automatic policy merging; may cause wiring ambiguity | Single Bean consolidating setters |
| Manually building another `WebFilterChainProxy` | Easy to break filter order/chain coverage | Expose firewall Bean using standard integration |
| Allowing only GET/POST while omitting OPTIONS/HEAD | Breaks CORS preflight, HEAD, and valid APIs | Inventory HTTP methods, test thoroughly |
| Testing Bean only with `StepVerifier` | Does not prove ApplicationContext uses the Bean | Add `WebTestClient` and E2E proxy tests |
| Changing rejected handler to 404 and blaming all 404s on firewall | Loses error classification visibility | Trace/metrics by exception and layer |
| Trusting client `X-Forwarded-Host` | Host policy can be spoofed | Trusted proxy chain and header sanitization |
| Using global parameter predicate for per-endpoint validation | Easy to break features and lacks route context | Route-scoped handlers/business WebFilters |
| Using firewall instead of object-level permissions | IDOR/BOLA still occurs | Service/method authorization by principal, tenant |
| Disabling Spring Security so asset URLs with `;` work | Loses authn/CSRF/header protections | Fix URL or add tested exception |

## 19. Troubleshooting Firewall Bean Issues in Real Environments

| Symptom | Suspected Cause | How to Verify |
| --- | --- | --- |
| `StrictServerWebExchangeFirewall` not found at compile time | Spring Security version older than API or wrong dependency | Inspect resolved dependencies and versioned Javadoc |
| Custom Bean present yet all PUTs still succeed | Bean not applied, running Servlet, custom chain/proxy, or test bypasses it | Check app type, Bean, and proxy; run direct + integration tests |
| POST/PUT gets 403 instead of 400 | CSRF or authorization handled it | Inspect security/exception trace; do not guess from status |
| OPTIONS preflight receives 400 | Method allowlist missing OPTIONS or parser/proxy rejected | Test firewall directly and trace CORS |
| Public GET also returns 400 after adding host allowlist | Actual Host differs from allowlist (localhost/internal Host) | Observe Host seen by firewall; fix topology/tests |
| Legacy matrix variable URL fails | Semicolons rejected by strict default | Fix URL design; relax only with tests |
| Some URIs with `%2F` are rejected | Encoded slashes blocked by policy | Use opaque IDs; do not relax in bulk |
| Rejected handler Bean returns 404 while controller never runs | Firewall rejected the request | Emit rejection metrics and distinguish from route 404 |
| Manually built proxy causes inconsistent 401/403 | Duplicate proxy, wrong chain order, missing filters | Return to standard Spring Security integration |
| Unusual header gets 400 in one environment | Client/proxy decoding differences, strict predicate | Compare header at edge/origin; narrow exception if needed |
| Long search queries rejected after custom policy | Global parameter length limit too small | Review contract, test full-text/Unicode |
| Unauthenticated access to sensitive URL still succeeds | Chain coverage lacks fallback or public rule is too broad | Inspect matchers and default deny; do not blame firewall |
| `StepVerifier` passes but `curl` via CDN differs | Proxy/server normalizes or rejects early | Compare layer by layer and find true cause |
| Only HTTP 400 seen in gateway logs | Request may never have reached Spring | Trace request ID across edge and origin |
| Spring Security upgrade alters behavior | Version/API or request parsing changed | Run unit/integration/E2E regressions before deploy |

## 20. Pre-Deployment Firewall Bean Change Checklist

### Technical Checks

- [ ] Verified Spring Security version and WebFlux runtime (not mixed with Servlet).
- [ ] Identified clear justification for customization instead of relying on sufficient defaults.
- [ ] Only a single `StrictServerWebExchangeFirewall` Bean is picked up by the application.
- [ ] Bean is used by `WebFilterChainProxy`; integration tests prove altered behavior.
- [ ] Method allowlist reflects genuinely required GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE.
- [ ] Neither `setUnsafeAllowAnyHttpMethod(true)` nor `INSECURE_NOOP` is enabled.
- [ ] Baseline header validation is not disabled with accept-all predicates.
- [ ] Path rules relaxed minimally; matrix variables, encoded slashes, percents, and proxy rewrites tested.
- [ ] If host allowlist is used, trusted forwarded headers are handled properly.
- [ ] `SecurityWebFilterChain` covers every sensitive route with fallback/default-deny.
- [ ] Service/method authorization properly protects users, tenants, and documents.
- [ ] Rejected handler keeps default 400 or justified custom status without leaking raw input.
- [ ] `StepVerifier`, `WebTestClient`, HTTP client via proxy, and negative tests are present.
- [ ] Safe rejection logs/metrics exist without recording sensitive tokens or payloads.
- [ ] CORS preflight, CSRF, session/login, and security headers verified after changes.

### Acceptance Criteria

A firewall change should only be deemed acceptable when **legitimate application requests still work**, **dangerous requests remain rejected**, **rejection statuses are properly classified**, and **no sensitive route is left outside a security chain or object-level authorization**. Passing in a mock context does not mean the production CDN/proxy has been verified.

## 21. Comprehensive Practice Exercise

A Spring WebFlux application running Spring Security 6.5+ has:

- public `GET /public/ping`;
- authenticated `GET /api/profile`;
- `POST /api/reports` to create reports;
- `OPTIONS /api/reports` for CORS preflight;
- `GET /api/reports/{id}` restricted to the report's owner/tenant;
- `/admin/**` restricted to role ADMIN;
- frontend and API behind a reverse proxy that can alter Host/path;
- a legacy client using URLs with semicolon `;v=1`;
- an operations team wanting to block all methods except GET, HEAD, POST, OPTIONS.

### Exercises

1. Check the API/version requirements for declaring a `StrictServerWebExchangeFirewall` Bean in WebFlux.
2. Write **one** Bean configuring the method allowlist with `HttpMethod` matching the Javadoc signature.
3. Explain why you cannot allow only GET/POST when the frontend uses CORS preflight and the system receives HEAD requests.
4. Design two options for legacy semicolons: changing the URL or enabling `setAllowSemicolon(true)`; list tests required if relaxed.
5. If the proxy alters `Host`, decide whether a hostname predicate is needed and how to determine a trustworthy `Host`.
6. Simulate a long query input and write an additional predicate without dropping default header-value validation.
7. Create a `ServerExchangeRejectedHandler` Bean returning a status per API contract and distinguish 400/404 from 401/403/405.
8. Write `StepVerifier` tests where GET/OPTIONS are allowed and PUT/TRACE are rejected per the custom Bean.
9. Write `WebTestClient` tests for the application with the injected Bean and public GET endpoint, identifying the source of 400 responses.
10. Run a set of `curl --path-as-is` requests across origin/proxy to compare encoded slashes, semicolons, dot segments, and request rewriting.
11. Verify multiple security chains have fallback/default-deny and one user cannot read another user's report ID.
12. Create a deployment checklist, rollback rules, and safe logs/metrics that never store tokens.

### Answer Guide

- The Reactive firewall API starts at Spring Security **6.4**; expose a `StrictServerWebExchangeFirewall` Bean per standard integration rather than replacing the whole proxy manually.
- The method allowlist must include actually used methods; `OPTIONS` must be accounted for with CORS preflight, and `HEAD` for metadata if used by the app.
- Keep strict defaults and add specific exceptions only with tests; avoid `unsafeAllowAnyHttpMethod` and `INSECURE_NOOP`.
- A firewall Bean affects exchanges passing through `WebFilterChainProxy`, without authorizing individual routes. Security chain coverage/default-deny and method/service authorization remain mandatory.
- Prefer fixing URLs/opaque identifiers rather than broadly allowing semicolons and encoded slashes.
- Combine **StepVerifier + WebTestClient + E2E proxy**, and distinguish HTTP parser, firewall, authn/authz, and handler statuses.
- The rejection handler should not return raw paths/sensitive headers; a host allowlist must match the topology with trusted proxies.
- Tests must prove both **compatibility** (valid requests pass) and **protection** (dangerous requests fail).

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): Bean customization, strict defaults, methods, and rejection handler.
- [Spring Security 6.5.x — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): constructor, method allowlist, hostname, URL, and header/parameter predicates.
- [Spring Security — ServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange` contract, since 6.4.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): `setFirewall`, `setExchangeRejectedHandler`, and security chain selection.
- [Spring Security — HttpStatusExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html): default and custom rejection status.
- [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and default-deny.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): service/method authorization.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight and CORS integration.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF when using cookies/sessions.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): HTTP WebFlux testing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP methods, host semantics, request/response.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, and `Transfer-Encoding`.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): risks of inconsistent method handling.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): normalization/path ambiguity risks.
