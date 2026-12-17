# Choosing Mitigation Actions Based on the Isolated Path Segment

## Lesson Objectives

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. The module teaches how to diagnose network failures from identifying symptoms and blast radius to inspecting DNS, IP, routing, TCP, TLS, and HTTP; and how to practice using measurement tools, logs, and packet analysis to **isolate the root cause rather than making configuration changes based on guesswork**.

After identifying **the path segment (hop/segment/layer) causing requests to fail**, the next question is not simply "which config should we change?". In a production incident, you must select an immediate **mitigation** that is sufficiently narrow, evidence-backed, approved, and reversible; then validate it and plan **root-cause remediation**. An action that turns a dashboard green by skipping TLS validation, opening a firewall to the entire Internet, or duplicating POST transactions is not a safe fix.

**Expected outcomes:** learners will be able to:

- Describe an incident in terms of **specific flow, impact scope, failing layer, timestamp, evidence source, and confidence level** rather than "flaky network."
- Distinguish **mitigation, containment, workaround, rollback, failover, remediation, recovery, and validation**; choose an order that prioritizes safety, availability, and correctness.
- Build a hop map across DNS → IP/ARP/ND → route → firewall/NAT → TCP → TLS → HTTP/gRPC → backend/dependency and pinpoint **which action actually affects the identified segment**.
- Compare mitigation options by **speed, preconditions, blast radius, security risk, data consistency, reversibility, and validation quality**.
- Choose controlled actions for wrong DNS/stale cache, asymmetric routing, MTU/PMTUD, SG/NACL, conntrack/SNAT exhaustion, unhealthy LB targets, TCP idle timeout, TLS cert/SNI, HTTP 502/503/504, retry storms, and AZ/region failures.
- Understand when **not to change configuration** even after observing a packet/error; verify capture points, clock skew, NAT tuples, response sources, and control/data planes first.
- Design **canary/ramp/rollback**, observe metrics/logs/traces/PCAPs on the exact flow, and monitor security and customer impact.
- Evaluate success via **client-observed success, latency, correctness, saturation, and negative security tests**, not just `ping`, Pod Ready, or a 200 health endpoint.
- Apply the 16-step runbook, decision matrix, falsifiable scenarios, capacity calculation exercises, and practice exercises with answer keys.

> **Principle:** Only change what has direct evidence linking it to the failing segment; prioritize **narrowing scope, minimizing harm, preserving security, and ensuring reversibility**. Clearly separate "service restored" from "root cause eliminated."

## 1. Opening Scenario: Same HTTP 504, Three Different Paths Forward

The application `checkout.example.test` returns HTTP 504 after a group of users in region A experience timeouts. Overall dashboards show API servers are still Ready with normal CPU. Three additional investigation facts emerge:

- Clients from region A complete the frontend HTTPS connection successfully, the gateway selects `checkout-v2`, and then upstream connect times out reaching a backend IP in zone B.
- Clients from region C hit the same hostname, are routed to target group `checkout-v1`, and receive HTTP 200.
- In zone B, flow logs record gateway→backend TCP/8080 connections being blocked by a new network policy; the `checkout-v2` app has no log entries for the corresponding request IDs.

**Common wrong moves:** increasing the HTTP client timeout to 60 seconds, flushing DNS cluster-wide, or restarting all gateways. These three actions **do not fix why SYN packets fail to reach the backend**, and can increase held connections, mask symptoms, and disrupt healthy user cohorts.

**Better evidence-based options, once evidence is confirmed:** reduce the weight of the failing target group or drain only the affected targets if the remaining pool has sufficient capacity, while asking the security/network owner to review the policy blocking **gateway source → backend IP:8080** and propose a narrow allow change through approval. Then validate the client path, target health, 5xx rates, latency, traffic distribution, security denials, and rollback readiness.

If you only have the evidence "gateway returns 504" without flow logs/target mapping, you cannot tell whether to remediate via DNS, routing, TLS, or adding backend capacity.

## 2. Path Map for Determining Action Scope

```mermaid
flowchart LR
  U["Users / applications"] --> D["Resolver / DNS"]
  D --> F["Frontend LB / edge"]
  F --> N["IP, routing, ACL, NAT"]
  N --> T["TCP / UDP transport"]
  T --> S["TLS / mTLS"]
  S --> H["HTTP/2, gRPC / proxy rules"]
  H --> B["Backend / dependencies"]
  M["Metrics / logs / PCAP / tracing"] -. "per-hop evidence" .-> N
  M -. "per-hop evidence" .-> S
  M -. "per-hop evidence" .-> H
```

The diagram is only a mental model. In practice, DNS, edge CDN/WAF, L4 LB, L7 reverse proxy, service mesh sidecars, NAT gateways, multiple VPCs/VNets, Kubernetes CNI, and databases may introduce additional branches and **two distinct connections** (frontend/upstream). HTTP/3/QUIC runs over UDP, so not every request uses TCP.

### 2.1. Five Questions Before Proposing a Change

1. **Which requests are failing?** Host, path/route, protocol, source client/network, request ID/trace ID, time window, and frequency.
2. **Where is it failing?** Identified by which source: DNS result, SYN/SYN-ACK, TLS alert, proxy upstream flags, or backend logs?
3. **Who is affected?** One client, one target, one subnet, node, availability zone, region, IPv4/IPv6 family, or the entire service?
4. **What can be changed narrowly?** Only a single listener/rule/target/policy entry, one zone, one deployment revision, or does it require global routing changes?
5. **How do we verify success and roll back?** Pre/post baselines, positive/negative tests, telemetry, time limits, and rollback triggers.

### 2.2. Do Not Confuse "Knowing the Hop" with "Knowing the Root Cause"

```text
Observed  : SYN from gateway to backend is dropped in subnet X.
Inferred  : Network policy or firewall in hop X is causing the drop.
Unknown   : Which specific rule and is the most recent change related?
Mitigation candidate: avoid backend/subnet X if healthy capacity remains.
Root-cause change:   security owner fixes the exact policy, after verification.
```

Isolating "subnet X" does not authorize disabling the firewall for that subnet. If all backends in X are **database primaries**, shifting traffic to another zone can break write capability or data consistency; you must understand dependencies and failure modes.

## 3. Mitigation, Remediation, and Recovery Are Different

| Concept | Question | Example | What Needs Verification |
|---|---|---|---|
| **Containment** | How to stop the failure from spreading? | Isolate a canary, throttle a retry storm under control | Healthy cohorts remain unaffected |
| **Mitigation** | How to reduce current impact quickly and safely? | Reduce traffic to unhealthy backend, shift to a verified pool | Better customer success, sufficient capacity |
| **Workaround** | Is there another temporary path? | Route a read function to a standby endpoint | Any feature or data limitations |
| **Rollback** | Revert a recent change likely causing the failure? | Return to previous LB/route/policy config version | Old config remains compatible with security/data |
| **Failover** | Shift serving to another replica/zone/region? | Global steering to a standby region | Data/identity/quota/capacity valid |
| **Remediation** | Fix the root cause so the issue does not recur? | Fix misconfigured route table or MTU mismatch | Causal evidence and long-term testing |
| **Recovery/validation** | Has the service recovered per SLO? | Synthetic + real-user success, latency, integrity | No hidden errors or regression risks |

In some cases, **rollback is the fastest mitigation**, while in others, rolling back leaves database schemas or certificate trust incompatible. Do not apply "roll back every recent change" as a mechanical rule.

### 3.1. Mitigation May Change the Path Without Fixing the Root Cause

Shifting traffic away from an AZ with a broken route can restore HTTP 200, but the broken route remains. When the AZ is reopened, the failure recurs without remediation and validation. Track the remaining open issue, owner, re-entry criteria, and workaround expiry.

### 3.2. Containment Does Not Mean Blocking All Requests

Cutting all traffic to a service may reduce load, but it creates a self-inflicted outage. Choose the **smallest scope** by tenant cohort, method, endpoint, target group, availability zone, or client region if the platform supports it and security policy permits. Do not assume per-user steering is available on an L4 LB.

### 3.3. Serving 200 with Incorrect Data Is Still an Incident

Falling back from a primary database to an out-of-sync read replica may return 200 with stale data; retrying a POST twice may record two transactions. Success requires checking **business correctness, freshness, idempotency, and authorization** alongside HTTP availability.

## 4. Evidence Quality Before Deciding

### 4.1. Certainty Scale

| Level | Example | Appropriate Action |
|---|---|---|
| **Unknown** | "Users report slowness, no timestamp/client scope." | Gather more data; only apply safe runbook-backed protections |
| **Observed** | "20% of requests to target B have upstream connect timeout; tcpdump shows SYN retransmits." | Isolate cohort, verify counterparty/return path |
| **Inferred** | "Likely a new SG blocks gateway→B port 8080." | Inspect policy/flow logs, check capture on side B |
| **Confirmed** | "Rule ID X denies the exact 5-tuple/time; target B sees no SYN; opening a narrow rule in lab resolves it." | Propose change to proper owner, canary, rollback, validation |

### 4.2. Evidence Must Include Location and Time

Record **capture point/interface/netns**, IPv4/IPv6, 5-tuple at the exact hop, NAT mapping, TCP flags, TLS leg, gateway route/selected upstream, clock uncertainty, log sampling, and health lifecycle. A client-side PCAP does not always share TCP sequence numbers with an L7 proxy's upstream leg; packet absence in a capture does not prove the packet never existed.

### 4.3. Negative Evidence Is Conditional

"No backend logs" is only useful if the actual handler would log upon receipt and the collector does not sample or drop events. "No SYN/ACK seen" must account for filters/interfaces, capture loss, offloading, NAT, and the exact time window. Do not alter firewalls or TLS trust just because one source logged nothing.

### 4.4. Event Ordering Can Be Misleading

A deploy at 09:10 and a 5xx alert at 09:15 do not prove the deploy caused the failure. Metrics have aggregation, DNS caches, circuit breaker trips, NTP skew, and log ingestion lag. Build a **UTC timeline with event semantics**, correlate request/attempt IDs, and run **a falsifying test**.

## 5. Measuring Blast Radius So the Fix Is Not Broader Than the Fault

### 5.1. Partitioning Matrix

| Dimension | Question | Example |
|---|---|---|
| Client | Who sees the error? | Only mobile ISP A, not the whole Internet |
| DNS | Which resolver/cached answer? | Only AAAA record or split-horizon view |
| Endpoint | Which VIP/hostname/port? | Public HTTPS 443 works, private ingress fails |
| Service route | Which host/path/method? | `POST /checkout` fails, `GET /catalog` works |
| Backend | Which target/Pod/revision? | `checkout-v2` in AZ-b |
| Network | Which subnet/VPC/VNet/rule? | Source subnet A→dest subnet B TCP/8080 |
| Transport | Which TCP/TLS/gRPC phase? | SYN timeout, TLS alert, HTTP 503 |
| Time | Start/end, intermittency? | Only after 60 seconds idle |
| Business | Which feature/data? | Payment write vs read-only catalog |

### 5.2. The Denominator Must Be Right

If only 1 of 10 target groups fails, aggregate `HTTP_5xx/HTTP_requests` across the whole LB may look low while the payment route is 100% broken. Measure by **affected user cohort/route/region/version**, not only system-wide totals.

### 5.3. Impact Depends on Time and Capacity

If a failing zone leaves 0 eligible targets, shifting traffic elsewhere is only safe when the destination has headroom. A mitigation that adds 2,000 RPS onto a pool rated for 1,500 RPS can widen the outage. Use an **N-1 capacity model** and watch saturation/queues.

### 5.4. Security and Integrity Incidents Have Distinct Priorities

If policy bypass, certificate compromise, data exfiltration, or unauthorized access is suspected, do not prioritize "restoring 200 to all requests" by turning off protections. Engage security/incident response owners, preserve evidence, apply controlled containment, and require negative security test verification.

