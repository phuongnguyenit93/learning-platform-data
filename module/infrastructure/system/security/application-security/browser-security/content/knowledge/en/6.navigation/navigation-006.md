# URL Fragment in Navigation: How It Works, Limits, and Security

## 1. What Is a URL Fragment, and Why Does It Matter for Browser Security?

In the URL `https://shop.example.test/products/42#reviews`, the `#reviews` part is called the **URL fragment** (fragment identifier). It appears after the first `#` used as the fragment delimiter and typically denotes **a position, a document section, or client-side interpreted state**.

It is a familiar part of **navigation** behavior: clicking a table of contents link to scroll to a heading, opening a tab via `#tab=details`, or using `#/orders` in a single-page application (SPA). The key security point is that **fragments are not part of the origin identifier and are not sent in standard HTTP request-targets**. Nevertheless, fragments remain present in the browser, can be read and modified by JavaScript, and can sometimes be turned into new requests.

This lesson sits in the **Navigation** chapter of the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, focusing on the **URL fragment** at the boundary between URLs, the browser, the DOM, navigation history, and web applications. Understanding this boundary properly supports analyzing Same-Origin Policy (SOP), CORS, and cookies, while helping avoid DOM XSS, unsafe redirect flows, token leakage, authentication flaws, and exploitable UI states.

### Objectives

After completing this lesson, learners will be able to:

1. Identify the fragment in a URL and distinguish it from path, query, and origin.
2. Explain why fragments are not sent in the HTTP request-target, yet can still reach JavaScript and systems receiving client-forwarded data.
3. Compare navigating to `#id`, hash routing, and the History API.
4. Use `location.hash`, `URL.hash`, `hashchange`, `history.pushState`, and `history.replaceState` for their intended purposes.
5. Recognize fragments as **untrusted data** capable of becoming a DOM XSS or open redirect source if mishandled.
6. Design fragment usage that avoids storing secrets and never treats fragments as authorization.
7. Verify behavior using DevTools in a self-controlled environment.

## 2. Where Does the Fragment Sit in a URL?

Example:

~~~text
https://shop.example.test:8443/docs/guide?lang=vi#installation
└─────┬────┘ └───────┬────────┘└┬┘└────┬─────┘└──┬──┘└───┬──────┘
    scheme           host       port   path       query    fragment
~~~

Syntactically, the fragment begins after the `#` delimiter. The `#` character itself is a **delimiter**, not part of the fragment value.

| Component | Value in Example | Part of Origin? | Role |
| --- | --- | --- | --- |
| Scheme | `https` | **Yes** | URL protocol. |
| Host | `shop.example.test` | **Yes** | Host referenced by the URL. |
| Port | `8443` | **Yes** | Non-default port. |
| Path | `/docs/guide` | No | Resource path on the origin. |
| Query | `lang=vi` | No | Resource/application parameters. |
| Fragment | `installation` | **No** | Client-processed section or state. |

For HTTP(S), **origin = (scheme, host, port)**. Therefore, the following two URLs are **same-origin**, even though their fragments differ:

~~~text
https://shop.example.test/account#profile
https://shop.example.test/account#security
~~~

And these two URLs are **cross-origin**, even though their fragments are identical:

~~~text
https://shop.example.test/account#profile
https://admin.example.test/account#profile
~~~

### 2.1. `#` and `%23` Are Not the Same

`#` acts as a fragment delimiter **only when it appears as an unencoded separator** in URL syntax. `%23` is the percent-encoded form of `#`, which can appear inside a path, query, or fragment without introducing a new delimiter.

Compare:

~~~text
https://example.test/search?q=a%23b
https://example.test/search?q=a#b
~~~

- The first URL has query `q=a%23b` and **no fragment**.
- The second URL has query `q=a` and fragment `b`.

If an application builds URLs via manual string concatenation, confusing the two can truncate parameters or turn user-controlled content into a fragment. Using `URL` and `URLSearchParams` to build and parse URLs reduces errors.

### 2.2. Do Not Treat a Fragment as a Server Path Segment

~~~text
https://example.test/#/products/42
~~~

In this example, `/products/42` **sits inside the fragment**. It is not the `/products/42` path of an HTTP request to the server. The server receives the base URL `/`, unless application JavaScript explicitly sends an additional request derived from the hash.

This is a frequent source of mistakes when configuring backends, analytics, caching, or authorization for SPAs using a hash router.

## 3. Fragments Are Processed Client-Side on Page Load

Imagine a user opens:

~~~text
https://docs.example.test/guide#installation
~~~

