# Storage partitioning

> **Chapter:** Storage  
> **Lesson:** Storage partitioning — understanding embedded content data and requesting storage access in third-party contexts  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Explain storage partitioning and why browsers partition the state of third-party content.
2. Distinguish origin, site, and top-level site when determining partition keys.
3. Describe how `localStorage`, IndexedDB, Cache Storage, service workers, and cookies can be partitioned in embedded contexts.
4. Distinguish blocked third-party cookies from cookies partitioned via CHIPS.
5. Explain the purpose, conditions, and limitations of the Storage Access API.
6. Use `document.hasStorageAccess()` and `document.requestStorageAccess()` inside an iframe.
7. Combine Permissions Policy, iframe `allow`, and sandbox tokens when delegating permissions.
8. Handle user activation, permission prompts, browser heuristics, and request errors.
9. Design login/embedded content flows that do not rely by default on unpartitioned third-party storage.
10. Evaluate security, privacy, and compatibility impacts when granting unpartitioned storage access.

## 1. What is storage partitioning?

A website can embed content from another website via iframes, scripts, images, widgets, or other resources. Historically, browsers allowed third-party websites to share their stored state across multiple top-level websites. This made login flows and widgets convenient, but also allowed third parties to correlate activity from the same browser across multiple websites.

**Storage partitioning** is how browsers separate storage state by top-level context, typically combining the top-level site currently open with the origin of the embedded content. Consequently, the same third-party service embedded on two different websites can see two independent storage areas.

For example:

- `https://news.example` embeds a widget from `https://comments.vendor`.
- `https://shop.example` also embeds the widget from `https://comments.vendor`.
- Under a partitioned model, the widget on the news site and the widget on the shop site may receive two distinct storage partitions.

The widget can no longer automatically read the same third-party state simply because both pages embed the same origin.

### 1.1. Why do browsers partition storage?

Partitioning reduces the ability of a third-party service to track users by reading the same stored identifier across multiple websites. It also limits certain cross-site side effects: state created by a widget in one top-level site is not necessarily shared with that widget in another top-level site.

Main goals:

- Reduce cross-site tracking through cookies and client-side stores.
- Isolate the state of iframes and third-party resources by embedding context.
- Reduce the ability of one website to infer whether a user visited another website via shared state.
- Establish clearer boundaries between first-party contexts and embedded third-party contexts.

Exact partitioning behavior varies by browser, version, and API type. Do not assume all browsers use the exact same partition key or storage scope.

### 1.2. Before and after partitioning

```mermaid
flowchart TD
    A["Before: browser with shared third-party state"] --> B["vendor.example embedded on news.example"]
    A --> C["vendor.example embedded on shop.example"]
    B --> D["Could observe the same state"]
    C --> D
    E["After: storage partitioning"] --> F["Partition: top-level site news.example"]
    E --> G["Partition: top-level site shop.example"]
    F --> H["Separate storage for widget on news"]
    G --> I["Separate storage for widget on shop"]
    H -.->|Not automatically shared| I
```

The diagram illustrates the partitioning principle. Browsers may use more detailed keys and apply API-specific rules.

### 1.3. Storage partitioning is not the Same-Origin Policy

The Same-Origin Policy (SOP) controls whether a document can access the DOM and certain data of another origin's document. Storage partitioning controls how the browser divides storage state by context.

The two mechanisms complement each other:

- SOP answers: can this document read the DOM or storage belonging to another origin?
- Storage partitioning answers: does the same origin embedded on different top-level sites see the same state area?
- CORS answers: can JavaScript read a cross-origin response according to the server's policy?

An iframe can be same-origin with another iframe yet still receive a different partition because the top-level sites differ.

## 2. Origin, site, and top-level site

To understand partitioning, distinguish three frequently confused concepts.

### 2.1. Origin

A standard origin is formed from:

- Scheme, e.g., `https`.
- Host, e.g., `app.example.com`.
- Port, e.g., `443` or `8443`.

Examples:

| URL | Origin |
|---|---|
| `https://app.example.com` | `https://app.example.com` |
| `https://api.example.com` | `https://api.example.com` |
| `https://app.example.com:8443` | `https://app.example.com:8443` |
| `http://app.example.com` | `http://app.example.com` |

A different scheme, host, or port produces a different origin.

### 2.2. Site

In many cookie and browser privacy rules, the concept of site is based on the scheme and registrable domain (typically eTLD+1), rather than the full origin.

