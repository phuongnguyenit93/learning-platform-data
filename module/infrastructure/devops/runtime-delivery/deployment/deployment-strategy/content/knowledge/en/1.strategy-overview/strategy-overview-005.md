# Identifying Blast Radius When Multiple Versions Coexist

## 1. Why Look Beyond the Pod Count of Each Version?

During an application deployment, the **old version (v1)** and **new version (v2)** can exist simultaneously for a window of time. This is normal for Rolling Update, Blue-Green, and Canary. However, “coexisting” does not merely mean two sets of Pods are running: users may retain old login sessions, un-updated mobile apps still call APIs, background jobs keep processing events emitted by another version, and both versions may read and write to a shared database.

Within the scope of **DevOps/runtime delivery deployment strategy** (`DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`), the operator's job is to determine the **blast radius** before shifting traffic, monitor it during the release, and preserve a safe rollback path. Downtime, extra resource requirements, operational complexity, and risk when versions interact must all be weighed together.

After this lesson, you should be able to:

- Draw the boundary between traffic shifted to v2 and resources, data, or jobs that remain shared.
- Point out which v1/v2 interactions can be incompatible even when health checks report green.
- Explain why “5% Canary” does not automatically mean only 5% of the system is affected.
- Choose appropriate observability, halt, and rollback practices for Recreate, Rolling Update, Blue-Green, and Canary on Kubernetes or cloud platforms.

## 2. Three Types of Coexistence to Distinguish

**Runtime coexistence.** For a period, requests can land on either v1 or v2. Version selection depends on a Service, Ingress, API gateway, service mesh, load balancer, or cloud router. Two consecutive requests from the same user may hit different versions without session affinity.

**Data and state coexistence.** Both versions may share database tables, queues, caches, object storage, auth tokens, and session data. A write performed by v2 can break v1 **even when no requests from the test cohort are routed directly to v1**.

**Temporal coexistence.** Stopping v1 Pods does not mean all traces of v1 vanish. Old clients, queued events, long-running jobs, previously written records, and open connections still persist. Thus, finishing a Rolling Update is not necessarily the moment to delete old data fields or protocols.

For example, an ordering system deploys v2 changing a status value from `PENDING` to `AWAITING_PAYMENT`. If v2 writes the new value to the shared `orders` table while v1 only understands `PENDING`, order lookup screens on v1 can fail even though only a small share of requests reaches v2. This is **data-propagated impact**, not a direct reflection of the Canary traffic percentage.

## 3. Mapping Where Versions Intersect

The diagram below illustrates a system with frontends/clients, a router, web application, shared data stores, and asynchronous workers:

```mermaid
flowchart LR
    C[Web / mobile / legacy clients] --> R[Ingress / Gateway / LB]
    R --> V1[App v1]
    R --> V2[App v2]
    V1 --> D[(Shared DB)]
    V2 --> D
    V1 --> K[(Shared cache)]
    V2 --> K
    V1 --> Q[(Queue / Event stream)]
    V2 --> Q
    Q --> W1[Worker v1]
    Q --> W2[Worker v2]
```

This diagram is a **logical model**; it does not imply a Kubernetes Service natively supports percentage-based traffic splitting. With *competing consumers* queues, each message is typically handled by one consumer; with pub/sub, multiple subscribers may receive copies. Always verify actual messaging semantics before estimating spread.

| Intersection Point | Sign of Version Coexistence | Typical Failure | How to Isolate and Verify |
| --- | --- | --- | --- |
| HTTP/API | Requests split across v1/v2 Pods; old clients call new API | Changed required fields, error codes, enums, or response semantics | Contract tests for old and new clients; metrics by `version`, `route`, `client_version` |
| Database | Both versions read/write same tables or shared schema | v2 writes values v1 rejects; premature column rename/drop | Read/write operation matrix; test v1 on expanded schema; watch query errors |
| Cache/session | Shared keys, serialized values, or tokens | v2 changes value format causing v1 deserialization errors; lost login sessions | Versioned keys/serialization; test session handoff across versions; watch cache misses |
| Queue/event | Different producer/consumer versions; backlog holds old payloads | Consumer fails to parse new event; duplicate processing on retries | Schema compatibility, dead-letter queues, queue lag, idempotency keys |
| Background jobs | Old CronJobs/workers still run as new API launches | Unsafe concurrent job runs; repeated state updates | Inventory active jobs, leader/lock rules, safe re-entrancy |
| External systems | Webhooks, partners, mobile apps with independent lifecycles | One-way contract change breaks downstream receivers | API versioning and integration tests across supported client versions |
| Observability/ops | Logs and metrics from both versions mixed together | Overall success rate masks v2-specific errors | Tag logs, traces, and dashboards with version/release; compare v1/v2 baselines |

