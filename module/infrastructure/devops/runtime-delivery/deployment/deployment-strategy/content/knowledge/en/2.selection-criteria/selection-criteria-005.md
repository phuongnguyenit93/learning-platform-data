# Defining Traffic Orchestration and Per-Version Observability Capabilities

**Chapter: Selection Criteria**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. Within the runtime delivery workflow, a deployment strategy determines how long old and new versions coexist, how users are shifted to the new version, how many extra resources the system requires, and the blast radius when a release fails.

This lesson compares Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. Learners will practice shifting traffic, checking health, observing releases, maintaining data compatibility, and rolling back on Kubernetes or cloud platforms.

## 1. Required Capabilities for Versioned Deployments

A solid deployment strategy must answer six questions:

1. **Which version is receiving traffic?** Can you accurately identify the workload, image, revision, or release ID serving requests?
2. **How is traffic shifted?** Switched all at once, shifted batch-by-batch across Pods, or ramped up by percentage?
3. **When does the new version receive traffic?** Does the system verify readiness and serving capability before adding Pods to Endpoints?
4. **How do we know the release is healthy?** Can error rates, latency, resource usage, and business metrics be compared across versions?
5. **Do both versions share data safely?** During rollout, can old and new versions concurrently read and write to the current schema and message formats?
6. **How fast can we recover?** Can traffic be shifted back to the stable version, the old image restored, and service health verified post-rollback?

Distinguish three frequently confused concepts:

- **Health checks** determine whether a process has started, is alive, or is ready to accept traffic.
- **Observability** provides evidence of system behavior via metrics, logs, and traces, including per-version quality.
- **Rollback** is the procedure for returning a service to a prior safe release state. Reverting a Deployment does not automatically undo data changes or external side effects.

## 2. Comparing the Four Deployment Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Deployment approach | Stop old version, then create new version | Replace Pods in batches | Spin up new environment in parallel, then shift traffic | Send a small percentage of traffic to new version, then ramp up |
| Downtime | Usually incurs downtime during replacement | Usually very low or near zero if capacity and readiness are right | Can be near zero if traffic switch point works well | Can be near zero if routing works well |
| Resources | Usually only needs one workload set at a time | Needs extra capacity per `maxSurge` | Highest; usually maintains nearly two workload sets | Needs stable workload plus extra capacity for canary |
| Blast radius | All users once the new version comes up | Expands Pod batch by batch | Jumps from 0 to 100% at cutover | Expands gradually with traffic percentage |
| Complexity | Low | Low to medium | Medium to high | High; requires weighted routing and strong observability |
| Rollback capability | Must redeploy old version; service may pause again | Can undo rollout if old revision remains available | Switch Service or load balancer back to old environment | Set canary weight to 0% or stop routing to new version |
| Notable risks | Downtime and bugs impact the entire service | Faulty version can take traffic mid-rollout; low capacity or bad probes stall rollout | Cutover moves all users at once; environments may not be equivalent | Bad metrics or unrepresentative sample traffic can lead to bad ramp decisions |

Statements about downtime are target conditions, not absolute guarantees. Open sessions, long-lived connections, load balancers, connection draining times, capacity, readiness probes, and external dependencies can all alter actual disruption duration.

### 2.1. Recreate

Recreate stops Pods belonging to the old version before creating Pods for the new version. In the interval between those steps, the Service may have zero ready endpoints, causing requests to fail or wait.

**Pros**

- Simple and easy-to-understand operations.
- No need to run two versions of the workload concurrently.
- Avoids certain scenarios where two versions process requests or write data simultaneously during transition.

**Limitations and risks**

- Downtime is a typical trait of this strategy.
- If the new version fails to start, the service remains down until the bug is fixed or the old version is redeployed.
- No phase to let a small group of users test the new version before all traffic shifts over.

**When to choose**

Use Recreate for internal workloads, tasks with scheduled maintenance windows, services that tolerate pauses, or cases where only one process instance may run at a time. Never pick it just because configuration is easy; explicitly confirm the acceptable downtime duration.

In Kubernetes, a Deployment can specify:

```yaml
spec:
  strategy:
    type: Recreate
```

When updating the Pod template, the Deployment terminates old Pods before creating new ones. Plan ahead for user notifications, handling in-flight requests, and recovery if the new version fails to operate.

### 2.2. Rolling Update

