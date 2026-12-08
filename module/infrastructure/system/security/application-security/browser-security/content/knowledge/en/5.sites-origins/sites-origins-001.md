# What Is a Site?

> **Chapter:** Sites and Origins  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

When people say “two pages on the same website,” they might mean the user interface, domain name, server, or the same company. However, in **browser security**, a **site** is a technical concept: browsers use it to determine *same-site* and *cross-site* relationships, especially when deciding whether to send `SameSite` cookies.

**A site is not synonymous with an origin.** Understanding this distinction is essential for analyzing boundaries between the browser, cookies, and web applications; accurately interpreting the behavior of the Same-Origin Policy (SOP), CORS, and isolation mechanisms; and evaluating defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and practical verification.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Determine the *site* of an HTTP(S) URL based on its **scheme** and **registrable domain**.
2. Distinguish between **public suffix**, **registrable domain**, **host**, **origin**, and **site**.
3. Accurately determine whether two URLs are *same-site/cross-site* and *same-origin/cross-origin* in common scenarios.
4. Explain why two subdomains can be **same-site yet cross-origin**.
5. Describe the impact of sites on `SameSite` cookies and CSRF, while identifying what SOP, CORS, and the server still remain responsible for.
6. Verify origin/site classifications and requests using DevTools on a test system.

## 2. Definition of a Site in Modern Browsers

For HTTP(S) URLs with standard domain names, a **schemeful site** can be conceptualized as:

```text
site = scheme + registrable domain
```

Where:

- **Scheme** is the protocol, typically `http` or `https`.
- **Registrable domain** is the domain directly registerable beneath a public suffix, commonly called *eTLD+1*.
- **Subdomains**, paths, query strings, fragments, and **ports** do not change the site as long as the scheme and registrable domain remain the same.

Example:

```text
URL:                 https://shop.example.com:8443/cart?item=1
scheme:              https
host:                shop.example.com
public suffix:       com
registrable domain:  example.com
site:                https://example.com
origin:              https://shop.example.com:8443
```

In the **schemeful same-site** model, `http://example.com` and `https://example.com` are **cross-site**, even though the registrable domain is identical. This matters when testing cookies during HTTP-to-HTTPS transitions. Modern browsers use this scheme-aware boundary for SameSite rules; you should not rely on older documentation that only compares domain names.

**Note on exceptions:** For URLs using IP addresses or hostnames without a registrable domain under the Public Suffix List, site determination uses the host itself according to the corresponding rules. Opaque origins, `data:`/sandboxed documents, and certain frame contexts have additional specific rules. The formula above is a practical model for standard domain-based HTTP(S) websites, not a complete algorithm for every URL that can appear on the web platform.

## 3. What Are a Public Suffix and a Registrable Domain?

You cannot safely determine a site by arbitrarily taking **the last two labels of a hostname**.

Consider two examples:

| Hostname | Public suffix | Registrable domain | Site over HTTPS |
| --- | --- | --- | --- |
| `api.example.com` | `com` | `example.com` | `https://example.com` |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` | `https://example.co.uk` |

In the second example, taking only `co.uk` would be wrong: `co.uk` is a public suffix; different owners can register `example.co.uk` and `another.co.uk`. Treating both as the same site would mistakenly erase a security boundary.

The **Public Suffix List (PSL)** is a rule source that helps browsers and libraries recognize what constitutes a public suffix, including certain suffixes for platforms that host multiple websites under subdomains. For instance, `github.io` is listed as a public suffix in relevant contexts; `alice.github.io` and `bob.github.io` are therefore not automatically considered the same site simply because both end with `github.io`.

```text
news.example.co.uk
│    │       └─ public suffix: co.uk
│    └───────── registrable domain: example.co.uk
└────────────── subdomain: news
```

Do not implement registrable domain calculation yourself using `host.split('.').slice(-2)`: this fails for many country-code suffixes, private suffixes, and special rules. If a server system genuinely needs to parse public suffixes, use a library with up-to-date PSL data and clearly define when *site* under the browser model is needed.

## 4. How Is a Site Different from an Origin?

An **Origin** uses the tuple `scheme + host + port`. Two URLs are **same-origin** only when all three components match, taking standard protocol default ports into account. Meanwhile, a **site** uses the scheme and registrable domain (for standard domains), without the port.

Taking `https://app.example.com` as the baseline:

