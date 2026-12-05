# includeSubDomains and Subdomain Scope

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection.  
> **Focus:** the `includeSubDomains` directive of `Strict-Transport-Security`, browser hostname-matching rules, independent HSTS policies between parent and child domains, TLS/DNS prerequisites for deployment, and testing with Servlet, WebFlux, reverse proxies, and stateful browsers.

## 1. Opening Scenario: One Small Parent-Domain Change Can Break Multiple Services

An organization operates an e-commerce platform:

- `https://example.com`: main website, managed by the frontend team.
- `https://shop.example.com`: Spring MVC application using session cookies.
- `https://api.example.com`: Spring WebFlux API.
- `https://admin.example.com`: admin portal.
- `http://legacy.example.com`: legacy application without valid HTTPS yet.
- `https://assets.cdn-provider.example.net`: static files on an external provider's domain.

The frontend team adds to `example.com`'s HTTPS responses:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

It is a single header line, yet once a browser **receives** it over valid HTTPS, subsequent HTTP visits to `shop.example.com`, `api.example.com`, `admin.example.com`, and **`legacy.example.com`** can all be **upgraded to HTTPS before hitting the network**.

Outcome: the main site, shop, and API keep working; the HTTP-only legacy app suffers connection/certificate errors. HSTS does not create an HTTPS listener or provision certificates for `legacy`. Once browsers cache a long-lived policy, even deleting the header from `example.com` **does not make browsers forget immediately**.

Meanwhile, `assets.cdn-provider.example.net` is unaffected just because an HTML page references it: it belongs to a completely separate hostname tree.

### 1.1. Shifting the Mindset

Before enabling `includeSubDomains`, do not merely ask:

> "Does our current application have HTTPS?"

The complete operational question is:

> "**Does every hostname in the descendant scope of the HSTS-emitting domain—including services managed by other teams—have valid HTTPS ready along with an operations and rollback plan?**"

### 1.2. Learning Objectives

After this lesson, learners will be able to:

1. Interpret `includeSubDomains` accurately, distinguishing the emitting hostname, parent domain, direct child, multi-level descendant, "sibling" hostname, and external domain.
2. Predict which HTTP URLs browsers upgrade to HTTPS when one or more HSTS entries are active.
3. Avoid confusing HSTS rules with wildcard TLS certificates, DNS wildcards, CORS origins, Cookie `Domain`, `SameSite`, or Java request matchers.
4. Understand that **each host has an independent HSTS entry**, where a parent can cover a child yet a child cannot delete the parent via `max-age=0`.
5. Explain the first-visit gap: a browser that has never received the parent's policy may still be unprotected on a child even when the parent server is configured.
6. Identify `includeSubDomains` risks across DNS delegation, staging/legacy, tenant subdomains, multiple CDNs, and third-party providers.
7. Configure HSTS with Spring Security Servlet, Reactive WebFlux, and the edge, verifying secure-request conditions and trusted forwarding.
8. Build a rollout/rollback roadmap auditing the full hostname tree, TLS/certificates, HSTS store, preload, and remaining HTTP security layers.
9. Execute unit/integration/browser E2E tests for domain matching, duration rules, negative cases, and certificate outages.
10. Prove that a proper HSTS policy never replaces CSRF, CORS, CSP, session security, HTTP firewall, or data authorization.

## 2. What Do HSTS and includeSubDomains Actually Say?

HSTS (HTTP Strict Transport Security), specified in **RFC 6797**, is a policy sent by a hostname inside an HTTPS response. Supporting browsers receive and cache the policy so HTTP URLs within scope switch to HTTPS **client-side before sending requests**.

A baseline header applies only to the emitting hostname:

```http
Strict-Transport-Security: max-age=31536000
```

Extending the policy down to child hostnames:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Adding `preload` signals intent to participate in preload programs:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

**These three lines are alternative examples**, not three simultaneous policies to send at once. Duration figures are illustrative, not a recommendation to enable `preload` on an uninventoried production domain.

### 2.1. A Valueless Directive

`includeSubDomains` is a **valueless directive** in RFC 6797 §6.1.2. It takes effect by **appearing** inside a valid STS header.

```http
# Valid per directive syntax:
Strict-Transport-Security: max-age=300; includeSubDomains
```

Never invent custom variants such as:

```http
# Examples NEVER to use as real config:
Strict-Transport-Security: max-age=300; includeSubDomains=true
Strict-Transport-Security: max-age=300; includeSubDomains=*.example.com
Strict-Transport-Security: max-age=300; excludeSubDomains=legacy.example.com
```

HSTS has no wildcard syntax listing subdomains, and RFC 6797 **has no exclusion directive** such as `excludeSubDomains`.

### 2.2. Where Does HSTS Act in the HTTP Lifecycle?

- **TLS:** the browser connects over HTTPS and validates the certificate, hostname, and trust chain.
- **STS response:** the hostname announces `max-age` and optionally `includeSubDomains`.
- **HSTS store:** the browser saves the entry keyed by the emitting domain name.
- **Subsequent request:** the browser checks whether the target hostname equals an HSTS hostname or lies in the descendant tree of an HSTS ancestor carrying `includeSubDomains`.
- **Internal URI rewrite:** matching HTTP URIs are upgraded to HTTPS **before hitting any proxy or server**.
- **New TLS:** the browser again verifies the certificate on the upgraded target hostname.

`includeSubDomains` does not make the current HTTPS request "more secure" if TLS is already valid; it expands the scope of **the policy for future requests**.

### 2.3. Three Things Never to Infer from a Header

A header does not prove:

1. The browser has ever **seen** an HTTPS response from the parent domain.
2. Every subdomain actually has a valid HTTPS listener and certificate.
3. Every client, SDK, or mobile networking library enforces HSTS like a browser.

A policy existing in server config and a policy **stored in the browser** are two distinct states.

## 3. "Subdomain" Means DNS Labels, Not Arbitrary Substrings

RFC 6797 §8.2 specifies domain matching by **DNS labels**, starting from the rightmost label and comparing ASCII case-insensitively. An HSTS entry can match via:

- **Congruent match:** the target matches the exact stored hostname.
- **Superdomain match:** the stored name is an ancestor of the target hostname along label boundaries.

Suppose a browser knows HSTS for `secure.example.com` with `includeSubDomains`.

| Target URL Hostname | Matches? | Reason |
| --- | --- | --- |
| `secure.example.com` | **Yes** | Exact match with emitting host |
| `login.secure.example.com` | **Yes** | One child label to the left |
| `a.b.secure.example.com` | **Yes** | Multiple child levels |
| `SECURE.EXAMPLE.COM` | **Yes** | DNS matching is ASCII case-insensitive |
| `example.com` | **No** | **Parent** domain, not a descendant |
| `api.example.com` | **No** | "Sibling" host of `secure` |
| `notsecure.example.com` | **No** | Does not share the `secure` label boundary |
| `badsecure.example.com` | **No** | Contains substring "secure", not label `secure` |
| `secure-example.com` | **No** | Different domain |
| `secure.example.com.attacker.net` | **No** | Actual suffix is `attacker.net` |
| `secure.example.net` | **No** | Different TLD/domain branch |

**This is hostname label matching**, not a naive `host.endsWith("example.com")` missing a dot boundary. Proxy configs, app code, and other security controls must likewise avoid boundary-less suffix matching.

### 3.1. Distinguish Descendants from Siblings Sharing a Parent

For example, `shop.example.com` and `api.example.com` are **sibling** hostnames. A policy emitted from `shop.example.com` with `includeSubDomains` cascades down to:

```text
cart.shop.example.com
checkout.cart.shop.example.com
```

Yet does not spread sideways to:

```text
api.example.com
admin.example.com
legacy.example.com
```

To affect **sibling hostnames as well**, the browser must receive a policy with `includeSubDomains` from parent `example.com`, or each hostname must emit HSTS individually.

### 3.2. Never Mistake "www" for the Root Domain

`www.example.com` is a subdomain of `example.com`. If only `www.example.com` emits STS `includeSubDomains`, the browser policy covers neither `example.com` nor `api.example.com`.

This is a frequent mistake when a CDN adds HSTS on the `www` host and operations assumes the apex root is covered.

### 3.3. The ".example.com" Boundary Matters

In security code validating hosts, never write:

```java
// Example of flawed reasoning; this is NOT the HSTS algorithm:
boolean unsafe = host.endsWith("example.com");
```

This expression mistakes `notexample.com` for `example.com`. When implementing hostname checks elsewhere, use **exact** matching or dot-bounded label matching alongside standard canonical host/IDNA handling.

Browsers already implement RFC HSTS domain matching. **There is no need to write a custom Java HSTS matcher trying to mimic browser storage.**

## 4. Domain Tree: Downward Enforcement

Consider when **the browser has received STS with `includeSubDomains` from `example.com`**:

```mermaid
flowchart TD
    ROOT["example.com\nHSTS: includeSubDomains"] --> WWW["www.example.com\nCovered"]
    ROOT --> SHOP["shop.example.com\nCovered"]
    ROOT --> API["api.example.com\nCovered"]
    ROOT --> LEGACY["legacy.example.com\nCovered, even if HTTP-only"]
    API --> V2["v2.api.example.com\nCovered multi-level"]
    SHOP --> PAY["checkout.shop.example.com\nCovered multi-level"]
    OTHER["example.net\nOutside tree"] -. "unaffected by ROOT policy" .- ROOT
```

The diagram shows **browser-side HTTPS selection rules**, without guaranteeing that every hostname in the tree exists in DNS or holds a valid certificate.

### 4.1. Does the Browser Create a New Entry for Every Child?

Not necessarily. RFC §§5.3 and 8.1.1 describe HSTS storage keyed by policy-emitting hostnames. The browser stores **the `example.com` entry** with its `includeSubDomains` flag; when a user navigates to `api.example.com`, the browser performs a **superdomain match**.

A child gets **its own entry** only if it emits STS itself and the browser receives it over valid HTTPS (or via another mechanism such as preload).

### 4.2. Never Confuse "All Subdomains" with Wildcard DNS Provisioning

`includeSubDomains` does not:

- Create `A`, `AAAA`, or `CNAME` DNS records.
- Generate wildcard DNS like `*.example.com`.
- Issue wildcard TLS certificates.
- Open HTTPS listeners on child hosts.
- Convert an HTTP server listening on 8080 to TLS.
- Verify domain ownership across teams or vendors.
- Configure proxy routes to backends.

It only causes browsers to **refuse plaintext HTTP for matching target hostnames** while the policy remains active.

