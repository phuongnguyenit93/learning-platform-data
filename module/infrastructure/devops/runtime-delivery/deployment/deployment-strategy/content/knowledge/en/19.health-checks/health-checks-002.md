# Designing Readiness Conditions That Reflect Real Serving Capability

## 1. Readiness Must Answer the Right Operational Question

A running process does not mean it can serve requests. An application may have opened its port yet still not finished loading configuration, connected to the database, obtained valid credentials, may have exhausted its connection pool, or may be in the middle of shutting down. If the load balancer keeps sending requests to that instance, users can experience timeouts or 5xx errors even though the Pod reports `Running`.

**Readiness** must answer the question: *can this instance accept additional new work according to its defined serving contract?*

Readiness conditions should reflect the true serving capability of critical request flows, including:

- The application has completed initialization and is accepting requests.
- Required configuration, secrets, and protocol versions have been loaded.
- Mandatory dependencies for the primary serving path are usable.
- Resources and connection pools have capacity to take on additional work.
- The instance is not draining, in maintenance, or shutting down.
- Requests can traverse the real network path and policies to the backend.

Readiness is not a check of whether the process merely exists. Nor should it become a check of the entire ecosystem every few seconds. A good probe is lightweight, has a timeout, reflects essential dependencies, and does not worsen the incident it is trying to detect.

## 2. Distinguishing Startup, Liveness, and Readiness

The three probe types serve different purposes:

| Probe | Question | On Failure | Examples |
| --- | --- | --- | --- |
| Startup | Has the application finished starting up? | Kubernetes keeps waiting within limits; restarts container once threshold is exceeded | Local migrations, model loading, initial cache warm-up |
| Liveness | Is the process still working and able to self-recover? | Restarts container after configured failure count | Hung event loop, internal deadlock |
| Readiness | Can the instance accept new requests/work? | Marks Pod unready and removes it from serving endpoints | Config not loaded, draining, missing mandatory dependency |

### 2.1. Startup Probe

The startup probe protects applications with long startup times. Until the startup probe succeeds, Kubernetes does not run liveness and readiness probes for that container. As a result, liveness will not restart an application simply because it is legitimately loading models or initializing caches.

Startup should succeed only when necessary initialization is complete. Do not mark startup successful merely because the process opened a port if the app still cannot accept requests.

### 2.2. Liveness Probe

Liveness checks the internal health of the process. It should detect states where the app is no longer making progress and requires a restart to recover.

Do not place every external dependency into liveness. If a shared database suffers an outage and every Pod's liveness fails, Kubernetes may restart the entire application simultaneously. When the database recovers, Pods start up together and generate a connection burst, worsening the outage.

### 2.3. Readiness Probe

Readiness checks whether the instance can accept additional traffic. When readiness fails, Kubernetes sets the Pod's `Ready` condition to false; the endpoint controller updates the `EndpointSlice` so the Service stops selecting that Pod for new traffic once changes propagate.

Readiness failure does not mean the container is restarted. Once the instance recovers and the probe succeeds enough times, the Pod can return to `Ready`.

### 2.4. Relationship Between the Three Probes

~~~mermaid
flowchart TD
    A[Container starts] --> B[Startup probe]
    B -->|Not yet succeeded| C[Keep waiting within startup budget]
    C --> B
    B -->|Failure threshold exceeded| X[Restart container]
    B -->|Succeeded| D[Liveness and Readiness start]
    D --> E{Process still alive?}
    E -->|No, repeated to threshold| X
    E -->|Yes| F{Can accept new work?}
    F -->|No| G[Pod NotReady, stop accepting new traffic]
    F -->|Yes| H[Pod Ready, selected as endpoint]
    G --> F
~~~

## 3. Define the Serving Contract Before Writing Probes

You cannot design good readiness without first defining which flows the application commits to serve. Write out a serving contract:

1. Which requests or jobs are primary flows?
2. Which dependencies are mandatory to complete those flows?
3. When secondary dependencies fail, can the application serve in degraded mode?
4. What minimum concurrency, connection pool, and queue capacity are needed to accept more traffic?
5. Are there operations draining or unable to take new work?
6. Which conditions require removing the instance from traffic, and which only require returning controlled errors for a single route?

Example for an orders service:

- Creating an order requires the database writer and payment adapter.
- Reading order lists can continue serving from the database reader.
- Sending confirmation emails is asynchronous; an email provider outage does not necessarily stop order-creation API readiness if the outbox writes durably.
- Statistics pages can temporarily lack cache data without affecting the order-creation flow.

With this serving contract, orders API readiness should focus on accepting order creation/read requests per the primary commitment. You should not mark every Pod NotReady just because the email provider or statistics cache temporarily fails if the application can operate safely in degraded mode.

## 4. Classifying Dependencies by Criticality

### 4.1. Mandatory vs. Optional Dependencies

| Category | Examples | Impact on Readiness |
| --- | --- | --- |
| Critical synchronous dependency | Database writer for order creation, mandatory auth service | Can cause NotReady if no primary request can complete |
| Critical local resource | Connection pool, worker thread pool, file descriptors | NotReady or load shedding when unable to safely accept more work |
| Degradable dependency | Cache, recommendation, search suggestions | Usually does not mark entire Pod NotReady if valid fallback exists |
| Asynchronous dependency | Email provider, notifications, analytics | If outbox/queue writes durably, API can stay Ready |
| Optional feature dependency | Reporting service or non-essential features | Should be handled per route/feature rather than removing the entire instance |

### 4.2. When Should a Dependency Outage Fail Readiness?

Ask: if a new request arrives at this instance right now, can the instance complete the serving flows covered by the contract?

- If every critical request needs the database writer and the writer is unreachable, NotReady may be appropriate.
- If only the suggestion feature needs the recommendation service while the main API has a fallback, the Pod can stay Ready.
- If the email provider fails but emails are durably written to an outbox for later delivery, the order-creation API can stay Ready.
- If the token service temporarily fails yet cached tokens remain valid under policy, serving can continue within defined limits.

Do not decide by dependency name alone. Decide based on serving capability and business semantics.

### 4.3. Avoiding Dependency Cascades

If a global service fails and readiness on every dependent service fails, all endpoints may be pulled from load balancers. The result can be widespread 503s even though some requests could still be served from cache, local data, or degraded mode.

Conversely, staying Ready when every request is guaranteed to fail is not helpful either. Instead:

- Identify which dependencies are truly critical for primary traffic.
- Allow degraded responses for features with fallbacks.
- Use circuit breakers and timeouts to bound impact.
- Implement route-specific error handling if only certain endpoints are affected.
- Expose dependency status in separate telemetry rather than collapsing everything into one health bit.

Pod readiness is normally an instance-wide state. If a Pod serves multiple routes with different dependencies, do not assume one boolean accurately describes every route. Keep readiness aligned with primary flows and let individual routes handle auxiliary dependencies under their own policies.

## 5. Conditions to Check to Reflect Real Serving Capability

### 5.1. Initialization and Configuration

Readiness should succeed only after:

- HTTP/gRPC listeners have bound to the right ports.
- Mandatory configuration has been parsed and validated.
- Required secrets, certificates, and identities are available.
- Required schema/API versions are supported.
- Essential background initializers have completed.
- The instance is registered and can receive requests along the real traffic path.

Never expose secret values in health responses or probe logs.

### 5.2. Dependencies and Connection Pools

Verify usability of required dependencies:

- Connection pools are initialized and have available connections.
- Database endpoints have the right role (writer/reader) and a lightweight query can run if required by the contract.
- Credentials have not expired and required permissions remain valid.
- DNS/TLS/network paths to dependencies work.
- Dependency timeouts fit within request budgets.

A `SELECT 1` query can help, yet is not full proof that business operations will succeed. It does not check permissions on all tables, lock contention, transaction semantics, or capacity. Running a query on every probe across all Pods can also add extra load to a degraded database.

An asynchronous health monitor can update the latest status with a clear timestamp and staleness threshold. Probes only read that aggregated state instead of querying multiple dependencies every few seconds.

### 5.3. Capacity to Accept Additional Load

Readiness should consider whether the instance can accept more requests:

- Are active requests/concurrency nearing safe limits?
- Does the connection pool have headroom?
- Does the thread/worker pool have free slots?
- Are CPU throttling, memory pressure, or file descriptors above thresholds?
- Is the internal queue backlog too large?
- Is the instance draining or shutting down?

Do not set overly sensitive readiness thresholds tied to instantaneous CPU. A short burst can mark all Pods NotReady simultaneously, pushing traffic onto remaining Pods and causing a cascading failure. Combine admission control, bounded queues, load shedding, autoscaling, and readiness thresholds.

