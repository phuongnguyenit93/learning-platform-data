# Operational Handover and Production Support Readiness Criteria

## 1. Context: successful deployment does not equal operational readiness

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build Alibaba Cloud applications spanning accounts and RAM, VPC, ECS, OSS, databases, ACK, containers, serverless, and event integration. Scalable, secure, observable, and cost-controlled architecture is the overarching goal. Within the **Operations and Change Management** chapter, a system is considered *production ready* only if **the receiving team can sustain and restore the service within agreed bounds**, even when the original builders are unavailable.

End-to-end scenario: a development team just finished `orders-api` in Java/Spring Boot, pushed container images to **Alibaba Cloud Container Registry (ACR)**, and deployed three replicas on **Container Service for Kubernetes (ACK)**. The API receives traffic via **Application Load Balancer (ALB)**, uses **ApsaraDB RDS/PolarDB**, stores receipts in **Object Storage Service (OSS)**, and emits events to **ApsaraMQ**. Functional tests and `kubectl rollout status` both pass. Yet:

- Nobody knows who is on call when p99 latency spikes at midnight.
- Alerts route solely to the email of a developer who switched teams, with no escalation.
- Daily database backups exist, yet **nobody has ever tested a restore**.
- Deployment workflows can roll back images, yet schema migrations are incompatible with older releases.
- Runbooks say only "check logs", omitting log groups, dashboards, access permissions, or mitigation steps.
- Cloud accounts and gateways risk quota exhaustion, budget overruns, or certificate expiration with zero named owners.

That is an **operational handover gap**, distinct from ordinary code bugs. This lesson covers assessing **operational readiness**, building handover artifacts and practices, organizing production support, establishing **Go/No-Go** gates, and validating readiness through drills.

### Learning outcomes

After this lesson, you can:

1. Distinguish **readiness review**, **operational handover**, **go-live**, **hypercare**, and **steady-state support**.
2. Build a **service catalog** capturing owners, regions, resources, data flows, dependencies, runbooks, and criticality.
3. Define **SLIs/SLOs, error budgets**, alert thresholds, on-call schedules, RACI, and verified escalations.
4. Design dashboards, logs, metrics, traces, alerts, and **No data** handling on Alibaba Cloud.
5. Prove deployment pipelines enforce least privilege, approved changes, and **tested rollbacks**.
6. Assess backups, restores, RPO/RTO, failure domains, disaster recovery, security, quotas, and costs.
7. Author a **runbook with safe verification commands**, incident/change templates, acceptance checklists, and a hypercare plan.
8. Execute production-like drills, separating **complete paperwork** from **proven operational capability**.

Cloud services, editions, console features, and SLAs vary by **region, account, version, and time**; the minutes, thresholds, and handover timelines below are **learning templates to calibrate**, not commitments by Alibaba Cloud or any organization.

## 2. Handover milestones: who owns what, and when?

| Milestone | Meaning | Mandatory deliverables |
| --- | --- | --- |
| **Design/operability review** | Verify architecture supports observability, fault isolation, recovery, access control, and cost control | ADRs, threat model, draft runbook, dependency map, initial SLOs. |
| **Pre-production readiness review** | Evaluate evidence before opening live customer traffic | Readiness checklist, test results, DR drill evidence, on-call test, go/no-go risks. |
| **Go-live / cutover** | Shift traffic or enable feature for real users | Change ticket, approver, change window, baseline, rollback triggers, on-call coverage. |
| **Hypercare** | Heightened post-launch monitoring period with active dev collaboration | Tracking dashboard, error log, hotfix path, hypercare exit decision. |
| **Steady-state support** | Operations team takes over incident coordination/on-call and routine changes | Clear owners, rehearsed runbooks, tested alerts, dated open-item backlog. |
| **Decommission** | Service retired; permissions and resources cleaned safely | Data retention, secret/role removal, audit archive, billing shutdown plan. |

**Handover does not mean "developers have zero responsibility".** Shared SRE/DevOps ownership models are common: platform maintains shared infrastructure while service teams own business logic and agreed on-call duties. Make clear **what is transferred**, which actions receivers tested, and how to re-engage builders if runbooks fall short.

### 2.1. Two separate approvals

- **Release approval:** does the feature satisfy business requirements, tests, and change controls to receive traffic?
- **Production support approval:** who holds the pager, is telemetry sufficient to detect and recover within SLO, can data stores actually restore, and are access permissions provisioned?

A build passing all tests and image scans **can still receive a No-Go** if on-call coverage or restore plans are missing. Conversely, a fully staffed operations team cannot launch a feature lacking business sign-off.

## 3. System scope and dependency map

Handover begins by defining service boundaries. For `orders-api`, an order-creation request traverses:

```mermaid
flowchart LR
    C["Web/mobile client"] --> A["ALB / WAF"]
    A --> I["Ingress / Service on ACK"]
    I --> P["Spring Boot orders-api<br/>3 Pods"]
    P --> R["RDS / PolarDB<br/>transactions"]
    P --> O["OSS<br/>invoice artifacts"]
    P --> M["ApsaraMQ / MQ"]
    M --> W["Async worker<br/>fulfillment"]
    P -. "Metrics + traces" .-> AR["ARMS / Managed Prometheus"]
    P -. "Logs" .-> SL["SLS"]
    R -. "DB diagnostics" .-> DB["DAS / RDS metrics"]
    A -. "Edge logs" .-> SL
    AR --> ON["On-call / incident"]
    SL --> ON
```

**Dependency maps must capture both upstream and downstream paths.** If ApsaraMQ accepts messages while consumers stall, the API may return `202` swiftly even though orders never complete. If RDS or OSS fails, responders must know whether to return errors, pause writes, queue requests, or allow stale reads.

### 3.1. Dependency and failure-mode table

| Component | Role | Failure modes to hand over | Responder questions |
| --- | --- | --- | --- |
| ALB/WAF | HTTP ingress and routing | Edge 5xx, TLS expiration, unhealthy targets | Are all clients impacted or only one listener/zone? |
| ACK nodes/Pods | Runs application workloads | `OOMKilled`, `CrashLoopBackOff`, bad HPA, node pressure | Ready Pod counts, image digest, requests/limits, events? |
| ACR | Serves approved images | Image pull failures or expired registry tokens | Are new Pods in `ImagePullBackOff`? Which digest/tag? |
| RDS/PolarDB | Transactional data store | Connection exhaustion, slow SQL, locks, failover | Target RPO/RTO, backups/PITR, connection counts, schema version? |
| OSS | Object storage | `AccessDenied`, wrong endpoint, quota, missing objects | Versioning/retention enabled? Which objects do DB rows reference? |
| ApsaraMQ | Asynchronous messaging | Backlog, retries, DLQ, duplicates | Idempotency/dedup, oldest message age, safe replay? |
| RAM/KMS Secrets Manager | AuthZ/secrets | `AccessDenied`, secret rotation and stale caches | Is the app using the right identity and valid credentials? |
| CloudMonitor/ARMS/SLS | Observability | Missing targets/logs, broken alert routes | Is monitoring blind or is the service genuinely failing? |

