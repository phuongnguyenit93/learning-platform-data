# History API: Managing Navigation History in Web Applications

**Chapter:** Navigation  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying observed behavior.

The **History API** allows JavaScript to read and partially control the *session history* of the current tab or browsing context. Applications can append a history entry via `history.pushState()`, replace the current entry via `history.replaceState()`, and respond when users navigate backward or forward via the `popstate` event. This is the foundation of many single-page application (SPA) routers.

Key security takeaway: the History API updates the URL and navigation state within the current document; it **does not grant cross-origin permissions**, **does not replace server-side authentication/authorization**, and **does not automatically load a new document** when `pushState()` is called. If URLs or state are handled without proper validation, applications can still suffer from XSS, open redirects, sensitive data exposure, or navigation bugs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe session history and the role of the History API in a tab's navigation.
2. Distinguish `pushState()`, `replaceState()`, `back()`, `forward()`, `go()`, and the `popstate` event.
3. Explain the same-origin restriction when modifying URLs via the History API.
4. Build a basic SPA flow synchronizing URL, UI content, and Back/Forward behavior.
5. Design URLs and state objects free of secrets while handling route data safely.
6. Recognize common pitfalls involving XSS, open redirects, server fallbacks, scrolling, and resource access control.

## 2. What Is Session History?

As a user navigates within a tab, the browser manages **session history entries** for that browsing context. An entry can represent a loaded document or a history state created by an application via the History API. Users interact with history using Back/Forward buttons, keyboard shortcuts, or browser UI controls.

For example, an SPA can create a sequence of entries like this:

```text
Open /home
   |
   | history.pushState(...)
   v
/home  ->  /products  ->  /products/42
          Back              Forward
```

Each successful `pushState()` call appends a new entry to the current browsing context's session history. `replaceState()` updates the active entry without adding a new one. When the user moves backward or forward to another entry, the browser may fire `popstate` on the active document according to traversal rules.

Do not picture history as a plain JavaScript array. Browsers may retain document state, navigation metadata, scroll positions, and internal data; some entries may even restore documents via mechanisms like the Back/Forward Cache (BFCache). Applications should rely on public APIs rather than assuming browser internals.

### 2.1. Key Properties and Methods

| API | Role | Creates a New Entry? |
| --- | --- | --- |
| `history.length` | Number of entries in session history reported for the browsing context | No |
| `history.state` | State attached to the current entry | No |
| `history.pushState(state, unused, url?)` | Appends an entry and optionally updates the displayed URL | Yes |
| `history.replaceState(state, unused, url?)` | Replaces the state/URL of the current entry | No |
| `history.back()` | Requests traversal to the previous entry | No |
| `history.forward()` | Requests traversal to the next entry | No |
| `history.go(delta)` | Requests traversal by a relative step offset | No |

`history.length` does not reveal the full URLs, contents, or access permissions of prior entries. Never use it as a security check, assume prior entries belong to your application, or assume calling `back()` guarantees returning to a specific page.

## 3. `pushState()`: Adding a New Entry

Syntax:

```javascript
history.pushState(state, unused, url);
```

- `state` is data associated with the new entry. It is processed using structured cloning.
- `unused` is a second parameter retained for historical API compatibility; pass an empty string `""`.
- `url` is an optional URL to display for the new entry. If omitted, the current URL remains unchanged.

Example:

```javascript
const state = {
  page: "product-detail",
  productId: "42"
};

history.pushState(state, "", "/products/42");
console.log(location.pathname);
// "/products/42"

console.log(history.state);
// { page: "product-detail", productId: "42" }
```

**What happened?**

1. A new entry was appended to session history.
2. The address bar can now display `/products/42`.
3. The current document stays active; no navigation loading a new document occurs merely from calling `pushState()`.
4. The browser does not automatically fetch product data, render the view, or call APIs. The application must perform those tasks.
5. `popstate` is **not fired immediately** just from calling `pushState()`.

`pushState()` does not need to make an HTTP request to the new URL. This is an important difference from `location.assign()` or a user clicking a link for a full navigation.

### 3.1. Same-Origin Restriction on URLs

