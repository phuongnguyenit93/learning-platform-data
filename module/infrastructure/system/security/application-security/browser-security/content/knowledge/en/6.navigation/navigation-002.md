# Frame Navigation: Navigation Mechanisms, Permissions, and Security Boundaries

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **frame**, **document**, **navigable**, **frame tree**, and the **navigation** operation in a browser.
2. Explain the roles of `<iframe src>`, `<a target>`, `<form target>`, `window.location`, and `window.open()` when navigating frames.
3. Distinguish **permission to request navigation** from **permission to read the DOM and data** of the post-navigation document under the Same-Origin Policy (SOP).
4. Determine the impact of **user activation**, `iframe sandbox`, **CSP `frame-src`/`frame-ancestors`**, **X-Frame-Options**, and browser policies on navigation.
5. Analyze risks including **clickjacking, framebusting, open redirects, CSRF**, post-navigation origin changes, and `postMessage` communication.
6. Practice inspecting URLs, response headers, Network, and Console to verify navigation behavior across cross-origin frames.

> **Scope:** This lesson belongs to the **Navigation** chapter in the **Browser Security** module. To secure web applications, it is necessary to distinguish the boundaries enforced by **SOP, CORS, Site Isolation, cookies, CSP, Trusted Types, and security headers**. The lesson uses modern HTML terminology and describes how mainstream browsers handle iframes. Specific navigation permission details may vary by engine, version, sandbox configuration, and user interaction.

## 1. What Are Frames and Navigation?

A **frame** is a display region with its own browsing context inside a page. In modern HTML, the common element is `<iframe>`. Each frame has an **active document** and may contain other iframes, forming a **frame tree**.

**Navigation** is the process of requesting a **navigable** to transition to a target URL/document. The *navigable* concept in the HTML Standard describes an object that can be navigated; older documentation often expresses this as a *browsing context*.

Typical examples:

- A user clicks a link inside an iframe and **the iframe itself** loads another page.
- The parent modifies `iframe.src` to replace the embedded document.
- A link inside an iframe with `target="_top"` requests opening a URL in the **top-level page**.
- A frame's script calls `location.assign()` or `location.replace()`.
- A form uses `target` to submit a request and navigate the frame receiving the result.

### Objects That Should Not Be Conflated

| Object | Role | What Happens During Navigation? |
| --- | --- | --- |
| **`<iframe>` element** | Element in the parent DOM used to embed content | Typically persists across multiple frame document loads |
| **Document** | DOM, scripts, and origin of the currently displayed content | Cross-document navigation can replace the entire document |
| **WindowProxy** (`iframe.contentWindow`) | External reference to the frame's window | May retain the same reference to the frame while the internal Window/document changes |
| **Origin** | Web permission boundary, typically scheme + host + port | May change depending on the target document |
| **Renderer process** | Web processing process in a multi-process browser | May change on navigation, especially cross-site; not identical to a frame |
| **Session history** | Browsing history entries | Navigation can append a new entry or replace the current entry |

Example of a frame tree:

```mermaid
flowchart TB
    T["Top-level: shop.example.test"] --> PAY["iframe #payment<br/>pay.partner.test"]
    T --> HELP["iframe #help<br/>help.example.test"]
    PAY --> AUTH["child iframe<br/>login.partner.test"]
```

A frame tree represents **embedding relationships**. It does not imply that all frames share an origin, can read each other's DOM, or share a process. Under **Site Isolation**, cross-site frames may be placed into separate renderer processes.

### Initial `about:blank`

When an iframe is created, the browser typically initializes an **initial `about:blank` document** before the target URL is loaded. This document usually inherits the origin of its creator context unless restricted (e.g., by sandboxing). Once the iframe loads a cross-origin page, the new document enforces its own origin and policies.

Therefore, the fact that a parent can access `iframe.contentDocument` immediately after creating an iframe **does not prove** the parent will be able to read the target document after navigation.

## 2. Selecting a Navigation Target: `_self`, `_parent`, `_top`, `_blank`

The `target` attribute on hyperlinks and forms specifies the navigable that receives the navigation.

| `target` Value | Meaning | Security Notes |
| --- | --- | --- |
| `_self` | Current frame/navigable | A link inside an iframe normally replaces only the **iframe** content |
| `_parent` | Parent navigable; if no parent exists, behaves like `_self` | May be restricted by cross-origin navigation policies and sandbox |
| `_top` | Top-level navigable | Especially sensitive for third-party iframes; may be blocked without user activation/permission |
| `_blank` | New navigable, typically a tab or window | Use `rel="noopener"` to avoid unnecessary opener relationships |
| Frame name, e.g., `reportFrame` | Named frame if found and permitted | Do not take frame names from untrusted data; an unexpected target may resolve |

