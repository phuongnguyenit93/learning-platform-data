# Organizing an Incident Troubleshooting Session from Hypothesis to Evidence and Recovery Verification

## Learning Objectives

After this lesson, you will be able to:

1. **Coordinate an end-to-end network incident troubleshooting session** from intake, symptom/scope definition, hypothesis formulation, evidence collection, mitigation, and root-cause remediation through recovery verification and handoff.
2. Clearly assign roles—**incident commander, operator, evidence recorder, subject-matter expert, communications owner, and change approver**—matching incident scale; one person may wear multiple hats provided responsibilities and stop gates remain explicit.
3. Turn “the network is flaky” into **reproducible conditions and measurement targets** specifying source, destination, protocol, IP family, time window, request ID, error rate, and user impact.
4. Write **hypotheses with testable predictions**, select the lowest-impact discriminating probe, and avoid altering multiple variables simultaneously.
5. Gather and correlate evidence from **DNS, routes/FIB, NAT/firewall, TCP/UDP, TLS, HTTP/gRPC, proxies, backends, packet captures, and logs**, covering both request and response paths.
6. Maintain a UTC session timeline distinguishing **events, observations, interpretations, and conclusions**, while disclosing missing-data, sampling, and clock-skew limits.
7. Decide between **continued observation, in-scope hypothesis rejection, requesting further evidence, mitigation, canary fixes, or rollback** via explicit gates.
8. Prove recovery across **the exact failing cohort**, comparing before/after under identical units and denominators while verifying alternate paths, other clients, old/new sessions, and regressions.
9. Complete handoff, runbook updates, action items, owners, and closure criteria without claiming root cause prematurely when evidence is thin.
10. Practice a full end-to-end network drill using evidence cards, timelines, scenario questions, scoring rubrics, and reusable report templates.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. It builds a disciplined diagnostic workflow from symptom and scope analysis through DNS, IP, routing, TCP, TLS, HTTP, and log/packet inspection—**isolating by evidence rather than editing configuration by guesswork**.

> **Safety principle:** This is a simulated exercise. FQDN `api.example.test`, IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, request IDs, and figures are all synthetic and never target production services. Run tests solely against authorized endpoints with valid auth and minimal traffic. Never scan IP ranges, flood, induce packet drops, disable firewalls/TLS verification, delete DNS records, restart Pods, reroute traffic, or capture sensitive production payloads outside permissions and change control.

## 1. How Does an Incident Session Differ from a Command Checklist?

### 1.1. A Session Has Inputs, States, Outcomes, and Accountable Roles

An engineer can run `ping`, `dig`, and `curl`, see them pass, and assume everything is fine—yet users still hit failures, stale TCP sessions keep resetting, or errors affect only one backend.

A **disciplined troubleshooting session** must answer:

- **What:** Which exact layer shows the symptom? Timeout at DNS, TCP, TLS, or HTTP/gRPC?
- **Who/where:** Which user cohort, tenant, region, source IP, NAT pool, or backend is impacted?
- **When:** First-known bad, current state, baseline, time window, and timezone?
- **Hypothesis:** Which mechanisms fit the facts, and what does each predict?
- **Evidence:** Which check confirms or refutes that mechanism, and where is it measured?
- **Decision:** Keep measuring, apply approved mitigation, run a scoped fix, or roll back?
- **Verification:** When is evidence sufficient to declare recovery, rather than celebrating one green request?
- **Handoff:** What risks stay open, what data is missing, and who owns follow-ups?

### 1.2. The Diagnostic Loop

~~~text
  SYMPTOM / IMPACT
           |
           v
   DEFINE COHORT + WINDOW
           |
           v
   FORMULATE H1/H2/H3
           |
           v
   PICK ONE DISCRIMINATING CHECK
           |
           v
    EVIDENCE + LIMITATIONS
           |
           v
        UPDATE H
        /   |   \
       v    v    v
  SUPPORT REJECT UNKNOWN
      |     |     |
      +-----+-----+
            |
            v
     ENOUGH BASIS TO CHANGE?
       /             \
      NO              YES
      |                |
  MEASURE/ESCALATE   APPROVAL/CANARY
                       |
                       v
                   VALIDATION
                       |
                  PASS / FAIL
                   |      |
                   v      v
                MONITOR  ABORT/ROLLBACK
                   |
                   v
             REPORT/HANDOFF
~~~

Note: `SUPPORTED` or `REJECTED_IN_SCOPE` branches do not imply “every path verified.” One incident can harbor two independent causes in two cohorts, or a mitigation can restore service before root cause is proven.

### 1.3. Consistent Session States

| State | Achieved | Does not imply |
| --- | --- | --- |
| `DETECTED` | Failure signal and initial scope observed | Root cause known |
| `TRIAGING` | Impact, event unit, and time window defined | Full logs across every hop obtained |
| `INVESTIGATING` | Actively testing hypotheses | Every H has been tested |
| `MITIGATED` | Impact measurably reduced | Root cause fixed |
| `REMEDIATING` | Rolling out an approved fix | All canaries passed |
| `VERIFYING` | Measuring recovery and regressions | Ready to close immediately |
| `RECOVERED_IN_SCOPE` | Affected cohort meets success gates | Whole platform risk-free |
| `MONITORING` | Watching stability and recurrence | Follow-ups completed |
| `CLOSED` | Closure criteria and handoff met | No postmortem required |
| `BLOCKED/ESCALATED` | Missing permissions/logs/owner; handing off | Safe to guess in place of evidence |

### 1.4. Why “Changing One Config to Test” Derails Sessions

Tweaking DNS TTL, firewall allow rules, LB target weights, TCP MSS, and TLS truststores together can make symptoms vanish, leaving **zero certainty about which variable mattered**. Worse, it can:

- Mask the underlying fault so the outage returns once caches or flows shift.
- Degrade security posture (disabling hostname verification/mTLS).
- Shift load onto an overloaded backend or break active sessions.
- Corrupt timelines and packet evidence mid-investigation.
- Trigger side effects in IPv6, other regions, or tenants outside the original cohort.

Keep every change justified, scoped, snapshotted beforehand, approved, canaried, metered, and reversible—instead of “tweaking knobs until `curl` turns green.”

## 2. Roles, Cadence, and Session Artifacts

### 2.1. Minimum Roles and Accountabilities

| Role | Responsibility | Rule |
| --- | --- | --- |
| Incident commander (IC) | Prioritizes impact, aligns hypotheses/decisions, assigns tasks, enforces gates and status | Need not run every command personally |
| Diagnostics/operator | Reads live config, runs authorized probes, logs raw outcomes | Never mutates production unilaterally |
| Evidence recorder/scribe | Maintains UTC timeline, E-IDs, H-IDs, sources, uncertainty, and change events | Never infers beyond what the observer reported |
| Network/SRE SME | Collects DNS/IP/route/NAT/TCP/MTU/LB evidence | Separates logical vs physical paths |
| Application/PKI SME | Inspects TLS/SNI, HTTP/gRPC, app logs/DB, clients/retries | Avoids blaming “the network” blindly |
| Communications owner | Sends crisp updates covering status/impact/next update window | Shares only evidenced facts |
| Change owner/approver | Reviews scope, rollout, abort criteria, and rollback | Enforces separation of duties where required |

In smaller incidents, one person may serve as IC + scribe, yet **whoever holds change approval authority** remains explicit. On crowded calls, ensure two people never edit the same target concurrently without coordination.

### 2.2. Suggested Session Rhythm (Not Rigid SLAs)

| Phase | Goal (not a hard deadline) | Concrete artifact |
| --- | --- | --- |
| Spin-up | Intake symptom, open incident ID, assign roles and impact | Incident brief |
| Rapid triage | Lock user cohort, event unit/window, top suspects | Baseline / initial H-list |
| Directed investigation | Run discriminating checks, record results and falsifiers | Evidence register + updated H-list |
| Decision | Mitigate / gather more evidence / canary fix / escalate | Decision log |
| Execution | Apply approved change, monitor effect | Audit trail + actual effective config |
| Verification | Affected cohort + negative regressions + long-lived paths | Verification worksheet |
| Wrap-up | Handoff, open risks, action items, timeline | Incident report |

Durations flex with severity and access. Never force an artificial “fix in 10 minutes” rule that skips change control.

### 2.3. Bridge Discipline: One Speaker, One Testable Claim

Strong bridge update:

> “E-07: From 03:20 to 03:25 UTC, gateway East recorded 120/800 upstream connection attempts to Pod B timing out at TCP connect; Pod A saw 3/790 on the same route. Counters are unsampled (`sampled=false`). Hypothesis H2 ‘Pod B path fault’ is prioritized; firewall vs return path remains unknown. I propose inspecting B's flow logs before considering any restart.”

Weak bridge update:

> “Pod B looks laggy. Let's restart it.”

Always tag statements as `OBSERVED`, `SUPPORTED`, `NOT_TESTED`, or `REJECTED_IN_SCOPE`. Silence on a bridge never equals change approval.

### 2.4. Four Core Session Documents

1. **Incident brief:** who/where/when/impact/metrics.
2. **Hypothesis board:** H-ID, prediction, test, result, status, owner.
3. **Evidence & decision log:** E-ID, observer, raw query/bundle link, limitations, UTC timestamp, change/gates.
4. **Verification & handoff:** before/after, affected cohort, regressions, new/existing sessions, owners, next actions.

All four can live inside a single access-controlled ticket/doc. Never paste raw PCAPs, access tokens, or private keys into public channels.

## 3. Simulated Prompt: Intermittent HTTP 504 on One Backend After Failover

### 3.1. Initial Prompt (Deliberately Insufficient to Conclude)

On hypothetical date **2026-12-08**, an API intermittently returns HTTP 504 for `https://api.example.test/v1/orders` from several branch clients over VPN. The global dashboard still shows high overall success while a subset of users reports timeouts. Two backends `app-A` and `app-B` sit behind a regional load balancer serving that route. Near the start of failures, both a VPN/NAT gateway failover and a backend revision rollout occurred.

~~~text
Branch clients
   |
   | DNS A/AAAA api.example.test
   | IPv4 over enterprise VPN or dual-stack direct
   v
Corporate egress / NAT / IPsec VPN
   |
   v
Cloud regional HTTPS gateway (VIP 203.0.113.20)
   |
   +---- app-A: 10.40.5.10:8080 (AZ-a, revision r42)
   |
   +---- app-B: 10.40.6.20:8080 (AZ-b, revision r42/r43?)
           |
           v
      Shared DB/cache
~~~

**Note:** This diagram shows the **assumed path**, unconfirmed by actual client sockets or gateway target logs. Client→gateway may use IPv6 in some cases while gateway→backend uses IPv4; reports must record address family per leg.

### 3.2. Initial Ticket Handed to the Team

