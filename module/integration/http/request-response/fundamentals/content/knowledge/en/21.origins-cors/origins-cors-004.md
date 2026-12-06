# Distinguishing Same-Origin, Same-Site, and Same Domain Name

A frontend at `https://app.example.com` calls an API at `https://api.example.com`. The two addresses share `example.com`, can share a session cookie, and may even be deployed on the same server. Nevertheless, the browser still treats this as a **cross-origin** request, so JavaScript requires a valid CORS response to read data from the API. Meanwhile, these two addresses are typically treated as **same-site** under modern web *schemeful same-site* rules.

Why is there a difference? Because **origin**, **site**, and **domain name** describe **distinct relationships**:

- **Same-origin:** Two HTTP(S) URLs share the same **scheme, host, and effective port**.
- **Same-site:** For typical HTTP(S) contexts, two URLs share the same **scheme** and the same **registrable domain**; port does not determine the site. Browsers also have special rules for IP addresses, localhost, and opaque origins.
- **Same domain name:** This phrase is **ambiguous unless clarified**. It could mean the same **full hostname**, the same **registrable domain** such as `example.com`, or the same **administrative DNS zone/domain**. No single "same-domain" check replaces the two concepts above in SOP/CORS/cookie standards.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. Understanding these boundaries clearly explains the path **URL → HTTP method → request/response headers → body → browser CORS, cookie, cache, and connection checks**, instead of guessing based on whether two URLs "look like the same website".

> **Remember right away:** `https://app.example.com` and `https://api.example.com` are **cross-origin**, generally **same-site**, and share the **registrable domain `example.com`**. Same-site **does not waive CORS**; sharing a parent domain **does not guarantee sharing `localStorage`**; `SameSite` cookies **are not an authentication mechanism or complete CSRF defense**.

## 1. Three concepts in one table

| Concept | Practical definition | Checks scheme? | Checks full host? | Checks port? | Commonly involved in |
|---|---|---|---|---|---|
| **Same-origin** | Tuple `(scheme, host, port)` matches after URL normalization | **Yes** | **Yes** | **Yes** | SOP, DOM access, Fetch/CORS, many types of browser storage |
| **Schemeful same-site** | Scheme and registrable domain match, with fallback rules for special hosts | **Yes** | **Not necessarily**: subdomains may differ | **No** | `SameSite` cookies, Fetch Metadata, first-party/third-party contexts |
| **Same hostname** | URL hostnames match after normalization | **No** | **Yes** | **No** | DNS, virtual hosts, routing, host configuration checks |
| **Same registrable domain** | Same registrable domain, determined via the Public Suffix List | **No** | **No**: subdomains may differ | **No** | Identifying site / cookie domain boundaries |
| **Same DNS zone** | Administered within the same DNS zone per configuration | **No** | Not a simple URL comparison | **No** | DNS administration; **does not decide SOP/CORS** |

Never say "same domain is safe" without specifying **which domain**, **under which standard**, and **for which operation**.

### Quick example

```text
Page: https://shop.example.com
API:  https://api.example.com

Scheme: https = https
Host:   shop.example.com != api.example.com
Port:   443 = 443 (default)

Same-origin?             NO
Same-site?               YES, same schemeful site https://example.com
Same full hostname?      NO
Same registrable domain? YES, example.com
```

## 2. Reading a URL to determine its origin

Take the URL:

```text
https://api.example.com:8443/v1/products?page=2#detail
|---|   |-------------| |--| |----------| |-----| |----|
scheme        host      port     path      query fragment

Origin: https://api.example.com:8443
```

For HTTP(S) URLs, origin uses only:

1. **Scheme**, such as `http` or `https`.
2. **Host** normalized by the URL parser, such as `api.example.com`, IPv4, or IPv6.
3. **Effective port**, typically the explicit port in the URL or the scheme's default port.

**Path, query, and fragment are not part of the origin.** Nor is the fragment sent in the HTTP request-target to the server.

### Different scheme: cross-origin even with identical hostname

```text
http://app.example.com
https://app.example.com
```

These two URLs are **different origins**, because `http` differs from `https`. Serving both from the same server or organization does not alter this comparison.

### Different port: cross-origin even on the same machine

```text
http://localhost:5173
http://localhost:8080
```

Both use `http` and host `localhost`, but their ports differ; hence they are **cross-origin**.

### Default ports are normalized

| URL A | URL B | Same-origin? | Explanation |
|---|---|---|---|
| `http://example.com` | `http://example.com:80` | **Yes** | HTTP defaults to port 80 |
| `https://example.com` | `https://example.com:443` | **Yes** | HTTPS defaults to port 443 |
| `https://example.com` | `https://example.com:8443` | **No** | Effective ports differ |
| `http://example.com:443` | `https://example.com:443` | **No** | Schemes differ, even though both ports are 443 |
| `https://example.com/a` | `https://example.com/b?q=1` | **Yes** | Only path/query differ |

### Use `URL.origin` instead of manual string splitting

```js
const first = new URL('https://APP.example.com:443/products');
const second = new URL('https://app.example.com/orders?id=42');
const third = new URL('https://app.example.com:8443/orders');

console.log(first.origin);  // https://app.example.com
console.log(second.origin); // https://app.example.com
console.log(third.origin);  // https://app.example.com:8443

console.log(first.origin === second.origin); // true
console.log(first.origin === third.origin);  // false
```

`URL.port` can be an empty string for default ports, but that **does not mean port is ignored**. The URL parser has already applied normalization rules.

## 3. "Same domain name" has at least three distinct meanings

The term **domain name** describes a name in DNS, yet in developer conversations "same domain" is often used too loosely.

### Meaning A — Same full hostname

```text
https://api.example.com/v1
http://api.example.com:8080/v2

Both hostnames are api.example.com.
Origins differ because scheme and port differ.
Schemeful site also differs because http/https schemes differ.
```

If someone says "the two URLs have the same host", understand that they are comparing **`api.example.com`**, not the full origin.

### Meaning B — Same registrable domain

