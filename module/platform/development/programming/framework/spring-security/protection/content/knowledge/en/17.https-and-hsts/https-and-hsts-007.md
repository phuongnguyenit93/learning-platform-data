# max-age and Browser-Side Validity Duration

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses with Spring Security, covering HTTPS/HSTS, CSRF, CORS, security headers, CSP, HTTP firewall, and sessions, implemented on both Servlet and Reactive.  
> **Focus:** how browsers receive, recompute, store, expire, and delete `Strict-Transport-Security` policies per the `max-age` directive; edge cases from `includeSubDomains`, preload, certificate errors, reverse proxies, and stateful testing.

## 1. Why Understand "Validity Duration" Instead of Just Adding a Header?

Suppose an invoicing platform runs at `https://billing.example.com`. One day ago, an employee's browser received:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=604800
Content-Type: text/html; charset=utf-8
```

Today, that user types `http://billing.example.com/invoices`. The browser still goes straight to HTTPS, even though the engineering team just **deleted the HSTS config line on the server** and an HTTP endpoint has no redirect rule.

Why: HSTS was cached inside the user agent. **Omitting the header** is not equivalent to **revoking an active policy**. Browsers retain the entry until it expires relative to the last time a valid policy was received.

Conversely, operations believes it enabled HSTS for one year, yet a new customer's browser still sends an initial HTTP request. That customer had never received the policy over HTTPS, and the host lacks preload/HTTPS-first protection.

Both phenomena stem from **the exact same timing model**.

### Learning Objectives

After this lesson, learners will be able to:

1. Read `max-age` accurately (in **seconds**), including `0`, and distinguish **relative duration** from the expiration timestamp stored by browsers.
2. Calculate `t_expiry = t_received + max_age` across multiple responses, explaining why the policy extends via *sliding expiration*.
3. Distinguish **response lacking STS**, **new valid STS header**, **malformed header**, **`max-age=0`**, and **browser with no prior entry**.
4. Explain HSTS validity by hostname, parent/child policies, `includeSubDomains`, and preload.
5. Describe what changes after expiration: browsers may send HTTP on the next request if no other protection remains.
6. Configure HSTS lifetimes in Spring Security Servlet, Spring Security Reactive WebFlux, and reverse proxies without turning trusted forwarding into a spoofing hole.
7. Design tests simulating time, header tests, and browser-state tests without treating `MockMvc.secure(true)` as real TLS.
8. Plan rollouts and rollbacks accounting for policy propagation delays across browsers, without confusing HSTS with `Cache-Control`, session timeouts, or cookie expiry.

## 2. HSTS Is a Transport Constraint for Future Visits

HSTS (HTTP Strict Transport Security) is standardized by [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797). The server announces the policy via a response header **over a valid HTTPS connection**:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

If a supporting user agent accepts the header, it remembers that future requests to that hostname must use HTTPS, even when the user enters `http://...`. The browser upgrades **before sending any HTTP request onto the wire** while the host policy remains active.

HSTS **does not**:

- Provision TLS listeners, install certificates, or retroactively encrypt an already-sent HTTP request.
- Make a browser that has never visited the host know dynamic policies automatically.
- Create or refresh login sessions.
- Replace authentication, tenant/owner authorization, CSRF protection, or CORS.
- Prevent XSS in HTML; that requires output encoding, sanitization, and CSP.
- Automatically protect the internal HTTP hop between ingress and Spring Boot behind TLS termination.
- Force every HTTP library or mobile SDK to maintain a browser-like HSTS store.

**Key insight:** `max-age` governs **how long the browser treats a hostname as a Known HSTS Host**, not the lifetime of the current TLS connection.

### 2.1. Four Moments to Distinguish

| Moment | Event | Does It Mutate the HSTS Store? |
| --- | --- | --- |
| `t_request` | Browser sends HTTPS request | Not yet; awaiting response |
| `t_received` | Browser receives valid HSTS over trusted HTTPS | **Yes**: stores or updates policy |
| `t_expiry` | Expected policy expiration time | May stop applying if unrefreshed |
| `t_next_navigation` | User opens an HTTP URL again | Browser checks state **at this moment** |

A server deploying HSTS cannot push policies synchronously to all browsers; only browsers that receive valid responses update their dynamic HSTS stores.

## 3. max-age Syntax: Relative Seconds

Per RFC 6797 §6.1.1, `max-age` is a **required** directive in an STS header. Basic syntax is a non-negative integer of decimal digits.

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=86400
Strict-Transport-Security: max-age=31536000; includeSubDomains
Strict-Transport-Security: max-age=0
```

**These are four alternative examples**, not four headers to send simultaneously.

| Value | Equivalent Duration | Notes |
| --- | --- | --- |
| `0` | Deletes the hostname's own dynamic policy when validly received | Does not automatically delete parent/preload |
| `60` | 1 minute | Useful on a controlled test hostname |
| `300` | 5 minutes | Fits observing short lifecycles in a lab |
| `3600` | 1 hour | Not one hour from server config time |
| `86400` | 1 day | One candidate rollout step |
| `604800` | 7 days | Long enough to require a rollback plan |
| `2592000` | 30 days | Consider infrequent visitors |
| `31536000` | 365 days | Common default in Spring Security's HSTS writer |
| `63072000` | 730 days | Example long duration; preload has separate criteria |

`max-age=3600` **does not** mean "HSTS stays active from deploy time until one hour later." It means the user agent enforces the policy for one hour **from when it receives the HSTS header over valid HTTPS** (or refreshes it with a newer response).

### 3.1. Disallowed Expressions

```http
# INVALID examples; never use as real policies
Strict-Transport-Security: max-age=1year
Strict-Transport-Security: max-age=24h
Strict-Transport-Security: max-age=-1
Strict-Transport-Security: max-age=2027-01-01
```

The RFC permits `max-age` in integer seconds, not date-time strings or unit suffixes. `max-age=0` **is valid** and means delete the policy; negative numbers are invalid. Never pass Java's `Duration.toMillis()` directly into a writer expecting **seconds**.

### 3.2. Large Numbers Do Not Mean "Forever"

A huge `max-age` is not infinite. Browsers may enforce internal caps, overflow handling, or storage eviction; the RFC also discusses long-retention risks in §11.2. Never rely on giant integers to guarantee a policy never expires.

If the organization needs protection on the very first visit, evaluate preload and client HTTPS-first options instead of turning `max-age` into a "permanent flag" with no rollback plan.

## 4. Validity Time Formula

Conceptual model:

```text
t_expiry = t_received + max_age_seconds

isDynamicHstsActive(host, t_now)
    = (valid entry exists for host) AND (t_now < t_expiry)
```

Where:

- `t_received`: timestamp when the user agent **receives** a valid STS response, not when the server booted or built code.
- `max_age_seconds`: numeric value in the directive.
- `t_expiry`: expiration timestamp of the dynamic HSTS entry in the browser.
- `t_now`: timestamp when the user agent evaluates state before sending a request.

**Algorithm note:** this is a conceptual model for reasoning and testing, not instructions for poking Chrome/Firefox/Safari internal HSTS storage formats. Browsers may store timestamps in proprietary structures and apply specific caps, profiles, or clock rules.

### 4.1. First Expiration Calculation Example

A browser receives `max-age=86400` over HTTPS at **08:00 Monday**.

```text
Policy received: Monday 08:00
Duration:        86,400 seconds = 24 hours
Expires:         Tuesday 08:00 (unless refreshed)
```

If the user visits an HTTP URL on the same host at Monday 20:00, the browser upgrades to HTTPS immediately because the policy is still active.

If by Tuesday 09:00 the policy has expired and no other protection applies, the browser may send HTTP when the user opens `http://...`. The server should still enforce proper HTTP redirect/reject rules.

### 4.2. Validity Duration Is Not a TCP/TLS Session Timeout

A new TLS handshake does not refresh HSTS on its own. Expiration updates only when the user agent receives a valid STS response per its policy rules.

Conversely, a browser may open multiple TLS connections and HTTP/2/HTTP/3 requests to a hostname under one previously cached HSTS policy. HSTS is not per-socket.

## 5. Sliding Expiration: Every Valid HSTS Receipt Can Push Expiry Forward

The most commonly overlooked trait of `max-age`: **each time a browser receives a valid HSTS header, it can recompute the expiration from the new value and new receipt time**.

Example repeatedly receiving `max-age=86400`:

| Receipt | Receipt Time | Expiry After Receipt | Why |
| --- | --- | --- | --- |
| #1 | Monday 08:00 | Tuesday 08:00 | Initial 24-hour learning |
| #2 | Monday 20:00 | Tuesday 20:00 | Extended from 20:00 |
| #3 | Tuesday 12:00 | Wednesday 12:00 | Extended again from 12:00 |
| #4 | No STS header | Keeps Wednesday 12:00 | Omitted header does not self-delete |

```mermaid
timeline
    title HSTS max-age = 86400 (illustrative model)
    Monday 08:00 : Receive HSTS
                 : Expires Tuesday 08:00
    Monday 20:00 : Receive HSTS again
                 : Expiry shifts to Tuesday 20:00
    Tuesday 12:00 : Receive HSTS again
                  : Expiry shifts to Wednesday 12:00
    Wednesday 12:00 : No further refresh
                    : Dynamic policy expires
```

**Takeaway:** replacing a one-year header with **no header** does not make browsers immediately forget the policy. Browsers that visited and refreshed recently will keep upgrading to HTTPS for months.

### 5.1. Renewal Even When Server Config Never Changes