For example:

- `https://app.example.com` and `https://api.example.com` are different origins but typically share the schemeful site `https://example.com`.
- `http://app.example.com` and `https://app.example.com` are different schemeful sites because the schemes differ.
- `https://example.net` is a different site from `https://example.com`.

Site calculation rules involve the Public Suffix List and browser implementations. Do not manually extract the registrable domain by taking the last two hostname labels.

### 2.3. Top-level site

The **top-level site** is the site of the page occupying the top-level browsing context — typically the website the user sees in the address bar.

When `https://news.example` embeds `https://comments.vendor`, the top-level site is `https://news.example`, while the embedded document's origin is `https://comments.vendor`.

The browser may use a tuple similar to top-level site and embedded origin as the partition key for certain stores. Thus, the same `comments.vendor` embedded on `news.example` and `shop.example` can receive different storage areas.

### 2.4. Example table

| Top-level page | Embedded document | Relationship | Typical partition result |
|---|---|---|---|
| `https://news.example` | `https://comments.vendor` | Cross-site | Partitioned by news context |
| `https://shop.example` | `https://comments.vendor` | Cross-site | Different partition for shop context |
| `https://app.example.com` | `https://api.example.com` | Cross-origin yet typically same-site | Depends on API and browser |
| `https://app.example` | `https://app.example/widget` | Same-origin | Uses origin storage in the same context |

This is a conceptual model, not an exact guarantee table for every API/browser.

## 3. Types of storage that can be partitioned

Browser privacy goes beyond cookies. Many APIs can create persistent state or observable state across visits.

| API / state | Example data | Impact of partitioning |
|---|---|---|
| Cookies | Session IDs, preferences | Third-party cookies may be blocked or partitioned by top-level site |
| localStorage | Widget settings, client-side login state | Embedded origin may receive separate areas per top-level site |
| IndexedDB | Cached data, offline records | Databases may be placed inside the context's storage partition |
| Cache Storage | Application-cached responses | Caches may not be shared across top-level sites |
| Service Worker | Offline handlers, background fetch | Registrations and related storage may be subject to partitioning |
| BroadcastChannel | Tab/frame synchronization | Contexts in different partitions may not share channels |
| SharedWorker | Worker shared across documents | Sharing capability is restricted by storage key/context |
| Network state/cache | Certain caches and network state | May be partitioned to reduce cross-site tracking |

Extent and enforcement vary by browser. In particular, do not assume the Storage Access API unlocks unpartitioned access for every API in this table. The most common core API focuses on unpartitioned cookie access; extensions for other storage types depend on browser support.

### 3.1. Example of localStorage in an iframe

Suppose a widget at `https://widget.vendor` runs on two pages:

```js
// Running inside the widget iframe
localStorage.setItem('theme', 'dark');
console.log(localStorage.getItem('theme'));
```

In a partitioned storage model:

- The iframe on `https://news.example` writes to news's partition.
- The iframe on `https://shop.example` writes to shop's partition.
- The widget does not automatically read the `theme` value from the other partition.

Do not use this example to claim every browser always partitions `localStorage` under the exact same key. Verify behavior on target browsers.

### 3.2. Partitioning and eviction

Storage partitioning does not mean the browser guarantees keeping data indefinitely. Browsers can still delete data due to quotas, eviction, users clearing site data, private browsing modes, or anti-tracking policies.

Applications should treat client storage as data that can be lost:

- Sync critical state back to the server where applicable.
- Recover sessions via proper login workflows.
- Do not store long-lived secrets in storage merely because that area is partitioned.
- Do not rely on `localStorage`/IndexedDB as authorization data sources.

## 4. Third-party cookies and CHIPS

Cookies are a crucial part of embedded storage because many legacy widgets and login flows rely on third-party origin cookies.

### 4.1. SameSite=None does not guarantee cookies will be sent

A cross-site cookie is typically declared as:

```http
Set-Cookie: widget_session=abc; SameSite=None; Secure; Path=/
```

`SameSite=None; Secure` permits the cookie to participate in cross-site contexts under SameSite rules, but does not force the browser to allow third-party cookies. Browsers may block third-party cookies based on user settings or privacy policies.

Therefore, cookies may not be sent even when the `Set-Cookie` header is valid.

### 4.2. CHIPS and the Partitioned attribute

