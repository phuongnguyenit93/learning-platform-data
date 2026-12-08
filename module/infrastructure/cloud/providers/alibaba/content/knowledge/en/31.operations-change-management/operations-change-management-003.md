# Maintenance Scheduling and Change Impact Assessment

## 1. Context and learning objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud across accounts/RAM, VPC, ECS, OSS, RDS, containers, serverless, networking, events, and monitoring. Infrastructure may run stably today yet require changes tomorrow: upgrading an RDS version, updating ACK nodes, patching ECS operating systems, modifying Security Groups, adjusting ALB, editing OSS configs, or deploying a new Spring Boot release.

A change can succeed at the API layer yet fail at the service layer. For instance, an RDS switchover completes, but the application's connection pool fails to reconnect; an ACK node is replaced, yet Pods lack enough processing capacity; a new Security Group is applied, blocking the path from application to database. Therefore, **maintenance scheduling** must be paired with **change impact assessment**, supported by before/after evidence and contingency plans.

After this lesson, learners can:

- Distinguish **Alibaba Cloud-initiated maintenance**, **proactive team-initiated changes**, and **emergency changes**.
- Scope blast radius across account, region, zone, service, workload, data paths, and business flows.
- Assess risk using likelihood, impact, evidence confidence, and recoverability; interpret SLO/SLI and RTO/RPO metrics.
- Select a maintenance window grounded in real traffic, business calendars, timezones, cloud event schedules, and change conflicts.
- Produce a **change record**, **go/no-go** checklist, runbook, stop thresholds, rollback/forward-fix plan, notifications, and post-verification.
- Apply information from ECS system events, RDS maintenance, ACK node pools, CloudMonitor Event Center, ActionTrail, ROS change sets, and OOS.
- Turn a concrete change into an approved plan with measurable outcomes and stored audit evidence.

This is a practical guide to change management, not a guarantee that every operation achieves **zero downtime**. Feature availability and impact depend on the specific product, edition, region, version, and live configuration.

## 2. Classifying changes before picking a time slot

### 2.1. Planned changes, cloud maintenance, and emergency changes

| Category | Initiator | Alibaba Cloud examples | Coordination approach |
| --- | --- | --- | --- |
| **Standard change** | Operations team following pre-approved patterns | Scaling stateless replicas within approved bounds | Standardized runbook, automated pre-checks, and logging |
| **Normal / planned change** | App team, SRE, DBA, or platform | Upgrading ACK version, editing RAM policy, scaling RDS spec, changing routing | Impact assessment, scheduling, approval, and dedicated monitoring |
| **Provider scheduled maintenance** | Alibaba Cloud | ECS system maintenance, RDS host migration/minor version upgrade | Read notice, assess live impact, reschedule if supported by service |
| **Emergency change** | Incident responders or provider facing urgent risk | Revoking leaked AccessKey, blocking dangerous exposure, patching critical vulnerability | Emergency authority and comms; full logging and post-change review |

Do not assume every "scheduled" notice can be postponed indefinitely. For example, RDS classifies certain events as **S0 (urgent)** and **S1 (scheduled)**; notice lead times and switchover rescheduling options differ. When facing urgent risk, coordinate around mandatory deadlines and impact-reduction steps rather than assuming you can wait for the next maintenance window.

### 2.2. A small cloud change can be a major application change

For instance, removing one Security Group rule looks minor because it edits only a few lines of configuration. Yet if that rule allows ACK Pods/ECS to reach RDS, the real impact is a **broken payment flow**. Conversely, expanding disk storage properly can have near-zero impact on the application in specific configurations.

Assess impact based on **business flows and dependencies**, not the number of CLI/API calls. A control-plane change may finish in seconds, while data or services take far longer to converge, restart, sync, or warm up.

## 3. Mapping blast radius

### 3.1. Start with identifiers and resource scope

Every change record requires at minimum:

| Field | Required details | Example |
| --- | --- | --- |
| Change ID | Unique ID linked to ticket, commit, and runbook | `CHG-2026-1205-RDS` |
| Proposer / owner | Responsible team and individual accountable for outcomes | Platform + DBA |
| Account/region | Verified account ID and exact region | Approved lab/prod account, `ap-southeast-1` |
| Resource IDs | Exact ID list with owners and tags | RDS instance ID, ACK cluster ID, ALB ID |
| Business scope | Impacted user journeys | Login, checkout, event ingestion, invoice download |
| Dependencies | Components calling and called by the resource | API → RDS; ACK → ALB; worker → OSS |
| Execution method | Console, ROS, Terraform, CLI, OOS, pipeline | Reviewed ROS change set |
| Execution window | Local time + offset + UTC | `2026-12-05 00:30 ICT (+07)` / `2026-12-04T17:30:00Z` |
| Baseline | Pre-change SLIs and current versions/configs | p95 latency, error rate, connection pools, replicas |
| Recovery | Rollback/forward-fix, required backups, stop conditions | Config revert, image restore, failover |

In multi-account environments, a role authorized to read target resources might still lack permissions to inspect all dependencies. Explicitly flag **unverified gaps**, because an incomplete map artificially lowers perceived risk scores.

### 3.2. Diagram critical boundaries and flows

Suppose a Spring Boot e-commerce system runs on ACK; ALB handles HTTP/HTTPS; RDS stores orders; OSS stores invoices; workers process events:

