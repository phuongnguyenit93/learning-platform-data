# Coordinating Readiness with Warm-Up and Backend Registration

## 1. Why Must Readiness Coordinate with Warm-Up and Backend Registration?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk. When deploying a new version, Pods may already exist and processes may already be running while the application is still unqualified to handle live requests. It might still be loading config, building connection pools, warming caches, JIT-compiling, loading models, or syncing initial data.

If the system marks a Pod Ready too early, Kubernetes or load balancers can route traffic into a backend before warm-up completes. Users experience high latency, timeouts, incomplete responses, or connection errors. Conversely, if readiness waits until after warm-up yet backend registration is slow or governed by its own mechanism, both stages must be tracked to know whether traffic is genuinely permitted to reach the backend.

**Readiness** indicates whether an instance can accept traffic right now. **Warm-up** prepares resources and state so the instance handles requests stably. **Backend registration** adds the instance to the backend list of a Service, ingress, service mesh, or load balancer. All three are closely related, yet none means the same thing.

This lesson focuses on coordinating:

- Process startup and warm-up completion.
- Publishing readiness at the right moment.
- Adding Pods to `EndpointSlice` or service discovery.
- Registering targets with ingress or cloud load balancers.
- Waiting for backends to reach healthy state before ramping traffic.
- Draining and deregistering backends when Pods stop or versions rotate.

After this lesson, learners can:

1. Distinguish startup, liveness, and readiness probes.
2. Design time-bounded warm-up without overloading dependencies.
3. Define criteria for when a Pod is considered ready to serve.
4. Explain the flow from readiness to `EndpointSlice`, service mesh, and cloud load balancers.
5. Detect race conditions across warm-up, readiness, and backend registration.
6. Coordinate readiness with Rolling Update, Blue-Green, and Canary.
7. Design appropriate draining, deregistration, and termination grace periods.
8. Measure warm-up time, registration delay, first request, and traffic quality.
9. Practice Kubernetes deployments with `startupProbe`, `readinessProbe`, and `livenessProbe`.

## 2. Distinguishing Process State, Readiness, and Backend Health

A running process cannot automatically handle requests. Nor does a Ready Pod immediately register across every external routing tier.

A backend lifecycle can be pictured as:

| State | Meaning | Receives Production Traffic? |
|---|---|---|
| Created | Pod created, container not yet running | No |
| Starting | Process starting up | No |
| Warming | Loading config, caches, pools, or data | No |
| Ready | Application satisfies request-serving criteria | Eligible to enter routing |
| Registered | Backend announced/registered with routing tier | Only once that tier's health gate also passes |
| Serving | Backend actively receiving and handling traffic | Yes |
| Draining | Stopped accepting new requests, finishing in-flight ones | No new requests |
| Terminating | Shutting down process/container | No |

In practice, Kubernetes Pod `Ready` conditions, `EndpointSlice` conditions, and cloud load balancer target health are distinct states that converge over time. Never assume that because a Pod just flipped Ready, every gateway, proxy, and load balancer instantly sends traffic to it.

### 2.1. Startup Probe

The startup probe checks whether the application completed initial startup. While the startup probe has not succeeded, Kubernetes does not run readiness or liveness probes for that container.

Startup probes fit applications with long or variable startup times, such as:

- Loading config and secrets.
- Building internal schemas/clients.
- Loading models or rulesets.
- Initializing frameworks and routes.
- Opening mandatory dependency connections.
- Running initial warm-up before the process can even answer health endpoints.

Startup probes prevent liveness from killing valid processes simply because startup takes time. They do not replace readiness: once startup succeeds, the application may still not be ready for traffic.

### 2.2. Readiness Probe

Readiness checks whether the app can serve new requests. When it fails, the Pod is marked NotReady and its endpoint is normally excluded from standard Service traffic.

Readiness may depend on:

- Mandatory warm-up completed.
- Config and routes loaded.
- Connection pools capable of serving.
- Mandatory caches initialized or safe fallbacks ready.
- Application not draining.
- Minimum dependencies required for critical requests available.

Readiness should not synchronously query every external system every few seconds. A flaky dependency can flip all Pods NotReady at once, concentrating traffic onto remaining Pods and causing cascading failures. Check fast local conditions with short timeouts and only dependencies that truly govern serving capability.

### 2.3. Liveness Probe