**Cookies Having Independent Partitioned State (CHIPS)** allows websites to create third-party cookies partitioned by top-level site.

Example:

```http
Set-Cookie: __Host-widget_session=opaque-id; Secure; HttpOnly; SameSite=None; Path=/; Partitioned
```

Key points:

- `Partitioned` instructs the browser to store the cookie in a separate partition.
- `Secure` is an important requirement for partitioned cookies.
- `SameSite=None` is typically needed when the cookie must be sent in cross-site iframes.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`.
- The widget's cookie in the `news.example` partition is isolated from the widget's cookie in the `shop.example` partition.

CHIPS is useful when a widget needs independent state on each embedding website, such as an embedded shopping cart, support widget, or settings for a third-party component.

### 4.3. CHIPS differs from the Storage Access API

| Mechanism | Goal |
|---|---|
| Partitioned cookie / CHIPS | Lets a third party store independent state per top-level site |
| Storage Access API | Requests an exception for an embedded document to access unpartitioned cookies under browser-permitted conditions |
| First-party cookie | Cookie used within the site's own first-party context |

If a widget only needs a separate session on each embedding website, CHIPS may be more suitable. If the provider needs to recognize the same previously created first-party session — such as an SSO login flow — the Storage Access API may be necessary.

## 5. What is the Storage Access API?

The **Storage Access API** allows a document embedded in a third-party context to request browser permission to access unpartitioned storage, most commonly the embedded origin's own first-party cookies.

For example, a user has already logged in at `https://identity.example` in a separate tab. Later, the same origin `https://identity.example` is embedded in an iframe on `https://app.example`. Due to storage partitioning or third-party cookie restrictions, the iframe may not be able to read the identity provider's first-party login cookie.

The Storage Access API provides a controlled flow for the iframe to ask the browser to allow unpartitioned cookie access. The browser may decide automatically, display a prompt, or reject based on policy, interaction history, user settings, and implementation-specific rules.

### 5.1. Two core methods

| API | Purpose |
|---|---|
| `document.hasStorageAccess()` | Checks whether the document currently has access to unpartitioned cookies |
| `document.requestStorageAccess()` | Requests the browser to grant that access |

`hasStorageAccess()` returns `Promise<boolean>`. `requestStorageAccess()` returns a Promise that resolves if access is granted or rejects if the request is denied.

This core API is not a master switch unlocking all of `localStorage`, IndexedDB, Cache Storage, and every browser state. Some browsers/versions offer extensions for other storage types; verify specific support and do not assume cookie access means all APIs are unlocked.

### 5.2. Storage Access API is not CORS

CORS allows JavaScript on one origin to read responses from another origin according to server response headers. The Storage Access API handles storage/cookie access permissions within embedded contexts.

For example:

- `Access-Control-Allow-Origin` does not automatically grant third-party cookies.
- `document.requestStorageAccess()` does not automatically grant permission to read cross-origin JSON responses.
- If an iframe needs both cookies and cross-origin API calls, the application may need the Storage Access API, CORS, credentials mode, and server-side authorization together.

### 5.3. The API only applies in an appropriate context

The common flow is a cross-site document embedded inside an iframe. If the user visits the provider's origin directly at top-level, that is a first-party context and does not need to request a third-party exception in the same way.

Do not call the API on a top-level page expecting it to grant permissions to an arbitrary iframe. Call it from the embedded document that needs access and verify browser support.

## 6. Conditions for requestStorageAccess to succeed

The Storage Access API is a controlled exception to the partitioning/blocking model for third-party storage. Therefore, browsers enforce strict conditions that may vary across implementations.

Common conditions to consider:

- The document must be in a secure context as required by the browser/API.
- The request typically requires transient user activation, such as a direct click or tap.
- The document must be in an eligible embedded context and requesting access for its own origin.
- The browser may require prior user interaction with the provider when the provider was opened in a first-party context.
- Ancestor Permissions Policy must not block the `storage-access` feature.
- If the iframe uses `sandbox`, appropriate sandbox tokens are required.
- User or browser settings must not deny access under a higher-priority policy.

There is no single compatibility rule across all browsers. Some browsers use heuristics or permission prompts; others may auto-grant in certain cases, require first-party interaction, or reject outright if third-party access is disabled.

### 6.1. User activation

Calling `requestStorageAccess()` immediately on page load or from a timer can be rejected due to lacking valid user activation.

Good design explains why cookies are needed and lets the user click an explicit button:

- "Connect signed-in account".
- "Continue with provider account".
- "Allow loading login session from identity service".

Do not call the request repeatedly, do not create prompt loops, and do not simulate clicks to bypass the user activation requirement.

### 6.2. First-party interaction and browser heuristics

Some browsers may require the user to have previously interacted with the provider website when it was opened directly at top-level. For example, the user previously opened the provider's login page and signed in.

This is an anti-tracking measure: a newly encountered third-party iframe on a website cannot arbitrarily request permission to read first-party identifiers of a provider the user has never used.

Details regarding interaction recency, tracking criteria, and prompting are browser-specific. Applications should handle rejected requests and provide redirect/top-level fallback flows.

### 6.3. Permissions do not necessarily persist forever

Granted permissions may vary in duration or scope by browser, profile, session, top-level/provider pair, and user choice. Users can change site settings or clear data.

Re-check with `hasStorageAccess()` whenever the document needs to know its state. Do not store a boolean in `localStorage` and treat it as proof that permission remains valid on subsequent visits.

## 7. Permissions Policy, iframe allow, and sandbox

Three configuration layers frequently appear alongside the Storage Access API. They serve distinct purposes.

### 7.1. Permissions Policy feature storage-access

The `storage-access` feature in Permissions Policy can be used to control which documents are permitted to call the Storage Access API.

Example parent response header:

```http
Permissions-Policy: storage-access=(self "https://identity.example")
```

This header puts the identity origin into the feature's allowlist. If the active policy already blocks the feature, neither the child calling the API nor the parent merely adding an iframe attribute can override that restriction.

Verify default allowlists and target browser support before deploying. Do not guess that the feature is always allowed or always blocked when the header is absent.

### 7.2. Delegating the feature via iframe allow

The parent can declare:

```html
<iframe
  src="https://identity.example/embed"
  title="Sign in"
  allow="storage-access https://identity.example"
></iframe>
```

The `allow` attribute delegates the feature to the child browsing context subject to the parent's policy. The origin in the allowlist must match the frame's actual origin after redirects.

If the iframe is nested multiple levels deep, verify policy and delegation from the top-level down through every ancestor. Once any ancestor blocks the feature, a child frame cannot re-enable it.

### 7.3. Iframe sandbox and allow-storage-access-by-user-activation

If the iframe has a `sandbox` attribute, add the `allow-storage-access-by-user-activation` token to permit the document to call the Storage Access API after user activation.

Example:

```html
<iframe
  src="https://identity.example/embed"
  title="Sign in"
  sandbox="allow-scripts allow-same-origin allow-storage-access-by-user-activation"
  allow="storage-access https://identity.example"
></iframe>
```

The sandbox token `allow-storage-access-by-user-activation` is not the same as the Permissions Policy `storage-access` feature:

- `allow-storage-access-by-user-activation` relaxes a restriction imposed by the sandbox.
- `allow="storage-access ..."` delegates the feature via Permissions Policy.
- Neither grants permission automatically; the browser still evaluates user activation, heuristics, and user choices.

Only add the sandbox token when the Storage Access API is genuinely needed. Separately evaluate the risks of combining `allow-scripts` and `allow-same-origin`, especially if the embedded content is same-origin with the parent or untrusted.

## 8. Implementing the Storage Access API in an iframe

Implementation flows should check current status, explain why permission is needed, and only invoke the request after an explicit user action.

### 8.1. Checking API support

Inside the embedded document:

```js
const supportsStorageAccess =
  typeof document.hasStorageAccess === 'function' &&
  typeof document.requestStorageAccess === 'function';

console.log({ supportsStorageAccess });
```

If the API is unsupported, the application must use an alternative flow such as top-level redirect or server-mediated login. Do not assume all browsers provide the same API or identical behavior.

### 8.2. Checking current state

```js
async function checkStorageAccess() {
  if (typeof document.hasStorageAccess !== 'function') {
    return { supported: false, hasAccess: false };
  }

  try {
    return {
      supported: true,
      hasAccess: await document.hasStorageAccess(),
    };
  } catch (error) {
    return {
      supported: true,
      hasAccess: false,
      error,
    };
  }
}

checkStorageAccess().then((result) => {
  console.log('Storage access state:', result);
});
```

`hasStorageAccess()` is a status check. It does not trigger a prompt and does not ask the user to grant permission.

### 8.3. Calling request inside a user action

