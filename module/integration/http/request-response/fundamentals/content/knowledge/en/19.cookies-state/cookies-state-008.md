# SameSite and the Relationship Between Site and Origin

A user logs into `https://app.example.com`. The browser has stored a session cookie `sid`, yet when the user opens a link from another website, loads an iframe, or the app calls an API at `https://api.example.com`, the cookie **may or may not be sent** depending on **the request's site context**, not just the target URL's hostname. The **`SameSite` attribute of `Set-Cookie`** restricts situations where the browser automatically attaches cookies to requests originating from **cross-site contexts**, thereby reducing certain CSRF and cross-site tracking risks.

Three key values:

- **`SameSite=Strict`**: strongest restriction; the cookie is sent only in contexts the browser classifies as **same-site** under its algorithm.
- **`SameSite=Lax`**: allows same-site requests and, under certain conditions, some **top-level cross-site navigations** using safe methods like GET.
- **`SameSite=None`**: omits the same-site restriction of Strict/Lax; modern browsers normally require **`Secure`** and may still apply third-party cookie blocking/partitioning policies.

The easiest pitfall: **`site` is not `origin`**. Two URLs `https://app.example.com` and `https://api.example.com` are typically **same-site yet cross-origin**; conversely, `https://app.example.com` and `http://app.example.com` share a hostname yet under the modern **schemeful same-site** model are considered **cross-site** because their schemes differ. `SameSite` is not a substitute for `CORS` or authentication/authorization.

This lesson belongs to the **Cookies and State** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module scope, we trace the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing reading messages and analyzing caching, redirects, content negotiation, and transport errors for semantically accurate client–server communication. The focus is **site/origin relationships, context-based cookie selection, and SameSite security boundaries**.

After this lesson, you will be able to:

1. Compute **origin = scheme + host + port** and determine **schemeful site** from scheme and **registrable domain** based on the Public Suffix List.
2. Distinguish `same-origin`, `same-site`, `cross-origin`, and `cross-site` across subdomain, port, scheme, and public suffix examples.
3. Read `Set-Cookie` and predict when `Strict`, `Lax`, or `None` can allow cookies in navigations, forms, fetch/XHR, or iframes.
4. Understand the difference between **explicitly declared SameSite** and **omitted SameSite**, including compatibility default exceptions in some browsers.
5. Analyze `Domain`/host-only, `Path`, `Secure`, `HttpOnly`, cookie age, `SameSite`, cookie partitioning, and Fetch credentials independently.
6. Understand why **CORS allowing response reads does not mean cookies were sent**, and why SameSite does not block CSRF from every subdomain.
7. Design secure login, SSO/OAuth callback, BFF, logout, and cross-origin API flows.
8. Verify with DevTools, sample requests/responses, cURL, and Java without exposing real SIDs.

## 1. Why distinguish "site" from "origin"?

Browsers use **origin** to enforce many web isolation policies, most notably the same-origin policy and CORS. Meanwhile, SameSite cookies evaluate the **site** relationship between the request-initiating context and the target resource, using the user agent's *site for cookies* algorithm.

| Concept | Primary Components | Used For |
|---|---|---|
| **Origin** | Scheme + hostname + effective port | Same-origin policy, CORS, response read permission, many Web APIs |
| **Schemeful site** | Scheme + registrable domain (or fallback rules) | SameSite cookies, site context, certain privacy policies |
| **Host** | Machine name in URL, e.g., `api.example.com` | Host-only/Domain cookie matching |
| **Domain cookie** | Valid `Domain=example.com` | Selects which request hosts receive the cookie |
| **Top-level site** | Site of the top-level page (context-aware) | Distinguishing first-party/third-party and partitioning |
| **Site for cookies** | Site computed by UA from client/ancestor/navigational context | Deciding whether request is same-site or cross-site for SameSite |

**Being owned by the same organization does not make two URLs the same origin or site.** Conversely, multiple subdomains of the same registrable domain can be same-site yet operated by teams/partners with differing trust levels.

### 1.1. Introductory examples

Suppose the user is on `https://app.example.com/dashboard`:

- Calling `https://app.example.com/api/me`: **same-origin and same-site**.
- Calling `https://api.example.com/me`: **cross-origin yet same-site**.
- Calling `https://evil.example.net/collect`: **cross-origin and cross-site**.
- Calling `http://app.example.com/me`: **cross-origin and cross-site under schemeful site**, plus an insecure HTTP URL.
- Calling `https://app.example.com:8443/api/me` from default port 443 origin: **cross-origin yet same-site**.

These are foundational URL classifications. For real requests, browsers also evaluate **initiator origin, site for cookies, redirect chains, sandboxed/opaque origins, and ancestor contexts**; not everything can be deduced solely from two hostnames.

## 2. Origin: scheme, host, and port

A web origin is typically represented as:

```text
origin = (scheme, host, port)

https://app.example.com             -> (https, app.example.com, 443)
https://app.example.com:443         -> (https, app.example.com, 443)
https://app.example.com:8443        -> (https, app.example.com, 8443)
http://app.example.com              -> (http,  app.example.com, 80)
https://api.example.com             -> (https, api.example.com, 443)
```

Two origins match when **scheme, host, and effective port all match**; differing on any component makes them **cross-origin**.

### 2.1. Origins with different ports

A page at `https://app.example.com` calls `https://app.example.com:8443`: hostname and scheme match, yet port differs, so the browser treats it as a **cross-origin request**. CORS may be needed if frontend scripts read the response. **Cookies do not use port as a boundary like origins do**, so eligible cookies can still go along if other policies allow.

### 2.2. Origins with different subdomains

`https://app.example.com` and `https://api.example.com` are two distinct origins because their hostnames differ. An API response cannot be read by JavaScript on app unless same-origin/CORS policies allow, even though the two URLs are **same-site**.

### 2.3. Origins with different schemes

`http://app.example.com` and `https://app.example.com` have different origins. TLS/`Secure` also govern whether cookies go along; never treat an HTTP request as secure merely because it shares the hostname.

## 3. Registrable domain and the Public Suffix List

To understand **site**, you cannot always just take **the last two labels of a hostname**:

```text
shop.example.com     -> registrable domain is usually example.com
shop.example.co.uk   -> registrable domain is usually example.co.uk
```

`co.uk` is a public suffix. Taking the last two labels of `shop.example.co.uk` yields `co.uk`, under which many unrelated organizations register domains.

Browsers typically rely on the **Public Suffix List (PSL)** or equivalent rules to determine the registrable domain/eTLD+1 for common web hostnames. The PSL can also list domains operated by providers allowing third parties to register subdomains; results must follow the user agent's policy/library.

### 3.1. eTLD+1 is shorthand, not naive string splitting

`eTLD+1` means the effective top-level domain (public suffix) plus one label to the left forming a registrable domain under applicable rules.

| Host | Typical Public Suffix | Registrable Domain |
|---|---|---|
| `app.example.com` | `com` | `example.com` |
| `api.example.com` | `com` | `example.com` |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` |
| `docs.example.co.uk` | `co.uk` | `example.co.uk` |

Never write `hostname.split(".").slice(-2)` to decide SameSite or Domain cookies for arbitrary domains. For `localhost`, IP literals, file URLs, or certain opaque origins, algorithms have special branches; consult standards/user agents instead of blindly applying eTLD+1.

## 4. Schemeful site: scheme is also part of a site

Under modern browsers' **schemeful same-site** model, a site typically takes the form:

```text
site = (scheme, registrable domain)

https://app.example.com  -> (https, example.com)
https://api.example.com  -> (https, example.com)
http://app.example.com   -> (http,  example.com)
https://docs.example.net -> (https, example.net)
```

Thus, `https://app.example.com` and `https://api.example.com` are **same-site**, while `http://app.example.com` and `https://app.example.com` **differ in scheme and are therefore cross-site** in this model.

### 4.1. Site does not include port like origin does

