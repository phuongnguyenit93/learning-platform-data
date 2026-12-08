# Registrable Domain: Properly Understanding eTLD+1 in Browser Security

**Chapter:** Sites and Origins  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

When looking at `https://shop.example.co.uk` and `https://api.example.co.uk`, many people recognize that these are two **different origins**, yet are unsure whether they share the **same site**. To answer that, browsers need the concept of a **registrable domain**: the domain portion determined by taking the *public suffix* plus one label immediately to its left, commonly called **eTLD+1**.

The registrable domain is a core component when interpreting **same-site**, `SameSite` cookies, `Domain` attribute restrictions, storage partitioning, and several web security policies. However, a registrable domain **is not an origin**, nor does it prove that every subdomain belongs to the same trusted entity.

## 1. Lesson Objectives

After completing this lesson, you will be able to:

1. Accurately identify the *public suffix*, *registrable domain*, and subdomains of a hostname.
2. Explain why `example.co.uk` is the registrable domain of `shop.example.co.uk`, rather than `co.uk`.
3. Distinguish **same-origin**, **schemeful same-site**, and **cross-site**, including when ports or protocols differ.
4. Predict the scope of host-only cookies, `Domain`-scoped cookies, and the impact of `SameSite`.
5. Identify risks from untrusted subdomains, shared hosting, open redirects, and overly broad CORS allowlists.
6. Use a library that understands the Public Suffix List (PSL) for verification instead of splitting hostname strings by dots.

## 2. What Are a Public Suffix and a Registrable Domain?

A **public suffix** is a domain suffix under which external parties can register or be allocated independent namespaces, depending on the provider's policy. Common examples:

- `com` is a single-label public suffix.
- `co.uk` is a multi-label public suffix.
- `github.io` appears in the **PRIVATE** section of the Public Suffix List; when computed with this section enabled, each website such as `alice.github.io` has a separate site from `bob.github.io`.

A **registrable domain** (eTLD+1) is the domain consisting of the public suffix plus **one label immediately to its left**. Example:

```text
shop.api.example.co.uk
│    │   └───┬────┘
│    │       └── registrable domain: example.co.uk
│    └─────────── subdomain: api
└──────────────── subdomain: shop

public suffix: co.uk
registrable domain: example.co.uk
full hostname: shop.api.example.co.uk
```

The term “eTLD” (*effective top-level domain*) frequently appears in **eTLD+1**. Here, eTLD corresponds to the public suffix identified by the browser from the PSL—it is **not** always just the final TLD label such as `com` or `uk`.

### Analysis Examples

| Hostname | Public suffix | Registrable domain | Subdomain labels |
| --- | --- | --- | --- |
| `example.com` | `com` | `example.com` | None |
| `www.example.com` | `com` | `example.com` | `www` |
| `api.dev.example.com` | `com` | `example.com` | `api.dev` |
| `example.co.uk` | `co.uk` | `example.co.uk` | None |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` | `shop` |
| `alice.github.io` | `github.io` when considering PRIVATE | `alice.github.io` | None |
| `docs.alice.github.io` | `github.io` when considering PRIVATE | `alice.github.io` | `docs` |
| `bob.github.io` | `github.io` when considering PRIVATE | `bob.github.io` | None |

The `github.io` breakdown is especially important: `alice.github.io` and `bob.github.io` may be managed by **two independent users**. Treating both as the same site merely because both end with `github.io` can lead a security system to draw incorrect conclusions about trust.

> **Terminology limitation:** eTLD+1 generally reflects a registered or allocated boundary, not legal proof of ownership or a complete “trust boundary.” The owner of a registrable domain may delegate subdomains to teams, partners, customers, or external services.

## 3. Why Must You Use the Public Suffix List?

Suppose a developer computes the “root domain” using the last two labels:

```javascript
function guessRegistrableDomain(hostname) {
  return hostname.split(".").slice(-2).join(".");
}

