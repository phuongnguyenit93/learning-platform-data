# Site partitioning

## Lesson Objectives

After this lesson, you will be able to:

- Explain why browsers partition stored state by top-level site to reduce cross-website user tracking.
- Distinguish origin, site, and top-level site; explain why the same origin embedded in two different websites can receive two different storage areas.
- Identify types of state that can be partitioned, such as cookies, Web Storage, IndexedDB, Cache Storage, service workers, and network cache.
- Understand CHIPS (`Partitioned` cookies) and distinguish partitioned cookies from unpartitioned third-party cookie access via the Storage Access API.
- Design iframes, widgets, federated logins, and payment integrations to operate when browsers restrict third-party state.
- Test partitioning behavior with DevTools and evaluate remaining privacy limitations.

## 1. Why do browsers partition by site?

A website can embed content from many different domains. For example, a storefront `shop.example` might embed a support widget from `support.vendor.test`, a video from `video.vendor.test`, a payment button from `pay.vendor.test`, and an analytics script from another provider.

When a third-party provider is embedded across many websites, the same provider origin can be loaded across many different contexts. If every context shares a single cookie jar, cache, or storage area, the provider can recognize that the same browser visited multiple websites. This is a mechanism that can be used to track users across sites.

Site partitioning (commonly called storage partitioning or state partitioning) limits the sharing of certain third-party state by the top-level site containing it. Rather than letting an iframe from `widget.vendor.test` share all data across any page, the browser can create a separate partition for the widget when it is embedded under each top-level site.

Example:

```text
Top-level site A: https://shop.example
  └── iframe: https://widget.vendor.test
        partition: (shop.example, widget.vendor.test)

Top-level site B: https://news.example
  └── iframe: https://widget.vendor.test
        partition: (news.example, widget.vendor.test)
```

Both iframes have the same origin `https://widget.vendor.test`, yet their storage partitions differ because the top-level sites differ. The widget can maintain necessary state within each website without automatically sharing that state to identify the same browser across all websites.

Partitioning is a browser-layer privacy defense. It does not replace the Same-Origin Policy, CORS, authentication, authorization, or application data policies. Nor does it guarantee users cannot be identified via logged-in accounts, data they actively provide, or other fingerprinting signals.

## 2. Distinguishing origin, site, and top-level site

To understand partition keys, three concepts must be kept distinct.

### 2.1. Origin

An origin is formed by the tuple of scheme, host, and port. Examples:

| URL | Origin |
| --- | --- |
| `https://app.example.com` | `https://app.example.com` |
| `https://app.example.com:8443` | `https://app.example.com:8443` |
| `http://app.example.com` | `http://app.example.com` |
| `https://api.example.com` | `https://api.example.com` |

The URLs in the table have different origins if scheme, host, or port differs. The Same-Origin Policy uses origin as the primary boundary for many cross-document data-reading operations.

### 2.2. Site (schemeful site)

Site is typically derived from scheme and registrable domain—that is, the registrable domain per the Public Suffix List. Specific ports and subdomains do not create separate sites in many site comparisons. Modern browsers use the schemeful site concept for policies such as `SameSite` cookies.

Examples:

| URL A | URL B | Common relationship |
| --- | --- | --- |
| `https://shop.example.com` | `https://api.example.com` | Different origin yet same site. |
| `https://shop.example.com` | `https://shop.example.com:8443` | Different origin yet same site. |
| `https://shop.example.com` | `http://shop.example.com` | Different origin and different schemeful site. |
| `https://shop.example.com` | `https://other.test` | Different origin and different site. |

Do not equate "same-site" with "same-origin." Two subdomains can belong to the same site yet still be considered different origins by the Same-Origin Policy. Conversely, `SameSite` cookies govern cookie transmission by site context, not JavaScript's right to read resources from another origin.

### 2.3. Top-level site

Top-level site is the site of the highest-level page in the tab or browsing context, typically the site in the address bar the user is visiting. When a third-party iframe is embedded, the top-level site remains the parent page's site.

Some partitioning models use a key combining the top-level site and the frame or resource origin. Exact storage key construction may also incorporate details such as the ancestor chain, a nonce, or other partitioning factors depending on the API and browser. Thus, the expression `(top-level site, origin)` is a helpful mental model rather than a complete specification of every browser's internal algorithm.

## 3. Partition keys and how state is isolated

In a partitioned model, the browser does not merely ask "which origin owns this data?"—it can also ask "under which top-level site is this origin currently being used?". When the same third-party origin appears on two different websites, the browser looks up two separate state areas.

