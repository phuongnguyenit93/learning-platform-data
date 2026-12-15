# TTL and Failover in DNS: Designing Secure, Verifiable Service Redirection

## 1. The Problem: How Does DNS Affect Resilience?

**Time to Live (TTL)** is the duration, in **seconds**, for which a DNS record may remain cached according to the record's TTL policy and resolver handling. **DNS failover** is the practice of changing DNS answers when a service, address, or deployment region fails so that **new** connections can reach a healthy serving point.

Example: `shop.example.test` has a primary server in Region A and a standby server in Region B. DNS currently returns A's address with a TTL of 300 seconds. When Region A goes down, monitoring can switch the authoritative answer to B. However, many recursive resolvers and clients **may continue using cached address A** until the relevant TTL expires or according to their own cache rules. Thus, a single successful record update **does not mean every user has switched to B**.

In the **DNS security** chapter of **SECURITY_NETWORK_SECURITY**, TTL and failover tie into secure network architecture: DNS protection, firewalls, VPNs, IDS/IPS, network segmentation, flow monitoring, connection authentication, and multi-region/cloud deployments. Good design must deliver **availability** while preserving **DNS answer integrity, configuration change permissions, and data protections**.

**Learning objectives:**

1. Explain record TTL, recursive/client caches, CNAMEs, negative caching, and serve-stale.
2. Distinguish **DNS failover**, load balancing, anycast, local failover, and nameserver/delegation changes.
3. Understand how TTL, health-check intervals, detection delays, policy switches, and client behavior shape recovery time.
4. Design active–passive or active–active architectures with health checks, hysteresis, failback, and origin protection.
5. Inspect authoritative and recursive answers using `dig`; build multi-region, time-based test matrices.
6. Write controlled DNS change runbooks, diagnose failures, and measure SLO/RTO attainment.

> **Practice scope:** all `example.test` domains and IPs in `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` in this lesson are for documentation and hypothetical labs only. Never run commands to alter public zones or simulate service outages outside systems you are authorized to manage.

## 2. DNS Mechanics and Where TTL Is Used

### 2.1. From Client to Authoritative Nameserver

~~~mermaid
flowchart LR
    C["Application / browser"] --> S["Stub resolver / OS cache"]
    S --> R["Recursive resolver"]
    R --> A["Authoritative DNS"]
    A -->|"RRset + TTL"| R
    R -->|"Answer, remaining TTL"| S
    S -->|"Destination address"| C
    C -. "TCP/TLS/QUIC session to selected address" .-> O["Origin / Load balancer"]
~~~

In reality, extra caching layers may sit in browsers, runtimes, proxies, sidecars, containers, or network appliances. The **authoritative nameserver** holds authoritative zone data; the **recursive resolver** queries on behalf of clients and caches results; the **stub resolver** or application receives the result to open connections.

**Crucial distinction:** TTL belongs to DNS records, not directly to open TCP, TLS, or HTTP sessions. An application holding a long-lived connection to IP A **is not forced** to drop that session and switch to IP B when the record's TTL expires.

### 2.2. TTL Is a Property of DNS Records, Not an "Internet-Wide Clock"

A Resource Record (RR) includes name, type, class, TTL, and rdata. RRs sharing **name, type, and class** form an **RRset**; RRs within the same RRset should carry consistent TTLs per protocol rules.

~~~dns
; Illustrative zone data, not a live zone.
$ORIGIN example.test.
$TTL 300
shop         300  IN  A      192.0.2.20
api          120  IN  A      192.0.2.30
app          300  IN  CNAME  shop.example.test.
~~~

In the example above:

- `shop.example.test.` has a **300-second** TTL on its A record.
- `api.example.test.` has a **120-second** TTL.
- `app.example.test.` aliases via CNAME to `shop.example.test.`; **each RRset in the chain carries its own TTL**.
- `$TTL 300` sets the default zone-file TTL for RRs omitting an explicit TTL; it **is not** a directive forcing every resolver to cache every zone record for exactly 300 seconds.

When a recursive resolver serves a cached record, the displayed TTL is normally the **remaining time**, counting down. If a resolver cached address A at time T0 with TTL 300 seconds, it can generally keep serving it until near T0 + 300 seconds without re-querying authoritative DNS. Other resolvers that cached it at different moments expire at different times.

### 2.3. Caching Layers Affecting When Destinations Switch

| Layer | Examples | What to Check |
|---|---|---|
| **Authoritative server** | Managed DNS platform, primary/secondary authoritatives | Effective TTL and data; sync state across nodes |
| **Recursive resolver** | Corporate resolvers, ISPs, public DNS | Remaining TTL, cache policies, min/max TTL, serve-stale, prefetching |
| **OS/stub** | Client, VM, or container OS | Caching behavior, re-query timing, configured resolvers |
| **Application/runtime** | Browsers, JVM, HTTP clients, DB drivers, proxies | App DNS caches, connection pools, keep-alive, retries |
| **Service discovery/gateway** | Service meshes, DNS proxies, internal discovery | Custom caches, re-resolution triggers, routing, endpoint selection |

These layers can make real switchover behavior diverge from ideal TTL math. Some engines enforce min/max TTL bounds, return **serve-stale** answers when authoritatives are unreachable, or run custom cache policies. Hence "TTL = 30 seconds" **never guarantees all clients switch to the new IP after 30 seconds**.

## 3. Positive Caching, Negative Caching, and Serve-Stale

### 3.1. Positive Caching

When a resolver receives a valid answer such as A, AAAA, CNAME, or MX, it caches the RRset per TTL. Changing `shop.example.test`'s A record at authoritative DNS does not actively flush old entries on resolvers worldwide.

**Timeline example:**

