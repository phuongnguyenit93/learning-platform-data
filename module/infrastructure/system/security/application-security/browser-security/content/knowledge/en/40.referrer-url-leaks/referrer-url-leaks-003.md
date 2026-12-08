# URLs in History

> **Chapter:** Referrer and URL Leaks  
> **Topic:** URLs in History  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, and security headers, and verifying actual behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Analyze which URLs are stored in browser history and which components are sent to the server.
2. Distinguish the risks of paths, query strings, and fragments.
3. Identify sensitive data that can leak via history, autocomplete, bookmarks, browser sync, logs, and Referer.
4. Explain the limitations of `history.replaceState()` and `location.replace()`.
5. Design verification, password reset, and invitation links without exposing long-lived credentials in URLs.
6. Use Referrer-Policy, `referrerpolicy`, `rel="noreferrer"`, and Cache-Control to reduce leaks.
7. Clean URLs after handling callbacks while preserving proper navigation state.
8. Test URL/history leakage using a local lab with synthetic data.

## 1. Why Are URLs in History a Privacy Issue?

Browser history stores pages the user has visited to support Back, Forward, tab restoration, and navigation suggestions. A URL often contains a path, query string, and fragment. If an application puts sensitive information into a URL, that information can persist far longer than the request itself requires.

For example, a URL might contain:

- Search keywords or text the user just entered.
- Email addresses, phone numbers, customer IDs, or record IDs.
- Password reset tokens, magic-link tokens, or invitation codes.
- Authorization codes, `state`, or authentication parameters in callbacks.
- Session identifiers, access tokens, or campaign tracking identifiers.

URLs can appear in the address bar, browser history, autocomplete suggestions, bookmarks, clipboard copies, screenshots, browser sync, extensions, and logs across multiple infrastructure layers. Some data can also be sent to destinations via Referer.

Not every URL is synced or stored permanently in the same way. The browser, account settings, private browsing, extensions, and device policies determine exact behavior. Secure design must assume that URLs can be saved, copied, or observed by multiple components outside the application.

## 2. How Do Paths, Queries, and Fragments Differ?

A URL has the general form:

```text
https://app.example.test/account/reset?token=opaque-value&lang=vi#confirm
        scheme   host             path       query                 fragment
```

| Component | Example | Sent in HTTP request? | Can appear in history? |
|---|---|---:|---:|
| Scheme/host | https://app.example.test | Used to determine connection target | Yes |
| Path | /account/reset | Yes | Yes |
| Query | ?token=opaque-value&lang=vi | Yes, in request target | Yes |
| Fragment | #confirm | Not sent in HTTP request | Yes |

### 2.1. Query Strings

Query strings are sent by the browser along with the request target to the server. As a result, queries can appear in the access logs of web servers, reverse proxies, CDNs, WAFs, APMs, and analytics systems if those layers record full URLs.

Example:

```http
GET /account/reset?token=demo-reset-token HTTP/1.1
Host: app.example.test
```

Even when the response sets `Cache-Control: no-store`, the request URL has already been sent and may have been logged. `no-store` controls caching; it does not erase requests from logs or browser history.

### 2.2. Fragments

A fragment starts with `#`. Browsers do not send fragments in HTTP requests to the server. However, the fragment is still stored in URL history, and JavaScript on the same page can read it via `location.hash` or `location.href`.

Fragments can also leak through:

- First-party or third-party scripts running in the page.
- Extensions with permission to read URLs/tabs.
- Browser history, bookmarks, clipboard, and screenshots.
- JavaScript telemetry if the application sends the entire `location.href`.

Some older flows put access tokens in the fragment to avoid sending tokens in HTTP requests. That approach still leaves the token in client-side URLs and risks being read by scripts on the same page. For new applications, do not use the implicit flow to put access tokens in fragments; prefer Authorization Code Flow with PKCE and appropriate token handling.

### 2.3. User Information and Data in Paths

Do not place passwords or credentials in URL userinfo such as `https://user:password@example.test/`; browsers may strip or handle them inconsistently, and the URL can still be copied or logged.

Paths can also be sensitive. For example, `/patients/12345/diagnosis` can reveal personal information via logs, history, or Referer even without a query string. Use opaque identifiers where appropriate and avoid putting sensitive data directly into paths.

