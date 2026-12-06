# Waiting for Application Readiness Before Serving Traffic

A process may have started without yet being able to handle requests safely. A newly created application container may still be loading configuration, opening database connections, warming caches, building indexes, or initializing background processors. If the load balancer sends requests the moment the process exists, users may encounter startup errors, timeouts, or inconsistent results.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, a readiness gate is a critical control point between deployment and serving. The pipeline must confirm the application is ready before the platform places the instance into the traffic-receiving pool. This rule applies to initial creation, rolling updates, canary, blue-green, and recovery after incidents.

## 1. Distinguish “running” from “ready to serve”

A workload can pass through multiple states in its lifecycle:

1. **Created:** the resource has been created and the orchestrator has registered the workload.
2. **Starting:** the process is booting, reading configuration, and initializing components.
3. **Ready:** the application can handle the types of requests it is designed to serve.
4. **Serving:** the instance has been added to the endpoint pool or routing table and can receive traffic.
5. **Draining:** the instance stops accepting new requests while finishing active requests or connections.
6. **Stopped/Unhealthy:** the instance has stopped or is no longer eligible to serve.

Running usually indicates only that the container or process exists. Ready signals serving capability. Serving also depends on the router having received the endpoint update and actually forwarding traffic to the instance.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Starting
    Starting --> Ready: Initialization and checks pass
    Starting --> Unhealthy: Initialization fails
    Ready --> Serving: Endpoint published
    Serving --> Draining: Stop accepting new requests
    Draining --> Stopped: Requests/connections complete
    Serving --> Unhealthy: No longer eligible to serve
    Unhealthy --> Starting: Restart or recover
    Stopped --> [*]
~~~

For example, an API might open its HTTP port immediately after process start while still lacking a database connection pool. If the readiness endpoint returns success simply because the HTTP server is listening, the platform will mark the instance ready too early. Readiness must reflect the actual conditions needed to process requests.

## 2. What is a readiness gate?

A **readiness gate** is a condition that must be met before an instance or release is permitted to receive serving traffic. A gate can be implemented via readiness probes, load balancer health checks, pipeline verification steps, or a combination of those mechanisms.

A good readiness gate answers the question: “If we send a request within this instance's serving scope right now, can the application process it according to its published contract?”

Conditions typically include:

- Required configuration has been read and validated.
- Runtime initialization is complete.
- Serving ports and protocols are ready.
- Essential dependencies for that request type are usable.
- Data schema or version is compatible.
- Required caches or initialization data are in a usable state.
- The instance is registered and routable.
- No maintenance state or initialization lock blocks serving.

Not every application needs all of the conditions above. A read-only API may be ready even if a background worker is not yet running; a message-consuming worker may need to verify the queue and consume permissions without opening a public HTTP endpoint. Gates must match the functions the instance is permitted to perform.

### Readiness is a dynamic signal

Readiness is not checked only once at startup. A serving instance can temporarily lose its ability to accept new traffic—for example, while reloading configuration, under severe overload, or upon losing an essential dependency. When readiness turns false, the orchestrator can stop sending new requests to that instance.

Design state-transition conditions carefully. If readiness is overly sensitive to a flaky dependency, many replicas could be dropped from the pool simultaneously, reducing capacity and spreading the outage. Choose timeouts, failure thresholds, observation windows, and recovery mechanisms suited to the service's characteristics.

## 3. Distinguish startup, readiness, and liveness probes

Three common probes serve different purposes:

| Probe | Question to answer | On failure |
|---|---|---|
| Startup | Has the application finished its startup phase? | Orchestrator keeps waiting or restarts per policy |
| Readiness | Can the instance accept new requests? | Remove instance from endpoint pool |
| Liveness | Is the process still alive and making progress? | Restart container/process per policy |

### Startup probe

A startup probe protects slow-starting applications. While the startup probe has not passed, the platform can defer evaluating readiness and liveness according to platform configuration. This prevents an application needing valid initialization time from being restarted prematurely.

Example: a Java application needs 45 seconds to load libraries, build internal caches, and initialize its framework. A startup probe grants an adequate startup window instead of using a liveness probe with a short threshold that causes a restart loop.

### Readiness probe

A readiness probe determines whether an instance is included to receive new requests. When the probe fails, a platform like Kubernetes typically keeps the container running while marking the Pod unready and removing its endpoint from corresponding Service endpoints.

