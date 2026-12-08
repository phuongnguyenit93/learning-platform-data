# Readiness, Liveness, Startup Probes, and Graceful Shutdown

## 1. Why Can a Running Pod Still Disrupt the Application?

A team deploys a Spring Boot order API to **Alibaba Cloud Container Service for Kubernetes (ACK)**. They run three replicas with RollingUpdate enabled, yet during new releases users still hit `502`, `503`, `504`, or dropped requests. The root cause is usually not "Kubernetes failing to create new Pods," but a mismatch in timing between **when the application becomes ready for traffic, when the load balancer updates its backends, and when old processes exit**.

For instance, a container starts while the JVM is still loading data, and Kubernetes sends requests too early. Conversely, an old Pod is deleted and the Java process exits immediately while the gateway still holds open connections to that old backend. Another common pitfall is hooking a health endpoint that queries RDS into the liveness probe: a few seconds of RDS instability triggers simultaneous restarts of every Pod, turning a minor hiccup into a full outage.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration while designing secure, scalable, observable, and cost-controlled architectures. This lesson in the **Kubernetes Deployment and Operations** chapter examines four coordinated mechanisms for workloads on ACK: **readiness probe, liveness probe, startup probe, and graceful shutdown**.

After completing this lesson, learners will be able to:

- Explain **what kubelet probes execute, which statuses change**, and how they impact Service traffic and container restarts.
- Distinguish **slow startup**, **not yet ready**, **deadlocked**, and **shutting down** instead of misusing a single health check everywhere.
- Configure HTTP, TCP, exec, or gRPC probes with suitable `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `successThreshold`, and `failureThreshold`.
- Use **Spring Boot Actuator health groups** to expose `/livez` and `/readyz` on the main server port.
- Combine `preStop`, `SIGTERM`, `terminationGracePeriodSeconds`, shutdown timeouts, RollingUpdate, PDBs, and ACK ALB/SLB connection draining.
- Observe `Pod Ready`, EndpointSlice, probe failure events, restart counts, and 5xx error rates during upgrades.
- Design rollout, canary, and safe Pod termination tests in an ACK cluster.

## 2. Overview of the Request Path and Where Probes Execute

```mermaid
flowchart TB
    CLIENT["Web/mobile client"]
    DNS["DNS / HTTPS domain"]
    ALB["ACK ALB Ingress or Service LoadBalancer"]
    SVC["Kubernetes Service"]
    EPS["EndpointSlice: eligible Pod endpoints"]
    P1["order-api Pod v1"]
    P2["order-api Pod v2"]
    K["Kubelet on ECS worker"]
    SCH["Kubernetes controllers and scheduler"]
    CLIENT --> DNS --> ALB --> SVC --> EPS
    EPS --> P1
    EPS --> P2
    K -->|"startup/liveness/readiness probe"| P1
    K -->|"startup/liveness/readiness probe"| P2
    K -->|"Container health result"| SCH
    SCH -->|"Pod Ready / desired state"| EPS
```

**Kubelet** on the worker node runs probes according to **each container's** configuration. An HTTP probe hits the Pod IP/port (barring specific options), TCP attempts a socket connection, exec runs a command inside the container, and gRPC invokes the health-check protocol. It is **not** a request from a browser to the public domain or through the ALB.

Related systems:

| Layer | Mechanism | Question Answered |
|---|---|---|
| Kubelet | Startup/liveness/readiness probe | Has the process started? Is it alive? Can it take traffic? |
| Pod conditions | `ContainersReady`, `Ready` | Do containers and readiness gates meet criteria? |
| Kubernetes Service/EndpointSlice | Eligible backends | Should the Service route new requests to this Pod? |
| Deployment | RollingUpdate, `maxSurge`, `maxUnavailable`, `minReadySeconds` | When are Pods created/replaced during a rollout? |
| ACK ALB/SLB | Backend registration, health check, connection drain | Has the LB added/removed the backend and drained old connections? |
| Spring Boot | Actuator, lifecycle, graceful shutdown | Is the app ready? Should it stop accepting new requests? |
| Business services | RDS, Redis/Tair, OSS, MQ | Which dependencies truly block serving and require retries? |

**A Running Pod is not the same as a Ready Pod.** `Running` is the Pod phase, whereas `Ready` is a condition indicating whether it meets criteria to serve traffic. A Pod can be `Running` with `READY 0/1` because startup hasn't finished or readiness is failing.

## 3. Three Probe Types: Distinct Purposes and Consequences

| Probe | Primary Question | When Failures Reach Threshold | Restarts Container? | Affects Service Traffic? |
|---|---|---|---|---|
| **startupProbe** | Has the container **finished starting**? | Kubelet treats startup as failed and restarts the container per policy | **Yes** | Prevents readiness/liveness from running until startup succeeds |
| **livenessProbe** | Is the container **alive and making progress**? | Kubelet restarts the container per `restartPolicy` | **Yes** | Indirectly via restart; not a draining mechanism |
| **readinessProbe** | Is the container **ready to accept traffic**? | Pod becomes unready; endpoint is excluded from normal Service routing | **No** | **Yes**, updates Service/EndpointSlice |

A container does not have to define any probes. Omitting a liveness probe **does not mean** Kubernetes ignores a crashed process: kubelet still restarts exited containers according to `restartPolicy`. Probes exist to detect when an application is **hung without exiting** or **not yet fit to serve traffic**.

### 3.1. Startup Probe: Protecting Slow Initialization

Especially helpful for JVM cold starts, config loading, certificate verification, cache initialization, or dependency migrations. When `startupProbe` is configured, **liveness and readiness probes do not run until the startup probe succeeds**. Once it succeeds once in the container's lifecycle, the startup probe **stops running periodically**, and liveness and readiness take over normally.

Typically, the startup probe hits a basic endpoint like liveness, while readiness performs finer checks afterward. Do not turn `startupProbe` into an infinite wait for RDS to come online: distinguish an application startup deadlock from an unavailable external dependency.

### 3.2. Liveness Probe: Restart Only When a Process Cannot Self-Recover

Liveness should answer "is the core process still functioning?", **not require RDS, OSS, or external services to always be reachable**. During a DB outage, restarting every container rarely fixes the DB; instead, it triggers connection storms, repeated JVM warm-ups, and loss of remaining capacity.

An application that crashes cleanly on unrecoverable errors may not need a complex liveness check. For web servers prone to deadlocks, a simple HTTP liveness endpoint on the **actual serving port** is far more useful than a shell command returning zero even when the HTTP server is frozen.

### 3.3. Readiness Probe: Pulls and Restores Traffic Without Restarting

Readiness runs **throughout the container's lifecycle** once the startup gate passes. After enough consecutive failures, kubelet marks the container unready and the Pod becomes `Ready=False`; Kubernetes updates Service endpoints to stop sending **new requests** to that Pod via the Service. When readiness succeeds again, the Pod returns to `Ready`.

Readiness is where you reflect:

- The app has finished initializing and is accepting requests.
- **Strictly essential dependencies** needed directly to handle requests are usable, checked with bounded timeouts and fallback consideration.
- The app is overloaded or entering drain mode and should not take new traffic.

Avoid turning readiness into expensive queries to every service or DB every 5 seconds. If every replica turns unready when a shared dependency blips, the Service will **have zero eligible backends**, complicating recovery. Readiness design depends on business semantics and retry/degradation logic, not blindly "pinging everything."

## 4. Probe Outcomes and Asynchronous Propagation

Kubernetes probes have three logical results: **Success**, **Failure**, and **Unknown** (e.g., unable to determine). Never equate every external HTTP error with a probe failure, as they follow completely different paths.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Starting: startup not yet passed, within threshold
    Starting --> Restarting: startup fails past threshold
    Starting --> Unready: startup succeeds
    Unready --> Ready: readiness succeeds
    Ready --> Unready: readiness fails
    Unready --> Restarting: liveness fails past threshold
    Ready --> Restarting: liveness fails past threshold
    Restarting --> Starting: container restarts
    Ready --> Terminating: Pod deleted or rolled out
    Unready --> Terminating: Pod deleted or rolled out
    Terminating --> [*]: grace ends / process exits
```

This diagram is a **simplified model** of health/traffic states, not the full Kubernetes `PodPhase` state machine. Changes to `Ready` propagate to Service/EndpointSlice and load balancers **asynchronously**. Therefore, a readiness failure does not guarantee that **all proxies and open connections** stop hitting the Pod instantaneously.

