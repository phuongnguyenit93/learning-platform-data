# Preload and How It Differs from Merely Sending the Directive in a Header

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying Spring Security's HTTP and browser defense layers, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on Servlet and Reactive WebFlux.  
> **Focus:** distinguishing **emitting `Strict-Transport-Security` with the `preload` directive**, **meeting criteria and submitting to the preload list**, **being bundled into browser data**, and **browsers actually enforcing HTTPS before the very first visit**; managing rollout, removal, and testing within clear responsibility boundaries.

## 1. Problem: The Header Says preload Yet the First Visit Still Uses HTTP

Suppose a banking security team checks `https://accounts.example.com` and sees:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

An engineer concludes: "Since `preload` is in the header, every browser knows this host must use HTTPS from the very first visit." The team skips public HTTP testing and considers the policy deployed.

That conclusion is **false**.

There are at least **three completely distinct states**:

1. The website **emits an HSTS header** over HTTPS containing the `preload` token. Browsers visiting the site learn **dynamic HSTS** for `max-age`.
2. The domain owner **submits and is accepted** into the HSTS preload list program after meeting HTTPS, subdomain, and redirect requirements. Submit/accept status is a program state, **not proof that every browser holds the entry**.
3. A browser release **actually bundles a preload list** containing the domain or a covering ancestor, so the browser enforces HTTPS **before loading the first response** from the website.

A domain can be in state (1) without (2) or (3). An older browser may not yet include the entry even after successful submission. Conversely, a browser may keep enforcing HTTPS via a **previously distributed preload entry** even after the site removes `preload` from its header.

### 1.1. The Real Question of This Lesson

The question is not merely "Is `preload` in the header?", but:

> **"Is our domain already pre-recognized by current browsers via the preload list while maintaining valid HTTPS across every subdomain and keeping the ability to handle incidents if removal becomes necessary?"**

### 1.2. After This Lesson, Learners Can

1. State the differences among **dynamic HSTS**, the **`preload` directive**, **submission/acceptance**, **a browser build containing the static entry**, and **HTTPS-first browser behavior**.
2. Explain why preload narrows the **first-visit downgrade gap** yet never replaces TLS validation, CSRF, authorization, or other HTTP defenses.
3. Read `hstspreload.org` eligibility requirements accurately, especially `max-age >= 31536000`, `includeSubDomains`, `preload`, HTTPS on every subdomain, and STS on HTTPS redirects.
4. Understand that `63072000` is an **illustrative 2-year example**, **not** the current minimum threshold every submission must match.
5. Explain why the current preload program site recommends **HSTS in general yet does not recommend preloading by default**, given small incremental gain and hard rollback.
6. Design policies covering the apex, `www`, deep subdomains, tenant domains, DNS delegation, and internal HTTP services.
7. Configure headers in Spring Security Servlet/WebFlux or at the edge without mistaking "enabled the writer" for "already preloaded."
8. Build test suites separating **header validation**, **preload list status**, **fresh browser behavior**, **preloaded browser behavior**, and **removal propagation**.
9. Plan enrollment and removal responsibly without triggering certificate, proxy, session, or hostname outages.
10. Maintain tests for CSRF, CORS, CSP, HSTS, HTTP firewall, cookies, and object-level authorization even when HTTPS upgrades automatically.

## 2. Recap: How Does Standard HSTS Work?

HSTS is specified in [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797). A hostname announces its policy via **a valid HTTPS response**:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

If a supporting browser receives the header alongside a valid TLS certificate, it caches that future HTTP URLs for this hostname must upgrade to HTTPS **before sending an HTTP request onto the wire**. With `includeSubDomains`, matching descendants by DNS labels are also covered.

The gap: a browser that has never connected to that hostname over HTTPS **does not yet know the dynamic HSTS policy**.

```mermaid
sequenceDiagram
    participant B as HSTS-naive browser
    participant H as HTTP endpoint
    participant S as HTTPS endpoint
    Note over B,S: Before browser learns dynamic HSTS
    B->>H: GET http://accounts.example.com
    H-->>B: 301/308 Location: https://accounts.example.com
    B->>S: HTTPS GET + TLS/certificate validation
    S-->>B: HTTPS response + STS max-age=31536000
    Note over B: Browser caches host dynamic policy
    Note over B,S: Subsequent visit while policy stays active
    B->>B: Rewrites http URL to https immediately
    B->>S: HTTPS GET without initial HTTP request
```

On the first HTTP hop, an on-path attacker can attempt to tamper with or block the initial redirect (**SSL stripping / protocol downgrade**). Dynamic HSTS protects subsequent visits once learned, without closing the entire first-visit gap by itself.

### 2.1. Browsers May Upgrade to HTTPS Without Preload

Many modern browsers ship HTTPS-first/HTTPS-only modes or automatic HTTP navigation upgrades. **Never treat a browser self-upgrading a URL as proof that HSTS preload is active.** That can come from an independent browser feature.

When measuring the first-visit gap, record browser/version/settings, enterprise policies, and preload status. HSTS preload helps most in scenarios where other upgrade mechanisms are disabled or thwarted by an attacker.

### 2.2. HSTS Does Not Create Encryption

`Strict-Transport-Security` affects only **the client's choice of HTTPS**. The server still needs:

- DNS and a public HTTPS listener.
- A valid TLS certificate for the hostname.
- Accurate SNI and routing config.
- Sound HTTP→HTTPS redirect/reject policy for clients without HSTS.
- Edge-to-backend hop protection matching the threat model.
- Authentication/authorization, sessions/cookies, and CSRF.

If a browser with HSTS/preload forces HTTPS while the host lacks a certificate, the result is **an outage**, not "automatic encryption."

## 3. What Is the preload Directive, and What Is It Not?

Example:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Three directives to understand:

| Component | Meaning | How Browser/Site Operates |
| --- | --- | --- |
| `max-age=63072000` | Dynamic HSTS remembered ~730 days after valid HTTPS STS receipt | Affects standard runtime HSTS |
| `includeSubDomains` | Extends hostname policy to all descendants by DNS labels | Affects standard runtime HSTS |
| `preload` | Signals eligibility/intent to join the preload list | **Does not create a static entry** in browsers by itself |

`preload` **is not** an API call to Google or Chromium; the server merely emits text in an HTTP response. Browsers do not automatically contact a registry to enroll your domain just because they see that token.

### 3.1. HSTS Preload Is Not Part of Core RFC 6797

RFC 6797 defines HSTS policies and dynamic tracking; preload lists maintained by browser vendors are **a supplementary mechanism, not a mandatory part of the HSTS RFC**.

All of these statements are true:

- A site using HSTS does **not** have to join preload.
- A site can emit `preload` while **not** being on the list.
- A browser can already hold a preload entry for a domain before a user ever visits it.
- Different browser ecosystems may carry different preload-list snapshots at any point in time.
- Removing `preload` from responses **does not immediately delete static entries** already shipped inside browsers.

### 3.2. Comparison of Three Ways Browsers Enforce HTTPS

| Mechanism | How Browser Learns Policy | First HTTP URL | Lifetime / Rollback |
| --- | --- | --- | --- |
| **No HSTS**, HTTP redirect only | Server receives HTTP and returns 3xx | Sends HTTP request first | Server redirect changes apply to new requests, yet first hop is exposed |
| **Dynamic HSTS** | Browser received STS over valid HTTPS | Sends HTTP first if unlearned | Dynamic per `max-age`; updatable or clearable via HTTPS `max-age=0` |
| **HSTS preload list** | Browser build/list ships an entry for host/ancestor | Uses HTTPS from the start when entry applies | Removed only via separate removal process with browser release lag |
| **HTTPS-first / HTTPS-only** | Browser setting/feature, with or without STS | Can upgrade URLs pre-network | Depends on browser/policy; not synonymous with preload |

On a single host, **multiple mechanisms can apply simultaneously**. If browsers preload the parent, clearing the dynamic child never reverts the child host to HTTP.

### 3.3. Three Distinct Claims in Deployment Documentation

**Claim A:** "The app returns STS with `preload`."  
Proves only that the HTTP header is configured and emitted on that response.

**Claim B:** "The domain was accepted or queued by the preload list."  
Requires evidence from official status channels; does not yet prove user browsers carry the data.

**Claim C:** "Specific Chrome/Firefox/Safari builds include the entry and enforce HTTPS on the very first visit."  
Requires verifying **actual browser builds/versions** and upgrade mechanism; never infer from A or B.

A test passing A **must never be promoted to PASS for C**.

## 4. Key Facts in Current Preload Guidance

