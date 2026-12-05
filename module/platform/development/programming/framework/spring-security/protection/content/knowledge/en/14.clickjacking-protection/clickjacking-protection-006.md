# Distinguishing frame-ancestors from frame-src

## 1. Two Security Questions Often Confused as One

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, and Content Security Policy (CSP) to session protection. In the **Clickjacking Protection** group, a common misconception is thinking that declaring CSP `frame-src` is enough to stop other sites from embedding your page.

The two directives **`frame-ancestors`** and **`frame-src`** govern **completely opposite directions**:

- **`frame-ancestors`** on the **embedded page's response**: *"Which pages are allowed to contain me inside an iframe/frame?"*
- **`frame-src`** on the **embedding page's response**: *"Which sources is my page allowed to load iframe content from?"*

For example, a portal at `https://portal.example.org/dashboard` needs to embed a report from `https://reports.example.com/embed/summary`. For the iframe to render, at least both of the following policies must align:

**Portal (parent page) response:**

```http
Content-Security-Policy: frame-src https://reports.example.com
```

**Report (child page) response:**

```http
Content-Security-Policy: frame-ancestors https://portal.example.org
```

If the portal **does not permit the report source** via `frame-src`, the browser can block loading the iframe from the parent side. If the **report does not permit the portal** via `frame-ancestors`, the browser refuses to embed the report per the child page's policy. A correct configuration on one side cannot override the decision of the other side.

> **Quick rule of thumb:** `frame-src` checks **child sources that I want to load**; `frame-ancestors` checks **parent sources that contain me**. Having both relate to iframes does not mean they substitute for each other.

## 2. Visualizing the Two Control Directions

```mermaid
flowchart TD
    P["Portal /dashboard<br/>https://portal.example.org"]
    R["Report /embed/summary<br/>https://reports.example.com"]
    P -->|"iframe src=reports.example.com"| R
    C1["Portal CSP:<br/>frame-src https://reports.example.com"]
    C2["Report CSP:<br/>frame-ancestors https://portal.example.org"]
    C1 -. "Allows portal to load iframe from this source" .-> P
    C2 -. "Allows report to be embedded by portal" .-> R
```

The browser's path, simplified:

1. The user opens `/dashboard`; the browser receives the HTML and CSP of the **portal**.
2. The portal's HTML contains `<iframe src="https://reports.example.com/embed/summary">`.
3. The browser checks the portal's `frame-src` (or appropriate fallback mechanism) to determine whether loading that iframe source is permitted.
4. Upon receiving the report's response, the browser checks the **report's** `frame-ancestors` against all current ancestor pages.
5. Only when **neither** blocks it, and all other policies permit it, can the report document render inside the iframe.

These checks do not implicitly grant cross-origin DOM read access. The **Same-Origin Policy** still restricts the portal's JavaScript from accessing a cross-origin report document. These CSP policies govern **UI loading and embedding permission**, not data access permission.

## 3. Detailed Comparison Table

| Criterion | CSP `frame-src` | CSP `frame-ancestors` |
| --- | --- | --- |
| Question | Where may this page **load iframes from?** | Who may **embed this page?** |
| Where configured | HTTP response of the **page containing the iframe** | HTTP response of the **page inside the iframe** |
| Control direction | From **parent down to child** | From **child up to all ancestors** |
| Target | Document sources loaded inside `<frame>` / `<iframe>` | Ancestor sources of a document displayed inside `<frame>`, `<iframe>`, `<object>`, `<embed>` |
| `'none'` | The current page may not load content into iframes from any source. | The current page may not appear inside a frame of any page. |
| `'self'` | Load iframes only from sources matching the parent page's `'self'`. | Permit only ancestors matching the child page's `'self'`. |
| If omitted | May fall back to `child-src` then `default-src` per CSP rules. | Does **not** fall back to `default-src`; generates no automatic anti-embedding restriction. |
| Relation to XFO | XFO on the **child** is not overridden by the parent's `frame-src`. | Serves a similar anti-embedding role as XFO, with a more flexible source list. |
| CSP in `<meta>` | May be applied from meta under applicable CSP rules. | **Not supported in CSP meta tags**; must be sent via an HTTP header. |