Basic processing flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Server
    participant D as DOM / JavaScript
    U->>B: Open /guide#installation
    B->>S: GET /guide (without #installation)
    S-->>B: HTML for /guide
    B->>D: Create document and process fragment
    D-->>B: Locate navigation target or handle hash route
    B-->>U: Render and scroll / update UI
~~~

Standard HTTP requests omit the fragment:

~~~http
GET /guide HTTP/1.1
Host: docs.example.test
~~~

This has practical consequences:

- HTTP servers generally **do not receive fragments in the request-target**, so they cannot rely on the fragment alone to distinguish `/guide#intro` from `/guide#advanced`.
- Two URLs differing only by fragment can share the **same HTML response** and base HTTP cache entry; visible behavior may differ due to the browser or scripts.
- Servers can learn about fragments **indirectly** if JavaScript deliberately forwards them in the body, query, or headers of another request.
- Omitting the fragment from the HTTP request-target **does not make it a secret**: code running on the page can still read it.
- In standard HTTP `Referer` headers, fragments are stripped before sending. This does not stop JavaScript, analytics, shared links, or browser extensions from capturing fragments via other channels.

### 3.1. Loading a New Page vs. Changing the Fragment on the Same Page

If a user navigates from `https://docs.example.test/home` to `https://docs.example.test/guide#installation`, the browser may load `/guide` from the network or cache as a new navigation and then process the fragment.

If already on `https://docs.example.test/guide#intro` and changing only to `https://docs.example.test/guide#installation`, this is normally a **same-document navigation**. The browser can add a history entry, update scroll position, or fire relevant events without reloading the HTML for `/guide`.

However, **JavaScript apps can trigger their own network requests** when the hash changes. Thus, observing extra requests in Network does not prove the browser sent the fragment directly in the request-target.

## 4. Common Uses of Fragments

| URL Pattern | Primary Handler | Meaning |
| --- | --- | --- |
| `/docs#install` | Browser | Navigates to the element with `id="install"` or a matching navigation target. |
| `/docs#chapter-3` | Browser | Navigates within a long document. |
| `/#/products/42` | JavaScript hash router | Client-side route, not the initial HTTP request path. |
| `/#tab=reviews` | Application JavaScript | Selects a UI tab or view state. |
| `/#section?filter=active` | Application JavaScript | App-specific convention; browsers do not parse it as a server query by default. |
| `/article#:~:text=browser%20security` | Browsers supporting text fragments | Identifies a text snippet to scroll to/highlight via a browser-specific mechanism. |

Applications can define their own fragment syntax. Browsers do **not** inherently interpret `#/orders` as an API path, `#token=...` as authentication data, or `#tab=...` as trusted state.

### 4.1. Traditional Anchor Navigation

HTML:

~~~html
<nav aria-label="Table of contents">
  <a href="#overview">Overview</a>
  <a href="#examples">Examples</a>
</nav>

<section id="overview">
  <h2>Overview</h2>
  <p>This is the introduction.</p>
</section>

<section id="examples">
  <h2>Examples</h2>
  <p>This is the demonstration section.</p>
</section>
~~~

When clicking `href="#examples"`, the browser normally navigates to the target element. A CSS selector can style the targeted element:

~~~css
:target {
  outline: 2px solid currentColor;
  scroll-margin-top: 4rem;
}
~~~

`:target` is a mechanism for creating fragment-driven UI states. It is useful for tables of contents, yet it is not an authorization policy and must never be used as the sole basis for sensitive actions.

### 4.2. Hash Routing in SPAs

An SPA might use:

~~~text
https://app.example.test/#/dashboard
https://app.example.test/#/settings
~~~

The browser still requests `/` from the server when opening the page. JavaScript reads the fragment and decides which view to display.

Advantage of hash routing: the app can select client-side views without requiring the backend to serve HTML at every path on direct loads.

Limitation: **hiding a route in a fragment is not server-side protection**. An app displaying `#/admin` must enforce admin authorization on the backend for all data and actions, even if the UI hides the route from unprivileged users.

## 5. Reading and Modifying Fragments via JavaScript

Web APIs provide several ways to read URLs. Example:

~~~js
const current = new URL(
  "https://shop.example.test/catalog?q=tablet#reviews"
);

console.log(current.origin);   // "https://shop.example.test"
console.log(current.pathname); // "/catalog"
console.log(current.search);   // "?q=tablet"
console.log(current.hash);     // "#reviews"

current.hash = "details";
console.log(current.href);
// "https://shop.example.test/catalog?q=tablet#details"
~~~

On the current document:

~~~js
console.log(window.location.hash); // e.g. "#reviews"
console.log(window.location.href); // Full URL (with standard fragment)
~~~

Common pitfalls:

- `URL.hash` and `location.hash` usually begin with `#` if a non-empty fragment is present.
- Percent-encoded characters may remain encoded when reading `hash`; **do not assume** it is decoded for all characters.
- `hash === ""` alone cannot reliably distinguish a URL **with no `#`** from one ending with an empty fragment `#`; if that distinction truly matters by design, check with appropriate APIs/rules.
- `location.hash` is **URL-supplied data** that someone else may have set in a link sent to the user.

### 5.1. Decoding Must Enforce Bounds and Error Handling

An app might want to convert an encoded fragment into text:

~~~js
function readFragment(maxLength = 200) {
  const raw = window.location.hash.slice(1);

  if (raw.length > maxLength) {
    return { ok: false, reason: "Fragment too long" };
  }

  try {
    return { ok: true, value: decodeURIComponent(raw) };
  } catch {
    return { ok: false, reason: "Invalid percent encoding" };
  }
}
~~~

This only makes reading data safer before processing. **Decoding is not sanitization and does not make data safe to insert into HTML.** For complex route syntaxes, use a parser/validator matching the application's defined format.

### 5.2. `location.hash` Can Trigger Navigation

~~~js
location.hash = "examples";
~~~

This operation typically performs a same-document navigation to `#examples`, which can affect scroll position, displayed URL, and page history. It does not mean the server receives `GET /page#examples`.

To update the fragment by **replacing** the current history entry rather than adding a new one, use the History API:

~~~js
const next = new URL(location.href);
next.hash = "examples";
history.replaceState(history.state, "", next);
~~~

The History API enforces a **same-origin** constraint on the new URL; changing the fragment via `replaceState` does not automatically fire `hashchange`. Synchronize the application UI explicitly when using this technique.

## 6. `hashchange` and Navigation History

The `hashchange` event lets applications react to fragment changes in eligible navigations, such as clicking an anchor or assigning `location.hash`:

~~~js
function showFragment() {
  const raw = location.hash.slice(1);
  document.querySelector("#current-fragment").textContent = raw;
}

window.addEventListener("hashchange", (event) => {
  console.log("From:", event.oldURL);
  console.log("To:", event.newURL);
  showFragment();
});

showFragment();
~~~

`event.oldURL` and `event.newURL` are URLs associated with the change and may include fragments. Do not record these full URLs into logs or analytics if the application can hold private data in URLs.

### 6.1. What `hashchange` Does Not Do

| Action | Changes URL? | Automatically Fires `hashchange`? | Notes |
| --- | --- | --- | --- |
| Clicking `<a href="#section">` to a new fragment | Yes | Usually **yes** | May scroll to the target element. |
| Assigning `location.hash = "section"` | Yes | Usually **yes** if the fragment actually changes | May create a new history entry. |
| `history.pushState(state, "", "#section")` | Yes | **No** | Application must update its UI explicitly. |
| `history.replaceState(state, "", "#section")` | Yes | **No** | Replaces the current history entry. |
| Browser Back/Forward | Possibly | Depends on traversed history step | May fire relevant history events, including `popstate` and/or `hashchange` depending on the case. |

The History API follows different events and rules from traditional hash navigation. If an SPA combines `hashchange` and `popstate`, maintain **a single clear source of truth** to avoid rendering twice or missing updates.

### 6.2. Fragment Navigation Affects User Experience

Browsers can scroll, update `:target` elements, store history entries, and restore scroll positions when navigating Back/Forward. Exact behavior also depends on the browser, lazy-loaded content, CSS, and app code.

A deep link should bring users to the right place even when JavaScript fails to run, if the feature can be built with standard HTML anchors. When complex state is needed, synchronize the URL and UI so Back/Forward behaves predictably.

## 7. Do Fragments Belong to SOP, CORS, or Cookie Scope?

**No**: fragments do not participate in determining origin or site. Two URLs sharing scheme/host/port with different fragments remain **same-origin**, even if they render different UI states.

| Mechanism | How Does the Fragment Affect It? |
| --- | --- |
| SOP | Does not create a new origin; DOM limits and cross-origin privileges still follow origin, document, and other policies. |
| CORS | Servers check the requesting origin; a request URL's fragment is not part of the `Origin` header. |
| Cookies | There is no fragment-based cookie scope attribute; cookies evaluate host/domain, path, `SameSite`, `Secure`, and other rules. |
| `localStorage`/IndexedDB | Fragments do not change storage origins; other partitioning policies may apply. |
| CSP | Directives like `script-src`, `connect-src`, and `frame-ancestors` operate in their own roles; fragments do not replace them. |
| Authentication/authorization | Fragments do not prove user identity or permissions; servers must verify actual requests. |

Consider two URLs:

~~~text
https://app.example.test/#/user
https://app.example.test/#/admin
~~~

They are **same-origin**. If the frontend treats anyone visiting `#/admin` as an administrator, that is a logic flaw. Any user can edit the fragment in the address bar without violating SOP.

### 7.1. Fragments Do Not Protect State-Changing Requests

A fragment is not sent in the HTTP request-target, yet an application can read the fragment to choose an action and issue an API request:

~~~js
// Illustration of logic that must be fully protected on the server:
const route = location.hash.slice(1);

if (route === "/delete-account") {
  // Never automatically invoke a dangerous API just because the URL contains a hash.
}
~~~

An externally supplied link can cause a user to open that exact hash route. Sensitive APIs require explicit user interaction/intent, authentication, authorization, and CSRF protection suited to the authentication method. **Never use fragments to bypass CSRF checks.**

## 8. Untrusted Data Boundary: DOM XSS from `location.hash`

One of the most important security flaws is **DOM-based XSS**: URL-sourced data passed by JavaScript into an API capable of parsing HTML or executing code.

**Insecure** example:

~~~html
<div id="output"></div>
<script>
  const fragment = decodeURIComponent(location.hash.slice(1));
  document.querySelector("#output").innerHTML =
    "You are viewing: " + fragment;
</script>
~~~

The data source is `location.hash`, controlled by users or external links. The dangerous sink is `innerHTML`, where string values can become markup with unintended behavior. Because fragments do not travel in the initial HTTP request, server-side filters or logs may never see the malicious input.

An appropriate approach when displaying plain text:

~~~html
<div id="output"></div>
<script>
  const fragment = location.hash.slice(1);

  document.querySelector("#output").textContent =
    "You are viewing: " + fragment;
</script>
~~~

`textContent` treats content as text, preventing the HTML parser from turning input strings into DOM nodes or scripts. If decoding or validation is needed for cleaner display, perform it first and **still finish at a safe text sink**.

### 8.1. Distinguishing Source, Transformation, and Sink

~~~mermaid
flowchart LR
    A["External link<br/>#%3C...%3E"] --> B["location.hash<br/>SOURCE"]
    B --> C["slice / decode<br/>TRANSFORMATION"]
    C --> D{"Which SINK?"}
    D -->| "innerHTML" | E["HTML parsing<br/>DOM XSS risk"]
    D -->| "textContent" | F["Text rendering<br/>safer"]
~~~

Do not assume `decodeURIComponent`, `encodeURIComponent`, context-mismatched escaping, or stripping a few characters prevents XSS. Safety depends on the **output context**: HTML text, HTML attributes, URLs, JavaScript, CSS, and DOM APIs each have distinct semantics.

When an app genuinely needs to render user-supplied HTML, use a maintained sanitizer library with an explicit allow-policy; avoid hand-rolling regex filters.

### 8.2. How Do CSP and Trusted Types Help?

**Content Security Policy (CSP)** can restrict script sources and unwanted forms of script execution:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; object-src 'none'; base-uri 'none'
~~~

Nonces must be securely generated per HTML response and placed on legitimate scripts. Real-world policies must match application resources. CSP helps reduce XSS risk but does not replace fixing unsafe DOM sinks.

**Trusted Types** restricts passing arbitrary strings into certain DOM injection sinks in supporting browsers:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appSanitizer
~~~

Applications must define policies properly and **actually sanitize** HTML when required. Never create a pass-through policy that simply labels raw hash data as “trusted.” Trusted Types support varies across browsers; using `textContent`, validation, and sanitization remains foundational.

### 8.3. Fragments Are Not Inherently Executable

Opening `https://app.example.test/#...` does not automatically execute text after `#`. Risk emerges when **application code** interprets the fragment unsafely: assigning to `innerHTML`, generating dynamic JavaScript, using it as an unchecked navigation URL, or triggering impactful requests. Analyzing the exact **data → command** boundary avoids wrong conclusions about the browser.

## 9. Secure Hash Routers: Parsing, Constraints, and Authorization

A simple hash router can define an explicit set of permitted routes:

~~~html
<nav>
  <a href="#/">Home</a>
  <a href="#/products">Products</a>
  <a href="#/orders">Orders</a>
</nav>
<h1 id="page-title"></h1>

<script>
  const pages = new Map([
    ["/", "Home"],
    ["/products", "Products"],
    ["/orders", "Orders"]
  ]);

  function renderFromHash() {
    const route = location.hash.slice(1) || "/";
    const title = pages.get(route) ?? "Page not found";

    document.querySelector("#page-title").textContent = title;
  }

  window.addEventListener("hashchange", renderFromHash);
  renderFromHash();
</script>
~~~

This pattern has several good properties:

- Accepts only routes **present in the allowlist**.
- Renders text via `textContent`, never parsing hash strings as HTML.
- Does not treat `#/orders` as proof the user is authorized to view orders.
- When fetching order lists, the backend verifies **resource ownership**, even if the user manually edits the fragment.

Real applications must normalize routes, cap lengths, parse internal fragment queries in a structured way, manage Back/Forward state, and handle loading/error states. For sensitive routes, enforce authentication and authorization **on the API**, not in the fragment parser.

### 9.1. When the Hash Contains Parameters

Some routers use:

~~~text
#/products?sort=price&category=book
~~~

This is a **string inside the fragment**, not `location.search`. To read parameters, the app must parse it by convention:

~~~js
const raw = location.hash.slice(1);
const index = raw.indexOf("?");

const route = index >= 0 ? raw.slice(0, index) : raw;
const search = index >= 0 ? raw.slice(index + 1) : "";

const params = new URLSearchParams(search);
const sort = params.get("sort");

console.log({ route, sort });
~~~

`URLSearchParams` parses parameters, yet **does not validate their values**. For example, `sort` should accept only a predefined list like `price` or `newest`. All data sent into requests must be validated independently by the backend.

### 9.2. Never Use Fragments as a Feature Lock

Code like the following is broken by design:

~~~js
if (location.hash === "#/admin") {
  showAdminControls();
  allowDeleteUsers = true;
}
~~~

Users can edit the fragment freely. If “allowing user deletion” rests only on a frontend flag without backend enforcement, that is **broken access control**, not an SOP issue.

## 10. Open Redirects and Fragment-Based Navigation

An app might use the fragment to pick a destination:

~~~text
https://app.example.test/redirect#https://other.test/
~~~

**Anti-pattern:** using raw hash contents directly as a navigation URL:

~~~js
// Insecure if fragment is allowed to steer to unintended destinations:
const destination = decodeURIComponent(location.hash.slice(1));
location.assign(destination);
~~~

In login, payment, or confirmation flows, this handling creates **open redirects**, phishing risks, and misleads users into thinking they remain within a trusted application. Beyond external URLs, guard against unsafe schemes like `javascript:` or `data:`.

Better design: use **internal identifiers** and a predefined route table:

~~~js
const destinations = new Map([
  ["home", "/"],
  ["help", "/help"],
  ["account", "/account"]
]);

const key = location.hash.slice(1);
const destination = destinations.get(key);

if (destination) {
  location.assign(destination);
}
~~~

If business logic genuinely requires dynamic URL navigation, use `new URL(value, location.origin)`, check scheme and **exact destination origin**, allowlist trusted targets, constrain paths, and proceed only after user confirmation when appropriate. Never validate arbitrary strings with `includes("example.test")` or `endsWith("example.test")`.

### 10.1. Navigation Can Affect Other Security Contexts

- Navigating to another URL can change the document origin, changing DOM and storage access privileges.
- When opening new tabs/windows to untrusted sites, use `rel="noopener"` on `target="_blank"` links to limit `window.opener` and tabnabbing risk.
- CSP `navigate-to` may be supported in some browsers, yet should not be treated as a sole or uniformly supported control. Destination validation must remain sound in application logic.
- The `frame-ancestors` header prevents external pages from framing a protected page; it does not directly solve fragment-driven open redirects.

## 11. Data Security: Fragments Are Not Secret Storage

Because fragments are absent from the HTTP request-target and normally stripped from `Referer`, `#token=...` is sometimes mistakenly assumed to be a safe place for tokens.

In reality, consider the entire data lifecycle:

| Where Data Can Appear | Can the Fragment Be Exposed? | Notes |
| --- | --- | --- |
| HTTP request-target to target origin | **No**, under standard HTTP behavior | However, JavaScript can transmit fragment contents in another request. |
| Standard `Referer` header | Fragment is stripped | Do not infer absolute secrecy. |
| Address bar, copied/shared URLs | **Yes** | Link recipients see the fragment. |
| Same-page JavaScript environment | **Yes** for standard fragments | Third-party `<script src>` tags run in the page's origin and can read the hash. |
| Browser history and session restore | Possibly | Storage/sync behavior depends on browser, device, and settings. |
| Client-side analytics/error logging | **Yes if collected by code** | `location.href` may include fragments; configure scrubbing for sensitive data. |
| Browser extensions or compromised endpoint | Possibly | SOP does not replace endpoint security. |

### 11.1. Lessons from the OAuth Implicit Flow

In legacy OAuth flows, access tokens were returned in the redirect URI fragment, e.g.:

~~~text
https://app.example.test/callback#access_token=...&token_type=Bearer
~~~

The browser does not send that fragment to the callback server automatically, yet **JavaScript on the callback page can read it**. This introduces risks involving in-page scripts, URL history, client-side logs, and token-flow complexity.

Modern applications generally prefer the **Authorization Code Flow with PKCE** per appropriate OAuth architecture instead of the implicit flow. Credentials must be handled per the designed security model, with tight lifetime/scope and minimal presence in visible URLs.

If an existing valid flow receives sensitive data in the fragment, handle it carefully and **remove the fragment from the visible URL promptly** when appropriate:

~~~js
const clean = new URL(location.href);
clean.hash = "";
history.replaceState(history.state, "", clean);
~~~

This only reduces subsequent storage/display **after processing**; it does not undo exposure if a script already read the value beforehand. Never treat this snippet as a replacement for secure authentication architecture.

### 11.2. Never Use Fragments as Backend Proof

Backends do not receive fragments in standard navigation request-targets. Therefore, the server **cannot** rely on a page being at `#admin` or `#verified` to grant permissions. Even if the application explicitly sends the fragment in an API request, the server must still treat it as **untrusted input**, never proof of identity.

## 12. Fragments, Referrers, History, and Telemetry

Three layers are frequently conflated:

1. **HTTP URL seen by the server:** normally lacks the fragment.
2. **URL visible in the browser and JS:** may include the fragment.
3. **Data exported by JavaScript to other systems:** depends on app code and may forward fragments via queries, JSON bodies, analytics, or error reports.

Example to avoid in apps whose URLs may carry tokens or PII:

~~~js
// Avoid collecting full URLs without reviewing privacy exposure:
const report = {
  url: location.href
};
// Sending reports to analytics can inadvertently leak the fragment.
~~~

Instead, record only fields intended for telemetry and known to be safe:

~~~js
const report = {
  pathname: location.pathname,
  action: "page-view"
  // Do not automatically attach location.hash or location.href.
};
~~~

If an app needs hash route names for analytics, map them to **controlled route names** such as `"orders"` instead of shipping raw user-controlled fragment strings.

### 12.1. Redirects and Fragments Should Be Tested in Real Browsers

Some HTTP redirect rules can **preserve the fragment from the prior URL** when `Location` does not specify a new fragment. Consequently, a redirect flow can cause the initial URL's fragment to appear in the destination address bar even though HTTP requests did not send it directly. Verify exact behavior across real URL/redirect chains.

When designing login/logout or redirect flows, specify whether fragments are preserved, replaced, or cleared, and avoid forwarding secrets to unintended pages. Never assume a plain `302` clears an existing fragment.

## 13. Fragments and Complementary Defenses

| Risk or Requirement | How Does SOP Help? | Appropriate Defensive Layers |
| --- | --- | --- |
| External link places markup in fragment | SOP does not treat this data as trusted | Safe DOM APIs, validation, context-aware sanitization, CSP, Trusted Types. |
| Hash route displays admin UI | Same origin despite hash change | Backend authentication and authorization, per-API ownership checks. |
| Hash used as redirect target | Does not constrain app-chosen URLs | Destination allowlist, scheme/origin checks, user confirmation when needed. |
| Fragment carries token or personal code | Fragment is omitted from request-target | Secure auth design, keep tokens out of URLs, avoid logging, minimize lifetime. |
| Page embedded to trick clicks | SOP blocks much cross-origin reading but does not unconditionally forbid framing | CSP `frame-ancestors`, `X-Frame-Options` where appropriate, validate sensitive actions. |
| Hash route calls cross-origin API | SOP/CORS govern browser response reading | Proper CORS config, CSRF defenses as needed, backend auth/authorization. |
| Embedded iframe exchanges messages | SOP blocks direct DOM access | `postMessage` with exact `targetOrigin`, verify `event.origin`, `event.source`, and schema. |
| CDN script reads fragment | Scripts typically execute in the embedding page's origin | Dependency control, CSP, SRI, isolate low-trust widgets in iframes. |

### 13.1. Hash vs. `postMessage`

Historical techniques passed state between documents by changing an iframe's URL fragment. In modern applications, distinguish:

- **Fragment:** part of a URL; normally serves navigation, anchors, or internal routes.
- **`postMessage`:** cross-window messaging API allowing sender origin verification and explicit target origin selection.

If two cross-origin documents must communicate, design a compact `postMessage` protocol verifying `event.origin`, `event.source`, and schema rather than using hashes to pass secrets or “work around SOP.”

## 14. Lab A — Observing Fragments in DevTools

Perform this on a local or staging page you control. Serving an HTML file via `http://localhost:3000` makes events and Network logs easy to inspect; avoid relying on special `file:` policies.

Create the test file:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>URL fragment experiment</title>
  <style>
    section { min-height: 50vh; padding: 1rem; }
    :target { outline: 2px solid; }
  </style>
</head>
<body>
  <nav>
    <a href="#alpha">Section Alpha</a>
    <a href="#beta">Section Beta</a>
  </nav>

  <p>Current fragment: <output id="hash"></output></p>
  <section id="alpha"><h2>Alpha</h2></section>
  <section id="beta"><h2>Beta</h2></section>

  <script>
    function showHash() {
      document.querySelector("#hash").textContent = location.hash;
    }

    addEventListener("hashchange", (event) => {
      console.log("hashchange", event.oldURL, event.newURL);
      showHash();
    });

    showHash();
  </script>
</body>
</html>
~~~

### Step-by-Step Observations

1. Open `http://localhost:3000/fragment-lab.html`.
2. Open **DevTools → Network**, filter by **Doc** if available, and preserve logs.
3. Click **Section Beta**; verify the address bar shows `#beta`, scroll position updates, and `hashchange` fires.
4. In Network, confirm there is no `GET /fragment-lab.html#beta` request. If another document request appears, inspect scripts and navigation behavior.
5. In Console, run `location.hash = "alpha"`, then press **Back** and **Forward** to observe history behavior.
6. Compare `location.origin` and `location.href` before and after changing fragments.

**Expected conclusion:** Fragments can alter client-side navigation, URLs, and history without changing the origin or becoming part of the HTTP request-target.

## 15. Lab B — Comparing `hashchange` with the History API

Using the same test page from Section 14, run in Console:

~~~js
window.addEventListener("hashchange", () => {
  console.log("Received hashchange");
});

location.hash = "alpha";
~~~

To observe reliably, start from a fragment **other than** `#alpha`; assigning the current fragment may produce no observable change.

Next:

~~~js
const updated = new URL(location.href);
updated.hash = "beta";

history.pushState({ demo: true }, "", updated);
console.log(location.hash); // "#beta"
~~~

Even though the URL updates to `#beta`, `pushState` **does not automatically fire `hashchange`**. Applications must proactively update their UI from router state to render immediately.

Next, test:

~~~js
const current = new URL(location.href);
current.hash = "alpha";

history.replaceState(history.state, "", current);
console.log(location.hash); // "#alpha"
~~~

`replaceState` replaces the current history entry rather than appending a new one. When navigating Back/Forward afterward, observed history events may differ from changing `location.hash` directly.

**Self-check question:** If your router only listens to `hashchange` while using `history.pushState` to update URLs, what bug can occur? — The UI may fail to sync immediately with the new URL.

## 16. Lab C — Proving Fragments Are Not Sent in HTTP Requests

Set up a test HTTP server at `http://localhost:4000` serving `GET /demo` and logging the request-target.

Open directly in the address bar:

~~~text
http://localhost:4000/demo#private-note
~~~

Inspect the request in **Network** and server logs:

~~~http
GET /demo HTTP/1.1
Host: localhost:4000
~~~

The server does not receive `#private-note` in the request-target. In the `/demo` Console, you can read:

~~~js
console.log(location.pathname); // "/demo"
console.log(location.hash);     // "#private-note"
~~~

Next, purely to demonstrate that **JavaScript can explicitly transmit fragments**, run on the same test page:

~~~js
const fragment = location.hash.slice(1);

await fetch("/debug-fragment", {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: fragment
});
~~~

If `/debug-fragment` is implemented on the test server, it receives `private-note` because **client-side code proactively sent it**, not because the browser included the fragment in the request-target.

**Expected conclusion:** There is no contradiction between “fragments are not sent in HTTP navigation” and “a server can receive a fragment forwarded by JavaScript.” These are two distinct data flows.

## 17. Lab D — Spotting DOM XSS Sources/Sinks Without Executing Dangerous Code

On your test page, create:

~~~html
<div id="unsafe-demo"></div>
<div id="safe-demo"></div>
~~~

Then use a fragment **containing only benign markup**:

~~~text
#%3Cb%3Ehello%3C%2Fb%3E
~~~

In Console:

~~~js
const value = decodeURIComponent(location.hash.slice(1));

document.querySelector("#unsafe-demo").innerHTML = value;
document.querySelector("#safe-demo").textContent = value;
~~~

Observations:

- `innerHTML` creates a `<b>` element and renders bold text, proving the data was **interpreted as HTML**.
- `textContent` displays the literal characters `<b>hello</b>` without generating HTML elements from the input.

This demonstrates the **source → sink path** without needing an exploit payload. In real applications, untrusted data reaching `innerHTML` can lead to DOM XSS and must be fixed at the sink. Capture the evidence via DevTools Elements and never deploy the `innerHTML` demo to production.

## 18. Comprehensive Scenario Exercise

An e-commerce application uses these URLs:

~~~text
https://shop.example.test/#/products/42
https://shop.example.test/#/account
https://shop.example.test/#/admin
~~~

The app reads `location.hash` to decide which screen to render, fetches data from `https://api.example.test`, and embeds a third-party widget.

Suppose the development team makes three decisions:

1. “Only users with the `#/admin` URL see the admin button; therefore the API can trust they are admins.”
2. “SOP prevents any external source from altering the fragment because fragments stay within the same origin.”
3. “Tokens in `#token=...` do not appear in server logs; therefore they are safe from all scripts.”

**Analysis:**

- **Decision 1 is wrong:** users can modify fragments freely; fragments are not permissions. The backend must authenticate and authorize every administrative request, and check CSRF/business rules as needed.
- **Decision 2 is wrong:** outsiders can send links to the main page with any chosen fragment; SOP does not validate hash content. If frontend code renders the hash via `innerHTML`, DOM XSS also arises.
- **Decision 3 is wrong:** scripts running in the page can read fragments; exposure exists via third-party scripts, analytics, shared URLs, or history. Auth design should avoid placing tokens in fragments unnecessarily and choose safer flows.

**Recommended design:** a hash router with an allowlist of routes; safe DOM rendering APIs; backend authorization checks; CORS configured for exact frontend origins; properly scoped cookies with CSRF defenses when using session cookies; CSP/Trusted Types/SRI for script risks; iframe isolation for low-trust widgets if needed; and telemetry scrubbing sensitive URL data.

## 19. Application URL Fragment Review Checklist

- [ ] Clearly distinguish path, query, and fragment; never parse URLs with ad-hoc string slicing.
- [ ] Confirm the backend **does not rely on fragments** to identify resources or check permissions.
- [ ] Distinguish externally controlled `location.hash` from trusted data; bound length and parse against a schema.
- [ ] Use `textContent` for text; when HTML is strictly necessary, apply context-appropriate sanitization.
- [ ] Audit CSP, Trusted Types, and third-party scripts that can read fragments.
- [ ] Never let fragments drive arbitrary redirects, especially to schemes or origins outside an allowlist.
- [ ] Keep tokens, passwords, and private codes out of fragments; audit browser history and telemetry.
- [ ] Ensure APIs enforce authentication, authorization, and CSRF independently of hash routes.
- [ ] When using a hash router, test deep links, page reloads, Back/Forward, `hashchange`, and the History API.
- [ ] Verify in Network and Console: request-targets lack hashes; if the server receives a hash, trace the JavaScript that forwarded it.
- [ ] When iframes or partner pages are present, verify `frame-ancestors`, `sandbox`, `postMessage`, and script policies match requirements.
- [ ] Test edge cases distinguishing `#`, `%23`, encoded fragments, and malformed values.

### Common Misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| “`#section` changes the origin.” | **False** | Origin depends only on scheme, host, and port for HTTP(S). |
| “Browsers send `#section` on the HTTP request line.” | **False** | Fragments are omitted from standard request-targets. |
| “Servers can never see fragments.” | **False** | Scripts or other flows can actively forward fragments. |
| “Fragments are secret because they are omitted from `Referer`.” | **False** | JavaScript, shared URLs, history, and telemetry can still observe them. |
| “Changing `location.hash` always reloads the whole page.” | **False** | It is normally a same-document navigation. |
| “Changing the hash via `history.pushState` triggers `hashchange`.” | **False** | That API does not automatically fire `hashchange`. |
| “`#/admin` is a separate security zone.” | **False** | Same origin, and the hash can be edited manually. |
| “`location.hash` cannot cause DOM XSS.” | **False** | Hash data can flow into dangerous HTML sinks. |
| “`encodeURIComponent` alone guarantees no XSS.” | **False** | Safety depends on output context and sink. |
| “SOP stops outsiders from sending links with arbitrary hashes.” | **False** | External links can include any fragment on the target URL. |
| “An iframe and parent sharing a path with different hashes are isolated by SOP.” | **False** | Hashes do not define origins; isolation requires separate mechanisms. |

## 20. Knowledge Summary

Keep three principles in mind when analyzing URL fragments:

1. **Fragments are client-side navigation metadata:** they can change scroll targets, UI state, hash routes, and browser history, yet do not participate in the origin tuple and do not appear in standard HTTP request-targets.
2. **Fragments are untrusted input:** users or external links can choose hash values. A single `innerHTML`, unchecked redirect, or unverified automatic API call turns this input into a security flaw.
3. **Do not confuse defensive scopes:** SOP/CORS govern cross-origin reading/sharing in the browser; CSP and Trusted Types mitigate code execution from data; cookies/CSRF and backend authentication/authorization protect sessions and business permissions; framing headers govern UI embedding boundaries.

Whenever inspecting an application with `#` in its URLs, ask: **who can set this fragment, which scripts read it, which sinks or requests receive it, and where is the final validation performed?** Answering those four questions keeps navigation working reliably while maintaining clear security boundaries.
