# Public Suffix — Domain Boundaries in the Site and Origin Model

> **Chapter:** Sites and Origins  
> **Goal:** Understand public suffixes, the Public Suffix List (PSL), registrable domains (eTLD+1), and rules for determining site and origin; apply this knowledge when designing cookies, CSRF defenses, CORS, tenant isolation, and verifying policies in browsers.

## 1. Why Is the Public Suffix Concept Needed?

Suppose a user opens the following addresses:

- `https://cart.shop.example.co.uk`
- `https://login.example.co.uk`
- `https://alice.github.io`
- `https://bob.github.io`

The first two pages may belong to the same organization managing the domain `example.co.uk`. By contrast, the latter two may be published by **two different people** on a shared hosting platform, even though both end with `github.io`.

If a program simply takes the **last two labels** of a hostname to determine the “root domain,” it will draw the wrong conclusion. For `cart.shop.example.co.uk`, the last two labels are `co.uk`, which is a shared registration space. For `alice.github.io` and `bob.github.io`, taking `github.io` could likewise lump two independent tenants into the same site.

Browsers need to know where the **public domain suffix** ends and where the domain portion registered or managed independently by a single party begins. This information directly affects cookie scope and how **same-site/cross-site** requests are classified.

A **public suffix** is a domain separation boundary used for those purposes; the **Public Suffix List (PSL)** is the rule set that helps determine this boundary.

## 2. Definitions: Public Suffix, PSL, and Registrable Domain

A **public suffix** is the suffix portion of a hostname beneath which independent parties may directly register or be allocated domains. A public suffix does not necessarily consist of just a single label.

A **registrable domain** is the public suffix plus **one label immediately to its left**. The common term in programming is **eTLD+1** (*effective top-level domain plus one*). Labels preceding the registrable domain form the subdomain portion.

| Hostname | Public suffix | Registrable domain (eTLD+1) | Subdomain |
| --- | --- | --- | --- |
| `shop.example.com` | `com` | `example.com` | `shop` |
| `cart.shop.example.co.uk` | `co.uk` | `example.co.uk` | `cart.shop` |
| `api.example.com.au` | `com.au` | `example.com.au` | `api` |
| `alice.github.io` | `github.io` when including PRIVATE | `alice.github.io` | None |
| `bob.github.io` | `github.io` when including PRIVATE | `bob.github.io` | None |
| `co.uk` | `co.uk` | No left label | Not applicable |

```text
cart.shop.example.co.uk
│    │    │       └─┬─┘
│    │    │         └── public suffix: co.uk
│    │    └──────────── registrable domain: example.co.uk
└────┴───────────────── subdomain: cart.shop
```

**The PSL is not a list of all registered domains.** A PSL entry describes a boundary rule; it does not tell you who currently owns `example.co.uk` or whether the website hosted there is trustworthy.

The term “effective top-level domain” is also not synonymous with a **DNS TLD**. `uk` is a TLD, whereas `co.uk` is an example of a multi-label public suffix. Similarly, `io` is a TLD, yet `github.io` can be treated as a public suffix in the PRIVATE section.

## 3. Why Can't Public Suffixes Be Inferred from DNS or Label Count?

DNS answers what records a hostname has or where it points. It cannot inherently determine shared registration boundaries, registry policies, or boundaries between tenants on a hosting service.

| Concept | Role | Examples |
| --- | --- | --- |
| **TLD** | Top-level label beneath the DNS root | `com`, `uk`, `io` |
| **Public suffix** | Shared registration or separation boundary per the PSL | `com`, `co.uk`, `github.io` with PRIVATE |
| **Registrable domain** | One label immediately before the public suffix | `example.com`, `example.co.uk`, `alice.github.io` |
| **Subdomain** | Additional labels preceding the registrable domain | `cart.shop` in `cart.shop.example.co.uk` |

A function like `hostname.split(".").slice(-2)` returns `co.uk` for `cart.shop.example.co.uk`, even though the site is normally managed under `example.co.uk`. That approach also fails for wildcard public suffixes and exception rules.

