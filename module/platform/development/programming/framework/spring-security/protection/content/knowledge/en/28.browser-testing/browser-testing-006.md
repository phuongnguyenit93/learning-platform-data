# Testing Allowed and Blocked Iframes

An HTML page can embed content from another website using `<iframe src="...">`, yet **whether the browser sends a request for the child page** and **whether the browser lets that child page render inside the frame** are two separate decisions. A response from Spring Security can arrive at the browser with HTTP `200 OK` while the iframe stays blank or shows an error because of `X-Frame-Options: DENY` or Content Security Policy (CSP) `frame-ancestors 'none'`. Conversely, an iframe can **render successfully** while the parent page's JavaScript still **cannot read the child DOM** due to the Same-Origin Policy.

This is foundational knowledge for testing **clickjacking** risks (tricking users into clicking embedded UI elements), building legitimate embedded dashboards or widgets, integrating login portals, and troubleshooting reverse proxy deployments. This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module: applying CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection for Spring Security Servlet and Reactive; designing controlled browser experiments, inspecting network traffic, and separating security layers.

The examples below use **Spring Boot 3.x, Spring Security Servlet 6.x, and Java 17+** alongside a Node.js static server on a different port. All endpoints serve **only a learner-owned local environment**, with zero real accounts or user data. The final section maps the setup to WebFlux.

**Target outcomes:**

- Distinguish iframe **request sent**, **response received**, **framing permitted**, **child DOM accessible**, **cookie sent**, and **side effect permitted**.
- Correctly interpret `X-Frame-Options: DENY`, `SAMEORIGIN`, CSP `frame-ancestors`, CSP `frame-src`, and `<iframe>` `sandbox`.
- Configure Spring Security responses to **allow one specific parent origin** while blocking another, plus an endpoint **forbidden from embedding anywhere**.
- Test with DevTools, MockMvc, and Playwright without relying solely on `iframe.onload` or HTTP status `200`.
- Diagnose header conflicts, reverse proxies, nested iframes, SameSite cookies, third-party storage, CSP, CORS, CSRF, and browser policies.

## 1. Threat model: what is clickjacking and why are iframes risky?

**Clickjacking** occurs when an untrusted page embeds UI from a target application inside an iframe—often using overlays, transparency, button positioning, or visual tricks—so the user believes they are clicking an innocent element while actually interacting with the target app.

```text
Page controlled by another party
┌────────────────────────────────────────┐
│ "Click to claim your prize"            │
│                                        │
│  ┌──────────────────────────────────┐  │
│  │ Banking app iframe               │  │
│  │ [Confirm transfer]               │  │
│  └──────────────────────────────────┘  │
└────────────────────────────────────────┘
```

This diagram illustrates the threat only: this lesson **does not build deceptive UIs**. The goal is to **verify whether the application blocks embedding from untrusted origins** and restricts legitimate embedding strictly to its integration contract.

Each defense plays a distinct role:

- **`X-Frame-Options`**: legacy response header restricting whether a page may render inside a frame.
- **CSP `frame-ancestors`**: modern directive controlling **which origins/sites may act as framing ancestors** of the returned document.
- **Authentication/authorization**: still determines whether a user can view data or trigger actions.
- **CSRF tokens**: reject unsafe requests lacking valid tokens; they do not replace preventing the UI from being embedded.
- **SameSite cookies**: restrict cookies sent in cross-site iframes, yet do not by themselves guarantee UIs are safe from clickjacking.
- **Parent CSP `frame-src`**: restricts where the parent page may load iframes from; it does **not** protect a child page from an attacker-controlled parent.

Never treat a CSRF `403` or a SameSite-blocked cookie as definitive proof that **clickjacking defenses are configured properly**. This lesson focuses on verifying **browser-enforced framing allow/deny policies**.

## 2. Six independent outcomes of an iframe

When `http://localhost:8081/parent.html` contains:

```html
<iframe src="http://localhost:8080/embed/allowed"
        title="Test content"></iframe>
```

the browser evaluates several separate steps and conditions:

```mermaid
sequenceDiagram
    participant P as Parent document :8081
    participant B as Browser
    participant S as Spring Security :8080
    P->>B: Create iframe src=/embed/allowed
    Note over B: Does parent CSP frame-src allow request?
    B->>S: GET /embed/allowed (if not blocked beforehand)
    S-->>B: HTTP 200 + CSP frame-ancestors / X-Frame-Options
    Note over B: Check all ancestors; is framing permitted?
    B-->>P: Frame renders, or browser blocks rendering
    Note over P,B: SOP still controls cross-origin DOM reads
    Note over B: Cookies/sandbox/permissions are separate layers
```

| Layer | Question checked | How to observe |
| --- | --- | --- |
| **Request sent** | Did `GET /embed/allowed` reach the server? | Network, server request metadata |
| **Server response** | What HTTP status and headers did the server return? | Network → Headers, MockMvc |
| **Framing permitted** | Did the browser render the child document? | Live frame, Console CSP/XFO logs, Playwright `frameLocator` |
| **SOP/DOM** | Can parent script read `iframe.contentDocument`? | Browser Console with `try/catch`; browser automation differs from page script |
| **Cookie/session** | Which cookies did the browser send when loading the iframe? | Network → Request Cookies / blocked reason |
| **Interaction/side effects** | Are forms, buttons, and APIs inside the frame authorized? | Authentication, CSRF, authorization, server state |

An iframe can **receive HTTP `200` yet be blocked from rendering**, **render yet throw `SecurityError` when the parent touches its DOM**, or **render without a session cookie** so the child redirects to a login screen. All three are distinct phenomena requiring accurate diagnosis.

### Never rely on `iframe.onload` as sole proof

Browsers can still fire the `load` event on `<iframe>` even when security policies block its contents, preventing cross-origin leaks via load/error timing. Therefore:

```javascript
frame.addEventListener("load", () => {
  // Insufficient to prove the child page actually rendered!
});
```

To verify an allowed frame **rendered its real content**, use browser automation to inspect elements inside the frame or a `postMessage` test signal with origin/source validation. To verify a frame was blocked, inspect **actual response headers**, Console, and rendered state—never rely solely on `load` or HTTP status.

## 3. `X-Frame-Options`: `DENY` and `SAMEORIGIN`

`X-Frame-Options` (**XFO**) is the traditional response header controlling whether browsers display a document inside `<frame>`, `<iframe>`, `<embed>`, or `<object>` where supported.

```http
X-Frame-Options: DENY
```

**`DENY`** tells the browser **never to embed the document**, even when the parent page is **same-origin**.

```http
X-Frame-Options: SAMEORIGIN
```

**`SAMEORIGIN`** permits embedding only within the same-origin boundary in supporting browsers. Against `http://localhost:8080`, `http://localhost:8081` is **cross-origin** due to port and is blocked. For multi-level nested iframes, older browsers differed historically in how XFO checked top-level vs. full ancestor chains; use `frame-ancestors` for modern policies and test target browsers directly.

| XFO on child response | Parent `localhost:8080` | Parent `localhost:8081` | Parent `127.0.0.1:8081` |
| --- | --- | --- | --- |
| `DENY` | Blocked | Blocked | Blocked |
| `SAMEORIGIN` | Usually allowed | Blocked | Blocked |
| No XFO | Not blocked by XFO | Not blocked by XFO | Not blocked by XFO |

**No XFO does not mean unrestricted embedding:** the response may still be constrained by **CSP `frame-ancestors`**, parent CSP `frame-src`, `sandbox`, COEP/CORP in other setups, or browser policies.

### `ALLOW-FROM` is not a modern allow-list mechanism

The legacy `X-Frame-Options: ALLOW-FROM https://partner.example.test` directive has very limited support and is ignored/unsupported in modern browsers. Never use it as an allow-list; use **`Content-Security-Policy: frame-ancestors ...`** and test target browsers.

### Spring Security emits XFO by default

In typical Spring Security Servlet setups, responses traversing `SecurityFilterChain` receive `X-Frame-Options: DENY` by default. You can add CSP `frame-ancestors` permitting an origin and still see the iframe blocked if XFO or another infrastructure header conflicts. For **endpoints intentionally permitting embedding**, explicitly configure compatible XFO and CSP within the matching security chain rather than disabling XFO app-wide.

## 4. CSP `frame-ancestors`: who may embed the child page?

CSP `frame-ancestors` is emitted in the **child document's response**, for example:

```http
Content-Security-Policy: frame-ancestors 'none'
```

**`'none'`**: blocks embedding the document under any ancestor.

```http
Content-Security-Policy: frame-ancestors 'self'
```

**`'self'`**: permits only ancestors matching **the child document's origin** per CSP rules.

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:8081
```

**Allow-list**: permits same-origin ancestors plus `http://localhost:8081`. When the child lives at `http://localhost:8080`, `localhost:8081` may embed it while `127.0.0.1:8081` cannot, even though both run locally.

### `frame-ancestors` checks **every** ancestor

It does not inspect only parent → child. In nested iframes:

```text
Top-level: http://127.0.0.1:8081        (not allowed)
   └─ Middle: http://localhost:8081     (allowed)
      └─ Child: http://localhost:8080/embed/allowed
```

A `frame-ancestors` allowing only `http://localhost:8081` still **blocks the child** because the **top-level ancestor** `http://127.0.0.1:8081` is not on the allow-list. Browsers inspect the **entire ancestor chain**, not just the immediate parent. Any legitimate integration policy must cover every approved top-level embedding scenario; never add broad wildcards just to work around a nested embed failure.