URLs passed to `pushState()` or `replaceState()` must be same-origin with the current document. For example, if the app is at `https://app.example.com`:

| Passed URL | Valid? | Explanation |
| --- | --- | --- |
| `/products/42` | Yes | Relative URL, same origin |
| `https://app.example.com/cart` | Yes | Matching scheme, host, and port |
| `https://app.example.com:443/cart` | Yes | Default HTTPS port matches 443 |
| `https://api.example.com/profile` | No | Different hostname |
| `http://app.example.com/home` | No | Different scheme |
| `https://app.example.com:8443/home` | No | Different port |

Error example:

```javascript
// Current document: https://app.example.com
history.pushState({}, "", "https://attacker.example/landing");
// Browser throws SecurityError.
```

This restriction prevents a document from using the History API to pretend it resides on another origin. It does **not** prevent an app from navigating users to external sites via standard navigation APIs; real navigation is a separate operation that must be controlled per product requirements.

Relative URLs resolve against the current document's URL. You can use `new URL()` to parse and validate the target before calling the History API:

```javascript
const target = new URL("/products/42", window.location.href);

if (target.origin !== window.location.origin) {
  throw new Error("Route must be same-origin");
}

history.pushState({ page: "product" }, "", target);
```

### 3.2. When Can `pushState()` Fail?

Common failure cases:

- Invalid or cross-origin URL.
- Document is not in a suitable state for the operation (e.g., no longer fully active).
- Called too frequently within a short time, triggering browser rate limits.
- The `state` object cannot be structured-cloned, throwing `DataCloneError`.
- The browser cannot execute the operation due to session history limits or internal conditions.

Do not swallow errors silently. Log technical errors appropriately, while avoiding logging URLs containing tokens or state holding personal data.

## 4. `replaceState()`: Updating the Current Entry

`replaceState()` shares a similar signature with `pushState()`:

```javascript
history.replaceState(state, "", url);
```

It replaces the state and optionally updates the URL of the **current entry**, without creating a new entry.

Example when normalizing the initial URL:

```javascript
const canonicalUrl = new URL(location.href);
canonicalUrl.searchParams.delete("tracking");

history.replaceState(
  { page: "home" },
  "",
  canonicalUrl
);
```

Another example: a user selects a product filter. If changing the filter merely refines the current view and you do not want Back to step through every filter choice, `replaceState()` may be appropriate. If each filter change is a step the user expects to revisit, `pushState()` fits better.

| Scenario | Typically Used |
| --- | --- |
| Opening a new page/route in an SPA | `pushState()` |
| Updating a filter without creating a separate entry | `replaceState()` |
| Normalizing URLs or attaching state to the initial entry | `replaceState()` |
| Recording steps in a user flow needing Back/Forward | `pushState()` |
| Navigating to a different document | Links, appropriate Navigation APIs, `location.assign()` |

`replaceState()` is also bound by the same-origin URL restriction and requires a structured-cloneable state.

## 5. `popstate`: Reacting When Users Navigate Back/Forward

The `popstate` event fires when the active history entry changes via traversal—for instance, when the user clicks Back/Forward or the app calls `history.back()`/`history.go()` and traversal succeeds to another entry. `event.state` holds a copy of the state attached to the newly activated entry.

Example:

```javascript
window.addEventListener("popstate", (event) => {
  console.log("Current URL:", location.href);
  console.log("Entry state:", event.state);

  renderRoute(location.pathname);
});
```

**Distinguishing three behaviors:**

| Action | Adds/Replaces Entry | Fires `popstate` Immediately? |
| --- | --- | --- |
| `history.pushState(...)` | Adds entry | No |
| `history.replaceState(...)` | Replaces current entry | No |
| User traverses Back/Forward to another entry | Traversal | May fire on the active document per traversal rules |

Because `pushState()` does not fire `popstate`, the application must update its UI itself after calling it. Do not wait for `popstate` to render a newly pushed route.

`popstate` is also distinct from `hashchange`. Calling `pushState()` to set a URL with a fragment does not fire `hashchange`; changing the fragment via standard hash navigation can fire `hashchange`. Pick the right mechanism and event rather than registering both and handling the same change twice.

