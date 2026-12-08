# Clickjacking Testing: Verifying Pages Cannot Be Embedded and Click-Tricked

**Chapter:** Clickjacking  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and real-world behavior verification.

**Clickjacking testing** is the process of verifying that a sensitive page cannot be embedded into an iframe by another website and overlaid or arranged to trick users into clicking an action they did not intend to perform. Testing must observe behavior in a real browser, confirm protective headers take effect on the final response, and prove that an attacking page cannot trigger hidden actions.

Clickjacking (UI redressing) exploits the fact that browsers can still render a page inside a frame even when the parent page's script cannot read cross-origin content. An attacker places the target page's iframe beneath a distracting UI layer, aligns a button or interactive area, and lures the victim into clicking. If a sensitive operation is triggered, the user can inadvertently change settings, grant permissions, submit content, or confirm a transaction.

Two critical response header mechanisms to prevent unauthorized embedding are **CSP `frame-ancestors`** and **`X-Frame-Options`**. Testing must verify these mechanisms across every sensitive route while also evaluating legitimate embedding flows such as payment gateways, videos, or partner widgets.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how an iframe overlay creates clickjacking even when the Same-Origin Policy is enforced.
2. Distinguish clickjacking from CSRF, XSS, and CORS.
3. Test CSP `frame-ancestors` with `'none'`, `'self'`, and specific origin allowlists.
4. Test `X-Frame-Options: DENY` and `SAMEORIGIN`, and understand compatibility limitations.
5. Verify response headers across routes, redirects, error pages, and CDN/proxy-served responses.
6. Design a test matrix covering browsers, origins, nested frames, legitimate embedding flows, and sensitive actions.
7. Set up a safe local lab to observe blocked iframes and overlays in a simulated application.
8. Integrate clickjacking testing into regression tests and CI.

## 2. Threat Model

Suppose a user is logged in to `https://app.example.test` and opens the security settings page. The page has a **Disable two-factor authentication** button. An attacker operates `https://attacker.example.test` and creates a page resembling a game or survey.

The attacking page can:

1. Embed the settings page in an iframe.
2. Make the iframe transparent or nearly transparent.
3. Place the iframe over a fake button with enticing text.
4. Lure the user into clicking the fake button's position.
5. In reality, the click is sent by the browser to the settings page's button inside the iframe.

`SOP` restricts the parent page from reading the cross-origin DOM, yet does not by default prohibit rendering an iframe or forwarding clicks to content inside the frame. CORS is also not an anti-clickjacking mechanism: CORS controls whether JavaScript reads cross-origin responses, not whether a page can be embedded.

`CSRF` and clickjacking can combine, yet are two separate issues. CSRF causes the server to receive unintended requests via automatically sent credentials; clickjacking tricks the user into interacting with the real UI. CSRF tokens can remain valid when a victim clicks the real button inside an iframe, so a token alone does not replace anti-framing protection.

### 2.1. Clickjacking Flow Diagram

```mermaid
flowchart TD
  A["User logs in to target application"] --> B["Opens attacker's website"]
  B --> C["Attacker page embeds application iframe"]
  C --> D["Overlay positioned over real button in iframe"]
  D --> E["User clicks fake button"]
  E --> F["Browser forwards click to real button"]
  F --> G["Application receives unintended operation"]
  H["CSP frame-ancestors / X-Frame-Options"] --> I["Browser refuses framing"]
  I --> J["Overlay cannot display target UI"]
```

## 3. Defense Mechanisms to Test

### 3.1. CSP `frame-ancestors`

The `frame-ancestors` directive determines which origins are allowed to act as ancestors embedding the current document. It checks the entire ancestor chain, not only the immediate parent frame. If any ancestor fails to match the policy, the browser blocks displaying the document inside the frame.

Examples:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Disallows any website from embedding the page.

```http
Content-Security-Policy: frame-ancestors 'self'
```

