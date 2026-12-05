# Coordinating X-Frame-Options and CSP Across Browsers

## 1. Why Must an Application Consider Both Mechanisms?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, HTTP and browser protection layers must work together when an application is deployed across Spring Security, web servers, reverse proxies, and diverse browsers. Within the **Clickjacking Protection** group, the two primary defenses against *clickjacking* are:

- The **`X-Frame-Options` (XFO)** HTTP response header with common values `DENY` and `SAMEORIGIN`.
- The **`frame-ancestors`** directive inside the **`Content-Security-Policy` (CSP)** HTTP response header.

Clickjacking occurs when a malicious website embeds an application's UI inside a frame and places overlays so users believe they are clicking a harmless button while actually interacting with the legitimate UI underneath. The **Same-Origin Policy** generally stops the malicious site from reading a cross-origin iframe's DOM, but does not prevent users from clicking the UI displayed inside the iframe.

Suppose a reporting system has three URLs:

| Path | Business need | Intended policy |
| --- | --- | --- |
| `https://app.example.com/account` | Account page, no embedding needed | Forbid all frames. |
| `https://app.example.com/widgets/chart` | Widget embedded within the same application | Allow only same-origin ancestors. |
| `https://app.example.com/embed/report` | Report embedded at `https://portal.partner.example` | Allow partner portal and optionally same-origin. |

You cannot use the exact same header for all three URLs and still meet requirements accurately. Furthermore, **modern browsers and legacy browsers can process XFO/CSP pairs differently**, so policies must be designed consistently and tested against the product's real target browser matrix.

### Learning Outcomes

After this lesson, learners can determine precedence between XFO and CSP `frame-ancestors`, spot conflicting configurations, select policies per route, configure **Spring Security Servlet and Reactive**, test browser behavior, and diagnose headers modified during deployment.

## 2. X-Frame-Options and frame-ancestors Both Control Embedding

**XFO** is an HTTP response header on the **embedded** document:

```http
X-Frame-Options: DENY
```

It tells the browser to refuse rendering the response in a frame regardless of the parent page's origin. If replaced with:

```http
X-Frame-Options: SAMEORIGIN
```

supporting browsers can permit embedding in a same-origin context while blocking external-origin sites. "Same origin" depends on **scheme, host, and port**; `https://app.example.com` and `https://portal.app.example.com` are two distinct origins.

**CSP `frame-ancestors`** also sits on the embedded document's response, but expresses an explicit list of ancestors:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
```

This means every ancestor page in the iframe chain must match `'self'` of the embedded page or `https://portal.partner.example`. In multi-level nested iframes, **every ancestor** must be valid; checking only the immediate parent is insufficient.

| Purpose | XFO | CSP `frame-ancestors` |
| --- | --- | --- |
| Forbid all iframes | `DENY` | `'none'` |
| Allow same-origin only | `SAMEORIGIN` | `'self'` |
| Allow one or more external origins | No modern, widely supported XFO value to create an allowlist | List origins explicitly, e.g., `'self' https://portal.partner.example` |
| Control all ancestors of nested iframes | Verification behavior across older browsers/versions is inconsistent | `frame-ancestors` model checks the entire ancestor chain |
| Placing inside HTML `<meta>` | Not a mechanism for applying XFO | `frame-ancestors` **has no effect in a meta CSP** |

The XFO value `ALLOW-FROM https://origin.example` is legacy syntax that is **not consistently supported by modern browsers**. A browser that does not recognize it may ignore XFO, leaving anti-embedding protection ineffective without an appropriate CSP. Do not use `ALLOW-FROM` for partner embedding.

## 3. Precedence Rules: Why You Cannot Guess by Taking the Intersection

Under the modern CSP model, when a response carries an **enforced CSP `frame-ancestors` directive**, specification-compliant browsers must **ignore `X-Frame-Options` for controlling embedding of that document**. Thus, XFO and CSP `frame-ancestors` here do not simply combine as an intersection of both constraints.

