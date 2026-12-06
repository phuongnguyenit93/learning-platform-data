# Progressive Traffic Shifting with Stop Criteria and Rollback Plans

## Why Shift Traffic Progressively?

When releasing a new application version to production, switching all users to it immediately can create a large blast radius if compatibility, performance, data, or dependency issues arise. A release may pass unit tests and staging yet still fail under real load, real data, or traffic patterns rarely seen in testing.

Progressive traffic shifting introduces the new version to serve incremental portions of traffic, observing results at each step before increasing the share. If negative signals breach thresholds, the operations team stops raising traffic or routes traffic back to the stable version.

In Kubernetes, this coordinates Deployments, Services, readiness probes, Gateways/Ingress or service meshes, telemetry, and release workflows. A Kubernetes Deployment replaces Pods via a RollingUpdate strategy, but RollingUpdate alone does not enforce exact traffic ratios between two versions. Splitting traffic by percentage requires a routing layer that supports weighted backends or an equivalent mechanism.

The goal is to contain blast radius, catch regressions early, protect data, and revert to a stable serving state within a defined recovery time.

## 1. Release and Traffic-Shifting Models

| Model | How It Works | When Appropriate | Things to Watch |
|---|---|---|---|
| Rolling update | Gradually replaces old Pods with new Pods in the same workload | Compatible changes, stateless apps, solid readiness probes | Not an independent percentage traffic split between two releases |
| Canary | Shifts a small percentage of traffic to the new version, then increases gradually | Validating on live traffic with a small blast radius | Requires weighted routing and version-aware telemetry |
| Blue/green | Maintains two environments/backend groups; switches traffic to the new one when ready | Fast cutover needed while keeping old version on standby for rollback | Higher capacity overhead; data and sessions must stay compatible |
| Shadow/mirroring | Copies requests to the new version without returning its responses to users | Checking behavior, latency, or capacity before serving live traffic | Must suppress side effects and prevent duplicate data writes |
| A/B testing | Segments users to compare variants against product goals | Evaluating UI or behavioral changes by cohort | Cohort assignment must be sticky; criteria differ from technical canary checks |

Canary releases focus on operational release risk. A/B testing focuses on outcomes across user cohorts. A release may use both, though they should not be treated as serving the same goal.

### RollingUpdate Does Not Equal Weighted Routing

Deployment RollingUpdate controls old and new Pod counts during replacement via `maxSurge` and `maxUnavailable`. A Service selects endpoints via selectors and endpoint readiness; standard Kubernetes Services have no weight field to split 95% of requests to old Pods and 5% to new Pods.

When weighted routing is needed, options include:

- Gateway API with a controller supporting weights on `backendRefs`.
- An Ingress controller offering canary/weighted routing features.
- A service mesh capable of route-based traffic splitting.
- External load balancers or API gateways supporting weighted backends.

Verify the specific controller implementation. Kubernetes accepting an API object does not guarantee the controller implements every declared routing feature.

## 2. Defining Preconditions Before Starting

Before shifting traffic, the new version must meet baseline technical and business preconditions.

**Application and workload**

- Image is verified and referenced by immutable digest.
- New Deployment has enough Ready replicas.
- Readiness probes reflect actual request-serving capability.
- Startup/liveness probes do not trigger restart loops.
- Resource requests/limits cover expected load.
- Graceful shutdown and connection draining have been tested.

**Routing and platform**

- Gateway/Ingress/service mesh has applied the route configuration.
- Backend Services have EndpointSlices containing the expected Ready Pods.
- DNS, TLS, NetworkPolicies, and egress to dependencies work.
- Controller supports weighted routing and reports healthy status.
- Spare capacity exists to run both versions concurrently.

**Data and compatibility**

- Database schemas are compatible with both old and new versions during transition.
- Message/event schemas are compatible with active producers and consumers.
- Sessions, caches, and temporary data have a clear sharing or transition strategy.
- Backups, snapshots, or data recovery plans are ready for risky changes.

**Observability**

- Dashboards or queries split metrics by release/version.
- Baseline metrics of the stable version are recorded prior to changes.
- Alerts and on-call responders are assigned.
- A release ID links image digest, route changes, and deployment events.

Do not start a canary if you cannot distinguish new-version metrics from old-version metrics. Service-wide aggregate metrics can mask failures affecting only a small Pod subset.

## 3. Designing Traffic Stages