### 4.3. Even Subdomains That Do Not Exist Yet Can Be Affected Later

HSTS policies are evaluated **whenever a browser prepares to load an HTTP URL**. If you enable one-year `includeSubDomains` this year and create `new-service.example.com` next year, browsers holding the parent policy will **enforce HTTPS on the very first visit to the new child host**.

Hence inventories must include **future hostname creation workflows**, not just today's DNS snapshot.

## 5. Policy Placement Comparison Across Three Points

Three options that look similar yield completely different scopes:

| STS-Emitting Host | Header | Scope Enforced by a Primed Browser |
| --- | --- | --- |
| `example.com` | `max-age=31536000` | Only `example.com` |
| `example.com` | `max-age=31536000; includeSubDomains` | `example.com` and all descendants |
| `www.example.com` | `max-age=31536000; includeSubDomains` | `www.example.com` and `www`'s descendants, **not `api.example.com`** |
| `shop.example.com` | `max-age=31536000; includeSubDomains` | `shop.example.com`, `cart.shop.example.com`, ... |
| `api.example.com` | `max-age=31536000` | Only `api.example.com` |
| `deep.api.example.com` | `max-age=31536000; includeSubDomains` | `deep.api.example.com` and `deep`'s descendants; does not climb up to `api.example.com` |

### 5.1. "Present in Server Headers" Is Not Yet "Present in Browsers"

Suppose DNS holds:

```text
example.com
www.example.com
```

`example.com` is configured with HSTS `includeSubDomains`, yet in real user journeys all links and bookmarks point directly to `https://www.example.com`. If a browser has never received an HTTPS response from `example.com`, it **has not learned the apex's dynamic policy**.

Therefore `www.example.com` **should also emit its own HSTS** to protect users visiting it directly. MDN and RFC 6797 explicitly highlight this scenario.

### 5.2. Policies Never Climb Upward from Child to Parent

A child cannot publish HSTS for its parent via the child's own STS header. For example, a service at `tenant.example.com` cannot make browsers store a dynamic HSTS entry for `example.com` via STS from `tenant`.

This prevents a child site from altering the parent domain's policy via standard HSTS. Conversely, parent owners wield broad impact over children, carrying higher governance responsibility.

## 6. Scenario Where Browser Never Visited Parent: First-Contact Gap

This is the biggest pitfall when tests only check headers on `example.com`.

```mermaid
sequenceDiagram
    participant B as Fresh browser
    participant A as example.com (parent)
    participant C as shop.example.com (child)
    Note over A: Parent already configured STS includeSubDomains
    Note over B: Browser never received HTTPS response from A
    B->>C: User types http://shop.example.com
    Note over B,C: No parent dynamic policy yet to upgrade URL
    C-->>B: HTTP redirect or response per child policy
    B->>A: Later visits HTTPS example.com
    A-->>B: STS max-age=...; includeSubDomains
    Note over B: Caches parent policy
    B->>B: User types http://shop.example.com again
    B->>C: Direct HTTPS, no initial HTTP request sent
```

**Note:** real browsers may have HTTPS-first, preloaded HSTS, or child-specific policies. The diagram assumes they **are absent** to isolate dynamic parent HSTS.

### 6.1. How to Narrow the Gap?

- Emit STS from **the subdomains themselves** serving sites/APIs over valid HTTPS.
- Use HTTPS URLs, links, forms, and API base URLs from the start.
- Ensure public HTTP only redirects/rejects, never serving personal data.
- Set `Secure` cookies and proper session protections.
- Consider preload **only after all subdomains are ready and approved**.
- Maintain TLS/certificates on both the apex and subdomains rather than relying solely on apex redirects.

### 6.2. Why Should Each Child Still Emit Its Own Policy Even When Parent Has includeSubDomains?

If a browser visits only the child and never the parent, it can learn the **child policy** without knowing the parent. If it learned the parent yet the parent expires before the child, the child's own entry continues protecting the child.

You do not necessarily have to enable the Spring Security writer on every host if the edge emits STS cleanly per hostname under unified ownership. What matters is that **each hostname's HTTPS responses** deliver the intended policy, not that every backend runs its own writer.

## 7. Parent and Child Policies Are Stored Independently

RFC 6797 §5.3 specifies that browsers store HSTS policies **separately per emitting hostname**. A parent entry and a child entry can hold different `max-age` and `includeSubDomains` values; one entry does not overwrite the values or expirations of another.

Example cached state in a browser:

```text
Host entry #1:
  hostname = example.com
  max-age  = 604800
  includeSubDomains = true

Host entry #2:
  hostname = api.example.com
  max-age  = 86400
  includeSubDomains = false

Host entry #3:
  hostname = admin.example.com
  max-age  = 31536000
  includeSubDomains = true
```

Assuming all three are still active:

| Target HTTP URL | Which Entry Triggers HTTPS Upgrade? |
| --- | --- |
| `http://example.com` | Entry #1 (exact) |
| `http://api.example.com` | Entry #1 (ancestor) and #2 (exact) |
| `http://v2.api.example.com` | Entry #1 (ancestor), **not #2** because #2 excludes children |
| `http://admin.example.com` | Entry #1 (ancestor) and #3 (exact) |
| `http://deep.admin.example.com` | Entry #1 (ancestor) and #3 (ancestor) |
| `http://legacy.example.com` | Entry #1 (ancestor), even if `legacy` never emitted STS |
| `http://example.net` | None of these three entries |

### 7.1. A Child Cannot "Opt Out" of an Active Parent

`api.example.com` sends:

```http
Strict-Transport-Security: max-age=0
```

A browser receiving this over valid HTTPS deletes **`api.example.com`'s own dynamic entry**. Yet `example.com`'s entry still has `includeSubDomains`. Thus `api.example.com` **stays HTTPS-only under the parent**.

There is no child "HSTS exception" to override an ancestor with a shorter `max-age` or `0`.

### 7.2. Does Parent `max-age=0` Delete Child Policies?

No. When `example.com` sends over HTTPS:

```http
Strict-Transport-Security: max-age=0
```

it deletes **`example.com`'s entry** and that entry's `includeSubDomains` flag. Independent entries for `api.example.com` or `admin.example.com` **are not deleted**.

### 7.3. When One of the Two Policies Expires

Suppose parent and child were learned at different times:

| State | Parent `example.com` | Child `api.example.com` | HTTPS Enforced for `api.example.com`? |
| --- | --- | --- | --- |
| A | Active, `includeSubDomains=true` | Active | Yes |
| B | Active, `includeSubDomains=true` | Expired | Yes, via parent |
| C | Expired | Active | Yes, via child exact match |
| D | Expired | Expired | No HSTS from these two entries; preload/HTTPS-first may still apply |
| E | Active, `includeSubDomains=false` | Expired | Not covered by this parent |
| F | Active, `includeSubDomains=false` | Active | Yes, via child exact match |
| G | Active, `includeSubDomains=true` | Child just sent `max-age=0` | Yes, via parent |
| H | Parent just sent `max-age=0` | Child active | Yes, via child |

**Each entry is an independent timer.** Never compute child expiration by adding or subtracting the parent's `max-age`.

## 8. Browser Algorithm Model for Practicing Reasoning

A **simplified** model to help reason about hostname selection:

```text
hstsEntries = Map<domainName, {
    expiresAt,
    includeSubDomains,
    source: dynamic
}>

shouldUpgradeHttp(host, now):
    if host is an IP literal:
        return false   // RFC 6797 does not store IP-literals as HSTS Hosts

    for each unexpired HSTS entry e:
        if equalDnsLabels(host, e.domainName):
            return true
        if isStrictSubdomainByDnsLabels(host, e.domainName)
           and e.includeSubDomains:
            return true

    if preloadListCovers(host):
        return true

    return false   // Ignores HTTPS-first, extensions, browser policies
```

This model is not Chrome/Firefox/Safari source code and omits full IDNA normalization, ports, internal browser policies, and storage/eviction details. **Never copy it as a hand-rolled security-critical hostname parser in application code.**

### 8.1. Why Match by DNS Labels?

Consider these pairs:

```text
Known HSTS Host: example.com
Given host:      api.example.com          -> superdomain match
Given host:      notexample.com           -> no match
Given host:      example.com.attacker.tld -> no match

Known HSTS Host: shop.example.com
Given host:      cart.shop.example.com    -> superdomain match
Given host:      api.example.com          -> no match
Given host:      shop.example.com         -> congruent match
```

Label-by-label checks prevent classic boundary-less string-suffix bugs and hostname mis-evaluation in URLs.

### 8.2. Never Infer from CNAMEs or Shared IPs

`assets.example.com` might CNAME to `cdn.vendor.example.net`. HSTS matching for `https://assets.example.com` inspects **the URL's hostname `assets.example.com`**, never substituting the DNS CNAME target to apply `example.com` policies.

Likewise, two hostnames resolving to the same IP do not share HSTS entries. URL hostnames and TLS identities remain distinct.

### 8.3. DNS Delegation Does Not Stop includeSubDomains

If the owner of `example.com` delegates `customers.example.com` or `tenant.example.com` to partners via NS/CNAME records, those hosts **remain descendants by hostname**. Browsers holding `example.com; includeSubDomains` still enforce it, even though the backend, cloud account, or child DNS zone belongs to another entity.

This is why `includeSubDomains` requires approval at **the domain-wide owner level**, not just the apex marketing-site team.

## 9. What HSTS Does Not Change When Expanding Scope

| Subject | Does HSTS Modify It Directly? | Implication |
| --- | --- | --- |
| DNS A/AAAA/CNAME/NS | No | DNS resolves per its own records |
| TLS certificate SAN | No | Child hosts still need matching hostname certs |
| TLS listener/port | No | Server/proxy must serve HTTPS on target port |
| HTTP method | No | POST stays POST when browser upgrades pre-network |
| Application authorization | No | Users still require tenant/owner checks |
| Cookie `Domain`/`Path` | No | Cookie scoping is independent |
| Cookie `Secure`/`HttpOnly`/`SameSite` | No | Browsers enforce separate cookie policies |
| CORS origin | No | Different hostnames still have different origins |
| CSP source list | No | Script/frame policies apply per document |
| HTTP firewall | No | Path parsers and normalization remain required |
| Reverse proxy path rewrites | No | Chain/app matchers may differ from public paths |
| Backend HTTP behind TLS edge | No | HSTS never encrypts internal hops |
| CDN cache key | No | HSTS does not stop cross-user cache leaks |
| Browser profile history | Related, not directly managed | Dynamic store is an independent browser state |