### 5.4. Drain and Maintenance State

When preparing to stop a Pod or shift traffic:

- Mark the instance as not accepting new requests.
- Let `EndpointSlice`/load balancers update.
- Drain active requests and connections per protocol.
- Complete or checkpoint background tasks.
- Exit only after the grace period ends or remaining work is handled per policy.

Readiness should fail once the instance enters drain mode. However, readiness false does not close existing connections automatically; separate graceful shutdown is required.

## 6. Designing Health Check Endpoints

### 6.1. Separating Endpoints by Purpose

Examples:

| Endpoint | Used For | Contents |
| --- | --- | --- |
| `/health/startup` | Startup probe | Essential initialization completed |
| `/health/live` | Liveness probe | Process is progressing, not deadlocked |
| `/health/ready` | Readiness probe and service endpoints | Can accept new requests per serving contract |
| `/health/dependencies` | Internal dashboard/diagnostics | Detailed status per dependency |

You do not have to use these exact paths; what matters is separate semantics. Detailed diagnostics endpoints may require authentication or internal-only access.

### 6.2. Readiness Responses

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "ready",
  "release": "orders-2.4.0",
  "acceptingWork": true
}
~~~

When unable to accept work:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "status": "not_ready",
  "reason": "draining"
}
~~~

In practice, Kubernetes probes mainly need HTTP success/failure status codes. Do not include stack traces, internal hostnames, credentials, connection strings, or exploitable details in the body. Reason codes should be short, non-sensitive, and suitable for internal logs/metrics.

### 6.3. Illustrative Readiness Logic

~~~text
function isReady():
    if startup_not_complete:
        return false

    if shutdown_or_drain_started:
        return false

    if required_config_invalid:
        return false

    if critical_dependency_status_is_stale_or_unavailable:
        return false

    if cannot_accept_more_work_safely:
        return false

    return true
~~~

Conditions must derive from the serving contract. For instance, do not check the email provider if the API has a durable outbox and email is not required to complete the request.

### 6.4. Probes Must Be Lightweight and Bounded

- Handle the endpoint quickly with a timeout.
- Do not perform migrations, backfills, or data writes.
- Do not call multiple external services sequentially in every probe.
- Do not create messages, send emails, or mutate business state.
- Do not use health checks as public debugging endpoints.
- Limit concurrency and logging to avoid probe storms.

## 7. Setting Probe Thresholds and Preventing Flapping

### 7.1. Core Parameters

| Parameter | Meaning | How to Choose |
| --- | --- | --- |
| `periodSeconds` | Interval between probes | Fast enough to detect issues without creating excess load |
| `timeoutSeconds` | Maximum time for a single probe | Shorter than period; matched to endpoint latency |
| `failureThreshold` | Consecutive failures before changing state | Increase to avoid removing instances on a transient error |
| `successThreshold` | Consecutive successes to recover | Can exceed 1 for readiness to prevent flapping |
| `initialDelaySeconds` | Wait before first probe | Use appropriately; `startupProbe` is usually better than long delays |
| `terminationGracePeriodSeconds` | Time allowed for container to stop | Must cover draining and connection closing |

Specific values depend on the application and SLOs. Never copy a probe configuration across workloads with different startup times and request latencies.

### 7.2. Kubernetes Deployment Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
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
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example, the startup budget is roughly 150 seconds based on period and failure threshold, excluding probe start-timing details. Only after startup succeeds do readiness and liveness begin. Readiness requires two consecutive successes to recover; liveness only restarts after three consecutive failures.

These values are examples, not universal recommended defaults. Set timeouts short enough to detect hangs yet long enough not to fail under normal scheduler or network jitter.

### 7.3. Readiness and Service Endpoints

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: prod
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Services select Pods by labels; the EndpointSlice controller updates endpoints based on Ready status. Verify that selectors, Pod labels, and ports match. A passing readiness probe with a mismatched Service selector still prevents requests from reaching Pods.

### 7.4. Additional Readiness Conditions

Kubernetes supports Pod readiness gates to include additional conditions updated by an external controller into a Pod's Ready status. This is useful when waiting for specific infrastructure or load balancer conditions.

Do not add readiness gates solely for extra checks. A responsible controller must update the condition and handle controller outages; otherwise, Pods can remain stuck NotReady indefinitely.

