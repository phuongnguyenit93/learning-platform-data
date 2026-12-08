# Cross-Origin Navigation: Navigating Across Origins and Security Boundaries

A user might click a link from a storefront to a payment gateway, transition from an application to an identity provider, or open a partner's documentation page in a new tab. All of these actions can be **cross-origin navigation**. Browsers generally allow such navigation because it is fundamental to how the Web works, yet they must still protect each origin's data and access boundaries.

It is essential to separate three questions: **Can the browser move to a cross-origin page? Afterward, can JavaScript from the old page read the new page? Can the navigation request trigger side effects on the server?** The answers involve navigation mechanics, the Same-Origin Policy (SOP), cookies, and CSRF defenses, respectively.

This lesson belongs to the **Navigation** chapter of the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module. Its scope focuses on browser–origin–cookie–application boundaries, the roles of SOP/CORS and isolation policies, and relates these to defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying observed behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what cross-origin navigation is and determine origin using the scheme–hostname–port tuple.
2. Distinguish top-level navigation, iframe navigation, and opening a new window or tab.
3. State the limits of SOP, CORS, and CSP during navigation.
4. Analyze the effects of redirects, `SameSite` cookies, CSRF, and Fetch Metadata headers.
5. Defend against open redirects, reverse tabnabbing, data leaks via URL/`Referer`, and external login integration risks.
6. Design browser experiments demonstrating allowed and blocked behaviors.

## 2. Origin and Navigation: Two Distinct Concepts

For standard HTTP(S) URLs, an **origin** is defined by:

```text
origin = (scheme, hostname, effective port)

https://app.example.com:8443/orders
  └─┬──┘ └──────┬───────┘ └┬─┘
  scheme      hostname      port
```

Two URLs are **same origin** when all three components match. Changing the path, query, or fragment does not change the origin. HTTPS defaults to port 443 and HTTP defaults to port 80.

Consider the starting page `https://shop.example.com/cart`:

| Navigation Target | Relationship to Starting Page | Reason |
| --- | --- | --- |
| `https://shop.example.com/checkout` | Same origin | Only the path changes. |
| `https://shop.example.com:443/order/42` | Same origin | Port 443 is the default for HTTPS. |
| `https://pay.example.com/checkout` | Cross origin, usually same site | Different hostname, though sharing the registrable domain. |
| `http://shop.example.com/cart` | Cross origin and cross site under schemeful SameSite | Different scheme. |
| `https://shop.example.com:8443/cart` | Cross origin, usually same site | Different port. |
| `https://payment.example.net/checkout` | Cross origin, cross site | Different hostname and registrable domain. |

**Navigation** is the action of causing a *browsing context* to load/display a target document or resource. Navigation can occur in the current tab, a new window, or an iframe. Once navigation completes, the new document has its own origin (or a special origin per URL, sandbox, and document-type rules).

Different URL paths should not be treated as a security boundary: `https://shop.example.com/app-a` and `https://shop.example.com/app-b` share an origin. JavaScript executing with privileges in one same-origin document can generally interact with the other when other access conditions allow.

## 3. Forms of Cross-Origin Navigation

### 3.1. Clicking a Link

```html
<a href="https://payment.example.net/checkout">
  Continue to payment gateway
</a>
```

Such a click typically transitions the **current tab** to a cross-origin document. The old page is no longer the active document in that tab, even if the browser keeps it in history or the back-forward cache. This does not grant the target's scripts arbitrary access to the old origin's DOM or storage.

### 3.2. Calling Navigation APIs from JavaScript

```js
// Replaces the current entry with a cross-origin document.
window.location.assign('https://payment.example.net/checkout');

// Use when redirecting without keeping the intermediate URL
// as a separate navigation history entry.
// window.location.replace('https://payment.example.net/checkout');
```

`location.assign()` typically adds a new history entry, whereas `location.replace()` replaces the current entry. Both can navigate cross-origin depending on policy and context. **History differences are not an authentication or security control.**

