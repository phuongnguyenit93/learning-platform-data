# Operational Runbooks by Alert and Incident Type

When running systems on Alibaba Cloud, a user-visible failure can originate across multiple layers: Application Load Balancer (ALB) losing healthy backends, Spring Boot pods on Container Service for Kubernetes (ACK) entering `CrashLoopBackOff`, ECS running out of disk space, ApsaraDB RDS becoming overloaded, RAM/OSS policies being altered, or the monitoring pipeline stopping data delivery. Alerts can fire simultaneously, repeat, and carry varying levels of severity. On-call responders need a **runbook** to know *which steps to take immediately, where to inspect, when production changes are permitted, and which conditions confirm recovery*.

Within the `CLOUD_PROVIDERS_ALIBABA` module, chapter **Operations and Change Management**, this lesson builds a set of runbooks for Java/Spring Boot applications deployed on ECS/ACK using VPC, ALB, OSS, RDS, queues, and Alibaba Cloud observability services. Runbooks must safeguard security, availability, scalability, incident traceability, and cost control.

A **runbook** is an actionable operational guide verified by evidence. An **alert** is a signal from a monitoring system; an **incident** is an event that actually or potentially causes material impact to users, data, safety, or service objectives. An alert may not yet be an incident; conversely, multiple alerts may map to a single incident.

## Learning objectives

After this lesson, learners can:

1. Design runbooks organized by **impact level and incident type**, integrated with CloudMonitor, ARMS, SLS, and business services.
2. Classify SEV levels and handle alerts based on **user signals, blast radius, duration, and data trustworthiness**.
3. Organize on-call shifts, verify alerts, mitigate safely, maintain timelines, coordinate escalation, and communicate during an incident.
4. Execute runbooks for ALB/HTTP, ACK, ECS, RDS, OSS/RAM, network infrastructure, Security Center, message backlogs, telemetry pipelines, and costs.
5. Define **rollback, stop conditions, post-verification, change freeze**, and post-incident reporting, avoiding destructive automated actions.

## 1. Sample architecture and observability paths

Assume the e-commerce platform `shop-platform` runs `gateway`, `order-service`, and `payment-service` on ACK. Batch ingestion jobs run on ECS; order data resides in ApsaraDB RDS for MySQL; OSS stores artifacts and invoices; asynchronous tasks run over ApsaraMQ for RocketMQ. User traffic flows from DNS through ALB to backends. Observability spans CloudMonitor, Application Real-Time Monitoring Service (ARMS), Simple Log Service (SLS), and Security Center.

~~~mermaid
flowchart LR
  U[User] --> A[ALB]
  A --> B[ACK: gateway / Spring Boot]
  B --> C[order-service]
  C --> R[(RDS MySQL)]
  C --> O[(OSS)]
  C --> M[[RocketMQ]]
  M --> W[ECS / Worker]
  CM[CloudMonitor] -. Metrics + Events .-> A
  CM -. Metrics .-> W
  T[ARMS] -. APM / Trace .-> B
  T -. Latency / Error .-> C
  S[SLS] -. Logs .-> C
  S -. Logs .-> W
  SEC[Security Center] -. Security Alerts .-> W
  CM --> N[Alert routing / on-call]
  T --> N
  S --> N
  SEC --> N
~~~

Never define severity solely by CPU utilization or error log counts. For example, 95% ECS CPU can be normal during a scheduled batch job finishing on time, whereas a small error rate affecting all payments can be SEV1. Whenever an alert fires, always correlate it against **SLIs/SLOs and critical user journeys**.

### 1.1. Choosing the right signal sources

| Source | Signal type | First question |
|---|---|---|
| **CloudMonitor** | CPU, memory/disk (when required agent is installed), network, resource metrics, system events, API quotas, or resource alerts. | Which resource and region? Are other requests or nodes affected? |
| **ARMS Application Monitoring / Prometheus** | Throughput, error rate, p95/p99 latency, traces, dependencies/SQL, JVM, application alerts. | Which user flow is failing? Was there a deployment or slow dependency? |
| **SLS** | Access/application logs, error patterns, alert rules, and incident/notification policies. | What is the actual error evidence? Is there a request ID/trace ID? |
| **ACK** | Pod state, failed scheduling, restarts/OOM, node readiness, deployments, events. | Is the fault in the pod, node, image, config, or external dependencies? |
| **ALB** | Backend health, HTTP 5xx, request count, connections, latency. | Did the error originate at ALB or in backend responses? |
| **RDS** | CPU, connections, storage, slow SQL, locks/deadlocks, replication/availability. | Real traffic surge, bad queries, connection leaks, or service event? |
| **OSS/RAM** | 403s, permission policies, bucket ACLs, key/STS failures, API access. | Which permission is missing, who is impacted, and did permissions change recently? |
| **Security Center / ActionTrail** | Threat alerts, AccessKey leaks, API/RAM changes, suspicious logins. | Is there a security/data risk? Is immediate isolation required? |
| **Billing/Quota Center** | Spend, newly created resources, quota exhaustion. | Is a cost spike driven by an incident or runaway automation? |

Console layouts and feature names may differ between **CloudMonitor 1.0 and 2.0**, or by permissions and region. Actual alarm configurations must match enabled metrics and services. For instance, CloudMonitor 2.0 provides **Alert Center**, rule annotations, and an option to attach `runbook_url`, whereas CloudMonitor 1.0 uses different navigation paths and contact settings.

## 2. Standardizing alerts before writing runbooks

### 2.1. Making an alert actionable

A notification like "CPU > 80%" is too vague. Instead, every alert should contain:

| Field | Example | Benefit |
|---|---|---|
| `alert_name` | `shop-order-api-error-rate` | Identifies the exact issue. |
| `severity` | `critical` | Selects the response flow. |
| `service` / `team` | `order-service` / `platform` | Routes to the accountable owner. |
| `environment` | `production` | Distinguishes from lab/staging. |
| `account` / `region` | `<account-ref>` / `ap-southeast-1` | Prevents acting on the wrong account/region. |
| `resource_id` | `<resource-id>` | Pinpoints the affected resource. |
| `condition` / `window` | `error_rate > 5% over 5 minutes` | Shows trigger logic. |
| `observed_value` | `7.2%; 1,250 requests` | Provides data to evaluate false positives. |
| `runbook_url` | `https://runbooks.example.test/order-5xx` | Shows the responder the next steps. |
| `dashboard_url` | `<internal-link>` | Enables rapid drill-down into related data. |
| `incident_key` | `prod/shop/order/5xx` | Deduplicates and groups alerts sharing a root cause. |
| `first_seen` / `last_seen` | UTC timestamps | Builds the incident timeline. |

