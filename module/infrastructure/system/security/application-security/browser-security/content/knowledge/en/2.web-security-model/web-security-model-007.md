# Sandbox Boundary: Isolation Boundaries in the Browser

In web application security, a **sandbox boundary** is a boundary restricting what a document, JavaScript snippet, or browsing context is allowed to read, modify, call, and control. Browsers enforce multiple boundary layers simultaneously: **origin**, the **Same-Origin Policy (SOP)**, `<iframe sandbox>` capabilities, resource access policies, cookie and storage permissions, as well as certain process-level isolation mechanisms.

This topic belongs to the **Web Security Model** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. Understanding the sandbox boundary accurately helps determine when third-party code can affect an application, why CORS does not replace SOP, and how to combine CSP, Trusted Types, and security headers with XSS, CSRF, and clickjacking defenses.

## 1. Learning Objectives and Threat Model

After this lesson, you can:

1. Distinguish **origin**, **site**, **browsing context**, and **sandbox**; identify access boundaries across parent pages, iframes, and APIs.
2. Explain what a sandboxed document can and cannot do, including when `allow-*` tokens are granted.
3. Design cross-origin communication flows using `postMessage` with sender and data validation.
4. Distinguish the limits of SOP, CORS, CSP, and cookies to avoid misusing defensive mechanisms.
5. Verify actual boundary behavior using the browser and DevTools.

Consider application `https://app.example.com` integrating a widget from `https://widget.example.net` and calling an API at `https://api.example.com`. The widget may contain compromised code or belong to a less-trusted party. The design question is: **can the widget read the application's DOM, tokens, or cookies; can it send messages, open new windows, issue HTTP requests, or redirect the parent page?**

A useful sandbox boundary must answer **which specific capabilities are blocked**, rather than vaguely asserting that content "has been sandboxed".

## 2. Origin Is the Foundational Boundary

An **origin** consists of the tuple **scheme + hostname + port**. Two URLs are same-origin when all three components match (accounting for protocol default ports).

| URL compared to `https://app.example.com` | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/home` | Yes | Different path, yet same scheme, host, and default port 443 |
| `https://app.example.com:443/api` | Yes | Port 443 is the default port for HTTPS |
| `https://api.example.com/data` | No | Different hostname |
| `http://app.example.com/home` | No | Different scheme |
| `https://app.example.com:8443/home` | No | Different port |
| `https://widget.example.net` | No | Different hostname and cross-site |

**Site** serves rules such as `SameSite` cookies and is typically based on scheme and *registrable domain* (e.g., `example.com`), **not** on port. Therefore `https://app.example.com` and `https://api.example.com` are usually **same-site yet cross-origin**. Similarly, `http://localhost:3000` and `http://localhost:4000` are cross-origin even though differing ports do not create a site difference. Never equate "cross-origin" with "cross-site".

Some URLs follow special origin rules. For instance, `data:` documents typically receive an **opaque origin** (an origin not matching any standard origin), whereas `about:blank` may inherit the origin of its creator context. Therefore, examine how the document is created and the active sandbox policy rather than inferring solely from the URL string.

### What Does SOP Restrict?

The **Same-Origin Policy** prevents JavaScript at one origin from arbitrarily reading or modifying sensitive data of another origin, such as the DOM of a cross-origin iframe, the response body of a `fetch` without CORS permission, or the other origin's `localStorage`.

SOP **does not** mean every cross-origin interaction is blocked. The browser can still load images, embed iframes, submit forms, generate certain HTTP requests, and exchange messages via `postMessage` under their respective rules. Sending a network request is **different** from allowing JavaScript to read that request's response.

```mermaid
flowchart LR
    A["Application page<br/>app.example.com"] -->|"embeds iframe"| B["Widget<br/>widget.example.net"]
    A <-->|"postMessage (validate origin + data)"| B
    A -->|"fetch: reads governed by CORS"| C["API<br/>api.example.com"]
    B -->|"can initiate requests;<br/>server must still authenticate"| C
    B -. "SOP blocks reading parent DOM" .-> A
```