### 5.1. `back()`, `forward()`, and `go()` Are Asynchronous

`history.back()` and `history.forward()` ask the browser to perform traversal. They do not return a Promise resolving to the destination page.

```javascript
history.back();     // Requests moving back one entry.
history.forward();  // Requests moving forward one entry.
history.go(-2);     // Requests moving back two entries.
history.go(1);      // Equivalent to forward().
history.go(0);      // Reloads the current entry per browser behavior.
```

Never write logic assuming `history.back()` finishes on the very next line. To perform work after a route changes, react via `popstate` or your application's route coordinator.

If no matching entry exists, the call may produce no change. Never use Back as a logout mechanism, privilege revocation, or guarantee that a user cannot access a previous page. On logout, the server must revoke the session/token and endpoints must check authentication status.

## 6. The State Object: What Should Be Stored in History?

`state` is structured-cloned when attached to an entry. Consequently, the object retrieved from `history.state` or `event.state` is not the exact same object reference as the original.

Example:

```javascript
const original = {
  page: "search",
  filters: { category: "books" }
};

history.pushState(original, "", "/search?category=books");

original.filters.category = "music";

// State was cloned when pushState was called.
// Do not rely on mutating original to update history.state.
console.log(history.state);
```

State is suitable for small navigation metadata that helps reconstruct the UI:

- non-sensitive route names or resource IDs;
- active tab state;
- pagination info or simple filters;
- reference keys to data the app can re-fetch;
- scroll position or small UI state, if architecture requires it.

Avoid storing:

- session IDs, access tokens, refresh tokens, passwords;
- payment details or authentication secrets;
- unnecessary sensitive personal data;
- large objects, binary blobs, or full API payloads merely to skip refetching.

Browsers may enforce state size limits and serialize state to disk for session restore. Non-cloneable data throws `DataCloneError`; oversized state may be rejected by the browser. Keep large data in app memory or appropriate storage and store only a small reference key in history.

**URLs and state serve different roles:** URLs should describe shareable, bookmarkable, or reloadable resources/states; state can store entry-specific navigation details. A page must handle direct URL visits in a new tab where `history.state` can be `null`.
## 7. Building a Secure SPA Router

A basic SPA router must synchronize three things:

1. The current URL.
2. The content displayed by the application.
3. Session history so Back/Forward work properly.

Basic flow:

```mermaid
flowchart TD
  A["User clicks internal link"] --> B{"Can it be handled in the SPA?"}
  B -->|"No"| C["Let the browser navigate normally"]
  B -->|"Yes"| D["Prevent default navigation"]
  D --> E["pushState(state, URL)"]
  E --> F["Render current route"]
  G["User clicks Back/Forward"] --> H["popstate"]
  H --> F
  I["Direct URL open / reload"] --> J["Server returns app shell"]
  J --> F
```

### 7.1. Intercept Only Appropriate Links

A router should not hijack every click. Preserve default browser behavior for:

- links opening a new tab with `target="_blank"`;
- clicks with Ctrl/Cmd/Shift/Alt or non-primary mouse buttons;
- links with the `download` attribute;
- external-origin links;
- links marked `rel="external"` if the app uses that convention;
- events already handled by another component or navigations the app does not own.

Example check logic:

```javascript
function shouldHandleLink(event, anchor) {
  if (event.defaultPrevented) return false;
  if (event.button !== 0) return false;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
    return false;
  }
  if (anchor.hasAttribute("download")) return false;
  if (anchor.target && anchor.target !== "_self") return false;
  if (anchor.relList.contains("external")) return false;

  const url = new URL(anchor.href, location.href);
  if (url.origin !== location.origin) return false;

  return true;
}
```

Once a link qualifies, the app can prevent default behavior, call `pushState()`, and render. If the URL is cross-origin, let the browser perform standard navigation or route it through an explicitly designed external navigation flow.

### 7.2. Never Turn URLs into HTML

Routes may contain user-controlled parameters, such as `/search?q=...` or `/users/:id`. Never insert raw route strings into `innerHTML`:

```javascript
// Insecure: query may contain markup/script.
result.innerHTML = new URLSearchParams(location.search).get("q");
```