A readiness probe can check an internal endpoint such as `/health/ready`. The endpoint must return quickly, stay stable, and cause no side effects. It should not run heavy queries or probe every dependency in ways that add load during an incident.

### Liveness probe

A liveness probe detects a hung process or one unable to continue operating. After consecutive failures reach the configured threshold, the orchestrator can restart the container.

Do not use liveness to check all external dependencies. If the database goes down temporarily and every API's liveness fails, the platform may restart replicas en masse even though restarting does not fix the database. That creates startup load spikes and makes recovery harder.

## 4. Designing meaningful health check endpoints

Many applications expose three endpoints or three check levels:

- `/health/startup`: application platform initialization is complete.
- `/health/ready`: the instance can process new requests.
- `/health/live`: the process is alive and not stuck.

Endpoint names are merely conventions. What matters is that contracts and semantics are documented.

### What should readiness check?

A readiness endpoint can inspect internal state updated by initialization:

- Valid configuration is loaded.
- Routers and handlers are registered.
- Connection pool has at least one usable connection if every request requires the database.
- Necessary consumers or clients are initialized if functionality requires them.
- The application is not in maintenance or draining state.

If different request types rely on different dependencies, a single global readiness flag may be too coarse. Status can be separated by capability or endpoint—for instance, read APIs keep serving while writes are temporarily locked. However, routers and clients must clearly understand that contract.

### Check dependencies selectively

Distinguish between:

- **Dependencies required for every request:** may be a readiness condition.
- **Dependencies serving only a secondary feature:** should not make the entire instance lose readiness if core functionality still works.
- **Dependencies that can retry or degrade:** the application can continue partial service with a designed fallback.
- **Dependencies outside your control:** readiness should avoid creating restart loops or removing all capacity when an external party fails.

For example, an orders API needs the primary database to read/write orders, whereas sending email is asynchronous via a queue. If the email provider fails, the API can still accept orders and write events to an outbox. API readiness does not necessarily need to fail just because the email provider is unreachable.

### Fast, safe, and time-bounded checks

Health endpoints are called periodically by multiple components. They must:

- Return results quickly and enforce a timeout.
- Never run full table scans or data-mutating operations.
- Never create orders, payments, or new messages.
- Never expose sensitive details like connection strings, tokens, or stack traces.
- Emit appropriate logs/metrics while avoiding excessive log volume from high probe frequency.
- Behave deterministically when a check does not finish.

An HTTP 200 alone does not prove a service is healthy. The response body and status must genuinely reflect the checked conditions.

## 5. From readiness to routing: how an instance enters traffic

A readiness probe only produces a signal. One or more orchestration components must translate that signal into routing decisions.

Typical flow:

~~~mermaid
flowchart TD
    A[Container/process starts] --> B[Startup check]
    B -->|Pass| C[Readiness check]
    B -->|Not yet| B
    C -->|Pass| D[Mark endpoint Ready]
    C -->|Not yet| E[Do not publish endpoint]
    D --> F[Service discovery / Endpoint controller]
    F --> G[Load balancer / Gateway]
    G --> H[Instance receives new requests]
    H --> I[Continuous readiness monitoring]
    I -->|Loses readiness| E
~~~

Steps can happen asynchronously:

1. The application returns a successful readiness response.
2. The orchestrator updates Pod or instance status.
3. Service discovery or the endpoint controller updates the backend list.
4. Ingress, load balancer, or service mesh receives the change.
5. Proxies update routing tables and connection pools.
6. New requests begin reaching the instance.

Because of state propagation delay, the moment a probe succeeds is not necessarily when the first request hits the instance. The platform must manage propagation and the application must tolerate the transition interval.

### Distinguish health checks across layers

- **Application readiness:** the application can handle requests per contract.
- **Pod/container readiness:** the orchestrator confirms the workload is eligible.
- **Service endpoint readiness:** the endpoint is published to service discovery.
- **Load balancer health:** the backend is deemed eligible by the load balancer.
- **Release gate:** the entire release has passed test conditions to ramp traffic.

Different layers may use different checks. A backend might be marked healthy by a load balancer because a TCP port is open, while the application has not finished initializing data. Therefore, align health check semantics or add gates at the right layers.

## 6. Configuring probes and timeouts

Probe parameters determine error detection speed and tolerance for slow startup:

| Parameter | Meaning | Considerations |
|---|---|---|
| Initial delay | Wait time before the first check | Match expected initialization duration |
| Period | Interval between probes | Balance detection speed and check load |
| Timeout | Max duration for one check | Prevent probes from hanging too long |
| Success threshold | Consecutive passes to enter state | Avoid marking Ready from a transient pass |
| Failure threshold | Consecutive failures to leave state | Avoid dropping an instance over one brief glitch |
| Startup window | Max window for initialization | Must account for probe count and period |

No single set of values fits every application. Measure actual startup and recovery times, then choose thresholds with reasonable headroom. If startup fluctuates widely due to load or cold caches, investigate the cause instead of increasing timeouts indefinitely.

### Kubernetes configuration example

The manifest below illustrates startup, readiness, and liveness probes for an API. Timing values must be tuned using actual application measurements:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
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
      containers:
        - name: orders-api
          image: registry.example/orders-api:1.8.2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example:

- The startup probe allows a longer startup window before liveness/readiness are evaluated.
- Readiness requires two consecutive successes before becoming Ready and three consecutive failures to leave Ready.
- Liveness checks only process vitality.
- `minReadySeconds` requires a Pod to stay Ready for enough time before the Deployment considers it available during rollout.
- `maxUnavailable: 0` requires keeping existing replicas available during replacement, provided the cluster has capacity to create new Pods.

Probes alone do not verify an entire release. The Deployment controller may consider a rollout complete once replicas meet availability conditions, but the pipeline still needs smoke tests and business checks afterward.

## 7. Waiting for readiness in rolling updates

In a rolling update, the new version is launched in batches. Only new instances that pass readiness count toward the serving pool and allow replacement to continue under orchestrator policy.

For example, a service with 3 replicas:

1. Keep 3 old replicas serving.
2. Create one new replica.
3. Wait for startup and readiness probes to pass.
4. Wait for stabilization per `minReadySeconds` if configured.
5. Let the controller terminate one old replica per rolling policy.
6. Repeat until all 3 new replicas are serving.
7. Run smoke tests and release verification.

If a new replica fails readiness, the controller should not continue replacing all old replicas. The pipeline must detect a stalled rollout, collect events/logs, and halt or roll back per policy.

### Availability during rollout

Parameters such as `maxSurge` and `maxUnavailable` control how many instances can run extra or be temporarily absent during updates. They must fit cluster capacity and service load tolerance.

- High `maxSurge` can speed up rollout but requires extra resources.
- High `maxUnavailable` reduces extra resource needs but lowers serving capacity.
- `maxUnavailable: 0` preserves available replica count, but requires enough room to spin up a new instance before terminating an old one.

Do not set these values by habit alone. Factor in startup time, resources, minimum replica count, and production load.

## 8. Waiting for readiness in canary and blue-green

### Canary

Canary brings the new version into service for a small percentage of traffic. Readiness of the new instances is the first condition; afterward, the release must pass an observation window with live traffic.

Example workflow:

1. Deploy canary without sending traffic yet.
2. Wait for all canary instances to pass readiness.
3. Run smoke tests directly against canary or via a test route.
4. Shift a small percentage of traffic.
5. Monitor error rate, latency, saturation, and business metrics.
6. Increase traffic if thresholds pass; otherwise, stop canary and shift traffic back to the stable version.

Readiness indicates an instance can serve; it does not prove the new version behaves properly under real traffic. These two gates complement each other.

### Blue-green

In blue-green, the green environment is deployed and verified independently while blue continues serving. Green must pass readiness, smoke tests, and integration checks before the router shifts traffic.

After cutover, continue observing green. If errors appear, traffic can be shifted back to blue as long as data and dependencies remain compatible. Readiness does not replace schema compatibility or rollback capability checks.

## 9. Release-level verification before opening traffic

A release may span multiple replicas. Having all replicas Ready is a necessary condition, yet sometimes insufficient to open traffic for the whole release.

Release-level gates can include:

- All desired instances are Ready and available.
- Image digest and config revision match the release record.
- Service endpoints or routes are published.
- Smoke tests succeed through a path close to real clients.
- Database, cache, and message broker connections meet conditions.
- API contracts and key business flows function.
- Migrations are compatible with coexisting old and new versions.
- Metrics do not breach alert thresholds right after receiving traffic.
- No unresolved security errors or blocking policies exist.

Pipelines should distinguish deployment status, readiness status, and accepted release status:

| Status | Meaning | Next action |
|---|---|---|
| Deployed | Artifact installed in environment | Wait for initialization |
| Ready | Instance can accept requests | Run smoke tests |
| Available | Instance stays Ready per controller condition | Continue rollout |
| Verified | Release checks and business flows pass | May open/increase traffic |
| Promoted | Release receives target traffic scope | Post-release monitoring |
| Failed/Blocked | A gate failed | Stop, investigate, or roll back |

## 10. When an application fails readiness

Readiness failure is not always a probe bug. Investigate the root cause at the right layer:

- **Misconfiguration:** missing variable, wrong type, wrong endpoint, or bad secret reference.
- **Slow initialization:** migrations, cache warm-up, or data loading taking too long.
- **Dependency failure:** database, broker, or identity provider unreachable.
- **Resource pressure:** insufficient CPU/memory, OOM, or CPU throttling.
- **Incorrect probe:** mismatched path, port, scheme, timeout, or access permissions.
- **Network policy:** probe or application cannot reach a needed component.
- **Faulty readiness logic:** endpoint reports success too early or checks unnecessary dependencies.
- **Schema incompatibility:** new application version cannot read current data.

### Investigation workflow

1. Inspect Pod/container status and the reason it is not Ready.
2. Read orchestrator events, startup logs, and application logs.
3. Call the health endpoint from an appropriate location to inspect the response.
4. Verify port, protocol, timeout, network policies, and service account.
5. Check dependencies using bounded tests, avoiding extra load.
6. Reconcile config revision, artifact digest, and schema version.
7. Fix the root cause, redeploy, and verify readiness from the start.

Do not raise `failureThreshold` or `timeoutSeconds` merely to make the probe turn green if the application is genuinely not ready. Threshold adjustments must be based on measured startup and recovery times.

## 11. Stopping traffic and safe draining

Readiness also participates in instance termination. When an instance must be replaced or stopped, the system must stop sending new requests and allow in-flight requests to complete.

A typical graceful shutdown sequence:

1. Mark the instance draining or flip readiness to false.
2. Wait for service discovery and load balancers to update endpoints.
3. Stop accepting new connections or requests.
4. Complete in-flight requests within a bounded time.
5. Handle long-lived connections, WebSockets, streams, or background tasks per policy.
6. Flush telemetry and close dependency connections.
7. Exit the process before the termination grace period expires.

Account for propagation delay between readiness, endpoint controller, and load balancer. If a process exits immediately after setting readiness to false, a proxy that has not yet updated may still send requests to the stopped instance.

For message-consuming workers, draining can include stopping consumption of new messages, completing or requeuing in-flight messages, committing offsets/acks at the right moment, and avoiding unintended duplicate processing.

## 12. Integrating readiness gates into CI/CD

Pipelines should orchestrate steps based on actual state, not solely on whether the deploy command returned success.

~~~mermaid
flowchart TD
    A[Build and verify artifact] --> B[Deploy workload]
    B --> C[Wait for startup probe]
    C --> D{Startup passes?}
    D -->|No| X[Stop and collect logs/events]
    D -->|Yes| E[Wait for readiness]
    E --> F{Instances Ready?}
    F -->|No| X
    F -->|Yes| G[Wait for Available and endpoint publish]
    G --> H[Smoke test via route]
    H --> I{Release verification passes?}
    I -->|No| J[Block traffic or roll back]
    I -->|Yes| K[Canary or promote traffic]
    K --> L[Monitor SLOs and business metrics]
    L --> M{Thresholds met?}
    M -->|No| J
    M -->|Yes| N[Complete release]
~~~

A complete pipeline needs:

- Overall timeouts for each gate so it never waits indefinitely.
- Upon timeout, capture status, events, logs, and release metadata.
- Never open traffic while instances are not Ready.
- Run smoke tests after routes are published.
- Increase traffic only when technical and business metrics pass.
- Verified mechanisms to halt rollout and roll back.
- Record startup time, time-to-readiness, and endpoint propagation time.

### Readiness timeout and handling excessive waits

Timeouts must reflect deployment SLAs and application characteristics. When exceeded:

- Halt promotion or traffic ramp-up.
- Keep the stable version serving if rollout strategy permits.
- Gather evidence to classify the failure.
- Decide on bounded retry, configuration fix, redeploy, or rollback.
- Never retry indefinitely, as that can mask startup bugs or exhaust resources.

