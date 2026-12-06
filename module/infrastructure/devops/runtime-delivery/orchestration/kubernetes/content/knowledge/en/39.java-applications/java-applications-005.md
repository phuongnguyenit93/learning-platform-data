# Designing Startup, Readiness, and Liveness Probes for Java and Spring Boot

## 1. Why Does a Java Application Need Three Different Probes?

Kubernetes maintains desired Pod counts, orchestrates Deployments, builds Services, balances traffic, and replaces failed containers. However, Kubernetes cannot automatically tell whether a Java process is **starting up slowly**, **started but not yet ready for requests**, or **stuck in an unrecoverable state**. An open TCP port alone does not prove the application can process business requests.

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners study Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling while practicing deploying, updating, monitoring, and troubleshooting workloads using **desired state and safe operations**. Within the **Java Applications** chapter, this lesson dives into designing three health probes so Kubernetes takes the right action for each state of a JVM and Spring Boot application.

Three questions must be answered independently:

- **Startup probe:** Has the application cleared its initial boot phase so regular checks become meaningful?
- **Readiness probe:** **Right now**, can this instance accept and serve new traffic per the application's service contract?
- **Liveness probe:** Is the process wedged or broken to the point where **restarting the container** is needed to recover?

By the end of this lesson, you will be able to:

1. Distinguish all three probes by their signals, kubelet actions, and impact on Services and Deployments.
2. Use Spring Boot Actuator to expose `/livez` and `/readyz`, including when the management port differs from the application port.
3. Configure a realistic Deployment accounting for JVM startup, JIT, cache warm-up, database connectivity, and graceful shutdown.
4. Budget startup windows, failure detection speed, and rolling update progress.
5. Diagnose common failures such as `CrashLoopBackOff`, Pods `Running` yet `NotReady`, restarts during database outages, and probes returning 401/404.
6. Test slow startups, dependency failures, and failovers without triggering restart loops or dropping all serving endpoints.

## 2. Lifecycle Model of a Java Pod

A Java or Spring Boot application typically progresses through: JVM creation, classpath and framework initialization, Spring `ApplicationContext` construction, bean and dependency wiring, web server startup, migrations/cache warm-up, serving traffic, and finally stopping new intake while draining in-flight requests upon replacement.

~~~mermaid
stateDiagram-v2
    [*] --> ContainerStarting
    ContainerStarting: JVM, Spring context, initial connections
    ContainerStarting --> StartupPassed: startupProbe succeeds
    ContainerStarting --> Restarting: startupProbe exceeds failureThreshold
    StartupPassed --> NotReady: readinessProbe not passing yet
    NotReady --> Ready: readinessProbe succeeds
    Ready --> NotReady: readinessProbe fails
    Ready --> Restarting: livenessProbe exceeds failureThreshold
    NotReady --> Restarting: livenessProbe exceeds failureThreshold
    Ready --> Terminating: Pod stopped or updated
    NotReady --> Terminating: Pod stopped or updated
    Terminating --> [*]: Graceful shutdown
    Restarting --> ContainerStarting: Kubelet restarts container
~~~

This diagram simplifies certain real-world states: containers can exit on their own or be `OOMKilled` independent of probes; Pods may stay unscheduled; and readiness fluctuates over time rather than flipping on once forever.

| Probe | On failure | What does Kubernetes typically do? | Should it check the database? |
| --- | --- | --- | --- |
| **Startup** | Container has not completed acceptable initialization | After enough failures, kubelet **restarts the container** | Only if strictly required to boot and within a bounded budget; avoid waiting indefinitely on external systems |
| **Readiness** | Instance temporarily cannot serve new traffic | Marks container unready; Pod is not considered Ready per probe state, Service typically removes it from ready endpoints | **Conditionally**: only if missing that dependency makes fulfilling the app contract impossible |
| **Liveness** | Instance is deemed unhealthy/unrecoverable | After enough failures, kubelet **restarts the container** | **Usually no**: a database outage must not restart the entire fleet of Pods |

When `startupProbe` is configured, **liveness and readiness checks do not run until the startup probe succeeds**. Once `startupProbe` passes, it stops running periodically for that container instance. Readiness can keep failing while the container keeps running; only exceeding the liveness failure threshold triggers a restart. In multi-container Pods with readiness probes, the Pod becomes Ready only when all relevant checks succeed.

### Misleading Conclusions to Avoid

