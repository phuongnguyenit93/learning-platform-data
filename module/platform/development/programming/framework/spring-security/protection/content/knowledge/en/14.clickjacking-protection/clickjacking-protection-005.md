# CSP frame-ancestors and Allowed Embedding Sources

## 1. The Problem: Allowing Only Trusted Pages to Embed Content

In the **Clickjacking Protection** group of the `SPRING_SECURITY_HTTP_PROTECTION` module, we need to protect HTTP UIs against **clickjacking**: an attacker-controlled page creates an `<iframe>` containing a legitimate UI and uses overlays or misleading layouts so users click a button inside the iframe. Because the real action happens inside the target application, users can inadvertently trigger functionality under their own active login session.

One defensive measure is specifying **which pages are allowed to embed an HTML response**. If a page does not need iframes, `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'` is the natural choice. However, if the application needs a partner portal to embed a chart, learning screen, or report, we need an explicit list of permitted sources.

**CSP `frame-ancestors`** is a directive in the `Content-Security-Policy` HTTP response header that lets the server declare **valid sources for every ancestor page** permitted to contain the current document inside `<frame>`, `<iframe>`, `<object>`, or `<embed>`.

For example, the response from `https://reports.example.com/embed/overview` returns:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.org
```

This policy permits the document to be embedded in matching same-origin pages or at `https://portal.example.org`. Any arbitrary site such as `https://untrusted.example.net` is not allowed to embed the report.

**After this lesson, learners will be able to** author a `frame-ancestors` policy fitting business needs; distinguish it from CORS, CSP `frame-src`, and X-Frame-Options; implement it for both Servlet and Reactive; test the source list in browsers; and diagnose conflicts with proxies, authentication, and other CSP headers.

## 2. Which Side Is CSP frame-ancestors Evaluated From?

Suppose the portal `https://portal.example.org` contains:

```html
<iframe
  src="https://reports.example.com/embed/overview"
  title="Overview Report"
  width="960"
  height="600">
</iframe>
```

The browser loads the **child** page at `reports.example.com` and reads the CSP **from the child page's response**. If every ancestor page matches `frame-ancestors`, the browser may render the document inside the iframe. If at least one ancestor does not match, embedding is refused.

```mermaid
flowchart TD
    A["Parent page creates iframe"] --> B["Browser requests<br/>child page HTML"]
    B --> C["Child page response:<br/>Content-Security-Policy<br/>frame-ancestors ..."]
    C --> D{"Are all ancestors<br/>permitted?"}
    D -- "Yes" --> E["May display child page<br/>if no other layer blocks"]
    D -- "No" --> F["Refuse embedding;<br/>Console may log CSP violation"]
```

This header **does not prevent opening the URL directly in a tab**. Nor does it grant the parent page read access to data, or replace authentication, authorization, or CSRF protection. Even when the portal is allowed to embed, the report endpoint must still decide which users may view which data.

### Permitted Sources Apply to All Ancestors, Not Just the Immediate Parent

With multi-level nested iframes:

```text
https://outer.example.net
  └── https://portal.example.org
        └── https://reports.example.com/embed/overview
```

If the report sends `frame-ancestors 'self' https://portal.example.org`, it **will not be embedded**: the intermediate portal is valid, but `outer.example.net` is not in the list. The rule is that **every ancestor must match a source in the list**, not just one ancestor or the immediate parent page.

This matters when a partner's application itself lives inside another iframe—for instance, an admin portal placed inside an external dashboard. To support that chain, identify every expected ancestor accurately and assess the risk before widening the policy.

## 3. Syntax and Semantics of the Source List

A typical policy:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.org https://dashboard.example.net;
```

Sources are separated by **whitespace**; a semicolon ends the directive if the CSP contains other directives. `frame-ancestors` is a **navigation directive**, not a fetch directive.

| Value | Meaning and notes |
| --- | --- |
| `frame-ancestors 'none'` | No source may act as an ancestor; forbids same-origin iframes as well. Single quotes around `'none'` are required. |
| `frame-ancestors 'self'` | Permits only ancestors matching the document's source per CSP `'self'` rules; typically used for internal same-origin iframes. |
| `frame-ancestors https://portal.example.org` | Permits the specified portal source; **does not implicitly include `'self'`**. |
| `frame-ancestors 'self' https://portal.example.org` | Permits the application itself and the specified portal. |
| `frame-ancestors https://a.example.org https://b.example.net` | Permits multiple explicitly listed sources. |
| `frame-ancestors https:` | Permits a very broad range of HTTPS sources. **Should not be used as a specific partner allowlist.** |
| `frame-ancestors https://*.partner.example.org` | Hostname pattern allowing multiple subdomains; evaluate the risk if any subdomain could be taken over or controlled by customers. |

