# TTL, DNS Caching, and Domain Cutover Planning on Alibaba Cloud

## 1. Context: DNS Changed, Yet Users Still Reach the Old System

An operations team runs an e-commerce application on Alibaba Cloud. Currently `www.example.com` points to an old Application Load Balancer (ALB); the company has provisioned a new ALB along with ECS/ACK backend groups across two Availability Zones and needs to shift traffic without disrupting orders. The administrator updates the DNS record, sees their own machine hitting the new ALB, yet some customers continue landing on the old ALB. This is normal behavior when DNS cache layers hold previous answers throughout their validity window.

In the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson explains how **Time to Live (TTL)** and DNS caches affect address changes; how to prepare, execute, observe, and roll back a safe **DNS cutover**; and how to distinguish changing the target of an existing hostname from changing a domain name and changing DNS providers.

After this lesson, learners can:

- Explain record TTL, recursive resolver and client caches, positive/negative caching, and DNS delegation.
- Distinguish updating a DNS record at authoritative DNS from when individual user groups actually see the new answer.
- Choose feasible TTLs per **Alibaba Cloud DNS Public Zone** edition and plan a pre-cutover TTL reduction schedule.
- Design migrating `A/AAAA/CNAME` from an old app/ALB to a new ALB, preparing HTTPS, backends, data, and active sessions.
- Verify DNS from authoritative name servers and multiple recursive resolvers, diagnosing cache, record, HTTPS, or application issues.
- Author a cutover and rollback runbook, controlling how long the old system stays up and planning recovery on failure.

## 2. Which Components Resolve a Domain Name?

When a user opens `https://www.example.com`, the client does not necessarily query the domain's authoritative DNS server directly. The process typically traverses multiple layers:

```text
Browser / application
      |
      v
Application, OS, or runtime cache (if present)
      |
      v
Recursive DNS resolver of ISP / enterprise / public DNS
      |
      +-- Record in cache, TTL still valid -> answer from cache
      |
      +-- Cache miss / TTL expired
                 |
                 v
          DNS root / TLD / authoritative nameserver
                 |
                 v
           Authoritative DNS (e.g. Alibaba Cloud DNS)
                 |
                 v
              Return record + TTL
```

Authoritative DNS manages zone answers; recursive resolvers query on behalf of clients and cache answers per cache policy; clients or applications may keep holding addresses even after resolvers update. Therefore, editing a record at authoritative DNS **does not broadcast a cache purge across the entire Internet**.

| Component | Role | Key cutover consideration |
| --- | --- | --- |
| Registrar/registry and NS delegation | Specifies authoritative nameservers for the domain | Changing DNS provider is a delegation change, different from editing A/CNAME |
| Authoritative DNS | Returns zone records per current configuration | May show the new record immediately while resolvers still cache the old one |
| Recursive resolver | Caches answers per TTL and its own policies | Different resolvers can return different results during the transition window |
| OS/browser/runtime cache | Avoids repeated DNS lookups | May retain results or connections longer than authoritative TTL |
| Load Balancer / application | Receives HTTP(S) requests on resolved IP/hostname | Changing DNS target does not guarantee TLS, listeners, or backends are healthy |

**Example:** a recursive resolver fetched `www.example.com CNAME alb-old.example.net` with a 3,600-second TTL at 09:55. At 10:00 the administrator updates the record to `alb-new.example.net`. That resolver may continue returning the old CNAME until around 10:55, even though authoritative DNS already returns the new value. Because different resolvers expire at different times, traffic normally shifts **gradually**, not all at once.

## 3. What Is TTL and What Exactly Does It Affect?

TTL is the duration (in seconds) a DNS record is permitted to remain in cache. When an answer is stored on a recursive resolver, TTL typically counts down; repeated queries during that interval can be served stale data from cache without querying authoritative DNS.

| TTL | Approximate interpretation | Suitable scenario |
| --- | --- | --- |
| 60 seconds | Short cache, convenient for faster switching on compliant resolvers | Cutover/traffic steering when supported by service edition |
| 300 seconds | 5 minutes | Relatively quick updates needed; not supported by every edition |
| 600 seconds | 10 minutes | Minimum level for some Alibaba Cloud DNS Public Zone editions |
| 3,600 seconds | 1 hour | Infrequently changing endpoints, balancing caching and flexibility |
| 86,400 seconds | 24 hours | Stable records rarely needing quick changes |

This is a **design-time cache duration**, not an SLA guaranteeing every user switches targets after that exact number of seconds. Some ISPs/recursive resolvers apply their own TTL policies; clients also maintain caches, connection pools, or active sessions.

