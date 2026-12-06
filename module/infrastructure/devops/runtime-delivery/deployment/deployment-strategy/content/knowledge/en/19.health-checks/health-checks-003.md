# Avoiding Overly Deep Dependency Checks That Simultaneously Take Many Instances Unready

Health checks tell the platform whether an instance has started, can accept traffic, or needs to be restarted. However, if readiness probes deeply check every dependency—such as databases, caches, queues, identity providers, and external APIs—an outage in a shared dependency can cause every instance to report NotReady at once. Load balancers then remove all instances from endpoints, even when some requests could still be served, caches remain readable, or the application could safely return degraded responses. If liveness also depends on external services, kubelet may restart containers en masse while the dependency is recovering, adding extra load and prolonging the outage.

During Recreate, Rolling Update, Blue-Green, or Canary deployments, health checks directly govern Pod retention, Service endpoint membership, and rollout progress. Therefore, you must distinguish **process alive**, **instance finished initializing**, **instance able to accept traffic**, and **dependency healthy**. Each signal has a distinct purpose; they should not all be collapsed into one probe endpoint.

## Learning Objectives

After this lesson, learners can:

1. Distinguish startup, liveness, and readiness probes in Kubernetes.
2. Explain why overly deep dependency checks can trigger simultaneous NotReady cascades or mass restarts.
3. Design lightweight, fast health endpoints with timeouts that accurately reflect an instance's serving capability.
4. Separate process health, local readiness, and dependency status into distinct signals.
5. Use cached state, timeouts, circuit breakers, hysteresis, and failure thresholds to prevent flapping.
6. Combine probes with Deployment rollouts, `maxUnavailable`, `maxSurge`, `minReadySeconds`, and properly scoped PodDisruptionBudgets.
7. Test behavior when databases/caches/queues or external services fail without losing all capacity.

## 1. What Question Does Each Health Check Answer?

### 1.1. Three Different States

| Signal | Question | What Does Kubernetes Do on Failure? | Examples |
| --- | --- | --- | --- |
| **Startup probe** | Has the application finished initializing? | Restarts container if not passed within threshold; while startup probe hasn't succeeded, liveness/readiness do not run | Waiting to load models, warm local cache, read config, and open listener |
| **Liveness probe** | Is the process still working and able to continue running? | Once `failureThreshold` is exceeded, kubelet restarts the container | Deadlocked event loop, process unresponsive on health endpoint |
| **Readiness probe** | Can the instance accept new traffic right now? | Pod is marked unready and not chosen as a normal Service endpoint | Instance draining, mandatory config not loaded yet, or listener not open |

Readiness failure does not automatically restart a container. Liveness failure can restart a container. Startup probes shield slow-starting applications from being checked too early by liveness. Picking the wrong probe type can turn a temporary dependency error into a restart loop or wipe out all endpoints.

### 1.2. Process Alive Does Not Mean Every Feature Works

A process can still be alive while the database is failing. The application may still:

- Return health/status and metadata from local memory.
- Serve endpoints that do not require the database.
- Serve existing cached data under a stale-while-revalidate policy.
- Accept requests and fail-fast cleanly for operations needing the database.
- Keep serving other routes while an individual dependency is degraded.

Conversely, if the process is running yet the event loop is stuck, the listener stops accepting connections, or the thread pool is exhausted, the instance may no longer be able to serve. Thus, liveness should focus on the process's ability to continue operating; readiness should reflect the ability to accept traffic per the service contract.

### 1.3. Health Checks Are Not End-to-End System Tests

A `/health` endpoint that simultaneously queries the database, cache, queue, DNS, identity provider, and all external APIs measures the entire dependency graph. It may be useful for a diagnostic page or synthetic monitoring, but it is rarely the right signal to decide whether a Pod is evicted from a Service or restarted.

Probes are called frequently by kubelet on every Pod. If each probe triggers multiple downstream requests, health checks themselves can overload a struggling dependency. Health endpoints must be low-cost, have short timeouts, and produce no side effects.

## 2. Why Overly Deep Dependency Checks Cause Simultaneous Unavailability

