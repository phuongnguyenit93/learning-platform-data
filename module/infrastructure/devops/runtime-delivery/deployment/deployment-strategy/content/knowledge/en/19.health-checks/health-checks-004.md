# Distinguishing a Running Process from Working Business Functionality

> **Chapter: Health Checks.** In module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk; practice traffic shifting, health checking, release observation, data compatibility, and rollback on Kubernetes or cloud platforms. This lesson distinguishes **a live process** from **an application truly ready to process business workflows**, designs purpose-specific health checks, and uses those signals to govern traffic, restarts, and safe promotion.

## 1. A Running Process Does Not Mean the Service Is Healthy

A container can still exist, its main PID has not exited, and Kubernetes still shows the Pod as `Running`. Yet the application inside may be unable to serve users:

- Thread pools are exhausted so new requests queue up.
- The event loop is blocked even though the process remains alive.
- The database connection pool has run out of slots.
- Critical dependencies are timing out or refusing connections.
- The application started up but has not finished loading mandatory config or cache.
- Consumers lost broker connections while the process keeps running.
- Requests return HTTP 200 yet business writes fail or produce corrupt data.

Therefore, at least three questions must be separated:

1. **Is the process alive?** Does this instance need to be restarted?
2. **Can the instance accept more work?** Should it be placed in the load balancer or allowed to pull new messages?
3. **Is business functionality working properly?** Can users complete critical transactions with accurate data?

These three questions are related but cannot substitute for one another. A health endpoint returning HTTP 200 is only a technical signal; it does not prove all business logic succeeds.

## 2. Health Layers to Observe

| Layer | What to Verify | Example Checks | Potential Actions |
| --- | --- | --- | --- |
| Process liveness | Process is progressing, no deadlock/hang | Event loop heartbeat, watchdog, local health handler | Restart process if genuinely unrecoverable |
| Startup | Mandatory initialization finished | Load config, initialize runtime, open listener | Hold traffic; delay liveness probes |
| Instance readiness | Instance can accept new requests/work | Worker pool, connection pool, local state, critical dependencies | Admit to or remove from routing/consumer intake |
| Dependency health | Dependent systems respond properly | DB, cache, broker, identity, downstream APIs | Degrade, retry, circuit breaker, or readiness by criticality |
| Functional health | Critical business flows complete accurately | Synthetic transactions, invariant checks, canary transactions | Pause promotion, alert, or rollback |
| Service health/SLO | Real users receive promised service quality | Availability, error rate, latency, saturation, business success | Operational decisions and release gates |

Not every layer belongs in the same endpoint. Liveness endpoints should be small, fast, and network-independent; readiness endpoints reflect capacity to take work; synthetic checks and business metrics should be observed through separate paths.

## 3. Liveness: Does the Process Need to Be Restarted?

Liveness checks answer: **can this instance still make progress, or does it need a restart to escape a hung state?**

Situations that may require a liveness failure:

- A deadlock prevents worker threads from advancing.
- The event loop is blocked longer than allowed thresholds.
- An internal watchdog stops receiving heartbeats.
- The process enters an internal state from which it cannot safely recover.
- The runtime is wedged and cannot process work even though its listener remains open.

Liveness should not merely check whether an external dependency is working. For example, a transient database disconnect does not mean every application Pod needs a restart. Mass restarts increase connection churn, wipe caches, and worsen database incidents.

### 3.1. What Should Liveness Check?

- Main process has not exited.
- Event loop or worker scheduler is still advancing.
- Internal watchdog/heartbeat is recent.
- Not in a fatal or deadlocked state.
- Health handler can respond quickly.

### 3.2. What Should Liveness Not Check?

- A database query over the network on every probe.
- Whether every downstream API responds.
- A full business transaction.
- A slow check or one dependent on many other systems.
- A single boolean permanently set to true at process startup.

If liveness depends on the database, a database outage can fail liveness across all Pods and restart them continuously. When the database recovers, dozens of Pods start up together, creating a connection storm and slowing recovery.

### 3.3. Liveness Endpoint Example

An application can maintain an internal heartbeat:

~~~typescript
let lastProgressAt = Date.now();

function onMainLoopProgress() {
  lastProgressAt = Date.now();
}

function isLive() {
  const heartbeatAgeMs = Date.now() - lastProgressAt;
  return heartbeatAgeMs < 15_000 && !fatalStateDetected();
}