```mermaid
flowchart TD
    A["Browser receives HTML response<br/>requested inside an iframe"] --> B{"Is enforced CSP<br/>frame-ancestors present?"}
    B -- "Yes, browser supports it" --> C["Evaluate all ancestors<br/>using CSP frame-ancestors"]
    B -- "No or unsupported" --> D{"Does browser support<br/>valid X-Frame-Options?"}
    D -- "Yes" --> E["Apply XFO per<br/>browser implementation"]
    D -- "No" --> F["No embedding barrier<br/>from these two mechanisms"]
    C --> G["Allow or refuse<br/>document rendering"]
    E --> G
```

**Point of caution:** some older browsers do not fully obey this precedence rule. They may still enforce XFO even when a valid `frame-ancestors` directive is present, or may not support `frame-ancestors` at all. Therefore, **do not design a system relying on two conflicting headers just because modern browsers allow it**.

### 3.1. Consistent Pair: Deny All

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

Both values share the same goal: disallow every website from embedding the page, including same-origin pages. CSP-capable browsers enforce `'none'`; older XFO-only browsers enforce `DENY`. This is a clean pairing for account pages, admin screens, or sensitive data operations.

### 3.2. Consistent Pair: Internal Embedding

```http
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'self'
```

Both values restrict embedding to same-origin contexts. CSP `frame-ancestors` also enforces strict checking across **all ancestors** in nested iframe chains on supporting browsers. If an intermediate or top-level page has a different origin, the child document's CSP `'self'` rejects it.

### 3.3. Conflicting Pair: Partner Embedding

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
```

If the portal is at `https://portal.partner.example`, a modern browser supporting enforced CSP may **allow** the portal to embed the page per `frame-ancestors`. However, an older browser that only understands XFO or prioritizes XFO may **refuse** it. Results will be inconsistent across customer environments.

The solution for endpoints requiring cross-origin embedding is **not to emit XFO `DENY`/`SAMEORIGIN` on that endpoint**, use a CSP `frame-ancestors` allowlist, and clearly define browser support requirements. On browsers lacking CSP `frame-ancestors` support, this configuration **does not provide the same level of anti-embedding protection**. If those users must be supported, reconsider the embedding architecture or supported browser scope.

## 4. Behavior Matrix Across Browser Groups

Do not describe support by assuming "all Chrome/Firefox/Safari versions behave identically" or quoting unverified version numbers. The matrix below groups browsers by **standards compliance capabilities**. When defining product support, test on the actual browser versions committed for the product.

| Target page response | Browser enforcing CSP `frame-ancestors` per standard | Browser understanding valid XFO only | Risks / notes |
| --- | --- | --- | --- |
| `XFO: DENY`, no `frame-ancestors` | Blocked by XFO | Blocked by XFO | Suitable for non-embeddable pages. |
| `XFO: DENY` + `frame-ancestors 'none'` | Blocked by CSP | Blocked by XFO | Unified intent. |
| `XFO: SAMEORIGIN` + `frame-ancestors 'self'` | Same-origin allowed per CSP | Per XFO `SAMEORIGIN` behavior | Test nested iframes if supporting legacy browsers. |
| No XFO + `frame-ancestors https://portal.partner.example` | Only listed sources may be ancestors | No anti-embedding policy from these headers | Define supported browser scope. |
| `XFO: DENY` + `frame-ancestors https://portal.partner.example` | Portal may embed per CSP | Portal denied by XFO | **Conflict** across browsers. |
| `XFO: ALLOW-FROM https://portal.partner.example`, no CSP | May be unprotected because XFO is invalid/unsupported | Legacy-browser-dependent behavior | Avoid using. |
| `XFO: DENY` + CSP only in `Report-Only` | Still blocked by XFO | Still blocked by XFO | Report-Only does not turn into an enforced anti-embedding CSP. |

`XFO` in the table is an abbreviation for the `X-Frame-Options` header, not an actual HTTP header name. Being permitted by the anti-embedding policy **does not guarantee the iframe will render**: authentication, authorization, the parent page's CSP `frame-src`, session cookies, sandboxing, mixed content, and page load errors can still block the embed flow.

### Special Note on CSP Report-Only

