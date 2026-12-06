# Choosing Appropriate Failure Thresholds, Check Intervals, and Startup Times

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, health checks help the platform determine whether an instance has started, can accept traffic, or needs to be restarted. In Kubernetes, startup probes, readiness probes, and liveness probes serve distinct goals. Choosing inappropriate `failureThreshold`, `periodSeconds`, `timeoutSeconds`, `successThreshold`, and startup budgets can cause Pods to restart prematurely, receive traffic before being ready, or keep receiving traffic even when the application has failed.

A sound configuration must balance three goals: detecting failures fast enough, not mistaking slow startup or transient dependency incidents for a dead process, and not adding load or disruption while the system is recovering. Probe thresholds must be grounded in actual startup measurements, request processing times, dependency characteristics, and service SLOs.

## 1. Three Probe Types and Kubernetes Actions

| Probe | Question | When Consecutive Failures Reach Threshold | Primary Purpose |
|---|---|---|---|
| Startup | Has the application finished initializing? | Container is restarted | Give applications long or variable startup windows |
| Readiness | Can the instance accept new requests right now? | Pod is marked NotReady and not chosen as a ready Service endpoint | Control traffic entering the instance |
| Liveness | Is the process still working and able to self-recover? | Container is restarted | Detect deadlocks or unrecoverable states |

The three probes do not replace one another. Readiness failure does not automatically restart a container; liveness failure can restart a container; startup probes prevent liveness/readiness from running until the application clears its startup phase.

```mermaid
flowchart TD
    A[Container starts running] --> B[Startup probe]
    B -->|Failure threshold not yet reached| B
    B -->|Succeeded| C[Readiness and Liveness begin]
    C --> D{Readiness passes?}
    D -->|Yes| E[Pod can receive traffic]
    D -->|No| F[Pod NotReady, stops accepting new traffic]
    E --> G{Liveness passes?}
    F --> G
    G -->|Yes| C
    G -->|Consecutive failures reach threshold| H[Restart container]
    B -->|Consecutive failures reach threshold| H
```

### 1.1. Startup Probe

Startup probes target applications needing initialization time, such as loading models, building caches, running safe migrations, reading configs, or establishing initial connections. While the startup probe has not succeeded, Kubernetes does not run liveness or readiness probes for that container.

If the startup probe fails consecutively up to `failureThreshold`, Kubernetes concludes the container failed to start and restarts it. Therefore, the startup probe must allow the maximum reasonable startup duration while still capping it to detect processes hung right from initialization.

### 1.2. Readiness Probe

Readiness probes determine whether a Pod should receive new traffic. When the probe fails, the Pod is marked NotReady and the corresponding endpoint is removed from the Service's ready endpoint set once status propagates through the control plane/dataplane.

Readiness is suited for verifying the application loaded config, opened listeners, initialized routes, and can process assigned request types. It may also check essential dependencies if the application genuinely cannot serve when those dependencies are lost. Avoid placing optional dependencies into readiness, as a minor fault could turn all Pods NotReady together.

### 1.3. Liveness Probe

Liveness probes determine whether a process continues operating in a self-recoverable manner. For example, a health endpoint can detect a deadlocked event loop or a main worker that stopped advancing.

Do not tie liveness directly to databases, caches, DNS, or external APIs if those dependencies can fail independently. If the database goes down, every Pod failing liveness and restarting en masse drops connections, spikes startup load, and can worsen the outage. For dependency faults, readiness is usually more appropriate if instances truly cannot accept requests.

## 2. Meaning of Probe Parameters

| Parameter | Meaning | Effect of Increasing the Value |
|---|---|---|
| `initialDelaySeconds` | Seconds to wait before starting probes | Delays the first check; can miss early faults if set too large |
| `periodSeconds` | Interval between probes | Lowers check frequency and overhead, but slows failure detection |
| `timeoutSeconds` | Maximum duration a single probe may run | Tolerates slower responses, but can delay detecting hung probes |
| `failureThreshold` | Consecutive failures before probe is treated as failed | Reduces flapping, but lengthens failure detection time |
| `successThreshold` | Consecutive successes to return to healthy after failing | Prevents rapid Ready/NotReady toggling, but slows state recovery |
| `terminationGracePeriodSeconds` | Time allowed for container exit upon probe restart or Pod termination, per applicable config | Enables controlled shutdown, but lengthens container replacement time |