~~~yaml
incident_id: LAB-NET-20261208-013
reported_at: "2026-12-08T03:24:00Z"
initial_symptom: "Some users experience HTTP 504 or timeouts"
url: "https://api.example.test/v1/orders"
first_known_failure: "around 03:20Z, clock unverified"
suspected_scope: "branch-east via VPN"
error_rate_global: "0.8% per dashboard, event unit unclear"
recent_changes:
  - "VPN gateway failover around 03:18Z"
  - "Backend rollout r43 around 03:19Z"
known_good: "One curl from an SRE laptop returned HTTP 200"
missing:
  - "Actual remote IP and IP family of failing requests"
  - "Gateway response origin, upstream target, and request IDs"
  - "NAT/conntrack state, forward/return path"
  - "Client final outcomes vs retries"
  - "Effective backend revision during incident window"
~~~

**Task:** Do not declare root cause from “a failover happened right before errors” or “laptop curl passed.” Start with event definitions and direct evidence from the **affected cohort**.

### 3.3. Predefined Drill Success Criteria

A learner/team passes by producing:

- Failure rates stating **numerator/denominator** for logical requests and/or gateway attempts in exact windows.
- A table of ≥3 hypotheses with **falsifiable predictions**, results, and statuses.
- A flow diagram recording source/destination IPs, NAT stages, IP families, and request/response hops.
- At least two independent evidence sources (client/gateway, network flow/PCAP, backend logs).
- A **controlled, read-only** verification check holding non-tested variables steady.
- A scope-bounded root-cause candidate, or a justified reason for **withholding certainty**.
- A mitigation/fix proposal specifying owner, approval, abort gates, and rollback (no live production runs required).
- A verification plan separating **new connections, existing sessions, user-facing outcomes**, regressions, and monitoring.
- A handoff-ready status report, timeline, and open risk register.

This lesson assesses **diagnostic methodology**, not lucky guessing before seeing evidence cards.

## 4. Session Initialization and Defining What to Measure

### 4.1. First Five Triage Questions

1. **Who** is failing (client/tenant/branch/source NAT/ISP/client version) and who has verified it?
2. **What** is the exact failure: DNS, TCP connect/refused, TLS, HTTP 504, gRPC deadline, or app timeout? Are request IDs and exception chains captured?
3. **Where:** FQDN, port, actual remote IP, backend/AZ, network namespace, proxy/VPN/route, IPv4/IPv6?
4. **When:** UTC incident window, last-known-good/first-known-bad, recent deploys/failovers, clock sync?
5. **How much:** failed/total logical requests, failed/total upstream attempts, user-visible p95/p99, retries, and business impact?

Never answer with guesses like “all of branch-East is broken” after one user report, or “DNS is OK” from a single post-outage `nslookup`.

### 4.2. Counting Final Requests vs Upstream Attempts Properly

~~~text
Logical request R-42 from branch-East
  Attempt 1 -> backend B -> gateway timeout
  Attempt 2 -> backend A -> HTTP 200
  Final response: 200, high latency
~~~

- User-facing: `0 failed / 1 logical request`.
- Upstream attempts: `1 failed / 2 attempts`.
- Backend B: `1/1`, backend A: `0/1`.
- One TCP connection can multiplex many HTTP/2 streams, creating yet another denominator.

A 0.8% global dashboard rate can mask an 18% failure rate on one backend or region. Always record **metric source, unit, numerator, denominator, exact UTC window, sampling policy, and retry behavior**.

### 4.3. Initial Triage Snapshot

| Field | Initial value | Status |
| --- | --- | --- |
| FQDN/route | `api.example.test/v1/orders` | From ticket; verify against app config |
| Source | `branch-east` clients | Egress public IP unknown |
| Destination | Gateway VIP `203.0.113.20:443` | Needs actual socket logs |
| Backends | A/B | Requests hitting B not yet proven |
| Symptom | HTTP 504 + client timeouts | Needs response-origin separation |
| Window | `03:20–03:30Z` | Estimated |
| Global failure rate | `0.8%` | Unit/sampling unknown |
| Client IP family | Unknown | Must not be inferred from A/AAAA |
| VPN failover | `~03:18Z` | Temporal correlation only |
| Deployment `r43` | `~03:19Z` | Temporal correlation only |
| User impact | Unknown | Needs logical request & client counts |

Never promote “failover caused the outage” into facts before proving return-route/NAT/session impact.

### 4.4. UTC Timestamps and Clock Uncertainty

~~~text
Client log:  2026-12-08T10:21:03.100+07:00
Gateway log: 2026-12-08T03:21:03.090Z
Backend log: 2026-12-08T03:21:03.160Z
~~~

Those share the exact same UTC minute rather than sitting 7 hours apart. A 10–70 ms cross-host offset **is not automatically latency** unless NTP/PTP sync accuracy is known; rely on monotonic elapsed durations on a single host. Separate event time, ingestion time, and observation time, and never treat `first-known-failure` as absolute outage start time.

### 4.5. Escalating by Impact and Change Authority

If checkout or payment paths fail, escalate severity per policy even when overall global percentages look small. Support channels, IC, and service owners need **verified current impact** immediately—never wait for confirmed root cause before alerting stakeholders. Whenever firewall/routing/PKI edits or sensitive payloads arise, only authorized owners act under formal approval.

## 5. Building a Falsifiable Hypothesis Table Before Running Commands

### 5.1. Anatomy of a Well-Formed Hypothesis

Every hypothesis needs:

1. **Mechanism:** which component or hop produces the symptom?
2. **Prediction:** if true, what **must** logs, counters, packets, or traces show?
3. **Discriminating test:** which low-impact read-only observation separates it from rivals?
4. **Falsifier:** which observation rules out the mechanism for the **target cohort and window**?
5. **Scope & limits:** which cohorts remain unmeasured or confounded?
6. **Owner:** who holds permission to inspect evidence or execute tests?
7. **Status:** `NOT_TESTED`, `SUPPORTED`, `REJECTED_IN_SCOPE`, `INCONCLUSIVE`, `CONFIRMED_IN_SCOPE`.

Never write “H1: network glitch” or “H2: firewall issue” without specific observables and falsifiable predictions.

### 5.2. Initial H1–H7 Hypothesis Board for the Lab Case

| H | Suspected mechanism | Prediction if true | Discriminating check | Initial status |
| --- | --- | --- | --- | --- |
| H1 | Resolver returns DNS NXDOMAIN/SERVFAIL or stale IP | Failing requests lack a valid remote IP and fail pre-TCP | Client DNS/cache logs and actual socket IP | `NOT_TESTED` |
| H2 | IPv6 path or client Happy Eyeballs stalls | Failures cluster on initial IPv6 attempts or one AAAA VIP while IPv4 passes independently | Per-attempt family/remote IP, same-source `curl -4/-6` | `NOT_TESTED` |
| H3 | VPN failover drops return route or conntrack state | SYNs reach gateway yet SYN-ACKs or responses fail to return for affected 5-tuples | Pre/post-NAT flow logs, two-ended captures, return FIB | `NOT_TESTED` |
| H4 | LB routes failing requests disproportionately to `app-B`/AZ-b | Per-target failure rate spikes on B while A on matching routes/timing stays low | Gateway upstream target+flags, Pod UID, route/revision | `NOT_TESTED` |
| H5 | Invalid TLS SNI/chain/CA | TLS verification fails/alerts **before** HTTP, tied to specific SNI/IP | Gateway/client TLS logs, cert chain matching IP/SNI | `NOT_TESTED` |
| H6 | Backend B `r43` stalls on DB connection pool exhaustion | Gateway delivers requests to B, app spans block on DB pool past deadline, correlating with revision/rate | Correlated app trace R-ID, active/pending DB pool, HTTP upstream timeout | `NOT_TESTED` |
| H7 | Gateway timeout/queue limit is overly aggressive | App finishes processing yet gateway cuts off earlier; per-try deadline or local proxy overflow fires | Gateway config, response flags, per-hop timing, app completion | `NOT_TESTED` |

**Note:** Hypotheses are not always mutually exclusive. H4 identifies *where requests went*, H6 explains *why B slowed down*, and H7 explains *why slowness surfaced to clients as HTTP 504*. Meanwhile H3 aligns chronologically with the VPN failover yet lacks packet proof.

### 5.3. Narrow Predefined Falsification Conditions

- H1 (“R-42 failed DNS so it got 504”) is refuted if R-42 shows client→gateway TCP/TLS established, a gateway request ID, and a backend attempt. That does **not** rule out DNS failures for other users.
- H2 (“all errors sit on the IPv6 leg”) is refuted if identical signatures occur on verified IPv4 flows—without clearing independent IPv6 failures elsewhere.
- H3 (“SYNs drop before reaching B”) is refuted for R-42 if backend B logs receiving the HTTP request—without clearing VPN/return issues on other flows or persistent SSH sessions.
- H5 (“gateway→backend TLS failed”) is refuted if that leg uses plain HTTP and B proves HTTP receipt; client→gateway TLS must still be verified separately.
- H6 is **not** refuted by `GET /health` returning 200 on B: a health handler may never touch the DB pool.
- H7 (“all 504s stem from local proxy queue overflow pre-selection”) is refuted if gateway selects B, dispatches the request, and hits an upstream response timeout—even if timeout tuning still amplifies user-visible 504s.

**Crucial rule:** “No errors seen in logs” counts as negative evidence **only** if logging covers the exact target/window/filter, is unsampled, faces no ingest lag, and propagates request IDs end-to-end. Missing telemetry yields `INCONCLUSIVE`, never `REJECTED`.

### 5.4. Measurement Prioritization Rules

A strong check:

- Cleanly **discriminates** among surviving hypotheses.
- Inspects **existing telemetry** before injecting fresh probe traffic.
- Minimizes impact, required privileges, and cost.
- Features explicit PASS/FAIL criteria, reproducibility, and an identifiable observer.
- Avoids altering multiple configs/variables at once.
- Unlocks a clear next decision (retain H, reject H, escalate, or canary).

For example, if gateway access logs retain `upstream_target`, `response_flags`, and `duration` per request ID, analyzing them separates H4/H6/H7 far faster than flooding the VIP with pings. If the remote IP is still unknown, inspect client socket logs and DNS/caches before running external path probes.

### 5.5. Tracking Hypothesis Evolution Over Time

~~~yaml
hypothesis_id: H6
description: "Backend B r43 waits excessively on DB connection pool"
status: NOT_TESTED
scope:
  route: "/v1/orders"
  source: "branch-east"
  backend: "Pod UID unverified"
  window_utc: "[03:20,03:30)"
prediction:
  - "Matching request ID appears in gateway and app B"
  - "Gateway dispatches request and hits upstream timeout after configured deadline"
  - "App trace shows elevated DB pool wait and late completion"
safe_tests:
  - "Read gateway target/timeout flags"
  - "Read app traces and DB pool gauges"
  - "Compare B r43 vs A r42 for identical method/window"
