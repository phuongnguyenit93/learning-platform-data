# Choosing Batch Size and Replacement Order by Blast Radius

Rolling Deployment replaces old-version Pods with new-version Pods in batches. How batches are divided determines release speed, additional resource requirements, and the number of instances that can be unavailable simultaneously. If too many Pods are replaced at once, a small bug can impact most users; if too few are replaced, the rollout drags on and may miss the release window.

Therefore, operators must choose the **batch size** and **replacement order** based on blast radius: replica count, availability zones, nodes, shards, tenant groups, business flows, and service criticality. In Kubernetes, `maxSurge` and `maxUnavailable` set the limits for a Deployment rollout. They control how many extra Pods are created and how many Pods may be unavailable; they do not define a fixed, ordered replacement list.

## Learning Objectives

After this lesson, learners can:

1. Explain the relationship between batch size, `maxSurge`, `maxUnavailable`, capacity, and availability.
2. Calculate additional Pod limits and minimum required ready Pods for a rollout.
3. Choose a batch size aligned with service load, criticality, and observability.
4. Design a rollout order by small group, fault domain, zone, or user group.
5. Configure and monitor a Rolling Update on Kubernetes, including pausing, resuming, and rolling back when criteria are not met.
6. Identify the limitations of the Deployment controller when strict replacement ordering is required.

## 1. Batch Size and Blast Radius

### 1.1. What Is Batch Size?

Batch size is the number of instances included in a replacement wave or the number of instances allowed to change concurrently under the rollout plan. For a service with 12 replicas, replacing one Pod at a time progresses slowly and limits blast radius; allowing multiple new Pods to start simultaneously can shorten release time, but requires extra capacity and increases the number of concurrent changes.

When a new Pod is created, it may not be ready immediately. While the image is pulled, the application starts, and the readiness probe has not yet passed, the new Pod cannot serve traffic via the Service. Thus, created Pods do not equal ready Pods. A batch should only be considered complete when its Pods reach the Ready/Available state and operational signals remain within chosen thresholds.

### 1.2. Blast Radius Is Not Just a Percentage of Replicas

A rollout can impact the system across multiple dimensions:

| Dimension | Example | Question to evaluate |
| --- | --- | --- |
| Replica | Replacing 1 of 10 Pods vs. 5 of 10 Pods | Is there enough capacity left for peak load? |
| Node/rack | Multiple new Pods scheduled on the same node or rack | Would losing that node/rack take out too many replicas? |
| Availability zone | Pods in the same zone replaced or unavailable together | Can the service still withstand a zone failure? |
| Shard/cell | Replacing workers serving a single shard or cell | Is a bug isolated to a single data group? |
| Tenant/customer | New version serves one tenant group first | Can affected customers be identified and isolated? |
| Business flow | Starting with read APIs, then write APIs or payment processing | Can it be safely verified before expanding to critical paths? |

A batch representing only 10% of replicas can still cause a major outage if all of those Pods reside in the same zone or serve a critical customer group. Evaluate both the **quantity** and the **location/functional scope** of the instances being replaced.

### 1.3. Relationship Between Batch Size and Risk

- Small batches limit the number of impacted instances if the new version fails, make root causes easier to observe, and allow stopping early. In return, the rollout may take longer and require more evaluation checkpoints.
- Large batches shorten release time and reduce waiting cycles, but increase the number of users or business flows exposed to errors before detection.
- Very small batches are not automatically safe if health checks are wrong, metrics are not split by version, or bugs only appear under high load.
- Large batches are only justified with thorough testing, sufficient capacity, version compatibility, and fast observability.

```mermaid
flowchart TD
    A[Assess service and load] --> B[Identify risk level and fault domains]
    B --> C[Choose maxSurge / maxUnavailable]
    C --> D[Replace first batch]
    D --> E[Wait for new Pods Available]
    E --> F[Check metrics and business flows]
    F --> G{Criteria met?}
    G -- Yes --> H[Increase batch / continue rollout]
    H --> E
    G -- No --> I[Pause, roll back, or forward-fix]
    I --> J[Investigate and verify recovery]
```