`Content-Security-Policy-Report-Only` does not enforce blocking like `Content-Security-Policy`. Under CSP processing rules, `frame-ancestors` provides no active anti-embedding defense when placed only in a monitoring policy. Never remove XFO `DENY` simply because you added `frame-ancestors` to a Report-Only header.

```http
X-Frame-Options: DENY
Content-Security-Policy-Report-Only: frame-ancestors https://portal.partner.example
```

This response is still blocked by `X-Frame-Options: DENY` in XFO-supporting browsers. When genuinely intending to permit partner embedding, move the endpoint's policy into an enforced **`Content-Security-Policy`** header and drop the conflicting XFO.

## 5. Commonly Misunderstood CSP Rules When Coordinating Headers

### 5.1. `frame-src` Differs from `frame-ancestors`

The **parent page** controls which sources may be loaded into an iframe via `frame-src`:

```http
Content-Security-Policy: frame-src https://app.example.com
```

The **child page** controls who may embed it via `frame-ancestors`:

```http
Content-Security-Policy: frame-ancestors https://portal.partner.example
```

A parent page with a valid `frame-src` still cannot force a child page to render if the child refuses embedding. Likewise, a child page allowing embedding via `frame-ancestors` does not let the parent load it if the parent's `frame-src` forbids that source.

### 5.2. `default-src` Does Not Protect "Who May Embed Me"

`frame-src` falls back through `child-src` then `default-src` in CSP. Conversely, `frame-ancestors` **does not inherit from `default-src`**.

```http
Content-Security-Policy: default-src 'none'
```

A response with only the header above **does not automatically prevent other websites from embedding that page**. If the page should not be embedded, explicitly add `frame-ancestors 'none'` and consider keeping XFO `DENY`.

### 5.3. `frame-ancestors` Only Works in Response Headers

```html
<!-- Has no protective effect for anti-embedding via frame-ancestors. -->
<meta
  http-equiv="Content-Security-Policy"
  content="frame-ancestors 'none'">
```

Browsers do not apply `frame-ancestors` from a `<meta>` CSP tag. For SPAs or static pages, configure the policy via your web server, CDN, reverse proxy, or Spring Security so the HTTP response actually carries an enforced header.

### 5.4. Multiple CSPs Do Not Merge into a Broader Allowlist

For example, both the application and a proxy emit CSP:

```http
Content-Security-Policy: frame-ancestors https://portal.partner.example
Content-Security-Policy: frame-ancestors 'none'
```

The browser enforces **both CSPs**. The second policy forbids all ancestors, so the portal is denied even though the first policy permits it. Never interpret two CSPs as a **union** of allowed sources.

Repeating identically named directives within one policy is also not how you extend an allowlist. Write one clear `frame-ancestors` directive listing all valid sources, and inspect every actual CSP header in the final response.

## 6. Choosing Policies by URL Group

Instead of trying to create one site-wide setting, classify pages by embedding need:

| Route group | XFO policy | CSP policy |
| --- | --- | --- |
| `/account/**`, `/admin/**`, sensitive pages with no iframe need | `DENY` | `frame-ancestors 'none'` |
| `/widgets/**` used only within the same origin | `SAMEORIGIN` | `frame-ancestors 'self'` |
| `/embed/**` for an external portal | Do not emit XFO from this chain | `frame-ancestors 'self' https://portal.partner.example` |

Keep `'self'` in `/embed/**` only if the application itself needs internal embedding. If only the external portal should embed it, omit `'self'`. For multiple partners, add space-separated explicit origins; limit wildcards and avoid `https:` because nearly any HTTPS site could become an ancestor.

This is an architectural decision tied to **browser support**:

- If strict compatibility with very old XFO-only browsers is mandatory, pages **without iframe needs** remain protected by `DENY`, and **same-origin** pages can use `SAMEORIGIN`.
- If **external origins** must embed content, XFO offers no reliable modern allowlist. CSP is the right mechanism for supporting browsers; users on unsupported browsers receive weaker anti-embedding protection. Document this support boundary clearly before launch.
- Never blindly reflect `Origin` or `Referer` request headers into `frame-ancestors`. The origin list must come from trusted server configuration tied to the right resource/tenant group.

