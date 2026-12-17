# Defining Change Scope, Rollback Conditions, and Success Criteria

A payment service experiences rising `TCP connect timed out` rates after a firewall policy deployment. The on-call engineer discovers a missing rule for TCP/443 between the application subnet and a private endpoint. One teammate suggests "temporarily open all sources to port 443 and watch"; another proposes adding only the exact blocked source CIDR, destination, and port. Both might make `curl` on a single machine succeed, yet their **risk profile, rollback feasibility, and acceptance criteria differ drastically**. Even after fixing the rule, traffic can still fail due to DNS caching, return paths, or TLS trust stores; running "one 200 OK check" and closing the incident risks leaving other sources blocked or unintentionally exposing access.

This lesson belongs to the **Remediation and Validation** chapter of the `NETWORK_TROUBLESHOOTING` module. The module builds diagnostic rigor based on symptoms, blast radius, DNS/IP/routing/TCP/TLS/HTTP checks, and packet/log analysis—**never changing configuration by guesswork**. This lesson focuses on three questions before any corrective change: **(1) what exactly will change and who is affected? (2) what conditions force a halt or rollback, and how is rollback executed? (3) what evidence suffices to declare success, including preserving security boundaries?** All hostnames, IPs, timestamps, and thresholds are hypothetical and for authorized environments only.

> **Principle:** A corrective action is a **testable hypothesis**. Changes are proposed from prior evidence, deployed with explicit scope and boundaries, measured against pre-defined criteria, and **kept or rolled back based on data**—not on a hunch that "the network seems faster."

## 1. Learning Objectives

After this lesson, you will be able to:

- Turn a diagnostic conclusion into a concrete **change hypothesis**: symptom, failure point, object to modify, predicted outcome, and risks.
- Define **blast radius** across source/destination, CIDR, DNS suffix, app/identity, cluster/namespace, region/AZ, IPv4/IPv6, protocol/port, and time window.
- Distinguish **configuration changes, temporary mitigations, canaries, feature flags, failovers, and rollbacks**, avoiding the blanket label "rollback" for everything.
- Establish a **baseline** and success criteria across DNS, IP routing, TCP, TLS, HTTP, business outcomes, SLI/SLO, and security.
- Set **abort/rollback triggers** anchored to exact measured metrics, sample sizes, confidence, observation windows, and guardrails beyond the primary target.
- Build a **pre-check → change → verification → monitor → keep/rollback → handoff** runbook with owners, permissions, audit trail, and authoritative config snapshots.
- Understand rollback limitations: DNS TTL/caching, TLS certificate rotation, stateful sessions/conntrack, BGP convergence, schema/data migrations, and incompatible versions.
- Run **positive tests and negative security tests**, validating multiple sources/paths without opening global rules, disabling TLS verify, or replaying transactions with side effects.
- Write a sign-off report with before/after evidence, certainty levels, unresolved gaps, and a monitoring plan.

## 2. Definitions: Scope, Rollback, and Success

| Concept | Core Question | Example |
| --- | --- | --- |
| **Change scope** | What is allowed to change and what stays untouched? | Only inbound TCP/443 from app A security group to endpoint ENI E; do not edit all SGs |
| **Blast radius** | Which flows, tenants, users, or apps *might* be affected? | Zone-b checkout→payments, both new IPv4 flows and open connections |
| **Mitigation** | Reduce impact while root cause remains unfixed? | Shift canary traffic onto an approved healthy endpoint |
| **Remediation** | Fix the proven failure point? | Fix missing route prefix in the source of truth |
| **Rollback** | Return the applied change to which **verified safe state**? | Revert firewall revision R-28 to R-27 and confirm dataplane |
| **Abort condition** | When to stop expanding scope or halt execution? | Unauthorized access appears; 5xx spikes past guardrail |
| **Success criteria** | What evidence suffices to keep the change? | DNS/TCP/TLS/HTTP PASS for required sources; negative access stays DENY |
| **Observation window** | Observe for how long / across which cycles? | Past DNS TTL and LB idle timeout; includes adequate samples and low-traffic periods |
| **Backout owner** | Who has authority and execution rights to roll back? | Network on-call + change owner, clear RBAC |

**A successful rollback does not mean the system returned to its pre-incident healthy state.** For example, if a broken route existed before the change, reverting the last config edit may **restore the old fault**. Distinguish **pre-change config snapshot**, **last known good (LKG)**, and **approved desired safe state**. Restoring LKG is only valid with evidence that the old revision still matches current architecture and concurrent changes.

### 2.1. Three Questions That Must Be Answered with Evidence

~~~text
1. SCOPE
   Which object/revision/field is edited, where, for which source->destination?
   Who might suffer indirect impact? Which areas are intentionally UNCHANGED?

2. ROLLBACK
   Do we have the pre-change config/manifest/route/cert and restore method?
   Which triggers/owner/timing/window mandate an abort or rollback?
   What conditions prevent a simple rollback (state/data/TTL)?

3. SUCCESS
   Which metrics must return within thresholds, for which cohorts, for how long?
   Which DNS->TCP->TLS->HTTP and functional checks must PASS?
   Which unauthorized sources/negative tests must still FAIL by design?
~~~

## 3. From Evidence to a Falsifiable Change Hypothesis

Before opening a ticket, write a **change hypothesis** directly linking investigation artifacts:

~~~text
INC-247 / CHANGE-HYP-03

Pre-change observations:
  Checkout Pod in zone-b selects IP 10.42.7.12:443.
  Client SYN retransmits, no SYN/ACK seen; connect timeout ~3s.
  Firewall decision logs DENY exact flow at hub rule R-24.
  Zone-a source is allowed; TCP/TLS/HTTP to same target PASS.

Hypothesis:
  Rule R-24 is missing an allow case for source zone-b -> endpoint 10.42.7.12/32:443.

Proposed change:
  Adjust exact rule by source identity/CIDR, dst endpoint IP/SG,
  TCP 443, at enforcement point R-24, keeping default deny.

Verification prediction:
  SYN/SYN-ACK/ACK completes, TLS verified,
  HTTP operation test PASS from zone-b;
  denied sources remain DENY, zone-a does not degrade.

Limitations:
  DNS TTL and endpoint IP may change per provider; rule should use
  source-of-truth identity/references rather than hardcoding IPs indefinitely.
~~~

If there is no matched firewall DENY and only client SYN retransmits, **do not record the root cause as a confirmed firewall block**. Changing a rule then remains a risky speculative experiment and may not be permitted; gather route/flow captures or policy evidence first.

### 3.1. Defining the "First Failing Point"

~~~mermaid
flowchart TD
  A["Request fails"] --> B{"DNS answer right & app picks expected IP?"}
  B -->|"No"| DNS["Fix DNS/cache/resolver/view first"]
  B -->|"Yes"| C{"Route to destination IP valid?"}
  C -->|"No"| ROUTE["Fix Route/VPN/PBR/CIDR first"]
  C -->|"Yes"| D{"TCP established?"}
  D -->|"No"| TCP["Check SYN/RST/drop, listener, ACL/return path"]
  D -->|"Yes"| E{"TLS verified?"}
  E -->|"No"| TLS["Check SNI/SAN/CA/mTLS/ALPN"]
  E -->|"Yes"| F{"HTTP/operation meets SLO?"}
  F -->|"No"| APP["Check proxy/backend/auth/DB/queue/HTTP"]
  F -->|"Yes"| OK["Verify coverage, security & regression"]
~~~

**Do not alter DNS to mask a missing route, open TCP to work around a wrong certificate, or increase read timeout to mask connection refused.** If multiple layers fail together, split them into ordered change hypotheses with distinct before/after evidence and explicit dependencies.

## 4. Defining Change Scope Across 9 Dimensions

A change can reach further than the single resource edited. Document at least these dimensions:

| Dimension | Examples to Specify | Rationale |
| --- | --- | --- |
| **Source** | CIDR, SG/NSG, Pod label, identity, user site, VPN pool | Avoid opening unnecessary sources |
| **Destination** | FQDN→IP, Service VIP/Pod IP, backend/PE, region | Logical names can resolve to multiple IPs |
| **Protocol/port** | TCP/443 vs UDP/443; DNS UDP/TCP53; TLS SNI | Allowing TCP/443 does not allow QUIC/DNS |
| **Direction/state** | Ingress/egress, return path, stateful/stateless | NACLs may require return rules; SG semantics differ |
| **IP family** | IPv4 A/CIDR, IPv6 AAAA/prefix, NAT64 | Fixing IPv4 may leave IPv6 broken |
| **Network topology** | VPC/VNet, subnet/AZ, peering, TGW, hub, VPN | PBR/route propagation creates indirect impact |
| **Application/business** | Service, tenant, operation GET/POST, priority | One port can carry multiple critical flows |
| **Time/lifecycle** | Session age, DNS TTL, conntrack, cert rotation | Existing flows behave differently from new flows |
| **Administrative ownership** | IaC module, resource revision, team, approval | Prevent controller reconciliation from overwriting manual edits |

### 4.1. Change Envelope: Defining "Do Not Exceed"

~~~text
Change envelope (example):
  Provider/project: cloud-prod-1
  Account/VPC: app-prod VPC only
  Source: SG checkout-prod (not entire VPC)
  Destination: SG private-api-endpoint
  Protocol: TCP
  Port: 443
  Allowed action: insert/adjust one scoped rule with change approval
  Excluded: public CIDR 0.0.0.0/0, ::/0; unrelated DNS/route/TLS
  Environment: canary cohort zone-b first
  Time: approved maintenance/change window
  Automated controllers: IaC/GitOps source of truth must be respected
  Owner/backout: network-oncall and security reviewer
~~~

If execution requires **stepping outside the envelope**, stop and re-evaluate: discovering missing rules for multiple subnets does not authorize adding `0.0.0.0/0`. Whether `source=SG` or `source=CIDR` applies depends on the cloud/network product; this template is illustrative and does not assume every firewall supports security group source references.

### 4.2. Actual Blast Radius Differs from "Number of Objects Edited"

Modifying **one DNS suffix**, **one default route**, or **one high-priority firewall rule** can impact thousands of workflows. Assess blast radius across:

- **Direct:** flows matching that exact rule/suffix/prefix, including healthy consumers.
- **Indirect:** transit VPCs/VNets/peerings, shared recursive DNS, proxy gateways, egress NAT, and service meshes.
- **Temporal:** existing long-lived TCP connections, new connections, cache expiration, and drains/rollouts.
- **Security:** previously DENIED sources now ALLOWED; route changes altering egress paths/inspection/geo policies.
- **Operational:** controller rule changes causing reconcile loops, loss of emergency access, or broken monitoring/health checks.

Never say "only editing one rule, so risk is low." Risk depends on **how much traffic matches the rule** and its structural role.

## 5. Mapping Dependencies Before Touching Configuration

~~~mermaid
flowchart LR
  CL["Client Pod/VM"] --> DNS["DNS resolver / private zone"]
  CL --> RT["Source route / PBR"]
  RT --> VPN["VPN / transit / NAT / firewall"]
  VPN --> PE["Endpoint / LB / Service"]
  PE --> TLS["TLS termination / trust"]
  TLS --> HTTP["Gateway / backend / DB"]
  GW["IaC/GitOps controller"] -. "Reconcile" .-> RT
  GW -. "Reconcile" .-> VPN
  GW -. "Reconcile" .-> PE
~~~

At whichever hop a change occurs, list **upstream consumers, downstream dependencies, and controllers**. A GitOps-managed network policy can automatically revert a manual fix; conversely, an IaC edit can update more resources than the diff suggests at first glance. Inspect the **planned diff, effective policy, and ownership** from the approved source before execution.

### 5.1. Source of Truth and Drift