app.get("/livez", (_request, response) => {
  if (!isLive()) {
    return response.status(503).json({ status: "not_live" });
  }
  return response.status(200).json({ status: "live" });
});
~~~

This is pseudocode. The heartbeat must be updated by the component that genuinely must make progress; if updated by an independent timer while the main worker is hung, the check yields false health. In multi-threaded apps, monitor the right thread pools or critical work loops.

## 4. Readiness: Can the Instance Accept More Traffic?

Readiness checks answer: **is this instance ready and capable of taking on additional new work?**

A process can be live yet unready:

- Loading configuration and secrets.
- Warming caches or loading models.
- Not yet connected to mandatory dependencies.
- Required database migrations/initialization not yet complete.
- Draining ahead of shutdown.
- At concurrency limits and needing to pause new requests temporarily.

When readiness fails in Kubernetes, the Pod is normally removed from Service backend endpoints once the controller and dataplane propagate the endpoint change. This does not mean the process restarts.

### 4.1. Readiness Is Not a Full Product Test

Readiness should reflect **a specific instance's** ability to accept more work. A dependency unimportant to all routes does not necessarily make the entire Pod unready.

For example, an API has two feature groups:

- Creating orders requires the database and payment authorization.
- Displaying catalogs can use cache or stored data.

If the recommendation service fails while order creation still works, keep the Pod ready and return degraded output for recommendations. If the order-writing database is unreachable, the instance may be unready for write-requiring traffic; depending on architecture, separate read-only routes/endpoints may be preferable to marking the entire service unready.

Pod-wide readiness is a fairly coarse signal. For systems with diverse routes, combine gateway policies, per-route health, circuit breakers, and response degradation.

### 4.2. Readiness During Shutdown

When a Pod receives SIGTERM:

1. Application transitions to `DRAINING`.
2. Readiness returns false to stop new work from arriving.
3. Routers/load balancers take time to update.
4. Application completes in-flight requests/streams within deadlines.
5. Closes listeners and connection pools, then exits.

Liveness typically continues returning healthy during controlled draining. Never fail liveness just to ask Kubernetes to stop sending traffic; readiness is the proper signal for that.

## 5. Startup: Has Initialization Finished?

Startup checks protect applications with long startup durations. In Kubernetes, once `startupProbe` is configured, liveness and readiness probes do not run until the startup probe succeeds.

Startup may cover:

- Reading and validating configuration.
- Initializing runtime, dependency injection, and plugins.
- Loading models or reference data.
- Creating connection pools.
- Restoring checkpoints.
- Completing startup-designed migrations/initialization.
- Opening listeners and transitioning to a readiness-checkable state.

Startup should not run destructive migrations or unbounded long tasks on every restart. Those operations belong in dedicated job/release steps with locking, checkpoints, and observability.

### 5.1. Distinguishing the Three Kubernetes Probes

| Probe | Question | On Failure | When to Use |
| --- | --- | --- | --- |
| `startupProbe` | Has the app finished starting up? | Container restarts after exceeding failure threshold | Slow or variable startup times |
| `livenessProbe` | Is the process still progressing? | Container restarts after exceeding failure threshold | Detecting hangs/deadlocks/fatal states |
| `readinessProbe` | Should the Pod receive new traffic? | Pod marked not ready and omitted from normal Service endpoints | Warm-up, draining, dependency/instance capacity |

Readiness failures do not automatically restart containers. Liveness/startup failures can cause kubelet to restart containers. Distinguishing these behaviors is essential when designing probes.

## 6. Dependency Health and Functional Health

Dependency health checks systems the application relies on; functional health confirms a business flow truly completes accurately.

### 6.1. Dependency Health

Dependency examples:

| Dependency | Checks You Can Use | Questions to Answer |
| --- | --- | --- |
| Database | Connection acquisition, lightweight query, or pool status | Can routes read/write as required? |
| Redis/cache | Ping, latency, controlled read/write ops | Is cache merely slow or a mandatory state store? |
| Message broker | Connection, subscriptions, dedicated publish/consume tests | Can producers/consumers take work? |
| Identity provider | Token introspection or JWKS/cache status | Can incoming requests be authenticated? |
| Payment provider | Synthetic/sandbox transactions or live transaction telemetry | Do real payments actually complete? |
| Object storage | Access checks on required buckets/prefixes | Can required artifacts be read/written? |