## 5. How Kubelet Checks Health: HTTP, TCP, Exec, gRPC

| Mechanism | Configuration | When Useful | Limitations |
|---|---|---|---|
| **HTTP GET** | `httpGet.path`, `port`, `scheme` | Spring Boot web/API services with semantic health endpoints | Status code must be accurate; endpoint must not be slow or require login |
| **TCP socket** | `tcpSocket.port` | Only need to verify a port is open or for custom protocols | **Does not prove** the app can process business logic |
| **Exec** | `exec.command` | In-container status checks without an HTTP server | Spawns processes/CPU; minimal images may lack a shell |
| **gRPC health** | `grpc.port`, `service` | gRPC servers implementing the gRPC Health Checking Protocol | Port must be numeric; lacks HTTP options; check TLS/hostname needs |

### 5.1. HTTP Probe: Return 2xx/3xx When Healthy

For HTTP probes, kubelet treats **status codes >= 200 and < 400** as success. Because `302` can count as success when not redirecting off-host, **never let a health endpoint redirect to a login page**; explicitly return `200` when ready or `503` when unready. Verify redirect/HTTP/HTTPS semantics for your kubelet version.

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
```

Kubelet sends the request to the **Pod IP**, bypassing external Ingress. If the app binds only to `127.0.0.1` instead of an interface reachable via the Pod IP, HTTP probes will fail. Additionally, probing a **separate management port** might succeed even while main port 8080 is wedged; expose probe paths on the main server port when appropriate.

### 5.2. TCP Probe: Open Port Does Not Equal Ready to Serve

```yaml
livenessProbe:
  tcpSocket:
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

A TCP probe only tests the TCP handshake. If the socket stays open while worker threads are deadlocked or the DB pool is exhausted, the probe stays green. For HTTP services, an HTTP probe against a dedicated endpoint provides stronger semantics.

### 5.3. Exec Probe: Local Command Checks

```yaml
readinessProbe:
  exec:
    command:
      - /bin/sh
      - -c
      - test -f /tmp/application-ready
  periodSeconds: 5
  timeoutSeconds: 2
```

This snippet illustrates checking a file **managed by the application**—never rely on a stale file left behind by a previous run. Distroless images generally **lack `/bin/sh`**; exec must invoke a binary present in the image. Avoid spawning thousands of processes per second via exec probes.

### 5.4. gRPC Health Check

```yaml
readinessProbe:
  grpc:
    port: 9090
    service: readiness
  periodSeconds: 5
  timeoutSeconds: 2
```

Port 9090 must implement the **gRPC Health Checking Protocol**; merely listening as a gRPC server is not enough. Built-in gRPC probes became stable in Kubernetes 1.27; `grpc.port` does not accept named ports and the `grpc` probe field does not configure TLS. For custom ports or TLS/mTLS requirements, design a compatible probe without sacrificing security.

## 6. Timing Parameters and Design Math

| Parameter | Common Default | Meaning | Common Pitfall |
|---|---|---|---|
| `initialDelaySeconds` | 0 | Delays first probe after container start (or after startup success, depending on probe) | Using a fixed 60s delay to mask unpredictable startup |
| `periodSeconds` | 10 | Interval between probe attempts | Too short adds load, especially for exec probes |
| `timeoutSeconds` | 1 | Timeout per probe attempt | 1s is too tight for slow apps, causing false failures |
| `failureThreshold` | 3 | Consecutive failures before acting | Too sensitive on liveness causes restart loops |
| `successThreshold` | 1 | Consecutive successes to flip back healthy | **Must be 1** for startup and liveness |
| `terminationGracePeriodSeconds` | 30 on Pod | Time kubelet allows for shutdown | Forgetting to include `preStop` and app shutdown time |

Example startup probe:

```yaml
startupProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
```

This provides **24 failures × 5s period ≈ 120 seconds startup window** for the app to reach health. This is a **sizing estimate**: actual elapsed time varies with scheduling, timeouts, initial delay, jitter, and the first probe attempt; do not treat it as an exact-to-the-second deadline.

For liveness:

```yaml
livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

After three consecutive liveness failures, kubelet acts according to `restartPolicy` (typically `Always` in Deployments). **No simple formula** guarantees a restart at exactly `3 × 10 = 30` seconds after an app hangs; probe scheduling and timeouts affect timing.

**The shutdown window is not a probe window.** `terminationGracePeriodSeconds` starts counting when Pod termination begins, encompassing `preStop` and `SIGTERM` handling. Do not set it equal only to `spring.lifecycle.timeout-per-shutdown-phase` while ignoring ALB/backend synchronization time.

## 7. Spring Boot Actuator: Assigning Liveness and Readiness Their Proper Roles

Spring Boot Actuator provides dedicated **health groups** for Kubernetes. When probes are enabled (Spring Boot auto-detects supported Kubernetes environments), liveness and readiness groups are exposed at:

```text
GET /actuator/health/liveness
GET /actuator/health/readiness

If additional paths are enabled on the main server port:
GET /livez
GET /readyz
```

Per Spring Boot documentation, **liveness** is modeled via `LivenessState` and **readiness** via `ReadinessState` in `ApplicationAvailability`. These track **application lifecycle state**, rather than "pinging RDS, OSS, Redis, Kafka, and every third party" by default. Spring Boot does not automatically include all external health indicators in those two groups.

### 7.1. Application Dependency

For Maven, Spring Boot requires Actuator:

```xml
<!-- Add to the application's pom.xml with Spring Boot version management. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

You do not need to hand-write a `/livez` controller if Actuator health groups fit. Check your Spring Boot version, any customized `management.endpoints.web.base-path`, Spring Security filters, and management port settings.