## 3. Different Layers of Boundaries

| Mechanism | Boundary or permission controlled | Does not guarantee by itself |
| --- | --- | --- |
| **SOP** | Cross-origin DOM/data reading and writing; restricts reading network responses | Absolute blocking of cross-origin request emission |
| **`iframe sandbox`** | Reduces script, form, popup, navigation, origin identity capabilities… depending on tokens | Network firewall or server authentication mechanism |
| **CORS** | Server specifies which origins' JavaScript may **read cross-origin responses** | CSRF protection; opening iframe DOM access |
| **CSP** | Restricts script sources, connections, iframes, embedded objects, ancestors…; includes `sandbox` directive | Fixing API authorization logic; eliminating all XSS |
| **Trusted Types** | Reduces risk of passing untrusted strings into dangerous DOM sinks | Replacing input validation, output encoding, and CSP |
| **Cookie attributes** | When cookies are sent/read by JavaScript; binds site, domain, and transport | Replacing CSRF tokens and authorization checks |
| **COOP / COEP / CORP** | Certain window relationships and cross-origin resource embedding | Replacing `iframe sandbox` or SOP |
| **Site Isolation** | Strengthens page separation across browser processes on supported systems | Application logic API contract; process model may vary |

**Correct mental model:** these layers complement each other. The browser sandbox limits privileges of the code execution context; origin and SOP govern data access; CORS determines response exposure through browser APIs; the server remains ultimately responsible for authentication, authorization, CSRF protection, and business-logic controls.

## 4. `iframe sandbox`: Granting Only Necessary Capabilities

HTML lets a parent page reduce an iframe's capabilities:

```html
<iframe
  src="https://widget.example.net/embed"
  sandbox=""
  title="Third-party widget"
  loading="lazy">
</iframe>
```

The presence of the `sandbox` attribute with an empty value **enables the default restriction set**: scripts, forms, popups, certain navigations, and other capabilities are blocked; the document is also placed in an **opaque origin** unless permitted to keep its origin. **Omitting the `sandbox` attribute** is completely different from `sandbox=""`.

Individual capabilities can be re-enabled with tokens. Some common tokens:

| Token | Main effect | Considerations |
| --- | --- | --- |
| `allow-scripts` | Allows scripts inside the iframe to run | Scripts can still initiate requests or send `postMessage` |
| `allow-same-origin` | Does not force the document into an opaque origin; keeps the document's real origin | Does not mean "make same-origin with parent"; dangerous when combined with scripts on content genuinely same-origin with parent |
| `allow-forms` | Allows form submission | Can impact receiving systems; requires server-side CSRF protection |
| `allow-popups` | Allows opening popups per browser rules | Increases navigation and phishing surface |
| `allow-popups-to-escape-sandbox` | Allows newly opened popups not to inherit sandbox restrictions | Grant only after evaluating the need |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation when user activation occurs | Reduces protection against unwanted redirects |
| `allow-downloads` | Allows downloads in supported scenarios | Can trigger unwanted downloads if content is untrusted |

This list does not cover every token or every implementation difference across browsers. **The principle is least privilege** and testing the exact required features on target browsers.

For example, if a widget only needs to render dynamic UI without forms, popups, or top-level navigation:

```html
<iframe
  src="https://widget.example.net/embed"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  title="Dashboard">
</iframe>
```

With this configuration, the widget's scripts can run, yet the iframe document typically has an **opaque origin**. The parent page still cannot arbitrarily read the iframe's DOM, and the widget itself lacks permission to read the parent's DOM. The `event.origin` value of messages from an opaque-origin iframe is typically the string `"null"`.

### Why Does `allow-scripts allow-same-origin` Require Careful Review?

Consider a **dangerous** case: an iframe points to content genuinely **same-origin with the parent page**, and is granted both `allow-scripts` and `allow-same-origin`. Code inside the iframe can access the same-origin DOM, remove the `sandbox` attribute from its own iframe element via the parent, and reload; this nullifies the sandbox restriction goal. **Never use this token pair to isolate untrusted content that shares an origin with the application.**