These values are **examples only**, not fixed fields automatically generated by every Alibaba Cloud API. Operations teams map them from CloudMonitor, ARMS, SLS, and their incident management system. When building webhooks, verify source authentication and redact sensitive data in payloads.

### 2.2. Safe rule pattern: duration + impact + sample volume

Alerts based solely on ratios are noisy: if only one request arrives in 1 minute and it fails, the error rate hits 100%. Combine error rate with **sufficient request volume**, an observation window, and multi-datapoint breach conditions.

Suggested business rule examples (not official defaults):

- `order-service`: HTTP 5xx ≥ 5% **and** ≥ 100 requests / 5 minutes across 2 consecutive windows; adjust SEV by actual blast radius.
- Payments `payment-service`: at least 20 critical transaction failures / 5 minutes or consecutive synthetic checkout failures; page urgently even at low total QPS.
- ALB: `healthy_backends = 0` on a production listener serving traffic; verify live traffic before declaring a full outage.
- RDS: connection utilization ≥ 85% sustained for ≥ 10 minutes **and** rising SQL latency.
- Disk: free capacity < 15% or growth rate projecting exhaustion within a target lead time; separate OS root volumes from data volumes.
- Telemetry gap: missing expected heartbeat/metrics over a defined interval, checking whether the service follows a schedule or is legitimately idle.

Thresholds **must be calibrated to SLOs, baselines, seasonal traffic, and risk**, never copied blindly into production.

### 2.3. Preventing alert storms

**SLS alert management** supports deduplication, merging, silencing, and routing before dispatching notifications. CloudMonitor also provides alert rules/notification policies, contact groups, schedules, and escalation; exact capabilities depend on console version. <https://www.alibabacloud.com/help/en/sls/alert-management/>

Design principles:

1. **Deduplicate by resource:** Repeated alerts for the same resource, metric, and region within a window should update an open incident instead of spawning duplicate tickets.
2. **Correlate shared failures:** 50 pods reporting RDS connection timeouts likely stem from one database incident; link symptoms while keeping per-service evidence.
3. **Maintenance silencing:** Silence only with bounded duration and explicit scope; require auto-expiry and an owner. Never silence all security or payment-failure alerts during a deploy window.
4. **Escalation:** If unacknowledged within the target SLA, escalate to backup on-call or the incident commander. Always configure a fallback recipient.
5. **No-data:** Loss of monitoring telemetry requires its own alert; never interpret "zero alerts" as system recovery.
6. **Channel/rate budgets:** Verify SMS, email, webhook, IM, or configured channels remain operational, notification quotas are not exhausted, and responders can receive and acknowledge pages.

## 3. Severity, role assignment, and response times

### 3.1. Reference SEV matrix

The table below is an **example operational team policy**, not default severity tiers enforced by Alibaba Cloud.

| SEV | Prioritization criteria | Examples | Illustrative response targets |
|---|---|---|---|
| **SEV1 – Critical** | Core business service down broadly, ongoing data loss/severe security breach, no workaround. | Checkout failing across multiple AZs; privileged AccessKey leaked with abnormal API calls. | Ack ≤ 5 minutes, engage incident commander immediately, update stakeholders every 15 minutes. |
| **SEV2 – High** | Significant disruption to a user group/region; high risk of escalating to SEV1. | One AZ loses backends; RDS connection exhaustion causes continuous order errors. | Ack ≤ 10 minutes, update every 30 minutes. |
| **SEV3 – Medium** | Localized degradation or upcoming risk with workaround; still within error budget. | One worker unavailable with redundancy intact; disk at 15% free and filling slowly. | Handle within committed on-call hours; schedule a safe change. |
| **SEV4 – Low / Info** | Operational notice or improvement, no current user impact. | Single self-recovered CPU spike, experimental alert rule. | Triage in backlog queue during regular reviews. |

**Rule:** Assign severity based on **current and near-term impact**, not an alarm's technical label. The same incident can be upgraded or downgraded as evidence evolves. When uncertain about data loss or unauthorized access, escalate to security/incident commander early.

### 3.2. Incident roles

| Role | Responsibilities |
|---|---|
| **Primary on-call / Incident commander (IC)** | Receive and ack, set SEV, establish recovery goals, delegate tasks, log decisions, and coordinate. For SEV1, IC is typically a dedicated person. |
| **Technical lead / Responder** | Inspect metrics/logs/traces, form hypotheses, propose and execute approved mitigations. |
| **Communications lead** | Deliver scheduled internal/customer updates; never publish unproven root causes. |
| **Service owner / DBA / Security** | Approve high-risk changes and lead deep investigations within their domain. |
| **Scribe** | Record UTC timeline, commands/queries, artifacts, operator actions, and before/after outcomes. |

One person may wear multiple hats in minor incidents. In SEV1, split roles so engineers troubleshooting do not simultaneously write status updates across multiple channels.

### 3.3. First 0–15 minute coordination flow

~~~mermaid
flowchart TD
  A[Alert arrives] --> B[Acknowledge and create/merge incident]
  B --> C[Identify service, account, region, SEV]
  C --> D{User or safety impact?}
  D -->|Yes| E[Page additional responders and IC]
  D -->|Unclear| F[Cross-check SLI + synthetic + logs]
  E --> G[Select runbook by symptom]
  F --> G
  G --> H[Determine blast radius and recent changes]
  H --> I{Safe mitigation with post-conditions?}
  I -->|Yes| J[Execute under control and record]
  I -->|No| K[Escalate and preserve evidence]
  J --> L[Re-measure SLI and evaluate rollback]
  K --> L
  L --> M{Errors cleared and stable?}
  M -->|No| H
  M -->|Yes| N[Heightened monitoring + close after verification]
~~~

**Quick checklist upon receiving an alert:**

1. **Ack** in the official channel; confirm the responder actually received the notification. Never let two engineers modify the same resource unaware of each other.
2. **Corroborate signals** using at least two independent sources where possible: synthetic monitors, ALB/ARMS metrics, SLS logs, user reports, or partner checks.
3. Record **timestamp, account, region, service, errors, affected user cohort, latest deployment**, quota/network status, and pre-change baseline metrics.
4. **Assign SEV/IC**, open the incident channel, and designate one decision-maker for mitigation rollouts; route security or data alerts to specialists.
5. Choose the **least invasive recovery action**: pause rollout, rollback a newly changed deployment, shift traffic away from a bad version, or scale the workload after confirming the bottleneck.
6. Verify impact after each action: **error rate, p95 latency, request rate, ALB backend health, and synthetic checks**; never close a ticket just because a CLI command returned success.
7. If there is no improvement within the preset window or destructive action is needed, **escalate** with clear data and decisions.

## 4. Standard reusable runbook template