For special hosts such as IPs, `localhost`, internal names, or URLs with opaque origins, the same eTLD+1 formula cannot be applied mechanically. Browsers and URL/PSL libraries need dedicated rules depending on the input type.

## 4. How the PSL Represents Rules and Handles Exceptions

The PSL contains multiple rule forms:

1. **Standard rules:** e.g., `co.uk`, specifying a suffix that can be shared across multiple registered domains.
2. **Wildcard rules:** of the form `*.suffix`, indicating that a corresponding label to the left is also part of the public suffix.
3. **Exception rules:** prefixed with `!` before a name; overrides a special case where a wildcard might otherwise match too broadly.

Illustrative syntax example:

```text
co.uk
*.ck
!www.ck
```

Assuming the wildcard rule `*.ck` is active, for hostname `a.b.ck` the public suffix can be `b.ck` and the registrable domain `a.b.ck`. When an exception like `!www.ck` is encountered, the algorithm must prioritize the exception rule before concluding the suffix.

This is why you should use a **PSL algorithm and maintained list data**, rather than writing regexes or fixed label slicing. Rules can change over time, so specific domain examples must be checked against the PSL version in use in your actual environment.

Determining the public suffix per the PSL generally involves: normalizing the hostname, finding matching rules, applying specificity/exception precedence, and taking one label to the left of the suffix as the registrable domain if present. If the hostname is only a public suffix, there is **no registrable domain** in that parse.

## 5. The ICANN and PRIVATE Sections of the Public Suffix List

The PSL has two rule groups that must be distinguished:

| Group | Primary purpose | Examples |
| --- | --- | --- |
| **ICANN** | Separates domains per public registration and registry rules | `com`, `co.uk`, `com.au` |
| **PRIVATE** | Allows hosting providers to isolate domains/tenants managed by independent customers | `github.io` is a common example |

Suppose Alice has `alice.github.io` and Bob has `bob.github.io`. If a library **ignores PRIVATE**, it may treat `io` as the suffix and `github.io` as the registrable domain for both. If the library **includes PRIVATE** and contains the `github.io` rule, the registrable domains will be `alice.github.io` and `bob.github.io`, respectively.

This difference matters for **same-site/cross-site classification**, cookie boundaries, and multi-tenant service security. However, the two hostnames are already **cross-origin** because their hosts differ, regardless of PRIVATE mode. The PSL is not the mechanism that creates the Same-Origin Policy.

Libraries and browsers do not necessarily share the exact same PSL version or PRIVATE-handling options. When using eTLD+1 in security checks, you must know the exact **dataset and mode** of the component enforcing it, and test multi-tenant hosting cases.

## 6. From Public Suffix to Site; Distinguishing from Origin

A standard HTTP(S) URL has an **origin** consisting of:

```text
origin = scheme + hostname + port
```

In mechanisms using **schemeful same-site**, a site is typically determined by:

```text
site = scheme + registrable domain
```

This is an explanatory formula for standard DNS hostnames that have a registrable domain. For IP literals, `localhost`, opaque origins, and certain special URLs, browsers have separate rules.

Compare against `https://shop.example.co.uk/cart`:

| URL | Same origin? | Same site under schemeful same-site? | Explanation |
| --- | --- | --- | --- |
| `https://shop.example.co.uk/orders` | Yes | Yes | Same scheme, hostname, and port |
| `https://api.example.co.uk/products` | No | Yes | Different hostname, same eTLD+1 and scheme |
| `https://support.example.co.uk/` | No | Yes | Different subdomain within the same site |
| `http://shop.example.co.uk/` | No | No | HTTP scheme differs from HTTPS |
| `https://shop.other.co.uk/` | No | No | Different registrable domain |
| `https://shop.example.co.uk:8443/` | No | Yes | Different port; port is not part of site |

