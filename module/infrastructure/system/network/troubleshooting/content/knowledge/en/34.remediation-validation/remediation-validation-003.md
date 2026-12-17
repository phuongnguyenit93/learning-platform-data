# Distinguishing Temporary Recovery from Root-Cause Remediation

A payment service repeatedly returns `HTTP 504`. An engineer restarts the reverse proxy, new requests return `HTTP 200`, and dashboards turn green. Is the incident fixed? **Not enough evidence.** A restart can clear connection tables, establish fresh connections to healthy backends, flush an overloaded queue, or temporarily sidestep a wedged process; underlying causes such as **asymmetric return routing, exhausted NAT conntrack, stale DNS, unresponsive backends, wrong TCP MSS, or an expiring TLS certificate** remain intact. When traffic rises or routing flips again, the service can fail all over again.

Conversely, on-call engineers should not always delay recovery until the root cause is proven. In major incidents, **cutting impact immediately** via rollback, traffic rerouting, or disabling a new feature can be the right move. What is mandatory is **explicitly labeling it as a recovery/mitigation action**, tracking its limits, preserving evidence, and continuing investigation—rather than declaring "permanently resolved" from a single passing test.

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. The module builds a diagnostic workflow from symptoms and blast radius through DNS, IP, routing, TCP, TLS, and HTTP using measurement, packet captures, and logs to isolate causes **instead of guessing configuration changes**. This lesson focuses on answering three independent questions:

1. **For whom, where, and since when has the system recovered?** This evaluates restoration status.
2. **What mechanism actually produced the failure, and is the evidence compelling?** This investigates root cause.
3. **What change eliminates that mechanism, with clear validation criteria and a rollback plan?** This executes durable remediation and verification.

> **Operational safety:** All IPs, hostnames, events, metrics, and timestamps in this lesson are **hypothetical examples**. Ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are reserved for documentation. Never run restarts, flush conntrack, alter routes/BGP, flush DNS caches, disable firewalls/WAF, change timeouts, alter MTU, scale clusters, or edit certificates in production merely to test this lesson. Measurements, canaries, and real changes require **proper permissions, owners, approvals, blast-radius limits, and rollback**. Even read-only commands require reviewing impact, permissions, and sensitive data.

## 1. Learning Objectives and Distinction Criteria

After this lesson, you will be able to:

1. Distinguish **mitigation**, **workaround**, **service restoration**, **root-cause remediation**, **corrective action**, and **preventive action**.
2. Trace **symptom → failure mechanism → contributing factors → evidence-backed root cause → change → validation** without blaming a vague label like "flaky network."
3. Write restoration criteria **at the exact client/route/IP family/protocol/request size**, rather than relying on `UP`, ping, or one health check.
4. Spot **false recovery** caused by caching, retries, failover, self-healing, routing convergence, DNS TTL, session recreation, or missing telemetry coverage.
5. Design canary/rollback plans and controlled comparisons, stating unmeasured variables.
6. Verify **DNS, IP/routing, NAT/firewall, TCP, TLS, HTTP/gRPC, application, and dependencies** using bidirectional data.
7. Measure change effectiveness via **SLI/SLO, error rate, p95/p99, packet drops, retransmissions, connection state**, and stability windows.
8. Close incidents according to **actual verified state**, without hiding unverified hypotheses or security side effects of temporary measures.

**Rule:** "Symptoms stopped" is a **state observation**. "Root cause fixed" is a **causal claim**, requiring matching causal evidence.

## 2. Terminology: Restoration, Mitigation, and Root-Cause Remediation

| Term | Objective | Network Example | Recommended Status |
| --- | --- | --- | --- |
| **Mitigation / containment** | Quickly shrink blast radius/impact | Throttle bad traffic, pause overloaded feature route with approval | `IMPACT_REDUCED` |
| **Workaround** | Bypass failing mechanism without removing it | Clients use secondary VPN path or alternate backend pool | `WORKAROUND_ACTIVE` |
| **Service restoration** | Restore transactions within defined scope | Roll back LB change so TLS/HTTP works again | `SERVICE_RESTORED` |
| **Remediation** | Remove or fix verified failure mechanism | Fix routing policy returning right prefix instead of relying on failover | `FIX_APPLIED_PENDING_VALIDATION` |
| **Root-cause validation** | Verify evidence that failure mechanism is gone | Re-test prior failover/route trigger in an authorized window | `FIX_VALIDATED` |
| **Prevention / hardening** | Lower recurrence likelihood or limit blast radius | Alert on NAT table saturation, test route policies in CI/lab | `FOLLOW_UP_ACTION` |
| **Rollback** | Return change to prior config/version per plan | Revert rule/canary if error rate exceeds threshold | `ROLLED_BACK` |

These status names **illustrate reporting clarity**, not mandatory enum values for your incident tool. In practice, many organizations simply use "Mitigated," "Resolved," "Monitoring," or "Postmortem pending." What matters is documenting **what recovered and what remains unproven**.

### 2.1. A Temporary Measure Can Still Be the Right Action

For example, when the primary link fails while a healthy backup exists, shifting traffic per HA design protects the SLO. That is a **completely valid mitigation** and even intended resilience. Yet if the primary path still has a broken BGP advertisement, **failover did not fix the primary path's root configuration**. Closing the customer-facing incident can happen **before** the corrective action is deployed.

**Not every incident has a single "root cause."** An outage can require all of: (a) a misrouted more-specific prefix; (b) missing bidirectional return-path testing in change review; (c) alerts checking TCP connect only inside the VPC; (d) a retry storm amplifying load. Strong reports separate **trigger**, **technical failure mechanism**, **contributing factors**, and **detectability gaps** rather than forcing a single culprit.

### 2.2. "Resolved" Has Two Meanings That Must Be Separated

- **Operationally restored:** Within a defined client/path/transaction scope, the service is responding again over the observation window with known temporary measures. Emergency response can stand down if policy permits, with follow-up items open.
- **Root cause corrected and validated:** Evidence proves the failure mechanism was removed, and checks **covering the trigger condition, forward/return paths, and safety** pass. This never implies an absolute guarantee that the fault can never recur in any environment.

### 2.3. Restoration vs. Durability of Restoration

~~~text
14:00   Incident: 40% TCP connect timeout
14:04   Roll back LB listener change -> new requests pass
14:05   Incident impact drops, but 2 AZs remain untested
14:10   External affected client probes TCP/TLS/HTTP pass
14:40   Monitoring stable across window with real traffic
15:00   Root-cause investigation still open:
        listener default cert/SNI rule + change test gap
Next day Corrective change and regression tests approved
~~~

The "Next day" line is not an automatic workflow inside the lesson; it illustrates an **owned follow-up work item**. Do not declare a root-cause fix complete when only a rollback restoring traffic has been verified.

## 3. Causal Chain: From Symptoms to Testable Causes

An incident should be described as a **measurable sequence of events**, not just a label.

~~~mermaid
flowchart LR
    C["Change / triggering condition\nroute, load, cert, failover"] --> M["Failure mechanism\nforward/return, state, timeout"]
    M --> P["Packet/request stalls\nSYN, TLS, HTTP, dependency"]
    P --> U["Customer impact\ntimeout, 5xx, latency"]
    A["Observability gaps\nsampling, missing node/IPv6"] -. "Masks or delays detection" .-> U
    R["Temporary measure\nrollback, reroute, drain"] -. "Interrupts impact path" .-> M
    F["Root-cause fix\nroute rule, code/policy, tests"] --> M
~~~

Example of a testable hypothesis statement:

> "After adding static route `10.20.2.0/24` to appliance C, SYN-ACK from backend `10.20.2.80` back to client `10.10.1.25` bypasses the VPN gateway holding firewall state. Client connects time out. Temporarily routing traffic onto the standby path restores new sessions, yet the faulty route policy remains whenever traffic returns to C."

To call this the root cause, you need **actual route lookups, bidirectional packet/flow observations, time correlation**, and proof that the new route actually selected C. A route changing **around the same time** as the outage is insufficient; ACLs, NAT state, and LB target edits could also contribute.

### 3.1. Evidence Required for Each Link

| Link | Required Evidence | Insufficient Statement |
| --- | --- | --- |
| **Trigger** | Change ID, diff, deployment timestamp, BGP/route/health events | "There was a deploy around then" |
| **Mechanism** | Effective route, NAT mapping, firewall state, TLS validation, TCP Seq/Ack | "VPN was green/red" |
| **Impact** | Client error/SLO/attempt logs, request IDs, affected zone/client | "Dashboard had a red dot" |
| **Mitigation** | Before/after on exact source/transaction, deploy time, other variables | "Restarted and saw one ping OK" |
| **Root fix** | Change targeting mechanism, falsifier/regression/re-test of trigger | "Increased timeout" |
| **Durability** | Observed across load/failover/GC/TTL/route convergence risk cycles | "5 minutes with no log errors" |

### 3.2. "Five Whys" Does Not Replace Network Evidence

You can trace "Why did the client time out? → SYN-ACK didn't return → wrong return route → route policy preferred /24 prefix → change review lacked bidirectional testing." Yet every `→` must be **backed by facts** or labeled a hypothesis. If an app times out calling DB due to connection pool exhaustion, ask **why the pool exhausted**: slow DB, leak, retry storm, or pool limit. "Poor design" is too abstract unless it names conditions, mechanisms, and checks.

## 4. Recovery Timeline: Separating Correlation from Change Impact

When multiple actions happen back-to-back, it is tempting to credit the latest action. For instance, proxy restart at 14:02, BGP self-convergence at 14:03, traffic recovery at 14:04: **there is no proof the restart caused recovery** without correlating route, BGP, and connection events.

### 4.1. Timeline Table Adequate for Causal Investigation

| Hypothetical Time | Measured Fact | Action | What Must Be Ruled Out |
| --- | --- | --- | --- |
| **10:00:00** | Site A client TCP timeouts spike | None | DNS/IP/path/client selection |
| **10:01:00** | Cloud BGP neighbor flaps | None | Related to target prefix or return path? |
| **10:02:00** | Proxy queue grows | Approved proxy restart | Reset sessions and temporarily shed load? |
| **10:02:45** | New proxy requests start passing | None | Did BGP also just converge? |
| **10:05:00** | External probes HTTP/200 | None | Only one source/zone or all affected paths? |
| **10:15:00** | Real traffic returns to baseline | None | Missing logs during peak congestion? |
| **Next day** | Controlled lab reproduces route mismatch | Policy fix via change | Test both forward and return post-fix |

**Preserve ordering and time uncertainty.** NTP skew, log ingest delay, 60s scrape intervals, and flow log aggregation can invert apparent event order. Use event timestamps, clock offsets, and packet anchors; never infer causality mechanically from UI dashboard order.

### 4.2. Change Points and Confounders

If post-restart brings **lower load, DNS TTL expiry, auto-healing backend replacement, re-cached certs, or cleared congestion**, before/after comparisons are **confounded**. A matched-traffic canary or controlled lab trigger test strengthens conclusions. Never re-break production just to run an A/B test when risk is unacceptable.

