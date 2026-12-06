# Separating Startup, Readiness, and Liveness at an Operational Concept Level

In the chapter **Safe Application Deployment and Update Lifecycle**, this lesson distinguishes three operational questions that are often conflated into one: has the application finished starting up, can it currently receive traffic, and is the process still functioning properly or stuck in a state requiring a restart. The three states—startup, readiness, and liveness—serve different decisions in the container lifecycle. Designing them properly prevents routing traffic to unready instances while avoiding restarting an application solely because an external dependency is temporarily experiencing an outage.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. When deploying an image as a container, the runtime can launch the process very quickly, but that does not mean the application has loaded configuration, connected to dependencies, or is ready to serve. Startup, readiness, and liveness enable systems to orchestrate lifecycles according to the application's actual state.

## Learning objectives

After this lesson, learners can:

- Distinguish startup, readiness, and liveness by the operational question each state answers.
- Explain why a container in the running state is not necessarily ready to serve requests.
- Distinguish Docker HEALTHCHECK from orchestrator startup/readiness/liveness probes.
- Understand behavior when probes succeed, fail, and cross thresholds.
- Design appropriate health check endpoints or commands.
- Choose reasonable timeouts, periods, failure thresholds, and startup budgets.
- Avoid using liveness to check external dependencies indiscriminately.
- Combine readiness with rolling updates, load balancers, and service discovery.
- Observe health states using Docker, Compose, and Kubernetes.
- Diagnose slow startup, unready states, deadlocks, and restart loops.

## 1. Three distinct operational questions

A containerized application may have created its process without finishing initialization. It may also have started successfully yet remain unable to serve requests because it is warming caches, waiting on migrations, or unable to reach a required dependency. In other cases, an application has been serving normally and then deadlocks or stops processing requests.

The three concepts correspond to three questions:

| Concept | Question | Operational action typically attached |
|---|---|---|
| Startup | Has the application finished its startup phase? | Allows transitioning to readiness/liveness checks or flags startup failure |
| Readiness | Can the instance receive and process traffic right now? | Adds the instance to or removes it from traffic-receiving endpoints |
| Liveness | Is the process still in a state where it can continue operating? | If failing consecutively, directs runtime/orchestrator to restart the container |

Visualizing the lifecycle:

~~~text
Container created
      |
      v
Process starts running
      |
      v
STARTUP: load config, initialize runtime, warm-up
      |
      +---- startup fails past threshold ----> restart / mark failed
      |
      v
STARTUP complete
      |
      v
READINESS: eligible to receive traffic?
      |
      +---- not ready ----> do not receive new traffic
      |
      +---- ready --------> receive traffic
      |
      v
LIVENESS: process operating properly?
      |
      +---- consecutive failures -> restart per policy
      |
      +---- succeeding -----------> continue running
~~~

The diagram illustrates general operational meaning. Detailed behavior depends on the platform. Docker Engine provides HEALTHCHECK to report health state; Kubernetes provides separate startup, readiness, and liveness probes. Do not treat these three terms as identical built-in states across every container runtime.

## 2. Why a running process does not mean the application is ready

Docker or a container runtime typically determines whether a container is running based on the main process state. As long as PID 1 exists, the container can report running even if the application has not opened its HTTP port or cannot process business requests.

Example:

1. The JVM begins initializing.
2. The application reads config and loads classes.
3. The connection pool begins opening connections.
4. The application runs migrations or checks schemas.
5. Caches are populated from data sources.
6. The HTTP server begins accepting requests.

Between step 1 and step 6, the process may be running, yet clients sending requests receive connection refused, timeouts, or 503 errors.

Another example is an application that finishes starting, returns HTTP 200, and later suffers a worker thread deadlock. The process still exists and the port remains open, yet business requests go unprocessed. A simple TCP check would still pass in this situation.

Therefore, health must be measured at the application level rather than relying solely on process or container existence.

## 3. Startup: determining whether initialization has finished

Startup is the phase during which an application transitions from process start to completing required initialization tasks. These tasks may include:

- Reading and validating configuration.
- Initializing frameworks, dependency injection, and runtime.
- Loading certificates, keys, or security configurations.
- Creating connection pools to required dependencies.
- Checking schemas or executing controlled migrations.
- Loading models, caches, or initial data.
- Initializing workers and schedulers.
- Opening request-serving listeners.