~~~mermaid
flowchart LR
  U["Buyers / partners"]
  ALB["ALB / WAF"]
  API["ACK<br/>Spring Boot API"]
  RDS[("RDS MySQL<br/>orders")]
  OSS[("OSS<br/>invoices")]
  EV["Event / Queue"]
  WORK["ACK worker / Function Compute"]
  OBS["CloudMonitor + SLS"]
  U -->|"HTTPS"| ALB
  ALB -->|"route"| API
  API -->|"SQL / connection pool"| RDS
  API -->|"Object API"| OSS
  API -->|"publish events"| EV
  EV --> WORK
  WORK -->|"process / write"| RDS
  API -.->|"metrics, logs, traces"| OBS
  WORK -.->|"metrics, logs"| OBS
  RDS -.->|"maintenance events"| OBS
~~~

An **RDS switchover** can hit both APIs and workers simultaneously; an **ACK node rotation** can affect APIs, workers, and ingress paths depending on Pod placement. Document both client-side and server-side dependencies, replica counts, zone distribution, retry mechanisms, and self-healing behaviors.

### 3.3. Resource group impact matrix

| Changing component | Potential failure modes | Dependencies to inspect | Mitigation measures |
| --- | --- | --- | --- |
| **RDS** maintenance/switchover | Transient disconnect, retried transactions, pools holding stale connections | API/worker, transactions, replication lag, DMS/DTS, backups | Reconnect logic, timeouts, exponential backoff, idempotency, monitor errors and lag |
| **ECS** reboot/migration/OS patch | Instance restart, lost sessions, changed host state | ALB backends, ASG, disks, IPs, stateful workloads | Multi-instance/multi-zone spread, load balancer draining, backups, check system events |
| **ACK** upgrade/node pool | Pod eviction, capacity shortage, HostPath data loss on disk replacement | Replicas/PDB, node pools, cluster autoscaler, CNI/CSI/Ingress | Spread replicas, surge capacity, drain rehearsals, addon compatibility checks |
| **ALB/CLB** listener/backend/routing | 5xx, timeouts, misrouted targets, reduced capacity | DNS, certificates, health checks, Services/Ingress | Canary backends/rules, health checks, retain prior config for rollback |
| **VPC/SG/route/NAT** | Lost ingress/egress, TCP drops, lost management access | ECS, ACK, RDS, OSS endpoints, Internet egress, CEN | Cross-check flow tables, ports/sources, test from target subnets, emergency access path |
| **OSS** policy, lifecycle, replication | 403s, lost upload/download access, unintended impact on old objects | RAM, app signers, signed URLs, event triggers, retention | Test Get/Put per role, verify bucket/versioning, stage policy rollout |
| **RAM/KMS/Secret** | AccessDenied, decryption failures, lost credentials | Role trusts, token TTLs, workload identity, encrypted backups | Test allow/deny, retain controlled recovery access, audit changes |
| **EventBridge/Queue/Function Compute** | Processing delays, lost/duplicated events if consumer mishandles retries | Triggers, retries, DLQs, ordering, idempotency | Track lag, DLQ, handle duplicates and controlled replay |
| **ROS/Terraform** template/state | Resource replacement, accidental deletion, drift, permission errors | Stack dependencies, providers, state, tags, quotas | Review plans/change sets, check replacements/deletes, backups and state locking |

Flag **shared resources** and **failure domains**: a single ALB, NAT, RDS, or availability zone can serve multiple applications. Any operation on a shared resource must be assessed across all consumers, even those outside the original ticket.

## 4. Evidence-based risk and impact assessment

### 4.1. Selecting business and technical metrics

| Metric group | Baseline needed pre-change | Failure indicators |
| --- | --- | --- |
| Availability SLI | Success ratio on critical paths | Drop in success ratio or rise in 5xx |
| Latency SLI | p50, p95, p99 per endpoint | p95/p99 breaching thresholds |
| Throughput | Requests/second, orders/minute, queue depth | Throughput drop, rising backlog |
| RDS | Active connections, failed connections, replication lag, slow queries | Pool saturation, retry storms, unstable failover |
| ACK/ECS | Ready replicas, Pod restarts, node pressure, CPU/memory, zone | Insufficient Ready Pods, crash-looping workloads |
| Network | ALB healthy targets, connection failures, NAT/EIP, DNS | Healthy targets drop to 0, TCP timeouts rise |
| Data | Backup timestamps, restore readiness, record discrepancies | Lost/duplicated transactions, inconsistent order states |
| Business | Successful payments, orders created, completed events | Disrupted revenue/order flow |

An **SLI** is an operational measurement; an **SLO** is an internal reliability target. For instance, a `99.9%` availability SLO over a 30-day month equals roughly **43.2 minutes** of unavailability on a time basis. That is a simplified error-budget example, not an automatic downtime allowance for every maintenance window. When organizations measure by request ratio, conversion must account for actual request volumes and traffic profiles.

**RTO** is the target time to restore service; **RPO** is the acceptable data loss window measured in time. A fast config rollback still fails to resolve destructive schema migrations or duplicated queue processing.

### 4.2. Explainable scoring model

Score **likelihood (L)** and **impact (I)** from 1–5, where `Risk = L × I`. This scale supports relative comparison within an organization, not exact mathematical probability.

