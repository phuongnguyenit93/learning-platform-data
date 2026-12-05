# Limitations of the ALLOW-FROM Value in the Current Ecosystem

## 1. Context: Allowing Another Page to Embed Content While Preventing Clickjacking

In the **Clickjacking Protection** group of the **SPRING_SECURITY_HTTP_PROTECTION** module, we need to balance two requirements: preventing attackers from embedding our application's UI to deceive users (*clickjacking*), and supporting legitimate embedding scenarios such as partner portals, dashboards, or interactive lessons.

Suppose a system provides a report at `https://reports.example.com/embed/summary`. A customer wants to embed the report in an iframe on `https://portal.example.org`, while the system must reject any unauthorized page from embedding it. `X-Frame-Options: DENY` is too strict for this requirement; `SAMEORIGIN` is also unsuitable because the two pages have **different origins**.

In legacy deployments, you may encounter the header:

```http
X-Frame-Options: ALLOW-FROM https://portal.example.org
```

The historical intent of `ALLOW-FROM` was to permit a single specified origin to embed the document. **Today, you should not rely on this value for clickjacking protection**: it is deprecated, inconsistently supported, and may cause browsers to ignore the entire `X-Frame-Options` policy. The preferred solution in modern browsers is the **CSP `frame-ancestors`** directive sent via an HTTP response header.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain how `ALLOW-FROM` was historically used and why it is no longer trustworthy today.
2. Distinguish `ALLOW-FROM` from `DENY`, `SAMEORIGIN`, and CSP `frame-ancestors`.
3. Translate cross-origin embedding requirements into a CSP with an explicit source list.
4. Configure per-URL policies for **Spring Security Servlet** and **Reactive/WebFlux**.
5. Verify headers, browser behavior, reverse proxy impacts, and CSP/XFO conflicts.

## 2. What Did ALLOW-FROM Originally Mean?

`X-Frame-Options` (abbreviated **XFO**) is an HTTP **response** header used to control whether a document can be displayed inside a frame. Common values:

| XFO value | Intent | Assessment for new deployments |
| --- | --- | --- |
| `DENY` | Forbids embedding regardless of the parent page's origin. | Appropriate when the page has no iframe requirement whatsoever. |
| `SAMEORIGIN` | Allows embedding in a same-origin context as enforced by supporting browsers. | Appropriate for internal iframes; consider CSP `frame-ancestors 'self'` to control the ancestor chain. |
| `ALLOW-FROM https://portal.example.org` | Only one specified origin may embed. | **Obsolete, lacks support, and should not be used.** |

When inspecting legacy codebases, old documentation, or responses from long-running systems, you may see examples like:

```http
X-Frame-Options: ALLOW-FROM https://trusted.example.com
```

The core problem is that **this value was never implemented uniformly across browsers**. Seeing an older test browser honor `ALLOW-FROM` is no basis for assuming it still protects users on modern Chrome, Edge, Firefox, Safari, or embedded in-app webviews.

Additionally, the `ALLOW-FROM` model has structural design limitations:

- It provides no standardized allowlist mechanism for **multiple origins**; concatenating URLs, comma-separating values, or emitting multiple `ALLOW-FROM` headers is not a reliably compatible solution.
- It lacks flexible, consistent source expressions like CSP; improvised patterns like `ALLOW-FROM *` or wildcards do not turn it into CSP.
- How older browsers evaluated **nested frames** also provided no guarantee of checking every ancestor page like CSP `frame-ancestors` does.
- Most importantly: **unrecognized/unsupported values can be ignored**; some modern browsers ignore the entire XFO header when encountering `ALLOW-FROM`.

Therefore, assuming "`ALLOW-FROM` just prevents the partner from embedding" underestimates the risk. When a browser **ignores XFO completely**, a malicious page can embed the target page as well if no other anti-embedding policy is present.

## 3. Dangerous Side Effect: A Configuration That Looks Protective but Has No Effect

Consider the response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Frame-Options: ALLOW-FROM https://portal.example.org
```

A development team might assume: "Only `https://portal.example.org` can embed; every other site is blocked." A browser that does not support `ALLOW-FROM` can treat this header as **no valid XFO present**. If the response also lacks an enforced CSP `frame-ancestors` directive, header-based anti-embedding protection disappears.

