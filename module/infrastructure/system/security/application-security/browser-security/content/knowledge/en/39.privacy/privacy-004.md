# Third-party cookie — third-party cookies and privacy boundaries

> **Chapter:** Privacy  
> **Objective:** Understand when a cookie is considered third-party; distinguish origin from site and top-level site; grasp the impact of `SameSite`, browser cookie blocking, and storage partitioning; understand CHIPS/Partitioned cookies and the Storage Access API; distinguish cookie policy from CORS; design embedded login and privacy-respecting third-party integrations; test using DevTools.

## 1. What is a third-party cookie?

A cookie is a small piece of data sent by a server via the `Set-Cookie` header and stored by the browser to be sent back on matching requests. Cookies are commonly used for sessions, preferences, and certain application state.

A cookie is called a **third-party cookie** when it is used in a third-party context: the site creating or owning the cookie differs from the top-level site the user is visiting. Example:

- A user opens `https://news.example`.
- The page embeds an iframe from `https://accounts.partner.test`.
- The iframe sends a request to `accounts.partner.test`, and the browser evaluates that site's cookies within the embedded context.

In this example, `accounts.partner.test` is a third party relative to the top-level site `news.example`. A cookie does not become third-party merely because it has a `Domain` attribute pointing to a subdomain; what matters is the request's site context.

Third-party cookies can help embedded services maintain state across multiple websites, yet can also be used to track users across sites. Consequently, browsers apply various mechanisms to restrict, block, or partition this type of cookie.

## 2. Distinguishing origin, site, and top-level site

These three concepts are not the same:

| Concept | Components | Used in context |
| --- | --- | --- |
| Origin | Scheme, host, port | SOP, DOM access, CORS, service workers |
| Site | Scheme and registrable domain under schemeful same-site rules | `SameSite` cookies and certain privacy policies |
| Top-level site | Site of the highest-level page in the tab/window | Embedded contexts and storage/cookie partitioning |

Examples:

| URL | Origin | Site (schemeful) |
| --- | --- | --- |
| `https://app.example.com` | `https://app.example.com` | `https://example.com` |
| `https://cdn.example.com` | `https://cdn.example.com` | `https://example.com` |
| `http://app.example.com` | `http://app.example.com` | `http://example.com` |
| `https://partner.test` | `https://partner.test` | `https://partner.test` |

`app.example.com` and `cdn.example.com` have different origins yet can be same-site. `https://example.com` and `http://example.com` are different schemeful sites because the scheme differs.

Therefore:

- Cross-origin is not necessarily third-party.
- Same-site does not mean same-origin.
- Third-party cookie policy cannot be deduced solely from whether URLs have different hosts.
- You must know the top-level site and the site of the request/cookie context.

## 3. First-party and third-party contexts

During a single visit, the browser may load content from multiple sites:

```mermaid
flowchart TD
  T["Top-level: https://shop.example"] --> D["Shop document"]
  D --> F["Iframe: https://login.identity.test"]
  D --> I["Image / script: https://cdn.vendor.test"]
  F --> C["Request to login.identity.test"]
  I --> R["Request to cdn.vendor.test"]
  C --> P["Cookie policy per top-level site"]
  R --> P2["Resource policy and cookie context"]
```

Requests to the top-level site itself are typically first-party context. Requests from an iframe or third-party resource may be third-party context depending on site relationship and browser policy.

Not every cross-origin resource sends cookies. Scripts or images may be loaded under separate request modes; cookies also depend on credentials mode, cookie matching, and privacy policies. Inspect each request type rather than assuming all resources from a host behave identically.

## 4. A cookie does not determine by itself whether it is first-party or third-party

Cookies stored in the browser are associated with a host/domain and attributes such as `Path`, `Secure`, `HttpOnly`, `SameSite`, and expiry. Whether a cookie is sent also depends on the request context.

For example, a server sets:

```http
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=None
```

This cookie may be used in a cross-site context under `SameSite` rules, yet the browser may still block third-party cookies or require appropriate partitioning/access mechanisms.

The `SameSite` attribute describes how cookies are sent in same-site/cross-site contexts; it does not grant third-party cookie permission on its own. A cookie with `SameSite=None` can still be blocked by browser tracking protection or user settings.