A user visits `https://billing.example.com` daily, and the server sends `max-age=31536000` on every valid HTTPS response. On each visit, expiry slides forward to **one year from that day**.

So when answering "how long has HSTS been active?", distinguish:

- **How long the server has emitted HSTS.**
- **Time elapsed since the browser last received STS.**
- **Remaining lifetime inside the HSTS store.**

These three durations are distinct.

### 5.2. Renewal Does Not Require Revisiting the Same URL/Path

Browsers key storage by hostname. If `GET /login` initially returns HSTS and later `GET /assets/app.css` on the same hostname returns HSTS, the host policy refreshes from the CSS response.

HSTS is not scoped by path or security role. Any valid HTTPS JSON, HTML, or file response carrying STS updates the policy for the whole hostname.

### 5.3. Cached CDN Responses Must Be Evaluated Client-Side

If a CDN serves a cached HTTPS response **and the final response received by the browser contains a valid HSTS header**, the browser processes the policy per user-agent rules. Never compute expiry from when the origin **generated** the cached item.

Verify whether the system **emits HSTS on final responses**, including edge-generated errors, cache hits, redirects, and static assets.

## 6. Missing Header Differs from max-age=0

This is a core operational distinction.

| New Response Over Valid HTTPS | Policy-Naive Browser | Browser With Existing Dynamic Entry |
| --- | --- | --- |
| `Strict-Transport-Security: max-age=3600` | Learns policy for 3600 seconds | Resets expiration to 3600 seconds from receipt |
| `Strict-Transport-Security: max-age=0` | Adds no entry | Deletes policy **of the header-emitting hostname** |
| **No** `Strict-Transport-Security` | Learns no policy | **Retains existing entry** until expiry |
| Invalid/missing `max-age` | Creates no entry per RFC | Does not update old entry with malformed data |
| STS on **HTTP** response | Ignores header | Does not use HTTP header to clear or refresh |
| STS on HTTPS with TLS/cert error | Distrusts new policy | Does not treat errored response as valid policy update |

**Never equate deleting the header from Nginx or Spring Security with emitting `max-age=0`.**

### 6.1. Example of Clearing Policy on the Exact Hostname

A browser has cached dynamic HSTS for `billing.example.com`. Emit over valid HTTPS:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=0
Cache-Control: no-store
```

Supporting browsers remove **that hostname's own dynamic policy** upon receiving and processing the response. However:

- The browser must **reach HTTPS successfully** to see the clearing directive.
- A parent `example.com` with `includeSubDomains` can still force `billing.example.com` onto HTTPS.
- Preload has a separate distribution/removal process; `max-age=0` does not guarantee clearing preloaded status.
- Browsers that never reconnect do not receive the clear command.
- Cached CDN/edge responses may omit the updated header; verify externally.

### 6.2. Why You Need a Time-Based Revocation Plan

Suppose operations wants to halt HSTS on a test host today and simply **removes the header**. Browsers that received `max-age=31536000` can keep enforcing it for nearly a year from their last refresh.

Actively sending `max-age=0` lets clients reaching valid HTTPS drop dynamic entries sooner. Still, you cannot "push" deletion to offline browsers. Changing server config does not synchronize HSTS state across every machine instantly.

## 7. Lowering max-age Does Not Start a Timer at Deploy Time

A service used to emit one year, now changed to one day:

```text
Old: Strict-Transport-Security: max-age=31536000
New: Strict-Transport-Security: max-age=86400
```

Two browsers:

- **Browser A** connects over HTTPS and receives the new header right after deploy: A's own dynamic policy expiration resets to 86400 seconds from **when A received it**.
- **Browser B** never visits the site: B keeps the expiration computed from the earlier one-year header until receiving an update or expiring.

**Never conclude "we lowered max-age to one day, so after one day every browser forgot it."** All you know is that the server began advertising a shorter duration.

### 7.1. Outcome Matrix on Policy Changes

| Server Change | Browser That Already Learned HSTS | New Browser |
| --- | --- | --- |
| One year → one month | Updates expiry only when receiving new HTTPS response | Learns one month on first HTTPS visit |
| One year → no STS | Keeps stored expiry, no refresh | Learns no dynamic HSTS |
| One year → `max-age=0` | Clears host policy on receiving new HTTPS response | Learns no policy |
| One year → two years | Extends to two years on receipt | Learns two years |
| `includeSubDomains` true → false | Parent entry updates **when browser receives it** | Reads current policy |
| Parent policy deleted | Unupdated browsers may still apply parent | New browsers see current state |

### 7.2. Consequences for Rollback

Altering a long-lived policy takes time because of clients that:

- Are offline.
- Use different browsers/profiles.
- Connect via apps/SDKs with separate HSTS storage.
- Inherit parent or preload policies.
- Cannot reach HTTPS due to certificate/DNS failures.

Plan rollback **before raising `max-age`**, never after an outage hits.

## 8. A State Model for Known HSTS Hosts

To reason about the system, model a dynamic entry conceptually as:

```text
HostPolicy {
  hostname: billing.example.com
  expiresAt: t_received + maxAgeSeconds
  includeSubDomains: true/false
  source: dynamic-hsts
}
```

This structure is a **conceptual model**, not an actual Chromium/Safari class.

```mermaid
stateDiagram-v2
    [*] --> Unknown : No dynamic HSTS yet
    Unknown --> Active : HTTPS + STS max-age>0
    Active --> Active : New valid HTTPS + STS (refresh/replace)
    Active --> Expired : Reached expiry without refresh
    Active --> Removed : HTTPS + STS max-age=0
    Expired --> Unknown : Expired entry evicted
    Removed --> Unknown : Host dynamic entry cleared
    Active --> Active : Response omits STS: keep old expiry
```

"Unknown" in the diagram **does not guarantee the browser will use HTTP**: parent `includeSubDomains`, preload, HTTPS-first, direct HTTPS navigation, or enterprise policies may still apply.

### 8.1. States Never to Confuse with HSTS

- Browser HTML/JavaScript cache (`Cache-Control`).
- Session cookie (`Max-Age` or `Expires` on cookies).
- TLS session resumption tickets.
- HTTP connection keep-alive.
- Service worker caches.
- Saved browser passwords.
- LocalStorage/IndexedDB.
- DNS TTL.
- OAuth access token expiry.

HSTS is **host transport state** with its own lifecycle. User logout does not clear HSTS; clearing HTTP cache or cookies does not guarantee HSTS is cleared across all browsers either.

## 9. Browsers Store Policy by Hostname, Not Origin/Path

A site includes:

```text
billing.example.com
api.billing.example.com
static.billing.example.com
legacy.example.com
```

If `billing.example.com` sends:

```http
Strict-Transport-Security: max-age=604800
```

browsers learn a dynamic policy for **billing.example.com**. They do not automatically create an entry for `api.billing.example.com` absent `includeSubDomains` or a policy from another hostname.

### 9.1. HSTS Is Not the Same as Origin

An origin consists of scheme, hostname, and port. HSTS policies are keyed by hostname, so:

- `https://billing.example.com:443` and `https://billing.example.com:8443` share the same hostname for HSTS purposes.
- When upgrading `http://billing.example.com`, browsers use the default HTTPS port; `http://billing.example.com:80` maps to 443.
- For HTTP URLs with a **non-80 port**, browsers preserve that port during scheme upgrade, e.g., `http://billing.example.com:8080` → `https://billing.example.com:8080`.
- HSTS **does not** consult Spring Security Servlet's `PortMapper` to map 8080→8443.

Practical port implication: an HSTS-primed browser cannot use `http://billing.example.com:8080` if port 8080 speaks only plaintext HTTP.

### 9.2. Do Not Test Dynamic HSTS Using IP Literals as Stand-Ins for DNS Hostnames

Under RFC 6797, IP literals are not treated as HSTS hosts the way DNS hostnames are. Browsers also apply special handling to localhost and dev setups. Use a test DNS hostname with valid HTTPS/certificates to verify production-like HSTS lifetimes.

### 9.3. HSTS Is Not Scoped by Path

If a browser receives STS from `https://billing.example.com/login`, it does not upgrade only `http://billing.example.com/login`—it upgrades other URLs on that host too, such as `/invoices`, `/assets`, and `/download`.

Hence `max-age` cannot be configured separately as "duration for login endpoint" vs. "duration for API POST" in the browser. All teams sharing a hostname must coordinate one policy.

## 10. includeSubDomains: One Parent Entry Can Govern an Entire Tree

Suppose root host `example.com` announces over HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Once browsers learn this policy, child hosts are also forced onto HTTPS while the parent entry stays active:

```mermaid
flowchart TD
    ROOT["example.com\nmax-age=31536000\nincludeSubDomains"] --> A["billing.example.com"]
    ROOT --> B["api.example.com"]
    ROOT --> C["legacy.example.com"]
    B --> D["v2.api.example.com"]
    OTHER["example.net"] -. "Outside tree" .- ROOT
```

**Key distinction:** `example.com`'s entry does not split into separate entries per subdomain. The browser checks hostnames at connection time against active parent policies.

### 10.1. Does Parent Expiry Revert All Children to HTTP?

Never assume that immediately:

- Child `billing.example.com` may **have learned its own** dynamic HSTS from its own responses.
- Another ancestor may still hold an active policy.
- One or more hosts may be preloaded.
- Browser HTTPS-first/HTTPS-only may upgrade URLs.
- Clients may already use HTTPS links directly.

Expiring the parent entry removes only **that entry's effect**; it does not delete independent child entries.

### 10.2. A Child `max-age=0` Header Does Not Clear the Parent