### 4.3. Observation Time Differs from Event Time

- **Metric scrape time** can lag events by tens of seconds.
- **Log ingestion time** can lag events by minutes.
- **Trace sampling** can drop failing requests entirely.
- **Flow logs** can aggregate over full minutes and cover only specific ENIs/zones.
- **Packet captures** may start after the spike ends or drop frames from filters/buffer limits.

Thus, a "zero-error" interval applies only within the **measured population and coverage**, never proving universal absence of errors.

## 5. Classifying Symptoms and Mechanisms Across Network Layers

**No single "network fix" works for every timeout.** Identical client-visible errors can stem from DNS, one-way TCP, TLS authentication, HTTP proxies, or downstream apps.

| Layer / Symptom | Possible Temporary Measures | Root Mechanisms to Inspect | Validating a Root Fix |
| --- | --- | --- | --- |
| **DNS SERVFAIL/NXDOMAIN** | Secondary resolver, procedural cache bypass | Bad zone/record, forwarding loop, resolver overload, negative cache | Correct answers from **relevant resolvers/regions and TTLs**; observe past cache expiry |
| **IP/routing blackhole** | Fail over to standby tunnel/route | Wrong static route, missing BGP prefix, VRF/PBR, unreachable next hop | Bidirectional effective FIB across trigger/change and post-convergence |
| **Firewall/NACL deny** | Route traffic via permitted path | Wrong source CIDR, stateless ephemeral reply, wrong zone/rule order | Exact 5-tuple allowed **and** unauthorized sources stay denied |
| **NAT/conntrack exhaustion** | Drain/restart to clear state or shed valid load | Session leak, timeout mismatch, port exhaustion, retry storm, sizing | Stable session utilization under sustained load without repeated resets |
| **TCP retransmission** | Shift onto healthy link | Loss/congestion, asymmetric return, PMTU, receiver window/backpressure | Seq/Ack, retransmits, RTT, drops, and end-to-end requests under same traffic profile |
| **TLS handshake fail** | Roll back new certificate/route | SAN/SNI/CA, missing chain, expired cert, mTLS trust, LB listener | Verify TLS with real FQDN, client trust stores/ALPN, and renewal path |
| **HTTP 502/503/504** | Drain bad backend, roll back deploy, cap concurrency | Target health, proxy timeouts, thread/DB pool, external dependency | Correlated request/response logs and traces to backend; latency/errors as traffic returns |
| **gRPC deadline** | Budgeted retries / shift to healthy instance | HTTP/2 flow control, server blocking, downstream latency, deadline propagation | Per-method end-to-end deadlines, streaming longevity, upstream health |
| **IPv6-only outage** | Keep traffic IPv4 temporarily if product permits | Stale AAAA, `::/0` route, IPv6 firewall, ICMPv6 PTB | Probe `-4` and `-6` independently from affected sources; disabling v6 is not a "fix" |

These columns list **possibilities**, not blanket commands. Changing resolvers helps nothing if every client gets the right IP yet TLS SNI fails; adding NAT capacity does not fix asymmetric routing; raising timeouts delays failure detection and ties up threads/sockets longer.

### 5.1. Diagnosing by Where the Packet Stops

~~~text
Client A -> DNS resolver -> LB frontend -> firewall/VPN/cloud route
                                      -> backend socket -> app handler
                                                        -> dependency

Return: dependency -> backend response -> LB -> client A
~~~

A **SYN never reaching the backend** differs from **SYN arriving while SYN-ACK drops on return**; both differ from **TCP connecting while TLS rejects**, or **TLS succeeding while the backend stalls on DB**. "Restarting the gateway" touches all of these indirectly, so **post-restart recovery cannot pinpoint root cause**.

## 6. False Recovery and Misleading Green Metrics

A green signal usually answers a narrow question. To claim "recovered for users," validate **the exact path and transactions users rely on**.

### 6.1. Comparing Evidence Quality

| Green Signal | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Link/interface `UP` | Interface is operationally up per reporter | BGP/FIB/return route/TCP/TLS/HTTP are healthy |
| IKE/Child SA `established` | Peers negotiated SA at that control level | Selectors cover flow, ESP data, and tunnel replies |
| BGP `Established` | BGP adjacency is active | Expected prefix is selected/installed in effective route table |
| ICMP Echo reply | ICMP probe from that source got a reply | TCP/443, TLS certs, large payloads, or all IP families work |
| TCP `ESTABLISHED` | One TCP handshake completed | Request body read or TLS/HTTP response sent |
| TLS handshake completed | TLS succeeded for that endpoint/cert/config | Backend app/DB healthy or all client trust stores accept it |
| Health check HTTP 200 | Health endpoint/route answered from probe vantage | Business transactions, streaming, dependencies, and real load |
| One `curl` succeeds | One specific transaction at one moment and path | Global customer cohort recovery |
| Dashboard error rate at 0 | Measured metric/scope shows zero errors at that cadence | No errors in dropped samples, other regions, or before HTTP |
| Restart cleared errors | Action correlated with recovery | Whether mechanism was memory leak/state or self-converged route |

### 6.2. The "One Successful Request" Trap

Suppose the failure triggers only after **NAT holds 50,000 sessions**, when DNS caches expire, after BGP failover, or in **zone C** (1% of traffic). A single request right after restart tests **a cold path with empty state**; it skips the failure condition. A `/health` endpoint returning 200 without hitting the database masks `POST /orders` timing out. **Validation probes must exercise or traverse the relevant mechanism** without putting customers at risk.

### 6.3. "No Errors Seen" Because Traffic Dropped

When an outage drives traffic to 0, failure counters can also drop to 0; this **is not recovery**. Always pair error rates with **denominator, request volume, and per-source/zone breakdowns**.

~~~text
Window A: 1000 requests, 100 failed -> 10% failure
Window B:    0 requests,   0 failed -> undefined rate
Window C: 1000 requests,   0 failed -> 0% failure
~~~

Never chart Window B as 100% availability without noting "no observations." Collector or network outages dropping logs create identical gaps; check `up`/target discovery, ingestion lag, and telemetry drop counters.

### 6.4. Timeouts and Retries Mask Symptoms

- **Raising client timeouts:** lowers `deadline exceeded` counts while inflating p99, thread occupancy, and user wait times; the server remains congested.
- **Automatic retries:** can rescue an operation while generating **multiple failed attempts**, overloading the failing component; require retry budgets, exponential backoff/jitter, and idempotency.
- **Circuit breakers:** stop cascading failures, yet users may receive fallbacks/stale responses; measure functional correctness.
- **Caching:** shields the failing backend until cache misses/TTL expiry bring errors back; audit stale-data policies and invalidation.
- **Connection pool resets:** clear stale pooled sockets; underlying root cause may be LB/NAT idle timeout mismatch.

**Altering symptoms does not alter the mechanism.** Serving HTTP 200 from stale cache may satisfy a technical "availability SLI" while violating **payment correctness**; acceptance must include correctness.

## 7. Routing, BGP, and VPN: Failover Differs from Fixing the Faulty Path

### 7.1. Missing Return Path Example

Client `10.10.1.25:52000` calls backend `10.20.2.80:443` over site-to-site VPN:

~~~text
Forward:
  10.10.1.25:52000 -> Tunnel-A -> 10.20.2.80:443  (SYN reaches backend)

Return expected:
  10.20.2.80:443 -> Tunnel-A -> 10.10.1.25:52000

Return observed:
  10.20.2.80:443 -> Firewall-C (more-specific route) -> DROP

Client:
  TCP connect timeout despite VPN Tunnel-A status UP.
~~~

Temporarily routing via Tunnel-B or a new firewall path restores connectivity. **Root cause** still requires examining route priority/propagation, NAT session ownership, and firewall state across path A/C.

### 7.2. Asking the Right Route Question

~~~bash
# Read-only commands on the proper Linux host/namespace/VRF:
date -Is
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.20.2.80

# On backend, check route for the reply destination:
ip -4 route get 10.10.1.25
~~~

If SNAT applies, the backend sees source **`172.30.10.25`** and replies must route to the **translated source**, not just the original IP:

~~~bash
ip -4 route get 172.30.10.25
~~~

Note that guest route lookups may show only the default cloud gateway; inspect **effective subnet/VPC/VNet routes, TGW/attachment/UDRs, PBR/VRFs, and BGP selected routes** in the real dataplane. A passing `ip route get` inside a VM does not prove a cloud VPN attachment sends replies to the right peer.

### 7.3. When Is Routing Remediation Sufficient?

1. **Evidence** proves the actual route chose the wrong next hop or lacked the expected prefix **during the failure**.
2. The proposed change adjusts the **exact policy/route propagation/priority** without introducing overly broad default routes that leak traffic.
3. Verify **forward and return FIBs**, NAT/stateful appliances, matching IPv4/IPv6 families, and ECMP/HA if triggered by failover.
4. Execute TCP/TLS/HTTP transactions from the **affected client/source**, not just router pings.
5. Monitor past route convergence under relevant traffic/load/failover events; keep rollback ready.

### 7.4. Easily Missed Triggers

- **BGP flap/reconvergence:** old sessions may break while new ones pass; one failover test does not prove the original route policy is fixed.
- **ECMP hashing:** only a subset of 5-tuples hits the broken next hop; probing with one source port may always land on healthy links.
- **Policy routing/VRF:** gateway-local probes may follow different rules than forwarded LAN sources.
- **Route import/advertise:** BGP peer is established, yet cloud subnets fail to import the prefix, or a `/24` overrides a `/16`.
- **Asymmetric stateful firewall:** forward and return traverse different firewalls lacking shared conntrack/NAT state.
- **Overlay/underlay:** IPsec peers are reachable while inner traffic selectors or tunnel MTU mismatch.

If you merely shifted routes and blocked traffic from the broken path, report **mitigation by reroute**; do not close the corrective route/failover ticket on the old path without validation.

## 8. DNS: Bypassing Cache Restores Service While the Zone Stays Broken

DNS creates many premature "fixed" claims because **records, resolver caches, negative caches, split-horizon views, TTLs, and client pinning** do not update together.

### 8.1. Wrong Record Followed by Cache Expiry Example

~~~text
FQDN: api.example.test
Authoritative A expected: 203.0.113.20
Bad cached A at resolver R1: 203.0.113.21 (retired frontend)
Resolver R2: 203.0.113.20

Client-A uses R1 -> TCP timeout
Client-B uses R2 -> HTTPS/200
Operator changes local resolver from R1 to R2 -> Client-A works
~~~

Client-A succeeding via R2 proves **the path using R2** works at test time; it does not prove R1 cleared stale cache, authoritative records are right, or all clients use R2. If public DNS also serves an AAAA record to a dead IPv6 frontend, IPv4 passing is still incomplete.

### 8.2. Check Authoritative, Recursive, and Client Separately

