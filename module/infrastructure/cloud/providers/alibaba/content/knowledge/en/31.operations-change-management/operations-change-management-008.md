# Incident Command, Incident Logs, and Postmortems on Alibaba Cloud

## 1. Learning objectives and context

An application running on Alibaba Cloud can still suffer outages even when VPC, ECS, ACK, RDS, OSS, monitoring, and CI/CD follow sound design principles. For instance, a new Java/Spring Boot release spikes HTTP 5xx errors, a RAM policy edit revokes OSS read access, RDS runs out of connections, or a network change drops internal service traffic. When an incident strikes, the team must **restore service first**, while preserving evidence, communicating consistently, and improving the system once stabilized.

**Incident command** provides a command and role structure during response. The **incident log/timeline** is a timestamped record of observations, hypotheses, decisions, actions, and outcomes. A **postmortem** is a post-incident analysis explaining impact, contributing factors, and preventive measures—not a session to blame individuals.

Within the **Operations and Change Management** chapter of `CLOUD_PROVIDERS_ALIBABA`, this lesson connects operational processes to Alibaba Cloud services such as Container Service for Kubernetes (ACK), Elastic Compute Service (ECS), ApsaraDB RDS, Application Real-Time Monitoring Service (ARMS), CloudMonitor, Simple Log Service (SLS), ActionTrail, RAM, OSS, and GitOps workflows.

After this lesson, learners can:

1. Distinguish incident, alert, problem, change, and major incident.
2. Organize a response team with an **Incident Commander (IC)**, Operations Lead, Communications Lead, Scribe, and technical specialists.
3. Determine severity and choose appropriate update cadences.
4. Maintain a chronological incident log separating **verified facts** from hypotheses while recording decisions and rollbacks.
5. Correlate signals from ARMS, CloudMonitor, SLS, ActionTrail, ACK/RDS, and CI/CD during investigations.
6. Coordinate recovery, declare incident closure, and author a **blameless postmortem** with measurable action items.
7. Run a coordinated incident exercise, rehearse communications, and evaluate process quality.

**End-to-end scenario:** `order-api` runs Spring Boot on ACK, accesses RDS and OSS, and receives traffic from ALB. Following a `v2` canary rollout, 5xx errors surge and customers cannot place orders. All timestamps, metrics, service names, and SLOs in the examples are **hypothetical for learning**, not measurements from a live system.

## 2. Concepts that must be distinguished

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event** | Observable occurrence in the system | New Pod started, RDS connections climbed |
| **Alert** | Signal triggered by a threshold or condition breach | 5xx rate above 5% for 5 minutes |
| **Incident** | Unplanned interruption or degradation requiring action | Customers cannot place orders |
| **Major incident** | Incident severe enough to activate formal command roles and frequent comms | Payment API down across multiple tenants |
| **Problem** | Underlying cause or cluster of causes needing long-term resolution | Connection pool lacks saturation safeguards |
| **Change** | Controlled modification to config, code, or infrastructure | Deploying `order-api:v2`, editing a security group |
| **Mitigation** | Immediate action reducing impact without necessarily fixing root cause | Shifting traffic back to v1 |
| **Resolution/Recovery** | Service verified back at agreed operating levels | 5xx and p95 back within bounds across observation window |
| **Postmortem** | Post-incident review documenting lessons and follow-ups | Timeline, contributing factors, action items |

An alert may be a false positive, so not every alert requires an incident. Conversely, customers may report issues before metrics fire. Never equate **alerts clearing** with **user impact ending**; verify business transactions work again.

### 2.1. Three clocks to track

- **Detection time:** when monitoring or a human first detects abnormal behavior.
- **Acknowledgement/response time:** when an on-call responder acknowledges and engages.
- **Recovery time:** when impacted functionality returns to SLO/business criteria.

Also record **incident start**—when user impact began, which often precedes detection time. Never assume alert firing time equals incident start time.

Key operational metrics:

```text
Time to detect (TTD) = detection_time - incident_start_time
Time to acknowledge  = acknowledge_time - detection_time
Time to mitigate     = mitigation_effective_time - incident_start_time
Time to recover      = verified_recovery_time - incident_start_time
```

Definitions of MTTR vary across organizations (mean time to repair/recover/resolve). Always state **which timestamps MTTR measures between**, never using undefined abbreviations.

## 3. Moving from ad-hoc debugging to an Incident Command System

In minor issues, one engineer can inspect logs and apply a fix. When multiple teams swarm a larger outage without coordination, predictable failures follow: two engineers edit the same resource concurrently, unverified hypotheses get treated as facts, conflicting updates go out, and nobody records what changed.

The **Incident Commander (IC)** owns **response coordination**, not necessarily deep expertise in databases or Kubernetes. The IC preserves recovery focus, assigns clear tasks, and decides when to pivot investigations, freeze deploys, escalate, or declare stabilization.

### 3.1. Role structure

| Role | Core responsibilities | Anti-patterns to avoid |
| --- | --- | --- |
| **Incident Commander** | Set scope/severity, state goals, assign roles, prioritize actions, govern operational risk | Debugging deep details personally and losing big-picture control |
| **Operations/Technical Lead** | Coordinate diagnosis, mitigations, health checks, and SME assignments | Making unannounced, unlogged production edits |
| **Communications Lead** | Publish scheduled stakeholder/customer/status updates stating knowns and unknowns | Publishing unproven root causes or baseless ETAs |
| **Scribe/Timeline Keeper** | Record events, hypotheses, commands, decisions, evidence links, and timestamps | Recording only the final outcome while omitting progression |
| **Subject-Matter Experts (SMEs)** | Investigate specific domains: ACK, Java, RDS, networking, IAM, SLS | Executing uncoordinated parallel fixes independently |
| **Customer/Business Liaison** | Capture customer impact, business priorities, and support escalations | Turning unverified technical guesses into customer promises |

