# Coordinating Startup Probes, Readiness Probes, and minReadySeconds

## 1. Why Do These Three Mechanisms Need to Be Coordinated?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

When Kubernetes creates a new Pod, the container may already be running while the application is still initializing. The process might need to load configuration, open connection pools, initialize the runtime, warm caches, or fetch mandatory data. If Kubernetes adds the Pod to the Service too early, live requests will hit a backend that is not yet fit to serve. If probes are misconfigured, kubelet might restart an application that is simply starting slowly, or the Deployment might advance the rollout before Pods are stable.

The three mechanisms address three related but distinct problems:

- **Startup probe** determines whether the application has finished its initial startup phase. Until the startup probe succeeds, liveness and readiness probes do not run for that container.
- **Readiness probe** determines whether the application can accept new requests right now. When readiness fails, the Pod is no longer considered Ready and normal Service endpoints will not select it for new traffic.
- **`minReadySeconds`** specifies how long a Pod must remain continuously Ready before the Deployment counts that Pod as Available. It helps the Deployment wait for a stability window before advancing the rollout.

The most important point to understand clearly is that **`minReadySeconds` does not delay the Ready state and does not prevent the Service from sending traffic to the Pod**. Once readiness succeeds, the Pod can be added to the EndpointSlice and begin receiving traffic after the data plane converges. `minReadySeconds` only affects how the Deployment controller counts Available Pods and advances the rollout.

After this lesson, learners can:

1. Distinguish startup probes, readiness probes, and liveness probes.
2. Explain the exact role of `minReadySeconds` in a Deployment.
3. Design probe endpoints based on actual serving capability.
4. Calculate a startup budget based on initialization and warm-up times.
5. Coordinate readiness with EndpointSlice, Service, and backend registration.
6. Choose `minReadySeconds` aligned with warm-up, flapping, and rollout speed.
7. Combine `minReadySeconds` with `maxSurge`, `maxUnavailable`, and `progressDeadlineSeconds`.
8. Observe Pod Ready status, Deployment Available status, and live traffic.
9. Practice troubleshooting slow-starting Pods, readiness flapping, and stalled rollouts.

## 2. Lifecycle from Container Startup to Deployment Available

A typical sequence:

~~~mermaid
flowchart TD
    A["Pod scheduled / container starts"] --> B["Startup probe runs"]
    B -->|Failure within budget| B
    B -->|Success| C["Startup probe stops"]
    C --> D["Readiness and liveness probes run"]
    D --> E["Mandatory warm-up completes"]
    E --> F["Readiness succeeds"]
    F --> G["Pod Ready condition becomes True"]
    G --> H["Service / EndpointSlice can select endpoint"]
    G --> I["minReadySeconds timer starts"]
    I -->|Ready continuously for duration| J["Deployment counts Pod as Available"]
    J --> K["Deployment can progress / scale old ReplicaSet"]
    D -->|Readiness fails| L["Pod becomes NotReady"]
    L --> M["Endpoint removed from normal ready traffic"]
    M --> D
    D -->|Liveness fails repeatedly| N["Container restart"]
~~~

Steps may overlap or converge with varying delays depending on the cluster and network data plane. The diagram illustrates the logical relationships:

1. The container starts running.
2. The startup probe checks the initial startup phase.
3. Once the startup probe succeeds, kubelet starts the readiness and liveness probes.
4. The application finishes mandatory warm-up conditions.
5. The readiness probe succeeds and the Pod transitions to Ready.
6. EndpointSlice and routing components update according to Ready status.
7. The `minReadySeconds` timer starts once the Pod becomes Ready.
8. If the Pod remains continuously Ready for the required duration, the Deployment counts that Pod as Available.
9. The Deployment can use the Available Pod count to advance the rollout and scale down the old ReplicaSet.

If readiness fails during `minReadySeconds`, the Pod ceases to be Ready; continuous stability time must accumulate again. If the container restarts, the Pod likewise fails the Available condition until it returns to Ready and stays Ready for the full duration.

## 3. Startup Probe: Protecting Slow-Starting Applications

### 3.1. What Does a Startup Probe Do?

