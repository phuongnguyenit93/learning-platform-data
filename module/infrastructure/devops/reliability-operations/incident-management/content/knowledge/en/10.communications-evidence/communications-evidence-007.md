# Preserving Evidence Before Restart, Rollback, or Resource Replacement

An API is returning widespread 5xx errors. The on-call engineer plans to restart pods for a quick recovery, another wants to roll back the latest release, while the platform automatically replaces nodes failing health checks. All three measures may reduce impact, yet they can also **erase diagnostic state**: process memory, connection pools, thread stacks, container-local logs, expiring Kubernetes events, short-lived traces, effective configuration of old instances, or metadata on replaced pods.

If evidence collection starts only after the service looks normal again, the team may never know why requests timed out, why nodes kept getting replaced, whether processes hit OOM or deadlock, which config actually ran prior to rollback, or whether the outage left lingering backlog fallout. Conversely, insisting on capturing every piece of evidence at all costs while customers suffer harm prolongs downtime. **Evidence preservation must be organized around urgency and risk, never becoming a default excuse to delay service recovery.**

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification, while training emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **retaining ephemeral facts before destructive or hard-to-reverse state changes**, then linking those facts to decisions and outcomes.

> **Principle:** Before any restart, rollback, failover, drain, or resource replacement, identify **what evidence will be lost**, **whether it can be captured quickly and safely**, **who owns it**, **where it will be stored**, and **when collection must stop to prioritize restoring service**. If waiting is impossible, log the decision and evidence gap explicitly; never claim unverified facts.

## 1. Learning Objectives

Upon finishing this lesson, you will be able to:

1. Identify **volatile evidence** when processes, containers, nodes, VMs, network paths, or deployments are replaced.
2. Distinguish **pre-action snapshots**, **evidence of action execution**, and **post-action effectiveness measurements**.
3. Prioritize collection by investigative value, volatility, time cost, operational risk, and data sensitivity.
4. Assign IC, Scribe, Technical Lead, Resource Owner, and Verification Owner to collect in parallel without delaying mitigation beyond approved bounds.
5. Record logs, metrics, traces, Kubernetes events/state, process state, effective config, and change history with **UTC timestamps, sources, scope, and limitations**.
6. Execute appropriate evidence-preservation procedures prior to restarts, rollbacks, autoscaling replacements, or failovers while avoiding disruptive diagnostic commands.
7. Manage access controls, sensitive data, retention windows, and correction history per organizational policy.
8. Use the evidence package to verify recovery, hand off shifts, write blameless postmortems, and improve runbooks/drills.

## 2. Why Recovery Actions Can Destroy Evidence

Distributed systems contain both **persistent** and **transient** state. When mutating running resources, some facts already reside in centralized stores while others exist solely on the instance about to disappear.

| State category | Examples | Risk during restart/rollback/replacement |
| --- | --- | --- |
| **Process memory** | Heap, thread stacks, connection pools, in-memory caches, queues | Lost when process exits; subsequent thread dumps/heap snapshots do not reflect prior state |
| **Process/OS state** | PIDs, file descriptors, socket states, process limits, cgroup usage | PIDs and connections vanish or change upon restart |
| **Local/ephemeral files** | Temporary files, container writable layers, local scratch, debug artifacts | May disappear when container/pod/VM is replaced, depending on storage |
| **Local container logs** | stdout/stderr, runtime-layer logs, previous container logs | May rotate, get garbage-collected, or vanish when pod/node disappears |
| **Orchestrator state** | Pod status, restart count, termination reason, events, ReplicaSet state | Old pods/events may hit TTL; replacement removes original object |
| **Short-lived telemetry** | Sampled traces, high-cardinality metrics, high-resolution metrics | Backend retention, sampling, and downsampling erase details |
| **Effective config** | Actual env/config revision, dynamic flags, feature evaluation cache | New instances may load different config, leaving old values unqueryable |
| **Network runtime** | Connection state, DNS cache, routes, conntrack, service mesh stats | Connections and routes reinitialize after restart, differing from failure state |
| **Automation actions** | Auto-heal, HPA, autoscaler, scheduler placement, failover routing | Instances/paths churn continuously, making before/after hard to compare |
| **Tooling history** | CI/CD jobs, audit events, cloud activity, dashboard queries | Usually persist longer, yet still have TTL, permissions, and edit risks |

"Volatile" is **environment-dependent**, not defined by resource name alone. For instance, stdout logs may already ship to a centralized backend and survive pod termination, yet the most recent lines may still sit un-ingested. A Persistent Volume may outlive pod replacement, yet one must not assume every path inside a container is durable.

### 2.1. Three Questions Before Every Action

1. **What will the action change?** Process restart, pod deletion, Deployment rollback, node recycle, VM replacement, DNS switch, flag disable, or failover?
2. **What information exists only in the current state?** For example, active connections, thread dumps, OOM evidence, pod events, loaded config revision, per-version metrics, or unsaved sample traces.
3. **Can capturing that data run safely and in parallel?** If it takes too long, poses security risks, or threatens SLAs, weigh it with the IC rather than letting collection delay recovery indefinitely.

### 2.2. Pre-Action and Post-Action Evidence Are Two Distinct Sets

When a pod restarts:

- **Pre-restart:** active connections, memory usage, thread contention, final log lines, failing requests, runtime config, and pod status.
- **During action:** who approved, which command/change ID ran, start time, graceful termination state, affected pod count.
- **Post-restart:** which version/config new instances run, readiness and traffic state, new metrics/traces, actual user effect, backlogs or newly introduced errors.

Evidence that `"pod is Ready after restart"` **proves neither the pre-restart cause nor service recovery**. Check end-to-end requests and business metrics.

## 3. Prioritizing Decisions: Saving the Service vs. Saving Evidence

Preserving facts supports response; it is not a mandatory ritual at infinite cost. In a high-SEV incident, users may be unable to pay or log in, so delays carry real-world consequences.

### 3.1. Collection Decision Matrix

