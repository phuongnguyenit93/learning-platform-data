# Top-Level Navigation: Top-Level Page Navigation and Browser Security Boundaries

> **Chapter:** Navigation  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — learn the boundaries between the browser, origin, cookies, and web applications; practice distinguishing Same-Origin Policy (SOP), CORS, document isolation, and defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers.

When a user clicks a link to open a payment page, types a URL into the address bar, signs in through an identity provider, or submits a form that navigates the entire tab to a results page, the browser performs **top-level navigation**. This operation can transition the currently displayed document to a completely different origin.

For web security, it is critical to understand that **the browser allowing navigation to another page does not mean the old page's scripts can read the new page's content**. Rules governing DOM access, cookies, CSRF, CORS, iframe sandboxing, popups, and window isolation are enforced at different stages.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish top-level navigation from iframe navigation, `fetch`/XHR requests, and URL changes in an SPA.
2. Describe the lifecycle of a navigation request, including redirects, cookie selection, contextual headers, and creating/restoring the target document.
3. Explain why cross-origin navigation generally succeeds without CORS, while scripts on the old origin remain constrained by SOP.
4. Predict the behavior differences of `SameSite=Lax` and `SameSite=Strict` cookies across GET navigation, POST form submissions, iframes, and `fetch`.
5. Design navigation flows resilient against CSRF, open redirects, reverse tabnabbing, clickjacking, and unintended navigation from iframes.
6. Use DevTools and a two-site localhost lab to verify these behaviors.

## 1. What Is Top-Level Navigation?

### 1.1 Top-Level and Nested Navigable

A **top-level navigable** is the top-level navigation region of a tab or window; inside it, there can be multiple **nested navigables** such as iframes. The term *top-level browsing context* is still commonly seen in older documentation.

~~~text
Browser tab (top-level navigable)
└── Document: https://app.example.com
    ├── iframe A: https://pay.example.net
    └── iframe B: https://help.example.com
~~~

**Top-level navigation** changes the document at the tab/window level, such as when the tab transitions from `https://app.example.com` to `https://pay.example.net`. **Iframe navigation** only changes the document inside the iframe and does not necessarily change the tab's document.

Navigation is a concept tied to **documents and session history**; not every URL change generates a new network request. The browser may restore a page from the **back/forward cache (bfcache)**, use the HTTP cache, use a service worker, or perform a *same-document navigation*.

### 1.2 Common Ways Top-Level Navigation Is Initiated

| Initiator | Example | Typical Outcome |
|---|---|---|
| User | Typing a URL into the address bar | The tab navigates to the document at the target URL |
| HTML link | `<a href="https://example.net">` | Navigates the current tab unless another target is chosen |
| Top-level document JavaScript | `location.assign(url)` | Performs navigation to the new document/address |
| JavaScript | `location.replace(url)` | Navigates and replaces the current history entry, with certain exceptions per the navigation algorithm |
| HTML form | `<form action="/checkout" method="POST">` | Submits the form; the response can become the new document |
| Server | HTTP `302`, `303`, `307`, or `308` | The browser follows `Location` if valid |
| Opening a window | `window.open(url)` or a `target="_blank"` link | Creates a new top-level navigable, subject to popup/noopener policies |
| Browser history | Back, Forward, Reload | Navigates to a history entry; may not issue a new network request |

Example of link-based navigation:

~~~html
<a href="https://accounts.example.net/login">
  Sign in with another provider
</a>
~~~

Allowing cross-origin links to work **does not require** the target server to return CORS headers for the source page. Other restrictions may still apply, such as iframe sandboxing, popup policies, forbidden schemes, or browser mechanisms blocking dangerous pages.

### 1.3 Distinguishing from `fetch`, Iframes, and SPAs

~~~mermaid
flowchart TD
    A["Page at app.example.com"] --> B{"Which operation?"}
    B --> C["Click link / location.assign"]
    B --> D["fetch / XHR"]
    B --> E["iframe.src = URL"]
    B --> F["history.pushState"]
    C --> G["Can replace the top-level document"]
    D --> H["Data returned to JavaScript<br/>does not replace the page automatically"]
    E --> I["Navigates only the iframe"]
    F --> J["Changes URL / history in<br/>the current document; does not auto-fetch"]
~~~

- **Top-level navigation:** the browser navigates the top-level region. When navigation creates a new document, that document receives its own execution environment and corresponding origin.
- **Fetch/XHR:** the current page retrieves resources via JavaScript; cross-origin responses generally must pass CORS for JavaScript to read them.
- **Iframe navigation:** loads/replaces a document inside a frame; SOP and sandbox determine interaction permissions with the parent.
- **SPA client-side routing:** `history.pushState`, `replaceState`, or hash changes can alter the URL/history without creating a new document. `pushState` may only use same-origin URLs and does not automatically fetch resources.