falsifiers:
  - "Failing requests never reach B"
  - "B finishes and replies well before gateway deadline, transport loses reply"
limitations:
  - "If logs are sampled or clocks skew, expand evidence"
owner: "service SRE + application owner"
~~~

An H entry transitions from `NOT_TESTED` → `SUPPORTED` → `CONFIRMED_IN_SCOPE`, or gets rejected. **Preserve full history** so downstream responders understand why direction shifted rather than erasing earlier disproven hypotheses.

## 6. Choosing Observation Units and Correlating Evidence Across Hops

### 6.1. Separating Physical/Logical Hops

~~~text
Logical user request R-42
  Client TCP C1 -> HTTPS gateway: 203.0.113.20:443
     Gateway upstream attempt U1 -> B: 10.40.6.20:8080
       Application handler -> DB connection pool wait
     Gateway returns 504 after timeout
  Optional client retry R-42/U2 -> A: 10.40.5.10:8080 -> 200
~~~

One logical request can generate **two upstream attempts** over distinct TCP sockets or long-lived HTTP/2 streams. Where proxies terminate TLS, client IP family need not match upstream IP family, and gateway HTTP 504 does not mean the backend app emitted 504.

### 6.2. Key Fields to Join Client, Gateway, and Backend

| Field | Example | Why it matters |
| --- | --- | --- |
| `logical_request_id` | `R-42` | Links user outcome across retries |
| `gateway_request_id` | `gw-419` | Links client→gateway with upstream |
| `attempt_id` | `U1`/`U2` | Prevents miscounting retries |
| `timestamp/event_time` | `2026-12-08T03:22:05Z` | Orders timelines with clock caveats |
| `source_ip:port` | `198.51.100.44:51002` | Tracks NAT/return flows |
| `dest_ip:port` | `203.0.113.20:443` | Actual socket endpoint |
| `upstream_target` | `10.40.6.20:8080` | Distinguishes app A vs B |
| `backend_pod_uid` | `UID-B-21` | Avoids reused Pod IP confusion post-rollout |
| `revision/zone` | `r43`/`AZ-b` | Separates release vs zone confounders |
| `client_ip_family` | `IPv4` | Family on client→gateway leg |
| `upstream_ip_family` | `IPv4` | Family on gateway→B leg |
| `response_origin` | `gateway-local` | Distinguishes gateway vs backend 504 |
| `response_flags` | `UT` (proxy-specific example) | Upstream timeout vs connect/overflow |
| `duration/deadline` | `1000ms` | Compares app spans vs gateway limit |
| `retry_attempt` | `1`/`2` | Separates initial failure from retried success |

Not every stack exposes all fields; mark `UNKNOWN` rather than inventing values. External internet headers can be spoofed; prefer gateway/trace IDs generated internally and protect PII.

### 6.3. Evidence Register Template

| E-ID | Observer/source | UTC window | Finding | Limitations |
| --- | --- | --- | --- | --- |
| `E-01` | Client SDK logs | `03:20–03:30` | Requests and final statuses | Verify retries/sampling |
| `E-02` | Resolver logs | `03:22` | A/AAAA records and TTL | Client app cache differs |
| `E-03` | Gateway access/metrics | `03:20–03:30` | Per-upstream target, 504/flags | Proxy-local vs backend status |
| `E-04` | Backend B tracing | `03:21–03:26` | Handler/DB pool spans | Sampling and clock skew |
| `E-05` | VPN/NAT flow logs | `03:18–03:30` | Pre/post-NAT tuples, verdicts | Aggregated counters |
| `E-06` | Safe client probe | `03:25` | DNS/TCP/TLS/HTTP phase timings | Does not represent all users |
| `E-07` | Deployment audit | `03:19` | Revision `r43` rollout target | Temporal correlation only |
| `E-08` | Controlled canary | Post-approval | Same route, fix vs baseline | Traffic mix/volume diffs |

Every `E-ID` must reference a real evidence bundle or saved query in an RBAC-controlled system, never freehand operator prose. Document tool versions, filters, timestamps, exit codes where applicable, packet loss, and log completeness.

### 6.4. Missing Telemetry Can Mimic Packet Drops

If the client receives HTTP 504 while backend B shows zero matching request IDs, consider:

- Gateway never dispatched the upstream request (no healthy target, circuit breaker, connect timeout).
- Request went to A or another target, or Pod B restarted with a new IP.
- Proxy rewrote headers or sampling dropped the trace.
- App access logs are disabled, delayed in ingest, or dropped.
- Request hit B and crashed before logging.
- Query used the wrong timezone, namespace, or filter.

Therefore check **gateway target selection** plus logs tied to exact UID/revision/time. Never declare “packets dropped between gateway and B” purely because one app log search returned empty.

### 6.5. Computing Error Rates Properly

\[
\operatorname{error\_rate} = \frac{\text{failed eligible events}}{\text{all eligible events}}
\]

Illustrative calculation:

~~~text
Gateway upstream attempts:
  app-A 4 / 500 = 0.8% failed
  app-B 96 / 480 = 20% failed

User logical requests:
  final errors 18 / 1600 = 1.125%

Global service SLO:
  must use same logical-event definition and actual total traffic.
~~~

Never substitute `20% app-B attempts` as `20% users failed`; client SDK retries can mask failures while raising latency. An ejected backend recording `0 errors / 0 attempts` is **`N/A`**, not `0% healthy`.

### 6.6. Controls and Confounding Variables

If B sits in `AZ-b` **and** only B runs `r43`, backend, zone, and revision are confounded variables. Separate them by testing the same revision in another AZ or old revision in the same AZ via an **authorized** canary, or inspect the app's failure mechanism directly.

Other confounders include client SNAT pools, IPv4 vs IPv6, HTTP method, payload size, gRPC vs HTTP/1.1, connection reuse, peak traffic timing, DB replicas, and cache HIT/MISS ratios.

Never average rates across cohorts with unequal denominators, treat `0/4 errors` as proof of zero fault, or extrapolate population error rates from error-biased sampled traces.

## 7. Observation Toolkit: Choosing by Layer and Scope

### 7.1. Tool Capability and Limitation Map

| Layer | Common tools | Key metrics to record | Does not prove on its own |
| --- | --- | --- | --- |
| DNS | `dig`, `getent`, `Resolve-DnsName` | Resolver/TTL/A/AAAA and timestamp | App actually used that IP |
| IP/route | `ip route get`, `ip rule`, `Find-NetRoute` | Live source/next hop/interface/FIB | Return route or historical state |
| TCP | `ss`, `Test-NetConnection`, `tcpdump` | 5-tuple/SYN/SYN-ACK/RST/timers | TLS or HTTP succeeded |
| VPN/flow | Tunnel counters, NAT/conntrack, cloud flow logs | Forward/return mappings/verdict | Application processed request |
| TLS | `openssl s_client`, JSSE/gateway TLS logs | SNI/chain/verification/alerts | Business HTTP success |
| HTTP | `curl`, gateway/app access logs | Remote IP, status, timing, response origin | Whole backend/region healthy |
| gRPC/HTTP2 | App traces, Envoy/gRPC logs | Method, `grpc-status`, stream/deadline | TCP broken just because RPC failed |
| Backend | Pod UID/revision, app logs/DB pool metrics | Handler latency/queue/pool wait | WAN is fault-free |
| Correlation | Tracing/metrics, E-ID register | Shared ID/attempt/time across hops | Causality without controls |

### 7.2. Quick Source and Network Namespace Check

In a read-only Linux environment with tools installed:

~~~bash
date --iso-8601=seconds
hostname
ip -br addr
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

Inspect `source`, interface, default route, VRF/policy tables, and IP family **inside the exact namespace where the app runs**. A laptop outside VPN or another container sees different routes/proxies/DNS; matching FQDNs never guarantee matching CDN PoPs or remote IPs.

### 7.3. DNS: Comparing Lookups Against Actual Socket IPs

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

`dig` and `getent` can follow different paths, while apps/JVMs/proxies carry separate caches. Log the actual `remote_ip` from sockets, `curl`, or gateway logs. Never mark H1 “globally rejected” just because a fresh DNS query returns a healthy A record.

### 7.4. HTTPS Checks: Separating Address Family and Phases

Read-only authorized GET endpoint example:

~~~bash
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'

curl -6 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative milestones**, not independent durations; subtract carefully only on single fresh connections. `http_code=000` indicates no valid HTTP response received rather than server status 000. `curl` may use different proxies or SSL backends from the production app—record proxy, CA trust, actual remote IP, and family.

### 7.5. Pinning IP While Preserving Hostname/SNI and TLS Verification

~~~bash
curl -v \
  --resolve 'api.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

This pins the **client-facing endpoint IP** while preserving `api.example.test` for URL/SNI/`Host`/hostname verification (on direct paths). It neither forces an LB to pick backend B nor validates DNS resolver behavior. Behind a CONNECT proxy or anycast CDN, actual upstream routing/PoPs may still differ—check output closely. Never substitute IP-literal URLs + spoofed Host headers for TLS testing, or run `curl -k` to “fix” certificate errors.

### 7.6. TCP Sockets and Path Checks

~~~bash
ss -tn
ss -tin
ss -s
tracepath -4 203.0.113.20
~~~

`ss` exposes local TCP sockets and kernel retransmits/timers; forwarded gateway flows require conntrack/flow logs. `tracepath`/traceroute ICMP replies/filters/ECMP diverge from application TCP paths and do not pinpoint drops conclusively. Avoid continuous polling under traffic constraints.

### 7.7. TLS Verification Control with Exact SNI and Hostname

~~~bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

`openssl` uses its own trust roots/provider; `CONNECTED` does not mean chain validation succeeded unless verify outcome and hostname match pass. When 504s occur **after** clean client→gateway TLS, never swap CAs blindly before checking whether gateway→backend even speaks TLS.

### 7.8. PowerShell and Windows: Checking from the Exact Client Host

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration -All
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

`Test-NetConnection` opens a **brand-new TCP socket**, proving nothing about TLS/HTTP or warm connection reuse. Browsers may use DNS-over-HTTPS, and corporate PAC/NRPT/VPN policies diverge from a PowerShell session. Windows host commands also do not reflect apps running inside WSL, Docker, or Hyper-V.

In Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; invoke `curl.exe` when available for libcurl syntax:

~~~powershell
curl.exe -4 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:203.0.113.20" -o NUL "https://api.example.test/health"
curl.exe -V
~~~

`curl.exe -V` identifies its TLS backend (Schannel/OpenSSL), HTTP/2 support, and differences from Java/browsers. Keep certificate verification enabled; never use `-k` for fake greens.

### 7.9. Kubernetes: Service VIP Is Not the Backend Pod

With authorized read-only RBAC:

~~~bash
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get deployments -n shop
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get pods -n shop -o wide --show-labels
~~~