Liveness checks whether the process remains minimally functional. Upon consecutive failures reaching the threshold, kubelet may restart the container.

Liveness should not depend on databases, caches, or external APIs. If the database goes down, restarting every Pod over liveness failures worsens the outage without fixing the root cause.

A common split:

- Startup: has the app finished mandatory startup?
- Readiness: can the app accept new requests right now?
- Liveness: is the process stuck or unable to self-recover?

### 2.4. Do Not Mechanically Share One Endpoint for Every Probe

A generic `/health` endpoint can force readiness and liveness—despite different semantics—to return identical results. For example, a database error makes `/health` return 500; if liveness uses it, Kubernetes restarts Pods repeatedly even though processes are healthy.

Define separate endpoints or handlers, or at least separate logic per probe type. Exact names matter less than explicit contracts and correct behavior.

## 3. What Work Belongs in Warm-Up?

Warm-up comprises preparatory steps reducing first-request cost or errors. Not every initialization step must finish before Ready. Separate mandatory tasks from background tasks that can run after serving begins.

### 3.1. Configuration and Metadata

Items potentially needed before readiness:

- Reading validated configuration.
- Fetching required secrets and certificates.
- Loading routes, feature flags, and policies.
- Loading tenant lists or required metadata.
- Checking release compatibility settings.
- Initializing internal service clients.

If config is invalid or mandatory secrets are missing, the app should stay NotReady and emit clear alerts. Do not report Ready and let live user requests discover bad config.

### 3.2. Connection Pools

Apps may build pools for databases, Redis, brokers, or HTTP clients. Warm-up can:

- Open an initial set of connections.
- Verify authentication and TLS.
- Confirm connections can execute lightweight checks.
- Initialize prepared statements or client metadata.
- Apply appropriate pool sizes and timeouts.

Avoid opening hundreds of connections from all new Pods simultaneously. During Rolling Updates or scale-outs, synchronized warm-up can trigger a database connection storm. Cap initial pool sizes, stagger Pods, or use connection proxies.

### 3.3. Caches and Reference Data

Cache warm-up may load:

- Product configurations.
- Pricing tables or catalogs.
- Policies and permissions.
- Tenant metadata.
- Frequently accessed lookup tables.
- Routes or mappings needed for requests.

Identify which caches are mandatory. If a cache can miss and fall back safely to the database, Pods can turn Ready before the entire cache warms. If an essential policy table required by every request is missing, Pods must remain NotReady.

Cache warm-up can generate heavy read load. Use batching, rate limits, jitter, appropriate TTLs, and bounded key counts. Avoid having every replica load the entire cache at the exact same instant.

### 3.4. Runtime, JIT, and Models

Some runtimes need time for JIT compilation, class loading, thread pool creation, or serializer setup. AI or analytics services may load models into RAM/GPU.

Internal warm-up routes or synthetic requests can exercise hot code paths. However, internal warm-up requests must:

- Produce zero business side effects.
- Use safe test data.
- Never send real notifications or payments.
- Enforce timeouts and load limits.
- Not inflate business metrics such as successful transactions.

If warm-up takes several minutes, measure p50/p95/p99 and determine upper bounds. Never rely on a long fixed sleep instead of real completion signals.

### 3.5. Work That Can Run After Readiness

Rarely used caches, background reports, or non-essential data can load after the Pod becomes Ready. In those cases, requests need fallbacks and the system must monitor cache hits, misses, and latency.

Decision rule:

- If missing a resource causes requests to fail or return wrong results, hold NotReady.
- If missing a resource only slows requests while safe fallbacks exist, serve and continue background warm-up.
- If background warm-up creates significant load, rate-limit it to avoid competing with live traffic.

## 4. Designing Explicit Warm-Up State

Applications should manage initialization via a simple state machine rather than fixed sleeps.

Example:

~~~text
INIT
  -> CONFIG_LOADING
  -> DEPENDENCY_INITIALIZING
  -> CACHE_WARMING
  -> READY
  -> DRAINING
  -> STOPPED

If any mandatory step fails:
  -> FAILED
~~~

Each step requires:

- Start and completion criteria.
- Timeouts.
- Retry counts and backoff.
- Classification of retryable vs. non-retryable errors.
- Duration metrics.
- Logs carrying release ID and step name.
- Behavior when warm-up exceeds its deadline.