Rolling Update replaces Pods in batches. Some old Pods keep serving while new Pods are created and checked. Once a new Pod becomes Ready, it joins the Service's Endpoints; old Pods continue being replaced per rollout policy.

Two key parameters:

- `maxSurge`: maximum extra Pods allowed above desired replicas during an update.
- `maxUnavailable`: maximum Pods allowed to be unavailable during an update.

Example Deployment with 4 replicas, `maxSurge: 1`, and `maxUnavailable: 0`: Kubernetes can spin up one extra Pod, without proactively dropping available Pods below 4 during the rollout. This requires enough resources to run the surge Pod.

Example configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: store-api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: store-api
  template:
    metadata:
      labels:
        app: store-api
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/store-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

A Service can select all Pods of the application; Ready Pods of both old and new versions participate in serving during the transition:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-api
spec:
  selector:
    app: store-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

In this example, the `version` label aids querying and per-version analysis. The Deployment's selector uses only the stable `app` label; do not put changing version labels in `spec.selector.matchLabels`, as Deployment selectors are immutable.

**Pros**

- Reduces or eliminates downtime when healthy Pods and capacity suffice.
- No need to duplicate the entire environment.
- Can cap how many Pods are replaced concurrently.
- A sensible default choice for many stateless services.

**Limitations and risks**

- Two versions may receive traffic and access data concurrently for a period.
- If the readiness probe reports Ready too early, Pods unable to handle requests yet may still receive traffic.
- If CPU, memory, or quotas fall short for surge Pods, rollouts can slow down or get stuck.
- Bugs that only appear under live load may surface after several new Pods start receiving requests.

Rolling Update fits when frequent releases are needed, minimizing downtime is desired, and the application remains compatible across versions during transition.

### 2.3. Blue-Green

Blue-Green maintains two independent environments:

- **Blue** is the current version serving users.
- **Green** is the new version deployed and verified before taking primary traffic.

After Green passes health checks, integration tests, and business verification, the system switches the Service or load balancer from Blue to Green. Blue is retained for a window so traffic can switch back if needed.

Example using labels to distinguish two Pod groups. The Service currently selects Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-api
spec:
  selector:
    app: store-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The Green Deployment requires matching labels in its Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: store-api-green
spec:
  replicas: 4
  selector:
    matchLabels:
      app: store-api
      track: green
  template:
    metadata:
      labels:
        app: store-api
        track: green
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/store-api:2.4.0
          ports:
            - containerPort: 8080
```

In real environments, use a separate preview Service selecting `app: store-api` and `track: green` to test Green without shifting user traffic. After verifying Green is healthy, patch the main Service selector:

```bash
kubectl patch service store-api --type merge -p '{"spec":{"selector":{"app":"store-api","track":"green"}}}'
```

If bugs appear after cutover and Blue is still running, switch back:

```bash
kubectl patch service store-api --type merge -p '{"spec":{"selector":{"app":"store-api","track":"blue"}}}'
```

**Pros**

- New version can be verified in an isolated environment before serving users.
- Fast cutover and a clear routing-level rollback path.
- Easy to tell which environment receives primary traffic.

**Limitations and risks**

- Requires nearly double workload capacity while both environments coexist; data, caches, and auxiliary services may raise real costs further.
- Cutover still shifts most or all traffic simultaneously. A bug appearing only under production load can have wide impact immediately after switching.
- Green must match Blue on configs, secrets, network policies, permissions, and dependencies.
- Switching traffic back to Blue does not automatically undo data changes written by Green.

Blue-Green fits critical services needing fast cutover and clear rollback, when resource budgets permit running two environments.

### 2.4. Canary

Canary sends a small slice of traffic to the new version while the remainder stays on the stable version. Operations observes metrics and increases traffic percentages only when results remain within acceptable bounds.

An illustrative progression:

```text
Stable 100% / Canary 0%
          |
          v
Stable 95% / Canary 5%
          |
          v
Stable 90% / Canary 10%
          |
          v
Stable 75% / Canary 25%
          |
          v
Stable 50% / Canary 50%
          |
          v