Every runbook should be specific enough for an on-call engineer who did not write the service to execute accurately.

~~~yaml
runbook:
  id: "RB-APP-5XX"
  title: "Elevated HTTP 5xx rate on order-service"
  version: "1.2"
  owner_team: "platform"
  last_tested_at: "2026-11-01"
  applicable_to:
    service: "order-service"
    environment: "production"
    regions: ["<approved-region>"]
  trigger:
    alert_name: "shop-order-api-error-rate"
    condition: "5xx >= 5% and requests >= 100 per 5m"
  severity_guidance: "SEV1..SEV3 depending on actual impact"
  initial_checks:
    - "ARMS error rate, latency, throughput"
    - "ALB 5xx and unhealthy backends"
    - "SLS logs filtered by request_id/trace_id"
    - "Recent deploy/config/database changes"
  safe_actions:
    - "Pause faulty rollout after confirmation"
    - "Rollback approved deployment to known-good revision"
  stop_conditions:
    - "Unclear owner or target resource"
    - "Risk of data loss on rollback"
    - "Health does not improve within the defined window"
  verification:
    - "Synthetic order request succeeds"
    - "Error rate and latency return within SLO"
  escalation:
    primary: "platform-oncall"
    secondary: "application-owner"
  evidence:
    - "incident_id, resource_ids, UTC timeline"
    - "ARMS/SLS links, deploy revision, before/after metrics"
~~~

This is an **illustrative runbook schema**, not a file executed natively by CloudMonitor, ARMS, or SLS. In production, the alert's `runbook_url` should point to the approved version listing owner, revision, last test date, minimum required permissions, and stop conditions. Never embed AccessKey Secrets or PII inside runbooks or incident records.

### 4.1. Every runbook must separate four action tiers

- **Read-only diagnosis:** viewing dashboards, `kubectl get/describe/logs`, querying resources and logs, checking recent changes.
- **Reversible mitigation:** pausing rollouts, reducing traffic weights, rolling back to a known-good image/config, controlled scaling, toggling feature flags.
- **High-risk actions:** restarting an entire fleet, triggering RDS failover, changing DNS, expanding RAM permissions, modifying firewalls/Security Groups, deleting pods/nodes/storage. Requires owner approval and a reversal plan.
- **Destructive or legal/compliance actions:** deleting stateful resources, purging logs/snapshots, resetting encryption keys, deleting accounts. Never execute automatically simply because a metric threshold fired.

### 4.2. Rules for production changes during an incident

- Declare an **incident change freeze** on unrelated changes during SEV1/SEV2.
- Only one deployment/mitigation owner decides at a time; log commands, versions, and timestamps.
- Every change needs **hypothesis → expected effect → stop condition → rollback path**.
- Make one measurable change at a time and wait through the observation window; never change CPU limits, RDS pool sizes, ALB timeouts, and DNS simultaneously and guess the cause.
- For stateful changes, verify backups and transaction impact before rollback or failover. In multi-AZ setups, avoid turning a localized fault into a region-wide outage through bulk actions.
- When evidence cannot distinguish between hypotheses, favor read-only diagnosis and escalation; never blindly "try restarting" production.

## 5. Runbook RB-APP-5XX: Elevated HTTP 5xx or p95 latency

**Trigger:** ALB/ARMS alerts on elevated HTTP 5xx, failing synthetic checkouts, or p95 latency breaching SLO over the evaluation window. **Owner:** application on-call and platform. **Priority:** based on impacted transactions, not raw percentage alone.

**Initial verification:**

1. Record time, domain, listener, backend group, service, and region; cross-check against synthetic/API probes and traffic volume to rule out low-sample alerts.
2. In **ARMS**, inspect error rate, RPS, latency, and failing request traces; locate slow spans (controller, HTTP dependency, SQL, queue). In **SLS**, filter by trace ID or request ID, extracting only secret-redacted logs.
3. In **ALB**, inspect healthy/unhealthy backend groups, backend count, 4xx/5xx metrics, access logs, and `upstream_status` if configured.
4. Check recent deployments, ALB/listener updates, ACK images, secrets/certs, RDS changes, WAF rules, and network edits.
5. Separate **ALB failing to reach backends** from **backends returning HTTP 500**. If upstream returns 500, investigate the application; if upstream never receives requests, check health checks, networking, and ALB limits.

**Hypotheses and signals:**

| Signal | Likely cause | Next step |
|---|---|---|
| 5xx isolated to new version | Deploy/config bug, schema mismatch, invalid secret. | Compare revisions, traces, dependencies; verify data-compatible rollback. |
| Backends unhealthy after health check edit | Path/port/Host header mismatch, protocol error, probe blocked by security group. | Match check protocol, path, port, and expected status against actual backend behavior. |
| ALB 502 while health checks stay green | Backend overloaded or closing connections prematurely. | Check backend CPU/memory/connection pools, access logs, and upstream latency. |
| ALB 503, upstream receives no traffic | Zero available backends, RPS limit hit, or network drop. | Inspect ALB rate limits, metrics, listeners, and backend groups. |
| p95 rises alongside RDS slow queries | DB/connection contention. | Switch to RB-RDS-LATENCY; avoid masking errors by raising timeouts. |
| Only one AZ impacted | Node, subnet, health check, or zone impairment. | Verify remaining AZ capacity before shifting traffic. |

**Controlled mitigation:**

- If errors clearly correlate with a release, **pause the rollout** and rollback to a **tested revision**; verify backward compatibility of database migrations first.
- If one backend group is faulty, isolate/drain **only the verified faulty group**, preserving sufficient healthy capacity and verifying session/graceful shutdown behavior.
- If capacity is the proven bottleneck, scale replicas or instances within quota/budget limits; do not blindly scale when every replica fails on schema or credentials.
- If an external dependency is slow, enable a **pre-designed** circuit breaker or degraded mode; avoid retry storms amplifying downstream load.
- For ALB health checks, **never mark 5xx as a "healthy" status code just to turn alarms green**. Adjust checks only after understanding endpoint behavior with evidence.
- According to current ALB documentation, when **all backends become unhealthy simultaneously**, fail-open forwarding may occur; therefore "all unhealthy" is critical and **never assume traffic has stopped**. Verify live metrics and access logs.

**Stop conditions and escalation:** If unsure whether a release is safe to rollback, metrics fail to reflect changes after 1–2 windows, only one AZ remains, or an action risks data loss, escalate to IC/owner for approval instead of running experimental changes.

**Recovery verification:** Synthetic checkout + real requests succeed across all target AZs; 5xx, p95, and healthy backend counts meet SLO for at least two observation windows; request volume has not dropped merely because users gave up or were blocked. Close the incident after stable monitoring and timeline completion.