Startup does not necessarily equal readiness. An application may complete internal initialization while remaining temporarily unready because a dependency is disconnected or traffic shifting is underway.

### What does a startup check answer?

A startup check should confirm the application has cleared mandatory initialization steps to enter normal operating mode. It should not wait for every external system to function perfectly if those dependencies can recover after the process starts.

For example, an application can finish server and configuration initialization while the database is temporarily unavailable. Depending on architecture, the application can keep retrying connections while reporting readiness as false. This does not necessarily have to be treated as a startup failure causing continuous container restarts.

### Startup probes in Kubernetes

Kubernetes provides a startup probe to protect slow-starting applications. While the startup probe has not yet succeeded, kubelet does not run readiness and liveness probes for that container. If the startup probe exceeds its failure threshold, kubelet treats it as a startup failure and restarts the container per policy.

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

With a 5-second period and a failure threshold of 30, the waiting budget is roughly 150 seconds, not counting details like initial check timing and probe execution duration. Set values based on actual startup duration and deployment load.

A startup probe prevents the liveness probe from concluding a slow-starting application is hung. It does not replace readiness and does not itself guarantee the application can accept traffic.

## 4. Readiness: deciding whether to receive traffic

Readiness indicates whether an instance is eligible to serve requests at check time. An application can run normally while its readiness remains false.

Valid reasons an instance is not ready:

- Warming up or populating required caches.
- Not yet connected to a mandatory database.
- Not yet obtained required configuration or leases.
- Undergoing internal state transitions.
- Received a shutdown signal and stopped accepting new requests.
- Required resource pools are exhausted and the app proactively refuses more load.
- The instance has not completed required post-startup synchronization.

Readiness typically governs adding an instance to or removing it from traffic-receiving endpoints. When readiness is false, the orchestrator or service discovery stops routing new requests to the instance. The process continues running so it can recover.

### Readiness is not a restart command

A readiness failure should not by default restart the container. If the database temporarily loses connectivity, the application can keep running and reconnect once the database recovers. Restarting all instances concurrently during a database outage can worsen the incident.

Readiness separates "alive" from "ready to accept work." When dependencies recover and the application is ready again, the probe succeeds and the instance re-enters the endpoint pool.

### Readiness in Kubernetes

Example:

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

When the probe fails the configured number of times, the Pod is marked not ready. Endpoint controllers/service routing update endpoint lists accordingly. Updates incur propagation delay; readiness false does not guarantee every existing connection closes immediately.

With a success threshold greater than 1, the application must pass multiple consecutive checks before being marked ready again. This reduces status flapping while a system recovers.

## 5. Liveness: determining whether a process needs restarting

Liveness indicates whether the application can continue operating or has entered an unrecoverable state. A liveness probe should detect severe internal faults such as:

- A hung event loop.
- Deadlocks preventing request processing.
- Main service loop halting progress.
- Essential internal workers stuck with no recovery mechanism.
- An error state from which the application cannot recover via normal retries.

If liveness fails consecutively past its threshold, the orchestrator can terminate and restart the container per restart policy.

### Liveness should not check every dependency

An incident-prone design has liveness call the database, message broker, and every external API. When one dependency briefly drops, liveness across all dependent applications can fail simultaneously. The orchestrator then mass-restarts containers even though processes could recover via retries.

Consequences can include:

- A restart storm.
- Mass disconnections and startup load spikes.
- Simultaneous connection pool recreation.
- Retry floods hitting a weakened dependency.
- Longer recovery times and reduced root-cause visibility.

Liveness should answer whether the application itself can make internal progress. Dependency readiness is usually better suited to deciding whether an instance receives traffic.

### Liveness in Kubernetes

Example:

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

If the probe fails consecutively as configured, kubelet restarts the container. Restarting clears in-memory state, reruns startup, and adds load to dependencies. Therefore, liveness must be designed carefully.

## 6. Comparing startup, readiness, and liveness

| Characteristic | Startup | Readiness | Liveness |
|---|---|---|---|
| Purpose | Confirm initialization is complete | Determine whether to receive traffic | Detect states requiring restart |
| Main phase | Early in process lifecycle | Post-startup and throughout operation | Throughout operation |
| Failure usually leads to | Startup timeout/failure, possible restart | Removal from traffic endpoints | Restart after exceeding threshold |
| External dependencies | Check only what is mandatory to finish startup | May check dependencies essential to requests | Avoid direct reliance on external dependencies |
| Success means | Cleared initialization phase | Can serve current traffic | Application can still make progress |
| Interchangeable? | No | No | No |