One engineer may combine roles during P2/P3 if staffing is lean, yet for major incidents **separate the IC from engineers running commands**. On IC handoff, record **handoff time, incoming IC, current status, risks, and active mitigations**.

```mermaid
flowchart TB
    D[Alert / Customer report] --> IC[Incident Commander]
    IC --> OPS[Operations Lead]
    IC --> COMMS[Communications Lead]
    IC --> SCRIBE[Scribe]
    OPS --> APP[Application SME]
    OPS --> DB[Database SME]
    OPS --> CLOUD[Cloud / ACK / Network SME]
    APP --> MIT[Mitigation & Validation]
    DB --> MIT
    CLOUD --> MIT
    SCRIBE --> LOG[(Incident Timeline)]
    COMMS --> UPDATE[Status / Stakeholder Updates]
    MIT --> IC
```

### 3.2. Rules for running an incident bridge

1. The IC declares the incident ID, severity, known impact, and immediate objective.
2. Every production action has a **single owner** and confirmation time; the IC or Technical Lead tracks active changes.
3. Every hypothesis is explicitly labeled a **hypothesis**, stating what evidence confirms/refutes it and a review timebox.
4. Only one official external update stream runs under the Communications Lead.
5. The Scribe logs **who did what, when, on which resource, and the result**, linking evidence.
6. On crowded bridges, prioritize concise, verified updates and decisions; move deep technical debates into breakout rooms and report conclusions back to the IC.
7. During security incidents, restrict sensitive evidence and invoke organizational security/legal procedures.

## 4. Severity tiers and activation criteria

No single P0/P1/P2/P3 scheme fits every company. The table below is an **illustrative framework** to calibrate against contracts/SLAs, tenant counts, feature scope, and data risk.

| Tier | Impact example | Suggested response | Suggested communication |
| --- | --- | --- | --- |
| **P0 / Critical** | Core service completely down; severe data loss or breach | Trigger major incident immediately; IC + multiple SMEs; prioritize recovery and forensics | Frequent updates per organizational cadence; external channels if customer-facing |
| **P1 / High** | Clear failure or severe degradation affecting substantial users; checkout/orders impacted | Dedicated IC, Operations Lead, Scribe, bridge, and owners | Scheduled cadence, e.g., every 15–30 minutes |
| **P2 / Medium** | Single feature or customer segment impaired with workaround | On-call coordinates; escalate if resolution drags | Internal/affected teams, e.g., every 30–60 minutes |
| **P3 / Low** | Minor degradation with minimal current impact | Owned backlog ticket and monitoring | Standard support channels |

**Severity follows user impact**, not raw thresholds like 95% CPU or pod restarts. One pod crashing amid ample healthy replicas may be routine; a bad IAM edit blocking a major tenant's checkout can be P1 even at normal CPU.

When impact scope is still unclear, declare a **provisional severity** and revisit once data arrives. Upgrade or downgrade severity as evidence shifts, logging the rationale in the timeline. Data loss or security breaches follow dedicated workflows beyond simple 5xx thresholds.

### 4.1. Major incident triggers

Examples:

- Customers cannot complete core business journeys broadly.
- SLO error budget is burning rapidly and accelerating.
- Multiple teams must coordinate edits across interdependent infrastructure layers.
- Suspected data leak, unauthorized access, data loss, or dangerously permissive policy.
- Recovery exceeds normal handling thresholds or the same failure recurs repeatedly.

Do not wait until root cause is proven before declaring an incident; the entire purpose of incident command is **coordinating effectively under uncertainty**.

## 5. Phased response workflow

```mermaid
flowchart LR
    A[Detect & Triage] --> B[Declare & Assign Roles]
    B --> C[Stabilize / Contain]
    C --> D[Investigate & Mitigate]
    D --> E[Verify Recovery]
    E --> F{SLO / business met?}
    F -->|No| D
    F -->|Yes| G[Communicate Resolution]
    G --> H[Postmortem & Follow-up]
```

### 5.1. Detect & Triage

1. Record alert/report timestamp, detection source, service, environment, and symptoms.
2. Confirm whether live user impact exists or it is monitoring noise: success/failure counts, user cohorts, regions, tenants, and business transactions.
3. Assign provisional severity and owner; verify on-call acknowledgment.
4. Scan recent changes near onset: image deploys, RAM policy edits, security groups, RDS parameters, ALB routing, scaling events.
5. For broad impact, engage the IC and bridge; stop independent teams from altering production simultaneously.

**Triage is not root-cause proof.** "Started after v2 deploy" is temporal correlation; failures could stem from RDS saturation, traffic bursts, or external outages coinciding at the same time.

### 5.2. Declare & Assign Roles

The IC assigns an incident ID (e.g., `INC-2026-1129-01`), establishes one authoritative doc/ticket, and opens a bridge. Record:

```text
Incident ID:      INC-2026-1129-01
Title:            order-api 5xx increase after rollout
Severity:         P1 (provisional)
Start (UTC):      <confirmed or estimated>
Detection (UTC):  <alert timestamp>
Incident Commander: <person/role>
Operations Lead:    <person/role>
Communications Lead:<person/role>
Scribe:             <person/role>
Affected scope:     <region, services, tenants, functions>
Current customer impact: <known/unknown>
Immediate goal:     <restore checkout/order creation>
Next status update: <UTC time>
Source of truth:    <incident document / ticket URL>
```

