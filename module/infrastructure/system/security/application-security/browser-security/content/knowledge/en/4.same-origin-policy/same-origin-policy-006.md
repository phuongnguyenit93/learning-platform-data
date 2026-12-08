# Cross-Origin Frame: Security Boundaries When Embedding Cross-Origin Pages

A web application may embed a payment page, analytics chart, video, login portal, or partner widget via an `<iframe>` tag. Embedding looks simple, yet **the parent page** and **the child page inside the iframe** may belong to different origins, hold different privileges, and be governed by different security policies.

A **cross-origin frame** is an iframe whose running document has a different origin from the document attempting to access it. The Same-Origin Policy (SOP) restricts direct reading and manipulation between those two documents. However, restricting DOM access **does not automatically block page embedding, message passing, network requests, or tricking users into clicking**. Therefore, SOP must be combined with `postMessage`, sandboxing, CSP, and server-side checks.

This lesson belongs to the **Same-origin policy** chapter, within the scope of `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing browser, origin, cookie, CORS, and isolation boundaries; connecting defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Determine when an iframe is same-origin or cross-origin with its parent page.
2. Distinguish **being able to embed an iframe** from **being able to read the iframe's content** and **being able to send messages**.
3. Use `window.postMessage()` with `targetOrigin`, `event.origin`, `event.source`, and payload structure validation.
4. Explain the differences among `iframe sandbox`, CSP `frame-src`, CSP `frame-ancestors`, and `X-Frame-Options`.
5. Identify risks caused by third-party cookies, XSS, CSRF, clickjacking, and poorly controlled iframe integrations.
6. Perform a two-origin experiment and capture evidence using DevTools.

## 2. An iframe creates a separate browsing context

`<iframe>` creates a *nested browsing context* to load a document inside another page. Consider two addresses:

- Parent page: `https://portal.example.com/dashboard`.
- Child page: `https://reports.example.net/widget`.

The parent page can write:

```html
<iframe
  id="report-frame"
  src="https://reports.example.net/widget"
  title="Partner report">
</iframe>
```

For HTTP(S), an origin is the tuple **scheme + hostname + effective port**. The two URLs above have different hostnames and therefore different origins. Even with the same hostname, differing only in scheme or port is enough to create a different origin.

| Parent page | Page inside iframe | Conclusion |
| --- | --- | --- |
| `https://app.example.com/a` | `https://app.example.com/b` | Same origin: same scheme, hostname, and default port 443. |
| `https://app.example.com` | `https://api.example.com` | Cross-origin: different hostname, even though usually same-site. |
| `https://app.example.com` | `http://app.example.com` | Cross-origin: different scheme. |
| `https://app.example.com` | `https://app.example.com:8443` | Cross-origin: different port. |
| `http://localhost:3000` | `http://localhost:3001` | Cross-origin: different port. |

Path, query string, and fragment do not participate in origin comparison. **Same-site** (typically based on scheme and registrable domain) is a different concept, mainly useful when analyzing `SameSite` cookies and cross-page requests.

An iframe may start at origin A and then navigate to origin B. JavaScript access permissions must be evaluated against **the origin of the currently active document and its security context**, not merely the initial `src` attribute on the iframe element.

## 3. How does SOP apply between parent page and iframe?

SOP maintains a boundary between two cross-origin documents. Browsers allow the parent page to hold a restricted reference to the child window (`WindowProxy` via `iframe.contentWindow`), without thereby allowing it to read the child's entire `document` or private data.

```mermaid
flowchart LR
    P["Parent: portal.example.com"] -->|Create iframe / valid navigation| F["Frame: reports.example.net"]
    P -.->|Direct DOM read: blocked by SOP| F
    P -->|postMessage with explicit targetOrigin| F
    F -->|postMessage with origin verification| P
    H["CSP frame-ancestors on frame response"] -->|Decides which parents may embed| F
    C["CSP frame-src on parent response"] -->|Restricts which frames may be loaded| P
```

### Common access permissions