```mermaid
flowchart TD
  A["https://shop.example.co.uk"] --> O1["Origin: shop.example.co.uk + HTTPS + port 443"]
  B["https://api.example.co.uk"] --> O2["Origin: api.example.co.uk + HTTPS + port 443"]
  A --> S["Site: https + example.co.uk"]
  B --> S
  O1 -. "Cross-origin" .- O2
  S --> C["May be same-site for SameSite cookies"]
```

**Consequence:** “same-site” does not mean “same permission to read data.” `https://app.example.com` and `https://api.example.com` are still cross-origin, so JavaScript normally must be granted CORS permission by the API before reading responses. SOP still blocks arbitrary access to the DOM of a cross-origin iframe.

## 7. Cookies, Public Suffixes, and Supercookies

A crucial role of the PSL is preventing websites from setting overly broad cookies on shared suffixes. Suppose the server at `https://shop.example.co.uk` returns:

```http
Set-Cookie: shared=attacker; Domain=co.uk; Path=/; Secure
```

If a browser accepted `Domain=co.uk`, one website under `co.uk` could affect cookies meant for many unrelated websites. This overly broad scope is often called a **supercookie** in the public-suffix context.

Therefore, modern browsers generally **reject cookies with a `Domain` attribute pointing to a public suffix** such as `co.uk` or `com`. Examples:

| Cookie sent by `shop.example.co.uk` | Expectation | Explanation |
| --- | --- | --- |
| `sid=1; Domain=co.uk; Path=/; Secure` | Rejected | `co.uk` is a public suffix |
| `sid=1; Domain=example.co.uk; Path=/; Secure` | May be accepted | Valid parent domain, not a public suffix |
| `sid=1; Domain=other.co.uk; Path=/; Secure` | Rejected | Not within the scope of the cookie-sending host |
| `sid=1; Path=/; Secure; HttpOnly` | Host-only cookie | No `Domain` declared, so bound only to the issuing host |

This hypothetical example also depends on an HTTPS connection, cookie state, browser permissions, and request context. Do not use production endpoints you do not own or manage for testing.

### Host-Only Cookies and the `__Host-` Prefix

When a session cookie is needed only on a single host, applications should consider a cookie without a `Domain` attribute:

```http
Set-Cookie: __Host-session=opaque-session; Path=/; Secure; HttpOnly; SameSite=Lax
```

In browsers supporting prefixes, `__Host-` requires `Secure`, `Path=/`, and **no `Domain`**. This helps reduce certain risks where another subdomain sets a cookie with the same name on the parent domain.

PSL, host-only cookies, `HttpOnly`, and `SameSite` address **different** problems:

- **PSL:** protects shared domain boundaries, especially preventing cookies from spanning a public suffix.
- **Host-only and `__Host-`:** narrows cookie scope within a multi-subdomain system.
- **`HttpOnly`:** prevents JavaScript from reading the cookie value via `document.cookie`, without preventing the browser from sending eligible cookies in requests.
- **`Secure`:** restricts cookie transmission to secure connections; **`SameSite`:** regulates cookie sending in same-site/cross-site contexts.

`Path` is a cookie-sending scope attribute, **not a trusted security boundary** between applications sharing a host. Nor do ports isolate cookies the way ports distinguish origins.

## 8. `SameSite`, Subdomains, and CSRF

`SameSite` cookies rely on site relationships; in the *schemeful same-site* model, the scheme also participates in the determination. Because `app.example.co.uk` and `api.example.co.uk` can be same-site yet cross-origin, a request between them may be treated as same-site under cookie policy, even though JavaScript is still restricted from reading responses by CORS.

```text
https://app.example.co.uk  →  https://api.example.co.uk
Cross-origin, same-site (same scheme + example.co.uk).

https://app.example.co.uk  →  https://login.other.co.uk
Cross-origin, cross-site.

http://app.example.co.uk   →  https://api.example.co.uk
Cross-origin and cross-site in the schemeful same-site model.
```

