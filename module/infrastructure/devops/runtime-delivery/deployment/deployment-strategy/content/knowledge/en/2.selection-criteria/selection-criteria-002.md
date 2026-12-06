# Assessing Risk Tolerance, Blast Radius, and Recoverability

> **Chapter:** Selection Criteria  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — selecting and practicing Recreate, Rolling Update, Blue-Green, and Canary on Kubernetes or cloud platforms based on downtime, resources, and risk.

A release can deploy successfully from a technical standpoint and still be unsafe for users. For example, all Pods might be `Running` while the payment API returns incorrect results; or the new application works fine, but the database has been altered in a way that prevents the old version from running again. Therefore, choosing a deployment strategy must start with **the risk the system can tolerate, the number of users potentially affected, and the ability to restore the service when an incident occurs**.

After this lesson, learners can:

- Determine risk tolerance from SLOs, business requirements, change type, and observability capabilities.
- Estimate the **blast radius** of Recreate, Rolling Update, Blue-Green, and Canary.
- Set incident detection, service recovery, and data loss limits using appropriate metrics.
- Design continue/stop deployment gates; check health, shift traffic, and roll back in Kubernetes.
- Recognize cases where an application rollback cannot undo a data change.

## 1. Three Questions to Answer Before Deploying

### 1.1. What Level of Risk Is Acceptable?

**Risk tolerance** is the degree of disruption and damage an organization permits during a release. It cannot be evaluated simply by asking "is there downtime or not?". Consider these dimensions together:

| Dimension | Question to Clarify | Example Constraint |
|---|---|---|
| Availability | Can serving stop during deployment? | Public APIs do not accept planned downtime |
| Correctness | Can incorrect results, duplicate charges, or lost orders be tolerated? | Zero tolerance for transaction discrepancies, even for a small group |
| User scale | At most how many requests/users may a bug affect? | Initially limit to internal users or 1% of traffic |
| Impact duration | How fast must errors be detected and recovered? | Detect within 3 minutes, recover within the next 10 minutes |
| Data | Is any data loss acceptable? Are schema changes reversible? | RPO = 0 for confirmed transaction data |
| Resources | Are there enough resources to run two versions simultaneously? | Only 20% spare capacity available |
| Observability | Can errors be measured by version, API route, and user group? | Version-labeled dashboards, logs, and alerts in place |

Two changes may use two different strategies even when deploying the exact same service: updating the UI of a landing page typically carries lower consequences than changing billing logic. Evaluation should combine **failure probability**, **severity when failure occurs**, and **ability to detect, contain, and recover from errors**, rather than just slapping on a "low/high risk" label.

An SLO (Service Level Objective) turns broad requirements into measurable thresholds. For instance, if the SLO is **99.9% successful requests per month**, then out of one million requests within the SLO scope, the corresponding error budget is roughly **1,000 requests** for the period. This budget covers all error sources, not an automatic allowance granted separately to each release. A canary with a high error rate can still burn through the error budget rapidly even while receiving only a fraction of traffic.

Severe business errors (such as recording wrong monetary amounts) must have dedicated stop conditions; never consider a release "safe" just because HTTP 5xx or latency has not breached the SLO.

### 1.2. If Something Fails, How Wide Is the Blast Radius?

**Blast radius** is the set of users, requests, Pods, deployment zones, or resources that can be affected by a bug in the new version. Estimate it across multiple dimensions:

- **Traffic:** what percentage of requests hit the new version, and for how long.
- **Infrastructure units:** how many Pods/nodes/zones or regions are replaced concurrently.
- **Functionality:** only a single endpoint, or the entire signup, ordering, and payment flow.
- **Shared data:** table, queue, cache, or API contract changes can break the old version as well.
- **Cascading dependencies:** the new version overloads the database, locks resources, or emits incompatible messages; even if the canary only gets 1% of traffic, the real impact can extend far beyond 1%.

Rough estimate of exposed requests during a canary step:

```text
Requests hitting new version ≈ total requests/min × traffic ratio × observation minutes
```

For example, if a service receives 20,000 requests/minute and a canary receives 2% for 15 minutes, the new version handles approximately **6,000 requests**. This is the number of requests, **not** 6,000 unique users; actual distribution also depends on load balancing, persistent connections, user cohorts, and routing mechanics. For shared-data errors, this formula no longer serves as a reliable upper bound on blast radius.

