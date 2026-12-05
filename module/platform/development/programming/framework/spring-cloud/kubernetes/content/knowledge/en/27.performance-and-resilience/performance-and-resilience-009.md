# Setting Timeouts, Retry Limits, and Startup Budgets

A Spring Pod can keep its process alive yet never become ready: it sits waiting on the Kubernetes API, retrying ConfigMap reads, waiting on a connection pool, or warming caches without bounds. Conversely, a Pod can be restarted by Kubernetes right before completing legitimate work because the startup probe window is too short.

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you in designing those limits into a measurable, operable policy. Scope covers loading ConfigMaps/Secrets, using DiscoveryClient and Spring Cloud LoadBalancer, updating configuration via Configuration Watcher, and monitoring Pod health.

After this lesson, you can:

- Distinguish a single operation timeout, an end-to-end chain deadline, and a startup budget.
- Calculate total retry duration instead of picking only an attempt count.
- Set mandatory config-loading policies and handle permission errors differently from transient errors.
- Align application startup time with startup, readiness, liveness, and rollout tracking.
- Prove through observation that the application stops waiting, reports errors, or becomes ready as designed.

Numbers in this lesson are lab assumptions, not optimal values for every cluster. Sections labeled **pseudocode**, **custom design**, or **proposed budget** require dedicated implementation or verification; they do not appear automatically simply by adding a starter.

## 1. Three Limits That Must Be Set Together

### 1.1. Timeout: How Long Can One Wait Last?

A timeout bounds a specific activity: opening a connection, acquiring a connection from a pool, waiting for returned data, or performing a single read of a config source.

Do not say "HTTP timeout" without specifying its scope:

| Limit | Time span controlled | What may remain outside |
|---|---|---|
| Connection timeout | Establishing the connection as defined by the client | Pool wait, some name-resolution steps, or response processing |
| Pool acquire timeout | Waiting to borrow an idle connection | Call duration after acquiring the connection |
| Read/response timeout | Waiting to read or receive response per client | May not cover full body or preceding steps |
| Per-attempt timeout | One entire attempt at the wrapped layer | Subsequent retries and backoffs |
| Overall deadline | Entire operation chain within the monitored scope | Work before measurement starts or after leaving scope |

Exact semantics depend on the HTTP client. For example, "no data for two seconds" differs from "entire operation finishes in two seconds": a server trickling small chunks steadily can evade idle timeouts while stretching total duration.

For the Kubernetes client, identify explicitly whether Fabric8 or Kubernetes Java Client is used and where that client applies timeouts. Do not take a WebClient property and assume it also governs ConfigMap loading before the Spring context is created.

### 1.2. Retry Limit: How Many Extra Attempts Are Allowed?

Retrying transient errors adds a chance of recovery. Each attempt also consumes time and target service capacity.

Conventions to state explicitly:

```text
maxAttempts = 3  → 1 initial attempt + up to 2 retries
maxRetries  = 3  → usually 1 initial attempt + up to 3 retries
```

Property names and libraries dictate actual semantics. When documenting an operational policy, also state "total attempts" to avoid ambiguity.

Bounding attempt count without bounding per-attempt duration can still hang for a very long time. Bounding each attempt without an overall deadline can still create an overly long chain.

### 1.3. Startup Budget: How Long to Reach Valid Serving State?

A startup budget is the limit for a defined scope, such as from when the JVM process starts until the application qualifies to accept requests.

State the measurement scope explicitly:

```text
From Pod creation to running container:
  scheduling + image pull + volume prep + init containers + ...

From running container to ready application:
  JVM + config loading + context creation + mandatory initialization + ...

From release start to rollout completion:
  Pod creation waves + availability wait + deployment conditions + ...
```

These three intervals do not share the same start or end points. The application container's startup probe does not count time the Pod spends Pending for a node or waiting for an init container to finish.

## 2. Map the Startup Path Before Choosing Numbers

An example application has the following startup path:

```mermaid
flowchart TD
    A[Container starts running] --> B[JVM and local config]
    B --> C[Load ConfigMap or Secret]
    C --> D[Validate config and create Spring context]
    D --> E[Initialize mandatory resources]
    E --> F[Complete mandatory startup tasks]
    F --> G[Application accepts traffic]
    G --> H[Background tasks and extra warm-up]
    C --> I{Source load error}
    I -->|Transient error, time remains| C
    I -->|Budget exhausted or non-recoverable error| J[Exit or error state per policy]
```

For each step, document four facts:

