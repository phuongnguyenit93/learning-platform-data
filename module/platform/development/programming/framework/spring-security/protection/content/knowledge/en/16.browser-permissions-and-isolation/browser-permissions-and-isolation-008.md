# Impact of Isolation on Popups, External Logins, and Embedded Libraries

## 1. Context: One Security Header Change Can Break Three Different Features

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we apply HTTP and browser defense layers with Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and sessions, for both **Servlet** and **Reactive/WebFlux**. This topic in the **Browser Permissions and Isolation** chapter focuses on the **business impacts** of enabling stricter isolation policies: popups, logins with external providers, and embedded libraries/widgets.

Consider the online learning platform `https://learn.example.com`:

- `/isolated/simulator` uses WebAssembly and APIs that may require **cross-origin isolation**, loading images/scripts from a CDN.
- `/auth/popup-launcher` opens a popup to the identity provider `https://idp.partner.example`, then waits for a callback signaling login completion.
- `/classroom/live` embeds a video-conferencing widget from `https://meeting.partner.example` in an iframe.
- `/reports` loads fonts, charts, and analytics SDKs from multiple origins.

The engineering team enables across the board:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

After deployment, the OAuth popup still opens yet code in the main tab never receives the callback; CDN images or scripts fail to load even though HTTP requests return `200`; the meeting iframe renders blank. This scenario illustrates **three different boundary types**, not necessarily the same error:

1. **COOP** can sever the **`window.opener` relationship** between windows.
2. **COEP** can reject **cross-origin resources** that do not satisfy embedding conditions.
3. **CSP framing, cookies, sandboxing, and browser permissions** can still block an iframe or functionality inside it, even when COOP/COEP are appropriate.

**Objective of this lesson:** analyze real interaction paths, pick the narrowest exception per function, configure Spring Security Servlet/WebFlux, and test thoroughly before changing production policies.

After the lesson, learners can explain why popups lose `opener`, design login flows independent of window references where possible, inventory dependencies of embedded libraries, distinguish CORP/CORS/CSP errors, and write regression tests.

## 2. Policy Map: One Scenario, Multiple Header Emission Points

```mermaid
flowchart TD
    A["Top-level: learn.example.com"] --> B["window.open → IdP popup"]
    A --> C["iframe → meeting.partner.example"]
    A --> D["script / image → cdn.partner.example"]
    A --> E["fetch → api.partner.example"]
    B --> F["COOP of opener, popup,<br/>callback, and redirects"]
    C --> G["CSP frame-src / frame-ancestors,<br/>XFO, COEP, cookies, allow"]
    D --> H["Page COEP, resource CORP/CORS,<br/>page CSP"]
    E --> I["API CORS, CSP connect-src,<br/>credentials, auth/CSRF"]
```

| Mechanism | Header/setting | Where does it live? | When must it be checked? |
| --- | --- | --- | --- |
| **COOP** | `Cross-Origin-Opener-Policy` | Top-level document response | Popup loses opener; page needs cross-origin isolation. |
| **COEP** | `Cross-Origin-Embedder-Policy` | Response of document loading/embedding | Images, scripts, workers, or iframes break after tightening isolation. |
| **CORP** | `Cross-Origin-Resource-Policy` | **Resource response** | `no-cors` resource blocked by CORP/COEP. |
| **CORS** | `Access-Control-Allow-Origin` and related headers | API response or CORS-mode resource | `fetch`/module/font or `crossorigin` resource hits CORS error. |
| **CSP** | `script-src`, `img-src`, `connect-src`, `frame-src` | Response of page requesting resources | Whether resource loading URLs are in allowed sources. |
| **CSP framing/XFO** | `frame-ancestors`, `X-Frame-Options` | **Embedded** document response | Which external websites may place the document inside an iframe. |
| **Permissions-Policy** | E.g., `camera`, `microphone` | Document and inherited iframe policy | Widget renders yet cannot request device permissions. |
| **Cookies/session** | `SameSite`, `Secure`, third-party cookie policy | Cookies and browser | Popup/iframe redirects to login or fails to retain session. |

No header in the table above **replaces authentication, authorization, or CSRF protection**. Specifically, CORS does not grant login permission; CORP does not secure APIs returning sensitive data on its own; COOP does not make scripts running same-origin trustworthy.

## 3. Understanding COOP and Window Relationships Properly

A page can open a popup:

```javascript
const popup = window.open(
  "https://idp.partner.example/authorize",
  "authPopup",
  "width=520,height=650"
);
```

When the relationship is not severed, the popup can see `window.opener` and the main page can retain the `WindowProxy` returned by `window.open()`. The **Same-Origin Policy** restricts reading/writing a cross-origin window's DOM, yet does not eliminate all window interaction methods, such as navigation under applicable conditions or `postMessage` exchange.

**Cross-Origin-Opener-Policy** is a response header used to decide whether, when navigating a top-level document, the browser may keep two documents in the same *browsing context group* (BCG) or must separate them.

| COOP value | General impact |
| --- | --- |
| `unsafe-none` | Does not require additional group isolation like `same-origin`. |
| `same-origin` | Separates the top-level document from cross-origin/policy-incompatible windows; typically severs opener. |
| `same-origin-allow-popups` | May retain relationships with certain popups having COOP `unsafe-none`, supporting popup flows needing connectivity. |

Example of a sensitive page not needing external popups:

```http
Cross-Origin-Opener-Policy: same-origin
```