### 2.1. The Domino Effect

Suppose a service has 20 Pods. Each Pod's readiness endpoint executes `SELECT 1` against the same database and requires the query to finish within 500 ms. The database begins overloading, and response time rises to 2 seconds. All 20 Pods fail readiness within a few cycles. The Service loses all ready endpoints, causing requests to fail or spill onto another cluster. Meanwhile, the database could still handle partial queries, caches remain operational, and the app could still serve some routes.

If liveness also calls the database, kubelet may restart many Pods. Pods start up simultaneously, open fresh connection pools, and warm caches, putting even more load on the database. Once the database recovers, Pods may flip Ready all at once, unleashing a wave of traffic that overloads it again.

```mermaid
flowchart TD
    A[Shared database slows down] --> B[Readiness probes query DB on all Pods]
    B --> C[20 Pods time out together]
    C --> D[All Pods become NotReady]
    D --> E[Service loses endpoints]
    A --> F[If liveness also queries DB]
    F --> G[Mass container restarts]
    G --> H[Connection storm and cache warm-up]
    H --> A
```

### 2.2. Dependency Incidents Amplify into Application Outages

A dependency may only be partially degraded, yet deep probes apply the exact same pass/fail criteria to every instance. When all Pods depend on the same database or identity provider, probe outcomes become highly correlated: they fail nearly simultaneously. Pulling every Pod from the Service does not make the dependency healthier; it just removes instances that could still handle a subset of traffic.

### 2.3. Health Checks Add Load When the System Is Weakest

If each Pod has 4 dependencies and probes run every 5 seconds, 100 Pods generate dozens of downstream health requests per second. When a dependency is overloaded, probes keep issuing requests, retries, or new connections. If each probe runs heavy queries or checks the whole cluster, the extra load grows further.

Health checks should not:

- Run table scans or heavy business queries.
- Sequentially call multiple external APIs with long timeouts.
- Perform multiple retries inside a single probe.
- Create records, publish messages, or send emails to "test" a dependency.
- Open unbounded new connections on every invocation.
- Return NotReady solely because an optional dependency is unresponsive.

## 3. Designing Each Probe Type

### 3.1. Startup Probe: Protecting the Initialization Phase

Startup probes fit applications needing long or data/model-size-dependent initialization times. While the startup probe has not succeeded, Kubernetes does not run liveness or readiness probes for that container. This prevents liveness from restarting a container simply because it has not finished startup.

Startup checks should verify the local steps needed for the process to truly begin serving, such as:

- Mandatory config parsed and validated.
- Listener bound successfully.
- Mandatory modules initialized.
- Required local state/models loaded.
- Workers connected to the broker if consuming is the primary purpose and policy requires connection before taking tasks.

You do not always need to wait for every external service to be healthy before marking startup successful. If an external API temporarily fails yet the app starts up and can fail-fast/degrade for requests using that API, startup should not hang indefinitely.

### 3.2. Liveness: Checking That the Process Can Keep Running

Liveness should focus on internal process health:

- Event loop or main loop is still making progress.
- Health handler responds quickly.
- Process is not deadlocked or in a fatal internal failure state.
- Essential internal components are not irreparably corrupted.

Avoid checking databases, Redis, queues, DNS, or external APIs in liveness. If the database disconnects, restarting every Pod usually cannot fix the database; it only adds connection and startup load. If the process is alive while a dependency fails, handle it with timeouts, circuit breakers, and request-path error handling.

The liveness endpoint should not rely on the business-request thread pool if that pool can fill up under load. Dedicate a lightweight execution path for the health handler so probes distinguish a stuck process from a busy one.

### 3.3. Readiness: Should the Instance Accept New Requests?

Readiness should reflect the instance's capacity to serve new traffic, not the perfection of the entire ecosystem. Appropriate local conditions typically include:

- Startup has completed.
- Listener and internal router are ready.
- Mandatory config is valid.
- Instance is not draining/terminating.
- Essential thread/connection pools are not closed or irreparably broken.
- Sufficient local state exists to fulfill requests the service commits to handle.