Many applications play both roles: a dashboard page is **both** embedded inside a shell **and** embeds other widgets. In that case, the dashboard response may need **both `frame-ancestors` and `frame-src`** with different source lists.

## 4. Understanding Allowed Sources: 'self', 'none', and Origins

### 4.1. `'none'` Means Different Things by Direction

**The portal may not embed any source:**

```http
Content-Security-Policy: frame-src 'none'
```

If the portal contains an `<iframe>` tag, the browser refuses to load documents into that frame under this policy. However, that header **does not mean others are forbidden from embedding the portal itself**.

**The report may not appear inside another page's iframe:**

```http
Content-Security-Policy: frame-ancestors 'none'
```

This is the policy that blocks embedding the report. It does not prevent the report from creating an iframe to load another document; to restrict that, a separate `frame-src` is needed.

### 4.2. `'self'` Depends on the Response Owning the Policy

For a parent page at `https://portal.example.org`:

```http
Content-Security-Policy: frame-src 'self'
```

The parent page may only embed sources matching `'self'` relative to the **portal** under CSP rules; `https://reports.example.com` is a different origin and is disallowed.

For a report at `https://reports.example.com`:

```http
Content-Security-Policy: frame-ancestors 'self'
```

Ancestor pages must match `'self'` relative to the **report**. The portal `https://portal.example.org` has a different origin and is therefore refused.

Thus, writing the exact same keyword `'self'` on two different websites **does not create mutual consent**. `'self'` is interpreted relative to the origin of the document **that owns the policy**.

### 4.3. Distinguishing an Origin from Related Domains

The origin of an HTTP(S) URL is the tuple **scheme + host + port**. For example, `https://reports.example.com` has scheme HTTPS, host `reports.example.com`, and default port 443.

| URL compared to `https://reports.example.com` | Typical origin comparison |
| --- | --- |
| `https://reports.example.com/view` | Same origin |
| `https://reports.example.com:443/view` | Same origin |
| `https://reports.example.com:8443/view` | Different port |
| `http://reports.example.com/view` | Different scheme |
| `https://app.reports.example.com/view` | Different host |
| `https://portal.example.com/view` | Different host |

CSP has its own source-expression matching algorithm, including certain security upgrade rules when sources are declared with specific schemes. When designing a partner allowlist, explicitly declare `https://host` and port if needed, then test with real URLs. Do not equate **same-site** used in cookie policies with CSP's **same-origin**.

### 4.4. Permitted Sources in One Direction Do Not Imply the Other

A portal may be allowed to **embed a report** while not being allowed to **be embedded by the report**:

```http
Content-Security-Policy: frame-src https://reports.example.com; frame-ancestors 'none'
```

In the reverse direction, the report may allow the portal to **embed the report**, while forbidding the report from embedding any page itself:

```http
Content-Security-Policy: frame-ancestors https://portal.example.org; frame-src 'none'
```

These are two sensible policies—symmetric in **product intent** yet **asymmetric in directive semantics**.

## 5. Fallback Rules: A Frequently Overlooked Distinction

One of the most important differences is **what the browser does when a directive is absent**.

### 5.1. `frame-src` Has Fallbacks

Under modern CSP, when `frame-src` is absent, the browser consults `child-src`; if `child-src` is also absent, `default-src` may be used according to CSP fallback rules.

For example:

```http
Content-Security-Policy: default-src 'none'
```

The page owning this policy **cannot load iframes from any source** via the fallback for `frame-src`, unless another applicable directive overrides it.

Adding `frame-src` creates an explicit exception:

```http
Content-Security-Policy: default-src 'none'; frame-src https://reports.example.com
```

Then for iframes, the portal may load documents from `https://reports.example.com`, even though other fetch directives remain constrained by `default-src 'none'` or their own directives. A real application still needs to declare scripts, styles, images, connect sources, etc., based on the resources it uses; this example only illustrates iframe fallback.

### 5.2. `frame-ancestors` Has No Fallback

Consider a report page that only has:

```http
Content-Security-Policy: default-src 'none'
```

This header **does not forbid other websites from embedding the report** along the `frame-ancestors` axis. `default-src` does not substitute for `frame-ancestors`.

To forbid embedding:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors 'none'
```

To allow only the portal to embed:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors https://portal.example.org
```

**Implementation note:** `default-src 'none'` blocks loading many resources of the report page itself. Do not copy that policy verbatim into a site using scripts/CSS/APIs without designing a complete CSP.

## 6. Nested iframes: One Page Can Be Subject to Both Directions

Consider three documents:

```text
https://shell.example.net (A)
  └── https://portal.example.org/dashboard (B)
        └── https://reports.example.com/embed/summary (C)
```

For this chain to render, consider:

1. **A wants to embed B:** A's `frame-src` (or fallback) must permit B's source.
2. **B agrees to be embedded by A:** B's `frame-ancestors` (if present) must permit A.
3. **B wants to embed C:** B's `frame-src` must permit C's source.
4. **C agrees to be embedded:** C's `frame-ancestors` must permit **both A and B**, not just B.

Even if B is allowed to embed C and C allows B as an ancestor, the chain is still blocked if A is missing from C's `frame-ancestors`. This is why testing only a single direct iframe is insufficient to guarantee a multi-level embedding system works.

### Multi-Level Failure Analysis Example

**A:**

```http
Content-Security-Policy: frame-src https://portal.example.org
```

**B:**

```http
Content-Security-Policy: frame-ancestors https://shell.example.net; frame-src https://reports.example.com
```

**C:**

```http
Content-Security-Policy: frame-ancestors https://portal.example.org
```

A can embed B; B can request embedding C; yet C **does not display** because ancestor A is not in C's permitted list. If the business truly trusts both tiers, C's policy may need:

```http
Content-Security-Policy: frame-ancestors https://shell.example.net https://portal.example.org
```

Do not add source A just because the iframe failed without first confirming who operates A and why A is authorized to initiate this embedding chain.

## 7. Spring Security Servlet Configuration: Portal and Report Applications

Spring Security Servlet uses `HttpSecurity` and `SecurityFilterChain`. By default, when HTTP security headers are enabled, Spring Security emits `X-Frame-Options: DENY`. **XFO is a policy on the embedded page's response**, so the report application's default XFO must be handled if a cross-origin portal is allowed to embed the report. Spring Security does not automatically add a general CSP by default.

The samples below are **two independent Spring Boot applications**, not two configuration beans running simultaneously inside the same application. Each application must still implement its own authentication, authorization, and HTML endpoints.

### 7.1. Portal Application at https://portal.example.org

The portal is allowed to embed the report, while the portal itself cannot be embedded:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class PortalSecurityConfig {

    @Bean
    SecurityFilterChain portalChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-src https://reports.example.com; " +
                        "frame-ancestors 'none'")))
            .build();
    }
}
```

The portal application keeps the default `X-Frame-Options: DENY`, consistent with `frame-ancestors 'none'`. **This does not prevent the portal from embedding the report**: the portal's XFO controls whether *other pages can embed the portal*, not which iframe sources the portal loads.

### 7.2. Report Application at https://reports.example.com

The report allows the portal to embed it, while the report page itself embeds no external sources:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ReportSecurityConfig {

    @Bean
    SecurityFilterChain reportChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://portal.example.org; " +
                        "frame-src 'none'")))
            .build();
    }
}
```

For **a single application serving both embeddable report pages and sensitive non-embeddable pages**, do not apply `frameOptions.disable()` application-wide. Split `SecurityFilterChain` using `securityMatcher("/embed/**")`, enable embedding via `frame-ancestors` only on the report paths, and keep `X-Frame-Options: DENY`/`frame-ancestors 'none'` on account or admin pages.

The snippets above configure very narrow CSPs to highlight the distinction between `frame-src` and `frame-ancestors`. A real application may need to add `default-src`, `script-src`, `style-src`, `img-src`, and related directives; preserve the meaning of the two frame directives when expanding the policy.

