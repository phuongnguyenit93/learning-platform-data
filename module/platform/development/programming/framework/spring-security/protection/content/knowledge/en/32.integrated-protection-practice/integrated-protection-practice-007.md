# Allowing a Single Screen to Be Embedded Within a Defined Scope

## Practice Objectives

A Spring Security application normally emits HTTP security headers to prevent other sites from embedding its pages inside an `<iframe>`. This is an important defense against **clickjacking**: an attacker places the real UI inside a transparent frame or overlays fake UI controls, tricking users into taking actions they did not intend.

In some business scenarios, an organization genuinely **needs to allow embedding one specific screen**, such as embedding a read-only reporting overview dashboard into an internal portal. This practice walks through opening a tightly scoped, testable exception while keeping all other HTTP defenses intact.

Scenario used throughout:

- The application serves the screen at `https://reports.example.com/embed/overview`.
- The portal permitted to embed it is `https://portal.example.com`; `reports.example.com` itself is also permitted to embed its own page for same-origin testing.
- Other paths, such as `/account`, `/admin`, `/reports/export`, and `/settings`, **must not be embeddable**.
- Viewers must still be **authenticated and authorized** to read data; allowing the portal to create an iframe does not grant data permissions.
- The system uses Spring Boot 3.x and Spring Security 6.x on **Servlet/MVC**. The end of the lesson covers applying this to **WebFlux/Reactive**.

After this lesson, learners will be able to:

1. Distinguish `Content-Security-Policy: frame-ancestors`, `X-Frame-Options`, and `frame-src`.
2. Configure a single embedding exception scoped by route and origin in Spring Security.
3. Verify independently that other pages still block iframes and that login sessions/CSRF are not weakened.
4. Test browsers, multi-chain setups, reverse proxies, and `postMessage` communication when required by the feature.
5. Identify the security limits of origin allowlists and ways to reduce clickjacking risk.

## 1. Define the Boundaries Before Opening an Exception

"Allowing a screen to be embedded" consists of **two separate decisions**:

| Decision | Question | Primary Mechanism |
| --- | --- | --- |
| Permission to **place the page in an iframe** | Which sites may appear at any ancestor level above the screen? | Response header `Content-Security-Policy: frame-ancestors ...` |
| Permission to **view or act on data** | Does the current viewer have access to the specific report/workspace? | Authentication, authorization, and service/DB permission checks |

The browser decides whether to render the iframe; the server still checks the viewer when handling the request. A non-browser client can send a direct request to the embed URL regardless of `frame-ancestors`. Therefore, **anti-framing headers do not replace authentication or authorization**.

```mermaid
flowchart TD
    A[Page portal.example.com] --> B[iframe sends GET reports.example.com/embed/overview]
    B --> C{Spring Security and viewer permissions}
    C -- Insufficient permissions --> D[Server rejects or requires login]
    C -- Authorized --> E[Server returns HTML with CSP frame-ancestors]
    E --> F{Browser checks every ancestor}
    F -- Ancestor outside allowlist --> G[Block iframe rendering]
    F -- All ancestors valid --> H[Render report screen]
    H --> I[API requests still check CSRF and data permissions]
```

The request itself still reaches the server, and Spring Security still returns content or an error. When a browser blocks rendering, that does not mean the request was never sent. Always inspect both the **HTTP response** and the browser's **rendering behavior** during testing.

### 1.1 Distinguishing Commonly Confused Headers

| Header/Directive | Purpose | Controls Who May Embed This Screen? |
| --- | --- | --- |
| `Content-Security-Policy: frame-ancestors 'none'` | Forbids any ancestor from framing the page | **Yes**, blocks embedding |
| `Content-Security-Policy: frame-ancestors 'self'` | Allows only same-origin ancestors | **Yes**, but blocks a cross-origin portal |
| `Content-Security-Policy: frame-ancestors 'self' https://portal.example.com` | Allows same origin and the exact portal origin | **Yes**, matches practice goal |
| `X-Frame-Options: DENY` | Blocks framing via legacy header | **Yes**, but conflicts with the exception if still sent |
| `X-Frame-Options: SAMEORIGIN` | Allows same-origin framing only | **Yes**, cannot express a cross-origin portal allowlist |
| `CSP: frame-src ...` | Specifies which iframe sources **the current page may load inside itself** | **No**, controls the opposite direction |
| `CSP: default-src ...` | Fallback for certain resources loaded by the page | **No**, does not replace `frame-ancestors` |
| `Access-Control-Allow-Origin` | Governs whether another origin's JavaScript may read CORS responses | **No**, iframe page loading does not rely on CORS for embedding |