## 3. What Does Browser History Store?

Browser history typically stores the URLs of navigation entries. A URL can include the path, query, and fragment. The History API also allows applications to create or modify entries within the same document.

Common APIs:

| API | Behavior | Effect on history |
|---|---|---|
| `history.pushState(state, title, url)` | Creates a new history entry within the same origin without loading a new document | Keeps the new URL as the current entry |
| `history.replaceState(state, title, url)` | Replaces the URL/state of the current entry without loading a new document | Replaces the current entry |
| `history.back()` / `history.forward()` | Navigates through adjacent previous/next entries | Moves the current position in history |
| `location.assign(url)` | Navigates to a new URL | Adds a normal navigation entry |
| `location.replace(url)` | Navigates to a new URL and replaces the current entry | Does not keep the current entry as a separate Back step |

URLs passed to `pushState()` or `replaceState()` must be same-origin with the document. These APIs do not send network requests when merely updating the URL in history; they are not mechanisms for deleting server logs.

### 3.1. History Can Persist After the App Session Ends

Users may:

- Reopen a page from history hours or days later.
- Restore tabs after a browser crash or restart.
- Sync history across devices if browser sync is enabled.
- Share URLs via bookmarks, clipboard, or chat applications.
- Use browser autocomplete to suggest previously visited URLs.

Private browsing generally does not save history to the regular profile after closing the private session, but while the private window remains open, the URL still appears in the address bar and can be observed by websites, enabled extensions, or device software. Do not treat private mode as protection for URLs containing secrets.

### 3.2. Back/Forward Cache Is Not Browser History

Back/Forward Cache (bfcache) can hold a snapshot of a document for fast restoration when the user navigates back. This is a different mechanism from the history URL list. A page restored from bfcache may retain previous JavaScript and DOM state; applications must handle lifecycle events such as `pageshow` and `event.persisted` when dealing with sensitive data.

Do not use `replaceState()` assuming that snapshots or all copies of data have vanished. If a page displays secrets in the DOM or JavaScript memory, manage the page lifecycle properly and avoid holding unnecessary sensitive data.

## 4. Where URLs Can Leak

### 4.1. Browser History, Autocomplete, and Sync

URLs can appear in history lists, suggestion bars, recently closed tabs, bookmarks, or browser account sync data. Other users with access to the profile or shared device may see those URLs.

Mitigations:

- Do not put passwords, bearer tokens, or long-lived secrets in URLs.
- Use random, one-time, short-lived tokens for necessary links.
- After processing a token, switch to a clean URL.
- Instruct users to log out and lock profiles on shared devices.
- Do not assume clearing the current URL removes synced or copied entries.

### 4.2. Servers, Proxies, CDNs, and Observability

Query strings are normally part of the request target. Much infrastructure records method, path, query, status, and request ID. Tokens can be copied into:

- Web server access logs.
- Reverse proxy, load balancer, and CDN logs.
- WAF/security events.
- APM traces, error reports, and distributed tracing.
- Analytics or logs generated by application middleware.

Configure log redaction by parameter name and route. For callback or reset routes, it is best not to record sensitive queries in the first place; if infrastructure forces URL logging, configure redaction before logs are stored or forwarded. Do not rely on deleting the URL in the browser to clean up already-generated logs.

### 4.3. Referer

When a page navigates or loads resources from another destination, the browser may send the `Referer` header. This header can disclose the source URL depending on Referrer-Policy and element-level policies.

Under the common modern default `strict-origin-when-cross-origin`, same-origin requests can carry the full URL, cross-origin requests typically carry only the origin, and HTTPS-to-HTTP downgrades send no referrer. However, the policy can be altered via response headers, HTML tags, or individual requests. Configure it explicitly rather than relying on defaults.

In particular, avoid letting a callback page with an authorization code or reset token in its query load third-party analytics, pixels, fonts, images, or scripts before processing finishes.

### 4.4. Scripts, Analytics, and Extensions

JavaScript can read `location.href`, `location.search`, and `location.hash`. An analytics snippet that inadvertently sends the full URL will transmit queries and fragments to the vendor. Tag managers, chat widgets, and extensions with tab permissions can observe the URL.