~~~bash
# Example read-only DNS commands; substitute authorized names/resolvers:
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
dig +time=2 +tries=1 @192.0.2.53 api.example.test A
dig +time=2 +tries=1 @192.0.2.54 api.example.test A
~~~

`dig` may be absent or resolvers may block queries from that network. Output from `dig @resolver` is not necessarily what **the application** saw if OS/JVM/browser caches or DoH/proxies use another resolver. Record **client source, queried resolver, answer, TTL, timestamp, and DNSSEC/negative responses if relevant**, and correlate against the TCP connection's actual destination IP. Do not rely on "flush DNS cache on all clients" as a routine fix.

### 8.3. Corrective Change and Validation Window

For DNS, root-cause remediation may target **zone data/automation/provisioning**, resolver forwarding loops, split-horizon mappings, or oversized TTLs relative to endpoint rotation. Corrective actions fix the source of truth and rollout process, testing across **multiple resolvers/caches** beyond expected TTL/caching horizons. Lowering TTL helps some transitions, **does not force caches to forget existing entries immediately**, and can raise query load. For negative caching, evaluate SOA minimum TTL and RFC resolver behavior rather than guessing from one generic TTL.

## 9. NAT, Firewalls, and Conntrack: Resetting State Tables Differs from Fixing the Mechanism

### 9.1. NAT State Exhaustion and Remediation Chain

Outbound gateways have **limits on NAT mappings, ephemeral ports, conntrack entries, and timeout/state tracking** depending on architecture. Near limits, clients see TCP connect timeouts while some requests succeed via old mappings/reuse, and failures scale with **concurrency/connection churn** rather than Mbps bandwidth.

~~~text
T0  NAT utilization 96%, NEW TCP SYN mapping failures rise
T1  Engineer drains connections to backup gateway (approved)
T2  New TCP connects succeed, NAT utilization at active gateway drops
T3  Backup gateway reaches same saturation after traffic grows

Mitigation:
  Shift/reduce traffic temporarily, creating headroom.

Possible root mechanisms:
  Application opens unnecessary short-lived connections,
  TIME_WAIT/state timeout mismatch, retry amplification,
  NAT IP/port pool too small for expected concurrency,
  orphaned sessions/bug, unexpected client traffic.
~~~

**Never assume** NAT saturation just from high conntrack counts; read **fail-to-allocate counters, per-IP/protocol NAT mapping usage, table limits, timeouts, drops, and traffic profiles**. Conntrack entries include valid connections, and vendors differ in state semantics.

### 9.2. Read-Only Commands on the Exact Linux Device

~~~bash
# Check routing and socket state in the right namespace:
date -Is
ip -4 route show table all
ss -s

# On Linux systems with conntrack and authorization:
sudo conntrack -S

# Read if /proc/sys paths are supported:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
~~~

These commands may be unavailable or inapplicable to cloud-managed NAT pools; snapshot counters require comparing **deltas over time**. `nf_conntrack_count/max` reflects the Linux conntrack table, not SNAT ephemeral port exhaustion. `conntrack -S` outputs per-namespace/CPU counters whose semantics depend on tool version. Never run `conntrack -F`, `iptables -F`, `nft flush ruleset`, or restart firewalls arbitrarily to test: you cut countless sessions and erase evidence.

### 9.3. Stateful Firewalls and the Return Direction

Example:

~~~text
Client:  10.10.1.25:53000 -> 10.20.2.80:443
Server:  10.20.2.80:443  -> 10.10.1.25:53000

Forward through Firewall-A (state created)
Return through Firewall-B (no shared state)
-> Firewall-B may drop SYN-ACK as unsolicited/invalid.
~~~

Temporarily "allowing all traffic from VPN" may let replies pass and cut timeouts, yet **fails to prove root cause** while expanding attack surface. Route or state-sync correction makes sense only after proving **asymmetric return**. With stateless ACLs/NACLs, verify both outbound **destination port 443** and return **destination ephemeral port 53000**; never apply stateful SG assumptions to NACLs.

### 9.4. NAT Translation and Change Scope

~~~text
Original:
  10.10.1.25:53000 -> 10.20.2.80:443

After SNAT on Gateway-A:
  172.30.10.25:61000 -> 10.20.2.80:443

Reply destination at backend:
  172.30.10.25:61000
~~~

The server/cloud must route **the post-SNAT IP `172.30.10.25`** back to that exact NAT state. Failing over to another gateway lets new flows pass while old flows lose state. Root remediation checks **original/translated tuples, routes, SA selectors, firewall zones/priorities, and reply paths**. Never say "firewall fixed" simply because the backend received SYN.

### 9.5. Verification Standards for NAT/Firewall Fixes

- Exact 5-tuples for **new and long-lived flows** succeed within scope.
- NAT allocations stop failing under **equivalent or higher load/churn** than the incident, within approved test limits.
- Firewall **rule hits and deny reasons** match policy; non-allowlisted traffic stays blocked without opening `0.0.0.0/0` or `::/0`.
- **Return paths** traverse stateful devices (or statelessly permitted paths) in the real topology, including failover if triggered by it.
- NAT/conntrack tables and port usage maintain headroom, not just immediately post-restart; observe for a **sustained period** matching prior buildup.

## 10. TCP, PMTU, and Receive Windows: Opening a Socket Does Not Prove Data Transfer

A change can make **TCP SYN/ACK succeed** while large data packets drop, TCP receivers stop reading, or senders retransmit heavily. Testing only `connect()` produces false recovery.

### 10.1. Difference Between Connect, Data, and HTTP Transactions

| Milestone | What It Shows | What Remains Unproven |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK | Handshake established | Large TLS records/payloads traverse path |
| TLS handshake | Identity/crypto session in that context | HTTP handler/backend health |
| Small HTTP HEAD/GET | Small transaction succeeds | Large POST bodies, long streams, 10 MiB downloads |
| HTTP/2 PING | One HTTP/2 connection answers control frames | Stream/handler deadlines pass |
| TCP receive-window update | Peer TCP kernel accepts bytes | Application processed data correctly |

### 10.2. PMTU Blackholes and Why MSS Clamping Is Only Partial

Suppose a VPN adds ESP/NAT-T overhead over a lower-MTU underlay. After failover, small TCP requests pass while large uploads/downloads hang because ICMPv4 Fragmentation Needed / IPv6 Packet Too Big is blocked or segments are oversized.

~~~text
Hypothetical underlay PMTU: 1500 B
Hypothetical encapsulation overhead: 80 B
Simplified inner IP payload ceiling: 1500 - 80 = 1420 B
~~~

**80 B is illustrative only**; real overhead varies with ESP padding, ICV, outer IPv4/IPv6, UDP/4500, CNI/VXLAN, and tunnel mode. Never compute MTU/MSS across every system by naive subtraction. MSS clamping helps **TCP segmentation** but does not fix **UDP/QUIC** or IPv6 PMTUD; fixing ICMP policy, underlay, or encapsulation per design may be needed. Calling it a root fix requires verifying **packet size thresholds, ICMP feedback, retransmissions, large app transactions**, and probing from the real path/vantage.

### 10.3. Safe Linux Packet/Transport Evidence

~~~bash
# Inspect TCP socket internals on an authorized host:
ss -tin

# Short, narrow capture in the exact network namespace:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'tcp port 443 or icmp or icmp6'
~~~

Captures can reflect **TSO/GSO/GRO/LRO**, checksum offloading, or capture drops; host packets exceeding MTU do not prove wire packets exceed MTU. Wireshark retransmission flags can misclassify when capturing only one direction. If `Recv-Q` grows and the server advertises **Zero Window**, suspect Java/NIO/event-loop blocking rather than PMTU. If `Send-Q` grows without peer ACKs, check sender/receiver paths, congestion, and return routing.

### 10.4. Adjusting Socket Buffers Can Mask Faults

Increasing `SO_RCVBUF`/kernel rmem buffers more bytes before hitting zero window, yet if an event loop blocks for 10 seconds, it merely delays backpressure and expands memory use. Raising TCP timeouts reduces client error counts while degrading SLO latency. Root remediation resolves **reader scheduling, locks/DB pools, CPU throttling**, or measured packet loss.

### 10.5. Test Matrix for Size-Dependent Faults

Build a **small/large/streaming** matrix along the exact client path:

~~~text
GET /health (tiny response):          expected status, TTFB
POST /upload (authorized sample):      controlled request-body size
GET /download (authorized fixture):    controlled response-body size
gRPC streaming (if used):              idle, resume, cancel, deadline
TCP retransmits/RTT/window:            source & destination pcap
IPv4 vs IPv6:                          independently if both supported
~~~

Never use production PII payloads or unapproved load. A "fix" passing a 1 KiB GET while failing a 2 MiB POST **is incomplete** if the incident was size-dependent.

## 11. TLS and Certificates: Rollback or Retry Differs from Fixing Issuance

TLS faults can vanish temporarily when switching frontends, reusing keepalive sessions, falling back in protocol, or rolling back a certificate. One passing TLS handshake **does not prove** every hostname, chain, client trust store, and mTLS peer policy is valid.

### 11.1. Concrete SAN/SNI Failure Example

~~~text
Client URL: https://api.example.test/
DNS: A=203.0.113.20
LB frontend certificate SAN: api-old.example.test (wrong hostname)

Affected clients: TLS hostname verification fails
Temporary: Route to old LB with correct cert
Root change: Correct certificate selection/renewal automation,
             SNI listener binding and rollout validation
~~~

**Never use `curl -k`/`--insecure` to claim recovery**: it disables certificate identity/trust verification, weakens transport security, and hides MITM or misrouting.

### 11.2. Verify Using the Real Hostname

~~~bash
# Example syntax; hostname/IP for illustration only:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/

# Inspect the cert chain returned by server (read-only, verify real peer):
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test -showcerts
~~~

`openssl s_client` printing a chain does not automatically **validate every identity check** the way browsers or app clients do; versions/flags differ, and private CAs require client trust stores. Verify **SAN, expiry, chain/intermediates, algorithms, SNI/ALPN, and mTLS trust** against the real client; never confuse SSL offload at the LB with mTLS on the LB→backend leg.

### 11.3. What Constitutes a Root Fix?

If a cert expired because automation failed to renew/redeploy, **swapping the cert today** restores service while leaving recurrence risk intact unless automation, alerting, and ownership are fixed. Corrective actions include renewal jobs, pre-deploy validation, per-zone LB canaries, expiry alerts, and rollback—validated across **every frontend endpoint/SNI family** and after a lab rotation test. Never claim "TLS permanently fixed" from one passing handshake.

## 12. HTTP/gRPC, Load Balancers, and Dependencies: Swapping Backends Does Not Cure Root Cause

### 12.1. Proxy 504 Is an Intermediate Symptom

An `HTTP 504 Gateway Timeout` means the proxy waited too long for the backend; underlying causes include:

- Backend TCP connect timeout from IP routing or firewalling.
- Proxy-to-backend TLS/mTLS failure or handshake timeout.
- Request reaches backend, but thread/connection pools saturate, DB slows, or JVM GC pauses.
- HTTP/2/gRPC stream blocked by flow control or request deadline.
- Proxy idle/read timeout shorter than real response time, or stale keepalive connections.