A successful TCP ping proves only network connectivity. It does not prove valid permissions, successful queries, acceptable latency, or completed business operations.

### 6.2. Functional Health

Functional health verifies behavior users care about:

- Sign-in and authentication succeed.
- Orders are created and read back with accurate state.
- Payments are recorded exactly once.
- Messages are sent and consumed within deadlines.
- Uploaded files download with matching content.
- Read-after-write data satisfies required consistency.

Functional checks can be periodic synthetic transactions using dedicated test accounts and data. Never execute real-money transactions, send emails to real customers, or irreversibly modify production data just for a health check.

### 6.3. Business Metrics Should Not Become Liveness Probes

A drop in payment success rate may stem from the payment provider, banks, or user behavior, not necessarily a process needing a restart. This is a service/business health signal and release gate. It should trigger alerts, pause promotion, or enable degraded mode per runbook rather than restarting all Pods.

## 7. Designing Clear-Purpose Health Endpoints

An application may expose multiple endpoints:

| Illustrative Endpoint | Meaning | Contents |
| --- | --- | --- |
| `/startupz` | Initialization completed | Config/runtime/listener ready for next phase |
| `/livez` | Process still progressing | Watchdog, event loop, or worker heartbeat |
| `/readyz` | Instance can accept requests | Not draining, pool has capacity, essential dependencies healthy |
| `/health/dependencies` | Dependency status | DB/cache/broker/provider status and latency |
| `/health/business` | Synthetic/business results | Test transactions, success rates, and invariants |
| `/metrics` | Quantitative telemetry | Counters, histograms, gauges by service/version |

Health endpoints should:

- Respond quickly with bounded timeouts.
- Never expose secrets, connection strings, or personal data.
- Enforce proper authentication/network policies if exposing internal details.
- Avoid heavy load on dependencies per probe.
- Maintain stable semantics and status codes.
- Include version/config revision for investigation.

Not all endpoints need public Internet exposure. Liveness/readiness usually only need access from kubelet or internal systems.

## 8. Kubernetes Configuration for Startup, Liveness, and Readiness

Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

Explanation:

- Startup probe gives up to roughly 150 seconds of consecutive failed checks before container restart (30 attempts × 5 seconds, excluding probe processing time).
- While startup probe has not succeeded, liveness/readiness do not run.
- Liveness allows three consecutive failures at 10-second intervals before kubelet restarts the container.
- Readiness marks the Pod not ready after two consecutive failures; it does not restart the container.
- `minReadySeconds` requires the Pod to stay Ready for the configured time before Deployment counts it as available.
- `progressDeadlineSeconds` lets Deployment report stalled rollouts within the allowed window; it does not auto-rollback.

These values are examples only. Tune them to startup times, endpoint latency, real load, and recovery targets. Too-short timeouts produce false failures; too-long timeouts delay fault detection.

### 8.1. Probe Types

Kubernetes supports common handlers:

- HTTP GET: calls a health endpoint.
- TCP socket: checks whether a connection can open to the port.
- Exec: runs a command in the container and checks the exit code.
- gRPC health probe: calls the health checking protocol if supported by the app and Kubernetes version.

TCP connection success does not mean handlers or business logic work. Exec probes can consume CPU and depend on image binaries. HTTP endpoints are easily observable, yet handlers must avoid blocking on the same event loop they monitor.

## 9. Readiness and Dependencies: Avoiding Marking the Whole System Unhealthy

A tricky question is whether to include databases or dependencies in readiness. The answer depends on the dependency's role in the traffic the instance serves.

### 9.1. Mandatory Dependencies

If a service cannot handle any valid request when the database disconnects, readiness can return false to stop routing new traffic to that instance. However, if the database is a shared dependency experiencing a global outage, every Pod turning not ready removes all endpoints from the Service. That may align with rejecting traffic, yet can also leave the gateway nowhere to serve controlled degraded responses or health routes.

Clarify:

- Are any routes still servable when the dependency fails?
- Can another replica/dependency serve instead?
- Should controlled business errors be returned instead of pulling every Pod from the Service?
- Are dedicated circuit breakers/load shedding mechanisms present?

### 9.2. Optional Dependencies

If recommendations, analytics, or auxiliary services are not needed for primary flows, do not make the whole Pod not ready just because that dependency fails. Use timeouts, fallbacks, circuit breakers, and degraded responses for secondary features.