Do not send `location.href` verbatim to telemetry. Build events using an allowlist, keeping only normalized paths and non-sensitive parameters. Avoid loading third-party scripts on authentication, password reset, or callback pages.

### 4.5. Clipboard, Screenshots, and Link Sharing

Users may copy URLs into emails, tickets, chats, or documents. Links containing tokens can remain in those systems even after the token expires. Screenshots or screen recordings can also capture the address bar.

Designing one-time tokens with short TTLs reduces the exploitation window, but does not prevent a token from being copied. When a link leak is detected, revoke the token on the server and issue a new link.

## 5. Data That Should Not Be Placed in URLs

Avoid placing directly:

- Passwords, PINs, API keys, access tokens, or refresh tokens.
- Session IDs or credentials used for long-term authentication.
- Emails, phone numbers, addresses, medical record IDs, or financial information when not needed.
- Sensitive search queries or user-entered data.
- Single-use secrets for password resets, except in controlled token link designs with short TTLs and proper consumption workflows.

Some authorization protocols require passing an authorization code or state in the callback URL depending on response mode. In those cases, minimize exposure duration and surface: one-time/short-lived codes, verified state, PKCE, no third-party resources loaded on the callback, log redaction, and transitioning to a clean URL immediately after handling.

### 5.1. URL Encoding Is Not Security Encryption

Percent-encoding (`%2F`, `%3D`, `%40`) merely represents characters according to URL syntax; Base64/Base64URL is likewise only encoding. Anyone with the URL can decode the value. Do not use encoding to hide tokens, passwords, or personal data.

Moving data from the query to a POST body keeps it out of the address bar/history and Referer, but the body can still be written into application logs, APM, or proxies if misconfigured. POST does not automatically make data secret; TLS, log redaction, authorization, and proper retention are still required.

## 6. Cleaning URLs with the History API

After the application reads and processes the required parameters, it can replace the current URL to strip sensitive queries or fragments. In an SPA, `history.replaceState()` replaces the current history entry's URL without reloading the document.

Example removing `code`, `state`, and the fragment after callback processing:

```js
function removeAuthParametersFromCurrentUrl() {
  const url = new URL(window.location.href);
  url.searchParams.delete('code');
  url.searchParams.delete('state');
  url.hash = '';

  const cleanUrl = url.pathname + url.search + url.hash;
  history.replaceState(history.state, '', cleanUrl);
}

// Call only after the callback has been verified and processed.
removeAuthParametersFromCurrentUrl();
```

Preserve non-sensitive query parameters if the application needs them. It is safer to use an allowlist of permitted parameters rather than deleting only a few known names when a callback might receive unexpected parameters.

### 6.1. replaceState Does Not Delete Every Copy

`replaceState()` updates only the current entry in the document's session history. It does not:

- Delete the request URL that already reached the server or already-written access logs.
- Remove URLs from earlier history entries or other tabs.
- Recall links sent via email/chat or copied elsewhere.
- Guarantee browser sync has not already synced the old URL.
- Erase data already read by scripts, extensions, or analytics.
- Invalidate a token already captured by an attacker.

Therefore, URL cleaning is a step to shorten exposure duration, not a substitute for short-lived tokens, one-time use, log redaction, and revocation.

### 6.2. pushState and replaceState Are Different

`pushState()` creates an additional entry. If used to append a URL after a token URL, the user can still return to the previous entry using Back. `replaceState()` replaces the current entry, making it more appropriate for removing sensitive parameters from the displayed entry.

Do not create new history entries containing tokens just to make the URL readable. If UI state needs to be stored, place non-sensitive data in history state or application state rather than stuffing credentials into the URL.

### 6.3. location.replace

If a clean document needs to be loaded from the server, you can use:

```js
window.location.replace('/account/reset/complete');
```

`location.replace()` navigates to a new URL and replaces the current history entry. However, the initial request containing the token has already been sent to the server and may have appeared in logs. Clean redirects also do not erase the original link sitting in emails or clipboards.

For server-side callbacks, a common pattern is to verify state, exchange the code for tokens, create a server-side session, and return an HTTP 303 redirect to a clean URL. Do not return callback HTML containing the code to analytics or third-party assets.