Never write "RDS has HA" as sufficient proof: document **instance/edition**, zones, HA mode, backup policy, connection limits, failover behavior, and whether app retries/idempotency work cleanly. **Managed services reduce operational toil; they do not outsource data and application accountability to the cloud vendor.**

### 3.2. Pinning down failure domains and data ownership

For every dependency, record:

- Region and zones, VPC/vSwitches/security groups, public/private paths, hostnames, and TLS ownership.
- **Availability zone** and **region** boundaries: multi-zone designs still face region-wide risks.
- Data owner, PII classification, storage location, retention, and encryption keys/secrets.
- Timeouts/retries/circuit breakers/bulkheads; graceful fallback vs. fail-closed behavior.
- Expected **end-to-end** RPO/RTO, not just single-RDS backup specs.
- Escalation contacts: internal teams vs. Alibaba Cloud support tickets.

## 4. Service catalog: minimum handover record

A service catalog should be lookup-ready within minutes without relying on **tribal memory**:

| Attribute | `orders-api` example | Required evidence/links |
| --- | --- | --- |
| Name and tier | `orders-api` / Critical Tier 1 | Service page, transaction impact, owner. |
| Business owner | Order flow owner | Approved SLA/SLO. |
| Engineering owner | Orders dev team | Source repo, ADRs, schema/API contracts. |
| Production owner | Platform/SRE + app on-call | Pager schedule, escalation, runbooks. |
| Environment | Prod/Staging, region, and account | Protected account ID, resource groups/tags. |
| Workload | ACK cluster/namespace, image digest, replicas | GitOps manifests, ACR repo, rollout history. |
| Entry points | ALB DNS, listeners, and routes | ALB runbook, TLS cert owner. |
| Dependencies | RDS/PolarDB, OSS, ApsaraMQ, RAM/KMS | Dependency map and owner contacts. |
| Observability | ARMS dashboard, Prometheus, SLS, ALB logs | Scoped URLs, alert list, last test date. |
| Data protection | Backup jobs, restore drills, RPO/RTO | Drill report, backup location, retention. |
| Release/rollback | CI/CD pipelines and GitOps repo | Runbook, permissions, last verified rollback test. |
| Security | RAM roles, image scans, secret rotation, net policies | Access reviews, exceptions, owners. |
| Cost/capacity | Budget owner, quotas, autoscale caps | Cost dashboard, alert thresholds. |
| Lifecycle | Go-live date, next readiness review | Sign-off record and open risks. |

**Catalogs must never store credentials.** Store only **secret names/references**, role names, or links to access-controlled procedures. Never put tokens, kubeconfigs, AccessKey Secrets, passwords, or customer data on handover pages.

### 4.1. Sample Git metadata

Illustrative file (without altering module navigation/menus):

```yaml
service: orders-api
tier: critical
businessOwner: commerce-ops
engineeringOwner: team-orders
productionOwner: sre-orders
environment: production
alibabaCloud:
  region: ap-southeast-1
  compute: ack
  namespace: orders
  dependencies: [alb, rds, oss, apsaramq]
deployment:
  sourceOfTruth: gitops
  rollbackRunbook: https://docs.example.invalid/runbooks/orders-rollback
observability:
  dashboard: https://grafana.example.invalid/d/orders
  logs: https://logs.example.invalid/orders
  tracing: https://trace.example.invalid/orders
support:
  schedule: orders-primary
  escalation: platform-secondary
  runbook: https://docs.example.invalid/runbooks/orders
recoveryObjectives:
  rpoMinutes: 15
  rtoMinutes: 60
reviewedAt: "2026-11-29"
```

The `example.invalid` domains, team names, and RPO/RTO figures are **hypothetical**. RPO/RTO targets must be approved and proven via drills rather than copied as boilerplate. Keep sensitive account info out of public Git repos; use private repositories with review gates.

## 5. RACI, on-call schedules, and support tiers

**RACI** clarifies who executes (*Responsible*), who holds final accountability (*Accountable*), who advises (*Consulted*), and who stays updated (*Informed*). Every activity needs **one clear A**, never every team marked A.

| Activity | Dev/Service team | SRE/Platform | Security | DBA/Data | Business owner |
| --- | --- | --- | --- | --- | --- |
| Investigate API p99/5xx | **R** | **A/R** | I | C | I |
| Code fixes, hotfixes | **A/R** | C | C | C | I |
| Deployments/change windows | **R** | **A/R** | C | C | I |
| RDS recovery and data accuracy | C | R | C | **A/R** | I |
| IAM/secret incidents | R | R | **A/R** | C | I |
| Approve RPO/RTO and business impact | C | R | C | C | **A** |
| Budget/quotas and cloud optimization | C | **A/R** | C | C | I |
| Major release traffic go/no-go | R | R | C | C | **A** |

This is an **example matrix**: organizations may assign service owners A for API faults and SREs A for platform faults. What matters is explicit agreement reflected in schedules, tickets, and bridges rather than guessing from job titles.

### 5.1. Live on-call configuration

Alibaba Cloud **ARMS Alert Management** supports **on-call schedules**, **notification policies**, and **escalation policies**. Schedules select active responders; notification policies route alerts by labels/severity across phone/SMS/email/DingTalk or supported channels; escalation policies forward unacknowledged alerts to backup tiers. See [ARMS Schedule Management](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-scheduling-policies).

Mandatory handover checks:

1. Primary, backup, and escalation contacts; business/after-hours rules, timezones, and PTO coverage.
2. Every P1 alert has **the right owner**, valid channels, and a **live end-to-end delivery test** to the responder—not just clicking a generic "Send" test button.
3. Unacknowledged alerts escalate automatically after the policy timeout; verify schedules, phone/email validity, and receiving rights.
4. Maintenance silences carry narrow scope and expiry—never global indefinite silences. Per [ARMS Notification Policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies), **silence policies take precedence over notification policies**.
5. Alerts include service, environment, severity, symptom, dashboard link, and **runbook URL**, omitting unnecessary raw logs or PII.
6. Shift handoffs follow a checklist: unresolved incidents, open changes, capacity risks, and escalation contacts.

An on-call roster sitting in Excel without tested ARMS contacts and permissions **fails readiness**.

### 5.2. Incident tiers and response targets

| Internal severity | Examples | Illustrative response target | Escalation path |
| --- | --- | --- | --- |
| **SEV-1** | Ordering API unavailable, data loss, or suspected compromise | Acknowledge ≤5 minutes | Incident commander + primary/secondary + business owner. |
| **SEV-2** | 5xx/p99 breaching SLO for major traffic, DB performance loss | Acknowledge ≤15 minutes | Primary on-call + service engineer + DBA if needed. |
| **SEV-3** | Localized feature degradation with workaround | Within on-call hours / ticket | Service team, prioritized by impact. |
| **SEV-4** | Hardening improvements or non-user-facing alerts | Backlog | Owning team. |