| Score | Likelihood | Impact |
| --- | --- | --- |
| 1 | Rare; rehearsed with multiple effective safeguards | Zero impact on critical flows |
| 2 | Unlikely, small blast radius | Brief partial feature impact |
| 3 | Plausible failure scenario | Noticeable disruption affecting many users or creating backlog |
| 4 | Likely when changes/rollbacks are untested | Critical functions or multiple services degraded |
| 5 | Direct failure path or unmapped dependencies | Core business flow halted, data loss, or prolonged recovery |

Illustrative bands: **1–4 low**, **5–8 medium**, **9–14 high**, **15–25 very high**. Always record **evidence confidence** (`High/Medium/Low`) and score-altering conditions. Risks lacking measurement data must trigger review rather than defaulting to low.

| ID | Change | L × I | Level | Pre-checks required before lowering score |
| --- | --- | --- | --- | --- |
| C01 | RDS MySQL switchover on orders DB | 3 × 5 = **15** | Very high | API/worker reconnect, transaction retries, failover rehearsal |
| C02 | Upgrade ACK node pool serving a single-replica API | 4 × 4 = **16** | Very high | Scale up replicas, PDB, spare capacity on remaining nodes, health checks |
| C03 | Update ingress SG for an isolated test API | 2 × 2 = **4** | Low | Unshared SG, rollback permissions, connectivity test |
| C04 | Edit route table on a shared VPC | 3 × 5 = **15** | Very high | Live flow table, out-of-scope consumers, emergency access path |
| C05 | Adjust OSS lifecycle policy | 3 × 5 = **15** | Very high | Object versioning, retention, prefix scope, long-term data impact |

After applying mitigations, record **residual risk** and acceptance conditions. For example, scaling an API from 1 to 3 replicas across nodes and rehearsing drains lowers service-loss likelihood during ACK maintenance, yet does not turn an under-provisioned node pool into zero risk.

### 4.3. Maintenance duration is not total impact duration

Every change spans at least four distinct phases to measure:

1. **Preparation:** backups, snapshots, permission verification, and system health checks.
2. **Execution:** running the change and awaiting control-plane completion.
3. **Recovery/convergence:** connection pools reconnecting, Pods reaching Ready, caches warming, consumers draining backlog.
4. **Observation:** verifying SLIs/SLOs and business stability post-change.

For example, a switchover may take tens of seconds while the API experiences retry storms and queue backlogs for 20 minutes; impact accounting must capture **user-facing error duration and recovery time**, not just "operation complete".

## 5. Scheduling an appropriate maintenance window

### 5.1. Choose based on telemetry and conflicts

Never assume **nighttime always means low traffic**. Systems may serve multiple timezones or run end-of-day batches, payroll, reporting, reconciliation, or bulk imports during off-peak hours. Reviewing data across several business cycles, document constraints:

- Traffic volume, transaction rates, queue depth, and peak spike times.
- **Business freezes**: product launches, payment peaks, accounting close, marketing campaigns, holidays/staffing gaps.
- Registered maintenance schedules for RDS/ACK/ECS and recent Alibaba Cloud notices.
- Backup/snapshot windows, ETL jobs, migrations, cron tasks, data syncs, and certificate/token expirations.
- Availability of owners, DBAs, network engineers, SREs, approvers, and comms leads.
- Concurrent changes on shared dependencies—avoid **two high-risk changes simultaneously**.

### 5.2. Specify timezones explicitly

In calendars, tickets, runbooks, and OOS, specify the **IANA timezone**, UTC offset, and UTC timestamp. Never write simply "maintenance at 01:00", because consoles and on-call engineers may sit in different timezones.

| Illustrative milestone | Vietnam time (Asia/Ho_Chi_Minh, UTC+07) | UTC |
| --- | --- | --- |
| Window start | `05/12/2026 00:30` | `2026-12-04T17:30:00Z` |
| Window end | `05/12/2026 02:00` | `2026-12-04T19:00:00Z` |
| Post-change check | `05/12/2026 02:30` | `2026-12-04T19:30:00Z` |

This is a **hypothetical schedule** illustrating timezone conversion, not a schedule mandated by Alibaba Cloud. Regions do not imply timezones, and not every console displays timestamps using identical rules.

Specifically for **ApsaraDB RDS for MySQL**, documentation notes that the **Maintenance Window** can be set in the console or via the `ModifyDBInstanceMaintainTime` API. Console times follow the **local timezone of the browser machine**, and account contacts may receive pre-maintenance emails. Always double-check offsets when copying console times into shared schedules.

### 5.3. Windows to distinguish

| Concept | Meaning | Must confirm |
| --- | --- | --- |
| **Provider maintenance window** | Time slot when the cloud service performs eligible maintenance tasks | Eligibility, SLA, exceptions, and whether urgent actions can run outside the window |
| **Scheduled switchover time** | Planned start time of a switchover operation | Whether execution happens immediately or in the next maintenance window; read notice carefully |
| **Internal change window** | Time range authorized by operations for execution and observation | Approvals, on-call staffing, start/end times, stop thresholds |
| **Freeze window** | Period prohibiting routine changes | Emergency exceptions and approving authority |
| **Observation window** | Post-change monitoring interval | Long enough for retries/queues/caches to settle; do not close tickets early |

Do not assume changing an RDS maintenance window reschedules **every pending event**. Certain events carry fixed switchover deadlines and rescheduling limits; verify inside the console/events view and product rules.

## 6. Handling Alibaba Cloud maintenance and notices