The official [HSTS Preload List Submission](https://hstspreload.org/) page outlines both benefits and risks. It currently states that **HSTS itself is recommended**, whereas **HSTS preloading is not recommended by default**, because many browsers already auto-upgrade HTTP navigations, making preload's incremental real-world security benefit modest compared to HSTS while removal remains slow and painful.

This does not mean "preload is useless" or "nobody may use it." It means preloading requires its own **risk-vs-value assessment** beyond enabling normal HSTS. Other guides may emphasize first-visit defense; engineering teams should prioritize **current criteria and warnings on the preload program site** when deciding whether to submit.

### 4.1. When Does Preload Add Clear Value?

When browsers ship a preload entry, HSTS applies before the very first connection without waiting for an initial STS response. That helps when:

- Clients might start from an HTTP URL.
- An on-path attacker tries to strip SSL by intercepting 3xx responses.
- Other HTTPS-first mechanisms are insufficient to guarantee upgrades in that scenario.
- The hostname and every descendant have reliable long-term HTTPS.

### 4.2. When Do Preload Costs Outweigh Benefits?

Especially when:

- A parent domain contains legacy or internal subdomains outside centralized management.
- Subdomains have DNS delegation to partners or tenants.
- Internal HTTP ports are still accessed through child hostnames.
- Certificate renewal and multi-region routing are not yet rock-solid.
- Frequent hostname architecture changes or rollbacks are needed.
- You do not know every party authorized to create child hosts later.
- Operations mistakenly believes `max-age=0` erases preload from browsers instantly.

**Architectural guidance:** deploy HTTPS and appropriate dynamic HSTS first; submit to preload only after verifying concrete benefits and long-term operational readiness across the entire hostname tree.

## 5. Submission Requirements at hstspreload.org

The requirements below were checked against the [official submission page](https://hstspreload.org/) at the time of writing. Criteria can evolve, so **before submitting for real, run the checker and read current rules**; never treat an old lesson checklist as a guarantee of acceptance.

| Current Requirement | Explanation | What to Verify |
| --- | --- | --- |
| Valid certificate | HTTPS genuinely authenticates the server | TLS chain, SAN/hostname, expiry, SNI |
| If listening on port 80, HTTP→HTTPS redirect **on the same hostname** | HSTS-naive browsers upgrade to the right host rather than jumping elsewhere | HTTP response status/`Location`, no private data |
| **All subdomains** support HTTPS | Covers nested/internal subdomains, not just visible public ones | DNS/host inventory, delegation, wildcards, certs, routing |
| `www` serves HTTPS if a DNS record exists | `www` is a mandatory ready child whenever present | `www.example.com` HTTPS and certificate |
| Base domain emits STS on HTTPS responses | Program checks the submitted domain | Header on final HTTPS response of base domain |
| `max-age >= 31536000` seconds | Minimum **one year** per current published rules | Do not confuse 2 years for the minimum |
| `includeSubDomains` present | Preloads the entire tree | No HTTP-only descendants remain |
| `preload` present | Header signals preload submission intent | Header prerequisite only, not membership |
| If HTTPS endpoint redirects, **the HTTPS redirect response must still carry STS** | Not only the final 200 page | Test 301/302/307/308 on HTTPS hops |
| Maintain conditions after submission | Requirements continue beyond check time | Long-term monitoring of certs, domains, edge headers |

### 5.1. Do Not Mistake the One-Year Minimum for the Two-Year Example

The official site displays:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

That is a **730-day illustrative header**. The published minimum duration under current rules is:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

Namely **365 days**. Older articles or historical rule changes can introduce inconsistent figures; always verify with the program's live checker when submitting.

### 5.2. Same-Host HTTP Redirect Is a Separate Requirement

Suppose you submit `example.com`. When listening on HTTP port 80:

```http
GET / HTTP/1.1
Host: example.com
```

Expected response per guidance:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://example.com/
```

Do not jump straight to `https://www.example.com` if doing so violates the program's *same-host redirect* rule; evaluate canonical host transitions carefully. Test **the exact submitted hostname** rather than inferring from another hostname's rules.

Note: 3xx redirects cannot protect secrets already transmitted in an initial HTTP request; browsers/apps must **send login POSTs, tokenized API calls, and unsafe requests over HTTPS directly**.

### 5.3. HTTPS Redirects Must Also Carry STS

If a client hits `https://example.com` and the server returns:

```http
HTTP/1.1 301 Moved Permanently
Location: https://www.example.com/
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

the STS header on **`example.com`'s HTTPS response** is essential: if only the final page on `www` emits the header, browsers learn `www`'s policy without learning apex `example.com`'s policy. That is why the preload checker requires STS on base-host HTTPS redirects.

### 5.4. "All Subdomains" Includes Non-Public Hosts

The program explicitly warns that **internal subdomains unreachable from the public Internet still fall inside preload scope**. Once a browser ships a static preload entry for `example.com` with `includeSubDomains`, HTTP URLs like:

```text
http://intranet.example.com
http://grafana.infra.example.com
http://test.customer.example.com
```

are forced onto HTTPS whenever a user agent accesses them from a network that resolves those names. HSTS does not care which team owns the DNS zone, whether IPs are private or public, or whether the app is Spring Boot or third-party software.

Provision valid TLS for all hosts with HTTP URLs rather than "excluding internal" just because a public crawler cannot reach them.

## 6. Workflow from Configuring the Header to Browser Preload

A multi-stage process:

```mermaid
flowchart TD
    A["Deploy valid HTTPS on all subdomains"] --> B["Emit STS on base HTTPS\nmax-age>=1yr + includeSubDomains + preload"]
    B --> C["Self-audit readiness\nsame-host HTTP redirect, certs, STS on HTTPS redirects"]
    C --> D{"Official checker\nhstspreload.org"}
    D -- Fails --> F["Fix gaps, re-verify\nDo not submit yet"]
    F --> C
    D -- Passes --> E["Domain owner decides\nwhether to submit"]
    E -- Do not submit --> N["Dynamic HSTS still operates\nNot preloaded"]
    E -- Submit --> G["Submit request and monitor status"]
    G --> H{"Accepted / merged into source list?"}
    H -- Not yet --> G
    H -- Yes --> I["Wait for browser vendor snapshots\nand releases"]
    I --> J["Verify specific browser build\nentry and preloaded behavior"]
```

This diagram illustrates governance flow without implying guaranteed acceptance or fixed SLAs.

### 6.1. "Eligible to Submit" Differs from "Submitted"

Passing the eligibility checker does not automatically enroll a domain. Submitting is a **long-impact decision** that must be executed by authorized domain owners through formal change processes.

If the organization has not approved preloading, stop at dynamic HSTS **without `preload`**, or even before enabling `includeSubDomains` on the root.

### 6.2. "Submitted" Differs from "Accepted"

Listings move through pending, failed, queued for inclusion, or equivalent states. Never declare a domain preloaded just because a submission form acknowledged receipt.

### 6.3. "Merged into Source List" Differs from "Every Browser Has It"

Preload data ships through browser builds, releases, and updates. The official site notes it can take **months** for a new entry to reach Chrome stable; Chromium likewise offers no guaranteed timeline for external list additions or removals.

Check actual browser versions in your user population. Firefox, Safari, and other clients do not share identical snapshots or release schedules.

## 7. State Matrix Preventing Overstated Claims

| Header Has `preload`? | Program Status | Active Browser Has Preload Entry? | Observed HTTP URL Behavior |
| --- | --- | --- | --- |
| No | Not submitted | No, no dynamic HSTS | May send HTTP first or browser HTTPS-first upgrades independently |
| Yes | Not submitted | No | Browser learns **dynamic HSTS** upon HTTPS STS receipt; no static preload guarantee |
| Yes | Checker passes, not submitted | No | Same as above |
| Yes | Submitted, pending | No | Cannot claim preloaded |
| Yes | Accepted into upstream list | Browser build lacks entry yet | Still no preload guarantee in that build |
| Yes | Accepted | Has entry | Browser enforces HTTPS immediately on HTTP URLs per entry |
| No | Not yet removed from list after request | Has entry | Browser still enforces HTTPS via preload |
| `max-age=0` on host | Preload entry remains | Has entry | Host dynamic entry clears; static preload still governs |
| Child omits header | Parent preloaded with `includeSubDomains` | Has parent entry | Child still forced onto HTTPS |
| Only child has dynamic HSTS | Parent neither preloaded nor learned | No | Child gets its own HSTS after visit; parent does not protect automatically |

### 7.1. Browser Self-Upgrade Is Weak Evidence Without Classification

A fresh browser turning `http://example.com` into `https://example.com` does not prove the domain **is in the preload list**, because the browser could also be using:

- HTTPS-first/HTTPS-only mode.
- Previously cached dynamic HSTS in the profile.
- HSTS from a parent or TLD.
- Enterprise policies or extensions.
- Browser-internal caches/redirects.

Isolate profile state, browser version, and policy source (static preload vs. dynamic) using version-appropriate tools.

### 7.2. The `preload` Header Does Not Pin Certificates

HSTS preload is not **certificate pinning**. Browsers still run standard TLS certificate, hostname, and trust-chain validation. Preload makes HTTPS mandatory and certificate errors un-bypassable, without pinning a fixed public key or certificate fingerprint.

Do not confuse preload with deprecated HPKP or mobile app certificate pinning—both have separate lifecycles and risks.

## 8. How Parent Preload Changes HTTPS Scope

Suppose `example.com` is preloaded with `includeSubDomains` in the active browser:

```mermaid
flowchart TD
    R["example.com\nStatic preload + includeSubDomains"] --> WWW["www.example.com\nHTTPS-only"]
    R --> API["api.example.com\nHTTPS-only"]
    R --> LEG["legacy.example.com\nHTTPS-only, even if HTTP-only backend"]
    API --> DEEP["v2.api.example.com\nHTTPS-only"]
    R --> INT["intranet.example.com\nHTTPS-only if visited by browser"]
    EXT["customer.example.net\noutside tree"] -. "Not directly covered by this entry" .- R
```

Unlike dynamic parent HSTS: **browsers shipping the list enforce the policy even in a brand-new profile**, with zero prior connections to `https://example.com`.

### 8.1. Scope Follows Hostname, Not DNS Owner

- `api.example.com` sits under `example.com` even if CNAMEd to another SaaS.
- `partners.example.com` remains a descendant even with DNS delegation to a partner.
- `legacy.example.com` stays forced onto HTTPS even with only an HTTP listener.
- `customer.example.net` is **outside** the tree, even if sharing an IP/CDN with `example.com`.
- `shop.example.com` having `includeSubDomains` covers only descendants of **shop**, never climbing to parent or siblings.

Browsers match domain labels regardless of whether backends share a Spring Boot application.

### 8.2. No Standard `excludeSubDomains` Exists

Never assume a child can "opt out" of parent preload with:

```http
Strict-Transport-Security: max-age=0
```

Sent over valid HTTPS, that command affects only **the child's own dynamic policy**; it does not remove a static parent preload entry cascading down to descendants.

If an HTTP-only child sits under a preloaded parent, the real fix is **enabling HTTPS for the child or changing hostname architecture**, not trying to disable HSTS in the child's Spring Security chain.

### 8.3. Scope Is Broader Than Wildcard Certificates

A `*.example.com` certificate normally matches one child label like `api.example.com`, **not** `deep.api.example.com`. Parent preload with `includeSubDomains` forces HTTPS on deep hosts too.

| Host Name | Covered by Parent `example.com` Preload? | Is `*.example.com` Cert Alone Enough for TLS? |
| --- | --- | --- |
| `example.com` | Yes | No, needs apex SAN |
| `www.example.com` | Yes | Usually yes |
| `api.example.com` | Yes | Usually yes |
| `v2.api.example.com` | Yes | No |
| `deep.v2.api.example.com` | Yes | No |
| `customer.example.net` | No (from this parent entry) | No |

HSTS preload never relaxes TLS hostname verification to "let through" hosts missing matching certificates.

## 9. Role of max-age Once a Domain Is Preloaded

Two distinct policy sources:

- **Dynamic HSTS**: browser learns `Strict-Transport-Security` from HTTPS responses; `max-age` governs retention.
- **Static preload**: browser ships the entry in its bundled/updated preload list, unaffected simply by changing server headers.

These headers:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
Strict-Transport-Security: max-age=0
```

are three alternatives; the third clears dynamic policy if delivered over valid HTTPS.

### 9.1. When a Preloaded Host Emits max-age=0

The browser deletes any dynamic entry learned from that host, yet **does not delete static entries distributed via the preload list**. Clients continue enforcing HTTPS due to preload.

Thus preload rollback is not dynamic HSTS rollback, and passing `max-age=0` in `MockMvc` proves nothing about whether Internet browsers stopped enforcing HTTPS.

### 9.2. When the Server Removes `preload` Yet Keeps Positive max-age

Suppose you change:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

to:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Dynamic HSTS **continues operating** per the new header. On hstspreload.org, dropping the `preload` directive can make the domain **eligible to request removal**, without **removing static entries from already-shipped browsers**.

### 9.3. When the Server Cuts max-age from One Year to One Day

Browsers receiving the new dynamic policy adjust their host dynamic entry duration, yet static preload entries keep enforcing HTTPS. Moreover, dropping below the program's minimum violates ongoing preload criteria.

Never treat shortening `max-age` as a reliable way to "gradually fade out preload."

## 10. Preload Removal Process: Why It Is Slow and Difficult

The official site warns that entry removal can **take months** to reach Chrome users via updates, with no timeline guarantee for other browsers. Meanwhile, devices holding the static entry continue forcing HTTPS.

### 10.1. Principled Removal Steps

1. **Identify the real problem**: a subdomain cannot support HTTPS, domain strategy changed, or another operational constraint.
2. **Restore TLS/certificates** on outage-hit hosts if possible—never wait around assuming list removal arrives in time.
3. Check **preload status** and ancestor/TLD entries; the domain may be covered by a broader listing.
4. Update headers per **current removal criteria**; the official site notes removing the `preload` directive makes the domain eligible for the removal form.
5. Domain owner **submits a removal request** via the [removal form](https://hstspreload.org/removal/), if that URL/process remains current at execution time.
6. Monitor status, source lists, and browser releases.
7. Maintain HTTPS/certificates until sufficient evidence shows key browsers/clients no longer enforce the entry—which can take a long time.
8. Evaluate dynamic HSTS `max-age` and parent/child policies separately; removing the static entry does not clear dynamic entries.
9. Document the incident, domain-level owners, and regression tests for future subdomain onboarding.

**You cannot promise a guaranteed removal date.** Even after upstream deletion, older or un-updated browsers retain static entries.

### 10.2. Neither Headers Nor Removal Can Immediately Patch a Broken HTTPS Endpoint

Preloaded browsers insist on HTTPS. If a certificate expires or mismatches hostname, browsers block access and forbid HTTP fallback. During availability outages:

- Fix DNS, SNI, TLS listeners, and certificates on the broken hostname immediately.
- If necessary, route traffic to an HTTPS host holding a valid certificate.
- Only after recovery, proceed with planned policy or removal changes.
- Never tell users to disable certificate validation or "click through" security warnings.

### 10.3. Preload Removal Is a Cross-Cutting Security Change

A preloaded hostname may serve multiple apps, browsers, tenant portals, or partners. Removal drops first-visit protections the system previously relied upon while **not** guaranteeing all clients update immediately.

Review jointly with DNS/domain owners, security, platform, service teams, browser support, and communications plans.

## 11. TLD / Public Suffix Preload: An Often Overlooked Case

The official program also handles TLD/public suffix operators. When a TLD or public suffix is preloaded including descendants, hostnames beneath it require HTTPS in browsers applying the list, **even if a subdomain owner never submitted anything**.

This is another source to inspect whenever a hostname stays HTTPS-only despite never emitting STS or sending `max-age=0`. Never assume all preloaded behavior originates from an application-owned domain submission.

### 11.1. Check Full Ancestry

When investigating `a.b.example.tld`:

- Does an exact static entry exist for `a.b.example.tld`?
- Does a dynamic entry exist for `b.example.tld` or `example.tld` covering descendants?
- Does an ancestor preload entry exist?
- Is a browser HTTPS-first or enterprise policy active?
- Which preload list snapshot does the browser build carry?

Checking only `a.b.example.tld` in a checker is insufficient if an ancestor entry covers it.

### 11.2. Do Not Confuse TLD Program Rules with Regular Site Config

gTLD/ccTLD or public suffix operators govern much broader scope than an ordinary `example.com` owner. TLD-level preloading requires specialized coordination; never treat it like toggling `preload(true)` in Spring Security.

## 12. Security Benefits of Preload and Threat Boundaries

### 12.1. On-Path Network Attacker Model

Scenario: Alice has a fresh browser profile that never visited `login.example.com` and clicks an HTTP link to the service. Mallory controls public Wi-Fi and can intercept/modify HTTP traffic.

Without HSTS/preload:

1. The browser may send an HTTP request to the host.
2. Mallory can intercept the HTTP 3xx and try keeping the client on HTTP.
3. If a badly designed app sends tokens/cookies/credentials over HTTP, data is exposed or altered.

With a preload entry already inside the browser:

1. The browser receives the HTTP URL and **rewrites it to HTTPS pre-network**.
2. Mallory gets no chance to tamper with an initial HTTP redirect because no HTTP request leaves the client.
3. The browser verifies the hostname's TLS certificate.
4. If TLS fails, an HSTS browser refuses to downgrade to HTTP.

**Preload does not eliminate Mallory**, and does not solve XSS, phishing on lookalike domains, or service authorization bugs.

### 12.2. Attacks Preload Does Not Stop

| Attack / Incident | How Does HSTS Preload Help? | Additional Controls Required |
| --- | --- | --- |
| SSL stripping on first HTTP visit | Reduces exposure once entry is in browser | Valid TLS/certs, HTTPS links |
| XSS on an HTTPS site | Does not block malicious JS inside the page | CSP, output encoding/sanitization |
| CSRF sending valid HTTPS POST with cookies | Does not verify user intent | CSRF tokens, `SameSite`, origin checks per threat model |
| Broken Access Control / IDOR | Does not decide who may read which resource | Object/tenant authorization |
| Credential stuffing | Does not replace brute-force defenses | Rate limits, MFA, monitoring |
| Overly broad CORS | Does not alter browser same-origin policy | CORS allowlists, credentials policies |
| HTTP firewall bypass via path parsing | Does not normalize paths | Firewall, consistent URL handling |
| CDN cache leak user A→B | Does not fix cache keys | `Cache-Control`, edge policies |
| API token leaked via XSS | Does not block JS running on the origin | CSP/XSS mitigation and token architecture |
| Session fixation / replay | Does not rotate or invalidate sessions | Session security |
| Proxy forwarded-header spoofing | Does not authenticate internal metadata | Trusted proxy boundaries |
| Subdomain HTTPS cert outage | **Can amplify outage impact** | TLS inventory/renewal/failover |

When a cross-tenant user reads files over HTTPS, that is **never** a reason to disable preload—it is an authorization bug to fix in the service layer.

## 13. Preload, includeSubDomains, and Wildcard Certificates Are Not Equivalent

A domain owner assumes a `*.example.com` certificate suffices to preload `example.com`, overlooking hosts such as:

```text
example.com
api.example.com
deep.api.example.com
legacy.example.com
internal.ops.example.com
tenant-123.example.com
```

A `*.example.com` certificate typically matches **one leading label** like `api.example.com`, neither matching the apex nor `deep.api.example.com`. Parent preload with `includeSubDomains` forces HTTPS across **every depth**.

### 13.1. Tasks Required Before Proposing Preload

- Inventory DNS records and wildcard DNS behavior.
- Inventory NS delegations/CNAMEs to third parties.
- List internal hostnames and staging/preview environments.
- Ensure valid certificate SANs/TLS/SNI for **every host**.
- Audit HTTPS reverse proxies, internal ports, and redirects.
- Ensure tenant-hostname provisioning automates valid TLS issuance.
- Review child services run by vendors or customers.
- Account for hostnames expected to be created later.
- Designate an owner authorized to approve domain-wide changes.
- Prepare tests and recovery plans if a child hits a TLS outage.

No `excludeSubDomains=legacy.example.com` exists in the HSTS RFC. If unready, **do not submit the parent** or fix hostname architecture first.

### 13.2. Cookie Domain Is Unrelated to Preload Scope

Parent HSTS covering children **does not mean** setting `Cookie: Domain=.example.com` across apps. Cookie `Domain` widens cookie transmission and creates risks across untrusted subdomains. Prefer host-only cookies absent genuine cross-subdomain sharing requirements, keeping appropriate `Secure`/`HttpOnly`/`SameSite`.

## 14. Port Rules Once a Browser Preloads a Domain

HSTS HTTPS upgrades carry explicit port semantics:

| Initial HTTP URL | Upgraded URL Under HSTS | Explanation |
| --- | --- | --- |
| `http://example.com/path` | `https://example.com/path` | Default HTTPS port |
| `http://example.com:80/path` | `https://example.com:443/path` | 80 maps to 443 |
| `http://example.com:8080/path` | `https://example.com:8080/path` | **Non-80 port** preserved |
| `http://deep.example.com/path` | `https://deep.example.com/path` | Parent `includeSubDomains` covers child |
| `https://example.com/path` | Stays HTTPS | No HTTP scheme to upgrade |

HSTS preload never consults Java Servlet's `PortMapper` to infer `8080→8443`; `PortMapper` is a separate server-side redirect mechanism.

This can break internal admin UIs at `http://infra.example.com:8080`: preloaded browsers attempt TLS on **port 8080**, failing if the server speaks only HTTP there. Expose proper HTTPS endpoints/ports instead of expecting browsers to guess.

### 14.1. Browsers Do Not Convert Every Protocol to HTTPS

HSTS governs HTTP URIs and related fetches in supporting user agents; it **does not turn SSH/SMTP/raw TCP services into HTTPS** or replace service-to-service mTLS. For WebSockets, use `wss://` directly and test client/browser behavior rather than assuming STS governs every protocol.

## 15. Preparing an Approvable Domain Inventory

Before preloading a root domain, build an ownership table covering **every** branch of the domain tree.

| DNS Name / Pattern | Owner | Serves HTTP Web? | Valid HTTPS + SAN? | Covered by Root? | Action Required |
| --- | --- | --- | --- | --- | --- |
| `example.com` | Platform | Yes | Yes | Exact | Verify same-host HTTP redirect, HTTPS STS |
| `www.example.com` | Frontend | Yes | Yes | Yes | Test STS/redirect, cert |
| `api.example.com` | API | Yes | Yes | Yes | Test API CORS/auth, TLS |
| `deep.api.example.com` | API infra | Yes | Not yet | Yes | Add SAN and SNI routing |
| `legacy.example.com` | Legacy team | Yes | Not yet | Yes | Migrate TLS or change architecture |
| `intranet.example.com` | IT | Internal only | Not yet | Yes | Evaluate private CA/trust/client policy |
| `tenant-*.example.com` | SaaS platform | Yes | Unverified | Yes | Automate cert onboarding |
| `partner.example.com` | External vendor | Yes | Unknown | Yes | Audit ownership/delegation/contract |
| `customer.example.net` | Customer | Yes | Yes | No (under `example.com`) | Separate HSTS if desired |

This table holds **illustrative practice data**, not real DNS scan output. Never accept wildcard certs or CDN routing alone as proof every subdomain is ready.

### 15.1. Special Hazard: Public Suffixes and Tenant-Controlled Names

A platform hosting customer sites under `tenant-X.platform.example.com` may have thousands of child hosts and custom delegations. Preloading `platform.example.com` obligates **every tenant** to maintain valid HTTPS and certificates. A certificate failure on one tenant can make that tenant unreachable in browsers.

Conversely, shared HSTS scope **never** implies one tenant may read another tenant's data. HSTS is a transport policy; tenant isolation still requires verification at routers, authentication, and service authorization.

### 15.2. Child-Host Failures Are Not Caused by HSTS Alone

Enabling preload often exposes pre-existing issues:

- CNAME pointing to a provider without a cert for the custom host.
- TLS cert limited to `*.example.com` for deeper hostnames.
- SNI routing serving the wrong certificate.
- Edge redirects crossing hosts or ports wrongly.
- OIDC login callbacks still using HTTP.
- Misconfigured Cookie `Domain`/`Path`/`SameSite`.
- Browser CSP blocking mixed active content.
- SPA still hardcoding `http://` API URLs.

**Never relax CORS, CSRF, or certificate validation just to "get things working."** Fix the exact broken layer and keep test evidence.

## 16. Right Strategy: Dynamic HSTS First, Preload Only If Genuinely Needed

A sound preparation workflow includes:

1. **Stop processing sensitive data over HTTP**; all login forms and API clients use HTTPS directly.
2. **TLS readiness:** public HTTPS with valid certificates and automated renewal.
3. **Small dynamic HSTS rollout:** emit `max-age=300` over HTTPS and monitor errors.
4. **Controlled duration ramp-up:** e.g. 1 week then 1 month, testing both fresh and primed browser profiles.
5. **Audit `includeSubDomains`:** inventory all descendants before broadening the root.
6. **Evaluate preload value:** browser population, first-visit threat model, HTTPS-first coverage, and domain-change cost.
7. **Only with approval:** satisfy criteria and submit via the official program.
8. **Track status and browser builds:** never claim preloaded before verification.
9. **Continuous maintenance:** cert rotation, edge headers, new-subdomain onboarding, and removal plans.

The hstspreload.org page outlines ramping `max-age` such as 5 minutes → 1 week → 1 month while monitoring metrics and waiting out each stage before advancing. That is **recommended deployment guidance**, not an HSTS RFC requirement or endorsement that every system should preload.

### 16.1. When Not to Enroll

- Cannot govern every DNS subdomain.
- Unchangeable HTTP-only legacy or internal services exist.
- Future child hosts lack automated TLS certificate issuance.
- Fast rollback is needed during experimentation.
- No domain-level owner accepts accountability.
- Most clients already use HTTPS directly and first-visit risk adds little marginal value.
- No regression suite covers browsers, edge, and TLS hostnames yet.

**Never turn `preload` into a default** in an organization-wide Spring Security starter template.

## 17. Designing Ownership: Who May Authorize Preload?

Preload is not a controller feature or a single API service toggle. It is a **hostname-wide and descendant-wide** commitment.

| Role | Responsibility |
| --- | --- |
| Domain/DNS owner | Inventories root/children, delegations, future hostnames, and approves scope |
| Security team | Assesses first-visit threat model, duration/`includeSubDomains`, rollback risk |
| Platform/edge team | Manages TLS certs, redirects, final STS headers, error responses |
| Application teams | Maintain HTTPS-only URLs, authn/authz/CSRF, cookies, CSP, CORS, API behavior |
| QA/browser team | Tests fresh/preloaded browsers and policy state sources |
| Incident response | Restores TLS/routing, tracks removal and user impact |
| Compliance/operations | Retains change-review evidence, rotation logs, and ownership records |

One developer on `api.example.com` must never submit `example.com` to the preload list simply because they can edit `ServerHttpSecurity.headers(...)` in the API backend.

### 17.1. Header Ownership Must Also Be Clear

If a CDN and Spring Boot emit conflicting STS headers on one public hostname, browsers see inconsistent policies. Pick **one owner** for public HTTPS responses and verify all branches:

- HTTP :80 redirects (STS on HTTP is ignored by browsers).
- HTTPS :443 returning 200 HTML/JSON.
- HTTPS 301/302/307/308 canonical redirects.
- HTTPS 401/403 authentication/CSRF errors.
- HTTPS 404 and edge-generated 502/503 responses.
- Static assets and CDN cache hits.
- Geo-routed/regional edge POPs.

### 17.2. Each Domain Has Separate Accountability

`api.example.com` emitting `preload` does not enroll `example.com`, `shop.example.com`, or custom domain `customer.example.net`. Preloading the entire parent requires evaluating and submitting **the parent hostname** through the official process.

## 18. Spring Security Servlet: Emitting the HSTS Header Differs from Being Preloaded

Spring Security Servlet provides `HstsHeaderWriter`, configured via `HttpSecurity.headers(...)`. A `SecurityFilterChain` bean can emit an STS header containing `preload` when requests are seen as **secure**.

### 18.1. Illustrative Config Including All Header Directives

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHstsHeaderConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {
        return http
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(31536000)
                    .includeSubDomains(true)
                    .preload(true)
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

When an HTTPS request traverses this chain under matching conditions, responses can carry:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

**Warning:** this is an **API learning sample**, not a recommendation to enable `preload(true)` by default. Apply it only after **domain-owner** approval, full subdomain inventory, and readiness checks. Nothing in this bean **submits a form or inserts the domain into browser lists**.

### 18.2. Cautious Pattern During Dynamic HSTS Rollout

Before considering preload, configure:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .maxAgeInSeconds(86400)
        .includeSubDomains(false)
        .preload(false)
    )
)
```

Browsers receiving HTTPS responses learn **dynamic HSTS** for that hostname alone. This does not imply preload readiness: duration is below threshold, subdomains are excluded, the `preload` token is absent, and the checker has not run.

### 18.3. Secure Request Condition

By default, `HstsHeaderWriter` emits STS only when `ServletRequest.isSecure() == true`. If browsers connect over HTTPS to a reverse proxy that forwards plain HTTP to the Servlet container without trusted forwarding, requests appear non-secure and the writer **omits STS**.

Never fix that by setting `requestMatcher(request -> true)` on public HTTP too, since browsers ignore HSTS over HTTP and your HTTPS trust layer remains broken.

### 18.4. Disable the HSTS Writer Only If the Edge Truly Owns It

When ingress/CDN owns HSTS on public hostnames, the app can avoid duplicates:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts.disable())
)
```

Verify final public HTTPS responses actually carry STS, including edge-generated error responses. **Never** disable all security headers with `headers().disable()` just to move HSTS ownership.

### 18.5. Defaults and Audit Responsibility

Common defaults on `HstsHeaderWriter` are ~1 year `max-age`, `includeSubDomains=true`, and `preload=false`. Therefore:

- The writer **does not** add `preload` by default.
- Even without `preload`, `includeSubDomains` cascades to descendants once browsers learn the parent's dynamic policy.
- Deploying at the apex root requires assessing child-host risk even before submitting to preload.
- Always test configs **against your exact Spring Security version**; do not assume 5.x, 6.x, and 7.x share identical overloads or deprecations.

## 19. Reactive WebFlux: hsts(...).preload(true) Also Only Emits a Header

In Spring Security Reactive, use `ServerHttpSecurity` and `SecurityWebFilterChain`, never Servlet's `HstsHeaderWriter`.

### 19.1. Reactive Config Emitting Full STS Directives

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
class ReactiveHstsHeaderConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(365))
                    .includeSubdomains(true)
                    .preload(true)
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