These targets are **learning examples**, not Alibaba Cloud SLAs. Critically, **time to acknowledge** differs from **time to resolve**; clicking "ack" does not end an incident.

## 6. SLOs, SLIs, and error budgets before go-live

A **Service Level Indicator (SLI)** measures service quality from the user's perspective. A **Service Level Objective (SLO)** is a measurable target. An **error budget** is the allowable unreliability before exhausting the period's target. Business and engineering must agree on SLOs rather than treating raw CPU KPIs as user experience.

### 6.1. Example service contract

For `POST /api/orders` (order placement):

- **Availability SLI:** share of valid requests succeeding per business rules, separating expected 4xx client errors from 5xx.
- **Latency SLI:** share of **successful requests** completing end-to-end within ≤800 ms.
- **Illustrative SLO:** at least 99.9% of valid requests succeed within 800 ms over a 30-day rolling window.
- **Completeness SLI** for MQ: share of accepted orders completing downstream fulfillment before business deadlines, not just HTTP `202`.
- **Freshness SLI** for async read models: sync lag before updates appear in customer queries.

**Never sum p95s across dependencies** to estimate end-to-end p95, and never average Pod p99s for service p99; use proper histograms or raw distributions. At 10 requests/hour, a daily 99.9% SLO lacks statistical validity—ensure adequate sample counts and matching evaluation windows.

### 6.2. Calculating error budget

Given **1,000,000 valid requests over 30 days** and a 99.9% success SLO, the request-based error budget is:

```text
Allowed bad requests ≈ 1,000,000 × (1 - 0.999) = 1,000
Observed bad requests = 650
Remaining budget ≈ 350 bad requests
```

This is a **request-count budget**; never blindly convert it to 43.2 minutes of downtime when traffic varies across hours. For a separate latency SLO, calculate budget over requests exceeding 800 ms using the defined **denominator**; one request can breach multiple SLIs at once.

### 6.3. Minimum required alerts

| SLI/target | Actionable alert | Corroborating checks |
| --- | --- | --- |
| Availability/error budget | High error-budget burn rate across fast and slow windows | Request rate, 5xx, status codes excluding valid client errors. |
| Latency | Sustained HTTP p95/p99 elevation on critical routes | ALB `request_time`, ARMS traces, DB client time, traffic. |
| ACK availability | Ready replicas below minimum, Pod CrashLoop/OOMKilled | Kube-state metrics, Pod events, rollout status. |
| DB | RDS CPU/connection saturation, slow SQL/lock waits, or backup failures | ApsaraDB/DAS, HikariCP metrics, backup job status. |
| Message processing | Rising queue depth/age, retries/DLQ | ApsaraMQ console/metrics, consumer logs, idempotency. |
| Storage/data | OSS 4xx/5xx, disk/capacity/certificate/quota nearing limits | CloudMonitor, access logs, cost/quota dashboards. |
| Observability | Lost scrape targets, stalled SLS ingestion, broken trace sampling | Target discovery, log volume, alert pipeline health. |

**Different fault classes carry different severities and routes**: technical warnings without immediate user impact can route to tickets instead of waking responders. Curb alert fatigue via grouping, deduplication, notification policies, and tracking false-alert rates.

## 7. Observability: a new responder must trace faults within minutes

On Alibaba Cloud, an observability stack commonly spans:

| Layer | Tool | Signals / requirements |
| --- | --- | --- |
| App requests/traces | **ARMS Application Monitoring / Trace Explorer** | Routes, p95/p99, error counts, slow traces, downstream spans, service/version tags. |
| App/JVM & containers | **Managed Service for Prometheus + Grafana** | QPS, latency histograms, GC pauses, heap, Hikari pending, Ready Pods, CPU throttling. |
| Cloud resources | **CloudMonitor** | ECS/ALB/RDS/OSS metrics, quota/capacity events, availability. |
| Logs | **SLS** (plus ALB/Ingress logs if enabled) | Correlated trace IDs, exception classes, UTC timestamps, request status, zero secrets. |
| DB diagnostics | RDS/PolarDB monitoring, DAS/slow SQL | Active sessions, locks, slow queries, buffer/connection pressure. |
| Events/changes | ACK events, release logs, **ActionTrail**, GitOps history | Rollout timestamps, role actions, config edits, restarts/scaling. |
| Operations cases | **CloudOps Orchestration Service (OOS) Operation Center** | Track OpsItems and scoped automation linked to issue owners. |

OOS provides **Operation Center** to manage OpsItems by status and resource; OOS templates automate repetitive operations under approvals and prior testing. Having OOS does not replace incident runbooks or change reviews. See [OOS Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) and [OOS overview](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos).

### 7.1. Minimum dashboard for a Java API

Place primary panels on one `orders-api / production` page:

1. **SLO bar:** request rate, error rate, p95 and p99 latency, affected request counts.
2. **Rollout state:** image digest, release version, desired/ready replicas, HPA scaling, deploy annotations.
3. **Saturation:** CPU cores/quota throttling, container memory/OOM, GC pauses, worker threads, Hikari active/pending/max.
4. **Dependencies:** DB SQL/locks/connections, OSS errors, ApsaraMQ backlog/age.
5. **Edge:** ALB health/target 5xx, upstream response time, request time.
6. **Observability health:** scrape `up`/series count, SLS log ingestion, alert delivery status.

CPU under 50% **does not prove the API is unblocked**: requests may be stalling on RDS/connection pools, external APIs, or MQ. Put **user-facing service experience** at the top before drilling down into resource metrics.

### 7.2. Illustrative PromQL

With Spring Boot Actuator/Micrometer Prometheus classic histograms, metrics often appear as `http_server_requests_seconds_*`. Verify exporter versions, labels, and histogram buckets first; ARMS/OpenTelemetry may emit different metric names.

```promql
# Requests/second, assuming label application=orders-api:
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m]))

# 5xx percentage:
100 *
sum(rate(http_server_requests_seconds_count{
  application="orders-api",status=~"5.."
}[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m])), 1e-9)

# p95 seconds, aggregated across Pods from histogram buckets:
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",uri="/api/orders"
    }[5m])
  )
)
```

This ratio tracks **HTTP 5xx**; if an API returns HTTP `200` on business failures, add a dedicated business SLI. During sparse traffic, 5-minute p95 swings widely; check `_count` alongside logs/traces.

### 7.3. Correlation and monitoring verification

