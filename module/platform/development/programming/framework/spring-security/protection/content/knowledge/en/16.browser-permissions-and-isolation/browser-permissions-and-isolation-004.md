# Cross-Origin-Opener-Policy and Window Relationships

## 1. Why Is a Relationship Between Two Web Windows a Security Concern?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. In the **Browser Permissions and Isolation** chapter, the **`Cross-Origin-Opener-Policy` (COOP)** header controls **the relationship between a top-level document and other windows/tabs**, especially when using `window.open()`, links opening new tabs, or cross-origin navigations.

Consider a financial application at `https://app.example.com`:

1. The user opens their account page.
2. The page calls `window.open("https://login.partner.example/authorize")` to open a login popup.
3. The popup redirects across multiple websites and returns to a callback page.
4. After authentication, the application may need to receive a signal from the popup to complete the flow.

In another feature, the user clicks a link leading to an untrusted website. If the new window keeps a relationship with the window that opened it, JavaScript in the new window may retain limited capabilities to interact with the original window, even across different origins. For instance, certain cases can navigate the opener window to a phishing page (*reverse tabnabbing*), or exploit observable differences across window references (*cross-site leaks*, commonly called XS-Leaks).

**COOP lets a document specify how isolated it should be from top-level windows of other origins**, reducing the ability of untrusted external pages holding a window relationship to observe or manipulate the opener unexpectedly.

Example:

```http
Cross-Origin-Opener-Policy: same-origin
```

This is a **response header** sent by the server for the document, not a request header. Browsers supporting COOP use the header when creating or navigating **top-level browsing contexts** to decide window relationships and *browsing context group* partitioning.

### Lesson Objectives

Learners will be able to:

- Explain COOP, `window.opener`, and *browsing context group* (BCG) without confusing them with SOP, CORS, or CSP.
- Compare `unsafe-none`, `same-origin`, and `same-origin-allow-popups`.
- Assess why login/payment popups can break when tightening COOP.
- Design per-endpoint policies on **Spring Security Servlet** and **Reactive/WebFlux**.
- Test opener relationships in the browser, verify security headers, and resolve conflicts across gateways/CDNs.

## 2. What COOP Controls: Browsing Context Groups and Opener

A page can open another window using:

```javascript
const popup = window.open(
  "https://login.partner.example/authorize",
  "_blank",
  "width=520,height=640"
);
```

In permitted contexts, the new window may have a `window.opener` property pointing back to the window that opened it, and the original window may hold a `WindowProxy` returned by `window.open()`. This is a **relationship between two top-level windows**, not unrestricted DOM access.

The **Same-Origin Policy (SOP)** still restricts reading/writing the DOM and data of a cross-origin window. However, SOP does not make every cross-origin interaction between windows impossible: certain properties/methods, navigation operations, and `postMessage` are allowed depending on applicable rules.

COOP adds a boundary: the browser can place a window into a **different browsing context group** if the documents' policies are incompatible with sharing a group. When separated into different groups, **the opener relationship can be severed**, preventing cross-origin windows from keeping interaction channels built on window references.

```mermaid
flowchart TD
    A["Window A: app.example.com"] --> B["A opens popup B"]
    B --> C["Browser inspects origins and<br/>COOP of the documents"]
    C --> D{"Do policies allow sharing<br/>the same browsing context group?"}
    D -- "Yes" --> E["May maintain opener /<br/>WindowProxy reference"]
    D -- "No" --> F["Switch browsing context group<br/>and sever window relationship"]
    E --> G["Still subject to Same-Origin Policy,<br/>postMessage checks, and other controls"]
    F --> H["No opener channel left<br/>via the old reference"]
```

**COOP is not an absolute sandbox.** It does not block every communication channel between websites, does not eliminate XSS on its own, and does not decide whether the backend returns data to unauthorized callers. It is a mitigation layer **specifically governing relationships between windows**.

### When Does a `WindowProxy` Reference Appear "Closed"?

When COOP forces a popup into a different group, code on the opener side sometimes sees:

```javascript
const popup = window.open("https://other.example.net/");
console.log(popup?.closed); // May be true because COOP isolated the group
```

