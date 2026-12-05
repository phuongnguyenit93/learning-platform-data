# Protection Limits on the First Visit

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying Spring Security's HTTP and browser defenses, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive WebFlux.  
> **Focus:** limits of **dynamic HSTS on initial contact**, causes of the *first-visit gap*, designing HTTPS-first from clients, redirects, preload, reverse proxies, and end-to-end testing from browsers to infrastructure. This lesson is self-contained and requires no prior reading.

## 1. Opening Scenario: One-Year HSTS Is On, Yet Users Still Send HTTP

A payment application runs at `https://pay.example.com`. The security team checks its HTTPS response:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
```

The system holds a valid certificate, APIs require login, and CSRF is enabled. The team concludes: "From now on, every user always hits HTTPS."

A new user receives a message with the link:

```text
http://pay.example.com/invoice/2026-001
```

This is the first time that user's browser has ever visited `pay.example.com`. If the profile **lacks HSTS for the host**, has no ancestor `includeSubDomains`, has no preload entry, and uses no other HTTPS-upgrading mode, the browser **can send an HTTP request onto the wire before receiving any redirect**.

Because plaintext HTTP provides no transport authentication or encryption, an attacker controlling an untrusted network can tamper with the initial request and response. Even if the real server returns 301/308 to HTTPS, the client **must receive the authentic redirect** before establishing TLS. Server-side HSTS cannot repair a forged HTTP response seen by a client prior to its first valid HTTPS exchange.

**This is the protection limit on the first visit — the first-visit gap.**

### 1.1. Core Question

> **Before a browser has trusted an HTTPS response carrying HSTS for a hostname, what ensures the very first HTTP URL upgrades to HTTPS without depending on an interceptable HTTP redirect?**

Answering this requires separating *browsers unaware of dynamic HSTS*, *distributed preload entries*, *HTTPS-first/HTTPS-only behavior*, *URLs that are already HTTPS*, and *trusted TLS infrastructure*. No single Spring Security bean handles all of them alone.

### 1.2. Learning Objectives

1. Describe **the HTTP request before redirect** and attacker-in-the-middle / SSL stripping threats.
2. Explain what is needed to learn dynamic HSTS: **valid HTTPS response**, matching hostname, positive `max-age`; and why STS over HTTP is ignored.
3. Distinguish the first-visit gap from active TLS failures, cookie/session bugs, CORS, CSRF, or authorization bugs.
4. State hostname scoping: a parent's `includeSubDomains` policy helps a child **only after the browser learned the parent**, or when a matching preload entry covers the parent.
5. Compare **HTTP 3xx redirects**, **dynamic HSTS**, **HSTS preload**, **HTTPS-first/HTTPS-only**, and **HTTP clients using HTTPS directly**.
6. Design links, login forms, OAuth/OIDC callbacks, API base URLs, and session cookies so no secrets cross HTTP on the first visit.
7. Configure safe redirects and HSTS in Spring Security Servlet and Reactive WebFlux while checking TLS termination and forwarding trust.
8. Design tests separating fresh/unprimed browsers from primed/preloaded browsers, observing whether HTTP requests actually hit the network.
9. Diagnose cases where a scanner reports "HSTS PASS" while the site still has a first-contact weakness.
10. Keep CSRF, CORS, CSP, HTTP firewall, sessions, and object authorization independent of HSTS.

## 2. Recap of HSTS: A Response Header Governing **Subsequent Requests**

HSTS (HTTP Strict Transport Security) is standardized by [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797). A hostname announces:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

over **an HTTPS response with valid TLS**. Supporting user agents record that the hostname must be accessed only over HTTPS for `max-age` seconds; optional `includeSubDomains` extends the policy to descendants by DNS labels.

HSTS shapes **how browsers construct future requests**, not HTTP requests sent before the browser learned the policy.

| Concept | Trigger Point | Outcome | Cannot Do |
| --- | --- | --- | --- |
| TLS HTTPS | HTTPS URL, TLS handshake, and cert | Confidentiality/integrity/endpoint authentication | Does not check user permissions on invoices |
| HTTP→HTTPS redirect | HTTP `3xx Location` response | Client may issue a new request to HTTPS | Does not protect the initial HTTP request/response already sent |
| Dynamic HSTS | Valid HTTPS STS response | Browser caches host and upgrades future HTTP URLs | Cannot protect browsers that have not received the policy yet |
| HSTS preload | Static entry shipped in browser build | Client can upgrade to HTTPS from the first visit | Does not provision certs or listeners for the domain |
| HTTPS-first/HTTPS-only | Client/browser policy | Prefers/forces HTTPS per implementation | Does not prove the host has HSTS or preload |
| Spring Security | HTTP request reaching filter chain | Headers, redirects, authn/authz, CSRF, sessions | Cannot block plaintext HTTP sent by clients before hitting the app |

### 2.1. Right Header Does Not Mean Browsers Received It

A scanner hits `https://pay.example.com` directly and sees STS. That proves only that an HTTPS response **included the header when probed**. It proves nothing about whether an unvisited browser chooses HTTPS, whether the domain is preloaded, whether API libraries keep HSTS stores, or whether HTTP listeners remain exposed.

The real question is: "Does the client **already know** the policy when preparing its very first request?"

## 3. Two Visitor Journeys: First Visit vs. Subsequent Visits

### 3.1. Browser Without Dynamic HSTS

```mermaid
sequenceDiagram
    participant U as User
    participant B as HSTS-naive browser
    participant N as Untrusted HTTP network
    participant E as HTTPS/TLS edge
    U->>B: Open http://pay.example.com/
    B->>N: GET http://pay.example.com/ (plaintext)
    Note over N: Initial request can be read or altered
    N-->>B: HTTP 308 Location https://pay.example.com/
    B->>E: TLS handshake, HTTPS GET
    E-->>B: HTTPS 200 + Strict-Transport-Security
    Note over B: Browser learns dynamic HSTS for host
```

**Diagram assumption:** the browser holds no HSTS for the host or any ancestor, and no preload/HTTPS-first applies. Only if the authentic HTTP redirect arrives and is followed does the browser reach the real HTTPS server to learn STS.

### 3.2. Browser That Remembers HSTS

```mermaid
sequenceDiagram
    participant U as User
    participant B as HSTS-primed browser
    participant E as HTTPS edge
    U->>B: Open http://pay.example.com/
    B->>B: HSTS matches and upgrades to HTTPS
    B->>E: TLS handshake, HTTPS GET
    E-->>B: HTTPS response + STS refreshes expiry
    Note over B,E: No initial HTTP request touches the network
```

Once the browser has learned HSTS and the policy stays active, it upgrades the scheme **before hitting the network**. Protection occurs **at the client**, before Spring Security, WAFs, or HTTP reverse proxies ever see a request.

### 3.3. Pre-Network Decision Flow

```mermaid
flowchart TD
    A["User opens http://host"] --> B{"Browser already has HTTPS policy?"}
    B -->|"Host/ancestor HSTS or preload"| C["Upgrade URL to https pre-network"]
    B -->|"HTTPS-first/HTTPS-only"| D["Apply browser's own HTTPS mode"]
    B -->|"Not yet"| E["May emit plaintext HTTP request"]
    E --> F{"Does authentic HTTP redirect reach client?"}
    F -->|"Yes"| G["Client issues new HTTPS request"]
    F -->|"Altered or blocked"| H["First-visit gap: tampering possible"]
    G --> I{"Valid HTTPS cert and STS in response?"}
    I -->|"Yes"| J["Browser learns dynamic HSTS"]
    I -->|"No"| K["Policy not learned from invalid response"]
    C --> L["TLS certificate must still be valid"]
    D --> L
```

This diagram does not guarantee browsers permit HTTP fallback if HTTPS-first fails; behavior varies by browser, version, and mode.

## 4. Threat Model: What Can Happen to the First HTTP Exchange?

### 4.1. Attacker-in-the-Middle (AitM) Context

A user clicks an HTTP link on public Wi-Fi or a compromised network. The attacker observes or modifies plaintext HTTP. The attacker **does not need** to forge a valid HTTPS certificate to tamper with a request sent without TLS.

Depending on network position, the attacker can:

- Read the hostname, path, query string, and HTTP headers.
- Modify HTML or JavaScript responses delivered over HTTP.
- Replace HTTP 301/308 with a fake HTML page.
- Rewrite `Location` to a lookalike phishing domain.
- Strip the redirect and keep the user on HTTP.
- Inject malicious content into a resource loaded over HTTP.
- Trick the user into submitting credentials into a spoofed login form.

This section explains **the consequences of plaintext transport**, not attack instructions. Test only in authorized labs/networks.

### 4.2. Attackers Cannot Silently Alter Valid TLS

If a browser connects directly to `https://pay.example.com` with a valid hostname and certificate, an on-path attacker **cannot arbitrarily alter responses without TLS detecting tampering**. HSTS does not need to pre-exist for a valid HTTPS connection to deliver TLS confidentiality, integrity, and endpoint authentication.

Attackers can still drop packets (DoS), and HTTPS does not cure server bugs like XSS, CSRF, IDOR, or session fixation.

### 4.3. Data Exposed Before Redirect

| Data | Where It Appears | Mitigation |
| --- | --- | --- |
| Hostname/path | Request line, `Host` | Emit HTTPS links at the source |
| Query with email/ID/token | HTTP URL | Keep secrets out of URLs; use HTTPS directly |
| Referrer | `Referer` per browser policy | HTTPS and appropriate `Referrer-Policy` |
| Non-`Secure` cookie | `Cookie` when domain/path match | `Secure` flag and minimal cookie scope |
| User-Agent/metadata | HTTP headers | Minimize sensitive metadata and use TLS |
| Password/form fields | HTTP POST if form/link wrong | Submit forms only over HTTPS |
| Bearer token | HTTP API call from misconfigured SDK | HTTPS base URL, forbid downgrades |
| JS/HTML bootstrap | Intercepted HTTP response | Never bootstrap apps from HTTP |
| Session ID in URL | Query/path | Never place session IDs in URLs |

`Secure` cookies prevent cookies from crossing HTTP, yet cannot make **HTML delivered over HTTP** trustworthy. Attackers can still alter the initial page to render a fake login form.

### 4.4. "HTTP Only Redirects" Is Necessary, Not Sufficient

```http
HTTP/1.1 308 Permanent Redirect
Location: https://pay.example.com/
```