| Situation | Pragmatic decision | How to record |
| --- | --- | --- |
| Evidence needs only centralized dashboard/log queries with negligible impact | Collect in parallel while preparing mitigation | Evidence ID, query, time range, owner |
| Quick, safe read command can capture pod status/events prior to deletion | Capture first if it does not block urgent action | Snapshot ID, `captured_at`, command scope |
| Large heap dump could spike I/O or expose user data | **Do not run by default**; weigh technical, permission, size, and impact risks | Conditional decision, approval, rationale for doing/skipping |
| Users suffer severe harm; approved mitigation cannot wait | Prioritize mitigation; rely on central logs/telemetry or remaining retrospective capture | Log evidence gap and reason |
| Suspected attack, fraud, or data breach requiring specialized preservation | Trigger security/forensics/authorized flow; do not ad-hoc collect/delete evidence | Dedicated incident link, owner, sharing limits |
| Evidence remains only on a node about to be terminated by autoscaler | Snapshot metadata first if safe; otherwise log node/pod UID and event time | Snapshot or grounded `"could not retain"` |

**Never set a universal fixed time limit** like `"always collect for 5 minutes before rollback."` Organizations differ in SLOs, severity thresholds, retention, security requirements, and operational risk. Runbooks should define safe steps, priorities, and decision points per service class.

### 3.2. IC's Rapid Decision Checklist

When the Technical Lead proposes a restart or rollback, the IC should clarify:

- Current user impact and urgency?
- If we wait to collect, how much might impact grow; can collection run in parallel?
- What evidence is **unreproducible after the action**? Is its investigative value high or low?
- Is the collection step safe and within granted permissions?
- Who collects, who executes the action, and who verifies recovery? Is one person overloaded?
- When do we cut off collection to proceed with mitigation?
- If skipping state capture, can we log the reason and reconstruct facts from centralized backends?

A sample decision might read:

> "D12, 14:12:00 UTC — IC approves restarting two failing checkout pods. SRE captures pod status/events and metric permalinks while Gateway Lead prepares execution; skip heap dump due to risk of memory pressure and prolonged impact. Collection cutoff and restart proceed per IC order. If previous container logs are unavailable, log E09 = MISSING with reason and scope."

This is a **decision structure example**, not a substitute for real approval rules. Include approver, evidence, risks, and cutoff conditions.

## 4. Building a Minimum "Pre-Action" Evidence Package

Before any operation modifying live instances or state, assemble a compact **pre-action evidence** package sharing the same Incident ID and Action ID. It need not hold every artifact; select based on symptoms.

| Data group | What to save | Why |
| --- | --- | --- |
| **Impact** | Error rate, latency, RPS, availability, business success, backlog; scope and query | Quantifies incident prior to action |
| **Resource identity** | Service, region, namespace, pod UID, instance/node ID, container ID, image digest, version | Identifies exact affected resources |
| **Runtime state** | Ready status, restart count, termination reason, permitted process/memory/CPU/connection info | Signals lost upon restart/replacement |
| **Logs & traces** | Queries with absolute ranges, final error logs, trace IDs/spans, sampling/correlation, ingestion lag | Links symptoms to behavior |
| **Active config** | Config revision, feature flag rules/versions, safe effective values, secret ref IDs without secrets | Compares against post-rollback state |
| **Recent changes** | Commit/build/artifact/deploy IDs, flag audits, IaC/cloud changes | Context for testing hypotheses |
| **Action context** | Rationale for proposal, alternatives, risks, approval, owner, timestamps | Connects evidence to decisions |
| **Storage/provenance** | Storage path, `captured_at` UTC, collector, access control, retention | Incoming shifts can access and verify |

There is no need to copy every log line into the incident doc. Use **IDs E01/E02… and links to sources** with absolute time ranges; snapshot/export permitted subsets when retention is near expiry. When a precise source cannot be determined, mark `UNKNOWN` or `NOT_CAPTURED` with reason—never fabricate sources or numbers.

### 4.1. One-Page Quick Capture Template

~~~markdown
## Pre-action evidence — INC-20261014-073

- **Action ID:** A04
- **Proposed action:** Restart failing checkout-api pods in prod/sg
- **Decision maker / decided at UTC:** <IC, timestamp>
- **Target resources:** <pod UID(s), node/instance ID, image digest>
- **Current impact:** <scope, error rate, request count, business check>
- **Evidence captured:** E01 metric, E02 log, E03 trace, E04 pod status/events
- **Runtime/config state:** <revision/feature flag/known discrepancy>
- **Potentially lost evidence:** <thread state, container-local log, conn state>
- **Skipped collection and reason:** <skipped step, risk, approver>
- **Collection owner / captured at UTC:** <name, timestamp>
- **Where stored / access:** <permalink + restricted snapshot location>
- **Action owner / planned start:** <name, time>
- **Verification checks:** <SLI, synthetic, backlog, stable window>
- **Post-action evidence:** <E05/E06, pending>
~~~

In the template, `"planned start"` differs from actual start time. Once execution begins, update `started_at_utc`, `completed_at_utc`, and job/run ID. If edits are needed, preserve revision trails; never insert hypotheses into `"observed"` fields.

### 4.2. Time and Source Rules

- Every milestone carries full date and explicit timezone, preferring ISO 8601 UTC: `2026-10-14T14:12:00Z`.
- Separate `event_time`, `captured_at`, `recorded_at`, and `action_completed_at`.
- Preserve raw timestamps when sources display local timezones.
- Retain query, labels, time range, step, unit, and denominator; axis-less screenshots are insufficient.
- For late-arriving logs/traces, do not substitute ingestion time for event time.
- If source clocks have skew, record uncertainty bounds and offset verification evidence.
- 1-minute metric bucket charts indicate windows—do not round into an `"exact"` millisecond timestamp.

## 5. Evidence Priorities by Resource Type

| Resource about to change | Volatile data | Lower-impact sources to prioritize |
| --- | --- | --- |
| **Application/process** | Thread state, active connections, memory heap, in-memory queues, file descriptors | Central logs, metrics, traces; lightweight process stats/diagnostics if pre-prepared |
| **Container/pod** | Un-ingested container stdout, termination reason, pod UID/events, ephemeral overlay | Log backend, pod status/describe, metrics, orchestrator events |
| **Node/VM** | Local journals/diagnostics, conntrack, workload placement, temp disks | Cloud events, centralized logs, monitoring, instance metadata |
| **Deployment rollback** | Version/traffic mix, canary telemetry, current runtime config | CD audit, image digest, per-version metrics, release manifest |
| **Config/feature flag** | Effective value/rule on instances, caches, evaluated variants | Config/flag audit, version/variant metrics/logs, safe runtime state |
| **Database/cache** | Active queries, lock waits, transient connection pressure, cache keys, pending transactions | Safe DB monitoring views, metrics, slow query logs, audit/change history |
| **Queue/stream processor** | In-flight messages, offsets/lag, retry/dead-letter state, consumer group assignments | Broker metrics / read-only admin APIs, trace correlation, safe counters |
| **Network/load balancer** | Active connections, health state, backends, routing/weights, DNS cache | LB access logs, flow logs, health dashboards, config/audit revisions |
| **Managed resources / autoscaling** | Instance/target identities and state prior to recycle | Cloud activity, group scaling events, node/pod UIDs, instance metrics |

