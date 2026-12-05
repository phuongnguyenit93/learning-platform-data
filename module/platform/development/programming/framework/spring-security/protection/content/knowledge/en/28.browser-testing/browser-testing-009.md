# Testing Popups, Embedded Resources, and Cross-Origin Isolation

## 1. Context: a single web page spans multiple security boundaries

A Spring Security application does not operate alone inside the browser. An admin page might open an Identity Provider login popup, embed a partner report via `iframe`, fetch images from a CDN, call an API on another subdomain, and load JavaScript from an external system. Each flow is governed by different security rules.

Suppose a test environment uses these addresses:

| Component | Sample origin | Role |
| --- | --- | --- |
| Primary app | `https://app.example.test` | Pages protected by Spring Security |
| Internal assets | `https://cdn.example.test` | Cross-origin yet same-site with the app |
| Login provider | `https://auth.example.net` | OAuth/OIDC popup, cross-origin and cross-site |
| Partner widget | `https://widget.example.org` | Embedded third-party content |

These domain names are **illustrative test addresses** requiring dedicated DNS and HTTPS in real test runs. Even two URLs differing only by port or subdomain are already **cross-origin**. Origin is defined by the tuple **scheme + host + port**; "same-site" typically rests on scheme and registered domain. Therefore `app.example.test` and `cdn.example.test` can share a site yet remain cross-origin.

When testing, keep four questions distinct:

1. **Is the document/resource loaded?** Depends on CSP, CORP/COEP, X-Frame-Options, MIME, mixed content, and related policies.
2. **May it be displayed or embedded inside another page?** Depends on policies on both the **parent page** and the **embedded page**.
3. **Can JavaScript read contents or control the other document?** Governed by Same-Origin Policy (SOP), CORS, sandboxes, and opener relationships.
4. **Does the page achieve cross-origin isolation?** Depends on COOP, COEP, secure context, and Permissions Policy; verify via `window.crossOriginIsolated`.

**Learning goals:** build a real-browser test matrix for popups, `iframe`s, and cross-origin scripts/images/APIs; read DevTools signals accurately; write stable Playwright tests; configure Spring Security Servlet or Reactive per route scope; and diagnose cases where headers appear present yet behavior still fails.

## 2. Control panel: what does each mechanism protect?

| Mechanism | Where applied | Question it answers | Common mistake |
| --- | --- | --- | --- |
| **SOP** | Browser rules for scripts across origins | Can script on origin A read B's DOM/data? | Assuming a visible iframe lets parent read its DOM. |
| **CORS** | API/resource response + request mode | Can JavaScript on origin A read responses from B? | Using `Access-Control-Allow-Origin` to "unblock" an X-Frame-Options-denied iframe. |
| **CSP `frame-src`** | **Parent** document header | From which sources may this page load iframes? | Confusing it with `frame-ancestors`. |
| **CSP `frame-ancestors`** | **Child** document header | Which parent pages may embed this document? | Placing it in `<meta>`, where this directive has no effect. |
| **`X-Frame-Options`** | **Child** document header | May the page render inside a frame? | Using obsolete `ALLOW-FROM`. |
| **`iframe sandbox`** | Attribute on parent's iframe tag | How are child scripts, forms, popups, top-navigation, and origin restricted? | Combining `allow-scripts` and `allow-same-origin` on untrusted same-origin content. |
| **CORP** | **Resource** header | May this resource be loaded via `no-cors` from another origin/site? | Thinking CORP grants JS read access like CORS. |
| **COEP** | **Embedding** document header | Does the document require cross-origin resources to opt in? | Enabling `require-corp` and being surprised CDN images/partner iframes break. |
| **COOP** | **Top-level document** header | Do popups/new pages share a browsing context group and opener link? | Turning on site-wide `same-origin` and breaking OAuth popup callbacks. |
| **Permissions-Policy** | Header / `allow` attribute | Which sensitive APIs (camera, microphone, etc.) may a frame or document use? | Assuming CORS lets an iframe access the camera. |

These mechanisms **never replace one another**. For example, `CORS` can let `fetch` read JSON from an API without letting page A read iframe B's DOM. Conversely, a cross-origin image can render even when `fetch` to that same URL is blocked by CORS.

## 3. Testing popups: opening, preserving opener, and messaging

### 3.1. What states does a popup flow have?

A popup is a top-level page opened via `window.open()` or a `target="_blank"` link (which browsers may open as a tab). Testers must observe **three independent properties**: whether the popup appears, whether `window.opener` remains connected, and whether scripts on both sides can exchange messages.

```mermaid
sequenceDiagram
    participant App as app.example.test
    participant Browser as Browser
    participant IdP as auth.example.net
    App->>Browser: Click "Sign in with IdP"
    Browser->>IdP: Open popup via window.open()
    IdP-->>Browser: HTML + IdP's COOP
    Note over Browser: Compare COOP of opener and popup
    alt Same browsing context group
        Browser-->>App: Retain WindowProxy/opener per SOP
        IdP->>App: postMessage() with origin/source validation
    else Severed by COOP or noopener
        Browser-->>App: Cut opener link
        Note over App,IdP: Use another suitable redirect/callback
    end
```