**Do not pick "increase proxy_timeout" as a root fix** before verifying whether the backend actually received the request and where time is spent. Raising deadlines makes sense only when a **verified contract** expects long responses with adequate capacity, while still tracking tail latency and capacity guards.

### 12.2. LB Draining and Canaries Can Yield Temporary Recovery

~~~text
LB targets:
  B1 healthy / request error rate ~0.1%
  B2 unhealthy / request error rate ~40%
  B3 healthy / request error rate ~0.1%

Mitigation: Drain B2 from target group (approved).
Outcome: Aggregate errors fall.
Open questions:
  Why B2 bad? node CNI route? JVM GC? local DNS? conntrack?
  Will replacement B4 have same problem after uptime/load?
~~~

Draining B2 is **mitigation**, not root remediation. If the root cause is a bad container image deployed only to B2, rolling back that image with regression tests fixes it; if the root cause is a node network policy, rescheduling the Pod merely **avoids the failing host**. Segment failures by **instance, node, zone, release, route, client group, and uptime/accumulation**.

### 12.3. Retries Beautify Final Success While Raising Load

~~~text
Logical operation: order-42
  attempt 1 -> TCP connect timeout
  attempt 2 -> HTTP 502
  attempt 3 -> HTTP 200
User sees success after 1.8s
~~~

A dashboard tracking **final operation success** can show 100% while attempt-level failures spike. Retries also stress **NAT mappings, backend connections, queue depth, and downstream DBs**. Track success by **operation**, failures by **attempt**, and time-to-success; retries require **jitter/backoff, deadline budgets, and idempotency** to avoid compounding incidents. Never treat "errors vanished thanks to retries" as proof the root cause disappeared.

### 12.4. Validation Criteria for gRPC/Streaming

In gRPC, `UNAVAILABLE` and `DEADLINE_EXCEEDED` have many causes. One passing unary health call cannot validate **long-lived streams, keepalive policies, load balancer idle timeouts, HTTP/2 per-stream/connection flow control, backpressure, and transparent retries**. Run end-to-end operations matching incident duration/frequency and inspect **client, proxy, and backend traces**. If reconnects succeed while streams keep dropping at **a fixed idle threshold**, reconnect workarounds do not fix a proven **idle timeout mismatch**.

## 13. Kubernetes, Cloud, and Self-Healing: Rescheduling Differs from Root Cure

Restarting a Pod, moving a VM across nodes, or a cloud LB ejecting an unhealthy backend can deliver **instant positive results** by **replacing instances, clearing local state, changing nodes/AZs, or shifting routes**. Yet you must determine why the old instance/path failed and whether new instances will hit the same trigger.

### 13.1. Readiness, Liveness, and Successful Business Requests

| Signal | Observation Scope | What It Does Not Automatically Prove |
| --- | --- | --- |
| Kubernetes Pod `Running` | Container/process running per control plane | Ingress DNS, CNI, TCP/443, or app HTTP health |
| Pod `Ready` | Configured readiness probe passed | All endpoints, dependencies, or regions healthy |
| Liveness restart | Process restarted per policy | Memory leak, GC, or deadlock root cause fixed |
| LB target healthy | Health-check path from LB to target passes | Business routes with authz/DB work |
| VM/NIC `UP` | Device/attachment state | Cloud SG/NSG/UDR/NAT/return routing valid |
| HPA scale-out | Metric triggered extra replicas | DB/NAT/conntrack/egress capacity scaled too |

For example, **HPA scaling from 4 to 12 Pods** clears HTTP 503s. If the root cause is an **unbounded blocking handler** or DB connection leak, new Pods can exhaust pools again in 30 minutes; scaling merely spread the load/failure points. Corrective action targets code/connection lifecycles and load testing, while scaling remains a budgeted mitigation.

### 13.2. Narrow, Non-Mutating Kubernetes Inspection

~~~bash
# Read-only commands in an authorized namespace and context:
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get endpointslices
kubectl -n shop describe pod java-api-abc
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Names are illustrative; resource versions, RBAC, and kubectl flags vary. `describe`/events may expose sensitive metadata; protect logs. Never run `kubectl rollout restart`, `kubectl delete pod`, or scale to 100 replicas to "see if it self-heals" in production without an approved change.

### 13.3. Same-Node vs. Cross-Node Checks

A same-node Pod-to-Pod probe skips **cross-node overlay/VXLAN MTU, NetworkPolicy, and BGP CNI routes**. Rescheduling a Pod from a broken node onto a healthy node may make requests pass while the root cause remains a **node-local route/iptables/eBPF programming bug**. Test across **source node, destination node, CNI path, Service VIP vs. Pod IP, and zone**, recording pre/post-NAT IPs within authorized scope.

### 13.4. Cloud NAT and Managed Services Can Mask Path Changes

A cloud-managed NAT Gateway or LB may shift **instances/zones/routes** invisibly to guest VMs. A passing `curl` inside a guest after the outage window does not confirm security policies stayed untouched; check effective routes, LB target health, cloud flow logs, NAT utilization, service events, and actual source IPs. In multi-AZ setups, do not credit a Pod restart if provider status/routes changed concurrently. Never assume "cloud fixed itself" without evidence.

## 14. Change Management: Hypotheses, Canaries, Rollback, and Blast Radius

In remediation, **safety and reversibility** matter just as much as speed. A fix that cuts timeouts while accidentally opening firewalls to the world is not success.

### 14.1. Minimum Change Card

~~~text
Incident / Change ID and owner:
Symptoms, affected users/traffic classes, severity:
Technical hypothesis and supporting evidence:
Target root cause mechanism (confirmed or suspected?):
Proposed change on exact resource/prefix/rule/version:
Expected positive effect and where measured:
Expected negative/side effects (latency, load, security):
Traffic segmentation/canary percentage, zone/client:
Pre-change snapshot/diff and rollback procedure:
Rollback trigger (quantitative + time window):
Authorization, on-call owner, and communication path:
Start/end time; observed metrics, packet/log samples:
Decision: keep/rollback/monitor; unresolved hypotheses:
~~~

**Never use "no metrics yet, looks fine" as a rollback criterion.** Define **pre-deploy** what will halt or revert the change, without blindly copying absolute thresholds between different services.

### 14.2. Rollback Readiness Before Changing

A valid rollback plan answers:

1. **Exact resource:** route table, firewall rule ID, LB target group, DNS record, cert ref, config version, app image.
2. **Restorability:** does reverting restore state, or do **state/caches/sessions** resist instant revert?
3. **Directionality:** bidirectional routes/ACLs, stateful firewalls, active vs. new connections, TLS trust, non-canary traffic.
4. **Permissions/approval:** who executes when needed and who observes.
5. **Post-rollback proof:** not just "command exited 0," but client/SLI validation against targets.

For instance, **DNS rollback** cannot clear all cached client records simultaneously; BGP rollback takes **convergence time**; cert rollback can break clients already shifted to new trust anchors; NAT pool rollback drops live mappings. Having a "revert command" **does not equal safe rollback**.

### 14.3. Canaries Aligned to Failure Domains

Shifting 5% of traffic through a healthy LB target works for app handlers, yet **fails** to test faults tied to **IPv6, zone-c, VPN path B, large payloads, or long gRPC streams** if the canary skips those paths. Canaries must **cover the failure trigger and risk dimensions** across cohorts/zones/sources/protocols with meaningful request counts.

A low-traffic canary may still fail under NAT saturation or HPA scaling. Balance representativeness against **avoiding self-inflicted outages**: use load tests, labs, preproduction, or bounded production canaries within authorized limits.

### 14.4. Change Few Variables at Once to Preserve Causality

Changing **DNS TTL, BGP routes, NACLs, proxy timeouts, and JVM thread pools** together can make symptoms vanish without revealing which change addressed which mechanism. When risk permits, split changes and gather before/after evidence per step. In emergencies requiring parallel actions, record **limited causal attribution** and schedule isolated post-incident validation.

### 14.5. Never Lower Security Standards to Get Green Checks

| Abused Temporary Shortcut | Risk | Proper Direction |
| --- | --- | --- |
| Open `0.0.0.0/0` or `::/0` to backend | Public exposure, contract bypass | Check exact source CIDR, SG/NSG/NACL/return path, least privilege |
| Disable TLS verification (`-k`/trust-all) | Loses server identity verification | Fix SNI/SAN/CA/chain/trust store properly |
| Disable WAF/IDS globally | Widens attack surface | Inspect rule hits, false positives, scoped owner/expiry exceptions |
| Disable firewall / flush conntrack | Drops state, erases evidence | Capture packets/counters first; approved changes only when justified |
| Remove retries/backpressure limits unconditionally | Retry storms / overload | Fix deadline contracts and load limits |
| Enable 100% logs/pcap fleet-wide | PII leakage, disk/CPU exhaustion, telemetry outage | Targeted diagnostics scoped by flow/zone/time |

If a temporary exception is genuinely unavoidable, enforce **scope, approver, expiry, monitoring, and a removal plan**; never let workarounds harden into unmonitored defaults.

## 15. Validation Matrix: Right Users, Paths, Protocols, and Security

Checks without **denominators and scope** cannot confirm recovery. Build validation around **user journeys**, **failure domains**, and **network layers**, avoiding testing only convenient paths.

### 15.1. Core Matrix

| Validation Dimension | What to Check | Falsifying Example |
| --- | --- | --- |
| **Client source** | Site/VPN/client ISP, allowed partner, source IP/CIDR | In-VPC probe OK while Internet partner times out |
| **Addressing / DNS** | A/AAAA/CNAME, split DNS, TTL/cache, actual destination IP | IPv4 passes while stale AAAA hits dead v6 frontend |
| **Routing** | Forward and return, next hop, NAT/VRF/ECMP, VPN tunnel | SYN reaches server while SYN-ACK hits another firewall |
| **Protocol** | ICMP vs TCP/UDP, service port, TLS/mTLS, HTTP/gRPC | Ping passes while TCP/443 drops at NACL |
| **Payload size** | Small headers, large upload/download, streaming, idle | Healthcheck passes while 2 MiB body hangs on PMTU |
| **Load & session age** | Idle/new connections, churn, sustained concurrency | Conntrack reset passes 5 min, exhausts after 1 hour |
| **Backends & zones** | Replicas/nodes/AZs/regions/versions/target pools | LB hits healthy A; broken B remains untested |
| **Security** | Allowed sources pass, denied sources fail by design, TLS identity | All-CIDR open turns tests green while breaking access control |
| **Business logic** | HTTP status **and** valid payload/state, DB/queue updates | HTTP 200 returned without recording transaction |
| **Telemetry** | Counter coverage, log/trace/pcap health, missing data | Dashboard green because exporter is down |

Every test row requires **expected, observed, timestamp, evidence link/reference, owner, and PASS/FAIL/UNKNOWN**. Never record `PASS` when a check failed to run due to missing permissions; record `UNKNOWN` and log the gap.

