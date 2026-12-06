# Defining Downtime and Availability Requirements

> **Chapter: Selection Criteria.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; then practice traffic shifting, health checking, release observability, maintaining data compatibility, and rolling back on Kubernetes or cloud platforms. The first step in choosing the right strategy is to **turn the "zero-downtime deployment" requirement into measurable and verifiable metrics**.

## 1. Why Must Requirements Be Locked In Before Choosing a Strategy?

Two systems running on the same Kubernetes cluster may require two different deployment approaches:

- An internal admin portal is allowed a 10-minute outage after business hours. Recreate may be suitable because it is simple and saves resources.
- A 24/7 payment API must continue accepting requests during updates. It requires keeping concurrent versions running or shifting traffic to a ready environment; Recreate usually does not meet this requirement.
- A high-traffic system is about to change its risk scoring algorithm. Even if downtime is not allowed, immediately shifting 100% of users to the new version is still too dangerous. Canary can help limit the blast radius while evaluating the release.

Therefore, before asking "should we use Rolling Update or Blue-Green?", answer the following:

1. **Who** is impacted if the service goes down or degrades?
2. **How long** is an outage permitted during a single deployment and across the entire measurement period?
3. **What percentage** of users/requests can be impacted, and for how long?
4. **How fast must the service recover** when the new version fails, and is any data loss acceptable?
5. Do **infrastructure, application, data, and routing** actually support that target?

No deployment strategy guarantees "zero downtime" by name alone. Availability is the result of the entire chain: application, replicas, health checks, load balancing, database, resource capacity, and rollback procedures.

## 2. Properly Defining "Downtime" from the User's Perspective

**Downtime** is the period during which a service fails to meet the committed level of functionality for its intended users. The measurement scope must be agreed upon, because "Pod is Running" does not mean "customers are completing transactions successfully."

| Impact Type | Example During Deployment | How Should It Be Recorded? |
| --- | --- | --- |
| Complete outage | All requests return errors or fail to connect | Start time, end time, number of affected requests/users |
| Partial outage | One region or 5% of users receive errors | User scope, error rate, affected feature group |
| Quality degradation | API still returns 200 but p95 latency rises from 200 ms to 3 s | Latency SLI and permitted threshold |
| Loss of business functionality | Page loads, but orders cannot be created | Synthetic tests/business transactions, not just HTTP health |
| Dropped sessions/long-lived connections | WebSocket drops or in-flight jobs are terminated when Pods stop | Session drop rate, reconnect/retry capability, number of failed tasks |
| Planned maintenance downtime | Announced temporary pause during a maintenance window | Rules for counting toward SLO/SLA must be agreed upon in advance |

It is important to distinguish **service-wide downtime** from the **impact of a single release**. A deployment might not take the entire service down, yet still increase the error rate for a subset of users; this case must still be tracked.

### 2.1. Locking the Measurement Scope

For each service, explicitly document:

- **Critical user journeys:** for example, login, order creation, payment, order lookup; do not lump all endpoints together if their criticality differs.
- **Users and serving regions:** internal or public, single-region or multi-region, business hours or 24/7.
- **Measurement point:** externally through the Ingress/load balancer and business-level tests; internal Pod metrics are used for supplementary diagnostics.
- **Scenarios to count:** connection loss, HTTP 5xx, timeouts, excessively slow responses, data errors, or requests requiring retries.
- **Time window:** per release, per day, a 30-day cycle, and peak load periods.

For example, with an order creation API, an HTTP 200 response containing "unable to save order" is still a business failure. Conversely, some HTTP 4xx responses caused by invalid input data may not count as service availability errors; classification rules must be agreed upon.

## 3. Translating Requirements into SLIs, SLOs, and Error Budgets

- **SLI (Service Level Indicator):** an actual quality measurement, such as the ratio of valid requests processed successfully, p95 latency, or payment completion rate.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a time period, for example, "99.95% of valid order creation requests succeed over 30 days."
- **SLA (Service Level Agreement):** a service commitment with commercial consequences or terms if unmet; not every system has a formal SLA.
- **Error budget:** the allowable margin of error under the SLO. This is the budget for **all** sources of error, including deployments, infrastructure incidents, and external dependencies, provided they fall within the SLI scope.

For a request-based SLI:

```text
Availability = number of successful eligible requests / total eligible requests
Error budget (requests) = total eligible requests × (1 - SLO target)
```

For a time-based availability SLI, assuming a **30-day cycle = 43,200 minutes**, the equivalent downtime budget is:

| Availability Time SLO | Maximum Downtime in 30 Days |
| --- | ---: |
| 99.5% | 3 hours 36 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19.2 seconds |

**Interpretation note:** the table is a conversion from a **time-based** SLO, not a license to take the service down for that many minutes per release. For request-based SLOs, traffic volume varies by hour, so the error budget cannot be accurately converted into minutes of downtime from the SLO percentage alone.

For example, a service with a 99.9% time-based SLO only has a 43-minute 12-second budget over 30 days. If four Recreate deployments each cause a 10-minute outage, releases alone consume roughly 40 minutes—nearly exhausting the budget before even accounting for network faults, database issues, or unexpected incidents.

### 3.1. Separating Period-Wide Targets from Per-Release Limits

An operational specification may include:

| Metric | Example Requirement | Implication for Deployment Approach |
| --- | --- | --- |
| Availability SLO | ≥ 99.95% of valid requests succeed every 30 days | Must measure from live traffic; every release must stay within the error budget |
| Complete outage per release | Zero tolerance for service-wide inability to accept requests | Eliminates Recreate for this online traffic path |
| Localized impact | Error increase no more than 0.2 percentage points above baseline over a 5-minute observation window | Requires per-version metrics and rollout halt thresholds |
| Latency | p95 of the order creation flow ≤ 500 ms during version transition | Must verify load capacity of remaining replicas |
| Recovery after a bad release | Revert traffic/version in ≤ 5 minutes | Requires a rehearsed rollback mechanism |
| Data loss | RPO = 0 for confirmed transactions | Must be guaranteed at the data tier, not just by swapping container images |

The numbers in the table are **examples for writing acceptance criteria**, not universal standards for every service. Product, operations, and data owners must agree on realistic thresholds.

## 4. Distinguishing Downtime, RTO, RPO, and Rollback Time

These terms are often used interchangeably, yet they answer different questions:

| Term | Question to Answer | Example |
| --- | --- | --- |
| **Deployment downtime** | How long is the service unavailable to customers during a normal release? | Must not take the entire service down |
| **RTO — Recovery Time Objective** | After an incident, what is the latest by which the service must be restored to an acceptable level? | RTO ≤ 5 minutes for release failures |
| **RPO — Recovery Point Objective** | During data recovery, how much data at most can be lost, measured in time? | RPO = 0 for committed transactions |
| **Rollback time** | From the decision to revert until the old version/traffic path serves stably, how long does it take? | Switch back to the previous target group in ≤ 2 minutes |
| **Detection time** | From when an error occurs until the system detects it and a decision is made, how long does it take? | Alert after 2 consecutive observation windows |

Fast rollback is part of achieving RTO, but **RTO also includes detection time, decision time, execution, and recovery verification**. Rolling back application code also does not automatically restore data that was written incorrectly or destroyed by a migration.

For strict requirements, measure actual recovery time from the most recent drill. A ready-made rollback command that takes 15 minutes waiting to pull images, warm caches, or update routing will not meet a 5-minute RTO.

## 5. Technical Factors Determining Whether Availability Targets Are Met

### 5.1. Replicas and Spare Load Capacity

Rolling Update typically requires at least two ready replicas for an online service; a single replica **can** be updated without downtime if new Pods are allowed to start before old Pods are deleted, sufficient resources exist, and traffic is routed properly, though it remains an availability weak point.

Setting `maxUnavailable: 0` prevents a Deployment from proactively reducing available Pods during a Rolling Update, but does not eliminate application errors, node failures, or resource shortages. Setting `maxSurge: 1` requires room for one extra Pod; if the cluster cannot schedule a new Pod, the rollout may stall.

