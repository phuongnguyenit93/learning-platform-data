# Scoped Per-Endpoint Embedding Exceptions

## 1. The Problem: Opening iframes Only Where Truly Needed

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser defenses—including CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, and session protection—across both **Servlet** and **Reactive**. The **Clickjacking Protection** topic addresses *clickjacking* risks: a malicious page embeds an application UI inside an `<iframe>` and tricks users into clicking a real action underneath.

Suppose an online learning platform operates at `https://learn.example.com`. A partner `https://campus.partner.example` is allowed to embed selected lessons inside its learning portal. Within the same application, there are also password-change, payment-management, and user-administration pages.

The real requirement is not "allow the entire website to be embedded," but rather:

- Only the `GET /embed/lessons/**` group containing **lesson UIs designed for iframes** gets an exception.
- Only `https://campus.partner.example` is allowed as an ancestor page for this UI.
- `/account/**`, `/admin/**`, `/payments/**`, and other routes continue to **forbid all iframes**.
- Every request must still go through authentication, authorization, session management, and appropriate CSRF checks.
- Modern browsers, reverse proxies, and Spring Security configurations must enforce this intent consistently.

**Per-endpoint embedding exceptions** issue **different protection policies for well-defined URL sets**, prioritizing a safe default state. It is not disabling clickjacking protection across the entire application.

## 2. Designing the Default Protection Policy and Exceptions

An HTML response with no iframe requirement should return:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

Both `DENY` and `frame-ancestors 'none'` express **no embedding allowed**, even from same-origin pages. For lesson pages intended for the partner, the response needs:

```http
Content-Security-Policy: frame-ancestors https://campus.partner.example
```

On the exception endpoint, **do not emit `X-Frame-Options: DENY` or `SAMEORIGIN` from the security chain** to avoid conflicts in older browsers that still evaluate XFO. CSP `frame-ancestors` becomes the mechanism declaring which origins may embed it.

If the application **also needs to embed lessons itself** on `https://learn.example.com`, you can use:

```http
Content-Security-Policy: frame-ancestors 'self' https://campus.partner.example
```

Add `'self'` only when needed. The principle is that **every source appearing in the list must have a business justification**.

| Response | Embedding need | Expected XFO | Expected CSP `frame-ancestors` |
| --- | --- | --- | --- |
| `/embed/lessons/42` | Partner portal only | None from the exception chain | `https://campus.partner.example` |
| `/embed/lessons/99` | Partner portal only | None from the exception chain | `https://campus.partner.example` |
| `/account/security` | No embedding needed | `DENY` | `'none'` |
| `/admin/users` | No embedding needed | `DENY` | `'none'` |
| `/payments/confirm` | No embedding needed | `DENY` | `'none'` |
| `/lessons/42` (regular lesson page) | No embedding needed | `DENY` | `'none'` |

Having both `/lessons/42` and `/embed/lessons/42` is a **design that cleanly separates purpose**: a standard page stays strictly protected; a dedicated iframe UI carries a narrowed policy. Both routes can share underlying data-fetching services while still enforcing proper access controls.

### Why Avoid Overly Broad Exceptions?

A matcher like `/embed/**` can accidentally open embedding for `/embed/admin`, `/embed/settings`, or new URLs created later. A matcher like `/embed/lessons/**` is more specific, yet you must still control **every endpoint under that prefix**.

Never treat "the route has `embed` in its name" as proof of safety: the development team must confirm that only screens with legitimate embedding purposes live inside the opened scope.

## 3. Two Separate Decisions: Allowing Embedding vs. Allowing Access

Distinguish two questions:

1. **Is the browser allowed to render the response inside the portal's iframe?** This depends on CSP `frame-ancestors` of the **embedded page** and other browser policies.
2. **Is the user authorized to view the lesson content or perform the action?** This depends on authentication, authorization, and data checks on the **server**.

A portal listed in `frame-ancestors` does not automatically gain access to any learner's content. Conversely, an authenticated learner still cannot embed `/account/security` from the portal if the response returns `frame-ancestors 'none'`.