| URL A | URL B | Same-origin? | Schemeful same-site? |
|---|---|---|---|
| `https://app.example.com` | `https://app.example.com/api` | Yes | Yes |
| `https://app.example.com` | `https://api.example.com` | **No** | **Yes** |
| `https://app.example.com` | `https://app.example.com:8443` | **No** | **Yes** |
| `https://app.example.com` | `http://app.example.com` | **No** | **No** |
| `https://app.example.com` | `https://example.com` | **No** | **Yes** |
| `https://shop.example.co.uk` | `https://docs.example.co.uk` | **No** | **Yes** |
| `https://shop.example.co.uk` | `https://shop.other.co.uk` | **No** | **No** |
| `https://app.example.com` | `https://app.example.net` | **No** | **No** |

Rows in this table compare **two ordinary URLs** and do not exhaustively describe cookie selection when a request undergoes redirects or originates inside an iframe with different ancestor sites.

### 4.2. Schemeful site and HTTP → HTTPS transitions

If a site has an HTTP page loading HTTPS resources on the same hostname, the request may be treated as **cross-site** under the schemeful model. That does not mean dropping SameSite to support legacy HTTP. Production designs should use consistent HTTPS, certificate validation, `Secure` cookies, and HSTS where appropriate.

## 5. Site for cookies: not always just the target URL

A request has a **target URL** and a **request-initiating context**. When evaluating SameSite, the browser computes the relationship between sites in that context, not merely asking "does target share a domain with target?"

Three distinct scenarios:

1. User is on `https://app.example.com`, script calls `https://api.example.com`. Both hosts can be **same-site**.
2. User is on `https://evil.test`, which submits a form or embeds an iframe to `https://app.example.com`. Though the target URL is app, the request originates in a **cross-site context**.
3. User visits an app page embedded in an iframe on `https://portal.other.test`. Some *site for cookies* decisions depend on the **top-level site and ancestor chain**, not just the app frame's origin.

### 5.1. Top-level navigation differs from subresources

- **Top-level navigation:** user clicks a link or the browser navigates the **top-level page** to a new URL.
- **Subresource request:** scripts, images, fonts, iframes, or data loaded within an open page's context.
- **Iframe navigation:** navigating a **nested browsing context**, not a top-level navigation merely because the iframe content has its own address.
- **fetch/XHR:** script-initiated requests, governed by their own credentials mode and SOP/CORS rules.

This distinction **determines the allowance branch of `SameSite=Lax`** for cross-site requests. Not every GET is allowed by Lax; *a cross-site GET via fetch or image* differs from *a top-level cross-site GET navigation*.

### 5.2. Two-check decision diagram

```mermaid
flowchart TD
    A["Page/program initiates request"] --> B["Browser computes site for cookies"]
    C["Target request URL"] --> D["Browser determines target site"]
    B --> E{"Context classified same-site?"}
    D --> E
    E -->|Yes| F["SameSite gate may allow Strict/Lax/None"]
    E -->|No| G{"Lax cookie and top-level navigation with safe method?"}
    G -->|Yes| H["Lax may allow; Strict still blocks"]
    G -->|No| I["Only None can pass SameSite gate"]
    F --> J["Continue checking Domain/Path/Secure/expiry/policy"]
    H --> J
    I --> J
    J --> K{"Cookie selected by browser?"}
    K -->|Yes| L["Request Cookie: name=value"]
    K -->|No| M["Omit cookie"]
```

This diagram highlights the core learning rules. Real implementations also involve redirect taint, default-Lax compatibility, browser policies, and extra conditions; the "None may" branch **does not mean the browser guarantees sending** in third-party contexts.

## 6. SameSite is written in Set-Cookie, never in request Cookie

Server sends:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Strict
Set-Cookie: widget=opaque-id; Path=/; Secure; SameSite=None
Cache-Control: no-store

```

The browser stores metadata if Set-Cookie is valid and policy allows. When constructing a request, cookies are selected **by request context, URL, and attributes**, then sent:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id; locale=vi

```

Request `Cookie` **does not carry back** strings like `SameSite=Lax`, `SameSite=Strict`, or `SameSite=None`. The server cannot tell just from `Cookie: __Host-sid=...` which SameSite attribute the user agent enforced, or whether the request even came from a standard browser.

### 6.1. SameSite is a cookie attribute, not a universal credential header

A token sent in `Authorization: Bearer ...` **is not governed by SameSite cookie attributes**. A non-browser HTTP client can craft Cookie manually. Servers must always authenticate/authorize based on a trust model, never treating SameSite as proof a request came from a trusted source.

### 6.2. Multiple cookies, multiple Set-Cookie response fields

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Strict
```

Never fold multiple `Set-Cookie` response headers with commas like a list-valued header; `Expires` can also contain commas inside its date string.

## 7. SameSite=Strict: prioritizing cross-site restriction

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Strict
```

A Strict cookie **can be sent** in eligible same-site contexts, yet **is normally withheld** on requests classified by the browser as cross-site—even if it is a **top-level GET navigation** from another website.

For example, a user on `https://news.example.net` clicks:

```html
<a href="https://app.example.com/account">Open account</a>
```

The first request to app during this cross-site navigation normally **omits the Strict cookie**. The user might see an unauthenticated view on initial load, even though the browser still holds the Strict cookie and can send it on subsequent same-site requests.

### 7.1. Strict is still sent on cross-origin yet same-site requests

If `https://app.example.com` calls `https://api.example.com`, assuming **the cookie belongs to the API host or has a Domain scope covering the API** and other conditions match, `SameSite=Strict` can still be selected by the browser. **Strict checks site, not requiring same-origin.**

### 7.2. Strict and UX

Strict fits when protecting sensitive flows where the system accepts that **cross-site entries/navigations** lack the session cookie on the very first request. However, login redirects, deep links, or links from emails/external sites may require explicit design:

- Never blindly downgrade a cookie to None just because a deep-link request lacked an SID.
- Consider multi-tier session architectures or flows that establish sessions in an appropriate context.
- Test full redirect/SSO callbacks and real browser behavior.
- The server still enforces authorization on every operation.

### 7.3. Strict does not prevent CSRF from sibling subdomains

If a subdomain `preview.example.com` is controlled by an attacker, requests initiated from that page to `app.example.com` can be classified by the browser as **same-site** under schemeful site `https://example.com`. Strict cookies can still be sent if host/path/credentials and other conditions permit. Hence **SameSite does not isolate subdomains with differing trust levels**.

## 8. SameSite=Lax: pragmatic default for many session flows

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Lax permits cookies in same-site contexts and **certain cross-site top-level navigations using safe methods**. A key example is clicking a GET link from another website to the app.

### 8.1. Cross-site top-level GET navigation

While on `https://blog.other.net`, a user clicks:

```html
<a href="https://app.example.com/account">View account</a>
```

With `SameSite=Lax`, the browser **can send the eligible session cookie** on the top-level GET navigation (subject to remaining conditions). Thus Lax reduces Strict's UX friction for inbound links.

### 8.2. Cross-site subresource GET differs from top-level navigation

When an attacker-hosted page embeds:

```html
<img src="https://app.example.com/track">
<iframe src="https://app.example.com/account"></iframe>
```

these are **not** top-level navigations to the app. In ordinary cross-site contexts, **Lax cookies are withheld** for such requests despite the GET method. This is frequently misunderstood as "Lax allows all GETs."

### 8.3. Cross-site fetch GET also does not get the top-level exception

```javascript
// Script running on https://evil.test:
fetch("https://app.example.com/account", {
  method: "GET",
  credentials: "include"
});
```

`credentials: "include"` does not turn a cross-site fetch into a top-level navigation. Lax cookies **are normally omitted** in this context even though the HTTP method is GET. CORS also governs whether the script can read the response, yet **cannot force a Lax cookie past the SameSite restriction**.

### 8.4. Cross-site POST forms do not get the explicit Lax exception

```html
<form action="https://app.example.com/transfer" method="POST">
  <input name="amount" value="100">
  <button type="submit">Send</button>
</form>
```

This is a cross-site POST. A cookie with **explicit `SameSite=Lax`** is normally **not sent** because POST is not a safe method. Do not assume the transfer endpoint is automatically safe: the system still needs CSRF protection and permission checks because browser defaults/edge cases, sibling subdomains, or other credential paths may exist.


## 9. Default when SameSite is omitted: never expect identical behavior across browsers

