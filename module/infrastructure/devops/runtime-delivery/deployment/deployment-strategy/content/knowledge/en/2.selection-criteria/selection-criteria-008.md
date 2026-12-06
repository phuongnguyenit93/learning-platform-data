# Choosing a Strategy Based on Change Characteristics Instead of One-Size-Fits-All

## 1. Objective: Matching Release Approach to the Change

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to deploy applications on Kubernetes or cloud platforms, shift traffic safely, verify health, observe releases, maintain data compatibility, and roll back when needed. This lesson focuses on the question: **for a specific change, should you use Recreate, Rolling Update, Blue-Green, or Canary?**

There is no single best strategy for every system. A small, stateless bug fix may fit Rolling Update. A change needing validation on a real user cohort may require Canary. A system with low downtime tolerance wanting an all-at-once traffic shift may pick Blue-Green. An internal app with a clear maintenance window and tight resources may accept Recreate.

The decision must weigh at least five factors:

- **Acceptable downtime:** how long can the service stop, when, and who is affected?
- **Resources:** are CPU, memory, nodes, DB connections, and budget sufficient to run two versions concurrently?
- **Risk level:** could a bug affect one request group, all users, shared data, or background jobs?
- **Observability and traffic control:** can versions be distinguished, traffic shifted by percentage or cohort, and releases halted rapidly?
- **Compatibility and rollback:** can the old version run against schemas, data, events, and state created by the new version?

## 2. Quick Comparison of the Four Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| How versions swap | Stops old version, then starts new version | Replaces Pods in batches | Prepares new environment in parallel, then switches traffic | Routes a portion of traffic or a user group to the new version |
| Downtime | Incurs downtime during swap; depends on stop and startup duration | Can be near-zero downtime with adequate capacity, readiness, and connection handling | Can be very low at cutover; must still account for open connections and dependency errors | Usually no downtime needed; bugs may appear only in the test cohort |
| Resources | Lowest during transition since two app groups are not maintained concurrently | Temporarily increases per `maxSurge` | High; typically needs enough resources for two application environments | Scales with new-version Pods plus routing/telemetry infrastructure |
| Initial traffic scope | New version takes traffic after old version stops | Traffic can hit old and new Pods concurrently during rollout | Primary traffic stays on Blue, then switches to Green | Limited by percentage, route, tenant, user, or cohort if infrastructure supports it |
| Notable risks | Service gap and startup failures extend outage duration | Two versions coexist; config or compatibility bugs can spread during rollout | Shifting all traffic exposes bugs widely; shared data remains a risk | Hard to measure under low traffic; shared data or resource impact can exceed Canary scope |
| Application rollback | Restart old version; may incur another outage | Can revert to prior Pod template if rollout history remains | Switch traffic back to Blue if Blue remains ready | Drop new-version traffic to 0 or revert initial cohort |
| Best suited when | Maintenance window acceptable, scarce resources, simple app | Frequent, backward-compatible changes wanting a simple default workflow | Fast cutover needed, spare resources and parallel environment available | High-uncertainty changes needing incremental validation on live traffic |

Ratings like "low," "high," or "near-zero downtime" are tendencies only. They depend on application design, platform, replica count, live load, probes, routing mechanics, connection draining, and operational procedures. No strategy can guarantee an SLA if underlying platform conditions are unmet.

## 3. Understanding Downtime and Resource Costs

### Recreate: Saving Resources in Exchange for a Pause

Recreate stops old instances before creating new ones. Between those two steps, zero application Pods exist to handle requests. If the application has one replica or lacks another redundancy layer, downtime is clearly visible. For apps running across multiple regions or buffered by queues, user-facing disruption may drop—thanks to surrounding architecture, not Recreate itself.

Advantages include straightforward operations, no need to keep two application versions running simultaneously, and avoiding issues caused by requests bouncing between two versions. This strategy helps when old and new versions cannot coexist due to resource locks, exclusive protocols, or environment constraints. However, if the new version fails to boot, the outage persists until fixed or reverted.

### Rolling Update: Balancing Resources and Continuity