Popups triggered by a **genuine user gesture** (click) are normally allowed by browsers. Calling `window.open()` automatically on page load triggers popup blockers. Therefore Playwright tests should click an actual button and await the `popup` event rather than invoking popups via `page.evaluate` outside user activation when testing UX.

### 3.2. COOP alters the opener relationship

Example response values:

```http
Cross-Origin-Opener-Policy: unsafe-none
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

| COOP on app page | Cross-origin popup with default COOP `unsafe-none` | Testing consequence |
| --- | --- | --- |
| `unsafe-none` (default when omitted) | Usually retains opener link per browser rules | `postMessage` works with origin/source checks; SOP still forbids cross-origin DOM reads. |
| `same-origin` | Popup moves to a separate browsing context group | Opener link is severed; inside popup, `window.opener === null`. |
| `same-origin-allow-popups` | Can retain link to `unsafe-none` popups | Suits certain login/payment flows, yet **fails** the COOP requirement for `crossOriginIsolated === true`. |

COOP behavior also depends on the **popup's own policy**, how it was opened, and subsequent navigations. Never infer state from the opener's header alone; test both documents in a real browser. `COOP: same-origin` does not let SOP allow cross-origin DOM reads, and `same-origin-allow-popups` does not guarantee every popup keeps its opener.

For links that never need to message the source tab, explicitly sever the link with `rel="noopener"`:

```html
<a href="https://widget.example.org/docs"
   target="_blank" rel="noopener noreferrer">
  Open partner docs
</a>
```

When using `window.open(url, "_blank", "noopener")`, the browser may also withhold the returned handle; tests should inspect behavior from the popup rather than assuming an opener handle always exists.

### 3.3. `postMessage` exchanges must verify identity

If an OAuth popup integration exchanges results over `postMessage`, open that channel solely with trusted parties. Example app-side validation:

```javascript
const expectedOrigin = "https://auth.example.net";
const popup = window.open(
  expectedOrigin + "/authorize",
  "login-popup",
  "popup,width=540,height=720"
);

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== popup) return;

  const message = event.data;
  if (!message || message.type !== "OAUTH_CALLBACK") return;
  if (typeof message.code !== "string") return;
  if (typeof message.state !== "string") return;

  // Verify state/nonce and run OAuth Code + PKCE
  // per backend design; never treat message data as "logged in".
});
```

This illustrates data boundaries, **not a complete OAuth implementation**. In real systems, the authorization response is typically delivered to a registered app redirect URI, whose origin governs the actual `event.origin`. If the callback runs on the app's own origin, adjust trusted source checks accordingly. Never send codes/tokens to `targetOrigin="*"`, never accept arbitrary events solely by `type`, and never trust `postMessage` alone to authenticate users—you still need `state`, PKCE, `nonce` (where applicable), and server-side token exchange.

If COOP severs the opener, never "fix" it by loosening the whole site arbitrarily. Use full-page redirects, a dedicated callback route, or a tailored COOP policy **only on the page needing popups**, then re-verify isolation requirements on other pages.

## 4. Testing iframes: both sides must agree

### 4.1. Parent permits loading; child permits being embedded

App page embedding a widget:

```html
<iframe
  id="partner-report"
  src="https://widget.example.org/report"
  title="Partner report"
  loading="lazy">
</iframe>
```

The **parent page's** HTML response needs `frame-src` permitting that target:

```http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://widget.example.org
```

The **child page's** HTML response needs `frame-ancestors` permitting the parent when using CSP framing limits:

```http
Content-Security-Policy: frame-ancestors https://app.example.test
```

If the child emits `X-Frame-Options: DENY`, parent `frame-src` alone cannot make it embed. In modern browsers, enforcing CSP `frame-ancestors` takes precedence over `X-Frame-Options` per spec, yet avoid conflicting headers and test target browsers directly. Spring Security enables `X-Frame-Options: DENY` by default.

**Distinguish:**

- `frame-src` lists **where the parent may load frames from**; when omitted, browsers fall back to `child-src` then `default-src`.
- `frame-ancestors` lists **which parents may embed this document**; checks every ancestor in the frame tree, never falls back from `default-src`, and is ignored in `<meta http-equiv>`.
- `X-Frame-Options` primarily uses `DENY` or `SAMEORIGIN`; `ALLOW-FROM` is obsolete.

Even when the frame renders normally, SOP still blocks script on `app.example.test` from touching:

```javascript
const frame = document.querySelector("#partner-report");
try {
  console.log(frame.contentWindow.document.body.innerText);
} catch (error) {
  // Expected SecurityError when child document is cross-origin
  console.log(error.name);
}
```

Receiving **HTTP 200** for a frame shows only that the server responded. It never guarantees the browser actually **rendered** the content: CSP, X-Frame-Options, or COEP can still block display.

### 4.2. `sandbox` limits capabilities inside an iframe

For interactive third-party content, capabilities can be constrained:

```html
<iframe
  src="https://widget.example.org/report"
  title="Partner report"
  sandbox="allow-scripts allow-forms"
  referrerpolicy="strict-origin-when-cross-origin">