Never run an intrusive command merely because it appears in a table. For instance, taking a heap dump can pause a process, spike resource usage, and produce files holding sensitive data. On databases, certain snapshots/diagnostics can trigger heavy I/O or lock contention. **Consult runbooks, system behavior, permissions, and approvals before acting.**

### 5.1. Recognizing "No Data" vs. "No Errors"

After a restart, empty log queries may result from changed container IDs, deleted pods, un-ingested collector buffers, wrong timezones, log rotation, or retention. Never conclude `"no errors before restart"` without confirming the source covers the old resource and exact window.

With tracing, sampling may favor failing requests or drop some requests. Before saying `"all errors time out on dependency X"`, save sample size and sampling method, and cross-check against metrics and successful traces.

## 6. Kubernetes Scenario: Before Restarting or Replacing a Pod

Kubernetes routinely recreates containers/pods, meaning **a replaced object may no longer be queryable**. To investigate a pod in `CrashLoopBackOff`, `OOMKilled`, or error state, capture pod UID, container ID, image digest, status, and events before garbage collection removes them.

### 6.1. Questions to Answer

- Which specific pods are failing? Are other replicas running the same version?
- How many times has the container restarted, and what are `lastState.terminated.reason` and exit code?
- Did resources hit OOM/cgroup limits or did the process exit on its own? Are there OS error signs?
- Are current and **previous container run** logs still retrievable?
- Which `imageID`, ConfigMap/Secret references, and flag/config revisions is the pod using?
- Are node pressure, taints/evictions, readiness failures, or rollouts happening concurrently?
- After pod replacement, are requests routing to new instances and did symptoms actually decrease?

### 6.2. Illustrative Read-Only Status Commands

These examples assume granted access to the right cluster, targeting the namespace and pod **confirmed from the incident**—never broadening to the entire cluster unprompted.

~~~bash
# Read-only metadata, status, container ID, and scheduling placement.
kubectl -n <NAMESPACE> get pod <POD_NAME> -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o json

# Inspect current and previous container logs if backend still holds them.
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --timestamps --tail=200
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous --timestamps --tail=200

# Inspect events and rollout; note events can have short TTLs.
kubectl -n <NAMESPACE> get events --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT> -o wide
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT>
~~~

These are **read-only syntax examples**, not automatic production instructions. `-o json`/`describe` outputs can contain config references and sensitive values: extract needed fields, store in restricted storage, and never paste verbatim into public channels. Querying events on a busy namespace can return huge output; filter by resource UID/name and timestamp where supported.

**Key reminder:** `kubectl logs --previous` generally points to the **immediately preceding terminated container instance inside the same pod**, not an infinite history of every replaced container/pod. If a pod is deleted or restarts repeatedly, older logs may vanish. Never rely on one post-restart command to recover all diagnostics.

### 6.3. What Snapshot Fields Should Be Linked?

An E-K8S entry can include:

| Field | Content |
| --- | --- |
| `pod_uid`, `namespace`, `cluster`, `node_name` | Identifies exact resource |
| `image_tag/digest` | Confirms actual container build |
| `restart_count/last_terminated_reason` | Restart count and latest reported termination reason |
| `resource_limits/usage` | Cross-check memory/CPU, OOM, or throttling |
| `readiness/liveness_state` | Any probe failures or pending states |
| `events_ref` | Event list at capture time |
| `logs_ref/trace_ref` | Query links with absolute window and sampling |
| `captured_at_utc` | Time saved before action |
| `collection_limitations` | Pod already replaced once, previous logs unavailable… |

When OOM is suspected, an accurate finding reads `"Kubernetes status reports OOMKilled for the last container termination,"` not assuming `"memory leak from new commit."` Memory metrics, request profiles, limits, workloads, and competing hypotheses are needed for post-incident analysis.

### 6.4. Diagnostic Actions That Can Cause Harm

Tools such as `jstack`, `jmap`, heap dumps, debugger attach, packet capture, sampling profilers, or enabling verbose logging can spike CPU/memory/I/O, degrade latency, hit data permissions, or generate huge files. Never run them in production without an approved procedure, owner, and performance/security evaluation. Even lightweight read commands carry risk if queried too broadly on an overloaded system.

If the runbook already includes safe capture procedures per runtime, follow the exact versions, bounds, and targets specified; otherwise mark `NOT_CAPTURED` and request a post-incident improvement rather than testing unvetted commands mid-outage.

## 7. Rollback Scenario: Capturing "Before," "During," and "After"

Rollback changes the running code, yet does not always restore **configuration, data, or infrastructure** to the prior state. Without evidence across all three phases, the team can misjudge rollback effectiveness.

### 7.1. Before Rollback

- Record release/deployment ID, source SHA, artifact/image digest, versions across instance groups, cohorts, and traffic split.
- Record **effective config revision**, feature flag rules, and relevant dependency endpoints; never dump secrets.
- Capture identical metric/trace/log queries by version/cohort to see which build exhibits symptoms.
- Check whether database migrations, schemas, and data formats are backward-compatible.
- Record decision ID, approver, owner, risks, stop triggers, and contingency if rollback proves ineffective.

### 7.2. During Rollback

| Milestone | Meaning |
| --- | --- |
| `decision_at_utc` | IC or authorized role locks in rollback |
| `action_started_at_utc` | Job/operation actually starts |
| `rollout_transition_at_utc` | Traffic begins shifting between versions, if observable |
| `action_completed_at_utc` | Deployment tool reports complete |
| `runtime_verified_at_utc` | Actual containers/versions/traffic verified |
| `service_verified_at_utc` | SLIs, synthetics, backlog, and stability criteria met |

These milestones **must never be collapsed** into `"rolled back at 14:18."` If a CD job succeeds yet one region hasn't converged, record the exact verified scope rather than stating all of production runs the old version.