console.log(guessRegistrableDomain("shop.example.co.uk"));
// "co.uk" — WRONG!
```

`co.uk` is a public suffix, not the registrable domain of `shop.example.co.uk`. This approach also fails for many multi-label suffixes, such as country-code domain structures and shared-hosting platforms in the PRIVATE section of the PSL.

### 3.1. What Does the Public Suffix List Contain?

The [Public Suffix List](https://publicsuffix.org/) is a dataset of domain suffixes used by applications and browsers to determine registration/allocation boundaries. The PSL is generally divided into:

- **ICANN:** rules corresponding to suffixes managed by the domain registration system and registries.
- **PRIVATE:** rules from platforms that grant private namespaces to multiple parties, such as subdomain-based hosting.

The PSL does not consist solely of plain domain entries: it also supports **wildcard rules** and **exception rules**. The algorithm must select the highest-priority matching rule, not merely search for a substring at the end of the hostname.

The dataset can change over time and across browser/library versions; boundary-case results must be verified against the PSL in use. A domain appearing in the PRIVATE section can produce different **site/cookie boundaries** than a library reading only the ICANN section.

### 3.2. How to Think About the Algorithm

For a standard HTTP(S) hostname:

1. Normalize the hostname according to the DNS/IDNA rules used by the library; eliminate ambiguity from uppercase letters, Unicode, or trailing dots.
2. Find the **public suffix** using the PSL lookup algorithm, accounting for wildcards and exceptions.
3. If at least one label remains before the public suffix, take exactly **that one label** plus the suffix to form the registrable domain.
4. Any remaining labels to the left of the registrable domain are subdomains.
5. If the hostname is an IP, `localhost`, or a name with no identifiable registrable domain, **do not invent an eTLD+1**. These cases require dedicated logic in web standards and applications.

A dedicated library such as `tldts` or a maintained PSL parser is the right choice for application code. Avoid regexes or `split(".").slice(-2)`.

## 4. How Does Registrable Domain Differ from Origin and Site?

Three terms are frequently mixed up:

- **Hostname:** the host name of a URL, e.g., `api.example.com`.
- **Origin:** the tuple **scheme + host + port**, e.g., `https://api.example.com:8443`.
- **Schemeful site:** typically **scheme + registrable domain** (excluding port), e.g., `https://example.com`.

For hosts without a registrable domain under the relevant rules, site computation has fallback mechanisms or special cases. Sites for opaque origins also follow dedicated rules. The table below focuses on standard DNS-based HTTPS/HTTP hostnames.

### 4.1. Comparing Same-Origin and Same-Site

Choose a reference page:

```text
https://shop.example.co.uk:443/home
origin = https://shop.example.co.uk
site   = https://example.co.uk
```

| Compared URL | Same origin? | Same schemeful site? | Reason |
| --- | --- | --- | --- |
| `https://shop.example.co.uk/cart` | Yes | Yes | Different path, same origin tuple |
| `https://api.example.co.uk/data` | No | Yes | Different host; same registrable domain and HTTPS |
| `https://shop.example.co.uk:8443/cart` | No | Yes | Port affects origin, does not affect site |
| `http://shop.example.co.uk/home` | No | No | HTTP scheme differs from HTTPS in schemeful same-site |
| `https://shop.example.com/home` | No | No | Different registrable domain |
| `https://customer.example.co.uk/home` | No | Yes | Different subdomain, yet still same schemeful site |
| `https://other.co.uk/home` | No | No | Different eTLD+1; only shares the public suffix `co.uk` |

**Important consequence:** two applications can be **same-site yet cross-origin**. The Same-Origin Policy (SOP) still prevents scripts on `shop.example.co.uk` from freely reading the DOM or `localStorage` of `api.example.co.uk`. The browser may treat them as same-site when evaluating cookies, but that **does not unlock DOM access**.