Never assemble a destination URL directly from user input if it could become `javascript:`, a phishing URL, or an unapproved address. For redirect flows involving arbitrary input, validate the URL where the navigation decision is made.

### 3.3. Submitting an HTML Form

```html
<form action="https://service.example.net/receive" method="post">
  <input name="reference" value="demo-42">
  <button type="submit">Submit</button>
</form>
```

A form can navigate to another origin. The browser **does not require CORS** for this form submission and HTML document load. This is also the source of a class of CSRF attacks: if the target endpoint modifies data based on ambient cookies without verifying user intent, requests from external pages can have real consequences.

### 3.4. Opening a New Window or Tab

```html
<a
  href="https://docs.example.net/guide"
  target="_blank"
  rel="noopener noreferrer">
  Open external documentation
</a>
```

`target="_blank"` requests opening a new browsing context. `rel="noopener"` severs the `window.opener` reference for the target page, reducing its ability to navigate the original tab. `noreferrer` also suppresses sending `Referer`. Many modern browsers apply a form of `noopener` by default to `target="_blank"` links, but declaring it explicitly expresses security intent and aids compatibility.

With `window.open()`, you can specify the `noopener` feature:

```js
window.open(
  'https://docs.example.net/guide',
  '_blank',
  'noopener,noreferrer'
);
```

Opening popups is also subject to user-activation rules and browser popup blockers. When a login flow genuinely needs the child window to communicate back to the opener, design an explicit messaging mechanism and consider isolation policies instead of inadvertently relying on `window.opener`.

### 3.5. Navigation Inside an Iframe

```html
<iframe
  src="https://reports.example.net/widget"
  title="Partner report">
</iframe>
```

This is **navigation of a nested browsing context**. Successfully loading an iframe does not mean the parent page can read the child page's DOM. SOP still prevents most direct DOM access into a cross-origin iframe.

When an iframe attempts to navigate the **top-level page**, the browser applies specific constraints: user activation, context relationships, iframe sandboxing, and navigation policies. Never design a widget assuming a third-party iframe can always change `window.top.location` automatically.

## 4. SOP Protects Reading, Not All Navigation

SOP restricts JavaScript of one origin from accessing data or the environment of another origin. However, the Web must allow users to move from one website to another; therefore **navigation is generally permitted** even when **cross-origin DOM reading is blocked**.

```mermaid
flowchart LR
    A["Tab: shop.example.com"] -->|"Click link / redirect"| B["Tab: payment.example.net"]
    A -->|"Open new window"| C["Popup: docs.example.net"]
    A -->|"Load iframe"| D["Frame: reports.example.net"]
    A -.->|"Read frame DOM: blocked by SOP"| D
    D -->|"postMessage + origin verification"| A
    E["Target server"] -->|"Redirects, cookies, response policies"| B
```

| Operation | Typical Behavior |
| --- | --- |
| Clicking a link to another website | Navigation permitted, subject to applicable restrictions/policies. |
| Submitting a form to another website | Can send the request and navigate, even without CORS. |
| `fetch()` reading JSON from another origin | Requires CORS or an appropriate sharing mechanism for JavaScript to read the response. |
| Parent reading cross-origin `iframe.contentWindow.document` | Restricted by SOP; typically throws `SecurityError`. |
| Parent sending `postMessage()` to a cross-origin frame | Permitted; requires an exact `targetOrigin` and source validation on the receiver. |
| Cross-origin script reading the previous page's `localStorage` | Direct reading is disallowed due to origin-scoped storage and browser rules. |

A few window properties allow very limited cross-origin access to support navigation or messaging. **Holding a `window` reference does not grant permission to read the entire document.**

### CORS Is Not an On/Off Switch for Navigation

Suppose a page at `https://app.example.com` calls:

```js
await fetch('https://api.example.net/private');
```

This is a `fetch`-style HTTP access. When a script needs to read the response, the browser requires the target server to grant permission via CORS. By contrast:

```html
<a href="https://api.example.net/private">Open target page</a>
```