`SameSite=Lax` curtails cookie sending in many cross-site contexts, though certain top-level navigations are permitted under policy rules. `SameSite=Strict` is stricter in cross-site contexts. `SameSite=None` generally requires `Secure` and can still be affected by browser third-party cookie policies.

**A same-site subdomain is not automatically trustworthy.** Suppose `uploads.example.com` lets users upload HTML or custom content, while `app.example.com` provides money-transfer functionality. Requests from `uploads` can belong to the same site as `app` even though the two origins differ. Hence, the application still needs CSRF tokens, `Origin`/`Referer` checks where appropriate, account authorization, and protection against state-changing GET requests.

The PSL helps classify sites; it does not authenticate user intent and does not replace CSRF protection.

## 9. Private Suffixes in Multi-Tenant Services

A hosting platform might issue addresses such as:

```text
alice.hosting.example
bob.hosting.example
```

If `hosting.example` is used as a public suffix in the PRIVATE section of compatible implementations, the two tenants can be separated into two registrable domains. This limits the risk of same-site status and overly broad cookies being shared under PSL-based classification.

| Risk | How does PSL/PRIVATE help? | What defenses are still required? |
| --- | --- | --- |
| Tenant sets a cookie for the shared domain | Can cause browsers to reject `Domain` cookies on the private suffix | Host-only session cookies, cookie scope monitoring |
| Two tenants mistakenly treated as same-site | Can distinguish each tenant's registrable domain | CSRF tokens and server-side permission checks |
| Tenant reads another tenant's DOM | Not the PSL's job; SOP already isolates distinct-origin hostnames | Validate `postMessage` origins, iframe permissions, and shared data |
| Tenant hijacks another tenant's subdomain or content | Does not address | Hostname provisioning/deprovisioning workflows, DNS hygiene, and subdomain takeover prevention |
| XSS script runs inside a tenant's origin | Does not address | Output encoding, CSP, Trusted Types, data authorization |

Adding a PRIVATE rule is a sound governance choice for a service, but it should not be treated as a substitute for application isolation, authentication, and authorization.

## 10. What Permissions Does a Public Suffix Not Decide?

### SOP and CORS Still Use Origin

The **Same-Origin Policy** protects DOM and data read boundaries between origins. For cross-origin HTTP responses, **CORS** lets the server specify which origins scripts may read.

For example, when a frontend at `https://app.example.co.uk` calls an API at `https://api.example.co.uk`, the API response may return:

```http
Access-Control-Allow-Origin: https://app.example.co.uk
Vary: Origin
```

This header must specify the exact **origin**, not `example.co.uk` implicitly treated as all subdomains. If credentials are used, additional CORS conditions apply and cookies must still satisfy sending policies; the server must enforce authentication and per-resource authorization.

### The PSL Does Not Automatically Prevent XSS, Clickjacking, or Session Hijacking

XSS running inside an application's origin can access whatever data the application is permitted to access, regardless of the PSL. **CSP**, **Trusted Types**, context-aware data handling, and avoiding dangerous DOM sinks help mitigate this risk. Clickjacking requires CSP `frame-ancestors` or `X-Frame-Options` in appropriate environments. `Secure`/`HttpOnly` cookies, CSRF tokens, and server-side authorization checks remain independent layers.

### Nor Does the PSL Prove Ownership or Trustworthiness

A PSL parser can tell you that `example.com` is a registrable domain. It **cannot prove** that a specific company owns the domain, that its HTTPS certificate is valid, that the hostname has not been taken over, or that the page content is not phishing. Those checks belong to other mechanisms.

## 11. Safe PSL Parsing in Source Code

Do not slice hostnames by a fixed label count:

```js
// Fails for co.uk, com.au, wildcards, exceptions, and private suffixes.
function lastTwoLabels(hostname) {
  return hostname.split(".").slice(-2).join(".");
}
```

Instead, use a library with maintained PSL data. For example, using `tldts` in the JavaScript ecosystem (after installing the dependency):