Rolling Update replaces Pods in batches. When `maxSurge` is greater than 0, Kubernetes can create new Pods before deleting old ones. `maxUnavailable` caps the maximum Pods allowed to be unavailable during updates. A common setting for stateless services is `maxUnavailable: 0` with a small `maxSurge`, though exact values must match capacity and application startup speed.

This strategy requires temporary spare resources to run new Pods alongside remaining old Pods. For example, a Deployment with 6 replicas and `maxSurge: 2` can need capacity for up to 8 Pods during rollout. Actual usage is also shaped by Pod states, scheduling, quotas, and other limits. If a cluster sits near CPU/memory ceilings, new Pods get stuck `Pending` and stretch rollouts.

Rolling Update does not automatically guarantee zero downtime. Faulty readiness probes, old Pods stopping before new ones truly serve, node resource exhaustion, overly short `terminationGracePeriodSeconds`, or apps failing to drain connections can all drop requests.

### Blue-Green: Paying Resources for a Clean Switch Point

Blue is the currently serving environment; Green is the new environment built in parallel. After verifying Green, operators switch the router or load balancer to Green. Blue can be retained temporarily for rapid fallback if bugs appear.

Because both environments coexist, application-layer resources typically double if both run at full capacity. Not all infrastructure must be duplicated: databases, queues, or shared services may be shared. That sharing also introduces compatibility risk: if Green writes a schema Blue cannot read, routing back to Blue is no longer a safe rollback.

Cutover can be fast, yet requires verifying Green's health beforehand along with routing configs, DNS/load balancers, sessions, long-lived connections, and propagation delays. Deleting Blue immediately post-cutover throws away fast-rollback benefits.

### Canary: Gradual Exposure Requiring Strong Observability

Canary sends a slice of traffic or a user cohort to the new version, stepping up gradually while metrics stay within bounds. For example, progression might go 1% → 5% → 20% → 50% → 100%; these steps are illustrative and must fit traffic volume, risk, and needed observation windows.

Canary helps catch bugs that only appear under live traffic, real data, or specific client groups. Yet it demands weighted or cohort-capable routing, per-release metrics and logs, and operators or automation authorized to halt rollouts. Under low traffic, 1% may yield too few requests to conclude anything. A database migration, shared cache, or event schema change can still impact 100% of the system even while Canary handles just 1% of requests.

**Kubernetes note:** Standard Deployments and Services do not provide exact percentage-based HTTP traffic splitting across two Deployments. Percentage or header/cookie Canary requires capabilities from your Ingress controller, Gateway API implementation, service mesh, or cloud load balancer. Verify your platform's exact behavior; never infer traffic ratios from Pod count ratios.

## 4. Selecting a Strategy by Change Characteristics

| Release Characteristics | Usually Sensible Choice | Rationale and Checks Required |
| --- | --- | --- |
| Small, stateless, backward-compatible fix needing frequent releases | Rolling Update | Simple, CI/CD-friendly; requires proper readiness, capacity, and draining |
| Internal app used during business hours, maintenance window available, tight resources | Recreate | Accepts brief announced downtime; confirm old version can restart |
| New version needs full build and validation before shifting all traffic | Blue-Green | Allows testing Green pre-cutover and fast revert to Blue; needs parallel resources and compatible data |
| Uncertain algorithm, dependency, performance, or business behavior change | Canary | Validates on a small group first and ramps up; needs clear cohort, sufficient metric samples, and stop trigger |
| API change while older clients remain active | Rolling Update or Canary | Safe only when contracts stay compatible; test old clients against new servers and vice versa if needed |
| Large data migration or schema change that could break the old version | Do not pick traffic strategy before having a data plan | Roll out compatible migrations split into expand/migrate/contract; traffic strategies cannot fix incompatible schemas |
| Stateful app, single-writer, or exclusive lock holder | Recreate or dedicated transition procedure | Must govern data ownership, leader election, fencing, and stop/start ordering |
| Need to test on a specific tenant, region, or staff group | Cohort-based Canary | Routing and telemetry must identify the cohort; prevent test-group leakage |

Distinguish **the risk of running new binaries** from **the risk of data and business changes**. Blue-Green can switch traffic rapidly, yet if a migration broke compatibility, switching back to Blue still fails to restore correctness. Likewise, Canary limits new requests, yet cannot isolate every side effect on shared databases or queues.