Example cookie omitting the attribute:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly
```

Many modern browsers apply a **Lax-by-default** policy: cookies omitting SameSite are treated *similarly* to Lax. However, never equate that absolutely with an **explicitly set `SameSite=Lax` cookie**.

### 9.1. "Lax-allowing-unsafe" exception when SameSite is omitted

For compatibility, some browsers apply a relaxed default version of Lax **for newly set cookies**: allowing the cookie on certain **top-level cross-site navigations using unsafe methods** (such as POST) during a short window, often described as **roughly two minutes**.

Example scenario:

```text
T0: app.example.com returns Set-Cookie sid=...; Secure; HttpOnly
    (SameSite OMITTED).

T0 + 30 seconds:
    A top-level cross-site POST navigation to app.example.com.

Some browsers may send the newly set cookie here
under the Default/Lax-allowing-unsafe policy.
```

Limitations:

- This is **compatibility behavior of certain user agents**, not guaranteed across all browsers/versions.
- The exception applies to cookies **omitting SameSite**, and **is not applied by default to explicit `SameSite=Lax`**.
- Never rely on it to build SSO/CSRF flows, as behavior can vary by browser and cookie creation age.
- Never assume every new POST, iframe POST, or fetch POST is relaxed.
- **Explicitly declare SameSite**, enforce server-side CSRF protection, and test real callbacks/redirects.

### 9.2. Unknown/invalid SameSite is not a reliable security policy

Using malformed syntax or values unrecognized by the user agent leads to fallback behavior that differs across implementations and eras. Never assume `SameSite=Off` equals `None`. Use only `Strict`, `Lax`, or `None` per applicable standards/client docs, with `Secure` when required.

### 9.3. Never rely on defaults in place of design decisions

For SIDs:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

explicitly specifying Lax gives more consistent behavior than relying on defaults. Still, choosing among Lax/Strict/None must rest on actual flows and your threat model.

## 10. SameSite=None: removes same-site gate, not all other restrictions

Cookie:

```http
Set-Cookie: widgetState=opaque-id; Path=/; Secure; HttpOnly; SameSite=None
```

`None` means the cookie can be considered for sending in **cross-site contexts**, not blocked solely by Strict/Lax gates. It may be needed for certain embedded widgets or genuinely cross-site identity flows.

**However, None does not mean "always send the cookie":**

1. Modern browsers usually require **`SameSite=None` paired with `Secure`**, set from an appropriate secure context.
2. The cookie must remain unexpired and **Domain/Path** must match the request URL.
3. The request must travel over a channel satisfying `Secure`.
4. Fetch/XHR must also use an eligible **credentials mode**.
5. Browser privacy policies can block **third-party cookies**.
6. `Partitioned` cookies, if used, apply only within their permitted partition.
7. User settings, browser extensions, and storage caps can exclude the cookie.

### 10.1. None without Secure may be rejected

```http
Set-Cookie: widgetState=x; Path=/; SameSite=None
```

Many modern browsers block this Set-Cookie when Secure is missing. Never "fix" it by dropping `SameSite=None` expecting third-party usage to work; configure HTTPS and check privacy restrictions.

### 10.2. None is not an authentication method

`SameSite=None; Secure; HttpOnly` does not prove an SID was not stolen, does not make the server automatically check permissions, does not prevent XSS, and **increases the likelihood of cookies appearing on cross-site requests**. If used to authenticate via iframes, CSRF protection and proper third-party privacy/partitioning handling are required.

## 11. Behavior matrix of Strict/Lax/None by request type

Assumptions:

- User already holds cookies for `https://app.example.com`; all cookies are unexpired, match Domain/Path/Secure, and are not blocked by browser privacy policies or partitions.
- Request originates from **`https://other.test`**, which is **cross-site** with `https://app.example.com`.
- **None** includes `Secure` and was accepted by the browser.
- Table describes the **SameSite gate**, not proving the request succeeds or JS can read the response.

| Cross-site Request Context | `Strict` | Explicit `Lax` | `None` |
|---|---|---|---|
| Top-level navigation via **GET** link | No | **Possibly** | **Possibly** |
| Top-level navigation via **POST** form | No | No under standard Lax exception | **Possibly** |
| `fetch` GET to app | No | No | **Possibly**, with right credentials mode |
| `fetch` POST to app | No | No | **Possibly**, with right credentials mode |
| `<img src=...>` GET | No | No | **Possibly** |
| `<iframe src=...>` navigation GET | No | No | **Possibly** |
| Font/script/subresource load | No | No | **Possibly** |
| Navigation classified **same-site** by browser | Possibly | Possibly | Possibly |

Two vital reminders: **Lax allows top-level cross-site navigation using safe methods**, not every GET; and "None possibly" **does not account for browser third-party cookie blocking**. When a request changes method/URL through redirects, evaluate the **redirect context** as well instead of treating this table as an absolute formula for complex redirect chains.

### 11.1. How to distinguish navigation from resource loads

```html
<!-- Page https://other.test -->
<a href="https://app.example.com/account">
  Open account page (top-level on default click)
</a>

<img src="https://app.example.com/pixel" alt="">

<iframe src="https://app.example.com/embedded"></iframe>
```

Although all three can use GET, only the link navigating the top-level page is a **top-level navigation** on a standard click. `target`, sandboxing, script navigation, and browsing context can alter the actual navigation type; inspect in DevTools.

## 12. Browsers select cookies across multiple independent conditions

Browsers do not look solely at SameSite to attach `Cookie`. They evaluate simultaneously:

```mermaid
flowchart TD
    A["Set-Cookie accepted/stored?"] --> B{"Unexpired and right partition?"}
    B -->|No| X["Omit"]
    B -->|Yes| C{"Host-only/Domain match?"}
    C -->|No| X
    C -->|Yes| D{"Path-match?"}
    D -->|No| X
    D -->|Yes| E{"Secure and eligible channel?"}
    E -->|No| X
    E -->|Yes| F{"SameSite gate allows context?"}
    F -->|No| X
    F -->|Yes| G{"Credentials/privacy/user policy allow?"}
    G -->|No| X
    G -->|Yes| H["Attach Cookie name=value to HTTP request"]
    H --> I["Server validates SID and checks permissions"]
```

The diagram shows **independent condition layers** for debugging, not the exact step-by-step order of every browser. When a cookie is missing, pinpoint **which condition blocked it** rather than blaming SameSite by default.

### 12.1. Domain and site both involve "domains" yet play different roles

Suppose a response from `api.example.com` sets:

```http
Set-Cookie: apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Strict
```

With no Domain, the cookie is **host-only for api.example.com**. Same-site page `app.example.com` calls the API via fetch with `credentials: "include"`; the browser **can send the API's Strict cookie** because the target request matches the host and the context is same-site.

Conversely, a host-only cookie **of app.example.com** is not automatically sent to the API just because both share a site. **Site matching never relaxes host matching.**

### 12.2. Path and lifetime

`Path=/billing` never matches `/cart`, regardless of SameSite. `Max-Age=0` expires the cookie immediately, regardless of Strict/Lax/None. `Expires` and backend session TTL are two separate clocks; a session may be revoked while the browser still holds the cookie.

## 13. Cross-origin yet same-site: frontend calling API

Consider:

```text
Frontend page: https://app.example.com
API:           https://api.example.com
```

The two origins differ, yet normally share the **schemeful site `https://example.com`**. After login, the API returns:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

This host-only cookie belongs to **api.example.com** because the API issued the response. When the frontend calls:

```javascript
const response = await fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Session missing, expired, or invalid.
} else if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

A `SameSite=Lax`, or even `Strict`, cookie **can be sent** because the context is same-site, assuming browser credentials/URL/policies align.

### 13.1. Why is credentials include needed despite being same-site?

`fetch` usually defaults to `credentials: "same-origin"`. **Same-site does not mean same-origin**: a request from app to api is still cross-origin, so by default it omits cross-origin credentials under that mode. `credentials: "include"` allows the browser to consider sending credentials to the API, without bypassing cookie scope/expiry/SameSite/Secure/privacy.

### 13.2. CORS is still required for JS to read the response

Example compliant API response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

Never use `Access-Control-Allow-Origin: *` to let scripts read a credentialed response under standard CORS. Yet **successful CORS does not prove the SID is valid or the user is authorized**; the backend still authenticates and authorizes.

### 13.3. CORS can still fail even when same-site

If the API omits the right `Access-Control-Allow-Origin`, the browser can block frontend scripts from reading the response even though **the request reached the server and may have carried the cookie**. Never describe the failure as "SameSite blocked the cookie" when the real issue is CORS response visibility.

### 13.4. Same-site with different ports still requires CORS

`https://app.example.com` calling `https://app.example.com:8443` is cross-origin even though same-site. For Fetch, never skip CORS just because the hostname matches.