~~~text
T0      Recursive resolver R fetches A = 192.0.2.20, TTL 300.
T+40    Authoritative DNS updates to 198.51.100.20.
T+60    Client queries R: R can still return 192.0.2.20 with TTL ~240.
T+300   R's old cache expires under ideal model.
T+301   R performs fresh query and can fetch 198.51.100.20.
~~~

This is a **simplified simulation** omitting serve-stale, prefetch, TTL caps, and app caches. Other recursive resolvers expire on staggered schedules.

### 3.2. Negative Caching: NXDOMAIN and NODATA

DNS caches not only **positive** records, but also **non-existent names (NXDOMAIN)** and **missing RR types (NODATA)**. Under RFC 2308, negative caching duration uses the **minimum of the returned SOA RR's TTL and the SOA.MINIMUM field** in valid negative answers; verify actual resolver behavior.

Consequence: if `backup.example.test` **did not exist** and is created right at failover time, users who queried it earlier may keep receiving **negative cache** errors for a while. Failover designs should **pre-create standby hostnames/records** and verify resolution before incidents happen.

**Distinction:** negative caching is not the A record's TTL. Never lower an A record's TTL and assume creating a brand-new hostname converges on that same timer.

### 3.3. Serve-Stale

Some resolvers support **serve-stale**: when cached data expires past TTL and refreshing fails, the resolver can keep serving the expired entry to preserve DNS availability within configured bounds. This mechanism is described in **RFC 8767**.

Serve-stale helps when authoritative nameservers go down while the old backend IP still works. Conversely, if the old IP points to a **failed service**, serving stale data delays failover for those clients.

> Measure resolver behavior under live conditions; never deduce absolute convergence time solely from zone-file TTLs.

### 3.4. CNAME, SVCB/HTTPS, and Dependency Chains

If `www.example.test` is a CNAME to `site.cdn.example.test`, clients resolve both the **CNAME RRset** and the target's address RRset. Each RRset holds an independent TTL. Changing the CNAME does not invalidate cached A/AAAA records for the target; changing the target's A record does not force re-querying the CNAME.

With **HTTPS/SVCB** records or vendor alias/flattening mechanisms, inspect exact TTLs and synthesized response behavior in vendor docs. Never assume `TTL=60` on a frontend record governs every answer in the chain.

## 4. What Is DNS Failover and What Can It Not Do?

### 4.1. Active–Passive Scenario

A system has:

- **Primary:** Region A, address `192.0.2.20`.
- **Standby:** Region B, address `198.51.100.20`.
- **Authoritative DNS:** returns primary when healthy, switches to standby once health policy confirms primary is unresponsive.

~~~mermaid
flowchart TD
    U["New client"] --> R["Recursive DNS"]
    R --> AD["Authoritative DNS / health-based answer"]
    H["Independent health checks"] --> AD
    AD -- "Primary healthy" --> A["Primary / 192.0.2.20"]
    AD -- "Primary unhealthy" --> B["Standby / 198.51.100.20"]
    R -. "May still cache old IP" .-> A
~~~

**DNS failover steers new connections to a new destination via name resolution.** It does not:

- Actively close open TCP/TLS/QUIC connections hitting the old IP.
- Force recursive resolvers and clients to drop caches early.
- Guarantee application data replicated cleanly or standby has adequate capacity.
- Replace local load balancers, database HA, queue durability, or split-brain safeguards.
- Automatically fix firewalls, TLS certificates, routes, DNSSEC, or access permissions in the standby region.

### 4.2. Comparing Failover Mechanisms

| Mechanism | Target Selection | Strengths | Key Limitations |
|---|---|---|---|
| **DNS active–passive** | DNS returns primary or standby by health/policy | Simple at hostname level; works cross-region | Caches and client behavior make convergence uneven |
| **DNS active–active** | DNS serves multiple regions via weighted/latency/geo or health policy | Distributes load, cuts single-region reliance | Must handle data sync and per-region health; caching skews weights |
| **Load balancer with stable VIP** | VIP stays fixed; LB selects healthy backends | Backend failover occurs without clients changing DNS | VIP/LB and live connections must be HA-designed |
| **Anycast/BGP steering** | Multiple sites advertise same IP; routing picks path | Network-layer steering | Dependent on routing/providers; does not replace app health checks |
| **Application/service discovery** | Clients/gateways pick endpoints by live state | Reduces DNS TTL reliance when well-designed | Requires client/discovery support and retry/state handling |

Never use "DNS failover" as a catch-all label for high availability. When SLOs demand sub-second recovery or preserving active sockets, DNS changes alone cannot meet the target.

### 4.3. Do Not Use NS/Delegation Changes for Routine App Failover

Changing **nameservers/delegation** is not like editing A/AAAA records. Parent/child NS RRsets, glue, DS/DNSSEC, and their caches carry separate TTLs and workflows. Changing authoritative DNS providers or delegations requires dedicated migration procedures, not emergency app-outage switching.

For application failover, rely on health-based answers at already-provisioned authoritative DNS or another suitable HA tier rather than altering NS records mid-incident.

## 5. How Does TTL Affect Recovery Time?

### 5.1. Breaking Down Switchover Time

A failover passes through several stages:

1. **Failure starts:** primary stops meeting health targets.
2. **Detection:** health monitoring observes enough consecutive failures.
3. **Decision:** policy triggers switchover, subject to anti-flapping conditions.
4. **Authoritative DNS update:** new answer takes effect across authoritative nodes.
5. **Cache expiration:** recursive resolvers and downstream caches fetch the new answer per their lifecycles.
6. **Client reconnection:** apps re-query DNS and open fresh connections to standby.
7. **Standby serving:** Region B services and dependencies handle requests cleanly.

~~~mermaid
flowchart LR
    A["Primary fails"] --> B["Health check confirms"]
    B --> C["Policy switches target"]
    C --> D["Authoritative returns standby IP"]
    D --> E["Resolvers/clients fetch new answer"]
    E --> F["Clients open new connections"]
    F --> G["Standby serves successfully"]