## 6. Runbook RB-ACK-POD: Pod Pending, CrashLoopBackOff, OOMKilled, or NotReady

**Trigger:** ACK reports unhealthy pods, ready replica counts drop, deployments fail, or API errors rise concurrently. **Owner:** platform/cluster SRE and application team. **Goal:** determine whether the fault lies in deployment, scheduling, image pull, memory, or node health.

**Read-only inspection commands in an environment with approved `kubectl` and kubeconfig:**

~~~bash
kubectl config current-context
kubectl -n <namespace> get deployment,replicaset,pod -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get events --sort-by=.metadata.creationTimestamp
kubectl -n <namespace> logs <pod-name> --all-containers=true --tail=100
kubectl -n <namespace> logs <pod-name> --previous --tail=100
kubectl get nodes -o wide
kubectl -n <namespace> describe deployment <deployment-name>
~~~

Replace placeholders with real resource names; confirm **context/cluster/namespace** before executing. `--previous` helps when a container just crashed. These commands are diagnostic, yet logs may still contain sensitive data; store and share them per policy.

| State | Priority checks | Mitigation by finding |
|---|---|---|
| **Pending / FailedScheduling** | Node capacity, taints/tolerations, nodeSelector, affinity, Pod requests, PVC, zone. | Add capacity or adjust scheduling **per plan**; avoid repeatedly deleting pods. |
| **ImagePullBackOff** | Registry endpoint, image tag/digest, `imagePullSecrets`, RAM role, egress, and networking. | Fix config/credentials or rollback to an approved image. |
| **CrashLoopBackOff** | Exit code, `--previous` logs, env/config/secrets, startup probes, dependencies, new image. | Rollback faulty release or fix config; raise probe delays only if startup genuinely requires longer time. |
| **OOMKilled** | `lastState.terminated.reason`, RSS/heap memory, GC, requests/limits, and node memory. | Identify memory leak/heap/limit mismatch; tune limits or scale within capacity, never raise unboundedly. |
| **Running but NotReady** | Readiness probe path/port/Host, dependency health, load balancer targets. | Restore endpoint readiness; address downstream faults rather than permanently disabling probes. |
| **Node NotReady** | Node events, ECS host/system events, network/CNI, disk pressure. | Provision replacement capacity and perform controlled drain when replicas/PodDisruptionBudget allow. |

**Memory verification example:** check `kubectl describe pod` and `kubectl top pod` (if the metrics pipeline is available). If a container dies with OOM, increasing `resources.limits.memory` can serve as temporary relief when the node has spare capacity, yet heap sizing and memory leaks still require root-cause investigation. If the node itself lacks memory, raising limits without adding capacity endangers co-located workloads.

**Change control:**

- Ensure adequate replicas and a defined rollback target before running `kubectl rollout undo` or altering chart values; verify database migration compatibility.
- Never delete all pods, alter taints, or drain multiple nodes simultaneously to "reset the cluster"; for critical services, check PodDisruptionBudgets and replica spread.
- When restarting the app to pick up fixed configuration, prefer a controller-managed rollout; monitor `availableReplicas` and synthetic API checks throughout.

**Verification:** `Ready` replicas match desired count, pod restart rate stops climbing, service endpoints/ALB report healthy, HTTP errors normalize, and RDS/queues handle post-recovery load smoothly.

## 7. Runbook RB-ECS-HOST: Unreachable ECS, Abnormal CPU/Disk/Network

**Trigger:** CloudMonitor emits a system event, sustained high ECS CPU, disk nearing capacity, unreachable instance, or missing worker heartbeat. **Owner:** compute/platform on-call.

### 7.1. Assess impact before touching the host

1. From the **ECS console**, verify `InstanceId`, zone, billing state, running/stopped state, system events, CloudMonitor metrics, and scheduled O&M actions.
2. Check ALB server groups or ACK nodes if the host acts as a backend or Kubernetes node. How many healthy instances remain? Are customers experiencing real errors?
3. Correlate with deployment/batch job timestamps, disk capacity, IOPS, network metrics, and logs. If SSH fails, inspect VPC routes/Security Groups and console diagnostics before assuming OS hang.
4. If accessible through an approved management channel, gather read-only evidence. Never dump passwords, metadata tokens, process environments, or secrets into incident chat.

~~~bash
uptime
free -h
df -h
df -i
ps -eo pid,comm,%cpu,%mem --sort=-%cpu
ss -s
journalctl --since "15 minutes ago" --no-pager -n 100
~~~

These commands apply to Linux ECS; run under least-needed privileges and respect sensitive data inside system logs. `df -i` detects inode exhaustion, which blocks file writes even when `df -h` still shows free space.

### 7.2. Select mitigation by symptom

| Symptom | Checks | Actions to consider |
|---|---|---|
| High CPU | Processes, load average, run queue, CPU steal, deployments, and batch schedules. | Throttle batch concurrency, scale worker group per policy, optimize bottleneck; reboot only with evidence. |
| Disk full | Partitions, inodes, container images, logs, temp files; distinguish OS vs. data volumes. | Stop runaway growth, rotate logs per policy, expand disk via change process; **never arbitrarily delete data/backups**. |
| Network failure | EIP/ENI, SG, route tables, NACL, VPC, ALB probes, and DNS. | Revert verified faulty SG/route edits; never blindly open `0.0.0.0/0`. |
| Host unreachable | ECS instance state/system events, serial/VNC console (if supported), OS boot logs, cloud status. | Failover to a healthy instance, scale out if supported; reboot only with approval and session/data assessment. |
| Quota/capacity exhausted | Quota Center, instance type availability, billing/account status. | Choose an approved fallback plan or request quota increase; stop infinite creation retries. |

**Stop conditions:** signs of host compromise, unbacked-up data, production filesystem actions risking forensic evidence, or the entire service resting on a single host. Escalate immediately to Security/DBA/IC.

**Verification:** instance reaches target state, heartbeats and node health recover, the application serves live traffic at normal latency, error rate, and capacity, and no orphaned instances or unplanned costs remain.

## 8. Runbook RB-RDS-LATENCY: Slow RDS, Too Many Connections, or Transaction Failures

**Trigger:** application SQL timeouts/`Too many connections`, error rate rising alongside CloudMonitor alerts on RDS CPU/connections/storage, optionally accompanied by slow SQL. **Owner:** DBA and service owner; **nature:** high data risk.

**Checks before modifying anything:**