When the iframe lives on a **different origin** (ideally a separate site that does not share cookies), that token pair may be used intentionally if the widget needs its real origin for storage, CORS, and origin-verified communication. In that case, SOP still prevents the iframe from accessing the parent DOM, while other sandbox restrictions continue applying per the tokens. However, keeping its real origin means the widget holds privileges over resources at **its own origin**, so risks on that side must be evaluated.

If content consists of user-uploaded HTML, a good option is serving it from a **dedicated origin** and granting minimal tokens, possibly only `allow-scripts` if needed. Never host untrusted content on the same origin as the main application and treat sandboxing as the sole defense.

**Note:** even a sandboxed iframe can still load certain resources or issue requests per its allowed capabilities. It is not a blanket network blocker. When destinations must be constrained, also consider `connect-src`, `img-src`, and `form-action` in an appropriate CSP alongside server-side checks.

## 5. Communicating Across Boundaries with `postMessage`

When two cross-origin frames need to exchange data, use `window.postMessage` to send structured messages. Safe receiver rules include:

- Verify `event.origin` matches the expected origin if that origin is not opaque.
- Verify `event.source` matches the expected window/iframe object.
- Validate message type, data types, and value ranges; ignore unknown types.
- Use a **specific** `targetOrigin` on the sender side instead of `"*"` when the target origin is known.
- Never treat message contents as trusted HTML, executable commands, or proof of business-level authorization.

For example, application page `https://app.example.com` embeds a widget on a **separate site** `https://widget.example.net`. The widget needs scripts and its real origin, so it is configured intentionally:

```html
<iframe
  id="partner-widget"
  src="https://widget.example.net/embed"
  sandbox="allow-scripts allow-same-origin"
  title="Partner widget">
</iframe>

<script>
  const frame = document.querySelector("#partner-widget");
  const widgetOrigin = "https://widget.example.net";

  window.addEventListener("message", (event) => {
    if (event.origin !== widgetOrigin) return;
    if (event.source !== frame.contentWindow) return;

    const data = event.data;
    if (!data || typeof data !== "object" || Array.isArray(data)) return;
    if (data.type !== "widget:resize") return;
    if (!Number.isInteger(data.height)) return;
    if (data.height < 200 || data.height > 800) return;

    frame.style.height = data.height + "px";
  });
</script>
```

The widget side sends the message:

```javascript
window.parent.postMessage(
  { type: "widget:resize", height: 420 },
  "https://app.example.com"
);
```

Here `event.source` pins the exact iframe instance, `event.origin` pins the widget's origin, structural validation pins the message semantics, and the 200–800 px range prevents abnormal height values. In practice, for messages with higher impact (such as payments), the server must verify transaction state rather than trusting client-side `postMessage`.

**Case of an opaque-origin iframe:** if `sandbox="allow-scripts"` is used without `allow-same-origin`, `event.origin` can be `"null"`. Never treat `"null"` as a trusted origin, because many other opaque-origin documents share this exact string representation. Bind `event.source` to the created iframe, validate data strictly, and use nonces/session capabilities or a `MessageChannel` when stronger protocol trust is required. When sending **to** an opaque-origin window, `targetOrigin="*"` may be necessary because no concrete target origin can be expressed; only send low-sensitivity data within a controlled flow, and never broadcast secrets.

## 6. Boundaries Related to Cookies, APIs, and Resources

### Cookies Follow Cookie Rules, Not DOM Readability

`HttpOnly` blocks JavaScript from reading cookies via `document.cookie`, yet the browser can still attach cookies to **eligible HTTP requests**. `Secure` requires a secure channel (with browser-defined local development exceptions). `SameSite=Lax/Strict/None` affects cookie transmission in cross-site contexts; `SameSite=None` normally requires `Secure`. `Path` and `Domain` define cookie scope, yet **Path is not a strong security boundary between applications on the same origin**.