Chat threads do not automatically form a durable incident record; summarize decisions with links, maintain an audit trail, and ensure late joiners can grasp the incident summary without scrolling through hundreds of messages.

### 5.3. Stabilize / Contain

Options to evaluate:

- Pause ongoing rollouts or related config changes.
- Cut traffic to a faulty revision, rollback images, or flip blue-green selectors back to stable.
- Shed or rate-limit non-essential load to protect DBs/queues and core SLOs.
- Isolate suspected compromised workloads/credentials per security playbooks.
- Ensure two engineers never adjust the same ACK, RAM, or ALB object in conflicting directions.

Mitigations must **balance recovery speed against side effects**. Scaling replicas when RDS connections are exhausted worsens the outage. During suspected data loss or intrusion, restarting or deleting pods/logs can destroy critical forensic evidence.

### 5.4. Investigate & Mitigate

The Operations Lead breaks work into testable hypotheses:

| Hypothesis | Supporting signal | Test | Controlled adjustment |
| --- | --- | --- | --- |
| `v2` introduced regression | 5xx isolated to new revision | Compare ARMS metrics/logs by `service.version` (v1 vs v2) | Pause rollout, revert GitOps source |
| RDS connection pool exhausted | DB timeouts, climbing connections, query latency | ARMS traces, RDS/CloudMonitor, pool logs | Lower concurrency, tune pools safely, inspect queries |
| Secret/permission altered | `AccessDenied`, STS/IAM 403 post-change | ActionTrail, RAM policies, OSS/RDS logs | Restore reviewed policy or rotate credentials |
| Network/security group edited | Timeouts to dependencies, subnet-scoped drops | VPC/SG/ACK NetworkPolicies, flow logs if enabled | Restore strictly scoped rule |
| Node/cluster lacks capacity | Pending/OOM Pods, failed readiness | ACK events, node pressure, HPA/requests | Reduce surge, add capacity within quotas |
| ALB/Ingress routing misconfigured | Requests hitting wrong backends or missing Ready pods | ALB health, ingress/controller logs, endpoints | Fix routing/Services per runbook |

For each hypothesis, record evidence **for and against**. Disproved hypotheses should be retired or refined rather than repeating uncontrolled trials.

### 5.5. Verify Recovery

Post-mitigation, observe long enough to verify:

- Valid requests succeed across all critical user paths (not merely `/health`).
- Error rates and p95/p99 remain within thresholds over the defined observation window.
- RDS, caches, queues, OSS, and dependencies show no lingering errors or abnormal backlogs.
- Ready replicas/pods, ALB healthy targets, autoscaling, and alerts stabilize.
- Zero residual user impact from batch backlogs, stuck transactions, or stale caches.
- Business owner confirmation or synthetic test passes where applicable.

**Recovery ≠ root cause resolved.** You can close active response once service stabilizes after rollback while continuing root-cause investigation under a postmortem or problem ticket.

## 6. Incident logs: structure, timing, and evidence

A solid incident log answers: **what happened when, who knew what at that moment, why each action was chosen, and what resulted?** It goes far beyond writing "fixed".

### 6.1. Minimum fields

| Field | How to record |
| --- | --- |
| Time (UTC) | ISO 8601 timestamp with timezone, e.g., `2026-11-29T07:18:00Z` |
| Source | ARMS metric, SLS log, CloudMonitor alert, ActionTrail, ACK event, customer report |
| Type | Observation / Hypothesis / Decision / Action / Result / Update |
| Actor/Owner | Role or operator; never confuse proposer with approver |
| Description | Concise, factual phrasing avoiding unproven conclusions |
| Evidence | Dashboard/query URL, event ID, deployment revision, change ID, redacted log/trace ID |
| Status/Next step | Planned / Running / Completed / Failed; next task and owner |

Example timeline table:

| UTC time | Type | Details | Owner/evidence |
| --- | --- | --- | --- |
| 07:01 | Observation | Canary `order-api:v2` raised from 5% to 20% | Git commit/revision |
| 07:05 | Observation | ARMS shows total 5xx climbing from 0.3% to 4.8% | Metric link; 5-minute window |
| 07:07 | Decision | Declare P1; pause rollout; convene response team | IC |
| 07:09 | Hypothesis | v2 may be causing RDS write timeouts | App SME; awaiting traces |
| 07:12 | Action | Shift traffic back to stable via GitOps workflow | Ops Lead; PR/commit |
| 07:16 | Result | Traffic ~100% on stable; errors dropping | ALB/Ingress metrics |
| 07:24 | Observation | 5xx below 1% for 10 minutes; test order creation PASS | SLS/ARMS/synthetic test |
| 07:28 | Decision | Declare recovery; enter stability watch | IC |

Numbers are illustrative; clarify **observation window definitions**. For instance, "5xx below 1% over 10 minutes" only holds weight if the dashboard genuinely spans 10 minutes with adequate request volume.

### 6.2. Four statement types to separate

- **Confirmed observation:** "07:05Z, 120 HTTP 5xx out of 2,500 requests in a 5-minute ALB window."
- **Hypothesis:** "v2 may have altered retry logic, driving DB saturation."
- **Decision:** "Prioritize draining canary traffic to protect order success rates."
- **Action and result:** "07:12Z commit merged; 07:16Z ALB metrics show negligible v2 traffic."

Never record "v2 crashed the DB" before proving causality. During postmortem, add deeper analysis without rewriting the live timeline so original response context stays intact. Correct factual errors via **timestamped addenda** or versioned records.

### 6.3. Timezones and system clocks