```html
<iframe name="reportFrame" title="Report" src="/reports/overview"></iframe>

<!-- Clicked in parent: loads another report into the named iframe -->
<a href="/reports/daily" target="reportFrame">Today's report</a>

<!-- Opens external documentation in a new tab -->
<a href="https://docs.partner.test/" target="_blank"
   rel="noopener noreferrer">Support documentation</a>

<!-- GET form delivering its result into the iframe -->
<form action="/reports/search" method="get" target="reportFrame">
  <label>Keyword <input name="q"></label>
  <button type="submit">Search</button>
</form>
```

A form sends data to the server before receiving the resulting document. If the form causes state changes, the server must perform authentication, authorization, and CSRF protection; **SOP/CORS do not replace** these steps.

### `iframe.src` and `srcdoc`

A parent can change the `src` attribute on **its own iframe element**:

```html
<iframe
  id="report"
  title="Partner report"
  src="https://reports.partner.test/summary">
</iframe>

<script>
  document.getElementById("report").src =
    "https://reports.partner.test/monthly";
</script>
```

The parent can request iframe navigation **even when the target document is cross-origin**. This **does not grant permission** to read the cross-origin document's DOM or cookies.

`srcdoc` loads HTML directly into an iframe; a `srcdoc` document usually **inherits the parent's origin** if not sandboxed. When embedding untrusted HTML content, appropriate origin isolation/sandboxing and XSS protections are required; never assume an iframe automatically isolates scripts simply because the content sits inside a frame.

### Navigation via JavaScript

```js
// In the current frame's script:
window.location.assign("/step-2");   // Typically adds a history entry
window.location.replace("/step-2");  // Replaces the current history entry

// Parent navigates an iframe in its own DOM:
const frame = document.querySelector("#report");
frame.src = "https://reports.partner.test/summary";

// Open a new tab/window; popup blockers may require user activation:
window.open("https://help.example.test", "_blank", "noopener");
```

For relative URLs, the browser resolves them against the **base URL of the document performing the navigation** (which can be affected by `<base href>`). Links inside an iframe do not automatically resolve relative to the parent's URL. A `<base target>` tag can also alter the default target of links/forms; inspect the actual DOM when testing.

## 3. Being Able to Navigate Does Not Mean Being Able to Read the DOM

**SOP** governs JavaScript's access to data and the DOM across origins. The browser may allow a context to **request changing an iframe's URL** while prohibiting it from **reading the cross-origin document after navigation**.

Suppose the parent is at `https://shop.example.test` and the child is at `https://pay.partner.test`:

```js
const payment = document.getElementById("payment");

// Allowed to request navigation on the iframe element in the parent DOM:
payment.src = "https://pay.partner.test/checkout";

// Not allowed to freely read the cross-origin document's DOM:
try {
  console.log(payment.contentWindow.document.title);
} catch (error) {
  console.log(error.name); // Usually "SecurityError"
}

// Valid communication via a mechanism designed for cross-origin use:
payment.contentWindow.postMessage(
  { type: "REQUEST_CHECKOUT_STATUS" },
  "https://pay.partner.test"
);
```

For `iframe.contentDocument`, the browser typically returns `null` when the document is cross-origin; reading `iframe.contentWindow.document` usually throws a security error. Never rely on being able to access the **initial `about:blank`** to infer permissions over the target document.

### When an Iframe Wants to Navigate Its Parent or Top-Level

A child frame may hold references to `window.parent` and `window.top`, but having a reference **does not grant cross-origin DOM read access**. Requesting navigation of the parent/top via `top.location` or `target="_top"` must satisfy navigation constraints:

1. **Source–target relationship:** same/cross origin, ancestor/navigable relationship.
2. **User activation:** valid user interaction (such as a direct click) may be required when a cross-origin iframe wants to navigate top.
3. **Sandbox flags:** a sandboxed iframe generally cannot navigate top unless restrictions are appropriately relaxed.
4. **Other browser policies:** the final decision depends on the engine, version, auto-navigation restriction features, and activation state.