Suppose:

```text
example.com
  HSTS max-age=31536000; includeSubDomains (already cached by browser)

billing.example.com
  HSTS max-age=0 (just emitted over HTTPS)
```

The browser deletes **billing.example.com's own policy**, yet parent `example.com` still forces HTTPS on billing while the parent remains valid. Never declare "HSTS rollback complete" simply because a child returned `max-age=0`.

### 10.3. Parent Clearing Policy Does Not Clear Child Entries

The reverse holds too. `example.com` sends `max-age=0` over valid HTTPS. That deletes **example.com's** dynamic entry (including its `includeSubDomains` directive), yet **does not delete** dynamic HSTS entries learned independently by child hosts.

**Lifetime lesson:** track validity **per policy source** (host itself, ancestors, preload), not by reading a single header on the current URL.

## 11. Preload Is a "Pre-Known" Source with a Different Lifecycle

Some browsers ship or distribute built-in HSTS **preload** lists enforcing HTTPS **before the first visit**.

Typical header associated with enrollment:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Yet the `preload` directive **does not automatically enroll** a hostname. Requirements and submission follow [hstspreload.org](https://hstspreload.org/), which can evolve over time across browser ecosystems.

### 11.1. max-age=0 Affects Dynamic Entries, Not a "Delete Preload" Switch

When browsers enforce HTTPS via preload, receiving `max-age=0` from the server does not clear preloaded status. Understand all four sources:

| HSTS Source | How Acquired | How Updated |
| --- | --- | --- |
| **Dynamic** | Browser receives STS over valid HTTPS | Subsequent response updates `max-age`, `includeSubDomains`, or sets `0` |
| **Preload** | Browser receives list entry before user visits | Via submission/removal process and browser updates |
| **Parent dynamic** | Browser cached ancestor entry with `includeSubDomains` | Requires ancestor to deliver updated valid policy |
| **Parent preload** | Preloaded ancestor covers descendants | Depends on list/browser updates |

A domain having both a dynamic entry and a preload entry continues enforcing HTTPS even after its dynamic entry is deleted.

### 11.2. Why Does Preload Require Domain-Level Approval?

Preload plus `includeSubDomains` affects legacy, staging, and custom hosts across the organization's domain. If a child host lacks valid TLS, preloaded browsers reject connections and cannot fall back to HTTP.

Never enable `preload` merely to boost a security scanner score. Inventory DNS, TLS/certificate renewal, subdomain ownership, and rollback plans first.

## 12. Only Valid HTTPS Responses Change Dynamic HSTS State

Not every HTTP response containing `Strict-Transport-Security` is trusted by browsers.

| Input | Browser HSTS Behavior per RFC |
| --- | --- |
| Valid HTTPS response, zero TLS errors, valid STS syntax | Stores/updates/deletes per `max-age` |
| Plaintext HTTP response with STS | **Ignores** STS |
| HTTPS response with TLS/cert error | Not treated as a valid policy source |
| HTTPS response omitting STS | Keeps existing stored policy |
| HTTPS response with malformed STS | Ignores malformed STS |
| HTTPS response with multiple STS headers | RFC 6797 processes the first header; **never design around duplicates** |
| HTTPS response with unknown directive alongside valid ones | Ignores unknown directive per RFC; processes recognized directives |
| Browser has never seen STS/preload | Has no dynamic HSTS from that server |

### 12.1. Syntax Errors Can Silently Prevent Updates

```http
# NEVER emit these headers:
Strict-Transport-Security: max-age=1h
Strict-Transport-Security: includeSubDomains
Strict-Transport-Security: max-age=86400; max-age=31536000
```

- `1h` is not an integer count of seconds.
- Missing `max-age` yields no valid STS policy.
- Duplicate directives violate RFC syntax rules.

If the browser already cached an earlier policy, a malformed header **does not clear the entry**. QA might mistakenly believe the new policy deployed because the browser keeps upgrading URLs using the stale entry.

### 12.2. Avoid Duplicate Headers at Proxies

If Spring Security and a CDN both emit:

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

system intent is ambiguous. Although the RFC specifies taking the first STS header, proxies/clients can fold or alter header ordering. **One hostname must have one policy owner and one unified value on public responses.**

### 12.3. Never Use HTTP for Revocation

```http
HTTP/1.1 308 Permanent Redirect
Location: https://billing.example.com
Strict-Transport-Security: max-age=0
```

If sent **over HTTP**, browsers ignore `max-age=0`. Changing dynamic HSTS state requires a valid HTTPS response on the matching hostname.

## 13. "HSTS Expired" Does Not Equal "Client Definitely Sends HTTP"

A browser whose dynamic entry expired may still connect via HTTPS because:

- The starting URL was `https://`.
- Bookmarks, links, forms, or API base URLs use HTTPS.
- Browser HTTPS-first/HTTPS-only mode is active.
- The domain is preloaded.
- A parent `includeSubDomains` policy applies.
- An extension or enterprise policy governs navigation.
- The current page is HTTPS and same-origin asset URLs use relative paths.

Conversely, an HTTP library lacking an HSTS store will not auto-upgrade URLs merely because Spring Security emits a one-year header. For API clients, **configure HTTPS base URLs directly**.

### 13.1. HSTS Does Not Guarantee Connectivity

If HSTS upgrades a request to `https://billing.example.com` while the cert expired or the server only speaks HTTP, clients fail. Known HSTS Hosts enforce strict certificate checks without typical bypass prompts.

**Mandatory prerequisite before long-duration rollouts:** reliable TLS endpoints, automated certificate renewal, and HTTPS-capable failover.

## 14. Cache-Control max-age Is Completely Different from HSTS max-age

Two headers share the token `max-age` with entirely different meanings:

```http
Strict-Transport-Security: max-age=31536000
Cache-Control: private, max-age=60
```

| Property | HSTS `max-age` | `Cache-Control: max-age` |
| --- | --- | --- |
| What does it govern? | Host transport policy | Representation freshness lifetime |
| Primary consumer | HSTS-capable browser/user agent | HTTP caches per HTTP semantics |
| Keyed by | Hostname (+ subdomains if specified) | Response/cache key, request context |
| Starts counting | When UA receives valid STS | Per HTTP cache age model |
| Refreshed by HTTPS response? | Yes, if response carries valid STS | Separate caching rules |
| Clearing response cache clears HSTS? | Not guaranteed | Separate state stores |
| Meaning of `max-age=0` | Clears host's dynamic HSTS over valid HTTPS | Freshness lifetime of 0 |

Similarly, `Set-Cookie: SESSION=...; Max-Age=3600` governs **cookie lifetime**, not Known HSTS Hosts. A session may expire after 15 minutes while browsers enforce HTTPS for a full year.

### 14.1. Different from DNS TTL and TLS Session Lifetimes Too

DNS TTL can expire while HSTS remains active because matching uses the hostname. TLS session tickets can expire before HSTS. There is no reason to set these durations equal to each other.

## 15. Evaluating Real Browser Timing: Profiles, Clocks, and Environments

Browsers store dynamic HSTS, yet implementations and storage locations vary across Chromium, Firefox, Safari, and releases.

### 15.1. Factors Causing Divergent Observations

- Browser/profile previously visited the hostname.
- Private browsing mode and browser state-isolation rules.
- Browser version and preload list freshness.
- Parent domain HSTS unnoticed by the tester.
- Exact time the browser last received the header.
- System clock and user-agent expiry checks.
- Cached HTTPS responses served by a CDN after operations updated config.
- Independent HTTPS-first modes, extensions, or enterprise policies.

**Never rely on clearing cookies to claim HSTS is cleared.** Some browsers provide dedicated tools or UIs to inspect/clear transport-security state, which can change across versions.

### 15.2. Never Test by Changing Production User Clocks

`t_expiry = t_received + max-age` is easy to compute, yet never test it by shifting users' OS clocks. Altering clocks breaks certificate validation, token expiry, TLS, audit logs, and other services.

To test short expirations: use an **isolated hostname with a short `max-age`**, fresh profiles, and automation capable of resetting state cleanly. Never edit real users' HSTS stores manually and treat that as a server test.

## 16. Interaction with HTTP→HTTPS Redirects

Before a browser learns HSTS, a user might submit:

```http
GET /invoices HTTP/1.1
Host: billing.example.com
```

Server/edge returns:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://billing.example.com/invoices
```

The client follows the redirect, establishes TLS, and receives STS on the **HTTPS response**. On subsequent visits while the policy stays active, the browser skips the HTTP hop altogether.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTP edge
    participant T as HTTPS endpoint
    Note over B,T: Browser does not know policy yet
    B->>E: HTTP GET /invoices
    E-->>B: 308 Location HTTPS
    B->>T: HTTPS GET /invoices
    T-->>B: HTTPS 200 + STS max-age=86400
    Note over B: Computes relative expiry from header receipt
    Note over B,T: Browser holds active HSTS
    B->>B: User opens http://billing.example.com
    B->>B: Upgrades URL before network
    B->>T: HTTPS GET (no initial HTTP request sent)
    T-->>B: HTTPS 200 + STS max-age=86400
    Note over B: May refresh expiry by another 86400 seconds
```

### 16.1. HSTS First-Visit Gap

When a browser **does not yet know** HSTS/preload and a site exposes an HTTP URL, an on-path attacker can tamper with the HTTP response before HTTPS is established. Therefore:

- Form actions, API URLs, email links, and OAuth callbacks must use HTTPS **directly**.
- HTTP endpoints should only redirect/reject, never serve private data over HTTP.
- `Secure` cookies remain essential.
- HSTS defends **subsequent visits**; preload can cover before the first visit in supporting browsers.

### 16.2. HSTS Does Not Make Initial POSTs Safe

A POST carrying a password over HTTP is not protected retroactively if the server returns 307/308. Those statuses may cause the client to resend method/body over HTTPS, without erasing the initial plaintext exposure.

**Safe policy:** legitimate clients and browsers submit unsafe requests directly to HTTPS, while public HTTP edges reject or handle unsafe HTTP requests without executing side effects.

## 17. Configuration Responsibilities in Spring Security

Spring Security announces HSTS via **security headers**; Java has no API to "write into the browser's HSTS cache." Browsers process STS upon receiving valid HTTPS responses.

For **Servlet**:

- `HttpSecurity.headers(...)` provides the DSL.
- `HstsHeaderWriter` writes the header.
- By default the writer emits only when `ServletRequest.isSecure() == true`.
- Writer defaults are typically 1 year, `includeSubDomains=true`, `preload=false` per Javadoc.

For **Reactive WebFlux**:

- `ServerHttpSecurity.headers(...)` provides the Reactive DSL.
- `StrictTransportSecurityServerHttpHeadersWriter` writes STS.
- `maxAge(Duration)`, `includeSubdomains(...)`, `preload(...)` exist in supported Reactive configurations.
- Request security is inferred from the Reactive exchange after proper pipeline/framework integration.

Never call `HttpServletRequest.isSecure()` on `ServerWebExchange` or copy Servlet configurer styles into Reactive.

### 17.1. Version Check Before Using Examples

The code below illustrates **modern Spring Security DSLs** and should be checked against your pinned version. Some APIs/overloads changed across Spring Security 5.x, 6.x, and 7.x. **Browser `max-age` semantics under the RFC do not depend on which Java DSL emitted the header**, as long as the browser receives a valid policy.

## 18. Servlet: Setting max-age with HttpSecurity

Example Servlet application using a **one-day** policy for rollout testing (no preload, no subdomains):

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HstsAgeServletConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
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

When a request is recognized as HTTPS/secure and passes through this chain, responses can carry:

```http
Strict-Transport-Security: max-age=86400
```

**This is a test configuration, not a recommendation to hardcode 1 day in production.** For production, duration and subdomain scope must be approved by hostname/DNS/security owners.

### 18.1. The Writer Permits max-age=0

A plan to clear dynamic HSTS for the host itself can use:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .maxAgeInSeconds(0)
        .includeSubDomains(false)
        .preload(false)
    )
)
```

Crucial precondition: **public HTTPS responses must still be valid**. If the backend sees only HTTP from a TLS proxy, the default writer may **omit** STS, including `max-age=0`. Choose an owner and trusted external scheme before declaring rollback complete.

### 18.2. Large Durations: Seconds or Milliseconds?

The Servlet API is `maxAgeInSeconds(long)`. Safely convert `Duration` to seconds:

```java
long maxAgeSeconds = java.time.Duration
    .ofDays(30)
    .getSeconds();