```mermaid
flowchart TD
  A[Top-level site: shop.example] --> W1[widget.vendor.test]
  B[Top-level site: news.example] --> W2[widget.vendor.test]
  W1 --> P1[(Partition A)]
  W2 --> P2[(Partition B)]
  P1 -. not automatically shared .- P2
```

Types of state that can be affected by partitioning:

| State | Potential impact |
| --- | --- |
| Third-party cookies | Cookies may be blocked, partitioned, or accessible only through a browser-permitted mechanism. CHIPS lets sites explicitly create partitioned cookies in supporting browsers. |
| `localStorage` | In browsers implementing storage partitioning, third-party contexts can receive separate `localStorage` areas per top-level site. |
| `sessionStorage` | Inherently isolated by origin and top-level browsing context; this per-tab/context lifecycle differs from per-site partitioning of `localStorage`. |
| IndexedDB | Databases can be partitioned by storage key, preventing same-origin data from automatically sharing across top-level sites. |
| Cache Storage | Caches for iframes/service workers can live inside the corresponding partition; do not assume third-party caches are globally shared. |
| Service workers | Registrations and related state can be scoped by storage key/partition. Exact lifecycle and support depend on the browser. |
| Network cache | HTTP cache and certain connection state can be partitioned to limit one site's ability to infer resources loaded on another site. |
| `BroadcastChannel`, `SharedWorker`, and related APIs | Sharing across contexts can be constrained by partition, beyond traditional origin boundaries. |

Not all browsers partition every API the same way or at the same time. Some APIs may be blocked in third-party contexts rather than given a separate partition. Check your product's browser/version matrix rather than assuming all storage APIs behave like cookies.

Partitioning also does not mean all same-origin data in one tab is split apart. Documents with the same origin and same partition can generally still share storage per API rules. The top-level site boundary is added to the storage key, while the Same-Origin Policy continues to apply.

## 4. Unpartitioned cookies and partitioned cookies

### 4.1. Traditional third-party cookies

A standard cookie is identified by attributes such as name, domain/host, path, and associated flags. Before widespread third-party cookie restrictions, a cookie from `widget.vendor.test` could be sent wherever the widget appeared across websites, provided the cookie and browser policy allowed it.

Example standard cookie:

```http
Set-Cookie: widget-session=abc123; Path=/; Secure; HttpOnly; SameSite=None
```

`SameSite=None; Secure` lets the cookie participate in cross-site contexts under `SameSite` rules, but does not force the browser to accept third-party cookies. Browsers may block third-party cookies, partition them, or require a dedicated access mechanism. Consequently, `SameSite=None` is no longer a way to guarantee a cookie is globally shared across every iframe.

### 4.2. CHIPS and the `Partitioned` attribute

CHIPS (Cookies Having Independent Partitioned State) allows a website to explicitly request that the browser store a cookie in a partition bound to the top-level site. A partitioned cookie still belongs to a host/domain and path like a normal cookie, while additionally carrying a partition key. The same widget origin embedded on two top-level sites receives separate partitioned cookies.

Example:

```http
Set-Cookie: __Host-widget-session=abc123; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Key points to note:

- `Partitioned` marks the cookie to be stored in a per-top-level-site partition on browsers supporting CHIPS.
- Partitioned cookies require `Secure`.
- For cookies using the `__Host-` prefix, `Path=/` and no `Domain` are required; this binds the cookie to the current host.
- `SameSite=None` is typically used for cookies that need to be sent inside cross-site iframes; it does not bypass security conditions or browser policies.
- A cookie partitioned on `shop.example` is not automatically sent in the widget's context on `news.example`.
- CHIPS does not establish a shared user identity across sites; if the product needs a shared account, an intentional login flow must be used.

Example of the same widget placed on two websites:

```text
shop.example embeds widget.vendor.test
  __Host-widget-session -> partition for shop.example

news.example embeds widget.vendor.test
  __Host-widget-session -> partition for news.example
```

Both cookies share the same name and host yet belong to two distinct partitions. The widget can maintain separate per-website state, such as a support session or UI preference within each store.

CHIPS fits embedded use cases requiring per-website state, such as support widgets, chats, maps, or embedded services. It is unsuitable if the requirement is to track the same user across all websites. Do not use partitioned cookies to store credentials with broader privileges than the widget needs.

### 4.3. Partitioned cookies still need session-cookie protections

Partitioning restricts where a cookie is sent; it does not replace security attributes. For session cookies, consider `Secure`, `HttpOnly`, appropriate `SameSite`, host-only cookies, and short lifetimes. The server must still validate sessions, protect against CSRF according to context, and enforce authorization on every request.

If a widget handles sensitive data, do not rely on the partition key to prevent all unauthorized access. An XSS flaw in the widget origin can access data within the partition it runs in. A server-side authorization bug can still leak another customer's data if the server trusts client-supplied IDs.

## 5. Storage partitioning in iframes

Suppose a commenting service is served at `comments.vendor.test`. The service is embedded in two websites:

- `https://store.example` embeds `https://comments.vendor.test/embed`.
- `https://blog.example` also embeds `https://comments.vendor.test/embed`.