## 13. Practical example: deploying orders-api

Suppose `orders-api` runs three replicas and depends on PostgreSQL, Redis, and a message broker. Each replica must load configuration, initialize connection pools, and register internal routes.

**Step 1 — Deploy:** the pipeline deploys the new image with three replicas. The orchestrator creates containers and starts the startup probe.

**Step 2 — Startup:** the application reads configuration, verifies secret references, initializes the framework, and registers handlers. The startup probe passes once core initialization completes.

**Step 3 — Readiness:** the application checks required configuration, the PostgreSQL connection pool, and router status. Redis serves a cache path with a fallback, so it does not necessarily cause the entire API to lose readiness when Redis has a brief error. The message broker handles asynchronous processing; the API can still accept orders while the outbox/database functions.

**Step 4 — Publish endpoints:** all three replicas pass readiness. The endpoint controller updates backends; ingress receives the new list. The pipeline waits for propagation and runs smoke tests through the staging hostname.

**Step 5 — Promote:** smoke tests successfully create and query a test order. The pipeline begins a 5% canary, monitoring error rate, p95 latency, database connections, and order creation rate.

**Step 6 — Drain old version:** once traffic shifts completely, old replicas flip readiness to false, wait for endpoints to update, finish in-flight requests, and then terminate.

If a new replica cannot connect to PostgreSQL, its readiness fails. It is excluded from the endpoint pool; the pipeline records events and logs while keeping old replicas serving. The team can fix the secret, network policy, or connection configuration before proceeding.

## 14. Common design mistakes

- **Marking Ready as soon as the process starts:** requests arrive before configuration and dependencies are initialized.
- **Using liveness instead of readiness:** instances restart when they only needed to pause receiving traffic.
- **Checking every dependency in liveness:** an external service outage triggers cascading restarts.
- **Readiness endpoint runs heavy queries:** probes add load when the system is already weak.
- **Probe always returns HTTP 200:** signal fails to reflect serving capability.
- **No startup probe for slow-starting apps:** processes restart before initialization finishes.
- **Timeouts too short or too long:** false state detection or overly delayed removal of bad instances.
- **Opening traffic before endpoint propagation completes:** early requests hit stale or terminated backends.
- **No release-level smoke test:** all Pods are Ready yet routes or business flows still fail.
- **Not draining on shutdown:** in-flight requests are dropped or messages are left half-processed.
- **Not tracking readiness duration:** slow rollouts drag on with no data to pinpoint the cause.

## 15. Checklist before allowing an instance to receive traffic

### Application

- [ ] Startup completes and required configuration is valid.
- [ ] Readiness endpoint accurately reflects serving capability.
- [ ] Liveness checks only process vitality/progress.
- [ ] Dependencies are classified as hard, optional, or fallback-backed.
- [ ] Health checks are fast, time-bounded, and side-effect-free.
- [ ] Readiness updates properly when draining or unable to serve.

### Platform and routing

- [ ] Startup/readiness/liveness probes are configured with proper path, port, and timeout.
- [ ] Unready instances do not appear in the serving endpoint pool.
- [ ] Load balancers/gateways synchronize backend state properly.
- [ ] Appropriate propagation delay and graceful shutdown periods are configured.
- [ ] Rolling policy preserves required capacity.
- [ ] Observability exists for events, probe results, and endpoint states.

### Pipeline and release

- [ ] Pipeline waits for startup, readiness, and availability with finite timeouts.
- [ ] Smoke tests run along a client-like access path.
- [ ] Release verification passes before opening or increasing traffic.
- [ ] Canary has stop thresholds based on technical and business metrics.
- [ ] When a gate fails, pipeline halts promotion and preserves evidence.
- [ ] Rollback plan and post-rollback verification are in place.
- [ ] Startup, readiness, and endpoint propagation times are recorded.

## Conclusion

Waiting for application readiness before serving traffic separates process startup from actual serving capability. Startup probes protect initialization, readiness probes decide whether an instance accepts new requests, and liveness probes detect hung processes needing restarts. These signals must be wired accurately into service discovery, load balancers, and the pipeline.

Instance readiness is a necessary condition; smoke tests and release verification further confirm the behavior of the entire release. When rollout, routing, and draining all respect these states, systems can introduce new versions incrementally, maintain capacity during replacement, and avoid sending requests to unready instances.