if (maxAgeSeconds < 0) {
    throw new IllegalArgumentException("max-age must be non-negative");
}
// After validating policy and version:
hsts.maxAgeInSeconds(maxAgeSeconds);
```

`ofDays(30).getSeconds()` is 2,592,000; calling `toMillis()` would produce 2,592,000,000—1000 times larger than intended. For config-driven values, validate numeric type/bounds and reject accidentally inflated durations.

### 18.3. HSTS Does Not Belong to redirectToHttps

`HttpSecurity.redirectToHttps(...)` (Servlet 6.5+; previously `requiresChannel(...)`) handles **HTTP→HTTPS 3xx**. It does not configure `HstsHeaderWriter`'s `max-age`. Both can be used together once you designate clear **redirect** and **HSTS** owners to prevent loops and duplicate headers.

## 19. Reactive WebFlux: maxAge(Duration) Instead of Raw Seconds

Reactive uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `StrictTransportSecurityServerHttpHeadersWriter`. In modern WebFlux DSLs, duration takes a `java.time.Duration`.

```java
package example.security;

import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class HstsAgeReactiveConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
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

This snippet illustrates **only HSTS and authorization configuration**, not a complete login/CSRF setup for every app. In WebFlux, CSRF has its own defaults/mechanisms; never assume this snippet covers every business requirement.

### 19.1. Comparing Both Stacks at Duration Configuration

| Aspect | Servlet | Reactive WebFlux |
| --- | --- | --- |
| HTTP builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Writer | `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| Configure max-age | `maxAgeInSeconds(86400)` | `maxAge(Duration.ofDays(1))` |
| Include descendants | `includeSubDomains(false)` | `includeSubdomains(false)` |
| Actual header name | `Strict-Transport-Security` | `Strict-Transport-Security` |
| Base condition | Servlet `isSecure()` | Secure request on Reactive exchange |
| Integration test | `MockMvc` | `WebTestClient` |

Differences lie in **framework API types**, not browser HSTS semantics. An identical `max-age=86400` response is interpreted identically by user agents per the RFC regardless of Servlet vs. WebFlux.

### 19.2. Reactive Does Not Use Servlet RequestMatcher

WebFlux operates on `ServerWebExchange`, not `HttpServletRequest`. To scope policies by hostname, use appropriate Reactive matchers/chains or manage policies at the edge. Never plug Servlet's `HstsHeaderWriter` into `SecurityWebFilterChain`.

### 19.3. Never Turn Negative Durations into "Delete Policy"

In Java, validate `Duration` values read from config. Never use negative durations to mean "disable HSTS" or "clear state." `max-age=0` means **delete dynamic policy**, whereas **omitting STS** means leave existing cached policy untouched. Choose the intended business behavior.

Valid input example:

```java
Duration duration = Duration.ofHours(12);
if (duration.isNegative()) {
    throw new IllegalArgumentException("HSTS max-age must not be negative");
}
http.headers(headers -> headers
    .hsts(hsts -> hsts
        .maxAge(duration)
        .includeSubdomains(false)
    )
);
```

This is a **configuration fragment** inside a method taking `ServerHttpSecurity http`, requiring imports and a compatible version. For zero duration, verify the emitted header and test rollback on a public HTTPS endpoint.

## 20. TLS Termination: Why Server Config Is Right Yet Browsers Fail to Refresh

Common topology:

```mermaid
flowchart LR
    B["Browser\nPublic HTTPS :443"] -->|"Public TLS"| E["CDN / Ingress\nTLS termination"]
    E -->|"Internal HTTP :8080"| A["Spring Boot"]
    A --> W["HSTS writer\nchecks secure?"]
    W --> E
    E --> B
```

The browser **speaks HTTPS** to ingress, while Spring Boot sees `http://internal:8080`. The default Servlet writer emits STS only when `request.isSecure() == true`, and the Reactive writer applies a corresponding secure check. Without a trusted forwarded scheme, the app omits HSTS.

When browsers never receive a fresh STS, **old expirations continue ticking down**; the server deployed a long `max-age` without browsers actually refreshing.

### 20.1. Pick One Owner for HSTS

**Option A — Edge owns it:**

- CDN/ingress emits `Strict-Transport-Security` on final HTTPS responses.
- HSTS can also appear on edge-generated 4xx/5xx errors.
- Spring Security can disable HSTS individually to avoid duplicate/conflicting values.
- Easy to keep policy consistent across apps sharing one hostname.

**Option B — Spring Security owns it:**

- Proxy passes **trusted external scheme/host/port** to the backend.
- Framework/container resolves forwarded headers before security writers inspect the request.
- App emits STS on app-handled responses; edge-generated responses still require separate handling.
- Ensure no security chains or paths accidentally disable headers.

**Never force HSTS onto HTTP with an always-true matcher just to make unit tests show the header.** Browsers ignore STS on HTTP responses, and the underlying trust boundary bug remains unfixed.

### 20.2. Why Is Edge Ownership Ideal When Uniform max-age Is Required?

One hostname spanning multiple apps/paths:

```text
https://billing.example.com/          -> Frontend CDN
https://billing.example.com/api/**    -> Servlet backend
https://billing.example.com/stream/** -> WebFlux backend
https://billing.example.com/errors/** -> Edge error pages
```

If each app emits a different `max-age`, the browser updates its policy **according to whichever valid response arrived most recently**. Effective lifetime then expands or shrinks depending on which route the user hit—hard to debug and roll back.

Solution: **one owner for the entire hostname**, publishing the same duration and subdomain scope across policy-covered HTTPS responses.

## 21. Forwarded Headers: HSTS Timing Cannot Be Right If Scheme Is Spoofable

An ingress typically sends:

```http
Forwarded: for=198.51.100.25;proto=https;host=billing.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: billing.example.com
X-Forwarded-Port: 443
```

Yet these are merely **HTTP headers**. Never treat `X-Forwarded-Proto: https` as proof of TLS if Internet clients can supply or alter that header.

### 21.1. Four Trust Conditions That Must Be Enforced

1. The Internet-facing edge **strips/overwrites** forwarded headers coming from untrusted clients.
2. The app accepts connections only from trusted proxies via network ACLs/policies or appropriate mTLS.
3. Public hostnames are validated/allowlisted at the edge; never use raw `Host`/`X-Forwarded-Host` to build absolute URLs/redirects.
4. Every hop along CDN → load balancer → ingress → backend has clear rules for handling forwarded metadata.

Reference Spring Boot configuration:

```yaml
# Appropriate ONLY AFTER the edge sanitizes metadata.
server:
  forward-headers-strategy: framework
```