- Standardize the main timeline on **UTC**; explicitly label timezones when pasting local-time console exports.
- Distinguish **event time**, **log ingestion time**, **alert firing time**, **triage time**, and **human action time**.
- In SLS, event timestamps and ingestion times can diverge during collector backlogs or clock skew.
- Across ActionTrail and CI/CD, align audit/API call timestamps, Git commit times, and live resource mutation times.
- When timestamps conflict across sources, express uncertainty ("around 07:02–07:04Z") instead of asserting false second-level precision.

### 6.4. Evidence preservation rules

Archive links to SLS/ARMS/CloudMonitor dashboards, trace IDs, alert IDs, change IDs, revisions, image digests, and audit trails. **Never paste plaintext tokens, customer PII, sensitive payloads, or full security logs** into broadly accessible incident docs. Restrict permissions and follow forensic/retention rules. If SLS logs near TTL expiry, arrange early preservation via security processes instead of arbitrarily altering retention globally.

## 7. Collecting evidence on Alibaba Cloud

### 7.1. Key data sources

| Service/tool | Signals to inspect | Diagnostic question |
| --- | --- | --- |
| **CloudMonitor** | ECS CPU/RAM/network, RDS metrics, cloud resources, and alarms | Did infrastructure hit limits or show concurrent anomalies? |
| **ARMS** | APM, latency, request/error rates, distributed traces, dependencies | Is v2 or RDS/OSS slowing down requests? |
| **Simple Log Service (SLS)** | Structured logs, `error_type`, `trace_id`, status, container/gateway logs | Which requests failed and with what exact exception? |
| **ActionTrail** | Alibaba Cloud API activity and supported IAM/resource edits | Who/which role changed cloud config and when? |
| **ACK/Kubernetes** | Deployment revisions, events, pod readiness, restarts, HPA, node capacity | Did rollout finish? Are pods OOM/Pending? |
| **ALB/Ingress** | Response codes, backend health, target groups/routes, latency | Do errors start at the gateway or app backend? |
| **RDS** | Connection counts, CPU/IOPS, slow queries, DB errors | Is the DB out of connections, locked, or running slow queries? |
| **OSS/RAM/KMS** | `AccessDenied`, audit events, role/policy/key state | Data access fault or expired temporary credentials? |
| **GitOps/CI/CD** | Commits, image digests, deploy/rollout history, sync status | Which changes landed near incident onset? |

Not every source is enabled everywhere or retains data identically. Teams must confirm permissions, regions, and log pipelines *before* incidents strike. If trace sampling dropped a failing request, lean on metrics/logs instead of claiming "zero errors".

### 7.2. Sample SLS queries for HTTP 5xx investigation

Assuming a Standard Logstore parses JSON fields `service`, `environment`, `status_code`, `latency_ms`, and `error_type` with properly typed field indexes (otherwise queries fail):

Find 5xx logs within the **selected console time range**:

```text
service:order-api and environment:prod and status_code>=500
```

Group error counts by type:

```sql
service:order-api and status_code>=500 |
SELECT error_type, COUNT(*) AS errors
GROUP BY error_type
ORDER BY errors DESC
LIMIT 20
```

Track total requests and server errors per minute (accurate only when **each HTTP request emits exactly one summary log**):

```sql
service:order-api |
SELECT
  date_trunc('minute', __time__) AS minute,
  COUNT(*) AS total,
  COUNT_IF(status_code >= 500 AND status_code < 600) AS server_errors
GROUP BY minute
ORDER BY minute ASC
LIMIT 1000
```

If one request emits multiple log lines, `COUNT(*)` counts log events rather than HTTP requests; rely on gateway/HTTP metrics or dedicated request-summary logs. For p95 calculations, ensure `latency_ms` has a numeric index and clarify whether it measures app time or gateway time.

Query a specific `trace_id`:

```text
trace_id:8eaf6b7d209b49d68f8f327be234891b
```

This trace ID is fictional. In postmortems, link access-controlled queries rather than exporting raw logs containing sensitive payloads.

### 7.3. `kubectl` commands for rollout observation

```bash
# Run on authorized namespace/environment; read-only inspection.
kubectl -n commerce get deployment order-api -o wide
kubectl -n commerce rollout status deployment/order-api --timeout=60s
kubectl -n commerce describe deployment order-api
kubectl -n commerce get pods -l app=order-api -o wide
kubectl -n commerce get events --sort-by=.lastTimestamp
```

Note that `rollout status` can time out on stalled rollouts, yet it does not repair anything. When reading pod logs, verify container name, revision, and window, using `kubectl logs --previous` for crashed containers if retained. Observation commands still require scoped Kubernetes RBAC.

When using Argo CD/Flux/Argo Rollouts, raw Deployment status may hide traffic splits or Git sync state; inspect the **controller actually owning the rollout**.

### 7.4. Linking cloud actions to application changes

Suppose `OSS AccessDenied` errors begin at 07:05Z. Check ActionTrail for RAM role or bucket policy edits; check CI/CD to see if `v2` switched roles; check SLS for `error_type`; check ARMS for failing endpoints. Only when independent signals align can the team establish a permission change as a contributing factor.

ActionTrail captures supported API events per configured trails and retention; it does not substitute for app logs or DB audit trails. Link event IDs and explicitly note evidence gaps during investigations.

## 8. Mitigation and rollback decisions under pressure

During incidents, reducing customer impact comes first, yet every intervention carries side effects. The IC should ask the Operations Lead for **expected benefit, blast radius, verification method, and reversal path** before significant changes.