Do not let warm-up retry infinitely. If config is wrong or credentials are invalid, endless retries add load and obscure errors. Separate transient faults from errors needing intervention.

### 4.1. Readiness Flips True Only When Mandatory Conditions Pass

Readiness endpoints should return state derived from application status, for example:

~~~text
ready =
  startup_completed
  AND mandatory_config_valid
  AND mandatory_pool_available
  AND required_cache_initialized
  AND NOT draining
  AND NOT fatal_error
~~~

This is illustrative logic. Every service chooses conditions matching its real request paths. Do not stuff optional dependencies into the readiness expression.

### 4.2. Readiness Must Reflect Current State

A Ready Pod can lose serving capability later—for instance, if a session store becomes unreachable or pools saturate. Readiness must be able to revert to false when the app cannot safely take new requests.

Still, readiness must not flap on brief errors or slow requests. Use timeouts, failure thresholds, hysteresis, or circuit breakers to prevent continuous endpoint churn.

### 4.3. Idempotent and Resumable Warm-Up

If a container restarts mid-warm-up, the app must know which steps to rerun. Warm-up tasks should be idempotent or checkpointed. Avoid duplicating resources, running uncontrolled database migrations, or causing business side effects.

Database migrations belong in dedicated release steps with concurrency control; never run heavy migrations from every replica during readiness warm-up.

## 5. From Readiness to Backend Registration

Once an application turns Ready, orchestration tiers update backend lists. Typical Kubernetes flow:

~~~mermaid
flowchart TD
    A["Container starts"] --> B["Startup probe succeeds"]
    B --> C["Warm-up continues"]
    C --> D["Readiness probe succeeds"]
    D --> E["Pod Ready condition"]
    E --> F["EndpointSlice updated"]
    F --> G["kube-proxy / CNI / service mesh observes endpoint"]
    G --> H["Ingress or cloud LB registers target"]
    H --> I["Target health check passes"]
    I --> J["Traffic gradually reaches backend"]
~~~

Actual flows vary across CNIs, ingress controllers, service meshes, and cloud providers. Some load balancers register nodes and route to NodePorts; others register Pod IPs directly. Some use dedicated controllers to sync target groups. Verify your cluster's exact datapath.

### 5.1. EndpointSlice

Kubernetes uses `EndpointSlice` to represent Service endpoints. Endpoints update based on Pods, Service selectors, and related states. Readiness typically controls endpoint `ready` conditions, omitting unready Pods from normal traffic.

Controllers and data planes take time to observe updates. During convergence, a lag exists between Pod Ready and every node/proxy updating its endpoints.

If a Service configures `publishNotReadyAddresses`, endpoint publication behaves differently. Do not enable this option for standard production traffic without understanding its impact.

### 5.2. Ingress and Service Mesh

Ingress controllers or service meshes watch `EndpointSlice` or other discovery sources to update upstreams. Steps may include:

- Receiving endpoint changes.
- Updating routes/clusters.
- Checking endpoints.
- Syncing config to proxies.
- Retaining or closing old connection pools.

A Pod already Ready whose proxy has not updated yet receives no traffic. Conversely, proxies holding stale endpoints too long can keep sending requests to draining Pods. Monitor actual endpoint and backend states rather than reading Pod conditions alone.

### 5.3. Cloud Load Balancers

Cloud load balancers may need to register targets and wait for health checks to pass before forwarding traffic:

1. Controller detects new Pod/Node.
2. Target registers into target group.
3. Load balancer sends health checks.
4. Target passes healthy threshold.
5. Target enters the serving traffic pool.

Duration depends on provider, target type, interval, timeout, healthy threshold, and health check config. Registered does not equal healthy. Healthy at the LB also does not prove every business route works.

### 5.4. Backend Registration as an Additional Readiness Gate

In some architectures, Pod Ready triggers backend registration, yet actual requirements demand serving only after cloud LBs or service meshes confirm target health. A custom readiness gate or controller can update conditions so Pods count as available only after registration completes.

Readiness gates work only if a controller actually updates the condition. Kubernetes cannot infer cloud LB target health from a custom condition name alone.

Avoid circular dependencies: readiness waiting on LB registration while the LB registers only Ready Pods. Designs must clearly specify which event triggers registration and which admits traffic.

## 6. Distinguishing Pod Ready, Endpoint Ready, and Target Healthy