~~~

A planning estimation model:

\[
T_{\text{user recovery}} \approx
T_{\text{detect}} +
T_{\text{decision}} +
T_{\text{authoritative}} +
T_{\text{cache/client}} +
T_{\text{application}}
\]

Here **the cache/client component varies as a distribution across user groups rather than a single constant**, and stages can overlap. This formula helps locate bottlenecks; it **sets no guaranteed upper bound** for every client.

### 5.2. Example: 300-Second vs. 30-Second TTL

Suppose health checkers take **20 seconds** to confirm failure and authoritative DNS updates immediately upon decision. A recursive resolver cached A right as the primary began failing:

| Idealized Scenario | 300-Second TTL | 30-Second TTL |
|---|---:|---:|
| Detection and authoritative switch | 20 seconds | 20 seconds |
| Resolver cache refreshed just before failure | Up to ~300 seconds left | Up to ~30 seconds left |
| When resolver re-queries in simple model | ~300 seconds from cache fill | ~30 seconds from cache fill |
| Timing guarantee across all clients | **Not guaranteed** | **Not guaranteed** |

Never mechanically add **20 + 300** here, because the cache countdown started before health checks detected the outage; stages run **in parallel**. Another resolver caching the old record right before authoritative switchover experiences different timing from **failure onset**. Measure from **multiple recursive resolvers and clients**.

Lower TTLs generally prompt resolvers to refresh sooner after changes, **yet never guarantee every app re-resolves**, especially with connection pools, runtime caches, or serve-stale.

### 5.3. Trade-Offs of Very Low TTLs

| Low TTL | High TTL |
|---|---|
| Resolvers can pick up address changes sooner | Cuts authoritative query frequency while caches hold |
| Raises cache misses/refreshes at recursive resolvers | Fewer refresh lookups for stable data |
| Can increase authoritative load and DNS query dependency | Slower address transitions when targets move |
| Still cannot override app caches, min TTLs, or serve-stale | Extends exposure to old addresses during incidents |
| Fits high-agility needs when DNS infra is sized for load | Fits stable records when aligned with RTO |

**Quantitative illustration:** in a simplified model, a resolver seeing steady traffic for an RRset refreshes roughly **once every TTL seconds**. A 30-second TTL can generate roughly **10× as many refresh queries** as a 300-second TTL. This is not a rule for total global QPS because resolver counts, traffic patterns, prefetching, min/max TTLs, negative caching, and cache architectures vary.

### 5.4. RTO and RPO Are Not TTL

- **RTO (Recovery Time Objective):** maximum acceptable outage duration before service recovers to target level.
- **RPO (Recovery Point Objective):** acceptable data loss measured as time/lag to last consistent state, depending on architecture.
- **DNS TTL:** a record caching parameter, **not an end-to-end recovery SLA**.

A 60-second TTL does not mean RTO is guaranteed to be 60 seconds. And even if DNS shifts clients to Region B, if B's database lacks recent transactions, you still face an **RPO** failure.

## 6. Designing Proper Health Checks for DNS Failover

### 6.1. What Should Be Checked?

Checking only ICMP ping or TCP/443 open can report a host reachable even when **the application is broken**. Checks should reflect the serving capability DNS points users toward:

| Check Type | What It Detects | Limitations |
|---|---|---|
| ICMP/ping | Basic network reachability | ICMP may be blocked; checks no app logic |
| TCP connect | Listener and TCP path to target | Does not verify HTTP/TLS/DB health |
| TLS handshake | TLS negotiation works at endpoint | Does not confirm business API or data health |
| HTTP health endpoint | App returns expected status/payload | Can be too shallow if dependencies are skipped |
| Controlled readiness | Able to handle essential dependencies | Avoid health endpoints causing load or circular failures |
| Synthetic transaction | Tests representative user workflows | Expensive; can skew metrics if run too aggressively |

Define **what healthy means**: should Region B receive users if its API responds yet database replication lags? For read/write apps, health checks must align with data-safety and recovery rules.

### 6.2. Probing from Multiple Independent Vantages

A timeout from a single probe may reflect **the monitor's own network path**, not a global service outage. Probe from multiple independent networks/regions, require consensus thresholds, rule out the monitor's own DNS resolver failing, and track results over time.

**Beware common-mode failures:** if all health probes traverse the same DNS, VPN, NAT, ISP, or shared dependency, a single shared failure can make healthy regions look down simultaneously.

### 6.3. Hysteresis and Preventing Failover/Failback Flapping

**Hysteresis** requires a condition to persist across consecutive checks before flipping state:

~~~text
HYPOTHETICAL POLICY EXAMPLE:
- Probe every 10 seconds.
- Primary marked unhealthy after 3 consecutive failures.
- Switch to secondary only when secondary health, data, and capacity pass.
- Do not fail back after 1 successful primary probe.
- Require multiple consecutive healthy probes plus a stabilization cooldown before failback.

Note: 3 x 10 seconds is not always exactly 30 seconds detection:
failure timing, request timeouts, scheduler jitter, and probe windows all affect it.
~~~

Choose timeouts, failure counts, and cooldowns from SLOs and real telemetry rather than copying example numbers verbatim. **Failback** to primary should usually be more conservative than initial failover to avoid oscillating traffic or writing split data across unsynced regions.

## 7. Active–Passive and Active–Active

### 7.1. Active–Passive

Region A serves primary traffic; Region B stands ready. When A fails health checks, DNS shifts to B.

**Pros:** simpler operations and fewer write-conflict risks when only one region accepts writes. **Challenges:** standby must be tested regularly with sufficient capacity, data, and configs; cold-starting standby on failure often blows past RTO.

