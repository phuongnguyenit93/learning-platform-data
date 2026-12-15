# Protecting availability without blocking legitimate users

During a peak shopping event, a platform experiences a massive traffic surge. At the same time, a **Distributed Denial of Service (DDoS)** attack may exhaust bandwidth, connections, or application resources. If operators react by blocking all traffic exceeding a fixed per-IP threshold, server load may drop while real customers are locked out of logging in, paying, or using the service. In that outcome, **availability** has failed from the user's perspective.

**Protecting availability without blocking legitimate users** is the DDoS defense design challenge of satisfying two goals simultaneously: **reducing the impact of malicious traffic** and **preserving the ability of authorized users to complete critical actions**. A sound solution looks beyond dropped traffic counts to monitor successful transactions, false-block rates, latency, and recovery.

Within **SECURITY_NETWORK_SECURITY**, DDoS defense works alongside network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, Wi-Fi, connection authentication, and cloud infrastructure. Solutions combine traffic observability, threat modeling, resource caps, carrier coordination, risk governance, and authorized testing.

> **Core principle:** Never treat blocked request counts as the sole success metric. If real users cannot complete their tasks, you still have an availability outage even when firewalls/WAFs report steep traffic drops.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **infrastructure availability** from **user-perceived service availability**.
2. Recognize traits of **volumetric, protocol/state exhaustion, and application-layer** DDoS.
3. Explain the roles of **Anycast, CDN, scrubbing, rate limiting, WAFs, load balancing, caching, autoscaling, and origin protection**.
4. Design access limits accounting for **NAT/CGNAT, IPv6, API clients, retries, and accessibility users**.
5. Evaluate side effects of **challenges, CAPTCHAs, IP reputation, geo-blocking, and adaptive mitigation rules**.
6. Build dashboards tracking **legitimate goodput, error rates, p95/p99 latency, challenge failures, false blocks, and backend health**.
7. Organize a **DDoS response runbook** spanning detection, triage, mitigation, legitimate-user validation, and rollback.

## 2. Why "dropping lots of packets" does not equal service availability

Availability means authorized users can use a service **within acceptable quality and time bounds**. For an online store, that means loading pages, searching products, logging in, and checking out cleanly; for an API, it means valid calls fulfilling service contracts.

Distinguish perspectives:

| Perspective | Example metrics | Limitations |
|---|---|---|
| **Network availability** | Packets reach the edge, available bandwidth, packet loss, connect errors | A healthy network link does not mean the application responds |
| **Infrastructure availability** | CPU/memory, load balancer health, healthy backend count, open sockets | Backends can still stall or fail business logic |
| **Application availability** | Business-valid HTTP 2xx/3xx, 5xx, DB errors, processing latency | HTTP 200 does not guarantee a workflow finished correctly |
| **User-perceived availability** | Success rates for login, lookup, ordering, payment, or API calls | Requires client-side telemetry and defined user journeys |
| **Security-control availability** | Rule execution capacity, WAF latency, legitimate challenge pass rates | Defenses themselves can bottleneck or trigger false blocks |

Suppose security cuts origin requests by 90%, yet 40% of real shoppers hit CAPTCHA failures or partner APIs receive nonstop HTTP 429s. Origin servers survive fake load while **real user experience collapses**. Both outcomes must be reported side-by-side.

### Three concepts to separate

- **Attack traffic:** traffic intended to disrupt service or exceed authorized usage; determined through evidence and context.
- **Legitimate traffic:** traffic reflecting genuine demand, valid permissions, and acceptable behavior—which can still grow huge during business events.
- **Unknown traffic:** traffic lacking sufficient evidence to classify as benign or malicious. Never automatically label all above-threshold calls an attack.

An authorized load-test bot or contracted scraper can send high request volumes legitimately. Conversely, attackers can send normal-looking HTTP requests creating disproportionate load. Weigh **intent, authorization, usage pattern, and resource cost**.

## 3. DDoS threat model

**DDoS** uses multiple sources or distributed infrastructure to degrade or deny availability of a target resource—whether links, network gear, connection state, or applications.