| State | Who Determines It? | What Is Proven? | What Is Not Yet Proven? |
|---|---|---|---|
| Container running | Kubelet/runtime | Process is running | App can serve requests |
| Startup succeeded | Startup probe | Initial startup complete per endpoint | Optional warm-up or backend registration done |
| Pod Ready | Kubelet and readiness conditions | Pod meets readiness contract | All proxies/LBs updated |
| `EndpointSlice` ready | EndpointSlice controller | Endpoint eligible for normal routing | Cloud LB target is healthy |
| LB target healthy | Load balancer | LB health check succeeded | End-to-end business flows work |
| Serving verified | Synthetic/real traffic and telemetry | Backend actively handles traffic per criteria | All edge cases validated |

A solid release gate combines required signals: Pod Ready, `EndpointSlice` populated, LB target healthy, synthetic requests passing, and error rates within limits.

## 7. Configuring Probes in Kubernetes

The Deployment example below separates startup, readiness, and liveness. Endpoints are assumed to be implemented by the app.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: app
          image: registry.example.com/catalog-api@sha256:APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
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
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Numbers are examples. Here the startup probe allows up to roughly 5 minutes from period and failure threshold, plus timeout/scheduling delays. Calculate budgets from measured warm-up distributions rather than copying sample configs.

### 7.1. Meaning of `minReadySeconds`

`minReadySeconds` requires a Pod to stay Ready for a configured duration before the Deployment marks it `Available`. It avoids promoting a Pod that briefly flips Ready then loses readiness immediately.

`minReadySeconds` does not perform warm-up and does not wait for cloud LBs to become healthy unless that condition is wired into readiness. It inspects only the Ready state observed by the controller.

### 7.2. Meaning of `progressDeadlineSeconds`

`progressDeadlineSeconds` defines how long the Deployment waits for rollout progress before reporting `ProgressDeadlineExceeded`. This signals operators or automation to investigate; Deployment itself does not auto-rollback simply because the deadline expired.

Set the deadline long enough to cover startup, warm-up, registration, and rollout, yet short enough not to hide a wedged release.

### 7.3. Custom Readiness Gates

When waiting on an external controller condition, declare `readinessGates`:

~~~yaml
spec:
  readinessGates:
    - conditionType: networking.example.com/target-healthy
~~~

This is an illustrative custom condition name. A controller must update this condition once target registration/health succeeds. Without a controller, the condition never turns true and Pods stay stuck NotReady.

Use readiness gates when clear integration exists and safety requires that condition. Avoid adding conditions without owners or real necessity.

## 8. Coordinating Warm-Up with Rolling Updates

Rolling Updates create new Pods ahead of or alongside reducing old Pods per `maxSurge`/`maxUnavailable`. Readiness decides whether new Pods count as ready and join the Service.

A typical sequence:

1. Create candidate Pod.
2. Startup probe waits for initial process startup.
3. Application runs mandatory warm-up.
4. Readiness turns true.
5. `EndpointSlice` and proxies update endpoints.
6. Cloud LB or ingress registers and health-checks the target if needed.
7. Target receives traffic.
8. Deployment waits `minReadySeconds` and continues rollout.
9. Old Pods drain per termination flow.

If `maxSurge` is too low, rollouts drag when warm-up takes long. If `maxSurge` is too high, multiple Pods warming up simultaneously can overload databases, Redis, or brokers. Budget capacity for both live traffic and warm-up.

### 8.1. Maintaining Capacity During Warm-Up

Suppose 6 replicas exist and each new Pod takes 90 seconds to load caches. Spawning too many Pods together can overwhelm caches. Options:

- Cap `maxSurge`.
- Limit concurrent warm-ups via semaphores or queues.
- Load caches in rate-limited batches.
- Share prewarmed caches.
- Partition warm-up by shard or tenant.
- Monitor connection pools and database load.

Do not set `maxUnavailable` to 0 and assume capacity automatically holds. If resource quotas or node capacity cannot fit surge Pods, rollouts stall in `Pending`.

### 8.2. Readiness Flapping

If readiness toggles Ready and NotReady due to cache evictions during warm-up or flaky dependencies, Deployments can stall while traffic oscillates.