### No fallback from `default-src`

**`frame-ancestors` does not fall back to `default-src`.** A policy of:

```http
Content-Security-Policy: default-src 'self'
```

does **not** imply `frame-ancestors 'self'`. To enforce clickjacking protection with CSP, declare **`frame-ancestors` explicitly** or combine with appropriate XFO.

### Must be an HTTP response header, not a meta tag

`frame-ancestors` must be sent as an **HTTP response header**. Writing:

```html
<meta http-equiv="Content-Security-Policy"
      content="frame-ancestors 'none'">
```

is not a valid or reliable way to enforce `frame-ancestors`. The browser must decide whether framing is permitted as it processes the response, before relying on parsed HTML content.

### Syntax and common pitfalls

| Mistake | Consequence |
| --- | --- |
| Writing `frame-ancestors none` without single quotes | Not a valid `'none'` source expression |
| Allowing `http://localhost` when parent is `http://localhost:8081` | Different port fails origin match |
| Allowing `localhost` while parent uses `127.0.0.1` | Hostname mismatch |
| Allowing only immediate parent, ignoring outer frame | Any disallowed ancestor fails the embed |
| Setting only `default-src 'self'` | Does not act as `frame-ancestors` |
| Putting `frame-ancestors` in a `<meta>` tag | Ignored compared to HTTP response headers |
| Using only `Content-Security-Policy-Report-Only` | Does not **block** framing; must enforce |
| Mixing CSP allow-list with conflicting XFO | Browser/version-dependent behavior; align both headers |

With CSP, multiple active policies intersect—a permissive policy never overrides a stricter enforcing policy. When debugging, inspect **all** CSP/XFO headers received by the browser, including any injected by gateways.

## 5. `frame-ancestors` vs. `frame-src` and `child-src`

These similarly named CSP directives enforce in **opposite directions**:

| Directive | Sent on | Controls |
| --- | --- | --- |
| `frame-ancestors` | **Child page response** | **Who may embed this child page?** |
| `frame-src` | **Parent page response** | **Where may the parent page load iframes from?** |
| `child-src` | Parent page response | Older/shared directive for frames/workers; `frame-src` takes precedence when present |
| `default-src` | Parent page response | Can act as fallback for `frame-src` per CSP rules if no specific directive exists |

For example, a parent may **permit loading** the child:

```http
Content-Security-Policy: default-src 'self'; frame-src http://localhost:8080
```

yet the child still retains the right to **refuse**:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Result: the iframe **does not render**, even though the parent's `frame-src` permitted it. Conversely, if the parent sets:

```http
Content-Security-Policy: frame-src 'none'
```

the browser can **block the iframe request on the parent** before the child server ever responds—which is not proof that the child's `frame-ancestors`/XFO ran.

```mermaid
flowchart TD
    A["Parent creates iframe"] --> B{"Does parent CSP frame-src allow load?"}
    B -- "No" --> X["Browser blocks frame request"]
    B -- "Yes" --> C["Browser can send GET child"]
    C --> D["Spring Security returns status + headers"]
    D --> E{"Do child CSP frame-ancestors/XFO allow render?"}
    E -- "No" --> Y["Response arrived; frame blocked"]
    E -- "Yes" --> F["Render child; SOP/sandbox/cookies still apply"]
```

**Never change `frame-src` on the child to fix the child's `frame-ancestors` error**, and never change the parent's CSP when the child's own response declares `frame-ancestors 'none'`. Each directive belongs to its own side.

## 6. Once the iframe renders, the Same-Origin Policy still applies

From a `http://localhost:8081` parent, a `http://localhost:8080` child is **cross-origin**. Even when CSP permits rendering:

```javascript
const iframe = document.querySelector("#allowed");

try {
  console.log(iframe.contentDocument.body.textContent);
} catch (error) {
  // Cross-origin DOM access can throw SecurityError.
  console.log("Cannot read child DOM:", error.name);
}
```

The parent **cannot** read the child's DOM merely because embedding was permitted. When parent and child must communicate, use **`window.postMessage`** with a specific `targetOrigin`, and verify `event.origin`, `event.source`, and payload schema before trusting messages.

**CORS also does not grant the parent permission to read `iframe.contentDocument`.** CORS applies to web APIs such as `fetch`/XHR under its own rules; it does not turn off DOM SOP between two cross-origin documents.

### Never treat iframes as a default channel for sensitive data

An allowed frame displaying user data still requires authentication, authorization, proper cookie scoping, CSRF protection, and clickjacking mitigation around sensitive actions. Never pass access tokens or session IDs over `postMessage` or query strings just to "get the iframe working."

## 7. Lab architecture: three child responses and two parent origins

In an isolated local environment, build:

| Component | URL | Expected policy |
| --- | --- | --- |
| **Allowed** child | `http://localhost:8080/embed/allowed` | CSP `frame-ancestors 'self' http://localhost:8081`; **no XFO emitted** on this route |
| **Blocked** child | `http://localhost:8080/embed/blocked` | XFO `DENY` and CSP `frame-ancestors 'none'` |
| **Same-origin-only** child | `http://localhost:8080/embed/self-only` | XFO `SAMEORIGIN` and CSP `frame-ancestors 'self'` |
| Same-origin parent | `http://localhost:8080/parent-self.html` | Verifies `/embed/self-only` renders |
| **Allowed** cross-origin parent | `http://localhost:8081/parent.html` | Can embed `/embed/allowed`, cannot embed the other two |
| **Disallowed** cross-origin parent | `http://127.0.0.1:8081/parent.html` | Cannot embed any of the three children |
| Parent with CSP **`frame-src 'none'`** | `http://localhost:8081/parent.html?restrict=1` | Parent blocks loading iframes itself |
| Same-origin inspector | `http://localhost:8080/lab/frame-stats` | Counts child GETs reaching controller; does not measure rendering |

```mermaid
flowchart LR
  P["Parent localhost:8081"] --> A["GET /embed/allowed"]
  P --> B["GET /embed/blocked"]
  P --> C["GET /embed/self-only"]
  A --> D{"frame-ancestors allows parent?"}
  D -- "Yes" --> R["Render allowed"]
  B --> X["DENY / 'none': blocked"]
  C --> Y["SAMEORIGIN / 'self': blocked on :8081"]
  Q["Parent 127.0.0.1:8081"] --> A
  D -- "No" --> Z["Blocked"]
```

The lab returns only static HTML and GET count telemetry; **there are no user accounts, tokens, payments, or sensitive actions**. Both `localhost` and `127.0.0.1` resolve to loopback yet are **different origins** in browsers. Apply allow policies strictly to **the embeddable route**, never strip framing protection across the entire app.

### Why use port 8081?

Different ports reliably create cross-origin requests locally: `http://localhost:8080` and `http://localhost:8081` are different origins despite sharing hostname and usually site. With `127.0.0.1:8081`, the hostname also differs, giving an origin outside the CSP allow-list. **Cookies ignore ports**, so you must control both servers; never use a two-port setup to simulate secure cookie isolation in production.

## 8. Spring Security Servlet configuration with three `SecurityFilterChain` beans