## 6. Principles for Choosing Mitigation Actions

A sound mitigation generally satisfies these properties:

1. **Right segment:** Acts primarily where the fault was observed; does not alter unrelated layers.
2. **Right cohort:** Scoped to the failing flow/client/target/policy or zone.
3. **Security-safe:** Does not disable TLS verify, open `0.0.0.0/0`, or enable debug logging that leaks tokens/network-wide PCAPs.
4. **Capacity and correctness:** The alternate path handles the load, preserves auth/data semantics, and avoids duplicate writes.
5. **Reversible:** Pre-change state, change record, restore procedure, and stop triggers are known.
6. **Before/after evidence:** Baseline user SLO, target errors, and negative controls.
7. **Owned/approved:** Responsible route, DNS, PKI, LB, security, database, or application owner approves.
8. **Time-bounded:** Workarounds have expiry/review and a remediation plan.

### 6.1. Why "Changing the Fewest Variables" Matters

If you simultaneously change DNS, retry count, firewall, MTU, and TLS certificates, even if recovery happens **you will not know which change worked**. Worse, one change can mask the side effects of another (retries masking packet loss, skipping TLS verification masking an expired cert). Prefer **one hypothesis → one narrow change → re-measure**, unless incident command approves coordinated emergency actions.

### 6.2. "Do Not Change Configuration Immediately" Can Be the Right Choice

When a failure is narrowed to TCP connectivity, but you do not yet know whether SYN drops on the forward or return path, broad routing changes carry high risk. Continue narrowing via read-only flow logs, targeted two-sided PCAPs, and conntrack metrics; only apply pre-established defensive mitigations like SLO-threshold load shedding if exceeding capacity.

## 7. Guidance Matrix by Failing Path Segment

The table below is **not a list of commands to run unconditionally**. Each measure is a *candidate* requiring an owner, preconditions, approval, and verification. When signals are insufficient, the task is to raise evidence quality.

| Isolated Segment | Distinguishing Evidence | Narrow Mitigation Candidates | Avoid Doing |
|---|---|---|---|
| **Wrong DNS authoritative record** | Authoritative query returns A/AAAA/CNAME differing from desired endpoint | Restore verified record/weight version through DNS owner | Flushing DNS cache on all machines, changing the whole domain |
| **Stale DNS resolver/cached answer** | Authoritative is right, but a resolver/client has a different answer with remaining TTL | Steer affected client subset to a valid backup endpoint; handle resolver/cache per policy | Treating TTL changes as instant failover |
| **L2/ARP/IPv6 ND** | Host cannot resolve next-hop MAC on VLAN/link; ARP/NS packets get no NA/response | Shift traffic off the single host/link if a redundant path is safe; fix binding/port after verification | Clearing ARP subnet-wide or changing gateway by guesswork |
| **IP/prefix/source selection** | Wrong source IP, prefix/route mismatch, IPv4 works while IPv6 fails | Select confirmed endpoint/IP family for only the affected cohort, with rollback | Disabling IPv6 fleet-wide |
| **Routing/return path** | SYN reaches destination, SYN-ACK does not return on flow, route/flow telemetry shows block | Use healthy alternative path/target if ready; fix exact route through network owner | Overwriting cluster default routes, bypassing firewalls |
| **MTU/PMTUD** | Small payloads OK, large TLS/HTTP stalls, ICMP PTB blocked or dropped due to MTU | Shift traffic away from failing path; fix PMTU/ICMP PTB handling in scope | Setting MTU 1200 across all hosts without testing |
| **SG/NSG/NACL/NetworkPolicy** | Deny matches exact 5-tuple, rule owner, and response source | Add narrow allow for exact source/destination/protocol/port/policy | Opening `0.0.0.0/0` or disabling policies |
| **NAT/SNAT port/conntrack exhaustion** | Utilization/alloc failures, drops/tuple mapping at NAT, high new connection rate | Reduce connection churn or distribute egress across approved capacity/paths | Flushing conntrack, setting unlimited retries |
| **TCP connect timeout** | SYN retries, no SYN-ACK, failure scoped by target/zone | Drain failing target, choose another healthy path/capacity | Only increasing timeouts |
| **TCP idle RST / stale pool** | First call after idle fails, reused socket resets, fresh call OK | Reduce reuse lifetime / align idle policy for one cohort, bounded safe retry | Restarting all proxies |
| **TLS/SNI/trust** | TLS alert, cert SAN/chain/version/expiry mismatch on exact leg | Roll back cert/config revision or route to verified valid identity | `curl -k`/trust-all, disabling mTLS |
| **L7 route/Host/path** | Gateway matches wrong listener/rule/target; other backends return 200 | Roll back exact rule, reduce traffic to wrong pool | Changing DNS/SG when frontend already returns 404 |
| **LB target health** | HTTP probe/port/matcher mismatch, target not eligible | Restore health contract or drain target with evidence | Accepting all 4xx as healthy |
| **Backend overload / retry storm** | High queue/concurrency/CPU/timeouts/retry rate | Controlled rate limiting, load shedding, circuit breaker; scale if quota allows | Multiplying retries/wrong backoff, pushing load to under-provisioned pool |
| **AZ/Region loss** | Health + traffic/packet + capacity per zone/region | Prepared and tested zonal shift/failover | Shifting all traffic before verifying data/capacity |

### 7.1. Reading the Matrix as a "Discriminating Test" Model

A candidate is only reasonable if it explains **at least one positive piece of evidence** (what proves the failing segment) and **one controlled negative piece of evidence** (what observation falsifies the hypothesis). For example, if the issue is client DNS cache, forcing the right VIP via `curl --resolve` in an authorized test succeeds while default DNS fails. If forcing the VIP also hits TCP timeout, you must investigate another path.

### 7.2. Do Not Shift Risk from Availability to Security

Reviewing policies or certificates is standard investigation. Disabling authentication, disabling WAF, or disabling mTLS/hostname validation just to get "HTTP 200" can make the incident **far more severe**. The security owner must validate tradeoffs, even choosing degraded functionality or deny-by-default during recovery.

## 8. Choosing Mitigation When the Failing Segment Is DNS

### 8.1. Separating DNS Layers

```text
Application hostname
 -> application/JVM/OS/cache
 -> recursive resolver/split-horizon view
 -> authoritative DNS zones (A/AAAA/CNAME)
 -> actual destination IP / CDN / LB
```

Inspect each layer; never treat a single `dig +short` from a laptop as the answer seen by a Java Pod with custom DNS, `ndots`, search domains, or a remote proxy. DNS can return different answers due to geolocation/latency routing, IPv4/IPv6, private hosted zones, load balancing, and TTL.

### 8.2. Wrong Authoritative vs. Correct Recursive / Stale Cache: How to Distinguish

| Observation | Likely Fault Scope | More Reasonable Action |
|---|---|---|
| Authoritative record points to deleted endpoint IP | Desired DNS source is wrong | DNS owner rolls back verified record/traffic policy |
| New authoritative is right, recursor holds old record within TTL | Resolver/client cache | Wait out TTL or route a cohort via an authorized alternate endpoint |
| Only IPv6 AAAA leads to broken path | IPv6 frontend/routing/SNI | Fix IPv6 path or selectively shift IPv6 clients per approved strategy |
| Only internal names fail | Split DNS/search/ndots/resolver policy | Fix exact private zone/search policy; do not alter public DNS |
| DNSSEC validation fails on one resolver | Chain/signatures/clock issues | DNSSEC/DNS owner checks trust/keys/validity; do not disable validation fleet-wide |

### 8.3. Lowering TTL Does Not Instantly Switch Users

- Lowering authoritative TTL **after** caches already hold the old TTL does not evict cached records from recursors immediately.
- Applications may retain DNS answers or pooled TCP connections longer than the TTL.
- DNS-based multi-region failover has an RTO governed by health detection, cache behavior, reconnects, and backend readiness.
- `NXDOMAIN`/negative responses use negative caching, which differs from positive caching.
- A CNAME chain has independent TTLs per record; updating one CNAME does not guarantee all layers refresh simultaneously.

**Mitigation candidate:** keep the old endpoint running in parallel during the cache expiry window if safe; use prepared L7/global steering, or roll back the source DNS to a verified record. Do not tear down the old endpoint immediately upon updating DNS while existing connections remain.

### 8.4. Read-Only Checks

```bash
# Documentation hostnames; only query authorized environments.
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +trace api.example.test

# Test a known VIP while preserving SNI/Host for HTTPS:
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/health
```

`dig +trace` generates queries to multiple authoritative servers and may be restricted by network policy; do not use it if unauthorized. `--resolve` bypasses DNS for the test probe and **does not prove production DNS is fixed**. Avoid synthetic tests against endpoints with real side effects.

### 8.5. Rollback Conditions

If, after a DNS policy/canary change, resolution failures, TLS hostname mismatches, stale endpoint connections, or 5xx rates in other cohorts increase, halt the rollout or roll back per plan. Verify DNS across **multiple resolvers/client locations**, both A/AAAA records, and negative tests (hostnames outside the zone remain unchanged).

## 9. Choosing Mitigation at IP, Subnet, L2, and PMTUD

### 9.1. IP, Prefix, Gateway, and Source Address Selection

A host with multiple NICs/VLANs/VPC routes may pick an unsuitable source address or gateway. If packets exit the wrong interface or replies are dropped by a firewall, changing HTTP timeouts will not help. Inspect:

```bash
# Read-only on the proper Linux host/netns.
ip -br address
ip route show
ip -6 route show
ip rule show
ip route get 203.0.113.20
ip -6 route get 2001:db8::20
ip neigh show
```

`ip route get` computes results from current host routing state and **does not prove every packet from a process uses that route**, especially with marks, namespaces, VRFs, policy routing, tunnels, or time-varying state.

**Mitigation candidate:** move one cohort to a known-working interface/target/IP or roll back a newly added rule/source policy in a narrow scope, after recording the intended egress path. Do not change the host-wide default gateway when only one namespace or route is broken.

### 9.2. ARP and IPv6 Neighbor Discovery

Failing to resolve the next-hop MAC on a VLAN, incomplete/stale ARP, or IPv6 ND failures can prevent traffic from leaving L2 as expected. However, in a cloud VPC, ARP/ND is virtualized and you cannot infer physical switch state from an ARP table alone.

**Action:** if an interface/attachment is broken, move workloads/traffic to a node/segment with verified connectivity; the network owner handles binding/neighbor routes. Do not send gratuitous ARP or flush the entire neighbor table just to "test."

### 9.3. PMTU Blackhole and TCP Segmentation

**Typical symptoms:** TCP SYN and small TLS ClientHello succeed; large TLS certificates/HTTP bodies stall, large segments retransmit, and ICMP Fragmentation Needed or ICMPv6 Packet Too Big is blocked. Do not claim every stalled TLS connection is MTU; it can be proxy/TLS behavior or congestion.

Controlled test:

```bash
# Linux: substitute an authorized target address; ping may be blocked.
tracepath 203.0.113.20
tracepath6 2001:db8::20

# Results depend on OS, ICMP firewalling, and actual path.
```

If MTU is proven to be the fault, mitigation candidates are shifting traffic away from the broken tunnel, fixing ICMP PTB/PMTUD handling per policy, or adjusting MTU/MSS **on the exact tunnel/interface** via the owner. Do not lower MTU across all interfaces; that increases overhead, lowers throughput, or breaks other overlays.

### 9.4. Dual Stack Requires Testing Both Paths

`curl -4` and `curl -6` from the client help separate IPv4/IPv6, though many apps use Happy Eyeballs/fallback, DNS proxies, or explicit proxies so behavior may differ. If only the IPv6 path fails, a narrow mitigation addresses the IPv6 listener/route/AAAA target rather than disabling IPv6 on every node.

## 10. Choosing Mitigation at Routing, Firewall, and Return Path

### 10.1. Even After Locating the Hop, Distinguish Forward and Return