In particular, **do not assume** a cross-origin iframe automatically setting `top.location.href` will always succeed; conversely, do not conclude SOP blocks **all** top navigation. SOP and navigation policies are two distinct layers of control.

A `target="_top"` click may be permitted in contexts where automated script navigation is blocked. However, user activation **must not be viewed as a way to bypass sandboxing**.

## 4. Navigation, Origin, Site, and Document Lifecycle

A navigation may preserve or change a document's origin:

| Navigation | Origin Relationship | Consequence |
| --- | --- | --- |
| `https://shop.example.test/a` → `/b` | Same-origin | Path changes do not change origin; cross-document navigation can still create a new document |
| `https://shop.example.test` → `https://api.example.test` | Cross-origin, usually same-site | Different subdomain; SOP still restricts DOM access |
| `https://shop.example.test` → `https://pay.partner.test` | Cross-origin, cross-site | May use a different renderer; third-party cookies follow additional rules |
| `https://shop.example.test` → `http://shop.example.test` | Cross-origin due to scheme | May also be subject to mixed content controls |
| Iframe → `data:text/html,...` | Typically gets a new opaque origin | Not considered same-origin with the parent |
| Standard `srcdoc` iframe | Usually inherits the parent's origin | Risky if embedding untrusted HTML/scripts |
| Sandboxed iframe missing `allow-same-origin` | Origin is forced to opaque | Cannot read DOM even if the URL shares the parent's origin |

### Same-Document and Cross-Document Navigation

- **Same-document navigation:** changing the fragment (`#section`) or using the History API within browser limits can alter the URL/history **without creating a new document**.
- **Cross-document navigation:** typically creates or activates another document; DOM, scripts, and origin are evaluated for that document.
- **HTTP redirects:** an initial URL can lead to a different origin after a 3xx response; inspect the **final destination**, not just the initial `src`.
- **Back/forward and BFCache:** navigating back in history sometimes restores a previous document and state; do not assume every navigation initializes all variables from scratch.

**Process isolation does not replace web security policies.** Site Isolation in multi-process browsers may place cross-site frames into separate renderers, but PIDs do not govern DOM access, `postMessage`, or top navigation permissions.

## 5. Sandbox Restricts Behavior Inside an Iframe

The `sandbox` attribute applies a set of restrictions to iframe content. When an empty `sandbox` is declared, the browser enforces default sandbox restrictions; `allow-...` tokens selectively relax individual capabilities.

```html
<!-- Untrusted content: strict restrictions -->
<iframe title="Preview" sandbox
  src="https://preview.partner.test/document"></iframe>

<!-- Widget needing scripts, but not top navigation -->
<iframe title="Widget" sandbox="allow-scripts"
  src="https://widget.partner.test/embed"></iframe>

<!-- Checkout flow that may need forms and top navigation on user click -->
<iframe title="Checkout"
  sandbox="allow-scripts allow-forms allow-top-navigation-by-user-activation"
  src="https://pay.partner.test/checkout"></iframe>
```

| Token | Effect | Considerations |
| --- | --- | --- |
| Empty `sandbox` | Enables default restrictions for scripts, forms, top navigation, and origin | Third-party apps may fail to run without required permissions |
| `allow-scripts` | Allows scripts to run inside the iframe | **Does not automatically grant** same-origin or top-navigation rights |
| `allow-same-origin` | Removes forcing the document into an opaque origin | Combined with `allow-scripts` on a **same-origin** iframe, scripts can remove the sandbox and reload |
| `allow-forms` | Relaxes form submission restrictions | Server still requires authentication, authorization, and CSRF defenses |
| `allow-top-navigation` | Relaxes sandbox restrictions for top-level navigation | Grant only when genuinely needed; browser rules still apply |
| `allow-top-navigation-by-user-activation` | Relaxes top navigation during operations with appropriate user activation | Reduces risk of automatic redirection but does not replace URL validation |
| `allow-popups` | Relaxes opening new tabs/popups | Popups may inherit sandbox restrictions |
| `allow-popups-to-escape-sandbox` | Allows new popups not to inherit the sandbox | Should be reserved for trusted, explicitly designed flows |
| `allow-downloads` | Relaxes download restrictions if supported by the browser | Does not verify file safety |

**Common design flaw:** `sandbox="allow-scripts allow-same-origin"` is **not** a reliable isolation mechanism for untrusted HTML/JavaScript served from the **same origin** as the parent. With script execution and same-origin privileges, the iframe can manipulate the sandbox attribute on the parent element and reload to weaken restrictions.