In supporting browsers, a cross-origin popup can be placed in a separate group; `window.opener` may become `null`. Code on the main page may also observe `popup.closed` as `true` once the relationship is severed, **even while the user sees the popup still open**.

```javascript
const popup = window.open(
  "https://other.example.net/info",
  "_blank",
  "width=500,height=400"
);
console.log("WindowProxy:", popup);
console.log("Appears closed?", popup?.closed);
```

**Do not treat `closed === true` as sole proof the user closed the popup.** The outcome also depends on COOP, `noopener`, the browser, and navigations.

### Consider Policies of Both Opener and Popup

| Opener COOP | Final popup COOP | Typically expected opener relationship |
| --- | --- | --- |
| `unsafe-none` | `unsafe-none` | May be retained, still bound by SOP. |
| `same-origin` | Cross-origin `unsafe-none` | Usually severed. |
| `same-origin-allow-popups` | Cross-origin `unsafe-none` | May be retained when conditions are compatible. |
| `same-origin-allow-popups` | Cross-origin `same-origin` | Popup itself may force group separation. |
| `same-origin` | Same-origin `same-origin` | May be retained if policies are compatible. |

The table describes **common scenarios**, not a compatibility guarantee across every browser. An OAuth popup also **traverses redirects** from app to IdP and from IdP back to callback, so inspect the documents actually loaded by the browser, not just the two initial URLs.

## 4. External Login Popup Lifecycle: Which Points Break?

A common login flow involves these steps:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Page opening popup
    participant P as Popup / IdP
    participant S as App Backend
    U->>A: Click Login
    A->>P: window.open(OAuth start URL)
    P->>S: Redirect callback with code + state
    S->>S: Validate state / PKCE and establish session
    S-->>P: Same-origin success callback page
    P-->>A: Completion signal if opener remains
    A->>S: Re-read session state from backend
```

Fragile points:

1. **Popup blocker:** `window.open()` did not run from a user gesture so the browser blocked it before COOP became relevant.
2. **Launcher page's COOP:** `same-origin` can sever opener when the popup navigates to a cross-origin IdP.
3. **Popup/redirect COOP:** the IdP itself or callback page may send a policy forcing group separation, even when the launcher used `same-origin-allow-popups`.
4. **`noopener`:** window opening options or `rel="noopener"` intentionally withheld the opener relationship.
5. **`postMessage`:** the message was sent, yet the handler rejected the origin, `event.source`, or message format.
6. **Sessions and cookies:** the backend has or has not established a session; redirect-based callbacks may encounter cookie rules distinct from popup communication.
7. **CSP:** the launcher or callback page may block scripts, connections, or required navigations.

**Never "fix" errors by removing CSRF/`state`, dropping PKCE, or opening CORS system-wide.** If `window.opener` was severed by COOP, an `Access-Control-Allow-Origin` response from the IdP cannot restore the window reference.

## 5. Three Login Designs: Choose Based on Real Needs

| Approach | Advantages | Trade-offs / what to check |
| --- | --- | --- |
| **Top-level redirect** to IdP and back to app | Does not rely on `window.opener`; OAuth/OIDC flow is more deterministic | Page navigates away; UI state must be restored after login. |
| **Popup keeping opener** with narrow COOP exception | Preserves existing UX and popup callback mechanism | Fragile to IdP/callback COOP, browsers, `noopener`, and redirects. |
| **Popup without relying on opener**, completed via backend | Can preserve popup UX without assuming window references always survive | Needs server-side status lookup, bounded polling/timeouts, session, and state protection. |

### 5.1. Prefer Top-Level Redirect When a Popup Is Unnecessary

With Authorization Code Flow + PKCE (in appropriate contexts), the application can redirect the main page to the IdP and receive a same-origin callback. The backend then validates `state`, PKCE binding, provider claims, and establishes the session as designed.

Key advantage: **no authentication data passes through `window.opener`**. This pairs cleanly with other application pages enforcing `COOP: same-origin`. Still maintain login CSRF defenses, redirect URI validation, proper token validation, and access controls.

### 5.2. Keep Popups Only on Approved Launcher Pages

If a legacy SDK/flow genuinely requires a popup callback, a policy can be tested **on the page acting as opener**:

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

Meanwhile, the simulation page needing isolation retains:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Crucially, **do not open the exception across all `/account` or `/admin` routes** just because one launcher needs it. If the simulation page itself calls `window.open`, the browser uses **the simulation page's own policy**, not the exception on another launcher URL.

`same-origin-allow-popups` also **does not guarantee** the OAuth flow works with every IdP. If the IdP emits an incompatible COOP, the relationship can still split. Test the entire live redirect chain.

### 5.3. Popups Independent of Opener

One approach is letting the **backend handle the callback and login state**, while the main page fetches status via a protected **same-origin** request with bounded duration and rate:

```text
Page A (main tab)
  │ opens popup to login flow
  │
  ├── reads login transaction state from backend
  │   (bound securely to session/state)
  │
Popup/IdP
  └── redirect callback → backend verifies → marks complete

Page A
  └── sees completion state → reloads user/session data