Standby checklist: TLS certs, hostnames/SNI, secrets, IAM, firewalls/security groups, internal DNS, databases, queues, outbound APIs, logging, autoscaling, quotas, load balancers, backups, and change control. Standby **returning HTTP 200** does not prove it can process live transactions.

### 7.2. Active–Active

Two or more regions serve traffic concurrently via weighted DNS, health-aware routing, or global steering.

**Pros:** standby regions already handle real traffic, stay continuously exercised, and share load. **Challenges:** data synchronization, cross-region traffic, session affinity, write authority, capacity cost, and overflow capacity when one region drops.

If A carries 50% of traffic and fails, B must absorb that extra 50% immediately; never assume autoscaling reacts fast enough. **Weighted DNS does not deliver exact traffic percentages** because recursive caching, resolver distribution, and client behavior skew real ratios.

### 7.3. Regional Failover Does Not Replace Per-Service Failover

An application spans frontend, API, caches, DBs, IdP, queues, DNS, and logging. Switching only public web DNS can leave dependencies pointing back at Region A. Maintain a **dependency map** clarifying roles for:

- External DNS failover for public endpoints.
- Internal load balancers for regional backends.
- Database clustering/replication mechanisms.
- Internal DNS/service discovery for service-to-service APIs.
- Application-level session handling, retries, idempotency, and leader election.

## 8. Configuration and DNS Answer Examples

### 8.1. Zone Records Before Incident

~~~dns
; Hypothetical zone for example.test.
$ORIGIN example.test.
$TTL 300
shop   60 IN A     192.0.2.20
shop   60 IN AAAA  2001:db8:100::20
api   120 IN A     192.0.2.30
~~~

A and AAAA RRsets can hold distinct TTLs, and **both IPv4 and IPv6** need coordinated failover policies on dual-stack services. `2001:db8::/32` is an IPv6 documentation prefix.

### 8.2. Answers After Regional Switchover

~~~dns
; Illustrative failover policy answer when primary is unhealthy.
$ORIGIN example.test.
shop   60 IN A     198.51.100.20
shop   60 IN AAAA  2001:db8:200::20
~~~

These two snippets depict **returned record states**, not a native health-check mechanism inside static DNS records. Deciding **when to serve A vs. B** must be driven by a supported DNS routing/provider platform or controlled change workflow.

### 8.3. What About Switching a CNAME Instead of an A Record?

~~~dns
shop           60 IN CNAME active-region.example.test.
active-region  60 IN A     192.0.2.20
~~~

If you switch the CNAME from `active-region` to `standby-region`, resolvers may hold the **old CNAME** until the CNAME's own TTL expires. If you instead change the target's A record, that target A RRset's TTL governs when the new address appears. When designing alias chains, inspect **every RRset** and avoid deeply nested CNAME chains that complicate diagnostics.

**Zone apex note:** standard CNAMEs cannot sit at the zone apex alongside mandatory SOA/NS records. Features like **ALIAS/ANAME or CNAME flattening** are vendor-specific implementations; inspect provider docs for exact TTL and synthesized-response semantics.

## 9. Observing TTL and Testing Failover with dig

All commands below assume a DNS lab at **documentation-range** addresses configured and authorized by you. Without such a lab, **read these purely as syntax examples** rather than expecting documentation IPs to respond on the Internet.

### 9.1. Querying the Authoritative Server Directly

~~~bash
# Hypothetical authoritative lab DNS at 192.0.2.53.
# +norecurse asks the server not to perform recursion.
dig @192.0.2.53 shop.example.test A +norecurse +noall +answer
dig @192.0.2.53 shop.example.test AAAA +norecurse +noall +answer

# Inspect header and flags, checking AA flag on authoritative responses.
dig @192.0.2.53 shop.example.test A +norecurse
~~~

**Verify:** A/AAAA records, declared TTL, and the **AA (Authoritative Answer)** flag when answered authoritatively. In real environments, query **multiple authoritative nodes** after zone edits to catch out-of-sync servers.

### 9.2. Querying a Recursive Resolver and Watching Remaining TTL

~~~bash
# Hypothetical lab resolver at 192.0.2.54.
dig @192.0.2.54 shop.example.test A +noall +answer

# Re-run shortly after to compare remaining TTL.
dig @192.0.2.54 shop.example.test A +noall +answer

# Compare across different lab resolvers if needed:
dig @192.0.2.55 shop.example.test A +noall +answer
~~~

**Hypothetical output:**

~~~text
shop.example.test.    58 IN A 192.0.2.20
# Shortly later on the same resolver:
shop.example.test.    41 IN A 192.0.2.20
# After cache expires and authoritative changed:
shop.example.test.    60 IN A 198.51.100.20
~~~

TTL shifts reflect cache misses/refreshes, prefetching, and resolver policies; TTLs do **not** always count down smoothly across repeated checks. To simulate failover in a lab, toggle health state inside **your authorized DNS controller** rather than expecting query tools to alter records.

### 9.3. Checking Alias Chains and Negative Caches

~~~bash
# View alias
dig @192.0.2.54 app.example.test CNAME +noall +answer

# Query A to see related RRsets returned by resolver.
dig @192.0.2.54 app.example.test A +noall +answer

# Non-existent lab hostname: inspect RCODE and SOA in authority section.
dig @192.0.2.54 missing.example.test A +noall +comments +authority
~~~

When **NXDOMAIN** appears, inspect the accompanying SOA and negative caching policy. Never assume lowering an A record's TTL controls caching of an NXDOMAIN response.

### 9.4. Verifying HTTPS Serving at the Standby Target

~~~bash
# Single request to standby IP over HTTPS; hostname preserved
# to verify SNI and certificate for shop.example.test.
curl -I --connect-timeout 3 --max-time 10 \
  --resolve shop.example.test:443:198.51.100.20 \
  https://shop.example.test/health