```mermaid
flowchart TD
  A["https://shop.example.co.uk<br/>Origin A"] -->|"same-site / cross-origin"| B["https://api.example.co.uk<br/>Origin B"]
  A -->|"cross-site / cross-origin"| C["https://other.co.uk<br/>Origin C"]
  A -->|"cross-site due to different scheme"| D["http://shop.example.co.uk<br/>Origin D"]
  E["Shared site of A and B:<br/>https://example.co.uk"]
  A -.-> E
  B -.-> E
```

### 4.2. Site Is Not the Answer for Every Policy

When reading web specifications, always ask **whether a mechanism uses origin or site**:

| Mechanism | Primary comparison scope/unit | Consequence |
| --- | --- | --- |
| SOP for DOM, Web Storage | Origin | Two same-site subdomains cannot freely read each other's DOM |
| Default `fetch` with `mode: "cors"` | CORS when cross-origin | Same-site APIs still require CORS for cross-origin response reading |
| Default `fetch` `credentials: "same-origin"` | Origin | Requests to another subdomain do not send credentials by default under this mode |
| `SameSite` cookies | Site and request context | Cross-origin yet same-site requests may still send eligible cookies |
| Cookie `Domain` | Domain-matching and public suffix rules | Cookies can apply across multiple subdomains if validly set |
| CSP `script-src 'self'`, `connect-src 'self'` | Origin of the protected document | `'self'` does not mean all subdomains sharing an eTLD+1 |
| `postMessage` `targetOrigin`/`event.origin` | Origin | Must validate exact scheme, host, and port |
| CSRF | Server-side request and session rules | SameSite is one defense layer, not a replacement for CSRF tokens |

In several standards, the phrase **“site for cookies”** also accounts for the top-level context and iframe ancestor chain. Therefore, not every cookie case can be decided solely by comparing two static URLs.

## 5. Cookies: Why the Registrable Domain Matters

A cookie can be scoped to a single host or widened to a valid parent domain. Browsers must prevent websites from arbitrarily setting cookies on a **public suffix** so that a site at `foo.co.uk` cannot create a cookie applying to all sites under `co.uk`.

### 5.1. Host-Only Cookies vs. Domain Cookies

Suppose a response comes from `https://app.example.co.uk`:

```http
Set-Cookie: session=abc; Secure; HttpOnly; Path=/; SameSite=Lax
```

**No `Domain` attribute** ⇒ **host-only** cookie, applying only to `app.example.co.uk` (subject to other conditions). The cookie does not automatically apply to `api.example.co.uk`.

Conversely:

```http
Set-Cookie: locale=vi; Domain=example.co.uk; Path=/; Secure; SameSite=Lax
```

A cookie with `Domain=example.co.uk` may be sent to `example.co.uk` and matching subdomains, including `app.example.co.uk` and `api.example.co.uk`. The `Domain` attribute does **not** establish an origin boundary; cookies also do **not** distinguish ports.

Examples to distinguish:

| Header from `app.example.co.uk` | Conceptual outcome | Why |
| --- | --- | --- |
| `Set-Cookie: a=1; Path=/; Secure` | Host-only for `app.example.co.uk` | No `Domain` specified |
| `Set-Cookie: a=1; Domain=example.co.uk; Secure` | May apply to parent domain and subdomains | Valid parent domain, not a public suffix |
| `Set-Cookie: a=1; Domain=co.uk; Secure` | Rejected by browser | `co.uk` is a public suffix |
| `Set-Cookie: a=1; Domain=other.co.uk; Secure` | Rejected | Cookie-issuing host does not belong to that domain |
| `Set-Cookie: a=1; Domain=api.example.co.uk; Secure` | Rejected | Host `app.example.co.uk` does not belong to sibling domain `api.example.co.uk` |

If a user is given `alice.github.io`, the PSL PRIVATE rule helps prevent this site from setting a `Domain=github.io` cookie that would affect independent sites like `bob.github.io`. This is a clear illustration of the benefit of the registrable-domain boundary.

### 5.2. Secure Cookies for Login Sessions