`closed === true` **does not necessarily prove the user closed the window**; it may indicate the window reference was severed by COOP. Inspect headers and browser behavior rather than relying solely on `closed` to conclude a popup was blocked or closed itself.

## 3. Primary Values and Their Meanings

COOP is typically configured using one of three values:

| Value | Practical meaning | When to consider |
| --- | --- | --- |
| `unsafe-none` | Does not require additional COOP isolation like `same-origin`. This is the state commonly applied when no COOP is enforced. | Legacy flows needing opener interaction; evaluate risks before using. |
| `same-origin` | Requires isolating the document from top-level documents with incompatible origin/COOP, typically severing relationships with cross-origin popups. | Default for sensitive areas that do not need cross-origin opener retention. |
| `same-origin-allow-popups` | Aims to preserve isolation for the document while allowing an exception for certain popups opened to documents with COOP `unsafe-none`. | Some OAuth, login, or payment flows requiring references to cross-origin popups. |

Examples:

```http
Cross-Origin-Opener-Policy: unsafe-none
```

```http
Cross-Origin-Opener-Policy: same-origin
```

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

**Do not read `same-origin-allow-popups` as "allow all popups and access any DOM".** Even when an opener relationship is retained, SOP still applies; the app's JavaScript cannot arbitrarily read the DOM of a cross-origin login page. This exception only changes the condition for keeping the window relationship in compatible cases.

### Are There Other Extended Values?

Newer specifications/browsers may introduce values such as `noopener` or new mechanisms to constrain popup behavior. **Support and exact semantics must be verified per browser version.** This lesson focuses on the three common values above for testable policy design; do not treat a newer value as a widely supported replacement until verified with target clients.

### Is Missing the Header Safe by Default?

Omitting COOP does not mean same-origin scripts automatically gain permission to read cross-origin data; SOP still stands. However, without COOP, the application **does not request the extra `same-origin` window-group isolation**, leaving potentially unwanted opener relationships intact. That is why the header is commonly recommended as part of defense in depth for sensitive pages.

## 4. Window Relationship Matrix

Consider page A at `https://app.example.com` calling `window.open()` to open page B. The table below describes **conceptual expectations in modern COOP-supporting browsers**, not a substitute for actual browser/version testing.

| A's COOP | Page B | B's COOP | Expected opener relationship |
| --- | --- | --- | --- |
| `unsafe-none` | Cross-origin | `unsafe-none` | May retain window reference, still bound by SOP. |
| `same-origin` | Cross-origin | `unsafe-none` | Group split; opener reference is typically severed. |
| `same-origin` | Same-origin | `same-origin` | May remain in a compatible group and retain the relationship. |
| `same-origin-allow-popups` | Cross-origin | `unsafe-none` | Exception case may retain opener relationship to complete popup flow. |
| `same-origin-allow-popups` | Cross-origin | `same-origin` | Not kept by default; group may split due to B's policy. |
| `unsafe-none` | Cross-origin | `same-origin` | B can isolate its own group and sever opener. |

**Policies on both sides must be considered.** Inspecting `Cross-Origin-Opener-Policy` on page A alone is insufficient; the popup's response, redirects, and final landing page can also affect whether the relationship survives.

If A sets `same-origin-allow-popups` but B emits `same-origin`, B's own isolation requirement can still break communication via `window.opener`. Conversely, do not rely on a single older browser's behavior to assume all browsers behave identically.

## 5. Distinguishing COOP from Link `noopener` Attributes

Another defense against unwanted opener relationships is **never creating the relationship** when opening external links:

```html
<a
  href="https://docs.partner.example"
  target="_blank"
  rel="noopener noreferrer">
  Open partner documentation in a new tab
</a>
```

- `rel="noopener"` requests not passing `window.opener` to the destination document where applicable.
- `rel="noreferrer"` additionally prevents sending `Referer` during navigation, and has the `noopener` effect in supporting contexts.
- Modern browsers generally default to `noopener` for `target="_blank"` on links, though you should not blindly rely on this if supporting older clients.

With JavaScript:

```javascript
// Use when communication via window.opener is not needed.
window.open(
  "https://docs.partner.example",
  "_blank",
  "noopener"
);
```

**When to use which mechanism?**