| Class | Commonly impacted resources | Defensive signals to watch | Example defense layers |
|---|---|---|---|
| **Volumetric (L3/L4)** | Internet bandwidth, edge appliances, packet forwarding | bps, pps, traffic by protocol/target, upstream saturation | ISP/upstream filtering, Anycast, scrubbing, DDoS edge |
| **Protocol/state exhaustion** | Firewall state tables, connections, sockets, load balancers | SYN/new-connection rates, state tables, drops, resets, queue depth | SYN protection, rate controls, scoped connection caps, infra headroom |
| **Application-layer (L7)** | HTTP workers, APIs, databases, caches, CPU | Request rates, latency, URLs/methods, sessions, 5xx errors, workload | CDN/caching, WAF/bot mitigation, identity quotas, heavy-endpoint shields |
| **Multi-vector** | Multiple layers concurrently, shifting over time | Combined network + app shifts, changing targets and tactics | Cross-layer coordination and cross-functional runbooks |

Attacks can shift shapes, blend techniques, or choke narrow bottlenecks without huge aggregate volume. **Impact cannot be judged from raw requests/sec (RPS) alone**; one complex report call consumes far more backend work than thousands of cached static fetches.

### The pre-firewall link is a critical boundary

If the Internet pipe to your origin loses capacity to a flood, a firewall sitting **behind** that congested link cannot reclaim lost upstream bandwidth. Filtering or scrubbing must happen **upstream** or at a provider's edge.

~~~text
             Internet traffic
                     |
            [ISP / DDoS edge]
             |            |
       Bad traffic    Filtered traffic
        reduced            |
                           v
                    [Load balancer]
                           |
                      [WAF / App]
                           |
                        [Origin]

 If upstream saturates before the filter point,
 origin policies cannot rescue that link.
~~~

Diverting traffic via scrubbing or providers also depends on routing architecture, DNS/Anycast, contracts, provider capacity, and activation lead times. Organizations vary in protective posture.

## 4. DDoS vs. flash crowds: avoiding collateral blocks

A **flash crowd** is a sharp burst of genuine user demand—ticket sales, livestreams, or product drops. Both flash crowds and DDoS can trigger:

- Climbing connections/sec, requests/sec, and CPU.
- Rising latency, timeouts, and 429/503/504 errors.
- Load imbalances across regions or CDN PoPs.
- Long queues at APIs, databases, or login services.

No single metric cleanly separates the two. Examine:

| Signal | Investigative clue | Why it is inconclusive alone |
|---|---|---|
| Timing vs. campaign schedule | Spikes matching launch time may be organic | Attackers also intentionally strike during peaks |
| Transaction completion rate | Many users completing expected flows points to real demand | Severe overload also drops legitimate completion rates |
| Endpoints and methods | Real traffic follows familiar business journeys | Sophisticated bots mimic popular user flows |
| Identity/sessions | Logged-in users or valid API keys help segment load | Valid accounts can still be abused or compromised |
| Per-client rate | Specific sources emit excessive requests | NAT/CGNATs aggregate many real users |
| Cost per request | One endpoint drives extreme backend load | Genuine business operations can also be heavy |
| IP/ASN/geography | Compare against normal baselines | VPNs, roaming, CDNs, and global users shift profiles |

**Approach:** baseline each critical journey, correlate business calendars, and require multi-signal corroboration before enforcing broad blocks.

## 5. Multi-layered defense strategy

Reference architecture:

~~~text
                  Users / API clients
                            |
                      Public DNS
                            |
                 [CDN / Anycast Edge]
                  |                |
             L3/L4 mitigation   WAF / Bot policy
                  \                /
                   [Traffic steering]
                            |
                    [Load balancer]
                            |
                  [Application gateway]
                     /            \
                 [App A]          [App B]
                     \            /
                       [Database]

            Supporting telemetry:
      Edge metrics, WAF logs, LB health,
      API/gateway, tracing, SLOs, user journeys
~~~

### 5.1. Anycast, CDN, and edge protection

**Anycast** lets multiple PoPs advertise the same network destination so routing steers traffic across edge nodes. This spreads load and enforces controls closer to sources. **Anycast never guarantees automatic absorption**: single PoPs can overload, paths shift, and aggregate capacity remains finite.

**CDNs** serve cacheable assets from the edge, cutting origin fetches and latency. For dynamic pages, authenticated APIs, or sensitive data, enforce strict cache isolation to prevent cross-user data leaks.

**DDoS scrubbing** filters or throttles suspicious traffic on dedicated carrier/vendor infrastructure so only clean traffic reaches protected origins. Measure both **dropped load** and **legitimate traffic successfully delivered**.

### 5.2. Load balancing, scaling, and fault tolerance

Load balancers distribute requests across healthy backends, and autoscaling adds capacity when needed. However:

- **Autoscaling is not a standalone DDoS cure.** Unbounded attacks exhaust scaled instances too and spike cloud bills.
- Backends still hit walls at databases, caches, queues, auth services, or upstream links regardless of web-worker counts.
- Scaling takes time; misconfigured health checks can prematurely eject healthy backends under load.
- If all instances share one central bottleneck, adding replicas fixes nothing.

Prioritize **lowering per-request cost**, safe caching, resource caps, and **deliberate load shedding** before throwing unlimited compute at load.

### 5.3. L3/L4 firewalls and L7 WAFs

| Layer | Primary protection | Limitations |
|---|---|---|
| **Firewalls / network ACLs** | Governs IPs, ports, protocols, connection states, and zones | Cannot natively tell genuine app users from malicious ones |
| **IDS/IPS/NDR** | Inline/passive detection and telemetry | Encrypted TLS/QUIC hides payload content |
| **WAF / bot management** | HTTP rules, client behavior, challenges, per-endpoint quotas | Risks false positives; cannot fix upstream link outages |
| **Application/API gateway** | Identity, authorization, per-key/tenant quotas, prioritization | Too late if overload hits ahead of the gateway |
| **Platform resilience** | Caching, queues, circuit breakers, timeouts, autoscaling, redundancy | Cannot replace external traffic-reduction policies |

Combine layers rather than relying on one blunt block rule.

## 6. Why per-IP rate limiting easily blocks real users

**Rate limiting** caps requests over a time window or per identity key. Keying on source IP is simple, yet **an IP address is not one user**.

Key edge cases:

1. **CGNAT / enterprise NAT:** hundreds or thousands of people share one public IP.
2. **Mobile networks:** IPs rotate constantly, roaming shifts gateways, and carrier proxies share addresses.
3. **IPv6:** clients rotate multiple addresses within a prefix; per-address caps miss abusers while overly wide prefix blocks catch innocent neighbors.
4. **Legitimate proxies/VPNs:** entire teams egress from one IP.
5. **Partner APIs:** scheduled batch syncs and valid retries create sharp bursts unlike interactive browsing.
6. **Multi-tab / multi-device users:** parallel browser requests spike legitimately inside one session.

**Never brand "this IP is a bot" solely from high RPS.** Stronger signals combine **API keys, tenants, authenticated sessions, client/device identities, endpoints, behavior, and resource usage**—while protecting those identifiers against spoofing and lifecycle abuse.

### Multi-tier quota model

A balanced design layers:

- **Global capacity guardrail:** shields total CPU, DB connections, or upstream spend.
- **Per-route quota:** constrains expensive endpoints far tighter than static pages.
- **Per-user/API-key/tenant quota:** allocates fair usage across verified identities.
- **Per-IP/network anomaly guardrail:** acts as a pre-auth safety net without solo-blocking shared NAT cohorts.
- **Priority tiers:** protects critical transactions or authenticated callers over background tasks during scarcity.

Quotas should match permissions and service terms. Not every user tier needs identical limits; policies must remain **transparent, verifiable, and free of unintended bias**.

## 7. Token buckets, bursts, and resource fairness

A widely used rate-limiting model is the **token bucket**: each key holds tokens refilling at a steady rate, and each request spends tokens to proceed. Bucket capacity permits **brief legitimate bursts** without allowing unbounded sustained load.

~~~text
    Token refill rate (r)
               |
               v
         +-----------+
         |  BUCKET   | <--- Max capacity (B)
         +-----------+
               |
       Request needs token
          /          \
    Enough tokens    Not enough
        |                |
     Proceed         Wait / 429 / throttle
                       per policy
~~~

**Configuration meaning:**

- **r:** sustained token refill rate aligned with system capacity and entitlements.
- **B:** maximum short-term burst tolerance.
- **Cost per request:** uniform 1 unit or weighted by endpoint cost where supported.
- **Identity key:** keyed on user/API-key/tenant or verified sources so one NAT user cannot starve others.
- **Retry policy:** tells clients when to retry safely without worsening load.

Too low a limit triggers false positives on real users; too large a bucket fails to shield backends from dangerous spikes. Size from **actual processing costs**, never arbitrary guesses that merely "look safe."

### Leaky buckets, concurrency limits, and queues

**Leaky buckets** smooth outbound pacing; **concurrency limits** cap simultaneous in-flight tasks; **queues** buffer brief spikes when resources are busy. Each solves a distinct problem:

| Mechanism | Controls | Availability considerations |
|---|---|---|
| Rate limit | Request arrival pace | Can drop valid bursts without adequate bucket capacity |
| Concurrency limit | Active simultaneous requests/jobs | Great for heavy tasks, yet stalled calls must release slots via timeouts |
| Queue | Waiting tasks | Oversized queues inflate latency and consume memory |
| Timeouts/deadlines | Maximum resource hold time | Too short breaks slow valid users; too long builds backlogs |
| Circuit breaker | Halts calls to failing/overloaded dependencies | Needs clear fallbacks to avoid cascading outages |
| Caching | Cuts requests reaching origin | Must never cache private data or stale-sensitive responses |

**Returning 429** signals policy rate-limit exceedance; **503** signals temporary service unavailability. Including **`Retry-After`** when helpful guides client backoff. Because platforms vary in status semantics, define consistent API contracts and SDK behavior.

## 8. Challenges, CAPTCHAs, and bot detection: helpful yet risky

Challenges ask clients to prove extra attributes before proceeding—such as CAPTCHAs, JavaScript/browser proofs, login prompts, or behavioral scoring.

| Cohort | Risk of poorly applied challenges | Impact-reducing design |
|---|---|---|
| Standard browser users | Friction, cart abandonment, session drops | Challenge only on solid risk signals; track completion rates |
| Accessibility users | Inaccessible CAPTCHAs lock users out completely | Provide accessible alternatives and test assistive workflows |
| Slow/mobile networks | Heavy challenges stall or time out | Minimize payload weight; test on degraded links |
| Machine-to-machine APIs / webhooks | No browser to run JS or solve CAPTCHAs | Authenticate via API keys, mTLS, signed requests |
| Users behind NAT/CGNAT | Entire group challenged due to one IP's risk score | Factor in individual sessions, identities, and behavior |
| Authorized bots | Monitoring, indexing, or partner syncs break | Verify identities/scopes and apply transparent policies |

**Challenges are not strong user authentication** and never replace backend authorization. Passing a challenge still requires valid permissions for requested resources.

### Geo-blocking and IP reputation

Blocking by country, ASN, or reputation feeds cuts some unwanted load yet blocks **traveling customers, VPN users, remote employees, and mislocated IPs**. These attributes are weak signals, not proof of identity or intent.

When used, document business justification, impact assessment, customer support paths, and review schedules. **Never treat sweeping blocks as the default response** to every DDoS.

## 9. Origin protection: eliminating edge bypasses

If a CDN/WAF filters traffic while direct connections still reach the **origin**, attackers bypass edge controls entirely.

~~~text
                   Internet
                      |
                 [CDN / WAF]
                      |
              [Protected Origin]

        Unintended path:
        Client --------> [Origin]  (bypasses edge)
~~~

Design controls:

1. Origins accept traffic strictly from **managed edge/gateway paths** via network rules, source authentication, or private interconnects.
2. Eliminate unnecessary public exposure of backends, admin ports, and auxiliary services.
3. Audit DNS, stale records, legacy public IPs, secondary load balancers, and VPN/peering paths.
4. Keep **health checks, deployments, backups, and monitoring** running across approved channels.
5. Authenticate edge-to-origin connections rather than relying solely on rotating IP allowlists.

**Never alter origin firewall rules hastily** without inventorying legitimate paths—you risk severing edge health checks or recovery tunnels. Test paths safely and prepare rollbacks.

## 10. DNS, TLS, QUIC, and IPv6 in availability defense

### DNS and service entry points

Healthy backend servers still appear dead if authoritative DNS, intermediate resolvers, or routing shifts break name resolution. DDoS readiness requires:

- Verifying capacity and redundancy of authoritative DNS and DNS providers.
- Maintaining DNS/routing change runbooks accounting for TTLs, caching, and convergence lag.
- Testing both primary and backup paths during mitigation cutovers.
- Monitoring external **DNS resolution success** and connection setup times.

### HTTPS/TLS and HTTP/3

TLS handshakes and termination consume significant compute; size **session setup rates, crypto capacity, and WAF inspection overhead**. With **HTTP/3 over QUIC on UDP**, policies covering only TCP/443 leave a blind spot.

Never blindly drop all UDP/443 assuming a risk-free quick fix. Doing so can degrade performance or break clients; verify CDN/WAF HTTP/3 handling and protocol fallback behavior first.

### IPv6 and dual-stack

IPv6 differs from IPv4 in address space, assignment, and routing. Dual-stack infrastructures protected only on IPv4 leave IPv6 paths exposed. Conversely, over-broad limits on an **IPv6 prefix** can catch unrelated users. Test parity across both IPv4 and IPv6.

