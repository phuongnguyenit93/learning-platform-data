# Opaque Origin: Special Origin Identities in the Browser

> **Chapter:** Origin  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing the security boundary between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

A standard web page has an origin determined by **scheme, hostname, and port**. However, the browser can also assign a document an **opaque origin**: an internal origin identity not represented by a scheme–host–port tuple. This mechanism is particularly important when embedding untrusted content in iframes, loading `data:` documents, or enforcing `sandbox` policies.

Core takeaway: multiple opaque origins can serialize to the exact same string **`"null"`** when exposed externally, yet they are **not the same origin**. The display string does not replace the browser's internal security identity.

## Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish between a **tuple origin** and an **opaque origin**, and explain why two opaque origins both represented as `"null"` remain distinct.
2. Predict the origin of `data:`, `about:blank`, `about:srcdoc`, `blob:`, and `file:` documents as well as iframes with and without `sandbox`.
3. Analyze the impact on the **Same-Origin Policy (SOP)**, DOM read access, storage, cookies, Fetch, CORS, and `postMessage`.
4. Configure sandboxed iframes to isolate untrusted content from the main page while still supporting necessary communication.
5. Practice observing `MessageEvent.origin` values and `SecurityError` exceptions using DevTools.
6. Identify dangerous misconfigurations, especially treating `Origin: null` as a trusted identity on the server.

## 1. Standard Origins and Opaque Origins

### 1.1 Tuple Origin

In the web model, the origin of an HTTP(S) URL is typically a tuple:

\[
\text{origin}=(\text{scheme},\ \text{host},\ \text{port})
\]

Examples:

| URL | Origin | Compared to `https://app.example.com` |
|---|---|---|
| `https://app.example.com/profile` | `https://app.example.com` | Same-origin |
| `https://app.example.com:8443/api` | `https://app.example.com:8443` | Cross-origin due to different port |
| `https://api.example.com/data` | `https://api.example.com` | Cross-origin due to different host |
| `http://app.example.com` | `http://app.example.com` | Cross-origin due to different scheme |
| `https://app.example.com/a?q=1` | `https://app.example.com` | Same-origin; path/query do not determine origin |

Origins of this tuple form are called **tuple origins**. The browser uses origin comparison to decide whether JavaScript in one document may read content from or directly manipulate another document.

### 1.2 Definition of Opaque Origin

An **opaque origin** is an origin identified internally by the browser with its own distinct value, without a tuple-origin scheme, host, or port. Intuitively, we can illustrate two newly allocated opaque origins as two distinct identities:

~~~text
A = (https, app.example.com, 443)  → serializes as "https://app.example.com"
B = opaque-id-01                    → serializes as "null"
C = opaque-id-02                    → serializes as "null"

sameOrigin(A, B) = false
sameOrigin(B, C) = false
~~~

**`"null"` here is a literal string**, distinct from the JavaScript value `null` or the absence of an HTTP `Origin` header. The fact that two origins both *serialize* to `"null"` does not make them same-origin.

Contexts where this string commonly appears:

- The `Origin: null` header in certain cross-origin requests originating from an opaque origin.
- The value `event.origin === "null"` in a `message` event sent from a document with an opaque origin.
- Certain URLs and diagnostic tools represent the source as `null`; exact values depend on the API.

**Do not use the string `"null"` as a trusted identifier** for a specific application, iframe, or account.

### 1.3 Why Do We Need Opaque Origins?

If an e-commerce site lets users submit HTML content and renders a preview, that content may contain malicious scripts. If the preview iframe were considered same-origin with the main page, scripts could access the page's DOM, Web Storage, or sensitive interfaces.

Opaque origins help **force a document to be isolated** from the main page's origin. This is especially useful when using an iframe `sandbox` without the `allow-same-origin` permission.

~~~mermaid
flowchart TD
    A["Main page<br/>https://app.example.com"] --> B["iframe srcdoc<br/>no sandbox"]
    A --> C["iframe srcdoc<br/>sandbox=allow-scripts"]
    B --> D["Inherits parent origin"]
    C --> E["Separate opaque origin"]
    D --> F["Can be same-origin with parent"]
    E --> G["Cannot directly read parent DOM under SOP"]