When the Reactive writer's secure condition is met, responses can carry:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

As in Servlet, **this illustrates Java syntax and HSTS header formatting**, not a complete config for every app and **not an enrollment action on the preload list**.

### 19.2. API Names Differ Slightly from Servlet

| Property | Servlet | Reactive |
| --- | --- | --- |
| HTTP builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HSTS DSL | `httpStrictTransportSecurity(...)` | `hsts(...)` |
| Duration | `maxAgeInSeconds(long)` | `maxAge(Duration)` |
| Descendants | `includeSubDomains(boolean)` | `includeSubdomains(boolean)` |
| Preload | `preload(boolean)` | `preload(boolean)` |
| Writer | `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| Request type | `HttpServletRequest` | `ServerWebExchange` |
| Common test | `MockMvc` | `WebTestClient` |

Copying snippets between stacks fails compilation on `includeSubDomains` vs. `includeSubdomains` capitalization or missing `Duration`. Check signatures for your pinned version.

### 19.3. Reactive HSTS Does Not Replace CSRF/CORS

A WebFlux API using JWT bearer tokens has a different CSRF threat model than a cookie-session app. Configuring HSTS never determines whether CSRF can be disabled. Whenever browsers attach cookies automatically on unsafe requests, keep CSRF protection intact.

Similarly, a SPA on `https://portal.example.com` calling `https://api.example.com` still requires a CORS allowlist. Sharing a preloaded parent does not merge two subdomains into the same origin.