### 15.2. Permitted Small Observation Command Set

~~~bash
# Only on authorized hosts/clients, illustrative examples:
date -Is
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:100::20
ss -tin

# Example DNS check for lab FQDN:
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Verify transaction with normal TLS validation:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health
~~~

Commands may be missing, blocked by policy, or run from **a source differing from affected clients**; do not jump to conclusions from tool errors. `-v` may print sensitive headers/metadata; redact before attaching to incidents. Never use `curl -k`, and never probe unauthorized hosts/ports. For HTTP/2, gRPC, or streaming, use matching protocol tools (deadlines/ALPN/streams) rather than treating a single HTTP/1.1 curl as representative.

### 15.3. Negative Security Testing

Besides confirming **authorized** clients connect properly, verify **unauthorized** clients stay rejected by design. Use **approved** synthetic identities/sources—never scan networks or disrupt real users.

~~~text
Positive test:
  Partner 198.51.100.40 -> private API via VPN:443 -> expected success

Negative test:
  Source outside allowlist -> expected denied / no route,
  per access contract and approved test method
~~~

Do not automatically treat a `timeout` in a negative test as good: the service could simply be down. Correlate **firewall decision logs/rule hits, allowed traffic success, and security posture** to confirm intentional denial. A temporary allow-all rule may yield HTTP/200 while **failing safe remediation validation**.

### 15.4. Test Plans Tailored to Fault Characteristics

| Suspected/Confirmed Mechanism | Pre-Change Check | Post-Root-Fix Check |
| --- | --- | --- |
| Wrong BGP/route preference | Effective route/packet return via wrong next hop | Forward/return path across controlled failover/reconvergence |
| Stale DNS/negative cache | Record answers at affected resolvers, client destinations | Answers/SNI/HTTPS right across relevant TTL/caching windows |
| NAT saturation | Allocation failures vs session count/port utilization under load | Zero error counter growth under equivalent sustained churn |
| Idle timeout mismatch | Hold connection past old idle threshold | Connection reuse/reconnect behavior and aligned timeout contract |
| PMTU | Large payload loss, unhandled ICMP/PTB | Matching payload sizes, IPv4/IPv6 + TCP/UDP per app |
| TLS cert chain/expiry | Reproduce verify error with standard client | SAN/chain/renewal validation across all frontends |
| App/DB pool | Queue growth / HTTP 504 under load | Stable queue/throughput/latency after code/config correction |

You do not need to recreate a production outage to validate a fix; use labs with matching topology/timing and **low-impact production canaries**. Explicitly state test environment differences versus the real incident.

## 16. Stability Observation Windows: Never Pick an Arbitrary Duration

**A 5-minute window is insufficient** if failures appear after 30 minutes idle, weekly failovers, or 3 hours of NAT state accumulation. Conversely, do not leave a SEV1 incident open indefinitely just because the postmortem isn't written; separate **impact resolved**, **monitoring**, and **root-cause follow-up**.

### 16.1. Sizing the Observation Window from the Mechanism

| Mechanism / Risk | Required Window or Condition |
| --- | --- |
| **Traffic burst/peak load** | At least a representative load period or controlled load profile |
| **NAT/conntrack exhaustion** | Enough duration for session/churn buildup matching pre-incident levels |
| **DNS TTL/negative cache** | Time for affected client/resolver caches to refresh |
| **BGP/HA failover** | Post-convergence state and approved failover drill |
| **Idle TCP/LB timeout** | Past idle threshold plus reconnect/read/write verification |
| **GC/DB pool leak** | Enough requests and memory/session lifetime to trigger prior leaks |
| **Certificate renewal** | Rotation/renewal workflow test in lab and production binding |
| **Rolling deploy** | Affected replicas/AZs/versions actually serving live traffic |

If observation time is incomplete, report **"restored, monitoring; permanent fix not yet validated"** instead of declaring recurrence eliminated.

### 16.2. Rare Faults Require Large Denominators

Suppose 0 failures occur in **100** independent test requests. This **does not prove** failure probability is zero; the "rule of three" estimates a one-sided 95% upper bound (assuming independent, identical Bernoulli trials) of roughly \(3/100=3\%\). Across 1,000 independent trials, the bound drops near \(0.3\%\). **Never apply** this bound to unrepresentative traffic, correlated requests, biased head/tail sampling, or single-path probes when the bug lived in another AZ.

### 16.3. Error Rates and Traffic Volume Must Be Paired

~~~text
Window 1: 500 failed / 5,000 requests = 10% errors
Window 2:   0 failed /     0 requests = undefined (no traffic)
Window 3:   2 failed / 6,000 requests = 0.033% errors
~~~

**Window 2 is not 0% errors** and cannot prove recovery. When `up=0`, series go stale, logs sample, or collectors drop data, dashboards can turn falsely "green." Verify **request-volume denominators**, source/region target inventories, telemetry pipelines, and retry attempt counts.

### 16.4. Never Rely Only on Averages and Global p99

If a route in zone C carries only 0.5% of requests and **100% of zone C times out at 8 seconds**, global p99 can stay buried inside the 99.5% healthy traffic. Inspect **per-zone/per-client-network/IP family/route p95/p99**, numerators/denominators, and status codes. Never **average per-zone p99s** to compute global p99; use properly scoped histogram distributions or raw observations.

### 16.5. Successful Monitoring with Residual Risk

If a fix passed tests on only 2 of 3 AZs, or HA failover couldn't be tested yet, report:

> "Service has recovered for measured traffic classes and counters returned to baseline. The root-cause fix is deployed, yet validation has not covered zone C or sessions lasting over 2 hours; follow-up items remain open with named owners and exit criteria."

This is far more accurate than "will never recur." Decision-makers can close the impact incident per policy while preserving the **risk register and action items**, without pressuring engineers to certify unmeasured conditions.

## 17. 15-Step Workflow: From Emergency Restoration to Root-Cause Validation

This sequence separates **impact assessment**, **mitigation**, **mechanism proof**, **root-cause repair**, **validation**, and **learning**. Each step yields a verifiable artifact, not merely a shell command.

1. **Define symptom and impact:** client cohort/site, timestamps, DNS/FQDN, IP family, protocol/port, transaction, verbatim status/error, request/attempt denominators, business impact.
2. **Select safe evidence sources:** client logs, LB/frontend, firewall/VPN, cloud routes, backend sockets, JVM/app, downstreams; note clock sync, sampling, and coverage gaps.
3. **Build before/after timeline:** triggers/changes/routes/BGP/GC/resource events, error-rate onset, and actions taken; avoid assuming correlation equals causation.
4. **Assess mitigation need:** error budget/SLO, urgency, blast radius, security, owners; apply runbook-backed mitigations under proper authority if needed.
5. **Document post-mitigation status:** which traffic recovered, which errors remain, active workarounds/exceptions and expiries; keep root-cause actions open.
6. **Locate the first non-advancing hop:** DNS, forward route, firewall/NAT, TCP reply, TLS, HTTP handler, backend dependency; match exact 5-tuples/request IDs.
7. **List falsifiable hypotheses:** e.g., missing return route, conntrack exhaustion, cert SAN mismatch, PMTU blackhole; list supporting/counter-evidence and low-impact tests for each.
8. **Confirm mechanism with multi-point data:** forward/return paths, counters/packet captures/logs, exact source/zone, NAT translations, time windows; state uncertainty if gaps remain.
9. **Design the targeted fix:** smallest viable change, source of truth, config tests, owner/review, security invariants, capacity impact, and versioning.
10. **Prepare rollback pre-deploy:** snapshots/diffs, checkpoints, backout procedure, executor, trigger thresholds, and caveats for non-instant state/TTL/convergence.
11. **Deploy with canary/scope:** approved change window, restricted AZ/client/path, avoid changing unrelated variables.
12. **Validate core function immediately:** DNS/forward/return/TCP/TLS/HTTP/gRPC, large payloads/long-lived streams per fault; test from affected clients and backends.
13. **Validate safety and non-regression:** allowlists/denies, mTLS/cert checks, unaffected tenants/AZs/IP families, resource headroom, new/old connections, retries.
14. **Monitor through trigger conditions:** sustained load, cache TTLs, NAT accumulation, HA, cert renewal, streaming idle, or deploy cycles; note what couldn't be tested.
15. **Report honest status and hand off:** `restored`, `mitigated`, `fix applied`, `validated`, `remaining risks`; root-cause evidence, action items, owners/dates, rollback, and lessons learned.

### 17.1. Operational Decision Tree

~~~mermaid
flowchart TD
    A["User-facing outage"] --> B["Impact / scope / security"]
    B --> C{"Known mitigation<br/>approved & low-risk?"}
    C -- "Yes" --> D["Mitigate + log workaround/rollback"]
    C -- "No" --> E["Targeted diagnostics / escalation"]
    D --> F{"Affected real transactions<br/>actually recovered?"}
    F -- "No" --> E
    F -- "Yes" --> G["Report SERVICE_RESTORED,<br/>root cause remains open"]
    E --> H["Correlate DNS->TCP->TLS->HTTP,<br/>forward/return evidence"]
    G --> H
    H --> I{"Failure mechanism backed by<br/>evidence & falsifiers?"}
    I -- "Not yet" --> J["Hypothesize + safe test,<br/>do not claim root fixed"]
    J --> H
    I -- "Yes" --> K["Design smallest corrective change,<br/>canary + rollback"]
    K --> L["Change approved"]
    L --> M{"Positive/negative matrix<br/>exact client/route/load?"}
    M -- "Fail" --> N["Roll back/escalate,<br/>gather evidence"]
    N --> H
    M -- "Pass" --> O["Monitor full trigger window<br/>& telemetry coverage"]
    O --> P{"Sufficient durability<br/>& security proof?"}
    P -- "Not yet" --> Q["Restored/monitoring,<br/>follow-up owner + gap"]
    P -- "Yes" --> R["Root fix validated,<br/>close corrective action per policy"]
~~~

### 17.2. Recognizing When Root Cause Remains UNKNOWN

Suppose errors vanish after a rollback, yet no packet capture exists from the outage window. Record:

~~~text
SERVICE IMPACT: RESTORED for affected partner site (observed)
MITIGATION: rollback route change (approved and documented)
ROOT CAUSE: SUSPECTED more-specific route causing return asymmetry
EVIDENCE: timing, route diff, after-rollback SYN-ACK path
GAP: no pre-rollback packet capture or FIB snapshot at failing hop
FOLLOW-UP: reproduce route selection in lab + peer review route tests
CORRECTIVE STATUS: NOT YET VALIDATED
~~~

**Never promote "suspected" to "confirmed" simply because a root-cause story sounds plausible.** This matters especially when multiple routes, ACLs, or versions changed close together during a severe customer impact; honest reporting tells future responders what to measure if it recurs.

### 17.3. Hallmarks of a Credible Root-Cause Fix Conclusion

A **"root cause fix validated"** conclusion holds weight when backed by:

- **A failure mechanism matching prior evidence**, reproduced or verified safely in a suitable environment without causing an outage.
- **A corrective change targeting that mechanism**, not merely softening symptoms.
- **Positive tests** across failing traffic classes and **negative tests** ensuring security policies didn't unintentionally open.
- **Sustained tests/monitoring** covering the trigger: load, TTL, idle threshold, failover, state accumulation, or renewal.
- **Regression tests** for previously healthy paths, with an owner and rollback.
- **Explicit limitations** stating untested conditions, avoiding "100% guaranteed never to recur."

## 18. Twelve Scenarios: Recovered, But Is the Root Cause Fixed?

### Case A — Restarting DNS Resolver Clears NXDOMAIN

**Scenario:** An office DNS resolver returns NXDOMAIN for `api.example.test`; temporarily pointing clients to a backup resolver restores API calls. The original resolver restarts and then returns the right A record.

**Mitigation/Restoration:** Switching resolvers or restarting restored **part of client lookups**, without isolating whether NXDOMAIN came from **negative caching, zone forwarding, config reload, DNSSEC validation, or authoritative data**.

**Root-cause evidence:** Upstream/authoritative query traces, answers from exact clients/resolvers, SOA/negative TTL, pre-restart resolver cache diagnostics/logs, config diffs, and zone update timestamps. Without pre-restart evidence, the cause may stay **UNCONFIRMED**.

**Fix and validation:** Fix proven zone/forwarding/automation faults, test A/AAAA and positive/negative answers across **real resolvers/caches/sites** past TTL/caching windows while keeping DNS security intact. A direct `dig` against authoritative servers does not prove client caches work.

### Case B — Shifting to Backup VPN Restores TCP

**Scenario:** On-prem site A sends SYNs to a cloud backend but gets no SYN-ACKs. Shifting `10.20.0.0/16` onto Tunnel-B makes new TCP connects pass; Tunnel-A still reads UP in the control plane.

**Mitigation:** Rerouting minimized disruption in measured scope and bypassed the suspected path.

**Root hypothesis:** Wrong return FIB/VRF on Tunnel-A, asymmetric firewall, or IPsec selectors missing the translated prefix; IKE/BGP status alone cannot tell.

**Evidence:** Bidirectional TCP captures, gateway NAT mappings, effective return routes from backend to post-SNAT source, Child SA byte counters, and selected/propagated BGP prefixes. If a more-specific return `/24` hits another firewall, that is the mechanism to fix.

**Permanent validation:** Fix route policy/propagation under review, run controlled TCP/TLS/HTTP tests from site A **across path A**, including failover/return and negative policies. Tunnel-B working never proves Tunnel-A is fixed.

### Case C — Flushing Conntrack Restores Egress for One Hour

**Scenario:** A NAT gateway stops allocating mappings during heavy short-lived connections. After authorized state flushing, new connections pass; an hour later under load, failures return.

**Mitigation:** Clearing the state table freed temporary headroom, risked dropping active flows, and erased evidence; never use this as routine troubleshooting.

**Root hypothesis:** Retry storms, missing connection reuse, session leaks, NAT port exhaustion, or undersized tables for traffic patterns.

**Evidence:** Allocation failure counters, table occupancy vs. max, NAT pool/ephemeral port pressure, churn/timeouts, HTTP pool metrics, and packet drops. Separate **Linux `nf_conntrack` fullness** from **managed-NAT per-public-IP port exhaustion**.

**Fix and validation:** Fix the churn/connection lifecycle or capacity per data, monitor **sustained load and session age** past the prior failure threshold, and confirm zero recurring allocation errors. Never call it "root fixed" just because CPU/conntrack looks low right after reset.

### Case D — Widening Firewall Source CIDR Stops Timeouts While Breaking Security

**Scenario:** Partner `198.51.100.40` connecting to backend TCP/443 hits deny. A temporary `0.0.0.0/0` allow makes HTTPS pass.

**Mitigation:** Connectivity returned, yet opening the entire Internet is a severe **security regression** that can violate access contracts.

**Root hypothesis:** Actual post-NAT source IP differs from allowlist, NACL ephemeral return deny, wrong rule priority/zone, or misconfigured policy source CIDR.

**Evidence:** Firewall decision logs matching pre/post-NAT tuples, rule ID/priority, and return routing; LB/packet captures confirming the hop traversed. Never deduce "narrow source CIDR was sole fault" solely because allow-all passed.

**Corrective validation:** Approved least-privilege allow for exact source/service; **authorized positive** passes and **unauthorized negative** denies; keep TLS/WAF strict. Attach an expiry and owner to any temporary exception while it exists.

### Case E — Raising HTTP Proxy Timeout Cuts 504s

**Scenario:** Backend gRPC/HTTP calls take 5–8 seconds during DB pool saturation. Raising proxy timeout from 3s→12s cuts 504s, yet client p99 climbs and server pending queues grow.

**Mitigation:** Longer timeouts let some requests finish, **without fixing backend congestion**; they consume more sockets/threads and can exceed caller deadlines.

**Root hypothesis:** Slow DB, locks, connection leaks, retry storms, pool sizing, or event-loop blocking.

**Evidence:** Client deadlines, proxy upstream timings, backend queues/active workers, Hikari/DB pending counts, traces, and TCP data paths; distinguish slow processing from idle timeout mismatches.

**Fix and validation:** Fix code/queries/pool lifecycle/concurrency budgets per evidence; test p95/p99, error rates, throughput, queue growth, and memory under equivalent load. Adjusting timeout contracts may align with **business reality** without proving root cause vanished.

### Case F — Health Checks Green After Draining One Backend

**Scenario:** LB target B2 returns 502/503 while B1/B3 are healthy. Draining B2 drops global errors to 0%. B2 is replaced on another node and stays healthy.

**Mitigation:** Removing B2 from user traffic cuts errors without distinguishing **Pod/process bugs, node CNI/iptables, AZ network policy, or runtime resource exhaustion**.

**Evidence:** Target-specific latency/status, per-node/Pod routes/policies, backend socket/process logs, version/restart correlation, source/target selection, and B2-specific packet captures. If B2 was already deleted, flag the evidence gap.

**Fix and validation:** If node-specific, fix CNI/firewall/routes across the node group and test cross-node; if version-specific, roll back/patch code and validate all replicas post-rollout; if a leak, soak across uptime/load. **Rescheduling to a healthy node is a workaround** unless the old fault is proven eliminated.

### Case G — TCP SYN Succeeds, Yet VPN Uploads Hang

**Scenario:** 1 KiB health GET returns 200, while 3 MiB POST times out after enabling IPsec NAT-T. Ops temporarily disables large uploads to keep small calls alive.

**Mitigation:** Restricting upload sizes/paths cuts impact, yet **the upload business feature remains broken**.

**Root hypothesis:** Underlay PMTU/ICMP blackhole, encapsulation overhead, wrong TCP MSS, or app upload/body limits.

**Evidence:** Inner/outer packet sizes, TCP DF/MSS/Seq/Ack/retransmits, ICMPv4 Fragmentation Needed or IPv6 PTB, app processing logs, and size-dependent failure threshold. Never diagnose MTU from a ping timeout if ICMP Echo is filtered.

**Fix and validation:** Fix PMTUD/encapsulation/allowed ICMP or related config once verified; test **large TCP data, UDP/QUIC if used**, HTTPS uploads/downloads, and IPv4/v6 on the real path. MSS clamping helps TCP, **not UDP/QUIC**.

### Case H — Certificate Rolled Back and HTTPS Recovers

**Scenario:** Deploying a new cert causes Java clients to throw `PKIX path building failed`; rolling back to the old cert restores requests. Automation had omitted the intermediate chain on one LB listener in zone C.

**Mitigation:** Cert rollback restored client trust during the emergency; the old cert may still be **nearing expiry**.

**Root evidence:** SNI/ALPN, chain served by the exact LB frontend, certificate SAN, client trust behavior, deployment manifest/config diff; compare zone C against healthy zones.

**Fix and validation:** Fix chain packaging/selection and test cert rotation pipelines, canaries, and expiry alerts using **real Java/browser client trust stores** across all listeners and zones. Never disable hostname/CA checks or treat a single `openssl s_client` chain output as enough for all clients.

### Case I — gRPC Stream Reconnects After LB Restart

**Scenario:** A gRPC bidirectional stream drops every ~60 seconds idle. Restarting the LB temporarily restores streams; an hour later the issue repeats.

**Mitigation:** Reconnects recover workflow continuity, yet periodic interruptions persist; final operation success hides latency, retries, and broken streaming continuity.

**Root hypothesis:** Idle timeout mismatch across LB/proxy/client/server, incompatible keepalive policies, or stream backpressure; inspect stream/connection logs.

**Evidence:** Connection duration, FIN/RST/GOAWAY/gRPC status, HTTP/2 PINGs, proxy idle/read timeouts, client/server keepalives, and real packet timelines. Never change all timeouts simultaneously.

**Fix and validation:** Align idle/keepalive/deadline contracts with capacity and security; test streaming **across multiple idle-threshold cycles**, cancellations/reconnects, and leak-free sockets alongside per-method errors/latency. Unary healthchecks alone are insufficient.

### Case J — Public DNS Updated, Yet Clients Keep Stale Cache

**Scenario:** Authoritative A record moved to `203.0.113.20`; some customers keep hitting old `203.0.113.21` for 30 minutes. Ops checks authoritative DNS, sees the right IP, and closes the ticket.

**Mitigation:** Keeping the old frontend running or routing traffic temporarily (if safe and approved) protects clients with stale caches.

**Root hypothesis:** TTL/negative caching or cached DNS in apps/browsers/recursive resolvers, rather than ongoing authoritative errors.

**Evidence:** DNS answers/TTLs from exact clients/resolvers, actual TCP destination IPs, split-horizon views, expiry times, and errors by region/client stack.

**Fix and validation:** Fix publication/rollover runbooks and overlapping endpoint availability, validating **across TTL/cache milestones** alongside live HTTPS; never demand every client flush cache instantly. "Authoritative is right" is part of a fix, **not user recovery**.

### Case K — NAT/Firewall HA Failover Drops Old Sessions

**Scenario:** After failover F1→F2, new TCP sessions succeed while existing HTTP/2/TLS connections reset. Connect success dashboards recover, yet streaming clients keep hitting errors.

**Mitigation:** Client reconnects restore app operation, yet **fail to prove stateful HA**, and reconnect storms add load.

**Root hypothesis:** Unsynced NAT translations/session state, return path hitting a stateless/different firewall, or failover lacking session preservation.

**Evidence:** Pre/post original/translated tuples, conntrack/session ownership, TCP RST/FIN, HA sync metrics, BGP/route updates, and surviving vs. reconnected sessions.

**Fix and validation:** Implement session sync or graceful reconnect per SLA; run an approved HA test checking **existing and new connections**, gRPC streaming, return paths, and unauthorized denies. Never call HA "fixed" solely because new TCP connects pass.