Use safe DOM APIs and type-check data:

```javascript
const query = new URLSearchParams(location.search).get("q") ?? "";
result.textContent = query;
```

If rich HTML rendering is required, use a proper sanitizer, control sinks, and apply CSP and Trusted Types where supported. The History API only modifies navigation state; it does not make URL data trustworthy.

### 7.3. Handle Routes and Errors Explicitly

Never assume `pathname` always matches a valid route. A router should:

- normalize and parse URLs using `URL`, avoiding ad-hoc string concatenation;
- match routes against an explicit allowlist/pattern set;
- validate types, lengths, and formats of path parameters;
- display a 404/not-found view for invalid routes;
- load data from authenticated and authorized APIs;
- cancel or ignore stale request results when users switch routes rapidly;
- never use route data alone to grant access permissions.

An `/admin` route is merely a UI address. Users can type the URL manually or call APIs directly; the server must authenticate and authorize every administrative request.

## 8. Server Fallback: Why Reloading an SPA Route Can Return 404

After an SPA calls `pushState({}, "", "/products/42")`, the address bar shows `/products/42` even though the server may never have received a request for that path. When the user refreshes or opens that URL directly, the browser sends an HTTP request:

```http
GET /products/42 HTTP/1.1
Host: app.example.com
```

If the server only serves physical files without fallback routing, it may return `404 Not Found` even though the SPA recognizes the route. Configure the server/proxy to return the app shell for eligible SPA paths while keeping APIs, static assets, and real endpoints functioning accurately.

Conceptual routing logic:

```text
/api/*           -> API handler
/assets/*        -> static file handler
/products/*      -> app shell (index.html)
/settings/*      -> app shell (index.html)
unknown asset    -> real 404
```

Do not configure a fallback so broad that missing static asset URLs also return HTML with status 200. That corrupts caches, hides deployment errors, and can cause browsers to misinterpret content types.

For routes needing SEO or distinct responses, use server-side rendering or a server-aware routing framework. Regardless of SPA or SSR, access control for sensitive data must be enforced on the server.

## 9. The History API and Security Mechanisms

### 9.1. Same-Origin Policy Is Not Bypassed by the History API

The same-origin constraint on `pushState()` and `replaceState()` ensures a document cannot rewrite its history URL to an arbitrary origin. It does not allow a document to read another origin's DOM, cookies, or Web Storage.

For instance, `https://app.example.com` cannot call:

```javascript
history.pushState({}, "", "https://api.example.com/profile");
```

to pretend it runs on the API origin. To access the API, the app must use Fetch/XHR and obey CORS; to send users to another host, perform real navigation subject to its own policies.

### 9.2. The History API Is Not Access Control

Hiding a route by omitting links or calling `replaceState()` does not protect resources. Users can type URLs directly, invoke APIs, edit state in DevTools, or send requests outside the UI. The server must verify sessions, permissions, and business state on every endpoint.

Never store flags like `{ isAdmin: true }` in history state to grant privileges. State is client-modifiable data, not proof of authorization.

### 9.3. Keep Secrets Out of URLs and History State

URLs can appear in browser history, proxy/server logs, screenshots, clipboards, analytics, and `Referer` headers depending on Referrer Policy. Never store access tokens, recovery codes, or secrets in queries/fragments to “preserve state on Back.”

History state is not a secret vault either. Browsers can retain state across sessions and serialize it to recover tabs. Store only non-sensitive, reconstructible UI metadata.

For OAuth/OIDC flows, use protocol `state`/PKCE mechanisms and validate callbacks and redirect URIs on the server. Never confuse OAuth's `state` parameter with the `history.state` object: they are completely unrelated concepts.

### 9.4. Open Redirect Is a Target Navigation Problem

The History API accepts only same-origin URLs for `pushState()`, yet an application can still harbor open redirects in server endpoints or navigation logic:

```javascript
// Risky: next is user-controlled and may point to a phishing site.
location.assign(new URLSearchParams(location.search).get("next"));
```

Before external navigation, validate destinations against an explicit host/scheme allowlist or map internal routes from fixed identifiers. Never rely on suffix checks like `endsWith("example.com")`.