Specify which mandatory conditions readiness reflects, set proper thresholds and hysteresis, and avoid noisy metrics. For caches that can miss safely, do not turn Pods NotReady merely on transient hit-ratio dips.

## 9. Coordinating with Blue-Green and Canary

### 9.1. Blue-Green

In Blue-Green, the Green pool must complete warm-up and pass health checks before shifting traffic:

1. Deploy Green alongside Blue.
2. Keep Green NotReady during mandatory warm-up.
3. Verify Pod Ready and `EndpointSlice`.
4. Wait for ingress/cloud LB target registration and passing health checks.
5. Run synthetic requests over the real production routing path.
6. Shift partial or full traffic to Green.
7. Monitor error rates, latency, and business metrics.
8. Keep Blue through the rollback window and drain before stopping.

If switching Service selectors immediately when Green turns Ready, account for `EndpointSlice` and proxy propagation delays. Do not delete Blue before proving Green actually receives and serves traffic.

### 9.2. Canary

Canary requires candidates to warm up before receiving experimental traffic. If the initial 1% hits cold caches or unfinished JIT, metrics reflect cold starts instead of release quality.

Use two phases:

- **Warm-up phase:** candidate receives zero user traffic; internal synthetic traffic safely exercises code paths.
- **Canary phase:** candidate receives a controlled fraction of real traffic.

Synthetic traffic must stay separate from business metrics and cause zero side effects. When enabling Canary, inspect backend health and warm-up state for every Pod, not just one sample Pod.

### 9.3. Weighted Registration

Some gateways/LBs let healthy targets ramp weights gradually—for example, 1%, 5%, 10%, 25%, 50%, and 100% across observation windows. Percentages and durations are examples; decisions depend on error budgets, sample sizes, and risk.

If new targets take traffic as soon as healthy thresholds pass, ensure health checks verify mandatory warm-up rather than just process liveness.

## 10. Backend Registration and Slow Start

### 10.1. Why Is Slow Start Needed?

A newly Ready Pod may still have cold caches, warming connection pools, or unoptimized runtime code paths. Sending full traffic immediately can overload the backend within its first minute.

Slow start ramps traffic toward new targets gradually instead of jumping straight to full weight. It helps when targets can serve yet need time to ramp load.

Slow start does not replace mandatory warm-up. If a Pod cannot process requests accurately yet, keep it NotReady; never use slow start to trickle traffic into an unready backend.

### 10.2. Health Checks and Slow Start

Distinguish:

- Health check: is the target eligible to accept traffic?
- Slow start: along what curve should load ramp to a healthy target?
- Readiness: can the app accept new requests?
- Warm-up: which resources and states are prepared before or after Ready?

A target can be healthy while still needing slow start. A NotReady target must not get traffic just because slow start is enabled.

### 10.3. Registration Delay and Target Health

Measure timestamps:

- T0: container starts.
- T1: startup probe succeeds.
- T2: mandatory warm-up finishes.
- T3: readiness succeeds.
- T4: endpoint published.
- T5: LB target registered.
- T6: target healthy.
- T7: first request arrives through LB.
- T8: target reaches expected traffic weight.

The T3–T6 span captures registration/health delay. T6–T8 captures traffic ramping. If T7 happens before T2, either readiness or the registration gate is wrong.

## 11. Preventing Race Conditions at Pod Startup

### 11.1. Readiness Turns True Too Early

Common causes:

- Health endpoint checks only that the process is alive.
- Warm-up runs in the background without updating readiness state.
- Cache objects exist before data is populated.
- Pools initialize with zero active connections.
- App returns 200 before loading policies or routes.
- LB health checks hit a static root path returning 200.

Fix by defining the ready contract around true serving capability and testing endpoints before admitting Pods to Services.

### 11.2. Backend Registers Before App Is Ready

This happens if a cloud controller registers Nodes or Pods on events other than Pod Ready, or a custom registration script fires prematurely.

Verify controllers admit targets into traffic pools only after readiness/health gates pass. Otherwise, keep targets deregistered/disabled until warm-up finishes.

### 11.3. Overly Permissive Load Balancer Health Checks

An endpoint returning 200 just because the HTTP server bound a port does not prove business routes work. Health checks should test a small, fast, meaningful set of conditions.

Avoid running heavy queries or calling multiple dependencies per health check. Have the app update internal readiness state from warm-up/health monitors, and let endpoints simply read that state.

