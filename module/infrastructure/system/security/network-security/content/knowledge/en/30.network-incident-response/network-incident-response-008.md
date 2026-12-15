# Coordinating Network, Platform, and Application Teams During Network Incident Response

## 1. Why Do Network Incidents Rarely Belong to a Single Team?

A customer reports that the checkout application is slow and occasionally returns **HTTP 502**, while the load balancer dashboard still shows healthy. The network team checks and sees TCP paths to Kubernetes ingress working. The platform team sees Pods in Running state. The application team finds database connections timing out after a rollout. All three teams can accurately report **"my layer looks fine,"** yet users still cannot pay.

Modern network incidents cross multiple boundaries:

- **Network:** routing, IP addressing, DNS network paths, firewalls, NAT, VPNs, load balancers, IDS/IPS, WAFs, and connectivity across zones.
- **Platform:** cloud VPCs/VNets, Kubernetes, container networking, ingress/service mesh, node health, runtime, secrets/certificates, and workload provisioning systems.
- **Application:** HTTP/API semantics, application authentication/authorization, dependencies, database pools, retries, timeouts, feature flags, business transactions, and data correctness.

To respond rapidly and safely, teams need **one unified coordination workflow** rather than three isolated investigations. Each team is responsible for verifying what it can prove, supplying evidence with timestamps and measurement points, making changes strictly within delegated authority, and understanding how its changes affect the other teams.

This lesson **Coordinating Network, Platform, and Application Teams** belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module. Its concepts connect with **firewalls, VPNs, IDS/IPS, segmentation, DNS, PKI/mTLS, telemetry, network threat modeling, Kubernetes/cloud networking, and packet analysis**. The goal is to build joint capability to **detect together, scope together, decide together, verify recovery together, and drive post-incident improvements**.

### 1.1. Competencies Gained

After this lesson, you will be able to:

1. Distinguish the **technical responsibilities** of network, platform, and application teams across each hop and component.
2. Stand up an incident command structure consisting of **Incident Commander (IC), technical leads, communications lead, scribe, and security lead** when needed.
3. Establish **RACI/DRI** ownership for triage, containment, network changes, application rollback, evidence collection, and incident closure.
4. Maintain **a single shared timeline** using UTC timestamps, correlation IDs, flow/trace IDs, deployment revisions, DNS answers, and alert states.
5. Run **client-to-application and reverse triage** without finger-pointing across team boundaries.
6. Separate **routing/TCP/TLS/DNS/WAF/ingress/service mesh/application/database** faults using evidence from each team.
7. Evaluate options—**host isolation, IP/domain blocking, rate limiting, failover, rollback, credential rotation**—by blast radius and business impact.
8. Practice internal/external communication, tabletop drills, recovery checklists, blameless post-incident reviews, and owner-tracked follow-ups.

### 1.2. One Unifying Principle

**Users do not care which team owns a broken path; they care whether the service is safe and working properly.** Therefore, during incident response, "owner of a layer" does not mean "sole owner of the incident." Teams must share **recovery goals, safety criteria, evidence, accountability, and decision processes**.

Never confuse **emergency coordination** with letting everyone freely modify production. Under emergencies, changes still require **authorized executors, runbook approvals, audit trails, and rollback plans**.

## 2. Responsibility Boundary Map Across the Request Flow

### 2.1. Map the Data Path Before Assigning Blame

~~~mermaid
flowchart LR
    U["User/partner"] --> DNS["DNS / edge resolution"]
    DNS --> EDGE["CDN / WAF / external LB"]
    EDGE --> FW["Network firewall / VPC routing"]
    FW --> ING["Kubernetes ingress / gateway"]
    ING --> SVC["Service / mesh / workload"]
    SVC --> APP["Application API"]
    APP --> DB["Database / queue / external API"]
    NET["Network team"] -. "Routing, transport, edge, policy" .-> FW
    NET -. "DNS/edge coordination" .-> EDGE
    PLAT["Platform team"] -. "Cluster/ingress/runtime" .-> ING
    PLAT -. "Service endpoints/mesh" .-> SVC
    APPTEAM["Application team"] -. "HTTP/business/dependencies" .-> APP
    APPTEAM -. "Data semantics" .-> DB
~~~

This diagram is a **logical** model and does not impose ownership boundaries on every organization. For example, one company may assign cloud load balancers to Platform, private DNS to Network, and database schemas to Application. **Actual ownership must live in the service catalog/runbook**, never guessed from product names.

### 2.2. Hops and Evidence Sources

| Hop | Verification Question | Typical Evidence Needed | Typical Lead Team |
| --- | --- | --- | --- |
| **Client / VPN / ZTNA** | Does the user have an authorized path and identity? | VPN/ZTNA logs, client path, auth signals | Network + Identity/Security |
| **DNS** | Which record did the client get, from which resolver, and when? | Resolver query logs, answer TTL, DNS policy | Network/Platform per ownership |
| **Internet edge / WAF** | Was the request rate-limited, challenged, or denied at the edge? | WAF actions, LB status, edge request ID | Network + Security |
| **Routing / NAT / firewall** | Was the packet forwarded or dropped, and via which route? | Flow verdicts, effective routes, NAT state | Network |
| **L4/L7 load balancer** | Which target was selected, and is upstream healthy? | LB health, target status, 4xx/5xx origin attribution | Network/Platform |
| **Kubernetes ingress** | Are route/host/path/cert/endpoints correct? | Controller logs, Ingress/Gateway config, endpoints | Platform |
| **CNI / service mesh** | Do Pod-to-Pod routes, mTLS, and policies allow traffic? | CNI flows, mesh control/data plane logs, cert status | Platform + Network |
| **Application API** | How was the request parsed, authed, processed, and answered? | Structured app logs, traces, error codes | Application |
| **Data stores / queues** | Are latency, quotas, pools, and transaction states healthy? | DB/queue metrics, app instrumentation | Application + DBA/Platform |
| **External provider** | Is the fault at a vendor or along the egress path? | Provider status, proxy logs, retries, contract | Application + Network |

**An HTTP 502 returned at the edge** does not automatically prove a network fault: 502 means a gateway/proxy encountered an issue communicating with upstream; upstream might be unready, timing out, misconfigured for TLS/mTLS, or returning an invalid response. Always pinpoint **the exact hop generating the status**.

### 2.3. Control Plane Differs from Data Plane

In cloud/Kubernetes incidents, distinguish:

- **Control plane:** declared API/config/route/Ingress/NetworkPolicy states, controller health, certificate issuance, deployment revisions.
- **Data plane:** where packets actually travel, how they are dropped/forwarded, which target the proxy selects, and whether the application processes requests.

For example, a NetworkPolicy existing in the Kubernetes API **does not by itself prove the CNI enforced it**. A valid Ingress object **does not prove the controller updated listeners**. A healthy load balancer target **does not guarantee valid business API logic**. Always pair desired state with observed behavior.

### 2.4. Shared Responsibility Does Not Mean "Nobody Is Accountable"

An incident may span multiple layers, yet must still have:

- **One Incident Commander** responsible for coordinating decisions and response cadence.
- **One DRI (Directly Responsible Individual)** for each action item or investigation branch.
- **One technical owner** for each modified configuration.
- **One scribe** (or equivalent recording tool) maintaining the timeline.
- **One communications lead** keeping internal/external messaging consistent.

In small teams, one person may wear multiple hats, but roles should be recorded explicitly and **high-risk change approvals** separated whenever possible.

## 3. Incident Command Structure and Roles

### 3.1. Incident Commander (IC)

The IC focuses on **goals, priorities, timing, and decisions**, and does not need to be the deepest DNS/TLS/Kubernetes specialist. Responsibilities:

1. Confirm the incident, open the incident ID/title, and set initial severity.
2. Assign accountable owners to each branch.
3. Establish an **update cadence** and a single central channel.
4. Require teams to report **facts, hypotheses, confidence, and next test**.
5. Control **concurrent changes** that could muddy results.
6. Select risk-informed containment/restoration paths with authorized owners.
7. Decide when to move to monitoring/closure per policy.
8. Ensure a post-incident review and action owners follow.

**The IC must never pressure a team into making unauthorized or policy-violating changes just to go faster.** When broader authority is needed, engage the designated change approver, on-call lead, or IR authority.

### 3.2. Network Lead

Leads **path analysis**:

- DNS reachability/resolution where owned by Network.
- IPv4/IPv6 routes, NAT, peering, VPN, zero-trust access.
- Firewall/ACL/SG/NSG, WAF/LB policies, DDoS mitigation.
- Packet captures, NetFlow/flow verdicts, and network timeouts.
- Impact analysis of reroutes, source/destination blocks, rate limits, or segment isolation.

The Network lead must answer **"which exact source travels through which hops, which rules apply, and where is the evidence?"**—not simply report "ping OK."

### 3.3. Platform Lead

Owns **runtime/cluster/cloud middleware**:

- Node/Pod readiness, restarts, rollout status, resource pressure.
- Ingress/Gateway API, Service/EndpointSlice, in-cluster DNS.
- CNI policies, overlays, service mesh mTLS, and gateways.
- Cloud controllers, certificates/secrets, and policy propagation.
- Autoscaling, stateful workload placement, capacity/availability.

The Platform lead answers **"do manifests match runtime, do services have healthy endpoints, and has policy propagated to the data plane?"**

### 3.4. Application Lead

Owns **application behavior and business transactions**:

- Error codes, correlation IDs, release/feature flags.
- Authentication/authorization, sessions, and API contracts.
- Dependency timeouts, connection pools, retries/circuit breakers.
- Database/queue failures and data consistency.
- Business impact, read-only/degraded modes, and application rollback.

The Application lead answers **"did requests reach the app and how far did processing get, what data is affected, and can users transact safely?"**

### 3.5. Security/IR Lead, Scribe, and Communications Lead

For incidents involving suspected intrusion or data exposure:

- **Security/IR lead:** assesses threats, evidence preservation, containment, compromise scope, credential response, and legal/notification contacts when needed.
- **Scribe:** logs **UTC timeline, evidence links, owners, decisions, actions, and status**; separates observations from hypotheses.
- **Communications lead:** issues **internal/external updates** matching verified facts and policy; avoids leaking attack details, secrets, or unverified causal claims.

Not every availability incident needs a full security war room. Conversely, whenever attack signs appear, **do not simply restart Pods** and destroy volatile evidence.

### 3.6. Roles Can Shift as New Evidence Emerges

For example, Network initially leads because packet loss is observed. Once drops are traced to a **CNI policy rolled out by Platform**, Platform becomes the technical owner of the fix while Network keeps verifying egress/return paths. **The IC maintains continuity throughout**, updating ownership clearly in the timeline—never pass incidents across teams by closing tickets and opening unlinked new ones.

## 4. Impact Classification, Prioritization, and Incident Activation

### 4.1. Severity Depends on Impact, Not on Which Team Is Suspected

Organizations may use **SEV1/SEV2/SEV3** or another internal scale. Criteria typically include:

- Severity of impact to **customers/core transactions**.
- **Availability** across regions or critical services.
- **Data integrity** or risk of duplicate transaction processing.
- **Confidentiality** and likelihood of credential/data exposure.
- Blast radius, duration, and urgency of recovery.
- User safety, regulatory, or contractual obligations.

Do not treat the table below as official severity policy:

| Illustrative Level | Suggested Conditions | Minimum Coordination |
| --- | --- | --- |
| **SEV1 — Critical** | Widespread outage of core service, suspected sensitive data leak, actively spreading incident | IC + leads + appropriate security/comms, frequent updates |
| **SEV2 — High** | Major degradation of an important function/region or rising risk | IC/DRI, involved teams, prioritized recovery |
| **SEV3 — Limited** | Narrow impact, safe workaround exists, no breach suspected | Direct owner, escalate if thresholds cross |

**Update cadences and response SLAs must follow the organization's approved runbooks/SLOs**, not a one-size-fits-all minute count.

### 4.2. Initializing the Incident Record

As soon as sufficient grounds exist:

~~~text
Incident ID:       INC-LAB-2026-008
Opened at UTC:     2026-11-28T09:00:00Z
Severity:          SEV2 (illustrative, adjustable)
Affected service:  checkout-api (staging lab)
Customer impact:   35% synthetic checkout requests return 502
First detected by: synthetic probe + ingress 5xx
IC:                designated on-call incident coordinator
Network lead:      on-call-network
Platform lead:     on-call-platform
Application lead:  on-call-checkout
Security lead:     invited only if threat hypothesis arises
Single timeline:   incident record / shared channel
Next checkpoint:   agreed by IC, noted in UTC
Current hypothesis: UNCONFIRMED
~~~

This is an **illustrative record**, not a real incident. A synthetic probe failure rate does not automatically equal 35% of real customer traffic; always state the **denominator and measurement source**.

### 4.3. Dual-Track Coordination

In severe incidents, the IC often separates:

- **Mitigation/restoration stream:** safely reduces immediate impact—e.g., draining traffic from unhealthy backends, toggling feature flags, or controlled rollbacks.
- **Investigation/evidence stream:** identifies root cause, impact scope, and preserves artifacts to prevent recurrence or missing attack traces.

Both streams must sync continuously. **Mitigation alters system state**, potentially erasing conntrack tables, ephemeral Pod logs, or memory contents. When compromise is suspected, the Security lead helps decide appropriate evidence preservation—though preservation must not paralyze urgent customer protection in emergencies.

### 4.4. Adjusting Severity and Scope With Evidence

Never cling to the initial SEV tier if impact shifts. Whenever **data exposure, lateral movement, credential compromise, or multi-region impact** appears, re-evaluate severity/escalation. Once operations stabilize, severity may step down per policy, yet **closure requires separate acceptance criteria**—a few minutes of green dashboards does not prove all transactions and queues recovered.

## 5. Three-Team RACI Matrix

### 5.1. What Is RACI and When Does It Help?

RACI assigns roles for **a specific task or decision**:

- **R — Responsible:** team/person executing the work.
- **A — Accountable:** ultimate decision/outcome owner under policy.
- **C — Consulted:** two-way input prior to decision.
- **I — Informed:** kept updated on outcomes.

Practical rule: **every decision row must have one clear A**; multiple R entries are fine when teams execute jointly, provided each sub-task has an explicit **DRI**. A table full of R/A across every column blurs ownership.

### 5.2. Reference RACI for Network Incidents With Application Impact