### 9.1. HSTS Has No Automatic Alignment with Wildcard Certificates

A `*.example.com` certificate typically matches only **one label deep** like `api.example.com`, neither matching `deep.api.example.com` nor `example.com` unless listed in SANs. Deeper hosts need explicit SANs or deeper wildcard certs per TLS rules.

Meanwhile, `includeSubDomains` spans **unlimited label depths**. Consequently, a browser can demand HTTPS for `deep.api.example.com` while a `*.example.com` certificate **fails validation** for that host.

### 9.2. Wildcard DNS Is Neither Wildcard TLS Nor Wildcard HSTS

A `*.example.com` DNS record resolves many names; it makes neither certificates nor HSTS valid for every nested name. Conversely, `includeSubDomains` applies even to a subdomain **lacking any DNS record**, causing failures before reaching any server.

Each layer has independent criteria:

```text
DNS: does target name resolve to an endpoint?
TLS: does endpoint serve HTTPS with a matching cert for that hostname?
HSTS: does browser hold a policy forcing HTTPS for that name?
Spring Security: did request enter the right chain with valid permissions?
```

## 10. HSTS Applies by Hostname, Unbounded by Port or Path

Once `example.com` is a Known HSTS Host in a browser, transport enforcement applies across that host per RFC rules, not just a single path.

Example `api.example.com` covered by parent `includeSubDomains`:

| Initial HTTP URL | Browser HSTS Behavior | Condition |
| --- | --- | --- |
| `http://api.example.com/users` | `https://api.example.com/users` | Default HTTPS port |
| `http://api.example.com:80/users` | `https://api.example.com:443/users` | Port 80 switches to 443 |
| `http://api.example.com:8080/users` | `https://api.example.com:8080/users` | Non-80 port preserved |
| `http://api.example.com:8443/users` | `https://api.example.com:8443/users` | Does not use Servlet `PortMapper` |
| `http://v2.api.example.com/users` | `https://v2.api.example.com/users` | Parent `includeSubDomains` covers deep hosts |
| `https://api.example.com/users` | Stays HTTPS | No HTTP scheme to upgrade |

### 10.1. Do Not Confuse with Servlet PortMapper

Spring Security Servlet can use `PortMapper` when generating **server-side HTTP→HTTPS redirects**; HSTS is applied by browsers **before sending requests** using RFC port rules, never consulting the backend's `portMapper(8080→8443)`.

When testing an HSTS host, `http://host:8080` turns into HTTPS **on port 8080**, failing if port 8080 speaks only HTTP. This is a major pitfall when enabling `includeSubDomains` across services or dev ports.

### 10.2. No Per-Route Exceptions

HSTS cannot express "cover `/admin/**` but skip `/health`." Once a browser caches a host policy, it applies to that hostname across all paths, including paths served by other apps on the same host.

In application routing, Spring Security's `securityMatcher` and `requestMatchers` only select **requests within security chains**, never restricting browser HSTS scope once learned.

## 11. Distinguishing includeSubDomains from Preload

Dynamic HSTS has a limitation: the browser must **have already received the header** over valid HTTPS from the emitting host.

Preload distributes a built-in HSTS hostname list through browser releases to close the first-visit gap. The directive:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

does not automatically place a site onto the preload list. A host must satisfy **eligibility, submission, and distribution** per the active program, such as [HSTS Preload List Submission](https://hstspreload.org/).

### 11.1. Why Does Enabling includeSubDomains Not Require Preload?

- You can emit dynamic HSTS with `includeSubDomains` **without** `preload`.
- You can emit dynamic HSTS for a single hostname without descendants.
- Preload enforces stricter scope/TTL and program requirements.
- Preload rolls back much more slowly: sending `max-age=0` does not immediately strip packaged browser entries.

Never add `preload` merely to satisfy a lint or scanner rule; obtain DNS/domain owner approval and a long-term plan first.

### 11.2. A Preloaded Hostname Changes Test Outcomes

If `example.com` is already preloaded with descendants, a fresh browser profile will force `legacy.example.com` onto HTTPS without ever visiting the apex. If a test aims to prove **dynamic** HSTS from an apex header, use a lab hostname **with neither preload nor ancestor policies** to isolate results.

### 11.3. HSTS Is Not a Policy for "Every Client"

Many HTTP client libraries store no HSTS; `curl` can use its own HSTS store when explicitly enabled in supporting versions, yet must never be assumed identical to Chrome. Mobile SDKs and service-to-service clients must enforce HTTPS/TLS verification by contract, independent of whether a user visited the apex.

## 12. max-age Lifetime and includeSubDomains Scope

Under RFC 6797, browsers record per emitting hostname:

- Domain name.
- Expiration timestamp computed from policy `max-age` upon receipt.
- Whether `includeSubDomains` is asserted.

Example:

```http
Strict-Transport-Security: max-age=604800; includeSubDomains
```

A browser receiving this over HTTPS on `example.com` at `t0` treats `example.com` and its descendants as covered until roughly `t0 + 604800 seconds`, absent a subsequent update, clear, or special handling.

### 12.1. Refreshing the Parent Policy

If the browser receives `max-age=604800; includeSubDomains` from `example.com` again 3 days later, the **parent entry's** expiration resets from that new receipt. Independent child entries **do not automatically extend** just because the browser received the parent header.

### 12.2. Refreshing a Child Policy

If the browser receives a new STS header only from `api.example.com`, it updates **`api`'s entry**, leaving `example.com`'s expiration and `includeSubDomains` flag unchanged. Storage updates are scoped to the emitting hostname.

### 12.3. What If includeSubDomains Is Removed from the Parent?

Suppose the parent emitted:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

and later changes to:

```http
Strict-Transport-Security: max-age=86400
```

A browser **receiving the new header over valid parent HTTPS** updates its parent entry to the new duration and **`includeSubDomains=false`**. Browsers that have not revisited the parent retain the previously cached policy, continuing to cover descendants until expiry.

**Never claim "we disabled `includeSubDomains` for all users" merely because new server config deployed.**

## 13. max-age=0 and Revocation Across Domain Levels

A valid STS response over HTTPS:

```http
Strict-Transport-Security: max-age=0
```

instructs the user agent to stop treating **the host emitting that response** as a Known HSTS Host in dynamic storage. Consequences across parent/child policies:

| Host Emitting `max-age=0` | Entry Deleted | Entries **Not** Deleted |
| --- | --- | --- |
| `example.com` | `example.com`'s dynamic policy, including its `includeSubDomains` flag | Independent entries for `shop.example.com`, `api.example.com` |
| `api.example.com` | `api.example.com`'s dynamic policy | Parent `example.com`, other siblings |
| `v2.api.example.com` | `v2.api.example.com`'s dynamic policy | `api.example.com` and `example.com` |
| `shop.example.com` | `shop.example.com`'s dynamic policy | `checkout.shop.example.com` if child stored its own entry |

**RFC 6797 provides no "child opt-out from parent HSTS" directive.**

### 13.1. When HTTPS Is Broken, Clearing Policy Is Not Instant

If browsers force HTTPS for `legacy.example.com` while that host lacks a valid HTTPS listener or certificate, browsers cannot fetch a valid HTTPS STS response from `legacy` to clear `legacy`'s own entry; and even if cleared, the parent still applies.

Priority steps to restore availability safely:

1. Restore valid HTTPS listeners/certificates for the affected hostname.
2. Identify **policy sources**: parent, child, preload, or multiple.
3. Update policies on the **entry-emitting host** where needed and possible.
4. Remember offline browsers or clients that never revisit keep stale state.
5. If preloaded, follow the preload removal workflow and account for its distribution delay.

Never simply add an HTTP redirect expecting HSTS browsers to hit HTTP and see it: once HSTS is cached, browsers do not send the initial HTTP request.

### 13.2. A Child Emitting max-age=0 Does Not Make the Parent "Forget"

Operationally impactful case:

```text
example.com
  max-age=31536000; includeSubDomains
  already cached by browser

legacy.example.com
  max-age=0
  received by browser over HTTPS
```

The browser deletes `legacy`'s dynamic entry yet still forces HTTPS due to the parent entry. This is by design, not a bug in Spring Security's writer or CDN caching.

## 14. Deploy HSTS by Hostname, Not by "Single Service"

One service can sit behind multiple hostnames; one hostname can proxy to multiple services:

```text
example.com             -> CDN landing
shop.example.com        -> Spring MVC
api.example.com         -> Spring WebFlux
static.example.com      -> Object storage/CDN
users.example.com       -> Identity provider frontend
legacy.example.com      -> Legacy app
tenant-a.example.com    -> Tenant/customer A
tenant-b.example.com    -> Tenant/customer B
status.example.com      -> External provider
```

Enabling `includeSubDomains` at the apex is **organizational**: it governs hostnames along DNS boundaries **regardless of backend framework**.

### 14.1. Commonly Missed Host Groups During Inventories

- Staging/sandbox/test/preview names.
- SaaS custom hostnames and partner portals.
- Subdomains delegated via NS to third parties.
- Seasonal vanity sites and campaign microsites.
- v1 APIs and legacy admin consoles.
- Static asset/redirect endpoints and download/media hosts.
- OAuth/OIDC login and callback hosts.
- Health/observability UIs exposed beyond private networks.
- New subdomains provisioned after rollout.
- Hostnames serving HTTP on custom ports.
- Non-web hosts that still expose an HTTP admin UI.
- Wildcard routing issuing tenant names dynamically.
- Regional reverse proxies and CDN error domains.

A subdomain used solely for **SMTP/SSH/non-HTTP** is not directly governed by HSTS for those protocols, since HSTS targets HTTP URIs. However, if that hostname also exposes an HTTP admin page or webmail, its web surface is affected. Never over-claim that "HSTS turns every TCP protocol into TLS."

### 14.2. NS Delegation Is Not an HSTS Exception

Suppose `client.example.com` is delegated to a customer via DNS delegation. The hostname still sits beneath `example.com`. Browsers with parent `includeSubDomains` enforce HTTPS when customers visit `http://client.example.com`.

This creates cross-team/partner liability: parent operators can inadvertently **enforce HTTPS on domains managed by external parties**.

### 14.3. There Is No "Skip Legacy" Header on Legacy

If `legacy` lacks TLS support, realistic options are:

- Upgrade `legacy` to valid HTTPS.
- Terminate HTTPS at a reverse proxy in front of `legacy` per threat model, protecting the internal hop appropriately.
- Move `legacy` to a hostname **outside the parent HSTS tree** after architectural review.
- Defer `includeSubDomains` at the parent.
- Plan migration/retirement with the application owner.

Putting `max-age=0` on `legacy` **does not disable the parent policy**.

## 15. TLS Certificates: includeSubDomains Is Far Broader Than One Wildcard

A common inventory mistake is holding a `*.example.com` certificate and assuming it is safe to enable `includeSubDomains` tree-wide.

| Hostname | Is a `*.example.com`-Only SAN Cert Usually Valid? | Does Parent `example.com` HSTS with `includeSubDomains` Apply? |
| --- | --- | --- |
| `example.com` | **No**, requires apex name separately | Yes |
| `www.example.com` | Yes, one label | Yes |
| `api.example.com` | Yes, one label | Yes |
| `deep.api.example.com` | **No**, two labels deep | Yes |
| `v2.deep.api.example.com` | **No**, even deeper | Yes |
| `example.net` | No | No (from `example.com` parent) |

**There is no 1-to-1 correspondence between wildcard TLS certificate scope and `includeSubDomains` scope.**

### 15.1. What Must a TLS Inventory Cover?

1. DNS for every hostname.
2. SNI routing and real HTTPS listeners.
3. Certificate SAN/wildcard matching for each exact host.
4. Trust chains, expiration dates, and renewal automation.
5. Non-443 HTTPS ports if any clients use them.
6. Redirects/canonical hosts and forwarded schemes.
7. CDN TLS termination and upstream security.
8. Procedures when hosting providers swap certs or edge deployments.
9. TLS for newly onboarded tenant subdomains.
10. Failover regions matching production certs and routing.

If parent HSTS forces browsers onto TLS for a host failing any of these checks, user agents refuse connections and **disallow certificate-error bypasses** unlike non-HSTS hosts.

### 15.2. Never Confuse "TLS Reachable" with "Valid TLS"

Connecting to `https://deep.api.example.com` and completing a TCP/TLS handshake with a mismatched hostname certificate is still a **failure**. Use an HTTPS client enforcing certificate + hostname verification—never pass `curl -k` to mark PASS.

## 16. HSTS in Spring Security Servlet: Configuring Subdomain Scope

In Spring Security Servlet, `HstsHeaderWriter` emits the HSTS header when requests are deemed **secure** by default. Writer Javadoc specifies defaults:

- `max-age`: roughly one year (`31536000` seconds).
- `includeSubDomains`: `true`.
- `preload`: `false`.
- Emit condition: `ServletRequest.isSecure() == true` by default.

Know these defaults **before calling `withDefaults()`**, because an organization's root hostname can accidentally emit `includeSubDomains` even when a developer never called the setter.

### 16.1. Do Not Enable includeSubDomains While HTTP-Only Legacy Exists

Cautious configuration for a host rolling out gradually:

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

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
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated()
            )
            .build();
    }
}
```

**Context:** the application is tasked with emitting HSTS on its own hostname, requiring an HTTPS listener or trusted proxy metadata so requests appear secure. `86400` is an illustrative staging/trial value, **not** a fixed mandate for every production host.

Once domain owners complete child inventories, switch to:

```java
.httpStrictTransportSecurity(hsts -> hsts
    .maxAgeInSeconds(31536000)
    .includeSubDomains(true)
    .preload(false)
)
```

and continue testing browsers, proxies, and TLS. `includeSubDomains(true)` matters only when browsers receive HTTPS responses from **the hostname Spring Security serves**, not some arbitrary hostname in unrelated metadata.

### 16.2. Do Not Configure by Servlet Path and Misread Browser Scope

Suppose only the `/login` chain emits STS over HTTPS:

```java
http.securityMatcher("/login/**")
    .headers(headers -> headers
        .httpStrictTransportSecurity(hsts -> hsts
            .includeSubDomains(true)));