- `Running` only describes container/process state, not `Ready`.
- `3/3 Running` does not mean the Service has three Ready endpoints.
- A `/health` URL returning 200 does not prove **business functionality** works; it only proves whatever checks are wired into that URL.
- Losing database connectivity does not automatically mean the JVM is deadlocked.
- Kubelet restarting containers on liveness failure is not a substitute for retries, circuit breakers, or dependency monitoring.

## 3. Choosing Signals: What Startup, Readiness, and Liveness Should Check

### 3.1. Startup: Creating a Window for Valid JVM Initialization

Startup steps can take tens of seconds or minutes: class loading, bean instantiation, Hibernate/JPA setup, cache preloading, Flyway/Liquibase migrations, schema checks, TLS handshakes, JIT warm-up, or loading processing models. If liveness starts too early, kubelet may restart the container **right in the middle of normal startup**, trapping it in an endless loop.

`startupProbe` protects this phase. It should succeed once the application reaches a **reliable startup milestone**, after which regular probes become meaningful. Size the startup budget from real cold-start measurements of your image, JDK, CPU, and node conditions (including resource-constrained nodes), plus a safety margin.

If the application genuinely cannot start due to invalid config, credentials, or schema errors, the startup probe should eventually fail and trigger a restart or let the container exit with clear error logs. **Never choose an infinite threshold** just to hide fatal startup failures.

### 3.2. Readiness: Can This Instance Accept New Requests?

Readiness should reflect the ability to **serve traffic routed through the Service**. If the HTTP server has opened its port but hasn't loaded routing tables, warmed essential data, or is actively draining before shutdown, readiness should fail. Once healthy again, kubelet marks it Ready without restarting the container.

Consider an API backed by a database:

- If **every** core request requires the DB and the API offers no useful degraded mode, readiness may need to factor in DB health.
- If only a secondary feature uses the DB, marking the whole Pod NotReady on DB errors can needlessly take down healthy endpoints.
- If a shared DB suffers an outage, tying **every replica's** readiness to the DB pulls all Pods out of the Service. Weigh service contracts, graceful degradation, retries, circuit breakers, and traffic routing before deciding.

**Readiness is not a catch-all dependency monitor.** It answers whether this instance should receive new traffic under your product's SLO/contract.

### 3.3. Liveness: Only Trigger When a Restart Actually Helps

Liveness should inspect **process-internal signals** that are fast, lightweight, and low-dependency. For example:

- The process's `ApplicationContext` and HTTP handler remain responsive.
- A critical thread or loop is making progress, verified via a reliable local signal.
- The app detects an unrecoverable internal failure beyond retry/circuit-breaker recovery.

Avoid putting databases, Redis, Kafka, external DNS, or third-party APIs into liveness checks. If every Pod loses DB access simultaneously, restarting the whole fleet creates a connection storm and worsens the outage.

Account for **CPU throttling, stop-the-world GC pauses, or node overload** delaying lightweight HTTP checks briefly. Overly tight timeouts turn transient stalls into restart loops.

## 4. Kubernetes Probe Mechanisms

Kubernetes supports multiple probe types depending on your application protocol:

| Mechanism | Behavior | Strengths | Weaknesses |
| --- | --- | --- | --- |
| `httpGet` | Sends an HTTP request to Pod IP and configured port; succeeds on status **200-399** | Ideal for HTTP APIs/Spring Boot, easy per-endpoint checking | Requires accurate path, port, HTTP/HTTPS, auth; 3xx redirects count as success |
| `tcpSocket` | Attempts a TCP handshake on the port | Useful when no HTTP health endpoint exists | An open port does not prove requests are handled properly |
| `exec` | Runs a command inside the container; succeeds on exit code 0 | Flexible for specialized software | Spawns extra processes, relies on shell/tools, higher overhead; ill-suited for frequent probing |
| `grpc` | Calls the **gRPC Health Checking** protocol if implemented | Fits native gRPC services | Cannot be used directly for HTTP Actuator; requires standard gRPC health service |

For HTTP-serving Spring Boot apps, `httpGet` targeting a health endpoint on **the main application port** is generally easiest to verify. Use `tcpSocket` only as a limited fallback when no proper health endpoint can be exposed.

Common probe fields:

- `initialDelaySeconds`: delay after container start before the first check; with a startup probe configured, large delays on liveness/readiness are usually unnecessary.
- `periodSeconds`: polling interval; kubelet may evaluate readiness earlier than the configured period to bring Pods Ready faster.
- `timeoutSeconds`: maximum time allowed per probe attempt.
- `failureThreshold`: consecutive failures required before marking the probe failed.
- `successThreshold`: consecutive successes required to recover; must be 1 for startup/liveness, may be >1 for readiness.
- `terminationGracePeriodSeconds`: configurable at the Pod level and, for supported probe types, at the probe level during container shutdown; **do not** confuse this with the startup budget.