Do not only ask “how many v2 Pods are Ready?”. Also ask: **Who reads data written by v2? Which version consumes events emitted by v2? What keeps running after all HTTP traffic has shifted?**

## 4. Comparing Overlap Scope Across the Four Deployment Strategies

| Strategy | Do Two Versions Serve Traffic Simultaneously? | Downtime and Resources | Notable Blast Radius | Rollback Feasibility |
| --- | --- | --- | --- | --- |
| **Recreate** | Typically no: stop old Pods before starting new Pods | Risk of interruption; minimal parallel resource need | All traffic affected during transition; legacy clients, data, and jobs may persist | Redeploy v1; must ensure schema/data remain compatible |
| **Rolling Update** | Yes, during batched Pod replacement | Can maintain service with sufficient capacity, readiness/draining; temporary resources per `maxSurge` | Requests split across v1/v2; shared DB/cache/queues; errors can propagate via data | `rollout undo` restores previous Pod template, does not undo data |
| **Blue-Green** | Two environments may run concurrently, while primary traffic shifts from Blue to Green | Nearly double application-tier resources if keeping two full fleets; cutover can be low/zero disruption if well controlled | Traffic separates fairly cleanly; shared DB, sessions, and open connections cross the boundary | Switch routing back to Blue quickly if Blue stays healthy and data-compatible |
| **Canary** | Yes, v2 takes a slice of requests or a user cohort | Not inherently disruptive; needs two versions, routing, and granular observability | Can bound request-processing faults; **does not automatically bound** shared-resource faults | Set v2 weight to 0, continue checking data, events, and in-flight work |

These statements reflect common behavior, not absolute guarantees. For example, `maxUnavailable: 0` helps Rolling Update preserve ready Pod count, yet cannot overcome insufficient node resources, flawed readiness probes, or dropped long-lived connections. In Blue-Green, switching a Service selector or load balancer does not automatically resolve in-flight transactions or breaking schema changes.

**Note on Canary in Kubernetes:** a default `Service` distributes traffic to eligible endpoints via network rules; it provides no generic `weight: 5%` setting to guarantee 5% of requests hit v2. Percentage splitting or header/cookie/user routing requires appropriate Ingress controller, Gateway API, service mesh, or cloud load balancer capabilities. Specify the controller in use and verify actual routing policy behavior.

## 5. Measuring Blast Radius by Path, Not Only Traffic Percentage

The Canary percentage describes the **shifted entry gate**, while actual blast radius depends on the downstream path of data and jobs. “5% of requests” does not equal “5% of users”: one user can issue many requests, session affinity may stick users, or a payment endpoint carries far higher risk than a read-only list endpoint.

To analyze blast radius, break impact into four dimensions:

1. **Exposed subjects:** user groups, tenants, regions, clients, or requests able to reach v2.
2. **Shared systems:** databases, caches, queues, auth services, payment gateways, and cluster resources impacted across versions.
3. **Severity:** whether failure only adds latency to one API, breaks functionality for a cohort, or corrupts shared data.
4. **Propagation and detection time:** synchronous failures appear immediately; worker bugs, batch records, cache TTLs, or webhooks can surface minutes to hours later.

Example analysis of a 5% v2 Canary:

| v2 Change | Directly Affected | Can It Spread to v1? | Conclusion |
| --- | --- | --- | --- |
| Wrong label rendered in v2-only response | Requests hitting v2 | Usually no, if output is not persisted/shared | Traffic routing mostly contains scope |
| Writes new enum into shared orders table | Records touched by v2; any v1 reading them | Yes | Impact can exceed 5% of requests |
| Changes event payload structure on shared queue | Workers receiving new events, including v1 | Yes | Must verify producer/consumer contracts before ramping |
| Runs migration locking a large table | Every version accessing that table | Yes, even when v2 gets 0% traffic | Canary routing does not isolate migration impact |
| Changes cache format in same namespace | Any version reading altered keys | Yes | Version cache keys or use compatible reader |

Do not treat “traffic percentage × error severity” as an exact risk number. Request percentage is only one input; shared-resource changes can cross traffic boundaries immediately.

## 6. Verifying Bidirectional Compatibility Before Ramping Traffic

When v1 and v2 coexist, **backward compatibility** (v2 handling old data/inputs) is often not enough. You must also verify **forward tolerance—v1 continuing to handle data and side effects produced by v2** during overlap or rollback.

Minimum compatibility matrix for an ordering flow:

| Scenario | What to Confirm | On Failure |
| --- | --- | --- |
| Old client → API v2 | API v2 accepts legacy requests and honors committed contract | Block rollout, add compatibility or API versioning |
| New client → API v1 | New feature falls back cleanly or routes properly | Do not enable feature for new clients until backend is ready |
| v1 reads record written by v2 | v1 understands fields, enums, null/default values, and invariants | Redesign writes, guard with feature flag, or use transitional schema |
| v2 reads record written by v1 | v2 handles un-backfilled legacy rows | Add fallback logic, test historical data |
| Worker v1 consumes event from v2 | Event uses compatible schema without surprising semantic shifts | Use schema versioning/new consumers, support parallel versions |
| Rollback v2 → v1 | v1 runs on migrated DB; processes remaining queued events | Disallow image-only cutover/rollback; prepare controlled recovery |