### 3.1. Alibaba Cloud DNS Public Zone TTL Limits

According to Alibaba Cloud DNS **Configure TTL** documentation updated on 2026-09-18:

| Public Zone Edition | Minimum TTL | Maximum TTL |
| --- | ---: | ---: |
| Free | 600 seconds | 86,400 seconds |
| Personal | 600 seconds | 86,400 seconds |
| Enterprise Ultimate/Premium | 1 second | 86,400 seconds |

Verify the actual edition and latest details in the console/docs before planning. Do not put a 60-second TTL in a runbook if the zone uses the Free edition which enforces a 600-second minimum. Keeping TTL overly low long-term can also increase authoritative query volume, reduce caching efficiency, and impact DNS costs/analytics depending on the product.

### 3.2. Why Lower TTL in Advance?

Suppose the current TTL is 3,600 seconds and the goal is to lower it to 600 seconds for cutover:

```text
09:00  Authoritative: CNAME old-alb, TTL=3600s
09:50  Resolver R1 fetches old record, cached until ~10:50
10:00  Operator lowers TTL from 3600s to 600s
10:10  Resolver R2 fetches old-alb record with TTL=600s
10:15  Operator switches CNAME to new-alb
10:20  R2 can see new-alb; R1 still holds old-alb
10:50  R1's old cache expires; upon re-querying it receives new CNAME
```

**Lowering TTL does not alter the expiration of previously cached answers.** With an original 3,600-second TTL, lower the TTL and wait at least one original TTL cycle before cutover, adding buffer for non-compliant caches and client layers. If the original TTL is 24 hours, lowering TTL a few minutes before cutover **does not** shorten how long resolvers continue holding the old record.

Once the new system stabilizes, TTL can be raised back to a level matching operational needs. For records involved in DNS failover, consider not raising it too high because DNS caches can keep pointing to a failed endpoint after failover policy has shifted.

### 3.3. TTL Is Not Internet-Wide Change Propagation Time

Two concepts are frequently conflated:

- **Authoritative record change:** the authoritative DNS system starts answering with the new configuration.
- **Cache convergence:** recursive resolvers and clients gradually stop using the old result.

These occur at different times. Some percentage of users continuing to hit the old endpoint after cutover is **predictable**; you must keep the old endpoint running during the transition window, monitor actual requests, and base decommission criteria on evidence.

## 4. Cache Types That Commonly Break Cutover Plans

### 4.1. Positive Caching: Storing Successfully Resolved Records

A recursive resolver caches `A`, `AAAA`, `CNAME`, or other records according to their respective TTLs. When `www.example.com` is a CNAME to an ALB hostname, **multiple TTLs can exist in one lookup chain**:

```text
www.example.com    CNAME  alb-new.example.net   (its own TTL)
alb-new.example.net  A    203.0.113.20          (its own TTL)
```

Changing `www`'s CNAME depends on the CNAME record's cache; changing addresses at the CNAME target depends on the target name's records and ALB mechanics. Therefore, do not assume the entire resolution chain shares a single TTL.

### 4.2. Negative Caching: Caching Non-Existent Answers

If a client queries `api-new.example.com` before the record is created and receives `NXDOMAIN` or a nodata answer for that record type, resolvers may cache the **negative result** based on SOA parameters and DNS policy. After adding the record later, some resolvers may continue returning failures until the negative cache expires.

For instance, a test team lets an application call a new name before publishing it, then creates the record and concludes DNS is broken because `NXDOMAIN` persists. Distinguish: does authoritative already have the record, is the resolver holding a negative cache, or is the app caching the failure?

The remedy is to **create records before letting clients or health checks query them**, query authoritative directly, and budget time for negative caching if failed queries occurred earlier.

### 4.3. Browser, OS, Container, and Application Caches

Some runtimes retain resolved addresses in process memory, use connection pools, or reuse HTTP keep-alive connections. DNS TTL does not force an active TCP/TLS connection to disconnect and re-resolve.

Cases to watch out for:

- Java, proxies, HTTP clients, and apps with built-in DNS caches or internal TTLs.
- Mobile apps caching IPs/hostnames, holding long-lived connection pools, or going offline.
- DNS caching proxies in corporate networks/Kubernetes; caching rules may differ from Internet resolvers.
- ISP resolvers enforcing minimum TTLs or serving stale answers on upstream errors.

Therefore, DNS changes must coordinate with **connection draining**, sensible timeouts, and running both old and new backends concurrently during the overlap window.