Blue-Green requires resources to run both the old and new environments concurrently during the transition phase (potentially nearly doubling the workload's compute footprint). Canary requires a set of new-version Pods or environment and the ability to split traffic by percentage or target group.

### 5.2. Health Checks and Connection Lifecycle

In Kubernetes:

- **Readiness probe:** signals that a Pod is eligible to receive new requests. A Pod with a running process that has not yet connected to essential dependencies may still not be Ready.
- **Startup probe:** gives slow-starting applications an appropriate window before other probes are fully enforced.
- **Liveness probe:** detects an unrecoverable process that needs restarting; liveness should not be used to decide whether a Pod should receive traffic immediately upon startup.
- **Graceful shutdown:** upon receiving SIGTERM, the application stops accepting new work, finishes/delegates in-flight work, and closes connections within a reasonable `terminationGracePeriodSeconds`.
- **Load balancer draining:** the Ingress/gateway/LB side must stop sending new requests to a backend leaving service and properly handle active connections. EndpointSlice updates and load balancer changes have propagation latency.

"Pod Ready" should not be used as the sole measure of availability. Proper probes, error rate/latency monitoring, and real transaction testing through the user access path are all required.

### 5.3. Cross-Version Compatibility and Data State

In Rolling Update or Canary, **the old and new versions usually serve simultaneously**. Blue-Green also requires the ability to revert to the old version if errors are detected. Therefore:

- APIs, message formats, and event formats must have a compatibility phase; old consumers must still be able to read data written by new producers, or a clear transition strategy must exist.
- Database migrations should follow **expand → migrate/backfill → contract**: add backward-compatible new structures, gradually transition applications/data, and only drop old structures once rollback is no longer needed.
- Background jobs, queue consumers, sessions, and caches must be reviewed separately; shifting HTTP traffic does not automatically shift or stop these tasks.
- RPO is protected through storage design, transactions, replication/backups, and recovery procedures; Pod replacement strategies do not guarantee RPO.

If an incompatible schema change forces all writers to stop, downtime may be a hard physical constraint even with Blue-Green. In that case, either redesign the migration or agree on a maintenance window.

### 5.4. Routing and Observability

To shift traffic safely, you must know which version traffic is going to and whether that version is healthy. Minimum metrics include: request rate, error rate, latency, saturation (CPU, memory, connection pools), business errors, queue lag, and database health. During a Canary release, **metrics must be segmented by version/traffic cohort** so errors in a small group are not masked by system-wide averages.

Plain Kubernetes Rolling Update replaces Pods sequentially and distributes traffic across Ready endpoints; it **does not guarantee exact 5%/95% traffic routing as desired**. Controlling Canary via traffic percentages typically requires an Ingress/gateway, service mesh, or progressive delivery mechanism supporting weighted routing.

## 6. Comparing Strategies by Downtime and Availability Requirements

| Strategy | Expected Disruption When Operated Properly | Additional Resources | Key Risk Scope and Requirements | Best Suited When |
| --- | --- | --- | --- | --- |
| **Recreate** | Service gap occurs because the old version stops before the new one starts | Low; usually does not require two versions running simultaneously | Impacts the entire service during version swap; rollback may also cause downtime | An acceptable maintenance schedule exists, simplicity is needed, or two versions cannot run simultaneously |
| **Rolling Update** | Can be near-zero downtime given sufficient replicas, capacity, readiness, and draining | Temporary increase per `maxSurge` | Multiple versions coexist; bugs may surface gradually as the new version receives traffic | Multi-replica services, backward-compatible changes, continuous updates at moderate cost |
| **Blue-Green** | Can shift with near-zero downtime once Green is healthy; stale connections, TTLs, or LBs still require handling | High: maintaining two environments/workload groups | All-at-once cutover can affect many users; fast revert to Blue if data remains compatible | Full environment testing is needed prior to cutover, fast switch/revert is required, and resource cost is acceptable |
| **Canary** | Can be near-zero downtime; bugs in the new version only affect the test traffic group if orchestrated properly | Additional workloads plus routing/observability infrastructure | Limits blast radius step-by-step, though rollout and rollback are more complex | High-risk changes, high traffic volume, decisions need to be backed by production metrics |

**There is no single best choice for every scenario.** Recreate can satisfy the SLO of a system permitted maintenance windows; Rolling Update can fail if capacity is lacking; Blue-Green cannot fix an incompatible migration; Canary is meaningless if errors from the canary group cannot be measured separately.

### Quick Selection Rules Based on Requirements

1. **Is a service-wide outage allowed during release?** If yes and operational risk is small, consider Recreate within an approved maintenance window.
2. **If downtime is not allowed, can two versions run concurrently?** If not yet, resolve data, session, or resource compatibility before choosing Rolling/Blue-Green/Canary.
3. **Are there enough replicas and spare resources for incremental updates?** If yes, Rolling Update is usually a reasonable starting point.
4. **Is a fully tested new environment needed before taking traffic, along with fast revert capability?** If yes and budget permits, consider Blue-Green.
5. **Does change risk require limiting the user cohort and observing via metrics?** If yes, consider Canary with weighted routing and clear traffic ramp-up/ramp-down rules.

Every answer must be tied to measurements and infrastructure conditions, not a gut feeling that one strategy is "safer."

## 7. Example Implementation of Requirements on Kubernetes

Suppose the `orders-api` has a 30-day SLO of 99.95%, cannot accept a service-wide outage during release, runs three replicas, and the cluster has room for one extra Pod. An initial Rolling Update configuration could look like this:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/orders-api:2.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Implications for availability requirements:

- `maxUnavailable: 0`: the Deployment only advances while maintaining the required number of available Pods, under normal operating conditions.
- `maxSurge: 1`: allows running at most one extra Pod during the update; CPU, RAM, quotas, and Pod scheduling headroom must be planned.
- `readinessProbe` and `minReadySeconds`: prevent sending traffic to an unready version too early; the `/readyz` endpoint must reflect real serving readiness.
- `terminationGracePeriodSeconds`: gives the application time to handle SIGTERM and finish in-flight requests. The application and load balancer **must still implement graceful shutdown/draining**; declaring the duration does not do this automatically.

This is an illustrative configuration and does not include Service, Ingress, HPA, PDB, or application-specific deployment configs. Even when a rollout reports success, SLIs must still be measured from the user side. `PodDisruptionBudget` primarily applies to voluntary evictions such as node drains; it does not replace Deployment `maxUnavailable` during a Rolling Update.

You can monitor and roll back to a previous version using:

```bash
kubectl rollout status deployment/orders-api --timeout=5m
kubectl rollout history deployment/orders-api
kubectl get pods -l app=orders-api -o wide
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=5m
```

Only run `rollout undo` when rollback conditions are met; a previous revision must still exist. After rolling back, you must still verify errors, latency, data, and critical transaction flows; `rollout status` only confirms Kubernetes rollout status.

With **Blue-Green**, instead of replacing Pods within the same Deployment, maintain two workload groups, run Green through health checks and synthetic tests, then switch the Service/Ingress/LB to Green. To revert, switch routing back to Blue if Blue is still healthy and data remains compatible. With **Canary**, maintain Stable and Canary, routing e.g. 5% → 20% → 50% → 100% based on metrics; exact ratios require a router that supports them and cannot be inferred from Pod counts alone.

## 8. Setting Stop and Rollback Criteria Before Release

A deployment plan is only viable when conditions to advance, pause, or revert are defined **upfront**.

| Phase | Checks | Action If Not Met |
| --- | --- | --- |
| Pre-release | Baseline error rate/latency stable, sufficient replicas and spare resources, old version still recoverable, compatible migration | Do not release; fix missing conditions |
| New version startup | Startup/readiness succeed, synthetic tests pass through the expected access path | Do not shift additional traffic |
| Traffic shift / Canary ramp | Compare error rate, latency, failed transactions, and saturation across old and new versions; observe sufficient traffic | Pause traffic ramp, investigate, or roll back |
| Post-cutover | User transactions succeed, long-lived connections do not drop abnormally, queues and data stay in sync | Revert to old version/path if still compatible; trigger data recovery plan if needed |
| Completion | SLO and per-release limits remain satisfied, timestamps, metrics, and decisions are logged | Record incident/consumed error budget and improve for next time |

Hypothetical example for a Canary API:

```text
Conditions to ramp from 5% to 20%:
- At least 10 minutes elapsed and enough requests for statistically meaningful metrics.
- Canary 5xx error rate and business error rate do not exceed baseline
  by more than 0.2 percentage points within the agreed observation window.
- Canary p95 latency does not exceed 500 ms.
- No migration errors, data loss, or sustained queue lag growth.

Rollback conditions:
- Critical error threshold breached, OR
- SLI degrades across two consecutive observation windows, OR
- Data discrepancy detected / critical transactions fail to complete.
```

These thresholds are examples. Under low traffic, seeing "0 errors in 10 minutes" does not prove the new version is safe; sufficient sample size or supplementary synthetic tests are required. Never increase traffic simply because Pods are Ready.

**Key takeaway on rollback:** if the new version has already written data in a structure the old version cannot read, immediately shifting traffic back can worsen failures. A rollback plan must account for both versions' read/write capabilities, background job states, and how to handle already-generated data.

## 9. Three Selection Scenarios

### Scenario A — Internal Admin Portal

The application is only used during business hours, has up to a 15-minute maintenance window at night, runs a single replica, and has zero access demand during maintenance. The new version requires completely stopping the old process.

**Recommendation:** Recreate within the agreed window, accompanied by post-start verification and a revert plan. Measure the actual time from stopping service until admin transactions resume; leave buffer in case the new version fails to start. Explicitly confirm whether maintenance is excluded from the SLO/SLA.

### Scenario B — Continuously Operating Order API

The API has three replicas, enough resources for one extra Pod, requires no service-wide outage, and can sustain two application versions connected to the database concurrently. The release primarily contains minor bug fixes.

**Recommendation:** Rolling Update with readiness probes, draining, spare capacity, and transaction success rate monitoring. Use an appropriate `maxUnavailable` limit; rehearse rollback. If deployment causes business errors even while Pods are healthy, halt or revert based on metrics.

### Scenario C — Major Change on a System with Millions of Requests

The system has a strict SLO, cannot afford a service-wide outage, is changing its pricing algorithm, and needs evaluation on live traffic. Infrastructure supports traffic splitting, granular per-version monitoring, compatible data, and sufficient resources.

**Recommendation:** Canary with staged traffic ramps and rollback thresholds. Only expand when comparisons of error rate, latency, and business outcomes are sufficiently reliable. If the core requirement is testing the entire new environment prior to a single switchover and needing very fast revert capability, Blue-Green is a worthwhile alternative; an all-at-once 100% switchover still requires its own risk management.

## 10. Hands-On Exercise: Writing Verifiable Requirements

A team wrote the following brief:

> "The order processing service must have high uptime, zero-error deploys, and fast rollbacks. Currently has 3 Pods, deployed on Kubernetes with a shared database."

This requirement is **not sufficient to select a strategy**. Fill out the following worksheet with input from the Product Owner, SRE, and data team:

| Field to Lock In | Required Answer |
| --- | --- |
| Critical business transactions | Which endpoints/flows, and what requests count as successful |
| SLI and measurement window | Success/eligible ratio, latency, user scope, 30-day or other period |
| SLO and error budget | Target percentage and remaining budget |
| Per-release limits | Maximum seconds of complete outage; maximum allowable error increase |
| Recovery | RTO for release failures, detection time, and tested rollback time |
| Data | RPO, schema version, read/write compatibility, backfill and recovery plan |
| Infrastructure | Replicas, `maxSurge` capability, autoscaling, zones, health checks, LB draining |
| Traffic orchestration | Pod-level rolling only, Blue/Green switch, or weighted Canary |
| Decision rules | Thresholds to advance, pause, roll back; who is accountable |

**Example quantified answer** (hypothetical numbers, adjust to reality):

> "Over a 30-day cycle, ≥ 99.95% of valid order creation requests must succeed and p95 latency ≤ 500 ms. Each release must not render the entire service unable to accept requests. During deployment, the increase in business error rate over baseline must not exceed 0.2 percentage points within a 5-minute window; if breached for two consecutive windows, halt and roll back. RTO for release failures ≤ 5 minutes, RPO = 0 for confirmed orders. The cluster must have enough resources to run at least three Ready Pods and one surge Pod; the application supports graceful shutdown, and both versions operate safely on the current schema concurrently. Success is measured from the ingress side and via synthetic order tests."

Under those assumptions, **Rolling Update** is a reasonable initial option. If the release carries high risk and both a traffic router and per-cohort metrics are available, switch to **Canary**. If switching an entire environment is mandatory and fast revert is needed at an acceptable redundancy cost, consider **Blue-Green**. Without sufficient information on data compatibility or resources, no strategy can be claimed to meet the SLO.

### Self-Check Questions

1. A service has a 99.99% 30-day availability time SLO. Why can't you plan a 10-minute maintenance outage and still meet the SLO if maintenance time is counted in the measurement period?
2. Why is `maxUnavailable: 0` not enough to guarantee zero failed requests during a Rolling Update?
3. A Canary shows 0 failed requests after 2 minutes, but only received 10 requests. Should you increase traffic to 100%? What additional evidence is needed?
4. The new version dropped a database column that the old version still reads. Can you roll back safely using only `kubectl rollout undo`?

**Reference answers:** (1) 99.99% over 30 days equals only about 4 minutes 19 seconds of downtime; (2) application logic, readiness, LB, capacity, long-lived connections, and data still matter; (3) insufficient sample size—an adequate observation window, business metrics, and synthetic tests are needed; (4) no—schema compatibility or a safe data recovery plan is required.

## Key Takeaways for Decision-Making

Write deployment requirements in the form: **"SLI/SLO + per-release impact limits + RTO/RPO + infrastructure/data capacity + rollback conditions."** Only then map them to a strategy:

- **Service-wide downtime acceptable, simplicity prioritized:** Recreate.
- **Continuous service required, replicas and compatible versions available:** Rolling Update.
- **Parallel environment and fast switch/revert required:** Blue-Green.
- **Risk blast radius must be limited and new version quality measured on live traffic:** Canary.

The goal is to protect **user journeys and data**, proven by measurements in real releases—not merely achieving a successful rollout status on infrastructure.