1. Is it genuinely mandatory before serving traffic?
2. Does it make network calls, wait on locks, wait on pools, or enter a retry loop?
3. Which layer owns its timeout and retries?
4. When time runs out, does the application exit or continue in what restricted state?

Example:

| Task | Mandatory before Ready? | Behavior if incomplete |
|---|---|---|
| Read config key identifying tenant or environment | Yes | Fail startup if no valid value exists |
| Read mandatory credentials for core functionality | Yes | Stop or reject serving per explicit design |
| Warm entire product recommendation cache | Usually no | Move to background, use bounded slow-query fallback |
| Wait for optional service to appear in discovery | Not necessarily | Start with that feature unavailable |
| Verify a minimum required schema | App-dependent | Bounded wait then clear error |

Removing an unnecessary task from the critical path can be more effective than raising every timeout. However, moving work to the background requires bounding concurrency and handling user requests arriving before preparation finishes.

## 3. Compute Retry Budgets from Actual Time Consumed

### 3.1. Formula for a Sequential Chain

For `N` total attempts:

```text
T_retry ≤ sum of max durations of N attempts
          + sum of waits between N attempts
          + coordination overhead

If every attempt is capped at the same value a:
T_retry ≤ N × a + d1 + d2 + ... + d(N-1) + overhead
```

If using exponential backoff without jitter:

```text
dk = min(maxInterval, initialInterval × multiplier^(k - 1))
k  = 1, 2, ..., N - 1
```

Treat this as a reliable bound only when `a` truly covers the entire attempt. If an attempt internally performs multiple API calls, hidden retries, or an untimed wait, this calculation is insufficient.

### 3.2. Example Loading One Config Source

Suppose a single source-load attempt is bounded to at most 1,500 ms with no hidden internal retries, and the policy specifies:

```text
Total attempts:       3
Initial interval:     400 ms
Multiplier:           2
Max interval:         1,000 ms

Wait intervals:       400 ms, 800 ms
Attempt durations:    3 × 1,500 = 4,500 ms
Nominal max total:    4,500 + 400 + 800 = 5,700 ms
```

Allocating 7 seconds for this phase leaves 1.3 seconds for coordination overhead and variance. That figure is meaningful only once you confirm the client layer truly terminates an attempt within the bound.

Setting only connection timeout to 1,500 ms does not prove the entire attempt finishes in 1,500 ms. Reading multiple ConfigMaps/Secrets sequentially can also make an attempt last longer than one network call.

### 3.3. Parallel Tasks and Nested Retries

If two independent tasks run in parallel, the critical path tracks the slower task, yet still depends on CPU, connection pools, and queues. Neither add them sequentially nor assume zero resource contention.

If an outer layer tries three times and an inner HTTP client tries three times per outer attempt, one operation can send up to nine network calls. The outer attempt duration must encompass the entire inner retry loop.

Pick one layer to own retries per hop. Document any retries remaining inside the Kubernetes client, HTTP client, LoadBalancer, gateway, or SDK. Do not look only at annotations or operators added by application code.

## 4. Configuring Bounded ConfigMap/Secret Loading

### 4.1. Retry Config Must Be Available Before Remote Reads

The policy used to connect to and read a ConfigMap should not live exclusively inside that same ConfigMap. Place essential parameters in local configuration, environment variables, or a source processed prior to that phase.

The snippet below is an **illustrative local config excerpt** for ConfigMap PropertySource, not a complete bootstrap configuration:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        fail-fast: true
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 400
          multiplier: 2.0
          max-interval: 1000
