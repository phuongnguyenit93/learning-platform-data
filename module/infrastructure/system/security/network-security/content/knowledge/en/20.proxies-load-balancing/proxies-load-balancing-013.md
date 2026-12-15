# Failover and Preventing Proxy Bypass

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Proxies, Reverse Proxies, and Load Balancing  
> **Focus:** Designing **failover** for reverse proxies, load balancers, CDN/WAFs, and origin routes so services recover smoothly **without creating bypass paths around security controls**. Connects concepts across network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, TLS, DNS, cloud infrastructure, and traffic monitoring.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **reverse proxy**, **forward proxy**, **load balancer**, **WAF**, **origin**, **upstream**, **health check**, **failover**, and **failback**.
2. Separate **high availability (HA)** from **security path integrity**: returning HTTP 200 does not guarantee traffic still traverses the WAF, authentication, or mandatory access controls.
3. Design verifiable active/standby, active/active, multi-AZ/multi-region, and DNS/GSLB failover paths.
4. Identify **origin bypass** vectors via direct IPs, secondary DNS records, IPv6, alternate ports, management endpoints, DR sites, cloud public IPs, ingress/NodePorts, and internal routes.
5. Combine **private origins, firewalls/ACLs, mTLS/Authenticated Origin Pull, application authentication, and trusted proxy header normalization**.
6. Apply multi-layer health checks, timeouts, retries, circuit breakers, capacity planning, and controlled failback without duplicating transactions.
7. Write positive/negative tests and response playbooks, capture control-plane and data-plane telemetry, and verify security invariants across every transition state.

## 1. Why Can Failover Become a Security Vulnerability?

**Failover** shifts traffic or serving responsibility from an unavailable component/path to an alternate one. In proxy/LB architectures, it minimizes downtime when a node, zone, region, link, or process fails.

However, if the fallback path **fails to enforce the same security controls**, failover turns into a **bypass path**:

- Primary path: Internet → CDN/WAF → reverse proxy → application.
- Hastily built backup path: Internet → public backup origin IP → application.
- Result: the site stays up, yet the primary proxy's WAF, rate limiting, bot mitigation, or authentication **is no longer in the path**.

**Core principle:** *Never trade mandatory access controls for availability without an explicit risk decision, authority, scope, and time bound.* Being "site up" is only half of success.

### Security Requirements to Preserve

Suppose the organization mandates:

1. Every public API request passes through a **Policy Enforcement Point (PEP)**.
2. Origins must never accept unauthenticated direct traffic from the Internet.
3. Sensitive requests undergo verified **identity and authorization** checks at the proper layers.
4. TLS trust boundaries remain intact, including edge → origin.
5. Rate limits, logging, and anti-DoS controls stay active or are backed by approved compensating measures.
6. All backup paths satisfy these exact core security properties.

These conditions are **security invariants**: properties that must hold true before, during, and after failover.

## 2. Reverse Proxies, Load Balancers, and Related Roles

| Component | Typical Role | What Never to Assume Automatically |
|---|---|---|
| **Forward proxy** | Acts for outbound clients; can apply egress filtering or identity | Not equivalent to a reverse proxy shielding origins |
| **Reverse proxy** | Accepts inbound service requests for upstreams; handles TLS termination, auth, header normalization | Does not inherently include a full WAF or DDoS protection |
| **L4 load balancer** | Distributes flows by address/port/transport and backend state | Does not natively inspect HTTP paths or authorization |
| **L7 load balancer** | Routes by HTTP host/path/headers per policy rules | Does not inherently verify client-supplied headers |
| **WAF** | Inspects and controls visible HTTP/application traffic | Cannot block requests bypassing it via another path |
| **CDN** | Caches and serves content near clients; often pairs with WAF/DoS | Does not automatically prevent direct access to an origin IP |
| **API gateway** | Routes, authenticates, enforces quotas and API policies when configured | Does not replace per-resource application authorization |
| **Origin/upstream** | Downstream service or backend returning content | Should never blindly trust every request coming from an internal IP |

**Failover** can happen at one or multiple tiers: client DNS shifting regions, CDN switching origins, LB dropping an unhealthy node, gateway picking an alternate upstream, or service mesh rerouting endpoints. Each tier carries different **failure detection mechanisms, blast radii, and convergence times**.

### Proxy Chain

A request can traverse several proxies:

```text
Client → CDN/WAF → Public L7 LB → API Gateway → Service mesh → Application
                                       ↓
                                 AuthN/AuthZ/Quota
```

If one layer is bypassed, remaining layers **might** mitigate impact, but there is no guarantee. Document **which layer enforces which policy**, not merely how many proxy boxes appear on a diagram.

## 3. Reference Architecture: Two Serving Paths, One Security Boundary

```mermaid
flowchart LR
    C["Internet clients"]
    DNS["Public DNS / Global LB"]
    E1["Edge-A: CDN / WAF / LB"]
    E2["Edge-B: CDN / WAF / LB"]
    OR1["Private origin pool AZ-A"]
    OR2["Private origin pool AZ-B"]
    S["App authentication / authorization"]
    F["Internal firewall + data zone"]
    MON["SIEM / traffic and policy monitoring"]
    X["Untrusted direct-to-origin request"]

    C --> DNS
    DNS -->|"Primary path"| E1
    DNS -->|"Approved failover path"| E2
    E1 -->|"Authenticated private origin channel"| OR1
    E1 -->|"Policy-controlled fallback"| OR2
    E2 -->|"Equivalent controls"| OR1
    E2 -->|"Equivalent controls"| OR2
    OR1 --> S
    OR2 --> S
    S --> F
    X -. "Deny at origin boundary" .-> OR1
    X -. "Deny at origin boundary" .-> OR2
    E1 -. "Health/security events" .-> MON
    E2 -. "Health/security events" .-> MON
    OR1 -. "Access and authorization logs" .-> MON
    OR2 -. "Access and authorization logs" .-> MON
```

**Diagram goal:** Rerouting around a failed edge or origin **must never turn an origin into an uncontrolled public endpoint**. Every backup path must preserve **WAF/PEP, origin peer identity checks, TLS, segmentation, and observability**.

### Essential Elements in Architecture Docs

- *Normal*, *degraded*, *failover*, *failback*, *maintenance*, and *disaster recovery* paths.
- Health eligibility rules, who approves cutovers, and which system updates DNS/routes.
- Exact edge → origin connections by **IP/FQDN/port/identity** rather than vague arrows.
- Where TLS terminates, where WAF executes, and where user/device auth occurs on every path.
- Where data authorization and auditing **remain enforced** when routes shift.
- Paths **explicitly forbidden** from existing: Internet → origin, Internet → admin, guest → data.

## 4. Failover Patterns and Security Trade-Offs

| Pattern | How It Works | Specific Risks |
|---|---|---|
| **Active–passive** | Standby takes traffic when active fails | Long-idle standby drifts in policies, certs, and rules |
| **Active–active** | Multiple nodes/regions serve concurrently | Version drift across rules, split rate-limit/session state |
| **Load balancing pool** | LB evicts unhealthy backends and shifts load | Shallow checks, non-idempotent retries, cascading overload |
| **VIP/anycast/route failover** | Shifts next hop or routing advertisements | New path bypasses PEP/sensors; asymmetric return routes |
| **DNS/GSLB failover** | Returns alternate IPs/CNAMEs based on policy and health | DNS caching, TTL lag, resolver quirks, stale-IP bypass |
| **CDN origin failover** | CDN switches to a secondary upstream origin | Backup origin lacks mTLS, allowlists, auth, or logs |
| **Multi-region DR** | Cuts traffic over to a DR site/region | DR security groups, secrets, WAF rules, and IAM diverge from prod |
| **Service mesh failover** | Proxies/sidecars switch endpoints or localities | Divergent mTLS policies, AuthZ rules, egress routes, or circuit breakers |

**No pattern is secure by name alone.** *Active–active* is not inherently safer than *active–passive*: if two regions both permit direct origin connections, you have two bypass surfaces instead of one.

### Stateful vs. Stateless Considerations

- **Stateless gateways** swap cleanly, yet tokens, caches, and rate limits often maintain external state.
- **Session affinity (sticky sessions)** reduces churn but breaks failover when sessions live in backend RAM.
- **Stateful firewalls** require tracking connection tables and return-path symmetry across HA cutovers.
- **Databases/quorums** follow separate failover mechanics affecting data consistency; a green proxy does not guarantee committed transactions.

## 5. Defining "Healthy" Across Different Layers