Helps ordinary clients move to HTTPS if they receive the real response. Yet a server-side 3xx cannot authenticate the first HTTP hop. Treat redirects as a **compatibility/safety fallback** for old URLs, not a substitute for clients enforcing HTTPS before hitting the network.

## 5. HSTS Is Learned Only Over Valid HTTPS

`Strict-Transport-Security` is trusted by user agents only on HTTPS connections with valid TLS. If an origin sends STS over plaintext HTTP, browsers ignore it per RFC:

```http
HTTP/1.1 301 Moved Permanently
Location: https://pay.example.com/
Strict-Transport-Security: max-age=31536000
```

When delivered **over HTTP**, STS creates no HSTS store entry. The redirect may still be followed.

### 5.1. Why Must Browsers Ignore STS Over HTTP?

If STS over HTTP were trusted, an AitM could inject a long policy against an HTTP-only host to cause denial of service, or inject `max-age=0` to wipe real policies. "Accept STS only over valid HTTPS" secures **policy updates**, while leaving the initial **chicken-and-egg problem** on the very first visit.

### 5.2. Spoofed HTTP Headers Never Mutate the HSTS Store

```http
Strict-Transport-Security: max-age=0
```

over HTTP cannot erase cached policies. Nor can a long STS over HTTP make browsers enforce HTTPS.

### 5.3. Certificate Errors Block Policy Learning

An expired cert, wrong SAN/hostname, or untrusted chain **is never** accepted by browsers to update policies. Users must never be told to skip certificate checks to "learn HSTS." For Known HSTS Hosts, browsers disallow click-through bypasses on TLS errors.

## 6. The First-Visit Gap Is a **Client State** Problem, Not Just Server Config

Two users open the exact same HTTP URL:

| Client | State Before Navigation | Likely Behavior |
| --- | --- | --- |
| Alice | Received HTTPS STS last week | Upgrades to HTTPS pre-network |
| Bob | Fresh profile, no dynamic HSTS | Sends HTTP first, then receives 3xx |
| Carol | Learned parent `example.com; includeSubDomains` | Upgrades child to HTTPS |
| Dan | Browser build ships static preload | Upgrades to HTTPS via preload |
| Eve | HTTPS-only mode enabled | Forces HTTPS via separate browser policy |
| Java client | Maintains no HSTS store | Sends HTTP if base URL is wrong |
| Expired HSTS browser | Entry expired | May send HTTP next time |
| Private/incognito profile | Implementation-dependent state | Never infer from normal profile |

Tests on Alice's machine **do not describe** Bob's client. Repeatedly testing on one primed profile creates a false sense of security.

### 6.1. Why Might a Browser Lack State?

- First visit in a new profile or new device.
- Dynamic HSTS never learned or already expired.
- Hostname differs from the host whose HSTS was learned.
- Parent has HSTS, yet the browser never visited the parent.
- App moved to a new domain or subdomain.
- Browser/SDK differs in HSTS support or storage.
- Private browsing isolates or clears state per implementation.

Clearing cookies does not guarantee clearing HSTS. Logging in yesterday does not prove that same profile learned **the exact target hostname**.

## 7. First Visit to a Subdomain Has a Gap Even When Apex Enables includeSubDomains

`https://example.com` emits:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

The site hosts `www.example.com`, `login.example.com`, `api.example.com`, and `v2.api.example.com`.

If a browser **visits only `www.example.com` directly** without ever hitting HTTPS on the apex, it has not yet acquired the apex's dynamic policy.

### 7.1. Two Contrasting Timelines

**A — Fresh browser:**

1. Opens `http://api.example.com` directly.
2. Has never seen STS from `example.com` or `api.example.com`.
3. No preload or HTTPS-first active.
4. Sends initial HTTP request; relies on redirect/reject and HTTPS links.

**B — Browser that learned the parent:**

1. Received STS `includeSubDomains` from HTTPS `example.com`.
2. Enters `http://api.example.com`.
3. Browser superdomain-matches `example.com`.
4. Upgrades to HTTPS pre-network, even if `api` never emitted STS itself.

**Whether the browser already learned the parent policy** is what matters, not whether the root server is configured.

### 7.2. How Does Child-Specific HSTS Help?

`https://api.example.com` can emit its own STS so API visitors learn the policy without visiting the root. Still, a child cannot extend STS upward to its parent or sideways to siblings via `includeSubDomains`.

### 7.3. DNS Delegation / SaaS Creates No Exception

`partners.example.com` delegated via DNS to a vendor remains a descendant. Browsers holding parent `includeSubDomains` force HTTPS. `customer.example.net` CNAMEd to the same backend sits outside this hostname tree and receives no automatic protection from parent HSTS.

## 8. How Do Server Redirects and Dynamic HSTS Differ?

| Property | Server HTTP Redirect | Dynamic HSTS |
| --- | --- | --- |
| Sends initial HTTP request if client starts with HTTP URL? | Yes | No, once HSTS is learned |
| Can an AitM tamper with the HTTP response? | Yes | No HTTP response occurs when HSTS applies |
| Protects an unprimed first visit? | Reaches HTTPS if authentic redirect arrives | Does not protect on its own |
| Scope | Server/route rules | Hostname (+ descendants if specified) |
| Client-side upgrade pre-network? | No | Yes, while policy is active |
| TLS certificate required? | Yes, at HTTPS destination | Yes, on all HTTPS connections |
| API HTTP library handling? | Client can follow 3xx | HSTS often unsupported by HTTP libraries |

### 8.1. 301/302/307/308 Do Not Eliminate Initial HTTP POST Risk

`307`/`308` preserve method/body when following redirects; never treat them as safe for an HTTP POST containing a password. The credentials can leak **before** the client follows 3xx. Start with HTTPS URLs rather than expecting redirects to "save" credentialed POSTs.

### 8.2. Redirect Cache Is Not an HSTS Trust Anchor

A browser caching a 301 may redirect locally without sending HTTP next time, yet fresh clients without that cache still hit the HTTP hop. Redirect cache semantics differ from HSTS and prove nothing about learned HSTS policy.

### 8.3. Checking HTTP Redirects Still Matters

Even though the first-visit gap exists, public HTTP listeners must redirect or reject rather than serving private data. It serves as a defense-in-depth layer paired with direct HTTPS links, `Secure` cookies, and HSTS/preload where justified.

## 9. Most Proactive Defense: Emit HTTPS URLs **at the Source**

Without waiting for browsers to learn HSTS, applications, links, and SDKs can use HTTPS directly:

| Entry Point | Flawed Pattern | Sound Design |
| --- | --- | --- |
| Email/SMS/QR | `http://pay.example.com/...` | HTTPS link, keep secrets out of query |
| HTML canonical link | HTTP canonical URL | HTTPS canonical URL |
| OAuth/OIDC callback | HTTP redirect URI | HTTPS callback with exact IdP allowlist |
| OIDC discovery/metadata | HTTP endpoint links | HTTPS endpoints |
| SPA API URL | `http://api.example.com` | Direct HTTPS API URL |
| `fetch()` from HTTPS page | Absolute HTTP URL | HTTPS URL without relying on mixed-content upgrade |
| Login form / action | `action="http://..."` | HTTPS action or relative path on an HTTPS document |
| Mobile SDK | HTTP base URL | HTTPS-only base URL with certificate validation |
| Microservices | Unassessed internal HTTP hop | TLS/mTLS or clear threat model/network boundary |
| Private file link | HTTP URL with token | HTTPS URL, short-lived/one-time tokens when needed |

### 9.1. Relative URLs on HTTPS Help, Yet Do Not Protect the First Document

A page at `https://portal.example.com`:

```html
<form method="post" action="/checkout">
  <input name="quantity">
  <button type="submit">Submit</button>
</form>
<script src="/assets/app.js"></script>
```

Relative URLs inherit the HTTPS origin, avoiding accidental hardcoded HTTP. Yet if **the initial HTML document** loaded over HTTP, that HTML source is untrusted; relative URLs cannot fix that initial visit.

### 9.2. HTTPS Still Does Not Justify Putting Secrets in URLs

Even though TLS hides request paths/queries on the wire, URLs still land in logs, browser history, analytics, and referrers. Never put session or bearer tokens in URLs; where business requires one-time links, use short-lived tokens over HTTPS.

## 10. Secure Cookies and Sessions Mitigate Part of First-Visit Damage

Sample session cookie:

```http
Set-Cookie: SESSION=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Secure` keeps cookies off HTTP per browser rules. `HttpOnly` restricts direct JS reads. `SameSite` regulates cross-site cookie transmission. None of these attributes **authenticate an HTML document arriving over HTTP**.

### 10.1. Secure Cookies Do Not Make HTTP HTML Trustworthy

An initial HTTP GET carrying no cookie can still receive tampered HTML displaying a spoofed login form. Browsers only know they are talking to the legitimate server over a certificate-validated HTTPS connection, or when the client started with HTTPS pre-network.

### 10.2. HSTS and Sessions/Cookies Have Separate Clocks

| State | Owner | Lifetime |
| --- | --- | --- |
| Server session | App/session store | Session timeout/invalidation |
| Browser session cookie | Cookie jar | Cookie `Max-Age`/`Expires` |
| Dynamic HSTS | Browser HSTS store | `max-age` from last valid HTTPS STS response |
| Static preload | Browser build/list | Release and removal propagation |
| TLS ticket | TLS stack | TLS resumption rules |
| Redirect cache | HTTP cache | Cache semantics |

Logout does not clear HSTS by default; an HSTS-naive browser does not gain session cookies automatically. Never conflate the two states while debugging.

## 11. Preload Gives Some Browser Builds the Policy **Before the First Visit**

HSTS preload distributes a built-in list of hostnames into browsers. If the active build contains an entry for the host or an ancestor, the browser upgrades HTTP URLs before sending network requests, even on a brand-new visit.

### 11.1. A Preload Header Does Not Mean Preloaded

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

The `preload` token in an HTTPS response is **one eligibility signal/declaration of intent**. It does not insert the host into static browser lists automatically. Being preloaded requires:

1. Domain satisfies current program rules (TLS, HTTPS subdomains, redirects, HSTS headers, etc.).
2. Domain owner approves and submits via official channels.
3. Entry is accepted and merged into upstream lists.
4. Browser vendors bundle updates and ship releases.
5. User's browser version actually receives the updated list.