### 7.3. After Rollback

Compare **identical scope and measurement methods**:

- HTTP 5xx or business error rate, with numerator/denominator and actual traffic.
- p95/p99 latency where relevant, not just request success.
- End-to-end synthetics and valid verification transactions.
- Queues/consumer lag, retries, dead-letter queues, and transactions needing reconciliation.
- Breakdown by region/route/version, especially if traffic was rerouted.
- Stability duration per SLO/runbook, never an arbitrary universal number.

**Rollback completed while 5xx stays high** is strong evidence weakening `"only the new build caused errors."` **Rollback completed and 5xx drops** is a correlation worth investigating; concurrent shifts such as autoscaling, dependency recovery, or falling traffic could still be involved.

### 7.4. Code Rollback Is Not Full-System Rollback

With backward-incompatible schema migrations, reverting to an old binary can break the service worse. With externalized config/flags, an old binary may still read the new config. For operations that already wrote data, redeploying an old version **does not undo processed transactions**. Therefore, the Technical Lead must validate the measure against live system state before the IC approves.

## 8. Replacing VMs, Nodes, or Managed Resources

Replacing instances, recreating node pools, shifting regions, failing over, or autoscaling replacements can wipe temporary filesystems, local events, and runtime identifiers. When the platform auto-heals, the capture window can be brief.

### 8.1. Prioritize Identifiers That Outlive Instances

| Category | What to record before replacement |
| --- | --- |
| Cloud resource | Instance/resource ID, region/zone, image/template version, launch time, group ID |
| Orchestrator | Node name/UID, pod UIDs, workloads, container IDs, placement |
| Replacement trigger | Health check, scaling event, termination reason, automation run/audit event |
| Local symptoms | CPU/memory/disk/network pressure, errors, connection metrics, local log ref |
| Configuration | Effective instance/user-data revision, safe network/security policy refs |
| Routing | LB target health, connection/drain state, ingress/service mesh traffic |
| Dependencies | How node/VM connects to storage, queues, databases, or caches |
| Ownership | Actor/automation triggering change, approver if any, and verification owner |

For example, an autoscaling group spins up a new node because the old node failed health checks. Once the old node vanishes, `"all nodes healthy now"` does not explain **why the prior node failed**. Retain health-check history, scaling activity, instance metrics, pressure/eviction events, and node image version if available.

### 8.2. When Resources Vanish Before Capture

You cannot force every platform to freeze failing resources. Instead:

1. Record identifiers and event times available from the control plane.
2. Query centralized logs/metrics/traces by ID and absolute window.
3. Inspect cloud audit logs, autoscaling activity, and health-check history.
4. Log `MISSING_VOLATILE_STATE` for lost local data, along with reason and impact on conclusions.
5. Create postmortem improvements: pre-termination log forwarding, valid lifecycle hooks, proper retention, or resource-replacement telemetry.

Never alter autoscaling policies, disable auto-healing, or keep unhealthy nodes alive indefinitely just to rescue evidence if doing so increases availability risk or violates runbooks. Any intervention in self-healing requires separate evaluation and approval.

## 9. Database, Cache, Queue, and In-Flight Transaction State

Restarting a service or replacing nodes affects more than that service alone. It also impacts **in-flight transactions, database connections, consumer offsets, retries, and pending data**. In high-consistency systems like payments or orders, recording business-state evidence matters just as much as metric snapshots.

### 9.1. Databases and Connection Pools

Questions to verify before resetting connections or restarting related components:

- How many connections are active/idle/waiting per reliable metrics?
- Are pool wait times, timeouts, and pool errors rising?
- Are long-running transactions, lock waits, or deadlocks recorded by the engine?
- Which schema migrations/config changes recently took effect?
- Will restarting the app fail or trigger retries on in-flight transactional requests?
- Do monitoring sources cover the exact time range/buckets and target instances?

Obtain these via **approved monitoring views, dashboards, or read-only diagnostics**. Never run full table dumps, broad locking queries, unbounded selects, or DB resets solely to gather evidence. Some engines support lightweight active-session views; cost and sensitivity must be evaluated per real system.

### 9.2. Caches and In-Memory State

If a restart empties caches, errors caused by **cache stampedes, abnormal TTLs, key distribution, or memory evictions** may vanish temporarily, misleading the team into thinking the problem is permanently fixed. Save:

| Evidence | What to know |
| --- | --- |
| Cache hit/miss ratio | Pre/post restart, with traffic and scope by namespace/route |
| Evictions/expirations | Counts, key patterns or namespaces via safe telemetry |
| Memory/connection state | Usage, connection pool, errors; never export sensitive raw keys/values |
| Request fallback | Did DB/dependency queries spike on misses? |
| Configuration | TTL, max memory, eviction policy, client timeout revision |
| Warm-up timing | When did the cache warm up again, and did latency stay normal? |

Never dump full cache contents into documents, as entries may contain PII, tokens, sessions, or sensitive business data. When sample inspection is needed, follow restricted, masked, and approved workflows.

### 9.3. Queues and Stream Processors

A consumer restart can alter **consumer group assignments**, discard in-memory in-flight state, trigger retries, or cause messages to be reprocessed depending on system semantics.

Before acting, if sources are available and safe, capture:

- Queue depth/backlog, consumer lag, throughput, error/retry/dead-letter counts.
- Consumer group ID, partition assignments, last committed offset, and commit status where permitted.
- In-flight message counts observed via metrics; do not assume exact counts.
- Heartbeat/rebalance times, consumer version, and config.
- Retry rules, idempotency, transaction semantics, and action stop triggers.

A committed offset does not guarantee downstream business side effects succeeded, because semantics depend on the broker and application transaction design. **Never declare "zero data loss" solely from consumer lag = 0.** Verify business outcomes and reconcile after recovery.

## 10. Operational Workflow Before and After Execution

To keep the whole room from waiting on one person running diagnostic commands, preservation should have **clear role assignments and decision deadlines**.

### 10.1. Practical RACI in Incident Command