## 8. Readiness in Deployment Strategies

### 8.1. Recreate

Recreate stops old Pods before creating new ones. Readiness confirms new Pods can serve before the system treats the rollout as complete, though it does not eliminate downtime during the gap with no ready Pods.

Required:

- Startup probe matched to startup duration.
- Readiness reflecting essential dependencies and configuration.
- Smoke test via Service after Pods become Ready.
- A rollback plan if new Pods fail to achieve readiness.

### 8.2. Rolling Update

In Rolling Update, readiness is one condition allowing the Deployment controller to continue replacing Pods. If new Pods are not Ready, the rollout can pause and keep old Pods serving.

Set `maxSurge`/`maxUnavailable` to match capacity. If readiness is too lenient, unready Pods receive traffic; if too strict, all new Pods may remain NotReady and stall the rollout.

### 8.3. Blue-Green

Green must pass readiness and synthetic tests over internal routes before traffic cutover. Pod readiness does not prove global load balancers, certificates, DNS, WAFs, or public routes are correct. Verify the full request path before cutover.

### 8.4. Canary

Readiness only confirms a candidate can accept requests. It does not prove the candidate matches Stable quality. Canary additionally needs metrics comparing error rate, latency, saturation, and business KPIs by version/cohort.

A candidate can be Ready yet return wrong business results. Therefore, readiness is an entry gate for Canary, not the sole promotion criterion.

## 9. Readiness and External Load Balancers

### 9.1. Multiple Health Check Layers

The request path may traverse:

~~~mermaid
flowchart LR
    C[Client] --> DNS[DNS]
    DNS --> G[Global / Cloud Load Balancer]
    G --> I[Ingress / Gateway]
    I --> S[Kubernetes Service]
    S --> P[Pod readiness]
    P --> A[Application]
    A --> D[Critical dependency]
~~~

Each layer has its own health checks and propagation times. Cloud load balancers may check nodes/targets or a health endpoint different from Kubernetes readiness. A Ready Pod does not guarantee targets are registered or public routes have updated.

### 9.2. Measuring Endpoint Removal Time

When readiness fails:

1. Kubelet detects probe failures reaching the threshold.
2. Pod condition turns NotReady.
3. EndpointSlice is updated.
4. `kube-proxy`, service mesh, or ingress updates configuration.
5. Cloud load balancers may require extra health check/deregistration cycles.
6. New requests gradually stop hitting the endpoint; open connections may persist.

Measure the time from when the application begins draining until zero new requests arrive. Never assume setting readiness false takes effect instantaneously across all layers.

### 9.3. Readiness and Graceful Shutdown

When terminating a Pod, coordinate:

- Application switches to draining state and readiness returns failure.
- Kubernetes updates EndpointSlice.
- Ingress/LB stops sending new requests after propagation.
- Application finishes in-flight requests within the grace period.
- Close connections per protocol and exit before SIGKILL.

Readiness does not automatically handle HTTP keep-alive, HTTP/2, gRPC streams, WebSockets, or background tasks. Separate drain semantics are needed for each connection type.

## 10. Overload, Degraded Mode, and Load Shedding

### 10.1. When Can an Instance No Longer Accept Requests?

Signals include:

- Connection pool slots exhausted and unable to wait within the timeout budget.
- Bounded worker/thread pools full.
- Internal queues above safe thresholds.
- Active requests exceeding concurrency limits.
- Sustained CPU throttling or memory pressure pushing latency past SLO.
- Increasing dependency timeouts preventing new requests from completing.

Do not use a single metric to decide readiness. High CPU can be normal load; high queue depth can drain rapidly; a full connection pool can stem from a stuck query. Understand the bottleneck and duration before removing an instance.

### 10.2. Avoiding Cascading Failure

If all Pods fail readiness simultaneously as load rises, traffic shifts onto remaining Pods. Those Pods may overload and fail too, leaving the entire Service without endpoints.

Combine:

- Admission control and concurrency limits.
- Business-prioritized load shedding.
- Autoscaling driven by appropriate metrics.
- Circuit breakers and timeout budgets.
- Bounded queues and backpressure.
- Readiness thresholds with hysteresis.

In many cases, keeping the Pod Ready while controlledly rejecting a fraction of requests with 429/503 per route is better than pulling the entire Pod from all traffic. Choose based on the serving contract and degraded-mode capability.