| Resource | Typical Source of Truth | Common Pitfall |
| --- | --- | --- |
| DNS zone | Authoritative DNS/IaC | Clearing resolver cache does not fix the source record |
| VPN pushed routes | VPN profile/controller | Editing local routes resets on reconnect |
| Cloud SG/NSG | IaC/policy controller | Console hotfixes get overwritten on reconcile |
| Kubernetes NetworkPolicy | GitOps/Helm/Kubernetes API | Pod labels/namespace selectors shift across deploys |
| Service mesh policy | Mesh config revision/CRD | Proxy config rolls out asynchronously |
| TLS certificate | Secret manager/cert automation | Manual cert rotation misses some replicas |
| LB listener/targets | Controller/Ingress/TargetGroup/IaC | Backend health and targetPort drift out of sync |

**Rollback must restore a valid state in both the source of truth and the dataplane**, not just revert one config line on a single node.

## 6. Baseline: What to Measure Before Fixing?

Without a baseline, it is hard to conclude **whether the change helped or traffic simply shifted**. Collect read-only snapshots and metrics over a representative window:

- **Errors:** error counts, failure rates across request attempts and unique operations (if tracked), `UnknownHost`/`ConnectException`/`Read timed out`/`Connection reset` exceptions.
- **Performance:** TCP connect latency, RTT/loss/retransmits, TLS handshake latency, HTTP p50/p95/p99, 4xx/5xx, gateway upstream timeouts.
- **Security:** expected deny events, allow policy hits, unauthorized source attempts, TLS verification/identity checks, DNS leak alarms.
- **Capacity:** traffic mix/QPS, pending/active pool connections, CPU, conntrack/NAT port pressure, BGP route stability.
- **Topology/config:** effective DNS answers, route lookups, firewall rule rev/priority, Pod/service endpoints, certificate ID/expiry.
- **Controls:** same operation from a healthy source, public control if using private networking, another AZ source, and both IPv4/IPv6 when supported.

### 6.1. What a Proper Baseline Table Looks Like

| Metric | Pre-Window (Illustrative) | Source & Calculation | Notes |
| --- | --- | --- | --- |
| TCP connect failure zone-b | 61/500 attempts (12.2%) | App client logs, exact query E-031 | Counts attempts, includes retries |
| TCP connect failure zone-a | 1/520 (0.19%) | Same query/labels | Healthy control |
| HTTP 5xx | 85/540 gateway responses (15.7%) | Gateway metric E-032 | Different population than client attempts |
| TLS verify failures | 0/200 logged attempts | Client TLS metrics E-033 | Cannot generalize to whole service |
| Unauthorized connection ALLOW | 0 in test scope | Firewall/negative test E-034 | Not an absolute guarantee |
| Connect p95 (success only) | 110 ms | Client histogram E-035 | **Excludes timeouts**, selection bias |

These are **hypothetical numbers**. A baseline must state **UTC timestamps, query text, metric labels, numerator/denominator, and sample size**, not just "red before, green after." A percentile counting **only successful connects** can improve artificially when slow connects **time out and drop out of the sample**; always track **failure rate alongside it**.

### 6.2. Do Not Compare Two Windows with Different Populations

If 500 requests came from zone-b before the change and only 5 after because traffic shifted regions, a `0/5` failure rate is **insufficient** to claim the fix worked. Compare **the same cohort, identity, operation, address family, traffic class, and retry behavior**; if impossible, note the difference and use safe canary/controlled synthetic probes.

## 7. Defining Layered Success Criteria

| Layer | Positive Success Criterion | Negative / Security Criterion | Evidence |
| --- | --- | --- | --- |
| **DNS** | Valid FQDN gets expected A/AAAA/CNAME on permitted resolver/view | Internal queries do not leak to public DNS; wrong view unused | Client DNS logs, resolver answers, TTL |
| **IP route** | Route to **DNS IP** and **service IP** uses right next hop/interface | No bogus default route, no inspection bypass | Effective routes, flow logs |
| **TCP** | SYN/SYN-ACK/ACK; connect RTT/error rate within threshold | Unauthorized source TCP remains denied | Client/server captures, firewall decisions |
| **TLS** | Hostname/SNI/SAN/CA and mTLS handshake verify PASS | Invalid certs/identities still rejected | TLS/client/proxy logs, policy |
| **HTTP** | Appropriate endpoint operation meets status/latency SLO | Unauthorized operations stay 401/403, no fail-open | Gateway/backend request IDs |
| **Application/business** | Transaction is **correct** without duplicates/loss | Retries do not double-charge; authz enforced | Business audit logs/idempotency |
| **Reliability** | No regression in healthy cohorts; p95/p99/retries within guardrails | No overload on gateway/DB/conntrack | Metrics/traces, capacity alerts |
| **Observability** | Log/trace/flow correlation remains intact | Security logging/sensitive-data controls not disabled | Telemetry completeness |

**A passing TCP probe is insufficient** when the issue is TLS handshakes or HTTP latency. Conversely, HTTP 200 through a **proxy** does not prove the direct private path recovered; record where DNS resolved and the actual TCP peer.

## 8. Turning Vague Goals into Measurable Success Criteria

Statements like "service is back up," "network is stable," "no more errors," or "good latency" cannot be signed off due to missing **data definitions**. A sound criterion includes: **metric + source + threshold + denominator + window + cohort + exceptions + approver**.

### 8.1. Converting Vague Statements into S.M.A.R.T. Criteria

~~~text
Vague:
  After opening the rule, the payment API should be healthy.

Testable (illustrative, not a production SLO):
  Within 15 minutes after the policy is confirmed active in zone-b,
  across at least 300 authorized synthetic GET /ready calls from
  3 checkout source Pods (>=50 attempts per Pod):

    - TCP connect success >=99% (successful attempts / all attempts)
    - TLS hostname verification PASS on all samples
    - HTTP 2xx/expected response >=99%, under exact request identity
    - TCP connect p95 <250ms across successful connects,
      with connect failure rate evaluated independently
    - Zero unauthorized traffic ALLOWED in
      approved negative tests
    - Healthy zone-a shows no 5xx or p95 increase past guardrail

  Additional condition:
    Fresh connections must be exercised; pooled connections
    must not serve as sole proof for the new rule.
~~~

Thresholds like `99%`, `250ms`, `300 attempts`, and `15 minutes` are **hypothetical examples** for practicing criteria writing. Production values must come from baselines, traffic, SLOs, risk, and policy; state-dependent transactions may be unsuitable for 300 replays. For low-traffic endpoints or operations with side effects, use **safe synthetic endpoints**, identity checks, read-only operations, or authorized telemetry instead of spamming requests.

### 8.2. Rate Formulas and the Retry Trap

For attempts:

\[
\text{ConnectSuccessRate}=\frac{\text{successful TCP attempts}}{\text{total observed TCP attempts}}\times100\%.
\]

For logical operations:

\[
\text{BusinessSuccessRate}=\frac{\text{successful unique operations}}{\text{total eligible unique operations}}\times100\%.
\]

**These two rates diverge** when each operation executes multiple retries; an operation succeeding after two timeouts still leaves **two failed TCP attempts** and adds system load. Report both **attempt-level** and **logical-operation-level** rates as needed, along with the query and deduplication method.

### 8.3. Percentiles and Sample Coverage Conditions

- Compare p95/p99 **across identical request types/cohorts**; do not compare healthy-window p95 against a failure window where timeouts dropped out.
- If a latency metric only records successful responses, display the **error/timeout ratio** right beside it.
- `0/5` failures in 5 attempts does not prove "error rate is definitely 0%." Report **0 observed failures in 5 trials** with high uncertainty.
- Guardrails need sufficient coverage: sample count, interval, missing telemetry, exact labels, and scrape delay.
- For ultra-low-traffic zones, use **approved sentinel probes** with separate criteria; never blend them into high-volume traffic to mask anomalies.

## 9. Setting Rollback Triggers Before Pressing Apply

**Rollback triggers** must not hinge on someone saying "customers are complaining a lot." Distinguish decision levels clearly:

| Level | Typical Conditions | Action |
| --- | --- | --- |
| **STOP/ABORT immediately** | Change exceeds envelope, security breach, lost management access, unauthorized traffic ALLOWED, TLS verify disabled | Halt rollout, restore safely per runbook, notify security/incident commander |
| **Conditional ROLLBACK** | Metric guardrail breached over defined window, canary regression with sufficient samples, route loop, reconnect failure | Freeze expansion, verify data, revert to safe revision per owner |
| **HOLD/INVESTIGATE** | Missing telemetry/low sampling, noisy data, DNS TTL not elapsed, low traffic, log ingestion lag | Do not ramp canary; gather more evidence or wait for pre-defined condition |
| **CONTINUE** | Primary success + safety guardrails PASS, sample/coverage adequate, no blockers | Expand gradually through approved phases |
| **ACCEPT/CLOSE** | Acceptance met across required scope and observation window, reviewer signed off | Keep configuration, monitor, and hand off |

### 9.1. Illustrative Trigger Table

~~~text
Change: CHG-247 — allow scoped TCP/443 to endpoint E

Abort immediately (zero tolerance in test scope):
  - Any unexpected successful connection from explicitly
    unauthorized negative-test source
  - Rule scope outside SG checkout-prod or dst endpoint E
  - TLS verification disabled or public ingress opened
  - Emergency admin access to network controller lost

Roll back when metrics breach thresholds (hypothetical sample):
  - Healthy zone-a 5xx rises >2 percentage points over baseline
    across two consecutive 5-minute windows, min 200 requests/window
  - Zone-a p95 TCP connect rises >50% and >200 ms absolute
    across 2 consecutive windows, min 200 successful attempts
  - Endpoint policy deny count spikes on healthy cohort,
    after checking traffic volume/measurement semantics

Hold, do not expand broadly:
  - Client/proxy logs missing >20% vs gateway attempts
  - DNS TTL propagation incomplete; canary has <50 attempts
  - Flow logs do not yet reflect new policy revision
  - Divergent IPv6 result with unknown root cause

Go (canary):
  - >=300 safe test attempts / 15 min
  - both success criteria and safety criteria met
  - two independent DNS/transport/application sources where possible
~~~

**Never copy example thresholds verbatim.** During an active outage, the incident commander may approve an emergency change with adjusted guardrails, yet you must still document **who decided, why, the risks, and how it is verified**. If a trigger cannot be measured because telemetry is unavailable, **do not pretend it is monitored**: log the blocker and pick a safer option.

### 9.2. A Stop Trigger Can Fire on a Single Signal

Security signals may **not wait for two windows or 300 samples**. One unexpected successful connection outside the allowlist during an approved negative test suffices for an immediate abort. This is an **asymmetric guardrail**: confirming a 5xx reduction requires adequate sample size; policy violations may require immediate fail-closed action.

### 9.3. Service Thresholds Must Account for Telemetry Lag

If metrics scrape every 30s, flow logs aggregate over 60s, backend traces tail-sample, and queries lag by minutes, a trigger saying "roll back after 1 second if no logs appear" makes no sense. Define:

- Explicit sampling/evaluation intervals.
- Alarm delay and missing-data handling rules.
- Cohort/region/family scope.
- Event time vs. ingest time.
- A second confirming source when signals are noisy.

**Never turn missing telemetry into evidence of a healthy system.**

## 10. Distinguishing STOP, ROLLBACK, FAILOVER, and FORWARD FIX

| Strategy | When Appropriate | Risks / Preconditions |
| --- | --- | --- |
| **Stop rollout** | Canary not expanded; healthy cohorts need no revert | Leaves partial rollout active; requires close monitoring |
| **Rollback** | Change is reversible with a previous safe revision and execution rights | May disrupt active sessions or convergence |
| **Failover** | Primary path/zone broken; alternate path tested with enough capacity | DNS TTL, LB draining, data consistency, security boundaries |
| **Forward fix** | Safe revert impossible or rollback causes larger failure | Mandatory approval, limited scope, observation |
| **Traffic isolation** | Single backend/canary IP failing | Must retain healthy capacity and keep security checks intact |
| **Kill switch / feature flag** | Client/app feature has a designed off-switch | Does not equal route/firewall rollback if dataplane remains broken |

**Forward fix is not a default excuse to skip rollback readiness.** If rollback is blocked by schema/data/cert changes or long-lived sessions, document the **point of no return** and safe alternative recovery plan beforehand.

### 10.1. Example: Rollback Blocked by Incompatible Versions