### 11.4. Pod Ready While LB Has Not Updated

Usually this is normal convergence delay. Do not treat it as an immediate failure while within budget. If it exceeds thresholds, check controllers, target group quotas, API throttling, health check paths, security groups, network policies, or registration errors.

### 11.5. Registration Succeeds Yet Traffic Never Arrives

Inspect:

- Service selectors and `EndpointSlice`.
- Ingress routes and upstream configs.
- Target groups/target health.
- Security groups, firewalls, and network policies.
- DNS, NodePort, or Pod IP modes.
- Backend weights/priorities.
- Proxy connection pools.
- Actual client-to-Pod path.

Never conclude registration worked just because the control plane lists the target as added.

## 12. Drain and Deregistration on Pod Termination

Readiness matters not just at startup. When a Pod stops, the app must stop accepting new requests before the process terminates.

A typical sequence:

1. Switch the app to draining state so readiness returns false.
2. Kubernetes updates Pod/`EndpointSlice`; endpoint is no longer marked ready for new traffic.
3. Proxies, ingress, and cloud LBs observe the change and stop routing new requests.
4. Backend waits for propagation/deregistration.
5. In-flight requests and streams finish or close gracefully.
6. Application flushes required state and handles SIGTERM.
7. Process exits before termination grace period expires.

When a Pod is deleted, `EndpointSlice` can mark endpoints terminating and ready false. Still, existing open connections remain; readiness does not automatically close WebSockets, HTTP/2, or TCP connections.

### 12.1. `preStop` and SIGTERM

A `preStop` hook can invoke a command or internal endpoint to enable drain mode, then wait a propagation window. Hooks run before the container receives the stop signal and consume time from the termination grace period.

Shortened manifest example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: app
      lifecycle:
        preStop:
          exec:
            command:
              - /app/bin/drain-hook
~~~

`drain-hook` is an application-provided utility that should be idempotent and timeout-bounded. It tells the app to flip readiness false, stop taking new requests, and wait for drain state. Never assume a hardcoded sleep guarantees every load balancer finished deregistering the target.

### 12.2. Calculating Termination Grace Period

Estimate the budget:

~~~text
terminationGracePeriodSeconds >=
  readiness_and_endpoint_propagation
  + load_balancer_deregistration
  + in_flight_request_drain
  + stream_close_or_reconnect
  + application_shutdown
  + safety_margin
~~~

Intervals may overlap depending on the platform. Measure real timings and verify hooks do not eat the entire grace period before the app can handle SIGTERM.

If LB deregistration delay exceeds termination grace period, Pods get killed while the LB still forwards requests. If grace periods are too long, rollouts or node drains slow down. Coordinate timeouts across app, proxy, and cloud LB.

### 12.3. PodDisruptionBudget

PodDisruptionBudgets limit voluntary disruptions such as node drains. They do not replace readiness, guarantee warm-up, or replace Deployment `maxUnavailable` strategies. Understand which disruptions honor PDBs and align them with real capacity.

## 13. Setting Probe Timeouts and Thresholds

### 13.1. Startup Budget

Measure time from container start until mandatory warm-up finishes across multiple deploys and load levels. Use high percentiles like p95/p99 plus a safety margin to pick the startup budget.

Estimation formula:

~~~text
startup_budget =
  process_startup_p99
  + mandatory_warmup_p99
  + scheduling_and_dependency_margin
~~~

If large caches lengthen warm-up, split loading into batched steps and track progress rather than raising `failureThreshold` indefinitely.

### 13.2. Readiness Interval

Overly frequent probes generate needless check traffic. Overly sparse probes delay noticing when Pods turn ready or lose readiness. Pick period, timeout, and failure threshold based on how fast app state changes and traffic sensitivity.

Readiness handlers must be fast and never block on ongoing warm-up tasks. They should just read state updated by initialization routines.

### 13.3. Liveness Threshold

Liveness should give processes time to self-recover from transient issues. Too-short timeouts during CPU throttling can restart all Pods together. Avoid setting liveness timeout lower than normal health endpoint latency under heavy load.

### 13.4. Multi-Layer Health Checks

Separate health checks may exist at:

- Kubernetes readiness.
- Ingress upstream health.
- Cloud load balancer target health.
- Service mesh outlier detection.
- External synthetic transactions.
- Business-level monitors.