```text
Client A           Firewall/route          Backend B
  SYN    ------------------------------->  SYN received?
  SYN/ACK <--------------------------------  reply leaves B?
  ACK    ------------------------------->  connection established?
```

- If A shows SYN retransmits and B does **not** see SYN in the proper netns/interface, check forward path/NAT/firewall between them.
- If B sees SYN and sends SYN-ACK, but A does not receive it, check **return route, security state, NACL egress, and asymmetric routing**.
- If B sends an explicit TCP RST, check the listener/port/process or reset policy; do not call it a silent packet drop.
- If TCP succeeds but a TLS alert occurs, do not adjust routing as the primary hypothesis.

### 10.2. Firewall Rules: Scope by Tuple, Direction, and Identity

| Policy | Common Characteristics | Watch Out For |
|---|---|---|
| AWS Security Group | Stateful per flow, tied to ENI/SG association | LB source/preserved client IP, direction, SG references |
| AWS NACL | Stateless subnet ACL | Ingress/egress + ephemeral return ports |
| Azure NSG | Stateful flow semantics | Effective rules, ASGs/service tags, UDR/other firewalls |
| GCP VPC firewall | Rules/policies per firewall product | Tags, service accounts, hierarchical policies, priority |
| Kubernetes NetworkPolicy | Depends on CNI enforcement, Pod selectors/namespace | Ingress+egress, DNS/health probes, policies are additive |
| WAF/L7 authorization | Evaluates HTTP/request fields, identity | HTTP 403/429 is not a TCP packet drop |

Attributes vary by cloud/product; read the **effective policy at the exact hop**. Do not edit all network policies at once, open all-ports/all-sources, or disable WAF to raise success metrics.

### 10.3. Route/BGP Changes Have a High Blast Radius

A new BGP prefix, route table override, or UDR can affect many services and create asymmetric returns, traffic tromboning, DNS path shifts, or security bypasses. If a route change is needed, require the network owner to specify advertised prefixes, next hop, VRF/route priority, expected return path, blast radius, and rollback.

**Immediate mitigation** can be draining a single failing target/zone path if the system already has a healthy alternative; change global routes only after confirming root cause and risk.

### 10.4. Read-Only Evidence

```bash
ip route get 203.0.113.20
ip -6 route get 2001:db8::20
ss -tn
ss -s

# A packet capture authorized by the owner:
tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 203.0.113.20 and tcp port 8443'
```

`tcpdump` captures live traffic data; even though it does not modify routes, it requires authorization and privacy controls. Managed LBs may not permit packet capture; use flow/access logs at the right points. `ss` is a point-in-time snapshot and does not replace retroactive packet history.

### 10.5. Evidence Confirming the Right Segment Was Fixed

After mitigation/fix, target B must observe the SYN, send SYN-ACK, and the client must complete handshake, TLS, and HTTP; flow deny counters for the old rule must stop incrementing for **authorized flows**, while **unauthorized flows remain blocked**. A passing `ping` does not confirm a TCP/8443 policy fix.

## 11. Choosing Mitigation When NAT, Conntrack, or Ports Are Exhausted

### 11.1. Commonly Observed Symptoms

- Only a subset of outbound hosts/subnets hit TCP connect timeouts when **new connections per second** are high.
- The NAT gateway/egress proxy shows port allocation failures, conntrack table saturation/drops, TCP resets, or ephemeral port exhaustion (per product telemetry).
- Reusing long-lived connections succeeds more often than opening new sockets.
- Flow logs show translation tuple failures or one NAT IP approaching a specific limit.

Do not assume every connect timeout is NAT exhaustion; down upstream backends, firewall denies, and routing loss share the same symptom.

### 11.2. Mitigation Candidates

- **Reduce connection churn:** maintain sensible HTTP keepalive/pooling in the app/proxy to cut bursty new connections once the bottleneck is proven.
- **Bound retries/concurrency** using quotas/budgets, and shed load when the system lacks capacity.
- **Spread egress capacity** across pre-designed NAT gateways/pools/IPs after verifying routing/ACL/return paths.
- **Optimize target fanout:** avoid thousands of short TCP connections to a single (destination IP, port) creating SNAT pressure.
- **Scale upstream/egress** if valid cloud quotas and capacity exist, accounting for per-destination SNAT behavior.

These choices affect app throughput/reliability and require a performance owner and traffic plan. Increasing pooling should not leave idle sockets unbounded; scaling NAT without updating effective subnet routes may **fail to reduce load**.

### 11.3. Dangerous Actions

Do not run `conntrack -F` to flush node/firewall state in production; it tears down valid connections and destroys evidence. Do not arbitrarily raise kernel port ranges or `conntrack_max`, as this can shift the bottleneck to memory/CPU or upstream NAT. Do not increase retry counts when ports are already exhausted.

### 11.4. Layered Verification

Track NAT allocated/failed ports, conntrack occupancy, socket churn, retransmissions, connection success, and user 5xx/p99 over the same time window. If allocation failures drop while HTTP 503 rises, the mitigation has not succeeded in user outcomes.

## 12. Choosing Mitigation at TCP, Idle Timeout, and Transport

### 12.1. Connect Timeout Differs from Request Read Timeout

- `Connect timeout` involves connection establishment; check SYN/SYN-ACK, listener, route, port, and NAT.
- `TLS handshake timeout` requires TCP already established; check SNI/cert/mTLS/TLS alerts.
- `Read/response timeout` may be slow backend processing, HTTP/2 queueing, stalled TLS application data, or packet loss/retransmissions.
- `Idle reset` after inactivity may come from LB/NAT/proxy timeout mismatches with the client pool.
- `Retransmission` alone does not prove which hop failed; offloading, packet drops, and reordering can produce artifacts.

### 12.2. Narrow Candidates for Stale Pooled Connections

If the **first request after idle** fails, fresh connections succeed, and proxy connection close/FIN/RST aligns with the timeline, consider coordinating client pool max-idle/lifetime with server/proxy idle timeouts via the owner. Retry **only safe/idempotent requests**, with bounded attempts and jitter—never replay POST blindly.

If fresh TCP SYNs also time out or the backend socket listener is not serving, tuning pool eviction does **not** touch the root cause.

### 12.3. Congestion, Loss, and Bufferbloat

When RTT spikes, queue drops/retransmissions and saturation appear on an interface/zone, prioritize burst reduction, selective rate limiting, capacity-tested traffic steering, or capacity upgrades/QoS tuning via the network owner. Do not change TCP congestion control sysctls fleet-wide or try to disable retransmission (TCP has no "turn off to go faster" option) as a knee-jerk reaction.

### 12.4. Cross-Layer Timeouts Must Have a Budget

```text
Client outer deadline             = 3000 ms
Gateway per-try upstream timeout  = 2500 ms
Backend typical p99               = 1800 ms
Worst-case retry/backoff/queue    = must fit within remaining budget
```

If the gateway retries twice at 2,500 ms each while the client only waits 3,000 ms, backend work can continue **past the caller deadline**, causing load or duplicate side effects. Adjust timeouts only after analyzing capacity, cancellation, and retry budgets; setting everything to 60 seconds holds resources far longer.

### 12.5. Transport Health Must Be Measured Bidirectionally

A one-sided ACK does not prove the application processed or committed anything. After mitigation, correlate TCP handshake/RTT/reset/retransmission **with** HTTP/gRPC success, latency, and business correctness. Do not declare a fix just because `ESTABLISHED` counts rise while request timeouts persist.

## 13. Choosing Mitigation When TLS/mTLS or Certificates Fail

### 13.1. Identify the Leg and Owner

```text
Client --TLS #1--> Edge LB / API Gateway
Edge --TLS #2--> Java service (if configured)
Java --TLS #3--> Inventory backend
Mesh sidecar --mTLS #4--> Peer mesh proxy (if present)
```

Do not replace the frontend certificate when `SSLHandshakeException` actually occurs on the Java outbound leg. With an mTLS mesh, Envoy/sidecars may terminate TLS so Java logs no SSL exception; check proxy TLS logs and secret metadata.

### 13.2. Observe the Cause Before Acting

| Evidence | Mitigation Candidate | Warning |
|---|---|---|
| New cert missing SAN/chain; previous revision valid and unexpired | Roll back exact cert binding or apply verified cert revision | Do not roll back if old cert is compromised/expired |
| Expired cert on one backend target | Drain failing target from pool if capacity suffices; rotate cert via PKI owner | Never disable validation or bypass cert checks |
| SNI does not match upstream virtual host | Restore hostname/SNI mapping on the exact leg | Do not alter all vhosts or default TLS |
| mTLS identity/trust bundle divergence | Narrow rollback of trust rollout or fix SDS/CA rotation | Do not downgrade mTLS to plaintext |
| TLS version/cipher mismatch | Use supported compatible endpoint/approved config | Do not enable legacy insecure ciphers fleet-wide |
| OCSP/CRL/trust validation issue | PKI owner verifies chain/revocation/connectivity | Do not disable revocation/security checks indefinitely |

### 13.3. Scoped Observation Commands

```bash
openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null

curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/health
```

`openssl s_client` with `-verify_return_error`/`-verify_hostname` helps surface chain/hostname problems against the tool's trust store; success against the OS trust store **does not guarantee** Java/JVM/custom CAs succeed. Never use `-k`/`--insecure` as validation of success.

### 13.4. TLS Recovery Requires Negative Security Tests

Beyond positive 200 requests, test in an authorized synthetic environment to verify wrong hostnames are still rejected, clients without mTLS identity are denied, and certificate trust policy did not widen beyond intent. If a fix restores HTTP while breaking authentication, **roll back immediately per security guardrails**.

## 14. Choosing Mitigation When HTTP, gRPC, Proxy, or Routes Fail

### 14.1. Distinguish Which Component Returned the Status

| Symptom | What to Verify | Candidate Action |
|---|---|---|
| Frontend HTTP 404, backend sees no request | L7 Host/path/default rule and rewrite | Restore exact listener/route rule in scope |
| Proxy 502 with upstream reset/TLS error | Selected backend/target, TCP RST direction, upstream TLS | Drain failing target / roll back backend settings |
| Proxy 503 no eligible backend | Health of actual target group, capacity | Reroute to verified healthy pool / restore health contract |
| Proxy 504 upstream timeout | Connect vs response wait, deadline, selected target | Remove broken path or reduce overload; check budget before raising timeout |
| Backend 503 overload | Queue/concurrency/CPU/saturation, retry rate | Shed load/rate-limit, scale/prewarm if capacity allows |
| HTTP 200, `grpc-status=14` | gRPC trailers, backend health, protocol/ALPN | Diagnose gRPC unavailable; do not claim success |
| HTTP 429 | Who enforced limit: WAF/gateway/app? quota/tenant? | Adjust rate policy narrowly per owner or reduce upstream pressure |

**Note:** HTTP status codes alone do not identify the failing layer; `503` can originate from an LB, gateway, or application. Check `upstream_status`, response flags, selected upstream, request ID, and per-hop logs.

### 14.2. HTTP/2 and gRPC Reuse Connections

One HTTP/2 connection can carry many streams, and a gRPC stream can be long-lived. Shifting LB route weights **does not force existing streams to switch backends immediately**; request/connection metrics may skew temporarily. If using connection draining, check graceful GOAWAY, server deadlines, retries, and cancellation behavior per proxy implementation.

### 14.3. Route Rollback Must Preserve Authorization and Traffic Isolation

Rolling back a misconfigured API gateway `Host/path` rule can be a solid mitigation if the previous version is still valid. However, the old route might send traffic to a backend lacking new policies or expose wrong tenant routing. Before rolling back, verify authn/authz, WAF policies, backend API compatibility, and route match precedence.

### 14.4. Response Compression/Size Is Not Always a Simple Network Error

