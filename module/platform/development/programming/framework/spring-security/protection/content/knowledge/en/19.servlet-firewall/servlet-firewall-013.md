# Scoped Firewall Exceptions and Regression Testing

## 1. Why must a firewall exception be scoped?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, learners have encountered `StrictHttpFirewall`, CSRF/CORS protections, security headers, CSP, HSTS, and session management. In real products, some legacy applications may require a URL representation, HTTP method, or host that `StrictHttpFirewall` rejects by default.

For example, a legacy catalog page using Spring MVC matrix variables:

```http
GET /legacy/catalog/42;color=red HTTP/1.1
Host: legacy.example.test
Accept: text/html
```

The `;` character in the path can be rejected by default by `StrictHttpFirewall`. The team wants to preserve compatibility for that exact legacy catalog feature, yet **does not want** all paths under `/admin/**`, `/accounts/**`, or every other API to start accepting semicolons.

A common reflex:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowSemicolon(true);
```

This code changes the policy of the **firewall instance**; it does not automatically restrict the exception to `/legacy/catalog/**`. In standard Servlet configuration, `FilterChainProxy` uses a single `HttpFirewall` before selecting `SecurityFilterChain`, so a setter on the shared firewall widens request acceptance **before all chains** managed by that proxy.

This lesson has two parallel goals:

1. **Minimal exception design:** open only the truly needed representation, inside a verified trust zone, with an explicit owner and expiration.
2. **Regression testing:** prove the newly allowed valid request works **and** out-of-scope suspicious requests remain rejected; authorization, CSRF, CORS, sessions, and response headers must not be weakened.

**Central principle:** an exception is judged successful not because "the `400` request went away", but because *the permitted use case works while the remaining security boundary stays intact*.

### Learning Outcomes

After this lesson, you can:

1. Distinguish exceptions by **character/representation**, **HTTP method**, **host**, **service**, and **route**.
2. Explain why `securityMatcher("/legacy/**")` does not automatically scope a `StrictHttpFirewall` setter.
3. Prioritize fixing the client/URL contract or isolating a service before relaxing a global firewall.
4. Design conditional policies without trusting unnormalized raw URLs as verified identities.
5. Understand the limits and risks of an `HttpFirewall` decorator selecting delegates by host/route.
6. Build positive/negative test matrices, including authorization, CSRF, CORS, redirects, HTTP methods, sessions, and proxies.
7. Use JUnit, `FilterChainProxy`, MockMvc, and HTTP tests in authorized environments.
8. Tie metrics, canary deployments, expiration dates, and rollbacks into an exception's lifecycle.
9. Avoid copying Servlet firewall configs directly into Reactive/WebFlux.

## 2. First define specifically what the "exception" is

A proposal to "allow old requests" is insufficient for review. Document thoroughly:

| Question | Example clear answer |
| --- | --- |
| **Which request** needs to work? | `GET /legacy/catalog/{id};color={red|blue}`. |
| **On which host**? | `legacy.example.test` only. |
| **Which method**? | `GET`; HEAD and OPTIONS evaluated separately. |
| **Why is it needed**? | Legacy catalog clients already issued URLs with matrix variables. |
| **Added representation**? | Literal `;` with constrained grammar. |
| **Representations still banned**? | `%2F`, `%5C`, `%25`, `..`, `//`, unfamiliar methods, untrusted Hosts. |
| **Expiration**? | Until client migration completes, with a review date. |
| **Owner**? | Catalog team + security reviewer + ingress owner. |
| **Test evidence**? | Unit/integration/staging regression records, negative cases. |
| **Rollback**? | Revert policy and routing once legacy traffic stops. |

Further distinguish the **scope of the exception**:

- **Input type:** semicolons only, do not open encoded slashes.
- **Method:** GET only, do not accidentally enable DELETE.
- **Host:** only hostnames with controlled ingress/TLS.
- **Route:** only endpoints with a business contract permitted to use matrix variables.
- **Service/deployment:** prefer a separate application or listener.
- **Principal/resource:** even with valid URLs, permissions still must be checked.
- **Duration:** an exception is technical debt with a retirement schedule.

If scope and negative cases cannot be defined, **do not alter the default firewall yet**.

## 3. One firewall instance is not equivalent to one security chain

### 3.1. Position in the Servlet pipeline

```mermaid
flowchart TD
    A["HTTP client"] --> B["Gateway / WAF / reverse proxy"]
    B --> C["Servlet parser and filters"]
    C --> D["DelegatingFilterProxy"]
    D --> E["FilterChainProxy"]
    E --> F["One HttpFirewall for the proxy"]
    F --> G{"Request rejected by firewall?"}
    G -->|Yes| R["RequestRejectedException"]
    R --> RR["RequestRejectedHandler / HTTP error"]
    G -->|No| H["FirewalledRequest"]
    H --> I{"Select SecurityFilterChain"}
    I --> J["/legacy/** chain"]
    I --> K["/admin/** chain"]
    I --> L["fallback chain"]
    J --> M["Authorization and handler"]
    K --> M
    L --> M
    M --> N["Response"]
```

`HttpFirewall` participates in `FilterChainProxy` **before selecting `SecurityFilterChain`**. Therefore:

```java
@Bean
SecurityFilterChain legacyChain(HttpSecurity http)
        throws Exception {
    http.securityMatcher("/legacy/**");
    // There is no automatic API to attach a separate StrictHttpFirewall
    // solely for this securityMatcher.
    return http.build();
}
```

A `SecurityFilterChain` can define separate authorization rules, yet that **does not create a per-matcher `StrictHttpFirewall` instance**. Likewise, `@GetMapping("/legacy/catalog/**")` only defines MVC routing, not narrowing exceptions before chain selection.

### 3.2. Why is putting checks inside the controller too late?

If the firewall is relaxed globally so requests pass, a catalog-only controller with perfect validation **cannot prevent** other endpoints from receiving the new representation before authorization and routing.

Conversely, if the firewall stays strict and already rejected semicolons, the catalog controller **cannot use annotations to intercept** a blocked request and let it pass. Inspection layers hold distinct positions.

### 3.3. A custom filter does not solve the problem on its own

`HttpSecurity.addFilterBefore(...)` inserts a filter into an **already selected chain**. If an exception must apply at `HttpFirewall` before matchers run, a post-chain-selection filter is not an equivalent solution.

Avoid adding filters that decode/rewrite URLs after security matching; they can change resource identity **after permission rules were already decided**.

## 4. Design options, from preferred to complex

| Option | Blast radius | When to choose | Risks |
| --- | --- | --- | --- |
| **Fix client/URL contract** | No firewall relaxation | Can upgrade clients or move special-char IDs to query/body | Requires managing client rollout. |
| **Redirect valid alias URLs** | Specific alias route | Old URL is already accepted by framework with clear mapping | Method/caching/redirect loops if wrong. |
| **Isolate legacy service/virtual host** | One deployment or trust boundary | Legacy feature genuinely needs different rules | Operational overhead; needs clear ingress/Host/TLS/CORS policies. |
| **Firewall decorator selecting policy** | Per host/route if selectable safely | Only when isolation is impossible and security review passed | Picking wrong policy before validation; parsing ambiguity. |
| **Relax `StrictHttpFirewall` globally** | Entire `FilterChainProxy` | Only when all endpoints truly accept that representation | Widens attack surface on admin/login/APIs. |
| **Switch to `DefaultHttpFirewall`** | Matching policy across proxy | Deeply reviewed legacy cases | Different semantics from strict; not a URL repair tool. |
| **`setUnsafeAllowAnyHttpMethod(true)`** | Disables method checks | Not recommended for ordinary web apps | HTTP verb tampering/XST and wide surface. |

**Recommended order:** fix contract → isolate service → proven conditional policy → global exception only when truly justified. Never turn this table into "whenever a `400` appears, jump to the bottom option".

## 5. Example 1: fix the contract to avoid needing an exception

Use case: resource IDs can contain `/`, so clients try calling:

```text
GET /files/teamA%2Freport2026
```

This is a major concern for `setAllowUrlEncodedSlash(true)`: encoded slashes can be decoded by proxies/containers, causing layers to disagree on path segment boundaries.

Alternative design:

```http
GET /files/by-id?id=teamA%2Freport2026 HTTP/1.1
Host: app.example.test
```

Or use an opaque ID:

```http
GET /files/9b7c2a1d HTTP/1.1
Host: app.example.test
```

On the backend:

```java
@GetMapping("/files/{opaqueId}")
ResponseEntity<?> download(
        @PathVariable String opaqueId,
        Authentication authentication) {

    FileRecord record = fileRepository.findByOpaqueId(opaqueId)
        .orElseThrow(ResourceNotFoundException::new);

    fileAccessPolicy.requireRead(authentication, record);

    return fileService.download(record);
}
```

This is an **illustrative business skeleton**: `FileRecord`, repository, and service are project-defined. What matters is **resource authorization runs on the resolved record**, not on a multi-decoded path string.

Changing APIs requires a migration plan, backward-compatibility window, and testing legacy clients, yet is usually far more sustainable than opening encoded separators application-wide.

## 6. Example 2: isolating the exception in a dedicated service

Suppose the modern UI is served at `app.example.test`, while the legacy catalog must use matrix variables at `legacy.example.test`.

Target topology:

```text
app.example.test
    -> modern-service
       -> StrictHttpFirewall (default)

legacy.example.test
    -> legacy-catalog-service
       -> StrictHttpFirewall (only setAllowSemicolon(true))
       -> exposes only catalog routes
       -> authentication/authorization/CSRF per its own threat model
```

### 6.1. Legacy service configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class LegacyCatalogFirewallConfig {

    @Bean
    StrictHttpFirewall httpFirewall() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();

        // Exception exists solely in the legacy deployment.
        firewall.setAllowSemicolon(true);

        firewall.setAllowedHostnames(host ->
            host != null &&
            host.equalsIgnoreCase("legacy.example.test"));

        // Keep defaults for encoded slash, backslash, percent,
        // URL normalization, and HTTP methods.
        return firewall;
    }
}
```

**Scope containment here comes from topology**, not from the `setAllowSemicolon` setter. Inside the legacy service, semicolons can still appear on other routes; thus the service must expose only needed routes and keep deny-by-default authorization.

### 6.2. Ingress configuration must genuinely isolate

Ingress must enforce Host/virtual host, TLS certificates, routing, trusted forwarding, and network exposure:

- `app.example.test` routes only to the modern service.
- `legacy.example.test` routes only to the legacy-catalog service.
- Unknown Host/SNI is rejected per edge policy.
- Backend ports are not exposed directly externally to bypass ingress.
- Client-supplied `X-Forwarded-Host` is never trusted.
- Wildcard routing must not let the legacy domain reach modern admin endpoints.
- Response cache/cookie/session scopes remain separated per service/host.

Writing `setAllowedHostnames` alone cannot replace network configuration. Client-supplied Hosts must be handled at the ingress trust boundary.

### 6.3. Do not use host to infer tenant permissions

Someone permitted to reach `legacy.example.test` still must pass authentication/authorization for catalog resources. Host validation is a routing gate, not proof that the principal may read or edit any product.

## 7. Example 3: conditional exception in the same Servlet app — solely to learn how to review

When service separation is impossible, you could build an `HttpFirewall` decorator choosing between **two `StrictHttpFirewall` instances**: the default instance and an instance with **one** relaxed rule.

This is an **advanced technique carrying higher risk than deployment isolation**:

- Delegate selection happens **before the strict firewall fully inspects the URL**.
- Raw path/Servlet path may already have been altered by the parser or proxy.
- If the matching condition is loose, clients can steer suspicious requests into the relaxed branch.
- `getFirewalledResponse(HttpServletResponse)` takes no request, so response policy cannot be chosen per path via that interface alone.
- Requires tests against the real Servlet container and ingress, not just Java unit tests.

To keep the illustration **auditable and deliberately narrow**, the example accepts only:

```text
Host: legacy.example.test
Method: GET
Context path: ""
Servlet mapping: root
Path: /legacy/catalog/<1..8 digits>;color=red|blue
```

Paths containing `%`, backslashes, extra slashes, dots, or other values **are ineligible**. This tight scope illustrates the principle, not a copy-paste production library for every topology.

### 7.1. Transparent conditional firewall router

```java
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.HttpFirewall;
import org.springframework.security.web.firewall.StrictHttpFirewall;

public final class ScopedMatrixFirewall implements HttpFirewall {

    private static final String LEGACY_HOST =
        "legacy.example.test";

    private static final Set<String> APPROVED_HOSTS =
        Set.of("app.example.test", LEGACY_HOST);

    // Exact regex on the path shape finalized for the deployment.
    // Rejects percent encoding, dot segments, extra slashes.
    private static final Pattern LEGACY_CATALOG_PATH =
        Pattern.compile(
            "^/legacy/catalog/[1-9][0-9]{0,7};color=(red|blue)$");

    private final StrictHttpFirewall standard =
        new StrictHttpFirewall();

    private final StrictHttpFirewall matrix =
        new StrictHttpFirewall();

    public ScopedMatrixFirewall() {
        // Enforce Host rules on both delegates.
        this.standard.setAllowedHostnames(
            this::isApprovedHost);

        this.matrix.setAllowedHostnames(
            host -> host != null &&
                LEGACY_HOST.equalsIgnoreCase(host));

        // Relax semicolon only on the matrix delegate.
        this.matrix.setAllowSemicolon(true);
    }

    private boolean isApprovedHost(String host) {
        return host != null &&
            APPROVED_HOSTS.contains(
                host.toLowerCase(Locale.ROOT));
    }

    private boolean isScopedLegacyCase(
            HttpServletRequest request) {

        if (!"GET".equals(request.getMethod())) {
            return false;
        }

        if (!LEGACY_HOST.equalsIgnoreCase(
                request.getServerName())) {
            return false;
        }

        // Example supports only verified context root and
        // servlet mapping. Other configs fail closed.
        if (!"".equals(request.getContextPath()) ||
                request.getPathInfo() != null) {
            return false;
        }

        String uri = request.getRequestURI();
        String servletPath = request.getServletPath();

        // Accept only the exact verified representation.
        return uri != null &&
            uri.equals(servletPath) &&
            LEGACY_CATALOG_PATH.matcher(uri).matches();
    }

    @Override
    public FirewalledRequest getFirewalledRequest(
            HttpServletRequest request) {

        StrictHttpFirewall chosen =
            isScopedLegacyCase(request)
                ? matrix : standard;

        return chosen.getFirewalledRequest(request);
    }

    @Override
    public HttpServletResponse getFirewalledResponse(
            HttpServletResponse response) {

        // Both delegates are StrictHttpFirewall.
        // Use a single shared response policy.
        return standard.getFirewalledResponse(response);
    }
}
```

**Important warning:** this example assumes ingress verified the Host and the Servlet parser produces `requestURI`/`servletPath` matching the contract. If an earlier component normalizes raw request-targets, the matcher sees only the **post-normalization** representation. It cannot prove the client originally sent a "clean" request. In production, prefer service isolation or a dedicated security review, test on the real container/gateway, and add guards matching real topology.

### 7.2. Match conditions must fail closed

With the code above:

| Case | Chosen delegate | Expectation |
| --- | --- | --- |
| GET, legacy host, `/legacy/catalog/42;color=red` | `matrix` | Can pass semicolon rule; remaining strict rules still apply. |
| GET, app host, same URL | `standard` | Semicolon rejected. |
| POST, legacy host, same URL | `standard` | Semicolon rejected; write actions not opened. |
| GET, legacy host, `/admin;v=1` | `standard` | Semicolon rejected. |
| GET, legacy host, `/legacy/catalog/42;color=green` | `standard` | Rejected. |
| GET, legacy host, `/legacy/catalog/42%3Bcolor=red` | `standard` | Does not match literal grammar; encoded semicolons stay closed. |
| GET, legacy host, `/legacy/catalog/42;color=red/../admin` | `standard` | Traversal/semicolon rejected. |
| GET, unknown host, `/health` | `standard` | Host outside allowlist; rejected. |
| GET, app host, `/health` | `standard` | Normal request accepted. |

Note that `GET /legacy/catalog/42;color=red` being allowed by the firewall **does not mean** the controller definitely matches or the user has permission to view catalog item 42. The security filter chain, MVC, and resource-level permissions still decide next.

### 7.3. Registering the decorator in an existing `FilterChainProxy`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Configuration
class ScopedFirewallRegistration {

    @Bean
    WebSecurityCustomizer customFirewall() {
        return web -> web.httpFirewall(
            new ScopedMatrixFirewall());
    }
}
```

This is an **alternative** to the `StrictHttpFirewall`-only config in section 6; do not enable both together. Never instantiate an extra `FilterChainProxy` to "apply separately" to one route unless the framework is explicitly designed and tested for it.

### 7.4. Why not select via `rawRequestURI.startsWith("/legacy")`?

A predicate like:

```java
// ANTI-PATTERN: unvalidated raw path, prefix without boundary.
return request.getRequestURI().startsWith("/legacy");
```

can match `/legacy-admin`, `/legacy/../admin`, or URI forms mutated by parsers/encoders. When this condition decides whether to **relax a security constraint**, the impact is far more severe than an ordinary business matcher.

Even the sample regex above **is not an absolute safety guarantee**: verify servlet mappings, URI decoding, proxy rewrites, and actual request-targets on deployment.

### 7.5. When should you NOT use a decorator?

Do not use one if:

- Multiple HTTP connectors/proxies treat paths/Hosts inconsistently.
- Complex Spring MVC servlet mappings prevent proving representations.
- Gateway and Java have conflicting request forwarding/rewriting.
- An exception targets URLs with encoded separators or unusual nested decodes.
- Multiple tenants/custom domains self-register and the host registry is not yet trustworthy.
- Negative authorization tests cannot be run.
- There is no owner, false-positive monitoring, or retirement plan.

In those situations, **isolating the service** or **changing the URL contract** is usually safer, easier to operate, and easier to audit.

## 8. Other setters also have broad scope

A semicolon exception is only one of many options. `StrictHttpFirewall` has APIs such as:

```java
firewall.setAllowSemicolon(true);
firewall.setAllowUrlEncodedSlash(true);
firewall.setAllowBackSlash(true);
firewall.setAllowUrlEncodedPercent(true);
firewall.setAllowUrlEncodedPeriod(true);
firewall.setAllowUrlEncodedDoubleSlash(true);
firewall.setAllowedHttpMethods(
    List.of("GET", "HEAD", "OPTIONS", "POST"));
firewall.setAllowedHostnames(hostPredicate);
firewall.setAllowedHeaderNames(headerNamePredicate);
firewall.setAllowedHeaderValues(headerValuePredicate);
firewall.setAllowedParameterNames(parameterNamePredicate);
firewall.setAllowedParameterValues(parameterValuePredicate);
```

This is a **catalog of configuration capabilities, not a block to enable all at once**. For each setter, specify the exact input opened and its regression cases.

### 8.1. Semicolons

Disallowed in paths by default because they can enable URL-based authorization bypasses in some applications/Servlet configs. Matrix variables may be a valid requirement, yet never assume only the catalog endpoint receives semicolons once enabled globally.

### 8.2. Encoded slash/backslash/percent

Allowing `%2F`, `%5C`, or `%25` can cause divergence between the gateway, Servlet container, and matchers. Never enable them together just because a file ID contains a separator; prefer opaque IDs.

Specifically, a setter allowing encoded slashes **does not force every layer to preserve encoded slashes**. If the container already decodes or rejects before Spring, the setter cannot rescue the request.

### 8.3. HTTP method allowlist

Default `StrictHttpFirewall` typically allows `DELETE`, `GET`, `HEAD`, `OPTIONS`, `PATCH`, `POST`, and `PUT` per Javadoc. Calling `setAllowedHttpMethods(...)` replaces the firewall's allowed-method collection; it does not scope per controller.

Never use `setUnsafeAllowAnyHttpMethod(true)` to support one extension method. If WebDAV genuinely requires `PROPFIND`, consider a dedicated service or a narrow allowlist with explicit authorization/method semantics.

### 8.4. Host allowlist

`setAllowedHostnames(Predicate<String>)` checks `request.getServerName()` in the Servlet firewall per implementation. It does not directly verify TLS SNI, wire Host, or client-spoofable `X-Forwarded-Host`.

A route-scoped policy cannot trust `getServerName()` if ingress fails to guard the Host/forwarded trust boundary.

### 8.5. Header/parameter predicates

A `Predicate<String>` sees only a single name or value without route/principal context. Never try using it to replace validation for a specific custom header or form field.

To constrain `X-Client-Mode` or `q` on **one endpoint**, validate by schema at the application layer rather than writing a global predicate that breaks `Authorization`, `Cookie`, `_csrf`, or form login.

## 9. Relaxing one rule does not disable remaining rules

A common misconception:

> "I enabled semicolons, so the firewall won't check URLs anymore."

Incorrect. `StrictHttpFirewall` still checks methods, URL normalization, encoded separators, hostnames, header/parameter predicates, and other rules.

Example:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowSemicolon(true);
```

With this policy:

- A valid matrix-variable URL can pass the semicolon check.
- `/public/../admin` still does not become valid from the semicolon setter alone.
- `TRACE` remains outside the default HTTP method allowlist.
- Encoded slash/backslash/percent remain evaluated under default policies.
- If a host allowlist is configured, unknown hosts are still rejected.

**However**, that does not make the exception self-scoping: every endpoint behind this instance is subject to the relaxed semicolon rule.

## 10. Threat model for a scoped exception

A minimal review should ask:

1. Which exact requests were rejected by the firewall? Is there a real `RequestRejectedException` or an ingress/parser error?
2. Which URL contract caused clients to emit that representation?
3. Where are path-based authorization rules defined?
4. Are there multiple `SecurityFilterChain`s or a `permitAll` fallback?
5. Do request matchers and MVC handlers differ in canonicalization/decoding?
6. Are there proxy path rewrites, slash merges, path parameters, or header trust assumptions?
7. Do resource identities/tenant ownership depend on raw URLs?
8. Do CORS preflights, session cookies, CSRF tokens, or OAuth callbacks need regressions?
9. Can the endpoint be isolated into a truly independent service/hostname?
10. Is there a plan for observability, retiring the exception, and re-testing after migration?

### 10.1. Assets to protect

- User and administrator accounts.
- Session cookies, CSRF tokens, and bearer tokens.
- Resource IDs, files, reports, and tenant data.
- OAuth/OIDC redirect URIs.
- State-changing API methods.
- Cache entries and public URLs.
- Logs/metrics free of secrets.

### 10.2. Trust boundaries

```text
Internet client → CDN/WAF → Ingress → Servlet parser
                → HttpFirewall → SecurityFilterChain
                → MVC binder → service/resource authorization
                → storage/cache
```

Each hop can parse/normalize differently. An exception in Spring Security does not automatically align policies across remaining hops.

### 10.3. Security invariants

Write these as test requirements:

- `/admin/**` is denied to anonymous or under-privileged users.
- Resource B can never be selected after authorization ran for resource A.
- Traversal URLs and encoded separators outside the exception remain rejected.
- `TRACE` and unused methods remain rejected.
- Unknown Hosts never route to sensitive applications.
- CSRF tokens remain mandatory on state-changing requests per threat model.
- CORS does not widen origins/methods/credentials.
- Session/cookie scopes do not shift unexpectedly.
- Rejected requests produce no business side effects.
- Error responses and logs never leak secrets.

## 11. Test pyramid: no single test is enough

| Layer | What it proves | What it does not prove |
| --- | --- | --- |
| `StrictHttpFirewall` unit tests | Whether setters accept/reject specific mock requests. | HTTP parser, proxy, selected chain, controller, and real permissions. |
| Custom `HttpFirewall` unit tests | Whether delegate selection fails closed. | Whether the container normalized URI/Host earlier. |
| `FilterChainProxy` unit tests | Firewall wires into proxy; rejected requests never reach downstream. | Full MVC/Boot integration and public edge. |
| MockMvc with Spring Security filters | Method/path authorization, CSRF, controller mapping in test context. | Real HTTP framing, TLS SNI, CDN caching, and connector parsing. |
| Embedded Servlet container | How Tomcat/Jetty/Undertow parses/forwards URLs. | Gateway/CDN outside the app. |
| Staging through public HTTPS | End-to-end behavior of the specific deployment. | All future clients/network paths after upgrades. |
| Canary/telemetry | False positives and real runtime behavior. | Full logical proof if negative tests are missing. |

**At least two tiers of tests are required** for a URL exception: unit tests proving **rule boundaries**, and HTTP integration tests proving the **real wire path**. For sensitive routes, negative authorization tests are also mandatory.

## 12. JUnit 5: proving the default policy before relaxing

First, establish a `StrictHttpFirewall` baseline. Spring Security Servlet 6.x+, JUnit 5, and Spring Test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class FirewallBaselineTest {

    private MockHttpServletRequest request(String uri) {
        var req = new MockHttpServletRequest("GET", uri);
        req.setServletPath(uri);
        return req;
    }

    @Test
    void defaultRejectsSemicolon() {
        var firewall = new StrictHttpFirewall();

        assertThrows(RequestRejectedException.class, () ->
            firewall.getFirewalledRequest(
                request("/legacy/catalog/42;color=red")));
    }

    @Test
    void defaultAcceptsOrdinaryPath() {
        var firewall = new StrictHttpFirewall();

        var safe = assertDoesNotThrow(() ->
            firewall.getFirewalledRequest(
                request("/legacy/catalog/42")));

        safe.reset();
    }

    @Test
    void defaultRejectsDotSegments() {
        var firewall = new StrictHttpFirewall();

        assertThrows(RequestRejectedException.class, () ->
            firewall.getFirewalledRequest(
                request("/public/../admin")));
    }
}
```

**This is the regression baseline.** If after policy changes all default tests get altered or deleted, you lose the reference point showing how much the firewall was relaxed.

### 12.1. Constructing mocks accurately

Always set a valid HTTP method, `requestURI`, and `servletPath` matching your test target. No-arg `new MockHttpServletRequest()` can leave an empty method depending on Spring Test version, causing method rejections instead of URL tests.

### 12.2. Do not assert HTTP status in firewall unit tests

`getFirewalledRequest(...)` throws `RequestRejectedException` yet does not emit `400` because it receives no response. To test final status, wire `RequestRejectedHandler`/`FilterChainProxy` or run an HTTP server.

## 13. JUnit 5: testing the exact scope of a custom firewall

Using `ScopedMatrixFirewall` from section 7, write tests across host/method/path variations. Mocks must reflect the context root and Servlet path constraints of the example.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ScopedMatrixFirewallTest {

    private final ScopedMatrixFirewall firewall =
        new ScopedMatrixFirewall();

    private MockHttpServletRequest request(
            String method, String host, String uri) {

        var req = new MockHttpServletRequest(method, uri);
        req.setServerName(host);
        req.setContextPath("");
        req.setServletPath(uri);
        return req;
    }

    @Test
    void allowsOnlyTheReviewedLegacyCase() {
        var req = request(
            "GET", "legacy.example.test",
            "/legacy/catalog/42;color=red");

        var safe = assertDoesNotThrow(() ->
            firewall.getFirewalledRequest(req));
        safe.reset();
    }

    @Test
    void sameUriOnModernHostIsRejected() {
        var req = request(
            "GET", "app.example.test",
            "/legacy/catalog/42;color=red");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void postDoesNotEnterTheExceptionBranch() {
        var req = request(
            "POST", "legacy.example.test",
            "/legacy/catalog/42;color=red");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void semicolonOnAdminRouteIsStillRejected() {
        var req = request(
            "GET", "legacy.example.test",
            "/admin;mode=full/reports");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void encodedSemicolonDoesNotEnterTheExceptionBranch() {
        var req = request(
            "GET", "legacy.example.test",
            "/legacy/catalog/42%3Bcolor=red");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void unreviewedColorIsRejected() {
        var req = request(
            "GET", "legacy.example.test",
            "/legacy/catalog/42;color=green");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void traversalRemainsRejected() {
        var req = request(
            "GET", "legacy.example.test",
            "/legacy/catalog/42;color=red/../admin");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void unknownHostIsRejected() {
        var req = request(
            "GET", "attacker.example",
            "/health");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(req));
    }

    @Test
    void ordinaryModernRequestStillWorks() {
        var req = request(
            "GET", "app.example.test", "/health");

        var safe = assertDoesNotThrow(() ->
            firewall.getFirewalledRequest(req));
        safe.reset();
    }
}
```

**Important point:** these tests only prove **the decorator's logic on pre-built `MockHttpServletRequest` objects**. They **do not** prove the HTTP client/proxy/Tomcat exposes semicolon paths identically to the mock. If a real container strips semicolons from `servletPath`, the equality check will fail closed and the exception will not work; that is a signal to fix architecture/test assumptions, **not a reason to remove guards without review**.

### 13.1. Negative tests must outnumber positive tests

One test showing "legacy catalog returns HTTP 200" only proves you relaxed a rule; it says nothing about what else you exposed. For firewalls, cases covering:

- different hosts;
- different methods;
- different routes;
- encoded variants;
- dot segments;
- under-privileged users;
- missing CSRF tokens;

must be mandatory parts of the change.

### 13.2. Add tests for case sensitivity

HTTP method names are case-sensitive. If a client sends `get`, it must not be treated like `GET` in the method allowlist. DNS hosts are typically case-insensitive yet must be verified by edge/parsers before entering an exception branch.

## 14. Testing `FilterChainProxy`: rejected requests never run downstream

To verify the firewall is wired into the proxy, use an empty security chain **solely inside the test**.

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.util.matcher.AnyRequestMatcher;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ScopedFirewallProxyTest {

    private MockHttpServletRequest request(
            String host, String uri) {

        var req = new MockHttpServletRequest("GET", uri);
        req.setContextPath("");
        req.setServletPath(uri);
        req.setServerName(host);
        return req;
    }

    private FilterChainProxy proxy() {
        var chain = new DefaultSecurityFilterChain(
            AnyRequestMatcher.INSTANCE);

        var proxy = new FilterChainProxy(chain);
        proxy.setFirewall(new ScopedMatrixFirewall());
        proxy.setRequestRejectedHandler(
            new HttpStatusRequestRejectedHandler(400));
        return proxy;
    }

    @Test
    void disallowedRequestCannotReachApplicationChain()
            throws Exception {

        var reached = new AtomicBoolean(false);
        var response = new MockHttpServletResponse();

        proxy().doFilter(
            request("app.example.test",
                "/legacy/catalog/42;color=red"),
            response,
            (req, res) -> reached.set(true));

        assertEquals(400, response.getStatus());
        assertFalse(reached.get());
    }

    @Test
    void approvedLegacyCaseCanReachApplicationChain()
            throws Exception {

        var reached = new AtomicBoolean(false);
        var response = new MockHttpServletResponse();

        proxy().doFilter(
            request("legacy.example.test",
                "/legacy/catalog/42;color=red"),
            response,
            (req, res) -> reached.set(true));

        assertTrue(reached.get());
        assertEquals(200, response.getStatus());
    }
}
```

**Limitation:** a `DefaultSecurityFilterChain` with no filters only tests proxy/firewall coordination. Production requires authentication, authorization, CSRF/CORS, header writers, and route handlers. Never copy an empty chain into real configuration.

### 14.1. Why use `RequestRejectedHandler`?

`StrictHttpFirewall` throws `RequestRejectedException` on rejection. `FilterChainProxy` in current versions uses `HttpStatusRequestRejectedHandler` to emit `400` per configuration. This is a firewall-layer response, **not** an MVC controller response.

A custom handler returning JSON errors must still uphold the rule: **rejected requests must never proceed to business handlers**.

## 15. MockMvc: verifying the endpoint's full security contract

Suppose a test catalog app has an item-read endpoint and an admin endpoint. MockMvc's job is verifying routing/auth/CSRF/responses inside the Spring context, not replacing raw HTTP parsers.

### 15.1. Sample security configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class CatalogSecurityConfig {

    @Bean
    SecurityFilterChain securityChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/legacy/catalog/**")
                    .hasAuthority("catalog:read")
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

**Note:** with matrix variables, matchers may see a different path than business handlers depending on Servlet/MVC matching versions. This config shows intent only; before production, verify role/resource-level authorization when semicolons are present rather than assuming `/legacy/catalog/**` is inherently safe across all parsers.

### 15.2. Illustrative controller

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogController {

    @GetMapping("/legacy/catalog/{id}")
    String catalog(
            @PathVariable long id,
            @MatrixVariable(
                name = "color", required = false) String color) {

        // Demo returns metadata. Production must look up records by ID,
        // verify read permissions on the item, and validate allowed colors.
        return id + ":" + color;
    }
}
```

Without proper `@MatrixVariable` binding, MVC may not see `color` even when the firewall allowed semicolons. **Firewall allowance does not guarantee handler semantics**.

### 15.3. Illustrative MockMvc tests — dependent on setup

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CatalogSecurityRegressionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ordinaryUserCannotReachAdminRoute() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("reader").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void approvedReaderCanReadOrdinaryCatalogPath() throws Exception {
        mvc.perform(get("/legacy/catalog/42")
                .with(user("reader").authorities("catalog:read"))
                .with(req -> {
                    req.setServerName("legacy.example.test");
                    return req;
                }))
            .andExpect(status().isOk());
    }
}
```

This test represents a **regression template** inside a real app loading the catalog controller and an appropriate host-scoped firewall. Depending on the Spring Boot generation, `@AutoConfigureMockMvc`'s package may differ. When testing matrix-variable URLs, inspect `getRequestURI`/`getServletPath` built by MockMvc and match test setup to deployment; never "remove guards" in production just to make MockMvc pass.

### 15.4. Testing CSRF and state-changing methods

If the legacy service supports POST/PUT/PATCH/DELETE and uses cookie-session authentication, also test:

- Requests missing CSRF tokens are rejected per CSRF policy.
- Requests with valid tokens still require proper roles and resource permissions.
- URL exceptions **never** become a way to skip CSRF.
- Method override `_method` and filter ordering never alter the effective method after authorization.
- CORS preflight Origin/method/headers remain controlled separately.

Never fix a `403` by disabling `csrf` just because the URL firewall was relaxed.

## 16. Regression matrix: keep out-of-scope attack paths closed

This is a sample test suite for a **literal semicolon** exception on `GET /legacy/catalog/{id};color=red|blue`.

| Type | Request | Expectation |
| --- | --- | --- |
| **Positive** | GET catalog 42, red, legacy host | Passes firewall; handler and read permission govern. |
| **Positive** | GET catalog 42, blue, legacy host | Passes firewall; business checks color enum. |
| Negative scope | Same path on app host | Firewall rejects semicolon. |
| Negative method | POST same path on legacy host | Outside exception; rejected. |
| Negative route | GET `/admin;mode=debug` on legacy host | Still rejected. |
| Negative grammar | `color=green` | Still rejected if unapproved. |
| Negative encoding | `%3B` instead of literal `;` | Outside exception; rejected per policy. |
| Negative encoding | `%2F`, `%5C`, `%25` | Do not open additional encoded separators. |
| Negative traversal | `/../`, `/./` | Unnormalized paths cannot pass. |
| Negative duplicate | `//` or encoded double slash | Still governed by Strict defaults. |
| Negative casing | Method `get` | Not assumed equivalent to `GET`. |
| Negative hostname | Unknown Host | Rejected per host policy/edge. |
| Negative auth | USER lacking `catalog:read` | `403`/`401` per auth mechanism. |
| Negative tenant | User in tenant A reads tenant B record | Resource authorization denies. |
| Ordinary regression | `GET /health` on app host | Unaffected. |
| Ordinary regression | GET/HEAD on public assets | Follows normal app policy. |
| CSRF regression | Form POST missing token | Rejected when CSRF protection applies. |
| CORS regression | OPTIONS preflight from disallowed origin | CORS policy denies; do not widen origins. |
| Method regression | Unused TRACE/CONNECT/PROPFIND | Blocked at firewall/parser. |
| Session regression | Login/logout, cookie attributes, session fixation | No unintended behavior shift. |
| Header regression | CSP/HSTS/nosniff on 2xx/3xx/4xx | Measure real responses at response-emitting layer. |
| Error regression | Rejected URL via public gateway | Never reaches controller; status/headers per error owner. |

**Do not test only statuses**: verify whether the handler/controller ran, which resource was selected, whether the principal is authorized, whether response headers fit, and whether requests reach backend via the right host/path.

## 17. Testing authorization invariants

A URL firewall change can affect `SecurityFilterChain` selection. Maintain a negative test suite with **unauthorized users**.

### 17.1. Rules that must be stated explicitly

```text
/admin/**          -> ROLE_ADMIN
/legacy/catalog/** -> catalog:read
/**                -> denyAll
```

For multi-chain configurations, preserve the `denyAll` fallback. Never create a broad `permitAll` chain just to handle legacy URLs missed by older matchers.

### 17.2. Authorization is more than a route prefix

For instance, someone holding `catalog:read` scope still must not view every product if permissions are scoped by tenant/private SKU. The service must:

```java
CatalogItem item =
    catalogRepository.requireById(itemId);

if (!catalogPolicy.canRead(authentication, item)) {
    throw new AccessDeniedException(
        "Resource access denied");
}

return catalogService.render(item);
```

`CatalogItem`, `catalogPolicy`, and repository are illustrative app types. The invariant is checking permissions on the **server-resolved record**, not on raw paths clients can encode in multiple ways.

### 17.3. Parser mismatch makes "200 for admin" tests insufficient

When an ADMIN user is allowed to view an unusual path, a `200` test does not prove unprivileged users are blocked. Test with anonymous, USER, other tenants, and disallowed methods to ensure no bypass exists.

## 18. Real container testing: MockMvc is not an HTTP parser

`MockHttpServletRequest` lets tests assign URI/`servletPath` without passing through Tomcat/Jetty/Undertow's HTTP parser. For semicolons/encoded slashes, containers and reverse proxies may:

- Reject early with `400`.
- Preserve encoded representations.
- Partially decode or normalize.
- Strip path parameters from Servlet paths.
- Rewrite URIs before the backend.
- Differ between HTTP/1.1 and HTTP/2.

Hence a custom firewall condition relying on `requestURI.equals(servletPath)` in mocks can fail closed in production. That is why you must **verify against the exact connector/server** instead of guessing.

### 18.1. Comparing three URL states

| Measurement point | Values to record |
| --- | --- |
| Client | URL/request-target actually sent by the HTTP client. |
| Ingress upstream | Forwarded path, Host/SNI, and scheme. |
| Servlet | `getRequestURI()`, `getContextPath()`, `getServletPath()`, `getPathInfo()`. |
| Firewall | Chosen delegate; rejected or accepted (do not log sensitive data). |
| Security | Selected chain/matcher; principal/role. |
| MVC/service | Final handler and resource identity. |

**Record these values only in test environments with escaping and data minimization.** Raw URIs/headers can contain secrets or control characters; never enable full debug logging of all production traffic.

### 18.2. Test a valid request first

```bash
# Use only staging/systems you own or are authorized to test.
curl -sS -D - -o /dev/null \
  'https://legacy.staging.example.test/health'
```

Verify TLS/certificates, ingress routing, Host, and backend health before sending legacy URLs. `curl -I` sends HEAD; do not use HEAD outcomes to infer GET behavior when policies depend on method scope.

### 18.3. Send the approved case

```bash
curl -sS -D - -o /dev/null \
  'https://legacy.staging.example.test/legacy/catalog/42;color=red'
```

If HTTP `400` still occurs, **identify which layer emitted the error**. Do not turn on encoded slash/backslash/percent setters via trial-and-error until 400 disappears.

### 18.4. Controlled negative cases

```bash
# Run only in small numbers with explicit testing authorization.
curl -sS -D - -o /dev/null \
  'https://legacy.staging.example.test/admin;mode=debug'

curl --path-as-is -sS -D - -o /dev/null \
  'https://legacy.staging.example.test/legacy/catalog/42;color=red/../admin'
```

`--path-as-is` reduces client-side normalization in curl for certain paths, yet **does not guarantee** CDNs/gateways/containers preserve inputs untouched. Check edge logs and backend telemetry to see if requests even reached the firewall.

### 18.5. Comparing backend and public gateway properly

When direct backend access is permitted:

```bash
curl -sS -D - -o /dev/null \
  'http://127.0.0.1:8080/legacy/catalog/42;color=red' \
  -H 'Host: legacy.example.test'
```

Remember the public gateway may add `Forwarded`/`X-Forwarded-*`, alter scheme/Host, or rewrite context paths. The two checks are not strictly equivalent when those differ. Internal backend ports must never be exposed publicly.

## 19. Regressions across CORS, CSRF, sessions, and response headers

A URL firewall exception does not alter other policies directly, yet it can let requests reach downstream filters that never previously saw that representation.

### 19.1. CORS preflight

A browser may send:

```http
OPTIONS /legacy/catalog/42;color=red HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: GET
```

If the exception applies only to GET, OPTIONS with a semicolon will still be rejected by the firewall. That is not automatically a bug: verify whether the frontend genuinely issues cross-origin fetches to that URL.

If preflight support is needed, **explicitly specify OPTIONS as a separate case**, scoped narrowly, validating `Origin`, `Access-Control-Request-Method`, and allowed headers via CORS config rather than making `OPTIONS` or origins allow-all.

### 19.2. CSRF

If the legacy app uses session cookies and has form POSTs, CSRF protection must still apply per config. A GET URL relaxed for matrix variables is no reason to open POST or disable CSRF.

### 19.3. Session URL rewriting

Legacy Servlet apps sometimes use `;jsessionid=...`. Enabling semicolons globally on the firewall can inadvertently reopen URL session rewriting, exposing session IDs in URLs, logs, browser history, or referrers.

Prefer cookie-based session tracking with `Secure`, `HttpOnly`, and `SameSite` per threat model. If URL session rewriting is a specific requirement, review and test it separately; never accept it as a side effect of a catalog exception.

### 19.4. Security response headers

Headers like `Content-Security-Policy`, `Strict-Transport-Security`, and `X-Content-Type-Options` protect browsers at the response layer. They **do not replace URL parsing/authorization**.

Requests rejected by `StrictHttpFirewall` before `HeaderWriterFilter` may lack response headers emitted by the security chain. If the organization requires baseline headers even on edge/container errors, assign response policy ownership without letting proxy and app emit conflicting CSP/HSTS.

### 19.5. Cookies and domain isolation

When isolating exceptions by host, check whether cookie `Domain` and `Path` allow multiple subdomains to unintentionally share sessions. Host allowlists do not replace tenant/resource authorization or session fixation protection.

## 20. Observability and alerting during rollout

### 20.1. Which metrics should be measured?

| Metric | Meaning | How to avoid risk |
| --- | --- | --- |
| Firewall rejected requests | Count of requests rejected before business handlers. | Fixed/enum labels; never raw URIs. |
| Approved legacy-case requests | Actual traffic still relying on the exception. | Label `legacy_catalog`; never attach IDs. |
| HTTP 4xx/5xx per route | False positives or parser/handler errors. | Use low-cardinality route IDs. |
| Authorization denied | Detect permission regressions. | Never put principal/session data in tags. |
| CORS preflight failures | New browser integration issues. | Distinguish firewall, CORS, and upstream. |
| Latency/resource usage | Regex/predicate and parsing overhead. | Never call databases synchronously in firewall predicates. |
| Canary traffic and rollback triggers | Evaluate safe release. | Thresholds grounded in real baselines and SLAs, not fabricated numbers. |

### 20.2. Safe logging

`RequestRejectedException` messages can contain untrusted URLs/representations; request URIs/queries can contain tokens, encoded CRLF, or personal data.

Never write:

```java
// ANTI-PATTERN
log.warn("Rejected URI={}, cause={}",
    request.getRequestURI(), exception.getMessage());
```

without escaping/redaction and an explicit logging policy. For most production counters, log event type `firewall_rejected`, policy version, deployment ID, and a server-generated correlation ID.

### 20.3. Canarying per host/service

If the legacy deployment was separated, enable the exception on that service first, monitoring traffic and negative tests. If using a decorator inside one app, rolling deployments must ensure all instances share the exact same policy; otherwise requests may intermittently pass or reject depending on the load balancer.

A feature depending on an exception should use a **server-managed rollout flag** if appropriate, yet never let that flag become a client-supplied toggle disabling the firewall.

### 20.4. When to roll back?

Example triggers:

- Negative authorization cases unexpectedly start passing.
- Unexpected hosts/methods/routes enter the relaxed branch.
- Browser session/CSRF/CORS behavior degrades.
- Post-parse resource identity becomes inconsistent.
- Security chain behavior diverges across proxy/container versions.
- Rejecting layer cannot be identified and the team starts proposing unconditional rule relaxations.

Rollback means **reverting to default strict policy or isolating traffic**, not changing error bodies from 400 to 200.

## 21. Exception record template for review and retirement

You can document decisions using this format in an internal ticket/ADR (do not create extra files outside this lesson):

| Field | Example content |
| --- | --- |
| Exception ID | `FW-LEGACY-CATALOG-01` |
| Service/environment | `legacy-catalog`, staging then production |
| Owner | Catalog team; security reviewer |
| Business reason | Matrix-variable URLs from legacy clients |
| Allowed case | GET legacy host, exact numeric ID, `color=red|blue` |
| Explicitly rejected | Admin semicolons, encoded semicolon/slash, traversal, POST, unknown Host |
| Firewall change | Only `setAllowSemicolon(true)` on isolated service/delegate |
| Trust boundary | Validated Host/TLS/ingress; backend not public |
| Additional controls | Deny-by-default, resource-level authorization, CSRF/CORS/sessions |
| Evidence | Unit + MockMvc + real connector + public edge negative tests |
| Rollout | Canary + telemetry + config rollback |
| Review date | Concrete date decided by owner |
| End-of-life | Client migration and exception removal |

**This is a governance template**, not an instruction to create an extra YAML file in exercises. Workers and deployment teams should create only artifacts permitted by their workflow.

### 21.1. Retiring an expired exception

- Measure remaining traffic relying on the exception via privacy-safe metrics.
- Notify clients and provide the replacement URL contract.
- Disable the relaxed branch in staging and run full regressions.
- Run a production canary if feasible.
- Delete exception code/config and tests that existed only to permit it; **keep negative security tests** as a long-term invariant.
- Record rollback/cutover and owner sign-off.

An exception without a review date easily becomes a permanent weakening no one remembers the reason for.

## 22. Common design mistakes

### Mistake A — "We set `securityMatcher`, so the setter is scoped too"

Incorrect. `FilterChainProxy`'s `HttpFirewall` runs before chain selection. To scope, choose an independent topology or a security-reviewed custom firewall delegation.

### Mistake B — "Enabling semicolons makes only matrix variables work"

Relaxing semicolons can also affect session URL rewriting, path parameters, and how other routes interpret URLs. Test negative paths.

### Mistake C — "One HTTP 200 is proof enough"

HTTP 200 for GET catalog does not prove `/admin;...` stays rejected, under-privileged users are denied, or the gateway does not normalize traversal. A negative matrix is mandatory.

### Mistake D — "If we get a 400, disable another setter"

400s can originate from HTTP parsers/nginx/Tomcat/Servlet containers rather than the firewall. Identify the right layer before changing configuration.

### Mistake E — "Enable unsafe any-method so PROPFIND works"

Do not do that. Evaluate only the specific methods required by the WebDAV contract, ideally on a dedicated service, preserving authentication/authorization.

### Mistake F — "Select exceptions using a raw path prefix"

`startsWith("/legacy")` can match URLs outside the namespace. Before the firewall, raw URIs are unvalidated data; use explicit conditions and test parser/decoding behavior.

### Mistake G — "A trusted host means the user is authorized"

A valid host only identifies the target site; permissions on catalog/admin/tenant still require principal and resource-level policies.

### Mistake H — "MockMvc passes, so the proxy passes too"

MockMvc does not fully simulate HTTP/1.1/2 framing, encoded slashes, Host/SNI, or ingress rewrites. Test a real HTTP server.

### Mistake I — "With CSP/HSTS present, the path is safe"

CSP/HSTS protect browsers at the response layer; they do not replace path authorization.

### Mistake J — "Attach raw request URI to metric labels for tracing"

Clients can generate unbounded URIs, causing cardinality explosions and leaking secrets in metrics/logs. Use fixed/safe tags.

### Mistake K — "The decorator applies a relaxed rule, so it needs no review"

Delegate selection logic **is itself security-critical code**. It requires negative tests, a threat model, code review, and an owner just like the relaxed policy itself.

### Mistake L — "Add both Strict and Default to be extra safe"

Multiple firewall instances/decorators or multiple `FilterChainProxy` instances do not automatically make an app safer. Understand ordering and fail-closed semantics; avoid competing configurations.

## 23. Troubleshooting by symptom

| Symptom | Likely diagnosis | Action |
| --- | --- | --- |
| Semicolon rejected even for legacy case | Selector misses, container altered `servletPath`, or policy not loaded | Measure real path fields and runtime firewall instance. |
| Semicolon accepted under `/admin/**` | Global exception or overly broad selector match | Roll back/tighten scope; run negative auth tests immediately. |
| Same URL passes on backend yet fails publicly | Proxy/parser differs | Check edge URL decoding, forwarding, and Host. |
| POST also passes on legacy route | Selector lacks method constraint or firewall relaxed globally | Restrict methods; test CSRF/authorization. |
| `%3B` passes despite being unapproved | Ambiguous regex/decoding selector | Separate raw vs. parsed paths; block encoded variants. |
| `%2F` fails after enabling semicolons | Encoded slash is a separate rule | Expected if outside exception; do not relax blindly. |
| Browser CORS error on legacy GET | OPTIONS preflight/Origin policy | Design dedicated preflight handling; never use arbitrary CORS wildcards. |
| Session login behavior changes | Cookie/domain/path or `;jsessionid` | Check session tracking and reverse proxy. |
| `400` lacks CSP/HSTS | Error emitted before `HeaderWriterFilter` | Identify response-emitting layer. |
| User without role reads resource | Matcher rule or business authorization flaw | Prioritize rollback, fix policy, and add negative tests. |
| JUnit passes yet HTTP server rejects semicolons | HTTP parser refuses to forward that representation | Do not strip selector guards; adjust API/topology. |
| Intermittently passes/fails under load balancing | Policy/config drift across instances | Synchronize rollout/config; verify versions. |
| Unknown host accepted | Ingress/`allowedHostnames` unrestricted | Configure trusted virtual hosts and backend policy. |
| Metrics spike after release | False positives or scanning | Classify by layer, reduce cardinality, compare baseline. |
| Legacy feature migrated yet exception remains | Missing expiration/owner | Retire the rule and retain negative regression tests. |

### Nine-step diagnostic process

1. Record the exact request use case and relevant security invariants.
2. Check whether the client encoded/normalized before sending.
3. Check whether edge/Servlet parsers rewrote or rejected before Java.
4. Confirm which `HttpFirewall` instance `FilterChainProxy` uses.
5. Verify **the exception selection condition**, not just setters on the delegate.
6. Verify the selected `SecurityFilterChain`, CSRF/CORS/auth rules.
7. Verify the MVC parser and resource identity used by the service.
8. Run positive/negative regressions across mocks, server, and public edge.
9. Keep the smallest change with owner/expiry/rollback, or revert to Strict.

## 24. Reactive/WebFlux: similar principles, different APIs

The **SPRING_SECURITY_HTTP_PROTECTION** module covers both Servlet and Reactive. This lesson covers Servlet's `StrictHttpFirewall`, `HttpFirewall`, and `FilterChainProxy`.

| Component | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Firewall | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Rejection | `RequestRejectedException` | Reactive rejection API per version |
| Testing | `MockHttpServletRequest`, MockMvc, Servlet HTTP server | `MockServerWebExchange`, WebTestClient, Reactive HTTP server |

`StrictServerWebExchangeFirewall` provides corresponding methods to govern semicolons and HTTP methods in modern versions, yet uses Reactive request abstractions and lifecycles differing from Servlet. **Never port `ScopedMatrixFirewall implements HttpFirewall` to Reactive**. When a WebFlux exception is needed, prefer service isolation, check the `ServerWebExchangeFirewall` API, and test with real Reactor Netty/gateways.

### 24.1. WebTestClient tests do not replace the parser

`WebTestClient` with mock exchanges does not reproduce all HTTP server normalization/HTTP/2 framing behaviors. An encoded-slash path accepted by mocks may be rejected by Reactor Netty or the public gateway. Route/resource authorization logic still requires independent tests.

## 25. Practice exercises

### Exercise 1 — Enabling semicolons globally

A team enables `setAllowSemicolon(true)` on the shared firewall bean thinking only `@GetMapping("/legacy/**")` will receive semicolons.

**Guided answer:** the setter applies to the instance used by `FilterChainProxy` before chain selection. Isolate the service or design a reviewed custom selector; test `/admin;...` and fallback routes.

### Exercise 2 — GET-only exception

GET catalog matrix variables work; POST to the same URL is rejected.

**Answer:** consistent with the example policy. If the product genuinely needs POST, establish dedicated use-case/CSRF/auth tests rather than opening POST just for "REST completeness".

### Exercise 3 — Encoded semicolon differs from literal semicolon

`/legacy/catalog/42%3Bcolor=red` is blocked even though literal `;` is permitted.

**Answer:** this reflects an explicit scope choice. Never decode extra passes or open encoded semicolons without proving consistency across all layers.

### Exercise 4 — Spoofed Host

An Internet client sends `Host: legacy.example.test` directly and reaches the exception branch.

**Answer:** if the same backend allows direct access, client-supplied Hosts can pick the delegate. Enforce ingress host validation, TLS/SNI, network isolation, and service policies. Host checks do not replace authentication/authorization.

### Exercise 5 — Container strips path parameters

In MockMvc, `requestURI == servletPath`; on real Tomcat setups, `servletPath` is processed differently and the selector fails closed.

**Answer:** the test exposed a flawed servlet-mapping assumption. Never remove equality guards unconditionally; redesign scope or isolate services, and test through the real connector.

### Exercise 6 — Switching to `DefaultHttpFirewall`

A developer switches from Strict to Default because the semicolon URL starts working.

**Answer:** that widens the security surface far beyond relaxing one rule; audit matchers, reset, authorization, parser/container, negative tests, and the threat model.

### Exercise 7 — Unknown method

A WebDAV endpoint needs `PROPFIND`, and the team enables `setUnsafeAllowAnyHttpMethod(true)`.

**Answer:** do not do that; pick an explicit allowed-method list, isolate the service, and test unexpected methods too.

### Exercise 8 — URL session ID

After enabling semicolons, `;jsessionid` starts appearing in logs and public URLs.

**Answer:** risks leaking session IDs via URLs; prefer cookie-only session tracking, audit Servlet/ingress configs, and tighten exception scope.

### Exercise 9 — CSRF 403

A cookie-session POST on a normal URL returns `403` after releasing the GET exception.

**Answer:** likely `CsrfFilter`/auth, not the URL firewall. Keep CSRF aligned with the auth model and test separately.

### Exercise 10 — CORS preflight

Frontend fetches to the GET matrix URL trigger OPTIONS requests that get blocked.

**Answer:** confirm cross-origin needs, configure a reviewed OPTIONS preflight path policy, and avoid relaxing all methods/origins by default.

### Exercise 11 — Admin route exposed

A USER account accesses `/admin/reports` after the team changes URL routing.

**Answer:** this is a severe regression; roll back, compare chain matchers vs. handler/resource identity, and add negative authorization tests.

### Exercise 12 — Static frontend caching

The CDN treats two URLs containing `;` as one cache key while the backend treats them differently.

**Answer:** cache poisoning/representation mismatch; align cache policies with routing and never publicly cache private tenant responses.

### Exercise 13 — Unit tests pass, production does not

`ScopedMatrixFirewallTest` passes all cases yet public HTTP still returns `400`.

**Answer:** the gateway/container may reject before Spring; inspect correlation IDs/edge logs rather than guessing firewall relaxations.

### Exercise 14 — Metrics using URIs as labels

A team puts every rejected raw URL into Prometheus labels.

**Answer:** attackers can create unbounded cardinality and leak data in logs/metrics. Use fixed labels or server-managed normalized route IDs.

### Exercise 15 — Unbounded exception

Years later, legacy clients have migrated URLs yet `setAllowSemicolon(true)` remains enabled.

**Answer:** assign an owner, expiry, traffic measurement, toggle-off test, and remove the policy. Retain negative regressions.

### Exercise 16 — HSTS/CSP present yet wrong permissions

Responses include HSTS/CSP, yet an unauthorized user reads another tenant's resource.

**Answer:** browser headers do not replace resource-level authorization or consistent URL parsing. Verify record ownership.

### Exercise 17 — Adding a new color to the route

Business adds `color=green` to the catalog contract.

**Answer:** update matcher grammar, domain enum/handler, and regressions through the review process; never switch to `.*` regexes to "avoid future updates".

### Exercise 18 — Testing only 200

A PR only adds a test asserting `GET /legacy/catalog/42;color=red` returns 200.

**Answer:** insufficient. Negative host/method/path/encoding/traversal/role/CSRF/CORS tests and public edge verification are mandatory.

## 26. Production checklist

1. **Define the exception with a concrete request grammar**: host, method, path, input representation.
2. **Document business reason, owner, security reviewer, and retirement date**.
3. **Prefer fixing client/URL contracts** before relaxing the firewall.
4. **Prefer isolating services/virtual hosts** when legacy features need different policies.
5. **Remember `HttpFirewall` runs before `SecurityFilterChain` selection**, not scoped automatically by `securityMatcher`.
6. **Never use post-authorization controller filters to rewrite URLs**.
7. **Never use `setUnsafeAllowAnyHttpMethod(true)` just to support one method**.
8. **Enable only the specific setter truly required**, never turning on rules in bulk.
9. **Never treat `DefaultHttpFirewall` as an absolute safe sanitizer**.
10. **If using a custom decorator, select delegates fail-closed**, never using loose raw path prefixes.
11. **Verify Host/Forwarded trust at ingress**, never trusting client-supplied origin identities.
12. **Do not assume Mock Servlet paths equal real server paths**; measure URI fields per connector.
13. **Never decode URLs multiple times after security matching**.
14. **Ensure matchers and business logic share the same resource identity**.
15. **Keep deny-by-default fallbacks and object-level authorization**.
16. **Test anonymous, under-privileged, cross-tenant, and malicious variations**.
17. **Test positive cases and at least negative host/method/route/encoding/path cases**.
18. **Test that `TRACE`, encoded slash/backslash/percent, and dot segments remain blocked**.
19. **Keep CSRF and CORS policies intact**, including OPTIONS preflights when required.
20. **Keep cookie/session tracking intact, avoiding URL session leakage**.
21. **Test 2xx/3xx/4xx response headers on public HTTPS** when CSP/HSTS are required.
22. **Separate firewall unit, proxy, MockMvc, and real HTTP tests**.
23. **Use low-cardinality metric tags; never log raw URIs/secrets**.
24. **Deploy canary/rolling updates consistently across instances**.
25. **Never rely on HTTP `400` alone to pinpoint the rejecting layer**.
26. **Define clear rollback triggers if negative tests/authorization invariants fail**.
27. **Compare Servlet and Reactive APIs; never use Servlet `HttpFirewall` for WebFlux**.
28. **Re-review policies after proxy/container/Spring Security upgrades**.
29. **Keep negative tests after retiring an exception** to prevent bypass regressions.
30. **Treat firewall exceptions as security-boundary changes, not mere compatibility flags**.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Javadoc — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Javadoc — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security Javadoc — FilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security Javadoc — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Javadoc — HttpStatusRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpStatusRequestRejectedHandler.html)
- [Spring Security Source — StrictHttpFirewall.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/firewall/StrictHttpFirewall.java)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Framework Reference — MVC Path Matching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [NGINX — Request Processing](https://nginx.org/en/docs/http/request_processing.html)