1. Confirm RDS instance ID, account/region, engine, primary/replica status, multi-zone/failover state, and active maintenance events.
2. Cross-check ARMS dependency/SQL spans: when did latency start, and which service or endpoint increased QPS, SQL error rates, or pool wait times?
3. In the RDS console/CloudDBA (if enabled), check CPU, active sessions, connection usage, slow SQL, lock waits, storage, replication, and query rates over time.
4. Inspect recent changes: index/schema migrations, application releases, connection pool settings, batch/import jobs, retry policies, or traffic spikes.
5. Collect query/sample evidence with **literals containing PII/secrets masked**, avoiding full SQL parameters in incident channels.

**Branching:**

| Signal | Hypothesis | Mitigation to evaluate |
|---|---|---|
| Connection count near max, DB CPU normal | Pool leak, excess connections across pods, post-restart connection storm. | Throttle connection sources, reduce concurrency/batching, bound pool size to capacity; do not raise `max_connections` endlessly. |
| High CPU/IO, rising slow SQL | Query plan regression, missing index, table bloat, abnormal traffic. | Rollback recent release/query change, pause heavy jobs, add indexes via change review. |
| Heavy lock waits/deadlocks | Long-running transactions, lock contention, migrations, or batch updates. | Identify blocking session/transaction, contact owner; `KILL` sessions only when rollback impact is understood. |
| Storage nearly full | Logs/binlogs, data growth, temporary backups. | Forecast growth, expand storage through standard process; never blindly purge binlogs/snapshots. |
| Failover/replica lag | Primary/secondary event, network issue, or overloaded replica. | Check service status, RPO/RTO, read/write routing; do not trigger repeated failovers to test. |

**Priority principle:** relieve DB pressure at the source (pause batch jobs, lower concurrency, curb retry storms) before attempting hard-to-reverse DB changes. Do not restart all application replicas at once if doing so triggers another connection storm.

**Mandatory escalation:** risk of data loss, inconsistent replication, suspected corruption, need for primary/failover switch, downtime-incurring resize, or privileged SQL access. For extended incidents, maintain a log of every DBA action.

**Verification:** real transactions succeed, connection utilization returns below safe thresholds, slow SQL/lock waits return to baseline, application errors/latency recover, and no write/consistency errors appear afterward.

## 9. Runbook RB-OSS-ACCESS: OSS Returns 403 or Unreachable Objects

**Trigger:** users fail to download invoices/images, SDK reports `AccessDenied`, or OSS error rates rise. **Owner:** application + IAM/security; determine whether affected data is confidential.

1. Verify the exact **bucket, region, endpoint, object key, HTTP method, identity** calling the API, error request ID, and timestamp. Caution: object keys can contain user data; mask them when sharing.
2. Distinguish 403 caused by **RAM permissions, bucket policy, ACL, STS session policy, VPC endpoint policy, or signature/expiry** from 404 caused by a wrong key or missing object. Never assume every 403 is a region-wide OSS outage.
3. Inspect recent edits to RAM/bucket policies/ACLs, key rotations, STS expirations, explicit deny policies, application releases, and CDN/OSS access configs.
4. Correlate **ActionTrail** records for control-plane changes with **OSS access logs** (if enabled) for data-plane evaluation.
5. If OSS returns 5xx, track service status/region and use SDK retries with backoff and idempotency; never retry write operations infinitely.

**Safe mitigation:** if a policy was misconfigured, restore the approved policy and test using the **exact production identity**; for STS, inspect both the RAM role policy and session policy. When permissions are missing, never attach `AdministratorAccess` or flip a bucket to `public-read` as a shortcut. For expired signed URLs, fix token/URL issuance logic after finding the root cause rather than making the bucket public.

**Stop conditions:** suspicion that a bucket was just exposed publicly or customer data was accessed unlawfully; escalate to Security and halt further data exports. If a policy change affects multiple tenants, require explicit approval and rollback verification.

**Verification:** upload/download tests pass under the intended identity/permission scope without granting unauthorized access, error rates and access logs normalize, and before/after policy hashes/versions are recorded.

## 10. Runbook RB-MQ-BACKLOG: Queue Backlog Growth, Slow Consumers, or Duplicate Processing

**Trigger:** ApsaraMQ for RocketMQ or consumer lag/backlog metrics rise steadily; orders are accepted but fulfillment lags, and retries/dead-letter queues grow. **Owner:** messaging/platform + service owner.

**Inspection:**

1. Identify topic, consumer group, region, message type, backlog depth, and age of the oldest message. Compare producer ingress rate, consumer throughput, and error rate over the same window.
2. Cross-check consumer logs/traces, RDS/OSS/HTTP dependencies, thread pools, CPU/memory, connections, and recent deployments.
3. Inspect retry counts, dead-letter queue (DLQ), poison messages, message ordering, quotas, and load distribution across consumers.
4. Distinguish **producer spike**, **under-provisioned consumers**, **continuous consumer exceptions**, and **broker/queue faults**. Do not scale consumers blindly if RDS is the downstream bottleneck.
5. For a failing message, look it up via masked message ID/trace ID; never log full payloads containing PII or secrets.

**Mitigation:**

- If a newly deployed consumer version throws exceptions, rollback to a message-schema-compatible version and inspect the DLQ.
- If consumers are healthy but throughput-constrained, scale consumers within concurrency/partition/sharding and quota limits while watching downstream load to avoid shifting bottlenecks to RDS.
- For poison messages, isolate the specific message or apply standard DLQ/retry procedures, preserving evidence before reprocessing. Never purge an entire topic just to clear a backlog.
- If producers emit excessive volume, apply controlled business rate limiting or backpressure. Never shut down critical producers without policy authorization.
- For duplicate processing, enforce idempotency keys or inbox/dedup storage in handlers; **at-least-once delivery** can redeliver messages after timeouts or failed acks.

**Stop conditions:** unclear message semantics, risk of duplicate financial transactions, or plans to bulk-replay a DLQ untested in a safe environment. Escalate to the data owner/IC.

**Verification:** backlog age decreases steadily, consumer success rate and processing duration return within SLO, zero duplicate transactions occur, DLQ stops growing, and downstream workflows (e.g., emails/invoices) complete.

## 11. Runbook RB-SEC-ACCESS: Exposed AccessKey or Suspicious Access

**Trigger:** Security Center flags an AccessKey leak, ActionTrail records abnormal RAM activity, an unauthorized public OSS policy appears, unknown ECS instances launch, or spend spikes unexpectedly. **Owner:** security incident response + IAM + platform. **Severity:** typically high, depending on privileges and signs of exploitation.

**Within the first minutes:**