A backend returning TCP SYN-ACK **does not mean** it can safely serve business requests.

| Check Type | What It Verifies | What It Does Not Guarantee |
|---|---|---|
| **TCP connect (L4)** | Port/listener accepts connections | Valid TLS certs, HTTP routing, auth, DB dependencies |
| **TLS handshake** | Protocol/cipher compatibility and optional cert checks | Business API readiness or app authorization |
| **HTTP liveness** | HTTP process answers a lightweight probe | Working downstream dependencies or real user flows |
| **HTTP readiness** | Backend reports ready to accept traffic per app logic | Every transaction type or all data partitions work |
| **Synthetic application probe** | Representative workflow succeeds | Coverage of every tenant or region |
| **Security-policy probe** | Unauthorized flows are denied; origin accepts verified peers only | Complete elimination of unlisted bypass paths if probe scope is narrow |
| **End-to-end user check** | Full DNS → edge → origin → app serves synthetic flow | Satisfaction of all underlying security invariants |

### Separating Liveness and Readiness

- **Liveness:** should the process keep running or be restarted?
- **Readiness:** should the node receive live traffic?
- **Startup probe:** where supported, grants startup grace time before enforcing liveness checks.

If readiness probes execute heavy DB queries frequently, health checkers themselves **amplify load**. Conversely, returning hardcoded 200 while the DB is unreachable causes the LB to dump live requests onto broken backends.

### Safe Health Checks

- Expose dedicated endpoints such as `/health/ready` or bounded composite checks.
- **Never expose secrets**, sensitive topology details, or user lists on public health endpoints.
- Configure proper success/failure thresholds, hysteresis, and timeouts.
- Health endpoints must never act as **authentication bypasses** into business APIs.
- Validate matching **SNI/Host/TLS/certs** where upstreams enforce TLS.
- Run multi-layer synthetic checks, without treating a plain "GET /" as security proof.

## 6. Causes of False Failovers and Flapping

Not every fault warrants shifting all traffic.

| Failure Category | Examples | Recommended Response |
|---|---|---|
| Single node/pod fault | Process crash, node reboot | Evict failed node; retain healthy siblings |
| Upstream saturation | Exhausted queues, CPU, DB pools | Load shedding, concurrency caps, scaling—do not push overload onto peer nodes |
| Network partition | Edge–origin link loss, broken routes | Shift only along policy-compliant backup paths with clean failback |
| Auth dependency outage | IdP/RADIUS/PKI unreachable | Never auto-permit unauthenticated users just to drop error counts |
| Certificate expiration/mismatch | Upstream TLS failures | Fix certificates/trust bundles or route to compliant upstreams; never disable verification |
| Faulty WAF rule deploy | Surge in false positives | Roll back via approved change; do not disable WAF globally |
| DDoS or bot spike | Traffic surge | Edge scrubbing/rate limits; never expose origin directly |
| Data-plane desync | Misconfigured routes or NAT | Restore routes/policies and verify flows and return paths |
| Storage/DB outage | Live backend process returns 503 | Fail over to valid data replica honoring consistency/write rules |
| Control-plane outage | Cloud controller/API down while data plane runs | Freeze known-good configs; avoid panic edits that break live traffic |

### Hysteresis

To suppress rapid oscillation (flapping) during unstable health transitions:

- Mark a backend down only after **n** failures inside a defined window.
- Mark it recovered only after **m** consecutive healthy probes.
- Enforce a **minimum dwell time / cooldown** prior to failback.
- Distinguish wide outages from local packet loss between one prober and a backend.
- Avoid probe cadences aggressive enough to cause self-inflicted DoS.

Thresholds `n`, `m`, timeouts, and intervals **have no universal constants**; tune them from measured latencies and system SLOs.

## 7. Failover State Machine and Policy-Preservation Principles

```mermaid
stateDiagram-v2
    [*] --> PrimaryHealthy
    PrimaryHealthy --> Suspect: Health failures exceed warning threshold
    Suspect --> PrimaryHealthy: Health recovers
    Suspect --> FailingOver: Approved threshold + alternate healthy
    FailingOver --> SecondaryHealthy: Security invariants verified
    FailingOver --> Restricted: Alternate violates mandatory controls
    SecondaryHealthy --> FailbackPending: Primary healthy for hold-down period
    FailbackPending --> PrimaryHealthy: Controlled failback + validation
    FailbackPending --> SecondaryHealthy: Health/policy check fails
    Restricted --> PrimaryHealthy: Safe path restored
    Restricted --> SecondaryHealthy: Approved path becomes secure
```

In this diagram:

- **PrimaryHealthy:** primary route is healthy and policy-compliant.
- **Suspect:** initial degradation signals detected; no wide failover triggered yet.
- **FailingOver:** pre-checking backup route, capacity, and mandatory policy parity.
- **SecondaryHealthy:** backup path serves traffic **with intact PEP, identity, firewalls, TLS, and logging**.
- **Restricted:** backup violates mandatory controls; system limits or rejects protected traffic rather than failing open blindly.
- **FailbackPending:** primary is healthy again, awaiting soak/hysteresis stability checks.

This is a **conceptual teaching model**, not any vendor's proprietary state machine. Production systems should track both **data-plane health** and **security-control health**, never node uptime alone.

### Security Invariants to Verify Automatically During Cutover

```text
Invariant A: public request -> approved WAF/API PEP
Invariant B: origin accepts only authenticated, approved paths
Invariant C: client identity comes from trusted verification, not caller header
Invariant D: TLS validation remains enabled at each required hop
Invariant E: authorization continues per operation/resource
Invariant F: firewall/segmentation and audit remain in effect
Invariant G: the failover target has enough healthy capacity
```

Never log `failover_success=true` solely on an HTTP 200 without verifying invariants A–F within scope.

## 8. Fail-Open vs. Fail-Closed: Policy-Driven Choices

**Fail-open** lets traffic bypass a failing control; **fail-closed** blocks or restricts traffic per policy. Both differ from routing onto a **secured backup path**.

| Scenario | Typical Default Approach | Notes |
|---|---|---|
| Gateway cannot verify client mTLS | **Do not grant access to unauthenticated client** | Avoid falling back to a default principal or untrusted headers |
| Primary WAF fails, policy-identical standby WAF ready | **Fail over to standby WAF** | Not fail-open |
| WAF has no secure alternate path | Deny/degrade protected flows; escalate per risk acceptance | Never open direct origin unconditionally |
| Rate-limit datastore unreachable | Apply per-resource risk-based fallback | Conservative local caps preferred over "unlimited" |
| Backend readiness fails | Evict backend while healthy peers remain | If pool empties, return 503 rather than routing to an unvetted origin |
| IdP unreachable | Sustain or reject per verified session policy | Never accept arbitrary unverified tokens |
| Safety-critical medical/OT systems | Pre-engineered operational safety procedures | Never apply blanket slogans without formal safety analysis |

**There is no naive universal rule that "every system must always fail-closed."** Availability, human safety, and mission needs create specific constraints. Whenever relaxing a mandatory control, require **formal approval, compensating controls, narrow scope, monitoring, and expiration**—never silent automatic allow-all.

## 9. What Is Proxy Bypass? Commonly Forgotten Vectors

**Proxy bypass** occurs whenever traffic reaches a protected resource **without traversing or being governed by the architecturally required proxy/PEP**. It rarely needs an exotic exploit—often just misconfigured routing, DNS, listeners, or firewalls.

### Audit Taxonomy

| Bypass Vector | Common Mistake | What to Block/Audit |
|---|---|---|
| **Direct origin public IP** | Origin holds public IP listening to `0.0.0.0` | Private origin, firewall egress-source allowlist + origin peer authentication |
| **Old/hidden origin FQDN** | Secondary DNS record or legacy name resolves to origin | Inventory domains, routes, and origin host policies |
| **Alternate ports** | Ports 80, 8080, 8443, debug/admin ports exposed externally | Security groups/ACLs/host firewalls covering all ports |
| **IPv6** | Blocked IPv4 only; origin AAAA or v6 listener stays public | Equivalent IPv6 policies |
| **Backup/DR origin** | DR site lacks WAF/mTLS/segmentation | Security baselines and negative tests in DR |
| **Internal lateral path** | Workloads/partners/guests reach backend around API gateway | Segmentation, service identity, backend AuthZ |
| **Cloud public endpoints** | VM/managed service public endpoint left enabled | Disable public access; enforce private endpoints where feasible |
| **Kubernetes NodePort/LoadBalancer** | Service exposed parallel to Ingress/WAF | NetworkPolicies, firewalls, Service admission, cloud LB inventories |
| **Host/header ambiguity** | Gateways route differently on client-supplied Host/Forwarded fields | Canonical host, normalized headers, strict routing |
| **Proxy failure fallback** | Client or LB falls back directly to app servers | Provision secured alternate PEPs; never bypass auth/WAF |
| **Management/debug ingress** | SSH/admin endpoints share public LBs | Isolated management zones, identity-aware access, MFA/PAM |
| **CDN/DNS failover** | DNS flips straight to public origin IP instead of backup edge | Approved DR edges and origin firewalls |