| Operation from parent page | Same-origin iframe | Cross-origin iframe |
| --- | --- | --- |
| Obtain `iframe.contentWindow` | Possible | Possible to obtain a restricted reference (`WindowProxy`). |
| Read `iframe.contentDocument` | Usually readable, unless isolated additionally | Usually returns `null`. |
| Read `iframe.contentWindow.document` | Usually readable | Blocked by SOP; usually throws `SecurityError`. |
| Read iframe's DOM, JS variables, or `localStorage` | Usually allowed within same origin, subject to other policies | Cannot be read directly. |
| Call `postMessage` to iframe | Allowed | Allowed; must specify and verify origin. |
| Navigate iframe via element's `src` | Allowed if other policies do not block | Usually allowed when navigation/embedding policies permit. |
| Read HTTP responses called by script from another origin | Follows fetch rules | Requires CORS or appropriate sharing mechanism; iframe does not auto-grant response read access. |

Actual permissions also depend on `sandbox`, CSP, Permissions Policy grants, document type, and navigation state. **Do not use SOP to replace API authentication and authorization:** a request permitted by the browser can still be rejected by the server for lacking business permissions.

### Why does `contentWindow` exist while `document` is denied?

The parent page may need to send messages or perform certain restricted window operations without reading the child's data. Therefore, the browser does not completely hide the cross-origin window object. Try in the parent page's Console:

```js
const frame = document.querySelector('#report-frame');

console.log(frame.contentWindow); // Has a WindowProxy reference.
console.log(frame.contentDocument); // Usually null if cross-origin.

try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.log(error.name); // Usually "SecurityError".
}
```

If the code above runs before the iframe finishes loading, the result may reflect the initial document (`about:blank`) inheriting the parent page's origin. Therefore, run it **after the `load` event** and verify that the iframe has navigated to the target document before drawing conclusions.

Reading the `src` attribute on the iframe element only returns **the URL declared in the parent DOM**. It does not prove that the parent page is permitted to read the current `location.href` inside the child window after redirects or navigation.

## 4. Embedding an iframe is not a CORS `fetch`

Embedding a document via:

```html
<iframe src="https://reports.example.net/widget"></iframe>
```

does not by default require the target server to return `Access-Control-Allow-Origin`. The browser can **load and display** a cross-origin page while still preventing the parent page from **reading the DOM inside**.

Conversely:

```js
const response = await fetch('https://reports.example.net/api/summary');
const summary = await response.json();
```

is a cross-origin `fetch` request, so the script can only read the response when the server permits it via CORS and related conditions. CORS does not grant iframe DOM access and does not replace server-side data permissions.

If an iframe is blocked, inspect the actual cause in DevTools. Distinct possibilities include:

- The child page's response has CSP `frame-ancestors` blocking the parent origin.
- The child page's response has `X-Frame-Options` blocking embedding.
- The parent page's CSP `frame-src` disallows loading the child URL.
- Sandbox restrictions, network errors, certificate errors, or browser policies.

A CORS error on a `fetch` request is **fundamentally different** from the browser refusing to embed an iframe. Adding CORS headers will not fix CSP `frame-ancestors` and will not make SOP allow DOM reading.

## 5. Exchanging data properly via `postMessage`

When the parent page needs to obtain a widget's height, receive payment completion status, or send report filters to an iframe, design a **message protocol** instead of trying to read cross-origin DOM.

`window.postMessage(message, targetOrigin)` transfers structured data between windows. It is a **communication channel permitted across origin boundaries**, yet the API itself does not authorize messages. Both sides must verify the partner and the data.

### Example: iframe sends content height to the parent page

Parent page at `https://portal.example.com`:

```html
<iframe
  id="report-frame"
  src="https://reports.example.net/widget"
  title="Partner report">
</iframe>
<script>
  const frame = document.querySelector('#report-frame');
  const PARTNER_ORIGIN = 'https://reports.example.net';
  const requestId = crypto.randomUUID();

  window.addEventListener('message', (event) => {
    // Verify the exact sending window and origin of the message.
    if (event.source !== frame.contentWindow) return;
    if (event.origin !== PARTNER_ORIGIN) return;

    const data = event.data;
    if (!data || typeof data !== 'object') return;
    if (data.type !== 'REPORT_HEIGHT') return;
    if (data.requestId !== requestId) return;

    // Bound dimensions to prevent a widget from breaking layout.
    if (!Number.isInteger(data.height)) return;
    if (data.height < 200 || data.height > 1200) return;

    frame.style.height = data.height + 'px';
  });

  frame.addEventListener('load', () => {
    frame.contentWindow.postMessage(
      { type: 'GET_REPORT_HEIGHT', requestId },
      PARTNER_ORIGIN
    );
  });
</script>
```