An application can be in the following states:

| Startup | Readiness | Liveness | Interpretation |
|---|---|---|---|
| Not passed | Not evaluated | Not evaluated | Application is still initializing |
| Passed | Not passed | Passed | Process is alive but not yet receiving traffic |
| Passed | Passed | Passed | Instance is serving normally |
| Passed | Not passed | Not passed | Instance is unready and shows signs needing restart |
| Passed | Previously passed | Not passed | App was serving but is now stuck; handle via liveness |
| Passed | Passed | Passed despite business errors | Probe is too shallow or does not represent actual functionality |

## 7. How Docker HEALTHCHECK differs from orchestrator probes

Dockerfiles have a HEALTHCHECK instruction to declare a container status check command. Docker Engine records health results with states like starting, healthy, or unhealthy.

Example:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
~~~

Docker HEALTHCHECK provides one health check per container. It does not offer three separate startup/readiness/liveness probes like Kubernetes.

Key distinctions:

- The starting state indicates the health check is within the start period or lacks enough pass/fail results per Docker semantics.
- healthy means the latest health command succeeded per driver rules.
- unhealthy means consecutive failures exceeded retries.
- Docker stores health status in container metadata and can emit health_status events.
- A failing HEALTHCHECK does not make Docker Engine automatically restart the container.
- Docker restart policies primarily react to process/container exit status, not solely to unhealthy health status.

You can inspect status:

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' web
docker inspect --format '{{json .State.Health}}' web
~~~

Watch events:

~~~bash
docker events --filter container=web --filter event=health_status
~~~

If restarting on health check failure is desired on standalone Docker Engine, a separate monitor or controlled automation is required. Do not assume restart: always restarts a container just because HEALTHCHECK reports unhealthy.

## 8. Docker Compose and the service healthy condition

Docker Compose allows declaring healthchecks for services. Example:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
~~~

With long syntax and condition service_healthy, Compose waits for the dependency to become healthy before creating the dependent service as supported by the Compose version. This improves startup ordering.

However:

- service_healthy is not a load-balancer readiness probe.
- Compose does not automatically pull a service from traffic routing merely because its healthcheck fails.
- Database healthchecks do not guarantee the API can serve business requests.
- Applications still need retries and handling for dependency disconnects after startup.
- Short-syntax depends_on only controls startup order; it does not wait for service health by default.

Compose healthchecks are useful for single-host environments and basic startup coordination. When traffic routing, rolling updates, and probe-based self-healing are needed, use an orchestration platform that provides them.

## 9. Three probes in Kubernetes: full example

Kubernetes expresses startup, readiness, and liveness separately in container specs:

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
          image: registry.example.com/team/orders-api:2.4.1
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
            failureThreshold: 3
            successThreshold: 2

          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example:

- Startup grants the app up to the expected initialization window before declaring startup failure.
- Readiness checks frequently to update traffic eligibility.
- Liveness checks less frequently and restarts only when the app fails internal health criteria.

When a startup probe is declared, kubelet holds off executing readiness and liveness probes until the startup probe succeeds. This keeps slow-starting apps from being prematurely flagged by liveness probes.

Do not copy these numbers blindly to every workload. Measure actual startup time, endpoint latency, and recovery time.

## 10. Probe types and their limitations

Kubernetes supports several ways to execute probes:

### HTTP GET

Kubelet sends an HTTP request to a container endpoint. Status codes in the success range per Kubernetes rules pass; connection failures, timeouts, or non-success codes fail.

Suitable when the app exposes clear health endpoints. Endpoints must stay lightweight without executing heavy queries or generating high load.

### TCP Socket

Kubelet attempts to open a TCP connection to a port. A successful connection proves a socket is accepting connections, not that business requests are processed properly.

TCP probes fit services lacking HTTP health endpoints, but generally provide only a shallow check.

### Exec

Kubelet executes a command inside the container. Exit code 0 indicates success; non-zero indicates failure.

Example:

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /tmp/app-ready
  periodSeconds: 5
  failureThreshold: 2
~~~

Exec probes require the command to exist in the image. Minimal images may lack shells, curl, or wget. Commands also consume resources and can create load if run too often.

### gRPC