## 5. SameSite and third-party cookies

Common values:

| Value | General behavior |
| --- | --- |
| `Strict` | Restricts cookies in cross-site contexts |
| `Lax` | Permits certain safe top-level navigations; restricts many other cross-site requests |
| `None` | Allows cookies in cross-site contexts per `SameSite`; requires `Secure` in modern browsers |

Example first-party session cookie:

```http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

Example cookie that needs to work in certain cross-site contexts:

```http
Set-Cookie: widget_session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

`SameSite=None; Secure` only states that the cookie is not excluded by `SameSite` due to cross-site context. It does not guarantee the cookie will be sent if the browser blocks third-party cookies, if domain/path do not match, if expired, or if it belongs to another partition.

Do not use `SameSite=None` for all cookies by default. For first-party sessions, `Lax` or `Strict` is usually more suitable depending on navigation flows and product requirements.

## 6. How are third-party cookies blocked?

Browsers and users may enforce different policies:

- Blocking third-party cookies in all contexts.
- Blocking based on tracker lists or tracking behavior.
- Allowing based on site/user settings or exceptions.
- Partitioning cookies by top-level site.
- Requiring the Storage Access API or another browser-mediated flow to access unpartitioned state.

Actual behavior varies by browser, version, privacy mode, user settings, and platform. Do not claim all browsers block all third-party cookies or that all browsers allow them.

An integration that works on one browser may fail on another. Applications must be designed on the assumption that third-party cookies may be unavailable.

## 7. Why do browsers restrict third-party cookies?

Third-party cookies can enable the same service to recognize a browser across multiple websites. While this supports features such as embedded login, advertising, or fraud prevention, it can also build cross-site activity profiles.

Privacy risks:

- Tracking activity across multiple websites.
- Linking behavior from unrelated contexts.
- Building advertising profiles users can barely notice.
- Sharing identifiers across parties with no direct user relationship.
- Combining cookies with IPs, fingerprints, and other metadata.

Blocking or partitioning cookies reduces the ability to use the same identifier across all top-level sites. However, cookies are only one of many tracking signals; reducing third-party cookies does not automatically eliminate fingerprinting or tracking via server-side identifiers.

## 8. What is storage partitioning?

**Storage partitioning** is how browsers separate certain storage state by top-level site, rather than allowing all embedded contexts of the same origin to share one storage area.

For example, the same widget at `https://widget.partner.test` is embedded in two websites:

- `https://shop.example`.
- `https://news.example`.

In a browser with appropriate partitioning, the widget can receive two separate storage areas:

```mermaid
flowchart TD
  W["widget.partner.test"]
  W --> P1["Partition key: shop.example"]
  W --> P2["Partition key: news.example"]
  P1 --> S1["Widget storage in shop"]
  P2 --> S2["Widget storage in news"]
  S1 -.->|"Not automatically shared"| S2
```

This prevents the widget from automatically using the same embedded state to track users between the two top-level sites within partitioned storage areas.

Partitioning does not make two documents same-origin, does not replace SOP, and does not guarantee every API uses the same partition key. Partition scope depends on the browser and the storage/API type.

## 9. Which types of state can be partitioned?

Browsers can partition or isolate multiple types of state in third-party contexts, for example:

- Third-party cookies under CHIPS or partitioned cookie mechanisms.
- Certain storage APIs such as `localStorage`, IndexedDB, or Cache Storage in embedded contexts.
- Network state/cache and related state per browser policy.
- Service workers or other storage APIs under the browser's specific partitioning rules.

Do not assume every API is partitioned identically across all browsers. When building a widget, verify the documentation and behavior of specific APIs.

In particular, `localStorage` inside an iframe should not be treated as a global shared store across all websites embedding that widget. The browser may issue separate storage partitions per top-level site.

## 10. CHIPS and Partitioned cookies

CHIPS (Cookies Having Independent Partitioned State) allows third-party cookies to be partitioned by top-level site. A widget's cookie can hold separate state when embedded on different websites.

Example:

```http
Set-Cookie: __Host-widget_session=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Meaning of the attributes:

- `Secure`: sent only over secure connections.
- `HttpOnly`: prevents JavaScript from reading the cookie via `document.cookie`.
- `SameSite=None`: permits the cookie in cross-site contexts per `SameSite` rules.
- `Partitioned`: requests the cookie be stored in the corresponding partition.
- Prefix `__Host-`: requires a host-only, `Secure` cookie with `Path=/` per prefix rules.

With partitioned cookies, the same widget origin can have separate cookies per top-level site. A cookie created while the widget runs in `shop.example` is not automatically a shared cookie when the widget runs in `news.example`.

CHIPS suits embedded use cases needing per-site isolated state, such as an independent widget cart/session or security state for an embedded service. It is not a way to restore cross-site tracking via a global cookie.

Support and implementation details depend on the browser. Feature-test with real requests and inspect cookies in DevTools.

## 11. Partitioned cookies vs. unpartitioned cookies

| Characteristic | Unpartitioned cookie | Partitioned cookie |
| --- | --- | --- |
| Scope in third-party context | Can be shared across top-level sites if browser allows | Separated by partition key/top-level site |
| Purpose | First-party sessions or legacy integrations relying on third-party state | Embedded state isolated per top-level site |
| Attributes | Follows standard cookie rules | Includes `Partitioned` and related security conditions |
| Cross-site tracking | Can create a shared identifier | Reduces cookie sharing across top-level sites |
| Compatibility | May be blocked by browsers | Depends on CHIPS/partitioned cookie support |

Partitioned cookies do not automatically replace all existing cookies. Applications must design session models and backends to understand partition context while handling browsers without support.

## 12. Storage Access API

Some embedded services have legitimate use cases requiring access to their own first-party/unpartitioned state, such as an existing login when a user opens a widget in an iframe.

The Storage Access API provides a mechanism for an embedded document to request browser permission to access unpartitioned storage under certain conditions:

```js
async function requestEmbeddedStorageAccess() {
  if (!document.hasStorageAccess || !document.requestStorageAccess) {
    return { supported: false, granted: false };
  }

  const alreadyHasAccess = await document.hasStorageAccess();
  if (alreadyHasAccess) {
    return { supported: true, granted: true };
  }

  try {
    await document.requestStorageAccess();
    return { supported: true, granted: true };
  } catch (error) {
    return {
      supported: true,
      granted: false,
      reason: error.name,
    };
  }
}
```

The browser may require user activation, prior interaction with the site at top level, a permission prompt, or other conditions. The API may be denied, and support varies across browsers.

Invoke the API during a meaningful user action, such as clicking "Connect account." Do not call it repeatedly in the background to force browser approval.

The Storage Access API is not a shortcut to bypass all privacy controls. It is a conditional mechanism, and the browser still decides whether to grant access.

## 13. Designing fallbacks when Storage Access is denied

If the browser does not support it or the user declines, the application needs alternative flows:

- Let the user open the service in a top-level context to sign in.
- Use a redirect/top-level navigation to the identity provider and return via an authorization code.
- Use FedCM if the use case and browser support match.
- Use CHIPS if the widget only needs independent state per top-level site.
- Allow the feature to run in guest mode where appropriate.
- Clearly explain why the widget cannot yet connect the account.

Do not:

- Repeatedly show prompts after denial.
- Hide content or coerce users into disabling privacy protections.
- Collect additional fingerprints to replace blocked cookies.
- Pass sensitive tokens through query strings or unverified `postMessage`.

## 14. Third-party cookies and embedded login

A legacy pattern typically looked like:

1. Website A embeds an iframe from identity provider B.
2. Iframe B reads B's unpartitioned session cookie.
3. The iframe determines the user is logged in.
4. The iframe provides the login status to A.

This model can fail when browsers block third-party cookies or partition storage. Do not build new login architectures assuming B's cookies are always available inside A's iframe.

Alternative approaches:

- Top-level redirect to the identity provider, returning via authorization code.
- FedCM or an appropriate browser-mediated identity mechanism.
- Storage Access API when the use case genuinely needs it and the browser permits it.
- First-party sessions on the application origin.

OAuth/OIDC flows must use `state`, `nonce`, PKCE per client type, and backend verification of issuer/audience/redirect URI. Do not treat an iframe's ability to read a cookie as proof of authorization.

## 15. Fetch credentials do not bypass third-party cookie policy

A frontend might call:

```js
const response = await fetch("https://widget.partner.test/api/session", {
  credentials: "include",
});
```

`credentials: "include"` tells Fetch to allow credentials in cross-origin requests. However, the browser still enforces:

- Cookie `Domain`/`Path` matching.
- `Secure` and expiry.
- `SameSite`.
- Third-party cookie blocking.
- Cookie partitioning and top-level site keys.
- User/browser privacy settings.

Therefore, code using `include` does not guarantee unpartitioned cookies will be sent in an iframe.

If JavaScript needs to read the cross-origin response, the server must also configure credentialed CORS:

```http
Access-Control-Allow-Origin: https://shop.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