## 14. Cross-site fetch: SameSite and CORS are two separate gates

Suppose JavaScript running on `https://partner.other.test` calls `https://app.example.com/api/me`:

```javascript
const response = await fetch("https://app.example.com/api/me", {
  credentials: "include",
  method: "GET"
});
```

The browser decides **whether to send the request with cookies** based on SameSite, host/path, Secure, credentials, and privacy policies. Afterward, **CORS** governs whether the script may read the response under appropriate conditions.

| Situation | Cookie Sent? | Can Script Read Response? |
|---|---|---|
| Strict cookie, cross-site fetch | Usually **no** | Depends on CORS, not readable just because Strict blocked cookie |
| Lax cookie, cross-site fetch GET | Usually **no** | Depends on CORS |
| None + Secure cookie, policy permits | **Possibly**, if include and scope match | Only if CORS allows credentialed responses |
| None cookie blocked by third-party policy | No per policy | May get uncredentialed response; still subject to CORS |

**CORS cannot force the browser to send a Lax cookie blocked by SameSite.** Likewise, sending a None cookie **does not let JS read the response** if CORS denies it.

### 14.1. Preflight OPTIONS does not validate cookies

For a cross-origin PATCH carrying custom headers, the browser may send an `OPTIONS` preflight:

```http
OPTIONS /profile HTTP/1.1
Host: app.example.com
Origin: https://partner.other.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type

```

Ordinary preflights **carry no credentials**; a succeeding preflight response only indicates CORS permission to proceed with the actual request. It **does not prove a valid session or PATCH permission**. Preflight caching via `Access-Control-Max-Age` is distinct from cookie `Max-Age` and HTTP response caching.

### 14.2. A CORS error does not always mean a POST did not run

For requests the browser can transmit to the server, the origin may already have processed/committed before the browser blocks JavaScript from reading the response due to CORS. Avoid blindly retrying non-idempotent POSTs just because the frontend saw a CORS error; reconcile the operation and use `Idempotency-Key` if supported by the API.

## 15. Iframes and third-party contexts: even None might not suffice

A page `https://merchant.example` embeds widget `https://payments.partner.test`:

```html
<iframe src="https://payments.partner.test/widget"></iframe>
```

From the perspective of top-level site `https://merchant.example`, the widget is **cross-site**. Partner cookies with `SameSite=Strict`/`Lax` are normally omitted for cross-site iframe navigations even though it uses GET. `SameSite=None; Secure` cookies can be considered, **yet browsers can restrict third-party cookies**.

### 15.1. Ancestor chain and site for cookies

If a page sharing the app's origin sits inside a **cross-site iframe**, fetch requests made by that embedded page **are not automatically treated as same-site** just because the request URL also matches the app. Browsers inspect the ancestor chain/top-level site when computing *site for cookies*. That is why widget flows must be tested inside the actual top-level embedding site rather than opening the iframe URL directly in its own tab.

### 15.2. Storage Access API and policies for embedded content

Some browsers offer mechanisms like the **Storage Access API** to request cookie access inside embedded contexts subject to conditions and user interaction. Support, UX, and restrictions vary; never treat `SameSite=None` or an API call as a guarantee an iframe always gets a session.

### 15.3. Never pass SIDs via query strings to "fix" SameSite

Security anti-pattern:

```http
GET /widget?sid=real-secret HTTP/1.1
Host: payments.partner.test

```

SIDs in URLs can leak via logs, history, analytics, and referrers under certain conditions. Use an auth/session flow suited to cross-site embedding, with origin limits, CSRF defense, and privacy policy compliance.

## 16. Partitioned cookies: top-level site can be part of the storage key

Some browsers support **CHIPS/`Partitioned`**:

```http
Set-Cookie: widgetState=opaque-id; Path=/; Secure; SameSite=None; Partitioned
```

Beyond cookie host/domain/path, the user agent can store the cookie keyed by a **partition key** tied to the top-level site. When the same widget from `payments.partner.test` is embedded on two different websites, cookies can **differ by top-level site**, even with identical cookie name and target URL.

### 16.1. Partitioned differs from SameSite

- `SameSite` governs **same-site/cross-site request context** and cookie-sending eligibility.
- `Partitioned` isolates the **state/cookie store** by an extra context key on supporting clients.
- `Secure` remains an essential requirement, and `SameSite=None` is typically used for real cross-site widgets, yet **not every browser supports it identically**.
- `Domain`/`Path` still must match; partitioning does not turn host A's cookie into host B's cookie.

### 16.2. Never treat Partitioned as a bypass for CORS/authorization

A properly selected partitioned cookie does not make cross-origin responses readable, does not prove user permissions, and does not bypass CSRF rules. It is a browser-side state isolation mechanism, not an authentication signature.

## 17. Redirects and SameSite: look beyond just the final URL

A request might go through:

```text
https://portal.other.test
  └─ click link → https://login.idp.test/start
                  └─ 302 → https://app.example.com/callback
                             └─ 303 → /account
```

These hops can involve cross-site navigations and method changes. Strict/Lax/None cookies are evaluated by the browser according to **site context and redirect handling**, not simply "if final Location matches app, send all Strict cookies."

### 17.1. Redirect 303 differs from 307/308 in method

| Response | Key Behavior |
|---|---|
| `301`/`302` | Legacy compatibility rules; some POSTs convert to GET when following |
| `303 See Other` | Directs client to GET the result after POST |
| `307 Temporary Redirect` | Preserves method and body |
| `308 Permanent Redirect` | Preserves method and body, permanent redirect |

A cross-site **POST** top-level navigation kept as POST by 307/308 may fail Lax conditions; if converted to GET via 303, cookie eligibility still depends on the redirect chain and browser semantics. **Never use redirects as a trick to bypass SameSite.**

### 17.2. HttpOnly and 3xx responses

`Set-Cookie` can appear on 3xx responses and be processed per browser cookie policy. On the subsequent hop, the user agent **re-selects cookies by target URL and context**, rather than copying the previous request's `Cookie` to a new host.

### 17.3. HTTPS → HTTP changes site and security

Under schemeful site, switching `https` to `http` can change the same-site evaluation and withhold `Secure` cookies. Never design auth flows relying on HTTP downgrades; consistent HTTPS, certificate validation, and HSTS are the right path.

## 18. OAuth/OIDC callbacks: Lax usually fits GET callbacks, form_post needs review

Application `https://app.example.com` redirects users to identity provider `https://idp.identity.test`. After authentication, the IdP redirects back to the app's callback.

### 18.1. Authorization Code callback via top-level GET

Flows commonly use a callback URL like:

```text
GET https://app.example.com/oauth/callback?code=...&state=...
```

This can be a **cross-site top-level navigation via GET**. A `SameSite=Lax` cookie linking login/correlation state **can be sent** under the Lax exception if other conditions match. A `Strict` cookie may be withheld on the first cross-site callback hop.

Still, the callback must verify **`state`, PKCE, redirect URI, nonce when required, token validation**, and other OIDC/OAuth constraints. SameSite does not replace those checks.

### 18.2. Form Post response mode

Some flows use a **cross-site top-level POST** to the callback:

```http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=example-code&state=example-state
```

An explicit `SameSite=Lax` cookie is normally **not sent** on this cross-site top-level POST, so a correlation cookie may be missing. Designs may need to adjust response mode, state management, or cookie policies (plus CSRF/third-party mitigations) **according to the threat model**, never relying on the two-minute default exception.

### 18.3. Successful login does not give every subdomain a session automatically