`frame-ancestors` must be sent in an **enforced HTTP response header**; never put it in `<meta http-equiv="Content-Security-Policy">` expecting browsers to honor it. `Content-Security-Policy-Report-Only` helps observe some CSP rules, but must not be used to enforce frame allow/block decisions.

In `frame-ancestors`, allowlisted origins should specify **scheme, host, and port if non-default**. The `/embed/overview` path does not belong in the embedding origin syntax. Restricting **which page** may be embedded is enforced by **which route returns the response header**, while restricting **who may embed it** is enforced by the `frame-ancestors` source list.

A response for the target route:

```http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

A response for another page:

```http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

The two responses differ because policies are scoped per route. **Do not emit `X-Frame-Options: DENY` on the embedded page**: although modern browsers prioritize `frame-ancestors` when CSP is enforced, emitting conflicting headers can yield inconsistent results between older and newer browsers.

### 1.2 Why Not Use `ALLOW-FROM` or an Overly Broad Allowlist?

`X-Frame-Options: ALLOW-FROM https://portal.example.com` is an obsolete syntax with poor browser support and must not be relied upon in modern browsers. Use `frame-ancestors` for per-origin allowlists.

Avoid configurations like:

```http
# Wrong target: allows every website to embed the page in an iframe.
Content-Security-Policy: frame-ancestors *

# Wrong target: allows every subdomain without trust evaluation.
Content-Security-Policy: frame-ancestors https://*.example.com
```

Subdomain wildcards can include staging environments, unprotected admin tools, or subdomains vulnerable to takeover. Restrict the example strictly to `'self'` and `https://portal.example.com`. Any new origin requires scope review and re-testing.

## 2. Design the Exception Per Screen, Not System-Wide

Define the verifiable policy:

| Returned Path | Method | Allowed Embedding Origins | X-Frame-Options | Authentication/Authorization |
| --- | --- | --- | --- | --- |
| `/embed/overview` | `GET` | `'self'` and `https://portal.example.com` | Do not send `DENY`/`SAMEORIGIN` | Required, plus report view permission check |
| `/embed/overview` | `POST` | No exception granted | `DENY` | Normal CSRF and authorization |
| `/account` | `GET` | None | `DENY` | Required |
| `/settings`, `/admin` | All methods | None | `DENY` | Required, plus admin role where needed |
| `/reports/export` | All methods | None | `DENY` | Required, document permission check |
| Undeclared URLs | All methods | None | `DENY` | Strict default rules |

Start with a **read-only page**. If a screen contains confirmation buttons, deletions, fund transfers, permission changes, or data exports, carefully design clickjacking defenses and action confirmations; never assume an origin allowlist eliminates UI overlay risks.

Use a dedicated route like `/embed/overview` rather than loosening `/reports/**`. A dedicated path simplifies per-route policies, limits exposed features, and allows fast revocation during incidents.

### 2.1 Spring Security Servlet Configuration Code