You may consider certain mandatory dependencies if without them the instance cannot safely handle any critical request. Still, before putting a dependency into readiness, answer:

1. Is this dependency truly required for most of the service's traffic?
2. Can partial requests or degraded mode be served when it fails?
3. Is dependency health measured separately and cached with a short timeout?
4. If every Pod goes NotReady together, is the impact worse than keeping endpoints and failing fast per request?
5. Is there a way to isolate a subset of instances or routes instead of removing the whole service?

If a dependency is a hard prerequisite and the service cannot safely serve when it is unavailable, readiness can reflect that. Even then, prevent probes from generating load or synchronized flapping; set clear thresholds, hysteresis, and fallback plans.

### 3.4. Dependency Health: A Separate Diagnostic Signal

Create dedicated endpoints or metrics to display dependency status, such as `/internal/health/dependencies` or dashboards:

| Dependency | Signals to Monitor | Put Directly in Liveness? | Readiness Considerations |
| --- | --- | --- | --- |
| Primary database | Connection pool, query latency, error rate, replication/write status | No | Only if the service cannot safely serve any critical flow when DB fails |
| Cache | Hit rate, timeout, eviction, cluster state | No | Usually no if DB fallback or stale cache exists; consider when cache is a mandatory data source |
| Queue/broker | Connectivity, publish/consume lag, auth | No | Producer APIs can keep taking requests with an outbox; consumer workers need a dedicated policy |
| Identity provider | Token validation dependency, JWKS freshness, auth latency | No | With cached keys/tokens and safe verification, not necessary to pull all Pods |
| External API | Timeout, rate limit, circuit state | No | Usually handled per route/request without removing the entire instance |
| Object storage | Read/write latency, permissions, quota | No | Affects only features needing object storage; can route/degrade per feature |

Dependency endpoints should restrict access internally and never expose hosts, credentials, connection strings, or sensitive details to external users. They can return high-level states and safe error codes.

## 4. Decoupling Probes from Deep Dependency Checks

### 4.1. Local Readiness and Cached Dependency State

Rather than querying every dependency each time kubelet calls readiness, the application can run a rate-limited background health observer. The observer uses short timeouts and updates a state snapshot, while the readiness handler reads only the snapshot plus internal state.

Example:

```text
background observer (every 10s, with jitter):
    check critical dependencies with short timeout
    update latest status + timestamp
    do not retry repeatedly within one cycle

readiness endpoint:
    if startup incomplete or draining: NOT_READY
    if essential local server/pool failed: NOT_READY
    if dependency snapshot too old: apply stale-state policy
    if dependency failed but degraded mode exists: READY_DEGRADED
    if dependency failed and cannot serve safely: NOT_READY per threshold
```

This is pseudocode, not a mandatory configuration. Snapshots must include timestamps and staleness states; never treat stale healthy results as valid forever if the observer died. Use jitter to prevent all Pods from querying dependencies simultaneously and cap total cluster probe volume.

### 4.2. Short Timeouts and Time Budgets

Health endpoints must respond faster than the probe's `timeoutSeconds`. If the probe times out after 1 second, the readiness handler must not wait 5 seconds on the database. Background dependency checks must have their own timeouts with bounded total duration.

Avoid nested retries. For example, a health handler calling an SDK configured with 3 retries at 2 seconds each can stall for many seconds and generate extra requests. Run a single short check, cache the outcome, and let circuit breakers manage request-path retries.

### 4.3. Hysteresis to Prevent Flapping

Hysteresis requires healthy or unhealthy states to persist across several observations before flipping state. For example:

- Transition to NotReady only if a mandatory dependency fails 3 consecutive checks or stays unhealthy longer than 15 seconds.
- Transition back to Ready only after 2 successful checks and stable local pools.
- Critical events like bad data validation or lost write permissions may transition immediately per policy.

Thresholds are examples. The goal is ignoring brief noise while reacting promptly to sustained incidents. Kubernetes `failureThreshold` and `successThreshold` provide partial hysteresis at the probe level; applications may still need extra logic for dependency states.