```

Once a browser learns HSTS from a `https://shop.example.com/login` response, it enforces the policy across **all of `shop.example.com` and `shop`'s children** while valid, not only `/login`. Using `securityMatcher` to restrict where headers are written **does not** scope client HSTS by path.

**Inverse pitfall:** browsers that never hit `/login` will not receive STS if other chains omit it. That is why hostname-level ownership (often at the edge) and multi-route testing are recommended.

### 16.3. Why Does permitAll Not Drop HSTS?

`permitAll()` in `authorizeHttpRequests` only governs access control; requests still traverse the security chain and header writers unless bypassed. Conversely, `web.ignoring()` skips Spring Security on a route; if the app owns HSTS, those responses may lose STS.

**Never use `web.ignoring` as a trick to "exempt a subdomain from HSTS."** Browser-cached HSTS still applies by hostname even when the backend skips filters.

## 17. HstsHeaderWriter: When Is Direct Java API Tuning Needed?

Official Servlet class:

```java
org.springframework.security.web.header.writers.HstsHeaderWriter
```

Setters:

```java
HstsHeaderWriter writer = new HstsHeaderWriter();
writer.setMaxAgeInSeconds(86400);
writer.setIncludeSubDomains(false);
writer.setPreload(false);
// Default secure condition remains intact.
```

Usually `HttpSecurity.headers(...).httpStrictTransportSecurity(...)` is easier to govern. When registering a custom `HeaderWriter`, avoid registering two writers emitting conflicting STS policies.

### 17.1. Be Careful with requestMatcher

`HstsHeaderWriter.setRequestMatcher(RequestMatcher)` controls **which requests receive the header**; it does not alter browser subdomain-matching algorithms. If using a custom matcher, retain `request.isSecure()` and allowlist only ingress-validated hostnames.

```java
RequestMatcher trustedSecureHost = request ->
    request.isSecure()
    && "shop.example.com".equalsIgnoreCase(request.getServerName());
```

Here `shop.example.com` is one concrete policy hostname, **not** a wildcard for `*.example.com`. If an app serves multiple virtual hosts, emitting per-host HSTS at the edge is clearer than reading untrusted `Host` headers inside custom matchers.

### 17.2. RequestMatcher Cannot Exempt a Child Under a Parent Policy

One team thought excluding `legacy.example.com` in `legacy`'s own HSTS matcher would let HTTP work. Wrong: once browsers cache `example.com; includeSubDomains`, they **upgrade `legacy` URLs before any request ever reaches a Spring Security filter**.

Rules at the child never see initial HTTP requests from HSTS-bound browsers and cannot undo a parent policy.

## 18. Reactive WebFlux: includeSubdomains in the Reactive DSL

In Reactive, Spring Security uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `StrictTransportSecurityServerHttpHeadersWriter`, not Servlet's `HstsHeaderWriter`.

Cautious configuration on an API host:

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
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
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

Note the exact method names:

| Servlet | Reactive |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `headers().httpStrictTransportSecurity(...)` | `headers().hsts(...)` |
| `maxAgeInSeconds(86400)` | `maxAge(Duration.ofDays(1))` |
| `includeSubDomains(false)` | `includeSubdomains(false)` |
| `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| `HttpServletRequest` | `ServerWebExchange` |

**Never copy Servlet configurers directly into WebFlux**, and never assume matching builder names share types or syntax. Check Javadoc for your exact Spring Security version.

### 18.1. Does Enabling includeSubdomains Make WebFlux Protect Tenant Hostnames Automatically?

No. The writer emits STS on responses for **the hostname reaching WebFlux**, when the request is deemed secure. Browsers cache it under that hostname. If the app serves `api.example.com`, its `includeSubDomains` covers **descendants of `api.example.com`**, not `shop.example.com`.

To cover the entire `example.com` tree, the parent policy must reach browsers from `example.com`, or each host must emit its own planned policy. A child API cannot emit STS and have browsers apply it to the apex.

### 18.2. Reactive Chains Alone Do Not Prove TLS Connectivity

`WebTestClient` simulating an HTTPS URI can trigger the Reactive writer to emit STS, without proving public certificates, subdomain DNS routing, or browser parent inheritance. Test real HTTPS endpoints and browser E2E.

## 19. Reverse Proxy / TLS Termination: Do Not Confuse Browser Host with Backend Host

In production, browsers may connect over HTTPS to `shop.example.com`, while Spring Boot receives HTTP at `http://shop-service:8080` behind a TLS-terminating ingress.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as TLS ingress / CDN
    participant S as Spring Boot Servlet or WebFlux
    B->>E: TLS + GET https://shop.example.com/checkout
    E->>S: HTTP GET /checkout at shop-service:8080
    Note over S: request.isSecure() may be false
    S-->>E: HTTP response, potentially missing STS
    E-->>B: Final HTTPS response
    Note over B: Browser learns HSTS only if final HTTPS response carries policy
```

Some developers "fix" this by writing:

```java
// DO NOT use as a trust check:
boolean https = "https".equalsIgnoreCase(
    request.getHeader("X-Forwarded-Proto")
);
```

This provides no security assurance. If Internet clients can supply arbitrary headers, the backend can be deceived about scheme, host, or port. HSTS also cannot encrypt an internal HTTP hop with TLS.

### 19.1. Two Valid Ownership Models

**Model A — Edge owns HSTS per public hostname:**

- CDN/ingress sees real public TLS.
- Edge validates canonical allowed hostnames.
- Edge emits STS on HTTPS responses, including edge-generated errors where policy requires.
- Spring Security disables **only the HSTS writer** on the backend to prevent duplicates while keeping all other HTTP security headers.
- Each public host gets duration/`includeSubDomains` per approved DNS policy.

**Model B — Spring Security owns HSTS behind trusted forwarding:**

- Edge strips and recreates `Forwarded`/`X-Forwarded-*` from real connection facts.
- Backend accepts traffic only from trusted proxies via network controls or appropriate mTLS.
- Servlet `ForwardedHeaderFilter`/container or WebFlux `ForwardedHeaderTransformer` restores external scheme/host/port before the HSTS writer.
- App emits STS on app-handled responses; edge error responses still need explicit handling.
- Test browser-visible HSTS per host, not just internal HTTP responses.

### 19.2. Spring Boot forward-headers-strategy

In a topology with a clear trust boundary, Spring Boot supports:

```yaml
server:
  forward-headers-strategy: framework