```mermaid
flowchart TD
    A["campus.partner.example<br/>creates iframe /embed/lessons/42"] --> B["GET reaches Spring Security"]
    B --> C{"Does endpoint match<br/>/embed/lessons/**?"}
    C -- "Yes" --> D["Apply exception chain<br/>CSP portal allowlist"]
    C -- "No" --> E["Apply default chain<br/>XFO DENY, ancestors none"]
    D --> F["Authentication, authorization,<br/>and endpoint handling"]
    E --> F
    F --> G["HTTP response to browser"]
    G --> H{"Are all ancestor origins<br/>valid per CSP?"}
    H -- "Yes" --> I["May render if remaining<br/>conditions are met"]
    H -- "No" --> J["Browser refuses to render"]
```

**Note:** the diagram simplifies the decision flow. Anti-embedding headers on the response **do not replace authorization checks during request handling**; likewise, having the right headers on the response does not guarantee the user is authenticated or that the content rendered.

## 4. CSP Rules to Understand Before Writing Exceptions

### 4.1. `frame-ancestors` Lives on the Child Page's Response

Browsers evaluate `frame-ancestors` from the **HTTP response of the embedded document**. Never substitute `frame-src`:

| Directive | Role |
| --- | --- |
| `frame-ancestors https://campus.partner.example` on lesson page | Who is allowed to embed **the lesson page**? |
| `frame-src https://learn.example.com` on portal | Where is the portal allowed to **load iframes from**? |
| `Access-Control-Allow-Origin` | Governs CORS rules for requests/resources; **does not grant UI embedding permission**. |

Both websites can have their own CSPs. A portal with a valid `frame-src` still cannot force a lesson to render if the lesson sends `frame-ancestors 'none'`.

### 4.2. Exact Source Matching

`https://campus.partner.example` is not the same as `http://campus.partner.example`, `https://campus.partner.example:8443`, or `https://admin.campus.partner.example`. When identifying partner sources, specify the **exact scheme, hostname, and port required**, check real URLs after redirects, and understand that CSP uses the browser's source-matching algorithm.

Avoid:

```http
Content-Security-Policy: frame-ancestors https:
```

This overly broad policy permits almost any HTTPS website to act as an ancestor, including attacker-owned websites. Do not use subdomain wildcards unless you manage every corresponding subdomain.

### 4.3. Multi-Level iframes

If `https://external.example.net` embeds the portal, and the portal embeds the lesson, **both external and portal are ancestors** of the lesson:

```text
https://external.example.net
  └── https://campus.partner.example
        └── https://learn.example.com/embed/lessons/42
```

With `frame-ancestors https://campus.partner.example`, CSP-compliant browsers **refuse to render the lesson**, because `external.example.net` is not permitted. Only add external if verified as an actual business requirement and trusted source.

### 4.4. Enforced Header, Not Meta or Report-Only

`frame-ancestors` must appear in the **`Content-Security-Policy` HTTP response header** to be enforced. This directive **has no effect** when declared in `<meta http-equiv="Content-Security-Policy">`. A policy in `Content-Security-Policy-Report-Only` also **does not block iframes**.

`frame-ancestors` **does not inherit from `default-src`**. Even when a response carries `default-src 'none'`, preventing external embedding still requires `frame-ancestors 'none'` or an appropriate XFO header.

## 5. Spring Security Servlet: Two Scoped SecurityFilterChain Beans

With modern Spring Security Servlet, HTTP configuration uses `HttpSecurity` and `SecurityFilterChain`. When default security headers are enabled, Spring Security sends `X-Frame-Options: DENY`; it does **not emit a general CSP policy by default**. Therefore, only on URLs requiring cross-origin embedding do we remove XFO and explicitly declare CSP `frame-ancestors`.