### 9.3. Avoid Deep Checks on Every Probe

If each readiness probe runs heavy queries, many Pods periodically hit the database simultaneously. That generates load and turns health checks into part of the incident.

Options include:

- Connection pool states updated asynchronously.
- Fast checks to genuinely mandatory dependencies.
- Briefly cached dependency states.
- Synthetic transactions on a separate schedule, not run on every probe.

## 10. False Positives, False Negatives, and Probe Flapping

Health checks can also be wrong:

- **False positive:** reporting unhealthy even though the instance can still serve; e.g., a single brief timeout removes a Pod from traffic.
- **False negative:** reporting healthy even though business logic is broken; e.g., `/livez` returns 200 while the request-handling thread pool is exhausted.
- **Flapping:** constantly oscillating healthy/unhealthy due to overly sensitive thresholds or flaky dependencies.

### 10.1. Reducing False Positives

- Match timeouts to health handler latency.
- Use `failureThreshold` to tolerate transient errors.
- Avoid coupling probes to non-essential services.
- Separate startup from liveness so slow startups are not restarted.
- Track probe failures by version, node, and region.

### 10.2. Reducing False Negatives

- Liveness tracks real progress, not just PID.
- Readiness verifies capacity to accept requests, not just open listeners.
- Synthetic checks test business paths from the client's perspective.
- Business metrics verify outcomes and invariants.
- Monitor saturation: queue depth, thread pools, connection pools, CPU throttling, and memory pressure.

### 10.3. Hysteresis and Stabilization Windows

Use sensible failure/success thresholds, wait periods, and cooldowns to avoid single short blips oscillating states. Still, never delay too long on severe faults. Hard stops for data integrity/security must stay separate from routine health thresholds.

## 11. Health Checks in Rolling Update, Blue-Green, and Canary

Health checks feed deployment controllers and release gates, though each strategy uses signals differently.

| Strategy | What Are Health Checks Used For? | Common Mistakes |
| --- | --- | --- |
| Recreate | Confirm new version startup/ready after old version stops | Checking only that process is Running and opening traffic prematurely |
| Rolling Update | Add new Pods to endpoints only once readiness passes; monitor rollout progress | Overly shallow readiness sends traffic to broken Pods |
| Blue-Green | Validate Green with smoke/synthetic checks before cutover; monitor post-cutover | Checking only that Green returns 200 without verifying business flows |
| Canary | Compare health/SLIs by version and cohort at each traffic step | Aggregate metrics hiding Canary failures or insufficient samples |

### 11.1. Recreate

After deploying a new version, wait for startup probes to pass, readiness to succeed, and synthetic transactions to verify core flows. Do not treat a running container as sufficient proof to restore traffic.

### 11.2. Rolling Update

Readiness is a key condition for adding new Pods to endpoints. Combine `minReadySeconds` and rollout monitoring so Pods returning Ready briefly are not prematurely treated as stable. Deployment `progressDeadlineSeconds` only reports stalled rollouts; pipelines must decide pause/rollback per policy.

### 11.3. Blue-Green

Green can be verified via internal routes or test endpoints prior to shifting traffic. After cutover, keep monitoring Green while keeping Blue capable of recovery. If Green returns 200 health yet corrupts data, simple health endpoints miss it; synthetic/business validation is needed.

### 11.4. Canary

Metrics must be segmented by release version, cohort, and region. A Canary receiving 1% traffic can suffer a 100% error rate while global error rates barely tick up. Never rely on aggregate service health to declare a Canary healthy.

Promotion gates should combine:

- Startup/readiness.
- Per-version error rates and latency.
- Saturation/resources.
- Dependency health.
- Business success/invariants.
- Sample size and observation window.

## 12. Health Checks for Queue Consumers and Workers

For consumers, a live process does not guarantee messages are being processed. Check:

- Process/worker heartbeat.
- Broker connectivity and subscription/group membership.
- Timestamp of most recent poll/receive when the queue has work.
- In-flight message count and processing duration.
- Ack/commit rate.
- Queue lag or oldest message age.
- Retries, redeliveries, and DLQs.
- Ability to durably persist results to target systems.

Do not mark an idle worker unhealthy simply because "no new messages" arrived if the queue is empty. Health logic must know whether a backlog exists and expected processing duration.

### 12.1. Liveness and Readiness for Workers