For sessions needed on only a single host, prefer host-only cookies with protective attributes:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to have `Secure`, `Path=/`, and **no `Domain`** (in supporting browsers), helping reduce the risk of cookies being widened or overwritten by unwanted subdomains. `HttpOnly` prevents JavaScript from reading the value via `document.cookie`; `SameSite` helps restrict certain CSRF scenarios; `Secure` requires transmission over a secure channel per browser rules.

Do not set `Domain=example.com` merely because “the whole app is on the same site.” A subdomain capable of returning responses, especially if compromised, can affect parent-scoped cookies. **Sharing cookies across subdomains** is an architectural decision that requires weighing the risks.

### 5.3. SameSite Does Not Replace SOP, CORS, or CSRF Protection

`SameSite` cookies are evaluated by site relationship, not strictly by origin.

Suppose a user is logged in to `https://bank.example.com`:

- `https://reports.example.com` and `https://bank.example.com` are normally **same-site** (same HTTPS scheme and registrable domain `example.com`).
- `https://attacker.example.net` and `https://bank.example.com` are **cross-site**.

If `reports.example.com` is controlled by a less-trusted party, code there can still attempt to send requests to `bank.example.com`. `SameSite=Strict`/`Lax` cookies may be sent on **same-site** requests if other conditions match. Consequently, relying solely on `SameSite` does not fully protect sensitive operations from compromised or untrusted same-site subdomains.

The server must verify authentication, authorization, **CSRF tokens** or an equivalent defense, and may check `Origin`/`Referer` and Fetch Metadata such as `Sec-Fetch-Site` per policy. `Sec-Fetch-Site: same-site` only describes the site relationship; **it does not mean the request came from an authorized origin**.

## 6. Two Same-Site Subdomains Still Need CORS

An app at `https://app.example.com` calls an API at `https://api.example.com`:

```javascript
const response = await fetch("https://api.example.com/profile", {
  credentials: "include"
});

if (!response.ok) throw new Error("API error");
const profile = await response.json();
```

Because the two hosts differ, this is a **cross-origin fetch**, even though they are same-site. If JavaScript in the app needs to read credentialed responses, the API must return an appropriate CORS policy:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

At the same time, the API's cookie must be eligible to be sent according to host/domain, `Secure`, `SameSite`, cookie policy, and credentials mode. CORS headers only govern **JavaScript's permission to read the response**; they do not set cookies, neutralize CSRF, or grant business-level authorization.

**Dangerous mistake:** seeing two hosts share the same eTLD+1 and then trusting every origin matching `https://*.example.com`. If a subdomain allows customers to publish their own content, one origin under that wildcard may contain attacker-controlled JavaScript. If the API allows credentialed CORS from any origin sharing the eTLD+1, sensitive responses risk leaking to that tenant.

Recommendation: maintain an allowlist of **explicit origins** specifying scheme, hostname, and port; enforce server-side checks for every action. Avoid reflecting the request origin using an overly broad suffix regex.

Example validating messages from a partner-hosted iframe:

```javascript
const trustedOrigin = "https://partner.example.com";
const iframe = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== iframe.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "resize") return;
  if (!Number.isInteger(data.height)) return;
  if (data.height < 200 || data.height > 1000) return;

  iframe.style.height = data.height + "px";
});
```

Do not use `event.origin.endsWith("example.com")` to authenticate the sender: it can inadvertently accept hosts such as `evil-example.com` and still extends trust to many legitimate yet untrusted subdomains.

## 7. Registrable Domain Boundaries in Multi-Tenant Systems

A provider may let customers host content on hosts such as:

```text
alice.platform.example.com
bob.platform.example.com
api.platform.example.com
```

All three share the registrable domain `example.com`, yet Alice and Bob are **two mutually untrusted tenants**. If Alice's page has XSS, the malicious code belongs to Alice's origin, which remains cross-origin from Bob or the API under SOP; however, the same-site relationship can allow certain `SameSite` cookies to be sent to the API on requests initiated by Alice.

Risks to manage:

1. **Subdomain takeover:** stale DNS/CNAME records pointing to unclaimed services can allow someone else to serve content on a same-site subdomain.
2. **Cookie tossing / cookie injection:** a less-trusted subdomain can set cookies with a broad `Domain`, causing confusion if the server handles duplicate cookie names unsafely.
3. **Overly broad CORS allowlists:** trusting every origin sharing an eTLD+1 can grant API read access to independent tenants.
4. **Over-reliance on SameSite:** requests from a malicious tenant may still be treated as same-site even though they are not an authorized request source.
5. **XSS in one tenant:** SOP still separates origins, but if scripts are shared, `postMessage` lacks checks, or cookies are broadly scoped, vulnerabilities can spill into other components.

**Recommended design:** serve customer-controlled content on a **separate registrable domain** or a platform with appropriate PSL PRIVATE rules when the operational model requires site separation; use host-only cookies; grant CORS and messaging permissions by exact origin; enforce auth, authorization, and CSRF protection on the server.

Adding a rule to the PRIVATE section of the PSL is **not an instant security toggle**: it requires governance processes and adoption by browsers/libraries; results can vary across dataset versions. Security architecture must protect the system even before every client updates.

## 8. How Does Registrable Domain Affect Security Headers?

Several mechanisms apply per origin or per dedicated policy, and do not default to matching by registrable domain:

| Scenario | Appropriate configuration | Remember |
| --- | --- | --- |
| Page should not be embedded by other sites | `Content-Security-Policy: frame-ancestors 'none'` | Header goes on the **response of the page being protected**, preventing clickjacking |
| Allow embedding only by your own app | `frame-ancestors 'self'` or explicit origin allowlist | `'self'` is an origin relationship, not shared eTLD+1 |
| Load scripts only from current origin | `script-src 'self'` | Does not automatically permit all subdomains of the same registrable domain |
| Connect only to current origin | `connect-src 'self'` | If an API on another subdomain is needed, declare that API source explicitly |
| API lets another app read responses | Specific-origin CORS allowlist | Avoid opening credentials to all same-site subdomains |
| Inserting untrusted HTML into the DOM | Safe DOM APIs, escaping/sanitizer, Trusted Types where supported | Registrable domain does not make HTML content safe |

For example, `https://app.example.com` might need to call an API at `https://api.example.com`:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.com; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

This is an **illustrative** configuration. In a real application, CSP must align with active scripts, styles, iframes, and API flows; `script-src 'self'` also restricts inline scripts unless an appropriate nonce/hash mechanism is used. For XSS, alongside CSP you should use output encoding, context-aware data handling, and Trusted Types to reduce DOM sink risks in supporting browsers.

## 9. Lab: Computing eTLD+1 Yourself Using a PSL Library

The goal of this lab is to observe the different outputs for **origin**, **registrable domain**, and **schemeful site**.

The `tldts` library is one example for PSL lookups. You can use another regularly updated library, provided you explicitly determine whether **PRIVATE domains** are enabled.

Create a new Node.js project (do not use real login data):

```bash
npm init -y
npm install tldts
```

Create `registrable-domain-lab.mjs`:

```javascript
import { getDomain, getPublicSuffix } from "tldts";

const urls = [
  "https://www.example.com:8443/account",
  "https://api.example.com/data",
  "http://api.example.com/data",
  "https://shop.example.co.uk/",
  "https://alice.github.io/",
  "https://bob.github.io/",
  "https://docs.alice.github.io/",
  "http://localhost:3000/",
  "http://localhost:4000/",
  "https://127.0.0.1:8443/"
];

function describe(rawUrl) {
  const url = new URL(rawUrl);
  const host = url.hostname.toLowerCase();
  const options = { allowPrivateDomains: true };

  const publicSuffix = getPublicSuffix(host, options);
  const registrableDomain = getDomain(host, options);

  // For HTTPS/HTTP illustration only. Special origins
  // and hostnames without eTLD+1 require specialized rules.
  const siteHost = registrableDomain ?? host;
  const schemefulSite = url.protocol + "//" + siteHost;

  return {
    url: rawUrl,
    origin: url.origin,
    publicSuffix,
    registrableDomain,
    schemefulSite
  };
}

for (const rawUrl of urls) {
  console.log(describe(rawUrl));
}
```