If request headers succeed but large response bodies consistently time out, check backend streaming/backpressure, L7 proxy max body/idle limits, response buffering, PMTUD, and client read deadlines. Only reduce payload size or compression when business impact is acceptable; do not alter global MTU without PMTUD evidence.

### 14.5. HTTP Rollback Does Not Fix Broken DNS or Routing

If clients cannot connect to the VIP because DNS returns an old IP, rolling back backend application routes generally has no effect. Identify **the path the request actually traversed**: a mitigation only has a chance to help if it acts on the active control or data path.

## 15. Load Balancers, Health Checks, and Zonal Traffic Shifting

### 15.1. Healthy Does Not Mean Business Logic Works

An LB TCP health check only checks connect; an HTTP health check may hit `/ready` returning 200 while main API calls to the DB time out. Conversely, a target can be marked Unhealthy because of probe Host/path/port mismatches or blocked probe sources even when business APIs return 200.

**Do not** configure LB matchers to accept all 4xx codes or disable health checks just to get green status; that can keep truly unavailable targets in the pool and increase errors.

### 15.2. Isolating a Failing Target Is Mitigation, Not Always Remediation

If only one backend target shows TCP resets after a deployment, you can reduce its weight or drain/deregister it **if the pool has sufficient capacity and no data locality constraint**. Check `registering/healthy/unhealthy/draining` states and LB connection behavior.

**Conditions:** all requests can be served by other targets, sticky sessions/gRPC streams are handled, data remains consistent, and the target does not hold non-replicable state. If the target is a leader/primary, draining it can break writes.

### 15.3. Zonal Failover: Calculate N-1 Before Shifting

Suppose three zones each handle 1,000 RPS normally, totaling 3,000 RPS. If one zone fails and demand stays constant, the two remaining zones must handle 1,500 RPS/zone, a **50%** increase. If sustainable capacity per SLO is only 1,200 RPS/zone, total capacity drops to **2,400 RPS**, leaving a 600 RPS deficit (20% of demand).

**Lesson:** shifting traffic out of a failing AZ may be routable yet still spike p99/5xx due to insufficient capacity. Mitigation must pair with rate limiting/queue control or verified scale-out, not merely flipping a zone switch.

### 15.4. Cross-Zone Balancing Depends on the Product

LB nodes in zone A may or may not be permitted to pick backends in zone B depending on product/SKU/configuration. Frontend zone metrics differ from backend zone metrics. If local-zone targets are unhealthy and cross-zone balancing is disabled, a high regional `HealthyTargetCount` **does not guarantee** all LB nodes have eligible targets.

### 15.5. Draining and Restart Behavior

Deregistering a target or deploying an older version does not terminate in-flight connections immediately. A long-lived gRPC stream may continue receiving requests on the old connection; killing a Pod before the drain timeout can trigger RST/502. Verify connection draining/deregistration delay, readiness/startup, graceful shutdown, and client retries.

### 15.6. Multi-Region Failover Requires Business Readiness

A standby region returning HTTPS 200 on `/health` whose database replica is not promoted, whose auth/secret trust is out of sync, or whose regional quota is small is **not ready for production writes**. RTO does not equal DNS TTL; resolver/app caches and existing connections may continue hitting the old region.

## 16. Kubernetes, Service Mesh, and Cloud Networking

### 16.1. Pod Ready, Service, and LB/EndpointSlice Are Three Separate Layers

```text
Client -> Cloud LB -> Ingress/Gateway -> Service
                                     -> EndpointSlice / Pod IP
                                     -> sidecar / app listener
```

A Pod Ready status does not prove the LB target is registered or Cloud NetworkPolicy permits traffic; a healthy EndpointSlice does not prove service mesh EDS has updated. Distinguish **desired state**, **controller observed state**, **proxy active config**, and **request outcome**.

### 16.2. Purposeful Read-Only Inspections

```bash
# Read-only: substitute the namespace/service confirmed by the owner.
kubectl -n shop get service checkout -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
```

`kubectl get events` sorting support depends on the API and retention window; absence of events does not prove absence of errors. Avoid using `kubectl delete pod` or scaling deployments as a first diagnostic step.

### 16.3. Stale xDS Differs from Data Plane Down

In Istio/Envoy or similar meshes, when the control plane is unavailable, proxies can keep last-known-good LDS/RDS/CDS/EDS and continue serving existing traffic. A new routing policy will not reach proxies and will not take effect even while HTTP 200 continues. Mitigation may be **keeping the stable running config and halting rollouts** rather than restarting all sidecars, because newly started proxies need xDS bootstrap.

### 16.4. Envoy SYNCED Does Not Prove Backends Are Healthy

A proxy showing `SYNCED` for LDS/RDS/CDS/EDS can still select a backend with a broken TCP listener, CNI drop, mTLS trust mismatch, or application 500. If RDS is NACKed, old config may stay active; inspect NACK details and active routes. Do not scale the control plane just because backends return 503.

### 16.5. Ambient Mesh Does Not Use the Default Sidecar Path

Workloads in ambient mode may traverse ztunnel/waypoint proxies instead of an `istio-proxy` container. Diagnosis and rollback/traffic-shift selection must target the **actual component serving the flow**, rather than assuming every Pod has a sidecar. For Linkerd/Consul/other meshes, APIs and semantics differ from Istio; do not apply `istioctl` assumptions universally.

### 16.6. CNI/kube-proxy/eBPF and NetworkPolicy

If traffic drops between Pod A and Pod B, check Pod IP/netns, Service translation, eBPF CNI flow/drop telemetry, ingress/egress NetworkPolicies, and SNAT rules. Adjust selectors/namespaces/network policies **narrowly** after confirmation; do not disable CNI policies cluster-wide to fix one Pod.

### 16.7. Cloud Infrastructure Requires Exact Scope Checks

AWS SG/NACL/VPC route tables/NAT Gateways, GCP VPC firewalls/routes/NEGs, and Azure NSG/UDR/Load Balancers have different semantics. A rule fixed in one region/subscription does not automatically apply elsewhere; verify resource IDs, account/project, effective routes, zones, and owners. Do not guess cloud defaults for cross-zone balancing, client-IP preservation, or fail-open behavior.

## 17. Rate Limiting, Load Shedding, Circuit Breakers, and Retry Budgets

### 17.1. Shedding Load Is an Active Mitigation

When a service is overloaded or NAT/conntrack/DB pools saturate, controlled rejection of part of the traffic is usually better than letting all requests stall until deadlines expire. Options include:

- **Cohort/route/tenant rate limiting** with approved quotas.
- **Concurrency limits** to curb concurrent in-flight calls and queue growth.
- **Circuit breakers** for confirmed failing downstreams, with sensible half-open probe cadences.
- **Backpressure/load shedding** returning `429`/`503` or appropriate gRPC statuses so clients respect retry budgets.
- **Retry budgets, exponential backoff, and jitter** for transient faults, bounded by outer deadlines and operation idempotency.

These actions **intentionally drop or reject a fraction of requests** to protect availability and correctness for the rest. Define priority-based SLOs and customer communication if functionality is impacted.

### 17.2. Avoiding Retry Storms

```text
Original user requests:   1000/s
Client 2 extra retries:   up to 3000 attempts/s
Gateway 2 extra retries:  up to 9000 backend attempts/s
```

This multiplication assumes **up to 3 attempts per layer** and every attempt failing before retry, illustrating an upper bound. Real backoff or circuit limits may lower it. Increasing retries at both client and gateway amplifies the original failure, especially under backend saturation or NAT port exhaustion.

### 17.3. POSTs and Side Effects

A POST may have committed on the backend even though the caller timed out. Retrying without an idempotency contract can cause duplicate transactions despite a final HTTP 200. If shifting load or enabling retries, verify **idempotency keys**, deduplication/transaction semantics, and auditing with the application owner. Never treat "request failed at caller" as proof the backend did not process it.

### 17.4. Rate Limiting Does Not Fix Underlying Loss

If a link drops packets due to MTU, cutting traffic by 50% may reduce timeouts without fixing the PMTUD blackhole. Record this as **mitigation**, open a remediation issue with an owner and exit criteria, and do not close the root-cause incident merely because load shedding lowered 5xx counts.

### 17.5. Verification Patterns

| Action | Positive | Negative / Guardrail |
|---|---|---|
| Add concurrency limit | p99 and backend queues drop | High-priority users are not wrongly denied |
| Circuit-break pool B | Fewer hangs, valid fallback responses | Writes are not routed to stale replicas |
| Bounded GET retry | Higher client success on transient resets | Retry attempts and extra load stay within budget |
| Shift traffic off AZ-b | Clients stop hitting broken targets | AZ-a/c do not overload; data consistency holds |
| Rate-limit expensive route | System-wide latency drops | Login/critical operations outside scope remain unaffected |

## 18. Selecting Options via Risk/Benefit Instead of Trial-and-Error Config Changes

### 18.1. Sample Decision Table

An incident isolates a failing path **only to `checkout-v2` in zone B**. Three candidates exist:

| Option | Hits Exact Fault? | Blast Radius | Reversibility | Side Risks | Preliminary Decision |
|---|---|---|---|---|---|
| Reduce v2/zone B weight if capacity remains | High, avoids failing path | One target group/zone | High if weight policy is versioned | Overloading healthy pool, sticky clients | Prefer *after* precheck |
| Narrow SG allow gateway→B:8080 | High if deny rule confirmed | One tuple/policy set | High with versioned config | Security policy, traffic reentry | Root fix via security owner |
| Raise all HTTP timeouts 3s→60s | Low, does not fix SYN drop | Fleet-wide | Reversible, but increases load | Worker/socket exhaustion | Do not prioritize |
| Disable mTLS/SG to test | No evidence | Broad | High risk | Security bypass | Unacceptable |

The table does not confer change authority on its own. If target group v2 exclusively holds new data/features incompatible with v1, shifting to v1 may be **invalid**; ask the app owner to verify API/data compatibility.

### 18.2. Weighted Scoring Matrix for Discussion

A transparent scoring model can frame discussion, for example:

```text
Score = 0.25 * EvidenceFit
      + 0.20 * ExpectedImpactReduction
      + 0.20 * Reversibility
      + 0.15 * ScopeContainment
      + 0.10 * OperationalReadiness
      + 0.10 * VerificationQuality
```

Hypothetical axes on a 1–5 scale with illustrative weights summing to 1; scoring **never overrides** security/data safety gates or approvals. An option scoring high that violates compliance or authorization must be rejected, not "compensated" by fast deployment.

### 18.3. Pre-Change Hard Gates

- Confirmed **owner** and change authority.
- Artifact capturing **current/desired state**, rollback, and reversibility.
- No violation of security guardrails or data integrity.
- Verified **capacity** in the destination pool/zone/region.
- Defined target cohort and active monitoring during execution.
- Agreed **stop/rollback conditions**.
- Pre-change baseline evidence so effects are measurable rather than "feels faster."

### 18.4. When to Choose Failover Over Immediate Repair

If the physical root cause takes hours to repair (e.g., an AZ path outage) and a **verified** standby zone/region exists, failover may cut customer impact faster. If the standby path lacks verified data, identity, or capacity readiness, blind failover creates a bigger outage; prefer safe degradation or containment with the owner.

## 19. Controlled Mitigation Rollout Workflow

### 19.1. Six Stages

```mermaid
flowchart TD
  A["1. Isolate evidence<br/>exact flow/hop"] --> B["2. Evaluate options<br/>security + data + capacity"]
  B --> C{"Owner/approval,<br/>rollback & metrics ready?"}
  C -->|No| D["Hold state, gather more evidence<br/>or use safe runbook"]
  C -->|Yes| E["3. Save baseline & snapshot<br/>define pass/fail"]
  E --> F["4. Narrow canary, one variable<br/>cohort/control split"]
  F --> G{"5. Guardrails pass?"}
  G -->|No| H["Rollback/halt rollout<br/>re-measure & analyze"]
  G -->|Yes| I["Ramp per approved steps<br/>observe full window"]
  I --> J["6. End-to-end validation<br/>& remediation plan"]
```

