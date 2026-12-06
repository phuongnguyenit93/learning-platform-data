# HSTS and Upgrading Access to HTTPS

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **HTTP Strict Transport Security (HSTS)** is used for and why `HTTP → HTTPS` redirects do not address every connection-downgrade risk.
2. Read and configure the `Strict-Transport-Security` header accurately with its `max-age`, `includeSubDomains`, and `preload` directives.
3. Describe how a browser records a **Known HSTS Host**, rewrites `http://` URLs to `https://` **before sending a request**, and handles certificate errors.
4. Distinguish **HSTS learned via HTTPS** from **preload lists** built into certain browsers; explain the first-visit risk.
5. Analyze parent/child domain scopes, how HSTS handles ports, the difference between DNS hostnames and IP literals, and the impact on legacy subdomains.
6. Plan a gradual HSTS rollout, expand `includeSubDomains`, evaluate preloading, monitor, and maintain a non-disruptive removal strategy.
7. Combine HSTS with certificate verification, HTTPS redirects, `Secure` cookies, mixed content, CSP, reverse proxies/CDNs, caching, and Java applications.
8. Practice reading HTTP responses, checking configuration with `curl`, browser tools, and Java `HttpClient`, and building a security test matrix.

This lesson belongs to the **HTTP Security** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module scope covers the entire HTTP request–response journey via URLs, methods, status codes, headers, bodies, protocol versions, and connections; while practicing caching, redirects, content negotiation, and transport errors semantically. In this lesson, HSTS is treated as **a policy of supporting user agents**, complementing TLS and governing how clients choose schemes when accessing hosts.

> **Main Takeaway:** HTTPS protects a properly established connection. HSTS helps browsers **avoid accidentally initiating unencrypted HTTP connections** to hosts known to require HTTPS. HSTS does not issue certificates, does not encrypt DNS, does not replace TLS validation, and is not automatically supported by all HTTP clients.

---

## 1. Opening Scenario: User Types a Domain Without `https://`

Suppose a learner types:

```text
learning.example.test
```

The browser may need to decide which scheme to try first, depending on browser behavior and its **HTTPS-First/HTTPS-Only** settings.

An initially unprotected access sequence might look like:

```http
GET / HTTP/1.1
Host: learning.example.test
```

Then the server on the HTTP port returns:

```http
HTTP/1.1 301 Moved Permanently
Location: https://learning.example.test/
```

Functionally, the browser follows the redirect and loads the page over HTTPS. However, **the initial HTTP request and its redirect response traveled over a link not protected by TLS**.

If an attacker can interfere with that initial HTTP hop, the attacker can attempt to block/modify the redirect or alter content before the user agent reaches HTTPS. This risk class is commonly called **SSL stripping / HTTPS downgrade**.

### HSTS Changes When the Decision Is Made

When a browser **already knows** `learning.example.test` is an HSTS host, it can convert:

```text
http://learning.example.test/
```

into:

```text
https://learning.example.test/
```

**internally inside the browser before generating a cleartext HTTP request**.

The difference does not lie in status `301` vs. `308`; the difference is that **the upgrade decision happens before any HTTP communication occurs**.

## 2. What Is HSTS and Which Standard Defines It?

**HTTP Strict Transport Security (HSTS)** is defined in **RFC 6797**. The mechanism involves:

- The server sends the `Strict-Transport-Security` HTTP response header over a valid HTTPS connection.
- Supporting user agents, primarily **web browsers**, remember a policy requiring secure transport for that host.
- During the policy's validity period, HTTP URLs for the applicable host are upgraded to HTTPS before making the request.
- The user agent applies strict rules for TLS errors when connecting to a Known HSTS Host.

HSTS is a **user-agent-side policy**, not a new encryption mode.

### HSTS Does Not Turn Into a Separate Protocol

HTTP semantics remain unchanged:

- `GET` stays GET; `POST` stays POST.
- `200`, `301`, `308`, `404`, and `503` keep their HTTP meanings.
- `Content-Type`, `Accept`, `Cache-Control`, `Cookie`, and bodies are processed normally.
- TLS and certificate validation continue providing transport protection and endpoint identity verification.

HSTS only adds a constraint: **this host must be accessed over an appropriate secure scheme within the policy duration and scope.**

## 3. Comparing HTTPS, Redirects, and HSTS

| Mechanism | Role | When Effective? | Limitations |
| --- | --- | --- | --- |
| **HTTPS/TLS** | Encryption, integrity, and TLS peer authentication when configured properly | Once a TLS connection is established | Does not prevent a client from trying HTTP on the first visit |
| **HTTP → HTTPS redirect** | Server tells client to switch URL | After server receives request and responds | Initial HTTP request may be intercepted |
| **Browser-cached HSTS** | Browser upgrades HTTP URLs to HTTPS before sending | For Known HSTS Hosts | Requires browser to have learned policy or preload |
| **HSTS preload** | Pre-built HSTS host list shipped with supporting browsers | Before first visit, for listed hosts | Must be accepted/distributed; cannot be removed immediately |
| **HTTPS-Only/HTTPS-First browser mode** | Browser proactively prefers/requires HTTPS | Per browser product/settings | Not identical to site-declared HSTS |

### A Quick Sanity Check

If a browser receives a `301` from HTTP to HTTPS, **it already made a cleartext HTTP trip**. If the browser already knew HSTS and upgraded the URL **before sending**, that cleartext HTTP trip may not happen.

Both behaviors may end up on the same final HTTPS page, but **the protection level on the first step differs**.

## 4. The `Strict-Transport-Security` Response Header

An HTTPS server can return:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache

<!doctype html>
<html lang="vi">
  <title>Learning Page</title>
  <body>Hello</body>
</html>
```

The `Strict-Transport-Security` header is where the server advertises its HSTS policy.

### Illustrative Syntax

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A configuration adding `preload`:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

**Note:** `preload` is a directive used by browser/preload ecosystems, **not an RFC 6797 mechanism that automatically registers a host into a preload list**.

### Distinguishing Other Headers

| Header | Purpose |
| --- | --- |
| `Strict-Transport-Security` | HSTS: instructs browser to use HTTPS for the host |
| `Location` | Indicates redirect target for redirect responses |
| `Content-Security-Policy` | Content/browser security rules; does not replace HSTS |
| `Cache-Control` | Controls HTTP caching, not HSTS lifetime |
| `Set-Cookie: ...; Secure` | Restricts sending cookie over secure transport |
| `Referrer-Policy` | Controls referrer information sent |
| `Alt-Svc` | Advertises alternative services/protocols; does not replace HSTS |

## 5. Conditions for a Browser to Accept HSTS

A browser does not blindly trust `Strict-Transport-Security` on just any response.

### Valid Scenario

```text
Browser visits https://learning.example.test
    |
    v
TLS handshake + certificate validation pass
    |
    v
Receives HTTPS response with valid Strict-Transport-Security
    |
    v