```

The `spring.cloud.kubernetes.config.retry.*` group provides attempt and backoff bounds; intervals in the example are in milliseconds. Using this mechanism requires `fail-fast` and the retry dependency matching your version. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

For instance, [3.1 branch docs](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html) require `spring-retry` and `spring-boot-starter-aop`; newer branches may specify different starters. Pick dependencies according to your Spring Boot, Spring Cloud release train, and Spring Cloud Kubernetes versions—do not mix examples across branches.

Config Data import or bootstrap must also be configured properly for the chosen version. Adding the properties above does not by itself create a valid Kubernetes client, grant RBAC, or bound every HTTP call in the application.

This snippet bounds source-loading retries; it does not enforce a 7-second phase deadline or a 1,500 ms per-attempt timeout. Those two bounds must be enforced at the corresponding layer based on the chosen loader/client or custom integration.

### 4.2. Fail-Fast and Validation Solve Different Problems

`fail-fast` governs how to react to source loading failures. Validation determines whether the final configuration is complete and valid for serving.

A system can still receive an empty source, pick the wrong profile, or miss a key without manifesting as a connection error. Therefore, validate mandatory properties after merging configuration; do not assume enabling fail-fast checks all business requirements.

For example, a multi-tenant application must refuse to start if the target tenant cannot be determined. Never supply a convenient default that could write into the wrong environment.

For Secret PropertySource, there are separate `spring.cloud.kubernetes.secrets.retry.*` and `spring.cloud.kubernetes.secrets.fail-fast` properties. Enable the API path only when needed and grant appropriate permissions. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html). Do not assume ConfigMap retry settings automatically cover Secret loading.

If choosing to mount Secrets as files, define how the application reads and validates those files. Do not add Kubernetes API retries to a Pod just to handle a config path that never needed the API.

### 4.3. Classify Root Causes Before Increasing Attempt Counts

| Symptom | Assessment direction | Policy to consider |
|---|---|---|
| Kubernetes API timeout or transient server error | Likely transient failure | Few retries with backoff while deadline remains |
| HTTP 403 | Wrong ServiceAccount/RBAC or namespace | Fix permissions/scope; waiting longer usually will not help |
| HTTP 401 or persistent TLS error | Invalid credentials, trust store, or identity | Fix config; do not mask errors with long retry loops |
| Source does not exist | Wrong name or deployment ordering | Wait briefly only if source creation order is intentionally staggered |
| Wrong payload type or missing required key | Config content error | Report validation failure; retrying identical payload fixes nothing |

This is a classification policy to design, not a promise that every version's default retryer categorizes errors per this table. If you need immediate failure on a class of errors, verify customization hooks and actual loader behavior.

Do not grant broader permissions just to make startup "stop failing." Verify exact ServiceAccount, namespace, and resource types first. Log failures by error kind, source, and phase—never Secret contents.

## 5. Split the Startup Budget into Phases

Suppose we choose a lab target: the application reaches serving state within **45 seconds from when the application container begins running**, under defined resource allocations.

An illustrative allocation table:

| Phase | Max allocation |
|---|---|
| JVM and local config preparation | 4 seconds |
| Load mandatory configuration sources | 7 seconds |
| Validate and create Spring context | 10 seconds |
| Initialize mandatory connections/resources | 8 seconds |
| Mandatory minimum warm-up | 6 seconds |
| Headroom for coordination and state finalization | 5 seconds |
| **Total allocation** | **40 seconds** |

This leaves 5 seconds of buffer against the 45-second target. This is a design table; turning it into hard caps requires proper enforcement and task cancellation mechanisms.

Phases such as class loading or synchronous bean creation do not always have a safe API to interrupt at an exact instant. You may need to optimize the startup path, trim mandatory work, monitor progress, or use an appropriate termination mechanism. Do not label something a "hard deadline" if it only logs a warning after running too long.

If multiple mandatory config sources exist, 7 seconds is the total for the entire phase. Do not re-grant 7 seconds separately to each source and still claim total startup stays within 45 seconds.

### 5.1. Remaining Budget Must Be Passed Down

When a step prepares to call another service, compute:

```text
remaining = budget - elapsed
attemptTimeout = min(configuredTimeout, remaining - reserve)
```

If remaining time is insufficient for a useful attempt plus reserve, stop there. Do not start a retry simply because the attempt counter has one left.

**Pseudocode for a phase with custom retries:**

```text
start monotonic clock for budget scope

for each attempt, up to N times:
    compute remaining time for phase and startup
    if insufficient for minimum work and reserve:
        report budget exhausted

    invoke operation with finite timeout within remaining time
    if succeeded:
        finish phase

    if error is non-retryable or this is the final attempt:
        fail with root cause

    compute bounded backoff, add jitter per policy
    if Retry-After present:
        do not schedule earlier than requested time
    if wait time plus minimum work exceeds remaining time:
        stop, do not retry

    perform cancelable scheduled wait

after each phase:
    pass remaining budget to next phase