## 2. Two Core Parameters in a Kubernetes Deployment

A Kubernetes Deployment uses the `RollingUpdate` strategy by default unless another strategy is specified. The two key parameters are:

- **`maxSurge`:** the number of Pods allowed above the desired replica count during a rollout. It provides headroom for new Pods to start before old Pods are scaled down.
- **`maxUnavailable`:** the number of Pods allowed to be unavailable below the desired replica count during a rollout. It enables freeing capacity or speeding up replacement by accepting fewer ready Pods temporarily.

Both parameters can be integers or percentages. When using percentages, Kubernetes rounds `maxSurge` up and `maxUnavailable` down. The default RollingUpdate values are 25% for each if unspecified. Both cannot be set to 0 at the same time.

### 2.1. Limit Formulas

Let:

- (N): desired replica count (`spec.replicas`).
- (S): surge Pod limit after percentage conversion and rounding.
- (U): unavailable Pod limit after percentage conversion and rounding.

During a rollout:

\[
\text{Max Pods under surge} \approx N + S
\]

\[
\text{Target minimum Available Pods} = N - U
\]

These are rollout control limits for the Deployment. Terminating Pods may continue to exist for some time, so the total number of Pods observed in the cluster can occasionally exceed (N+S). Additionally, independent failures such as node death, process crashes, or dependency outages can push Available Pods below the target.

Example with 10 replicas:

| Configuration | `maxSurge` | `maxUnavailable` | Surge limit | Target min Available |
| --- | ---: | ---: | ---: | ---: |
| Very conservative | 1 | 0 | 11 total Pods | 10 |
| Balanced | 2 | 1 | 12 total Pods | 9 |
| Percentage-based | 20% | 10% | 12 total Pods | 9 |
| Default 25% | 25% | 25% | 13 total Pods | 8 |

With 10 replicas, `maxSurge: 20%` equals 2 Pods because 20% of 10 is 2; `maxUnavailable: 10%` equals 1 Pod. If there is only 1 replica, 25% surge rounds up to 1, while 25% unavailable rounds down to 0.

### 2.2. How the Two Parameters Work Together

| `maxSurge` | `maxUnavailable` | Behavior and trade-off |
| --- | --- | --- |
| Greater than 0 | 0 | Prioritizes keeping full desired Available Pods; requires capacity for new Pods before scaling down old ones |
| 0 | Greater than 0 | Never exceeds desired replica count; must scale down old Pods to make room, accepting temporary reduction in availability |
| Greater than 0 | Greater than 0 | Can simultaneously create new Pods and scale down old ones within limits; usually faster and more flexible, at the cost of a larger blast radius |
| 0 | 0 | Invalid because the controller has no way to advance replacement |

`maxSurge: 1` and `maxUnavailable: 0` is often a conservative starting point for multi-replica services with sufficient capacity. This configuration allows creating a new Pod first, waiting until it is Available, and then retiring an old Pod as progression allows. It does not guarantee zero downtime if the application, node, load balancer, or a dependency fails.

### 2.3. Distinguishing Batch Size from Newly Created Pods

`maxSurge` and `maxUnavailable` are **concurrency limits** that the controller uses to adjust the old and new ReplicaSets. They do not declare a fixed schedule such as "create exactly 2 Pods, wait 5 minutes, then create the next 2 Pods." The Deployment controller advances automatically based on Available status and these limits.

If each batch must stop to wait for human approval, business evaluation, or routing shifts by tenant/zone, you need additional workflow orchestration. You can pause the rollout, use separate Deployments per group, or use a progressive delivery controller. Do not interpret `maxSurge: 2` as a guarantee that every replacement happens in fixed batches of exactly 2 Pods.

## 3. Choosing Batch Size Based on Capacity and Risk

### 3.1. Start from Minimum Serving Capacity

Suppose a service has 10 Pods, each handling an average of 100 requests/second at peak load. If 2 Pods are allowed to be unavailable, the remaining 8 Pods must absorb the load. Average load per Pod increases from 100 to:

\[
100 \times \frac{10}{10-2} = 125\ \text{requests/second}
\]