Child page at `https://reports.example.net/widget`:

```html
<script>
  const PARENT_ORIGIN = 'https://portal.example.com';

  window.addEventListener('message', (event) => {
    if (event.source !== window.parent) return;
    if (event.origin !== PARENT_ORIGIN) return;

    const data = event.data;
    if (!data || typeof data !== 'object') return;
    if (data.type !== 'GET_REPORT_HEIGHT') return;
    if (typeof data.requestId !== 'string') return;
    if (data.requestId.length > 100) return;

    const height = Math.ceil(document.documentElement.scrollHeight);

    window.parent.postMessage(
      { type: 'REPORT_HEIGHT', requestId: data.requestId, height },
      PARENT_ORIGIN
    );
  });
</script>
```

This example illustrates a **low-sensitivity** message to adjust UI layout. When integrating payments, authentication, or authorization, do not trust a "payment succeeded" message to update order status on its own: the application's server must verify the result through a trusted channel with the payment system.

### Rules for validating a message

| Component | Why verify it? | Common mistake |
| --- | --- | --- |
| `targetOrigin` on sender side | Delivers the message only to a document with the matching target origin | Using `'*'` for messages carrying sensitive data. |
| `event.origin` on receiver side | Identifies the sending document's origin at send time | Checking only `endsWith('example.com')`, easily accepting spoofed hostnames. |
| `event.source` | Matches the actual window that sent the message | Accepting data from an unexpected same-origin iframe/window. |
| `event.data` | Validates data types, values, sizes, and allowed actions | Passing received data directly into `innerHTML` or executing it as commands. |
| `type`, request ID, or nonce | Binds responses to pending tasks and limits flow confusion | Treating any `SUCCESS` message as final confirmation. |

Do not check only with `event.origin.includes('example.com')`: strings such as `https://example.com.attacker.net` can pass weak checks. For applications with known partners, use **exact origin** comparison or a controlled allowlist.

`event.origin` reflects the origin at the time the message was sent; the window could have navigated before the message was processed. Therefore, also verify `source`, request correlation, and permission to perform the action. Do not cache a `WindowProxy` and assume the document inside will always remain on the same origin.

Messages must be treated as **untrusted data**. For values used to build UI, continue using `textContent` and validate URLs and data contextually; consider CSP and Trusted Types to reduce XSS risk when received data is mishandled.

## 6. `iframe sandbox`: narrowing privileges of embedded content

`sandbox` is an HTML attribute used to restrict the capabilities of a document inside an iframe. When `sandbox` is declared without exception tokens, the browser enforces multiple restrictions: blocking script execution, form submission, top-level navigation, opening popups, and giving the embedded document an **opaque origin**.

Example allowing scripts to run while still preventing the iframe from receiving normal same-origin privileges:

```html
<iframe
  src="https://widgets.example.net/preview"
  sandbox="allow-scripts"
  title="Widget preview">
</iframe>
```

Common tokens:

| Token in `sandbox` | Which restriction does it relax? | Point to note |
| --- | --- | --- |
| `allow-scripts` | Allows scripts inside the iframe to execute | Scripts remain subject to origin boundaries and remaining sandbox restrictions. |
| `allow-same-origin` | Avoids forcing the document into an opaque origin, applying its normal origin | For truly same-origin content with `allow-scripts`, this combination can defeat isolation. |
| `allow-forms` | Allows form submission | Does not authenticate actions or protect against CSRF. |
| `allow-popups` | Allows opening popups under permitted conditions | Popups may inherit sandbox restrictions unless configured separately. |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation upon appropriate user activation | Does not mean the iframe can freely navigate the parent page at any time. |

**Case requiring special attention:** an iframe with `sandbox="allow-scripts allow-same-origin"` loading a document **same-origin with the parent page** can allow scripts inside the iframe to remove the `sandbox` attribute on the parent's element and reload, undermining the sandbox goal. Untrusted content should be moved to a separate origin and granted minimal sandbox tokens.

### Opaque origins and `"null"` messages