Servlet provides `ForwardedHeaderFilter`/container-native mechanisms; WebFlux provides `ForwardedHeaderTransformer`/runtime integration. `framework` does not prove the proxy is trustworthy on its own.

### 21.2. Never Use a Custom HSTS Matcher to Trust Raw Headers

```java
// DO NOT use as a security control if clients can inject the header.
request -> "https".equalsIgnoreCase(
    request.getHeader("X-Forwarded-Proto"))
```

An attacker can trigger the wrong branch, making the app treat an HTTP request as HTTPS, or induce redirect and cookie-attribute bugs. For HSTS, merely printing the header never turns plaintext HTTP into secure transport.

### 21.3. Setting the Right Lifetime Still Requires Preventing Redirect Loops

If browsers speak HTTPS to the edge while the backend thinks HTTP, a backend `redirectToHttps(...)` filter can keep returning `Location` pointing to the same URL. Because the browser never receives the expected final HTTPS response with STS, the policy never refreshes properly.

Debug in order: public TLS → edge redirect rules → backend external scheme → app chain → final HSTS response → browser store, rather than disabling CSRF/CORS or lowering security to mask loops.

## 22. HSTS Policy at Nginx/Ingress: Clear Rollout and Rollback

Example Nginx owning redirects and HSTS for `billing.example.com`. This is an **educational sample**, omitting full TLS hardening, access logging/redaction, backend authentication, rate limits, and network isolation.

```nginx
server {
    listen 80;
    server_name billing.example.com;
    return 308 https://billing.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name billing.example.com;

    ssl_certificate     /etc/ssl/private/billing-fullchain.pem;
    ssl_certificate_key /etc/ssl/private/billing-key.pem;

    # Start with a short duration only; omit includeSubDomains.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Edge owns HSTS; strip backend copy to avoid duplicates.
        proxy_hide_header Strict-Transport-Security;

        proxy_set_header Host billing.example.com;
        proxy_set_header X-Forwarded-Host billing.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

**Important assumptions:**

- Ports 80/443 serve the corresponding public hostname with properly managed real certificates.
- Backend `127.0.0.1:8080` illustrates a single machine; multi-node environments need network policies.
- Rules pin the canonical hostname rather than interpolating an unvalidated `Host`.
- `always` covers error responses in scope, though Nginx applies **`add_header` inheritance rules** inside `location`/nested blocks; verify real responses on every route.
- If the backend still generates HTTPS redirects from internal HTTP, fix redirect ownership/trusted forwarding.
- When rolling back with `max-age=0`, update only the **HTTPS server block**, not the HTTP 308 block.

### 22.1. Rollback Plan When Edge Previously Emitted One Year

Once users have cached one-year dynamic HSTS, changing config to:

```nginx
add_header Strict-Transport-Security "max-age=0" always;
```

helps only browsers **that revisit the HTTPS hostname and receive the updated response**. Browsers that do not revisit remain unchanged; parent/preload policies may still apply. Keep HTTPS working throughout revocation—never drop TLS first.

### 22.2. An Nginx Config Does Not Confirm Browsers Learned It

Test TLS connections and final responses with a certificate-verifying client. Then test a real browser profile to confirm upgrade behavior; inspecting Nginx files or deploy logs alone is insufficient.

## 23. Servlet Test Pattern: Emitted Header vs. Browser-Computed Lifetime

With `spring-security-test` and `MockMvc` wired to the `SecurityFilterChain`, verify the literal `max-age` returned for a mocked secure request.

```java
package example.security;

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
class ServletHstsAgeIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void secureHealthHasExpectedOneDayPolicy() throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security", "max-age=86400"));
    }

    @Test
    void insecureHealthDoesNotTeachBrowserHsts() throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
    }
}
```

**Test fixture assumptions:** the app exposes `GET /health` returning `200`, permitted via `permitAll`, with no redirect-to-HTTPS filter diverting HTTP requests onto another path. If your chain/app redirects or enforces auth, adjust status assertions to match contract and keep dedicated writer tests.

### 23.1. What This Test Proves

- For a Servlet request marked secure, the chain's HSTS writer emits a one-day duration header.
- For a mocked HTTP request, the default writer omits HSTS.
- Chain entry routes can be verified against `securityMatcher`/`permitAll`/headers config.

### 23.2. What This Test Does Not Prove

- Browsers are speaking HTTPS with real TLS.
- Certificates/hostnames are valid.
- Browsers cached the policy or refreshed expiry.
- The edge does not strip headers on live responses.
- Nginx/CDN error pages include HSTS.
- Expiration dates are computed accurately across browsers.
- Cookie-session POSTs still enforce CSRF and business authorization works.

### 23.3. Testing Value 0 Independently

In a **test context** configured with `maxAgeInSeconds(0)`, mocked HTTPS requests should return `max-age=0`. Merely asserting that header **does not prove** browsers received and deleted dynamic entries; run dedicated browser/E2E tests free of parent/preload interference.

### 23.4. Testing HstsHeaderWriter Directly

To isolate the writer from routing/controllers:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsWriterUnitTest {

    @Test
    void writesSecondsOnSecureRequest() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(300);
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        MockHttpServletResponse response =
            new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isEqualTo("max-age=300");
    }

    @Test
    void doesNotWriteOnInsecureRequestByDefault() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        MockHttpServletResponse response =
            new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

This unit-tests the writer class, not HTTP/TLS. Verify header formatting against your version if multiple writers or custom writers are used.

## 24. Testing Reactive: WebTestClient and Duration

With `WebTestClient` bound to the WebFlux application context and `SecurityWebFilterChain`:

```java
package example.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveHstsAgeIntegrationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void httpsResponseAdvertisesOneDayHsts() {
        webTestClient.get()
            .uri("https://api.example.com/health")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
            .valueEquals("Strict-Transport-Security", "max-age=86400");
    }
}
```

**Preconditions:** `GET /health` exists, returns 200, and `WebTestClient` handles the HTTPS URI as expected in your test setup; `HttpHeaders` and `assertThat` imports in the snippet are optional for extra assertions and can be omitted if unused. In real tests, verify the security chain runs rather than testing a router outside the chain.

### 24.1. Additional Tests Needed for Reactive

- `http://api.example.com/health` on an app-bound client: confirm HSTS is omitted when the exchange is HTTP, unless redirects alter flow.
- `https://api.example.com/health`: HSTS present when the app owns policy.
- `maxAge(Duration.ofSeconds(0))` in a test context: header `max-age=0` if writer supports it and request is secure.
- WebFlux security chain matchers, route handlers, and CORS/CSRF operate as designed.
- Separate proxy forwarding tests for external scheme and public HTTPS E2E tests.

### 24.2. WebTestClient Limits

With `bindToApplicationContext`, the HTTPS scheme can be **simulated metadata** with no TLS handshake. With `bindToServer`, the client must trust the certificate; never enable "trust-all" and claim TLS validation passed.

### 24.3. Do Not Measure Browser Expiry with Java Unit Tests

Spring Security **only generates the header**. It has no browser HSTS timer to unit-test. You can unit-test the integer seconds emitted and a standalone model of expiry math, yet **proving browsers cached and refreshed it** requires browser E2E tests.

## 25. Inspecting Final HTTPS Responses, Not Just Config Files

Illustrative commands use test hostnames or authorized hosts. Never pass real secrets, cookies, or tokens in HTTP tests.

### 25.1. Read Headers from Public HTTPS

```bash
curl -v -D - -o /dev/null \
  https://billing.example.com/health
```

Observe:

- Certificate validation passes and hostname matches SAN.
- STS header appears on the HTTPS response.
- `max-age` matches current policy.
- `includeSubDomains`/`preload` appear only when approved.
- No duplicate/conflicting STS from app and edge.
- Status/route matches what real clients receive.

Never use `-k`/`--insecure` in checks claiming valid TLS.

### 25.2. Observe HTTP Redirects Separately

```bash
curl -sS -D - -o /dev/null \
  http://billing.example.com/health
```

Goal: confirm public HTTP redirects or rejects per policy. Even if an HTTP response contains STS, browsers **will not learn HSTS** from it.

### 25.3. Follow a 3xx Chain with a Harmless GET

```bash
curl -sS -L --max-redirs 8 \
  -D - -o /dev/null \
  http://billing.example.com/health
```

A client without HSTS state sees the HTTP 3xx before HTTPS. An HSTS-primed browser upgrades pre-network and skips seeing that 3xx. Both behaviors are consistent.

### 25.4. Never Claim "curl Learned HSTS" by Default

Some `curl` builds support HSTS storage when explicitly configured via flags; standard `curl` invocations do not share a browser-like HSTS store. Always state exact tools, versions, flags, and state sources instead of assuming all `curl` calls upgrade URLs after seeing STS.

### 25.5. TLS Client and DNS

```bash
openssl s_client \
  -connect billing.example.com:443 \
  -servername billing.example.com \
  -verify_return_error \
  -verify_hostname billing.example.com
```

Helps investigate TLS/certificates; flags vary by OpenSSL version. Never treat `CONNECTED` as chain/hostname confirmation if verification was skipped. TLS tests **differ from** browser HSTS state tests.

## 26. Browser Lab: Proving Expiry and Refresh Step by Step

To genuinely test `max-age`, use a hostname **unaffected by preload or parent HSTS** with valid TLS. `hsts-age-lab.example.net` illustrates a team-controlled test host.

### 26.1. Preparation