| Role | Primary responsibility |
| --- | --- |
| **Incident Commander (IC)** | Prioritizes recovery, decides whether/how long to spend collecting, approves within authority, sets cutoff points |
| **Scribe** | Records E/D/A IDs, `captured_at` UTC, collectors, sources, missing items, and correction history |
| **Technical Lead** | Identifies facts that discriminate hypotheses; flags collection risks and rollback conditions |
| **Resource/Service Owner** | Confirms exact instance/namespace/version, guides safe state capture, and coordinates execution |
| **Action Owner** | Runs restart/rollback/replacement strictly within approved scope; logs job/times/outcomes without silently changing extra things |
| **Verification Owner** | Measures post-action service state, verifies synthetic/business flows, backlog, and stability window |
| **Communications Lead** | Uses IC-confirmed facts for updates; never presents hypotheses as root cause |
| **Security/Privacy/Forensics Owner as needed** | Sets special preservation requirements, access controls, redaction, retention, and dedicated response paths |

Roles can overlap in small incidents, yet each task needs **one single-point owner**. Clear delegation beats a long dump checklist nobody owns.

### 10.2. Six-Step Workflow

~~~mermaid
flowchart TD
    A["IC assesses impact and mitigation option"] --> B["TL identifies volatile evidence and safety level"]
    B --> C{"Fast, valid capture without blocking recovery?"}
    C -- "Yes" --> D["Owner captures/snapshots with scope, UTC, Evidence ID"]
    C -- "No" --> E["IC decides to skip or use centralized sources"]
    D --> F["IC locks/maintains decision to execute action"]
    E --> F
    F --> G["Action Owner executes, logs start/complete and Change ID"]
    G --> H["Verification Owner checks SLI, synthetics, business, backlog"]
    H --> I{"Impact reduced and stable?"}
    I -- "No" --> J["Log outcome, evaluate another decision"]
    J --> B
    I -- "Yes" --> K["IC confirms status, Scribe hands off evidence"]
~~~

**Step 1 — State the problem and measure.** "Checkout 5xx rising in sg; proposing restart of locked pods"; never write "restart will fix it" as fact.

**Step 2 — Select volatile data.** E.g., pod status/events, previous container logs, memory/connection metrics, runtime config; check which fields already sit in centralized backends.

**Step 3 — Make the collection decision.** Owner records steps taken and steps skipped due to risk. IC locks when to proceed with mitigation. In urgent scenarios, collect in parallel or mark `"not captured"` instead of delaying.

**Step 4 — Execute within scope.** Only the assigned Action Owner executes; log exact resource ID/UID, version, region, and job ID. Never confuse restarting a pod with rolling out the entire service.

**Step 5 — Measure outcomes.** Identical pre/post query and scope, including request count, end-to-end synthetics, queue/backlog, latency, and other regions' status if traffic shifted.

**Step 6 — Hand off.** Scribe verifies link permissions, timestamps, sources nearing retention expiry, gaps, decisions, and postmortem follow-ups.

### 10.3. Compact Action Table for Shift Handoffs

| Action | Before executing | Collection owner | Execution owner | Checkpoint |
| --- | --- | --- | --- | --- |
| A01 restart failing pods | E01 metric, E02 pod status/events, E03 recent logs | SRE | Service Owner | Runtime config, 5xx, synthetics post-restart |
| A02 rollback image | E04 digest/traffic split, E05 per-version logs/traces | Technical Lead | Deployment Owner | Live pod `imageID`, SLIs, and backlog |
| A03 replace unhealthy node | E06 node/pod IDs, pressure metrics, health events | Infra SRE | Platform Owner/automation | Ready capacity, routing, user errors |
| A04 revert flag | E07 rule revision, actual variant, traffic cohorts | Feature Owner | Feature Owner | Variant returned to target value, SLIs by cohort |

This table is a **template**, not an approved order. Executors act only after the decision log confirms authority, scope, and conditions.

## 11. Storing Evidence with Provenance, Access Controls, and Retention

Evidence helps only if authorized people can **review the exact content and know how it was obtained**. A timestamp-less log copy or filter-less screenshot does not make trustworthy evidence.

### 11.1. Evidence Manifest for a Snapshot

~~~yaml
incident_id: INC-20261014-073
evidence_id: E04
type: PRE_RESTART_POD_STATE
source:
  system: "Kubernetes control plane and monitoring backend"
  cluster: prod-sg
  namespace: checkout
  pod_name: checkout-api-abc123
  pod_uid: "uid-example-not-real"
event_window_utc:
  from: "2026-10-14T14:02:00Z"
  to: "2026-10-14T14:13:00Z"
captured_at_utc: "2026-10-14T14:13:20Z"
recorded_at_utc: "2026-10-14T14:13:40Z"
observation:
  reason: "Container last termination reason OOMKilled"
  restart_count: 3
  runtime_image_digest: "sha256:illustrative-not-valid"
  related_metric_ref: E01
  related_log_ref: E02
  raw_snapshot_ref: "RESTRICTED_EVIDENCE_LOCATION"
status: CONFIRMED_IN_SOURCE
limitations:
  - "Pod status does not prove a memory leak on its own"
  - "Previous container logs may be missing due to rotation/GC"
collection_owner_role: On-call SRE
related:
  decision_id: D12
  action_id: A04
data_sensitivity: INTERNAL_RESTRICTED
~~~

Fields and IDs are **illustrative**; never use fake digests or UIDs to represent real systems. In production, record exact values verified from sources.

### 11.2. Ensuring Re-Verifiability

An evidence item should contain:

- ID and description: E01 `"5xx pre-restart"` or E02 `"pod events"`.
- Specific source, query/command, filters, resource UID, UTC window.
- Export/snapshot and `captured_at`, owner, sampling method.
- Resolution, event vs. ingestion time, source limits.
- Who verified, when, and with what evidence.
- Links to decisions, actions, hypotheses, and post-action evidence.

If only a snapshot survives due to retention, never claim the original query can be re-run as-is. Write `"evidence captured at X, primary source may have passed TTL."` If a snapshot was redacted, describe the transformation and where the raw copy (if permitted) resides.

### 11.3. Sensitivity of Crash Dumps and Logs

Heap dumps, core dumps, thread snapshots, environment dumps, packet captures, database diagnostics, and trace attributes **can contain PII, credentials, session tokens, or sensitive business information**. Rules:

1. Never share raw dumps in broad-access chat channels.
2. Review the list of fields to collect; prefer less sensitive metrics and metadata when sufficient for investigation.
3. Store in repositories with proper permissions and audit trails if required by policy.
4. Follow retention and secure-deletion procedures; never extend personal data retention arbitrarily.
5. If handing over to security/forensics, follow dedicated channels and processes—never claim complete `"chain of custody"` solely because a file has a checksum.