is navigation; the server may return an error page, login prompt, or resource, and loading that document does not automatically require `Access-Control-Allow-Origin`. CORS policies do not replace authentication, authorization, and CSRF defenses.

Being allowed to navigate to origin B does not mean origin A can read B's resources via JavaScript. Nor does it mean scripts on B can read page A.

## 5. HTTP Redirects: Every Step Has Security Implications

A server can respond with a 3xx status code and a `Location` header to direct the browser to another URL:

```http
HTTP/1.1 303 See Other
Location: https://payment.example.net/result?reference=demo-42
```

The redirect target can be same-origin or cross-origin. When a redirect chain crosses origins, cookie transmission, `Referer` handling, origin headers, and applied policies must be evaluated across the **entire flow**, not just the URL the user initially clicked.

| Redirect Code | Notable Behavior | Design Implication |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent redirect; browsers may cache it; many user agents switch POST to GET due to historical behavior | Do not default to it for temporary business steps. |
| `302 Found` | Temporary redirect; for POST, some clients switch to GET | Do not rely on preserving the POST method if using 302. |
| `303 See Other` | After a POST, clients typically fetch `Location` via GET | Appropriate for the Post/Redirect/Get pattern to display a result page. |
| `307 Temporary Redirect` | Preserves method and request body | Be careful when redirecting POST: the body can be sent to the new target. |
| `308 Permanent Redirect` | Preserves method and request body, with permanent semantics | Ensure the target URL is controlled and compatible with caching policies. |

A **POST containing sensitive data** must not be forwarded via `307`/`308` to an unintended cross-origin URL: method and body are preserved per redirect rules, risking transmission of data to an untrusted server. Browsers may impose additional restrictions in specific contexts, but applications must avoid generating such redirects in the first place.

After processing a form, if you simply need to open a confirmation page, `303 See Other` to an application-controlled URL is clearer in intent. For user-selectable redirects, allow only destinations validated against business rules.

### Open Redirect Risk

Dangerous URL pattern:

```text
https://shop.example.com/redirect?next=https://attacker.example.net/fake-login
```

If the server takes `next` and places it directly into `Location`, an attacker can craft a link beginning on a trusted domain that sends victims to a spoofed page. Open redirects can also disrupt authentication flows and outbound URL checks.

Preferred defenses:

1. Use **internal paths** or server-defined destination identifiers instead of arbitrary URLs.
2. If external URLs are truly necessary, parse with a standard URL parser, allow only `https:`, and perform an **exact origin match** against an allowlist.
3. Additionally verify the pathname/business flow if an origin hosts multiple services of differing trust levels.
4. Reject schemes such as `javascript:` or `data:`, deceptive hostnames, or URLs containing embedded credentials.
5. Validate on the **server performing the redirect**; frontend validation alone is insufficient.

Example of frontend navigation validation to reduce errors when constructing links:

```js
const ALLOWED_ORIGINS = new Set([
  'https://payment.example.net',
  'https://docs.example.net'
]);

function parseExternalDestination(rawUrl) {
  const target = new URL(rawUrl); // Accepts only valid absolute URLs.
  if (target.protocol !== 'https:') throw new Error('HTTPS required');
  if (!ALLOWED_ORIGINS.has(target.origin)) {
    throw new Error('Target origin not allowed');
  }
  if (target.username || target.password) {
    throw new Error('Credentials in URL are not allowed');
  }
  return target;
}

const destination = parseExternalDestination(
  'https://payment.example.net/checkout'
);
window.location.assign(destination.href);
```

This is UI-side validation, **not the final control**. On `/redirect?next=...`, the server must still validate inputs independently before emitting `Location`. If the application only needs specific payment flows, use target URLs returned by the server from an authenticated transaction rather than accepting arbitrary payment URLs from the browser.

## 6. Cookies, `SameSite`, and CSRF During Navigation

**Origin** consists of scheme, hostname, and port; **site** in modern `SameSite` cookie contexts is generally based on scheme and *registrable domain*. Two subdomains can be cross-origin yet same-site, whereas `http` and `https` are different sites under *schemeful SameSite*.