```js
import { parse } from "tldts";

for (const address of [
  "https://cart.shop.example.co.uk",
  "https://alice.github.io",
  "https://bob.github.io",
]) {
  const result = parse(address, { allowPrivateDomains: true });
  console.log({
    address,
    hostname: result.hostname,
    publicSuffix: result.publicSuffix,
    registrableDomain: result.domain,
    isPrivate: result.isPrivate,
  });
}
```

Expected output: `cart.shop.example.co.uk` has suffix `co.uk` and domain `example.co.uk`; `alice.github.io` and `bob.github.io` are separated when `github.io` is in the PRIVATE section of the PSL version in use.

When putting such code into a production system, verify the following points:

1. **PSL version:** rules may be added, removed, or modified over time. Ensure you have an update strategy and tests for changes.
2. **Enabling/disabling PRIVATE:** depending on the use case, the application may need to evaluate service-provider rules as well. Never guess library defaults.
3. **URL/hostname normalization:** use a reliable URL parser, handling IDN/punycode, trailing dots, case sensitivity, and invalid domain names.
4. **Special cases:** `localhost`, IPs, internal hostnames, opaque origins, or bare public suffixes must be handled explicitly; do not fabricate an eTLD+1.
5. **Security purpose:** comparing eTLD+1 to classify sites is **different** from validating which origins are permitted to call an API, receive messages, or access data.

### Avoid Uncontrolled String-Suffix Hostname Comparisons

```js
// Do not use to verify an authorized partner:
hostname.endsWith("example.com");
```

The expression above would permit the hostname `attackerexample.com`. If a business case genuinely requires matching subdomains of a domain, at minimum check the label boundary:

```js
function withinDomain(hostname, domain) {
  const host = hostname.toLowerCase();
  const base = domain.toLowerCase();
  return host === base || host.endsWith("." + base);
}
```

This example only illustrates **label matching**; before using it for security decisions, you must parse/normalize the hostname, verify scheme/port where needed, evaluate untrusted subdomain risks, and enforce server-side authorization. For CORS or `postMessage`, an **explicit origin list** is usually easier to audit than allowing all subdomains.

## 12. Verification in Browsers and Libraries

### Experiment A — Rejecting Cookies on a Public Suffix

On a **test HTTPS application you own** with an illustrative hostname like `shop.example.co.uk`, configure an endpoint to return three response headers:

```http
Set-Cookie: too-wide=1; Domain=co.uk; Path=/; Secure; SameSite=Lax
Set-Cookie: parent-scope=1; Domain=example.co.uk; Path=/; Secure; SameSite=Lax
Set-Cookie: host-only=1; Path=/; Secure; HttpOnly; SameSite=Lax
```

In DevTools, inspect **Network → Response Headers** and blocked-cookie info; then check **Application/Storage → Cookies**. Expect the cookie with `Domain=co.uk` to be rejected; the `Domain=example.co.uk` cookie may be accepted if other conditions pass; the cookie without `Domain` binds to the issuing host. `HttpOnly` cookies must be inspected via DevTools, not read via `document.cookie`.

The domains are illustrative only; during actual testing, substitute a hostname you manage and a corresponding suffix from the PSL.

### Experiment B — Same-Site Yet Cross-Origin

In a test environment with two separate HTTPS hosts `app.example.co.uk` and `api.example.co.uk`:

1. Open the app on `app` and inspect `location.origin` in the Console.
2. Call `fetch("https://api.example.co.uk/data")`; observe `Origin`, `Access-Control-Allow-Origin`, and any preflight requests.
3. Use DevTools Network to verify whether the request was sent and whether JavaScript could read the response.
4. Inspect cookies and their `Domain` and `SameSite` attributes. Conclude that the two hosts can be **same-site** yet **cross-origin**.

Do not disable SOP or widen CORS just to make a test pass. A CORS error does not always mean the request never reached the server.

### Experiment C — Comparing PRIVATE Rules