**Behavior when modifying the attribute:** adding or removing `sandbox` on an iframe does not necessarily alter the sandbox flags of the **currently displayed document** immediately; reload or re-navigate the iframe before verifying.

### Top-Navigation Decisions

| Condition | Verification Expectation |
| --- | --- |
| Empty `sandbox` | Top navigation from the iframe is normally blocked |
| `sandbox="allow-scripts"` | Scripts run, but top navigation remains restricted by the sandbox |
| `allow-top-navigation-by-user-activation` | Can navigate top when appropriate user activation is present |
| `allow-top-navigation` | Relaxes the sandbox's top-navigation restriction; other browser rules still apply |
| Cross-origin iframe **without** sandbox | Top-navigation ability may still depend on user activation and browser policy |

## 6. Framing Policies: What Does the Parent Control, What Does the Child Control?

Suppose `https://shop.example.test` embeds `https://pay.partner.test`. There are two independent CSP policies:

```mermaid
flowchart LR
    P["Parent: shop.example.test"] -->|"iframe navigation"| C["Child: pay.partner.test"]
    P --- A["CSP frame-src:<br/>which sources the parent may embed"]
    C --- B["CSP frame-ancestors:<br/>who may embed the child"]
    C --- X["X-Frame-Options:<br/>framing restriction"]
```

### `frame-src`: Parent Side

Parent response header:

```http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://pay.partner.test
```

`frame-src` restricts **the document sources the parent is allowed to load into frames**. If omitted, the browser falls back to `child-src`/`default-src` where applicable.

### `frame-ancestors` and `X-Frame-Options`: Child Side

Child response header:

```http
Content-Security-Policy: frame-ancestors https://shop.example.test
```

If the child is a sensitive page that **must not be framed**:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors` checks all ancestors in the frame tree, not just the immediate parent, and must be delivered via an **HTTP response header**; declaring it inside `<meta http-equiv="Content-Security-Policy">` has no effect for this directive. `X-Frame-Options` with `DENY`/`SAMEORIGIN` can be used as a compatibility layer.

| Mechanism | Who Declares It? | What It Decides |
| --- | --- | --- |
| CSP `frame-src` | Parent | May the parent embed documents from this source? |
| CSP `frame-ancestors` | Child | Does the child allow being embedded by those ancestor origins? |
| `X-Frame-Options` | Child | Does the child allow framing under the XFO policy? |
| `iframe sandbox` | Parent | Restricts capabilities of the document inside the frame |
| CORS | Server serving resources via CORS | Can cross-origin JavaScript read the response via CORS? |

**CORS is not a default prerequisite for loading an HTML document into an iframe.** Cross-origin HTML can be rendered if framing policies and browser rules permit, though the DOM remains protected by SOP. Beyond the mechanisms in the table, mixed content and other embedding/resource policies (such as COEP/CORP in relevant scenarios) can also block resources; inspect the exact DevTools error.

### The `load` Event Does Not Guarantee Successful Embedding

On an iframe, the browser may fire `load` **even when the request fails**, to avoid leaking information via cross-origin error-probing channels. Therefore, **`iframe.onload` is not proof that the child content rendered successfully**. Always verify Network responses, Console messages, and server framing policies.

## 7. Cookies, SOP, CORS, and CSRF During Iframe Navigation

Navigating to a document typically generates an **HTTP request**. The browser evaluates cookies according to attributes such as `Domain`, `Path`, `Secure`, `SameSite`, third-party cookie rules, and partitioning. Cookie-sending rules **are not identical** to SOP: two origins on different ports can share host cookies because cookies are not scoped by port like origins are.

A CSRF scenario:

1. The user has an active session at `https://bank.example.test`.
2. `https://blog.other.test` embeds a frame or creates a form pointing to the bank's URL.
3. The browser decides whether to attach cookies based on request context and cookie policy.
4. **If** the request carries valid credentials and the server lacks defenses, a state-changing endpoint can be abused.

**SOP does not guarantee a request will not be sent.** It primarily restricts web code from reading or manipulating cross-origin data; CORS governs reading HTTP responses under the CORS mechanism. The browser may render cross-origin HTML inside an iframe, and the server must still enforce **authentication, authorization, CSRF protection, and avoid state-changing GET actions**.

The server can use CSRF tokens and verify `Origin`/`Referer`, combined with `SameSite` cookies and Fetch Metadata where appropriate. Do not assume every navigation includes `Origin`; fallback handling when the header is missing must be explicitly designed.