Standardized log fields:

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "service": "orders-api",
  "environment": "production",
  "route": "/api/orders",
  "traceId": "78fc2c9ddedc46d583bc65e214a20111",
  "severity": "ERROR",
  "errorType": "DbConnectionTimeout",
  "durationMs": 1400,
  "pod": "orders-api-example-7d54"
}
```

Dummy data only. Keep tokens, `Authorization` headers, passwords, PII payloads, and full SQL parameters out of SLS/traces. Use **Trace ID** for log/trace correlation—never as a Prometheus label (cardinality explosion).

Readiness demands an **intentional test**: send a traced test request, verify it appears across ALB/ARMS/SLS (within instrumentation/sampling settings), and fire a test alert confirming on-call receipt. If metrics show **No data**, inspect pipeline/target discovery rather than assuming the service is healthy.

## 8. Handing over deployment, change, and rollback workflows

Every production release needs a **source of truth**, approver, changelog, canary strategy, observation criteria, and rollback path. On ACK, GitOps/Argo CD or controlled CI/CD both must record **image digests** and approved states.

### 8.1. Controlled deployment model

```mermaid
flowchart TD
    A["PR + code review + CI tests"] --> B["Build OCI image + SBOM + scan"]
    B --> C["Push ACR, record immutable digest"]
    C --> D["Create change ticket + deployment plan"]
    D --> E{"Preflight gates PASS?"}
    E -->|No| N["No-Go + record blockers"]
    E -->|Yes| F["Approval + backup checkpoint"]
    F --> G["Canary / small traffic cohort"]
    G --> H{"SLO + business checks PASS?"}
    H -->|No| R["Rollback / contain + incident log"]
    H -->|Yes| I["Progressive rollout"]
    I --> J["Post-deploy validation + hypercare"]
```

### 8.2. Sample change record

| Field | Content |
| --- | --- |
| Change ID/owner | `CHG-2026-1129-ORDERS`, coordinator and executor |
| Scope | `orders-api`, ACK namespace `orders`, region, and impact paths |
| Diff | Git commit, image digest, manifest diff, DB migration ID |
| Why | Business reason, CVE patch, performance fix, or feature |
| Risk | Dependencies, blast radius, data compatibility, migration locks |
| Preconditions | SLO baselines, verified backups, spare replicas/DB connections, on-call ready |
| Rollout | Canary 5% → 25% → 100% across agreed watch windows and approvals |
| Stop conditions | Breached 5xx, p99, DB errors, backlog, or business invariants |
| Rollback | Prior digest, manifest commit, schema/data handling post-migration |
| Verification | Dashboard/trace/SLS links, synthetic order checks, Ready Pod counts |
| Communication | Stakeholders/support, bridge, UTC start/end timestamps |
| Decision | Approver, accepted residual risk, post-deploy sign-off |

**Canary percentages are illustrative**; do not assume ALB/Ingress always supports exact percentage splits. Where only replica-based rolling updates apply, define matching gates and measure live results. **Image rollbacks never undo database writes**; rely on backward-compatible migrations, feature flags, or data-repair plans.

### 8.3. Safe read-only status commands on ACK

```bash
# Run only with read kubeconfig scoped to the target cluster/namespace and required RBAC.
kubectl -n orders get deploy orders-api -o wide
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders describe deploy orders-api
kubectl -n orders get events --sort-by=.lastTimestamp

# Verify live image digest in container runtime:
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

These commands are **diagnostic**. Under GitOps, avoid running raw `kubectl rollout undo` in production when Argo CD will immediately reconcile back; perform rollbacks in the **Git source of truth** or via approved break-glass procedures. If the older image digest carries an exploited CVE, never blindly revert to vulnerable bits—prepare a hotfix or security-approved mitigation.

### 8.4. Minimum rollback runbook

1. Halt rollout/traffic shifts via the deployment tool; alert the incident commander if impact grows.
2. Confirm the fault is **release-induced** using before/after telemetry, ruling out concurrent DB/provider incidents.
3. Verify schema compatibility, queues, completed writes, and external side effects: can we roll back without losing data?
4. Select an **approved digest/manifest** or disable a feature flag; never pull mutable `latest` tags.
5. Execute via the authoritative path (GitOps revert/rolling rollout), watching Pod readiness and ALB target health.
6. Test business flows: create order, read order, MQ publish, OSS object; check 5xx/p99 and zero duplicates.
7. Log timestamps, operator, impact scope, and outcomes; file follow-ups for root cause.

An **unrehearsed rollback plan** is only a hypothesis; practice at least on staging/prod-like clusters with realistic DB schemas and routing.

## 9. Backups, restores, and disaster recovery: prove it with a restore test

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured backward in time from an incident to the last protected state. **Recovery Time Objective (RTO)** is the maximum tolerable time to restore **service capability** to agreed levels. Targets may differ within one service: order transactions demand tight RPO, whereas regenerable report files tolerate longer windows.

**Backup completed does not equal restore succeeded.** Backups missing keys, binlogs, retention, or upstream dependencies can fail when recovery matters most.

### 9.1. Data protection matrix

| Data/resource | Protection strategy | What must be rehearsed? |
| --- | --- | --- |
| RDS/PolarDB transaction records | Automated full/log backups, PITR per edition and policy | Restore into a **new/test** instance; verify permissions, schema, data, and duration. |
| OSS invoices/receipts | Bucket versioning, retention/lifecycle, replication if required | Restore prior object version; verify metadata and DB links. |
| ACK manifests/CRDs | GitOps repo + ACK Backup Center for cluster resources/PVCs | Restore resources/app in test namespace/cluster; safely remap endpoints/identities. |
| PVCs/disks/stateful workloads | Snapshots/Cloud Backup per storage class | Mount PVC, start app, verify consistency and restored records. |
| MQ events | Durable storage, retries, DLQs, offset/ack policies | Replay without duplicate business writes or dropped orders. |
| Configs, secret refs, KMS | IaC + Secrets Manager, key recovery policies | Re-provision configs/roles; verify app reads secrets without plaintext exports. |
| ACR artifacts | Immutable tags/digests, replication/retention, signed images | Pull approved image in recovery region. |

### 9.2. Alibaba Cloud specifics to verify

**ACK Backup Center** supports backing up and restoring Kubernetes app resources and volumes matching storage capabilities. Restores face limits around cluster/Kubernetes versions, CSI drivers, and pre-existing objects; current guides note **restores do not overwrite existing same-named resources**. Know your target namespace, naming conflicts, and storage/network endpoints before declaring DR. [ACK Docs: Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster).

**ApsaraDB RDS for MySQL** offers multiple backup restore options. PITR requires retaining both **data backups and log backups/PITR** over the target window. Full-data restores normally provision a **new RDS instance** rather than overwriting live production; plan post-restore data sync, app reconfiguration, and cutover. [RDS Docs: Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).

**OSS versioning** preserves prior object versions across overwrites/deletes, yet **may be disabled by default**. Versioning increases storage/billing, and lifecycle rules can permanently purge old versions. Check restore permissions, version IDs, encryption keys, and retention. [OSS Docs: Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/).

**Never claim RPO/RTO purely from cloud product brochures**: without a DR drill, targets remain unproven hypotheses. Measure from incident declaration until a user completes an end-to-end transaction against accurate data.

### 9.3. Sample restore drill

