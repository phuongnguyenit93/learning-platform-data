# DOM-Based XSS and Scanner Visibility Limits

A web page can return completely normal HTML: HTTP `200`, full security headers, and no unusual input in the **server response body**. Yet after browser JavaScript executes, the application reads data from the URL `#fragment` and inserts it into `innerHTML`. The browser can interpret that string as **active HTML** even though the server never received the fragment. A DAST scanner that only compares HTTP requests and responses may miss this path entirely.

This is the core of **DOM-based cross-site scripting (DOM-based XSS)**: untrusted data is passed by client-side JavaScript into a dangerous **DOM sink** without context-appropriate handling. The flaw is not limited to `location.hash`; it can originate from query parameters, `postMessage`, Web Storage, API responses, or server-stored data flowing across multiple layers of code and frameworks.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. You will learn the **mechanics of DOM XSS**, distinguish data sources from execution points, identify the limits of **SAST** (Semgrep, CodeQL) and **DAST** (OWASP ZAP), verify false positives, write evidence-backed browser tests, and design CI/CD quality gates.

> **Practice boundary:** All examples are strictly for authorized lab/staging applications using synthetic data and insensitive markers. Never inject code into other users' websites or sessions. Never use payloads that steal cookies, tokens, or real data or exfiltrate results to external servers. Any browser execution checks, if needed, must use local markers with zero business impact.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **reflected XSS**, **stored XSS**, and **DOM-based XSS** by where data enters the HTML/JavaScript parser.
2. Trace **source → propagation → sink** on the browser side, even when data never appears in an HTTP response.
3. Identify **untrusted sources** such as `location.hash`, `location.search`, `postMessage`, `localStorage`, API responses, and DOM attributes.
4. Classify **sinks**: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, code evaluation, URLs, and event-handler contexts.
5. Choose safe APIs like `textContent`, `createTextNode`, and intentional HTML handling via maintained sanitizers.
6. Explain the true roles of **framework auto-escaping**, **CSP**, **Trusted Types**, URL validation, and DOM sanitization.
7. Evaluate why SAST/DAST scanners can **misreport, miss, or lack sufficient evidence** for DOM XSS.
8. Perform DOM verification using browser automation/Playwright and integrate source–sink/route–interaction coverage into CI/CD.

## 2. Where Does XSS Occur: Server Response or Browser DOM?

XSS is the condition where untrusted data is interpreted as executable content in a web context rather than being handled as data. **DOM-based** specifies where the transition from data to dangerous syntax takes place: inside **client-side JavaScript or DOM logic**.

| Type / Characteristic | Where Does Data Enter? | Dangerous Interpretation Point | Mental Example |
|---|---|---|---|
| **Reflected XSS** | HTTP request to server; server reflects input into output | Usually in server-generated HTML/JS, though in practice may combine with DOM logic | Server embeds query into HTML without proper encoding |
| **Stored XSS** | Data is persisted, then returned to another viewer | Server HTML or client logic on display | Comment content saved and later rendered unsafely |
| **DOM-based XSS** | JavaScript reads data from a source and writes it into a dangerous sink | **Inside the DOM/browser environment** | `location.hash` → `innerHTML` |

**These three labels are not always mutually exclusive.** Data persisted in a database (stored) can still cause **DOM-based XSS** if the frontend fetches JSON and assigns the `comment` field to `innerHTML`. Likewise, an app can reflect input from the server and have JavaScript mishandle it further in the browser.

### 2.1. The Crucial Difference with URL Fragments

Suppose a user visits:

```text
https://staging.example.test/preview#hello
```

The browser sends an HTTP request to `/preview`, but **the fragment after `#` is normally not sent in the HTTP request**. JavaScript can still read `window.location.hash` once the page loads.

```mermaid
sequenceDiagram
    participant U as Tester's Browser
    participant S as Staging Server
    participant J as SPA JavaScript
    participant D as DOM
    U->>S: GET /preview (no #hello)
    S-->>U: HTML + JavaScript bundle
    U->>J: Browser executes script
    J->>J: Reads location.hash = "#hello"
    J->>D: Assigns value to DOM sink
    D-->>U: DOM mutated after render
```

**Consequence:** A DAST tool inspecting only HTTP bodies for a `#fragment` marker may conclude nothing happened, while the browser executed a separate data-processing path. Conversely, if the frontend explicitly sends the fragment to an API in a subsequent request, the server **can** see the data in that new request; never make an absolute claim that “fragments never touch the network”.

### 2.2. DOM XSS Does Not Require Server Input Reflection

An HTML page can remain static:

```html
<div id="preview"></div>
<script src="/assets/preview.js"></script>
```

If `preview.js` reads `location.hash` and assigns it to `innerHTML`, the flaw occurs entirely inside the browser without **changing a single byte of the server's HTML response**. This is why both script bundles and actual post-render DOM operations must be analyzed.

## 3. Causal Model: Source, Propagation, Sink, and Execution Conditions

A credible DOM XSS finding should establish at least:

```text
Untrusted source
    ↓
Decode / parse / concatenate / template / event
    ↓
Framework component / helper / state management
    ↓
Sensitive sink (HTML, JS, URL, DOM attribute, ...)
    ↓
Browser interpretation + actual policy (CSP/Trusted Types)
    ↓
Outcome with potential security impact
```

**Source:** data that an attacker or untrusted user can influence, directly or indirectly.

**Propagation:** data passing through variables, event handlers, promises, component state, message handlers, or API helpers. It may be transformed, escaped, or sanitized along the way.

**Sink:** the point where data is interpreted in a context capable of creating HTML or executing code. Some sinks become dangerous only under specific value types and browser policies.

**Guard/sanitizer:** converting data to text for the exact context, an appropriate HTML sanitizer, URL scheme/host allowlists, Trusted Types, CSP, and message-source validation.

**Reachability:** whether any user/role/route/feature flag can actually trigger the path, and whether tests reach that codepath under the running build.

### 3.1. Do Not Equate “Data Reaches DOM” with “DOM XSS”

Example:

```javascript
const msg = new URLSearchParams(location.search).get("message") || "";
document.querySelector("#message").textContent = msg;
```

This displays **text** via `textContent`. Data still flows from URL to DOM, but is not interpreted by the browser as HTML even if `<` or `>` appears in the string. An SAST rule reporting “URL input reaches DOM” without distinguishing sinks will generate false positives.

Conversely:

```javascript
const msg = new URLSearchParams(location.search).get("message") || "";
document.querySelector("#message").innerHTML = msg;
```

Here, data enters an **HTML parsing sink**. Risk exists if caller-controlled input is unhandled; whether JavaScript can actually execute depends on DOM context, content type, and browser protections.

## 4. Data Sources to Include in Analysis Scope

### 4.1. Client-Side Source Table

| Source | Example API / Event | Trust Level to Evaluate |
|---|---|---|
| **URL query** | `location.search`, `URLSearchParams` | Controllable via link/caller |
| **URL fragment** | `location.hash`, `hashchange` event | Absent from initial HTTP request; still controlled by user URL |
| **URL path/referrer** | `location.pathname`, `document.referrer` | Can affect DOM; understand encoding and origin |
| **Cross-window messaging** | `message` event, `event.data` from `postMessage` | Can arrive from another window/frame; must validate origin/source and schema |
| **Web Storage** | `localStorage`, `sessionStorage` | Data persists across steps; may have been written by another flow on the same origin |
| **JS-readable cookies** | `document.cookie` | Not always trusted; never treat cookies as safe HTML |
| **Server/API responses** | `fetch`, JSON fields, WebSocket messages | Transport-“trusted” server does not mean user-generated fields are safe HTML |
| **Form/DOM attributes** | `input.value`, `dataset`, `getAttribute` | User data or modified HTML |
| **Third-party scripts/SDKs** | Chat widgets, analytics, plugin events | Data may be formatted/inserted into DOM by third-party code |
| **Service worker/IndexedDB** | Cached messages, offline records | May have been persisted from an earlier untrusted source |