Suppose a user is signed in at `https://bank.example`, and is led from `https://attacker.example.net` to `https://bank.example/transfer`.

| Mechanism | Meaning During Navigation |
| --- | --- |
| `HttpOnly` | Prevents JavaScript from directly reading session cookies; does not prevent automatically sending cookies on eligible requests. |
| `Secure` | Sends cookies only over secure connections per browser rules. |
| `SameSite=Strict` | Cookies are not sent in normal cross-site requests; can break return flows after external login or partner handoffs. |
| `SameSite=Lax` | Usually sends cookies on **top-level navigation with safe methods like GET** from another site, while restricting many other cross-site requests. |
| `SameSite=None; Secure` | Allows cookies in cross-site contexts if browser cookie policies accept them; does not guarantee third-party cookies always work. |
| CSRF tokens and authorization checks | Verify that state-changing actions reflect legitimate user intent and proper permissions. |

**Important consequence:** with a `SameSite=Lax` cookie, a cross-site link leading to a top-level **GET** can still carry the session cookie. If `GET /delete-account` deletes an account, a user could be attacked via a simple link. **GET/HEAD must not cause business side effects**; data-mutating operations must use appropriate methods and check CSRF tokens, sessions, and permissions.

`SameSite` is also insufficient against CSRF from a **cross-origin yet same-site** source. For example, `app.example.com` and `untrusted.example.com` can share a site even though SOP treats them as distinct origins. An untrusted subdomain poses a risk if the application relies solely on same-site checks.

### Checking `Origin` and Fetch Metadata

Browser-set headers can help the server assess request context:

```http
GET /account HTTP/1.1
Host: bank.example
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-User: ?1
```

In supporting browsers, `Sec-Fetch-Site` describes the site relationship between the initiator and target (`same-origin`, `same-site`, `cross-site`, or `none`); `Sec-Fetch-Mode: navigate` indicates a navigation request. `Sec-Fetch-User: ?1` may appear when navigation is tied to user activation. **Not every request contains the full set of headers**, and `Sec-Fetch-Site: same-site` does not prove business-level user authorization.

Servers can use Fetch Metadata to reject unwanted cross-site requests, but must define policies for missing headers and legitimate integration flows. `Origin` is useful on many state-changing requests; `Referer` can be an auxiliary signal, though not fully dependable since privacy policies may omit it.

## 7. Opening New Tabs, `window.opener`, and Reverse Tabnabbing

When a page opens an external page in a new tab, the target page may attempt to change the original tab's URL via limited navigation capabilities if an opener relationship remains. This is the basis of **reverse tabnabbing**:

1. A user opens an external document from a trusted login page.
2. The external page holds a reference to its opener tab and navigates the original tab to a fake login page.
3. The user switches back to the old tab and enters credentials into the spoofed page.

SOP limits **reading** the original tab's DOM, but is not enough to block all related window **navigations**.

Prefer using:

```html
<a href="https://partner.example.net/info"
   target="_blank"
   rel="noopener noreferrer">
  View partner information
</a>
```

If sending `Referer` is needed for measurement, `rel="noopener"` can be used alone. Severing the opener link with `noopener` or an appropriate COOP policy also reduces unwanted cross-window interactions.

### COOP and Popup Flows

`Cross-Origin-Opener-Policy` (COOP) controls how documents are grouped into *browsing context groups* with other windows. Certain configurations isolate a document from cross-origin windows and break the opener connection. This aids isolation goals, yet can **break popup login flows** that rely on `window.opener.postMessage()` or checking `popup.closed`.

Therefore, choose COOP policies based on your actual architecture, test login/payment popup flows, and return results via the server when appropriate. Do not enable an isolation header site-wide merely because its name includes the word “security”.

## 8. CSP and Navigation-Control Policies

CSP and related headers control **resource-loading targets** or **framing relationships**, but each directive behaves differently:

| Policy | What Does It Control? | Common Misconception |
| --- | --- | --- |
| CSP `form-action` | Permitted form submission targets from the document. | Assuming it validates forms or prevents CSRF at the endpoint. |
| CSP `frame-src` | Iframe sources the current page is allowed to load. | Confusing it with the list of pages allowed to embed *your page*. |
| CSP `frame-ancestors` | Ancestor origins permitted to embed the current document. | Confusing it with `frame-src` or top-level navigation limits. |
| `X-Frame-Options` | Legacy mechanism blocking/restricting frame embedding. | Thinking it stops users from clicking a link to open the page top-level. |
| `iframe sandbox` | Restricts iframe scripts, forms, popups, and top navigation via tokens. | Thinking a same-origin iframe always keeps full privileges despite being sandboxed. |
| CSP `navigate-to` | Designed to restrict navigation destinations. | Treating it as universally available across all browsers; support is inconsistent. |
| `Referrer-Policy` | Determines how much referrer info is sent to targets. | Thinking it encrypts or protects sensitive data inside URLs. |

Example of a page that may only submit forms to itself and embed only an approved payment page:

```http
Content-Security-Policy: default-src 'self'; form-action 'self'; frame-src https://payment.example.net; object-src 'none'; base-uri 'none'
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
```

This is an **illustrative configuration**, not a complete policy ready to paste into production. Pages that must submit directly to a partner must add the destination origin to `form-action` if architecture permits. Other directives such as `script-src`, `connect-src`, and `frame-ancestors` must be tailored to real requirements and tested to avoid breaking functionality.

For sensitive pages **that must not be embedded**, the page's own response can use:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

These anti-framing headers **do not prohibit opening the page directly in a new tab**. Those are two different contexts.

### Navigating from a Sandboxed Iframe

```html
<iframe
  src="https://widget.example.net/"
  sandbox="allow-scripts allow-top-navigation-by-user-activation"
  title="Partner widget">
</iframe>
```

This example permits scripts and certain user-activated top-level navigations, while enforcing remaining sandbox restrictions (including an opaque origin without `allow-same-origin`). If the iframe does not need to navigate the parent tab, omit `allow-top-navigation-by-user-activation`. If scripts are unnecessary, omit `allow-scripts` as well.

Combining `allow-scripts` and `allow-same-origin` when embedding **untrusted content from the same origin as the parent** must be avoided, as the iframe can weaken sandbox restrictions under certain conditions. Isolating untrusted content onto a separate origin is more appropriate.

## 9. Referrer, Data in URLs, and Downgrading from HTTPS to HTTP

Navigation can **transmit data to a new server**:

- Target URLs may end up in history, network logs, server logs, or analytics systems depending on environment.
- The `Referer` header can expose the source URL or origin depending on `Referrer-Policy`. Fragments are normally omitted from `Referer`.
- Query strings containing tokens, session IDs, or personal data can appear in logging systems, screenshots, or when users share links.
- Switching from HTTPS to HTTP strips transport encryption from the destination connection; never pass authentication or payment data over HTTP.

The policy:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

typically sends the full URL (without fragment) on same-origin navigation, sends only the origin when moving from HTTPS to another HTTPS origin, and sends no referrer on an HTTPS-to-HTTP downgrade. If a sensitive feature requires suppressing referrers completely, consider `Referrer-Policy: no-referrer` after evaluating integration and analytics needs.

Do not put access tokens or session IDs in navigation URLs. If a one-time code must be passed in an auth flow, restrict its scope, lifetime, and usage count, process callbacks safely, and strip sensitive parameters from the browser URL when appropriate.

HTTPS and HSTS protect the transport channel and enforce HTTPS for eligible hosts, yet do not verify whether a target site is legitimate or phishing. An HTTPS connection to an attacker's domain is still an encrypted connection **to the attacker**.

## 10. Cross-Origin Navigation in Federated Login Flows