Stores/updates HSTS policy for the corresponding host
```

### Untrusted Scenario

```http
HTTP/1.1 301 Moved Permanently
Strict-Transport-Security: max-age=31536000
Location: https://learning.example.test/
```

If this response is actually received **over cleartext HTTP**, an HSTS-compliant user agent **must not accept that header as a trusted HSTS policy**. An attacker on the HTTP path could add or strip any header.

### TLS Certificate Errors

If the HTTPS handshake does not validly authenticate the peer, the browser must not treat the insecure response as a trusted basis for recording policy.

**Upgrading to HTTPS and validating certificates are complementary steps, not interchangeable substitutes.**

## 6. `max-age`: Policy Retention Duration

The `max-age` value is a **non-negative** decimal integer representing **the number of seconds** the browser should maintain the HSTS policy from the time the policy is processed per applicable rules.

```http
Strict-Transport-Security: max-age=300
```

This means a retention duration of **300 seconds** (5 minutes), not 300 milliseconds.

| Value | Conceptual Meaning |
| --- | --- |
| `max-age=0` | Requests removal of dynamically stored policy for **the current host** |
| `max-age=300` | 5 minutes |
| `max-age=86400` | 1 day |
| `max-age=604800` | 7 days |
| `max-age=31536000` | Approximately 1 year (365 days) |
| `max-age=-1` | Invalid per non-negative integer rule |
| `max-age=1.5` | Invalid per integer syntax |
| `max-age=soon` | Invalid |
| Missing `max-age` | Not a valid HSTS policy |

### Why Check Arithmetic Handling?

A header with a huge numeric value can overflow naive custom parsers. Compliant browsers/HTTP clients must handle numbers defensively, not wrap overflow into negative values or "immediate expiration."

### Unexpired HSTS Does Not Mean Unexpired Certificate

- `max-age`: lifetime of **the browser's policy**.
- `notAfter`: expiration date of **the TLS certificate**.
- Session cookie `Max-Age`: lifetime of **the cookie**.
- `Cache-Control: max-age`: freshness lifetime of **a cached response**.

These four values **do not govern the same state**.

## 7. HSTS Policy Refreshes Upon Receiving Valid Responses

Suppose a browser receives:

```http
Strict-Transport-Security: max-age=86400
```

It remembers the host for about 24 hours per HSTS rules. If the next day, while the policy still applies or on a subsequent secure visit, the browser again receives a valid header:

```http
Strict-Transport-Security: max-age=86400
```

the lifetime can be **refreshed from the time the new response is processed**. The policy does not simply run for 24 hours from the very first visit and terminate regardless of subsequent responses.

### Operational Point

If an HTTPS site is visited frequently and always returns HSTS with a long `max-age`, many browsers will keep the policy active indefinitely.

When turning off HSTS, **merely removing the header** does not guarantee browsers that already cached it will immediately forget the policy. You must handle remaining lifetimes, `max-age=0` over valid HTTPS, and potential preload status.

## 8. `includeSubDomains`: Extending Scope to Subhosts

A site at:

```text
https://example.test
```

returns:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A browser that records this policy for `example.test` will also apply HSTS to matching subhosts, such as:

```text
app.example.test
api.example.test
legacy.example.test
files.media.example.test
```

### Does Not Require Every Subdomain to Emit the Header

A parent HSTS policy with `includeSubDomains` can protect subdomains **even if a subdomain does not send HSTS itself**.

### Does Not Extend to Unrelated Domains

The policy of `example.test` does not apply to:

```text
notexample.test
example.test.attacker.test
other.test
```

Matching must follow **DNS label boundaries**, not arbitrary substrings.

### Without `includeSubDomains`

```http
Strict-Transport-Security: max-age=31536000
```

The policy is declared for that host itself; it does not automatically apply to all subhosts unless another ancestor policy is already recorded.

## 9. A Child Host Cannot Set HSTS for Its Parent Host

Suppose:

```text
https://app.example.test
```

returns:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

It protects:

```text
app.example.test
media.app.example.test
```

but **does not** protect:

```text
example.test
api.example.test
```

### Why?

HSTS is recorded for **the host that supplied it** and can extend downward to subdomains. One subdomain cannot unilaterally elevate authority to impose policies on all siblings and parents.

### An Important Rollout Question

Which server is emitting HSTS: `example.test`, `www.example.test`, or `app.example.test`? Seeing the header on `www` **does not** prove the root domain and `api` are under the same policy.

## 10. Parent Policies and Child Policies Can Overlap

Suppose a browser has stored:

```text
example.test:
    max-age=31536000
    includeSubDomains=true

api.example.test:
    max-age=86400
```

If `api.example.test` returns:

```http
Strict-Transport-Security: max-age=0
```

this can delete **api.example.test's own** dynamically stored policy. However, **parent example.test still has includeSubDomains**, so `api.example.test` remains protected by HSTS.

### Why Can't a Child "Opt Out" of a Parent Policy?

If an ancestor site mandates HTTPS for all subdomains, letting one subhost turn off that policy would undermine domain-wide protection.

### When Rollback Is Needed

If you enable `includeSubDomains` on the root too early and discover `legacy.example.test` lacks TLS support, merely configuring:

```http
Strict-Transport-Security: max-age=0
```

on `legacy` **cannot override** the parent policy. You must resolve it at the parent, enable HTTPS capability, or follow a proper policy removal plan.

## 11. HSTS Applies per Hostname, Not per Path

These two URIs:

```text
https://app.example.test/login
https://app.example.test/public/images/logo.png
```

share the same hostname `app.example.test`.

If that host has HSTS, the policy applies not just to `/login`, but to all corresponding HTTP URLs on this host.

### HSTS Has No `Path=` Concept

You cannot use a header like:

```http
Strict-Transport-Security: max-age=31536000; Path=/login
```

to restrict standard HSTS to `/login` alone. `Path` is a cookie concept, not an HSTS directive under RFC 6797.

### Design Consequence

Before enabling HSTS, verify that **the entire host** serves properly over HTTPS, not just a login endpoint.

## 12. HSTS and Ports: An Easily Misunderstood Rule

HSTS identifies hosts by **DNS name**, not per path or per port. When a browser intends to access HTTP on a Known HSTS Host, it upgrades the scheme to HTTPS and handles the port according to HSTS rules.

Illustrative examples:

| Initially Requested URL | URL After HSTS Upgrade |
| --- | --- |
| `http://app.example.test/` | `https://app.example.test/` |
| `http://app.example.test:80/a` | `https://app.example.test:443/a` |
| `http://app.example.test:8080/a` | `https://app.example.test:8080/a` |
| `http://app.example.test:8443/a` | `https://app.example.test:8443/a` |

### Why Are Custom Ports Risky?

If `app.example.test:8080` only supports cleartext HTTP, HSTS may cause the browser to attempt **HTTPS on port 8080**, failing because the service does not speak TLS.

HSTS does not automatically rewrite every custom port to 443.

### Note

The table reflects the standard rules for HSTS-capable user agents; browsers may have additional HTTPS-first/proxy/security policies. When testing, verify **the actual port in the Network panel or server logs**.

## 13. HSTS and IP Literals

Under RFC 6797's HSTS model, Known HSTS Hosts are identified by domain hostname; user agents **do not record HSTS policies for IP literals** the way they do for DNS hostnames.

For example:

```text
https://192.0.2.10
```

is not equivalent to using:

```text
https://app.example.test
```

with HSTS.

### Do Not Assume a Valid IP Certificate Makes HSTS Work Like a Domain

TLS can authenticate an IP-literal endpoint using a certificate with a matching `iPAddress SAN`, but **HSTS host policies do not automatically gain the same applicability to IPs**.

### Better Practice in Production

Use stable hostnames, appropriate certificate SANs, explicit HTTPS URLs, and managed DNS; do not rely on HSTS to secure API clients calling raw IPs directly.

## 14. How Does a Browser Recognize a Known HSTS Host?

A simplified model:

```mermaid
flowchart TD
    A[User or page requests URL] --> B{Is scheme HTTP?}
    B -- No --> X[Proceed per scheme and other security policies]
    B -- Yes --> C{Does DNS name have active HSTS policy?}
    C -- No --> D[No HSTS-triggered upgrade]
    C -- Yes --> E[Rewrite scheme to HTTPS, adjust port]
    E --> F[Open TLS connection]
    F --> G{Certificate/TLS validation passes?}
    G -- No --> H[Stop, no HTTP fallback]
    G -- Yes --> I[Send TLS-protected HTTP request]
```

To determine whether a host has HSTS, the user agent may check:

1. Policy recorded directly for that hostname.
2. Policy from a matching parent/superdomain with `includeSubDomains`.
3. Built-in preload data if supported by the browser.
4. Active `max-age` lifetime.

### Do Not Use Arbitrary String Prefix/Suffix Checks

`foo.example.test` is a subdomain of `example.test`, whereas `badexample.test` is not. Matching algorithms must respect **DNS label boundaries** and appropriate canonicalization.

