# SAMEORIGIN and Same-Origin Embedding Requirements

## 1. When Is SAMEORIGIN Needed?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser protection layers for both Servlet and Reactive applications. The **Clickjacking Protection** topic group focuses on *clickjacking* risks: an untrusted page attempts to place the application's UI inside an `<iframe>` to trick users into interacting with sensitive buttons, forms, or actions.

The `X-Frame-Options: DENY` policy rejects all embedding, even internally within the application. However, some products have legitimate requirements: an online learning page needs to embed a quiz panel, a dashboard needs to embed a chart, or a main page needs to embed a support widget. If the **parent page and embedded page truly share the same origin**, `SAMEORIGIN` can satisfy this requirement while still blocking pages from other origins.

```http
X-Frame-Options: SAMEORIGIN
```

**Meaning:** supporting browsers can render the document in a frame when the same-origin condition is met; if the parent page is on a different origin, the browser refuses. `SAMEORIGIN` is a policy on the **response of the embedded document**, not an attribute placed on the parent page's iframe tag.

Design example:

- `https://learn.example.com/course/42` is the parent page.
- `https://learn.example.com/widgets/quiz` is the quiz page to embed.
- `https://external.example.net/trick` is a page not allowed to embed the quiz.
- `https://learn.example.com/account/password` is a password-change page that **does not need** embedding and should still use `DENY`.

Configuration goal: allow internal embedding for **`/widgets/**`**, keep stricter policies for the remaining pages, and verify behavior with both browser and HTTP tests.

## 2. Understanding "Same Origin" Accurately

An HTTP(S) URL **origin** is the tuple **scheme + host + port**. Two URLs are considered same-origin when all three components match after applying URL normalization rules, where the default port for HTTPS is 443 and for HTTP is 80.

Suppose the embedded document comes from `https://learn.example.com/widgets/quiz`:

| Parent page origin | Same origin? | Reason |
| --- | --- | --- |
| `https://learn.example.com/course/42` | Yes | Same HTTPS scheme, host, and port. |
| `https://learn.example.com:443/course/42` | Yes | Port 443 is the default port for HTTPS. |
| `http://learn.example.com/course/42` | No | HTTP scheme differs from HTTPS. |
| `https://learn.example.com:8443/course/42` | No | Different port. |
| `https://app.learn.example.com/course/42` | No | Different host due to the `app` subdomain. |
| `https://example.com/course/42` | No | Different host, even though the domain is related. |
| `https://attacker.example.org/demo` | No | Completely different origin. |

In particular, **same-site is not the same as same-origin**. Two subdomains `app.example.com` and `learn.example.com` may belong to the same *site* for cookie policies while still having different **origins**. A cookie with `SameSite=Lax` or `SameSite=Strict` does not turn two origins into one.

When testing on a local machine:

```text
http://localhost:8080/course     -> http://localhost:8080/widgets/quiz  (same origin)
http://localhost:9090/frame-test -> http://localhost:8080/widgets/quiz  (cross-origin)
```

Changing only the port is enough for `SAMEORIGIN` to reject an iframe from a parent page on a different port. In production, a frontend at `https://www.example.com` and a backend/view at `https://app.example.com` are **not** same-origin simply because they belong to the same organization.

## 3. Where Does the Browser Enforce SAMEORIGIN?

Suppose the parent page at `/course/42` contains:

```html
<iframe
  src="/widgets/quiz"
  title="Course Quiz"
  width="900"
  height="560">
</iframe>
```

The server returns the HTML of `/widgets/quiz` along with the header `X-Frame-Options: SAMEORIGIN`. The browser evaluates the policy **on the `/widgets/quiz` response** before rendering the document inside the iframe.

```mermaid
flowchart LR
    A["Parent page creates iframe"] --> B["GET /widgets/quiz"]
    B --> C["Response has<br/>X-Frame-Options: SAMEORIGIN"]
    C --> D{"Is embedding context<br/>same-origin?"}
    D -- "Yes" --> E["May display widget<br/>if no other block applies"]
    D -- "No" --> F["Refuse to render widget"]
```