HTML example:

```html
<button id="connect-account" type="button">
  Connect account
</button>
<p id="status" role="status"></p>
```

JavaScript:

```js
const button = document.querySelector('#connect-account');
const status = document.querySelector('#status');

button.addEventListener('click', () => {
  if (typeof document.requestStorageAccess !== 'function') {
    status.textContent = 'Browser does not support Storage Access API.';
    return;
  }

  // Call directly inside the click handler to preserve user activation.
  document.requestStorageAccess()
    .then(() => {
      status.textContent = 'Browser granted storage access for this document.';
      button.disabled = true;
    })
    .catch((error) => {
      status.textContent =
        'Storage access denied: ' + error.name;
    });
});
```

Crucially, `requestStorageAccess()` is called directly inside the click handler. Do not delay the request with timers or long asynchronous chains before invoking the API, as transient user activation may expire.

In production, display this button only when the feature actually needs the provider's first-party cookies. Clearly state which provider is being connected and for what purpose.

### 8.4. Checking cookies after permission is granted

After the Promise resolves, the document can access unpartitioned cookies per the granted browser permission. However:

- `document.cookie` does not show cookies marked `HttpOnly`.
- Cookies remain subject to `Secure`, `SameSite`, `Domain`, `Path`, expiry, and browser cookie policies.
- Requests to the server still require appropriate credentials.
- The API does not bypass server-side authorization or CSRF protection.

To verify an `HttpOnly` session cookie, call the provider's own session-check endpoint and observe requests/responses on the server or in DevTools. Do not print session cookie values to the Console.

### 8.5. Handling errors and fallbacks

| Outcome | Handling approach |
|---|---|
| API does not exist | Use redirect/top-level flow or compatible alternative |
| Promise resolves | Update UI state and proceed with session-dependent operation |
| `NotAllowedError` | Show guidance or fallback; do not repeatedly prompt |
| Permission blocked by browser policy | Check Permissions Policy, iframe `allow`, and sandbox |
| Missing user activation | Ask the user to click an explicit button |
| Third-party cookies blocked by policy | Respect browser decision and use another login flow |

Do not display "login failed" for every error. Distinguish user denial, unsupported browser, blocked policy, and network errors.

## 9. How does requesting storage access affect application flows?

An iframe may need unpartitioned cookies to recognize a session created when the user visited the provider directly. SSO example:

1. User opens `https://identity.example` at top-level and logs in.
2. User visits `https://app.example`.
3. The application embeds an iframe from `https://identity.example`.
4. The identity provider's first-party cookie may not be sent inside the iframe due to third-party cookie policies.
5. The iframe explains why linking the session is needed and invokes the Storage Access API upon click.
6. If the browser grants access, the iframe verifies the session with the identity provider.
7. If the browser denies access, the application switches to a top-level redirect or asks the user to sign in via an alternative flow.

### 9.1. Do not use storage access as proof of login

Cookie access does not mean the user is logged in. Cookies can be expired, revoked, or not represent a valid session.

After access is granted:

- Call the provider's session endpoint.
- Verify the session on the server.
- Check CSRF tokens or corresponding protections.
- Only after server confirmation should the app update logged-in UI state.

### 9.2. Consider top-level redirects

If the browser denies storage access, you can open the provider at top-level:

- Redirect to the provider's login/authorization page.
- Complete authentication on the top-level origin.
- Return to the application via a registered redirect URI.
- Verify `state`, PKCE, and callback results on the server.

Redirect flows are generally more compatible with browser privacy controls and do not require iframes to read third-party cookies.

### 9.3. Avoid relying on invisible login iframes

A hidden iframe attempting to read provider cookies on page load can fail due to partitioning, third-party cookie blocking, or missing user activation. Repeated retries also create confusing experiences and may be viewed as deceptive permission prompting.

Design the UI so users know when they need to connect an account, and allow them to continue via a top-level flow if the browser declines.

## 10. Security impacts of granting unpartitioned storage access

The Storage Access API can allow an embedded document to access first-party cookies that the browser previously withheld in third-party contexts. This is a security- and privacy-significant change, not merely a login bug fix.

### 10.1. Cross-site activity linkage can be restored

Once a provider receives its first-party cookie in an iframe again, it can recognize the same session across embedding websites. This is a legitimate goal for SSO or account integrations, but can also increase the ability to correlate activity across sites.

