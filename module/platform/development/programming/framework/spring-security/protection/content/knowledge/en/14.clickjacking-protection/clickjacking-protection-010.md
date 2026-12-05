# Evaluating iframe Needs of UI Libraries or Legacy Applications

## 1. Why Audit iframes Before Changing Security Headers?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we implement Spring Security's HTTP and browser defense layers—including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection—for both **Servlet** and **Reactive/WebFlux** applications. In the **Clickjacking Protection** chapter, a common deployment mistake is enabling or tightening `X-Frame-Options` and CSP `frame-ancestors` without **knowing where legacy UI code actually uses iframes**.

For example: a Spring Boot application has account management pages, a legacy content editor, an internal dashboard, and a partner reporting area. After updating Spring Security, the team observes:

- The WYSIWYG editor has a blank editing area.
- An internal screen that previously embedded `/legacy/charts` no longer displays.
- A partner portal cannot load `/embed/reports/quarterly`.
- A third-party video widget is blocked, even though the application itself is not embedded by any other website.

These four symptoms **do not necessarily share the same root cause**. Specifically, if the application is the **parent page** embedding external resources, inspect the parent's CSP `frame-src` or the provider's policy. If the application is the **child page** being embedded, inspect `X-Frame-Options` and `frame-ancestors` on the application's response.

**Lesson goal:** build a methodology to inventory iframe needs, assess clickjacking risk, classify per-endpoint exceptions, choose whether to retain or replace iframes, and implement safely with Spring Security.

## 2. An iframe Can Serve Many Different Purposes

Never spot `<iframe>` and immediately disable clickjacking protection. A library may create frames via JavaScript, use `srcdoc` or `about:blank`, or mutate the DOM at runtime. Conversely, a page embedded by an external application may **contain zero iframe tags in its own HTML**.

| Usage pattern | Who is the parent page? | Who is the child page? | Questions to verify |
| --- | --- | --- | --- |
| Internal report widget | Application dashboard | `/legacy/charts` on same origin | Is an iframe truly needed instead of a regular component? |
| Legacy rich-text editor | Editor page | Document created via `about:blank`/`srcdoc` or separate URL | How is the frame created? Is there an HTML request carrying XFO? |
| Legacy HTML page inside a new shell | Modern SPA UI | Same-origin or cross-origin legacy page | Do users interact with sensitive forms inside the legacy page? |
| Partner portal | `https://campus.partner.example` | Application's `/embed/lessons/**` | Who is allowed to embed, and are there intermediate ancestors? |
| Third-party video/map | Application page | Provider's website | Check the **parent page's** `frame-src` and embedding policies set by the provider. |
| Legacy silent login/SSO via iframe | Application page | Login/authorization endpoint | Do browsers/cookies/IdPs still allow this flow? Is a modern alternative available? |
| Developer console, e.g., H2 console | Tool page in dev environment | Another internally framed tool page | Is this a **dev-only** feature that must never be exposed publicly? |

Sometimes an editor's iframe uses an `about:blank` or `srcdoc` document with browser-specific origin and policy inheritance rules. In those cases, **you cannot conclude solely from the website's response carrying `X-Frame-Options: DENY`**: there may be no separate HTTP response for the frame document itself. Inspect **`iframe.src`, `srcdoc`, the `sandbox` attribute, Network requests, and the browser Console**.

## 3. Distinguishing Two Directions: "I Embed Others" vs. "Others Embed Me"

Two CSP directives often mentioned together do not substitute for one another:

| Mechanism | Whose response does it sit on? | Purpose |
| --- | --- | --- |
| `Content-Security-Policy: frame-src ...` | **Parent page** creating the iframe | Restricts which sources the parent page may load into an iframe. |
| `Content-Security-Policy: frame-ancestors ...` | **Child page** being embedded | Restricts which ancestor pages may embed the current document. |
| `X-Frame-Options: DENY` | **Child page** being embedded | Forbids displaying the document in a frame. |
| `X-Frame-Options: SAMEORIGIN` | **Child page** being embedded | Restricts embedding to a same-origin context in supporting browsers. |