Three common points of confusion:

1. **`SAMEORIGIN` does not override other policies.** If the application also sends CSP `frame-ancestors 'none'`, modern browsers will refuse the iframe even when the parent page is same-origin.
2. **Being allowed to embed does not mean being authorized to access.** The endpoint must still enforce session, authorization, and data visibility checks for the user.
3. **Nested frames require attention to the entire ancestor chain.** Checking `X-Frame-Options: SAMEORIGIN` in older browsers/versions is not completely uniform across multiple iframe nesting levels. If you strictly require *every ancestor* to be same-origin, also use CSP `frame-ancestors 'self'` and test across supported browsers.

For example, the following chain can be tricky to evaluate if relying solely on XFO:

```text
https://outsider.example.org  (top-level page)
  └── https://learn.example.com/course/42
        └── https://learn.example.com/widgets/quiz
```

Even though the quiz's direct parent is same-origin, the top-level page is cross-origin. CSP `frame-ancestors 'self'` on **quiz** requires **all evaluated ancestors** to be same-origin, so it blocks the chain above. In multi-level embedding flows, do not infer complete safety solely from checking the direct parent page's origin.

## 4. Choosing Between SAMEORIGIN, DENY, and CSP frame-ancestors

| Mechanism on response | Allows same-origin embedding | Allows external-origin embedding | When to use |
| --- | --- | --- | --- |
| `X-Frame-Options: DENY` | No | No | Pages with no iframe requirement. |
| `X-Frame-Options: SAMEORIGIN` | Possible, unless blocked by another policy | No | Pages needing internal same-origin iframes. |
| CSP `frame-ancestors 'none'` | No | No | Forbids all ancestors in CSP-supporting browsers. |
| CSP `frame-ancestors 'self'` | Yes | No | Validates the entire ancestor chain as same-origin. |
| CSP `frame-ancestors 'self' https://portal.example.com` | Yes | Yes, for the listed origin | Widgets permitting an external-origin portal. |

To protect an internal widget, a consistent configuration is:

```http
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'self'
```

**Distinguishing two similarly named CSP directives:**

- `frame-ancestors` lives on the **embedded page's response** and controls **who may embed that page**.
- `frame-src` lives on the **parent page's response** and controls **which sources the parent page may load into an iframe**.

A parent page with CSP `frame-src 'self'` still cannot embed a child page with `X-Frame-Options: DENY`. Conversely, a child page allowing embedding via `SAMEORIGIN` can still be blocked by CSP `frame-src 'none'` on the parent page. Both sides must permit the relationship under their respective policies.

`frame-ancestors` must be sent via the **`Content-Security-Policy` HTTP response header**, never inside `<meta http-equiv="Content-Security-Policy">`. Spring Security **does not send a general CSP by default**; you must configure it when adding this directive.

### When Cross-Origin Embedding Is Truly Needed

If the portal is at `https://portal.example.com` while the widget is at `https://learn.example.com`, `SAMEORIGIN` **does not meet** the requirement. There are two design choices:

1. Serve the parent page and widget under a **single controlled origin**, such as via a properly configured reverse proxy; still enforce routing controls and isolate untrusted content.
2. Allow the exact portal origin using CSP `frame-ancestors 'self' https://portal.example.com` and do not send XFO `SAMEORIGIN` **specifically on the widget response**, because XFO has no modern origin-list equivalent. This approach requires browsers that support CSP `frame-ancestors` and thorough testing.

Do not use `X-Frame-Options: ALLOW-FROM` as a new solution: browser support is inconsistent. Do not open embedding across all routes just to serve one widget.

## 5. Spring Security Servlet: Configuring by URL Group