### 7.2. Recommended `application.yml`

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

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
```

Key settings:

- `server.shutdown: graceful`: instructs supported web servers to stop accepting new requests and attempt to complete in-flight requests within server capabilities.
- `spring.lifecycle.timeout-per-shutdown-phase: 25s`: timeout **per phase** in Spring's shutdown lifecycle, **not** an absolute total timeout for Pod termination. Multiple phases or cleanup hooks can take longer in aggregate.
- `management.endpoint.health.probes.enabled: true`: explicitly enables probe health groups, helpful when environments aren't auto-detected.
- `add-additional-paths: true`: mounts `/livez` and `/readyz` on the **main server port**, avoiding scenarios where management port 9090 looks healthy while main HTTP port 8080 is jammed.
- `exposure.include`: example endpoint allowlist; expose only required endpoints with proper network restrictions. In production, `health` alone may suffice.

**Never expose `/actuator/env`, `/actuator/heapdump`, or sensitive management endpoints to the Internet** just to configure probes. Kubelet probes over the Pod network; enforce access and network/security policies accordingly.

### 7.3. Actuator States During Startup and Shutdown

| Stage | Liveness State | Readiness State | Impact |
|---|---|---|---|
| Initializing Spring context | May be `BROKEN` / no HTTP response yet | `REFUSING_TRAFFIC` | Startup probe must grant sufficient window |
| Web server up, startup tasks still running | `CORRECT` | `REFUSING_TRAFFIC` | Readiness still fails; no traffic routed yet |
| App ready to serve | `CORRECT` | `ACCEPTING_TRAFFIC` | Readiness passes; Pod can become Ready |
| Shutdown signal received | May remain `CORRECT` | Transitions to `REFUSING_TRAFFIC` | Rejects new requests, drains in-flight work |
| Context closed | Endpoint gone | Endpoint gone | Container exits; Kubernetes replaces Pod |

If using `ApplicationReadyEvent` callbacks or async cache warm-ups after that event, ensure the app is **genuinely** ready before readiness flips green. Async initialization running after context Ready can mark the app Ready prematurely; wire up custom readiness indicators/state accordingly.

### 7.4. When Should Dependencies Be Checked?

| Dependency | In Liveness? | In Readiness? | Reason |
|---|---|---|---|
| Internal JVM / web server | Yes, lightweight check | Yes, optionally | Measures core process health |
| RDS used by all endpoints, brief outage | **No** | Consider carefully | If all Pods fail readiness simultaneously, Service loses all backends |
| Redis cache with fallback | No | Usually no | Losing cache does not mean the app cannot serve |
| OSS used for uploads, not catalog GETs | No | Usually not app-wide | Other endpoints remain operational |
| Dedicated MQ consumer | Not in HTTP liveness | Separate consumer health if needed | Do not mark all HTTP Pods unready due to MQ |
| Mandatory per-Pod cache warm-up | Not after startup | **Yes, possibly** | Allow traffic only once instance-local cache is loaded |

If needed, use health indicators that are **lightweight, short-timeout, and cached** instead of running heavy DB queries every 5 seconds. Health endpoints coordinate serving eligibility; they do not replace APM, synthetic transactions, or dependency alerting.

## 8. Sample Deployment: Startup, Liveness, Readiness, and preStop

This is a self-contained learning sample for Spring Boot on ACK. Replace the image, namespace, resource requests, and endpoints for your real app; never copy blindly to production without measuring startup and shutdown durations.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 360
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.com/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              memory: "2Gi"
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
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
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - sleep 8
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

### 8.1. What This Example Guarantees and Does Not Guarantee

- `maxSurge: 1` allows one extra Pod during rollouts, so the cluster needs **headroom** for it. `maxUnavailable: 0` avoids actively reducing available replicas during Deployment rolling updates; it does not prevent sudden node/AZ failures.
- `minReadySeconds: 10` requires a Pod to stay ready for 10 seconds before counting as Available. **It does not mean** external load balancers have completed target registration; that requires readiness gates or appropriate LB configuration.
- `progressDeadlineSeconds: 360` flags stalled rollouts. Upon timeout, the Deployment reports `ProgressDeadlineExceeded`; do not assume Kubernetes rolls back automatically by default.
- `startupProbe` grants an illustrative ~120s startup window before liveness/readiness execute.
- `preStop: sleep 8` **only creates a routing-sync buffer**, not application graceful shutdown. Spring Boot must still catch `SIGTERM` and complete in-flight requests. The example image must **include `/bin/sh` and `sleep`**; distroless images may not.
- `terminationGracePeriodSeconds: 50` must be validated against the 8s `preStop`, 25s-per-phase Spring lifecycle, actual cleanup jobs, request durations, and LB draining. **It is insufficient** for multi-minute requests.
- Three replicas **do not automatically span multiple AZs**. Configure node pools, topology spread, DB/OSS, and ingress appropriately for AZ fault tolerance.
- The YAML omits Secrets, RBAC, NetworkPolicy, Pod security, resource quotas, and monitoring; it is an **intentional learning sample**, not a complete production blueprint.

### 8.2. Companion PodDisruptionBudget Sample

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

A PDB protects against **voluntary evictions** (such as node drains) within Kubernetes rules. It does not prevent Pods from dying due to node outages, application crashes, or involuntary causes; nor does it make misconfigured readiness/liveness probes work.

## 9. Lifecycle of Pod Termination: preStop, SIGTERM, SIGKILL

A Pod in a Deployment may be terminated due to rollouts, scale-in, node drains, evictions, or manual deletion. For a Pod undergoing **graceful termination**, the main sequence is:

```mermaid
sequenceDiagram
    autonumber
    participant API as Kubernetes API/control plane
    participant EPS as EndpointSlice and LB controller
    participant K as Kubelet on worker
    participant H as preStop hook
    participant J as JVM / Spring Boot
    participant C as Client
    API->>API: Mark Pod Terminating; start grace countdown
    par Update backends
        API->>EPS: Pod is terminating
        EPS->>EPS: ready=false / update routes, LB targets
    and Stop container
        API->>K: Notify Pod termination
        K->>H: Run preStop (if defined)
        H->>H: Allow time for route propagation / drain
        H-->>K: Hook completes
        K->>J: SIGTERM (default)
        J->>J: Stop new requests, finish in-flight
        J-->>K: Process exits before deadline
    end
    C-->>EPS: New requests after backend removal go to other Pods
    Note over K,J: Grace deadline expired: SIGKILL if process still alive
```

**Critical point:** `preStop` runs **before `SIGTERM`**, and **it does not get a separate grace period**. The Pod is marked terminating and the `terminationGracePeriodSeconds` clock starts before `preStop` executes. Kubelet waits for the hook to finish, then sends `TERM` to the container process; once the deadline expires, any surviving process is force-killed.

### 9.1. EndpointSlice State During Termination

In modern Kubernetes, a terminating Pod's endpoint **is not necessarily deleted immediately from EndpointSlice**. It is marked `terminating: true` and `ready: false` (for compatibility with legacy routing). The `serving` condition lets connection-draining-aware components know whether the endpoint is still finishing existing connections.

Do not interpret `ready: false` as "all connections are closed": LB controllers, kube-proxy, ALB/CLB, HTTP keep-alive, and WebSockets propagate state and drain on their own schedules. **A readiness probe alone gives no absolute guarantee of when the last request stops reaching an old Pod.**

### 9.2. PID 1 and Signal Delivery to the JVM

The container runtime sends the termination signal to the main process (typically PID 1). If the image entrypoint is:

```dockerfile
# Illustrates letting the JVM receive signals directly.
ENTRYPOINT ["java", "-jar", "/app/order-api.jar"]
```

The JVM receives `SIGTERM` so Spring Boot can run graceful shutdown. Conversely:

```dockerfile
# Caution: shell becomes PID 1 and may not forward signals properly.
ENTRYPOINT java -jar /app/order-api.jar
```

In shell form, `SIGTERM` is not guaranteed to reach the JVM properly. If a wrapper shell script is necessary, use `exec java ...` to replace the shell process. For distroless images, verify the runtime entrypoint and available tools for `preStop`.

### 9.3. Sidecar Containers Also Have Lifecycles

If a Pod includes sidecars (proxies, log collectors, service mesh), terminating sidecars early can break in-flight requests. Kubernetes provides special semantics for **native sidecar containers** in supported versions, allowing sidecars to terminate after main containers in proper order. For regular sidecars without this feature, termination ordering is not guaranteed. Verify implementation/version and measure actual request draining.

## 10. Graceful Shutdown in Spring Boot Is Not Pod Draining

With `server.shutdown: graceful`, upon receiving a shutdown signal, supported web servers stop accepting **new connections/requests** and wait for in-flight requests to finish within lifecycle timeouts. Spring Boot emits lifecycle events, switches readiness state to `REFUSING_TRAFFIC`, and closes its context.

However, Spring Boot **cannot know** whether ACK ALB has removed the Pod IP from the backend server group yet. Therefore, you must coordinate Java config with **ingress/backend registration** sync delays.

### 10.1. Short HTTP Requests

For example, a `POST /orders` request typically finishes in 0.5 seconds. When the Pod gets `SIGTERM`, graceful shutdown lets in-flight requests complete, rejects new ones, and closes resources cleanly. Ensure the process is not killed before the response is sent and transactions commit.

### 10.2. Long Transactions, Uploads, and Streaming

A 5 GB file upload, a 2-minute report query, an SSE stream, a WebSocket session, or a gRPC stream does not fit a 30-second drain window. You may need to:

- Offload long tasks to an **async job/queue**, returning a job ID to the client and storing state outside the Pod.
- Support safe **client retries** via idempotency keys for transactions with side effects.
- Implement checkpoints/resume for batches, committing offsets only after message processing completes.
- Increase termination grace where infrastructure allows; monitor actual drain durations instead of setting infinite timeouts.
- Design clean close protocols for WebSocket/SSE/gRPC, signaling clients to reconnect to other backends.

**Never treat a long grace period as an absolute guarantee:** node crashes, OOM kills, Spot interruptions, or force-deletes can still terminate processes before cleanup finishes. Safety must live at the **application/data layer**.

### 10.3. Background Jobs, Consumers, and Schedulers

For Kafka/RocketMQ/MNS consumers or event workers, HTTP readiness does not protect the full consumer lifecycle. During shutdown:

1. Stop polling for **new batches/messages**.
2. Finish or checkpoint active tasks within the time budget.
3. Commit offsets/acks **only after** side effects complete per processing semantics.
4. Close consumer threads, DB connections, file handles, and telemetry exporters.
5. Exit the process before the grace deadline.

If a job cannot finish in time, design for **at-least-once + idempotent processing** or appropriate transactions; never ack a message before persisting data and hope shutdown will always save you.

## 11. ACK ALB/SLB: Why Pod Ready Is Not Enough for Zero-Downtime

In ACK, the north-south entry point may be **Application Load Balancer (ALB) Ingress**, **Classic Load Balancer (CLB/SLB) Service LoadBalancer**, NLB, or another gateway. Controllers sync backend server groups with Kubernetes state **asynchronously**.

Two common failure modes:

1. **New Pod turns Ready before ALB finishes adding the target and passing health checks.** The Deployment deletes an old Pod too soon, leaving a gap that yields 502/503/504 errors.
2. **Old Pod receives SIGTERM/exits before ALB deregisters the backend.** During that window, ALB keeps trying to connect to the terminated target.

ACK documentation (November 2026) recommends coordinating **readiness probes, readiness gates, preStop hooks, and LB connection draining** to minimize traffic loss during rolling updates. Each mechanism covers a **different gap**.

| Mechanism | Gap Addressed |
|---|---|
| Readiness probe | Pod is marked eligible only when the app can actually serve |
| Readiness gate | Waits for ALB/SLB target registration/health when supported by the controller |
| `preStop` delay/drain hook | Keeps the process alive long enough for controllers to remove the old backend |
| App graceful shutdown | Finishes active requests after stopping new ones |
| ALB/SLB connection draining | Handles connections/requests already routed to the backend before target removal |
| RollingUpdate + PDB | Maintains sufficient replicas during planned changes |

### 11.1. ALB Connection Draining Does Not Keep Containers Alive for Kubernetes

For **ALB Ingress**, connection draining has its own timeout. ACK documentation emphasizes that **ALB does not keep Pods alive until draining completes**; `terminationGracePeriodSeconds` and `preStop` must handle that on the Kubernetes/app side. Setting ALB draining to 60 seconds while the Pod exits in 20 seconds can still sever in-flight connections when the target dies.

ALB Ingress annotations:

```yaml
# metadata.annotations snippet on an ALB-backed Ingress resource.
# Apply only when supported by your ALB Ingress Controller version.
alb.ingress.kubernetes.io/connection-drain-enabled: "true"
alb.ingress.kubernetes.io/connection-drain-timeout: "30"
```

Verify exact annotation names against current ALB Ingress docs at deployment time. **Do not copy ALB annotations onto a CLB Service**, as they are different implementations.

### 11.2. Service LoadBalancer Using CLB/SLB

ACK also supports annotations for **Service type LoadBalancer** backed by CLB/SLB:

```yaml
# metadata.annotations snippet on a CLB-backed Kubernetes Service.
service.beta.kubernetes.io/alibaba-cloud-loadbalancer-connection-drain: "on"
service.beta.kubernetes.io/alibaba-cloud-loadbalancer-connection-drain-timeout: "30"
```

These annotations do not automatically apply to NLB, ALB, or other gateways and carry listener/protocol conditions. Check the **actual LB type, controller version, health check timeout, and backend routing mode**. Connection draining does not replace readiness/liveness or application design for long-running requests.

## 12. Readiness Gates: Coupling Kubernetes Ready to ALB Target Health

On supported ACK ALB Ingress setups, the controller can manage the custom condition **`target-health.alb.k8s.alibabacloud`**. When a Pod template declares this readiness gate, the controller must set the condition to `True` based on ALB target health before Kubernetes marks the Pod Ready.

```yaml
# Snippet: spec.template.spec in a Deployment backed by supported ALB Ingress.
readinessGates:
  - conditionType: target-health.alb.k8s.alibabacloud