1. Pick a **restore point** on dummy or anonymized data; record UTC timestamp and checksum/row counts.
2. Restore RDS into an **isolated test instance**, never touching live data or overwriting production.
3. Restore/deploy test ACK workloads from manifests and PVC backups; verify image digests, registry pulls, secrets/RAM roles, and network routes.
4. Recover a versioned OSS object and verify DB ↔ OSS linkage.
5. Send test order create/read calls; verify MQ processing, consistency, and zero duplicates.
6. Measure actual **time to recover** and **data loss window**; compare against approved RTO/RPO.
7. Document manual steps, missing permissions, data reconciliation, incurred costs, and fixes.

Sample drill report:

```text
Drill ID: DR-ORDERS-2026-11
Source: staging / sanitized data
Start (UTC): 2026-11-29 03:00
Target RPO / RTO: 15 min / 60 min (illustrative)
Restore point: UTC timestamp + backup ID
Restored RDS: isolated test instance
Restored app: ACK namespace dr-test
Integrity checks: record count, sample checksum, OSS links
User-journey checks: create/read order, async complete
Measured RPO / RTO: ... / ...
Failure modes / blockers: ...
Evidence location and approvers: ...
```

Keep passwords, connection strings with secrets, and customer data out of drill logs. Always **clean up test instances** afterward because restores incur instance and storage charges.

## 10. Security and access control before handover

The goal is not "grant admin so support moves faster", but **least-privilege access for defined tasks**, paired with a dedicated break-glass path for emergencies.

| Control | Required evidence | Red flag |
| --- | --- | --- |
| RAM roles/STS | Role list, resource-scoped policies, access reviews | CI using permanent root/owner AccessKeys. |
| KMS Secrets Manager | Secret names/owners, rotation policies, refresh tests | Plaintext passwords in Git/ConfigMaps or image layers. |
| ACK RBAC/ServiceAccounts | Namespace-scoped rights, `kubectl auth can-i` checks | Every developer/runner holds `cluster-admin`. |
| ACR image security | Digest-linked scan reports, SBOM/signing per policy | Deploying `latest` with unknown digest and no scan. |
| Network isolation | VPC, private endpoints, security groups, ingress/egress | RDS port exposed publicly without justification. |
| TLS/certificates | Domain owners, expiry monitoring, renewal/rollback plan | Certificates approaching expiry with no alerts/owners. |
| Logs/data privacy | Masked tokens/PII, SLS retention, restricted access | Logging raw `Authorization` headers or PII payloads. |
| Audit/change history | ActionTrail, Git commits, deploy audits, approval trails | Unable to trace who edited policies or images. |
| Vulnerability response | Patch SLAs, expiring exceptions, owners | Exploitable Critical CVEs left untriaged. |

**Break-glass** accounts/roles activate solely during severe incidents under proper approval/controls, full logging, strict expiry, post-use rotation/revocation, and post-incident review. Never wire break-glass access into daily pipelines or print passwords in handover docs.

### 10.1. Testing responder access paths

In normal operations, on-call responders need read access to dashboards, logs, events, deployment states, DB diagnostics, and tickets. Executing production changes—restarting Pods, editing ALB listeners, or triggering restores—requires explicit temporary elevation or approval gates.

Useful readiness test: have the incoming on-call engineer **access and diagnose a scenario using their own account**, without borrowing a developer's credentials. If IAM/RBAC or wrong console regions block log access, readiness **fails** even when documentation contains accurate links.

## 11. Incident response: repeatable handling when users are impacted

Responders need a repeatable workflow:

```mermaid
flowchart TD
    A["Alert or user report"] --> B["Triage: impact, time, route, region"]
    B --> C{"SEV level?"}
    C -->|SEV-1/2| D["Declare incident + commander + bridge"]
    C -->|SEV-3/4| E["Assign owner, ticket, and SLA"]
    D --> F["Stabilize / mitigate blast radius"]
    F --> G["Investigate metrics + traces + logs"]
    G --> H{"Mitigation effective?"}
    H -->|No| I["Escalate to owner/DBA/provider"]
    I --> G
    H -->|Yes| J["Verify user journey + data integrity"]
    J --> K["Communicate recovery"]
    K --> L["Postmortem + action items"]
```

### 11.1. Minimum roles during SEV-1

- **Incident commander (IC):** owns process, severity, priorities, and coordination; does not need to write code fixes.
- **Technical lead:** scopes fault, chooses mitigation, delegates safe changes.
- **Communications lead:** updates business, support, stakeholders, and customers when needed.
- **Scribe/timeline owner:** records UTC timestamps, hypotheses, actions, approvals, and outcomes.
- **Service/DB/platform/security SMEs:** join per symptom layer rather than dragging the whole org onto the bridge.

Small teams may combine roles, yet **no role may go unassigned**. Document explicit command handoff procedures when an IC's shift ends or they drop off.

### 11.2. Seven-step incident workflow

1. **Acknowledge:** confirm responder ownership so five engineers do not duplicate commands.
2. **Scope:** who is impacted, which routes/regions, since when, 5xx/p99/business failures vs. total traffic.
3. **Stabilize:** shed traffic or toggle feature flags safely, pause bad rollouts, stop retry storms. Never prioritize root-cause hunting while data loss continues.
4. **Investigate:** correlate ALB, ACK, ARMS, SLS, RDS/PolarDB, OSS, and ApsaraMQ. Form **falsifiable hypotheses** backed by metrics and traces.
5. **Escalate:** engage DB/platform/security owners or open Alibaba Cloud support tickets with region, resource IDs, error times, and sanitized diagnostics.
6. **Validate:** verify real business journeys post-mitigation, data integrity, queue backlogs, and error budgets; never close just because CPU dropped.
7. **Learn:** publish a blameless postmortem with owned/dated action items and update runbooks and alerts.

### 11.3. Sample incident notice

```text
[SEV-2] orders-api production, 2026-11-29 10:15 UTC
Impact: ~12% requests POST /api/orders return 5xx.
Start: 10:08 UTC. Regions: ap-southeast-1.
Incident commander: <role/contact> (do not publish personal phone publicly).
Current mitigation: pause release; investigate RDS connection saturation.
Next update: 10:30 UTC.
Evidence: dashboard, trace and logs (restricted URLs).
No credential or customer personal data in this notice.
```

Never announce "resolved" before verifying transaction success and data accuracy. When root cause is unknown, state **investigating** rather than guessing "RDS/Alibaba Cloud fault".

### 11.4. Standardizing runbooks with OOS

**CloudOps Orchestration Service (OOS)** turns recurring operations into **templates** and tracks OpsItems by state—for example, checking ECS/ACK inventory, collecting approved diagnostics, or running approval-gated workflows. High-risk actions (fleet restarts, deletes, restores, network openings) demand guardrails, approvals, and dry-runs/canaries; never auto-restart ECS nodes whenever CPU crosses 85% if doing so drops transactions or breaks quorum.