- Use a dedicated test hostname without altering production root HSTS.
- Set up an HTTPS server with a valid certificate and an HTTP listener that only redirects/rejects.
- Enable logging at the HTTP edge to verify whether **real HTTP requests** arrive; never log credentials.
- Serve STS `max-age=300` on HTTPS responses from the test host.
- Start with a clean browser profile holding no dynamic HSTS, preload, or parent policy.
- Be able to switch the lab policy to `max-age=0` over valid HTTPS.
- Record browser type, version, profile, and response receipt timestamps.

### 26.2. Scenario A — First Policy Learning

1. In a clean profile, open `https://hsts-age-lab.example.net/health`.
2. Confirm valid certificate and response carrying `max-age=300`.
3. Record when the browser received the header as `t0`.
4. Enter `http://hsts-age-lab.example.net/health`.
5. Observe the browser upgrading to HTTPS **before making a public HTTP request**.
6. Cross-check against edge HTTP access logs rather than trusting the address bar alone.

**Valid conclusion:** that browser/profile accepted HSTS for the test hostname.

### 26.3. Scenario B — Refresh Upon Re-Receiving Header

1. After a short pause, say 2 minutes, revisit the HTTPS endpoint still emitting `max-age=300`.
2. Record the second receipt timestamp as `t1`.
3. New expected policy expiration is roughly `t1 + 300 seconds`, no longer `t0 + 300`.
4. Ensure the browser actually received the STS response rather than hitting an intermediate UI cache; verify network traffic/responses.
5. Past `t0 + 300` yet before `t1 + 300`, attempt a safe HTTP navigation.
6. If the browser still upgrades to HTTPS with no other HSTS source present, that supports **refresh**.

**Never** alter a user's system clock to "fast-forward time"; use a controlled test environment if needed.

### 26.4. Scenario C — Header Disappears

1. Browser received `max-age=300` over HTTPS at `t0`.
2. Server stops emitting HSTS on subsequent HTTPS responses (without sending `max-age=0`).
3. Before `t0+300`: browser still upgrades HTTP URLs because the old policy remains active.
4. After `t0+300` with no refresh and no parent/preload: dynamic policy expires; observe behavior against the HTTP test endpoint.
5. Document the difference between **absence** and **removal**.

### 26.5. Scenario D — max-age=0

1. Browser holds an active dynamic entry for the test host.
2. Server emits `Strict-Transport-Security: max-age=0` **over valid HTTPS**.
3. Browser visits HTTPS to receive the new header.
4. Absent parent/preload/HTTPS-first, verify the browser stops performing **dynamic HSTS upgrades from that entry**.
5. Never use an HTTP response carrying `max-age=0` as evidence of clearing.

### 26.6. Scenario E — Parent Policy

Only on a controlled test domain:

```text
lab.example.net         max-age=600; includeSubDomains
a.lab.example.net       max-age=0
outside.example.net     outside lab.example.net tree
```

Once the browser learns parent `lab.example.net`:

- HTTP URLs for `a.lab.example.net` still upgrade via parent.
- STS `max-age=0` from `a.lab.example.net` does not delete parent.
- `outside.example.net` is unaffected **by `lab.example.net`'s entry alone**.
- Once the parent entry expires with no child dynamic entry or preload, behavior can change; separate browser HTTPS-first from baseline behavior.

## 27. Complete Timeline Table for Hand Calculation

Consider hostname `portal.example.net`, no preload, no parent HSTS, consistent browser clock.

| Timestamp | HTTPS Response Received | Dynamic Expiry After Event | Immediate HTTP Navigation After |
| --- | --- | --- | --- |
| Monday 09:00 | `max-age=3600` | Monday 10:00 | Upgrades to HTTPS |
| Monday 09:30 | No STS | **Keeps 10:00** | Upgrades to HTTPS |
| Monday 09:40 | `max-age=7200` | Monday 11:40 | Upgrades to HTTPS |
| Monday 10:15 | `max-age=600` | Monday 10:25 | Upgrades to HTTPS |
| Monday 10:26 | No new response | Entry expired | May send HTTP |
| Monday 10:28 | `max-age=3600` over valid HTTPS | Monday 11:28 | Upgrades to HTTPS |
| Monday 10:30 | `max-age=0` over valid HTTPS | **Entry deleted** | Dynamic policy gone |
| Monday 10:31 | STS sent over HTTP | **Still none** | HTTP header creates no policy |

**How to read:** policies do not "start at deploy time," do not add durations together (`3600+7200`), and missing headers **do not** recalculate expiry. The lifetime is **replaced** based on the last valid STS receipt.

### 27.1. Modeling Pseudocode for Practice

```text
state = Map<hostname, {expiresAt, includeSubDomains}>

onHttpsResponse(hostname, sts, tlsValid, now):
    if not tlsValid or sts is missing/invalid:
        return  // No state change
    if sts.maxAgeSeconds == 0:
        state.remove(hostname)
        return
    state[hostname] = {
        expiresAt: now + sts.maxAgeSeconds,
        includeSubDomains: sts.includeSubDomains
    }

onNavigateToHttp(hostname, now):
    deleteExpiredEntries(now)
    if exactEntryActive(hostname, now)
       or matchingAncestorActiveWithIncludeSubDomains(hostname, now)
       or preloadApplies(hostname):
         upgradeToHttpsBeforeNetwork()
    else:
         proceedUnderOtherBrowserPolicies()
```

This is a **simplified model** omitting full IDNA normalization, browser internals, certificates, HTTPS-first, and all RFC edge cases. It is useful for reasoning about timing logic and checking mathematical examples.

## 28. Layered Test Matrix for max-age

| Test ID | Layer | Test Input | Expected Evidence |
| --- | --- | --- | --- |
| AGE-01 | Header syntax | `max-age=300` | Browser accepts valid policy over HTTPS |
| AGE-02 | Header syntax | `max-age=24h` | Does not learn/update from malformed value |
| AGE-03 | Header syntax | Missing `max-age` | Does not learn invalid STS |
| AGE-04 | Header syntax | Duplicate directives | Does not rely on malformed STS for updates |
| AGE-05 | Protocol | STS over HTTP | Browser ignores it |
| AGE-06 | TLS | STS over HTTPS with broken cert | Does not accept new policy |
| AGE-07 | Browser state | Fresh browser, HTTPS STS | Learns entry by host |
| AGE-08 | Browser state | Primed browser, HTTP URL | Upgrades before network |
| AGE-09 | Browser state | No new STS | Keeps prior expiry until expiration |
| AGE-10 | Browser state | Receives same `max-age` again | Extends from new receipt time |
| AGE-11 | Browser state | Receives shorter value | Replaces expiry with new duration on receipt |
| AGE-12 | Browser state | Receives longer value | Replaces expiry with new duration on receipt |
| AGE-13 | Browser state | HTTPS `max-age=0` | Clears host's dynamic entry |
| AGE-14 | Browser state | HTTP `max-age=0` | Does not clear entry |
| AGE-15 | Parent | Parent `includeSubDomains` active | Child upgrades to HTTPS |
| AGE-16 | Parent | Child `max-age=0` | Parent still enforces HTTPS |
| AGE-17 | Parent | Parent `max-age=0` | Child's own entry can persist |
| AGE-18 | Preload | Host on preload list | Dynamic `0` not treated as preload removal |
| AGE-19 | Port | HTTP host :80 | HTTPS host :443 |
| AGE-20 | Port | HTTP host :8080 | HTTPS host :8080 per HSTS |
| AGE-21 | Servlet | `maxAgeInSeconds(86400)` | Header has exact seconds |
| AGE-22 | Servlet | `secure(false)` | Default `HstsHeaderWriter` omits STS |
| AGE-23 | Reactive | `maxAge(Duration.ofDays(1))` | Header `max-age=86400` |
| AGE-24 | Reverse proxy | External HTTPS/internal HTTP | Browser receives STS per owner/trusted scheme |
| AGE-25 | Proxy spoof | Forged `X-Forwarded-Proto` | Cannot make app drop HTTPS policy |
| AGE-26 | CDN | Cache hit/edge error | Public header matches policy |
| AGE-27 | Browser profile | Fresh vs. primed profile | Differences explained by state |
| AGE-28 | Cookie/session | Logout | Dynamic HSTS not confused with session |
| AGE-29 | Security | HTTPS POST missing CSRF | No side effects |
| AGE-30 | Security | Cross-tenant user over HTTPS | Denied by object authorization |
| AGE-31 | SPA | Cross-origin CORS preflight and cookies | CORS/CSRF intact, not replaced by HSTS |
| AGE-32 | Recovery | Shortened duration or `0` | Browsers update when hitting HTTPS |
| AGE-33 | Recovery | Host HTTPS cert expired | HTTP fallback never treated as safe fix |
| AGE-34 | Rollout | Multiple CDN nodes emit different durations | Detects inconsistent policy |
| AGE-35 | Evidence | Only `curl -I` run | Never claim browsers cached/refreshed |
| AGE-36 | Browser | `Cache-Control` and STS differ in duration | Never confuse the two clocks |

You do not run everything in one framework. Header tests use Spring Security integration; browser HSTS state tests need a browser; certs/TLS and edge responses need external HTTPS tests; business invariants need DB/service assertions.

## 29. Symptom- and Lifetime-Based Diagnosis