Suppose a change deploys app v2 alongside a forward DB schema migration readable only by v2. Reverting the app image to v1 can leave v1 **unable to read data** or corrupt integrity; this **is no longer a one-command rollback**. Design **expand/contract schemas**, compatibility windows, backup/restore constraints, and coordinate owners. Network changes paired with app releases (DNS/LB/proxy) must also consider whether rolling back the network sends traffic to an incompatible backend version.

## 11. State Snapshots and an Executable Rollback Plan

A sound rollback plan answers:

1. **Target state:** previous config revision, last known good, or approved safe alternative?
2. **Snapshots:** are all related resources captured—ingress, egress, route/forwarding, DNS zone links, TLS cert refs, controller revisions?
3. **Authorization:** who has permissions to revert in the exact account/project/cluster/region/tenant? Are MFA/approval/out-of-band paths ready?
4. **Dependency order:** in what sequence must components revert (e.g., app vs LB targets, route paths vs firewalls)?
5. **Dry-run:** have commands/procedures been validated in authorized staging if available?
6. **Progress verification:** controller accepted ≠ dataplane converged; inspect effective state.
7. **Timing and observation:** TTL, convergence, draining, connection lifetimes, stale DNS caches.
8. **Fallback if rollback fails:** escalation/forward-fix runbook, owners, communication channels.

### 11.1. Rollback Readiness Matrix

| Component | Pre-Change Evidence | Revert Method | Post-Revert Validation |
| --- | --- | --- | --- |
| SG/NSG/firewall | Rule ID, priority, scope, revision, effective policy | Revert approved IaC/policy revision | Correct dataplane verdict, allow+deny tests |
| Route/PBR/VPN | Route table version, next hop, propagation status | Revert prefix/next hop/controller policy | Route lookups, bidirectional TCP, no blackhole |
| DNS A/AAAA/CNAME | Zone/record TTL, authoritative view, revision | Restore record/zone version via owner | Resolution across multiple resolvers post-TTL |
| Kubernetes policy | Git commit/CRD revision, selectors, Pod labels | Revert manifest/GitOps commit | Policy effective on Pods, ingress/egress |
| TLS cert/trust | Secret version, serial/SAN/expiry, trust chain | Rotate back only if old cert/key remain valid | TLS verify, mTLS, revocation/security |
| LB/mesh targets | Listeners/target group/routes/health states | Restore policy/weights/targets | New+existing connections, HTTP responses |

### 11.2. "Apply Succeeded" Is Not "Rollback Succeeded"

~~~text
IaC/controller:
  Revision R-27 restored successfully.

Dataplane:
  Zone-b still holds old connections via R-28,
  conntrack state/Proxy config has not refreshed,
  or edge nodes have not yet converged.

Result:
  Controller reports SUCCESS,
  yet TCP flow checks still fail.
~~~

Validating a rollback requires checking **effective state and traffic outcomes**, not stopping at CLI exit code 0. Monitor logs/routes/firewall counters/canaries over the right window; do not globally flush conntrack or kill sockets to "force rollback to take effect" without a separately approved change.

## 12. Rollback Friction Points by Network Layer

| Layer | Why Rollback Is Not Instant | How to Plan |
| --- | --- | --- |
| **DNS** | TTL/negative cache, JVM/browser cache, resolver propagation | Observation window past TTL; track client chosen IP and old/new answers |
| **BGP/routing** | Neighbor convergence, route dampening, BFD policy, asymmetric paths | Check active routes and return path; avoid route flapping |
| **VPN** | Rekey/session lifecycle, pushed routes, per-app policy, reconnect | Check existing sessions vs fresh reconnects |
| **NAT/conntrack** | Old state holds mapping/decision, ephemeral ports, sticky flows | Validate new flows and established flows separately |
| **Firewall/SG** | Stateful established traffic can outlive rule changes | Run positive/negative checks on new connections |
| **LB/service mesh** | Health/draining, proxy xDS/config propagation, connection pools | Check per proxy/zone, new/reused connections |
| **TLS cert/trust** | Secret propagation, cert revocation, client trust cache/session reuse | Verify cert chain/hostname/serial after rotation |
| **MTU/MSS** | Session MSS negotiated at SYN, PMTUD state | Test fresh TCP sessions and bidirectional paths |
| **App/database** | Stateful side effects, schema/data compatibility | Expand/contract, backups, data integrity/idempotency |

**Regarding TLS certificates:** rolling back to an old cert can be **unsafe** if it was compromised, revoked, or expired. In that case, execute a security-owner-approved **forward fix for trust/cert**, never restoring an untrusted private key.

## 13. Designing Canaries Around Network Flows, Not Just Pods

A good canary limits blast radius while still exercising **the exact failing path**. Shifting 5% of traffic on an app deployment may not test the route between zone-b and a private endpoint if all 5% hits zone-a.

### 13.1. Selecting the Cohort Around the Fault

~~~text
Observed defect:
  TCP connect timeout only from zone-b source Pods -> endpoint E.

Canary:
  3 authorized zone-b source Pods sharing the same policy/route path,
  running read-only/health operations approved by the service owner.

Control:
  3 healthy zone-a source Pods;
  an unauthorized source group (negative test, in lab).

Phases:
  P0: read-only precheck + exact config diff
  P1: canary zone-b scoped rule (not entire subnet)
  P2: sufficient samples/guardrails -> expand zone-b to affected workloads
  P3: cross-zone regression + recovery watch window
~~~

If a policy engine cannot isolate by Pod/security-group/cohort within the same resource, **do not pretend you ran a 5% canary**; use sequential rollout by region/route table, maintenance windows, or explicitly flag full blast radius and escalate approval levels.

### 13.2. Shared DNS Changes Are Hard to Canary

Editing an A record for a company-wide hostname affects clients across varying TTLs. You can use a **test FQDN, isolated split-horizon view, weighted routing, scoped resolver policy, or staging zone** if designed and authorized. However, **never create a production-like test name with an invalid certificate** and extrapolate from it; preserve Host/SNI/trust and path equivalence.

### 13.3. Do Not Let Canaries Mask Rare Failures

A canary passing 10 requests does not cover long-lived sessions or clients reconnecting every 30 minutes. If the fault involves a 60s idle timeout, test **after at least one idle cycle**; if it involves a 300s DNS cache TTL, verify **fresh client lookups and cache expiry**. Observation windows must **reflect the failure mechanism**, not an arbitrary 5 minutes for every change.

## 14. Positive, Negative, and Regression Tests Are Three Distinct Sets

Seeing the failure disappear on the affected source is **insufficient** to accept a change. Validation requires:

1. **Positive** — *authorized* flows that *previously failed* now work per contract.
2. **Negative/security** — *unauthorized* flows **still fail per policy**, with no fail-open.
3. **Regression** — previously healthy flows stay healthy across apps, alternate paths, IPv6, sites/AZs, and session lifecycles.

### 14.1. Complete Test Matrix for a TCP/443 Firewall Fix

| Test | Source | Destination | Expected | Purpose |
| --- | --- | --- | --- | --- |
| P1 | Checkout zone-b (authorized) | Private endpoint E TCP/443 | Connect + TLS + safe HTTP PASS | Proves original fault resolved |
| P2 | Checkout zone-a (authorized control) | E TCP/443 | No regression | Proves healthy path unbroken |
| P3 | Checkout zone-b | E via standard FQDN/cert | DNS + Host/SNI PASS | Avoids TCP-by-IP hiding DNS/TLS faults |
| P4 | Checkout zone-b | E IPv6, if supported | Per IPv6 design | Prevents IPv4-only false success |
| N1 | **Unauthorized** namespace/team | E TCP/443 | DENY per policy | Ensures no allow-all opened |
| N2 | Authorized source | Out-of-scope destination | Not newly opened | Protects destination boundary |
| N3 | Authorized source | E TCP/22 or unintended port | DENY per policy | Proves port scoping |
| N4 | App identity lacking API permission | E via valid network path | HTTP 401/403/AccessDenied | Network allow does not bypass authz |
| R1 | Healthy unrelated service sharing gateway | Existing endpoints | No 5xx/latency rise | Protects shared infrastructure |
| R2 | Long-lived/pooled connection | E | No abnormal reset/timeout | Prevents stateful regressions |

**Only run N1/N2/N3 if authorized by the security/network owner.** In production, use **existing deny logs or a lab** rather than actively probing against policy. A "DENY" outcome can manifest as timeout, RST, ICMP reject, or HTTP 403 depending on layer; match expected outcomes to the **policy type**, never assuming "every DENY causes a TCP timeout."

### 14.2. Never Use a Single HTTP 200 for Acceptance

HTTP 200 can come from a **proxy cache**, a DB-less health page, or the wrong backend. Record:

- Actual client **process/source** and **remote peer** (direct endpoint vs HTTP proxy).
- FQDN/Host/SNI, certificate verification, and IP family.
- Expected HTTP method/path, response code/body semantics, and request ID.
- Properly scoped test account/role/identity.
- Whether the operation has side effects; never replay production mutations.
- Backend/gateway logs confirming **the intended resource was hit**.

## 15. DNS Remediation: TTL, Views, Caches, and Rollback Criteria

### 15.1. Common Mistakes

Someone updates the A record `portal.corp.example` from `10.42.7.11` to `10.42.7.12`, runs `dig @authoritative`, sees the new answer, and declares **success**. Meanwhile:

- Secondary client resolvers still cache the old answer.
- JVMs/clients keep pooled TCP sockets open to the old IP.
- VPC A's private DNS view is updated, while VPN/on-prem resolvers still return public/old answers.
- The AAAA record points to an unreachable IPv6 address.
- Positive TTLs or negative caches prevent some clients from seeing the update.
- A CNAME chain targets a zone/view mismatch.

### 15.2. Recording Expected Answers by Source

~~~text
Before:
  app client in VPC A: portal.corp.example -> 10.42.7.11
  VPN client on-prem:  portal.corp.example -> 10.42.7.11
  other VPC:           public DNS answer (contrary to policy)

Desired:
  VPC A + approved VPN: A=10.42.7.12, TTL per policy
  Untrusted public resolvers: must not receive private record (fail closed)
  IPv6 AAAA: per dual-stack design; do not arbitrarily delete/disable

Validation:
  OS default lookup per process source + explicit trusted resolver
  app's chosen IP, route to new IP, TCP/TLS/HTTP
~~~

**Do not query internal names over public DNS to "test for leaks" if policy forbids it.** Use resolver logs, telemetry, or approved labs to inspect DNS leakage safely.

### 15.3. Read-Only Measurements by Source

~~~bash
# Linux; do not edit records or flush caches.
date -u '+%Y-%m-%dT%H:%M:%SZ'
getent ahosts portal.corp.example
dig portal.corp.example A
dig portal.corp.example AAAA
dig portal.corp.example CNAME
ip -4 route get 10.42.7.12

# Query a specific trusted DNS server ONLY when authorized:
dig @10.20.0.53 portal.corp.example A
~~~

~~~powershell
# Windows: DNS and route, without clearing cache.
(Get-Date).ToUniversalTime().ToString('o')
Get-DnsClientServerAddress
Resolve-DnsName portal.corp.example -Type A
Resolve-DnsName portal.corp.example -Type AAAA
Get-DnsClientCache | Where-Object { $_.Entry -like '*corp.example*' }
~~~

`dig @10.20.0.53` returning the right answer **does not prove the OS/app uses that resolver**. `getent`/`Resolve-DnsName`/Java DNS caches can differ; record resolver policy, chosen IP, and actual request phase.

### 15.4. DNS Rollback Conditions

~~~text
Abort:
  - Internal FQDN leaks to public DNS/view violating policy.
  - Unrelated VPC/region resolves wrong private IP.
  - TLS SAN/SNI mismatch caused by hostname/target change.

Rollback candidate:
  - Restore old record revision via authoritative source.
  - Verify answers across each approved resolver/view after
    TTL/cache propagation; re-test new sessions.

Important:
  If the old endpoint was deleted or compromised, do not restore
  the record to a dead IP; apply a safe forward fix or traffic isolation.