## 5. Repeatable Decision Process for Every Release

Before selecting a strategy, answer these questions in order:

1. **What is the maximum allowable downtime?** If zero or near-zero is required, rule out Recreate unless another verified redundancy layer exists.
2. **Is capacity sufficient for overlap?** Sum new Pods, old Pods, node limits, autoscaling, quotas, DB connections, and cost. If insufficient, shrink rollout scope, add capacity, or consider Recreate inside a maintenance window.
3. **Must we test on a subset of users?** If yes, define the cohort and Canary-capable routing. If testing the full environment pre-cutover suffices, Blue-Green may fit better.
4. **Is rapid revert required?** Blue-Green retaining healthy Blue provides a crisp switch point; Rolling Update rolls back workloads via rollout history; Canary drops new traffic to 0. All three still demand data compatibility.
5. **Which metrics prove the release is healthy?** Lock down SLIs/SLOs, baselines, observation windows, minimum sample counts, and stop thresholds upfront.
6. **Is the change compatible during overlap?** Verify APIs, schemas, caches, events, jobs, sessions, and older clients. If unproven, resolve compatibility before opening traffic.

A concise way to document the decision in a change plan:

| Item | Example for Checkout v2 |
| --- | --- |
| Change | Add payment method validation and update fee calculation logic |
| Failure impact | Could drop payment success rate |
| Acceptable downtime | Very low |
| Overlap capacity | Room for 2 extra app Pods; database connection pool is constrained |
| Initial scope | Canary for internal tenant, then expand by cohorts |
| Traffic ramp conditions | 5xx, p95, payment success rate, and reconciliation errors within agreed bounds |
| Stop conditions | Payment errors spike, amount discrepancies, or queue lag breaches threshold |
| Rollback | Drop v2 traffic to 0, keep schema compatible, reconcile generated transactions |

This example illustrates planning structure; numeric thresholds must come from your real system's baseline and SLO.

## 6. Hands-On on Kubernetes

The examples below use namespace `demo` and app `checkout`. Replace images, namespaces, probes, and resources for your lab environment. Never apply directly to production without verifying context and permissions.

### 6.1. Recreate

Declare the strategy in the Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

When updating a Deployment using Recreate, the controller stops Pods in the old ReplicaSet before creating Pods for the new version. Watch ready endpoint counts during transition to observe the gap. Readiness probes verify new Pods are ready before receiving traffic, yet do not eliminate the gap after old Pods stop.

### 6.2. Rolling Update

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

With 4 replicas, this permits creating up to 1 Pod above desired replicas and aims not to reduce available Pods during rollout. Capacity for the extra Pod is required. `terminationGracePeriodSeconds` grants the app time for controlled termination; the app must still catch termination signals and stop accepting new requests properly.

### 6.3. Blue-Green Using Two Deployments and One Service

In a simple model, create two Deployments with different labels, e.g. `version: blue` and `version: green`. The Service selects Blue while serving:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo
spec:
  selector:
    app: checkout
    version: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

After deploying and verifying Green, update the Service selector to `version: green` via a prepared manifest or controlled rollout workflow. Before cutover, confirm Green is Ready, test endpoints, verify configs, and confirm data compatibility. Keep Blue running during observation to switch the selector back if needed. Changing a selector does not automatically handle sessions, in-flight requests, WebSockets, or database migrations.

### 6.4. Canary

One Canary approach creates Deployments `checkout-v1` and `checkout-v2`, then configures a Gateway, Ingress controller, service mesh, or cloud load balancer to split traffic. A weighted policy conceptually resembles the following, though actual syntax depends on installed controllers and APIs:

```yaml
# Conceptual illustration only; not a universal manifest across clusters.
routes:
  - destination: checkout-v1
    weight: 95
  - destination: checkout-v2
    weight: 5
```

Before use, check documentation and CRD/APIs of your cluster's routing layer. Verify actual request counts per version and confirm handling of retries, sticky sessions, headers, cookies, and long-lived connections. Without a weighted router, you can use fixed cohorts or application-level feature flags, provided exposed groups are measurable.

### 6.5. Observing and Verifying Rollouts