A canary plan might step weights upward as follows:

~~~text
Stable v1: 100%   Canary v2: 0%
Stable v1: 99%    Canary v2: 1%
Stable v1: 95%    Canary v2: 5%
Stable v1: 90%    Canary v2: 10%
Stable v1: 75%    Canary v2: 25%
Stable v1: 50%    Canary v2: 50%
Stable v1: 0%     Canary v2: 100%
~~~

This is merely an example. Percentages and step counts depend on traffic volume, risk level, observation duration, and recovery speed. On low-traffic services, a 1% step may yield too few samples to evaluate; on high-financial-impact or heavy-data systems, smaller steps and longer bake times may be needed.

For each stage, predefine:

- New-version traffic share.
- Minimum bake/observation duration.
- Minimum request or transaction count to observe.
- Comparison metrics against baseline/control.
- Warning thresholds, stop thresholds, and decision authority.
- Conditions required to promote to the next stage.

Never increase traffic merely because a timer expired. If sample size is insufficient or metrics remain unstable, hold the current weight and keep observing.

## 4. Selecting Measurable Stop Criteria

Stop criteria must be defined upfront, combining technical metrics, platform signals, and business outcomes.

| Category | Metrics or Signals | Example Stop Condition |
|---|---|---|
| Availability | HTTP 5xx, failed requests, timeouts | Canary error rate exceeds absolute threshold or significantly exceeds control |
| Latency | p95/p99, per-route duration | Latency breaches SLO or degrades beyond allowed delta vs. baseline |
| Saturation | CPU throttling, memory, connection pools, queue depth | Canary persistently saturates or builds backlog above threshold |
| Workload health | Pod Ready, restart count, OOMKilled, probe failures | Insufficient Ready replicas or abnormal spike in restarts/probe failures |
| Dependency | Database errors, cache misses, broker lag, external API failures | Dependency errors rise due to the new version |
| Data correctness | Validation failure rate, duplicates, missing records | Data discrepancies or inconsistent transactions detected |
| Business outcome | Checkout success, payment success, job completion | Business completion rate drops past threshold |
| Security | Admission denials, auth failures, policy violations | Unauthorized access or policy breach detected |

### Hard Stop vs. Soft Stop

- **Hard stop:** risks data loss, unauthorized access, corrupted transactions, widespread errors, or safety breaches. Immediately halt traffic increases and trigger rollback.
- **Soft stop:** degraded metrics lacking conclusive impact evidence or potentially skewed by small sample sizes. Hold current weight, investigate, and resume only after reaching a clear conclusion.

An illustrative example of thresholds:

- Canary 5xx rate exceeds control by at least 1 percentage point across two consecutive windows.
- Canary p95 latency breaches SLO across two consecutive windows.
- Ready Pod ratio drops below 95% during the observation window.
- Any sign of data corruption or security breach triggers an immediate hard stop.

These numbers are not production defaults. Pick thresholds grounded in your service's SLO, baseline, volume, and risk tolerance.

### Requiring Sufficient Sample Size Before Deciding

At low traffic shares, a handful of failures can swing error rates wildly. Conversely, a small percentage error rate can affect many users when request volume is massive.

Therefore, every stage needs:

- Minimum request or transaction count.
- Minimum observation window.
- Side-by-side comparison of canary against control over the identical time window.
- Breakdowns by route, region, client type, or tenant when relevant.
- Explicit rules for handling low traffic or missing metrics.

Never treat missing metrics as proof of health. If the telemetry pipeline drops data or fails to differentiate versions, halt promotion until observability is restored.

## 5. Measuring Canary and Control Separately

For fair comparison, metrics should carry bounded-cardinality labels such as service, version/release, route template, status class, cluster, and region.

Example metrics:

~~~text
http_server_requests_total{
  service="catalog-api",
  version="v2",
  route="/products/{id}",
  status_class="5xx"
}
~~~

~~~text
http_server_request_duration_seconds_bucket{
  service="catalog-api",
  version="v2",
  route="/products/{id}",
  le="0.5"
}
~~~

Never put user IDs, request IDs, or URLs containing raw entity IDs into metric labels, as cardinality explodes rapidly. Use trace IDs in traces and logs when investigating individual requests.

Compare:

- Error rates by version and route.
- p50/p95/p99 latency by version.
- Actual request volume and traffic distribution.
- CPU/memory/connection pool usage per workload.
- Business success rate per release/cohort.