### 6.1. RDS: switchovers require self-healing applications

For **ApsaraDB RDS for MySQL**, maintenance may perform **one or two primary/secondary switchovers** depending on the task. In the `Maintaining Instance` state, data queries generally continue, yet administrative actions such as spec upgrades/downgrades or restarts are temporarily blocked. **Do not interpret "query operations unaffected" as a guarantee against dropped connections**: switchovers can terminate existing connections.

Preparation checklist:

- APIs, workers, and batch jobs implement **retries with backoff and jitter**, sensible timeouts, and connection validation; prevent tight retry loops.
- Write paths require **idempotency keys/transaction semantics** to prevent duplicate writes after ambiguous failures.
- Inspect **read replicas, replication lag**, DMS/DTS tasks, long transactions, and locks.
- When modifying RDS specs, check **Execute Immediately** vs. **Switch Within Maintenance Window**. Depending on the task, instances may remain in updating/upgrading states until switchover; do not stack other admin changes on top.
- Monitor instance **Scheduled Events**. RDS may issue host migration, minor version upgrade, or security patch notices; urgency determines whether rescheduling is permitted.

Example Spring Boot connectivity check runbook:

~~~text
BEFORE:
  Capture baseline request success, p95, RDS active connections, timeouts/5xx.
  Verify connection pool validation and appropriate maxLifetime.
  Rehearse DB connection drops / restarts on staging with equivalent config.

DURING:
  Watch DB switchover events and API/worker error rates.
  If abnormal retries overload the DB, shift traffic or pause consumers
  per the pre-approved plan.

AFTER:
  Run sample transactions; verify orders are neither duplicated nor lost.
  Confirm connection pools stabilize and queue backlogs drain.
  Verify RDS status, replication lag, and data integrity.
~~~

Never trigger a test switchover directly in production just to observe behavior. Rehearse behaviors in authorized non-production environments.

### 6.2. ECS: system events and maintenance reboots

Alibaba Cloud ECS generates **system events** such as `SystemMaintenance.Reboot`, instance migrations, disk faults, and lifecycle events. They carry statuses and scheduled times viewable in the ECS console or supported APIs, and relevant events sync to CloudMonitor for tracking and alerting.

Before responding to an event:

1. Record **event ID/type/status, instance ID, region, and deadline** from the notice.
2. Check which flows the ECS instance serves and whether it sits behind a **load balancer/Auto Scaling**.
3. Check if a reboot drops sessions, alters local state, affects disks/ENIs/IPs, or interrupts running jobs.
4. Confirm standby instances, health checks, and how instances rejoin the pool.
5. For events allowing response/rescheduling, review the deadline and act per policy; do not assume indefinite deferral.
6. Log execution, event state transitions, restart logs, and service SLIs.

A standalone ECS running cron jobs or workers may handle zero web traffic yet remain business-critical while processing data; inspect **jobs and checkpoints** before rebooting.

### 6.3. ACK: controlling Pod disruption during upgrades

ACK offers maintenance windows for certain automated managed node pool tasks; exact features and limits depend on cluster/edition. During cluster upgrades or OS image updates via system disk replacement, the workflow may **drain nodes, evict Pods**, and honor **PodDisruptionBudgets (PDBs)**. According to current ACK documentation, the default node drain timeout in relevant upgrade flows is **30 minutes**; if Pods fail to migrate within that limit, the upgrade may pause to protect availability.

Minimum checks:

- Kubernetes API version, CNI/CSI/Ingress addons, images/runtimes, and target version compatibility matrix.
- **Multiple replicas spread across nodes/zones**, valid PDBs, and spare capacity for rescheduled Pods.
- Readiness/liveness/startup probes, termination grace periods, `preStop` hooks, and graceful connection draining.
- PVCs/PVs, storage class reclaim policies, and Pods using **HostPath** on system disks (which lose data on disk replacement).
- HPA/cluster autoscaler interactions with load balancing; inspect services using `externalTrafficPolicy: Local` during node replacement.
- Coordination between app deployments and node upgrades; avoid altering the DB and cluster simultaneously for the same traffic path.

Illustrative PDB for an API running **at least three replicas** across multiple nodes:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: shop-api-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: shop-api
~~~

This PDB caps **voluntary** simultaneous disruptions matching the selector. It does **not** protect against unexpected node crashes and **does not create extra capacity**. If a Pod has only one replica or new Pods cannot schedule, a PDB can stall drains until timeout. Always check `disruptionsAllowed` and actual Ready Pods before upgrading.

### 6.4. CloudMonitor Event Center and notification channels

CloudMonitor supports **system events** and subscription/notification mechanisms for cloud events. In CloudMonitor 2.0, Event Center aggregates multi-product events and lets teams build notification rules/subscriptions. Structure alerts around:

- Service, event type, severity/status, resource ID, and account.
- On-call responders, DBAs, platform teams, and application owners.
- Standard payload: **what will happen, when, which resource, expected impact, change ticket link, and owner**.
- Backup channels in case emails are missed; periodically verify contacts and alert-receiving permissions.

For proactive console/API/CLI changes, **ActionTrail** logs supported management events; by default it allows querying recent management events for **90 days**, requiring a trail delivered to SLS/OSS for longer retention. **ActionTrail does not replace business outcome logs** from Spring Boot or internal change-approval evidence.

## 7. Creating a change record and go/no-go gates