### 19.2. Phase 1 — Evidence Pinning the Cause/Segment

Record the exact request/flow/timestamp, affected cohort, alternative hypotheses, and a falsifying check. Snapshot effective route/rule/backend/certificate/health states before canarying. Never act solely on an aggregated dashboard lacking a denominator.

### 19.3. Phase 2 — Test in the Smallest Scope

A canary can be a single Pod/target, an LB rule on a test host, a tiny traffic percentage via existing weighted routing, or a staging setup with matching topology. Do not assume "1% of clients" is possible where weighted routing does not exist. If production testing touches write paths, use only approved synthetic accounts and idempotent operations.

### 19.4. Phase 3 — Monitored Ramp

For example, an approved ramp might be 1% → 5% → 25% → 50% → 100%, **not a default cadence**. Each step requires sufficient traffic volume and time to expose failures (especially after idle TTL/conntrack expiry or DNS caches). If user impact is urgent, incident command may use a different policy-backed strategy, without trading away security or data consistency.

### 19.5. Phase 4 — Rollback on Predefined Triggers

Rollback applies not only when 5xx increases, but also when p99 breaches thresholds, saturation exceeds headroom, negative security tests fail, data integrity drifts, retry rates surge, or clients in other regions are impacted. Rollbacks can take time due to DNS TTL, deployment draining, and existing TCP connections—verify actual post-rollback state instead of assuming instant effect.

### 19.6. Phase 5 — Preserve Evidence and Hand Off to Owner

Record the change ID, authorizer, timestamp, config diff, cohort, experiment result, observed secondary effects, and rollback state. If mitigation resolves symptoms while the root cause persists, open an action item with a deadline, owner, and **workaround removal criteria**.

## 20. Verifying That the Action Actually Reduced Impact

### 20.1. Do Not Rely on a Single Health Endpoint

`GET /ready → 200` can bypass auth, upstream dependencies, and the failing code path. `kubectl get pods Ready` does not prove the cloud LB registered the target; a TCP handshake does not prove TLS/HTTP; and HTTP/2 status 200 does not prove gRPC success when `grpc-status≠0`.

### 20.2. Positive Tests on the Exact Affected Flow

- Test from the **failing client network/zone/IP family**, not only an operator's bastion.
- Preserve Host/path/method/headers/identity (using synthetic identities) and SNI/TLS verification.
- Compare error rate/p50/p95/p99, timeout/connection resets, request completion, gRPC trailers, and application business correctness.
- If traffic shifting was used, confirm the **actual selected target/zone/region** in access logs/traces, not just desired DNS state.
- For LB health, verify target registration → healthy eligible → selected in real requests.
- For NAT/conntrack, check allocation failures, success, and connection churn **after an appropriate duration**.

### 20.3. Negative Tests Protecting Security and Correctness

- Invalid TLS certificates/hostnames/trust remain rejected (do not store secrets).
- Unauthenticated/unauthorized requests remain denied per policy.
- Out-of-scope routes/tenants do not receive misrouted traffic.
- Unhealthy backends receive no traffic beyond verified fail-open behavior.
- Read-only fallbacks reject writes when data is stale or replicas are unpromoted.
- Idempotency prevents duplicate side effects on retry.
- No new errors appear in neighboring routes, regions, or the IPv6 family.

### 20.4. Before/After Requires Matching Denominators and Control Groups

```text
Before canary: cohort A (affected)  1000 requests, 300 failures = 30%
After canary:  cohort A (affected)  1000 requests,  20 failures =  2%
Control group: cohort B (healthy)   1000 requests,   5 failures =  0.5%
```

These are illustrative numbers. Cohort A's error rate dropped 28 percentage points, which **does not prove absolute causality** if traffic mix, deployments, or upstream incidents changed concurrently. Include timestamps, exact rule/version, confidence, and control groups; avoid cherry-picking a "good-looking" window.

### 20.5. Regressions Can Appear After a Delay

DNS TTL/negative caching, conntrack timeouts, connection pool idle expiration, target draining, TLS cert rotation, and autoscaling warm-up all exhibit **late effects**. The validation window must span the relevant mechanism—do not stop after 5 minutes of all-200s if the fault only surfaces after 60 minutes of idle time or cert renewal.

### 20.6. Track Both User Outcomes and Resource Outcomes

If HTTP 5xx drops because the gateway begins serving stale cached 200s while payment data stops updating, **business correctness failed**. If timeouts drop by moving traffic to another pool now sitting at 99% CPU, the mitigation is unsustainable. Recovery gates cover availability, performance, data correctness, security, and capacity.

## 21. 16-Step Workflow: From Failing Segment to Safe Mitigation

### Step 1 — Define the Concrete Symptom

Record hostname, client source/network, resolved VIP/IP family, protocol/port, HTTP Host/path/method, TLS SNI, exact status/exception, request ID, UTC window, and frequency. Knowing only "some users cannot connect" is insufficient to choose a mitigation.

### Step 2 — Lock Down Impact Scope and Healthy Cohorts

Break down by client location, IPv4/IPv6, zone/region, route, backend target, application revision, and business function. Estimate SLO burn/error budget and customer impact; note that payment/auth/write paths generally carry higher correctness risk than read-only endpoints.

### Step 3 — Map the End-to-End Path and Connection Boundaries

DNS → LB/edge → firewall/NAT/route → TCP/UDP → TLS → HTTP/gRPC → backend/dependency. For L7 proxies, separate frontend/upstream sockets and TLS legs; for NAT, record translation points; for K8s, note netns/Service/EndpointSlice/CNI.

### Step 4 — Correlate Logs, Traces, and Packets by Time and ID

Normalize to UTC with clock offset/uncertainty, request ID/trace ID, retry attempts, and NAT tuples. "Same Request ID" does not guarantee the same TCP connection; likewise, one `tcp.stream` does not represent isolated HTTP/2 streams.

### Step 5 — Pinpoint the Failing Segment with Independent Verification

For instance, client SYN retries while backend sees no SYN on the flow; TLS handshake alert on one leg; L7 proxy route selecting a broken target group; backend logging 200 after caller timeout. Document capture points, sampling/drop caveats, and separate Observed from Inferred.

### Step 6 — Check "Did It Reach the Next Hop?"

From client DNS→TCP→TLS→HTTP; did the gateway pick a healthy/eligible target; did the backend receive the request ID? If logs are missing, verify coverage before claiming absence. Narrow to the **first failing boundary** instead of tuning the whole stack.

### Step 7 — Write at Least Two Hypotheses and Falsifying Tests

For example, SYN timeouts to backend B may be a policy deny **or** a broken return route. If B never sees SYN, confidence shifts toward forward path/policy; if B sees SYN and sends SYN-ACK, inspect the return path. Never say "must be the firewall" from symptoms alone.

### Step 8 — List Mitigations Targeting Only That Boundary

Drain target B, roll back one listener rule, restore a DNS record, update a confirmed route/policy, reduce concurrency/retries, or fail over to a pool with headroom. Every option must state expected behavior and failure indicators.

### Step 9 — Enforce Security and Data Safety Hard Gates

Never disable TLS verification/mTLS/WAF/authorization, open all-ports/all-sources, replay non-idempotent write APIs, or route writes to stale replicas. Engage security/data owners if data integrity or security is at risk.

### Step 10 — Verify Preconditions of the Alternate Path

Healthy targets, N-1 capacity, active routing rules, session affinity, data/version compatibility, service identities, DNS TTL/cached connections, draining, and cloud quotas. A bypass path being "reachable" is insufficient if it violates business semantics.

### Step 11 — Pick the Option with the Best Scope and Reversibility

Record owner, change ticket, diff/current state, estimated blast radius, expected benefit, fallback, and rollback triggers. Prefer reversible canaries changing one variable per step.

### Step 12 — Capture Baseline and Define Test Cohorts

Measure errors/latency/selected targets/connection failures/queues/capacity before the change over a matching window and route. Choose canary cohort, control group, and meaningful sample size accounting for sampling/metrics lag.

### Step 13 — Execute Through Approved Change Control

An authorized operator applies the change; investigators do not use read-only diagnostic access to quietly mutate state. Record exact UTC time and version, avoiding uncoordinated parallel changes. Do not paste secrets or raw customer payloads into tickets.

### Step 14 — Verify Positive and Negative Outcomes Immediately

The failing client path must succeed from the proper source/zone/IP family with TLS/HTTP/gRPC/status/latency meeting SLO; backend/upstream logs match; security denies and idempotency remain intact. Halt or roll back if guardrails fail.

### Step 15 — Monitor Over Sufficient Time and Dimensions

Span DNS TTL, autoscaling warm-up, idle timeouts, connection draining, and token/cert expiry windows where relevant. Verify all routes, zones, and destination load rather than stopping after a few local successes.

### Step 16 — Hand Off Recovery, Remediation, and Workaround Removal Criteria

Report post-change observations, customer impact, time to mitigate, remaining risks, and whether root cause is still open or confirmed. Only remove a workaround once the permanent fix is fully tested (including negative tests) with a rollback plan and owner.

## 22. Decision Flow Not Exceeding Evidence Confidence

```mermaid
flowchart TD
  A["Failing request: identify flow/cohort"] --> B{"Valid DNS for client?"}
  B -->|No| C["Check authoritative/recursive/cache<br/>narrow DNS rollback if confirmed"]
  B -->|Yes| D{"TCP/UDP path to target?"}
  D -->|No| E["Check IP/route/NAT/firewall/PMTU<br/>shift to proven healthy path"]
  D -->|Yes| F{"TLS/mTLS valid?"}
  F -->|No| G["Check exact TLS leg: SNI/CA/cert/SDS<br/>roll back to valid identity config"]
  F -->|Yes| H{"L7 route to healthy backend?"}
  H -->|No| I["Check Host/path/target group/EDS<br/>drain target or narrow route rollback"]
  H -->|Yes| J{"Backend has capacity + business correctness?"}
  J -->|No| K["Scale/prewarm/shed load/bounded retries<br/>check database + auth + integrity"]
  J -->|Yes| L["Correlate request ID/attempt/capture<br/>timeout, pooling, late response"]
  C --> M["Owner/approval + canary + guardrails"]
  E --> M
  G --> M
  I --> M
  K --> M
  L --> M
  M --> N{"Client SLO + security + data OK?"}
  N -->|No| O["Roll back, preserve evidence, revise hypothesis"]
  N -->|Yes| P["Monitor full window<br/>root-cause remediation"]
```

**This diagram is a classification aid, not an automated decision engine.** An incident can span multiple failing boundaries simultaneously (e.g., stale DNS cache plus a wrong cert in the destination region). After mitigating one layer, continue validating downstream layers.

## 23. Twelve Diagnostic and Mitigation Selection Scenarios

### Scenario A — DNS Returns Old Backend IP After Regional Shift

**Symptom:** Only customers on a resolver in ISP A hit connect timeouts. Authoritative DNS points to the new LB, yet ISP A clients still receive the old IP; TLS/HTTP to the new VIP succeeds for other clients.

**Evidence:** Queries from the affected resolver, authoritative records, TTL, and connection lifecycle. Flow logs confirm timeouts to the old VIP. **Hypothesis:** cached answer has not expired and the old endpoint was turned down too early.

**Falsifying test:** If forcing the new VIP while keeping Host/SNI also times out from ISP A, the fault is network path/geo-routing rather than cache alone.

**Mitigation candidate:** If valid and owner-approved, temporarily keep the old VIP serving/forwarding to the new stack during the cache window or use prepared traffic steering; manage DNS cutover/TTL. **Do not** flush DNS on all clients or delete all AAAA records unchecked.

**Validation:** DNS answers across affected resolvers, real TCP/TLS/HTTP requests, declining traffic to the old VIP, and zero security regressions.