## 8. Spring Security Reactive / WebFlux Configuration

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Again there are two independent applications: the **portal** sets `frame-src` to load the report; the **report** sets `frame-ancestors` to decide who may embed it.

### 8.1. WebFlux Portal Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactivePortalSecurityConfig {

    @Bean
    SecurityWebFilterChain portalChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-src https://reports.example.com; " +
                        "frame-ancestors 'none'")))
            .build();
    }
}
```

The default `DENY` XFO on the portal's response is preserved.

### 8.2. WebFlux Report Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveReportSecurityConfig {

    @Bean
    SecurityWebFilterChain reportChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://portal.example.org; " +
                        "frame-src 'none'")))
            .build();
    }
}
```

Just like in Servlet, when the report application has non-embeddable routes, split security chains and only `disable()` XFO on routes that genuinely require cross-origin iframes. Avoid `headers(headers -> headers.disable())` because it removes other HTTP security headers on the chain.

### 8.3. What Must the Two Final Responses Contain?

| Application | Key CSP | XFO |
| --- | --- | --- |
| Portal (parent page) | `frame-src https://reports.example.com; frame-ancestors 'none'` | Default `DENY` |
| Reports (child page) | `frame-ancestors https://portal.example.org; frame-src 'none'` | No XFO emitted by the cross-origin embed chain |

If the report still receives `X-Frame-Options: DENY` from a reverse proxy, older browsers may block the iframe even when CSP allows it. Inspect the **actual response delivered to the browser**, not only the Java configuration.

## 9. Hands-On Exercise: Distinguishing Parent-Side vs. Child-Side Errors

Test on internal applications you control. Setup:

- Portal at `http://localhost:9090`, with route `/dashboard`.
- Report at `http://localhost:8080`, with route `/embed/summary`.
- Unauthorized test page at `http://localhost:9091`.

In the test environment, set the two applications' policies respectively to:

**Portal 9090:**

```http
Content-Security-Policy: frame-src http://localhost:8080; frame-ancestors 'none'
```

**Report 8080:**

```http
Content-Security-Policy: frame-ancestors http://localhost:9090; frame-src 'none'
```

On the report app, disable default XFO for `/embed/summary` as shown above. Use HTTP only for local testing; production should use HTTPS.

### 9.1. Parent Page HTML

Page `http://localhost:9090/dashboard`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Test Dashboard</title>
  </head>
  <body>
    <h1>Portal Dashboard</h1>
    <iframe
      src="http://localhost:8080/embed/summary"
      title="Report in iframe"
      width="900"
      height="560"></iframe>
  </body>
</html>
```

If the endpoint returns HTML successfully and authentication/session controls allow it, the iframe can render.

### 9.2. Vary Each Policy to Observe the Control Direction

| Change | Prediction | How to verify |
| --- | --- | --- |
| Portal changes `frame-src` to `'none'`; report unchanged. | Iframe fails to load because **portal forbids loading child sources**. | Console reports a `frame-src` (or fallback) violation; inspect portal's CSP response. |
| Portal allows 8080; report changes `frame-ancestors` to `'none'`. | Iframe is refused because **report forbids portal from embedding it**. | Console reports a `frame-ancestors` violation; inspect report's CSP response. |
| Portal `frame-src http://localhost:8080`; report `frame-ancestors http://localhost:9090`. | Iframe can render. | Check both responses in Network, then view the UI. |
| Page 9091 attempts to embed report 8080. | Refused because 9091 is not in the report's `frame-ancestors`. | Console/Network on page 9091. |
| Report has `frame-src 'none'` yet allows 9090 in `frame-ancestors`. | Report **can still be embedded by the portal**; it is only prevented from embedding other documents itself. | Do not confuse the child's `frame-src` with the child's `frame-ancestors`. |
| Portal has `frame-ancestors 'none'` yet allows 8080 in `frame-src`. | Portal **can still load the report**; only other pages are prevented from embedding the portal. | Open the portal directly and verify the iframe. |

### 9.3. Inspecting HTTP Responses

```bash
curl -i http://localhost:9090/dashboard
curl -i http://localhost:8080/embed/summary
```