Run:

```bash
node registrable-domain-lab.mjs
```

Expected key results:

| URL | Registrable domain | Illustrative schemeful site |
| --- | --- | --- |
| `https://www.example.com:8443` | `example.com` | `https://example.com` |
| `https://api.example.com` | `example.com` | `https://example.com` |
| `http://api.example.com` | `example.com` | `http://example.com` |
| `https://shop.example.co.uk` | `example.co.uk` | `https://example.co.uk` |
| `https://alice.github.io` | `alice.github.io` with PRIVATE enabled | `https://alice.github.io` |
| `https://bob.github.io` | `bob.github.io` with PRIVATE enabled | `https://bob.github.io` |
| `https://docs.alice.github.io` | `alice.github.io` with PRIVATE enabled | `https://alice.github.io` |
| `http://localhost:3000` | Usually no eTLD+1 | Uses host: `http://localhost` |
| `http://localhost:4000` | Usually no eTLD+1 | Uses host: `http://localhost` |
| `https://127.0.0.1:8443` | No eTLD+1 | Uses IP: `https://127.0.0.1` |

**Experiment 1 — ports:** Compare `http://localhost:3000` with `http://localhost:4000`. Origins differ due to port, but the site is normally the same. Do not use two ports to simulate **cross-site** hosts.

**Experiment 2 — scheme:** Compare `http://api.example.com` with `https://api.example.com`. The registrable domain is the same, yet the schemeful sites differ.

**Experiment 3 — PRIVATE:** Switch `allowPrivateDomains` to `false` and observe `alice.github.io` and `bob.github.io`. A calculation considering only the ICANN section can produce a different site boundary than one considering the PRIVATE section. This is why you must select the PSL mode matching the policy being enforced.

**Experiment 4 — split bug:** Run `guessRegistrableDomain("shop.example.co.uk")` from section 3 and compare with the library output. Note why `co.uk` cannot be the registrable domain of that website.

**Experiment 5 — browser observation:** In a development environment where you control the test hosts, open DevTools → Application/Storage → Cookies and Network. Create one host-only cookie and one valid `Domain` cookie; visit two subdomains and observe which cookies are sent. Use HTTPS if testing `Secure` and never use real session cookies. When testing cross-origin same-site fetch, inspect `Origin`, `Sec-Fetch-Site` (if sent by the browser), CORS headers, and credentials mode.

**Lab limitations:** `schemefulSite` above is an illustrative formula for standard HTTP(S) URLs and does not replace the browser's site algorithm for opaque origins, IP literals, special documents, or multi-ancestor iframe contexts. A library returning `null` for a name does not prove that name can never function as a host. Actual cookie scope also depends on `Path`, `Secure`, `SameSite`, partitioning, `Domain`, and browser policies.

## 10. Common Misconceptions

**“Registrable domain is always the last two labels.”** False. `example.co.uk` and multi-label/PRIVATE PSL rules are counterexamples.

**“Two subdomains with the same registrable domain are same-origin.”** False. `https://app.example.com` and `https://api.example.com` have different hostnames and therefore different origins.

**“Different port means cross-site.”** False under standard HTTP(S) schemeful site calculation; port affects origin, not directly site.

**“Same eTLD+1 means belonging to the same trusted party.”** False. A subdomain may be managed by customers, contractors, hosting platforms, or an attacker who took it over.

**“A cookie with `SameSite=Strict` blocks all CSRF from other subdomains.”** False. Subdomains sharing the same schemeful site are typically still same-site; the server must protect state-changing requests.

**“`Domain=.example.com` and `Domain=example.com` create two different scope types.”** In modern browsers, a leading dot on `Domain` is ignored under current cookie handling; the key difference is **whether the Domain attribute is present or absent**, not the leading dot.