OOS does not replace change tickets. Templates must record **who ran them, when, under what permissions, inputs/outputs, and rollback paths**. Until safety is proven, keep human confirmation gates instead of running automated remediation everywhere.

## 12. Capacity, performance, quotas, and FinOps

A system running smoothly under test traffic without **peak load testing** is not production-ready.

### 12.1. Minimum capacity model

Measure workloads with realistic datasets and dependency footprints:

| Resource | Baseline | Alert thresholds and actions |
| --- | --- | --- |
| HTTP throughput | QPS, peak bursts, per-route mix | On high error-budget burn or rising queues, shed load or scale safely. |
| ACK CPU/memory | Requests/limits, p95 CPU, GC, throttling | Near Pod quota, check CPU-bound vs. dependency wait before scaling. |
| HPA/cluster | Min/max replicas, scale-out latency, allocatable node space | Check ECS/instance/GPU quotas and Pod Ready lead times. |
| RDS/PolarDB | Connections, TPS, slow SQL, lock waits, storage | Bound total `Pods × Hikari maximumPoolSize` within DB limits. |
| OSS | Object sizes/counts, request rates, egress costs | Watch retries, versioning/lifecycle, cross-region traffic. |
| MQ | Producer/consumer rates, backlog age, DLQ | Enforce idempotency and backpressure before scaling consumers. |
| ALB/TLS | Healthy targets, 4xx/5xx, network bytes, cert expiry | Watch backend readiness and listener caps. |
| Observability | Series count, scrape interval, SLS retention | Avoid metric cardinality or log volume explosions under peak traffic. |

### 12.2. Little's Law and queuing

Near steady state, **average concurrency ≈ average throughput × average latency**. An API receiving 200 requests/second at 0.25 s average latency holds roughly 50 concurrent requests in flight. This relationship governs **averages**, not p99. When a dependency saturates, scaling more Java Pods simply queues more requests against RDS, worsening latency.

### 12.3. Sample autoscaling bounds

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

This is an **illustrative example** requiring container CPU requests and a working metrics pipeline. CPU scaling alone misses DB/queue saturation; monitor connection pools, max sessions, queue age, and p99. Never enable HPA without **quota/node capacity headroom** and single-zone-failure readiness plans.

### 12.4. Proving cost governance

Before handover, verify:

- Tags/resource groups by service, environment, owner, and cost center; ALB/ACK/ECS/RDS/OSS/ARMS/SLS spend assigned to accountable owners.
- Budgets and anomaly alerts; teams know how to inspect bills by region, service, and tags where supported.
- Alerts on **quotas, disk, retention, and subscription renewals**; billing view permissions granted to right owners.
- Safe policies for **orphan resources** (test RDS restores, snapshots, OSS versions, idle ECS, image digests) without deleting audit/DR assets.
- Monthly efficiency reviews: peak vs. baseline utilization, cost per 1,000 requests, and SLO breaches.

**Backups/restores and game days** generate charges for temporary RDS instances, OSS storage, egress, and monitoring; budget for them explicitly rather than assuming "backups are free".

## 13. Operational readiness gate: Go / Conditional Go / No-Go

Gates matter only with **verifiable evidence, owners, and due dates**. Three severity tiers:

- **P0 / Hard gate:** missing item blocks production traffic unless an authorized formal emergency exception grants specific risk controls.
- **P1 / Required:** must pass before exiting hypercare; allows Conditional Go only if business/security/platform accept residual risk with a workaround and deadline.
- **P2 / Improvement:** may complete post-launch on schedule, still requiring an owner and review date.

| Check category | Acceptance criterion | Example tier | Evidence |
| --- | --- | --- | --- |
| **Ownership** | Engineering, business, production owners, and backup on-call assigned | P0 | Service catalog + tested on-call roster |
| **Business acceptance** | User journeys, API contracts, data integrity, and business sign-off | P0 | Test/UAT report |
| **Monitoring** | SLI dashboards, logs, traces, service-down/5xx alerts, live alert test | P0 | Dashboard links + alert delivery proof |
| **Incident handling** | SEV matrix, escalation, and core incident runbooks | P0 | Game day log + contact test |
| **Deployment safety** | Scanned artifacts/digests, change plan, canary, tested rollback | P0 | Pipeline logs + rollout/rollback drill |
| **Data protection** | Scoped backups; restore drill passed within approved RPO/RTO | P0 | Backup/restore drill report |
| **Security** | Least-privilege RAM/RBAC, secret management, TLS, zero open criticals | P0 | Access review + scan report |
| **Dependency readiness** | RDS/MQ/OSS failure modes, timeouts, retry/backpressure/idempotency clear | P0 | Fault-injection results/runbooks |
| **Capacity** | Peak load test, replica/quota headroom, autoscaling tested | P1 | Load test, HPA/DB capacity report |
| **Runbook quality** | New on-call executes diagnostic steps using own permissions | P1 | Shadow/on-call drill evidence |
| **Change management** | Change schedule, approvals, release notes, freezes, comms | P1 | Change ticket + approval log |
| **Cost ownership** | Budget owner, quota/renewal alerts, resource tags | P1 | Cost dashboard |
| **Hypercare** | Heightened support roster, exit criteria, backlog handover | P1 | Handover plan |
| **Documentation** | ADRs, dependency graph, APIs/schemas, dashboards, linked runbooks | P1 | Doc repository review |
| **Continuous improvements** | Recording rules, OOS automation, recurring chaos drills | P2 | Owned backlog |

### 13.1. Decision rules

```mermaid
flowchart TD
    A["Readiness review"] --> B{"Any P0 hard gate FAIL?"}
    B -->|Yes| N["NO-GO / escalate formal exception"]
    B -->|No| C{"Any P1 FAIL?"}
    C -->|No| G["GO: approve with evidence"]
    C -->|Yes| D{"Risk accepted + mitigation<br/>owner + deadline + extra monitoring?"}
    D -->|No| N
    D -->|Yes| E["CONDITIONAL GO + hypercare"]
    E --> F["Review open risks on deadline"]
```

**Never turn Conditional Go into a disguised No-Go bypass:** exceptions require explicit impact, expiry, and executive sign-off; P0 gaps like zero on-call coverage or unrestorable critical data must not be waived merely for launch deadlines.

### 13.2. Signals proving readiness beyond paper checklists

- An engineer **outside the dev team** diagnoses a fault using only their granted permissions and the runbook.
- A test alert fires, primary receives and acks, and non-ack escalates to secondary per rules.
- Canary deployment runs with live watch, trips stop/rollback on trigger, and leaves data uncorrupted.
- Isolated restore drill runs, measuring recovery duration and data loss **quantitatively**.
- Business owner confirms transactions recover with zero duplicates or stuck queues.
- OpsItem/change tickets carry owners, timestamps, approvals, and follow-up dates.

## 14. Phased handover workflow

### 14.1. Pre-handover preparation