A submitted or pending entry **does not prove** current browsers enforce a static policy.

### 11.2. Benefits Come with High Recovery Costs

**Benefit:** eliminates waiting for an HTTP redirect on first contact.

**Cost:** parent preload with `includeSubDomains` forces HTTPS across all children, including legacy, internal, and tenant hosts. Program removal and browser propagation can drag on; `max-age=0` only mutates dynamic entries and does not remove static preload entries.

[HSTS Preload List Submission](https://hstspreload.org/) states HSTS is recommended while **preloading is not recommended as a default step**, weighing incremental benefits against slow removal and browser HTTPS-first modes.

### 11.3. First-Visit HTTPS Does Not Prove Preload

A fresh browser turning `http://host` into HTTPS may be using HTTPS-first/HTTPS-only, parent preload, pre-existing dynamic HSTS in the profile, or enterprise policies. Never use a screenshot of the URL switching to HTTPS as proof of exact static preload membership.

## 12. HTTPS-First / HTTPS-Only Differs from HSTS

Modern browsers can prefer HTTPS automatically or enable HTTPS-only modes. Behavior varies across versions and modes:

- May upgrade HTTP navigations before hitting the network.
- May warn or block HTTP fallback when HTTPS fails.
- May apply only to top-level navigations or also subresources.
- May reflect enterprise policies or browser extensions.
- Differs from non-browser HTTP clients and mobile SDKs.

Therefore saying "the first visit **always travels over HTTP** unless preloaded" is **inaccurate**. The accurate statement is: **dynamic HSTS by itself cannot guarantee protecting the first request before the browser learns the policy**; a given browser environment may still enforce HTTPS via independent mechanisms.

### 12.1. Never Equate HTTPS Upgrades with Static Entries

| Observation | Proves | Does Not Prove |
| --- | --- | --- |
| Browser turns HTTP URL into HTTPS | Browser used HTTPS | Whether cause was preload or HTTPS-first |
| DevTools shows `307 Internal Redirect` | Likely client-side upgrade | Server sent an HTTP 307 |
| Edge sees no HTTP request | Browser sent no HTTP to edge in that run | Static preload membership |
| HTTPS response contains STS | Response configured with HSTS | Fresh profiles already know the policy |
| hstspreload.org shows pending | Program recorded submission step | Active browsers ship the entry |
| Browser build verified to carry static entry | That build has preload | All other builds and clients match |

### 12.2. CSP upgrade-insecure-requests Cannot Protect the Initial Document Fetch

`Content-Security-Policy: upgrade-insecure-requests` applies inside an already-loaded document context to upgrade subresource URLs. It cannot protect the initial HTTP request **fetching the document itself** before the browser ever receives that CSP. CSP via `<meta>` tags is likewise not a pre-network trust anchor.

## 13. Hostname and Port Boundaries

HSTS follows hostnames and descendants, not Java paths. When active:

| HTTP URL | HSTS Rewrite | Notes |
| --- | --- | --- |
| `http://pay.example.com` | `https://pay.example.com` | Default HTTPS port |
| `http://pay.example.com:80` | `https://pay.example.com:443` | Port 80 switches to 443 |
| `http://pay.example.com:8080` | `https://pay.example.com:8080` | Non-80 port preserved |
| `http://login.pay.example.com` | HTTPS if parent `includeSubDomains` | Parent must be learned or preloaded |
| `http://api.example.com` | Not by `pay.example.com` | Different sibling |
| `http://example.net` | Not by `example.com` | Different domain |
| `http://notexample.com` | Not by `example.com` | DNS label matching |
| `http://127.0.0.1:8080` | Not a DNS HSTS host per RFC | IP literals/browser local exceptions differ |

### 13.1. HSTS Does Not Use Servlet PortMapper

`HttpSecurity.redirectToHttps` can use server-side port mapping, yet browser HSTS never consults Java's `PortMapper`. `http://host:8080` upgrades to `https://host:8080` and fails TLS if `:8080` speaks only HTTP.

### 13.2. www, Apex, and Deep Hosts Differ

`www.example.com` emitting STS does not cover `example.com` or `api.example.com`. Conversely, a root emitting `includeSubDomains` helps only browsers that already **received the root policy**, unless the root is preloaded. Deep hosts need matching TLS certificates rather than relying on shallow `*.example.com` wildcards.

## 14. TLS Certificate Errors on First Visit Differ from the HSTS Gap

Even a direct HTTPS URL can hit an expired certificate, wrong SAN/hostname, or broken trust chain. That is a **TLS readiness/identity failure**, not an inherent consequence of HSTS.

- HSTS-naive browsers may display warnings/fallbacks per implementation, yet users **must never bypass certificate errors** on sensitive services.
- HSTS/preloaded browsers strictly block click-throughs.
- HTTP `max-age=0` cannot delete policies because browsers ignore STS over HTTP.
- Fix certs, DNS, SNI, and TLS listeners before serving users.

### 14.1. Preload Can Turn Failures into Outages

If browsers force HTTPS while a child serves only HTTP or holds a wrong cert, connections fail closed instead of falling back to HTTP. That fail-closed behavior is part of transport defense. Fix TLS readiness rather than telling users to disable validation.

## 15. Which Parts Does Spring Security Control?

Spring Boot systems may terminate TLS at the embedded server or at ingress/CDN with internal HTTP/TLS. Spring Security **does not create certificates, PKI, or TLS handshakes**; it helps:

- Define HTTP→HTTPS redirect policies.
- Write HSTS and HTTP security headers.
- Enforce authentication, authorization, CSRF, and HTTP firewall.
- Manage sessions and login/logout flows per configuration.

No filter can fix requests or responses altered on the wire **before reaching the app**.

### 15.1. Spring Boot HTTPS Listener Example

```yaml
# Test example; obtain real secrets from a secret manager/environment.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/server-dev.p12
    key-store-type: PKCS12
    key-store-password: "__FROM_SECRET_MANAGER__"
```

This matters only with valid PKCS12/cert files, matching hostname/SAN, and securely injected secrets. HTTPS 8443 does not open an HTTP 8080 redirect listener automatically. Never commit keystore passwords or private keys.

## 16. Servlet: Redirects and HSTS Are **Two Separate Features**

Modern example using `HttpSecurity` and `SecurityFilterChain`:

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHttpsPolicy {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .redirectToHttps(withDefaults())
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)
                    .preload(false)
                )
            )
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health", "/login").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

`redirectToHttps(withDefaults())` appears in recent Spring Security Servlet docs; older lines use `requiresChannel(...requiresSecure())`. Proper HTTP/HTTPS listeners or trusted scheme mapping are required for redirects to work; check APIs against your pinned version.

### 16.1. Response Sequence When Browser Does Not Know HSTS

```text
Browser opens http://pay.example.com/login
  -> HTTP request hits edge/app if browser did not pre-upgrade
  -> 3xx Location https://pay.example.com/login
  -> Browser connects via TLS, validates cert
  -> HTTPS response + STS max-age=86400
  -> Browser can learn dynamic HSTS
```

**The first HTTP request remains interceptable.** `redirectToHttps` is a server-side redirect, not a client static preload policy.

### 16.2. The Edge Can Own HTTP Redirects

If CDN/Nginx owns port 80 and redirects, HTTP requests never hit the Servlet app. That is often the right architecture; test public URLs and separate edge redirect ownership from app header writers.

### 16.3. HstsHeaderWriter Emits Only When Secure by Default

Servlet uses `HstsHeaderWriter`, which by default adds STS only when `ServletRequest.isSecure() == true`. Never try to patch the first-visit gap with:

```java
// DO NOT use: adding HSTS to HTTP responses still never protects first contact.
hsts.requestMatcher(request -> true);
```

Browsers ignore HSTS from HTTP. That workaround hides trust-boundary bugs and creates false positives in naive tests.

### 16.4. permitAll Differs from web.ignoring

`permitAll()` still traverses the security chain, filters, and header writers. `web.ignoring()` or excluding routes from all chains bypasses the writer. That determines **which HTTPS responses emit STS**, not browser path scope once learned.

## 17. Reactive WebFlux: Redirects and HSTS via ServerHttpSecurity

```java
package example.security;

import java.time.Duration;
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveHttpsPolicy {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .redirectToHttps(withDefaults())
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(1))
                    .includeSubdomains(false)
                    .preload(false)
                )
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/health").permitAll()
                .anyExchange().authenticated()
            )
            .build();
    }
}
```

This illustrates **HTTPS/HSTS** only, not a complete authn/CSRF/CORS setup. When browsers use cookie sessions, keep CSRF protection matching your threat model and check version-specific APIs.

| Intent | Servlet | Reactive |
| --- | --- | --- |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Redirect | Modern `redirectToHttps` or legacy `requiresChannel` | `redirectToHttps` |
| HSTS writer | `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| Duration | `maxAgeInSeconds(long)` | `maxAge(Duration)` |
| Descendants | `includeSubDomains` | `includeSubdomains` |
| Request | `HttpServletRequest` | `ServerWebExchange` |
| Testing | `MockMvc` | `WebTestClient` |

`WebTestClient` bound-to-app may merely simulate HTTPS schemes; it proves neither public TLS nor browser first-visit behavior.

## 18. TLS Termination: Edge/App Boundaries Must Be Clear

```mermaid
flowchart LR
    B["Fresh browser\nhttp or https URL"] -->|"Public HTTP/TLS"| E["CDN / WAF / Ingress"]
    E -->|"Internal HTTP"| A["Spring Boot Servlet/WebFlux"]
    A --> W["Spring Security\nRedirect / HSTS writer"]
    W --> E
    E --> B