Inspect Pod UIDs, creation timestamps, revisions, node/AZ placement, Ready states, and IPv4/IPv6 EndpointSlices. Pod IPs recycle across rollouts; correlate via UID + time. `kubectl get pods` never proves the gateway selected B; inspect proxy upstream target logs/traces.

Where Istio sidecars and tools/RBAC are available:

~~~bash
istioctl proxy-status
istioctl proxy-config endpoints ingress-gw-example -n shop
istioctl proxy-config clusters ingress-gw-example -n shop
~~~

Command syntax and output vary by version/mode (ambient/waypoint differ). `SYNCED` does not guarantee live requests succeeded to backends. Never launch privileged debug Pods or unauthorized production `kubectl exec` sessions.

### 7.10. Multi-Point Packet Capture

~~~text
C1 Branch client / VPN inner endpoint
  -> C2 VPN egress NAT (pre/post translation)
  -> C3 Regional HTTPS gateway VIP 203.0.113.20
  -> C4 Gateway upstream to B 10.40.6.20:8080
  -> C5 Pod B to DB dependency
  -> Return path (source/destination reversed with NAT)
~~~

A CDN/gateway terminating TLS/TCP opens a **fresh** upstream connection with a new 5-tuple and potentially different address family. Never compare client TCP sequence numbers directly against backend B across a proxy.

Bounded interface capture example (authorized):

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 203.0.113.20 and tcp port 443'

sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 10.40.6.20 and tcp port 8080'
~~~

`-c 120` caps packet counts yet will not auto-stop on quiet links without a runbook timer. Snaplen 96 can still retain sensitive metadata; store PCAPs strictly under RBAC and retention rules. Account for capture drops, NIC offloads, inner/outer VPN interfaces, NAT rewrites, and ECMP.

### 7.11. Reading Packets Without Over-Claiming

| Pattern | Hint | Additional proof needed |
| --- | --- | --- |
| SYN, no SYN-ACK | Route/firewall/return/listener | Two-ended C2/C3 captures, NAT state |
| SYN/SYN-ACK/ACK then HTTP 504 | Client TCP succeeded | Gateway response origin, upstream phase |
| Gateway sends bytes to B, B ACKs | B's kernel TCP received bytes | App handler/queue/response logs |
| App replies past gateway deadline | Slow app processing or downstream wait | Traces, DB pool, timeout config |
| Retransmits on large payloads only | PMTU/MSS/loss/congestion | ICMP PTB, packet sizes, path captures |
| Reused C1 fails, fresh C2 passes | Connection reuse/NAT/state aging | Connection generations/5-tuples |
| TLS alert pre-HTTP | PKIX/SNI/mTLS/protocol mismatch | Peer TLS logs and actual cert |
| Proxy 503 no healthy upstream | LB health/ejection/overflow | Target selection/response flags |

An unseen packet does not prove a firewall DROP if capture tapped the wrong interface/namespace, missed translated NAT tuples, encountered ECH/TLS encryption, or suffered kernel drops. Kernel TCP ACKs never prove the application handler completed.

### 7.12. TCP, TLS, and HTTP Are Three Distinct Checkpoints

- TCP 3-way handshake validates **that flow/hop**; proves neither TLS nor HTTP.
- TLS handshake + hostname verification validates **that TLS leg**; proves nothing about backend business logic.
- HTTP 200 on `/health` does not exercise DB queries, POST writes, tenant isolation, or long-lived streams.
- gRPC `grpc-status=OK` verifies RPC semantics; HTTP/2 status 200 alone never guarantees gRPC success.
- User-facing HTTP 200 achieved via retries still adds latency, load, and duplicate-write risks.

Never cite `ping PASS` or one `curl GET /health PASS` to dismiss intermittent HTTP 504 reports.

## 8. Lab Evidence Cards: Reveal Sequentially and Update Hypotheses

All cards below contain **simulated data**. During tabletop drills, the scribe should reveal the next card only after the team records updated hypotheses, preferred checks, and falsifiers. The goal is practicing **evidence-driven decisions**, not peeking ahead at the answer.

### Card E-09 — Gateway Target Counters

~~~text
Observer: gateway-east, route GET /v1/orders
UTC window: [03:20,03:30)
Unit: upstream attempt; unsampled counters (lab assumption)

Target A 10.40.5.10:8080:
  4 failures / 500 attempts = 0.8%
Target B 10.40.6.20:8080:
  96 failures / 480 attempts = 20.0%

B failure class: upstream request/response timeout (example UT flag)
Gateway per-try deadline: 1000 ms
~~~

**Question:** Does H4 gain evidence? Yes: attempts to B suffer elevated error rates. However, it **does not** yet distinguish B app bugs, AZ networking, DB stalls, DNS, or VPN. We still need response origin, upstream connectivity to B, and app traces.

### Card E-10 — Single Request Reaches B Yet Gateway Times Out

~~~text
Gateway R-42 / attempt U1:
  selected target B, upstream TCP established
  request forwarded at 03:22:05.100Z
  gateway local 504 at 03:22:06.100Z (1000ms from its timer)

Application B trace with matching U1:
  request handler started at about 03:22:05.11xZ
  DB connection pool acquisition wait ~1320 ms (monotonic duration)
  handler completed ~1600 ms after app receipt
~~~

**Question:** Does H3 (“gateway SYN never reached B”) still explain U1? No—app B received the request. Mark only `REJECTED_IN_SCOPE` for that specific mechanism on U1. H6 matches the latency trace; verify across matching sources/window and inspect live pool config.

### Card E-11 — Separating DNS/TCP/TLS on Request U1

~~~text
Client R-42 DNS cache: api.example.test A -> 203.0.113.20
Actual client->gateway peer: 203.0.113.20:443, IPv4
Client->gateway TCP: established
Client->gateway TLS: handshake and hostname verification PASS
Gateway->B: plain HTTP/TCP to 10.40.6.20:8080
Gateway: HTTP 504 after upstream response deadline
~~~

**Question:** Should we import CAs or strip AAAA records to fix U1? No. U1 cleared client DNS, TCP, and TLS cleanly. Other clients/flows still merit checks if showing distinct signatures; never declare all IPv6/TLS healthy from U1 alone.

### Card E-12 — How Do NAT/VPN/Source Networks Factor In?

~~~text
Client branch-east egress after SNAT: 198.51.100.44
For U1: gateway received HTTP request, then sent to B
B app confirmed matching request ID U1
Branch-west also had some slow B requests at similar time
Branch-east traffic had a higher share assigned to B
~~~

**Question:** Was VPN failover the direct root cause of U1? No evidence indicates packets dropped prior to B on U1. VPN failover could still have triggered **a separate incident** for SSH or warm flows, so reject H3 only specifically for U1 without dismissing all return-path issues.

### Card E-13 — Backend Revision and DB Pool

~~~text
Backend B:
  Pod UID: B-2026, revision r43
  Effective DB pool max active: 4
  DB pool active ~= 4, pending acquisitions elevated
  GET /v1/orders p99 handler duration > 1600 ms
Backend A:
  Pod UID: A-2026, revision r42
  Effective DB pool max active: 32
  Pending acquisitions near zero for same request class
Change audit:
  r43 applied to B at 03:19Z
  Config diff: DB pool max active 32 -> 4
~~~

**Question:** What can we say now? Strong coherent evidence supports H6: pool limit changed, pool saturates, and traces capture wait durations. Rollout timing aligns with a concrete config diff; still run controlled canary validation and confirm traffic-mix equivalence before asserting confirmed root cause.

### Card E-14 — Approved Canary in Simulated Environment

~~~text
Approved lab change LAB-C07:
  Restore backend B DB pool maximum from 4 to 32
  Scope: staging/canary only, no simultaneous DNS/VPN/LB/TLS changes
  Workload: limited read-only GET /v1/orders
  Before: B pool wait p95 ~940 ms, response deadlines exceeded
  After:  B pool wait p95 ~18 ms, no canary deadline violations

Abort gates:
  DB overload, new 5xx/latency regressions, DB connection pressure
Rollback:
  Approved, safe previous configuration; capacity review required
~~~

**Question:** Can H6 move up in confidence? Within the **canary scope**, strong evidence exists given matched workload/DB/deployment state and a single-variable edit. Do not equate canary pass with production recovery; run production acceptance gates.

### Card E-15 — Simulated Production Recovery Window

~~~text
Approved rollout of corrected DB pool config to B: 03:35Z
Validation window: [03:37,03:57) UTC, unsampled gateway counters

Target A: 3 failed / 510 attempts = 0.59%
Target B: 4 failed / 520 attempts = 0.77%
Client final errors: 7 / 1650 logical requests = 0.42%

Before:
  Target B 96 / 480 attempts = 20%
  Client final errors 18 / 1600 requests = 1.125%

B pending DB pool acquisitions returned near preincident baseline.
No significant new regression seen in monitored nonaffected cohorts.
~~~

**Question:** Is recovery 100% absolute? No. You may state error rates returned near baseline **within the measured cohort/window**, with denominators, sampling, traffic mix, LB selection, and rollback gates verified. Inspect 504s, retries, p99, and non-affected cohorts instead of quoting `0.77%` alone.

### Card E-16 — Unresolved Gaps

~~~text
Still unknown/not verified:
  Existing SSH/gRPC sessions across the earlier VPN failover
  Why release r43 mistakenly reduced max DB connections from 32 to 4
  Long-lived streaming session recovery after correction
  Full client-side telemetry sampling coverage for all tenants
~~~

**Question:** Should we mark these `REJECTED`? No—record `NOT_TESTED/INCONCLUSIVE`, owners, and evidence required. An incident can recover for HTTP requests while retaining follow-ups on session continuity and release controls.

### 8.1. Card Reveal Cadence for Objective Practice

After each card, the IC asks the team:

1. What was **directly observed**? Are units/denominators and observers clear?
2. Which H rose or dropped in confidence? Can any H be marked `REJECTED_IN_SCOPE`?
3. What read-only probe best separates the surviving hypotheses?
4. If evidence is insufficient, what escalations or access grants are needed?
5. Has impact/severity shifted, or is a stakeholder update due?
6. What observation could overturn our leading conclusion?

Never cherry-pick time buckets just to force numbers onto a favorite hypothesis. Keep H-board revisions linked to E-IDs so the next shift understands every pivot.

## 9. Updating the Hypothesis Board After Reading All Cards

### 9.1. Justified Conclusions in the Simulated Case