### 4.4. Stale State and Fail-Safe Behavior

If the health observer fails to update dependency state, define behavior explicitly:

- For optional dependencies, remain Ready while alerting and degrading related routes.
- For critical dependencies with a last-known-good still within TTL, optionally remain Ready briefly per policy.
- When snapshots expire or security conditions cannot be verified, fail closed for sensitive operations; that still does not necessarily require restarting the process.
- If no request can be served safely, readiness can flip NotReady after a defined threshold.

Never rely on "last known healthy" indefinitely. Also do not treat a single dependency check timeout as proof the dependency is dead; it may be network jitter or local overload.

## 5. Handling Dependency Degradation on the Request Path

### 5.1. Fail Fast Instead of Blocking Requests Indefinitely

When dependencies slow down, new requests need finite timeouts. Otherwise, threads, connections, and memory get tied up until exhausted. Use:

- Per-dependency timeouts and overall request deadlines.
- Bounded connection pools.
- Circuit breakers to stop calling failing dependencies.
- Bulkheads to isolate pools/threads per dependency group.
- Bounded retries with exponential backoff and jitter.
- Idempotency for operations with side effects.

Health probes should not implement an independent retry subsystem. Probes emit signals; the request path and resilience policies handle dependency failures.

### 5.2. Circuit Breaker Open Does Not Mean Pod NotReady

An open circuit breaker means requests to that dependency are temporarily blocked to avoid adding load. The instance can still serve routes that do not rely on that dependency. For instance, if the recommendation service fails, the product API can return a default list or omit recommendations while still returning product details.

For dependencies mandatory across all operations, the service can return controlled 503s for affected routes. Keeping Pods Ready or not depends on the service's traffic contract and ability to handle other requests; do not automatically turn every open circuit into NotReady.

### 5.3. Degraded Responses and Route-Specific Health

Kubernetes readiness is Pod-level, not per-route. If only one feature fails, keep the Pod Ready and let that route return an appropriate error or fallback. Dependency health dashboards and per-route SLOs indicate which capability is degraded.

If the gateway can route per individual service/endpoint, split workloads with disparate dependencies into separate Deployments/Services. Never pull a multi-function instance solely because an optional dependency failed.

## 6. Configuring Probes in Kubernetes

### 6.1. Example Separating Startup, Liveness, and Readiness

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  minReadySeconds: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.8.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

In this example, startup allows up to roughly 150 seconds for scheduled checks (excluding extra scheduling/startup factors outside probes). Readiness needs 3 failures to mark unready and 2 consecutive successes to return to Ready. Liveness needs 3 failures before kubelet restarts the container. Values must be tuned to startup time, SLOs, and fault tolerance.

`/health/live` checks only internal process state; `/health/ready` checks startup completion, required local listeners/config/pools, and drain state. Deep dependencies are exposed via dashboards or separate diagnostic endpoints rather than wired into liveness automatically.

### 6.2. `failureThreshold`, `successThreshold`, and `periodSeconds`

- `periodSeconds`: interval between probes.
- `timeoutSeconds`: maximum time allowed for one probe.
- `failureThreshold`: consecutive failures before the probe is considered failed.
- `successThreshold`: consecutive successes needed to restore state; must be 1 for liveness/startup, may exceed 1 for readiness.
- `initialDelaySeconds`: delay before starting probes; when using startup probes, let the startup probe manage startup time instead of stretching initial delay.
- `terminationGracePeriodSeconds`: time allowed for container termination upon liveness/startup restart or Pod termination, per Kubernetes configuration behavior.

Do not set timeouts so tight that minor CPU contention creates false negatives. Nor set failure thresholds so high that genuinely broken instances continue taking traffic too long. Measure probe latency and errors under real load.

### 6.3. HTTP, TCP, and Exec Probes

| Probe Type | Best Suited For | Limitations |
| --- | --- | --- |
| HTTP GET | Apps with lightweight health endpoints and controlled semantics | Endpoints must not call heavy dependencies or block indefinitely |
| TCP socket | Checking whether a port accepts connections | An open port does not prove the app handles requests properly |
| Exec | Checking local state via command | Spawning child processes/commands costs resources; avoid heavy shells/scripts |
| gRPC health probe | Services implementing gRPC Health Checking Protocol | Requires accurate service name configuration and status semantics |