`'none'` should be used **alone** to express forbidding embedding; do not combine `'none'` with other sources expecting a "block all except..." mechanism. If exceptions are needed, list only the valid sources.

### Differences Between Origin, Site, Subdomain, and Port

On the web, an **origin** is typically identified by **scheme + host + port**. Two URLs with the same hostname but different ports or different schemes can be two distinct origins.

Suppose the report returns the CSP:

```http
Content-Security-Policy: frame-ancestors https://portal.example.org
```

| Parent page source | Matches declared source? | Explanation |
| --- | --- | --- |
| `https://portal.example.org/home` | Yes | Same HTTPS scheme, host, and default HTTPS port. |
| `https://portal.example.org:443/home` | Yes | Port 443 is the default HTTPS port. |
| `https://portal.example.org:8443/home` | No | Different port. |
| `http://portal.example.org/home` | No | HTTP does not match the declared HTTPS source. |
| `https://admin.portal.example.org/home` | No | Host is a different subdomain. |
| `https://untrusted.example.net/home` | No | Completely different host. |

**Watch out for CSP subtleties:** source-expression matching follows the CSP specification algorithm, which includes certain HTTP → HTTPS upgrade matching rules for applicable sources. Do not implement checks via naive URL string comparison or infer every case solely from domain names. When designing an HTTPS policy for a portal, explicitly specify the expected **HTTPS scheme, host, and port**, then test against real URLs.

Two subdomains `app.example.com` and `portal.example.com` may belong to the same *site* under cookie rules while still being **two different origins**. CSP `'self'` is not shorthand for "all subdomains of the same organization."

### Overly Broad Sources Can Defeat the Protection

Avoid configurations such as:

```http
Content-Security-Policy: frame-ancestors https:
```

The header above allows nearly any HTTPS site to embed the content, including an HTTPS site owned by an attacker. Similarly, using `*.example.com` without controlling every subdomain can open embedding to untrusted areas. **Principle:** the source list should include only portals with a clear business need that are actively managed and controlled.

## 4. Non-Negotiable Rules of frame-ancestors

### 4.1. Send Only in an HTTP Response Header

Valid configuration:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: frame-ancestors 'self' https://portal.example.org
```

The following configuration **does not protect** against embedding:

```html
<meta
  http-equiv="Content-Security-Policy"
  content="frame-ancestors 'none'">
```

Browsers **ignore `frame-ancestors` when the directive appears in a CSP `<meta>` tag**. This is especially easy to get wrong in SPAs: placing CSP in `index.html` is no substitute for configuring the security header on the server or reverse proxy.

### 4.2. No Fallback from default-src

The following policy **does not automatically forbid other pages from embedding the page**:

```http
Content-Security-Policy: default-src 'none'
```

`default-src` acts primarily as a fallback source for corresponding **fetch directives**. `frame-ancestors` is a navigation directive and **does not inherit from `default-src`**. To deny embedding, you must explicitly add `frame-ancestors 'none'`:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors 'none'
```

### 4.3. Enforced Policy vs. Monitoring Policy

For the browser to **block** violating iframes, send the directive in an enforced `Content-Security-Policy` header. You cannot expect a policy sent only in `Content-Security-Policy-Report-Only` to block embedding. Moreover, per the CSP specification, `frame-ancestors` is ignored when evaluating a policy in *monitoring* mode; do not treat Report-Only results as proof that clickjacking protection is active.

### 4.4. Does Not Determine Authorization by Itself

`frame-ancestors` checks **the source of the page hosting the iframe**, not who is logged in, user roles, data permissions, or whether the user intentionally clicked a button. Required controls still include:

- Server-side authentication and authorization for each endpoint and resource.
- CSRF tokens on state-changing requests where applicable.
- Proper session/cookie management, including third-party cookie restrictions.
- XSS prevention and sanitization of untrusted user-supplied HTML.
- Explicit confirmation for sensitive actions and monitoring of critical events where needed.

## 5. Distinguishing frame-ancestors from frame-src, X-Frame-Options, and CORS