```bash
# Confirm context and namespace before operating.
kubectl config current-context
kubectl -n demo get deployments

# Monitor rollout and Pod status.
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo get pods -l app=checkout -L version -w

# Inspect Service and EndpointSlices receiving traffic.
kubectl -n demo get service checkout -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# View history and revert to previous Pod template if needed.
kubectl -n demo rollout history deployment/checkout
kubectl -n demo rollout undo deployment/checkout
```

`rollout status` only confirms Deployment progress under Kubernetes conditions. It does not prove business correctness, measure live traffic percentages, or verify data compatibility. Run `rollout undo` only after confirming the target Deployment, revert revision, and data impact; it does not undo migrations or external side effects.

## 7. Health Checks and Release Observability Drive Decisions

Kubernetes' three probes play distinct roles:

- **Startup probe:** grants the app startup time; until it succeeds, liveness/readiness checks are deferred in the standard manner.
- **Readiness probe:** decides whether a Pod should receive traffic. When readiness fails, the endpoint is typically removed from the Service's ready endpoints.
- **Liveness probe:** decides whether a container needs restarting. Overly sensitive settings can trigger restart loops when the app is merely under heavy load or a dependency slows briefly.

Probes should reflect real state. Avoid returning HTTP 200 on readiness before the app can actually serve requests. Likewise, avoid tying liveness rigidly to external databases or services if a dependency outage would restart every Pod continuously. Test startup times, timeouts, failure thresholds, and behavior during dependency faults.

Monitor at minimum these signals, broken down by `version`, `release`, route, or cohort wherever possible:

| Area | Metrics or Signals | Meaning |
| --- | --- | --- |
| Availability | Ready replicas, ready endpoints, restarts, OOMKilled, Pod Pending | Detects resource shortages or startup failures |
| HTTP | 5xx rate, timeouts, throughput, p95/p99 latency | Compares new version behavior against baseline |
| Business | Successful payments, valid orders, retry rates, reconciliation errors | Catches bugs even when HTTP returns 2xx |
| Shared resources | Node CPU/memory, DB connections, lock waits, cache errors | Spots impacts extending beyond the new traffic slice |
| Asynchronous | Queue lag, retries, dead-letter, duplicate events | Catches bugs surfacing after initial HTTP requests |
| Routing | Actual request ratios per version, tenant, or cohort | Confirms traffic shifting rules took effect |

Before release, lock down baselines, stop thresholds, observation windows, and decision owners. For example: stop ramping Canary if payment success drops past agreed bounds, `v2` 5xx spikes noticeably, or queue lag grows continuously. Never reuse one generic threshold across every service; base limits on SLOs, normal variance, and adequate sample counts.

## 8. Data Compatibility Determines Whether Rollback Is Safe

During Rolling Update, Blue-Green, and Canary, old and new versions may concurrently read/write databases, caches, queues, or sessions. Even Recreate does not eliminate the risk of new data preventing the old version from running again. Therefore, assess compatibility before selecting how traffic shifts.

Check at minimum these scenarios:

| Scenario | Question to Answer |
| --- | --- |
| v2 reads old data | Can it handle unbackfilled records, null fields, and legacy enums? |
| v1 reads data written by v2 | Can v1 understand new fields, enums, states, and formats? |
| Old client calls new API | Does the new API preserve contracts older clients rely on? |
| Old worker receives new event | Can old consumers safely ignore optional fields or handle new schemas? |
| Application rollback | Can v1 run on the current schema and process existing events? |

For schema changes, favor **Expand → Migrate → Contract**:

1. **Expand:** add new columns or fields so the old version keeps running; do not drop or repurpose old fields yet.
2. **Migrate:** deploy code reading both old and new shapes; backfill data in re-runnable batches; if dual-writing, establish the source of truth and handle partial write failures.
3. **Contract:** drop old fields or format support only after confirming zero Pods, clients, jobs, or rollback plans depend on them.

Example renaming `customer_name` to `buyer_name`: add `buyer_name`, let new code fall back to reading `customer_name`, sync data, and test both versions. Drop `customer_name` only in a later release once compatibility is no longer needed. The same rule applies to cache keys, serializers, event schemas, tokens, and background jobs.

## 9. Designing Rollback by Strategy