Example using two ordered `SecurityFilterChain` beans. The first chain matches only **GET on the embeddable route**. The second chain keeps default frame-blocking on all other requests.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class FrameEmbeddingSecurityConfig {

    // Only GET /embed/overview receives the relaxed iframe policy.
    @Bean
    @Order(1)
    SecurityFilterChain embeddedOverviewChain(HttpSecurity http)
            throws Exception {

        http
            .securityMatcher(new AntPathRequestMatcher(
                "/embed/overview", "GET"))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                // Disable X-Frame-Options only inside this chain.
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.example.com")))
            .formLogin(withDefaults());

        // CSRF, HSTS, and other headers still follow proper configuration.
        return http.build();
    }

    // All remaining URLs go through the frame-blocking chain.
    @Bean
    @Order(2)
    SecurityFilterChain defaultApplicationChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                // Application public routes and specific permissions can be added here.
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .formLogin(withDefaults());

        return http.build();
    }
}
```

**How to read this configuration:**

1. `@Order(1)` paired with `securityMatcher` determines **which chain protects the request**. Only GET requests to exact `/embed/overview` receive the embedding exception.
2. `frameOptions(frame -> frame.disable())` disables `X-Frame-Options` specifically in the embedded-screen chain. Never place this on the global chain.
3. `frame-ancestors` on the embedded screen permits only the declared origins. Including `'self'` is intentional for this exercise; remove it after testing if same-origin embedding is not needed.
4. The default chain writes `X-Frame-Options: DENY` and `frame-ancestors 'none'`, blocking framing on all other pages. This is strict; if legacy screens depend on same-origin iframes, inventory and decide explicitly before enforcing.
5. `authenticated()` verifies the viewer's identity, **not object-level read permissions**. This snippet covers the HTTP/frame portion of the exercise; a production app must integrate permissions, login, sessions, and handlers matching its architecture.

`AntPathRequestMatcher` exists in Spring Security 6.x; newer releases deprecate it in favor of `PathPattern`-based matchers. When upgrading, adopt the version-supported matcher while keeping the exact **GET + exact path** constraint. Never use `securityMatcher("/embed/**")` if the exception covers only a single screen.

In apps that already define multiple `SecurityFilterChain` beans, do not copy these two beans mechanically and overwrite existing rules. Place the exception at the right order while retaining auth and authorization for that chain. If the route uses OAuth2/OIDC instead of `formLogin`, adapt only the authentication mechanism to fit the app.

If your app already defines other CSP directives (`script-src`, `style-src`, `object-src`, `base-uri`), **merge them into the policy** of both chains so you do not accidentally overwrite them with a CSP containing only `frame-ancestors`. Do not emit two conflicting CSP headers from Spring Security and a reverse proxy without testing live behavior.

### 2.2 A Minimal Controller for Testing

The application must actually serve an HTML response on the target route. Example controller returning a simple read-only view for testing:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class EmbeddedOverviewController {

    @GetMapping(
        value = "/embed/overview",
        produces = MediaType.TEXT_HTML_VALUE)
    String overview() {
        return """
            <!doctype html>
            <html lang="en">
              <head><meta charset="utf-8"><title>Sample Report</title></head>
              <body>
                <main data-testid="overview">Read-only overview dashboard</main>
              </body>
            </html>
            """;
    }
}
```

In production, the controller checks permissions against the principal and report ID, then renders a template with proper output encoding. If the user can choose `reportId`, verify they have permission to view **that specific report**, not merely that they are logged in.

`frame-ancestors` applies to **the HTML response**, including error responses; tests should inspect the actual 200 success response because a redirect to a login page may carry different headers.

## 3. Secure Connections and Sessions Inside Iframes

### 3.1 HTTPS and Same-Site vs. Cross-Site Cookies

In our scenario with `reports.example.com` and `portal.example.com`, the origins differ yet are normally **same-site** because they share HTTPS and the registrable domain `example.com`. If sessions are configured properly, `SameSite=Lax` cookies may be sent on same-site requests even inside a cross-origin iframe. Still, test specific browser and cookie behaviors rather than assuming from hostnames alone.

When a real partner portal sits at `https://portal.partner.example` (different site), an iframe loading `https://reports.example.com` becomes a **cross-site context**. `SameSite=Lax` or `Strict` cookies will normally not be sent in cross-site iframe requests; `SameSite=None; Secure` is required for some cross-site cookie flows, yet browsers may still **block third-party cookies**. No CSP header can force a browser to send those cookies.

Options to consider:

- Keep embedding between two trusted subdomains of the same site when architecture permits.
- Authenticate via top-level navigation and re-test cookie behavior inside the iframe; never assume sessions survive all privacy modes.
- If designing cross-site partner embedding, build a dedicated scoped, time-limited authorization mechanism reviewed for security. Never pass long-lived tokens in query strings and never treat iframe origin as "proof" of user identity.
- If a browser/device blocks session cookies in iframes, offer an "open in new tab" fallback instead of asking users to disable privacy protections.

`SameSite` protects cookies in certain contexts; it does not replace CSRF tokens. Any logged-in session must still protect all `POST`/`PUT`/`PATCH`/`DELETE` operations per authentication model. **Never call `csrf.disable()` just to make an iframe work.**

### 3.2 CSP and Transport Do Not Equal Data Access

CSP `frame-ancestors` validates **the frame's ancestors**. If the embedded page itself must forbid unknown child iframes, add `frame-src` to the **embedded page**. On the portal side, the portal may also enforce its own `frame-src` or `child-src`; for embedding to work, **both the portal's policy and the reports app's policy must permit it**.

Redirects to an IdP, login page, or other resource may return `X-Frame-Options: DENY` or strict CSP. That is often correct security behavior. Never weaken the IdP's framing policy just to "log in inside the iframe"; perform login via top-level navigation.

With HTTPS, check TLS, certificates, and HSTS on both the portal and reports app. An HTTPS portal embedding an HTTP iframe will be blocked by browsers as mixed active content; never "fix" that by loosening CSP or CORS.

## 4. Reducing Clickjacking Risk Even for Allowed Origins

Allowlisting a portal is a bounded trust decision: if the portal suffers XSS, an admin account compromise, or unreviewed HTML/JS customization, an attacker can manipulate the UI framing the iframe.

Therefore:

1. Keep iframe content **read-only**; omit delete, permission-change, payment, or sensitive decision buttons from the embedded view.
2. If state-changing actions exist, preserve CSRF, server-side authorization, and clear contextual confirmation. **A frame allowlist alone does not protect dangerous actions.**
3. Fetch only minimal report data; never expose admin APIs or routes under the embedding policy.
4. Never use `Referer` or `Origin` on GET requests as the **sole mechanism** deciding who may read data. Some clients omit them, and non-browser clients can spoof them.
5. Never enable `'unsafe-inline'`, `'unsafe-eval'`, or wildcards in `script-src` just because a frame failed to load; inspect the exact CSP violation and fix only the required resource.
6. If reports hold sensitive data, set `Cache-Control` per policy and avoid logging report bodies. Rendering an iframe does not remove the risk of screenshots in a legitimate user's browser.
7. Assign an owner to the portal allowlist, define an origin revocation process, and run regression tests on every environment/hostname change.

Adding the `sandbox` attribute on the parent page's `<iframe>` further restricts scripts, form submissions, pop-ups, and top-level navigation. This is a helpful defense layer depending on exact `allow-*` flags. Never combine `allow-scripts` and `allow-same-origin` without analyzing the impact, especially when embedded content shares the same origin and can remove its own sandbox.

Example on the **portal page**:

```html
<iframe
  title="Report Overview"
  src="https://reports.example.com/embed/overview"
  loading="lazy"
  referrerpolicy="strict-origin-when-cross-origin"
  sandbox="allow-scripts allow-forms">
</iframe>
```

This is an initial illustration, not a mandatory `sandbox` policy for every app. If the embedded screen needs to read same-origin cookies/DOM or use APIs restricted by sandboxing, evaluate the right flags and test thoroughly—or choose another embedding pattern. A parent page cannot use `sandbox` to replace `frame-ancestors` on the child response.

## 5. Parent–Iframe Communication via `postMessage`

Two different origins cannot directly inspect each other's DOM due to the **same-origin policy**. If the portal needs to send filter selections or receive a "loaded" status, use `window.postMessage`, strictly validating **origin, source, and payload schema**.

Example **JavaScript inside the iframe**:

```javascript
const allowedParentOrigin = "https://portal.example.com";

// Report only non-sensitive state to the exact origin.
window.parent.postMessage(
  { type: "report:ready", version: 1 },
  allowedParentOrigin
);

window.addEventListener("message", (event) => {
  if (event.origin !== allowedParentOrigin) return;
  if (event.source !== window.parent) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "report:set-period") return;

  // Accept only allowlisted values and verify permissions on the server.
  const allowed = new Set(["day", "week", "month"]);
  if (!allowed.has(data.period)) return;

  renderPeriod(data.period);
});
```

`renderPeriod` is an application-defined function; if it calls a backend API, that API must verify session/tokens and data permissions just like any normal request.

**Never use `postMessage(..., "*")` when transmitting sensitive data.** Never treat receiving a message from `portal.example.com` as proof a user may load arbitrary reports. With multiple partner origins, check against an explicit allowlist bound to the right account/integration rather than easily spoofed string suffix checks.

On the portal side, when messaging the iframe, specify `https://reports.example.com` as `targetOrigin`. Avoid placing sensitive data directly inside messages; prefer authenticated, authorized API calls.

## 6. Testing Spring Security with MockMvc

`MockMvc` verifies that **the right chain** emits **the right headers** per route. However, it does not fully simulate browser iframe blocking, cookie policies, or headers injected by reverse proxies.

The example below assumes the `/embed/overview` controller from Section 2 and the security config are loaded in the application context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FramePolicyIT {

    @Autowired MockMvc mvc;

    @Test
    void onlyOverviewGetCanBeEmbeddedByPortal() throws Exception {
        mvc.perform(get("/embed/overview").secure(true).with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString(
                    "frame-ancestors 'self' https://portal.example.com")))
            .andExpect(header().doesNotExist("X-Frame-Options"));
    }

    @Test
    void otherPagesRemainUnframeable() throws Exception {
        mvc.perform(get("/account").secure(true).with(user("alice")))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy", "frame-ancestors 'none'"));
    }

    @Test
    void postingToEmbedRouteDoesNotGetException() throws Exception {
        mvc.perform(post("/embed/overview").secure(true).with(user("alice")))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy", "frame-ancestors 'none'"));
    }
}
```

The `post` test verifies headers from the default chain; with CSRF enabled, the request also returns `403` for missing a token, which is expected. Note that checking headers on `/account` can run even if no handler exists and returns `404`; in real projects, pick an existing protected route and assert the expected status too.

In multi-chain setups, also test paths with query parameters, case variations, trailing slashes, route versions, `GET /embed/overview/`, and lookalike paths. The goal is ensuring no overly broad matcher leaks the exception to unintended pages. If the app has a baseline CSP, verify **all required directives** remain present alongside `frame-ancestors`.

## 7. Testing Against Real Browsers and Proxies

### 7.1 Why Inspecting Headers Alone Is Not Enough

A browser can block an iframe for several distinct reasons:

- `frame-ancestors` on the reports app does not allow the portal.
- A reverse proxy still injects `X-Frame-Options: DENY` onto the embedded route's response.
- The portal sends a CSP `frame-src` blocking the reports app.
- The response actually redirects to a login page or IdP with anti-framing headers.
- Session cookies are withheld by the browser during cross-site embedding.
- The iframe is blocked by `sandbox`, Mixed Content, or certificate errors.

Distinguish frame-policy blocks from authentication, connectivity, and JavaScript failures so you never "fix" it by disabling all headers.

### 7.2 Inspecting Live Responses

After signing in with a test account and calling the GET route, inspect DevTools Network or check staging responses:

```bash
# Use GET instead of HEAD because the example securityMatcher matches only GET.
# Run from an environment with a valid session, avoiding putting cookies into terminal history/logs.
curl -sS -D - -o /dev/null https://reports.example.com/embed/overview