## 15. HSTS Only Works Once the Browser Knows the Policy

This is the **first-use problem**.

### Scenario A: Browser Does Not Know HSTS Yet

```text
User enters http://app.example.test
  -> HTTP request may be sent
  -> Server returns 301 to HTTPS
  -> HTTPS response returns HSTS
  -> Browser records it for subsequent visits
```

An on-path attacker **can target that initial HTTP hop**.

### Scenario B: Browser Already Recorded HSTS

```text
User enters http://app.example.test
  -> Browser upgrades internally to HTTPS
  -> No initial HTTP request needed
```

### Scenario C: Domain Is in the Preload List

A supporting browser shipping with the corresponding preload data treats the domain as HSTS **even before the user's very first visit**.

### Important

Not every browser starts with HTTP in every circumstance: many browsers implement their own HTTPS-First/HTTPS-Only features. However, **a browser's built-in auto-upgrade behavior should not be confused with an HSTS policy successfully delivered by the site**.

## 16. What Is HSTS Preload?

**HSTS preload** is a mechanism where some browsers/ecosystems distribute **a list of domains that must use HTTPS** as part of the user agent's software/data.

When a domain is accepted and included in the list a browser uses:

- The browser knows the host must use HTTPS even on a device that has never visited the site.
- Can reduce downgrade risk on the first visit.
- Subdomain coverage depends on the specific preload policy.

### `preload` in the Header Does Not Complete Registration

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

This configuration is commonly seen on sites aiming to qualify for preload, but merely adding the `preload` token **does not immediately place the domain in browser preload lists**.

The process also requires:

- Meeting the criteria of the applicable preload program.
- The domain owner actively submitting/getting accepted.
- Distribution of the list via user agent updates.

### Criteria Can Change

Preload programs commonly require proper HTTPS on root/subdomains, valid HTTP redirects, sufficiently long `max-age`, and `includeSubDomains`. **Do not treat a single number as an immutable requirement across all browsers and eras**; check the program documentation during real deployments.

## 17. Think Carefully Before Preloading an Entire Domain

Preloading offers first-visit protection, at the trade-off of **a long-term operational commitment**.

Suppose an organization owns:

```text
example.test
app.example.test
api.example.test
legacy.example.test
printer.example.test
internal.example.test
```

If the root is preloaded with subdomain scope, every matching subhost must have an HTTPS plan when accessed by browsers.

### Easily Overlooked Hosts

- Legacy HTTP-only pages.
- Services on port 8080 lacking TLS support.
- Dev/staging subdomains.
- Embedded devices lacking valid TLS/certificates.
- Hosts serving assets from vendors/CDNs without custom-domain certificates.
- Internal-network services accessed by browsers without full DNS/TLS.
- Subdomains managed by other teams outside the inventory process.

### Consequence

A valid browser-level security policy can render **an internal service inaccessible** if infrastructure is unready. Therefore, preload decisions must involve **DNS and subdomain owners**, not just one web frontend maintainer.

## 18. Removing HSTS: `max-age=0` and Rollback Limits

For a **dynamic policy** stored for the host itself:

```http
Strict-Transport-Security: max-age=0
```

sent **over validly authenticated HTTPS** instructs the browser to clear the dynamic HSTS policy for that host.

### Important Limitations

1. The browser must **receive a valid HTTPS response** containing that header.
2. If the certificate is already broken and the browser cannot establish HTTPS, delivering `max-age=0` becomes difficult.
3. If a parent still has `includeSubDomains`, child hosts remain protected by the parent policy.
4. If the domain remains on a **preload list**, sending `max-age=0` may not remove the built-in preload policy.
5. You cannot force offline browsers to purge state instantaneously.

### Therefore, Design Rollback from Day One

Keep HTTPS working while reducing `max-age`; you may have to wait for old policies to expire across user agents. For preload, follow the list removal process and wait for browser updates—which is not instantaneous.

**Do not enable multi-year `max-age` and `includeSubDomains` on the root without a coordinated operational plan.**

## 19. HSTS and Certificate Errors: "No Click-Through Bypass"

A core safety goal of HSTS is preventing user agents from proceeding over an untrusted path when a host mandates HTTPS.

If connecting to a Known HSTS Host hits a TLS/certificate validation error, an HSTS-compliant user agent must **not allow users to casually click through the error in a way that breaks the security guarantee**.

### Examples Triggering Failure

- Expired certificate.
- URL hostname does not match SAN.
- Untrusted CA.
- Invalid certificate chain.
- Misconfigured TLS endpoint.

### Do Not "Fix" with HTTP Fallback

```text
HSTS requires HTTPS
  -> TLS certificate failed
  -> fallback http://
```

is exactly what HSTS is designed to prevent.

### Implementation Note

Error UI wording, enterprise policies, and HSTS management vary across browsers and versions. Do not write tests dependent on exact error screen prose; verify **no cleartext request is sent and no unsafe bypass occurs** per policy.

## 20. HTTP → HTTPS Redirects Should Still Be Configured

A good HSTS deployment usually maintains an HTTP listener serving **a secure redirect** for clients that don't yet have HSTS or don't support HSTS:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/articles/42
Content-Length: 0
```

Once at HTTPS:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=86400
Content-Type: text/html; charset=utf-8

...
```

### Why Are Both Needed?

- Redirects handle HTTP URLs visited by clients unaware of HSTS.
- HSTS eliminates sending HTTP on **subsequent visits** or even the first visit if preloaded.
- Certificate validation ensures the HTTPS endpoint actually matches the host.
- Browser security policies and application authorization continue protecting other layers.

### Do Not Put HSTS Only on HTTP 301

A `Strict-Transport-Security` header on a cleartext response **is not a valid way to learn HSTS**. Ensure the header appears on **HTTPS responses**.

## 21. Choosing `301`, `302`, `307`, or `308` Cannot Be Arbitrary

Redirect status codes carry different method/body semantics:

| Status | General Meaning | Request Body Behavior |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent redirect | User agents may rewrite POST to GET per compatibility rules |
| `302 Found` | Temporary redirect | May rewrite POST to GET per historical implementations |
| `303 See Other` | Point to another resource | Typically uses GET/HEAD for the target |
| `307 Temporary Redirect` | Temporary redirect preserving method | Must not change method when following |
| `308 Permanent Redirect` | Permanent redirect preserving method | Must not change method when following |

### For a Typical GET

`301` or `308` to HTTPS can both be reasonable depending on canonicalization/caching strategy.

### For a POST with a Sensitive Body

Do not rely on redirects to protect a body initially sent over HTTP. Instead:

- Ensure the client starts with `https://`.
- Disallow sending tokens/credentials over HTTP.
- Control HTTP clients when following redirects.
- Do not automatically resend non-replayable bodies or non-idempotent operations.

**HSTS applies to scheme upgrading at the user agent; redirects are HTTP responses sent by the server.** The two mechanisms do not share identical semantics.

## 22. Do Not Send Credentials Before a Redirect Happens

An improper HTTP request:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"username":"demo","password":"sensitive-example"}
```

Even if the server immediately returns `308` to HTTPS, **the body has already traveled over an unencrypted HTTP channel**.

### Safe Design

- Form actions and API URLs must use HTTPS directly at the source.
- Fetch/AJAX endpoints use HTTPS.
- Mobile/Java backend clients validate the URI scheme before sending tokens/bodies.
- Session cookies carry `Secure` appropriately.
- Do not have HTTP listeners process sensitive requests instead of strictly redirecting/rejecting.
- HSTS adds protection for policy-aware browsers.

### Do Not Assume Every Client Behaves Like an HSTS Browser

A Java client lacking automatic HSTS support can still send `http://` if code allows it. A server-side redirect cannot retroactively encrypt a request already sent in cleartext.

## 23. HSTS Does Not Automatically Enable `Secure` on Cookies

A server may send:

```http
Set-Cookie: session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Three attributes:

- `Secure`: restricts cookie to secure transport.
- `HttpOnly`: restricts JavaScript from accessing the cookie via APIs like `document.cookie`.
- `SameSite`: governs cookie sending across same-site/cross-site contexts.

HSTS operates on **the URL scheme when accessing a host**. It does not replace these cookie attributes.

### Why Is `Secure` Still Needed?

- Cookie policies have their own semantics.
- HSTS may not yet be recorded on a new browser.
- Some clients do not support HSTS.
- Site configuration may change, or subdomains may have different policies.
- Defense in depth reduces the risk of leaking sessions over unintended transports.

### HSTS Does Not Fix XSS or CSRF

An HTTPS page with HSTS can still have XSS, CSRF, or authorization bugs. `HttpOnly` also does not stop all XSS impacts; CSRF defense requires its own strategy.

## 24. HSTS, Mixed Content, and CSP

A secure page:

```text
https://app.example.test/dashboard
```

might contain an HTTP resource:

```html
<script src="http://cdn.example.test/widget.js"></script>
```

This is a **mixed content** issue: a resource requested over an insecure scheme from a secure context.

### HSTS Helps in Some Cases

If `cdn.example.test` is also under an active HSTS policy, the user agent may automatically upgrade that resource's HTTP URL before sending the request.

### However, HSTS Is Not Enough for Every Source

If the script comes from a **third-party domain** without HSTS or the browser cannot safely upgrade it, mixed content remains an issue. Modern browsers also apply mixed-content blocking/upgrading policies depending on content type.

### CSP `upgrade-insecure-requests`

A response can use:

```http
Content-Security-Policy: upgrade-insecure-requests
```

This is a **document/browser policy** to upgrade certain insecure URLs within the page context, distinct from HSTS:

| Mechanism | Primary Scope |
| --- | --- |
| HSTS | Binds HTTPS requirement to a DNS host/subdomain for a duration |
| CSP `upgrade-insecure-requests` | Adjusts resource/navigation URLs within a document context per CSP |
| Mixed content policy | Browser blocks/upgrades specific insecure subresources |
| HTTP redirect | Server specifies redirect target after receiving a request |

Do not use CSP as a substitute for HSTS or skip fixing hardcoded `http://` URLs in your application.

## 25. HSTS and DNS/SNI/IP Metadata

HSTS does not encrypt DNS queries or network metadata. It only directs the user agent to use HTTPS for the applicable host.

When a request travels over HTTPS, typically:

- HTTP method, path, query, headers, and body are protected on the TLS hop.
- Destination IP/port and traffic size/timing remain observable.
- DNS may be unencrypted if using traditional DNS.
- The hostname in SNI may be exposed unless using an appropriate mechanism like ECH.
- Valid TLS endpoints still read plaintext after decryption.

### Distinguishing Two Questions

**HSTS:** "Should a cleartext HTTP request be sent to this host?"

**DNS privacy/ECH:** "What metadata do I expose when resolving routes or opening connections?"

HSTS **does not answer** the second question on its own.

## 26. HSTS Does Not Prove a Website Is Trustworthy or a User Is Authorized

A phishing site can have:

```text
https://login-brand-fake.example.test
```

with a valid TLS certificate for **that exact fake domain** and HSTS enabled. This does not prove it is the real brand's website.

### HSTS Does Not Replace

- Application authentication and authorization.
- Resource access checks per tenant/user.
- Input validation and SQL injection prevention.
- Output encoding/CSP against XSS.
- CSRF defenses.
- Rate limiting.
- Secret management and log redaction.
- Encryption at rest.
- Idempotency for write operations after timeouts.

**HTTPS + HSTS are two transport/connection-routing protection layers**, not a certification of overall application security.

## 27. TLS Termination at a CDN or Reverse Proxy

A realistic architecture:

```mermaid
flowchart LR
    B[Browser] -- "HTTPS / HSTS applies to public name" --> C[CDN or Edge]
    C -- "Separate TLS or internal HTTP" --> G[Gateway]
    G -- "TLS/mTLS or internal hop" --> A[Application]
```

### HSTS as Seen by the Browser

The browser receives the response over **the public-edge HTTPS connection**. The `Strict-Transport-Security` header may be generated by the application and forwarded by the proxy, or added by the edge itself.

What matters is that **the final response reaches the browser over a valid secure connection with the right header for the public host**.

### HSTS Does Not Encrypt the Next Hop

If the edge calls the origin over cleartext HTTP:

```text
Browser --HTTPS--> CDN --HTTP--> Origin
```

HSTS does not turn the CDN → origin hop into HTTPS. Securing that hop requires configuring TLS/mTLS and origin verification separately per your threat model.

### Common Deployment Mistakes

- Edge adds HSTS on normal routes, but omits it on error responses.
- Origin only emits HSTS when receiving HTTPS directly; behind a proxy sending HTTP, it accidentally omits the header.
- Proxy alters `Host` or URL scheme improperly.
- Edge returns a certificate not covering the custom domain.
- Some CDN POPs run stale config.
- HTTP → HTTPS redirects loop because the app misreads proxy headers.

## 28. `X-Forwarded-Proto` and Recognizing the Scheme Behind a Proxy

An application behind a reverse proxy may receive internal HTTP while the user connected via HTTPS to the edge.

The proxy may add:

```http
Forwarded: proto=https;host=app.example.test
X-Forwarded-Proto: https
```

These headers help the server infer the scheme **at the public boundary**, but must only be trusted when arriving from **a trusted proxy with a strip/overwrite policy**.

### Redirect Loop Scenario

```text
Browser: HTTPS -> Edge
Edge: HTTP -> Application
Application sees HTTP -> redirects to HTTPS
Browser: HTTPS -> Edge -> HTTP -> Application
Application redirects again ...
```

### Remediation

1. Assign **one owner** for HTTP → HTTPS redirects at the public edge.
2. If the app must know the external scheme, trust forwarded headers only from configured proxies.
3. Strip/overwrite forwarded headers sent directly by external Internet clients.
4. Never treat a client-supplied `X-Forwarded-Proto: https` as proof that the connection was TLS-authenticated.
5. Test redirects, HSTS, and absolute URL generation along the actual request path.

## 29. Which Responses Should Include the HSTS Header?

A browser learns HSTS from any valid HTTPS response; it does not have to be `200 OK` exclusively.