CORS and cookie policy are two separate layers. Valid CORS does not force the browser to send blocked cookies; a sent cookie also does not mean JavaScript is permitted to read the response.

## 16. CORS does not replace cookie/storage access permissions

CORS controls whether JavaScript at one origin can read a cross-origin response. It does not grant read access to:

- Another origin's cookie jar.
- Another origin's `localStorage` or IndexedDB.
- The DOM of a cross-origin iframe.
- Another origin's Cache Storage.

Example:

```js
// Can read the response if the server allows CORS.
const response = await fetch("https://api.partner.test/public", {
  mode: "cors",
});

// CORS does not grant permission to read partner.test's localStorage.
```

To share data between two origins, use authenticated/authorized APIs or a cross-origin protocol with source, schema, and permission validation. Do not loosen CORS to substitute for storage design.

## 17. Third-party cookies and CSRF

Cookies automatically sent by the browser based on request context can create CSRF risks. Third-party cookie blocking may reduce some cross-site requests carrying cookies, but should not be treated as the sole CSRF defense.

Reasons:

- First-party cookies are still sent in matching same-site requests.
- Certain cross-site navigations still carry cookies under `SameSite=Lax`.
- Browser policies vary and can change.
- Attackers can exploit other endpoints, subdomains, or flows.
- Non-browser clients can send requests without obeying browser cookie privacy policies.

State-changing endpoints require:

- Server-verified CSRF tokens.
- Appropriate `SameSite` for session cookies.
- `Origin`/`Referer` or Fetch Metadata checks per threat model.
- No GET requests for state changes.
- Authentication and per-action authorization.

Privacy protection and CSRF protection have related goals but do not replace each other.

## 18. Third-party cookies and tracking

Third-party cookies can allow a service to recognize the same browser across multiple websites. However, tracking can also use:

- IP addresses and network metadata.
- Browser/device fingerprints.
- URL parameters and click identifiers.
- Login-based identifiers.
- Server-side event correlation.
- Pixels or resource requests across multiple websites.

Blocking third-party cookies reduces one tracking channel but does not guarantee anonymity. Applications should minimize data collection, bound retention, be transparent about purposes, and avoid circumventing browser privacy controls.

When integrating analytics/advertising:

- Load only necessary scripts.
- Constrain third-party domains in CSP.
- Do not put tokens/session identifiers in URLs or analytics events.
- Limit collected data and retention durations.
- Respect consent and privacy settings per product/legal requirements.
- Evaluate server-side tracking as a distinct data processing activity rather than treating it as a harmless substitute for cookies.

## 19. Cookie prefixes and protective attributes

First-party session cookies can use the `__Host-` prefix:

```http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

`__Host-` requires:

- `Secure`.
- `Path=/`.
- No `Domain` attribute.

This restricts the cookie to the issuing host, reducing certain broad-domain cookie risks across subdomains.

Cookies for cross-site partitioned widgets can use:

```http
Set-Cookie: __Host-widget=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Cookie prefixes and attributes require browser support. Verify actual cookies in DevTools; servers should not assume every browser accepts every new attribute.

Do not place session cookies into `localStorage` just to evade third-party cookie blocking. JavaScript can read `localStorage`, increasing XSS impact without safely solving privacy partitioning.