- Liveness: worker loop is progressing, not deadlocked.
- Readiness: broker client is connected and worker can accept more messages.
- Draining: worker stops polling, completes in-flight items, and prepares to exit.
- Functional health: messages process/ack accurately; lag and errors stay within thresholds.

Readiness false does not automatically pause a broker consumer. The application must actively pause/cancel subscriptions or stop polling. If liveness goes false while a worker is draining normally, kubelet may restart the process mid-message.

## 13. Health Checks Do Not Replace SLIs/SLOs

Health endpoints are typically instantaneous checks on a single instance. SLIs/SLOs measure service quality over time from the user's perspective.

Examples:

| Signal | Scope | Can Answer |
| --- | --- | --- |
| `/livez` | One process | Is the process progressing? |
| `/readyz` | One instance | Should new work be routed to this instance? |
| Synthetic login | One test flow | Does the login flow work end to end? |
| Request success rate | Entire service or by region/version | Are users getting successful responses? |
| p95/p99 latency | Service/route/cohort | Are users waiting too long? |
| Business completion rate | Business workflow | Do transactions complete properly? |
| Data integrity invariants | Data | Are results accurate and consistent? |

A service with all Pods Ready yet plummeting payment completion rates is still a business outage. Conversely, a synthetic test failing due to an expired test account does not automatically mean the entire service needs restarting.

## 14. Example Health Policy Design

An ordering service has:

- Catalog read API that can use cache.
- Order creation API needing the database.
- Optional recommendation service.
- External payment provider with a circuit breaker.

Illustrative policy:

| Signal | Outcome | Action |
| --- | --- | --- |
| Event loop heartbeat overdue | Liveness fail | Restart Pod |
| App hasn't finished loading config | Startup incomplete | Do not accept traffic |
| Pod draining | Readiness fail | Remove from routing, do not restart |
| Database pool exhausted on one Pod | Readiness may fail if core routes cannot serve | Remove that instance, alert on pool |
| Recommendation provider failing | Degraded, Pod can remain ready | Omit suggestions, preserve ordering flow |
| Widespread payment provider failure | Business/dependency alert, circuit breaker | Controlled rejection or switch to fallback |
| Payment success rate drops past hard threshold | Functional/business gate fail | Pause/rollback release per scope |

Policy must specify which routes remain served in degraded mode. If every request requires the database, database unavailability may turn readiness false everywhere; in that case, deliberately design gateway responses, maintenance mode, and incident routing.

## 15. Observation and Alerting

Health dashboards should break out service, version, Pod, region, and dependency:

- Pod Ready/NotReady, restart count, reasons, and probe failures.
- Startup duration and time-to-ready.
- Liveness failures and restart loops.
- Request rate, error rate, and latency by route/version.
- Thread/event loop utilization and worker pool saturation.
- Database connection pools, query latency, and errors.
- Cache hit/miss, evictions, and latency.
- Broker connectivity, queue lag, in-flight, ack/commit, and DLQ.
- Synthetic transaction success and business completion rates.
- Release ID, image digest, config revision, and rollout state.

Alerts should link to impact and action. A single Pod restart may just be an event; multiple Pods restarting right after a new release signals stopping the rollout. A flaky dependency may warrant an alert/circuit breaker rather than restarting the app.

Never attach high-cardinality identifiers like user IDs, session IDs, or tokens as metric labels. Use controlled correlation IDs in traces/logs, mask sensitive data, and limit retention.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one endpoint for liveness and readiness | Restarts and traffic removal get conflated | Separate endpoints and semantics |
| Liveness queries database | DB outage restarts all Pods | Liveness checks internal progress only |
| Checking only PID/process | Process is alive while event loop/worker is stuck | Heartbeat/watchdog and functional telemetry |
| Readiness returns 200 as soon as listener opens | Unwarmed or missing-dependency Pods receive traffic | Check real conditions for taking work |
| Readiness depends on every downstream | One secondary service outage pulls entire API from traffic | Distinguish critical vs. optional dependencies |
| Probe timeout too short | False failures, flapping, restart loops | Measure latency and tune timeouts/thresholds |
| Missing `startupProbe` | Slow-starting apps get restarted by liveness | Use startup probes with suitable budgets |
| Using health endpoints as SLOs | Fails to detect corrupt transactions or cohort-only bugs | Add synthetic checks, business metrics, and SLIs |
| Using aggregate health for Canary | Canary faults get masked by Stable metrics | Split metrics by version/cohort |
| Using readiness to halt queue consumers | Broker keeps delivering messages | Have app pause/cancel polling and drain |
| Relying solely on Pod Ready for rollout | Release can serve yet business logic is broken | Release gates cover health, business, and data |