An application using an identity provider (IdP) typically executes:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as App app.example.com
    participant I as IdP login.example.net
    U->>A: Open login-protected page
    A-->>U: Redirect to IdP with state and PKCE
    U->>I: Top-level navigation to another origin
    I-->>U: Sign in / consent
    U->>A: Redirect back to callback with code and state
    A->>A: Verify state, exchange code with PKCE
    A-->>U: Establish authenticated app session
```

In OAuth 2.0 Authorization Code Flow with PKCE, core requirements include:

1. **Exact `redirect_uri` registration** at the provider; never use an arbitrary open redirect as a callback.
2. **Sufficiently random `state` bound to the login transaction** to tie the response to the original request and mitigate login CSRF.
3. **PKCE** to bind the authorization code to the party that initiated the transaction per protocol rules.
4. When using OpenID Connect, **`nonce`** and ID token verification per the applicable flow requirements.
5. The backend must verify errors, single-use codes, sessions, and permissions before marking the user signed in; never trust a bare callback URL or a popup message claiming “success”.

A `SameSite=Strict` cookie might not accompany the return redirect from a cross-site IdP. `SameSite=Lax` is often better suited for top-level GET callbacks, though exact design must match the real flow and be tested on target browsers. Do not relax cookies indiscriminately just to make a redirect work.

For popup-based logins, also check `noopener`, `window.opener`, `postMessage`, and COOP; these choices directly determine whether results can be returned to the opener tab. Prefer protocol flows provided by reputable libraries paired with server-side session protection.

## 11. Lab: Navigation Between Two Local Origins

Practice on **two servers under your control**:

```text
Source:      http://localhost:3000/
Destination: http://localhost:3001/
```

The two addresses are cross-origin because they have **different ports**. Create two directories, `source` and `destination`, each with an `index.html`, and serve them with any static server. For example, with Python:

```bash
# Terminal 1, inside the folder containing source and destination
python -m http.server 3000 --directory source

# Terminal 2
python -m http.server 3001 --directory destination
```

### 11.1. Source Page on Port 3000

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Navigation source</title>
<h1>Source origin: http://localhost:3000</h1>

<p><a href="http://localhost:3001/">Navigate in current tab</a></p>
<p>
  <a href="http://localhost:3001/"
     target="_blank" rel="noopener noreferrer">
    Open new tab safely
  </a>
</p>
<p>
  <button id="navigate">Navigate via location.assign</button>
</p>
<iframe id="dest" src="http://localhost:3001/"
        title="Port 3001 page"></iframe>

<script>
  document.querySelector('#navigate').addEventListener('click', () => {
    location.assign('http://localhost:3001/');
  });

  const frame = document.querySelector('#dest');
  frame.addEventListener('load', () => {
    console.log('Parent origin:', location.origin);
    console.log('Iframe WindowProxy:', Boolean(frame.contentWindow));
    try {
      console.log(frame.contentWindow.document.body.textContent);
    } catch (error) {
      console.log('Cross-origin DOM read blocked:', error.name);
    }
  });
</script>
</html>
```

### 11.2. Destination Page on Port 3001

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Navigation destination</title>
<h1>Destination origin: http://localhost:3001</h1>
<script>
  console.log('Running at:', location.origin);
  console.log('Has opener?', Boolean(window.opener));
  console.log('Inside iframe?', window !== window.top);
</script>
</html>
```

### 11.3. Scenarios and Evidence

Open DevTools on the source page and enable **Preserve log** in Network to retain request history across navigations.

| Action | Expected Outcome | Evidence to Record |
| --- | --- | --- |
| Click link to port 3001 | Tab transitions to the cross-origin destination page | Final URL, navigation request in Network. |
| Click `location.assign()` button | Equivalent navigation via JavaScript | Final URL and history entry if checking. |
| Click `target="_blank" rel="noopener noreferrer"` link | Opens new tab without setting opener on destination document | Destination Console prints `false` for `window.opener`. |
| Read iframe 3001 DOM from page 3000 | Blocked by SOP, typically `SecurityError` | Console and source/destination URLs. |
| Run `fetch('http://localhost:3001/')` from 3000 Console | If static server lacks CORS headers, script cannot read response | Console reports CORS; Network may still show the request. |
| Submit GET form to port 3001 | Navigates even without CORS granted | Destination URL and Network request; do not use state-changing endpoints. |

To observe the difference with a **same-origin** frame, change the iframe's `src` to `http://localhost:3000/`. DOM reading will succeed because scheme/host/port match, assuming no sandbox or extra policy is active.