### 7.1. Reusable change record template

~~~yaml
# Change management document template, NOT an Alibaba Cloud deployment YAML.
changeId: CHG-2026-1205-RDS
service: order-api
environment: production
accountId: "VERIFIED_ACCOUNT_ID"
region: ap-southeast-1
resources:
  - "RDS_INSTANCE_ID"
changeType: planned
owner: "DBA + application SRE"
reviewers:
  - "Business owner"
  - "Platform owner"
  - "Security if permissions/data impacted"
schedule:
  timezone: Asia/Ho_Chi_Minh
  startLocal: "2026-12-05T00:30:00+07:00"
  endLocal: "2026-12-05T02:00:00+07:00"
  startUtc: "2026-12-04T17:30:00Z"
  endUtc: "2026-12-04T19:00:00Z"
scope:
  operations:
    - "Reschedule switchover time for eligible RDS scheduled event"
  affectedFlows:
    - "Order creation API"
    - "Order event processing worker"
controls:
  backupVerified: false
  rollbackRehearsed: false
  crossServiceConflictsChecked: false
  metricsBaselineCaptured: false
  ownersAvailable: false
approval:
  status: PENDING
  approver: null
successCriteria:
  - "API success rate within SLO"
  - "Zero duplicate order writes"
  - "Connection pool and queue stabilized"
rollback:
  procedure: "Link to rehearsed runbook"
  latestSafeDecisionTime: "Cutoff approved by owner"
~~~

All `false` values indicate **incomplete controls**. This template grants no approval and dispatches no cloud commands. Real implementations must preserve immutable change history, tickets, commits, plan IDs, approvers, and rollback evidence.

### 7.2. Pre-window go/no-go checklist

| Criterion | Go when | No-go or escalate approval when |
| --- | --- | --- |
| **Identity and scope** | Account/region/resource ID/role verified via STS/API | Wrong ID, over-privileged role, unapproved shared resources |
| **Change plan** | Diff/ROS change set/Terraform plan reviewed | Unexpected resource replacement/deletion or unexplained drift |
| **Backups and data** | Backups/restores or data safeguards verified fit | Unclear RPO, failed backup, rollback cannot recover data |
| **Capacity** | Replicas, AZs, node pools, DB connections, and queues have headroom | Near quota, PDB blocks drain, insufficient healthy backends |
| **Observability** | Metrics/logs/alerts/dashboards live | Missing logs, blind to success/errors, or no on-call coverage |
| **Schedule** | Zero conflicts with freezes, provider events, or migrations | Overlapping DB/ACK/ALB changes on the same dependency |
| **Staffing** | Approver, executor, observer, communicator ready | Nobody authorized to call stop if thresholds breach |
| **Rollback** | Tested commands, triggers, and time limits documented | Only states "will rollback on failure" without concrete steps |

**Proposers** and **approvers** should be separated for high-risk changes; organizations may apply tiered approvals by impact. A `No-go` decision must record reasons and schedule a new slot; never alter timing or scope informally to bypass governance.

## 8. Milestone timeline, owners, and communication channels

### 8.1. Sample timeline

Suppose the approved window is **00:30–02:00 on 2026-12-05 Vietnam time**:

| Relative milestone | Activity | Owner | Evidence |
| --- | --- | --- | --- |
| T−7 days | Create change record; assess flows, impact, conflicts | Change owner + platform | DFD, risk matrix |
| T−3 days | Staging rehearsal, verify backup/restore, rollback plan | DBA + SRE | Test results, expected baseline |
| T−1 day | Check provider events, freeze status, send notifications | Change manager | UTC schedule, stakeholder notices |
| T−30 minutes | Verify STS, resource IDs, dashboards, alarms, health, go/no-go | Executor + observer | Timestamped checklist |
| T=00:30 ICT | Start approved runbook, log events/operations | Executor | Operation/request IDs |
| T+10–30 minutes | Measure business SLIs, connections, Pod health, queue lag | Observer | Dashboards and continue/stop decision |
| Before 02:00 ICT | Complete or trigger recovery path before cutoff | Incident lead | Status and residual risks |
| Post-window | Verify business journeys and stability; send summary | SRE + business owner | Post-change verification |
| T+1 day | Review cost/alerts/drift and close change | Owner | Final change record |

Table milestones are **illustrative**, not universal mandates across products. For inherently non-instant-rollback changes (such as data migrations), compute the **last safe rollback point** during design rather than waiting until the window nearly expires.

### 8.2. RACI and escalation paths

| Role | Responsibility |
| --- | --- |
| Change owner | Accountable for goal, scope, outcome, and plan |
| Executor | Executes cloud operations using least-privilege authorized role |
| Observer/SRE | Tracks SLIs/alerts, captures evidence, proactively calls stop |
| DBA/Network/App specialist | Evaluates domain dependencies and assists recovery on errors |
| Approver | Signs off on scope/window/risk and authorizes exceptions |
| Communication owner | Sends pre-, during-, and post-change updates to users/stakeholders |
| Incident commander | Takes command if a change escalates into an incident |

In a small team one person may hold multiple roles, yet **who has authority to call "stop"** and decide between rollback vs. forward-fix must remain unambiguous. Never let an automated script mark `SUCCESS` before verification checks finish.

### 8.3. Sample notification message