A standard safe schema evolution flow is **Expand → Migrate → Contract**:

1. **Expand:** add new columns/tables/fields so v1 continues running; preserve old fields and avoid changing meanings of existing values. Apply migration and verify v1 before opening v2 traffic.
2. **Migrate:** deploy v2 reading both old and new forms; if needed, write compatibly or use monitored dual-writes. Backfill historical records in small, re-runnable batches and track errors.
3. **Contract:** remove support for old fields only once no runtime, client, job, or rollback dependency relies on them. This step typically belongs in a subsequent release.

For example, when replacing `customer_name` with `buyer_name`, do not drop `customer_name` when v2 deploys. Add `buyer_name`, let v2 read with fallback from `customer_name`, sync data under clear rules, and verify v1 still reads cleanly; drop the old field only after rollback needs expire. Dual-writes must define an authoritative source of truth and handle partial write failures.

Apply similar safeguards to **caches** (versioned keys or compatible serializers), **events** (optional additive fields, schema versions, multi-version consumers), **sessions/tokens** (shared formats or translation logic), and **jobs** (idempotency, locking, retries, concurrency limits). Long-lived connections like WebSockets or streams require a *draining* plan; updating routing does not safely close existing connections on its own.

## 7. Practicing Blast Radius Identification on Kubernetes

Assume namespace `demo` has a 4-replica `checkout` Deployment and a matching Service routing to Pods labeled `app=checkout`. Before rollout, tabulate all shared dependencies (DB, queue, cache, workers) and mark which components still run v1. The snippet below illustrates **Rolling Update**, not weighted Canary:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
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
      containers:
        - name: app
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

With `maxSurge: 1`, Kubernetes may normally create up to one Pod above the 4 desired replicas during update. `maxUnavailable: 0` targets maintaining available replicas while swapping versions. The readiness probe must reflect whether the app **can serve requests** and be tested against real failures; `/ready` is only an example and must be implemented by the app. Sufficient capacity for the surge Pod and a drain plan for in-flight connections are also required.

Illustrative observation commands (run in a test environment with the appropriate context):

```bash
# Check strategy and desired/available replicas.
kubectl -n demo describe deployment checkout

# Watch v1/v2 Pods during overlap (if version labels are present).
kubectl -n demo get pods -l app=checkout -L version -w

# Inspect endpoints eligible to receive Service traffic.
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# Track rollout progress; this does not measure business error rates.
kubectl -n demo rollout status deployment/checkout --timeout=180s
```

In a Rolling Update lab, after saving the manifest with an initial v1 image, update to v2 using the lab's permitted deploy method; watch v1/v2 Pods and EndpointSlices over time. Record **when both versions are active**, **when only v2 remains**, and **which dependencies may still hold v1 data**. If Pods lack a version label, compare `image`/`imageID` and ReplicaSets rather than guessing from Pod names.

For Blue-Green/Canary labs, stand up two independent workload sets and explicit routing rules. For Blue-Green, verify the Service/load balancer points only to the intended group and monitor connection draining. For Canary, use a gateway/Ingress/service mesh/cloud load balancer that **actually supports** weights or cohort splits; record config and observed per-version request ratios. Never infer Canary split percentages solely from replica counts across two Deployments.

## 8. Version-Level Observability and Stop Conditions

Kubernetes reporting Pods Ready and rollout complete is an **infrastructure signal**, insufficient to declare a release safe. Observe by `release/version`, route, cohort, and shared resources:

| Signal Group | What to Measure | Why Isolate v1/v2 or Watch Shared State? |
| --- | --- | --- |
| HTTP | Abnormal 5xx/4xx rates, p95/p99 latency, timeouts, throughput | Overall averages hide errors occurring only in Canary or one endpoint |
| Business | Payment success rate, order creation, refunds, corrupted records | 2xx responses do not guarantee business correctness |
| Pod/cluster | Ready replicas, restarts, CPU/memory, OOMs, endpoint count | Insufficient capacity and probe failures cause rollout downtime |
| DB/cache | Query errors, lock waits, pool saturation, cache hit/miss, deserialization errors | Shared resources can trigger failures across both v1 and v2 |
| Asynchronous | Queue lag, retries, dead-letter queue, oldest event age, duplicate processing | Failures can appear after HTTP traffic looks stable |
| Cohort | User/tenant/region, client version, feature flag, request ratio per release | Measures the exact audience exposed to the change |

