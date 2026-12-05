# Strict-Transport-Security and How Browsers Cache the Policy

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. This lesson focuses specifically on the **`Strict-Transport-Security` (HSTS) header**, **how browsers cache and enforce policies by hostname**, first-visit limitations, policy lifecycle/revocation, and how to verify behavior across **Servlet**, **Reactive WebFlux**, and **reverse proxy** architectures.

## 1. Opening Story: Why Does the Website Use HTTPS Without Any Visible HTTP Redirect?

A user visits an administration site via:

```text
https://accounts.example.com/login
```

The server returns a valid HTTPS response with the header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A day later, the user types:

```text
http://accounts.example.com/profile
```

The browser already knows HSTS for `accounts.example.com`. Instead of sending an HTTP request onto the network, it **rewrites the destination to HTTPS client-side before connecting**. In some browsers, the Network tool may display this step as an *internal redirect/upgrade*; that is not necessarily a `301`, `302`, `307`, or `308` status sent by the server.

This is the core distinction:

- **HTTP → HTTPS redirect:** the server/edge returns 3xx after receiving an HTTP request.
- **HSTS:** the browser has cached the policy and upgrades the request to HTTPS **before sending it onto the network**.
- **TLS:** the TLS endpoint actually encrypts the connection, and the browser verifies the certificate.
- **Spring Security:** can attach the HSTS header to responses per policy, yet **does not** perform TLS handshakes and **does not** manage the browser's HSTS cache.

When all three layers are designed properly, subsequent visits reduce the risk of accidentally transmitting plaintext HTTP. When misconfigured, HSTS can also make users **unable to reach** a subdomain that does not yet support HTTPS.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain `Strict-Transport-Security` syntax and the roles of `max-age`, `includeSubDomains`, and `preload`.
2. Model how browsers **receive, store, refresh, expire, inherit**, and clear HSTS policies by hostname.
3. Distinguish a hostname with its own HSTS policy from a hostname governed solely by a **parent domain's** HSTS policy.
4. Predict how HTTP URLs with port `80`, custom ports, and paths/queries are upgraded.
5. Recognize the **first-visit problem**, TLS certificate interactions, preload, and clients that do not support HSTS.
6. Configure HSTS in Servlet and Reactive, or at the edge/CDN, accounting for TLS termination and trusted forwarded headers.
7. Write tests distinguishing **header emitted** from **browser-cached and enforced** policy.
8. Diagnose missing HSTS, subdomains locked onto HTTPS, browsers behaving differently from curl, or `max-age=0` failing to restore access.
9. Evaluate HSTS alongside CSRF, CORS, CSP, session cookies, HTTPS redirects, and HTTP firewall without conflating them into a single mechanism.

## 2. Which Scenarios Does HSTS Protect Against?

A common threat is *protocol downgrade*: a user or initial link uses HTTP, and an on-path attacker eavesdrops, tampers with traffic, or intercepts the redirect to HTTPS.

Once a browser **knows HSTS**, it sends no HTTP requests to hostnames covered by the policy. This reduces exposure to:

- Leaking or tampering with requests/responses **over plaintext HTTP** after the policy has been learned.
- An on-path attacker intercepting a standard HTTP redirect response.
- Users continuing to use stale `http://` bookmarks for an HSTS-enabled host.
- Browsers allowing click-through bypasses on certificate errors for HSTS hosts, strengthening server authentication.

However, HSTS **does not** eliminate these risks:

| Threat | Does HSTS Replace Other Protections? | Additional Controls Needed |
| --- | --- | --- |
| First visit when browser does not know the policy | No | Direct HTTPS links, edge redirects, HTTPS-first/preload where appropriate |
| Expired certificate or mismatched hostname | No; HSTS generally makes this failure stricter | PKI/cert management, expiry monitoring, TLS validation |
| Cookie stolen via XSS in an HTTPS origin | No | Output encoding/sanitization, CSP, `HttpOnly` |
| CSRF POST using session cookie | No | CSRF tokens, `SameSite`, and authorization |
| Cross-tenant user reads data over HTTPS | No | Object-level authorization by tenant/ACL |
| HTTP backend behind TLS-terminating proxy | No | TLS/mTLS or trust/network controls on internal hops |
| CDN/cache serves user A's data to user B | No | `Cache-Control` and cache-key configuration |
| Overly broad CORS | No | Origin allowlist, credentials policy, authorization |
| Unusual URL path bypasses filters | No | HTTP firewall, consistent parsers and route matchers |
| Browser/profile lacks or has not cached HSTS | Cannot enforce cached policy | Clients using HTTPS directly and TLS validation |

**Accurate threat model:** HSTS reinforces choosing **HTTPS for future connections** in supporting user agents. It does not by itself prove that the first request is safe or that every hop inside the system is encrypted.

## 3. Four Mechanisms Easily Lumped Together

| Mechanism | Who Decides? | When Does It Take Effect? | Example |
| --- | --- | --- | --- |
| HTTPS/TLS | Browser/client and TLS endpoint | When opening a connection | Connecting to `https://accounts.example.com` with valid cert |
| HTTP→HTTPS redirect | HTTP server, reverse proxy, or Spring Security | **After receiving an HTTP request** | `308 Location: https://accounts.example.com/...` |
| HSTS | Host announces policy over HTTPS; **browser stores & enforces** | **Before future requests** | `Strict-Transport-Security: max-age=...` |
| Authentication/authorization | Spring Security + application | While handling requests at the server | Only Alice can view Alice's account details |

A site can have redirects **without HSTS**. Conversely, a browser that knows HSTS will not need HTTP redirects across repeat visits. Both still require an HTTPS listener and a valid certificate.

### 3.1. Two Problems at Two Moments in Time

```mermaid
sequenceDiagram
    participant B as Browser unaware of policy
    participant H as HTTP endpoint
    participant S as HTTPS endpoint
    Note over B,S: First visit (no preload/known policy)
    B->>H: GET http://accounts.example.com
    H-->>B: 301/308 Location: https://accounts.example.com
    B->>S: TLS handshake + HTTPS GET
    S-->>B: HTTPS response + Strict-Transport-Security
    Note over B: Store HSTS by hostname and duration
    Note over B,S: Subsequent visits while policy is valid
    B->>B: Upgrade http://... to https://... before network
    B->>S: TLS handshake + HTTPS GET
    S-->>B: HTTPS response; may refresh max-age
```

This illustrative sequence is not rigid across every browser; for instance, browsers with preload entries or HTTPS-first modes may avoid sending HTTP even on the first visit.

## 4. Strict-Transport-Security Syntax

A typical policy:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Three common components:

- **`max-age` — required:** number of seconds the browser remembers the policy from receipt of a valid HTTPS response.
- **`includeSubDomains` — optional:** extends enforcement to subdomains of the host emitting the header.
- **`preload` — optional, not a core RFC 6797 directive:** a signal tied to preload-list submission; it **does not** automatically place the host onto browser lists.

Examples of variations:

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=86400; includeSubDomains
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
Strict-Transport-Security: max-age=0
```

**These four lines are alternative examples**, not a recommendation to emit multiple headers with the same name on one response. In practice, designate **one owning component** to emit one clear value, avoiding duplicate or conflicting headers between edge and backend.

### 4.1. max-age Is Measured in Seconds, Not Days

Reference values:

| Configuration | Approximate Duration | When Used |
| --- | --- | --- |
| `max-age=0` | Instructs clearing the hostname's own policy | Revoking policy over valid HTTPS |
| `max-age=300` | 5 minutes | Planned probing on a test host |
| `max-age=86400` | 1 day | Short-lived rollout phase |
| `max-age=604800` | 7 days | Extended verification rollout |
| `max-age=2592000` | 30 days | Expanding stability window |
| `max-age=31536000` | 365 days | Common long-term policy |
| `max-age=63072000` | 730 days | Can fit current preload submission requirements |

These are **sample durations**, not a mandatory schedule or guarantee of current preload rules. Chosen durations depend on threat model, domain scope, certificate automation, and rollback plans.

### 4.2. Syntax and Parser Notes

- Header name and directives must be spelled accurately; `max-age` requires a valid numeric integer in seconds.
- `includeSubDomains` is a valueless directive.
- Never invent durations like `max-age=1year`.
- If a response carries multiple HSTS headers added by different layers, browser parsers apply specific precedence rules; **never rely on duplicate headers** to merge policies.
- Merely seeing `curl` print the header does not prove a browser will accept it unless delivered over valid HTTPS.

## 5. When Does a Browser Accept an HSTS Policy?

Core conditions in the HSTS model:

1. The browser connects to the hostname over **valid HTTPS**.
2. The browser **authenticates the TLS server** against its trust store and hostname verification.
3. The browser receives a syntactically valid `Strict-Transport-Security` header on that hostname's response.
4. The hostname fits the user agent's HSTS storage scope; RFC rules do not treat IP literals as Known HSTS Hosts the same way as DNS hostnames.
5. The browser stores/updates the policy with its expiration duration.

What is **insufficient** for browsers to trust the policy:

- An HSTS header on a plaintext HTTP response.
- A client passing `--insecure` to bypass certificate validation and claiming "the server enabled HSTS properly."
- An HSTS header sent by host A expecting it to create a standalone policy for an out-of-scope host B.
- A response containing `Location: https://...` without an actual HTTPS response carrying the policy.
- An endpoint marked secure in `MockMvc` without a real TLS endpoint.