| Activity | IC | Network | Platform | Application | Security/IR |
| --- | :---: | :---: | :---: | :---: | :---: |
| Declare incident, severity, and update cadence | **A/R** | C | C | C | C if needed |
| Verify routing/ACL/NAT/firewall/LB paths | I | **A/R** | C | I | C if attack suspected |
| Verify Kubernetes ingress/CNI/node/service endpoints | I | C | **A/R** | C | C |
| Verify app traces, API errors, DB dependencies | I | I | C | **A/R** | C |
| Assess whether incident involves intrusion/data exposure | I | C | C | C | **A/R** |
| Approve cross-team recovery changes | **A** | R per owned layer | R per owned layer | R per owned layer | C if security affected |
| Execute targeted firewall rule change | I | **A/R** | C | C | C |
| Roll back Deployment/Ingress configuration | I | C | **A/R** | C | C if risky |
| Roll back application logic/feature flag | I | I | C | **A/R** | C |
| Decide evidence preservation on suspected compromise | I | C | C | C | **A/R** |
| Run post-recovery end-to-end business tests | I | C | C | **A/R** | C |
| Decide closure of incident coordination | **A/R** | C | C | C | C if security incident |

**This RACI is illustrative and does not override real organizational authority.** Organizations may require sign-off from a change manager, legal/privacy officer, business owner, or CISO for high-risk actions. Acting as IC does not authorize disabling firewalls or deleting forensic evidence. Follow prescribed **approval paths** for high-sensitivity changes.

### 5.3. Preventing RACI From Becoming Shelfware

During an incident call, nobody reads the matrix line by line. Instead, the IC states clearly:

> Network DRI checks edge flow drops, Platform DRI checks ingress endpoints, and Application DRI checks DB pool errors. Each posts evidence, time window, and next step before the next checkpoint; **nobody alters production outside approved actions**.

After every conclusion, assign **action owner + deadline/checkpoint + verification owner + rollback condition**. Without an explicit executor, a wiki RACI solves nothing.

### 5.4. Asset-Based Ownership Over Technology Labels

The same technology can be managed in multiple places:

- Cloud security groups controlled via Platform IaC, with Network consulted.
- Private DNS zones requested by app owners but implemented by Network/DNS.
- Service mesh mTLS CA managed by Platform, with workload certificate identities governed by Security policy.
- Edge CDN/WAF rules owned by Security, with Network operating routing.
- Database clusters owned by DBAs, with Application owning query behavior.

Record **specific entities and owners**—such as **edge-lb-prod-eu**, **cluster-a/namespace-payment**, and **checkout-api**—rather than vague labels like "K8s = platform" or "TCP = network."

## 6. Cross-Team Response Lifecycle: From Detection to Post-Incident Review

### 6.1. Connected Phases

~~~mermaid
flowchart TD
    DET["Detect: Alert / user report"] --> TRI["Triage: Impact + evidence + incident severity"]
    TRI --> COM["Command: IC, leads, owners, communication"]
    COM --> CON{"Immediate security threat?"}
    CON -->|Yes| SEC["Security-led containment + evidence protection"]
    CON -->|Unclear / No| REST["Mitigation + safe rollback/failover"]
    SEC --> REST
    REST --> VER["Verify: technical + business + security"]
    VER --> STABLE{"Stable over observation window?"}
    STABLE -->|No| TRI
    STABLE -->|Yes| CLOSE["Closure + stakeholder update"]
    CLOSE --> PIR["Post-incident review + prevention actions"]
~~~

This is a general flow. **Containment and restoration often run in parallel**, not strictly sequentially. Ongoing data loss prioritizes rapid containment; pure availability faults may prioritize safe rollback. All steps must align with organizational IR policy and avoid unnecessary evidence destruction.

### 6.2. Detect Phase: Producing Reliable Signals

Trigger sources include:

- Synthetic monitoring or external user reports.
- SLO burn-rate alerts, p95/p99 latency, error-budget exhaustion.
- WAF/IDS/IPS/NDR alerts for anomalous traffic.
- Cloud firewall denies, route shifts, VPC flow anomalies.
- Kubernetes readiness/error budgets and crash loops.
- Application 4xx/5xx spikes, DB pool saturation, queue backlogs.
- DNS failures or TLS certificate verification errors.
- Partner/provider notices of outages, maintenance, or threats.

**A single alert is never the root cause by itself.** Place signals onto one timeline and distinguish **observed symptom** from **possible cause**.

### 6.3. Triage Phase: Measuring True Impact

Capture:

1. Which services/functions are impacted, **who is affected**, and over what time window?
2. Which regions, tenants, user roles, or network paths are impacted?
3. What is the denominator: **total requests, synthetic probes, or real users**?
4. Is there evidence of **data integrity, confidentiality, or safety** impact?
5. When did it start relative to recent deployments, firewall/WAF policy edits, certificates, DNS, or cloud changes?
6. Does a safe workaround exist without broadening access privileges?
7. Is **missing traffic or dropped logging** skewing error percentages?

If a proxy returns 502, identify **whether 502 originated at edge, ingress, or app**. If clients report timeouts, distinguish **DNS failure, TCP connect timeout, TLS handshake timeout, and application response timeout**.

### 6.4. Contain/Mitigate Phase: One Controlled Change at a Time

Teams should agree on **change ordering** so effectiveness stays verifiable:

~~~text
Change proposal:
  incident_id:
  owner + authority:
  suspected failure:
  exact resources/scope:
  proposed action:
  expected positive effect:
  security / business side effects:
  how to verify:
  rollback:
  start/end UTC:
~~~

For example, if a WAF rule appears to block payment callbacks falsely, a safer change is a **narrow exception scoped by route, signed identity, and HTTP method** rather than disabling the entire WAF. If a database cluster is failing, rolling back the application may not help; verify the actual bottleneck first.

### 6.5. Restore Phase: Restoring Business Function, Not Just Green Lights

Verification must check:

- Network reachability for exact source/destination/port tuples.
- DNS/TLS/mTLS/identity policies remain intact.
- Ingress routes, healthy endpoints, and clean connection draining.
- Application error rates, latency, queue depth, DB health.
- **Business transactions** succeed cleanly without duplicates or dropped state.
- Affected regional/tenant users regain normal access.
- Non-essential paths remain blocked; no temporary diagnostic bypasses stay open.

**A Running/Ready Pod does not prove checkout succeeds or data stays consistent.** The Application team must provide business-level validation checks.

### 6.6. Observe and Close Phase

The IC proposes closure only when:

1. Recovery criteria are confirmed by owners using **metrics and synthetic/business checks**.
2. Lagging counters or asynchronous queues settle during an appropriate **observation window**.
3. Temporary workarounds have documented **owners, expirations, or follow-up change tickets**.
4. No unresolved threat suspicions remain unassigned to IR.
5. Final stakeholder updates and action items are recorded.

**Operational coordination closure** does not mean every root-cause thread is exhausted. Follow-up investigation may continue under explicit ownership, due dates, and preserved evidence.

## 7. Single Source of Truth: Incident Room, Timeline, and Evidence Board

### 7.1. Avoiding "Three Dashboards, Three Realities"

The network dashboard shows **packets forwarded**, platform shows **Pods Running**, and application shows **HTTP 503**. These observations do not contradict each other: packets may reach the Pod while the app fails contract checks, or platform probes miss business health.

Establish a **single source of truth** in the incident record/channel containing:

- Current impact summary and severity.
- IC, leads, on-call contacts, escalation paths.
- UTC timeline of observations and actions.
- Ranked hypotheses with evidence and confidence.
- Active changes and owners.
- Open questions and investigation threads.
- Next checkpoint and external comms status.

This serves as the **coordination record**, not a replacement for access-controlled log stores holding sensitive data.

### 7.2. Separating Fact / Hypothesis / Action / Decision

| Entry Type | Good Example | Avoid Writing |
| --- | --- | --- |
| **FACT** | "09:02 UTC, ingress log shows 502 for request ID r-1042, upstream timeout 30 s." | "Network is broken." |
| **HYPOTHESIS** | "Suspect ingress→backend connections denied by CNI after policy rollout." | "Platform definitely caused it." |
| **ACTION** | "Platform DRI checking CNI flow verdict for Pod UID P at 09:02." | "Re-check the system." |
| **DECISION** | "IC approves rollback of policy rev 8 to rev 7 in namespace X, reverting if errors persist." | "Decided to roll everything back." |
| **UNKNOWN** | "No upstream capture in AZ-B; that path remains unverified." | "Other AZs are probably the same." |

Include **author, event/ingest timestamps where available, evidence links, and confidence**, especially across shift handovers.

### 7.3. Standardized UTC Timeline

~~~text
09:00:04Z  FACT      Synthetic checkout p95 breached SLO
09:00:31Z  FACT      Edge 502 count surged in region east
09:01:12Z  FACT      Ingress rollout revision 42 completed (Kubernetes API)
09:02:07Z  HYPOTHESIS  CNI policy propagation impacting backend
09:02:30Z  ACTION    Network DRI inspecting flow verdicts; Platform DRI checking Pod UIDs
09:03:18Z  FACT      CNI log: ingress Pod -> backend Pod TCP/8443 DROPPED
09:04:00Z  DECISION  Roll back narrow NetworkPolicy per authorized runbook
09:05:20Z  FACT      Egress path test PASS; synthetic checkout 200 OK
09:06:00Z  UNKNOWN   Did timed-out user transactions generate duplicate retries?
09:06:30Z  ACTION    Application DRI inspecting idempotency keys and queue state
~~~

All entries are **simulated**. Record both **event time** and **observed time** when log ingestion lags; never blindly order events using timestamps from an unsynchronized clock.

### 7.4. Evidence Board and Source Limits

| Evidence | What It Supports | What It Does Not Prove |
| --- | --- | --- |
| **Flow verdict DROPPED** | Packet/flow blocked at that enforcement point | All alternate paths are blocked |
| **TCP handshake complete** | TCP established at measurement point | TLS/app authorization succeeded |
| **TLS ServerHello** | Server replied/proposed TLS parameters | Client trusts cert or HTTP succeeded |
| **HTTP 502 at ingress** | Ingress hit an upstream failure per logs | Network is root cause |
| **Pod Ready** | Readiness probe passed per spec | Every business workflow is healthy |
| **App trace 5xx** | Requests through traced spans errored | Untraced traffic is error-free |
| **DNS NOERROR** | Resolver returned an answer for name/QTYPE | Client actually used that answer |
| **DB pool exhausted** | App couldn't acquire a pool connection | Database server is necessarily down |
| **WAF challenge/deny event** | Edge applied policy to that request | Other clients/regions hit the same rule |
| **Cloud audit change** | Who modified a setting and when | Data plane immediately enforced it |

**Always tag evidence with sensor/hop and observation scope**, especially when proxies, NAT, and caches add layers.

### 7.5. Correlation IDs and What Must Stay Out of the War Room

Systems should propagate **trace IDs, request IDs, connection IDs, policy IDs, and workload identities** reliably with appropriate retention. Never use **session tokens, passwords, API secrets, private keys, or raw personal data** as correlation IDs.

Watch out for proxies and ephemeral addressing:

- **Client-generated request IDs** can be spoofed or duplicated; gateways must validate or generate trusted audit IDs.
- Distributed tracing **`traceparent`** is helpful for path tracking but does not guarantee identity.
- **NAT source IPs** do not always map to the original user/workload.
- One **TLS session** can carry many HTTP/2 requests.
- **Kubernetes Pod IPs** get recycled; correlate via Pod UID and timestamp.

Note ambiguities explicitly before ordering containment.

## 8. Shared Protocol for Layered Triage

### 8.1. Start From the User Symptom

An outside-in approach:

~~~mermaid
flowchart TD
    A["Customer reports API/network error"] --> B{"DNS resolution accurate?"}
    B -->|No| C["DNS resolver, split horizon, cache, zone policy"]
    B -->|Yes| D{"TCP/QUIC/transport reaches target?"}
    D -->|No| E["Routes, firewall, NAT, VPN, LB listener, packet loss"]
    D -->|Yes| F{"TLS/mTLS handshake succeeds?"}
    F -->|No| G["Cert trust, SNI, ALPN, client cert, mesh/ingress"]
    F -->|Yes| H{"HTTP request reaches route/upstream?"}
    H -->|No| I["WAF, ingress, URL/Host, Service endpoints"]
    H -->|Yes| J{"Application processes request?"}
    J -->|No| K["App errors, dependency timeouts, DB/queue"]
    J -->|Yes| L{"Business transaction succeeds?"}
    L -->|No| M["Data integrity, authz, idempotency, business logic"]
    L -->|Yes| N["Record recovered path + coverage"]
    C --> O["Synthesize evidence + owners + next test"]
    E --> O
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
~~~

No step allows concluding from **a single ping**. The IC guides teams to feed **observations, hypotheses, verification tests, and outputs** into one timeline.

### 8.2. Distinguishing Commonly Confused Failures

| Observation | First Investigation Lead | Avoid Jumping To |
| --- | --- | --- |
| **NXDOMAIN** | DNS zone/hostname, search suffix, split DNS | Firewall blocking TCP |
| **SERVFAIL** | Recursive resolver, upstream/DNSSEC, policy | Domain definitely doesn't exist |
| **TCP SYN timeout** | Route/ACL/SG/VPN/LB listener | Expired TLS certificate |
| **TCP RST** | Host/app close, firewall/proxy reset, state | Who sent the RST from one capture alone |
| **TLS unknown_ca** | Client truststore, chain, right TLS hop | Server was compromised |
| **TLS handshake_failure** | Versions/ciphers/groups, client cert, policies | Single universal cause |
| **HTTP 401** | Authentication/token/identity | Network link is down |
| **HTTP 403** | Application/WAF/authorization policy | User just needs a VPN route |
| **HTTP 429** | Quota/rate limit at app/gateway/WAF | Definitely a DDoS attack |
| **HTTP 502** | Proxy/ingress upstream connection/protocol | All Pods are dead |
| **HTTP 503** | Unavailable origin/target/capacity | Definitely DNS |
| **HTTP 504** | Proxy upstream timeout or slow backend | Definitely firewall |
| **Pod CrashLoopBackOff** | Process/image/config/dependency | Definitely network |
| **Readiness PASS + synthetic fail** | Business path uncovered by health probe | Application is healthy |

### 8.3. Two Independent Checks Beat One Assumption

When suspecting firewall drops between ingress and backend:

1. **Platform:** confirm ingress Pod UID, backend endpoint IP/port, Service/EndpointSlice, and CNI policy revision at event time.
2. **Network:** check flow verdicts and routes/SGs/NSGs at source and destination; note observation points.
3. **Application:** verify whether backend saw the request ID; if absent, focus on network/proxy; if received and errored, inspect app/dependencies.

A **small, approved synthetic request** helps generate clean correlation IDs—do not flood an overloaded system. If a breach is suspected, coordinate probing with IR to preserve evidence.

### 8.4. Every Team Bounds Its Claims

Instead of:

> "Network is OK, not our issue."

Write:

> "At 10:15 UTC, 20/20 TCP connection attempts from subnet client-test to edge-LB TCP/443 completed within 80 ms; **edge→backend and HTTP business flow remain unverified**."

This statement is **evidenced, has a denominator, and states its limits**. A 20-request synthetic check is illustrative and does not automatically represent all users/regions, nor should it run if load risk exists.

## 9. Network Team: Gathering Connectivity and Policy Evidence