| Need | Approach |
| --- | --- |
| Opening an external site solely for the user to read content | Use `noopener` on links/`window.open`; consider `noreferrer` if hiding the source URL. |
| Isolating an entire sensitive page from cross-origin windows | Send COOP `same-origin` on the top-level document. |
| A popup login flow that genuinely requires `window.opener` | Evaluate COOP `same-origin-allow-popups` on the **page opening the popup**; test thoroughly. |
| Sending verified messages between two origins | Use `postMessage` with origin/source checks, or a secure callback/server-side flow. |

`noopener` on a link is a **decision for a specific open action**; COOP is a **policy on the top-level document** affecting window relationships more broadly across navigations. The two mechanisms complement each other.

## 6. COOP and `window.opener` Safety

Suppose an external page retains `window.opener`. SOP prevents arbitrarily reading `document.body` across origins, yet the opener relationship has historically been a surface for actions such as navigating the window that opened it.

Simulated risk example, not targeting any real site:

```javascript
// Simulated snippet illustrating dangerous behavior of an external page.
// Do not run against real user windows.
if (window.opener) {
  window.opener.location = "https://untrusted.example.net/fake-login";
}
```

Depending on policies, browsers, and actual window relationships, opener interactions may be restricted or blocked. The purpose of the example is to understand the risk of **an external window attempting to navigate its opener**, not to claim every client permits that operation.

For pages with COOP `same-origin`, supporting browsers can place cross-origin popups into a different BCG, reducing the risk of such interactions. Adding `noopener` on outbound links that do not need communication is simple, easy to explain, and easy to test.

**COOP does not eliminate the need for XSS protection.** If malicious script already executes within the sensitive origin itself, COOP does not make that script safe. You must still apply proper CSP, dependency controls, input/output handling, and backend authorization.

## 7. Real-World Scenarios: OAuth, SSO, and Payment Popups

A common deployment mistake is turning on:

```http
Cross-Origin-Opener-Policy: same-origin
```

across every response, then noticing OAuth or payment popups behave differently than before. The UI still opens, yet:

- `window.opener` inside the popup may be `null`.
- Opener code holding `WindowProxy` can no longer communicate as before.
- The callback page cannot deliver results via `window.opener.postMessage(...)`.
- Scripts polling the popup may observe `closed === true` even though the user has not closed the popup.

The cause may be **COOP splitting the browsing context group between the app page and the cross-origin login/payment page**.

### 7.1. Scoping Policy by Function Instead of Removing COOP Site-Wide

A sample design could be:

| Page group | Initial recommended COOP | What to verify |
| --- | --- | --- |
| `/account/**`, `/admin/**` without external popups | `same-origin` | No integration flows depend on cross-origin opener. |
| Regular `/app/**` | `same-origin` | Check navigations and new tabs. |
| `/auth/popup-launcher` opening OAuth popup needing opener communication | `same-origin-allow-popups`, **only when proven necessary** | Actual policies of the IdP, callback, and post-redirect opener relationship. |
| `/billing/popup-launcher` for similar payment flows | May require an individually reviewed exception | Provider flow, sandbox, popup/redirect, and transaction verification. |

**Key point:** the page acting as the **opener** itself must have the right policy at the moment the popup is opened. Lowering COOP only on the callback URL, while the main page still uses `same-origin` and already severed the opener, usually **cannot restore the lost reference**.

If feasible, a **top-level redirect** flow or a communication mechanism not needing `window.opener` can reduce dependence on COOP exceptions. Do not widen `unsafe-none` across the whole system just because one legacy SDK asks for it.

### 7.2. `postMessage` Does Not Exempt Origin Validation

When an application must receive popup outcomes via `postMessage`, always verify:

- Does `event.origin` match an approved origin?
- Does `event.source` match the expected popup window when verifiable?
- Does the payload conform to the expected schema and transaction flow?
- Are `state`, CSRF protection, PKCE, and backend OAuth checks still enforced?

Opener-side example, assuming the server properly set up the OAuth flow and the message **only signals completion** without carrying an access token:

```javascript
let authPopup = null;

document.getElementById("loginPopup").addEventListener("click", () => {
  authPopup = window.open(
    "/auth/start",
    "oauthPopup",
    "width=540,height=680"
  );
});

window.addEventListener("message", event => {
  if (event.origin !== "https://app.example.com") return;
  if (!authPopup || event.source !== authPopup) return;
  if (!event.data || event.data.type !== "oauth-complete") return;

  // Fetch updated session state from the backend; do not trust popup payload
  // to grant privileges or store tokens directly.
  window.location.assign("/account");
});
```

On the **application's same-origin callback**, after the backend has securely processed the OAuth result, a minimal notification can be sent:

```javascript
if (window.opener && !window.opener.closed) {
  window.opener.postMessage(
    { type: "oauth-complete" },
    "https://app.example.com"
  );
}
window.close();
```

The snippet above **is not a complete OAuth implementation**; it only illustrates the post-authentication signal channel. Never pass access tokens or secrets via `postMessage`, never use `targetOrigin: "*"` for sensitive messages, and never treat receiving the event as proof the user is logged in. If COOP, `noopener`, or browser policy severs the opener, design a **fallback flow** rather than trying to bypass the boundary in JavaScript.

### 7.3. Session and Popup Lessons

Even when `same-origin-allow-popups` preserves the opener relationship, a popup can still fail due to `SameSite` cookies, third-party cookie blocking, identity provider redirects, `Content-Security-Policy`, or CSRF/`state` errors. Always distinguish **window-relationship failures** from **authentication failures** before adjusting headers.

## 8. COOP and Cross-Origin Isolation: Why Is COEP Needed?

COOP deals with partitioning top-level windows. A closely related concept is **cross-origin isolation**, required by certain APIs needing strong isolation such as `SharedArrayBuffer` in supporting browsers.

A common configuration to achieve cross-origin isolation includes:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

The two policies address different axes:

- **COOP `same-origin`:** isolates top-level window relationships from incompatible documents.
- **COEP `require-corp`:** requires cross-origin resources/embedded content to satisfy corresponding resource-sharing rules, such as CORS or CORP where applicable.

Another COEP option such as `credentialless` exists in supporting browsers; compatibility and effects on cookies/resources must be evaluated separately.

**COOP `same-origin` alone does not guarantee `crossOriginIsolated === true`.** COEP and applicable browser/context requirements must also be met. Moreover, achieving cross-origin isolated state **does not remove** the need for CSRF protection, authentication/authorization, and CSP against XSS.

In DevTools:

```javascript
console.log("crossOriginIsolated:", window.crossOriginIsolated);
```

`true` is a useful signal when checking isolation criteria; `false` may stem from COEP, COOP, ancestor policies, or environment conditions. Do not rely on a single flag alone to diagnose root cause.

### How Do CORS, CORP, COEP, COOP, and CSP Differ?

| Mechanism | Primary protection or control | Does not replace |
| --- | --- | --- |
| `Cross-Origin-Opener-Policy` | Relationships between top-level windows / BCG | CORS, request protection, and backend authorization. |
| `Cross-Origin-Embedder-Policy` | Conditions for embedding/loading cross-origin resources within COEP scope | Popup/opener policy if COOP is missing. |
| `Cross-Origin-Resource-Policy` | Which parties may embed/load a resource in applicable contexts | Opener DOM policy. |
| CORS | Cross-origin JavaScript ability to read responses under CORS | BCG, `window.opener` privileges. |
| CSP `frame-ancestors` | Which pages may embed a document | Relationships between top-level popups/tabs. |
| CSP `frame-src` | Which sources a parent page may load iframes from | Window opener relationships. |
| `Permissions-Policy` | Where browser features such as camera/microphone may be used | Opener isolation. |

**Do not confuse opening a cross-origin popup with embedding a cross-origin iframe.** COOP directly concerns top-level window relationships; `frame-ancestors` controls who may place a document inside an iframe/frame.

## 9. Spring Security Servlet: Default Policy and Narrow Exceptions

In Servlet applications, `HttpSecurity` and `SecurityFilterChain` configure security headers on responses. Depending on the Spring Security version, a dedicated DSL/header writer for COOP may be available. To keep the intent clear and avoid version-specific enum dependencies, these examples use `StaticHeadersWriter` with a fixed header value.