```

This is **not** a fourth kubelet probe. A readiness gate requires an external controller to update the **Pod condition**. If the controller is missing, lacks permissions, is disabled, or the condition name is misspelled, Pods can stay **`ContainersReady=True` yet `Ready=False` indefinitely**.

### 12.1. What Happens When a New Pod Starts?

```mermaid
sequenceDiagram
    autonumber
    participant D as Deployment Controller
    participant P as Pod v2
    participant K as Kubelet
    participant A as ACK ALB Ingress Controller
    participant LB as ALB Backend Group
    D->>P: Create Pod v2
    K->>P: startup → liveness/readiness
    P-->>K: HTTP /readyz = 200
    K-->>D: ContainersReady=True
    A->>LB: Register Pod v2 target IP
    LB-->>A: Target passes health check
    A->>P: Set readinessGate condition=True
    P-->>D: Pod Ready=True
    D->>D: Wait minReadySeconds/rollout, then replace old Pod
```

This flow is conceptual; exact timing depends on the controller and health check intervals. A Pod passing container health checks whose gate is not yet `True` **is not considered Ready**, reducing traffic drops during backend swaps.

### 12.2. Do Not Copy Readiness Gates Across LB Types

ACK documentation for **Service LoadBalancer/SLB** also illustrates conditions like `service.readiness.alibabacloud.com/<service-name>` on compatible controllers and versions. That condition **is not interchangeable** with ALB Ingress's `target-health.alb.k8s.alibabacloud`. A Pod cannot arbitrarily reuse the same readiness gate across different Service, Ingress, or gateway implementations.

Before enabling, verify:

- Supported ACK cluster type, Kubernetes version, and ALB/SLB controller.
- Exact case-sensitive condition name and Service/Ingress configuration.
- Controller permissions to patch Pod status and active target reconciliation.
- `kubectl describe pod` actually shows the readiness gate flipping when the backend becomes healthy.
- During a rollout test, old Pods are **not** deleted while the new Pod is only `ContainersReady` and not yet `Ready`.

## 13. RollingUpdate, PDB, and Ordering New Versions into Service

In a Deployment, `RollingUpdate` replaces Pods gradually rather than stopping all of them at once. Safe rollouts require all of the following:

- **Headroom capacity:** Cluster has spare CPU/RAM, IPs, ECS/ENI quotas, and room for `maxSurge`.
- **Meaningful readiness:** New Pods do not report ready until the app and routes can truly serve.
- **LB backend ready:** Use readiness gates when supported by the ACK ALB/SLB controller and required by the architecture.
- **PreStop and graceful exit:** Old Pods do not die before routes and active connections have shifted cleanly.
- **PDB for voluntary disruptions:** Node drains or upgrades do not take down too many replicas simultaneously.

### 13.1. Calculating `maxSurge` and `maxUnavailable`

Assume a Deployment with `replicas: 3`:

| Setting | Meaning During Rollout | Consequence |
|---|---|---|
| `maxSurge: 1` | Can create up to 1 extra Pod (4 total) | Requires capacity for the 4th Pod |
| `maxUnavailable: 0` | Does not proactively drop Available replicas below 3 during update | Rollout waits if new Pods fail readiness |
| `minReadySeconds: 10` | Pod must stay Ready for 10s before counting as Available | Reduces risk of flapping Pods advancing rollout |
| `progressDeadlineSeconds: 360` | Time limit for lack of progress | Deployment flags deadline error; **does not auto-rollback by default** |

Combining `maxUnavailable: 0` with a broken readiness gate can **stall** the rollout, yet at least it avoids deleting healthy serving Pods before new Pods are Ready. That is a signal to fix the gate, not an excuse to disable readiness.

### 13.2. Deployment Status vs. Pod Status

`kubectl get deployment` might show `READY 3/3`, yet you still need to inspect `AVAILABLE`, `UP-TO-DATE`, rollout conditions, and terminating Pods. A Pod can be `ContainersReady=True` while `Ready=False` due to `readinessGates`. Conversely, internal `Ready=True` does not guarantee external DNS or LB routes have finished updating.

### 13.3. PDB and Rolling Deployments

PDB primarily protects against voluntary evictions through the **Eviction API**; it does not govern `maxUnavailable` during a Deployment's own rolling update. The Deployment controller uses its own rollout strategy to maintain replicas; PDB remains vital during node drains, managed upgrades, or ACK auto-repairs.

A PDB with `minAvailable: 3` on three replicas **can block drains indefinitely** unless an extra Ready Pod exists. `minAvailable: 2` for three replicas is a balanced example, though you must still assess AZ outage risk and real SLOs.

## 14. Budgeting Shutdown Timing from Measurements

Let:

```text
T_route   = time for EndpointSlice/Ingress/ALB to propagate backend removal
T_prestop = time preStop keeps the Pod alive
T_app     = max time for app to finish in-flight work + cleanup after SIGTERM
T_margin  = buffer for scheduling, load variance, network, and lifecycle phases

Basic design condition:
terminationGracePeriodSeconds
    > T_prestop + T_app + T_margin

Also verify:
  preStop provides enough buffer for measured T_route,
  LB connection drain timeout and app lifetime do not conflict,
  long-running requests/jobs have dedicated handling.