A host-only cookie of `idp.identity.test` is not automatically sent to `app.example.com`. The IdP returns a verified authentication result per flow; the app creates **its own session cookie for the app host**. Opening `Domain=example.com` to share an IdP SID across all apps **does not automatically create secure SSO**.

## 19. SameSite does not replace CSRF defense

CSRF happens when an untrusted page/origin causes a request to an application while the browser automatically attaches stored credentials, tricking the server into treating it as user intent. SameSite mitigates **some** cross-site requests, yet does not solve everything:

1. **Lax has a top-level GET exception**, so GET must stay safe.
2. **Cookies omitting SameSite** can trigger compatibility relaxation in some browsers.
3. **Same-site does not mean trustworthy**: a compromised sibling subdomain can still issue same-site requests.
4. Some flows need `SameSite=None` or encounter differing browser policies.
5. Users/clients are not necessarily standard browsers; custom Cookie headers can be crafted.
6. **XSS** at same-origin can call endpoints and read data; SameSite does not cure XSS.
7. Tokens in Authorization headers or other credentials are not directly governed by SameSite.

### 19.1. Deploying CSRF tokens per contract

Common patterns:

- **Synchronizer token pattern**: server generates a session-bound token and verifies it on unsafe requests.
- **Signed double-submit cookie**: signed token bound to session/context, verified properly server-side; avoid naive plaintext comparison easily broken by subdomain/cookie injection.
- **Origin/Referer/Fetch Metadata validation** where appropriate, noting headers can be absent/varied in some requests.
- **User confirmation/reauthentication** for sensitive operations.
- Independent XSS prevention and server-side authorization.

### 19.2. CSRF tokens and HttpOnly SIDs can coexist

An application can keep the **SID in an HttpOnly cookie** while delivering a separate CSRF token via HTML/JSON for the frontend to attach in a header. Never drop HttpOnly on the SID just so scripts can read a CSRF token.

### 19.3. GET must remain safe

Anti-pattern:

```http
GET /payments/42/confirm HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-id

```

If this GET **actually confirms payment**, it violates safe semantics. Cross-site top-level GETs can carry Lax cookies; browser prefetching/link scanners can also trigger GETs. Use appropriate unsafe methods, CSRF/authorization, and idempotency policies.


## 20. Same-site sibling subdomains do not mean the same trust level

Suppose a system operates these hosts:

```text
app.example.com      Transaction application
api.example.com      API
docs.example.com     CMS
preview.example.com  Contractor-operated environment
```

They may share the schemeful site `https://example.com` despite **different origins and different trust levels**. If `preview.example.com` is compromised, pages there can send **same-site requests** to `app.example.com`.

```html
<!-- Threat example from a less-trusted sibling subdomain -->
<form method="POST" action="https://app.example.com/settings/email">
  <input name="email" value="unwanted@example.invalid">
  <button type="submit">Submit</button>
</form>
```

If the user is logged into app, the browser **can send SameSite=Strict or Lax cookies** on this request because the site context is classified same-site and cookie scope matches. CORS does not block HTML form submissions or all state-changing requests.

### 20.1. SameSite differs from the same-origin policy

Scripts on preview **are not automatically allowed to read app's JSON responses** if SOP/CORS block them. However, the app server may **already have processed the POST** even though the external script cannot read the result. Thus:

- **SameSite**: partially governs *whether ambient cookies are sent*.
- **SOP/CORS**: partially governs *whether scripts can read responses*.
- **CSRF tokens, Origin validation, authorization**: protect *whether the operation executes*.

### 20.2. Domain cookies widen SID exposure

```http
Set-Cookie: sid=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Strict
```

This cookie can be sent to docs/preview on eligible requests despite Strict; the receiving server can read `Cookie`. `HttpOnly` only blocks page scripts from cookie APIs, **not hiding the SID from servers receiving HTTP requests**. For critical sessions, prefer host-only/`__Host-` and avoid broad Domains.

### 20.3. Cookie tossing/shadowing

A less trusted subdomain can attempt setting a Domain cookie with the same name as the SID. Request Cookie may hold duplicate names without original Domain/Path; a server parser picking the wrong pair can cause errors or fixation risks. **SameSite does not sign or verify cookie values.** Use session validation, rotation, tight scope, and legacy cookie cleanup.

## 21. What help do Sec-Fetch-Site, Origin, and Referer provide?

Some browsers send **Fetch Metadata** in requests:

```http
POST /transfer HTTP/1.1
Host: app.example.com
Origin: https://other.test
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Content-Type: application/x-www-form-urlencoded

amount=100
```

`Sec-Fetch-Site` can be:

| Value | General Interpretation |
|---|---|
| `same-origin` | Request classified as same-origin |
| `same-site` | Same site, not necessarily same origin |
| `cross-site` | Different site |
| `none` | Certain requests without a specific website initiator |

**`Sec-Fetch-Site: same-site` is not `SameSite=Lax`.** The former is request metadata; the latter is an attribute on response Set-Cookie evaluated by the browser when selecting cookies.

### 21.1. Origin differs from site

`Origin` contains an origin (scheme + host + port), not a registrable domain, and does not capture every detail of site for cookies. `Referer` can be truncated or omitted per `Referrer-Policy`. Never expect every GET/navigation to carry an Origin header.

### 21.2. Using them as defense in depth

A server can combine Fetch Metadata, Origin/Referer checks, CSRF tokens, and session validation to restrict unsafe requests. However:

1. Headers may be absent or vary by browser/client.
2. Custom clients can fabricate ordinary headers, so they **are not authentication**.
3. `same-site` could be an untrusted sibling subdomain.
4. CORS preflight does not prove the user is permitted to act.
5. Policies need explicit, tested exceptions for legitimate SSO, callbacks, and webhooks.

For sensitive transactions, **enforcing an exact allowed-origins check** may be necessary even when origins share a site.

## 22. Choosing SameSite for different cookies and flows

| Scenario | Candidate Value | Consequences to Test |
|---|---|---|
| Standard web app session | Explicit `Lax` | Inbound top-level GETs work; still must defend CSRF |
| Extra-sensitive session | `Strict` | First cross-site navigation may lack SID |
| Cross-site embedded widget | `None; Secure`, optionally `Partitioned` | Third-party blocking/permissions may still block |
| SPA app calling sibling subdomain API | `Lax`/`Strict` may suffice if same-site | Needs credentials include and cross-origin CORS |
| OAuth/OIDC GET callback | `Lax` can work for correlation | Must verify state, PKCE, and tokens |
| OAuth/OIDC form_post callback | Flow-specific design needed | Explicit Lax normally omitted on cross-site POST |
| Locale preference | `Lax` or `Strict` | Not a credential; consider sharing needs |
| BFF keeping SID on app host | Host-only + `Lax`/`Strict` | BFF still needs CSRF/XSS/authz/caching |

### 22.1. Never downgrade all session cookies to None for one callback

If a cross-site POST callback omits a Lax cookie, switching **all SIDs to None** increases ambient credentials in cross-site requests and still fails under third-party blocking. Review response mode, state validation, server correlation, the OAuth/OIDC threat model, and real tests.

### 22.2. BFF reduces cross-origin session cookies

A Backend for Frontend at `app.example.com` can hold an HttpOnly host-only SID, receive same-origin requests from the browser, and call internal APIs server-to-server. The BFF still must defend against CSRF, check permissions, protect tokens, and manage caching; it is an architectural choice, not an HTTP mandate.

## 23. Browser DevTools: inspecting site context and sent cookies

Use a **lab with synthetic data**—never include real SIDs in screenshots/bug reports. UI varies across browsers, usually offering Network and Application/Storage → Cookies.

1. Open the page at the **initiating origin**, noting the **top-level site** and iframe ancestors if any.
2. Inspect the target request URL: scheme, hostname, port, path, and method.
3. Classify same-origin/same-site using scheme + PSL registrable domain.
4. Note the request initiator, navigation/subresource/fetch type, and redirect chain.
5. Inspect the `Set-Cookie` response creating the cookie and whether `SameSite` is explicit.
6. Inspect the cookie jar: Domain/host-only, Path, Secure, HttpOnly, expiry, and partition.
7. In the actual Network request, check whether `Cookie` is present (by **name** only for real credentials).
8. If blocked, inspect the blocked reason: SameSite, third-party cookie policy, credentials mode, scope, or expiry.
9. If Cookie is present yet `401`, check SID validation; if `403`, check permissions.
10. On CORS errors, separate **whether the request was sent** from **whether the script could read the response**.
11. For redirects, inspect each hop/method and Cookie on **every** request.
12. Share only redacted metadata, never sending session values.