Allows only same-origin pages to embed. Origin comprises scheme, host, and port; two pages sharing a hostname on different ports are two different origins.

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
```

Allows same-origin and a specific partner origin. Use an exact origin allowlist; do not open wildcards without a clear requirement.

**`frame-ancestors` does not inherit from `default-src`.** If you want to control framing, you must declare this directive explicitly. It is also not supported via `<meta http-equiv>`; it must be sent in an HTTP response header.

### 3.2. `X-Frame-Options`

`X-Frame-Options` is an older header for controlling framing:

| Value | Behavior |
| --- | --- |
| `DENY` | Disallows rendering the page inside a frame |
| `SAMEORIGIN` | Allows only frames with the same origin |
| `ALLOW-FROM` | Deprecated, should not be used; unreliable browser support |

Examples:

```http
X-Frame-Options: DENY
```

Or:

```http
X-Frame-Options: SAMEORIGIN
```

For modern applications, prefer CSP `frame-ancestors` because it supports specific origin allowlists. `X-Frame-Options` can be retained for compatibility with older browsers, but you must understand how browsers behave when both headers appear. On browsers supporting CSP `frame-ancestors`, this directive takes precedence for framing decisions; do not rely on the two headers always combining identically across all versions.

### 3.3. Headers Must Appear on the Embedded Page's Response

Anti-framing headers must be sent from the response of the **target document**. Setting `X-Frame-Options` or CSP on the parent page does not protect the child document. An attacker page can still create an iframe pointing to the target URL; the browser checks the policy of the document inside the frame.

Verify the final response after redirects. If `/settings` redirects to `/account/security`, inspect headers on the final page's response; also check login pages, transaction confirmations, error pages, and state-changing routes. CDNs, reverse proxies, or middleware may strip headers on certain responses.

## 4. How Clickjacking Differs from Related Security Bugs

| Mechanism/Issue | Question to Answer | Role in Testing |
| --- | --- | --- |
| SOP | Can the parent page read cross-origin DOM? | Restricts data reading; does not block framing on its own |
| CORS | Can cross-origin JavaScript read responses? | Does not stop the browser from displaying a page in an iframe |
| CSRF | Does a state-changing request carry valid proof? | Protects against forged requests; does not stop users from being tricked into clicking real UI |
| XSS | Can an attacker execute scripts in the app's origin? | Can bypass many UI defense layers; requires independent testing |
| Clickjacking | Can another page embed and overlay UI to lure clicks? | Check `frame-ancestors`, XFO, and sensitive actions |

An application must test both CSRF and clickjacking. For instance, a money transfer form with a valid CSRF token can still be placed inside an iframe with its Submit button overlaid. If the victim is logged in, the browser may send cookies along with the token during the real click interaction. Framing protection helps prevent this scenario at the browser layer.

### 4.1. SameSite Cookies Are Not an Anti-Framing Measure

`SameSite` controls cookie transmission in certain cross-site contexts. It does not determine whether a page may be embedded in an iframe. A frame can load and display a page even when session cookies are omitted; this can still expose UI, cause confusion, or affect sessionless flows. Control framing with `frame-ancestors`/XFO.

### 4.2. JavaScript Frame-Busting Does Not Replace Headers

Scripts like `if (top !== self) top.location = self.location` can be bypassed or behave differently inside `sandbox`, nested frames, and edge-case browser conditions. They can also break legitimate embedding flows. Use response headers as the primary mechanism; JavaScript is only an auxiliary layer when specific UX requirements exist.

## 5. What to Check in Real Applications

### 5.1. Classify Routes by Embedding Needs

Inventory routes and determine framing policies by function:

- Login, password change, MFA, session management, and security settings pages generally do not need to be embedded.
- Admin, payment, funds transfer, permission changes, or sensitive action confirmation pages should forbid framing unless there is a clear use case.
- Public marketing or documentation pages may allow embedding if the product requires it.
- Partner widgets/portals should allow only verified origins with contracts and owners.
- Pages with user-generated content require separate evaluation because permitting embedding can let the UI be used as a deceptive layer.

Do not apply one identical policy to an entire module without checking product flows. If partner embedding is allowed, permit only specific origins and test nested ancestors.

### 5.2. Nested Frames and the Entire Ancestor Chain

Suppose page A embeds page B, and B embeds target page C. `frame-ancestors` on C checks both A and B. Having B in the allowlist is insufficient if A is not permitted. Tests must include at least one nested iframe scenario to prove unauthorized ancestors are blocked.

### 5.3. Redirects, Caching, and Error Responses

Headers must exist on the final document's response. Check:

- Initial URLs and every redirect response;
- login pages reached via redirect after session expiration;
- 401/403/404/500 responses when they return HTML;
- responses from CDNs, reverse proxies, gateways, and caches;
- server-side rendered routes and SPA routes;
- deployed hostname, scheme, and port variants.

If CSP is configured across multiple layers, verify the actual headers received by the browser. Two enforcing CSPs can apply concurrently; a missing header on one response can leave a framing path open for that route.

### 5.4. Report-Only Is Not a Reliable Preview for `frame-ancestors`

Do not rely on `Content-Security-Policy-Report-Only` to verify whether `frame-ancestors` blocks framing. This directive is ignored in Report-Only policies in browsers per standard behavior. Test `frame-ancestors` policies using an enforced `Content-Security-Policy` header in staging/test environments and observe real iframe results. Other CSP directives can use Report-Only for preview, while framing must be confirmed via enforcement.

## 6. Clickjacking Test Matrix

Start with a positive control for a legitimate embedding flow if the application supports one. Then run cases that must be blocked. The HTTP status code of the page inside the iframe is insufficient to conclude; the browser can download the response successfully and then refuse to render the frame due to policy. Observe frame contents and user behavior.

Suppose there are routes:

- `/account/security`: sensitive page, must not be embedded.
- `/help/embed`: content allowed to be embedded by same origin.
- `/partner/widget`: widget allowed to be embedded only by an approved partner origin.

| ID | Scenario | Policy / Input | Expected Result |
| --- | --- | --- | --- |
| CJ-01 | Security page in cross-origin iframe | `frame-ancestors 'none'` | Browser blocks rendering in frame |
| CJ-02 | Security page in same-origin iframe | `frame-ancestors 'none'` | Still blocked; `'none'` permits no ancestors |
| CJ-03 | Internal page allowing same-origin | `frame-ancestors 'self'` | Same-origin frame renders |
| CJ-04 | Same-origin page embedded from different port | `frame-ancestors 'self'` | Blocked because different port creates different origin |
| CJ-05 | Widget allowing specific partner | `frame-ancestors https://portal.partner.example` | Exact partner origin is allowed |
| CJ-06 | Widget embedded from lookalike partner host | Host not in exact allowlist | Blocked |
| CJ-07 | Nested frame with non-allowlisted ancestor | Ancestor chain contains unauthorized origin | Blocked |
| CJ-08 | Route redirecting to sensitive page | Inspect final response | Final page still carries policy and is blocked |
| CJ-09 | Error page returning HTML | 403/404/500 | Headers applied per page policy |
| CJ-10 | `X-Frame-Options: DENY` only | XFO-supporting browser | Blocked in all frames |
| CJ-11 | `X-Frame-Options: SAMEORIGIN` only | Cross-origin parent | Blocked; same-origin allowed |
| CJ-12 | Both CSP `frame-ancestors` and XFO | Check target browsers | Follows CSP on supporting browsers; verify older browser fallback |
| CJ-13 | `frame-ancestors` placed only in Report-Only | No enforced CSP | Not considered framing protection; confirm with enforced policy |
| CJ-14 | Page without anti-framing headers | Cross-origin parent | Lab can embed; test proves baseline is vulnerable to UI redress |
| CJ-15 | Overlay click in lab | Target page has demo button | When protected, button cannot be triggered from parent |
| CJ-16 | User opens route directly | Top-level navigation | Legitimate functionality still works |
| CJ-17 | Opening route via redirect after session expiry | Redirect/login flow | No sensitive route appears without policy |
| CJ-18 | Multiple browsers/versions | Chromium, Firefox, WebKit per support matrix | Policy consistent or documented fallback |