```

Depending on HTTP server/framework, `native` may fit. This setting **only enables metadata parsing**; it neither authenticates clients nor proves the proxy stripped client headers.

### 19.3. A Mistake Leading to Redirect Loops

If a backend mistakes public HTTPS for HTTP, Servlet `redirectToHttps(...)` or Reactive `redirectToHttps(...)` can bounce browsers back to **the same HTTPS URL endlessly**. During a loop, expected final responses carrying STS never reach the browser properly.

Never disable CSRF/CORS/CSP to stop redirect loops. Fix **redirect ownership** and **external scheme trust**, then verify HSTS and remaining defenses independently.

## 20. Illustrative Nginx Config for HSTS on a Child Host

Suppose you want HSTS only for `shop.example.com` and `shop`'s descendants, **without** impacting `api.example.com` or `legacy.example.com`.

```nginx
# Educational example, not a complete production TLS configuration.
server {
    listen 80;
    server_name shop.example.com;
    return 308 https://shop.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/tls/shop/privkey.pem;

    # Scope: shop.example.com + shop's descendants, NOT siblings.
    add_header Strict-Transport-Security \
        "max-age=86400; includeSubDomains" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Edge owns STS; avoid duplicating backend copy.
        proxy_hide_header Strict-Transport-Security;

        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

**Scope explanation:** `shop.example.com` is the emitting HSTS Host. Browsers receiving the header protect `cart.shop.example.com` and `deep.cart.shop.example.com`, without touching `api.example.com`.

### 20.1. Why Does the Example Still Require Verification?

- `listen 443 ssl` needs valid certificates and SNI mapping.
- `always` and `add_header` inheritance in Nginx depend on context/location blocks; measure live responses across paths and statuses.
- The example hardcodes `Host` for a single virtual host; multi-host setups need proper routing and allowlists.
- Upstream `127.0.0.1:8080` illustrates a single machine; production may require TLS/mTLS or network segmentation per threat model.
- If the backend emits STS on error responses and Nginx fails to hide them properly, browsers can receive duplicate policies.
- The port 80 rule only redirects; HSTS on **HTTP** responses is untrusted by browsers.
- Server-side port 80→443 redirects are separate from browser HSTS URI upgrades.
- Never copy `includeSubDomains` from `shop` onto apex `example.com` while `legacy` lacks HTTPS.

### 20.2. What If All of example.com Needs Protection?

Publish the policy from **`example.com`**:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

only after every descendant is inventoried and serves valid HTTPS. An Nginx block on `shop.example.com` **cannot substitute** for an apex policy by simply adding a header.

### 20.3. When a CDN Sits in Front of Nginx

Browsers see responses from the CDN. If the CDN terminates TLS for `shop.example.com` and strips/overwrites HSTS, a valid Nginx config does not prove browsers received the policy.

Measure **final public HTTPS responses**, especially static assets, redirects, errors, and cache hits.

## 21. Multi-Tenant Risks: Tenant Subdomains Under Root

A SaaS platform assigns per-tenant hostnames:

```text
tenant-a.platform.example.com
tenant-b.platform.example.com
tenant-c.platform.example.com
...
```

If `platform.example.com` emits HSTS `includeSubDomains`, primed browsers enforce HTTPS across **all tenant hostnames**, including newly provisioned tenants.

### 21.1. Prerequisites to Prepare First

- Automated certificate issuance and renewal for tenant hostnames.
- SNI/host-based TLS routing without mixing up tenant domains.
- Fast DNS and CDN onboarding so new hostnames serve HTTPS immediately.
- Never serve tenant A's certificate to tenant B.
- Prevent any tenant from manipulating the parent's HSTS policy.
- Verify wildcard certificates match exact label depth.
- Never issue child hostnames to HTTP-only customers once parent HSTS is active.
- Maintain separate protection for custom domains outside `platform.example.com`.
- Keep object-level authorization: HTTPS does not prove a tenant may read another tenant's objects.

### 21.2. Difference Between a Tenant Slug and a Domain Name

`/tenant-a/dashboard` is only a **path** on one hostname; HSTS does not create per-tenant policies by path.

`tenant-a.platform.example.com` is a **distinct hostname**, covered by `platform.example.com; includeSubDomains`. Yet sharing HSTS scope does not imply same-origin or shared access permissions.

### 21.3. Custom Domains Outside the Tree Are Not Protected Automatically

A customer's custom domain `portal.customer.example.net` CNAMEs to the same SaaS service. `platform.example.com`'s HSTS **does not apply** to `portal.customer.example.net`, even if DNS points to the same load balancer/IP.

Configure HTTPS/certificates and policies separately for the custom hostname browsers actually visit.

## 22. Comparing HSTS Scope with Cookie Domain, SameSite, and CORS

Three concepts mention "domains," yet follow different algorithms:

| Policy | Target / Behavior | Source | Scope and Effect |
| --- | --- | --- | --- |
| HSTS `includeSubDomains` | Browser chooses HTTPS | Hostname's HTTPS STS response | Host and descendants per DNS labels while active |
| Cookie `Domain` | Browser attaches cookies | Server `Set-Cookie` | Cookie domain-matching, `Path`, `Secure`, `SameSite`, ... |
| `SameSite` | Cookie sending across site contexts | Cookie attribute | Distinguishes same-site vs. cross-site per browser policy |
| CORS | Cross-origin JS reads HTTP responses | CORS response headers | Origin = scheme + host + port |
| CSP | Scripts/images/frames in document | Response CSP | Policy bound to document/response context |
| OAuth redirect URI allowlist | Client/IdP callbacks | Identity configuration | Registered URIs, not HSTS inheritance |
| TLS certificate SAN | Server identity | X.509 certificate | Hostname verification, not HSTS tree |

### 22.1. Two Subdomains Can Share HSTS Yet Have Different Origins

`https://shop.example.com` and `https://api.example.com` share parent `example.com`. Both can be covered by parent HSTS, yet remain **different origins** due to differing hostnames.

A SPA at `shop` calling `api` still needs proper CORS:

```http
Origin: https://shop.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The API must return `Access-Control-Allow-Origin` and related headers per allowlist for browser cross-origin access. HSTS never grants JS permission to read API responses.

### 22.2. Secure Cookies Are Still Mandatory

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Parent HSTS does not automatically mark session cookies `Secure`. Fresh browsers/profiles may not know HSTS yet, HTTP clients ignore HSTS, and session cookies require independent protection.

### 22.3. Do Not Default to Parent-Wide Cookie Domain

`Cookie Domain=example.com` exposes cookies across sibling subdomains per browser cookie rules. That risks leakage to untrusted subdomains or tenant-controlled hostnames; HSTS `includeSubDomains` **does not require** broadening cookie `Domain`.

When cross-host session sharing is unnecessary, host-only cookies (omitting `Domain`) provide tighter scoping. Evaluate cookie tossing and session fixation risks; never use HSTS as an excuse to widen cookie scope.

### 22.4. HTTPS and "Same-Site" Are Not Authorization

User Bob can log into `shop.example.com` over valid HTTPS and still have no right to read Alice's invoices just because both sit under one parent HSTS policy. Services must enforce owner/tenant/ACL checks on every resource.

## 23. HTTP Firewall, Canonical Hosts, and Ambiguous Paths

HSTS governs URL scheme/transport. It does not fix:

- `/admin/../api/private` after normalization.
- Encoded slashes `%2F`, semicolons `;`, or double slashes.
- Client-spoofed `Host` headers.
- Divergent path rewrites across ingress, containers, and handlers.
- Security chain matchers accidentally missing a route.
- Unauthenticated direct internal backend access.

Servlet provides `StrictHttpFirewall`, WebFlux provides equivalent firewall protections, and apps must enforce authorization in the service layer.

### 23.1. Safe Domain Matching Does Not Make Route Matching Safe

Even if HSTS forces browsers onto HTTPS on `api.example.com`, if `/api/v2/orders/42` misses a security chain or lacks owner checks, it remains vulnerable. Never equate "URL uses HTTPS" with "request is protected by Spring Security."

### 23.2. Misconfigured Scheme Detection Can Cause 3xx Loops

Public HTTPS through a CDN may appear as HTTP to the app after TLS termination, causing the app to redirect back to the exact public URL endlessly. HSTS does not fix proxy scheme mismatches, and `includeSubDomains` can spread the same symptom across child hosts sharing a misconfigured ingress.

Designate redirect ownership at edge or app, configure trusted forwarding, and trace 3xx chains per hostname.

## 24. Testing Servlet with MockMvc: Verify Headers Without Faking Browsers

Assume a Spring MVC app with `GET /health` returning 200 through `SecurityFilterChain`, where the service's HSTS config is `max-age=86400` **without** `includeSubDomains`.

```java
package example.security;

import static org.hamcrest.Matchers.not;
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
class HstsScopeServletTest {

    @Autowired
    MockMvc mvc;

    @Test
    void secureRequestPublishesScopeOfItsHost() throws Exception {
        mvc.perform(get("/health")
                .secure(true)
                .with(request -> {
                    request.setScheme("https");
                    request.setServerName("shop.example.com");
                    request.setServerPort(443);
                    return request;
                }))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security", "max-age=86400"));
    }

    @Test
    void insecureRequestDoesNotPublishHstsByDefault()
            throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(header().doesNotExist("Strict-Transport-Security"));
    }
}
```

When configuration sets `includeSubDomains(true)`, assert the header includes both the directive and approved duration. Because `MockMvc` has no browser store, this test alone cannot prove `cart.shop.example.com` upgrades to HTTPS.

### 24.1. Why Does Setting Host on a Mock Request Not Mean Parent Policy Applied?

`request.setServerName("shop.example.com")` only builds **a simulated request to `shop`**; it does not populate a browser with `example.com`'s entry. Testing HSTS inheritance requires stateful browser profiles or a dedicated domain-matching model test, separate from Servlet writer tests.

### 24.2. HTTP Redirects Must Be Tested Separately

If the same chain enables `redirectToHttps(...)`, HTTP `/health` tests may return 3xx before reaching handlers; assert status and `Location` per architecture rather than forcing status 200. HSTS on HTTP responses is not how browsers learn policies.

### 24.3. Unit Testing HstsHeaderWriter Directly

With Java mock requests:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsHeaderWriterScopeTest {

    @Test
    void writesIncludeSubDomainsWhenConfiguredAndSecure() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(300);
        writer.setIncludeSubDomains(true);
        writer.setPreload(false);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .contains("max-age=300")
            .contains("includeSubDomains")
            .doesNotContain("preload");
    }

    @Test
    void doesNotWriteHeaderOnHttp() {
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

**Test conclusion:** the writer formats the header properly for a secure request. This test **does not** prove browsers cached the hostname policy or that subdomains serve working TLS.

## 25. Testing Reactive with WebTestClient

Suppose a WebFlux app has `GET /health` returning 200 and an HSTS policy:

```http
Strict-Transport-Security: max-age=86400; includeSubDomains
```

Illustrative test:

```java
@Test
void reactiveHttpsHasHstsScope() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .valueMatches("Strict-Transport-Security",
            "^max-age=86400; includeSubDomains$");
}
```

**Limits:** `WebTestClient` bound-to-application may simulate URI/scheme without a TLS handshake. Verify test setup, chain, version, and real responses; never treat this as proof of public TLS or browser HSTS inheritance.

### 25.1. When the Writer Lives at the Edge

If the CDN owns HSTS, app `WebTestClient` tests may **deliberately omit the header**. HSTS testing then moves to public HTTPS E2E (edge) and browser state rather than forcing app mock tests to assert an edge responsibility.

### 25.2. Never Test Domain Matching Using a Reactive Path Matcher API

`ServerHttpSecurity.authorizeExchange().pathMatchers(...)` governs route authorization; it does not define the hostname scope browsers apply to HSTS. Test the DNS tree + HSTS store separately.

## 26. Testing Parent and Child Protection with Browser E2E

This is the core area that pure Spring Security tests cannot replace.

### 26.1. Build a Safe Test DNS Tree

Use team-managed names, never production root domains:

```text
hsts-lab.example.net
a.hsts-lab.example.net
deep.a.hsts-lab.example.net
b.hsts-lab.example.net
outside.example.net
```

Requirements:

- Every test hostname has valid DNS routing and HTTPS certificates.
- Separate HTTP listeners or logs on test hosts distinguish browser upgrades from server redirects.
- Parent `hsts-lab.example.net` emits short STS `max-age=300; includeSubDomains`.
- Child `a.hsts-lab.example.net` emits its own STS in selected scenarios.
- `outside.example.net` is unaffected **by the lab parent** and holds no policy in the test profile.
- Use fresh browser profiles with no dynamic/preload state, logging any HTTPS-first behaviors.
- Never enter real credentials into HTTP URLs in the lab.

### 26.2. Scenario A: Browser Has Never Visited Parent

1. Confirm the profile holds no HSTS for `hsts-lab.example.net` or ancestors.
2. **Do not** visit the parent.
3. Open `http://a.hsts-lab.example.net/test` using a harmless test endpoint.
4. Observe whether the client/browser sends HTTP or upgrades to HTTPS for unrelated reasons.
5. If it sends HTTP, that illustrates **the parent dynamic policy has not been learned yet**.
6. Never label this "broken server HSTS" if the parent server is configured yet the browser has not received it.