This is a 25% increase over the initial average. If each Pod is already close to its CPU or connection pool limit, `maxUnavailable: 2` can cause overload even though the controller is strictly following the configuration.

A quick way to estimate the load increase factor is:

\[
\text{Load factor on remaining Pods} = \frac{N}{N-U}
\]

This factor is only an estimate assuming traffic is evenly distributed. You must also check uneven requests, session affinity, hot shards, cache hit rates, persistent connections, and background load. For critical services, use measured peak load and preserve headroom rather than using averages.

### 3.2. Calculating Capacity for Surge

When `maxSurge` is greater than 0, the scheduler needs to allocate resources for new Pods before old Pods are retired. With `N=10` and `maxSurge=2`, the cluster must be able to schedule up to 2 extra Pods concurrently. If each Pod requests 1 CPU and 2 GiB memory, the rollout may require roughly 2 extra CPUs and 4 GiB memory where the scheduler can place them.

Do not simply sum total cluster capacity. New Pods must schedule onto nodes that satisfy resource requests, node selectors, taints/tolerations, affinity, topology spread, and quotas. A cluster may have spare aggregate CPU yet still lack a suitable node for surge Pods. In that case, Pods remain Pending and the rollout stalls.

### 3.3. Batch Selection Matrix

| Service condition | Initial choice | Rationale |
| --- | --- | --- |
| Many replicas, stateless, good metrics, spare capacity | Moderate surge, low unavailable | Utilizes spare resources while limiting affected Pods |
| Critical payment or authentication service | `maxUnavailable: 0`, small surge with evaluation gates | Preserves serving capacity and limits concurrent changes |
| Pods near CPU/memory limits, tight cluster capacity | Small surge; increase unavailable only after proving sufficient headroom | Avoids Pending Pods or overloading remaining Pods |
| Dependency with connection or throughput limits | Small batches, observation windows, and dependency monitoring | Prevents opening too many new connections at once |
| Bugs only surface under high load | Start with small batches, expand after observing sufficient traffic | Catches regressions before replacing most of the fleet |
| Multi-zone or independent-shard architecture | Partition by fault domain before expanding scope | Avoids concentrating risk in a single infrastructure/data group |

There is no single optimal `maxSurge` or `maxUnavailable` value for every service. Document assumptions regarding load, capacity, readiness, and risk level so reviewers understand why a batch size was chosen.

## 4. Choosing Replacement Order by Blast Radius

### 4.1. From a Small Observable Group to the Entire System

A safe sequence usually moves from a small, controllable scope to a broader scope:

1. **Small representative group:** replace one or a few instances representing real configuration, node pools, and data paths.
2. **Single fault domain:** expand to an independent unit such as a shard, cell, or zone if architecture permits and spare capacity exists elsewhere.
3. **Subsequent groups:** proceed only when metrics, logs, traces, and business checks of the prior group meet criteria.
4. **Remaining fleet:** complete the rollout, then continue monitoring for a defined observation period.

Each step requires proceed criteria and stop criteria. If an error appears, you must know which batch, zone, shard, and version is receiving traffic to contain the impact.

### 4.2. Ordering by Availability Zone

Suppose a service has 12 Pods distributed across 3 availability zones, with 4 Pods per zone. If multiple Pods in a single zone are replaced simultaneously, an outage or configuration issue in that zone can sharply reduce remaining capacity.

Design measures can include:

- Keeping Pod distribution balanced across zones using `topologySpreadConstraints` or pod anti-affinity.
- Ensuring each zone has enough capacity to create new Pods and sustain load if one zone fails.
- Tracking Available Pods per zone, not only the cluster-wide total.
- If sequential zone-by-zone rollout is strictly required, splitting the workload into per-zone Deployments or using a controller capable of orchestrating rollout groups.

**Important limitation:** the Deployment controller does not guarantee an order like "zone A first, zone B second, zone C last." `topologySpreadConstraints` helps the scheduler distribute Pods, but it is not a zone-ordered rollout controller. If that ordering is required, you must design explicit workload boundaries or orchestration.

### 4.3. Ordering by Shard, Cell, or Tenant