### Fetch Metadata Reveals Request Context

An iframe navigation request on supporting browsers may carry:

```http
Sec-Fetch-Dest: iframe
Sec-Fetch-Mode: navigate
Sec-Fetch-Site: cross-site
```

`Sec-Fetch-Site` reflects the site/context relationship of the request; depending on source and target, it can be `same-origin`, `same-site`, `cross-site`, or `none`. `Sec-Fetch-User` only appears under eligible navigation/user activation conditions; **do not treat the absence of this header as a default error**. Fetch Metadata helps filter anomalous requests, but it is **not an authentication mechanism**.

## 8. Common Risks Related to Frame Navigation

### A. Clickjacking: Sensitive Pages Being Framed

A malicious page can create an iframe containing a money-transfer, order-confirmation, or permission-granting UI, then use CSS alignment or overlays to trick clicks. Even though the browser enforces SOP between the two sites, that **does not stop the user from interacting with the embedded UI**.

Defense in the sensitive page's response:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If legitimate embedding is required, replace `'none'` with an allowlist of permitted ancestor origins after assessing the risk. CSRF protection and authentication/authorization remain essential.

**Do not rely solely on JavaScript framebusting** such as:

```js
if (window.top !== window.self) {
  window.top.location = window.location;
}
```

The browser may block top navigation from an iframe due to sandboxing, cross-origin restrictions, or lack of user activation. Scripts may also be blocked or fail to run. **Server-issued security headers** are the primary anti-framing defense.

### B. Open Redirect or Top Navigation to a User-Controlled URL

Dangerous snippet:

```js
// WRONG: destination next comes directly from the query string
const next = new URLSearchParams(location.search).get("next");
if (next) {
  window.top.location.href = next;
}
```

If top navigation permission is granted, an attacker can abuse the `next` parameter to redirect the user to a phishing website. The fact that the iframe cannot read the top-level DOM **does not eliminate** the navigation risk.

Example restricting internal navigation flows:

```js
const allowedPaths = new Set([
  "/account",
  "/orders",
  "/checkout/complete"
]);

const next = new URLSearchParams(location.search).get("next");
if (next && allowedPaths.has(next)) {
  window.location.assign(next); // Navigates only the current frame
} else {
  console.warn("Invalid navigation target");
}
```

In real applications, **the server must also validate redirect targets**, restrict scheme/origin and path, and account for redirect chains where appropriate. Avoid checking hostnames with `startsWith()` or `includes()` on raw URL strings; `https://shop.example.test.attacker.test` does not share a host with `https://shop.example.test`. When validating absolute URLs, use `new URL()` and a canonical allowlist.

### C. Iframe Navigated After a `postMessage` Handshake

A parent may hold a reference to `iframe.contentWindow` while the iframe navigates across multiple documents. The `WindowProxy` target still represents the frame, but **the origin of the document inside may change**. Trusting an initial handshake and skipping subsequent origin checks can cause the app to leak data or process forged messages.

```js
const widget = document.getElementById("widget");
const trustedOrigin = "https://widget.partner.test";

window.addEventListener("message", (event) => {
  // Verify on EVERY message.
  if (event.origin !== trustedOrigin) return;
  if (event.source !== widget.contentWindow) return;
  if (!event.data || event.data.type !== "WIDGET_READY") return;

  // Continue validating schema and action permissions.
  widget.contentWindow.postMessage(
    { type: "SHOW_SUMMARY" },
    trustedOrigin
  );
});
```

Rules:

- **Sending:** use an exact `targetOrigin`; avoid `"*"` for sensitive data.
- **Receiving:** verify `event.origin`, `event.source`, message type, schema, and session context.
- **After navigation:** never assume previously verified origins or permissions still hold.
- **Opaque origins:** multiple distinct sources can serialize to `"null"`; never trust arbitrary messages with `event.origin === "null"`.

### D. New Tabs and `window.opener`

With `target="_blank"`, a new tab can retain a relationship to its opening window in certain cases. Even though SOP restricts cross-origin DOM reading, an opener reference can create additional navigation manipulation surface if preserved. For external resources:

```html
<a
  href="https://docs.partner.test/"
  target="_blank"
  rel="noopener noreferrer">
  View external documentation
</a>
```

