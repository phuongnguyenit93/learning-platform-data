# Firewall Rejects Valid Client Paths or Headers

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session; testing Servlet/Reactive scenarios and diagnosing security conflicts during deployment.  
> **Learning Task:** Identify why a request that looks valid to the client or business logic is rejected by the firewall; distinguish between **Servlet `StrictHttpFirewall`** and **Reactive `StrictServerWebExchangeFirewall`**; reproduce safely, gather evidence, fix on the client/proxy side when possible, and relax policy only within narrow limits with regression tests.

A user has the URL `/orders/AB%2F2026`, an SPA sends a `User-Agent` header from a special device, or a reverse proxy turns the path into `/api//v1/orders`. The backend has a matching controller, yet returns `400` before entering the controller. From the client's perspective, the URL may look like a "valid path"; from the firewall's perspective, that string may contain **an unnormalized representation, dangerous encoded characters, or headers that violate security boundaries**.

**Key takeaway:** *"Intentionally sent by the client" does not mean "safe for Spring Security to accept."* When multiple components decode or normalize differently, an attacker can exploit the discrepancy to bypass `requestMatchers`, the HTTP firewall, path mapping, or the reverse proxy. Therefore, the default approach is to **find what is distorting the request and fix the representation at the boundary**, rather than turning off the firewall.

## 1. Objectives and Diagnostic Scope

After this lesson, learners can:

1. Recognize the signatures of `RequestRejectedException` and `ServerExchangeRejectedException`, distinguishing them from `401`, `403`, `404`, `405`, CSRF/CORS errors, container request parser errors, and WAF/gateway rejections.
2. Understand the request path before the controller: client → CDN/WAF → reverse proxy → servlet container/Netty → security firewall → filter chain → authorization → handler/controller.
3. Explain URL rejection cases: path traversal, `;`, `%2F`, `%5C`, `%25`, `%00`, `//`, CR/LF, encoded dots, and inconsistent normalization.
4. Identify HTTP methods outside the allowlist; header/parameter names or values containing control characters, undefined Unicode characters, or invalid encoding; and distinguish header errors at the proxy, HTTP parser, and firewall.
5. Reproduce issues using `MockHttpServletRequest`/`StrictHttpFirewall`, `MockMvc`, `StrictServerWebExchangeFirewall`/`MockServerWebExchange`, `WebTestClient`, and HTTP integration tests through the actual reverse proxy.
6. **Selectively** customize `setAllowSemicolon`, `setAllowedHttpMethods`, and `setAllowedHeaderValues`/`setAllowedHeaderNames` once reviewed and paired with negative tests.
7. Avoid putting sensitive raw URLs, `Cookie`, `Authorization`, PII, or header injection payloads in logs; record reason codes/metrics and keep HTTP 4xx responses consistent.

**Version note:** `StrictHttpFirewall` and `HttpFirewall` belong to Spring Security Servlet. `StrictServerWebExchangeFirewall`, `ServerWebExchangeFirewall`, and `ServerExchangeRejectedException` apply to WebFlux starting in Spring Security **6.4 and later**. For version 6.3 or earlier, do not blindly copy modern Reactive firewall APIs; check the BOM and Javadoc for the deployed version.

## 2. Where Does the Firewall Sit in the Request Processing Path?

```mermaid
flowchart TD
    A["Browser/mobile/SDK"] --> B["CDN / WAF / API Gateway"]
    B --> C["Reverse proxy / ingress"]
    C --> D["HTTP parser: Tomcat/Jetty/Undertow or Netty"]
    D --> E{"Spring Security firewall"}
    E -- "Reject suspicious path/method/header" --> F["Request rejected handler -> 4xx"]
    E -- "Accept / wrap" --> G["Security filter chain"]
    G --> H{"Authentication/CSRF/Authorization"}
    H -- "Deny" --> I["401 / 403 / redirect"]
    H -- "Allow" --> J["Handler mapping/controller"]
    J --> K["Application response"]
```

**Servlet:** `FilterChainProxy` uses `HttpFirewall` to inspect and wrap `HttpServletRequest` before selecting/running security filters. `StrictHttpFirewall` is typically used by default. When rejecting, it throws `RequestRejectedException`, which is handled by `RequestRejectedHandler` (the modern default configuration is usually `HttpStatusRequestRejectedHandler` returning `400`).

**Reactive:** `WebFilterChainProxy` uses `ServerWebExchangeFirewall` to inspect `ServerWebExchange` before running `SecurityWebFilterChain`. `StrictServerWebExchangeFirewall` emits `ServerExchangeRejectedException`; `ServerExchangeRejectedHandler` (default `HttpStatusExchangeRejectedHandler`) returns **400** in modern deployments.

**Layers before Spring that can reject earlier:**

- CDN/WAF blocks URLs that look like SQLi/traversal or headers outside its policy.
- Ingress/proxy normalizes `//`, decodes `%2F`, or modifies `Host`/`X-Forwarded-*`.
- Tomcat/Jetty/Netty HTTP parser rejects malformed request lines/headers.
- API gateway does not support a new HTTP verb or enforces header size limits.

Therefore, **seeing status `400` alone does not prove Spring Security's firewall is the culprit**.

### 2.1. Symptom-Based Diagnostic Table

| Observed result | Where might it occur? | Evidence to look for |
| --- | --- | --- |
| `400` with `RequestRejectedException` in a Servlet app | `StrictHttpFirewall` / `FilterChainProxy` | Exception class log, reason code, request ID, redacted raw path. |
| `400` with `ServerExchangeRejectedException` in WebFlux | `StrictServerWebExchangeFirewall` | Reactive rejection handler/metric, filtered path/method/headers. |
| `400` with **no request trace** in the app | CDN/WAF, proxy, container parser, network | Edge logs, gateway request ID, HTTP parser error, status from each hop. |
| `401` | Missing/expired/invalid authentication | `AuthenticationEntryPoint` or `ServerAuthenticationEntryPoint`. |
| `403` | CSRF failure, missing permissions, CORS policy, other access denied | `AccessDeniedHandler`/`CsrfFilter` and the corresponding policy. |
| `404` | No matching mapping or policy intentionally returning 404 | Check handler mapping and firewall rejected handler status if customized. |
| `405` | Mapping/controller does not support the method | HTTP method restriction in MVC/WebFlux, **distinct from** the firewall allowlist. |
| `431` / `400` header too large | Proxy/container/header size limit | Gateway/container configuration and header byte count. |

Do not write a `@ControllerAdvice` exception handler expecting to catch all rejections: the firewall can reject **before `DispatcherServlet`/handler mapping**. Use `RequestRejectedHandler` in Servlet and `ServerExchangeRejectedHandler` in WebFlux at the proper layer.

### 2.2. Example HTTP Request Considered Valid by the Client

```http
GET /api/invoices/AB%2F2026 HTTP/1.1
Host: app.example.test
Accept: application/json
User-Agent: ExampleMobileClient/1.0
```

The client treats `AB/2026` as an invoice code **containing a slash**, encoding it as `AB%2F2026` inside a single path segment. However, if Spring Security, the proxy, and handler mapping disagree on decoding `%2F`, the same request can be interpreted as **one segment** or **two segments**, altering authorization rules.

**Better fix:** pass the invoice code via an **encoded query parameter**, use a path-safe opaque ID, or design a canonical code containing only unambiguous URL path characters. Do not enable `setAllowUrlEncodedSlash(true)` across the entire application just for one ID format.

## 3. Why Are "RFC-Valid" URLs Still Rejected by StrictHttpFirewall?

HTTP URL syntax may allow multiple representations; **security, however, requires a single consistent interpretation across all layers**. Different representations of one URL can cause **path traversal, authorization bypass, parser differentials, or request-smuggling-like ambiguity** if hops decode/normalize inconsistently.

`StrictHttpFirewall` rejects unnormalized URLs and certain dangerous characters/sequences under its default policy. Some cases have configuration setters, but **there is no safe flag to completely disable normalization checks** in the Strict firewall. Spring Security specifically warns that switching to `DefaultHttpFirewall` or normalizing before the firewall can be fragile and weaken security guarantees.

### 3.1. URL Representations to Distinguish

| Example request-target | Why suspicious/unacceptable | Preferred fix |
| --- | --- | --- |
| `/api//orders` | Duplicate slash; two layers may normalize differently. | Client/proxy produces a single canonical `/api/orders` path. |
| `/a/../admin` | Dot-segment traversal; can skew routing/authorization. | Canonicalize at client/trusted edge and reject anomalies; do not accept raw traversal. |
| `/a/%2e%2e/admin` | Encoded dots can turn into traversal after decoding. | Do not allow encoded periods on sensitive routes; change path format. |
| `/download/a%2Fb` | Encoded slash changes the number of path segments. | Move the ID to a query parameter or opaque path-safe reference. |
| `/path%5cadmin` | Encoded backslash; some stacks treat it as a separator. | Do not use backslashes in paths; reject. |
| `/app;v=2/page` | Semicolon/path parameters, matrix variables/`jsessionid`. | Prefer query/headers; enable semicolon only if genuinely needed. |
| `/x%252Fy` | Encoded percent; can cause **double decoding**. | Standardize encoding at the source; strictly decode once explicitly. |
| `/foo%00bar` | Null byte can break parsers/native layers. | Reject; do not allow NUL. |
| `/api%0d%0aX-Test:1` | CR/LF can create ambiguity/injection. | Reject; do not allow CR/LF. |
| Path containing unencoded literal Unicode chars in request URI | Depends on client/proxy/container; Strict requires printable ASCII URIs at this layer. | Percent-encode UTF-8 once per URI standards; avoid double encoding. |

**Do not "decode until no `%` remains."** Repeated double decoding can turn a blocked string into path traversal or a separator. Layers must have an explicit contract: **where canonicalization occurs, whether it happens once, under which charset, and how policies inspect both encoded and decoded forms**.

### 3.2. Inconsistent Path, Query String, Path Parameters, and contextPath

Servlet exposes these values:

```text
requestURI = /store/api/orders/AB%2F2026    (does not include query string)
contextPath = /store
servletPath = /api/orders/AB/2026            (may be decoded by the container)
pathInfo    = (depends on mapping)
queryString = page=1
```