### 6.1. Inspecting Headers on HTTP Responses

Use direct requests to examine headers sent by the server. Example:

```bash
curl -sS -D - -o /dev/null https://app.example.test/account/security
```

Verify:

- `Content-Security-Policy` header has the right `frame-ancestors` directive.
- `X-Frame-Options` has the expected value if used as a fallback.
- No response middleware/CDN overwrites or strips headers.
- Redirects and final responses have the right policy.
- `default-src` is not used to infer `frame-ancestors`.

`curl` only verifies headers; it does not execute the browser's framing algorithm. You must follow up by testing iframes in a real browser.

### 6.2. Inspecting in DevTools

Open the parent page and observe:

- Console shows a message that the frame was refused by CSP `frame-ancestors` or XFO.
- Network shows the child document request and response headers.
- Elements shows the `iframe` remains in the parent DOM, yet the target document is not rendered inside.
- When a frame is blocked, the parent cannot read cross-origin content to determine exact internal state; use Console/Network and test endpoints.
- Opening the target page top-level continues to work normally.

Do not use `iframe.onload` as sole proof that the frame rendered. The load event can fire even when the document fails to render due to policy; combine Console, Network, and visual inspection.

### 6.3. Business-State Assertions

For sensitive actions, establish initial state and inspect after every test attempt:

- operation counters or demo state remain unchanged when the frame is blocked;
- no transaction is created, no setting changes, and no job is enqueued;
- when opened directly at top level, legitimate operations still run;
- if the product allows a partner to embed a widget, only that partner renders and invalid ancestors remain blocked.

## 7. Lab: Testing an Iframe Overlay on a Local Application

The lab uses two Node.js servers on two ports of the same host:

- Target application: `http://localhost:3000`.
- Simulated attacker parent page: `http://localhost:4000`.

The two URLs are **cross-origin** because their ports differ, yet typically remain **same-site** because scheme and hostname match. This lab tests origin policies and framing capability; it is not meant to draw conclusions about cross-site SameSite cookies.

The lab has only a demo button incrementing an in-memory counter. There are no accounts, transactions, or real data. The `/vulnerable-action` route intentionally lacks anti-framing headers to demonstrate an embeddable baseline. The `/protected-action` route sends both CSP `frame-ancestors 'none'` and `X-Frame-Options: DENY`.

### 7.1. Create the Server

Create `clickjacking-lab.mjs`:

```javascript
import { createServer } from "node:http";

let actionCount = 0;

function send(res, status, contentType, body, headers = {}) {
  res.writeHead(status, {
    "Content-Type": contentType,
    "Cache-Control": "no-store",
    ...headers
  });
  res.end(body);
}

const actionPage = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Target action demo</title>
  <style>
    body { margin: 0; font-family: sans-serif; }
    #action {
      position: absolute;
      left: 40px;
      top: 40px;
      z-index: 1;
      padding: 14px 18px;
    }
    #status { position: absolute; left: 40px; top: 100px; }
  </style>
</head>
<body>
  <button id="action">Confirm harmless demo action</button>
  <p id="status">Action count is stored by the local server.</p>
  <script>
    document.querySelector("#action").addEventListener("click", async () => {
      const response = await fetch("/demo-action", { method: "POST" });
      const state = await response.json();
      document.querySelector("#status").textContent =
        "Action count: " + state.actionCount;
    });
  </script>
</body>
</html>`;

const sameOriginParent = `<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Same-origin parent</title>
<h1>Same-origin parent</h1>
<iframe title="Same-origin child" src="/same-origin" width="560" height="220"></iframe>
</html>`;


const appServer = createServer((req, res) => {
  if (req.method === "GET" && req.url === "/vulnerable-action") {
    return send(res, 200, "text/html; charset=utf-8", actionPage);
  }

  if (req.method === "GET" && req.url === "/protected-action") {
    return send(res, 200, "text/html; charset=utf-8", actionPage, {
      "Content-Security-Policy": "frame-ancestors 'none'; object-src 'none'; base-uri 'self'",
      "X-Frame-Options": "DENY"
    });
  }

  if (req.method === "GET" && req.url === "/same-origin") {
    return send(res, 200, "text/html; charset=utf-8", actionPage, {
      "Content-Security-Policy": "frame-ancestors 'self'",
      "X-Frame-Options": "SAMEORIGIN"
    });
  }

  if (req.method === "GET" && req.url === "/xfo-only") {
    return send(res, 200, "text/html; charset=utf-8", actionPage, {
      "X-Frame-Options": "DENY"
    });
  }

  if (req.method === "GET" && req.url === "/parent-same-origin") {
    return send(res, 200, "text/html; charset=utf-8", sameOriginParent);
  }

  if (req.method === "POST" && req.url === "/demo-action") {
    actionCount += 1;
    return send(res, 200, "application/json; charset=utf-8",
      JSON.stringify({ actionCount }));
  }

  if (req.method === "GET" && req.url === "/state") {
    return send(res, 200, "application/json; charset=utf-8",
      JSON.stringify({ actionCount }));
  }

  return send(res, 404, "text/plain; charset=utf-8", "Not found");
});