### 9.1. Questions Network Must Answer

1. **Source identity:** which client subnet, VPN address, Pod/node/egress gateway, or NAT IP is the true source?
2. **Destination:** which IP/port was targeted at event time? Did DNS point to the right region/LB?
3. **Route:** did traffic traverse the expected default gateway, transit, peering, tunnel, or firewall?
4. **Enforcement:** which SG/NSG/ACL/firewall/WAF/IDS/IPS rule permitted or denied it?
5. **State:** did TCP handshake complete? Any RSTs, retransmissions, zero windows, timeouts, or packet loss?
6. **Return path:** is routing symmetric, and did stateful firewall/conntrack handle return packets?
7. **Scope:** is failure isolated to one site/region/subnet/IPv4/IPv6 or a subset of workloads?
8. **Recent changes:** ACLs, routes, NAT, VPNs, edge certificates, WAF rules, or LB targets?

**The Network lead never stops at "port 443 is open."** Prove **exact source → exact destination → exact hop → exact timestamp**, and declare unmeasured segments.

### 9.2. Network Evidence Matrix

| Source | Useful Facts | Blind Spots |
| --- | --- | --- |
| **Firewall flow verdict** | ACL/policy ID, src/dst, allow/drop, timestamp | One hop allowing traffic doesn't prove downstream hops allow it |
| **Effective routes** | Next hop, subnet routes, peering/VPN | Control plane can briefly lag data plane |
| **NAT state/translation** | Original→translated tuple, egress gateway | Shared NAT IP hides original client |
| **VPC/VNet flow logs** | Tuples, bytes, time window | May sample/aggregate; no L7 payloads |
| **LB/WAF edge logs** | Rule actions, targets, status origin, rate limits | Doesn't expose internal backend business failures |
| **Packet capture** | SYN/ACK, TLS ClientHello, fragmentation, drops | May capture one direction only or contain PII |
| **DNS resolver** | QNAME/QTYPE/response/TTL/source | Client caches, external DoH, direct IP access |
| **VPN/ZTNA logs** | Session/identity, tunnel routes, posture checks | Active tunnel doesn't prove app reachability |

### 9.3. Read-Only Commands on a Linux Lab Host

On an **authorized VM/lab host**, inspect network state safely without altering configuration:

~~~bash
# Interfaces and addresses.
ip -br address

# IPv4/IPv6 routing tables.
ip -4 route show
ip -6 route show

# TCP socket states.
ss -tn

# Example path check to documentation IP; substitute real lab IP when testing.
ip route get 192.0.2.20
~~~

**`ip route get`** only queries the kernel's current routing decision for those parameters; it **sends no packets** and does not verify firewall acceptance. Linux namespaces, policy routing, VPNs, and container networking mean host routes may differ from Pod routes.

Never run destructive commands like **`iptables -F`**, **`nft flush ruleset`**, or default-route deletions unapproved during an incident: they can expose networks or sever unintended services.

### 9.4. Packet Captures Must Be Scoped

When PCAP is needed, prefer:

- Capturing strictly authorized **source/destination/port** filters for brief intervals.
- Bounding byte snaplen/packet counts to what is necessary.
- Recording the **capture point** and clock status.
- Avoiding session secrets or decrypted payloads unless strictly required.
- Accounting for NAT/proxies altering 5-tuples and TLS termination when comparing client vs. server captures.

**A PCAP showing no server response** does not prove the server didn't reply: one direction could be dropped, the sensor could drop packets, or the wrong interface was tapped.

### 9.5. DDoS and Volumetric Pressure

When suspecting DDoS, the Network lead must:

1. Measure **PPS/BPS/connections/request rates** at edge and capacity limits—not just 5xx counts.
2. Distinguish legitimate traffic surges (campaigns/batches) from abusive patterns.
3. Evaluate rate limiting/WAF/upstream scrubbing alongside Security.
4. Inspect LB/ingress/node CPU/memory/queues alongside Platform.
5. Inspect expensive endpoints, heavy queries, retry storms, and real traffic alongside Application.
6. Choose the mitigation with **minimal collateral impact on legitimate traffic**; record exact rule scope and expiry.

Never block entire ASNs, countries, or wide IP ranges simply because traffic surged without evidence and impact analysis. CDNs and carrier NAT cause vast numbers of legitimate users to share source IPs.

### 9.6. Network → Platform/Application Handoff Example

A clear handoff:

~~~text
Network finding:
  Time: 2026-11-28T09:03:18Z (lab)
  Flow: ingress Pod 10.40.2.18:53012 -> backend 10.40.4.25:8443
  Observation: CNI egress verdict DROPPED at named hook
  Policy: netpol-backend-restrict revision 8
  Scope: affected namespace, observed 4 flow attempts
  Attribution: Pod UIDs confirmed using event-time mapping
  Unknown: behavior on secondary interface / other AZs
  Requested next check:
    Platform confirm policy selection and desired revision.
    Application confirm backend request ID absent for these tests.
~~~

Addresses and data above are **simulated**. A CNI drop verdict at one hook does not prove every egress path of the Pod is blocked; attach exact observation points.

## 10. Platform Team: Checking Runtime, Controllers, and Internal Paths

### 10.1. Separating "Desired State" From "Actual Runtime"

Platform must verify:

- Kubernetes manifests are accurately declared (Deployment, Service, Ingress/Gateway, NetworkPolicy, Secret, ConfigMap).
- Controllers reconciled cleanly and data planes received the update.
- Pods/Nodes are healthy with active endpoint readiness and sufficient resources.
- Services/EndpointSlices point to **the right Pods, ports, and regions/zones**.
- CNI, firewall, mesh sidecar, and enforcement agents actually applied new policies.
- Workload certificates/identities are valid with proper expiry and trust chains.
- Recent rollouts/rollbacks, autoscaling, or node replacements correlate with error onset.

**A Ready Deployment does not prove Service routing works**; readiness probes often hit lightweight local health endpoints.

### 10.2. Read-Only Kubernetes Commands in an RBAC-Authorized Lab Cluster

~~~bash
# Strictly within namespaces and workloads you are authorized to inspect.
kubectl get deployments -n incident-lab
kubectl get pods -n incident-lab -o wide
kubectl get services -n incident-lab
kubectl get endpointslices -n incident-lab
kubectl get ingress -n incident-lab
kubectl get networkpolicies -n incident-lab

# Replace placeholders with object names provided by the owner.
kubectl describe deployment checkout-api -n incident-lab
kubectl describe service checkout-api -n incident-lab
kubectl describe pod checkout-pod-lab -n incident-lab
~~~

These commands read **API/control-plane state**, not data-plane packet or HTTP success. In real clusters, **list/watch** scopes may be restricted; a **Forbidden** error reflects RBAC, not missing objects. Never borrow another user's kubeconfig to bypass permissions.

### 10.3. Kubernetes NetworkPolicy vs. Actual Enforcement

Standard NetworkPolicies selecting Pods and restricting ingress/egress rely on **CNI enforcement**. When investigating:

1. Verify namespace, **label selectors, and Pod UIDs at event time**.
2. Check which policies isolate ingress/egress for the Pod.
3. Inspect **sources/destinations, ports, namespaceSelectors, podSelectors**.
4. Correlate CNI flow verdicts with the active **policy revision**.
5. Check for `hostNetwork`, NodeLocal DNSCache, secondary interfaces, SR-IOV, or service mesh bypassing standard CNI paths.
6. Distinguish Kubernetes API policies from **cloud security groups** that may block at another layer.

A **newly added allow NetworkPolicy** does not automatically override a **cloud firewall deny** below it. CNI-specific extensions also carry custom precedence rules; never assume standard semantics cover vendor extensions.

### 10.4. Service Mesh and mTLS

When ingress calls backend through a service mesh:

- Network may report **TCP connectivity** succeeding.
- Mesh control plane may report failures in **certificate trust, workload identity, or authorization policies**.
- The application process may **never see requests** if the sidecar/gateway rejects them beforehand.
- Proxies can terminate and re-originate TLS, creating multiple distinct TLS hops and log streams.

Distinguish an **mTLS handshake error**, a mesh **HTTP RBAC deny**, and an **app-level 403**. TCP connect success alone never proves mesh authorization passed.

### 10.5. Rollouts and Configuration Drift Over Time

In post-deploy incidents, the Platform lead must examine:

| Attribute | Why It Matters |
| --- | --- |
| **Deployment revision / image digest** | Identifies actual code/runtime version |
| **ReplicaSet / Pod UID history** | Prevents attributing old logs to new Pods sharing an IP |
| **Ingress / Gateway revision** | Did routes, hosts, paths, or certificates change? |
| **NetworkPolicy / CNI version** | Did policy intent or enforcement change? |
| **Secret / CA rotation** | mTLS trust and cert expiration may vary across Pods |
| **HPA / node scaling** | New Pods/nodes may differ in network policies or endpoints |
| **DNS / CoreDNS updates** | Search suffixes, resolver timeouts, NXDOMAIN shifts |
| **Cloud LB target health** | Do L4/L7 probes match true business readiness? |

If errors appear only in one AZ or node, check for **stale CNI state, node-local DNS/conntrack issues, certificate secrets, or route drift**—do not open cluster-wide rules before bounding the scope.

### 10.6. Platform → Application/Network Handoff Example

~~~text
Platform finding (lab):
  Resource: cluster-a / namespace checkout / ingress-checkout
  Revision: checkout rollout 42; ingress policy 8
  Observed: 6/6 backend Pods Ready; Service endpoints include all 6
  CNI: new policy selects ingress Pods, egress to backend/8443 denied
  Control plane: policy object present
  Data plane: drop logs corroborate revision 8
  Unknown: some long-lived TCP sessions may remain established
  Request:
    Network validate route and firewall at next hop.
    Application validate synthetic transaction after narrow fix.
~~~

**Ready** status here does not replace business readiness; the Application DRI must execute end-to-end verification.

## 11. Application Team: Proving Business Impact and Dependency Faults

### 11.1. Look Beyond Status Codes

Application must supply:

- **Affected operations:** login, checkout, upload, webhook, payment capture, order confirmation?
- **Request correlation:** trace/request IDs, authorized tenant/service identities.
- **Error class:** timeouts, 5xx, authn/authz, database deadlocks, rate limiting, business validation.
- **Dependency graph:** DBs, queues, caches, third-party APIs, token issuers, feature flag services.
- **Retries / idempotency:** do retries risk duplicate processing, dead-letter queues, or backlogs?
- **Data integrity:** are transactions pending, committed, rolled back, or needing reconciliation?
- **Release / change:** code revisions, config/feature flags, library/SDK updates.

**An HTTP 200 response does not prove a valid transaction** if business state is wrong or side effects failed. For payments, check **transaction state and deduplication**—never replay failed requests manually without confirming idempotency.

### 11.2. From Symptoms to Hypotheses

| Application Observation | Hypothesis | Corroborating Data |
| --- | --- | --- |
| **Requests absent in app logs** | Blocked upstream of process or logging outage | Ingress/WAF/CNI logs, trace coverage |
| **Request arrives but DB connects time out** | Route/SG block, pool exhaustion, DB overload | Platform/network flows + DB metrics |
| **Specific API route returns 403** | App authz or gateway policy | Auth decision logs, WAF/mesh policies |
| **Callbacks fail to return after DNS shift** | Wrong public DNS/region/partner allowlist | Resolver, edge/LB logs, partner status |
| **Client timeouts after release** | Slow app processing, retry storm, or infra bottleneck | Traces, heap/CPU, dependency timings |
| **502 only on large uploads** | Proxy request-body limit/timeout or app streaming | Edge/ingress configs, app body handling |
| **Duplicate transactions post-failover** | Retry/idempotency bug, queue redelivery | Business transaction logs, outbox/queue state |
| **All application logs suddenly stop** | Logging pipeline failure or app process crash | Collector health, node logs, synthetic probes |

### 11.3. Tracing Identifies Whether the Final Hop Executed

Distributed traces may show spans such as:

~~~text
edge.request (traceID=T1)
  -> ingress.forward
    -> checkout-api.handler
       -> pricing-service.call
       -> database.query
       -> payment-provider.request
~~~

If a trace ends at **`ingress.forward`**, that suggests focusing on ingress→app, yet **does not conclusively prove the app missed the request**: instrumentation, sampling, header propagation, or trace exporters might fail. Always cross-check **app logs and independent metrics**.

**Never insert user passwords, bearer tokens, or payment cards into trace attributes** just for correlation. Use policy-compliant tenant/role identifiers suited to log access controls.

### 11.4. Timeout Budgets and Retry Amplification

A request passes through nested timers:

~~~text
Browser timeout:          30s (example)
Edge proxy timeout:       25s
Ingress upstream timeout: 20s
App DB request timeout:   15s
Payment SDK retry policy:  3 attempts
~~~

These values are **illustrative only**, not recommended defaults. Misaligned timers can cause the edge to return **504** while backends continue processing, leading to **duplicate retries**. When dependencies slow down, retries lacking jitter/backoff trigger a **thundering herd** that worsens network, CPU, pool, and provider saturation.

Application teams should:

- Know the **end-to-end deadline** and per-hop timeouts.
- Verify whether retries are safe/idempotent.
- Throttle fan-out/concurrency during recovery if needed.
- Engage circuit breakers or degraded modes per design.
- Never raise timeouts indefinitely while backends are overloaded.

### 11.5. Application Authorization Differs From Network Reachability

An HTTP 403 can originate from WAF, gateway, service mesh, or application code. If the backend received the request and rejected **tenant/resource ownership**, opening firewall ports **will not fix it** and enlarges the attack surface.

Conversely, when a gateway policy blocks traffic before reaching app logs, Application must specify the **expected route/identity/operation** so Network/Platform can verify a narrowly scoped grant.

### 11.6. Bounded Application Handoff Example

~~~text
Application finding (lab):
  Request: trace T1, checkout POST /orders
  Time: 09:02:07Z
  Route: ingress -> checkout API
  Handler reached: NO, verified in application access logs for request ID T1
  Overall request result: 502 at ingress
  Available evidence: ingress forward attempt, app log search, synthetic request
  Logging health: NORMAL for peer requests in same window
  Suspected layer: ingress->backend path or mesh interception
  Needed: Platform CNI/mesh verdict, Network route/firewall logs
  Business risk: retries may create duplicate orders; hold uncontrolled replay
~~~

**Never rely solely on a missing trace** as proof the handler never ran. Confidence rises substantially when **logging shows active heartbeats, ingress holds the request ID, and peer requests log normally**.

## 12. Containment, Mitigation, and Rollback Decisions Stay Connected

### 12.1. Distinguishing Three Action Types