Assumes a Spring Boot project with `spring-boot-starter-web` and `spring-boot-starter-security`. Examples use the Spring Security 6.x lambda DSL. Define three ordered chains:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class FramingLabSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain allowedFrameChain(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/embed/allowed")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                // Disable X-Frame-Options ONLY on this route.
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' http://localhost:8081")));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain selfOnlyFrameChain(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/embed/self-only")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.sameOrigin())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'self'")));
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain restOfLabChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/embed/blocked",
                    "/parent-self.html",
                    "/lab/frame-stats").permitAll()
                .anyRequest().denyAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")));
        return http.build();
    }
}
```

`@Order` ensures the `/embed/allowed` and `/embed/self-only` chains match **before** the fallback chain. Each request is handled by the **first matching `SecurityFilterChain`**; multiple chains do not merge headers onto the same response. Misordering chains can route an embeddable endpoint into the `DENY` chain, creating confusing failures.

**On scoping `frameOptions(...disable())`:** we disable XFO strictly in the dedicated `/embed/allowed` chain—**never** disabling all security headers or CSRF. All remaining responses retain framing protection. With an explicit CSP `frame-ancestors`, modern browsers know exactly which parent origin is allowed.

### Why set both XFO and CSP to deny on the blocked route?

`/embed/blocked` emits XFO `DENY` and CSP `frame-ancestors 'none'` for defense in depth across browsers with varying support. In modern browsers enforcing CSP `frame-ancestors`, CSP takes precedence over XFO; **never configure conflicting policies on one route and rely on browser precedence**. On the allowed route, we deliberately **omit XFO `DENY`** to prevent conflict.

### What about CSRF?

Spring Security keeps CSRF enabled by default unless `.csrf(csrf -> csrf.disable())` is called. This lab contains no state-changing POSTs, yet permitting iframe embedding **never** grants permission to drop CSRF or authentication in real apps. Any cookie-authenticated unsafe endpoint added later still requires token/session and authorization checks just like non-embedded pages.

### Do not configure CORS to allow iframes

This example intentionally **omits** `.cors()` and `@CrossOrigin` for framing. Document embedding via navigation does not use CORS like `fetch` APIs do. **The child's `frame-ancestors`** decides rendering in a frame, while parent/child origins decide SOP. Never add ACAO to "fix" a `Refused to frame` error.

## 9. Controller returning child pages and safe telemetry

Create `FrameLabController.java` with static HTML carrying zero user data:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class FrameLabController {

    private final AtomicInteger allowedGets = new AtomicInteger();
    private final AtomicInteger blockedGets = new AtomicInteger();
    private final AtomicInteger selfOnlyGets = new AtomicInteger();

    @GetMapping(
        value = "/embed/allowed",
        produces = MediaType.TEXT_HTML_VALUE)
    ResponseEntity<String> allowed() {
        allowedGets.incrementAndGet();
        return html("""
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Allowed child</title></head>
            <body>
              <h2 data-testid="allowed-child">Allowed frame</h2>
              <p>Dummy HTML containing no accounts or tokens.</p>
              <script>
                // Emit only a non-sensitive signal to the trusted parent.
                window.parent.postMessage(
                  {kind: "lab-frame-ready", page: "allowed"},
                  "http://localhost:8081");
              </script>
            </body>
            </html>
            """);
    }

    @GetMapping(
        value = "/embed/blocked",
        produces = MediaType.TEXT_HTML_VALUE)
    ResponseEntity<String> blocked() {
        blockedGets.incrementAndGet();
        return html("""
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Blocked child</title></head>
            <body>
              <h2 data-testid="blocked-child">Not embeddable</h2>
              <p>Readable only directly outside an iframe.</p>
            </body>
            </html>
            """);
    }

    @GetMapping(
        value = "/embed/self-only",
        produces = MediaType.TEXT_HTML_VALUE)
    ResponseEntity<String> selfOnly() {
        selfOnlyGets.incrementAndGet();
        return html("""
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Self-only child</title></head>
            <body>
              <h2 data-testid="self-child">Same-origin parent only</h2>
            </body>
            </html>
            """);
    }

    @GetMapping("/lab/frame-stats")
    ResponseEntity<Map<String, Integer>> stats() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "allowedGets", allowedGets.get(),
                "blockedGets", blockedGets.get(),
                "selfOnlyGets", selfOnlyGets.get()));
    }

    private ResponseEntity<String> html(String body) {
        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

### Reading the counters accurately

`allowedGets`, `blockedGets`, and `selfOnlyGets` increment when **the controller handles a GET**, not when the browser successfully renders. A response can arrive at the browser and be blocked by `frame-ancestors`/XFO while the counter still increments. This measurement intentionally proves **blocking framing differs from blocking requests**.

If parent CSP `frame-src 'none'` blocks before hitting the network, the corresponding counter **stays flat**, because the browser never dispatched the child GET. In automated tests, use **before/after deltas** rather than absolute totals if other tabs or tests run concurrently.

`/lab/frame-stats` creates no sessions and returns no cookies, tokens, emails, or personal info. The lab uses dummy telemetry only—never turn global counters into business logic.

### `Content-Type` and caching matter too

Child responses set `Content-Type: text/html` and `Cache-Control: no-store`. Frame policy headers only behave predictably when documents carry proper content types; caches or proxies returning stale responses can make Spring Security changes look broken. Use a fresh context or Disable cache when debugging, and inspect Response Headers on the **live response**.

## 10. Same-origin parent: proving `SAMEORIGIN` works

Create `src/main/resources/static/parent-self.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Same-origin parent</title>
</head>
<body>
  <h1>Same-origin parent: localhost:8080</h1>
  <p>The self-only frame must render; the blocked frame must be blocked.</p>

  <iframe id="self-frame"
          title="Self-only child"
          src="/embed/self-only"
          width="500" height="140"></iframe>

  <iframe id="blocked-frame"
          title="Blocked child"
          src="/embed/blocked"
          width="500" height="140"></iframe>
</body>
</html>
```

Open:

```text
http://localhost:8080/parent-self.html
```

**Expected:**

- `/embed/self-only` renders "Same-origin parent only"; CSP `frame-ancestors 'self'` and XFO `SAMEORIGIN` both permit it.
- `/embed/blocked` **does not render**, even though the parent is same-origin; `frame-ancestors 'none'` / XFO `DENY` blocks it.
- Network shows both child GETs returning `200`, yet only one frame displays.

To verify the server endpoint directly, open:

```text
http://localhost:8080/embed/blocked
```

A document forbidden from **embedding** still **loads normally as a top-level document**, because there is **no framing ancestor**. This is a critical distinction: XFO and CSP `frame-ancestors` are not authentication or firewalls blocking direct document access.

## 11. Cross-origin parent: one frame allowed, two blocked

On the static server at `http://localhost:8081`, create `parent.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Framing policy lab</title>
</head>
<body>
  <h1>Parent: <span id="origin"></span></h1>

  <h2>1. Allowed child</h2>
  <iframe id="allowed"
          title="Allowed from localhost port 8081"
          src="http://localhost:8080/embed/allowed"
          width="540" height="145"></iframe>

  <h2>2. Blocked child</h2>
  <iframe id="blocked"
          title="Denied by server"
          src="http://localhost:8080/embed/blocked"
          width="540" height="145"></iframe>

  <h2>3. Self-only child</h2>
  <iframe id="self-only"
          title="Same origin only"
          src="http://localhost:8080/embed/self-only"
          width="540" height="145"></iframe>

  <p>Signal from allowed frame:
    <output id="result">No verified signal yet.</output>
  </p>
  <script src="/parent.js" defer></script>
</body>
</html>
```

Because the `allowed` child is at `localhost:8080` and the parent is at `localhost:8081`, they are cross-origin. The browser renders the allowed child, yet parent scripts **cannot read the child DOM**. We use an origin-verified `postMessage` signal as a convenient lab test indicator.

Create `parent.js` on the same static server:

```javascript
"use strict";

document.querySelector("#origin").textContent = location.origin;

const expectedChildOrigin = "http://localhost:8080";
const trustedFrame = document.querySelector("#allowed");

window.addEventListener("message", event => {
  // Never trust a message just because kind/page look right.
  if (event.origin !== expectedChildOrigin) return;
  if (event.source !== trustedFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.kind !== "lab-frame-ready") return;
  if (data.page !== "allowed") return;

  // Contains dummy status only; never accept tokens or cookies.
  document.querySelector("#result").textContent =
      "Allowed iframe sent valid signal";
});
```

In the child, `postMessage` sets `targetOrigin` **strictly** to `http://localhost:8081`. The parent also verifies both `event.origin` and `event.source`. That pattern is far safer than `"*"` or checking `event.data.page` alone, yet a **"ready" signal is not authentication**—it serves strictly as a lab signal, never authorizing transactions.

### Why not rely exclusively on `postMessage`?

An iframe can **render cleanly while scripts inside it do not run** due to `sandbox`, CSP `script-src`, disabled JavaScript, or an app error. No message arrives even though framing was allowed. Primary tests should therefore inspect **rendered frame DOM**, treating `postMessage` as supplementary cross-origin messaging evidence.

## 12. Node.js static server and parent CSP `frame-src`

In a **separate** lab folder, place three files together:

```text
iframe-parent-lab/
  parent.html
  parent.js
  static-server.mjs
```

`parent.html` and `parent.js` are from Section 11. Create `static-server.mjs` to serve source pages across two local hostnames:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const parentHtml = await readFile(
  new URL("./parent.html", import.meta.url));
const parentJs = await readFile(
  new URL("./parent.js", import.meta.url));

const outerHtml = Buffer.from(`
  <!doctype html><html lang="en">
  <head><meta charset="utf-8"><title>Outer frame</title></head>
  <body>
    <h1>Outer: 127.0.0.1:8081</h1>
    <iframe id="middle"
      title="Middle trusted parent"
      width="700" height="850"
      src="http://localhost:8081/parent.html"></iframe>
  </body></html>`, "utf8");

http.createServer((request, response) => {
  if (request.method !== "GET") {
    response.writeHead(405, {
      "Content-Type": "text/plain; charset=utf-8"
    });
    response.end("Method Not Allowed");
    return;
  }

  const url = new URL(
    request.url ?? "/", "http://127.0.0.1:8081");

  if (url.pathname === "/parent.js") {
    response.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff"
    });
    response.end(parentJs);
    return;
  }

  if (url.pathname === "/parent.html") {
    const restrict = url.searchParams.get("restrict") === "1";
    const frameSrc = restrict
      ? "'none'"
      : "http://localhost:8080";

    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Content-Security-Policy":
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; base-uri 'none'; " +
        `frame-src ${frameSrc}`
    });
    response.end(parentHtml);
    return;
  }

  if (url.pathname === "/outer.html") {
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Content-Security-Policy":
        "default-src 'self'; object-src 'none'; " +
        "frame-src http://localhost:8081"
    });
    response.end(outerHtml);
    return;
  }

  response.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8"
  });
  response.end("Not found");
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Iframe lab: loopback port 8081\n");
});
```

Run in the folder containing the lab files:

```bash
node static-server.mjs
```

No external packages beyond Node.js are required. The server binds only IPv4 loopback—**never** expose test endpoints on a LAN or the internet. Some machines prefer IPv6 `::1` when resolving `localhost`; if `http://localhost:8081` fails to connect, adjust the loopback listener or host mapping. **Never** switch to `0.0.0.0` just to bypass a lab connection issue.

### Distinguishing the two parent variants