Example where portal `https://campus.partner.example` embeds `https://learn.example.com/embed/lessons/42`:

**Portal response:**

```http
Content-Security-Policy: frame-src https://learn.example.com
```

**Lesson response:**

```http
Content-Security-Policy: frame-ancestors https://campus.partner.example
```

The portal cannot arbitrarily force the lesson document to ignore `frame-ancestors`; conversely, the lesson allowing the portal as an ancestor does not exempt the portal from its own `frame-src`.

**CORS does not solve this issue.** `Access-Control-Allow-Origin` governs JavaScript response access in CORS-governed cases, not frame rendering policies. A `SameSite` cookie is also not an allowlist of origins permitted to embed.

## 4. Inventory Process: Finding Real Needs Before Opening Exceptions

An inventory should rely on **runtime evidence** as well as product-team input. Not every created iframe is an HTML embed controlled by your Spring Security configuration.

### Step 1 — List Screens and User Flows

Prioritize high-impact flows: administration, login, legacy UIs, rich editors, dashboards, legacy popups, partner screens, and payment-related flows. For each flow, record **what the user does**, not just library names.

### Step 2 — Observe in Real Browsers

Open each screen in Chrome/Firefox/WebKit or supported browsers. In DevTools:

1. Use the **Elements** tab to locate `<iframe>`, `<frame>`, `<object>`, `<embed>`, and nodes injected after page load.
2. Record `src`, `srcdoc`, `sandbox`, `allow`, parent page origin, and nested frames. Do not assume every iframe has an HTTP URL `src`.
3. Open **Network**, select the actual document request inside the frame, and verify response status, post-redirect URL, and `X-Frame-Options`/`Content-Security-Policy` headers.
4. Open **Console** to spot CSP `frame-src`, `frame-ancestors`, or XFO violation messages. Note that a blank iframe can also stem from `404`, expired sessions, or JavaScript errors.
5. Check the screen when **unauthenticated**, **authenticated**, and under different authorized roles if the flow uses role-based access.

### Step 3 — Confirm Embedding Requirements with Feature Owners

Engineering should verify: is the feature still used, which partners depend on it, are sensitive actions performed inside the iframe, can a modern component replace it, and what is the timeline to retire legacy code? **Never open an iframe blindly simply because a rendering error appeared**.

### Step 4 — Build an Assessment Matrix

A useful inventory follows a template like this:

| Screen / URL | Actual parent page | Status | Risk | Recommendation |
| --- | --- | --- | --- | --- |
| `/account/security` | No requirement | Sensitive page | High if embedded | Keep `DENY` and `frame-ancestors 'none'`. |
| `/legacy/ui/chart` | `https://learn.example.com/dashboard` | Internal iframe still used | Medium, permission-dependent | Allow `SAMEORIGIN`/`'self'` on that URL only, with replacement timeline. |
| `/embed/lessons/42` | `https://campus.partner.example` | Approved integration | Depends on permissions and data | CSP `frame-ancestors` specifying partner origin on embed route. |
| Rich-text editor `srcdoc` | Editor page itself | No separate HTML request | XSS, sandbox, and origin | Inspect editor mechanics first; do not disable XFO site-wide. |
| External video from `video.example.net` | Lesson page | Third-party iframe | Provider constraints | Adjust lesson page's `frame-src` if appropriate. |

This is an **illustrative template**, not an automatically derived list from package names. Retain an exception only when there is an owner, an approved purpose, and regression tests.

## 5. Classifying Risk Before Deciding on Policy

Treat embedding as a **UI and security decision**, not merely a header incident.

### 5.1. Sensitivity of the Embedded Document

A read-only chart containing no sensitive data carries a different risk profile than a password-change or payment-approval screen. However, "read-only" still requires authentication if it contains personal data. Any page with state-changing buttons, forms, confirmations, or privileged navigation should **forbid embedding by default** unless the flow has been carefully analyzed.

### 5.2. Trust Level of the Parent Page