~~~

This command **skips normal DNS lookup for that single check**, isolating verification of the standby endpoint under its real hostname. It **does not prove** recursive DNS switched over and must never replace real client DNS tests. Require an active HTTPS endpoint, valid certificate, and proper lab setup; never skip certificate verification to declare standby ready.

### 9.5. Reconciling Recursive DNS with Application Connections

If a host's DNS lookup already sees B while the application keeps hitting A, inspect **in-process caches, HTTP connection pools, proxies, pre-resolved addresses, and retry logic**. A standalone `dig` command does not mirror the resolver library and caching inside a running application process.

## 10. Designing Safe Failover with DNSSEC

**DNSSEC** uses digital signatures so resolvers can verify **origin authenticity and integrity** of DNS data. It does not encrypt queries and never monitors service health.

During failover:

- If your DNS provider synthesizes dynamic failover answers, ensure **returned RRsets remain properly signed and served** under their DNSSEC architecture.
- Record TTLs, **RRSIG validity**, DNSKEY, DS, and zone signing state are separate concerns. Never equate "TTL expired" with "signature expired."
- When changing DNS providers or rotating keys/DS, trust-chain breaks cause validating resolvers to return **SERVFAIL**, even when A records are right.
- Test **IPv4/IPv6, all authoritative nodes, and validating resolvers** after major edits.
- Avoid changing DNSSEC/delegation at the exact same moment as an emergency regional failover unless covered by tested runbooks.

**Important:** DNSSEC blocks certain data-forging attacks at the validation layer, yet **does not ensure answers point to a healthy destination**. If a DNS admin account is hijacked and the zone is validly re-signed with a bad IP, DNSSEC will validate the hijacked record. Pair with IAM/MFA, change controls, and config monitoring.

## 11. Security Risks in DNS Failover

### 11.1. Unauthorized Control Over DNS Changes

Permissions to modify authoritative DNS, health policies, and routing are highly sensitive: attackers or misconfigurations can redirect traffic to untrusted hosts, causing outages or data exposure. Core controls:

1. **MFA, dedicated admin accounts, least privilege, and approval workflows** for DNS changes.
2. Manage **API tokens/secrets** via a secret manager; never embed them in scripts, repos, or logs.
3. Enable **audit logs** and alerts on edits to records, TTLs, routing policies, health checkers, or nameservers.
4. Use **Infrastructure as Code** with peer review where suitable, clear diffs, and rollback support.
5. Verify **standby targets** before adding them to policies: resource ownership, TLS, firewalls, mTLS/IAM, and data readiness.

### 11.2. Misconfigurations Breaking User Segments

Common failures:

- A health checker hits localized packet loss and **triggers premature failover** while primary remains healthy for most users.
- Standby returns HTTP 200 on `/health` while its database is unready, failing live transactions.
- **A** switches over while **AAAA** still points to the broken region; IPv6-preferring clients keep failing.
- CNAME points to a standby hostname not yet created or still negatively cached.
- Region B's firewall/WAF/CDN rejects the hostname, certificate, or client ranges.
- Weighted/geo DNS keeps sending a subset of recursive resolvers to an unhealthy site.
- Aggressive auto-failback triggers **flapping**, splitting user sessions across regions.

### 11.3. DNS Amplification and DNS Service Availability

Authoritative or recursive DNS systems themselves can face DDoS attacks. Low TTLs increase authoritative query frequency under certain traffic patterns, requiring proper capacity sizing, DDoS-resilient DNS providers, distributed authoritatives, and resolver hardening. **Never open internal recursive DNS as an open resolver** to support failover; restrict recursion and monitor query anomalies.

### 11.4. Consistency Across Internal and Public DNS

With **split-horizon/split-view DNS**, one domain returns different targets across LAN, VPN, cloud, and Internet. Failing over public DNS may not update private zones. Include every view and network path in your test matrix, protecting management/app paths as part of network segmentation.

## 12. TTL and Failover Implementation Process

### Step 1 — Define Scope and RTO/RPO

Identify protected apps, priority user groups, acceptable data loss, and acceptable downtime. Evaluate whether **pure DNS failover** fits requirements or whether load balancers/VIPs/anycast or app-layer HA are needed.

### Step 2 — Map Dependencies

Trace client → resolver → authoritative → CDN/LB → origin → database/IdP/queues. Note TLS termination points, NAT, network segmentation, internal/public DNS, IPv4/IPv6, and long-lived connections. Flag every path that **does not shift** automatically when DNS changes.

### Step 3 — Prepare Standby

Verify standby data, secrets, certificates, access permissions, firewalls, endpoints, and capacity. Use direct-endpoint checks (like `curl --resolve` in a lab) before shifting live traffic. Pre-provision required hostnames/records to avoid negative caching.

### Step 4 — Choose TTLs Using Data

Measure DNS QPS, current TTLs, authoritative headroom, resolver distribution, runtime DNS caches, and app latency. Pick TTLs based on **RTO targets and operational capacity**, not the slogan "as low as possible." Before planned maintenance, lower TTLs **early enough ahead of the old TTL** so prior caches expire; still account for non-compliant caches.

### Step 5 — Design Health Policies

Select readiness-aware health endpoints, multi-vantage probing, consecutive failure thresholds, cooldowns, standby-health checks, and failback gates. Eliminate **single points of failure in the DNS orchestration or monitoring plane**.

### Step 6 — Run Authorized Drills

Drill in a lab or isolated test environment with non-sensitive data. Measure end-to-end timings from simulated fault, health detection, authoritative switch, and recursive convergence through client success on standby. Test IPv4/IPv6, VPN/split DNS, TLS, and app caching.

### Step 7 — Phased Rollout and Monitoring