## 7. Spring Security Servlet Configuration Across Three Page Groups

Spring Security Servlet uses `HttpSecurity` and `SecurityFilterChain`. With default security headers enabled, Spring Security usually emits **`X-Frame-Options: DENY`**; a general CSP is not added automatically. To use `SAMEORIGIN` or per-route CSP, configure them explicitly.

The example below uses three chains: partner pages, internal widgets, and everything else. In each chain, real-world authentication/authorization rules must be added per your application model.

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
    SecurityFilterChain partnerEmbed(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/embed/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.partner.example")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain internalWidgets(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/widgets/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.sameOrigin())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'self'")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain otherPages(HttpSecurity http) throws Exception {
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

**Key points about the chains:**

1. `@Order(1)`/`@Order(2)` ensure specific matchers are evaluated before the fallback chain.
2. `frameOptions(frame -> frame.disable())` **only disables XFO in the `/embed/**` chain**, where the CSP allowlist replaces it.
3. `frameOptions(frame -> frame.sameOrigin())` keeps internal widgets on `SAMEORIGIN`, matching `frame-ancestors 'self'`.
4. The final chain enforces `DENY` and `'none'` on all remaining paths, preventing embedding permissions from leaking beyond what is needed.
5. **Never use `headers(headers -> headers.disable())`** just to let a portal embed a report: that disables the entire suite of Spring Security-managed security headers on the chain.

`authenticated()` only expresses requiring login; real applications must verify roles, tenants, report permissions, and CSRF on state-changing actions. Allowing a portal to embed does not grant permission to view another user's data.

## 8. Spring Security Reactive / WebFlux Configuration

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`. The headers received by the browser match Servlet, while the configuration and matcher APIs differ:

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
    SecurityWebFilterChain partnerEmbed(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/embed/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.partner.example")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain internalWidgets(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/widgets/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.mode(
                    XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'self'")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain otherPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.mode(
                    XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

When testing Servlet and WebFlux, compare the **actual HTTP responses** rather than assuming differences from filter vs. web-filter mechanics. Even though the DSLs differ, the embedding policies received by the browser are still XFO/CSP; proxy or legacy-browser conflicts can arise in either stack.

## 9. Browser Experiment: Recognizing Policy Differences

Practice on **an application and test account you control**. Configure Spring Security locally with:

- HTML application at `http://localhost:8080` exposing `/account`, `/widgets/chart`, and `/embed/report`.
- Legitimate portal page at `http://localhost:9090`.
- Cross-origin test page at `http://localhost:9091`.

In the **test environment**, set the CSP for `/embed/**` to:

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:9090
```

Verify there is no XFO on `/embed/report`, `SAMEORIGIN`/`'self'` on `/widgets/chart`, and `DENY`/`'none'` on `/account`.

### 9.1. Create the Portal Page and Cross-Origin Test Page

Serve the same HTML below on both servers 9090 and 9091:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Embedding Policy Check</title>
</head>
<body>
  <h1>Test Parent Page</h1>
  <iframe
    src="http://localhost:8080/embed/report"
    title="Report"
    width="900"
    height="500"></iframe>
</body>
</html>
```

When policies and access permissions align, **9090** can embed the report; **9091** is refused because it is not listed in `frame-ancestors`.

### 9.2. Test Matrix Distinguishing Both Mechanisms

| Parent page source | Target document | Policies on target response | Expected result in CSP-supporting browsers |
| --- | --- | --- | --- |
| `localhost:9090` | `localhost:8080/embed/report` | No XFO, `frame-ancestors 'self' http://localhost:9090` | Can render. |
| `localhost:9091` | `localhost:8080/embed/report` | Same as above | Blocked by CSP. |
| `localhost:8080` | `localhost:8080/widgets/chart` | `SAMEORIGIN` and `'self'` | Can render. |
| `localhost:9090` | `localhost:8080/widgets/chart` | Same as above | Blocked. |
| `localhost:8080` | `localhost:8080/account` | `DENY` and `'none'` | Blocked despite same origin. |
| `localhost:9090` | `localhost:8080/account` | Same as above | Blocked. |

### 9.3. Testing Conflicting XFO and CSP

On a **demo endpoint with no real actions**, temporarily configure:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors http://localhost:9090
```

A modern browser compliant with enforced CSP `frame-ancestors` can embed from 9090 despite `XFO: DENY`; an older or non-CSP-compliant browser may refuse it. Use this setup solely to **observe the difference**, then restore a consistent configuration. Never leave a conflicting header pair on production endpoints.

### 9.4. What to Observe During Testing?

1. Open **DevTools → Network**, select the response **for the iframe URL itself**, and inspect `X-Frame-Options` and all `Content-Security-Policy` headers. If the request redirects to login, also inspect the final HTML response after redirect.
2. Open **Console** and read `frame-ancestors` or XFO violation messages. Never conclude solely from a blank iframe, which could also stem from authentication, cookies, the parent page's CSP `frame-src`, or mixed content.
3. Repeat across **the browsers/versions the product actually supports**, including desktop, mobile, and embedded webviews if in scope.
4. Test **multi-level nested** iframes: every ancestor must match the target document's CSP.
5. Compare responses through **reverse proxies/CDNs and production-like HTTPS**, not only direct Spring Boot localhost responses.

Inspect headers with:

```bash
curl -i http://localhost:8080/account
curl -i http://localhost:8080/widgets/chart
curl -i http://localhost:8080/embed/report
```

`curl` shows the headers received for that request, but **does not enforce browser iframe rules**. If a route requires login, an unauthenticated `curl` response may be a `302` or `401` rather than the document to check; use an authenticated request or DevTools Network in an authenticated test session.

## 10. Automating Header Tests in Servlet and Reactive

HTTP regression tests catch routes accidentally moved to the wrong security chain or refactors that drop `frame-ancestors`. The examples assume endpoints returning `200 OK` for user `viewer`, `spring-security-test`, and configured `MockMvc`/`WebTestClient`.

### 10.1. Servlet — MockMvc

```java
mockMvc.perform(get("/account").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));