### 23.1. Comparing two tests

**A — same-site cross-origin:** `https://app.example.com` calls `https://api.example.com` via fetch with `credentials: "include"`. Strict/Lax cookies **of the API** can be sent; CORS is required for scripts to read responses.

**B — cross-site fetch:** `https://other.test` calls `https://api.example.com`. Lax/Strict cookies normally do not go along; None can if policy permits. CORS remains independent.

### 23.2. document.cookie is not proof of SameSite

HttpOnly session cookies never appear in `document.cookie` even when the browser sends them. Browser Fetch also filters `Set-Cookie` out of `Response.headers`, so `response.headers.get("Set-Cookie")` is normally `null`. Both are distinct from SameSite blocking a cookie.

## 24. Practicing with cURL: inspecting headers, not simulating browser SameSite

Example URLs are not guaranteed to exist; test only on authorized labs.

### 24.1. Viewing response headers

```bash
curl -i 'https://app.example.com/login'
```

Inspect `Set-Cookie`, `SameSite`, `Secure`, `Domain`, `Path`, status, and `Location`. GET login is not required to set cookies.

### 24.2. Recording a cookie jar with a demo account

```bash
curl -i \
  --cookie-jar cookies-samesite-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` normally selects POST. **Never enter real passwords on the command line** due to shell history/process lists; never share jars containing SIDs.

### 24.3. Sending the cookie jar and updating state

```bash
curl -i \
  --cookie cookies-samesite-lab.txt \
  --cookie-jar cookies-samesite-lab.txt \
  'https://app.example.com/account'
```

### 24.4. Origin header in cURL does not create a browser context

```bash
curl -i \
  -H 'Origin: https://other.test' \
  'https://api.example.com/public'
```

This command helps inspect **server CORS headers**, yet does not create a top-level site/iframe/Fetch credentials context. cURL does not enforce browser SameSite gates, CORS, default-Lax, third-party blocking, or partitioned-cookie rules like a specific browser. **cURL sending Cookie does not prove a browser will send the cookie in a cross-site iframe/fetch.**

Never share raw `curl -v` logs: they can expose `Cookie`, `Set-Cookie`, and `Authorization`. On Windows PowerShell 5.1, use `curl.exe` if `curl` is an alias; `\` line continuations are Unix shell syntax.

## 25. Java 11+ HttpClient with CookieManager: differs from browsers

`java.net.http.HttpClient` can use `CookieManager` to process cookies by URI. It **does not inherently model top-level sites, iframe ancestor chains, SameSite default-Lax, or browser CORS/third-party policies**.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SameSiteCookieHttpClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Hypothetical endpoint; no guarantee example.com serves login.
        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.println("Login status: " + loginResponse.statusCode());
        // Never log Set-Cookie or real SIDs.

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .GET().build();

        HttpResponse<String> result = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.println("Account status: " + result.statusCode());
    }
}
```

`Redirect.NEVER` isolates `303` inspection. CookieManager reuses the cookie jar, yet **does not prove Strict/Lax cookies will behave identically in Chrome/Firefox/Safari in cross-site contexts**. `IOException` can occur before any HTTP status arrives. Never disable TLS certificate validation just to run a demo.

## 26. Jakarta Servlet: emitting SameSite from the server

Jakarta Servlet 6.0+ supports `Cookie.setAttribute`:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SameSiteSessionCookies {
    private SameSiteSessionCookies() {}

    public static void write(HttpServletResponse response, String sid) {
        // SID generated and verified by session manager, never chosen by client.
        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax");
        // No setDomain: host-only per __Host-.
        response.addCookie(cookie);
    }

    public static void clear(HttpServletResponse response) {
        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax");
        cookie.setMaxAge(0);
        response.addCookie(cookie);
    }
}
```

When received by a browser over valid HTTPS, the response semantically equals:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

When using container-managed `HttpSession`/`JSESSIONID`, configure flags/scope in the framework/container; never set a conflicting duplicate cookie name. Logout requires **revoking the server-side session** and deleting the cookie with matching scope; `SameSite=Lax` does not replace CSRF tokens or authorization.

## 27. Caching, content negotiation, and SameSite are three distinct mechanisms

Example docs server selecting Vietnamese from a browser-sent locale cookie:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Vietnamese Help</body></html>
```

- **SameSite**: can affect whether the browser attaches `locale`.
- **Content negotiation**: server chooses representation by Accept-Language/cookie/URI per contract.
- **Cache-Control**: governs freshness and caching restrictions.
- **Vary**: declares which request headers influence representation selection.
- **Authorization**: server checks permissions, never replaced by preference cookies.

### 27.1. Cookie Max-Age differs from HTTP Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=120
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax

```

`Cache-Control: max-age=120` governs ~2-minute response freshness; `Set-Cookie: Max-Age=2592000` governs ~30-day cookie lifetime. Neither controls the other.

### 27.2. Set-Cookie does not automatically forbid all caching

Cookies in requests or Set-Cookie in responses **do not automatically stop every shared cache from storing responses**. Personal data needs explicit cache policies/keys (e.g., `private`/`no-store` as required) and server authorization; `Vary: Cookie` can produce excessive cache variants.


## 28. HTTP versions, redirects, and transport errors do not alter SameSite's meaning

`SameSite` is a **user-agent cookie selection rule**, not a mechanism exclusive to HTTP/1.1. HTTP versions differ in how messages are framed and transported, yet share `Set-Cookie` response and `Cookie` request semantics.

| Version | Request/Response Representation | Meaning for SameSite |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; optional persistent TCP | Browser applies SameSite per request context |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames on multiplexed streams | Still selects cookies by URL/site context |
| **HTTP/3** | HEADERS/DATA over QUIC streams | Does not turn QUIC connection into user session |
| **HTTP/2 cleartext (h2c) in some environments** | HTTP/2 without TLS | Not eligible for Secure cookies merely by being version 2 |

An HTTP/2 request can be represented as:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /me
cookie = __Host-apiSid=opaque-id
```

Presence of `cookie` neither proves the request is same-site nor proves a standard user agent sent it; clients can forge headers. Under HTTP/2, Cookie can span multiple fields for compression per protocol translation rules, yet **multiple `Set-Cookie` response fields must never be folded with commas**.

### 28.1. QUIC/TCP connections are not session identities

Two requests on the same socket/QUIC connection do not implicitly belong to the same user; proxies and connection pools multiplex/reuse connections. The backend must validate credentials and check permissions on every protected request. **SameSite does not bind sessions to sockets.**

### 28.2. HTTP statuses differ from network errors

| Outcome | Has HTTP Status? | Interpretation |
|---|---|---|
| `200 OK` | Yes | Endpoint succeeded per contract; does not prove JS read SID |
| `401 Unauthorized` | Yes | Missing/invalid/expired credential or login needed |
| `403 Forbidden` | Yes | Insufficient permissions for resource/operation |
| `400 Bad Request` | Yes | Malformed syntax/request contract |
| `431 Request Header Fields Too Large` | Yes | Headers too large, possibly including Cookie |
| `502 Bad Gateway` | Yes | Gateway/upstream failure |
| `504 Gateway Timeout` | Yes | Gateway timeout; origin may have committed |
| CORS error in browser JS | Server may have responded | Script disallowed from reading or request failed; check Network |
| DNS failure/TLS certificate error | May have no response | No HTTP status present |
| TCP reset/QUIC transport error | May have no response | Cannot infer from transport error that SameSite blocked cookie |

If the browser withheld the cookie, identify the exact **browser policy cause**; if the server returned `401` despite Cookie, check **session validation**; if `403`, check **authorization**. Never solve everything with `SameSite=None`.

### 28.3. POST timeouts and retries are not protected by SameSite

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as App Server
    participant D as Database
    B->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Success
    S--xB: Response lost
    Note over B: Unclear whether order committed
    B->>S: Retry POST with same Cookie sid
    S->>D: May create Order O-102