To update routes within an SPA, construct a same-origin URL with `new URL(path, location.origin)` and confirm `url.origin === location.origin` before calling `pushState()`.

### 9.5. XSS in SPAs and CSP/Trusted Types

SPAs render many views without reloading the document. XSS in any route executes with the privileges of the application's origin, reading origin-accessible data and issuing authenticated requests on the user's behalf. Creating routes with `pushState()` does not make rendered content safer.

Defenses include:

- rendering text with `textContent` where appropriate;
- avoiding dangerous sinks like `innerHTML` with untrusted strings;
- using a maintained sanitizer when HTML rendering is required;
- deploying strict CSP, preferring nonces/hashes for inline scripts when needed;
- using `require-trusted-types-for 'script'` and Trusted Types policies where supported;
- treating URL, state, API, and `postMessage` data as untrusted input.

Example baseline headers:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

CSP must fit how scripts, styles, APIs, and iframes are actually bundled and used. `frame-ancestors` prevents clickjacking on the protected document; it is not part of the History API and does not govern route data access.

### 9.6. CSRF and Clickjacking Are Not Solved by Back/Forward

A hidden route or a replaced history entry does not stop forged requests. CSRF requires tokens or equivalent defenses, `SameSite` cookies, policy-based origin checks, and server-side authentication/authorization. Clickjacking requires CSP `frame-ancestors` or compatible headers on the protected page's response.

Logout must never rely solely on `history.replaceState()` to rewrite the URL or navigate to a login screen. The server must invalidate sessions/tokens; sensitive pages should apply appropriate caching policies; APIs must reject revoked sessions. The Back button can restore cached documents in some cases, so UIs should verify session state and never rely on URL changes to protect data.

## 10. Scroll Restoration and Navigation Experience

Browsers normally manage scroll positions during traversal. `history.scrollRestoration` has two standard values:

- `"auto"`: the browser automatically restores scroll position.
- `"manual"`: the application manages restoration itself.

Example:

```javascript
history.scrollRestoration = "manual";

window.addEventListener("popstate", () => {
  renderRoute(location.pathname);
  window.scrollTo(0, 0);
});
```

This is a simple example. If an app must restore per-entry scroll positions, store the scroll position keyed by an entry-specific key and restore it after content finishes rendering. Avoid using the URL as the sole key if the same route can have multiple entries with differing filters or states.

Do not blindly scroll to the top on every `popstate` if UX expects preserving prior scroll position. Test with long pages, virtualized lists, asynchronous content loading, and rapid Back/Forward navigation.

## 11. Lab: Building a Small Router with the History API

This lab uses built-in Node.js with no external dependencies. The server returns the same app shell for route paths so you can test both internal navigation and direct reloads.

Create `history-lab.mjs`:

```javascript
import { createServer } from "node:http";

const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>History API Lab</title>
</head>
<body>
  <h1>History API Lab</h1>
  <nav aria-label="Navigation">
    <a href="/">Home</a>
    <a href="/products">Products</a>
    <a href="/products/42">Product 42</a>
    <a href="/about">About</a>
    <a href="https://example.org/" target="_blank" rel="noopener">External site</a>
  </nav>

  <main id="app" aria-live="polite"></main>
  <p>
    <button id="back" type="button">Back</button>
    <button id="forward" type="button">Forward</button>
    <button id="replace" type="button">Replace state</button>
  </p>
  <pre id="debug"></pre>

  <script>
    const app = document.querySelector("#app");
    const debug = document.querySelector("#debug");

    function render() {
      const path = location.pathname;
      let title;

      if (path === "/") {
        title = "Home";
      } else if (path === "/products") {
        title = "Product list";
      } else if (path === "/products/42") {
        title = "Product 42 details";
      } else if (path === "/about") {
        title = "About";
      } else {
        title = "Route not found";
      }

      // Content is plain text; do not interpret pathname as HTML.
      app.textContent = title;
      debug.textContent = JSON.stringify({
        pathname: location.pathname,
        state: history.state,
        length: history.length
      }, null, 2);
    }

    document.addEventListener("click", event => {
      const anchor = event.target.closest("a");
      if (!anchor) return;
      if (event.defaultPrevented || event.button !== 0) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (anchor.hasAttribute("download")) return;
      if (anchor.target && anchor.target !== "_self") return;
      if (anchor.relList.contains("external")) return;

      const url = new URL(anchor.href, location.href);
      if (url.origin !== location.origin) return;

      event.preventDefault();
      history.pushState(
        { path: url.pathname, changedAt: Date.now() },
        "",
        url
      );
      render();
    });

    window.addEventListener("popstate", event => {
      console.log("popstate:", event.state);
      render();
    });

    document.querySelector("#back").addEventListener("click", () => {
      history.back();
    });

    document.querySelector("#forward").addEventListener("click", () => {
      history.forward();
    });

    document.querySelector("#replace").addEventListener("click", () => {
      history.replaceState(
        { path: location.pathname, replacedAt: Date.now() },
        "",
        location.href
      );
      render();
    });

    // Attach state to the initial entry if missing.
    if (history.state === null) {
      history.replaceState({ path: location.pathname }, "", location.href);
    }

    render();
  </script>
</body>
</html>`;