In a browser with storage partitioning, the iframes on the two pages can receive different partitions even though the iframe URL is identical. If the iframe writes `localStorage.setItem("draft", "...")` on the store page, the iframe on the blog page does not necessarily see that value.

A simple test example inside the iframe:

```js
const key = "partition-demo";
const count = Number(localStorage.getItem(key) || "0") + 1;
localStorage.setItem(key, String(count));

document.querySelector("#result").textContent =
  `Số lần mở trong partition này: ${count}`;
```

Embed the same-origin iframe into two different top-level sites and observe the output. If the browser partitions `localStorage` for that context, each top-level site will have its own counter. If the API is blocked or browser behavior differs, document the exact version and active policy.

Applications should not assume an iframe can always read login state created when the user visited the widget's origin directly. First-party state and third-party state can differ due to partition keys, cookie blocking, or permission requirements.

## 6. Storage Access API: when is unpartitioned state access needed?

Some embedded services have legitimate use cases requiring access to pre-existing first-party state—for instance, a user already signed directly into an identity provider returns to a website embedding the IdP in an iframe. The Storage Access API provides a mechanism for an embedded document to request permission to access certain unpartitioned state, especially cookies in implementing browsers.

The common API is `document.requestStorageAccess()`. Granting access depends on the browser, relationship between top-level and embedded sites, prior user interaction, user activation, and privacy policies. The browser may prompt, deny, or apply additional conditions. Never assume the call will always succeed.

Example requesting access only on user button click:

```html
<button id="enable-account">Kết nối tài khoản đã đăng nhập</button>
<p id="storage-status" role="status"></p>
```

```js
const button = document.querySelector("#enable-account");
const status = document.querySelector("#storage-status");

button.addEventListener("click", () => {
  if (!document.requestStorageAccess) {
    status.textContent = "Trình duyệt không hỗ trợ yêu cầu này.";
    return;
  }

  // Call directly inside the click handler to preserve user activation.
  document.requestStorageAccess().then(() => {
    status.textContent = "Trình duyệt đã cấp quyền truy cập.";
  }).catch(() => {
    status.textContent = "Chưa được cấp quyền. Bạn vẫn có thể tiếp tục bằng cách đăng nhập lại.";
  });
});
```

In real implementations, the call should happen directly from an explicit user action and must account for target browser conditions. `hasStorageAccess()` can help inspect state where supported. A successful API return does not mean every storage type across every browser is unlocked in the same way; consult platform documentation and test the specific data type.

The Storage Access API and CHIPS solve two different needs:

| Mechanism | Purpose |
| --- | --- |
| CHIPS / `Partitioned` cookie | Allows an embedded site to store separate cookies per top-level site. |
| Storage Access API | Allows an embedded document to request permission to access certain unpartitioned state subject to browser conditions and decisions. |

Request unpartitioned access only when the product genuinely needs it and the user understands the benefit. If the widget only needs to store preferences or state per website, partitioned storage is usually more appropriate.

## 7. Impact on federated login and SSO

Federated login systems often host the IdP on a separate domain. An SPA might embed a hidden iframe to the IdP to check session status or obtain login state without navigating the user. When browsers block or partition third-party cookies, the iframe may be unable to read the IdP's first-party session cookie. As a result, silent authentication or silent renewal can fail.

Design approaches to consider:

- Use a top-level redirect to the IdP following the Authorization Code Flow with PKCE, returning to a registered callback.
- Use a popup when UX requires keeping the main page open, while validating `postMessage` via `event.origin`, `event.source`, and exact schema.
- Use a BFF to manage tokens server-side and keep a same-site session cookie for the application.
- If an IdP embedded in an iframe genuinely needs first-party state, evaluate the Storage Access API and browser requirements; provide an interactive fallback.
- Do not treat the IdP cookie inside an iframe as guaranteed to exist, and do not downgrade all cookies to `SameSite=None` just to make silent SSO work.

A top-level redirect flow brings the IdP into the directly visited top-level site position for one step, allowing the IdP's first-party cookies to be used under normal policies. The callback still requires `state`, PKCE, and redirect URI validation; top-level navigation alone does not guarantee a valid OAuth transaction.