### 1.3. When an Error Occurs, How Can We Recover?

Recoverability requires describing **the path back to a healthy service state** and execution time, rather than merely confirming a rollback command exists.

| Metric/Concept | Meaning in a Release | How to Verify |
|---|---|---|
| Detection time | Time from error occurrence until the signal is recognized | Inject controlled faults in staging and measure alert latency |
| **RTO** (Recovery Time Objective) | Maximum target time to restore service/operations after an incident | Rehearse the full process: detection, decision, rollback, and verification |
| **RPO** (Recovery Point Objective) | Maximum acceptable data loss, measured as a time interval | Verify backup, restore, replication, and transaction handling capabilities |
| Application rollback | Routing traffic back to / running the previous code version | Verify artifacts, configs, startup readiness, and data compatibility |
| Data recovery | Fixing, compensating, or restoring modified data | Test migrations, backups, restores, and reconciliation procedures |
| Roll-forward | Fixing the bug with a new release when reverting is unsafe | Prepare hotfix pipeline and criteria for choosing it over rollback |

A "recover within 15 minutes" target must be broken down into detection, decision, traffic shift/restart, and result verification times. If running `kubectl rollout undo` is fast, yet the old version takes 20 minutes to become ready, the target still fails. RPO = 0 is a design and verification requirement for data loss; it is **not** automatically achieved by rolling back a Deployment.

## 2. Risk Analysis of the Four Strategies

| Strategy | How the New Version Enters Service | Typical Blast Radius on New Version Failure | Downtime and Resources | Recovery and Watchouts |
|---|---|---|---|---|
| **Recreate** | Stops old version, then creates new version | Nearly the entire service during the transition window | Usually incurs downtime; does not need two full versions running concurrently | Redeploy old version, but requires startup time and may hit new schema issues |
| **Rolling Update** | Gradually replaces Deployment Pods | Initially a subset of Pods; grows as rollout progresses | Can avoid downtime given enough replicas, capacity, and proper readiness; requires spare capacity per `maxSurge` | `rollout undo` triggers a reverse rollout, not an instant switch; old and new versions must be compatible |
| **Blue-Green** | Runs two environments/version sets, switches active route to new version | If shifting 100% traffic at once, a bug affects nearly the entire service | Can switch with zero downtime; often costs nearly double application capacity while keeping both full sets | Routing back to old version can be fast if old version remains healthy; open connections, caches, and data can slow or block rollback |
| **Canary** | Sends a fraction of traffic to the new version, increasing gradually after each gate | Limited to the selected traffic cohort **provided** shared components are unaffected | Can avoid downtime; uses extra capacity plus routing/observability infrastructure | Drop traffic to 0 or route back to stable; requires meaningful metrics and adequate sample size |

The statements in the table are **conditional characteristics**, not absolute guarantees:

- **Rolling Update** uses `maxUnavailable` and `maxSurge` to cap Pods allowed to be down or created extra; accurate readiness and sufficient resources are needed to sustain serving capacity. A Service can distribute requests to Pods of both versions.
- **Blue-Green** is useful when a complete new environment needs testing while keeping the old version as a fallback. Still, shifting all traffic to green remains a high-blast-radius change.
- **Canary** reduces initial exposure, but does not automatically prevent faults in a shared database, queue, or cache. Standard Kubernetes Services also do not guarantee exact "5% request" routing; controlling HTTP weights typically requires an ingress, gateway, service mesh, or supported rollout controller.
- **Recreate** can fit when two versions cannot run concurrently (e.g., an exclusive component that does not support parallel runs), provided the service pause is permitted and the recovery plan has been tested.

## 3. Method for Scoring Risk Tolerance

A three-tier scale can align decisions across product, operations, and engineering teams. This is a discussion framework, not a formula guaranteeing safety.

| Criterion | Low | Medium | High |
|---|---|---|---|
| Failure consequence | Display issue, easy to fix | Single feature disrupted, affects a subset of users | Data loss/corruption, financial, security, or full transaction impact |
| Initial blast radius | Internal, very small group | A set of Pods or traffic segment | Entire service, region, or shared data |
| Detectability | Per-version metrics and timely alerts | Logs and metrics exist, but slow or unsegmented | Missing signals or errors only surface hours later |
| Reversibility | Rehearsed rollback, compatible data | Fallback exists but slow / relies on manual steps | Breaking migration, irreversible external side effects |
| Spare capacity | Can run full versions in parallel | Only enough for a limited surge | No spare capacity left during deployment |