```

This requires careful design: `state` must be unpredictable and bound to the transaction; the status endpoint must be authorized, prevent data leakage, and enforce expiration/rate limiting; never treat a client-supplied `success=true` as authenticated. Avoid long-lived secrets in query strings or allowing one user's login status to be read by another.

A **same-origin** event channel like `BroadcastChannel` can help after a same-origin callback, though storage partitioning, browser support, and document lifecycle must be considered. It is not a trusted channel directly from a cross-origin IdP and does not replace backend verification.

## 6. `postMessage` Pattern for Popups Retaining Opener

When choosing to keep a popup, `postMessage` is a designed inter-window communication mechanism, yet **does not authenticate payloads by itself**.

Suppose the app serves a launcher at `https://learn.example.com/auth/popup-launcher`; the user clicks a real button to open:

```html
<button id="login" type="button">Log in with partner</button>
<p id="loginStatus" aria-live="polite"></p>

<script>
  let authPopup = null;
  const statusEl = document.getElementById("loginStatus");

  document.getElementById("login").addEventListener("click", () => {
    authPopup = window.open(
      "/oauth2/authorization/partner",
      "partnerLogin",
      "popup,width=520,height=650"
    );
    statusEl.textContent = authPopup
      ? "Requested login window open"
      : "Window may have been blocked by browser";
  });

  window.addEventListener("message", event => {
    if (event.origin !== "https://learn.example.com") return;
    if (!authPopup || event.source !== authPopup) return;
    if (!event.data || event.data.type !== "oauth-finished") return;

    // Do not trust the event to grant privileges: query backend for real session.
    window.location.assign("/account");
  });
</script>
```

On the **same-origin** callback page (after the backend has verified `code`, `state`, PKCE, and established the appropriate session), a signal **containing no access token** can be sent:

```html
<script>
  if (window.opener && !window.opener.closed) {
    window.opener.postMessage(
      { type: "oauth-finished" },
      "https://learn.example.com"
    );
  }
  window.close();
</script>
```

**These two snippets only illustrate the notification channel, not a complete OAuth implementation.** Note:

- Check `event.origin`, `event.source` when a reliable reference exists, and message schema. For critical flows, pair with server-verified transaction state.
- Use only a **specific `targetOrigin`**, never `"*"` for messages carrying sensitive meaning.
- Never pass access tokens, refresh tokens, or session data over `postMessage` arbitrarily.
- If COOP/`noopener` severed the opener, `window.opener` may be `null` and the callback **cannot restore the lost relationship via JavaScript alone**.
- `window.close()` is subject to browser restrictions, especially if the window was not opened by script.
- If `window.open` returns `null`, do not assume COOP caused it: a popup blocker may be responsible.

## 7. External Login in an Iframe: Issues Bigger Than COOP

Sometimes legacy applications use a hidden iframe to check login state or refresh sessions, or place the IdP screen inside an iframe:

```html
<iframe
  src="https://idp.partner.example/authorize"
  title="Partner login">
</iframe>
```

This approach is generally unsuitable as a universal login solution because:

1. The IdP may forbid framing via **CSP `frame-ancestors`** or **X-Frame-Options**.
2. **Third-party cookies** may be restricted, partitioned, or blocked; `SameSite` and `Secure` affect cookie transmission by context.
3. Browsers may enforce differing sandbox/permission rules and anti-tracking defenses.
4. The parent page's **COEP** policy may impose additional conditions on cross-origin embedded documents.
5. Putting sensitive login flows in an iframe also introduces UI redressing/clickjacking risks and UX control issues.

**CORS cannot unblock an iframe forbidden by CSP `frame-ancestors`**, and `COOP: same-origin-allow-popups` governs **top-level popups**, not permission to embed login inside an iframe. When migrating legacy SSO, prefer **top-level redirect flows or mechanisms supported by modern IdPs** rather than loosening security headers wholesale.

## 8. Embedded Libraries: Know Which Mode Resources Load In

When enabling **COEP `require-corp`** on a page, issues frequently surface in UI libraries, analytics, video players, charts, or editors with many dependencies.

Example of a charting library:

```html
<script src="https://cdn.partner.example/charts.js"></script>
<img src="https://cdn.partner.example/logo.png" alt="Logo">
```

If both cross-origin requests use `no-cors`, COEP `require-corp` may require the **corresponding resource responses** to opt in actively via **CORP**, for instance:

```http
Cross-Origin-Resource-Policy: cross-origin
```

This header must be emitted by the CDN **on the responses for `charts.js` or `logo.png`**, not merely on the main page's HTML response.

### 8.1. Path Through CORS for Supporting Resources

For classic scripts and images supporting the `crossorigin` attribute:

```html
<script
  src="https://cdn.partner.example/charts.js"
  crossorigin="anonymous"></script>

<img
  src="https://cdn.partner.example/logo.png"
  crossorigin="anonymous"
  alt="Logo loaded via CORS">
```

The CDN response must then satisfy CORS for the context:

```http
Access-Control-Allow-Origin: https://learn.example.com
Vary: Origin
```

If the request genuinely runs in **`cors` mode and CORS succeeds**, this satisfies resource loading under `COEP: require-corp`. However, if the script/image remains in **`no-cors` mode**, adding ACAO alone **does not switch the request's mode**.

### 8.2. Identifying Commonly Overlooked Dependencies