Hashes/checksums or versioning help verify whether a file changed after export; they **do not prove** collection time or method on their own, nor replace access controls and evidence governance.

### 11.4. When an Old Entry Must Be Corrected

Suppose E04 initially recorded that a pod exited due to OOM, and later verification showed `lastState` came only from the latest restart while the initial failure phase was eviction from node pressure. Add a `CORRECTION` with timestamp, verifier, and new evidence. Never silently erase the old assessment, since the IC may have made decisions based on it.

## 12. End-to-End Scenario: Checkout Errors, Pod Replacement, and Rollback

The following scenario is **hypothetical for learning**, not a real incident. On 2026-10-14, `checkout-api` in Singapore sees rising errors after deploying new image `v4.8.2`. Three pods show memory pressure; the autoscaler is preparing to replace an unhealthy node. The IC must choose between **lengthy diagnostic capture**, **immediate pod restarts**, and **version rollback**.

### 12.1. Initial Progression

| Event time UTC | Event | Evidence | What remains unconcluded |
| --- | --- | --- | --- |
| 14:00 | CD records image v4.8.2 released to prod/sg | E01: deploy ID, artifact digest, runtime rollout | Does not prove image caused errors |
| 14:03–14:04 | Checkout 5xx metric climbs, several pods near memory limit | E02: per-pod metrics/queries, request volume, time range | Is memory pressure the sole cause? |
| 14:04 | 5xx alert fires | E03: alert rule/trigger time | Exact impact start time |
| 14:07 | On-call confirms errors and alerts IC | T01: acknowledgement | Full affected user scope |
| 14:08 | IC declares provisional SEV-2, assigns Scribe/TL | D01 | Severity based on impact, not cause |
| 14:10 | Platform reports node N7 failing health checks, queued for recycle | E04: node ID, cloud/scaling event | Is node N7 cause or consequence? |
| 14:11 | Technical Lead proposes capturing pod state/events/central logs and rolling back; advises against immediate heap dump | Proposal P01 | Not yet an approved decision |

The IC assesses that most facts can be preserved **via centralized logs/metrics and fast read commands**. Heap dumps on memory-pressured pods should not run without assessing crash and heavy I/O risks. Rollback and node replacement could erase current state, so the Scribe creates a `"pre-action evidence"` table.

### 12.2. Bounded Collection Decision

**D02, 14:12 UTC — example:** IC approves rollback to v4.8.1 while allowing On-call SRE to rapidly capture failing pod status/events as Deployment Owner prepares execution. Do not delay rollback for heap dumps or packet captures. If platform replaces node N7 before full capture, retain cloud audit/scaling events and mark local state lost.

Owners:

| Task | Owner | Deliverable to save |
| --- | --- | --- |
| Measure baseline/pre-action impact | On-call SRE | E02: 5xx, p95, RPS, per-pod memory with absolute UTC |
| Capture pre-replace pod state | Platform SME | E05: pod UID, container ID, `imageID`, restart count, termination reason/events |
| Save representative logs/traces | Technical Lead | E06: log query, 3 failed traces and 2 successful traces with sampling |
| Check config and release | Deployment Owner | E07: image digest, rollout scope, effective config version |
| Execute rollback | Deployment Owner | A01: job ID, started/completed, runtime digest |
| Verify outcome | Verification Owner | E08/E09: SLIs, synthetic checkout, backlog |
| Log and coordinate | Scribe/IC | D02, Txx, evidence gaps, status updates |

**Note:** Trace counts in the example illustrate diverse sampling; real incidents choose based on failure characteristics. Never claim 5 traces represent all requests.

### 12.3. Before and During Rollback

| UTC time | Milestone | Evidence status |
| --- | --- | --- |
| 14:12:00 | IC conditionally approves plan | D02 |
| 14:12:45 | SRE saves E02 permalink and metric snapshot | Includes query, time range, and denominator |
| 14:13:20 | Platform SME captures pod status/events for two surviving pods | E05; third pod already replaced |
| 14:13:50 | Technical Lead logs E06 link to centralized logs/traces | Includes sampling note |
| 14:14:00 | Deployment Owner starts rollback | A01 |
| 14:16:30 | CD job reports complete | E07; does not auto-confirm runtime convergence |
| 14:18:00 | Verifies actual workload by image digest and traffic | E08; version state confirmed in scope |
| 14:19:00 | 5xx metric not yet back to baseline | E09; recovery not declared |

Local state from the third pod replaced prior to 14:13:20 must be marked **local state uncaptured**, never extrapolated from the two surviving pods. Cloud audits and per-pod metrics offer context, yet cannot fully reconstruct lost thread/connection state.

### 12.4. After Rollback and Recovery Verification

Suppose in the simulation, 5xx begins falling at 14:23, while retry queues remain elevated due to backlog. The Technical Lead notes impact may be mitigating, **not yet clear of business fallout**. By 14:35, error/latency metrics meet runbook thresholds, synthetic checkout passes, queues stabilize, and Payments SME checked in-flight transactions. IC moves to `MONITORING`; only after the internal stability window does IC confirm `RESOLVED`. Never apply a universal window length to every service.

### 12.5. What Can Be Concluded from the Evidence?

In the example:

- E02 confirms memory pressure and elevated 5xx occurred in the same window across several pods.
- E05 may show containers hit `OOMKilled` or increased restart counts, yet **does not prove root cause**.
- E07/E08 confirm rollback and runtime version, without proving the old version fixed every symptom.
- E09 and synthetics show mitigation effectiveness within monitored scope.
- Missing local state from the third pod limits cluster-wide mechanism claims.

Postmortem follow-up can compare memory profiles in test environments, load levels, object lifecycles, dependencies, memory limits, kernel/node pressure, or config changes. A bounded collection decision during an emergency **can still be the right choice**, even if not every piece of evidence survived.

## 13. Communications and Postmortems When Evidence Gaps Exist

### 13.1. Progress Updates Independent of Root Cause

Illustrative internal update:

> "14:19 UTC — Checkout in Singapore region is impacted by elevated error rates. Team completed the approved rollback; target runtime version verified, though error rates have not yet met recovery criteria and queued transactions are under assessment. Several pods/nodes were replaced by the platform during response, so local state for those instances is incomplete; centralized logs and metrics remain preserved for investigation. Root cause unconfirmed; next update per IC schedule."