### 4.4. Caching When Changing Nameservers

When migrating authoritative DNS providers, caching also affects **NS delegation at the parent zone** and data such as **DNSSEC DS records**. Lowering an `A` record's TTL does not change delegation TTL or resolve DNSSEC signing issues. That is a distinct migration type, covered by the checklist in section 10.

## 5. Which Records Need Switching When Running Behind Alibaba Cloud ALB?

Applications on Alibaba Cloud typically follow this flow:

```mermaid
flowchart LR
    U["HTTPS Client"] --> R["Recursive DNS"]
    R --> D["Alibaba Cloud DNS Public Zone"]
    D -->|CNAME| L["ALB DNS name"]
    U -->|HTTPS after resolution| ALB["ALB: listener + TLS"]
    L -. "DNS target" .-> ALB
    ALB --> ECS["ECS / ACK backend"]
    ECS --> DB["RDS / application data"]
```

The diagram shows domain relationships and request paths; it does not imply every DNS request hits authoritative DNS, as most may be served from cache. For a website behind ALB, Alibaba Cloud recommends **pointing a CNAME of your organization-owned hostname to the ALB's DNS name**. Avoid hardcoding a specific ALB IP/VIP/EIP into an `A` record just for quick switching, because the IP set can change across AZs and service states.

| Record | Role | Cutover note |
| --- | --- | --- |
| `A` | Maps hostname to IPv4 | Use when target is an appropriate static IPv4 operated as such |
| `AAAA` | Maps hostname to IPv6 | If IPv6 exists, migrate this access path intentionally as well |
| `CNAME` | Hostname is an alias for another hostname | Suitable for `www` pointing to ALB DNS name; never include `https://` or path |
| `NS` | Designates authoritative nameservers | Changed when switching authoritative DNS systems, distinct from ALB migration |
| `SOA` | Zone metadata, tied to negative caching behavior | Review when migrating zones or creating new names |
| `TXT` | Ownership verification, SPF/DKIM, and other uses | Do not accidentally omit during DNS provider migration |
| `MX` | Email routing | Must be preserved when the goal is only website migration |
| `CAA` | Restricts which CAs can issue certificates | Check before issuing/switching HTTPS certificates |

Under standard DNS rules, a name with a regular `CNAME` cannot simultaneously hold other records at the same owner name. This is especially important at the **zone apex** such as `example.com`, which must have SOA/NS. For the apex, choose a provider-supported record/alias solution or redirect from the apex to `www` instead of trying to create an invalid CNAME. ALIAS/flattening support is service-dependent and must never be assumed.

## 6. TTL and Load Balancing: DNS Is Not a Load Balancer

**DNS-based distribution:** authoritative DNS may return one or more addresses/aliases, sometimes by weight, location, or policy. Resolvers cache the answer and thus do not necessarily query authoritative DNS on every HTTP request.

**ALB-based distribution:** once a client reaches ALB, the load balancer selects a backend based on listener/routing rules, health checks, and backend configuration. This operates at the request or connection layer; clients do not need to re-resolve DNS when a backend ECS fails.

| Issue | Direct DNS records | ALB or GTM per their respective roles |
| --- | --- | --- |
| One backend ECS dies | Static DNS A record may keep returning the failed IP until updated/cache expires | ALB health checks can stop sending traffic to the failed backend per config |
| Replacing backends in one Region | Requires record updates if pointing directly to IPs | Keep CNAME to ALB; swap ALB backends with minimal public DNS impact |
| Failing over to standby Region | Manual record swap possible, impacted by TTL | Global Traffic Manager (GTM) supports policies and DNS failover health checks, still subject to TTL |
| 5% canary traffic | DNS weights only affect DNS answer probability, not guaranteed 5% HTTP requests | ALB routing/weighted forwarding (where supported) is better for request-level canarying |
| Rollback | Resolvers may keep holding the previous target address | Rolling back ALB backends/routing is less DNS-cache-dependent if DNS name is unchanged |

Alibaba Cloud DNS supports **weighted record values** for certain record types, yet weights reflect how DNS queries are answered rather than guaranteeing exact session or HTTP request proportions. A single large recursive resolver can represent thousands of users. Verify supported record types, editions, and weighting behavior before applying.

**Global Traffic Manager (GTM)** uses health checks and domain routing policies to steer toward healthy destinations. GTM cannot force every Internet resolver to switch immediately when a probe fails; external TTLs and caches still apply. If recovery must meet strict RTO targets, evaluate measures across application, load balancer, data, and DNS layers.

## 7. Distinguishing Three Types of Domain Cutovers