**Decision-making process:**

1. **Classify the change.** List affected API contracts, schemas, queue events, feature flags, configs, secrets, and dependent services.
2. **Define unacceptable harm.** Example: lost orders, duplicate transactions, login outage over 2 minutes; specify the metric detecting each.
3. **Set exposure limits.** Specify initial traffic percentage/user group/zone, observation window, and ramp-up conditions.
4. **Choose a realistic rollback path.** Confirm the old version still runs with new data, old artifacts and configs remain available, and routing can be restored.
5. **Check capacity and tooling.** Verify replicas, quotas, infrastructure budget, weighted routing capability, telemetry, and on-call staffing.
6. **Make the go/no-go decision.** If signals to detect critical errors or a recovery path meeting RTO/RPO are missing, postpone the release to add controls.

A more sophisticated strategy is not automatically safer. A canary lacking per-version alerts can silently propagate errors, whereas a Rolling Update with solid readiness checks, rollback rehearsals, and good metrics can suit a low-risk service.

## 4. Release Gates: When to Proceed and When to Roll Back?

Establish **release gates** before deploying to avoid gut-feel decisions during an active incident.

| Phase | Proceed Conditions | Stop/Recovery Signals |
|---|---|---|
| Pre-release | CI and contract tests pass; baseline normal; rollback artifact available; data compatible | Ongoing production incident, insufficient capacity, or unrehearsed migration |
| Initial step | Readiness passes, enough healthy endpoints, no CrashLoopBackOff | Pods not ready, bad image, rollout progress deadline exceeded |
| Traffic observation | Error rate, p95/p99 latency, saturation, and business metrics do not degrade beyond agreed thresholds | 5xx spikes, timeouts, abnormal queue backlog, checkout failure rate, or data invariants violated |
| Traffic ramp | Sufficient sample size and time covering critical flows; alerts stable; error budget healthy | Inconclusive data, unexplained alerts, missing on-call coverage |
| Completion | 100% traffic on new version; old version removed only after retention window and data safety verified | Degradation after ramping to full traffic; must revert to old version or roll forward |

Thresholds such as "5xx increases by 0.5 percentage points" only make sense relative to traffic volume, baseline, SLO, and severity. Under low request volume, percentages fluctuate wildly; sample size, observation duration, and business signals are needed. For severe errors like double-charging, a single confirmed event can warrant stopping immediately without waiting for statistical thresholds.

Useful measurements typically include:

- **Golden signals:** latency, traffic, errors, saturation.
- **Workload health:** ready/available Pod count, restarts, CPU/memory, scheduling failures, endpoints selected by Service.
- **Per-version metrics:** `version=v1/v2` on requests, traces, and logs so canary errors are not hidden inside aggregate totals.
- **Business signals:** payment success rate, duplicate orders, balance discrepancies, checkout completion rate.
- **Dependencies:** DB connections, locks, replication lag, queue lag, upstream error rates.

Note: **liveness** indicates a container needs restarting, **readiness** determines whether a container is ready for traffic, and **startup probe** handles slow startups. Readiness is only a minimum condition; HTTP 200 on `/ready` does not prove all business logic is correct.

## 5. Ensuring Recoverability When Data Changes

The hardest part of rolling back often lies outside the Deployment. An old application version unable to read data written by the new version can make "switching traffic back to blue" or `rollout undo` worsen the outage.

Use **expand–migrate–contract** for schema changes that require multi-version coexistence:

1. **Expand:** add tables/columns/indexes in a backward-compatible way. For instance, add a new nullable column and retain the old field instead of immediately dropping or repurposing it.
2. **Migrate:** deploy code that understands both old and new formats; backfill data in controlled batches, verify completeness, and consider dual-read/dual-write only when truly necessary and paired with reconciliation.
3. **Contract:** drop old columns/paths only after all versions requiring compatibility are retired and the rollback window has elapsed; check for remaining asynchronous clients and consumers.