### 26.3. Scenario B: Browser Has Received Parent HSTS

1. Visit `https://hsts-lab.example.net/health` over valid TLS.
2. Confirm the HTTPS response carries `max-age=300; includeSubDomains`.
3. Record receipt timestamp and hostname.
4. Open `http://a.hsts-lab.example.net/test` in **the same profile**.
5. Open `http://deep.a.hsts-lab.example.net/test`.
6. Observe the browser upgrading to HTTPS before any HTTP request hits the wire; cross-check edge HTTP access logs.
7. Open `http://outside.example.net/test`; the lab parent alone **must not** upgrade this host.
8. Record browser/version/profile and any preload/HTTPS-first modes.

### 26.4. Scenario C: Removing includeSubDomains from Parent

1. Browser learned parent `max-age=300; includeSubDomains`.
2. Parent switches to `max-age=300` without the directive, and the browser receives **a new HTTPS response**.
3. Verify a child with no own entry is no longer forced onto HTTPS by **this parent** after the update.
4. Browsers that have not revisited the parent retain the old state until updated or expired.
5. Never check a different profile and claim "the policy is gone for everyone."

### 26.5. Scenario D: Child Emits max-age=0

1. Browser learned parent with `includeSubDomains`.
2. Child `a.hsts-lab.example.net` emits `max-age=0` over valid HTTPS.
3. Reopen `http://a.hsts-lab.example.net/test`.
4. The browser still upgrades to HTTPS due to **the parent policy**.
5. If the child previously had its own entry, only the child's own entry was deleted.
6. Record evidence that the parent expiration remains active.

### 26.6. Scenario E: Parent max-age=0 Yet Child Keeps Own Policy

1. Both parent and child emitted independent dynamic HSTS.
2. Parent sends `max-age=0` over valid HTTPS.
3. Child still holds an unexpired dynamic entry.
4. The browser continues upgrading child HTTP URLs due to **the child entry**, not the parent.
5. Wait for child expiry or test child `max-age=0` over valid HTTPS in the lab to distinguish.
6. Never use production hostnames for HSTS removal/change experiments impacting real users.

## 27. HTTP/TLS Tools Support Investigation Without Replacing Browser Stores

Use only hostnames you are authorized to test. The commands below **send no credentials or tokens over HTTP**.

### 27.1. Check HSTS on Parent HTTPS Response

```bash
curl -v -D - -o /dev/null \
  https://hsts-lab.example.net/health
```

Verify:

- TLS certificate and hostname verification succeed.
- `Strict-Transport-Security` has the expected duration and `includeSubDomains`.
- No duplicate/conflicting headers.
- Response comes from the right public host/edge.
- No redirect loops across canonical host, ingress, and backend.

### 27.2. Check Child Response Independently of Parent

```bash
curl -v -D - -o /dev/null \
  https://a.hsts-lab.example.net/health
```

The child may or may not emit its own STS; even without STS, a browser that learned the parent still forces HTTPS for the child. Thus this command verifies **child headers**, not parent inheritance in browsers.

### 27.3. Check HTTP Redirect for an HSTS-Naive Client

```bash
curl -sS -D - -o /dev/null \
  http://a.hsts-lab.example.net/health
```

Shows whether the HTTP endpoint returns 3xx or rejects. **Never** assume default `curl` behaves like an HSTS-primed browser; certain `curl` versions support HSTS only when explicitly enabled.

### 27.4. Check Certificate Hostname and SNI

```bash
openssl s_client \
  -connect a.hsts-lab.example.net:443 \
  -servername a.hsts-lab.example.net \
  -verify_return_error \
  -verify_hostname a.hsts-lab.example.net
```

Flags vary by OpenSSL version; use a TLS tool supporting full hostname verification. Never use `-k`/`--insecure` when proving valid TLS.

### 27.5. Read HTTP Ingress Logs to Confirm Client Upgrades

Once the browser is primed, open the child HTTP URL in the browser. If the browser upgrades pre-network, ingress HTTP port 80 receives **no initial request** during that test. Use a correlation marker free of tokens/cookies/PII to avoid confusing it with requests from `curl` or other clients.

## 28. HSTS Subdomain Scope Test Matrix

| Test ID | Group | Condition | Expected Evidence |
| --- | --- | --- | --- |
| SD-01 | Exact | Parent has active dynamic HSTS | Parent HTTP URL upgrades |
| SD-02 | Child | Parent `includeSubDomains=true` | Single child label upgrades |
| SD-03 | Deep child | Parent `includeSubDomains=true` | Multi-level child labels upgrade |
| SD-04 | Sibling | `shop.example.com` has policy | `api.example.com` is **not** covered by `shop` policy |
| SD-05 | Ancestor | `shop.example.com` has policy | `example.com` is not covered by `shop` |
| SD-06 | Suffix | `example.com` has policy | `notexample.com` does not match |
| SD-07 | Unrelated | Parent `example.com` | `example.net` unaffected |
| SD-08 | Case | Mixed-case hostname | DNS label matching is ASCII case-insensitive |
| SD-09 | No include | Parent omits `includeSubDomains` | Child not covered by this parent |
| SD-10 | First visit | Browser visited neither parent nor child | Do not assume dynamic HSTS exists |
| SD-11 | Parent learned | Browser just received STS from parent | Child upgrades to HTTPS |
| SD-12 | Child learned | Browser received STS only from child | Exact child upgrades; parent unaffected |
| SD-13 | Parent expiry | Parent expires, child has own entry | Child remains protected |
| SD-14 | Child expiry | Child expires, parent keeps `include=true` | Child remains protected |
| SD-15 | Child `max-age=0` | Parent keeps `include=true` | Child stays governed by parent |
| SD-16 | Parent `max-age=0` | Child's own entry active | Child stays governed by child entry |
| SD-17 | Parent scope changed | Browser receives new STS without include | Parent stops governing descendants under that entry |
| SD-18 | Browser offline | Server changed parent config | Profile without new response retains old state |
| SD-19 | Preload | Parent preloaded with descendants | Fresh browser upgrades immediately |
| SD-20 | Wildcard cert | `*.example.com` cert and deep host | TLS hostname validation catches mismatch |
| SD-21 | DNS delegation | NS/CNAME on child | Parent HSTS still matches hostname |
| SD-22 | Custom domain | Host outside parent tree | Unaffected by parent policy |
| SD-23 | Port 80 | Child covered by HSTS | HTTPS default/443 URL |
| SD-24 | Custom port | Child HTTP :8080 | Child HTTPS :8080 per HSTS RFC |
| SD-25 | IP literal | URL uses IP | Does not learn HSTS like standard DNS host |
| SD-26 | Servlet writer | Secure request in right chain | Header includes right `includeSubDomains` |
| SD-27 | Servlet HTTP | Insecure request | Default `HstsHeaderWriter` omits STS |
| SD-28 | WebFlux writer | Secure Reactive exchange | Header includes right `includeSubDomains` |
| SD-29 | Proxy forwarding | Public HTTPS, internal HTTP | Right STS owner/scheme; no loop |
| SD-30 | Spoof | Client sends `X-Forwarded-Proto` | Cannot illegally alter security decisions |
| SD-31 | Host spoof | Client sends `X-Forwarded-Host` | No rogue redirects/cookies/hosts |
| SD-32 | Edge error | Public HTTPS 502/503 | Header matches policy owner |
| SD-33 | Mixed-host app | CDN HTML + Spring API | HSTS per host per policy |
| SD-34 | Session | Cookie from child | Valid `Secure`/`HttpOnly`/`SameSite` |
| SD-35 | CSRF | HTTPS POST missing token | Blocked, DB unchanged |
| SD-36 | Authorization | Tenant B reads tenant A object | Denied despite HTTPS |
| SD-37 | CORS | Shop calls cross-origin API | Right allowlist, direct HTTPS |
| SD-38 | CSP | HTML on CDN | CSP on right document origin |
| SD-39 | Firewall | Weird/encoded path | Cannot bypass authz |
| SD-40 | Rollout | Enable `includeSubDomains` on parent | Evidence of full child TLS readiness |
| SD-41 | Rollback | Emit `max-age=0` on parent | Browser receives over HTTPS; child's own entries remain |
| SD-42 | Preload rollback | Domain on preload | Do not assume `max-age=0` drops preload immediately |