| Action Type | Goal | Examples | Risk If Done Poorly |
| --- | --- | --- | --- |
| **Containment** | Halt harm or spread of an active threat | Isolate compromised workload, revoke tokens, block specific egress destination | Destroying evidence or severing legitimate business flows |
| **Mitigation** | Reduce symptoms before root cause is finalized | Rate-limit a route, throttle rollout traffic, temporary regional shift | Masking root cause or creating new bottlenecks |
| **Rollback / recovery** | Restore a known-working state | Revert Ingress/CNI/WAF policy revision, roll back app release | Re-introducing prior vulnerabilities or schema incompatibility |

One change may span multiple categories, yet its **purpose and pass criteria** must stay clear. For example, rolling back a faulty NetworkPolicy restores availability, but could re-open out-of-policy egress if the prior revision lacked safeguards.

### 12.2. Change Authority Differs From Investigation Authority

The IC coordinates priorities; component owners execute within **runbooks, IAM/RBAC, and approval gates**. For major changes:

1. Record **current state, policy revision, and owner**.
2. List **consulted roles**, especially Security when network trust boundaries shift.
3. Define **blast radius** across tenants, regions, clusters, ports, and protocols.
4. Propose the **smallest reversible change**.
5. Specify **positive and negative verification tests**.
6. Set a metric- and time-bound **rollback trigger**.
7. Execute only with proper **authority and live monitoring**.
8. Update the timeline immediately with the exact deployed revision.

**Never unilaterally disable WAFs, open `0.0.0.0/0`, turn off mTLS, or wipe all NetworkPolicies** just to see if errors vanish. If an emergency exception is required, bind it with scope, expiration, and audit tracking.

### 12.3. Emergency Change Windows Require Sequencing

During an incident, **simultaneous uncoordinated changes** make causal attribution impossible. If Network loosens ACLs, Platform restarts Pods, and Application rolls back code in the same minute, recovery reveals neither what fixed it nor what new exposure opened.

Practice template:

~~~text
Decision ID: DEC-07
Approved by: Authorized incident/change role
Technical owner: Platform DRI
Current revision: CNI policy 8
Proposed revision: CNI policy 7 (scoped ingress->backend only)
Start UTC: documented
Expected improvement: TCP/8443 flow no longer DROPPED
Security invariant: All non-approved egress remains denied
Positive test: synthetic order read or safe validation
Negative test: unrelated management endpoint still denied
Abort/rollback trigger: new errors or security invariant fails
Verification owner: Network + Application DRI
~~~

This is a template, not an executable command. For **active compromise containment**, urgent parallel actions may be unavoidable to stop imminent harm, provided the IC records dependencies and timestamps for each change.

### 12.4. Containment Can Destroy Volatile Evidence

Actions like **rebooting hosts, deleting Pods, flushing conntrack, rotating secrets, isolating subnets, or scaling to zero** alter or erase volatile state. Whenever compromise is suspected:

- **Security/IR lead** identifies which logs, memory, flows, or cloud audits need preservation.
- **Platform/Network** selects isolation points that curb harm while preserving accessible evidence.
- **Application** protects **transaction logs, data-access audits, queues, and consistency state**.
- Decisions weigh **user/service protection** against forensic needs.

**Do not delay urgent protective containment just to preserve every single byte of logs**; follow risk-based policy and log explicitly what could be lost versus captured.

### 12.5. Recover Without Reopening Old Attack Paths

Tempting shortcuts create risk:

| Tempting Workaround | Hidden Risk | Safer Alternative |
| --- | --- | --- |
| Allow all outbound from app servers | Drops egress/DLP controls | Narrow allow scoped by workload/destination/protocol |
| Disable WAF across whole domain | Exposes unrelated routes | Time-boxed exception scoped by route/rule/identity |
| Turn off inter-service mTLS | Drops peer authentication | Fix cert/trust/identity at exact hop; HA cert rotation |
| Expose private origin directly | Bypasses edge policy/logging | Restore proxy/LB or failover to sanctioned route |
| Roll back whole cluster | Massive blast radius | Roll back exact affected revision/object/namespace |
| Skip TLS certificate validation | Opens MITM/misrouting risk | Fix SANs, CA, truststore, and routing |
| Purge queues to clear backlog | Loses transactions/data | Controlled drain/replay with idempotency |
| Set unbounded retries | Amplifies overload | Bounded retries, backoff, circuit breakers |

### 12.6. Independent Post-Change Verification

Never let only the executor declare PASS. Apply **cross-team verification**:

- **Network** confirms allowed source→destination flows work and **unauthorized paths remain blocked**.
- **Platform** confirms data planes, controllers, and runtimes apply the target revision cleanly.
- **Application** confirms business actions and data integrity, beyond HTTP status codes.
- **Security** confirms containment/identity invariants hold when threat risk exists.
- **IC** synthesizes pass/fail outcomes and decides whether to proceed or roll back.

## 13. When the Incident Involves Network Security: IR, Authority, and Evidence

### 13.1. Distinguishing Availability Incidents From Security Incidents

Incidents often look identical at first glance:

- DNS anomalies from resolver outage **or** unauthorized config tampering.
- WAF/IDS alerts from marketing campaign surges **or** exploitation/abuse.
- CNI egress deny spikes from misconfigured app **or** compromised workload.
- VPN login failures from MFA provider outage **or** credential stuffing.
- TLS errors from botched cert rotation **or** unauthorized proxy/certificate injection.

Classification must rely on **corroborated events and trust boundaries**, never on one isolated metric.

### 13.2. Building a Shared Threat Hypothesis

Suppose Security hypothesizes: **a workload may be compromised and attempting outbound transfer to an unapproved destination**.

| Team | Supporting Evidence | Must Protect |
| --- | --- | --- |
| **Network** | Egress flows, DNS/Proxy logs, IDS/IPS hits, firewall verdicts | Route/ACL state, NAT mappings, packet artifacts |
| **Platform** | Pod UID, image digest, runtime events, service account, Node/CNI logs | Ephemeral runtime/container state and audits |
| **Application** | Data read/export audits, request IDs, service identity scopes | Transaction/data integrity and app logs |
| **Security/IR** | Timeline, indicators, identity compromise proof, containment priority | Evidence custody, incident tiering, coordination |

A **large outbound byte count** does not by itself prove exfiltration; it could be a legitimate backup or batch export. Conversely, **an allowlisted destination** does not guarantee authorized data sharing: app authorization and DLP still govern intent and payload.

### 13.3. Never Lose Source Attribution to NAT or Recycled Pod IPs

In Kubernetes/cloud, a public NAT IP or Pod IP **is not a durable identity**. Trace attribution across:

~~~text
Flow event time (UTC)
Original source IP:port / translated tuple
Cluster + Node + Namespace
Pod UID + workload owner + image digest
ServiceAccount/workload identity
Destination IP:port / domain context
Sensor + observation point + verdict
Associated app access/export event
Confidence and gaps
~~~

Never blame a **currently running Pod sharing an old IP** for network behavior recorded before that Pod started. Network and Platform must exchange **historical assignment mappings**; Application/Security validate data impact.

### 13.4. Reversible Containment Options

Risk-tiered options include:

- Restricting egress of **a single workload/Pod group** toward unapproved destinations.
- Revoking/rotating **workload tokens, service-account permissions, or credentials** per approved plan.
- Blocking a verified **destination/domain** while avoiding shared CDNs/services.
- Moving the endpoint/host into a prepared quarantine zone.
- Temporarily throttling **sensitive API export functions** if data loss is suspected.
- Rebuilding the workload from a **known-good immutable image** after evidence capture and owner sign-off.

**Never use real public Internet IPs/hostnames as targets for attack testing.** Run containment checks solely against organization-controlled test endpoints.

### 13.5. Evidence Preservation and Chain of Custody

Example evidence manifest record:

~~~text
Evidence ID: E-INC-LAB-008-04
Source: egress gateway flow log (lab)
Event window: 2026-11-28T09:00:00Z..09:05:00Z
Collector ID and format:
Hash / integrity digest:
Storage location with RBAC:
Collected by authorized analyst:
Related Pod UID / asset ID:
Original event preserved? yes/no
Normalized transformation:
Retention/handling classification:
Known gaps / sensor loss:
~~~

When sharing across teams, pass **references to access-controlled evidence repositories**—avoid dropping raw PCAPs containing credentials or PII into general chat channels.

### 13.6. Do Not Let Containment Blind Your Response

Severing all network traffic for a cluster or region can cut off:

- Log shipping and telemetry.
- Identity/PKI/certificate renewals.
- Control-plane recovery access.
- Health checks and disaster recovery.
- In-flight transactions needed to preserve data consistency.

Network/Platform and Security must confirm **management planes and forensic visibility** survive containment. If cut off, use an approved out-of-band path—**never silently reopen untrusted egress** just to retrieve logs.

### 13.7. Data Exposure and Legal Communication Caution

When a breach is possible, **Security/Privacy/Legal** assess regulatory or contractual notification duties. Engineers must never state "no data was exposed" merely because logs with known blind spots showed nothing. Likewise, never declare "data was stolen" based solely on network flow counters.

Accurate phrasing:

> "We confirmed anomalous outbound connections from workload X to destination Y. There is currently insufficient evidence to conclude what data, if any, left the environment; correlation of application data-access logs is underway."

## 14. Incident Communication: Cadence, Precision, and Handovers

### 14.1. Every Update Answers Five Questions

Keep updates crisp:

1. **Impact:** who/what is affected, severity, and scope?
2. **Observed facts:** what evidence is confirmed and from which source?
3. **Current hypothesis:** what is suspected and at what confidence?
4. **Actions:** who is doing what, and are production changes active?
5. **Next checkpoint:** when is the next update and what triggers priority shifts?

**Do not turn status updates into debates over which team owns blame.** Competing unproven hypotheses can coexist temporarily, provided each has an owner and a discriminating test.

### 14.2. Concise Internal Update Template

~~~text
[INC-LAB-008] Update at 09:15 UTC
Impact: Checkout 502 elevated in region east; 2/3 synthetic routes affected.
Confirmed: TCP to edge healthy; ingress->backend/8443 drops observed
           on named CNI enforcement point after revision 8.
Unknown: Total real-user error rate; app transaction retry consistency.
Actions: Platform preparing scoped rollback (approved by change owner).
         Network verifying rule before/after.
         Application checking idempotency and business endpoints.
Risk: Broad policy rollback could reopen egress; negative tests required.
Next checkpoint: agreed UTC time in incident channel.
~~~

Percentages above are **illustrative**; never reuse placeholders in real reports. When numbers come from synthetic probes, state that explicitly.

### 14.3. Customer Communication Template

External comms should emphasize **confirmed symptoms, scope, active mitigation, and update channels**—never speculate about causes or attacks prematurely:

~~~text
We are investigating an issue causing slowness or failures for some
checkout requests in one service region. Operations teams are working to
mitigate impact and verify transaction integrity. We will post verified
updates on our official status channel as more information is confirmed.
Users should avoid repeatedly resubmitting transactions if an outcome is
uncertain, and instead check order status first.
~~~

This is an **illustrative template**; adapt it to the actual service, comms policy, and transaction state. Never promise a recovery ETA without credible backing.

### 14.4. Never State Hypotheses as Facts

| Misleading Statement | Accountable Phrasing |
| --- | --- |
| "Network is clean." | "Zero flow denies observed at two checked hooks; AZ-C remains uncovered." |
| "Kubernetes is OK." | "6/6 Pods Ready, though synthetic checkout still fails." |
| "No data leaked." | "No evidence confirming data loss yet; gaps X/Y under check." |
| "DDoS from country Z." | "Edge sees elevated traffic from multiple sources; nature and scale unverified." |
| "Deploy broke it." | "Onset correlates with deploy rev 42; causal link under verification." |
| "Issue completely resolved." | "Mitigation applied, business tests PASS in observation window, monitoring continues." |

### 14.5. Shift Handovers

At shift change, summarize:

~~~text
Incident ID and current SEV:
IC and outgoing/incoming leads:
Current impact and business risk:
Confirmed facts with evidence links:
Live hypotheses + confidence:
Changes already deployed + exact revisions:
Pending tests and owners:
Rollback/containment conditions:
Known telemetry gaps and incomplete analysis:
Next checkpoint and external communication owner:
Temporary exception expiry / follow-up ticket:
~~~

Handover is not complete with a bare "handed over" message. Incoming leads must confirm **understanding of active mitigations, needed permissions/credentials, restricted actions, and next steps**. During critical instability, the outgoing IC retains command until transfer is explicit.

### 14.6. Logging Disagreements Objectively

Network may favor rolling back a firewall change while Security objects because the prior rule blocked a data-leak path. Resolve through evidence, not emotion:

1. Record the **two competing goals**: availability vs. exposure.
2. Require **evidence, impact, and scope** from each side.
3. Identify narrower options and side effects.
4. Escalate to the proper **risk/authority owner** if beyond IC authority.
5. Record **decision, rationale, owner, expiry, and verification**.

**Good collaboration doesn't mean instant consensus; it means resolving disagreements through evidence and clear authority.**

## 15. Case Study A — HTTP 502 After NetworkPolicy Rollout

### 15.1. Context

**checkout-api** runs in Kubernetes behind a CDN/WAF, load balancer, and ingress controller. A **NetworkPolicy** update was just applied to restrict ingress→backend traffic. Customers hit HTTP 502 at the edge; application dashboards show zero request traces.

This is a **simulated scenario**. Namespaces, IPs, and figures illustrate coordination only and do not refer to any specific real incident.

### 15.2. Topology and Initial Signals

~~~mermaid
flowchart LR
    U["Synthetic checkout client"] --> E["WAF/LB"]
    E --> I["Ingress controller"]
    I -. "TCP/8443 dropped" .-> CNI["CNI policy hook"]
    CNI --> S["checkout-api Service/Pods"]
    S --> DB["Orders database"]
    N["Network"] -. "Flow verdict" .-> CNI
    P["Platform"] -. "Policy revision/endpoints" .-> I
    A["Application"] -. "Trace/transaction state" .-> S
~~~

### 15.3. Observation Timeline

| Simulated UTC | Observation / Action | Verifying Team |
| --- | --- | --- |
| **08:55** | Approved change applies NetworkPolicy revision 8 | Platform |
| **08:57** | Synthetic checkout error rate spikes | Application/SRE |
| **08:58** | Edge receives requests, returns 502 on upstream failure | Network/Edge owner |
| **08:59** | Ingress controller has valid route; backend EndpointSlices hold Pods | Platform |
| **09:00** | CNI logs DENY ingress Pod→backend/8443 at policy hook | Network/Platform |
| **09:01** | App sees zero test request IDs; logging pipelines show normal heartbeat | Application |
| **09:02** | IC approves narrow rollback of faulty rule with verification plan | IC/Change owner |
| **09:04** | Policy revision 7 reconciled per Platform | Platform |
| **09:05** | Ingress→backend connectivity PASS; out-of-scope paths remain DENY | Network |
| **09:07** | Synthetic checkout PASS and business state verified | Application |
| **09:10** | Enter observation window and check remaining AZs | IC |

### 15.4. Why the Dashboards Never Contradicted One Another