```mermaid
flowchart TD
    A["Server returns<br/>X-Frame-Options: ALLOW-FROM ..."] --> B{"Does the browser understand<br/>the ALLOW-FROM value?"}
    B -- "Yes, in some legacy environments" --> C["Handled via browser's<br/>legacy implementation"]
    B -- "No" --> D["May ignore XFO"]
    D --> E{"Is CSP frame-ancestors<br/>enforced?"}
    E -- "Yes" --> F["Apply CSP embedding<br/>source policy"]
    E -- "No" --> G["No XFO/CSP frame-ancestors<br/>embedding barrier remains"]
```

For example, suppose a test page contains:

```html
<iframe
  src="https://reports.example.com/embed/summary"
  title="Embedded Report"
  width="920"
  height="560">
</iframe>
```

If the target page only sends `ALLOW-FROM` and the browser ignores that value, seeing the iframe render on a page **outside the intended allowlist** is a clear sign of an ineffective configuration. Never use `ALLOW-FROM` as a blind fallback in new systems.

**Do not confuse with blocking network requests:** `X-Frame-Options` primarily governs **rendering the document in a frame**; the network request itself can still be sent to the server. Whether the resource loads or a user can open the URL directly still depends on authentication, authorization, cookies, other CSP directives, and browser policies.

## 4. The Modern Replacement: CSP frame-ancestors

**Content Security Policy (CSP)** provides the `frame-ancestors` directive, declaring which sources are permitted to be **ancestors of the current document**. This is the standard way to express the policy when one or more portals need to embed an endpoint.

Example permitting the report's own origin and one portal:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.org
```

Key values to know:

| CSP `frame-ancestors` | Meaning |
| --- | --- |
| `'none'` | No ancestors are allowed to embed, including same-origin pages. |
| `'self'` | Only ancestor pages sharing the embedded document's origin. |
| `https://portal.example.org` | Only the specified origin may act as an ancestor; does not implicitly include `'self'`. |
| `'self' https://portal.example.org https://dashboard.example.net` | Allows same-origin plus the two external sources listed. |

An **origin** is the combination *scheme, host, port*. `http://portal.example.org` differs from `https://portal.example.org`; `https://portal.example.org:8443` also differs from the default HTTPS port origin. The policy must match deployed URLs and actual redirect behavior.

If iframes are nested multiple levels deep, **every ancestor page** must match the `frame-ancestors` list:

```text
https://outside.example.net       ← top-level page: not allowed
  └── https://portal.example.org   ← intermediate page: allowed
        └── https://reports.example.com/embed/summary
```

With CSP `frame-ancestors 'self' https://portal.example.org` on the report, modern browsers still refuse to embed the report because `outside.example.net` is an unauthorized ancestor. This is an important design difference compared to reasoning only about the immediate parent page.

### Distinguishing frame-ancestors, frame-src, and CORS

| Mechanism | Where must it be configured? | Which question does it answer? |
| --- | --- | --- |
| CSP `frame-ancestors` | **Response of the embedded page** | Who is allowed to embed *me*? |
| CSP `frame-src` | **Response of the parent page** | Which sources am I allowed to load into an iframe? |
| `X-Frame-Options` | **Response of the embedded page** | May my page render in a frame under XFO policy? |
| CORS / `Access-Control-Allow-Origin` | Response of APIs/resources shared cross-origin | Which origin's JavaScript can read the response in CORS-governed requests? |

Allowing CORS does not let an iframe bypass XFO/CSP `frame-ancestors`. And `frame-src` on the portal cannot force a report that forbids embedding to render.

### Two Important CSP Rules

1. `frame-ancestors` only takes effect in the **`Content-Security-Policy` HTTP response header**; writing it in `<meta http-equiv="Content-Security-Policy">` has no effect for this directive.
2. `frame-ancestors` **does not inherit from `default-src`**. Even if a CSP includes `default-src 'none'`, you must still declare `frame-ancestors 'none'` separately if you want to prevent embedding.

A policy sent via `Content-Security-Policy-Report-Only` helps monitor violations, but **does not itself block embedding**. To enforce restrictions, send the policy via `Content-Security-Policy`.

## 5. Conflicts Between X-Frame-Options and CSP to Anticipate

Applications migrating away from XFO `ALLOW-FROM` can accidentally emit **two conflicting policies**. According to the CSP specification, when an enforced CSP `frame-ancestors` directive is present, modern CSP-compliant browsers use that directive instead of `X-Frame-Options`. However, some legacy browsers may apply XFO differently. Do not rely on conflicts to manage compatibility.