Pick the probe type answering the right question. TCP connect can suit certain processes, yet for HTTP services, internal health endpoints usually give clearer signals.

### 6.4. Readiness Is Not a Dependency Dashboard

Do not use a single `/health` endpoint that both returns detailed dependency data and drives liveness/readiness without distinguishing callers and semantics. Separate endpoints or modes:

- `/health/live`: process can keep running.
- `/health/startup`: mandatory initialization completed.
- `/health/ready`: instance can take new traffic.
- `/internal/health/dependencies`: diagnostics for DB/cache/queue/external APIs, internally restricted.

## 7. Impact on Deployment Rollouts and Availability

### 7.1. Deep Readiness Can Stall Rollouts

When Rolling Update creates new Pods, the Deployment counts Pods Ready per rollout criteria. If readiness queries an overloaded database, new Pods never become Ready; the rollout stalls and old Pods linger or get replaced per controller configuration. If `maxSurge` spawns extra Pods, those new Pods can add even more connections and startup load to the already weak dependency.

Setting `maxUnavailable: 0` does not fix broken readiness. It keeps old Pods while new ones are not Ready, yet if all old Pods also go NotReady from the same dependency, the Service still loses endpoints. You need proper probe semantics plus capacity/dependency guardrails.

### 7.2. `minReadySeconds` Prevents Premature Readiness

`minReadySeconds` requires a Pod to stay Ready for a configured duration before the Deployment marks it available. It prevents counting a Pod that briefly flickers Ready and then NotReady as stable. It is not a hysteresis substitute for health observers and does not fix overly deep probes.

### 7.3. PodDisruptionBudget Has a Distinct Scope

PodDisruptionBudget (PDB) limits voluntary disruptions via the Eviction API, such as during node drains. PDB is not a replacement for Deployment rollout `maxUnavailable`; Deployment/StatefulSet controls rolling updates via workload controller strategies. PDB also does not prevent Pod loss from node failures or failing readiness.

PDB helps preserve capacity during node maintenance, yet cannot save a service if readiness probes mark every Pod NotReady simultaneously. You must design replica counts, topology spread, spare capacity, and health semantics separately.

### 7.4. Blue-Green and Canary

In Blue-Green, if Green's readiness deeply depends on a shared database, a DB incident can stop Green from ever turning Ready even though its code and processes started fine. If liveness queries the DB, both Blue and Green can restart together. In Canary, wrong readiness can cause Canary to drop out repeatedly or push both Stable and Canary NotReady over a shared dependency.

Health checks must reflect instance state and serving capability per policy. Dependency health is tracked separately to decide whether to expand traffic, not automatically used to restart every instance.

## 8. Decision Matrix: Which Dependencies Affect Readiness?

| Dependency Type | Can Serve When Dependency Fails? | Suggested Readiness | Request Behavior |
| --- | --- | --- | --- |
| Primary database for all writes | Can read cache but cannot write safely | Depends on service contract; if unable to accept any critical request, can go NotReady after threshold | Fail-fast writes; read fallback if data is fresh enough |
| Read replica for reporting | Transactional APIs still work | Stay Ready | Only affected report routes/endpoints return degraded/503 |
| Cache with DB fallback | Yes | Stay Ready if fallback has capacity | Bounded cache bypass; prevent stampedes |
| Optional recommendation API | Yes | Stay Ready | Omit recommendations or return defaults |
| Identity provider with valid cached JWKS | Can verify tokens within cache policy | Do not go NotReady automatically on brief provider timeout | Enforce TTL/key rotation; fail closed when unsafe to verify |
| Event queue with transactional outbox | API can still accept requests if outbox is durable with capacity | Usually stay Ready within outbox bounds | Persist to outbox, alert on lag, apply backpressure when full |
| Queue as primary worker purpose | Worker cannot receive tasks without broker connection | Worker readiness can depend on consume ability after threshold | Pause fetch, avoid false acks; handle reconnect/backoff |
| External payment provider | Non-payment routes still operate | Stay Ready if service handles other routes; avoid bundling entire service | Circuit breaker, fail-fast payments, preserve idempotency |