A startup probe tells kubelet whether a container has initialized enough to transition to regular health checks. This mechanism protects applications with long or variable startup times.

For example, an application might need to:

- Load and validate configuration.
- Read secrets and certificates.
- Initialize frameworks, routes, and serializers.
- Open connections to mandatory dependencies.
- Load models or large reference datasets.
- Run initial code-path warm-up.
- Initialize thread pools and runtime environments.

While the startup probe has not yet succeeded, kubelet does not run liveness or readiness probes for that container. This prevents the liveness probe from concluding an application is dead simply because it has not finished booting.

When the startup probe fails consecutively up to its configured threshold, kubelet restarts the container. Thus, the startup budget must cover real initialization time while still imposing an upper bound to detect hung applications.

### 3.2. Startup Probe Does Not Mean Readiness

An application may finish process initialization yet still be unfit to handle requests.

For example:

- The HTTP server has bound its port.
- Config and routes are loaded.
- The process can answer a health endpoint.
- A cache holding mandatory policies is still loading.
- The connection pool cannot yet serve business queries.

In this case, the startup probe may succeed, while readiness must still return failure until mandatory warm-up completes.

If all warm-up is part of startup and zero requests can be served before it finishes, the startup probe can cover that entire phase. If warm-up continues after the process starts, separate startup and readiness into two clear signals.

### 3.3. Choosing a Startup Budget

The startup budget is typically estimated from:

~~~text
startup_budget ≈
  process_initialization_time
  + mandatory_startup_work
  + scheduling_and_dependency_margin
~~~

For a startup probe with `periodSeconds` and `failureThreshold`, total allowed time is approximately the product of those two values, plus timeout and probe scheduling effects. This is a design estimate, not an exact hard-clock guarantee.

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

This configuration provides a budget of approximately 150 seconds by probe period. If startup normally takes 90 seconds but p99 is 170 seconds, a 150-second budget may restart some Pods even though the application would eventually finish starting.

Measure multiple times on realistic node types and load levels. Never choose a budget solely from average startup time.

### 3.4. When the Startup Probe Fails

When the startup probe fails to succeed before reaching `failureThreshold`:

- The container restarts per its restart policy.
- Readiness and liveness never get a chance to start if startup has never succeeded.
- The Pod may enter `CrashLoopBackOff` if the failure repeats.
- The Deployment receives no Available Pods to continue the rollout.

Inspect startup logs, events, resource pressure, secrets/configs, and dependencies. Increasing `failureThreshold` only makes sense with evidence that the application needs more time; it does not fix broken configs or deadlocks.

## 4. Readiness Probe: Deciding Whether a Pod Receives New Traffic

### 4.1. What Does a Readiness Probe Do?

A readiness probe checks whether the application can safely process new requests. When the probe succeeds, the container is considered Ready; if other readiness conditions also pass, the Pod Ready condition can become True.

When readiness fails:

- The container is not restarted solely for failing readiness.
- The Pod transitions to NotReady when Ready conditions are no longer met.
- Normal Service endpoints stop treating it as a ready endpoint for new traffic.
- Kubelet continues running the readiness probe to detect when the application recovers.

Readiness can reflect:

- Mandatory warm-up has completed.
- Valid configuration and routes.
- Minimum functional connection pool.
- Required cache or policies are ready.
- The application is not draining.
- Critical dependencies required for key requests are usable.

### 4.2. Readiness Is Not Liveness

A readiness failure means temporarily stopping new traffic. A liveness failure can trigger a container restart.

Do not use readiness to force Pod restarts when an external dependency fails. Do not use liveness to check every dependency, as a database or Redis outage could restart all Pods simultaneously.

A common separation:

| Probe | Question | On failure |
|---|---|---|
| Startup | Has initial boot completed? | Restarts container when exceeding failure threshold |
| Readiness | Can it accept new requests? | Pod becomes NotReady; stops selecting endpoint for new traffic |
| Liveness | Is the process alive and able to self-recover? | Restarts container when exceeding failure threshold |

### 4.3. Readiness Endpoints Should Reflect Serving Capability

Example logic:

~~~text
ready =
  startup_completed
  AND mandatory_warmup_completed
  AND required_configuration_valid
  AND mandatory_pool_usable
  AND NOT draining
  AND NOT fatal_local_error