Where supported, use canary/weighted DNS shifts to verify standby handles a small share of live traffic cleanly. Watch latency, error rates, database replication, capacity, DNS answer distribution, and user feedback; keep rollback ready.

### Step 8 — Lifecycle Reviews

Whenever IPs, endpoints, CDNs, DNS providers, certificates, health paths, databases, or routes change, update diagrams and re-drill. Govern TTL/routing edits as **security change management**, not casual "IP edits in DNS."

## 13. Test Matrix

| Test ID | Objective | Method | PASS Criteria |
|---|---|---|---|
| **TTL-01** | Authoritative returns expected TTL | Query authoritative nodes directly | TTL and RRset match design across all nodes |
| **TTL-02** | Observe remaining TTL in recursive cache | Query same resolver across timestamps | TTL countdown observed cleanly; no false instant-refresh assumption |
| **DNS-01** | Active–passive picks right target | Toggle primary healthy/unhealthy in lab | Authoritative switches IP per policy |
| **DNS-02** | A/AAAA consistency | Query A and AAAA pre/post switch | Neither address family stays pointed at broken region unintentionally |
| **DNS-03** | CNAME/aliases do not retain wrong target | Trace full chain and record per-RRset TTL | Aliases and final targets update cleanly |
| **DNS-04** | No surprise negative caching | Verify standby hostname exists before drill | No unexpected NXDOMAIN/NODATA |
| **HEALTH-01** | Accurate failure detection | Simulate app fault in lab | State flips only after approved threshold, never single probe |
| **HEALTH-02** | Prevent premature failback | Restore primary health, measure cooldown | State stabilizes before failing back |
| **APP-01** | Standby serves HTTPS/API | Connect using real Host/SNI/TLS | Valid TLS and test transaction succeeds |
| **CACHE-01** | Multi-network resolver convergence | Compare public/corporate/VPN recursive resolvers | Record convergence distribution and new-answer share |
| **SEC-01** | Valid DNSSEC post-switch | Query validating resolvers, inspect SERVFAIL/AD in context | Zero validation failures caused by switch |
| **SEC-02** | Least-privilege DNS edit access | Review IAM, MFA, audit logs, token scopes | Enforces least privilege and full audit trail |
| **FAIL-01** | No unintended side origin paths | Audit firewall/CDN/standby routes | Traffic reaches standby only through approved architecture |
| **RECOV-01** | Recovery meets SLO | Synthetic transactions from diverse clients | Measured real RTO across cohorts, error rates, and timestamps |

### 13.1. Distinguishing PASS, FAIL, and INCONCLUSIVE

- **PASS:** outcome matches objective **and** logs/evidence confirm it at the right layer—e.g., authoritative flips to B after health failure, test clients via resolver X get B, and HTTPS with matching SNI succeeds.
- **FAIL:** evidence contradicts expectations, such as standby failing to activate despite unmet health policy or IPv6 remaining pointed at the broken primary.
- **INCONCLUSIVE:** invalid test or missing evidence—such as an unconfigured lab DNS, stopped health checker, uncontrolled resolver cache, or test endpoint down for unknown reasons.

**Never treat one `dig` returning address B as proof every user has recovered.** Measure across multiple networks/resolvers and at the application layer.

### 13.2. Sample Drill Record

~~~yaml
exercise_id: DNS-FAILOVER-LAB-01
scope: shop.example.test
environment: isolated-lab
mode: active-passive
primary: 192.0.2.20
standby: 198.51.100.20
record_ttl_seconds: 60
start_time_utc: "2026-11-28T02:00:00Z"
expected:
  authoritative_switch: after-approved-health-threshold
  tls_hostname: shop.example.test
  client_recovery: measured-not-assumed
evidence:
  - health-check-timeline
  - authoritative-answer-before-after
  - recursive-answer-time-series
  - dual-stack-results
  - client-tls-and-application-results
  - dns-change-audit
outcome: pending-execution
~~~

This template **does not imply the test already ran**; timestamps and IPs illustrate the evidence structure.

## 14. DNS Failover Incident Playbook

### Phase A — Detection and Classification

1. Receive application/health alerts; log **UTC timestamp**, hostname, A/AAAA record types, and affected user groups.
2. Isolate whether the fault lies in **app/origin**, **network path**, **TLS**, **recursive resolver**, **authoritative DNS**, or **DNSSEC**.
3. Check health-checker dashboards and logs; never trigger failover on a single probe timeout.

### Phase B — Protect Data and Verify Standby

1. Verify standby readiness, connectivity permissions, capacity, TLS certs, and database replication state.
2. If split-brain write conflicts threaten, align with data owners and leader/replication gates before opening traffic.
3. Confirm CDN/LB-to-standby paths obey segmentation, firewalls, and source controls.

### Phase C — Execute Controlled DNS Redirect

1. Check whether automated health policy already switched; if manual action is needed, use authorized accounts and change tracking.
2. Verify answers **from authoritative servers**, not solely caching recursive resolvers.
3. Verify A/AAAA, aliases, and all DNS views (public/private/VPN).
4. Avoid guessing-based flushes across uncontrolled external recursive caches; instead measure convergence and support affected clients.

### Phase D — Monitor Users and Recovery

1. From diverse networks, monitor resolvers, HTTPS/API with proper SNI, success rates, p95/p99 latency, and core transactions.
2. Watch clients sticking to primary via open sockets, caches, or retries; evaluate load-balancer/gateway connection draining if needed.
3. Watch capacity and errors on standby, databases, queues, authoritative DNS, and monitoring.
4. When primary recovers, enforce **failback gates** and confirm data sync to prevent flapping.

### Phase E — Post-Incident Review

Capture the full timeline: **T_failure, T_detect, T_decision, T_authoritative_change, T_resolver_observed, T_client_success**. Separate root cause from factors extending recovery; document security changes, IAM/audits, and runbook updates.