`curl` helps verify **the headers the server actually sends**, but does not evaluate the ancestor chain or browser rendering. If either route requires authentication, an unauthenticated command may receive `302`/`401` or a login page; inspect the final HTML response after authentication using DevTools Network.

In **DevTools**:

1. In the **Network** tab, inspect responses for both `/dashboard` and `/embed/summary`, paying attention to CSP headers on **both**.
2. In the **Console** tab, distinguish `frame-src` errors from the portal versus `frame-ancestors` errors from the report.
3. Verify the actual post-redirect URL, scheme, host, and port; if iframes are nested, verify **all ancestors**.
4. Check whether XFO `DENY` or another CSP is injected by a gateway/CDN on the report page.

A browser can block an iframe due to another CSP, an expired session, third-party cookies, HTTP content inside an HTTPS page, or an iframe `sandbox` attribute. Never look at a blank iframe area alone and guess which directive failed.

## 10. Automated Testing: Verifying Each Response's Policy

Spring Security provides header-testing utilities for Servlet and Reactive. The snippets below assume controllers/handlers returning `200 OK`, `spring-security-test`, and an authorized `viewer` account. Each test targets the **specific application** it verifies.

### 10.1. Servlet — MockMvc for Portal

```java
mockMvc.perform(get("/dashboard").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-src https://reports.example.com; frame-ancestors 'none'"));
```

This test confirms **the portal is permitted to load an iframe from reports**; it does not prove whether the report permits the portal as an ancestor.

### 10.2. Servlet — MockMvc for Report Application

```java
mockMvc.perform(get("/embed/summary").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors https://portal.example.org; frame-src 'none'"));
```

This test's guarantee is the inverse of the portal's: it proves **the report allows the portal as an ancestor** while denying embedding from any other website.

These are illustrative test bodies. Typical static imports are `MockMvcRequestBuilders.get`, `SecurityMockMvcRequestPostProcessors.user`, `MockMvcResultMatchers.header`, and `status`. If production CSP contains additional directives, match the specific directive rather than the entire single string.

### 10.3. Reactive — WebTestClient for Both Applications

**In the portal's test:**

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/dashboard")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-src https://reports.example.com; frame-ancestors 'none'");
```

**In the report application's test:**

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/embed/summary")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors https://portal.example.org; frame-src 'none'");
```

`mockUser` comes from `SecurityMockServerConfigurers` in `spring-security-test`. Automated header tests catch Spring Security misconfigurations, while **browser tests** confirm both policies work together across real origins, redirects, and proxies.

## 11. Quick Diagnosis When an iframe Fails to Work

### 11.1. Console Reports `frame-src`

Inspect the **parent page's response**: does it have `frame-src 'none'`, `frame-src 'self'`, or omit `frame-src` while having an overly strict `child-src`/`default-src`? If embedding the report is intended, allow the report source in the parent page's policy. There is no need to change the report's `frame-ancestors` if the report already allows the portal.

### 11.2. Console Reports `frame-ancestors`

Inspect the **child page's response**: does the ancestor list include the actual portal? Does nested framing omit another ancestor page? Is CSP sent in an **HTTP response header** rather than `<meta>`? Is a second policy emitting `frame-ancestors 'none'`?

### 11.3. Report Response Still Has `X-Frame-Options: DENY`

Spring Security adds `DENY` by default. For a report embedded from an external origin, remove XFO on **that specific endpoint** and use CSP `frame-ancestors` instead. Modern browsers prioritize an active CSP `frame-ancestors` over XFO; older browsers may behave differently and still block. Check reverse proxies so they do not re-inject `DENY`.

### 11.4. Added `default-src 'none'`, Yet Other Websites Still Embed the Page

`default-src` is not a fallback for `frame-ancestors`. You must add `frame-ancestors 'none'` or an allowed source list in the **response of the page being protected**. Conversely, `default-src 'none'` can block the parent page from loading iframes if no appropriate `frame-src`/`child-src` is set.

### 11.5. Allowed CORS, Yet the iframe Is Still Blank