```text
https://app.example.com
https://api.example.com

Hostnames differ.
Registrable domain of both: example.com.
```

This is close to determining **site** (once scheme is also checked), yet it does not replace an origin check.

### Meaning C — Same organization or same administrative DNS zone

A business might operate `example.com`, `example.net`, or a host on a third-party cloud service. Common ownership **does not automatically create same-site or same-origin**; likewise, subdomains under the same DNS zone do not automatically share browser security permissions.

**Recommendation for technical discussions:** Say clearly "same full hostname", "same registrable domain", "same-site", or "same-origin"; avoid using "same domain" as the basis for CORS/CSRF decisions.

## 4. Registrable domain and the Public Suffix List

To understand *site*, you need to understand **public suffix** and **registrable domain**.

### Why can't you just take the last two labels of the hostname?

Example:

```text
app.example.com
    example.com       -> ordinary registrable domain

api.example.co.uk
    example.co.uk     -> registrable domain
    co.uk             -> public suffix
```

Taking only the last two labels of `api.example.co.uk` yields `co.uk` — **wrong**. `co.uk` is a public suffix; independent organizations register their own names beneath it.

Browsers and many libraries use the **Public Suffix List (PSL)** and related algorithms to determine registration boundaries; the term **eTLD+1** typically denotes the public suffix plus the immediately preceding label forming the registrable domain.

| Hostname | Illustrative public suffix | Typical registrable domain |
|---|---|---|
| `app.example.com` | `com` | `example.com` |
| `api.example.co.uk` | `co.uk` | `example.co.uk` |
| `store.example.org` | `org` | `example.org` |
| `alice.github.io` | `github.io` in commonly used private PSL | `alice.github.io` |
| `bob.github.io` | `github.io` | `bob.github.io` |

**Two accounts `alice.github.io` and `bob.github.io` should not be treated as the same site** merely because they share `github.io`: `github.io` is treated as a public suffix in implementations using the private section of the PSL. This reflects that independent account owners do not automatically trust one another.

### Registrable domain is not the entirety of ownership

The PSL describes registration boundaries for many cases; it **does not verify who actually controls a server or application**, nor does it prove two subdomains are both trustworthy. A compromised subdomain (*subdomain takeover*) can still share the registrable domain with the organization's app.

**Do not compute registrable domains manually with `hostname.split('.').slice(-2).join('.')`** in security, cookie, or site-classification code. It fails for multi-label public suffixes like `co.uk` and hosting suffixes.

## 5. Schemeful same-site: does site consider HTTPS?

In the modern **schemeful same-site** model, a typical site is represented by:

> **Site ≈ (scheme, registrable domain)**.

When no registrable domain can be extracted, web platform rules use the appropriate host/origin concept for cases like IP addresses or localhost. This is a general model for HTTP(S) URLs; **do not apply it mechanically** to opaque origins or special schemes.

### Two subdomains both on HTTPS

```text
https://app.example.com
https://api.example.com:8443

Scheme: https = https
Registrable domain: example.com = example.com
Port: 443 vs 8443, DOES NOT determine site

=> Same-site: YES
=> Same-origin: NO
```

### Same registrable domain but switching HTTP to HTTPS

```text
http://app.example.com
https://api.example.com

Registrable domain: example.com = example.com
Scheme: http != https

=> Schemeful same-site: NO
=> Same-origin: NO
```

This differs from the scheme-less *same-site* understanding in many older documents. When designing cookies or analyzing modern browser requests, remember that the **schemeful model** applies.

### Port does not determine same-site

```text
https://app.example.com:443
https://app.example.com:9443

Same-origin: NO (different ports)
Same-site: YES (scheme and registrable domain match)
Same hostname: YES
```

Hence **same-site is a broader relationship than same-origin** for ordinary HTTP(S) tuples. However, **it grants no extra permission to read cross-origin responses**.

## 6. Pairwise URL comparison matrix

Take URLs A and B in each row. The **"Same hostname?"** column means equal hostnames, not merely the same parent domain.

| URL A | URL B | Same-origin? | Schemeful same-site? | Same hostname? |
|---|---|---|---|---|
| `https://app.example.com/a` | `https://app.example.com/b` | **Yes** | **Yes** | **Yes** |
| `https://app.example.com` | `https://app.example.com:443` | **Yes** | **Yes** | **Yes** |
| `https://app.example.com` | `https://APP.example.com` | **Yes** | **Yes** | **Yes** |
| `https://app.example.com` | `https://app.example.com:8443` | **No** | **Yes** | **Yes** |
| `http://app.example.com` | `https://app.example.com` | **No** | **No** | **Yes** |
| `http://app.example.com:443` | `https://app.example.com:443` | **No** | **No** | **Yes** |
| `https://app.example.com` | `https://api.example.com` | **No** | **Yes** | **No** |
| `https://example.com` | `https://www.example.com` | **No** | **Yes** | **No** |
| `https://app.example.com` | `http://api.example.com` | **No** | **No** | **No** |
| `https://app.example.com` | `https://shop.example.net` | **No** | **No** | **No** |
| `https://a.example.co.uk` | `https://b.example.co.uk` | **No** | **Yes** | **No** |
| `https://a.example.co.uk` | `https://b.other.co.uk` | **No** | **No** | **No** |
| `https://alice.github.io` | `https://bob.github.io` | **No** | **No** | **No** |
| `http://localhost:5173` | `http://localhost:8080` | **No** | **Yes** | **Yes** |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **No** | **No** | **No** |
| `https://192.0.2.1:443` | `https://192.0.2.1:8443` | **No** | **Yes**, with IP-based site | **Yes** |
| `https://192.0.2.1` | `https://192.0.2.2` | **No** | **No** | **No** |

In the table, comparisons assume ordinary HTTP(S) URLs and the schemeful site model. **Opaque origins, sandboxing, file URLs, or special browser policies** require separate analysis. Example hostnames/IPs do not assert that live services exist at those addresses.

### Focus on the three most important cases