```

When using built-in loader retry properties, this pseudocode cannot wrap the whole process merely by adding a bean. Config loading may occur before coordinator beans are constructed.

### 5.2. Clocks and Where Measurement Starts

Use a monotonic clock to measure intervals within the same process, such as `System.nanoTime()` in Java. Wall-clock time serves log timestamps, can jump on adjustments, and is unsuitable for internal budget subtraction.

If you start counting only inside `ApplicationRunner`, JVM startup, config loading, and context creation already happened outside the runner's budget. You can use a runner to bound its own startup tasks, but do not call that a bound from container start.

Even starting at the top of `main` omits JVM initialization prior to `main`. When the goal covers the container, correlate against runtime/container timestamps and reserve headroom accordingly.

Never pass raw `System.nanoTime()` values to another Pod. Separate processes do not share the same monotonic clock origin. For cross-service deadlines, design a protocol passing remaining time or controlled deadlines, accounting for network latency and clock skew.

## 6. Serving-Time Retries Need a Separate Budget

A 45-second startup budget is not permission to hold a user request for 45 seconds. Once Ready, each call hop needs timings and policies matching that request's SLO.

Suppose a read-only GET hop has a **1,200 ms** budget. Reserve 150 ms for queuing, target selection, and result handling, leaving 1,050 ms for attempts and backoff.

An illustrative plan:

```text
At most 2 attempts, each at most 400 ms
Jittered backoff capped at max 150 ms
Overhead reserve 150 ms

Calculated total: 2 × 400 + 150 + 150 = 1,100 ms
Remaining buffer against 1,200 ms: 100 ms
```

This bound holds only if actual steps are covered as calculated. If pool waits, DNS, or lower-layer retries sit outside, include them in the budget.

Spring Cloud LoadBalancer can act as a retry layer in the call path. If the application layer already owns retries, you can disable LoadBalancer retries:

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        enabled: false
```