| Compared URL | Same-origin? | Same-site? | Reason |
| --- | --- | --- | --- |
| `https://app.example.com/profile` | Yes | Yes | Only the path differs |
| `https://app.example.com:443/api` | Yes | Yes | `443` is the default HTTPS port |
| `https://app.example.com:8443` | No | Yes | Different port |
| `https://api.example.com` | No | Yes | Different subdomain; same scheme and registrable domain |
| `http://app.example.com` | No | No | Different scheme |
| `https://app.example.net` | No | No | Different registrable domain |
| `https://other.example.com` | No | Yes | Different subdomain; same site |

From this, there is an important relationship to remember:

> **Same-origin ⇒ same-site** for standard HTTP(S) URLs, but **same-site ⇏ same-origin**.

A simple diagram:

```mermaid
flowchart TD
    S["Site: https://example.com"]
    A["Origin A: https://app.example.com"]
    B["Origin B: https://api.example.com"]
    C["Origin C: https://shop.example.com:8443"]
    T["Different site: https://another.example.net"]
    S --> A
    S --> B
    S --> C
    T -. "cross-site" .- S
```

A, B, and C all belong to the same site; they are still three distinct origins. SOP enforces protection by origin, so a script on A does not automatically get to read the DOM or responses belonging to B just because they are same-site.

## 5. Comparing Commonly Confused Cases

| First URL | Second URL | Site relationship | Origin relationship |
| --- | --- | --- | --- |
| `https://a.example.com` | `https://b.example.com` | Same-site | Cross-origin |
| `https://example.com` | `https://example.com:9443` | Same-site | Cross-origin |
| `http://example.com` | `https://example.com` | Cross-site | Cross-origin |
| `https://a.example.co.uk` | `https://b.example.co.uk` | Same-site | Cross-origin |
| `https://example.co.uk` | `https://another.co.uk` | Cross-site | Cross-origin |
| `https://alice.github.io` | `https://bob.github.io` | Cross-site per PSL | Cross-origin |
| `http://localhost:3000` | `http://localhost:5173` | Same-site | Cross-origin |
| `http://localhost:3000` | `http://127.0.0.1:3000` | Different site | Cross-origin |

**Regarding `localhost` and IP addresses:** These are test environments with special host-handling rules, so you should verify behavior on the actual browser and target URL. Do not take conclusions from `localhost` and generalize them unconditionally to public domains.

## 6. What Do Browsers Use the Site Concept For?

Web mechanisms use different boundaries; `origin` cannot be substituted with `site` or vice versa.

| Mechanism | Relevant boundary | Primary purpose |
| --- | --- | --- |
| **Same-Origin Policy (SOP)** | Primarily origin | Restricts scripts from reading DOM and data from other origins |
| **CORS** | Origin | Lets servers specify which origins are allowed to read cross-origin responses via browser APIs |
| **Cookie `SameSite`** | Same-site/cross-site relationship of a request | Governs when cookies are sent based on site context |
| **Cookie `Domain` / host-only** | Host and cookie domain scope | Determines which hosts receive cookies, independent of origins having different ports |
| **Fetch Metadata: `Sec-Fetch-Site`** | `same-origin`, `same-site`, `cross-site`, `none` | Gives servers an additional signal about the context that initiated the request |
| **CSP `frame-ancestors`** | List of allowed ancestor sources for embedding | Restricts which pages can frame a document to prevent clickjacking |

CSP, Trusted Types, and security headers are important for application security, but they **do not turn the site concept into an authorization boundary**. A script exploiting XSS within a valid origin can still perform actions permitted to that account and application; the server must enforce authentication, authorization, and business-state checks.

## 7. Why Does SameSite Have “Site” in Its Name?

Suppose a user is logged in to `https://bank.example.com`, and the server issues a session cookie:

```http
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

When the browser is about to send a request, it evaluates multiple conditions such as host/domain scope, path, secure scheme, expiration, and the **same-site/cross-site context** of the request. `SameSite` helps restrict cookies from being automatically sent on many requests originating from another site, thereby reducing a class of **Cross-Site Request Forgery (CSRF)** risks.

| Attribute | Primary behavior | Important limitation |
| --- | --- | --- |
| `SameSite=Strict` | Does not send the cookie on cross-site requests | Can affect navigations arriving at the application from external websites |
| `SameSite=Lax` | Sent on same-site requests and certain cross-site top-level navigations using safe methods | Does not block every cross-site scenario; does not replace CSRF defenses |
| `SameSite=None; Secure` | Allows the cookie in cross-site contexts subject to attribute rules | Browser third-party cookie blocking/partitioning policies may still restrict sending |

**Distinguishing explicit “Lax” from browser defaults:** Some browsers have flexible default behavior for cookies without an explicit `SameSite` attribute, especially shortly after the cookie is set. Do not treat the behavior of an attribute-less cookie as proof that an explicit `SameSite=Lax` permits all similar requests.

### Crucial Scenario: A Malicious Subdomain

Suppose:

- Primary application: `https://account.example.com`.
- Subdomain `https://blog.example.com` suffers a takeover or has a vulnerability allowing an attacker to host content.
- The browser treats these two URLs as **same-site**, even though they are **cross-origin**.

A request initiated from the compromised subdomain to the primary application can carry a **same-site** context. `SameSite=Strict` or `Lax` cookies should not be viewed as complete protection against this threat. Whether cookies are attached to the request still depends on **cookie scope**, credentials mode, and request type; however, the **same-site classification** itself does not block it.

Therefore, sensitive operations still require **proper CSRF tokens**, `Origin`/`Referer` checks or equivalent controls, along with server-side authentication and authorization. If a policy only checks “came from the same site” and implicitly trusts all subdomains, a compromised subdomain can bypass that trust assumption.

## 8. Host-Only Cookies vs. Domain-Scoped Cookies

**SameSite** partially answers “does the request have a same-site or cross-site context?”, whereas **`Domain`** answers “does the cookie belong to the destination host?”. These two conditions are **independent** and must both be satisfied along with other cookie conditions.

```http
# Host-only cookie: sent only to the host that set the cookie
Set-Cookie: sid=...; Path=/; Secure; HttpOnly; SameSite=Lax

# Domain-scoped cookie: may be sent to matching subdomains
Set-Cookie: sid=...; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

For a cookie set by `account.example.com`:

- **Without `Domain`**: the cookie is *host-only* and is not automatically shared with `blog.example.com` just because the two hosts are same-site.
- **`Domain=example.com`**: the cookie has a broader scope and can be sent to matching subdomains; in authentication design, this increases the surface that must be protected and the risk from untrusted subdomains.
- **Ports do not create a cookie boundary**: a single host may serve multiple ports; `:3000` and `:4000` cannot be treated as two independent cookie jars simply because they are cross-origin.
- **`HttpOnly`** blocks JavaScript from accessing the cookie directly via `document.cookie`; it does not block requests from using the cookie under browser rules.

Critical session cookies should generally be scoped to the exact host that actually needs them. Where appropriate, the `__Host-` prefix can be used:

```http
Set-Cookie: __Host-session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

A cookie with the `__Host-` prefix must be set from a secure context, carry `Secure`, `Path=/`, and **have no `Domain`** in browsers supporting this prefix rule. It helps reduce cookie sharing/overwriting risks across subdomains, yet still **does not replace session validation, authorization, or CSRF protection**.

## 9. A Frontend and an API That Are Same-Site Yet Cross-Origin

Common architecture:

```text
Frontend:  https://app.example.com
API:       https://api.example.com
```

Both hosts are **same-site**, since both are `https://example.com`. However, they are **cross-origin**, because their hosts differ. When frontend JavaScript calls the API with `fetch`, **SOP/CORS still applies**.

```js
const response = await fetch("https://api.example.com/profile", {
  credentials: "include",
});

if (!response.ok) throw new Error("API request failed");
const profile = await response.json();
```

If the server intentionally allows the frontend to read credentialed responses, the CORS response may need:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

The browser allows JavaScript to read the response only when CORS conditions are met. For cross-origin requests with credentials, `Access-Control-Allow-Origin: *` cannot be used to grant permission to read credentialed responses. If the API accepts multiple origins on an allowlist, the server must match the origin strictly against a vetted policy; never arbitrarily reflect every `Origin` value.

**Three questions that must be verified independently:**

1. **Is the cookie sent?** Check `Domain`/host-only, `Path`, `Secure`, `SameSite`, `credentials` mode, and browser cookie policies.
2. **Can JavaScript read the response?** Check SOP and CORS response headers.
3. **Is the request authorized to access the data?** Check authentication and authorization on the **server**.