**Same origin does not mean every page is trustworthy.** If the same host serves user-uploaded HTML, ad widgets, or untrusted content, `SAMEORIGIN` can still create an attack surface within the same origin. Isolate untrusted content onto a separate origin, prevent XSS, and enforce resource permissions.

For external portals, the `frame-ancestors` list should include only **managed origins with explicit integration agreements**. Never use `frame-ancestors https:`, broad wildcards, or arbitrarily reflect request `Origin`/`Referer` headers to "auto-allow."

### 5.3. Nested iframe Chains

Example:

```text
https://external.example.net
  └── https://campus.partner.example
        └── https://learn.example.com/embed/lessons/42
```

CSP `frame-ancestors https://campus.partner.example` on the lesson **does not allow** the chain above, because ancestor `external.example.net` is not listed. Browsers enforcing CSP `frame-ancestors` validate **all ancestors**, not only the direct parent.

### 5.4. Dependencies on Cookies, SSO, and Sessions

An iframe permitted by CSP may still fail to authenticate due to `SameSite` cookies, third-party cookie restrictions, or identity-provider policies. **Do not weaken `SameSite` or disable CSRF system-wide** just to make an iframe appear. For legacy SSO flows using hidden iframes for session refresh, evaluate migrating to top-level auth flows or mechanisms currently supported by the identity provider.

### 5.5. Browser Compatibility

XFO `DENY` or `SAMEORIGIN` is widely used for blocking or allowing same-origin. For **cross-origin partners**, `X-Frame-Options: ALLOW-FROM` is a legacy value that is inconsistently supported and may be ignored. Use CSP `frame-ancestors` for modern browsers while documenting **support boundaries** for older browsers that do not understand CSP. Never treat testing on a single browser as a guarantee for all browsers.

## 6. Decision Tree: Keep the iframe, Narrow Permissions, or Remove It

```mermaid
flowchart TD
    A["Detected iframe or request<br/>for app to be embedded"] --> B{"Is it our own application's<br/>document being embedded?"}
    B -- "No, embedding third party" --> C["Check parent's CSP frame-src<br/>and provider's policy"]
    B -- "Yes" --> D{"Does business still need<br/>the document embedded?"}
    D -- "No" --> E["Remove iframe/legacy flow;<br/>keep DENY and ancestors none"]
    D -- "Yes" --> F{"Are all ancestors<br/>same-origin and trusted?"}
    F -- "Yes" --> G["Per-endpoint exception:<br/>SAMEORIGIN + ancestors self"]
    F -- "No" --> H{"Is external origin vetted<br/>with clear requirement?"}
    H -- "Yes" --> I["CSP frame-ancestors allowlist<br/>for that exact endpoint"]
    H -- "No" --> J["Do not open exception;<br/>propose alternative solution"]
    G --> K["Test access rights,<br/>browsers, proxies, and retirement plan"]
    I --> K
```

**Preferred strategy:** if a legacy feature can be replaced by direct layout/components without an iframe, consider removing the dependency. If an iframe remains a confirmed requirement, open an exception **only on the response that needs embedding**, never disabling headers site-wide.

| Option | Advantages | Considerations |
| --- | --- | --- |
| Remove iframe, use regular component/router | Reduces framing dependencies and certain UI risks | May require refactoring legacy architecture, CSS/JS isolation, and access control. |
| Keep same-origin iframe | Minimal changes, supports internal UI | Same-origin parent pages must be trusted; `SAMEORIGIN` excludes external portals. |
| CSP `frame-ancestors` for partners | Explicitly constrains allowed embedding origins | Depends on CSP-capable browsers, session cookies, and all ancestors; avoid conflicting XFO. |
| Create dedicated `/embed/**` pages | Cleanly separates embed UI from sensitive UI | Requires managing APIs, data, authorization, and maintaining two UIs. |
| Use scoped, expiring view-only embed tokens | Fits shared reports requiring no user actions | Requires binding tokens, TTL, data scope, preventing URL/referrer/cache leaks, and server validation. |