~~~

An opaque origin **is not a network anonymity mechanism**: the document can still load resources and send requests if policies allow; servers can still receive those connections.

## 2. When Does a Document Have an Opaque Origin?

| Case | Typical Origin | Key Point to Remember |
|---|---|---|
| Standard HTTP(S) page | Tuple origin | Determined from scheme + host + port |
| `data:text/html,...` document | **New opaque origin** | Two separate `data:` documents are not same-origin just because they share the same URL string |
| Iframe with `sandbox` and **without** `allow-same-origin` | **Opaque origin** | Even when the content comes from a URL on the same host as the parent page |
| Unsandboxed `srcdoc` iframe | Typically inherits parent origin | `about:srcdoc` is not automatically opaque |
| `about:blank` page created/embedded by another page | Typically inherits creating page's origin | Exceptions exist depending on creation method and sandboxing |
| `blob:` URL created inside a tuple-origin document | Typically carries creating environment's origin | Not automatically opaque just because it uses the `blob:` scheme |
| `blob:` URL created from an opaque-origin environment | Bound to creating environment's opaque origin | Can result in URLs of the form `blob:null/...` |
| `file:` URL | Depends on browser/implementation; often restricted like opaque | Do not assume two local files in the same directory are same-origin |
| Sandboxed iframe **with** `allow-same-origin` | Not forced opaque by sandbox | Does not mean it is same-origin with the parent if the URL is actually cross-origin |

### 2.1 `data:` Documents

A `data:` URL embeds data directly inside the URL:

~~~html
<iframe src="data:text/html,%3Ch1%3EHello%3C%2Fh1%3E"></iframe>
~~~

The document here typically receives a fresh **opaque origin**. A parent page creating the iframe does not grant its own origin to the `data:` content. Creating another iframe from the exact same `data:` URL should also not be assumed to make those two iframes same-origin.

Modern browsers also impose separate restrictions on top-level navigation to `data:`. The example above illustrates the origin semantics of an embedded document, not a guarantee that every browser or CSP permits all `data:` navigations.

### 2.2 `about:blank` and `srcdoc` Typically Inherit Origin

Example:

~~~html
<iframe srcdoc="<p>Content created by parent page</p>"></iframe>
~~~

Without `sandbox`, `srcdoc` normally receives the parent page's origin. An `about:blank` document created by another page also typically inherits the origin of the creating/embedding context.

However, with this configuration:

~~~html
<iframe
  sandbox="allow-scripts"
  srcdoc="<p>Preview with script, but origin-isolated</p>">
</iframe>
~~~

the `sandbox` attribute **without** `allow-same-origin` causes the document to receive an **opaque origin**. Even though the HTML content was supplied by the parent page itself, the iframe still cannot directly read the parent's DOM under SOP.

**Note:** `location.href` or `location.origin` reflects the URL and context of the Location API; in sandboxed scenarios, do not infer the *effective security origin* solely from the displayed URL string. Observe the sandbox policy, DOM access behavior, and `postMessage` message origins.

### 2.3 `blob:` Does Not Automatically Create an Opaque Origin

Example:

~~~js
const blob = new Blob(
  ['<h1>Generated document</h1>'],
  { type: 'text/html' }
);
const blobUrl = URL.createObjectURL(blob);
~~~

If the code runs in `https://app.example.com`, the blob URL normally binds to the origin of the environment that created it. When code runs inside an environment that already has an opaque origin, the blob URL can bind to that opaque origin.

Do not deduce an origin solely from the URL prefix. How an origin is established depends on **URL type, document creation context, and sandbox policy**.

### 2.4 `file:` Depends on the Browser

Policies for local files vary across browsers and versions; many browsers apply strong isolation policies to `file:`. Therefore, when building hands-on exercises, serve pages over `http://localhost` instead of opening them directly via `file://`. An example working from disk in one browser does not prove the origin rules that apply in production.