Each layer has distinct goals and thresholds. Avoid conflicting configurations—such as Kubernetes seeing a Pod Ready while the LB marks it unhealthy over a mismatched health path.

## 14. Observability: Measuring Warm-Up and Registration End-to-End

Measure duration and success rate at every stage instead of merely counting Ready Pods.

| Group | Metric | Purpose |
|---|---|---|
| Startup | Process startup duration | Detect slow startups |
| Warm-up | Warm-up duration per step | Find slow cache/pool/model init |
| Readiness | Probe success/failure, transition counts | Detect premature readiness or flapping |
| Endpoint | Time from Pod Ready to `EndpointSlice` update | Measure in-cluster propagation |
| Registration | Target registration latency/failures | Detect slow or broken controllers/LBs |
| LB health | Time to healthy, unhealthy counts | Confirm targets clear health checks |
| Traffic | Time to first request, request rate per target | Verify traffic actually reaches backends |
| Quality | 5xx, timeouts, p95/p99 latency | Catch cold-start regressions |
| Capacity | CPU, memory, pool saturation, cache hits | Assess warm-up overhead |
| Drain | Deregistration duration, active requests at exit | Catch Pods exiting prematurely |

### 14.1. Correlation and Release Metadata

Logs and metrics should include:

- Release ID or image digest.
- Pod name/UID and node/zone.
- Warm-up step.
- Readiness transition timestamp.
- Endpoint/target identity.
- Backend track: stable/candidate.
- Health check result.
- Drain start/end.

Never attach user IDs, session IDs, or raw tokens as metric labels due to cardinality and privacy. Use bounded dimensions like release, namespace, zone, service, and target state.

### 14.2. Alerts and Rollout Gates

Example rollout hold conditions:

- Warm-up p95 exceeds budget.
- Pod Ready yet absent from `EndpointSlice` beyond allowed time.
- Rising target registration failures.
- LB healthy yet synthetic requests fail.
- Error rate or p95 latency spikes after first traffic.
- Readiness flapping exceeds threshold.
- Pods killed before draining completes.

When registration telemetry is missing, never auto-promote based on Pod Ready alone. Missing evidence warrants investigation or holding the rollout.

## 15. Lab Exercise: Controlled Warm-Up and Backend Registration

### Objective

Deploy a catalog service on Kubernetes with separate startup, readiness, and liveness probes. Simulate cache and connection pool warm-up, inspect `EndpointSlice`, and route candidates through a test gateway or load balancer.

### Preparation

- A test Kubernetes cluster.
- A dedicated lab namespace.
- Stable and candidate Deployments.
- A Service selecting Pods by label.
- App endpoints `/startupz`, `/readyz`, `/livez`, and an internal drain endpoint.
- An observable warm-up step.
- Dashboards or commands to inspect Pods, `EndpointSlice`, and target health.
- Gateway/ingress or cloud LB if supported.

### Scenario A — Premature Readiness

1. Deploy an app whose readiness only checks that the HTTP server bound its port.
2. Deliberately make cache warm-up take 30 seconds.
3. Send traffic right after Pod Ready.
4. Record cache misses, latency, and errors during warm-up.
5. Change readiness to return true only after mandatory conditions pass.
6. Repeat and compare first-request latency.

### Scenario B — Slow Registration

1. Deploy a candidate with accurate readiness.
2. Record timestamps for Pod Ready and `EndpointSlice` population.
3. Record when ingress/LB registers the target.
4. Record target healthy and first request hitting the candidate.
5. Compare spans against budgets.
6. If targets stay unhealthy, inspect health paths, networking, and controller events.

### Scenario C — Warm-Up Overloading Dependencies

1. Scale candidate to multiple replicas.
2. Have all Pods load caches and open connection pools simultaneously.
3. Monitor database connections, Redis load, and warm-up duration.
4. Cap warm-up concurrency and add jitter.
5. Repeat to compare peak load and total rollout duration.
6. Pick suitable `maxSurge` and warm-up limits.

### Scenario D — Drain and Deregistration

1. Open long requests or WebSockets to a Pod.
2. Start Pod deletion or rollout.
3. Watch readiness false, `EndpointSlice` updates, and LB deregistration.
4. Verify zero new requests arrive at the draining Pod.
5. Verify existing requests/streams finish or reconnect.
6. Confirm process exits before termination grace period expires.
7. Repeat with an overly short grace period to observe resulting errors.