### 9.1. One Policy Application-Wide

If the application **has no** popups needing to keep relationships with external origins, start with:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }
}
```

Expected response:

```http
Cross-Origin-Opener-Policy: same-origin
```

`authenticated()` is only an illustrative rule; a real application must configure login flows, authorization, and public endpoints. **COOP does not block access to URLs on its own** and does not replace authentication or CSRF protection.

### 9.2. Isolating a Launcher Page Using an OAuth Popup

If the application has verified that `/auth/popup-launcher` needs to open and communicate with a cross-origin popup, declare a dedicated chain. **This is an alternative** to the single-chain configuration above; do not register both examples simultaneously.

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
public class ScopedCoopSecurityConfig {

    @Bean
    @Order(1)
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
    @Order(2)
    SecurityFilterChain remainingPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }
}
```

Design explanation:

1. `securityMatcher` selects **the chain that writes COOP**, whereas `requestMatchers` inside `authorizeHttpRequests` only governs access permissions.
2. `@Order(1)` places the specific launcher route ahead of the remaining chain.
3. `same-origin-allow-popups` is emitted only on the page **actually acting as opener**. Do not widen `/account/**` or `/admin/**` without need.
4. `permitAll()` on the launcher is only an example for a login-initiation page; callback endpoints, `state`, PKCE, and backend authentication must still be validated properly.
5. If a different page actually calls `window.open()`, it may still carry `same-origin` from the default chain. **You cannot fix the error by loosening only the launcher if the flow does not use that launcher as the opener.**

**Do not use `headers(headers -> headers.disable())`** to fix a popup: that disables many other security headers. Also avoid adding a second `StaticHeadersWriter` if COOP is already emitted by a DSL or proxy; verify responses contain no conflicting COOP values.

## 10. Spring Security Reactive / WebFlux

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and corresponding header writers. Fixed response headers can be declared using `StaticServerHttpHeadersWriter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }
}
```

### Per-Path Exceptions for WebFlux

The pattern below mirrors the intent of the two Servlet chains, using `PathPatternParserServerWebExchangeMatcher`:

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
public class ScopedReactiveCoopConfig {

    @Bean
    @Order(1)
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
    @Order(2)
    SecurityWebFilterChain remainingPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin")))
            .build();
    }
}
```

From the browser's perspective, COOP's meaning is **identical** for Servlet and Reactive applications. What differs is the Spring Security DSL and matchers. In real projects, check your Spring Security version to choose supported DSL/header writers; `StaticHeadersWriter`/`StaticServerHttpHeadersWriter` are a direct way to express headers, not a mandate to use static writers in every app.

## 11. Browser Experiment: `window.open` and `opener`

To test COOP, set up **two origins under your control**:

- `http://localhost:8080` — Spring Boot application, opener page.
- `http://localhost:9090` — test server hosting a cross-origin popup document.

Browsers treat URLs with different ports as **different origins**. This experiment focuses on window relationships and **does not fully simulate cross-site cookies**, since two ports on `localhost` may still be considered same-site.

### 11.1. Opener Page on 8080

Create an HTML route `/lab/opener` with the content:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>COOP opener lab</title>
</head>
<body>
  <h1>Testing Popup Relationships</h1>
  <button type="button" id="open">Open cross-origin popup</button>
  <button type="button" id="check">Check popup reference</button>
  <pre id="result"></pre>

  <script>
    let popupRef = null;

    document.getElementById("open").addEventListener("click", () => {
      popupRef = window.open(
        "http://localhost:9090/popup.html",
        "_blank",
        "width=500,height=430"
      );
      document.getElementById("result").textContent =
        popupRef ? "window.open returned a reference" :
                   "Popup may have been blocked";
    });

    document.getElementById("check").addEventListener("click", () => {
      document.getElementById("result").textContent =
        popupRef ? "popupRef.closed = " + popupRef.closed :
                   "No popup reference";
    });
  </script>