## 3. Same-Origin Policy with Opaque Origins

### 3.1 Isolated from Reading the Parent Page's DOM

Suppose `https://app.example.com` creates an iframe:

~~~html
<iframe
  id="preview"
  sandbox="allow-scripts"
  srcdoc="<script>console.log('iframe runs script')</script>">
</iframe>
~~~

Scripts inside the iframe are allowed to run because `allow-scripts` is present. Yet without `allow-same-origin`, the iframe receives an opaque origin. Permission to run scripts **is different from** permission to read a different origin's DOM.

Inside the iframe, accesses like the following can be blocked by SOP and throw `SecurityError`:

~~~js
try {
  console.log(parent.document.body.innerText);
} catch (error) {
  console.log(error.name); // Usually "SecurityError"
}
~~~

The reverse is also true: JavaScript on the parent page cannot arbitrarily read the DOM of an opaque-origin iframe, even when the parent page itself supplied the `srcdoc` content.

### 3.2 Two Iframes Both Reporting `null` Still Have Different Origins

If you create two sandboxed iframes A and B, each iframe gets an opaque origin:

~~~text
iframe A  ── security origin ──> opaque-A ── serialize ──> "null"
iframe B  ── security origin ──> opaque-B ── serialize ──> "null"

opaque-A !== opaque-B
~~~

Seeing `event.origin` equal `"null"` for both **does not prove they are allowed to access each other's documents**.

### 3.3 SOP Does Not Forbid All Communication

SOP restricts many forms of direct data/DOM access, but does not mean all communication across different origins is forbidden. For example, cross-origin pages can exchange intentionally packaged data via `window.postMessage`.

~~~js
parent.postMessage(
  { type: 'widget-ready', version: 1 },
  '*'
);
~~~

In this example, only public state is sent. Using target `"*"` without controls can leak sensitive data if the frame navigates; real communication designs must verify the source, payload, and frame lifecycle.

## 4. Storage, Cookies, and Network Requests

### 4.1 Web Storage Cannot Be Used Like a Standard Origin

`localStorage`, `IndexedDB`, and many storage capabilities are bound to origin and browser access policies. Documents with an opaque origin typically **cannot use origin-bound storage like standard HTTP(S) pages**.

Use `try/catch` to detect this:

~~~js
try {
  localStorage.setItem('demo', 'value');
  console.log('localStorage available');
} catch (error) {
  console.log('Storage blocked:', error.name);
}
~~~

Inside an opaque iframe, this operation may throw `SecurityError`. Do not design a sandboxed widget expecting to read tokens from `localStorage` or the main page's cookies.

### 4.2 Cookies Follow a Different Mechanism Than SOP

Cookies follow **Domain, Path, Secure, HttpOnly, SameSite** rules, along with site context and browser cookie policies. This is a different system from tuple/opaque origin identity.

When a document is forced into an opaque origin by sandboxing:

- Scripts generally cannot use `document.cookie` as a standard same-origin document would.
- You cannot assume every outbound request carries no cookies. That still depends on the destination URL, Fetch `credentials` option, cookie attributes, site context, third-party cookie restrictions, and browser policies.
- `HttpOnly` cookies cannot be read directly by JavaScript, yet a valid request can still have cookies attached by the browser if sending conditions are met.
- `SameSite` checks **site** boundaries, whereas CORS/SOP check **origin**; cross-origin is not necessarily cross-site.

Therefore, when analyzing risk, check **DOM/storage access permissions**, **whether cookies are sent**, and **whether the server accepts the request** separately.

### 4.3 Fetch from an Opaque Origin

Suppose an opaque iframe sends:

~~~js
const response = await fetch('https://api.example.com/public', {
  mode: 'cors',
  credentials: 'omit'
});
const data = await response.json();
~~~

The API has the tuple origin `https://api.example.com`, while the iframe has an opaque origin. This is a **cross-origin request**. For a CORS-governed request carrying an `Origin` header, the browser may send:

~~~http
GET /public HTTP/1.1
Host: api.example.com
Origin: null
Accept: */*
~~~

Not every request carries an `Origin` header; check the method, mode, resource type, and browser behavior.

If the endpoint is genuinely public and requires no credentials, the API can use:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
~~~

When other Fetch/CORS conditions match, the script can read the response. An opaque origin **is not an absolute network ban**.

### 4.4 Risks When CORS Allows `Origin: null`

Example server configuration:

~~~http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
~~~

This configuration **must be avoided if the goal is to trust only a specific iframe**. Many untrusted contexts can produce requests whose origin serializes to `null`. The server cannot distinguish individual opaque origins using this header string alone.

If credentials are actually sent and other CORS conditions are satisfied, this configuration can allow code from many opaque contexts to read sensitive responses. Third-party cookie blocking may restrict some cases, but does not turn `null` into a trustworthy identifier.

| Response Configuration | Credentials Mode | CORS Outcome for Opaque Iframe |
|---|---|---|
| No `Access-Control-Allow-Origin` | `omit` | Cannot read CORS-governed response |
| `Access-Control-Allow-Origin: *` | `omit` | Readable if other conditions are valid |
| `Access-Control-Allow-Origin: *` | `include` | Response not shared because wildcard is invalid with `include` mode |
| `Access-Control-Allow-Origin: null` and `Access-Control-Allow-Credentials: true` | `include` | Readable if other conditions are valid; **unsafe if trusting all opaque origins by default** |
| `Access-Control-Allow-Origin: https://app.example.com` | `omit` | Does not match an opaque origin serialized as `null` |

Proper defense: define an exact origin allowlist for frontends with tuple origins when CORS is needed, while enforcing **authentication, authorization, CSRF protection, and validation** on the server. **CORS does not replace authentication or CSRF defenses**; forms and other requests can reach the server even when scripts cannot read the response.

### 4.5 Do Not Confuse Opaque Origin with Opaque Response

These are two distinct concepts:

- **Opaque origin:** security identity of a document/context.
- **Opaque response:** a Fetch response type (e.g., from `mode: 'no-cors'` in many cross-origin cases) that prevents JavaScript from directly reading the body, real status, and headers.

~~~js
const response = await fetch('https://cdn.example.net/pixel.png', {
  mode: 'no-cors'
});
console.log(response.type); // Typically "opaque"
~~~

`no-cors` does not "fix CORS errors" to let you read JSON. A document with a tuple origin can still receive an opaque response, and a document with an opaque origin can still read valid CORS responses.

## 5. Iframe Sandbox: Using It Correctly

The `sandbox` attribute applies restrictions such as forbidding scripts, forms, popups, top-level navigation, and **forcing an opaque origin**. Omitting `allow-same-origin` forces the document to be opaque; adding `allow-same-origin` only removes that restriction, **it does not create a same-origin relationship with a URL that is already cross-origin**.

### 5.1 Permissions Table for `srcdoc` Iframes

Suppose the parent page has origin `https://app.example.com`:

| Configuration | Scripts in Iframe | Typical Origin | Consequence |
|---|---|---|---|
| No `sandbox` | Can run under normal policies | Inherits parent origin | Can read parent DOM per SOP |
| `sandbox=""` | Blocked by sandbox | Opaque | Strong isolation, many features blocked |
| `sandbox="allow-scripts"` | Allowed to run | **Opaque** | Runs scripts but cannot directly read parent DOM |
| `sandbox="allow-same-origin"` | Still blocked by sandbox | Inherits parent origin | Does not grant script execution by itself |
| `sandbox="allow-scripts allow-same-origin"` | Allowed to run | Inherits parent origin | Dangerous for untrusted same-origin content |

If the iframe loads from a URL cross-origin to the parent, `allow-same-origin` only removes the forced opaque origin; SOP between the two real origins still applies.

**Avoid combining `allow-scripts` and `allow-same-origin` for untrusted content served from the same origin as the parent page.** A same-origin script can manipulate the iframe element and create a path to weaken the sandbox upon navigation/reload. Serve user content previews from a **separate origin** and grant only minimal permissions.

### 5.2 Preview Embedding Example

~~~html
<iframe
  title="User content preview"
  src="https://preview.example.net/widget"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer">
</iframe>
~~~

This setup allows scripts in the widget while forcing the document to use an opaque origin. If the preview does not need scripts, keep `sandbox=""` for stronger restriction. If forms/popups/downloads are required, evaluate each privilege before adding the corresponding flag.

### 5.3 CSP and Supporting Security Headers

For example, the parent page can return:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; frame-src https://preview.example.net; object-src 'none'; base-uri 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
~~~

- **CSP `frame-src`:** restricts which iframes the parent page may load.
- **CSP `frame-ancestors`** and **X-Frame-Options:** specify who may embed the page, helping prevent clickjacking; they do not directly turn a document into an opaque origin.
- **CSP `sandbox`:** when sent as a response header, can enforce sandboxing; without `allow-same-origin`, the document can be forced into an opaque origin.
- **CSP `connect-src`:** restricts fetch/XHR/WebSocket targets; distinct from CORS, which governs who may read cross-origin responses.
- **Trusted Types:** helps govern dangerous DOM sinks to reduce DOM XSS in supporting browsers; does not replace sandboxing and does not create an opaque origin by itself.

These policies support one another, each with its own scope. User content still requires context-aware encoding/sanitization, input validation, and server-side authorization.

## 6. `postMessage` with a `"null"`-Origin Sender

### 6.1 Why Not Trust Based Only on `event.origin`

The following code is insufficient to verify a specific iframe:

~~~js
window.addEventListener('message', (event) => {
  if (event.origin === 'null') {
    // DO NOT automatically treat this as a trusted internal widget.
  }
});
~~~

Another sandboxed or `data:` document could also send a message with that origin value. Verifying identity using the literal string `"null"` is flawed in the security model.

### 6.2 Basic Message Filter

The parent page can receive **non-sensitive** status notifications from a known iframe:

~~~js
const widget = document.querySelector('#widget');

window.addEventListener('message', (event) => {
  if (event.source !== widget.contentWindow) return;
  if (!event.data || event.data.type !== 'widget-ready') return;
  if (event.data.version !== 1) return;

  console.log('Widget reported ready:', event.origin);
});
~~~

Key points to observe:

1. **`event.source`** ties to the expected browsing context, though an iframe can navigate, so its lifecycle must be controlled.
2. **`event.data`** must be validated for type, schema, data bounds, and business meaning. Do not pass received HTML into dangerous DOM sinks.
3. If sensitive operations are needed, use a **session-bound nonce/capability** and handshake protocol; do not treat a `ready` message as authentication.
4. **MessageChannel/MessagePort** can provide a controlled communication channel once established, though you must still ensure the port is handed to the right party.
5. **`postMessage(..., "*")`** may be required when the target is an opaque origin that cannot be expressed as an exact tuple origin; do not transmit secrets without verifying the recipient and preventing frame navigation risks.

Remember that `event.source` and message validation are filtering layers; they **do not replace server authentication** when performing critical operations.

## 7. Hands-On: Observing the Real Origin of an Iframe

This exercise compares two iframes with **identical `srcdoc` content** but different sandbox configurations.

### 7.1 Save the File `opaque-origin-lab.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Opaque origin lab</title>
</head>
<body>
  <h1>Opaque origin lab</h1>
  <p>Iframe A has no sandbox; iframe B has sandbox="allow-scripts".</p>

  <iframe id="regular" title="Iframe A"></iframe>
  <iframe id="isolated" title="Iframe B"
          sandbox="allow-scripts"></iframe>
  <pre id="log" aria-live="polite"></pre>

  <script>
    const regular = document.querySelector('#regular');
    const isolated = document.querySelector('#isolated');
    const log = document.querySelector('#log');

    // Split closing tag name so the parser does not end the parent script early.
    const childDocument = [
      '<!doctype html><html lang="en">',
      '<meta charset="utf-8"><h2>Child document</h2>',
      '<script>',
      'let storage;',
      'try {',
      '  localStorage.setItem("opaque-origin-lab", "ok");',
      '  storage = "available";',
      '} catch (error) {',
      '  storage = error.name;',
      '}',
      'parent.postMessage({type:"lab-result", storage}, "*");',
      '</scr' + 'ipt>',
      '</html>'
    ].join('\n');

    window.addEventListener('message', (event) => {
      if (!event.data || event.data.type !== 'lab-result') return;

      let frameName;
      if (event.source === regular.contentWindow) {
        frameName = 'A: regular';
      } else if (event.source === isolated.contentWindow) {
        frameName = 'B: sandbox';
      } else {
        return;
      }

      log.textContent +=
        frameName +
        '\n  event.origin = ' + JSON.stringify(event.origin) +
        '\n  localStorage = ' + event.data.storage +
        '\n\n';
    });

    regular.srcdoc = childDocument;
    isolated.srcdoc = childDocument;
  </script>
</body>
</html>
~~~

In the demo, the message contains only public observation data. The `allow-scripts` flag on iframe B is needed so JavaScript in the child document can send its result.

### 7.2 Serve Over localhost

Place the HTML file in a separate directory and serve it via HTTP. For example, using built-in Node.js with no external packages:

~~~bash
node -e "const h=require('node:http'),f=require('node:fs');h.createServer((q,r)=>{r.setHeader('Content-Type','text/html; charset=utf-8');f.createReadStream('opaque-origin-lab.html').on('error',()=>{r.statusCode=404;r.end('Not found')}).pipe(r)}).listen(8080)"
~~~

Then open **http://localhost:8080**. Do not use `file://` for this lab because local file policies can differ between browsers.

### 7.3 Predict and Verify

| Observation | Iframe A: no sandbox | Iframe B: `sandbox="allow-scripts"` |
|---|---|---|
| Content | `srcdoc` | Same `srcdoc` |
| Scripts run | Yes unless blocked by another policy | Yes due to `allow-scripts` |
| `event.origin` on parent page | Typically `"http://localhost:8080"` | **`"null"`** |
| `localStorage` | Typically works | Typically throws **SecurityError** |
| Read parent DOM under SOP | Allowed due to inherited origin | Blocked |

Using DevTools in the parent page context, try:

~~~js
document.querySelector('#regular').contentWindow.document.body
document.querySelector('#isolated').contentWindow.document.body
~~~

The first command typically returns iframe A's DOM; the second is typically denied due to cross-origin isolation. Exact error names or messages may differ across browsers.

**Extension exercise:** create iframe C with the same `sandbox="allow-scripts"` and same `srcdoc`. C and B may both send `"null"`, yet cannot read each other's DOM because each receives a separate opaque origin.

### 7.4 Observe CORS if Using a Test API

If an opaque iframe calls `http://localhost:4000/public` using Fetch in `cors` mode, inspect Network:

- The `Origin` header of a CORS-governed request from the opaque iframe may be `null`, whereas from iframe A it will be `http://localhost:8080`.
- If the response lacks required CORS headers, JavaScript cannot read the data even though the server received the GET.
- If the response is public data and `Access-Control-Allow-Origin: *`, the script can read the response when credentials are omitted and other conditions pass.
- If CSP's `connect-src` blocks the target, the request may not be sent at all; this is a different error from CORS.
- Do not test against real accounts or systems you are not authorized to test.

## 8. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Two origins that both serialize to `null` are same-origin" | Opaque origins have distinct internal identities; the serialized string is not a same-origin check |
| "`srcdoc` is always opaque" | Without `sandbox`, `srcdoc` typically inherits the embedding page's origin |
| "`blob:` is always opaque" | Standard blob URLs carry the origin of the creating environment |
| "`allow-scripts` grants permission to read the parent DOM" | Script execution permission and SOP are two separate checks |
| "`allow-same-origin` makes a cross-origin URL same-origin with the parent" | It only removes the sandbox's forced opaque origin; the URL's real origin is preserved |
| "CORS `Origin: null` identifies a specific trusted iframe" | Many untrusted sources can serialize to `null` |
| "Opaque origins cannot send HTTP requests" | Requests can still be sent if policies permit, but are treated as cross-origin where applicable |
| "`no-cors` turns an opaque response into readable data" | Opaque response is a Fetch response type with an unreadable body, distinct from opaque origin |
| "`event.origin === 'null'` is authentication" | You must validate source, payload, session, and appropriate authentication mechanisms |
| "Enabling Trusted Types is enough to isolate an iframe" | Trusted Types prevent DOM XSS at applicable sinks, not a replacement for sandbox/SOP |

## 9. Self-Check Questions

**Question 1.** Two iframes both contain `data:text/html,...` and both send `event.origin === "null"`. Are they considered same-origin?

**Answer:** No. Separate `data:` documents are assigned different opaque origins. The value `"null"` is only the serialization.

**Question 2.** The page `https://app.example.com` embeds a `srcdoc` iframe with `sandbox="allow-scripts"`. Can scripts inside the iframe read `parent.document.cookie`?

**Answer:** Not under same-origin privileges. The iframe has an opaque origin distinct from the parent; SOP blocks reading the parent's DOM/cookies even though scripts are allowed to run.

**Question 3.** Do all `blob:` URLs have an opaque origin?

**Answer:** No. A blob URL typically binds to the origin of its creating environment. If created inside a tuple origin, it usually binds to that tuple origin; if created inside an opaque origin, it can bind to that opaque origin.

**Question 4.** Does an API returning `Access-Control-Allow-Origin: null` guarantee it only allows your own application's sandboxed iframe?

**Answer:** No. Many other contexts also have origins that serialize to `null`. Do not treat this value as a trusted identifier; use authentication, authorization, and corresponding server-side controls.

**Question 5.** Why is `sandbox="allow-scripts allow-same-origin"` risky for untrusted HTML served from the same origin as the parent page?

**Answer:** Scripts can execute and are no longer forced into an opaque origin. If genuinely same-origin with the parent, they may be able to modify the iframe element and weaken the sandbox upon reload. Isolate with a separate origin and minimal privileges.

**Question 6.** An opaque iframe cannot use `localStorage`. Does that prove none of its requests carry cookies?

**Answer:** No. Storage permissions and cookie-sending rules are two separate mechanisms. You must check Fetch credentials, SameSite, Secure, cookie scope, and browser policies.

**Question 7.** If a parent page wants to exchange non-sensitive information with an opaque iframe while preserving SOP, which mechanism should it use?

**Answer:** `postMessage` or a MessageChannel designed with source, schema, and lifecycle validation. Never rely on `event.origin === "null"` as sole proof of identity.

## 10. Application Checklist

Before deciding to trust or grant permissions to a document with an opaque origin, ask:

1. **Why was an opaque origin created?** Due to `data:`, sandbox lacking `allow-same-origin`, a prior opaque environment, or browser specifics?
2. **Are scripts allowed to execute?** This permission is separate from permission to read DOM, cookies, or storage.
3. **Which origins can it read?** Never use the string `"null"` to assume a same-origin relationship.
4. **Which APIs does it call?** Check CSP, Fetch mode, CORS, and server controls.
5. **Can credentials travel with the request?** Evaluate cookie flags, SameSite, and browser policies.
6. **Who is sending `postMessage` messages?** Validate the source and payload validity; use a capability/nonce for sensitive operations.
7. **What roles do CSP, sandbox, Trusted Types, and frame headers play?** Apply the right defensive layer for XSS, CSRF, clickjacking, and isolation.

**Key takeaway:** An opaque origin is an internal security identity that separates a document from normal same-origin privileges. Multiple opaque origins serialize to **`"null"`** yet are **not same-origin**. Application defense still requires combining least-privilege sandboxing, SOP, properly scoped CORS, cookie/CSRF protection, CSP, Trusted Types, and framing controls.

## References

- [WHATWG HTML Standard — Origins](https://html.spec.whatwg.org/multipage/browsers.html#concept-origin)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — Data URLs](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Schemes/data)
- [MDN — Iframe and the sandbox attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage)