A source within the same origin **is not automatically safe** to insert into HTML. Origin restricts certain cross-origin access, whereas XSS is about **data being misinterpreted within that origin**.

### 4.2. Fragments: Data Requiring No Server Round-Trip

In an SPA, fragments may drive navigation or UI state:

```javascript
window.addEventListener("hashchange", () => {
  const fragment = location.hash.slice(1);
  // fragment remains untrusted input.
  renderPreview(fragment);
});
```

Inspect which APIs `renderPreview` calls, where decoding occurs, and whether single or multiple transformation paths lead to the sink.

**Testing mistake:** modifying only query `?message=...` when the code reads `#message`; or sending requests only through a proxy without letting the browser fire `hashchange`.

### 4.3. Query Parameters: Parsing Is Not Sanitization

`URLSearchParams` extracts parameters and performs URL/query decoding. It **does not make values safe as HTML**.

```javascript
const params = new URLSearchParams(location.search);
const title = params.get("title") || "";

document.querySelector("#title").innerHTML = title; // Requires audit.
```

Even though the value is read via a standard API, the risk lies at the **sink**. Do not “fix” this by URL-encoding an extra time or stripping a few characters while still inserting the string into HTML.

### 4.4. `postMessage`: Untrusted Data from Another Window

`window.postMessage` is legitimate for communication between frames and windows, including cross-origin within API boundaries. A handler can receive data from unexpected sources if validation is omitted.

Example requiring review:

```javascript
window.addEventListener("message", event => {
  document.querySelector("#notice").innerHTML = event.data.message;
});
```

**Two distinct issues:**

1. The handler does not verify **`event.origin` and, where needed, `event.source`** against a trusted sender channel.
2. `event.data.message` goes directly into `innerHTML`.

Even after checking origin, **message content must still be rendered according to context**. An origin check does not sanitize HTML.

A safer pattern:

```javascript
const allowedOrigin = "https://widget.staging.example.test";

window.addEventListener("message", event => {
  if (event.origin !== allowedOrigin) return;
  if (event.source !== document.querySelector("#trusted-frame").contentWindow) {
    return;
  }

  const data = event.data;
  if (data === null || typeof data !== "object") return;
  if (data.type !== "show-notice" || typeof data.message !== "string") return;

  document.querySelector("#notice").textContent = data.message;
});
```

In real products, origin lists and frame relationships must follow architecture rather than hardcoding staging values into production; never compare origins using `endsWith("example.com")` or error-prone substrings. When *sending* messages, prefer a specific `targetOrigin` over `"*"` when the payload carries sensitive information.

### 4.5. Local Storage and Backend-Stored Data

Data from `localStorage.getItem("draft")` may have been saved from a form, message, or third-party widget. Comment data from `fetch("/api/comments")` may come from a database. **Persistence or HTTPS transport does not turn values into trusted HTML**.

When analyzing DOM XSS, trace *who could originally write the value* and *when*, rather than stopping at the `localStorage.getItem` or `response.json()` line.

## 5. Key DOM Sinks and Proper Usage

Not every API touching the DOM carries equal risk.

| Sink Group | Examples | Risk / Notes |
|---|---|---|
| **HTML parsing** | `element.innerHTML`, `element.outerHTML` | Parses string into HTML nodes; can create execution contexts |
| **HTML insertion** | `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment` | Interprets HTML instead of plain text |
| **Framework raw HTML** | React `dangerouslySetInnerHTML`, Vue `v-html`, Svelte `{@html ...}` | Bypasses default escaping in certain render paths |
| **jQuery HTML APIs** | `.html(value)`, `.append(htmlString)` | Passing HTML strings can create nodes/handlers |
| **JavaScript evaluation** | `eval`, `new Function`, `setTimeout(string)` | Interprets data as JS code without needing DOM HTML |
| **Event handler properties/attributes** | Assigning unsafe handler code, `setAttribute("onclick", value)` | Data can land in an executable context |
| **URL navigation** | `location.href`, `window.open`, input-driven `href/src` | Must control URL scheme, origin, and context; not every URL causes XSS |
| **Iframe HTML** | `iframe.srcdoc` | Interprets HTML in a frame; sandbox/origin policy matters |
| **Library template/HTML parsers** | String-to-fragment helpers, rich-text widgets | Read the implementation; never trust a helper's name to mean sanitizer |

### 5.1. `innerHTML` vs. `textContent`

```javascript
const userContent = "<strong data-lab='427'>Hello</strong>";

document.querySelector("#a").innerHTML = userContent;
// Creates a <strong> element in the DOM.

document.querySelector("#b").textContent = userContent;
// Displays the literal string including <strong> as text.
```

In this example, `<strong>` is harmless markup used to observe the difference. **DOM HTML injection does not by itself prove JavaScript execution**; logging a DOM XSS finding requires assessing whether an executable context can be created and checking the build's protective policies.

A common pitfall: **`<script>` inserted via `innerHTML` does not necessarily execute** in modern browsers. A test injecting `<script>...` and seeing nothing run **does not prove** `innerHTML` is safe. Other HTML contexts, event handlers, or DOM APIs can behave differently. Never infer XSS from string presence alone, and never dismiss it because one probe type did not run.

### 5.2. `setAttribute` and URLs Are Not “Always Safe”

```javascript
link.setAttribute("href", userSuppliedUrl); // Must check URL scheme.
link.textContent = "View document";         // textContent is appropriate.
```

Writing text via `textContent` does not solve **`href`** pointing to a disallowed scheme or destination. For links or redirects, parse/validate URLs against a scheme allowlist (e.g., `https:`, and `http:` if policy allows) and expected origin/address. Do not assume any string starting with `https://` belongs to the right domain; use the `URL` API and compare structured properties.

Example allowing links only on the application's origin:

```javascript
function safeLocalHref(candidate) {
  const url = new URL(candidate, window.location.origin);

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }
  if (url.origin !== window.location.origin) {
    throw new Error("External origin not allowed");
  }
  return url.href;
}

link.href = safeLocalHref(userSuppliedUrl);
```

This is an **illustrative policy strictly for same-origin links**, unsuitable for every product; if external links are allowed, build an allowlist and handle redirects accordingly. URL validation protects the *URL context* and does not replace HTML encoding when data is rendered into HTML.

### 5.3. Avoid Code Evaluation on Input Strings

```javascript
// Do not use this pattern with caller-controlled content:
setTimeout(userSuppliedString, 1000);
```

Use a callback function:

```javascript
setTimeout(() => {
  updateViewWithText(userSuppliedString);
}, 1000);
```

The callback itself is only safe when `updateViewWithText` handles the value properly. **Never solve this by calling `eval` or `new Function` inside a “safe” helper**.

## 6. Lab Example: DOM XSS from a URL Fragment

Suppose a demo application has a preview box taking a fragment as input:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Preview lab</title></head>
<body>
  <div id="preview"></div>
  <script src="/assets/preview.js"></script>
</body>
</html>
```

JavaScript version to review:

```javascript
function updatePreview() {
  const raw = window.location.hash.slice(1);
  let value;

  try {
    value = decodeURIComponent(raw);
  } catch {
    value = raw;
  }

  document.querySelector("#preview").innerHTML = value;
}