## 7. Designing Password Reset, Magic Links, and Invitations

These links typically require a bearer token to prove the opener is authorized to perform the action. If a token appears in the URL, treat the URL as sensitive data throughout its lifecycle.

### 7.1. Safe Link Tokens

- Generate tokens using a CSPRNG with sufficient entropy.
- Store only token hashes on the server if the architecture allows; compare securely.
- Bind the token to the exact user, purpose, transaction, and expiration time.
- Limit lifetime and allow single use only.
- Do not embed PII or account information in readable form within the token.
- Redact the token parameter from proxies, application logs, analytics, and tracing.
- After validating the link, transition the browser to a clean URL.
- Revoke the token upon completion, expiration, or when the user requests a new link.

### 7.2. Do Not Consume Tokens on GET Alone

Email security scanners, preview bots, or browser prefetching may automatically open links to check safety. If a GET request immediately changes the password, accepts an invitation, or consumes a magic link, the scanner may inadvertently perform the action on the user's behalf.

For sensitive actions, GET should display a confirmation step or set up a temporary transaction; state-changing actions should happen via POST after explicit user interaction. The server must still verify the token, CSRF/transaction binding, and permissions before committing.

A password reset model can look like:

1. User opens the GET link with a random, short-lived token.
2. Server verifies the token is valid without changing the password yet; creates a temporary reset transaction bound to the browser via an HttpOnly, Secure, and appropriate SameSite cookie.
3. Server returns a redirect to a clean URL with no-store/no-referrer headers.
4. The clean page renders the password entry form; does not load analytics or third-party scripts.
5. Browser submits POST with the reset transaction and CSRF protection.
6. Server consumes the token once, updates the password transactionally, and revokes appropriate sessions.

Details should be tailored to your threat model. If GET alone marks the token as used, scanners can invalidate the real user's link. If the token is injected into JavaScript or the DOM, XSS can still steal it before the URL is cleaned.

### 7.3. OAuth/OIDC Callback

The Authorization Code Flow can return `code` and `state` in the query string. Reduce risk by:

- Using Authorization Code Flow with PKCE for public clients.
- Verifying state bound to the browser transaction before processing the code.
- Binding the redirect URI and issuer to registered configurations.
- Exchanging the code immediately on the backend/BFF if the architecture supports it; the code must be one-time and short-lived.
- Not loading third-party resources on the callback page.
- Redacting callback queries from logs.
- Redirecting to a clean URL after session creation, or calling `replaceState()` if handled entirely in an SPA.

State is not an authentication token and does not replace PKCE or ID token validation. Cleaning the URL also does not replace callback validation.

## 8. Referrer-Policy and Safe Links

### 8.1. Referrer-Policy Response Header

For pages with sensitive URLs, you can set:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` instructs the browser not to send Referer from that document in subsequent requests. `Cache-Control: no-store` instructs browsers and intermediaries not to store the response in HTTP caches; it does not delete URLs from history or request logs.

For ordinary pages, `strict-origin-when-cross-origin` is generally a good balance: full URL for same-origin, origin only for secure cross-origin, and suppressed on downgrade. Pages with callback codes, reset tokens, or sensitive data should consider stricter policies.

### 8.2. Per-Element Control

Links can specify their own policy:

```html
<a href="https://partner.example.test/" referrerpolicy="no-referrer">
  Open partner without sending referrer
</a>

<a href="https://partner.example.test/" rel="noreferrer">
  Open partner with noreferrer
</a>
```

`rel="noreferrer"` suppresses Referer and in modern browsers also implies `noopener` behavior. Use `noopener` separately when opening a new tab with `target="_blank"` to prevent the destination page from accessing `window.opener`; if both are needed, you can write `rel="noopener noreferrer"` explicitly.

The `referrerpolicy` attribute can also be used on images, scripts, iframes, and supported elements. For callback pages, it is best not to load third-party resources at all; referrer policies only reduce sent information and do not prevent running scripts from reading the URL.

### 8.3. Avoiding Sensitive URLs in Analytics

Do not send `location.href` or the entire query string verbatim to analytics. Construct a normalized URL:

```js
function analyticsPagePath() {
  const url = new URL(location.href);
  const allowed = new Set(['page', 'category']);
  const safeQuery = new URLSearchParams();

  for (const [name, value] of url.searchParams) {
    if (allowed.has(name)) {
      safeQuery.append(name, value);
    }
  }

  const query = safeQuery.toString();
  return url.pathname + (query ? '?' + query : '');
}