```

**Hypothetical** example, not a fixed recommendation:

| Quantity | Measured/Configured Value | Explanation |
|---|---|---|
| ACK ALB backend deregistration p99 | 6 seconds | Measured in actual controller/region/environment |
| `preStop` route buffer | 8 seconds | Greater than p99 with margin |
| Spring Boot configured shutdown timeout | 25 seconds per phase | Measure actual total; do not assume a single phase |
| Pod max graceful termination time | 50 seconds | Example covering 8+25+17s buffer if only one phase takes max time |
| ALB connection draining | 30 seconds | Allows existing connections to complete per ALB config |

**Note:** `8+25+17=50` is only illustrative assuming a single Spring phase blocks up to 25s. If the app has multiple `SmartLifecycle` phases, event listeners, WebSockets, log exporters, or 45-second requests, total shutdown can exceed the budget. Measure your real application and tune `terminationGracePeriodSeconds` accordingly.

### 14.1. `preStop sleep` Is Only Part of the Solution

Example:

```yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 8"]
```

Keeping the process alive helps LB deregistration propagate, but **sleep alone does not drain in-flight requests** or stop new job consumption. The app still needs graceful shutdown. On shell-less images, use the native lifecycle `sleep` handler if supported by your Kubernetes version or a secured internal drain mechanism; verify cluster and image support first.

### 14.2. Active Drain Notification via `preStop`

An advanced pattern uses `preStop` to notify the app directly:

```text
Kubelet initiates Pod deletion
  -> invokes preStop hook
     -> app flips readiness to REFUSING_TRAFFIC
     -> waits for LB sync / actively stops polling new jobs
  -> kubelet sends SIGTERM
     -> Spring graceful server stop + cleanup
  -> exits before grace deadline
```

If using an internal HTTP endpoint such as `POST /internal/drain`, **strictly restrict access** so external callers on the Internet cannot instruct your app to "stop serving." An HTTP `preStop` hook must ensure the port and handler are active; keep liveness/readiness separate from drain triggers. Never give `/readyz` side effects.

### 14.3. Liveness/Startup Termination Grace Period

On supported Kubernetes versions, `terminationGracePeriodSeconds` can be set **at the liveness or startup probe level** to override container termination grace on probe failure; this parameter **does not apply to readiness probes**. When both Pod-level and probe-level grace periods exist, check kubelet precedence for your version. Never accidentally set probe-level grace so short that the JVM cannot shut down cleanly when restarted by a liveness failure.

## 15. Relationships with Security, Networking, and Dependencies

Never expose Actuator publicly or grant overly broad RAM permissions just to keep health probes "green." Probes are internal kubelet traffic, yet the application must still be shielded from unauthorized requests.

### 15.1. Three Access Planes to Distinguish

| Plane | Caller | Required Protection |
|---|---|---|
| Client → Ingress/ALB → Service | End users / other apps | TLS, auth, rate limiting, WAF as needed |
| Kubelet → Pod probe port | Kubelet on worker node | Pod network/CNI, minimal-info endpoints, no auth blocking kubelet |
| Operator/metrics → Admin Actuator | Prometheus/ARMS/SRE | RBAC, NetworkPolicy, access control, restricted endpoints |

If a NetworkPolicy or Terway security group blocks kubelet from reaching the Pod, HTTP readiness/liveness probes will fail even though `curl` from inside the container returns 200. Always test the **real network path kubelet → Pod IP** under ACK CNI, not just `localhost:8080`.

### 15.2. Do Not Gate Liveness Behind JWT Login

Health endpoints should return compact responses with minimal disclosure, clear status codes, and **be reachable by kubelet**. If Spring Security redirects `/livez` to a login page, kubelet may interpret the `302` as HTTP probe success under certain conditions. Test that health endpoints never redirect or return a login body when the app is broken.

Add explicit security rules for `GET /livez` and `GET /readyz` with appropriate network restrictions; never expose `GET /actuator/env`, `/actuator/configprops`, or `/actuator/heapdump` publicly.

### 15.3. When the Database Loses Connectivity

If all three Spring Boot Pods check RDS inside liveness when RDS fails:

```mermaid
flowchart LR
    DB["Temporary RDS outage"]
    L["Liveness fails on all Pods"]
    R["Kubelet restarts every container"]
    W["JVM warm-up, connection storm"]
    O["5xx errors spike"]
    DB --> L --> R --> W --> O
```

This behavior **does not help RDS recover**. Decouple dependency health, use circuit breakers, bounded retries, and fallbacks where business logic permits. For readiness, decide deliberately whether to mark the entire service unready or return controlled errors on specific routes—that is a resilience design choice, not a default YAML line.

## 16. Observability: Distinguishing Slow Startup, Probe Failure, and Broken Draining

To prove low-error rollouts, measure across **multiple layers**:

| Metric / Event | Source | Question |
|---|---|---|
| Pod Ready condition by version/zone | Kubernetes/ACK | How many replicas are Ready during rollout? |
| Container restarts, `lastState` | `kubectl describe pod` / metrics | Did liveness/startup fail or was it OOMKilled? |
| Kubelet events `Unhealthy`, `Killing` | Kubernetes events | Which probe failed, timed out, or returned what HTTP code? |
| Startup duration and `ApplicationReadyEvent` | App logs/APM | When did the app finish starting? |
| Readiness/liveness HTTP p95/p99 | App metrics/kubelet telemetry | Are probes slowing down due to GC/CPU/locks? |
| EndpointSlice `ready`/`terminating`/`serving` | Kubernetes API | Was the backend removed at the K8s layer? |
| ALB target health & register/deregister latency | ACK/ALB controller, LB metrics/logs | Has the LB synced targets and drained connections? |
| Ingress 502/503/504 and request failures | ALB/CLB/SLS/ARMS | Is there user-facing disruption? |
| In-flight requests and shutdown duration | Spring Boot/Micrometer/ARMS | Did the app exit early or hit the grace limit? |
| PDB `disruptionsAllowed` | Kubernetes | Can node drains evict safely? |
| Rollout condition and version transition time | Deployment status/events | Is the rollout stuck on readiness or capacity? |
| ECS CPU/RAM, GC pauses, OOM | CloudMonitor/APM | Are probes timing out from resource starvation? |

### 16.1. Avoiding Data Leaks via Health/Logs

Health endpoints must never expose secrets, tokenized URLs, DB connection strings, RAM AccessKeys, or excessive internal detail. Configure Spring Boot detail visibility by role; in metrics, use labels like app/namespace/zone/version—**never high-cardinality labels like user IDs, session tokens, or full request URLs**.

### 16.2. SLOs to Measure

Never claim "zero downtime" solely because `kubectl rollout status` succeeded. Check:

- User-facing **HTTP success rate** before, during, and after rollout.
- **5xx and connection resets** separated by ALB/Ingress vs. backend.
- **p95/p99 latency** across the full Client → ALB → Pod path, not just app method timers.
- **Number of requests severed during SIGTERM** and connection close times.
- **Duration Pods spend `Ready=False` before `Ready=True`**, including ALB readiness gates.
- **Restarts from liveness/startup** vs. self-exiting app errors.

If APM shows app methods all complete under 100 ms while ALB logs 502s during rollouts, investigate **backend deregistration/readiness propagation** instead of optimizing SQL alone.

## 17. Direct Diagnostic Commands in ACK

The commands below target **authorized contexts/namespaces** and are read-only by default:

```bash
# Verify the right cluster/context and namespace before running anything.
kubectl config current-context
kubectl get deployment -n commerce
kubectl get pods -n commerce -l app=order-api -o wide
kubectl get svc -n commerce order-api
kubectl get pdb -n commerce

# Inspect readiness, startup/liveness failures, and container restarts.
kubectl describe pod <VERIFIED_POD_NAME> -n commerce

# Inspect events chronologically.
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp

# View logs from current and previous container runs.
kubectl logs -n commerce <VERIFIED_POD_NAME> -c app --tail=100
kubectl logs -n commerce <VERIFIED_POD_NAME> -c app --previous --tail=100

# Inspect EndpointSlices for the Kubernetes Service.
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=order-api

# Inspect detailed Pod conditions, including readiness gates.
kubectl get pod -n commerce <VERIFIED_POD_NAME> -o yaml