Only request access when the feature genuinely needs it. Do not use the Storage Access API to restore analytics, advertising, or tracking simply because third-party data was previously partitioned.

### 10.2. Cookies can be sent with requests

Once permission is granted, matching requests to the provider can carry unpartitioned cookies. Therefore, the server must continue protecting state-changing operations:

- Use CSRF tokens or equivalent anti-CSRF mechanisms.
- Check `Origin`/`Referer` per application design.
- Use appropriate `SameSite`; do not treat the Storage Access API as a reason to drop cookie flags.
- Verify authorization for every resource and action.
- Do not perform sensitive transactions solely because a request came from an iframe with granted storage access.

Storage access does not equate to user intent for every action. A privileged iframe can still be exploited via XSS or malicious content.

### 10.3. HttpOnly and XSS

Session cookies with `HttpOnly` remain unreadable directly via `document.cookie`, even when the iframe has storage access. However, JavaScript running in the document can still send requests to which the browser automatically attaches matching cookies.

Therefore:

- Continue preventing XSS with output encoding, sanitization, CSP, and Trusted Types where appropriate.
- Restrict third-party scripts and control dependencies.
- Never render untrusted message data or responses into HTML sinks.
- Do not grant storage access to iframes containing unverified content or owners.

### 10.4. Do not turn prompts into dark patterns

A prompt requesting storage access should clearly state:

- Which website/provider will be connected.
- Why the feature needs cookies or session access.
- What benefit the user receives.
- What happens if they decline.
- How to proceed via redirect or separate sign-in.

Do not hide the decline button, do not repeatedly call the API, do not request access without clear user action, and do not tie access to an unrelated feature.

## 11. Choosing the right solution for embedded storage

Not every widget needs unpartitioned storage. Choose based on the kind of state the product requires.

| Need | Solution to consider | Reason |
|---|---|---|
| Widget only needs per-site settings on each embedder | Partitioned local storage or CHIPS | No need to link state across sites |
| Widget needs per-top-level-site cookies/sessions | CHIPS | Cookies are partitioned and still work in cross-site iframes on supporting browsers |
| SSO needs to recognize existing first-party sessions | Storage Access API or top-level redirect | Enables intentional login flows |
| Modern federated login | FedCM if suitable for provider/browser | Designed for identity federation without arbitrary third-party cookies |
| App needs no state inside iframe | Store no state in third-party contexts | Reduces dependence on browser storage behavior |
| Durable business data needed | User/session-bound server-side storage | Independent of client-side quotas or eviction |

### 11.1. CHIPS for per-site state

Use `Partitioned` cookies when a provider needs to remember state scoped to each embedding website. For example, a support widget can remember separate widget sessions on news and shop without sharing a global third-party identifier.

CHIPS does not restore unpartitioned first-party cookies created when the user visited the provider directly. It solves a different problem: third-party cookies with separate partitions.

### 11.2. Top-level redirect for sign-in

Redirects bring the provider to the top level, where the provider's cookies operate in a first-party context. After authentication, the provider redirects the user back to a registered callback.

With OAuth/OIDC, use the authorization code flow and PKCE, verify `state`/`nonce`, and exchange codes on the backend as designed. Do not pass long-lived access tokens arbitrarily in URLs or fragments.

### 11.3. FedCM for identity federation

Federated Credential Management (FedCM) is a browser API supporting federated sign-in flows in compatible environments and providers. It can be a better fit for certain identity experiences instead of embedding iframes solely to read third-party cookies.

FedCM has specific deployment conditions and support levels. Verify provider, browser, and product requirements before choosing it.

### 11.4. Short-lived tokens over controlled protocols

In some architectures, the parent authenticates with the backend and then passes a short-lived token with restricted audience and scope to the embedded app over an authenticated message channel.

If using `postMessage`:

- Compare `event.origin` against the exact expected origin.
- Compare `event.source` against the exact iframe.
- Validate schema, nonce, expiry, and message type.
- Only send minimal, short-lived, audience-specific tokens.
- Never send refresh tokens or session cookies.
- The server must still verify tokens and authorization.

Do not use a wildcard target origin when the destination origin is known.

## 12. Inspecting storage partitioning in DevTools

Partitioning behavior is hard to verify by looking at a single iframe. Compare the same embedded origin across at least two top-level sites.

### 12.1. Inspecting cookies

In DevTools -> Application/Storage -> Cookies (menu names vary by browser):