**This matrix describes test design, not executed results.** Calling a test PASS requires environment, client/browser version, and matching expected/observed evidence. A `curl` check cannot prove browser behavior; a `MockMvc` test cannot prove child-host TLS/certificates.

## 29. Quick Diagnosis When Enabling includeSubDomains Causes Outages

| Symptom | Cause to Investigate | Right-Layer Fix |
| --- | --- | --- |
| `legacy.example.com` forced onto HTTPS and errors | Parent `includeSubDomains`, `legacy` lacks TLS | Restore HTTPS/cert, review parent policy |
| Child `max-age=0` yet still forced onto HTTPS | Ancestor HSTS/preload | Find policy source rather than tweaking child |
| Parent `max-age=0` yet child still upgrades | Child holds own policy | Check child dynamic/preload entries |
| Sibling API fails to upgrade | HSTS only on `www` or `shop` | Separate API policy or controlled apex policy |
| Fresh browser differs from old browser | Different HSTS store/preload/profile | Test fresh vs. primed profiles |
| Only some users fail on deep subdomain | Browser holds parent policy, deep cert mismatches | Issue valid cert for deep hostname |
| CNAME host to CDN lacks HSTS | CDN omits STS for public hostname | Fix public response rather than CNAME target |
| HTML has STS yet JSON API does not | Different hostnames/app owners | Unify hostname policy or emit separately |
| HTTPS response lacks STS behind TLS proxy | Backend sees internal HTTP | Edge owner or trusted forwarding |
| TLS proxy creates redirect loop | Backend sees external HTTPS as HTTP | Fix external scheme and redirect owner |
| Port 8080 hits TLS error | HSTS keeps custom port | Use public HTTPS URL or fix listener |
| HSTS missing on CDN 502 | Edge-generated response | Configure STS at edge for errors |
| Enabling include at apex causes tenant outage | Tenant HTTPS unready | Automate TLS / onboarding checks |
| CORS error after HTTPS migration | Cross-origin / SPA calls HTTP API | HTTPS API URL and CORS allowlist |
| HTTPS POST returns 403 | CSRF/authorization, not HSTS | Check tokens/session/permissions |
| Cookie sent to wrong subdomain | Overly broad Cookie `Domain` | Host-only cookies / `Secure` / `SameSite` |
| Header present yet browser keeps sending HTTP | Did not receive valid HTTPS STS / preload / parent | Check TLS / browser state / hostname |
| Browser blocks cert error with no bypass | Host bound by HSTS | Fix TLS/cert, never disable validation |

### 29.1. Decision-Ordered Analysis

1. Identify the **exact public URL and hostname** (scheme, host, port).
2. Identify **which host** taught the browser the policy: exact, parent, multiple ancestors, or preload.
3. Measure STS on the final HTTPS response of the **policy-emitting host**, not just the failing host.
4. Read `max-age`, `includeSubDomains`, and receipt time to estimate expiry.
5. Check the child host's certificates, SNI, and DNS.
6. Identify redirect and HSTS owners across edge and app.
7. Inspect raw forwarded metadata only after verifying the trust boundary.
8. Compare clean profiles, primed profiles, and browser versions.
9. Validate the fix on a lab hostname before rolling out.
10. Add regression tests for the application's remaining security mechanisms.

## 30. Case Study: Domain-Wide HSTS Rollout Causes Partner Subdomain Outage

### 30.1. Context

An organization operates:

- `example.com`: main site owned by the Platform team.
- `shop.example.com`: Spring MVC cookie-session app.
- `api.example.com`: Spring WebFlux API.
- `reports.example.com`: third-party frontend behind a CNAME.
- `partners.example.com`: DNS zone delegated to partners.
- `legacy.example.com`: HTTP-only portal.
- `deep.api.example.com`: WebSocket/gRPC gateway with dedicated TLS/certs.

A security scanner recommends adding:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

The Platform team puts the header on the apex and deploys. Browsers learn the policy; legacy, partner, and deep API endpoints start hitting certificate and routing errors.

### 30.2. Threat Model Analysis

**Assets:**

- Purchase data and shop session cookies.
- API tokens and payloads.
- Customer reports.
- Availability of legacy and partner portals.
- Domain and certificate governance.

**Adversaries / Failure Events:**

- On-path eavesdropping or tampering over HTTP prior to TLS.
- Fresh browsers that have not learned HSTS.
- Other subdomain owners that have not deployed HTTPS.
- Wildcard certificates failing to match deep hostnames.
- CDN/WAF generating error responses without HSTS.
- Misconfigured forwarded headers behind TLS termination.

**Security Objectives:**

- No credentials or PII cross plaintext HTTP.
- HSTS-primed browsers never downgrade connections.
- Every covered hostname has valid HTTPS and certificates.
- Attackers cannot bypass via spoofed `Host`/`Forwarded` headers.
- Preserve CSRF, authorization, and session controls.

### 30.3. What Went Wrong in the Rollout

1. Confused `includeSubDomains` with an existing wildcard certificate.
2. Overlooked DNS delegation and tenant ownership.
3. Failed to inventory deep subdomains and future hostnames.
4. Added `preload` without domain-level approval or a removal plan.
5. Believed "removing the header from root" would fix primed browsers immediately.
6. Relied on `MockMvc.secure(true)` in `shop` to assume all public TLS endpoints were ready.
7. Failed to monitor final CDN/WAF responses and browser state.

### 30.4. Controlled Recovery Plan

1. Restore valid HTTPS and certificates on affected hostnames, prioritizing hosts experiencing outages.
2. Inventory active HSTS sources: apex dynamic, child dynamic, preload.
3. Align with the domain owner on new duration/`includeSubDomains`.
4. If revoking apex dynamic policy, emit an appropriate policy such as `max-age=0` or updated duration/scope **over valid apex HTTPS**; un-updated browsers keep old entries meanwhile.
5. Never instruct users to bypass certificate errors.
6. If preload was actually enrolled, execute the separate removal process and account for distribution lag.
7. Separate tests for primed vs. naive browsers; log public HTTP/HTTPS redirects safely.
8. Preserve CSRF, CORS, CSP, firewall, session, and tenant authorization controls in every backend.
9. Re-expand HSTS scope **only after** full inventory, ownership, TLS readiness, and regression suites pass.

### 30.5. Acceptance Table

| Invariant | Owner | Evidence |
| --- | --- | --- |
| Apex HTTPS valid and STS accurate | Platform/edge | Public TLS & HTTPS headers |
| Every descendant HTTPS-ready | DNS/cert owners + tenants | SNI/certificate/route matrix |
| Parent policy causes no legacy outage | Domain change board | Primed browser scenarios |
| STS not stripped by CDN on edge errors | CDN/edge | Public 4xx/5xx verification |
| Browser dynamic parent/child accurate | QA browser | Fresh/primed/expiry/`0` tests |
| Forwarded scheme trustworthy | Platform/network | Spoofing negative tests |
| Shop CSRF/session accurate | Servlet app owner | MockMvc/DB/browser tests |
| API authorization/CORS accurate | WebFlux owner | WebTestClient/E2E |
| Cross-tenant access denied | Domain service owner | DB/ACL tests |
| No unapproved preload | Domain security owner | Preload status/approval |

These rows list criteria to **measure**, not pre-executed results inside this lesson.

## 31. Hands-On Domain-Scope Exercises

### Exercise 1 — Identify Affected Hosts

A browser learned STS `max-age=86400; includeSubDomains` from `shop.example.com`. Mark yes/no for:

```text
shop.example.com
cart.shop.example.com
deep.cart.shop.example.com
api.example.com
example.com
shop.example.com.attacker.net
notshop.example.com
shop.example.net
```

**Hint:** only exact `shop.example.com` and descendants by DNS labels—never climbing up to parent/siblings or matching substring lookalikes.

### Exercise 2 — Browser Has Not Visited Parent

Apex `example.com` sets HSTS `includeSubDomains`, yet all links point directly to `www.example.com`. A fresh browser has never visited the apex. Explain why dynamic parent policy may not protect the first visit to `www`, and propose improvements.

**Hint:** emit dedicated HSTS over `www` HTTPS, use HTTPS links, and consider preload only once the full tree qualifies.

### Exercise 3 — Two Dynamic Entries with Different Lifetimes

`example.com` has HSTS `includeSubDomains` with 4 days left; `api.example.com` has its own HSTS with 1 day left. After 2 days, what happens to `api.example.com`? What after 5 days without refresh?

**Hint:** after 2 days the parent remains active so API stays forced onto HTTPS; after 5 days both entries can expire absent other policies/preload/HTTPS-first.

### Exercise 4 — Child Deletion Is Not an Exception

Parent `includeSubDomains` is active; child sends `max-age=0`. Explain why browsers still upgrade child URLs. What must be done if the child supports only HTTP?

**Hint:** restore HTTPS for the child or change the parent policy/domain architecture after review; never use `0` on the child as a bypass.

### Exercise 5 — Wildcard Certificate

Operations buys `*.example.com` and enables HSTS `includeSubDomains` on `example.com`. A user visits `https://deep.api.example.com`. Is the certificate sufficient?

**Hint:** a single wildcard label does not match multiple levels; appropriate SAN/wildcard certs and valid TLS routing are required.

### Exercise 6 — DNS CNAME and Custom Domain

`customer.example.net` CNAMEs to the same CDN as `tenant-a.platform.example.com`. Parent `platform.example.com` sets `includeSubDomains`. When a user opens `customer.example.net`, does parent platform HSTS apply?

**Hint:** browsers match the public URL hostname `customer.example.net`; a backend CNAME does not apply `platform` parent HSTS to a custom domain.

### Exercise 7 — Servlet vs. WebFlux

Write two bean configs for:

- Servlet `shop.example.com`, one-day duration, `includeSubDomains(false)`.
- Reactive `api.example.com`, one-day duration, `includeSubdomains(false)`.

Show that they emit STS headers yet **do not** automatically make browsers learn HSTS for apex `example.com`.

### Exercise 8 — TLS Termination and Spoofing

An ingress terminates TLS; the Servlet backend sees HTTP and omits STS. A developer suggests forcing `requestMatcher(req -> true)` or trusting raw client-sent `X-Forwarded-Proto`. Explain the flaw and propose two safe solutions.