Example:

~~~js
// Full-page navigation: the current document can be replaced.
window.location.assign('https://accounts.example.net/login');

// Data request: does not automatically replace the displayed document.
const response = await fetch('https://api.example.net/profile');

// URL change in an SPA (same-origin URLs only).
history.pushState({ screen: 'orders' }, '', '/orders');
~~~

## 2. Lifecycle of a Top-Level Navigation

Suppose a user at `https://shop.example.com/cart` clicks a checkout button and navigates to `https://checkout.example.net/start`.

~~~mermaid
sequenceDiagram
    participant U as User
    participant O as Source Document
    participant B as Browser
    participant S as Target Server
    U->>O: Click checkout link
    O->>B: Request URL navigation
    Note over B: Check target, sandbox, relevant CSP<br/>and user activation context
    Note over B: Select credentials/cookies, referrer<br/>and Fetch Metadata
    B->>S: Navigation request GET /start
    alt Server redirects
        S-->>B: 302/303/307/308 + Location
        B->>S: Request to post-redirect URL/method
    end
    S-->>B: HTML + response headers
    Note over B: Apply navigation checks<br/>and target document policies
    B-->>U: Display target document in tab
~~~

### Step 1: Determine the Navigation Target and Initiation Permissions

The browser determines the URL, navigation type, target (`_self`, `_top`, `_blank`, etc.), initiating document context, popup permissions, sandbox state, and level of **user activation**.

- A normal top-level page can navigate itself to another URL.
- A cross-origin iframe is not unconditionally allowed to force its parent tab to navigate in all cases. The browser enforces top-level navigation restrictions and, if the iframe is sandboxed, the corresponding permission flags.
- `target="_blank"` or `window.open` may be restricted without user action; popups can also be blocked by the browser.
- Script-initiated navigation and click-initiated navigation may carry different user activation signals in the request.

### Step 2: Prepare the Navigation Request

For top-level document navigation, the request typically includes:

~~~http
GET /start HTTP/1.1
Host: checkout.example.net
Accept: text/html,...
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-Site: cross-site
Sec-Fetch-User: ?1
Referer: https://shop.example.com/
~~~

This is an **illustrative example**, not a mandatory set of headers. The browser, privacy settings, navigation type, and redirects determine the actual headers sent. `Sec-Fetch-User: ?1` typically appears when navigation has user activation and may be absent when it does not. `Sec-Fetch-Site` can be `same-origin`, `same-site`, `cross-site`, or `none` depending on context.

**Fetch Metadata** helps the server understand where a request originated and its intended purpose, but it is not proof of user identity: non-browser HTTP clients can forge headers. The server must still perform proper authentication and authorization.

The **Origin** header may appear on POST forms and certain navigation types; **do not assume every GET navigation sends `Origin`**. The `Referer` header value depends on `Referrer-Policy` and may be absent or truncated.

### Step 3: Browser Decides Which Cookies Are Sent

The browser evaluates cookies based on host/domain, path, `Secure`, `SameSite`, expiration, cookie-blocking policies, and request context. **Top-level navigation** is especially important for certain SameSite cookie exceptions, analyzed in detail in Section 4.

### Step 4: Handle HTTP Redirects

The server may respond with:

~~~http
HTTP/1.1 303 See Other
Location: /checkout/result
Cache-Control: no-store
~~~

The browser typically continues navigating to the new destination. Each redirect hop can change the host, scheme, or method and require re-evaluating cookies and security scope; never assume the final request always shares the same origin as the initial request.

| Status | Key Points When Redirecting |
|---|---|
| `301 Moved Permanently`, `302 Found` | For certain POST flows, the user agent may switch the subsequent request to GET; do not rely on these codes to preserve the method |
| `303 See Other` | Common after POST: navigates to `Location` using GET (except semantics like HEAD) |
| `307 Temporary Redirect` | Preserves the method and body when redirecting per HTTP rules |
| `308 Permanent Redirect` | Preserves the method and body when redirecting per HTTP rules |

**Post/Redirect/Get (PRG)** uses POST to process state changes and returns a 303 redirect to a GET page displaying the result. PRG improves page-reload behavior and clarifies semantics, but **does not replace CSRF tokens**.

### Step 5: Target Document Is Loaded, Created, or Restored

Upon receiving the response for navigation to a new document, the browser determines the target document environment, applies response headers, and establishes the origin according to the URL, context, and sandbox policy. The target document's DOM does not automatically become readable by the source page.

Certain actions—such as changing the hash within the same document, history navigation restored from bfcache, or navigation served via a service worker—may not generate a new HTTP request. When investigating, inspect both **Network** and **Performance/Navigation Timing** in DevTools instead of assuming every URL change hits the network.