Stable 0%  / Canary 100%
```

Each step needs an observation window and a sufficiently large request count. On bad signals, hold or drop Canary back to 0% before deciding how to proceed.

Standard Kubernetes Services pick endpoints via built-in Service load balancing; they do not provide per-version percentage policies. To control weighted traffic, use a supporting Ingress Controller, service mesh, progressive delivery controller, or cloud load balancer.

The example below illustrates configuring a Canary Ingress with **NGINX Ingress Controller**. The primary Ingress points to the stable Service; the Canary Ingress shares the same host and path while pointing to the new version's Service:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: store-api-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "10"
spec:
  ingressClassName: nginx
  rules:
    - host: store.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: store-api-canary
                port:
                  number: 80
```

With this setup, NGINX Ingress Controller distributes roughly 10% of requests to the Canary backend per controller policy. Actual ratios can be influenced by session affinity, long-lived connections, and routing config. Verify behavior on the specific controller version in use.

**Pros**

- Limits initial blast radius.
- Can catch performance or business bugs under production load before releasing to all users.
- Can halt or reduce traffic to the new version without replacing the entire workload.

**Limitations and risks**

- Requires weighted routing mechanisms and reliable telemetry.
- Must define which user groups or request types enter the Canary; overly small or unrepresentative samples can miss bugs.
- More complex operations due to tracking multiple versions concurrently.
- If both versions are data-incompatible, Canary can still cause failures even at low traffic percentages.

Canary fits when release risk is high, live-load verification is needed, and operations can compare metrics between stable and new versions.

## 3. Choosing a Strategy Based on Requirements

There is no single best strategy for every service. Clarify downtime limits, capacity, service criticality, traffic orchestration capability, and observability quality before deciding.

| Priority Requirement | Typically Suitable Strategy | Conditions to Confirm |
|---|---|---|
| Downtime acceptable, simple process needed, limited resources | Recreate | Maintenance window and recovery plan if the new version fails |
| Minimize downtime, frequent releases, versions compatible | Rolling Update | Accurate readiness probes, sufficient surge capacity, compatible schema |
| Verify new environment pre-cutover and fast rollback | Blue-Green | Resources to sustain two environments, equivalent configs, switchable routing |
| Limit affected users and evaluate gradually under live load | Canary | Weighted routing, per-version metrics, stop thresholds, and clear decision owner |

You can use the following decision flow:

```mermaid
flowchart TD
    A["Define allowable downtime"] --> B{"Is downtime acceptable?"}
    B -->|Yes| C{"Very tight resources and simple workload?"}
    C -->|Yes| D["Recreate"]
    C -->|No| E["Consider Rolling Update"]
    B -->|No| F{"Enough capacity for two environments?"}
    F -->|Yes| G{"Need to test full new environment pre-cutover?"}
    G -->|Yes| H["Blue-Green"]
    G -->|No| I{"Have weighted routing and per-version observability?"}
    F -->|No| I
    I -->|Yes| J["Canary"]
    I -->|No| K["Rolling Update and improve health checks, capacity, telemetry"]
```

Before finalizing a choice, answer:

- What is the maximum allowable downtime? Must in-flight requests be preserved?
- Is remaining capacity enough to run extra Pods or a full second environment?
- Can the system route by version or traffic ratio?
- Can metrics, logs, and traces be separated per version?
- Can old and new versions run together on the current data schema?
- How many steps does rollback take, how long does it last, and who is authorized to execute it?

## 4. Health Checking Before Shifting Traffic

In Kubernetes, the three probes serve distinct roles:

| Probe | Question | Kubernetes Action |
|---|---|---|
| Startup probe | Has the application finished starting? | Holds off other probes until startup succeeds |
| Readiness probe | Can the Pod accept requests right now? | Unready Pods are removed from Service serving endpoints |
| Liveness probe | Is the process still functioning normally? | Upon consecutive failures per config, the container is restarted |

Key principles when designing probes:

- Readiness must reflect real request-serving capability. Avoid returning success immediately when a process opens a port if it is still loading configs or connecting to mandatory dependencies.
- Liveness should inspect local process state. If it deeply checks every external dependency, an outage in an auxiliary service can trigger simultaneous restarts across all Pods.
- Startup probes help slow-starting apps avoid premature termination by liveness probes.
- Timeouts, periods, and failure thresholds must align with actual startup times and load profiles.
- Test probes under elevated load and dependency failures, not just on a local laptop.

Pod Ready is a prerequisite for receiving traffic through a Service, yet does not prove the new version works correctly at the business level. Therefore, health checks must pair with metrics observation and live request testing.

## 5. Observing Releases by Version

Before deploying, record the stable version's baseline. During and after rollout, compare the new version against baseline under comparable load conditions.