A response blocked from being read by JavaScript due to CORS **does not prove the request never reached the server**. Requests that do not require a preflight may have already been sent before the browser prevented JavaScript from reading the result. Nor does CORS block arbitrary clients such as `curl`. The same-site concept does not alter the server's responsibility to protect its API.

## 10. Site and the User's Browsing Context

In common scenarios, the browser determines whether a request is same-site based on **the site of the context that initiated the request** compared to the site of the target URL; for cookies, the concept of *site for cookies* also involves the top-level document and its ancestor frame chain.

Consider these scenarios:

| Initiating page/source | Destination | Notes |
| --- | --- | --- |
| `https://app.example.com` | `https://api.example.com` | Typically same-site, cross-origin |
| `https://evil.test` | `https://api.example.com` | Cross-site |
| `http://app.example.com` | `https://api.example.com` | Cross-site due to different scheme |
| Same-domain iframe embedded by another site | Request from the iframe to its own domain | Top-level/ancestor context must also be considered, not just the two URLs |

Accordingly, do not write your own function that merely compares the registrable domain of `document.location` and the API URL and claim it accurately computes all browser `SameSite` rules. The two-URL model is helpful for learning the concept; actual cookie decisions also depend on embedding structure, navigation type, cookie attributes, and browser version.

The **`Sec-Fetch-Site`** header can provide an additional signal on requests, for example:

```http
Sec-Fetch-Site: same-site
```

Common values include `same-origin`, `same-site`, `cross-site`, and `none` (certain user-initiated navigations). The server can use this signal as **defense-in-depth** for state-changing requests or sensitive resource loads. Do not infer that `Sec-Fetch-Site: same-site` means the request is trusted or the user is authenticated.

## 11. Is a Site a Trust Boundary?

A site is a **browser policy boundary**, not a group of servers or subdomains that an application can implicitly trust completely.

Within a single organization, multiple parties may manage different subdomains:

```text
https://accounts.example.com  → authentication system
https://help.example.com      → third-party support service
https://blog.example.com      → content team CMS
https://legacy.example.com    → legacy application
```

These hosts may be same-site, but that **does not mean they share the same level of trust**. A third-party-managed subdomain, an XSS-prone CMS, or a subdomain pointing to an expired service can introduce risks such as subdomain takeover and exploit assumptions around SameSite, cookie scope, or allowlists.

Secure design requires:

- Scoping authentication cookies to the host whenever possible; avoid using `Domain=example.com` merely because service teams want to “share login” without assessing the impact.
- Validating the exact `Origin` and enforcing per-endpoint authorization; do not trust all requests simply because they share the same eTLD+1.
- Using CSP, XSS mitigations, and Trusted Types (where supported) to reduce the risk of untrusted scripts executing on sensitive origins.
- Using `frame-ancestors` and appropriate framing policies against clickjacking; framing rules differ from same-site relationships.
- Maintaining proper CSRF tokens/defenses for applications using session cookies, even when `SameSite` is configured.

For untrusted content, moving it to a **separate registrable domain** can sometimes establish a clearer site boundary; however, that decision still needs to account for authentication, integration, CSP, CORS, and real user flows.

## 12. Hands-On Verification in the Browser

Perform these exercises in a local environment or test domains that you are authorized to manage. The goal is **observing evidence**, not relying on an intuition of “same website.”

### Exercise A — Determining Origin from a URL

Open DevTools → Console on a test page:

```js
const urls = [
  "https://app.example.com/profile",
  "https://app.example.com:8443/cart",
  "https://api.example.com/users",
  "http://app.example.com/",
];

console.table(urls.map((input) => ({
  url: input,
  origin: new URL(input).origin,
  host: new URL(input).host,
  hostname: new URL(input).hostname,
})));
```

**Observation:** `.origin` reflects the scheme, hostname, and port (default ports are normalized). There is no standard `.site` property on `URL`. Fill in an extra `site` column yourself using your knowledge of PSL and schemeful sites; **do not** simulate it by taking the last two hostname labels.

### Exercise B — Does Same-Site Bypass CORS?

1. Use two test hostnames `app.example.test` and `api.example.test` pointing to servers you control, both served over HTTPS.
2. From the page at `app.example.test`, call `fetch` to the API at `api.example.test`.
3. Initially return no CORS headers; inspect Console and Network.
4. Add CORS response headers allowing only `https://app.example.test`, and retry.