function attackerPage(targetPath) {
  const targetUrl = "http://localhost:3000" + targetPath;
  return `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Parent overlay demo</title>
  <style>
    body { margin: 0; font-family: sans-serif; }
    #decoy {
      position: absolute;
      left: 40px;
      top: 40px;
      z-index: 1;
      padding: 14px 18px;
    }
    #overlay {
      position: absolute;
      left: 0;
      top: 0;
      width: 560px;
      height: 180px;
      opacity: 0.02;
      border: 0;
      z-index: 2;
    }
    #links { position: absolute; top: 220px; left: 20px; }
  </style>
</head>
<body>
  <h1>Parent page simulating distracting UI</h1>
  <button id="decoy">Click to claim a harmless prize</button>
  <iframe id="overlay" title="Target page overlay" src="` + targetUrl + `"></iframe>
  <div id="links">
    <p>Try routes:</p>
    <a href="/">No headers</a> |
    <a href="/protected">Protected: CSP + XFO</a> |
    <a href="/xfo">XFO only</a> |
    <a href="/same-origin">Same-origin policy from another port</a>
  </div>
</body>
</html>`;
}

const attackerServer = createServer((req, res) => {
  const routes = {
    "/": "/vulnerable-action",
    "/protected": "/protected-action",
    "/xfo": "/xfo-only",
    "/same-origin": "/same-origin"
  };

  const targetPath = routes[req.url];
  if (!targetPath) {
    return send(res, 404, "text/plain; charset=utf-8", "Not found");
  }

  return send(res, 200, "text/html; charset=utf-8", attackerPage(targetPath));
});

appServer.listen(3000, () => {
  console.log("Target app: http://localhost:3000");
  console.log("State: http://localhost:3000/state");
  console.log("Same-origin parent: http://localhost:3000/parent-same-origin");
});

attackerServer.listen(4000, () => {
  console.log("Attacker parent: http://localhost:4000");
});
```

Run:

```bash
node clickjacking-lab.mjs
```

### 7.2. Observe the Unprotected Overlay

1. Open `http://localhost:4000/`. The parent displays the fake button **Click to claim a harmless prize**.
2. The iframe containing the target page is 98% transparent and sits above the fake button.
3. Click directly on the fake button's position. The interaction is actually routed to **Confirm harmless demo action** inside the iframe.
4. Open a new tab to `http://localhost:3000/state`. The `actionCount` counter increases to 1.
5. Return to the parent and try clicking again; the counter continues incrementing.

This is the baseline vulnerable to UI redress. A cross-origin iframe still receives clicks even though the parent cannot read its content.

### 7.3. Verify CSP `frame-ancestors` and XFO Block the Overlay

1. Open `http://localhost:4000/protected`. The target route sends `Content-Security-Policy: frame-ancestors 'none'` and `X-Frame-Options: DENY`.
2. The browser refuses to render the target document in the iframe; Console typically shows a CSP or XFO violation message.
3. Click the fake button's position. No request is sent to `/demo-action`.
4. Open `http://localhost:3000/state`. `actionCount` must remain unchanged.
5. Try `http://localhost:4000/xfo` to observe the route using only `X-Frame-Options: DENY`. The frame must also be blocked on supporting browsers.

### 7.4. Test `SAMEORIGIN`

- Open `http://localhost:4000/same-origin`. The parent page on port 4000 has a different origin from the target on port 3000, so `/same-origin` is blocked by `frame-ancestors 'self'` and `X-Frame-Options: SAMEORIGIN`.
- Open `http://localhost:3000/parent-same-origin`. Parent and child share the same origin, so the iframe renders.
- Click the demo button in the same-origin iframe. The counter increments and the child page updates status.

This demonstrates that `SAMEORIGIN`/`'self'` compares the origin comprising scheme, host, and port—not just hostname.

### 7.5. Inspect Response Headers Directly

In another terminal, run:

```bash
curl -sS -D - -o /dev/null http://localhost:3000/protected-action
curl -sS -D - -o /dev/null http://localhost:3000/same-origin
curl -sS -D - -o /dev/null http://localhost:3000/xfo-only
```

Verify responses:

- `/protected-action` has CSP `frame-ancestors 'none'` and XFO `DENY`.
- `/same-origin` has CSP `frame-ancestors 'self'` and XFO `SAMEORIGIN`.
- `/xfo-only` has XFO `DENY`.

### 7.6. Clean Up the Lab

Stop the servers with `Ctrl+C`. The lab does not authenticate users, uses no session cookies, and must not be exposed to the network. Do not replace the example URLs with production websites or real sensitive operations.