| Library resource | Common issue after enabling COEP | What to inspect |
| --- | --- | --- |
| CDN images/icons | `no-cors`, CDN missing CORP | CORP on image or `crossorigin` + matching CORS. |
| Classic scripts | `no-cors` if `crossorigin` omitted | Script response, CORP, or switching to CORS mode. |
| Module scripts and import graph | Cross-origin modules follow CORS rules | ACAO on modules and imports, CSP `script-src`. |
| Fonts via stylesheets | Cross-origin fonts typically use CORS | CORS on font responses, CSP `font-src`. |
| Workers / WebAssembly | Workers, scripts, imports, and isolation have distinct requirements | Worker URLs, COEP/COOP, CSP `worker-src`, resource graph. |
| API `fetch` calls | CORS/preflight or CSP `connect-src` | CORS on API, credentials, authorization. |
| Iframe widgets | Framing, COEP, cookies, sandboxing | `frame-src`, `frame-ancestors`, XFO, iframe's own policies. |
| Legacy plugins creating `about:blank`/`srcdoc` iframes | May lack a separate HTTP HTML response to attach headers to | DOM runtime, sandboxing, inheritance, script errors. |

**Do not guess modes of modules, fonts, or workers from `<img>` behavior.** Browsers apply distinct algorithms; observe actual requests and downstream dependencies triggered once the library initializes.

### 8.3. `COEP: credentialless` Is Not a "Fix Every CDN" Button

In supporting browsers:

```http
Cross-Origin-Embedder-Policy: credentialless
```

can allow certain cross-origin `no-cors` resources **without CORP** to load **without credentials**. This can help for public CDN images/scripts outside the app's control.

However:

- CORS-mode `fetch` **still needs CORS**.
- Cookie/session-protected resources may return errors or altered content because requests carry no credentials.
- Never assume `credentialless` overrides an explicit `CORP: same-origin` on a resource.
- Support varies across browsers/versions. Do not rely on this feature if the product must support non-supporting clients.

If the goal does not genuinely demand isolation, **leaving strict COEP off regular pages** may be wiser than weakening data-loading guarantees merely to retain an old SDK.

## 9. Conferencing and Widget Iframes: Three Layers to Pass

Example:

```html
<iframe
  src="https://meeting.partner.example/room/42"
  title="Online Classroom"
  allow="camera; microphone; fullscreen"
  width="960"
  height="600"></iframe>
```

For the widget to actually work, distinguish:

**Layer 1 — Allowed to embed?**

- Does the **parent page's** CSP `frame-src` permit `meeting.partner.example`?
- Does the **widget page's** CSP `frame-ancestors` or XFO permit the parent page to embed it?
- Is there a redirect to a login page or another URL?

**Layer 2 — Embedding/loading conditions met?**

- Does the parent page emit `COEP: require-corp` or `credentialless`?
- Does the iframe document have a compatible COEP policy where opt-in is required?
- Are scripts, images, fonts, or workers inside the widget blocked by CORP/CORS/COEP/CSP?

**Layer 3 — Features usable?**

- Do the parent page's `Permissions-Policy` and inherited policies permit camera/microphone for the iframe's origin?
- Does the `allow` attribute on the iframe delegate appropriately?
- Does the browser have a secure context, user device consent, and a valid session?

**An iframe may load its HTML yet show no video** due to missing camera permission; or fail to load HTML due to CSP framing; or load HTML while missing scripts due to COEP/CORP. Do not use a single header category to treat all three.

## 10. Impact Matrix When Enabling Isolation

| Scenario | COOP `same-origin` | COEP `require-corp` | Remediation approach |
| --- | --- | --- | --- |
| Account page showing only internal content | Reduces unnecessary external window links | Likely unnecessary | Keep COOP strict if popups unneeded; COEP not mandatory. |
| OAuth popup needing `window.opener` | Can sever opener | Not the primary opener cause | Isolate launcher, evaluate `same-origin-allow-popups` or remove opener dependency. |
| Public CDN image loaded `no-cors` | Does not directly govern image loading | Can block if CORP missing | Add CORP at CDN or switch to valid CORS mode. |
| Cross-origin JSON API `fetch` | Grants no response read rights | Does not grant CORS rights | Proper CORS on API, CSP `connect-src`, auth/CSRF. |
| Provider iframe widget | Not an anti-framing policy | Can add conditions on iframe/subresources | Check framing, COEP, cookies, Permissions-Policy. |
| Page needing `SharedArrayBuffer` | Typically part of isolation | Typically required in tandem | Verify HTTPS, `crossOriginIsolated`, and browser conditions. |
| Legacy analytics SDK from multiple CDNs | Minimal impact unless opening popups | Resource graph may lack opt-in | Inventory requests, CORP/CORS; replace incompatible SDKs. |
| Hidden login inside iframe | COOP is not the fix | Can add embedding restrictions | Evaluate top-level flows and IdP/cookie policies. |

"Can" in the table reflects browser specifics, live policies, and request characteristics; **not every SDK or browser exhibits identical symptoms**.

## 11. Partitioning Policies by Function

A sound design does not apply COOP/COEP uniformly across the entire application:

| Path group | Goal | Illustrative headers |
| --- | --- | --- |
| `/isolated/**` | Pages genuinely needing cross-origin isolation | `COOP: same-origin`; `COEP: require-corp`. |
| `/account/**`, `/admin/**` | Sensitive pages needing no external popups | `COOP: same-origin`; do not turn on COEP automatically. |
| `/auth/popup-launcher` | Page acting as opener for communicating OAuth popup | `COOP: same-origin-allow-popups`, after testing IdP. |
| `/login/oauth2/code/**` and callback flows | Secure OAuth handling | Policy must fit flow; verify filters/redirects and real callback document. |
| `/assets/public/**` | Public assets needing `no-cors` embedding on external sites | `CORP: cross-origin` on **asset responses**. |
| `/classroom/live` | Live meeting iframe | Consider omitting strict COEP if widget is incompatible; keep proper CSP framing/Permissions-Policy. |
| Remaining URLs | Avoid unnecessary disruption | Preserve existing security policies; classify further before site-wide COEP. |