~~~text
Subject: Planned Maintenance Notice - Order API / RDS
Change ID: CHG-2026-1205-RDS
Window: 00:30-02:00 on 2026-12-05 (Asia/Ho_Chi_Minh, UTC+07)
      = 17:30-19:00 on 2026-12-04 UTC
Components: Production RDS and API/worker flows using RDS
Expected impact: Brief DB connection interruptions possible; applications will retry
Preconditions: Approved change, verified health/backups/rollback
Contact: Operations on-call/incident channel
Follow-up: Upon start, completion, or if impact thresholds are exceeded
~~~

Communicate **realistic impact**, never claiming "zero interruption" simply because a provider offers HA. If an outage exceeds expectations, update the incident channel with revised recovery estimates grounded in live measurements.

## 9. Execution runbook, rollback, and post-change checks

### 9.1. Four-gate execution sequence

~~~mermaid
flowchart TD
  A["Change approved + valid window"]
  B["G1: Preflight identity / scope / backup / health"]
  C{"GO?"}
  D["G2: Deploy in batches / canary"]
  E{"SLIs and business within threshold?"}
  F["G3: Expand rollout or finalize"]
  G["G4: Observe, verify, record audit"]
  H["NO-GO / Postpone / Escalate"]
  I["Halt change, rollback or forward-fix<br/>per incident lead decision"]
  A --> B --> C
  C -->|"No"| H
  C -->|"Yes"| D --> E
  E -->|"No"| I
  E -->|"Yes"| F --> G
~~~

**G1 — Preflight:** match AccountId/Arn, RegionId, resource IDs, versions, and baselines. Capture appropriate backups/snapshots and verify restore usability. Check least-privilege separation: execution roles carry only required permissions, separated from log-reading or deletion roles where possible.

**G2 — Phased execution:** if supported, apply to a canary backend, single node pool, or subset of consumers first. Log exact timestamps, before/after configs/versions, request IDs, and operator identity. For immutable resources or changes that cannot canary, document the alternative safeguard.

**G3 — Continue/stop decision:** compare SLIs and business events against baseline rather than waiting solely on an API `Success` status. If thresholds breach, halt subsequent batches.

**G4 — Post-verification:** check healthy/ready replicas, sample business SQL, queue lag, DNS/routing, 5xx rates, cost delta, config drift, audit logs, and comms completion.

### 9.2. How rollback differs from forward-fix

| Change type | Typical rollback action | Limits to check |
| --- | --- | --- |
| Application config | Re-deploy previous image/config via approved pipeline | Schema/data migrations incompatible with older version |
| ALB/SG/route | Restore prior rules/routes/listeners/backends | Out-of-scope edits made concurrently during execution |
| ACK node image/cluster upgrade | Switch to backup node pool/image, redeploy, or follow specific plan | Kubernetes/control-plane upgrades often do not support downgrades |
| RDS switchover/upgrade | Leverage HA and restore configs/backups conditionally | Cannot assume "switch back" reverts all states or data |
| OSS lifecycle/KMS/RAM policy | Revert policy if still reversible | Deleted data, destroyed keys, or leaked secrets cannot be undone by policy revert |
| ROS/Terraform | Apply previous template/state or tool-supported rollback | Resource replacements, stateful data, drift, and backups |

**Forward-fix** resolves an issue with a new configuration or release when rollback is impossible or carries higher risk. It is a risky decision requiring owner/incident lead approval, never a fallback excuse for lacking a rollback runbook.

### 9.3. Quantified stop thresholds

Illustrative **hypothetical thresholds for learning**:

- HTTP 5xx exceeds **2% over 5 minutes** with sufficient sample count, or checkout endpoint fails consecutively.
- API Ready replicas drop below **2** for over **3 minutes** when SLO mandates two replicas.
- RDS connection errors rise for over **2 minutes** or connection pools hit defined saturation limits.
- Queue lag exceeds **10 minutes** and climbs while consumers fail to recover.
- Data corruption, duplicate writes, or data loss risk detected: **halt and declare an incident immediately** without waiting out the observation window.

These thresholds are not Alibaba Cloud defaults. Calibrate them to baselines, business SLOs, request volume, and telemetry delay; at very low traffic, a 2% error ratio lacks statistical significance.

## 10. Scheduling and automating with OOS, ROS, and CLI

### 10.1. OOS Scheduled O&M and TimerTrigger

**CloudOps Orchestration Service (OOS)** offers Scheduled O&M to execute templates once or repeatedly. OOS docs describe the **`ACS::TimerTrigger`** action supporting `cron`, `at`, or `rate` schedules. For cron, times default to **UTC**, or specify `TimeZone` as needed.

Example **illustrating only the trigger step properties**, not a complete runnable template:

~~~yaml
Tasks:
  - Name: maintenanceTimer
    Action: ACS::TimerTrigger
    Properties:
      Type: cron
      Expression: '0 30 17 ? * *'
      TimeZone: UTC
      StartDate: '2026-12-04T00:00:00Z'
      EndDate: '2026-12-06T00:00:00Z'
~~~

This snippet triggers around **17:30 UTC**. OOS uses its own cron syntax; consult version-specific parameter/cron docs and verify the schedule preview before deploying. **Never wire a timer directly to restart/delete commands** simply because the hour arrived: templates should enforce state checks, scope validation, approvals, and stop conditions. The OOS catalog includes actions like `ACS::CheckFor`, `ACS::WaitFor`, `ACS::Approve`, and `ACS::Notify` depending on template/feature support.