| Cutover type | What changes | Primary risk |
| --- | --- | --- |
| **Changing the target of an existing hostname** | `www.example.com` from old ALB to new ALB | Positive caching, existing connections, HTTPS, and dual-system data |
| **Changing authoritative DNS provider** | Registrar/registry changes NS delegation of `example.com` | Unsynced zone, NS/DS/DNSSEC cache, lost MX/TXT/CAA, registrar and propagation |
| **Changing application hostname/domain** | `old.example.com` or `old-brand.com` to `new-brand.com` | URLs, 301/302 redirects, cookies, OAuth callbacks, email, API clients, SEO, and certificates |

All three can happen together, but diagnosing and rolling back becomes much harder. Separate them into stages if possible. In the following sections, the main runbook focuses on **switching `www.example.com`'s target from an old ALB to a new ALB while keeping the hostname and DNS provider unchanged**.

## 8. End-to-End Scenario: Old ALB to New ALB

### 8.1. Inputs and Preconditions

Suppose `www.example.com` currently has the record:

```dns
; Pre-cutover state - illustrative names, not real records
www.example.com.  3600  IN  CNAME  alb-old.example.net.
```

The new ALB is created with illustrative hostname `alb-new.example.net`, a valid HTTPS certificate for `www.example.com`, listener 443, and healthy `orders-api` backends. The system reads/writes data from RDS/OSS consistently; you must verify whether old and new backends can safely write data concurrently.

**Acceptance criteria:**

- Users access `https://www.example.com` and receive correct content, valid certificate, and no redirect/cookie errors.
- 5xx errors, request timeouts, latency, login failures, and order failures remain within approved thresholds.
- The old ALB stays running during the transition window with enough capacity to serve users arriving via old caches.
- DNS update permissions, record restoration permissions, ALB permissions, and a designated go/no-go decision maker are ready.
- Synchronized clocks, change logs, dashboards, and communication contacts across DNS, application, and database teams are established.

### 8.2. Sample Cutover Schedule

Assume an initial TTL of 3,600 seconds and an edition allowing a 600-second TTL. This is an **illustrative relative schedule**; substitute real timestamps during execution.

| Milestone | Action | Evidence to capture |
| --- | --- | --- |
| T−2 days | Freeze record inventory, new ALB config, HTTPS, DB, and dashboards; test from lab network | New backend test sign-off, owner, and rollback plan |
| T−90 minutes | Lower `www CNAME` TTL from 3,600 to 600 seconds | Authoritative returns old record with new TTL |
| T−30 minutes | Over 3,600 seconds elapsed since TTL reduction; check multiple resolvers; confirm health checks | Old record on resolvers now shows ~600-second TTL; no functional errors |
| T−10 minutes | Freeze unrelated infrastructure changes; confirm decision maker | Dashboards, tokens, and DNS/ALB permissions ready |
| T0 | Switch `www CNAME` to `alb-new.example.net`, keep TTL at 600 seconds | Authoritative returns new record, log timestamp |
| T+10/20/40 minutes | Monitor DNS across multiple resolvers and request logs on both ALBs | Traffic shifts gradually, errors/latency within thresholds |
| T+60 minutes onward | Assess clients with old cache, long-lived connections, and business metrics | Decision to proceed, roll back, or extend overlap |
| After approved overlap period | Once stable, raise TTL appropriately, drain and decommission old system under control | Closure sign-off, proof no dependencies remain |

**Why T−90 minutes?** Because the old TTL was 60 minutes, lowering it 90 minutes before T0 provides more than one full original TTL cycle plus a verification margin. This is not a universal formula for every ISP/cache. If the old TTL is 24 hours, the schedule must start much earlier; if apps maintain long internal caches, extend the parallel-run duration.

### 8.3. Cutover Flowchart

```mermaid
flowchart TD
    A["Prepare new ALB, TLS, backends, data"] --> B["Lower TTL at least one old TTL in advance"]
    B --> C{"Preflight and health checks pass?"}
    C -->|No| X["Postpone DNS change, fix issues"]
    C -->|Yes| D["Update authoritative CNAME to new ALB"]
    D --> E["Monitor resolvers + both ALBs traffic + business metrics"]
    E --> F{"Errors exceed threshold?"}
    F -->|Yes| R["Roll back CNAME, keep both ALBs running"]
    F -->|No| G["Run in parallel until old cache subsides"]
    G --> H["Confirm stability, raise TTL and clean up old system"]
```