Examples of HTTPS responses that can emit HSTS:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=86400
```

```http
HTTP/1.1 404 Not Found
Strict-Transport-Security: max-age=86400
```

```http
HTTP/1.1 503 Service Unavailable
Strict-Transport-Security: max-age=86400
```

### Benefits of Consistent Configuration

- Any page/endpoint a user visits over HTTPS can record/refresh the policy.
- Error responses do not accidentally omit the policy during HSTS learning.
- Security headers are easier to audit centrally.

### Not Every Response Needs a Body

For instance, `204 No Content` or `HEAD` can carry headers without a response body. HSTS is a **response header**, independent of a specific JSON/HTML body.

### Scope

Each host emitting the header must have its own appropriate policy; you cannot use HSTS from one host to directly configure sibling domains.

## 30. Multiple HSTS Headers or Malformed Headers

Responses can be misconfigured with duplicates:

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This creates **ambiguity dependent on user-agent handling rules**; never intentionally emit conflicting policies.

### Invalid Examples

```http
Strict-Transport-Security: includeSubDomains
```

missing `max-age`.

```http
Strict-Transport-Security: max-age=-1
```

invalid negative value.

```http
Strict-Transport-Security: max-age=tomorrow
```

not a number of seconds.

### Operational Principles

- Emit **one** consistent policy on public HTTPS responses.
- Designate a single layer responsible for setting/overwriting the policy.
- Check whether proxies/CDNs duplicate or improperly merge headers.
- Do not expect browsers to guess your intent when headers are invalid.
- Verify responses across multiple routes, statuses, and POPs.

## 31. HSTS Differs from Cached HTTP `301` Redirects

A permanent redirect can be cached per HTTP caching rules:

```http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.test/
Cache-Control: max-age=86400
```

HSTS also has a `max-age` lifetime, but **does not use HTTP cache freshness mechanisms**.

| Property | Cached 301 | HSTS |
| --- | --- | --- |
| Stored data | Redirect response / `Location` target | Requirement to use HTTPS for host |
| Scope | URI/cache key per HTTP rules | Host and subdomains per policy |
| Lifetime | `Cache-Control`/HTTP cache semantics | `Strict-Transport-Security: max-age` |
| Bound to a path | Possible | No |
| Prevents HTTP request before hitting server | Can help for a cached URI, but provides no host-wide HSTS guarantee | Upgrades per Known HSTS Host |
| Blocks certificate error bypass | Not a goal of 301 caching | Part of HSTS protection |

### Clearing Browser Cache Does Not Necessarily Clear HSTS State

Browsers may store HSTS as separate security state. How to clear/inspect it varies by browser/version; do not rely on "clear cache" to guarantee every HSTS policy has vanished.

## 32. HSTS, Browser Profiles, and Privacy

HSTS state belongs to the **user agent/profile**, and storage/syncing/clearing may vary across browsers, private modes, and configurations.

### Things to Know When Testing

- Testing with a fresh profile vs. a previously used profile can yield different results.
- A browser with a built-in preload list may upgrade URLs even in a fresh profile.
- A browser in HTTPS-Only mode may upgrade requests even **without HSTS**.
- Developer tools may show an "internal" redirect caused by HSTS or a browser feature, rather than a server redirect response.
- Clearing cookies does not necessarily reset all browser-stored security policies.

### Distinguishing "Browser Auto-Upgraded" from "Server Returned 301"

Check the Network panel, initial URL, actual requests hitting the HTTP endpoint, and server access logs. Do not conclude HSTS worked solely because the final address bar shows `https://`.

## 33. HSTS with Java `HttpClient` and Non-Browser Clients

A standard **Java `HttpClient`** does not automatically maintain browser-like HSTS storage policies. An HTTPS response returning:

```http
Strict-Transport-Security: max-age=31536000
```

does not cause an arbitrary Java client to automatically upgrade all `http://` URIs next time.

### Principles for API Clients

- Configure endpoint URLs starting with `https://`.
- Reject `http://` URLs when sending tokens, credentials, or sensitive data.
- Do not rely on server redirects to "fix" initial requests.
- Do not disable certificate/hostname verification.
- Control redirects to different hostnames/schemes.
- If HSTS semantics are desired in a custom client, you must properly implement policy storage, matching, and expiry—though an **HTTPS-only endpoint policy** is usually simpler for API clients.

### Do Not Confuse Two Functions

**Java's default TLS validation** authenticates the server once HTTPS is used. It **is not equivalent to automatically storing HSTS** from `Strict-Transport-Security`.

## 34. Java: Blocking HTTP URIs Before Sending Requests

The following Java 11+ example demonstrates an API client allowing HTTPS only.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public class HttpsOnlyApiClient {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "api.learning.example.test"
    );

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public HttpResponse<String> getLesson(URI uri)
            throws IOException, InterruptedException {
        validateTarget(uri);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        // If the API returns a redirect, the caller must evaluate Location separately.
        // Do not automatically forward tokens/body to another host.
        return response;
    }

    static void validateTarget(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "Only HTTPS URLs are allowed");
        }
        if (uri.getHost() == null ||
                !ALLOWED_HOSTS.contains(
                    uri.getHost().toLowerCase(java.util.Locale.ROOT))) {
            throw new IllegalArgumentException(
                "Destination host is not allowed");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Credentials must not be embedded in URL");
        }
    }

    public static void main(String[] args) throws Exception {
        HttpsOnlyApiClient client = new HttpsOnlyApiClient();

        // The following URI uses an illustrative hostname only,
        // and must not be assumed to be a live endpoint.
        URI uri = URI.create(
            "https://api.learning.example.test/lessons/42");

        HttpResponse<String> response = client.getLesson(uri);
        System.out.println("Status: " + response.statusCode());
    }
}
```

### Reading the Code Accurately

1. `validateTarget` blocks `http://` **before opening a connection**, serving a goal similar to avoiding cleartext transmission, **not an HSTS cache implementation**.
2. The host allowlist is an **application policy**, not a substitute for certificate validation.
3. `HttpClient` does not enable `trustAll` or disable hostname verification.
4. `Redirect.NEVER` prevents code from silently transitioning to out-of-scope hosts/schemes.
5. In production, if credentials are used, auth lifecycles, log redaction, and timeout/retry budgets are still required.
6. Example URIs use `.test` and are not meant to hit a live server.

### Do Not Turn Redirects into POST Retries

For a payment `POST`, `307`/`308` responses preserve method/body when followed; the client must still verify replayability, idempotency, and target identity. HSTS provides no business deduplication.

## 35. Reverse Proxy Configuration Example: HTTP Redirect and HTTPS HSTS

Illustrative **NGINX sample** (not a tested configuration for a real production system):

```nginx
# HTTP listener only redirects to HTTPS.
server {
    listen 80;
    server_name app.example.test;

    # Fixed canonical host to avoid relying on untrusted Host headers.
    return 308 https://app.example.test$request_uri;
}

# HTTPS listener: certificates and private keys must be properly managed.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /secure/certs/app-fullchain.pem;
    ssl_certificate_key /secure/keys/app-privkey.pem;

    # Start testing with a short duration.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

### Explanation

- The `308` redirect only helps when clients still send HTTP.
- HSTS is added on **HTTPS responses**, not just on port 80 listener responses.
- `always` in the example applies the header more broadly across status codes, per current NGINX configuration logic.
- `max-age=300` fits an initial testing phase.
- `proxy_pass http://127.0.0.1:8080` is a loopback example only; for real network hops, evaluate TLS/mTLS for upstreams per your threat model.
- `server_name`/canonical redirects must be designed to exclude unwanted hosts.
- Configuration must be checked alongside other `location` and `add_header` blocks, as inheritance rules can cause headers to disappear on specific routes.

### Do Not Copy Straight to Production

Verify certificate chains, DNS, ports, redirects, security headers, proxy trust, deployment topology, and syntax for your specific NGINX version.

## 36. Staged HSTS Rollout Procedure

A cautious approach:

### Stage 0 — HTTPS Readiness

- All target hosts support HTTPS with valid certificates.
- HTTP → HTTPS redirects work.
- No remaining forms/APIs send credentials over HTTP.
- Major mixed content is fixed.
- Certificate renewal/monitoring is ready.
- CDN and origin trust boundaries are evaluated.

### Stage 1 — Short `max-age` on a Single Host

```http
Strict-Transport-Security: max-age=300
```

Test across multiple browsers/OSes/networks/proxies, including error responses.

### Stage 2 — Increase Duration

Example internal progression:

```text
5 minutes -> 1 day -> 1 week -> a long-term duration
```

This is an **illustrative roadmap**, not a hard RFC requirement. Choose based on operational confidence, risk level, and security needs.

### Stage 3 — Evaluate `includeSubDomains`

Enable only after inventorying **every relevant subdomain** and confirming they all have proper HTTPS paths in all scenarios.

### Stage 4 — Consider Preload

Evaluate:

- First-visit protection benefits.
- All subdomains and their owners.
- Certificate rotation capability.
- Incident recovery readiness.
- Preload submission and removal processes.
- Slow browser update risks.

**Do not enable preload out of habit just because you saw it in an online config snippet.**

## 37. Misconfigured Rollout Scenario: An Old Subdomain Gets Locked Out

Suppose:

```text
example.test             HTTPS OK
app.example.test         HTTPS OK
api.example.test         HTTPS OK
legacy.example.test      HTTP only
```

An engineer enables at the root:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Browsers receiving this policy will attempt HTTPS for `legacy.example.test`. Because the legacy host lacks TLS/valid certificates, users can no longer access it as before.