The service team completes the service catalog, dependency map, dashboards, SLOs, runbooks, change/rollback docs, backup/restore drills, cost/ownership tags, and security evidence. SRE/platform verifies live access rights; business owners confirm impact tiers and RPO/RTO. Never let a passive "training slide deck" substitute for hands-on testing.

### 14.2. Walkthrough and shadowing

Illustrative sequence:

| Milestone | Activity | Owner |
| --- | --- | --- |
| T−14 days | Freeze runbook structure, baseline SLOs, list P0/P1 items | Service lead |
| T−10 days | Review architecture, IAM/RBAC, DB/queue dependencies | Service + SRE + Security |
| T−7 days | Restore drill and canary rollback on staging | SRE + DBA + Dev |
| T−5 days | On-call/alert routing test, shadow incident drill | Production owner |
| T−3 days | Review P0/P1 findings, quotas/budgets, support tickets | Go-live committee |
| T−1 day | Lock change window, baselines, contacts, decision log | Incident/change coordinator |
| T0 | Approved Go-live, track SLOs and business metrics | Release commander |
| T+1 to T+7 | Hypercare, incident watch, collect regressions | Service + SRE |
| T+7 | Exit hypercare if criteria met; transition to steady-state support | Production owner + Business owner |

Timelines are **examples**, not universal rules. Critical systems or complex data migrations need longer drills; minor releases may use streamlined controlled paths.

### 14.3. Hypercare: time-bounded heightened support with clear exit criteria

During hypercare:

- Maintain a shared dev/SRE war channel and roster; summarize incidents daily or by impact.
- Watch p95/p99, 5xx, MQ backlog, DB connections/locks, crash loops, cost spikes, and business feedback.
- Track **every open issue** via ticket, owner, severity, workaround, and due date.
- Audit real outputs: valid orders, payment/fulfillment states, and OSS artifact consistency.
- Taper off non-on-call intervention rights as ownership transfers cleanly to steady-state teams.

**Hypercare exit criteria** rely on measured data and explicit sign-off—zero unmitigated P0/P1s, SLOs met across the agreed window, updated runbooks/alerts, and on-call self-sufficiency without original builders—never merely "seven days elapsed".

## 15. Practical handover document templates

### 15.1. Production support acceptance form

```yaml
handover:
  service: orders-api
  environment: production
  reviewedAtUTC: "2026-11-29T10:00:00Z"
  decision: CONDITIONAL_GO # GO | CONDITIONAL_GO | NO_GO
  owners:
    business: commerce-ops
    engineering: team-orders
    production: sre-orders
    security: cloud-security
  evidence:
    serviceCatalog: "internal://catalog/orders-api"
    sloDashboard: "internal://grafana/orders"
    alertTest: "INC-TEST-001"
    backupRestoreDrill: "DR-TEST-004"
    rollbackTest: "CHG-TEST-014"
    accessReview: "SEC-REV-006"
    loadTest: "PERF-TEST-003"
  openRisks:
    - id: "OPS-024"
      severity: P1
      description: "Increase MQ backlog alert coverage"
      mitigation: "Manual queue dashboard review twice daily"
      owner: "sre-orders"
      dueUTC: "2026-12-05T00:00:00Z"
  signoff:
    releaseApprover: "<role>"
    supportApprover: "<role>"
    businessApprover: "<role>"
```

**This is a hypothetical record**. `internal://` values are placeholders, not actionable URIs. Keep tokens, RDS credentials, kubeconfigs, and customer data out of sign-off records. Capture genuine approvals and audit history in your ticketing/governance tool.

### 15.2. Complete symptom-driven runbook template

```markdown
# Runbook: orders-api 5xx increase after deployment

Owner: SRE Orders (primary), Team Orders (SME)
Severity: SEV-2; raise to SEV-1 if >50% of valid requests fail
Trigger: 5xx error ratio >2% for 10 minutes with traffic floor
Dashboards: <internal Grafana/ARMS link>
Logs/Traces: <restricted SLS/ARMS link>

## Safety
Do not delete RDS data, disable alarms globally, or print credentials.
If a rollback might reverse a database migration, escalate to DBA first.

## First five minutes
1. Acknowledge incident, record UTC time / impacted region.
2. Confirm request rate + error rate + p99 by route and version.
3. Check rollout/Pod Ready/ALB target health; identify recent change.
4. Check DB pool pending, RDS diagnostics, MQ backlog.
5. Notify incident commander if business impact is confirmed.

## Mitigation
If release-induced and schema compatible, revert approved GitOps
commit to previous signed image digest; monitor error rate and business flow.
Otherwise stop rollout / disable flag / escalate with evidence.

## Verify
Test create/read order and downstream processing with safe data.
Confirm p95/p99 and 5xx returned to agreed baseline.
Check no duplicate orders or stuck queue messages.

## Escalation
If unresolved after 15 minutes, page secondary/platform + DBA;
call vendor support with masked diagnostics when relevant.

## Close
Link incident, timeline, mitigation, postmortem and runbook revision.
```

**Runbooks must exclude unguarded destructive commands.** Include `kubectl get`, read-only queries, or approved OOS actions. Commands shifting traffic, scaling to zero, restoring, or deleting data require preconditions, approvals, rollbacks, and audit trails.

### 15.3. Evidence and decision tracker template

| ID | Criterion | Status | Evidence | Owner | Due date |
| --- | --- | --- | --- | --- | --- |
| RDY-01 | On-call alert delivery and escalation PASS | PASS | `INC-TEST-001` | SRE Orders | — |
| RDY-02 | RDS restore within RTO/RPO | PASS | `DR-TEST-004` | DBA | — |
| RDY-03 | ACK rollback + schema compatibility | PASS | `CHG-TEST-014` | Team Orders | — |
| RDY-04 | MQ backlog alert and playbook | OPEN/P1 | `OPS-024` | SRE Orders | 2026-12-05 |
| RDY-05 | Critical CVE/secret scan | PASS | `SEC-REV-006` | Security | — |

In real systems, statuses must **link to verifiable artifacts and test runs**, not just self-checked PASS text.

## 16. Hands-on exercises and drills

Run exercises strictly in **sandbox ACK/RDS/OSS/ApsaraMQ environments** under valid permissions. Never inject faults into production, expose real data, or execute unapproved restores, traffic cuts, or IAM changes. Watch resource costs and clean up lab environments afterward.

### Exercise A — Draft service catalog and RACI

1. Trace request flow from ALB to Java API, RDS/PolarDB, OSS, and ApsaraMQ; label region/zones/VPC.
2. Fill the catalog table (owners, tier, dependencies, SLOs, runbooks, links, image digest, data protection).
3. Build a RACI for SEV-1 incidents, normal releases, DB restores, security incidents, and quotas/budgets.
4. Ask someone **uninvolved in building it** to find the right dashboards/logs and owners within 5 minutes; note gaps.
5. Confirm zero credentials or customer data appear in the docs.

### Exercise B — Verify alerting and on-call