Important Kubernetes constraints:

- `periodSeconds` and `timeoutSeconds` default to 10 seconds and 1 second if unspecified.
- `failureThreshold` defaults to 3.
- `successThreshold` defaults to 1.
- For liveness and startup probes, `successThreshold` must equal 1.
- Readiness `successThreshold` may exceed 1 to require multiple consecutive successes before returning the Pod to Ready.
- `initialDelaySeconds` defaults to 0; when using a startup probe, liveness/readiness start only after the startup probe succeeds.

Defaults are not universal recommendations. Tune them to SLOs, load, startup duration, and fault severity.

## 3. Calculating Failure Detection Time from Period and Failure Threshold

`periodSeconds` governs probe frequency; `failureThreshold` governs how many consecutive failures are needed before Kubernetes takes action.

Simple estimate:

\[
T_{detect}\approx failureThreshold\times periodSeconds
\]

This is a planning estimate, not an exact absolute time. A fault can happen right before or right after a probe; probe execution time, kubelet scheduling, and endpoint propagation also affect observed timing. For liveness, reaching the threshold is followed by termination grace period and new container startup.

Liveness example:

- `periodSeconds: 10`
- `timeoutSeconds: 2`
- `failureThreshold: 3`

If the endpoint times out continuously, the failure threshold is typically detected within a few tens of seconds—roughly 30 seconds by the planning formula. The container then begins termination/restart; operators must add that time when evaluating recovery duration.

### 3.1. Choosing `failureThreshold` by Probe Type

| Probe Type | Threshold Strategy | Reason |
|---|---|---|
| Startup | Large enough to cover valid slow startups | Avoid restarting apps just for long initialization |
| Readiness | Balance removing broken Pods fast vs. preventing flapping | Avoid cycling Pods in/out of Service on a single brief blip |
| Liveness | Restart only with evidence the process cannot self-recover | Avoid restart loops during transient dependency or infrastructure faults |

Do not set `failureThreshold: 1` everywhere just for fast detection. A single timeout can stem from CPU contention, GC pauses, network jitter, or a busy kubelet. Conversely, setting thresholds too high lets broken Pods continue receiving traffic longer than needed or keeps hung processes holding resources.

## 4. Choosing `periodSeconds` and `timeoutSeconds`

### 4.1. `periodSeconds`

The check interval controls how often kubelet queries container state.

- Short intervals detect state changes faster, but increase probe volume and app load.
- Long intervals reduce overhead, yet slow readiness reaction when instances recover or start failing.
- Many containers across many Pods sharing identical intervals can create synchronized probe bursts; endpoints must be lightweight and perform no heavy work.

For high-traffic API readiness, a 3–5 second interval can fit if the endpoint is very lightweight and traffic needs relatively fast updates. Liveness can use 10–15 seconds if instant deadlock detection is unnecessary. These are starting points for testing, not rigid standards for all services.

### 4.2. `timeoutSeconds`

Timeouts must exceed normal probe endpoint response times under expected load, yet stay short enough to catch hung endpoints. If readiness calls databases or external APIs, probe latency can get stretched by unnecessary dependencies.

Probe endpoints should:

- Return fast and predictable results.
- Run no large queries, table scans, or multi-service calls.
- Produce no side effects.
- Not depend on user traffic or queue backlogs unless those determine ability to accept requests.
- Enforce internal timeouts shorter than or equal to the probe timeout.

If probe timeout is 1 second yet the endpoint regularly takes 1.5 seconds during GC or high CPU, Pods may fail readiness continuously while normal requests still succeed. If timeout is 30 seconds, the system takes far too long to notice a hung endpoint. Use endpoint response-time histograms and test under load.

## 5. Calculating Startup Budget with `startupProbe`

Startup time should be measured from container process launch until the application is genuinely ready, not just until the TCP port opens. Time-consuming work may include:

- Loading config and secrets.
- Initializing frameworks, dependency injection, and routes.
- Loading models, rules, caches, or reference data.
- Checking schemas or running required initialization steps.
- Establishing connection pools and verifying essential dependencies.

With a startup probe, approximate budget is:

\[
T_{startup\ budget}\approx failureThreshold\times periodSeconds
\]