**Expected result:** The two hosts are same-site but cross-origin, so the browser still checks CORS before letting JavaScript read the response. If the endpoint returns unauthenticated content, try calling it with a standalone HTTP client to observe the limits of CORS. Deploy certificates, DNS/hosts entries, and test servers appropriate for your environment; do not use these domains to transmit real data.

### Exercise C — Comparing Site and Cookie Scope

Across controlled lab subdomains, create two different cookies: one **host-only** cookie and one with a shared `Domain`. Set `Secure; HttpOnly; SameSite=Lax`, then inspect **DevTools → Application/Storage → Cookies** and **Network → Request Headers/Cookies** when sending requests to the destination host.

**Expected result:** Being same-site does not guarantee every host receives every cookie. Whether the browser sends a cookie depends on the cookie's **host/domain** and remaining conditions. If the endpoint is cross-origin, `fetch` also requires an appropriate `credentials` mode.

### Exercise D — Cross-Site Requests and SameSite

From a different test site, navigate or submit a form to a lab endpoint that uses a `SameSite=Lax` cookie; compare a top-level GET navigation against a state-changing POST request. Inspect **the actual cookies attached in Network**, not just whether the request succeeded or failed.

**Expected result:** SameSite restricts cookies based on context; the presence of a CORS error is not sufficient to conclude the request was blocked. Sensitive endpoints must still validate CSRF tokens/origin rules and enforce authentication and authorization.

### Exercise E — Reading Fetch Metadata

On the lab server, log the `Sec-Fetch-Site` value of requests from the same origin, a different subdomain on the same site, and a completely different site. Compare them against the table in section 4, and also check direct navigation requests.

**Expected result:** The header value lets you observe the context classified by the browser; a `same-site` request may still need to be rejected if authorization or a CSRF token is missing.

## 13. Common Thinking Traps

| Misconception | Correct understanding |
| --- | --- |
| “Two pages sharing `example.com` means same-origin.” | Different subdomains or ports are **cross-origin**, even if they may be same-site. |
| “`http://example.com` and `https://example.com` are the same site.” | In the **schemeful same-site** model, they are different sites due to the scheme. |
| “Just take the last two labels to find the site.” | The **Public Suffix List** must be considered; `example.co.uk` is a single registrable domain. |
| “Having `SameSite=Strict` prevents all CSRF.” | SameSite does not replace CSRF tokens/origin checks; same-site subdomains can be a threat. |
| “If it's same-site, `fetch` doesn't need CORS.” | CORS checks **origin**, not site. |
| “If CORS blocks reading the response, the server is safe.” | The request may still reach the server; the server must perform its own authentication and authorization. |
| “`Domain=example.com` and omitting `Domain` are the same.” | One shares the cookie with matching domains/subdomains; a host-only cookie is tied to the issuing host. |

## 14. Self-Check Questions

1. Determine the site and origin of `https://pay.shop.example.co.uk:8443/order/17`. Why is it necessary to know that `co.uk` is a public suffix?
2. Compare `https://app.example.com` with `https://api.example.com`: are they same-site or same-origin? Do SOP/CORS still apply?
3. Why are `http://example.com` and `https://example.com` two different sites under schemeful rules?
4. If a session cookie exists only on `accounts.example.com`, why might `shop.example.com` not receive the cookie even though both pages are same-site?
5. How does a subdomain takeover affect the assumption that “same-site requests are trustworthy”?
6. What three different problems do `SameSite=Lax`, `HttpOnly`, and CORS solve?
7. Where do you need to look in DevTools to distinguish between **a request being sent**, **a cookie being attached**, and **JavaScript being allowed to read the response**?

## 15. Key Takeaways

In browser security, the **site** of an HTTP(S) website with a standard domain is determined by **scheme + registrable domain**; its **origin** is determined by **scheme + host + port**. Two subdomains of the same registrable domain can be **same-site yet cross-origin**. This distinction explains why `SameSite` cookies, SOP, and CORS govern **different boundaries**.

A site is a useful unit for browsers to enforce cookie policies, **not a guarantee that subdomains trust one another or that an API is already secure**. Protecting against XSS, CSRF, clickjacking, and application data exposure requires combining browser policies with secure client design and actual server-side permission checks.