For partitioned systems, batches should be structured around isolatable units:

- Select a low-load shard or resilient cell as the first group.
- Verify schemas, messages, caches, and transaction flows for that group.
- Expand to other groups while keeping an un-updated group as a control baseline if the architecture permits.
- Avoid replacing shards concurrently if they share the same constrained database, queue, or downstream dependency.

A standard Deployment has no concept of tenants or business shards. If a single binary serves all tenants, replacing Pods in batches does not automatically restrict the new version to one tenant group. Tenant-aware routing, separate workloads, or appropriate feature flags are required.

### 4.4. Ordering by Business Flow Criticality

If a release spans multiple dependent services, determine the order based on contract compatibility and resilience. For example, deploy backward-compatible read components first, then write components, and finally enable new behavior via a feature flag. For API changes, maintain compatibility with older clients and downstream services during the transition.

There is no universal rule that service A must always deploy before B. Ordering must derive from the dependency graph, data contracts, rollback capability, and how the system behaves when only partially updated.

## 5. Configuring Rolling Update on Kubernetes

### 5.1. 12-Replica Deployment Example

The following manifest illustrates a 12-replica API allowing up to 2 extra Pods and at most 1 unavailable Pod during a rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 12
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 8
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

With this configuration, the desired rollout limits are a maximum of 14 Pods (12 + 2 surge) and a target minimum of 11 Available Pods (12 - 1 unavailable). `minReadySeconds: 15` requires a Pod to stay Ready continuously for 15 seconds before being counted as Available. It prevents premature promotion when a Pod briefly reports Ready and quickly fails; it does not replace business metric monitoring.

### 5.2. Distributing Pods Across Zones