With:

```text
http://localhost:8081/parent.html
```

parent CSP allows loading frames from `http://localhost:8080`, after which the browser **evaluates each child's own policy**.

With:

```text
http://localhost:8081/parent.html?restrict=1
```

the parent receives `frame-src 'none'`, blocking iframes **right at the parent** before any child request is dispatched. The child CSP is unchanged, yet behavior differs because the **initiator** refused to load them.

### What does "trusted parent" mean here?

We allow only the exact origin `http://localhost:8081` in child CSP because both servers belong to the lab. In production, verify partner hostname ownership and lifecycle, avoid origins shared with untrusted code, and keep embed allow-lists minimal. A CSP allow-list does not authenticate the person interacting with the frame.

## 13. Expected behavior matrix across test pages

| Parent / Child | `allowed` | `blocked` | `self-only` |
| --- | --- | --- | --- |
| `localhost:8080/parent-self.html` | Embeddable if referenced | **Blocked** (`DENY`, `'none'`) | **Rendered** (`SAMEORIGIN`, `'self'`) |
| `localhost:8081/parent.html` | **Rendered** via allow-list | **Blocked** | **Blocked** (different origin) |
| `127.0.0.1:8081/parent.html` | **Blocked** (not in ancestor allow-list) | **Blocked** | **Blocked** |
| `localhost:8081/parent.html?restrict=1` | **Blocked early by parent** | **Blocked early by parent** | **Blocked early by parent** |
| Open `/embed/blocked` directly in a tab | **Iframe rules N/A** | **Page displays top-level** | **Iframe rules N/A** |

These outcomes assume the browser supports CSP `frame-ancestors`/XFO normally, servers are running, and no external proxy/header alters policies. Always verify **actual received Response Headers**; never treat this matrix as a rigid guarantee for legacy browsers or customized environments.

## 14. Experiment A: allowed iframe inside a trusted parent

1. Open DevTools → **Network → All**, enable **Preserve log**, and enable **Disable cache** if needed.
2. Visit `http://localhost:8081/parent.html`.
3. Observe the `Allowed child` frame displaying **"Allowed frame"**.
4. On the parent, the output text updates to **"Allowed iframe sent valid signal"**.
5. In Network, select GET `http://localhost:8080/embed/allowed` and inspect status and response headers.

Expected response:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Security-Policy: frame-ancestors 'self' http://localhost:8081
Cache-Control: no-store
```

**No `X-Frame-Options` header** appears on this route because the allowed chain explicitly disabled XFO. The browser verifies parent origin `http://localhost:8081` is permitted by CSP and renders the child.

### Verify parent JavaScript remains constrained by SOP

In the parent page's Console, run:

```javascript
const child = document.querySelector("#allowed");

try {
  console.log(child.contentDocument?.body?.innerText);
} catch (error) {
  console.log("Cross-origin DOM restricted:", error.name);
}
```

Across differing ports, `contentDocument` evaluates to `null` or property access throws `SecurityError` depending on access pattern and browser. That **does not contradict** the child rendering properly. Test communication via `postMessage` still works because `event.origin` and `event.source` are verified.

### Never confuse a `postMessage` signal with authorization

`postMessage` is solely a browser-supported messaging API between browsing contexts. It **does not unlock DOM access**, does not authenticate users, and is never sufficient by itself to authorize sensitive actions. Production integrations require a strict message schema, expected origin, expected source, authorization, and secret-free correlation/nonces if needed.

## 15. Experiment B: `200` response yet iframe blocked from rendering

On the same `http://localhost:8081/parent.html`, inspect the other two frames:

```text
/embed/blocked   -> X-Frame-Options: DENY
                    Content-Security-Policy: frame-ancestors 'none'

/embed/self-only -> X-Frame-Options: SAMEORIGIN
                    Content-Security-Policy: frame-ancestors 'self'
```

In Network, the browser still receives HTTP `200` for both child GETs. Yet Console reports messages along the lines of:

```text
Refused to frame ... because an ancestor violates
Content Security Policy: "frame-ancestors 'none'".
```

Or a message referencing `X-Frame-Options: DENY`/`SAMEORIGIN`, depending on browser, version, and precedence rules.

Return to the same-origin tab and open:

```text
http://localhost:8080/lab/frame-stats
```

Because the server handled the child GETs, `blockedGets` and `selfOnlyGets` increment even though the iframes **never rendered**. Those counters are **telemetry**, not proof that content was permitted to display.

**Conclusion:** the server handling a request and returning `200` **does not mean the browser allowed the document to render in a frame**. Framing policy lives in response headers and is enforced by the browser upon receiving them.

### Why can the blocked URL still be opened directly?

`X-Frame-Options` and CSP `frame-ancestors` constrain **embedding contexts**, not necessarily **top-level navigation**. Opening `/embed/blocked` in a new tab has no framing ancestor, so the browser displays the HTML. If a URL contains sensitive data, enforce authentication and authorization separately; **framing policies do not make a URL private**.

## 16. Experiment C: origin omitted from the allow-list

Open:

```text
http://127.0.0.1:8081/parent.html
```

This page serves identical HTML and child URLs to the trusted parent, yet its **actual origin** is `http://127.0.0.1:8081`, not `http://localhost:8081`.

Child `/embed/allowed` carries only:

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:8081
```

There is no source expression for `http://127.0.0.1:8081`. The browser blocks rendering even though both hostnames resolve to loopback and Node serves the same file. No `postMessage` signal arrives either, since the child never rendered and its `targetOrigin` is strictly `http://localhost:8081`.

**Lesson:** policies match **exact origin strings (scheme/hostname/port)**, not physical IP addresses or human intuition about host equivalence. Never add `*` or wildcard domains to allow-lists just to pass a test hostname.

## 17. Experiment D: parent `frame-src 'none'` blocks before child

Open:

```text
http://localhost:8081/parent.html?restrict=1
```

The static server returns:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-src 'none'
```

The browser blocks all three iframes **as the parent initiates requests**, before any child GET reaches Spring Boot. Comparing `allowedGets`, `blockedGets`, and `selfOnlyGets` before and after via `/lab/frame-stats` (with no competing traffic) shows the counters **stay unchanged** when parent CSP blocks ahead of the network.

This experiment separates:

- **Parent CSP `frame-src`**: the parent **refuses to load** iframes from another origin, so requests may never be sent.
- **Child CSP `frame-ancestors`/XFO**: requests may reach the child, yet the response **forbids rendering** inside that parent.

Never modify the child's `frame-ancestors` when Console complains about the **parent's** `frame-src 'none'`. Never modify the parent's `frame-src` when the **child's** response blocked via `frame-ancestors`.

## 18. Experiment E: multi-level nested iframes

The static server already exposes:

```text
http://127.0.0.1:8081/outer.html
```

It embeds an intermediate parent at `http://localhost:8081/parent.html`, which in turn tries to embed the child at `http://localhost:8080/embed/allowed`.

```text
Outer parent:  http://127.0.0.1:8081
      ↓
Middle parent: http://localhost:8081
      ↓
Child:         http://localhost:8080/embed/allowed
```

The child CSP permits only `frame-ancestors 'self' http://localhost:8081`. The middle parent **matches**, yet the outer parent **does not match**, so the child is **blocked**. Modern policies evaluate the entire ancestor chain rather than only the immediate parent.

**Evidence:** record the URL and origin of **every frame in the hierarchy**, and check Console/Network for the child. When partners embed via intermediate portals, map the entire embedding topology before adjusting allow-lists; never open up all origins just to "fix" a nested frame error.

## 19. Iframe `sandbox`: restricting capabilities, not replacing allow-lists

A parent can add the HTML `sandbox` attribute to restrict what the child may do. This is a **separate layer** from XFO and `frame-ancestors`:

```html
<iframe
    src="http://localhost:8080/embed/allowed"
    title="Sandboxed widget"
    sandbox
    width="540" height="145"></iframe>
```

An empty `sandbox` attribute applies strict restrictions. Depending on declared tokens, browsers block scripts, form submissions, popups, and top-level navigations, and treat the child as having an **opaque origin**.

| `sandbox` / token | Notable effect |
| --- | --- |
| `sandbox` | Applies default restrictions; scripts normally cannot run |
| `allow-scripts` | Allows scripts inside frame; **does not restore same-origin** |
| `allow-same-origin` | Lets child retain its origin instead of opaque; **does not enable scripts** |
| `allow-forms` | Allows form submission inside frame |
| `allow-popups` | Allows opening popups subject to other limits |
| `allow-top-navigation` | Permits top-level navigation |
| `allow-downloads` | Permits file downloads where supported |

**Warning:** for **untrusted same-origin content**, combining `sandbox="allow-scripts allow-same-origin"` can severely undermine sandbox isolation, because same-origin script could attempt to remove the attribute or reload in some designs. Never assume that combination safely isolates untrusted content; isolate using a **separate origin**, CSP, and minimal sandbox flags.

### When CSP allows embedding yet `postMessage` never arrives

If the parent uses:

```html
<iframe sandbox
        src="http://localhost:8080/embed/allowed"></iframe>
```

the child can still **display HTML** when `frame-ancestors` allows the parent, yet inline script inside the child **does not execute**, so `lab-frame-ready` is never sent. That is a sandbox restriction, **not** a `frame-ancestors` failure.