```

If a fresh browser sends HTTP to the edge, an external AitM can intercept traffic **before the edge**. Even a flawless WAF redirect cannot substitute for direct HTTPS links and client enforcement.

### 18.1. Two Ownership Options

**A — Edge owns redirects and HSTS:**

- Edge handles port 80 redirects/rejections.
- Public HTTPS :443 has valid TLS/certs.
- Edge emits STS on HTTPS responses, including edge-generated errors/redirects per policy.
- Backend retains authentication/authorization, CSRF, and firewall.
- No duplicate/conflicting HSTS from the app.

**B — App owns redirects and HSTS:**

- App terminates TLS directly or a trusted proxy restores the external scheme accurately.
- Redirects avoid loops.
- App emits STS on HTTPS responses passing through its chain.
- Edge error pages and static assets still require separate coverage.
- HTTP requests that never reach the app still need a public edge policy.

### 18.2. When the Backend Sees HTTP Despite Browser HTTPS

TLS terminates at ingress and the backend receives internal HTTP. Servlet `request.isSecure()` becomes false; the HSTS writer omits the header and redirects loop back to the same public HTTPS URL.

This is a **proxy trust / external scheme bug**, distinct from the browser first-visit gap:

- First-visit gap: browser does not yet know HSTS prior to hitting the network.
- Broken forwarding: browser already uses HTTPS while the backend misreads the scheme.

### 18.3. Trusted Forwarding Does Not Mean Trusting Raw Headers

```http
Forwarded: for=198.51.100.20;proto=https;host=pay.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: pay.example.com
X-Forwarded-Port: 443
```

These are HTTP metadata, not TLS proof. Mandatory controls:

1. Edge strips/overwrites forwarded headers from untrusted clients.
2. Backend accepts connections only from trusted proxies; internal ports never face the Internet.
3. Public hostnames are validated/allowlisted at ingress.
4. Framework/container resolves forwarded metadata before security filters.
5. Test forged `Host`, `X-Forwarded-Host`, and `X-Forwarded-Proto` from public networks.
6. Verify `Location` never opens redirects to rogue hosts or loops.

Spring Boot supports:

```yaml
# ONLY when the edge already enforces a safe trust boundary.
server:
  forward-headers-strategy: framework