CORS pertains to cross-origin JavaScript resource access, not UI embedding permission. `Access-Control-Allow-Origin` does not replace `frame-src` or `frame-ancestors`. Each CSP directive must be checked on the side that owns it.

### 11.6. Only Sent CSP in `Content-Security-Policy-Report-Only`

Report-Only policies exist for monitoring and do not enforce blocks. For real protection, send the directive in `Content-Security-Policy`. Specifically, `frame-ancestors` is not supported in a CSP `<meta>` tag; placing it in meta creates no clickjacking barrier.

### 11.7. Proxy/CDN Adds a Second CSP

Browsers enforce **all enforced CSPs** present; they do not take the union of allowlists. If the portal emits a `frame-src` for reports while a proxy adds `frame-src 'none'`, loading the iframe is still denied. If the report sends `frame-ancestors https://portal.example.org` while a CDN adds `frame-ancestors 'none'`, embedding is still denied. Identify the **layer emitting the conflicting policy** and verify the final response.

## 12. Design Principles to Maintain

1. **Choose the right policy direction:** pages creating iframes use `frame-src`; embedded pages use `frame-ancestors`.
2. **Allowlist only what is needed:** avoid `frame-src https:` or `frame-ancestors https:` when only a few partner sources need access. Overly broad source expressions can severely weaken protection.
3. **Forbid embedding sensitive pages by default:** `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` for account, admin, or transaction-confirmation pages with no iframe need.
4. **Open cross-origin embedding only on designated endpoints:** use route matchers in Servlet/WebFlux to configure CSP and XFO appropriately; avoid disabling all security headers.
5. **Protect sessions and data independently:** permission to act as an ancestor is not permission to read the DOM, fetch data, or execute transactions. Maintain authentication, authorization, CSRF, session security, and proper `SameSite` cookie handling.
6. **Verify every tier:** post-redirect routes, browsers, reverse proxies, CDNs, and all enforced CSP headers can affect the outcome.

## 13. Applied Exercises

**Exercise A — Identifying the right directive.** A report at `https://reports.example.com/view` is being embedded by an unknown site. The development team adds `Content-Security-Policy: frame-src 'none'` to the report's response, yet the unknown site can still embed it. Explain the cause and write the correct header to forbid embedding.

**Exercise B — Coordinating two websites.** A portal at `https://portal.example.org` needs to embed `https://reports.example.com/view`. Write the CSP for the portal side and the report side, and explain why `X-Frame-Options: DENY` on the report can cause compatibility issues with older browsers.

**Exercise C — Asymmetric fallback.** Both pages have only `Content-Security-Policy: default-src 'none'`. Can the parent page load an iframe from the child page? Is the child page protected against being embedded by an external website? Explain both answers.

**Exercise D — Three-tier chain.** Page A embeds B, and B embeds C; C only lists B in `frame-ancestors`. Identify the missing condition for C's iframe to render and explain which policy lives on each response.

**Answer guidance:** A — `frame-src` only prevents the report from embedding other sources itself; `frame-ancestors 'none'` is needed on the report. B — portal `frame-src https://reports.example.com`, report `frame-ancestors https://portal.example.org`; avoid conflicting XFO `DENY` on the report. C — `default-src` can block the parent from loading iframes via fallback, but **does not forbid** another website from embedding the child if the child lacks `frame-ancestors` and an equivalent defense. D — `frame-src` on A and B must permit their respective children; `frame-ancestors` on C must allow **every valid ancestor**, including both A and B.

## 14. Knowledge Summary

The difference between `frame-src` and `frame-ancestors` lies in **who issues the policy and the direction of control**. `frame-src` on the **parent page** restricts where that page may load iframes from; `frame-ancestors` on the **child page** restricts which pages may embed that child page, across the entire ancestor chain. `frame-src` has fallbacks from `child-src`/`default-src`; `frame-ancestors` has **no** fallback from `default-src` and must be sent via an **HTTP response header**. In Spring Security Servlet and Reactive, configuring CSP on the right application/endpoint, handling default XFO narrowly, and verifying **both responses** prevents embedding bugs and protects against clickjacking in production.