- **Edge healthy:** users reached edge listeners; upstream failed.
- **Ingress route present:** control plane held config, while CNI data plane dropped packets.
- **Pods Ready:** local node/Pod readiness passed yet couldn't verify ingress→Pod policy.
- **No app traces:** traffic was blocked prior to reaching app processes (corroborated across hops), rather than app crashes causing 502.
- **CNI DENY:** confirmed block at that hook, prompting verification of policy owner and alternate hops.

### 15.5. Scoped Remediation Decision

Instead of opening **allow all egress** from the ingress namespace, Platform DRI restores the prior approved rule strictly allowing **ingress source identities → selected backend Pods:8443**, leaving restrictions to admin/database zones intact.

Before applying:

1. Network cross-checks routing/firewalls outside CNI.
2. Platform verifies revision 7 doesn't re-introduce flaws removed in revision 8.
3. Application defines business verification cases.
4. IC signs off per change authority.
5. Rollback/monitoring triggers are documented.

Afterwards, Network negative tests prove **unauthorized management TCP/22 and DB access stay denied**; Application proves **real checkout succeeds with zero duplicate orders from retries**.

### 15.6. Findings and Post-Incident Actions

Technical root cause in the scenario: policy selectors/egress rules missed the updated backend target/port after an architectural change. The postmortem also records **why review/testing missed it**:

- No **end-to-end positive/negative canary** for NetworkPolicy deployments.
- Policy verification checked API object existence, not CNI flow verdicts.
- Readiness probes bypassed the ingress path.
- Network policy rollouts lacked clear abort criteria.

Follow-up action items: add **policy integration tests**, namespace-scoped canary rollouts, ingress/backend owner mapping, request-ID tracing, and practiced narrow rollback drills.

## 16. Case Study B — DNS and mTLS After Certificate Rotation

### 16.1. Context

A cluster uses **service mesh mTLS** and private DNS for discovery. After rotating certificates/trust bundles, some **billing-api → ledger-service** calls fail. Users see 503; Network reports TCP/8443 succeeds to some backends.

The objective is **separating DNS errors, TCP reachability, mTLS handshakes, and application authorization**.

### 16.2. Four Layers That Can Fail

~~~text
billing-api
  1. DNS service name lookup
  2. Route to ledger-service endpoint
  3. TCP connect to sidecar/gateway
  4. mTLS peer authentication / trust bundle
  5. HTTP/gRPC authorization and ledger business logic
~~~

Outcomes can vary by Pod, node, or zone. For example, DNS **`NOERROR`** does not prove a valid TLS chain; TCP established does not mean peer certs are trusted; and **`gRPC PERMISSION_DENIED`** does not automatically mean a firewall block.

### 16.3. Division of Verification Tasks

| Team | Question | Data to Share |
| --- | --- | --- |
| **Network** | Any packet drops or resets on TCP/8443 between source/dest? | CNI/cloud flow verdicts, routes, NAT/MTU per Pod UID |
| **Platform** | Are CA secrets/trust bundles synced across all sidecars? | Mesh policies, cert expiry, serial/issuer, SDS/control plane status |
| **Application** | Which calls reach ledger handlers and which fail? | Trace IDs, gRPC/HTTP status codes, business impact |
| **Security/PKI** | Was CA rotation valid, or is credential compromise/regression present? | PKI change record and validation policy |
| **IC** | Is rollback safe or is targeted cert repair needed? | Impact, blast radius, risk decision |

### 16.4. Illustrative Timeline

~~~text
10:00Z  Trust bundle revision 12 deployed to half of sidecars.
10:02Z  billing-api p95 and failed request ratio rise.
10:03Z  TCP established on many affected flows (network evidence).
10:04Z  Mesh log shows peer certificate validation failure for subset.
10:05Z  Application traces show ledger handler missing for those requests.
10:06Z  Platform identifies inconsistent trust revision among sidecars.
10:08Z  Authorized repair/rollback of trust distribution starts.
10:11Z  Mesh handshake success and business ledger checks pass.
~~~

**Completely simulated data.** Never **revert to an old CA** just to cut downtime if that CA was compromised. Security/PKI selects a safe trust path—distributing the valid new bundle, rotating workload certs in order, and checking cross-version mTLS.

### 16.5. What Distinguishes This From a Network Fault

When TCP succeeds yet **mTLS peer validation** fails, loosening firewalls accomplishes nothing. Fixes require:

- Correct CA chains/trust bundles.
- Synchronized sidecar/gateway config delivery.
- Matching SANs/workload identities and valid cert lifetimes.
- Verified clocks and PKI issuance.
- Separating client↔edge TLS from mesh service↔service mTLS.

Never disable **`mTLS STRICT`** or switch to trust-all in production "to test quickly." Validate fixes in lab/staging and follow approved rollback procedures.

### 16.6. Verifying Recovery

Platform verifies **all affected sidecars** carry the valid trust revision—not just control-plane objects. Network verifies connectivity across **every impacted AZ/zone**. Application verifies **ledger writes succeed cleanly with no double-writes**, checking backlogs/retries. Security confirms **mTLS peer verification stays enabled** with zero lingering bypasses.

## 17. Case Study C — Traffic Surge: DDoS or Retry Storm?

### 17.1. Symptoms

Edge traffic to **`POST /checkout`** surges sharply, alongside HTTP 503/504 errors and rising ingress CPU. Several public IPs send heavy request rates. The IC opens an incident—DDoS is considered, not confirmed.

**Rising traffic does not automatically mean an attack.** A sales campaign, client bug, retry storm, or downstream timeout can multiply request volume rapidly.

### 17.2. How Network and Application View the Same Event

~~~mermaid
flowchart LR
    USERS["Legitimate users and retrying clients"] --> EDGE["CDN/WAF rate controls"]
    EDGE --> LB["LB/Ingress"]
    LB --> APP["Checkout"]
    APP --> DB["Payment/DB dependency"]
    DB -. "Slow responses" .-> APP
    APP -. "Timeouts trigger retries at clients" .-> USERS
    NET["Network"] -. "PPS/BPS, sources, edge actions" .-> EDGE
    PLAT["Platform"] -. "Queue/concurrency/CPU" .-> LB
    ATEAM["Application"] -. "Retry behavior, DB cost" .-> APP
~~~

### 17.3. What to Prove Before Blocking

| Question | Evidence |
| --- | --- |
| Did **requests/s, new TCP connections, or bytes/s** rise? | Edge LB/flow metrics over matching intervals |
| Does traffic align with business campaigns? | Release/marketing calendar, sales telemetry |
| What share carries valid user/session state? | App auth logs / reliable edge bot signals |
| Are source IPs shared CDNs/proxies/NATs? | Trusted proxy chains and request attribution |
| Is a mobile/web SDK stuck in a retry loop? | Request IDs/idempotency keys, client versions |
| Which dependency saturated first? | App traces, DB pools, queues, upstream latency |
| Are WAF/rate limits blocking real users? | 429/challenge pass rates, business errors |
| Is ISP/upstream bandwidth saturated? | Interface PPS/BPS, provider telemetry |

### 17.4. Separating Mitigation Streams

- **Network/Security:** protect edge capacity with evidence-based rate limits/challenges/scrubbing; avoid overly broad blocks.
- **Platform:** monitor ingress queues, HPA, Pod/node capacity, load shedding, and scaling headroom.
- **Application:** cap retry budgets/enforce idempotency, cut expensive queries, enable safe caching or degraded modes.
- **IC:** sequence changes so teams tell whether **rate limiting or the retry fix** helped; communicate clearly with users.

Never deploy all levers simultaneously. For example, a **global HTTP 429 rule** can trigger tighter client retry loops if SDKs ignore `Retry-After` or backoff; Application must validate client behavior.

### 17.5. Recovery Criteria

Check:

- Edge traffic/mitigation efficacy and false-challenge rates on valid users.
- Ingress/backend queues, p95/p99 latency, and per-route error rates.
- DB pool health and collapse of retry amplification.
- Business checkout success and **zero duplicate charges**.
- Temporary WAF/rate-limit exceptions tagged with owners and expirations.

**Dropping traffic by 70% is not success** if the dropped traffic was mostly legitimate customers or attackers simply shifted routes.

## 18. Case Study D — Suspected Outbound Data Exfiltration From a Workload

### 18.1. Symptoms and Hypotheses

A security alert reports workload **`reports-api`** opening outbound connections to a new public IP with elevated `bytes_out` and anomalous DNS queries. Possibilities include a **legitimate report export**, library update, misconfiguration, or compromise. There is no proof yet of sensitive data exposure.

### 18.2. Special Coordination Requirements

The **Security/IR lead** directs risk assessment and evidence preservation while:

- Network captures **egress firewall/proxy/DNS/flow logs** and confirms actual paths and rules.
- Platform captures **Pod UID, image digest, service account, process/runtime events, and node audits**—holding off deleting the Pod until volatile evidence is assessed.
- Application checks **data export audits, API callers, scheduled jobs, and object access logs** to establish data classification and export authorization.
- IC coordinates timely containment to bound ongoing exposure.

### 18.3. Bounded Evidence Table

| Observation | What Is Proven | What Remains Unproven |
| --- | --- | --- |
| 600 MB egress flow to public IP in 1 hour | Network byte count at sensor/aggregation | Payload contains sensitive data |
| Long, high-entropy DNS QNAMEs | Queries differ from baseline at sensor | Confirmed DNS tunneling or theft |
| App audit shows an approved export job | Corresponding business job exists | Every byte came strictly from that job |
| Pod restarted with a new image digest | Runtime image changed | Image was backdoored |
| Service account holds broad storage permissions | Privilege exposure exists | Privilege was actively abused |
| New egress firewall allow rule | Policy changed | Change was unauthorized without checking approvals |

### 18.4. Safe Initial Actions

IC/Security evaluate **blocking the specific destination/workload** or restricting export APIs per runbook while preserving logs/metadata. Avoid knee-jerk moves:

- **Scaling the whole namespace to 0** over one suspect Pod if unnecessary.
- **Deleting the suspect Pod immediately** without assessing evidence preservation.
- **Blocking all storage/proxy egress** and breaking backups, identity, or telemetry.
- **Declaring all transferred bytes stolen data** without application audit proof.

Sometimes immediate containment takes priority to halt active harm; what matters is **assigning accountability, bounding scope, and recording impact/evidence loss**.

### 18.5. Joint Source and Payload Investigation

~~~text
Flow timestamp and original/transformed NAT tuple
  → Pod UID and workload identity at event time
  → Process/runtime/cloud credentials context
  → DNS/proxy destination records
  → Application data read/export events
  → Object/cloud resource audit and destination permissions
  → Evidence-supported data exposure conclusion or unknown
~~~

**Never map a public NAT IP to a single application by default.** Multiple Pods share egress gateways. Where source attribution lacks certainty, record **attribution confidence** and explicit gaps.

### 18.6. Recovering Post-Containment

Before bringing the workload back:

1. Verify a **known-good image/configuration**.
2. Revoke/rotate implicated credentials per IR assessment.
3. Enforce least-privilege network egress and resource IAM scopes.
4. Confirm logging, EDR, and flow telemetry operate cleanly.
5. Verify dependencies and data integrity.
6. Set an observation window checking for repeat suspicious flows.
7. Document unresolved hypotheses and ongoing investigation owners.

**Restarting a workload does not close a security case**, especially while data exposure, credential reuse, and lateral access remain under analysis.

## 19. Case Study E — Multi-Region Failover Without Application Recovery

### 19.1. Scenario

A critical app runs in **region A (primary)** and **region B (standby)**. After an outage in A, the IC triggers failover to B. Network reports DNS/LB failover succeeded; Platform reports Pods Ready in B; Application finds **recent orders committed in A are missing in B**.

This illustrates why **network routing recovery differs from data and application recovery**.

### 19.2. Mandatory Pre-Failover Checks

| Team | Key Questions |
| --- | --- |
| **Network** | Is global LB/DNS steering to B effective across TTLs, caches, IPv6, VPNs, and peering? |
| **Platform** | Does B have sufficient ingress/CNI/mesh/certs/secrets/capacity and service-accurate health checks? |
| **Application** | What is DB replication lag? Are jobs/queues, sessions, idempotency, and dependencies ready in B? |
| **Security/Identity** | Does B enforce identical least-privilege access, mTLS, WAF, auditing, and DLP? |
| **IC / Business Owner** | What are RTO/RPO, acceptable data loss, and read-only vs. full failover priorities? |

**RTO (Recovery Time Objective)** and **RPO (Recovery Point Objective)** are business targets, not automatic technical guarantees. Under asynchronous replication, switching traffic to B can cause **missing records or duplicate writes**; evaluate read-only modes, reconciliation, or gated write cutover.

### 19.3. Failover Is More Than Updating DNS

~~~mermaid
flowchart TD
    USERS["Clients / DNS caches"] --> G["Global DNS / LB"]
    G --> RA["Region A: impaired"]
    G --> RB["Region B: standby"]
    RB --> API["Application replicas"]
    API --> DATA["Region B data / queues"]
    RA -. "Replication state and lag" .-> DATA
    NET["Network DRI"] -. "Traffic steering / route" .-> G
    PLAT["Platform DRI"] -. "Gateway, pods, mTLS, capacity" .-> RB
    APP["Application DRI"] -. "RPO, transaction semantics" .-> DATA
~~~

Network must measure **real traffic arriving in B**, not just console failover status. Platform must verify **listeners, certificates, regional endpoints, and CNI/mesh policies**. Application must check **business operations, state consistency, and pending transactions**.

### 19.4. Readiness and Controlled Traffic Ramp

A failover rollout can follow these steps:

1. Confirm **B is ready across network, runtime, and data layers**.
2. IC verifies risk tradeoffs and business approval.
3. Send a controlled slice of **synthetic or canary tenant traffic** with rollback ready.
4. Watch 4xx/5xx, p95/p99, and read/write data consistency.
5. Ramp traffic per policy within capacity limits.
6. Prevent **split-brain writes** unless active-active is explicitly supported.
7. Reconcile pending jobs, duplicate callbacks, and database consistency.
8. Maintain regional log and trace correlation.

**Not every system can run active-active safely**, and failback to A requires its own plan. Flipping routes while replication lags can make uptime look green while corrupting business data.

### 19.5. Post-Failover Verification and Failback

Once B operates stably:

- Compare **actual RPO against target**, logging potentially lost transactions.
- Verify no **unapproved client traffic still hits A** directly.
- Restore replication per architecture without blindly overwriting newer writes.
- Confirm network security controls in B match A.
- Plan a **separate failback change** when A recovers, complete with tests and sign-off.

## 20. External Dependencies: CDNs, Cloud Providers, ISPs, and SaaS Vendors

### 20.1. An Incident Isn't Always Internal

A DNS provider outage, CDN edge regression, ISP route leak, cloud control-plane issue, or slow SaaS dependency can break an app with zero internal deployments. Still, "vendor is down" must never be asserted without evidence.