| Mechanism | Where does it appear? | What does it control? |
| --- | --- | --- |
| CSP `frame-ancestors` | Response of the **embedded page** | **Who is allowed to embed this page?** |
| CSP `frame-src` | Response of the **parent page** | **Which sources may the parent page embed?** |
| CSP `child-src` | Response of the parent page | Certain nested browsing context/worker sources per CSP fallback rules, depending on the relevant directive. |
| `X-Frame-Options: DENY` | Response of the embedded page | Forbids all frames in supporting browsers. |
| `X-Frame-Options: SAMEORIGIN` | Response of the embedded page | Restricts frames to a same-origin context. |
| CORS | Response of APIs/resources called cross-origin | Controls JavaScript access to responses and CORS request rules. |
| `SameSite` cookie | `Set-Cookie` and cookie-sending rules | Limits sending cookies in certain cross-site contexts; **does not directly establish an iframe allowlist**. |

For example, suppose the portal has:

```http
Content-Security-Policy: frame-src https://reports.example.com
```

This only states that **the portal is allowed to load an iframe from reports.example.com**. If the report returns `frame-ancestors 'none'`, the browser **still blocks it**. For the UI to appear, both the parent page's policy (if any) and the child page's policy must permit it.

Adjusting `Access-Control-Allow-Origin` cannot bypass anti-embedding rules; CORS and `frame-ancestors` solve two distinct problems.

## 6. Relationship Between CSP frame-ancestors and X-Frame-Options

Spring Security emits `X-Frame-Options: DENY` in its default security headers for standard security chains. Conversely, Spring Security **does not configure a general CSP automatically**: the application must explicitly supply `frame-ancestors`.

When a CSP-supporting browser encounters an enforced `frame-ancestors` policy, the specification requires it to prioritize `frame-ancestors` over XFO for that document. However, older browsers may apply XFO differently. Therefore, **never intentionally emit two headers expressing contradictory intent**.

| Response requirement | Appropriate XFO | Appropriate `frame-ancestors` |
| --- | --- | --- |
| Page must not be embedded anywhere | `DENY` | `'none'` |
| Widget embedded on same origin | `SAMEORIGIN` | `'self'` |
| Report embedded from a cross-origin portal | **Do not emit XFO DENY/SAMEORIGIN** for that response; rely on CSP in supporting browsers | `'self' https://portal.example.org` (if internal embedding is also allowed). |

Do not use `X-Frame-Options: ALLOW-FROM` to list partner portals. This legacy value lacks consistent support and can render XFO ineffective in some browsers. CSP `frame-ancestors` is the proper way to declare one or more embedding sources.

### Multiple Content-Security-Policy Headers Coexisting

If Spring Security sends:

```http
Content-Security-Policy: frame-ancestors https://portal.example.org
```

but a reverse proxy adds:

```http
Content-Security-Policy: frame-ancestors 'none'
```

the browser **enforces both policies**; the portal is still blocked by the second policy. Two policies are not merged by "taking the union of all allowed sources." This situation often causes confusion because the Java code looks right while the response reaching the browser behaves differently from what was designed.

Do not emit a series of CSP headers with different source lists to try to add more sources; determine the responsible layer and configure one consistent policy for each response type.

## 7. Spring Security Servlet: Allowing the Portal to Embed Specific Endpoints

Example requirements:

- `GET /embed/**`: reports may be embedded from `https://portal.example.org` or the application's own origin.
- `/admin/**`, `/account/**`, and remaining routes: cannot be embedded by default.
- Embedded pages still require users to be authenticated and authorized for the report.