## 20. Logout and revoking embedded state

A service may be signed in at top-level context while simultaneously appearing in multiple iframes. On logout, the application must determine:

- Which server sessions need to be revoked.
- Which first-party cookies need to be expired.
- Which top-level sites may still hold partitioned cookies.
- Which tokens or state are held in memory/storage.
- Whether open iframes need to receive logout notifications.

Deleting a cookie in one partition does not necessarily delete cookies in other partitions. Server-side session revocation is a critical layer to prevent stale sessions from continuing to work.

Example of deleting a host-only cookie:

```http
Set-Cookie: __Host-widget=; Path=/; Secure; HttpOnly; SameSite=None; Partitioned; Max-Age=0
```

To delete a cookie, the identifying attributes must match the cookie as created. For partitioned cookies, the deletion must happen in the matching partition context; do not assume a single top-level response clears all cookie partitions.

## 21. Server configuration for CHIPS and credentialed CORS

Example widget endpoint returning a partitioned cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-widget=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
Access-Control-Allow-Origin: https://shop.example
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json
```

This response illustrates independent layers:

- `Set-Cookie` asks the browser to store the cookie with the given attributes.
- `Partitioned` requests cookie state separation per partition.
- CORS permits the listed origin to read the response when credentials mode matches.
- `Cache-Control` restricts caching of personalized responses.

Do not reflect `Origin` arbitrarily. The backend must check an allowlist before returning `Access-Control-Allow-Origin`. If the widget is embedded across multiple top-level sites, CORS responses must handle origins via an approved configuration and caches must vary properly.

## 22. Testing third-party cookies with DevTools

Practice on staging/lab using two registrable domains you control, e.g. `https://shop.example.test` and `https://widget.partner.test`. Use synthetic cookies, never real sessions.

### Step 1 — Create first-party and embedded contexts

Open the widget in a top-level tab, then embed the same widget inside an iframe on the other site. Note the top-level site and embedded origin.

### Step 2 — Set test cookies

Test these cookies:

- `SameSite=Lax; Secure`.
- `SameSite=None; Secure`.
- `SameSite=None; Secure; Partitioned`.

Open DevTools → Application/Storage → Cookies. Inspect attributes and blocked/partitioned status if displayed by the browser.

### Step 3 — Observe requests

Open Network and select requests to the widget host. Check:

- Whether the request sends the `Cookie` header.
- Which cookies are blocked and the reason shown by the browser.
- Whether the `Set-Cookie` response is stored.
- Whether the request belongs to the expected top-level site/partition.

### Step 4 — Enable third-party cookie blocking

Change browser privacy settings or use an appropriate test mode. Reload the iframe and compare with the top-level context. Do not draw conclusions from a single browser.

### Step 5 — Test partitioning

Embed the widget in two different top-level sites. Write test data into widget storage and check whether each context receives separate state. Test a cookie with `Partitioned` if the browser supports it.

### Step 6 — Test the Storage Access API

Test `hasStorageAccess()` and `requestStorageAccess()` inside the iframe after an appropriate user interaction. Observe permissions, errors, and fallbacks when the browser denies access.

### Step 7 — Separate CORS from cookie policy

Keep CORS valid while blocking third-party cookies; then allow cookies while breaking ACAO. Observe the two distinct errors: cookies not sent vs. JavaScript unable to read the response.

## 23. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cookie exists at top level but disappears in iframe | Third-party cookie blocked or different partition | Check browser privacy policy, CHIPS, and Storage Access API |
| `SameSite=None` yet cookie is still blocked | Missing `Secure`, browser blocks third-party, or cookie mismatch | Check `Set-Cookie` and blocked reason |
| Widget has different state on two websites | Storage/cookie partitioning by top-level site | Design per-site independent state or first-party flow |
| Fetch `include` yet no `Cookie` header | Cookie policy/partitioning excludes cookie before sending | Check request context and cookie jar |
| Cookie is sent yet Fetch reports CORS error | Response missing ACAO/ACAC or origin mismatch | Fix CORS allowlist and credentials response |
| Storage Access API rejects | Missing user activation, unmet conditions, or unsupported browser | Present a top-level login fallback |
| Embedded login disappears after switching browsers | Differing browser policy or partition behavior | Do not rely on unpartitioned third-party cookies |
| CHIPS cookie does not appear | Unsupported browser or invalid attributes/syntax | Feature-test and inspect DevTools |
| Logout at top level yet iframe retains state | Partitioned state or unrevoked server session | Revoke session server-side and handle each partition |
| CORS works yet `localStorage` remains unreadable | CORS does not grant cross-origin storage access | Use authorized APIs or a data-sharing protocol |