### Results Table

| Stage | Timestamp | Duration | Success? | Metric / Evidence |
|---|---|---|---|---|
| Container start |  |  |  |  |
| Startup probe success |  |  |  |  |
| Warm-up complete |  |  |  |  |
| Readiness true |  |  |  |  |
| `EndpointSlice` updated |  |  |  |  |
| LB target registered |  |  |  |  |
| LB target healthy |  |  |  |  |
| First request |  |  |  |  |
| Drain start |  |  |  |  |
| Deregistration complete |  |  |  |  |
| Process exit |  |  |  |  |

### Analysis Questions

- Why does a running process not mean a Ready Pod?
- How do startup probe and readiness probe roles differ?
- If warm-up continues after the startup probe succeeds, how should readiness behave?
- Why shouldn't readiness call every external dependency on each probe?
- Does `EndpointSlice` Ready guarantee cloud LB targets are healthy?
- How do you detect a Ready Pod not yet receiving traffic?
- When should you use custom readiness gates?
- Why can't slow start replace mandatory warm-up?
- How do you prevent warm-up from causing a connection storm?
- Why doesn't readiness false automatically close WebSocket or HTTP/2 connections?

### Completion Criteria

- Three probes have distinct semantics and accurate endpoints.
- Pods turn Ready only after mandatory warm-up.
- Evidence confirms `EndpointSlice` updates.
- If using an LB, target registration and healthy states are verified.
- Measured time-to-ready and time-to-first-request.
- Warm-up has timeouts, retry/backoff, and concurrency caps.
- Rolling Updates do not drop capacity past thresholds.
- Drain/deregistration finishes before process kill.
- Dashboards/logs clearly pinpoint slowdowns in warm-up, readiness, or registration.

## 16. Checklist Before Opening Traffic to a New Backend

- [ ] Startup, readiness, and liveness have distinct semantics.
- [ ] Startup probe has enough budget for process startup and mandatory warm-up.
- [ ] Readiness flips true only when the app can serve requests safely.
- [ ] Readiness handlers are fast, timeout-bounded, and avoid repeated heavy dependency calls.
- [ ] Liveness does not depend on databases or external services.
- [ ] Warm-up has listed steps, timeouts, retries, and observable state.
- [ ] Warm-up creates zero business side effects.
- [ ] Warm-up concurrency is bounded to avoid connection/cache storms.
- [ ] Caches have safe fallbacks or are explicit mandatory conditions.
- [ ] Pod Ready is cross-checked against `EndpointSlice`.
- [ ] Ingress/service mesh/cloud LB registration is verified.
- [ ] Targets are healthy before ramping traffic per policy.
- [ ] Synthetic requests create no real transactions and are separated from business metrics.
- [ ] `minReadySeconds` and `progressDeadlineSeconds` align with warm-up/rollout.
- [ ] `maxSurge`/`maxUnavailable` avoid starving capacity or overloading dependencies.
- [ ] Slow start is planned if targets need gradual load ramping.
- [ ] Readiness flips false when draining starts.
- [ ] Deregistration, request draining, and termination grace period are accounted for.
- [ ] WebSocket/gRPC connections have reconnect or graceful shutdown strategies.
- [ ] Metrics cover warm-up duration, registration latency, target health, and first request.
- [ ] Rollback/pause gates exist when registration or health checks fail.

## 17. Self-Assessment

Learners complete this lesson when they can trace the full path from container startup to first request through the backend. Learners must distinguish container running, startup complete, Pod Ready, `EndpointSlice` ready, target healthy, and serving verified. Learners must also identify which warm-up steps are mandatory vs. background, and how to measure registration latency.

**Mistakes to avoid:** returning readiness success as soon as the port opens; using liveness to check databases; assuming Pod Ready means the load balancer already sends traffic; replacing warm-up state with fixed sleeps; enabling slow start for unqualified backends; running synchronized warm-up causing overload; and deleting Pods while LBs or connections still send requests.

The end result is an observable startup and backend registration workflow: applications warm up conditionally, readiness reflects serving capability, routing tiers confirm targets are healthy before opening traffic, and on shutdown backends enter draining, deregister, and finish connections before process exit. As a result, rollouts cut cold-start errors and prevent sending traffic to unready backends.
