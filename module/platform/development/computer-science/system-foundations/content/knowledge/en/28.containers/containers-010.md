# Difference Between a Running Container, a Ready Service, and a Healthy Application

When deploying applications with containers, seeing a status of `running` is frequently mistaken for meaning the application is operating normally. In reality, a container can be running while the application process is still initializing, has not opened its serving port yet, cannot connect to a database, or is failing every incoming request. Conversely, an application might still handle some requests even while an auxiliary component is degraded.

Three concepts must be distinguished:

- **Running container (`running`):** the container's main process has not exited and the runtime is keeping the container in the running state.
- **Ready service (`ready`):** the application has finished required startup steps and can receive and process the kind of traffic routed to it right now.
- **Healthy application (`healthy`):** the application is operating within acceptable bounds against defined health criteria, such as throughput, errors, latency, and the state of critical functions.

These three concepts are related, but none substitutes for the others. The runtime tracks container state; orchestrators or load balancers use readiness signals to decide where to send traffic; applications and monitoring platforms combine multiple signals to assess overall health. Distinguishing these signals cleanly avoids sending traffic to unready instances, restarting an app that is merely waiting on a dependency, or overlooking business failures just because the container is still running.

## 1. What Does the `running` State Alone Tell Us?

A container is an execution environment isolated via OS mechanisms such as namespaces and cgroups. The runtime creates the container, sets up the filesystem, networking, and resource limits, and launches the configured main process.

In Docker, container lifecycle states typically include `created`, `running`, `paused`, `restarting`, `exited`, and `dead`. When a container is `running`, its main process still exists from the runtime's perspective. That does not prove the application finished initialization or is handling requests correctly.

For example, a web server process might start first and only afterward:

1. Read configuration and secrets from the environment.
2. Load schemas, caches, or initial data.
3. Establish connections to databases and message brokers.
4. Initialize connection pools, workers, and internal queues.
5. Register HTTP routes and begin accepting requests.

During the window between process launch and application readiness, the container is already `running`. If a load balancer sends requests immediately, users may see 5xx errors, timeouts, or incomplete responses.

Another case is when the main process stays alive while a critical worker has died or hung. If a program uses a supervisor keeping PID 1 alive, the container remains `running` even though actual functionality has stopped. Therefore, observing the process is necessary, but insufficient to evaluate the service.

### 1.1. Container Lifecycle vs. Health Status

Docker separates container lifecycle state from health status produced by a health check command. When a container image declares `HEALTHCHECK`, Docker can display health states such as:

- `starting`: currently in startup period or no check has succeeded yet.
- `healthy`: most recent check succeeded per health check rules.
- `unhealthy`: consecutive failed checks reached the configured threshold.

A container can simultaneously have lifecycle state `running` and health status `starting`, `healthy`, or `unhealthy`. A health check only indicates what the check command returned; it does not prove every business function works.

Example:

| Container state | Health status | Possible interpretation |
|---|---|---|
| `running` | `starting` | Process is initializing or has not passed a check yet |
| `running` | `healthy` | Health check passed; real functional quality still needs monitoring |
| `running` | `unhealthy` | Process is still running, but health check failed consecutively |
| `exited` | Health status no longer updating | Main process exited; check exit code and logs |

In Docker Engine, `unhealthy` alone does not automatically restart the container. Standard restart policies react to containers stopping or exiting, not merely a health check reporting `unhealthy`. An external deployment system may watch health status and act on it, though that behavior must be explicitly configured.

## 2. What Does It Mean for a Service to Be Ready for Traffic?

**Readiness** answers the question: *If a request is sent to this instance right now, can it serve that type of request properly?*

A service can be running yet unready because:

- Migrations or mandatory data initialization have not finished.
- Configuration or certificates have not finished loading.
- Connections to mandatory dependencies have not been established.
- Connection pools or workers are not ready.
- Internal queues are full and cannot accept more work.
- It is shutting down gracefully and must stop taking new requests.

Readiness is typically the signal load balancers or orchestrators use to add or remove an instance from the pool of traffic targets. If an instance is not ready, the system should stop routing new requests to it while letting the process keep running to finish initialization or recover.

Readiness does not require every dependency to be in perfect shape. A service might still handle core capabilities when a non-essential auxiliary system is disrupted. Readiness rules should reflect actual serving capability and the criticality of each dependency.

### 2.1. Readiness vs. Liveness

Two signals are often confused:

- **Liveness** asks: is the process still alive and able to make forward progress? If liveness fails persistently, the orchestrator may restart the container.
- **Readiness** asks: should this instance receive new traffic right now? If readiness fails, the system normally removes the instance from serving endpoints without restarting the container.