Modern browsers may default to `noopener` for `target="_blank"`, yet specifying `rel="noopener"` explicitly communicates intent. **COOP** (`Cross-Origin-Opener-Policy`) also controls relationships between top-level browsing contexts where appropriate; it **does not replace** `frame-ancestors` for clickjacking protection.

### E. XSS and DOM Injection via Iframe or URL

If an application concatenates untrusted HTML into `iframe.srcdoc`, `innerHTML`, or uses uncontrolled `javascript:` URLs, malicious scripts can execute in dangerous contexts. You should:

- Avoid placing untrusted HTML into same-origin `srcdoc`; prefer separate origins and strict sandboxing.
- Use context-appropriate encoding/sanitization, safe DOM APIs, and proper CSP.
- Apply **Trusted Types** on supported DOM injection sinks when application architecture permits.
- Validate URL schemes and never unconditionally accept `javascript:`, `data:`, or `blob:` from user input.

These measures address **XSS and dangerous data handling**; they complement navigation and frame isolation controls.

## 9. Lab: Verifying Frame Navigation with Two Local Origins

This lab uses two origins sharing a host but differing by port:

```text
Parent: http://127.0.0.1:8080/
Child : http://127.0.0.1:8081/
```

They are **cross-origin due to different ports**. This setup lets you test SOP, navigation, and sandboxing, though it **does not fully simulate** real-world cross-site/third-party cookie scenarios.

### Setting Up Servers with Node.js

With Node.js 18+, create `frame-lab.mjs` on your test machine and run `node frame-lab.mjs`. The program serves pages only on the loopback address:

```js
import http from "node:http";

const host = "127.0.0.1";
const parentPort = 8080;
const childPort = 8081;

const parentPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Parent - frame navigation lab</title>
<h1>Parent: http://127.0.0.1:8080</h1>
<p>Open DevTools → Network and Console.</p>
<button id="inspect">Read iframe DOM</button>
<button id="navigate">Change iframe src</button>
<button id="message">Send postMessage</button>
<button id="sandbox">Enable sandbox</button>
<button id="reset">Remove sandbox and reload</button>
<iframe id="child" title="Lab frame"
  src="http://127.0.0.1:8081/child"
  width="700" height="260"></iframe>
<script>
  const frame = document.querySelector("#child");
  const childOrigin = "http://127.0.0.1:8081";

  document.querySelector("#inspect").onclick = () => {
    try { console.log(frame.contentWindow.document.title); }
    catch (e) { console.log("SOP blocked:", e.name); }
  };
  document.querySelector("#navigate").onclick = () => {
    frame.src = childOrigin + "/child?from=parent";
  };
  document.querySelector("#message").onclick = () => {
    frame.contentWindow.postMessage({ type: "PING" }, childOrigin);
  };
  document.querySelector("#sandbox").onclick = () => {
    frame.setAttribute("sandbox", "allow-scripts");
    frame.src = childOrigin + "/child?sandbox=1";
  };
  document.querySelector("#reset").onclick = () => {
    frame.removeAttribute("sandbox");
    frame.src = childOrigin + "/child?reset=1";
  };
  window.addEventListener("message", (event) => {
    if (event.origin !== childOrigin) return;
    if (event.source !== frame.contentWindow) return;
    if (event.data?.type !== "PONG") return;
    console.log("Received valid PONG:", event.data);
  });
</script>
</html>`;

const childPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Child - frame navigation lab</title>
<h2>Child: http://127.0.0.1:8081</h2>
<p><a href="/child?mode=self" target="_self">
  Navigate _self (inside iframe)
</a></p>
<p><a href="http://127.0.0.1:8080/?via=top" target="_top">
  Try _top navigation on user click
</a></p>
<button id="auto">Schedule top navigation after 8 seconds</button>
<script>
  document.querySelector("#auto").addEventListener("click", () => {
    setTimeout(() => {
      try { top.location.href = "http://127.0.0.1:8080/?via=timer"; }
      catch (e) { console.log("Top navigation blocked:", e.name); }
    }, 8000);
  });
  window.addEventListener("message", (event) => {
    if (event.origin !== "http://127.0.0.1:8080") return;
    if (event.source !== parent) return;
    if (event.data?.type !== "PING") return;
    parent.postMessage({ type: "PONG", mode: location.search }, event.origin);
  });