~~~

**The moment DNS rollback begins is not when every client sees the old answer.** Document **TTL/negative TTL, cache invalidation policy, recursive resolver coverage**, and observation limits.

## 16. Route/VPN/BGP Remediation: Bidirectional Checks and Convergence

A new route from `10.20.0.0/16` via a VPN hub to `10.42.7.0/24` may fix forward TCP timeouts while introducing asymmetric routing, CIDR overlap, or firewall bypass. Before changing, capture:

- Source/destination IPs, route tables/PBR/VRF, next hops, and more-specific routes.
- **Return path** to the source subnet, NAT/SNAT behavior, and firewall statefulness.
- VPN tunnel session/BGP peer states, advertised/received prefixes, and route priorities.
- Control-plane revisions and effective dataplane routes.
- Network guardrails: default routes, private/public egress policies, peering/transit connectivity.

### 16.1. Read-Only Linux Route Probes

~~~bash
# On the proper source/client namespace:
ip -4 route get 10.42.7.12
ip -4 route
ip -4 rule
ip -6 route

# Route to DNS resolver may differ from route to service.
ip -4 route get 10.20.0.53
~~~

### 16.2. Verify Routing Beyond the Client

~~~text
Client route to service:     via vpn0 -> hub
Hub route to endpoint:       via transit -> endpoint VPC
Endpoint return to client:   via ? -> transit/VPN
Firewall path:               allow TCP/443 and established return

Expected after:
  Both forward and return path satisfy policy.
  SYN/ACK reaches client; TLS/HTTP operation passes.
~~~

**`traceroute`/`tracert` stopping at a hop does not prove routing is broken**, as ICMP TTL exceeded may be unsupported or filtered inside cloud fabrics/VPNs. Use route metadata, flow logs, counters, and port-accurate TCP probes.

### 16.3. Routing Rollback Conditions

- New routing loop or blackhole on a prefix outside the change envelope.
- BGP route flapping or convergence failing to settle within the approved window.
- Public egress default route redirected onto a path bypassing inspection.
- Reachability to critical management/control-plane endpoints lost.
- Positive tests pass in only one direction or one AZ, or healthy cohorts regress.

When rolling back, avoid route flapping: do not toggle routes back and forth based on a few `ping` results. Define a stabilization window and an owner authorized to observe BGP/VPN dataplanes; if out-of-band access is absent, **halt before executing any change that could sever management connectivity**.

## 17. Firewall Remediation: Stateful/Stateless and Negative Tests

In cloud or on-prem environments:

- **Stateful SGs/firewalls** track connection state: already-established flows may keep running across rule edits, while **new connections** receive the new verdict.
- **Stateless NACLs/filters** require checking both ingress/egress and return-direction ports; TCP ephemeral source ports differ from the service destination port.
- **Rule order, priority, group references, and implicit denies** vary by product: "rule R-24 added" does not prove it is the **effective** rule matched.
- **Kubernetes NetworkPolicy** has distinct semantics requiring Pod selectors/namespaces/egress+ingress and CNI enforcement checks. Standard NetworkPolicies typically drop packets rather than returning HTTP 403.
- **Firewall TCP/443** does not imply allowing DNS UDP/TCP 53, ICMPv6 PMTUD/ND, UDP/443 QUIC, or UDP VPN transport.

### 17.1. Counter and Session Effects

~~~text
T0 before:
  New SYN from source A -> deny R-24.
  Existing unrelated established sessions -> PASS.

T1 after scoped rule:
  New SYN from source A -> allow R-28, SYN/ACK received.
  Unauthorized source B -> deny R-24/default rule.

T2 after rollback R-28:
  New SYN source A -> deny again (the original state).
  Existing connections may persist for a time because of
  conntrack/stateful behavior; inspect before closing incident.
~~~

**Do not conclude a policy rollback failed just because an established TCP connection keeps transferring data.** Testing rule changes requires **fresh connection attempts**, plus separate inspection of existing sessions if policy demands immediate termination. If security incident handling requires terminating live sessions, that is a **separate action with its own blast radius** (session termination/conntrack eviction) requiring security approval.

### 17.2. Read-Only Diagnostics

~~~bash
# Linux if permissions allow; do not modify rules.
sudo nft -a list ruleset
sudo iptables -S
sudo ip6tables -S
ss -tan
~~~

These commands may not reflect CNI eBPF dataplanes, cloud SGs, service meshes, or proxies; use telemetry from the actual enforcement point. A rule appearing in `nft list ruleset` does not guarantee traffic traverses that chain. Never run `iptables -F`, `nft flush ruleset`, or open `0.0.0.0/0` to "test."

## 18. MTU/MSS/TLS and HTTP: Fix the Right Layer, Validate at Right Load

### 18.1. MTU/PMTUD

Symptom: TCP handshake PASS, small requests PASS, large HTTPS uploads/responses stall over a VPN tunnel. Hypothesis: **PMTUD blackhole/MTU mismatch**, not DNS. Before adjusting MTU/MSS:

- Record **inner path MTU and outer tunnel overhead**, IPv4/IPv6, IPsec/VXLAN headers, and actual packet sizes.
- Verify whether ICMPv6 Packet Too Big (PTB) or IPv4 Fragmentation Needed is generated and delivered back to the source.
- Check TCP MSS in SYN/SYN-ACK; MSS clamping changes **affect only new TCP connections**.
- Inspect TCP retransmits/packet loss and large-vs-small response controls.

**MTU 1500 → MSS 1460 on basic IPv4/TCP** assumes 20B IPv4 + 20B TCP with no options, while IPv6's 40B base header + 20B TCP yields MSS 1440 at MTU 1500; with TCP options or tunnels, calculate actual overhead. **IPv6 routers do not fragment packets in flight**, making PTB/PMTUD critical. Do not change host-wide MTU by guesswork, as it can break other traffic.

### 18.2. TLS Certificates/Trust and Rollback

Changing a TLS cert or trust store to fix `SSLHandshakeException` requires checking:

- FQDN/SNI, SAN, CA chain, expiry, mutual TLS identity, and policy-permitted algorithms.
- Proof that TCP established and TLS failed specifically at handshake/verification.
- Cert/trust distribution across replicas/edge proxies and clients, and rotated secret versions.
- Negative security tests: **invalid hostnames/certs and unauthorized identities remain rejected** (in lab or valid logs).
- Rollback only if the old cert **is still valid and not compromised/revoked**; otherwise use a safe forward fix.

**Never use `curl -k`/`--insecure`, disable hostname verification, or fall back to plaintext HTTP as an acceptance test.** A "200 OK" when TLS validation is disabled is a **security regression**, not a success.

### 18.3. HTTP/Backend Timeouts

If a JVM gets HTTP 504 from a gateway after 2s, raising TCP connect timeout will not fix proxy upstream deadlines or backend DB pools. Break down criteria cleanly:

~~~text
DNS:       correct answer at request time
TCP:       established + actual remote peer
TLS:       certificate/hostname verified
Gateway:   504 rate, upstream elapsed time, request ID
Backend:   accepted timestamp, queue/DB/processing, response sent
Business:  operation result/idempotency status
~~~

Rolling back a client read timeout may **not undo side effects already committed** on the backend. For `POST /charge`, retry only per API idempotency contract; never replay production transactions to prove "fixed."

## 19. Kubernetes, Cloud, and Shared Infrastructure: Fixes Require Exact Owners

A Kubernetes Service returning `Connection refused` may result from mismatched port/targetPort, unlistening Pods, empty EndpointSlices, CNI policy, mesh routing, node/zone network paths, or proxy-generated RSTs. Never edit a NetworkPolicy solely because "network" appears in the exception.

### 19.1. Gather Read-Only Kubernetes Metadata Before Any Change

~~~bash
kubectl config current-context

# Actual source/destination Pods and labels:
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Service, port mapping, and actual backend endpoints:
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml

# Current policies at both source and destination:
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Namespace and Service names are illustrative; never run commands against an arbitrary cluster before confirming context. `kubectl get -o yaml` may contain sensitive annotations/config; handle according to access controls. **A current snapshot does not prove historical state during a prior outage**: for post-rollout failures, inspect audit events, GitOps revisions, image digests, and timestamps.

### 19.2. Scope and Rollback for NetworkPolicy/Service

| Object | Scope and Risk | Acceptance Conditions |
| --- | --- | --- |
| NetworkPolicy | Pod/namespace selectors, egress/ingress, selected ports | Affected source allowed; unauthorized sources stay isolated |
| Service | `port/targetPort`, selectors, traffic distribution | Client → Service VIP → right endpoints; backend listener matches |
| EndpointSlice | Readiness/terminating flags, endpoint IPs/zones | Right targets Ready; rollout/drain causes no resets |
| Ingress/Gateway | Host/path/SNI/route weights, TLS termination | Right HTTP backend, security policy, verified certificate |
| Service mesh policy | mTLS/authorization/upstream cluster, proxy propagation | Envoy/waypoint effective config and proxy logs match |

Rolling back a Kubernetes manifest **does not automatically restore old Pod UIDs or network sockets**; controllers may recreate Pods and reset existing connections. Document canary cohorts, drain strategy, and source of truth. **Do not run `kubectl delete pod` or loosen NetworkPolicies to test** without approval.

### 19.3. Cloud Private Endpoints and Hybrid Networks

For AWS interface/gateway endpoints, Azure Private Endpoints, Google Cloud PSC, or hybrid VPN/peering:

- Confirm the **endpoint type** before picking rules: gateway and interface endpoints have different DNS/routing/security semantics.
- Verify control-plane **approval/provisioning** and effective private IP/ENI/NIC, VPC/VNet associations, and private DNS views.
- For hybrid traffic, check source VPN pools, DNS forwarders, bidirectional routing, transit hubs, security policies, and endpoint access restrictions.
- **Do not enable public access to test** when private-only is required; that can vastly expand security exposure.
- Rollbacks can leave stale DNS caches and LB/endpoint connections, so test the **actual chosen remote IP** and fresh connections.

### 19.4. Cloud Resource Changes Are Not Always Atomic

A cloud API operation may report success when the control plane accepts it while the dataplane **is still converging**. Some provider resources involve versions, ETags, propagation delay, and eventual consistency. Runbooks should track:

~~~text
Precondition: resource revision R1, correct account/region
Request:       desired update R2 (approved)
Accepted:      control-plane reports success
Converged:     all required dataplane/edge endpoints show R2
Validated:     expected flows from approved cohorts PASS
Rollback:      restore approved safe revision R1 or LKG, then
               independently verify dataplane, not just API response
~~~

**Do not equate "API response 200" with all traffic using policy R2.** Likewise, Terraform/Helm/GitOps sync success does not guarantee network probes pass. Record an explicit **effective state** measurement timestamp.

## 20. Designing Practical, Non-Disruptive Verification Probes

To validate a network change, pick **the simplest discriminating test**, then escalate across layers. Never rely on a single tool as the sole yardstick.

### 20.1. Read-Only Linux Inventory

~~~bash
# Observe interfaces, source routes, and DNS from the source:
date -u '+%Y-%m-%dT%H:%M:%SZ'
ip -br address
ip -4 route get 10.42.7.12
ip -6 route
getent ahosts portal.corp.example
ss -tan
~~~

### 20.2. Bounded TCP Probes Only to Authorized Endpoints

~~~bash
# If nc is present; TCP connect only, does not verify TLS/HTTP.
nc -vz -w 3 10.42.7.12 443

# Safe HTTP GET only against a test endpoint approved by service owner:
curl --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://portal.corp.example/health
~~~

**Proxy caveat:** `curl` may honor `HTTPS_PROXY/NO_PROXY`; `remote_ip` can then be the proxy IP. Do not add `--noproxy '*'` if policy forbids direct paths. To separate DNS from network path, `curl --resolve FQDN:443:IP` can be used in an authorized lab while preserving Host/SNI; pinning an IP **does not replace** verifying default application DNS.

### 20.3. TLS Identity Check