| H | Related evidence | Justified status |
| --- | --- | --- |
| H1 — R-42 failed DNS lookup | E-11 shows remote socket IP and HTTP reaching gateway | `REJECTED_IN_SCOPE` for R-42; does not clear DNS for other users |
| H2 — U1 timed out on IPv6 leg | E-11 confirms U1 used IPv4 client-facing and upstream | `REJECTED_IN_SCOPE` for U1; whole IPv6 path untested |
| H3 — VPN dropped U1 before B | E-10/E-12 show app B received U1 | `REJECTED_IN_SCOPE` for loss-before-B on U1 |
| H4 — Failures concentrated on LB target B | E-09: 96/480 B vs 4/500 A | `OBSERVED` correlation; target routing is not root cause |
| H5 — TLS CA/SNI failure caused U1 504 | E-11 client TLS passed, gateway→B plain HTTP | `REJECTED_IN_SCOPE` for U1; does not clear other TLS faults |
| H6 — B `r43` choked on DB pool | E-10/E-13 wait + effective config; E-14 canary; E-15 recovery | `CONFIRMED_IN_SCOPE` once baseline/verification gates hold |
| H7 — Gateway 1000 ms deadline surfaced 504 | E-09/E-10 confirm gateway timed out pre-completion | `OBSERVED contributing condition`; does not prove gateway timeout config is “wrong” |

Hypotheses are non-exclusive: H4 showed **where requests went**, H6 explained **why B stalled**, and H7 explained **why slow B surfaced as client-visible HTTP 504**. VPN failover may still have severed pre-existing sessions elsewhere without explaining U1.

### 9.2. Well-Scoped Root-Cause Statement and Confidence Level

Sample statement:

> “On route `GET /v1/orders` targeting backend B revision `r43` between 03:20–03:30Z, gateway-east recorded 96/480 failed upstream attempts (20%). The gateway delivered requests to B; matching app B traces logged ~1320 ms DB pool acquisition waits exceeding the gateway's 1000 ms per-try timeout. Release audit and runtime metrics confirmed `r43` lowered DB pool max from 32 to 4. Following a scoped canary and approved fix rollout, pool wait dropped and production B fell to 4/520 failures during 03:37–03:57Z. This confirms DB pool contention/timeout **within the measured cohort**; VPN failover remains merely temporally correlated for HTTP `/v1/orders`, while impact on pre-existing SSH/gRPC sessions remains unverified.”

**Never write:** “VPN made DNS flaky; restarting backend fixed everything.” That ignores verified trace evidence, contradicts packet/hop reality, and misses the deadline mechanics.

### 9.3. What If E-10 or E-13 Were Missing?

If the app owner had not yet supplied traces or pool metrics, a disciplined team still succeeds partially by:

- Recording only `SUPPORTED H4` from gateway target metrics.
- Leaving H6 `NOT_TESTED/INCONCLUSIVE` due to missing app data.
- Requesting request IDs, exact Pod UID/revision, and DB pool telemetry.
- Escalating to the application owner per RBAC.
- If user impact is severe, considering narrow mitigation with capacity/rollback gates without inventing root cause.
- Never fabricating traces or raising gateway timeouts globally to paper over gaps.

A disciplined engineer **stops inferring where evidence stops**, rather than “guessing quickly to close.”

## 10. Session Timeline, Decisions, and Role Coordination

### 10.1. Master Timeline: Chronology Is Not Causation

| UTC | Event / information | Evidence / actor | Outcome |
| --- | --- | --- | --- |
| `03:18` | VPN gateway failover | Network audit, unanalyzed packets | Temporal correlation |
| `03:19` | `r43` applied to B | Deploy audit E-13 | Temporal correlation + config diff |
| `03:20` | First known HTTP 504 uptick in branch cohort | Client/gateway events | Observed T0; true start unconfirmed |
| `03:24` | Monitoring alert / incident opened | IC + alerting | `DETECTED` |
| `03:25` | Route/window/unit locked; H1–H7 drafted | IC/scribe | `INVESTIGATING` |
| `03:26` | Gateway B `96/480` vs A `4/500` | E-09 | Faults isolate to target B |
| `03:27` | R-42 gateway and app B trace matched | E-10/E-11 | H1/H2/H3/H5 narrowed; H6 rises |
| `03:28` | VPN/NAT egress, cross-branch check | E-12 | Failover does not explain U1 |
| `03:29` | B DB pool max 4, high wait; `r43` diff | E-13 | H6 strongly supported |
| `03:30` | Decision: scoped canary plan | IC/owner | Approval gate; no blind restart |
| `03:33` | Canary restores pool max 32 (lab) | E-14 | Pool wait and deadlines recover |
| `03:35` | Approved production fix rolled out | Change owner | `REMEDIATING` |
| `03:37–03:57` | Recovery observation window | E-15 | B error rate near baseline |
| `03:58` | Stakeholder update, open follow-ups | IC + E-16 | `RECOVERED_IN_SCOPE/MONITORING` |

This is an **example timeline**. Live incidents must preserve exact E-IDs, raw event timestamps, ingest lag, NTP offsets, operators, change IDs/approvals, and verified effective times. Never compute network RTT by subtracting timestamps across hosts with unmeasured clock skew.

### 10.2. Coordinator Cadence on the Bridge

Coordinators can loop through “5 fixed questions” every cycle:

1. **What do we know now?** State the latest claim, E-ID, and observer.
2. **What remains unknown?** List open hypotheses and missing telemetry.
3. **What is the next single check?** Pick the highest-discriminating safe measurement.
4. **What is the decision?** Does anything need mitigation/change, who approves, and what triggers abort?
5. **Who needs an update?** Notify stakeholders on cadence with clear next check-in time.

Concise bridge update example:

> “03:29 UTC: Gateway 504s cluster on upstream B at 96/480 attempts vs A at 4/500 (E-09). App B trace for U1 shows ~1320 ms DB pool wait exceeding the 1000 ms gateway deadline (E-10). Revision `r43` lowered DB pool max 32→4 (E-13). H6 is prioritized; VPN failover is not evidenced on U1. Proposing a read-only scoped canary via change owner with abort gates.”

Notice that shares **observations + hypothesis + next safe action**, rather than yelling at another team to restart B.

### 10.3. Decision Log: Documenting Decisions *Not* to Change Things

~~~yaml
decision_id: D-004
time_utc: "2026-12-08T03:30:00Z"
incident_id: LAB-NET-20261208-013
question: "Change DNS, routing, or drain B immediately?"
observed_evidence: ["E-09", "E-10", "E-11", "E-13"]
decision: "Keep DNS/VPN unchanged; request approval to canary B DB pool config"
rationale:
  - "R-42 cleared DNS/TCP/TLS and reached app B"
  - "App B DB pool wait exceeds gateway timeout"
  - "Effective r43 config cut pool max from 32 to 4"
risks:
  - "Raising pool size may increase DB load; requires DBA capacity review"
  - "Separate defects may still affect warm VPN sessions"
owner: "application + DBA + incident commander"
approval: "Required before production change"
rollback: "Define known-safe prior config and abort metrics"
status: "PROPOSED; NOT EXECUTED"
~~~

Recording “decided not to change DNS” prevents the next on-call shift from wasting time trying DNS edits all over again.

### 10.4. Separating Three Kinds of Timelines

- **Incident event timeline:** failover, deploy, alert, ticket, mitigation, stable recovery.
- **Single-request flow timeline:** R-42 hits gateway, picks B, B waits on DB, gateway returns 504, B completes late.
- **Change/audit timeline:** approver sign-off, canary start/end, committed vs live config, abort gates, outcomes.

Never merge timestamps carrying different semantics into one causal chain without NTP/precision verification for millisecond claims.

## 11. Gated Remediation Plan with Clear Authorities

### 11.1. Seven Questions Before Any Config Change

1. **Which mechanism has direct evidence?** Correlated DB pool traces and target metrics, or merely timestamps?
2. **What is the smallest scoped change?** App B canary—not global DNS/VPN edits.
3. **What risk does the fix carry?** Larger DB pools can saturate the database; require DBA capacity review.
4. **Who holds authority?** App owner, DBA, change approver, IC.
5. **What success metrics are predefined?** Gateway B attempt failures, DB pool waits, user final error rate, p99.
6. **What abort triggers halt rollout?** DB max-connection pressure, queue spikes, new 5xx, read-only canary saturation.
7. **What is the rollback target?** A verified known-safe revision/config—never blindly reverting to another broken build just for speed.

Network changes additionally require checking NAT/conntrack, stateful sessions, source IP/return paths, and firewall/PKI policies. Never trade security verification for HTTP 200.

### 11.2. Mitigation vs Permanent Remediation

| Action class | Conditional example | Effect | Does not prove |
| --- | --- | --- | --- |
| Mitigation | Temporarily drain B if A has headroom, post-approval | Cuts traffic to failing target | B is healthy |
| Mitigation | Shed noncritical workload per policy | Eases DB pool pressure | Root cause resolved |
| Remediation | Restore `r43` effective pool size with DBA review | Removes pool bottleneck | Future deploys won't regress |
| Prevention | CI checks on pool sizing/drift + pending-pool alerts | Reduces recurrence risk | All network paths are intact |
| Dangerous workaround | Raise gateway timeout indefinitely | Hides symptoms partially, ties up slow workers | Backend queue cleared |
| Dangerous workaround | Restart all Pods or tweak LB weights simultaneously | Masks root cause, triggers outages/session drops | Mechanism understood |

Whenever forced into emergency mitigation, log **why, capacity headroom, owner, change ID, and expiration/TTL**. `0 failed / 0 attempts` on drained B equals **`N/A`**, not B recovery.

### 11.3. Sample Pre-Canary Acceptance Criteria

Thresholds below are **lab placeholders only**, never universal organizational SLOs:

~~~yaml
change_id: LAB-C07
affected_route: "GET /v1/orders"
test_context: "Approved read-only canary, same gateway/backend B"
canary:
  use_same_request_class: true
  force_no_other_simultaneous_changes: true
  protect_DB_capacity: true
success_gates:
  - "Corrected pool config effective on B"
  - "DB pool pending/wait returns toward baseline"
  - "B response deadlines fall below approved threshold"
  - "No new DB connection exhaustion or error spikes"
production_validation:
  window: "20m, or SLO-specific longer window"
  minimum_B_upstream_attempts: 500
  B_failure_rate_below_pct: 2
  client_final_error_rate_below_pct: 1
  compare_baseline_and_p99: true
  compare_A_and_other_regions: true
  count_retries_and_attempts_separately: true
abort_gates:
  - "DB max connections pressure exceeds DBA threshold"
  - "New sustained 5xx/latency regression"
  - "Monitoring or rollback control lost"
  - "Backend B no longer receives representative traffic"
rollback:
  action: "Approved safe previous revision; do not restore known-bad config blindly"
  owner: "application+DBA+change manager"
~~~

Figures like 2%, 1%, and 500 attempts apply only to this drill; production must derive targets from approved SLOs, error budgets, traffic mix, sample sizes, and windows.

### 11.4. One Passing Canary Does Not Prove Recovery

A `10/10 PASS` canary sanity check misses intermittent per-time or per-backend faults. Verify:

- **Exact affected cohort:** matching source, route, method, backend B, revision, IP family.
- **Exact event unit:** upstream attempts vs upstream attempts; logical requests vs logical requests.
- **Sample volume & window:** sufficient requests across agreed gates, not 1–2 manual curls.
- **Observed live routing:** B actually serves real traffic rather than sitting LB-ejected.
- **Zero regressions:** check A, other regions, IPv4/IPv6, and other endpoints/methods.
- **Latency/retry/queue health:** p95/p99, DB pool pending, retries, rate-limit/circuit state.
- **Security & session continuity:** TLS/SNI/auth/proxy unchanged; inspect new vs existing long-lived connections where relevant.

If traffic dips suddenly, cache hits jump, retries mask errors, or sampling shifts, log uncertainty and extend observation.

### 11.5. Before/After Comparison with Identical Denominators

| Metric | Incident window | Recovery window | Notes |
| --- | --- | --- | --- |
| B upstream failed/total | `96/480 = 20%` | `4/520 ≈ 0.77%` | Sharp drop, non-zero residual |
| A upstream failed/total | `4/500 = 0.8%` | `3/510 ≈ 0.59%` | Control stable near baseline |
| Client final errors/requests | `18/1600 = 1.125%` | `7/1650 ≈ 0.424%` | User-facing improvement |
| DB pool max B | `4` | `32` | Confirm live effective config |
| DB pool acquisition wait | Elevated / `p95 ~940ms` (lab) | Near baseline / `p95 ~18ms` (lab) | Keep measurement definition consistent |
| p99 latency | Abnormal (no live value recorded) | Near baseline (detail unmeasured) | Never invent numbers |
| Other cohorts | Not fully verified | No regression seen in monitored scope | Does not certify entire platform |

Do not claim “errors dropped to zero” when `4/520` remain. State **failure rate returned near baseline within scope**, pool queuing dropped, user outcomes improved, and unmeasured cohorts remain open.

### 11.6. New Connections, Existing Sessions, Rollback, and Failback

Whenever VPN/LB/NAT/routing changes are involved, split validation across:

- **New-flow:** fresh TCP/TLS/HTTP sessions opened post-change succeed.
- **Old-flow:** pre-existing TCP/gRPC/WebSocket/SSH sessions keep state or handle reconnect cleanly.
- **Application:** client retries/reconnects, idempotency, no duplicate side effects or dropped messages.
- **Security:** egress NAT identity, firewall inspection, SNI/mTLS, and return routes remain intact.

For DB pools, rolling/restarting app B still impacts in-flight requests; never assume a restart is free. Reporting `HTTP recovery PASS; long-lived sessions NOT VERIFIED` is disciplined and accurate.

### 11.7. Session State Post-Fix

Once E-15 is confirmed:

~~~text
Incident state: RECOVERED_IN_SCOPE -> MONITORING
Direct mechanism: B r43 DB pool max 4 caused acquisition contention
Evidence: E-09, E-10, E-13, controlled E-14, validation E-15
Affected path: GET /v1/orders via gateway to backend B
User-facing response: improved toward baseline
Not verified: independent VPN old sessions, other tenants, release process
Next owners: application, DBA, network, release engineering
Closure: only after declared monitoring and handoff criteria are met
~~~

Never flip untested hypotheses to `REJECTED`. Carry H3 regarding pre-existing VPN sessions into an owned follow-up so lingering issues never catch teams off guard.

## 12. Six Variant Cases to Practice Discriminating Causes

One main drill cannot cover every network failure. These variants let teams repeat the workflow: **symptom → hypotheses → discriminating probes → evidence → gated mitigation/fix → verification**. Assign one variant per drill round; never fire all probes against one shared live environment simultaneously.

### 12.1. Case A — DNS SERVFAIL on One Resolver Only

**Prompt:** Two branches call `api.example.test`; Branch X intermittently receives DNS `SERVFAIL` from resolver `R1`, while Branch Y via `R2` resolves fine. During failures, Branch X emits zero outbound TCP SYNs.

**H1:** Resolver/upstream `R1` fails. **H2:** Firewall blocks TCP/443. **H3:** HTTP backend returns 503.

**Discriminating checks:** `R1` resolver logs, query ID/timestamp/rcode, client NSS/caches, exact QNAME and `A`/`AAAA` QTYPEs, actual socket attempts; check `R2` in the same window via equivalent lookups. Passing `dig` post-outage never disproves `R1` failures during the window.

**In-scope falsification:** when failing requests lack destination IPs due to `SERVFAIL`, H2/H3 fail to explain those requests because TCP/HTTP never started. Avoid claiming every host in Branch X fails if cached clients succeed.

**Recovery gate:** `R1` A/AAAA/rcode return to baseline across affected cohorts over an adequate sample window, with apps resolving and completing HTTP; never tweak TTLs or redirect company-wide DNS without approval/rollback.

### 12.2. Case B — Large IPv6 Responses Stall Over VPN

**Prompt:** Small IPv6 HTTPS GETs pass; downloading large payloads hangs once VPN encapsulation adds overhead. IPv4 on the exact endpoint/payload passes.

**H1:** IPv6 Path MTU Discovery / ICMPv6 Packet Too Big is filtered. **H2:** Untrusted TLS certificate. **H3:** App response-size cap.

**Checks:** PCAPs at sender/receiver/VPN inner+outer, IPv6 remote IP, TCP MSS, size-correlated retransmissions, ICMPv6 Type 2/PTB, HTTP response origin, app logs, and overlay MTU. One passing `ping -6` proves nothing about large HTTPS bodies.

**In-scope falsification:** when TLS handshake, SAN check, and small GET pass on the identical FQDN, H2 cannot explain large-body stalls on those flows—unless oversized certificate chains occur during TLS itself, so verify exact phase.

**Recovery gate:** matched IPv6 source/path/payload-size buckets tracking large-transfer success rate and latency vs IPv4 and healthy tunnels; fix ICMPv6/PMTU policy via network owner rather than slashing fleet MTUs or turning off IPv6.

### 12.3. Case C — One Origin IP Serves Wrong SNI Certificate

**Prompt:** `api.example.test` publishes two A records `203.0.113.20` and `.21`; Java throws `PKIX path building failed` on `.21` while `.20` succeeds.

**H1:** Origin `.21` misses intermediate certs or serves wrong chain. **H2:** Client sends wrong SNI. **H3:** Java truststore lacks CA. **H4:** Backend HTTP error.

**Checks:** actual socket IP, JSSE/edge TLS logs, `curl --resolve` preserving FQDN/SNI/verification, `openssl s_client -servername ... -verify_hostname ... -verify_return_error` cert fingerprints, and Java `TrustManager`. Hold CA/SNI/IP/window aligned.

**In-scope falsification:** failing during TLS verification before HTTP refutes H4 (“HTTP 502 handler”) on that flow. Yet `curl` passing with the OS CA bundle **does not refute** a Java truststore mismatch.

**Recovery gate:** complete valid chains served across **every impacted IP/SNI**, Java/edge TLS validation passing, and app HTTP healthy; never import untrusted leaf certs or install trust-all hacks.

### 12.4. Case D — Asymmetric Return Path After VPN Failover

**Prompt:** Client sends SYN through tunnel B; server capture logs SYN and outbound SYN-ACK, yet client never gets SYN-ACK. Fresh flows from another source pass while old SSH sessions drop.

**H1:** Missing/stale return route, lost NAT state, or asymmetric return. **H2:** Closed server listener. **H3:** DNS points to wrong IP.

**Checks:** pre/post-NAT 5-tuples, synchronized two-ended TCP captures, gateway state replication, source prefixes/VRFs, forward/return FIB, and ESP counters. Running `ip route get` on the client proves nothing about the server's return route.

**In-scope falsification:** server receiving SYN and emitting SYN-ACK refutes H2 (“listener never saw SYN”) on that flow. H1 still requires locating where SYN-ACK drops and inspecting NAT/firewall verdicts rather than misreading a wrong tap point.

**Recovery gate:** new TCP/TLS, **existing session continuity**, NAT/conntrack state, return routing for affected prefixes, and approved failback. Passing fresh HTTPS `curl` does not prove SSH/gRPC continuity.

### 12.5. Case E — Pooled Connection Reuse to LB-Ejected Backend

**Prompt:** LB ejected `app-B` and new connections go to A with HTTP 200. One gRPC client clings to warm HTTP/2 socket C1 on B and suffers persistent stream resets.

**H1:** Stale pooled connection / incomplete draining. **H2:** Bad DNS. **H3:** All backends down.

**Checks:** client/gateway 5-tuples and socket age, HTTP/2 `GOAWAY`/`RST_STREAM`, LB ejection logs, per-target connection counts, and app request IDs. Verify canary fixes on existing pooled connections separately from fresh connections.

**In-scope falsification:** fresh C2 reaching A cleanly refutes H3 (“all targets down”), yet proves neither B's health nor refutes H1. Fresh DNS lookups leave open TCP sockets untouched.

**Recovery gate:** existing clients reconnect gracefully per design without lost messages or duplicates, stream errors/latency return to baseline, and draining behaves properly. Never mass-restart clients/sidecars without an impact plan.

### 12.6. Case F — Gateway Local 503 Due to Circuit Breaker Overflow

**Prompt:** Gateway returns HTTP 503 with a proxy-local flag like `UO`, backend app logs show zero matching requests, and pending queues spike—either from slow backends or excessive retries.

**H1:** Proxy-local circuit-breaker/queue overflow prior to target dispatch. **H2:** Backend handler returned HTTP 503. **H3:** Partner DNS `NXDOMAIN`.

**Checks:** gateway response flags/reason details, cluster circuit-breaker counters, selected target, pending/active queues, backend logs, and retry rates. Record exact proxy build because response-flag semantics depend on version.

**In-scope falsification:** proxy logs showing local 503 prior to upstream dispatch refute H2 for that request (absence of backend logs corroborates only when full logging holds). Note H1 can still be a **secondary symptom** of backend slowdown or pool exhaustion.

**Recovery gate:** per-gateway overflow counters, backend pending/active pools, user-facing 503s/retries/p99, and saturation return to baseline; never raise limits blindly without checking DB capacity or retry-storm amplification.

### 12.7. Design Rules for Variant Drills

Avoid assigning the same “solution” to every team, which encourages pattern-matching guesses from symptoms. Hand each group an **incomplete initial evidence pack**, require them to ask for specific telemetry and state predictions **before unlocking each card**, and toss in one falsifying card to test whether they update the hypothesis board instead of clinging to first guesses.

## 13. Reusable Session Sheet, Evidence Log, and Handoff Template

### 13.1. YAML Session Worksheet Template

This is a training template. In real incidents, populate strictly from observed telemetry or write `UNKNOWN`—never copy synthetic lab numbers as live incident facts.