Embed tokens must never substitute for `frame-ancestors` or authorization. When tokens exist, design against copying/leakage and account for bearer credential properties. Do not place sensitive data in URLs without proper safeguards.

## 7. Avoiding Misconfiguration: XFO and CSP Apply Per Response

Suppose a legacy UI library is embedded inside an internal dashboard:

```html
<iframe
  src="/legacy/ui/chart"
  title="Legacy Chart"
  width="1000"
  height="600"></iframe>
```

If `/legacy/ui/chart`'s response returns:

```http
X-Frame-Options: DENY
```

the iframe is refused even though the parent page is same-origin. Changing only the **chart's response** to:

```http
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'self'
```

allows internal embedding subject to other security conditions.

However, for a lesson page containing a third-party video service iframe:

```html
<iframe
  src="https://video.example.net/player/abc"
  title="Lesson Video"></iframe>
```

**changing the lesson page's XFO will not fix a blocked video**. Inspect CSP `frame-src` on the lesson page and the anti-embedding headers/policy sent by `video.example.net`. A parent page's XFO controls whether **the parent page itself may be embedded**, not which iframe sources it may load.

### Watch Out for CSP in HTML vs. Headers

`frame-ancestors` **is not applied from `<meta http-equiv="Content-Security-Policy">`**; it must be sent in the `Content-Security-Policy` HTTP response header. `default-src 'none'` also **does not replace** `frame-ancestors 'none'`, because the latter has no fallback from `default-src`.

If a response carries both XFO and CSP `frame-ancestors`, modern browsers compliant with enforced CSP prioritize `frame-ancestors`; some legacy browsers may handle XFO differently. Emit **consistent** pairs: `DENY` with `'none'`, or `SAMEORIGIN` with `'self'`. For cross-origin partners, avoid emitting `DENY`/`SAMEORIGIN` XFO on endpoints allowed to be embedded cross-origin.

## 8. Route Design: Part Legacy Embeddable, Remainder Denied

Suppose the inventory concludes:

1. `/legacy/ui/**`: internal UI with **same-origin** iframes verified safe enough to keep temporarily.
2. `/embed/reports/**`: only `https://portal.partner.example` may embed reports; this is a page group **purpose-built for iframes**.
3. `/account/**`, `/admin/**`, `/payments/**`, and all other routes: **no embedding requirement**, continue denying.

Expected responses:

| URL | XFO | CSP `frame-ancestors` |
| --- | --- | --- |
| `/legacy/ui/chart` | `SAMEORIGIN` | `'self'` |
| `/legacy/ui/editor-frame` | `SAMEORIGIN`, if it is an HTTP document needing framing | `'self'` |
| `/embed/reports/summary` | No XFO emitted by this chain | `https://portal.partner.example` |
| `/account/change-password` | `DENY` | `'none'` |
| `/admin/users` | `DENY` | `'none'` |
| `/payments/confirm` | `DENY` | `'none'` |

If reports are also embedded by the application itself, `'self'` can be added to `frame-ancestors` **specifically on `/embed/reports/**`** after confirming that requirement.

## 9. Spring Security Servlet: Configuring Three Policy Groups