## 8. Supplementary Defenses for Sensitive Actions

Anti-framing headers are the primary defense layer. For high-impact actions, combine them with the following measures:

### 8.1. Context-Aware Action Confirmation

For funds transfers, security info changes, permission grants, or data deletion, require explicit confirmation on an appropriate screen. The confirmation content must name the exact target and effect, such as recipient and amount, rather than just a generic button like "Continue".

For high-risk operations, require re-authentication or transaction confirmation bound to transaction details. This helps reduce impact when a user is tricked into clicking a control. Do not treat a standard confirmation dialog as a replacement for `frame-ancestors`.

### 8.2. Server-Side Request Origin and Permission Checks

The server must still authenticate sessions, enforce authorization, and apply CSRF defenses for state-changing requests. These checks address different attack classes; clickjacking protection does not replace them.

If the product has a legitimate embedding flow, validating messages from the parent via `postMessage` requires checking exact `event.origin`, `event.source`, and payload schema. Do not use `*` as target origin for sensitive messages and do not trust every message just because it arrived from a frame.

### 8.3. Avoid Relying on Overlays or Frame-Busting JavaScript

Do not rely on application-side CSS overlays, `window.top` checks, or self-redirecting scripts as the sole mechanism. These approaches can be bypassed, altered by `sandbox`, or break legitimate integrations. Browsers must enforce framing policy from response headers.

### 8.4. Do Not Over-Expand Allowlists

If a widget only needs to be embedded by partner portal A, allow only that portal's exact origin. Avoid allowing all subdomains or all HTTPS hosts. A compromised or user-controlled subdomain can become an untrusted ancestor.

When a partner changes hostnames, update the allowlist through an owner-managed and tested process. Do not use broad CSP source expressions merely to avoid temporary disruption.

## 9. Integrating Clickjacking Testing into CI

### 9.1. Automated Header Checks

Integration tests can request each route and inspect headers:

```javascript
const response = await fetch("https://app.example.test/account/security", {
  redirect: "manual"
});

const csp = response.headers.get("content-security-policy") || "";
const xfo = response.headers.get("x-frame-options");

assert.match(csp, /frame-ancestors 'none'/i);
assert.equal(xfo?.toLowerCase(), "deny");
```

This example assumes the test runs in an environment with access to the application and the route returns the expected response directly. If the route redirects, follow each step and inspect the final response. Do not test only a single root route and assume every route carries the headers.

### 9.2. Browser Automation

Use browser automation to open a parent on a different origin and verify:

- protected pages do not render inside the iframe;
- Console logs a framing violation;
- demo actions or business state do not change;
- embeddable routes still work from allowlisted origins;
- the same route still opens directly at top level;
- nested ancestors outside the allowlist cause the frame to be blocked.

For overlay testing, use demo buttons and counters in a test environment. Do not automate clicks on real user actions or production transactions.

### 9.3. Regression Pipeline

Run checks whenever changes occur to:

- security header middleware or reverse proxies;
- login, admin, payment, and settings routes;
- CSP, `X-Frame-Options`, or CDN/cache configurations;
- pages embedded by partners;
- frontend layout changes or newly added iframes;
- redirects and error handlers.

Log the route, response headers, browser/version, and framing outcome. On failure, provide sufficient detail to pinpoint which layer dropped or overwrote the header.

## 10. Common Misconceptions

**"SOP already prevents clickjacking because the parent cannot read the iframe."** False. The browser can still display the iframe and forward clicks to content inside.

**"CORS stops other websites from embedding a page."** False. CORS governs reading cross-origin responses; anti-framing requires CSP `frame-ancestors` or XFO.

**"SameSite cookies are enough."** False. SameSite controls cookie transmission in certain contexts, not document embedding permissions.

**"Setting `X-Frame-Options` on the parent page is enough."** False. The header must be on the response of the embedded target document.

**"`default-src 'none'` automatically forbids iframes."** False. `frame-ancestors` does not fall back from `default-src`; declare this directive explicitly.

**"A `<meta>` tag can be used for `frame-ancestors`."** False. This directive must be sent via an HTTP response header.

**"Report-Only tells whether `frame-ancestors` blocks."** False. Do not rely on Report-Only to test framing; use an enforced policy in staging and test real iframes.