Spring Security on Servlet uses `HttpSecurity` to build a `SecurityFilterChain`. When standard security headers are enabled, `X-Frame-Options` defaults to **`DENY`**. To use `SAMEORIGIN`, modify the configuration accordingly.

The example below uses two chains: `/widgets/**` allows same-origin embedding, while other pages remain blocked from embedding. Each response receives a CSP consistent with XFO.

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
    SecurityFilterChain widgetChain(HttpSecurity http) throws Exception {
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

Expected results:

| Response | `X-Frame-Options` | CSP `frame-ancestors` |
| --- | --- | --- |
| `/widgets/quiz` | `SAMEORIGIN` | `'self'` |
| `/widgets/chart` | `SAMEORIGIN` | `'self'` |
| `/account/password` | `DENY` | `'none'` |
| `/admin/users` | `DENY` | `'none'` |

`@Order(1)` ensures the chain with the specific widget matcher is evaluated before the remaining chain. The default chain sets no `securityMatcher` and therefore applies to the remaining requests. The example uses `authenticated()` to focus on the embedding policy; a real application must add appropriate authorization rules, login mechanisms, and other controls. `frameOptions` is a header configuration and **does not replace** endpoint access checks.

**When the entire application needs same-origin iframes:** you can write a single chain with:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin())
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'self'")))
```

This is a replacement snippet for `headers(...)`, not standalone Java code. The single-chain approach is less suitable if the application includes sensitive screens that should never be embedded.

## 6. Spring Security Reactive / WebFlux: Equivalent Configuration

In WebFlux, configuration is based on `ServerHttpSecurity` and `SecurityWebFilterChain`. With standard security headers enabled, `X-Frame-Options: DENY` is also the default; configuring `SAMEORIGIN` uses `XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN`.

Example splitting into two chains using the same rule as Servlet:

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
    SecurityWebFilterChain widgetChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/widgets/**"))
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame
                    .mode(XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'self'")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain defaultChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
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

The API differences lie in `authorizeExchange`, `SecurityWebFilterChain`, the WebFlux matcher, and the mode enum. **The HTTP header values received by the browser remain identical**. If the application has both HTML endpoints and API endpoints, verify the exact chain protecting each HTML response; do not assume `/api/**` chain configuration automatically applies to widgets on another route.

## 7. Hands-On Exercise: iframe Accepted on Same Origin

Use a test Spring Boot application you control at `http://localhost:8080`, with either the Servlet or Reactive configuration above. Suppose route `GET /widgets/quiz` returns HTML and route `GET /account/password` returns HTML; both routes exist solely to observe policies without performing real data modifications.

### 7.1. Create a Same-Origin Embedding Page

Serve the following HTML from the same origin `http://localhost:8080`, for example route `GET /course/demo`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>SAMEORIGIN Test</title>
</head>
<body>
  <h1>Test Course</h1>
  <iframe
    src="/widgets/quiz"
    title="Internal Quiz"
    width="900"
    height="500"></iframe>
</body>
</html>
```

After logging in with a test account, the `/widgets/quiz` iframe **can render** because the widget's response allows `SAMEORIGIN` and CSP `frame-ancestors 'self'`. Remember that other factors such as authorization, authentication, routing, and the parent page's CSP can still block it.

### 7.2. Create a Cross-Origin Embedding Page

Serve the same HTML snippet from `http://localhost:9090/frame-test.html`. There, `src="/widgets/quiz"` would point to **localhost:9090**, not 8080. To test the real target page, replace it with an absolute URL:

```html
<iframe
  src="http://localhost:8080/widgets/quiz"
  title="Widget on another origin"
  width="900"
  height="500"></iframe>
```

Now the parent page's origin is `http://localhost:9090` and the widget's is `http://localhost:8080`; because the port differs, embedding must be refused. Check the Console to confirm the block reason is XFO/CSP rather than a network or authentication error.

### 7.3. Verify an Endpoint That Still Uses DENY

On `http://localhost:8080/course/demo`, change `src` to `/account/password`. Even though it is same-origin, the iframe must still be refused because `/account/password` responds with `DENY` and CSP `frame-ancestors 'none'`.

### 7.4. Inspect the Actual Responses

```bash
curl -i http://localhost:8080/widgets/quiz
curl -i http://localhost:8080/account/password
```

If the endpoint requires authentication, `curl` may receive a `302` redirect to login or a `401`. In that case, inspect the **Network** tab in a logged-in browser or send an appropriately authenticated test request. What matters is the **final response of the exact page being rendered**; a redirect or a login page with a different policy can prevent the iframe from displaying.

A correct response header only confirms server configuration; **testing in a browser confirms how the iframe is handled**. In production, proxies, CDNs, and gateways can modify headers before they reach users.

## 8. Regression Testing with Spring Security

Assume the demo endpoints return HTTP `200 OK` when authenticated. The snippets below focus on asserting response headers, with `spring-security-test` configured in the project.

### 8.1. Servlet: MockMvc

```java
mockMvc.perform(get("/widgets/quiz").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "SAMEORIGIN"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'self'"));

mockMvc.perform(get("/account/password").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));
```

This is the test body; you need route fixtures, `MockMvc`, and static imports for `get`, `user`, `status`, and `header`. If CSP contains additional directives, assert that `frame-ancestors` has the expected value rather than matching the entire policy string.

### 8.2. Reactive / WebFlux: WebTestClient

```java
webTestClient.mutateWith(mockUser("tester"))
    .get().uri("/widgets/quiz")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "SAMEORIGIN")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'self'");

webTestClient.mutateWith(mockUser("tester"))
    .get().uri("/account/password")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");
```

`mockUser` here is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. Create routes and test permissions that match your application model.

### 8.3. Browser Test Matrix

| Parent page | URL in iframe | Expected result |
| --- | --- | --- |
| `http://localhost:8080/course/demo` | `http://localhost:8080/widgets/quiz` | Embedded if authenticated and not blocked by another policy. |
| `http://localhost:9090/frame-test.html` | `http://localhost:8080/widgets/quiz` | Blocked due to different origin. |
| `http://localhost:8080/course/demo` | `http://localhost:8080/account/password` | Blocked because endpoint uses `DENY`. |
| `https://portal.example.com` | `https://learn.example.com/widgets/quiz` | Blocked by `SAMEORIGIN`, even if both hosts belong to the same company. |
| Same-origin page inside an external page's iframe | Widget nested inside that iframe | With CSP `frame-ancestors 'self'` on the widget, blocked due to cross-origin ancestor. |

## 9. Analyzing Real-World Conflicts

### 9.1. "Same domain, so why is the iframe still rejected?"

Compare the **exact origin**, including scheme, hostname, and port. A subdomain, port 8443, or `http` vs. `https` all make origins different. Check the URL **after redirects**. `https://learn.example.com` and `https://app.learn.example.com` belong to the *same domain family*, not the same origin.

### 9.2. "Set SAMEORIGIN, yet the Console says frame-ancestors 'none'"

The response may simultaneously send:

```http
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'none'
```

This is a **conflicting** configuration. An enforced CSP with `frame-ancestors 'none'` blocks embedding. When the widget requires internal embedding, change the CSP policy **on the widget** to `frame-ancestors 'self'` while keeping `'none'` on sensitive pages. Note that a gateway, web server, or multiple application layers can each add CSP headers, resulting in multiple enforced policies at once.

### 9.3. "CORS already allows the other origin, yet the iframe is blank"

CORS governs how JavaScript from another origin reads responses and sends certain cross-origin requests; CORS **does not allow** a target page to be embedded against `X-Frame-Options` or `frame-ancestors`. Adjusting `Access-Control-Allow-Origin` will not fix UI embedding issues.

### 9.4. "The iframe loads the login page, but the widget never appears"

If the cookie/session is invalid, the widget request may redirect to login while login sends `DENY`. First check authentication, the post-redirect URL, and the headers of the final HTML page. Having the parent page and iframe on the **same origin** generally avoids some third-party cookie issues, but does not guarantee the account has permission or remove sandbox-related restrictions.

### 9.5. "Same-origin embed, yet still refused by the parent page's CSP"

Aside from the widget's `frame-ancestors`, the parent page may specify `frame-src 'none'` or allow only other sources. In that case, the parent page itself is blocking the iframe load. Inspect **both responses** and configure them consistently for the business requirement rather than adjusting only the widget.

### 9.6. "The app hosts user-uploaded HTML on the same origin"

`SAMEORIGIN` does not distinguish trusted from untrusted pages **when they share the same origin**. An HTML page controlled by a user and served from the same origin can become a parent page embedding the widget, creating UI redressing risk within the same-origin boundary. Avoid serving untrusted HTML from the same origin as sensitive applications, sanitize inputs, prevent XSS, and grant `SAMEORIGIN` only to content that genuinely requires iframes. Do not treat same-origin as proof that every page on that origin is controlled by the application team.

## 10. Safe Design and Self-Check Questions

When choosing `SAMEORIGIN` in a Spring Security system, you should be able to answer these questions:

1. **Which endpoints actually need embedding?** Identify exact routes such as `/widgets/**`; keep `DENY` on everything that does not need embedding.
2. **Who will embed this endpoint?** Verify scheme, host, and port completely. If the parent page is on an external origin, `SAMEORIGIN` is unsuitable.
3. **Are frames nested?** If so, use CSP `frame-ancestors 'self'` so all ancestors must satisfy the same-origin condition.
4. **Do other protection layers conflict?** Check the parent page's `frame-src`, the child page's CSP and XFO, and reverse proxy/CDN configurations.
5. **Is the endpoint still authorized and CSRF-protected?** Allowing embedding does not exempt authentication, data-level authorization, CSRF protection, or confirmation for dangerous operations.
6. **Has it been verified in both browsers and automated tests?** Header tests can pass while the iframe is still blocked by another CSP; test both same-origin and cross-origin flows.

### Practice Exercises

**Exercise A:** Page `https://learn.example.com/classes` embeds `https://learn.example.com:8443/widgets/quiz`. Explain why `SAMEORIGIN` rejects it and propose an implementation where both pages are genuinely same-origin while preserving authorization controls.

**Exercise B:** A dashboard and widget are both at `https://app.example.com`. The widget response sends `X-Frame-Options: SAMEORIGIN` and `Content-Security-Policy: frame-ancestors 'none'`. Predict the embedding outcome, identify the conflicting header, and propose a matching policy pair.

**Exercise C:** Design two security chains for `/widgets/**` and `/admin/**` in Servlet or Reactive. Write assertions verifying that the widget receives `SAMEORIGIN` / `'self'` and the admin page receives `DENY` / `'none'`. Then test using one same-origin parent page and one cross-origin parent page.

**Check hints:** A — different port creates a different origin; unify URLs under one HTTPS origin via a properly configured proxy. B — CSP `'none'` blocks it; the widget should use `frame-ancestors 'self'` together with `SAMEORIGIN`. C — verify both actual headers and browser rendering behavior.

## 11. Summary

**`X-Frame-Options: SAMEORIGIN`** enables a web page to support **internal same-origin** iframes while preventing external-origin pages from embedding that UI. "Same origin" depends on **scheme, host, and port**, not on whether two URLs belong to the same company or cookie *site*. In Spring Security, both Servlet and WebFlux can configure `SAMEORIGIN` per endpoint while keeping `DENY` on routes that do not need iframes. Combining `SAMEORIGIN` with **CSP `frame-ancestors 'self'`**, authentication/authorization, and browser testing protects even nested-iframe scenarios or multi-layer HTTP configurations.