window.addEventListener("hashchange", updatePreview);
updatePreview();
```

**Step-by-step analysis:**

1. **Source:** `window.location.hash`, controllable via a link sent by someone else or a navigation action.
2. **Propagation:** `slice(1)` and `decodeURIComponent` turn the fragment string into display content; decoding **is not a sanitizer**.
3. **Sink:** `innerHTML` causes the browser to create DOM nodes from the string.
4. **Reachability:** The `/preview` page must load the script; the function runs on load or `hashchange`.
5. **Security consequence:** If the string contains content able to create a script execution context and no protective layer blocks it, the app is exposed to DOM XSS risk.

### 6.1. Checking DOM Differences with a Harmless Marker

Use a script-free HTML marker:

```text
<strong data-probe="dom-lab-427">MARKER_427</strong>
```

Visit the demo URL:

```text
https://staging.example.test/preview#%3Cstrong%20data-probe%3D%22dom-lab-427%22%3EMARKER_427%3C%2Fstrong%3E
```

Observation:

- With `innerHTML`, the browser creates a `strong` node and renders `MARKER_427` as markup.
- With `textContent`, the entire `<strong ...>...</strong>` renders as **plain text**, creating no `strong` node.

**Accurate conclusion:** the marker proves **HTML is interpreted**. It does not by itself prove script execution under a specific CSP configuration. A rigorous XSS verification checks whether active code can be created using a probe that affects only the lab page and checks active policies, without using sensitive data.

### 6.2. Simple Remediation Version

If the feature is strictly a **plain-text** preview:

```javascript
function updatePreview() {
  const raw = window.location.hash.slice(1);
  let value;

  try {
    value = decodeURIComponent(raw);
  } catch {
    value = raw;
  }

  document.querySelector("#preview").textContent = value;
}

window.addEventListener("hashchange", updatePreview);
updatePreview();
```

Changing the sink from `innerHTML` to `textContent` stops the browser from treating the string as HTML. **There is no need to strip characters with ad-hoc regexes**; the text insertion API provides the right context.

### 6.3. What If the Product Truly Requires Formatted HTML?

For example, an editor permitting `<strong>`, `<em>`, lists, and links. Here `textContent` is insufficient. You can use a **maintained HTML sanitizer**, such as DOMPurify, with an appropriate allowlist. Define allowed tags/attributes, block dangerous URL schemes, and keep the library updated.

```javascript
// Illustrative example; works only when DOMPurify is installed and configured.
const sanitized = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

document.querySelector("#rich-preview").innerHTML = sanitized;
```

You cannot look at this snippet alone and declare safety across all contexts. Verify the **DOMPurify version**, allowlist configuration, URL policy, how the browser/framework processes output post-sanitization, and whether values are mutated or concatenated afterward. **Sanitize right before inserting into the HTML sink; never reuse an HTML-sanitized string inside a JS expression, CSS, or another URL context.**

## 7. Special Contexts of DOM-Based XSS

### 7.1. Event Handlers, HTML Attributes, and Inline JavaScript

HTML body context differs from JavaScript, attribute, or URL contexts. A string escaped adequately for a text node can be **unsafe** when placed inside a JavaScript string literal or URL scheme.

Structural pattern:

```javascript
const userValue = new URLSearchParams(location.search).get("value") || "";

// When an event is needed, attach a static callback function:
button.addEventListener("click", () => {
  output.textContent = userValue;
});

// Never build inline HTML handlers or JS code from userValue.
```

In React, Vue, or Angular, binding data into text nodes typically includes escaping; however, raw HTML APIs or special attributes/styles/URLs can bypass or alter the protection boundary.

### 7.2. DOM Clobbering and Assumed-Trusted DOM Globals

Some code relies on DOM element names/IDs to look up globals or configuration:

```javascript
const target = window.configTarget;
```

If a page permits injecting untrusted HTML, DOM structures can alter how names/IDs that scripts assume belong to trusted objects are resolved. This is a related topic (*DOM clobbering*), not always XSS itself. During analysis, examine how scripts depend on DOM globals or configs; do not automatically flag every colliding `id` as a vulnerability.

### 7.3. Data from WebSockets or SSE

A WebSocket message can carry chat content sent by user B, rendered by user A's UI:

```javascript
socket.addEventListener("message", event => {
  const data = JSON.parse(event.data);
  chatMessage.textContent = String(data.text || "");
});
```

DOM XSS risk arises if `textContent` is replaced with an HTML sink without proper handling. Pure HTTP DAST crawls may fail to simulate **connection, subscription, and message** steps. Tests should send synthetic messages on an authorized channel and observe the browser DOM.

### 7.4. Backend APIs Returning Non-HTML JSON Can Still Cause DOM XSS

Suppose an API returns:

```json
{
  "title": "<em>Test note</em>",
  "owner": "qa-an"
}
```

An HTTP response with `Content-Type: application/json` does not itself make the browser interpret `title` as HTML; however, if the frontend consumes the JSON and assigns `title` to `innerHTML`, HTML injection arises on the client side. Scanners inspecting only JSON responses without executing the frontend will miss it.

## 8. SPAs and Frameworks: Auto-Escaping Has Limits

Frameworks generally offer safe APIs for rendering data as **text**, yet many also provide intentional escape hatches for raw HTML.

| Framework / Code Style | Default / Safer Rendering | APIs Requiring Special Review |
|---|---|---|
| **React** | `{userText}` in JSX renders via escaping | `dangerouslySetInnerHTML`, direct DOM manipulation via `ref` |
| **Vue** | `{{ userText }}` interpolation renders text | `v-html`, custom directives, direct DOM manipulation |
| **Angular** | Template interpolation and certain bindings are context-aware; HTML bindings are typically sanitized per framework policy | `bypassSecurityTrustHtml` and bypass APIs, direct DOM/`ElementRef` |
| **Svelte** | Interpolation defaults to text | `{@html expression}` |
| **jQuery / vanilla JS** | `.text(...)`, `textContent` | `.html(...)`, `.append(HTML string)`, `innerHTML` |
| **Server templates + client hydration** | Escaped on server and hydrated on client | Server/client raw-HTML helpers, plugin components, data attributes |

### 8.1. React: Text Interpolation vs. Raw HTML

```jsx
function Profile({ nickname }) {
  return <p>{nickname}</p>; // Text rendering per React semantics.
}
```

If the product allows rich text:

```jsx
function RichDescription({ sanitizedHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
  );
}
```

The variable name `sanitizedHtml` **does not prove** it was properly sanitized. Trace the data source, where the string was created, sanitization library/policy, and any code modifying it afterward. For rich HTML, use a dedicated component with a clear interface and tests rather than letting arbitrary components invoke `dangerouslySetInnerHTML`.

### 8.2. Angular: Do Not Conflate Default Bindings with Bypasses

Angular provides built-in sanitization for specific bindings/contexts and APIs allowing developers to **mark values as trusted**. Calling APIs such as `bypassSecurityTrustHtml` without verifying the source can disable an important protective layer.

Analyze the **exact version, security context, sink, and value source**, rather than alerting “every `[innerHTML]` is XSS” when framework sanitization applies. Equally, do not treat the framework name as a guarantee if the code uses direct DOM access or bypass APIs.

### 8.3. Server-Side Rendering and Hydration

In SSR/hydration apps, data may be safely escaped by the server in initial HTML, then reused by a client component and passed into a raw HTML sink on update. When testing:

1. Capture the **initial HTML response**.
2. Wait for frontend JavaScript/hydration to run.
3. Inspect the **final DOM** and post-interaction mutations.
4. Cross-check input and user/role across both phases.

**A safe initial response does not guarantee the post-hydration DOM is safe.**

## 9. Context-Based Defense: Escaping, Sanitization, Validation, and Sink Control

No single `escapeEverything()` works across all outputs. Policy should start by asking: **does the data truly need to become HTML/JavaScript/a URL, or just be displayed?**

### 9.1. Prefer Text-Handling APIs

For names, plain-text comments, labels, and notifications:

```javascript
heading.textContent = displayName;
note.appendChild(document.createTextNode(commentText));
```

This is the simplest option and eliminates manual escaping for HTML text contexts.

### 9.2. Rich HTML Requires a Sanitizer with Explicit Policy

If business logic requires HTML:

- Permit only approved tags and attributes.
- Validate URL schemes on links and images accordingly.
- Avoid appending untrusted markup **after** sanitization.
- Pin/update the library and add regression fixtures on upgrades.
- Never reuse an HTML-sanitized result in a **JS string, CSS, SVG, or URL context** without review.
- Check framework settings and Trusted Types if supported.

**CSP, Trusted Types, and sanitizers are complementary layers**, not replacements for safe API design.

### 9.3. Do Not Trust Function Names

```javascript
function sanitize(value) {
  return value.replaceAll("<", "");
}
```

The name `sanitize` does not make it right. A regex removing `<` is not a general HTML sanitizer, and certainly does not validate URL schemes or JavaScript contexts. During SAST triage, never mark a function as a “sanitizer” based solely on its name.

### 9.4. URL Validation Is a Different Policy from HTML Sanitization

Example for a link:

```javascript
const target = new URL(untrustedHref, location.origin);
if (target.protocol !== "https:" || target.origin !== location.origin) {
  throw new Error("URL not allowed");
}
anchor.href = target.href;
anchor.textContent = "Download document";
```

This policy blocks different protocols/origins under an HTTPS same-origin model. If a site uses HTTP in a lab or permits approved third-party links, choose a different policy. **Never feed arbitrary cross-origin URLs into `innerHTML` hoping a sanitizer will enforce business redirect rules.**

## 10. CSP and Trusted Types: Defense in Depth, Not Proof of “No Flaw”

### 10.1. Content Security Policy (CSP)

CSP can restrict script origins, inline scripts, dynamic evaluation, and other browser behaviors depending on directives/policies. Illustrative baseline:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

This is an **illustrative policy**, omitting resources and exceptions a real app may need. Products using CDNs, iframes, nonces/hashes, OAuth flows, or third-party scripts must design complete policies.

Key points:

- `Content-Security-Policy-Report-Only` is for observation/reporting only; it **does not block** like an enforcing policy.
- Policies permitting `'unsafe-inline'` or `'unsafe-eval'` weaken XSS protection for those mechanisms.
- CSP does not replace **keeping untrusted input out of dangerous sinks**.
- Some browsers may not support every directive; verify across your product's browser matrix.
- A page can still suffer HTML injection even if one form of script execution is blocked by CSP; never conclude zero risk from a blocked probe.

### 10.2. Trusted Types

Trusted Types is a mechanism helping restrict passing **untrusted strings** into certain injection sinks in supporting browsers. Example directive used in some deployments:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

In browsers supporting enforcement, operations such as assigning a raw string directly to an HTML injection sink can be blocked when policy requires an appropriate Trusted Types object. The app needs a **policy that produces `TrustedHTML` safely**, typically after sanitization—never create a passthrough policy that blindly marks every string trusted just to silence errors.

**Accurate assessment:** Trusted Types helps lock down sink paths, but has browser support, configuration, and sink-coverage limits. It does not validate input sources or access permissions. When testing on an unsupported browser, record the result explicitly as **enforcement not verifiable** rather than safe.

### 10.3. Testing CSP and Trusted Types Requires Two Levels

1. **Configuration tests:** is the header enforced or report-only? Do directives apply to the right document? Are there inline/eval exceptions?
2. **Behavior tests:** in real target browsers/versions, are DOM sinks blocked or safely handled? When blocked, are features broken or are there dangerous fallbacks?

Never close an `innerHTML` alert solely because the response carries a CSP header; verify the code path, policy, browser, and real effect.

## 11. SAST: What Can Semgrep/CodeQL Find?

**SAST** analyzes JavaScript/TypeScript, JSX, or code representations to locate **dangerous sinks, data sources, and propagation paths**. It is especially valuable for DOM XSS because URL fragments and browser-side state may **never appear in initial HTTP traffic**.

### 11.1. Code Map to Audit

1. Sources: `window.location`, `document.URL`, `document.referrer`, `message` events, Web Storage, API data, and form values.
2. Sinks: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, raw HTML templates, `eval`/`Function`, URL/attribute sinks.
3. Propagation helpers: formatters, renderers, state stores, component props, promises, event handlers, routers.
4. Sanitizers/guards: `textContent`, framework auto-escaping, DOMPurify, Trusted Types, URL allowlists, origin validation.
5. Actually built code: `src`, generated frontend, lazy-loaded chunks, dynamic imports, embedded scripts, and legacy jQuery.
6. Runtime config: CSP enforcement, feature flags, route authentication, and deployment-specific bundles.
7. Cross-service paths: APIs returning rich text, WebSockets, third-party SDKs, service workers, and stored data.

### 11.2. Semgrep Audit Pattern Example

Illustrative rule to **flag `innerHTML` assignments** for review:

```yaml
rules:
  - id: js-review-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: >
      Review data source before assigning innerHTML;
      prefer textContent or context-appropriate sanitizer.
    pattern: $ELEMENT.innerHTML = $VALUE