**Do not use `/auth/**` as a broad exception just because one launcher page needs to retain opener.** Other routes, especially token or account management pages, must be evaluated individually. Likewise, if the launcher sits inside an app shell with `COOP: same-origin` and the shell itself calls `window.open()`, changing headers only on the launcher URL **fixes the wrong opener page**.

### Design Rule for Callbacks

The real OAuth callback may be handled by Spring Security at `/login/oauth2/code/{registrationId}` or another configured URL. Never create a new security chain matching the callback URL that accidentally **omits the OAuth processing filters**. If the callback needs custom headers, configure them within the existing authentication chain and inspect the final HTML response. This lesson illustrates **header policies**, not a complete replacement for the project's `oauth2Login`, `state`/PKCE, session, and success-handler configuration.

## 12. Spring Security Servlet: Separating Isolated Routes from Popup Routes

In Servlet applications, headers are configured via `HttpSecurity` and `SecurityFilterChain`. The example below uses `StaticHeadersWriter` to express HTTP values directly while keeping other security headers intact.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class BrowserIsolationSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain simulator(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/isolated/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain popupLauncher(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/auth/popup-launcher")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain sensitivePages(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/account/**", "/admin/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityFilterChain otherPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }
}
```

**Exact scope explanation:**

1. `securityMatcher` selects the **security chain** emitting headers. `requestMatchers` inside `authorizeHttpRequests` does not alter COOP on its own.
2. `@Order` ensures specific routes are evaluated before the fallback chain.
3. `/isolated/**` receives **COOP `same-origin` + COEP `require-corp`**, yet external resources still must be updated for compatibility.
4. `/auth/popup-launcher` receives **COOP `same-origin-allow-popups`**; this is not a login grant, does not enable OAuth on its own, and does not guarantee callbacks survive all redirects.
5. `/account/**` and `/admin/**` are not relaxed along with the launcher.
6. The remaining chain **deliberately omits strict COEP**, avoiding breaking un-inventoried UIs/flows. That does not mean dropping authentication, CSP, HSTS, or XFO.

**This is a header configuration template**, not a complete OAuth application. In real projects, integrate these chains into your **existing authentication/OAuth2 configuration**, ensuring `oauth2Login` filters apply to authorization requests and callbacks, with per-route permit/entrypoint settings. Copying `authenticated()` alone without a login mechanism leaves protected routes unable to authenticate users as intended.

### Never Disable All Headers to Fix an SDK Error

```java
// Avoid this approach site-wide.
http.headers(headers -> headers.disable());
```

That call turns off unrelated protection layers such as XFO, HSTS, and `X-Content-Type-Options`. If a widget is COEP-incompatible, **adjust COEP specifically on the page using that widget** or fix the resource server, rather than disabling all security headers.

### Public Resources Served by the Application Itself

If `/assets/public/**` are genuinely public resources used cross-origin via `no-cors`, create a dedicated chain with `CORP: cross-origin`:

```java
// Illustrative snippet placed in a separate chain with a narrow securityMatcher.
.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "Cross-Origin-Resource-Policy", "cross-origin")))
```

Apply only to assets verified to **contain no user/tenant-private data**. If images/scripts are served directly by a CDN bypassing Spring, set CORP on the **CDN response**; adding headers to Spring's HTML pages does not fix CDN responses.

## 13. Spring Security Reactive/WebFlux: Same Principles, Different API

With WebFlux, policies sent to the browser mean the same thing, using `ServerHttpSecurity`, `SecurityWebFilterChain`, and corresponding header writers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ReactiveBrowserIsolationConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain simulator(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/isolated/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain popupLauncher(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/auth/popup-launcher"))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain sensitivePages(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/account/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityWebFilterChain otherPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
```

The Reactive snippet protects `/account/**` as an example; if the application has `/admin/**`, add an explicit matcher/chain with `COOP: same-origin` rather than assuming the code already covers all admin routes. In practice, integrate these chains with existing OAuth2 login, session, authentication/authorization, and callback handling.

**Do not declare Servlet and WebFlux examples simultaneously in the same application.** When using another Spring Security version, check `addHeaderWriter`/`addWriter` APIs and supported matchers; test endpoint responses after building and integrating.

## 14. COEP/CORP/CORS: Debugging Workflow When External Libraries Break

Before editing Java code, identify which URL the browser is fetching and **who owns the resource response**:

1. Select the failing document; check `Cross-Origin-Embedder-Policy` and CSP on **that page's response**.
2. Select the failing script/image/font/API request; identify **request mode** if shown in DevTools.
3. For cross-origin `no-cors` under `require-corp`, inspect **`Cross-Origin-Resource-Policy` on the resource response**.
4. For `cors`, inspect **CORS on the resource/API**: ACAO, preflight, credentials, and origin matching.
5. Also check CSP `script-src`, `img-src`, `font-src`, `connect-src`; CORP/CORS cannot override CSP.
6. Check redirects: an initially same-origin URL may redirect to a cross-origin CDN or login page.
7. Verify final responses through **reverse proxy/CDN**, not Spring unit tests alone.

### Cross-Origin Image Matrix Under `require-corp`

Suppose page A loads a public image from B in two ways:

```html
<img src="https://cdn.partner.example/logo.png" alt="No-CORS">
<img src="https://cdn.partner.example/logo.png"
     crossorigin="anonymous" alt="CORS">
```

| Response from CDN | `no-cors` image | `cors` image |
| --- | --- | --- |
| No CORP, no CORS | Blocked by COEP | Blocked due to CORS. |
| `CORP: cross-origin` | Can load | Still needs valid CORS. |
| Valid ACAO, no CORP | May still be blocked by COEP | Can load. |
| Permitting CORP and valid ACAO | Can load | Can load. |
| `CORP: same-origin`, page A cross-origin, valid ACAO | Blocked by CORP | Can load via CORS. |

"Can load" means passing the criterion under consideration, **not guaranteeing** CSP, MIME, network, auth, or other policies allow it. A `200` response can still be rejected by the browser.

## 15. Lab: Reproducing a Severed Popup and a Blocked CDN Asset

Use only servers you control, dummy data, and a test browser:

- **Origin A:** `http://localhost:8080`, Spring Boot application.
- **Origin B:** `http://localhost:9090`, test popup and public resources.

Both URLs are **cross-origin** due to port. They may be **same-site** under browser rules; do not use this lab as proof regarding third-party cookies across two distinct sites. Production requires testing with real HTTPS hostnames.

### 15.1. Page A Opening a Popup

Create an HTML page at `/lab/popup-launcher`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>COOP popup lab</title>
</head>
<body>
  <button id="open" type="button">Open test popup</button>
  <button id="check" type="button">Check reference</button>
  <pre id="status"></pre>
  <script>
    let popup = null;
    const status = document.getElementById("status");

    document.getElementById("open").addEventListener("click", () => {
      popup = window.open(
        "http://localhost:9090/popup.html",
        "demoPopup",
        "width=520,height=420"
      );
      status.textContent = popup
        ? "window.open returned a reference"
        : "Popup may have been blocked";
    });

    document.getElementById("check").addEventListener("click", () => {
      status.textContent = popup
        ? "popup.closed = " + popup.closed
        : "No WindowProxy";
    });
  </script>
</body>
</html>
```

Server B serves `/popup.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Popup B</title></head>
<body>
  <pre id="result"></pre>
  <script>
    document.getElementById("result").textContent =
      "window.opener === null: " + (window.opener === null);
  </script>
</body>
</html>
```

Test three COOP values on **page A's response**:

| COOP header on A | B's COOP | Expected observation |
| --- | --- | --- |
| `unsafe-none` or no COOP | `unsafe-none` | Opener may be retained. |
| `same-origin` | `unsafe-none` | Opener is typically severed when B is cross-origin. |
| `same-origin-allow-popups` | `unsafe-none` | Relationship may be retained, depending on compatibility conditions. |

Trigger `window.open` from a **real click** to avoid popup blockers; verify B successfully loaded its HTML. If B emits `COOP: same-origin`, retry: `same-origin-allow-popups` on A does not guarantee keeping the opener.

### 15.2. Page A Loading Resource B Under COEP

Page `/lab/resource-loader` on A:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>COEP resource lab</title></head>
<body>
  <img id="plain"
       src="http://localhost:9090/public/logo.png"
       alt="no-cors image">
  <img id="cors"
       src="http://localhost:9090/public/logo.png"
       crossorigin="anonymous"
       alt="CORS image">
  <script>
    for (const id of ["plain", "cors"]) {
      const image = document.getElementById(id);
      image.addEventListener("load", () =>
        console.log(id + ": loaded"));
      image.addEventListener("error", () =>
        console.log(id + ": load error"));
    }
  </script>
</body>
</html>
```

On response A:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Server B must serve a **valid PNG**. Test each case:

1. Neither CORP nor CORS sent by B: `plain` may be blocked by COEP; `cors` is blocked by CORS.
2. B adds `Cross-Origin-Resource-Policy: cross-origin`: `plain` can load; `cors` still requires CORS.
3. B adds only `Access-Control-Allow-Origin: http://localhost:8080`: `cors` can load; `plain` may still be blocked by COEP.
4. B adds both CORP and valid CORS: both images can load if other layers do not block them.

Never use `naturalWidth === 0` or a blank image as sole proof of COEP: a `404` or invalid PNG yields the same symptom.

## 16. HTTP Testing with MockMvc and WebTestClient

Server-side tests confirm responses emit the right headers per route, yet **do not create popup relationships or browser resource requests**. Pair HTTP tests with browser testing.

### 16.1. Servlet with MockMvc

Assume the fixture has handlers `/isolated/demo`, `/auth/popup-launcher`, and `/account/security`; user `viewer` has access:

```java
mockMvc.perform(get("/isolated/demo").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"));

mockMvc.perform(get("/auth/popup-launcher"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups"))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));

mockMvc.perform(get("/account/security").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"));
```

These are **illustrative test bodies**, requiring `MockMvc`, controller/fixtures, `spring-security-test`, and static imports `get`, `user`, `status`, and `header`. Asserting **no COEP** on the launcher only holds if the app/gateway does not inject COEP at another layer.

### 16.2. Reactive with WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/isolated/demo")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.get().uri("/auth/popup-launcher")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups")
    .expectHeader().doesNotExist(
        "Cross-Origin-Embedder-Policy");
```

`mockUser` can be taken from `SecurityMockServerConfigurers` in `spring-security-test`. The Reactive suite should add tests for remaining routes (such as `/account/**` and `/admin/**` if present) per the app's final policy.

### 16.3. Do Not Test Only `200 OK`

If an unauthenticated request makes the server return `302` to login, inspect the **HTML document after redirect**. A launcher receiving `302` does not prove the browser loaded a page with `same-origin-allow-popups`; a `200` popup can still lose opener due to the final document's COOP.

Similarly, Spring MockMvc tests **cannot see what CORP a CDN emits** when the CDN serves assets directly outside the app. Inspect resources at live URLs, including caches/redirects/reverse proxies.

## 17. Playwright: Testing Popups and Resource States

Real-browser E2E testing catches cases where headers look right yet behavior breaks the flow.

TypeScript example for the popup lab, assuming A uses `COOP: same-origin` and cross-origin B uses `unsafe-none`:

```typescript
import { test, expect } from "@playwright/test";

test("COOP same-origin severs cross-origin popup opener",
  async ({ page }) => {
    await page.goto("http://localhost:8080/lab/popup-launcher");

    const popupEvent = page.waitForEvent("popup");
    await page.locator("#open").click();
    const popup = await popupEvent;
    await popup.waitForLoadState("load");

    const openerAbsent = await popup.evaluate(
      () => window.opener === null
    );
    expect(openerAbsent).toBe(true);
  }
);
```

The test must verify that the popup **actually opened and loaded document B**. A popup blocked by the browser, wrong response, or failing 9090 URL must not count as "COOP blocked properly".

For the CDN image at `/lab/resource-loader` when B emits `CORP: cross-origin`:

```typescript
import { test, expect } from "@playwright/test";

test("public no-cors image with CORP loads successfully",
  async ({ page }) => {
    await page.goto("http://localhost:8080/lab/resource-loader");
    const image = page.locator("#plain");

    await expect.poll(async () => image.evaluate(
      element => element instanceof HTMLImageElement &&
                 element.complete && element.naturalWidth > 0
    )).toBe(true);
  }
);
```

Add a negative test for images lacking CORP, cross-checking **status `200`, `Content-Type: image/png`, COEP/CORP responses, and Console** to avoid mistaking a broken URL for proper policy blocking.

Real OAuth tests should use an authorized **test IdP**, validating `state`/PKCE, callbacks, sessions, and post-login permissions. Never automatically log in or activate real user cameras/microphones in labs without consent.

## 18. Post-Deployment Diagnosis: Tracing Symptoms to the Right Layer

| Symptom | Inspect | Appropriate fix |
| --- | --- | --- |
| Popup opens yet fails to signal login completion | Opener/popup/callback COOP; `window.opener`; `noopener` | Try a narrow exception or switch to redirect/server-side completion. |
| `popup.closed` reports `true` while popup remains open | COOP split BCG; JS popup polling | Do not rely on `closed` as sole indicator. |
| OAuth callback reports invalid `state` or missing session | Backend OAuth, cookies, PKCE, redirects | **Never** relax COOP/CORS to mask auth bugs. |
| CDN image returns `200` yet fails to render | Page COEP, image CORP/CORS, CSP `img-src` | Fix the response for the right asset/request mode. |
| JSON `fetch` fails CORS | ACAO, credentials, preflight, `connect-src` | Configure CORS for exact origin, keep CSRF/authorization. |
| Font or module script missing | CORS on font/module/imports, CSP | Inventory dependency graph, configure CDN. |
| Meeting iframe is blank | CSP framing, COEP, redirects, cookies | Diagnose framing before modifying camera permissions. |
| Iframe loads yet camera stays off | Permissions-Policy, iframe `allow`, HTTPS, user permission | Adjust scoped device permissions, do not disable XFO. |
| `crossOriginIsolated` stays `false` | Document COOP/COEP, secure context, browser, ancestors/permissions | Find the missing condition; do not blame CORP alone. |
| Works locally, fails on production CDN | Final headers, cache, redirects, real origin | Inspect every response through gateway/CDN. |

### 18.1. Console and Network Must Be Read Together

If DevTools Console reports COEP/CORP, inspect the **asset response**. If Console reports framing, inspect the **embedded iframe document** and parent CSP. If `NotAllowedError` occurs on `getUserMedia`, check policy/permissions/secure context rather than blaming COOP. If an API request is blocked by CORS, inspect request `Origin` and ACAO/preflight responses rather than inferring from `CORP: cross-origin`.

### 18.2. Avoid Duplicate or Overlapping Headers

Ingress, CDN, Nginx, or Spring Security may all emit COOP/COEP/CORP. One layer adding `COEP: require-corp` site-wide can nullify Java-level exceptions. Designate **one responsible layer** and inspect final responses rather than assuming browsers "merge" conflicting headers permissively.

## 19. Release Strategy and Exception Maintenance

1. **Establish baseline:** document OAuth popups, callbacks, iframes, SDKs, fonts, images, APIs, and supported browsers before enabling isolation.
2. **Partition by function:** routes needing isolation; routes needing opener; routes without COEP; public vs. private resources.
3. **Prefer designs eliminating dependencies:** top-level redirects instead of legacy popups where suitable; retire old iframe SSO; upgrade incompatible SDKs.
4. **Grant minimal policy:** `COOP: same-origin` for sensitive pages needing no opener; `same-origin-allow-popups` only for verified openers; `COEP: require-corp` only on routes needing it.
5. **Clarify resource owners:** CDNs emit CORP/CORS on assets; APIs emit proper CORS; main pages emit COOP/COEP and CSP.
6. **Trial Report-Only where suitable:** browsers may support COOP/COEP Report-Only with the Reporting API; monitoring policies do not substitute for direct testing and emit no reports unless configured.
7. **Run regression matrix:** positive/negative cases for opener, popups, callbacks, images, modules/fonts, APIs, iframes, `crossOriginIsolated`, and authorization.
8. **Verify production behind proxies:** redirects, caches, error pages, final responses, and real browsers, not just unit tests.
9. **Narrow rollback:** if a widget fails, adjust policy only on the designated route or fix the resource server; never disable all security headers.
10. **Track and retire:** exceptions must have owners, rationale, tests, expiration dates, and removal criteria once legacy libraries/flows are replaced.

### Release Acceptance Criteria

| Check | PASS when |
| --- | --- |
| Isolated pages | Receive expected COOP/COEP; target features work in supported browsers. |
| Popup login page | Opener/callback works as designed, or completes without opener. |
| Account pages | COOP is not unnecessarily relaxed and access controls remain intact. |
| CDN assets | Public assets load via CORP/CORS; private resources stay access-controlled. |
| Cross-origin APIs | CORS enforces exact origin/credentials; no `*` for session data. |
| Iframe widgets | Framing, COEP/subresources, and permissions/cookies all verified. |
| Reverse proxy/CDN | Final responses contain no duplicate or conflicting policies. |
| Negative tests | Evidence confirms the exact blocking cause rather than 404/network errors. |

## 20. Applied Exercises

**Exercise A — OAuth popup.** `/login` uses `window.open` to open a cross-origin IdP. After enabling `COOP: same-origin`, the popup still opens yet `window.opener` is `null`. Explain why and propose two fixes without lowering site-wide security.

**Exercise B — Secure callback.** A callback calls `window.opener.postMessage({ token: "..." }, "*")`. Point out the issues, propose a minimal message, and specify checks required on the backend and main page.

**Exercise C — CDN image.** `/isolated/simulator` has `COEP: require-corp` and `<img src="https://cdn.partner.example/logo.png">`. The CDN response lacks CORP yet has valid `Access-Control-Allow-Origin`. Why can the image still be blocked? Provide two fixes.

**Exercise D — Meeting iframe.** Widget `meeting.partner.example` has a valid iframe yet cannot request the microphone. In what order will you inspect CSP framing, COEP/CORP, Permissions-Policy/`allow`, secure context, and sessions?

**Exercise E — Secured routes.** Only `/isolated/**` needs `COOP: same-origin` + `COEP: require-corp`, while `/auth/popup-launcher` needs popups. Design the Servlet or WebFlux chains and HTTP assertions ensuring COEP is not applied to the launcher.

**Exercise F — Legacy migration.** An older OAuth SDK only works with `window.opener`. Compare retaining a `same-origin-allow-popups` exception against migrating to top-level redirects or backend-mediated completion.

**Exercise G — Header on the wrong layer.** Spring Security emits `COEP: require-corp` properly, yet a CDN image remains blocked. Another team proposes adding `CORP: cross-origin` to Spring's HTML response. Why is that wrong? Which resource would you inspect and how would you test it?

**Hints:** A — COOP splits the browsing context group; narrow exception on the opener page or avoid opener reliance. B — check `event.origin`, `source`/schema, omit tokens, backend verifies `state`/PKCE/session. C — `no-cors` images need CORP or switching to `cors` with `crossorigin` and valid CORS. D — distinguish blocked frame, blocked subresources, and device permissions. E — accurate route matchers, `@Order`, testing both protected routes and launcher. F — weigh compatibility and reducing reliance on legacy tech. G — CORP belongs on the **CDN image response**, not the requesting HTML; tests must include a valid image loading successfully.

## 21. Conclusion

**Browser isolation brings security benefits, yet changes how parts of an application interact.** COOP can sever relationships between top-level windows; COEP can restrict embedding cross-origin resources; CORP and CORS are resource/API-side mechanisms satisfying appropriate loading rules. Iframes, OAuth popups, and external widgets remain subject to CSP framing, cookies, Permissions-Policy, authentication, and user permissions.

With **Spring Security Servlet and Reactive/WebFlux**, the sustainable approach is **inventory live flows → partition endpoints by need → emit policies on the right responses → test HTTP + browsers → verify behind proxies/CDNs → narrow exceptions over time**. Never scatter `unsafe-none`, `cross-origin`, or CORS wildcards broadly to "make errors go away"; nor weaken `state`/PKCE, CSRF, or authorization just because a popup lost `opener`.

### References

- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): window partitioning and COOP values.
- [MDN — Window.opener](https://developer.mozilla.org/en-US/docs/Web/API/Window/opener): opener references, `noopener`, and cross-origin limits.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): `require-corp`/`credentialless` and resource embedding conditions.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): scopes allowing `no-cors` resources.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): `cors` requests, preflight, and credentials.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): browser API permissions inherited across iframes.
- [MDN — Cross-origin isolation](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): observing `crossOriginIsolated` state.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring headers on `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding configuration on `ServerHttpSecurity`.