With `sandbox="allow-scripts"` and **without** `allow-same-origin`, child scripts run in an **opaque origin**: `event.origin` on messages from the child becomes `"null"`. Our lab parent **intentionally rejects mismatched origins**—never switch it to "trust all `null` origins." Design a proper messaging protocol or keep predictable origins.

### CSP `sandbox` response directive vs. iframe `sandbox` attribute

A response can also carry a CSP `sandbox` directive instructing the browser to sandbox that document. Again, that is not `frame-ancestors`; both are browser protections solving different problems. When scripts or forms fail inside a frame, inspect both the **iframe `sandbox` attribute** and the **child's CSP response**.

## 20. `allow` / Permissions Policy does not control whether a frame renders

The iframe `allow` attribute and `Permissions-Policy` response header govern capabilities such as camera, microphone, or specific browser APIs inside the child document:

```html
<iframe
  src="http://localhost:8080/embed/allowed"
  title="Widget"
  allow="fullscreen"></iframe>
```

A frame can **render completely normally** yet be denied camera or fullscreen access. Conversely, granting a feature via `allow` **cannot override** `frame-ancestors 'none'` or XFO `DENY`.

If an allowed widget fails to call a browser API, inspect feature-specific permissions, user gestures, `Permissions-Policy`, iframe `allow`, HTTPS secure context, and CSP—**never** jump to disabling framing protection.

## 21. SameSite, session cookies, and cross-site iframes

**Framing permitted** and **cookie sent** are independent decisions. A child can be allow-listed by CSP to render inside a parent yet **receive no session cookie** because the iframe sits in a cross-site context or the browser blocks third-party storage.

| Child/parent relation | `SameSite=Strict` cookie | `SameSite=Lax` | `SameSite=None; Secure` over HTTPS |
| --- | --- | --- | --- |
| Same-origin iframe | Usually sent | Usually sent | May be sent |
| Cross-origin yet same-site iframe | May be sent | May be sent | May be sent |
| Cross-site iframe | Usually not sent | Usually not sent | May be sent, subject to third-party policy |

Ports do not partition cookies; `localhost:8081` embedding `localhost:8080` is normally **same-site**, so Lax/Strict **can** still be sent if cookie scope matches. However, `127.0.0.1:8081` → `localhost:8080` is normally **cross-site** and withholds Lax/Strict cookies. In our main lab, the allowed frame under `127.0.0.1:8081` is already **blocked by `frame-ancestors`**, so **do not use that case alone to measure SameSite cookies**.

### Measuring SameSite requires a dedicated case where framing is allowed

In an **isolated test environment**, temporarily create a non-sensitive child endpoint whose allow-list includes the cross-site test parent so framing succeeds, then inspect `Cookie` on the **actual iframe GET**. Never widen allow-lists on sensitive production endpoints. Remember `SameSite=None; Secure` is meaningful only over HTTPS with trusted certificates and modern browser policies; loopback exceptions are insufficient for production conclusions.

### An iframe rendering a login screen does not prove XFO is broken

If an iframe loads and displays a login screen, framing policy permitted rendering while the session cookie was missing or expired. Conversely, a blank frame with Console `Refused to frame` points to **XFO/CSP** even when cookies and sessions are valid. These are two separate diagnostic tracks.

### `HttpOnly` cookies and CSP framing

`HttpOnly` stops scripts from reading cookies, not browsers from sending them on eligible requests. `SameSite` restricts contexts where cookies are sent. `frame-ancestors` restricts where documents may **render inside iframes**. None of them replace server-side authentication, authorization, CSRF tokens, or session management.

## 22. Why can't CORS fix a blocked iframe?

CORS governs cross-origin access via APIs like `fetch`/XHR and select resource fetches. An **iframe navigation** follows its own rules: the browser fetches the target document and enforces parent CSP `frame-src`, child CSP `frame-ancestors`, XFO, and SOP.

For example, suppose the backend returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
X-Frame-Options: DENY
Content-Type: text/html
```

`Access-Control-Allow-Origin: *` **does not override** `X-Frame-Options: DENY`. The iframe remains blocked by XFO. Conversely, if a child is permitted to frame yet calls a cross-origin API via `fetch()`, **that fetch** still requires CORS for JavaScript to read the response when browser rules require it.

**Never add `@CrossOrigin("*")` to sensitive controllers just to make an iframe work.** Opening cross-origin response reads has nothing to do with framing, widens data exposure, and is invalid for credentialed requests anyway.

### Iframe form POSTs and CSRF

When a user submits a form inside a permitted iframe, that unsafe POST still passes through Spring Security. Cookie/session-authenticated apps still require a **valid CSRF token**, authentication, and authorization:

```text
Iframe renders
    ≠ User is authenticated
    ≠ Browser definitely sent cookies
    ≠ Form POST definitely carries a CSRF token
    ≠ Controller is authorized to mutate state
```

Therefore, every embeddable widget must honor **both a framing contract and a session/CSRF contract**, never just a single response header.

## 23. Other security headers and infrastructure that affect iframes

| Layer | Examples | What to verify |
| --- | --- | --- |
| Parent CSP | `frame-src`, `child-src`, `default-src` fallback | Does the parent allow **loading** the child origin? |
| Child CSP | `frame-ancestors` | Is the **entire ancestor chain** allow-listed? |
| Child XFO | `DENY`, `SAMEORIGIN` | Any conflict with CSP? |
| Parent iframe | `sandbox`, `allow`, `loading="lazy"` | Are scripts/navigations/features restricted or lazy-loaded? |
| SOP | Cross-origin DOM restrictions | Is the parent trying to read child DOM instead of `postMessage`? |
| Cookie policy | `SameSite`, `Secure`, `Domain`, `Path`, third-party cookies | Does the actual iframe GET carry the session cookie? |
| HTTPS/HSTS | Scheme upgrades/redirects, mixed content | Did the browser load the expected HTTPS origin? |
| Response MIME | `Content-Type`, `X-Content-Type-Options: nosniff` | Is the resource treated as a valid HTML document? |
| COEP/CORP/COOP | Cross-origin isolation/resource policies | Are additional cross-origin policies blocking resources? |
| Authentication/CSRF | 302 login, 401, 403 | Was framing blocked, or did session/authorization fail? |
| Reverse proxy/gateway | Added XFO/CSP, header rewrites | Which final policy reached the browser? |

### HTTPS and mixed content

An HTTPS parent embedding an HTTP child may have the request upgraded or blocked as mixed content depending on resource type and policy. The browser may never send the expected HTTP GET or may hit a different HTTPS URL. HSTS can also auto-upgrade requests for hosts with a cached policy. Never blame `frame-ancestors` before checking the **actual URL/scheme after redirects**.

### Lazy loading

If an iframe specifies `loading="lazy"`, the browser may defer fetching it until scrolled near the viewport. When measuring counters and Network traffic, scroll the iframe into view or use `loading="eager"` in the lab. **Not seeing a GET** immediately on page load does not automatically mean CSP blocked it; the frame may simply not have loaded yet.

### Reverse proxies can inject unexpected headers

Suppose the Spring Security allowed route emits only the CSP allow-list, yet Nginx or an API gateway appends:

```http
X-Frame-Options: DENY
```

or another CSP:

```http
Content-Security-Policy: frame-ancestors 'none'
```

The browser blocks the iframe even though MockMvc tests pass. **The response actually received by the browser** is the ground truth. Avoid stacking conflicting CSP headers from app and gateway assuming one "overrides" the other; multiple enforced policies apply simultaneously, making embedding **narrower** than intended.

## 24. Redirects, login, and error pages inside iframes

An iframe may request `/embed/allowed` and get redirected by the server to `/login`:

```text
GET /embed/allowed
  -> 302 Location: /login
GET /login
  -> 200 OK + X-Frame-Options: DENY
```

Here, the **final login page** carries a stricter framing policy and gets blocked, even though the initial endpoint was allow-listed. That is usually **by design**: you rarely want an entire login screen embeddable just to display a widget.

When debugging, enable **Preserve log** and inspect:

- The initial actual request and every redirect hop.
- Status and `Location` at each hop.
- XFO/CSP headers on the **final document the browser attempts to render**, plus related headers.
- Whether the session cookie was sent and whether the login/session is valid.
- Whether `sandbox` or third-party cookie blocking interfered.

Never weaken clickjacking protection on `/login`, `/error`, or the global filter chain just to stop another path's iframe from going blank. Design embeddable endpoints with dedicated authentication/authorization and isolated policies.

### An iframe showing `401`/`403` is not necessarily a framing block

If Network shows HTTP `401`/`403` from the backend, the server rejected the business request. If Network shows `200` while Console reports a `frame-ancestors`/XFO violation, the browser blocked **rendering**. Both can happen together (for instance, a `403` error page that also forbids framing). Record **HTTP status** and **browser framing decision** separately.

## 25. DevTools workflow: finding the exact layer blocking the frame

### Steps in Chrome/Edge/Firefox

1. Open DevTools on the parent page, go to **Network**, enable **Preserve log**, and optionally **Disable cache** during debugging.
2. Select **All** or **Doc/Document** rather than Fetch/XHR alone—iframes are **frame navigations**, not standard API fetches.
3. Open `localhost:8081/parent.html` and locate `/embed/allowed`, `/embed/blocked`, and `/embed/self-only`. Record full URL, method, and status.
4. For each request, inspect **Response Headers**: `X-Frame-Options`, `Content-Security-Policy`, `Content-Type`, and redirect headers.
5. Inspect the **parent's** response to verify CSP `frame-src`. Never confuse the child's policy with the parent's policy.
6. Check **Console** for **framing policy violations**; exact wording varies across browsers and versions.
7. Inspect **Elements/Frames** to verify whether the child document actually rendered. Never judge solely from `load` events.
8. For the allowed child, test parent DOM reads (must fail under SOP when cross-origin) and watch the `postMessage` signal if scripts run.
9. For blocked iframes, read `/lab/frame-stats` from the same-origin page to confirm whether the controller **processed the GET**.
10. Investigate other browser contexts, third-party cookie blocking, `sandbox`, CSP, HTTPS, and proxies **only after** framing headers are verified.

**Keep these distinctions sharp:**

```text
No iframe GET in Network:
  Likely parent frame-src block, lazy loading, CSP, or network pre-block.