For example, `app.example.com` and `api.example.com` are two origins yet typically same-site. If a cookie uses `Domain=example.com`, multiple subdomains can receive that cookie under qualifying conditions; avoid granting unnecessarily broad scope. When appropriate, prefer host-only cookies, the `__Host-` name prefix, and corresponding secure attributes.

Never infer that being cross-origin automatically isolates all cookies. Conversely, **CORS does not decide whether cookies are sent**; cookies are governed by cookie policy, request credentials mode, and other browser protections.

### CORS Controls Response Reading, Not CSRF

Suppose code at `https://app.example.com` calls `fetch("https://api.example.com/profile")`. Because the API is cross-origin, the browser applies CORS to decide whether JavaScript may read the response. The API may return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

If cross-origin cookies are used, the client must choose an appropriate `credentials` mode (e.g., `credentials: "include"`) and the server must permit credentials properly. **Never** use `Access-Control-Allow-Origin: *` alongside credentialed responses. Requests failing CORS can still reach the server in some cases; for preflighted requests, the browser can block sending the main request if the preflight fails.

Therefore:

- **Preventing cross-origin data reads:** SOP + accurate CORS.
- **Preventing unauthorized side effects from browser-attached cookies:** CSRF tokens, appropriate `Origin`/`Referer` checks, `SameSite`, and server-side authentication/authorization.
- **Preventing unauthorized API operations:** permission checks on every endpoint, regardless of origin and CORS headers.

### Resource Isolation and New Windows

`Cross-Origin-Resource-Policy (CORP)` lets resources specify limits on `no-cors` loads from other sites/origins. `Cross-Origin-Embedder-Policy (COEP)` enforces conditions on embedded resources; `Cross-Origin-Opener-Policy (COOP)` can isolate browsing context groups between windows to reduce interaction via `window.opener`. These headers matter when an application requires **cross-origin isolation** and certain sensitive APIs, though overly strict settings can break valid widgets, images, or libraries.

For links opening new tabs, use `rel="noopener"` (and `noreferrer` if hiding the referrer is desired). Do not assume a popup is safe merely because it opens in a separate window.

## 7. Sandboxing Does Not Fix XSS, CSRF, or Clickjacking in the Main Application

An **XSS flaw executing directly in `app.example.com`** carries the privileges of the application's own origin. SOP does not protect an application from **code already running inside its own origin**. Likewise, embedding partner JavaScript via `<script src="https://third-party.example/script.js">` executes that code inside the **embedding page's** origin, without automatically sandboxing the script.

For untrusted data, prefer rendering as text:

```javascript
// User-supplied input:
const displayName = userInput;

// Good: does not interpret displayName as HTML.
element.textContent = displayName;

// Dangerous if userInput has not been properly processed:
// element.innerHTML = displayName;
```

If the application requires rich HTML, use a well-maintained HTML sanitizer and apply **Trusted Types** on supported DOM sinks; CSP helps restrict script execution paths without replacing safe data design. Trusted Types support varies across browsers, requiring compatibility testing and phased rollout.

Typical headers for a **main application page**:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-src https://widget.example.net; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
```

Meaning of key directives:

| Configuration | Purpose |
| --- | --- |
| `frame-src https://widget.example.net` | The application page is allowed to **embed** frames from this origin |
| `frame-ancestors 'none'` | The application page **does not allow other websites to embed it**; a clickjacking defense |
| `X-Frame-Options: DENY` | Legacy browser compatibility layer for anti-framing; CSP `frame-ancestors` is the more flexible mechanism |
| `object-src 'none'`, `base-uri 'self'` | Reduces unexpected content-loading points or base URL tampering |
| `script-src 'self'` | Blocks many unauthorized script sources; real CSP deployments may need nonces/hashes to avoid inline scripts |
| `require-trusted-types-for 'script'` | Can be added in CSP to control certain dangerous DOM data-injection sinks on supported browsers |