Effective timing also depends on kubelet scheduling, timeouts, networking, and actual startup speed. Do not treat `periodSeconds x failureThreshold` as a stopwatch accurate to the second.

## 5. Spring Boot Actuator and Application Availability

Spring Boot Actuator exposes Kubernetes health probe groups backed by application availability state. Once Actuator is added and probe groups are enabled for your Spring Boot version, two endpoints are typically provided:

- `/actuator/health/liveness`: reflects `LivenessState`.
- `/actuator/health/readiness`: reflects `ReadinessState`.

Typical states:

| Spring Boot | State | Kubernetes Meaning |
| --- | --- | --- |
| `LivenessState.CORRECT` | Process is deemed alive | Liveness can report success |
| `LivenessState.BROKEN` | Process is unhealthy per internal signal | Liveness reports failure |
| `ReadinessState.ACCEPTING_TRAFFIC` | Application accepts new traffic | Readiness can report success |
| `ReadinessState.REFUSING_TRAFFIC` | Application temporarily refuses new traffic | Readiness reports failure |

By default, Actuator maps UP to HTTP 200 and OUT_OF_SERVICE/DOWN to HTTP 503 so kubelet understands them. If you customize status mappings, security, or base paths, verify the actual HTTP status codes returned.

### 5.1. Adding the Actuator Dependency

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

With Gradle Groovy:

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
~~~

These snippets assume the project already includes the Spring Boot web starter and builds an HTTP application. Never mix an Actuator version different from the project's Spring Boot BOM.

### 5.2. Configuring `application.yaml`

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

These property names correspond to **Spring Boot releases supporting health probes and additional paths**. Verify the documentation for your exact project version before deploying.

`management.endpoint.health.probes.enabled: true` enables liveness/readiness groups even outside environments Spring Boot detects as Kubernetes. `add-additional-paths: true` can expose `/livez` and `/readyz` on **the main application port** in supported versions. This is especially valuable when the management server uses a separate port: probes traverse the real application port, avoiding the trap where "the management port is healthy while the customer-facing server has failed".

With the example config, prefer:

~~~text
GET http://<pod-ip>:8080/livez
GET http://<pod-ip>:8080/readyz
~~~

If your Spring Boot version lacks additional paths, use `/actuator/health/liveness` and `/actuator/health/readiness` on the actual listening port, or configure additional health group paths per documentation. Always verify URLs and HTTP status codes **inside the container runtime**, rather than assuming from YAML files.

### 5.3. Do Not Use Aggregate Health for All Three Probes

`/actuator/health` aggregates all enabled health indicators, potentially including DB, disk space, Redis, messaging, and external services. Using that aggregate endpoint for **liveness** allows a DB outage to trigger Kubernetes restarts across every replica.

An anti-pattern for applications with external dependencies:

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health
    port: 8080
~~~

Replace it with an endpoint reflecting true liveness, such as `/livez`. Likewise, readiness may include strictly mandatory dependencies, but should not blindly pull in every health indicator.

### 5.4. Designing Custom Readiness

By default, Spring Boot's readiness probe mainly reflects **application readiness state**; it does not automatically verify all external dependencies. If your app has a dedicated warm-up step, such as loading a required catalog, you can:

1. Run a time-bounded warm-up within controlled lifecycle hooks before signaling `ACCEPTING_TRAFFIC`.
2. Implement an internal health indicator representing real serving readiness.
3. Add that indicator **only to the readiness group**, never to liveness.
4. Test both warm-up failure and transient dependency loss.

Example configuration when the app registers a custom health indicator with ID `catalogWarmup`:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,catalogWarmup
~~~

This is a custom example: `catalogWarmup` **is not a built-in Spring Boot health indicator**; it must be implemented and registered in your app first. Group settings may also require adjustments depending on Spring Boot version and security policy. Ensure the indicator never runs heavy queries or slow network calls on every probe poll.

If warm-up needs to extend beyond the default lifecycle, publish `ReadinessState` transitions via `ApplicationAvailability`/`AvailabilityChangeEvent` from your state management component. Emit `ACCEPTING_TRAFFIC` only once ready for requests, and `REFUSING_TRAFFIC` before stopping intake. Watch out for race conditions between framework-emitted events and app-emitted events; test startup, shutdown, and restart paths thoroughly.

### 5.5. Security, Ports, and Network Paths