# Regular pages must keep frame-blocking policies.
curl -sS -D - -o /dev/null https://reports.example.com/account
```

If unauthenticated, the first command may return `302` or `401/403` per configuration. Headers observed on an auth-failure response **do not prove** the policy on the `200` response of the embedded view. Verify the success response in a logged-in browser or controlled fixture. Never paste real session cookies into shared commands or HTTP logs.

Check headers both from the application and after passing through ingress/CDN. If a proxy adds `X-Frame-Options: DENY` globally, the Spring Security exception will still be overridden. Relaxed headers must align consistently across tiers for the exact route only.

### 7.3 Iframe Test Matrix

| ID | Context and Action | Expected Result |
| --- | --- | --- |
| F01 | Portal `https://portal.example.com` embeds `GET /embed/overview` for authorized user | Screen renders with no `frame-ancestors` error |
| F02 | `https://reports.example.com` embeds the screen itself | Renders because `'self'` is allowed |
| F03 | `https://untrusted.example.net` embeds the screen | Browser blocks rendering per CSP |
| F04 | Valid portal embeds `/account` | Browser blocks rendering |
| F05 | Valid portal embeds `/admin` | Browser blocks rendering, even for admin users |
| F06 | Valid portal embeds `/reports/export` | Browser blocks rendering |
| F07 | Portal page itself is embedded inside an unapproved origin, with reports iframe nested inside | Browser blocks because **every ancestor** must satisfy `frame-ancestors` |
| F08 | Portal loads report while user is logged out | No data leaked; displays auth prompt or top-level open link |
| F09 | User is logged in but lacks report permissions | Server denies data despite valid portal origin |
| F10 | Send `POST /embed/overview` or a lookalike route | Does not receive the exact GET header exception |
| F11 | Reverse proxy/CDN injects `X-Frame-Options` | Caught and fixed with scoped proxy exception; final response has no conflicting headers |
| F12 | Portal CSP `frame-src` blocks reports app | Identified as parent policy and updated with minimal allowlist |
| F13 | Supported Chrome/Edge, Firefox, and Safari versions | Consistent allow/deny behavior; check cookie nuances separately |
| F14 | Iframe receives `postMessage` from untrusted origin or malformed schema | Handler ignores message; no data change or sensitive API call |
| F15 | Attempt state mutation with missing/bad CSRF and unauthorized user | Server rejects with zero side effects |
| F16 | Alter portal host/port/scheme, e.g. `http://portal.example.com` | Not treated as the allowlisted `https://portal.example.com` origin |

**Nested iframe testing is critical.** `frame-ancestors` inspects the entire ancestor chain, not just the immediate parent. A valid portal page framed inside an untrusted site must not act as a "bridge" letting that site embed the reports app.

### 7.4 Playwright Example in Staging

Assumes two test pages exist:

- `https://portal.example.com/frame-test` containing an iframe `data-testid="report-frame"` pointing to `https://reports.example.com/embed/overview`.
- `https://untrusted.example.net/frame-test` containing an identical iframe.

Use a test account logged cleanly into the reports app and configure the browser context to match the cookie policy under test.

```typescript
import { test, expect } from "@playwright/test";

test("allowlisted portal embeds overview", async ({ page }) => {
  await page.goto("https://portal.example.com/frame-test");

  const frame = page.frameLocator('[data-testid="report-frame"]');
  await expect(frame.locator('[data-testid="overview"]'))
      .toBeVisible();
});

test("origin outside allowlist cannot embed overview", async ({ page }) => {
  await page.goto("https://untrusted.example.net/frame-test");

  const frame = page.frameLocator('[data-testid="report-frame"]');
  await expect(frame.locator('[data-testid="overview"]'))
      .toHaveCount(0);
});
```

This is a test skeleton; results depend on staging pages and pre-established test sessions. In real suites, **capture CSP violations/console or navigation errors**, check network responses, and run a positive control. `toHaveCount(0)` alone does not prove CSP blocked it—missing login, broken routes, or network errors also prevent the element from appearing.

Never use `ignoreHTTPSErrors=true` to mask certificate errors or disable browser defenses during practice. Test Safari/iOS in matching environments; Chromium automation does not prove all browsers handle cookies identically.

## 8. WebFlux/Reactive and Multi-Layered Systems

The concepts of origin allowlists, `frame-ancestors`, `X-Frame-Options`, and viewer permissions are identical on Servlet and Reactive. However, WebFlux uses `SecurityWebFilterChain` and `ServerHttpSecurity`—never the Servlet `SecurityFilterChain`, `HttpSecurity`, or Servlet matchers from Section 2.