## 8. Impact on widgets, payments, and embedded content

### 8.1. Support and chat widgets

A chat widget may need to remember open/closed state, language, or a support session. If state only needs to exist within the embedding website, partitioned cookies or storage partitions are suitable. If linking to an account logged into the provider is needed, use an explicit login flow or an authorized server-to-server API.

Do not use a global third-party cookie to identify users across websites. Minimize personal data stored in partitions and enforce appropriate retention.

### 8.2. Payments

A payment provider may need to recognize an active transaction when embedded in an iframe. Do not rely on unpartitioned third-party cookies to link transactions across multiple sites. Use a random, short-lived server-issued transaction ID bound to the merchant order and session; verify payment status via authenticated server-side callbacks/webhooks.

Do not trust a `postMessage` from an iframe as proof of successful payment. The merchant must validate `origin`, `source`, schema, and reconcile transaction status with the backend/provider. If the browser does not support the embedded flow, provide a top-level redirect to a secure payment page.

### 8.3. Videos, maps, and public content

Public content generally does not require cross-site identifying state. Design embeds to load without needing cookies or unpartitioned storage. If personalization options exist, require explicit user activation and store preferences inside the current partition when possible.

## 9. Network state partitioning

Storage partitioning does not apply only to data an application explicitly writes to `localStorage` or cookies. Browsers can also partition certain network state to prevent websites from inferring user activity on other sites.

Examples of state that can be partitioned depending on the browser:

- HTTP cache, so resources loaded under one top-level site are not necessarily reused as cache hits under another top-level site.
- Connection pools or connection state, to reduce the ability of one site to infer which hosts a user recently connected to in another context.
- Certain caches or network optimizations such as DNS/alternative service state depending on implementation design.

As a consequence, the same JavaScript library from a CDN may be fetched or cached separately when appearing on two different top-level sites. This can increase network requests, bandwidth, or startup time compared to a globally shared cache model.

Do not base application correctness on assuming a third-party resource is already cached from visiting another website. Use appropriate cache headers, versioned assets, and CDN optimizations compatible with cache partitioning.

Network partitioning is not CORS. CORS determines which origin's JavaScript can read a response; network cache partitioning determines whether certain network/cache state can be shared across contexts.

## 10. Service workers and offline apps inside partitions

A service worker registered inside a third-party iframe may be constrained by the iframe's storage key. This means a widget embedded on `shop.example` must not assume its registration or Cache Storage is shared with the same widget embedded on `news.example`.

If the widget needs offline support:

- Clearly define which data is public and safe to cache within each partition.
- Do not cache personal data without a genuine offline requirement and clear retention policy.
- Do not rely on an iframe's service worker to share login state across top-level sites.
- Provide fallbacks when the browser disallows service worker registration or limits storage in third-party contexts.
- Test worker updates, cache deletion, and storage quotas on target browsers.

Partitioning does not guarantee data persistence. Browsers may still evict storage under disk pressure, when users clear site data, or per privacy policy. Applications must treat cache/offline storage as ephemeral and synchronize critical data to the server securely.

## 11. Partitioning does not replace other security boundaries

Misconceptions to avoid:

| Misconception | Reality |
| --- | --- |
| "Same-site means same-origin." | Site and origin are distinct concepts. Two subdomains can be same-site yet remain cross-origin. |
| "Partitioning stops all tracking." | It restricts sharing certain state across top-level sites; logged-in accounts, user-provided data, and fingerprinting can still correlate activity. |
| "CHIPS is a way to re-enable global third-party cookies." | CHIPS creates cookies partitioned by top-level site; cookies are not automatically shared across all websites. |
| "SameSite=None guarantees third-party cookies are sent." | Browsers may still block or partition cookies per privacy policy. |
| "Storage Access API always grants permission." | Browsers may require interaction, prompts, or deny access per policy. |
| "Partition key is an authorization mechanism." | Partitioning limits state scope; servers must still authenticate and authorize requests. |
| "Data across two same-origin iframes is always shared." | Storage keys can include the top-level site and other partitioning factors. |
| "Partitioning replaces CORS/SOP." | SOP and CORS still govern cross-origin resource access; partitioning manages state sharing. |

If an origin has XSS, malicious code can access data within the partition the current document is allowed to use. If the server returns another tenant's data, partitioning does not fix that bug. If the application passes identifying data from site A to site B via URLs, `postMessage`, or the server, partitioning cannot stop linkage created by the application itself.

## 12. Testing partitioning with DevTools

You can set up a lab with two top-level sites and one shared widget origin. Use test domains you control, HTTPS, or localhost depending on browser capabilities.