Actuator paths can shift due to `management.endpoints.web.base-path`, `management.server.port`, context paths, and Spring Security. If the app defines a custom `SecurityFilterChain`, verify probe access explicitly instead of assuming endpoints are permitted.

**Kubelet sends probes to the Pod IP and configured port** without attaching application tokens or logins. Probe endpoints should return proper HTTP status codes without requiring credentials kubelet cannot supply, while minimizing response details and controlling network access. Expose only necessary health endpoints so health details never leak credentials or internal topology.

Common misconfigurations include `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `302` redirects to a login page, HTTP/HTTPS mismatches, or probing a healthy management port while the main application port is dead. Since HTTP 3xx counts as probe success, never allow a login redirect to impersonate a healthy signal.

## 6. Sample Deployment and Service Manifests

The example below assumes a Spring Boot container listening on `8080`, `/livez` and `/readyz` served on the main application port, an image already built and pushed, and an existing `java-demo` namespace. Replace image/tag, requests/limits, and timings with measured values for real environments; this template is for lab/staging use.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: java-demo
spec:
  replicas: 3
  minReadySeconds: 5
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
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/catalog-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: java-demo
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

**Why were these settings chosen?**

- `startupProbe` polls `/livez` every 5 seconds up to 60 consecutive failures, roughly budgeting **5 x 60 = 300 seconds** for startup. Re-measure these numbers for your app.
- `readinessProbe` checks serving readiness roughly every 5 seconds; after three consecutive failures, the Pod is marked NotReady while the JVM keeps running.
- `livenessProbe` checks the internal endpoint roughly every 10 seconds; three consecutive failures prompt kubelet to restart the container.
- `minReadySeconds: 5` requires new Pods to remain Ready continuously before the Deployment counts them as Available during rollout.
- `maxUnavailable: 0` and `maxSurge: 1` aim to preserve available replica counts during updates, **provided the cluster has spare capacity** for the surge Pod. They do not prevent simultaneous failures from a shared dependency.
- `progressDeadlineSeconds: 600` lets the Deployment flag stalled rollouts after the deadline (`ProgressDeadlineExceeded`), though it does not auto-rollback on its own.
- `terminationGracePeriodSeconds: 45` provides budget for any preStop hook, SIGTERM, and graceful shutdown; align it with your app's request drain time.

This template points `startupProbe` at the liveness endpoint to cover bootstrapping; **startup does not have to wait on every business dependency**. Once startup passes, readiness keeps gating traffic until the app is genuinely ready.

### Why Not Rely Only on `initialDelaySeconds`?

If cold starts range from 15 seconds normally to 200 seconds under contention, setting `initialDelaySeconds: 240` forces an unnecessary 4-minute wait even on fast boots. Setting it too short lets liveness kill slow boots prematurely. A startup probe **finishes waiting as soon as boot completes** while still permitting a generous upper window on slow starts.

`initialDelaySeconds` still has uses in simpler cases, yet lacks the flexibility of `startupProbe` when startup durations vary widely.

## 7. Time Budgeting and Balancing Failure Detection Speed

Total time from a failure occurring to kubelet acting depends on probe scheduling, timeouts, and thresholds. For periodic checks, a rough approximation is:

\[
T_{\text{failure detection}} \approx \text{periodSeconds} \times \text{failureThreshold}
\]

This is **not an exact formula**: a probe may fire right after a failure, probes incur timeouts, initial delays exist, and kubelet schedules checks with jitter. Use it to compare operational trade-offs.

| Illustrative setting | Timing meaning | Trade-off |
| --- | --- | --- |
| Startup `5s x 60` | Roughly 300-second cold-start window | Genuine startup errors may take longer to trigger failure |
| Readiness `5s x 3` | Roughly 15 seconds to pull Pod from serving set on persistent failures | Pod may still receive requests during detection and propagation |
| Liveness `10s x 3` | Roughly 30 seconds of consecutive failures before restart | Fewer false restarts on transient hiccups, slower recovery on true deadlocks |

### Choosing Thresholds for Java

1. **Measure cold starts:** track container start to endpoint boot and readiness across P50/P95/P99 under representative CPU/memory limits and node types.
2. **Measure health endpoint latency:** during GC pauses, load tests, and network jitter. Too short a timeout causes false negatives.
3. **Weigh restart cost:** restarting and re-warming a JVM may take longer than recovering from a transient timeout; never use liveness to solve a readiness problem.
4. **Set failover targets:** balance fast detection against API server/Service endpoint propagation delays and persistent load balancer connections.
5. **Measure shutdown drain:** time long requests, flushing, and pool closure to size the grace period.
6. **Verify rollouts:** slow-to-Ready Pods stall Deployment rollouts even while containers stay alive; inspect `rollout status` and Events to tell them apart.

The goal is not "probe as fast as possible": health endpoints are polled on **every Pod**; across hundreds of Pods, heavy DB queries or network calls inside probes generate significant load—especially when dependencies are already degraded.

## 8. How Readiness Affects Services and Rolling Updates

A Service selects Pods via labels and routes traffic only to eligible endpoints via EndpointSlice/kube-proxy/ingress mechanisms. When readiness fails, the Pod is typically removed from **ready** endpoints; however, endpoint propagation to dataplanes takes time and already-open connections do not vanish automatically.

~~~mermaid
flowchart LR
    USER["Client"] --> SVC["Service catalog-api"]
    SVC --> A["Pod A Ready"]
    SVC --> B["Pod B Ready"]
    SVC -.-> C["Pod C NotReady"]
    D["Deployment update"] --> N["New Pod starting"]
    N --> W{"Readiness passed?"}
    W -->|No| N
    W -->|Yes| E["New Pod added to serving set"]
~~~

During a rolling update:

1. Deployment creates new-version Pods within `maxSurge`.
2. Kubelet evaluates startup, then readiness; new Pods count toward Available only after meeting readiness and `minReadySeconds`.
3. Deployment scales down old Pods within `maxUnavailable` as rollout progresses; Service/EndpointSlice updates follow endpoint status.
4. As old Pods terminate, Kubernetes marks them terminating, and dataplanes stop sending new requests once updated.
5. The application needs **graceful shutdown** to finish in-flight requests cleanly without breaking transactions or dropping active sockets abruptly.

**Passing readiness does not guarantee zero failed requests.** Safe rollouts also need sufficient replicas, connection timeouts, bounded retries, spare capacity, proper PDBs, draining, and proper termination signal handling.

Inspecting Service endpoints:

~~~bash
kubectl -n java-demo get deployment catalog-api
kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n java-demo describe service catalog-api
~~~

In EndpointSlice, check `conditions.ready`, `conditions.serving`, and `conditions.terminating` depending on your cluster version. Never rely solely on counting `Running` Pods to assume serving endpoint counts.

## 9. Graceful Shutdown: The Other Half of Readiness

A Deployment with well-tuned probes can still drop requests during rollouts if the JVM exits abruptly mid-request. Kubernetes sends a termination signal when stopping a container; Spring Boot offers graceful shutdown to refuse new requests and wait for active ones within a configured timeout.

Example configuration used earlier:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Verify that your web server and Spring Boot version support graceful shutdown as expected. The Pod's `terminationGracePeriodSeconds` should exceed the sum of any `preStop` hook, application drain timeout, and infrastructure margin.

### Ideal Shutdown Sequence

1. The cluster initiates Pod termination; serving endpoints update across the network dataplane.
2. The application stops accepting **new traffic** and completes in-flight requests/transactions.
3. Spring Boot closes resources in lifecycle order, then the container exits before the grace deadline.
4. If the grace period expires, kubelet sends SIGKILL, cutting off clean shutdown.

Some setups add a `preStop` delay so external load balancers/ingresses catch up on endpoint removals. However, `preStop` consumes the same grace period budget and **should not default to a long sleep**. Only add one when traffic tests prove it is needed, as sleeping delays SIGTERM and lengthens rollouts.

A failing liveness probe can restart a container **while the Pod itself stays alive**, making graceful shutdown important even outside rolling updates. Avoid overly sensitive liveness checks that restart busy processes unnecessarily.

## 10. Java/JVM-Specific Considerations

### 10.1. Slow Startup and CPU Throttling

A Java app that boots fast on a laptop may crawl on a cluster when `requests.cpu` is low, CPU is throttled, or nodes are contended. Spring context creation, class loading, DI, and JPA initialization can stretch out. With tight liveness thresholds, the app enters `CrashLoopBackOff` despite zero code bugs.

Fix: measure startup under production-like CPU/memory limits, size `startupProbe` generously, and inspect startup logs plus CPU/GC metrics. Never extend startup budgets indefinitely while ignoring image, CPU, or dependency root causes.

### 10.2. Heap and Memory Limits

In a container, the Java heap is **only part** of RAM consumption. Metaspace, thread stacks, direct buffers, native memory, JIT code cache, and native libraries also count. If the heap is sized too close to `limits.memory`, the kernel may OOMKill the container before liveness ever detects an issue.

Consider appropriate JDK flags, such as:

~~~text
-XX:MaxRAMPercentage=60.0
~~~

This is only an illustrative max heap ratio, **not an optimal setting for every app**. Measure RSS, native memory, GC, thread counts, and headroom against the real memory limit. Never try to fix `OOMKilled` by extending liveness timeouts.

### 10.3. GC Pauses and Health Endpoints

Stop-the-world GC pauses freeze all HTTP handlers temporarily. Low readiness/liveness timeouts can falsely flip Pods NotReady or restart containers. Measure probe P99 latency under stress tests alongside GC logs and CPU throttling. Even lightweight liveness endpoints pause during JVM STW phases; never assume sub-100ms response times unconditionally.

### 10.4. Warm-Up and Readiness

An app may open its HTTP port before required caches or indexes finish loading. If readiness turns green as soon as the web server binds, production traffic hits unready Pods too early. Transition to `ACCEPTING_TRAFFIC` only after essential data is loaded; for async warm-up, drive readiness state explicitly from completion events to avoid premature readiness.

Example `ApplicationRunner` for synchronous warm-up (illustrative snippet assuming an app-supplied `CatalogWarmer`):

~~~java
@Component
public class CatalogWarmup implements ApplicationRunner {
    private final CatalogWarmer warmer;

    public CatalogWarmup(CatalogWarmer warmer) {
        this.warmer = warmer;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        // Ensure bounded timeouts/retries inside CatalogWarmer.
        // If startup cannot complete, let startup fail with clear logs.
        warmer.loadRequiredCatalog();
    }
}
~~~

In Spring Boot's standard startup flow, readiness transitions only after runners complete, making synchronous warm-up a clean control point. The trade-off is a longer startup duration that must fit within `startupProbe`. If an external dependency suffers a long outage, decide deliberately whether the service should fail startup or boot with readiness false and retry in the background.

### 10.5. Non-HTTP Applications

A Kafka consumer or Java worker without user-facing HTTP endpoints can still expose a dedicated health HTTP port, provided readiness semantics are clearly defined: partition/task assignment capability, processing progress, broker connectivity, and drain state. Exposing only the management port might report process health while the consumer loop is stalled. Depending on architecture, use app-level health endpoints or custom readiness/liveness signals. Do not force REST API probe templates onto batch Jobs: Jobs/CronJobs rely on **exit status, retries, and deadlines** rather than Service endpoint readiness.

## 11. Failure Scenarios and Observability

### 11.1. Pod Running Yet NotReady

Symptom:

~~~text
NAME                          READY   STATUS    RESTARTS
catalog-api-7db57fdc8b-xxx   0/1     Running   0
~~~

Analysis: the container is alive, yet readiness fails. It may be warming up, returning 503, missing a required DB, or probing the wrong path/port/auth. Before altering thresholds, inspect the **actual HTTP status** and logs:

~~~bash
kubectl -n java-demo describe pod POD_NAME
kubectl -n java-demo logs POD_NAME --since=10m
kubectl -n java-demo get events --sort-by=.lastTimestamp
~~~

Replace `POD_NAME` with the real Pod name. `describe pod` typically displays `Readiness probe failed` along with the connection error or HTTP status code observed by kubelet.

### 11.2. CrashLoopBackOff Even Though the App Starts Booting

Symptom: the Pod restarts repeatedly within minutes; logs show Spring starting up before getting killed mid-boot. Distinguish between:

- `Liveness probe failed` or `Startup probe failed`: kubelet restarted the container via probes.
- `OOMKilled`, exit code 137: container exceeded memory limits or hit OOM; investigate JVM memory.
- Process exited on its own due to bad config, failed DB migration, missing env vars, or image entrypoint.
- Probe `401/404` due to Spring Security, wrong base path, or wrong port.

~~~bash
kubectl -n java-demo get pod POD_NAME \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n java-demo describe pod POD_NAME
kubectl -n java-demo logs POD_NAME --previous
~~~

`--previous` only returns logs if Kubernetes still retains the prior container instance's logs. `CrashLoopBackOff` is a symptom of **repeated restarts**, not a root cause on its own.

### 11.3. DB Outage Restarts Every Pod

If liveness uses an aggregate health endpoint that includes the DB, a DB outage makes all Pods fail liveness simultaneously. The right fix is removing external dependencies from liveness, gating readiness based on serving requirements, and strengthening retries/circuit breakers. Never try to "fix" this by scaling up replicas when all replicas share the same DB.

### 11.4. Deployment Stuck Mid-Rollout

If new Pods never reach Ready, the Deployment retains old Pods (depending on `maxUnavailable` and capacity) and stalls progress. Check:

~~~bash
kubectl -n java-demo rollout status deployment/catalog-api
kubectl -n java-demo describe deployment catalog-api
kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get events --sort-by=.lastTimestamp
~~~

With insufficient node capacity or quota, Pods stay Pending before probes even run. With image pull failures, containers never start to be probed. With broken probes, Pods stay Running yet NotReady. Identify which stage failed before editing the manifest.

### 11.5. Health Check Returns 200 Yet Users See Errors

Liveness and readiness only verify whatever logic their endpoints execute. An app can return `200 /livez` while business requests fail due to DB schema errors, authorization bugs, queue backlogs, or upstream API outages. Add **synthetic checks, transaction tests, tracing, and SLO/error-rate alerts** for end-to-end health. Never cram end-to-end checks into liveness, as doing so causes needless restarts.

## 12. Hands-On Workflow on a Staging Cluster

Assume a Spring Boot API in namespace `java-demo` using image `catalog-api:1.0.0` pushed to an accessible registry, authorized for deployment, with a Service mapping HTTP port 80 to container port 8080. Never run directly against production.

### Step 1. Enable Probes and Verify Paths

Add Spring Boot Actuator and the `application.yaml` settings from Section 5, then run the app in a test environment. Verify:

~~~bash
# Local check when app listens on 8080.
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz

# If only default Actuator paths are exposed:
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

Expected after startup: HTTP 2xx status and `UP` body in default setups. While unready, readiness may return HTTP 503. If paths return 404 or auth errors, verify Spring Boot/Actuator versions, base paths, ports, and security rules before editing the Deployment.

### Step 2. Deploy and Observe

Save the Deployment and Service from Section 6 as `catalog-api.yaml` with an appropriate image:

~~~bash
kubectl config current-context
kubectl apply -f catalog-api.yaml
kubectl -n java-demo rollout status deployment/catalog-api

kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get svc catalog-api
kubectl -n java-demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api
~~~

If you lack permissions to create Deployments or namespaces, use your assigned environment; never modify production RBAC to run exercises.

### Step 3. Inspect Endpoints on a Specific Pod

Where permitted, forward a port to one Pod:

~~~bash
kubectl -n java-demo port-forward pod/POD_NAME 18080:8080
~~~

In another terminal:

~~~bash
curl -i http://localhost:18080/livez
curl -i http://localhost:18080/readyz
~~~

`kubectl port-forward` only tests the HTTP path to one Pod; it **does not prove the Service or ingress routes traffic correctly**. Inspect EndpointSlices and test the real service path when validating rollouts.

### Step 4. Test Three Distinct Scenarios

| Staging scenario | Simulated action | Expected observation |
| --- | --- | --- |
| **Slow cold start** | Add a controlled lab warm-up delay within the startup budget | Startup probe temporarily fails, readiness/liveness do not run before startup passes; Pod does not restart needlessly |
| **App temporarily unable to serve** | Flip readiness state to `REFUSING_TRAFFIC` or a business indicator to `DOWN` while process stays alive | Pod turns NotReady and leaves ready endpoints; no container restart from readiness failure |
| **Unrecoverable process** | In lab, force liveness health to fail continuously, or terminate the process cleanly | Kubelet restarts once liveness exceeds threshold, or container exits; `restartCount`/Events confirm it |

Never simulate deadlocks by corrupting real JVM locks, breaking shared databases, or blocking production networks. Use a staging-only test endpoint or feature flag to toggle readiness/liveness state, disabled or removed from production images.

### Step 5. Test Rollouts and Shutdown

1. Scale to three replicas and verify all three endpoints are Ready.
2. Deploy a new image version in staging; watch `rollout status` and EndpointSlice updates.
3. Run a test request of known duration, trigger a rollout mid-flight, and confirm the request finishes within the graceful deadline.
4. Observe SIGTERM logs, container exit timing, failed request counts, `Terminating` transitions, and LB/Ingress behavior.
5. If errors appear, tune readiness, shutdown, or probe settings based on measured causes and re-test.

### Sample Report Template

| Item | Data to Record |
| --- | --- |
| Context/namespace, image tag, JDK/Spring Boot version | Environment context and reproducibility |
| CPU/memory requests/limits | Resource bounds during tests |
| Startup P50/P95/P99 | Elapsed time from container start to startup and readiness completion |
| Probe paths/ports/status | HTTP liveness/readiness responses |
| Period/timeout/threshold settings | Failure detection budget |
| Dependency handling | Which dependencies gate readiness vs. excluded from liveness |
| Behavior during DB failure | Pod Ready/NotReady state, restart counts, error rates |
| Rollout/graceful shutdown duration | Whether in-flight requests completed cleanly |
| Evidence | Events, `describe pod`, EndpointSlices, logs, metrics, traces |
| Outcome | PASS/FAIL/INCONCLUSIVE and required adjustments |

**Passing criteria:** during slow yet valid startups, Pods are not restarted needlessly; when readiness fails, Pods stop receiving new Service traffic within propagation bounds while the JVM keeps running; when liveness genuinely fails, restarts are recorded; during rollouts, disruption stays within agreed thresholds.

## 13. Anti-Patterns to Avoid

| Anti-pattern | Why it is harmful | How to fix |
| --- | --- | --- |
| Using `/actuator/health` for all probes | DB/Redis outages fail liveness and trigger mass restarts | Split `/livez` and `/readyz` by purpose |
| Calling external APIs in liveness | External outages get misdiagnosed as broken processes | Check only internal process signals in liveness |
| No startup probe with strict liveness | Slow JVM cold starts get killed mid-boot | Add `startupProbe` based on measured cold starts |
| Readiness checking only a TCP port | Port opens before warm-up or handlers are ready | Use HTTP readiness reflecting real serving readiness |
| 1-second timeout without measuring GC/CPU | False failures during pauses or node load | Measure P99 probe latency and size timeouts with margin |
| Readiness gating on non-essential dependencies | Minor failures pull all Pods out of the Service | Gate only on dependencies strictly required to serve |
| Healthy management port while main port fails | Probes report green while user traffic fails | Probe on the main application port or verify the serving path |
| Endpoint returning 302 to login | Kubelet treats HTTP 3xx as success | Configure health routes properly without redirects |
| Heavy DB queries in liveness | Generates load and causes restarts when DB slows down | Keep health checks lightweight and isolate dependencies |
| Treating `readinessProbe` as a rollback mechanism | Deployments do not auto-rollback just because Pods are NotReady | Monitor rollouts with explicit rollback policies and automation |
| Heap sized near total memory limit | OOMKilled occurs even after health checks return 200 | Leave headroom for native memory; measure RSS/GC |
| Skipping graceful shutdown | Old Pods drop active requests on rolling updates | Configure grace deadlines and test connection draining |
| Judging health solely by `Running` | Hides unready endpoints or app-level errors | Inspect Pod conditions, EndpointSlices, and real requests |

## 14. Self-Check Questions

1. A Spring Boot app takes 180 seconds to start, yet liveness restarts it after 30 seconds: what mechanism should change and why?
2. Does repeated readiness failure cause kubelet to **restart the container** or only mark the Pod NotReady? What conditions trigger restarts?
3. Why should you avoid checking PostgreSQL inside the liveness probe of every API Pod?
4. How does `startupProbe` affect when liveness and readiness probes begin running?
5. When the management server uses a separate port from the app, why can probes pass even when users cannot reach the HTTP API?
6. With `periodSeconds: 10` and `failureThreshold: 3`, is failure detection always exactly 30 seconds? What factors shift it?
7. How do Pod `Running` and `Ready` differ, and which condition do Services normally use to select endpoints?
8. Does Spring Boot's default `ReadinessState.ACCEPTING_TRAFFIC` guarantee every dependency is healthy? When should you add custom indicators?
9. If a rollout sets `maxUnavailable: 0` yet nodes lack resources to schedule new Pods, what happens?
10. Why should `OOMKilled` be investigated from memory/GC metrics rather than raising the liveness timeout?

## 15. References

- [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — semantics and behavior of the three probes.
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — YAML syntax, thresholds, and HTTP/TCP/exec/gRPC mechanisms.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, `minReadySeconds`, and progress deadlines.
- [Kubernetes: Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination) — termination flow, grace periods, and lifecycle.
- [Spring Boot Actuator: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — availability states, health groups, and probe paths.
- [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html) — draining requests within configured shutdown timeouts.

Spring Boot features vary across major versions; always verify against the exact Spring Boot, Actuator, JDK, and web server versions in use. Thresholds, CPU/memory allocations, and durations in these examples are for learning only and must be measured on real workloads before production use.

**Key takeaway:** **Startup** protects valid initialization, **readiness** protects traffic routing to unready instances, and **liveness** restarts processes that cannot recover on their own. When these three signals cleanly separate responsibilities, Kubernetes orchestrates Deployments and Services toward desired state without turning slow boots or dependency blips into restart storms.