Example: version v2 writes data to `total_amount_v2`. If v1 only reads `total_amount` and v2 stops updating the old column too early, rolling back to v1 could display stale amounts. A safe fallback path requires a **bidirectional transition phase** or a verified data recovery/reconciliation method.

For queues/events/APIs, preserve the ability to handle messages from both versions during parallel operation; adding optional fields is generally safer than renaming or deleting required fields. For destructive migrations, plan separately for backups, restores, compensation, and downtime; never assume an application rollback will undo schema changes or committed transactions.

**A release has a valid recovery path** when code, configuration, routing, connections, and post-transition data state have all been tested.

## 6. Hands-On on Kubernetes: Observing and Controlling Blast Radius

The configurations below are training templates assuming namespace `prod` and an application exposing corresponding health check endpoints. Practice in staging first; replace addresses and resource names to match your actual system.

### 6.1. Rolling Update: Capping Simultaneously Affected Pods

An example Deployment with 8 replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: prod
spec:
  replicas: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v2  # Replace with actual image
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

With `maxSurge: 2`, Kubernetes can create up to two extra Pods beyond the desired replica count during rollout. With `maxUnavailable: 0`, the controller attempts to keep **available** replicas equal to the desired count; meeting this requires spare resources and new Pods becoming ready. These settings **do not** eliminate all application, node, or dependency failures, nor do they strictly cap affected users if new Pods return wrong results.

Check rollout, Pods, and history:

```bash
kubectl -n prod rollout status deployment/api --timeout=5m
kubectl -n prod get deployment api
kubectl -n prod get pods -l app=api -o wide
kubectl -n prod rollout history deployment/api
```

If errors occur and the old version remains compatible, trigger a rollback:

```bash
kubectl -n prod rollout undo deployment/api
kubectl -n prod rollout status deployment/api --timeout=5m
```

After running the command, continue monitoring metrics and confirm old Pods are ready; `rollout undo` initiates a rollout back to the previous Pod template and does not instantly move all connections back to the old version.

### 6.2. Blue-Green: Fast Rerouting, Evaluating Full-Traffic Risk

Suppose two Deployments `api-blue` and `api-green` are both ready, each labeled `app: api` and `track: blue/green`. The Service currently selects blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: prod
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

After testing green via an internal address/test route, change the Service selector to `track: green` and apply the updated manifest. Measure endpoint update latency, how existing connections are handled, error/latency dashboards, and business flows. If rollback is needed and blue remains safe, switch the selector back to `blue`. If you want to shift 5% before shifting 100%, a weighted routing tool is needed; **changing a Service selector swaps the endpoint set**, not a weighted canary.

In the cloud, this can be done similarly by switching load balancer target groups, backend pools, or routes. Actual cutover time depends on health checks, route update mechanics, and connection draining; measure it rather than assuming zero.

### 6.3. Canary: Limiting Exposure with Traffic Weights

Suppose there are two Services `api-stable` and `api-canary`, each pointing to its respective version Deployment. The Istio VirtualService example below shifts 5% of HTTP traffic to canary:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-rollout
  namespace: prod
spec:
  hosts:
    - api.example.com
  gateways:
    - public-gateway
  http:
    - route:
        - destination:
            host: api-stable.prod.svc.cluster.local
          weight: 95
        - destination:
            host: api-canary.prod.svc.cluster.local
          weight: 5