A sandboxed iframe **without `allow-same-origin`** usually carries an opaque origin, even if `src` points to the same hostname as the parent page. In that case, `event.origin` of a message from the frame may be the string `"null"`. `data:` documents can also have opaque origins.

Do not trust a partner solely because `event.origin === 'null'`: many unrelated contexts can also emit messages with that origin. With opaque origins, sending messages into the frame sometimes forces `targetOrigin='*'`; if you must use it, exchange only non-sensitive data, check `event.source`, strictly validate schemas, and use appropriate additional verification mechanisms. For sensitive data, prefer an integration design with **stable and explicit origins**.

## 7. Two directions of embedding policy: `frame-src` and `frame-ancestors`

CSP provides two easily confused directives:

1. **`frame-src`** in the **parent page's** response: which sources may the parent page load iframes from?
2. **`frame-ancestors`** in the **child page's** response: which parent/ancestor pages are allowed to embed the child page?

For a portal application that only needs to embed a reporting widget:

```http
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self'; frame-src https://reports.example.net
```

For a reporting widget page that only allows the portal to embed it:

```http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors https://portal.example.com
```

The two examples above describe **headers on two different responses**, not a single shared header. With multiple levels of nested iframes, `frame-ancestors` must be satisfied for the **entire ancestor chain**, not just the immediate parent page. The `frame-ancestors` directive must be delivered via an HTTP response header; placing it inside `<meta http-equiv="Content-Security-Policy">` does not provide equivalent protection.

If a page containing sensitive functions **has no need to be embedded**, a typical configuration is:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`X-Frame-Options` mainly has `DENY` and `SAMEORIGIN`. It is useful for older browsers, while configuring specific partner lists should rely on `frame-ancestors`. If a widget **needs to be embedded cross-origin**, do not simultaneously set `X-Frame-Options: DENY` or `SAMEORIGIN` on the widget response, as it can block the intended integration scenario itself.

Distinguishing related mechanisms:

| Mechanism | Primary effect | Does not replace |
| --- | --- | --- |
| SOP | Restricts DOM/resource reading across origins | Anti-embedding CSP, API authentication, CSRF protection. |
| `frame-src` | Restricts where the current page may load iframes from | `frame-ancestors` on the embedded page. |
| `frame-ancestors` | Controls who may embed the current document | Business authorization checks and sandboxing. |
| `X-Frame-Options` | Legacy embedding control | `frame-ancestors` when an allowlist of origins is needed. |
| `sandbox` | Restricts capabilities of the iframe document | Verifying sender and payload in `postMessage`. |
| `Permissions-Policy` / `allow` | Restricts use of certain browser features inside the iframe | User permissions or application data security. |

COOP, COEP, and CORP serve other window and resource isolation goals. They can affect integration compatibility, yet **do not replace** `frame-ancestors` controls or message validation. Evaluate and test on target browsers before enabling complex isolation configurations.

## 8. Cookies, login sessions, and storage inside a cross-origin frame

An iframe has its own origin, so JavaScript running inside it is bound by the corresponding DOM and storage scope. The parent cannot automatically read `localStorage`, IndexedDB, or `document.cookie` of a cross-origin iframe simply by embedding it.

Whether cookies are **sent with the HTTP request loading the iframe** is a separate matter:

- For a cross-origin yet **same-site** iframe, `SameSite` does not behave the same as cross-site. However, `Domain`, host-only scope, `Path`, `Secure`, and browser policies still determine whether a given cookie is sent.
- For a **cross-site** iframe, `SameSite=Lax` or `Strict` cookies are generally not sent on standard iframe navigations. `SameSite=None; Secure` allows cookies to be used in cross-site contexts according to cookie attributes, though browsers may still block or partition third-party cookies.
- Cookies are not isolated by **port**; two origins on different ports of the same hostname can share cookie scope if other conditions are met.
- Privacy protections, storage partitioning, and storage-access permission APIs can change behavior depending on browser and context.

**Example:** a reporting portal requires login at `reports.example.net` yet is embedded inside `portal.example.com`. Users already logged in on a separate tab may still see a login screen inside the iframe because third-party cookies are restricted. This is not necessarily a CORS or SOP error; inspect the **Network** tab, **Application/Storage**, and browser cookie policies.