Example:

```yaml
startupProbe:
  httpGet:
    path: /startupz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
```

The startup budget is roughly `36 × 5 = 180 seconds`. If the app legitimately starts within at most 120 seconds under tested load and resources, a 180-second budget leaves headroom. If startup exceeds 180 seconds, the container restarts per startup probe behavior.

Startup probes start only after the container begins running; they exclude time spent scheduling the Pod, pulling images, or running init containers. Those stages must be observed separately when analyzing rollout duration.

### 5.1. Why `startupProbe` Beats a Large `initialDelaySeconds`

`initialDelaySeconds` delays probes by a fixed window. If the app starts fast, the system still waits out the delay before checking; if the app starts slower than expected, liveness may begin prematurely once the delay expires.

Startup probes check repeatedly until they succeed within the budget. Fast-starting apps complete startup early; slow-starting apps still receive valid time. After startup passes, readiness and liveness begin per their own settings.

Do not use startup probes to mask an infinitely hung app. Budgets should follow real startup distributions, stay bounded, and alert when nearing limits.

## 6. Designing Purpose-Aligned Health Endpoints

Expose separate endpoints for separate purposes:

| Example Endpoint | Probe Used | What Is Checked |
|---|---|---|
| `/startupz` | Startup | Essential initialization completed, config loaded, listener ready |
| `/readyz` | Readiness | Instance can accept its assigned request types right now |
| `/livez` | Liveness | Event loop/process advancing, no deadlock or unrecoverable internal state |

Do not use a single endpoint checking every dependency for all three probes. If `/health` queries database, Redis, Kafka, external APIs, and every secondary component, a dependency fault can make liveness restart every Pod.

### 6.1. Readiness and Dependencies

Include a dependency in readiness only when its absence means the instance cannot serve safely. For example, an order-reading API can still serve cache or certain endpoints when the search service fails; do not mark the entire Pod NotReady if only an optional feature is affected.

For shared dependencies experiencing outages, weigh the impact of every Pod going NotReady together: traffic may shift to another region, cause overload, or wipe out all capacity even when the app could still serve partial requests.

### 6.2. Liveness Must Check Self-Recoverable States

Liveness should detect conditions a restart can actually fix, such as deadlocks or stalled event loops. Do not use liveness to check "all dependencies are healthy." Restarts do not fix database outages, DNS outages, or external service quotas; they only spike new connections and system pressure.

## 7. Choosing Probe Types: HTTP, TCP, Exec, and gRPC

| Type | How It Checks | Best Suited For | Notes |
|---|---|---|---|
| HTTP GET | Calls endpoint inside container | Web/APIs with dedicated health endpoints | Status codes 200–399 count as success; endpoint must be lightweight |
| TCP socket | Attempts connection to port | TCP services lacking an HTTP health endpoint | Proves only that the port accepts connections, not business readiness |
| Exec | Runs command inside container | Specialized local state checks | CPU-heavy commands or frequent process spawns increase overhead |
| gRPC | Calls gRPC Health Checking Protocol | Services implementing a compatible health service | Requires correct port/service config; does not replace business checks |

TCP probes are usually too shallow for APIs: ports can open before routes load or worker pools initialize. Exec probes can help but should not run heavy scripts every few seconds. gRPC probes require implementing the health protocol properly; simply opening the gRPC port is insufficient.

## 8. Kubernetes Configuration Example for a Slow-Starting API

The following illustrates an API needing up to roughly three minutes to start. The startup probe protects initialization; readiness and liveness begin once startup succeeds.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Configuration explanation:

- Startup grants up to roughly 180 seconds via `36 × 5`; a single startup probe success unlocks the remaining probes.
- Readiness checks every 5 seconds; two consecutive failures mark the Pod NotReady. Two consecutive successes return it to Ready, reducing flapping.
- Liveness checks every 10 seconds; three consecutive failures trigger a restart. `/livez` must remain independent of external dependencies.

Values must be validated against startup histograms and load tests of the actual service. `successThreshold: 2` on readiness slows traffic re-admission; that is deliberate for potentially noisy endpoints, though setting it too high prolongs recovery.

## 9. Example: Choosing Thresholds from Startup Metrics and SLOs

Suppose the checkout API has startup metrics from staging and production:

| Startup Percentile | Duration |
|---|---:|
| p50 | 24 seconds |
| p95 | 48 seconds |
| p99 | 75 seconds |
| p99.9 | 105 seconds |
| Verified valid upper limit | 120 seconds |

The team chooses a 180-second startup budget for headroom against cold caches or busy nodes, rather than tightly setting 75 seconds at p99. This limit stays finite and tight enough to catch hung startups.

For readiness, if the endpoint normally responds in 20–80 ms and unready Pods should be detected within ~10–15 seconds, starting with `periodSeconds: 5`, `timeoutSeconds: 1`, `failureThreshold: 2` makes sense. For liveness, if deadlocks should be caught within ~30–40 seconds and a brief GC pause must not trigger restarts, `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3` works well.

After deploying, measure actual elapsed time from fault injection until Pod NotReady or container restart. If observed reaction lags behind SLO, check probe schedules and endpoints before shrinking thresholds. If restarts spike during peak hours, check probe timeouts and CPU throttling before concluding the application died.

## 10. Preventing Flapping, Restart Loops, and Cascading Failures

### 10.1. Readiness Flapping

Readiness flapping happens when Pods toggle Ready/NotReady repeatedly due to unstable health endpoint results. Common causes:

- Probe endpoints depend on a flaky service.
- `timeoutSeconds` is too low for real latency under high load.
- `failureThreshold` is too small.
- Probe endpoints run heavy queries or contend for connection pools with real requests.
- Readiness checks an optional component that does not govern overall request serving.

Fixes include keeping endpoints lightweight, bounding internal timeouts, picking appropriate thresholds, separating essential vs. optional dependencies, and tracking state transition counts.

### 10.2. Liveness Restart Loops

If liveness is overly sensitive, a bout of CPU throttling or a database outage can fail all Pods together. Kubernetes restarts containers, apps reinitialize en masse, database load climbs, and recovery drags out.

Reserve liveness for unrecoverable process states. When systems need time to ride out dependency outages, let apps retry with backoff and keep liveness stable; readiness can pull instances from traffic temporarily if necessary.

### 10.3. Probes Must Not Become a Load Source

Probes running every second across hundreds of Pods, each calling multiple dependencies, can generate hundreds or thousands of check requests per second. Design O(1) endpoints, avoid large queries, avoid logging every success, and do not substitute probes for synthetic monitoring.

## 11. Health Checks in Rollouts and Autoscaling

Health checks directly govern deployment speed and safety:

| Strategy | Probe Role | Risks to Watch |
|---|---|---|
| Recreate | Admit new version only when startup and readiness pass | If startup budget is too short, new version loops restarts and extends downtime |
| Rolling Update | Readiness determines when new Pods accept traffic; liveness catches broken processes | Overly loose readiness sends traffic early; overly strict stalls rollouts short of capacity |
| Blue-Green | Verify Green readiness before switching routes; keep monitoring post-cutover | Healthy internal probes do not guarantee global routes or external dependencies are healthy |
| Canary | Compare health and metrics by version/cohort before increasing traffic | Aggregate probes mask faults affecting a single route or user cohort |

Probes also impact autoscaling. New Pods may spawn yet remain unready; HPA or autoscalers must distinguish provisioned capacity from actively serving capacity. During long startups, queues or requests can pile onto old Pods while waiting for new ones.

Readiness does not replace SLO metrics. A Pod can pass `/readyz` yet suffer high error rates on one specific API. Canary must combine health checks with error rates, latency, saturation, and business indicators.

## 12. Health Checks at Cloud Load Balancers

Cloud load balancers often run health checks distinct from Kubernetes readiness/liveness. A target may appear healthy at the load balancer while the Pod is NotReady, or vice versa, depending on traffic paths and propagation delays.

When configuring, determine:

- Is the health check targeting nodes, Pods, ingress, or the final application?
- Does the probe path require authentication or special headers?
- What are the load balancer's interval, timeout, healthy threshold, and unhealthy threshold?
- Is deregistration/draining delay long enough for in-flight requests?
- Does healthy status sync consistently with EndpointSlices and ingress?
- Do different regions or target groups use different thresholds?