~~~yaml
incident_id: LAB-NET-20261208-013
module: NETWORK_TROUBLESHOOTING
lesson: "Organizing an incident troubleshooting session from hypothesis to evidence and recovery verification"
status: INVESTIGATING
severity: "per policy and verified user impact; do not guess"
session:
  started_at_utc: "2026-12-08T03:25:00Z"
  incident_commander: "assigned"
  diagnostics_owner: "assigned"
  evidence_recorder: "assigned"
  change_owner: "not needed if read-only"
  approver: "per change policy"
  communications_owner: "assigned"
impact:
  symptom: "Intermittent HTTP 504 on /v1/orders"
  first_known_bad_utc: "2026-12-08T03:20:00Z"
  last_known_good_utc: "UNKNOWN"
  event_unit: "logical request / upstream attempt, separated"
  affected_cohort: "branch-east suspected, unverified"
  request_method: GET
  route: "/v1/orders"
  client_fqdn: api.example.test
  destination_ip: "UNKNOWN actual socket remote IP"
  source_egress_ip: "UNKNOWN post-SNAT"
  client_ip_family: "UNKNOWN"
  upstream_target: "UNKNOWN"
  baseline_window: "UNKNOWN"
  failed_count: "UNKNOWN"
  total_count: "UNKNOWN"
  latency_p99: "UNKNOWN"
  log_sampling: "UNKNOWN"
topology:
  client_to_gateway: "TLS/TCP; verify IP family"
  vpn_nat: "possible; verify post-SNAT mapping"
  gateway_to_backend: "HTTP/TCP; target per gateway log"
  backend_to_db: "DB pool/connection; requires trace"
  reverse_route: "NOT VERIFIED"
hypotheses:
  - id: H1
    description: "DNS fails before TCP for affected requests"
    predicted_observation: "No valid remote socket IP/handshake"
    test: "Client resolver/cache and actual socket logs"
    status: NOT_TESTED
    evidence_ids: []
  - id: H3
    description: "VPN/NAT return path drops affected flow"
    predicted_observation: "Asymmetric packet evidence on matching 5-tuple"
    test: "Capture and flow/NAT logs both directions"
    status: NOT_TESTED
    evidence_ids: []
  - id: H6
    description: "Backend B DB pool acquisition exceeds gateway deadline"
    predicted_observation: "Request received at B, long pool wait, timeout"
    test: "Gateway correlation, app trace, DB pool metrics"
    status: NOT_TESTED
    evidence_ids: []
evidence_register:
  - id: E-01
    source: "client SDK logs"
    window_utc: "UNKNOWN"
    observer: "UNKNOWN"
    filter: "request ID and route"
    raw_link: "RBAC-restricted, no invented URL"
    sampling: "UNKNOWN"
    observation: "UNKNOWN"
    limitations: "UNKNOWN"
decision_log:
  - id: D-001
    at_utc: "UNKNOWN"
    decision: "Read-only evidence collection first"
    rationale: "Root cause not confirmed"
    owner: "IC"
    approval: "No config change proposed"
change_control:
  proposed_change: "NONE until hypothesis supported"
  scope: "UNKNOWN"
  approver: "UNKNOWN"
  abort_gates: []
  rollback: "Define before execution"
verification:
  affected_attempts_before: "UNKNOWN"
  affected_attempts_after: "UNKNOWN"
  user_final_requests_before: "UNKNOWN"
  user_final_requests_after: "UNKNOWN"
  stable_window: "UNKNOWN"
  regressions_checked: []
  existing_sessions: "NOT VERIFIED"
  security_policies_unchanged: "NOT VERIFIED"
handoff:
  proven: []
  supported_hypotheses: []
  rejected_in_scope: []
  not_tested: []
  evidence_needed: []
  owners: []
  action_items: []
security:
  access_to_raw_pcap: restricted
  tokens_or_private_keys_in_ticket: false
  retention_policy: "follow organization rules"
~~~

### 13.2. Quick Bridge Update Table Example

| UTC | Observer | E-ID | Metrics / event | Updated H-ID | Owner | Next safe test |
| --- | --- | --- | --- | --- | --- | --- |
| `03:24` | Monitoring | `E-01` | 504 spike, unit unclear | H1–H7 open | IC | Clarify unit/window |
| `03:26` | Gateway | `E-09` | B 96/480 vs A 4/500 attempts | H4 `SUPPORTED` | SRE | Read B request trace |
| `03:27` | App B | `E-10` | Pool wait ~1320ms, 1000ms deadline | H6 `SUPPORTED` | App/DBA | Read pool config |
| `03:29` | Release audit | `E-13` | `r43` pool max 4 vs 32 | H6 strong | Release | Approved canary |
| `03:35` | Change owner | `E-14` | Canary passes guarded gates | H6 confirmed canary | App/DBA | Production validation |
| `03:57` | Gateway+client | `E-15` | B 4/520; final 7/1650 | Recovered in scope | IC | Monitor/open risks |

This table is a **filled-out lab illustration**. In live incidents, never use placeholder numbers before measuring your own system. Maintain raw/UTC timestamps, NTP offsets, and event vs ingest times wherever they differ.

### 13.3. Shift-Change Handoff Sheet

~~~text
INCIDENT / STATUS / SEVERITY:
Affected cohort and exact window:
Client-facing symptom + final failures/total:
Gateway upstream attempts failed/total:
Last known good and first known bad:
Topology / connection legs / NAT / IPv4-v6:
Main observations (E-IDs with links):
Top hypotheses and statuses:
Rejected in scope (test+scope):
Not tested / evidence gaps:
Changes made (audit ID, owner, before/after revision):
Current config effective state:
Canary and production acceptance gates:
Rollback/abort readiness:
Next evidence to collect + owner:
Next stakeholder update according to incident cadence:
Security/redaction/retention:
~~~

A handoff is not a vague promise of future work; it is **the exact situational record the incoming shift requires**. If permissions/owners are missing, document the explicit blocker rather than telling someone else to work around security controls.

### 13.4. Never Paper Over Telemetry Gaps

Sometimes PCAP capture is impossible due to provider-managed gateways or privacy rules. In that case:

- Rely on authorized cloud/provider flow logs, proxy flags, counters, and app traces.
- Assign lower confidence to mechanisms requiring packet-level verification.
- Ask the authorized owner to supply redacted evidence or approve a scoped canary probe.
- Never invent logs or flip gaps to `REJECTED` based on absent data.
- Never paste raw source IPs, user tokens, or `Authorization` headers into shared tickets.

Ending at `BLOCKED: INSUFFICIENT_EVIDENCE` with a crisp handoff beats shipping an unverified configuration change.

## 14. Role-Based Exercises with Guided Answers

Exercises use **simulated data** from `LAB-NET-20261208-013` and variant cases. Write down your answer **before reading the solution**. Solutions emphasize scope, evidence quality, and what remains unproven; multiple valid probe orders can exist when respecting RBAC and low blast radius.

### Exercise A — Picking the Right Measurement Unit

**Prompt:** One logical request fails on its first try to B, retries to A, and returns HTTP 200. How many logical requests, upstream attempts, failed attempts, and user-facing errors occurred?

**Answer:** 1 logical request, 2 upstream attempts, 1 failed attempt, 0 failed user requests. Retry attempts must never replace user error rates, though added user latency still counts as impact.

### Exercise B — Computing Per-Backend Error Rates

**Prompt:** B has `96/480` failed attempts and A has `4/500` in the same UTC window. What are the percentages for B and A?

**Answer:** B `20%`, A `0.8%`. Both measure per-upstream-attempt error rates; neither proves yet that backend app code emitted 504 or that `AZ-b` owns root cause.

### Exercise C — Selecting a Higher-Value Check Than `ping`

**Prompt:** Gateway 504s cluster on B. An operator proposes running continuous `ping 203.0.113.20` to “prove VPN is fine.” What do you choose instead?

**Answer:** Inspect gateway request IDs, selected upstream targets, response flags/timings, matching app traces, and flow logs if transport is suspected. ICMP ping to the VIP exercises neither upstream routing nor the DB pool, may be filtered, and tests an unrepresentative path.

### Exercise D — Writing a Hypothesis with Testable Predictions

**Prompt:** Express “DNS broke” as a testable hypothesis.

**Answer:** “Failed logical requests from client cohort X during window W receive no valid A/AAAA answers; if true, client logs will show resolver timeout/`SERVFAIL`/`NXDOMAIN` and zero outbound TCP connections to the gateway for those exact request IDs.” Verify client DNS/socket logs on matching IDs rather than post-outage `dig`.

### Exercise E — DNS Returns an IP Yet Users Still Fail

**Prompt:** R-42 has an established IPv4 socket, verified TLS, and gateway HTTP 504. Can we rule out DNS globally?

**Answer:** Reject only the narrow claim “R-42 failed to resolve an IP causing 504” within R-42's scope. Do not declare every resolver, AAAA record, or client cache healthy.

### Exercise F — Does Gateway HTTP 504 Prove Backend B Sent 504?

**Prompt:** Gateway logs 504 with target B selected. Is that enough to say app B returned HTTP 504?

**Answer:** No. Check `response_origin`, upstream HTTP response presence/flags, and matching app request traces. If the gateway timed out locally at 1000 ms before B finished, the 504 was gateway-generated.

### Exercise G — Does TCP ACK Prove the App Finished Processing?

**Prompt:** Capture C4 shows B ACKing HTTP request bytes. Does that prove the app handled the request?

**Answer:** No. The kernel stack emits TCP ACKs before user-space handlers complete work. Verify app logs/traces and response bytes/timing.

### Exercise H — Scope Limit of Fresh Probes

**Prompt:** Post-failover `curl` from an SRE laptop returns 200. Does that refute the VPN return-path hypothesis for old SSH sessions?

**Answer:** No. Source network/VPN paths and **connection generations** differ; new connections passing never prove existing session continuity. Inspect two-ended NAT/conntrack state and old C1 vs fresh C2 from the exact failing source.

### Exercise I — Why Prioritize H6?

**Prompt:** E-10 logs B DB pool wait ~1320 ms vs gateway per-try deadline 1000 ms; E-13 confirms B pool max 4 vs A 32. What does that support?

**Answer:** H6 (backend B queuing/DB pool contention) accounts for slow responses triggering gateway timeouts. Confirming root cause still demands verified live config, controlled change, adequate sample size, and excluding region-wide DB outages.

### Exercise J — Role of VPN Failover on the Timeline

**Prompt:** VPN failover happened at 03:18 and first known HTTP 504 appeared at 03:20. Can we write “VPN caused the outage”?

**Answer:** Not yet. Temporal correlation does not establish causation. E-10 proves U1 reached B and stalled on DB pool waits; VPN failover could still cause separate issues on old SSH/long-lived flows requiring independent evidence.

### Exercise K — Changing Two Variables at Once