createServer((req, res) => {
  if (req.url?.startsWith("/favicon.ico")) {
    res.writeHead(204);
    return res.end();
  }

  // Lab returns the app shell for SPA routes so deep-link reloads work.
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(3000, () => {
  console.log("History API Lab: http://localhost:3000");
});
```

Start the server:

```bash
node history-lab.mjs
```

Open `http://localhost:3000` in a browser and open DevTools → Console/Network.

### 11.1. Observation Steps

1. Click **Products**. The URL updates to `/products` and content updates without loading a new document.
2. Click **Product 42**. The URL updates to `/products/42` and adds a history entry.
3. Click **Back** or the browser's Back button. `popstate` fires and the UI re-renders for the current pathname.
4. Click **Forward** to return to the next entry.
5. Click **Replace state** several times. The current entry's state updates while the entry count does not increase due to the replace operation.
6. Click **External site**. Because the link has a different target and origin, the router does not intercept it; the browser handles navigation normally.
7. While at `/products/42`, press Refresh. The server returns the app shell so the route renders again. Without the server fallback, a direct request would return 404.
8. Open `http://localhost:3000/products/42` in a new tab. `history.state` starts as `null`; the app must still render the route from the URL.

### 11.2. Controlled Error Tests

In the lab Console, try:

```javascript
history.pushState({}, "", "https://example.org/outside");
```

Expected result: the browser throws `SecurityError` because the URL is cross-origin.

Next:

```javascript
history.pushState({ page: "test" }, "", "/test");
console.log(history.state);
```

The URL updates and state attaches to the entry; the document does not reload. Then press Back to observe `popstate`.

Try:

```javascript
history.replaceState({ page: "replaced" }, "", "/test-replaced");
console.log(history.state);
```

The current entry is updated without adding a new entry.

Finally, pass a non-structured-cloneable object into state:

```javascript
history.pushState({ callback() {} }, "", "/bad-state");
```

Functions cannot be structured-cloned, so the call fails with `DataCloneError` in compliant browsers.

**Ending the lab:** stop Node with Ctrl+C. Never place real tokens, cookies, passwords, or user data in URLs or state.

## 12. Common Misconceptions

**“`pushState()` navigates and loads a new page.”** False. It adds a history entry and can update the URL, while the current document continues running.

**“`pushState()` can change origins because the address bar URL changed.”** False. The URL must be same-origin with the current document; the API does not permit spoofing another origin.

**“`pushState()` fires `popstate`.”** False. `popstate` is tied to traversing to another entry; after push/replace, the app renders itself.

**“`replaceState()` is the same as `pushState()`.”** False. Replace updates the current entry; push appends a new entry.

**“`history.state` is trustworthy because the app created it.”** False. Client state can be missing, stale, or modified; never use it to grant privileges.

**“Hiding the admin route protects the API.”** False. Users can invoke endpoints directly; the server must authorize every request.

**“URL routes cannot cause XSS because they are just paths.”** False. Queries, fragments, and path parameters remain untrusted data if fed into the DOM or dangerous sinks.

**“Pressing Back after logout guarantees private data disappears.”** False. Documents can be restored from cache; sessions must be revoked server-side and UIs must check auth state.

**“`history.length` tells you whether the user can navigate back to your app's page.”** False. It exposes neither the list of entries nor the trustworthy origin of prior entries.

**“Using `replaceState` to stop users from going back is a security control.”** False. It only modifies the current entry; it does not replace session controls, authorization, or caching policies.

## 13. Checklist for Using the History API in Production

Before shipping an SPA router, verify:

1. **Same-origin URLs:** every URL passed to `pushState()/replaceState()` is parsed via `URL` and checked for origin.
2. **URL as source of truth for routing:** the app renders properly on direct opens, refreshes, or session restores when `history.state` is absent.
3. **Back/Forward:** `popstate` renders the proper route; never wait on `popstate` after `pushState()`.
4. **Link interception:** never break Ctrl/Cmd-clicks, middle-clicks, targets, downloads, or external navigations.
5. **Server fallback:** SPA routes return the app shell correctly; APIs and static assets return their own responses; missing asset paths still yield 404.
6. **Minimal state:** store only small, structured-cloneable UI metadata; never store tokens or secrets.
7. **XSS:** treat path/query/hash/state data as untrusted input; use safe DOM APIs, CSP, and Trusted Types where appropriate.
8. **Open redirects:** validate external navigation targets against an allowlist; never trust client-sent `next` URLs.
9. **Authorization:** server validates sessions and permissions on every API; the router is not a security boundary.
10. **Logout/caching:** revoke sessions server-side, handle sensitive data caching, and test Back/Forward/BFCache.
11. **Scrolling and accessibility:** manage focus, page titles, route announcements, scroll restoration, and keyboard navigation.
12. **Browser testing:** test refreshes, deep links, rapid Back/Forward, new tabs, session restore, and target browsers.

### Self-Check Questions

**Question 1.** Does `pushState({page:"a"}, "", "/a")` load the `/a` document from the server?  
**Answer:** No. It updates session history and the URL; the app must render the route. Only on refresh or direct URL open does the browser send a request to the server.

**Question 2.** Can an app at `https://app.example.com` call `pushState({}, "", "https://api.example.com")`?  
**Answer:** No. The URL is cross-origin, so the operation is rejected.

**Question 3.** Why doesn't `popstate` fire after `pushState()`?  
**Answer:** Because push creates an entry; `popstate` reacts when traversal activates another entry.

**Question 4.** How does `replaceState()` differ from `pushState()`?  
**Answer:** Replace modifies the current entry; push adds a new entry.

**Question 5.** Can you store an access token in `history.state` to stay logged in on Back?  
**Answer:** No. History state is not secret storage; sessions must be managed securely on the server and via appropriate cookies/storage.

**Question 6.** The `/admin` route has no links in the UI. Does that stop users from calling admin APIs?  
**Answer:** No. APIs must authenticate and authorize independently of the router.

## 14. Core Takeaways

The History API manages a **browsing context's session history**: `pushState()` appends an entry, `replaceState()` modifies the current entry, and `popstate` lets apps react to Back/Forward traversal. Passed URLs must be same-origin; push/replace operations neither fetch new documents nor automatically fire `popstate`.

A secure router keeps URL, UI, and server fallbacks synchronized; treats route values as untrusted data; keeps secrets out of URLs and state; and leaves authentication, authorization, and CSRF protection to the server. **The History API improves navigation and SPA UX—it creates no new security boundary and replaces neither browser nor server defenses.**

### References

- [MDN — History API](https://developer.mozilla.org/en-US/docs/Web/API/History_API).
- [MDN — Working with the History API](https://developer.mozilla.org/en-US/docs/Web/API/History_API/Working_with_the_History_API).
- [MDN — History.pushState()](https://developer.mozilla.org/en-US/docs/Web/API/History/pushState).
- [MDN — History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState).
- [MDN — popstate event](https://developer.mozilla.org/en-US/docs/Web/API/Window/popstate_event).
- [HTML Standard — Session history and navigation](https://html.spec.whatwg.org/multipage/nav-history-apis.html).