| Option | When helpful | Risks/checks |
| --- | --- | --- |
| Cut canary traffic / abort rollout | Regression isolated to new version | Live weighted traffic, GitOps controller, route convergence time |
| Flip blue-green back to prior env | Green faulty while blue stays ready | Schema and session/event compatibility |
| Rollback Deployment image | Bad logic or config in new release | Pod replacement time, readiness, graceful shutdown, Git state |
| Toggle feature flag off | Fault lives behind toggle | Does flag fully bypass fault? Any partial data writes? |
| Scale replicas | App CPU-bound with spare downstream capacity | May overload RDS/cache; quota/IP/node limits |
| Shed load / rate limit | Protect saturated dependencies; preserve core flows | User impact; requires comms; avoid blocking critical traffic |
| Restore security group/RAM policy | Confirmed misconfiguration | Avoid over-granting permissions; preserve audit trail |
| Failover/DR | Primary zone/infrastructure unusable | RPO/RTO, data sync, consistency, DNS/traffic cutover |

**Never assume app rollback = database rollback.** If `v2` wrote incompatible records, `v1` might crash reading them. Prefer **expand → migrate → contract** schemas, idempotent events, and business-layer rollback plans before shipping.

### 8.1. GitOps and "snapback drift"

If Argo CD/Flux manages `order-api`, running:

```bash
kubectl -n commerce rollout undo deployment/order-api
```

gives temporary relief, yet the **GitOps controller may push the broken image right back** because `v2` remains in Git. Runbooks must update/revert the Git commit, verify sync state, and confirm health. With Argo Rollouts, use controller-native abort/rollback alongside updating the Git source of truth; avoid multiple tools fighting over traffic weights.

### 8.2. Change freezes and access control

During major incidents, pause unrelated deploys/changes to eliminate noise. However, **change freeze does not ban emergency fixes**: response changes still require an owner, appropriate review, and logged actions. When granting temporary elevated RAM access for diagnostics, set an explicit expiry and revoke it post-incident.

## 9. Internal and external communication

Unresolved incidents still demand reliable updates. The Communications Lead maintains one consistent message aligned with the IC, always stating the next update time.

### 9.1. Standard status update contents

Good updates answer five questions:

1. **What is happening?** Symptoms and impacted features in user-understandable terms.
2. **Who/what is affected?** Regions, services, tenants, or request paths; state "investigating" if uncertain.
3. **What is the team doing?** Pausing rollout, shifting back to stable, monitoring RDS...
4. **Current status?** Investigating, Identified, Mitigating, Monitoring, or Resolved per organizational standards.
5. **When is the next update?** Explicit timestamp with timezone; avoid promising ungrounded recovery ETAs.

### 9.2. Internal update template

```text
[INC-2026-1129-01] P1 — order-api errors
Time: 2026-11-29 07:10 UTC
Status: Investigating / Mitigating
Impact: Subset of order-creation requests in <region> returning 5xx.
Evidence: ALB/ARMS errors rising since ~07:05 UTC; customer scope under check.
Action: Paused canary v2; responders inspecting RDS and routing paths.
Next update: 07:25 UTC.
Owner: Incident Commander / Communications Lead
```

### 9.3. Customer-facing update template

```text
We are investigating an issue causing errors on some order-creation requests
in <confirmed service/region>. Our engineering team has applied impact-reduction
measures and continues to monitor service availability closely.
We will provide the next update at <time, timezone>.
```

External notices require organizational approval, especially involving personal data, security, or contractual SLAs. **Never speculate on causes, blame vendors or individuals, publish unverified numbers, or make unfounded recovery promises.**

### 9.4. Cadence and handoff

If P1 requires 15–30 minute updates, the Communications Lead sends updates on schedule even with little new progress: "investigating, no newly confirmed changes, next update at...". If the IC changes severity or impact shifts, send an immediate off-cycle update. During shift handoffs, brief the incoming lead on service state, active mitigations, risks, owners, incident ID, and next update time.

## 10. When do you declare an incident recovered?

Separate three milestones:

- **Mitigated:** impact substantially reduced, though lingering errors/delays or stability uncertainty remain.
- **Recovered/Resolved:** service satisfies agreed operational and business criteria across a full observation window.
- **Closed:** communications finished, evidence archived, follow-ups assigned, and post-incident duties scheduled.

Example `order-api` recovery criteria:

| Metric | Illustrative lab threshold | Verification method |
| --- | --- | --- |
| HTTP 5xx | Below 1% for at least 15 minutes with adequate traffic | ALB/ARMS request counters |
| Latency | p95 under 400 ms on protected routes | ARMS / application latency histograms |
| Readiness | Required replicas Ready; no failing rollouts | ACK controller/pods |
| Transactions | Test order creation succeeds; queue/retry backlogs checked | Synthetic/business checks |
| Dependencies | RDS/OSS/network show no severe anomalies | CloudMonitor, RDS metrics, SLS |
| Monitoring | Alert no longer firing for this cause; telemetry live | Alert state and data freshness |

Thresholds are illustrative; apply real SLOs. Under low traffic, green dashboards prove little—run synthetic tests, verify affected users, and watch edge cases.

The IC records the "Resolved" decision alongside evidence and post-recovery watch owners. Never close an incident with unresolved data backlogs, lost transactions, or security exposures unless tracked in appropriately prioritized follow-up tickets.

## 11. Postmortem: systemic analysis without blame

A **blameless postmortem** asks "why did that decision or action appear reasonable at the time?" rather than "who messed up?". It uncovers systemic flaws allowing routine actions to cause big outages: untested failure paths, blind spots in alerting, approvals skipping dependency checks, unrehearsed rollbacks, stale runbooks...

Blameless **does not mean zero accountability**. Teams still document actions, permissions, and system behavior; malicious acts, fraud, or deliberate policy violations are handled through appropriate governance rather than hidden behind "blameless".

### 11.1. When should you hold a postmortem?

Usually triggered by:

- P0/P1 incidents, data loss, security incidents, or major SLO/error-budget burns;
- Recurring incidents sharing a common pattern;
- Near misses: bad configs that almost hit production but were caught by guardrails;
- Complex recoveries exposing process or observability gaps.

Set **deadlines and owners** quickly post-recovery. Internal targets like "draft within a few business days" are organizational conventions, not Alibaba Cloud rules. Capture evidence before log/trace retention expires.

### 11.2. Postmortem structure

Sections to include:

1. **Metadata:** incident ID, severity, status, dates/times, owner, reviewers, affected regions/services.
2. **Executive summary:** 3–6 clear sentences describing what happened and the outcome, avoiding jargon.
3. **Customer/business impact:** failed requests, affected tenants, duration, data loss/delay, and measurement limits.
4. **Detection/response:** detection source, time to acknowledge, time to mitigate/recover.
5. **Timeline:** pre-onset context through verified recovery, linking evidence and decisions.
6. **Contributing factors:** technical chain and systemic/organizational conditions amplifying impact.
7. **What went well / What could improve:** strengths and gaps during response.
8. **Corrective/preventive actions:** owners, deadlines, acceptance criteria, priorities, and status.
9. **Follow-up:** regression tests, drills, action owners, and effectiveness review dates.

### 11.3. Causal analysis instead of mechanical "5 Whys"

Hypothetical example:

```mermaid
flowchart TD
    A[Order creation 5xx spikes] --> B[App times out acquiring DB connections]
    B --> C[Canary v2 raises concurrency / retries]
    B --> D[RDS connections near limit]
    C --> E[Load tests omitted retries under failure]
    C --> F[Rollout advanced despite worsening p95 and 5xx]
    D --> G[No per-version pool saturation alert]
    F --> H[No automated canary analysis gate]
```

Blaming "the deployer forgot to click rollback" explains nothing systemic. Better questions:

- Why did v2 generate higher database load than expected?
- Why did pre-production testing fail to replicate failure conditions?
- Why did deployment not auto-pause as errors rose?
- Why did DB pool saturation lack dashboards and alerts?
- Why did the rollback runbook omit GitOps reconciliation?

Not every outage has a **single root cause**. Often multiple conditions align simultaneously; document all contributing factors and confidence levels.

### 11.4. Avoiding hindsight bias

Once resolved, clues look obvious. At 07:07Z, responders may have lacked traces or didn't yet know RDS was saturated. Postmortems must separate **what was known during response** from **what was learned afterward**, pinpointing practical upgrades for alerts, dashboards, and runbooks.

## 12. Verifiable action items

A lengthy postmortem that changes nothing adds little value. Every action item needs a **concrete problem, owner, priority, due date, acceptance criteria, and verification method**.

| Action | Example owner | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| Add retry/connection-pool tests in CI or staging | App Team | P1 | Load test reproduces scenario with defined threshold PASS |
| Build RDS pool saturation dashboard and alert | Observability Team | P1 | Alert fires during test scenario before error rate breaches |
| Add canary analysis gate on 5xx/p95 with min sample size | Platform Team | P1 | Canary pauses automatically when staging regression simulated |
| Update GitOps rollback runbook | Release Owner | P1 | Rehearsed commit revert proving v2 does not re-sync |
| Standardize UTC timeline template and ActionTrail links | SRE | P2 | One drill completed using template with reviewer sign-off |
| Review DB connection bounds and capacity headroom | DBA/Platform | P2 | Sizing report delivered with early-warning load alerts |

Never accept vague items like "improve monitoring" lacking **exact metrics, thresholds, and verification tests**. For actions adding cost (extra log/trace storage, ARMS/CloudMonitor usage, compute), estimate cost impact for approvers.

### 12.1. Classifying actions by effectiveness

- **Prevent:** lower recurrence probability (load tests, schema validation, IAM policy reviews).
- **Detect:** catch faults sooner (dependency alerts, synthetics, error-budget burn rates).
- **Mitigate:** shrink blast radius (5% canaries, circuit breakers, quotas, automated rollbacks).
- **Recover:** shorten recovery time (runbooks, backup/restore drills, fast GitOps reverts).

Avoid adding noisy alerts for every symptom; alert fatigue dulls on-call responsiveness. Target underlying causes and validate improvements in drills.

## 13. End-to-end example: incident after Spring Boot canary on ACK

### 13.1. Initial architecture

```mermaid
flowchart LR
    U[Client] --> ALB[ALB/Ingress]
    ALB --> APIv1[order-api v1 stable]
    ALB --> APIv2[order-api v2 canary]
    APIv1 --> RDS[(RDS)]
    APIv2 --> RDS
    APIv1 --> OSS[(OSS)]
    APIv2 --> OSS
    APIv1 --> ARMS[ARMS/SLS]
    APIv2 --> ARMS
    RDS --> MON[CloudMonitor]
    DEPLOY[CI/GitOps] --> APIv2
```

Suppose `v2` introduces a new DB retry policy. Once canary shifts from 5% to 20%, query volume rises, connection pools near saturation, and both stable and canary degrade via the shared RDS instance. This shows how **a canary limits v2 traffic yet may not isolate blast radius on shared dependencies**.

### 13.2. Simulated timeline