To instruct the scheduler to keep Pods balanced across zones, add:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog-api
```

`maxSkew: 1` limits the Pod count skew across matching topology domains as evaluated by the scheduler. `DoNotSchedule` can leave Pods Pending if the distribution constraint cannot be satisfied. Ensure nodes in each zone have sufficient capacity and accurate topology labels. This configuration governs placement, not sequential zone-by-zone updates.

### 5.3. Monitoring the Rollout

After the manifest is reviewed and approved, update the image using an immutable digest or tag per organizational policy:

```bash
kubectl -n production set image deployment/catalog-api api=registry.example.com/catalog-api:3.2.0
kubectl -n production rollout status deployment/catalog-api --timeout=600s
```

Observe Pods and ReplicaSets:

```bash
kubectl -n production get deployment catalog-api
kubectl -n production get rs -l app=catalog-api
kubectl -n production get pods -l app=catalog-api -o wide -w
kubectl -n production describe deployment catalog-api
```

Check Ready, Pending, and Terminating Pod counts, restarts, node/zone placement, events, and logs. `rollout status` reports Deployment-level progress; supplement it with smoke tests, metrics, and business KPIs to evaluate release quality.

### 5.4. Pause, Resume, and Rollback

If you need to pause to evaluate the current batch:

```bash
kubectl -n production rollout pause deployment/catalog-api
```

After verification and meeting proceed criteria:

```bash
kubectl -n production rollout resume deployment/catalog-api
```

If the new version introduces a regression and the old revision remains compatible with current data:

```bash
kubectl -n production rollout history deployment/catalog-api
kubectl -n production rollout undo deployment/catalog-api
kubectl -n production rollout status deployment/catalog-api --timeout=600s
```

Pause halts Deployment rollout progression pending a decision; it does not automatically undo already-replaced Pods or stop in-flight requests. Rollback reverts the Pod template to the previous revision, but does not undo database migrations, sent messages, or side effects. Before rolling back, verify that the old version is compatible with current data.

## 6. Health Checks and Criteria to Advance to the Next Batch

### 6.1. Checking Readiness Before Scaling Down Old Pods

The readiness probe indicates whether a Pod can receive traffic through the Service. If readiness is too shallow, a Pod may be counted Available while critical APIs still fail. If readiness checks every external dependency too strictly, a transient failure of one dependency can mark all Pods NotReady.

Design probes to reflect request-handling capability and dependency handling according to the architecture. For slow-starting applications, use a startup probe to keep liveness from checking too early. For long-lived requests, streaming, or persistent connections, implement graceful shutdown and connection draining so Pod replacement does not drop active connections unexpectedly.

### 6.2. Signals to Monitor

| Signal | What to monitor | Example stop condition |
| --- | --- | --- |
| Available/Ready replicas | Number of new Pods actually ready | Available count fails to increase within expected time |
| HTTP 5xx and timeouts | Errors by version, zone, or traffic group | Exceeds baseline or approved release threshold |
| p95/p99 latency | Latency and tail latency | Regression exceeds SLO or plan threshold |
| CPU, memory, throttling | Resource usage and limits | Remaining old Pods overloaded after replica scale-down |
| Restart/OOM/Pending | Startup, crashes, and scheduling | New Pods unstable or no suitable nodes available |
| Database/queue | Connections, lag, backlog, errors | Downstream overloaded or data out of sync |
| Business KPIs | Login, order creation, payment, job success rates | Impact exceeds agreed business tolerance |

Do not advance to the next batch merely because Pods are Ready. Wait for sufficient request volume and observation time to detect delayed failures, and define how to handle low-traffic periods or missing telemetry.

### 6.3. Defining Gates for Each Batch

A gate can include:

1. All new Pods in the batch reach Available within the allowed time.
2. Error rates and latency remain within thresholds compared to baseline.
3. Resources on remaining Pods and dependencies retain headroom.
4. Smoke tests on critical business flows pass.
5. No critical alerts, migration errors, or abnormal backlog growth occur.
6. Sufficient data exists to draw a conclusion; if data is missing, hold steady and investigate.

Gates can be enforced manually by the on-call operator, automatically by a pipeline, or by a progressive delivery controller. For high-risk releases, record each gate result and who/what authorized advancing to the next batch.

## 7. Deployment Limitations, PDBs, and Stateful Workloads

### 7.1. PodDisruptionBudget Does Not Replace `maxUnavailable`

A PodDisruptionBudget (PDB) limits voluntary disruptions via the eviction mechanism, such as during a node drain. A PDB is not a parameter that controls Deployment RollingUpdate and does not replace `maxUnavailable` when a Deployment updates its own Pod template. Therefore, configure the rollout strategy directly on the Deployment while configuring an appropriate PDB for other eviction operations.

A PDB also does not guarantee zone distribution or maintain enough capacity if an unexpected node/zone failure occurs. Evaluate replicas, topology, resource requests, and fault tolerance separately.

### 7.2. Deployment Does Not Guarantee Zone-by-Zone Replacement Order

The Deployment controller manages ReplicaSet counts and Pod states according to rollout limits. The scheduler decides where new Pods are placed based on resources and scheduling constraints. `maxSurge`, `maxUnavailable`, pod affinity, and topology spread do not produce a strictly predictable zone-by-zone sequential schedule.

If an operational requirement demands "replace all Pods in zone A, observe, then replace zone B," use separate Deployments per zone or a release controller that supports rollout groups. When splitting Deployments, manage selectors, Services, and traffic routing carefully to avoid accidentally exposing an unapproved group to traffic.

### 7.3. StatefulSet Follows Different Rules

Workloads requiring stable identities, dedicated volumes, or replica ordering are better suited to StatefulSet than Deployment. StatefulSet RollingUpdate updates by ordinal and supports `partition` to restrict which ordinals are updated. This mechanism differs from Deployment's `maxSurge`/`maxUnavailable`; do not copy Deployment batch assumptions onto a StatefulSet. For databases or quorum systems, understand membership, replication, and fault-tolerance rules before replacing nodes.

## 8. Batch Selection Examples by Scenario

### Scenario A — Stateless API, 20 Replicas

The service has 20 Pods, traffic is fairly uniform, the cluster has capacity for 4 surge Pods, and per-version metrics are complete. The team wants a fast release while keeping at least 19 Pods Available.

**Recommendation:** start with `maxSurge: 4`, `maxUnavailable: 1`. The surge total limit is 24 and the target minimum Available is 19. Observe the first batch and metrics before continuing. If a regression appears, pause the rollout while the blast radius is still small. Verify each zone has real capacity for surge Pods.

### Scenario B — Payment Service, 8 Replicas

The service has 8 Pods, failures affect financial transactions, and Available Pods must not be proactively reduced. The cluster only has capacity for one new Pod.

**Recommendation:** `maxSurge: 1`, `maxUnavailable: 0`, with readiness reflecting transaction-processing capability and per-version smoke tests/metrics. Wait for the new Pod to become Available and verify KPIs before the controller continues. If a migration is not backward-compatible, resolve it before the rollout because workload rollback may be unsafe.

### Scenario C — Multi-Zone Service, 12 Replicas

There are 3 zones, normally holding 4 Pods each. A recent network change caused zone-local failures.

**Recommendation:** configure topology spread to maintain distribution, monitor Available counts per zone, and verify per-zone capacity. If zone-by-zone rollout ordering is required, split the workload by zone or use a suitable controller; do not assume a standard Deployment chooses zones in the desired sequence. Ensure each remaining group can handle load if one zone goes down.

### Scenario D — Queue Worker with Constrained Downstream

The worker has 30 replicas, but the database can handle at most 5 new connections per second. When a new Pod starts, each Pod opens a pool of 20 connections.

**Recommendation:** batch sizing must account for connection creation rate, not just Pod count. Increasing surge too aggressively can overload the database. Reduce batch size, cap connection pools, and use startup gates or proper ramp-up; monitor connection count, queue lag, and errors. Verify new workers do not double-process messages while old Pods gracefully shut down.

### Scenario E — Bugs That Only Surface When Multiple New Pods Run Together

A new version increases CPU usage by 15% under high concurrency. Testing with a single Pod did not reveal the issue.

**Recommendation:** start with a small batch, monitoring CPU/throttling and latency as the number of new Pods grows. Do not promote based solely on light smoke tests. Retain enough capacity for old Pods in case the rollout must stop; adjust batch size after collecting real load data.

## 9. Practical Workflow for Choosing Batch Size

Before each release, record the following decisions:

1. **Replica count and peak load:** how many Pods are serving, and how much headroom does each Pod have?
2. **Acceptable unavailable level:** how many Pods of serving capacity can the system lose while still meeting SLOs?
3. **Surge capacity:** how many extra Pods can the cluster place in the required nodes/zones?
4. **Fault domain:** does a batch concentrate Pods in the same zone, shard, or tenant?
5. **Rollout order:** which group is representative, which group can tolerate impact, and what are the criteria to advance to the next group?
6. **Observability:** which metrics are split by version, and what is the minimum observation window?
7. **Stop and rollback:** who decides to pause, what criteria trigger rollback, and is data compatible with the old revision?

Example planning table:

| Phase | Scope | Rollout limits | Gate before next step |
| --- | --- | --- | --- |
| 1 | A representative Pod group | Small surge, unavailable 0 | Readiness, smoke test, 5xx, and latency pass |
| 2 | One fault domain/zone or shard | Cap replaced Pods within group | Per-zone/shard metrics and downstream stable |
| 3 | Subsequent groups | Increase batch if capacity and metrics allow | No regressions and sufficient observation data |
| 4 | Entire fleet | Complete rollout | Full Available replicas, business checks pass, release record complete |

Specific numbers must come from the service's capacity, SLOs, and risk profile. This table is a planning template; a standard Deployment does not execute fault-domain phases automatically without corresponding grouping or orchestration.

## 10. Pre-, During-, and Post-Rollout Checklists

### Before Rollout

- [ ] Determined replica count, peak load, per-Pod capacity, and dependency headroom.
- [ ] Selected `maxSurge` and `maxUnavailable` using calculated integers or percentages.
- [ ] Confirmed node/zone capacity, quotas, affinity, and topology spread.
- [ ] Defined fault domains, shards, tenants, or business flows to roll out in order.
- [ ] Readiness/startup/liveness probes and graceful shutdown tested.
- [ ] Per-version metrics, alerts, smoke tests, and per-batch gates ready.
- [ ] Rollback plan and data compatibility verified.

### During Rollout

- [ ] Monitor Available, Ready, Pending, Terminating, and restart counts.
- [ ] Monitor Pod distribution across nodes/zones and load on remaining Pods.
- [ ] Watch 5xx, timeouts, p95/p99, CPU, memory, connections, queue lag, and business KPIs.
- [ ] Advance only when the current batch gate passes with sufficient data.
- [ ] Pause or roll back if thresholds are breached; record timestamp and blast radius.

### After Rollout

- [ ] Deployment completed with full desired Available replicas.
- [ ] No new Pods Pending, crash-looping, or unexpected unhealthy endpoints.
- [ ] Fleet-wide and per-fault-domain metrics are stable.
- [ ] Smoke tests and business KPIs pass.
- [ ] Record batch configuration, rollout duration, digest, gate results, and release decision.

## 11. Practice Exercises

### Exercise 1 — Calculating Rollout Limits

A Deployment has 10 replicas configured with `maxSurge: 20%` and `maxUnavailable: 10%`. Calculate the maximum surge Pods and target minimum Available Pods. If the cluster only has capacity for one additional Pod, is this configuration suitable?

**Hint:** 20% of 10 is 2; 10% of 10 is 1. The controller may need capacity for two surge Pods. If room only exists for one Pod, adjust surge or add capacity and recheck rollout duration.

### Exercise 2 — Evaluating Headroom

A service has 12 Pods, each handling an average of 80 requests/second at peak hours. You choose `maxUnavailable: 2`. Estimate the average load on each remaining Pod assuming constant, evenly distributed traffic. Should you deploy if each Pod only has 10% CPU headroom?

**Hint:** 12 Pods drop to 10 Pods; average load increases by a factor of 12/10 = 1.2, or roughly 96 requests/second/Pod. Check CPU, latency, and actual traffic distribution; 10% headroom may be insufficient.

### Exercise 3 — Choosing Zone Ordering

A Deployment has 15 replicas across 3 zones. Policy requires not replacing Pods in the second zone until the first zone is verified stable. Can `topologySpreadConstraints` alone guarantee this ordering? Propose an implementation approach.

**Hint:** topology spread controls scheduling distribution, not rollout ordering. Split Deployments per zone or use a progressive delivery controller with explicit rollout groups and gates; control Service/routing so only approved groups receive traffic.

### Exercise 4 — Pause Decision

During a 20-replica rollout, the first batch creates two new Pods. Both are Ready, but p95 latency rises 35% and database connections approach the limit. Should you let the controller continue replacing the remaining Pods?

**Hint:** do not continue based solely on Ready status. Pause the rollout, inspect latency and connections by version, identify the root cause, and compare against approved thresholds. If the regression stems from the new version, roll back if data is compatible; if data is insufficient, hold steady and investigate.

### Exercise 5 — Single Deployment or Multiple Deployments?

A service needs to replace all Pods in zone A, wait 10 minutes, and only then replace zones B and C. Explain why a standard RollingUpdate Deployment is insufficient to guarantee this sequence.

**Hint:** a Deployment controls replica counts and surge/unavailable limits, while the scheduler places Pods according to constraints. It has no zone-ordering attribute. You can split the workload into separate per-zone Deployments and orchestrate promotion via gates.

## Key Takeaways

- `maxSurge` caps Pods created above desired replicas; `maxUnavailable` caps unavailable Pods during a rollout.
- Batch size must be based on peak load, headroom, capacity, risk level, and observability.
- Small batches limit blast radius; large batches shorten duration but increase the number of users/flows exposed to errors.
- Order replacements by fault domain, zone, shard, tenant, or business flow; evaluate both quantity and location of replaced Pods.
- The Deployment controller does not guarantee zone-ordered rollouts; topology spread only assists Pod placement.
- A PDB does not replace `maxUnavailable` on a Deployment RollingUpdate; StatefulSet uses a different update mechanism.
- Advance to the next batch only when Available Pods, metrics, dependencies, and business KPIs meet defined criteria.
- Workload rollback does not automatically revert data; verify schema compatibility and side effects before reverting revisions.