Avoid pointing load balancers at liveness endpoints when the load balancer needs to gauge ability to accept traffic. Readiness endpoints are usually better suited. Load balancer health checks must be tested alongside Kubernetes probes so the two layers do not make conflicting decisions.

## 13. Practical Process for Choosing Thresholds

1. **Measure startup:** collect p50/p95/p99/p99.9 from process start to true readiness; separate cold starts, warm starts, and high load.
2. **Define failure behaviors:** classify initialization failures, temporary unavailability, deadlocks, and dependency outages.
3. **Design endpoints:** separate `/startupz`, `/readyz`, `/livez`; ensure each answers a single question.
4. **Set startup budget:** use `failureThreshold × periodSeconds` to budget with headroom while staying finite.
5. **Set readiness:** choose period, timeout, and failure/success thresholds matching desired traffic withdrawal and recovery times.
6. **Set liveness:** choose thresholds tolerant of brief pauses yet detecting unrecoverable processes within SLO limits.
7. **Test under load:** inject CPU pressure, GC pauses, dependency outages, and slow startups to observe probe behavior.
8. **Observe post-rollout:** monitor restart counts, readiness transitions, probe latency, startup durations, and per-version errors.
9. **Tune deliberately:** adjust one parameter group at a time, document rationale, and compare before/after.

## 14. Practice Example: Choosing Probes for a Checkout API

Suppose a checkout API has a p99 startup of 75 seconds and a verified worst-case cold start of 120 seconds. It serves short requests requiring the primary database; Redis is optional cache only. The team needs rollouts to withhold traffic until routes and connection pools are ready.

**Startup:** `/startupz` succeeds only after config loads and listeners plus essential connection pools initialize. Choose period 5s, timeout 2s, failure threshold 36, giving roughly a 180-second budget.

**Readiness:** `/readyz` checks the listener, route config, and primary database usability lightly. It does not fail solely on transient Redis disconnects if fallbacks keep serving. Choose period 5s, timeout 1s, failure threshold 2, and success threshold 2 to avoid flapping.

**Liveness:** `/livez` checks the event loop and internal process state without calling the database or Redis. Choose period 10s, timeout 2s, failure threshold 3 to avoid restarting on brief pauses.

**Testing:** inject a brief database outage, CPU throttling, and simulated deadlock in staging. The database outage updates readiness per serving capability without liveness restarting every Pod; the deadlock fails liveness and restarts the container; a 100-second slow startup is tolerated.

**Rollout evaluation:** during Rolling Update, only Ready Pods get traffic; during Canary, track per-version metrics alongside probes. If probes succeed yet checkout error rates rise, stop the rollout via application guardrails instead of assuming health solely from probe endpoints.

## 15. Pre-Production Probe Checklist

### Goals and Endpoints

- [ ] Startup, readiness, and liveness answer three separate questions.
- [ ] Liveness detects only unrecoverable process states.
- [ ] Readiness depends only on real ability to take requests; optional dependencies have proper fallbacks.
- [ ] Probe endpoints are fast, lightweight, side-effect-free, and avoid excessive logging.
- [ ] Probe type (HTTP/TCP/exec/gRPC) matches protocol and goal.

### Thresholds and Timing

- [ ] Startup budget is based on measured p95/p99/p99.9 and cold starts.
- [ ] `failureThreshold × periodSeconds` meets target detection times.
- [ ] `timeoutSeconds` exceeds normal probe latency yet catches hangs quickly.
- [ ] Readiness `successThreshold` prevents flapping without overly slowing recovery.
- [ ] Liveness/startup `successThreshold` equals 1.
- [ ] Termination/restart and readiness propagation delays are factored into rollout times.

### Operations

- [ ] Tested slow startup, dependency outages, CPU pressure, and deadlocks.
- [ ] Tracking restart counts, probe failures, startup durations, and Ready transitions.
- [ ] Cloud load balancer, ingress, and Kubernetes probes align in goals and thresholds.
- [ ] Alerts fire on prolonged NotReady Pods or restart loops.
- [ ] Can roll back when application faults occur despite passing probes.

Appropriate probe thresholds are not the fastest-detecting values at all costs. They balance failure detection speed, state stability, real startup duration, and service resilience. Keep startup, readiness, and liveness distinct, measure startup by percentiles, calculate budgets via thresholds and periods, and verify behavior in real rollouts.