## 15. Diagnosing Common Failures

| Symptom | Hypothesis | Verification |
|---|---|---|
| Authoritative serves B yet some clients still hit A | Recursive/app cache, old TTL, serve-stale, persistent sockets | Query client's exact resolver; check caches and sockets |
| One resolver returns A, another returns B | Staggered cache expiry or geo/location routing | Compare remaining TTL, vantage, ECS if used, provider routing |
| A switched yet browsers still fail | AAAA still points to A or client prefers IPv6 | Query both A/AAAA; verify dual-stack |
| `dig` succeeds yet app does not switch | App DNS cache, connection pools, proxy resolving once | Inspect runtime and connection reuse |
| New standby hostname returns NXDOMAIN | Negative cache, wrong zone, or uncreated record | Check SOA/negative TTL and authoritative consistency |
| DNS returns right B yet HTTPS cert fails | SNI/Host/CA issue or missing cert on B | `curl --resolve` keeping hostname and validating TLS |
| DNSSEC validating resolvers return SERVFAIL | Mismatched DS/DNSKEY/RRSIG or expired signatures | Inspect chain of trust and change audits |
| Failover oscillates back and forth | Health check lacks hysteresis or unstable dependency | Review probe history, cooldown, and readiness |
| B returns health 200 yet API errors | Health check too shallow; DB/queue unready | Run synthetic transactions and check DB/queue telemetry |
| Only VPN network fails | Split DNS, routing, ACL, or internal resolver differs from public | Compare DNS views and app network paths |
| Changed NS yet DNS unstable | NS/delegation/glue/DS have separate TTLs and workflows | Inspect parent/child authoritatives and DNSSEC |
| Lowered TTL yet recovery remains slow | Old caches, min TTL, app sockets, serve-stale, or slow detection | Trace multi-layer timeline instead of configured TTL alone |

### 15.1. Splitting Incidents with Two Questions

**Question 1: Does DNS return the right address?** Check authoritative first, then the user's recursive resolver. If authoritative is wrong, fix policy/zone/health first. If authoritative is right yet resolvers differ, focus on caching and DNS views.

**Question 2: Does the right address serve cleanly?** Test HTTPS with proper hostname/certificate directly against B vs. via normal DNS. If DNS is right yet the app fails, focus on standby readiness, firewalls, dependencies, and TLS—never keep lowering TTL blindly.

## 16. Case Study: E-Commerce Website Loses One Region

### 16.1. Hypothetical Context

A website has:

- `shop.example.test`, A/AAAA TTL set to **300 seconds**.
- Region A (`192.0.2.20`) active primary; Region B (`198.51.100.20`) pre-provisioned standby.
- Health checks probe HTTPS readiness from multiple regions.
- Database replicates A → B; data owners must confirm safety before promoting B for writes.
- Some users connect behind corporate/VPN resolvers with independent caches.

In this hypothetical outage, Region A's API stops serving. Health policy flips authoritative DNS to Region B once thresholds pass.

### 16.2. Illustrative Timestamp Observations

| Timestamp (Hypothetical) | Event | Meaning |
|---|---|---|
| 10:00:00 UTC | Region A begins failing | Impact clock starts |
| 10:00:25 UTC | Health policy confirms failure | 25-second detection lag |
| 10:00:28 UTC | Authoritative returns B's IP | DNS control plane switched |
| 10:01:00 UTC | Some resolvers now return B | Early client cohort can recover |
| 10:03:40 UTC | Many remaining resolvers fetch B | Earlier caches held A longer |
| 10:04:10 UTC | One app holding open sockets to A | Re-resolution lags behind DNS state |

**Do not infer from this table that all clients recovered by 10:04:10.** Different cohorts behave differently; measure **live transaction success rates over time** to determine true RTO. Some resolvers may serve old data even beyond these milestones due to custom policies.

### 16.3. Improvements to Consider

1. Set failover RRset TTLs based on RTO and authoritative capacity—for example, testing **60 seconds in a lab** and measuring resolver/app impact.
2. Audit **client DNS caches, connection pools**, and retry logic, not just DNS configs.
3. Handle both A and AAAA equally, plus alias/HTTPS records if used.
4. Keep standby warm and check **database consistency, TLS, firewalls, IdP, logging, capacity**.
5. Use multi-vantage health checks, hysteresis, and gated failback.
6. If SLOs cannot tolerate DNS cache delays, evaluate **LB/VIP/anycast or service-discovery/client failover**.
7. Record layered timelines and drill periodically rather than merely declaring "DNS updated."

## 17. Common Mistakes

| Misconception | Accurate Explanation |
|---|---|
| "TTL = 60 means failover finishes in 60 seconds." | TTL is a caching hint; excludes detection, policy, app caches, sockets, and standby readiness. |
| "Once A changes, all users hit the new IP." | Resolvers/clients can hold old IPs until refresh. |
| "Just set TTL to 0—that's always best." | Spikes refresh load, DNS dependency, and collides with cache policies; still ignores connection reuse. |
| "Lowering TTL during an outage works immediately." | Resolvers holding an older long TTL will not re-query early. |
| "Ping succeeding proves standby is ready." | Must verify TLS, application behavior, and data dependencies. |
| "Creating a brand-new standby hostname ignores negative caching." | NXDOMAIN/NODATA responses also cache. |
| "Only IPv4 needs updating." | Stale IPv6/AAAA records keep dual-stack clients hitting the failed region. |
| "A CNAME shares one TTL across the whole chain." | Each RRset in the chain carries its own TTL. |
| "DNSSEC guarantees primary/standby are healthy." | DNSSEC authenticates DNS records, not application health. |
| "Serve-stale always speeds up failover." | Can keep serving dead old IPs when authoritative refresh fails. |
| "Fail back as soon as one health check passes." | Causes flapping and data consistency bugs. |
| "Weighted DNS splits requests strictly 50/50." | Resolver caching, client skew, and resolver policies alter real traffic splits. |
| "Changing NS is a quick way to swap IPs in an outage." | Delegation, glue, DS, and caches follow separate timers and mechanics. |
| "`dig` returning B confirms the service recovered." | Verify HTTPS/API and real users across diverse networks. |