# Watch rollout without modifying the workload.
kubectl rollout status deployment/order-api -n commerce --timeout=6m
```

Replace `<VERIFIED_POD_NAME>` with an actual Pod name. `--previous` may return nothing if the container has never restarted. Outputs containing env/volume references or private logs must be handled per security policy.

### 17.1. Querying Health Endpoints from an Authorized Environment

```bash
# Localhost test inside a lab ECS/Pod that has curl.
# Verify app network/port first.
curl -i --max-time 3 http://127.0.0.1:8080/livez
curl -i --max-time 3 http://127.0.0.1:8080/readyz

# If using Actuator group paths instead of additional paths:
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health/liveness
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health/readiness
```

Testing `localhost` proves the web server responds **from inside the container**, not that kubelet can reach the Pod IP or that ALB passes health checks. For distroless images without shell/curl, use an authorized debug Pod in a test namespace or approved container debugging tools rather than installing ad-hoc packages into production images.

### 17.2. Inspecting EndpointSlice Conditions

Use `kubectl get endpointslice ... -o yaml` in a test environment to view `endpoints[].conditions.ready`, `terminating`, and `serving` if supported by your API/version. For a Terminating Pod, `ready=false` does not mean "zero in-flight requests remain"; check LB and application draining metrics.

## 18. Symptom-Based Troubleshooting Table

| Symptom | Common Cause | Priority Check |
|---|---|---|
| Pod `Running` but `0/1 Ready` | Wrong path/port, readiness failing, gate not True | `describe pod`, GET `/readyz`, conditions |
| Pod `CrashLoopBackOff` after cold start | Liveness/startup threshold too short or app crash | Events, `--previous` logs, startup timing |
| `Startup probe failed: connection refused` | App hasn't bound port, wrong address/port, timeout | `kubectl describe`, server logs, Pod IP |
| `Readiness probe failed: HTTP 401/403` | Health route blocked by auth | Spring Security, endpoint mapping |
| Health returns 302 yet Pod stays Ready | Redirect treated as HTTP probe success | `curl -i`, login redirect config |
| Liveness keeps failing when RDS is slow | Liveness depends on DB | Remove external checks, stop cascading restarts |
| All Pods `Ready=False` when Redis fails | Readiness checks non-essential shared dependency | Review fallbacks/circuit breakers, readiness design |
| `ContainersReady=True` but `Ready=False` | Readiness gate not marked True by controller | Pod conditions, ACK ALB controller events |
| Rollout stuck on a new Pod | Image error, readiness fail, lacking `maxSurge` capacity, PDB/ALB gate | `describe deployment/pod`, HPA, quotas |
| ALB 502/504 during rollout | Old Pod exited before backend deregistration or mid-request | ALB logs, `preStop`, grace, draining |
| Terminating Pod still receives traffic | Endpoint/LB propagation lag and active keep-alives | EndpointSlice, LB backend list, access logs |
| SIGKILL after grace period | `preStop` + app cleanup exceeded `terminationGracePeriodSeconds` | Hook/TERM/exit timestamps, metrics |
| `preStop: exec` not found | Image lacks `/bin/sh` or `sleep` | Container image, kubelet event |
| HPA scales up but rollout fails | Lack of nodes/IPs, node pressure, unstable readiness | ACK node pool events, Pod/Node metrics |
| Node drain stuck | PDB blocking eviction or local data | `kubectl get pdb`, node workload inventory |
| WebSocket/SSE dropped on Pod swap | Grace too short, missing close/reconnect protocol | LB drain, app session logs, protocol timeouts |
| Long app shutdown leaves work unsaved | Job lacked checkpoint/commit, process killed | Queue offsets, idempotency, deadlines |

### 18.1. Investigation Order for 5xx Errors During Rollouts

```mermaid
flowchart TD
    A["5xx / connection reset during rollout"]
    B{"New Pods ContainersReady/Ready on time?"}
    C["Check startup/readiness, version, ALB gate"]
    D{"Old Pod terminated before LB removed backend?"}
    E["Check preStop, EndpointSlice, ALB deregister"]
    F{"In-flight requests finished before graceful deadline?"}
    G["Measure Spring shutdown, long requests, SIGKILL"]
    H["Check network, TLS, backend health, app 5xx"]
    A --> B
    B -- "No" --> C
    B -- "Yes" --> D
    D -- "Yes" --> E
    D -- "No" --> F
    F -- "No" --> G
    F -- "Yes" --> H
```

Never try to fix every issue simply by bumping `initialDelaySeconds` or `terminationGracePeriodSeconds`. If the root cause is a 401 on the health route, wrong port, ALB controller not setting a gate, or container OOM restarts, longer timers only mask symptoms.

## 19. Controlled Zero-Downtime Release Runbook

### 19.1. Before Rollout

1. **Select environment and context:** Verify the right ACK cluster, namespace, Ingress/controller, and traffic path; distinguish ClusterIP Service, CLB/SLB LoadBalancer, and ALB Ingress.
2. **Capture baseline:** Record request rate, HTTP 5xx, connection resets, p95/p99 latency, startup p95/p99, JVM GC, and RDS load.
3. **Verify probe paths:** Actuator exposes `/livez` and `/readyz` on the kubelet-probed port, returning clean 200/503 without redirects or login tokens.
4. **Verify container entrypoint:** Java process receives `SIGTERM`, `preStop` binaries exist in the image, no missing shell dependency.
5. **Verify replicas and AZs:** At least SLO-required replicas distributed across workers/AZs with capacity for `maxSurge`.
6. **Verify readiness gate:** If using ACK ALB/SLB gates, confirm controller capability and Pod status patch permissions.
7. **Verify PDB and grace budget:** Check `disruptionsAllowed`, request durations, ALB drain timeout, `preStop`, and Spring cleanup.
8. **Verify permissions/secrets:** New image needs no broad RAM permissions; secrets, env vars, and backward-compatible DB migrations are ready.

### 19.2. During Rollout

1. Deploy the new image with a deterministic tag/digest; never use mutable uncontrolled tags in production.
2. Watch new Pods: `Pending → Running/Starting → ContainersReady → Ready`, including readiness gates if used.
3. Verify ALB target health/registration before old Pods begin terminating.
4. Watch old Pods: endpoint marks `ready=false`, LB deregisters, `preStop` runs, Java handles `TERM`, and in-flight requests drain.
5. Watch error rates and request-level traces continuously; if thresholds breach, **halt/roll back per procedure** instead of replacing remaining Pods.
6. Never force-delete an old Pod merely because it stays `Terminating` for tens of seconds—that may be expected drain time.

### 19.3. After Rollout

- Verify `kubectl rollout status`, desired/updated/available replica counts, restart counts, and zero unhealthy ALB backends.
- Compare 5xx rates and p99 latency against baseline, especially in the 1–3 minute windows around each Pod swap.
- Confirm no old Pods remain stuck in `Terminating` or `CrashLoopBackOff`; investigate any that do.
- Verify job/consumer offsets and ensure transactions were not double-processed.
- Record actual elapsed startup, LB registration, `preStop`, `SIGTERM`, and shutdown times; refine parameters from measurements.

## 20. Sizing Exercises: Designing Startup, Rollout, and Graceful Thresholds

### 20.1. Java Cold Start of 75–100 Seconds

Suppose a Spring Boot app exhibits:

```text
P50 startup:         40 seconds
P95 startup:         72 seconds
P99 startup:         95 seconds
Acceptable ceiling: 120 seconds
```

With `livenessProbe.failureThreshold=3`, `periodSeconds=10`, and no startup probe, kubelet will restart the JVM before initialization completes. Solution:

- Add a `startupProbe` with a **120–150 second** window (e.g., `periodSeconds=5`, `failureThreshold=30`) based on data plus margin.
- Keep liveness sensitive enough to catch deadlocks **after startup succeeds**.
- Keep readiness failing until the app can genuinely serve requests, rather than flipping Ready as soon as the port opens.
- If cold starts stretch abnormally due to DB migrations, fix migration architecture rather than raising startup thresholds indefinitely.

### 20.2. Rolling Out 3 Replicas with 1 Surge Pod

Assume each Pod requests **500m CPU and 1 GiB RAM**. During a `replicas=3`, `maxSurge=1` rollout, capacity is needed for a **4th Pod**—meaning at least 500m CPU / 1Gi RAM allocatable on eligible workers **on top of** overhead, namespace quotas, IPs, and scheduling constraints.

Without this headroom, the new Pod stays Pending and the Deployment stalls even with perfect probes. `maxUnavailable: 0` preserves serving capacity but surfaces capacity shortfalls immediately. Never temporarily lower `maxUnavailable` under live traffic without authorization to degrade availability.

### 20.3. Computing the Shutdown Budget

Assume:

```text
ALB backend removal p99:       6 s
PreStop delay:                 8 s
Spring app in-flight p99:     12 s
Resource cleanup:             6 s
Safety margin:               10 s