```text
1) https://app.example.com  vs  https://api.example.com
   Different origins; same site; different hostnames.

2) http://localhost:5173  vs  http://localhost:8080
   Different origins; same site; same hostname.

3) http://app.example.com  vs  https://app.example.com
   Different origins; different schemeful sites; same hostname.
```

If you have these three cases solid, most debates over *"same domain, why still CORS errors?"* are immediately answered.

## 7. Same-origin directly governs SOP and DOM read access

The **Same-Origin Policy (SOP)** is a set of browser rules restricting scripts in one origin from reading or manipulating sensitive data from another origin.

Example page:

```text
Parent page: https://app.example.com
Iframe:      https://account.example.com

=> Same-site yet cross-origin
```

```html
<iframe id="account" src="https://account.example.com/profile"></iframe>
```

```js
const frame = document.getElementById('account');
frame.addEventListener('load', () => {
  try {
    console.log(frame.contentWindow.document.body.innerText);
  } catch (error) {
    console.log('Cannot read cross-origin iframe DOM:', error.name);
  }
});
```

**Even though the iframe shares the registrable domain and is same-site, SOP still forbids the parent page from arbitrarily reading its DOM when origins differ.** Likewise, two origins do not automatically share `localStorage` or `IndexedDB` just because they share a parent domain.

### SOP does not forbid every cross-origin request

Browsers can submit certain HTML forms, load images, embed stylesheets, or navigate to cross-origin URLs according to per-resource-type policies. However:

- **Sending a request** differs from **being allowed to read the response**.
- **Embedding a resource** differs from **being allowed to read the data inside**.
- CORS can grant permission to read an **HTTP response** in an eligible Fetch context, rather than automatically opening an iframe's DOM.

**Same-site does not relax SOP.** That is why multi-subdomain systems still commonly need CORS.

## 8. CORS checks origin, not "same site" as an exception

Consider a frontend:

```text
Document origin: https://app.example.com
API origin:      https://api.example.com
Schemeful site:  https://example.com (identical)
```

JavaScript calls:

```js
const response = await fetch('https://api.example.com/v1/products');
const data = await response.json();
```