| Observation Area | Metrics to Track | Signals to Investigate |
|---|---|---|
| Reliability | Request success rate, HTTP 5xx, timeouts | Error rate rises after traffic shifts to new version |
| Latency | p50, p95, p99 latency | p95/p99 spikes even before error rate increases |
| Resources | CPU, memory, network, concurrent requests | CPU throttling, OOM, saturation, or queue buildup |
| Kubernetes | Pod Ready, restart count, probe failures, rollout progress | Pods repeatedly restarting or failing to become Ready |
| Business | Checkout success, payment success, completed jobs, or processed events | Infrastructure is green yet business outcomes drop |
| Dependencies | Database latency, connection pool, cache hit rate, queue lag | New version adds load or bottlenecks dependencies |

Every release should carry consistent identity metadata—such as image digest, release ID, commit SHA, and version. Attach these identifiers to logs, traces, and metrics as supported by your platform so you can answer:

- Which version produced the failed requests?
- Does the new version exhibit higher latency than the old version?
- When did errors begin relative to the traffic shift?
- Are error rates elevated on a specific route, user group, or deployment region?

A practical observation workflow:

1. Record pre-release baseline over a window carrying representative load.
2. Start rollout or shift a small traffic percentage.
3. Wait long enough with sufficient requests for metrics to be meaningful.
4. Compare error rate, latency, saturation, and business metrics across versions.
5. Increase traffic only when indicators stay within agreed thresholds.
6. Halt rollout or roll back when stop conditions occur.

For example, operations might specify halting Canary if the 5xx rate breaches alert thresholds, p95 latency rises significantly over baseline, or transaction success drops. Specific thresholds must be derived from SLOs, traffic profiles, and normal service variance; avoid a single fixed number for every application.

Logs help diagnose failed requests; traces follow requests across services; metrics expose trends and quantify impact. Tie all three to release IDs so post-release investigations rest on solid evidence.

## 6. Ensuring Data Compatibility Across Versions

Rolling Update, Blue-Green, and Canary can cause old and new versions to run simultaneously. Consequently, database schema, message, or internal API changes must support coexistence.

A common approach is **Expand – Migrate – Contract**:

1. **Expand:** Extend the schema compatibly, such as adding nullable columns or new tables. Do not drop or change the meaning of data the old version uses.
2. **Compatible deploy:** Release a version capable of working with both old and expanded schemas. If needed, the app reads both old and new formats or dual-writes during transition.
3. **Migrate:** Backfill old data to the new structure via a monitorable, rate-limited, safely re-runnable process.
4. **Switch:** Shift read logic or traffic to the new structure after verifying data completeness.
5. **Contract:** Drop old columns, tables, or logic only in a later release once no versions or consumers depend on them.

Example: version 1 reads `full_name`; version 2 needs `first_name` and `last_name`. Add the two new fields, deploy code reading both shapes, backfill data, switch read/write logic, and drop `full_name` only after all old workloads have stopped.

Checks to verify:

- Is the migration safe if run again?
- Does the old version continue operating after the schema expands?
- Can the new version handle records not yet backfilled?
- Can both versions write data concurrently without overwriting or losing updates?
- Can old consumers read new messages? Are versioning or multi-schema support needed?
- Can the application roll back while keeping the new schema intact?

Never assume an application rollback must accompany a database rollback. A destructive migration may be irreversible. In such cases, design compatible changes and prioritize restoring code or shifting traffic to a safe version; if altered data cannot revert, fix forward with a new release (roll-forward).

## 7. Controlled Rollback Procedures

Rollbacks must be prepared prior to release. Every release should retain immutable images or digests, revisions, routing configs, check results, and designated decision owners.

| Strategy | Primary Rollback Action | Items to Verify |
|---|---|---|
| Recreate | Redeploy stable version's image and config | Service may incur another outage during swap |
| Rolling Update | Undo to prior Deployment revision | Old ReplicaSet still available; schema remains compatible |
| Blue-Green | Switch Service/load balancer back to Blue | Blue remains healthy, shared data unaffected |
| Canary | Set weight to 0% or remove Canary route | Traffic actually left Canary; metrics return to steady state |

For a Deployment using Rolling Update, inspect history and undo:

```bash
kubectl rollout history deployment/store-api
kubectl rollout undo deployment/store-api
kubectl rollout status deployment/store-api --timeout=5m
kubectl get pods -l app=store-api -L version
```