| Returned headers | Consequence |
| --- | --- |
| `X-Frame-Options: ALLOW-FROM https://portal.example.org`, no CSP | **No guaranteed protection**: unsupported browsers may ignore XFO. |
| `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` | Both deny all iframes; ideal for pages that should never be embedded. |
| `X-Frame-Options: SAMEORIGIN` and CSP `frame-ancestors 'self'` | Both align on allowing same-origin and blocking external origins. |
| `X-Frame-Options: DENY` and CSP `frame-ancestors https://portal.example.org` | **Conflicting intent**; older browsers may block the portal even though CSP permits it. |
| No XFO and CSP `frame-ancestors 'self' https://portal.example.org` | Standard way to allow an external portal in CSP-capable browsers; evaluate legacy browser support. |

Specifically, **there is no modern, widely supported `X-Frame-Options` value to replace a multi-origin CSP allowlist**. If cross-origin embedding is required, you cannot simultaneously demand strict protection from an old browser that only understands `DENY` and expect that same browser to allow an external portal via a CSP directive it does not understand. This is a **real compatibility boundary that must be documented**.

A response can carry multiple CSP headers added jointly by Spring Security, a reverse proxy, or a CDN. **All enforced policies take effect**, and their combined intersection can be stricter than intended. For example:

```http
Content-Security-Policy: frame-ancestors https://portal.example.org
Content-Security-Policy: frame-ancestors 'none'
```

Even though the first policy allows the portal, the second policy still blocks every ancestor. Inspect **all headers in the final response**, not just what is declared in Java.

## 6. Safe Migration Strategy Away from ALLOW-FROM

When encountering `X-Frame-Options: ALLOW-FROM ...` in a legacy application, proceed based on actual iframe requirements:

| Actual requirement | Recommended policy |
| --- | --- |
| Page does not need embedding | `X-Frame-Options: DENY`, optionally plus CSP `frame-ancestors 'none'`. |
| Only same-origin embedding needed | `X-Frame-Options: SAMEORIGIN` and CSP `frame-ancestors 'self'`. |
| One or a few external portals embed specific endpoints | CSP `frame-ancestors` listing allowed origins **on those endpoints**; avoid conflicting XFO headers, keep `DENY` elsewhere. |
| Must support browsers without CSP `frame-ancestors` | Assess actual support requirements; consider a same-origin architectural setup or drop that embed path, since `ALLOW-FROM` is not a reliable fallback. |

### Migration Example

**Before migration (unsafe to rely on):**

```http
GET /embed/summary
X-Frame-Options: ALLOW-FROM https://portal.example.org
```