~~~

This is illustrative logic. Each service must define which dependencies are truly mandatory. If a cache can miss and safely fall back to the database, you do not necessarily have to keep Pods NotReady until the cache is 100% populated.

The readiness endpoint should read internal state maintained by the application, respond quickly, and enforce timeouts. Avoid executing heavy queries against databases or external APIs on every probe invocation.

### 4.4. Readiness Flapping

Readiness flapping occurs when a Pod repeatedly toggles between Ready and NotReady. Causes may include:

- Probe timeout set too low.
- Endpoint checking an unstable dependency.
- Unstable cache warm-up.
- CPU throttling slowing the health handler.
- Connection pool exhaustion under rising load.
- Readiness logic using overly sensitive thresholds.

Flapping causes endpoints to repeatedly enter and leave the Service, creating unstable traffic distribution and hindering Deployment progress.

Remediation:

- Keep fast health endpoints separate from heavy work.
- Choose appropriate timeouts and periods.
- Use `failureThreshold` to avoid reacting to a single transient failure.
- Use `successThreshold` on readiness if multiple consecutive successes are needed before recovery.
- Add hysteresis in readiness logic if input signals are noisy.
- Avoid turning transient dependency errors into NotReady across all replicas when safe fallbacks exist.

## 5. `minReadySeconds`: Stability Window Before Deployment Counts Available

### 5.1. What Does `minReadySeconds` Do?

`minReadySeconds` is a field in the Deployment spec. It specifies how many seconds a Pod must stay continuously Ready without container crashes before the Deployment considers that Pod Available.

Example:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 30
~~~

If a Pod transitions to Ready at time T0, the Deployment only counts it as Available after it remains Ready for at least 30 seconds. If readiness fails during that interval, the Pod does not meet the Available condition; stability time must accumulate anew once the Pod returns to Ready.

`minReadySeconds` helps prevent the Deployment from advancing a rollout past a Pod that barely hits Ready before quickly becoming unstable.

### 5.2. `minReadySeconds` Is Not a Probe

`minReadySeconds`:

- Does not call any health endpoint.
- Does not check databases or caches.
- Does not replace the readiness probe.
- Does not restart containers upon expiration.
- Does not guarantee good business metrics.
- Does not create slow start or ramp traffic by weight.
- Does not wait for cloud load balancers to become healthy unless that status is integrated into Pod readiness through a separate mechanism.

It solely changes how the Deployment controller computes `Available` status from continuous `Ready` status.

### 5.3. Ready and Available Are Different

| State | Meaning | Consumed by |
|---|---|---|
| Container Running | Process is running | Runtime/kubelet |
| Pod Ready | Pod readiness conditions are met | Service endpoint selection and controllers |
| EndpointSlice ready | Endpoint is published as ready per Pod state and policy | Service data plane, proxies/controllers |
| Deployment Available | Pod continuously Ready for `minReadySeconds` | Deployment controller and rollout accounting |

A Pod can be Ready while not yet Available. During this interval, the Pod can still receive traffic through the Service once EndpointSlice and the data plane update.

This is a frequent misconception: **`minReadySeconds` does not create a "no-traffic" window after readiness succeeds**.

### 5.4. What Does `minReadySeconds` Help Detect?

It is useful when:

- An application tends to finish startup and then crash a few seconds later.
- Readiness can flicker positive briefly before a runtime error surfaces.
- The Deployment needs to observe a continuous Ready window before scaling down old Pods.
- You want to reduce the chance of advancing a rollout across newly Ready but unstable Pods.

However, if failures only emerge after several minutes or under specific traffic, a short `minReadySeconds` will not catch them. That requires canary analysis, smoke tests, synthetic transactions, and post-deployment observation.

## 6. Coordinating the Three Mechanisms in a Rolling Update

### 6.1. Order of Operations

A recommended sequence:

1. Deployment creates a new Pod.
2. Container starts running.
3. Startup probe waits for initial boot to complete.
4. When startup probe succeeds, readiness and liveness probes begin.
5. Application completes mandatory warm-up.
6. Readiness probe succeeds.
7. Pod becomes Ready and can enter Service endpoints.
8. `minReadySeconds` begins timing continuous Ready state.
9. Once sufficient time elapses, Deployment counts the Pod as Available.
10. Deployment can scale down Pods in the old ReplicaSet and proceed to the next batch per `maxSurge`/`maxUnavailable`.

If readiness fails during `minReadySeconds`, the Pod ceases to be Ready. The Deployment cannot yet count that Pod as Available; the Service also stops selecting the endpoint for new traffic once endpoint state converges.

### 6.2. Example with Three Replicas

Suppose:

- Deployment has 3 replicas.
- `maxSurge` = 1.
- `maxUnavailable` = 0.
- `minReadySeconds` = 30.
- Startup and warm-up complete in about 60 seconds.

Timeline:

| Relative time | State | Impact |
|---|---|---|
| T0 | Candidate Pod created | New ReplicaSet starts |
| T0–T60 | Startup/warm-up | NotReady; receives no traffic from Service |
| T60 | Readiness succeeds | Pod Ready; endpoint may be added after propagation |
| T60–T90 | Continuously Ready | Pod may receive traffic; Deployment does not yet count Available |
| T90 | `minReadySeconds` met | Pod counted as Available |
| After T90 | Deployment may scale down one old Pod | Rollout advances to next step |

Exact timing of when an endpoint receives traffic still depends on EndpointSlice and data plane propagation. The table is a logical timeline illustrating relationships between states.

With `maxUnavailable` set to 0, the Deployment maintains the policy-required number of Available Pods while waiting for the new Pod to become Available. However, the candidate can receive traffic immediately after becoming Ready; `minReadySeconds` does not guarantee the candidate receives zero traffic for 30 seconds.

### 6.3. If the Pod Loses Readiness Before the Duration Completes

Suppose a Pod becomes Ready at T60, readiness fails at T75, and succeeds again at T82:

- At T75 the Pod becomes NotReady as readiness status updates.
- The endpoint is no longer selected for new traffic once routing updates.
- The continuous stability counter is no longer satisfied.
- When the Pod becomes Ready again, the `minReadySeconds` window restarts.
- The Deployment counts Available only after the Pod remains continuously Ready for the full duration.

This slows the rollout down, but avoids scaling down old Pods based on an unstable candidate.

## 7. Example Deployment YAML Coordinating Startup, Readiness, and `minReadySeconds`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  minReadySeconds: 30
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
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
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

These values are examples and must be tuned per service and environment.

- The startup probe gives a budget of roughly 150 seconds by probe period.
- The readiness probe checks ability to accept new requests.
- The liveness probe checks whether the process is still functional.
- `minReadySeconds` requires the Pod to stay continuously Ready for 30 seconds before the Deployment counts it as Available.
- `maxSurge: 1` allows adding at most one Pod above desired replicas during rollout.
- `maxUnavailable: 0` instructs the Deployment to maintain the desired Available Pod count as the rollout progresses, assuming sufficient cluster resources.
- `progressDeadlineSeconds` sets the time limit the Deployment waits for progress before reporting a stalled rollout.

### 7.1. Contract of the Three Endpoints

The application needs to implement endpoints with distinct semantics:

| Endpoint | Return success when | Should not check |
|---|---|---|
| `/startupz` | Initial boot is complete | Heavy business transactions |
| `/readyz` | Able to accept new requests and mandatory warm-up is met | Every optional dependency |
| `/livez` | Process is responsive and not unrecoverably stuck | Database/Redis/external APIs as the sole condition |

If `/startupz` only checks whether a port is open, the startup probe fails to protect initialization. If `/readyz` only checks whether the process is running, Pods may receive traffic prematurely. If `/livez` queries the database every time, a database incident can restart every container.

## 8. How to Choose `minReadySeconds`

### 8.1. Based on Stability After Readiness

Measure the time from when a Pod becomes Ready until late startup errors or readiness flaps appear. Choose `minReadySeconds` long enough to catch the instability pattern the team wants to prevent before scaling down old Pods.

Do not use `minReadySeconds` to compensate for a faulty readiness endpoint. If Pods report Ready before mandatory caches finish loading, fix the readiness logic.