sendAnalytics({
  page: analyticsPagePath(),
});
```

Allowlists must be based on actual schemas; do not assume a parameter is safe just because its name does not contain the word token. Ideally, analytics should receive a route name or page ID rather than an arbitrary URL.

## 9. Log Redaction, Caching, and Callback Pages

### 9.1. Redact at the Source

If URLs can contain credentials, configure redaction at every layer that receives requests:

- Reverse proxy/CDN: drop or mask sensitive query parameters per route.
- Web server: log only normalized paths or redacted queries.
- Application middleware: do not log raw request URLs on authentication routes.
- APM/tracing: filter URL attributes and span tags before export.
- Analytics: use page IDs/route names and parameter allowlists.

Redaction must happen before data enters centralized logging systems. Deleting logs later may not remove copies, exports, or backups already created.

### 9.2. Minimal Callback Pages

Pages handling tokens or authorization codes should:

- Return `Cache-Control: no-store`.
- Return `Referrer-Policy: no-referrer`.
- Use a strict CSP and load no third-party scripts.
- Not embed analytics, tag managers, chat widgets, or pixels.
- Not render tokens/codes into the DOM or error messages.
- Redirect or replace the URL to a clean route after processing.
- Not include query strings in error reporting.

Example response headers:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'none'; script-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
```

Adjust CSP according to actual resources. If the callback needs no scripts, you can omit script-src completely, process on the server, and redirect immediately.

## 10. Practice: URL History and Referer with Node.js

The lab runs entirely on localhost and uses only the synthetic token `DEMO-RESET-TOKEN-NOT-REAL`. The goal is to observe:

- Query strings are sent to the server and can appear in logs.
- Queries/fragments appear in the address bar and history entries.
- `pushState()` creates a new entry while `replaceState()` replaces the current entry.
- Same-origin links can send a Referer containing the source URL.
- `referrerpolicy="no-referrer"` prevents sending Referer for a specific link.
- `location.replace()` navigates to a clean URL and replaces the current entry.

The lab makes no calls to third-party sites, uses no real tokens, and sends no data off the local machine.

### Step 1 — Create `url-history-lab.cjs`