```

**This rule intentionally does not conclude XSS:**

- `$VALUE` may be a purely developer-controlled HTML constant.
- `$VALUE` may already be properly sanitized or governed by Trusted Types.
- The rule does not confirm a user can influence `$VALUE`.
- It can miss `insertAdjacentHTML`, `outerHTML`, framework raw HTML, helper wrappers, and mutated code.
- It may match certain assignments while missing other AST patterns/variants depending on version.

Before using as a quality gate, run Semgrep on **safe/unsafe code fixtures**, pin rule/engine versions, and verify finding volume. Do not escalate severity to “critical vulnerability” solely due to `innerHTML`.

### 11.3. Taint Analysis Helps When Sources/Sinks Are Modeled Properly

A deeper rule or CodeQL path query can trace:

```text
window.location.hash
   ↓
decodeURIComponent
   ↓
renderPreview
   ↓
component state / helper
   ↓
element.innerHTML
```

Yet limitations exist:

- Sources may be read via aliases or differently named helpers.
- Propagation may cross asynchronous callbacks, event buses, state management, or closures.
- Framework rendering may be transformed at build time.
- Sanitizers may be in-house wrappers unknown to the tool.
- Queries do not always model runtime/CSP/browser conditions accurately.
- Generated/minified bundles can be difficult to map back to original source.
- Dynamic imports, build flags, or excluded files reduce scan scope.

Never automatically treat any function named `escape` or `sanitize` as a valid sanitizer. Verify the context in which the data is later used. **“No source-to-sink path found” does not mean no real path exists** if models miss the framework or files.

### 11.4. CodeQL Results Are Not Automatic Proof of Exploitation

For JavaScript/TypeScript, CodeQL supports dataflow/taint analysis and several XSS classes; custom queries can track proprietary sinks or wrappers. However, **do not assume built-in packs/queries catch all DOM-based XSS** and never treat a modeled trace as proof a script runs in a browser.

For each finding, check:

- Exact input source and how a user can influence it.
- Propagation path to the sink; intermediate transformations.
- Sink and HTML/JS/URL context type.
- Whether a guard/sanitizer actually executes before the sink.
- Runtime route/role/browser and CSP/Trusted Types.
- Dynamic test evidence if execution feasibility must be confirmed.

### 11.5. Similar Alerts Are Not Necessarily Duplicates

One `location.hash` source may reach `innerHTML` in two different components on two routes; those can be two distinct risk paths. Conversely, Semgrep and CodeQL both reporting **the same source → sink → route → interaction** may be two reports for one root cause.

Preserve the mapping **raw alerts → root causes → risk paths → test cases**. Do not discard the second path just because it shares the same renderer function or file/line.

## 12. DAST: Why HTTP-Only Scanners Often Miss DOM XSS

A traditional HTTP DAST scanner inspects what can be retrieved via request/response: status, headers, body, redirects, cookies, and some network behaviors. Yet **DOM XSS may occur only after JavaScript runs and the user interacts with the page**.

### 12.1. Four Distinct Observation Layers

| Layer | What the Tool Observes | What It Usually Cannot Prove |
|---|---|---|
| **HTTP proxy/passive scan** | URL requests, HTTP responses, headers, cookies | Post-JS DOM, `hashchange`, code evaluation |
| **Active request mutation** | Response diffs when mutating query/header/body | Non-HTTP-reflected flows, `postMessage`, event-driven DOM |
| **Browser-based crawling/rendering** | Post-load DOM, routes and events triggered by the tool | All states/feature flags, untriggered callbacks |
| **Purpose-built browser tests / instrumentation** | Scripted state, DOM, console, browser behavior | Overall risk if tests cover only a few routes or one browser |

A browser-capable DAST **has a better chance** of observing DOM behavior, yet still depends on pages opening, JS running, authenticated permissions, events firing, and the tool detecting the context properly.

### 12.2. Commonly Missed Paths

- `#...` fragments absent from initial server requests.
- SPA routes loaded only after clicking a control or switching user state.
- `postMessage` arriving only when an iframe/window sends a message at the right moment.
- WebSocket content appearing only after subscribing or interacting with chat.
- UI panels visible only to editors/admins while the scanner runs anonymously.
- Lazy-loaded components triggered only by scroll, click, or feature flags.
- Test input transformed by browser/router/URL parser before reaching the sink.
- DOM sinks invoked inside delayed or asynchronous callbacks.
- Environments whose CSP/Trusted Types differ from production.
- Scanners running on browsers lacking support or differing from production versions.