## 3. Top-Level Navigation, SOP, and CORS

### 3.1 Cross-Origin Navigation Works Without CORS

Suppose a page at `https://shop.example.com` contains:

~~~html
<a href="https://reports.example.net/dashboard">
  Open report
</a>
~~~

The user clicks the link; the browser can normally load and render `reports.example.net`. The target server **does not need** to return `Access-Control-Allow-Origin` to permit standard navigation.

By contrast, the following code:

~~~js
const response = await fetch('https://reports.example.net/dashboard');
const html = await response.text();
~~~

is a JavaScript request attempting to read a response from another origin; CORS applies under the Fetch mechanism. If the server does not allow the calling origin, the browser may still send the request but refuse to let the script read the response.

| Operation | Are CORS Headers Needed to Use the Response? | Who Can Read the Content? |
|---|---|---|
| Clicking a cross-origin link to open a page in a tab | **Usually no** | The target document is rendered and its own scripts run under its own policy |
| Cross-origin form navigating to a response | **Usually no** | The target page becomes the displayed document; SOP prevents the source page from freely reading it |
| Cross-origin `fetch` in `cors` mode | **Yes**, for script to read the response | JavaScript on the calling origin when CORS permits |
| Iframe loading cross-origin HTML | **Does not rely on standard CORS** | The iframe renders, but the parent cannot freely read its DOM due to SOP |
| Cross-origin `fetch` in `no-cors` mode | Does not grant read access to JSON/HTML | Response is typically `opaque` to JavaScript |

**CORS protects script access to responses**, not a mechanism to forbid links or navigation between websites. This is also why CORS must not be relied upon as the sole CSRF defense.

### 3.2 SOP Protects the DOM When the Document Origin Changes

If page A opens cross-origin page B in a window:

~~~js
const popup = window.open('https://accounts.example.net/login', '_blank');
~~~

once the popup displays a cross-origin document, A's scripts cannot freely read `popup.document.body`. Depending on window-opening policies, A may only retain limited capabilities such as sending messages or requesting navigation; **COOP** can sever the opener relationship more strictly.

If A navigates its own tab to B, the old document's scripts are no longer the scripts of the new document. B's scripts run with origin B and only have privileges according to B's policies.

SOP does not prevent the user from **seeing** page B, nor does it grant A permission to read B's DOM merely because A initiated the navigation.

### 3.3 How Same-Origin, Same-Site, and Cross-Site Differ

From `https://app.example.com`:

| Target | Relation to Source URL | Meaning |
|---|---|---|
| `https://app.example.com/orders` | Same-origin and same-site | Origin tuple is unchanged |
| `https://api.example.com` | Cross-origin, usually same-site | Different subdomain; same scheme + registrable domain |
| `https://app.example.com:8443` | Cross-origin, same-site | Different port; site normally ignores port |
| `http://app.example.com` | Cross-origin and cross-site under **schemeful same-site** | HTTPS and HTTP belong to different sites |
| `https://accounts.example.net` | Cross-origin, cross-site | Different registrable domain |

**SOP/CORS evaluate origin**; **cookie `SameSite` evaluates site** along with related contexts. Therefore, a navigation can be cross-origin yet still same-site.

## 4. `SameSite` Cookies in Top-Level Navigation

### 4.1 Why Is Top-Level Navigation Special for `SameSite=Lax`?

An example session cookie:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure` requires transmitting the cookie over supported secure contexts.
- `HttpOnly` prevents JavaScript from reading the cookie directly via `document.cookie`, but does not by itself stop the browser from sending valid cookies.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`, restricting cookie scope.
- `SameSite=Lax` still allows sending the cookie in many **top-level cross-site navigations using a safe method**, typically GET; this differs from cross-site POST forms.
- `SameSite=Strict` generally does not send cookies on cross-site navigations, including GET.
- `SameSite=None; Secure` permits cookies in many cross-site contexts when browser/third-party cookie policies allow.

Top-level navigation receives this Lax exception; **cross-site iframes and `fetch` do not automatically receive this exception merely because they can also issue GET requests**.

### 4.2 Predicting Cookie Behavior by Scenario

Suppose a user already has a `session` cookie for `https://bank.example`, created beforehand, with no additional browser restrictions:

| Request to bank.example | `SameSite=Strict` | `SameSite=Lax` | `SameSite=None; Secure` |
|---|---|---|---|
| User on another site clicks a link opening bank.example via top-level GET | Usually not sent | **Usually sent** | May be sent |
| Another page submits a top-level POST form to bank.example | Not sent | **Not sent** under explicit Lax rules | May be sent |
| Another page embeds an iframe GET from bank.example | Not sent | Not sent | May be sent, depending on third-party cookie policy |
| Script from another site issues `fetch` GET to bank.example | Not sent | Not sent | Only sent if `credentials` and cookie policy allow |
| A same-site page sends a request to bank.example | May be sent | May be sent | May be sent, if Domain/Path/Secure and other conditions match |