### 19.4. Never Infer Browser Preload from WebTestClient Responses

`WebTestClient` can confirm the Reactive chain emits an STS header, yet cannot tell whether hstspreload.org accepted the domain or a specific browser's static preload list carries it. Those belong to **separate verification layers**.

## 20. TLS Termination and Infrastructure: STS Must Have the Right Owner

Typical system:

```mermaid
flowchart LR
    B["Browser with or without preload list"] -->|"Public HTTPS :443"| C["CDN / WAF / Ingress\nTLS termination"]
    C -->|"Internal HTTP or TLS"| A["Spring Boot Servlet/WebFlux"]
    A --> H["Spring Security HSTS writer"]
    H --> C
    C --> B
```

Key reminders:

- Browsers see only **the final HTTPS response** for the hostname they request.
- When proxies terminate TLS, backends may see `http://internal:8080`.
- The Servlet writer checks `request.isSecure()`; the Reactive writer checks secure status on `ServerWebExchange`.
- Valid public TLS does not prove internal hops are encrypted; enforce network policy/TLS/mTLS per threat model.
- A CDN-generated `502` before reaching the backend **never** passes through Spring Security's writer.

### 20.1. Model A: Edge Owns HSTS Policy

The edge owns the public hostname and emits STS on final HTTPS responses, including its own redirects and error responses. To avoid confusion, prevent the backend from emitting a separate HSTS policy.

Minimum requirements:

1. Valid HTTPS listener/cert on the public hostname.
2. Nginx/Ingress/CDN emits STS with approved duration and directives.
3. Header also appears on **HTTPS redirects** if aiming to pass the preload checker.
4. HTTP listener redirects to the same hostname if meeting submission rules, never serving sensitive data.
5. No duplicate STS headers from the app or nested location blocks.
6. Edge-generated 4xx/5xx responses follow consistent policy ownership.
7. Multi-region/CDN POPs emit identical policies.
8. Automated TLS cert renewal/monitoring across all subdomains.
9. Direct backend access restricted per network design.

### 20.2. Model B: App Owns HSTS Policy

Requirements:

1. Edge strips `Forwarded` and `X-Forwarded-*` from untrusted clients.
2. Backend accepts connections only from trusted proxies.
3. Framework/container restores trusted external scheme/host/port before security filters.
4. App emits STS properly on app-handled HTTPS responses.
5. CDN neither strips STS nor adds conflicting headers.
6. App-emitted HTTPS 301/302/307/308 redirects carry STS if the parent applies for preload.
7. Edge errors bypassing the app have a separate coverage plan.

Reference Spring Boot option:

```yaml
# ONLY after verifying the edge trust boundary!
server:
  forward-headers-strategy: framework
```

Servlet provides `ForwardedHeaderFilter`/container integration; WebFlux provides `ForwardedHeaderTransformer`/runtime integration. **Enabling this property never makes untrusted forwarded headers trustworthy.**

### 20.3. Avoid HTTPS Redirect Loops

If a browser preloads `example.com` and sends HTTPS to ingress while the backend still thinks it is HTTP, a redirect filter may return:

```http
HTTP/1.1 302 Found
Location: https://example.com/account
```

for the exact URL the browser already requested, triggering a loop. Preload does not fix external scheme bugs and must never excuse turning off CSRF, firewalls, or security headers. Assign redirect ownership and restore trusted schemes cleanly.

## 21. Nginx: Header Meets Eligibility, Not Yet Enrollment

Example for base domain `example.com` with valid TLS and an HTTP listener:

```nginx
# Educational sample. Enable preload values ONLY after DNS/TLS
# for ALL subdomains have been inventoried and approved.
server {
    listen 80;
    server_name example.com;
    return 308 https://example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate     /etc/tls/example/fullchain.pem;
    ssl_certificate_key /etc/tls/example/privkey.pem;

    # Illustrates header of a preload candidate only.
    add_header Strict-Transport-Security \
        "max-age=31536000; includeSubDomains; preload" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Edge owns HSTS; hide backend copy to prevent duplicates.
        proxy_hide_header Strict-Transport-Security;

        proxy_set_header Host example.com;
        proxy_set_header X-Forwarded-Host example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

**Sample limitations:**

- Not a complete guide for TLS versions/ciphers, rate limiting, backend access controls, or cert lifecycles.
- Another virtual host like `www.example.com` needs its own HTTPS/cert if its DNS record exists.
- Other subdomains must also serve HTTPS; an apex Nginx block does not provision them.
- `add_header ... always` has inheritance/override quirks depending on Nginx version and `location` context; **measure live responses** instead of only reading config files.
- HTTP 308 may not fit every POST client, especially if sensitive payloads already traveled over HTTP; clients must use HTTPS directly.
- Browsers **do not learn STS from HTTP :80 responses**, only over HTTPS.
- **Do not submit** merely because the snippet runs; governance approval, checker verification, and formal submission are still required.

### 21.1. Apex HTTPS Redirects Need Dedicated Inspection

Many architectures canonicalize to `www`:

```text
https://example.com  ->  https://www.example.com
```

If `example.com`'s initial HTTPS response lacks STS, browsers receiving the header only from `www` learn dynamic HSTS for **www**, not the apex. The preload checker requires STS on the base domain's HTTPS redirect. Verify that first hop actually carries the header.

### 21.2. One CDN/Ingress Config Covers Only One Vantage Point

Domains span multiple CDN POPs, geo-routes, and failover regions. If one POP returns one-year STS while another returns `max-age=0` or omits `includeSubDomains`, dynamic policies destabilize. The checker may hit one path while users hit another.

Monitor across regions, hostnames, and response types—not just localhost.

## 22. Technical Verification Must Split into Four Evidence Tiers

### Tier A — Application Header

`MockMvc`/`WebTestClient` confirms Spring Security is configured to emit the header on mocked secure requests; does not verify TLS, preload eligibility, or browser lists.

### Tier B — Public HTTPS and Submission Criteria

`curl`/TLS clients verify certificates, same-host HTTP redirects, STS on HTTPS redirects, and all relevant subdomains. Some requirements need manual verification (internal zones/tenant hosts), not just a public crawler.

### Tier C — Program Status and Upstream List Data

Domain owners use hstspreload.org's **read-only checker/status** to check eligible, pending, included, or removal states. Timestamp every lookup; program acceptance does not prove an older browser has updated.

### Tier D — Browser-Specific Preloaded Behavior

Verify real browser builds and preload lists, isolating:

- Fresh profiles with no dynamic HSTS learned.
- Parent/child dynamic state.
- HTTPS-first mode.
- Static list entries or controlled static policy test setups.
- HTTP access logs proving zero HTTP requests hit the wire.

**Never substitute seeing `preload` in a header for Tier D.**

## 23. Servlet: MockMvc Tests the Directive, Not the List

Assumes an app with `GET /health` returning 200 and a `SecurityFilterChain` configured with `maxAgeInSeconds(31536000)`, `includeSubDomains(true)`, and `preload(true)`.

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletPreloadHeaderTest {

    @Autowired MockMvc mvc;

    @Test
    void secureResponseContainsConfiguredPreloadDirective()
            throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=31536000")))
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("includeSubDomains")))
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("preload")));
    }

    @Test
    void insecureRequestDoesNotTeachBrowserHsts()
            throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
    }
}
```

**Code note:** wrapped `import static` lines formatted for readability must be **joined onto single valid Java lines** before copying into source files. The test assumes a public route with no HTTPS redirect filter diverting HTTP requests onto another branch; otherwise adjust status assertions per policy.

### 23.1. Exact Meaning of PASS

- The app/chain has an HSTS writer emitting the header on mocked secure requests.
- `max-age`, `includeSubDomains`, and `preload` appear as configured.
- Mocked HTTP requests are not used as an HSTS policy source.

**Does not prove**:

- The domain was submitted.
- The domain meets HTTPS criteria across every child host.
- The domain is in static preload lists.
- Browsers use HTTPS prior to the first visit.
- Public ingress TLS certificates are valid.
- Real parent/child policies are cached by browsers.

### 23.2. Unit Testing HstsHeaderWriter to Isolate the DSL

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsPreloadWriterTest {

    @Test
    void headerTokenPresentOnlyWhenConfigured() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(31536000);
        writer.setIncludeSubDomains(true);
        writer.setPreload(true);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        String sts = response.getHeader("Strict-Transport-Security");
        assertThat(sts)
            .contains("max-age=31536000")
            .contains("includeSubDomains")
            .contains("preload");
    }

    @Test
    void httpDoesNotCreateTrustedStsResponse() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setPreload(true);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

This test deliberately focuses on a Java writer class. It has no ability to query hstspreload.org or inspect browser lists.

## 24. Reactive: WebTestClient Tests HSTS Configuration

With `ServerHttpSecurity.headers(...).hsts(...)`, test on a `WebTestClient` wired with `SecurityWebFilterChain`:

```java
@Test
void reactiveHttpsResponseHasPreloadHeaderToken() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .valueMatches(
            "Strict-Transport-Security",
            "^max-age=31536000; includeSubDomains; preload$"
        );
}
```

In your setup, header formatting may vary; if checking directives rather than exact byte formatting, assert each directive individually. Even if the test passes, it proves nothing about whether Chrome/Firefox/Safari added `api.example.com` to static lists.

### 24.1. WebFlux Headers and Reactive Secure Requests

A `WebTestClient` bound-to-application with an HTTPS URI may simply **simulate the scheme** with no TLS handshake. Before concluding, test responses at the public hostname with a TLS client enforcing hostname verification.

If a Reactive service behind a TLS proxy sees only HTTP, the writer omits STS. Fix the trusted external scheme or let the edge emit HSTS; never treat `max-age`/`preload` as forwarding fixes.

### 24.2. Never Turn Tests into Submission Actions

Never write CI integration tests that automatically submit domains to hstspreload.org. Enrollment and removal are external mutations with long-lived consequences that only authorized domain owners may execute. CI should check only **read-only eligibility/evidence** within organizational access policies.

## 25. TLS/Redirect Checklist Using an HTTP Client

Run only against owned or authorized hostnames using harmless GET endpoints. Never send credentials, cookies, or bearer tokens over HTTP.

### 25.1. Step 1 — Base Domain HTTP URL

```bash
curl -sS -D - -o /dev/null \
  http://example.com/health
```

Verify:

- If port 80 listens, responses redirect to **HTTPS on the same hostname** when preparing a preload candidate.
- No private data returned over HTTP.
- No `Location` built from an unvalidated `Host` pointing to an attacker domain.
- Status/`Location` match policy with no loops.

### 25.2. Step 2 — Base Domain HTTPS Response

```bash
curl -v -D - -o /dev/null \
  https://example.com/health
```

Check certificate validation, hostname, duration, directives, and absence of duplicate/conflicting STS. If the base domain redirects over HTTPS, inspect **that redirect response directly**, not just the final landing page.

### 25.3. Step 3 — Prove HTTPS Redirects Carry STS

```bash
curl -sS -D - -o /dev/null \
  https://example.com/
```

**Omit** `-L` by default on this step; you must inspect the initial 3xx response of the HTTPS origin and verify the STS header on that exact hop. Afterward, you can run `-L --max-redirs 8` with a harmless GET to trace the entire redirect chain.

### 25.4. Step 4 — TLS Certificates on Subdomains

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_return_error \
  -verify_hostname api.example.com
```

Check `www`, deep, internal, and tenant hosts per inventory; flags vary across OpenSSL versions. **Never use `curl -k`/`--insecure`** in checks claiming TLS verification passed.

### 25.5. Step 5 — Do Not Treat Inspection Commands as Preload Certificates

These commands provide point-in-time evidence of HTTP, TLS, and headers. They **do not verify the domain sits in source preload lists or browser binaries**.

## 26. Reading Preload Status from Two Separate Sources

### 26.1. Submission Registry

Look up the hostname **you own** at [hstspreload.org](https://hstspreload.org/). Record:

- Exact domain.
- Lookup timestamp.
- Checker/eligibility status.
- Submission status (not submitted, pending, accepted, or removal requested).
- Unmet requirements.
- Source URL and designated owner.

An "eligible to submit" result must **never** be reported as "preloaded."

### 26.2. Browser Build Preload Data

To prove a browser actually ships an entry, inspect **that specific browser build** or supported introspection tools. Some browsers/builds offer transport-security state lookup tools, though UI paths (such as `chrome://net-internals/#hsts` in older docs) can change or disappear across versions.

Never take one test machine's browser result and claim every user's Safari/Firefox/Chrome/Edge has the same list. When inspecting upstream source lists, distinguish **upstream source** from **data bundled in a released browser build**.

### 26.3. Browser Self-Upgrade Alone Cannot Prove Static Preload

Using a clean profile that never received dynamic HSTS is a solid step, yet you still must separate HTTPS-first/default-upgrade and parent policies. Where tooling permits, confirm the static entry source via browser/list introspection. Absent a reliable way to separate them:

- Claiming "the browser used HTTPS before sending any HTTP request" is valid given network evidence.
- **Do not** claim "caused by a static HSTS preload entry" unless that cause is verified.

That is the difference between **observed behavior** and **causal attribution** in security testing.

## 27. Designing Browser E2E Tests: Dynamic HSTS vs. Static Preload

Test across two controlled setups.

### 27.1. Lab A — Hostname Using Only Dynamic HSTS

For example `hsts-lab.example.net`, with valid HTTPS/certs yet **no** static preload or parent HSTS applying.

1. Open a fresh browser profile with no dynamic policy learned.
2. Hit the HTTPS endpoint returning `max-age=300` without the preload token.
3. Enter the HTTP URL for the same hostname hitting a harmless GET endpoint.
4. Observe the browser upgrading to HTTPS pre-network while the dynamic entry remains active.
5. Wait out `max-age` in lab conditions or serve `max-age=0` over valid HTTPS.
6. Observe the browser stops applying **that dynamic entry**, absent other policy sources.
7. Record browser/version/profile/HTTPS-first settings and edge HTTP access logs.

**Purpose:** tests dynamic HSTS and how server headers govern the browser store. It **does not** test preload list updates.

### 27.2. Lab B — Verifying an Actual Preload List Entry

Use a hostname **verified as preloaded in the tested browser/version**, or a test browser build with controlled static HSTS data (if your test harness supports it). Never enroll a production hostname solely for testing.

1. Confirm the static entry and parent/child scope via appropriate sources.
2. Use a test profile holding no relevant dynamic HSTS.
3. Open an HTTP URL on that hostname with a non-sensitive GET.
4. Confirm the browser connects via HTTPS immediately without sending an initial HTTP request.
5. Confirm TLS/certificates are still validated.
6. Distinguish HTTPS-first features from the static entry where possible.
7. Cite the static-status source in the report, not merely a Network screenshot.

### 27.3. Lab C — Header Has `preload` Yet Host Is Not Listed