| Symptom | Possible Cause | What to Measure |
| --- | --- | --- |
| Removed STS yet browser still forces HTTPS | Dynamic entry not expired | Last STS receipt, profile, parent/preload |
| Cut one year to one day yet users stay locked for months | Users never received new shorter header | Did HTTPS responses reach those browsers? |
| Chrome auto-upgrades URL while curl still sees HTTP 308 | Browser holds dynamic HSTS/preload | Browser state and client configuration |
| HSTS expires sooner than expected | Server emitted shorter duration, clock/profile differs | Final header, receipt time |
| HSTS never expires as expected | Browser keeps refreshing old header | Trace HTTPS responses, CDN config |
| `max-age=0` fails to clear | Sent over HTTP, broken cert, CDN cache, parent/preload | Public HTTPS headers and policy sources |
| `max-age=0` on subdomain has no effect | Parent `includeSubDomains` | Check ancestors |
| Child hosts forced onto HTTPS despite no STS | Parent/preload | DNS tree and parent policy |
| HSTS missing on edge 502 | Response skips app | Edge headers and `always` rules |
| Spring Security omits STS | `isSecure=false`, missing chain, disabled writer | Request scheme, chain, HSTS owner |
| Browser hits TLS error on :8080 | HSTS preserves custom port | Public URL and TLS listener |
| Browser "sees no" HTTP redirect | HSTS upgraded scheme pre-request | HTTP access logs vs. DevTools |
| HSTS on JSON yet missing on HTML | Different origin/owner/static CDN | Final response per hostname |
| Session expired yet HTTPS stays forced | HSTS differs from session TTL | Cookie vs. HSTS entry |
| Cache expired yet HTTPS stays forced | HSTS differs from `Cache-Control` | Header semantics |
| Only staging hits outage after parent HSTS | Staging host lacks valid TLS | Parent `includeSubDomains` and cert |
| HSTS returns after sending `0` | CDN/app still emits positive header on another route | Compare all HTTPS routes/hops |
| HSTS present yet POST suffers CSRF | Independent mechanisms | Tokens, cookies, authorization |
| HSTS present, user B reads file A | Missing object authorization/caching bug | Tenant/ACL and CDN cache key |

### 29.1. A 10-Step Investigation Workflow

1. Identify the **exact hostname** and public URL rather than inferring from internal backend URLs.
2. Record browser/version/profile, possible preload, and ancestor policies.
3. Read the **final HTTPS response** with TLS verification; note STS, status, host, and timestamp.
4. Check whether other routes/CDN nodes emit different durations or subdomain scopes.
5. Confirm HTTP responses (if any) only redirect/reject and are not used as an STS source.
6. Identify whether edge or Spring Security owns HSTS and check backend request scheme after trusted proxy handling.
7. Check whether the updated header is `max-age=0`, a shorter duration, or **deleted altogether**.
8. Cross-check expiry rules against when browsers actually received headers.
9. Inspect parent dynamic/preload entries whenever a host's own dynamic entry appears expired yet HTTPS persists.
10. Fix configuration and run regression tests for HTTPS/headers/browser, then cookies/CSRF/CORS/CSP/authorization.

## 30. Rollout: Choosing max-age by Risk and Reversibility

An HSTS policy should be governed by **hostname**, not just one backend PR.

### 30.1. Illustrative Ramp-Up Stages

| Stage | Suggested Header for Discussion | Criteria Before Increasing |
| --- | --- | --- |
| Lab | `max-age=300` | Browser refresh/expiry/`0` tests pass |
| Staging | `max-age=86400` | TLS/certs valid on all ingress nodes |
| Narrow production trial | `max-age=604800` | Final headers stable, no redirect loops |
| Longer production | `max-age=2592000` | Renewal monitoring and DNS changes stable |
| Long-term | `max-age=31536000` | Reliable certificate renewal and rollback |
| `includeSubDomains` | Approved duration + directive | All child hosts HTTPS-ready, DNS owner approves |
| Preload | Per requirements at hstspreload.org | Org approval and preload removal plan |

This is an **illustrative roadmap**, not a rigid mandate or guarantee of current preload eligibility. Each step depends on observed behavior, hostname scope, client ecosystem, and threat model.

### 30.2. Where to Emit STS with Multiple Backends?

An edge/CDN owning public TLS can emit STS consistently across the entire hostname, including static assets and edge-generated errors. If an app terminates TLS directly and owns the entire host, Spring Security's writer fits well. In either case, avoid multiple sources emitting different durations because browsers refresh from whichever valid response arrived last.

### 30.3. Never Rely on Long max-age to Replace Monitoring

Sliding renewals never fix broken server TLS. Automate certificate renewal, monitor expiry/SAN/SNI, alert if STS disappears from public HTTPS responses, and test after every CDN/proxy change.

## 31. Rollback: Three Scenarios with Different Outcomes

### 31.1. Case 1 — Simply Shortening Duration from Large to Small

Publish `max-age=86400` instead of one year. Browsers **that receive** the new header recompute expiry; browsers that do not keep their old schedule.

**Required plan:** communicate propagation lag, keep HTTPS online, and monitor final CDN/edge responses so valid visits pick up the updated header.

### 31.2. Case 2 — Removing the Host's Dynamic Policy

Emit `max-age=0` over valid HTTPS, keeping certificates and host routing healthy long enough for clients to receive the update. Afterward you may run HTTPS without HSTS per policy—though **never** downgrade sensitive data back to HTTP.

### 31.3. Case 3 — Host Still Bound by Parent or Preload

Child `max-age=0` does not cancel parent `includeSubDomains`. Dynamic `0` does not remove browser-distributed preload entries. Rollback requires analyzing the domain tree, ancestor policies, preload removal steps, and browser update lag.

### 31.4. When the HTTPS Certificate Is Already Broken

HSTS-bound browsers may refuse TLS-error bypasses. To deliver `max-age=0` over HTTPS, you must first **restore valid HTTPS/certificates**. Never send clearing commands over HTTP hoping browsers trust them. Some incidents force restoring certificates/networking before any policy change can reach clients.

## 32. Case Study: Cutting max-age Yet Old Browsers Stay Locked onto HTTPS

### 32.1. Architecture

- `https://portal.example.com`: UI receiving HSTS from CDN.
- `https://api.example.com`: Servlet API with `HstsHeaderWriter`.
- `https://stream.example.com`: Reactive WebFlux API.
- Gateway accepts HTTPS 443 and forwards internal HTTP to services.
- `example.com` can emit HSTS with `includeSubDomains`.
- A legacy app `legacy.example.com` is preparing DNS/TLS changes.

The platform team raises parent `max-age` to one year. Soon after discovering an invalid certificate on `legacy`, the team drops the parent to one day and then deletes the header.

### 32.2. Why Server Changes Alone Were Not Enough

1. Browsers that received the one-year parent policy **keep** the entry unless they receive a new header.
2. Deleting the header is not `max-age=0`; browsers retain old expirations.
3. If another CDN edge node keeps emitting one-year HSTS, browsers refresh the long duration again.
4. Child hosts may hold independent dynamic HSTS in addition to the parent policy.
5. If preloaded, deleting dynamic entries does not remove preload.
6. Certificate errors on `legacy` prevent HSTS-bound browsers from receiving policy-updating responses over broken TLS.
7. Cookie/session expiry has no connection to hostname HSTS duration.

### 32.3. Ordered Recovery Plan

1. Pinpoint exact parent/child scope and preload sources.
2. Restore valid HTTPS/certificates for the affected `legacy` host.
3. Keep public HTTPS online across all affected hosts; never downgrade clients to HTTP.
4. Emit one unified STS policy at the designated owner—potentially `max-age=0` on the right host/parent after approval.
5. Verify CDN nodes and browser-visible 200/3xx/4xx/5xx responses match policy.
6. Account for offline browsers not receiving immediate updates.
7. If preloaded, follow the formal removal process and plan for distribution delay.
8. Keep negative tests for CSRF, authorization, cookies, and caching—an HSTS incident must never excuse weakening business controls.

### 32.4. Layered Acceptance Evidence

| Invariant | Method |
| --- | --- |
| Public HTTPS valid | TLS client/cert/hostname verification |
| STS policy has right duration/scope | HTTPS response inspection through edge |
| Fresh browser learns new duration | Fresh profile, controlled test hostname |
| Primed browser refreshes/clears upon HTTPS receipt | Primed profile, stateful test |
| Parent/child and preload understood accurately | Domain inventory + browser tests |
| No redirect loops | Trace HTTP/HTTPS hops |
| Business API security intact | Servlet/Reactive CSRF/authorization tests |
| Cache leaks no personal data | Two accounts/tenants through CDN |

Never mark "PASS" without executing the tests; the table defines **acceptance criteria**.

## 33. max-age and Remaining HTTP Defense Layers

HSTS is a transport policy layer. An HTTPS request upgraded by the browser must still pass every application control.

### 33.1. Cookies and Sessions

Sample session cookie:

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure` restricts cookies over HTTP per browser policy.
- `HttpOnly` restricts direct JavaScript cookie access.
- `SameSite` regulates cookie sending in cross-site contexts.
- Session expiry/login/logout are separate state from HSTS; never assume logout clears transport policy.
- Cookie `Max-Age` and HSTS `max-age` are two independent timers.

### 33.2. CSRF

A browser holding HSTS still attaches session cookies to HTTPS POSTs in matching contexts. TLS/HSTS does not prove user intent. When APIs use ambient credentials, keep CSRF tokens and test that **missing/invalid tokens cause no side effects**, alongside authorization.

### 33.3. CORS and Mixed Content

SPA HTML from `https://portal.example.com` calling `http://api.example.com` can be blocked by browser mixed-content/preflight checks before redirects happen. **Fix the frontend to call HTTPS URLs directly**, configure proper CORS allowlists and credentials, rather than relying on another hostname's HSTS as a "fix."

### 33.4. CSP and XSS