This is only an example of **discrepancies that can occur**; exact values depend on servlet mapping and container. `getRequestURI()` does not include `?` or the query string; `servletPath` and `pathInfo` may already be decoded. Spring Security evaluates application-scoped paths to match rules; when requests are rewritten at a proxy, the full context cannot always be inferred from `request.getRequestURL()`.

If an access rule matches `/admin/**` while the proxy/container and Spring Security interpret the encoded path differently, real traffic could reach `/admin` even though the security matcher evaluated a different path. **Keep `FilterChainProxy`/`WebFilterChainProxy` and defense-in-depth method security**; do not remove the firewall just to "make the URL work."

## 4. Distinguishing URL Rejections, Header Rejections, and HTTP Method Rejections

```mermaid
flowchart TD
    A["Client request fails"] --> B{"Did app receive request?"}
    B -- "No" --> C["WAF / proxy / HTTP parser"]
    B -- "Yes" --> D{"RequestRejectedException / ServerExchangeRejectedException?"}
    D -- "No" --> E["Auth/CSRF/CORS/route/other parser"]
    D -- "Yes" --> F{"Exception reason?"}
    F -- "URL / normalization" --> G["Compare raw path and routed path; canonicalize at source"]
    F -- "Method" --> H["Client method vs allowed methods; add only needed method"]
    F -- "Header / parameter" --> I["Name/value and encoding; check control chars"]
    F -- "Host" --> J["Host allowlist, trusted proxy, and forward headers"]
    G --> K["Positive + malicious negative regression"]
    H --> K
    I --> K
    J --> K
```

**Default HTTP method allowlist** of `StrictHttpFirewall`/`StrictServerWebExchangeFirewall` in Spring Security documentation includes `DELETE`, `GET`, `HEAD`, `OPTIONS`, `PATCH`, `POST`, and `PUT`. If a client sends `PROPFIND`, `MKCOL`, or a custom HTTP method, the firewall can reject it before the controller. Do **not** call `setUnsafeAllowAnyHttpMethod(true)` as a first resort — it disables all method checking and opens verb tampering/XST risks.

**Header and parameter validation** typically checks for ISO control characters or undefined Unicode code points. A `User-Agent`/`Referer` from a device or SDK may pass through a proxy/container as a string Spring considers invalid; having Unicode characters in a header does not automatically mean it is blocked across every version or browser. Verify the **bytes and decoding behavior**, the rejected character class, and the actual request on the wire.

**Host validation** can come from app-configured `setAllowedHostnames(...)` or another gateway/host policy. If `Host` is rejected, verify trusted hosts, forwarded headers, and virtual hosts; do not relax `allowedHostnames` to `true` in multi-tenant deployments.

### 4.1. RequestRejectedException vs BadCredentialsException

| Exception / handler | What is checked? | Does it reach authentication? |
| --- | --- | --- |
| `RequestRejectedException` (Servlet) | Firewall request-target/method/headers/host. | May **not yet reach authentication filters**. |
| `ServerExchangeRejectedException` (Reactive) | Reactive firewall. | May **not yet reach authentication web filters**. |
| `AuthenticationException` | Credentials/session/token identity. | Yes. |
| `AccessDeniedException` | Permissions or CSRF on access denied. | Usually already passed the firewall. |
| Handler method type/conversion error | Request mapping/argument validation. | After firewall/routing. |

Do not route firewall rejections through `AuthenticationEntryPoint` as `401 Unauthorized`: it is a request representation error, not necessarily an unauthenticated user. And never echo the raw exception message back to the client, because it may reflect untrusted URL/header data.

## 5. Repeatable Investigation Workflow in Production

A support ticket saying "Android SDK calls `/api/items/a%2Fb` and gets 400, while Postman works" is **not enough**. You need a credential-free *minimum reproducible request*:

| Information | Collect | Do NOT collect |
| --- | --- | --- |
| Route | Template like `GET /api/items/{id}`; reason code/encoding class. | Full URL with tokens, user IDs, or PII. |
| Client | Browser/SDK version, OS, HTTP/1.1 vs HTTP/2, path encoder. | Raw session cookie, `Authorization`, API key. |
| Request target | Path pattern with dummy ID, encode count, `%2F`/`;`/`//`. | Full query string containing customer data. |
| Header | Suspect header name, problematic char class, byte count, charset. | Verbatim header values such as Bearer tokens. |
| Infrastructure | Edge request ID, ingress rules, rewrites, servlet container, Spring Security version. | WAF credentials, reverse proxy secrets. |
| Outcome | Status and exception/layer type; whether controller executed. | Stack traces returned to client, raw untrusted payloads. |

### 5.1. Eight-Step Runbook

1. **Create a safe test request**: replace real IDs with `a%2Fb` or a harmless dummy value while preserving encoding, method, and host. For CR/LF/traversal, use **authorized test environments only**, never third-party systems.
2. **Identify the hop returning 400**: client → CDN → ingress → container → Spring. Compare response headers, edge error codes, and correlated request IDs across systems.
3. **Check for a security exception class**: `RequestRejectedException` or `ServerExchangeRejectedException`. If absent, analyze the parser/container/WAF first.
4. **Compare two nearly identical requests**: a canonical path that succeeds and the rejected path; vary **only one factor** (encoded slash, semicolon, method, header value).
5. **Inspect raw vs decoded vs routed**: does the proxy decode/re-encode? In what mode does the servlet container allow encoded slashes? Is `ForwardedHeaderFilter` applied only from trusted proxies?
6. **Choose the lowest-risk fix**: fix the client/SDK to emit a canonical URL, change the ID format/query parameter; fix proxy rewrites; only as a last resort consider adjusting a firewall predicate/flag.
7. **Write positive and negative tests** for the same representation class; the fix must not make `/admin%2F...` or traversal an authorization bypass.
8. **Controlled rollout**: canary deployment, rejection-count dashboards, metrics by reason, rollback plan, and security review approval for any relaxation.

### 5.2. Layer-by-Layer Evidence Flow

```mermaid
flowchart LR
    A["Client logs: request id + shape"] --> B["CDN/WAF logs: blocked?"]
    B --> C["Ingress/proxy: rewritten request-target?"]
    C --> D["Container logs: parsed HTTP?"]
    D --> E["Security rejected handler: class/reason"]
    E --> F["Controller trace if request passed"]
```

If the exception happens **before the controller**, setting a breakpoint in the controller or editing `@RequestMapping` will not help. If Spring Security **never sees the request** because Tomcat or the WAF rejected it earlier, a custom `StrictHttpFirewall` bean will have no effect either.

### 5.3. Using One Request ID Across Hops

Generate the correlation ID at the trusted edge or tracing infrastructure. Never trust an arbitrary `X-Request-ID` header from the Internet as a principal or unique lookup key; enforce format and length bounds. Log in a structured format:

```text
security.event=firewall_rejection
request.id=2c8d...          # System-generated ID; no session secrets
stack=servlet
component=StrictHttpFirewall
reason=ENCODED_SLASH        # Categorized by reviewed instrumentation
method=GET
route.template=/api/items/{id}
http.status=400
```

**This is an illustrative log schema**, not fields automatically emitted by Spring Security. When an exception message contains a raw path/header, avoid logging it verbatim; if forensic analysis is needed, use a restricted-access channel with short retention while still redacting sensitive values.

## 6. Fix the Request at the Source First: Canonical URLs and Headers

**Case 1 — ID containing a slash:** Instead of `GET /api/invoices/AB%2F2026`, pick one of these explicit contracts:

```http
# Use a single-encoded query parameter:
GET /api/invoices?code=AB%2F2026 HTTP/1.1
Host: app.example.test

# Or use a path-safe identifier and store the original code in the server record:
GET /api/invoices/inv_8f2a HTTP/1.1
Host: app.example.test
```

The URL path is now canonical. `%2F` in a query parameter **does not have the same separator semantics** as in a path segment, though you still need input validation, length limits, and domain/database injection protections. URL query strings can be logged; **never put secrets in query parameters**.

**Case 2 — Matrix variables/semicolon:** A client sends `/products;color=red/42` purely due to a legacy convention. If the new API does not need matrix variables, switch to:

```http
GET /products/42?color=red HTTP/1.1
Host: app.example.test
```

If matrix variables must stay, evaluate whether **security matchers and Spring MVC handler mapping see the exact same path and tenant permissions** after enabling semicolons; do not treat it as merely a style choice.

**Case 3 — Double slash or dot segments:** Fix `Base URL + relative path` concatenation in the SDK:

```text
Base URL:  https://api.example.test/
Path:      /v1/orders
Wrong:     https://api.example.test//v1/orders
Canonical: https://api.example.test/v1/orders
```

**Do not** build URLs by ad-hoc string concatenation followed by multiple decode/re-encode passes. Use a proper URI builder (Java `UriComponentsBuilder`, `WebClient.UriBuilder`, JS `URL`), check path-segment vs path-string semantics, and unit-test serialized URIs.

### 6.1. Java Client Using a URI Builder with Query Parameter

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

class InvoiceUris {
    static URI lookup(String code) {
        // Use a placeholder so the URI builder encodes the parameter value.
        // Do not place code inside a path segment.
        return UriComponentsBuilder
            .fromUriString("https://api.example.test/api/invoices")
            .queryParam("code", "{code}")
            .encode()
            .buildAndExpand(code)
            .toUri();
    }
}
```

With input `AB/2026`, the query output contains the corresponding safe representation; the SDK and server should agree on charset and encoding rules. **Do not double-encode** values that were already percent-encoded; API consumers should pass the **raw unencoded value** into the builder.

### 6.2. Unicode: Distinguishing Paths from Headers

```text
Product name: "Cà phê"
Path slug (if truly needed): UTF-8 percent-encode per segment.
Header X-Display-Name: Unicode support varies by spec/HTTP stack.
UTF-8 JSON request body: better suited for complex metadata.
```

Paths should use single UTF-8 percent-encoding; for arbitrary text in headers, prefer a **JSON body** or spec-defined header encoding mechanisms (such as header parameters with dedicated formats) rather than stuffing arbitrary Unicode strings or control characters into HTTP headers. Never treat "valid in business logic" from an SDK as proof that a header has a valid wire representation across all proxies and containers.

## 7. Servlet: Keep Default StrictHttpFirewall

Spring Security configuration should retain the standard firewall, CSRF, and authorization:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DefaultServletProtection {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This is the **baseline**. `SecurityFilterChain` does not solely govern all firewall rules; `FilterChainProxy` owns `HttpFirewall`. If the app has multiple `SecurityFilterChain` beans, the firewall still inspects requests before chain selection. `permitAll()` only removes the authentication requirement for a route; it does **not** make suspicious URLs pass the Strict firewall.

### 7.1. Selectively Customizing Semicolon for Matrix Variables

If business logic genuinely uses **Spring MVC matrix variables** and the security team has reviewed path matching:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class MatrixVariableFirewallConfig {

    @Bean
    StrictHttpFirewall strictHttpFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowSemicolon(true); // Only when a real use case exists.
        return firewall;
    }
}
```