If reverting to a specific revision:

```bash
kubectl rollout undo deployment/store-api --to-revision=3
```

After rolling back, verify both Kubernetes state and application behavior:

1. Is the desired version running and are Pods Ready?
2. Do Service endpoints point to the correct Pod group?
3. Have error rates and latency returned near baseline?
4. Have business metrics recovered?
5. Are queues, jobs, or in-flight requests backed up or duplicated?
6. Are databases and messages still compatible with the restored version?

Do not delete the old environment immediately after a Blue-Green cutover. Retain it long enough to observe the new version and drain open requests. For Canary, setting the ratio to 0% halts the release; still verify endpoints, metrics, and logs to confirm zero traffic reaches the faulty version.

A rollback is only complete once the service recovers and observability confirms it. Having `kubectl rollout undo` return success does not prove business operations are healthy.

## 8. Hands-On on Kubernetes or Cloud Platforms

Perform this in a recoverable lab or staging environment. Use a simple HTTP service with two versions, e.g. `store-api:1.0.0` and `store-api:2.0.0`, exposing health check endpoints and per-version metrics.

### Lab Exercise

**Step 1 – Preparation**

- Deploy version 1 and confirm the Service has healthy endpoints.
- Record replica count, CPU/memory, error rate, and latency as baseline.
- Confirm version 1's image can be redeployed.
- Check that the application supports the data schema shared with version 2.

**Step 2 – Test Recreate**

- Configure Deployment with `strategy.type: Recreate`.
- Update image to version 2.
- Watch endpoint counts and failed requests during replacement.
- Record time from when version 1 stops until version 2 is Ready.

**Step 3 – Test Rolling Update**

- Switch Deployment to `RollingUpdate`, setting `maxSurge` and `maxUnavailable` to fit lab capacity.
- Update image.
- Watch rollout via `kubectl rollout status` and Pods via `kubectl get pods -L version -w`.
- Confirm new Pods receive traffic only after readiness passes.
- Test rolling back to the previous revision and verify metrics.

**Step 4 – Test Blue-Green**

- Keep version 1 as Blue, deploy version 2 as Green.
- Use a preview Service to verify Green.
- Switch the main Service selector to Green.
- Observe metrics post-cutover; if errors occur, switch selector back to Blue.
- Measure cutover and rollback times.

**Step 5 – Test Canary**

- Configure an Ingress, service mesh, or load balancer supporting weighted traffic.
- Start with a small ratio, e.g. 5%.
- Send diverse enough requests to observe errors and latency.
- Step up percentages once acceptance criteria pass.
- Inject a controlled fault in the lab, confirm Canary can be stopped and traffic returned to stable.

**Step 6 – Test Data Compatibility**

- Add a new field in a backward-compatible way.
- Ensure version 1 keeps working with the expanded schema.
- Deploy version 2 and test both versions during coexistence.
- Test reverting to version 1 without dropping the new schema.
- Document which steps require roll-forward instead of reversing migrations.

### Result Recording Sheet

| Item | Result to Record |
|---|---|
| Strategy | Recreate / Rolling Update / Blue-Green / Canary |
| Measured downtime | Start time, end time, and number of affected requests |
| Resources | Max replicas, CPU, memory, and additional capacity |
| Traffic orchestration | How traffic shifted, ratios, and shift duration |
| Health checks | Which probes governed traffic admission |
| Observability | Error rate, p95/p99 latency, saturation, and business metrics per version |
| Data compatibility | Whether both versions ran concurrently on the current schema |
| Rollback | Action taken, recovery time, and evidence of service stability |

## 9. Selection Completion Criteria

A deployment decision is well-founded when operations can confirm:

- The chosen strategy satisfies downtime limits and resource budgets.
- Traffic reaches the new version only after health conditions are met.
- Traffic and errors can be identified per release/version.
- Baselines, proceed thresholds, and release stop thresholds exist.
- Schemas, APIs, and messages remain compatible while two versions coexist.
- Concrete rollback actions, owners, and recovery verification steps exist.

Choose a strategy based on your service's real operational capabilities. Recreate optimizes simplicity when downtime is acceptable; Rolling Update balances resources and continuity; Blue-Green prioritizes fast cutover at the cost of parallel environments; Canary prioritizes limiting blast radius and incremental evaluation via production data.