This is a **guiding template**, not headers to copy verbatim for every application. For example, `script-src 'self'` blocks inline scripts without nonces/hashes, and `frame-ancestors 'none'` is unsuitable if the application page itself must be legitimately embedded. Anti-clickjacking headers must be sent on the **response of the page being protected**, not solely on a parent page. In addition, the `sandbox` directive can be placed in a **CSP response** to restrict the document receiving the response where supported; understand this mechanism separately from the iframe `sandbox` attribute.

Threat mapping:

| Threat | What the sandbox boundary helps with | Defenses still required |
| --- | --- | --- |
| Widget suffers XSS | Dedicated iframe origin + sandbox limits reach into the parent page | Validate messages; CSP, input handling, and authorization per origin |
| XSS in main application | Isolating the widget **does not cure** XSS in the main origin | Output encoding, avoiding dangerous DOM sinks, CSP, Trusted Types |
| CSRF | SameSite can reduce certain cross-site requests | Tokens, source verification, and server-side permissions |
| Clickjacking | Restricts navigation of the widget iframe | `frame-ancestors` or `X-Frame-Options` on the protected page |
| Unauthorized API reads | SOP/CORS restrict JavaScript from reading responses | CORS allowlist, authentication, and permission checks on the API |

## 8. Lab: Observing Actual Boundaries with DevTools

The following experiment uses only built-in Node.js, requiring no external libraries. It creates **two different origins** via two ports: the app at `http://localhost:3000` and the widget at `http://localhost:4000`. These two origins serve to test SOP, sandbox, and CORS; **they are not suitable for concluding cross-site behavior of SameSite cookies**, because changing ports does not change the site.

Create file `lab.mjs`:

```javascript
import { createServer } from "node:http";

const appPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>App - localhost:3000</title>
<h1>Main Application</h1>
<iframe id="widget" src="http://localhost:4000/"
        sandbox="allow-scripts" title="Widget"></iframe>
<p><button id="check">Try reading iframe DOM</button></p>
<script>
  const frame = document.querySelector("#widget");
  document.querySelector("#check").onclick = () => {
    try {
      console.log("Iframe DOM:", frame.contentWindow.document.body.textContent);
    } catch (error) {
      console.log("SOP/sandbox blocked DOM read:", error.name);
    }
  };
  window.addEventListener("message", event => {
    // Log for observation only; do not trust data for decisions.
    if (event.source === frame.contentWindow) {
      console.log("Widget message:", event.origin, event.data);
    }
  });
  fetch("http://localhost:4000/data")
    .then(response => response.text())
    .then(body => console.log("API result:", body))
    .catch(error => console.log("Fetch read blocked by CORS:", error.name));
</script>
</html>`;

const widgetPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Widget - localhost:4000</title>
<h2>Cross-origin Widget</h2>
<script>
  console.log("Widget script executed");
  parent.postMessage({ type: "widget:ready" }, "http://localhost:3000");
</script>
</html>`;

function send(res, type, body) {
  res.writeHead(200, { "Content-Type": type });
  res.end(body);
}

createServer((req, res) => {
  send(res, "text/html; charset=utf-8", appPage);
}).listen(3000, () => console.log("App: http://localhost:3000"));

createServer((req, res) => {
  console.log("Widget server received:", req.method, req.url);
  if (req.url === "/data") {
    send(res, "text/plain; charset=utf-8", "Data from API");
    return;
  }
  send(res, "text/html; charset=utf-8", widgetPage);
}).listen(4000, () => console.log("Widget: http://localhost:4000"));
```

Run `node lab.mjs`, open `http://localhost:3000`, then open **DevTools → Console / Network**. Expected results:

1. Console inside the iframe shows **script executed** because `allow-scripts` is present.
2. The parent page receives `widget:ready`; printed `event.origin` is typically `"null"` because the iframe is forced into an opaque origin.
3. Click **Try reading iframe DOM**: accessing `frame.contentWindow.document.body` is blocked (typically `SecurityError`), even though the app successfully embedded the iframe.
4. The `/data` request appears in Network/server logs, yet JS cannot read the response body because the endpoint has not sent `Access-Control-Allow-Origin`. This is the difference between **sending a request** and **reading a response**.