A DNS cutover should not coincide with incompatible database schema upgrades. If old and new apps share data, account for concurrent writes, backward-compatible schema migrations, sessions, and idempotency. A DNS rollback does not undo data mutations that have already occurred.

## 9. Phased Implementation Runbook

### Phase A — Baseline Survey

Collect all records related to the hostname: `A`, `AAAA`, `CNAME`, current TTL, zone name, authoritative NS, query-source policies if using intelligent DNS, GTM, WAF/CDN, and DNSSEC if enabled. Document any hardcoded endpoints in apps, mobile clients, cronjobs, or partner integrations.

Audit application architecture: does traffic pass through CDN/WAF/ALB; does ALB have listeners 80/443 and proper HTTPS redirects; do new backends have RDS/OSS/KMS/Redis connectivity and permissions; does the certificate SAN cover the exact domain; do health checks verify critical readiness?

### Phase B — Prepare the New Endpoint

1. Provision the new ALB's listeners/routing/backends, confirming targets are healthy across intended AZs.
2. Attach a valid TLS certificate for the client-facing hostname, checking SNI/Host, protocols, and ciphers.
3. Verify authentication/sessions/cookies, CORS, redirect URLs, OAuth callbacks, and WAF/CDN if present.
4. Confirm data and secrets: RDS connectivity, OSS permissions, environment config, data sync, or dual-version compatibility.
5. Build dashboards for request rate, 4xx/5xx, p95/p99 latency, timeouts, health checks, DB connections, order counts, and relevant error counters.
6. Establish concrete rollback thresholds approved by operations, e.g., 5xx rate exceeding limit over an observation window without immediate ALB/backend remediation.

**Verify the new ALB before editing DNS:** use a tool that overrides connection destination while keeping Host/SNI intact, such as:

```bash
# New ALB in this example is represented by alb-new.example.net.
# URL domain remains www.example.com to verify SNI and HTTP Host.
curl -v --connect-to www.example.com:443:alb-new.example.net:443 \
  https://www.example.com/health
```

`curl --connect-to` connects to the new ALB address while keeping the hostname in the URL to validate TLS and Host-based routing. Replace illustrative names with the real ALB DNS name. Do not use `-k` to bypass certificate verification during HTTPS acceptance testing.

### Phase C — Lower TTL Early

In **Alibaba Cloud DNS – Public Zone**, select the `www` record and set TTL to a smaller valid value (e.g., 600 seconds if the edition enforces this minimum). Record the old TTL, timestamp of change, and authoritative verification evidence.

**Wait at least one old TTL** before T0. During the wait, keep the target as `alb-old`; this allows resolvers to refresh the old answer with the shorter new TTL. Do not confuse lowering TTL with switching the target record.

### Phase D — Execute Cutover

At T0, change only the `CNAME` record from the old ALB name to the new ALB DNS name; keep the lowered TTL. Save exact before/after values and timestamp for rollback. Do not delete MX/TXT records in the zone, and do not touch NS delegation or DNSSEC in the same change window unless strictly required.

If the hostname also has `AAAA`, ISP/Region routing policies, or GTM, prepare corresponding steps for each path; verify which record actually takes effect under resolver policies. Do not conclude all users have switched merely because the default query on one machine returns the new ALB.

### Phase E — Observe and Decide

Monitor **two planes**:

- **DNS control plane:** is authoritative returning the new record? Have multi-network/multi-region recursive resolvers updated? Is returned TTL counting down or behaving unexpectedly?
- **Application data plane:** is actual traffic shifting gradually from old ALB to new ALB? Are success rates, errors, latency, TLS, logins, checkouts, and database metrics stable?

Authoritative returning the new record while the new ALB logs 5xx indicates a backend/routing/TLS fault to fix; resolvers returning the old record with remaining TTL is expected caching behavior to wait out; clients resolving new DNS yet holding sessions on the old ALB is expected connection reuse.

### Phase F — Closure

Only when metrics hit stability targets and no meaningful dependencies remain on the old ALB should you plan draining/decommissioning. Raise TTL back to an appropriate level when rapid switching is no longer needed. Retain backups, configurations, and recovery procedures per retention policy.

Never shut down the old ALB immediately at T+TTL assuming traffic is zero: ISPs may ignore TTL, apps may have private caches, TCP/TLS sessions may persist, and mobile clients may return after being offline.

## 10. When Truly Changing DNS Providers or Domain Names

### 10.1. Migrating Authoritative DNS Providers

If replacing Alibaba Cloud DNS with another provider or moving a zone from an old provider into Alibaba Cloud DNS, create a separate runbook:

1. **Inventory the entire zone:** `A/AAAA/CNAME/MX/TXT/CAA/SRV/NS`, wildcards, subdomain delegations, query-source policies, email records, and domain verification records.
2. **Build the zone at the new provider first:** import records and diff thoroughly; verify the new authoritative returns all needed data.
3. **Check DNSSEC:** if DS exists at the parent, follow provider-supported key/DS rollover procedures to avoid breaking the chain of trust. Never delete DS arbitrarily.
4. **Plan delegation transition time:** NS caching, parent TTL, resolver behavior, and keeping both providers serving during transition.
5. **Update NS at the registrar** using the supported workflow, recording old/new NS lists and timestamp.
6. **Keep both zones active** during the transition window to avoid failures for resolvers still querying old NS.
7. **Test email, website, APIs, and certificate issuance** from multiple resolvers before shutting down the old DNS system.

Lowering `www A`'s TTL is **not enough** to ensure fast NS delegation changes. When migrating a DNS provider with traffic steering, private zones, or GTM, migrate both logic and operational permissions—not just a handful of A/CNAME records.

### 10.2. Changing Hostname or Brand

If moving from `old-brand.example` to `new-brand.example`, beyond DNS you also need:

- HTTPS certificates for **both old and new names**, with proper HTTPS redirects.
- Planned 301/302 redirects, path mapping, and SEO/canonical/sitemap updates for websites.
- Updated OAuth/OIDC callbacks, cookie domains and SameSite, CORS, webhooks, API clients, payment callbacks, and links in emails.
- Updated firewall/WAF/CDN allowlists, CSP, CAA, and reverse proxy configs.
- Preserved `MX`, SPF, DKIM, DMARC, and email verification if email domains also change.
- Keeping the old name serving or redirecting long enough for clients and partners to transition.

**Key distinction:** DNS does not return HTTP `301` or `302`. To redirect browsers from an old URL to a new URL, you need a web server, CDN, ALB rule, or HTTP component supporting redirects.

## 11. Verifying DNS Before, During, and After Cutover

These examples use `dig` and `curl` on a host with those tools installed; hostnames use the placeholder `example.com`. On Windows, use WSL, a terminal with `dig`, or `nslookup`/PowerShell equivalents.

### 11.1. Identify Authoritative Nameservers

```bash
dig +short NS example.com
dig +trace www.example.com CNAME
```

`dig +trace` shows the delegation chain and per-tier answers, though it does not necessarily reflect specialized DNS policies (by Region/ISP) like a real client resolver. Take the returned authoritative NS name and query it directly:

```bash
dig @ns-authoritative.example.net www.example.com CNAME +noall +answer
```

Replace `ns-authoritative.example.net` with the **real authoritative NS** of the zone; do not treat it as a valid external hostname. Querying authoritative directly verifies published configuration, not whether all clients see it yet.

### 11.2. Compare Recursive Resolvers

```bash
dig @1.1.1.1 www.example.com CNAME +noall +answer
dig @8.8.8.8 www.example.com CNAME +noall +answer
dig www.example.com CNAME +noall +answer
dig www.example.com A +noall +answer
dig www.example.com AAAA +noall +answer
```

The TTL shown in `dig` output from a recursive resolver is usually the **remaining cache TTL**, not necessarily the original TTL configured in the DNS console. Two resolvers returning different records during cutover can be normal caching; combine timestamps, counting-down TTLs, and authoritative queries before declaring an error.

The public DNS servers above are merely **observation points**; their results do not represent every ISP, Region, or client. If the domain uses geo/ISP DNS policies, answers may differ across networks intentionally.

### 11.3. Verify Application Independently of DNS

```bash
curl -I https://www.example.com/

# Connect to the new ALB while still sending real domain Host and SNI:
curl --connect-to www.example.com:443:alb-new.example.net:443 \
  https://www.example.com/health
```

Check HTTPS certificate, status code, response body if needed, redirects, and ALB request logs. If DNS changed but curl fails HTTPS, inspect certificate/listener/SNI. If it returns `503`, check backend health and ALB routes. If errors occur only for some users, inspect specific resolvers, IPv6, ISPs, and regional access paths.

### 11.4. Build an Evidence Matrix

| Query source | Returned CNAME | Remaining TTL | HTTP via domain | Notes |
| --- | --- | ---: | --- | --- |
| Authoritative NS | `alb-new.example.net` | Configured TTL | N/A | Confirms authoritative updated |
| Public resolver A | `alb-new.example.net` | 410 seconds | 200 | Fresh cache |
| Public resolver B | `alb-old.example.net` | 95 seconds | 200 | Old cache still valid |
| Enterprise resolver | `alb-old.example.net` | Policy-dependent | 200 | Must keep old ALB running |
| Mobile client | May use old connection | Unknown | 200 | Monitor request logs instead of relying solely on DNS |