Customer communications typically need only impact, handling status, update cadence, and verified recovery confirmations. Do not publish details on heap dumps, topology, or sensitive data unless necessary and approved.

### 13.2. Blameless Postmortems Despite Lost Data

A good postmortem does not ask `"why didn't on-call capture everything?"` to assign blame. It asks:

- Was preservation safely feasible given the severity and time constraints?
- Why didn't centralized logs/traces capture critical milestones?
- Did runbooks lack pre-approved lightweight diagnostics?
- Did container rotation/termination drop `--previous` logs before collector ingestion?
- Why was there no alert on node replacements or why was event retention too short?
- Was the evidence package tagged with Incident ID and permissions usable by the next shift?
- If capture risked resource overhead, could cheaper sampling/diagnostics be used?
- Were restart/rollback decisions judged against **information available at decision time**, rather than hindsight outcomes?

Findings should turn into concrete action items with owners, priorities, and acceptance criteria—such as adding correlation IDs/version labels to logs/traces, preserving termination events within proper retention bounds, building pre/post dashboards, training on safe snapshots, drilling risky rollouts, and documenting `"skip expensive diagnostics"` triggers.

### 13.3. When Preservation Demands Exceed Normal Incidents

If an incident shows signs of intrusion, fraud, data leak, or legal investigation requirements, collection criteria can differ from availability response. **Never apply `"just restart fast"`** when instructions from a Security Incident Commander or forensics team are active. Escalate to proper roles, obey access controls, and follow dedicated preservation procedures. This lesson does not replace specialized legal or digital forensics protocols.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Restarting immediately, then looking for old logs | Loses process data, pod logs, events | Set up centralized sources and quick runbook snapshots |
| Holding unhealthy nodes too long just for heap dumps | Prolongs outage, risks data issues | IC balances impact and cuts off collection when needed |
| Treating `kubectl logs --previous` as infinite history | Misses logs from deleted pods or multiple restarts | Forward logs centrally and document retention/limits |
| Running `kubectl get pods` only after replacement | Loses old UID, node, `imageID`, or restart reason | Capture IDs and status prior to replacement if feasible |
| Dumping raw env/heap into chat | Leaks secrets, PII, or transaction info | Safe snapshots, redaction, restricted storage |
| Capturing `"Last 15 minutes"` dashboards | Links shift as time passes | Lock absolute time range, query, scope, and `captured_at` |
| Omitting sample counts | Near-zero error rate from zero traffic misread as healthy | Record numerator, denominator, RPS, and business success |
| Calling rollback job success `"recovered"` | Closes incident prematurely | Verify live version, SLIs, synthetics, and backlog |
| Collapsing decided/started/completed into one timestamp | Broken timeline, hard to audit decisions | Separate UTC fields per milestone |
| Keeping only the worst failing trace | Generalizes one request mechanism to whole system | Sample failed/successful traces, note sampling |
| Ignoring automated autoscaling restarts | Unaware nodes/pods were replaced before investigation | Link autoscaler/health events and IDs |
| Failing to record config/flag state | Code rollback does not reproduce/explain error | Log effective revision and actual flag variant |
| Deleting evidence weakening a hypothesis | Postmortem tells a one-sided story | Keep refuting observations and corrections |
| Saving snapshots in personal folders without access | Next shift cannot open them | Approved storage, access check, and ownership |
| Reading `"no logs"` as `"no errors"` | Misses ingestion lag or instrumentation gaps | Check collectors, timestamps, and alternate sources |
| Blaming developer for OOM automatically | Blames individual, ignores system limits | Investigate memory, limits, traffic, and contributing factors |

## 15. Hands-On Exercise: Choosing Evidence Before a Restart

### 15.1. Prompt

During an `auth-api` incident on 2026-10-14, sources provide the following hypothetical facts:

~~~text
09:00 UTC | Release job: auth-api v3.4.1 rolled out to prod/sg.
09:03 UTC | Monitoring: 5xx /login increased, p95 latency increased.
09:05 UTC | Alert: auth failure rule triggered.
09:07 UTC | Platform: pod auth-abc container restart_count=4,
          last termination reason=OOMKilled; in CrashLoopBackOff.
09:08 UTC | SRE: Kubernetes events show one node under MemoryPressure.
09:09 UTC | IC: declared SEV-2, assigned TL to investigate and Scribe to log.
09:11 UTC | Auth Owner: proposed deleting failing pod to recreate it.
09:12 UTC | Platform: autoscaler scheduled to replace unhealthy node.
09:13 UTC | SRE: saved metric dashboard, but link is set to Last 15m.
09:14 UTC | Technical Lead: unclear if issue is image, node, or config.
~~~

Assume internal policy permits read-only commands but has not approved heap dumps, freezing nodes, or interfering with the autoscaler. Complete the tasks below.

### 15.2. Tasks

1. **Prioritize evidence:** Pick at least six high-value, volatile artifacts covering logs, pod status/events, runtime version, node identity, metrics, and traces.
2. **Timing decision:** If users continue failing and the node is about to be replaced, propose parallel capture or reasons to skip; do not delay indefinitely.
3. **Write decision log:** Draft D01 (unapproved in prompt), including needed IC approval, pod delete/recreate scope, executor, risks, and verification checks.
4. **Fix evidence:** Convert the `"Last 15m"` link into a record with absolute UTC range, query/filters, `captured_at`, numerator/denominator, and note missing fields.
5. **Test hypotheses:** Give two checks to distinguish a memory leak in image v3.4.1 from node memory pressure.
6. **Handoff:** Record what cannot be recovered if the autoscaler already replaced the node, and who owns post-incident improvements.

### 15.3. Suggested Answer Key

**Evidence priority table:**

| Evidence ID | Source | Reason to save before action | Owner |
| --- | --- | --- | --- |
| E01 | 5xx/p95/RPS metrics, per-pod/node memory | Baseline and pre-restart impact level | SRE |
| E02 | Pod UID/status, `imageID`, restart count, OOMKilled | Pod will be replaced; termination state may disappear | Platform SME |
| E03 | Pod/node events in namespace | Short TTL, supports checking memory pressure/eviction | Platform SME |
| E04 | Current central logs and previous container logs if available | Preserves errors/exceptions by timestamp and old resource ID | Auth SME |
| E05 | Failed/successful traces by route/version | Compares timeout/error paths, sampling | Technical Lead |
| E06 | Deploy release/commit/digest and config revision | Separates code, config, and node changes | Auth Owner |
| E07 | Node ID/health/auto-replace event | Old node trail, auto-heal timestamp | Infra SRE |
| E08 | Synthetic login and queue/session state | Checks post-action user impact | Verification Owner |