Kubernetes supports gRPC health probes for apps implementing the standard gRPC health checking protocol. The health service must be enabled and configured properly in the app. Not every gRPC server automatically exposes a compatible health endpoint.

The probe type must match what needs verification. An open TCP port does not prove HTTP readiness, and a file-check command cannot verify the full request path works.

## 11. Designing health endpoints in the application

A common design separates endpoints by meaning:

| Endpoint | What is checked | Succeeds when |
|---|---|---|
| /health/startup | Mandatory initialization steps completed | Startup state transitions to complete |
| /health/ready | Instance can process traffic routed to it | Essential dependencies and resources meet conditions |
| /health/live | Main process/event loop still progressing | No internal faults requiring restart |

These endpoint names are examples; applications may use different paths. What matters is clear, documented semantics for each endpoint.

### Startup endpoint

May return 503 while loading config or warming up. After mandatory steps finish, it returns success. If startup fails permanently due to misconfiguration, the app can log a clear error and exit non-zero for runtime restart policy handling, depending on design.

### Readiness endpoint

Readiness may check critical dependencies needed for current requests. For example, a database-backed API needs a working connection pool. However, avoid running heavy queries every few seconds; instead, rely on health status updated asynchronously by a background monitor.

A service might serve multiple request groups with different dependencies. Readiness should then align with traffic models and service boundaries; do not make every optional dependency mandatory for the entire instance.

### Liveness endpoint

Liveness should stay lightweight and reflect only internal progress. It can verify event loops, internal heartbeats, or critical worker states. Do not return 200 just because the HTTP server is listening if request handlers are deadlocked.

Also avoid complex self-healing actions inside probes. Probes should observe; recovery logic belongs to the application or orchestrator.

## 12. Readiness and external dependencies

A tough design decision is which dependencies belong in readiness.

For instance, an orders API depends on:

- A database storing orders.
- A message broker publishing events.
- A cache optimizing reads.
- An optional email-sending service.

Classification:

| Dependency | Should it gate readiness? | Reason |
|---|---|---|
| Mandatory database for request handling | Usually yes | Cannot serve core business flows if disconnected |
| Broker required for order creation | Depends on semantics | With an outbox or durable buffer, API may still accept requests |
| Cache with database fallback | Usually no | Cache failure may add latency without preventing service |
| Optional email provider | Usually no | Can be queued for later delivery |
| Telemetry collector | Usually no | Losing telemetry should not stop the API from accepting requests |

Readiness should reflect the service's ability to fulfill its contract, not whether every related system is green. If a non-essential dependency turns readiness false, a minor outage can pull all instances out of traffic.

### Avoiding health check loops

If the API's readiness calls another service whose readiness checks the API, both services can become mutually dependent and mark each other not ready simultaneously. Design health dependencies unidirectionally or use independently updated local status.

## 13. Readiness during rolling updates and scaling

During a rolling update, the orchestrator launches a new instance, waits for it to become ready, and then shifts traffic or scales down old instances per rollout strategy. Readiness thus plays a vital role in preventing requests from hitting new containers before startup completes.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant N as New instance
    participant L as Load balancer
    participant P as Old instance
    O->>N: Create container
    N->>N: Startup
    O->>N: Check readiness
    N-->>O: Not ready
    O->>N: Check again
    N-->>O: Ready
    O->>L: Add new endpoint
    L->>N: Send traffic
    O->>P: Begin stopping old instance
    P-->>L: Stop receiving new requests
    O->>P: Terminate after grace period
~~~

Actual sequencing depends on deployment strategy, readiness gates, load balancers, and endpoint update timing. Do not assume traffic stops immediately when a probe flips.

Consider:

- Minimum replicas always kept ready.
- Max unavailable and max surge.
- p95/p99 startup time.
- Readiness thresholds and propagation delay.
- Connection draining duration.
- Grace period before killing processes.
- Rollback ability when new instances fail readiness.

If a readiness endpoint succeeds too early, rollouts can send traffic to faulty instances. If it stays false too long, rollouts can stall or starve capacity.

## 14. Shutdown and readiness

Upon receiving a termination signal, an application should stop accepting new requests before exiting. A graceful shutdown sequence may:

1. Receive SIGTERM from runtime/orchestrator.
2. Flip readiness to false.
3. Stop accepting new requests or jobs.
4. Finish in-flight requests within the grace period.
5. Flush required logs and telemetry.
6. Close connection pools and resources.
7. Exit process.