Equivalent configuration direction for **Spring Security WebFlux**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveFrameSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain embedChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher(
                    "/embed/overview", HttpMethod.GET))
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' https://portal.example.com")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain defaultChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.mode(
                    org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

This illustrates **route/method-scoped matchers** using Reactive APIs. Integrate the `formLogin`, `oauth2Login`, or authentication mechanism used in your Reactive app, and preserve matching CSRF and session policies. When upgrading Spring Security, verify exact matcher and header API names for that version before compiling.

On both stacks, the **final actual headers** arriving after reverse proxies, CDNs, API gateways, or service meshes are what browsers enforce. Test in staging/production because Spring Security unit tests cannot catch a proxy layer injecting `X-Frame-Options: DENY` or rewriting CSP.

## 9. Troubleshooting Workflow When the Iframe Fails to Render

When the portal shows a blank frame, gather concrete evidence first:

1. Open `https://reports.example.com/embed/overview` directly in a new tab and verify it returns `200` with content when logged in.
2. Inspect Network in the portal tab: which URL did the iframe hit last, was it `200` or a `302`/`401`/`403`, and was the session cookie sent?
3. Inspect the **final response headers** on the HTML document: does `Content-Security-Policy` contain the right `frame-ancestors`? Did the app or proxy add a conflicting `X-Frame-Options`?
4. Check console violations: did the browser block via the **child's** policy (`frame-ancestors`) or the **parent's** policy (`frame-src`)?
5. Verify exact scheme, host, port, and **every ancestor**. `https://portal.example.com` and `http://portal.example.com` are different origins.
6. If the page renders an empty report, examine authentication and API/report permissions; never loosen CSP to work around authorization errors.
7. If failures happen only on Safari or private browsing, check cookie policies and login flow; provide a top-level launch link if needed.

Save the failing test case so future edits do not accidentally broaden the allowlist. Never include cookies, access tokens, CSRF tokens, session IDs, or sensitive report data in public diagnostic logs.

## 10. Extension Exercise and Completion Criteria

**Exercise:** The portal now wants to embed `https://reports.example.com/reports/export` because users often download CSVs from the dashboard. Someone proposes changing `frame-ancestors` app-wide to `*` or turning off `X-Frame-Options` on all routes.

Evaluate the proposal using these questions:

1. Why does embedding only `/embed/overview` satisfy viewing needs while export can open via a separate link or action?
2. How does `frame-ancestors *` widen clickjacking exposure even for logged-in users?
3. If export genuinely had to live inside an iframe, what additional checks would be required for actions, CSRF, report permissions, sensitive data, and browser cookies?
4. When adding a second origin to the allowlist, who approves it and how can it be revoked quickly?
5. Which negative tests in matrix F01–F16 must be re-run to prove scope did not widen?

An implementation is complete only when **all** of the following hold simultaneously:

- Only **GET `/embed/overview`** receives `frame-ancestors 'self' https://portal.example.com` without a conflicting `X-Frame-Options`.
- All remaining pages retain frame-blocking headers, especially `/account`, `/admin`, `/settings`, and action endpoints.
- Unauthorized viewers cannot read data even from the valid portal origin.
- CSRF, sessions, HTTPS, object authorization, and API defenses remain intact per policy.
- Header, browser, nested-iframe, and proxy tests agree, covering both positive controls and negative rejections.
- Browser support limits, origin grant/revocation procedures, and allowlist audit records are documented.

## References

- [Spring Security Reference — Security HTTP response headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): Servlet CSP, frame options, and security headers.
- [Spring Security Reference — WebFlux security headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): equivalent header config in Reactive.
- [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): valid frame ancestor sources and directive limits.
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): `DENY`, `SAMEORIGIN`, and compatibility limits.
- [MDN — CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): policy for iframe resources loaded by a parent page.
- [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html): anti-clickjacking principles and headers.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): verifying origin/source during cross-frame messaging.