**“CORS is unnecessary because the API is same-site.”** False. Reading responses in JavaScript from another origin still must comply with CORS.

**“Simply accepting `event.origin` ending with `example.com` is safe enough.”** False. Suffix matching can mistakenly accept spoofed hosts or untrusted subdomains. Exact origin and message semantics must be validated.

**“The Public Suffix List never changes.”** False. The rule set can be updated, so you must use maintained data and account for version differences.

## 11. Checklist When Designing Multi-Subdomain Systems

Before applying cookie/CORS or authorization policies across hosts in an organization, determine:

1. **Which hostname is actually eTLD+1?** Query the full PSL, including PRIVATE where appropriate; avoid manual string splitting.
2. **Are components same-origin or merely same-site?** Identify scheme, host, and port before interpreting SOP or CORS.
3. **Who controls each subdomain?** Are there tenants, partners, user content, or DNS/CNAME entries vulnerable to takeover?
4. **Which hosts must receive cookies?** Prefer host-only and `__Host-` for sessions. Use `Domain` only when sharing is truly required and risks have been assessed.
5. **Does the app defend against CSRF independently of SameSite?** Evaluate requests from same-site yet untrusted subdomains as well.
6. **What do CORS and postMessage validate?** Compare scheme + host + port of allowed origins; validate source, payload, and server-side permissions.
7. **On which responses are CSP/security headers set?** `frame-ancestors` protects the framed page; `script-src`, `connect-src`, and Trusted Types protect each application's own XSS surface.
8. **Has it been verified in DevTools?** Inspect each request, cookie, `Origin`, `Sec-Fetch-Site`, CORS, and resource-blocking policies in target browsers.

### Self-Check Questions

**Question 1.** What is the registrable domain of `img.cdn.example.co.uk`?  
**Answer:** `example.co.uk`, because the public suffix is `co.uk`.

**Question 2.** Do `https://shop.example.com:443` and `https://shop.example.com:8443` share the same origin and the same site?  
**Answer:** Cross-origin due to port, yet same schemeful site `https://example.com`.

**Question 3.** Why can `alice.github.io` be site-isolated from `bob.github.io`?  
**Answer:** `github.io` can be evaluated as a public suffix in the PRIVATE section of the PSL, giving each customer-assigned name its own registrable domain.

**Question 4.** Can `https://app.example.com` freely read `https://api.example.com`'s `localStorage` because both pages are same-site?  
**Answer:** No. Web Storage is bounded by origin; the two hosts differ.

**Question 5.** A session cookie has `SameSite=Lax`, and both the banking API and an attacker-controlled page are under `example.com`. Should this be considered sufficient against CSRF?  
**Answer:** No. The request can be same-site; CSRF tokens, origin checks, and server-side authentication/authorization are required.

**Question 6.** Should `Domain=co.uk` be set to share cookies across multiple `*.co.uk` websites?  
**Answer:** No. `co.uk` is a public suffix, so browsers reject attempts to set cookies with that scope.

## 12. Key Model Summary

A **public suffix** is a domain boundary defined by the PSL; a **registrable domain (eTLD+1)** is the public suffix plus one label immediately to its left. For standard HTTP(S), a **schemeful site** primarily combines scheme with registrable domain, while an **origin** uses scheme, hostname, and port.

From this, we understand why **same-site does not mean same-origin**: `SameSite` cookies may treat two subdomains as belonging to the same site, yet SOP still separates their DOM and Web Storage; cross-origin Fetch still requires CORS; scripts, iframes, and APIs require separate permission controls. Whenever untrusted subdomains or shared hosting exist, sharing an eTLD+1 is **not** sufficient grounds to share cookies, grant CORS, or omit CSRF tokens.

### References

- [Public Suffix List](https://publicsuffix.org/) — public suffix rules and explanation of the ICANN/PRIVATE lists.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- [web.dev — SameSite and same-origin](https://web.dev/articles/same-site-same-origin).