This property does not disable retries in gateways, proxies, or SDKs. See [Spring Cloud LoadBalancer documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

A new attempt should choose a target via the designed discovery/load-balancing path. Seeing an instance in DiscoveryClient does not guarantee it is ready or has capacity at call time; timeouts, appropriate readiness/cache policies, and error handling are still required.

For order creation or payments, a timeout does not prove the server executed no side effects. Retry only when idempotency contracts and server-side deduplication are sufficiently strict; keep the same idempotency key across all attempts of the same operation.

Beyond per-request caps, account for service-wide load. Even two retries per request can cause a large surge when hundreds of Pods hit errors simultaneously. Windowed retry budgets, concurrency caps, and jittered backoff address different dimensions of the problem.

## 7. Coordinating Startup, Readiness, and Liveness

### 7.1. Each Probe Asks a Different Question

| Probe | Operational question | When failure reaches threshold |
|---|---|---|
| Startup | Has the container cleared its designated startup phase? | Container is scheduled for restart per policy |
| Readiness | Is the instance eligible to receive traffic right now? | Pod is marked unready |
| Liveness | Is the process in a state requiring a restart to recover? | Container is scheduled for restart per policy |

When a startup probe is configured, Kubernetes delays running liveness/readiness probes for that container until the startup probe succeeds. See [Kubernetes probe concepts](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Do not point all three at an "everything is fine" endpoint without checking which components inside it make network calls. If a probe calls external services, the probe also has its own timeouts and can add load during outages.

Spring Boot Actuator provides liveness/readiness groups. You can expose additional paths on the main port:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

The corresponding paths are `/livez` and `/readyz`. This requires Actuator, proper health configuration, and kubelet access to the endpoints. See [Kubernetes Probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Keep liveness focused on process vitality. Including a shared dependency in liveness can cause many Pods to restart together when that dependency fails. Readiness should reflect real serving ability and any designed graceful degradation.

### 7.2. Choose the Startup Probe Endpoint by Which End Milestone Needs Protection

Using `/livez` for startup can protect context creation yet succeed before subsequent mandatory startup tasks finish. If protection is needed until those tasks finish, build a dedicated startup marker or use `/readyz` with controlled readiness semantics.

In the example below, `/readyz` succeeds only after mandatory startup completes; it is not forced to wait indefinitely for an optional dependency to recover. Application readiness state updates independently of whether kubelet has started running the readiness probe, so checking that endpoint with the startup probe does not create a circular wait.

**Snippet added to an application container that already has its image and configuration:**

```yaml
ports:
  - name: http
    containerPort: 8080

startupProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 1
  failureThreshold: 18
  successThreshold: 1

readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 3
  timeoutSeconds: 1
  failureThreshold: 2
  successThreshold: 1

livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 1
  failureThreshold: 3
  successThreshold: 1
```

The startup window is estimated as `18 × 5 = 90 seconds`. This is an approximate operational calculation, not a millisecond-exact deadline timer; probe scheduling, initial delay, and response handling time all play a part. Choosing windows is illustrated in [startup probe configuration guide](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In this example, the application target is 45 seconds and the probe allows a wider window to avoid false kills during expected variance. If the application detects budget exhaustion and exits early, it does not wait out the full 90 seconds of probe failures. If startup hangs and internal mechanisms fail to exit, the probe acts as an outer safeguard.

A longer probe window does not justify an infinite retry loop. It merely delays the next restart.

## 8. Rollout Budgets and Restart Durations Are Not Application Budgets

**Deployment-level excerpt:**

```yaml
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
```

`progressDeadlineSeconds` detects when a Deployment stops making progress within the specified window; it is not a 300-second deadline from rollout start to full completion. When exceeded, Kubernetes reports `ProgressDeadlineExceeded`; that condition itself does not trigger automatic rollback. See [Deployment documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

`minReadySeconds` is how long a Pod stays Ready to count as available, not time to build the context. A rollout may span multiple Pod waves, resource waits, image pulls, and drain periods.

For example, a watch command:

```bash
kubectl -n resilience-lab rollout status deployment/order-service --timeout=360s
```

`--timeout=360s` limits how long the CLI command waits. It does not change application retries and does not cancel the rollout when the command stops waiting.

Four numbers in an illustrative configuration can coexist:

| Limit | Example | Scope |
|---|---|---|
| Internal startup target/cap | 45 seconds | Defined and enforced application scope |
| Startup probe window | ~90 seconds | From application container running until probe passes |
| No-progress detection deadline | 300 seconds | Deployment progress |
| Monitoring command wait timeout | 360 seconds | One monitoring CLI session |

Do not derive a composite formula simply by comparing these numbers, since scopes and clock resets differ.

Additionally, one startup failing at 45 seconds does not mean the Deployment tries for only 45 seconds. Kubernetes can restart the container multiple times with backoff. Bounding a release requires policy at the release orchestration layer and clear ownership when progress stalls.

Init containers waiting on dependencies also need their own timeouts and attempt caps. If an init container waits forever, the Spring container's startup probe has not even started and cannot rescue that hang.

## 9. When Updating Configuration After Ready

Configuration Watcher affects already-running applications, so it needs a separate apply/refresh budget. Do not mechanically reuse the startup budget for every change notification.

A refresh design can separate:

1. Read and validate the new snapshot within a finite timeout.
2. Prepare replacement clients or resources under concurrency limits.
3. Publish the new config once preparation succeeds.
4. Drain old resources within a defined period.

If preparation fails, do not report the new revision as applied. Keep the last known good config where business rules allow; for revoked credentials or mandatory security events, deny service per a dedicated policy.

Refreshes can happen concurrently across many Pods. Jittered backoff, event coalescing, and bounded heavy work reduce load peaks; each processing pass still needs a time cap. Increasing pre-notification wait delays does not replace timeouts inside the refresh action itself.

If choosing Pod replacement to apply configuration, cost returns to the startup and rollout path. Include config read time, warm-up, and extra capacity consumed while two Pod generations coexist.

Use Watcher, DiscoveryClient, or client-side load balancing only when they serve concrete needs. If config changes only on releases and Kubernetes Services/DNS cover routing, a leaner architecture cuts wait points and API permissions to manage.

## 10. Measure the Right Phases to Tune the Right Limits

Record timestamps or spans for key milestones:

```text
container_started
main_entered
config_load_started / completed / failed
context_created
mandatory_startup_tasks_completed
readiness_accepting
startup_failed
```

Not every milestone is built into the application; container timestamps come from infrastructure, while the rest may need instrumentation. These names are suggestions, not default Spring Cloud Kubernetes event names.

A useful error log might include:

```text
phase=config-load
source=order-config
attempt=3
elapsed_ms=5680
remaining_ms=1320
outcome=failed
reason=api-timeout
```

Never log Secret values, access tokens, or credential contents. Safe config revisions help correlate logs, but do not put unbounded revision/request IDs into metric labels.

Metrics to observe:

| Suggested metric | What to analyze |
|---|---|
| Time from container start to Ready | Does it properly capture pre-`main` phases? |
| Config load duration and attempt count | Which layer consumes most of the budget? |
| Duration of each mandatory startup task | Are any tasks unnecessary or missing timeouts? |
| Restart counts by cause | Probe too short, app error, OOM, or bad config? |
| Initial vs. retry call counts | Are nested retries or load amplification occurring? |
| Pool wait times and CPU throttling | Are timeouts due to resource starvation or target services? |

Measure under near-production conditions: cold caches, uncached images, realistic CPU requests/limits, concurrent Pod startups, and dependent services under load.

Do not simply sum per-phase p99 percentiles and treat that as the total p99. Measure the total duration distribution, examine correlations across steps, and use per-step limits to build guardrails.

## 11. Hands-On Policy Verification

Practice in a test namespace using non-sensitive data. Prepare an application with Actuator, one mandatory config source, a dependent service with controllable latency, and access to attempt logs/metrics.

### 11.1. Baseline Run: Normal Startup

Set test policy per the examples: max three ConfigMap load attempts, 400/800 ms backoff, 45-second startup target, and ~90-second startup probe window.

Confirm source loading time, context creation time, and startup task times are recorded separately. Verify Ready is published only after mandatory steps finish. Verify probe paths use the right port/path and do not fail merely because auth blocks kubelet.

### 11.2. Transient Error with Recovery

Simulate transient errors on the Kubernetes API or config read path inside a controlled test environment, such as via a client stub or appropriate fault injection; never induce faults on a shared API server.

Verify:

- Observed attempt count matches policy, including the first attempt.
- Wait durations are not multiplied by an unexpected lower-layer retry loop.
- Startup succeeds when the source recovers within remaining budget.
- When no time remains, no new attempt starts merely to burn the remaining counter.

### 11.3. Permission Errors and Payload Errors

Deny the test ServiceAccount read permission on the target source, and confirm error logs distinguish RBAC failures from timeouts. Next, supply a wrong-typed payload or miss a required key.

Do not set a requirement that every loader must stop after one attempt on 403: if the default policy does not classify that way, record the actual attempt count and customize if needed. Mandatory criteria are a bounded chain, clear root cause, and the application staying unready with invalid configuration.

Restore proper permissions and valid payload, and confirm the application recovers through the chosen deployment workflow.

### 11.4. One Slow Startup Task

Simulate a mandatory warm-up step exceeding its allocated budget. Verify the application layer terminates the step, cancels work, and reports failure cleanly.

If the task does not support cancellation, verify clearly that the internal bound is not a hard cap and identify which outer safeguard handles it. Observe the startup probe to ensure no endpoint succeeds prematurely and hands control to liveness before protected work finishes.

### 11.5. Missing Endpoints or Optional Dependency

Leave an optional service with zero discovery instances. The application should not block forever on the startup path waiting for that service to appear.

Verify the affected business path returns controlled errors or uses an approved fallback. If the dependency is genuinely required for every request, readiness and wait budgets must reflect that dependency accurately.

### 11.6. Collect Evidence

The commands below are examples for the practitioner; substitute Pod names for your environment:

```bash
kubectl -n resilience-lab get pods -l app=order-service -w
kubectl -n resilience-lab describe pod <pod-name>
kubectl -n resilience-lab logs <pod-name> -c order-service --timestamps
kubectl -n resilience-lab logs <pod-name> -c order-service --previous --timestamps
kubectl -n resilience-lab describe deployment order-service
```

Correlate Events, container statuses, previous-run logs, and attempt traces. A single "application started" log line is insufficient proof that the Pod is receiving valid traffic through the live serving path.

## 12. Operational Mistakes to Spot

| Limit configuration | Problem caused | Adjustment |
|---|---|---|
| Increasing only `max-attempts` when startup fails | Increases wait time and API load without knowing root cause | Classify errors, measure attempts, recalculate budget |
| Placing retry policy inside the unreachable source itself | Policy unavailable when needed | Move essential connection/read settings to early local config |
| Setting only read timeout | Misses pool waits, DNS, or retry loops | Cover full attempts and overall deadline |
| Planning 3 attempts but configuring 3 extra retries | Total duration and call count exceed design | Specify total attempts explicitly and verify traces |
| Measuring startup from runner and reporting from container | Ignores config loading and context creation | Set accurate milestones and observe pre-runner phases |
| Using liveness to check a shared dependency | Cascading restarts when dependency degrades | Separate process vitality from serving readiness |
| Allowing startup probe to pass while mandatory work remains | Loses protection window too early | Choose an endpoint/marker with matching semantics |
| Treating rollout CLI timeout as application timeout | Monitoring stops while workload keeps running | Design policies at the proper layer |
| Waiting infinitely in an init container | Spring container has not started for probes to act | Set explicit limits on init containers |

An operable configuration must answer clearly: which operation is waited on, at most how many attempts, for what total duration, and who acts when time expires. With Spring Cloud Kubernetes, those answers must connect seamlessly from the very first ConfigMap/Secret read, through Pod Ready state, to service calls and post-startup configuration changes.