### Cannot Be Fully Fixed on Legacy Alone

Setting `max-age=0` on legacy does not override an active parent policy. Moreover, if legacy is HTTP-only, browsers cannot trust a cleartext HSTS response from it anyway.

### Proper Options

- Best: provision valid HTTPS for the legacy host.
- If unready: **do not enable `includeSubDomains` at the root**.
- For an already-recorded policy: reduce/remove the parent policy over valid HTTPS and account for remaining lifetimes/preloaded devices.
- Plan communications and support for browsers holding long-lived cached policies.

## 38. Symptoms of HSTS Configuration Issues

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Browser goes straight to HTTPS though server port 80 sees no request | HSTS, preload, or HTTPS-only browser mode | Inspect browser security state and server logs |
| Browser reports certificate error with no bypass option | Known HSTS Host | Fix chain/SAN/expiry/trust |
| `curl` hits HTTP while browser hits HTTPS | curl does not enforce browser HSTS cache by default | Check `curl --hsts`/browser state |
| Header appears only on `200` | Reverse proxy missing `always` or overriding | Check `404`/`503` |
| Root HTTPS works, subdomain breaks | `includeSubDomains` too broad or missing cert SAN | Check each subdomain |
| Removed header, yet browser still forces HTTPS | Stored policy hasn't expired or preloaded | Check `max-age` and preload |
| Fresh browser also auto-upgrades domain | Possibly preloaded or HTTPS-first mode | Distinguish upgrade source |
| Java client still calls HTTP | Java doesn't apply browser HSTS automatically | Enforce HTTPS in code/config |
| HTTPS redirect loop through proxy | App detects wrong external scheme | Check trusted forwarded headers |
| One CDN region lacks HSTS header | Out-of-sync config, cache/edge behavior | Test per POP/region |
| Upgrading `:8080` to HTTPS fails | Custom port lacks TLS support | Check HSTS port rules |
| HSTS on HTTP response has no effect | Cleartext header ignored | Emit from HTTPS responses |

Do not jump to conclusions solely because the address bar displays `https://`. Distinguish **HSTS, preload, browser features, redirects, and canonicalization**.

## 39. Practicing `curl`: Checking Headers and Redirects

Commands use `app.example.test` as a **placeholder**. Replace with an authorized test endpoint with a valid certificate.

### 39.1. Inspecting HTTPS Headers

```bash
curl -I \
  https://app.example.test/
```

Observe:

```http
Strict-Transport-Security: max-age=300
```

`-I` sends HEAD; some backends treat HEAD differently from GET. To view full GET response headers, use:

```bash
curl -i \
  https://app.example.test/
```

### 39.2. Inspecting HTTP Redirects Without Sending Credentials

```bash
curl -I \
  http://app.example.test/
```

Expected:

```http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.test/
```

or another configured redirect status.

**Do not send bearer tokens, cookies, or sensitive bodies via this HTTP command.**

### 39.3. Checking HTTPS and Same-Scheme Redirects

```bash
curl -v \
  --location \
  --proto '=https' \
  --proto-redir '=https' \
  --max-redirs 3 \
  https://app.example.test/
```

This restricts allowed protocols to HTTPS; it does not enforce a full host allowlist across redirects.

### 39.4. Testing curl's HSTS Mode When Supported

Some versions/builds of curl support:

```bash
curl -v \
  --hsts /path/to/test-hsts-cache.txt \
  https://app.example.test/
```

After encountering a valid HTTPS response with HSTS, you can reuse the same HSTS cache file on subsequent calls to observe how curl applies the host policy, **if your version/build supports this feature**.

### Limitations of Testing with curl

- Do not assume `curl` persists HSTS across runs like a browser.
- Support for `--hsts` and state storage varies by version.
- Never use `--insecure` to simulate "successful HSTS" against a fake certificate.
- Seeing the header does not prove every browser has recorded the policy.
- Test with real hostnames/ports and test data, never inferring live behavior from placeholders.

## 40. Testing in the Browser: Distinguishing Internal Upgrades from Real Redirects

A testing workflow:

1. Use a test HTTPS endpoint with a short HSTS `max-age` and valid certificate.
2. Open the HTTPS page so the browser has a chance to record the policy.
3. Use DevTools Network panel to verify the HTTPS response actually contains the header.
4. Then navigate to `http://app.example.test/path`.
5. Observe whether the browser sends an HTTP request to port 80 or upgrades before hitting the network.
6. Cross-check against the HTTP listener's server access logs.
7. Use a fresh profile or another controlled hostname as a baseline control.
8. Check whether the browser has its own **HTTPS-Only/HTTPS-First** or preload policy.

### Do Not Depend on One Specific UI

Menu names for viewing HSTS state and how DevTools labels an "internal redirect" vary by browser/version. Do not treat one screenshot as sole proof.

### Important When Assessing SSL-Stripping Risk

If you only test **after the browser already learned HSTS**, you are not testing the first-use problem. To evaluate first visits, check **preload status and fresh-profile/unprimed browser behavior** in a legitimate test environment.

## 41. HSTS Preload and Domain Governance

An organization may split DNS ownership across multiple teams:

```text
example.test
├── www.example.test       (Web team)
├── api.example.test       (API team)
├── internal.example.test  (Infra team)
├── old.example.test       (Legacy team)
└── vendor.example.test    (External vendor)
```

If the root is preloaded across all subdomains, the decision impacts **every team**.

### A Governance Checklist

- Who has authority to change HSTS at the root?
- Who owns each subdomain?
- Are any hosts serving HTTP for legacy compatibility?
- Are there devices/agents incapable of updating certificates?
- Are subdomains CNAMEd to vendor CDNs needing separate certificates?
- Are private network names sharing the public domain?
- Are backups, certificate rotation, and expiry alerts in place?
- Is there a domain lifecycle policy to avoid abandoned/reused hostnames?
- Is there a rollback and communication plan if preloading causes disruption?

**Enabling domain-wide preload is an operational domain governance decision**, not just adding one header line.

## 42. Do Not Confuse HSTS with Other HTTP Statuses, Headers, and Features

| Situation | How Does HSTS Relate? |
| --- | --- |
| `404 Not Found` over HTTPS | Can still send HSTS to maintain policy |
| `401 Unauthorized` | Application auth, not an HSTS error |
| `403 Forbidden` | Authorization, not a TLS error |
| `429 Too Many Requests` | Rate limiting, not solved by HSTS |
| `503 Service Unavailable` | Server overload/maintenance; can still emit HSTS |
| `Retry-After` | Retry timing, not HSTS duration |
| `ETag` / `If-None-Match` | Cache validation, not HTTPS policy |
| `Vary` | Affects cache key, not HSTS host policy |
| `Set-Cookie` | Session/auth data, has its own `Secure` policy |
| `Location` | Redirect destination when status supports it |
| `Content-Type` / `Accept` | Media type/negotiation, transport-independent |
| `Alt-Svc` | Alternative service/protocol; does not force HTTPS on its own |
| HTTP/2 or HTTP/3 | Different framing/transport; still requires proper security policies |

### An Example

```http
HTTP/1.1 503 Service Unavailable
Strict-Transport-Security: max-age=86400
Retry-After: 30
Content-Type: application/problem+json

{"title":"Service Unavailable","status":503}
```

- `503`: service temporarily unavailable.
- `Retry-After: 30`: how long to wait before considering a new attempt.
- `Strict-Transport-Security`: browser remembers to use HTTPS for the host.

These three pieces of information **neither conflict with nor replace one another**.

## 43. HSTS and Timeouts/Retries: A Secure Connection Does Not Make Operations Idempotent

A client may send:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-op-101