Spring Security Servlet uses `HttpSecurity` and `SecurityFilterChain`. With default security headers enabled, Spring Security typically sends `X-Frame-Options: DENY`. Below is a configuration with **explicit chain ordering**: internal same-origin, cross-origin portal, and everything else.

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
    SecurityFilterChain legacyUi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/legacy/ui/**")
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
    SecurityFilterChain partnerReports(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/embed/reports/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://portal.partner.example")))
            .build();
    }

    @Bean
    @Order(3)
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

Explanation:

- `securityMatcher` selects the **header-writing chain** for the URL group. `requestMatchers` inside `authorizeHttpRequests` only governs access permissions; by itself it does not configure per-endpoint CSP/XFO.
- `@Order(1)` and `@Order(2)` prioritize specific matchers; the final chain covers remaining requests.
- `.frameOptions(frame -> frame.sameOrigin())` is a scoped exception for same-origin legacy UI.
- `.frameOptions(frame -> frame.disable())` only **stops writing XFO** on the `/embed/reports/**` chain, because the CSP allowlist includes an external origin. It does **not** disable CSP or all headers.
- `.frameOptions(frame -> frame.deny())` keeps strict protection as the default.

**Scope note:** `/legacy/ui/**` and `/embed/reports/**` are example prefixes. If role-editing, data-deletion, or sensitive settings pages live beneath those prefixes, **move them out of the exception** or use narrower matchers. Read-only pages still require data-level authorization.

**Never fix iframe errors like this:**

```java
// Do not use site-wide just because one widget fails.
.headers(headers -> headers.disable())
```

This disables **all** security headers managed by Spring Security on the chain. To adjust XFO specifically, use `frameOptions(...)` on the **appropriate chain**.

## 10. Spring Security Reactive / WebFlux: Same Principles

Reactive applications use `ServerHttpSecurity`, `SecurityWebFilterChain`, and WebFlux matchers. The browser policy received **does not differ in meaning from Servlet**, even though the configuration APIs differ:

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
    SecurityWebFilterChain legacyUi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/legacy/ui/**"))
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
    @Order(2)
    SecurityWebFilterChain partnerReports(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/embed/reports/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors https://portal.partner.example")))
            .build();
    }

    @Bean
    @Order(3)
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

The snippets above focus **solely on embedding policy**. Real applications still need login, authentication, authorization, and CSRF policies compatible with action flows. If a library issues a POST from an iframe, never assume `SAMEORIGIN` handles CSRF or grants POST authorization automatically.

### Be Careful When a General CSP Already Exists

In practice, applications also configure CSP directives such as `script-src`, `style-src`, `connect-src`, `img-src`, and `form-action`. The `policyDirectives("frame-ancestors ...")` examples **illustrate only the anti-embedding portion**; in production, **merge** this directive into a complete CSP compatible with your application so you do not accidentally drop other protective directives.

Moreover, multiple concurrent enforced CSP headers can tighten constraints. If the app permits the portal while a proxy adds `Content-Security-Policy: frame-ancestors 'none'`, the browser **still refuses embedding**. Never try to fix it by adding yet more CSP headers.

## 11. Legacy Scenarios Requiring Explicit Decisions

### 11.1. Rich-Text Editors Using iframes

Some older editors use an iframe document for the editing surface; others use `contenteditable` or shadow DOM. Before configuring `SAMEORIGIN`, determine precisely **which HTTP `src` the iframe uses, or whether it uses `srcdoc`/`about:blank`**. If the frame is created internally without fetching an HTML response from the server, site-wide XFO might **not be the cause** of the issue. Check CSP `frame-src`, `sandbox`, document origin, editor scripts, and JavaScript errors.

If the editor surface loads an iframe at `/legacy/ui/editor-frame`, consider keeping `SAMEORIGIN`/`'self'` **only on that document**. Once upgraded to a new editor without iframes, retire the exception after testing.

### 11.2. Database Consoles or Developer Tools

Some internal tool UIs use frames for layout splitting. In dev environments, `SAMEORIGIN` may be needed on specific routes; this is **never a reason to open embedding in production**. Ensure tools are not publicly exposed, enforce proper authorization, enable them only in explicitly permitted profiles/environments, and consider network restrictions.

Specifically, never disable CSRF application-wide just because a developer tool requires custom configuration. Any CSRF exception (if approved) must be scoped by route/environment and evaluated independently of iframe policies.

### 11.3. Legacy Pages Using an iframe Shell for Cookies/Sessions

An older application may attempt login or token refresh inside a hidden iframe. When embedded in a cross-site portal, third-party cookies may be omitted or blocked by browsers even though CSP `frame-ancestors` permits it. Re-examine the **login flow** before relaxing anti-embedding policies. Top-level redirects, modern auth flows, and identity provider mechanisms are usually far better suited than relying long-term on a hidden iframe.

### 11.4. Multi-Tenant Reporting Portals

If each tenant has its own portal, a shared list `frame-ancestors https://tenant-a.example https://tenant-b.example` can grant **broader ancestor rights than intended** per report. When tenant isolation is required, responses should use an allowlist bound to the tenant verified on the **server**, never taking arbitrary URLs from query parameters or untrusted request headers.

Caching is part of the control too: personalized CSPs and sensitive HTML must not be cached and shared across tenants by a CDN. Consider explicit cache keys or `Cache-Control: private, no-store` for sensitive resources.

### 11.5. Widget Content Shared with Untrusted Domains

When multiple systems need to display the same data, an authorized API or dedicated component may be better than exposing a sensitive UI across origins. Cross-origin APIs have their own **CORS** design considerations; moving from an iframe to an API does not remove the need for authorization, CSRF protection, or data-scope limits.

## 12. Minimum Test Suite: Proving Legacy Works Without Overexposing

A Spring Security upgrade should include both **positive tests** (legitimate iframe flows still work) and **negative tests** (untrusted sites cannot embed other URLs).

| Parent page | Child page | Expected result |
| --- | --- | --- |
| `https://learn.example.com/dashboard` | `/legacy/ui/chart` (same origin) | Renders if authentication and parent CSP permit. |
| `https://untrusted.example.net` | `https://learn.example.com/legacy/ui/chart` | Refused by XFO/CSP due to cross-origin. |
| `https://portal.partner.example` | `https://learn.example.com/embed/reports/summary` | Renders per allowlist. |
| `https://untrusted.example.net` | `https://learn.example.com/embed/reports/summary` | Refused because not listed in CSP. |
| `https://portal.partner.example` | `https://learn.example.com/account/security` | Refused, even though portal is a valid partner for reports. |
| `https://learn.example.com/dashboard` | `https://learn.example.com/account/security` | Refused despite same origin. |
| Unlisted top-level page → partner portal → report | `/embed/reports/summary` | Refused unless the outer ancestor is permitted. |

**When a legacy page no longer exists:** before concluding an iframe was blocked by CSP, check the HTTP status and actual HTML returned. A `404` also produces a blank iframe and can create false-positive negative tests.

### 12.1. Testing Servlet with MockMvc

Assume demo controllers `/legacy/ui/chart`, `/embed/reports/summary`, and `/account/security` returning `200 OK` for an authorized `viewer` user. With `spring-security-test`, you can write:

```java
mockMvc.perform(get("/legacy/ui/chart").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "SAMEORIGIN"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'self'"));

mockMvc.perform(get("/embed/reports/summary").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors https://portal.partner.example"));

mockMvc.perform(get("/account/security").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));
```

These are **illustrative test bodies**: add `MockMvc`, controllers, and static imports `get`, `user`, `status`, and `header`. If production responses include additional CSP directives, assert the expected `frame-ancestors` directive without forcing the entire header to match a single string.

### 12.2. Testing Reactive with WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/legacy/ui/chart")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "SAMEORIGIN")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'self'");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/embed/reports/summary")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors https://portal.partner.example");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/account/security")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");
```

`mockUser` is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. These tests verify the chains' **HTTP response headers**, and **cannot simulate browser iframe handling by themselves**.

### 12.3. Browser Testing Across Same and Cross Origins

Use three test parent pages:

- Internal page on `http://localhost:8080` embedding `/legacy/ui/chart`: must be allowed in the lab when configured with `SAMEORIGIN`.
- External portal on `http://localhost:9090` embedding `http://localhost:8080/embed/reports/summary`: must be allowed when the **lab config** replaces the partner CSP origin with `http://localhost:9090`.
- Untrusted page on `http://localhost:9091` trying to embed both documents: must be refused.

To test nested iframes, have 9091 embed a 9090 page, and 9090 embed the 8080 report. If the report's CSP permits only `9090`, ancestor 9091 will cause the report iframe to be rejected.

In DevTools:

1. Identify which **parent page** created the iframe, and whether its source is `about:blank`/`srcdoc` or an HTTP URL.
2. Check response headers on the **actual loaded child page**, not only on the parent page.
3. Check the parent page's `frame-src` when the request is blocked, and the child page's `frame-ancestors` when embedding is refused.
4. Distinguish embeds refused by CSP/XFO from errors caused by authentication, cookies, separate CORS requests, redirects, mixed content, or JavaScript.
5. Repeat behind reverse proxies/CDNs and across the actual browsers supported by the product.

`curl -i` can inspect headers, but **cannot reproduce ancestor checks** or browser rendering. An HTTP `200 OK` also **does not prove** the page rendered inside an iframe. Always include browser testing with at least one **allowed** case and one **blocked** case.

## 13. Diagnosing Common Post-Upgrade Spring Security Issues

### "The legacy editor is blank after enabling X-Frame-Options: DENY"

First confirm which HTTP URL the editor's iframe targets. If it uses `about:blank` or `srcdoc`, inspect `sandbox`, scripts, and CSP; do not assume XFO caused the failure. If the editor loads a same-origin HTML route, test configuring `SAMEORIGIN`/`frame-ancestors 'self'` only on that route and retest.

### "Added SAMEORIGIN, yet the external portal is still blocked"

`SAMEORIGIN` **does not allow cross-origin embedding**. To let an external portal embed an endpoint, use CSP `frame-ancestors` with the partner origin and omit conflicting XFO on that response. Check exact scheme, host, port, and all ancestors; related domains do not mean same origin.

### "H2 console or internal tool still does not work"

Check whether the feature is running in an **allowed development environment**, which request fails, XFO/CSP on the target response, cookies, and tool-specific rules. If an exception is needed, open only the exact route and dev profile rather than relaxing `frameOptions` globally or disabling CSRF system-wide.

### "Page loads in an iframe, yet always redirects to login"

Requests to the exception route may redirect to `/login`. Login pages typically send `DENY` and `frame-ancestors 'none'`, leaving the iframe blank. Inspect the final URL, session cookies, `SameSite`, and third-party cookie restrictions. Consider a proper top-level/SSO login flow instead of opening all login pages to embedding.

### "Works on localhost, fails behind CDN"

Check whether the CDN/proxy injects `X-Frame-Options: DENY` or another CSP `frame-ancestors 'none'`. Multiple enforced CSPs are **enforced concurrently**, never merged as a union of allowed sources. Also inspect redirects, caching, HTTPS protocol, and the exact hostname users visit.

### "Fixed CSP for a widget, and suddenly other pages became embeddable"

Likely the exception widened in the chain matcher—for example using `/legacy/**` instead of `/legacy/ui/chart` or missing a protective default chain. Check routes **outside the intended scope**, including account, admin, and payment pages. Avoid `frame-ancestors https:` or opening all untrusted subdomains.

### "App embeds a provider's video, yet loosening XFO did not solve it"

Because the video is an **externally served child page**, the parent page's XFO does not govern whether the provider allows embedding. Inspect the parent page's CSP `frame-src` and the video document's headers/policy, along with licensing/account conditions and related SDKs.

## 14. Rollout and Legacy iframe Retirement Roadmap

A practical approach works in phases:

1. **Baseline:** document current legacy flows, actual iframe URLs, parent origins, target browsers, and pre-change Console/Network errors.
2. **Classify:** mark pages needing no iframes, internal same-origin embeds, cross-origin partner embeds, and library-created frames without a separate HTTP document.
3. **Open minimally:** keep `DENY`/`'none'` as default; add narrow-matcher chains for approved cases; avoid broad wildcards.
4. **Add regression coverage:** header and browser tests for both valid and invalid cases, redirects, nested iframes, and URLs near matcher boundaries.
5. **Roll out gradually:** test on staging behind proxies, monitor iframe/CSP errors and user feedback, and keep a rollback plan scoped per endpoint if disruptions occur.
6. **Retire incrementally:** as editors/consoles/charts move to modern components or legacy features are retired, revoke the exception chain and verify pages return to `DENY`/`'none'`.

Metrics worth tracking include the number of endpoints requiring exceptions, number of allowed partners/origins, embedding error rates by browser, expected blocks observed, and percentage of legacy features replaced. **Reducing exceptions over time** is generally a sign the system is shrinking its clickjacking surface, though it must still be measured alongside product usage needs.

### Example Acceptance Criteria When Fixing a Legacy UI Library

| Criterion | Passed when |
| --- | --- |
| Feature still works | Widget/editor renders and operates correctly in permitted flows. |
| No unintended pages opened | Account/admin/payment pages continue returning `DENY`/`'none'`. |
| No CSP direction confusion | Parent page has appropriate `frame-src` if needed; child page has matching `frame-ancestors`. |
| No global exceptions | Only routes with real requirements receive `SAMEORIGIN` or a CSP allowlist. |
| Auth/CSRF not weakened | User permissions and CSRF tokens remain enforced for corresponding actions. |
| Browser support grounded | Flow tested on browser versions within supported scope. |
| Correct behind proxies | Final headers reaching the browser match the design. |
| Maintenance plan exists | Exception has an owner, rationale, tests, and removal condition. |

## 15. Practical Exercises and Self-Assessment Questions

**Scenario A — Legacy editor.** A WYSIWYG editor renders blank after enabling security headers. DevTools shows the editor creates `<iframe srcdoc="...">` with no separate request to `/editor-frame`. Should you immediately disable `X-Frame-Options` application-wide? What will you inspect first?

**Scenario B — Internal dashboard.** `https://learn.example.com/dashboard` embeds `https://learn.example.com/legacy/ui/chart`. The chart receives `X-Frame-Options: DENY`. Propose an appropriate CSP/XFO pair and where to apply it. Why should `SAMEORIGIN` not be used on `/account/security`?

**Scenario C — Partner portal.** `https://campus.partner.example` embeds `https://learn.example.com/embed/reports/summary`, yet the response has `DENY`. Identify the chain to change, the required CSP, how to protect remaining routes, and the limitation of this approach on browsers without CSP support.

**Scenario D — External video.** A lesson page fails to display a video from `https://video.example.net`; the development team wants to change the lesson page's XFO to `SAMEORIGIN`. Why will that change not directly fix the issue? Which responses and directives should be inspected?

**Scenario E — Retiring an exception.** The project team replaced the legacy editor with a non-iframe component. Describe the conditions for removing `SAMEORIGIN` from the editor route and which tests should be updated to prove the system is safer without losing functionality.

**Hints:** A — `srcdoc` iframes do not fetch HTML via a separate HTTP request; inspect sandbox, origin, CSP, scripts, and runtime errors rather than opening XFO site-wide. B — `SAMEORIGIN`/`frame-ancestors 'self'` only on the chart response; keep `DENY`/`'none'` for account. C — the `/embed/reports/**` chain emits no XFO and uses `frame-ancestors https://campus.partner.example`, keeping deny-by-default on remaining routes while noting CSP browser support. D — inspect `frame-src` on the lesson page, provider policies, and the video iframe request/response. E — test the new feature and primary flows, return unused routes to deny-by-default, and run both positive and negative tests.

## 16. Summary

**Evaluating iframe requirements of UI libraries or legacy applications is a critical step before relaxing clickjacking defenses.** What you need to determine is not "which iframe is broken," but **who embeds whom, which sources are trusted, which endpoints truly need embedding, and which access controls must stay protected**.

With Spring Security **Servlet** and **Reactive/WebFlux**, the sustainable approach is **defaulting to `X-Frame-Options: DENY` plus CSP `frame-ancestors 'none'`**, creating exceptions only with **`SAMEORIGIN`/`'self'`** for internal documents requiring iframes, or a **CSP allowlist** for endpoints embedded by cross-origin portals. Do not use legacy `ALLOW-FROM` or disable security headers globally; keep authentication, authorization, CSRF, and sessions independent of embedding permissions. Every exception must be verified in real browsers, monitored behind proxies, and given a retirement path once legacy features are replaced.