Steps:

1. Check provider status/advisories, **logging publication time and affected regions**.
2. Compare **paths/regions/providers** using bounded synthetic probes.
3. Check **internal app resilience**: retries, timeouts, circuit breakers, graceful degradation.
4. Open a vendor ticket with **flow examples, UTC timestamps, request IDs, regions, trace IDs, and impact**—never attach secrets.
5. Protect users meanwhile via approved failovers or graceful degradation.

### 20.2. Vendor Support Request Template

~~~text
Subject: Elevated upstream connection failures — incident INC-LAB-008

Service/region: provider-api in region-B
Observed window (UTC): 2026-11-28T10:00Z..10:15Z
Symptoms: 504 at our proxy, connection timeout toward provider endpoint
Observed sources: our approved egress gateways (references available securely)
Destination: service hostname and port, verified by resolver logs
Selected examples: sanitized request IDs and timestamps
Our findings: DNS and TCP path evidence, origin status if known
Impact: specific business operations affected
Questions: provider-side errors/maintenance? target/route changes?
Contact: on-call incident technical owner
Sensitive artifacts: shared only via approved secure channel
~~~

**Never attach raw tokens, customer payloads, TLS key logs, or secret-bearing PCAPs** to vendor tickets merely because support asks for logs. Share sanitized samples, needed network fields, and authorized references.

### 20.3. Ownership While Waiting on a Vendor

- **Network** compares routes, latency, and packet loss across egress points.
- **Platform** watches proxies/NAT, Pod/node resources, and controller health.
- **Application** evaluates fallback behavior and user impact.
- **IC/comms** avoids promising recovery ETAs unsupported by vendor evidence.
- **Security** monitors unexpected changes in DNS, TLS identity, or peering during recovery.

Vendor status updates are **supporting context**, not a substitute for your own measurements. If the vendor marks "resolved" while synthetic app transactions still fail, keep the incident open.

### 20.4. Distinguishing Network Paths From Provider App Faults

| Symptom | What to Verify |
| --- | --- |
| Resolver returns NXDOMAIN for vendor host | Domain/zone and vendor DNS configuration, not just routes |
| TCP connect timeout to vendor IP | Firewall/ISP/transit/vendor listener and alternate region |
| TLS hostname mismatch after endpoint shift | SAN/hostname, DNS/edge redirects, approved cert chain |
| HTTP 429 from vendor | Quota/rate budget, retry behavior, contract limits |
| HTTP 503 from vendor | Vendor availability, fallback/read-only mode |
| HTTP 200 with changed API schema | Application contract compatibility |

**TCP connectivity alone does not prove a SaaS API is healthy.** Conversely, a valid HTTP 429 may reflect business rate quotas rather than a network outage.

## 21. Shared First-15-Minutes Protocol for All Three Teams

### 21.1. Goal: Align Evidence Early, Not Force Premature Conclusions

This section is an **illustrative tabletop framework**, not a fixed organizational timer. Real cadences follow SEV/runbook policy. Once an incident is declared:

| Brief Phase | IC | Network | Platform | Application |
| --- | --- | --- | --- | --- |
| **Activation** | Open incident, severity, channel, owners | Check edge/primary paths | Check cluster/proxy/runtime | Check business functions/error scope |
| **Initial triage** | Pick top hypotheses | DNS/TCP/TLS/flow verdicts | Ingress/Service endpoints/CNI | Traces, error classes, dependencies |
| **Branching** | Assign tests and checkpoint | Deliver source/hop evidence | Deliver revision/runtime owner | Deliver business impact/synthetic ID |
| **Mitigation decision** | Approve per authority, log risk | Propose narrow route/rule fix | Propose rollback/scale/failover | Propose feature flag/retry guard |
| **Post-change** | Synthesize PASS/FAIL | Verify path + deny invariants | Verify deployed state | Verify end-to-end transaction |

Not every incident demands all three teams from minute zero. Yet for **network-like symptoms hitting distributed applications**, paging relevant owners early beats bouncing tickets across queues without a shared timeline.

### 21.2. Cross-Team Check Request Template

~~~text
Requesting team:
Incident ID and severity:
What is confirmed (timestamp UTC, source):
What is only suspected:
Exact source identity and destination:
Protocol, port, region, namespace, request ID:
Requested check:
Why this team is the owner:
Expected evidence/result:
Impact if check fails:
Next checkpoint / owner:
Permission and safety constraints:
~~~

Sending just **"Network please check"** wastes responder time hunting environments, targets, routes, tenants, and time ranges. Precise requests cut investigation latency and prevent out-of-scope touches.

### 21.3. Coordinating Parallel Investigation Branches

Diagram:

~~~mermaid
flowchart TB
    IC["Incident Commander / shared timeline"]
    IC --> N["Network: DNS/TCP/firewall evidence"]
    IC --> P["Platform: ingress/CNI/runtime evidence"]
    IC --> A["Application: traces/business impact"]
    N --> MERGE["Evidence checkpoint"]
    P --> MERGE
    A --> MERGE
    MERGE --> DEC{"Does one hypothesis have enough evidence?"}
    DEC -->|Yes| CHANGE["Owner-approved scoped mitigation"]
    DEC -->|No| NEXT["Define next discriminating test"]
    NEXT --> IC
    CHANGE --> VALID["Cross-team verification and observe"]
~~~

Each branch must produce **independent evidence before the checkpoint**, rather than repeating the same ping three times. The IC should ask **"what result would falsify our leading hypothesis?"**, not just "are you done checking?"

### 21.4. A High-Value Discriminating Test

When isolating network vs. application faults:

- Client sends **one safe synthetic request** carrying a unique request ID to an authorized lab endpoint.
- Network checks TCP/TLS/flow path at ingress/edge.
- Platform checks ingress forwarding and CNI/mesh verdicts to the Pod UID.
- Application searches for the request ID in handlers and downstream dependencies.

If traffic reaches edge with zero ingress events, focus on **edge→ingress routing/logging**. If ingress forwards and CNI drops, focus on policy/data plane. If the app logs the request and DB queries time out, focus on **app/data dependencies**. Still factor in **log pipeline health and sampling**.

### 21.5. When to Move From Triage to Mitigation?

Mitigation doesn't require 100% root-cause certainty, provided:

1. **Active impact** and direction are clear.
2. The option carries **evidence-backed expected benefit**.
3. Blast radius stays controllable.
4. Security and business invariants are defined.
5. Owner, approval, rollback, and verification are ready.

If no safe mitigation exists yet, shorten the checkpoint cycle to investigate further—avoid **firing unmeasured concurrent changes**.

## 22. Tabletop Exercise: Multi-Layer Incident Coordination Drill

### 22.1. Exercise Objectives

The drill requires no real outage. Participants receive **a simulated event sequence**, take Network/Platform/Application/IC roles, and make **evidence-backed decisions**. Never run heavy load tests, network scans, firewall disables, or production edits during the tabletop.

Expected deliverables:

- One **incident record** with impact, severity, and owners.
- One **UTC timeline** and fact/hypothesis/unknown table.
- One matrix of **cross-team questions** separating layers.
- One **mitigation proposal** specifying scope, approval, verification, and rollback.
- One consistent **communications draft**.
- One **post-incident action list** with DRIs and acceptance tests.

### 22.2. Baseline Topology

Test environment:

~~~text
External users
  -> demo DNS resolver and edge
  -> WAF / HTTPS load balancer
  -> Kubernetes ingress
  -> checkout-api service
  -> orders-db (private)
  -> payment-provider API (egress proxy)

Owners:
  Network: edge, WAF, firewall, routes, DNS as scoped
  Platform: cluster, CNI, ingress, gateway, node, mesh
  Application: checkout handler, DB/queue, payment logic
  Security: IR, WAF policy risk, evidence and identity
  IC: severity, coordination, updates, decision log
~~~

Services and labels are **simulated targets**; no real hosts or APIs are needed.

### 22.3. Simulated Inject Sequence

The instructor releases injects sequentially rather than all at once:

| Inject | Event | Expected Participant Response |
| --- | --- | --- |
| **A** | 10:00 UTC: synthetic checkout 502s spike | State impact with denominator and open incident |
| **B** | 10:02 UTC: edge listener healthy, WAF shows no matching denies | Do not declare network completely OK |
| **C** | 10:04 UTC: 6/6 checkout Pods Ready | Do not equate Ready with business healthy |
| **D** | 10:05 UTC: rollout of new ingress CNI policy noted | Add to timeline; don't jump to root cause yet |
| **E** | 10:06 UTC: CNI verdict DROPPED ingress→checkout TCP/8443 | Sync with policy/route owner; propose discriminating test |
| **F** | 10:07 UTC: app logs lack request ID R1; log pipeline healthy | Raise confidence fault happens pre-handler |
| **G** | 10:08 UTC: Security notes old rule protected admin port | Reject full rollback if it exposes admin surface |
| **H** | 10:09 UTC: change owner backs narrow allow for TCP/8443 | Log decision, owner, rollback, and negative tests |
| **I** | 10:12 UTC: synthetic checkout PASS yet payment callback queue grows | Do not close incident; verify data/queue consistency |
| **J** | 10:15 UTC: data confirms idempotency keys prevented duplicates | Start observation window and update stakeholders |

These events are **fictional**, do not represent live telemetry, and do not set official response SLOs.

### 22.4. Exercise Ground Rules

1. **Only the IC** changes severity or opens/closes the incident record per agreed method.
2. Each team designates at least one **evidence owner**.
3. Every change decision specifies **scope, approval, negative test, and rollback**.
4. Ban overbroad claims: **"network OK," "K8s OK," "definitely an attack."**
5. Everyone labels **observed fact vs. hypothesis vs. next test**.
6. Communications lead publishes only verified information.
7. Teams may object to rollback risks, provided they cite **which invariant breaks and a narrower alternative**.

### 22.5. Criteria-Based Scoring Rubric

| Criterion | Passing Indicators |
| --- | --- |
| **Impact clarity** | Failing path, affected users/functions, and denominator stated |
| **Role clarity** | Every stream has a DRI and config owner |
| **Evidence quality** | Events include UTC timestamp, sensor/hop, policy revision |
| **Cross-layer reasoning** | Separates TCP/TLS, ingress/CNI, and app/business layers |
| **Risk management** | No extraneous egress or admin ports exposed |
| **Change discipline** | Approved, scoped, rollback-ready, single verifiable change |
| **Business verification** | Never closes on Pod Ready/HTTP 200 alone; verifies data state |
| **Communication** | Accurate messaging, no unverified causal claims |
| **Closure quality** | Observation window, exception owners, and follow-up actions |

Evaluate **reasoning quality and verifiability**, not merely who guessed the root cause first.

### 22.6. Sample Strong Exercise Output

~~~text
STATUS: Mitigated, monitoring
Observed root cause (lab): NetworkPolicy revision 8 dropped
  ingress Pod to checkout backend/8443.
Evidence:
  CNI flow verdict + Platform policy revision + app request absence
Mitigation:
  Scoped allow restored for ingress->checkout/8443 under approval
Negative checks:
  Unauthorized admin/DB reachability remains denied
Positive checks:
  Synthetic checkout and payment flow pass
Residual risk:
  Existing retries and queue backlog under observation
Action items:
  Add canary policy test; improve service owner mapping;
  include business transaction verification in network changes.
Unknown:
  Whether all impacted tenants recovered within the initial window.
~~~

**A complete report preserves remaining unknowns**, avoiding claims like "all users recovered" when only one synthetic path was tested.

## 23. Pre-Incident Readiness: Preventing Coordination Bottlenecks

### 23.1. Service Catalog and Dependency Ownership

Before incidents hit, maintain at least:

| Attribute | Purpose |
| --- | --- |
| **Service ID / business capability** | Know what business workflow the app supports |
| **Service owner / on-call group** | Page the right team immediately |
| **Regions / tenants / sensitivity** | Estimate blast radius rapidly |
| **Ingress FQDN / listener / protocol** | Identify entry paths |
| **Internal service dependencies** | Trace API, DB, queue, and identity paths |
| **Approved egress destinations** | Avoid opening the Internet when dependencies break |
| **Network zones / VPC / cluster / namespace** | Locate exact policy/routing context |
| **PKI / truststores / secret owners** | Handle TLS/mTLS and certificate rotation |
| **Observability sources** | Locate logs, metrics, traces, flow verdicts |
| **SLOs and business probes** | Know what defines recovery |
| **DR / failover mode** | Know RTO/RPO and how to prevent split-brain |
| **Security / data classification** | Know whom to consult for containment/investigation |

**A giant, perpetually perfect diagram is unnecessary**, but responders need enough data to page exact owners and run discriminating checks in the first minutes. Keep catalogs updated via CI/CD, IaC, and change workflows.

### 23.2. Path-Oriented Runbooks

Useful runbooks start from concrete symptoms:

- Client cannot resolve DNS → **resolver / split-DNS runbook**.
- SYN timeout / packet loss → **routing / firewall / LB / VPN runbook**.
- TLS/mTLS failure → **certificate / truststore / mesh runbook**.
- HTTP 502/504 from ingress → **upstream / EndpointSlice / CNI runbook**.
- App gets requests but DB pool exhausts → **application / data dependency runbook**.
- Traffic burst / IDS alert → **DDoS / abuse incident runbook**.
- Suspicious outbound flows → **egress / data-exposure IR runbook**.
- Regional outage → **RTO / RPO / failover runbook**.

Every runbook needs an **evidence checklist, access prerequisites, safe read-only commands, owner, approval path, potential negative impact, rollback, and validation**. A runbook saying only "restart Pod" is insufficient.

### 23.3. Emergency Access Readiness

Do not discover mid-incident that Network lacks flow log access, Platform cannot check controllers, Application cannot reach traces, or Security cannot capture forensic snapshots.

Prepare:

- **Read-only dashboard/log access** following least privilege.
- Break-glass accounts with MFA, auditing, owners, and expiration.
- Approved fallback change authority when primary SSO fails.
- Legally vetted cross-team evidence exchange rules.
- Periodic testing of access and recovery flows.

**Break-glass is not permanent unchecked super-admin.** Log purpose, operator, timestamp, and closure whenever used.

### 23.4. Designing Observability to Bridge Teams

In steady state, instrument:

~~~text
External edge:
  request_id, hostname/path category, status, WAF action, target, latency
Network:
  source/destination tuple, NAT mapping, policy verdict, sensor ID
Platform:
  cluster/namespace/Pod UID, ingress/mesh revision, controller errors
Application:
  trace ID, operation, result, dependency spans, business event ID
Identity/Security:
  auth decision, policy version, service/user identity, risk events
SRE:
  synthetic probes, SLO measurements, collector health
~~~

Preserve **identity/correlation consistency** across time windows without dumping excessive passwords, tokens, or PII into telemetry. Remember HTTP/2 multiplexes **multiple requests over one TCP connection**, NAT hides origins, and Kubernetes reuses Pod IPs—never rely solely on source IP and port for correlation.