{"amount":100000,"currency":"VND"}
```

over HTTPS, in a browser aware of HSTS.

Then the client encounters a **read timeout**.

### What HSTS Helped With

- Prevented the browser from sending this request over cleartext HTTP if the initial URL was HTTP within scope.
- Enforced HTTPS and blocked bypassing certificate errors per policy.

### What HSTS Does Not Guarantee

- That the payment was not processed.
- Whether the body was fully received.
- That the payment was created only once.
- That retrying `POST` is safe.
- That the next response will succeed.

### Proper Handling

If the outcome is unknown, you need a server-side idempotency key/operation reference contract, status lookup, and bounded safe retries. **HSTS does not replace business deduplication design.**

## 44. 40-Case Test Matrix

| Case | Scenario | Result to Verify |
| --- | --- | --- |
| T1 | HTTPS response has `max-age=300` | Browser can record 300-second HSTS |
| T2 | HTTP response has HSTS header | Must not learn HSTS from cleartext |
| T3 | HTTPS response with certificate error | Must not record policy from unauthenticated connection |
| T4 | Host unknown to HSTS, non-HTTPS-first browser | Initial HTTP request may occur |
| T5 | Known HSTS host | Upgrades before HTTP network request |
| T6 | Host in browser preload list | HSTS applies even on first visit |
| T7 | Only `preload` token in header | Do not assume already preloaded |
| T8 | `max-age=0` over valid HTTPS | Clears host's dynamic policy per rules |
| T9 | `max-age=0` over cleartext HTTP | Not trusted to remove HSTS |
| T10 | Parent has `includeSubDomains`, child sends `max-age=0` | Child remains under parent HSTS |
| T11 | `www.example.test` sets HSTS | Root/sibling do not inherit that policy |
| T12 | `example.test` has `includeSubDomains` | Matching subhosts are upgraded |
| T13 | Host `badexample.test` | Not falsely matched due to containing `example.test` |
| T14 | HSTS on `/login` | Policy applies host-wide, not per path |
| T15 | URL `http://host:80` | Changes to HTTPS on port 443 |
| T16 | URL `http://host:8080` | Scheme changes; port 8080 preserved |
| T17 | URL uses IP literal | HSTS host policy not applied like DNS name |
| T18 | Expired certificate on HSTS host | No HTTP fallback |
| T19 | Certificate SAN wrong hostname | Connection blocked |
| T20 | Root preloaded while legacy subdomain is HTTP-only | Risk identified prior to rollout |
| T21 | Removed `includeSubDomains` on parent with old long max-age | Browsers holding old policy keep it until update/expiry |
| T22 | Deleted header completely | Do not assume browsers forget immediately |
| T23 | Preloaded domain sends `max-age=0` | Do not assume preload list is cleared |
| T24 | `301`/`308` from HTTP | Do not treat HSTS header from HTTP as trusted |
| T25 | HTTP POST with credentials before redirect | Detect secret already sent in cleartext |
| T26 | Cookie missing `Secure` | Do not treat HSTS as cookie policy replacement |
| T27 | HTTPS page has insecure script | Mixed content/CSP handled separately |
| T28 | Java HttpClient receives HSTS | Do not assume Java caches policy like browsers |
| T29 | curl without HSTS cache enabled | Do not treat it as a browser |
| T30 | Edge adds HSTS only on `200` | Test `404`/`503` also emit policy as expected |
| T31 | CDN POP A/B have different HSTS config | Detect inconsistent rollout |
| T32 | Proxy sends wrong forwarded headers | Prevent redirect loops/scheme spoofing |
| T33 | HTTP/2 or HTTP/3 | HSTS relies on HTTP/TLS semantics, not specific framing |
| T34 | Server emits conflicting duplicate HSTS headers | Fix to one consistent policy |
| T35 | HSTS `max-age=-1` | Do not treat as valid duration |
| T36 | `Retry-After: 30` alongside HSTS | Both headers processed independently |
| T37 | Browser learned HSTS, normal cache cleared | Do not assume HSTS state was deleted |
| T38 | Browser enables HTTPS-Only mode | Distinguish browser-mode upgrade from HSTS |
| T39 | HTTPS `404` route has HSTS | Can learn/refresh policy on valid responses |
| T40 | API client follows HTTPS → HTTP redirect | Never send credentials/sensitive bodies over HTTP |

### Descriptive Assertions

```text
doesNotLearnHstsFromHttpResponse()
upgradesKnownHstsHostBeforeNetwork()
doesNotDowngradeAfterCertificateFailure()
matchesSubdomainByDnsLabelBoundary()
doesNotAllowChildToDisableParentHsts()
preservesNon80ExplicitPortDuringUpgrade()
doesNotTreatIpLiteralAsHstsDnsHost()
rejectsSensitiveHttpUrlInJavaClient()
doesNotAssumePreloadOnHeaderTokenAlone()
doesNotLeakTokensBeforeHttpRedirect()
```

These are **behavioral pseudocode descriptions**, not built-in Java/browser test function names.

## 45. HSTS Deployment and Review Checklist

### Before Enabling

- [ ] HTTPS scheme is stably supported on target hosts.
- [ ] Certificate chain, SAN, and hostname validation pass.
- [ ] Automated certificate renewal/rotation plan exists.
- [ ] HTTP redirects do not accept/process sensitive credentials in cleartext.
- [ ] All main app/form/API URLs use HTTPS directly.
- [ ] Mixed content has been audited.
- [ ] Sensitive cookies have `Secure`, and `HttpOnly`/`SameSite` as needed.
- [ ] CDN/gateway/public edge TLS termination points are clear.
- [ ] HSTS header is trusted only when received over valid HTTPS.

### While Increasing Duration

- [ ] Initial `max-age` is short enough for cautious rollback.
- [ ] Header appears on appropriate HTTPS statuses/routes.
- [ ] No conflicting duplicate HSTS headers exist.
- [ ] Browser tests distinguish HSTS from HTTPS-first and 301.
- [ ] Java/mobile clients enforce their own HTTPS-only rules.
- [ ] Parent/child domains, paths, and explicit ports are tested.
- [ ] Logs and metrics track TLS failures, redirects, and HSTS header coverage.

### Before `includeSubDomains`/Preload

- [ ] Full inventory of all subdomains by DNS/owner completed.
- [ ] All browser-accessible subdomains support proper HTTPS.
- [ ] Legacy/intranet/device/vendor subdomains evaluated.
- [ ] Certificates/SANs checked across multiple regions/CDN POPs.
- [ ] Root domain governance and removal plan established.
- [ ] Understood that preload is not activated immediately by the header token alone.
- [ ] Accepted that preload removal is not instantaneous.

### After Deployment

- [ ] Certificate expiry and HSTS policy monitoring stay active.
- [ ] Certificate validation is never bypassed on error.
- [ ] Rollback uses valid HTTPS and properly handles parent/preload policies.
- [ ] Spoofed forwarded headers are never trusted.
- [ ] Re-test whenever adding subdomains, changing CDNs, or changing ports.
- [ ] Maintain user support guidance for HSTS certificate errors.