Before enabling recurring schedules, answer: who can edit the template? Which role executes it? How do you pause it during emergencies or freezes? If a prior run is still active when the next tick fires, does concurrency locking prevent overlap?

### 10.2. ROS change sets and Terraform plans

For infrastructure managed via **Resource Orchestration Service (ROS)**, a **change set** previews which resources will be added, modified, deleted, or replaced before execution. A change set **takes effect only when executed**; it does not guarantee runtime success and does not replace quota, permission, or business-impact checks. Terraform similarly requires reviewing plans, state, providers, accounts, regions, and locking state before apply.

Recommended workflow:

1. Pin template/module versions and record commit/tag references.
2. Generate the ROS change set or Terraform plan against the exact account/region/state.
3. Reconcile **resource replacements, deletions, and shared dependencies** against the approved scope.
4. Run preflight checks and verify the maintenance window.
5. Execute/apply using a scoped role while monitoring events and health.
6. Archive the plan, operation ID, results, post-deploy drift check, and change ticket link.

Never modify a resource via CLI directly while leaving IaC state stale. If an emergency fix goes through console/API, document it and reconcile IaC state/templates afterward per process.

### 10.3. Audit and event coordination

**CloudMonitor** and event subscriptions track ECS/RDS/ACK events and alerts, while **ActionTrail** records cloud management API calls. **SLS** and application monitoring capture latency, 5xx, SQL errors, business outcomes, and trace IDs. Correlate all records via `changeId`, `resourceId`, `accountId`, and timezone-qualified timestamps.

A change dashboard needs a **pre-change baseline**, markers for start/change/rollback times, and post-change metrics; without annotations, it is hard to separate change-induced regressions from unrelated concurrent faults.

## 11. End-to-end example: RDS switchover scheduling and ACK checks

**Hypothetical scenario:** An orders API runs 3 ACK Pods across 3 nodes; High Availability RDS MySQL has a scheduled maintenance switchover; workers consume events and write to RDS. The RDS event allows rescheduling within provider bounds. The same week, the platform team also proposes upgrading the ACK node pool OS.

### 11.1. Impact assessment

| Item | Assessment | Decision |
| --- | --- | --- |
| RDS switchover | APIs/workers may lose connections and retry; orders risk duplication if logic lacks idempotency | Verify reconnects, timeouts, retries, transactions; rehearse in staging |
| ACK node upgrade | Pod eviction, potential shortage of Ready Pods and resource pressure | Verify PDB/replicas/node capacity; do not run alongside RDS maintenance |
| ALB/Ingress | Shared entry path for APIs; monitor healthy targets | Keep health check dashboard and baseline visible |
| Backups | Transaction data requires recoverability; backups must be verified | DBA owner verifies restore readiness before go |
| Comms | Brief transaction interruption possible | Send notice with local + UTC time, impact, and contact |

### 11.2. Scheduling decision

1. Pick a low-transaction night from CloudMonitor/SLS telemetry avoiding batch jobs and freezes.
2. Update the **RDS maintenance window/scheduled event** within service constraints and deadlines; verify the saved timestamp afterward.
3. Schedule the **ACK node upgrade** in a separate window after RDS stabilizes and metrics return to baseline. Separating changes prevents compounding risk and simplifies attribution.
4. Confirm CloudMonitor/RDS contacts, on-call responders, and operator permissions.
5. Proceed only when every go/no-go item is checked off.

### 11.3. Rehearsal and post-verification

In a similarly configured staging environment, rehearse a **brief DB disconnect** and track requests, workers, transactions, and reconnect timing. Rehearse ACK node draining **in a separate test** to validate PDB/replicas without mixing variables. After production switchover, verify:

- Permitted test order/payment flows succeed without creating unauthorized live transactions.
- Zero duplicate orders/events caused by retries.
- RDS instance returns to healthy operation with normal connection pools and replication lag.
- ACK Pods are Ready, ALB healthy targets stay stable, and queue backlog returns to baseline.
- Dashboard error rates, latency, and business throughput stay within approved bounds throughout the observation window.

If checks fail, halt subsequent changes and run the appropriate incident runbook; close the ticket only with sufficient service and data evidence.

## 12. Hands-on exercise: planning maintenance and change for a Java application

**Prompt:** A team operates a Spring Boot application on Alibaba Cloud with ALB → ACK API → RDS MySQL, using OSS for invoices and an ACK/Function Compute worker for events. They plan to **upgrade the ACK node pool and update RDS specs** in the same week. You are responsible for authoring and submitting the change plan for approval.

### Task 1 — Scope and dependency map

Identify account, region, VPC, ACK cluster/node pool, RDS instance, Pods/replicas, PVCs, ALB, OSS, queues, and shared consumers. Draw a DFD similar to Section 3, highlighting paths interrupted by an RDS switchover versus a node drain.

### Task 2 — Risk assessment

Build a table with at least **six risks** covering resource, scenario, impacted users, L/I, evidence, owner, mitigations, and residual risk. Explicitly evaluate: insufficient Pod capacity; overly strict PDB; connection pools failing to reconnect; retries causing duplicate writes; unverified backups; and egress/ALB disruption during node replacement.

### Task 3 — Maintenance windows

Propose two **separate** windows grounded in an assumed traffic curve and business calendar. For each window, specify:

- Local date/time in **Asia/Ho_Chi_Minh** with `+07:00`.
- Corresponding UTC timestamps plus preflight, execution, rollback, and observation phases.
- Provider event/rescheduling limits, on-call staff, and freeze conflicts.
- Justification for adequate capacity and recovery time inside the window.

If the RDS event is marked urgent and cannot move, adjust the ACK plan and response posture rather than ignoring the provider deadline.

### Task 4 — Write go/no-go, runbook, and rollback

Minimum requirements: resource ID inventory, plan/version refs, STS verification, dashboard baselines, SLI criteria, backup/restore drill status, PDB/replicas, on-call checklist, stop authority, rollback triggers, and comms template. Explain how to handle a case where the control plane reports success yet SLIs have not recovered.

### Task 5 — Design post-verification

Define at least **five checks** with expected outputs and evidence sources: API success, latency, RDS connections/lag, Ready Pods, queue backlog, ALB healthy targets, zero duplicate business records, and cloud audit logs. Specify **exact change closure timing** and conditions requiring an incident declaration.

### Sample deliverables

| Artifact | Minimum content |
| --- | --- |
| `change-record.md` | Objective, scope, local/UTC schedule, owners, approvers |
| `impact-matrix.md` | Business flows, dependencies, L/I, mitigations, residual risk |
| `maintenance-timeline.md` | Preflight, execution, rollback deadline, observation milestones |
| `runbook.md` | Approved commands/steps, expected states, stop conditions |
| `verification.md` | Baselines, SLIs, pre/post checks, verifier, and timestamps |

Filenames in the table are **illustrative exercise outputs**, not instructions to create extra files inside the module repository when writing lessons.

## 13. Self-check questions and common pitfalls

**Questions:**

1. Why can maintenance scheduled outside peak hours still cause a service outage?
2. When RDS displays `Maintaining Instance`, are all application connections guaranteed to stay uninterrupted? What must be prepared?
3. What does a PDB guarantee during an ACK node drain, and what can it not guarantee when a cluster lacks capacity?
4. Why must notifications include both `Asia/Ho_Chi_Minh` and UTC timestamps?
5. What does an ROS change set verify, and what can it not prove about change success?
6. If API 5xx returns to 0 while the queue holds over an hour of backlog, is the change successful?
7. When an urgent security patch cannot be deferred, how must the change process adapt to still protect data and auditability?
8. Why does rolling back a cloud config differ from rolling back deleted data or schema migrations?

**Pitfalls to avoid:**

- Picking a maintenance window just because it is "midnight" without checking live traffic and batch schedules.
- Recording only local time without timezone/UTC, or misreading console display timezones.
- Sizing risk by the count of changed resources instead of **business flows and shared dependencies**.
- Assuming provider maintenance windows guarantee zero downtime or that every event can be rescheduled.
- Bundling RDS, ACK, and ALB upgrades into one slot, compounding risk and obscuring attribution.
- Checking only API success without checking connection pools, Ready Pods, latency, event lag, or data integrity.
- Defining a PDB without enough replicas or node headroom to let drains succeed.
- Writing "rollback possible" without tested commands, time cutoffs, or data recovery steps.
- Lacking a clear go/no-go decision owner or incident lead.
- Closing tickets before the observation window finishes or omitting request IDs/events/ActionTrail links.
- Scheduling recurring OOS automation without approval gates, scope controls, or overlap protection.

## 14. Official documentation references

The Alibaba Cloud documentation below helps verify exact behavior by service, instance type, and version before production execution:

1. [ApsaraDB RDS for MySQL — Set a maintenance window](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-maintenance-window-of-an-apsaradb-rds-for-mysql-instance) — maintenance windows, maintenance states, and reconnecting.
2. [ApsaraDB RDS for MySQL — Manage scheduled events](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/manage-scheduled-events-2) — urgency levels and switchover scheduling.
3. [ApsaraDB RDS for MySQL — Change instance specifications](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — switch timing and operational limits.
4. [ECS — System events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events) — event classification and lifecycle.
5. [ECS — System event summary](https://www.alibabacloud.com/help/en/ecs/user-guide/summary) — `SystemMaintenance.Reboot` and CloudMonitor events.
6. [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — node drains, PDBs, and version impact.
7. [ACK — Upgrade node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates) — prerequisites, timeouts, and capacity.
8. [ACK — Managed node pool and automated O&M](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) — automated maintenance and maintenance windows.
9. [CloudMonitor — System events](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/view-system-events-1).
10. [CloudMonitor 2.0 — Event Center subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/subscribe-to-events-monitored-by-cloud-products-and-send-notifications).
11. [CloudOps Orchestration Service — Scheduled O&M](https://www.alibabacloud.com/help/en/oos/getting-started/perform-scheduled-o-and-m).
12. [OOS — ACS::TimerTrigger](https://www.alibabacloud.com/help/en/oos/user-guide/acs-timertrigger).
13. [ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/).
14. [ROS — Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set).
15. [ActionTrail — Query events quickly](https://www.alibabacloud.com/help/en/actiontrail/quick-query-events).
16. [ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail).

**Expected outcome:** responsibly scheduling an infrastructure change connects **resource/identity → business/dependencies → risk → timezone-clear maintenance window → go/no-go → runbook and recovery → monitoring/post-verification → audit evidence**. Good scheduling lowers collision risk; thorough impact assessment and recoverability determine whether the change is truly safe for the application.