</body>
</html>
```

**Note:** call `window.open()` inside a real user click handler to reduce the chance of popup blockers triggering. `window.open()` may return `null` because the popup was blocked or due to options that do not return a reference; that does not mean COOP itself blocked opening the popup.

### 11.2. Popup Page on 9090

Serve `/popup.html` from server 9090:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>COOP popup lab</title>
</head>
<body>
  <h1>Popup from Origin 9090</h1>
  <pre id="status"></pre>
  <script>
    document.getElementById("status").textContent =
      "window.opener === null: " + (window.opener === null);
  </script>
</body>
</html>
```

In the first experiment, popup 9090 **sends no COOP of its own**, so the effective behavior generally corresponds to `unsafe-none`. Change only the `/lab/opener` response header and compare:

| Opener 8080 response | Popup 9090 response | Expected observation |
| --- | --- | --- |
| `Cross-Origin-Opener-Policy: unsafe-none` | No COOP / `unsafe-none` | May retain `window.opener`, though cross-origin DOM access remains restricted by SOP. |
| `Cross-Origin-Opener-Policy: same-origin` | No COOP / `unsafe-none` | Relationship may be severed; `window.opener` in the popup is `null`. |
| `Cross-Origin-Opener-Policy: same-origin-allow-popups` | No COOP / `unsafe-none` | Exception allows keeping opener in compatible scenarios. |
| `same-origin-allow-popups` on opener | `same-origin` on popup | Opener is not kept by default; the popup's policy may force separation. |

This is an **expected matrix under the COOP model**, not measured data from a live environment. If an experiment differs from prediction, verify response headers and browser/version before drawing conclusions.

### 11.3. Testing a Same-Origin Window

Create another popup at `http://localhost:8080/lab/child` returning `COOP: same-origin`. When the opener also uses `same-origin`, two same-origin documents with compatible COOP can maintain their window relationship. Compare against the popup on 9090 to see **origin + policy** acting together.

### 11.4. What Should Be Checked in DevTools?

1. Open `/lab/opener` and verify `Cross-Origin-Opener-Policy` under **Network → Response Headers**.
2. Click the open-popup button, check the popup's **Network** panel, and inspect COOP on the **final document response**, including after redirects.
3. Observe `window.opener === null` inside the popup and `popupRef.closed` in the opener.
4. Check the **Console** if code attempts to access cross-origin properties disallowed by SOP.
5. Test across the product's target browsers and record versions; COOP may behave differently in older environments.

When checking COEP-related isolation state, open DevTools on the page and inspect:

```javascript
console.log(document.location.origin);
console.log(window.crossOriginIsolated);
```

Do not infer `crossOriginIsolated` from COOP alone: without COEP and related conditions, the flag can remain `false` even while COOP is properly severing openers.

## 12. Testing HTTP Headers with MockMvc and WebTestClient

HTTP tests catch misconfigured matchers, but **do not create two real browsing context groups**. Pair them with browser experiments or automated E2E tests.

### 12.1. Servlet — MockMvc

Assume handlers `/auth/popup-launcher` and `/account/security` return `200 OK` for matching fixtures:

```java
mockMvc.perform(get("/auth/popup-launcher"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups"));

mockMvc.perform(get("/account/security").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"));
```

This is an illustrative test body requiring `MockMvc`, controllers/handlers, and static imports from `MockMvcRequestBuilders`, `SecurityMockMvcRequestPostProcessors`, and `MockMvcResultMatchers`. If the launcher has different authentication rules, adjust the fixture to match the real design.

### 12.2. Reactive — WebTestClient

```java
webTestClient.get().uri("/auth/popup-launcher")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/account/security")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`.

### 12.3. Inspecting Live Responses Directly

```bash
curl -i https://app.example.com/auth/popup-launcher
curl -i https://app.example.com/account/security
```

`curl` observes HTTP headers; **it cannot prove whether `window.opener` is preserved or severed**. If an unauthenticated request returns `302` or `401`, inspect the actual HTML response that users load. COOP can also be affected by subsequent navigations/redirects inside the popup.

### 12.4. Automated E2E Browser Testing

Playwright can open real popups to verify window relationships. TypeScript example for the lab environment, with both 8080/9090 servers running:

```typescript
import { test, expect } from "@playwright/test";

test("same-origin COOP isolates cross-origin popup", async ({ page }) => {
  await page.goto("http://localhost:8080/lab/opener");

  const popupEvent = page.waitForEvent("popup");
  await page.locator("#open").click();
  const popup = await popupEvent;
  await popup.waitForLoadState("load");

  const hasNoOpener = await popup.evaluate(
    () => window.opener === null
  );
  expect(hasNoOpener).toBe(true);
});
```

This test only applies when `/lab/opener` returns `Cross-Origin-Opener-Policy: same-origin` and the cross-origin popup does not emit a compatible COOP. With `same-origin-allow-popups`, you can create a variant expecting `hasNoOpener === false` when the popup is configured with `unsafe-none`.

**Do not evaluate COOP from a negative test alone.** If the popup was blocked by a popup blocker, URL 9090 failed, or the response was not served, the test can produce misleading results. Confirm **the popup actually opened and the child page loaded** before evaluating `opener`.

## 13. Diagnosing Common Deployment Errors

| Symptom | Possibilities to investigate | Resolution approach |
| --- | --- | --- |
| OAuth popup opens, but callback cannot talk to main tab | COOP `same-origin` severed opener; callback/popup has incompatible COOP | Inspect headers on the page actually opening the popup and on the final page; consider a narrow exception or redirect flow without opener. |
| `window.opener` is `null` even without COOP | `noopener`, `rel="noreferrer"`, browser default for `target="_blank"` | Check how the window is opened before changing headers. |
| `popupRef.closed` is `true` while popup is still visible | Reference severed by COOP | Do not rely solely on `closed`; inspect COOP on both responses. |
| Works on localhost but fails in production | Origin/HTTPS, redirects, proxy/CDN, IdP policy, or browser differences | Compare final responses on the real domain, browser environment, SOP, and opener. |
| System needs `SharedArrayBuffer`, yet `crossOriginIsolated` stays false | Missing COEP or other isolation conditions | Check COOP **and COEP**, embedded resources, browser/context configuration. |
| Video iframe breaks after adding COOP | Likely COEP/CSP/other frame permissions, not COOP alone | Check CSP `frame-src`, XFO/`frame-ancestors`, COEP/CORP, and console. |
| MockMvc test passes, browser still keeps unintended opener | Actual proxy header differs; chain mismatch; unsupported browser | Read final response, check browser compatibility and the exact opener page. |
| Enabled `same-origin-allow-popups`, yet popup still loses opener | Popup itself emits `same-origin` or redirect changes policy; `noopener` attribute | Trace the entire flow instead of loosening policy blindly. |

### COOP and CSP Can Have Conflicting Integration Assumptions

A document can simultaneously carry:

```http
Cross-Origin-Opener-Policy: same-origin
Content-Security-Policy: frame-ancestors 'none'
Referrer-Policy: strict-origin-when-cross-origin
```

These three headers solve **three distinct problems**: popup/top-level relationships, who may embed the document in an iframe, and source URL metadata sent on navigation. You cannot "fix an OAuth popup" by deleting `frame-ancestors`, nor should you drop `Referrer-Policy` simply because two windows cannot communicate.

### Reverse Proxies and Multi-Layer Configurations

Gateways, CDNs, or web servers can emit an additional `Cross-Origin-Opener-Policy` or overwrite the application's value. Duplicate, conflicting, or misplaced headers make browser behavior unpredictable. Designate **one authoritative layer to emit the header** per designed scope, checking `200`, redirect, and error responses.

If an application uses both Spring Security configuration and proxy rules, explicitly agree on **which layer is the source of truth**. Never infer final responses solely from Java unit tests.

## 14. Safe COOP Rollout Process

A practical rollout sequence:

1. **Inventory window relationships:** find `window.open()`, `target="_blank"`, `window.opener`, `postMessage`, and login/payment SDKs; identify which pages truly depend on popups.
2. **Assess necessity:** if a new tab merely opens external docs, use `noopener`; if a popup must exchange outcomes, explicitly document protocol, origin, and authentication flow.
3. **Classify routes:** default to `same-origin` for pages needing isolation; grant `same-origin-allow-popups` only for approved opener pages.
4. **Design safe callbacks:** validate `event.origin`, `event.source`, `state`/PKCE, and backend permissions; never pass credentials through ad-hoc messages.
5. **Test policies in browsers:** measure `window.opener`, `WindowProxy.closed`, behavior across redirects, and client support; do not stop at header checks.
6. **Check COEP/CORP if high isolation is needed:** do not equate enabling `same-origin` with achieving cross-origin isolation.
7. **Verify behind proxy/CDN:** confirm headers on final responses, especially launcher, callback, error, and static HTML routes.
8. **Monitor and narrow exceptions:** assign owners, regression tests, and criteria for removing opener dependencies.