Example using `HttpSecurity` and two `SecurityFilterChain` beans:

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
    SecurityFilterChain embeddablePages(HttpSecurity http) throws Exception {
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

`.frameOptions(frame -> frame.disable())` **only disables XFO for the `/embed/**` group**. It does not disable CSP or the rest of Spring Security's header writers. On pages that do not need iframes, `otherPages` continues to apply `DENY` and `frame-ancestors 'none'`.

| URL returning HTML | XFO written by chain | CSP `frame-ancestors` |
| --- | --- | --- |
| `/embed/overview` | None | `'self' https://portal.example.org` |
| `/embed/chart` | None | `'self' https://portal.example.org` |
| `/account/password` | `DENY` | `'none'` |
| `/admin/users` | `DENY` | `'none'` |

**Application security note:** configuring `authenticated()` only expresses a basic authentication requirement, not a complete authorization strategy. Enforce report-view permissions, tenant isolation, ownership, and role-based access control at the endpoint and service layers. Do not weaken CSRF policies merely because a page is embedded.

If a page under `/embed/**` redirects to `/login`, login usually belongs to the second chain and blocks embedding. This may be desirable by design; authenticate in a top-level window or design an appropriate login flow prior to opening the iframe rather than opening all login and account pages to embedding.

## 8. Spring Security Reactive / WebFlux: Equivalent Policy

In WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`. You can similarly split chains with path matchers:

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
    SecurityWebFilterChain embeddablePages(ServerHttpSecurity http) {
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

From the browser's perspective, Servlet and Reactive emit the same HTTP response headers. The differences lie in the `HttpSecurity`/`ServerHttpSecurity` DSL, chain types, and matcher APIs. When multiple chains exist, ensure every HTML route is handled by its **intended chain**, leaving no route group uncovered.

Do not use `headers(headers -> headers.disable())` to fix iframe issues: that disables many other security headers beyond XFO. When changing XFO is necessary, apply `frameOptions(...disable())` narrowly and set an explicit replacement CSP.

## 9. Hands-On: Allowed Sources, Denied Sources, and Nested iframes

To practice in an environment you manage, use:

- A Spring Boot application at `http://localhost:8080` exposing `/embed/overview` and `/account`.
- A valid portal at `http://localhost:9090`.
- An unauthorized page at `http://localhost:9091`.

**In the test configuration**, set the CSP on `/embed/**` to:

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:9090
```

Keep `/account` on `X-Frame-Options: DENY` and `frame-ancestors 'none'`. On the 9090 portal, host an HTML page:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Embedding Source Check</title>
</head>
<body>
  <h1>Allowed Portal</h1>
  <iframe
    src="http://localhost:8080/embed/overview"
    title="Report"
    width="900"
    height="500"></iframe>
</body>
</html>
```

On 9091, host a page with a similar iframe. Test these scenarios:

| Parent page / ancestor chain | Target iframe | Expected result |
| --- | --- | --- |
| `http://localhost:9090` | `http://localhost:8080/embed/overview` | Allowed to embed per `frame-ancestors`, if other conditions are satisfied. |
| `http://localhost:9091` | `http://localhost:8080/embed/overview` | Refused because 9091 is not in the allowlist. |
| `http://localhost:8080` | `http://localhost:8080/embed/overview` | Allowed because CSP includes `'self'`. |
| `http://localhost:9090` | `http://localhost:8080/account` | Refused by CSP `'none'` / XFO `DENY`. |
| `http://localhost:9091` → `http://localhost:9090` → report | `http://localhost:8080/embed/overview` | Refused because ancestor 9091 is invalid. |

### Observing with DevTools

1. Open the test pages on both 9090 and 9091.
2. In **Network**, select the request for `/embed/overview` itself and inspect **Response Headers**. Verify that CSP has the exact `frame-ancestors` and check for any conflicting XFO header.
3. In **Console**, observe the error when an iframe is refused. The message typically names the relevant CSP directive.
4. Test same-origin pages and the `/account` route to catch overly broad exceptions.
5. When iframes are nested, verify every actual ancestor of the report response.

Inspect headers from the command line:

```bash
curl -i http://localhost:8080/embed/overview
curl -i http://localhost:8080/account
```

**Limitation:** `curl` only shows the response for the request sent; it does not simulate the browser checking the ancestor chain. If the app requires login, an unauthenticated request may receive `302`, `401`, or login HTML instead of the report. Always inspect the actual response after authentication; do not draw conclusions from a redirected request.

Even when CSP permits it, third-party cookies, `SameSite`, invalid sessions, the parent page's CSP `frame-src`, or the iframe's `sandbox` attribute can still prevent embedding or interaction from working.

## 10. Automated Testing in Spring Security

The tests below assume the demo endpoints exist, the test user has access, and the responses return `200 OK`. Use `spring-security-test` and initialize `MockMvc` or `WebTestClient` in the appropriate test fixture.

### 10.1. Servlet: MockMvc

```java
mockMvc.perform(get("/embed/overview").with(user("viewer")))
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

Illustrative static imports come from `MockMvcRequestBuilders.get`, `SecurityMockMvcRequestPostProcessors.user`, and `MockMvcResultMatchers`. In projects whose CSP contains multiple directives, assert that the policy includes the right `frame-ancestors` directive rather than requiring the entire header to match one literal string.

### 10.2. Reactive / WebFlux: WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/embed/overview")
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

`mockUser` can be statically imported from `SecurityMockServerConfigurers` in `spring-security-test`. Header tests **do not replace browser tests**, but they help catch regressions when refactoring drops CSP, misconfigures a matcher, or accidentally enables XFO on pages embedded from external origins.

## 11. Diagnosing Security Conflicts During Deployment

### "Allowed the portal, yet the iframe is still blank"

Check all **three policy groups**: `frame-ancestors` on the child page, `frame-src` on the parent page (if any), and XFO on the child page. Verify the portal's exact scheme/host/port, every ancestor when iframes are nested, and the response **after redirects**. If `X-Frame-Options: DENY` is still added by a gateway, older browsers may block even when CSP permits it.

### "HTTP tests pass, yet production is blocked"

Spring Security may return a valid CSP, while a CDN, proxy, or web server adds `Content-Security-Policy: frame-ancestors 'none'`. **All simultaneous enforced CSPs take effect**. Inspect headers in the browser via the exact production hostname and identify the layer emitting the conflicting policy.

### "Used default-src 'none', yet unknown websites still embed the page"

`default-src` does not act as a fallback for `frame-ancestors`. Add `frame-ancestors 'none'` or an allowed source list explicitly **in the embedded page's response**.

### "Put CSP in the HTML, yet it does not block"

If the directive is inside `<meta http-equiv="Content-Security-Policy">`, the browser ignores `frame-ancestors`. Configure it in the HTTP response header. Setting only `frame-src` on the portal also does not control who may embed the report page.

### "Enabled CORS for the portal, yet the iframe still does not render"

CORS allows or restricts cross-origin JavaScript access to responses where applicable; it **does not alter embedding permissions under CSP**. Likewise, allowing the portal to embed does not allow the portal's JavaScript to freely read the DOM of a cross-origin report iframe.

### "The iframe redirects to login, and login gets blocked"

The `/embed/**` policy does not automatically apply to `/login`. Opening a login page inside an iframe may be inappropriate; design a top-level authentication flow prior to embedding. Evaluate `SameSite` cookies and third-party cookie blocking independently of frame policies.

### "Replaced the allowlist with a value taken from the request Origin"

Never blindly reflect `Origin` or `Referer` into `frame-ancestors`. `Origin` may not even be sent on iframe navigation requests and is not trustworthy evidence for auto-granting embedding permission. If a policy depends on a tenant or partner, map it from **vetted server-side configuration**, bind it to the right resource, and verify caching/CDN behavior. Avoid dynamically generating policies from untrusted input.

## 12. Applied Exercises

**Scenario A — Source list.** A widget at `https://charts.example.com/view` needs to be embedded in `https://portal.example.org` and `https://admin.example.net`, while blocking all other sites. Write the appropriate CSP and explain why `frame-ancestors https:` should not be chosen.

**Scenario B — Two-level iframe.** `https://partner.example.org` embeds `https://portal.example.org`, and the portal embeds a report from `https://reports.example.com`. The report only permits `https://portal.example.org`. Predict the behavior and propose questions to clarify with the partner before adding `partner.example.org`.

**Scenario C — Route-based authorization.** A Servlet/WebFlux system has `/embed/report`, `/admin/users`, and `/account/password`. Only the report is embedded from the portal. Determine the expected XFO and CSP for each route, then write header tests and a browser test plan.

**Scenario D — Overridden policy.** The application emits `frame-ancestors https://portal.example.org`; a proxy additionally emits `frame-ancestors 'none'`. Explain why the portal is blocked and where the configuration needs to be fixed.

**Answer guidance:** A — use `frame-ancestors https://portal.example.org https://admin.example.net`; `https:` is far too broad. B — the partner ancestor is not allowlisted, so it is blocked; verify business need, ownership, and trust across every tier. C — only the permitted embed route uses the CSP allowlist and omits conflicting XFO; the remaining two pages keep `DENY`/`'none'`. D — multiple enforced CSPs apply simultaneously; resolve the conflicting policy at the proxy layer or centralized configuration.

## 13. Conclusion and References

**`frame-ancestors` is the primary CSP mechanism for declaring who is allowed to embed a page**. It is delivered in the HTTP response header of the **embedded page**, validates **all ancestors**, does not inherit from `default-src`, and does not work when placed only in a CSP `<meta>` tag. With Spring Security, apply a **deny by default, open by path** policy, keep XFO `DENY` for sensitive pages, and use an explicit CSP allowlist for endpoints that truly require cross-origin embedding. Verify Servlet, Reactive, and responses behind proxies while keeping authentication, authorization, and session/CSRF independent of embedding permissions.

References:

- [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): syntax, ancestor matching, no fallback from `default-src`, and lack of support in `<meta>`.
- [MDN — CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): distinguishing parent-side iframe controls.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers and how to configure `contentSecurityPolicy`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): security headers mechanism for WebFlux.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP/): specification for `frame-ancestors` and CSP enforcement.