1. Create `site-a.test` and `site-b.test`, each embedding the same `widget.test` iframe.
2. Inside the iframe, write a random value to `localStorage` and create an IndexedDB database with a fixed name.
3. Open site A and write data; then open site B and read back the data from the iframe.
4. Inspect the widget's cookies in Application/Storage. Compare standard cookies and `Partitioned` cookies on browsers supporting CHIPS.
5. Open `widget.test` directly in a top-level context and compare its state against the iframe state.
6. Inspect Cache Storage, service worker registrations, and network cache when the widget is embedded on each site.
7. Test `document.hasStorageAccess()` and invoke `requestStorageAccess()` from a user-clicked button inside the iframe. Record granted, denied, or unsupported outcomes.
8. Repeat across target browsers/versions and document which APIs are partitioned, which are blocked, and which require permission.

In DevTools, inspect Application/Storage to view cookies, Local Storage, IndexedDB, Cache Storage, and Service Workers. DevTools UI and how partitions are displayed may vary across browsers. The Network panel helps confirm which cookies are actually sent, which `Set-Cookie` responses are accepted, and whether requests are blocked by cookie policies.

Do not conclude partitioning behavior from a single reload. Compare at least two top-level sites, the same iframe origin, the same browser profile, and the same browser version. If data differs, also verify whether the browser blocks storage entirely, the user cleared data, or the partition was evicted.

## 13. Design checklist for embedded applications

Before releasing a widget or third-party integration, answer:

- Does the widget genuinely need to store state when embedded? Can that state live inside an isolated partition?
- Does it need to recognize the same account when users visit the widget across multiple top-level sites? If so, what user-initiated login flow is used?
- Which cookies need `Partitioned`, which are first-party sessions, and which can be eliminated entirely?
- Does the widget still work when third-party cookies are blocked and when the Storage Access API is denied?
- Is it relying on hidden iframes for silent SSO or token refresh?
- Does `postMessage` validate `origin`, `source`, and schema? Does it pass unnecessary tokens or personal data?
- Do server-side APIs authenticate tenant/resource and enforce authorization independently of the partition key?
- Do caches, IndexedDB, and service workers enforce retention limits and cleanup per partition?
- Has it been tested across supported browsers/versions and privacy mode configurations?
- Can users clearly delete data or unlink accounts?

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying on global third-party cookies | Widget or SSO breaks when browsers block/partition cookies. | Use CHIPS for per-site state or top-level redirect/BFF for login. |
| Using `SameSite=None` and assuming third-party cookie blocking is bypassed | Cookies can still be blocked or partitioned by browsers. | Test actual policy; choose CHIPS or Storage Access API per use case. |
| Treating iframe `localStorage` as shared across all websites | Each top-level site may receive a separate partition or blocked storage. | Design as per-embedding-site state with fallbacks. |
| Using CHIPS to share logins across websites | Partitioned cookies do not create a shared cross-site session. | Use an intentional federated login flow, top-level redirect, or BFF. |
| Calling Storage Access API automatically on iframe load | May be denied or fail user activation/policy checks. | Explain the need and invoke from an explicit user action. |
| Trusting partitioning to protect data from XSS | Malicious same-origin scripts can still access the current partition. | Defend against XSS and minimize data stored in partitions. |
| Ignoring browser differences | Widget may work in one browser yet lose state in another. | Maintain a test matrix and capability-based fallbacks. |

## 15. Hands-on exercise

Build a simulated widget embedded inside two different top-level sites. Use non-sensitive data and a test browser profile.

1. Create a separate widget origin and embed it in `site-a` and `site-b`.
2. Write a value to `localStorage` and IndexedDB from the iframe on site A; test reading it on site B.
3. Set both a regular cookie and a `Partitioned` cookie; observe request cookies when the widget runs on each site.
4. Try the `__Host-` prefix on the partitioned cookie and verify `Secure`, `Path=/`, and no `Domain`.
5. Test the Storage Access API from an interactive button; document how the browser behaves when granted or denied.
6. Build a top-level redirect login flow to compare against hidden-iframe silent authentication.
7. Check service workers, Cache Storage, and network cache when the same widget is embedded across two sites.
8. Attempt sending a `postMessage` from an unauthorized origin and confirm the widget rejects it.
9. Write a compatibility checklist covering at least two browser engines and document actual differences.

You complete this exercise when you can explain why the same third-party origin can receive different storage depending on the top-level site, distinguish CHIPS from the Storage Access API, and design a widget that continues working when third-party state is restricted without relying on cross-site user tracking.