Parse `alice.github.io` and `bob.github.io` with a PSL library in ICANN-only mode and in PRIVATE-included mode. Record the public suffix, registrable domain, and same-site/cross-site conclusion; verify the result against the library's specific PSL version.

This experiment tests **domain classification**. It does not grant permission to read any tenant's pages or data.

## 13. Design Scenario: Multiple Subdomains, Multiple Trust Levels

An e-commerce application has the following hosts:

```text
https://app.example.com
https://api.example.com
https://uploads.example.com
https://pay.example.com
```

They may share the registrable domain `example.com` and be same-site when schemes match, yet each origin has a different trust level. `uploads` may host customer content, while `pay` handles sensitive transactions.

An appropriate defensive design:

- **Do not share cookies more broadly than necessary.** Consider host-only cookies or the `__Host-` prefix for login sessions. Do not default to `Domain=example.com` merely because the hosts are same-site.
- **Restrict API read access.** Allow CORS only for valid frontend origins; enforce authentication, authorization, and CSRF protection on the server.
- **Isolate untrusted content.** For user-controlled uploads, evaluate separating the host/registrable domain, CSP, and sandboxing to mitigate XSS and cross-impact.
- **Prevent clickjacking.** Payment pages can return CSP `frame-ancestors 'none'` if there is no need to be framed.
- **Verify in practice.** Inspect cookies, Network, Console, response headers, and scenarios where a subdomain is replaced or taken over.

Moving `uploads` to a separate registrable domain can change the site boundary, but does not automatically replace session, permission, and data protections.

## 14. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “A public suffix is just a TLD.” | There are multi-label public suffixes as well as PRIVATE suffixes from hosting providers. |
| “eTLD+1 is always the last two labels.” | `co.uk`, wildcards, exceptions, and PRIVATE rules break fixed slicing. |
| “Two subdomains sharing an eTLD+1 are same-origin.” | Origin also evaluates hostname, scheme, and port. |
| “Same-site means they can read each other's DOM and responses.” | SOP/CORS still govern read access between origins. |
| “`SameSite` already replaces CSRF tokens.” | Same-site may contain less-trusted subdomains; the server must verify intent and permissions. |
| “The PSL certifies who owns a domain.” | The PSL only describes domain classification boundaries. |
| “PRIVATE is always enabled in every library.” | You must check the specific option and version. |
| “The browser blocking `Domain=co.uk` means cookies are safe.” | You still need host scoping, `Secure`, `HttpOnly`, `SameSite`, XSS/CSRF defenses, and session checks. |
| “CORS can accept just eTLD+1 to allow all subdomains automatically.” | CORS evaluates by origin, and does not automatically open every host in a registrable domain. |

## 15. Self-Check Questions

1. Why can `co.uk` be a public suffix even though the DNS TLD is `uk`?
2. For `cart.shop.example.co.uk`, identify the public suffix, registrable domain, and subdomain.
3. Why can `alice.github.io` and `bob.github.io` become two distinct sites when PRIVATE is enabled?
4. Why is `https://api.example.co.uk` cross-origin yet potentially same-site with `https://app.example.co.uk`?
5. What risk could arise if a browser accepted a `Domain=co.uk` cookie?
6. Why does a `SameSite=Lax` cookie not automatically protect every sensitive operation in a multi-subdomain system?
7. Why can checks like `hostname.split(".").slice(-2)` or `hostname.endsWith("example.com")` cause security bugs?
8. When frontend JavaScript needs to read API HTTP responses, should CORS be configured by origin or merely by eTLD+1?

**Key takeaway:** The PSL helps distinguish public suffixes from independently registerable domains (**registrable domain/eTLD+1**). From there, browsers determine **sites** and prevent cookies from crossing shared-suffix boundaries. However, **public suffix, site, and origin are not the same concept**: SOP/CORS protect read access across origins; cookies/`SameSite` depend on cookie scope and site; CSP, Trusted Types, CSRF protection, and authorization protect other layers of the application. Every policy must be designed around its exact boundary and verified in real browsers.