</script>
</html>`;

function serve(port, body) {
  http.createServer((request, response) => {
    const base = "http://" + host + ":" + port;
    const parsed = new URL(request.url, base);
    response.setHeader("Content-Type", "text/html; charset=utf-8");
    response.setHeader("Cache-Control", "no-store");
    if (port === childPort && parsed.searchParams.has("deny")) {
      response.setHeader("Content-Security-Policy", "frame-ancestors 'none'");
    }
    response.end(body);
  }).listen(port, host, () => {
    console.log("Server listening: http://" + host + ":" + port + "/");
  });
}

serve(parentPort, parentPage);
serve(childPort, childPage);
```

During sandbox-toggling tests, **the child document is assigned an opaque origin** when the sandbox lacks `allow-same-origin`. Consequently, the parent may ignore `PONG` messages from the child after enabling sandbox: `event.origin` becomes `"null"`, which does not match the expected partner origin. That is **a defense working as intended**, not a reason to relax origin validation.

### Experiment A — SOP Differs from Navigation Request Permissions

1. Open `http://127.0.0.1:8080/` and DevTools → **Console/Network**.
2. Click **Read iframe DOM**; expect `SecurityError` because parent and child are on different ports.
3. Click **Change iframe src**; Network shows a new navigation request to the child. The parent can navigate the iframe element even though it cannot read the child's DOM.
4. Click **Send postMessage**; without sandboxing, the parent receives `PONG` after verifying `origin` and `source`.

**Key takeaway:** SOP restricts cross-origin data reading; it does not mean prohibiting setting `src` on an iframe owned by the parent.

### Experiment B — `_self`, `_top`, and Sandbox

1. Inside the child, click `_self`; observe the URL **inside the iframe** change while the top-level URL remains unchanged.
2. Click `_top` **without** sandbox enabled; record whether the browser allows top-level navigation on a user click. If the top page changes, reopen `http://127.0.0.1:8080/`.
3. Click **Enable sandbox** in the parent and click `_top` again. Because only `allow-scripts` is present, top navigation is expected to be restricted. Read the Console error.
4. In DevTools → **Elements**, edit sandbox to `allow-scripts allow-top-navigation-by-user-activation` and **reload the iframe** before retrying `_top`.
5. Click **Schedule top navigation after 8 seconds** and observe whether the browser blocks the attempt once user activation expires. If you prefer the page not to navigate away, you can skip this step.
6. Click **Remove sandbox and reload** to return to the initial state.

**Evaluation:** Top-navigation results also depend on browser engine, version, and origin relationships. Record the browser/version, sandbox tokens, user interaction, and Console messages; do not treat one successful attempt as a permanent capability.

### Experiment C — `frame-ancestors` Policy Blocking Framing

In the parent's Console, after removing sandbox:

```js
const frame = document.getElementById("child");
frame.src = "http://127.0.0.1:8081/child?deny=1";
```

The child server returns:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Inspect **Network → Headers** and the CSP error in **Console**. The frame is expected not to embed even though the request URL is valid and the parent assigned `src`. Then open `http://127.0.0.1:8081/child?deny=1` **directly** in a top-level tab: `frame-ancestors 'none'` **does not prevent direct top-level access**.

### Experiment D — Fetch Metadata and CORS

In Network, select the iframe request:

- Inspect `Sec-Fetch-Dest` and `Sec-Fetch-Mode` (if sent by the browser); document navigation into an iframe typically corresponds to `iframe` and `navigate`.
- Inspect `Sec-Fetch-Site`. Two different ports on `127.0.0.1` over the same scheme are **cross-origin** yet may be **same-site**; do not conflate the two results.
- In the child's Console, try `fetch("http://127.0.0.1:8080/")`. The lab server adds no CORS headers, so JavaScript cannot read the cross-origin response under CORS; that does not prove iframe document navigation is blocked.
- To verify third-party cookies, set up an environment with two distinct **sites** and explicitly configured cookies. Two local ports do not adequately represent a cross-site context.

### Sample Observation Table

| Experiment | Condition | Browser Observation | Underlying Mechanism |
| --- | --- | --- | --- |
| Parent reads child DOM | Cross-origin via different port | Console: … | SOP |
| Parent changes `iframe.src` | Cross-origin | Network/URL: … | Iframe element navigation |
| Child clicks `_top` | No sandbox; with user activation | Top URL/Console: … | Navigation policy |
| Child clicks `_top` | `sandbox="allow-scripts"` | Console: … | Sandbox top-navigation flag |
| Parent embeds `?deny=1` | Child returns CSP `frame-ancestors 'none'` | Network/Console: … | Anti-framing policy |
| Child calls `fetch()` on parent | No CORS response headers | Console: … | SOP/CORS for reading responses |