Change **one factor at a time**, reload the page (in the lab, edit the HTML string in `lab.mjs` and restart the program):

| Change | Expected observation | Conclusion |
| --- | --- | --- |
| `sandbox=""` | Widget script does not run; no `widget:ready` | Default sandbox blocks scripts |
| `sandbox="allow-scripts"` | Script runs; `event.origin` may be `"null"` | Scripts are allowed yet origin is opaque |
| `sandbox="allow-scripts allow-same-origin"` | Script runs; `event.origin` is `http://localhost:4000`; parent still cannot read widget DOM | Keeping real origin **does not** make two ports same-origin |
| Remove `sandbox` attribute altogether | Script runs; SOP still blocks DOM reading from app to widget | SOP and sandbox are two distinct layers |
| Add `Access-Control-Allow-Origin: http://localhost:3000` to `/data` response | JS in app can read `/data` response | CORS grants API read access, not iframe DOM access |

When testing CORS headers, add the header only to the **`/data` API response**; there is no need to enable it broadly on all endpoints. The lab contains no login sessions or sensitive data and the message listener only logs; apply the origin, source, and payload validators from section 5 for real applications.

## 9. Misconceptions That Easily Cause Vulnerabilities

**"Cross-origin means requests cannot be sent."** False: many request types are still sent. Distinguish permission to **send**, permission to **read**, and the request's side effects on the server.

**"Enabling CORS gives the widget permission to read the parent page's DOM."** False: CORS applies to various resource-response access flows, not opening DOM access across iframes.

**"Every script loaded from a partner domain is isolated."** False: scripts loaded via `<script src>` execute inside the embedding page's context; reducing privileges requires an isolating architecture such as a separate-origin iframe.

**"Having a sandbox blocks all requests and all dangerous behavior."** False: sandboxing is a capability-based restriction set, not a replacement for CSP, authentication, and API protection.

**"`allow-same-origin` makes the iframe same-origin with the parent page."** False: this token preserves the document's **inherent** origin; if the widget is at another origin, it remains cross-origin. Risk arises specifically when the document is same-origin with the parent and simultaneously permitted to run scripts.

**"`event.origin === 'null'` proves the message came from the right iframe."** False: many opaque origins render as `"null"`. Verify `event.source` and additional protocol checks.

**"`SameSite=Lax` or CORS eliminates CSRF."** False: design CSRF protection, origin validation, and server-side authorization appropriate to each action.

## 10. Design and Self-Check Checklist

Before embedding content from a less-trusted party, answer:

1. Does the content run via `<script>` in the main app or inside an iframe with a **separate origin**?
2. Which sandbox tokens does the iframe genuinely need? Are we granting `allow-scripts allow-same-origin` to a document same-origin with the parent?
3. Which `postMessage` messages are allowed? Have **origin**, **source**, structure, and data bounds been constrained?
4. Are cookies/sessions shared across `Domain` or unintended subdomains? Are requests protected from CSRF?
5. Is the API using CORS to grant **response read** permission strictly to needed origins, or carelessly opening `*`?
6. Does the application have CSP, safe HTML handling, Trusted Types if supported, and anti-clickjacking headers on the **right responses**?
7. Has behavior been verified in DevTools and target browsers, especially sandbox changes and navigations?

**Self-assessment:** If `https://app.example.com` embeds `https://widget.example.net` with `sandbox="allow-scripts"`, the widget can send `postMessage` to the parent yet cannot automatically read the parent DOM. Changing it to `sandbox="allow-scripts allow-same-origin"` keeps the widget's origin at `https://widget.example.net`, **not** making it same-origin with `app.example.com`. If the API server enables CORS, that can only allow certain JavaScript to read API responses; all important data mutations must still be authenticated and authorized by the server.

The core of the **sandbox boundary** is governing **capabilities at the right boundaries**: origin determines basic trust scope; sandbox restricts document capabilities; `postMessage` is a cross-boundary protocol; CORS and cookies regulate different data flows; CSP, Trusted Types, and server-side defenses mitigate damage when a layer is bypassed.