## 18. Self-Check Exercises

### Exercise 1 — TTL and Caching

Resolver R cached `shop.example.test A=192.0.2.20` with a 300-second TTL. After 40 seconds, authoritative updates to `198.51.100.20`. Under ideal caching with no prefetch or serve-stale, 60 seconds after the initial cache fill, which IP can R return?

**Suggested answer:** R can still return `192.0.2.20` with roughly **240 seconds** remaining TTL. TTL counts down from when the entry was cached, not when authoritative updated.

### Exercise 2 — TTL and RTO

Operations sets TTL to 30 seconds and promises RTO is guaranteed to be 30 seconds. List at least four reasons this claim is wrong.

**Suggested answer:** health-check detection delay; policy/authoritative propagation lag; recursive/app caching and serve-stale; connection pools not re-resolving; standby unreadiness; TLS/firewall/database failures.

### Exercise 3 — Negative Caching

When an outage begins, ops creates `backup.example.test` for the first time and points a CNAME to it. One group of clients keeps seeing NXDOMAIN. Why?

**Suggested answer:** resolvers negatively cached NXDOMAIN from before the hostname existed. CNAME or A TTLs do not override negative cache; inspect SOA and resolver policies.

### Exercise 4 — Updating IPv4 While Forgetting IPv6

After failover, A points to B while AAAA still points to broken Region A. What happens to IPv6 users?

**Suggested answer:** they may still connect to the failed IPv6 address or suffer connection timeouts before falling back; enforce policies and tests for **both A and AAAA** without assuming clients prefer IPv4.

### Exercise 5 — Serve-Stale

Authoritative DNS becomes temporarily unreachable; a serve-stale resolver keeps serving the old A record. When is this helpful and when is it harmful?

**Suggested answer:** helpful when the old IP remains healthy and only authoritative DNS failed; harmful when the old target is down and authoritative was trying to steer clients elsewhere.

### Exercise 6 — Health Checks

A single health monitor reports TCP/443 errors for 10 seconds while users report the website works fine. Should you fail over immediately?

**Suggested answer:** insufficient evidence. Check independent vantages, app health, monitor network paths, and hysteresis; follow approved policy to avoid false failovers and flapping.

### Exercise 7 — DNSSEC

After switching DNS providers, validating resolvers return SERVFAIL while querying authoritative directly shows the right A record. What must be checked?

**Suggested answer:** parent DS, child DNSKEY, RRSIG, zone signing state, trust chain, and signature validity clocks—never blindly lower TTLs or disable validation.

### Exercise 8 — Measuring Recovery Time

Design a DNS failover drill for an API with a target RTO. Name at least five timestamps and four evidence groups to collect.

**Suggested answer:** `T_failure`, `T_detect`, `T_policy_switch`, `T_authoritative_new`, `T_resolver_new`, `T_client_success`; health logs, authoritative answers, recursive time series, app/TLS/transaction outcomes, capacity metrics, and DNS change audits.

## 19. Implementation and Operations Checklist

- Explicitly define **RTO/RPO**, priority user cohorts, and protected transactions.
- Map **client → cache → resolver → authoritative → LB/origin → dependencies**.
- Understand TTLs for **A, AAAA, CNAME/aliases, negative caching, and NS/delegation** where applicable.
- Know whether resolvers/runtimes use **min/max TTLs, prefetching, serve-stale, custom caches, or persistent sockets**.
- Verify standby **HTTPS/TLS, data sync, IAM, firewalls, internal DNS, capacity, and logging**.
- Configure health checkers with **multi-vantage probes, readiness depth, failure thresholds, cooldowns, and failback gates**.
- Include both **IPv4/IPv6** and public/private/VPN DNS views in test matrices.
- Enforce **DNSSEC validation**, least-privilege DNS edit rights, MFA, audits, and alerts.
- Test **authoritative, recursive, and client app layers**, recording UTC timestamps per cohort.
- Verify no **security-control bypass paths** open when traffic shifts to standby.
- Maintain **incident runbooks, owners, rollbacks, and post-incident reviews**.
- Never treat **low TTL** as a guaranteed recovery SLA; measure **transaction success rate and real recovery-time distributions**.

**Conclusion:** TTL is an important lever for how quickly DNS answers can change, yet **never an instant switch moving all users at once**. Reliable DNS failover happens only when **service health is verified, standby is genuinely ready, caches and connections are understood, DNS security controls stay intact, and recovery is measured from real users' perspectives**.

### References

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): DNS architecture, resolution, and caching.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): resource record structure and TTL.
- [RFC 2181 — Clarifications to the DNS Specification](https://www.rfc-editor.org/rfc/rfc2181): RRset and TTL rules.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): negative caching for NXDOMAIN/NODATA.
- [RFC 8767 — Serving Stale Data to Improve DNS Resiliency](https://www.rfc-editor.org/rfc/rfc8767): serve-stale and cached data behavior.
- [RFC 4033 — DNS Security Introduction and Requirements](https://www.rfc-editor.org/rfc/rfc4033): DNSSEC authentication model.
- [RFC 4035 — Protocol Modifications for the DNS Security Extensions](https://www.rfc-editor.org/rfc/rfc4035): DNSSEC validation and processing.
- [NIST SP 800-81-2 — Secure Domain Name System (DNS) Deployment Guide](https://csrc.nist.gov/pubs/sp/800/81/2/final): principles for deploying and securing DNS.