</iframe>
```

Without `allow-same-origin`, a sandboxed document receives an **opaque origin** for SOP purposes. Granting both `allow-scripts` and `allow-same-origin` to untrusted **same-origin** content allows scripts to strip the sandbox attribute and reload, undermining isolation; isolate untrusted widgets on a genuinely separate origin instead.

Tokens like `allow-popups`, `allow-popups-to-escape-sandbox`, or `allow-top-navigation-by-user-activation` must each be evaluated against real flows. A widget permitted to open popups does not automatically gain top-level navigation or APIs restricted by `Permissions-Policy`.

When communicating with an iframe, use `postMessage` with an exact `targetOrigin`, verify both `event.origin` and `event.source`, and validate payload schemas. `sandbox` never enables cross-origin DOM reads; `allow-same-origin` only lets a document retain its own origin rather than turning two distinct hostnames into same-origin.

### 4.3. A login iframe can fail because of cookies

A frame may render cleanly yet fail to stay logged in due to third-party cookies, `SameSite`, or browser cookie blocking. That differs entirely from CORS or `frame-ancestors` errors. For cross-site cookies sent in third-party contexts, `SameSite=None; Secure` is necessary in modern browsers yet still **does not guarantee** delivery when anti-tracking policies block third-party cookies.

When testing, inspect `Set-Cookie`, request `Cookie`, DevTools cookie warnings, and browser profile policies. Never disable `SameSite` or CSRF just to "clear iframe errors" without isolating the true cause.

## 5. Testing embedded resources: requesting, reading responses, and usage rights

### 5.1. One URL can succeed in `<img>` yet fail in `fetch`

Example:

```html
<!-- Image can display via a no-cors request -->
<img src="https://cdn.example.test/banner.png" alt="Banner">
```

```javascript
// Cross-origin JS fetch requires CORS before reading contents
const response = await fetch("https://cdn.example.test/data.json");
const data = await response.json();
```

If the CDN omits CORS headers, a regular image renders while `fetch` is rejected by the browser. Drawing a cross-origin image onto a `<canvas>` and reading pixels requires `crossorigin="anonymous"` plus valid CORS headers so the canvas is not tainted.

| Resource type | Typical loading mode | Key checks |
| --- | --- | --- |
| `fetch`/XHR to API | `mode: cors` by default cross-origin | `Origin`, `Access-Control-Allow-Origin`, credentials mode, preflight, `Vary: Origin`. |
| Standard HTML image | Often loads `no-cors` and renders | CSP `img-src`, CORP/COEP, HTTP MIME, mixed content; never implies JS can read pixels. |
| Classic script | Often loads via legacy `no-cors` | CSP `script-src`, MIME with `nosniff`, CORP/COEP, SRI where appropriate; risk of executing external code. |
| ES module | Uses CORS | `Access-Control-Allow-Origin`, strict MIME, CSP, and module imports. |
| Web font | Usually uses CORS | `Access-Control-Allow-Origin`, CSP `font-src`, Network/Console errors. |
| `iframe` | Navigation with framing policies | Parent CSP `frame-src`, child `frame-ancestors`/XFO, COEP, and third-party cookies. |
| Credentialed fetch (`credentials: 'include'`) | Credentialed CORS | Specific origin, `Access-Control-Allow-Credentials: true`, cookie/CSRF policies. |

Example API response allowing the app origin with credentials:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` on credentialed CORS responses, and never reflect arbitrary request `Origin` headers as an unbounded trust list. CORS governs **browser response readability**, not API authentication/authorization. The server must still verify permissions, and cookie-authenticated endpoints must preserve CSRF defenses.

### 5.2. CORP: the resource owner controls `no-cors` loading scope

Example CDN response headers:

```http
Cross-Origin-Resource-Policy: same-origin
Cross-Origin-Resource-Policy: same-site
Cross-Origin-Resource-Policy: cross-origin
```

Emit **only one** value per response; the three lines above show the options:

- `same-origin`: permits `no-cors` loading strictly from the same origin.
- `same-site`: permits loading from the same site, blocking cross-site `no-cors` embeds.
- `cross-origin`: permits other origins to load the resource under CORP rules.

CORP **does not grant JavaScript response read access** like CORS does. It restricts embedding/loading of `no-cors` resources. When a page sets `COEP: require-corp`, cross-origin `no-cors` resources must opt in with an appropriate CORP header; switching the request to `cors` requires valid CORS headers from the resource server instead.