## 11. Observability and SLIs: verifying real users remain served

A **Service Level Indicator (SLI)** measures one dimension of service quality; a **Service Level Objective (SLO)** sets its target over time. During DDoS response, measure SLIs from **multiple vantage points**, never just the firewall.

| SLI/telemetry group | Examples | Crucial distinctions |
|---|---|---|
| **Legitimate goodput** | Valid requests/transactions completed per second | Distinct from total pre-WAF RPS |
| **Journey availability** | Success rates for login, search, checkout, API calls | HTTP 200 does not prove business completion |
| **Latency** | p50/p95/p99 by endpoint and user region | Averages mask severe tail-latency failures |
| **Errors** | 5xx, timeouts, 429s, challenge failures, client errors | Identify whether edge, proxy, app, or backend emitted them |
| **Traffic** | bps, pps, new connections/s, RPS, UDP/TCP, IPv4/IPv6 | Higher volume alone does not prove DDoS |
| **Mitigation** | Rule hits, drops/challenges, activation latency | High drop counts do not imply low false positives |
| **Capacity** | Link saturation, conntrack, CPU, DB pools, queues, backend health | Bottlenecks may sit in downstream dependencies |
| **Recovery** | Time to detect, mitigate, and restore SLOs | Measure from the client's perspective |

### False positive rate and false blocks

Where ground-truth samples exist:

~~~text
False positive rate (FPR) =
    Legitimate requests flagged as malicious
    ----------------------------------------
    Total legitimate requests evaluated

False block rate =
    Legitimate requests actually blocked
    ------------------------------------
    Total legitimate requests
~~~

**Labeling caveat:** production rarely provides ground truth for every request, since blocked or challenged clients often drop silently. Estimates therefore derive from **audited samples, support ticket surges, synthetic probes, and tracked journeys**. Document sampling methods, coverage, and biases.

### Minimum incident dashboard

~~~text
Service:                [service/hostname]
Incident window:        [timestamp + timezone]
User success rate:      [per critical journey]
Legitimate goodput:     [requests/transactions per second]
p95/p99 latency:        [by endpoint and region]
HTTP 429 / 5xx:         [rates, top paths]
Challenge pass/fail:    [rates by client cohort]
Network bps / pps:      [pre- and post-mitigation]
Origin CPU/DB/queue:    [dependency health]
Rules activated:        [ID, time, scope, owner]
False block evidence:   [verified samples, ticket IDs]
Current decision:       [maintain / narrow / rollback]
~~~

Use synchronized timestamps to reconcile CDN, ISP, firewall, WAF, and app logs. Lagging or dropped logs can make a broken rule look effective while users fail.

## 12. Phased response workflow

A **DDoS runbook** aligns network, ops, app, security, and provider teams under pressure.

### Phase 0 — Pre-incident preparation

1. Inventory public assets: domains, IPs, origins, DNS, CDNs, APIs, and backup paths.
2. Identify **bottlenecks** and capacity ceilings: upstream links, firewall state, LBs, proxies, app workers, DBs, caches.
3. Build baselines, critical-journey SLOs, and alerts pairing traffic **with** user success.
4. Establish contracts and emergency contacts with ISPs, CDNs, DDoS providers, and infrastructure vendors.
5. Prepare scoped policy templates, change authority, rollback steps, and on-call rosters.
6. Test configs in lab/staging or approved tabletops; never run out-of-scope floods.

### Phase 1 — Detection and triage

1. Confirm **impact**: which users, which endpoints, 429/5xx/timeouts vs. DNS failure.
2. Classify impacted layer: link/packets, connection state, HTTP/app/DB.
3. Check normal events: campaigns, deployments, batch jobs, peak hours.
4. Record hypothesis confidence and telemetry sources.
5. Appoint an Incident Commander and shared update channel.

### Phase 2 — Controlled mitigation

1. If **upstream saturates**, engage upstream/edge mitigation; origin firewalls cannot fix pre-origin bottlenecks.
2. If **L7/heavy endpoints saturate**, prioritize caching, per-endpoint/identity quotas, concurrency caps, and shedding low-priority work.
3. Enforce tightly scoped WAF/bot/challenge rules; avoid blocking entire regions or NAT ranges on weak signals.
4. Track user success, legitimate goodput, and errors throughout changes—not just drops.
5. If real users suffer severe collateral blocks, narrow or roll back rules per approved plans.

### Phase 3 — Verification and recovery