### 8.2. Balancing Safety and Rollout Speed

`minReadySeconds` too low:

- Newly Ready Pods are counted Available almost immediately.
- Deployment can scale down old Pods early.
- An error happening right after Ready may go undetected before the rollout advances.

`minReadySeconds` too high:

- Slower rollout.
- New Pods hold surge resources longer.
- Overlap duration running old and new versions increases.
- Releases may struggle to finish within short deployment windows.
- Does not guarantee catching errors that only appear after a longer duration than the configured value.

Select duration using real telemetry and risk appetite. An API service with predictable startup can use a short duration; a service with cache warm-up and complex dependencies needs closer observation.

### 8.3. Do Not Confuse `minReadySeconds` with a Canary Soak Period

A Canary soak period is the time spent observing a candidate under controlled traffic and evaluating metrics. `minReadySeconds` is solely how long a Pod must stay Ready before the Deployment counts it as Available.

If you need to wait for a candidate to collect enough request samples or run business metrics for 10 minutes, use a rollout controller, analysis job, or appropriate release gate. Setting `minReadySeconds = 600` does not create a Canary analysis.

## 9. Coordinating with `maxSurge` and `maxUnavailable`

### 9.1. `maxSurge`

`maxSurge` limits how many Pods can exceed desired replicas during a Rolling Update. Surge Pods provide capacity to boot the new version while the old version continues serving.

If startup and `minReadySeconds` are long, surge Pods remain active longer before counting as Available. Ensure sufficient node capacity, quota, IPs, and resources for the overlap window.

### 9.2. `maxUnavailable`

`maxUnavailable` limits how many Available Pods may fall below desired replicas during a rollout.

With `maxUnavailable = 0`, the Deployment requires new Pods to become Available before scaling down old Pods in a way that preserves availability. `minReadySeconds` therefore noticeably impacts how fast the old ReplicaSet scales down.

If `maxUnavailable` is greater than 0, the rollout can accept reducing Available Pods within that limit. This is a trade-off among speed, capacity, and availability.

### 9.3. Capacity Calculation

When designing:

- Count concurrent old and new Pods.
- Calculate CPU/memory requests and limits.
- Calculate connection pools to databases/Redis.
- Account for candidate warm-up load.
- Account for traffic newly Ready Pods can receive before becoming Available.
- Account for headroom if a node or zone is lost.

Do not assume a Pod that is not yet Available receives zero traffic. Once Ready, it can join routing before `minReadySeconds` expires.

## 10. `progressDeadlineSeconds` and Stalled Rollouts

`progressDeadlineSeconds` specifies how long a Deployment waits for progress before reporting `ProgressDeadlineExceeded`. The Deployment controller may continue retrying and updating status; this field does not automatically roll back to the previous revision.

When setting the deadline, account for:

- Scheduling and image pull.
- Startup probe budget.
- Mandatory warm-up.
- Readiness probe detection.
- EndpointSlice and backend registration.
- `minReadySeconds`.
- Time to create and replace Pods per batch.
- Waiting periods caused by quotas or node capacity.

Do not set the deadline shorter than the time needed for a new Pod to finish startup and become Available. Conversely, an overly long deadline delays detection of broken rollouts.

When a Deployment reports `ProgressDeadlineExceeded`:

1. Inspect Deployment conditions and events.
2. Determine whether Pods are Pending, starting, NotReady, or not yet Available.
3. Check startup/readiness/liveness probes.
4. Check warm-up, image pull, quotas, and node capacity.
5. Check `minReadySeconds` and stability windows.
6. Check EndpointSlice/backend registration.
7. Decide whether to fix the root cause, pause the rollout, or roll back per compatibility.

Do not treat `ProgressDeadlineExceeded` as conclusive proof that the new application version is broken. It indicates the rollout made no progress before the deadline; the cause may lie in scheduling, registry, probes, warm-up, or capacity.

## 11. Readiness Gates and Backend Registration

Pod Ready, EndpointSlice ready, and cloud load balancer target healthy are related but distinct states.

### 11.1. EndpointSlice

When a Pod becomes Ready, the EndpointSlice controller can update the corresponding endpoint so the Service data plane selects it. There is latency between the readiness transition and when all proxies/nodes receive the update.