**Not seeing a payload in the HTTP response is not evidence of a false positive; the scanner may be looking at the wrong layer.**

### 12.3. ZAP Passive, Active, and AJAX/Browser Discovery

**OWASP ZAP** provides proxy, spider, passive/active scanning, and browser/AJAX capabilities depending on version and add-ons. When assessing DOM XSS:

1. Identify which **browser rendering or AJAX spider** capabilities are actually enabled.
2. Ensure the scanner accesses target routes and loads JavaScript bundles.
3. Configure Contexts, authentication, and test accounts.
4. Import API routes or seed browser interactions when the crawler misses them.
5. Inspect the **post-render DOM**, not just raw HTTP responses.
6. Verify whether client-side sources like fragments, `postMessage`, and Web Storage were tested.
7. Record URL/role/browser version and response/DOM evidence for each finding.
8. Run active scans strictly on authorized staging; never let crawlers scan IdPs or third-party services.

**ZAP Baseline** normally focuses on passive scanning of observed URLs. A baseline report with `0 high alerts` **does not prove** there is no DOM-based XSS; the frontend may not even have rendered, or the scanner may have been stuck on the login page.

### 12.4. Browser Coverage Must Tie to Events, Not Just URLs

Consider an SPA with `/profile`:

```text
GET /profile
    → load bundle
    → click "Preview" button
    → paste text into editor
    → trigger "preview:update" event
    → raw HTML sink invoked
```

If the scanner only opens `GET /profile` without clicking or firing events, **the URL was crawled** yet **the dangerous path was never triggered**. Reporting should measure **route × event/interaction × source × sink × identity**, not just URL counts.

## 13. Reading DAST Evidence Accurately

### 13.1. Weak Signals vs. Strong Signals

| Observation | Meaning | Limitation |
|---|---|---|
| Marker appears in HTML response | Possible server reflection | Does not prove DOM XSS |
| Marker appears in `textContent` | Data rendered as text | Does not prove code execution |
| Marker creates unexpected HTML node | Input interpreted as HTML | JS may still not run due to browser/CSP |
| Browser records a **harmless lab** code-execution probe | Stronger evidence of an execution path | Must verify probe did not originate from another test script |
| Script errors at `innerHTML` due to Trusted Types | Sink blocked by protection in that browser | Does not prove no other sink or other browser is vulnerable |
| CSP violation for `script-src` | One behavior was blocked by policy | Insufficient to conclude all XSS paths are blocked |
| No marker after scan | Route/event may not have run or sink mismatched | Not synonymous with safety |
| Alert only flags `innerHTML` rule | Sink warrants review | Insufficient to confirm attacker-controlled input |

### 13.2. Recommended Record Format

```yaml
testId: DOM-XSS-04
environment: staging
buildId: web-preview-427
source: location.hash
route: /preview
identity: qa-viewer
interaction: page-load-and-hashchange
sink: "#preview.innerHTML"
browser: "headless Chromium, pinned version in test runner"
expected: "User-controlled markup must remain text"
observed: "DOM created an unexpected strong element from lab marker"
executionEvidence: "not asserted by harmless markup probe"
cspMode: "enforced policy; recorded separately"
status: REVIEW_REQUIRED
evidence: "redacted/dom-xss-04.json"
```

This is a **synthetic sample record**, not an actual run result. If execution has not been verified, log `REVIEW_REQUIRED` or `INCONCLUSIVE` per policy—**do not upgrade it to confirmed script execution**.

### 13.3. Browser Evidence to Correlate with Input Sources

Record:

- URL and fragment/query (with sensitive data stripped).
- Exact input injected into the page and unique per-test marker.
- Pre/post-interaction DOM and relevant selectors.
- JS bundle/commit or source map matching the build.
- Console errors and CSP/Trusted Types enforcement if relevant.
- Network requests strictly within test scope.
- Principal and feature flags needed to trigger the flow.
- Difference between expected and observed behavior.

Never capture **cookies, localStorage secrets, bearer tokens, or session IDs** merely as XSS evidence. When taking DOM screenshots, use fixtures free of real data and restrict artifact access.

## 14. Playwright Practice: Verifying the DOM Does Not Interpret Markup

Browser automation brings DOM XSS into regression testing in the **exact client-side context** invisible to HTTP-only API tests.

### 14.1. Lab Preparation

Assume the `/preview` page and `textContent` fix from Section 6 are in place. Run against a local test server `http://127.0.0.1:3000` or an authorized preview environment, using **the exact build CI tests**.

Playwright Test example (JavaScript):

```javascript
import { test, expect } from "@playwright/test";

test("URL fragment is rendered as text, not parsed as HTML", async ({ page }) => {
  const marker =
    '<strong data-dom-probe="qa-427">LAB_MARKER_427</strong>';

  await page.goto(
    "http://127.0.0.1:3000/preview#" + encodeURIComponent(marker)
  );

  // User sees the literal string, without losing < > brackets.
  await expect(page.locator("#preview")).toHaveText(marker);

  // Marker must not become an HTML element from input.
  await expect(
    page.locator('[data-dom-probe="qa-427"]')
  ).toHaveCount(0);
});
```

If the demo uses `innerHTML`, the test fails because a `strong` node is created instead of the literal string. If the code uses `textContent`, the test passes for this specific scenario.

**What the test proves:** the app does not interpret **this HTML marker** into a node at `#preview` in the tested build/browser. **What it does not prove:** all forms of JavaScript execution are blocked, or all routes and source→sink paths are safe.

### 14.2. Verifying Event-Driven DOM Behavior

Because DOM XSS may trigger only after an event, tests must **fire the event**:

```javascript
test("hashchange does not create HTML from client input", async ({ page }) => {
  await page.goto("http://127.0.0.1:3000/preview");

  const marker = '<em data-dom-probe="hash-427">HASH_427</em>';

  await page.evaluate(value => {
    location.hash = encodeURIComponent(value);
  }, marker);

  await expect(page.locator("#preview")).toHaveText(marker);
  await expect(page.locator('[data-dom-probe="hash-427"]')).toHaveCount(0);
});
```

This is an illustrative test; when an SPA router uses fragments for navigation, select a route/hash format that does not switch away from the target page. Never mark `PASS` if scripts failed to load or the event handler never ran: a positive control with a plain fragment should confirm `#preview` **actually updates**.

### 14.3. Testing Multiple Sources and Interactions