Cells saying “may be sent” **do not guarantee the cookie will be transmitted**. You must consider `Domain`/host-only, `Path`, login state, tracking protection policies, cookie partitioning, HTTPS, credentials permissions, and edge cases.

**Note:** Some browsers previously had compatibility heuristics for cookies **without a declared `SameSite`** during a short window after creation. Do not depend on that default behavior. For CSRF defense, set `SameSite` **explicitly** and test on target browsers.

### 4.3 Top-Level GET Is Risky If GET Changes State

Suppose an application uses GET to perform an action:

~~~http
GET /transfer?to=attacker&amount=1000 HTTP/1.1
Host: bank.example
Cookie: session=...
~~~

If this URL is opened via top-level cross-site navigation, a `SameSite=Lax` cookie may still be included. The action can then be triggered even though the attacker cannot read the response.

**Design rule:** GET/HEAD and safe methods must not cause application-meaningful business state changes. Use POST/PATCH/DELETE for data-mutating operations, require a **CSRF token or equivalent protection** for cookie-based authentication, check `Origin`/`Referer` with an appropriate fallback policy, and consider `Sec-Fetch-Site` as a defense-in-depth layer.

CORS cannot save a state-changing GET endpoint: the browser can send the navigation request without granting read access to JavaScript on the source page.

### 4.4 Distinguishing Navigation from Form Submission

~~~html
<!-- User navigates using GET -->
<a href="https://bank.example/account">View account</a>

<!-- A POST form can trigger a cross-site navigation without CORS -->
<form method="POST" action="https://bank.example/transfer">
  <input name="amount" value="1000">
  <button>Send</button>
</form>
~~~

The fact that a POST form does not attach a Lax cookie in a cross-site context **is not sufficient to guarantee safety for every application**. There may be other `SameSite=None` cookies, same-site flows via poorly controlled subdomains, endpoints that do not require cookies, or logic bugs. CSRF protection must still be enforced on the server according to the actual authentication model.

## 5. Can an Iframe Navigate the Top-Level Page?

### 5.1 `target="_top"` Is a Request, Not an Automatic Privilege

HTML can request opening a link or form at the top level:

~~~html
<a href="https://accounts.example.net/login" target="_top">
  Open login in full tab
</a>
~~~

From inside an iframe, the outcome also depends on the browsing context's navigation permissions, sandboxing, user activation rules, and the browser. **A cross-origin iframe is not allowed to arbitrarily hijack the parent tab in every context**.

Relevant iframe sandbox flags include:

| Sandbox Flag | Capability Related to Top-Level Navigation |
|---|---|
| Neither `allow-top-navigation` nor `allow-top-navigation-by-user-activation` | Top-level navigation is restricted by default under the sandbox |
| `allow-top-navigation-by-user-activation` | May allow top-level navigation when appropriate **transient user activation** is present |
| `allow-top-navigation` | Removes the corresponding sandbox restriction even without user activation; evaluate the risk carefully |
| `allow-popups` | Allows opening popups subject to other conditions; does not mean permission to navigate the parent top-level |
| `allow-popups-to-escape-sandbox` | Newly opened popups may not inherit the sandbox; must be evaluated separately if used |
| `allow-same-origin` | Relates to the iframe's effective origin, **not a flag permitting top navigation** |

For example, a partner content iframe might need to allow users to click through to an official authentication flow:

~~~html
<iframe
  title="Partner widget"
  src="https://partner.example.net/widget"
  sandbox="allow-scripts allow-forms allow-top-navigation-by-user-activation">
</iframe>
~~~

This configuration is only an example of least privilege based on need; do not blindly add `allow-top-navigation` or `allow-same-origin` for untrusted content. Iframe usage is also governed by the parent's CSP `frame-src` and the child's `frame-ancestors`.

### 5.2 Clickjacking and Top-Level Navigation Are Two Different Directions

**Clickjacking** typically involves a malicious page embedding a legitimate page inside an iframe and tricking the user into interacting with an overlaid interface.

To **prevent your page from being embedded**, the server can return:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

These headers **block framing** when enforced; they **are not meant to stop users from opening that page directly via top-level navigation**.

Distinguish:

- `frame-ancestors`: who is allowed to embed **the current page**.
- `frame-src`: which sources **the current page** may load in iframes.
- The iframe `sandbox` attribute: what capabilities the **embedded document** has.
- CSP `form-action`: restricts endpoints to which **the current page** may submit forms; can affect form-based navigation.
- CORS: permission for scripts to read cross-origin responses via APIs; not a general framing or navigation policy.