| UTC | Event | Evidence/interpretation |
| --- | --- | --- |
| 07:00 | GitOps rolls v2 to 5% canary | PR/image digest/sync event |
| 07:01 | Canary shifts to 20% | Argo Rollouts/Ingress config |
| 07:05 | ALB 5xx hits 4.8%, p95 900 ms | ARMS/ALB dashboard |
| 07:06 | CloudMonitor shows abnormal RDS connection spike | RDS metrics |
| 07:07 | On-call confirms order creation errors, declares P1 | Incident ID, Scribe |
| 07:08 | IC assigns Ops/Comms/Scribe/DB SME | Incident log |
| 07:10 | Rollout paused; unrelated deploys frozen in scope | GitOps/runbook |
| 07:12 | Canary traffic shifted back to stable; v2 reverted in Git | PR/change ID |
| 07:16 | Error rate drops; DB connections approach baseline | ALB/ARMS/CloudMonitor |
| 07:24 | 5xx below 1% across adequate sample; synthetic order PASS | Monitoring and business checks |
| 07:28 | IC declares recovered and opens follow-up watch ticket | Incident summary |
| 08:00 | Evidence and initial action items compiled | Postmortem draft |

This is a learning scenario; timelines alone do not prove v2 retries caused the outage. Confirm with code diffs, traces, retry counters, SQL/connection metrics, and controlled reproduction.

### 13.3. Impact calculation

If 1,200 out of 20,000 order-creation requests returned 5xx during the window, the request error rate is:

```text
1,200 / 20,000 × 100 = 6%
```

Yet the number of **lost orders** may differ from 1,200 due to client retries or transactions committing before errors returned. Report true business impact by inspecting idempotency keys, DB transactions, and unique affected orders—never equate HTTP 5xx directly with lost customers.

### 13.4. Response actions and decisions

The IC chose "cut canary and halt expansion" instead of immediately scaling 10 more replicas because RDS connections were already near ceiling; extra replicas would open more pools and worsen saturation. Operations Lead executed the GitOps revert, DB SME monitored connections/slow queries, Scribe logged revisions/commits/timestamps, and Communications Lead posted scheduled customer updates.

### 13.5. Condensed postmortem

**Summary:** Canary v2 altered retry strategy; at 20% traffic, DB retries surged, driving connection pressure and 5xx errors. Mitigation paused canary, shifted traffic to stable, and verified p95 and 5xx recovery. The team must inspect retry policies and reproduce load conditions before finalizing root-cause attribution.

**What went well:** ALB/ARMS/RDS telemetry and Git revert workflow worked smoothly; Scribe captured exact release and mitigation timestamps.

**What could improve:** Canary gate omitted DB pool saturation; load tests lacked RDS error simulation; some logs missed version labels.

**Improvements:** Bounded retry tests, connection pool caps, 5xx/p95 canary analysis gates, RDS saturation alerts, rollback drills, and idempotent order-creation verification.

## 14. Change management during and after incidents

Incident response routinely involves **emergency changes**: image rollbacks, fixing IAM rights, editing security groups, shifting traffic, or tuning DB parameters. These remain production changes requiring governance.

### 14.1. In-incident change log template

```text
Incident ID:         INC-2026-1129-01
Change ID:           CHG-XXXX
Proposed action:     Revert canary traffic to stable
Owner/executor:      <Ops Lead>
Approver:            <IC / authorized approver>
Target:              <ACK namespace/service/rollout>
Expected effect:     Reduce 5xx by removing v2 traffic
Risk/side effects:   <connection draining, in-flight requests>
Rollback of action:  <restore previous routing if validated>
Start time UTC:      <...>
End time UTC:        <...>
Evidence:            <Git commit, Argo sync, ARMS graphs>
Result:              <measured outcome>
```

Never grant overly broad RAM permissions purely for speed; when using break-glass access, log grantor, timestamp, justification, scope, and post-incident revocation. Retain ActionTrail/audit events if part of evidence.

### 14.2. Connecting postmortems to change management

Action items can feed into:

- Change requests updating GitOps/alerts/RAM configs;
- Application improvement and regression-testing tickets;
- Capacity reviews for ECS/ACK/RDS and backup/DR drills;
- Runbook updates and on-call training;
- Pre-release risk approval gates.

When actions alter infrastructure (adding replicas or scaling RDS), estimate **costs** and evaluate load/availability; adding capacity never replaces fixing flawed logic.

## 15. Incident command tabletop/staging drill

**Prompt:** Run a tabletop or staging lab drill for "`order-api` 5xx spike after canary v2". Never induce intentional production faults or touch real customer data.

### 15.1. Preparation

1. Set up an incident template and communication channel in an authorized space.
2. Assign IC, Operations Lead, Communications Lead, Scribe, and at least one SME.
3. Prepare simulated dashboards or staging ARMS/SLS/CloudMonitor views, sample logs, and timelines; avoid spinning up paid resources if a tabletop suffices.
4. Define the severity matrix and update cadence; specify hypothetical impacted regions/tenants.
5. Seed change context near onset: GitOps v2 rollout, RDS connection spike, and a 5xx alert.
6. Record baseline metrics: RPS, error rate, p95, health, and lab order success counts.

### 15.2. Round-by-round drill

| Phase | Inject delivered to team | Expected output |
| --- | --- | --- |
| T0: Detect | 5xx alert spikes; customer report | Ack, open incident ID, provisional severity |
| T1: Declare | Multiple teams join war room | IC assigns roles and states immediate goal |
| T2: Investigate | RDS connections climb, DB timeout traces | Hypotheses and verification plan |
| T3: Mitigate | Options: rollback v2 or scale pods | Decision log with rationale, risks, owner |
| T4: Recover | Error rate drops, synthetic order PASS | Recovery criteria and status update |
| T5: Review | Complete timeline, evidence, and gaps | Draft postmortem and action items |

### 15.3. Practice log template