| Test ID | Source | Trigger | Expected |
|---|---|---|---|
| DOM-01 | `location.search` | Navigate `?title=...` | Text displays literally, no unintended nodes created |
| DOM-02 | `location.hash` | Page load | Does not parse HTML from fragment |
| DOM-03 | `location.hash` | `hashchange` post-load | Does not parse HTML from event-driven input |
| DOM-04 | `message` event | Synthetic message from disallowed origin | Handler ignores message |
| DOM-05 | `message` event | Valid message from allowed frame | Data displayed via proper text/sanitizer |
| DOM-06 | API JSON | Render synthetic comment list | User text fields do not become HTML |
| DOM-07 | `localStorage` | Restore draft | Does not inject raw HTML |
| DOM-08 | Chat WebSocket | Receive synthetic message | Text renders properly, no code execution |
| DOM-09 | Rich-text editor | Markup within allowlist | Formatting works properly |
| DOM-10 | Rich-text editor | Markup outside allowlist | Handled/stripped per policy, no dangerous sink |

### 14.4. Lab Execution Check: Use Local-Only Markers If Genuinely Needed

If an organization requires verifying **script execution** rather than HTML injection, use a harmless probe in a team-owned lab app that flips only **a single test-page global variable**. Conceptual illustration, never for real systems:

```text
Lab-only condition:
  window.__labDomProbe starts as false
  browser-controlled markup triggers an event
  event handler, if interpreted, sets __labDomProbe = true

Record:
  whether the variable changed,
  browser/CSP policy,
  relevant source and sink,
  route and build.
```

Collect no data, call no external URLs, forward no cookies, and never test on customer accounts. **A probe blocked by CSP does not mean `innerHTML` usage is properly designed**; document that HTML injection remains possible and evaluate under the defense model.

### 14.5. A Green Test Can Still Be a False Negative If the Codepath Was Not Reached

Before accepting a `PASS`:

1. Prove the page and JavaScript bundle loaded.
2. Prove the test user/role reached the target component.
3. Verify the marker reached the render function and a positive control updated visibly.
4. Wait for events/async tasks within a bounded timeout; avoid arbitrary infinite sleeps.
5. Check whether console/script exceptions halted handler execution.
6. Record browser/version and CSP mode.
7. Save redacted screenshots/DOM evidence if appropriate.

If the codepath was never reached, the accurate status is **`NOT_RUN`** or **`COVERAGE_GAP`**, not `PASS`.

## 15. Testing `postMessage` and Frame Communication in Authorized Environments

An application may receive data from an organization-owned iframe. Tests should verify **two independent conditions**: whether the sender is trusted and whether data placed into the DOM is handled safely.

### 15.1. Test Cases

| Case | Message Source | Payload | Expected |
|---|---|---|---|
| MSG-01 | Approved frame | Valid text | Displays literal text |
| MSG-02 | Origin not in allowlist | Normal text | Handler ignores per policy |
| MSG-03 | Valid origin, invalid schema | Object missing `type`/`message` | Not rendered, no UI-breaking exception |
| MSG-04 | Valid origin, markup marker data | Harmless HTML string | Does not become node/script if policy is text-only |
| MSG-05 | Valid origin, `event.source` differs from approved frame | Any text | Ignored if app requires source binding |
| MSG-06 | Sending sensitive message with `targetOrigin="*"` | Design pattern requiring review | Never send secrets to unspecified targets |

A handler checking `event.origin` that inserts `event.data` via `innerHTML` can still suffer DOM XSS if the **trusted source holds user-generated data**. Conversely, a handler using `textContent` without checking origin can suffer **context confusion/spoofed notices**, even if not XSS. **Do not lump every message flaw under XSS.**

## 16. Common False Positives and False Negatives

### 16.1. False Positive: Sink Flagged, Data Is a Developer Constant

```javascript
panel.innerHTML = "<p class='note'>System under maintenance</p>";
```

A pattern rule may flag `innerHTML`, yet the value here is a developer-controlled constant. If untrusted data cannot influence this string, **the DOM XSS allegation from input is a false positive**; however, the organization may still recommend non-raw-HTML APIs per coding standards.

### 16.2. False Positive: Input Enters a Safe Text Sink

```javascript
panel.textContent = location.hash.slice(1);
```

If a query flags DOM XSS solely because `location.hash` reaches `panel`, it ignored the semantics of `textContent`. Verify whether any other path turns the data into HTML.

### 16.3. Insufficient Signal: DOM Node Created Without Script Execution

A `<em data-test="x">test</em>` marker becoming a DOM node proves HTML parsing. It is insufficient to conclude an exploit can execute JS in the active browser. Equally, **do not close as a false positive just because one script probe was blocked by CSP**; review the sink, policy, alternate execution contexts, and HTML injection risk.

### 16.4. False Negative: Scanner Inspects Only Server Responses

The `/preview` page loads a script reading `location.hash` while the HTTP response stays identical. An HTTP-only scanner that neither passes fragments to a browser nor runs scripts will not observe this path. This is typically a **coverage limitation**; do not blame an HTTP detection rule not designed for the DOM.

### 16.5. False Negative: Wrong Auth, Route, or Interaction

The scanner hits `/login` instead of `/profile/edit`, or never triggers the event opening the preview. It may return a green report with 0 findings. More accurately, it is **`AUTH_NOT_VERIFIED`** or **`NOT_RUN`** for the untested component.

### 16.6. Same Symptom, Different Root Cause

| Signal | Hypotheses to Distinguish | How to Verify |
|---|---|---|
| HTML marker appears in response | Server-side reflected output | Inspect raw response and encoding |
| Marker appears only after JS | DOM-based rendering | Inspect source→sink and DOM mutations |
| Browser blocks via CSP | Code execution blocked by policy | Inspect enforced headers, console, sink, and browser |
| Sanitizer receives input before sink | Protection may be valid | Check allowlist, framework context, and post-sanitize mutations |
| DOM unchanged during test | Event did not fire, wrong selector, or guard worked | Positive control and instrumented path |
| Admin sees raw preview, viewer does not | Role/route-dependent risk | Verify whether an actor controls input and who is affected |
| POST API creates comment, another viewer is affected | Possible stored DOM XSS | Trace data from storage through API to frontend sink |

## 17. Coverage Matrix: From Source Code to Browser Session

For DOM-based XSS, **“how many URLs were scanned” is far too narrow a metric**. You must manage the **source→sink paths** an actor can trigger.

### 17.1. Minimum Scope Contract

```yaml
assessment:
  service: web-frontend
  environment: staging
  buildId: frontend-preview-427
  approvedOrigin: "https://staging.example.test"
  allowedBrowser: "pinned Chromium test runner"
  authIdentities: [qa-viewer, qa-editor]

requiredFlows:
  - id: DOM-HASH-01
    route: /preview
    source: location.hash
    trigger: load-and-hashchange
    sink: "#preview render"
    expected: text-only
  - id: DOM-MSG-02
    route: /dashboard
    source: postMessage
    trigger: trusted-and-untrusted-frame-messages
    sink: "#notice render"
    expected: origin-validation-plus-text-render
  - id: DOM-API-03
    route: /comments
    source: GET /api/comments response
    trigger: authenticated-render
    sink: "comment component"
    expected: html-escaping
```

This is **illustrative data** for a scope contract, not a ready-to-run ZAP/Playwright config. `sink` here denotes the expected test point to map onto real codepaths.

### 17.2. Reporting Four Coverage Layers

| Layer | Question | Evidence |
|---|---|---|
| **SAST source coverage** | Were the right JS/TS, templates, chunks, and framework wrappers scanned? | Paths scanned/skipped, build/commit, rule version |
| **Route coverage** | Were target pages/UIs actually opened? | Browser URL, auth context, load status |
| **Interaction coverage** | Were clicks, `hashchange`, messages, WebSockets, and editor states triggered? | Trace events, test case status |
| **Source–sink behavior coverage** | Did input reach the sink? Was it rendered as text or HTML? | DOM snapshots, assertions, sanitization/CSP evidence |