GET ran and server returned 200, yet iframe stays empty:
  Check XFO / frame-ancestors, sandbox, or other framing limits.

Iframe renders yet lacks a session:
  Check Cookie, SameSite, third-party storage, and session store.

Iframe renders yet parent cannot read DOM:
  Expected cross-origin SOP behavior, not a framing bug.

Iframe renders yet buttons/JS do nothing:
  Check sandbox, script CSP, Permissions-Policy, and JS errors.
```

### Do not rely on blank frames or browser icons

Different browsers may display blank space, a "refused to connect" icon, an internal error frame, or keep the `<iframe>` element in the DOM. **Blocked-frame UI is not a stable contract** across Chromium, Firefox, and WebKit. A reliable check combines HTTP headers, presence of rendered child DOM in the browsing context, relevant events/logs, and server state.

### How to record security metadata safely

Record **parent origin**, **child URL**, **directive names and values** (never containing secrets), **HTTP status**, and **render success/failure**. If responses include `Set-Cookie` or requests include `Authorization`, log only **presence booleans** or non-sensitive attributes—never copy cookie values, CSRF tokens, or session IDs.

## 26. MockMvc: verifying exact response headers per `SecurityFilterChain`

`MockMvc` verifies server-emitted response headers, yet **does not enforce** browser `frame-ancestors`/XFO. Example with `spring-boot-starter-test` and `spring-security-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class FrameHeadersMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void allowedRouteHasCspAllowListButNoXfo()
            throws Exception {
        mvc.perform(get("/embed/allowed"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                "frame-ancestors 'self' http://localhost:8081"))
            .andExpect(header().doesNotExist("X-Frame-Options"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(content().string(
                containsString("Allowed frame")));
    }

    @Test
    void blockedRouteHasDenyAndNone()
            throws Exception {
        mvc.perform(get("/embed/blocked"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                "frame-ancestors 'none'"));
    }

    @Test
    void selfOnlyRouteUsesSameOriginPolicies()
            throws Exception {
        mvc.perform(get("/embed/self-only"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Frame-Options", "SAMEORIGIN"))
            .andExpect(header().string(
                "Content-Security-Policy",
                "frame-ancestors 'self'"));
    }

    @Test
    void inspectorIsReadableAsTopLevelEndpoint()
            throws Exception {
        mvc.perform(get("/lab/frame-stats"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.allowedGets").isNumber())
            .andExpect(jsonPath("$.blockedGets").isNumber())
            .andExpect(jsonPath("$.selfOnlyGets").isNumber());
    }
}
```

**Explanation:** the allowed-route test proves **XFO was disabled solely on that chain**, while other defense headers such as `X-Content-Type-Options: nosniff` remain intact. The blocked-route test confirms the default/fallback chain keeps `DENY` and `'none'`. This catches configuration mistakes such as placing `.headers(h -> h.frameOptions(...disable()))` **application-wide** early.

### Why not assert "iframe renders successfully" in MockMvc?

MockMvc has no browsing contexts, ancestor chains, parent CSP `frame-src`, iframe `sandbox`, or browser DOM. It simulates only Servlet request/response handling. Even an allow-listed response **does not guarantee** the browser will render the frame, because parent CSP, nested ancestors, or a reverse proxy can still block it. Use Playwright or DevTools for that.

### Testing behind a reverse proxy

If a gateway injects `X-Frame-Options: DENY` or another CSP policy **downstream of** Spring Boot, MockMvc sees only app-side headers, not the final response. Add integration checks against the real HTTPS/browser entry point and inspect gateway Response Headers. Never widen app allow-lists when the proxy itself is adding `DENY`.

## 27. Playwright: verifying whether an iframe actually renders or gets blocked

`Playwright` runs a real browser, separating **server returned 200** from **browser rendered the frame**. In a **separate test project** with Node.js:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Assumes Spring Boot on port 8080 and the Node server on port 8081 are running. Create `tests/iframe-policy.spec.ts`:

```typescript
import { test, expect } from "@playwright/test";

const APP = "http://localhost:8080";
const TRUSTED_PARENT = "http://localhost:8081/parent.html";
const UNTRUSTED_PARENT =
  "http://127.0.0.1:8081/parent.html";

test("trusted parent renders allowed child", async ({ page }) => {
  await page.goto(TRUSTED_PARENT);

  await expect(
    page.frameLocator("#allowed")
      .getByTestId("allowed-child"))
    .toBeVisible();
});

test("same-origin parent renders self-only child",
  async ({ page }) => {
    await page.goto(`${APP}/parent-self.html`);

    await expect(
      page.frameLocator("#self-frame")
        .getByTestId("self-child"))
      .toBeVisible();

    await expect(
      page.frameLocator("#blocked-frame")
        .getByTestId("blocked-child"))
      .toHaveCount(0);
  }
);

test("untrusted parent receives response yet cannot render child",
  async ({ page }) => {
    // Register listener BEFORE navigating.
    const responseReady = page.waitForResponse(
      response => response.url() === `${APP}/embed/allowed`);

    await page.goto(UNTRUSTED_PARENT);
    const response = await responseReady;

    // Server returned 200, yet browser blocks rendering.
    expect(response.status()).toBe(200);
    await expect(
      page.frameLocator("#allowed")
        .getByTestId("allowed-child"))
      .toHaveCount(0);
  }
);

test("blocked child is not rendered despite HTTP 200",
  async ({ page }) => {
    const responseReady = page.waitForResponse(
      response => response.url() === `${APP}/embed/blocked`);

    await page.goto(TRUSTED_PARENT);
    const response = await responseReady;

    expect(response.status()).toBe(200);
    await expect(
      page.frameLocator("#blocked")
        .getByTestId("blocked-child"))
      .toHaveCount(0);
  }
);
```

**Read both assertions together:** `response.status() === 200` proves the response reached browser automation; `frameLocator(...).getByTestId(...)` finding zero elements proves the browser **did not render the child document** as observed by the test. Never use `page.locator("#blocked").count() === 0`: the `<iframe>` element in the **parent DOM still exists** even when its inner document is blocked.

### Playwright can inspect cross-origin content that page JavaScript cannot

`frameLocator()` is an **automation** API; it can locate elements inside a rendered cross-origin iframe even though JavaScript inside the parent page **cannot** read `iframe.contentDocument`. Therefore test:

```typescript
test("SOP still blocks parent DOM access",
  async ({ page }) => {
    await page.goto(TRUSTED_PARENT);
    await expect(
      page.frameLocator("#allowed")
        .getByTestId("allowed-child"))
      .toBeVisible();

    const parentCanRead = await page.evaluate(() => {
      const frame = document.querySelector<HTMLIFrameElement>(
        "#allowed");
      try {
        return Boolean(frame?.contentDocument?.body);
      } catch {
        return false;
      }
    });

    expect(parentCanRead).toBe(false);
  }
);
```

The browser **rendered** the child while page JavaScript **could not** read the child DOM; those two conditions are independent and completely consistent.

### Verifying origin-checked `postMessage` replies

In the lab parent, JavaScript accepts child messages only when `event.origin === "http://localhost:8080"` and `event.source` matches the allowed iframe's `contentWindow`. You can add:

```typescript
await expect(page.locator("#result"))
  .toContainText("Allowed iframe sent valid signal");
```

**Stability note:** if the child posts its message before the parent script attaches its listener, the message can be missed. Treat this as an **optional extra assertion**, not a replacement for the DOM check. Real integrations should use a **handshake protocol** (parent ping → child reply, checking origin and source) rather than relying solely on a fire-on-load message.

## 28. Playwright: distinguishing parent `frame-src` from child `frame-ancestors`

Add two tests to the **same** `tests/iframe-policy.spec.ts` file that already imports `test` and `expect`:

```typescript
type FrameCounters = {
  allowedGets: number;
  blockedGets: number;
  selfOnlyGets: number;
};

async function frameStats(page: import("@playwright/test").Page) {
  const response = await page.goto(`${APP}/lab/frame-stats`);
  if (!response?.ok()) throw new Error("GET stats failed");
  return (await response.json()) as FrameCounters;
}

test("parent frame-src none prevents child GET",
  async ({ context }) => {
    const inspector = await context.newPage();
    const before = await frameStats(inspector);

    const parent = await context.newPage();
    await parent.goto(
      "http://localhost:8081/parent.html?restrict=1");

    const after = await frameStats(inspector);
    // In an isolated lab, parent iframes are never fetched.
    expect(after).toEqual(before);
    await expect(
      parent.frameLocator("#allowed")
        .getByTestId("allowed-child"))
      .toHaveCount(0);
  }
);

test("outer ancestor not on allow-list blocks nested child",
  async ({ page }) => {
    await page.goto("http://127.0.0.1:8081/outer.html");

    // Middle parent is allowed, yet top-level ancestor is not.
    await expect(
      page.frameLocator("#middle")
        .frameLocator("#allowed")
        .getByTestId("allowed-child"))
      .toHaveCount(0);
  }
);
```

The first test reads backend counters **before and after the `frame-src 'none'` parent**. Unchanged counters show the browser never dispatched GETs to the children—unlike `200` child responses later blocked by `frame-ancestors`. The second test verifies the **full ancestor chain**. If `/outer.html` is not running yet, use the Node code in Section 12.

### Avoiding race conditions and cache-induced false conclusions

`frameStats()` reads the live backend's shared counters. In another runner or with concurrent tabs, counts can change and equality assertions will fail. Run sequentially:

```bash
npx playwright test tests/iframe-policy.spec.ts --workers=1
```

If running multiple workers or sharing a backend across suites, isolate backends or counters per test ID rather than relying on global `AtomicInteger`s. For caching, keep `Cache-Control: no-store`, use fresh contexts, and verify in Network **whether an actual GET occurred**.

### Rely on HTTP status and real browser rendering, not Console phrasing

Strings such as "Refused to frame ..." vary across Chrome/Edge, Firefox, WebKit, and browser versions. Never hard-code strict assertions against full Console messages. Prioritize:

1. Child and parent response headers match expectations.
2. Whether the actual request reached the server or was blocked beforehand by the parent.
3. Whether the child element **rendered** in the browsing context.
4. Whether the browser reported a CSP/XFO violation in Console when available.

## 29. Cross-browser testing and what to record

Once stable on Chromium, expand to Firefox and WebKit if supported in your test environment:

```typescript
// Example standalone Playwright config in the test project
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } }
  ]
});
```

In real deployments, browsers can differ in error messages, legacy XFO behavior, CSP parsing, nested frame handling, lazy loading, and third-party cookie blocking. **Core security outcomes** must hold consistently across supported browsers:

- `blocked` **never renders** inside any parent.
- `self-only` renders only when ancestors match same-origin.
- `allowed` renders only when all ancestors match the CSP allow-list.
- Parent `frame-src 'none'` does not load children even when the child permits embedding.
- Rendered cross-origin iframes **never grant DOM read access to the parent**.
- Cookies/sessions and API permissions are never conflated with framing.

### Test report template

| Field | Example |
| --- | --- |
| Test ID | `FRAME-CSP-ALLOW-01` |
| Browser/version | Chromium + actual runner version |
| Parent origin | `http://localhost:8081` |
| Child URL | `http://localhost:8080/embed/allowed` |
| Ancestor chain | `localhost:8081` → `localhost:8080` |
| Parent `frame-src` | `http://localhost:8080` |
| Child `frame-ancestors` | `'self' http://localhost:8081` |
| Child XFO | None |
| Actual child GET | Yes |
| HTTP response | `200`, `text/html` |
| Browser rendered | Yes |
| Parent read child DOM? | No (SOP) |
| Cookie/session | Not required in lab |
| Side effects | None |
| Conclusion | Allow-list policy matches; rendered as expected |