For example, an application is waiting for a database to recover. It is still running properly and will reconnect once the database comes back. While waiting, readiness can report unready to avoid routing more requests to the instance. Liveness stays healthy because the process is not hung and can recover. If liveness also directly checked the database, all instances might get restarted at once when the real root cause is the database service.

### 2.2. Startup Probes Protect Initialization

Some applications need long startup times to load models, read large datasets, or initialize runtimes. A **startup probe** lets the orchestrator wait until initialization finishes before applying regular liveness and readiness checks.

Startup, readiness, and liveness serve distinct purposes:

| Signal | Question | When failing |
|---|---|---|
| Startup | Has the app finished initializing? | Keeps retrying within limits; if threshold exceeded, container is restarted |
| Readiness | Can the instance accept new requests? | Removes instance from traffic-receiving endpoints |
| Liveness | Is the process healthy enough to keep running? | Restarts container per orchestrator policy |

An application may be in startup while the container is already running. Once startup passes, readiness determines whether the instance can take traffic. During operation, liveness continues catching wedged or unrecoverable processes.

## 3. What Does a Healthy Application Mean?

**Application health** is a broader assessment of whether an application meets operational and business criteria. A health endpoint returning HTTP 200 is only one specific measurement. If an endpoint only checks whether the HTTP server responds, it might succeed even when payments, data queries, or queue processing are broken.

Application health can be viewed across multiple dimensions:

- **Serving capability:** do critical routes respond and complete work?
- **Latency:** are response times within desired bounds?
- **Error rate:** is the count or rate of failed requests below threshold?
- **Dependencies:** are databases, caches, brokers, or external services serving required operations?
- **Resources:** are CPU, memory, file descriptors, threads, and queues free of exhaustion?
- **Business correctness:** do data and processing outputs satisfy key invariants?

Not all of these criteria belong in a health check running every few seconds. An overly broad check can trigger false alarms, pulling instances out of traffic even while they still serve most features. An overly narrow check easily reports healthy when a core feature is broken.

Distinguish between:

- **Fast, stable health checks:** verify conditions needed to decide traffic routing or restarts.
- **Operational monitoring:** track latency, error rate, saturation, resources, and dependencies.
- **Synthetic checks:** run representative end-to-end business flows externally to verify user experience.
- **Data correctness checks:** verify invariants, reconciliation, or consistency on an appropriate schedule.

An application can be ready yet degraded: it serves most requests, while latency is elevated or a secondary feature fails. A degraded state should be recorded and alerted by impact severity rather than automatically treating every degradation as grounds for a restart.

## 4. How Do These Signals Work Together?

The relationship among running, readiness, and health can be illustrated through scenarios:

| Scenario | Container running? | Ready? | Overall health |
|---|---|---|---|
| Process just started, loading data | Yes | No | Initializing |
| App operating normally, full serving capacity | Yes | Yes | Healthy |
| App running, mandatory dependency temporarily unreachable | Yes | Likely no | Degraded or unhealthy depending on feature |
| Process alive but deadlocked, not handling requests | Yes | No | Unhealthy |
| Instance draining for graceful shutdown | Yes | Not taking new traffic | May remain healthy while finishing in-flight requests |
| Main process has exited | No | No | Inactive |

This table is a conceptual model. How a given platform displays exact status depends on configured probes, health checks, orchestrators, and routing rules.

A typical deployment flow:

~~~mermaid
flowchart TD
    A["Runtime creates container"] --> B["Main process runs"]
    B --> C["Application initializes"]
    C --> D{"Startup complete?"}
    D -->|"No"| E["Wait / check startup"]
    E --> D
    D -->|"Yes"| F{"Readiness passing?"}
    F -->|"No"| G["Do not send new traffic"]
    G --> F
    F -->|"Yes"| H["Add instance to traffic pool"]
    H --> I["Monitor readiness and liveness"]
    I --> J{"Liveness fails persistently?"}
    J -->|"Yes"| K["Restart container"]
    J -->|"No"| L{"Readiness still passing?"}
    L -->|"No"| G
    L -->|"Yes"| H
~~~

During serving, readiness can flip from passing to failing if an instance becomes overloaded or loses a mandatory dependency. Once serving capability returns, readiness can flip back to passing and the instance rejoins the traffic pool. Liveness should fail only when a process cannot make progress and a restart has a chance of fixing it.

## 5. Health Checks in Docker

Docker supports declaring `HEALTHCHECK` in a Dockerfile or configuring it at container creation. The health check command runs periodically inside the container; exit code 0 marks the check successful, while a non-zero exit code marks it failed.

Dockerfile example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD node healthcheck.js

CMD ["node", "server.js"]
~~~

In this example, `healthcheck.js` can send an HTTP request to an internal check endpoint and exit 0 when healthy. Parameter meanings:

- `--interval`: time between periodic checks.
- `--timeout`: maximum wait for one check.
- `--start-period`: startup window during which initial failures are not counted as normal failures; a single success during this window ends startup grace handling.
- `--retries`: consecutive failures before transitioning to `unhealthy`.

The check command must exist in the image and avoid relying on uninstalled tools. In minimal images, use the language runtime or a small bundled binary rather than assuming `curl` is installed.

Docker health status helps operators observe check outcomes. It does not automatically remove the container from every load balancer, block clients from sending traffic, or restart the container simply because status is `unhealthy`. Integrate with your deployment system or load balancer if you want this signal to drive traffic routing or recovery.

### 5.1. Health Checks and Startup Ordering in Docker Compose

Docker Compose can use one service's health status as a startup condition for dependent services. Example:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    build: .
    depends_on:
      database:
        condition: service_healthy
    ports:
      - "8080:8080"
~~~

Compose waits for the database health check to pass before starting the API service under `service_healthy`. This partially solves initial startup ordering, though the application must still handle reconnecting if the database drops later. Initial startup conditions do not provide ongoing client readiness.

## 6. Readiness, Liveness, and Startup Probes in Kubernetes

Kubernetes provides three main probe types for containers:

- `startupProbe`: determines whether the application has finished starting.
- `readinessProbe`: determines whether the container is ready to serve requests.
- `livenessProbe`: determines whether the container needs to be restarted.

When a readiness probe fails, the Pod is marked not Ready and is normally excluded from Service ready endpoints. The container can keep running. When a liveness probe fails past its threshold, `kubelet` restarts the container per policy. Startup probes give slow-starting apps enough time before liveness and readiness probes take effect.

Configuration example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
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
          image: example/orders-api:1.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 10
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example, the startup probe allows up to roughly 300 seconds of consecutive failures before deeming startup failed (30 attempts every 10 seconds, excluding probe execution time). Once the startup probe succeeds, readiness and liveness probes begin running. Readiness runs more frequently to keep traffic eligibility up to date; liveness uses its own threshold to avoid restarting on transient blips.

The endpoints in the example should have distinct semantics:

- `/health/startup` succeeds when mandatory initialization is complete.
- `/health/ready` succeeds when the instance can accept new requests.
- `/health/live` succeeds while the process can continue operating.

Kubernetes also supports TCP socket, `exec` command, and gRPC probes depending on version and settings. Pick the probe type matching how the application exposes its serving status. Do not reuse one endpoint for all three purposes if success criteria differ.

### 6.1. Pod Readiness and Services

In Kubernetes, readiness probes are configured per container, while the `Ready` condition is aggregated at the Pod level alongside related conditions. A Service selects eligible endpoints via `EndpointSlice`; Pods that are not `Ready` are normally excluded as ready traffic targets of the Service.

This implies:

- A container can be `Running` while the Pod is not `Ready`.
- A Pod can be `Running` without appearing as a ready endpoint of the Service.
- When readiness fails, the Pod can keep running to recover or wait for dependencies.
- When readiness recovers, the Pod can be added back to the Service endpoint set.

Readiness probes do not replace client-side timeouts and retries. While an endpoint transitions states, in-flight requests, open connections, or traffic via alternate network paths may still exist. Applications must support graceful shutdown, connection draining, and client-side error handling.

## 7. Designing Meaningful Health Endpoints

A good health endpoint needs a clear contract: what it checks, which components it depends on, maximum response time, and what action follows failure.

For example, three checks can be separated:

| Endpoint | Criteria | Purpose |
|---|---|---|
| `/health/startup` | Config, schemas, caches, and mandatory resources initialized | Allows transitioning to ongoing probes |
| `/health/ready` | Instance can handle critical requests right now | Governs accepting or pausing traffic |
| `/health/live` | Main event loop/worker still progressing, not permanently wedged | Detects cases needing a restart |

Design criteria carefully:

1. **Check actionable conditions.** A failed probe should lead to a useful action such as stopping traffic, waiting for startup, or a controlled restart.
2. **Keep endpoints fast and stable.** Avoid heavy queries, full data scans, or long external call chains on every probe.
3. **Classify mandatory vs. optional dependencies.** If an unimportant sidecar/auxiliary service fails, the app may stay ready with limited functionality.
4. **Avoid dependency loops.** A health endpoint should not depend on the exact overloaded resource in a way that makes the probe fail just from load.
5. **Set sensible timeouts and thresholds.** Overly sensitive probes cause flapping; overly slow probes delay fault detection.
6. **Protect endpoints.** Do not let public endpoints leak config, secrets, internal addresses, or sensitive infrastructure details.

### 7.1. Should a Failed Dependency Fail Readiness?

The answer depends on the application's serving capability. If the primary database is mandatory for every request, losing database access may make the instance unready. If an email-sending service fails while the API can still create orders and persist state successfully, the instance can stay ready and queue emails for later processing.