## 46. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Having HTTPS automatically means having HSTS." | HTTPS and HSTS are two distinct mechanisms |
| "Having a 301 HTTP → HTTPS makes the first visit totally safe." | The initial HTTP hop can still be intercepted |
| "HSTS is just another form of 301." | HSTS upgrades scheme internally before hitting the network |
| "HSTS makes TLS certificates valid automatically." | Certificate validation remains mandatory |
| "Just return HSTS on HTTP port 80." | User agents do not learn HSTS from cleartext HTTP |
| "`max-age` is measured in milliseconds." | The unit is seconds |
| "HSTS max-age is HTTP cache max-age." | Two separate pieces of state |
| "HSTS only applies to `/login`." | HSTS is host-scoped, not path-scoped |
| "`includeSubDomains` only covers direct children." | Applies to matching descendant levels per DNS |
| "Policy on `www` automatically covers the root." | Subdomains cannot set policies on parents |
| "Child max-age=0 disables parent includeSubDomains." | Parent policy still applies |
| "HSTS always rewrites every port to 443." | Ports other than 80 are preserved per rules |
| "IP-literal URLs get HSTS like hostnames." | HSTS does not use IP literals as Known HSTS Hosts per RFC |
| "Having the `preload` token means browsers preloaded it." | Requires program acceptance and browser distribution |
| "Deleting the HSTS header makes all clients forget immediately." | Dynamic policies may not have expired yet |
| "`max-age=0` removes preload from all browsers right away." | Preload is separately distributed data |
| "HSTS allows clicking through certificate errors." | Known HSTS Hosts enforce strict TLS error handling |
| "Java HttpClient remembers HSTS from responses by default." | No default browser-style HSTS cache |
| "Cookie Secure isn't needed if HSTS is present." | Cookie policies are independent |
| "HSTS fixes mixed content across all third-party domains." | Depends on each host and browser policies |
| "HSTS encrypts DNS or hides IPs." | No |
| "HSTS protects every CDN → origin hop." | Only a user-agent policy for the public host |
| "HSTS stops phishing domains with valid certificates." | Does not evaluate brand legitimacy |
| "HSTS solves CSRF, XSS, and authorization." | No |
| "HSTS prevents duplicate POST creation after timeouts." | No |
| "Browser switching to HTTPS proves HSTS ran." | Could be redirect, HTTPS-only mode, or preload |
| "Sending HSTS on a 503 response is wrong." | Can be emitted on valid HTTPS error responses |
| "Turning on includeSubDomains/preload needs no inventory." | Can cause outages on legacy hosts |
| "HSTS rollback is completely instantaneous." | Browser state and preload data can persist long-term |

## 47. Self-Check Questions and Exercises

**Question 1.** What risk does HSTS solve that plain HTTPS redirects fail to fully address?

**Question 2.** An HTTP response on port 80 contains `Strict-Transport-Security: max-age=86400`. Should the browser learn HSTS from it?

**Question 3.** What duration and unit does `max-age=31536000` represent?

**Question 4.** A browser received HSTS over valid HTTPS. When the user later types `http://app.example.test`, what action occurs before sending an HTTP network request?

**Question 5.** Why might a browser that has never visited a site still send an initial HTTP request?

**Question 6.** How can preload help first visits, and why is merely adding `preload` to the header insufficient?

**Question 7.** Does `includeSubDomains` on `example.test` apply to `a.b.example.test`?

**Question 8.** Does an HSTS header on `www.example.test` automatically apply to `api.example.test`?

**Question 9.** If a parent has `includeSubDomains` and a child returns `max-age=0`, is HTTPS still required for the child?

**Question 10.** Can HSTS be configured exclusively for `/login`?

**Question 11.** How does URL `http://app.example.test:8080` change when HSTS is active?

**Question 12.** Does HSTS treat IP literals as known hosts like DNS hostnames?

**Question 13.** If an HSTS host's certificate expires, should you fall back to HTTP or disable verification to access it?

**Question 14.** Why must `max-age=0` be sent over valid HTTPS?

**Question 15.** Why doesn't removing the HSTS header make every browser forget the policy immediately?

**Question 16.** How does the difference among `301`, `307`, and `308` affect POSTs on redirect?

**Question 17.** Why should you not send a password to `http://.../login` expecting the server to redirect?

**Question 18.** Does HSTS automatically enable `Secure` on session cookies?

**Question 19.** Can HSTS fix mixed content for every hostname on the Internet?

**Question 20.** Does Java `HttpClient` normally store HSTS like a browser?

**Question 21.** A CDN returns HTTPS/HSTS to the browser but calls the origin over HTTP. Which hop lacks TLS protection?

**Question 22.** Is `X-Forwarded-Proto: https` authenticated proof that the external client connected over TLS?

**Question 23.** If a browser upgrades HTTP to HTTPS automatically, name three distinct causes that could explain it.

**Question 24.** Does HSTS make retrying a `POST` after a read timeout safe?

**Question 25.** A company has an HTTP-only `legacy.example.test`; what should it do before enabling `includeSubDomains` on the root?

**Question 26.** Name at least six things to check when rolling out HSTS with preload.

### Suggested Answers

1. HSTS prevents policy-aware browsers from initiating a cleartext HTTP request; an initial HTTP redirect can be tampered with.
2. No; HSTS policies must be learned over validly authenticated HTTPS connections.
3. **Seconds**, roughly one year (365 days).
4. The browser internally switches the scheme to HTTPS (and adjusts port) before issuing the request.
5. Because the site hasn't been recorded by the browser yet and may not be preloaded; behavior also depends on browser HTTPS-first settings.
6. Preload can enforce the policy from the first visit; it requires meeting eligibility, submission, and browser distribution.
7. Yes, for matching descendant hosts while the policy is active.
8. No. `www` does not apply upward to root or laterally to sibling `api`.
9. Yes, if the parent still has an active policy; the child cannot override the parent.
10. No, HSTS is a host-wide policy, with no `Path` directive.
11. `https://app.example.test:8080`; custom ports are preserved.
12. Not under RFC 6797's Known HSTS Host model.
13. No; fix the certificate/chain/SAN/trust and preserve TLS protection.
14. Because cleartext headers can be forged on the HTTP path and are untrustworthy.
15. Browsers store the policy until expiry or a valid removal directive; preload is a separate mechanism.
16. `307`/`308` preserve method/body; `301` may rewrite POST→GET under compatibility rules, depending on the client.
17. The body/credentials may have already traveled in cleartext before the redirect.
18. No; cookies must be explicitly configured with `Secure` per policy.
19. No; HSTS applies only to hosts with active policies, while mixed content has its own rules.
20. Not by default; Java requires an explicit HTTPS-only endpoint policy to reject HTTP URLs.
21. CDN → origin is the cleartext HTTP hop in the example.
22. No; headers can be forged by clients, requiring a trusted proxy strip/overwrite policy.
23. Recorded HSTS, preload list, or browser HTTPS-only/first mode (or a server redirect if HTTP was actually sent).
24. No; business idempotency and state reconciliation are required.
25. Provision valid HTTPS for legacy or hold off on `includeSubDomains`; inventory all hosts.
26. For example: all subdomains HTTPS-ready, certificate rotation, proper redirects, header consistency, preload eligibility, rollback ownership, CDN POPs, and browser behavior.

## Key Takeaways

- **HSTS instructs browsers to use HTTPS for a known host**, rather than relying solely on redirects after sending a cleartext HTTP request.
- Browsers only learn HSTS from **HTTPS responses over validly authenticated TLS connections**. `Strict-Transport-Security` on an HTTP response is untrusted.
- `max-age` is in **seconds**; `includeSubDomains` extends scope downward to subhosts; `preload` is only part of the preload process, not self-registration.
- **HSTS is host-scoped, not path-scoped.** HTTP port 80 changes to HTTPS port 443 on upgrade; other custom ports are preserved per rules.
- HSTS recorded on a parent domain with `includeSubDomains` continues protecting child hosts even if a child sends `max-age=0`.
- **First-use risk** exists before a browser learns HSTS; preloading mitigates it but demands long-term operational commitment and cannot be undone instantaneously.
- If a Known HSTS Host has an invalid certificate, **do not fall back to HTTP or bypass verification**.
- **HSTS does not replace `Secure` cookies, authorization, CSP, XSS/CSRF defenses, TLS on CDN→origin hops, DNS encryption, or `POST` idempotency.**
- Java/mobile/API clients should not rely on browser-style HSTS; **configure HTTPS endpoints and fail closed on sensitive HTTP URLs**.
- Roll out step-by-step: valid HTTPS → short `max-age` → increase duration → inventory subdomains → evaluate `includeSubDomains`/preload → monitor and prepare rollback.

When designing an HTTP API or website handling sensitive data, ask: **Can a browser send a cleartext request before redirecting? Are the host and all subdomains HTTPS-ready? Is HSTS emitted on the right public HTTPS responses? How long does the policy remain active and how do we roll back?** Answering these ensures HSTS genuinely reduces downgrade risk rather than causing a self-inflicted outage.