Because **the origins differ**, the browser applies cross-origin Fetch/CORS rules. Logical HTTP/1.1 example:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: */*

```

For the browser to let JavaScript read the response, the server can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":42,"name":"Fountain pen"}]}
```

**`Origin` contains the initiating page's origin, not the registrable domain.** The ACAO value must match the exact origin per CORS rules; it cannot be replaced with `https://example.com` simply because the page and API are same-site.

### Incorrect example

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://example.com
Content-Type: application/json

{"items":[]}
```

If the request carries `Origin: https://app.example.com`, ACAO `https://example.com` **does not match** merely because they share a registrable domain. The browser will not treat that ACAO as permitting the actual origin.

### Use a full allowlist

A server can allow a specific set of origins:

```text
https://app.example.com
https://admin.example.com
https://partner.example.org
```

For each request, the server verifies the **complete origin including scheme/host/port**, then returns **one permitted origin** in `Access-Control-Allow-Origin`. Do not emit a comma-separated list of origins in ACAO and do not automatically trust every subdomain.

## 9. Same-site primarily clarifies `SameSite` cookies, not CORS

HTTP cookies have their own scoping model; the **`SameSite`** attribute affects whether the browser **sends a cookie in the corresponding site context**.

Common values:

| Attribute | General meaning |
|---|---|
| **`SameSite=Strict`** | Cookie is sent only in eligible same-site cases |
| **`SameSite=Lax`** | Allows the cookie in same-site cases and certain top-level cross-site navigations under applicable rules |
| **`SameSite=None`** | Imposes no same-site restriction via that attribute; typically requires `Secure`, still subject to browser privacy policies |

**Do not oversimplify `SameSite=Lax` as "cross-site always forbidden"**: top-level navigations with safe methods have important exceptions. **`SameSite=None` does not guarantee cookies are sent**, because cookies remain subject to domain/path/secure, expiration, partitioning, and third-party-cookie blocking policies.

### Sibling subdomains: cross-origin yet same-site

```text
Page: https://app.example.com
API:  https://api.example.com

The cookie request may be considered same-site.
The Fetch request is still cross-origin.
```

Suppose the API uses a session cookie. Two separate conditions apply:

1. Is the cookie eligible to be sent to the API host and in that site context?
2. Is frontend JavaScript allowed to read the **cross-origin response** under CORS?

**Answering "yes" to #1 does not automatically answer "yes" to #2.**

## 10. Cookie `Domain` and host-only cookies do not use origin comparison

A cookie issued via `Set-Cookie` can be **host-only** or have a broader domain scope.

### Host-only: no `Domain`

The API at `https://api.example.com` returns:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Because the cookie **has no `Domain` attribute**, it is bound to the host that set it—here `api.example.com`; it **does not automatically extend** to `app.example.com`. Cookie scope also depends on Path, Secure, SameSite, and other conditions.

### Domain cookie: can apply to subdomains

The API might return:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-value; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

When `Domain=example.com` is accepted by the browser, the cookie can be sent to **`example.com` and eligible subdomains**, including `app.example.com` and `api.example.com`, if other cookie conditions hold. **This does not turn the two origins into one.**

### Cookies do not partition by port like SOP

```text
https://api.example.com:443
https://api.example.com:8443

Origin: different.
Hostname: same.
Site: same.
Cookie: Domain/Path mechanisms do not separate by port like origin does.
```

Because cookies are not isolated by port the way origins are, do not use two different ports on the same host as a security boundary for session cookies. Certain TLS/`Secure`/browser policy contexts can still affect cookie transmission.

### Why shouldn't domain cookies be shared unconditionally?

Setting `Domain=example.com` can cause the cookie to be sent to more subdomains than necessary. If one subdomain is compromised/taken over, the risk surface can widen. For sensitive cookies, consider **host-only cookies** and the **`__Host-`** prefix where appropriate: cookies with this prefix require `Secure`, `Path=/`, and **no `Domain`** per browser rules.

**`HttpOnly` restricts JavaScript from reading the cookie**, and does not replace authorization checks. Nor can JavaScript obtain `Set-Cookie` via `response.headers.get('Set-Cookie')` simply with CORS expose, because it is a forbidden response-header name in Fetch.

## 11. Fetch credentials: same-site yet the browser may not send cookies

In browsers, `fetch()` has a credentials mode defaulting to **`same-origin`**.

Page `https://app.example.com` calls the API:

```js
const response = await fetch('https://api.example.com/account/me');
```

Even though the two URLs are **same-site**, they are still **cross-origin**. Therefore, cookies/session credentials **are not automatically sent by Fetch just for being same-site** under the default credentials mode.

If the API actually relies on a session cookie:

```js
const response = await fetch('https://api.example.com/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

The server must return an appropriate CORS response for a credentialed request:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

### Do not use wildcard ACAO with credentialed Fetch

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

With Fetch **`credentials: 'include'`**, the browser does not allow JavaScript to read the response when ACAO uses `*`. A **specific allowed origin** must be used along with appropriate CORS conditions.

`credentials: 'include'` **does not guarantee** the cookie will definitely be sent: `Domain`, `Path`, `Secure`, `SameSite`, partitioning, and browser privacy policies still apply.

### Same-site does not allow skipping authentication

An application may enable CORS for `https://app.example.com`, yet the API must still verify the session/token, user permissions, scopes, and accessible resources. CORS lets **the browser read the response**; it does not certify the caller is trusted.

## 12. `SameSite` cookies do not fully protect against CSRF from a subdomain

**CSRF** is the risk of an unwanted page triggering a side-effecting request backed by ambient credentials such as session cookies. SOP/CORS may block scripts from **reading the response**, but do not necessarily stop the request from being **sent to the server**.

### Untrusted sibling subdomain scenario

```text
Application: https://bank.example.com
Subdomain:   https://promo.example.com

=> Different origins.
=> Same-site under schemeful site https://example.com.
```

If the `promo` subdomain is compromised, a script there can issue requests to `bank`. A `SameSite=Strict` or `Lax` cookie **does not automatically block every same-site request**, because the site relationship can still be same-site even though the two origins differ.

Therefore, **do not rely solely on `SameSite`** to protect sensitive actions in a multi-subdomain ecosystem. Consider CSRF tokens, policy-based `Origin`/`Referer` verification, Fetch Metadata, authentication/authorization, and safe endpoint design.

### CORS does not stop all cross-site writes

An HTML form can submit `POST` to another origin under certain conditions:

```html
<form action="https://bank.example.com/settings" method="post">
  <input name="email" value="changed@example.com">
  <button type="submit">Submit</button>
</form>
```

The browser may **allow sending the request**, even though SOP prevents the form-submitting page from reading the response. The server must protect write operations; never treat the absence of ACAO as an anti-CSRF mechanism.

**Same-site does not mean same trust level**, especially with multi-tenant hosting, partner-operated subdomains, or a compromised subdomain.

## 13. Same-origin storage differs from cookie domains

Certain browser-side data is partitioned by **origin**, not merely by cookie domain:

| Mechanism | Primary boundary to remember |
|---|---|
| **`localStorage`** | Primarily by origin, also subject to modern partitioning/privacy rules |
| **`sessionStorage`** | Bound to origin and tab/top-level browsing context |
| **IndexedDB** | Primarily by origin/storage key under browser rules |
| **Cookie without `Domain`** | Host-only and Path; **does not use port to separate like origin** |
| **Cookie with `Domain`** | Can be sent to the parent domain and eligible subdomains |
| **HTTP Cache** | By URL/cache key, `Vary`, freshness, auth, and cache policy; not merely "same site" |

Example:

```js
// Running at https://app.example.com
localStorage.setItem('theme', 'dark');

// A script running at https://api.example.com cannot automatically read
// app.example.com's localStorage just for sharing example.com.
```

Do not use `document.domain` to try making subdomains share storage: this legacy origin-relaxing mechanism **has been deprecated**, does not relax all Fetch/storage checks, and is not recommended for new designs.

### Same-origin still has additional policies

Even when two documents are same-origin, sandboxed iframes, storage partitioning, permissions policies, or context isolation mechanisms can still restrict certain permissions. Same-origin is **an important prerequisite**, not a guarantee of absolute access across every Web API.

## 14. Browser Fetch Metadata: `Sec-Fetch-Site` describes the site relationship

A browser may send **Fetch Metadata request headers**, including **`Sec-Fetch-Site`**, to help the server understand the relationship in which the request was initiated.

Common values:

| Value | Practical interpretation |
|---|---|
| **`same-origin`** | Request has a same-origin relationship per Fetch Metadata |
| **`same-site`** | Not same-origin, yet same-site per applicable rules |
| **`cross-site`** | Request has a cross-site relationship |
| **`none`** | Certain requests with no initiating site, such as user-initiated direct navigation |

For example, page `https://app.example.com` calls `https://api.example.com`:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors

```

Here `Sec-Fetch-Site: same-site` **does not mean the request is same-origin** and **does not make CORS unnecessary**.

### Fetch Metadata supports defense but does not replace auth

Servers can use `Sec-Fetch-Site` alongside method, route, CSRF policy, and other signals to reject unwanted cross-site requests. However:

- Not every browser/client sends Fetch Metadata headers.
- Non-browser clients can spoof headers; they are not authentication signatures.
- Redirects and different initiating contexts affect how browsers classify requests.
- **Same-site** can include untrusted subdomains, so do not allow every `same-site` request while skipping CSRF.

Do not turn `Sec-Fetch-Site` into an unchecked rule of "if same-site, allow modifying data".

## 15. Top-level site context, third-party cookies, and storage partitioning

In modern browsers, a cross-site iframe or resource can be subject to **third-party cookie** policies, **storage partitioning**, and tracking protections in addition to basic origin/site comparisons.

Example:

```text
Top-level page: https://news.example.net
Iframe:         https://shop.example.com

The two addresses are cross-site.
```

A cookie for `shop.example.com` with `SameSite=None; Secure` **is still not guaranteed to be sent** in every browser, because users or browsers may restrict third-party cookies or apply partitioning.

Conversely, resource `https://api.example.com` inside page `https://app.example.com` usually belongs to a **same-site context**, yet remains a **cross-origin Fetch** requiring CORS verification when scripts need to read the body.

### First-party and third-party do not replace origin

"First-party"/"third-party" is generally evaluated by **top-level site and usage context**, rather than directly answering "are two URLs same-origin?". An API can:

- Have a different origin from the frontend.
- Be same-site with the frontend.
- Require CORS for JavaScript to read the response.
- Simultaneously be subject to cookie and storage policies for the specific browser context.

These are not contradictory statements; they describe **different layers of control**.

## 16. Public suffixes and multi-tenancy: common vulnerability traps

Suppose a hosting service gives each user a subdomain:

```text
https://alice.github.io
https://bob.github.io
```

In browsers/libraries using the private section of the Public Suffix List, `github.io` is treated as a public suffix, so:

```text
Registrable domain A: alice.github.io
Registrable domain B: bob.github.io

=> Cross-site, not same-site just for sharing github.io.
```

**Do not allow CORS credentials** solely based on `hostname.endsWith('github.io')`. Subdomains on a hosting service can belong to completely different users.

### Careless string-matching bugs

**Unsafe** example:

```js
function isAllowedOrigin(origin) {
  return origin.includes('example.com');
}
```

URLs whose host contains the substring `example.com` without belonging to the trusted domain can slip through. Similarly, suffix checks without verifying dot boundaries, scheme, and port can misclassify origins.

A safer implementation for a small, stable set is an **exact-origin allowlist**:

```js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

function isAllowedOrigin(origin) {
  return allowedOrigins.has(origin);
}
```

Real applications must parse/canonicalize origins using URL rules, manage trusted configuration, and handle `Origin: null` separately; never trust header data as a credential.

## 17. Special cases: localhost, IP, IDN, and opaque origins

### Localhost and IP

```text
http://localhost:5173
http://localhost:8080
=> Different origins, generally same-site.

http://localhost:8080
http://127.0.0.1:8080
=> Different hostnames, different origins; not treated as same-site.

http://127.0.0.1:8080
http://127.0.0.1:9090
=> Different origins; same-site by IP scheme/host.
```

Each IPv4/IPv6 address is a distinct host; URLs with IPv6 addresses typically use bracket notation such as `http://[::1]:8080`. Even on the same physical machine, browsers do not turn `localhost` into `127.0.0.1` when comparing origins.

### Internationalized Domain Names (IDN)

URL parsers normalize many internationalized hostnames into an encoded form (such as Punycode) for comparison. **Do not use raw Unicode string comparison** or assume two visually similar characters mean the same host/domain. For security code, use a standard URL parser and a reliable Public Suffix List tool.

### Opaque origins

`data:` URLs or sandboxed iframes without `allow-same-origin` can create an **opaque origin**; when serializing the origin into a header, the browser may send:

```http
Origin: null
```

Two distinct opaque origins can both serialize to `"null"` while **not being same-origin**. Do not use string comparison `URL.origin === 'null'` to assert that two documents share an origin. `about:blank` in certain contexts can inherit an origin; `blob:` has its own origin rules; `file:` depends on multiple implementation rules.

**Do not allow `Access-Control-Allow-Origin: null` with credentials by default**, as untrusted opaque contexts can be represented by the browser with the same serialized value.

## 18. Relative URLs, redirects, and reverse proxies change what we compare

### Relative URLs require a base URL

Page is at `https://app.example.com/dashboard`:

```js
const a = new URL('/api/products', 'https://app.example.com/dashboard');
const b = new URL('//api.example.com/products', 'https://app.example.com/dashboard');

console.log(a.href);   // https://app.example.com/api/products
console.log(a.origin); // https://app.example.com
console.log(b.href);   // https://api.example.com/products
console.log(b.origin); // https://api.example.com
```

Both `/api/products` and `//api.example.com/products` are context-relative references, yet **the resolved URLs have different origins**. When code runs in a document with a `<base href>` tag, relative URLs can also resolve against the document base; do not infer target origin solely from the raw string.

### Redirects change the origin

```http
HTTP/1.1 302 Found
Location: https://api-v2.example.com/products
Content-Length: 0

```

The browser may follow a redirect to a new host. When debugging, inspect **the origin of the final URL**, CORS policies at the applicable steps, credentials, and any retransmission of method/body. **"Same-site" with the initial URL does not guarantee the redirect can be read successfully by the browser.**

### Reverse proxies keep the browser URL same-origin

```mermaid
sequenceDiagram
    participant B as Browser at localhost:5173
    participant F as Frontend proxy :5173
    participant A as API server :8080
    B->>F: GET /api/products
    Note over B,F: URL called by browser is same-origin
    F->>A: Proxy GET /api/products
    A-->>F: 200 JSON
    F-->>B: 200 JSON
```

If frontend `http://localhost:5173` calls `/api/products` and the server at `:5173` **proxies on the server side** to `:8080`, the browser sees a **same-origin** request, rather than a direct cross-origin `fetch` to port `8080`.

**Redirecting to `http://localhost:8080/api/products` is different**: the browser navigates to the new port, creating a cross-origin request. Reverse proxies must still ensure secure routing, forwarding, cookies, and authentication.

## 19. Distinguishing `Host`, `Origin`, and `Sec-Fetch-Site` in a request

Consider a browser on `https://app.example.com` calling API `https://api.example.com`:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Accept: application/json

```

| Field | Value | Interpretation |
|---|---|---|
| **`Host`** | `api.example.com` | Target host of the HTTP/1.1 request |
| **`Origin`** | `https://app.example.com` | Origin of the request-initiating context |
| **`Sec-Fetch-Site`** | `same-site` | Site relationship classified by the browser in this scenario |
| **`Sec-Fetch-Mode`** | `cors` | Fetch request mode in this illustrative context |

The three fields **are not synonymous**. A request can have **`Sec-Fetch-Site: same-site` and still require CORS** because `Origin` differs from the target origin.

### HTTP/2 and HTTP/3

In HTTP/2 and HTTP/3, the request target uses pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/products
origin: https://app.example.com
sec-fetch-site: same-site
```

This is a **logical** representation of the fields, not an HTTP/1.1 wire request line. HTTP version and stream framing **do not change the browser's same-origin/same-site comparison criteria**.

### Headers are not trustworthy identity credentials

`Origin` and `Sec-Fetch-Site` are generated by browsers per their rules, yet non-browser clients can **send spoofed headers manually**. The backend does not use them in place of authentication/authorization; use them only as supporting signals when applying appropriate CSRF/Fetch Metadata protections.

## 20. JavaScript: comparing origins and limits when computing site

### Comparing HTTP(S) origins accurately

```js
function sameHttpOrigin(urlA, urlB, baseUrl) {
  const a = new URL(urlA, baseUrl);
  const b = new URL(urlB, baseUrl);
  if (!['http:', 'https:'].includes(a.protocol) ||
      !['http:', 'https:'].includes(b.protocol)) {
    throw new Error('This example only supports HTTP(S) tuple origins');
  }
  return a.origin === b.origin;
}

const base = 'https://app.example.com/dashboard';

console.log(sameHttpOrigin('/products', '/orders', base)); // true
console.log(sameHttpOrigin('/api', 'https://api.example.com/v1', base)); // false
console.log(sameHttpOrigin('https://app.example.com:443/a',
                           'https://app.example.com/b', base)); // true
```

For ordinary HTTP(S) URLs, `URL.origin` normalized by the parser accurately reflects the serialized origin. **Do not apply this string comparison to prove two opaque origins are equal**, because multiple distinct opaque origins can all serialize to `null`.

### There is no standard "extract site" using only `hostname.split('.')`

Example you should not use for security decisions:

```js
// WRONG for co.uk, github.io, other public suffixes, and special cases:
function naiveDomain(hostname) {
  return hostname.split('.').slice(-2).join('.');
}

console.log(naiveDomain('api.example.co.uk')); // "co.uk" => wrong
```

If an application **truly needs** to compute registrable domain / schemeful site, use a maintained Public Suffix List library that follows URL/browser rules, while handling IP addresses, localhost, and opaque origins. **There is no universal standard `window.location.site` property directly analogous to `window.location.origin`** to replace the full site algorithm.

### Useful exploration snippet

```js
const candidates = [
  'https://app.example.com/a',
  'https://api.example.com/v1',
  'https://app.example.com:8443/a',
  'http://app.example.com/a',
  'http://localhost:5173/a',
  'http://localhost:8080/a'
];

for (const input of candidates) {
  const u = new URL(input);
  console.log({
    href: u.href,
    origin: u.origin,
    protocol: u.protocol,
    hostname: u.hostname,
    port: u.port
  });
}
```

This is very good practice for distinguishing **scheme**, **host**, and **port** before reasoning about CORS and cookies.

## 21. Java Spring API: CORS must specify the exact origin, not the parent domain

Suppose:

```text
Frontend: https://app.example.com
Backend:  https://api.example.com

Same-site: YES.
Same-origin: NO.
```

If a Spring Web MVC backend wants to let the frontend read JSON via browser Fetch, it can configure the specific origin.

### Public endpoint example

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;

@RestController
public class ProductController {

    @CrossOrigin(origins = "https://app.example.com")
    @GetMapping("/api/products")
    public List<String> products() {
        return List.of("Pen", "Notebook");
    }
}
```

This is only a **Spring Web MVC example** assuming appropriate dependencies/configuration in the application. Security filters, reverse proxies, and gateways may process CORS before the controller, so check the actual response.

**Do not use `@CrossOrigin(origins = "https://example.com")` expecting it to automatically allow `https://app.example.com`.** The origins differ; you must declare the exact permitted frontend origin.

### With session cookies, policy is stricter

The API may require `Access-Control-Allow-Credentials: true` and a specific ACAO origin, alongside secure cookie configuration, CSRF protection, and auth. **Do not open wildcard origins with credentials**, do not trust every subdomain just for sharing a registrable domain, and do not disable CSRF protection "to stop CORS errors".

## 22. Inspecting with `curl`, DevTools, and gateway logs

### Using curl to simulate request Origin

```bash
# Simulate a cross-origin request from the frontend.
curl -i \
  -H 'Origin: https://app.example.com' \
  https://api.example.com/api/products

# Check preflight when using PUT with Authorization + JSON.
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.com/api/products/42
```

Curl shows the **HTTP status and CORS headers emitted by the server**, but **does not enforce browser SOP/CORS**. Curl returning `200 OK` does not prove JavaScript on `app.example.com` will be able to read the body.

### Analyzing with DevTools

| What to check | Question |
|---|---|
| **Page URL** | What are the scheme, host, and port of the running page? |
| **Request URL** | Is the target URL after resolution/redirect same-origin? |
| **Request `Origin`** | Which origin did the browser send? |
| **`Sec-Fetch-Site`** | Does the browser view the request as `same-origin`, `same-site`, `cross-site`, or `none`? |
| **Preflight `OPTIONS`** | Did the main request require preflight, and did preflight pass? |
| **Response ACAO/ACAC** | Does CORS allow the exact origin and credentials mode? |
| **Cookie headers** | Did cookies arrive on the request? What are their Domain/Path/SameSite/Secure scopes? |
| **Response status/body** | Is there a real `401`/`403`/`500`, or did the browser withhold it from the script? |
| **Redirects** | Was there a shift from HTTPS to HTTP or to another host/port? |
| **Cache** | Are `Vary: Origin` and private/no-store appropriate for user data? |

### A response can be valid yet unreadable by JavaScript

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"accountBalance":125000}
```

If the server **does not return an appropriate ACAO**, the browser can prevent scripts from another origin from reading the body. **A CORS failure does not mean the backend failed to process the request.** For side-effecting `POST`/`PUT` operations, idempotency or outcome checking is required to avoid blind retries when a response is hidden.

## 23. Common confusions

| Incorrect claim | Accurate understanding |
|---|---|
| "Same parent domain means same origin." | Different full host ⇒ cross-origin, even when registrable domains match. |
| "Same-origin only requires matching hostname." | Must match all of **scheme, host, port**. |
| "Same-site also checks port like SOP." | Schemeful site does not use port like origin does. |
| "HTTP and HTTPS on the same hostname are same-site." | Not under modern **schemeful same-site**. |
| "`:443` and omitting the port on HTTPS create different origins." | `443` is the HTTPS default port, so same origin. |
| "Different ports on localhost are same-origin." | Different port ⇒ cross-origin, even if same-site. |
| "`localhost` and `127.0.0.1` are same-origin." | Different host ⇒ different origin, not treated as same-site. |
| "Taking the last two hostname labels gives eTLD+1." | Fails on `co.uk`, `github.io`, and many public suffixes. |
| "Every name under `github.io` is same-site." | `github.io` has private PSL boundaries per assigned subdomain. |
| "Same managing organization means browsers trust each other automatically." | Browser permissions follow origin/site standards, not corporate ownership. |
| "If same-site, CORS passes automatically." | CORS compares origin; same-site cross-origin still needs proper configuration. |
| "ACAO only needs to return the parent domain." | ACAO must match the initiating origin exactly, not a related domain. |
| "`Origin` and `Host` both indicate the target server." | `Origin` states the initiating source; `Host` states the HTTP/1.1 target host. |
| "Cookies and `localStorage` are both shared by `Domain`." | Cookie `Domain` can be broad; `localStorage` is primarily per origin. |
| "Cookies are separated by port just like SOP." | Cookie `Domain`/`Path` does not use port as a boundary like origin does. |
| "`SameSite=Strict` alone prevents all CSRF from subdomains." | A different-origin subdomain can still be same-site; dedicated CSRF protection is needed. |
| "Fetch defaults to sending cookies to same-site cross-origin APIs." | Default credentials mode is `same-origin`; explicit configuration is required. |
| "Wildcard ACAO with ACAC `true` works for cookies." | Wildcard is invalid with credentialed Fetch. |
| "`Sec-Fetch-Site: same-site` means the request is definitely safe." | Same-site does not equal trusted; headers are not auth. |
| "CORS is an anti-CSRF mechanism." | CORS mainly controls HTTP response read access; requests can still be sent. |
| "Redirects and reverse proxies both preserve origin." | Redirects can change the browser URL; proxies keep the browser URL when using a same-origin path. |
| "`Origin: null` means a trusted local file." | It can be an opaque origin; do not trust by default. |
| "`document.domain` is the modern way to share data across subdomains." | Deprecated mechanism that does not relax all Fetch/storage checks. |
| "CORS only exists in HTTP/1.1." | Origin/CORS semantics do not change across HTTP/1.1, HTTP/2, and HTTP/3. |

## 24. Practice scenarios and answers

**Scenario 1 — Two paths.** Are `https://app.example.com/a` and `https://app.example.com/b?x=1` same-origin?

**Answer:** **Yes.** Same scheme/host/port; path and query are not part of the origin.

**Scenario 2 — Default port.** `https://app.example.com` vs. `https://app.example.com:443`?

**Answer:** **Same-origin**, because `443` is the HTTPS default port.

**Scenario 3 — Different port.** `https://app.example.com` and `https://app.example.com:8443`?

**Answer:** **Cross-origin yet same-site**, with the full hostname still matching.

**Scenario 4 — Different scheme.** `http://app.example.com` and `https://app.example.com`?

**Answer:** **Different origin and different schemeful site**, despite matching hostname.

**Scenario 5 — Two subdomains.** `https://app.example.com` and `https://api.example.com`?

**Answer:** **Cross-origin, same-site**, sharing registrable domain `example.com`.

**Scenario 6 — Apex and www.** `https://example.com` vs. `https://www.example.com`?

**Answer:** **Cross-origin yet same-site**, because hostnames differ while registrable domain matches.

**Scenario 7 — Two localhost ports.** `http://localhost:5173` and `http://localhost:8080`?

**Answer:** **Cross-origin, same-site** by localhost scheme/host; ports differ.

**Scenario 8 — Localhost vs. loopback IP.** `http://localhost:8080` and `http://127.0.0.1:8080`?

**Answer:** **Different origin and not considered same-site**; hosts differ even though both reach the same machine.

**Scenario 9 — Multi-level public suffix.** `https://a.example.co.uk` and `https://b.example.co.uk`?

**Answer:** **Same-site** under registrable domain `example.co.uk`, yet **cross-origin** because hosts differ. Do not compute site from the last two labels `co.uk`.

**Scenario 10 — Independent hosting.** `https://alice.github.io` and `https://bob.github.io`?

**Answer:** **Cross-site** when using the private PSL where `github.io` is a public suffix. Do not treat two independent account owners as the same site.

**Scenario 11 — CORS between subdomains.** `https://app.example.com` fetches `https://api.example.com`. Is ACAO `https://example.com` sufficient?

**Answer:** **No.** ACAO must permit the actual origin `https://app.example.com`, not merely the registrable domain.

**Scenario 12 — Host-only cookie.** API at `api.example.com` sets a cookie without `Domain`. Does the cookie automatically apply to `app.example.com`?

**Answer:** **No.** A host-only cookie applies only to the host that set it and related cookie conditions.

**Scenario 13 — Domain cookie.** API sets `Domain=example.com`. Can the cookie be sent to both `app` and `api`?

**Answer:** **Possibly**, if the domain attribute is valid and Path/Secure/SameSite/credentials/browser policy conditions all permit. It does not merge the two origins into one.

**Scenario 14 — Cookies and ports.** Two APIs on the same host use ports `443` and `8443`. Are cookies automatically separated by port like `localStorage`?

**Answer:** **Not** in the same way. Cookie scope does not partition by port like origin; host/domain/path and other policies must be evaluated.

**Scenario 15 — Same-site cross-origin Fetch.** Page `app.example.com` calls `api.example.com` without setting `credentials`. Are API cookies sent automatically just because they are same-site?

**Answer:** **Not by default.** Fetch defaults to `same-origin` credentials mode; cross-origin requests need appropriate configuration if cookies are used.

**Scenario 16 — Credentialed CORS.** Fetch uses `credentials: 'include'`, and the server returns ACAO `*` with ACAC `true`. Can JavaScript read it?

**Answer:** **No.** With credentialed Fetch, wildcard ACAO is invalid; a specific origin is required.

**Scenario 17 — LocalStorage.** A script at `https://api.example.com` wants to read `localStorage` of `https://app.example.com`. Does same-site help?

**Answer:** **No.** Browser storage enforces origin/storage-key boundaries and is not automatically shared by registrable domain.

**Scenario 18 — Cross-subdomain CSRF.** A sibling subdomain on the same site is compromised. Does `SameSite=Strict` prove every request from it is safe?

**Answer:** **No.** Same-site does not mean same-origin or trusted; CSRF protection and authorization checks are still required.

**Scenario 19 — Fetch Metadata.** A request has `Sec-Fetch-Site: same-site` while `Origin` differs from the target host. Can CORS be skipped?

**Answer:** **No.** The browser still checks CORS for cross-origin Fetch where applicable.

**Scenario 20 — Reverse proxy.** Page `http://localhost:5173` calls `/api/products`, and the dev server proxies to `:8080`. Is the browser making a same-origin call?

**Answer:** **Yes**, if the URL the browser sends is actually `http://localhost:5173/api/products` and the `:5173` server proxies internally.

**Scenario 21 — Redirect.** Page `:5173` receives `302 Location: http://localhost:8080/api/products` and the browser follows it. Is it still same-origin?

**Answer:** **No.** The target URL uses port `8080`, different from the page origin; a redirect is not a proxy.

**Scenario 22 — Opaque origin.** Two sandboxed iframes both have `Origin: null`. Do they share the same origin?

**Answer:** **Cannot be concluded**; distinct opaque origins can both serialize to `null`.

**Scenario 23 — Public API returns 200.** Server `api.example.com` returns `200` without ACAO when frontend `app.example.com` fetches. Can the browser block reading the response?

**Answer:** **Yes.** Same-site does not waive CORS; a server status `200` does not guarantee scripts can read the body.

**Scenario 24 — Host and Origin.** A request has `Host: api.example.com` and `Origin: https://app.example.com`. Which field is the target URL host?

**Answer:** `Host` is the HTTP/1.1 target host; `Origin` is the initiating origin, not the target.

## 25. Goal-oriented decision checklist

When encountering two URLs that "look like the same domain", check in order:

1. **Identify both complete URLs.** Scheme, host, port, path, and final redirect.
2. **Compare same-origin.** Same scheme, host, and effective port after normalization?
3. **If same-site is needed, find the registrable domain via PSL.** Do not slice the last two labels of the hostname.
4. **Compare schemeful site.** Same scheme and same registrable domain / appropriate host identifier?
5. **State clearly what "same domain" means.** Same full hostname, registrable domain, or DNS zone?
6. **If JavaScript needs to read an API**, verify SOP/CORS based on origin, not same-site.
7. **If cookies need to be sent**, verify `Domain`/host-only, Path, Secure, SameSite, credentials mode, and privacy policies.
8. **If storage/DOM needs to be shared**, verify origin and Web API policies; same-site is insufficient.
9. **If defending against CSRF**, do not rely solely on SameSite or ACAO; account for sibling subdomains and side-effecting requests.
10. **If using Fetch Metadata**, read `Sec-Fetch-Site` as a site-relationship signal, not proof of identity.
11. **If CDNs/proxies/redirects are involved**, identify the URL the browser actually calls, the final origin, cookies, and cache headers.
12. **If opaque origins/`Origin: null` appear**, do not use naive string comparisons to grant access.
13. **If errors occur only in browsers**, compare with `curl` and check DevTools Network/Console; CORS differs from HTTP/transport errors.
14. **If implementing a Java API**, allowlist the exact frontend origin, retain auth/authorization/CSRF, and handle CORS at the right gateway/security layer.

**Conclusion:** **Same-origin** is the strict **scheme + host + port** comparison used extensively in SOP and cross-document data-read permissions. **Same-site** (under the schemeful model) uses **scheme + registrable domain**, ignores port, and can encompass multiple subdomains/ports with different origins. **"Same domain"** only has clear meaning when you specify whether you mean full hostname, registrable domain, or DNS zone. Choosing the right concept prevents the most common pitfalls: **same-site yet blocked by CORS**, **shared cookies yet unshared storage**, or **`SameSite` cookies failing to block threats from an untrusted subdomain**.

### References

- [WHATWG HTML — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): tuple origins, opaque origins, and document access policies.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): URL parsing, normalization, and serialized origins.
- [WHATWG Fetch — CORS Protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): checking `Origin`, ACAO, preflight, and credentials.
- [RFC 6265bis — HTTP State Management Mechanism (IETF draft)](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): cookie `Domain`, `SameSite`, and modern cookie rules; consult the current draft/standard when implementing.
- [Public Suffix List](https://publicsuffix.org/): public suffix boundaries, including multi-label suffixes and hosting services.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): SOP, cross-origin DOM access, and exceptions.
- [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie scope, `SameSite` attribute, and secure practices.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): response headers, credentials, and debugging.
- [MDN — Fetch metadata request headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Fetch_metadata_request_headers): `Sec-Fetch-Site` and supporting signals for request validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL targets, request/response headers, and semantics across HTTP versions.