Canary and control must handle comparable traffic mixes. If the canary receives only lightweight requests or traffic from a single region, comparisons will not represent full production load.

## 6. Configuring Two Backends on Kubernetes

A clean structure runs two independent Deployments and two Services. The old Service selects Pods labeled version `v1`; the new Service selects Pods labeled version `v2`.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-v1
  namespace: commerce
spec:
  selector:
    app: catalog-api
    version: v1
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-v2
  namespace: commerce
spec:
  selector:
    app: catalog-api
    version: v2
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Each Deployment must set the matching version label on its Pod template. Ensure the `v1` Service cannot accidentally select `v2` Pods; verify selectors and EndpointSlices before shifting traffic.

## 7. Weighted Routing with Gateway API

A Gateway API `HTTPRoute` can declare multiple backends with weights. This requires a Gateway controller supporting weighted `backendRefs` and the corresponding CRDs installed.

Example initially shifting 5% of traffic to `v2`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-api
  namespace: commerce
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /products
      backendRefs:
        - name: catalog-v1
          port: 8080
          weight: 95
        - name: catalog-v2
          port: 8080
          weight: 5
~~~

Weights express relative proportions among backends in the same rule. Weights `95` and `5` specify a 95:5 target ratio; they do not guarantee exact splits on every 100 requests. Actual ratios are affected by connection reuse, session affinity, retries, request count, controller implementation, and traffic patterns.

Gateway API defines the standard API, while the Gateway controller implements the dataplane. Before production use, confirm your controller supports the HTTPRoute version, weighted backends, required protocols, status conditions, and unhealthy-backend behavior.

In this example, the `HTTPRoute` sits in namespace `commerce` while the `Gateway` sits in `gateway-system`. The Gateway listener's `allowedRoutes` must permit HTTPRoutes from namespace `commerce`; otherwise the route will fail to attach even though the YAML is valid. Both backend Services reside in the same namespace as the HTTPRoute, so `backendRefs` omit explicit namespaces.

### Stepping Up Weights by Stage

Each weight adjustment must be reviewed and logged alongside the release ID. For example:

| Stage | catalog-v1 | catalog-v2 | Gate Before Advancing |
|---|---:|---:|---|
| Baseline | 100 | 0 | Baseline recorded |
| Small canary | 99 | 1 | Health and telemetry valid |
| Canary | 95 | 5 | Sufficient samples, zero stop criteria triggered |
| Expand | 90 | 10 | Business metrics stable |
| Expand | 75 | 25 | Dependencies and capacity stable |
| Expand | 50 | 50 | Observation window satisfied |
| Complete | 0 | 100 | Release confirmed successful |

If a stage fails its gate, hold or revert to the previous weight depending on incident severity. Never auto-promote to the next stage while metric data is missing.

## 8. Canary via Ingress or Service Mesh

If your platform uses an Ingress controller rather than Gateway API, check its canary/weighted routing features. Some controllers rely on vendor-specific annotations or custom resources, making manifests non-portable across implementations.

A service mesh can route by request percentage, headers, subsets, or identity. That helps for L7 routing, gRPC, or multi-route scenarios. However, a mesh adds a control plane, sidecar/ambient dataplane, policies, and telemetry to operate.

Choose the routing layer based on requirements:

- If you only need weighted HTTP splitting, a Gateway or API gateway may suffice.
- If you need header-based routing, retry policies, circuit breaking, or service-to-service mTLS, a service mesh may fit better.
- If shifting traffic outside the cluster between two endpoints, load balancers or DNS/global traffic managers may be involved, though TTLs and convergence delays must be factored in.

Never rely on DNS weights expecting instant rollback. Resolvers, clients, and proxies can cache DNS past configured TTLs, and active connections do not migrate simply because DNS records change.

## 9. Readiness, Draining, and Long-Lived Connections

When shifting traffic, new Pods must be Ready before taking requests. When scaling down traffic or removing old Pods, in-flight requests must be given time to finish.

A Pod template can configure:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.internal/catalog/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
        failureThreshold: 2
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 10"]
~~~

This is an illustrative config; the image must include a shell if using that `preStop` command. In real applications, implement proper shutdown hooks to stop accepting new requests, finish active ones, and close connections cleanly. A fixed sleep does not replace graceful shutdown logic.

When a Pod terminates:

1. The Pod is marked terminating.
2. Kubelet starts the `preStop` hook if configured; concurrently, the control plane updates EndpointSlices with appropriate terminating and ready flags.
3. The dataplane/gateway picks up endpoint updates and stops sending new connections; propagation delay varies by implementation.
4. Once `preStop` finishes, the container receives the termination signal and enters graceful shutdown.
5. When the termination grace period expires, remaining processes may be killed.

Propagation to load balancers/gateways is not always instantaneous. With WebSockets, gRPC streams, long-lived TCP connections, or sticky sessions, traffic may keep flowing to old backends. Implement connection draining and maintain backward compatibility across both versions during overlap.

## 10. Ensuring Data Compatibility During Transition

Traffic shifting is safe only when both versions can coexist during the overlap period.

### Database Schemas: Expand and Contract

A standard strategy:

1. **Expand:** add new columns/tables/indexes without breaking the old version.
2. **Deploy compatibility:** the new version can read/write the compatible schema while the old version still works.
3. **Backfill:** migrate legacy data into the new structure in controlled batches.
4. **Switch usage:** progressively shift reads/writes to the new structure and verify.
5. **Contract:** drop old columns or structures only after every old version has stopped and data has been verified.

Never drop or rename columns right before a canary while the old version is still serving. Rolling back binaries will not rescue the application if the schema was altered incompatibly.

### Dual-Writes and Event Schemas

Dual-writes can maintain two representations during migration, but risk partial failure where one write succeeds and the other fails. If used, include idempotency, retries, reconciliation, and divergence metrics.

For queues/events, a new producer may emit messages an old consumer cannot parse. Use schema versioning, backward/forward compatibility, and ordered producer/consumer rollouts. During a canary, avoid letting both versions consume the same messages unless distribution or idempotency is properly handled.

### Sessions and Caching

- Sessions in old Pod memory do not appear automatically in new Pods.
- Sticky sessions can pin certain users to legacy backends.
- Cache keys and serialization formats must remain compatible across versions.
- New token/cookie formats may be unreadable to the old version after rollback.

Prefer shared session stores or version-compatible session formats. Where impossible, document user impact and session handling during traffic shifts.

## 11. Shadow Traffic and Its Limitations

Shadow traffic sends copies of requests to the new version to test behavior without returning its responses to clients. This can surface parsing errors, latency spikes, or response discrepancies before a canary handles live traffic.

Before enabling mirroring:

- Block or stub side effects such as payments, emails, order creation, and database writes.
- Use test datasets or isolated tenants where possible.
- Redact personal data and credentials in mirrored requests if needed.
- Bound request volume and mirroring duration.
- Confirm the new version does not double load on shared dependencies.

Shadow traffic does not prove full production behavior. It may miss session interactions, transaction ordering, race conditions, or client behavior driven by response payloads.

## 12. Decisions to Advance, Hold, Stop, or Roll Back

Every stage decision should map to one of four states:

| Decision | Condition | Action |
|---|---|---|
| Advance | Sufficient samples, all gates pass, zero hard/soft stops | Increase weight per plan |
| Hold | Insufficient samples, missing telemetry, or inconclusive results | Keep weight, gather more data, and investigate |
| Stop | Regressions breach thresholds or safety conditions fail | Halt traffic increases and notify owners |
| Roll back | Hard stop triggered or confirmed regression | Route weight back to stable version and recover dependencies if needed |

Before release, assign who holds authority to Advance/Hold/Stop/Roll back. For automated pipelines, policies must spell out metrics, windows, sample sizes, timeouts, and actions. Automated rollback should not rely on a single noisy metric without evaluating false-positive/false-negative rates.

### Example Decisions

- 5% canary has 0 errors after only 20 requests: Hold due to insufficient sample size.
- 10% canary shows slight p95 uptick in one window with steady error rates: Hold and inspect load/route mix.
- Canary shows a sharp rise in payment failures compared to control: Stop or Roll back immediately per business hard stop.
- Canary hits repeated OOMKilled and unready replicas: Roll back traffic, then investigate resources/config.
- Telemetry backend stops ingesting: Hold; never treat absent metrics as success.

## 13. Procedure for Rolling Back to the Stable Version

Traffic rollback changes routing to direct new requests back to the stable backend. It is distinct from rolling back a Deployment revision.

Steps:

1. Freeze all traffic increases and notify incident/release owners.
2. Update route weights so the stable version receives 100% of new traffic.
3. Verify the Gateway/Ingress/service mesh applied the change and the old backend is healthy.
4. Monitor error rate, latency, request success, and business metrics post-switch.
5. Keep the new version running at zero traffic if needed for investigation, or scale down once confirmed safe.
6. Inspect queues, transactions, sessions, caches, and any data written by the new version.
7. If needed, roll back the Deployment or GitOps commit separately once routing stabilizes.
8. Record release ID, digest, timestamps, root cause, and recovery outcome.

### Example Route Rollback

Send all traffic back to `v1`:

~~~yaml
backendRefs:
  - name: catalog-v1
    port: 8080
    weight: 100
  - name: catalog-v2
    port: 8080
    weight: 0
~~~

Some controllers require removing zero-weight backends or handle `weight: 0` with specific semantics. Check HTTPRoute/Gateway status and controller behavior after applying. If manifests are managed by GitOps, revert the route commit or push a new change commit; avoid manually patching objects only for the controller to overwrite them.

Once traffic returns to `v1`, do not immediately delete `v2` if you need logs, traces, or diagnostic data. Nor should you automatically roll back schemas/databases before assessing data already written by the new version.

### Traffic Rollback and Workload Rollback Are Separate Actions

| Action | Effect | When to Perform |
|---|---|---|
| Route weight to `v1` | Diverts new requests away from `v2` | First step when canary misbehaves |
| Keep Deployment `v2` at 0 traffic | Preserves evidence for diagnostics | When logs/traces or inspection are needed |
| Roll back Deployment `v2` | Reverts Pod template to prior revision | When the workload itself needs recovery |
| Roll back GitOps commit | Restores desired state in repository | When release manifest/config was flawed |
| Database recovery/migration | Restores or repairs data/schema | Per dedicated data recovery plan |

Never assume shifting 100% of route weight back to the old version automatically undoes side effects, emitted messages, or data written by the new version.

## 14. Using Kubernetes to Observe and Control Rollouts

Commands to inspect workloads:

~~~bash
# View both Deployments and Pods by version
kubectl get deployments,pods -n commerce -L version -o wide

# View Services and selectors
kubectl get services -n commerce
kubectl describe service catalog-v1 -n commerce
kubectl describe service catalog-v2 -n commerce

# View EndpointSlices for each backend
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=catalog-v1
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=catalog-v2

# View Gateway API routes and status
kubectl get gateway,httproute -A
kubectl describe httproute catalog-api -n commerce

# Watch readiness and rollout status
kubectl rollout status deployment/catalog-v1 -n commerce
kubectl rollout status deployment/catalog-v2 -n commerce

# View latest events
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
~~~

If using Argo Rollouts or another progressive delivery controller, use that controller's CRDs and CLI to inspect analysis, pause, promote, or abort states. Exact commands and semantics depend on the controller version.

### Checking Actual Traffic

Do not rely solely on configured weights. Check per-version request counts at the gateway and in application telemetry. With HTTP keep-alive, HTTP/2, gRPC, or WebSockets, connection ratios can diverge from request ratios. Sticky sessions can also keep subsets of users pinned to a single backend.

Test with representative clients covering both fresh requests and long-lived connections. Check route status, backend health, endpoint counts, and version response headers if the application safely exposes release info.

## 15. Observing During and After Each Stage

A canary dashboard should cover at least four areas:

**Traffic**

- Request counts and traffic share by version.
- Route, region, and status class.
- Active connections, in-flight requests, and retries.

**Service health**

- Error rate, timeouts, p95/p99 latency.
- Business success/failure.
- Dependency latency and errors.

**Workload/platform**

- Pod Ready/NotReady counts, restarts, OOMKilled.
- CPU, memory, throttling, network, and connection pools.
- Gateway/Ingress route status and backend health.

**Data integrity**

- Duplicate, missing, or rejected records.
- Queue lag, retries/dead-letters.
- Reconciliation counts and transaction consistency.

Tag dashboards and alerts by release ID so traffic shifts can be audited later. When a stage finishes, capture a snapshot or link to the dashboard alongside timestamp and decision.