- Select the provider's cookie.
- Check the `Partitioned` attribute if displayed by the browser.
- Inspect the partition key or top-level site if supported by DevTools.
- Check the blocked reason column in Network if cookies were not sent.
- Distinguish completely blocked cookies from cookies sent within a separate partition.

Not all browsers display partition keys identically.

### 12.2. Inspecting localStorage and IndexedDB

Select the iframe's execution context in DevTools:

1. Choose the frame to inspect.
2. Check the current origin and context.
3. Write a test value in `localStorage`.
4. Open the same widget on a different top-level site.
5. Compare the value in the second context.
6. Check IndexedDB databases and Cache Storage accordingly.

Use test data only. Do not enter real session identifiers or user data into the Console.

### 12.3. Inspecting request cookies

In Network:

- Select requests to the provider.
- Inspect Request Headers and sent cookies if permitted by DevTools.
- Check the Cookies section or blocked reasons.
- Compare before and after granting storage access.
- Verify whether the server response confirms a valid session.

`HttpOnly` cookies do not appear in `document.cookie`, yet may still be sent in requests. Do not use JavaScript cookie visibility as the sole test.

## 13. Troubleshooting Storage Access API

### 13.1. requestStorageAccess rejects

Check in order:

1. Does the API exist in the browser?
2. Is the code running inside the intended embedded document?
3. Was the request called directly from user activation?
4. Is the `storage-access` Permissions Policy blocking it?
5. Is the iframe sandboxed and missing the required token?
6. Does the provider satisfy first-party interaction or browser heuristics?
7. Do site settings or privacy modes block the permission?
8. Did the user previously deny access?

Do not switch immediately to wildcards or relax app-wide policies without identifying the root cause.

### 13.2. hasStorageAccess returns false

`false` means the document does not currently have access to unpartitioned cookies according to observable API state. It does not necessarily mean all storage is empty or that partitioned cookies do not exist.

The widget may still be using its own partitioned storage. Distinguish partitioned data from the first-party cookies the widget is requesting access to.

### 13.3. API resolves but session still does not work

Check:

- Is the cookie unexpired and matching `Domain`/`Path`?
- Does the cookie have `Secure` when using HTTPS?
- Is `SameSite` appropriate for the request?
- Does the request have the proper credentials mode?
- Is the response blocked by CORS if JavaScript needs to read it?
- Does the backend receive the cookie and verify the session?
- Is the cookie restricted separately by browser policy or user settings?

Storage access handles only part of the flow. It does not guarantee the server will accept the session.

### 13.4. localStorage still differs across websites

This may be expected behavior. The core Storage Access API typically focuses on unpartitioned cookies. Do not assume granting the API will merge `localStorage` or IndexedDB across partitions.

If the application needs synchronized data, use a server API or an explicit data-sharing mechanism.

## 14. Lab A — Observing partitions across two top-level sites

Perform this in a test environment with two top-level websites and one embedded origin you control.

### Step 1: Create the widget

Inside the widget, write a test value:

```js
localStorage.setItem('partition-demo', location.hostname + '-' + Date.now());
console.log(localStorage.getItem('partition-demo'));
```

### Step 2: Embed the widget on two sites

- Embed the same widget on `https://news.dev.example`.
- Embed the same widget on `https://shop.dev.example`.

### Step 3: Compare

1. Open news and write the `localStorage` value.
2. Open shop and check the corresponding value.
3. Return to news and verify news's state remains separate.
4. Check cookies/IndexedDB if the browser supports observing partitions.
5. Record the browser and version, as partition scope may differ.

Expected result in browsers with corresponding partitioning: widget state across the two top-level sites is not automatically shared.

## 15. Lab B — Testing the Storage Access API

Use a test provider with a non-sensitive first-party cookie and a cross-site iframe.

1. Open the provider directly at top-level and create a test cookie.
2. Open another website embedding the provider in an iframe.
3. Check `document.hasStorageAccess()` inside the iframe.
4. Display a "Connect test account" button.
5. Call `document.requestStorageAccess()` from the click handler.
6. If the browser grants access, call the provider's test endpoint to verify the session.
7. If the browser denies access, record the error and use the redirect fallback.
8. Re-test on other browsers/profiles.

Do not use production accounts or real session cookies for the lab.

## 16. Lab C — Testing Permissions Policy and sandbox

In a test environment, test sequentially:

- Parent response without restricting `storage-access`.
- Parent response with `Permissions-Policy: storage-access=()`.
- Iframe with `allow="storage-access https://identity.dev.example"`.
- Sandboxed iframe missing `allow-storage-access-by-user-activation`.
- Iframe with the appropriate sandbox token added.

Observe the Console and Promise outcomes. Record which layer blocked the request. Only test on iframes you control using a test provider.

## 17. Embedded storage review checklist

| Item | Question to answer |
|---|---|
| Context | Which page is the top-level site? Which origin is embedded? |
| Partition | Which storage types is the browser partitioning? |
| Data need | Does the widget need per-site state or shared first-party cookies? |
| CHIPS | Does a `Partitioned` cookie satisfy the requirement? |
| Storage Access | Is unpartitioned cookie access truly necessary? |
| User activation | Does the request originate from an explicit user action? |
| Permission | Are prompts, denials, and expired permissions handled? |
| Policy | Is `storage-access` restricted by Permissions Policy? |
| iframe | Does the `allow` attribute delegate to the correct origin? |
| Sandbox | Is `allow-storage-access-by-user-activation` needed? |
| Browser | Have target browsers, versions, and privacy settings been tested? |
| CSRF | Are cookie-bearing requests after access is granted protected? |
| XSS | Is embedded code trusted and constrained? |
| Fallback | Is there a redirect, FedCM, or alternative login flow? |
| Server | Does the backend verify sessions and authorization independently? |
| Privacy | Do users understand the reason and scope of the permission request? |
| Testing | Has the same widget been compared across two top-level sites? |
| Operations | Are request errors, blocked cookies, and fallback rates monitored? |

## 18. Self-check questions

**1.** What problem does storage partitioning solve?  
**Answer:** It separates storage state of embedded/third-party contexts by top-level site to reduce shared identifiers and cross-site tracking.

**2.** Are origin and site the same?  
**Answer:** No. Origin is based on scheme, host, and port; site is typically based on scheme and registrable domain per browser rules.

**3.** Can the same widget embedded on two websites share `localStorage`?  
**Answer:** In browsers with corresponding storage partitioning, the two embedded contexts can receive separate partitions and not see the same state.

**4.** Does `SameSite=None; Secure` guarantee third-party cookies will be sent?  
**Answer:** No. Browsers may still block third-party cookies based on privacy policies or user settings.

**5.** What does CHIPS do?  
**Answer:** It allows third-party cookies to be partitioned by top-level site instead of sharing a single cross-site cookie.

**6.** What permission does the core Storage Access API typically grant?  
**Answer:** Permission for an embedded document to access unpartitioned cookies when approved by the browser; it does not unlock all storage types by default.

**7.** Does `hasStorageAccess()` request permission?  
**Answer:** No. It only checks the current access status.

**8.** Why should `requestStorageAccess` be called from a click handler?  
**Answer:** Browsers typically require transient user activation and may reject requests not tied to a user action.

**9.** How does the Permissions Policy `storage-access` feature differ from the sandbox token?  
**Answer:** Permissions Policy restricts/delegates the feature; the `allow-storage-access-by-user-activation` sandbox token relaxes sandbox restrictions related to the API.

**10.** Does granting storage access mean the user is logged in?  
**Answer:** No. The backend must still verify the user's session and permissions.

**11.** Why must CSRF protection be maintained after granting storage access?  
**Answer:** Cookies can be sent again with requests in embedded contexts; the server must still verify intent and authorization to perform the action.

**12.** When the browser denies the Storage Access API, what alternatives exist?  
**Answer:** Use a top-level redirect, FedCM if suitable, or redesign the widget to use partitioned state such as CHIPS.

## Key takeaways

**Storage partitioning isolates embedded context state by top-level site to curb third-party identifier sharing.** Origin, site, and top-level site are distinct concepts; cookies, `localStorage`, IndexedDB, and related APIs can be subject to browser-specific partitioning rules.

The Storage Access API gives embedded documents a controlled way to request unpartitioned cookies, typically after user activation and potentially requiring permissions or prior first-party interaction. Distinguish `hasStorageAccess()` from `requestStorageAccess()`, configure Permissions Policy/iframe `allow`/sandbox properly, and do not assume the API unlocks every storage type. Prefer CHIPS when a widget only needs per-site state; use redirects or FedCM where appropriate for login. After access is granted, maintain CSRF and XSS protections, session validation, and server authorization.