Define **stop thresholds before releasing**, grounded in actual baselines and SLOs. For example in a lab, pause Canary ramp if v2 5xx rate significantly exceeds baseline, p95 spikes sharply, or queue lag rises steadily; do not treat lab thresholds as universal constants. Ensure adequate request volume and observation time to avoid small-sample noise, leaving time for slow paths and background jobs.

When anomalies appear, classify whether the fault belongs to **v2 traffic**, **shared resources**, or **data/events already created by v2**. These three require different actions: halting traffic expansion resolves the first, not the latter two.

## 9. Rollback When v1 and v2 Have Interacted

A rollback plan has at least two sides:

**Restoring request flow.** Rolling Update can revert a Deployment to the previous Pod template with `kubectl rollout undo deployment/checkout` if rollout history remains. Blue-Green switches routing back to Blue; Canary stops ramping and drops v2 traffic to 0. Recreate must redeploy/restart v1, factoring in startup time and interruption risk.

**Handling side effects already incurred.** Inspect data written by v2, applied migrations, pending events, async jobs, caches, and sessions. Do not assume `rollout undo` reverts the DB. Destructive schema rollbacks can be riskier than keeping the expanded schema and running a compatible v1. If external side effects occurred (payments, emails, webhooks), use reconciliation or compensating actions rather than blindly replaying requests.

Practical incident response sequence:

1. **Stop expanding exposure:** turn off feature flags or drop v2 routing to 0 if viable; pause ongoing rollouts.
2. **Preserve evidence:** capture release ID, timestamps, sample requests/traces, migration version, and queued event counts; handle sensitive data per policy.
3. **Check v1 viability:** confirm v1 understands the current schema and data; if not, invoke the pre-planned data/app recovery path.
4. **Restore and observe:** return workloads/routing to the stable version, monitoring both app metrics and DB/cache/queues plus delayed async events.
5. **Close the incident only once overall state stabilizes:** confirm no error backlogs, unreconciled transactions, or broken clients remain.

A rollback is *tested* only when both workload reversion and data/event verification have been practiced—not merely seeing v1 Pods Ready.

## 10. Scenario Exercise: Choosing a Sensible Release Boundary

Your team operates a multi-tenant `checkout` system. Version v2 adds a `payment_method` field to responses, changes cart cache serialization, and emits a new `PaymentAuthorized` event type. The goal is minimizing downtime while catching defects on a small audience before broad rollout.

Build a table with columns **change**, **exposed audience**, **shared dependencies**, **can v1 handle it**, **signals to watch**, **rollback**. Reference analysis:

| Change | Initial Scope | Risk Escaping Canary | Prerequisite Before Ramping |
| --- | --- | --- | --- |
| Add optional `payment_method` field to response | Clients receiving v2 responses | Old client parsers may reject unknown fields or new semantics | Contract-test against actual supported clients |
| Change cart cache serialization | v2 requests reading/writing cache | v1 reading keys written by v2 hits deserialization errors | Version cache keys or keep compatible format; check cache TTL |
| Emit `PaymentAuthorized` event | Consumers on the same event stream | v1 workers may drop or reject events, causing backlog | Deploy compatible consumers first; verify retry/DLQ |
| Trial 5% of users by tenant | Selected tenants, if routing is deterministic | All tenants may share DB, queues, and compute resources | Pin trial cohort, tag tenant/version telemetry, check shared data |

A suitable strategy may be **tenant-scoped Canary** if routing and metrics support it, after securing cache, event, and schema compatibility. Blue-Green works well if you want a full new environment validated prior to fast cutover, though keeping two colors alone does not eliminate shared DB/queue risks. Rolling Update is simpler operationally yet struggles to precisely constrain which users hit v2. Recreate generally fails the low-downtime objective here.

**Lab completion criteria:** clearly mark v1/v2 intersections on an architecture diagram; prove read/write and event compatibility; provide release/cohort-scoped metrics; explain how to stop expansion and roll back including data, queue, and session consequences.

## 11. Checklist Before Confirming a Safe Release

- **Pre-deploy:** inventory all clients, APIs, Pods, jobs, DBs, caches, queues, partners, and long-lived connections; build a v1/v2 compatibility matrix; verify probes, capacity, routing, stop thresholds, observation windows, and rollback path.
- **While both versions coexist:** monitor actual traffic ratios, errors/latency per version and cohort; watch shared resources; inspect delayed async jobs; halt traffic expansion on any divergence.
- **After shifting 100% traffic:** confirm no remaining Pods/jobs/clients depend on v1 compatibility; inspect backlogs, sessions, data, events, and stale connections before removing schemas or compatibility shims.

Key takeaway: **deployment strategy governs how new code receives traffic; actual blast radius also depends on every state and job shared across versions.** Compatibility design and observability must cover both sides of that boundary.