### 5.3. COEP: the embedding page requires resources to opt in

Example on the **main document**:

```http
Cross-Origin-Embedder-Policy: require-corp
```

This policy requires cross-origin subresources to opt into embedding via CORP or CORS. Enabling `require-corp` on an existing page can suddenly break images, fonts, scripts, widgets, or workers even though the CDN still returns HTTP 200.

Two common settings:

| COEP header | Cross-origin resource handling | What to test |
| --- | --- | --- |
| `require-corp` | `no-cors` resources need matching CORP; `cors` resources need valid CORS. | Third-party assets lacking CORP/CORS may be blocked. |
| `credentialless` | Permits certain cross-origin `no-cors` requests without CORP by sending them **without credentials**. `cors` resources still require CORS. | Cookie-dependent assets may change behavior; browser support varies. |

Do not confuse `COEP: credentialless` with the `<iframe credentialless>` attribute. Credentialless iframes provide isolated ephemeral storage for the frame and exist only in select browsers. In both cases, test whether cookies/data are sent, whether frames render, and whether features actually work.

**Iframes impose stricter rules than plain images:** COEP propagates recursively into embedded child documents; adding CORP to a single response will not solve every third-party iframe. If a third party cannot emit the required headers, keep that embed off cross-origin-isolated routes or redesign the integration.

### 5.4. Other protection layers also block resource loads

Never lump every "blocked" error under "CORS error." Other causes include:

- CSP `script-src`, `img-src`, `font-src`, `connect-src`, or `frame-src` disallowing the URL.
- `X-Content-Type-Options: nosniff` combined with a wrong response MIME type, especially on scripts/styles.
- Mixed content: an HTTPS document requesting an HTTP resource disallowed by browser policy.
- Cookie/sandbox/Permissions-Policy restrictions preventing a downloaded resource from functioning.
- Authentication (`401`/`403`), redirects returning an HTML login page instead of JS/fonts, or CSP on redirect pages.
- Service workers, caches, or CDNs rewriting headers inconsistently across environments.

## 6. Testing genuine cross-origin isolation

### 6.1. Baseline conditions

For pages needing `SharedArrayBuffer`, high-resolution timers, or isolation against certain XS-Leaks, the typical top-level HTML headers are:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Or `Cross-Origin-Embedder-Policy: credentialless` where supported and suitable. The document must also run in a **secure context** (typically HTTPS), `Permissions-Policy: cross-origin-isolated` must not block the feature, and embedded frames/subresources must satisfy their constraints.

Measure runtime state in Console or Playwright:

```javascript
({
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated,
  sharedArrayBufferAvailable: typeof SharedArrayBuffer !== "undefined",
})
```

Expected on an **intentionally isolated** page: `secureContext === true` and `crossOriginIsolated === true` in supporting browsers. Never claim a page is isolated just because DevTools shows both headers; verify runtime flags and all subresources.

For OAuth popup callback pages, `COOP: same-origin-allow-popups` preserves the opener yet **disqualifies `crossOriginIsolated === true`** under the conditions above. That is a real architectural trade-off: evaluate and configure routes with differing needs separately.

### 6.2. Isolation matrix across resource types

| Main page (document response) | Loaded resource | Expected behavior |
| --- | --- | --- |
| No COEP set | Cross-origin `no-cors` image without CORP | Usually displays if CSP and other rules allow; page is NOT cross-origin isolated. |
| `COEP: require-corp` | Cross-origin `no-cors` image without CORP | Blocked by browser even if Network shows HTTP 200. |
| `COEP: require-corp` | Cross-origin image with `CORP: cross-origin` | Loads if CSP/MIME and other conditions pass. |
| `COEP: require-corp` | Module script/font with valid CORS | Loads if CSP/MIME and other conditions pass. |
| `COEP: credentialless` | Cross-origin `no-cors` asset needing cookies | Request omits cookies, potentially changing content or returning 401. |
| `COOP: same-origin` + valid COEP | Cross-origin popup using `unsafe-none` | Opener link is severed. |
| `COOP: same-origin-allow-popups` | Cross-origin popup using `unsafe-none` | Opener link may stay intact, yet page is not cross-origin isolated. |
| Valid COOP + COEP, yet `Permissions-Policy` denies | Top-level page | `window.crossOriginIsolated` can remain `false`. |

Never infer security solely because `SharedArrayBuffer` initializes in one browser: support criteria change across versions and environments. `window.crossOriginIsolated` alongside the **actual document response headers** is the direct signal.

## 7. Configuring with Spring Security Servlet

Spring Security provides header writers for CSP, X-Frame-Options, COOP, COEP, and CORP. These are **response** headers; `http.cors(...)` manages cross-origin request/response CORS policy and never replaces security headers.