**Hint:** edge owns STS, or proper trusted forwarding where the backend accepts connections only from trusted proxies.

### Exercise 9 — Browser Tests Independent of MockMvc

Design three profiles and expected outcomes:

1. Profile with no HSTS learned, visiting only the child.
2. Profile that learned parent `includeSubDomains`.
3. Profile whose parent dynamic entry was deleted while the child keeps its own entry.

Note whether real HTTP requests hit the edge or browsers upgrade internally.

### Exercise 10 — Domain Migration

A tenant cannot deploy HTTPS, while parent `platform.example.com` is already preloaded with `includeSubDomains`. Propose a migration plan moving that tenant to a new hostname outside the parent tree, preparing DNS/TLS/cookies/OAuth callbacks without breaking tenant isolation.

**Hint:** migrating hostnames does not automatically migrate sessions, CSP, CORS, redirects, or cookie policies; plan security holistically.

## 32. Pre-Production Checklist for Enabling includeSubDomains

- [ ] Identified the exact **STS-emitting hostname** and all descendants by DNS labels.
- [ ] Distinguished apex, `www`, siblings, nested descendants, and external domains.
- [ ] Never equated `includeSubDomains` with wildcard DNS or certificates.
- [ ] Inventoried all child hostnames hosting HTTP websites or APIs in scope.
- [ ] Included staging, legacy, partner delegated zones, tenant subdomains, and future onboarding.
- [ ] Accounted for deep subdomains uncovered by `*.example.com` certificates.
- [ ] Valid HTTPS listeners, cert chains, SANs, and SNI exist for every impacted web hostname.
- [ ] DNS/domain owner with proper authority approved the change.
- [ ] HSTS is emitted on valid HTTPS responses, not just HTTP redirects.
- [ ] Understood browsers must **receive** the parent's dynamic policy before covering descendants.
- [ ] Subdomains emit their own HSTS to protect users who never visit the parent.
- [ ] Each host entry maintains independent `max-age`, `includeSubDomains`, and expiration.
- [ ] Child `max-age=0` does not clear parent entries.
- [ ] Parent `max-age=0` does not clear independent child entries.
- [ ] Understood no directive exists to "exclude" legacy from learned parent HSTS.
- [ ] Rollback plan accounts for offline browsers, stale state, parent policies, and preload.
- [ ] Never enabled `preload` unapproved just for a security scanner.
- [ ] Tested both clean browser profiles and parent-primed profiles.
- [ ] Tested child, nested child, sibling, parent, lookalike hostnames, and unrelated domains.
- [ ] Test payloads never send credentials or tokens over HTTP.
- [ ] Real TLS/infrastructure verified using a certificate-verifying client without `-k`.
- [ ] Evaluated HTTP URLs with custom ports under HSTS port-preservation rules.
- [ ] Defined redirect owner and HSTS owner per public hostname.
- [ ] Prevented apps and CDNs from emitting duplicate or conflicting HSTS headers.
- [ ] Proxies strip/overwrite forwarded metadata from untrusted clients.
- [ ] Backend is unreachable directly from public networks outside permitted architecture.
- [ ] Backend resolves external scheme accurately if the app owns STS emission.
- [ ] HSTS on edge-generated errors aligns with policy ownership.
- [ ] Servlet uses version-appropriate `HstsHeaderWriter`/`httpStrictTransportSecurity(...)`.
- [ ] WebFlux uses version-appropriate `StrictTransportSecurityServerHttpHeadersWriter`/`hsts(...)`.
- [ ] Never confused Servlet `includeSubDomains` with Reactive `includeSubdomains`.
- [ ] Security chains cover intended routes; distinguished `permitAll` from `web.ignoring`.
- [ ] Tested `Secure`/`HttpOnly`/`SameSite`/Domain/Path cookies independently.
- [ ] Browser SPA uses HTTPS API URLs with an exact CORS allowlist.
- [ ] CSRF checks remain active on unsafe cookie-session requests.
- [ ] CSP sits on HTML documents at the serving origin.
- [ ] HTTP firewall and object-level authorization retain negative tests.
- [ ] CDN caching verified not to leak data across users or tenants.
- [ ] Monitoring tracks TLS cert expiry, HSTS headers, CDN errors, and tenant onboarding.
- [ ] Every PASS conclusion logs browser version/profile, hostname, policy source, and observed evidence.

## 33. Self-Assessment Questions

**1. Does `includeSubDomains` cover the HSTS-emitting hostname itself?**  
Yes. The emitting host is always covered while its dynamic HSTS entry is active; the directive extends scope to descendants.

**2. Does `www.example.com` sending `includeSubDomains` protect `api.example.com`?**  
No. They are sibling hostnames. The directive covers only descendants of `www.example.com`.

**3. Does `example.com` sending `includeSubDomains` cover `deep.api.example.com`?**  
Yes, once learned by the browser and while the parent policy stays active. The rule cascades across multiple DNS label levels.

**4. Does a domain like `notexample.com` fall under `example.com`'s policy?**  
No. RFC 6797 domain matching uses DNS labels, not boundary-less suffix matching.

**5. Just because the apex server configures HSTS, is a fresh browser opening `www.example.com` already protected?**  
Not necessarily. The browser must have received the apex's dynamic policy or hold another policy like child HSTS or preload.

**6. Does a child sending `max-age=0` remove the parent's `includeSubDomains`?**  
No. Only the child's own dynamic entry is removed.

**7. Does a parent sending `max-age=0` delete all child HSTS entries?**  
No. Independent child entries can remain active.

**8. Does `includeSubDomains` provision a `*.example.com` certificate for the entire tree?**  
No. HSTS issues no TLS certificates, and wildcard TLS typically covers only a single label.

**9. If a browser learned parent HSTS, what happens when opening an HTTP URL on port 8080 of a child?**  
The browser upgrades the scheme to HTTPS while keeping port 8080 per RFC 6797 rules, failing if that port does not speak TLS.

**10. Does DNS NS delegation let a child escape parent HSTS?**  
No. Matching depends on the hostname, not who operates the DNS zone or backend.

**11. Does parent HSTS automatically cover a tenant's custom domain CNAMEd to the same CDN?**  
No, unless that custom domain sits within the parent hostname tree. Browsers evaluate the public URL hostname.

**12. Does Spring Security Servlet emit HSTS on HTTP requests by default?**  
By default `HstsHeaderWriter` emits only on requests deemed secure. Furthermore, STS on HTTP does not teach browsers HSTS.

**13. Does WebFlux use Servlet's `HstsHeaderWriter`?**  
No. It uses Reactive `StrictTransportSecurityServerHttpHeadersWriter` and `ServerHttpSecurity.headers(...).hsts(...)`.

**14. Does `includeSubDomains` replace CORS for a cross-origin SPA?**  
No. Two subdomains are still different origins and require explicit CORS policies.

**15. With HSTS active, session cookies no longer need `Secure`, right?**  
False. Cookie `Secure` is an independent constraint protecting clients/profiles without cached dynamic policies.

**16. Why can enabling `includeSubDomains` cause an outage?**  
Browsers enforce HTTPS on child hosts lacking valid TLS/certificates and refuse casual HTTP fallback.

**17. Does deleting `includeSubDomains` on the server take effect immediately across all browsers?**  
No. Only browsers receiving a new valid HTTPS policy update their dynamic entries; offline or un-updated browsers keep old state.

**18. Should `preload` be enabled merely to close the first-visit gap?**  
Only when the entire domain and descendants are TLS-ready, meet program requirements, and have approval/rollback plans—never casually.

**19. Does HSTS protect gRPC/SSH/SMTP across all child hosts?**  
HSTS governs how supporting user agents dereference HTTP URIs; it does not turn arbitrary TCP protocols into HTTPS.

**20. What does a `MockMvc` test showing `Strict-Transport-Security` prove?**  
That the app's writer/chain can emit the header on a mocked secure request; it does not prove browsers cached a parent policy or that child TLS works.

## 34. Purpose-Grouped References

The official resources below distinguish *RFC browser rules* from *Spring Security HTTP header writing*. When applying, check against your running Spring Security version, TLS/server/CDN topology, and target browsers.

### 34.1. HSTS Standard and Browser Domain Matching

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): `5.3 HSTS Policy Storage`, `6.1.2 includeSubDomains`, `8.1.1 storage`, `8.2 congruent/superdomain matching`, `8.3 URI/port mapping`, `8.4 TLS errors`, and directly visited subdomain cases.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): parent/child examples, independent HSTS entries, expiry/`max-age=0`, first visit, and HTTP URL handling.
- [HSTS Preload List Submission](https://hstspreload.org/): current preload submission, checking, and removal criteria.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx redirection, HTTP methods, and responses.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections).
- [MDN — Mixed Content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): cookie `Domain`/`Secure`/`SameSite` independent of HSTS.

### 34.2. Spring Security Servlet and Reactive

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS defaults and `httpStrictTransportSecurity` DSL.
- [Spring Security — HstsHeaderWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html): default `includeSubDomains=true`, `maxAgeInSeconds`, `setPreload`, secure request matcher.
- [Spring Security — HeadersConfigurer.HstsConfig Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/HeadersConfigurer.HstsConfig.html).
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): `ServerHttpSecurity.headers(...).hsts(...)`, `includeSubdomains`, and `maxAge(Duration)`.
- [Spring Security — Reactive StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`, matchers, and filters.
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet HTTPS redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html).
- [Spring Security — Reactive HTTPS redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).

### 34.3. TLS and Reverse Proxies

- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html): HTTPS listeners/certificates vs. HSTS writer.
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).
- [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): precautions when expanding HSTS scope and operating HTTPS.

**Conclusion:** `includeSubDomains` extends a **browser-learned HTTPS HSTS policy** from the emitting hostname down to **every descendant along DNS label boundaries**, without climbing to parents or spreading to siblings or external custom domains. Every parent and child stores an independent dynamic HSTS entry: **child `max-age=0` cannot "opt out" of a parent**, and clearing a parent does not delete independent child entries. This policy power brings the duty to inventory **DNS delegation, tenant/legacy/staging hosts, TLS certificates, and deep subdomains**, never confusing wildcard TLS with HSTS. Spring Security Servlet/WebFlux only helps **emit the header for secure requests**; complete verification requires **public HTTPS responses through the edge**, **fresh and primed browser profiles**, **inheritance/rollback tests**, and keeping CSRF, CORS, CSP, sessions, HTTP firewall, and object authorization intact.