1. Confirm customer journeys **actually complete**, alongside partner APIs and machine-to-machine workflows.
2. Verify DNS, TLS, IPv4/IPv6, QUIC/TCP paths, regions, mobile carriers, and shared NATs.
3. Compare p95/p99, 5xx, 429, queues, DB health, and traffic against baselines.
4. Retire temporary rules once no longer needed while keeping vetted improvements.
5. Preserve logs per retention policies and record every edit and approver.

### Phase 4 — Post-incident review

Answer two questions together: **"How effectively did we curb DDoS impact?"** and **"How severely did our mitigations impact real users?"** Update runbooks, alerts, quotas, capacity plans, business priorities, and false-positive checks.

## 13. Safe load-shedding strategies for applications

Not every valid request can run immediately when backends saturate. Design **graceful degradation** to keep core capabilities alive.

| Control | Application example | Risk if misconfigured |
|---|---|---|
| **Serve stale/edge cache** | Catalog pages, images, public cacheable content | Serving stale data past tolerance or leaking private data via bad cache keys |
| **Bounded queues** | Scheduling asynchronous jobs | Infinite queues spike latency and memory usage |
| **Prioritize critical transactions** | Favor login/checkout over optional reports | Misconfigured priority rules cause unfairness or bypasses |
| **Temporarily disable secondary features** | Product recommendations, heavy analytics | Needs clear status signaling and clean restoration |
| **Circuit breakers** | Shield failing/overloaded downstream services | Tripping too early blocks valid recoverable requests |
| **Concurrency budgets** | Cap parallel heavy DB queries | Too tight starves valid queries |
| **Retry with backoff/jitter** | SDKs curb synchronized retries after 429/503 | Uncontrolled retries compound outages |

Wherever possible, **separate admitting new work from finishing in-flight transactions**. Never abort payment steps mid-commit if doing so leaves inconsistent state or duplicate charges.

### Idempotency and retry storms

During degradation, clients auto-retry. Synchronized retries trigger **retry storms** even from legitimate users. APIs should specify:

- **Exponential backoff with jitter** to desynchronize retries.
- **Bounded retry counts and deadlines**.
- **Idempotency keys** for writes/payments to prevent duplicate execution.
- Clear **429/503 responses and `Retry-After`** headers where appropriate.
- **Circuit breakers** and server-side overload feedback.

Curbing retries does not replace DDoS mitigation, yet keeps minor blips or false-positive throttles from snowballing into broad outages.

## 14. Practice scenario: product launch coinciding with a DDoS wave

**Hypothetical context:** An e-commerce site launches a limited release at 09:00. RPS jumps many times normal levels. The WAF triggers a fixed per-IP rate limit; mobile and public-Wi-Fi users behind shared NATs get 429s while abnormal traffic keeps hammering the search endpoint.

### Initial telemetry (simulated)

~~~text
Time:           09:00 - 09:30
Business event: Product launch
Frontend:       RPS surging, many new sessions
Checkout:       Completion rate dropping
WAF policy:     Fixed per-IP rate limit
Observed:       429s spiking across mobile/CGNAT cohorts
Origin:         Search API p99 latency climbing
Security:       Unclassified anomalous traffic signals present
Conclusion:     Cannot label all above-threshold traffic as DDoS
~~~

### Common pitfalls here

- **Equating high traffic with an attack:** product launches generate genuine surges.
- **Blocking every high-RPS IP:** locks out hundreds of shoppers sharing NATs.
- **Watching only drop counts:** blinds operators to failing checkouts and 429s.
- **Turning on CAPTCHA across all APIs:** breaks machine-to-machine clients.
- **Scaling compute blindly:** databases still bottleneck while costs explode.

### Controlled response approach

1. **Verify business impact:** track checkout/login/search success across user cohorts and timestamps.
2. **Segment load:** inspect search, checkout, static assets, CPU/DB usage, and CDN edge absorption.
3. **Boost legitimate serving capacity:** cache static and eligible responses, scale workers within DB limits, tune heavy queries.
4. **Cut collateral blocks:** replace blunt per-IP limits with per-user/session/API-identity quotas where safe, keeping loose network guardrails for anonymous callers.
5. **Tune rules by endpoint:** search costs differ vastly from checkout; isolate budgets to shield checkout from search overload.
6. **Address anomalous traffic:** where DDoS indicators hold, engage multi-signal edge/upstream or WAF rules rather than pure IP thresholds.
7. **Test real-user paths:** verify mobile networks, carrier NATs, and partner APIs using authorized test accounts.
8. **Monitor and roll back:** if new rules spike 429s or challenge failures, adjust immediately and confirm SLO recovery.