Do not resolve this by blindly widening cookie `Domain`, disabling `SameSite`, or adding `Access-Control-Allow-Origin: *`. Design should prefer top-level navigation login flows or provider-supported integration mechanisms, and verify across target browsers.

## 9. Related attack scenarios

### 9.1. Clickjacking: embedding succeeds, user actions are deceived

A malicious page can place a sensitive website inside an iframe, make it transparent, or overlay a fake UI on top to trick the user into clicking a real button inside. SOP may block the attacker from **reading the iframe's DOM**, yet does not necessarily prevent the user from interacting with the iframe's content.

The most important defense on sensitive pages is restricting embedding with CSP `frame-ancestors` and, when appropriate, `X-Frame-Options`. For critical actions, still enforce proper authentication, authorization, intent confirmation, and CSRF protection.

### 9.2. XSS and misattributed messages

If malicious script runs inside the iframe, it can still send `postMessage` to the parent. If the parent does not check `event.origin`, `event.source`, or treats `event.data` as HTML, this behavior can open the door to DOM XSS or unauthorized actions inside the parent application.

**Dangerous** example:

```js
window.addEventListener('message', (event) => {
  document.querySelector('#notice').innerHTML = event.data.text;
});
```

Any source sending a message containing HTML puts the parent at risk of interpreting that data as code. Verify source and structure, use `textContent` when displaying text, sanitize when HTML is truly needed, and configure CSP and Trusted Types as additional protection layers for DOM sinks.

### 9.3. CSRF: SOP does not block all cross-origin requests

An iframe or external page can still cause the browser to send certain requests to a cross-origin server. The fact that code in the iframe cannot read the response **does not guarantee the request never reached the server**. If the server uses session cookies without CSRF defenses, a state-changing request can still cause consequences whenever cookies are sent.

Protection means designing endpoints with proper HTTP methods, validating session and resource permissions, verifying CSRF tokens for data-modifying actions, considering `Origin`/Fetch Metadata, and using appropriate `SameSite` cookies. Do not treat CORS or embedding CSP as a complete anti-CSRF solution.

## 10. Hands-on: two pages on two `localhost` ports

This experiment uses an environment **controlled by the learner** and requires no real accounts. Prepare two directories, each containing an `index.html` file. Use two local static servers to serve them:

```text
parent/index.html  -> http://localhost:3000/
child/index.html   -> http://localhost:3001/
```

For example, if Python is installed, open two terminals in the folder containing `parent` and `child`:

```bash
# Terminal 1
python -m http.server 3000 --directory parent

# Terminal 2
python -m http.server 3001 --directory child
```

The two addresses are **cross-origin due to different ports** despite sharing the same hostname. This is a suitable environment to observe SOP and messaging.

### 10.1. Parent page: `parent/index.html`

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Parent at localhost:3000</title>
<h1>Parent page, origin 3000</h1>
<iframe id="child" title="Child page"></iframe>
<script>
  const child = document.querySelector('#child');

  window.addEventListener('message', (event) => {
    if (event.origin !== 'http://localhost:3001') return;
    if (event.source !== child.contentWindow) return;
    if (event.data?.type !== 'PONG') return;
    console.log('Received PONG from', event.origin);
  });

  child.addEventListener('load', () => {
    console.log('contentWindow:', Boolean(child.contentWindow));
    console.log('contentDocument:', child.contentDocument);

    try {
      console.log(child.contentWindow.document.body.textContent);
    } catch (error) {
      console.log('DOM read blocked:', error.name);
    }

    child.contentWindow.postMessage(
      { type: 'PING' },
      'http://localhost:3001'
    );
  });

  // Only navigate after registering listeners.
  child.src = 'http://localhost:3001/';
</script>
</html>
```

### 10.2. Child page: `child/index.html`

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Child at localhost:3001</title>
<h1>Child page, origin 3001</h1>
<script>
  window.addEventListener('message', (event) => {
    if (event.origin !== 'http://localhost:3000') return;
    if (event.source !== window.parent) return;
    if (event.data?.type !== 'PING') return;

    window.parent.postMessage(
      { type: 'PONG' },
      'http://localhost:3000'
    );
  });
</script>
</html>
```

### 10.3. Observe and vary conditions

Open `http://localhost:3000/` and DevTools **Console**. Expected results:

1. `contentWindow` exists, because the parent page may hold a restricted reference to the child window.
2. `contentDocument` is `null` and reading `child.contentWindow.document.body` is denied (usually `SecurityError`) once the iframe loads the port 3001 page.
3. The Console logs the `PONG` message because both pages permit communication via `postMessage` and verify origins accurately.

Then try these variations:

| Variation | Expectation | Cause |
| --- | --- | --- |
| Change `child.src` to `http://localhost:3000/` | DOM can be read when loading the same-origin document, if unsandboxed | Same scheme, host, and port. |
| Keep port 3001 but set `sandbox="allow-scripts"` on the iframe | Child script can run, yet child origin becomes opaque and messages may carry `origin = "null"`; the 3001 origin check rejects the message | `sandbox` lacks `allow-same-origin`. |
| Change `targetOrigin` on parent to a non-matching origin | Does not receive `PING` | Browser does not deliver messages when target origin does not match. |
| Try `fetch('http://localhost:3001/')` from parent Console | Cannot read response if static server lacks appropriate CORS | CORS differs from iframe loading permission. |
| Try creating an iframe to a target page with `frame-ancestors 'none'` | Page is blocked from embedding | Policy resides on the child page's response. |

When testing sandboxing, observe both Console and Network; some tests alter script behavior, storage, and message origin simultaneously. If switching back to the port 3000 URL, remove sandbox before drawing conclusions about same-origin permissions.

**Evidence to record:** the two URLs with different ports; DOM access status; `PING/PONG` messages and observed origins; any CSP, sandbox, or CORS errors in Console; actual response headers in Network. This experiment demonstrates the limits and exceptions of SOP in the browser, **not** proof that an entire application is secure.

## 11. Checklist for evaluating an iframe integration before release

Suppose the product wants to embed a chart from a partner. Walk through the following questions in order:

| Question | Required output |
| --- | --- |
| Who is the parent and who is the child? | URL, scheme, hostname, port, origin, site, and owner of each document. |
| Does the partner allow embedding? | Inspect `frame-ancestors`/`X-Frame-Options` on the target response. |
| Is the parent allowed to embed that source? | Inspect CSP `frame-src` on the parent. |
| Which privileges does the iframe need? | Minimal list of `sandbox` tokens, required `allow` permissions, and justification. |
| What do the two sides exchange? | `postMessage` contract: origin, source, type, schema, sensitive data, request lifecycle. |
| Do cookies and login work reliably? | Test same-site/cross-site, third-party cookies, login flows, and target browsers. |
| What if the iframe or parent suffers XSS? | Safe DOM sinks, CSP, appropriate Trusted Types, message validation, and server-side permissions. |
| Are there sensitive operations? | Authentication, authorization, CSRF protection, and server-side result verification. |
| How do we detect when a policy blocks embedding? | Test scenarios, Network/Console evidence, helpful user error messages. |

Do not place an iframe containing sensitive functionality inside a low-trust page without a clear product need. Even with a properly configured origin boundary on the iframe, the parent page still controls the iframe's layout, positioning, and overlays; clickjacking protection must be decided by the embedded document itself.

## 12. Self-check questions

1. Parent page `https://app.example.com` embeds `https://api.example.com/widget`. Are the two documents same-site? Are they same-origin? Can the parent read `contentDocument`?
2. Why can an iframe display normally even when a `fetch` to the same URL from the parent page fails with a CORS error?
3. On which document's response are `frame-src` and `frame-ancestors` configured? What happens if either policy disallows embedding?
4. If two cross-origin documents need to exchange iframe height information, why must both `event.origin`, `event.source`, and `event.data` be checked?
5. What happens to an iframe's origin when `sandbox="allow-scripts"` is added without `allow-same-origin`?
6. Why is combining `allow-scripts` and `allow-same-origin` dangerous when embedding untrusted content on the same origin?
7. How can SOP block reading an iframe's DOM yet still remain insufficient to stop clickjacking or CSRF?
8. If a widget page requires login cookies and is embedded cross-site, what causes besides CORS could make users lose their logged-in state?

**Completion criteria:** learners can analyze a specific iframe using each document's origin, accurately explain DOM and HTTP boundaries, design messaging with source verification, apply appropriate sandboxing/CSP, and produce browser evidence for permitted or blocked behaviors.