```

`SameSite` only restricts certain cookie-sending contexts; **it does not provide idempotency**. If an API supports `Idempotency-Key`, client and server must follow the contract, record/reconcile operations, and enforce unique constraints. Never blindly retry POSTs with side effects after a timeout or CORS error.

## 29. Four end-to-end analysis cases

### 29.1. Case A — SPA calling a same-site yet cross-origin API

```text
Top-level page: https://app.example.com
Fetch target:   https://api.example.com/me
API cookie:     __Host-apiSid=...; Secure; HttpOnly; SameSite=Lax
```

**Prediction:**

1. Both URLs' site is typically `https://example.com`, hence **same-site**.
2. Hostnames differ, hence **cross-origin**.
3. The API cookie is host-only for `api.example.com`; requests to the API itself match host.
4. `SameSite=Lax` does not block a request classified as same-site.
5. Cross-origin `fetch` needs `credentials: "include"` so the browser considers the cookie.
6. For the frontend to read the response, the API must return proper CORS headers; never use wildcard with credentialed responses.
7. The server may still return `401` if the SID is invalid despite the cookie being sent.

**Conclusion:** changing `SameSite=Lax` to None **is not the default fix** for CORS errors or missing credentials mode.

### 29.2. Case B — An external GET link vs a GET iframe

```text
Source: https://news.other.test
Target: https://app.example.com/account
Cookie: sid=...; Secure; HttpOnly; SameSite=Lax
```

User **clicks a link for top-level GET navigation**: the Lax cookie **can be sent** under the safe-method cross-site top-level navigation exception.

If the news page instead embeds an **iframe** pointing to the same `/account` URL or loads an `img`/fetch GET: the Lax cookie **is normally withheld** because it is not a top-level navigation. Both use GET yet differ in context. The server still needs frame-embedding controls, authorization, and CSRF defenses.

### 29.3. Case C — OIDC POST callback missing the correlation cookie

```text
App: https://app.example.com
IdP: https://idp.identity.test
Response mode: form_post
Correlation cookie: oauth_state=...; Secure; HttpOnly; SameSite=Lax
```

A cross-site top-level POST to the app normally **does not carry an explicit Lax cookie**. The backend sees no cookie and flags the login flow invalid. Check:

1. Is the callback truly **POST**, not GET after 303?
2. Was the cookie accepted/stored, matching host/Path and unexpired?
3. Is SameSite explicitly Lax or omitted—never rely on short-lived default exceptions.
4. Redirect chain and browser site context.
5. State/PKCE/nonce/correlation contract of the auth flow.
6. Consider switching response mode to a standard GET callback, or designing a correlation/credential policy per threat model.
7. Never flip all session cookies to None without evaluating CSRF and browser privacy policies.

**Conclusion:** callback failure does not mean the browser "lost" the cookie; it may **still be stored yet unselected for that request**.

### 29.4. Case D — Same-site sibling subdomain triggering an unsafe request

```text
Initiating page: https://preview.example.com
POST target:     https://app.example.com/change-email
Cookie:          __Host-sid=...; Secure; HttpOnly; SameSite=Strict
```

Though the two URLs are cross-origin, they can be **same-site**. Strict does not stop the browser from attaching the cookie on this request if other conditions match. The backend must verify CSRF tokens, Origin allowlists/resource authorization, and never trust `same-site` as authorization to act.

## 30. SameSite and origin troubleshooting table

| Symptom | Possible Cause | What to Check / Fix |
|---|---|---|
| Strict cookie missing when clicking external link | Strict blocks cross-site top-level navigation | Check UX/flow, consider Lax per threat model |
| Lax cookie present on inbound GET link, missing in iframe | Top-level navigation differs from nested iframe | Check context/initiator; never drop Lax carelessly |
| Lax cookie missing on cross-site fetch GET | Fetch is not top-level navigation | Expected SameSite behavior; review API design |
| None cookie not stored | Missing Secure or invalid origin | HTTPS, Secure, blocked reason |
| None + Secure still omitted in third-party iframe | Browser privacy/partition restrictions | Test real browser, Storage Access/partition flow |
| Cookie omitting SameSite sometimes rides new POST | Lax-allowing-unsafe compatibility in some UAs | Declare explicit SameSite; do not rely on exception |
| OAuth GET callback gets Lax SID, POST lacks it | Different method/response mode | Design suitable correlation/state/PKCE |
| SPA calls sibling API yet lacks cookie | Fetch default `same-origin` credentials or wrong host scope | `credentials: "include"`, API-owned cookie |
| SPA sends Cookie yet hits CORS error | Wrong ACAO/ACAC/Vary/Origin | Explicit CORS origin, check response visibility |
| API returns `401` despite Cookie | SID expired/revoked/wrong | Session store/token validation |
| API returns `403` despite valid SameSite | Insufficient permissions | Authorization/tenant/resource |
| SameSite Strict still sent from preview subdomain | Request classified same-site | Origin/CSRF protections, subdomain trust |
| `Domain=example.com` cookie sent to docs | Broad Domain cookie scope | Host-only/`__Host-` where appropriate |
| HTTPS and HTTP on same hostname have different cookies | Schemeful site and Secure check | Never downgrade; use HTTPS |
| Different ports still carry cookie | Cookies do not isolate by port | Never use ports as security boundaries |
| `Sec-Fetch-Site` is same-site yet origin differs | Two subdomains with different origins | SOP/CORS still apply |
| Script cannot read Set-Cookie | Browser Fetch filters response header | DevTools Network/Storage |
| `document.cookie` omits SID | HttpOnly cookie | Inspect request Cookie, keep HttpOnly |
| cURL sends Lax cookie cross-site | cURL does not simulate browser SameSite | Test real browser top-level context |
| Java CookieManager differs from Chrome | Library lacks full browser site-for-cookies | Do not extrapolate Java behavior to browsers |
| CDN serves another user's account | Wrong cache policy/key or authz | `private`/`no-store`, check CDN |
| `431` after many login flows | Cookie header too large | Reduce cookie count/size/scope |
| `502`/`504` after POST | Gateway/upstream error, may have committed | Reconcile, idempotency |
| Redirect chain sends/drops cookies confusingly | Method, scheme, redirect taint/site context | Check every Network hop and cookie policy |
| Session cookie disappears after browser restart | Browser lifecycle/storage behavior | Never mix cookie lifetime with backend TTL |
| Picked None to "fix" everything yet still no cookie | Privacy blocking, scope, credentials, CORS | Diagnose each layer before changing policy |

### 30.1. 15-step investigation checklist

1. Identify the **initiating page's origin** and **target URL** (scheme, host, port, path).
2. Compute **site as scheme + registrable domain/PSL**, noting localhost/IP/sandboxes.
3. Record **top-level site and iframe ancestor context** if applicable.
4. Classify the request as **top-level navigation, iframe, subresource, fetch, or form**.
5. Check actual HTTP **method** and redirect chain; did POST switch to GET or stay POST?
6. Read the raw `Set-Cookie` response: Strict/Lax/None, or omitted SameSite?
7. Inspect cookie jar: host-only/Domain, Path, Secure, HttpOnly, Max-Age/Expires, partition.
8. Check whether the browser accepted the cookie and any blocked reason.
9. Use Network request **Cookie** and blocked info to verify whether it was sent.
10. For cross-origin Fetch/XHR, check `credentials` mode/`withCredentials` and CORS.
11. If iframe/third-party, check browser privacy/partition/Storage Access policies.
12. For unsafe requests, check CSRF token, Origin/Referer, and Fetch Metadata policies.
13. If the request carried cookies yet the server returned `401/403`, investigate authn/authz instead of SameSite.
14. If the frontend hits a CORS error/timeout after POST, reconcile the operation before retrying.
15. In tickets, keep only metadata, status, request IDs, and redacted data; **never include real SIDs**.

## 31. Self-check questions

**Q1.** What components make up an Origin?

*Answer:* Scheme, hostname, and effective port. Differing in any component typically makes a different origin.

**Q2.** What mainly makes up a Schemeful site?