A single IP can host many virtual hosts: **omitting an origin name from public DNS does not make the origin unreachable via raw IP/SNI/Host**. Enforce protection at **network, transport, and application boundaries**, never "domain secrecy."

## 10. Origin Isolation: The Most Fundamental Defense

### 10.1 Private Networking Where Feasible

Host origins inside subnets/VPCs/VNets with zero public ingress; allow inbound traffic solely from **approved edges/LBs/gateways or private links**. Omit public IPs from app VMs/pods unless strictly justified.

### 10.2 Firewalls, Security Groups, and ACLs

Define the **origin ingress allowlist** explicitly by:

- Peer/edge/subnet/ENI identity or provider-native mechanisms;
- exact allowed ports and protocols;
- environment, region, and IPv4/IPv6;
- segregated management planes;
- both **DR and failback** paths.

**IP allowlists alone are often insufficient**, especially when a CDN uses egress IPs shared across many customers. Pair with **mTLS / Authenticated Origin Pull** or equivalent origin authentication proving the request came from **your organization's edge**, not another tenant on the same CDN.

### 10.3 Edge–Origin TLS and Authentication

- The edge verifies the origin's certificate/hostname; never toggle `verify=false` during failover.
- The origin validates the **edge client certificate** using mTLS with scoped profiles.
- Standby edge keys/certificates follow the exact same issuance, storage, and rotation lifecycle as primary edges.
- Origin acceptance rights stay **narrowly scoped to specific services and trust domains**.
- If using gateway tokens or signed headers, enforce anti-replay/tamper protections and protect keys; a **static secret header** provides limited utility and is weaker than mutual transport authentication due to leakage/forwarding risks.

### 10.4 Applications Must Keep Their Own Authorization

Backends still enforce authorization on sensitive operations. Even inside private subnets with mTLS, never treat every request arriving from an "internal IP" as an administrator.

**Defense in depth:** Firewall-blocking direct origins, validating TLS/mTLS per hop, and enforcing API/user authorization shrink the blast radius if any single layer drifts.

## 11. CDN/WAF Failover: Preventing "Origin Pull" Bypass

Common topology:

```text
Browser → CDN/WAF edge → origin LB → application
```

Critical safeguards:

1. **Public DNS** points strictly to approved CDN/edge endpoints; regional shifts point to **alternate edges enforcing equivalent policies**.
2. The **origin** rejects arbitrary Internet connections even when carrying production `Host` headers.
3. **Origin pull authentication:** edge → origin enforces mTLS or provider-supported authentication.
4. **WAF rules and bot controls** stay synchronized across primary and secondary edges.
5. **Caching policies** avoid storing private or cross-user authenticated content.
6. **Rate limits** do not silently reset or disappear when traffic moves across regions.
7. **Origin shielding** and queues protect backends from overload during edge shifts.
8. **Visibility:** logs capture edge ID, WAF decisions, and origin authentication status.

### Policy Drift Assessment Example

| Control | Primary Edge | Secondary Edge | Risk |
|---|---|---|---|
| WAF rule set | v42 | v39 | Requests blocked on primary slip through secondary |
| Bot control | Enforced | Monitor-only | Attack traffic spikes post-failover |
| Client auth | Required | Optional | Unauthenticated requests reach backend |
| Origin mTLS | Enabled | Disabled | Secondary origin accepts unverified peers |
| Rate limit | Shared state | Local-only | Effective quota multiplies across edges |
| Access logs | Centralized | Disabled | Blind spot during DR events |
| IPv6 exposure | Deny direct | Not configured | Public IPv6 origin directly reachable |

If even one row diverges, **failover fails security invariants** regardless of HTTP 200 uptime.

## 12. Multi-Hop TLS Termination and Re-Encryption

A single request traverses multiple independent TLS legs:

```mermaid
flowchart LR
    C["Client"]
    E["Edge WAF TLS termination"]
    L["Internal LB"]
    A["Application"]
    I["Identity provider / IAM"]
    C <-->|"TLS client→edge"| E
    E <-->|"TLS/mTLS edge→LB"| L
    L <-->|"TLS/mTLS LB→app"| A
    E -. "Token verification / identity policy" .-> I
    A -. "Per-resource authorization" .-> I
```

**TLS 1.3 on client→edge proves nothing about downstream hops.** Common failover failures:

- Secondary edge connects to origin with TLS verification disabled "to dodge cert errors."
- Secondary origin certificate SAN omits the hostname used by the LB.
- mTLS client cert provisioned only for primary edge; secondary edge lacks valid credentials.
- Alternate TLS termination point blinds WAF/IDS sensors to HTTP payloads.
- Plaintext HTTP crosses a subnet previously assumed to isolate trusted workloads only.

**Testing rule:** Validate certificate chains, hostnames/SANs, trust stores, minimum TLS versions/ciphers, and client identities **per hop and per failover path**. A TCP connection alone never proves TLS server authentication succeeded.

## 13. Trusted Proxy Headers and Real Client IP