### Case L — Error Rate Drops to Zero Because Collector Died Mid-Outage

**Scenario:** During a 90-second peak, backend metrics and logs vanish; dashboards report zero errors. Clients and LBs still report timeouts. Later, logs arrive delayed or dropped from agent queue overflow.

**Mitigation:** Apps rerouted and served clients; the observability pipeline also needs fixing if it is required to detect incidents.

**Root evidence:** Independent client/LB counters, agent/exporter queues/drops, scrape `up`/target inventory, `event_time` vs. `ingest_time`, flow log coverage, and missing samples.

**Fix and validation:** Fix the **application network** fault per its mechanism; fix **monitoring blindness** with pipeline resilience and missing-data alerts. Never declare recovery when both numerator and denominator dropped to zero.

### Decision Matrix: Temporary Actions vs. Missing Proof

| Case | What Made the Service "Look Fixed" | Requirement to Claim Root Remediation |
| --- | --- | --- |
| A | Switch resolver / restart cache | Fix zone/forwarding/negative cache and test past TTL |
| B | Reroute to Tunnel-B | Fix path A/return mechanism and validate path A |
| C | Flush conntrack | Zero allocation failures under sustained churn |
| D | Open firewall to all networks | Least-privilege allow + negative security pass |
| E | Increase proxy timeout | Backend/DB/queue bottleneck resolved, p99 meets target |
| F | Drain backend B2 | Config/version/node fault isolated and fixed |
| G | Serve small payloads only | Required large TCP/UDP payloads pass PMTU |
| H | Roll back cert | Renewal/chain/SNI pipeline and all clients pass |
| I | Restart LB | Long-term stream idle/keepalive contract validated |
| J | Authoritative A updated | Client/resolver caches and live connections match |
| K | HA passes new sessions | Old/new sessions, failover, SYN-ACK state validated |
| L | Dashboard shows zero 5xx | Both telemetry completeness and app SLI verified |

## 19. Analysis and Validation Design Exercises with Solutions

### Exercise A — Is Restart a Root-Cause Fix?

**Prompt:** A NAT gateway logs 180 allocation failures/s at 40,000 active mappings. Response team restarts the gateway per procedure; failures drop to 0 and 10 new TCP requests pass. After 45 minutes, mapping count hits 40,000 again and errors return. Classify the action and name at least two checks to find the root cause.

**Solution:** Restart is **temporary restoration/mitigation**, not a root fix, because the same mechanism **recurs upon state accumulation**. Inspect allocation failures by NAT pool/IP/port/protocol, connection churn and session age, client retry/reuse behavior, connection lifecycles, and resource caps. Corrective action may fix a connection leak, timeout mismatch, or proven capacity sizing. Validation must span **the duration and load that previously produced 40,000 mappings**, not just 10 SYNs post-restart.

### Exercise B — New BGP Tunnel Works; Is the Old Path Fixed?

**Prompt:** Site A hits TCP timeouts using Tunnel-1; switching to Tunnel-2 restores HTTPS/200. Both IKE SAs are established and both BGP peers show `Established`. On-call reports "VPN root cause fixed." True or false?

**Solution:** **Insufficient.** Tunnel-2 proves a **workaround** serving that specific transaction. Inspect Tunnel-1 effective FIB/route selection, post-NAT return source, SA selectors, firewall states, and dataplane counters, plus failover behavior. While Tunnel-1 remains broken, report **mitigated by reroute**. Root remediation requires fixing Tunnel-1's mechanism and validating forward/return paths via authorized tests.

### Exercise C — Does One Ping Suffice to Close an Incident?

**Prompt:** After editing an NACL, an engineer successfully pings `10.20.2.80` from the VPN gateway. Partner client `10.10.1.25` previously timed out calling HTTPS/443. What is the minimum adequate check?

**Solution:** Ping is only ICMP from the **gateway source**, differing in client source, zone, and TCP port. Test from the **exact partner client** to FQDN/IP on TCP/443, checking TLS SNI/cert/HTTP business requests; verify SYN/SYN-ACK/return and pre/post-NAT tuples via captures/flow logs. For stateless NACLs, check egress replies to the client's **ephemeral destination port**. Run negative security tests to ensure denied sources stay blocked. A passing ping is narrow evidence, insufficient to close the incident.

### Exercise D — HTTP 504 Drops After Increasing Timeout

**Prompt:** Proxy timeout is 3s while backend DB query p99 is 6s. Raising timeout to 10s cuts HTTP 504 from 15% to 1%, yet end-to-end p99 climbs from 3s to 8s. Can this be called root-fixed?

**Solution:** **No** if the root cause is slow DB or pool exhaustion. Timeouts only shift **where errors trigger**, reducing 504s while forcing users to wait longer and holding resources. Assess request budgets/DB performance, slow queries, active/pending pools, queue time, deadlines, and retries. Root fixes address query/resource contention, and validation measures **correctness, latency, error rate, and throughput/capacity**, not HTTP status alone.

### Exercise E — Assigning Three Statuses Along a Timeline

**Prompt:** (1) 10:00 BGP outage; (2) 10:05 traffic shifted to backup, customers served; (3) 11:00 primary route policy fixed; (4) 11:10 route lookup on primary looks right; (5) live traffic not yet tested on primary pending test window approval. Assign statuses.

**Solution:**

~~~text
10:00  IMPACT_ACTIVE
10:05  SERVICE_RESTORED via WORKAROUND_ACTIVE
11:00  FIX_APPLIED_PENDING_VALIDATION
11:10  ROUTING_CONFIG_VERIFIED (single layer)
       ROOT_CAUSE_FIX_NOT_YET_END_TO_END_VALIDATED
~~~

A valid effective route is necessary but insufficient for **TCP/TLS/HTTP**, return paths, and firewall state; the impact incident may close per policy while the backup holds, keeping an owned corrective follow-up open rather than claiming "permanent fix confirmed."

### Exercise F — Firewall Fix Passes Functionally While Failing Security

**Prompt:** During an incident, an NACL changes from allowing partner `198.51.100.0/24` to allowing `0.0.0.0/0` on TCP/443; partner HTTP calls all pass. An engineer marks "validation PASS" because users can connect again.

**Solution:** Only the **functional positive test** passed; **security acceptance FAILS** for opening inbound access beyond contract. Check actual post-NAT/LB source CIDRs, NACL/SG/firewall rule priorities, and return routing; propose an approved least-privilege change. Run authorized positive and negative tests, verify no unintended backend exposure, and track/remove temporary exceptions with owner/expiry. Never treat "no abuse observed" as security proof.

### Exercise G — DNS TTL and Observation Window

**Prompt:** After fixing an authoritative DNS record, resolver R1 still returns the old IP for 20 minutes while R2 returns the new IP. The team runs one `curl` from a host on R2, gets 200, and closes the ticket. What must be verified to claim customers recovered?

**Solution:** Verify DNS answers/TTLs on **R1 and affected resolvers/clients**, actual TCP destination IPs, A/AAAA/split DNS, and SNI/TLS/HTTP as caches refresh; if clients still hit the old IP, maintain a valid old frontend/route workaround if design permits. Corrective action fixes **record publication/rollover/TTL strategy** and observes across the relevant caching horizon; one R2 success only proves the R2 path.

### Exercise H — Error Rate Drops to Zero with Zero Requests

**Prompt:** Pre-failover, proxy logs 600 req/s and 60 errors/s (10%). After isolating a backend, dashboards show 0 errors/s while traffic simultaneously drops to 0 req/s; customers still time out at clients. Is "100% recovered" accurate?

**Solution:** **False.** `failed/total` at the proxy has a **zero denominator**, so it is neither 0% nor 100% availability. Traffic may be dropping **before the proxy** or telemetry/sources may be down. Check client connect attempts, LB/firewall telemetry, target selection, exporter `up`, and DNS. Only when **representative user operations** succeed again does evidence support recovery in scope.

### Exercise I — Comparing a 5-Minute Average to a 4-Second Outage

**Prompt:** A service steadily receives 100 req/s over 60 seconds. A total outage occurs for 4 seconds; all other requests pass. Compute the one-minute failure rate. Can this rate be used to deny customers experienced a 100% outage for 4 seconds?

**Solution:**

~~~text
Total requests  = 100 * 60 = 6,000
Failed requests = 100 *  4 =   400
One-minute error rate = 400/6,000 = 6.67%
Within the 4-second outage = 100% error rate
~~~

The two numbers describe two different **temporal scopes**. A 60-second dashboard average can read ~6.67% even when **100% of requests failed during 4 seconds**. When validating post-fix, inspect **exact time buckets and transaction layers**; never call a diluted spike "green."

### Exercise J — What Do 0 Errors in 100 Probes Prove?

**Prompt:** After a route change, a single synthetic source runs 100 TCP/HTTPS requests with zero errors. Can we assert failure probability is 0% for all clients?

**Solution:** **No.** Assuming independent Bernoulli trials under representative identical conditions, the one-sided 95% upper bound is roughly **3/100 = 3%** (rule of three), not 0. Because all probes used **one source/path**, generalization across ISPs, AZs, IPv6, and long-lived sessions is invalid; do not extrapolate this bound to the whole population. Use a coverage matrix and longer real-traffic monitoring matched to the trigger.

### Exercise K — Route Rolled Back, Yet Old Sessions Do Not Recover

**Prompt:** A PBR edit caused replies to traverse stateless/unmatched firewall F2. Rolling back PBR makes new TCP connects pass, yet old HTTP/2 sessions reset and some clients haven't reconnected. Is the root cause fixed? Is impact over?

**Solution:** PBR rollback **may** have fixed forwarding for **new connections**, yet **user impact is not fully over** while existing sessions remain broken or un-reconnected. Report separately: `ROUTE_POLICY_RESTORED`, `NEW_CONNECTIONS_PASS`, `LONG_LIVED_SESSIONS_IMPACTED`. Verify NAT/conntrack sync, session recovery/keepalives, reconnects, request correctness, and keep monitoring. Process-prevention follow-ups on PBR review remain open.

### Exercise L — A Change Touches DNS, TLS, and HTTP Simultaneously

**Prompt:** One deploy updated DNS A, the LB certificate, and the backend image; TLS handshake failures began right after. Rolling back all three cleared the errors. Can we assign root cause to the certificate?

**Solution:** **Not uniquely.** Simultaneous rollback changed multiple variables. Inspect client TLS alerts/handshake traces, SNI/SAN/chain/trust stores, actual DNS destinations, LB listener/target choices, and config diffs. Use staging/canaries to isolate components safely; never re-break production clients merely to prove causality. Mark **root cause suspected** when only correlation exists.

### Exercise M — When Does a Temporary Mitigation Expire?

**Prompt:** An incident was mitigated via a firewall exception allowing `198.51.100.40/32`. The owner discovers that IP is a temporary NAT egress that may rotate in 48 hours. The team wants to keep the rule indefinitely because "errors stopped."