```

This config assumes the cluster has Istio installed along with the corresponding Gateway, Services, and Deployments; applying this YAML alone is insufficient to create those components. Weights are **target traffic distributions across routed requests**, not an exact 5% of users or a guaranteed 5% of requests over a short window.

Sample progression: 1% → 5% → 20% → 50% → 100%. Each step must have a sufficient observation window and sample count for verification; conditions to increase percentages are based on predefined metrics. If an issue is detected, set weights back to `stable: 100`, `canary: 0`; confirm traffic and errors return to baseline, then investigate data processed by the canary. Systems may use Argo Rollouts or an equivalent solution to automate staged ramps and metric analysis, while still preparing a clear rollback policy.

## 7. Selection Scenario with Justification

A team is preparing to release a new version of a checkout API: 20,000 requests/minute, continuous availability required, billing errors unacceptable, weighted routing and per-version metrics available. The new version adds a data column, while the old version can still read the expanded schema. The system has 25% spare capacity.

**Evaluation:**

- **Recreate:** unsuitable because it intentionally disrupts the entire checkout flow.
- **Rolling Update:** can maintain availability with readiness probes and sufficient capacity, but requests start hitting the new version as Pods are replaced, making exact 1–2% traffic control difficult.
- **Blue-Green:** offers a fast switch back to blue if blue stays alive, yet shifting 100% to green can let billing errors spread widely before alerts fire; running full parallel environments could also exceed the 25% spare capacity.
- **Canary:** better suited for limiting initial exposure and verifying business invariants, **provided** metrics detect billing errors immediately and no cascading impact hits shared data.

A sensible plan is internal testing first, then a 1% canary, stepping up through release gates. Wait times at each step must be based on sample volume and real user flows; never auto-advance solely because a fixed timer expired. Upon any billing error or reconciliation discrepancy, stop immediately, return traffic to stable, audit transactions processed by the canary, and choose an appropriate data recovery measure. Only retire the stable version after the rollback window closes and data compatibility is confirmed.

**Variations:** If the release only updates an internal UI, tolerates a 5-minute maintenance window, and lacks spare capacity, Recreate inside a maintenance window may make more sense. If the change involves a backward-incompatible DB migration, redesign the migration order or schedule downtime and data recovery; choosing Canary or Blue-Green will not resolve incompatibilities on its own.

## 8. Hands-On Lab: Measuring Blast Radius and Recovery Time Yourself

In a staging environment with simulated traffic, prepare a healthy `v1` and a `v2` containing a controlled fault on a test endpoint. Never use faults that cause real data loss.

1. **State assumptions:** document the SLO, allowable downtime, error thresholds, expected detection time/RTO, and rollback criteria. Identify which data fields `v1` and `v2` read/write concurrently.
2. **Run Rolling Update:** configure `maxSurge`, `maxUnavailable`, and readiness; measure available Pods, failed requests, and rollout speed; run `rollout undo` and measure actual recovery time.
3. **Run Blue-Green:** verify green via a test route, switch the Service/route to green, observe routing propagation delay and when errors appear; switch back to blue and measure stabilization time.
4. **Run Canary:** shift 1% then 5% of traffic to `v2`, observe 5xx, p95 latency, and per-version business metrics; trigger the stop condition to bring traffic back to 0%.
5. **Verify data:** confirm `v1` runs properly after `v2` writes data; rehearse a scenario where the old version cannot read a schema change and state the remediation before going to production.
6. **Report:** compare affected request counts, measured downtime, peak resources, time from fault to alert, recovery time, and any unmet criteria.

Recording table for the lab session:

| Strategy | Affected Requests/Cohort | Measured Downtime | Peak Resources | Detection Time | Recovery Time | Data Findings |
|---|---|---|---|---|---|---|
| Recreate | Fill after testing | … | … | … | … | … |
| Rolling Update | … | … | … | … | … | … |
| Blue-Green | … | … | … | … | … | … |
| Canary | … | … | … | … | … | … |

**Completion criteria:** learners can explain why the traffic percentage sent to the new version does not always equal the blast radius of a fault; justify strategy selection using measurable constraints; prove the old version still operates on post-release data; and present evidence from metrics/logs showing whether rollback actually met RTO.

## 9. Pre-Production Decision Checklist

- [ ] Critical functions and unacceptable harm thresholds are defined.
- [ ] SLO/baseline and business error metrics exist per version, user cohort, or API route.
- [ ] Initial exposure scope and traffic ramp-up/ramp-down plan are defined.
- [ ] Readiness, availability, spare resources, and concurrent version execution are verified.
- [ ] API, schema, queue/event, and config compatibility between old/new versions are verified.
- [ ] A **rehearsed** rollback path exists, with clear decision ownership and post-rollback verification.
- [ ] Stop thresholds, observation windows, sample size requirements, and handling for insufficient data are set.
- [ ] Detection and recovery times are measured against RTO; data plans are checked against RPO.
- [ ] Mitigation exists for faults propagating through database/cache/queue, rather than relying solely on canary percentage.
- [ ] 100% traffic cutover or old-version teardown happens only when release gates are satisfied.

**Guiding principle:** choose a strategy based on **maximum tolerable harm, blast radius control, and verified recoverability**. Downtime and resource cost are vital constraints, but they are no substitute for verifying business correctness and data compatibility.