~~~bash
# Illustrative; requires a TLS endpoint and authorized client:
openssl s_client \
  -connect portal.corp.example:443 \
  -servername portal.corp.example \
  -verify_hostname portal.corp.example \
  -brief
~~~

OpenSSL versions vary in flags. Never skip verification or force weak TLS versions/ciphers to achieve a PASS. Record the certificate chain/serial/SAN/trust context so others can reproduce the check.

### 20.4. Read-Only Windows and TCP Checks

~~~powershell
# On the exact affected Windows client/server:
(Get-Date).ToUniversalTime().ToString('o')
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Resolve-DnsName -Name portal.corp.example -Type A
Resolve-DnsName -Name portal.corp.example -Type AAAA

# TCP connect test only:
Test-NetConnection -ComputerName portal.corp.example -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` does not validate HTTPS certificates, HTTP responses, or app identity. A TCP check from a Windows host is not equivalent to a JVM inside a Pod/netns or a user traversing a ZTNA proxy. Document the **test source** and actual network path.

### 20.5. Approved and Strictly Filtered Packet Capture

~~~bash
# Only when authorized; packet capture writes files and may include sensitive data.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  'host 10.42.7.12 and tcp port 443'
~~~

On overlays/VPNs/meshes, the capture interface must match the right namespace and inner/outer path. **Absence of SYN/ACK** in a one-sided capture does not prove a firewall dropped it; filters, packet drops, NAT, or return paths could explain it. When validating changes, save **capture metadata, query time, UTC, filter, source/dst, counts, and limits**.

## 21. Phased Rollout and Phase-Transition Decisions

A sufficiently safe change plan should read like a state machine rather than "run script and watch dashboard":

~~~mermaid
flowchart TD
  A["P0 Preflight: evidence, diff, owner, rollback ready"] --> B{"Prerequisites/approval PASS?"}
  B -->|"No"| STOP["STOP: do not deploy"]
  B -->|"Yes"| C["P1 Canary on affected source/cohort"]
  C --> D{"Security violation or<br/>hard abort trigger?"}
  D -->|"Yes"| RB["ROLLBACK / safe containment"]
  D -->|"No"| E{"Success + sample + coverage<br/>sufficient post-stabilization?"}
  E -->|"No"| HOLD["HOLD/INVESTIGATE, do not expand"]
  E -->|"Yes"| F["P2 Expand within approved envelope"]
  F --> G{"Guardrails + positive/negative tests PASS?"}
  G -->|"No"| RB
  G -->|"Yes"| H["P3 Soak/observation window"]
  H --> I{"All cohorts + security + SLO PASS?"}
  I -->|"No"| RB
  I -->|"Yes"| DONE["ACCEPT + handoff; keep monitoring"]
  HOLD --> E
  RB --> VERIFY["Verify effective reverted state + traffic"]
  VERIFY --> POST["Incident/change review, next safe action"]
~~~

### 21.1. P0 Preconditions Before Deployment

~~~text
[ ] Incident root-cause evidence or hypothesis explicitly stated
[ ] Change scope/resource/owner/revision and excluded areas
[ ] Dependency impact + route/DNS/security risks reviewed
[ ] Baseline metrics and healthy controls collected
[ ] Positive/negative tests + thresholds + observation window
[ ] Abort/rollback triggers, responsible operator, escalation path
[ ] Safe rollback target, artifact/config snapshot, and execution rights
[ ] Canary mechanism or full blast radius stated honestly
[ ] Change approval, maintenance window, and out-of-band access if needed
[ ] Telemetry/counters/flow logs adequate for the triggers
~~~

### 21.2. P1 → P2 Transition

Do not advance to P2 based on "one HTTP 200 on canary." Verify:

- **Coverage:** the canary genuinely traverses the failing path across sufficient sources, IP families, fresh connections, and app identities.
- **Success:** primary SLIs meet thresholds over the window using real or representative traffic, not synthetic-only traffic when real traffic is missing.
- **Safety:** negative tests or approved deny telemetry hold.
- **Control health:** unchanged cohorts show zero regression.
- **Convergence:** effective rules/routes/DNS/LB configs are live, with timeout/cache states accounted for.
- **Authority:** operators and reviewers hold explicit go/no-go authority; never let a script auto-expand beyond the approved envelope.

If monitoring breaks or baselines are missing, choose **HOLD** and explain; never silently treat missing data as pass.

## 22. Post-Change Observation Windows Must Match Failure Mechanisms

| Remediated Fault Type | Minimum Mechanism-Based Window | Do Not Conclude Too Early |
| --- | --- | --- |
| DNS/negative cache | TTL and resolver/client cache lifecycle | Immediate authoritative correctness is not enough |
| TCP port/firewall | New SYN attempts and existing connections if required | Old pooled sockets can mask rule bugs |
| LB idle timeout | Idle > old timeout; test reused/new sessions | 5 minutes of active traffic may never trigger it |
| BGP/route | Control/data plane convergence, stability, and return path | CLI config success ≠ stable routing |
| VPN reconnect | Authorized lab toggle, user/device tunnel, pushed DNS policies | An already-up session does not prove reconnect |
| MTU/MSS | Small/large payloads, fresh TCP SYN MSS, tunnel overhead | Small GET 200 is insufficient |
| TLS cert rotation | All replicas/proxies, client trust, old/new TLS sessions | One passing edge certificate is not enough |
| Service mesh rollout | Proxy config propagation and app route/gateway health | Controller accepted != all Envoys updated |
| DB/backend SLO | Normal traffic mix/peak samples, queue/GC/capacity | Healthy low-QPS traffic does not prove peak |

**No single "15 minutes" fits every change.** Observation windows may span initial smoke, steady state, post-cache-expiry, post-idle/reconnect, and business peak. If long-term conditions cannot be verified immediately, finish at `PARTIALLY_VERIFIED` with an owner and follow-up milestone instead of declaring complete resolution.

### 22.1. Small-Sample Statistics: Avoiding Overconfident Conclusions

Seeing `0 failures/10 requests` does not prove the true failure probability is zero. Assuming **independent and identically distributed** trials, the "rule of three" estimates a one-sided ~95% confidence upper bound of roughly `3/n` for the failure rate when 0 failures occur in `n` trials. Thus `n=10` leaves a huge upper bound around **30%**, and `n=300` around **1%**. This is only an **approximation** and breaks down when requests are correlated (same Pod, same pooled socket, time-clustered faults).

**Lesson:** require adequate sample size and cohort diversity rather than spamming one endpoint. Diverse independent trials across real paths and relevant time cycles beat 300 cached responses over a single TCP connection.

## 23. Complete Case Study: Missing Allow Rule in One AZ

### 23.1. Symptoms and Input Evidence

~~~text
Incident: INC-247
Change candidate: CHG-247
App: checkout -> payments private endpoint
Source affected: zone-b, checkout-prod SG
Source healthy control: zone-a, same app version
Destination: endpoint E, approved TCP/443
Symptom: Java ConnectException/Connect timed out
Window: 09:00–09:15 UTC, before change
~~~

Investigation findings:

| Evidence ID | Source | Result | What It Proves |
| --- | --- | --- | --- |
| E-01 | App chosen-IP log | `payments.internal.example → 10.42.7.12` | App selected the right private IP on logged failures |
| E-02 | Zone-b client PCAP | SYN retransmits, no SYN/ACK seen | TCP connect never completed at source |
| E-03 | Firewall decision log | `R-24 DENY` exact src→dst:443 matched in same window | Rule deny is an evidence-backed boundary |
| E-04 | Zone-a PCAP + app log | SYN/SYN-ACK/ACK, TLS verify, health 200 | Control cohort works |
| E-05 | Config/IaC revision | R-24 omits zone-b source SG | Source-of-truth scope for change |
| E-06 | Baseline query | 61/500 failed attempts zone-b | Measurable error impact |

**Limitations:** Sampled/chosen-IP logs must actually correlate by request ID/tuple, and clock quality must be documented; if E-03 lacks NAT mapping, confidence drops. These IDs are for study only, not artifacts gathered in this session.

### 23.2. Change Proposal

~~~text
CHANGE ID: CHG-247
SCOPE:
  Add scoped TCP/443 allow for checkout-prod SG source zone-b
  to endpoint E's destination SG, priority relative to R-24 verified.
  Exclude public CIDRs, unrelated destinations/ports/IPv6 rules.

BEFORE:
  IaC commit/revision R-27, effective firewall rule R-24.
  Baseline/logs E-01..E-06 preserved.

CANARY:
  Authorized checkout Pods zone-b, safe GET /ready, fresh TCP.
  Healthy zone-a as non-changed control.
  Unauthorized source test via approved lab/deny logs.

ROLLBACK:
  Restore approved policy revision R-27 through source of truth.
  Verify effective policy+new TCP flows; owner network-oncall.

APPROVAL:
  Network owner + security reviewer + incident/change commander.
~~~

### 23.3. Phase-by-Phase Validation

| Phase | Condition | Simulated Result |
| --- | --- | --- |
| P0 Preflight | Snapshot, owner, rollback, metrics/capture ready | PASS |
| P1 Canary | 3 zone-b source Pods, 320 safe GET attempts, TCP/TLS/HTTP | 319/320 success, **99.69%** |
| P1 Security | Negative source/port rules intact, no public fallback | PASS in test scope |
| P1 Control | Zone-a healthy, baseline and current p95/5xx guardrails | PASS |
| P2 Expand | Only affected authorized cohorts, controller converged | PASS |
| P3 Soak | Past LB idle + DNS TTL, monitoring zones/versions | PASS in measured window |

In P1, `319/320 = 99.6875%`, rounded to **99.69%**; this is a **sample ratio**, not a guarantee of true success rate or p95/SLO. The remaining 1 failure must be classified (DNS/TLS/HTTP/timeout?) prior to acceptance; if any error involves an unauthorized ALLOW, **abort immediately** regardless of success rate. In practice, sending 320 requests may not be appropriate; match volume to a service-owner-approved synthetic endpoint and SLO.

### 23.4. Controlled Before/After Comparison

| Metric | Before (09:00–09:15) | After (09:30–09:45) | Interpretation |
| --- | ---: | ---: | --- |
| Zone-b connect failures | 61/500 = **12.2%** | 1/320 = **0.31%** | Large improvement in observed sample |
| Zone-a connect failures | 1/520 = **0.19%** | 2/530 = **0.38%** | Minor variance, still requires guardrails/sample size |
| Zone-b TLS verify failures | 0/200 | 0/320 | No TLS regression observed across trials |
| Unauthorized source TCP success | 0/10 allowed outcomes | 0/10 | Zero unauthorized ALLOWs within test scope |
| Zone-b TCP p95 success | 150 ms | 105 ms | Account for timeouts excluded from p95 |
| Gateway 5xx zone-b | 35/510 = **6.86%** | 2/330 = **0.61%** | Population/denominator differs from TCP; do not merge directly |

**Never claim `100% causality` from before/after alone**: routes, sampling, time of day, and traffic mix can shift. Here, E-03 matched DENY beforehand, policy revision and new allow flows afterward, plus the control cohort make stronger evidence than a standalone screenshot.

### 23.5. Acceptance Blockers

Even at 99.69% success, **DO NOT accept** if:

- The effective firewall rule opens `0.0.0.0/0` or `::/0` outside scope.
- An unauthorized test source connects to E:443.
- Zone-b IPv4 passes while IPv6 is supported and failing.
- Client HTTP 200 comes from **a proxy/cache or wrong resource** instead of the target endpoint.
- Post-DNS-TTL or post-idle-timeout behavior was not measured when required by the fault mechanism.
- The controller reports synced yet edge/dataplane endpoints have not converged.
- A required cohort remains untested or monitoring has major blind spots.

### 23.6. Properly Scoped Conclusion

> Over the measured canary and soak windows, change CHG-247 improved checkout zone-b TCP connect failure rates from 61/500 to 1/320, while TLS/HTTP and approved negative access checks passed. Firewall decision logs and new TCP handshakes support rule R-24 as the cause of the tuple-matched pre-change failures. Absolute guarantees cannot be made for every source, site, or peak load; continued monitoring and the verified rollback revision remain active.

## 24. Counterexample Case Study: A Change Requiring Immediate Rollback Despite Improved HTTP

**Context:** A team updates split-view DNS so internal FQDNs resolve to private endpoints, while accidentally adding a public resolver fallback for `corp.example` when the corporate resolver times out.

~~~text
Positive tests:
  Authorized VPN clients resolve portal.corp.example -> 10.42.7.12.
  HTTPS GET /ready returns 200, latency improved.

Negative security evidence:
  Resolver logs/approved lab show private QNAMEs forwarded to
  external public recursive DNS while VPN is disconnected.

Abort trigger:
  Internal DNS query leakage/fail-open is prohibited by policy.

Required action:
  STOP rollout; apply approved safe rollback/forward-fix for DNS policy,
  verify private queries fail closed, preserve read-only public DNS.
  Re-evaluate caches/TTL and client resolver paths.
~~~

Here, **"all positive tests PASS" is insufficient to keep the change** because a security boundary broke. Rollback must return DNS policy to a **safe fail-closed state**, yet if source records changed or public resolvers already saw the QNAME, reverting cannot "erase the past disclosure": log a security incident, assess exposure scope, and manage log retention/access per policy.

## 25. Case Study: Rolling Back a Route Risking Management Plane Isolation

**Context:** A branch office default route is redirected through a VPN hub for egress inspection; the change cuts reachability to the management gateway and triggers BGP neighbor flaps.

**Change boundary:** Remote router source, `0.0.0.0/0`, and more-specific routes may all be impacted; **blast radius is massive**, including control/monitoring planes. Without out-of-band management, the operator may be **locked out of remote rollback** after pushing the default route.

### 25.1. Mandatory Preflight

~~~text
1. Identify control-plane management path + out-of-band access.
2. Snapshot route/policy/BGP neighbor states (approved).
3. Identify route precedence for management and VPN peer traffic.
4. Confirm remote operator/console access available if dataplane cut.
5. Define roll-forward/rollback plan and timed revert if platform supports.
6. Set hard-stop trigger for management/control plane reachability.
7. Prepare positive tests (branch->app, DNS, TCP/TLS/HTTP)
   and negative tests (inspection/security path not bypassed).
~~~

A **timed revert** or vendor "commit confirmed" feature should only be used once understood and approved; never assume every router supports it. If losing remote access has no out-of-band fallback, **do not run live experiments**. Instead of "change route and see," use staging, digital twins, labs, or a coordinated maintenance plan with the network owner.

### 25.2. Rollback Acceptance Criteria

Seeing `show route` match the old output is not enough; confirm:

- Management/control-plane access restored and verified by owner.
- BGP neighbors/route advertisements stable over an adequate window.
- Critical DNS/TCP/TLS/HTTP flows traverse the intended path.
- No default route bypassing inspection, asymmetric returns, or route loops.
- Fresh and long-lived sessions inspected if paths shifted.
- Audit record capturing config version, time, and operator.

## 26. Case Study: TLS Certificate Rotation Cannot Revert to the Old Cert

A proxy rotates certificate A→B. A set of Java clients distrusts the new intermediate CA and throws `SSLHandshakeException`. Someone suggests rolling back to A, yet cert A was just **revoked due to suspected private key compromise**. **Rolling back to A is unsafe.**

**Scope:** which FQDNs/SNIs use cert B, edge/proxy replicas, client trust stores, mTLS identities, and issuance chains. **This is a TLS trust failure**, unfixable by opening firewalls or disabling verification.

**Right path:** The security owner selects a valid certificate/trust chain C or deploys the updated CA/trust per design with canarying, never disabling TLS verification. Check:

~~~text
Positive:
  All affected client cohorts verify SAN/CA/trust correctly
  under normal hostname/SNI and TLS policy.
  HTTP authorized operation works without --insecure.

Negative:
  Revoked/expired/incorrect certificates remain rejected.
  mTLS client identity without permission remains denied.

Rollback logic:
  Never restore compromised A; forward fix to approved C.
  Record why "rollback to pre-change" is forbidden.
~~~

**Lesson:** "reverting config" can be the wrong target. The **desired safe state** may differ from the pre-change snapshot; every rollback plan needs conditional safety rules and security sign-off.

## 27. Application Acceptance: Timeouts, Retries, and Duplicate Transaction Risk

A `POST /charge` request can behave like this:

~~~text
T0: Client sends POST with idempotency key K1.
T1: Backend processes charge successfully.
T2: Response lost / client read timeout at 3s.
T3: Client retries POST without key or with K2.
T4: Backend may create duplicate charge.
~~~

**A read timeout does not prove the transaction did not commit.** When changing routes, LBs, or timeouts:

- Separate **attempt success** from **unique business operation**.
- Require idempotency keys and adhere to API contracts when retrying mutations.
- Verify backend operation IDs, results, and authorized settlement/audit logs, not just client HTTP status.
- Production testing must use **read-only health endpoints or test identities**; never replay live payment data.
- Monitor retries, duplicate attempts, server queues, app error rates, and latency; raising timeouts holds resources longer.

### 27.1. Transaction-Specific Rollback Criteria

~~~text
Abort immediately:
  - Unexpected duplicate charge/order or authorization bypass,
    even when API HTTP success rate is high.

Hold:
  - Unique-operation outcome cannot be reconciled with client attempts
    because request IDs/trace IDs are missing.

Accept only if:
  - Operation side effects consistent, idempotency preserved,
    retries bounded, data state verified by owner.
~~~

Never roll back database data using network tricks to "undo" duplicate transactions. That requires **business compensation/reconciliation** with the owner under audit rules.

## 28. Pre-Decision Risk and Blast Radius Analysis

No universal risk score fits every enterprise. Still, **four components** usually require independent evaluation:

| Component | Low Example | High Example | Mitigation |
| --- | --- | --- | --- |
| **Exposure / blast radius** | One source Pod → one endpoint and port | Default route/shared DNS resolver/global SG | Canary/scoped rules/test zone, clear ownership |
| **Likelihood of failure** | Fixing rule with matched DENY evidence | Guessing missing rule from one failed `ping` | Gather pre-change evidence, validate planned diff |
| **Severity if wrong** | Read-only test fails in sandbox | Production payment outage/DNS data leak | Change window, fail-safe/least privilege |
| **Reversibility/Recovery** | Clean IaC revert and dataplane verification | Revoked cert/data migration/remote access lockout | Safe forward-fix strategy, out-of-band access |

Qualitatively: **risk rises with larger blast radius, higher failure likelihood, severe impact, and harder reversibility**. Do not turn this into an uncalibrated numerical formula creating false precision without an approval process.

### 28.1. Source-Driven Risk Review Checklist

~~~text
What is the change scope?
  Change ID, resource ID, account/project/cluster/region.
  Exact source/destination, IP family/protocol/port, direction.

What could be unintentionally affected?
  Shared DNS, default routes, ingress proxy, NAT, peering/hub,
  long-lived sessions, other AZ/region, management plane.

What cannot be easily undone?
  DNS TTL/caches, cert rotation/revocation, connection state,
  data/schema state, 3rd-party managed resources.

What are the unsafe outcomes?
  Unauthorized access, data leak, inspection bypass, outages,
  duplicate transactions, security/audit logging lost.

Who signs off?
  Owner, service operator, network/security team,
  change/incident commander, backout operator.
~~~

### 28.2. Favoring Risk-Reducing Changes

Compared to "opening the whole subnet," a rule constrained by **source SG/identity, destination SG/private endpoint, TCP/443, and audit logs** narrows blast radius. Yet "least privilege" is not just a small CIDR; if a source group holds many workloads, effective scope may still be broad. Check **group membership/selectors** and behavior when Pods/VMs autoscale.

A network edit can also be **technically right yet unauthorized**: for instance, editing a managed service's NSG in another team's account. Scope includes **administrative authority and ownership**; never use elevated admin accounts to bypass review.

## 29. Post-Change Monitoring: Measure the Right Mechanism and Preserve Evidence

### 29.1. Choosing Cause-Reflective SLIs and Guardrails

| Hypothesis | Primary Improvement Metric | Guardrails & Counter-Metrics |
| --- | --- | --- |
| Firewall denied TCP | SYN→SYN/ACK ratio, connect failures, matched rule verdict | Unauthorized allows, unaffected cohorts |
| Missing/asymmetric route | End-to-end TCP success, forward/return flow logs | BGP flaps, default routes, public egress bypass |
| Wrong private DNS view | Resolver response/actual chosen IP, NXDOMAIN/wrong answer | DNS leaks, public name errors, cache consistency |
| PMTUD blackhole | Large request success, TCP retransmits, PTB visibility | Small flow regression, tunnels/IPv6 |
| TLS trust mismatch | Handshake verification success, cert/SAN/CA | Invalid certs still rejected, no TLS downgrade |
| LB idle reset | Post-idle connection resets, fresh vs pooled requests | Connection count/CPU/ephemeral port pressure |
| HTTP gateway timeout | HTTP 504 rate, upstream latency, backend queues | Retry storms, DB pool pressure, HTTP 5xx elsewhere |
| VPN DNS cleanup | Public resolution post-disconnect, private fail-closed | Kill switch, DNS leaks, reconnect stability |

### 29.2. Exact Query Text and Data Sources Must Be Saved

Illustrative **PromQL examples** (metric/label names depend on instrumentation):

~~~promql
# Zone-b TCP connect errors over attempts in 5 minutes.
sum(increase(client_tcp_connect_attempts_total{
  service="checkout",zone="b",result="error"
}[5m]))
/
sum(increase(client_tcp_connect_attempts_total{
  service="checkout",zone="b"
}[5m]))

# HTTP 5xx by zone, same population.
sum by (zone) (rate(http_requests_total{
  service="payments",status=~"5.."
}[5m]))
/
sum by (zone) (rate(http_requests_total{
  service="payments"
}[5m]))
~~~

In practice, verify **counter semantics, retries, denominators, missing series, counter resets, and scrape intervals**. A query returning `NaN` on a zero denominator does not mean "0 error rate"; values from one service do not apply to another operation. Save the **query text, source index/version, time range, timezone, label filters, and sample count** in the evidence register.

### 29.3. Valid Alerts Measure Both Positive and Negative Signals

~~~text
Primary:
  connect_failure_rate{zone="b",source="checkout"} < threshold

Safety:
  unauthorized_flow_allow_count = 0
  TLS_certificate_validation_disabled = false
  firewall_policy_revision = approved revision

Regression:
  checkout zone-a 5xx <= baseline guardrail
  network gateway CPU/conntrack within safe headroom
  DNS/IPv6 behavior according to design

Coverage:
  metrics age < tolerated age; required cohorts present;
  log/capture samples enough for confidence.
~~~

Do not paste these hypothetical metric names straight into production alerts if exporters lack them. If a security control has no automated counter, document **manual negative tests/log reviews** and their owner rather than claiming an alert is "enabled."

### 29.4. Difference Between Canary Green and Production Ready

A canary may miss:

- The failing edge load balancer or AZ.
- Split DNS/private resolvers used by on-prem clients.
- Long-lived gRPC/WebSocket/VPN connections.
- Tunnel MTU issues on large payloads.
- mTLS identities used by batch jobs.
- Peak traffic exhausting connection pools or ephemeral ports.

**Only accept what was genuinely tested and monitored.** If cohorts remain unmeasured, mark `PARTIAL_ACCEPTANCE` with an owner and schedule to finish; never bundle the whole product into a single "fixed" state.

## 30. Common Mistakes in Change and Rollback Decisions

| Mistake | Why It Is Dangerous | Correct Approach |
| --- | --- | --- |
| "Open `0.0.0.0/0` to see if the firewall is at fault" | Breaks security boundaries, huge blast radius | Prove matched rule; narrowly scope source/dst/port |
| "Changing one rule is low risk" | Shared/high-priority rules can match many flows | Map blast radius and effective policy |
| "Got an HTTP 200 so we are done" | Could be proxy/cache/wrong backend | Check actual peer, Host/SNI, HTTP operation, controls |
| "Roll back by reverting a Git commit" | Controller sync/dataplane/state convergence lags | Verify effective state and live traffic |
| "Roll back immediately on any 5xx post-change" | Baseline noise or unrelated backend errors exist | Cohort-matched guardrails + evidence/time window |
| "Wait two windows to inspect a security breach" | One unauthorized ALLOW can already be an incident | Hard abort on security triggers |
| "Authoritative DNS updated so all clients use it" | TTL, negative/JVM/browser caches persist | Multi-resolver, actual chosen IP, cache expiry |
| "SYN saw no ACK so it must be a firewall" | Routing/return path/capture gaps exist | Flow decisions, two-sided captures, NAT mappings |
| "Connect p95 dropped so failures stopped" | Timed-out connects fall out of percentiles | Track failures + p95 on the same population |
| "Bump retries to boost success" | Amplification, duplicate operations | Bounded retries/jitter/idempotency |
| "Reverting to old cert is easiest" | Might be expired/revoked/compromised | Safe approved trust/cert state |
| "Post-rollback all sessions switch policy at once" | Stateful conntrack, pooled connections persist | Test fresh and existing flows separately |
| "Default route change kept SSH working so it's safe" | Could break access on reconnect/convergence | Out-of-band access / commit-confirmed plan |
| "Metrics show no errors so PASS" | Missing series, log sampling, ingestion lag | Explicit telemetry coverage criteria |
| "No checks needed after rollback" | May return to original fault or security regression | Post-revert positive/negative validation |
| "Tune app timeouts to fix DNS NXDOMAIN" | Wrong network layer | Evidence-led layered diagnosis |
| "5% canary covers 5% of network paths" | Traffic skew by zone/route/identity | Match cohort to failure path |
| "Quick console fix, update IaC later" | Drift, controller overwrite, lost audit trail | Approved source-of-truth change + revision |
| "Fixed in zone-b so all AZs are healthy" | Coverage blind spot | Test source/region/AZ/IP family matrix |
| "Rollback didn't work because old flow stays alive" | Stateful established connections persist | Check new flows and explicit session policy |

**Common thread:** all of these mistakes ignore one of three conditions: **scoped change, safely executable rollback, or reproducible success verification**.

## 31. Reasoning Lab: 30 Questions with Answers

These exercises use **hypothetical data** and require no production configuration changes. When practicing in a lab, never try to open firewalls outside policy, replay requests with side effects, disable TLS verification, or sever someone else's VPN.

### 31.1. Scope and Change Hypothesis

**Q1.** Checkout JVM in zone-b times out connecting to private endpoint `10.42.7.12:443`. Network team sees firewall `R-24 DENY` matching exact source/dst/port/time. Someone proposes opening inbound TCP/443 from `0.0.0.0/0`. Approve?

*Answer:* No. Fix **exact source identity/CIDR/SG, destination endpoint, and TCP/443** at the proven rule/enforcement point; keep unauthorized traffic DENIED. Internet-wide rules expand blast radius needlessly and break least privilege.

**Q2.** DNS returns the right private A record, TCP/443 establishes, and TLS verify fails because the hostname is missing from SAN. What is the priority change hypothesis?

*Answer:* Check **URL Host/SNI and certificate SAN/CA/trust**; do not open extra TCP ports or change routes. If updating the cert, include negative tests for invalid identities and only roll back to a valid certificate.

**Q3.** A default route changes inside a hub; can you assume it affects only one application subnet?

*Answer:* Never assume. Default/shared routes can affect multiple VPCs/VNets, VPNs/peerings, management planes, and security inspection. Map effective route consumers, upstream/downstream paths, and out-of-band access.

**Q4.** An SG source reference contains only a group ID; is that automatically "narrow scope"?

*Answer:* Not yet. Check **member workloads, autoscaling, and label membership** in the SG, destination group, and affected traffic; one SG can contain many service identities.

**Q5.** Checking `kubectl get svc` after a deploy—does it prove what `targetPort` was during an earlier outage?

*Answer:* No. Current snapshots do not prove historical state. Check GitOps/IaC revisions, audit events, EndpointSlice/Pod readiness, and effective timestamps.

**Q6.** `ip route get` inside a container routes via eth0; does this prove packets traverse the cloud firewall and reach the backend?

*Answer:* No. Namespace route lookup is just the first hop. Check CNI, NAT, cloud route/security logs, return path, and TCP flow.

### 31.2. Baselines and Success Criteria

**Q7.** Pre-change had 50 failures/500 TCP attempts; post-change had 1 failure/200. What are the before/after rates?

*Answer:* Before **10%**, after **0.5%**. These are only observed sample rates; compare matching cohorts/traffic types, confidence/sample sizes, healthy controls, and security guardrails.

**Q8.** Why is "HTTP 200 appeared" insufficient to verify a private endpoint fix?

*Answer:* The response might come from a proxy/cache/wrong backend. Prove exact FQDN, actual chosen peer, Host/SNI/cert verify, request ID, operation, and authorized source.

**Q9.** `connect p95` drops sharply after a change while connect timeouts rise. Can we declare success?

*Answer:* No. When percentiles only count successful connects, slow attempts time out and **vanish from the latency distribution**. Track failures and latency over the same population, SLO, and sample coverage.

**Q10.** Are `0/10` errors enough to prove the failure rate is under 1%?

*Answer:* No. Small samples carry massive uncertainty. The ~95% rule-of-three for `0/n` is ~`3/n` for independent trials; n=10 gives an upper bound around 30%, nowhere near 1%.

**Q11.** Why aren't 300 GET requests over one pooled socket better than 30 GETs across multiple sources?

*Answer:* Reusing one TCP connection can hide **new SYN/firewall rule faults**, DNS caching, or AZ-specific routing. Independent samples matching the actual failure mechanism matter more than raw request volume.

**Q12.** FQDN positive tests PASS from zone-a, while zone-b is untested. Is the zone-b issue resolved?

*Answer:* No. Zone-b is the affected cohort; test from the exact source/netns/identity/path, or explicitly mark its scope unverified.

### 31.3. Rollback Triggers and Status

**Q13.** Canary lowers 5xx below threshold, yet an unauthorized source connects to TCP/443 successfully. Decision?

*Answer:* **ABORT immediately**, apply containment/safe rollback with owner/security approval. A single security breach can be a hard stop without waiting for two 5-minute windows.

**Q14.** Flow logs have a 3-minute ingest lag. Does rolling back if no ALLOW logs appear within 5 seconds make sense?

*Answer:* No. The trigger ignores telemetry latency; build guardrails accounting for delay/coverage or use a live secondary check. While data is missing, HOLD instead of GO.

**Q15.** Controller reports rolling back to revision R1 succeeded, yet new TCP connections remain blocked. Is rollback complete?

*Answer:* No. Check effective dataplane, rule priority, propagation, new flow verdicts, and dependencies. CLI/config success does not equal network outcome.

**Q16.** An SG rule was reverted, yet an existing TCP session keeps passing data. Is the rollback definitely broken?

*Answer:* Not necessarily. **Stateful conntrack** can keep established flows alive; check **fresh connections** and security policy. Terminating live sessions requires a separate approved action.

**Q17.** The old TLS cert was just revoked due to compromise, while the new cert breaks trust for one client. Should we roll back to the old cert?

*Answer:* No. The old cert is not a safe state. Forward-fix to a valid cert/trust per security owner, keep hostname verification on, and confirm unauthorized identities stay rejected.

**Q18.** Changing a default route risks losing SSH/router management access. What is the critical preflight step?

*Answer:* Ensure **out-of-band access/remote console** and a timed-revert/commit-confirm plan if supported and approved, plus management/control-plane route protection. Never experiment without a backout path.

**Q19.** Is rolling back a DB schema safe after v2 has written data incompatible with v1?

*Answer:* Not necessarily. Check compatibility/expand-contract rules, owners, and data recovery/forward-fix plans; reverting an app image does not undo side effects.

**Q20.** Failing over the LB to zone-a lowers the error rate. Can zone-b be marked fixed?

*Answer:* No. Traffic simply **stopped hitting zone-b**. That may be a safe mitigation, yet the root cause remains; monitor zone-a capacity/latency/security and keep the incident open.

### 31.4. DNS, TCP, MTU, TLS, and Business Logic

**Q21.** Authoritative DNS returns the new IP immediately while users still see the old IP. Time to roll back DNS?

*Answer:* Insufficient grounds. Check TTL/negative caches/resolver views/JVM caches/chosen IPs and the observation window. Only trigger rollback if a security leak or dead-endpoint failure breaches guardrails, accounting for propagation.

**Q22.** MSS clamping was tuned to fix large uploads, and a small HTTP test PASSes. Is validation complete?

*Answer:* No. Measure **fresh TCP SYN MSS, large payloads, tunnel overhead, TCP retransmits/PTB**, and IPv4/IPv6 as supported; small GETs do not stress path MTU.

**Q23.** Gateway HTTP 504s fell after raising client `connectTimeout`. Does that prove connect timeout was the root cause?

*Answer:* No. HTTP 504 stems from proxy upstream timeouts/latency, not automatically Java TCP connect timeouts. Inspect gateway/backend request IDs and phase timings; traffic mix and retries may have shifted.

**Q24.** Client `POST /charge` hits read timeout while the server may have committed. Should we retry immediately to get a passing test?

*Answer:* No. Check idempotency keys, API contracts, operation status/reconciliation; production tests must use safe endpoints/test identities and avoid duplicate transactions.

**Q25.** Cloud rule shows ALLOW, yet TLS handshakes fail. Should we loosen the SG further?

*Answer:* No evidence supports that. A policy-layer ALLOW does not confirm TLS identity; check TCP established, SNI/SAN/CA/mTLS, endpoint/proxy logs, and cert distribution.

**Q26.** IPv4 TCP/443 PASSes while the IPv6 AAAA route is unreachable. Success?

*Answer:* Only if IPv6 is confirmed **outside supported scope**. If dual-stack is required, fail/hold and inspect IPv6 routing/ICMPv6/firewalls; do not delete AAAA arbitrarily.

### 31.5. Acceptance and Operations

**Q27.** A 5% canary rollout sends all canary requests from healthy zone-a while the bug is in zone-b. Does the canary prove anything?

*Answer:* Not for the fault under investigation. The canary must **traverse the failing path and match the affected source cohort**. This reveals a coverage gap; do not ramp rollout.

**Q28.** If rollback returns 5xx to an old baseline that was still elevated, can we mark "incident resolved"?

*Answer:* Not automatically. Rollback only confirms returning to a prior state; if that baseline still breaches SLO, root-cause remediation is incomplete. Set status to mitigated/partial and continue via owner.

**Q29.** On a low-traffic system, a 5-request test shows zero errors. What decision is appropriate?

*Answer:* **HOLD/PARTIALLY_VERIFIED** for insufficient coverage; use safe synthetic/soak tests, longer log/metric windows, or approved low-volume criteria—never claim 100% success.

**Q30.** What minimum details let another engineer independently re-verify a change?

*Answer:* Change ID, source-of-truth revision/config diff, baseline, exact affected/excluded scopes, thresholds & sample windows, raw/query before-after evidence, rollback target/triggers/owner, actual results + safety tests, reviewer sign-off, and unverified limitations.

## 32. Remediation and Acceptance Decision Tree

~~~mermaid
flowchart TD
  A["Evidence-based incident hypothesis ready"] --> B{"Does evidence pinpoint<br/>failing layer and affected flows?"}
  B -->|"Not yet"| INVEST["Gather DNS/route/TCP/TLS/HTTP evidence"]
  B -->|"Yes"| C{"Change envelope & blast radius<br/>approved by owner?"}
  C -->|"No"| STOP["STOP: do not modify configuration"]
  C -->|"Yes"| D{"Safe rollback target, access,<br/>pre-change snapshot ready?"}
  D -->|"No"| HOLD["HOLD or redesign safe forward fix"]
  D -->|"Yes"| E{"Baseline, success, negative tests,<br/>abort triggers measurable?"}
  E -->|"No"| HOLD
  E -->|"Yes"| F["Canary on exact failure path"]
  F --> G{"Security hard-abort or<br/>out-of-scope change?"}
  G -->|"Yes"| RB["Rollback/containment per owner"]
  G -->|"No"| H{"Sufficient samples, time, metrics<br/>& primary success PASS?"}
  H -->|"Not yet"| WAIT["HOLD: gather data or extend window"]
  H -->|"No"| RB
  H -->|"Yes"| I{"Healthy controls, IPv4/IPv6,<br/>negative tests still PASS?"}
  I -->|"No"| RB
  I -->|"Yes"| J["Expand within approved scope"]
  J --> K{"Soak past TTL/idle/<br/>convergence, guardrails PASS?"}
  K -->|"No"| RB
  K -->|"Insufficient data"| WAIT
  K -->|"Yes"| DONE["Scoped ACCEPT, report & monitor"]
  RB --> VERIFY["Verify effective reverted state<br/>+ new/existing flows"]
  VERIFY --> POST["Close change or plan safer remediation"]
~~~

### 32.1. When Should Investigators Report "Supported" Rather Than "Confirmed"?

Post-change metric improvements generally **support** a hypothesis, yet are not absolute causal proof when:

- Concurrent changes occurred (deployments, traffic shifts, DB failovers).
- Before and after cohorts are non-equivalent.
- Query sampling, log coverage, or clock skew is unclear.
- Only one-sided captures exist or NAT mappings are missing.
- Security negative tests lacked sufficient scope.
- Canary sample sizes were too small or missed the failing path.

Label directly measured facts `CONFIRMED_IN_TEST_SCOPE`, evidence-backed mechanisms `SUPPORTED`, unresolved competing theories `PLAUSIBLE`, and unmeasured areas `UNKNOWN`. **Never inflate confidence by discarding failed samples.**

## 33. 20-Step Runbook for Networking Changes with Rollback

### Phase A — Pre-Change

1. **Confirm symptom and root-cause boundary:** DNS, IP route, TCP, TLS, HTTP, or application? Are artifacts and request IDs sufficient?
2. **Write a one-sentence change hypothesis:** editing which object/field improves which flow, and how packets/logs/metrics should change?
3. **Define scope:** exact source/destination identities, CIDR, IP family, protocol/port, direction, region/AZ, app/tenant, and operation type.
4. **Inspect source of truth:** IaC/GitOps/policy/profile/zone/secret refs, planned diff, current effective revision, and ownership; never rely on stale screenshots.
5. **Map blast radius:** affected and unaffected flows, shared DNS/route/NAT/LB/mesh, stateful connections, security inspection, and management plane.
6. **Collect baseline:** UTC-timestamped metrics/logs/PCAP/route/DNS/TLS state, matched cohorts and sample sizes, plus healthy controls; record data coverage.
7. **Define success:** primary SLIs, latency/error thresholds, numerators/denominators, observation windows, and positive app/business tests.
8. **Define safety/abort:** unauthorized flows, TLS verify, DNS leaks, `0.0.0.0/0` bypasses, management reachability, SLO regressions, and missing telemetry.
9. **Prepare rollback:** safe desired revision, config snapshot, owner/permissions, step order, expected convergence, and forward-fix backup if revertible rollback is blocked.
10. **Secure approvals and assign roles:** change window, incident commander, operator, security reviewer, on-call observers, and comms; verify out-of-band access if needed.

### Phase B — Scoped Deployment

11. **Verify P0 gates:** controller health, system health, monitoring readiness, and absence of uncoordinated concurrent deployments.
12. **Apply only the approved diff:** never widen rules, alter default routes, or add public DNS fallbacks outside the change envelope.
13. **Verify effective state:** dataplane policy revision, authoritative+resolver DNS views, route next hops, cert distribution, and Service/mesh target propagation.
14. **Run canary on exact failure path:** safe read-only operations from real sources, fresh TCP connections, TLS verification, actual peer and request IDs; scoped negative tests.
15. **Evaluate GO/HOLD/STOP:** security hard-aborts first, then primary success and guardrails; if samples/telemetry are lacking, HOLD instead of auto-expanding.

### Phase C — Expansion, Observation, and Rollback

16. **Expand in approved phases:** widen scope/traffic in controlled steps; log tested sources/zones/protocols and effective revisions.
17. **Soak across full lifecycle:** DNS TTL, BGP/route convergence, idle pooled sockets, VPN reconnects, cert propagation, and normal/peak traffic matching the mechanism.
18. **If triggers breach:** halt expansion; owner decides rollback, containment, or forward fix; never roll back to an unsafe state.
19. **Verify post-rollback or post-keep:** controller and dataplane match safe state; measure fresh/existing flows, negative security tests, healthy controls, and app outcomes.
20. **Hand off:** before/after artifacts, exact queries, change ID, rollback target/triggers, observation window, untested cohorts, reviewer sign-off, and open items.

### 33.1. P0/P1/P2/P3 Decision Gates

| Gate | GO When | HOLD When | STOP/ROLLBACK When |
| --- | --- | --- | --- |
| P0 | Evidence, approval, scope, rollback ready | Owner/source of truth/metrics unclear | Out-of-scope, no safe backout |
| P1 canary | Right cohort + primary/safety PASS, enough samples | Low traffic, missing logs/convergence | Security violation, canary regression |
| P2 expand | Healthy controls and canary stable | An AZ or IP family untested | Unaffected cohorts breach guardrails |
| P3 soak | Past mechanism window, SLO/security PASS | TTL/idle/peak not yet elapsed | Recurrent resets/route flaps/DNS leaks |
| Final | Reviewer accepts tested scope | Partial verification with owner | Root cause active or unsafe state |

### 33.2. Questions the Owner Must Answer at GO Time

~~~text
1. Do the Change ID and planned diff match the exact object/revision?
2. Do actual source/destination match the conditions of the observed fault?
3. Will any out-of-scope source/port/region be affected?
4. Is the rollback target a verified safe state or merely an old version?
5. Who can revert if the operator loses connectivity to the controller?
6. Do abort triggers have clear measurement sources and known lag?
7. Are negative tests approved by the security owner?
8. Does the canary genuinely traverse the failing path?
9. Do we need to wait for DNS TTL, idle timers, or BGP convergence?
10. If results are inconclusive, what is the HOLD state and next owner?
~~~

## 34. Change and Acceptance Plan Template (Fill Before Execution)

~~~markdown
# CHANGE PLAN — CHG-<ID>

## A. General Information
- Incident ID and evidence dossier link:
- Type: MITIGATION / REMEDIATION / ROLLBACK / FORWARD_FIX
- Owner/operator/security reviewer/incident commander:
- Approved UTC time and maintenance window:
- Current status / priority / objective:

## B. Change Hypothesis
- Measured symptom:
- Root-cause boundary and confidence:
- Evidence IDs and competing hypotheses:
- Resource/field to edit, expected dataplane effect:
- If hypothesis is wrong, what data falsifies it?

## C. Change Envelope
- Account/project/cluster/region/AZ:
- Source identity/CIDR/SG, Pod namespace/labels:
- Destination FQDN/IP/endpoint/port:
- Protocol, direction, IPv4/IPv6, stateful/stateless:
- Exact controller/IaC revision and planned diff:
- Excluded flows/resources/public access:
- Dependencies (DNS/route/proxy/LB/mesh/VPN/cert):
- Blast radius and affected services/tenants:

## D. Pre-Change Baseline
- UTC window/time source/clock uncertainty:
- Requests/attempts numerator/denominator:
- Error rate/latency p95/p99 and healthy controls:
- DNS/chosen-IP/route/TCP/TLS/HTTP evidence:
- Security allow/deny baseline:
- Data coverage/sampling/ingest delay:
- Raw artifacts/hash/query IDs:

## E. Success & Abort
- Primary success SLIs, thresholds, sources:
- Minimum sample size and cohorts per phase:
- Observation window: stabilization, TTL, idle, peak:
- Positive tests: DNS, route, TCP, TLS, HTTP, business:
- Negative tests: unauthorized sources, TLS/authz, leak:
- Guardrails for unaffected cohorts and capacity:
- Hard abort triggers and rollback thresholds:
- Missing telemetry rule (HOLD/FAIL):

## F. Execution / Canary
- P0 preflight and approval:
- P1 source cohort, expected metrics, decision owner:
- P2 expansion scope and gates:
- P3 soak duration and monitoring:
- Version/resource/flow evidence after each phase:
- Communication/update cadence and on-call contacts:

## G. Rollback / Safe State
- Target safe state/LKG revision and why it is safe:
- Full pre-change snapshot reference:
- Preconditions, exact approved revert steps/order:
- Out-of-band access and backout operator:
- Point of no return / irreversible effects:
- Controller vs dataplane convergence tests:
- Post-revert fresh/existing connections tests:
- If rollback impossible: approved forward-fix option:
- Escalation/incident commander:

## H. Result and Handoff
- Decision: GO / HOLD / ABORT / ROLLBACK / ACCEPT / PARTIAL
- Actual before-after measurements, query/evidence IDs:
- Positive tests PASS/FAIL with exact scope:
- Negative/security tests PASS/FAIL:
- Missing coverage, untested IPv4/IPv6, zones/sessions:
- Reviewer sign-off, UTC, rationale:
- Monitoring owner and time window, rollback readiness:
- Open issues and follow-up owner/deadline:
~~~

**Only populate fields backed by evidence.** If source-specific DNS/cache data or proxy NAT maps are missing, record `UNKNOWN` or `NOT_OBSERVED` with an owner rather than **fabricating a "PASS."** This template is an inline Markdown example, not a prompt to create another file in the module directory.

### 34.1. Example Final Ticket Decision

~~~text
CHG-247 — PARTIALLY_ACCEPTED, 2026-12-08 10:30 UTC

SCOPE CHANGED:
  Scoped allow TCP/443 checkout zone-b -> endpoint E.
  No public CIDR/routing/DNS/TLS config touched.

MEASURED OUTCOME:
  Zone-b connect failed attempts 61/500 before -> 1/320 after.
  Actual chosen IP and TCP SYN/SYN-ACK confirmed at canary source.
  Authorized safe GET: HTTP/TLS verified in tested cohorts.

SAFETY:
  Negative source/port tests PASS in approved lab,
  effective firewall revision matches planned rule.

LIMITS:
  IPv6 traffic still untested; low-traffic night cohort pending.
  Production peak observation not yet available.

ROLLBACK:
  Approved safe revision R-27 and operator ready.
  Hard abort on unexpected ALLOW; monitor specific logs.

NEXT:
  Owner network-oncall to verify IPv6 and peak traffic
  before marking COMPLETE; security reviewer sign-off pending.
~~~

**PARTIALLY_ACCEPTED** is used because full production test coverage and guardrails are incomplete despite the affected IPv4 canary improving. Teams may use different status names, yet the actual state must be stated **accurately**.

## 35. Key Takeaways

**A network change can "fix" one probe while triggering a larger outage.** Before acting, define the **narrowest change scope matching the evidence-backed fault**, **direct and indirect blast radius**, **a safely restorable state**, and **quantitative success criteria with security boundaries**. Never take a successful CLI command, a passing `ping`, or one HTTP 200 as proof that all sources have recovered.

A trustworthy plan follows **change hypothesis → source of truth and planned diff → baseline and healthy counterfactual controls → change envelope and blast radius → rollback readiness + hard-stop triggers → canary along the exact failure path → positive and negative tests → soak across TTL/conntrack/idle/BGP/TLS lifecycles → GO/HOLD/ROLLBACK/ACCEPT decision → effective dataplane validation + evidence handoff**. If backout is unsafe or telemetry cannot inform decisions, **halt deployment and strengthen the plan**.

Distinguish three final verdicts: **"configuration applied"** means the control plane accepted it; **"service improved in measured scope"** means positive outcomes within tested cohorts/windows; **"remediation validated"** means every pre-defined criterion—including negative security tests, coverage, and observation windows—passed. Where rollback is impossible (revoked certificates, stateful data migrations, egress security incidents), target an **approved safe forward fix**, not reverting at any cost.