## 6. Popups, `window.opener`, Reverse Tabnabbing, and COOP

### 6.1 Risk of Reverse Tabnabbing

A page opening an external page in a new tab can establish an **opener** relationship. Although SOP stops the target page from reading a cross-origin opener's DOM, limited yet dangerous interaction capabilities may remain, such as attempting to redirect the opening page.

Example of a safe, explicit-intent link:

~~~html
<a href="https://external.example.net"
   target="_blank"
   rel="noopener noreferrer">
  View external documentation
</a>
~~~

- `noopener`: avoids granting a `window.opener` reference to the new tab in supporting contexts.
- `noreferrer`: omits referrer information and usually implies `noopener` as well.
- Modern browsers often implicitly apply `noopener` behavior for many `target="_blank"` links; declaring it explicitly communicates intent and improves compatibility.

With JavaScript:

~~~js
window.open(
  'https://external.example.net',
  '_blank',
  'noopener,noreferrer'
);
~~~

Whether the window opens or is blocked still depends on user activation, popup policies, and the browser.

### 6.2 Cross-Origin-Opener-Policy (COOP)

**COOP** is a response header that controls relationships between top-level documents during navigation or window opening, allowing browsing context groups to be isolated to reduce unintended cross-origin coupling.

For example, a sensitive page might send:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

This can prevent cross-origin pages from maintaining a direct opener relationship in the usual way. It can also impact third-party popup login or payment flows that need to communicate with their opener window.

Policies like `same-origin-allow-popups` must be evaluated against application requirements and real integration behavior; do not relax policies arbitrarily. **COOP does not replace SOP, CORS, authentication, or CSRF protections**.

### 6.3 `postMessage` for Cross-Window Communication

If the application genuinely needs to send a message to a cross-origin popup, use `postMessage` with an explicit target origin:

~~~js
const popup = window.open('https://login.example.net', '_blank');

if (popup) {
  // Example only; in practice, wait for an appropriate handshake.
  popup.postMessage(
    { type: 'request-ready', version: 1 },
    'https://login.example.net'
  );
}
~~~

On the receiving side, verify **`event.origin`, `event.source`, the structure of `event.data`, and business authorization**. In practice, account for whether the popup has finished loading, whether it has navigated elsewhere, and whether COOP severed the opener relationship. Never use `targetOrigin: "*"` for secrets; never directly execute HTML or code from messages.

## 7. Redirects, OAuth, and Navigation Risks

### 7.1 Open Redirect

An endpoint like the following is concerning if it accepts an arbitrary destination URL:

~~~http
GET /redirect?next=https://attacker.example/phishing HTTP/1.1
Host: app.example.com
~~~

If the server responds:

~~~http
HTTP/1.1 302 Found
Location: https://attacker.example/phishing
~~~

a link beginning with the application's domain can send the user to a phishing page. Open redirects can also break redirect URI assumptions or login flows if placed within a trusted boundary.

Defenses:

1. For **internal** redirects, prefer mapping destination codes or controlled internal paths.
2. If **external** redirects are needed, validate the URL with a standard parser and an exact allowlist for scheme/host/origin; handle relative URLs, `//other.example`, userinfo, encoding, and URL normalization.
3. Do not use string matching like `startsWith('https://trusted.example')`: values like `https://trusted.example.attacker.test` can bypass naive checks.
4. For OAuth/OIDC, enforce `redirect_uri` strictly per provider rules, using `state` and protections such as PKCE where applicable; do not treat starting at a trusted domain as proof that the final redirect is trustworthy.

### 7.2 HTTP-to-HTTPS Redirects

Initial navigation to HTTP can expose the request on the wire before receiving an HTTPS redirect. **HSTS** instructs browsers that already know the policy to upgrade matching HTTP requests to HTTPS beforehand; the preload list can assist even on the first visit in browsers containing that data.

Example HTTPS response:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
~~~

`includeSubDomains` should only be used when every subdomain in scope can properly serve HTTPS. HSTS does not protect if the application itself has XSS or broken authorization.

### 7.3 Sensitive Parameters in URLs

During navigation, URLs can appear in history, logs, analytics, and certain referrer forms depending on policy. **Do not place session tokens, passwords, or long-lived secrets in query parameters**.

In authentication flows, use standardized mechanisms, `state` to prevent session mix-ups/CSRF in authorization flows, PKCE where appropriate, and proper referrer policies. Perform code exchange and session creation in trusted components and avoid logging sensitive data.

## 8. What Can the Server Read from a Navigation Request?

### 8.1 Fetch Metadata

A top-level navigation may include:

~~~http
GET /checkout HTTP/1.1
Host: shop.example.com
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-Site: cross-site
Sec-Fetch-User: ?1
~~~

The server can use Fetch Metadata to help reject anomalous requests, such as an internal-only API endpoint receiving a cross-site `no-cors` request. However:

- `navigate` does not prove the user genuinely intended to perform a sensitive action.
- `Sec-Fetch-User: ?1` indicates user activation in supporting contexts, **not authentication or a CSRF token**.
- These headers may be absent in older clients or non-browser clients.
- Some cross-site navigations are legitimate, such as login callbacks, links to public pages, and payment flows.
- Blocking rules must consider the endpoint, method, purpose, and valid exceptions rather than rejecting all cross-site navigations.

### 8.2 `Origin` and `Referer` Headers

For state-changing requests, `Origin`—or `Referer` when needed—can be checked to supplement CSRF defenses. Some GET navigation requests do not carry `Origin`. `Referer` may be reduced to origin-only, hidden, or missing entirely due to privacy policies.

Server design should clearly define:

- Which endpoints accept cross-site requests and why.
- How missing headers or `"null"` origins are handled.
- How origins are matched against a canonical allowlist and target URL.
- CSRF defenses, authentication, and authorization that do not rely solely on client-sent headers.

## 9. Lab: How Navigation Differs from CORS and `SameSite`

Goal: observe **top-level GET**, **top-level POST**, and **cross-origin `fetch`** in DevTools; while also comparing `SameSite=Lax` cookies.

The experiment uses **two distinct hostnames**, not just two ports:

- Site A: `http://localhost:3000`.
- Site B: `http://127.0.0.1:4000`.

These two addresses are **cross-origin** (different hostname and port) and are treated as **cross-site** under standard site determination rules. Two ports like `localhost:3000` and `localhost:4000` would only differ in origin while usually remaining same-site, making them unsuitable for demonstrating the Lax cookie exception for cross-site top-level navigation.

### 9.1 Save `top-level-navigation-lab.mjs`

Only Node.js is required, with no external packages. Run in a test environment you control.

~~~js
import { createServer } from 'node:http';

const a = 'http://localhost:3000';
const b = 'http://127.0.0.1:4000';

const pageA = [
  '<!doctype html><html lang="en"><meta charset="utf-8">',
  '<title>Navigation lab: site A</title>',
  '<h1>Site A: localhost:3000</h1>',
  '<p>First visit site B /setup to create the cookie.</p>',
  '<p><a href="' + b + '/setup">1. Set cookie on B</a></p>',
  '<p><a href="' + b + '/echo">2. Top-level GET to B</a></p>',
  '<form method="POST" action="' + b + '/echo">',
  '<button>3. Top-level POST to B</button></form>',
  '<button id="fetch">4. fetch GET to B</button>',
  '<pre id="output"></pre>',
  '<script>',
  'document.getElementById("fetch").onclick = async () => {',
  '  try {',
  '    const response = await fetch("' + b + '/echo",',
  '      { credentials: "omit" });',
  '    document.getElementById("output").textContent =',
  '      await response.text();',
  '  } catch (error) {',
  '    document.getElementById("output").textContent =',
  '      "Fetch blocked from reading response: " + error;',
  '  }',
  '};',
  '</script></html>'
].join('\n');

createServer((req, res) => {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8'
  });
  res.end(pageA);
}).listen(3000, () => {
  console.log('A: ' + a);
});

createServer((req, res) => {
  const path = new URL(req.url, b).pathname;

  if (path === '/setup') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Set-Cookie': 'demo_session=test; Path=/; HttpOnly; SameSite=Lax'
    });
    return res.end(
      '<meta charset="utf-8"><h1>Created SameSite=Lax cookie</h1>' +
      '<a href="' + a + '">Back to site A</a>'
    );
  }

  if (path !== '/echo') {
    res.writeHead(404);
    return res.end('Not found');
  }

  const hasCookie = /(?:^|;\s*)demo_session=/.test(
    req.headers.cookie || ''
  );

  console.log({
    method: req.method,
    path,
    cookieReceived: hasCookie,
    origin: req.headers.origin || '(absent)',
    fetchSite: req.headers['sec-fetch-site'] || '(absent)',
    fetchMode: req.headers['sec-fetch-mode'] || '(absent)'
  });

  // Intentionally DO NOT return Access-Control-Allow-Origin to observe CORS.
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8'
  });
  res.end(
    '<meta charset="utf-8"><h1>Site B</h1>' +
    '<p>Method: ' + req.method + '</p>' +
    '<p>Cookie demo_session sent: ' + hasCookie + '</p>' +
    '<p><a href="' + a + '">Back to A</a></p>'
  );
}).listen(4000, '127.0.0.1', () => {
  console.log('B: ' + b);
});
~~~