### Illustrative decision matrix

| Traffic cohort | Signals | Priority action | What to verify |
|---|---|---|---|
| Authenticated shoppers checking out | Valid sessions, authz, expected flow | Preserve priority; cache eligible content | Checkout success, latency |
| Authorized batch partner APIs | API key/tenant, scheduled bursts | Enforce per-key contracted quotas; bounded retries | API success, per-tenant 429s |
| Unauthenticated anomalous clients | Connection patterns, high cost, multi-signals | Edge/WAF adaptive limits, suited challenges | False-block samples, origin health |
| Public static asset fetches | Cacheable content | CDN caching and edge shielding | Cache hits, origin traffic |
| Heavy search endpoint | Rising p99/DB waits, high concurrency | Concurrency caps, caching, backend tuning | Search success, queues, DB |

**Takeaway:** a lone "X requests/IP" cap never works here. Designs must protect **ingress, backend cost, and real-user fairness** together.

## 15. Non-disruptive DDoS testing and drills

Testing defenses is vital, yet firing floods at live systems causes outages. **Never self-generate traffic floods, involve third-party systems, or test out-of-scope infrastructure.** Safe, auditable methods include:

### 15.1. Tabletop exercises

Network, security, app, business, and provider teams walk through:

1. Alerts for rising p95 latency, 5xxs, and bps.
2. Uplink saturation while backend servers remain idle.
3. WAF challenges breaking partner APIs.
4. Activating scrubbing diversion or policy shifts.
5. Stepping down mitigations once traffic normalizes.

Document **decision-makers, required evidence, change permissions, comms channels, rollback triggers, and user-experience verification** at each step.

### 15.2. Synthetic monitoring and sample telemetry

- Run low-rate **synthetic checks** from representative regions and network types.
- Verify DNS resolution, TCP/TLS setup, login pages, and test-account API calls.
- Run load tests strictly in **staging** or approved production windows with capped rates, durations, and abort switches.
- Use sample flows or offline replay to validate rule logic without generating live attacks.
- Pre-coordinate formal drills with DDoS providers before testing public routing/mitigation features.

### 15.3. Legitimate-user-focused test cases

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| AV-01 | Legitimate users during peak window | Login and core workflows meet SLOs |
| AV-02 | Many users behind shared NAT/CGNAT | Not unfairly blocked by per-IP rules |
| AV-03 | Authenticated partner API sends allowed batch | Avoids browser CAPTCHAs; quotas/429s honor contract |
| AV-04 | Users over IPv6 or HTTP/3 | Equivalent policy coverage and working functionality |
| AV-05 | Narrow mitigation activated | Bad signals drop without degrading legitimate goodput |
| AV-06 | Backend hits controlled concurrency cap | Graceful degradation notice; no full system crash |
| AV-07 | Simulated edge/WAF node failure | Clean failover without opening unauthorized access |
| AV-08 | Temporary mitigation reverted | SLOs recover with zero stale emergency rules |

Whenever test conditions prevent definitive verification (e.g., lacking WAF action logs or 429 attribution), record **INCONCLUSIVE** instead of PASS.

### Test execution record

~~~text
Test ID:            AV-02
Environment:        [staging / approved production scope]
Time / timezone:    [specific timestamp]
User/client class:  [mobile NAT / API partner / browser]
Scenario:           [legitimate usage description]
Expected:           [workflow completes, policy behaves properly]
Observed:           [success, 429, challenge, latency]
Edge/WAF rule:      [ID and action if triggered]
Origin metrics:     [CPU, DB, queue, 5xx]
Evidence:           [request IDs, logs, synthetic output]
False-block check:  [verified or not]
Result:             [PASS / FAIL / INCONCLUSIVE]
Owner / rollback:   [owner and rollback plan]
~~~

## 16. Tough tradeoffs during DDoS mitigation

### Fail-open or fail-closed?

If a WAF/challenge tier cannot evaluate requests, **fail-open** preserves user access while risking unfiltered traffic reaching origins. **Fail-closed** holds security boundaries while risking total availability loss if checks fail.

Decide per **service class, sensitivity, redundancy, and observability**. Public APIs, admin portals, and sensitive transactions warrant different failure modes—never enforce one blind policy everywhere.

### Should you use allowlists?

Allowlists fit **operational paths, health checks, and authenticated partner APIs**, provided:

- You never blanket-allow all traffic from a shared NAT IP.
- IP changes, client identities, and API scopes are actively managed.
- You verify whether an allowlist bypasses all HTTP security checks or only rate limits.
- Every entry has an owner, review expiration, and audit trail.

### Should you geo-block?

Use geo-blocking only with strong business justification, reliable telemetry, and assessment of real regional customers. Inaccurate Geo-IP, VPNs, and travel turn blanket geo-blocks harmful. Prefer **behavioral, endpoint, and identity rate controls** backed by false-positive tracking.

### Should you challenge the entire website?

Site-wide challenges curb basic bots while disrupting logins, checkout, APIs, assistive technologies, and niche browsers. If used, validate path compatibility and monitor **legitimate client challenge pass rates**. Never treat challenge outcomes as absolute proof of intent.

## 17. Common mistakes

| Mistake | Consequence | Best practice |
|---|---|---|
| Measuring success by dropped packets | Locks out real users silently | Track legitimate goodput, SLOs, and false blocks |
| Labeling every traffic spike DDoS | Blocks legitimate flash crowds | Check event calendars, behavior, and app metrics |
| Rate-limiting strictly by IP | Breaks NAT/CGNAT, VPN, and partner users | Use multi-key identities and tiered quotas |
| Blanket CAPTCHAs across all clients | Breaks non-browser APIs and assistive tech | Apply selective challenges with accessible alternatives |
| Only adding compute instances | Hits DB bottlenecks or runaway cloud bills | Combine caching, quotas, queues, and load shedding |
| Blocking at firewalls behind saturated links | Uplink stays congested | Coordinate ISP/edge/scrubbing upstream |
| Using CDN/WAF while origins accept direct traffic | Traffic bypasses edge defenses | Enforce origin shielding and path verification |
| Monitoring only IPv4/TCP | Misses IPv6, QUIC/UDP, and DNS | Inventory all protocols and entry points |
| Allowlisting huge unauthenticated IP ranges | Opens wide security bypasses | Authenticate sources and scope services tightly |
| Ignoring client retry behavior | Retry storms multiply load | Enforce backoff/jitter, deadlines, idempotency |
| Editing policies without checking user journeys | Alerts quiet down while checkout fails | Verify end-to-end from client to backend |
| Leaving emergency rules active indefinitely | Lingering business errors and stale exemptions | Track owners, TTLs, postmortems, and rollbacks |

## 18. Self-check questions

1. Why can a firewall report high packet drops while service availability remains terrible?
2. How do **volumetric DDoS**, **state exhaustion**, and **L7 DDoS** differ in impacted resources?
3. When an Internet link saturates ahead of the firewall, which protective layer must engage?
4. Why can per-IP rate limiting lock out multiple legitimate users sharing a NAT?
5. How do token buckets allow brief bursts, and why must both refill rate and bucket capacity be tuned carefully?
6. When can CAPTCHAs reduce availability even while blocking more bots?
7. Why do customer browsers and machine-to-machine APIs require separate policies?
8. Can autoscaling solve every DDoS attack? Name two limits.
9. Which metrics confirm checkout health genuinely improved after a WAF change?
10. Distinguish HTTP 429 from 503 and explain the role of `Retry-After`.
11. Why must origins avoid unmonitored direct-access paths bypassing the CDN/WAF?
12. Which user cohorts should be tested to catch false blocks from IPv6, CGNAT, QUIC, and challenges?
13. In the product-launch case study, what should operators verify before turning on broad geo-blocking?
14. When making temporary DDoS configuration edits, what records are required for rollback and postmortem review?

## 19. Key takeaways

**Protecting availability is not merely keeping servers alive or trimming origin requests; it means ensuring legitimate users finish critical tasks within agreed quality bounds.** DDoS can saturate bandwidth, connection tables, or application resources—each requiring distinct defenses and metrics. Upstream/Anycast/CDN/scrubbing capacity, firewalls/WAFs, caching, load balancing, and backend safeguards must work in concert.

**False blocks are also availability failures.** Per-IP rate limits, CAPTCHAs, and geo/IP reputation must account for **CGNAT, IPv6, API clients, mobile networks, accessibility needs, and valid bursts**. Anchor policies on multi-signal evidence, least privilege, tight scope, full logging, and fast rollbacks. Verify success through **legitimate goodput, transaction completion, p95/p99 latency, 429/5xx rates, false-block evidence, and recovery time**, rather than raw appliance drop counters alone.