## 24. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Cross-origin is always third-party." | Subdomains can be cross-origin yet same-site. |
| "SameSite=None guarantees the cookie is sent." | Browsers may still block third-party cookies or require partitioning/access. |
| "Fetch include bypasses cookie blocking." | `include` only permits credentials per Fetch; browser privacy policies still apply. |
| "CORS enables cookies." | CORS permits reading responses; cookie policy decides whether cookies are sent/stored. |
| "Partitioned cookies are shared across all websites." | Cookies are separated by partition key/top-level site. |
| "Storage Access API always grants access when called." | Browsers may require conditions/gestures or deny access. |
| "Third-party cookie blocking eliminates all tracking." | Fingerprinting, login identifiers, and server-side correlation can still exist. |
| "A broad cookie Domain makes subdomains same-origin." | Cookie scope does not change the origin tuple or SOP. |
| "Deleting a cookie in one place deletes all partitions." | Partitioned state may need handling per partition; server-side revocation remains critical. |
| "Third-party cookie blocking is CSRF protection." | Endpoints still need CSRF tokens, `SameSite`, and server-side authorization. |

## 25. Third-party cookie integration design checklist

- Identify top-level site and embedded site for each flow.
- Distinguish origin from schemeful site; do not use the terms interchangeably.
- Do not rely on unpartitioned third-party cookies to maintain cross-site logins.
- Use first-party cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`.
- Use `SameSite=None; Secure` only when a cross-site context is genuinely required.
- Evaluate CHIPS/Partitioned cookies if the widget needs independent state per top-level site.
- Use the Storage Access API conditionally, after user interaction, and with a fallback.
- Prefer top-level redirects, authorization code, or FedCM for appropriate federated logins.
- Keep CORS, cookie policy, SOP, and storage access as separate layers.
- Do not reflect `Origin` arbitrarily; use an allowlist and `Vary: Origin`.
- Protect cookie-authenticated endpoints against CSRF.
- Do not pass tokens/session secrets through URLs, logs, or analytics.
- Bound tracking, collected data, and retention durations.
- Revoke sessions server-side on logout; handle partitioned cookies in the appropriate context.
- Test across multiple browsers, private modes, third-party blocking, and different top-level sites.

## 26. Self-check questions

1. By what context is a third-party cookie determined?
2. How do origin, schemeful site, and top-level site differ?
3. Why can two subdomains be cross-origin yet same-site?
4. What does `SameSite=None; Secure` permit, and what does it not guarantee?
5. In what ways can browsers block third-party cookies?
6. How does storage partitioning help limit cross-site tracking?
7. What are CHIPS and the `Partitioned` attribute used for?
8. How does a partitioned cookie differ from an unpartitioned cookie?
9. Under what conditions does the Storage Access API operate?
10. Why does Fetch `credentials: include` not bypass third-party cookie blocking?
11. How does CORS differ from cookie policy and storage access?
12. Why does third-party cookie blocking not replace CSRF protection?
13. What flows can replace embedded login?
14. Why is server-side session revocation necessary on logout?
15. What should be observed in DevTools to determine why a cookie was blocked?

**Remember:** Third-party cookies are determined by the top-level site context and the request's site, not by hostname alone. `SameSite`, browser blocking, and storage partitioning can prevent cookies from being sent or isolate them per top-level site. CHIPS supports partitioned cookies for widgets; the Storage Access API can grant unpartitioned access under browser-permitted conditions. CORS does not unlock cookies/storage, and Fetch `include` does not bypass privacy policies. Favor first-party sessions, partitioned state where suitable, top-level/FedCM login flows, and server-side CSRF protection.