### Scenario B — Broken IPv6 Path While IPv4 Is Healthy

**Symptom:** Mobile clients on IPv6 time out; IPv4-only clients get HTTP 200. Both DNS A and AAAA exist.

**Evidence:** `curl -6` from an affected client fails TCP/TLS while `curl -4` succeeds; captures show IPv6 SYNs never reach the target, and IPv6 flow policy/routing is abnormal.

**Falsifier:** If IPv6 TCP/TLS succeeds and returns HTTP 403 due to authorization, changing IPv6 routes will not fix it.

**Mitigation candidate:** Fix the exact IPv6 listener/route/firewall or steer only the IPv6 cohort to a verified supported VIP; if DNS AAAA must change, plan for dual-stack support, caching, and user impact.

**Do not do:** Disable IPv6 across the entire Kubernetes cluster or change default v6 routes when only one endpoint is broken.

### Scenario C — Asymmetric Routing Over Site-to-Site VPN

**Symptom:** Client sends SYN over VPN to backend; backend PCAP sees SYN and emits SYN-ACK, yet client never receives SYN-ACK. A stateful firewall sees the return path via a different transit route.

**Hypothesis:** Return route/state mismatch, not backend application timeout. **Evidence:** packet pairs, route tables/tunnels, NAT mappings, and flow logs aligned in UTC.

**Falsifier:** If the backend never emits SYN-ACK and the listener is down, the return route is not the primary fault.

**Mitigation candidate:** Shift traffic to a tested symmetric tunnel or roll back the exact route advertisement/UDR via the network owner; fix the stateful appliance path.

**Do not do:** Open all firewall rules or alter all default gateways so "any path works."

### Scenario D — NACL Blocking Ephemeral Return Ports

**Symptom:** AWS backend subnet sees TCP SYN to 8080 and emits SYN-ACK; external client keeps retransmitting SYN. Inbound Security Group on 8080 allows traffic.

**Hypothesis:** Stateless NACL or return routing denies the return direction; stateful SG ALLOW does not prove NACL permits reply traffic. **Evidence:** effective NACL entries, flow log denies, packet direction, and ephemeral ports.

**Falsifier:** If SYN-ACK never leaves the backend OS or the app listens on the wrong IP, check host firewall/routing first.

**Mitigation candidate:** Network/security owner adjusts **the exact required direction and port range** following the tuple model and least privilege; optionally route the cohort through a healthy subnet if capacity allows.

**Do not do:** Open inbound/outbound all-ports/all-sources unconditionally.

### Scenario E — Outbound SNAT Allocation Failures

**Symptom:** API calls to an external payment provider intermittently hit connect timeouts as traffic rises. NAT metrics show port allocation errors/new connection bursts; existing keepalive connections still work.

**Hypothesis:** Exhausted SNAT/conntrack capacity breaking new outbound connections. **Evidence:** effective egress NAT, per-destination limits, NAT allocation failures, and socket churn within the incident window.

**Falsifier:** If NAT allocation is healthy and the external provider sends TCP RST or TLS failures on every request, inspect the provider or policy instead of SNAT.

**Mitigation candidate:** Reduce connection churn, enforce bounded retries and rate controls; distribute egress across approved NAT capacity/paths after owner checks data/routing.

**Do not do:** Flush conntrack or raise global retry counts, which breaks valid flows.

### Scenario F — PMTUD Blackhole Over Overlay

**Symptom:** TCP handshake and tiny HTTP GET succeed, while large TLS certificate chains or response bodies stall. ICMP PTB is dropped at a tunnel edge.

**Evidence:** Two-sided captures show retransmissions on large byte ranges, tunnel MTU smaller than sending path, and ICMPv6 Packet Too Big or IPv4 Fragmentation Needed blocked; server processing delay ruled out.

**Falsifier:** If large payloads reach the backend, backend logs finish processing, and the client drops responses due to rate limiting, PMTUD is not proven.

**Mitigation candidate:** Move flows off the broken tunnel; network owner permits appropriate ICMP PTB or fixes MTU/MSS on the exact interface/tunnel after testing.

**Do not do:** Set MTU 1200 on every host or block ICMP completely for security reasons.

### Scenario G — Proxy Stale Keepalive After Idle

**Symptom:** The first request after ~65 seconds idle hits RST/502; retry on a fresh socket succeeds. Continuous requests on the same pool succeed.

**Evidence:** LB/proxy FIN/RST at its idle timeout prior to Java/HTTP client pool reuse; matched connection IDs, end-to-end timings, and controlled fresh-connection test.

**Falsifier:** If fresh connects also time out with no SYN-ACK, the issue is not merely stale pooled sockets.

**Mitigation candidate:** Align pool max-idle/eviction or proxy/client idle policies in one cohort, allowing bounded retries only for idempotent operations.

**Do not do:** Restart all proxies or set all timeouts to infinity.

### Scenario H — mTLS Certificate Rotation Failure on a Pod Group

**Symptom:** Sidecars in one namespace begin hitting TLS handshake failures as workload certs expire; HTTP/2 route configs still report SYNCED.

**Evidence:** SDS/agent rotation logs, cert expiry metadata/trust bundle, peer TLS alerts, exact affected pods/revision/zone. Downstream HTTP 503 is a consequence, not proof the backend app died.

**Falsifier:** If peer TLS handshakes succeed and HTTP 403 comes from a new AuthorizationPolicy, do not blame certificate expiry.

**Mitigation candidate:** PKI/mesh owner restores proper rotation/CA/trust version or routes away from pods lacking valid identity if capacity suffices; preserve security guardrails.

**Do not do:** Disable mTLS or use self-signed certificates outside the trust contract.

### Scenario I — Misconfigured L7 v2 Route Returning 503 While v1 Is Healthy

**Symptom:** Only `/api/v2/orders` fails; overall LB dashboard looks healthy, yet the v2 listener rule selects a pool with no healthy eligible endpoints.

**Evidence:** LB access logs matching the `v2` target group, target registration/health, and deployment events; `v1` target group is Healthy but does not serve the v2 route.

**Falsifier:** If the v2 backend receives requests and returns 503 due to a down DB, merely shifting route weights may not restore proper business semantics.

**Mitigation candidate:** Roll back the v2 rule/weight or shift to a verified compatible version/API with canarying and user-impact communication.

**Do not do:** Use v1 health to "prove" v2 LB health or open firewall rules cluster-wide.

### Scenario J — One AZ Lost, Remaining Zones Lack Capacity

**Symptom:** Zone B is unavailable; LB shifts traffic to zones A/C; target health is green, yet p99 and 5xx spike.

**Evidence:** Demand is 3,000 RPS while A/C capacity is 1,200 RPS per zone (2,400 RPS total); queue/concurrency errors climb simultaneously.

**Falsifier:** If A/C each still have ample CPU/queue headroom and 5xx affects only one request path due to app logic, do not label it a capacity deficit.

**Mitigation candidate:** Priority-based load shedding/rate limiting, prewarmed scale-out within quota, non-critical feature degradation, or an alternate region only if data/capacity hold.

**Do not do:** "Fix" it by raising health check timeouts so backends look greener.

### Scenario K — Repeated POST Retries After 504

**Symptom:** Client receives 504 and auto-retries POST; backend transaction commits twice. A transient network timeout turned into a data-integrity incident.

**Evidence:** Parent request ID, per-attempt IDs, backend transaction IDs, gateway retry logs, timestamps, and idempotency-key behavior.

**Falsifier:** If two log lines come from collector duplication for a single transaction, double processing is not proven.

**Mitigation candidate:** Restrict retries by method and idempotency contract, apply business-owner-approved deduplication/compensation; if needed, temporarily throttle the affected write path.

**Do not do:** Increase retries to "boost success rate" or restore traffic without checking for duplicate writes.

### Scenario L — Firewall Disabled Raises 200s While Opening a Vulnerability

**Symptom:** After an operator disables a WAF/auth policy to "test," 403s fall and HTTP 200s rise, yet untrusted sources can reach an admin endpoint.

**Evidence:** Config diff, WAF rule hit/logs, before/after forbidden-identity synthetic tests, access logs, and current scope.

**Hypothesis:** A security regression was introduced into the serving path; green availability metrics **are not recovery**.

**Falsifier:** If the admin endpoint is still denied by reliable downstream auth and the WAF change created no bypass, assess risk using direct evidence rather than assumptions.

**Mitigation candidate:** Security/incident commander immediately restores the proper policy version via procedure, fixes any false-positive WAF rule **narrowly**, and preserves incident evidence.

**Do not do:** Leave WAF disabled simply because 5xx/403 dashboards look "clean."

## 24. Five Practice Scenarios for Selecting Actions and Measuring Impact

The following scenarios use **hypothetical data**, not instructions to modify production. Any real operation on LBs, policies, routes, DNS, or traffic requires an owner/approval/rollback and an authorized environment.

### 24.1. Exercise A — Lower Weight or Increase Timeout?

**Scenario:** Checkout service has two target groups:

```text
  checkout-v1: 80% routing weight, 8 targets healthy
  checkout-v2: 20% routing weight, 4 targets registered
  checkout-v2: 2/4 targets in zone B hit connect timeout
  client max response deadline: 3 seconds
  failed request trace: LB -> backend B SYN, no SYN-ACK
  unaffected v1 success rate: 99.95%
```

**Two proposals:**

- P1: Increase gateway timeout from 3s to 30s for all requests.
- P2: Reduce/drain failing v2 zone B targets and shift traffic only to **a pool verified for sufficient capacity and compatibility**, with canarying.

**Analysis steps:**

1. SYN receiving no SYN-ACK is a transport problem with no evidence of slow backend handlers; P1 likely only holds sockets open longer.
2. P2 directly targets the failing selected path, though it is unsafe if v1 lacks feature/API/data compatibility.
3. Check whether remaining healthy v2 targets have capacity and handle sticky sessions; total routing weight does not guarantee actual request share.
4. Check LB status source (`502/503/504`), target health/cross-zone policy, and per-target flow logs.
5. With canarying, measure both v2 user-visible success and v1 pool p99 after shifting traffic; confirm negative routes remain enforced.

**Conclusion:** P2 has stronger evidentiary support **if** the alternate pool satisfies correctness and capacity. P1 is not selected as primary mitigation; raising timeouts is only considered if measurements show slow processing that eventually succeeds within budget.

### 24.2. Exercise B — Calculating N-1 Capacity and Needed Load Shedding

**Data:**

```text
Peak load                  = 3,600 RPS
AZ A sustainable capacity  = 1,500 RPS
AZ B sustainable capacity  = 1,500 RPS
AZ C sustainable capacity  = 1,500 RPS
AZ B lost completely
```

With B lost, remaining capacity is `1,500 + 1,500 = 3,000 RPS`, short by `600 RPS` or **16.67%** of demand. If traffic shifts evenly, A/C each receive 1,800 RPS/zone, exceeding each zone's capacity by **20%**. N-1 failover **fails the capacity check**.

**Hypothetical mitigation:** Product authorizes temporarily shedding up to 700 RPS of non-essential features, prioritizing payment and auth to keep total demand around 2,900 RPS. This requires rate controls enforceable by route/cohort, proper consumer signaling (`429/503` semantics), and no unsafe write impact. If rate limits push clients to retry aggressively, actual backend traffic could still exceed 3,000.

**What to measure:** actual backend attempts/s, success rate on critical routes, queue depth, p99, scaling capacity, and dropped/denied requests; never call it a "success" when the backend is healthy while 600 clients silently time out.

### 24.3. Exercise C — Retry Amplification Backfiring on Mitigation

Suppose the system receives 800 logical client requests/s. HTTP clients retry up to 2 extra times (3 attempts), and the gateway retries up to 1 extra time per client attempt (2 upstream attempts). Worst-case upper bound if all attempts fail and retries trigger:

```text
800 requests/s * 3 client attempts * 2 gateway attempts
  = 4,800 backend attempts/s
Amplification factor = 6x
```

If backend capacity is 2,000 attempts/s, a retry storm severely worsens the outage even when the 800/s input rate is below capacity.

**Mitigation options:** reduce retry attempts per owner, use deadline-aware backoff/jitter, circuit-break failing targets, and fail fast when no healthy backend exists—respecting idempotency and priority. Do not eliminate all retries by default: for minor transient packet loss, bounded GET retries can help.

**Falsifying check:** If backend attempts/s are only 900 and 5xx remains high due to TLS SAN mismatch, retry amplification does not explain the cause. Read per-attempt telemetry and selected upstreams, not just client request counts.

### 24.4. Exercise D — SG/NACL: Pinpoint the Denied Direction Before Opening Policy

```text
A: gateway 10.10.0.15:51234
B: backend 10.20.0.25:8080

Client/GW PCAP:   SYN A -> B, SYN retransmits
Backend PCAP:     SYN arrives, SYN-ACK leaves
Return flow log:  REJECT B:8080 -> A:51234
Policy:           backend subnet NACL egress deny matching return
```

**Question:** Which segment needs attention first?

**Answer:** Forward path A→B succeeds enough for SYN to reach B. Prioritize the **return path** and the exact NACL/stateless policy at the subnet/hop showing REJECT; an inbound Security Group allow does not guarantee stateless return traffic through an NACL.

**Mitigation candidate:** Security/network owner fixes the exact egress rule following least privilege and verified source/destination/ephemeral port policy, or routes traffic to a healthy subnet if permitted. Do not propose `ALLOW ALL`.

**Validation:** Post-fix, SYN-ACK reaches A, ACK completes, and TLS/HTTP 200 succeeds along the real user path. **Negative tests** confirm unauthorized sources/ports remain rejected. A passing `ping` alone is insufficient.

### 24.5. Exercise E — DNS Rollback and Existing Connections

**Scenario:** `api.example.test` shifts from VIP R1 to R2. Old authoritative TTL was 300 seconds; immediately after switching, an operator sets the new TTL to 30 seconds and shuts down R1, causing timeouts for many clients still caching R1.

**Analysis:** Updating the TTL afterward does not evict cached records already holding the prior 300s TTL. Existing long-lived TCP/HTTP/2 connections also persist independently of DNS TTL. R2 must also satisfy certificate/SNI/data/capacity requirements.

**Mitigation candidate:** If R1 remains safe and can validly route to the new stack, keep R1 serving/forwarding as a drain during the cache expiry window; otherwise, use prepared global traffic steering or client retry behavior. Never assume "wait 30 seconds and all users move."

**Validation:** Across resolver/client locations, check A/AAAA, resolved VIP, new vs existing connections, R2 TLS/HTTP success, and backlog writes/data consistency. Cutover/rollback plans must account for real negative caching and edge behavior.

## 25. Sample Path-Based Mitigation and Validation Record

Below is a **hypothetical filled template**, not real production data.

### 25.1. Incident Record

```text
INCIDENT ID           : NT-MITIGATION-DEMO-001
Service/module        : NETWORK_TROUBLESHOOTING / checkout API
Severity/customer     : SEV-2 (illustrative); 20% POST checkout timeout
Window UTC            : 2026-12-08T02:10:00Z--02:35:00Z
Client cohort         : ISP A, IPv4, POST /v1/checkout
Client request ID     : req-f83 (trusted ingress-generated)
Transport             : HTTPS TCP/443 -> L7 LB -> TCP/8080 backend
Frontend result       : TLS OK, client HTTP 504 after ~3s
Selected route        : host checkout.example.test, checkout-v2 target B
Affected target       : backend B=10.20.0.25:8080, zone az-b
Capture point A       : Gateway netns eth0, SYN retries captured
Capture point B       : Backend eth0, no SYN seen in verified window
Flow log              : Deny A->B TCP/8080 at policy ID fw-045
Time quality          : Host offset within +/-20ms (illustrative)
Evidence quality      : Captures scoped, drop counters checked
Observed              : SYN does not reach B; policy denies same tuple/time
Inferred              : Firewall rule fw-045 causes connect timeout
Alternative           : A NAT tuple mismatch/capture filters (tested)
Mitigation chosen     : Reroute checkout-v2 from az-b to healthy pool az-c
Preconditions         : az-c capacity 1500 RPS with headroom, API compatible
Security guardrail    : Same auth/WAF/mTLS; forbidden routes remain denied
Data guardrail        : No write to stale replicas; idempotency preserved
Change owner          : Cloud LB owner, approved change CHG-123
Prechange snapshot    : Listener rule version/routing weights preserved
Canary scope          : 1% synthetic/read-safe tests before ramp
Expected result       : connect timeout on failed route declines
Rollback trigger      : p99>1.5s, 5xx>2% or security negative test fails
Postchange observed   : Affected cohort 5xx 20% -> 0.8% (illustrative)
Secondary effect      : az-c CPU 55% -> 70%, under SLO threshold
Unresolved root cause : fw-045 policy introduced in last rollout
Remediation owner     : Security/network team to fix narrow deny
Fix validation        : Positive TCP/TLS/HTTP + unauthorized deny tests
Workaround expiry     : Review at next approved maintenance window
Artifacts handling    : Sanitized logs, scoped PCAP, retention/ACL
```

**Consistency note:** this sample shows backend B *never saw SYN* and the flow log denied the forward tuple—unlike scenario `24.4`, where the backend saw SYN and the return flow was rejected. Do not blend two different pieces of evidence into one generic root cause.

### 25.2. Approver Checklist

```text
[ ] Impact: exact cohort/path/region and affected user/business SLO
[ ] Evidence: flow, timestamp UTC, request ID, capture point/netns
[ ] First failing boundary: DNS/IP/route/TCP/TLS/L7/backend
[ ] Alternatives considered and falsifying tests recorded
[ ] Action influences that boundary, not unrelated global settings
[ ] Correct resource/account/region/namespace and effective scope
[ ] Security: no TLS/WAF/auth bypass; unauthorized negative tests planned
[ ] Data: idempotency, consistency, session/state compatibility checked
[ ] Capacity: alternate pool/zone/region headroom and quotas checked
[ ] Change owner/approval ID and before-state snapshot captured
[ ] Canary cohort, observation window and control group defined
[ ] Explicit stop/ramp/rollback thresholds agreed
[ ] Postchange user success, p95/p99, gRPC/business outcomes measured
[ ] NAT/conntrack/health/cert/TTL/idle delayed effects monitored
[ ] Residual root cause issue, owner, expiry and handback recorded
[ ] Artifacts redacted and retained with access control
```

### 25.3. Three Confidence Levels in Reporting

| Level | Evidence-Backed Statement | Unwarranted Inference |
|---|---|---|
| **Observed** | "20% of checkout requests in cohort A received 504; LB selected target B; flow log denied A→B:8080." | "All clients are blocked by the same rule." |
| **Inferred** | "The deny on hop A→B is a plausible cause; shifting traffic off B may cut errors." | "All 504s are definitely caused solely by the firewall." |
| **Confirmed** | "Packets/logs/rule ID share exact tuple and time; canary bypassing failing path restores customer SLO; narrow rule fix restores B and passes negative security tests." | "The root cause is permanently fixed just because traffic was shifted." |

### 25.4. Post-Mitigation Impact Notice Template

```text
At 02:25Z, traffic from the checkout-v2 cohort in AZ-b was shifted
to the AZ-c pool after verifying capacity, identity, and API compatibility.
Client-visible HTTP 504 for the cohort dropped from 20% to under 1%
over a correlated comparison window using request IDs (illustrative).
No auth/mTLS negative test violations were observed within tested scope.
The underlying deny policy on segment A->B remains tracked by the network owner.
The temporary bypass will only be removed once remediation and re-entry validation pass.
```

The notice must explicitly state the **observed scope**. Never say "100% recovered" without testing other users, IPv6, and regions, or while relying on a time-bounded workaround.

## 26. Common Mistakes When Selecting and Validating Mitigations

- **"Seeing HTTP 504? Just raise timeouts."** 504 can stem from SYN drops, dead upstreams, L7 deadlines, or app queues; raising timeouts can exhaust workers/sockets.
- **"One curl 200 means the incident is over."** You need the right client cohort/route/IP family, sufficient sample size, and business correctness.
- **"Rollback is always better than failover."** Rollback may be incompatible with database schemas, identities, or data.
- **"Failover is always better than rollback."** The target may lack capacity, trust, or data consistency.
- **"Isolating the hop means knowing the root cause."** You must distinguish forward vs return paths and the exact policy/resource.
- **"No packets seen definitely means a firewall blocked it."** Account for capture point, filters, drop counters, clocks, and NAT.
- **"A TCP ACK means the server processed the request."** ACK confirms byte delivery at TCP, not a business commit.
- **"Frontend TLS handshake OK means backend TLS is OK."** L7 proxies have a separate upstream leg.
- **"Authoritative DNS is right, so all clients hit the new destination."** Recursive/JVM/OS caches and pooled connections can hold stale state.
- **"Lowering TTL after deploy clears previously cached answers."** Resolvers retain the prior TTL until expiry.
- **"A valid A record means IPv6 is healthy."** AAAA/dual-stack uses different paths, routes, and firewalls.
- **"If IPv6 fails, disable IPv6 on every host."** Huge blast radius; can break healthy clients.
- **"Ping succeeds means HTTP/443 works."** ICMP follows different routing and policy than TCP/TLS/HTTP.
- **"ip route get proves every packet takes that route."** Policy routing, VRFs, netns, and marks can differ.
- **"A one-way firewall deny can be fixed by opening inbound 0.0.0.0/0."** Pinpoint exact tuples and return rules.
- **"Security Group allow means NACL/UDR also allow."** Policies differ in scope and statefulness.
- **"Blocking ICMPv6 Packet Too Big is always harmless."** PMTUD can break for IPv6 paths.
- **"Wrong TLS cert? Disable hostname verify."** That is a security regression, not a valid mitigation.
- **"mTLS fails? Temporarily switch to plaintext."** That bypasses identity and authorization boundaries.
- **"WAF 403s dropped after disabling it means fixed."** It can expose unauthorized access.
- **"LB Active means the failing route's target group is Healthy."** L7 rules and pools differ.
- **"Target Ready in Kubernetes proves Cloud LB can route to it."** Controllers, EndpointSlices, CNI, SGs, and LB health are independent.
- **"Envoy SYNCED means backend requests succeed."** Data paths can still fail on TLS, CNI, or HTTP.
- **"Istiod down means all requests die immediately."** Proxies may keep serving last-known-good configs.
- **"Restarting proxies before measuring helps find the cause."** It destroys state and mutates multiple variables.
- **"One healthy target is enough to take all traffic."** Sustainable capacity and dependencies are required.
- **"Cross-zone enabled means every cross-zone path is reachable."** Firewalls, routes, or return paths can still block it.
- **"One zone lost, the other two surely have enough capacity."** Model N-1 and SLO explicitly.
- **"DNS TTL equals multi-region failover RTO."** Existing sessions, caches, and app/data readiness add delay.
- **"HTTP 200 in region B means data recovery succeeded."** Replicas may be stale or read-only.
- **"Adding retries fixes packet loss for free."** Retry amplification and queue collapse can be severe.
- **"POST timed out means backend did not commit."** Retrying can cause duplicate transactions.
- **"HTTP/2 status 200 means gRPC success."** Inspect `grpc-status` trailers.
- **"Cutting 5xx with cached 200s solves the business flow."** Cached data may be stale or wrong.
- **"Circuit breaker opened means root cause is fixed."** It prevents cascading failure, yet the backend stays broken.
- **"Rate limiting is the same as firewall deny."** App/gateway rate semantics differ from network access control.
- **"Conntrack full? Flush it to free space."** Drops valid flow state and triggers broader outages.
- **"Raising kernel conntrack max is always safe."** Memory, upstream NAT, and policy limits can still bottleneck.
- **"A 1% canary cannot do harm."** Even one non-idempotent write or policy bypass can cause damage.
- **"No control group needed if 5xx fell."** Traffic mix or concurrent deploys could explain the drop.
- **"Before/after metrics do not need the same denominator."** Retries, active connections, edge rejects, and caching skew denominators.
- **"5 minutes of 200s post-change means stable."** DNS TTL, TLS rotation, idle timeouts, and draining cause delayed failures.
- **"Rollback instantly returns every client to pre-change state."** DNS caches, active connections, and Pod lifecycles persist.
- **"Root-cause fix only needs a config update, no security testing."** Negative tests and business correctness are mandatory.
- **"A temporary mitigation needs no owner or expiry."** Indefinite workarounds re-trigger bugs and complicate audits.
- **"Full logs require capturing raw Authorization/cookies/PCAPs."** Use minimal metadata, ACLs, redaction, and retention controls.
- **"Changing multiple things at once is faster."** Destroys causal attribution and widens blast radius.
- **"Without config write access, I cannot help."** You can gather read-only metrics/evidence, propose options/rollbacks, and hand off to the owner.