## 16. Common Pitfalls in Traffic Shifting

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating RollingUpdate as canary weights | Cannot control exact per-release traffic ratios | Use Gateway/Ingress/service mesh with weighted routing |
| Service selector accidentally matches both versions | Traffic ignores intended backend split | Isolate version labels and inspect EndpointSlices |
| Advancing weights strictly on a timer regardless of metrics | Regressions spread before detection | Enforce gates, sample sizes, and bake times |
| Watching only service-wide aggregate metrics | Canary errors are diluted by stable control metrics | Attach version/release labels |
| Non-representative canary traffic | False positives or false negatives | Compare routes, regions, tenants, and request mix |
| Ignoring long-lived connections | Legacy traffic keeps hitting backends after weight shifts | Drain connections and track connection lifetimes |
| Rolling back image after breaking schema compatibility | Old version fails against database | Use expand/contract and backward compatibility |
| Shadow requests triggering side effects | Duplicate transactions or messages created | Disable writes or use isolated test data |
| Rolling back routes and immediately deleting new Pods | Diagnostic evidence and in-flight requests are lost | Keep backend to drain and inspect cleanly |
| GitOps overwriting manual emergency patches | Routes revert or cause confusing drift | Execute rollbacks through the source of truth |
| Promoting despite missing metrics | Decisions made blind on incomplete data | Hold whenever telemetry is untrustworthy |

## 17. Progressive Traffic Shifting Runbook

**Before starting**

1. Confirm release ID, image digest, and owners.
2. Confirm `v1`/`v2` are healthy, Ready, and have capacity.
3. Confirm database/message/session compatibility.
4. Check Gateway/routes, EndpointSlices, and telemetry.
5. Record baseline, stop criteria, sample sizes, bake times, and decision makers.
6. Verify rollback manifests/commits are ready.

**During each stage**

1. Update weights to the approved stage.
2. Confirm the controller applied the configuration.
3. Verify actual per-version request shares.
4. Wait out the observation window and minimum sample size.
5. Check hard stops, soft stops, business metrics, and data correctness.
6. Decide Advance, Hold, Stop, or Roll back and document the rationale.

**After reaching 100%**

1. Retain the old version through the rollback window.
2. Monitor SLIs/SLOs and business errors over the designated period.
3. Confirm no significant traffic still reaches the legacy backend.
4. Complete cleanup per plan without deleting shared volumes or data.
5. Update release records, dashboards, and operational lessons learned.

~~~mermaid
flowchart TD
    P[Preflight: health, baseline, rollback ready] --> S[Set next traffic stage]
    S --> O[Observe metrics, traces, logs and data]
    O --> Q{Enough samples and time?}
    Q -->|No| H[Hold current weight]
    H --> O
    Q -->|Yes| C{Any stop criterion?}
    C -->|No| A{Already at 100%?}
    A -->|No| S
    A -->|Yes| D[Complete release and monitor]
    C -->|Soft stop| X[Pause and investigate]
    X --> O
    C -->|Hard stop| R[Route 100% to stable backend]
    R --> V[Verify recovery and data integrity]
    V --> I[Record incident and release outcome]
~~~

## 18. Self-Check Questions

1. Does RollingUpdate guarantee 5% of traffic goes to the new version? **No. It controls Pod replacement; weighted routing requires a Gateway, Ingress controller, service mesh, or load balancer.**
2. Why separate metrics by version? **So canary errors are not masked by aggregate metrics from the stable version.**
3. When should you Hold instead of Advance? **When sample size is insufficient, telemetry is missing, or results remain inconclusive.**
4. Does a 95:5 weight guarantee an exact 95/5 split on every batch of requests? **No. It is a relative target ratio; connection reuse, sessions, and implementation cause actual splits to vary.**
5. Why must database schemas stay compatible between two versions? **Because both can run simultaneously and read/write data during canary or rollback.**
6. Is shadow traffic safe for all write requests? **No. Side effects must be blocked or isolated in test environments to prevent duplicate writes.**
7. Does a route rollback undo messages and data already written? **No. Separate data recovery plans and schema compatibility are required.**
8. Why shouldn't you delete the new backend immediately after a traffic rollback? **To drain connections, preserve diagnostic evidence, and verify data state.**
9. What should happen when telemetry drops out? **Hold promotion until reliable evaluation is possible.**

Progressive traffic shifting is a controlled workflow spanning routing, workloads, data, and observability. Establish baselines and stop criteria upfront; increase shares only when sample sizes are met and technical and business metrics pass. On regression, divert traffic back to the stable backend first, then address workload or data rollback at the proper layer. Retaining old artifacts, compatible schemas, and audit trails keeps releases verifiable and recoverable within defined risk bounds.