### 5.1. Which Responses Can Carry HSTS?

HSTS is a **per-hostname response header**, not an HTML-only policy. Any valid HTTPS response—HTML, JSON, files, or 3xx/4xx/5xx—can carry the policy if the system emits it properly.

Example:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: application/json

{"status":"ok"}
```

The browser can cache HSTS from a valid HTTPS response on that hostname. This differs from CSP: CSP binds to document/response context, whereas HSTS governs **host/transport policy**.

### 5.2. HSTS on an HTTP Redirect Does Not Activate the Policy

```http
HTTP/1.1 308 Permanent Redirect
Location: https://accounts.example.com/
Strict-Transport-Security: max-age=31536000
```

If this response **arrives over HTTP**, browsers ignore that HSTS header for setting policy. The flow must be:

- HTTP endpoint redirects to HTTPS if redirects are part of the policy.
- **HTTPS response** from the actual hostname emits HSTS.
- Browser caches the policy from the HTTPS response after successful TLS validation.

Once the browser has cached the HSTS policy, it may not send HTTP requests or see the HTTP redirect at all.

## 6. What Does the Browser Store?

Picture an internal **policy table** in the user agent:

| Conceptual Field | Example Value | Meaning |
| --- | --- | --- |
| Hostname | `accounts.example.com` | Host announcing the policy |
| Recorded time | `t0` | When browser received valid HTTPS response |
| `max-age` | `31536000` seconds | Duration the policy is remembered |
| Expiration time | `t0 + max-age` | Expires if not refreshed |
| `includeSubDomains` | `true` or `false` | Whether it cascades to child hostnames |
| Policy source | Dynamic response or preload | Affects revocation/initialization |
| Parent policy | Optional | Host is governed by a parent domain policy |

This is a **conceptual model**, not the literal storage format or file path of Chrome, Firefox, or Safari. Each browser manages storage, syncing, profile isolation, and preload lists differently.

### 6.1. HSTS Is Not a Session Cookie

HSTS:

- Contains no session ID or principal.
- Grants no login session to the browser.
- Is not automatically cleared when the app logs out.
- Does not rely on the user holding an HSTS-specific cookie.
- Cannot be managed like an application session via `HttpSession.invalidate()`.

A `Secure` cookie restricts sending that cookie over HTTP; HSTS **upgrades the host's URL** before the browser sends a request. The two complement each other without replacing one another.

### 6.2. Scope of HSTS Storage

- Browsers store it by **hostname**, not by route such as `/login` or `/api/**`.
- Policies live within a browser profile or browsing partition; persistence and private-browsing rules depend on the browser.
- Never assume "clearing cookies clears HSTS" across all browsers/versions.
- Never assume two browsers or two profiles share dynamically learned policies.
- A user with an existing cached policy often experiences different behavior from a fresh profile.

This is why QA must test **policy-naive browsers** and **primed browsers** (already having received the policy) separately.

## 7. Policy Lifecycle: Learning, Refreshing, Expiring, and Clearing

```mermaid
stateDiagram-v2
    [*] --> Unknown: Browser has no policy
    Unknown --> Known: HTTPS HSTS response with positive max-age
    Known --> Known: New HTTPS HSTS response / refresh expiry
    Known --> Expired: Elapsed past duration without refresh
    Known --> Removed: HTTPS HSTS response with max-age=0
    Expired --> Unknown: No active dynamic policy remains
    Removed --> Unknown: No parent/preload policy applies
    Known --> ParentCovered: Host policy removed yet parent still enforces includeSubDomains
    ParentCovered --> ParentCovered: Parent policy remains active
```

This diagram shows a **dynamic HSTS policy**. Preload follows an independent distribution/removal lifecycle and cannot be treated like a dynamic entry that disappears immediately.

### 7.1. Receiving max-age the First Time

Suppose a browser visits `https://accounts.example.com` at `t0` and receives:

```http
Strict-Transport-Security: max-age=86400
```

The browser can remember the policy for about one day, until `t0 + 86400 seconds`, if no update arrives.

### 7.2. Receiving a New Policy Refreshes Expiration

Twelve hours later, the browser revisits over HTTPS and receives the same `max-age=86400`. The new expiration is computed from **the latest policy receipt**, not the first visit. Frequent visitors continuously extend HSTS retention.

Consequently, if a site keeps emitting long-lived HSTS on every HTTPS response, waiting briefly hoping browsers forget the policy will not work.

### 7.3. Reducing max-age

If operations lowers one year to one day and a browser visits HTTPS to receive the new policy, the dynamic policy expiration updates to the new value. However:

- Not every browser/user visits immediately after rollout.
- Browsers that have not revisited keep the old duration.
- Parent HSTS and preloads can keep enforcing HTTPS even when dynamic duration shrinks.

### 7.4. max-age=0

Sent over valid HTTPS:

```http
Strict-Transport-Security: max-age=0
```

instructs the browser to delete the **dynamic HSTS policy of the exact hostname emitting the header**. It does not remove policies imposed by a parent domain with `includeSubDomains`.

If the HTTPS endpoint has a broken certificate, HSTS-bound browsers may be unable to load the response carrying `max-age=0`—a classic **chicken-and-egg** incident-recovery trap.

## 8. includeSubDomains: Where Does a Parent Domain Policy Cascade?

Suppose `example.com` sends HSTS over HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A browser that cached the policy can enforce HTTPS for:

- `example.com`.
- `www.example.com`.
- `api.example.com`.
- `deep.api.example.com`.
- `staging.example.com`.

This happens **even if the child hostnames never emit HSTS themselves**.

```mermaid
flowchart TD
    ROOT["example.com\nHSTS + includeSubDomains"] --> WWW["www.example.com\nHTTPS required"]
    ROOT --> API["api.example.com\nHTTPS required"]
    ROOT --> STAGING["staging.example.com\nHTTPS required"]
    API --> DEEP["deep.api.example.com\nHTTPS required"]
    OTHER["other-example.com\ndifferent domain"] -. "Not in example.com tree" .-> ROOT
```

### 8.1. HSTS Policy Is a Hostname Constraint, Not a Wildcard Certificate

Enabling `includeSubDomains` **does not issue TLS certificates** for child hosts, configure servers, or alter DNS. Every impacted hostname must already be ready to serve valid HTTPS.

If `legacy.example.com` supports only HTTP, browsers holding the parent policy will attempt HTTPS to the child host. When TLS is unavailable, users may lose access to the legacy service.

### 8.2. Without includeSubDomains

If `example.com` sends:

```http
Strict-Transport-Security: max-age=31536000
```

`example.com`'s direct policy does not cover `api.example.com`. Child hosts require HTTPS only if **they themselves**, another **ancestor**, or a preload entry sets a policy.

### 8.3. A Child Host Cannot Clear a Parent Policy on Its Own

Scenario:

- `example.com` is cached by the browser with `includeSubDomains`.
- `legacy.example.com` sends `max-age=0` over HTTPS.

This clears `legacy.example.com`'s **own dynamic entry**, yet the host remains covered by `example.com`'s policy. True removal requires updating the parent policy and waiting out client caches/preloads.

### 8.4. A Child Host Can Have Its Own Policy

`api.example.com` may emit a different duration for itself. If the parent policy expires or drops subdomains, `api.example.com`'s own policy can persist and continue enforcing HTTPS for its remaining lifetime.

Thus "HSTS is gone once removed from the parent" is not automatically true across the entire hostname tree.

## 9. HSTS Applies by Host, Not by Path

HSTS **has no syntax** scoping it to `/login`, `/admin/**`, `/api/**`, or `/health`.

When `accounts.example.com` holds a valid HSTS policy, browsers enforce HTTPS across HTTP URIs on that hostname, not just the page that emitted the header:

```text
http://accounts.example.com/login
http://accounts.example.com/api/profile
http://accounts.example.com/assets/app.js
http://accounts.example.com/download/42
```

This is both an advantage and a deployment constraint:

- Advantage: reduces the chance an auxiliary route slips onto HTTP.
- Constraint: you cannot keep one HTTP URL working independently on the same hostname once browsers learn HSTS for that host.

**Spring Security filter chains still have their own matchers.** If an app emits HSTS on only one chain, browsers can learn the policy from any response carrying the header on that hostname and apply it to **every path on that host**. That is the difference between **where policy is emitted** and **client enforcement scope**.

### 9.1. Multiple Apps Sharing One Host Affect Each Other

If one gateway serves `https://example.com/appA` and `https://example.com/appB`, and appA emits HSTS, browsers enforce HTTPS for appB because they **share a hostname**. Never delegate HSTS ownership by team/path without hostname-level coordination.

## 10. Port 80 and Custom Ports: A Commonly Overlooked Lesson

Under HSTS URI upgrade rules:

- `http://accounts.example.com/profile` → `https://accounts.example.com/profile`.
- `http://accounts.example.com:80/profile` → `https://accounts.example.com:443/profile`.
- `http://accounts.example.com:8080/profile` → `https://accounts.example.com:8080/profile` per the rule preserving **non-80 ports**.

The last point is crucial: browsers **do not automatically map** `8080→8443` using Spring Security's `PortMapper`. HSTS is not a custom port-mapping table.

| URL User Opens | Conceptual HSTS Result | Operational Risk |
| --- | --- | --- |
| `http://app.example.com/a` | `https://app.example.com/a` | TLS must exist on default HTTPS port |
| `http://app.example.com:80/a` | `https://app.example.com:443/a` | Port 443 TLS listener must work |
| `http://app.example.com:8080/a` | `https://app.example.com:8080/a` | If 8080 only speaks HTTP, HTTPS handshake fails |
| `http://app.example.com:8443/a` | `https://app.example.com:8443/a` | If 8443 serves TLS, connection can succeed |
| `https://app.example.com/a` | Stays HTTPS, no upgrade needed | Normal TLS/cert validation still runs |

These transformations reflect HSTS URI rules rather than every browser UI quirk. Remember that **HSTS never rewrites arbitrary ports per server configuration**.

### 10.1. HSTS on localhost and IP Addresses

Never use `http://127.0.0.1:8080` or an IP literal to prove HSTS behavior for production DNS hostnames. HSTS keys policies by hostname; the RFC handles IP literals differently from DNS hosts. Browsers also apply special rules to localhost and dev environments.

To test HSTS meaningfully, use a dedicated test hostname with a valid certificate and clear DNS/host routing control. Avoid testing `includeSubDomains` on a production parent domain.

### 10.2. HSTS and PortMapper Are Separate Layers

- `PortMapper` in Spring Security Servlet helps the server build `Location` for HTTP→HTTPS redirects.
- HSTS is interpreted by the browser **before sending requests**, never consulting the backend's `PortMapper`.

When debugging `localhost:8080`/`localhost:8443`, test **server redirects and browser HSTS separately** rather than inferring one from the other.

## 11. HSTS Preload: Known Before the First Response

**Preload** lets browsers distribute a built-in list of hostnames requiring HTTPS even before a user's first visit. It partially solves the **first-visit gap** of dynamically learned HSTS.

Example header associated with preload submission:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

However:

1. Adding the `preload` directive **does not mean** browsers have added the hostname to the preload list.
2. Preload enrollment requires a separate submission meeting current requirements (certificates/TLS, redirects, duration, subdomains, etc.).
3. Browsers ship preload updates on release cycles; there is no instant rollout across all browsers and devices.
4. Removing a hostname from the preload list can take multiple browser releases and cannot be revoked instantly like dynamic `max-age=0`.
5. Paired with `includeSubDomains`, preloading a parent domain binds **many services operated by different teams**.

### 11.1. When Not to Preload?

- The domain has uninventoried or HTTP-only subdomains.
- Certificate issuance/renewal automation is not yet reliable.
- Hostnames move between environments frequently.
- No organizational owner or rollback runbook exists.
- The team only wants "a higher security scanner score" without understanding operational impact.

**Practical recommendation:** verify current preload policy and eligibility at <https://hstspreload.org/> and browser documentation rather than copying stale numbers blindly.

### 11.2. Do Dynamic HSTS and Preload Share the Same Flexibility?

No. Dynamic policies can be updated or cleared once a browser receives a valid HTTPS response. Preload ships inside browser builds, making rollback slower and more complex. Sending `max-age=0` on a website does not instantly clear packaged preload entries across browsers.

## 12. The First-Visit Problem and Mitigation Limits

An on-path attacker can attack the **very first HTTP visit** when a browser has not yet learned HSTS and the host lacks preload/HTTPS-first protection. The attacker can intercept or tamper with the HTTP redirect before the browser reaches HTTPS.

HSTS is highly effective after the policy is learned, yet must not be treated as proof that the initial visit is guaranteed safe.

### 12.1. Layered Risk Mitigation

- Point all links in emails, docs, mobile apps, and QR codes directly to `https://`.
- Use HTTPS for HTML form actions and API base URLs from the start.
- Configure edge HTTP listeners only to redirect/reject, never to serve private data.
- Mark session cookies `Secure` and avoid credentials/tokens over HTTP.
- Emit HSTS on valid HTTPS responses with an appropriate duration.
- Consider preload only if **every hostname/subdomain** qualifies and operations support it.
- Browser HTTPS-first/HTTPS-only modes are supplementary defenses, **not a substitute for server responsibilities**.

### 12.2. HSTS Does Not Prove a Certificate Is Valid

If a browser connects to an impersonating server presenting an untrusted or mismatched certificate, HSTS does not validate that certificate. The browser still checks the trust chain and hostname during the TLS handshake.

HSTS browsers generally disallow typical certificate-error bypass prompts. This defends against downgrades, **while amplifying availability impact** if operations lets a certificate expire or mismatch its hostname.

## 13. When Browsers Enforce HSTS: Internal Redirects and Certificate Errors

A browser with a cached policy may show "307 Internal Redirect" (or similar wording) when navigating to an HTTP URL. That is a **browser-internal label** for upgrading the URL locally, not necessarily an HTTP `307` packet crossing the wire.

### 13.1. Signals to Distinguish in DevTools

| Signal | Likely Cause | How to Verify |
| --- | --- | --- |
| Network shows internal redirect/upgrade with no remote HTTP response | Browser-internal HSTS or HTTPS-first | Inspect browser state/initiator and actual wire traffic |
| `301/308 Location: https://...` from port 80 | Server/edge redirect | Use an HTTP client without auto-follow and without HSTS |
| `302 Location: /login` | Authentication entry point | Inspect session and route; do not call it HSTS |
| Certificate error opening child host | Parent HSTS + broken child TLS/cert | Check parent `includeSubDomains` and child cert |
| `curl` sees HTTP 308, Chrome does not | Browser already knows HSTS | Test both clients with explicit state tracking |
| Client hitting `http://...:8080` fails TLS | HSTS preserved port 8080 | Review port rules and TLS listeners |

### 13.2. Do Not Treat "No 3xx Seen" as a Server Bug

When a browser upgrades pre-network, the edge **never receives** an HTTP request and therefore needs no redirect. To verify edge redirects for HSTS-naive clients, use a separate HTTP client or a fresh browser profile/test hostname.

### 13.3. HSTS Behavior Varies Across Browsers and Modes

User agents, versions, private browsing, preload lists, and enterprise policies differ. Always record exact client/version/profile state in test reports rather than claiming every browser shows identical DevTools entries.

## 14. Deciding Where to Enable HSTS in a Spring Architecture

Systems typically run browser → CDN/ingress → Spring Boot. HSTS can be emitted by:

- Spring Security Servlet/Reactive security headers.
- The TLS-terminating reverse proxy/ingress.
- The CDN serving HTML/static assets or proxied responses.
- Another HTTP server/runtime sitting in front of the app.

What matters is that **the final HTTPS response reaching the browser** carries a valid policy and layers do not emit conflicting headers.

```mermaid
flowchart LR
    B["Browser HSTS store"] <-->|"Public HTTPS"| E["CDN/Edge / TLS terminator"]
    E <-->|"Internal HTTP or HTTPS"| A["Spring Boot Servlet/WebFlux"]
    A --> SEC["Spring Security headers"]
    SEC --> APP["Handler/service"]
    E -. "Can emit HSTS at edge" .-> B
    A -. "Can emit HSTS if request seen as secure" .-> E
```

The dashed arrows represent **ownership options**, not a recommendation for both layers to emit HSTS uncoordinatedly.

### 14.1. When Spring Boot Terminates TLS Directly

Spring Boot's HTTP server receives HTTPS directly; the security chain normally sees requests as secure. Spring Security can emit HSTS via its header writer per policy.

### 14.2. When TLS Terminates at a Reverse Proxy

Browsers connect over HTTPS to the proxy, while the backend may receive plain HTTP from the proxy. Without restoring a trusted external scheme, Spring Security may **omit** HSTS because the internal request appears non-secure.

Two common designs:

**Edge owns HSTS:**
- Proxy/ingress adds HSTS on public HTTPS responses.
- Configuration covers edge-generated error responses if required by policy.
- Backend avoids emitting duplicate/conflicting policies.

**Spring Security owns HSTS:**
- Proxy sends trusted forwarding metadata for external scheme/host.
- Spring Framework/container resolves the external request accurately before security headers run.
- CDN/WAF-generated responses still require explicit coverage because they bypass Spring Security.

### 14.3. One Clear Owner per Responsibility

A minimal ownership table:

| Decision | Owner | Evidence |
| --- | --- | --- |
| Public certificates and HTTPS listener | Platform/edge or HTTP server | TLS client certificate verification |
| HSTS on public hostnames | Edge **or** application | Final HTTPS response |
| `includeSubDomains` and preload | DNS/domain owner + security | Subdomain inventory, rollout approval |
| Trusted forwarded headers | Edge + backend framework | Spoofing tests and HTTPS scheme tests |
| Session cookie attributes | Component emitting `Set-Cookie` | Browser network/cookie inspector |
| Authn/authz/CSRF | Spring Security + domain service | Integration tests, side-effect assertions |
| HTML CSP | Host serving HTML | Browser document CSP test |
| HTTP redirect | Designated edge/server/app | HTTP 3xx/`Location` without loops |

## 15. Servlet: HSTS Writer in Spring Security

In Servlet Spring Security 6.x and compatible versions, security headers are configured via `HttpSecurity.headers(...)`.

An illustrative configuration deliberately choosing **not to include subdomains**:

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class ServletHstsSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {
        return http
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .includeSubDomains(false)
                    .maxAgeInSeconds(31536000)
                )
            )
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

Verify classes/imports and configurer calls against your **pinned version**. The snippet applies when the app owns HSTS, not as a mandate to use one year in every environment.

### 15.1. Spring Security Defaults vs. Explicit Policies

With standard security header configuration, Spring Security Servlet generally enables HSTS on requests recognized as **secure**. A common default value is `max-age=31536000; includeSubDomains`; check your actual version and configuration rather than assuming defaults never vary.

Items to verify:

- Has a custom `SecurityFilterChain` bean altered defaults?
- Did anything call `headers(...).disable()` or turn off the HSTS writer?
- Does the backend recognize public HTTPS requests as secure?
- Do multiple chains cover different routes?
- Does the edge add, overwrite, or strip HSTS on final responses?

### 15.2. The HSTS Writer Does Not Enable TLS

The example above creates no certificates, opens no HTTPS ports, and redirects no HTTP clients. When Spring Boot terminates TLS directly, configure server SSL. Behind an edge, configure TLS at the edge and coordinate trusted forwarding/ownership.

### 15.3. Never Infer CSP from HSTS

HSTS protects transport for a hostname. If an app returns HTML with untrusted data, output encoding/sanitization and `Content-Security-Policy` are still required. `httpStrictTransportSecurity` does not replace `contentSecurityPolicy`.

## 16. Reactive WebFlux: Same Policy, Different API and Lifecycle

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Example retaining default security headers so the framework emits headers where applicable:

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebFluxSecurity
class ReactiveHstsSecurity {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .headers(withDefaults())
            .csrf(withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/login").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

This snippet **does not assume** every WebFlux release shares identical method names for tuning HSTS duration. To adjust `max-age` or `includeSubDomains` in Reactive, inspect `ServerHttpSecurity.HeaderSpec` and the HSTS spec API for your exact version, or let the edge emit the header under a unified policy.

### 16.1. Key Differences to Remember

| Aspect | Servlet | Reactive WebFlux |
| --- | --- | --- |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Security headers config | `http.headers(...)` | `http.headers(...)` with Reactive specs |
| HTTP request | `HttpServletRequest` | `ServerWebExchange` |
| Session | `HttpSession` | `WebSession` |
| Security context | `SecurityContextHolder` in Servlet integrations | `ReactiveSecurityContextHolder` via Reactor context |
| Forwarded integration | `ForwardedHeaderFilter`/container | `ForwardedHeaderTransformer`/runtime |
| HTTP security test | `MockMvc` | `WebTestClient` |
| TLS endpoint | Servlet container or edge | Reactive HTTP server or edge |

From the browser's standpoint, HSTS does not care whether the server uses Servlet or WebFlux: it cares about **hostname, HTTPS response, and valid header**.

### 16.2. Never Mix Servlet Classes into WebFlux

Do not copy `HttpSecurity` or `HttpServletRequest.isSecure()` into Reactive. Reactive request schemes live on `ServerWebExchange` after appropriate HTTP runtime/forwarded transformation. A mocked Reactive test with an HTTPS URI likewise proves nothing about real certificates.

## 17. HSTS at a Reverse Proxy: Nginx Example

When the edge owns HSTS, an illustrative configuration:

```nginx
# Educational example only. Do not deploy verbatim without checking topology.
server {
    listen 80;
    server_name accounts.example.com;
    return 308 https://accounts.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name accounts.example.com;

    ssl_certificate     /secure/path/fullchain.pem;
    ssl_certificate_key /secure/path/private-key.pem;

    # Intentionally omits subdomains during the initial phase.
    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host accounts.example.com;
        proxy_set_header X-Forwarded-Host accounts.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

**Explanation:**

- `listen 80` handles HTTP redirects; any HSTS header on HTTP is ignored by browsers anyway.
- `listen 443 ssl` serves public TLS; requires valid cert/keys and private-key protection.
- `add_header ... always` emits the header across response statuses, including Nginx-generated errors within scope. Verify actual Nginx `add_header` inheritance across server/location blocks.
- `max-age=86400` illustrates a staged duration, not a rigid rule.
- `includeSubDomains` is omitted pending child-host inventory.
- Backend `127.0.0.1:8080` is a single-host example; Kubernetes/mesh deployments need network policies/internal TLS.
- Edge must sanitize client forwarded metadata and block direct backend access.
- Adding HSTS at the edge does not replace Spring Security's authn/authorization/CSRF.

### 17.1. Watch Out for CDNs and WAFs

If a CDN terminates TLS in front of Nginx, browsers see the final response from the CDN. Headers can be added, stripped, or overwritten by the CDN. Identify **the true public-facing layer** emitting HSTS and inspect static HTML, APIs, redirects, and error pages.

Never run `curl` against the internal backend alone and conclude browsers receive HSTS.

## 18. Trusted Forwarded Headers: Precondition When the App Emits HSTS

When browsers speak HTTPS to the edge while the backend receives internal HTTP:

```mermaid
flowchart LR
    B["Browser"] -->|"Public HTTPS"| E["Reverse proxy TLS"]
    E -->|"HTTP :8080 + trusted metadata"| A["Spring Boot"]
    A --> SEC["Spring Security HSTS writer"]
    SEC --> E
    E -->|"HTTPS + HSTS (if emitted)"| B
```

Spring Security relies on the secure flag/scheme exposed by the framework/container. To convey the external scheme, proxies commonly pass:

```http
Forwarded: for=198.51.100.10;proto=https;host=accounts.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: accounts.example.com
X-Forwarded-Port: 443
```

**These are not authenticated headers.** If Internet clients can send `X-Forwarded-Proto`/`Forwarded` and the backend trusts them blindly, attackers can spoof scheme, host, and URLs.

### 18.1. Conditions Required Before Processing Forwarding

1. Edge **strips/overwrites** forwarded headers sent by untrusted clients.
2. Backend accepts requests only from trusted proxies via network ACLs, mTLS, or equivalent controls.
3. Multi-proxy chains agree on how `Forwarded`/`X-Forwarded-*` are appended/overwritten without trusting client-injected entries.
4. Hostnames are validated against an allowlist/canonical host policy to prevent Host-header poisoning.
5. Testing includes spoofing forwarded scheme/host from public clients.

### 18.2. Reference Spring Boot Configuration

```yaml
# Use only after establishing the trust boundary at the proxy.
server:
  forward-headers-strategy: framework
```

Servlet provides `ForwardedHeaderFilter`/container integration; WebFlux provides `ForwardedHeaderTransformer`/runtime integration. `framework` vs. `native` depends on your environment. Enabling them **does not make headers from the Internet trustworthy**.

### 18.3. Missing HSTS from Wrong Scheme and Redirect Loops

The same external-scheme bug causes two symptoms:

- Spring Security omits HSTS because it thinks the request is HTTP.
- The HTTPS redirect filter keeps bouncing the browser back to **the same HTTPS URL**, causing a loop.

Fix this by designating one redirect/HSTS owner and ensuring a trusted external scheme—**never** disable CSRF, CORS, or firewalls to mask symptoms.

## 19. HSTS Rollout: Increasing Duration Under Control

A good HSTS rollout is a **hostname management** decision, not merely an application pull request.

### 19.1. Preparation Phase

- Inventory all hostnames in scope, including CDNs, APIs, email-linked web apps, legacy hosts, staging, and custom tenant domains where applicable.
- Confirm valid HTTPS listeners and certificates on every host.
- Monitor renewal/expiry, SANs, hostname routing, SNI, and failover.
- Confirm where HSTS is emitted on final responses.
- Verify HTTP→HTTPS redirects/rejections so no sensitive data crosses HTTP.
- Identify who holds approval authority for `includeSubDomains`/preload on the parent domain.
- Design a rollback plan accounting for browser caching and preload.

### 19.2. Sample Gradual Ramp-Up

| Stage | Illustrative Header | Evidence Before Advancing |
| --- | --- | --- |
| Smoke test on dedicated host | `max-age=300` | Browser caches policy, zero TLS errors |
| Short-lived rollout | `max-age=86400` | Final responses/redirects/certs stable |
| Observation | `max-age=604800` | No unexpected child hosts impacted |
| Long-term | `max-age=31536000` | TLS/renewal operations meet criteria |
| Evaluate includeSubDomains | `max-age=31536000; includeSubDomains` | Full subdomain inventory and TLS verified |
| Evaluate preload | Header/submission per current criteria | Domain-level approval, operations/rollback ready |

Do not follow this table mechanically: organizations choose different policies. What matters is **evidence and ownership**, not fixed day counts.

### 19.3. What Does Realistic Rollback Look Like?

A rollback plan must answer:

- What `max-age` have browsers already cached?
- Is there an active parent-domain policy?
- Is the host preloaded?
- Is a valid HTTPS response available to deliver `max-age=0`?
- Will user browsers hit the updated response anytime soon?
- Can certificates/TLS be restored before altering policy?

**Never treat "just change the header to max-age=0" as a complete rollback plan.**

## 20. HSTS and Certificate Outages: The Right Recovery Order

An HSTS-enabled system becomes unreachable if a certificate expires, has the wrong SAN, or a subdomain lacks TLS. In HSTS-capable browsers, users generally cannot "click through" certificate errors as they might without HSTS.

### 20.1. What to Do

1. Identify the hostname and policy source: host-specific, parent `includeSubDomains`, preload, or combined.
2. Check the certificate chain, hostname/SAN, expiration, DNS, and SNI on the public TLS endpoint.
3. **Restore valid HTTPS first** so browsers can connect again.
4. If dynamic HSTS truly needs adjustment, emit the updated policy over valid HTTPS.
5. If governed by preload or a parent policy, plan separately for that scope.
6. Test with both an HSTS-primed browser profile and a fresh profile, never just `curl -k`.
7. Update renewal/rollout monitoring and regression tests.

### 20.2. What Not to Do

- Tell users to bypass TLS certificate checks.
- Disable certificate validation in mobile apps/SDKs.
- Send `max-age=0` over HTTP assuming browsers will honor it.
- Clear HSTS on a child hostname and declare the parent policy gone.
- Turn on a wildcard certificate/redirect without checking DNS scope and hostnames.
- Use a fresh profile without HSTS as proof that existing users' outage is over.

## 21. HSTS with Secure Cookies, Sessions, and Logout

Session cookies and HSTS intersect yet have distinct jobs:

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an idealized example; cookie names and attributes are governed by your Servlet container, Spring Session, `WebSession`, or edge.

- **`Secure`:** browsers send the cookie only over qualifying HTTPS; this is a cookie attribute, not HSTS.
- **`HttpOnly`:** normal JavaScript cannot read the cookie directly; XSS can still send same-origin requests carrying it.
- **`SameSite`:** constrains cookies in site contexts; not identical to same-origin/CORS.
- **HSTS:** browsers upgrade host URLs to HTTPS before sending requests; does not automatically mark cookies `Secure`.
- **Logout:** server invalidates the session; HSTS persists because it is a hostname policy.

### 21.1. Why Is Secure Still Necessary When HSTS Is Enabled?

- Browsers may not know HSTS on the first visit.
- Some clients do not enforce HSTS.
- Policies can expire, be absent in a fresh profile, or not apply to another hostname.
- `Secure` directly binds the cookie rather than relying on user-agent memory.

### 21.2. Session Fixation and CSRF Remain Independent

HSTS does not replace session rotation/fixation protection, CSRF token validation, or object authorization. An HTTPS POST carrying a session cookie can still be CSRF unless request intent is verified.

Servlet uses `HttpSession` and CSRF filters; WebFlux uses `WebSession` and `CsrfWebFilter`. Never infer from HSTS that those protections work.

## 22. HSTS, SameSite, and CORS in Cross-Origin SPAs

Suppose:

- SPA HTML: `https://portal.example.com`.
- API: `https://api.example.com`.
- API uses cookie sessions and CSRF tokens.

The two hostnames are **different origins**, even if same-site under scheme + registrable domain rules.

### 22.1. Which Host Does the HSTS Policy Cover?

If only `api.example.com` emits HSTS **without parent `includeSubDomains`**, browsers remember the policy for **api.example.com**, which **does not establish HSTS for portal.example.com**.

If `example.com` is cached with `includeSubDomains`, both portal and api inherit the parent policy.

Never expect HSTS on a JSON API to protect every frontend host in the system. HSTS is **per-hostname**, distinct from cookie `Domain` and HTML CSP.

### 22.2. CORS and Credentialed Fetch

```javascript
const response = await fetch(
  "https://api.example.com/api/profile",
  {
    credentials: "include"
  }
);
```

Browsers apply CORS to decide whether scripts from `portal` may read API responses. HSTS never creates `Access-Control-Allow-Origin`, grants read permission, or attaches credentials.

For state-changing requests:

- Call the HTTPS API URL directly.
- Include the CSRF token per cookie/session policy.
- Enforce authentication and object permissions on the server.
- Maintain an exact CORS origin allowlist without reflecting arbitrary origins.
- Preflight `OPTIONS` requests usually lack cookies and must pass before auth rejections.
- Cookie `SameSite`/`Secure`/Domain/Path and browser policies still apply.

### 22.3. HSTS Is Not a Universal Mixed-Content Fixer

If SPA HTML is HTTPS yet code calls `http://api.example.com`, browsers may block mixed content or handle it under separate rules. Never use HSTS as an excuse to leave HTTP URLs in frontend code. **Switch API base URLs to HTTPS** and test in a real browser.

## 23. HSTS and CSP: Host-Level Policy vs. Document-Level Policy

A single site may return:

```http
Strict-Transport-Security: max-age=31536000
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
```

Each header has its own role:

| Header | Purpose | Scope of Effect |
| --- | --- | --- |
| `Strict-Transport-Security` | Enforce HTTPS for known hostnames | Host and optional `includeSubDomains` |
| `Content-Security-Policy` | Restrict scripts/resources/frames | Policy bound to response/document context |
| `X-Frame-Options` | Prevent unauthorized iframe embedding | Protected page response |
| `X-Content-Type-Options` | Prevent MIME sniffing | Responses with bodies |
| `Cache-Control` | Control response storage and reuse | Browsers/proxies/caches handling response |

HSTS does not stop XSS in HTTPS HTML. CSP does not turn HTTP into TLS. With a CDN-hosted SPA, CSP must sit on **the actual HTML** served by the CDN/frontend host, while HSTS is managed per public hostname.

### 23.1. Does CSP upgrade-insecure-requests Replace HSTS?

No. CSP's `upgrade-insecure-requests` asks the browser to upgrade insecure subresources within the protected document, which is not equivalent to **persistent HSTS host policy** covering future navigations, subdomains, and strict certificate-error enforcement.

You can use both where appropriate without treating them as interchangeable versions of one policy.

## 24. HSTS Does Not Replace HTTP Firewall or Authorization

An HTTPS request upgraded via HSTS can still carry malformed URLs:

```text
https://api.example.com/accounts%2F42
https://api.example.com/accounts;foo=bar/42
https://api.example.com//accounts/42
```

TLS/HSTS does not normalize paths, check object ownership, or unify how proxies, containers, and controllers decode URLs.

- Servlet: `HttpFirewall`/`StrictHttpFirewall`.
- Reactive: `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall`.
- Route authorization: restricts endpoints by principal.
- Service authorization: checks tenant, owner, ACL, and exact state.
- Proxy: must align path rewriting/normalization without breaking matchers.

**Combined test:** browser uses HTTPS properly yet user B still cannot read user A's data, even via download endpoints or specially encoded paths.

## 25. Planning Tests Around Two Distinct Goals

Do not conflate "header present" assertions with "browser caches and enforces policy" assertions.

### Goal A — Verify the Server Emits HSTS Properly

Measure on HTTPS responses:

- Header is present.
- `max-age` and `includeSubDomains`/`preload` match policy.
- Hostname/certificate are valid.
- Header appears across critical responses, including static/error pages per ownership.
- Not stripped or replaced with conflicting values by CDN/proxy.
- HTTP responses are not relied upon by browsers to learn HSTS.

### Goal B — Verify the Browser Cached and Enforced It

- Use a test browser profile/hostname that has never learned HSTS.
- Visit the valid HTTPS endpoint and receive a short test policy duration.
- Navigate to `http://` on **the same hostname** and observe the browser upgrading to HTTPS **before sending an HTTP request**.
- Test child hosts when `includeSubDomains` is enabled and out-of-scope hosts for comparison.
- Wait for test expiration or send a valid `max-age=0` policy and observe the change (absent parent/preload).
- Never turn production domains into experiments altering real users' policies.

### 25.1. Levels of Evidence

| Level | Tool | Can Prove | Does Not Prove Alone |
| --- | --- | --- | --- |
| Unit/config test | Java config inspection | Intended HSTS writer wiring | Browser cached policy |
| Servlet integration | `MockMvc` | App adds HSTS on mock-secure request | TLS/certificate, proxy, browser |
| Reactive integration | `WebTestClient` | Reactive security headers on test request | Browser HSTS state, CDN |
| HTTP/TLS client | `curl`/OpenSSL | Headers and TLS validation on public hostname | Browser storage algorithm |
| Browser E2E | Chrome/Firefox/Safari test profile | Upgrade, subdomain scope, cert handling in that browser | Identical behavior in every other browser |
| Proxy/CDN E2E | Public network route | Final headers, redirects, scheme/host, edge errors | All business branches without fixtures |
| Audit/telemetry | Safe metrics/traces | Operational anomalies | Absence of vulnerabilities |

**Never mark PASS** for an unexecuted level merely because another level passed.

## 26. Servlet: Testing the HSTS Writer with MockMvc

Assumes `MockMvc` wired with Spring Security's filter chain and a `GET /health` route returning 200 or the expected response.

```java
@Test
void secureServletRequestContainsHsts() throws Exception {
    mvc.perform(get("/health")
            .secure(true))
        .andExpect(header().exists(
            "Strict-Transport-Security"))
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=")));
}
```

`containsString` is a Hamcrest matcher and requires the corresponding import.

### 26.1. Verifying Exact Policy

If HSTS is configured in the app with `maxAgeInSeconds(31536000)` and `includeSubDomains(false)`, you can assert:

- Header contains `max-age=31536000`.
- Header **does not** contain `includeSubDomains` if policy disables it.
- Response traverses the expected `SecurityFilterChain`.

Avoid brittle full-string parsing across version formatting differences; compare against real responses.

### 26.2. Testing an HTTP Request Is Not Proof of Browser HSTS Learning

```java
@Test
void insecureServletRequestIsNotARealHstsHandshake()
        throws Exception {
    mvc.perform(get("/health")
        .secure(false));
    // Browsers only accept HSTS over valid HTTPS.
    // If the app configures redirects, test status/Location separately.
}
```

This is a **mock request illustration**, not a complete test because it has no assertions. A real test must know the HTTP policy and assert status/headers accordingly.

### 26.3. Applications with Multiple Security Chains

If `/api/**` belongs to a bearer chain and `/ui/**` belongs to a browser/session chain, target the right route when testing HSTS. One chain does not automatically add headers to another chain's responses.

When **the edge** owns HSTS, backend `MockMvc` tests need not emit HSTS; verify the header on **public HTTPS responses** instead.

## 27. Reactive: Testing Headers with WebTestClient

`WebTestClient` suits WebFlux. Sample test pattern:

```java
@Test
void secureReactiveExchangeContainsHsts() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectHeader()
        .exists("Strict-Transport-Security");
}
```

Notes:

- With `WebTestClient` bound-to-application, the URI scheme may be simulated; no TLS handshake occurs.
- With bind-to-live-server, an HTTPS URI requires a real TLS server and proper client trust/certificate validation.
- If test setup fails to mark `ServerWebExchange` secure as expected, the HSTS writer may omit the header. Inspect `ServerHttpRequest` in the test harness.
- Never use `MockMvc` for WebFlux or assume `HttpServletRequest.isSecure()` exists in Reactive pipelines.
- Never treat `expectHeader().exists(...)` as proof that browsers cached the policy.

### 27.1. Comparing Both Stacks in Practice

For one host policy:

1. Servlet HTTPS mock request → HSTS writer when the app owns policy.
2. WebFlux HTTPS mock exchange → HSTS writer when the app owns policy.
3. HTTP mock request → redirect/reject per config; browsers will not learn HSTS from HTTP.
4. Public HTTPS request through edge → accurate header/certificate.
5. Primed browser → HTTP URL upgraded before network.

Results (4) and (5) are two evidence tiers **that cannot be replaced by** (1)/(2).

## 28. Observing Headers with curl Without Over-Concluding

Target only authorized test hosts and never pass real cookies, tokens, or passwords.

### 28.1. Inspect Real HTTPS Responses

```bash
curl -v -D - -o /dev/null \
  https://accounts.example.com/health
```

Check:

- TLS certificate and hostname verification succeed.
- `Strict-Transport-Security` is present on the HTTPS response.
- `max-age` and `includeSubDomains` match policy.
- Redirects/host/port match the public URL.
- Edge/CDN-handled responses, not just backend responses.

Never pass `-k`/`--insecure` when claiming **TLS verification PASS**.

### 28.2. Inspect Initial HTTP Responses

```bash
curl -sS -D - -o /dev/null \
  http://accounts.example.com/health
```

Expect either a 3xx redirect or HTTP rejection per architecture. Even if an HSTS header appears on an HTTP response, **never treat it as a valid source of browser policy**.

### 28.3. Follow a Bounded Redirect Chain

```bash
curl -sS -L --max-redirs 8 \
  -D - -o /dev/null \
  http://accounts.example.com/health
```

Use only harmless GETs. This reveals the HTTP→HTTPS redirect and final HTTPS response. It **does not simulate browser HSTS storage** unless a client with explicit HSTS support is enabled and configured.

### 28.4. Inspect TLS Certificates

```bash
openssl s_client \
  -connect accounts.example.com:443 \
  -servername accounts.example.com \
  -verify_return_error \
  -verify_hostname accounts.example.com
```

Flags vary by OpenSSL version and trust store; if unsupported, use a TLS client with full hostname verification. A lone handshake success does not automatically prove SAN/hostname validity.

### 28.5. Avoid Using HEAD as Sole Evidence

`curl -I` sends HEAD. Some apps/edges handle HEAD differently from GET. When verifying HSTS on an **HTML document** or specific response, use the corresponding valid method and route.

## 29. Designing Browser E2E Tests: One Test Host, Two Profile States

This is the core hands-on lab for "browsers caching the policy."

### 29.1. Required Environment

- An organization-controlled test hostname such as `hsts-lab.example.net`, never the production root domain.
- HTTPS endpoint with a valid certificate.
- HTTP endpoint with logs/telemetry to verify whether real HTTP requests arrive.
- HTTPS response emitting a short HSTS duration without `includeSubDomains` unless deliberately testing it.
- Two independent test browser profiles or automation controlling state cleanly.
- No real user sessions; test data only.

### 29.2. Scenario A — HSTS-Naive Browser

1. Confirm the test profile/hostname has no dynamic or preloaded HSTS.
2. Visit a harmless HTTP URL. Observe whether an HTTP request/redirect happens per browser/settings.
3. Visit the valid HTTPS endpoint and verify the response includes HSTS.
4. Record receipt time, `max-age`, and hostname.
5. Do not claim the browser cached it merely from seeing the header; proceed to the upgrade step.

### 29.3. Scenario B — HSTS-Primed Browser

1. In the same profile, type `http://hsts-lab.example.net/path`.
2. Observe the browser connecting via HTTPS without emitting an HTTP request onto the network (once the policy was accepted).
3. Cross-check DevTools with edge HTTP access logs.
4. Note whether the browser displays "Internal Redirect" or rewrites the scheme in the UI; presentation varies across browsers/versions.
5. Verify TLS/certificate remains valid at the HTTPS target.

### 29.4. Scenario C — Changing max-age

1. Serve an HTTPS response with a short duration on the test host.
2. Confirm the policy enforces HTTPS before expiration.
3. Change the header duration and visit HTTPS to pick up the update.
4. If testing `max-age=0`, ensure no parent HSTS or preload applies.
5. Verify the browser stops applying **the host's own dynamic policy** after receiving the clearing response.
6. Never tamper with production system clocks to force expiration; use a controlled test setup.

### 29.5. Scenario D — Safely Testing includeSubDomains

Only on an isolated test domain, for example:

```text
lab-hsts.example.net
a.lab-hsts.example.net
deep.a.lab-hsts.example.net
outside.example.net
```

Emit `includeSubDomains` from `lab-hsts.example.net` over valid HTTPS. Verify:

- Child host `a.lab-hsts.example.net` is forced onto HTTPS.
- Nested host `deep.a.lab-hsts.example.net` is forced onto HTTPS.
- Out-of-tree host `outside.example.net` is unaffected by this policy.
- Child host emitting `max-age=0` does not clear the parent policy.
- All child hosts have valid TLS/certs before enabling the policy.

## 30. Negative and Positive Test Matrix

| Test ID | Scenario | PASS Evidence |
| --- | --- | --- |
| H-01 | Valid HTTPS emits HSTS | Right header on public response |
| H-02 | HTTP response contains HSTS | Browser does not learn HSTS from HTTP response |
| H-03 | Browser lacks dynamic/preload policy | Initial step reflects right policy/client state |
| H-04 | Browser just received HSTS over HTTPS | Subsequent HTTP URL upgrades before network |
| H-05 | Browser receives refreshed HSTS on same host | Expiration refreshes per new `max-age` |
| H-06 | Browser receives `max-age=0` | Clears host dynamic policy if no parent/preload |
| H-07 | Parent has `includeSubDomains` | Subdomain forced onto HTTPS |
| H-08 | Subdomain `max-age=0`, parent active | Parent policy still governs subdomain |
| H-09 | Host outside policy tree | Unaffected by that parent's HSTS |
| H-10 | HTTP URL with port 80 | Upgrades to HTTPS port 443 |
| H-11 | HTTP URL with port 8080 | Preserves port 8080 on scheme upgrade |
| H-12 | Public HTTPS response via CDN | HSTS not stripped or altered against policy |
| H-13 | Edge generates 4xx/5xx | HSTS present when edge owns emission |
| H-14 | HTTPS behind TLS-terminating proxy | App/edge emits HSTS properly without loops |
| H-15 | Client spoofs `X-Forwarded-Proto` | Cannot alter scheme/host security decisions |
| H-16 | Expired/mismatched certificate | Browser rejects connection; never bypass validation to pass |
| H-17 | Parent `includeSubDomains` while child lacks TLS | Test catches gap before production rollout |
| H-18 | Fresh vs. primed browser profile | Results explained by policy state |
| H-19 | HTTPS cookie-session login | `Secure` and cookie attributes valid |
| H-20 | POST missing CSRF | Rejected, data unchanged despite valid HTTPS/HSTS |
| H-21 | Cross-tenant user hits HSTS-upgraded URL | Object authorization still denies |
| H-22 | Cross-origin SPA, CORS preflight | CORS right on HTTPS; HSTS never replaces origin allowlists |
| H-23 | SPA HTML from CDN | CSP on document, not only HSTS on API |
| H-24 | Encoded URL path | HTTP firewall/authorization cannot be bypassed |
| H-25 | Preload candidate | Meets current program criteria and domain owner approval |
| H-26 | Broken-cert recovery | Can restore valid HTTPS before updating dynamic policy |
| H-27 | HSTS on child host with its own policy | Parent/child expiration understood accurately |
| H-28 | Browser HTTP URL when primed | Distinguishes internal upgrade from server 3xx |

**You cannot run the whole matrix in one unit test suite.** Split tests across application, proxy/TLS, browser state, and business authorization layers.

## 31. Diagnosis: HSTS Appears in Responses Yet Browsers Still Send HTTP

Possible causes:

1. Header was only sent on an **HTTP response**, not valid HTTPS.
2. HTTPS has a certificate/hostname error so the browser rejects the policy.
3. The hostname being tested **differs from the hostname** that emitted HSTS.
4. Testing with an IP literal or dev localhost behaving differently from production DNS hostnames.
5. `max-age=0` or the policy already expired.
6. Browser is using a different profile, private mode, or a client lacking HSTS support.
7. Proxy/CDN modified the HSTS response so real browsers never received the policy.
8. Tests are reading HTTP logs from a **different client** without HSTS.
9. Enterprise policies, HTTPS-first mode, or preload lists alter observation behavior.

### 31.1. Systematic Verification

- Record exact public URL hostname, scheme, and port.
- Inspect the final HTTPS response using a client with certificate verification.
- Check header value and for duplicate headers.
- Inspect browser/profile/version and host/parent preload status.
- Issue a harmless HTTP request inside **the exact primed profile** and watch network traffic.
- Compare edge HTTP access logs with DevTools rather than relying only on the address bar.
- If unsure whether the browser learned it, test on a non-preloaded test hostname with a short duration to isolate the issue.

## 32. Diagnosis: Browser Enforces HTTPS Yet Server Fails to Serve It

| Symptom | Likely Cause | Priority Action |
| --- | --- | --- |
| HTTP-only subdomain suddenly unreachable | Parent `includeSubDomains` learned | Enable HTTPS on subdomain, review parent scope |
| Browser refuses certificate-error bypass | Host bound by HSTS | Fix certificate/chain/SAN/expiry first |
| Child sends `max-age=0` yet stays on HTTPS | Parent or preload active | Check policy source, not only child headers |
| `max-age=0` over HTTP ineffective | Browser ignores HSTS on HTTP | Deliver over valid HTTPS |
| One user forced to HTTPS, another is not | Differing HSTS state/profile or preload/version | Compare client/browser state |
| Port 8080 fails TLS after enabling HSTS | HSTS upgrades scheme while keeping port 8080 | Use the right public HTTPS URL/port |
| App has HTTPS yet production lacks HSTS | TLS termination, backend sees HTTP, or edge strips it | Assign owner and trusted scheme |
| HSTS missing on 502 | Gateway builds response without app | Configure edge error header policy |
| HTTPS redirect loop | Backend sees public HTTPS as HTTP | Trusted forwarding or edge redirect ownership |
| Removed from preload yet browser forces HTTPS | Preload propagation delay or dynamic parent | Plan rollout/rollback timeline |

### 32.1. Subdomain Incident Recovery Workflow

If `legacy.example.com` lacks HTTPS while browsers already cached parent HSTS:

1. Never instruct users to disable TLS/certificate validation.
2. Check whether parent `example.com` has `includeSubDomains`/preload.
3. Provision valid HTTPS/certificates for `legacy.example.com` or point traffic to an HTTPS-capable service.
4. Restore serving before altering policy so users can receive HTTPS responses again.
5. Only afterward evaluate updating parent HSTS and its impact on other hosts.
6. Write post-incident regression tests covering the full subdomain tree and certificate renewal.
7. Note that browser-cached HSTS can persist for days or months regardless of server config edits.

## 33. Case Study: Three Teams Sharing One Domain

### 33.1. System Description

An organization runs:

- `example.com`: landing page operated by the frontend team.
- `api.example.com`: Spring Security **Servlet** for customer data.
- `events.example.com`: Spring Security **WebFlux** for streams/APIs.
- `legacy.example.com`: legacy internal app currently on HTTP.
- `cdn.example.com`: static files behind a CDN.
- Public gateway terminates TLS; backends may receive internal HTTP.

The frontend team adds:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

to `example.com` HTTPS responses aiming "to score higher" on a scanner.

### 33.2. What Happens?

Once browsers receive the parent HSTS:

- Browsers force HTTPS across `example.com` and matching subdomains.
- `api.example.com` and `events.example.com` become subject to the policy even without actively deploying the header.
- `legacy.example.com` can become unreachable without valid TLS.
- The `preload` keyword does not automatically put the host on browser preload lists; however, if submitted/packaged, rollback becomes far harder.
- Servlet/WebFlux backends may still need a trusted forwarded scheme to emit HSTS or construct absolute redirects if the apps own those duties.

### 33.3. Corrective Design

1. Defer `includeSubDomains`/preload on the parent until every host is ready.
2. Manage HTTPS/redirects and HSTS carefully per individual hostname as appropriate.
3. Provision valid TLS for legacy or migrate it before enforcing domain-wide HTTPS.
4. Designate one domain-level owner to approve parent policies.
5. Emit HSTS at the edge or backend under clear rules so teams cannot alter headers ad hoc.
6. Monitor certificate expiry and HSTS headers across all hosts.
7. Test with both HSTS-primed and HSTS-naive browsers; never claim an incident is over from one `curl` check.

### 33.4. Acceptance Criteria

| Invariant | Evidence |
| --- | --- |
| Every hostname within HSTS scope serves valid HTTPS | TLS tests checking SAN/hostname |
| Browsers send no HTTP after learning HSTS | Browser E2E with primed profile |
| Parent policy breaks no unmigrated child hosts | Subdomain inventory and staging tests |
| APIs retain proper CSRF/authn/authz | Servlet/WebFlux integration and DB assertions |
| HSTS emitted by the designated layer | Edge response headers, error pages |
| No redirect loops behind TLS termination | HTTPS E2E trace |
| Cookies never leak over HTTP | Browser `Secure` cookie + harmless HTTP test |
| Feasible rollback plan | Parent/preload/dynamic policy analysis |

## 34. Hands-On Exercises

### Exercise 1 — Compute Retention Expiration

A browser receives `max-age=86400` at 09:00 Monday, then receives the same policy again at 21:00 Monday. Assuming no newer response arrives, when does the policy expire?

**Hint:** HSTS refreshes upon receiving a new valid policy, so the new expiration counts from 21:00, not 09:00.

### Exercise 2 — Parent and Child Domains

`example.com` sends HSTS `max-age=31536000; includeSubDomains`. Later `legacy.example.com` sends `max-age=0` over HTTPS. Why do browsers keep enforcing HTTPS for legacy?

**Hint:** A child host cannot clear a dynamic policy still enforced by an ancestor.

### Exercise 3 — Default and Custom Ports

Assume a browser already knows HSTS for `app.example.com`. Predict the upgraded URLs:

1. `http://app.example.com/a`.
2. `http://app.example.com:80/a`.
3. `http://app.example.com:8080/a`.
4. `http://app.example.com:8443/a`.

**Hint:** 80→443; non-80 ports are preserved.

### Exercise 4 — Header Over HTTP

A server emits `Strict-Transport-Security` only on a 308 response from `http://app.example.com`, omitting it on HTTPS. Will a fresh browser learn HSTS?

**Hint:** Policies over HTTP are untrusted. The header must come from a valid HTTPS response.

### Exercise 5 — HSTS and Spring Security

A Servlet service enables `httpStrictTransportSecurity` and a WebFlux service enables security headers. Both run behind an HTTPS proxy seeing only internal HTTP. Explain two fixes so browsers reliably receive HSTS.

**Hint:** Edge owns HSTS, or the apps receive a trusted external scheme; TLS/certs still belong to the proxy/runtime.

### Exercise 6 — Write a Stateful Test Plan

Design two browser profiles:

- Profile A has never visited the test hostname.
- Profile B has already received HSTS `max-age=300`.

Write expected behavior for HTTP navigation in each profile, then design a `max-age=0` test over HTTPS. Specify excluding preload and parent HSTS on the test domain.

### Exercise 7 — Testing a Certificate Outage

A site is HSTS-preloaded and its certificate expires. Why cannot you fix it merely by serving `max-age=0` over HTTP? What must be done first?

**Hint:** Restore valid TLS/certificates first; preload requires a separate removal process.

### Exercise 8 — HSTS and CSRF

A POST API under `https://api.example.com` has a one-year HSTS policy. An attacker still tries CSRF through the browser of a cookie-authenticated user. Does HSTS block CSRF?

**Hint:** No. HSTS protects transport; CSRF protects request intent and requires token/context controls.

## 35. Pre-Enable / Pre-Increase HSTS Checklist

- [ ] Identified exact hostnames emitting HSTS; not scoped to a single route.
- [ ] Valid HTTPS listeners and certificates exist for public hostnames.
- [ ] Never rely on HTTP responses for browsers to learn HSTS.
- [ ] Clear owners exist for HSTS, HTTP→HTTPS redirects, TLS certificates, and forwarded metadata.
- [ ] Team understands `max-age` is in seconds and refreshes upon receiving new valid policies.
- [ ] Tests cover both policy-naive and policy-primed browsers.
- [ ] Distinguished browser-internal upgrades from server-generated 3xx redirects.
- [ ] No duplicate/conflicting HSTS configs across CDN, edge, and Spring Security.
- [ ] Final HTTPS responses include the header across protected routes and statuses.
- [ ] Never enable `includeSubDomains` before inventorying all child hosts.
- [ ] Accounted for parent HSTS cascading to nested subdomains.
- [ ] Accounted for child `max-age=0` not clearing parent policies.
- [ ] Never treat the `preload` directive as proof of being preloaded.
- [ ] Preload submission occurs only with domain-level approval and a long-term plan.
- [ ] Understood `max-age=0` only works when received over valid HTTPS.
- [ ] Rollback plan accounts for browser cache state, parent policies, and preload lists.
- [ ] Audited certificate renewal/SAN/SNI/DNS and child-host TLS failure modes.
- [ ] Verified port 80→443 and non-standard port preservation rules under HSTS.
- [ ] Never used IP literals or localhost as representative proof for production DNS.
- [ ] Proxies strip/overwrite forwarded headers from untrusted clients.
- [ ] Backend is not publicly reachable over out-of-policy HTTP ports.
- [ ] No HTTPS redirect loops behind edge TLS termination.
- [ ] Session cookies carry appropriate `Secure`/`HttpOnly`/`SameSite` attributes.
- [ ] CSRF protection remains active on unsafe cookie-session requests.
- [ ] SPA CORS preflights run on the HTTPS API origin.
- [ ] CSP is verified on HTML documents on the right host.
- [ ] HTTP firewall and object authorization retain negative tests.
- [ ] Edge 4xx/5xx, caching, CORS/CSP, and cookies tested beyond application unit tests.
- [ ] Test evidence contains no private keys, passwords, session IDs, bearer/CSRF tokens, or real PII.
- [ ] Every PASS record documents environment, client versions, and observed evidence.

## 36. Self-Assessment Questions

**1. Does HSTS force an HTTP client to send an HTTP request before upgrading?**  
If the browser already knows the policy, it upgrades the scheme **before sending any request**. Without cached HSTS/preload, the first visit may still use HTTP and needs server-side redirect/reject.

**2. Is HSTS stored by `/login` path or by hostname?**  
By hostname. There is no HSTS directive scoped to `/login` alone.

**3. Does `max-age=31536000` mean the server stores a cookie for one year?**  
No. It is how long the browser remembers the transport policy, not a session cookie.

**4. Does receiving the same HSTS header again refresh its lifetime?**  
Yes. The duration resets from receipt of the new valid HTTPS response.

**5. Does `includeSubDomains` automatically provision HTTPS certificates for child hosts?**  
No. Child hosts still require valid DNS/TLS/certs.

**6. Does a child host sending `max-age=0` cancel a parent domain's HSTS?**  
No. Parent `includeSubDomains` still governs the child host.

**7. Does adding the `preload` keyword mean browsers already preload the host?**  
No. It must meet criteria and go through browser preload list submission.

**8. Does HSTS upgrade `http://host:8080` to `https://host:8443`?**  
Not under HSTS rules; ports other than 80 are normally preserved.

**9. Why do browsers disallow clicking through certificate errors on HSTS hosts?**  
HSTS demands strictly authenticated HTTPS channels to prevent downgrades or bypassing TLS failures.

**10. Can HSTS be cleared simply by logging out or deleting session cookies?**  
No. HSTS and sessions are separate state layers.

**11. Does Spring Security Servlet/WebFlux enforce HSTS inside the browser itself?**  
No. The framework can emit the header; the browser stores and enforces the policy.

**12. Why might a backend behind a TLS proxy omit HSTS?**  
It may see only internal HTTP without a trusted external scheme, while the HSTS writer emits only for secure requests.

**13. Does HSTS replace CSRF/CORS/CSP?**  
No. It addresses only transport scheme, not user permissions, POST intent, or script/frame controls.

**14. Does a `MockMvc.secure(true)` test prove browsers cached HSTS?**  
No. It merely mocks a secure request with no TLS handshake or browser state.

**15. What must be done first if parent HSTS triggers a certificate failure on a subdomain?**  
Restore valid TLS/certificates for the affected hostname before deciding on policy updates and rollback steps.

## 37. Reference and Cross-Check Sources

HSTS is standardized in RFCs and browser behavior can evolve across versions. When deploying, consult your **exact Spring Security/Spring Boot versions**, hostnames, TLS stacks, and browser policies rather than assuming uniform defaults.

### RFCs, Browsers, and Preload

- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797): syntax, host matching, max-age, includeSubDomains, and HTTPS URI upgrades.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): explains browser enforcement and caching of HSTS.
- [MDN — HTTP Strict Transport Security (HSTS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/HSTS): first-visit constraints and per-hostname behavior.
- [HSTS Preload List Submission](https://hstspreload.org/): current criteria, submission, and removal procedures.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP redirect semantics and 3xx statuses.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`.
- [MDN — Mixed Content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content): how browsers handle HTTP resources in HTTPS documents.

### Spring Security and Spring Framework

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS header writer and security headers.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive headers/HSTS.
- [Spring Security — Servlet Redirect to HTTPS](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html): HTTP redirects vs. HSTS.
- [Spring Security — Reactive Redirect to HTTPS](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): chains and filters.
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html): HTTPS listeners and certificates owned by runtime/edge.
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).

**Conclusion:** `Strict-Transport-Security` is not just another server redirect: it is a **transport policy cached by browsers per hostname, refreshed by `max-age`, optionally cascaded to subdomains, and forcing HTTP URLs onto HTTPS before requests leave the client**. That power brings operational responsibilities: inventorying domains, maintaining TLS/certificates, understanding preload/rollback, avoiding port-mapping misconceptions, and separating dynamic browser policies from Spring Security response headers. Only when you test **valid HTTPS responses**, **browser HSTS memory**, and **real proxy traffic**—while preserving CSRF, CORS, CSP, firewalls, sessions, and object authorization—does the system gain a verifiable HTTPS defense layer.