Suppose only `/isolated/**` routes need isolation for `SharedArrayBuffer`, while login and popup integration routes need a different policy. Use scoped `SecurityFilterChain` beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.CrossOriginOpenerPolicyHeaderWriter;
import org.springframework.security.web.header.writers.CrossOriginEmbedderPolicyHeaderWriter;

@Configuration
public class BrowserProtectionConfig {

    @Bean
    @Order(1)
    SecurityFilterChain isolatedRoutes(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/isolated/**")
            .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
            .headers(headers -> headers
                .crossOriginOpenerPolicy(coop -> coop.policy(
                    CrossOriginOpenerPolicyHeaderWriter
                        .CrossOriginOpenerPolicy.SAME_ORIGIN))
                .crossOriginEmbedderPolicy(coep -> coep.policy(
                    CrossOriginEmbedderPolicyHeaderWriter
                        .CrossOriginEmbedderPolicy.REQUIRE_CORP))
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "frame-src 'none'; frame-ancestors 'none'")))
            .formLogin(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationRoutes(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

This illustrates **route-scoped policy selection**, using `@Order(1)` and `securityMatcher` so the specialized chain runs first. `frame-src 'none'` fits pages needing no iframes. Real projects must also add `style-src`, `img-src`, `font-src`, `connect-src`, etc. for legitimate assets; `default-src 'self'` can block existing CSS, scripts, fonts, or images if left unreviewed.

When embedding partner pages or allowing partner embeds, **Spring Security's returned document policy** must align both `frame-ancestors` and `X-Frame-Options`. Because Spring Security emits `X-Frame-Options: DENY` by default, adding `CSP: frame-ancestors https://partner.example.org` alone is not enough. Align policies per route and verify in target browsers before modifying clickjacking headers.

If a separate route needs OAuth popups to keep `opener`, configure:

```java
headers.crossOriginOpenerPolicy(coop -> coop.policy(
    CrossOriginOpenerPolicyHeaderWriter
        .CrossOriginOpenerPolicy.SAME_ORIGIN_ALLOW_POPUPS));
```

This snippet illustrates an **option inside `HttpSecurity`'s `headers` customizer**, not something chained onto the `SAME_ORIGIN` route. Pick one COOP policy per final response and avoid conflicting headers from Spring Security vs. reverse proxies.

For CORP, choose policies per resource role. An internal-only avatar endpoint can emit `Cross-Origin-Resource-Policy: same-origin`, while a public static asset loaded by a cross-origin isolated page may need `cross-origin`. Never set `cross-origin` broadly on personal data; CORP does not verify user permissions.

## 8. Equivalent configuration in Spring Security Reactive

WebFlux uses `ServerHttpSecurity` and header writers under `org.springframework.security.web.server.header`. The same configuration intent looks like:

```java
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.CrossOriginOpenerPolicyServerHttpHeadersWriter;
import org.springframework.security.web.server.header.CrossOriginEmbedderPolicyServerHttpHeadersWriter;

// Inside a SecurityWebFilterChain configuration for the target route:
http.headers(headers -> headers
    .crossOriginOpenerPolicy(coop -> coop.policy(
        CrossOriginOpenerPolicyServerHttpHeadersWriter
            .CrossOriginOpenerPolicy.SAME_ORIGIN))
    .crossOriginEmbedderPolicy(coep -> coep.policy(
        CrossOriginEmbedderPolicyServerHttpHeadersWriter
            .CrossOriginEmbedderPolicy.REQUIRE_CORP)));
```

This is a **configuration snippet** to place inside a `SecurityWebFilterChain` bean, not a complete standalone class. For route-specific policies in WebFlux, pair each `SecurityWebFilterChain` with a `ServerWebExchangeMatcher`. Apps serving top-level HTML alongside JSON and images must emit headers on the **matching response type**—setting COOP on an API JSON response never substitutes for COOP on the navigated HTML document.

When proxies or CDNs add or rewrite headers, inspect **actual browser-received responses** rather than Java source alone. Duplicate headers, cache hit/miss discrepancies, and redirects are frequent sources of bugs.

## 9. Hands-on browser diagnostics

### 9.1. Setting up the test environment

Use at least two team-controlled HTTPS origins and one simulated third-party origin:

- `https://app.example.test`: serves `/popup-compatible`, `/isolated/popup-test`, `/isolated/status`, and `/embed-demo`.
- `https://auth.example.net`: test popup serving `COOP: unsafe-none` or omitting COOP.
- `https://widget.example.org` and `https://cdn.example.test`: control CSP `frame-ancestors`, XFO, CORP, and CORS per fixture.

Replace illustrative hostnames with real test-environment origins, valid TLS certificates, and test accounts. When testing on `localhost`, watch for port-based cross-origin rules and browser "potentially trustworthy" exceptions for localhost; verify real HTTPS before drawing final conclusions on cookies, `SameSite`, and deployment.

### 9.2. Reliable DevTools workflow

1. Open DevTools → **Network**, enable *Preserve log* and *Disable cache* to isolate caching issues; select the **Document** request to inspect the HTML's COOP/COEP/CSP.
2. Inspect **Response Headers** and **Request Headers** on each resource. Record source origin, `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Origin`, and credentials/cookies when sent.
3. Open **Console** and filter for CSP, CORP, COEP, CORS, X-Frame-Options, and Mixed Content notices. Console identifies the **blocking mechanism**, whereas HTTP status alone does not reveal whether the browser rendered or used the resource.
4. Check **Security** to verify HTTPS/secure context and **Application** for cookies, third-party cookie warnings, service workers, and storage.
5. Exercise real user flows: open popups by clicking; embed iframes; load subresources; call `fetch`; inspect `window.crossOriginIsolated` and `window.opener`; verify functional APIs afterward.
6. Compare across target browsers using clean profiles, testing with/without extensions and relevant cookie settings; record exact browser versions and modes.

For CSP, you can deploy `Content-Security-Policy-Report-Only` to observe violations prior to enforcement. Report-only measures impact yet **never proves** the browser blocked anything; test enforced mode once allow-lists are confirmed.

### 9.3. Reading errors accurately

| Symptom | Distinguishing evidence | Where to investigate |
| --- | --- | --- |
| Popup fails to appear | No new request/page; `window.open()` returns null | Popup blocker, missing user activation, `noopener`, JS error. |
| Popup opens yet never calls opener back | Popup loads, `window.opener` is null or closed | Compare COOP on both documents, `rel=noopener`, redirects, `postMessage` flow. |
| Blank iframe despite HTTP 200 | Console cites `frame-ancestors` or X-Frame-Options | Child response, parent `frame-src`, and all ancestor frames. |
| Iframe renders yet DOM read throws `SecurityError` | Child origin differs from parent | SOP working properly; use `postMessage` with source checks if needed. |
| `fetch` fails yet URL opens directly in a tab | Console reports CORS/preflight error | `Origin`, ACAO/ACAC, OPTIONS, credentials mode; do not confuse with auth. |
| CDN images break after enabling COEP | Console cites COEP/CORP while request shows 200 | Add matching CORP on resource server or use CORS mode; review third-party assets. |
| Only fonts or module scripts fail | Request runs in CORS mode or MIME fails | CORS, CSP, MIME, `nosniff`. |
| `crossOriginIsolated === false` despite COOP | Missing/wrong COEP, non-secure context, or Permissions-Policy denial | Live document response, runtime flags, dependencies. |
| Enabling COEP breaks login iframe | COEP applies recursively; third-party cookies dropped | Browser support, IdP headers, adjust integration flow per design. |
| Passes locally, fails in production | TLS termination, CDN/cache/proxy rewriting headers, domain mismatch | Capture final browser response in target environment. |

## 10. Writing browser-level Playwright tests

`MockMvc` and `WebTestClient` confirm **Spring Security emits headers**, yet do not fully simulate SOP, browsing context groups, CORS/CORP/COEP, or browser cookie policies. Cross-origin guarantees should therefore be tested in Chromium and target browser engines.

The snippets below use `@playwright/test` against the hypothetical route fixtures from Section 9. In a real repository, back them with real HTTPS test servers, dummy data, and startup scripts; these are adaptable templates, not tests run against this lesson itself.

### 10.1. Testing whether a popup keeps or loses its opener

```typescript
import { test, expect } from "@playwright/test";

const APP = "https://app.example.test";
const AUTH = "https://auth.example.net";

test("compatible OAuth popup preserves opener", async ({ page }) => {
  // /popup-compatible: COOP same-origin-allow-popups.
  // Auth popup: COOP unsafe-none (or omitted).
  await page.goto(APP + "/popup-compatible");

  const popupPromise = page.waitForEvent("popup");
  await page.getByRole("button", { name: "Open login" }).click();
  const popup = await popupPromise;
  await popup.waitForLoadState("domcontentloaded");

  expect(new URL(popup.url()).origin).toBe(AUTH);
  const hasOpener = await popup.evaluate(() => window.opener !== null);
  expect(hasOpener).toBe(true);
});

test("COOP same-origin severs cross-origin popup link", async ({ page }) => {
  // /isolated/popup-test: COOP same-origin; auth popup: unsafe-none.
  await page.goto(APP + "/isolated/popup-test");

  const popupPromise = page.waitForEvent("popup");
  await page.getByRole("button", { name: "Open external window" }).click();
  const popup = await popupPromise;
  await popup.waitForLoadState("domcontentloaded");

  expect(new URL(popup.url()).origin).toBe(AUTH);
  expect(await popup.evaluate(() => window.opener === null)).toBe(true);
});
```

Never use Playwright's `popup.opener()` as sole proof that JavaScript inside the new window still holds `window.opener`; Playwright can track automation parent metadata even after COOP severs the JS link. Verify directly via `popup.evaluate(() => window.opener ...)` and real callback behavior.

If the popup redirects across origins, wait for the **final target page** and verify the callback origin. Never declare a flow working merely because the `popup` event fired.

### 10.2. Testing headers and `crossOriginIsolated` state

```typescript
import { test, expect } from "@playwright/test";

const APP = "https://app.example.test";

test("isolated page has matching headers and runtime state", async ({ page }) => {
  const response = await page.goto(APP + "/isolated/status");
  expect(response).not.toBeNull();

  const headers = response!.headers();
  expect(headers["cross-origin-opener-policy"]).toBe("same-origin");
  expect(headers["cross-origin-embedder-policy"]).toBe("require-corp");

  const state = await page.evaluate(() => ({
    secureContext: window.isSecureContext,
    isolated: window.crossOriginIsolated,
  }));
  expect(state).toEqual({ secureContext: true, isolated: true });
});
```

This expectation holds only when the fixture satisfies HTTPS, Permissions Policy, live response headers, and browser support. If using `COEP: credentialless`, update the header assertion and test its impact on `no-cors` requests.

### 10.3. Testing an iframe loads yet stays unreadable cross-origin

```typescript
import { test, expect } from "@playwright/test";

const APP = "https://app.example.test";

test("partner frame renders yet SOP blocks DOM reads", async ({ page }) => {
  // /embed-demo allows widget in frame-src; widget allows frame-ancestors.
  await page.goto(APP + "/embed-demo");

  const widget = page.frameLocator("#partner-report");
  await expect(widget.getByText("Partner report")).toBeVisible();

  const denied = await page.locator("#partner-report").evaluate((element) => {
    const frame = element as HTMLIFrameElement;
    try {
      void frame.contentWindow!.document.body;
      return false;
    } catch (error) {
      return error instanceof DOMException && error.name === "SecurityError";
    }
  });

  expect(denied).toBe(true);
});
```

The fixture precondition here is a **cross-origin** iframe that actually loads. When testing blocked embeddings, write a dedicated test for the block—never cite a DOM-access error as proof the iframe loaded.

### 10.4. Testing a resource blocked despite server HTTP 200

Suppose `/isolated/corp-test` embeds `<img id="blocked-image">` from a CDN returning HTTP 200 **without CORP**, while the top-level document enforces `COEP: require-corp` and CSP `img-src` allows the URL:

```typescript
import { test, expect } from "@playwright/test";

const APP = "https://app.example.test";

test("COEP blocks no-cors image missing CORP", async ({ page }) => {
  const diagnostics: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") diagnostics.push(message.text());
  });
  page.on("requestfailed", (request) => {
    diagnostics.push("failed: " + request.url());
  });

  await page.goto(APP + "/isolated/corp-test");

  const image = page.locator("#blocked-image");
  await expect.poll(async () =>
    image.evaluate((element) => (element as HTMLImageElement).complete)
  ).toBe(true);

  expect(await image.evaluate(
    (element) => (element as HTMLImageElement).naturalWidth
  )).toBe(0);

  // Save diagnostics into test reports on failure when debugging.
});
```

Never assert exact console error strings, as wording and event timing vary across engines and versions. Assert the **end behavior** (image failed to load) and retain logs for diagnosis. Pair this with a positive control adding valid CORP to the image and asserting `naturalWidth > 0` under the exact same CSP/COEP.

### 10.5. Rules to avoid misleading test conclusions

- **Header unit/integration** tests prove server config, not browser enforcement.
- **HTTP status 200** proves server response, not DOM usability.
- **Visible iframe** does not grant parent scripts DOM read access.
- **Popup event firing** does not prove `window.opener` or callbacks still work.
- **Cookie on a network request** does not prove the browser accepts `Set-Cookie` in a third-party context.
- **`crossOriginIsolated`** must be measured on the live document in a browser to verify headers and policies took effect.

## 11. Release test scenarios to include

| ID | Scenario | Steps | What to verify |
| --- | --- | --- | --- |
| B01 | Popup opens on click | Click button opening IdP via `window.open` | Popup opens at expected origin. |
| B02 | Script-initiated popup | Attempt open without user activation | Verify fallback UX if blocked; do not expect identical behavior across engines. |
| B03 | Strict COOP | `same-origin` page opens cross-origin popup | Opener link severed per policy. |
| B04 | Compatible COOP | `same-origin-allow-popups` opens `unsafe-none` popup | Opener-based callbacks/messaging still function if required. |
| B05 | Untrusted popup | Open `target=_blank` with `rel=noopener` | Popup cannot script back to opener. |
| B06 | Parent blocks frame | `frame-src` disallows frame URL | Browser refuses load/render; Console logs policy notice. |
| B07 | Child blocks frame | Child sends `frame-ancestors 'none'` or XFO DENY | Browser blocks embedding despite parent `frame-src`. |
| B08 | Frame loads | Both sides permit embedding | Frame renders, yet cross-origin DOM reads still throw. |
| B09 | Frame sandbox | Exercise scripts, forms, popups, top-navigation | Only sandbox-permitted capabilities succeed. |
| B10 | Frame login | Inspect cookies in third-party context | Separate cookie blocks, auth, XFO, CSP, and COEP. |
| B11 | CORS fetch | Call API with/without ACAO, preflight, credentials | JS reads only when CORS permits; server still checks authorization. |
| B12 | CORP | Load cross-origin `no-cors` image with `same-origin` vs. `cross-origin` | Loading and usability differences in browser. |
| B13 | COEP `require-corp` | Enable COEP and load external assets | Opt-out assets blocked; opted-in assets load. |
| B14 | COEP `credentialless` | Load cookie-dependent asset | Observe cookies omitted on `no-cors` and functional impact. |
| B15 | Cross-origin isolation | COOP + COEP + secure context + Permissions Policy | `window.crossOriginIsolated` matches expectation. |
| B16 | Production proxy/CDN | Inspect live response after TLS termination and caching | Headers consistent—never duplicated, mis-scoped, or stripped. |

Include **negative scenarios** explicitly. A test proving popups or iframes load never proves your app resists clickjacking, XS-Leaks, or `postMessage` data leaks.

## 12. Root-cause workflow when a page or resource is blocked

```mermaid
flowchart TD
    A["Popup, iframe, or resource fails"] --> B{"Actual request in Network?"}
    B -- "No" --> C["Check popup blocker, parent CSP, event handler, URL"]
    B -- "Yes" --> D{"Did HTTP response reach browser?"}
    D -- "No" --> E["Check DNS/TLS, preflight, network, redirects, auth"]
    D -- "Yes" --> F{"Which block does Console report?"}
    F -- "frame-src / frame-ancestors / XFO" --> G["Compare parent CSP and child headers"]
    F -- "CORS" --> H["Check Origin, mode, ACAO, ACAC, preflight"]
    F -- "CORP / COEP" --> I["Check resource CORP, document COEP, mode"]
    F -- "MIME / mixed content" --> J["Check Content-Type, nosniff, HTTPS, URL"]
    F -- "Unclear" --> K{"Loaded yet JS/UX broken?"}
    K -- "Popup callback" --> L["Check COOP, window.opener, postMessage"]
    K -- "Iframe DOM" --> M["Check SOP, sandbox, origin, postMessage"]
    K -- "API/session" --> N["Check auth, SameSite cookie, CSRF, Permissions Policy"]
```

These branches guide diagnosis rather than replacing thorough investigation. One request can hit **multiple** policies simultaneously—fixing the first layer merely reveals the second. Document headers, origins, and observed behavior for every scenario before loosening any security policy.

## 13. Principles for real production systems

1. **Map trust boundaries before enabling headers:** which origins are first-party, which subdomains share a site, and which partners may embed or open popups?
2. **Separate route requirements:** pages using `SharedArrayBuffer` need strict COOP/COEP; OAuth popup pages may need opener retention; APIs and CDNs need CORS/CORP matched to asset type.
3. **Keep clickjacking protection on by default:** when embedding is required, open scope strictly on the necessary endpoint and align `frame-ancestors`/XFO after review.
4. **Never use CORS as authorization:** Spring Security must still enforce identity, permissions, and CSRF whenever credentials are sent automatically; CORS governs only browser read access.
5. **Measure live browser behavior:** test popup callbacks, iframe DOM access, CORS fetches, asset rendering, and `crossOriginIsolated` in real browsers alongside header unit tests.
6. **Audit your dependency ecosystem:** CDNs, payment providers, OAuth IdPs, analytics, fonts, and third-party widgets may lack CORP/COEP or impose cookie constraints.
7. **Never widen allow-lists just to silence errors:** if a policy legitimately blocks a resource, consider proxying the asset cleanly, redesigning the integration, or splitting routes.

What matters most when testing popups, embedded resources, and cross-origin isolation is recording **both header configuration and browser runtime outcomes**. Syntactically valid headers do not guarantee desired functionality; conversely, a visible iframe never proves origin boundaries are safe.

### References

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring CSP, X-Frame-Options, and defense headers.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): equivalent configuration for WebFlux.
- [Spring Security — HeadersConfigurer API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/HeadersConfigurer.html): Java DSL API for COOP, COEP, CORP, and CSP.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): popup/opener relationships and browsing context groups.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): `require-corp`, `credentialless`, and resource loading rules.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): `no-cors` loading scopes.
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): verifying isolation state at runtime.
- [MDN — CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src) and [CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): distinguishing parent vs. child framing policies.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): cross-origin response read permissions.
- [Playwright — Page API](https://playwright.dev/docs/api/class-page): popup events, console listeners, requests, and browser test utilities.