There is no single answer for every service. Readiness is a decision grounded in the contract a service commits to. What matters is not letting optional dependencies or fleeting errors pull down every instance.

## 9. Monitoring Dependencies Without Creating Probe Storms

### 9.1. Background Health Observers

If you need to measure dependencies, perform background checks with:

- Short timeouts, single attempt per cycle.
- Jittered intervals to avoid Pod synchronization.
- Bounded connection pools or clients.
- Cached latest status with timestamps.
- Circuit breakers to stop continuous calls during outages.
- Sampling/centralized synthetic checks for shared dependencies.

For shared dependencies like databases, an external synthetic monitoring system or a small set of dedicated probes can check from outside or selectively. Not every Pod needs to run identical queries continuously just to confirm the database is alive.

### 9.2. Distinguishing Instance Health from Dependency Health

Dashboards should display separately:

- Ready/NotReady Pod counts and reasons.
- Liveness restarts, startup duration, and probe failures.
- Dependency errors/latency by type and region.
- Connection pool saturation and timeouts.
- Circuit breaker states.
- Degraded/fail-fast request counts by route.
- Overall request success rates and SLOs.

If a dashboard shows only one green/red light for the whole system, operators struggle to tell whether faults lie in processes, probes, dependencies, or traffic routing.

### 9.3. Alert on User Impact

Alerts should prioritize SLOs, error rates, latency, and Ready endpoint counts rather than firing on every failed dependency check. A single health observer timeout may warrant a warning; rising payment failure rates or all Pods going NotReady is a far more critical signal.

## 10. Operational Scenarios

### Scenario A — Slow Database Causes All Pods to Go NotReady

A readiness endpoint runs `SELECT 1` against the database. Database latency spikes, 30 Pods time out, and the Service loses all endpoints.

**Remediation:** remove synchronous queries from readiness; readiness should inspect only local server/config/pools and drain state. Monitor the DB via background observers or separate monitoring; fail-fast write routes with circuit breakers. Mark NotReady only if the service truly cannot serve safely under its contract.

### Scenario B — Liveness Restart Loop When Redis Disconnects

A liveness endpoint pings Redis. Redis restarts for a few minutes; all API Pods repeatedly restart and open new connections.

**Remediation:** liveness checks only process/event loop. Redis health is a dependency signal; the app can bypass cache or use bounded fallbacks. Rate-limit reconnects and prevent cache stampedes.

### Scenario C — Stalled Rolling Update

New Pods start quickly yet readiness waits on an external identity provider. The provider throttles requests, new Pods stay NotReady, and rollout stalls.

**Remediation:** startup checks config/local initialization; readiness does not call the provider synchronously. Use cached valid JWKS per security policy, monitor provider health separately, and reject authenticated requests rather than opening unverified access when tokens cannot be verified safely.

### Scenario D — Only One Route Fails

The recommendation API fails while the service still serves catalog and search. Readiness checked recommendations, pulling every Pod.

**Remediation:** keep readiness at the service level; apply circuit breakers/fallbacks strictly to the recommendation route. If independent capacity and lifecycle are needed, deploy recommendations as a separate service.

### Scenario E — Probe Flapping Due to Short Timeout

Readiness timeout is 100 ms. CPU contention occasionally delays health handler responses to 150 ms; Pods flap between Ready and NotReady.

**Remediation:** measure the health handler's latency distribution, dedicate a lightweight execution path, configure suitable timeouts and failure thresholds, and use success thresholds to stabilize recovery. Never raise timeouts blindly if the handler performs heavy work; lighten the endpoint first.

### Scenario F — Worker Marked Ready Even Though Broker Cannot Consume

A background worker's readiness checks only the process. Broker credentials expire; the worker cannot take tasks yet remains marked Ready.