To test anti-framing CSP, configure the destination server to return `Content-Security-Policy: frame-ancestors 'none'`; the default static server above does not add this header automatically. When enabled, the iframe is blocked while opening the destination directly in a top-level tab still succeeds. Verify via **Console** and **Network**, not merely by looking at a blank iframe.

### 11.4. Practicing Redirects and Server State

Add a test `/go` endpoint on the source server returning `302` or `303` with `Location: http://localhost:3001/`, then observe the redirect chain in Network. This bonus exercise requires a server capable of setting response headers; `python -m http.server` does not create custom redirect endpoints out of the box.

When testing POST/redirects, use only dummy data and endpoints you own. With `307`/`308`, observe the method on the subsequent request and avoid forwarding sensitive data to cross-origin targets. For CSRF tests, check **server data state** before and after the request; seeing a CORS error in Console does not prove an endpoint is protected.

## 12. Checklist When Designing Cross-Origin Navigation

Before releasing a cross-origin redirect or navigation flow, verify:

| Question | Expected Outcome |
| --- | --- |
| Is the navigation target trusted? | URL is generated by business logic or validated via parser/exact allowlist; no arbitrary open redirects. |
| Is sensitive data present in URLs/Referer? | No session tokens in URLs; appropriate referrer policy configured. |
| Does navigation occur in a tab, popup, or iframe? | Each context follows its own rules for opener, sandbox, CSP, and cookies. |
| Are external tabs opened? | `noopener` when no opener relationship is needed; `noreferrer` if referrer must be suppressed. |
| Are there state-changing forms or endpoints? | Correct HTTP methods, session checks, authorization, CSRF tokens, and request-origin validation. |
| Do redirects preserve request bodies? | Review 3xx codes; avoid unintended forwarding of sensitive POST payloads. |
| Which cookies must accompany the flow? | Check `SameSite`, `Secure`, scope, and target browsers. |
| Are OAuth/OIDC flows involved? | Exact `redirect_uri`, `state`/PKCE, and server-side callback verification. |
| Which CSP policies apply? | Distinguish `form-action`, `frame-src`, `frame-ancestors`; do not rely on `navigate-to` across all browsers. |
| Is behavioral evidence sufficient? | Record actual URLs, redirect chains, cookies sent, Network/Console, and server state. |

## 13. Self-Check Questions

1. Why can a user click a link from `https://shop.example.com` to `https://payment.example.net`, yet the source page's JavaScript cannot read the payment page's DOM?
2. What is the difference between cross-origin navigation and cross-origin `fetch`? What part does CORS govern?
3. Why does `SameSite=Lax` fail to protect a state-changing GET endpoint when a user arrives from a cross-site link?
4. How do `303` and `307` differ after a POST? Why does that difference matter when redirecting to another origin?
5. What turns `/redirect?next=...` into an open redirect? Where can the destination be safely validated?
6. What distinct risks do `rel="noopener"` and `Referrer-Policy` address?
7. Why can `frame-ancestors 'none'` block an iframe while still letting users open the same URL in a top-level tab?
8. If an OAuth callback returns from a cross-site IdP to the application, what should be verified regarding cookies, `state`, and PKCE?
9. Can a third-party iframe automatically change `window.top.location` in all cases? What conditions must be checked?
10. What evidence proves a cross-origin request reached the server even though source JavaScript could not read the response?

**Completion criteria:** learners can classify navigation types and involved origins, clearly explain SOP/CORS boundaries, choose appropriate controls for redirects, cookies, popups, and iframes, and verify navigation flows in both the browser and server rather than inferring security from whether a page renders.