**Prompt:** Should we raise B's DB pool and increase gateway timeout from 1→10 s together “to resolve it fast”?

**Answer:** Not in a causal experiment without explicit approval; changing two variables prevents attributing effect and risks overloading the DB or pinning exhausted worker queues. Apply one scoped change with owner, capacity review, canary, abort, and rollback.

### Exercise L — Capacity Review Before Scaling the Pool

**Prompt:** Is raising B's DB pool 4→32 automatically safe because A already uses 32?

**Answer:** No. Total DB connections, tenant quotas, replica counts, peak traffic, DB `max_connections`, and backpressure must be cleared by DBA/app owners; widening app pools can move bottlenecks straight into the DB.

### Exercise M — Drained B Metrics Show `0/0`

**Prompt:** After draining B, B shows `0/0`. Can we report B recovered with 0% errors?

**Answer:** No. `0/0 = N/A` because the target takes zero traffic; draining is traffic-shifting mitigation, not proof B is fixed. Verification must show B handles representative traffic cleanly post-fix.

### Exercise N — Calculating User-Facing Improvement

**Prompt:** Before: `18/1600` final failed logical requests; after: `7/1650`. Compute both percentages.

**Answer:** Before `1.125%`, after roughly `0.424%`. Maintain identical observers, event definitions, windows, baselines, and caveats; reduced user errors still need upstream attempt verification.

### Exercise O — Incident Closure Criteria

**Prompt:** After 20 minutes, B has `4/520` failures and A has `3/510`. Can we write “zero failures”?

**Answer:** No. You can state `RECOVERED_IN_SCOPE` once error rates stay below approved thresholds across representative traffic, retries/p99/pool metrics, and control cohorts—while keeping the residual 4 failures and open follow-ups explicit.

### Exercise P — HTTP/2 and gRPC Connection Reuse

**Prompt:** Fresh health GETs pass while old long-lived gRPC streams fail. Next measurement?

**Answer:** Log connection generations/5-tuples, HTTP/2 `GOAWAY`/`RST_STREAM`, client reconnect behavior, LB draining, NAT state, and `grpc-status`/deadlines. Never substitute a new GET probe for validating existing streams.

### Exercise Q — Log Duplication and Biased Sampling

**Prompt:** Both edge and backend log request ID R-42, and trace sampling keeps 100% of errors vs 1% of successes. Can you compute error rate by counting error log lines / total log lines?

**Answer:** No. That combines double-counting and biased sampling. Use unsampled counters matching exact observers/event units or verifiable deduplication, noting ingest gaps and counter resets.

### Exercise R — Windows `curl` Differs from Java

**Prompt:** Windows `curl.exe` with Schannel passes while Java HTTPS throws `PKIX`. What evidence is missing?

**Answer:** Java's active truststore/`SSLContext`, presented cert chain/hostname/SNI, `curl` TLS backend/proxy/CA roots, and matched remote IP/time. OS trust differs from JDK trust; never disable Java verification.

### Exercise S — Large IPv6 Payload Timeouts

**Prompt:** IPv6 TCP/TLS small requests succeed yet large responses time out. Delete AAAA globally?

**Answer:** No. Inspect PMTU/MSS/ICMPv6 Packet Too Big, size thresholds, app payload limits, overlays/NAT64, and source paths; repair the broken path/policy under approval instead of hiding symptoms via global DNS edits.

### Exercise T — Untestable Hypothesis Due to Access Limits

**Prompt:** A firewall provider cannot supply return-path flow logs, leaving H3 asymmetric routing unresolved. What status applies?

**Answer:** `NOT_TESTED/INCONCLUSIVE`, recording exact missing evidence, owner, scope/risk, and next safe step. Never flip to `REJECTED` just because packets weren't visible.

### Exercise U — Raw PCAPs and Secret Exposure

**Prompt:** A trainee wants to upload raw `tcpdump -s 0` captures containing full JWTs/headers into the shared incident ticket “for transparency.” Appropriate?

**Answer:** No. Restrict capture filters/snaplen, enforce RBAC/retention, redact secrets, and reference restricted evidence IDs with hashes/metadata where allowed. Never post private keys, `Authorization` headers, or TLS session secrets publicly.

### Exercise V — Rewriting an Overbroad Conclusion

**Prompt:** Rewrite “Network fixed, everything is fine” based on E-09 through E-15.

**Sample answer:** “At `gateway-east` on `GET /v1/orders`, upstream attempts to B revision `r43` failed at 96/480 (20%) during `03:20–03:30Z`. App B traces showed DB pool acquisition waits exceeding the 1000 ms gateway deadline under effective `pool max = 4` (E-10/E-13). Post-approved fix, B fell to 4/520 (0.77%) and client final errors dropped to 7/1650 (0.42%) during `03:37–03:57Z`. Recovery is verified **within the measured cohort**; VPN failover impact on pre-existing sessions and release-process root cause remain open.”

## 15. Session Evaluation Rubric

An optional **100-point** self-assessment rubric for team drills (not a mandatory corporate standard):

| Category | Points | Full-credit bar |
| --- | ---: | --- |
| Incident brief, scope, impact, and timing | 10 | Exact FQDN/source/dest, symptom, cohort, UTC window, impact logic |
| Testable hypotheses & falsifiers | 15 | H-IDs with predictions, probes, explicitly scoped statuses |
| Evidence and layer-aware diagnostics | 20 | ≥2 observers; DNS/IP/TCP/TLS/HTTP separated across exact legs |
| Controlled probes and safety | 15 | Read-only first, one variable at a time, authorized scope, security preserved |
| Gated change and recovery verification | 20 | Owner/approval/abort/rollback; matched before/after cohorts with sufficient volume |
| Timeline, communications, handoff | 10 | E-IDs, decision log, open risks, explicit next owners |
| Statistics, privacy, uncertainty | 10 | Consistent units/denominators, retries/sampling disclosed, RBAC, confidence stated |
| **Total** | **100** | Never rewards guessing “root cause” when evidence is absent |

### 15.1. Critical Failures That Fail a Session Even When Dashboards Turn Green

- Unilaterally deleting AAAA, disabling TLS verification, or opening allow-all firewall rules to force a PASS.
- Declaring root cause from a single post-outage `ping` or DNS query.
- Mass-restarting Pods without owner approval, destroying forensic evidence and dropping live sessions.
- Mixing failed upstream attempts with logical user requests or treating `0/0` as `0%`.
- Executing fixes without recording change ID, timestamps, before/after state, or rollback plans.
- Validating only fresh connections while ignoring user-facing impact and pre-existing sessions.
- Posting access tokens, raw packet payloads, or private keys into unrestricted channels.

### 15.2. What Exceptional Execution Proves Further

Learners can defend conclusions against adversarial challenge questions: “If B received the HTTP request, why remain open on H3 packet loss elsewhere?”, “If raising the DB pool saturates the database, how do we abort?”, “If the LB stopped sending traffic to B post-fix, what are 0 errors worth?”, and “Why doesn't `/health` returning 200 refute `/v1/orders` 504?” Every answer cites concrete E-IDs and measurement conditions rather than falling back on “that's usually how it works.”

## 16. End-of-Session Verification Checklist

1. Are incident ID, coordinator, diagnostics owner, scribe, and change approver clearly assigned?
2. Are exact symptom, URL/port/method, affected client cohort, and business impact recorded?
3. Are last-known-good, first-known-bad, UTC window/timezone, and clock caveats captured?
4. Are failing DNS/TCP/TLS/HTTP/gRPC phases and response origin separated?
5. Are local/post-NAT source IPs, destination VIPs, and IP family per leg documented?
6. Are proxy/CDN/LB/TLS termination points and actual upstream targets/backend UIDs identified?
7. Are final user logical requests separated from upstream attempts, retries, and socket counts?
8. Does every error rate list numerator/denominator, observer, sampling rate, and time window?
9. Are zero-denominator cohorts marked `N/A` rather than `0% healthy`?
10. Are at least three testable hypotheses documented with explicit falsification criteria?
11. Are H-IDs and `NOT_TESTED`/`SUPPORTED`/`REJECTED_IN_SCOPE` statuses preserved per scope?
12. Did read-only log/metric inspection precede injecting fresh traffic or editing configuration?
13. Did active probes stay within exact source/namespace/proxy, IP family, and RBAC permissions?
14. Whenever pinning IPs, did checks retain hostname/SNI and TLS certificate validation?
15. Were DNS A/AAAA/TTL/cache compared **against actual remote socket IPs**?
16. Were route lookups checked in the exact source namespace along with NAT/return paths where relevant?
17. Did TCP captures record exact tap points, filters, 5-tuples, directions, limits, and retention?
18. Were kernel TCP ACKs separated cleanly from completed application handler execution?
19. Were client/edge/gateway/app event IDs correlated across multiple independent observers?
20. Were backend revision, AZ, DB pools, and dependencies checked instead of relying on LB `ping`?
21. Was deploy/failover temporal correlation kept distinct from proven causal mechanisms?
22. Did rejected hypotheses record **exactly which flow and time window** refuted them?
23. Were missing telemetry items flagged `NOT_VERIFIED` with owners/evidence needed rather than fabricated?
24. Did every decision/change record UTC time, owner, approver, and effective before/after config?
25. Were success, abort, and rollback gates locked before launching canaries or production changes?
26. Was mitigation kept distinct from remediation, never calling a drained target “fixed”?
27. Did post-change validation confirm live traffic returned to the previously failing target rather than LB ejection?
28. Did the recovery window capture sufficient sample size vs baseline under matched method/unit/traffic mix?
29. Were p95/p99, retry amplification, DB pending/CPU, and user-facing outcomes all verified?
30. Were non-affected cohorts, both IP families, regions, and security controls checked for regressions?
31. Where failover/NAT/mesh applied, were fresh vs existing sessions, replay, and idempotency verified?
32. Was raw evidence secured under RBAC with secrets redacted and retention followed?
33. Did stakeholder updates report verified status/impact/next check without overclaiming unverified root cause?
34. Does the handoff list E-IDs, H statuses, live config state, and open risks/owners?
35. Did closure wait until declared gates passed rather than closing on a single passing probe?

## Key Takeaway

**Organizing an incident troubleshooting session means managing a disciplined, evidence-driven decision chain.** Start with exact symptoms, cohorts, UTC timestamps, and denominators; write falsifiable hypotheses; pick one safe discriminating check; and connect DNS, IP/routing, TCP, TLS, and HTTP/gRPC to actual backends and return paths. Once a mechanism holds solid evidence, obtain proper approvals, canary, and define rollback before editing anything. Verify recovery on the **exact affected cohort** using identical metrics, denominators, adequate samples, latency/retry telemetry, security checks, and pre-existing sessions where applicable. A strong closing statement clearly separates **what is proven, what was ruled out within which scope, and what remains open**—verified recovery always beats guesswork configuration tweaks.