An **unsubmitted** test hostname can emit:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

After receiving the HTTPS response, that browser learns **dynamic HSTS**. Meanwhile, a separate browser profile that never received the header does not gain a static entry from that `preload` token. If the other profile still upgrades via HTTPS-first, document the real cause.

This directly refutes the misconception that "emitting the directive in the header means preloaded."

### 27.4. Lab D — Preloaded Parent, HTTP-Only Child

On an authorized test domain, simulate or observe a static parent entry (in a suitable test build) covering a child. The browser connects over HTTPS to the child; without valid TLS/cert, the connection fails. **That indicates unready infrastructure, not a reason to tell browsers to ignore certificate errors.**

### 27.5. What Must Tests Never Do?

- Never submit or remove a real domain just to "try it out."
- Never alter preload status of a root domain serving live users without approval.
- Never send session cookies, tokens, or passwords in HTTP test requests.
- Never disable TLS hostname validation.
- Never tamper with permanent browser state in real users' profiles.
- Never equate "our test browser upgraded" with "every client uses preload."
- Never treat static preload tests as proof that CSRF or authorization works.

## 28. Debugging Challenge: Browser Is Preloaded Yet Login Form Still Fails

A SPA setup:

```text
https://portal.example.com
https://api.example.com
```

`example.com` is preloaded with `includeSubDomains`. Browsers upgrade all HTTP URLs automatically. Yet submitting `POST /api/orders` returns 403. A developer blames preload and suggests disabling CSRF.

**Accurate diagnosis:**

- Preload only forces HTTPS before sending requests.
- The browser may lack the CSRF token, the session cookie may be blocked by `SameSite`/`Domain`/`Path`/`Secure`, or the principal lacks permissions.
- CORS preflights may be rejected due to missing origin allowlists or misordered handlers.
- Even with a valid token, if a user tries to access another tenant's order, 403 is the expected authorization denial.
- Preload neither attaches `X-CSRF-TOKEN` nor grants permissions.

### 28.1. Triage Procedure

1. Confirm network requests use HTTPS with valid TLS/certificates.
2. Record method, status, response type, and `Location`—without logging secrets.
3. Inspect cookie attributes and which cookies the browser actually sends (redacting values).
4. Verify CSRF token issuance/refresh after login, logout, and session rotation.
5. Check CORS preflight on the HTTPS API origin.
6. Identify authn, authorization, or CSRF handler exceptions from sanitized server logs.
7. Test valid authorized+tokenized requests separately from missing-token and unauthorized requests.
8. **Never** disable preload, CSRF, or authorization to hide symptoms.

### 28.2. Preload and Cross-Origin CORS

`https://portal.example.com` and `https://api.example.com` remain **two different origins** despite sharing a preloaded parent. `Origin` comprises scheme, host, and port. CORS still requires exact allowlists and credentials policies; never use wildcard `Access-Control-Allow-Origin: *` on credentialed CORS responses requiring specific origins.

### 28.3. Secure Cookies Remain Mandatory

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

HSTS preload does not automatically add `Secure` to cookies. Browsers, preload snapshots, and non-browser HTTP clients differ; cookie and session security require independent enforcement. `HttpOnly` does not replace XSS defenses, and `SameSite` does not replace CSRF validation in all scenarios.

## 29. HTTP Firewall, CSP, and CDNs Must Not Be Overlooked

Preload is a transport policy and does not stop:

- XSS inside HTML/JavaScript validly downloaded over HTTPS.
- Untrusted content rendered in a document lacking CSP.
- Encoded URL/path ambiguity across CDNs, Servlet containers, or WebFlux routers.
- Broken object-level authorization / IDOR across tenants.
- Wrong CDN cache keys leaking user A's content to user B.
- Host header injection or spoofed `X-Forwarded-Host` causing open redirects.
- Session replay when logout fails to invalidate sessions.
- Misconfigured `Content-Type`/MIME sniffing.

**Controls still needed:** CSP on HTML documents, output encoding, `X-Content-Type-Options`, `Cache-Control`, HTTP firewall, CSRF, owner/tenant authorization, session rotation/invalidation, and trusted forwarding.

### 29.1. Mandatory Pre/Post-Preload Test

User Bob lacks permission to view Alice's order. Bob sends:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
```

Even when parent preload enforces HTTPS, the API must deny Bob per ACL/tenant checks. "Secure HTTPS connection" never means "authorized user."

### 29.2. Browser CSP and Mixed Content

Frontends must still configure **`https://`** API base URLs and HTTPS asset URLs. HSTS is not an excuse to keep hardcoded HTTP URLs in app code. CSP `upgrade-insecure-requests` is a separate document-level directive, not equivalent to hostname preload lists.

## 30. HSTS Preload Test Matrix: Separating State and System Layers

The cases below are **test cases to implement**, not executed results. Each record must log browser/build/profile, public hostname, timestamp, environment, and observed evidence.

| ID | Objective | Input / Condition | Expected PASS Evidence |
| --- | --- | --- | --- |
| PL-01 | Basic dynamic HSTS | Clean browser receives HTTPS `max-age=300` | Browser caches entry after response |
| PL-02 | Dynamic first visit | Browser naive to host, starts on HTTP URL | Separates HTTP request/redirect from HTTPS-first |
| PL-03 | Directive does not enroll | Host emits `preload`, unsubmitted | Never claim static preload entry exists |
| PL-04 | Checker eligibility | `max-age<31536000` | Not treated as meeting submission threshold |
| PL-05 | Minimum header | `max-age=31536000; includeSubDomains; preload` | Meets current minimum header threshold |
| PL-06 | Example header | `max-age=63072000; includeSubDomains; preload` | Understood as 2-year example, not minimum |
| PL-07 | Missing directive | Lacks `includeSubDomains` | Fails submission criteria |
| PL-08 | Missing preload | Lacks `preload` | Dynamic HSTS can still work; fails submission |
| PL-09 | Same-host redirect | HTTP :80 on base hostname | `Location` points to HTTPS on **same hostname** when listening on :80 |
| PL-10 | HTTPS redirect carries STS | Base HTTPS returns 301/308 | STS appears on **redirect response**, not just final page |
| PL-11 | Certificate | Invalid TLS cert/SAN | Fails TLS validation |
| PL-12 | Subdomain `www` | `www` DNS record exists | Valid HTTPS/cert for `www` |
| PL-13 | Deep subdomain | `v2.api.example.com` | Valid HTTPS/cert even where shallow wildcard falls short |
| PL-14 | Internal host | `intranet.example.com` resolves internally | HTTPS readiness verified |
| PL-15 | Delegated child | `partners.example.com` to vendor | Still inside tree and needs TLS |
| PL-16 | Future tenant host | Create `tenant-new.example.com` | TLS/cert ready before onboarding |
| PL-17 | CNAME custom domain | `customer.example.net` to same CDN | Do not assume `example.com` parent covers external host |
| PL-18 | Header duplication | Edge and app return conflicting STS | Single owner, one consistent final value |
| PL-19 | Edge status | Public HTTPS 502 | STS matches policy owner |
| PL-20 | Dynamic browser | Receives refreshed STS on same host | Extends per new `max-age` |
| PL-21 | `max-age=0` | HTTPS STS 0 on non-preloaded host | Dynamic entry cleared; no static list inferred |
| PL-22 | Preloaded & `max-age=0` | Static entry remains in browser | Stays HTTPS-only due to static entry |
| PL-23 | Preloaded parent | Child omits STS | HTTP child URL still upgrades to HTTPS |
| PL-24 | Child `max-age=0` | Parent preloaded with `includeSubDomains` | Child remains forced onto HTTPS by parent |
| PL-25 | Status pending | Submitted, not yet in browser build | Reported as PENDING, not PRELOADED |
| PL-26 | Status accepted | Present in upstream source list | Distinguished from un-updated browser builds |
| PL-27 | Browser static entry | Browser build ships the entry | HTTP URL upgrades pre-network with verified policy source |
| PL-28 | Browser HTTPS-first | Profile upgrades HTTP without entry | Not misattributed to preload |
| PL-29 | Removal-ready | Valid HTTPS HSTS **without** `preload` | Meets header condition for removal checker |
| PL-30 | Removal pending | Removal request submitted | Older browsers may still enforce HTTPS |
| PL-31 | Post-removal browser | Updated browser build drops entry | Isolated from dynamic HSTS/ancestor/TLD |
| PL-32 | TLS outage | Preloaded host, broken cert | Browser fails closed; fix cert |
| PL-33 | Port 80 | HTTP URL host :80 | HSTS upgrades to HTTPS :443 |
| PL-34 | Custom port | HTTP URL host :8080 | HSTS preserves port 8080, ignores `PortMapper` |
| PL-35 | Servlet header | `MockMvc.secure(true)` | Header reflects config directives; proves no static list |
| PL-36 | WebFlux header | `WebTestClient` HTTPS exchange | Header matches Reactive DSL; proves no static list |
| PL-37 | Proxy scheme | Public TLS, HTTP backend | STS preserved and no HTTPS redirect loop |
| PL-38 | Forwarded spoof | Client sends `X-Forwarded-Proto: https` | Cannot bypass HTTPS/security decisions |
| PL-39 | Host spoof | Client sends forged `X-Forwarded-Host` | No open redirect or foreign-host policy |
| PL-40 | Browser session | `Secure` and `SameSite` cookies | Auth flow works even when preloaded |
| PL-41 | CSRF | Cookie HTTPS POST missing token | Rejected, state unchanged |
| PL-42 | Authorization | Bob reads Alice's tenant data | Denied despite HTTPS transport |
| PL-43 | CORS | SPA calls cross-origin API | Accurate origin/method/credentials allowlist |
| PL-44 | CSP | HTTPS HTML page with disallowed inline script | CSP still enforced per document |
| PL-45 | HTTP firewall | Encoded/ambiguous URL | Cannot bypass route/object security |
| PL-46 | CDN cache | Two users call same endpoint | No cross-session data leakage |
| PL-47 | Multiple browser builds | Different Chrome/Firefox/Safari versions | List status/behavior tracked individually |
| PL-48 | TLD/ancestor preload | Host has no exact static entry | Traces policy source to ancestor/public suffix |
| PL-49 | Independent dynamic child | Parent drops static, child keeps dynamic | Child can still enforce HTTPS |
| PL-50 | Operational rollback | DNS/TLS and removal plan | Promises no guaranteed removal deadline across all clients |

### 30.1. Which Tool Matches Which Verification?

| Tool | Primary Verification | Must Not Be Inferred |
| --- | --- | --- |
| `HstsHeaderWriter` unit test | Writer formats STS on mocked secure request | Knows nothing about browser lists |
| `MockMvc` | Servlet chain writes header per policy | Performs no TLS handshake |
| `WebTestClient` | Reactive headers on secure exchange | Does not prove browser preload |
| `curl` with TLS validation | Public HTTPS/certs/headers/redirects | Does not prove static browser lists |
| OpenSSL/TLS checker | Certificate hostname/SNI/chain | Does not test HSTS storage |
| hstspreload.org | Criteria/checker/submission/removal status | Sets no SLA for all browsers |
| Browser introspection/build list | Static/dynamic state in that build | Does not represent every client |
| Browser E2E + edge logs | Pre-network upgrade + live behavior | Does not prove cause alone if HTTPS-first is on |
| API/DB integration tests | CSRF/authz/session/cache invariants | Does not replace TLS/preload checks |