Readiness must flip to false early enough for routing systems to update endpoints. However, endpoint updates and propagation incur delay; the app must still safely handle requests arriving during the transition window.

Kubernetes offers terminationGracePeriodSeconds and lifecycle hooks to coordinate shutdown. Docker sends the configured stop signal, typically SIGTERM followed by SIGKILL after a timeout. Applications must handle signals properly instead of getting abruptly killed.

Example grace period declaration in a Pod:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
~~~

This duration must be long enough for legitimate requests/jobs to finish, yet short enough not to unduly slow rollouts or scale-ins.

## 15. Configuring probe timing and thresholds

Common parameters in Kubernetes:

| Parameter | Meaning |
|---|---|
| initialDelaySeconds | Wait time before starting probes; startup probes are usually better for slow startups |
| periodSeconds | Interval between probes |
| timeoutSeconds | Maximum duration for a single probe |
| failureThreshold | Consecutive failures before changing state |
| successThreshold | Consecutive successes needed to return to passing; must be 1 for liveness/startup |
| terminationGracePeriodSeconds | Time allotted for a container to terminate before forced kill |

A rough timing budget:

~~~text
Startup budget
  ~= failureThreshold x periodSeconds
     + probe duration / orchestration delay

Readiness detection delay
  ~= required failure count x periodSeconds
     + timeout and propagation

Liveness recovery
  ~= failureThreshold x periodSeconds
     + process stop duration
     + restart duration
~~~

These are planning estimates, not exact timing formulas across every version. Actual timings depend on first probe scheduling, timeouts, kubelet scheduling, node load, and rollout controllers.

### Choosing timeout from real latency

If the health endpoint normally responds in 10 ms but timeout is set to 10 seconds, failure detection becomes slow. If timeout is set to 10 ms while nodes are heavily loaded, probes may false-negative. Measure actual latency under load and pick a timeout with suitable headroom.

### Choosing failure thresholds by consequence

- Low readiness thresholds pull instances out of traffic quickly when unable to serve, but increase flapping risk.
- Overly low liveness thresholds can trigger false restarts when nodes are busy.
- Overly short startup budgets can cause restart loops on slow-starting apps.
- Overly short periods increase health check frequency and overhead.

Do not tune numbers in isolation. Evaluate total detection time, traffic impact, and recovery time.

## 16. Avoiding probe-induced load or false failures

Health checks are traffic generated by orchestration systems. With hundreds of replicas probing every second, health endpoints can generate substantial request volume.

Principles:

- Keep health handlers lightweight with predictable latency.
- Never run migrations or heavy data queries inside probes.
- Do not call multiple external services sequentially on every probe.
- Use short, realistic timeouts.
- Cache dependency check results if needed, refreshed by a background task.
- Limit logging for repetitive probes.
- Do not require credentials in probes that could leak via commands or logs.
- Ensure endpoints are not rate-limited by client-facing middleware.
- Avoid routing probes out through a public load balancer and back into the service.

Probes should measure an instance's state from an appropriate vantage point rather than generating heavy business requests every cycle.

## 17. Common anti-patterns

### Using a single endpoint for all three purposes without distinguishing semantics

An endpoint returning 200 whenever the process is alive reflects neither startup completion nor traffic readiness. Clearly define each check's contract even if implementations share one health framework.

### Liveness checking the database

A database blip causes every pod to restart, generating connection storms just as the database recovers. Use readiness to pause incoming traffic when the database is strictly needed; keep liveness focused on internal progress.

### Readiness always returning success

Instances finish starting while critical dependencies are unready, yet receive traffic and fail client requests. Readiness must reflect actual serving capability.

### Startup timeout too short

Apps needing warm-up or migrations get repeatedly restarted before finishing startup. Measure startup duration and set an adequate startup budget.

### Liveness checking too deeply

Health endpoints running heavy queries, checking every dependency, or waiting on locks can time out on their own. Keep liveness simple and time-bounded.

### Using TCP probes to prove business logic works

An open socket does not prove requests are processed. Use HTTP/gRPC or appropriate checks when verifying the service layer.

### Confusing Docker HEALTHCHECK with restart policies

Docker may mark a container unhealthy without restarting it merely for unhealthy status. Distinguish health metadata from process exits and restart policies.

### Assuming readiness false closes all existing connections immediately