Values in the table are **simulated to illustrate logging**, not real measurements. To measure actual traffic shift rates, use ALB access logs/metrics, monitoring request rate, response status, and which endpoint clients hit.

## 12. Rollback When a DNS Cutover Fails

DNS rollback means **reverting the authoritative record back to its previous value**, not instantly revoking cached answers across all resolvers. Some resolvers will have already cached the new ALB; after rollback they keep pointing to the new ALB until their cache expires. Therefore, keep both the old and new ALBs serviceable during rollback while traffic hits both.

**Recommended procedure:**

1. Trigger rollback per predefined thresholds (e.g., checkout errors or 5xx above tolerance, widespread TLS errors, unhealthy new backends).
2. Log timestamp, symptoms, affected resolvers/endpoints, and test outputs for diagnosis.
3. Revert only `www CNAME` back to `alb-old.example.net`; keep TTL temporarily low to aid recovery.
4. Keep the new ALB running while clients still cache the new address; if the new ALB has a severe bug, mitigate or temporarily route backends to minimize impact.
5. Check authoritative DNS, multiple resolvers, and requests/metrics on both ALBs, confirming error drop and critical transaction recovery.
6. Assess data created on the new endpoint: orders, sessions, events, queues, webhooks, idempotency. Do not manually reverse data without a plan.
7. Once stable, decide whether to re-attempt or postpone cutover; raise TTL per final operational state.

**Critical limitation:** If the old ALB is no longer running, no DNS rollback can help clients still caching the old ALB. If the new app already applied backward-incompatible data schema changes, rolling DNS back to the old ALB can cause business errors. Rollback plans must be designed **before** cutover, covering application and data layers.

## 13. Common Errors and Troubleshooting

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| After editing CNAME, many users still hit old ALB | Resolvers caching old record under pre-change TTL | Check remaining TTL at resolvers, keep old ALB up, wait and monitor |
| Just lowered TTL but change has no effect | Resolvers already cached previous high TTL; edition TTL limits | Wait one original TTL, verify edition limits |
| New domain returns `NXDOMAIN` despite record creation | Negative caching; wrong delegation; record missing on right authoritative | Query authoritative, check SOA/NS, track negative cache TTL |
| Authoritative returns new record but site returns 502/503 | New ALB/backend/listener/routing or health check failing | Test via `curl --connect-to`, inspect access logs/health checks |
| HTTPS reports certificate mismatch after cutover | New ALB lacks certificate for hostname or SNI/routing wrong | Check TLS chain/SAN, listener, and Host/SNI |
| Some networks fail while others work normally | ISP cache, stale IPv6 record, Geo/ISP policy, WAF/CDN, or network path | Test across resolvers, both A and AAAA, correlate with request logs |
| Email stops after changing DNS provider | Forgot to copy MX/TXT/SPF/DKIM/DMARC, wrong delegation/DS | Diff old/new zones, check mail auth and DNSSEC |
| Set weighted DNS 10% but traffic is 50% | Resolver caching and uneven users per resolver | Measure HTTP traffic; use request-layer load balancing for accurate canarying |
| Rolled back yet customers still reach new endpoint | They still hold new DNS cache or open connections | Keep new endpoint serving, monitor and wait for caches/connections to expire |
| Some clients fail API calls after domain rename | Hardcoded URLs, CORS, cookies, OAuth callbacks, un-updated allowlists | Audit client/partner dependencies and redirect mechanisms |

Do not try to fix everything by flushing DNS on the administrator's laptop. Flushing one machine only clears local cache; it never clears ISP resolver caches or customer device caches. Diagnose from the **specific query source** and the failing layer.

## 14. Practice Exercise: Building a Cutover Plan with Rollback

**Context:** An Orders system has `www.example.com` CNAME'd to an old ALB; current TTL is 3,600 seconds. A new ALB is configured across multi-AZ ECS/ACK with `/health` and a domain certificate. Learners use a lab account or simulation; do not modify DNS for a customer-serving Production environment.

**Tasks:**