1. In test, configure ARMS/Prometheus alerts for a demo service and a mock on-call schedule.
2. Trigger a controlled test fault (e.g., 5xx endpoint) and measure **MTTD** (time to detect) and **MTTA** (time to acknowledge).
3. Intentionally leave primary unacknowledged during the drill and verify escalation reaches secondary per policy.
4. Clear the fault, verify recovery notifications, and close the incident cleanly.
5. Intentionally halt monitoring and verify **missing target/no-data** alerts fire rather than treating blank charts as healthy.

### Exercise C — Deploy and rollback drill

1. Build two safe images, tag by commit, record ACR digests, and prepare staging manifests plus business smoke tests.
2. Deploy canary version B with a toggleable test fault; measure error rate/p99 and business success.
3. Upon tripping rollback triggers, execute rollback **through GitOps** or approved release process; verify Pod `imageID` and schema compatibility.
4. Measure rollout halt time, SLI recovery time, and identify sent messages or committed DB writes not undone by image rollback.
5. Evaluate whether a new responder can run the recovery purely from the runbook without developer coaching.

### Exercise D — Backup and restore measuring RPO/RTO

1. Seed dummy orders and OSS objects with timestamps/checksums; back up RDS/PVCs in test.
2. Restore RDS into an **isolated instance** from backup; restore ACK manifests/PVCs into a test namespace.
3. With OSS versioning on, recover a previous object version and verify readability.
4. Check order records, attachments, MQ processing, and data consistency; record measured RPO/RTO.
5. Document manual steps, missing permissions, DB schema/version mismatches, and extra costs. Never mark PASS before verifying business integrity.

### Exercise E — After-hours game day

1. Simulate users reporting **orders hanging at 02:00 UTC** even as HTTP returns `202`. Seed a test queue backlog.
2. Have on-call inspect API p99, MQ queue age/DLQ, consumer errors, DB locks, and recent releases.
3. Require the IC to classify severity by **business impact**, not HTTP status alone.
4. Propose mitigations: temporarily throttle order intake, scale consumers safely, stop retry storms, handle DLQ/manual reconciliation without reckless duplicate replays.
5. Log timeline, stakeholder updates, action items, and runbook edits discovered during the drill.

### Exercise acceptance checklist

- [ ] Service catalog and failure-domain map complete with owners/RACI/escalation.
- [ ] SLOs and dashboards track request rate, errors, latency, Pods, DB, and MQ; verified navigable by on-call.
- [ ] Test alerts delivered to right responders and escalated on timeout with evidence.
- [ ] Staging/prod-like rollback executed via source of truth without breaking data/schemas.
- [ ] Restore test executed with **measured** RPO/RTO and business-flow validation.
- [ ] Runbook is safe, explicit on permissions, initial checks, read commands, escalation, and closure criteria.
- [ ] RAM/RBAC/secrets/image digests, capacity/quotas, and budget owners reviewed.
- [ ] GO/NO-GO or CONDITIONAL GO decision recorded with risks/owners/approvals, waiving zero P0s arbitrarily.
- [ ] Independent receiver completes at least one scenario unassisted.
- [ ] Test resources/credentials cleaned up; audits and postmortem linked.

## 17. Self-check questions

1. Why is passing `kubectl rollout status` insufficient proof of production readiness?
2. How do operational handover and business release acceptance differ, and who approves each?
3. A developer goes on leave while all alerts email only them: does a complete RACI matrix fix this?
4. When an API returns `202` yet thousands of orders sit unprocessed, what SLI is missing beyond HTTP availability?
5. How many bad requests does a 99.9% SLO over one million requests permit, and why not blindly convert it to downtime minutes?
6. If p99 spikes while CPU sits at 40%, which ACK/ARMS/RDS panels should you inspect next?
7. Why should a P0 "missing restore test" never become an open-ended Conditional Go?
8. How do RTO and RPO differ? Can a daily backup satisfy a 15-minute RPO?
9. ACK Backup Center restores Kubernetes manifests, so why check RDS/OSS/MQ and network endpoints separately?
10. Under GitOps, why is manual `kubectl rollout undo` rarely a durable rollback?
11. Why do schema migrations and event side effects complicate rollbacks beyond swapping image digests?
12. If `up=0` fails to fire because a target vanished from discovery, what else must be checked?
13. Why should responders not receive `cluster-admin` even for emergencies?
14. What belongs in a SEV-1 notice, and why omit raw logs containing PII?
15. Is ending hypercare simply after seven days enough? List data-driven exit criteria.
16. Contrast a safe operational runbook with a script auto-restarting every ECS whenever CPU crosses a threshold.
17. A DR restore takes 90 minutes against a 60-minute RTO: mark "PASS" or "FAIL", and what actions follow?
18. A 5xx alert paged on-call, yet no recovery notification arrived: where should operations investigate?
19. Why does a successful RDS restore still leave end-to-end order placement unproven?
20. A service has owners, dashboards, and backups, yet nobody has SLS/ARMS read permissions on night shifts: which readiness area failed?

## 18. References

Consult official documentation tailored to **edition, region, SDK/ACK version, and deployment timing**:

1. [Alibaba Cloud ARMS — Application monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — application health, traces, JVM, slow SQL, and diagnostics.
2. [Alibaba Cloud ARMS — Schedule Management](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-scheduling-policies) — on-call schedules and routing.
3. [Alibaba Cloud ARMS — Notification policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies) — matching, silences, grouping, and escalation.
4. [Alibaba Cloud SLS — Alert OpsCenter](https://www.alibabacloud.com/help/en/sls/overview-of-alert-opscenter) — incident management and alert routing.
5. [Alibaba Cloud OOS — What is OOS?](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos) — Operations as Code and tasks/templates.
6. [Alibaba Cloud OOS — Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) — OpsItems, triage, and work statuses.
7. [Alibaba Cloud OOS — Monitoring and alerting](https://www.alibabacloud.com/help/en/oos/user-guide/application-management-monitoring-alarm-best-practices) — CloudMonitor application groups and alerts.
8. [Alibaba Cloud ACK — Application troubleshooting FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications) — debugging Pods/Deployments, events, and logs.
9. [Alibaba Cloud ACK — Application backup and restore](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — restore conditions and limitations.
10. [Alibaba Cloud ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/backup-center-overview) — YAML/PVC/volume backups, migration, and DR.
11. [Alibaba Cloud ACK — Backup Center FAQ](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/faq-about-the-backup-center) — restore restrictions and network/SLB details.
12. [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — data/log backups and PITR.
13. [Alibaba Cloud OSS — Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — protecting object versions and billing.
14. [Alibaba Cloud OSS — Lifecycle for object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — retention and permanently deleted versions.
15. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, rollout history, and readiness.
16. [Google SRE — Service Level Objectives](https://sre.google/workbook/implementing-slos/) — SLIs/SLOs, error budgets, and alerting.
17. [Google SRE — Incident response](https://sre.google/workbook/incident-response/) — incident roles, triage, communication, and postmortems.