## 10. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “The parent created the iframe, so it can read all of the iframe's content.” | The parent owns the element, but a cross-origin document remains protected by SOP. |
| “CORS must be enabled for cross-origin HTML to load in an iframe.” | Iframe document navigation and JavaScript reading responses via CORS are two separate mechanisms. |
| “SOP forbids all cross-origin navigation.” | Navigation has its own rules; top-level navigation from iframes in particular depends on user activation/sandboxing. |
| “Sandbox only blocks JavaScript.” | Sandbox also controls origin, forms, top navigation, popups, and many other behaviors. |
| “`allow-scripts allow-same-origin` is always a safe sandbox configuration.” | Dangerous for untrusted content on the **same origin**, as scripts can remove the sandbox and reload. |
| “`frame-src` and `frame-ancestors` mean the same thing.” | The parent uses `frame-src`; the child uses `frame-ancestors` to control who may embed it. |
| “The iframe firing `load` means the content loaded successfully.” | `load` is insufficient proof; check Headers, Console, and rendering. |
| “If an iframe is separated into its own process by Site Isolation, CSP is unnecessary.” | Renderer isolation does not replace web policies and clickjacking defenses. |
| “If CORS blocks the response, a CSRF request cannot cause harm.” | The server can still receive the request and execute side effects before the browser blocks JavaScript from reading the response. |

## 11. Self-Check Questions

**Question 1.** Parent `https://app.example.test` embeds child `https://widget.partner.test`. Can the parent change `iframe.src`? Can it read `iframe.contentWindow.document.cookie`?

**Answer:** The parent can request navigation on its own iframe element. Once the child loads cross-origin, SOP prevents the parent from reading the child's DOM/cookies as if same-origin.

**Question 2.** An iframe has `sandbox="allow-scripts"`, and the user clicks a `target="_top"` link. Will top-level navigation definitely happen?

**Answer:** No. `allow-scripts` does not relax top-navigation restrictions; an appropriate token must be configured, subject to browser and user-activation rules.

**Question 3.** Why does `frame-ancestors 'none'` block framing while still allowing users to visit that URL at the top level?

**Answer:** The directive governs whether the document **can be embedded in a frame**, not standalone top-level navigation.

**Question 4.** An iframe communicated successfully via `postMessage`, then navigated to an untrusted site. What must the parent check on subsequent messages?

**Answer:** Re-verify `event.origin`, `event.source`, message type and schema, session, and relevant permissions; send using an exact `targetOrigin`.

**Question 5.** Why are SOP, CORS, and Site Isolation insufficient to protect a payment form against clickjacking?

**Answer:** They do not necessarily prevent an attacker from **embedding the interface to trick users into clicking**. Sensitive pages must deploy `frame-ancestors`/XFO and appropriate server-side defenses.

## 12. Summary

**Frame navigation** determines **where** a URL/document is opened, shaped by targets, the frame tree, sandboxing, user activation, and browser policies. **Navigation permission** differs from **post-navigation content read permission**: SOP protects the DOM; Site Isolation separates processes where applicable; CSP `frame-src`, CSP `frame-ancestors`, and X-Frame-Options govern framing validity; cookies, CSRF tokens, and server-side checks protect application state.

When investigating an issue, identify **which frame initiated**, **which frame received the navigation**, **the final origin after redirects**, **which sandbox flags are active**, **whether user activation was present**, **what parent/child headers declare**, and **what Console/Network recorded**. These questions distinguish SOP, CORS, sandbox, CSP, XFO, and application logic issues.

## References

1. [WHATWG HTML Standard — Navigating navigables](https://html.spec.whatwg.org/multipage/browsing-the-web.html#navigating-across-documents): the navigable, navigation, document, and history model.
2. [WHATWG HTML Standard — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element): `src`, `srcdoc`, sandboxing, and embedding behavior.
3. [MDN — iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe): sandbox tokens, origins, and navigation.
4. [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): access boundaries between cross-origin Windows/documents.
5. [MDN — CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src) and [CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): framing policies from both sides.
6. [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): protecting sensitive pages from being embedded.
7. [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): cross-origin communication with origin/source verification.
8. [MDN — Sec-Fetch-Dest](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Dest) and [Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site): observing request context.
9. [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html): framing controls and limits of framebusting.
10. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): application-layer CSRF defenses.