The Spring Security reference documents a similar `StrictHttpFirewall` bean example. **Do not enable this flag merely because requests contain legacy `;jsessionid`**; URL rewriting that puts session IDs in the path hurts security and risks leaking IDs in logs/referrers. Prefer session cookies with `HttpOnly; Secure; SameSite`.

**After enabling semicolons**, test at minimum:

- `/products/42;color=red` is handled by the valid controller.
- `/admin;foo=1/users` does **not** fall outside `/admin/**` protection rules.
- `/public;foo=1/../admin` or traversal is still rejected.
- Container/proxy and MVC path matchers do not produce two different interpretations.
- No session ID appears in URLs or logs.

### 7.2. Allowed HTTP Methods: Open Only One Justified Method

If a properly authenticated WebDAV endpoint genuinely requires `PROPFIND`, you can allow a specific **method** via `setAllowedHttpMethods`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class WebDavMethodFirewallConfig {

    @Bean
    StrictHttpFirewall strictHttpFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHttpMethods(List.of(
            "GET", "HEAD", "OPTIONS", "POST", "PUT",
            "PATCH", "DELETE", "PROPFIND"));
        return firewall;
    }
}
```

This is an **alternative** to the bean in section 7.1; do not declare two `StrictHttpFirewall` beans expecting Spring Security to merge their policies. **The firewall method allowlist applies to the entire `FilterChainProxy`**, not only the WebDAV route. You must:

1. Add `HttpSecurity`/method-security rules blocking `PROPFIND` on other routes.
2. Check CSRF matchers if the method mutates state, and CORS preflight if called from a browser.
3. Keep `TRACE`/`TRACK` disabled unless there is an extraordinarily specific security analysis; normally they should remain blocked.

**Do not use `setUnsafeAllowAnyHttpMethod(true)`** as a quick fix for a client using a non-standard method: it disables all firewall method validation and opens HTTP verb tampering.

### 7.3. Encoded Slash: Last Resort After Reviewing the Full Path

```java
// HIGH-RISK configuration snippet only, NOT a production recommendation.
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowUrlEncodedSlash(true);
```

With `%2F`, the container may already reject it **before Spring**, or decode it into a slash and alter matching. Enabling `setAllowUrlEncodedSlash(true)` **does not guarantee** the client URL will work and can create security matcher bypasses when multiple layers decode. Changing the API path contract (`queryParam`/opaque ID) or using verified trusted-edge canonicalization is far better.

**Do not simultaneously enable** encoded slash, backslash, percent, semicolon, and encoded period just to "let all URLs through." Each flag carries distinct risks, especially path traversal and double encoding.

## 8. Servlet: Header Name/Value Rejected Even Though the Client Considers It Valid

`StrictHttpFirewall` can validate header names and values via:

- `setAllowedHeaderNames(Predicate<String>)`.
- `setAllowedHeaderValues(Predicate<String>)`.
- `setAllowedParameterNames(Predicate<String>)`.
- `setAllowedParameterValues(Predicate<String>)`.

Per Spring Security documentation, the defaults aim to block **ISO control characters** and undefined code points in header/parameter names and values; HTTP server header decoding can cause "the client's original bytes to differ from the Java `String` seen by the firewall."

### 8.1. Headers Valid at the Application Layer May Not Be Valid at the HTTP Stack

| Symptom | Example | Possible cause |
| --- | --- | --- |
| Rare device `User-Agent` rejected | Model name contains Unicode or Latin-1-decoded characters. | HTTP parser / ISO-8859-1 conversion produces weird/undefined code points; firewall predicate rejects them. |
| SDK sends custom header containing CR/LF | `X-Client-Note` has a newline. | This is a **header injection**/response splitting risk; strip control chars. |
| Header name has spaces/control chars | `X Bad: abc` or tab/CTL. | Invalid HTTP field-name syntax; likely rejected early by proxy/container. |
| Unusual `X-Forwarded-Host` | Proxy sends invalid value/format or untrusted header policy. | Gateway and application disagree on trust/hostname rules. |
| `Cookie` header contains odd characters | Client copies raw Unicode data directly into a cookie value. | Cookie encoding / HTTP parser / firewall; cookies should not hold raw arbitrary data. |
| `Authorization` Bearer header rejected | Token accidentally concatenated with newline or whitespace/control. | Client serialization bug; **never relax the firewall for credentials**. |
| Header too large | JWT/cookie chain or excessive forwarding headers. | `431`/`400` may originate from proxy/container before reaching `StrictHttpFirewall`. |
| Empty header | `X-Optional:` with no value. | Not automatically an error: inspect specific policy, header name, parsing, and matchers. |

**Do not assume a header came from an attacker just from seeing `RequestRejectedException` in logs.** Sometimes a mobile SDK has an encoder bug or a proxy mangles valid data before Spring. Even so, **never allow CR/LF/NUL**: if input is safe at the application layer but unsafe at the protocol layer, change its representation.

### 8.2. Narrow Exception for One Specific Legacy Header Value

Suppose an SDK cannot be upgraded immediately, and investigation shows a **specific header value** after parsing contains a code point disallowed by the default predicate. If security review grants a temporary exception:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class TemporaryLegacyHeaderFirewallConfig {

    // Example synthetic test value containing an unassigned code point.
    // In real systems, use the ACTUAL security-reviewed value with a
    // sunset date; never allow CR/LF/NUL.
    private static final String LEGACY_VALUE = "ExampleDevice/X\u0378";

    @Bean
    StrictHttpFirewall strictHttpFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHeaderValues(value ->
            StrictHttpFirewall.ALLOWED_HEADER_VALUES.test(value)
                || LEGACY_VALUE.equals(value));
        return firewall;
    }
}
```

**Important constraint:** `setAllowedHeaderValues(Predicate<String>)` receives **only the header value**, **not the header name**. The exception above applies to any header containing that exact string; you cannot scope that single-argument predicate solely to `User-Agent`. If header-name-scoped constraints are needed, add validation in a request wrapper/filter/service and consider redesigning, because by the time filters run it is too late to undo a firewall rejection.

**Do not use**:

```java
// ANTI-PATTERN, shown only for recognition during review:
firewall.setAllowedHeaderValues(value -> true);
firewall.setAllowedHeaderNames(name -> true);
firewall.setAllowedParameterNames(name -> true);
```

These snippets disable most validation at the firewall layer, potentially exposing header/control-character bugs and response/request splitting in downstream layers. Spring docs illustrate the API mechanically, **not as a recommendation to enable blanket acceptance** just because one client failed.

### 8.3. Better Fixes on the Client/Proxy Side

If an HTTP header carries free-form Unicode data, try:

1. Moving metadata into a **UTF-8 JSON body** with validation and size limits, or using a header whose spec defines explicit encoding.
2. If you need a device name for auditing, having the server map a **client-generated stable device handle** to a server-stored display name rather than using raw Unicode `User-Agent` strings as trusted keys.
3. If the bug comes from proxy header assembly, fixing forwarding/serialization at the **trusted edge**; never trusting arbitrary `X-Forwarded-*` headers from the Internet.
4. Validating header values **before writing them to any response**, blocking newlines/CRLF and header splitting; never echoing request headers into responses or error pages.

**Never put a session cookie, `Authorization`, or CSRF token into a debug header** just to "compare bytes." When investigating encoding issues, use a synthetic test header with non-sensitive data.

### 8.4. Header Name Case Sensitivity

HTTP field names are **case-insensitive**; `x-request-id` and `X-Request-Id` normally mean the same thing. Yet a hand-rolled custom predicate can accidentally be case-sensitive and reject valid names. When defining an allowlist:

```java
// Example check in application/gateway code:
boolean isAllowedCustomHeader(String name) {
    return name != null
        && name.equalsIgnoreCase("X-Correlation-Id");
}
```

Do not use the example above to **replace the entire** `StrictHttpFirewall` header-name allowlist: an HTTP app also requires `Host`, `Accept`, `Content-Type`, `Authorization`, `Cookie`, and other standard headers. An overly narrow global allowlist will immediately break valid requests carrying standard headers.

## 9. Servlet: Handling Rejections with Safe Statuses and Observability

`RequestRejectedHandler` handles `RequestRejectedException` thrown within `FilterChainProxy`. The modern default is `HttpStatusRequestRejectedHandler`, returning **400 Bad Request**; do not change the status unless you have a clear API/observability contract.

### 9.1. Explicitly Configure a 400 Handler (Without Relaxing the Firewall)

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;

@Configuration
class RejectedRequestResponseConfig {

    @Bean
    WebSecurityCustomizer rejectedRequestsCustomizer() {
        return web -> web.requestRejectedHandler(
            new HttpStatusRequestRejectedHandler(400));
    }
}
```

This is a **global Servlet `WebSecurity` configuration**; it is not `@ControllerAdvice` or `AccessDeniedHandler`. Spring Security has supported `WebSecurity.requestRejectedHandler(...)` since 5.7. Its goal is to keep the response consistent when the firewall rejects a request, **not to turn a rejected request into an accepted one**.

### 9.2. Observability Handler Without Logging Raw URLs or Headers

```java
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedHandler;