### 30.2. Passing Eligibility Is Not Being Shipped

A system can pass **PL-04 through PL-19** and remain **unsubmitted**. Accurate HSTS preload reporting captures state **at a point in time**:

```text
Domain: example.com
HTTPS Header: valid
Submission requirements: met
Submission status: not submitted
Upstream preload list: no verified entry
Chrome release X: no verified entry
Browser first-visit test: HTTP redirect observed / HTTPS-first observed
Conclusion: HSTS header configuration READY; preload NOT PROVEN.
```

Never report "Preload enabled" as a single boolean flag.

## 31. Common Error Diagnosis

| Symptom | Wrong Guess | Real Possibilities to Check |
| --- | --- | --- |
| Header has `preload` yet fresh browser sends HTTP | "Browser ignored the header" | Not submitted / list not in build yet; HTTPS-first differs |
| Scanner marks PASS yet preload checker fails | "Checker bug" | Scanner reads header only; checker verifies certs/subdomains/redirects |
| Adding `preload` produced no visible change | "Preload doesn't work" | Browser already ran HTTPS-first or prior dynamic HSTS |
| Submission succeeded yet older browser skips upgrade | "Server config didn't deploy" | Static list has not reached that browser/release |
| Removed directive yet Chrome keeps forcing HTTPS | "Chrome cache bug" | Static preload entry remains; removal not yet shipped |
| `max-age=0` still forces HTTPS | "Spring Security failed to clear HSTS" | Browser static entry or parent/TLD HSTS |
| Internal host hits TLS error | "HSTS broke SSL itself" | Preloaded parent forced HTTPS onto host missing TLS/cert |
| Deep child cert rejected | "Wildcard must cover every depth" | `*.example.com` does not match deep hostnames |
| Apex HTTPS redirect lacks STS | "STS on final page is enough" | Preload checker requires STS on HTTPS redirects |
| HTTP redirect to `www` rejected by checker | "Any 3xx is valid" | Same-host HTTP→HTTPS requirement on base hostname |
| Public HTTPS has STS, app mock lacks it | "Broken header" | Edge owns policy; backend needs no writer |
| App mock has STS, public CDN lacks it | "Browser bug" | TLS termination, edge stripped/overrode headers |
| HTTPS request loops | "Preload makes browser loop" | Backend sees HTTP behind proxy, emits same-URL redirect |
| Browser shows 307 Internal Redirect | "Server returned 307" | Browser-internal HSTS/HTTPS-first; inspect real wire traffic |
| Child still fails after removal | "Removal didn't run" | Child dynamic entry / other ancestor / broken cert |
| Removal drags on | "Form didn't submit" | Browser release propagation and un-updated clients |
| SPA CORS error | "Preload broke origin" | Wrong HTTPS API URL / CORS allowlist / credentials |
| Post-login POST returns 403 | "HSTS broke CSRF" | Separate CSRF token / session cookie / authorization issue |
| App loses session after host change | "Preload deleted cookie" | Cookie `Domain`/`Path`/`SameSite`/redirect host mismatch |
| HTTPS 502 lacks STS | "HeaderWriterFilter broke" | 502 generated by CDN, bypassing Spring Security |
| Static asset hits mixed content | "Enabling preload is enough" | HTML CSP and HTTPS asset/API URLs need fixing |
| New tenant unreachable | "Domain wasn't preloaded right" | TLS cert provisioning lagged behind hostname activation |

### 31.1. 12-Step Investigation Workflow

1. Record the **public hostname** under test; never infer preload from internal backend hostnames.
2. Check browser/version/profile and any active HTTPS-first/enterprise policies.
3. Determine whether HTTP upgrades come from exact static, ancestor/TLD static, or dynamic child entries.
4. Measure live public HTTPS TLS/certificates (without `-k`).
5. Inspect HSTS headers on the **first HTTPS redirect**, final 200 page, and error pages.
6. Compare `max-age`, `includeSubDomains`, and `preload` against current official rules.
7. Check HTTP :80 same-host redirects whenever a listener exists.
8. Inventory HTTPS/certificates across `www`, deep, internal, and tenant subdomains.
9. Check **submission/removal status** at hstspreload.org.
10. Inspect static lists/bundled policies in **specific browser builds**, not only the checker.
11. For app errors, check trusted forwarding, CSP/CORS/CSRF/cookies/sessions/authorization separately.
12. Fix and add regression tests while noting evidence limits—never just tweak one header line.

## 32. Comprehensive Case Study: Company Wants to "Enable Preload Quickly"

### 32.1. Context

A company operates:

- `example.com`: HTTPS landing page behind CDN.
- `www.example.com`: HTTPS shop frontend.
- `api.example.com`: Spring Security Servlet with sessions and CSRF.
- `events.example.com`: Spring WebFlux Reactive API.
- `legacy.example.com`: HTTP-only app without HTTPS.
- `intranet.example.com`: internal HTTP IT console.
- `tenant-*.example.com`: dynamically provisioned customer subdomains.
- `deep.api.example.com`: deep hostname covered only by `*.example.com`.
- `customer.example.net`: custom domain outside the tree.

A developer adds `preload(true)` to the Servlet API app and announces: "The whole domain is now protected on the first visit." A security scanner reports the STS header is present. The CTO asks to finish preload today and wants instant rollback if anything breaks.

### 32.2. Four-Layer Analysis

**Layer 1 — Header:** `api.example.com` emits the `preload` directive over HTTPS. Browsers visiting the API learn dynamic HSTS **for `api` and its descendants**, not the apex.

**Layer 2 — Submission eligibility:** `example.com` fails subdomain readiness because `legacy`/`intranet` are HTTP-only, `deep.api` lacks a matching cert, and tenant provisioning is unproven.

**Layer 3 — Preload program:** the developer made no request from the domain owner; no evidence exists of base-domain acceptance.

**Layer 4 — Browser behavior:** browsers may upgrade HTTPS via HTTPS-first/dynamic HSTS, with zero basis to claim static preload is distributed.

**Conclusion:** accurate status is **NOT READY / NOT SUBMITTED**, not "PRELOADED."

### 32.3. Feasible Remediation Plan

1. Do not submit the root domain in this state.
2. Keep direct HTTPS on all login/API URLs; public HTTP only redirects/rejects.
3. Deploy valid TLS/certs for `legacy` and `intranet` if staying in the root tree, or relocate hostnames with impact analysis.
4. Fix `deep.api.example.com`'s certificate; `*.example.com` is insufficient.
5. Automate TLS issuance before any tenant host becomes reachable.
6. Audit DNS delegations, custom domains, and future child creation.
7. Pick an HSTS owner per hostname (edge or app) and avoid duplicate policies.
8. Roll out dynamic HSTS in stages while monitoring browser certificate/redirect errors.
9. Weigh preload's incremental benefit against HTTPS-first browsers and slow removal risk.
10. If proceeding, pass the checker/approvals, submit formally, and track list→browser release propagation.
11. Never promise same-day preloading; distribution timelines sit outside Spring Security's control.
12. Keep regression tests for CSRF/CORS/CSP, cookies, sessions, firewall, and tenant authorization.

### 32.4. Acceptance Criteria

| Decision | Acceptance Condition |
| --- | --- |
| Valid header | Public base HTTPS responses and HTTPS redirects emit consistent STS |
| DNS/TLS ready | All descendant hosts serve valid HTTPS with SAN-matching certs |
| Eligibility | Current checker passes; timestamped lookup recorded |
| Authorized submission | Domain owner and security change approval |
| Enrollment | Program evidence confirming accepted/included |
| Browser enforcement | Static entry verified in specific browser builds and HTTP URLs upgrade pre-network |
| Rollback prepared | Cert/TLS recovery capability and removal plan without SLA promises |
| App security intact | CSRF, CORS, CSP, session, authz, and cache tests pass |

### 32.5. Why "Just Change the Header" Is Especially Risky

Some users' browsers may already have cached a one-year header from the API host and retain dynamic HSTS even after disabling the writer. If the parent is later preloaded, removal depends on browser release cycles; static lists are unaffected by `max-age=0`. Rollback can never be decided merely inside one `HttpSecurity` bean.

## 33. Hands-On Exercises

### Exercise 1 — Header vs. Static List

A site emits:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

yet has never submitted to hstspreload.org.

**Question:** will a fresh browser definitely know the static preload policy? What can a browser that already visited the HTTPS site learn?

**Suggested answer:** no static entry is present. A visiting browser learns dynamic HSTS `max-age=63072000` for the host and descendants.

### Exercise 2 — Distinguish Minimum Requirements

Compare two headers:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

**Question:** which one falls below hstspreload.org's current minimum `max-age`?

**Answer:** neither falls below one year. Two years is a common example, not the current mandatory minimum.

### Exercise 3 — Cross-Hostname Redirect

`http://example.com` returns 301 to `https://www.example.com`, while HTTPS apex returns 301 to `www` without STS on the apex hop.

**Question:** will this pass the checker? What needs fixing?

**Hint:** HTTP→HTTPS should stay on the same host on the first hop when listening on :80; the HTTPS apex redirect must include the apex's STS header; `www` also needs TLS.

### Exercise 4 — Chrome Auto-Upgrades URL

A fresh browser receives `http://sample.example.com` and opens HTTPS immediately.

**Question:** what evidence is still missing before concluding static preload?

**Hint:** static list status for that browser/version, parent/TLD entries, dynamic state, and HTTPS-first mode.

### Exercise 5 — HTTP-Only Child

Parent is preloaded with `includeSubDomains`; child lacks TLS.

**Question:** can the child emit `max-age=0` over HTTP to escape the parent?

**Answer:** no. Browsers distrust STS over HTTP, and children cannot erase parent/static policies. Restore TLS on the child or follow planned migration/rollout/removal.

### Exercise 6 — Spring Security

Write Servlet and Reactive beans emitting STS `max-age=31536000; includeSubDomains; preload`. After both integration tests pass, pick the true statement:

- A: Both domains are now preloaded in Chrome.
- B: Both apps are configured to emit the HSTS header per policy.
- C: All internal subdomains hold valid certificates.

**Answer:** B within test scope; A and C require evidence outside the framework.

### Exercise 7 — Removal Differs from max-age=0

A domain owner drops `preload` while keeping `max-age=31536000; includeSubDomains`, then submits a removal request.

**Question:** can an older browser build with the static entry keep forcing HTTPS? Does dynamic policy remain?

**Hint:** yes, static entries can remain in older builds. Browsers receiving the updated HTTPS response also retain dynamic HSTS per positive `max-age`.

### Exercise 8 — Preload and CORS/CSRF

A SPA served from `https://portal.example.com` calls `https://api.example.com` with cookie sessions. The parent is preloaded. POSTs still return 403 when missing CSRF tokens.

**Question:** what should be fixed?

**Answer:** inspect token issuance/replay, cookies, and CORS; never disable CSRF or preload recklessly.

### Exercise 9 — Distinguish Checker vs. Release

The checker reports "pending inclusion," yet the test machine's browser already upgraded HTTP URLs.