Endpoint routing has propagation delay, and existing connections may persist. Applications still need graceful shutdown and connection draining.

## 18. Example health design for a Java API

A Java API can expose three endpoints:

~~~text
GET /health/startup
GET /health/ready
GET /health/live
~~~

An internal state model:

~~~java
enum StartupState {
    INITIALIZING,
    COMPLETE,
    FAILED
}

enum ReadinessState {
    NOT_READY,
    READY,
    DRAINING
}
~~~

During startup, the application sets StartupState to INITIALIZING. After loading config and initializing mandatory components, it transitions to COMPLETE. On unrecoverable configuration errors, it can transition to FAILED and exit per policy.

ReadinessState updates as connection pools, required dependencies, and drain state change. Upon receiving SIGTERM, the app switches to DRAINING so readiness returns false and stops accepting new requests.

Liveness can monitor event-loop or critical worker heartbeats. If heartbeats stop advancing past a threshold with no internal recovery, liveness fails.

Pseudocode example:

~~~java
boolean isStartupComplete() {
    return startupState == StartupState.COMPLETE;
}

boolean isReady() {
    return startupState == StartupState.COMPLETE
        && readinessState == ReadinessState.READY
        && !shutdownRequested;
}

boolean isLive() {
    return mainLoopHeartbeat.isAdvancing()
        && !fatalInternalFailure;
}
~~~

This pseudocode illustrates the idea. Real applications need thread-safe synchronization, time bounds, and clean state transitions. Do not use a single boolean variable to represent all three concepts.

## 19. Docker HEALTHCHECK example for single-host environments

When an app exposes a general health endpoint and Docker only needs to record one health status:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=3 \
  CMD ["sh", "-c", "wget -q -O - http://127.0.0.1:8080/health/ready >/dev/null || exit 1"]

USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Notes:

- The image must contain wget and shell for the command above; minimal images may lack them.
- HEALTHCHECK creates only a single health status, lacking distinct startup/readiness/liveness semantics.
- Docker does not automatically stop routing traffic through a load balancer solely because a container is unhealthy.
- Docker restart policies do not automatically restart containers solely on health check failure.
- If multiple states must be monitored, the app and orchestration system must provide corresponding mechanisms.

An alternative is building a small healthcheck binary into the image to avoid shell/wget dependencies. That binary must be managed as part of the supply chain.

## 20. Observing and diagnosing health states

### Docker

Check overall status:

~~~bash
docker ps
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' api
~~~

Inspect health check history:

~~~bash
docker inspect --format '{{json .State.Health.Log}}' api
~~~

Watch events:

~~~bash
docker events --filter container=api
~~~

If a container has no HEALTHCHECK, the health field may not exist. Do not interpret an empty status as healthy.

### Docker Compose

~~~bash
docker compose ps
docker compose logs --tail 200 api
docker inspect "$(docker compose ps -q api)"
~~~

Compose displays health status if a service defines healthcheck. Review application logs and health logs to see where commands fail.

### Kubernetes

~~~bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c api
kubectl get events --sort-by=.lastTimestamp
~~~

describe pod usually shows probe status and events like liveness/readiness/startup probe failed. When containers restart, check previous logs:

~~~bash
kubectl logs <pod-name> -c api --previous
~~~

If a Pod has multiple containers, specify the target container. Inspect restart counts, last state, exit codes, event timestamps, and probe configuration.

## 21. Diagnosing by symptom

| Symptom | Likely cause | Investigation path |
|---|---|---|
| Container running but initial requests fail | Startup incomplete | Check startup duration and startup endpoint |
| Pod never becomes Ready | Readiness false or probe timeout | Check dependencies, endpoints, and events |
| Container restarting continuously | Startup/liveness failing or process exiting | Check previous logs, exit codes, and probe thresholds |
| Readiness flapping | Flaky dependency, overly short timeout, or overly deep check | Measure latency and adjust thresholds |
| Liveness passes yet requests hang | Probe too shallow or not observing workers | Check event loop, thread dumps, and request paths |
| All replicas restart simultaneously | Liveness depends on external service or node pressure | Check dependencies and node events |
| Dependent Compose service starts too early | Short-syntax depends_on or misconfigured healthcheck | Use service_healthy where appropriate |
| Container unhealthy yet still running | Docker HEALTHCHECK failing; process still alive | Check health log and separate recovery mechanisms |
| Rolling update stalls | New instances fail readiness | Check startup, readiness, and rollout events |