`minReadySeconds` does not wait for EndpointSlice propagation. It does not delay Pod Ready.

### 11.2. Custom Readiness Gates

If the system must wait for an external controller to confirm a condition such as target registration, you can use `readinessGates` with a custom Pod condition:

~~~yaml
spec:
  readinessGates:
    - conditionType: networking.example.com/target-healthy
~~~

A controller must update this condition. Until the readiness gate is True, the Pod Ready condition is not satisfied. This is a different mechanism from `minReadySeconds`.

Do not add a readiness gate unless a controller owns that condition; otherwise, Pods may stay NotReady indefinitely.

### 11.3. Backend Registration

Cloud load balancers may register targets and run health checks after discovering Pods or Nodes. Depending on the integration, targets may require additional time to report healthy.

If target health is mandatory before opening traffic, integrate that signal into readiness or an appropriate rollout gate. `minReadySeconds` does not replace target health checks.

## 12. Warm-up and Slow Start

Readiness decides when a backend can receive traffic. `minReadySeconds` decides when a Deployment counts a backend as Available. Slow start decides how quickly traffic ramps up to an already-healthy backend.

These three do not replace one another:

| Mechanism | Purpose | Directly adjusts traffic weight? |
|---|---|---|
| Startup probe | Waits for initial boot | No |
| Readiness probe | Indicates ability to accept new requests | Indirectly, via endpoint eligibility |
| `minReadySeconds` | Waits for continuous Ready before counting Available | No |
| Load balancer/service mesh slow start | Gradually ramps traffic to new targets over time | Yes |
| Canary analysis | Observes candidate under partial traffic and decides promotion | Can control weight via controller |

If a backend needs cache warm-up before accepting any requests, readiness must return false. If the backend can already serve safely but needs gradual traffic ramp-up to avoid spikes, use slow start at the gateway/load balancer or service mesh.

Do not expose a candidate to full production traffic merely because `minReadySeconds` has elapsed. Use appropriate health checks, smoke tests, and policy gates.

## 13. Common Misconfigured Probe Patterns

### 13.1. Startup Probe Budget Too Short

Symptoms:

- Containers restart during startup.
- Pods enter `CrashLoopBackOff`.
- Deployment has no Available Pods.
- Logs show warm-up still running when the container was restarted.

Investigation:

- Measure p95/p99 startup duration.
- Check node CPU/memory pressure.
- Check image pulls and secret mounts.
- Check dependency initialization.
- Reconfigure `failureThreshold`/period/timeout using data.

### 13.2. Readiness Succeeds Too Early

Symptoms:

- Pod is Ready, yet initial requests fail.
- High latency during the initial phase.
- Cache misses or connection pools not yet ready.
- Smoke tests fail immediately after endpoint publication.

Remediation:

- Include mandatory warm-up conditions in readiness.
- Return success only when the app can actually serve requests.
- Run synthetic requests before opening broad traffic.
- Use slow start if the backend is healthy but needs gradual load ramp-up.

### 13.3. Readiness Checks Dependencies Too Deeply

Symptoms:

- All Pods flip NotReady when the database hiccups.
- Endpoints repeatedly disappear and return.
- Traffic concentrates onto the few remaining Ready Pods.
- Dependency glitches amplify into full outages.

Remediation:

- Check only minimal required dependencies.
- Use short timeouts and circuit breakers.
- Rely on cached dependency status inside the app.
- Provide safe fallbacks for optional dependencies.

### 13.4. Using Liveness to Check Readiness

Symptoms:

- Containers restart when downstream services briefly fail.
- Many Pods restart simultaneously.
- Connections and caches must warm up again.
- Dependency load increases further from restarts.

Remediation: separate `/livez` and `/readyz`. Liveness only detects unrecoverable hung processes; readiness governs traffic.

### 13.5. `minReadySeconds` Mistaken for a Traffic Hold

Symptoms:

- Operators expect Pods to receive zero traffic for 30 seconds after Ready.
- Yet requests reach the Pods during that window.
- Metrics show the candidate receiving traffic before the Deployment counts it Available.