For blocked cases, also record the **blocking layer**: parent CSP, child CSP, XFO, sandbox, cookie/session, authorization, or another cause. A report saying only "iframe doesn't work" lacks the evidence needed to fix the right setting.

## 30. Spring Security Reactive/WebFlux: same principles, different configuration APIs

Browser rules for CSP `frame-ancestors`, `frame-src`, XFO, SOP, and iframe `sandbox` **do not depend on whether the backend is Servlet or Reactive**. However, server classes and configuration APIs change:

| Spring Security Servlet | Spring Security Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| `MockMvc` | `WebTestClient` |
| `@Order` and Servlet chain matchers | WebFlux matchers/chains via `SecurityWebFilterChain` |

Illustrative **WebFlux chain example** for the allowed iframe endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class ReactiveFrameSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain allowedReactiveFrame(
            ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/embed/allowed"))
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' http://localhost:8081")))
            .build();
    }
}
```

This is **a single sample chain**, **not a complete WebFlux configuration**: add a fallback frame-denying chain for other routes alongside real-app CSRF, authentication, and authorization policies. APIs and DSL methods can vary by Spring Security version; verify the reference docs for your exact version before copying code.

**What stays unchanged in testing:** whether the parent loads the child, what XFO/CSP headers the actual response carries, whether every ancestor matches, whether the frame renders, whether parent script is barred from DOM access, and whether cookies/CSRF/sessions behave per contract. On WebFlux, use `WebTestClient` for response headers while keeping browser/Playwright checks for actual rendering.

### Never confuse WebFlux CSP headers with Servlet

If a WebFlux frontend handler or filter adds CSP separately, the final response can hold multiple policies or a gateway-injected deny. Always inspect **the final response received by the browser**. Never place framing rules solely inside controller logic where default security headers, filters, or gateways can override or duplicate them.

## 31. Diagnostic tree: from blank iframe to root cause

```mermaid
flowchart TD
    A["Iframe fails to display as expected"] --> B{"Child GET present in Network?"}
    B -- "No" --> C["Check parent frame-src, lazy loading, CSP, HTTPS, URL"]
    B -- "Yes" --> D{"Child response status?"}
    D -- "302 / 401 / 403" --> E["Check redirect, auth, cookies, error page"]
    D -- "200" --> F{"Console reports frame-ancestors/XFO?"}
    F -- "Yes" --> G["Inspect all child CSP/XFO and ancestor chain"]
    F -- "No" --> H{"Did child render DOM?"}
    H -- "No" --> I["Sandbox, JS error, MIME, COEP/CORP, browser policy"]
    H -- "Yes" --> J{"Did child run script/send message?"}
    J -- "No" --> K["Script CSP, sandbox, race, postMessage origin"]
    J -- "Yes" --> L["Framing OK; inspect business/session separately"]
    E --> M["Check headers on final document after redirects"]
    G --> N["Fix the matching route/chain or proxy"]
```

### Typical failure matrix

| Symptom | Do not jump to this conclusion | How to verify |
| --- | --- | --- |
| Blank iframe, Network `200` | Server never sent a response | Child XFO/CSP; did the document render? |
| Iframe `load` event fires yet stays empty | Framing was permitted | Browsers can fire `load` even when blocked |
| Console: `frame-ancestors 'none'` | Parent CSP is wrong | The **child** response forbids ancestors |
| Console: `frame-src 'none'` | Child needs origin added to `frame-ancestors` | **Parent** itself blocked loading the frame |
| Parent on `localhost:8081` works, `127.0.0.1:8081` fails | Random backend/browser glitch | Origin allow-list excludes `127.0.0.1` |
| Direct parent works yet nested iframe fails | `frame-src` must be wrong | `frame-ancestors` checks **every ancestor** |
| `X-Frame-Options: DENY` on an embeddable route | CSP allow-list is too narrow | XFO leaked from another chain/proxy; avoid conflicting policies |
| MockMvc passes yet production blocks | Spring Security lost config | Final header came from gateway/load balancer/cache |
| Iframe renders yet `contentDocument` fails | Browser blocked the iframe | Expected **cross-origin SOP** behavior |
| Iframe renders yet no `postMessage` arrives | `frame-ancestors` failed | Script/sandbox/targetOrigin/event.origin/source/handshake |
| Iframe renders yet child asks to log in | Frame blocked by XFO | Cookies/third-party policy/session/authentication |
| Iframe API call gets `403` | Frame policy blocked it | Inspect CSRF token, authorization, and actual request |
| HTTPS parent + HTTP child blocked | `frame-ancestors` disallows scheme | Mixed content, HSTS, network/TLS |
| Fails only after login/error redirect | Initial route's CSP is wrong | **Final page's** headers likely deny framing |
| Duplicate CSP headers | Later header overwrites earlier one | Multiple enforced policies can apply simultaneously |
| Report-only CSP configured, frame still renders | Browser ignored policy | Report-only does not enforce blocking |

**Core mindset:** verify **whether the request was sent**, **what status/headers the server returned**, **the browser framing decision**, and **script permissions** before editing configuration. Never change XFO, CSP, SameSite, CORS, and CSRF all at once and lose track of which change mattered.

## 32. Hands-on exercises and expected answers

### Exercise A — Does `DENY` block even a same-origin parent?

Open `/parent-self.html` and observe `/embed/blocked` alongside `/embed/self-only`.

**Expected:** `blocked` never renders even under a same-origin parent; `self-only` renders. Explain using XFO `DENY` vs. `SAMEORIGIN` and CSP `'none'` vs. `'self'`.

### Exercise B — Exact cross-origin allow-list

Open `localhost:8081/parent.html`, then the exact same file from `127.0.0.1:8081/parent.html`.

**Expected:** only parent origin `http://localhost:8081` embeds `/embed/allowed`. Under `127.0.0.1`, the child fails to render. Never use CSP wildcards just to make another test hostname pass.

### Exercise C — CORS does not replace `frame-ancestors`

Observe `/embed/blocked` failing to render. In a separate lab copy, add `Access-Control-Allow-Origin` to the blocked response while keeping XFO/CSP deny.