| Strategy | Revert Action | Mandatory Post-Revert Checks |
| --- | --- | --- |
| Recreate | Stop new version and redeploy old image/config | Old version boots on current schema; account for renewed downtime |
| Rolling Update | Use rollout history/undo or redeploy known good revision | Old Pods Ready, Service endpoints accurate, errors and latency return to baseline |
| Blue-Green | Switch route or selector back to Blue | Blue remains healthy, Green writes compatible with Blue, open requests handled |
| Canary | Stop ramping, route traffic/cohort back to v1 or 0% v2 | Zero new requests hit v2; audit generated events, caches, DB writes, and side effects |

Application rollback and data rollback are separate tasks. `kubectl rollout undo` only restores a Deployment's Pod template; it does not revert migrations, delete new records, refund payments, recall emails, or unpublish emitted events. Before release, classify which migrations are reversible, which need forward-fixes, and what data requires reconciliation or compensation.

Incident response sequence when errors appear:

1. Halt traffic expansion or turn off relevant feature flags.
2. Capture release ID, timestamps, essential logs/traces, migration versions, and pending event info.
3. Determine whether `v1` can run safely against current data.
4. Restore workloads or routing following tested procedures.
5. Re-verify app, database, cache, queue, and business metrics; resolve incomplete transactions or side effects.

Never end a rollback simply because old Pods are Ready. Only declare the system stable once business flows, data, and asynchronous tasks also return to acceptable states.

## 10. Scenario Exercise

An order service runs 4 replicas continuously. Release `v2` changes shipping fee calculations, adds `EXPRESS` to the delivery method enum, and changes cart cache structure. Older mobile clients remain supported for at least two months. The cluster can spare at most 2 extra Pods during peak hours; the team has a weighted-routing Gateway and per-release dashboards.

Select a strategy and build a plan covering these requirements:

1. State acceptable downtime and evaluate Recreate.
2. Calculate temporary resource needs for Rolling Update with `maxSurge: 1` and `maxSurge: 2`; identify conditions causing `Pending` rollouts.
3. Evaluate Blue-Green when keeping both environments and checking data compatibility on revert.
4. Design Canary steps by cohort or weight, alongside metrics and stop thresholds.
5. Prove older clients and `v1` can handle data generated by `v2`.
6. Write a rollback plan covering application, cache, database, and events.

One reference approach is **Canary after completing data compatibility work**. First, expand the schema or enum so `v1` and old clients keep working; version cache keys or maintain compatible readers; deploy consumers able to process new events. Next, send an internal cohort or small traffic slice to `v2`, watching fee accuracy, API errors, latency, and cache errors. Ramp percentages only with sufficient samples and all metrics within thresholds. If bugs surface, return traffic to `v1`, retain the compatible schema, and reconcile orders priced under the new logic.

Canary fits here because a weighted Gateway and per-release dashboards exist, while business logic changes benefit from cohort verification. Rolling Update could still work if simplicity is prioritized and compatibility is proven; Blue-Green helps if testing the full new environment pre-cutover is required, though it demands heavy capacity; Recreate poorly serves continuous-availability needs. Final choices must rest on compatibility test outcomes and real SLOs.

## 11. Pre-Finalization Checklist

- [ ] Maximum downtime and affected user groups are defined.
- [ ] Capacity is sized for concurrent old and new version execution.
- [ ] Routing layer actually supports the planned traffic shift method.
- [ ] Startup, readiness, liveness, and connection draining are verified.
- [ ] Dashboards separate metrics by version/release and track business KPIs.
- [ ] Stop thresholds, observation windows, and decision owners are set.
- [ ] Compatibility tested across APIs, schemas, caches, events, jobs, and old clients.
- [ ] Rollback plans cover application, data, and external side effects.
- [ ] Rollback procedures have been rehearsed in an appropriate environment.

Select a strategy based on the change, resource constraints, downtime tolerance, traffic control, and recoverability. Recreate optimizes simplicity and resources when pauses are acceptable; Rolling Update suits frequent, well-compatible releases; Blue-Green prioritizes crisp cutovers with fast revert; Canary prioritizes gradual exposure to uncertain changes. In every case, health check quality, observability, and data compatibility decide whether a release is truly safe.