1. Open a dedicated **security incident**, restrict evidence access, and verify the alert source and identity from a **trusted administrative device**.
2. Identify credential type: AccessKey ID + Secret, console password/MFA, or temporary STS token. Leaking an AccessKey ID alone cannot sign API requests, yet you must still locate associated Secrets or tokens.
3. From RAM/Security Center/ActionTrail, record timestamps, RAM principal, region, anomalous APIs, source IPs, resource IDs, and succeeded actions. Never paste real AccessKey Secrets or tokens into tickets.
4. If an AK/SK is exposed and at risk of misuse, **disable the credential via supported mechanisms** immediately, coordinating with the owner if used in production. If account console recovery fails, follow Alibaba Cloud Support procedures.
5. Hunt for persistence: newly created RAM users/keys/roles/trust policies, security groups, ECS instances, STS API calls, OSS policies, jobs/runners, and cost anomalies. **Revoking the initial key does not undo actions already taken**.
6. Preserve forensic evidence, rotate credentials, rebuild compromised workloads from trusted images, and scope impacted data.

**Strictly avoid:** using the compromised credential to investigate, deleting suspected compromised hosts before capturing required evidence, sharing customer data in support channels, or declaring safety merely because alerts stop.

**Closure criteria:** compromised credentials are disabled, secondary access paths investigated, rogue resources remediated, core systems restored, data/cost impact assessed, and security owner sign-off recorded. If data exposure is possible, evaluate notification duties under applicable regulations and organizational policy.

## 12. Runbook RB-OBS-NODATA: Missing Telemetry, Alert Storms, or False Positives

Missing metrics/logs/traces does not prove a service is healthy. The cause may be a failed CloudMonitor agent, ARMS Java agent, LoongCollector, network drop, RAM permission loss, or SLS pipeline issue.

### 12.1. When telemetry stops arriving

1. Check synthetic probes, ALB health, and real user traffic to verify whether the application is still serving requests.
2. Inspect source configuration: agent process, application log output, container stdout, Collector status, Logtail/LoongCollector service, SLS Project/Logstore/endpoint, and quotas.
3. Inspect Collector error/queue/dropped metrics; for SLS, check source paths, parsers, ingest processors, RAM permissions, and retention.
4. Check recent rollouts/config edits, expired tokens/STS credentials, and VPC route/SG updates.
5. Open a **monitoring coverage gap** incident if critical systems lose observability; assign severity according to monitoring risk and user impact.

**Mitigation:** repair agent/config/permissions or rollback the telemetry-breaking change under approved access. Never permanently disable "no data" alerts. If switching to backup monitoring, document the metric source and confidence limitations.

**Verification:** expected services/targets emit fresh data, current timestamps match, SLS test queries return clean logs, ARMS traces link properly, dashboards refresh, and end-to-end notifications work.

### 12.2. When alerts repeat or produce false positives

1. Inspect the **rule expression, window, and actual sample size**, not error ratio alone. ARMS documentation advises reviewing alert event analysis and call counts because 1 failed request out of 1 total request yields a 100% error rate.
2. Confirm metrics continue updating with accurate account/region/service labels and timezones.
3. If one root incident generates many symptoms, use deduplication/merging by incident key while retaining alerts capable of flagging new, unrelated faults.
4. When silencing during maintenance, record owner, scope, duration, and reason; ensure re-enablement on schedule. Never suppress security or critical transaction alerts outside IC decisions.
5. Tune rules only after evaluating SLOs, baselines, and the **false positive vs. false negative** tradeoff, testing against historical or lab data.

**Verification:** fire a canary alert in a test environment, confirm primary/secondary on-call receive pages on target channels, verify escalation on non-ack and resolved notifications, and ensure rules are not deleted merely because they were noisy.

## 13. Runbook RB-COST-QUOTA: Cost or Quota Threshold Exceeded

**Trigger:** Expenses and Costs shows daily spend exceeding baseline, anomalies in EIP/bandwidth/SMS/ECS/RDS, Quota Center warns of approaching limits, or IaC automation fails due to quota errors.

1. Identify **account, region, service, resource ID, cost center**, spike onset time, and nearby changes. Distinguish actual billed charges, estimates, and delayed billing data.
2. Cross-check tags/owners, deployments, autoscaling activity, ECS instance counts, OSS storage/requests, network egress, log retention, and data transfer.
3. Check ActionTrail and IaC pipelines: is a retry loop duplicating resources or creating new instances after partial failures?
4. Assess whether the spend increase reflects legitimate demand, seasonal bursts, or unauthorized abuse (especially alongside Security Center alerts).
5. If excess resources are confirmed with an owner, run a **safe stop/delete workflow** after verifying data/snapshots and owner authorization; never delete RDS or storage purely due to a cost spike.
6. For quotas, first trim redundant requests/concurrency, reuse existing capacity, and submit a quota increase request per process. Never retry infinitely when APIs report quota exhaustion.

**Verification:** resource counts, usage trends, and projected spend return within approved budgets; backups/snapshots and service data remain intact; alerts/limits operate properly; and an investigation record is filed if abuse is suspected.

## 14. Runbook RB-REGION-DISRUPTION: Multi-Service Degradation in the Same Region/AZ

**Trigger:** unrelated services simultaneously fail in one region/AZ, while CloudMonitor system events, network reachability/synthetics, and service status indicate broad disruption. **Owner:** IC/Platform architecture + service owners. **Severity:** typically SEV1/SEV2 if customers are impacted.

**Never jump to a region-wide outage conclusion from a handful of alerts.** Before initiating failover:

- Check impact across multiple availability zones, ISPs/network paths, and services; verify across at least two independent observation points.
- Check published Alibaba Cloud service events, internal change timestamps, DNS/ALB/VPC errors, and RAM/STS permissions.
- Inventory **actual failover readiness**: do replicas in another AZ have capacity? Are RDS primary/standby and failover mechanisms healthy? Is OSS cross-region replication consistent? Could traffic shifting cause split-brain writes?
- Decide on failover based on agreed **RTO/RPO**, never forcing primary DB or DNS cutovers until data readiness is proven.
- If failing over, execute the rehearsed DR playbook and monitor error rates, latency, write consistency, duplicate events, and standby region costs.

**Stop conditions:** split-brain risk, unclear replication state, potential data loss during failover, or insufficient standby AZ/region capacity. IC and data owners must decide per policy.

**Verification:** synthetics succeed from multiple locations, traffic routes cleanly, dependencies are healthy, zero duplicate or lost writes occur, SLOs recover sustainably, and a dedicated failback plan exists rather than snapping back on the first green signal.

## 15. Escalation, communication, and change management during response

### 15.1. Incident status update template

During SEV1/SEV2, send updates on the committed cadence even when the root cause remains unclear. Internal update example:

~~~text
Incident: INC-2026-1129-01
Severity: SEV2
Service / Region: order-service / <region>
Start (UTC): 2026-11-29 05:00
Current impact: ~12% of order-creation requests returning 5xx over 10 minutes.
Observed evidence: ARMS 5xx + ALB logs; rollout started 04:55 UTC.
Mitigation: Rollout paused, verifying previous revision.
Next decision: If 5xx does not drop after two 5-minute windows, escalate to DBA.
Next update: 05:30 UTC
Incident commander: platform-oncall
~~~

All numbers here are **purely simulated**. External updates to customers/partners should describe impact and mitigation direction, avoiding unproven root-cause theories. Never disclose sensitive internal details such as tokens, AccessKeys, customer addresses, or raw database queries.

### 15.2. Decision milestones and accountabilities

| Milestone | Required action | Accountable |
|---|---|---|
| **T0 – Alert** | Ack, attach incident key, establish initial scope. | Primary on-call |
| **T0 + few minutes** | Assign SEV, customer impact, evidence sources, page responders if needed. | Incident commander |
| **After triage** | Prioritize one hypothesis; define mitigation with risks, rollback, and stop conditions. | Technical lead + owner |
| **After each change** | Before/after metrics, readiness state, decision to proceed or rollback. | Executor + scribe |
| **Upon breaching target time** | Upgrade severity/escalation, update communication plan. | IC |
| **When service stabilizes** | Verify against SLO, observe long enough, verify data scope. | Service owner |
| **Post-incident** | Report, corrective actions, review runbooks and alert rules. | IC + owner |

Milestones are not hardcoded by Alibaba Cloud products. Learners must substitute their organization's SLAs/OLAs, severity levels, and approved on-call schedules.

### 15.3. Change and rollback workflow during incidents

**Before changing:**

- Confirm account/region, resource ID, environment, current version, and authorized owner.
- Record hypothesis ("new version raises 5xx"), expected result ("5xx drops to baseline"), metrics to watch, stop point, and rollback version/procedure.
- For actions affecting data, security, or networking, obtain explicit approval and verify backup/failback readiness.

**During change:** execute via a single identified pipeline/runbook; prevent multiple operators from modifying the same resource concurrently. Save request IDs, logs, and anonymized command outputs. Pause unrelated deployments to reduce noise; never turn off monitoring.

**After change:** evaluate SLOs under representative traffic, inspect dependencies and other AZs, and confirm no retry storms, abnormal spend, or widened permissions occurred. If targets are missed after the set window, rollback if safe or escalate immediately.

### 15.4. Shift handoff between responders

An outgoing shift ending mid-incident must hand over **live operational state** rather than tossing over a list of links. A handoff brief should include: incident ID, SEV, primary hypothesis and evidence, changes already applied, pending conditions, at-risk systems, active decision-maker, silenced alerts with expiry timestamps, next planned actions, and rollback path.

The incoming responder must explicitly confirm reading and taking ownership; never mark an incident "resolved" simply because a shift ended.

## 16. Incident closure criteria and runbook improvement

### 16.1. Verify recovery; do not close merely because alerts cleared

An incident should transition to `Resolved` only when all criteria hold:

1. **User journeys:** real/synthetic requests for critical transactions succeed with adequate sample sizes across relevant user cohorts and AZs/regions.
2. **Error budget and latency:** error rate, p95/p99, throughput, and dependency latency stay within SLO over the **defined observation window**. Abnormally low traffic can mask errors.
3. **Infrastructure:** healthy backends, ready replicas, RDS connections, disk/network, queue lag, and related metrics stabilize with no recurring trigger conditions.
4. **Data and security:** no data loss or corruption detected, exposed keys/policies remediated if applicable, and residual risks assessed.
5. **Monitoring:** metrics/logs/traces and notification routes are fully functional; any silenced rules are re-enabled on schedule.
6. **Documentation:** timeline, operators, changes, and before/after outcomes recorded; open follow-ups filed with owners and due dates.

**Recovery** means the system serves users normally again. **Resolution** means the incident is formally closed with verification. **Root cause identified** is a separate engineering conclusion; never delay user recovery solely to finish deep root-cause analysis.

### 16.2. Blameless postmortem

After SEV1/SEV2 or significant near-misses, produce a report structured as follows:

| Section | Required details |
|---|---|
| Summary | What happened, affected services/regions/AZs, and user scope. |
| Timeline UTC | First signal, alert, ack, mitigation, recovery, resolution; timestamp sources. |
| Customer impact | Failed transactions, outage duration, SLO/error budget burn; data limits noted. |
| Trigger | Release, config, load shift, cloud event, or other evidenced factor. |
| Contributing factors | Architectural risks, slow/noisy alerts, missing capacity, missing permissions/logs, stale runbooks. |
| What went well | Accurate detection, safe mitigation, effective coordination/communication. |
| What to improve | Alerts, permissions, testing, rollback, communication, docs, and training. |
| Action items | Specific tasks, owners, due dates, verification criteria. |
| Open questions | Unverified items, missing data, and follow-up investigation plans. |

Distinguish **direct triggers** from **systemic conditions** that turned a small fault into a major outage. For instance, "pod OOMKilled" is a symptom; systemic causes may include a post-release memory leak combined with zero spare capacity and missing predictive memory alerts.

### 16.3. Measuring response process quality

Reliable runbooks must be **drilled**, measured, and refined. Track these metrics:

- **MTTA (mean time to acknowledge):** time from alert firing to authorized responder acknowledgment.
- **MTTD (mean time to detect):** time from agreed incident start signal to system detection; do not confuse with time from alert to ack.
- **MTTR / time to restore:** time from impact onset to verified service recovery under a consistent definition; report percentiles alongside averages.
- **Alert precision:** share of alerts requiring genuine action, tracking noisy and duplicate alerts.
- **Coverage:** share of services/SLIs/critical paths with alerts and runbooks; count of alerts lacking owners/runbooks.
- **Runbook usability:** failures caused by missing permissions, broken links, invalid commands, or unclear stop conditions.
- **Escalation effectiveness:** rate of timely acks, missed schedule hops, and missing fallback contacts.
- **Change failure:** mitigations that worsened impact or rollbacks yielding unexpected outcomes.
- **Cost impact:** spend/bandwidth increases from incidents or responses; verify cleanup of lab resources and capacity scale-down.

## 17. Hands-on exercise: building and rehearsing an alert-driven runbook

**Scenario:** `shop-platform` runs ALB → ACK `order-service` → RDS MySQL, shipping logs to SLS and monitoring via ARMS and CloudMonitor. After a rollout at 10:00, 5xx rises, pods restart, and DB connections fluctuate. This exercise uses simulated data and lab resources; never intentionally disrupt production.

### 17.1. Simulated drill dataset

