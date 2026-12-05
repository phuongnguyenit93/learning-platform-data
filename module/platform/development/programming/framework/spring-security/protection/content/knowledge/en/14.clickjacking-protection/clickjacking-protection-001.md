# Clickjacking and Misled Interactions in iframes

## 1. The Problem: Users Click What They See, Not What Actually Receives the Click

**Clickjacking** (hijacking clicks, a form of *UI redressing*) is a technique that tricks users into interacting with a different UI than the one they believe they are using. A typical scenario: an attacker-controlled page embeds a legitimate page inside an `<iframe>`, makes the iframe transparent or partially obscures it beneath a decoy button, and lures the user into clicking a spot. The browser routes the click to the real button inside the embedded page.

For example, in an administration system: a user is logged in at `https://admin.example.com` and opens `https://promo.attacker.example`. The second page displays a "Claim Gift" button, but directly beneath that button is an iframe containing the configuration-change page of the admin system. If the browser allows embedding and the "Claim Gift" button aligns with "Confirm Change", a single click can trigger an administrative action using the user's active login session.

Common conditions required for the attack to succeed:

1. The target page **allows itself to be embedded** by an untrusted external page.
2. The victim visits the attacker's page while the target page exposes sensitive functionality operable via the UI.
3. The login session or required context remains valid inside the iframe. This depends on both cookie policy and browser behavior; not every cookie is sent in cross-site embeds.
4. The attacker can predict or position the target clickable element, using overlays, opacity, scrolling, or multi-step lures.

**Key takeaway:** The *Same-Origin Policy* generally prevents the attacking page's JavaScript from reading the DOM inside a cross-origin iframe, but it **does not automatically prevent human clicks** from being delivered to the page inside the iframe. The target page must actively decide who is allowed to embed it.

```mermaid
flowchart LR
    A["Decoy page<br/>controlled by attacker"] --> B["Embed target page<br/>via iframe"]
    B --> C["Apply misleading<br/>visual overlay"]
    C --> D["User clicks<br/>decoy target"]
    D --> E["Browser forwards<br/>click to iframe"]
    E --> F["Sensitive action<br/>on target page"]
    G["X-Frame-Options /<br/>CSP frame-ancestors"] -. "Blocks embedding step" .-> B
```

When the target page refuses to be embedded, the attack flow is stopped **before the user interaction step**. Blocking iframes is valuable for password-change pages, payments, privilege grants, email updates, account settings, and administrative screens.

## 2. Which Defense Layers Actually Address Clickjacking?

| Mechanism | What does it protect? | Does it replace an anti-embedding policy? |
| --- | --- | --- |
| `X-Frame-Options` | Instructs the browser to deny or restrict embedding **this response** in a frame. | Yes, it is a direct defense layer. |
| CSP `frame-ancestors` | Explicitly specifies which origins are allowed to be **ancestors** of the response, including nested iframe chains. | Yes, it is a flexible option for declaring a list of valid embedding sources. |
| CSRF token | Prevents forged requests missing a valid token. | **No**: the user can actually click the button on the legitimate page inside the iframe, so the form still carries a valid CSRF token. |
| CORS | Controls whether JavaScript from another origin can read responses and perform certain cross-origin requests. | **No**: CORS controls are not controls over whether a page can be rendered inside an iframe. |
| `SameSite` cookie | Can restrict sending cookies in cross-site embedded contexts. | Only mitigates some cases; cannot replace blocking embedding, especially for same-site relationships, non-cookie sessions, or public content. |
| CSP `frame-src` / `child-src` | Specifies **which sources the current page is allowed to embed**. | **No**: opposite direction from `frame-ancestors`, which specifies **who is allowed to embed the current page**. |
| iframe `sandbox` attribute | Restricts permissions of the iframe created by the **parent page**. | Does not guarantee protection for a target page against a malicious parent page because the attacker controls how the iframe is created. |

A Spring Security application must set the policy on the **HTTP response of the target page**. You cannot rely on JavaScript "frame-busting" code such as `if (top !== self) top.location = self.location`: this mechanism can be restricted by sandbox attributes, browser policies, and other edge cases; it does not replace browser-enforced headers.

## 3. Two Important HTTP Response Headers

### 3.1. `X-Frame-Options`: The Simple Policy

```http
X-Frame-Options: DENY
```

- `DENY`: denies embedding the page in a frame, **even for same-origin parent pages**.
- `SAMEORIGIN`: allows embedding only in a same-origin context as enforced by the browser. An origin consists of **scheme, host, and port**; a different port is normally a different origin.
- `ALLOW-FROM`: legacy syntax, not consistently supported across modern browsers; do not use it to allowlist origins in new applications.