**Remediation:** for a worker whose primary function is consuming, readiness can reflect background-updated connection/consumer subscription state with timeouts and hysteresis. No need to ping the broker on every probe; upon prolonged loss of consume capability, mark NotReady and alert. Liveness still remains independent of the broker.

## 11. Runbook When Multiple Instances Go NotReady Simultaneously

| Step | Action | Evidence to Inspect |
| --- | --- | --- |
| 1. Identify scope | Check which Pods, Deployments, regions, and Services lost endpoints | Ready/NotReady counts, EndpointSlices, events |
| 2. Classify probe | Check whether startup, readiness, or liveness probes failed | Pod events, probe endpoints, restart counts |
| 3. Find shared dependency | Cross-check databases/caches/queues/identity/external APIs | Latency, timeouts, connections, circuit states |
| 4. Check probe load | Determine if probes trigger concurrent queries/requests/retries | Request rate from Pods to dependencies |
| 5. Protect capacity | Prevent mass rollouts/restarts; preserve instances able to serve safely | Rollout status, endpoint counts, SLOs |
| 6. Reduce probe coupling | Switch to local readiness and dependency snapshots; disable inappropriate deep checks under controlled change | Probe configs and app health semantics |
| 7. Recover dependency | Shed load, restore pools, circuits, and downstream per runbook | Error/latency and recovery trends |
| 8. Verify | Send test requests per route and verify endpoint distribution | Request success, latency, endpoint health |
| 9. Prevent recurrence | Update timeouts, thresholds, observers, dashboards, and tests | Action items, owners, and deadlines |

Never "fix" widespread probes by making every endpoint unconditionally return 200. Health signals must still detect broken processes, incomplete startups, and draining instances. The goal is checking the right conditions, not ignoring health.

## 12. Testing Probes and Failure Scenarios

### 12.1. Testing Each Probe Type

- Artificially slow startup in a controlled manner to confirm `startupProbe` prevents early restarts.
- Freeze the process/event loop in a test environment to confirm liveness detects it.
- Place an instance in drain state so readiness flips NotReady without container restart.
- Temporarily fail an optional dependency and verify Pods stay Ready if degraded mode applies.
- Fail a mandatory dependency persistently and verify readiness policy behaves as designed.

### 12.2. Testing Shared Dependency Outages

Simulate slow databases or caches in controlled staging/chaos tests. Observe:

- How many Pods turn NotReady and how fast.
- Whether liveness restarts occur.
- Whether health probes increase request rates to the dependency.
- Whether Services retain endpoints and still serve independent routes.
- Whether circuit breakers, timeouts, and fallbacks engage.
- Once the dependency recovers, whether Pods return to Ready stably or flap.

### 12.3. Testing Rollouts

Run a Rolling Update or Canary while a dependency is mildly degraded. Confirm `maxUnavailable`, `maxSurge`, `minReadySeconds`, and readiness work together as expected. Do not treat PDB as proof a Deployment rollout preserves Pod counts; test workload strategies and PDBs according to their respective mechanisms.

### 12.4. Safety Stops for Tests

Abort tests if error rates, latency, or Ready endpoint counts exceed limits; databases/queues risk overload; or tests impact out-of-scope tenants/services. Every chaos test needs a clear owner, scope, duration, and recovery procedure.

## 13. Health Check Design Checklist

### Before Configuring Probes

- [ ] Defined which questions startup, liveness, and readiness answer.
- [ ] Health endpoints are lightweight, fast, side-effect-free, and expose no sensitive data.
- [ ] Liveness does not depend on databases/caches/queues/external APIs.
- [ ] Readiness focuses on the instance's ability to accept traffic.
- [ ] Dependency health is tracked separately or via TTL-bounded background snapshots.
- [ ] Appropriate timeouts, failure/success thresholds, and hysteresis are set.
- [ ] Probes do not create retry storms or synchronized dependency requests.

### Before Rollout