1. Trace the path from client to authoritative DNS, recursive resolver, ALB, and backend; identify where caches can live.
2. Build a TTL table for the current CNAME record, target 600-second TTL, and minimum pre-T0 wait time. Explain why TTL is not lowered at T0.
3. Check the Alibaba Cloud DNS Public Zone edition. If the lab uses Free/Personal, prove why a 60-second TTL is invalid; if another edition, check the current minimum.
4. Design a timeline from T−2 days to closure, including owners, before/after DNS records, HTTPS/ALB checks, health checks, parallel-run costs, and go/no-go criteria.
5. Write at least six tests: authoritative returns new record; resolvers A/B; HTTPS/SNI to new ALB; backend health; order transaction; DNS rollback while keeping new ALB up.
6. Design a fallback plan when some resolvers keep returning the old answer past configured TTL; state how to monitor actual traffic.
7. Extend the plan for changing authoritative DNS providers or migrating from `old.example.com` to `new.example.com`; highlight what must be added beyond swapping a CNAME.

**Acceptance form:**

| Test | Action | Expected result | Evidence |
| --- | --- | --- | --- |
| T01 | Read record at authoritative before T0 | Old CNAME, lowered valid TTL | `dig @authoritative` |
| T02 | Read record at authoritative after T0 | New CNAME | Timestamped query output |
| T03 | Query 2–3 recursive resolvers | May differ during cache window, then converge to new | Output + remaining TTL |
| T04 | Call new ALB over HTTPS with real hostname | Valid TLS, HTTP 200, right backend | `curl --connect-to`, logs |
| T05 | Test login/order placement flow | No data/session errors beyond threshold | Metrics and transaction results |
| T06 | Revert CNAME to old target in lab | Authoritative returns old; both ALBs keep serving during cache spread | DNS + access logs on both sides |
| T07 | After transition window | No significant dependencies left on old ALB | Traffic, client, connection report |

**Deliverables:** diagrams, record inventory, TTL table and timeline, runbook with owners, rollback thresholds, `dig/curl` evidence, ALB metric results, and lessons-learned report. If using a real lab account, use only authorized zones and endpoints, monitor ALB/ECS costs, and clean up resources properly.

## 15. Pre-Change Final Checklist

- [ ] Identify exact migration type: record target change, DNS provider change, or hostname/domain rename.
- [ ] Know authoritative NS, record/type, original TTL, DNS edition, and lowest allowed TTL.
- [ ] Lower TTL **before** cutover and wait at least one original TTL, buffering for non-compliant caches.
- [ ] Test HTTPS/TLS, Host/SNI, ALB listeners, backend health, and real business flows.
- [ ] Both old and new endpoints can serve during cache convergence; data layers are compatible.
- [ ] Inventory related records, including A/AAAA/CNAME; MX/TXT/CAA/NS/DS if changing zone or provider.
- [ ] Monitor authoritative, recursive resolvers, access logs, and application metrics.
- [ ] Assign owner, timestamp, rollback threshold, before/after records, and DNS edit permissions.
- [ ] Verify TTL/health checks if using GTM; do not treat DNS caching as instant failover.
- [ ] Decommission the old endpoint only after sufficient evidence and approval.

## 16. Alibaba Cloud Reference Documentation

- [Alibaba Cloud DNS — Configure TTL](https://www.alibabacloud.com/help/en/dns/pubz-how-to-modify-ttl-time) — caching mechanics, min/max TTLs, and TTL reduction workflow.
- [Alibaba Cloud DNS — Add DNS records](https://www.alibabacloud.com/help/en/dns/pubz-add-parsing-record) — A/AAAA/CNAME configuration and record limits by edition.
- [Alibaba Cloud DNS — Modify, delete and export DNS records](https://www.alibabacloud.com/help/en/dns/pubz-manage-resolution-records) — editing records and record sets.
- [Application Load Balancer — Configure a CNAME record](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb) — using ALB DNS names and verifying aliases.
- [Alibaba Cloud DNS — Weight configuration](https://www.alibabacloud.com/help/en/dns/pubz-weight-configuration) — DNS record weighting and distribution limits.
- [Alibaba Cloud DNS — Global Traffic Manager FAQ](https://www.alibabacloud.com/help/en/dns/gtm3-faq) — health checks, failover, and ISP cache effects.
- [Alibaba Cloud DNS — Health check](https://www.alibabacloud.com/help/en/dns/pubz-address-health-check) — combining health checks with GTM.

**Execution note:** Example domains, endpoints, metric thresholds, and timelines in this lesson are illustrative data. Before every real change, cross-check against your Alibaba Cloud DNS edition, Region, current caching behaviors, ALB/GTM settings, and application needs; a DNS cutover succeeds when **real users and transactions remain stable**, not merely when one `dig` command returns the new record.