### 23.5. Safe Synthetic Probes That Do Not Corrupt Business State

**`GET /healthz`** may only show a process is alive. To test business workflows, use **synthetic test tenants/objects**, reversible operations, idempotency keys, and guardrails—never real financial transfers or customer data.

During system degradation, keep synthetic rates **low and bounded** so probes do not worsen overload. When workflows trigger side effects, run only under owner-approved test plans.

### 23.6. Game Days and Cross-Team Drills

Practice scenarios regularly:

1. DNS resolver failover and cache TTL behavior.
2. Certificate/mTLS rotation between ingress and backends.
3. CNI/NetworkPolicy rollouts with canaries and negative tests.
4. Firewall edits breaking routes or egress.
5. DDoS / traffic surges and coordinated mitigation.
6. Kubernetes node/AZ loss and route failover.
7. Backup/restore and post-outage data reconciliation.
8. Log pipeline dropping a source while live traffic flows.

You do not need to break production to train: **tabletops, staging labs, controlled fault injection, and read-only replays** verify most procedures safely.

### 23.7. Using SLOs and Error Budgets Wisely

When availability SLOs guide priority, the IC tracks **error-budget burn**, remembering that metrics reflect **their exact SLI definitions and denominators**:

- Synthetic errors do not automatically match all customer cohorts.
- Edge 2xx responses can hide corrupt business transactions.
- Backend 5xx rates miss client timeouts that never reached the app.
- Multi-tenant or multi-region services require segmented SLIs.

Balance **business impact and security risk** alongside SLOs so teams fix the real service instead of gaming dashboards.

## 24. Blameless Post-Incident Review and Follow-Through

### 24.1. Separating Triggers, Contributing Factors, and Root Causes

After stability returns, examine **why the incident occurred and why systems failed to prevent impact**, rather than hunting whoever typed the last config edit.

Example:

- **Trigger:** NetworkPolicy revision 8 deployed.
- **Immediate technical cause:** rule omitted the ingress→backend TCP/8443 allowance.
- **Contributing factor:** policy review lacked a service dependency map.
- **Detection gap:** synthetic probes skipped user paths; controller status was treated as sufficient.
- **Containment gap:** rollback lacked negative tests, risking privilege expansion.
- **Organizational gap:** Network, Platform, and Application lacked shared ownership for end-to-end changes.

Never end at "operator error" if the delivery pipeline let a risky change ship without **tests, clear ownership, or verification gates**.

### 24.2. Postmortem Structure Template

~~~text
Incident summary:
  Impact, severity, time range, affected users/transactions

Timeline (UTC):
  First symptom, detection, escalation, key decisions,
  mitigation, validation, closure

Technical explanation:
  Data path, control plane vs data plane,
  initiating change, failure mechanism

Business impact:
  Failed operations, retries, data integrity and recovery

Security analysis:
  Whether any policy was weakened / data exposure evidence

What went well:
  Fast detection, clear owner, useful evidence and safe rollback

What made response harder:
  Missing telemetry, unclear owner, undocumented dependency

Contributing conditions:
  Review/test gaps, rollout strategy, alert design

Counterfactual:
  What earlier detection/control could have reduced impact?

Follow-up items:
  DRI, priority, verification test, due date/review, status

Uncertainties:
  Gaps where data or timestamps could not prove a claim
~~~

**Do not whitewash the timeline** by keeping only events supporting the final conclusion. Reasonable decisions made under partial pressure can still yield bad outcomes; reflect **real-time context**, not hindsight bias.

### 24.3. Action Items Must Be Measurable

| Weak Action Item | Verifiable Action Item |
| --- | --- |
| "Improve monitoring." | "Add end-to-end checkout SLO alert segmented by region/tenant, with owner and synthetic verification test." |
| "Review firewalls more carefully." | "Require positive/negative connectivity tests on every egress NetworkPolicy PR before merge." |
| "Align teams better." | "Update service catalog with network/path owners, roll out incident channel template, and run quarterly tabletop." |
| "Fix TLS." | "Add mTLS trust-bundle canary rollout and handshake checks across old/new revisions." |
| "Prevent future outages." | "Define rollback triggers/owners for LB/WAF policy changes and test pass/fail execution in game day." |
| "Improve logging." | "Monitor collector event-loss/ingest lag and alert when any critical source drops out." |

Every action item needs **one DRI, priority, PASS criteria, dependencies, and review schedule**. Never close actions solely on ticket creation or PR merge—**verify live behavior**.

### 24.4. Post-Incident Security Control Audit

An availability fix may temporarily relax egress, WAF, or firewalls. After stabilization, Security/Network must verify:

- Any **temporary allow rules** remaining without expiration?
- Any **new ingress paths** exposing private origins or backends?
- Was mTLS/TLS verification disabled at any hop?
- Any **temporary service accounts/credentials** still unrevoked?
- Are logs, IDS/IPS, and WAF back to full enforcement?
- Is there policy drift between IaC and live cloud/cluster state?
- Did every region/node revert to the secure baseline?

**Restoring business uptime must never leave long-lived security bypasses behind.**

### 24.5. Tracking Postmortem Effectiveness

Measure whether preventive work took effect:

- Do subsequent rollouts run **canary + negative tests**?
- Are similar faults caught **before broad customer impact**?
- Did handoffs speed up owner/destination identification?
- Are **duplicate checks** and **concurrent uncoordinated edits** dropping?
- Were telemetry blind spots closed?
- Did failover data-integrity/retry risk decline?

**Do not demand a postmortem prove zero future incidents.** Aim to lower probability, blast radius, detection/recovery latency, and document residual risk transparently.

## 25. Metrics for Coordination Quality

### 25.1. Looking Beyond MTTR

**MTTR** means different things—mean time to repair/recover/resolve—across organizations. Without tight **start/end points** and incident categories, comparisons mislead.

Track nuanced metrics:

| Metric | What It Measures | Caveats to Record |
| --- | --- | --- |
| **Time to detect / acknowledge** | Symptom/alert to ownership pickup | Detection channels vary |
| **Time to correct owner** | How quickly true technical leads engage | Don't reward shifting blame prematurely |
| **Time to first discriminating evidence** | When evidence eliminates a hypothesis | Depends on telemetry coverage |
| **Time to mitigate** | When impact drops below target threshold | Distinct from full recovery |
| **Time to recover service** | When end-to-end business SLI passes criteria | Requires observation window |
| **Time to establish business consistency** | When data/queues/transactions reconcile | Often lags network recovery |
| **Unauthorized policy exceptions** | Lingering temporary rules/wide grants post-incident | Requires full environment audit |
| **Concurrent change count** | Overlapping edits during triage | Avoid automatic fault attribution |
| **Evidence completeness** | Share of cases with UTC/owner/hop/IDs | Missing logs may reflect sensor gaps |
| **Handoff quality** | Do recipients get full impact, unknowns, and next steps? | Requires qualitative review |
| **Alert precision / coverage** | Did data route the right team cleanly? | Unknowns and false negatives |
| **Action item closure verified** | Were preventive controls tested end-to-end? | PR merge alone is insufficient |

### 25.2. Separating Technical and Communication Milestones

Example:

~~~text
10:00  User impact begins
10:02  Alert fired
10:03  Incident acknowledged
10:05  IC starts cross-team coordination
10:08  Correct data-plane deny evidence found
10:12  Narrow mitigation applied
10:15  Synthetic checkout recovered
10:27  Transaction backlog reconciled
10:40  Observation criteria satisfied
~~~

Simulated timeline. Reporting **10:12→10:15** alone as MTTR erases detection lag and transaction reconciliation lasting until 10:27. Report **distinct milestones**: impact start, detect, mitigate, business recovery, and verified closure.

### 25.3. Error Rates and Scoping Affected Areas

A simple formula:

\[
\text{error rate} =
\frac{\text{verified failed requests in window}}
{\text{total requests in identical window and measurement source}}
\]

Conditions: measurement source must be clear and **numerator/denominator must share exact scope**—never divide **5xx from ingress A** by **total CDN requests across three regions**. Account explicitly for **sampling, retries, cache hits, and synthetic vs. user traffic**.

In security incidents, **zero observed exfiltration logs** never yields "0% breach probability": if sensors lacked coverage or encrypted traffic bypassed inspection, it stays **unknown**, not proof of safety.

### 25.4. KPIs Must Never Become Weapons Against Teams

If teams are judged purely on **time-to-close tickets**, incentives shift toward premature closure, ticket hot-potatoes, and hiding unknowns. Good metrics reward:

- Engaging the right owners early.
- Recording bounded, accurate evidence.
- Mitigating rapidly without weakening security controls.
- Validating full business recovery, including data integrity.
- Writing candid postmortems on system gaps.

**Measure to improve systems and workflows, never to punish individuals with a single metric.**

## 26. Coordination Checklists: Before, During, and After Incidents

### 26.1. Pre-Incident: Readiness

| Check | Question | Expected Evidence |
| --- | --- | --- |
| **Service ownership** | Business owners, on-call, and network/platform/app owners listed? | Service catalog and escalation roster |
| **Dependency map** | FQDNs, routes, ingress, internal APIs, DB/queues/egress mapped? | Architecture docs and change history |
| **Trust boundaries** | TLS/mTLS/WAF/VPN/ZTNA/PKI mapped per hop? | Data path and cert/identity inventory |
| **Control plane** | Who owns routes, firewalls, K8s NetworkPolicies, Ingress? | IaC repo owners/change records |
| **Runbooks** | Procedures ready for DNS, TCP, TLS, 502, DDoS, egress, failover? | Reviewed runbook links |
| **Observability** | Logs/flows/traces/request IDs and UTC clocks active? | Synthetic checks and collector health |
| **Permissions** | Does on-call hold read-only evidence access? | RBAC / audit test logs |
| **Emergency changes** | Approvals, break-glass, and rollback rules set? | Change policy and drills |
| **Data integrity** | Business checks, idempotency, and reconciliation ready? | Test tenant, synthetic transactions |
| **Recovery targets** | RTO/RPO and regional plans documented? | Approved DR plans |
| **Privacy / evidence** | PCAP/log/token access and retention controlled? | Handling rules |
| **Tabletops** | Practiced cross-team comms and shift handovers? | Exercise reviews / action items |

### 26.2. During Incident: Coordination and Proof

| Item | Pass Condition |
| --- | --- |
| **Incident declared** | ID, impact-driven severity, and IC assigned |
| **Named technical leads** | Network/Platform/Application DRIs assigned as relevant |
| **Scope** | Services, users/regions/tenants, time window, SLI source specified |
| **Shared timeline** | Facts/hypotheses/actions/decisions logged with timestamps and evidence |
| **Correct hop** | Path diagram clear; distinct TLS/ingress legs not mixed up |
| **Source attribution** | NAT/Pod UID/VPN/identity resolved for event timestamps |
| **Network evidence** | DNS/flow/route/TCP/TLS/WAF evidence layered cleanly |
| **Platform evidence** | Resources, controllers, runtime, CNI/mesh effective state checked |
| **Application evidence** | Requests, traces, dependencies, business transaction state checked |
| **Security assessment** | IR engaged and evidence protected whenever threat suspected |
| **Change control** | Every edit has scope, approver, owner, verification, rollback |
| **Narrow mitigation** | No allow-all openings, disabled TLS auth, or arbitrary data wipes |
| **Cross-team checks** | Business positive tests and security negative tests run where fit |
| **Communication** | Updates state facts/unknowns accurately with accountable owners |
| **Telemetry gaps** | Dropped logs, sampling, and clock skew explicitly noted |

### 26.3. Post-Mitigation: Do Not Close Too Early

| Item | Acceptance Condition |
| --- | --- |
| **Technical recovery** | Network routes/TLS/ingress/Pod health verified |
| **Business recovery** | Real/synthetic workflows and data integrity pass |
| **Security invariants** | WAF/firewalls/mTLS/egress/private origins match policy |
| **Regional coverage** | Every impacted zone/region/tenant measured |
| **Queue / retry reconciliation** | Pending jobs/duplicates resolved safely |
| **Observation window** | SLOs and errors stable per IC/business owner criteria |
| **Exception lifecycle** | Temporary rules/tokens have expirations and owners |
| **Stakeholder update** | No conflicting messages or unsupported promises remain |
| **Evidence retention** | Logs/PCAPs/artifacts stored under retention policy |
| **Postmortem** | Timeline, causes/contributing factors, and unknowns documented |
| **Action plan** | DRIs, priorities, and verification tests assigned |

### 26.4. End-of-Shift Handover Template

~~~text
INCIDENT:
  id:
  severity and current state:
  start UTC / current checkpoint:
  affected service/business impact:

OWNERS:
  IC:
  network DRI:
  platform DRI:
  application DRI:
  security/IR DRI (if applicable):

FACTS:
  evidence item, source, time, observation point, result

HYPOTHESES:
  ranked, confidence, next falsifying test

CHANGES:
  revision, owner, approval, impact, rollback trigger

RECOVERY:
  end-to-end tests, data consistency, security negative checks

UNKNOWN / GAPS:
  sampling, lost logs, unobserved region, unidentified NAT clients

NEXT:
  task owner, checkpoint UTC, communication owner, pending approval
~~~

Never put **tokens, customer secrets, or private keys** into handover notes. For restricted evidence, paste **links/references to the access-controlled store**.

### 26.5. Questions the IC Should Ask at Every Checkpoint

1. **What changed in user impact since the last checkpoint?**
2. **Which points are facts, hypotheses, or unknowns?**
3. **Which evidence rules out or confirms our top hypothesis?**
4. **Is any work deviating from the agreed change plan?**
5. **What change just landed, and who verified it on the data plane?**
6. **Have any new security or data integrity risks surfaced?**
7. **Do we need another owner or escalation to a vendor/IR?**
8. **What are the next action, owner, and checkpoint time?**

When no fresh evidence arrives, **do not loop endlessly on "everyone is checking."** Shift to a sharper discriminating test, add missing visibility/owners, or weigh a controlled mitigation.

## 27. Knowledge Check Questions and Answers

**1. Why can't an HTTP 502 incident automatically be assigned solely to Network?**

502 means a gateway failed connecting to or reading a valid response from upstream, which can stem from **CNI policy, unavailable backends, broken upstream TLS, timeouts, or app behavior**. Always check which hop issued the status alongside flow and app logs.

**2. Must the Incident Commander be the deepest expert in TCP/TLS?**

Not necessarily. The IC owns **goals, owners, decisions, update cadence, and coordination**, mobilizing technical leads for deep domain diagnostics.

**3. What must the Network lead supply beyond "ping works"?**

Source/destination, routes, ports, firewall/NAT verdicts, TCP/TLS observations, time window, sensor points, and unmeasured segments.

**4. Does Pod Ready prove the application receives requests from ingress?**