If SAST skips a lazy-loaded module and DAST never opens the screen loading that module, **both tools share a blind spot on the same risk path**. Never treat 0 findings from both tools as independent proof that the module is safe.

### 17.3. Reporting Statuses

- `PASS`: test executed, positive control verified the codepath, and results met expectations in the specified browser/build.
- `FAIL_CONFIRMED`: evidence of policy violation and/or lab script execution at a specific source–sink.
- `REVIEW_REQUIRED`: HTML sink/markup interpretation observed, but XSS feasibility or impact not yet concluded.
- `FALSE_POSITIVE`: scanner allegation proven wrong in the specific context, backed by trace/evidence.
- `INCONCLUSIVE`: missing evidence on CSP/browser, sanitizer, reachability, or outcome.
- `NOT_RUN`: test did not run due to missing account, script, route, or environment.
- `COVERAGE_GAP`: module/interaction/source–sink requiring testing was not covered.

**`NOT_RUN` and `INCONCLUSIVE` must never automatically become `PASS`** simply because the pipeline finished or a scan reported 0 findings.

## 18. CI/CD: Turning DOM XSS Checks into Meaningful Verification Gates

### 18.1. Suggested Pipeline

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["SAST Semgrep/CodeQL\nJS/TS/components/bundles"]
    A --> C["Unit tests\nrender helpers, sanitizers"]
    B --> D["Triage source→sink\nand scan coverage"]
    C --> E["Build frontend\npin dependencies"]
    E --> F["Deploy preview/staging\nproper CSP/headers"]
    F --> G["Browser smoke test\nexact route/role/bundle"]
    G --> H["Playwright/browser tests\nquery, hash, message, API"]
    G --> I["Scoped ZAP passive/active"]
    H --> J["DOM evidence\nCSP/Trusted Types behavior"]
    I --> J
    D --> K["Quality gate\nfindings + coverage"]
    J --> K
    K --> L["Redacted artifacts\nclean up fixtures"]
```

### 18.2. Job Tiering

| Stage | Work | Pass Criteria |
|---|---|---|
| **Every PR** | Static rules on JS/TS + DOM helper unit tests | No untriaged new findings; text/sanitizer tests pass |
| **Build** | Dependency review, source map/chunk inventory | Bundle built from exact commit; no scanned modules skipped |
| **Preview** | Browser tests for critical source–sink flows | Routes, events, and DOM assertions actually execute |
| **Staging DAST** | ZAP Context/auth + browser discovery, authorized active scan | Accurate crawler/scan scope and meaningful evidence |
| **Pre-release** | CSP/Trusted Types enforcement on target browsers | Policy active, not merely report-only |
| **Scheduled** | Multiple browsers/feature flags, chat/WebSocket, rich-text editors | Rarely used components and async paths covered |

### 18.3. Sample Quality Gate

Requirements may include:

1. SAST scans all JS/TS and component/templating code in scope.
2. No new `innerHTML`/raw HTML sinks fed by untrusted data without triage.
3. Tests cover key sources: query, fragment, message, API JSON, storage.
4. Every test includes a **positive control** proving the event/route actually ran.
5. Rich HTML uses a pinned, properly configured sanitizer with allowlist tests.
6. URL contexts validate scheme/origin separately; HTML sanitizers are not used for URL validation.
7. CSP enforcement is verified (distinguishing `Report-Only`), along with Trusted Types if deployed.
8. ZAP scanner does not stay on login/public pages; browser discovery/interaction coverage is explicitly reported.
9. `INCONCLUSIVE`, `NOT_RUN`, and `COVERAGE_GAP` items have owners and remediation plans.
10. Artifacts are redacted, free of tokens, cookies, `localStorage` secrets, or personal data.

### 18.4. Sample Technical Report

```yaml
service: browser-frontend
buildId: preview-427
commit: abc1234
environment: staging
authorization: approved-test-scope

sast:
  engines: [Semgrep, CodeQL]
  javascriptFilesCovered: true
  generatedChunksReviewed: true
  candidatesTriageStatus: REVIEWED

browser:
  engine: chromium
  version: pinned-in-test-runner
  authenticatedAs: qa-viewer
  cspMode: enforced
  trustedTypesMode: verified-if-supported

tests:
  - id: DOM-HASH-01
    route: /preview
    source: location.hash
    trigger: load
    positiveControl: PASS
    markerRenderedAsText: true
    unexpectedMarkupNodes: false
    status: PASS
  - id: DOM-MSG-02
    route: /dashboard
    source: postMessage
    trigger: cross-origin-frame-message
    positiveControl: NOT_RUN
    reason: test-frame-not-available
    status: NOT_RUN

coverage:
  requiredFlows: 6
  testedFlows: 5
  missingFlows: 1
  securityConclusion: INCONCLUSIVE
evidence: "redacted/dom-xss-checks.json"
```

**All figures are synthetic**, not an actual scan output. Having a single `NOT_RUN` test prevents `securityConclusion` from being marked “fully verified”.

## 19. Practical Investigation Scenarios

### Scenario A — ZAP 0 Alerts, URL Fragment Still Creates HTML Nodes

**Context:** `/preview` returns identical HTML for every request; frontend assigns `location.hash` to `innerHTML`. ZAP baseline reports 0 alerts.

**Interpretation:** baseline may only inspect HTTP traffic and not trigger hash rendering. Analyze JS source, browser events, DOM mutations, and CSP. Log a **coverage gap** for the untested DOM source/sink; never declare “verified safe” from the scanner.

### Scenario B — Semgrep Flags `innerHTML`, Value Is a Constant

**Context:** Code assigns a fixed developer-defined template without user input.

**Interpretation:** candidate false positive for DOM XSS. Document the trusted constant rationale and verify callsites; optionally refactor to safe DOM APIs per coding standards.

### Scenario C — Marker Renders as Text, Scanner Flags XSS

**Context:** URL input contains `<`, UI displays the literal string with brackets, and code uses `textContent`.

**Interpretation:** no evidence of HTML parsing at this sink. Check whether another path uses raw HTML; if not, conclude false positive for the examined path.

### Scenario D — Browser Shows HTML Node, CSP Blocks Handler

**Context:** HTML marker creates an unintended node, while an execution probe is blocked by CSP enforcement.

**Interpretation:** separate the two findings: **unsafe markup interpretation** occurred; **script execution in that browser/policy was not proven**. Do not upgrade to confirmed executable XSS from the node alone, yet do not ignore the sink. Prioritize fixing with `textContent` or an appropriate sanitizer instead of relying solely on CSP.

### Scenario E — DOM XSS Appears Only After an Iframe Message

**Context:** Portal listens for `postMessage` and passes `event.data.html` into a raw HTML renderer; crawler sends no messages.

**Interpretation:** inspect message source, allowed origin/source, schema, and sink, and test with marked messages in the lab. ZAP HTTP active scan finding nothing is an interaction coverage limit.

### Scenario F — Rich-Text Editor Visible Only to Admins

**Context:** Viewers cannot open the editor; scanner uses a viewer account, while the raw HTML component exists only on the admin screen.

**Interpretation:** viewer results do not prove the editor is safe. Use an authorized test admin account, seed synthetic rich text, check the sanitizer, and evaluate impact on **readers** of stored content (possibly other roles), not just the author.

### Scenario G — Stored Data Causes DOM XSS on Another User's UI

**Context:** An saves a comment via JSON API; Binh's frontend displays it using `innerHTML`.

**Interpretation:** data is **stored**, while XSS happens at a **DOM sink** when Binh reads it. Evaluate comment-creation permissions, server storage flow, browser rendering, and viewer policy. Two independent test accounts may be needed, strictly on sandbox data.

## 20. Hands-On Exercises

### Exercise 1 — Trace Source→Sink

Given:

```javascript
const p = new URLSearchParams(location.search);
const text = p.get("msg") || "";
document.querySelector("#notice").innerHTML = text;
```

**Task:** identify source, propagation, sink, attacker-control assumptions, and proper fix if only text display is intended.

**Guided answer:** source is query `msg`; propagation is via `URLSearchParams` and `text`; sink is `innerHTML`. For plain text use `textContent`; `URLSearchParams` does not sanitize HTML.

### Exercise 2 — Why Don't Server Logs See the Input?

The `/preview` page receives a `#...` fragment carrying a marker. The HTML response and web server access logs contain no marker, yet the post-load DOM gains a new node.