The demo sets `SameSite=Lax` **explicitly**, `HttpOnly`, and omits `Secure` to work over local HTTP. This is only a test cookie; **production session cookies must use HTTPS and the `Secure` attribute**, along with appropriate defenses.

### 9.2 Run and Observe

1. In the directory containing the file, run `node top-level-navigation-lab.mjs`.
2. Open `http://127.0.0.1:4000/setup`; site B sets the cookie and provides a link back to A.
3. Click the link back to `http://localhost:3000`. Open DevTools, select **Network**, and enable **Preserve log**.
4. Click **Top-level GET to B**, inspect the `/echo` request and cookies; use the link to return to A.
5. Click **Top-level POST to B**, inspect the POST request and cookies; use the link to return to A.
6. Click the **fetch GET to B** button, observe Console, Network, and the CORS message. If other browser-generated requests appear, filter by `/echo` and method.

**Expected results in browsers supporting standard policies:**

| Action from A | Request to B | `demo_session` Cookie | Can Site A Read the Response via JS? |
|---|---|---|---|
| Click top-level GET link | GET `/echo`, navigation mode | Usually **yes** due to Lax exception for top-level cross-site GET | Not via cross-origin DOM reading; the tab navigated to B |
| Submit top-level POST form | POST `/echo`, navigation mode | Usually **does not** send Lax cookie | No; the browser displays the response as B's document |
| `fetch` GET with `credentials: "omit"` | GET `/echo`, `cors` mode | No, because `omit` was chosen | **No**; B does not return CORS headers |

In the Node.js terminal, inspect `origin`, `fetchSite`, and `fetchMode` for each request. A normal GET navigation may **lack an Origin header**; a POST form typically includes one. The cross-origin `fetch` may have reached the server and received HTTP 200, yet the script still errors because **it is not allowed to read the response under CORS**.

To reduce cache-induced variations, you can enable **Disable cache** in DevTools during testing; some differences still depend on browser version and privacy settings.

### 9.3 Variants to Reason About

- Change the test cookie to `SameSite=Strict`. Predict cookie behavior for top-level GET from A to B.
- Change the two addresses to `localhost:3000` and `localhost:4000`. Predict why being same-site affects `SameSite` outcomes even though CORS still sees them as cross-origin due to different ports.
- If you add `Access-Control-Allow-Origin: http://localhost:3000` to B's response, what changes for `fetch` with `credentials: "omit"`? Does that change link/form navigation?
- Try adding a POST form with a hidden field to site A. Explain why CORS is not a CSRF defense for forms.
- Try opening B in a new tab with `target="_blank" rel="noopener"` and check `window.opener` on site B.
- When testing `Content-Security-Policy: frame-ancestors 'none'` on B, is direct top-level navigation blocked? Then try embedding B inside an iframe on A to compare.

Practice only against your own demo servers and data; do not test state-changing operations on other people's systems.

## 10. Troubleshooting Real-World Scenarios

| Symptom | What to Check | Resolution |
|---|---|---|
| Cross-origin link opens, but `fetch` reports CORS | Operation type, `Access-Control-Allow-Origin`, and credentials mode | Configure CORS properly on the API if response reading is needed; keep server-side authorization |
| Top-level GET has Lax cookie, but POST does not | Source/target site, `SameSite`, method, navigation target | Design authentication/CSRF properly; do not assume both requests carry identical cookies |
| Iframe cannot navigate parent tab | `sandbox`, top navigation flags, user activation | Only add `allow-top-navigation-by-user-activation` if business logic requires it |
| Page loads directly, but iframe is blocked | `frame-ancestors`, `X-Frame-Options`, sandbox | Define an intentional framing policy; do not disable clickjacking defenses arbitrarily |
| Login popup opens, but loses link to opener | `noopener`, COOP, popup policy, cross-origin restrictions | Design proper callback/handshake mechanisms and test SSO flows |
| POST unexpectedly redirects into GET | Status `301/302/303/307/308` | Use the semantically correct redirect code; consider PRG with 303 |
| Users are sent to an external site via a URL on your domain | Open redirect, `next`/`returnUrl` parameters | Validate destination URLs using a parser and allowlist |
| Cookie not sent after cross-site navigation | SameSite, Secure, host/path, expiration, privacy settings | Verify each cookie condition; avoid blindly loosening to `SameSite=None` |
| URL changes without a document request in Network | SPA routing, same-document navigation, cache, bfcache, service worker | Identify the navigation type and inspect Performance/History |
| Sensitive endpoint invoked via cross-site link/form | State-changing GET, missing CSRF token, Origin/Fetch Metadata headers | Fix endpoint semantics, verify CSRF, and enforce server permissions |