```markdown
# INC-EXERCISE-001 — order-api 5xx

Severity: P1 (training scenario)
Status: Investigating / Mitigating / Monitoring / Resolved
Incident start (UTC): ...
Detected (UTC): ...
IC / Ops / Comms / Scribe: ...
Affected services and region: ...
Known customer impact: ...
Immediate objective: ...
Next update (UTC): ...

## Timeline
| UTC timestamp | Type | Evidence/fact | Owner | Decision/result |
| --- | --- | --- | --- | --- |
| ... | Observation | ... | ... | ... |

## Hypotheses
| Hypothesis | Evidence for | Evidence against | Test/owner |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Mitigation
Change: ...
Approver / executor: ...
Start/end time UTC: ...
Validation criteria: ...
Actual outcome: ...

## Communication
Latest status update: ...
Next update: ...

## Recovery
Time verified UTC: ...
Metrics and business checks: ...
Remaining risks: ...
```

### 15.4. Evaluation criteria

| Category | Criteria |
| --- | --- |
| Command | Clear IC, assigned roles, explicit goals, and single owner per action |
| Analysis | Separates observations/hypotheses, cites evidence, states uncertainty |
| Timeline | UTC timestamps, incident ID, change IDs, decisions, and outcomes |
| Mitigation | Risk-aware mitigation selection, rollback or reversible steps |
| Communication | Meets update cadence; avoids speculative ETAs/causes |
| Recovery | Verifies business transactions and SLOs, not just Ready pods |
| Postmortem | Blameless, identifies contributing factors and at least three measurable action items |
| Security/cost | No leaked secrets/sensitive logs; notes risks of broad permissions or capacity bumps |

Post-drill, review systemic gaps: missing SLS/ARMS read access, slow ActionTrail lookups, unclear GitOps ownership, missing timezones in timelines, or lacking business verification paths. Convert every gap into an owned action item.

## 16. Common pitfalls

1. **No Incident Commander:** responders act solo without unified recovery priority or change control.
2. **Premature root-cause claims:** post-deploy correlation recorded as proven causality.
3. **Delaying timeline capture:** hours later, nobody remembers who changed what or when.
4. **Logging only app failure timestamps:** omitting detection, ack, mitigation, and validation times.
5. **Mixing UTC and local times:** ARMS, SLS, and ActionTrail timelines fail to align.
6. **Ignoring business impact:** alerts clear while queued orders stay stuck.
7. **Rolling back Kubernetes without updating GitOps:** controller reconciles broken code right back.
8. **Scaling replicas into saturated dependencies:** RDS/caches/queues collapse further.
9. **Using postmortems to blame individuals:** hides mistakes and leaves systemic flaws intact.
10. **Vague action items:** "add monitoring" without owner or acceptance test.
11. **Exposing sensitive evidence:** tokens, customer data, or security logs posted in open chat.
12. **Skipping shift handoffs:** incoming responders repeat failed tests or violate plans.
13. **Confusing recovery with closure:** leaving backlogs, temporary permissions, or follow-ups open.
14. **Calling every alert P1:** burns out responders and masks true critical outages.
15. **Checking costs only after emergency scaling:** emergency capacity keeps running indefinitely.

## 17. Self-check questions

1. How do incident, alert, problem, and change differ? Is a 95% CPU alert always an incident?
2. Why should the IC not automatically be the deepest technical expert running every command?
3. Should severity be set by user impact or absolute metric values?
4. In an incident log, how do you separate observations, hypotheses, decisions, and actions?
5. Why can SLS event timestamps differ from CloudMonitor/ARMS alert firing times?
6. If 5xx spikes right after `v2`, what evidence is needed before blaming `v2`?
7. When RDS connections are exhausted, why can scaling `order-api` replicas be dangerous?
8. After `kubectl rollout undo`, why might GitOps push `v2` right back?
9. What criteria suffice to declare recovered if HTTP 5xx dropped yet the queue still holds a backlog?
10. How does a blameless postmortem differ from ignoring accountability for production changes?
11. How must "improve monitoring" be specified so completion is verifiable?
12. If an incident shows signs of data leakage, how must logging and evidence storage change?
13. How do you compute failed-order counts when clients retry automatically and backends enforce idempotency keys?
14. When should you escalate severity or hand off IC even before knowing root cause?
15. After a drill where finding who had ActionTrail read access took 20 minutes, what should you improve?

## 18. References

These sources support checking exact behaviors across deployed products and versions. Severity tiers, update cadences, and postmortem policies are organizational choices, not mandatory Alibaba Cloud configs.

- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): role division and major incident coordination.
- [Google SRE Book — Postmortem Culture](https://sre.google/sre-book/postmortem-culture/): building systematic, blameless postmortems.
- [Google SRE Workbook — Incident Response](https://sre.google/workbook/incident-response/): organizing response, processes, and drills.
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/): metrics, alarms, and infrastructure resources.
- [Alibaba Cloud — Application Real-Time Monitoring Service](https://www.alibabacloud.com/help/en/arms/): traces, errors, and application monitoring.
- [Alibaba Cloud — Simple Log Service](https://www.alibabacloud.com/help/en/sls/): log ingestion, indexing, and querying.
- [Alibaba Cloud — ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/): API events and resource change audits.
- [Alibaba Cloud — ACK](https://www.alibabacloud.com/help/en/ack/): Kubernetes workloads, Deployments, logs, and events.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout status, conditions, and rollback.
- [Argo CD Documentation](https://argo-cd.readthedocs.io/): GitOps desired state and reconciliation.

**Key takeaway:** operational incidents require more than hunting and patching bugs. A workflow featuring a **clear Incident Commander, evidence-backed timeline, consistent communication, safe mitigation, and postmortems with verifiable action items** restores Alibaba Cloud workloads faster, limits customer impact, and turns outages into lasting gains in reliability, security, and cost efficiency.