Remediation: if traffic must stay at 0 during observation, use route policies or rollout orchestration to keep the candidate outside the Service/traffic pool until gates pass. `minReadySeconds` only affects Available accounting.

### 13.6. `minReadySeconds` Too High

Symptoms:

- Rollout progresses very slowly despite Ready Pods.
- Old and new replicas coexist for a long time.
- Surge capacity stays occupied.
- Pipelines risk exceeding expected deployment windows.

Remediation: choose an evidence-based stability window; do not substitute it for a canary soak period or business analysis.

## 14. Observing and Diagnosing Rollouts

Observe probe state, Deployment status, and routing together.

### 14.1. Basic Observation Commands

~~~bash
kubectl get deployment orders-api -w
kubectl get pods -l app=orders-api -w
kubectl describe deployment orders-api
kubectl rollout status deployment/orders-api
kubectl get events --sort-by=.lastTimestamp
kubectl get endpointslice -l kubernetes.io/service-name=orders-api -w
~~~

These commands are for observation. Run them against the proper context and namespace for your authorized lab or production environment.

### 14.2. Reading Deployment Status

Fields commonly cross-checked:

- Desired replicas.
- Updated replicas.
- Ready replicas.
- Available replicas.
- Unavailable replicas.
- Conditions and reasons.
- Rollout revision.

Ready replicas reflect Pods that are Ready. Available replicas reflect the Available condition incorporating `minReadySeconds`. If Ready rises while Available lags, Pods may not have stayed Ready long enough or containers may be restarting.

### 14.3. Metrics and Logs to Monitor

| Group | Signal | Question |
|---|---|---|
| Startup | Startup duration, startup probe failures | Are Pods exceeding their boot budget? |
| Readiness | Readiness failures, transition count | Are Pods genuinely ready and stable? |
| Liveness | Restart count, liveness failures | Are processes hanging or restarting repeatedly? |
| Deployment | Ready/Available replicas, rollout duration | Can the controller advance the rollout? |
| Routing | EndpointSlice ready count, target health | Does the routing layer recognize backends? |
| Traffic | Request count by release/Pod | Are Ready Pods receiving traffic too early or in wrong proportions? |
| Quality | 5xx, timeouts, p95/p99 latency | Do requests succeed after Pods take traffic? |
| Capacity | CPU, memory, throttling, pool saturation | Are warm-up and surge causing overload? |

Attach release ID, image digest, and Pod identity to logs/traces to distinguish candidates from stable. Avoid using user/session IDs as high-cardinality metric labels.

## 15. Lab: Coordinating Probes and `minReadySeconds` in a Rolling Update

### Objective

Deploy `orders-api` with startup probe, readiness probe, liveness probe, and `minReadySeconds`. Simulate slow warm-up, readiness flapping, and premature rollout progress to observe the difference between Pod Ready and Deployment Available.

### Prerequisites

- Test Kubernetes cluster.
- Dedicated lab namespace.
- Application exposing `/startupz`, `/readyz`, and `/livez`.
- A mechanism to simulate startup duration and warm-up duration.
- Deployment with 3 replicas.
- Service targeting Pods by label.
- Dashboard or commands to watch Pods, EndpointSlices, and Deployment.
- Distinct stable and candidate images.

### Scenario A — Slow Startup

1. Deploy a version with roughly 90 seconds of startup.
2. Configure the startup probe with only a 60-second budget.
3. Observe container restarts and Pod events.
4. Increase the startup budget to match measured duration.
5. Redeploy and verify startup probe success.
6. Observe readiness/liveness starting only after startup succeeds.

Question: Why does increasing liveness `initialDelay` solve this case less effectively than a startup probe?

### Scenario B — Readiness After Warm-up

1. Set process startup to 20 seconds.
2. Set cache warm-up to last an additional 40 seconds.
3. Startup probe succeeds once process initialization finishes.
4. Readiness continues failing while mandatory cache is unready.
5. Once warm-up finishes, readiness returns success.
6. Observe Pod Ready and EndpointSlice.

Question: Why can a startup probe succeed while the Pod remains NotReady?

### Scenario C — `minReadySeconds`