**After migration specifically for `/embed/**`:**

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: frame-ancestors 'self' https://portal.example.org
```

There is no longer an `X-Frame-Options` header on this response because the portal embeds from a **different origin**. For remaining pages such as `/account` or `/admin`:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

This is the **deny by default, open by URL** model. Ensure the matcher covers only the exact pages truly intended for embedding—never include password-change, payment, or admin screens inside `/embed/**`.

Beyond anti-embedding policies, the report endpoint must still enforce authentication, data-view authorization, CSRF on state-changing operations, and other security headers. Allowing a portal to act as a parent page **does not mean the portal gains permission to read every user's data**.

## 7. Spring Security Servlet Configuration

Spring Security for Servlet uses `HttpSecurity` and `SecurityFilterChain`. With default security headers enabled, Spring Security emits `X-Frame-Options: DENY`. Therefore, on pages that must be embedded by an external portal, **disable XFO specifically on that chain** and add CSP `frame-ancestors`; do not disable all security headers.

Example with two route groups for a reporting system:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain embeddableReportChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/embed/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.example.org")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain defaultChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

Expected output when requests hit the intended chain:

| Response URL | XFO | CSP `frame-ancestors` |
| --- | --- | --- |
| `/embed/summary` | No XFO written by the embed chain | `'self' https://portal.example.org` |
| `/embed/chart` | No XFO written by the embed chain | `'self' https://portal.example.org` |
| `/account/password` | `DENY` | `'none'` |
| `/admin/settings` | `DENY` | `'none'` |

`@Order(1)` ensures the chain with `securityMatcher("/embed/**")` is evaluated before the unrestricted fallback chain. Swapping order or misconfiguring the matcher can cause responses to receive the wrong policy. `authenticated()` here is minimal scaffolding to focus on headers; production apps must add proper authorization rules per role and resource.

**Common pitfall:**

```java
// Do not use just to allow a portal's iframe.
.headers(headers -> headers.disable())
```

This disables **all** security headers managed by Spring Security on the chain, not only `X-Frame-Options`. Use `frameOptions(frame -> frame.disable())` only on responses designed to rely on CSP `frame-ancestors`.

## 8. Spring Security Reactive / WebFlux Configuration

With WebFlux, the APIs are `ServerHttpSecurity` and `SecurityWebFilterChain`; the design principle remains identical to Servlet: allow cross-origin embedding only on `/embed/**` and keep blocking policies everywhere else.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain embeddableReportChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/embed/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.example.org")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain defaultChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame
                    .mode(XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

In both Servlet and Reactive, **you do not need to and should not try to emit `X-Frame-Options: ALLOW-FROM` by writing raw headers manually**. `deny`, `sameOrigin`, and `disable` (or the corresponding WebFlux modes) cover the practical XFO options; external-origin requirements belong in CSP.

If Spring Security, Nginx, a gateway, or a CDN jointly process the response, check whether an outer layer re-adds `X-Frame-Options: DENY`, and watch closely for duplicated CSP headers.

## 9. Testing: Correct Headers Alone Are Not Enough—Verify in a Browser

Testing should separate **response configuration** from **iframe rendering behavior**. Set up two test endpoints:

- `https://reports.example.com/embed/summary`: allowed to be embedded from `https://portal.example.org` via CSP.
- `https://reports.example.com/account`: embedding forbidden via `DENY` and `frame-ancestors 'none'`.

### 9.1. Servlet: MockMvc

With `spring-security-test`, a test controller returning `200 OK` when user `viewer` is authenticated:

```java
mockMvc.perform(get("/embed/summary").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors 'self' https://portal.example.org"));

mockMvc.perform(get("/account").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));
```

This is an illustrative test body; you need `MockMvc` setup, controllers, and static imports for `get`, `user`, `status`, and `header`. If the actual CSP policy includes additional directives, adjust assertions to verify the **intended `frame-ancestors`** rather than matching the entire string verbatim.

### 9.2. Reactive: WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/embed/summary")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors 'self' https://portal.example.org");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");
```

`mockUser` is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. Both Servlet and WebFlux should have dedicated tests for security chains/routes serving sensitive HTML content.

### 9.3. Browser Experiment in a Controlled Environment

To build a simple model on localhost, run the test application at `http://localhost:8080` and temporarily change the allowed CSP origin in the **development environment** to `http://localhost:9090`. Never use such HTTP test URLs in production.

Legitimate page served from `http://localhost:9090`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Test Portal</title></head>
<body>
  <h1>Embedded Report from Test Application</h1>
  <iframe
    src="http://localhost:8080/embed/summary"
    title="Report"
    width="900"
    height="500"></iframe>
</body>
</html>
```

Create another parent page at `http://localhost:9091` with a similar iframe. If the report response sends `frame-ancestors 'self' http://localhost:9090`, expected outcomes:

| Parent page | Iframe target | Expected result |
| --- | --- | --- |
| `http://localhost:9090` | `http://localhost:8080/embed/summary` | Can render if permissions and other policies permit. |
| `http://localhost:9091` | `http://localhost:8080/embed/summary` | Blocked by CSP `frame-ancestors`. |
| `http://localhost:8080` | `http://localhost:8080/embed/summary` | Can render because CSP includes `'self'`. |
| `http://localhost:9090` | `http://localhost:8080/account` | Blocked by XFO `DENY` and CSP `'none'`. |
| External page embeds portal, portal embeds report | `/embed/summary` | Refused if the external page is not in `frame-ancestors`. |

Inspect the **Network** tab to read the exact response of `/embed/summary`, and the **Console** to view CSP/XFO messages. If the request redirects to a login page, check headers on the **final response**; `SameSite` cookies, third-party cookie restrictions, expired sessions, or CSP on the parent page can all affect whether the iframe renders.

Inspect headers with:

```bash
curl -i http://localhost:8080/embed/summary
curl -i http://localhost:8080/account
```

`curl` checks headers on the returned response, but does not simulate browser enforcement of frame policies. When an endpoint requires login, a `302`/`401` response may differ from the HTML response received after authentication, so do not draw conclusions from an unauthenticated request.

## 10. Common Pitfalls When Replacing ALLOW-FROM

### "Switched to CSP, yet the legitimate portal still cannot embed"

Check whether the report response still contains `X-Frame-Options: DENY` or `SAMEORIGIN`, especially headers injected by a reverse proxy/CDN. Check whether multiple enforced CSP headers coexist and another policy contains `frame-ancestors 'none'`. Verify the exact origin: scheme, hostname, port, final URL after redirects, and the entire frame ancestor chain.

### "Chrome did not block the iframe even though the response had ALLOW-FROM"

This is the classic risk of an unsupported XFO value: the browser can ignore XFO. Remove reliance on `ALLOW-FROM` and add an appropriate `frame-ancestors` directive rather than trying to patch it by adding an origin list inside the XFO header.

### "Added CSP in a meta tag, yet unknown pages can still embed"

`frame-ancestors` has no effect in a meta CSP tag. Configure CSP via the **HTTP response header** sent by Spring Security or the content-serving layer. If CSP is only sent in `Report-Only` mode, the browser logs violations without enforcing a block.

### "Declared default-src 'none', so assumed all iframes were blocked"

`default-src` does not substitute for `frame-ancestors`. `default-src 'none'` restricts resource loading for the document via CSP's fallback mechanism, but **does not prevent other pages from embedding that document**. To forbid embedding, use `frame-ancestors 'none'` (and optionally keep `X-Frame-Options: DENY`).

### "Opened CORS and cookies, yet the iframe is still blank"

CORS does not grant UI embedding permission. Check CSP `frame-ancestors` on the child response and `frame-src` on the parent page. Once frame policies are resolved, authentication, authorization, session cookies, and third-party cookie restrictions can still cause content not to render as expected.

### "Tested headers accurately locally, but production behaves differently"

Traffic may traverse multiple layers: Spring Security -> web server -> reverse proxy -> CDN -> browser. One layer may overwrite headers, add XFO, add CSP, or redirect to a login page. Compare the **response delivered to the browser** against the intended configuration, checking all endpoints and duplicate headers. If changes are needed, fix the layer emitting the wrong policy and retest via the production URL.

## 11. Applied Exercises and Self-Assessment Questions

**Exercise 1 — Failure analysis.** An API returns HTML with:

```http
X-Frame-Options: ALLOW-FROM https://partners.example.net
```

There is no CSP `frame-ancestors`. The development team concludes: "Every page except the partner is blocked." Explain why that conclusion is unreliable and propose a replacement policy if only `https://partners.example.net` may embed this HTML page.

**Exercise 2 — Configuration decision.** An application has `/account/change-password`, `/admin/users`, and `/embed/report`. Only `/embed/report` needs to appear inside an iframe on `https://portal.example.org`. Design two security chains and determine which headers the first two responses must have, which headers the report response must have, and why `headers.disable()` should not be used.

**Exercise 3 — Finding conflicts.** The report response has:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors https://portal.example.org
Content-Security-Policy: frame-ancestors 'none'
```

Explain why the portal does not display the report even in a CSP-supporting browser; fix the policy per product requirements and describe how to verify in a browser afterward.

**Suggested answers:** (1) `ALLOW-FROM` can be ignored; use CSP `frame-ancestors https://partners.example.net` on embeddable HTML without emitting a conflicting XFO. (2) Sensitive pages use `DENY`/`'none'`; `/embed/report` uses `frame-ancestors` specifying the portal origin, scoped by path, preserving all other protective headers. (3) The second CSP `frame-ancestors 'none'` blocks completely regardless of the first policy allowing it; XFO `DENY` can also block in older browsers. Remove the conflicting policy at whichever layer emits it, then test with the valid portal, an external site, and every ancestor page in the frame chain.

## 12. Key Takeaways

`X-Frame-Options: ALLOW-FROM` is **legacy syntax no longer suitable for clickjacking protection in modern browser ecosystems**. Browsers that do not understand this value can ignore XFO altogether, creating **risk of unintended embedding**. When iframes from one or more specific origins are needed, migrate to **HTTP CSP `frame-ancestors`**, scope exceptions by path, keep `DENY` on non-embeddable pages, enforce authorization, and verify the final response in a browser. With Spring Security, these principles apply equally to both Servlet and Reactive; only the DSL and security chain types differ.