```

Servlet has `ForwardedHeaderFilter`/container integration; WebFlux has `ForwardedHeaderTransformer`. This property **never authenticates the sender itself**.

## 19. Edge Redirect and HSTS: Clear-Boundary Nginx Pattern

When a CDN/ingress is the public TLS endpoint, HSTS and HTTP redirects usually belong where **client connections arrive**. The example below uses one public hostname `pay.example.com` and an HTTP backend inside a private network.

```nginx
# ILLUSTRATIVE SAMPLE. Omits full Nginx/TLS hardening.
server {
    listen 80;
    server_name pay.example.com;

    # Redirect only; never serve login or credentials over HTTP.
    return 308 https://pay.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name pay.example.com;

    ssl_certificate     /etc/tls/pay/fullchain.pem;
    ssl_certificate_key /etc/tls/pay/privkey.pem;

    # Cautious dynamic HSTS, omitting includeSubDomains/preload initially.
    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Only edge emits STS; prevent backend from emitting a second policy.
        proxy_hide_header Strict-Transport-Security;

        # Forwarded fields controlled by edge; never preserve raw client values.
        proxy_set_header Host pay.example.com;
        proxy_set_header X-Forwarded-Host pay.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

### 19.1. Why Is This Still Not Complete First-Visit Protection?

- If a fresh browser sends HTTP to port 80, an on-path attacker can intercept traffic **before Nginx**. Edge redirects have no TLS protecting that HTTP response.
- HSTS in the HTTPS server block is learned **only after** the browser establishes valid HTTPS.
- A direct HTTPS link avoids the HTTP hop altogether.
- HSTS preload (if already distributed) or browser HTTPS-first (if active) can avoid that first HTTP request.

### 19.2. Config Must Be Verified Against Real Infrastructure

- Certificates must match the public hostname and SNI.
- Canonical `server_name` must be verified; multi-host deployments need proper virtual-host routing.
- `add_header ... always` and Nginx inheritance can vary across `location`/nested blocks.
- Upstream CDN/WAF `502`/`503` responses may **bypass** Nginx altogether.
- Verify `proxy_hide_header` if the backend still emits STS.
- `X-Forwarded-For` and `Forwarded` are metadata requiring a proper trust chain across multiple proxies.
- Internal backend HTTP needs network isolation and potentially TLS/mTLS per threat model; HSTS never protects that hop.
- If port 80 listens on sensitive paths, test **GET/HEAD/POST** against contract rather than only `curl -I`.

### 19.3. What If There Is No HTTP Listener?

Closing port 80 prevents serving HTTP content, yet fresh browsers visiting an HTTP URL will hit connection failures unless they auto-upgrade; that differs from HSTS preload. Emit HTTPS URLs from the start and decide per product/clients whether a public HTTP redirect listener is needed for legacy links.

Many systems prefer **refusing HTTP** on sensitive APIs while keeping redirects for navigation. Both require UX testing and keeping secrets off pre-TLS connections.

## 20. Browser Uses HTTPS Yet Has Not Learned HSTS: Causes Beyond First Visit

Missing dynamic HSTS state does not necessarily mean the browser never visited the site. Common causes:

| Observation | Root Cause Layer | What to Check |
| --- | --- | --- |
| HTTPS 200 without STS | App/edge did not emit HSTS | Public HTTPS response headers |
| STS appears only on HTTP 301 | Emitted on wrong channel | Does final HTTPS response carry STS? |
| HTTPS cert error | TLS identity | SAN/SNI/chain, browser validation |
| Parent STS never reached browser | Redirected directly to `www`; browser never hit parent HTTPS | HTTPS responses per hostname |
| CDN stripped STS | Reverse proxy/cache | Compare origin vs. edge responses |
| App HSTS writer skipped | `isSecure=false` or bypassed chain | Filter chain and trusted forwarding |
| Prior STS expired | Browser timer | Last STS receipt, `max-age` |
| Fresh/private browser profile | Different client state | Browser/version/profile |
| Out-of-scope host | Sibling or CNAME custom domain | DNS label ancestry |
| HTTP client lacks HSTS support | Library has no store | Client-side HTTPS URL contract |
| Malformed STS syntax | Header validation | `max-age` as integer seconds, no duplicate directives |
| Browser holds static preload yet STS absent | Preload list vs. dynamic header | Browser policy source |

### 20.1. Responses Lacking STS Do Not Erase Old Entries

A browser cached dynamic `max-age=31536000` last week. Today a server bug drops STS. The browser keeps upgrading HTTP URLs using the unexpired entry.

Conversely, a browser with no entry learns nothing from a headerless response. Hence "machine A enforces HTTPS while machine B does not" often reflects client state rather than random load-balancer behavior.

### 20.2. max-age=0 Is a Real Update Only Over HTTPS

```http
Strict-Transport-Security: max-age=0
```

when received over valid HTTPS deletes the host's own dynamic entry. It does not clear parent `includeSubDomains` or active static preload policies. If sent over HTTP, browsers ignore `max-age=0`.

### 20.3. Is Direct-to-HTTPS Enough to Prime Browsers?

For HSTS-supporting browsers, visiting valid HTTPS with STS creates a dynamic entry. Yet servers have no way to "push" policy to every browser **before its very first visit**. Fix entry points proactively (HTTPS links), evaluate preload if eligible, or rely on browser HTTPS-first where available.

## 21. CORS and CSP When a Site Spans Multiple Hostnames

A system layout:

```text
https://portal.example.com      -> SPA HTML
https://api.example.com         -> JSON API
https://static.example.com      -> JS/CSS/images
https://auth.example.com        -> Login/OIDC
```

HSTS scopes by hostname. CORS scopes by **origin = scheme + hostname + port**; CSP usually scopes by **HTML document**; cookies scope by `Domain`/`Path`/`SameSite`.

### 21.1. Do Not Assume Parent HSTS Merges Subdomains into One Origin

Even after learning `example.com; includeSubDomains`, `https://portal.example.com` and `https://api.example.com` remain separate origins. A SPA calling the API with cookies/credentials needs exact CORS.

Example browser preflight:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The API's CORS policy must allow the exact origin, methods, headers, and credentials if required by design. Never use `Access-Control-Allow-Origin: *` on credentialed CORS responses. HSTS never grants cross-origin read rights.

### 21.2. CSP Does Not Replace HTTPS on the First Document

`Content-Security-Policy` restricts scripts, frames, network targets, and upgrades insecure subresources—yet the browser must **receive and trust the document** to enforce its policy. If the initial HTML document arrives over HTTP and an attacker alters HTML/headers, the CSP inside that response is no trust anchor against that tampering.

### 21.3. Mixed Content Occurs After HTTPS Bootstrapping

On a real HTTPS HTML page, HTTP script/API requests are blocked or upgraded depending on resource type and policy. Destination HSTS helps if already learned. Still, the right source-code practice is using **direct HTTPS URLs** rather than hardcoding HTTP hoping browsers repair it.

### 21.4. Content-Security-Policy and Strict-Transport-Security Are Independent Headers

| Header | Browser Enforcement | Relation to First Visit |
| --- | --- | --- |
| `Strict-Transport-Security` | Per-hostname HTTPS policy once learned or preloaded | Dynamic HSTS has first-visit gap |
| `Content-Security-Policy` | Resource/script policy for the document | Untrusted if initial HTML was tampered over HTTP |
| `Referrer-Policy` | Controls referrer sharing | Reduces leakage; does not create TLS |
| `X-Content-Type-Options: nosniff` | Controls MIME sniffing | Does not replace TLS/redirects |
| `Cache-Control` | Caching semantics | Does not clear/refresh HSTS stores |
| `Set-Cookie` attributes | Browser cookie transmission | `Secure` keeps cookies off HTTP; does not replace HSTS |

## 22. CSRF and Authorization: Still Required Even When Browsers Use HTTPS

Place two security requirements side by side:

- **Transport invariant:** requests carrying credentials never traverse plaintext HTTP.
- **Action invariant:** state-changing unsafe requests satisfy CSRF and authorization per threat model.

HSTS/preload supports only the transport invariant; it **never proves** the user intended the action.

### 22.1. Cookie-Session POST Without Token

Alice is logged into an HTTPS shop, and her browser attaches `SESSION` cookies automatically. A malicious site can attempt a cross-site request. The server still needs CSRF tokens/origin checks for unsafe requests even with HSTS enabled.

Proper test:

1. Alice logs in with permission to create payments.
2. Send a valid HTTPS POST with the right token: business operation succeeds.
3. Send a POST with the same session **missing or with a wrong CSRF token**: rejected.
4. Assert database/ledger/payment state **is unchanged**.
5. Test a user lacking permissions even with a valid CSRF token: still rejected by authorization.

### 22.2. Spring Security Servlet vs. Reactive

Servlet `CsrfFilter`, `SecurityFilterChain`, and session APIs differ from Reactive `CsrfWebFilter`, `SecurityWebFilterChain`, and `WebSession`. Never infer CSRF behavior on one stack from HSTS config on the other.

### 22.3. TLS Cannot Replace Object-Level Authorization

If user Bob guesses HTTPS URL `/api/invoices/42` belonging to Alice, the service must check owner/tenant/ACL. TLS protects the wire; it does not prove principal permissions. A bad CDN cache key can likewise leak invoices over HTTPS.

### 22.4. HTTP Firewall and Request Normalization

Spring Security Servlet provides `StrictHttpFirewall` and Reactive provides matching firewall controls governing normalization, path tricks, and unsafe encodings. HSTS does not fix `%2F`, `;`, double slashes, or route matcher bypasses. Never drop firewalls claiming "all requests use HTTPS now."

## 23. Testing HstsHeaderWriter Directly: Know the Evidence Limits

Unit-testing the writer proves the Java class is configured properly, not first-visit protection.

```java
package example.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsWriterFirstVisitTest {

    @Test
    void secureRequestGetsHsts() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(300);
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isEqualTo("max-age=300");
    }

    @Test
    void plainHttpDoesNotGetHstsByDefault() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

### 23.1. What This Test Proves

- The writer emits STS only when the request is mocked as secure.
- Configured `max-age`/`includeSubDomains`/`preload` appear in the expected header.
- Default writer conditions omit STS on HTTP requests.

### 23.2. What This Test **Does Not** Prove

- Any real TLS handshake occurred.
- Public certificate trust/hostname validation works.
- Browsers learned HSTS.
- A fresh browser profile skips sending an initial HTTP request.
- The domain has a static preload entry.
- Nginx/CDN preserves STS on final responses.
- CSRF, sessions, and object-level authorization work.

**`request.setSecure(true)` is a mock call**, not TLS evidence.

## 24. MockMvc: Testing Servlet Chain with HTTPS Redirect

A `@SpringBootTest` app with public `GET /health` returning 200 and the `SecurityFilterChain` from Section 16.

### 24.1. Secure Request Through Chain Receives STS

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletHttpsIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void mockHttpsResponseHasHsts() throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=86400")));
    }
}
```

### 24.2. Test HTTP Redirect Separately

In a test context with `redirectToHttps` and matching connector/port mapping:

```java
@Test
void mockHttpRequestRedirectsToHttps() throws Exception {
    mvc.perform(get("/health").secure(false))
        .andExpect(status().is3xxRedirection())
        .andExpect(header().exists("Location"));
}
```

Do not hardcode `Location`/port if the test server lacks production-like URL/port mapping. Assert the exact HTTPS URL and hostname **once the fixture is configured appropriately**.

### 24.3. What Never to Assert

Never label an HTTP redirect test in `MockMvc` as "browser first-visit secure." It only proves the filter/app emits 3xx **if an HTTP request reaches the app**, without modeling an attacker intercepting the preceding HTTP hop.

When the edge owns HTTP redirects and the app omits `redirectToHttps`, `MockMvc` tests legitimately differ from public E2E.

### 24.4. Negative CSRF/Authorization Have No HSTS Dependency

A `MockMvc` POST test missing CSRF must document an authorized user, missing token, expected status, and unchanged state. Use `spring-security-test`'s `csrf()` on positive cases vs. missing-token negative cases without conflating them with STS header tests.

## 25. Reactive WebTestClient: Verify Headers/Redirects Without Faking Browser Stores

Example `WebTestClient` bound to the WebFlux `ApplicationContext` or server exposing `GET /health`:

```java
@Test
void reactiveHttpsResponseAdvertisesHsts() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .valueMatches("Strict-Transport-Security",
            ".*max-age=86400.*");
}
```

Ensure the URI scheme is preserved by `WebTestClient`/test runtime, the `SecurityWebFilterChain` applies, and the route returns 200. `bindToApplicationContext` may only simulate the HTTPS scheme; `bindToServer` tests real HTTPS when TLS and client trust are configured.

### 25.1. HTTP Exchange with Reactive Redirect

When `redirectToHttps(withDefaults())` is configured with matching external host/port:

```java
@Test
void reactiveHttpExchangeRedirects() {
    webTestClient.get()
        .uri("http://api.example.com/health")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}
```

Assertions verify **the app's redirect contract**, not that HSTS-naive clients are protected before sending HTTP.

### 25.2. Unit-Testing the Reactive HSTS Writer

`StrictTransportSecurityServerHttpHeadersWriter` implements `ServerHttpHeadersWriter`. Isolate it using a mocked `ServerWebExchange` with HTTPS/HTTP URIs and `StepVerifier` awaiting `writeHttpHeaders(exchange)`. Never invoke a Reactor `Mono<Void>` without subscribing in a unit test assuming the writer ran.

## 26. Testing Public Endpoints: HTTPS/Certs, Redirects, and STS

After framework tests, test **live** HTTP/TLS on the public URL. Target only owned/authorized hosts and secret-free GET endpoints.

### 26.1. Direct HTTPS Check

```bash
curl -v -D - -o /dev/null \
  https://pay.example.com/health
```

Record:

- TLS certificate validates and hostname/SAN matches.
- Request targets the exact HTTPS hostname; never use `-k`/`--insecure` to report PASS.
- Final HTTP status and headers include STS if required by policy owner.
- `max-age`/`includeSubDomains`/`preload` are valid.
- No duplicate/conflicting STS between app and edge.
- HTTP 200/3xx/4xx/5xx and CDN cache/error responses follow policy ownership.

### 26.2. HTTP Redirect Check

```bash
curl -sS -D - -o /dev/null \
  http://pay.example.com/health
```

If the public HTTP listener redirects, inspect status/`Location`. If designed to block, verify error handling. Neither **counts as proof browsers learned HSTS**.

### 26.3. Trace Redirect Chains Without Sending Secrets

```bash
curl -sS -L --max-redirs 8 -D - -o /dev/null \
  http://pay.example.com/health
```

Goal: verify live redirects, loops, and hostnames/ports—not browser HSTS stores. Certain `curl` builds support HSTS with specific flags/stores; never assume standard `curl` mirrors a primed browser.

### 26.4. TLS Certificate / Hostname

```bash
openssl s_client \
  -connect pay.example.com:443 \
  -servername pay.example.com \
  -verify_return_error \
  -verify_hostname pay.example.com
```

Flags vary by OpenSSL version; `CONNECTED` alone does not confirm certificate validation. Check SNI, cert, chain, and hostname. This command does not replace browser first-visit tests.

### 26.5. HTTP Status 308 Does Not Prove Redirects Are Tamper-Proof

`curl` shows what **the test network** received on HTTP. On another network with an AitM, plaintext responses can differ. Never claim a redirect status establishes a trustworthy HTTP channel; designs must prioritize direct HTTPS URLs.

## 27. Browser E2E: Separating Fresh, Primed, and Preloaded States

Measuring the first-visit gap accurately requires **at least** isolated browser states and network evidence.

### 27.1. Dedicated Lab Infrastructure

Pick a team-controlled test host, e.g., `firstvisit-lab.example.net` (illustrative name; use a domain you own). Requirements:

1. DNS and HTTPS listener with a valid certificate.
2. HTTP listener redirecting only a harmless GET endpoint, with no login page.
3. HTTPS responses carrying STS `max-age=300` for dynamic HSTS testing.
4. Safe HTTP access logs (no credentials or PII logged).
5. A fresh browser profile holding no HSTS/preload/ancestor policy for the test host.
6. Ability to log browser version, HTTPS-first settings, and timestamps.
7. Never alter `max-age` or enable preload on a live user-facing production root domain for tests.
8. Never disable browser security settings in a test profile and report that as production browser behavior; note every config difference.

### 27.2. Scenario A — Client Has Not Learned Dynamic HSTS

1. Start with a clean profile and a hostname unaffected by preload or ancestor policies.
2. Check the browser's HTTPS-first setting; if the browser auto-upgrades, note **non-HSTS source**.
3. Open `http://firstvisit-lab.example.net/ping` with a non-sensitive GET.
4. Watch the Network tab and HTTP edge access logs to see if a public HTTP request hit the wire.
5. If so, record the 3xx response and verify the subsequent HTTPS connection passes TLS/cert checks.
6. Never attach credentials or cookies to the HTTP request.
7. Conclude **dynamic HSTS was not learned prior to this visit**, without claiming every browser version always sends HTTP.

### 27.3. Scenario B — Client Learned HSTS from HTTPS

1. Open `https://firstvisit-lab.example.net/ping` over valid TLS.
2. Verify the HTTPS response carries `max-age=300`.
3. Record timestamp and browser/profile.
4. Open `http://firstvisit-lab.example.net/ping` in the same profile.
5. Observe the browser upgrading to HTTPS pre-network with no new test HTTP request reaching the edge.
6. To distinguish browser HTTPS-first from dynamic HSTS, use appropriate browser introspection/test setups and controls.
7. Optionally wait for expiration or serve `max-age=0` **over valid HTTPS** in the lab to demonstrate stateful dynamic policy.

### 27.4. Scenario C — Header Has preload Yet Host Is Not on Static List

On an **unsubmitted** test hostname, HTTPS responses may emit:

```http
Strict-Transport-Security: max-age=300; includeSubDomains; preload
```

The `preload` token in headers creates no static entry. One profile receiving the header learns dynamic HSTS; another unvisited profile **does not gain a preload entry** from that token. If a fresh profile still upgrades, check HTTPS-first, ancestor policies, and lists.

**Never submit a real domain solely to experiment with preload**, as it carries long-lived commitments.

### 27.5. Scenario D — Browser Build Ships a Static Preload Entry

Use an authorized domain/test build whose **static list membership in that browser version is verified**. With a clean profile, visit a harmless HTTP URL, observe the pre-network HTTPS upgrade, and verify the TLS certificate.

Results represent **only that browser build/profile**, not every older browser or SDK.

### 27.6. Scenario E — Parent HSTS Never Seen by Child Visitor

1. Provision `hsts-parent-lab.example.net` and `api.hsts-parent-lab.example.net` in the lab.
2. Parent HTTPS emits `max-age=300; includeSubDomains`.
3. Clean profile visits only the child HTTP URL (never visiting parent): gap may remain.
4. Have the browser visit HTTPS parent and receive STS.
5. Revisit the child HTTP URL: the browser upgrades via **parent policy**.
6. Test sibling and unrelated hostnames to avoid over-broad claims.
7. Never use a preloaded hostname to test dynamic parent HSTS alone.

### 27.7. Scenario F — max-age Expires or Is Cleared

1. Browser receives STS `max-age=300` at `t0`.
2. Without refreshing, wait out the duration in a controlled test environment.
3. Observe whether the HSTS entry disappeared; HTTPS-first may still upgrade URLs.
4. Separate case: send `max-age=0` over HTTPS and inspect the dynamic store.
5. Never mistake a browser's own HTTPS mode for persistent HSTS.
6. Never shift real users' OS clocks to speed up expiration, as it breaks TLS, tokens, and logs.

## 28. An Ethical AitM Lab Exercise to Understand Redirect Limits

Educational goal: demonstrate that **plaintext HTTP responses lack built-in integrity**, without attacking real users.

In an isolated lab network with a harmless test GET endpoint and consent:

1. Run a team-controlled HTTP redirect endpoint in the lab.
2. Place a **designated** test proxy/component modifying the simulated HTTP response inside the lab.
3. Compare an HSTS-naive browser with an HSTS-primed browser: the naive browser can be affected by the altered HTTP response, while the primed browser never emits the initial HTTP request.
4. Never use real credentials, touch out-of-scope sites, or disable TLS validation.
5. Record request/response metadata and topology without logging PII.
6. Demonstrate that the strongest defense is **direct HTTPS navigation** plus HSTS/preload where eligible, not relying on HTTP redirects.

**No live attacks are ever needed**, since the aim is modeling trust boundaries rather than exploiting systems. In production, measure via non-intrusive browser/edge logs and HTTPS assertions.

## 29. Layered End-to-End Test Matrix

Entries below represent **test design**, not executed results. PASS requires recording client/version/time/hostname, expected outcomes, and observed evidence.

| ID | Layer | Input | Expected Evidence |
| --- | --- | --- | --- |
| FV-01 | Browser state | Clean profile, HTTP URL, no preload/HTTPS-first | Initial HTTP request possible; record network evidence |
| FV-02 | Browser state | Clean profile, direct HTTPS URL | TLS active immediately without needing HSTS |
| FV-03 | Dynamic HSTS | HTTPS response carrying STS | Browser caches policy for exact host |
| FV-04 | Dynamic HSTS | HTTP URL after learning | Browser upgrades pre-network |
| FV-05 | Dynamic HSTS | HTTP response emits STS | Browser ignores STS |
| FV-06 | Dynamic HSTS | HTTP response `max-age=0` | Does not delete policy over HTTP |
| FV-07 | Dynamic HSTS | HTTPS `max-age=0` | Clears host dynamic entry when valid |
| FV-08 | Dynamic HSTS | HTTPS response omitting STS | Prior entry not deleted |
| FV-09 | Dynamic HSTS | Policy expired | That policy gone; HTTPS-first may still apply |
| FV-10 | Dynamic HSTS | Receives positive STS again | Extends expiration from receipt time |
| FV-11 | Host scope | STS from `www.example.com` | Does not cover apex or sibling `api` |
| FV-12 | Parent scope | Browser never visited parent | Child not yet covered by dynamic parent |
| FV-13 | Parent scope | Browser learned parent `includeSubDomains` | Child/deep child upgrades to HTTPS |
| FV-14 | Parent scope | Child sends `max-age=0` | Parent HSTS still governs |
| FV-15 | Preload | Header has `preload`, unsubmitted | Do not assume static entry exists |
| FV-16 | Preload | Static list contains host/ancestor | That browser build upgrades first request |
| FV-17 | Preload | Static entry active, dynamic `0` | Static policy continues enforcing |
| FV-18 | Browser setting | HTTPS-first upgrades URL | Not mislabeled as static preload |
| FV-19 | Browser version | Old vs. new browser | Policy source and behavior logged separately |
| FV-20 | HTTP redirect | Harmless public HTTP :80 GET | 3xx or reject per policy |
| FV-21 | HTTP redirect | Initial HTTP response altered in lab | Demonstrates lack of integrity |
| FV-22 | URL design | Email/SMS/QR link to app | Direct HTTPS URL |
| FV-23 | URL design | Login form action | Direct HTTPS, no plaintext POST |
| FV-24 | URL design | OAuth/OIDC callbacks | HTTPS and allowlist |
| FV-25 | URL design | API SDK base URL | HTTPS + certificate validation |
| FV-26 | TLS | Public HTTPS cert trust/SAN/SNI | TLS verification PASS |
| FV-27 | TLS | Expired/wrong cert | Client rejects; never skip validation |
| FV-28 | TLS | Deep host with shallow wildcard only | Detects cert mismatch |
| FV-29 | Port | HTTP host :80 with HSTS | Upgrades to 443 |
| FV-30 | Port | HTTP host :8080 with HSTS | Upgrades to HTTPS :8080 |
| FV-31 | Servlet writer | Mock `secure(true)` | STS emitted if chain matches |
| FV-32 | Servlet writer | Mock `secure(false)` | Default writer omits STS |
| FV-33 | Servlet redirect | Mock HTTP request | App 3xx/`Location` per config |
| FV-34 | Reactive writer | Mock HTTPS exchange | STS matches `maxAge(Duration)` |
| FV-35 | Reactive redirect | Mock HTTP exchange | 3xx per WebFlux rules |
| FV-36 | Proxy | Public HTTPS → HTTP backend | Right HSTS owner/scheme, no redirect loop |
| FV-37 | Proxy spoof | Forged `X-Forwarded-Proto` | Edge blocks faking public HTTPS |
| FV-38 | Host spoof | Forged `Host`/`X-Forwarded-Host` | No open redirect or wrong cookie domain |
| FV-39 | CDN | Edge-generated 502 | STS per HTTPS policy owner |
| FV-40 | CDN | Multi-host static HTML/API | STS matches each public hostname |
| FV-41 | Cookie | Fresh browser, HTTP request | `Secure` session cookie never sent in plaintext |
| FV-42 | Session | Logout then replay old cookie | Session invalidation works; not confused with HSTS |
| FV-43 | CSRF | Cookie-session POST missing token | Rejected, DB unchanged |
| FV-44 | Authorization | User B GETs object A | Denied despite HTTPS |
| FV-45 | CORS | SPA portal calls cross-origin API | Accurate allowlist/method/credentials |
| FV-46 | CSP | HTTPS HTML with disallowed script | CSP/encoding still protects |
| FV-47 | HTTP firewall | Encoded/ambiguous URL | Cannot bypass security chain |
| FV-48 | CDN cache | Private responses for Alice/Bob | No cross-user leakage |
| FV-49 | Observability | Client profile/browser state | Distinguishes wire HTTP from internal upgrades |
| FV-50 | Readiness | First-visit attack surface inventory | Clear owners for URLs/redirects/TLS/headers |
| FV-51 | Recovery | Long STS duration needing revocation | Dynamic/parent/preload rollback distinguished |
| FV-52 | Availability | HTTPS listener fails post-preload | Restore TLS; never downgrade to HTTP |
| FV-53 | HTTP library | Client lacks HSTS support | HTTPS base URL and strict TLS |
| FV-54 | App chain | Static/ignored routes | HSTS owner covers all intended responses |
| FV-55 | Redirect loops | External HTTPS seen as backend HTTP | Trusted forwarding fixed cleanly |
| FV-56 | Logs | HTTP URLs/correlation IDs | Never logs tokens, PII, or session IDs |

### 29.1. Which Tests Belong to the Framework vs. the Browser?

| Test | Appropriate Tool | Maximum Valid Conclusion |
| --- | --- | --- |
| Secure/insecure HSTS writer | Servlet/Reactive unit test | Header class emits properly |
| Redirects and security chain | `MockMvc`/`WebTestClient` | App config works in mock environment |
| Public TLS/headers/redirects | `curl`/OpenSSL/verifying client | Endpoint/network contract where probed |
| Headers on CDN errors | HTTPS E2E / edge instrumentation | Final public responses |
| Browser dynamic HSTS | Stateful browser + edge logs | Client learned and upgraded |
| Browser preload | List introspection + clean profile | Static entry in inspected build |
| AitM first contact | Authorized lab / benign test | Limits of plaintext HTTP |
| Cookies/CSRF/authz | Browser/backend integration + DB assertions | Application security invariants |

## 30. Diagnostic Table: "HSTS PASS Yet First Visit Remains Vulnerable"

| Symptom | Possible Cause | Verification Path |
| --- | --- | --- |
| HTTPS scanner reports HSTS PASS, new user still hits HTTP | Dynamic HSTS not yet learned | Fresh profile and HTTP edge logs |
| Machine A upgrades to HTTPS, machine B sees redirect | Differing HSTS state/browser settings | Compare profiles, preload, HTTPS-first |
| Main site has STS, API does not | Different hostnames/owners | Check STS on public HTTPS per host |
| `example.com` has include, new `www` visitor hits HTTP | Browser never visited apex | Test direct `www` in fresh profile |
| App mock emits STS, public HTTPS lacks it | Edge proxy stripped header | Compare app vs. public responses |
| Backend HTTP triggers redirect loop | Broken trusted forwarding | Trace external scheme/`Location` |
| HTTP redirect altered in lab | Plaintext lacks integrity | Switch entry links to HTTPS |
| Form POST exposed before redirect | HTTP form action URL | HTTPS action before submission |
| Cookie transmitted over HTTP | Missing `Secure` or client rules | Inspect `Set-Cookie` and transport |
| HTTP OAuth callback | Wrong app/IdP registration | Update HTTPS URI and allowlist |
| Browser upgraded via HTTPS-first | Not HSTS | Inspect browser mode and lists |
| Domain has `preload` header yet browsers lack preload | Not submitted/accepted/released | Checker/upstream/browser build |
| HTTP-only child rejected by browser | Parent HSTS/preload | TLS readiness and ancestry |
| Expired cert on preloaded host | Broken TLS lifecycle | Restore cert; never fall back to HTTP |
| CSP blocks script after redirect | HTML response's own CSP | Audit CSP and asset URLs |
| CORS 403/blocked behind HTTPS | Cross-origin API, preflight/credentials | CORS allowlist + HTTPS URL |
| CSRF 403 despite HTTPS | Token/session bug | Negative/positive CSRF tests |
| Another user reads unauthorized resource | Missing object authorization/caching | Tenant/ACL tests |
| Redirects to attacker host | Host header injection | Canonical host allowlist |
| Static assets unprotected | Bypassed security chain/CDN | Header owner/policy per host |

### 30.1. Three-Question Triage Workflow

1. **What did the client emit before the network?** HTTP URL, HTTPS URL, browser HSTS/preload/HTTPS-first state, which profile/build?
2. **What did public infrastructure handle?** HTTP 3xx/reject, HTTPS cert, STS on final HTTPS response, edge errors?
3. **Did the application interpret the request accurately?** Trusted external scheme, security chain, redirect/HSTS writer, authn/CSRF/session/authorization?

Never tweak one generic "HSTS" setting and assume all three layers are fixed.

## 31. Case Study: Invoices Sent via HTTP Links While Scanner Reports Green

### 31.1. Architecture

- `https://portal.example.com`: SPA UI served from CDN.
- `https://pay.example.com`: Spring MVC app with session login.
- `https://api.example.com`: Spring WebFlux API.
- `https://auth.example.com`: IdP/OIDC.
- Edge terminates TLS; internal HTTP backend has network isolation.
- Spring Security emits default STS on `pay.example.com` when the backend marks requests secure.

### 31.2. Symptoms

1. Scanner hits `https://pay.example.com/login` and sees one-year STS.
2. Invoice emails still contain `http://pay.example.com/invoice/42`.
3. QA browsers visited the site many times previously, so they auto-upgrade HTTP URLs to HTTPS.
4. A fresh browser profile on the test network lacking dynamic HSTS sends an HTTP GET before redirecting.
5. Real edge redirects are unencrypted; a lab AitM simulation shows the client can receive a forged HTTP response.
6. The team proposes fixing this by raising `max-age` to 2 years and adding `preload(true)`.
7. Some clients call `http://api.example.com` via a Java library.
8. Operations still runs HTTP-only `legacy.example.com`, so parent preload cannot be turned on carelessly.

### 31.3. Root Causes

- Longer `max-age` only extends **dynamic policy after learning**, never fixing a new client's first HTTP request.
- `preload(true)` only appends a token to the `pay` child's header; it **does not enroll** the domain or give the parent/other hosts static entries.
- QA browsers were already primed, introducing selection bias in testing.
- HTTP API base URLs expose plaintext traffic regardless of browser settings.
- Preloading the parent while `legacy` is HTTP-only risks outages, not a quick fix.

### 31.4. Priority-Ordered Remediation Plan

1. **Change email/SMS/QR/payment link generators to emit HTTPS**. Keep sensitive sessions/tokens out of query strings.
2. **Switch SPA/API SDK base URLs to HTTPS** with strict TLS hostname/cert verification.
3. Keep public HTTP :80 redirects/rejections for legacy links without serving private data over HTTP.
4. Enforce `Secure; HttpOnly; SameSite` session cookies and HTTPS-only login/callbacks.
5. Review HSTS ownership at the CDN/ingress instead of forcing writers on backend HTTP.
6. Use hostname-specific dynamic HSTS, verifying both fresh and primed browsers.
7. Evaluate `includeSubDomains`/preload **at the domain-owner level** only after legacy/TLS inventories are ready; do not rush.
8. Run positive/negative tests for CSRF, authorization, CORS, CSP, firewall, and CDN caching.
9. Monitor edge HTTP access logs on paths previously sent in links, logging only safe metadata.
10. Add HTTPS-URL checks into CI, content publishing, and email template reviews to prevent regressions.

### 31.5. Acceptance Evidence

| Invariant | Observation / Tool |
| --- | --- |
| New emails emit no HTTP links | Template tests / content review |
| Unprimed browser receives HTTPS link directly | Fresh profile + TLS logs |
| Old HTTP links redirect/reject without leaking tokens | Public edge GET test + HTTP logs |
| HTTPS cert hostname valid | Verifying TLS client |
| HTTPS STS policy accurate per host | Public response inspection |
| Primed browser auto-upgrades HTTP URLs | Primed profile + edge HTTP logs |
| Parent/child policies cause no legacy outage | Domain inventory / TLS test |
| Session cookies never sent over HTTP | Browser cookie / negative HTTP test |
| POST missing CSRF causes no side effects | App integration test + DB |
| Cross-tenant user cannot fetch invoice | Service ACL test |
| CDN cache leaks no private data | Two users/tenants through CDN |
| Reports never confuse headers with preload | Evidence by browser/build/source |

## 32. Operational Roadmap to Shrink the First-Visit Gap

### 32.1. Prioritize by Controllability

| Phase | Measure | Why Prioritize |
| --- | --- | --- |
| 0 | Inventory link sources, clients, and HTTP entry points | Locates real HTTP URL emitters |
| 1 | Direct HTTPS links, forms, and API base URLs | Needs no browser HSTS state |
| 2 | Stable TLS certs, renewal, and edge HTTPS | Every HTTPS connection must validate |
| 3 | Port 80 redirect/reject without serving secrets | Mitigates old links without claiming zero first-visit gap |
| 4 | `Secure`/`HttpOnly`/`SameSite` cookies, login/session policies | Limits credential/session exposure over HTTP |
| 5 | Dynamic HSTS rollout with short `max-age` first | Protects subsequent visits observably |
| 6 | Expand `max-age`/`includeSubDomains` post-inventory | Covers more hosts while managing outage risk |
| 7 | Evaluate preload/HTTPS-first for client population | Shrinks pre-first-visit gap |
| 8 | Test fresh + primed profiles and monitor | Prevents stale QA profiles from masking gaps |
| 9 | Incident/rollback, CDN errors, domain migration | Preserves both security and availability |

### 32.2. What Does max-age Rollout Mean for First Visits?

Raising `max-age` from 300 seconds to one year **does not** inform fresh browsers before their first visit. It only extends policy duration **after the browser receives STS over valid HTTPS**.

Similarly, `includeSubDomains` helps children once browsers learn the parent; you cannot broadcast dynamic parent policies to browsers that never visited the parent. Preload changes initial state **via static list distribution**, carrying its own criteria and release lag.

### 32.3. "Allowed to Remove" Does Not Mean Every Browser Dropped Preload

To remove HSTS preload, domain owners follow current hstspreload.org procedures and wait for browser updates; simply dropping the `preload` token or sending `max-age=0` does not make static entries disappear immediately. Never rely on preload removal as an emergency certificate-outage fix: **restore HTTPS first**.

## 33. Self-Practice Exercises

### Exercise 1 — Comparing Two Users

Alice's browser already learned HSTS from HTTPS `pay.example.com`. Bob uses a fresh profile opening `http://pay.example.com`. No preload or HTTPS-first applies.

**Question:** which request can traverse HTTP on the wire? Why cannot the app server's writer eliminate that risk?

**Answer:** Bob may send the initial HTTP request before redirecting; the app writer runs only when clients receive a valid HTTPS response and cannot fix an HTTP response altered upstream of the app.

### Exercise 2 — STS Header on HTTP

HTTP :80 server returns `308 Location: https://...` with `Strict-Transport-Security: max-age=31536000`.

**Question:** does the browser learn HSTS from this response right away?

**Answer:** No. Browsers ignore STS from HTTP. The HTTPS response after redirecting is the policy source.

### Exercise 3 — Is the Preload Token Enough?

`https://example.com` returns `max-age=63072000; includeSubDomains; preload`, unsubmitted.

**Question:** do fresh browsers definitely know the static entry?

**Answer:** Not yet. The header satisfies only part of the requirements; submission, approval, and browser list distribution are still needed. Visiting browsers still learn dynamic HSTS.

### Exercise 4 — HTTPS-First Causes Test Misinterpretation

A fresh browser profile auto-upgrades `http://example.com`, yet the checker says the domain is not preloaded.

**Question:** is that a contradiction?

**Hint:** Not necessarily. Browser HTTPS-first/enterprise policies or ancestor entries can upgrade independently; tests must isolate the source.

### Exercise 5 — Login Form and Cookies

A form renders over HTTP, its action is HTTPS, and session cookies are `Secure`.

**Question:** is this completely safe?

**Answer:** No. The initial HTTP HTML form can be altered in transit to steal credentials. Load the login document itself over HTTPS with TLS validation.

### Exercise 6 — HTTP POST Receiving 308

An SDK POSTs `Authorization: Bearer ...` to an HTTP endpoint, and the server returns 308 to HTTPS.

**Question:** was the credential protected?

**Answer:** No. The initial request already exposed the bearer token. Fix the SDK's base URL to HTTPS and disallow downgrades.

### Exercise 7 — Root and Child

`example.com` sets `includeSubDomains`, yet a browser never visited root and opens `http://api.example.com` directly.

**Question:** will the browser definitely upgrade pre-network?

**Answer:** Not via dynamic root policy, since it never learned the root. Child HSTS, preload, or HTTPS-first may still act independently.

### Exercise 8 — Broken Trusted Forwarding

Browser uses HTTPS to ingress, backend receives HTTP, and `request.isSecure=false`. A developer sets a custom matcher to always true.

**Question:** why does this still fail to fix the first-visit gap?

**Hint:** The writer may emit STS on HTTP responses ignored by browsers; fix proxy trust and HTTPS entry points, or move ownership to the edge.

### Exercise 9 — HSTS and CORS

SPA `https://portal.example.com` calls `https://api.example.com`; both fall under parent HSTS.

**Question:** can CORS be removed?

**Answer:** No. Different hostnames remain different origins; exact CORS policies are still required.

### Exercise 10 — CSRF

An authenticated session user sends a POST over HTTPS missing a CSRF token.

**Question:** does HSTS/preload make that POST valid?

**Answer:** No. The request must be rejected whenever CSRF tokens are required, causing zero side effects.

### Exercise 11 — Verifying First Contact

Propose a three-profile test suite: fresh, dynamic-HSTS-primed, and static-preloaded. For each, record pre-network request scheme, STS source, cert outcome, and edge port-80 logs.

**Hint:** A screenshot alone is insufficient; gather browser/version/hostname/network evidence.

### Exercise 12 — Preload Causes Legacy Outage

Parent `example.com` is preloaded with `includeSubDomains`; `legacy.example.com` speaks only HTTP.

**Question:** will emitting `max-age=0` on the child immediately resolve it?

**Answer:** No. The parent static entry keeps forcing HTTPS; restore TLS on `legacy`, then address domain architecture or planned removal.

### Exercise 13 — Server Error vs. Application Error

Browser connects to HTTPS ingress, yet CDN returns 502 before Spring Security runs, missing STS.

**Question:** is modifying `HstsHeaderWriter` enough?

**Answer:** No. The edge HSTS owner must cover edge-generated error responses per policy.

### Exercise 14 — Custom-Port URL

A browser knows HSTS for a host, and the user enters `http://pay.example.com:8080`. The backend serves HTTP on `:8080` and HTTPS on `:8443`.

**Question:** does HSTS automatically switch `:8080` to `:8443`?

**Answer:** No. Browsers keep non-80 ports, attempting HTTPS on `:8080` and failing TLS. Fix the URL or listeners.

## 34. First-Visit Protection Control Checklist

- [ ] All product-generated login, payment, email, and QR links use HTTPS directly at the source.
- [ ] API clients, mobile SDKs, and service clients enforce HTTPS base URLs and strict TLS validation.
- [ ] OAuth/OIDC redirect URIs, discovery endpoints, and callbacks use HTTPS per policy.
- [ ] Never place bearer, session, or CSRF tokens or passwords in URLs or query strings.
- [ ] HTTP endpoints never return login HTML, API secrets, or personal data.
- [ ] HTTP :80 redirects/rejections are tested without claiming they stop first-contact AitM.
- [ ] Credentialed POSTs/unsafe requests go straight to HTTPS without relying on 307/308.
- [ ] HTTPS listeners, cert chains, SANs, SNI, and TLS renewal work across public hosts.
- [ ] Clearly decided whether edge or app owns HTTP redirects and HSTS headers.
- [ ] HSTS is learned by browsers only from valid HTTPS responses; HTTP STS is never cited as evidence.
- [ ] `max-age` counts from browser receipt time, not server deploy time.
- [ ] Evaluated `includeSubDomains` and scenarios where browsers never visited the parent.
- [ ] Distinguished `www`, apex, siblings, deep children, and custom domains.
- [ ] Never confused the `preload` header directive with browser static list membership.
- [ ] HSTS preload proposed only after domain owners inventory HTTPS across all descendants.
- [ ] Browser HTTPS-first behavior recorded explicitly, never mislabeled as HSTS.
- [ ] Tests cover both a fresh browser profile (no dynamic HSTS) and a primed profile.
- [ ] Static preload browser tests run only on builds verified to contain the entry.
- [ ] Browser DevTools/internal redirects cross-checked against edge HTTP logs.
- [ ] Never used a production root domain casually to test HSTS state/preload changes.
- [ ] Never advised users to ignore HTTPS certificate errors.
- [ ] Tested HTTP URLs with custom ports per HSTS rules.
- [ ] Verified Servlet and WebFlux configs against pinned versions.
- [ ] `HttpSecurity.redirectToHttps`/`ServerHttpSecurity.redirectToHttps` cause no loops.
- [ ] Servlet `HstsHeaderWriter` emits STS only on secure requests under the default matcher.
- [ ] Never used `requestMatcher(request -> true)` to trick STS scanners over HTTP.
- [ ] Public edge strips/overwrites untrusted forwarded headers.
- [ ] Internal HTTP backend is not exposed directly to the Internet against architecture.
- [ ] Accounts, tenants, and hostnames validated at ingress and backend.
- [ ] Final public HTTPS responses carry right STS per hostname, including redirects, errors, and cache hits as needed.
- [ ] No duplicate/conflicting STS across CDN, gateway, and app.
- [ ] `Secure`/`HttpOnly`/`SameSite` cookies and session invalidation tested independently.
- [ ] CSRF token and side-effect checks remain active for unsafe cookie-session requests.
- [ ] CORS origin/method/headers/credentials allowlists accurate for SPA/API.
- [ ] CSP, output encoding, and HTML sanitization verified independently of HSTS.
- [ ] HTTP firewall blocks path-encoding bypasses; service enforces object authorization.
- [ ] CDN caching verified not to leak data across users or tenants.
- [ ] Logs never record credentials, cookies, access tokens, or personal data in URLs.
- [ ] PASS evidence records only what was truly observed on the exact browser/version/host.
- [ ] Plan exists to fix link sources and certs quickly rather than depending on preload removal.
- [ ] Incident response separates client-state gaps, proxy-scheme gaps, and TLS failures.

## 35. Self-Assessment Questions

**1. When does dynamic HSTS begin protecting connections?**  
Once a browser receives STS over a valid HTTPS response for the host or a covering ancestor and the policy remains active. It never retroactively protects the initial HTTP request sent before learning.

**2. With 308 to HTTPS on port 80, does a new browser still have a first-visit gap?**  
Yes, if the browser does not pre-upgrade URLs before hitting the network. The first HTTP redirect lacks TLS integrity and authentication.

**3. Does sending one-year STS on an HTTP response help browsers learn the policy?**  
No. Per RFC 6797, browsers ignore HSTS received over HTTP.

**4. Does a first-visit direct HTTPS link need HSTS pre-cached to get TLS confidentiality?**  
No. Using HTTPS directly with a valid TLS handshake and certificate already protects the active channel.

**5. Why does raising `max-age` from 1 day to 2 years fail to fix first contact?**  
Because `max-age` only extends dynamic retention **after** a browser receives valid HSTS; it cannot push state to fresh browsers.

**6. Does apex `includeSubDomains` help a brand-new visitor to a child who never visited root?**  
Not via dynamic parent HSTS when the browser never learned the parent; separate browser modes or preload may still apply.

**7. Does a `preload` header guarantee new browsers have a static preload entry?**  
No. Eligibility, submission, acceptance, and browser release distribution are all required.

**8. Does Chrome auto-upgrading an HTTP URL prove preload?**  
No; HTTPS-first, prior dynamic HSTS, ancestor policies, or enterprise settings could explain it.

**9. Does CSP `upgrade-insecure-requests` protect the initial HTTP request fetching HTML?**  
No. The browser needs the document/policy first; CSP is not an HTTPS trust anchor for the initial network fetch.

**10. Do `Secure` cookies solve the entire first-visit gap?**  
No. They keep cookies off HTTP, yet HTTP HTML/redirects remain vulnerable to tampering.

**11. Is POSTing a password to HTTP and following 308 safe?**  
No. The first request already exposed credentials before the redirect.

**12. Servlet app has `HstsHeaderWriter`, yet public HTTPS behind a proxy lacks STS—why?**  
Likely backend `request.isSecure=false`, disabled headers, bypassed chain, or edge header stripping. Check app/edge trust.

**13. Which HSTS classes does WebFlux use?**  
`StrictTransportSecurityServerHttpHeadersWriter` with `ServerHttpSecurity.headers(...).hsts(...)`.

**14. Does a `MockMvc` `secure(true)` test prove browser first visits are safe?**  
No. It mocks request metadata/header writers without testing network AitM, TLS, or browser state.

**15. Does HSTS merge portal and API subdomains into the same origin?**  
No. CORS still evaluates scheme/host/port and requires proper configuration.

**16. Does HTTPS replace CSRF and object authorization?**  
No. TLS/HSTS protects transport; CSRF checks unsafe-request intent and authorization checks principal/tenant/owner.

**17. How should you handle an HSTS host whose certificate expired?**  
Restore valid HTTPS/certificates. Never instruct users to disable validation or send `max-age=0` over HTTP.

**18. Which HTTPS port does `http://host:8080` become under HSTS?**  
Typically `https://host:8080`, never switching automatically to 8443.

**19. What is the difference between a first-visit gap and a proxy redirect loop?**  
A first-visit gap is missing client policy prior to the request; a proxy redirect loop is the backend misreading an external HTTPS scheme. They require different fixes.

**20. What are the complete acceptance criteria?**  
Direct HTTPS entry points, valid public TLS, HTTP redirect/reject, separated dynamic/static/browser-state checks, verified final headers, and dedicated tests for CSRF/CORS/CSP/sessions/authz/firewall.

## 36. Reference Sources and Example Limits

The resources below support verifying HSTS semantics, client first-contact gaps, and Spring Security APIs. **Code snippets are illustrative configs/tests not built or run against a specific project.** In production, verify against your Spring Security version, active browser policies, and real topology.

### 36.1. HSTS and Browsers

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS response syntax, Known HSTS Hosts, processing, domain matching, TLS/certificate requirements, and limits.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): first-visit gap, HTTPS-only acceptance, redirects, and dynamic policies.
- [U.S. Government HTTPS-Only Standard — HSTS](https://https.cio.gov/hsts/): why clients must see HSTS at least once and why apex redirects do not teach children directly.
- [HSTS Preload List Submission](https://hstspreload.org/): enrollment requirements, subdomain rules, and operational warnings.
- [HSTS Preload Removal](https://hstspreload.org/removal/): removal workflow and browser distribution lag.
- [MDN — Mixed Content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy).
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie).
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): redirect statuses and HTTP methods.

### 36.2. Spring Security and Infrastructure

- [Spring Security — Servlet HTTP and Redirect to HTTPS](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html): `HttpSecurity.redirectToHttps` and HSTS.
- [Spring Security — Reactive HTTP and Redirect to HTTPS](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html): `ServerHttpSecurity.redirectToHttps` and HSTS.
- [Spring Security — Servlet Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html).
- [Spring Security — Reactive Security Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html).
- [Spring Security — HstsHeaderWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html).
- [Spring Security — Reactive StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).

**Conclusion:** `Dynamic HSTS` cannot retroactively protect **the very first HTTP request** sent onto the wire by an unprimed browser; an unencrypted HTTP 301/308 remains exposed to tampering before the client reaches HTTPS. The strongest defense against first-visit exposure is **emitting HTTPS URLs at the source, verifying TLS/certs, marking cookies `Secure`, and locking down HTTP endpoints**, then using HSTS to keep browsers on HTTPS across future visits. **Preload** or **HTTPS-first/HTTPS-only** can upgrade before the first visit in supporting clients, provided you track browser state, hostname scope, and operational costs carefully. Spring Security Servlet/WebFlux handles **redirects and HSTS headers**, not pre-distributing policies to browsers before first contact. Complete assurance demands evidence from **fresh browser profiles, public HTTPS responses/edge logs, accurate trusted forwarding**, and undiminished CSRF, CORS, CSP, HTTP firewall, cookie/session, and object-level authorization controls.