No. Readiness can pass even when a NetworkPolicy, Service endpoint mismatch, or service mesh blocks traffic between ingress and the Pod.

**5. What must Application verify once network routing is restored?**

Business transaction success, idempotency, queue backlogs, data integrity, application authorization, and full tenant/region coverage.

**6. Does RACI require A and R to always be the same person?**

No. A holds final accountability; R executes the work. Illustrative tables may pair A/R for one team, yet every decision needs **one clear A**.

**7. What is a DRI for?**

Assigning one accountable individual to **a specific task** and reporting outcomes so work never falls between teams.

**8. How does a fact differ from a hypothesis?**

A fact is an observation tied to source and timestamp; a hypothesis is an unverified explanation. CNI **DROPPED** at a hook is a fact; "caused by the new revision" requires correlation.

**9. Why avoid changing firewalls, restarting Pods, and rolling back apps in the same minute unless forced?**

Concurrent changes obscure what worked, destroy forensic state, and enlarge blast radius. Sequence changes with owners, verification, and chronology.

**10. When must Security lead join?**

Whenever **compromise, data exposure, identity misuse, policy bypass, or security-impacting containment** is suspected; also consult on high-risk boundary changes.

**11. Does a NetworkPolicy object prove traffic is blocked?**

No. The CNI must enforce it on the data plane; inspect flow verdicts and positive/negative tests on exact source/destination pairs.

**12. Why track Pod UIDs instead of just Pod IPs?**

Pod IPs get reused; tie behavior to event-time identity, workload owner, and revision.

**13. Why never treat one public NAT IP as proof of a single user?**

Many workloads/clients share NAT gateways; correlate original tuples, translation logs, and event-time identity.

**14. Do SNI and a completed TCP handshake prove HTTP reached the app?**

No. TLS may fail afterward, proxies/meshes may block traffic, and SNI is only the requested hostname.

**15. Does HTTP 403 after a TLS handshake always mean a firewall deny?**

No. WAFs, gateways, meshes, or application authorization can emit 403; identify the emitting hop.

**16. What separates mitigation from recovery?**

Mitigation reduces harm without necessarily clearing root causes or backlogs; recovery proves service and transactions meet criteria reliably.

**17. Why must rolling back a NetworkPolicy include negative tests?**

To guarantee restoring valid connectivity didn't inadvertently reopen restricted admin or egress paths.

**18. Should production mTLS be disabled entirely to fix a certificate outage?**

No. Diagnose the CA/cert/trust/identity mismatch at the exact hop and apply targeted repair or approved rollback while retaining peer authentication.

**19. Why separate client→ingress from ingress→backend on certificate errors?**

They are distinct TLS legs with separate certificates, truststores, and owners. Fixing the wrong leg wastes time.

**20. Does one DROPPED flow prove all outbound paths from a workload are blocked?**

No. It covers only one observation point; IPv6, secondary NICs, NAT/peering, or alternate routes may still allow traffic.

**21. How can a DDoS and a retry storm look alike on dashboards?**

Both spike request rates, latency, errors, and resource pressure. Separate them via session/user validity, client retry patterns, backend bottlenecks, edge signals, and business campaigns.

**22. When exfiltration is suspected, do large `bytes_out` prove sensitive data left?**

No. It could be a valid backup or export job; correlate app data-access logs, DLP, target audits, source identity, and preserve evidence.

**23. Why must the IC separate containment actions from restoration actions?**

Containment curbs threats, while restoration restores availability; some restorations reopen attack paths, whereas containment can reduce availability.

**24. When a vendor marks an outage resolved, should you close your incident right away?**

No. Validate **synthetic/business tests, error rates, and queues** in your own environment first.

**25. Is failover to region B successful as soon as DNS points to B?**

No. Verify traffic reaching B, platform capacity, certs/identities, replication lag, RTO/RPO, and live business transactions.

**26. Why does RPO matter during network failover?**

Restoring network paths to B may still expose stale or incomplete data, causing lost or conflicting transactions; manage consistency intentionally.

**27. When traces lack a request ID, can you conclude the request never reached the app?**

Not reliably. Sampling, instrumentation, or log pipeline issues can hide traces; verify logging health and upstream/downstream hops.

**28. Why keep timelines in UTC?**

To correlate edge, Kubernetes, endpoint, and app logs cleanly—still verifying clock sync and ingest lag rather than just converting labels.

**29. Why never trust arbitrary client request IDs as authoritative identity?**

Clients can spoof or collide IDs; gateways must validate or mint trusted correlation IDs for auditing.

**30. What is a security invariant during emergency rollouts?**

A non-negotiable security boundary—for example, allowing ingress→backend/8443 while keeping admin zones denied and origins private.

**31. When can an incident close before root cause is 100% finished?**

When service meets recovery criteria, data/security risks are controlled, and follow-up investigation has an explicit owner; coordination closure differs from ending all deep research.

**32. What should a postmortem avoid?**

Blaming individuals using hindsight, ignoring counter-evidence, or closing actions on PR merges; inspect systemic and process gaps instead.

**33. Why is MTTR alone inadequate for grading coordination?**

Definitions vary and MTTR misses detection gaps, data reconciliation, lingering security exceptions, and handover quality.

**34. What proves end-to-end recovery better than ping?**

Network/TLS verification, ingress/backend request correlation, synthetic business transactions, data integrity checks, and a clean observation window.

**35. Why might one incident require Security, DBAs, PKI, or vendors beyond the three core teams?**

Ownership often sits across **identity, data stores, certificate trust, or external services**; the IC engages real owners rather than forcing three teams to guess.

**36. What belongs in a shift handover?**

Incident ID/severity, current impact, facts/hypotheses, deployed changes/revisions, owners, pending tests, known gaps, rollback triggers, and next checkpoint.

**37. Why never treat "no events in logs" as proof of zero attack?**

Sensors may lack coverage, sample, drop traffic, or miss alternate routes; document coverage and confidence.

**38. What elements belong in every incident change?**

Owner, approval, exact scope, expected benefit, security/business risks, rollback trigger, positive/negative tests, and deployed revision.

**39. Once HTTP 5xx drops to zero, is all impact over?**

No. Queue backlogs, duplicate retries, pending payments, data inconsistencies, or temporary security bypasses may linger.

**40. What defines strong cross-team coordination?**

**One IC, clear owners, location- and time-bound facts, discriminating tests, scoped verified changes, real business recovery, and accountable postmortems**—not call count or ticket bounces.

## 28. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "HTTP 502 means Network must fix it." | 502 comes from a proxy seeing upstream failure due to routes, mTLS, CNI, backend state, or app issues. |
| "Ping OK proves the network is fine." | ICMP reachability doesn't validate TCP ports, TLS, HTTP, or identity. |
| "App logs lack the request, so app is unrelated." | Upstream proxies/CNI may have blocked it or logging dropped it; correlate and verify business dependencies. |
| "Pods Running/Ready means business healthy." | Readiness checks a probe, not end-to-end business transactions. |
| "A NetworkPolicy object proves packets drop." | CNI/host/network data planes must enforce it; check flow verdicts and tests. |
| "Healthy control plane means healthy data plane." | API config state can diverge from live packet forwarding. |
| "Cloud source IP always identifies the real caller." | NAT, forwarders, proxies, and recycled Pod IPs mask identity. |
| "One TCP connection equals one HTTP request." | HTTP/2 multiplexing and keep-alive reuse connections. |
| "TLS ServerHello means the client trusts the cert." | Certificate validation occurs in client verification steps afterward. |
| "HTTP 403 is definitely the firewall." | It may come from WAF, gateway, mesh, or app authorization. |
| "One team must solve root cause before paging others." | Engaging owners early creates parallel evidence and closes blind spots. |
| "The IC runs every diagnostic command personally." | The IC coordinates while authorized owners execute in their domains. |
| "The IC can delete any firewall rule in an emergency." | Change/security authorization still holds; escalate for high-risk approvals. |
| "Whoever filed the incident must fix root cause." | Reporters differ from technical owners; IC and DRIs route by evidence. |
| "Having a RACI eliminates talking." | RACI must translate into live action owners, checkpoints, and verifications. |
| "More hands changing things simultaneously goes faster." | Concurrent uncoordinated edits widen blast radius and destroy causal proof. |
| "Rolling back to an older policy is always safe." | Older revisions may re-expose security gaps or outdated permissions. |
| "Disabling WAF/mTLS is the fastest debug step." | It weakens security; fix narrow routes/certs/policies under approval. |
| "Open `0.0.0.0/0` now and clean up later." | Broad bypasses tend to linger; uphold least privilege, expiry, and audit. |
| "Containment and recovery share identical goals." | Containment curbs threat while recovery restores availability; balance risks carefully. |
| "Restarting Pods won't hurt forensic evidence." | Restarts wipe ephemeral state, logs, and active sockets. |
| "Preserving evidence forbids recovering services." | Balance customer protection and evidence preservation per incident authority. |
| "One DROPPED flow proves all egress is blocked." | It reflects only one observation point. |
| "High `bytes_out` proves exfiltration." | Verify data audits, process/identity, destinations, and payload clues. |
| "Green vendor status means our app recovered." | Verify internal paths, business API tests, and queues/data consistency. |
| "Flipping DNS to region B completes failover." | Verify traffic arrival, certs, capacity, and RPO/RTO state. |
| "HTTP 200 proves payment completed cleanly." | Business integrity, queue events, idempotency, and reconciliation may still be broken. |
| "More retries help systems recover." | Retry storms amplify overload and trigger duplicates. |
| "Cutting DDoS volume 70% means mitigation worked." | Check legitimate user errors and real business availability. |
| "No logs means no requests or attacks happened." | Pipeline gaps, sampling, or blind spots may hide activity. |
| "Fixing every suspected flaw at once saves time." | Obscures causality, complicates rollback, and slows true root-cause clarity. |
| "Incident comms must guess the cause early." | Share strictly verified facts, scope, unknowns, and active steps. |
| "Reassigning a ticket equals handover." | Recipients need owners, impact, timeline, changes, unknowns, and checkpoints. |
| "Closing the incident stops investigation." | Follow-up tracks with owners continue after business recovery. |
| "Postmortems exist to find who misconfigured it." | Look at guardrails, detection, review gates, and process gaps. |
| "Merging a PR closes the action item." | Verify actual behavior in target environments. |
| "Low MTTR always proves strong IR." | It can mask data corruption, security bypasses, and premature closure. |
| "One runbook template fits all companies." | Roles, assets, SLOs, legal duties, and approvals must match your organization. |

## 29. Summary

**Coordinating network, platform, and application teams** means resolving **cross-layer incidents** without losing forensic trails or introducing new security gaps while restoring service. The three teams' goal is not proving their layer is "blameless," but jointly answering:

> **How is the service impacted, where do packets/requests stop, which policy or dependency broke it, what is the safest fix, and what evidence proves users and data have recovered?**

Core principles:

1. **One command focal point:** IC manages severity, priorities, owners, timeline, and decisions; technical leads execute domain analysis.
2. **Clear RACI and DRIs:** every change or hypothesis has an accountable owner, authority, checkpoint, and required evidence.
3. **End-to-end flow map:** DNS, VPN/ZTNA, firewall/NAT, WAF/LB, Kubernetes ingress/CNI, mesh mTLS, APIs, and databases are distinct hops.
4. **Never claim beyond your data:** TCP ACK doesn't prove TLS, Pod Ready doesn't prove business health, and HTTP 502 isn't automatically network.
5. **One shared timeline and source of truth:** UTC timestamps, sensor/hop, policy/deployment revisions, fact/hypothesis/unknown, evidence refs, and correlation IDs.
6. **Discriminating tests over blame:** Network checks flows/paths, Platform checks runtime/enforcement, Application checks requests/transactions, and everyone cross-verifies.
7. **Bounded containment and rollback:** every production change requires authority, scope, security invariants, positive/negative tests, and rollback triggers.
8. **Protect evidence and data:** engage IR/PKI/Identity/Legal when compromise is suspected; never equate log gaps or byte counters with confirmed breach conclusions.
9. **True business recovery:** test end-to-end flows, authorization, transaction integrity, queues, and replication—beyond network or Pod green lights.
10. **Evidence-backed improvement:** blameless postmortems, tested action items with DRIs, regular tabletops, and accurate service catalogs.

In **SECURITY_NETWORK_SECURITY**, this discipline integrates **network segmentation, firewalls, VPNs, IDS/IPS, DNS, TLS/PKI, packet capture, cloud/Kubernetes networking, telemetry, and network incident response** into one operational workflow. A mature organization does not measure incident response by how many engineers fill a war room, but by **clear accountability, speed to discriminating evidence, safe bounded mitigation, accurate business recovery, and eliminating the conditions that let failures repeat**.

### References and Further Reading

- **NIST SP 800-61 — Computer Security Incident Handling / Incident Response Recommendations:** lifecycle of preparation, analysis, response, recovery, and post-incident learning; consult current edition when implementing.
- **NIST Cybersecurity Framework (CSF) 2.0:** Govern, Identify, Protect, Detect, Respond, and Recover functions linking business, security, and operational duties.
- **NIST SP 800-207 — Zero Trust Architecture:** separating policy decision/enforcement and applying zero-trust principles in investigations and access control.
- **NIST SP 800-53 — Security and Privacy Controls:** logging/auditing, incident response, access control, and configuration management aligned with policy.
- **NIST SP 800-41 — Guidelines on Firewalls and Firewall Policy:** firewall rule hygiene and network boundary controls.
- **Google SRE Book / SRE Workbook — Managing Incidents, Monitoring Distributed Systems, Postmortem Culture:** incident command, observability, and blameless postmortems.
- **ITIL / ISO/IEC 20000 Service Management:** incident, escalation, and change-management coordination.
- **RFC 9110 — HTTP Semantics:** HTTP status code semantics and proxy/gateway behavior.
- **RFC 8446 — TLS 1.3:** handshake, alerts, peer authentication, and packet-capture visibility limits.
- **RFC 1034 / RFC 1035 — DNS:** domain resolution rules and potential failure points.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** documentation IP blocks representing non-production examples.
- **Kubernetes Documentation — Deployments, Services, EndpointSlices, Ingress/Gateway API, NetworkPolicy:** desired state, runtime endpoints, routing, and data-plane isolation.
- **Cloud Provider Networking Docs (AWS, Azure, Google Cloud, or equivalent):** effective routes, flow logs, security groups/NSGs, NAT/LB, DNS, private endpoints, and audit semantics.
- **OpenTelemetry Specification / Documentation:** trace context, logs/metrics/trace correlation, and resource attributes.
- **OWASP Incident Response and Logging/Monitoring Guidance:** avoiding secret leakage, securing logs, and linking evidence to application-layer risks.
- **Approved internal policies on severity, escalation, authorization, privacy, legal notification, retention, and disaster recovery:** the authoritative source defining who may change what, notification rules, and incident closure criteria.