Consider the blast radius of marking all replicas unready. If every replica checks a shared dependency and all turn not ready when it fails, the entire application may be dropped from the Service even when some features could still operate. Sometimes it is better to preserve readiness for remaining features, reflect degraded status via metrics and alerts, or split features into independent services.

Liveness should generally not depend directly on databases, caches, or external APIs. If a shared dependency hiccups, mass simultaneous restarts can amplify startup load, open connection storms, and prolong recovery. Liveness should focus on the progress of the process itself.

## 8. Avoiding Flapping and Recovering Safely

**Flapping** happens when an instance oscillates rapidly between ready and not ready, or healthy and unhealthy. This can push traffic onto remaining instances, overloading them and causing cascading failures.

Measures to reduce flapping:

- Use consecutive failure thresholds and check intervals matched to normal latency.
- Set timeouts long enough to absorb reasonable jitter without masking persistent failures.
- Prevent a single brief timeout from immediately failing readiness.
- Use hysteresis or stabilization windows before returning to service, if supported by the platform or app.
- Monitor ready endpoint counts and spare capacity to avoid draining too many instances simultaneously.
- Distinguish transient errors from unrecoverable failures.

When stopping a container, the application should support graceful shutdown:

1. Receive the stop signal from the runtime or orchestrator.
2. Flip readiness to failing to stop receiving new requests.
3. Wait out or gracefully reject incoming requests during the drain window.
4. Finish in-flight requests within the allowed time budget.
5. Close connections, flush required data, and exit the process.

Readiness and graceful shutdown cooperate to keep new requests off an instance leaving the pool. Drain duration must align with maximum request processing time, load balancer timeouts, and the grace period allowed by the runtime.

## 9. Observing and Diagnosing from Multiple Signals

Never rely on a single state to conclude whether an application is healthy. Combine container states, probes, logs, metrics, and traces.

| Signal | Question it helps answer |
|---|---|
| Container state and exit code | Is the main process still running? If exited, what was the exit code? |
| Health check/probe result | Which check failed, and which endpoint or command errored? |
| Readiness and endpoint count | How many instances are actively receiving traffic? |
| Restart count | Is the container restarting repeatedly? |
| Application logs | Where do startup errors, timeouts, or business errors appear? |
| Latency/error/saturation metrics | Is the app slow, erroring frequently, or exhausting resources? |
| Distributed traces | Are requests failing inside the app or in a downstream dependency? |

For example, if the container is Running and liveness passes while readiness fails, inspect the readiness endpoint, initialization, and mandatory dependencies. If readiness passes yet business error rates climb, the probe may be too shallow; check logs, metrics, and traces. If liveness fails and restart counts climb, investigate deadlocks, resource exhaustion, runtime bugs, or overly sensitive probes.

An operational dashboard should display desired replicas, running replicas, ready replicas, restart counts, latency, error rate, and dependency status side by side. This lets operators distinguish startup issues, traffic routing issues, and application quality degradation.

## 10. Case Study Examples

Suppose an API runs three replicas in Kubernetes. After deploying a new version, all three containers show `Running`, yet users receive many 503 errors during the first minute.

Investigation shows the app takes roughly 40 seconds to load configuration data. Meanwhile, the HTTP server already bound its port while the readiness endpoint returns 503. Without a readiness probe, the Service can route requests to Pods before initialization finishes. With a proper readiness probe, Pods stay `Running` without entering the ready endpoint set; once loading finishes, readiness passes and traffic shifts to them.

Another scenario: a shared database experiences a 30-second outage. The API remains running and its event loop progresses, yet queries cannot complete. Readiness can flip to failing if the database is mandatory for the entire API. Liveness should continue passing to avoid restarting all three replicas. Once the database recovers, the app reconnects and readiness returns to passing. If the API also serves features independent of the database, the design might keep serving those features in a degraded state rather than pulling every replica offline.

Both cases show that signals must map to concrete actions. Startup reflects completed initialization; readiness controls traffic admission; liveness detects processes needing a restart; overall health evaluates service quality and incident impact.

## Conclusion

A `Running` container only tells you the main process has not exited from the runtime's viewpoint. Readiness indicates whether an instance should receive new requests. Application health is a broader evaluation covering serving capability, latency, errors, dependencies, resources, and business correctness.

Docker `HEALTHCHECK` reports container check status, whereas Kubernetes separates startup, readiness, and liveness probes to drive different actions. A sound design defines clear criteria per signal, selects dependencies carefully, sets sensible timeouts and thresholds, and pairs probes with logs, metrics, and traces to assess real-world status.

When operating container systems, always ask which state is being observed, what that signal actually tests, and what action the platform will take when the signal changes. Distinguishing running, ready, and healthy enables safer deployments, controlled recovery, and consistent service quality.