**"`ALLOW-FROM` is the modern way to allowlist origins."** False. This value is deprecated and support is unreliable; use CSP `frame-ancestors`.

**"If `iframe.onload` fires, the page was embedded successfully."** False. The load event is not sufficient proof that the document rendered; inspect Console, Network, and frame content.

**"CSRF tokens prevent clickjacking."** False. Users can be lured into clicking real UI, and the request still carries a valid token. Framing protection is needed.

**"JavaScript frame-busting is enough."** False. Scripts can be neutralized by `sandbox` or browser behavior; response headers are the primary mechanism.

## 11. Clickjacking Testing Checklist

Before release, confirm:

1. **Route inventory:** list all pages with sessions or sensitive actions and decide whether embedding must be allowed.
2. **CSP:** `frame-ancestors` is explicitly declared; use `'none'`, `'self'`, or an exact origin allowlist per use case.
3. **Legacy fallback:** use `X-Frame-Options: DENY` or `SAMEORIGIN` when compatibility with older browsers is needed; do not use `ALLOW-FROM`.
4. **Response scope:** headers exist on the target document response, final redirect route, login pages, and error pages.
5. **Deployment layers:** verify headers behind CDNs, reverse proxies, gateways, and caches; avoid unexpected duplicate/conflicting headers.
6. **Origin precision:** test scheme, hostname, and port; do not confuse same-site with same-origin.
7. **Ancestor chain:** test nested iframes and confirm every ancestor must be in the allowlist.
8. **Report-only:** do not use Report-Only to conclude `frame-ancestors` is enforced.
9. **Browser tests:** test Chromium, Firefox, WebKit, and versions in the support matrix.
10. **Overlay behavior:** use lab/browser tests to confirm fake clicks do not trigger target buttons.
11. **Business state:** verify no database, transaction, event, or queue changes occur when the frame is blocked.
12. **Allowed embedding:** run positive controls for legitimate portals/widgets.
13. **Server controls:** preserve authentication, authorization, CSRF, and risk-based action confirmation.
14. **Monitoring:** track header changes, CSP violations, and integration failures post-release.
15. **CI regression:** automate checks for response headers and browser framing on critical routes.

## 12. Self-Check Questions

**Question 1.** A cross-origin parent page cannot read an iframe's DOM. Can it still trick users into clicking a button inside the iframe?  
**Answer:** Yes. SOP restricts data reading; it does not forbid framing or forwarding clicks on its own.

**Question 2.** Which CSP directive controls which origins are allowed to embed a document?  
**Answer:** `frame-ancestors`.

**Question 3.** Does `frame-ancestors 'self'` allow a parent with the same hostname on a different port?  
**Answer:** No. Origin consists of scheme, host, and port.

**Question 4.** Why does `default-src 'none'` not replace `frame-ancestors 'none'`?  
**Answer:** `frame-ancestors` does not inherit from `default-src`; it must be declared separately.

**Question 5.** Must the XFO header be set on the response of the parent page or the embedded page?  
**Answer:** The embedded page.

**Question 6.** Should CSP Report-Only be used to confirm whether `frame-ancestors` blocks an iframe?  
**Answer:** No. You must test an enforced policy in a real browser.

**Question 7.** Why is testing `iframe.onload` insufficient?  
**Answer:** The load event does not prove the document content rendered; inspect Console, Network, and frame content.

**Question 8.** Can clickjacking occur even when a CSRF token is valid?  
**Answer:** Yes. Users are lured into clicking the real UI and the request can carry a valid token.

## 13. Core Takeaways

Clickjacking is an attack that tricks users into interacting with real UI embedded inside another page. SOP and CORS do not prevent framing or forwarding clicks. The primary mechanism for controlling framing is CSP `frame-ancestors`; `X-Frame-Options` is a legacy compatibility layer. Headers must be sent on the target document's response and tested in a real browser, including nested ancestors, redirects, and error routes.

A thorough test combines header checks, browser framing tests, overlay click tests, positive controls for legitimate embedding flows, and business-state assertions. Do not rely on `SameSite`, CSRF tokens, `<meta>` tags, Report-Only, or frame-busting JavaScript to replace headers. **The result to prove is that unauthorized websites cannot display sensitive UI and cannot trigger actions through overlays.**

### References

- [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options).
- [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
- [OWASP — Web Security Testing Guide: Testing for Clickjacking](https://owasp.org/www-project-web-security-testing-guide/).
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/).