| UTC time | Signal | Significance to verify |
|---|---|---|
| 10:00 | CI marks deployment revision `v1.8.4` complete. | Potential related change, but not yet proven root cause. |
| 10:03 | ARMS reports 5xx = 7% / 5m across 800 requests. | Sufficient sample to assess impact; check payment/checkout. |
| 10:04 | ALB healthy backends drop from 8 to 5. | Subset of pods may be unready or failing probes. |
| 10:05 | ACK reports 3 pods in `CrashLoopBackOff`. | Inspect `--previous` logs and release config. |
| 10:06 | RDS connections climb from 400 to 720, DB CPU 58%. | Unclear whether root cause or effect of retries/connections. |
| 10:08 | On-call acks, opens `INC-LAB-42`, assigns provisional SEV2. | Assign roles and select top hypothesis. |
| 10:12 | Application logs show startup exception from a missing environment variable. | Config/revision error hypothesis strengthens. |
| 10:15 | Rollout paused; revision rollback proposed. | Verify schema/migrations and post-checks first. |
| 10:23 | Synthetic checkout succeeds, 5xx down to 0.3%, backends 8/8. | Recovery signal present; continue observation. |

### 17.2. Learner tasks

1. Write an **ARMS/CloudMonitor 2.0 or SLS** alert rule for 5xx including minimum traffic volume, window, severity hint, `team/service/env/region` labels, `runbook_url`, and on-call notification.
2. Draft the incident record with timeline, estimated impact, and rationale for **why SEV2 fits** the evidence; state conditions to escalate to SEV1 or downgrade to SEV3.
3. Run a **read-only** diagnostic flow using lab dashboards/logs: ALB health, ACK pods/events/previous logs, ARMS error rates, and RDS metrics. Formulate at least two competing hypotheses and the evidence separating them.
4. Select a safe mitigation: pause rollout and rollback to the latest known-good release (in lab); document preconditions, schema migration risks, and reversal steps.
5. Observe two post-change metric windows; verify real order creation flows, pod readiness, ALB health, RDS connections, and traffic volume.
6. Draft a **5-line status update** for stakeholders: impact, known facts, current actions, next update time, and accountable owner.
7. Simulate **SLS dropping logs while the app still serves traffic**; propose a no-data alert and fallback monitoring procedure.
8. Summarize the postmortem: actions to reduce MTTA, add environment-variable preflight checks, and test rollbacks pre-release.

### 17.3. Evaluation criteria

- **Evidence-based triage:** does not blame the DB solely from rising connections; uses timelines and multiple signals to establish causality.
- **Actionable alerting:** specifies owner, impact level, sample volume guard, runbook link, and clear escalation.
- **Controlled mitigation:** defines post-conditions, stop conditions, and rollback without destructive probing.
- **Measured recovery:** compares before/after SLOs, traffic volume, and synthetics instead of relying on alerts auto-clearing.
- **Security hygiene:** keeps credentials, payment data, and PII out of logs, tickets, and examples.
- **Continuous improvement:** postmortem lists action owners, deadlines, and acceptance criteria.

## 18. Production runbook readiness checklist

- [ ] Service inventory, accounts, regions, SLIs/SLOs, critical journeys, and owners are up to date.
- [ ] Alert rules specify clear names, severities, evaluation windows, minimum sample floors, labels, `runbook_url`, and dashboard links.
- [ ] Dedupe/merge/silence policies, notifications, on-call fallbacks, and escalations are tested.
- [ ] Runbooks carry versions, maintainers, recent drill dates, and least-privilege lookup permissions.
- [ ] Alert and impact verification precedes every production change.
- [ ] Dedicated branches cover ALB/HTTP, ACK, ECS, RDS, OSS/RAM, messaging, security, no-data, and cost/quota.
- [ ] Every change step states hypothesis, expected result, stop condition, approval, and rollback path.
- [ ] Changes affecting data, access policies, networks, failovers, or deletions enforce proper approval gates.
- [ ] Timelines, incident keys, stakeholder updates, and shift handoff logs are maintained.
- [ ] Recovery is verified via synthetics, SLOs, representative traffic, and logs/traces/metrics.
- [ ] Silenced alerts are restored; primary and fallback monitoring remain operational.
- [ ] Major SEVs conclude with blameless postmortems, measurable action items, and re-drilled updated runbooks.

## Official documentation references

The references below help verify console layouts, signals, and behaviors across Alibaba Cloud services. Check product editions, regions, and access permissions before operating on live resources.

1. [Alibaba Cloud CloudMonitor 2.0 – Alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/alert-rules-cms-2-0): rule conditions, levels, labels, annotations, and runbook links (updated 2026-09-20).
2. [Alibaba Cloud CloudMonitor 1.0 – Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule): resource rules, effective periods, mute periods, and contact groups (updated 2026-08-18).
3. [Alibaba Cloud CloudMonitor 2.0 – Notification policy](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/cms-2-0-notification-policy): routing, on-call schedules, and time-based notifications.
4. [Alibaba Cloud SLS – Alert management](https://www.alibabacloud.com/help/en/sls/alert-management/): deduplication, merging, silencing, and incident handling (updated 2026-06-02).
5. [Alibaba Cloud SLS – Notification policy](https://www.alibabacloud.com/help/en/sls/notification-management/): alert policies, action policies, on-call, and notification channels (updated 2026-06-10).
6. [Alibaba Cloud ARMS – Alert event analysis](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/alarm-event-analysis): analyzing false positives, metric windows, and request volume.
7. [Alibaba Cloud ACK – Pod troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting): `Pending`, `CrashLoopBackOff`, image pulls, probes, and `OOMKilled` (updated 2026-10-15).
8. [Alibaba Cloud ACK – Alert management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alert-management): Kubernetes application events and metrics.
9. [Alibaba Cloud ALB – Troubleshoot health check errors](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors): backend health checks, port/path/network, CPU, and service state (updated 2026-09-23).
10. [Alibaba Cloud ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): healthy/unhealthy thresholds and documented fail-open behavior.
11. [Alibaba Cloud ALB – Common error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description): distinguishing 502/503 and `upstream_status`.
12. [Alibaba Cloud ECS – Monitor and troubleshoot ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/identify-and-troubleshoot-instance-issues): diagnostics, resource metrics, and system events (updated 2026-07-16).
13. [Alibaba Cloud OSS – HTTP 403 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): `AccessDenied`, bucket policies, RAM/STS, and endpoints (updated 2026-05-07).
14. [Alibaba Cloud RAM – Troubleshoot access denied](https://www.alibabacloud.com/help/en/ram/support/how-to-troubleshoot-an-access-denied-error): policy types, explicit/implicit deny, and permission diagnosis (updated 2026-10-13).
15. [Alibaba Cloud OSS – Authorization through RAM policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): permission scopes and impact of deny policies.