The complete example below uses **two chains**, one for the iframe endpoint and one for all remaining URLs. Authentication here uses `authenticated()` for illustration; real projects must add authorization by learner, course, and tenant.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain embeddedLessons(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/embed/lessons/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/embed/lessons/**")
                    .authenticated()
                .anyRequest().denyAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://campus.partner.example")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain defaultPages(HttpSecurity http) throws Exception {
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

Reading each layer accurately:

1. `securityMatcher("/embed/lessons/**")` determines **which requests select the exception chain**. Never use an overly broad path if only one HTML type needs embedding.
2. `@Order(1)` places the specific chain ahead of the default chain; the default chain has no restricting matcher and thus covers everything else.
3. `requestMatchers(HttpMethod.GET, ...).authenticated()` permits **only authenticated GET requests** in the route group; other methods in this chain are rejected with `denyAll()`. This is an HTTP-layer constraint, not a substitute for content/tenant authorization.
4. `frameOptions(frame -> frame.disable())` disables only **X-Frame-Options** writing on the exception chain; CSP is still sent and remaining security headers are preserved.
5. The default chain writes `DENY` and CSP `'none'`, so adding `/account` or `/admin` later never inherits the embedding exception accidentally.

**Do not use:**

```java
// Scope too broad; easily opens embedding for unintended pages.
http.headers(headers -> headers.frameOptions(frame -> frame.disable()));

// Disables the entire security header suite in the chain.
http.headers(headers -> headers.disable());
```

These are examples **to avoid** when only one URL group may be embedded. If placed in a chain covering the entire application, routes that do not need iframes can lose protection.

### A Very Common Matcher Misconfiguration

```java
// Only decides who can access, does not create a separate header policy.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/embed/lessons/**").permitAll()
    .anyRequest().authenticated());
```

`requestMatchers(...)` **inside `authorizeHttpRequests`** only handles authorization; it **does not create a `frame-ancestors` exception** and does not remove default XFO. For embedded URLs to receive distinct headers, select the matching header configuration mechanism—such as the chain's **`securityMatcher`** shown above. Also, `permitAll()` does not replace content permission checks and can leak data if misused.

## 6. Spring Security Reactive / WebFlux: Equivalent Scope

In WebFlux, Spring Security uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Browser behavior on response headers matches Servlet, while matcher and authorization APIs differ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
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
    SecurityWebFilterChain embeddedLessons(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/embed/lessons/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/embed/lessons/**")
                    .authenticated()
                .anyExchange().denyAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://campus.partner.example")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain defaultPages(ServerHttpSecurity http) {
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

Here `PathPatternParserServerWebExchangeMatcher("/embed/lessons/**")` selects the chain by path, while `pathMatchers(HttpMethod.GET, ...)` defines rules for GET. As with Servlet, **omit XFO only on the exception chain**; do not disable the entire security headers suite.

If endpoints serve both HTML and JSON APIs under the same prefix, inspect protection needs for each response type. Split paths more narrowly when needed; never assume every resource under `/embed/lessons/**` needs the same embedding permission as the lesson HTML.

## 7. Scope Completeness: Methods, Error Pages, and Subresources

### 7.1. Why Path Restrictions Still Need Review

A matcher `/embed/lessons/**` can match many URLs:

```text
/embed/lessons/42
/embed/lessons/42/preview
/embed/lessons/42/settings
/embed/lessons/42/delete-confirmation
```

If the last two routes perform sensitive actions, **do not place them inside the URL space opened for embedding**. Keep the embeddable group strictly for display UIs, separate administrative routes, and enforce server-side authorization checks. Restricting to GET in the example blocks other HTTP methods, yet **does not automatically make every GET page safe**.

When an exception is for a single route, use an exact matcher like `/embed/lesson-view` instead of a prefix; if multiple routes exist, define a stable group and review whenever new endpoints are added.

### 7.2. Subresources Carry Their Own Policies

A lesson page may load scripts, CSS, images, or other iframes:

```html
<link rel="stylesheet" href="/assets/lesson.css">
<script defer src="/assets/lesson.js"></script>
```

Permitting the HTML document to be embedded **does not mean** all of its subresources are allowed to load. The page's own CSP `script-src`, `style-src`, `img-src`, `connect-src` and the portal's CSP (especially `frame-src`) can still affect loading. Do not open `frame-ancestors` across `/assets/**` merely because the lesson page loads CSS/JS from it; `frame-ancestors` applies primarily to documents framed inside a parent page.

### 7.3. Login Pages and Redirects

An iframe pointing to `/embed/lessons/42` whose request is unauthenticated may redirect to `/login`. The login page belongs to the default chain and sends `DENY` and `frame-ancestors 'none'`; the iframe will not render the login page. This may be correct by design.

To support partners, prompt learners to sign in via a top-level window first and return to the portal, or build an appropriate SSO flow. Never solve this by opening **the entire login page** to embedding, as that widens the clickjacking surface.

### 7.4. Error Responses, Caching, and Proxies

Paths under `/embed/lessons/**` may return `404`, `403`, or `500`. If errors render as HTML under the exception URL itself, the response might still carry a CSP allowing the portal to embed it. Avoid displaying sensitive details or actions on error pages and check error-dispatch/framework behavior; apply a `'none'` policy specifically to error pages if needed.

With reverse proxies, gateways, or CDNs, verify the **final headers delivered to the browser**. An outer tier might inject `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'` onto the exception URL group. Conversely, a proxy setting an overly broad site-wide CSP can defeat the "per-endpoint exception" design.

## 8. Exceptions for Multiple Partners and Multi-Tenant Setups

Suppose the platform serves two schools:

| Tenant / course | Portal allowed to embed | Example path |
| --- | --- | --- |
| School A | `https://campus-a.partner.example` | `/embed/tenant-a/lessons/42` |
| School B | `https://campus-b.partner.example` | `/embed/tenant-b/lessons/93` |

One shared CSP for both portals:

```http
Content-Security-Policy: frame-ancestors https://campus-a.partner.example https://campus-b.partner.example
```

can grant **broader embedding rights than intended** on individual pages. When tenant isolation is required, base the policy on **vetted server-side configuration** tied to the authenticated/authorized resource or tenant. For example, Tenant A's response allows only `campus-a.partner.example`; Tenant B's allows only `campus-b.partner.example`.

Implementation principles to uphold:

1. **Never arbitrarily reflect `Origin` or `Referer` into `frame-ancestors`.** Iframe navigations may omit `Origin`; `Referer` can be stripped or absent. Request headers do not prove a portal is authorized.
2. **Do not use unvalidated URL parameters** like `?allowedParent=https://...` to construct CSP, because an attacker could supply their own origin.
3. **Bind tenant to resource and user on the server**. Verify permissions before returning tenant-specific content or policies.
4. **Be careful with shared caches.** If CSP headers or HTML vary by tenant/user, CDNs must use appropriate cache keys or `Cache-Control: private, no-store` for sensitive responses. `Vary: Origin` is not a general solution for iframes because iframe navigation requests may lack an `Origin` header.
5. **Handle missing configuration safely**: if no valid source is found for a resource, default to `frame-ancestors 'none'` or refuse the page rather than allowing arbitrary embedding.

When dynamic CSP selection is desired, use a per-endpoint/response server-side header writer **driven by trusted data**, or explicitly defined chains. Do not emit both a static CSP from a chain and a conflicting dynamic CSP from a controller, because **all concurrent enforced CSPs apply** and the stricter policy may invalidate the exception.

## 9. Automated Testing of Exception Scope

HTTP-level tests confirm **only the right routes are opened** and **everything outside the scope stays closed**. The snippets assume controllers/handlers returning `200 OK` for test account `learner`, using `spring-security-test` with configured `MockMvc` or `WebTestClient`.

### 9.1. Servlet: MockMvc

```java
mockMvc.perform(get("/embed/lessons/42").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors https://campus.partner.example"));

mockMvc.perform(get("/account/security").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));

mockMvc.perform(get("/lessons/42").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"));
```

These are **illustrative test bodies**; add static imports `get`, `user`, `status`, `header`, and matching route fixtures. If CSP includes additional directives, assert the `frame-ancestors` directive appropriately rather than requiring the entire header to contain only one directive.

To verify methods other than GET are disallowed:

```java
mockMvc.perform(post("/embed/lessons/42")
        .with(user("learner"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

This assumes any POST route (if present) hits the embed chain and `denyAll()` as in Section 5. Supplying a valid CSRF token ensures `403` reflects the deny rule rather than a missing CSRF token; this is an **authorization test**, not a substitute for GET header assertions.

### 9.2. Reactive: WebTestClient

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/embed/lessons/42")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors https://campus.partner.example");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/account/security")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");
```

`mockUser` comes from `SecurityMockServerConfigurers` in `spring-security-test`. When multiple chains exist, also test an endpoint near matcher boundaries—such as `/embed/lesson` (singular) or `/embed/admin`—to ensure routes **outside `/embed/lessons/**`** stay protected by the default chain.

HTTP header tests catch misconfigurations, yet **do not simulate browser enforcement of `frame-ancestors`**. Supplement them with real UI tests.

## 10. Browser Practice: Portal-Only Exception

Test on servers and accounts you control:

- Spring Boot application: `http://localhost:8080`.
- Permitted portal: `http://localhost:9090`.
- Unauthorized test page: `http://localhost:9091`.

For the **development environment**, set the CSP on `/embed/lessons/**` to:

```http
Content-Security-Policy: frame-ancestors http://localhost:9090
```

On both portal 9090 and page 9091, create the HTML:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>iframe Scope Test</title>
</head>
<body>
  <h1>Test Parent Page</h1>
  <iframe
    src="http://localhost:8080/embed/lessons/42"
    title="Embedded Lesson"
    width="900"
    height="550"></iframe>
</body>
</html>
```

After appropriate authentication, verify:

| Parent page | Child page | Expected result |
| --- | --- | --- |
| `localhost:9090` | `localhost:8080/embed/lessons/42` | Can render because 9090 is listed in CSP. |
| `localhost:9091` | `localhost:8080/embed/lessons/42` | Refused because 9091 is not in the allowlist. |
| `localhost:9090` | `localhost:8080/account/security` | Refused even though portal is trusted on embed route, because `/account/**` still has `DENY`/`'none'`. |
| `localhost:9090` | `localhost:8080/lessons/42` | Refused; only the `/embed/lessons/**` version has the exception. |
| `localhost:8080` | `localhost:8080/embed/lessons/42` | Refused if CSP lists only 9090 without `'self'`. |
| 9091 embeds 9090, 9090 embeds lesson | `/embed/lessons/42` | Refused because ancestor 9091 is unauthorized. |

In DevTools:

1. In the **Network** tab, select the iframe's main response and check `Content-Security-Policy` plus the absence of XFO on the exception route.
2. In the **Console** tab, distinguish `frame-ancestors` violations from cookie errors, the portal's CSP `frame-src`, or subresource issues.
3. Open `/account/security` and `/embed/lessons/42` directly to verify iframe blocking **does not block direct tab access** per user permissions.
4. Inspect the response **after redirects**; if redirected to login, the login page's anti-framing policy may leave the iframe blank.
5. Repeat in a production-like environment over HTTPS/gateway/CDN, as those layers can add or overwrite headers.

Inspect raw headers:

```bash
curl -i http://localhost:8080/embed/lessons/42
curl -i http://localhost:8080/account/security
```

`curl` does not simulate browser ancestor checks. When unauthenticated, `302` or `401` responses can differ from HTML returned after login; inspect the **final response of the target page**, not unauthenticated requests.

## 11. Implementation Mistakes That Let Exceptions Spiral Out of Control

### "Allowed one page, yet every page can now be embedded"

Check whether `.frameOptions(...disable())` landed in the default chain, or whether `frame-ancestors https:`, `frame-ancestors *`, or omitting CSP altogether occurred accidentally. Verify `securityMatcher` paths do not cover sensitive routes and that the default chain genuinely covers the remainder.

### "Configured CSP properly, yet the portal is still blocked"

Check the **final response reaching the browser** for `X-Frame-Options: DENY` injected by Nginx/ingress/CDN, or a second CSP `frame-ancestors 'none'`. Modern browsers enforce all concurrent enforced CSPs; a stricter CSP blocks even when the first policy permits the portal. Also verify `frame-src` on the portal and every ancestor in nested iframes.

### "Matcher looks right, yet the response still has DENY"

Verify the request matches the exception chain according to `@Order`, with exact path prefixes matching context path/route mapping in deployment. `requestMatchers` inside `authorizeHttpRequests` does not split header policies. If the HTTP response is served outside Spring Security (e.g., a separate static server or gateway), Spring's config will not apply.

### "Embeds successfully, yet has no data or keeps looping back to login"

Frame policies only decide rendering permission. `SameSite` cookies, third-party cookie blocking, expired sessions, or missing resource permissions can all prevent a widget from loading. Avoid switching cookies to `SameSite=None` system-wide without analyzing risks and auth flows; for cross-site cookies, `Secure` and HTTPS are crucial requirements.

### "Configured CORS for the portal, yet still cannot embed"

`Access-Control-Allow-Origin` does not grant UI embedding permission. CSP `frame-ancestors` on the **lesson page** decides which portals may embed, while CSP `frame-src` on the **portal** can restrict which sources the portal may load.

### "Dynamic CSP is right per tenant, yet occasionally returns another tenant's origin"

Check cache keys and CDN/reverse proxy layers. Security headers emitted per tenant or user must accompany HTML and data belonging to that same tenant. A shared cached response carrying another tenant's policy breaks embedding isolation and risks data exposure. Prefer explicit cache keys or `Cache-Control: private, no-store` for sensitive responses.

### "404 pages under /embed/lessons/** are also embeddable"

This is a natural consequence of URL-based chain selection: error responses under the prefix can inherit the exception policy. Inspect error HTML and new routes under the prefix. If error responses expose sensitive details, use dedicated error handling or a tighter matcher.

## 12. Pre-Release Checklist

| Verification question | Passing criterion |
| --- | --- |
| Is the list of embeddable endpoints complete? | Only URLs with legitimate embedding purposes match the exception matcher. |
| Do sensitive routes keep deny-by-default? | `DENY` and CSP `'none'` on account/admin/payment and standard URLs. |
| Have partner origins been verified? | Scheme/host/port match with no unintended wildcards. |
| Are multi-level iframes involved? | Every expected ancestor is controlled; no unvetted origins added casually. |
| Was XFO disabled too broadly? | Only the cross-origin embed chain omits default XFO. |
| Are application defense layers intact? | Authentication, authorization, CSRF, session/cookies, and other security headers remain appropriate. |
| Do multiple CSPs or proxies add headers? | Final response at the browser has a consistent policy. |
| Have both browser and HTTP tests been run? | Tested valid portal, unknown portal, non-exception routes, and target browsers. |
| Is CSP tenant/user-specific? | Sources come from trusted configuration; caches and data are isolated. |

## 13. Applied Exercises

**Exercise A — Finding the minimal scope.** A system has `/embed/lessons/42`, `/embed/lessons/42/edit`, `/account/password`, and `/lessons/42`. Only the lesson view at the first URL needs a partner iframe. Choose a matcher or route reorganization to avoid opening the remaining pages to embedding, then explain why `/embed/**` is too broad.

**Exercise B — Comparing access rights vs. embedding rights.** The portal is listed in `frame-ancestors`, yet a learner who has not purchased the course opens the iframe. Should the lesson be displayed? Distinguish browser framing policy from server-side authorization checks.

**Exercise C — Spotting the wrong scope.** Code only has `.authorizeHttpRequests(auth -> auth.requestMatchers("/embed/lessons/**").permitAll())` with no other header config. Explain why this does not create an iframe exception, and why `permitAll` can cause issues if the lesson requires authentication.

**Exercise D — Two partners.** Tenant A uses `https://a.portal.example` and Tenant B uses `https://b.portal.example`. Propose how to bind CSP `frame-ancestors` to each tenant, how to handle caching, and what should happen if a response lacks source configuration.

**Exercise E — Proxy deployment.** Spring Security returns a CSP permitting the portal, while a reverse proxy adds `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'`. Predict behavior in modern and legacy browsers, then describe what to inspect to fix the bug.

**Hints:** A — embeddable routes should be isolated with as narrow a matcher as possible. B — an authorized portal does not replace course-purchase/authorization checks. C — authorization matchers differ from security chain matchers and header writers. D — CSP sources come from trusted server mappings, tenant-isolated caches, defaulting to deny when mapping is missing. E — CSP `'none'` from the proxy blocks modern browsers; XFO `DENY` can block older browsers; fix at the layer emitting the conflicting policy.

## 14. Key Takeaways

**Safe page-embedding exceptions must be designed per endpoint with a well-defined scope.** In Spring Security, use a **chain with a specific matcher** for URLs needing iframes, emit CSP `frame-ancestors` specifying partner sources, and **disable X-Frame-Options only on the exception chain** when cross-origin embedding requires it. The default chain continues emitting `DENY` and `frame-ancestors 'none'` for all other pages.

This approach applies to both **Servlet** and **Reactive/WebFlux**. For exceptions to work without widening risk, verify matchers, origins, every ancestor, access control, sessions, final CSP/XFO policies behind proxies, and real browser test results. **Permission to embed does not equal permission to access data or execute actions.**