@Configuration
class SafeFirewallObservabilityConfig {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeFirewallObservabilityConfig.class);

    @Bean
    WebSecurityCustomizer rejectedRequestsCustomizer() {
        RequestRejectedHandler responder =
            new HttpStatusRequestRejectedHandler(
                HttpServletResponse.SC_BAD_REQUEST);

        RequestRejectedHandler safeHandler = (request, response, ex) -> {
            // Do not log ex.getMessage(), requestURI, or raw headers.
            LOG.warn("firewall_rejected stack=servlet reason=INVALID_REQUEST");
            responder.handle(request, response, ex);
        };
        return web -> web.requestRejectedHandler(safeHandler);
    }
}
```

**This is an alternative to section 9.1**; do not declare two `WebSecurityCustomizer` beans for the same responsibility and assume ordering will pick the one you want. Metrics can count rejections by **categories derived from trusted classification logic**; the snippet above uses a constant reason to avoid logging an exception message containing untrusted paths or headers.

In systems using Micrometer/Actuator, you can use `ObservationMarkingRequestRejectedHandler` or version-appropriate instrumentation; verify that metric tags never include full URIs, queries, cookies, or user IDs to prevent PII leaks and high cardinality.

### 9.3. Why Not Return the Raw Exception Message to the Client?

`RequestRejectedException.getMessage()` may contain the rejected URL string or method, which is client-controlled. Returning it verbatim in HTML or JSON without escaping can:

- Reflect dangerous input or introduce XSS on error pages.
- Leak firewall/blocklist/routing internals.
- Expose tokens or PII from URLs into logs, APM, or responses.
- Cause header injection if placed unchecked into a response header.

Keep public responses brief:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Bad Request","status":400}
```

These headers/body represent **an application contract you can implement**, not the default body of `HttpStatusRequestRejectedHandler`. If RFC 9457 / `ProblemDetail` JSON is required, implement a handler with safe encoding and never embed raw full URIs or headers.

## 10. Common Mistakes: Trying to Fix RequestRejectedException with CSRF or CORS

| Proposed change | Why does it fail to fix a firewall error properly? |
| --- | --- |
| `csrf.disable()` | The firewall may reject before `CsrfFilter`. Disabling CSRF opens request forgery holes while the encoded path is still rejected. |
| `cors().disable()` | CORS governs cross-origin browser access/responses; it does not fix malformed URLs or control chars. |
| `permitAll("/bad/**")` | Authorization matchers do not override `StrictHttpFirewall`; `permitAll` does not bypass the firewall. |
| `@ControllerAdvice(RequestRejectedException.class)` | The firewall typically rejects **before MVC controller advice**, so it never catches it. |
| `web.ignoring().requestMatchers("/api/**")` | Strips Spring Security filters from requests, risking total protection loss; it does not fix URLs. |
| `new DefaultHttpFirewall()` app-wide | Relaxes security normalization and can hide mismatches between path matchers and the gateway. |
| `setUnsafeAllowAnyHttpMethod(true)` | Disables HTTP method checks; does not solve header/path rejections. |
| `setAllowedHeaderValues(value -> true)` | Removes invalid-character protection for all header values. |

**Do not use `FilterRegistrationBean` to disable `springSecurityFilterChain` for a route** just to let a request "reach the controller"; skipping the security chain can bypass authentication, authorization, CSRF, security headers, and the firewall altogether.

## 11. Proxy, Ingress, and Gateway: Where "Valid Requests" Are Most Easily Distorted

### 11.1. Actual Path Through Trusted Proxies

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/WAF
    participant P as Ingress/Reverse Proxy
    participant A as Spring Security
    C->>E: GET /api/a%2Fb
    Note over E: May block, normalize, or keep raw URL
    E->>P: Request-target after edge policy
    Note over P: May decode %2F, rewrite //, add Forwarded headers
    P->>A: Servlet/Reactive request
    A->>A: Firewall checks the representation received by app
    A-->>P: 400 if normalization/encoding/header is rejected
    P-->>C: 400 response or proxy-generated error
```

The issue is rarely Spring alone:

- If a CDN normalizes `//` before the app, testing `/api//x` directly on localhost **does not represent** the production path.
- If ingress decodes `%2F` into a slash, Spring's path segments and security matchers may see something different from what the client thought it sent.
- If a proxy appends a multi-valued `X-Forwarded-Host` or an unusual header, Spring may reject it after parsing.
- If an HTTP/2-to-HTTP/1.1 gateway translates requests, header field names/values may be canonicalized; proxies also enforce their own header-length limits.
- If a proxy rewrites an `/app` context path, `requestURI`/`servletPath` may no longer look normalized as the security chain expects.

### 11.2. Trust Boundary with Forwarded / X-Forwarded-*

`Forwarded` and `X-Forwarded-*` can affect external scheme, host, and port resolution when the app sits behind TLS termination. **Trust only headers set or overwritten by trusted proxies**; gateways should strip client-supplied forwarded headers from the Internet before inserting their own.

Servlet's `ForwardedHeaderFilter` and Reactor Netty/WebFlux forwarded-header handling are **origin trust configurations**, not a way to "bypass the firewall." Misconfiguring them risks **host-header poisoning**, broken redirect URLs, broken OAuth2 callbacks, and wrong cookie `Secure`/`Domain` attributes.

### 11.3. Limits of Proxy-Side Normalization

Normalization at a trusted edge requires:

1. A single consistent policy on **preserving vs disallowing encoded slashes**, backslashes, semicolons, and double slashes.
2. No double-decoding or divergent path interpretations between proxy and backend.
3. Protection **both before and after normalization** with appropriate WAF/matchers.
4. Evaluation of how path rewrites affect CDN cache keys, authorization routes, and multi-tenant routing.
5. E2E tests routed **through the exact same ingress** used in production.

Do not add `rewrite ^(.*)//(.*)$ ...` rules in a proxy just to make requests pass without checking every path traversal bypass vector. Prefer fixing broken clients and rejecting ambiguous requests where safer.

## 12. Reactive WebFlux: Firewall and Exceptions Differ from Servlet

Starting in Spring Security **6.4+**, WebFlux provides `ServerWebExchangeFirewall` (default `StrictServerWebExchangeFirewall`), used by `WebFilterChainProxy` ahead of `SecurityWebFilterChain` instances. It is not the `HttpServletRequest`-based `HttpFirewall`.

| Aspect | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Firewall interface | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Default | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Input type | `HttpServletRequest` | `ServerWebExchange` |
| Entry point | `FilterChainProxy` | `WebFilterChainProxy` |
| Exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Handler | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |
| 400 handler | `HttpStatusRequestRejectedHandler` | `HttpStatusExchangeRejectedHandler` |
| Method allowlist type | `Collection<String>` | `Collection<HttpMethod>` |
| Direct unit testing | `MockHttpServletRequest` | `MockServerWebExchange` + Reactor |
| API version | Present since older Servlet versions | `StrictServerWebExchangeFirewall` since 6.4 |

**Do not use `HttpSecurity` or `RequestRejectedHandler` to customize a Reactive security chain.** An app that has `spring-webflux` on the classpath while Spring Boot runs MVC still uses **Servlet**; check the actual web application type.