## 11. Self-Check Questions

**Question 1.** A user at `https://news.example` clicks a link to `https://bank.example`. Bank has not enabled CORS. Can the browser display the bank page?

**Answer:** Usually yes. Top-level navigation does not require CORS to render a page. SOP still prevents scripts on the old origin from reading the bank's DOM cross-origin.

**Question 2.** A bank session cookie has `SameSite=Lax`. Why might a top-level GET from another site send the cookie while a cross-site POST form usually does not?

**Answer:** Lax cookies have an exception for certain **top-level navigations using safe methods**, such as GET. POST is not a safe method and does not receive the explicit Lax exception.

**Question 3.** Can CORS be used to completely prevent CSRF via HTML forms?

**Answer:** No. A cross-origin form can still be submitted by the browser to navigate without requiring JavaScript permission to read the response. CSRF tokens/equivalent defenses, origin checks where appropriate, SameSite cookies, and server-side authorization are required.

**Question 4.** A page sends `Content-Security-Policy: frame-ancestors 'none'`. Can a user still open the URL directly in a tab?

**Answer:** Usually yes. `frame-ancestors` blocks framing contexts, not a policy prohibiting direct top-level navigation.

**Question 5.** Can a sandboxed iframe lacking `allow-top-navigation` and `allow-top-navigation-by-user-activation` reliably change `window.top.location`?

**Answer:** No. The sandbox restricts top-level navigation. If the flow requires user-initiated navigation, consider `allow-top-navigation-by-user-activation` along with other browser conditions.

**Question 6.** After a POST, the server wants to show a result page via GET to avoid form resubmission on reload. Which redirect is appropriate?

**Answer:** The Post/Redirect/Get pattern typically uses HTTP **303 See Other** to transition to a GET for the result page. The POST must still be protected against CSRF and authorized.

**Question 7.** A browser opens a new tab that retains a `window.opener` relationship with the original page. Why does this matter when opening external sites?

**Answer:** The external page may retain limited capabilities affecting its opener window even though it cannot read cross-origin DOM. Use `noopener`/`noreferrer` appropriately; COOP can add isolation per each page's policy.

**Question 8.** A script calls `history.pushState({}, '', '/orders')`. Does the browser make a top-level network request to `/orders`?

**Answer:** Not automatically. `pushState` updates the URL and history within the current document under same-origin constraints; the application may explicitly use `fetch` to load data, which is a separate operation.

**Question 9.** Can the `Sec-Fetch-User: ?1` header replace authentication and CSRF tokens?

**Answer:** No. It provides a user-activation signal for eligible navigations, not proof of identity or operation validity. It must be combined with server-side authentication, authorization, and CSRF defenses.

**Question 10.** Page A and API B are on different ports of the same HTTPS hostname. Can they be cross-origin yet same-site?

**Answer:** Yes. Port is part of the origin tuple but typically does not determine site; therefore CORS and SameSite can yield different results.

## 12. Secure Navigation Design Checklist

Before deploying navigation flows in a web application, verify:

1. **Navigation source and target:** Is the target URL user-controlled? Is there risk of open redirect or sending users to a phishing site?
2. **Request type:** Is it a link/form navigation, fetch/XHR, iframe, or SPA route? CORS/SOP outcomes and document replacement differ significantly.
3. **Cookies and sessions:** Compare both origin and site; evaluate method, SameSite, Secure, HttpOnly, third-party cookies, and partitioning if applicable.
4. **State-changing operations:** Never perform them via GET; enforce CSRF checks, Origin/Referer where appropriate, Fetch Metadata, authentication, and authorization.
5. **Iframes:** Restrict sandboxing; grant top navigation only when needed, and use `frame-ancestors`/`X-Frame-Options` to protect pages from unauthorized framing.
6. **Popups/opener:** Use `noopener` for external links; review COOP and secure communication if login popups are required.
7. **Redirects and sensitive data:** Check `Location`, status codes, URL parameters, HSTS/HTTPS, and Referrer-Policy.
8. **Testing:** Use Network + Preserve log, Console, and Cookie/Headers/Initiator fields in DevTools to verify whether a request was sent, which cookies were attached, whether the response was readable, and which document was ultimately rendered.

**Key takeaway:** Top-level navigation replaces the document at the tab/window level. The browser can navigate cross-origin without CORS, while JavaScript remains subject to SOP when trying to read data across origins. To protect applications, evaluate **navigation permissions**, **cookies/CSRF**, **response read permissions**, **framing permissions**, and **opener relationships** separately.

## References

- [WHATWG HTML — Navigation](https://html.spec.whatwg.org/multipage/browsing-the-web.html)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — Set-Cookie: SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — iframe sandbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [MDN — Fetch Metadata request headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header)