### Minimum Acceptance Checklist

| Case | Acceptance criteria |
| --- | --- |
| Account/admin pages | Have `COOP: same-origin`, no uncontrolled external popup dependencies. |
| Read-only external links | Do not pass `window.opener` unnecessarily; use `noopener` where appropriate. |
| OAuth launcher page with exception | Header `same-origin-allow-popups` present **on the page opening the popup**, E2E tested. |
| Popup callback | Completes flow with proper backend verification; never trusts unverified `postMessage` data. |
| Same-origin and cross-origin | Opener behavior matches expected policy in supported browsers. |
| Pages requiring cross-origin isolation | Check COOP, COEP, and `crossOriginIsolated` together in an appropriate context. |
| Behind proxy | No conflicting COOP values, no accidental policy changes on other routes. |

## 15. Applied Exercises

**Exercise A — Distinguishing protections.** `/account` needs no external popups and contains account details. Should you choose `unsafe-none` or `same-origin`? Explain the protection goal and why COOP does not replace CSP against XSS or authentication.

**Exercise B — OAuth popup.** `/login` uses `window.open` with a cross-origin IdP. After enabling `COOP: same-origin` site-wide, the callback cannot call `window.opener.postMessage`. Formulate a diagnostic plan and propose a narrowly scoped solution.

**Exercise C — Noopener.** A user clicks `<a target="_blank">` to an external documentation site. If no inter-window data exchange is needed, which HTML attribute should be added? Why doesn't that completely replace COOP for other windows?

**Exercise D — Cross-origin isolation.** A page already returns `Cross-Origin-Opener-Policy: same-origin`, yet `window.crossOriginIsolated` remains `false`. Explain the other mechanism to inspect and its impact on cross-origin resources when enabled.

**Exercise E — Regression tests.** Design two header tests for the account page and the popup launcher page, plus one browser test observing `window.opener` when a cross-origin popup sends `unsafe-none`. Explain how to prevent false results if the popup is blocked or the route fails.

**Answer hints:** A — `same-origin` reduces unwanted external window contact; SOP, CSP, and authorization must still be retained. B — inspect opener/popup/redirect responses, `noopener`, browser support; consider `same-origin-allow-popups` on the exact opener page or switch to a top-level redirect. C — `rel="noopener"`, and consider `noreferrer` when protecting referrer metadata. D — COEP and other browser conditions; COEP may require embedded resources to declare corresponding sharing headers. E — MockMvc/WebTestClient verify headers, browser test confirms the popup genuinely loads and `opener` presence/absence matches policy.

## 16. Summary and Reference Materials

**`Cross-Origin-Opener-Policy` manages relationships between top-level windows**, primarily by deciding whether they can share a *browsing context group*. `same-origin` is appropriate to reduce contact with cross-origin windows on pages not needing popups; `same-origin-allow-popups` is an exception sometimes required for login or payment flows using `window.opener`. Meanwhile, `unsafe-none` requests no extra isolation beyond baseline behavior like `same-origin` does.

When using Spring Security **Servlet** or **Reactive/WebFlux**, set COOP on the response of **the page acting as opener**, check the popup's and redirects' policies too, keep a restrictive default on sensitive pages, and grant exceptions only with business evidence. **COOP does not replace SOP, CSRF, CORS, CSP, COEP, authentication, or authorization.** HTTP tests confirm the server emits headers; **real browser popup tests** verify that opener relationships behave as designed.

References:

- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): header semantics, values, and popup scenarios.
- [MDN — Window.opener](https://developer.mozilla.org/en-US/docs/Web/API/Window/opener): opener reference and associated risks.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): COEP and cross-origin resource conditions.
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): checking isolation status in the browser.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): security headers for Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): security headers for WebFlux.