### 10.3. Degraded Mode

For example, when the recommendation service fails:

- The API still serves product pages with default lists.
- The recommendation route returns a route-specific error or fallback content.
- Pods remain Ready because primary flows do not depend on recommendations.

When the database writer fails and all order-creation actions require the writer:

- If no durable write alternative exists, Pods can go NotReady for that flow.
- If a durable queue exists and semantics allow deferred processing, requests can be queued within defined bounds.
- Never accept a request and return success without durable persistence somewhere.

## 11. Observability and Verifying Readiness

### 11.1. Essential Metrics

Track:

- Pod Ready/NotReady counts by version, region, and zone.
- Readiness probe success/failure and reason codes.
- Time from startup to Ready.
- Time from drain signal to endpoint removal.
- EndpointSlice/target counts and request ratios across backends.
- Request success, 5xx, timeouts, and p95/p99 latency.
- Connection pool usage, active requests, queue depth, and resource saturation.
- Individual dependency status/latency.
- Rollout duration, unavailable replicas, and restart counts.

Do not look solely at Ready percentage. A cluster with 100% Ready Pods can still return business errors; a cluster with some NotReady Pods may still serve well if sufficient capacity remains.

### 11.2. Structured Reason Logging

When readiness changes state, log:

- Service, Pod, version, release ID, and region.
- Before/after state and reason code.
- Related dependency or resource.
- Failure start time and recovery time.
- Probe duration and dependency monitor state.

Never log credentials, tokens, connection strings, or sensitive payloads. Separate application logs from public health responses.

### 11.3. Synthetic Tests Over the Real Serving Path

Health endpoints check instances. Synthetic tests check the real request path:

1. Resolve hostnames via production DNS or approved test endpoints.
2. Establish TLS and authentication.
3. Send safe requests through load balancers/gateways.
4. Confirm responses originate from the expected service/version.
5. Verify a read operation or reconcilable synthetic transaction.
6. Confirm routes, authorization, and critical dependencies work.

Never run synthetic tests with irreversible side effects. Never replace health probes with heavy continuous business transactions.

## 12. Failure Scenarios to Test

| Scenario | Expected Readiness Outcome | What to Observe |
| --- | --- | --- |
| App starting up slowly | NotReady until initialization finishes; no liveness restart | Startup duration and restart count |
| Process deadlock | Liveness fails threshold and restarts | Detection and recovery time |
| Critical database unreachable | NotReady if primary flows cannot serve | Readiness reason, dependency latency, endpoint count |
| Optional cache fails | Stays Ready if valid fallback exists | Cache errors and degraded responses |
| Email provider fails, outbox working | API stays Ready if outbox writes durably | Outbox backlog and email delivery lag |
| Transiently full connection pool | No immediate flapping; load shed/backpressure | Pool wait, active requests, latency |
| Pod receives SIGTERM | Readiness fails, stops accepting new work, and drains | Endpoint removal and in-flight duration |
| Health endpoint hangs | Probe times out and transitions per policy | Probe latency and process state |
| LB has not updated target | Pod may be Ready while public synthetic test fails | Target health and propagation delay |
| Global dependency outage | Only remove Pods if serving contract genuinely cannot be met | Degraded mode, blast radius, and endpoint count |

### 12.1. Testing Readiness Flapping

Introduce flaky dependencies or elevated load in a lab environment. Verify:

- A transient error does not repeatedly add/remove Pods from endpoints.
- `failureThreshold` and `successThreshold` provide reasonable hysteresis.
- Load balancers do not continually deregister/register targets.
- Autoscalers and readiness do not form feedback loops reducing capacity.
- Once dependencies stabilize, Pods return to Ready within expected time.

## 13. Runbook When Pods Are Ready but Requests Still Fail

### Step 1 – Identify the Failing Layer

1. Inspect Pod conditions and startup/readiness/liveness events.
2. Inspect Service selectors and EndpointSlices.
3. Inspect ingress/gateway routes, target health, and certificates.
4. Send a synthetic request over the exact hostname and network path.
5. Compare errors across versions, regions, and backends.

### Step 2 – Inspect the Serving Contract

1. Identify which requests fail and which dependencies they require.
2. Check connection pools, concurrency, internal queues, and timeouts.
3. Determine which dependencies are critical vs. have fallbacks.
4. Check whether readiness is falsely reporting Ready or overly reporting NotReady.