- [ ] Checked startup duration and `terminationGracePeriodSeconds`.
- [ ] Checked `maxUnavailable`, `maxSurge`, and `minReadySeconds`.
- [ ] Understood that PDB protects voluntary evictions and does not replace rolling update strategies.
- [ ] Spare capacity exists if new Pods are not yet Ready.
- [ ] Tested dependency outages and probe behavior in staging.
- [ ] Dashboards cover Pod health, dependency health, and user-facing SLOs.

### During Operations

- [ ] Monitor Pod Ready percentages and NotReady reasons.
- [ ] Monitor restart counts, probe failures, and rollout progress.
- [ ] Correlate dependency latency/errors with endpoint availability.
- [ ] Avoid mass restarts solely because a shared dependency is slow.
- [ ] Flip NotReady only when instances cannot safely take traffic per contract.
- [ ] After incidents, confirm stable Ready state and critical routes functioning.

## 14. Practice Exercises

### Exercise 1 — Choosing Probe Types

An API takes 90 seconds to load a local model. After startup, the database occasionally times out for 2 seconds, yet the API can still serve the catalog from cache. Define conditions for startup, liveness, and readiness.

**Hint:** give startup enough time for model loading; liveness checks process/event loop; readiness checks model/listener/config and drain state. Database timeouts should be tracked separately; if cache fallback satisfies the contract, you do not need to mark all Pods NotReady.

### Exercise 2 — Analyzing a Simultaneous NotReady Incident

There are 40 Pods. Each readiness probe queries the database every 5 seconds. Database latency jumps from 50 ms to 1.5 seconds; probe timeout is 1 second. After 15 seconds, zero Ready endpoints remain. Explain the causal chain and propose changes.

**Hint:** the shared slow dependency times out all probes, Pods are evicted simultaneously, the service loses endpoints; probes add extra load. Separate local readiness, add a background health observer with timeouts/jitter, circuit breakers, and route-level degradation.

### Exercise 3 — Workers Have Different Readiness Than APIs

A worker's sole job is consuming a queue. The process is alive, yet broker credentials have expired. Should readiness stay Ready? What should liveness check?

**Hint:** readiness can reflect consumer subscription/ability to take tasks after a threshold using background-updated state; liveness still checks only the process. Do not synchronously ping the broker on every probe and do not restart continuously when the broker/credential service fails.

### Exercise 4 — Stalled Rolling Update

A Deployment has `maxUnavailable: 0` and `maxSurge: 1`. New Pods stay NotReady because readiness waits on an external payment API. Old Pods keep serving. Explain why the rollout stalls and how to fix it.

**Hint:** readiness is coupled to an external dependency; new Pods are kept out of the Service even though processes could serve. Decouple dependency health, apply a circuit breaker to the payment route, keep readiness aligned with the service contract, and monitor the payment provider separately. Never hardcode readiness to 200.

### Exercise 5 — Choosing Anti-Flapping Thresholds

A health observer checks a dependency every 5 seconds. The dependency times out once and recovers immediately. Design state transitions to prevent Pod flapping while still catching prolonged outages.

**Hint:** use short timeouts, jitter, multi-failure thresholds or duration windows, and success thresholds for recovery; critical security/data conditions can halt immediately. Define stale-state TTLs and separate alerts.

## Key Takeaways

- Startup confirms initialization is done; liveness confirms the process can keep running; readiness decides whether the instance accepts new traffic.
- Never place shared dependencies into liveness; database or external API outages are not a default reason to restart every Pod.
- Readiness should reflect serving capability under the contract, not perfection across the entire dependency graph.
- Dependency health deserves dedicated diagnostic signals; if used in readiness, rely on cached snapshots, short timeouts, jitter, and hysteresis.
- Circuit breakers, timeouts, bulkheads, and degraded responses handle errors on the request path; not every dependency fault warrants pulling every Pod.
- `failureThreshold`, `successThreshold`, `timeoutSeconds`, `minReadySeconds`, and rollout strategies should be chosen based on measured behavior.
- PDB protects voluntary evictions and does not replace Deployment rollout `maxUnavailable`/`maxSurge`.
- Test shared dependency outages to verify health checks do not amplify incidents into system-wide unavailability.