For administrative or sensitive pages that have no embedding requirement, `DENY` is an easily verifiable default choice.

### 3.2. Content Security Policy `frame-ancestors`: The Fine-Grained Policy

```http
Content-Security-Policy: frame-ancestors 'none'
```

| `frame-ancestors` value | Meaning |
| --- | --- |
| `'none'` | No page may embed the response, including same-origin pages. |
| `'self'` | Only ancestor pages with the same origin as the response are allowed. |
| `'self' https://portal.example.com` | Allows same-origin or `https://portal.example.com` as ancestors. |
| `https://portal.example.com` | Specifies the allowed embedding origin; does not implicitly allow `'self'` if omitted. |

For example, if `https://app.example.com/embed/report` sends the header:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

then a page at `https://portal.example.com` can embed the report, while `https://random.example.net` cannot. For nested iframes, **every ancestor page** must match `frame-ancestors`. The browser checks this policy before rendering the response inside the frame.

Three rules to remember:

1. `frame-ancestors` must be delivered in the **HTTP `Content-Security-Policy` header** of the embedded content; placing it in `<meta http-equiv="Content-Security-Policy">` has no effect for this directive.
2. CSP is **not added automatically** just because Spring Security is enabled. It must be declared if you want to use `frame-ancestors`.
3. If both CSP `frame-ancestors` and `X-Frame-Options` are present, modern browsers prioritize the active CSP policy. However, leaving `X-Frame-Options: DENY` alongside a CSP that allows an external origin can cause conflicts in older browsers or through proxies. Test the final response configuration and target browsers.

## 4. Spring Security Defaults

With a standard HTTP security configuration and **without disabling the default security headers**, Spring Security sends:

```http
X-Frame-Options: DENY
```

This applies to both the Servlet stack (`HttpSecurity`, `SecurityFilterChain`) and the Reactive stack (`ServerHttpSecurity`, `SecurityWebFilterChain`). The header is added by the security filter when a request passes through the matching security chain. Spring Security does **not** configure a general CSP policy by default because every application has different resource and embedding requirements.

Before changing the configuration, clearly identify your product needs:

- **No iframes needed:** keep `X-Frame-Options: DENY` and optionally add CSP `frame-ancestors 'none'`.
- **Same-origin iframes only:** configure `SAMEORIGIN` and CSP `frame-ancestors 'self'`.
- **A cross-origin partner needs to embed a subset of pages:** use an explicit origin list in CSP `frame-ancestors` for **that specific URL group only**; handle `X-Frame-Options` accordingly so it does not block unexpectedly, while keeping all remaining pages on `DENY`.

Do not disable all security headers just to allow one iframe. Disabling `headers` can also strip other protective headers such as `X-Content-Type-Options` and custom headers configured by the application.

## 5. Configuring Spring Security on Servlet

The examples below use the modern Spring Security lambda configuration style and `SecurityFilterChain`. They assume the application already has appropriate authentication configured; the code focuses strictly on anti-embedding headers.

### 5.1. Block Embedding on All Pages

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives("frame-ancestors 'none'")))
        .build();
}
```

Spring Security still keeps the default `X-Frame-Options: DENY`; the snippet above **adds** CSP `frame-ancestors 'none'`. There is no need to call `frameOptions(frame -> frame.disable())` in this case.

### 5.2. Allow Same-Origin Embedding

If the application needs internal iframes, such as a dashboard embedding another widget with the **same scheme, host, and port**:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin())
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'self'")))
```

This replaces the `headers(...)` block in the previous example, **not a standalone code snippet**. Neither `SAMEORIGIN` nor `'self'` allows iframes from an external origin.

### 5.3. Allow Only One Partner Portal to Embed `/embed/**`

Suppose `https://portal.example.com` is allowed to embed a report at `https://app.example.com/embed/report`, while `/account` and `/admin` must still block embedding. Use two security chains with explicit ordering:

```java
@Configuration
@EnableWebSecurity
class SecurityConfig {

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
                        "frame-ancestors 'self' https://portal.example.com")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

The corresponding imports belong to `org.springframework.context.annotation` (`@Bean`, `@Configuration`), `org.springframework.core.annotation.Order`, `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.config.annotation.web.configuration.EnableWebSecurity`, and `org.springframework.security.web.SecurityFilterChain`.

Expected results:

| Requested URL | `X-Frame-Options` | CSP `frame-ancestors` |
| --- | --- | --- |
| `/embed/report` | Not emitted by the `/embed/**` chain | `'self' https://portal.example.com` |
| `/account`, `/admin` | `DENY` (default) | `'none'` |

**Why disable `frameOptions` in the first chain?** `X-Frame-Options` has no widely compatible way to list an external origin like `https://portal.example.com`. Removing `DENY` **only on the URL group that needs embedding** allows CSP `frame-ancestors` to act as the policy for those pages. For browsers that do not support `frame-ancestors`, this approach provides no equivalent anti-embedding policy; evaluate legacy browser support requirements before allowing cross-origin embedding.

In a real system, both chains must also preserve authentication, authorization, CSRF, session, and other headers appropriate for the application. Do not use this example to bypass access checks on the embedded endpoint: **being allowed to render in an iframe does not mean being authorized to access the data**.

## 6. Configuring Spring Security on Reactive / WebFlux

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`, **not** `HttpSecurity`. To block iframes application-wide:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives("frame-ancestors 'none'")))
        .build();
}
```

WebFlux also emits `X-Frame-Options: DENY` by default. If **same-origin** embedding is needed, replace the `headers(...)` block with:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame
        .mode(XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'self'")))
```

Here `XFrameOptionsServerHttpHeadersWriter` belongs to `org.springframework.security.web.server.header`.

When an external origin must be allowed on a subset of URLs, WebFlux also supports multiple `SecurityWebFilterChain` beans and path matchers:

```java
@Bean
@Order(1)
SecurityWebFilterChain reactiveEmbeddablePages(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/embed/**"))
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .headers(headers -> headers
            .frameOptions(frame -> frame.disable())
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "frame-ancestors 'self' https://portal.example.com")))
        .build();
}
```

The matcher in the example is in `org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher`. Define an additional `@Order(2)` chain with no matcher restriction for the remaining routes, using `frame-ancestors 'none'` and the default `X-Frame-Options` `DENY`, just like in the Servlet approach. The chains must cover all paths intended to be protected.

## 7. Hands-On Observation of Browser Behavior

Experiment on **a test application and test account you control**:

1. Create an `/account` or `/demo-action` page in a Spring Security application at `http://localhost:8080`, configured with `X-Frame-Options: DENY`.
2. Create a separate HTML page at `http://localhost:9090/frame-test.html` with the following content:

   ```html
   <!doctype html>
   <html lang="en">
   <head><meta charset="utf-8"><title>Anti-Embedding Test</title></head>
   <body>
     <h1>Cross-Origin iframe Test</h1>
     <iframe
       src="http://localhost:8080/account"
       title="Test Account Page"
       width="900"
       height="500"></iframe>
   </body>
   </html>
   ```

3. Open the test page in a browser. With the `DENY` header, the iframe does not display the target content; the Console typically reports that embedding was refused due to `X-Frame-Options` or CSP.
4. Inspect the **Network** tab, select the **actual response of the target URL**, and verify `X-Frame-Options` and `Content-Security-Policy`. If the request redirects to a login page, also inspect the final response after redirect and a valid authenticated context.
5. Switch to `SAMEORIGIN` / `'self'` and retry: `localhost:9090` is still **not** allowed to embed `localhost:8080` because the **port differs**. Only a parent page with the exact same origin `http://localhost:8080` can embed it.
6. For the `/embed/**` example, replace the demo origin with the origin allowed in CSP and verify that **only** URLs in this group render.

You can inspect headers directly (using appropriate URLs and credentials):

```bash
curl -i http://localhost:8080/account
curl -i http://localhost:8080/embed/report
```

`curl` is useful for inspecting headers, but **it does not prove that the browser enforced** the iframe policy. Testing in a browser is what confirms behavior. When the application runs over HTTPS, also inspect responses served through reverse proxies/CDNs because they may add, overwrite, or strip headers.

## 8. Automated Testing to Prevent Misconfiguration

### 8.1. Servlet: MockMvc

With `spring-security-test` and the security configuration from Section 5.3, test headers on both blocked and embeddable URLs:

```java
mockMvc.perform(get("/account").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));

mockMvc.perform(get("/embed/report").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors 'self' https://portal.example.com"));
```

This is an illustrative test body: add `/account` and `/embed/report` fixtures/controllers, `MockMvc` setup, and the static imports `get`, `user`, `status`, and `header` according to your project. If the response contains multiple CSP directives, assert the `frame-ancestors` directive within the policy value rather than assuming the header contains only a single directive.

### 8.2. Reactive: WebTestClient

For a WebFlux application with an `/account` endpoint returning `200 OK` under a mock authenticated user:

```java
webTestClient.mutateWith(mockUser("tester"))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");
```

`mockUser` comes from `SecurityMockServerConfigurers` in `spring-security-test`. For endpoints requiring specific privileges, supply the appropriate role/authority in the test. Also verify that **no `X-Frame-Options: DENY` header is present** on endpoints allowed to be embedded by external origins and that the exact `frame-ancestors` list is emitted.

### 8.3. Integration Testing in Deployed Environments

| Scenario | Expected Result |
| --- | --- |
| Malicious page embeds `/admin` | Refused by `DENY` or `'none'`. |
| Same-origin page embeds `/account` when `DENY` | Still refused. |
| Same-origin page embeds a widget configured with `SAMEORIGIN` / `'self'` | Rendered if other controls permit. |
| `https://portal.example.com` embeds `/embed/report` | Rendered when the user is authorized and the browser supports CSP. |
| Unlisted origin embeds `/embed/report` | Refused per `frame-ancestors`. |
| URL outside `/embed/**` embedded by portal | Refused; the exception does not leak to the rest of the site. |
| Embedded page goes through login redirect | Check headers and policies of **every response** involved, especially the final rendered page. |

## 9. Diagnosing Common Issues

**"CSP is configured, but the partner's iframe is still blank."** Check whether the embedded response still has `X-Frame-Options: DENY` / `SAMEORIGIN`; a reverse proxy, gateway, or another security header configuration may be adding it. Check the CSP policy on every ancestor if iframes are nested, verify the partner's exact scheme/host/port, and inspect the browser Console.

**"The iframe loads on localhost, but fails when deployed."** Compare headers from the actual HTTPS response. An environment may add a strict CSP, duplicate headers, or redirect to a different origin/login page. Also check for mixed content if the parent page is HTTPS while the iframe uses HTTP.

**"CORS is configured for the portal, yet embedding is still blocked."** CORS governs JavaScript reading resources across origins. UI embedding permission depends on `X-Frame-Options` and CSP `frame-ancestors` on the **target page's response**, not `Access-Control-Allow-Origin`.

**"`frame-src` is set in the portal, yet the target app still does not appear."** `frame-src` is only the policy on the **embedding page**, whereas the target app must permit the parent page via `frame-ancestors`. Both sides can simultaneously enforce their own policies.

**"Allowed `/embed/**`, yet the login page still does not appear inside the iframe."** The login page is typically on a different route and remains `DENY`. This is not necessarily a bug; redesign the login flow—for example, authenticate in a top-level window before opening the embeddable content. Do not blindly open login and account pages to embedding just to treat the symptom.

**"Disabled `frameOptions`, leaving no protection."** Disabling `X-Frame-Options` on a URL group is **only safe when replaced with an exact `frame-ancestors` directive**, tested on supported browsers, and no sensitive paths accidentally match the embeddable group. Never call `headers(headers -> headers.disable())`.

## 10. Design Principles When iframes Are Truly Required

- **Closed by default, URL-scoped exceptions:** apply `DENY` / `'none'` system-wide; open embedding only for screens with a concrete business justification.
- **Explicit origin allowlist:** use the HTTPS scheme and specific hosts. Account for ports if the app runs on a non-standard port. Avoid broad wildcards unless you control all subdomains.
- **Independent authorization:** `/embed/**` endpoints must still authenticate, verify ownership, and enforce access control; never expose data solely because the parent page belongs to a trusted origin.
- **Protect dangerous actions:** maintain CSRF protection, server-side authorization checks, and consider explicit confirmation for high-impact actions; these act as complementary layers alongside anti-embedding policies.
- **Verify cookies and sessions:** `SameSite`, `Secure`, third-party cookie blocking, and session storage can affect authentication inside an iframe. Solve login requirements properly rather than weakening cookie policies application-wide for a single embedded screen.
- **Inspect end-to-end headers:** web servers, Spring Security, gateways, reverse proxies, CDNs, and separate CSP configurations can all affect the final response. Multiple enforced CSP headers can make the effective policy stricter than intended.
- **Cover both Servlet/Reactive and all chains:** when multiple security chains coexist, every path must match its intended chain. A route falling outside a security chain may miss headers.

### Applied Scenario

An online learning platform has a dashboard at `https://learn.example.com`. Course content opens inside a **same-origin** iframe, while email-change and admin pages must never be embedded. The right approach is to allow `SAMEORIGIN` / `frame-ancestors 'self'` **only on the learning pages that require embedding** and keep `DENY` / `'none'` everywhere else. If a partner at `https://partner.example.org` later needs to embed a lesson, add the partner origin only to `frame-ancestors` on **that exact lesson page group**, while also verifying access control, cookie behavior, and supported browsers.

## 11. Key Takeaways

Clickjacking exploits **the gap between the UI a user sees and the element that actually receives the interaction**. In Spring Security, the direct defense layer is the **`X-Frame-Options`** response header and especially CSP **`frame-ancestors`** when specific legitimate embedding origins must be permitted. The `DENY` default protects pages that do not need iframes well. When granting exceptions, scope them by path, declare exact origins, preserve authentication/CSRF, and verify behavior with both header tests and real browsers.