**Task:** explain why and choose a verification method.

**Guided answer:** fragments are omitted from initial HTTP requests; browser JavaScript reads `location.hash` and renders it. Use browser/SPA interaction tests and cross-check JavaScript source→sink.

### Exercise 3 — Does Raw HTML Prove Execution?

A test passes `<strong data-test="x">hello</strong>` into preview and observes a `strong` element in the DOM. No script probe ran.

**Task:** classify the evidence.

**Guided answer:** proves input is interpreted as HTML, **does not prove script execution**. Continue with code review and safe browser policy/lab testing if needed; never conclude successful exploitation from a node alone.

### Exercise 4 — `postMessage` with Two Issues

```javascript
window.addEventListener("message", e => {
  document.querySelector("#notice").innerHTML = e.data.message;
});
```

**Task:** point out two independent checks and matching test cases.

**Guided answer:** verify `event.origin`/`source` and message schema; render with context-safe text/sanitizer. Test disallowed origin and HTML marker from allowed origin.

### Exercise 5 — Semgrep Flags Too Many `innerHTML` Uses

A rule catches every `innerHTML` assignment, producing 50 findings: 30 are developer constants, 10 use DOMPurify, and 10 take API data.

**Task:** propose a triage workflow focused on quality instead of deleting the rule.

**Hint:** group by source/sink/risk path; verify constants, sanitizer source/version/policy, and trace API fields; add taint modeling, tests, and documented suppressions. Do not merge the `10 API findings` as duplicates just because they hit a similar sink.

### Exercise 6 — React vs. Raw HTML

Compare:

```jsx
<p>{comment.text}</p>
<div dangerouslySetInnerHTML={{ __html: comment.text }} />
```

**Task:** explain the differing risks and how to handle mandatory rich text.

**Guided answer:** default interpolation renders text; the raw HTML API injects HTML. When rich text is required, use a properly configured sanitizer, pin its version, run browser tests, and consider Trusted Types/CSP.

### Exercise 7 — DAST Ran Without Triggering Events

ZAP only fetched `GET /dashboard` and reported 0 alerts. Dangerous code sits in a handler triggered only when clicking “Show preview”.

**Task:** classify the result and add tests.

**Guided answer:** `COVERAGE_GAP` for the unexecuted interaction/source–sink; add a browser click test with a marker, positive control, and post-render DOM inspection. Never mark `PASS` solely from discovered URLs.

### Exercise 8 — Does CSP Make the Finding Disappear?

A page enforces CSP; the DOM creates an HTML node from an untrusted marker, while an inline event handler probe is blocked.

**Task:** evaluate both layers and remediation steps.

**Guided answer:** HTML injection was observed; execution is not proven under the current browser/policy. Still fix the sink using context-safe text/sanitization, verify CSP and Trusted Types support, and avoid absolute claims.

### Exercise 9 — Create a CI Test with a Positive Control

Write a Playwright test taking a fragment, verifying `#preview` updates for a valid text marker, then testing an HTML marker and asserting no matching node exists. Add a post-load `hashchange` case. Record build/route/browser, status `PASS`/`FAIL`/`NOT_RUN`, and evidence.

### Exercise 10 — One Root Bug, Multiple Paths

A shared renderer `renderMessage` is called from:

- Query string on `/search`.
- Chat WebSocket on `/chat`.
- Comment JSON on `/comments`.

**Question:** Can one function be fixed centrally? Do you need one or three regression tests?

**Hint:** one root cause can be fixed centrally, yet **three source/interaction paths** require independent verification. Do not drop two paths from reporting just because they share a sink.

## 21. Review Checklist for DOM-Based XSS and Scanner Results

- [ ] Distinguished DOM-based XSS from reflected/stored by where HTML/JS interpretation occurs.
- [ ] Identified attacker/user-controlled sources rather than searching only HTTP responses.
- [ ] Checked `location.search`, `location.hash`, `postMessage`, storage, API data, and event-driven sources.
- [ ] Traced propagation through helpers, component state, async callbacks, and frameworks.
- [ ] Distinguished `textContent`/text interpolation from HTML parsing sinks.
- [ ] Audited `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, and raw HTML framework APIs.
- [ ] Reviewed event-handler, URL scheme, attribute, iframe `srcdoc`, and rich-text contexts.
- [ ] Did not treat URL parsing or decoding as HTML sanitization.
- [ ] Did not treat `postMessage` origin validation as a substitute for safe rendering.
- [ ] For raw HTML, checked sanitizer version, allowlist, and post-sanitization mutations.
- [ ] Verified whether CSP is enforced or Report-Only, plus script sources and key exceptions.
- [ ] Checked Trusted Types where used, including browser support and policy implementation.
- [ ] Audited JS/TS/JSX/templates/lazy chunks belonging to the target build.
- [ ] Triaged Semgrep/CodeQL findings by source→sink, not a single pattern match.
- [ ] Configured DAST/ZAP Context and authentication properly, not scanning only the login page.
- [ ] Verified browser loaded scripts/hydration and triggered target routes/events/feature flags.
- [ ] Tested browser-only sources such as URL fragments and `postMessage`.
- [ ] Included positive controls proving test data reached the target component.
- [ ] Distinguished marker text, HTML node interpretation, and code execution.
- [ ] Did not treat a non-executing `<script>` probe in `innerHTML` as universal proof.
- [ ] Preserved distinct risk paths even when sharing a renderer/sink.
- [ ] Added regression tests targeting product browsers and versions.
- [ ] Distinguished `FALSE_POSITIVE`, `REVIEW_REQUIRED`, `INCONCLUSIVE`, `NOT_RUN`, and `COVERAGE_GAP`.
- [ ] Did not treat `0 findings` or `200 OK` as a guarantee that the entire DOM is safe.
- [ ] Artifacts contain no tokens, cookies, personal data, or real customer info.
- [ ] CI/CD measures coverage by **source–sink–route–interaction–identity**, not URL count alone.
- [ ] Exceptions/suppressions have owners, justifications, and review dates.

**Conclusion:** DOM-based XSS arises when **untrusted data is routed by browser JavaScript into a dangerous interpretation context**. The server may not reflect input in responses—especially for `location.hash`, `postMessage`, and client-side state—so HTTP-only DAST can miss it. SAST with **Semgrep/CodeQL** locates source–sink paths in code; DAST with **ZAP and browser automation** verifies routes, events, DOM mutations, and runtime policies. A trustworthy assessment combines **context-safe rendering, sanitizers/Trusted Types/CSP as defense-in-depth, controlled tests with baselines, and honest coverage reporting in CI/CD**.

## References

- [OWASP DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html) — sources, sinks, and context-based defenses.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — encoding, sanitization, and output contexts.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — XSS testing methodology and evidence verification.
- [MDN — Cross-site scripting (XSS)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/XSS) — browser mechanics, DOM sinks, and defenses.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML) and [Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent) — differences between HTML parsing and text.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage) — `origin`/`source` checks and message handling.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API) and [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP) — browser support and policy constraints.
- [DOMPurify documentation](https://github.com/cure53/DOMPurify) — HTML sanitizer and allowlist configuration.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, browser/AJAX exploration, scanner, contexts, and authentication.
- [Playwright Documentation](https://playwright.dev/docs/intro) — browser automation and DOM assertions.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — rules, path/dataflow analysis, and SAST verification.