*Answer:* Scheme and registrable domain determined under applicable rules/PSL; fallbacks exist for special cases.

**Q3.** Are `https://app.example.com` and `https://api.example.com` same-origin?

*Answer:* No, because hostnames differ.

**Q4.** Can the two URLs in Q3 be same-site?

*Answer:* Yes, they share scheme HTTPS and registrable domain example.com under the standard model.

**Q5.** Are `https://app.example.com` and `http://app.example.com` same-site under the schemeful model?

*Answer:* No, because their schemes differ.

**Q6.** Are `https://app.example.com:443` and `https://app.example.com:8443` same-origin?

*Answer:* No, because effective ports differ.

**Q7.** Are the two URLs in Q6 same-site?

*Answer:* Yes, possibly, because site does not include port like origin does.

**Q8.** Why can you not always take the last two hostname labels to compute site?

*Answer:* Some public suffixes have multiple labels, such as co.uk; PSL/registrable domain rules apply.

**Q9.** Is SameSite an attribute of request Cookie or response Set-Cookie?

*Answer:* It is a response Set-Cookie attribute; request Cookie carries only name=value pairs.

**Q10.** Is `SameSite=Strict` withheld from all cross-origin requests?

*Answer:* No; if a request is cross-origin yet **same-site** and other conditions match, Strict can be sent.

**Q11.** Does Strict accompany a top-level GET clicked from a cross-site website?

*Answer:* Typically no on the initial cross-site request.

**Q12.** Can Lax accompany a top-level cross-site GET navigation?

*Answer:* Yes, that is Lax's primary exception for top-level navigations using safe methods.

**Q13.** Does Lax automatically accompany any cross-site GET `fetch` or image?

*Answer:* No, because they are not top-level navigations.

**Q14.** Does explicit Lax automatically accompany a cross-site top-level POST?

*Answer:* No under the standard Lax exception; POST is an unsafe method.

**Q15.** Is omitting SameSite always identical to explicit Lax?

*Answer:* Not strictly. Some browsers apply short-lived default relaxation for newly created cookies; never rely on it.

**Q16.** Roughly how long is the relaxation exception for new cookies described in some browsers?

*Answer:* Typically around two minutes—not a universal guarantee and not applied by default to explicit Lax.

**Q17.** Does `SameSite=None` guarantee a cookie always works in an iframe?

*Answer:* No. Secure, Domain/Path, expiry, credentials, third-party blocking, and partitioning also apply.

**Q18.** What do modern browsers normally require with `SameSite=None`?

*Answer:* The Secure attribute and an appropriate secure origin/connection.

**Q19.** Is a cross-origin Fetch from app to a sibling API necessarily cross-site?

*Answer:* No. Two HTTPS subdomains sharing a registrable domain can be same-site.

**Q20.** For a cross-origin yet same-site API, does Fetch's default `same-origin` automatically send API credentials?

*Answer:* No; `credentials: "include"` is normally needed if you want the browser to consider cross-origin cookies.

**Q21.** Does `credentials: "include"` bypass SameSite=Lax on a cross-site fetch GET?

*Answer:* No. That mode does not override the SameSite gate.

**Q22.** Does successful CORS prove cookies were sent or the SID is valid?

*Answer:* No. CORS response visibility, cookie selection, and server authorization are separate layers.

**Q23.** Does a `204` CORS preflight OPTIONS authenticate the user?

*Answer:* No. It governs permission to make the actual cross-origin request under Fetch/CORS.

**Q24.** Does SameSite=Strict stop all CSRF from sibling subdomains?

*Answer:* No. A sibling host can be same-site even though it has a different origin and lower trust.

**Q25.** Is an app's host-only cookie automatically sent to a sibling API because they are same-site?

*Answer:* No. Host matching is independent of site/origin context.

**Q26.** Does `Domain=example.com` mean requests from `other.test` can never send that cookie to the app?

*Answer:* No. Domain checks the **target request host**; SameSite checks context. On top-level GETs, Lax can still send the cookie to the app.

**Q27.** Are `Sec-Fetch-Site: same-site` and `SameSite=Lax` the same thing?

*Answer:* No. One is request metadata; the other is a cookie attribute.

**Q28.** Does `Origin` hold the registrable domain or the full origin?

*Answer:* Full origin with scheme, host, and effective port; not a site computation.

**Q29.** Can a cross-site top-level GET OAuth/OIDC callback receive a Lax correlation cookie?

*Answer:* Possibly; yet state, PKCE, and flow conditions still must be verified.

**Q30.** Does a cross-site form_post callback automatically receive an explicit Lax cookie?

*Answer:* Typically no; design an appropriate correlation/response mode.

**Q31.** Does an HttpOnly Set-Cookie let JavaScript read the Set-Cookie header via Fetch?

*Answer:* No; browsers filter response Set-Cookie from scripts regardless of the HttpOnly flag.

**Q32.** Do partitioned cookies replace SameSite/Domain/Path?

*Answer:* No. They add a partition key; all remaining rules still apply.

**Q33.** Does Java CookieManager sending a cookie prove browsers will send it inside a cross-site iframe?

*Answer:* No. Java clients do not simulate full browser site context and privacy policies.

**Q34.** Does a SameSite cookie stop a retried POST from creating two orders after a timeout?

*Answer:* No. Idempotency keys/operation correlation and server controls are needed.

**Q35.** If Cookie is present yet the response is `403`, is SameSite broken?

*Answer:* Not by default. 403 typically relates to authorization/resource policy; check permissions.

## 32. Key takeaways

**Origin = scheme + hostname + port**; **schemeful site** of an ordinary web URL is based on **scheme + registrable domain/PSL**. Hence two HTTPS subdomains can be **same-site yet cross-origin**; different ports can be cross-origin yet same-site; switching HTTPS to HTTP changes site in the schemeful model. SameSite decisions also inspect **site for cookies, top-level/iframe ancestor context, and redirect chains**, not merely comparing two hostnames.

**`SameSite=Strict`** normally sends only in same-site contexts; **`Lax`** additionally allows certain cross-site **top-level navigations using safe methods**, notably GET; **`None; Secure`** supports cross-site contexts yet remains subject to privacy/third-party/partition restrictions. Cookies **omitting SameSite** may incur Lax-by-default and brief compatibility relaxation in some browsers — **never rely on that to design auth flows**.

**SameSite is not the same-origin policy, CORS, a CSRF token, or authorization**. A sibling subdomain can be same-site yet lower trust; Lax has an inbound GET exception; XSS on the origin remains dangerous. For sessions, combine `Secure`, `HttpOnly`, host-only/`__Host-`, session validation, CSRF/Origin checks, logout/rotation/revocation, and resource permissions. For SPAs calling sibling APIs, clarify **which host owns the cookie**, Fetch credentials mode, and CORS response visibility.

When debugging, trace **top-level site + initiator → request URL/origin/site → method/navigation type → redirect chain → Set-Cookie attributes → cookie jar/blocked reason → Cookie request → server authn/authz → status/body/cache**. HTTP/1.1/2/3 differ in transport, **not altering the SameSite algorithm**; DNS/TLS/QUIC errors and CORS/timeouts must be distinguished from HTTP statuses and operation outcomes.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie fundamentals, Set-Cookie/Cookie, Domain/Path, Secure/HttpOnly, and storage.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): SameSite model, cookie site context, Lax/Strict/None, and modernized cookie semantics; check current draft/RFC version when implementing.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, default-Lax, Secure, Partitioned, and cookie prefixes.
- [MDN — Same-site and same-origin](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy#origin_definition): origin definition and related concepts; cross-reference site docs.
- [MDN — Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies): cookie behavior in third-party contexts.
- [Public Suffix List](https://publicsuffix.org/): public suffix dataset for determining registrable domains.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, Fetch Metadata, and request/response handling.
- [HTML Standard](https://html.spec.whatwg.org/): browsing contexts, navigation, and document/iframe site contexts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, safe semantics, statuses, and redirect behavior.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache-control, Vary, and shared caches.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, Origin/Referer, SameSite, and Fetch Metadata.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session management, session cookies, rotation/revocation.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): XSS and why SameSite does not replace XSS defense.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP transports sharing cookie semantics.