HSTS cannot stop malicious scripts rendered by the site itself over HTTPS. HTML must enforce output encoding, sanitization, and CSP on the serving document origin. `Content-Security-Policy: upgrade-insecure-requests` does not replace hostname HSTS memory.

### 33.5. HTTP Firewall and Object-Level Authorization

HSTS does not normalize URLs, block unusual encoded paths, or verify tenant/owner permissions. Servlet `StrictHttpFirewall`, Reactive firewall, and authorization services still need dedicated tests. User Bob must never view Alice's invoice merely because the URL upgraded to HTTPS.

## 34. Test Report Template Separating Config Values from Browser State

```text
Feature: HSTS max-age update
Host: hsts-age-lab.example.net
Browser/profile: [record name, version, profile]
Environment: [test hostname with valid TLS, no parent/preload]
HSTS owner: [edge or Spring Security]
Start state: [fresh / dynamic policy known]
t0 HTTPS received: [actual observed timestamp]
Header observed: Strict-Transport-Security: max-age=300
Expected expiry: t0 + 300 seconds (RFC model)
Second HTTPS received: [t1 or none]
Header second: [max-age=... or absent]
Expected after second: [t1 + new duration / retain old expiry]
HTTP navigation after: [test timestamp]
Network observation: [HTTP request sent? HTTPS upgrade?]
Evidence: [redacted response headers + edge HTTP log]
Result: PASS / FAIL / BLOCKED
Limits: Does not prove identical behavior across all other browsers
```

**Never include in reports:** real session cookies, `Authorization` tokens, real OAuth `code`/`state` values, private keys, passwords, or PII in URLs. Use non-secret correlation IDs if logs require request tracing.

## 35. Checklist Before Increasing max-age or Changing Policy

- [ ] Distinguished HSTS `max-age` from Cookie `Max-Age` and `Cache-Control` `max-age`.
- [ ] Only used non-negative integer seconds for `max-age`, never milliseconds or date strings.
- [ ] Understood expiry counts from **when the browser receives valid STS**.
- [ ] Understood each new valid STS receipt can **replace expiry**; durations do not stack.
- [ ] Known that an HTTPS response **omitting STS** does not clear existing entries.
- [ ] When clearing dynamic policy, understood `max-age=0` must arrive over valid HTTPS.
- [ ] Planned for offline browsers or clients that have not yet received policy updates.
- [ ] Audited parent `includeSubDomains` and child entries.
- [ ] Never assumed child `max-age=0` clears a parent policy.
- [ ] Checked preload status and removal workflow where applicable.
- [ ] Never enabled preload or `includeSubDomains` on a parent while HTTP-only child hosts exist.
- [ ] HTTPS listeners and certificates/renewal/SAN/SNI work across all hosts in scope.
- [ ] Public HTTP endpoints only redirect/reject; sensitive forms/APIs call HTTPS directly.
- [ ] Designated a single HSTS owner (edge or app) and tested final responses.
- [ ] Verified no duplicate/conflicting STS across CDN/gateway/backend.
- [ ] Servlet HSTS writer uses `maxAgeInSeconds(long)` and emits only for secure requests.
- [ ] WebFlux HSTS DSL uses `maxAge(Duration)` on the right Reactive security chain.
- [ ] Backend behind a TLS proxy receives a trusted external scheme, or the edge owns STS.
- [ ] Proxies strip/overwrite forwarded headers from Internet clients.
- [ ] Clients cannot spoof `Forwarded`/`X-Forwarded-Proto` to bypass HTTPS.
- [ ] Public HTTP and HTTPS avoid redirect loops or wrong host/port in `Location`.
- [ ] Tested both fresh browsers and previously primed browsers.
- [ ] Never altered real users' system clocks to test expiry.
- [ ] Separated `HeaderWriter`/`MockMvc`/`WebTestClient` tests from TLS/browser E2E tests.
- [ ] Inspected static, 3xx, 4xx, 5xx responses and cache hits per ownership.
- [ ] Never used HSTS as an excuse to drop `Secure` cookies, CSRF, CORS, or CSP.
- [ ] Retained negative tests for object-level authorization, HTTP firewall, and CDN caching.
- [ ] Test evidence omits personal data, session IDs, passwords, and access tokens.
- [ ] Rollback plan accounts for stale browser state, parent policies, preload, and certificates.
- [ ] Every PASS record logs environment, header receipt timestamps, hostname, and client version.

## 36. Self-Assessment Questions

**1. Does `max-age=3600` start counting from server build time or when the browser receives the header?**  
From when the browser receives a valid `Strict-Transport-Security` header over trusted HTTPS.

**2. A browser receives `max-age=86400` at 08:00 Monday and again at 20:00 Monday. When is it expected to expire?**  
Tuesday 20:00 if no further refresh occurs, under the relative-duration model.

**3. The server deletes the STS header entirely; does a browser that learned one year forget it immediately?**  
No. It keeps the stored entry until expiration or until receiving a valid update/clear policy.

**4. How does `max-age=0` differ from omitting the header?**  
`0` directs deleting the hostname's dynamic HSTS when received over valid HTTPS; omitting the header leaves the existing entry unchanged.

**5. Does sending `max-age=0` on an HTTP 308 redirect clear the policy?**  
No. Browsers ignore STS from plaintext HTTP.

**6. Does a child sending `max-age=0` cancel a parent's `includeSubDomains`?**  
No. The parent entry continues applying for its own lifetime.

**7. Does a parent sending `max-age=0` delete every child's own HSTS entry?**  
No. Independent dynamic entries on children can persist.

**8. Once a browser's dynamic entry expires, will the next request definitely use HTTP?**  
No. The URL may already be HTTPS, or preload, parent policies, HTTPS-first, or other rules may apply.

**9. Is HSTS tracked by path or by hostname?**  
By hostname, optionally cascading to subdomains. Browsers do not track separate durations for `/login` vs. `/api`.

**10. Does `max-age=31536000` renew when the browser receives the same header again?**  
Yes, it can renew upon each valid HTTPS response carrying STS.

**11. Does a browser turn `http://host:8080` into `https://host:8443` via HSTS?**  
No. HSTS generally keeps port 8080 when the port is not 80; Spring Security's `PortMapper` is a separate server-redirect mechanism.

**12. Does Servlet config use `maxAgeInSeconds` or `maxAge(Duration)`?**  
The Servlet HSTS DSL uses `maxAgeInSeconds(long)`; the WebFlux HSTS DSL uses `maxAge(Duration)` per its API.

**13. Is `MockMvc.secure(true)` enough to prove browsers learned HSTS?**  
No. TLS/public responses and browser-state E2E tests are required.

**14. Can TLS termination affect HSTS renewal?**  
Yes. The backend may see HTTP so the writer omits STS, or the edge must own the public header.

**15. After lowering `max-age`, why do two users have different expiration dates?**  
Because each browser receives the new header at a different time; a browser that has not revisited keeps its older expiration.

**16. Does `Cache-Control: max-age=60` shorten HSTS to 60 seconds?**  
No. They govern two completely different states.

**17. If the HTTPS certificate breaks, can HSTS be cleared over HTTP to rescue users?**  
No. Valid HTTPS/certificates must be restored; parent/preload policies require separate handling.

**18. Does HSTS replace CSRF for POSTs using session cookies?**  
No. It only protects transport selection; CSRF checks and authorization remain mandatory.

## 37. References

To verify defaults and configuration signatures, consult the **Javadoc for your exact Spring Security build version**. To reason about browser behavior, prioritize RFC 6797 and browser documentation. Examples in this lesson are reference configs/tests and **have not been run against a specific project**.

### HSTS and HTTP Semantics

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797) — `6.1.1 max-age`, `8.1 receipt/removal`, `8.1.1 storage`, `8.2 domain matching`, and `11.2 expiration`.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security) — expiry refresh, absent header, max-age=0, parent/child, and port behavior.
- [HSTS Preload Submission](https://hstspreload.org/) — current HSTS preload eligibility, submission, and removal.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 3xx, method semantics, HTTP responses.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control) — distinguishing freshness max-age.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie) — cookie `Max-Age`, `Secure`, `HttpOnly`, `SameSite`.

### Spring Security and TLS Infrastructure

- [Spring Security — Servlet Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — default and custom HSTS.
- [Spring Security — Reactive Security Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — `maxAge(Duration)` and Reactive writer.
- [Spring Security — HstsHeaderWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html) — `setMaxAgeInSeconds`, default secure matcher, `includeSubDomains`, `preload`.
- [Spring Security — Servlet HeadersConfigurer.HstsConfig](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/HeadersConfigurer.HstsConfig.html).
- [Spring Security — StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — Servlet architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html) — chain/header writer filter.
- [Spring Security — Reactive architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet HTTP redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html).
- [Spring Security — Reactive HTTP redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [Spring Framework — Servlet forwarded headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux forwarded headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).

**Conclusion:** HSTS `max-age` is a **relative lifetime counted from when a browser receives STS over valid HTTPS**, not a timer started at server deployment. Each new STS receipt can recompute expiration; **omitting the header** leaves old policies intact, while **`max-age=0`** deletes only matching dynamic entries when delivered over HTTPS and never automatically clears parent `includeSubDomains` or preload. A sound Spring Security configuration ensures **right duration units**, **accurate secure-request detection**, **consistent public edge responses**, **per-hostname browser state**, and independent controls such as CSRF, CORS, CSP, HTTP firewall, cookies/sessions, and object authorization. Only by testing both browser-side timelines and network-level TLS/headers can you verify HSTS validity duration behaves as intended.