If time is tight, Scribe captures at least E01/E02/E03/E06 from available sources while owners collect in parallel. If the platform replaces the node first, save E07 from cloud audits, E03 from event stores if still intact, and mark `NOT_CAPTURED_LOCAL_NODE_STATE` for unrecoverable data. **Never write that all evidence was captured.**

**Proposed Decision D01:**

> "IC considers letting Auth Owner recreate pod `auth-abc` in prod/sg after Platform SME records pod UID/status and SRE secures metric/source links. Technical Lead warns memory state may be lost; heap dump not approved. Goal: reduce `/login` 5xx without breaking sessions. Verification Owner checks new pod version/config, 5xx/latency/RPS, synthetic login, and session anomalies. If errors persist or spread to other regions, notify IC to pivot. Status: PROPOSED, **not yet approved in prompt facts**."

**Fixing dashboard link:** Because the prompt states only that a screenshot was taken at 09:13, without URL, query, or exact backend `"Last 15m"` bounds, create a provisional entry:

~~~yaml
evidence_id: E01
status: PROVISIONAL
source_type: METRIC_DASHBOARD
service: auth-api
route: /login
region: sg
captured_at_utc: "2026-10-14T09:13:00Z"
event_window_utc: UNKNOWN_UNTIL_ABSOLUTE_RANGE_VERIFIED
query: REQUIRED_FROM_DASHBOARD
numerator: UNKNOWN
denominator: UNKNOWN
unit: UNKNOWN_UNTIL_QUERY_VERIFIED
source_link: REQUIRED_ABSOLUTE_RANGE_PERMALINK
owner_role: On-call SRE
limitations:
  - "Last 15m link is not reproducible over time"
  - "Missing request count and metric formula"
~~~

Do not guess `"08:58 - 09:13"` when the tool could compute time from image capture, backend clock, or another timezone; verify filters and absolute range before promoting evidence to confirmed.

**Distinguishing causes:** If the image has a memory consumption bug, pods running the same image on other nodes (under comparable load) may show similar memory growth; conversely, if the node suffers memory pressure, multiple other workloads on that node may be affected. Compare memory by pod, node, version, resource limits, active traffic, and OOM events; these metrics increase confidence without proving root cause from one chart alone.

### 15.4. Self-Assessment Criteria

The solution meets standards when it:

- Identifies **volatile** pod/node states and prioritizes by impact.
- Knows which lightweight read commands to run and which techniques need approval.
- Never conflates decision, execution, and recovery.
- Retains UTC timestamps, source, `captured_at`, owner, scope, and missing-data gaps.
- Never concludes OOM = memory leak from new release automatically.
- Requires recovery evidence from both metrics **and** user journeys.
- Includes improvement plans for lost evidence without blaming individuals.

## 16. Sample Runbook and End-of-Lesson Checklist

### 16.1. "Preserve Before Mutate" Runbook Template

~~~markdown
## Preserve-before-mutate — <Incident ID>

### A. Impact-reduction decision
- Symptom/scope/severity: ...
- Proposed action: restart / rollback / replace / failover
- Decision maker & timestamp UTC: ...
- Action owner: ...
- Impact of waiting; stop time/trigger for collection: ...

### B. Prioritized volatile evidence
- E01 Metrics: permalink, absolute UTC range, query, units, RPS
- E02 Resource identity/status: pod UID / instance ID / image digest
- E03 Events/logs/traces: source, timestamp, sampling, retention
- E04 Runtime config/flag/changes: effective revision, audit refs
- Uncapturable or skipped evidence: ... / reason: ...

### C. Safety and permissions
- Which commands/diagnostics are pre-approved and permitted? ...
- Any secrets/PII or core/heap dumps? Which restricted repository? ...
- Contingency if collection spikes errors or prolongs outage: ...

### D. Execution
- Action ID/job ID: ...
- Started at UTC / completed at UTC: ...
- Target scope and instance IDs: ...
- When was runtime state verified? ...

### E. Verification
- Pre/post SLI/error/latency/RPS with identical query: ...
- Synthetic/business flow: ...
- Retry/queue/backlog/data integrity: ...
- Stability window and confirming owner: ...
- Next decision or incident status: ...

### F. Handoff
- Manifest + permissioned evidence links: ...
- Evidence gaps and conclusion limits: ...
- Incoming responder, timestamp, and next update: ...
- Postmortem action items for telemetry/runbook: ...
~~~

This template specifies **what to evaluate**, not that every action requires heap dumps, forensic snapshots, or platform overrides. Real runbooks must be tested in drills against organizational tooling and permissions.

### 16.2. Pre-Action Checklist

- **Scope:** Confirmed exact service, region, namespace, pod UID, instance ID, and version?
- **Impact:** Captured current metrics, baseline, errors/latency, RPS, and business signals?
- **Volatile facts:** Captured relevant pod status/events, logs/traces, runtime state/config, connection/queue/DB state?
- **Feasibility:** Can evidence be gathered fast, safely, and in parallel? If not, is skip reason logged?
- **Authority:** Have IC/service owner and specialist roles approved actions/diagnostics within scope?
- **Security:** Avoided dumping secrets/PII, restricted access, and set retention?
- **Timestamps:** Event, captured, recorded, decision, start/complete recorded in UTC and separated?
- **Linkage:** Evidence IDs, Action IDs, Decision IDs, and change/deploy jobs aligned?
- **Recovery:** Assigned verifier for SLIs, synthetics, backlog, and stability window—not just job success?
- **Postmortem:** Preserved refuting facts, gaps, and telemetry/runbook improvements for next time?

**Remember:** preserving evidence before restart, rollback, or resource replacement **does not mean collecting everything at any cost**. It is the disciplined selection of diagnostic facts at risk of disappearing, performed within safe approved bounds while prioritizing reducing user impact. Records with sources, UTC timestamps, owners, limitations, and pre/post results let Incident Command coordinate clearly, confirm recovery with proof, communicate accurately, and learn blamelessly through postmortems, runbook upgrades, and drills.