## 27. Self-Assessment Exercises with Answers

### Exercise 1 — Mitigation vs. Remediation

After shifting traffic around a failing AZ, HTTP success recovers, yet the route table in that AZ remains unfixed. Has the incident been completely remediated?

**Answer:** **No.** Traffic shifting is mitigation/containment. The root-cause route still exists and requires owner repair and validation before returning traffic to that AZ.

### Exercise 2 — Knowing Only 504

The gateway returns 504 and the backend app has no request logs. Is proposing a 60-second timeout increase supported by sufficient evidence?

**Answer:** No. You need the selected backend, proxy connect/response flags, SYN/SYN-ACK packets, logging coverage, firewall/routing, and the TLS leg. Raising timeouts during a SYN drop just holds resources longer.

### Exercise 3 — Conditions for Draining a Target

One target shows TLS errors while 9 others are Healthy. Can you immediately drain the failing target?

**Answer:** It is a candidate if evidence ties the error to that target and the remaining targets have enough capacity and preserve data/session/identity compatibility, with draining/canary/rollback. Never assume this blindly because that target might uniquely hold write state.

### Exercise 4 — DNS Cache and TTL

Authoritative DNS switched to R2, and TTL was then lowered from 300 to 30 seconds. Will all recursors holding cached R1 switch within 30 seconds?

**Answer:** No. Existing cache entries keep their prior TTL, and applications maintain separate caches/long-lived connections. Measure resolvers and keep the old endpoint alive through the window if safe.

### Exercise 5 — Wrong Conclusion on IPv6

IPv4 curl returns 200 while IPv6 hits SYN timeout; an engineer proposes changing the DNS A record. Is this reasonable?

**Answer:** Not based on that evidence. Check AAAA, IPv6 VIP/routing/firewall/neighbor state, and pick a narrow mitigation for the IPv6 path rather than altering a healthy A record.

### Exercise 6 — Return Path

Backend B sees SYN and emits SYN-ACK; client A never receives it; a stateless return policy logs REJECT. Which segment needs handling first?

**Answer:** **The return path** and the exact tuple/hop rule/route/NACL. Do not tweak backend HTTP handlers when TCP has not even established on the client.

### Exercise 7 — NACL and SG

AWS SG inbound allows TCP/8080. Does that suffice to prove reply packets will traverse the subnet NACL?

**Answer:** No. NACLs are stateless, so routes and return ports must be checked in both directions; a stateful SG does not bypass an NACL.

### Exercise 8 — PMTUD

Small TCP/TLS requests succeed while large responses stall; tunnel MTU is smaller and flow logs show ICMP PTB blocked. What is the more reasonable action?

**Answer:** Route traffic onto a healthy path or fix PMTUD/ICMP PTB within the tunnel scope via the network owner, then test large payloads post-fix. Do not shrink MTU fleet-wide when only one overlay path fails.

### Exercise 9 — NAT Exhaustion

NAT port allocation failures climb alongside new outbound TCP connections/s. Should client retries be tripled?

**Answer:** No. Retries increase SNAT pressure. Prioritize lowering churn/concurrency/retries or expanding egress capacity via the owner, tracking allocation failures and user outcomes.

### Exercise 10 — TCP Idle Reset

Errors happen only when reusing a socket after idle; fresh connections always succeed. What should be inspected first?

**Answer:** Pool idle lifetime, LB/NAT/proxy idle timeouts, FIN/RST timing, and connection reuse. Align pool eviction/keepalive with the owner and permit bounded idempotent retries; do not restart the whole fleet.

### Exercise 11 — Wrong TLS SNI

Frontend cert is valid, yet upstream proxy TLS handshakes report an SNI mismatch toward the backend. Is replacing the frontend cert acting on the right layer?

**Answer:** No. Check/fix upstream SNI/trust/hostname policy on that exact TLS leg; do not disable hostname verification.

### Exercise 12 — Negative Security Test

A fix boosts HTTP 200s, but a synthetic unauthorized request also starts returning 200. Can recovery be marked successful?

**Answer:** No. That is a security regression and a rollback/containment trigger; notify the security owner. Availability must never be bought by dropping authorization.

### Exercise 13 — Wrong LB Group

`/v1` routes to healthy TG-v1 while `/v2` fails with 503. An operator inspects TG-v1 and claims all backends are healthy. What is the mistake?

**Answer:** Different L7 routes use different target groups; check the matched rule, selected TG-v2, and pool health/eligibility instead of generalizing from TG-v1.

### Exercise 14 — Envoy SYNCED

Istio sidecar reports RDS/EDS SYNCED yet returns HTTP 503 connecting to the backend; does this prove the control plane is down?

**Answer:** No. xDS config can be synced while the backend TCP listener, CNI, SG, mTLS, or app fails. Check selected upstream/transport rather than scaling Istiod on a hunch.

### Exercise 15 — N-1 Capacity

Peak demand is 3,000 RPS across three AZs, each with 1,200 RPS sustainable capacity. Losing one AZ leaves what deficit?

**Answer:** Two AZs provide **2,400 RPS**, leaving a **600 RPS = 20%** deficit against demand. Health checks may still look green; shed load or add pre-warmed capacity safely.

### Exercise 16 — Retry Amplification

Clients send 800 logical requests/s with up to 3 attempts/client, and the gateway tries up to 2 attempts per client attempt. What is the maximum backend attempts/s?

**Answer:** `800×3×2 = 4,800 attempts/s` if all attempts fire fully; a 6× amplification. Enforce retry budgets, capacity, and idempotency.

### Exercise 17 — POST Timeout After Backend Commit

The caller times out while the server commits the transaction without sending the response in time. Should the client immediately retry POST?

**Answer:** Not by default. Check idempotency contracts, transaction outcome/deduplication keys, status reconciliation, and retry safety to avoid duplicate writes.

### Exercise 18 — Circuit Breaker

Opening a circuit breaker lowers total timeouts, yet the isolated backend remains unreachable. Is the root cause gone?

**Answer:** No. That is a containment mitigation preventing cascading failure. Remediate the backend/path and run half-open/re-entry validation before closing the breaker.

### Exercise 19 — Canary Success Metric

After a policy fix, a canary only tests `GET /ready → 200`; payment POSTs still return 504. Does validation pass?

**Answer:** No. Testing must cover the **exact affected route/method/source/identity**, TLS/HTTP/gRPC, business correctness, and negative security tests; a 200 health endpoint is not enough.

### Exercise 20 — Control Group

Cohort A 5xx falls from 30% to 2% after mitigation, while another backend was deployed concurrently. Can you claim your change definitely caused the improvement?

**Answer:** Not conclusively. You need a control group, selected target/request IDs, matching denominators, timeline, and exclusion of concurrent changes. Report observed improvement while noting causal attribution remains under verification.

### Exercise 21 — Draining

A backend is drained from the LB, yet old gRPC streams continue hitting it for a while. Does that prove the config rollback failed?

**Answer:** No. Existing connections/streams and draining can continue depending on the LB/proxy. Measure new connections/requests and effective selected targets separately alongside graceful shutdown windows.

### Exercise 22 — Multi-Region DNS

Region R2 returns HTTP 200 on health checks, yet its database is an unpromoted read replica. Can all payment writes be shifted to R2?

**Answer:** No. Verify data ownership, transaction consistency, replication lag, promotion, identity/authorization, and regional capacity. Network reachability does not guarantee business readiness.

### Exercise 23 — Rollback Trigger

After a traffic shift, the original cohort's 5xx drops, yet the receiving AZ hits 98% CPU, p99 spikes, and an unauthorized test wrongly passes. Do you roll back?

**Answer:** **Yes, per predefined guardrails**, especially the failed security negative test. Halt rollout/roll back or apply owner-approved containment; never keep a change solely because original 5xx fell.

### Exercise 24 — Closing Mitigation

Traffic has been stable for 20 minutes, yet the root-cause firewall rule remains unfixed with no owner or expiry. Can the entire incident be closed and follow-ups deleted?

**Answer:** No. You can report temporary customer-impact reduction over the observed window, while noting the workaround's residual risk. Record the remediation owner, re-entry criteria, expiry, capacity/security tests, and an adequate observation window.

## 28. Summary: Match the Failing Segment, Change Narrowly, Validate Across Layers

```mermaid
flowchart TD
  A["Identify failing request/cohort"] --> B["Isolate first failing boundary<br/>DNS/IP/route/TCP/TLS/L7/backend"]
  B --> C["Evidence from >= 2 sources<br/>logs/metrics/PCAP/traces"]
  C --> D{"Option targets exact failing segment?"}
  D -->|No| E["Do not make broad changes; gather more evidence"]
  D -->|Yes| F{"Security, data, capacity<br/>and owner/rollback met?"}
  F -->|No| G["Choose less harmful option<br/>or approved containment"]
  F -->|Yes| H["Narrow canary / single variable<br/>baseline and control group"]
  H --> I{"Client SLO + business<br/>+ negative security tests pass?"}
  I -->|No| J["Halt / roll back / re-evaluate"]
  I -->|Yes| K["Monitored ramp over full window"]
  K --> L["Mitigation confirmed in scope<br/>root-cause issue stays open if unfixed"]
  L --> M["Remediation and re-entry validation<br/>controlled workaround removal"]
```

**Six practical operational principles:**

1. **Follow real packets and requests.** DNS, TCP SYN/SYN-ACK, TLS alerts, L7 routes, target logs, and status sources pinpoint the *first failing segment*, not just the final symptom.
2. **Mitigation does not necessarily fix the root cause.** Traffic shifts, rate limits, or circuit breakers cut harm, yet still require an owner, expiry, and remediation plan.
3. **Narrower is usually safer.** Prefer a single verified target/group/cohort/policy entry over system-wide DNS, firewall, retry, or timeout changes.
4. **Protect security and correctness.** Never drop TLS/mTLS/WAF/auth; never send writes to unready replicas; never blindly retry non-idempotent requests.
5. **Require baselines, canaries, rollbacks, and full observation windows.** Faults can resurface after DNS TTL, conntrack idle, cert rotation, scaling, or draining.
6. **Measure recovery from the user's perspective.** A 200 on a health endpoint is insufficient; verify client-visible success, p95/p99, saturation, data integrity, gRPC status, and negative tests.

**Conclusion:** To **choose mitigation actions based on the isolated path segment**, follow the decision chain **concrete symptom and request → per-hop evidence → failing segment and falsifier → narrow mitigation with verified capacity, security, and approval → canary/rollback → end-to-end validation → durable remediation**. When evidence is lacking, gather more data and preserve the scene instead of making arbitrary changes; **never change configuration based on guesswork**.