**Expected:** the iframe remains blocked. Explain how CORS differs from framing policy and why parent script still cannot read cross-origin DOM even on an allowed frame.

### Exercise D — Parent blocks ahead of child response

Test `parent.html?restrict=1` and compare `/lab/frame-stats` GET counters before and after.

**Expected:** parent `frame-src 'none'` prevents dispatching iframe requests; counters stay unchanged in an isolated lab—unlike child `frame-ancestors 'none'`, where the server returns `200` and increments counters.

### Exercise E — Nested ancestor chain

Open `127.0.0.1:8081/outer.html`. The middle parent uses `localhost:8081` (permitted by child CSP), yet the outer origin differs.

**Expected:** `/embed/allowed` still fails to render because the **outer ancestor** is not allow-listed. Diagram all ancestor origins and explain why checking only the immediate parent is insufficient.

### Exercise F — Same-Origin Policy after successful framing

On the trusted parent, verify `/embed/allowed` renders. Then inspect `iframe.contentDocument` from the parent's Console and observe the `postMessage` signal.

**Expected:** the parent cannot read the child DOM due to cross-origin SOP, yet receives the non-sensitive lab `postMessage` if scripts run and the message arrives after the listener is ready. `postMessage` must verify both `event.origin` and `event.source`.

### Exercise G — Sandbox blocks script without necessarily blocking rendering

On a separate copy of `parent.html`, add `sandbox` to the allowed iframe without `allow-scripts`.

**Expected:** the child can display HTML yet never sends the script `postMessage` signal. Never assume `frame-ancestors` failed merely because no message arrived.

### Exercise H — Iframe shows login even when framing is allowed

Add a session-requiring child endpoint in an **independent test environment**. Test `SameSite=Lax` cookies in both same-site and cross-site iframes (only after configuring framing policy to allow each test parent).

**Expected:** the frame renders yet lacks a session in the cross-site context due to cookie policy. Separate login/third-party storage failures from clickjacking defense. Never enter real accounts into test iframes.

### Exercise I — Reverse proxy injects XFO deny

In a learner-owned HTTPS test setup, simulate a proxy appending `X-Frame-Options: DENY` to the allowed route.

**Expected:** inspect what headers the browser receives vs. MockMvc; locate the layer emitting the header before fixing. Never strip framing protection across the entire module.

### Exercise J — Error pages and redirects

In a secondary lab, have a widget endpoint redirect to a login/error page carrying a deny policy, then try embedding it.

**Expected:** the initial endpoint permits framing, yet the final document fails to render. Inspect the **redirect chain** and final response policy, not just the initial endpoint's headers.

### Exercise K — Migrating to Reactive

Rewrite a WebFlux chain for the allowed route plus a fallback deny chain; verify CSP/XFO with `WebTestClient` and browser behavior with Playwright.

**Expected:** backend APIs/DSL change, while browser enforcement of `frame-src`/`frame-ancestors`/XFO/SOP/cookies stays **unchanged in principle**.

### Exercise L — Reproducible test report

Pick at least six cases from the Section 13 matrix. For each, record parent origin, child URL, parent/child CSP, XFO, actual GET presence, HTTP status, browser render outcome, and any Console message.

**Expected:** another engineer can verify your conclusions without needing HAR files with sessions/cookies, screenshots exposing tokens, or access to production.

## 33. Self-check questions

1. Why doesn't HTTP `200` on an iframe request prove the document rendered?
2. How do `X-Frame-Options: DENY` and `SAMEORIGIN` differ for a same-origin parent?
3. Why is `X-Frame-Options: ALLOW-FROM` unsuitable for modern partner allow-lists?
4. Must `frame-ancestors` be placed on the parent response or the child response?
5. Which page emits `frame-src`, and what does it control?
6. Does `default-src 'self'` automatically act as `frame-ancestors 'self'`?
7. Can an HTML `<meta>` CSP tag enforce `frame-ancestors`?
8. Why can't a CSP-allowed parent read the DOM of a cross-origin child?
9. What is the role of `postMessage`, and why must you check both `origin` and `source`?
10. Why is `iframe.onload` insufficient to prove an iframe rendered successfully?
11. What does `iframe` `sandbox` restrict beyond framing policies?
12. Why can combining `allow-scripts` and `allow-same-origin` be risky for untrusted same-origin content?
13. Why does CSP `frame-ancestors` check the entire nested ancestor chain rather than only the immediate parent?
14. If an iframe GET was never sent due to `frame-src 'none'`, can you conclude the child's XFO blocked it?
15. Is it contradictory if `/embed/blocked` fails to render in an iframe yet opens directly in a tab?
16. Why are `localhost:8081` and `127.0.0.1:8081` treated differently in an allow-list?
17. If an iframe renders yet lacks a session cookie, which attributes and policies should you investigate?
18. Why can't CORS fix an `X-Frame-Options: DENY` error?
19. Does `frame-ancestors 'none'` replace authentication and authorization?
20. Why does a widget containing a POST button still need CSRF once the iframe is allowed?
21. How can two CSP headers combine to make framing policy more restrictive?
22. If Spring Boot returns the right CSP yet production browsers still block the iframe, which proxy tier should you inspect?
23. Does Playwright `frameLocator()` seeing cross-origin child DOM prove parent JavaScript can read that DOM?
24. When migrating the backend to WebFlux, which APIs/filters change and which acceptance criteria remain?
25. How does an iframe blocked before the network by CSP `frame-src` differ from one receiving HTTP `200` and then blocked by `frame-ancestors`?

## 34. Acceptance checklist for iframe policy testing

| Item | PASS criterion |
| --- | --- |
| Scope | Tested only on learner-controlled local/test systems with dummy data |
| Parent page | Origin scheme + hostname + port recorded explicitly |
| Child page | Actual URL, redirect chain, and final response recorded |
| XFO | `DENY`, `SAMEORIGIN`, or absent strictly per route design |
| Child CSP | `frame-ancestors` delivered in an **HTTP header**, not solely a meta tag |
| Parent CSP | `frame-src` allows intended frame sources or intentionally blocks |
| No wrong fallback | `default-src` never assumed to create `frame-ancestors` |
| Multiple policies | No conflicting CSP/XFO headers from app or proxy |
| Multiple chains | `SecurityFilterChain` for the allowed route matches in the right order |
| Trusted parent | `/embed/allowed` renders under allow-listed origin |
| Untrusted parent | Child does not render even when response reaches browser |
| Self-only | Renders same-origin; blocked across ports |
| Blocked | Blocked under every parent, including same-origin |
| Nested frames | Every ancestor in the chain satisfies the allow policy |
| Parent `frame-src` denied | Child GET blocked **before network** |
| Actual response | Status and headers verified inside the browser |
| Frame DOM | Actual rendered child content verified, not merely `<iframe>` element presence |
| SOP | Parent cannot read cross-origin child DOM directly |
| `postMessage` | Accepts only expected origin/source/data; never transmits secrets |
| Sandbox | Scripts/forms not accidentally blocked and misdiagnosed as ancestor CSP |
| Permissions Policy | Blocked browser APIs not confused with blocked rendering |
| Cookies/session | Actual Request Cookies and third-party policies verified when needed |
| CSRF/auth | Never disabled just to make a widget display |
| HTTPS | Mixed content, HSTS, and redirects not confused with XFO/CSP |
| Lazy load/cache | Viewport, network, and fresh uncached responses verified |
| Error pages | `/login` and `/error` not opened to framing just to fix one route |
| Server tests | MockMvc/WebTestClient verifies exact headers per chain |
| Browser tests | Playwright/DevTools verifies rendering and parent/child policies |
| Clickjacking defense | Sensitive pages deny by default; embed exceptions narrowly scoped |
| Reporting | No cookies, CSRF tokens, Authorization, or raw HARs pasted into tickets |

**Remember:** **Permitting iframes is a scoped decision on the *child page's response*.** `X-Frame-Options` and CSP `frame-ancestors` protect the child from unauthorized embedding; the parent's `frame-src` controls where the parent may load frames; `sandbox` limits capabilities; SOP still bars cross-origin DOM access; and cookies, CSRF, and authentication protect sessions and business actions. Trace **parent policy → actual child GET → child response headers → full ancestor chain → browser rendering → SOP/sandbox/cookies/session** before changing a single header. Open allow-lists only for pages truly meant to be embedded under a clear trust model.

## 35. References

- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): `DENY`, `SAMEORIGIN`, and deprecated support for `ALLOW-FROM`.
- [MDN — CSP `frame-ancestors`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): source expressions, ancestor chain checks, and differences from `frame-src`.
- [MDN — CSP `frame-src`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): controlling which frames a parent document may load.
- [MDN — `<iframe>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe): sandbox, permissions, navigation, frame loading, and browser behavior.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): cross-origin messaging, `targetOrigin`, `event.origin`, and `event.source`.
- [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html): framing defenses and defense in depth.
- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers, XFO, and CSP in Servlet.
- [Spring Security — WebFlux Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring security headers in Reactive.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): multiple `SecurityFilterChain` beans, matchers, and chain ordering.

**Scope:** this technical guide and its code snippets are **lab examples**, not copy-paste production policies. For real deployments, verify exact Spring Security version APIs, browser support, live iframe ancestors, proxies, HTTPS, sessions, and your application's threat model. A security conclusion is reliable only when you verify both **server-emitted headers** and **actual browser behavior** across the exact origins and embedding flows involved.