Reverse proxies attach `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, or RFC 7239 `Forwarded` to relay client metadata.

**The trap:** Internet clients can inject those exact headers. If backends **blindly trust headers** to decide "caller is admin," "connection used HTTPS," or "IP is allowlisted," attackers spoof identities and bypass controls.

### Header Trust Rules

1. **Trust only verified proxies** proven via network boundaries and peer identity.
2. At the Internet boundary, **strip/overwrite** headers clients have no right to assert.
3. Across proxy chains, explicitly configure the chain parser, **trusted hops**, and ordering; never blindly grab "the first IP."
4. Separate **analytics/rate-limit client IP** from **authenticated principal**; IPs are not credentials.
5. When gateways forward identity claims, authenticate at the gateway and deliver over a verified channel.
6. Normalize `Host`, scheme, and forwarded headers to stop route confusion, broken redirects, open redirects, and policy bypass.

### Unsafe Example

```text
Client supplies: X-Forwarded-For: 10.0.0.1
Backend rule: if first XFF IP is 10.0.0.1, permit /admin
Result: Authorization trivially bypassed via untrusted header.
```

### Safer Design

- Edge proxies strip client-forged values or parse strictly against trusted hop lists.
- Backends accept network/identity paths exclusively from authenticated gateways.
- `/admin` independently enforces **user/service authentication + authorization**.
- Failover edges share identical header normalization; never configure an Internet-wide trust-proxy list.

## 14. Host Routing, Virtual Hosts, and Secondary Listeners

L7 proxies match routes by `Host`, path, method, and headers. Ordering mismatches or inconsistent normalization can misroute requests to unintended backends or bypass rules.

### Cases to Inspect

- Non-allowlisted `Host` falling through to a default backend.
- TLS SNI and HTTP `Host` unconstrained relative to routing policy.
- Protected `/api`, yet `/internal/api` or a secondary domain hits the same handler under weaker rules.
- Admin/debug listeners on alternate ports, IPv6, or secondary LBs outside the primary PEP.
- Proxy layers normalizing paths/encodings differently, causing **request smuggling / routing discrepancies**.
- HTTP/2 or HTTP/3 downgraded to HTTP/1.1 at origin with inconsistent framing parsing.

**Never "allow all Hosts so failover won't error."** Enforce a **canonical host allowlist, default deny/404**, explicit routes, and matching parsers/validators on primary and secondary paths.

### Two-Sided Protection

- Proxies enforce strict host and route allowlists.
- Origins configure default vhosts that **never serve sensitive apps** to unmatched Hosts.
- Applications enforce per-resource authorization independent of rewritten URLs.
- Maintain negative tests covering default vhosts, alternate listeners, and all supported HTTP versions.

## 15. Health Endpoints Are Not Privileged Backdoors

`/health/ready` or `/live` paths exist for **health checkers**—never let them serve as shortcuts to other endpoints.

### Frequent Pitfalls

- Allowlisting `/health/*` while placing admin tools under the same prefix.
- Returning connection strings, secrets, or internal topology inside health responses.
- Probing from a privileged management network so backends look **healthy only to probes** while failing real users.
- Returning HTTP 200 even when JWT verification or DB access is broken.
- Public health endpoints triggering state mutations or heavy computational loads.

### Separating Two Purposes

**Routing health:** lightweight check proving backends handle traffic, avoiding needless restarts/failovers.

**Security readiness:** verifies mandatory control dependencies—CA/identity verifiers, routing policies, upstream verification, rule state—entering a documented restricted mode if unavailable.

Health checks **do not need access to sensitive data**; use config attestation, canary tokens, and bounded synthetic probes without leaking state.

## 16. Timeouts, Retries, Circuit Breakers, and Load Shedding

Failover often triggers **retries**, yet uncoordinated retries worsen incidents.

### Timeouts and Retry Budgets

- **Connect timeout:** cap wait time for upstream TCP/TLS setup.
- **Response/read timeout:** cap wait time for upstream response per endpoint purpose.
- **Overall deadline:** total request budget allocated across hops.
- **Retry budget:** maximum attempts paired with jittered backoff.
- **Concurrency limits:** cap concurrent connections/requests hitting backends.
- **Circuit breakers:** halt traffic to consistently failing upstreams with controlled half-open recovery probes.
- **Load shedding:** reject or defer low-priority work under saturation to prevent resource exhaustion.

### Transaction Retry Risks

If `POST /payments` **commits** on the backend right before the connection drops, retrying against a backup backend causes a **duplicate payment** absent idempotency protections.

**Never blindly retry all POST/PUT/PATCH/DELETE methods.** HTTP method semantics vary; production APIs need **idempotency keys, transaction IDs, deduplication, and per-endpoint retry policies** aligned with commit behavior. Even `GET` can be expensive or improperly non-idempotent in poorly built apps.

### Retry Amplification

Client (3x) × gateway (2x) × service client (2x) multiplies downstream load rapidly. **Suppress upper-tier retries when lower tiers already retry**, enforce end-to-end deadline budgets, and track attempt amplification.

## 17. Capacity Planning for Node, AZ, or Region Loss

Two nodes each sized for 60% of peak traffic **cannot survive full peak** if one dies. Size for N+1 (or target redundancy) covering real overhead: TLS handshakes, WAF inspection, queues, and backend dependencies.

### Numerical Example

Assume peak load is **10,000 requests/min**, requiring survival when either of two edges fails. Each edge sustains **6,000 requests/min**:

- Normal split: 5,000/edge (1,000 headroom each).
- Single-edge loss: 10,000 requests/min shift onto the survivor.
- Surviving capacity is 6,000, leaving a **4,000 requests/min deficit**.

Surviving single-edge loss at peak requires **surviving capacity ≥ peak load** (plus safety headroom) or pre-planned autoscaling and load shedding.

### Little's Law and Concurrency

\[
L = \lambda W
\]

In steady state, average concurrent requests/connections `L` equals arrival rate `λ` multiplied by time spent in system `W`. During failover, rising latency `W` spikes concurrency `L`, exhausting pools and tripping circuit breakers unless backpressure bounds load.

**Do not size solely by edge CPU.** WAF evaluation, TLS crypto, rate-limit datastores, DB pools, service quotas, dependencies, and network links all bottleneck under failover.

## 18. Session Persistence and Authentication Across Failover

### Sticky Sessions

Load balancers use cookies or source-IP affinity to pin clients to backends. If session state lives in backend memory, failover forces re-logins or drops user state.

**Long-term solutions:**

- Move session state into managed stores or adopt appropriate stateless/token designs.
- Ensure cross-region session/credential revocation works cleanly.
- Set `Secure`, `HttpOnly`, `SameSite`, and narrow `Domain`/`Path` on cookies.
- Synchronize and rotate session signing/verification keys securely.
- Enforce idle timeouts, session lifetimes, and replay defenses during cutovers.

### Never Substitute Sticky Sessions for Authentication

An LB-issued affinity cookie **never proves user authentication**. Backends must validate sessions/tokens and permissions independently; during regional failover, **never bypass auth because a session store is unreachable**.

### Multi-Region Consistency

Regions may cache sessions, token revocation lists, and disabled account states. Replication lag lets backup regions temporarily honor revoked tokens. Specify required consistency guarantees, maximum replication lag, and risk-aligned failover behavior.

## 19. Rate Limiting, Quotas, and WAF State Across Nodes

**Rate limits** frequently lose effectiveness post-failover.

### Example of Doubled Quotas

A limit of `100 requests/min/principal` tracked **locally** on two independent edges allows clients splitting traffic across both edges to reach nearly **200 requests/min** despite each node working accurately on its own.

### Design Practices

- Use a **shared/distributed rate-limit store** when global accuracy and reliability require it.
- Alternatively, partition quotas cleanly per region/edge summing to an approved aggregate ceiling.
- If the central limit store fails, enforce **conservative local fallback caps** or risk-scoped degradation.
- Key limits on **verified principals**, tokens/tenants, or client IPs validated through trusted proxy chains.
- Synchronize WAF rules, bot scores, API quotas, and origin caps.
- Harden the rate-limit backend against bottlenecks, poisoning, and policy drift.
- Test **before, during, and after failover**, not solely in steady state.

**Never fail open to unlimited access** just because Redis/rate-limit storage stalls, absent an explicit risk decision with compensating controls.

## 20. DNS Failover and GSLB: Not Instantaneous Cutover

Global Server Load Balancing (GSLB) or DNS failover switches A/AAAA/CNAME/alias answers toward healthy regions. Caveats:

- Resolvers and clients **cache records** per TTLs or proprietary overrides.
- Existing persistent TCP/TLS connections stay pinned to old IPs.
- Clients hold DNS state longer or resolve through alternate paths.
- IPv4 and IPv6 failovers may converge unevenly.
- DNS provider health probes reflect their own vantage points and intervals.
- Updating DNS does not verify the downstream **origin data plane** actually works.
- Residual traffic keeps hitting old endpoints long after marked unhealthy.

### Safe Design

1. Publish **only vetted failover targets enforcing equivalent WAF/PEP policies**.
2. Keep security policies enforced on the **old path** throughout convergence; never open direct origin.
3. Measure IPv4/IPv6 convergence across diverse resolvers.
4. Ensure valid TLS certificates, SNI, and hostnames across every candidate endpoint.
5. Avoid treating ultra-low TTLs as a silver bullet; factor in resolver clamps, DNS load, and jitter.
6. Test failback and connection churn.
7. Monitor externally from multiple vantage points **plus** origin logs.

**Never use hidden DNS as access control.** Obscure or deleted records never stop direct IP connections if the origin firewall stays open.

## 21. Cloud and Multi-Region: Layers Are Not Interchangeable

Cloud stacks combine public CDNs, regional L7 LBs, private subnets, managed services, VPC/VNet peering, and hub/transit routing.

### Checklist Across Both Primary and DR

| Component | Key Audit Questions |
|---|---|
| CDN/Global LB | Does the DR region enforce identical WAF and security policies as primary? |
| Regional LB/Ingress | Are secondary listeners, default rules, or alternate hostnames exposed? |
| Security groups/NACLs | Does origin inbound permit only approved peer IPs/identities across IPv4 and IPv6? |
| VPC/VNet route tables | Do any routes bypass inspection firewalls or security subnets? |
| Managed origin services | Are public endpoints unexpectedly enabled? |
| PrivateLink/private endpoints | Can origins accept private-only ingress from edges/gateways? |
| IAM/service accounts | Do DR identities adhere to least privilege and auditing? |
| Secret/PKI managers | Does DR maintain valid, correctly issued, rotated certs and keys? |
| Logging/SIEM | Do DR logs stream cleanly with required retention and alerts? |
| DDoS protection | Does the DR path retain equivalent scrubbing and rate limiting? |

### DR Is More Than Copying Data

Replicating VMs or databases does not automatically replicate **network access policies, edge WAFs, IAM, route filtering, private DNS, certificate issuance, and logging**. Apply IaC and policy validation uniformly to **both primary and DR**.

## 22. Kubernetes: Ingress, Gateway API, Services, and NetworkPolicy

Kubernetes apps can be exposed via:

- Ingress controllers or Gateway API implementations;
- `LoadBalancer` Services;
- `NodePort` Services;
- internal ingresses / private gateways;
- scoped port-forward/admin/debug access.

**Configuring an Ingress/WAF does not prevent another Service from exposing the same pods.**

### Combined Controls

1. **Service exposure:** Restrict `LoadBalancer`/`NodePort` to approved needs; enforce admission controls rejecting unvetted exposures.
2. **NetworkPolicy:** Default-deny pod ingress; permit traffic solely from approved ingress/gateways or authorized workloads, noting **CNI plugin capabilities and real semantics**.
3. **Ingress/Gateway policies:** Accurate host/path/method routes, TLS, auth, and WAF integration.
4. **Service mesh mTLS:** Authenticate gateway-to-workload identities and block out-of-mesh paths.
5. **Readiness/liveness:** Distinguish stopping live traffic vs. restarting pods.
6. **Namespace/tenant isolation:** Prevent dev/guest namespaces from calling prod sensitive services directly.
7. **Cloud security groups:** Block public direct access at VPC and node/LB tiers, not solely inside K8s.
8. **Admission/IaC reviews:** Gate edits to Services, Ingress/Gateways, annotations, and `hostNetwork`.

### Illustrative Target Policy Manifest

```yaml
policyId: K8S-ORIGIN-ISOLATION-013
scope: "namespace:production, app:payments-api"
allowedEntryPaths:
  - "approved-private-ingress-controller"
  - "approved-mesh-gateway"
denyDirectExposure:
  serviceTypeLoadBalancer: true
  serviceTypeNodePort: true
  publicHostNetwork: true
networkControls:
  defaultDenyIngress: true
  allowFromApprovedGatewayIdentity: true
  enforceAtCloudSecurityBoundary: true
applicationControls:
  verifyAuthentication: true
  authorizeEachOperation: true
  rejectUntrustedForwardedIdentityHeaders: true
failover:
  targetsRequireEquivalentPolicies: true
  requireNegativeBypassTests: true
```

**This YAML expresses policy intent, not an executable `NetworkPolicy`/Gatekeeper/Kyverno/Gateway API resource.** Native Kubernetes `NetworkPolicy` alone cannot restrict all Service types, `hostNetwork`, L7 auth, or cloud public LBs; enforce across multiple tools and layers.

## 23. Firewalls, Segmentation, VPNs, and Route Failover

Failover alters **next hops, route priorities, tunnels, egress NAT, and return paths**, directly impacting sensors and stateful firewalls.

### Scenarios to Verify

- Region A→B failover routes traffic around network firewall A.
- Backup site-to-site VPN advertises broader prefixes, exposing management zones.
- ECMP/asymmetric routing sends requests and replies through separate firewalls, breaking stateful tracking.
- NAT changes source IPs, breaking upstream allowlists and attributing wrong actors in logs.
- Secondary gateways push `0.0.0.0/0` differently, letting egress traffic escape directly.
- IDS/IPS sits inline before the primary edge, while DR reaches backends without passing the sensor.

### Core Principle

**Routing determines reachability; firewalls enforce traffic policy; applications enforce business authorization.** Failover audits all three. An unintended route reaching a database **does not itself prove** DB credentials were compromised, yet it expands risk wherever other controls weaken.

### Egress Proxies Can Also Be Bypassed

Though this lesson centers on inbound reverse proxies, the mirror rule applies to forward proxies: if an egress proxy fails and firewall rules allow direct `0.0.0.0/0`, apps escape to the Internet bypassing DLP/DNS controls. Enforce **egress deny-direct** outside authorized gateways and deploy **standby egress proxies** rather than failing open.

## 24. Security Policy Parity: Synchronize Controls Without Copying Bugs

**Policy parity** means equivalent paths enforce equivalent security objectives. Blindly copying raw files, however, replicates hidden defects too.

### Components to Version Control

- Minimum TLS versions, cert/mTLS trust stores, hostname verification;
- WAF rule sets, exclusions, bot policies, IP reputation, rate limits;
- API gateway auth, JWT issuers/audiences, token lifetimes;
- Authorization mappings, tenant rules, and admin protections;
- Host/path routing and default virtual hosts;
- CDN cache keys, bypass rules, private response protections;
- Origin allowlists/identities and IPv4/IPv6 firewalls;
- Request limits, timeouts, retries, and circuit-breaker settings;
- Logging, alert routing, and backup/DR configs;
- Region/cluster-scoped secrets and PKI issuance/rotation.

### Policy-as-Code Practices

1. Co-locate **invariants and tests** alongside config definitions.
2. Require code review, approval, and versioning for every edit.
3. Deploy both primary and DR via controlled pipelines.
4. Compare **effective enforced configs**, not merely source files.
5. Canary and test both **blocked** and **allowed** paths.
6. Resolve config drift affecting security invariants swiftly.
7. Maintain rollbacks **to verified secure configs**, never to deprecated insecure versions.

Equivalent security intent across two cloud/CDN vendors rarely uses identical syntax. Prove equivalence via live tests and telemetry, not just matching field names.

## 25. Designing Logging to Detect Bypass

When traffic bypasses proxies, **proxy logs contain zero trace of those requests**—a dangerous blind spot. Collect logs at **both the edge and origin/network boundaries**.

### Correlation Diagram

```mermaid
flowchart TD
    E["Edge/WAF access logs"]
    L["LB/backend routing logs"]
    O["Origin access logs"]
    F["Firewall/VPC flow logs"]
    D["DNS/GSLB changes"]
    A["Application auth/IAM logs"]
    C["Correlation by time, endpoint, trace ID, identity"]
    S["SIEM detections + SOC case"]
    E --> C
    L --> C
    O --> C
    F --> C
    D --> C
    A --> C
    C --> S
```

### Recommended Log Fields

| Field | Purpose |
|---|---|
| `event_time` + timezone | Exact timeline across failovers/route shifts |
| `edge_id` / `waf_policy_version` | Confirms which edge and policy processed the request |
| `origin_id` / `upstream_addr` | Identifies exact backend selected |
| Verified `client_identity` | Separates authentic principals from forged headers |
| `src_ip` at each boundary | Flags direct-to-origin connections |
| `tls_peer_identity` / `origin_mtls_result` | Confirms hop authentication succeeded |
| `request_id` / `trace_id` | Links edge ↔ gateway ↔ app across layers |
| `route_host` / `route_id` | Detects default vhost or alternate host hits |
| `policy_action` | Allow/deny outcomes across WAF, auth, and firewalls |
| `response_code` / `latency_ms` | Service availability and performance |
| `failover_state` / `change_id` | Correlates traffic with cutover events |

**Never set `passed_waf=true` from a client-modifiable header.** Policy proof must originate from enforcing systems over trusted logging channels.

### High-Value Detections

- Origin receives connections from **non-allowlisted sources** or lacking client authentication.
- Origin logs traffic missing any corresponding edge trace **where topology mandates edge traversal**.
- Responses emitted from default vhosts or unapproved ports.
- Sudden WAF version or route policy divergence on secondary nodes.
- Abnormal admin/data traffic surges right after DR failover.
- Sudden drop in rate-limit blocks following regional cutover.
- Security log drop-offs coinciding with traffic growth.
- Direct IPv6 hits while IPv4 origin remains blocked.
- Origin connections from a CDN's shared egress pool **lacking edge-specific authentication**.

**Guard against false positives:** CDN cache HITs skip origins; proxies may swap request IDs; sampling and async log flushing create timing offsets. Correlate across **multiple signals** with documented coverage instead of assuming intrusion from a single missing trace.

## 26. Metrics Measuring Both Availability **and** Security

| Metric | Usage | What Never to Conflate |
|---|---|---|
| **Failover time** | Elapsed time from fault detection to stable service on alternate path | Does not guarantee policy compliance |
| **Target RTO** | Planned service restoration window | Not a security SLA |
| **Error rate / p95–p99 latency** | Client and backend experience | HTTP 200 does not prove valid authorization |
| **Healthy backend count** | Remaining serving capacity | Shallow health checks can mislead |
| **Connection resets / retries** | Flags disruptions and retry amplification | Not automatically an attack |
| **WAF inspected request ratio** | Share of in-scope requests traversing the WAF | Verify denominator and origin/edge visibility |
| **Direct-origin denied attempts** | Confirms isolation layer actively blocks probes | Does not prove zero unmonitored paths exist |
| **mTLS origin verification rate** | Tracks edge→origin identity enforcement | Successful TLS handshakes are not user auth |
| **AuthN/AuthZ deny rates** | Confirms access policies remain active post-failover | Spikes can also stem from broken session migration |
| **Rate-limit utilization** | Tracks quota behavior across nodes/regions | Avoid mixing unverified IPs with verified principals |
| **Log coverage / ingestion lag** | Confirms sensor visibility during incidents | Absence of alerts ≠ absence of bypass |
| **Config drift count** | Catches policy parity divergence | Not every config diff implies a vulnerability |

Pair **business transaction metrics** with security telemetry—for instance, "valid checkout succeeds via secondary while unauthenticated admin calls remain denied."

## 27. NGINX Example: Primary and Backup Upstreams

This example shows **passive failover** on an NGINX reverse proxy using standard HTTP upstream directives; verify exact version/build support before production use.

```nginx
upstream app_pool {
    # Primary backend inside a private subnet.
    server 10.20.10.11:8443 max_fails=3 fail_timeout=10s;

    # Backup backend, which must enforce equivalent origin policies.
    server 10.20.20.12:8443 backup;

    keepalive 16;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Unmatched routes must be rejected per dedicated policy.
    location / {
        proxy_pass https://app_pool;

        # Never set proxy_ssl_verify off to silence failover errors.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/origin-ca.pem;
        proxy_ssl_verify_depth 3;
        proxy_ssl_server_name on;
        proxy_ssl_name app.internal.example.test;

        # Example for backends serving the same canonical Host.
        proxy_set_header Host app.internal.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;

        # At direct edge: replace client-supplied XFF with observed peer IP.
        # If behind a CDN, configure an explicit trusted real-IP chain instead.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;

        # Do not retry on all app responses;
        # specifically avoid blindly adding non_idempotent.
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
    }
}
```

### Interpretation and Limitations

- `backup` designates a failover backend inside the upstream block; it **does not verify** application-level readiness.
- `max_fails` / `fail_timeout` drive **passive health checks** scoped strictly to module-observed errors per NGINX semantics, not deep multi-dimensional readiness monitoring.
- `proxy_next_upstream` follows strict rules on when requests retry, bytes sent upstream, and HTTP methods. **This config never guarantees exactly-once execution**; critical transactions require application-layer idempotency.
- Both backends must present valid certificates matching `app.internal.example.test` (or your chosen upstream identity) for `proxy_ssl_verify on` to succeed.
- **Network firewall/mTLS policies** protecting NGINX ↔ origin **cannot be proven from this file alone**. `proxy_ssl_verify on` lets NGINX verify the origin, while **origin verification of NGINX** requires client certs or equivalent controls.
- If NGINX sits behind a CDN, `$remote_addr` is the **CDN IP**, not the browser IP; define a provider-specific trusted real-IP policy rather than trusting Internet headers.
- This snippet **omits** WAF engines, JWT validation, client auth, default-host denial, DDoS controls, and HA for the NGINX node itself.

**Never deploy verbatim to production without testing** your NGINX build, certs/keys/trust stores, source ACLs, performance, retries, and DR equivalence.

## 28. Target Policy Specification for Dual Paths

A **vendor-neutral** contract usable in design reviews:

```yaml
policyId: SECURE-PROXY-FAILOVER-013
service: "api.example.test"
entryPoints:
  primary: "edge-az-a"
  secondary: "edge-az-b"
securityInvariants:
  requiresApprovedWaf: true
  requiresAuthnAuthz: true
  originDirectPublicAccess: false
  originPeerAuthentication: "mTLS-or-equivalent"
  verifyUpstreamCertificate: true
  rejectUntrustedForwardedIdentity: true
  blockUnapprovedHosts: true
  applyToIpv4AndIpv6: true
  rateLimitBehaviorDocumented: true
  loggingRequired: true
health:
  l4: "connectivity-check"
  l7: "bounded-readiness-check"
  security: "control-presence-and-origin-auth-test"
failover:
  eligibility:
    - "healthy-service"
    - "same-mandatory-security-invariants"
    - "capacity-available"
  policyOnSecurityControlUnavailable: "restricted-or-deny"
  automaticDirectOriginFallback: false
  requireHumanApprovalForException: true
  failbackHoldDown: "reviewed-time-window"
governance:
  owner: "network-and-platform-security"
  changeReviewRequired: true
  recordPolicyVersion: true
  preserveRollback: true
```

**This is a design contract**, not an executable runtime policy for NGINX, Envoy, Kubernetes, or a CDN. Real deployments translate each invariant into concrete product tests and configurations.

## 29. Implementation Workflow: From Inventory to Failover Drills

### Step 1 — Inventory

Document all public/private entry points, hostnames, A/AAAA/CNAME records, CDN distributions, LB listeners, origin IPs, ports, firewalls/security groups, Kubernetes Services/Ingresses, VPN/peering, DR sites, certificates, and control planes.

**Explicitly include IPv6, alternate ports, default vhosts, and internal paths**—commonly overlooked when testing only public URLs.

### Step 2 — Define Security Invariants

- Legitimate public traffic traverses WAF/PEP;
- direct origin access is rejected at appropriate boundaries;
- TLS/mTLS/hop validation stays enabled;
- authorization remains intact;
- request IDs, identities, rate limits, and logging operate safely;
- admin/management traffic stays confined to approved channels;
- DR policies preserve equivalent protections.

### Step 3 — Validate Configurations and Capacity

- Diff effective primary vs. secondary policies, routes, and ACLs.
- Test certificates, SNI, origin peer auth, JWTs, and API authorization.
- Run controlled capacity tests simulating node/AZ/region loss without overloading production.
- Verify session state, cookies, rate limits, data consistency, and backend dependencies.

### Step 4 — Canary and Game Days

- Shift a slice of live or authorized synthetic test traffic.
- Track HTTP success, latency, WAF actions, auth denies, origin flows, and log coverage.
- Run **negative tests**: verify forged identities and direct-origin attempts still fail.
- Keep rapid rollback ready to a **verified-secure path**.

### Step 5 — Controlled Failback

- Return to primary only after hold-down stability and security readiness checks pass.
- Account for session draining, inflight writes, queues, and persistent connection reuse.
- Re-verify effective configs and certificates before and after failback.
- Log and fix diffs discovered; never wave off discrepancies just because "it returned 200."

## 30. Playbook for Suspected Bypass During Failover

### Step 1 — Build Timeline and Confirm Event

Pinpoint when health state changed, DNS/GSLB/routes flipped, which edges served traffic, active WAF policy versions, and recent cloud/IaC changes.

### Step 2 — Verify True Traffic Paths

Correlate:

- edge/WAF logs against origin access logs;
- source IPs/interfaces and mTLS status at origins;
- firewall/VPC flow/switch/route telemetry;
- SNI, Host, ports, IPv4/IPv6, and DR routes;
- request IDs and trace context from trusted origins.

Specifically hunt for **origin traffic lacking matching PEP evidence** where policy mandates PEP inspection; verify log coverage before drawing conclusions.

### Step 3 — Assess Impact

- Did requests enter through unapproved paths?
- Did bypass paths expose sensitive endpoints?
- Did authentication or authorization fail or drop off?
- Is there evidence of data/control-plane access, exports, or credential exposure?
- Which tenants/users and service availability were impacted?
- Which downstream layers still constrained the blast radius?

### Step 4 — Authorized Containment

- Close direct-origin ingress or restore strict allowlists/mTLS;
- route traffic back onto an **approved edge** or comparably secured standby;
- roll back defective WAF/gateway policies;
- restrict/revoke exposed admin endpoints or tokens when evidence confirms exposure;
- avoid unnecessarily shutting down the entire service when a safe path remains viable.

### Step 5 — Preserve Evidence

Archive timelines, effective configs, route/DNS diffs, IAM changes, origin/WAF logs, policy versions, and change tickets. Keep raw private keys, bearer tokens, and unnecessary user PII out of incident tickets.

### Step 6 — Recovery and Postmortem

Run both **positive tests and negative bypass tests**, add regression coverage for the uncovered bypass path, update DR/IPv6/alternate-port inventories, and classify incident severity strictly from verified evidence rather than guesswork.

## 31. Case Study: Primary WAF Fails, DR Returns 200 with Public Origin

**Simulated scenario:** A payments API relies on a primary CDN/WAF. When Edge Region A fails, DNS auto-switches to a Region B load balancer carrying a public IP. Region B apps are healthy and return HTTP 200, yet **WAF rules are disabled** and the origin LB allows unrestricted Internet inbound traffic.

### Simulated Events

| Time | Observation |
|---|---|
| 09:00 | Edge A WAF fails; health check removes Edge A |
| 09:01 | GSLB shifts some clients to public LB B |
| 09:03 | API succeeds again for some clients |
| 09:05 | Origin LB B logs varied Internet source IPs with zero WAF action metadata |
| 09:08 | SOC detects policy parity mismatch and direct-origin ingress |
| 09:12 | Network team puts LB B behind WAF/mTLS-enabled Edge B and closes direct ingress |

These timings are **hypothetical**, not standard recovery benchmarks.

### Root Cause Analysis

- Failover eligibility checked only **HTTP availability**, ignoring security readiness.
- IaC/DR drifted from the intended primary WAF/edge architecture.
- Origin firewall permitted `any` instead of authenticated edges only.
- Dashboards monitored HTTP uptime without tracking "WAF-inspected request ratio."

### Remediation Design

1. Provision **Edge B** with equivalent WAF, authentication, and TLS policies.
2. Move Origin B private or require authenticated edge peers.
3. Add automated negative tests blocking non-allowlisted direct-origin attempts.
4. Audit IPv6, secondary ports, DR domains, and partner ingress paths.
5. Make security readiness a hard gate for failover eligibility.
6. Write an incident playbook for "HTTP 200 with missing PEP."
7. Audit traffic during the bypass window and base impact findings on application evidence.

**Lesson:** Restoring availability **is never enough** to declare a failover successful.

## 32. Case Study: Post-Failover Retry Triggers Duplicate Payment

**Simulated scenario:** The proxy loses connectivity to the primary backend right after the backend committed a payment. The LB retries against the secondary backend, which lacks a shared idempotency store and processes the payment a second time.

### Indicators

- Client observes timeout or 502 on the initial call.
- Application logs contain one business order ID linked to **two distinct transaction IDs**.
- HTTP retries spike alongside backend failover.
- Both backends look healthy while **data duplicates**.

### Why Is This Also a Security and Reliability Risk?

- Failover breaks business integrity even while TLS and WAF work properly.
- Request replay/duplication corrupts payments, orders, or privilege grants.
- Split regional rate-limiting and fraud detection fail to observe the duplicated operations together.

### Improvements

- Require **idempotency keys bound to principal + operation** backed by a reliable shared store.
- Distinguish retries for errors **before transmission** from post-commit connection losses.
- Adopt transactional/outbox patterns or business deduplication where needed.
- Enforce retry budgets, deadlines, circuit breakers, and health checks.
- Test failover timing **post-commit / pre-response**, not just clean process crashes.
- Enforce identical authorization and auditing across both backends.

**No standalone proxy configuration guarantees exactly-once execution** across distributed transactions. Solving it requires coordinated transport, application, and database design.

## 33. Case Study: Misplaced Header Trust on the Secondary Path

**Simulated scenario:** Primary edge strips client-sent headers before stamping `X-Authenticated-User` from SSO results. Secondary gateway omits header normalization and forwards Internet-supplied headers straight to backends, which trust the header for authorization.

### Root Causes

- Headers treated as **identity proof** rather than verified-origin metadata.
- Secondary suffered policy drift relative to primary.
- Origin lacked path isolation or failed to verify gateway identity context.

### Defenses

1. Never permit Internet clients to supply internal identity headers.
2. Configure secondary gateways to strip/overwrite identically to primary.
3. Authenticate gateway→backend channels so backends reject unverified senders.
4. Prefer signed identity contexts or audience-verified tokens where needed.
5. Enforce per-resource authorization inside the app.
6. Run negative tests injecting forged headers **through both primary and secondary**.

**Lesson:** Preventing bypass means more than blocking origin IPs—it ensures **trusted data boundaries remain invariant** across alternate paths.

## 34. Safe Testing with Synthetic Data

Run labs strictly inside an **authorized lab** or simulated topology test runner. Never scan third-party origins or attack live WAFs to validate designs.

### Conditions and Expected Outcomes Matrix

| Scenario | Availability Expectation | Security Expectation |
|---|---|---|
| Primary healthy | Valid requests succeed | Traverses WAF/PEP and auth |
| Primary down, secure secondary ready | Shifts to secondary per SLO | Policies intact; direct origin still denied |
| Primary down, secondary lacks origin mTLS | Degrades or refuses service | Untrusted secondary barred from serving |
| Primary HTTP readiness fails | Backend evicted per policy | No infinite retries / no bypass opened |
| Unknown Host / default vhost | Rejected or routed safely | Never reaches admin APIs |
| Direct-origin IPv4/IPv6 | Unsupported path | Blocked at firewall/identity boundary |
| Client spoofs internal identity header | No elevated access | Header stripped and authorization denied |
| Invalid JWT/token | Protected API denied | 401/403 enforced on both primary and secondary |
| Rate-limit service fails | Potential graceful degradation | Narrow fallback applied, never unlimited |
| POST times out post-commit | Client receives designed status | Zero duplicate business transactions |
| Stale DNS caches primary post-failover | Transient client errors possible | Primary keeps direct origin closed |
| Edge B stops logging | Fails security readiness | Coverage gap flagged and handled per policy |

### Gherkin — Security-Invariant Failover Tests

```gherkin
Feature: Secure proxy failover never bypasses mandatory controls

  Scenario: Failover retains the approved WAF policy
    Given primary and secondary edges have reviewed WAF policy versions
    And a valid user is allowed to call a protected API
    When the primary edge is deliberately marked unhealthy in an isolated lab
    Then traffic moves only to a secondary edge satisfying mandatory controls
    And WAF, authentication and origin isolation remain enforced
    And the failover event is auditable

  Scenario: Unprotected secondary cannot receive privileged traffic
    Given the secondary endpoint lacks required origin peer authentication
    When the primary becomes unavailable
    Then protected requests do not fail open to the untrusted secondary
    And the service enters the documented restricted or unavailable state

  Scenario: Direct origin is denied via IPv4 and IPv6
    Given an origin is accessible only through authenticated edge connections
    When a test client outside the origin allowlist sends a request directly
    Then the origin boundary denies the request
    And no protected application action is performed

  Scenario: Untrusted identity headers never grant access
    Given the primary and secondary gateways strip untrusted client identity headers
    When a client supplies a forged X-Authenticated-User header
    Then both gateway paths reject or replace the untrusted identity
    And the backend does not grant privileged authorization

  Scenario: Default host does not reach administrative API
    Given a gateway has an explicit approved-host routing policy
    When a request uses an unknown Host or SNI destination
    Then it does not route to protected admin endpoints
    And the rejection is visible in logs

  Scenario: Origin TLS verification survives failover
    Given secondary origin certificate is invalid for the expected origin name
    When the edge attempts to use the secondary origin
    Then the TLS origin verification fails
    And the edge does not disable certificate validation to recover service

  Scenario: Shared quota is not doubled by active-active routing
    Given a principal has a globally documented request limit
    And traffic is split over two active edge nodes
    When the principal exceeds its allowed request budget
    Then the limit is enforced across the supported edge paths
    And the result does not rely on a spoofable client IP header

  Scenario: Failover does not duplicate non-idempotent transactions
    Given a backend commits a payment but its response is lost
    When the gateway fails over before the client sees a response
    Then the application deduplicates the repeated operation by its idempotency key
    And the business transaction is recorded once

  Scenario: DR ingress cannot bypass the security gateway
    Given disaster recovery workloads have a separate region and load balancer
    When the DR site is promoted
    Then direct public access to protected origins remains denied
    And equivalent WAF, auth, network policy and logging are verified

  Scenario: Failback waits for stable health and policy parity
    Given primary has recently recovered from a failure
    When the configured hold-down and health tests are incomplete
    Then traffic stays on the approved secondary
    And failback requires security checks before returning
```

### Synthetic Test Dataset

```json
{
  "test_id": "SECURE-FAILOVER-013",
  "primary": {
    "edge": "edge-a",
    "health": "unhealthy",
    "waf_policy": "policy-v42"
  },
  "secondary": {
    "edge": "edge-b",
    "health": "healthy",
    "waf_policy": "policy-v42",
    "origin_mtls": "verified",
    "direct_origin_ingress": "denied"
  },
  "request": {
    "host": "api.example.test",
    "method": "GET",
    "path": "/health/public",
    "authenticated_principal": "lab-client"
  },
  "expected": {
    "route": "edge-b",
    "application_access": "allowed-by-policy",
    "security_invariants": "passed",
    "audit": true
  }
}
```

**All values are illustrative.** Fields like `authenticated_principal` act solely as synthetic labels in test fixtures, never substituting for live token or certificate verification.

### STRIDE Threat Modeling for Failover and Proxy Bypass

| STRIDE Category | Specific Scenario | Appropriate Controls |
|---|---|---|
| **Spoofing** | Client spoofs identity headers or calls origin directly using production Host | Edge–origin authentication, trusted proxy headers, AuthN, and AuthZ |
| **Tampering** | Misconfiguration or tampering of WAF policies, default routes, security groups, or DR config | IaC review, effective-policy diffing, RBAC/PAM, change audit |
| **Repudiation** | Cannot attribute who shifted routes, opened origin ports, or disabled WAF during an incident | Change tickets, immutable/auditable event logs, principal tracking |
| **Information Disclosure** | Direct-origin or internal plaintext legs expose data outside PEP enforcement | Private origins, TLS/mTLS, firewalls, data authorization checks |
| **Denial of Service** | Node failures overload peers, trigger retry storms, or lose global rate limits | N+1 capacity, timeout/retry budgets, backpressure, circuit breakers, DDoS defense |
| **Elevation of Privilege** | Secondary trusts client-supplied headers or grants admin based on LAN source IP | Header normalization, identity verification, per-resource AuthZ, segmentation |

**Sample threat statement:** A secondary load balancer exposes a public listener and omits client identity checks when the primary WAF fails. If automatic failover routes traffic to secondary based solely on HTTP readiness, requests can hit the API without traversing the mandatory PEP. Mitigate with private origins, vetted alternate WAFs, consistent identity enforcement across every path, and pre-cutover negative bypass tests. **The existence of a bypass path does not itself prove unauthorized access occurred**; actual impact depends on requests, auth enforcement, and accessed data.

## 35. Common Misconceptions

**"Having two load balancers guarantees safe high availability."** No. You must verify failover paths, capacity, security parity, data consistency, and origin isolation.

**"The site returns 200 after failover, so failover succeeded."** Insufficient. Verify WAF/PEP, TLS identity, AuthN/AuthZ, logging, and direct-origin blocking.

**"Hiding the origin IP stops bypass."** No. Origin IPs surface via historical DNS, logs, certificates, and leaks; boundaries must block unauthorized callers directly.

**"Allowlisting CDN IP ranges guarantees requests came from our edge."** Not always true when CDN egress IPs are multi-tenant; pair with explicit origin peer authentication.

**"Strong edge TLS protects backends too."** No. Verify every TLS termination and re-encryption hop individually.

**"`X-Forwarded-For` always holds the real client IP."** No. Clients can forge it, and proxies append/rewrite it differently; configure trusted proxy lists and never equate it with verified identity.

**"A WAF protects all APIs even if backends keep public endpoints."** No. Direct-to-origin traffic skips WAF rules entirely.

**"Standby infrastructure only runs during outages, so regular testing isn't needed."** False. Idle standbys drift in certificates, rules, and IAM; run periodic drills and drift checks.

**"Ultra-low DNS TTLs give instant failover."** No. Resolver overrides, stale persistent connections, and network paths still introduce lag.

**"HTTP 200 health checks confirm the backend is safe."** No. They test only one narrow probe, often skipping auth, DBs, or full readiness.

**"Failing open to keep uptime high is always best."** No. Uncontrolled fail-open breaks security boundaries; base fallback policies on system risk and safety.

**"Proxy retries are always harmless."** No. Non-idempotent requests can execute multiple times and corrupt business state.

**"Kubernetes Ingress ensures pods have no other ingress paths."** No. Alternate Service types, `hostNetwork`, node ports, and cloud firewalls create bypasses.

**"A DR security group sharing the primary name suffices."** No. Audit effective policies, routes, trust bundles, IAM, IPv6, mTLS, and logging.

**"Having a network route means data is automatically compromised."** No. Reachability is not data authorization; application AuthZ still enforces access. Even so, unintended routes remain critical exposures to close.

## 36. Failover and Anti-Bypass Protection Checklist

- [ ] Maintain end-to-end diagrams of **all** client → edge → LB/gateway → origin → app paths, covering primary, secondary, DR, and failback.
- [ ] Document owner, hostname, IPv4/IPv6, ports, WAF/PEP, TLS identity, and exposure level for every entry point.
- [ ] Express security invariants as concrete testable assertions, never vague claims like "proxy has a WAF."
- [ ] Block direct-origin Internet access at network boundaries and/or via origin peer authentication.
- [ ] Confirm DR/secondary origins are never accidentally exposed publicly via cloud/LB/NodePort config.
- [ ] Ensure origin allowlists account for shared CDN egress via mTLS / Authenticated Origin Pull where appropriate.
- [ ] Enforce server certificate/hostname verification on every TLS hop without disabling verification during outages.
- [ ] Normalize `Host`, scheme, XFF/`Forwarded`, and identity headers at proxies using a trusted proxy chain.
- [ ] Ensure backends reject spoofable headers and maintain per-resource authorization post-failover.
- [ ] Enforce version/policy parity across WAF rules, exceptions, bots, API auth, rate limits, and logging.
- [ ] Separate readiness from liveness; ensure probes stay reliable without overloading backends or leaking metadata.
- [ ] Configure hysteresis/hold-down thresholds for failover and failback to prevent flapping.
- [ ] Verify secondary pools sustain N+1/AZ/region loss loads within target SLOs.
- [ ] Enforce bounded retries, deadlines, concurrency caps, and circuit breakers; back non-idempotent flows with idempotency keys.
- [ ] Maintain consistent session/cookie/token revocation state and principal mappings during regional cutovers.
- [ ] Document and approve fail-open, fail-closed, or restricted degradation behavior for every control.
- [ ] Verify DNS/GSLB failovers never point directly to protected origins; test IPv4/IPv6 and DNS caching behavior.
- [ ] Audit Kubernetes Service exposure, NetworkPolicies, Ingress/Gateway API, and cloud firewalls together.
- [ ] Ensure route/VPN/peering failovers never route around firewalls, DDoS scrubbing, or IDS/IPS sensors.
- [ ] Deploy standby egress proxies whenever policy mandates outbound traffic traverse an egress PEP.
- [ ] Monitor both **origin logs and edge logs** for direct-origin hits or policy drift.
- [ ] Maintain SIEM alerts for origin traffic missing approved edge provenance or dropping WAF inspection ratios.
- [ ] Maintain regression suites for unknown Hosts, direct IPs, IPv6, alternate ports, admin endpoints, and DR paths.
- [ ] Include positive/negative tests for AuthN, mTLS, AuthZ, and rate limits across failover states.
- [ ] Run scheduled failover drills in authorized environments without impacting unauthorized traffic.
- [ ] Require verified rollbacks, change tickets, owners, and acceptance criteria before rollouts.
- [ ] During failback, drain sessions, diff effective policies, and run end-to-end security verification before shifting back.
- [ ] Separate availability incidents from **confirmed/suspected security bypass** in incident response workflows.
- [ ] Govern DR certificates, secrets, WAF rules, monitoring, and routes through full lifecycle auditing.
- [ ] Bound any availability-driven exceptions by narrow scope, expiration, compensating controls, and explicit approval.

## Conclusion

**Failover and preventing proxy bypass** means preserving **both availability and the integrity of your security enforcement path**. A standby proxy or load balancer succeeds only when it satisfies health, capacity, routing, and the **exact mandatory security invariants** of the primary path. In particular, block **direct-to-origin** paths across IPs, ports, IPv6, cloud ingresses, and DR sites, ensuring **edge→origin authentication, TLS verification, trusted headers, WAF inspection, and authorization** never silently vanish under degradation.

A trustworthy architecture asks not only "is the request still served?" but also **"which path did it take, who verified identity, who enforced policy, is there audit log evidence, and did the backup path grant extra privileges?"** Integrated with segmentation, firewalls, VPNs, IDS/IPS, DNS, DDoS mitigation, and cloud IAM, testing failover from both **legitimate allow** and **unauthorized deny** angles lets services recover cleanly without compromising safety boundaries.

**Further reading:** RFC 9110 (*HTTP Semantics*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 7239 (*Forwarded HTTP Extension*); RFC 8446 (*TLS 1.3*); RFC 9525 (*Service Identity in TLS*); RFC 6265 (*HTTP State Management Mechanism*); NIST SP 800-207 (*Zero Trust Architecture*); OWASP *Web Security Testing Guide*, *Transport Layer Security Cheat Sheet*, *HTTP Security Response Headers Cheat Sheet*, *API Security Top 10*; official documentation for NGINX upstreams/proxies, HAProxy health checks, Envoy retries/circuit breaking, Kubernetes NetworkPolicy/Gateway API, and your deployed CDN/cloud provider. When implementing, always verify the exact behavior of your running proxy/LB versions, cloud platform, CNI, TLS libraries, WAF, and DNS/GSLB mechanisms.