### 12.1. WebFlux Keeps Defaults and Independent Authorization

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityBaseline {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

The firewall is applied automatically in `WebFilterChainProxy`. `permitAll("/public/**")` does not make `/public//x` or path traversal valid; `ServerWebExchangeFirewall` validates **before** authorization rules.

### 12.2. Enable Semicolon Only When WebFlux Needs Path Parameters

The official Spring Security Reactive documentation provides a bean example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveMatrixVariableFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowSemicolon(true); // Reviewed use case.
        return firewall;
    }
}
```

Note that Reactive firewall versions **prior to 6.4 do not have this same API**; do not copy this code into older versions. When enabling semicolons, test security path matching, path parameters, queries, normalization, and authorization for both `/public/**` and `/admin/**` routes.

### 12.3. When One HTTP Method Outside the Allowlist Is Needed in Reactive

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveDavMethodFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET, HttpMethod.HEAD, HttpMethod.OPTIONS,
            HttpMethod.POST, HttpMethod.PUT, HttpMethod.PATCH,
            HttpMethod.DELETE, HttpMethod.valueOf("PROPFIND")));
        return firewall;
    }
}
```

This is an **alternative** to the semicolon config; do not load two firewall beans for the same role simultaneously. Unlike Servlet, the Reactive setter takes `Collection<HttpMethod>`. If the custom HTTP method is only valid on a specific WebDAV route, add **authorization + method-specific matchers** and auditing rather than letting every controller accept it implicitly.

### 12.4. Relaxing Reactive Header Values Must Be Narrowly Targeted

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveLegacyHeaderFirewallConfig {
    private static final String LEGACY_VALUE = "ExampleDevice/X\u0378";

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHeaderValues(value ->
            StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES.test(value)
                || LEGACY_VALUE.equals(value));
        return firewall;
    }
}
```

This too is a **workaround** that should be retired as early as possible at the client/gateway. As in Servlet, the value predicate does not see the header name; an exact-value exception affects any header carrying that value. Never use `value -> true`, never allow CR/LF/NUL, and never grant exceptions based on easily spoofed prefixes like `value.startsWith("Trusted")`.

**Note:** `X\u0378` is a synthetic test sample containing an unassigned code point, not a real device identifier. Never copy this Unicode literal into a production allowlist; replace it with legally investigated data and retire the exception promptly.

## 13. Reactive: ServerExchangeRejectedHandler and Response Contract

In modern WebFlux, `ServerExchangeRejectedHandler` handles rejections from `WebFilterChainProxy`. By default, `HttpStatusExchangeRejectedHandler` sends **400 Bad Request**. If the product requires explicit `400` consistency or `404` to avoid disclosing paths, expose a handler bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveRejectedResponseConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        // 400 is the default; shown here as an explicit policy bean.
        return new HttpStatusExchangeRejectedHandler(HttpStatus.BAD_REQUEST);
    }
}
```

If a gateway contract mandates `404`, you can pass `HttpStatus.NOT_FOUND`. **Changing the status does not let the request through**, nor should it hide the rejection from observability. Ensure firewall-triggered 404s remain internally distinguishable from missing-route 404s.

### 13.1. Custom Non-Blocking Handler Without URL Reflection

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;
import reactor.core.publisher.Mono;

@Configuration
class ReactiveSafeRejectionHandlerConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return (exchange, exception) -> {
            // Do not write exception.getMessage() or raw path/headers.
            exchange.getResponse().setStatusCode(HttpStatus.BAD_REQUEST);
            exchange.getResponse().getHeaders()
                .setCacheControl("no-store");
            return exchange.getResponse().setComplete();
        };
    }
}
```

This example returns an **empty body**, which is appropriate when the client only needs a status code. Use this **instead of** section 13; do not register two `ServerExchangeRejectedHandler` beans simultaneously. For metrics/traces, emit events without sensitive header/URI values. **Never call `Mono.block()` on the Netty event loop**, and never call `subscribe()` manually to write the response.

### 13.2. When Does Reactive `@RestControllerAdvice` Fail to Catch the Exception?

`ServerExchangeRejectedException` can occur **before handler mapping/WebFlux controllers** inside `WebFilterChainProxy`. A `@RestControllerAdvice` bound to controllers is not a reliable place to handle that rejection. Use a `ServerExchangeRejectedHandler` bean per Spring Security docs, distinct from Spring Boot/Netty's `ErrorWebExceptionHandler` and HTTP parser errors.

### 13.3. Why a Reactive Handler Is Not a CORS Filter

`WebFilterChainProxy` and CORS/preflight operate at different layers. If an `OPTIONS` request is rejected by the firewall because **its method is excluded from a custom method allowlist**, CORS allow-origin rules will not make `OPTIONS` pass. The default Strict Reactive firewall **already allows `OPTIONS`**; if you ever called `setAllowedHttpMethods(List.of(GET, POST))`, you must restore `OPTIONS` to the allowlist alongside an explicit CORS policy.

If an `OPTIONS` request carries a header value with control characters, it is still rejected even when `OPTIONS` is permitted. Do not turn off the HTTP firewall just to fix preflight, and never return `Access-Control-Allow-Origin: *` on credentialed requests.

## 14. Servlet Tests: Separate Direct Firewall Tests from MockMvc

**Mental model:** Instantiate `StrictHttpFirewall` directly to test **firewall rules**, then use `MockMvc` to test the **Spring Security filter chain**. Direct firewall tests do not depend on controllers, CSRF, or authentication, making them ideal for pinpointing why a request is rejected.

### 14.1. Positive/Negative JUnit Tests for Encoded Slash, Semicolon, and Method

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.*;

class StrictHttpFirewallRulesTest {

    @Test
    void canonicalPathIsAccepted() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest(
            "GET", "/api/invoices/inv_8f2a");

        assertNotNull(firewall.getFirewalledRequest(request));
    }

    @Test
    void encodedSlashIsRejectedByDefault() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest(
            "GET", "/api/invoices/AB%2F2026");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }

    @Test
    void semicolonIsRejectedByDefault() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest(
            "GET", "/products/42;color=red");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }

    @Test
    void unknownHttpMethodIsRejectedByDefault() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest(
            "PROPFIND", "/dav/resources");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }
}
```

**Do not instantiate `new MockHttpServletRequest()` without specifying a method** in firewall tests: some test-helper versions leave the method empty, and an empty method is invalid and triggers unexpected rejection. Use the constructor that explicitly specifies `GET`/`POST`/`PROPFIND`.

### 14.2. Testing That Semicolon Is Enabled While Traversal Remains Blocked

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.*;

class SemicolonFirewallSafetyTest {

    @Test
    void legitimateMatrixVariableIsAllowed() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowSemicolon(true);
        var request = new MockHttpServletRequest(
            "GET", "/products/42;color=red");

        assertNotNull(firewall.getFirewalledRequest(request));
    }

    @Test
    void traversalRemainsRejectedAfterEnablingSemicolon() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowSemicolon(true);
        var request = new MockHttpServletRequest(
            "GET", "/products/../admin");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }
}
```

Do not rely on a single positive `/products;foo` test to conclude all matrix-variable access is safe: you must also test **authorization matching** and Spring MVC handler mapping/controllers for the same request flowing through `FilterChainProxy`.

### 14.3. Header Values May Be Validated Upon Access

In `StrictHttpFirewall`, validation of some header names/values can occur when downstream code **reads through `FirewalledRequest`**, rather than entirely when creating the wrapper. Therefore, direct tests should *actually access the header*:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.*;

class HeaderFirewallRuleTest {

    @Test
    void controlCharacterInHeaderIsRejectedOnAccess() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest("GET", "/api/ping");
        request.addHeader("X-Debug-Note", "ok\u0001bad");

        var wrapped = firewall.getFirewalledRequest(request);
        assertThrows(RequestRejectedException.class,
            () -> wrapped.getHeader("X-Debug-Note"));
    }

    @Test
    void normalHeaderPasses() {
        var firewall = new StrictHttpFirewall();
        var request = new MockHttpServletRequest("GET", "/api/ping");
        request.addHeader("X-Client-Version", "android-1.2.3");

        var wrapped = firewall.getFirewalledRequest(request);
        assertEquals("android-1.2.3",
            wrapped.getHeader("X-Client-Version"));
    }
}
```

In a **real HTTP server**, a proxy or container may block control chars **before Spring**, so a direct wrapper test might trigger in JUnit while you can never reproduce the exact same request through the gateway. That is good edge behavior; do not cite it as proof that the integration test is "wrong."

### 14.4. Servlet MockMvc Integration (Actually Traversing Spring Security)

Create a controller that does not require authentication:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PingServletController {
    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ServletFirewallIntegrationTest {
    @Autowired MockMvc mvc;

    @Test
    void normalRequestReachesController() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }

    @Test
    void traceIsBlockedBeforeController() throws Exception {
        mvc.perform(request(HttpMethod.TRACE, "/public/ping"))
            .andExpect(status().isBadRequest());
    }
}
```

This test assumes the default Strict firewall and a rejected handler returning `400`. If the test application context customizes the handler to return `404`, assert according to that policy. `@AutoConfigureMockMvc` must apply Spring Security filters; if you build `MockMvcBuilders.standaloneSetup(...)` manually without adding the security filter, the test **proves nothing about firewall behavior**.

## 15. Reactive JUnit + StepVerifier: Direct Firewall Testing

The Spring Security Reactive firewall **returns `Mono<ServerWebExchange>`** or an error signal rather than a `FirewalledRequest` like Servlet. Use `MockServerWebExchange`/`MockServerHttpRequest` to verify exceptions without booting a server.

### 15.1. TRACE Method Blocked, Canonical GET Accepted

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveFirewallRulesTest {

    @Test
    void normalGetIsAccepted() {
        var firewall = new StrictServerWebExchangeFirewall();
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping"));

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void traceIsRejected() {
        var firewall = new StrictServerWebExchangeFirewall();
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.method(
                HttpMethod.TRACE, "/public/ping"));

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

`MockServerHttpRequest` here **has not passed through the Reactor Netty parser or real ingress**, so unit tests only verify firewall API behavior. To verify encoded URLs in production-like setups, you need HTTP integration tests running through the proxy/container.

### 15.2. Testing Semicolons in WebFlux

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveMatrixFirewallTest {

    @Test
    void defaultBlocksSemicolon() {
        var firewall = new StrictServerWebExchangeFirewall();
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/products/42;color=red"));

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void explicitlyConfiguredSemicolonIsAccepted() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowSemicolon(true);
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/products/42;color=red"));

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }
}
```

**Do not treat this test as proof that an MVC/WebFlux controller handles matrix variables with proper authorization.** It only proves what the firewall accepts or rejects; add security matcher and handler tests, especially for protected `/admin/**` routes.

### 15.3. Reactive Header Value Tests May Need to Trigger Access

In implementations that validate headers lazily or through a decorated exchange, constructing `MockServerWebExchange` alone is not enough to prove a header was validated. For an SDK header with unusual characters:

1. Call `getFirewalledExchange(...)` inside `StepVerifier`.
2. Actually read the header from the **firewall-wrapped exchange** inside the reactive chain.
3. Compare against `StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES`.
4. In HTTP integration tests, check whether Netty/gateway rejects the header before WebFlux receives it.

Example testing the predicate **independently of the HTTP parser**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveHeaderPredicateTest {

    @Test
    void controlCharIsDisallowedByDefaultPredicate() {
        assertFalse(StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES
            .test("ok\u0001bad"));
    }

    @Test
    void ordinaryUserAgentIsAllowed() {
        assertTrue(StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES
            .test("ExampleMobile/2.0"));
    }
}
```

This predicate unit test is **one part of validation testing**, not proof that every WebFlux request reads/checks all headers on the live path. Use HTTP tests through the application/gateway to confirm behavior when a header **is actually sent on the wire**.

## 16. WebTestClient Integration: Firewall, CSRF, and Handler Mapping Are Separate

Create a public controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PingReactiveController {
    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }
}
```

With `ReactiveSecurityBaseline` from section 12, a Spring Boot WebFlux app, and `@AutoConfigureWebTestClient`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveFirewallIntegrationTest {
    @Autowired WebTestClient client;

    @Test
    void acceptedRequestReachesHandler() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void encodedSlashGetsRejectedByFirewall() {
        client.get().uri("/public/ping%2Fadmin")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

**Encoded-path tests may need harness adjustments:** `WebTestClient.uri(String)` and URI builders sometimes re-encode `%2F` or handle URIs differently from raw clients; if it gets **double-encoded into `%252F`**, a `400` might actually come from **a different rule**. To confirm the exact reason, log the code-point class/status and run HTTP request-target integration tests through Netty + proxy with controlled wire bytes.

With browser requests, paths containing `../` are also **canonicalized by the browser before sending**. Do not rely solely on a browser to reproduce raw traversal; controlled HTTP fixtures are better, and **run them only against authorized systems**.

### 16.1. Testing That Weird Paths Never Whitelist Sensitive Routes

Suppose `/admin/reports` requires `ROLE_ADMIN`. After enabling semicolons or modifying proxy paths, test:

```text
GET /public/ping                         -> 200
GET /admin/reports (anonymous)           -> 401/login redirect
GET /admin/reports (user ROLE_USER)      -> 403
GET /admin;v=1/reports                   -> MUST NOT grant access
GET /public/../admin/reports             -> 400 or canonicalized/rejected before security
GET /admin%2Fregister                    -> MUST NOT bypass /admin/** rule
GET /api//admin                          -> MUST NOT bypass route policies
```

**There is no single status code for every path**, because containers/gateways may normalize or reject differently. The essential assertion: **never route to a sensitive resource under an under-privileged principal**; keep rejections aligned with policy.

## 17. End-to-End Testing Through the HTTP Server and Reverse Proxy

Unit tests cannot prove the exact data path across **browser/SDK → WAF → ingress → container → firewall**. Stand up a staging/test environment whose proxy and TLS settings match production, with ping/dummy-ID routes.

### 17.1. Comparing Direct vs Proxied Paths

```text
Case A: HTTP client -> local embedded server
  GET /api/invoices?code=AB%2F2026
  Expect: request parsed, proceeds to auth/route.

Case B: HTTP client -> ingress -> embedded server
  GET /api/invoices?code=AB%2F2026
  Expect: NOT rewritten into path /api/invoices/AB/2026.

Case C: HTTP client -> ingress -> embedded server
  GET /api/invoices/AB%2F2026
  Expect: blocked or handled per explicit policy, never bypasses authorization.

Case D: HTTP client -> ingress -> embedded server
  GET /api//invoices
  Expect: rejected or canonicalized per defined policy,
          with no security differential between proxy and backend.
```

If Case A passes while B fails, **do not jump straight to modifying Spring Security's firewall**; compare ingress config, rewrite rules, raw/normalized paths, and `Host`/forwarded headers first.

### 17.2. Using curl to Reproduce Request Paths in Tests

In a test environment you control:

```bash
# Test a normal URL:
curl -i 'https://test.example.test/public/ping'

# Preserve path representation when sending; DO NOT hit real endpoints with secrets:
curl -i --path-as-is 'https://test.example.test/public/a%2Fb'

# Contrast query parameter containing slash vs encoded slash in path:
curl -i --path-as-is 'https://test.example.test/api/invoices?code=AB%2F2026'
```

**Note:** curl does not fully simulate browser SameSite/cookie/CSRF/CORS behavior; `--path-as-is` preserves certain path semantics, yet behavior still depends on curl version, HTTP/2 gateways, proxies, and servers. With malformed HTTP, upstream parsers may return 400 before `StrictHttpFirewall` is ever invoked.

### 17.3. Proxy Logs Can Contain Secrets

`$request_uri`, `:path` (HTTP/2), and forwarded URI headers can contain query parameters and identifiers; do not enable full request logging across all traffic just to debug. If capturing raw paths is unavoidable for diagnosis, use **synthetic requests**, strict sampling, access controls, and post-incident deletion.

**Never paste `Authorization` or `Cookie` headers into support tickets**, even if asked only to check "whether a control char is present." Construct a dummy `X-Test-Value` containing the same character class to reproduce.

## 18. Negative Security Tests After Relaxing the Firewall

Every policy change must ship with **at least two test groups**:

- **Positive:** The URL/header/method with a legitimate business justification **is accepted** and processed by the controller under proper authorization.
- **Negative:** Ambiguous or malicious URLs/headers/methods **remain blocked** (or at minimum never bypass authorization), regardless of encoding or proxy rewrites.

| Proposed relaxation | Positive must pass | Mandatory negative |
| --- | --- | --- |
| `setAllowSemicolon(true)` | Real matrix variable on an approved route. | Semicolon on `/admin` does not make the route public; traversal rejected. |
| `setAllowedHttpMethods(... PROPFIND)` | `PROPFIND` on WebDAV route after authentication. | `TRACE` still rejected; `PROPFIND` on other routes never bypasses authz. |
| `setAllowedHeaderValues(...)` | Exact legacy value requiring support. | CR/LF/NUL/other ISO controls still rejected; response does not reflect value. |
| `setAllowedHeaderNames(...)` | Standard and approved custom headers. | Header names with whitespace/control chars still rejected. |
| `setAllowUrlEncodedSlash(true)` | One encoded path with clear business semantics (if redesign is impossible). | `/admin%2F..`, double-encoding, and traversal do not bypass. |
| `setAllowBackSlash(true)` | Only for a reviewed special use case. | `\\admin`/`%5C` cannot act as a path-separator bypass. |
| `setAllowUrlEncodedPercent(true)` | Legacy data requiring `%25` after review. | Double decoding cannot construct traversal or bypasses. |
| Custom allowed hostname | Valid `Host` through trusted proxy. | Attacker-controlled `Host` and invalid forwarded hosts rejected. |

**Do not change all settings at once and run only one happy-path test.** That obscures which rule actually failed and expands attack surface without evidence.

## 19. Four Worked Diagnostic Scenarios

### Case A — Mobile SDK Sends Case ID Containing a Slash

**Symptom:** iOS client calls `GET /api/cases/AB%2F2026` and receives 400 in production. Developer testing `GET /api/cases/AB2026` gets 200. Server controller has `@GetMapping("/api/cases/{id}")`.

**Candidate hypotheses:**

1. `StrictHttpFirewall` blocks encoded slashes by default.
2. Servlet container rejected it or decoded differently before Spring.
3. Ingress rewrote `%2F` to `/`, splitting the request into two segments.
4. Gateway/WAF itself blocked `%2F` as a suspicious URL.

**Ordered investigation:**

- Using the edge request ID, verify whether the app received the request. If `RequestRejectedException` occurs with an encoded-slash reason, document the exact source.
- Send synthetic test request `/api/cases/AB%2F2026` (dummy ID) directly and through ingress, avoiding real user case IDs.
- Compare Servlet route matching against `/api/cases?code=AB%2F2026`.
- Run a test ensuring `ROLE_USER` cannot read another tenant's case even when the code is passed via query parameter.

**Usually preferred resolution:** update the API contract to `/api/cases?code=AB%2F2026` or a path-safe opaque case ID. **Do not choose `setAllowUrlEncodedSlash(true)`** when a cleaner path exists. After fixing, assert `/admin%2F...` and traversal still cannot bypass.

### Case B — Client Sends Matrix Variables with `;`

**Symptom:** A legacy web app uses `/catalog/books;color=red/42`; after upgrading Spring Security, every request returns 400, while the Spring MVC team insists the route is "valid."

**Likely cause:** `StrictHttpFirewall`/`StrictServerWebExchangeFirewall` disallows semicolons in paths by default, protecting against path-parameter ambiguity and historical authorization bypasses.

**Two options:**

| Option | Trade-off |
| --- | --- |
| Migrate client to `/catalog/books/42?color=red` | Preferred: simple, avoids firewall relaxation; consider versioned API migration. |
| Enable `setAllowSemicolon(true)` | Only when client changes are impossible; must test path matching, `@MatrixVariable` (if used), security rules, and proxies. |

**Never** slap `web.ignoring().requestMatchers("/catalog/**")` on it as a "fix," because stripping firewall/security checks is not a controlled way to allow matrix variables.

### Case C — Specific Device Model's User-Agent Triggers 400

**Symptom:** Requests from a specialized terminal carry a `User-Agent` containing rare Unicode and never reach the controller; switching to `User-Agent: TestClient/1.0` succeeds.

**Investigation facts to establish:**

1. Did the gateway/container reject the raw header before Spring?
2. If Spring rejected it, which predicate failed and which **code point** was invalid after header parsing?
3. Could the value be UTF-8 mis-decoded as ISO-8859-1 into an undefined code point?
4. Can the SDK be fixed to send an **ASCII product token**, moving Unicode display data into a JSON body?
5. If legacy devices cannot upgrade, does the temporary exact-value predicate have an expiration date, owner, and security review?

**Preferred fix:** fix client header encoding or canonicalize with proof at a trusted ingress; do not disable `setAllowedHeaderValues` globally. In Java, never log `Authorization` verbatim when dumping header sets during diagnosis.

### Case D — OAuth2 Callback / Proxy Rewrite Skews the Path

**Symptom:** OIDC callback from IdP returns to `/app/login/oauth2/code/demo`, but an intermediate hop inserts `//` or alters the context prefix; the app returns 400/404. Adding `requestMatchers("/login/**").permitAll()` does not help.

**Distinction:**

- If `400` + `RequestRejectedException`: canonicalization/firewall/proxy issue.
- If `404`: callback route / Servlet context mapping / proxy rewrite, or a custom rejected handler returning 404.
- If redirect loop: session cookie `Secure`/`SameSite`/`Path`, forwarded scheme, state/session store.
- If `403`: CSRF/filter mismatch or OAuth2 protocol validations.

**Remediation:** standardize the external/public base URL and proxy forwarded headers from a trusted edge; never drop `state`/PKCE/nonce, disable CSRF app-wide, or relax firewall checks for all callback URLs. Test callbacks using a test account and assert proper `state`, redirect URI, and successful authentication.

## 20. 42-Case Regression Matrix for Servlet, Reactive, and Proxy

| ID | Input / scenario | Expected result |
| --- | --- | --- |
| F01 | Canonical `GET /public/ping` | Passes firewall; route returns 200 if controller exists. |
| F02 | `GET /api//orders` | Rejected/normalized per chosen policy; never bypasses auth. |
| F03 | `GET /api/a/../admin` | Blocked before protected route or canonicalized at edge per approved policy. |
| F04 | `GET /api/a/%2e%2e/admin` | Does not bypass `/admin/**` via encoded traversal. |
| F05 | `GET /api/docs/AB%2F2026` | Strict firewall rejects encoded slash by default. |
| F06 | `GET /api/docs?code=AB%2F2026` | Not rejected merely for slash in query value; validate domain input. |
| F07 | `GET /api/a%5cb` | Strict firewall rejects encoded backslash by default. |
| F08 | `GET /api/a%25b` | No double decoding; default encoded-percent rule verified. |
| F09 | `GET /api/foo%00bar` | Null character rejected. |
| F10 | `GET /api/foo%0d%0abar` | Encoded CR/LF in path not accepted. |
| F11 | `GET /products/42;color=red` under default Strict | Semicolon in path rejected. |
| F12 | `GET /products/42;color=red` with explicit semicolon | Accepted if route is valid and security controls remain consistent. |
| F13 | `GET /admin;v=1/users` after allowing semicolon | Does not bypass `/admin/**` rule. |
| F14 | `GET /public;v=1/../admin` after allowing semicolon | Does not bypass authorization/path normalization. |
| F15 | `GET /api/đơn-hàng` raw Unicode path | Client/container encoding checked; unencoded requests not trusted. |
| F16 | `GET /api/%C4%91%C6%A1n-h%C3%A0ng` | URI builder/decoding verified; no double encoding. |
| F17 | Methods `GET`/`POST`/`PUT`/`PATCH`/`DELETE`/`HEAD`/`OPTIONS` | Included in default firewall allowed-method set. |
| F18 | Method `TRACE` | Rejected by default in Strict firewall. |
| F19 | Method `PROPFIND` by default | Rejected unless explicitly allowlisted. |
| F20 | `PROPFIND` after proper allowlisting | Passes firewall, still requires route authentication/authorization. |
| F21 | Wrong-case HTTP verb / empty method | Must not open all methods to work around it. |
| F22 | Header `X-Client-Version: android-1.2` | Valid when name/value follow syntax and no custom predicate blocks it. |
| F23 | Header value with ISO control `U+0001` | Rejected when firewall accesses/validates the value. |
| F24 | Header value with CR/LF | Never reflected or allowed through; proxy/container may reject early. |
| F25 | Header name with syntax-invalid control/whitespace | Rejected at parser or firewall. |
| F26 | Legacy Unicode `User-Agent` parsed as undefined character | Identify exact rejection reason; relax exact value only after review. |
| F27 | `Authorization` header with newline | Rejected; never log token, never relax firewall. |
| F28 | Cookie/header exceeding server limit | Recognize gateway/container `431`/`400`; do not confuse with Spring firewall. |
| F29 | Different casing in header names | Does not trigger false rejection from a case-sensitive custom allowlist. |
| F30 | Custom `setAllowedHeaderValues(value -> true)` (negative code review) | Blocked from merge; tests/checks prevent blanket bypass. |
| F31 | Valid `Host: app.example.test` | Passes host policy and proxy configuration. |
| F32 | Untrusted `Host: attacker.example` | Rejected per allowlist; no redirect/token leak. |
| F33 | Attacker-controlled `X-Forwarded-Host` | Trusted proxy ignores direct client header; callback URL not poisoned. |
| F34 | Valid request passes locally but fails through ingress | Trace to proxy rewrite/WAF/parser before touching firewall. |
| F35 | Request rejected by WAF before app | App records no rejection event; edge holds the evidence. |
| F36 | `RequestRejectedException` in Servlet | `RequestRejectedHandler`/`HttpStatusRequestRejectedHandler` returns policy status, typically 400. |
| F37 | `ServerExchangeRejectedException` in Reactive | `ServerExchangeRejectedHandler`/`HttpStatusExchangeRejectedHandler` returns policy status, typically 400. |
| F38 | `@ControllerAdvice` attached only to controllers | Must not be assumed to catch all firewall rejections. |
| F39 | `permitAll("/public/**")` | Does not bypass URL/method/header validation at the firewall. |
| F40 | CORS preflight `OPTIONS` blocked due to `OPTIONS` omitted from custom method allowlist | Fix the allowlist without disabling firewall; CORS policy remains intact. |
| F41 | Semicolon/legacy header relaxed; test `/admin/**` and CSRF/roles | Authentication, authorization, and CSRF protections remain intact. |
| F42 | Logs/metrics on rejections containing query/credentials | No leak of raw URL, `Cookie`, `Authorization`, tokens, or PII. |

**Do not cram all 42 cases into a single configuration:** "default reject" and "explicitly allow" cases must run under **two distinct application contexts/test profiles**. Tests for requests rejected by the parser/WAF must run through a real gateway (not solely `MockMvc`).

### 20.1. Key Positive/Negative Pairs

- **Slash:** `/api/docs?code=AB%2F2026` passes per API contract; `/api/docs/AB%2F2026` stays rejected under Strict firewall.
- **Semicolon:** `/catalog/42;color=red` passes when allowed; `/admin;v=1/users` never bypasses authorization.
- **Method:** `PROPFIND` on the WebDAV route passes once allowlisted; `TRACE` and `PROPFIND` on unauthorized routes still fail.
- **Header:** Encoding-fixed `User-Agent` passes; values with control/newline characters remain rejected.
- **Host:** Valid trusted host passes; spoofed attacker `Host`/forwarded-host cannot alter redirect URLs.
- **Lifecycle:** Test before/after proxy changes and Spring Security/Servlet container upgrades to catch parsing drift.

## 21. Quick Diagnosis by Message and HTTP Result

| Symptom | Likely cause | Preferred fix |
| --- | --- | --- |
| "URL was not normalized" | `//`, dot segments, path rewrite, encoded traversal. | Canonicalize URL at client/trusted proxy; do not disable normalization checks. |
| "URL contained a potentially malicious String" | Encoded slash/percent/backslash/semicolon/NUL/CRLF or other blocklisted string. | Identify exact string, fix API representation, test bypass risk. |
| "HTTP method ... was not included" | Custom method or `TRACE`/empty method. | Allow specific valid method if justified; never `unsafeAllowAny`. |
| "The header name ... is not allowed" | Header name has control/invalid code point or overly narrow custom predicate. | Fix SDK/proxy/header name; adhere to HTTP standards. |
| "The header value ... is not allowed" | Unicode/ISO control/undefined charset, legacy `User-Agent`. | Inspect parsing, fix encoding at source; narrow value exception only if unavoidable. |
| "Parameter name ... not allowed" | Query parameter name contains CTL/undefined or violates custom policy. | Encode/validate, use standard keys; never allow-all. |
| Host "untrusted" | Host allowlist/trusted proxies mismatch. | Check public hostname/gateway; never trust client-supplied forwarded values. |
| 400 with no exception class in app | WAF/container/proxy rejected before Spring. | Check edge/container logs and correlation ID; do not tweak Spring fruitlessly. |
| 400 only through gateway | Rewrite/normalization/HTTP2→1.1 translation. | Compare raw/forwarded request semantics at each hop. |
| 403 with `CsrfException` | Missing/wrong CSRF token/header or missing session. | Fix CSRF integration; not a firewall rejection. |
| 401 with `AuthenticationEntryPoint` | Missing/expired/invalid credentials or session. | Check auth; do not relax firewall. |
| 404 on unusual path | Missing mapping or customized 404 rejected handler. | Check exception/handler configuration. |
| 405 with unusual method | Controller mapping unsupported; firewall may have allowed it through. | Check HTTP method mapping; do not assume firewall blocked it. |
| `MockMvc` passes but browser fails | Browser/proxy canonicalization, CSRF/CORS/cookie policy, or different test security chain. | Run E2E/HTTP integration through the real proxy. |
| Admin route misrouted after `setAllowSemicolon(true)` | Security path matcher differs from controller/`servletPath`. | Roll back; review mappings and method security. |

### 21.1. Four-Branch Decision Tree

```mermaid
flowchart TD
    A["Client receives error"] --> B{"Did app receive request ID?"}
    B -- "No" --> C["WAF/CDN/ingress/container parser"]
    B -- "Yes" --> D{"Which exception?"}
    D -- "RequestRejectedException" --> E["Servlet: HttpFirewall / FilterChainProxy"]
    D -- "ServerExchangeRejectedException" --> F["WebFlux: ServerWebExchangeFirewall"]
    D -- "CSRF/Auth/AccessDenied" --> G["Check tokens/permissions; do not edit firewall"]
    D -- "None" --> H["Handler mapping, binding, or HTTP server"]
    E --> I["Classify path/method/header/host"]
    F --> I
    I --> J["Fix client/proxy first; narrow policy change if needed"]
    J --> K["Positive + Negative + Cluster/Proxy tests"]
```

**Lowest-effort investigation order:** identify hop → exception class → single request factor causing rejection → fix canonicalization at source → security regression → canary deploy. Never start by turning off CSRF, CORS, authentication, or the firewall, or by enabling full header dumps in production.

## 22. Step-by-Step Labs with Acceptance Criteria

Prepare one Spring Boot **Servlet** demo and one **Reactive WebFlux 6.4+** demo, plus an authorized test gateway/proxy. Each app exposes:

```text
GET /public/ping            -> returns "pong"
GET /api/invoices?code=...  -> dummy invoice lookup logic
GET /api/invoices/{id}      -> path-safe ID
GET /admin/reports          -> ROLE_ADMIN only
POST /account/update        -> authenticated + CSRF token
```

Define test accounts and Authentication/CSRF in the test fixture. Never use production users or real paths containing PII, tokens, or personal order IDs.

### Lab 1 — Recognizing Firewall Rejections in Servlet

1. Run `StrictHttpFirewallRulesTest` from section 14.
2. Send `GET /public/ping`, `GET /api/a%2Fb`, `GET /api//b`, and `PROPFIND /dav` using `MockHttpServletRequest` with explicit methods.
3. Record outcomes as `ACCEPTED` or `REQUEST_REJECTED` without logging raw queries.
4. Compare with full-filter-chain `MockMvc` returning `400`.
5. Attach a `RequestRejectedHandler` enforcing a fixed status and logging redacted reason codes.

**Acceptance:** tests distinguish pre-controller firewall rejections from post-firewall `401`/`403`/`404`. `@ControllerAdvice` is not relied upon as the sole handler.

### Lab 2 — Fixing Encoded Slash at the Client

1. Confirm the business code `AB/2026` is currently sent as `/api/invoices/AB%2F2026`.
2. Test the encoded path directly against the Strict firewall.
3. Switch the client to a query parameter via `UriComponentsBuilder` or an opaque ID.
4. Send requests through the test HTTP gateway and verify there is no double encoding.
5. Probe `/admin%2F...` and `/api/../admin`; no bypass may succeed.

**Acceptance:** legitimate business requests succeed **without enabling `setAllowUrlEncodedSlash(true)`**.

### Lab 3 — Matrix Variables with Semicolons

1. With Strict defaults, confirm `/catalog/books;color=red/42` is rejected.
2. Switch the API contract to query parameters and verify tests pass.
3. If legacy support is unavoidable, run a separate `setAllowSemicolon(true)` profile.
4. Test Spring MVC/WebFlux path matching and `/admin;foo=1/users` using an under-privileged user.
5. Roll back the flag if any matcher/proxy path discrepancy appears.

**Acceptance:** semicolons are enabled only after review with positive and negative tests, without disabling the Security filter chain.

### Lab 4 — Malformed-Encoding User-Agent Header

1. Create a synthetic `X-Test-Device` or `User-Agent` header in a unit test without real user data.
2. Measure the string the container passes to Spring: code-point class, control/undefined status, encoding source.
3. Fix the SDK to send an ASCII product token or move display text to a JSON body.
4. If the SDK cannot be updated immediately, configure a time-bound, owned exact-value allowlist.
5. Test that `U+0001`, CR/LF, and invalid header names remain rejected; never use `value -> true`.

**Acceptance:** legitimate clients pass while **only one reviewed exception** changes behavior; all injection tests fail closed.

### Lab 5 — Reactive WebFlux 6.4+

1. Run `ReactiveFirewallRulesTest`/`ReactiveMatrixFirewallTest` with `StepVerifier`.
2. Keep `StrictServerWebExchangeFirewall` at defaults.
3. Enable `setAllowSemicolon(true)` in a dedicated test profile if needed.
4. Expose a `ServerExchangeRejectedHandler` returning 400 without leaking raw exceptions.
5. Test through `WebTestClient` and a Netty HTTP server behind a proxy; never call `Mono.block()`.

**Acceptance:** the Reactive error class is `ServerExchangeRejectedException`, cleanly separated from Servlet `RequestRejectedException`.

### Lab 6 — OPTIONS, CORS, and the Firewall

1. Configure a custom firewall allowing `GET`/`POST` while **intentionally omitting `OPTIONS`** in a test-only profile.
2. Have a browser send a credentialed cross-origin preflight for `X-CSRF-TOKEN`/JSON headers.
3. Confirm `OPTIONS` is blocked at the **firewall** before CORS.
4. Add `OPTIONS` back to allowed methods alongside an explicit CORS allowlist.
5. Then test `POST` without a CSRF token: **still 403**, proving CSRF was not accidentally disabled.

**Acceptance:** preflight succeeds per policy while authorization and CSRF remain enforced on the main request.

### Lab 7 — Unexpected Reverse Proxy Path Modification

1. Send a test request-target containing `%2F`/`//` directly to the local server and through ingress.
2. Correlate request IDs/traces across client, gateway, container, and Spring.
3. Identify the first hop altering encoded bytes/path segments or returning 400 itself.
4. Fix rewrite rules/URI builders with security review; avoid double decoding.
5. Test spoofed `Host`/`X-Forwarded-Host` values to ensure redirect URLs/OIDC callbacks remain unaffected.

**Acceptance:** the same semantic request is interpreted consistently across all hops, with no authorization bypass caused by proxy decoding diverging from the firewall.

### Lab 8 — Observability, Rollout, and Rollback

1. Instrument `RequestRejectedHandler`/`ServerExchangeRejectedHandler` with safe reason codes.
2. Build dashboards broken down by application, stack, method, error category, and edge route group (no high-cardinality full URIs).
3. Run the 42-case test suite on both baseline and proposed configs and compare diffs.
4. Deploy canary to a policy-appropriate subset of traffic/client IDs (never build per-user firewalls from spoofable headers).
5. Define rollback triggers: spikes in 5xx/400, unexpected acceptance on `/admin/**`, attack-pattern rejections, or header injection indicators.

**Acceptance:** documented security decision, owner, exception sunset date, negative tests, and executable rollback plan.

### Self-Check Questions

1. Why can an encoded slash `%2F` that is valid in URI grammar still be rejected by `StrictHttpFirewall`?
2. Why does `StrictHttpFirewall` have no safe flag to allow all unnormalized URLs?
3. At which layers do `RequestRejectedException` and `AccessDeniedException` differ?
4. If app logs show no request ID while the client receives 400, which layer should you inspect first?
5. Why doesn't `permitAll("/public/**")` make `/public//ping` pass automatically?
6. Between `setAllowSemicolon(true)` and converting a matrix variable into a query parameter, which option usually carries lower risk?
7. Why doesn't adding `PROPFIND` to `setAllowedHttpMethods` mean the app should allow `PROPFIND` on every resource?
8. Why is `setUnsafeAllowAnyHttpMethod(true)` an anti-pattern?
9. Why can't `setAllowedHeaderValues(Predicate)` grant an exception scoped to a single header name without additional checks?
10. Why is a non-ASCII Unicode header not necessarily malicious, yet control chars/NUL must still be blocked?
11. How do you distinguish an HTTP container parser failure from a Spring Security firewall failure?
12. What do `MockMvc` and `WebTestClient` prove, and what can only be verified through a real proxy and Netty/Servlet server?
13. Why is `@ControllerAdvice` not a general solution for `RequestRejectedException`?
14. In Reactive, how does `ServerExchangeRejectedHandler` differ from `RequestRejectedHandler`?
15. Why shouldn't `exception.getMessage()` be returned verbatim in error JSON?
16. Why can allowing encoded slashes lead to authorization bypass when proxy, container, and Spring decode differently?
17. How do you prove that a legacy header workaround did not accidentally allow CR/LF bypasses?
18. Why shouldn't a rejected `OPTIONS` request be "fixed" with `csrf.disable()`?

## 23. Checklist Before Changing a Production Firewall

| Condition | Mandatory evidence |
| --- | --- |
| **Exact rejecting hop** identified | Correlated edge/container/Spring logs and status from the first failing hop. |
| Stack-appropriate exception class | `RequestRejectedException` or `ServerExchangeRejectedException` if Spring is rejecting. |
| Secret-free reproducible request | Synthetic URL/header/method differing in only one aspect from an accepted control. |
| Path vs query/body encoding distinguished | Client URI builder code/tests and API contract. |
| Client/SDK fix attempted first | Positive test results after canonicalization without relaxing the firewall. |
| Proxy/container normalization examined | Ingress traces, redirect/forwarded trusted-host configuration. |
| If semicolon/encoded slash enabled, authorization reviewed? | Tests for `/admin/**`, traversal, encoded/double-encoded paths. |
| If HTTP method opened, `TRACE` still blocked? | Explicit allowed-methods list and method-security tests. |
| If header value opened, narrow and time-bound exception? | Exact value, owner, security sign-off, negative CTL/CRLF tests. |
| Firewall, CSRF, CORS, and headers intact | Tests for protected endpoints and security chain policies. |
| Rejection handler reflects no untrusted payload | Generic 400/404 body; no raw exception/URI/header leaks. |
| Servlet and Reactive tests match framework version | Spring Security/Boot BOM Javadoc alignment; no wrong imports. |
| Integration tested through real proxy | 1+ positive and negative test per changed policy; local vs edge compared. |
| Monitoring, canary, and rollback in place | Rejection-count dashboard and staged rollout procedure. |
| Credentials kept out of logs | Redaction across WAF/proxy, app, APM, and CI/test reports. |

**If evidence is missing on any sensitive row, halt rollout and keep Strict defaults.** This is an HTTP defense and conflict-diagnosis discipline, not an excuse to lower validation barriers just to push up `2xx` rates at any cost.

## 24. Summary

- **A firewall rejecting a "business-valid" request may be doing its job properly**, especially when path encoding, proxy rewrites, or header control characters create ambiguity.
- **Servlet `StrictHttpFirewall`** and **Reactive `StrictServerWebExchangeFirewall`** have distinct APIs, exceptions, handlers, and tests. Full Reactive firewall support starts in Spring Security 6.4+.
- **`400` does not prove Spring Security rejected the request.** Distinguish WAF/ingress/container vs firewall/filter/handler, correlate request IDs, and inspect the exception class.
- **Fix at the client/SDK/trusted proxy first:** URI builders, query parameters for slash-containing IDs, UTF-8 normalization, ASCII headers/JSON bodies. Never double-decode.
- **Relax only one justified rule:** semicolon/matrix variables, a specific HTTP method, or an exact-value legacy header. Every change needs tests covering `/admin/**`, path traversal, CR/LF, verb tampering, and CSRF.
- **Never replace the firewall with allow-all predicates, `web.ignoring`, broad `DefaultHttpFirewall`, `csrf.disable()`, or `setUnsafeAllowAnyHttpMethod(true)`** just because one client gets 400.
- **`RequestRejectedHandler`/`ServerExchangeRejectedHandler`** handle firewall rejections rather than `@ControllerAdvice`; keep public responses minimal and logs/metrics redacted.
- **Layered testing:** direct JUnit/`StepVerifier` → `MockMvc`/`WebTestClient` → HTTP integration with container/Netty and proxy → security regression & canary. In particular, encoded-path tests must verify the actual wire representation sent.

## 25. Official References

- [Spring Security — Servlet HttpFirewall (current reference)](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive ServerWebExchangeFirewall (current reference)](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security API — RequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedHandler.html)
- [Spring Security API — HttpStatusRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpStatusRequestRejectedHandler.html)
- [Spring Security API — WebSecurity.requestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/builders/WebSecurity.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security API — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Security API — ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html)
- [Spring Security API — ServerExchangeRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedException.html)
- [Spring Security API — ServerExchangeRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html)
- [Spring Security API — HttpStatusExchangeRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html)
- [Spring Security API — WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html)
- [Spring Security — Servlet Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Framework — UriComponentsBuilder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html)
- [Spring Framework — ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)
- [Spring Boot — Web Server and Forwarded Headers](https://docs.spring.io/spring-boot/reference/how-to/webserver.html)
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [OWASP — URL Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SSRF_Prevention_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