mockMvc.perform(get("/widgets/chart").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "SAMEORIGIN"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'self'"));

mockMvc.perform(get("/embed/report").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors 'self' https://portal.partner.example"));
```

These are **illustrative test bodies** requiring controllers/fixtures and static imports from `MockMvcRequestBuilders`, `SecurityMockMvcRequestPostProcessors`, and `MockMvcResultMatchers`. If your application's CSP includes multiple directives, assert the expected directive rather than assuming the entire CSP has only one directive.

### 10.2. Reactive — WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/widgets/chart")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "SAMEORIGIN")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'self'");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/embed/report")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors 'self' https://portal.partner.example");
```

`mockUser` is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. Automated header tests **do not replace** browser tests; to verify XFO/CSP handling, open real iframes in target browsers.

## 11. Diagnosing Common Deployment Conflicts

### "The partner portal displays on this browser, yet is blocked on another browser"

Check whether the response emits **XFO `DENY` or `SAMEORIGIN` alongside an external-origin CSP allowlist**. Modern browsers prioritize enforced `frame-ancestors`; some older browsers may still apply XFO. When business needs require external origins, remove the conflicting XFO on that specific endpoint and verify CSP support across required browsers.

### "Spring Security removed XFO, yet Network still shows DENY"

Nginx, Apache, a gateway, ingress, or CDN may inject a default header. Inspect the **final response reaching the browser** and identify which tier adds the header. Disabling XFO on a `SecurityFilterChain` only affects that chain's header writer; it does not strip headers added by other tiers.

### "Allowed the portal, yet Console reports frame-ancestors 'none'"

Check whether the response carries **multiple enforced CSPs**. If a policy from Spring permits the portal while another policy from a proxy contains `frame-ancestors 'none'`, embedding remains forbidden. Fix the policy at the layer emitting the conflict; do not try adding yet another policy to "widen" it, because concurrent enforced CSPs only tighten restrictions.

### "Added CSP in HTML, yet unknown websites still embed it"

`frame-ancestors` has no effect inside `<meta>` CSP. Send `Content-Security-Policy` on the target page's HTTP response. `default-src 'none'` also does not replace `frame-ancestors 'none'`.

### "Enabled CORS, yet the iframe is still blank"

CORS controls when cross-origin JavaScript may access responses. CORS **does not permit UI embedding** against `X-Frame-Options` or `frame-ancestors`. Meanwhile, a portal having `frame-src` allowing the report is insufficient if the report refuses to be embedded.

### "The iframe response redirects to the login page"

The `/embed/report` request may return a redirect to `/login`. Login page headers are typically stricter and rightly forbid embedding. Inspect the final URL, session, `SameSite` cookies, third-party cookie policies, and account permissions. Design an out-of-iframe login flow when needed rather than opening all login routes to embedding just to fix display errors.

### "Works in staging, fails in production"

Compare policies after processing by web servers, proxies, and CDNs; verify the partner's real origin (scheme, host, port), HSTS/HTTPS, mixed HTTP content inside HTTPS pages, caching, and error responses. A passing header in a unit test does not guarantee the production response matches.

## 12. Applied Exercises

**Exercise A — Predicting precedence.** Response of `/embed/report`:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors https://portal.partner.example
```

Predict the difference between a modern browser supporting `frame-ancestors` and a browser that only understands XFO. Explain why this header pair should be fixed.

**Exercise B — Evaluating a consistent pair.** For `/account` returning `DENY` and `frame-ancestors 'none'`, predict behavior when the parent page is same-origin, cross-origin, and when the user opens the URL directly in a tab.

**Exercise C — Proxy error.** Spring Security sends `frame-ancestors https://portal.partner.example` for `/embed/report`, while the CDN adds `frame-ancestors 'none'`. Explain why embedding is blocked and propose how to inspect and fix it.

**Exercise D — Target browser selection.** A portal needs to embed a cross-origin report, yet one group of users uses an older browser lacking CSP `frame-ancestors` support. Can `ALLOW-FROM` serve as a reliable fallback? What design options should be discussed with the product team?

**Exercise E — Regression testing.** Design header tests for `/account`, `/widgets/chart`, and `/embed/report` and test iframes using same-origin and cross-origin parent pages. Add a nested-iframe scenario to verify CSP checks all ancestors.

**Answer hints:** A — browsers supporting enforced CSP can let the portal embed, while XFO-only browsers block it; remove conflicting XFO on that specific embeddable endpoint. B — both iframes are blocked; opening directly can render when authorized. C — CSPs are enforced simultaneously and the `'none'` policy forbids all ancestors; locate the CDN tier emitting the header and fix it there. D — `ALLOW-FROM` is not a reliable fallback; consider same-origin architecture, UX flow changes, or updating supported browser requirements. E — verify response headers with MockMvc/WebTestClient and confirm rendering behavior in real browsers.

## 13. Summary and References

**`X-Frame-Options` and CSP `frame-ancestors` both aim to prevent unwanted websites from embedding an application's UI.** In browsers following modern standards, **enforced** CSP `frame-ancestors` takes precedence over XFO; however, legacy browsers may behave differently. Therefore:

- Pages **not needing iframes**: `X-Frame-Options: DENY` and `frame-ancestors 'none'`.
- Pages **needing same-origin iframes only**: `SAMEORIGIN` and `frame-ancestors 'self'`.
- Pages **needing cross-origin partner iframes**: CSP `frame-ancestors` listing trusted origins, removing conflicting XFO **only on that URL group**, and explicitly evaluating browser support.

In both Spring Security Servlet and WebFlux, configure security chains properly, preserve other security headers, maintain CSRF/session controls, and verify headers behind proxies using HTTP tests **as well as iframe testing in browsers**.

References for implementation or upgrades:

- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): `DENY`, `SAMEORIGIN` policies and `ALLOW-FROM` limitations.
- [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): ancestor lists, syntax, and limitations in `<meta>`.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP/): CSP enforcement mechanics and relationship with XFO.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers and configuration DSL.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding configuration on WebFlux.