**Solution:** Every exception needs an **owner, justification, authorized source identity, expiry, review trigger, monitoring, and least privilege**; never keep it solely because errors are silent. Verify partner egress IP contracts, cert/mTLS/API auth if used, NAT changes, and security logs, then replace with the approved target-architecture policy. If the exception expires pre-fix, use a **valid continuation/rollback plan**, never widening network CIDRs unilaterally.

### Exercise N — From Temporary Restoration to Complete Root-Fix Validation

**Prompt:** A gRPC service disconnects after 60 seconds idle through an L7 proxy. Auto-reconnect keeps users moving. Investigation confirms the proxy's 60s idle timeout mismatches the keepalive/stream contract, and an approved config fix is deployed. Design the final validation suite.

**Solution:** Separate **(a) reconnect mitigation** from **(b) timeout contract remediation**. The validation suite covers:

1. Holding a stream idle **longer than the old threshold** under valid keepalive policy, checking HTTP/2 PING/GOAWAY/FIN/RST/deadlines.
2. Streaming **real messages, backpressure, and resume**, not just unary healthchecks.
3. **New and existing connections** across real proxy targets and AZs, not one instance.
4. Client retries/reconnects, operation correctness, and socket/resource counts under sustained traffic.
5. Intact TLS/mTLS/security identity verification without bypassing authentication.
6. Rollback criteria, coverage/time windows, p95/p99, disconnect rates, and pending requests; note limits if live failover couldn't be tested.

If all criteria pass within scope without recurring disconnects, report **corrective change validated for that scope**, without claiming no stream anywhere can ever fail.

### 19.1. Quick Reasoning Check: Ten Statements

| Statement | True/False and Why |
| --- | --- |
| "First request after restart passed, so root cause is fixed" | **False**; mechanism, load, TTL, and session age remain untested |
| "Early mitigation can be right even when RCA is incomplete" | **True**, if authorized, risk-balanced, and evidence is preserved |
| "BGP peer Established proves the return path is right" | **False**; route propagation/FIB/ACLs/state can still fail |
| "HTTP/200 on /health suffices for POST business endpoints" | **False**; workloads, side effects, and dependencies differ |
| "Approved changes still need rollback plans" | **True**; well-reviewed changes carry unforeseen risks |
| "Increasing retries can cut final failures while raising attempts/load" | **True**; track denominators and retry budgets |
| "Zero requests means error rate is definitely 0%" | **False**; zero denominator is undefined |
| "MSS clamping handles all UDP/QUIC PMTU issues" | **False**; MSS applies only to TCP |
| "Service restoration can be reported separately from RCA validation" | **True**; statuses and evidence thresholds differ |
| "Negative security tests belong in firewall remediation validation" | **True**; access boundaries must stay enforced per contract |

## 20. Validation Record, Incident Closure Criteria, and Takeaways

A strong incident report lists more than "commands run"; it tells future readers **who was impacted, which mechanisms were tested, restoration status, and remaining workarounds**, even when root cause is not yet fully confirmed.

### 20.1. Investigation and Remediation Record Template

~~~text
Incident ID / severity / incident commander / owner / timezone:
Start, detection, mitigation, restoration, and validation timestamps:
Customer symptom: verbatim error/status/deadline/latency:
Affected business transaction: URL/route/method, correctness:
Traffic population: user operations vs attempts, counts, SLI:
Client cohort/ISP/site/partner, source/egress IP, IPv4/IPv6:
Topology: DNS -> LB -> firewall/NAT/VPN/CNI -> backend -> dependency:
Frontend FQDN, A/AAAA, TTL/caches, real/virtual destination IP:
Original/translated TCP or UDP 5-tuple at relevant hops:
Forward/return FIB/route/PBR/BGP, tunnel/attachment, firewall state:
TLS SNI/SAN/CA/ALPN/mTLS and HTTP/gRPC request or stream IDs:
Packet and log evidence: source/hook/interface, time, sampling/drop:
Metric evidence: request volume, error numerator/denominator:
Latency: p50/p95/p99 and method/region/backend breakdown:
Change history: IDs/diffs, time, rollout, unrelated concurrent changes:
Technical failure mechanism: CONFIRMED / SUPPORTED / UNKNOWN:
Trigger vs contributing factors vs observability gaps:
Evidence for each causal link; counter-evidence and uncertainty:
Mitigation/workaround performed; approval; security implications:
Restoration scope: which clients/flows and timestamp proven:
Temporary exception owner/expiry/monitoring and removal criteria:
Corrective change ID/owner, exact resource, version, approval:
Pre-change snapshot, rollback procedure and quantitative triggers:
Canary cohort, affected-source positive tests, negative security tests:
Coverage matrix: zone/node/ISP/IP family/protocol/payload/idle/load:
Monitoring window and why sufficient for incident trigger:
Post-change metrics, packet captures and functional outcomes:
Uncovered conditions and residual risks:
Final impact status and permanent correction validation status:
Follow-up tickets, named owners, test/automation/alert work:
Date/time of next reassessment or scheduled operational review:
~~~

### 20.2. Separating Restoration and Root-Fix Milestones

Time metrics like **MTTR/MTTD/RTO** must match organizational definitions; "time to restore" and "time to repair" are sometimes both called MTTR yet **do not necessarily end at the same timestamp**.

~~~text
T0 = 09:00  User impact begins
T1 = 09:03  On-call detects incident
T2 = 09:08  Mitigation enabled (reroute approved)
T3 = 09:10  Affected clients end-to-end restored
T4 = 11:00  Root cause evidence confirmed
T5 = 15:00  Corrective route/policy change deployed
T6 = 17:00  Validation window complete for chosen scope

Impact duration as observed = T3 - T0 = 10 minutes.
Time from detection to restoration = T3 - T1 = 7 minutes.
Root-cause correction time != initial service restoration time.
~~~

This timeline is illustrative. **RTO** is usually a predefined business recovery target; measured comparisons must follow exact SLO/incident policy definitions. Never confuse **targets** with **actual measurements**. **RPO** governs acceptable data loss in disaster recovery and is not a default metric for validating TCP connectivity bugs.

### 20.3. Checklist for Closing User Impact

- Impacted client/route/IP family scope is clearly stated, not just "service green."
- Request volume and client success/failure evidence are trustworthy; no **zero denominators** or dead telemetry collectors.
- **Positive probes** from exact affected sources and business transactions pass, including response correctness for stateful operations.
- **Unauthorized paths** remain blocked, cert verification/mTLS intact, and no out-of-contract temporary exposure persists.
- Served regions/backends/versions and corresponding return paths work; unverified regions are flagged.
- Active workarounds/reroutes/exceptions are documented with owner, expiry, and monitoring.
- No significant error trend breaches SLO/incident policy over the defined window, accounting for ingestion lag and sampling.
- Stakeholders understand **impact restored** does not mean corrective work is done if open items remain.

### 20.4. Checklist for Certifying Root-Cause Remediation

- Mechanism is described at the **exact layer and hop**: DNS cache/record, effective route, firewall/NAT state, PMTU, TCP, TLS, LB, JVM/app/DB.
- **Pre-change data** or lab reproduction/counter-evidence strongly links symptom→mechanism.
- The change targets the proven mechanism, not merely state resets, higher timeouts, or backend avoidance.
- **The same trigger** was safely tested: TTL/idle timeout, NAT churn, route failover, large payloads, scaling, or cert rotation.
- Positive/negative security tests and regression checks on previously healthy flows pass targets.
- Monitoring window spans adequate **duration and traffic** for the old mechanism to resurface, with matching metric/trace/capture evidence.
- Rollback was procedurally checked; existing connections/caches are not assumed to revert instantaneously.
- Confidence level, residual risks, gaps, and owners are documented, avoiding promises of "will never recur."

### 20.5. Three-State Reporting Template

~~~text
STATUS=SERVICE_RESTORED
  Affected partner source 198.51.100.40/32:
  DNS A/AAAA, TCP/443, TLS and HTTP/200 business request pass
  from 10:10 UTC; actual client error rate/denominator recorded.

MITIGATION=ACTIVE
  Traffic rerouted from VPN Tunnel-A to Tunnel-B by approved change.
  Tunnel-A remains excluded; owner and expiry/review documented.

ROOT_CAUSE=SUPPORTED_HYPOTHESIS
  Suspected more-specific return route via stateful Firewall-C.
  Evidence: route diff + after-reroute two-way TCP pcap.
  Missing: failing-hop packet/flow capture before reroute.

CORRECTIVE_CHANGE=PENDING_VALIDATION
  Route policy fix reviewed; no approved path-A test yet.
  Requires controlled end-to-end test + return route/state checks.

RISK=KNOWN
  Existing long-lived sessions may need reconnect on failback.
  Negative security tests and IPv6 were not yet covered.

FOLLOW_UP
  Owner, exact change ID, rollback, next permitted test window.
~~~

Status labels are **examples**, not mandatory incident tool enums. What matters is being able to **report service restoration and pending root correction side by side** without contradiction.

### 20.6. Five Questions Before Clicking "Resolved"

1. **Which customers actually recovered?** Do you have exact-path request/connection evidence under real load, or only internal probes?
2. **What evidence proves the root mechanism?** Do before/after counters/packets/logs support it, or only post-restart correlation?
3. **What remains temporary?** Backup routes, NAT resets, firewall allows, DNS bypasses, cache fallbacks, retries, long-lived session recovery?
4. **How do we know it won't recur under old triggers?** Did you verify TTL, idle, load, payload size, failover, cert renewal, or thread/state buildup?
5. **Are security and business logic intact?** HTTPS identity, unauthorized-source denies, data correctness, p99/SLI, resource headroom, risk owners?

If answers 2 or 4 are missing, you may **close customer-impact response per policy** while keeping the root-fix/follow-up ticket open; never mark permanent fix validated.

### 20.7. Key Takeaways

**Temporary recovery answers "within what scope is the service running again?"; root-cause remediation answers "what mechanism caused the fault, how was it removed, and how is that proven?"** A restart, failover, DNS bypass, LB target swap, timeout bump, firewall opening, or pool expansion can **cut impact immediately**, yet may merely reset state, steer around the broken path, or hide symptoms. Lower impact does not prove the causal mechanism was fixed.

**Validation must be both positive and tightly scoped.** Passing TCP handshakes do not prove TLS/HTTP; passing HTTP healthchecks do not test business transactions; passing IPv4 does not prove IPv6; zero 5xx without traffic is not health; valid forward routes do not guarantee return paths through stateful firewalls/NAT. State **client source, destination, protocol, packet/request ID, timestamp, sampling, test conditions, and remaining risks** with every claim.

In **NETWORK_TROUBLESHOOTING**, follow **approved mitigation when needed → preserve evidence → isolate failing hop via DNS/IP/route/TCP/TLS/HTTP and logs/pcaps → verify mechanism with falsifiers → apply narrow fix with canary/rollback → re-measure real traffic, load, and security → monitor across trigger recurrence cycles → report service restoration and permanent remediation separately**. Until causal evidence and path-wide validation exist, **never call a passing restart or green dashboard a root-cause fix**.