Minimum design for discussion:
  8 + 12 + 6 + 10 = 36 s
Choose terminationGracePeriodSeconds = 50 s for testing.
```

Still measure **actual app shutdown time after SIGTERM** across all phases. If requests take 45s or ALB deregistration has a 20s tail, 50s will not suffice. Use production-like data and **test Pod termination under load** to verify.

## 21. Comprehensive Lab on ACK

### 21.1. Goals and Scope

In a **test ACK managed cluster**, deploy Spring Boot `order-api` with two versions, `v1` and `v2`. Objectives:

- Simulated slow startup without triggering a liveness restart loop.
- Readiness failure removes the Pod from the Service **without restarting the container**.
- Liveness restarts only upon an unrecoverable test process state.
- During RollingUpdate, HTTP 5xx/connection resets under test traffic do not spike; test goal is **zero Pod-swap errors** within defined test traffic.
- Spring Boot completes in-flight requests after `SIGTERM` within the termination budget.
- If using ALB Ingress, test readiness gates and connection draining per controller support.

Never use production accounts, real customer data, or excessive traffic against shared infrastructure. Guard all fault simulations behind test-only feature flags in an isolated namespace.

### 21.2. Environment Preparation

| Component | Requirement |
|---|---|
| ACK cluster | Authorized test managed cluster |
| Kubernetes/ACK version | Supports probes/Deployment/PDB APIs and readiness gates if tested |
| Image | Spring Boot with Actuator and `/livez`, `/readyz` |
| Image entrypoint | JVM receives `SIGTERM` directly or shell script uses `exec` |
| Namespace | Dedicated `commerce` lab namespace |
| Deployment | 3 replicas, requests/limits, RollingUpdate with headroom |
| Service | ClusterIP or actual LB setup under test |
| Ingress/LB | ALB Ingress or Service LoadBalancer if testing north-south |
| Metrics | `kubectl`, ALB access logs/ARMS/SLS, or equivalent Prometheus |
| Traffic generator | Approved tool running moderate load |

### 21.3. Execution Steps

1. Create a lab namespace with suitable quotas, build the Actuator image, and confirm `/livez` and `/readyz` respond on port 8080.
2. Adapt the Deployment sample from Section 8 with a valid image, secrets/Service as needed, and deploy three replicas.
3. **Record baseline:** For 5–10 minutes without rolling out, measure QPS, 5xx, p95/p99, and Pod Ready/Restarts.
4. **Startup scenario:** Deploy a test version with a 75–100s startup delay; verify the startup probe prevents premature restarts and readiness stays False until ready.
5. **Readiness scenario:** Toggle a test flag forcing one Pod's readiness to return 503 (without breaking liveness); watch EndpointSlice update, verify `restartCount` stays flat, and traffic shifts cleanly to other replicas.
6. **Liveness scenario:** On an isolated lab Pod, simulate persistent liveness failure; verify kubelet restarts per threshold and collect Events. Never induce RCE/deadlocks on user-facing apps.
7. **Pod termination scenario:** Send a simulated 5–10s request and trigger a rollout/Pod delete in test; observe `preStop`, `SIGTERM`, response success, and process exit time.
8. **RollingUpdate scenario:** Under steady moderate load, deploy image `v2`; track new Pods becoming Ready, old Pods Terminating, HTTP 5xx counts, and ALB backend states.
9. **ALB gate scenario (if supported):** Enable `target-health.alb.k8s.alibabacloud`; verify `ContainersReady=True` waits for the gate before `Ready=True`.
10. **Contention test:** If quota permits, trigger an HPA scale-out; confirm ECS/Pod IP capacity and verify probes do not false-timeout under node CPU pressure.
11. **PDB scenario:** Drain an **authorized lab node** and confirm the Eviction API honors the PDB; verify graceful termination and readiness.
12. **Cleanup:** Roll back/delete only test resources after collecting data/logs; avoid force-deletes or `--grace-period=0` shortcuts.

### 21.4. Illustrative Practice Commands (Do Not Run Blindly on Production)

```bash
# READ-ONLY status commands in the test namespace:
kubectl get deploy,pod,svc,pdb -n commerce
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=order-api
kubectl rollout status deployment/order-api -n commerce --timeout=6m
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp

# MUTATING COMMANDS: run only in the right lab with approval.
# kubectl rollout restart deployment/order-api -n commerce
# kubectl rollout undo deployment/order-api -n commerce
# kubectl delete pod <VERIFIED_TEST_POD> -n commerce
```

If using `hey` for load generation, run only in authorized environments with bounded concurrency/duration against the lab domain. Example:

```bash
# Load test sample ONLY for an authorized lab URL; numbers are not SLA benchmarks.
# hey -c 10 -z 2m https://lab-api.example.com/api/catalog/public
```

Never stress-test production endpoints that charge money or write transactions. For `POST /orders`, use test data/idempotency keys and clean up synthetic orders per policy.

### 21.5. Evaluation Matrix

| Test | Expected Result | Evidence |
|---|---|---|
| Slow startup | No restart before startup threshold | Pod Events + startup timestamps |
| Readiness failure | Pod removed from Service endpoints, no restart | EndpointSlice conditions + `restartCount` |
| Liveness failure | Container restarts after threshold | Events + `lastState` + logs |
| Spring graceful | Valid in-flight requests finish within grace | Server logs, request traces, exit code |
| `preStop` | Hook runs, leaving time for app shutdown | `preStop`/`SIGTERM` timestamps |
| RollingUpdate | Replicas maintained, new Pods Ready before replacing old | Deployment conditions, Pod histories |
| ALB target registration | Readiness gate/health verified where needed | ALB target health + Pod condition |
| ALB connection drain | No severed in-flight requests within test scope | ALB access logs and client errors |
| PDB | Controlled evictions | `kubectl get pdb` + node drain logs |
| Observability | 5xx, p99, restarts, readiness, drain duration captured | Dashboards and alert plan |

### 21.6. Post-Test Report Template

```text
Cluster type / version:
Namespace / Service / image digest:
Replica count / AZ placement:
Startup p50 / p95 / p99:
Readiness timeout / period / failureThreshold:
Liveness restart count in test:
PreStop seconds / app shutdown duration:
ALB backend removal p95 / p99 (if measurable):
HTTP 5xx rate before / during / after rollout:
Connection reset count:
Grace timeout / SIGKILL evidence:
PDB disruptionsAllowed:
Rollback decision / follow-up owners:
```

A report lacking **measured timestamps and empirical metrics** does not prove zero-downtime deployment. Passing a lab test is not an SLA guarantee from Alibaba Cloud or Kubernetes against all infrastructure failures.

## 22. Production Design Checklist by Workload Type

Not every workload needs the exact same three probes. Design according to actual runtime behavior:

| Workload Type | Startup | Liveness | Readiness | Shutdown |
|---|---|---|---|---|
| Stateless Spring Boot API | Needed when JVM cold start is long | Lightweight HTTP `/livez` | `/readyz`, warm-up and serving capacity | `preStop` delay + `SIGTERM` + Spring graceful |
| Spring Boot API calling many external services | Enough time for local init | **Independent of all external services** | Reflects critical dependencies only, with fallback where possible | Bound retries, drain requests, close connection pools |
| WebSocket/SSE service | Checks server is truly listening | Process/event-loop health | Accepting new sessions? | Signal reconnect, close sessions gracefully |
| Background queue worker | Consumer/credential/connection init | Making progress / worker threads alive? | Accepting new jobs? (if separate readiness endpoint) | Stop polling, finish/checkpoint, commit/ack properly |
| CronJob/short batch | Usually no HTTP startup probe needed | Avoid restart loops re-running non-idempotent work | Usually no Service readiness | Kubernetes Job termination, checkpoints |
| Sidecar proxy | Per proxy lifecycle and readiness | Proxy health check | Ready to forward traffic? | Coordinate shutdown after main container where supported |
| Stateful DB operator | Operator provides specialized semantics | Do not invent arbitrary endpoints | Replication/quorum/leader status | Quiesce data, WAL/flush, PVC safety, failover |

### 22.1. Questions Required in Every Design Review

1. **When is a Pod Ready?** Server accepting requests, migrations done, cache warmed, LB target healthy?
2. **When should a Pod restart?** Only on unrecoverable process states, not merely because RDS is slow?
3. **What is startup p99?** Is it 60–120s or higher, with adequate headroom and CPU?
4. **What is the longest acceptable request loss?** Should long work move to async jobs/idempotency rather than infinite grace?
5. **Which LB is the ingress?** ALB Ingress, CLB Service, NLB, or service mesh; which readiness gates/draining are supported?
6. **Does RollingUpdate have enough capacity?** Room for `maxSurge` Pods, IPs, ECS quota, and PVC zones?
7. **Has shutdown been tested?** Does the JVM get `SIGTERM`? Is `preStop` present in the image? Do jobs/streams stop pulling new work?
8. **Where are SLOs observed?** Client errors, ALB logs, EndpointSlices, traces, Spring lifecycle?
9. **What if an AZ suddenly fails?** PDB/`preStop` cannot stop infrastructure loss; rely on multi-AZ replicas, DB HA, and retry/idempotency.
10. **Is there a rollback plan?** Old image, configs, migration compatibility, rollout pause strategy, and permissions?

## 23. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Pod Running means it is ready." | `Running` is a phase; `Ready` depends on container readiness and gates. |
| "Readiness failure makes kubelet restart the container." | Readiness failure marks the Pod unready; **liveness/startup failure** triggers restarts. |
| "Liveness should check DB, OSS, Redis, and Kafka to be thorough." | External outages can force simultaneous restarts across all Pods. |
| "Without liveness, a crashed process won't restart." | `restartPolicy` still restarts exited processes per controller/Pod spec. |
| "Startup probe keeps running forever to monitor." | Startup probe runs only until startup succeeds, then hands off to liveness/readiness. |
| "Lower `timeoutSeconds` is always safer." | Overly short timeouts cause false failures during GC, load spikes, or network jitter. |
| "`periodSeconds × failureThreshold` is an exact deadline." | It is an estimate; scheduling jitter and probe timeouts alter exact timing. |
| "An open TCP port means the business API is healthy." | TCP only confirms a socket handshake, not HTTP business logic health. |
| "An HTTP probe returning a 302 login redirect definitely fails." | 3xx redirects can be treated as success; test response codes and routes. |
| "Green Actuator on management port means main app port is green." | Two ports can starve separately; expose probe paths on the main port. |
| "Having three replicas guarantees zero-downtime rollouts." | You still need readiness, headroom, LB backend sync, and graceful exits. |
| "`preStop sleep 10` guarantees zero downtime." | Sleep only adds a delay; you still need app draining, `SIGTERM` handling, and LB config. |
| "`terminationGracePeriodSeconds` starts after `preStop` finishes." | The grace countdown starts as soon as Pod termination is requested. |
| "ALB connection draining keeps containers alive until timeout." | ALB cannot hold the JVM open for kubelet; coordinate Pod grace periods. |
| "Kubernetes removes endpoints instantly so old Pods get zero requests." | Propagation is asynchronous and existing connections may continue. |
| "Terminating EndpointSlices only have `ready=false`." | Supported versions also expose `terminating`/`serving` for draining. |
| "A readiness gate is identical to a kubelet readiness probe." | A gate is a Pod condition updated by an external controller. |
| "You can copy ALB readiness gates straight to CLB." | Conditions and controllers differ by LB type. |
| "`kubectl rollout status` succeeded means zero 5xx occurred." | Measure actual traffic and ALB/application logs. |
| "PDB prevents every incident that could kill a Pod." | PDB mainly governs voluntary evictions, not node/AZ failures. |
| "Setting `maxUnavailable=0` requires no extra ECS capacity." | `maxSurge` still needs capacity for new Pods before old ones exit. |
| "Keeping 5-minute HTTP requests inside Pods is HA." | Node crashes or force-deletes can kill processes; use idempotency/async. |
| "Just raise grace when shutdown fails." | You may need to fix image PID 1, callbacks, in-flight jobs, or LB sync. |
| "Observing Pod Ready alone is enough." | Track p95/p99, 5xx, connection resets, restarts, and ALB target status. |

## 24. Review Questions

1. Distinguish startup, readiness, and liveness probes by goal, failure behavior, and Pod impact.
2. Why is a `Running` Pod not necessarily `Ready=True`?
3. When a cluster-wide database drops for 10 seconds, why shouldn't DB health sit in liveness?
4. Does Kubernetes run liveness and readiness while the startup probe hasn't succeeded yet? Why?
5. If JVM startup p99 is 95 seconds, how would you choose `periodSeconds` and `failureThreshold` for startup?
6. How does an HTTP probe differ from a TCP probe in verifying business readiness?
7. Why must `successThreshold` be 1 for startup/liveness while readiness can be higher?
8. Why are `/livez` and `/readyz` on the main HTTP port often better than a separate management port?
9. When `/readyz` returns 503 on a Pod, what happens to `restartCount` and EndpointSlices?
10. Does `preStop` run before or after `SIGTERM`? Which budget is its duration deducted from?
11. With Spring Boot `server.shutdown: graceful`, why can ALB 502s still happen during rollouts?
12. Distinguish `ready`, `serving`, and `terminating` in EndpointSlice during Pod termination.
13. What timing gap does an ACK ALB Ingress readiness gate close that pure Kubernetes readiness probes miss?
14. Why must you never add `target-health.alb.k8s.alibabacloud` in a cluster lacking a controller that updates it?
15. What is the difference between `maxSurge: 1`, `maxUnavailable: 0`, `minReadySeconds`, and PDB `minAvailable: 2`?
16. If a new Pod needs 500m CPU and no worker has free capacity, what happens to a rollout even with perfect probes?
17. What metrics must you measure to size `terminationGracePeriodSeconds` against SLOs?
18. For a distroless image lacking `sh`/`sleep`, what happens to an exec shell `preStop`? How would you redesign it?
19. When a Pod handling `POST /orders` dies abruptly, why does the app need an idempotency key?
20. For WebSocket/SSE or long batch tasks, what mechanisms are needed beyond sleep and grace?
21. Which two paths help distinguish "healthy app with ALB 502" from "app returning 500 due to SQL errors"?
22. If `ContainersReady=True` but `Ready=False` persists, what are the first three causes to check?
23. Why can't a PDB keep three replicas alive when a Zone loses power suddenly?
24. Design a rollout experiment under load, recording baseline, Pod events, ALB target health, and post-change 5xx.

## 25. Official References

Use these sources to cross-check Kubernetes, Spring Boot, and ACK ALB/SLB integration semantics. In production, verify **Kubernetes version, ACK cluster type, controller version, Ingress class, LB type, and Spring Boot version**:

### Kubernetes

- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Deployments and Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Disruptions and Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)

### Spring Boot

- [Spring Boot — Actuator health groups and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot 3.3 — Graceful Shutdown (version comparison)](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)

### Alibaba Cloud ACK / ALB

- [ACK — Achieve zero-downtime rolling deployments with graceful shutdown](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments)
- [ACK — ALB Ingress readiness gates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-readinessgate-to-check-pod-readiness-before-associating-pods-with-alb-ingresses-during-rolling-updates)
- [ACK — preStop for ALB Ingress rollout](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-prestop-hook-to-implement-smooth-offline-pods-during-the-rolling-upgrade-of-alb-ingress-backend-pods)
- [ACK — ALB Ingress configuration dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary)
- [ACK — Troubleshoot Kubernetes Service issues](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/service-troubleshooting-2)
- [ACK — Advanced ALB Ingress configurations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/advanced-alb-ingress-configurations)

**Verification date:** November 2026. ACK rollout/graceful shutdown docs were updated in November 2026; ALB readiness gate and `preStop` docs received updates in 2026. Example figures like 120–150s startup, 50s grace, and 8s `preStop` **are not SLAs or universal defaults**. Actual parameters must be measured against your workload, region, and routing path.

**Conclusion:** To run Kubernetes reliably on ACK, separate **"has started" (startup)**, **"is alive" (liveness)**, and **"ready for traffic" (readiness)** into three signals with clear responsibilities. During Pod replacements, coordinate **EndpointSlice/ACK load balancer routing, preStop, SIGTERM, Spring Boot graceful shutdown, RollingUpdate/PDB, and capacity headroom**. Only by testing under load and measuring 5xx, p99, and in-flight requests can operations teams verify reduced disruption during deployments and node reclamations.