```js
const http = require('node:http');

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>URL history lab</title></head><body>',
  '<h1>URL history lab</h1>',
  '<p>Use synthetic data only. Do not enter real tokens or personal information.</p>',
  '<p><a href="/history-lab?reset_token=DEMO-RESET-TOKEN-NOT-REAL">',
  'Open demo URL with synthetic token query</a></p>',
  '</body></html>',
].join('\n');

const historyPage = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>History entry demo</title></head><body>',
  '<h1>History entry demo</h1>',
  '<p id="current-url"></p>',
  '<p id="fragment"></p>',
  '<button id="inspect" type="button">Inspect current URL</button>',
  '<button id="push" type="button">Push demo token and fragment</button>',
  '<button id="clean" type="button">Replace current entry with clean URL</button>',
  '<button id="navigate-clean" type="button">location.replace to clean page</button>',
  '<button id="back" type="button">History back</button>',
  '<h2>Referer test (same origin)</h2>',
  '<p><a href="/destination">Navigate and send normal Referer policy</a></p>',
  '<p><a href="/destination" referrerpolicy="no-referrer">',
  'Navigate without Referer</a></p>',
  '<p><a href="/destination" rel="noreferrer">Navigate with rel=noreferrer</a></p>',
  '<pre id="output"></pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  "const output = document.querySelector('#output');",
  "const currentUrl = document.querySelector('#current-url');",
  "const fragment = document.querySelector('#fragment');",
  'function inspect() {',
  '  currentUrl.textContent = "Current URL: " + location.href;',
  '  fragment.textContent = "Fragment: " + (location.hash || "(none)");',
  '  output.textContent = "document.referrer: " + (document.referrer || "(empty)");',
  '}',
  "document.querySelector('#inspect').addEventListener('click', inspect);",
  "document.querySelector('#push').addEventListener('click', () => {",
  '  const url = new URL(location.href);',
  '  url.searchParams.set("demo_token", "DEMO-ONLY-NOT-A-CREDENTIAL");',
  '  url.hash = "demo-fragment";',
  '  history.pushState({ demo: true }, "", url.pathname + url.search + url.hash);',
  '  inspect();',
  '});',
  "document.querySelector('#clean').addEventListener('click', () => {",
  '  const url = new URL(location.href);',
  '  url.searchParams.delete("reset_token");',
  '  url.searchParams.delete("demo_token");',
  '  url.hash = "";',
  '  history.replaceState(history.state, "", url.pathname + url.search + url.hash);',
  '  inspect();',
  '  output.textContent += "\\nreplaceState changed only the current history entry; earlier entries may remain.";',
  '});',
  "document.querySelector('#navigate-clean').addEventListener('click', () => {",
  '  location.replace("/clean");',
  '});',
  "document.querySelector('#back').addEventListener('click', () => history.back());",
  'inspect();',
].join('\n');

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character]);
}

function sendHtml(res, status, html) {
  res.writeHead(status, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'strict-origin-when-cross-origin',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
    'X-Content-Type-Options': 'nosniff',
  });
  res.end(html);
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method !== 'GET') {
    res.writeHead(405, { 'Content-Type': 'text/plain; charset=utf-8' });
    return res.end('Method not allowed');
  }

  if (url.pathname === '/history-lab') {
    // Synthetic-only log to demonstrate that query reaches the server.
    console.log('[LAB] request target:', req.url);
    return sendHtml(res, 200, historyPage);
  }

  if (url.pathname === '/destination') {
    const referer = req.headers.referer || '(no Referer header)';
    console.log('[LAB] destination Referer:', referer);
    return sendHtml(res, 200, [
      '<!doctype html><html lang="en"><meta charset="utf-8">',
      '<meta name="viewport" content="width=device-width, initial-scale=1">',
      '<title>Destination</title><body><h1>Destination</h1>',
      '<p>Received Referer:</p><pre>',
      escapeHtml(referer),
      '</pre><p><a href="/">Return to lab</a></p></body></html>',
    ].join(''));
  }

  if (url.pathname === '/app.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
      'Referrer-Policy': 'strict-origin-when-cross-origin',
      'X-Content-Type-Options': 'nosniff',
    });
    return res.end(appJs);
  }

  if (url.pathname === '/clean') {
    return sendHtml(res, 200, [
      '<!doctype html><html lang="en"><meta charset="utf-8">',
      '<title>Clean URL</title><body><h1>Clean URL</h1>',
      '<p>Navigated to a URL without the demo token query.</p>',
      '<a href="/">Return to lab</a></body></html>',
    ].join(''));
  }

  if (url.pathname === '/') {
    return sendHtml(res, 200, page);
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the Lab

```sh
node url-history-lab.cjs
```

Open http://localhost:3000. If port 3000 is already in use, change the port in `server.listen()` and the base URL used to construct the URL object.

### Step 3 — Observe Queries in Requests and History

1. Click **Open demo URL with synthetic token query**.
2. Observe the address bar showing the `reset_token` parameter.
3. Check the terminal: the server logs the request target containing the query string. This illustrates why sensitive URLs can appear in access logs.
4. Click **Inspect current URL** to view the current URL.
5. Click **Push demo token and fragment**; the URL acquires a new query and fragment, but no new document request occurs because of `pushState()`.
6. Open browser history or use Back to observe the entries created.

### Step 4 — Compare replaceState and location.replace

1. On the entry containing the demo token query, click **Replace current entry with clean URL**.
2. The current URL loses `reset_token`, `demo_token`, and the fragment.
3. Click Back to see that the earlier entry may still exist.
4. Reopen the demo URL and click **location.replace to clean page**.
5. The page loads at `/clean` and replaces the current entry; the original request URL still reached the server.

### Step 5 — Observe Referer

1. Reopen the demo URL with the query.
2. Click **Navigate and send normal Referer policy**.
3. The same-origin destination displays Referer; the terminal also logs the received header.
4. Go back and click **Navigate without Referer** or the `rel=noreferrer` link.
5. The destination should display `(no Referer header)`.

The lab navigates only between localhost routes. Do not use real data and do not test these links against external websites.

## 11. Checklist for Protecting URLs and Browser History

- [ ] Do not put passwords, session IDs, access tokens, or refresh tokens in URLs.
- [ ] Queries/fragments are reviewed before being included in paths, analytics, error reports, or telemetry.
- [ ] Link tokens are opaque, high-entropy, purpose-bound, short-TTL, and single-use.
- [ ] Reset/magic-link GET requests do not perform side effects before explicit user confirmation.
- [ ] Authentication callbacks validate state, PKCE, and issuer before handling authorization codes.
- [ ] Callback/reset pages do not load third-party scripts, pixels, analytics, or tag managers.
- [ ] The current URL is cleaned after processing sensitive parameters.
- [ ] Understand that replaceState/location.replace do not remove server logs, other history entries, or copied links.
- [ ] Referrer-Policy is explicitly configured; sensitive routes use no-referrer when appropriate.
- [ ] Links to other sites use referrerpolicy/no-referrer or rel=noreferrer if Referer is unnecessary.
- [ ] Sensitive queries are redacted at CDN, proxy, web server, middleware, APM, and analytics layers.
- [ ] Callback/reset responses use Cache-Control: no-store.
- [ ] Redirect destinations are allowlisted; arbitrary return URLs from queries or fragments are not trusted.
- [ ] Do not assume URL fragments are safe merely because browsers do not send them in HTTP requests.
- [ ] Browser history, autocomplete, sync, bookmarks, and shared devices are included in the threat model.
- [ ] Leaked tokens have a revocation and replacement-token issuance process.
- [ ] Labs use synthetic data only and do not navigate to third-party domains.

## 12. Self-Check Questions

**1.** Which parts of a URL does the browser send in an HTTP request?  
**Answer:** The request contains the path and query string; the fragment is not sent in the HTTP request.

**2.** If fragments are not sent to the server, why is there still risk?  
**Answer:** Fragments still appear in the address bar/history and can be read by same-page JavaScript, extensions, or telemetry.

**3.** Where else can query strings appear besides browser history?  
**Answer:** Web servers, reverse proxies, CDNs, WAFs, APMs, analytics, and Referer depending on policy.

**4.** How does `history.pushState()` differ from `history.replaceState()`?  
**Answer:** pushState creates a new entry; replaceState replaces the current entry without loading a new document.

**5.** Does `location.replace()` remove the request URL from server logs?  
**Answer:** No. The initial request already reached the server before the browser navigated to the clean URL.

**6.** Does `Cache-Control: no-store` delete URLs from history?  
**Answer:** No. This header controls HTTP caching; it does not remove browser history or logs.

**7.** Why should callback pages not load analytics?  
**Answer:** Scripts/analytics can read location.href or queries and send authorization codes/state to vendors.

**8.** What does `Referrer-Policy: no-referrer` do?  
**Answer:** It instructs the browser not to send Referer from that document in subsequent requests.

**9.** Why should reset tokens not be consumed immediately on GET?  
**Answer:** Email scanners or prefetchers can open the link automatically; a GET side effect could invalidate the token before the real user acts.

**10.** When a token in a URL is found to be leaked, is calling replaceState alone enough?  
**Answer:** No. You must revoke the token/session on the server, handle logs/copies according to policy, and issue new credentials when needed.

## Summary

URLs in browser history are part of the data-leakage surface. Queries are sent to the server and can enter logs; fragments are not sent in HTTP requests but still reside in browser-side URLs where JavaScript or extensions can read them. URLs can also persist in history, autocomplete, sync, bookmarks, clipboards, screenshots, and Referer. Do not place long-lived credentials or unnecessary personal data in URLs. For reset links and callbacks, use short-lived/one-time tokens, transaction binding, log redaction, Referrer-Policy, Cache-Control, and minimal callback pages. After processing, use replaceState or location.replace to shorten the window in which sensitive URLs appear, while remembering that these APIs do not erase request logs or copies already created.