### When a container enters a restart loop

1. Check restart status and exit code.
2. Read current logs and logs from before the restart.
3. Verify startup/liveness probes do not have overly short timeouts.
4. Check for OOMKilled and resource limits.
5. Inspect node pressure, CPU throttling, and I/O latency.
6. Determine whether the fault lies in the app, a dependency, or the probe.
7. Adjust one factor at a time and observe again.

Do not raise failure thresholds indefinitely to mask application bugs. Find the root cause of slow startups or liveness false negatives.

## 22. Production probe design checklist

- [ ] Define separate semantics for startup, readiness, and liveness.
- [ ] Measure startup duration under production-equivalent load and configuration.
- [ ] Use a startup probe if the application has a slow startup phase.
- [ ] Ensure readiness reflects current request-serving capability.
- [ ] Ensure liveness reflects internal process progress.
- [ ] Do not make liveness directly depend on external databases or APIs without strong justification.
- [ ] Choose HTTP, TCP, exec, or gRPC based on what needs verification.
- [ ] Confirm probe commands exist inside the image.
- [ ] Select timeouts, periods, and failure thresholds based on measurements.
- [ ] Keep health endpoints lightweight and time-bounded.
- [ ] Return readiness false during shutdown/draining.
- [ ] Verify load balancers/service routing pick up endpoint updates.
- [ ] Test dependency outages without triggering restart storms.
- [ ] Test slow startup, deadlocks, and endpoint timeouts.
- [ ] Monitor probe failures, restart counts, and recovery times.
- [ ] Distinguish Docker HEALTHCHECK from orchestrator probes.
- [ ] Confirm restart policies are not mistaken for health-based restarts.
- [ ] Document runbooks for handling unhealthy, not-ready, and restart-loop states.

## Common misconceptions

### Container running means the application is ready

The process may still be alive while initializing or unable to serve requests. Check startup and readiness.

### Startup and readiness are the same thing

Startup confirms initialization finished. Readiness determines whether traffic can be accepted right now. An app that finished startup can still be not ready.

### Failing readiness restarts the container

Readiness primarily controls traffic routing. The process stays running so it can recover. Only liveness or startup failures typically trigger orchestrator restarts.

### Checking the database in liveness detects errors faster

It can restart every replica when the database hits a brief outage. Liveness should focus on internal state; readiness reflects request dependencies.

### An open TCP port proves the application is healthy

A port can accept connections while workers are deadlocked or request handlers fail. Probes must reflect the functional layer requiring verification.

### Docker HEALTHCHECK is equivalent to Kubernetes' three probes

Docker HEALTHCHECK provides one general health status. Kubernetes separates startup, readiness, and liveness with distinct orchestration behaviors.

### Docker restart policies restart unhealthy containers

Standard restart policies react to process/container termination. A failing HEALTHCHECK alone does not make the process exit.

### Readiness false immediately closes all existing connections

Endpoint updates have propagation delay; existing connections can continue. Applications need graceful shutdown and connection draining.

### Health endpoints should check every dependency

Overly deep checks slow down probes and cause false failures. Only verify dependencies genuinely required for the probe's purpose.

## Self-check

1. What three operational questions do startup, readiness, and liveness answer?
2. Why does a running container not guarantee the application can accept requests?
3. How does a Kubernetes startup probe protect slow-starting applications?
4. How does failing readiness affect traffic?
5. What action can consecutive liveness failures trigger?
6. Why should external dependencies generally not be placed in liveness checks?
7. What states does Docker HEALTHCHECK provide, and what are its limitations?
8. Why does a Docker restart policy not restart a container merely because HEALTHCHECK reports unhealthy?
9. What problem does depends_on condition service_healthy solve in Compose?
10. At what verification levels do HTTP, TCP, exec, and gRPC probes differ?
11. Which parameters govern the startup budget and failure detection time?
12. Why does readiness false not guarantee all existing connections close immediately?
13. Design three health endpoints for an API depending on a database and message broker, specifying which dependencies belong in readiness vs. liveness.
14. When a Pod restarts continuously, which logs, events, and statuses should you inspect?
15. Explain how startup, readiness, and liveness coordinate during a rolling update.

By separating startup, readiness, and liveness, operators can coordinate exactly when a container enters service, pull instances out of traffic when needed, and restart only when an application genuinely cannot continue operating.