### Step 3 – Stabilize

1. Halt promotion if a candidate causes errors.
2. Reduce traffic or roll back routing if needed.
3. Use load shedding/circuit breakers to protect dependencies.
4. Do not restart Pods en masse unless liveness proves processes are stuck.
5. Restore dependencies or enable designed degraded modes.

### Step 4 – Verify

1. Check endpoint counts and target health.
2. Send synthetic requests over the public path.
3. Monitor error rates, latency, and business KPIs.
4. Confirm readiness accurately reflects capacity for new requests.
5. Document root cause and update probes/tests if needed.

## 14. Lab Exercise: Designing Readiness for an Orders Service

**Scenario:** An orders API runs on Kubernetes. Order creation requires the database writer; reading history can use the reader; email sends via an outbox; recommendations are optional. New Pods start slowly due to cache warm-up.

### Part A – Build the Serving Contract

1. List endpoints and dependencies needed per flow.
2. Classify database writer, reader, outbox, email, and recommendations.
3. Define degraded modes when email or recommendations fail.
4. Define when a Pod can no longer safely accept additional requests.

**Deliverables:** dependency criticality matrix and readiness contract.

### Part B – Design Three Probes

1. Create a startup endpoint reflecting warm-up completion.
2. Create a liveness endpoint checking process progress.
3. Create a readiness endpoint checking config, drain state, critical dependencies, and capacity.
4. Set timeout, period, `failureThreshold`, and `successThreshold`.
5. Ensure probes produce no side effects or heavy queries.

**Deliverables:** probe design and manifest.

### Part C – Failure Drills

1. Increase startup time and confirm `startupProbe` prevents premature restarts.
2. Simulate a process deadlock and confirm liveness triggers a restart.
3. Disconnect the database writer and confirm readiness follows the serving contract.
4. Disconnect email/recommendations and confirm degraded mode keeps serving where appropriate.
5. Saturate the connection pool and inspect overload behavior.

**Deliverables:** event timeline, Pod conditions, endpoint counts, and synthetic results.

### Part D – Rollout and Drain

1. Perform a Rolling Update with proper readiness.
2. Send SIGTERM while the Pod has long-running requests.
3. Confirm readiness fails before the Pod exits and in-flight requests drain.
4. Inspect load balancer/Ingress propagation.
5. Simulate a Ready candidate returning business errors to prove Canary metrics beyond readiness are necessary.

**Completion criteria:** learners can explain differences between startup, liveness, and readiness; design readiness conditions from a serving contract; classify dependencies; avoid probe flapping/cascades; and prove real requests traverse the right endpoints during rollout/drain.

## 15. Readiness Design Checklist

### Serving Contract

- [ ] Identified primary request/job flows and mandatory dependencies.
- [ ] Optional dependencies have clear degraded modes or fallbacks.
- [ ] Readiness reflects capacity to accept more work, not merely process existence.
- [ ] Capacity/overload criteria and drain state are defined.

### Probes

- [ ] Startup, liveness, and readiness have distinct semantics.
- [ ] Liveness does not fail solely due to transient shared dependency outages.
- [ ] Readiness does not query numerous dependencies or run heavy queries on every check.
- [ ] Probes have appropriate timeouts, thresholds, and hysteresis.
- [ ] Responses do not leak secrets or sensitive internal details.

### Kubernetes and Traffic Path

- [ ] `startupProbe` protects slow-starting applications.
- [ ] Readiness selectors/ports match Service and Pod labels.
- [ ] EndpointSlice and load balancer propagation have been measured.
- [ ] Readiness integrates with graceful shutdown/drain.
- [ ] Canary includes business metrics beyond readiness.

### Observability and Testing

- [ ] Metrics track Pod Ready/NotReady counts by version/region.
- [ ] Reason codes and timelines exist for readiness transitions.
- [ ] Synthetic tests run across the real traffic path.
- [ ] Dependency outages, overload, flapping, SIGTERM, and LB delays have been tested.
- [ ] A runbook exists for when Pods are Ready yet requests still fail.

**Key takeaway:** good readiness reflects the ability to accept additional requests under the serving contract. It must account for configuration, essential dependencies, capacity, and drain state; remain separate from startup and liveness; and be validated across real Services, gateways, and load balancers. Readiness gates routing, while promotion decisions still require technical and business metrics of the release.