1. Set `minReadySeconds = 30`, `maxSurge = 1`, `maxUnavailable = 0`.
2. Deploy the candidate.
3. Record when the Pod becomes Ready.
4. Watch EndpointSlice and send test requests right after the Pod becomes Ready.
5. Record when the Deployment increments `availableReplicas`.
6. Force readiness to fail before 30 seconds elapse.
7. Observe the Pod leaving Ready and the Available wait resetting.

Question: Between becoming Ready and becoming Available, can the Pod receive traffic? Why?

### Scenario D — Comparing Rollout Duration

Run these configurations:

- `minReadySeconds = 0`.
- `minReadySeconds = 15`.
- `minReadySeconds = 30`.
- `minReadySeconds = 60`.

Keep startup, warm-up, and replica counts identical. Record total rollout duration, old Pod retention time, and readiness flap counts. Change only one variable at a time so results remain comparable.

### Results Recording Table

| Run | Startup budget | Warm-up | `minReadySeconds` | Pod Ready at | Pod Available at | Rollout completed | Notes |
|---|---:|---:|---:|---|---|---|---|
| A |  |  |  |  |  |  |  |
| B |  |  |  |  |  |  |  |
| C |  |  |  |  |  |  |  |
| D |  |  |  |  |  |  |  |

### Completion Criteria

- Startup probe protects slow-starting applications.
- Readiness succeeds only after mandatory warm-up completes.
- Liveness does not depend directly on external databases or APIs.
- Can distinguish Pod Ready from Deployment Available.
- Demonstrates Pods can receive traffic before `minReadySeconds` finishes.
- Observes readiness failure removing endpoint Ready status.
- Explains the impact of `minReadySeconds` on Rolling Update speed.
- Has metrics and logs to diagnose slow rollouts.

## 16. Pre-Rollout Configuration Checklist

- [ ] Startup probe reflects initial boot phase.
- [ ] Startup budget is based on p95/p99 startup data plus margin.
- [ ] Readiness probe reflects ability to accept new requests.
- [ ] Mandatory warm-up is included in the readiness contract.
- [ ] Liveness only checks whether the process can self-recover.
- [ ] Readiness handler is fast and avoids calling heavy dependencies repeatedly.
- [ ] `failureThreshold`, `successThreshold`, `periodSeconds`, and `timeoutSeconds` are chosen with justification.
- [ ] `minReadySeconds` is set in the Deployment spec.
- [ ] Understood that `minReadySeconds` delays Available, not Ready or traffic.
- [ ] `maxSurge`/`maxUnavailable` fit capacity and availability targets.
- [ ] `progressDeadlineSeconds` covers startup, warm-up, and rollout progress.
- [ ] Can distinguish Ready replicas from Available replicas.
- [ ] EndpointSlice and target health are checked when external routing exists.
- [ ] Readiness gates are used only when a controller updates the custom condition.
- [ ] Slow start or canary analysis is used when traffic control is needed.
- [ ] Readiness flapping and dependency degradation are handled.
- [ ] Appropriate drain and termination grace period are configured.
- [ ] Dashboards exist for probes, rollouts, routing, latency, and error rates.
- [ ] Pause/rollback criteria exist when rollout stalls.
- [ ] Slow warm-up and readiness failures have been rehearsed before production.

## 17. Self-Assessment

Learners complete the lesson when they can accurately explain the relationship among startup probes, readiness probes, and `minReadySeconds`. Learners must be able to pinpoint when an application finishes startup, when a Pod becomes Ready, when its endpoint enters routing, and when the Deployment counts the Pod as Available.

**Mistakes to avoid:** using startup probe instead of readiness; using readiness instead of liveness; letting readiness return success before mandatory warm-up completes; assuming `minReadySeconds` keeps Pods out of Services; using `minReadySeconds` as a Canary soak period; setting `progressDeadlineSeconds` shorter than the startup budget; and assuming a stalled rollout will roll back automatically.

The end result is a Deployment with a well-sized startup budget, readiness reflecting real serving capability, and `minReadySeconds` properly applied to govern rollout pacing. Consequently, Kubernetes receives accurate signals to wait for application startup, admits backends to Services only when ready, and counts Pods as Available only after the defined stability interval.