**Question:** is this proof the browser already ships the new entry?

**Hint:** no; dynamic HSTS, HTTPS-first, or an ancestor could explain it. Inspect the actual static list source.

### Exercise 10 — Domain Change Lifecycle

You may provision a new child hostname after the parent is preloaded. Design a pipeline creating DNS → certificate → ingress route → backend → browser E2E so no phase exposes a public hostname lacking ready HTTPS.

**Hint:** TLS provisioning and readiness must complete **before** announcing the hostname/route to users.

### Exercise 11 — Nginx and 502

Nginx adds STS to application responses, yet gateway-generated 502 errors omit the header.

**Question:** does this affect preload checker/hardening compliance? Where should it be fixed?

**Hint:** check final responses and edge HSTS ownership; verify `add_header ... always`, inheritance, and WAF/CDN behavior in live tests.

### Exercise 12 — Remediation Priority

A preloaded host has an expired certificate; operations wants to request removal immediately and wait for browser updates.

**Question:** what is the very first step?

**Answer:** **restore a valid certificate/TLS** on the affected hostname. Removal can take multiple browser release cycles and will not rescue users currently facing an outage.

## 34. Checklist for Deciding Whether to Enroll in Preload

- [ ] Understood **the `preload` token in headers is not a static preload entry**.
- [ ] Distinguished eligibility, submission, pending, upstream inclusion, and browser release.
- [ ] Read current hstspreload.org warnings on preload benefits vs. costs.
- [ ] Threat model justifies preload's incremental value over HTTPS/dynamic HSTS/HTTPS-first.
- [ ] Preload decision approved by DNS/domain and security owners, never enabled by default.
- [ ] Valid public HTTPS certificate on the base domain.
- [ ] If listening on HTTP port 80, redirects to HTTPS **on the same host** per program rules.
- [ ] HTTPS redirect responses on the base domain carry STS, not just the final landing page.
- [ ] STS has `max-age >= 31536000`, `includeSubDomains`, and `preload` per current checker.
- [ ] Never confused `63072000` for the sole minimum threshold.
- [ ] Inventoried **all** subdomains: nested, internal, delegated, tenant, and future hosts.
- [ ] `www` has valid HTTPS whenever a DNS record exists.
- [ ] No HTTP-only host is trapped by parent preload without a migration plan.
- [ ] Certificate SANs/wildcard depth match multi-level deep hosts.
- [ ] SNI, public HTTPS listeners, DNS routing, and renewal tested.
- [ ] TLS readiness gate exists when provisioning new hostnames.
- [ ] Accounted for public suffix/TLD or ancestor static entries.
- [ ] Each custom domain outside the parent tree has its own TLS/HSTS policy as needed.
- [ ] One HSTS header owner per public hostname (edge or application).
- [ ] No duplicate/conflicting STS across CDN, Nginx, and Spring Security.
- [ ] HTTPS 200/3xx/4xx/5xx responses verified per owner.
- [ ] Backend behind TLS proxy resolves trusted external scheme when app owns STS.
- [ ] Proxy strips/overwrites `Forwarded`/`X-Forwarded-*` from untrusted clients.
- [ ] No HTTPS redirect loops or wrong host/port in `Location`.
- [ ] Tested version-appropriate Servlet `HstsHeaderWriter` and Reactive `StrictTransportSecurityServerHttpHeadersWriter`.
- [ ] `MockMvc`/`WebTestClient` PASS recorded strictly as **header test**, never preload membership.
- [ ] Checked hstspreload.org checker/status under authorized permissions.
- [ ] Verified static entry in specific browser builds before reporting "preloaded."
- [ ] Browser E2E isolates dynamic HSTS, static preload, and HTTPS-first.
- [ ] Tested browsers with both fresh profiles and HSTS-primed profiles.
- [ ] All SDK/service-to-service clients use HTTPS directly without relying on browser preload.
- [ ] Outage recovery plan handles certificate issues without waiting for removal.
- [ ] Understood removal form requires valid HTTPS HSTS **without the `preload` directive** per current criteria.
- [ ] Never treated `max-age=0` as an immediate static-preload eraser across browsers.
- [ ] Promised no exact removal/propagation deadline across all browsers.
- [ ] Assigned owner to monitor browser releases/list updates after submission or removal.
- [ ] Login forms, OAuth callbacks, and SPA API base URLs use HTTPS from the start.
- [ ] `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path` cookies match session threat model.
- [ ] CSRF continues protecting unsafe cookie-session requests.
- [ ] CORS allowlist is not overly broadened merely because hosts share a parent.
- [ ] CSP and output encoding protect HTML independently of HSTS preload.
- [ ] HTTP firewall/matchers remain intact when updating HTTPS configs.
- [ ] Negative tests cover object/tenant authorization and CDN caching.
- [ ] Logs/traces omit bearer tokens, session IDs, passwords, OAuth codes, and CSRF secrets.
- [ ] Deployment reports state **concrete status**, never "Preload ON" solely from headers.

## 35. Self-Assessment Questions

**1. Does sending `preload` in the HSTS header automatically add a domain to Chrome's static list?**  
No. It is a prerequisite/signal of intent; you still must meet all criteria, submit, be accepted, and wait for distribution in browser builds.

**2. What happens when a browser visits an HTTPS host emitting `preload` before it enters static lists?**  
The browser learns **dynamic HSTS** for `max-age` and `includeSubDomains`; there is no first-visit static preload guarantee yet.

**3. Is `max-age=63072000` the sole minimum threshold for submission today?**  
No. hstspreload.org currently specifies at least `31536000` seconds; 2 years is an illustrative example header.

**4. When base HTTPS redirects to `www`, is STS only on `www` enough?**  
Not under hstspreload.org submission criteria; the base HTTPS redirect response must carry STS.

**5. If HTTP port 80 listens, which redirect target does the program require?**  
HTTP→HTTPS on **the same hostname** per current published requirements.

**6. Does a preloaded parent enforce HTTPS on deep or internal subdomains?**  
Yes when the entry covers descendants, including internal hosts reachable by browsers.

**7. Does child `max-age=0` escape parent preload?**  
No. Clearing the child's dynamic entry does not remove static or ancestor entries.

**8. Does simply dropping `preload` from the header make older browsers forget immediately?**  
No. That satisfies the header prerequisite for requesting removal, yet browser lists still have to update and ship.

**9. Does `max-age=0` delete dynamic HSTS?**  
It clears the host's dynamic entry when delivered over valid HTTPS; it does not delete static preload entries.

**10. Why can a preloaded site become unreachable when its certificate expires?**  
Browsers enforce HTTPS and disallow bypassing certificate errors; TLS/certs must be restored.

**11. Does a browser auto-upgrading an HTTP URL prove preload?**  
No; it could be dynamic HSTS, HTTPS-first, an ancestor/TLD entry, or another policy.

**12. How does Servlet `preload(true)` config differ from submission?**  
Servlet only emits text in the STS header; submission is an external step performed by an authorized owner.

**13. Does WebFlux `hsts(...).preload(true)` update Firefox's list immediately?**  
No. Responses only advertise the directive; browser lists update per vendor release schedules.

**14. Does wildcard TLS `*.example.com` suffice for all descendants of a preloaded parent?**  
No. It generally covers neither the apex nor multi-level nested hostnames.

**15. Does preload merge `api.example.com` and `portal.example.com` into one origin?**  
No. CORS still checks scheme/host/port and requires an accurate allowlist.

**16. Once preloaded, can you drop `Secure` cookies or CSRF?**  
No. Transport policies do not alter cookie, session, or CSRF threat models.

**17. Should a site in "pending inclusion" status be reported as preloaded?**  
No, unless verified in a static entry on relevant browser builds.

**18. During removal, what must come first if a child has broken TLS?**  
Restore valid TLS/certs and serve users; removal propagation is not an emergency fix.

**19. Why does hstspreload.org currently advise against enabling preload by default?**  
The program notes that many browsers already auto-upgrade HTTP navigations, preload adds relatively little over HSTS alone, and both deployment and removal carry substantial operational costs.

**20. What test evidence is sufficient to make a claim about preload?**  
Evidence across **public headers/HTTPS**, **program status**, and **browser build/static policy + behavior**, isolated from dynamic HSTS and HTTPS-first.

## 36. Official Reference Sources and Scope

Preload submission/removal criteria and distribution mechanics can change over time. This lesson reflects policies shown on the program site at writing time; **re-verify directly before live decisions**. Servlet/WebFlux snippets illustrate APIs and are not claimed to be compiled or tested against a specific project.

### 36.1. HSTS Preload and Browsers

- [HSTS Preload List Submission](https://hstspreload.org/) — inclusion criteria, HTTPS/cert rules, same-host redirects, STS on HTTPS redirects, minimum lifetime, and **warning against enabling preload by default**.
- [HSTS Preload List Removal](https://hstspreload.org/removal/) — removal criteria: preloaded/pending domain, valid HTTPS cert, valid HSTS **without the `preload` directive**, and browser update lag.
- [Chromium HSTS documentation](https://chromium.googlesource.com/website/+/HEAD/site/hsts/index.md) — dynamic HSTS vs. preloaded HSTS concepts.
- [Chromium Security FAQ](https://chromium.googlesource.com/chromium/src/+/main/docs/security/faq.md) — browser does not guarantee external list update timelines.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security) — syntax/preload/dynamic HSTS, certificate errors, and parent policies.
- [MDN — TLS/HTTPS guidance](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Transport_Layer_Security) — first-visit downgrade and preload.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797) — standard HSTS semantics, `max-age`/`includeSubDomains`/host matching; preload lists are supplementary.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — redirect statuses, methods, and HTTP request semantics.

### 36.2. Spring Security Servlet/WebFlux

- [Spring Security — Servlet Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — `HttpSecurity.headers()` and HSTS.
- [Spring Security — HstsHeaderWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html) — secure matcher, preload, duration, `includeSubDomains`.
- [Spring Security — HeadersConfigurer.HstsConfig Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/HeadersConfigurer.HstsConfig.html).
- [Spring Security — Reactive Security Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — `ServerHttpSecurity.headers().hsts(...)`.
- [Spring Security — StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet HTTPS Redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html).
- [Spring Security — Reactive HTTPS Redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).

### 36.3. Related Topics to Check Separately

- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy): script/resource restrictions.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): origin allowlist, preflight, and credentials.
- [OWASP HSTS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): responsible HSTS deployment.

**Conclusion:** `preload` in `Strict-Transport-Security` is **a server-emitted directive**, not magic that inserts your domain into static HSTS preload lists. True preload requires **domain eligibility, owner submission and acceptance, list distribution inside browser builds, and browsers enforcing the policy before ever visiting the site**. Before choosing it, weigh the official program's warning: **dynamic HSTS is recommended, yet preloading should not be enabled by default** where modest incremental benefit does not justify slow removal and mandatory HTTPS across every subdomain. Spring Security Servlet/WebFlux and the edge can emit **the right header**, while **browser membership, first-visit behavior, TLS/certificate readiness, and removal propagation** must be verified independently. Even when preloaded, systems must still enforce CSRF, CORS, CSP, HTTP firewall, cookies/sessions, HTTPS trust, and object-level authorization.