## 17. Lab Exercise: Process Alive Yet Checkout Broken

### Scenario

A checkout service runs 6 Pods on Kubernetes. After rolling out version 5.4:

- All Pods are `Running`.
- `/livez` returns HTTP 200.
- `/readyz` also returns HTTP 200.
- Average CPU is only 35%, memory is stable.
- HTTP 5xx rate ticked up only slightly.
- Checkout completion rate dropped from 98% to 61%.
- Database connection pools on several Pods hit 100%.
- The recommendation service is also timing out, though it is optional.

### Tasks

1. Explain why `Running` and `/livez` 200 do not prove checkout works.
2. Decide whether database checks belong in readiness or liveness.
3. Distinguish the database pool issue from the recommendation service issue.
4. Propose synthetic/business checks and per-version metrics.
5. Decide whether to Continue, Pause, or Rollback Canary.
6. Specify how to verify recovery after shifting traffic back to the stable version.

### Suggested Solution

A running process and responding liveness endpoint only show the process is not hung per defined criteria. The sharp drop in checkout completion is a functional health failure. Exhausted database pools can prevent instances from accepting order-creation requests; readiness should reflect capacity for core routes, yet liveness must not fail simply on database timeouts. Recommendations are optional, so apply degraded responses/circuit breakers rather than pulling entire Pods from traffic.

With checkout completion dropping from 98% to 61%, Pause promotion immediately and investigate by release version, route, region, database pool, and sample requests. If failures correlate with v5.4 or continue breaching hard guardrails, Rollback/disable features per release policy. After shifting traffic, confirm checkout success, duplicate/order invariants, database pools, latency, and downstream queues/events recover. Never rely solely on Pod Ready to declare a rollback successful.

## 18. Health Check and Release Gate Checklist

### Process and Startup

- [ ] Liveness checks internal progress, independent of unnecessary external dependencies.
- [ ] Watchdog/heartbeat detects hung event loops or workers.
- [ ] Startup probe allows sufficient time for legitimate initialization.
- [ ] Liveness does not run before startup succeeds when `startupProbe` is configured.

### Readiness and Dependencies

- [ ] Readiness reflects capacity to accept more requests/work.
- [ ] Dependencies are classified as critical or optional per route.
- [ ] Degraded modes/circuit breakers exist for optional dependencies.
- [ ] Readiness false is not mistaken for a liveness failure.
- [ ] Queue consumers actively pause/cancel intake during drain; not relying solely on Pod readiness.

### Functional Health and SLOs

- [ ] Safe synthetic tests cover core business flows.
- [ ] Business metrics and data invariants are tracked.
- [ ] Metrics are segmented by version, region, route, and cohort.
- [ ] Sample sizes/observation windows precede promotion.
- [ ] Alerts distinguish process failures, dependency failures, and business failures.

### Kubernetes and Rollouts

- [ ] `startupProbe`, `livenessProbe`, and `readinessProbe` have distinct semantics.
- [ ] Timeouts, periods, `failureThreshold`, and `successThreshold` are appropriate.
- [ ] `minReadySeconds`/`progressDeadlineSeconds` align with rollout targets.
- [ ] Graceful shutdown, draining, and termination grace periods are tested.
- [ ] Pipelines stop promotion when gates fail; progress deadline is not treated as auto-rollback.
- [ ] Rollbacks are verified by business outcomes and data, not Pod status alone.

## Key Takeaways

**A live process, an instance ready for work, and functioning business logic are three different levels of verification.** Liveness decides restarts; readiness decides whether new work goes to an instance; startup protects initialization; functional health and SLIs/SLOs show whether users truly complete business tasks at required quality.

Never use a single health endpoint to answer every question. Liveness should verify internal progress; readiness should reflect serving capability; dependency and synthetic checks need dedicated scopes, frequencies, and actions. When deploying via Rolling Update, Blue-Green, or Canary, combine probes with per-version metrics, business invariants, and release gates. `Running`/`Ready` Pods are a necessary technical condition, not final proof a release succeeded.
