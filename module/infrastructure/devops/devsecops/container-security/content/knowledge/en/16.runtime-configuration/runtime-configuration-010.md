# Healthchecks, Process Lifecycle, and Behavior When Limits Are Exceeded

## 1. Opening Scenario: Container "Running" While the Service Still Fails

A payment-processing API runs in Kubernetes. The dashboard shows most Pods still in the `Running` state. However, customers encounter HTTP 503 errors, monitoring records rising latency, some Pods keep restarting, and others are removed from the Service's endpoint list. Operators propose increasing the replica count, without knowing the root causes:

- The application receives SIGTERM but does not stop accepting requests or complete in-flight transactions.
- `readinessProbe` fails because the database is temporarily slow, even though the HTTP process is still functioning.
- `livenessProbe` times out during CPU throttling, causing the kubelet to restart an application that could otherwise have recovered.
- A container exceeds its memory limit and gets cgroup OOM-killed without time for graceful shutdown.
- The node runs low on resources so the kubelet evicts the Pod, yet the team confuses this with a per-container OOM.
- A Docker `HEALTHCHECK` reports `unhealthy`, yet Docker Engine does not automatically restart the container solely because the health status changed.

This is not merely an availability problem. Healthcheck, lifecycle, and resource control configurations also affect **security**: restart loops can cause loss of observability, missing limits can enable denial of service, improper shutdown can leave work in an inconsistent state, and overly broad probes can expose internal state.

This lesson belongs to the **Runtime Configuration** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module, connecting knowledge of image hardening, Linux permissions, secrets, Kubernetes Pod policy, runtime monitoring, and incident response. The focus is on designing **predictable behavior when the system is healthy, degraded, and overloaded**, and then proving state with evidence rather than just looking at green indicators on a dashboard.

> **Principle:** A healthcheck is a *scoped signal*, not proof that a container is secure; a restart is a *conditional recovery measure*, not a fix for vulnerabilities; resource limits are *resource consumption boundaries*, not a substitute for capacity planning or other security controls.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between process alive, health, readiness, startup, availability, and security posture.
2. Design a Docker `HEALTHCHECK` and understand `starting`/`healthy`/`unhealthy` states along with self-healing limitations.
3. Choose the right Kubernetes `startupProbe`, `readinessProbe`, and `livenessProbe` according to application behavior.
4. Explain PID 1, exec/shell form, SIGTERM, SIGKILL, graceful shutdown, zombie reaping, and the termination grace period.
5. Distinguish Kubernetes resource **requests** and **limits**, CPU throttling, container OOM, node-pressure eviction, PID exhaustion, and ephemeral-storage exhaustion.
6. Diagnose `CrashLoopBackOff`, `OOMKilled`, `Evicted`, probe failures, and `ImagePullBackOff` without confusing their causes.
7. Design runtime protections: non-root, read-only rootfs, dropped capabilities, network policies, and probe endpoints that do not leak secrets.
8. Complete a safe lab using Docker/Python and read-only Kubernetes or simulated data, without intentionally causing OOM on a shared host.
9. Build checklists, monitoring metrics, and runbooks to verify remediation after configuration changes.

## 2. Six Concepts Often Conflated

| Concept | The Real Question | What It Does Not Automatically Prove |
|---|---|---|
| **Process running** | Does the main process PID still exist? | The application processes requests correctly |
| **Liveness** | Is the process stuck enough to require a restart? | The service is immediately ready to receive traffic |
| **Readiness** | Should this instance receive traffic from the Service? | The process is free of bugs/CVEs |
| **Startup** | Has the application finished its initialization phase? | The runtime will stay stable forever |
| **Health status** | What does a specific configured check currently return? | All dependencies/processing paths are healthy |
| **Security posture** | Do image, permissions, config, secrets, and behavior meet policy? | The workload cannot be attacked |

An HTTP endpoint returning 200 might only prove that the application can answer a very simple request. If that endpoint does not check critical processing paths, the healthcheck can produce a **false positive**. Conversely, if liveness requires a database check to pass at all times, a brief DB incident can cause a **false negative** and mass restart loops.

### 2.1. Health Is Not Readiness

A service can be alive yet **temporarily unready** because it has not finished loading a model, has not warmed its cache, or is draining connections during shutdown. In such cases, it should normally be pulled from load balancing via readiness rather than immediately killing or restarting the process.

### 2.2. Health Is Not a Security Scan

An image containing libraries with CVEs, tokens baked into layers, or a process running as root can still pass every probe. Healthchecks do not replace SBOM/vulnerability scanning, image signatures, Pod Security Admission, and runtime detections.

### 2.3. Health Is an Ongoing Check, Not a Promise

Probes run periodically, have timeouts, and incur a lag between actual state and observed state. An instance can pass a probe one moment and fail the next request. Avoid claiming that `Ready=true` means **every request will succeed**.

## 3. Defining the Health Contract Before Writing Probes

### 3.1. Sample Contract for an API

~~~text
/startupz → 200 when initialization is complete; 503 while still starting
/livez    → 200 if the internal event loop/worker is still serving;
            503 if an unrecoverable deadlock/stuck process state is detected
/readyz   → 200 if the instance should receive requests;
            503 if draining, not yet warmed, or an essential dependency has failed
~~~

This is an illustrative application pattern; there is **no mandatory standard** requiring these exact three paths. Prioritize probes that are **lightweight, fast, bounded by a timeout, free of sensitive data, and have clear behavior when dependencies fail**.

### 3.2. Which Dependencies Should Appear in Liveness?

Normally, you **should not** put database queries, external payment gateway calls, external DNS checks, or migrations inside liveness. Reasons:

1. Dependency failures are not always resolved by restarting.
2. When many replicas restart together, load spikes during recovery and prolongs the outage.
3. Probes can generate additional traffic against an already overloaded dependency.
4. Restarts can drop requests, interrupt transactions, or consume significant resources during reinitialization.

If a process truly deadlocks and only a restart can recover it, liveness can inspect a carefully designed internal heartbeat/health state. However, a **health endpoint that blindly always returns 200** also creates an observability blind spot.

### 3.3. Which Dependencies Should Appear in Readiness?

Depending on service characteristics:

- An API that strictly requires a queue connection to accept requests may return Not Ready when it cannot handle new requests.
- A service that can serve cached data while the DB is slow does not necessarily have to fail readiness on every DB error.
- An API shutting down must stop accepting new traffic, even while finishing older requests.
- In a read-only service, if the primary database fails while replicas remain healthy, it may still be Ready under its contract.

You must consider **correlated cluster-wide failures**. A cluster-wide DB check inside readiness can pull all replicas out of a Service at the exact moment the system needs graceful degradation.

### 3.4. Probe Endpoints Can Be Abused

An overly verbose endpoint can disclose package versions, internal hostnames, secrets, or authentication state. A probe executing a heavy query repeatedly can cause resource exhaustion. Never return stack traces, tokens, environment variables, or customer data in health responses.

## 4. Docker HEALTHCHECK: Function, Syntax, and States

### 4.1. Dockerfile Example

~~~dockerfile
# TEMPLATE: verify that the tool exists in the image.
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

HEALTHCHECK --interval=15s --timeout=3s \
  --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/livez', timeout=2).read()"]

CMD ["python", "-u", "/app/app.py"]
~~~

This is a Python application template; `app.py` will be provided in Lab A. Production requires a verified base image/manifest digest, not just a mutable tag. The `interval`/`timeout`/`retries` timings are illustrative choices; tune them based on service latency and runtime capacity.

### 4.2. How Docker Handles Exit Codes

The Docker healthcheck process runs inside the container on a schedule. By healthcheck convention:

- Exit code `0`: the check succeeded.
- Exit code `1`: the check failed.
- Exit code `2`: reserved; do not use as an arbitrary status.

Docker can report health states `starting`, `healthy`, and `unhealthy`. The `start-period` window gives the application time to start up during which failures do not count toward transitioning to `unhealthy`. A **successful healthcheck during the start period** still updates state/counters; do not treat `start-period` as an absolute "ignore every result" window.

### 4.3. Parameters

| Option | Meaning | Notes |
|---|---|---|
| `--interval` | Time between healthcheck runs | Excessively high frequency wastes resources |
| `--timeout` | Maximum time for a single check | If blocked, check may fail even if app is only temporarily slow |
| `--retries` | Consecutive failures to mark unhealthy | Not equivalent to Docker auto-restart count |
| `--start-period` | Startup grace window for failure accounting | Useful for slow-starting apps |
| `--start-interval` | Check interval during start period on supported Docker versions | Verify Engine/API version before using |
| `HEALTHCHECK NONE` | Disables an inherited base-image healthcheck | Requires justification and policy review |

Do not apply a single default timeout/interval to every workload. An application taking 2 minutes to start has different needs than an HTTP API starting in a few seconds.

### 4.4. `CMD` and `CMD-SHELL`

Exec form example:

~~~dockerfile
HEALTHCHECK CMD ["python", "-c", "import sys; sys.exit(0)"]
~~~

Shell form example:

~~~dockerfile
HEALTHCHECK CMD-SHELL test -f /tmp/ready.flag || exit 1
~~~

**Exec form** avoids unintended shell interpretation, whereas shell form is appropriate if shell pipelines/operators are genuinely needed. Never concatenate untrusted user data into a shell healthcheck command. `sys.exit(0)` is only for syntax illustration, **not a meaningful healthcheck**.

### 4.5. Inspecting Health State and History

~~~bash
# Only for a lab container you own.
docker inspect --format '{{json .State.Health}}' RUNTIME_LAB_CONTAINER
docker ps --filter "name=RUNTIME_LAB_CONTAINER"
docker events --filter container=RUNTIME_LAB_CONTAINER \
  --filter event=health_status
~~~

`docker events` can stream continuously until stopped; use it only in controlled lab sessions. Healthcheck output can contain the command or error details, so avoid inadvertently writing secrets to logs.

## 5. Docker Health Status Does Not Equal a Restart Policy

### 5.1. Does Docker Engine Automatically Restart an `unhealthy` Container?

**Not under default Docker Engine behavior solely because its health state is `unhealthy`.** Health state is a separate signal from process state and restart policy. Docker restart policies such as `no`, `on-failure`, `always`, or `unless-stopped` primarily govern behavior when a container **exits**, according to specific semantics and versions.

A container whose PID 1 is still running while its healthcheck repeatedly returns nonzero may show `Up ... (unhealthy)` yet **never be automatically restarted**. Docker Swarm, Compose orchestration, external monitoring services, or custom controllers may add their own health-handling mechanisms — you must look at the **exact management layer**, rather than generalizing from one environment to another.

### 5.2. A Restart Loop Is Not a Root Fix

If a process crashes after a few seconds, a restart policy can trigger an infinite loop. Consequences:

- Loss of in-flight requests and transient state.
- Increased CPU/disk/network usage from repeated startups.
- Log noise that obscures the root cause.
- Potential self-inflicted DoS if a dependency remains broken.

You must diagnose exit codes, signals, memory, configuration, secrets, and startup behavior. Simply increasing restart counts will not fix the application.

### 5.3. Compose `healthcheck` and `depends_on`

Docker Compose supports `healthcheck` configuration and, in appropriate Compose versions, `depends_on` with conditions such as `service_healthy` to **wait for a dependency to reach a healthy condition when starting dependent services**.

~~~yaml
# Illustrative TEMPLATE; does not guarantee the dependency stays healthy.
services:
  api:
    image: registry.example.invalid/training/api@sha256:REPLACE_WITH_DIGEST
    depends_on:
      db:
        condition: service_healthy
  db:
    image: registry.example.invalid/training/db@sha256:REPLACE_WITH_DIGEST
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

Images and healthchecks in this example are **placeholders**, not directly deployable. `depends_on` does not guarantee that the API remains healthy **after startup** if the database later fails; the application still needs retries, timeouts, circuit breaking, and graceful degradation.

### 5.4. Docker HEALTHCHECK Differs from Kubernetes Probes

Kubernetes **does not use the Dockerfile HEALTHCHECK by default** to determine readiness or liveness. Define probes explicitly in the **PodSpec** according to the application and runtime, rather than assuming a healthcheck baked into an image will be enforced by Kubernetes.

## 6. Kubernetes Startup, Readiness, and Liveness Probes

### 6.1. Comparing Exact Actions

| Probe | Question Asked | When Failure Threshold Is Reached |
|---|---|---|
| **startupProbe** | Has the application finished starting? | Kubelet may restart the container per probe failure rules |
| **readinessProbe** | Should this instance receive Service traffic? | Pod/container is marked Not Ready; endpoint is not selected for normal traffic |
| **livenessProbe** | Does the container need to be restarted? | Kubelet restarts the container per liveness rules |

When `startupProbe` is configured, Kubernetes delays running `livenessProbe` and `readinessProbe` until the startup probe succeeds. This prevents slow-starting applications from being restarted just because liveness starts too early.

### 6.2. PodSpec Template

~~~yaml
# TEMPLATE for analysis; image digest and environment values are placeholders.
apiVersion: v1
kind: Pod
metadata:
  name: probe-example
  namespace: training
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      ports:
        - name: http
          containerPort: 8000
      startupProbe:
        httpGet:
          path: /startupz
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /readyz
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
        successThreshold: 2
      livenessProbe:
        httpGet:
          path: /livez
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

This is an **academic template**; do not apply it without a real verified image and a review of the application, Service/Ingress/NetworkPolicy, quotas, `securityContext`, and resource budgets.

### 6.3. Readiness Failure Does Not Restart by Default

When `/readyz` fails enough consecutive checks, the kubelet updates the Ready condition and Service endpoints are adjusted according to the corresponding conditions/implementation. The container **is not restarted solely because of a readiness failure**. This is the appropriate mechanism for warming, draining, and temporary inability to serve.

Do not assume `NotReady` always stops traffic across every network path; direct Pod IP traffic, external load balancers, or custom routing may behave differently. Inspect both EndpointSlices and load balancer integration.

### 6.4. Liveness Failure Restarts the Container

If consecutive liveness failures exceed `failureThreshold`, the kubelet treats the container as needing a restart. During a restart, termination may still be governed by `terminationGracePeriodSeconds` depending on configuration and implementation. Liveness is not meant for reacting to every transient dependency error.

### 6.5. Startup Probe Protects Slow Startups

In the template, `periodSeconds=5` and `failureThreshold=24` provide **an approximate budget of 120 seconds** before startup failures trigger a restart, excluding specific scheduling/timing, timeouts, and initial delays. Do not treat that as an exact hard deadline.

Without `startupProbe`, `initialDelaySeconds` can be used on liveness/readiness, but `startupProbe` is usually better when startup duration varies. Choose numbers based on p95/p99 metrics and real startup behavior.

## 7. Probe Mechanisms and Security Costs

### 7.1. HTTP GET Probes

For Kubernetes HTTP probes, responses in the **200–399** range are considered successful under standard semantics; connection errors, timeouts, or status codes outside that range fail. A **302 redirect can still count as success** in supported Kubernetes configurations, so never use a redirect to "prove login authentication works."

Health endpoints should return simple, fast statuses—typically 200 when healthy and 503 when not—without secrets. The kubelet normally connects to the **Pod IP** on the configured port/path; an HTTP server bound only to `127.0.0.1` inside the container may be **unreachable** to a kubelet HTTP probe. When using HTTP probes, the application must listen on the appropriate interface (for example `0.0.0.0` paired with proper network/authorization controls).

### 7.2. TCP Socket Probes

A TCP probe tests whether a connection can be opened to the port; a server might accept TCP connections while application handlers are broken. Thus it is a **shallow check**: useful when no dedicated endpoint exists, but not proof that the application is truly ready.

### 7.3. Exec Probes

An exec probe runs a command inside the container; exit code 0 typically indicates success. No shell is needed when using a command array:

~~~yaml
readinessProbe:
  exec:
    command:
      - /app/probe
      - --mode=readiness
  periodSeconds: 10
  timeoutSeconds: 2
~~~

If the command genuinely requires shell operators, you must invoke `/bin/sh` explicitly; distroless images may **lack a shell**, so do not install a shell at all costs just for probing. Never embed tokens or passwords in probe commands, as they can leak via process arguments, pod specs, or diagnostic logs.

### 7.4. gRPC Probes

Kubernetes supports gRPC health checking in supported versions/configurations, typically using a numeric port and the standard gRPC health checking protocol. Built-in gRPC probes have limitations around hostnames, named ports, and TLS/authentication; they do not work out of the box with gRPC endpoints requiring TLS with client auth. You can consider an exec probe or dedicated healthcheck binary where appropriate, but never disable production TLS just because a probe fails.

### 7.5. Probe Frequency Can Become a DoS

A cluster with 500 Pods, each running a readiness probe executing a heavy DB query every second, can self-generate hundreds of queries per second against an already overloaded dependency. Design **lightweight O(1) probes** using cached internal state or bounded checks rather than opening business-data transactions.

### 7.6. Securing Probe Endpoints

- Do not include raw error messages containing internal IPs, credentials, or dependency topology in responses.
- Do not require static bearer tokens stored in PodSpec HTTP headers.
- If an endpoint should only serve kubelet, apply appropriate network/port/policy restrictions and access controls.
- Do not expose health endpoints on public Ingress unless necessary.
- Bound response size and latency; keep logs concise.
- Kubelet HTTP probes do not replace TLS protection for external production APIs.

## 8. Calculating Probe Thresholds and Avoiding Overload-Induced Restarts

### 8.1. Common Parameters

| Parameter | Effect | Common Mistake |
|---|---|---|
| `initialDelaySeconds` | Delays the initial probe run | Setting a fixed delay too low for variable cold starts |
| `periodSeconds` | Probe interval | Setting 1 second on an expensive endpoint |
| `timeoutSeconds` | Deadline per probe attempt | Setting it lower than actual latency under CPU throttling |
| `failureThreshold` | Consecutive failures to mark failed | Confusing with cumulative failures since Pod start |
| `successThreshold` | Consecutive successes to recover (can be >1 for readiness) | Setting >1 on liveness/startup (invalid per API constraints) |
| `terminationGracePeriodSeconds` | Window to stop processes before forced termination | Assuming the app always shuts down cleanly even on OOM kill |

### 8.2. Readiness Sizing Example

An API has a local health endpoint p99 around 150 ms under normal CPU, but under CPU pressure it can climb to 800 ms. With `timeoutSeconds=1`, `periodSeconds=5`, and `failureThreshold=2`, a brief bottleneck can pull the instance out of traffic.

Solutions include reducing probe cost, increasing CPU requests, or tuning timeouts/failure thresholds based on **actual measurements**, rather than blindly multiplying the timeout to 100 seconds. Probe timing must align with client tolerance and downstream health.

### 8.3. Distinguishing Recovery from an Overload Spiral

~~~mermaid
flowchart TD
  LOAD["Traffic surge or slow dependency"] --> CPU["CPU throttling / queue length increases"]
  CPU --> PRB["Probe timeout"]
  PRB --> BAD{"Which probe failed?"}
  BAD -->|"Readiness"| OUT["Remove instance from Service endpoints"]
  BAD -->|"Liveness"| RESTART["Restart + cold cache + lost in-flight work"]
  RESTART --> LOAD
  OUT --> FEWER["Fewer ready replicas → remaining replicas take more load"]
  FEWER --> LOAD
~~~

This loop does not occur in every deployment, but it serves as a warning: wrong probe semantics can **amplify an outage**. You need load testing, adequate capacity/replicas, and low-latency health endpoints.

### 8.4. Recovery Should Have Hysteresis

A `readinessProbe.successThreshold` greater than 1 (for example, 2) can help prevent an instance from flapping as soon as it recovers. However, it must not be used to mask a risk that readiness never recovers. When mass failures happen, investigate before arbitrarily raising `failureThreshold`.

## 9. Process Lifecycle Inside a Container

### 9.1. PID 1 Has a Special Role

The first process in a container's PID namespace is typically PID 1. It receives termination signals from the runtime and is responsible for managing child processes if the application spawns subprocesses. PID 1 on Linux has special signal-handling and default-action semantics compared to regular processes; **never rely on default signal handling** when designing graceful shutdown.

### 9.2. Exec Form vs. Shell Form of ENTRYPOINT/CMD

~~~dockerfile
# Generally prefer exec form:
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

~~~dockerfile
# Caution: shell may become PID 1 and fail to forward signals as expected:
ENTRYPOINT python -u /app/server.py
~~~

Shell form executes through a shell, easily creating a process tree where signals arrive at the shell rather than the application. If a shell wrapper is needed, use `exec` to replace the shell with the main program:

~~~sh
#!/bin/sh
set -eu
# Perform lightweight startup validation without printing secrets.
exec python -u /app/server.py
~~~

Wrappers may need `tini`/`--init` or a suitable process supervisor to reap zombie children, but avoid installing complex process managers if a service can safely run a single primary PID.

### 9.3. Fundamental Signals

| Signal | Role | What the Application Should Do |
|---|---|---|
| `SIGTERM` | Request orderly termination | Stop accepting new work, drain in-flight work, flush/close resources |
| `SIGINT` | Usually an interactive interrupt | Can share cleanup path similar to SIGTERM |
| `SIGKILL` | Forces termination; cannot be caught or ignored | **Does not run cleanup handlers** |
| `SIGCHLD` | A child process changed state/became a zombie | Parent/init must reap when needed |
| `SIGQUIT` | Application-dependent semantics | Use only if supported by the runtime/framework |

Do not try to write code to "catch SIGKILL and clean up"; **this signal cannot be caught**.

### 9.4. Zombie Processes

A parent may spawn subprocesses without calling `wait`/reaping them, leaving zombie entries and exhausting the PID table. In images spawning multiple subprocesses, use an init wrapper like Docker `--init` or a small appropriate process manager, or fix the app to reap children itself. Do not treat `pids-limit` as the sole fix for zombie leaks.

## 10. Docker Stop, Restart Policies, and Container Termination Paths

### 10.1. During `docker stop`

Under typical Docker Engine behavior, `docker stop` sends a stop signal (usually SIGTERM or the configured `STOPSIGNAL`) to the main process, then waits for a timeout/grace period before sending SIGKILL if the process has not exited. Default durations and configurability vary across platforms, versions, and daemon options.

~~~bash
# Use only on a lab container you created; do not target production.
docker stop --time 10 runtime-health-lab
~~~

Applications should actively handle SIGTERM and exit within the timeout. Do not force-stop a container actively writing production data just to test the command.

### 10.2. `STOPSIGNAL`

A Dockerfile can specify:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

Do not arbitrarily switch to a signal your framework does not handle. Dockerfile `STOPSIGNAL` does not replace Kubernetes readiness/draining or application shutdown logic.

### 10.3. Restart Policies in Docker

| Policy | Summary |
|---|---|
| `no` | Do not auto-restart under Docker restart policy |
| `on-failure[:N]` | Restart when process exits nonzero per condition/retry count |
| `always` | Attempt restarts per daemon lifecycle rules |
| `unless-stopped` | Like `always`, respecting containers intentionally stopped |

Exact details around manual stops, daemon restarts, and backoff depend on the Docker version. **A running container whose healthcheck reports `unhealthy` does not automatically trigger these policies.**

### 10.4. Clean Exit Does Not Mean Every Transaction Succeeded

If SIGTERM arrives while a request is writing to a DB, the application must still handle consistency, idempotency, and transaction boundaries. A grace period only offers time to finish; it does not guarantee exactly-once processing. Use queue visibility/ack, idempotency keys, or transaction safeguards appropriate to the business system.

## 11. Kubernetes Pod Termination and Graceful Shutdown

### 11.1. Typical Sequence

When a Pod is deleted normally (for example during a Deployment rollout), Kubernetes executes a controlled termination phase rather than immediately killing every process by default:

~~~mermaid
flowchart TD
  REQ["Pod deletion / rolling update"] --> TERM["Pod gets deletionTimestamp / Terminating state"]
  TERM --> EP["EndpointSlice/Service routing updates"]
  TERM --> PRE["preStop hook if configured, while grace period runs"]
  PRE --> SIG["Kubelet/runtime sends stop signal to PID 1"]
  SIG --> DRAIN["Application stops accepting new work and drains"]
  DRAIN --> DONE{"Exited before deadline?"}
  DONE -->|"Yes"| EXIT["Container exits cleanly"]
  DONE -->|"No"| KILL["Forced termination, typically SIGKILL"]
~~~

This diagram illustrates the logical flow; **endpoint updates and hooks/signals can occur concurrently rather than strictly sequentially**. Some endpoints/clients may still send requests during propagation; never rely solely on the Terminating status to guarantee traffic has stopped.

### 11.2. `terminationGracePeriodSeconds`

PodSpec includes the field:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
~~~

30 seconds is a common default when not overridden. The kubelet starts counting the grace period when handling termination; **the duration of any `preStop` hook is included in this budget**, not given 30 separate seconds for the app afterward. In certain versions/behaviors, the kubelet may extend briefly if `preStop` is still running, but never design shutdown to rely on such extensions.

### 11.3. When to Use `preStop`

Template example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      lifecycle:
        preStop:
          exec:
            command: ["/app/prepare-shutdown"]
~~~

`preStop` can signal the application to flip `readiness=false` or trigger draining. However:

- `/bin/sh` or `curl` is not guaranteed to exist in distroless images.
- The hook may not execute as expected if the container is already dead or the node is lost.
- If the hook blocks, it consumes the entire termination budget.
- Never pass credentials via command arguments or logs.
- Do not use `sleep 30` as a universal fix; a delay is only useful when sized based on traffic propagation and properly bounded.

### 11.4. Probes and Termination Are Related but Not Interchangeable

When SIGTERM arrives, the app should stop taking new work. Kubernetes updates endpoint state when a Pod is terminating, yet **existing connections** may still carry in-flight requests. Readiness turning false does not automatically close long-lived HTTP/2, WebSocket, or queue consumer connections. The app must support protocol-appropriate draining.

### 11.5. Process Restarts Do Not Always Have a Grace Period

A cgroup memory OOM kill, node crash, power loss, or forced termination can kill processes **without delivering SIGTERM first**, bypassing cleanup handlers. Therefore applications need recovery/replay/idempotency mechanisms and data durability rather than assuming every shutdown is graceful.

## 12. Designing Safe Shutdown for HTTP, Workers, and Queue Consumers

### 12.1. HTTP APIs

A sample shutdown flow:

1. Receive SIGTERM and set a `draining=true` flag.
2. Stop accepting new work units (or have the HTTP server stop accepting new connections per framework behavior).
3. Allow in-flight requests to finish within a clear budget.
4. Flush buffered logs/metrics and close DB connections/caches.
5. Finish in less time than the grace period, leaving a safety margin.
6. Exit with an appropriate status; do not mechanically mask critical errors with exit 0.

If external load balancers exist, account for their propagation and connection draining behavior. Never assume toggling readiness alone covers every network path.

### 12.2. Queue Workers

Message-processing workers need to:

- Stop polling/fetching new jobs while draining.
- Only ACK after work succeeds according to queue semantics.
- If incomplete, allow retry/redelivery per queue mechanics to avoid losing messages.
- Use idempotency or deduplication in case a message is reprocessed.
- Never keep a SIGTERM handler running indefinitely to finish an unbounded job.

### 12.3. CronJobs/Jobs

Jobs have a different lifecycle and restart policy than Deployments:

- Job Pods typically use `restartPolicy: Never` or `OnFailure` per Kubernetes Job rules.
- Jobs can define `activeDeadlineSeconds`, `backoffLimit`, and runtime/retry limits.
- CronJobs have their own `concurrencyPolicy` and schedule deadlines.

Do not use a liveness probe to reset a valid long-running batch job. It is better to manage progress/timeouts at the job-controller and application-data layers.

### 12.4. Shutdown During a Security Incident

If a workload is suspected of compromise, incident response may require isolating it and preserving evidence before rolling out replacements. However, if active exfiltration is underway, cutting connections immediately may be necessary. Decisions must balance forensic evidence, authority, service continuity, and data preservation. Never let a healthcheck automatically wipe forensic evidence.

## 13. Resource Requests and Limits: Different Purposes

### 13.1. Requests Are for Reservation/Scheduling

Kubernetes `resources.requests` expresses the resources the scheduler uses to place a Pod onto a node (alongside admission/quota and other mechanisms). It is not a runtime hard cap on CPU/memory; a Pod can consume more than its request when node resources are available.

### 13.2. Limits Are for Consumption Control

`resources.limits` sets boundaries enforced by the runtime/kernel per resource type:

- **CPU limit** typically applies quota/throttling rather than killing the process whenever CPU demand is high.
- **Memory limit** can trigger a cgroup OOM kill if usage/memory accounting crosses the boundary.
- **Ephemeral storage limit** can lead to eviction when storage-management criteria are exceeded.
- **PID limits** are typically enforced at the runtime/node level and can cause process spawning to fail.

Exact behavior varies by cgroup v1/v2, kernel, runtime, Kubernetes version, and cluster features. Never interpret every limit as `SIGKILL`.

### 13.3. Requests/Limits Example

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 500m
    memory: 256Mi
    ephemeral-storage: 256Mi
~~~

This is a lab budget, **not production sizing**. Resource dimensions must be measured and tuned against CPU/memory/ephemeral-storage peaks, latency SLOs, scheduling pressure, and node capacity.

### 13.4. Units and Default Policies

- `100m` CPU equals 0.1 CPU.
- `500m` CPU equals 0.5 CPU.
- `64Mi` memory equals 64 × 2^20 bytes.
- `100M` memory is a decimal unit, different from `100Mi`.
- `0.5` CPU and `500m` CPU represent the same CPU amount.

Some namespaces enforce `LimitRange` or `ResourceQuota`, which can inject defaults or reject Pods lacking requests/limits. Always inspect the **effective PodSpec**, not just the source template.

## 14. CPU Throttling: Slow Application, Not Necessarily Dead

### 14.1. CPU Quota and Throttling

When CPU usage exceeds `cpu.limit` in a cgroup, CFS bandwidth control or the corresponding scheduler mechanism can **throttle** (restrict runnable time for) the process. The process stays alive, yet requests slow down, queues grow, and probes can time out.

Example:

~~~text
CPU request = 100m
CPU limit   = 200m
Peak need   = 700m during traffic burst
Observed    = CPU throttling, p99 latency increases
Possible    = readiness/liveness timeouts if timeout is too low
~~~

This example illustrates the trend; it **does not imply a fixed throttling percentage** because outcomes depend on quota periods, node load, threading, and cgroup implementation.

### 14.2. CPU Throttling vs. OOM Kill

| Signal | CPU Throttling | Memory OOM |
|---|---|---|
| Process still alive? | Usually yes | May be killed |
| Kernel action | Slows/limits runnable CPU time | Memory reclaim/OOM killer terminates one or more processes |
| Exit code | Not necessarily any | May show 137 on SIGKILL, though not uniquely |
| Observability | Throttled periods/time, CPU demand, latency | Working set/RSS, cgroup OOM events, `OOMKilled` |
| Remediation direction | Profile CPU, optimize, adjust limit/request, scale | Check leaks/spikes, adjust memory, workload design |

### 14.3. Cgroup CPU Metrics

In appropriate environments, cgroup v2 can expose `cpu.stat` containing `nr_throttled` and `throttled_usec`; cgroup v1 may use `cpu.stat` with different fields. Do not assume one fixed file path exists across all containers, runtimes, or nodes.

Prometheus setups typically track throttling via metrics exposed by the container runtime/cAdvisor/exporters if configured. Know their semantics and remember counters reset when a container restarts.

### 14.4. HPA Does Not Automatically Fix Broken Liveness

Horizontal Pod Autoscaler can scale replicas based on CPU utilization or custom metrics. However, HPA depends on CPU requests and metric availability/quality, and has reaction lag and capacity limits. An application continually restarting from liveness timeouts can destabilize autoscaling.

Before endlessly adding replicas, inspect CPU throttling, request queueing, cold starts, dependencies, and probe cost.

## 15. Memory Limits, OOMKilled, and Kubelet Eviction

### 15.1. Container OOM Kill

When a process/cgroup exceeds its memory boundary and the system cannot reclaim enough memory, the kernel can OOM-kill the process. Kubernetes commonly shows `lastState.terminated.reason: OOMKilled` when a container is recorded as killed by cgroup OOM, potentially alongside `exitCode: 137`.

**Exit code 137 alone is not definitive proof of OOM**: SIGKILL from commands, operators, or other timeouts produces the same exit status. Correlate `reason`, cgroup/kernel events, timestamps, and workload resource metrics.

### 15.2. OOM Kill Is Not Graceful Shutdown

The kernel OOM killer can terminate a process without sending SIGTERM first. The app gets no chance to flush logs/buffers or release application locks via a signal handler. Therefore:

- Avoid storing critical state solely in RAM.
- Design jobs for retry/idempotency.
- Use durable queues/databases where required.
- Profile memory, measure spikes, and run load tests.
- Never rely on `preStop` to rescue an OOM-killed process.

### 15.3. Node-Pressure Eviction Differs from Container OOM

When a node faces memory, ephemeral-storage, or PID pressure, the kubelet may **evict Pods** according to node thresholds and policies. The Pod can show `status.reason: Evicted` with an event explaining the pressure. That does not automatically mean the container exceeded its own `memory.limit`.

Separate three questions:

1. Did the container exceed its cgroup memory limit?
2. Is the node running low on memory/disk/PIDs?
3. Did the kubelet/runtime kill/restart a container or evict the entire Pod?

When seeing `Evicted`, inspect node conditions, eviction events, requests/QoS, and usage rather than simply raising one container's memory limit while ignoring node capacity.

### 15.4. QoS Classes

Kubernetes typically classifies Pods into `Guaranteed`, `Burstable`, or `BestEffort` based on requests/limits and their resources. QoS is a signal in OOM/eviction priority mechanisms, **not absolute immunity** against OOM or eviction.

A Pod with equal CPU and memory requests and limits on every container can receive `Guaranteed` (when meeting all associated criteria). A Pod with no requests/limits is usually `BestEffort`; do not chase a QoS label by setting unreasonable limits, which can cause worse CPU throttling or more OOM kills.

### 15.5. Memory Metrics Have Pitfalls

`kubectl top pods` depends on Metrics Server/the metrics pipeline and displays snapshots; it is not a graph of all-time peak RSS. `working_set`, RSS, page cache, anonymous memory, and OOM accounting have different semantics. Review trends/histograms and cgroup events alongside application logs.

Never capture one low snapshot and conclude the process did not suffer a memory spike seconds earlier.

## 16. PIDs, File Descriptors, and Ephemeral Storage

### 16.1. PID Exhaustion

A container spawning too many processes/threads can hit its PID/cgroup limit, causing `fork`/`clone` failures. This can stem from bugs, zombie leaks, unbounded worker pools, or malicious activity.

Control layers:

- Docker `--pids-limit` on containers where appropriate.
- Kubernetes/node PID limits/quotas as supported by the runtime/kubelet.
- Application concurrency limits, bounded pools, and child reaping.
- Monitoring `pids.current`/`pids.max` in the relevant cgroup.

Never propose running a fork bomb to test limits on a shared host. Use small, bounded test fixtures/safe concurrency instead.

### 16.2. File Descriptor Limits

Open connections/files can exceed `RLIMIT_NOFILE` or runtime limits, triggering `Too many open files` errors. This is a different class of resource exhaustion from memory OOM.

Diagnosis: process fd count, open file limits, connection pools, leaked sockets, and logs. Never set `ulimit -n unlimited` unconditionally in production; enforce sizing, quotas, and policy.

### 16.3. Ephemeral Storage

The container writable layer, logs, local `emptyDir` (on node filesystem), temporary files, and caches consume local ephemeral storage. Kubernetes supports ephemeral-storage requests/limits/eviction depending on node layout and supported monitoring. Writing unbounded data to the writable layer can cause eviction or filesystem errors rather than `OOMKilled`.

For `emptyDir.medium: Memory`, data stored in tmpfs counts toward memory accounting and increases memory pressure/OOM risk. Always distinguish memory-backed `emptyDir` from disk-backed `emptyDir`.

### 16.4. Read-Only Root Filesystem

`readOnlyRootFilesystem: true` reduces the ability to modify the root filesystem at runtime, though an application may still need a temporary writable path (such as `/tmp`) via a separate bounded volume. Do not disable this security control just because the app initially fails to write files; identify exact writable paths, set ownership, and limit sizes where supported.

### 16.5. Disk Full vs. Unhealthy

An application may still return 200 on `/livez` when unable to write logs or job outputs, or a health endpoint might fail if policy treats storage writes as mandatory. That decision belongs in the **health contract**: never simply add a file write to liveness every 5 seconds, because doing so adds I/O and restarts processes under node disk pressure when restarts will not resolve full disks.

## 17. Behavior When Limits Are Exceeded: Summary Table

| Limit / Event | Typical Behavior | Signals to Check | Remediation Direction |
|---|---|---|---|
| CPU quota exceeded | Throttled; process usually stays alive | CPU throttling counters, latency, timeouts | Profile, tune CPU request/limit, scale |
| Memory cgroup OOM | One or more processes may be killed | `OOMKilled`, cgroup `memory.events`, restart timestamps | Profile memory, fix leaks/spikes, resize |
| Node memory pressure | Kubelet may evict Pods | Node conditions, `Evicted`, events | Node capacity, QoS/requests, workload placement |
| Ephemeral-storage pressure/limit | Write failures / Pod eviction | `DiskPressure`, storage events, log growth | Bound logs/caches, use suitable volumes |
| PID cgroup limit | `fork`/`clone` fails | `pids.current` vs. `pids.max`, errors | Bounded concurrency, reap children |
| File-descriptor limit | `open`/`socket` fails | `EMFILE` errors, fd usage/ulimit | Fix leaks, size limits/pools |
| Read-only rootfs | Writes to rootfs fail | `EROFS`, permission errors | Configure proper ephemeral volumes/paths |
| Readiness probe failures | Instance marked Not Ready | Pod conditions, probe events, EndpointSlices | Diagnose dependencies/capacity |
| Liveness probe failures | Kubelet restarts container | Probe events/restart count, previous logs | Fix health semantics/performance |
| Startup probe failures | Kubelet restarts container before startup completes | Startup probe events and timing | Tune startup budget, fix initialization |
| Docker healthcheck unhealthy | Health status changes; PID may keep running | `docker inspect .State.Health` | Diagnose app/check; no automatic Docker restart |
| Termination grace expiry | Forced process termination | Events, shutdown logs, exit status | Shorten drain / fix SIGTERM handler |
| Registry image pull failure | Container may never start | `ErrImagePull`/`ImagePullBackOff` | Registry TLS/auth/digest; not probes |

These rows describe **common behaviors, not absolute rules**. Exact effects depend on runtime, cgroup, kubelet, Pod/controller, and node configuration; always verify evidence before applying remediation.

## 18. Diagnosing `CrashLoopBackOff`, `OOMKilled`, and `Evicted`

### 18.1. `CrashLoopBackOff` Is a Wait State, Not a Root Cause

When a container repeatedly exits and restarts, kubelet applies exponential backoff and displays `CrashLoopBackOff`. Possible causes include:

- Application crash due to exception or invalid configuration.
- Missing or mis-scoped Secret/ConfigMap.
- Liveness/startup probe failure.
- OOM kill.
- File permissions / read-only filesystem errors.
- Unreachable dependency causing intentional app exit.
- Wrong ENTRYPOINT, architecture, or binary dependencies.

Never "fix" this by deleting and recreating the Pod without inspecting logs and events.

### 18.2. Safe Read-Only Commands

~~~bash
# Only on namespaces and resources where you are authorized.
kubectl -n training get pods -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n training logs POD_NAME -c CONTAINER_NAME \
  --previous --tail=100
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME` and `CONTAINER_NAME` are placeholders. `--previous` is useful after a restart if logs from the prior container were retained by the runtime; availability is not guaranteed after every event/retention cycle. **Redact tokens/PII** before sharing outputs.

### 18.3. Reading Terminated State with JSONPath

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
~~~

This reflects container status fields and will be empty if the container has never terminated. If `lastState.terminated` is absent, inspect current `state`, events, logs, and node conditions.

### 18.4. Distinguishing Probe Failures from Resource Kills

~~~text
RestartCount increasing + Liveness probe failed events
    → possible liveness threshold issue; check app latency/CPU/dependencies.

LastState Reason=OOMKilled
    → inspect memory cgroup/usage; do not immediately blame liveness.

Pod Reason=Evicted + Node DiskPressure
    → inspect node ephemeral-storage/logs; do not confuse with container OOM.

Pod Pending/ImagePullBackOff
    → image has not started; application healthchecks are not the cause yet.
~~~

### 18.5. A Single Event Does Not Tell the Whole Story

An application experiencing CPU throttling can miss liveness checks, restart with a cold cache, and then spike memory into OOM during startup. Build a **timestamped timeline** combining CPU/memory, probe events, app logs, node conditions, and rollout changes. Do not force everything into a single cause.

## 19. A Reasonably Hardened Kubernetes PodSpec Example

### 19.1. Security + Availability Template

~~~yaml
# TEMPLATE — replace image digest, paths, and budgets with verified values.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-runtime-example
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-runtime-example
  template:
    metadata:
      labels:
        app: api-runtime-example
    spec:
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          env:
            - name: APP_BIND
              value: "0.0.0.0"
          securityContext:
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
~~~

**Safety and Accuracy Notes:**

- The image reference is only a placeholder; **do not apply** without a real verified digest.
- `emptyDir.medium: Memory` counts toward the workload's memory usage; `sizeLimit` must be supported and verified for effectiveness per runtime/Kubernetes version.
- Readiness HTTP probes over the Pod IP require listening on an appropriate interface; `APP_BIND=0.0.0.0` does not mean exposing to the public Internet unless network/Service rules permit it.
- `replicas: 2` does not ensure high availability if both sit on the same node/zone; add topology spread, PDB, and rollout strategy as required.
- This configuration does not replace SBOM/CVE/secret scanning, image signing/provenance, or NetworkPolicy/ServiceAccount/PSA.
- `readOnlyRootFilesystem` does not prevent reading data baked into the image; proper secret management is still essential.

### 19.2. PodDisruptionBudget Does Not Prevent Every Outage

A PDB helps limit voluntary disruptions passing through the eviction API under supported conditions. It **does not prevent** container OOM kills, node crashes, liveness restarts, or all forced rollouts. Never use a PDB to hide broken liveness probes or insufficient resource sizing.

### 19.3. Rollouts and Traffic Draining

Deployment rolling updates require readiness to reflect true request-handling ability, termination grace long enough for in-flight work, and spare capacity. A Pod turning Ready too soon receives traffic before warmup; a terminating Pod that fails to drain drops requests during rollouts.

## 20. Docker Runtime Limits and Kubernetes Limits Are Not the Same API

### 20.1. Safe `docker run` Example for Lab

~~~bash
# Use only a trusted lab image; never use --privileged or mount the Docker socket.
docker run --detach \
  --name runtime-health-lab \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 256m \
  --cpus 0.5 \
  local/runtime-health:lab
~~~

This command becomes runnable after completing Lab A and building `local/runtime-health:lab`. `--network none` lets the healthcheck reach **loopback inside the container** while blocking external networking; do not use `--network none` for APIs needing external dependencies.

### 20.2. Meaning of the Flags

| Flag | Effect | What Not to Assume |
|---|---|---|
| `--memory 256m` | Memory cgroup budget per Docker semantics | The app can never OOM |
| `--cpus 0.5` | CPU quota equivalent to 0.5 CPU | The container gets killed for using too much CPU |
| `--pids-limit 64` | Limits PIDs/tasks in the cgroup | Zombie leaks no longer need fixing |
| `--read-only` | Read-only root filesystem | No writable tmpfs/volumes can exist |
| `--tmpfs /tmp...` | Writable tmpfs for temp files | Exempt from memory accounting or leaks |
| `--cap-drop ALL` | Drops Linux capabilities from container | All kernel/runtime risks are eliminated |
| `--security-opt no-new-privileges` | Prevents process/children from gaining privileges via exec | Replaces seccomp/LSM everywhere |
| `--network none` | No external network in namespace | Application-level security is unnecessary |

Flags and enforcement depend on host cgroup support, Docker Engine version, and platform. Avoid turning on `--privileged` just to make a simple probe lab work.

### 20.3. Observing Instead of Trying to Trigger OOM

~~~bash
docker stats --no-stream runtime-health-lab
docker inspect runtime-health-lab \
  --format 'State={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'
~~~

`docker stats` is a snapshot and insufficient alone to catch peak memory. This lesson **does not require intentionally triggering OOM**, fork bombs, disk exhaustion, or CPU storms on a shared host.

## 21. Lab A — Build a Health-Endpoint App with a Clear Lifecycle

### 21.1. Goal and Constraints

Learners create a **lab-only** Python HTTP server exposing `/startupz`, `/readyz`, and `/livez`. The app handles SIGTERM for controlled shutdown. Lab constraints:

- No Internet access from the application.
- No secrets, accounts, or customer data.
- No `--privileged` containers or Docker socket mounts.
- Loopback only over Docker `--network none`; do not publish ports to external networks.
- Use an organization-approved Python base image on an authorized Docker/BuildKit host.
- Do not generate CPU/OOM stress or fork bombs.

If the machine lacks Docker, you can still analyze the code and Dockerfile; never claim execution succeeded without actually running it.

### 21.2. Create the Lab Directory

~~~bash
umask 077
RUNTIME_LAB="$(mktemp -d)"
chmod 700 "$RUNTIME_LAB"
printf 'RUNTIME_LAB=%s\n' "$RUNTIME_LAB"
~~~

Keep this variable in the **same shell** throughout the labs. Never run cleanup if the variable is empty, altered, or the directory contains non-lab data.

### 21.3. Python Standard Library Application

~~~bash
cat > "$RUNTIME_LAB/app.py" <<'PY'
import os
import signal
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

STARTED_AT = time.monotonic()
STOPPING = False
BIND = os.environ.get("APP_BIND", "127.0.0.1")
PORT = 8000


def handle_stop(signum, frame):
    global STOPPING
    STOPPING = True
    # Do not log environment variables or credentials.
    print(f"SHUTDOWN_SIGNAL={signum}", flush=True)


class ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # These flags only simulate failure injection in the lab.
        # Do not expose such endpoints in production without auth/policy.
        startup_done = time.monotonic() - STARTED_AT >= 3
        if self.path == "/startupz":
            good = startup_done
        elif self.path == "/livez":
            good = not os.path.exists("/tmp/lab-unhealthy")
        elif self.path == "/readyz":
            good = (
                startup_done
                and not STOPPING
                and not os.path.exists("/tmp/lab-notready")
            )
        else:
            self.send_error(404)
            return

        body = b"ok\n" if good else b"not-ready\n"
        self.send_response(200 if good else 503)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Avoid logging request URLs/query tokens in healthcheck logs.
        pass


signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

httpd = HTTPServer((BIND, PORT), ProbeHandler)
httpd.timeout = 0.25
print(f"STARTED_ON={BIND}:{PORT}", flush=True)

try:
    # Do not call httpd.shutdown() from a signal handler in the same thread:
    # that can deadlock with serve_forever().
    while not STOPPING:
        httpd.handle_request()
finally:
    httpd.server_close()
    print("SHUTDOWN_COMPLETE", flush=True)
PY
~~~

**Explanation:** `/startupz` succeeds only after about 3 seconds; `/livez` can be marked failing via marker file `/tmp/lab-unhealthy`; `/readyz` can temporarily become Not Ready via `/tmp/lab-notready`. This is a **synthetic state-injection mechanism** for learning probes, not a production heartbeat pattern. Since the app uses a single-threaded HTTPServer, do not use it for throughput benchmarking.

### 21.4. Dockerfile

~~~bash
cat > "$RUNTIME_LAB/Dockerfile" <<'DOCKERFILE'
FROM python:3.13-slim
WORKDIR /app
COPY --chmod=0444 app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1
ENV APP_BIND=127.0.0.1
USER 10001:10001

HEALTHCHECK --interval=5s --timeout=3s \
  --start-period=5s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/livez',timeout=2).read()"]

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
DOCKERFILE

cat > "$RUNTIME_LAB/.dockerignore" <<'IGNORE'
.git
.env
**/.env
*.key
*.pem
*.log
*.json
IGNORE
~~~

`COPY --chmod` requires a supporting BuildKit/Dockerfile frontend; otherwise copy the file using an appropriate method on managed BuildKit. Do not use `chmod 777` across the image to bypass permission errors.

### 21.5. Build

~~~bash
docker build \
  --progress=plain \
  -t local/runtime-health:lab \
  "$RUNTIME_LAB"

docker image inspect local/runtime-health:lab \
  --format 'ImageID={{.Id}} User={{json .Config.User}}'
~~~

Tags and local image IDs are **Docker-internal objects**, not automatically OCI registry manifest digests. The `python:3.13-slim` tag here is strictly for learning; production requires pinning an approved base digest and scanning against current vulnerability databases.

### 21.6. Pass Criteria

The code has three separate endpoints, runs non-root, prints no secrets, handles SIGTERM, and has a HEALTHCHECK using **loopback**. The learner can explain why the Docker image HEALTHCHECK only tests `/livez` and does not automatically govern Kubernetes readiness.

## 22. Lab B — Docker HEALTHCHECK: Healthy → Unhealthy Without Automatic Restart

### 22.1. Run the Lab Image Safely

~~~bash
docker run --detach \
  --name runtime-health-lab \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 256m \
  --cpus 0.5 \
  local/runtime-health:lab
~~~

If a container with that name already exists and does not belong to this lab, **do not delete or overwrite it**. Use an isolated environment and choose another name per lab administrator guidance.

### 22.2. Observe Initial State

~~~bash
docker ps --filter name=runtime-health-lab
docker inspect --format '{{json .State.Health}}' \
  runtime-health-lab
docker logs runtime-health-lab
~~~

Immediately at startup, status may be `starting`, transitioning to `healthy` after a few checks. Exact seconds are not guaranteed as Docker scheduler/host load varies.

### 22.3. Inject a Healthcheck Failure Without Killing the Process

~~~bash
# Only the marker file inside the non-root lab container.
docker exec runtime-health-lab \
  sh -c 'touch /tmp/lab-unhealthy'

# Observe after at least a few intervals:
docker inspect --format '{{.State.Status}} {{json .State.Health}}' \
  runtime-health-lab
docker ps --filter name=runtime-health-lab
~~~

The HTTP server keeps running while `/livez` returns 503, causing healthcheck failures and eventually `unhealthy` once the retry threshold is reached. **Docker Engine does not restart solely because of unhealthy status** when no external health controller is present. Also observe `.RestartCount`:

~~~bash
docker inspect --format 'RestartCount={{.RestartCount}}' \
  runtime-health-lab
~~~

Do not switch to `docker run --restart always` and mistakenly attribute restarts to `unhealthy`; restart policy acts on container exits separately.

### 22.4. Restore Health

~~~bash
docker exec runtime-health-lab \
  sh -c 'rm -f /tmp/lab-unhealthy'

docker inspect --format '{{json .State.Health}}' \
  runtime-health-lab
~~~

After a successful probe, the state should return to `healthy`. If it stays `unhealthy`, check the healthcheck output, application logs, and confirm the marker file was actually removed.

### 22.5. Questions

1. Can "process alive" and "health unhealthy" both be true at the same time?
2. Why does health status not equal a Docker restart policy?
3. If a healthcheck executes a heavy database query every 5 seconds, what are the consequences?
4. If an image is distroless without `sh` or `curl`, how should the healthcheck be designed?
5. Does `--network none` break HTTP loopback inside the container?

## 23. Lab C — PID 1, SIGTERM, and Graceful Shutdown

### 23.1. Goal

Verify that `docker stop` delivers the termination signal and the app responds **within the timeout budget**. Do not use SIGKILL or `docker kill` in the default lab, and do not stop anyone else's containers.

### 23.2. Observe Processes

~~~bash
# While runtime-health-lab is still running:
docker top runtime-health-lab
docker inspect --format '{{json .Config.Cmd}}' \
  runtime-health-lab
~~~

The Dockerfile uses exec form `CMD ["python", "-u", "/app/app.py"]`. Therefore the main Python process can receive signals directly; if a shell wrapper omits `exec`, behavior may differ.

### 23.3. Stop with Grace Period

~~~bash
docker stop --time 10 runtime-health-lab
docker logs runtime-health-lab
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' \
  runtime-health-lab
~~~

**Expected outcome:** logs contain `SHUTDOWN_SIGNAL=15` and `SHUTDOWN_COMPLETE`; the process exits before the deadline. Actual results can differ if the Docker daemon/cgroup is malfunctioning or overloaded; never fabricate PASS without observed logs.

### 23.4. Check Whether Code Is Truly Graceful

The lab code uses:

~~~python
def handle_stop(signum, frame):
    global STOPPING
    STOPPING = True
~~~

The main loop uses a short HTTPServer timeout to exit and close the socket. It **processes no business transactions**, so it cannot represent real database commits, queue ACKs, or WebSocket draining. In production, test SIGTERM under in-flight traffic and confirm the app stops accepting new work.

### 23.5. Changing-an-Assumption Exercise

Suppose an app has a job needing 45 seconds to finish while termination grace is only 10 seconds. Choose among:

- Bounding job execution duration.
- Moving the job to a durable queue supporting retry/idempotency.
- Setting a realistic grace period aligned with SLOs and rollout strategy.
- Never using SIGKILL as a transaction-closing mechanism.

Do not raise grace to infinity or offload all responsibility onto the kubelet.

## 24. Lab D — Readiness Fails While Liveness Still Passes

### 24.1. Goal

Practice separating readiness and liveness semantics while the **lab app remains alive**. Touch only marker files inside the lab container.

### 24.2. Restart After Lab C

~~~bash
docker start runtime-health-lab
~~~

If you removed the container or lack permission, re-run the Lab B `docker run` command on an authorized isolated host. Never restart a production container just because its name looks similar.

### 24.3. Read HTTP Status Inside the Container Namespace

Python's `urllib.request.urlopen` raises `HTTPError` on 503 responses. Use `http.client` to cleanly print **HTTP 200/503 status codes** without turning a 503 into a noisy traceback:

~~~bash
docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"

docker exec runtime-health-lab \
  sh -c 'touch /tmp/lab-notready'

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/livez');print('live=',c.getresponse().status);c.close()"
~~~

**Expected:** `/readyz` flips 200 → 503, while `/livez` stays 200 and the Docker health status checking `/livez` stays healthy. This **simulates readiness** and does not prove Kubernetes will observe it: a Kubernetes PodSpec must define its own `readinessProbe` and the app must bind to an appropriate interface.

### 24.4. Recover and Verify

~~~bash
docker exec runtime-health-lab \
  sh -c 'rm -f /tmp/lab-notready'

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"
~~~

If executed less than 3 seconds after startup, readiness can also return 503; interpret that per the startup contract rather than calling it a lab bug.

### 24.5. Conclusion

**Readiness** governs receiving traffic; **liveness** governs restarting. A process can legitimately be Not Ready while staying alive to recover. Avoid designing one "universal" health endpoint if it causes liveness to reset a self-recoverable service.

## 25. Lab E — Diagnosing Kubernetes Probes and Lifecycle with Read-Only Access

### 25.1. Goal

Observe a real Pod **if properly authorized**, or analyze mock outputs if no lab cluster is available. Never create `privileged` Pods, trigger CPU/memory stress, or delete Pods just to watch restarts.

### 25.2. Verify State and Configuration

~~~bash
# Only on namespaces and workloads where administrators granted read access.
kubectl -n training get deployment api-runtime-example -o yaml
kubectl -n training get pods -l app=api-runtime-example -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME` must be replaced with an actual lab Pod. If the resource does not exist, never create it in production just to "have submission data."

### 25.3. Read Per-Container Status

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" started="}{.started}{" restarts="}{.restartCount}{" lastReason="}{.lastState.terminated.reason}{" lastExit="}{.lastState.terminated.exitCode}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" ready="}{.ready}{" lastReason="}{.lastState.terminated.reason}{"\n"}{end}'
~~~

Do not infer from `ready=false` alone that liveness failed. Read `status.conditions`, probe configuration, events, container state, and deployment readiness criteria.

### 25.4. Inspect Current and Previous Logs

~~~bash
kubectl -n training logs POD_NAME -c api --tail=100
kubectl -n training logs POD_NAME -c api --previous --tail=100
~~~

`--previous` may have no output if the container has never restarted or logs were rotated/garbage-collected. Do not treat a "previous terminated container not found" message as an app failure.

### 25.5. Read Metrics If Metrics Server Exists

~~~bash
kubectl -n training top pod POD_NAME --containers
~~~

`kubectl top` can fail due to missing Metrics Server or RBAC; never alter cluster configuration just to pass a lab. CPU/memory snapshots must be combined with historical metrics before concluding throttling or peak OOM.

### 25.6. Inspect Kubelet Events and EndpointSlices

~~~bash
kubectl -n training get endpointslices \
  -l kubernetes.io/service-name=api-runtime-example -o yaml
~~~

In EndpointSlices, conditions such as `ready`, `serving`, and `terminating` show routing state with distinct semantics; exact behavior depends on Kubernetes version and data plane. An actual Service must exist and labels must match; this command returns empty if no Service is deployed.

### 25.7. Analysis Worksheet

| Question | Evidence to Record |
|---|---|
| Is the Pod Not Ready due to startup or readiness? | Probe events, `started`/`ready`, time since started |
| Did the container restart due to liveness or a crash? | Events, previous logs, `lastState`/exit code |
| Was there an OOM? | `OOMKilled`, memory usage/cgroup metrics, event timestamps |
| Is there node pressure? | Node conditions, `Evicted` reason, storage/memory metrics |
| Is traffic still reaching terminating Pods? | EndpointSlices, LB logs, application drain logs |
| Is the Pod running the approved image? | `ImageID`, digest/platform mapping, and release evidence |

The lab **passes** when signals from each layer are cleanly separated and missing data is explicitly noted, rather than guessing a root cause from a single `CrashLoopBackOff` line.

## 26. Lab F — Classifying OOM, CPU Throttling, and Eviction with Safe Fixtures

### 26.1. Goal

Work with synthetic Python standard-library fixtures, **without needing Docker/Kubernetes or inducing real resource exhaustion**. Separate confirmed states from signals needing investigation.

### 26.2. Sample Data

~~~python
# LAB DATA: not responses captured from a real cluster.
cases = [
    {
        "name": "worker-memory",
        "pod_reason": "",
        "terminated_reason": "OOMKilled",
        "exit_code": 137,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
    {
        "name": "storage-pressure",
        "pod_reason": "Evicted",
        "terminated_reason": "",
        "exit_code": None,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
    {
        "name": "cpu-saturated",
        "pod_reason": "",
        "terminated_reason": "",
        "exit_code": None,
        "liveness_failed": False,
        "cpu_throttled": True,
    },
    {
        "name": "liveness-loop",
        "pod_reason": "",
        "terminated_reason": "Error",
        "exit_code": 137,
        "liveness_failed": True,
        "cpu_throttled": True,
    },
    {
        "name": "unknown-sigkill",
        "pod_reason": "",
        "terminated_reason": "",
        "exit_code": 137,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
]


def classify(case):
    if case["pod_reason"] == "Evicted":
        return "POD_EVICTED_INSPECT_NODE_EVENTS"
    if case["terminated_reason"] == "OOMKilled":
        return "CONTAINER_OOM_REVIEW_MEMORY"
    if case["liveness_failed"]:
        return "LIVENESS_FAILURE_REVIEW_PROBE_AND_RESOURCES"
    if case["cpu_throttled"]:
        return "CPU_THROTTLING_INVESTIGATE_LATENCY"
    if case["exit_code"] == 137:
        return "SIGKILL_POSSIBLE_CAUSE_UNKNOWN"
    return "INSUFFICIENT_EVIDENCE"


outcomes = {case["name"]: classify(case) for case in cases}
print(outcomes)
assert outcomes["worker-memory"] == "CONTAINER_OOM_REVIEW_MEMORY"
assert outcomes["storage-pressure"] == "POD_EVICTED_INSPECT_NODE_EVENTS"
assert outcomes["cpu-saturated"] == "CPU_THROTTLING_INVESTIGATE_LATENCY"
assert outcomes["liveness-loop"] == "LIVENESS_FAILURE_REVIEW_PROBE_AND_RESOURCES"
assert outcomes["unknown-sigkill"] == "SIGKILL_POSSIBLE_CAUSE_UNKNOWN"
~~~

### 26.3. Questions

1. Why is `exit_code=137` insufficient alone to confirm OOM?
2. Does a Pod `Evicted` due to node DiskPressure necessarily involve `memory.limit`?
3. Does CPU throttling necessarily cause a process to exit?
4. When liveness failure and CPU throttling appear together, what timeline is needed to evaluate causality?
5. If a container dies before writing logs, where must data come from?

### 26.4. Limitations of the Model

This script only **classifies simplified fixtures**; production systems require combining:

- Kubernetes Pod/container status and events.
- Node conditions and kubelet/runtime events.
- Cgroup v1/v2 counters, CPU throttling, and memory events.
- Time-synchronized logs.
- Application latency, queue length, retries, and cold starts.
- Image/deployment changes and operational controls.

Never build a production script that decides restarts/evictions solely from a simple enum like the one above.

## 27. Lab G — Testing Health/Probe/Resource Policies with Simulated Data

### 27.1. Goal

Write simple checks over **Pod configuration fixtures** to see why liveness and readiness must differ, why limits matter, and why privileges must be blocked. This is **not a real Kubernetes admission webhook or policy engine**.

### 27.2. Fixtures and Policy

~~~python
# PSEUDO-ADMISSION LAB: booleans are declared by the fixture,
# not verified results from Kubernetes/OPA.
records = [
    {
        "name": "unsafe-privileged",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": True,
        "allow_priv_escalation": True,
        "run_as_non_root": False,
        "cpu_request_m": 100,
        "cpu_limit_m": 500,
        "mem_request_mib": 64,
        "mem_limit_mib": 256,
        "grace_seconds": 30,
    },
    {
        "name": "no-resource-budgets",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": False,
        "allow_priv_escalation": False,
        "run_as_non_root": True,
        "cpu_request_m": 0,
        "cpu_limit_m": 0,
        "mem_request_mib": 0,
        "mem_limit_mib": 0,
        "grace_seconds": 30,
    },
    {
        "name": "health-and-security-baseline",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": False,
        "allow_priv_escalation": False,
        "run_as_non_root": True,
        "cpu_request_m": 100,
        "cpu_limit_m": 500,
        "mem_request_mib": 64,
        "mem_limit_mib": 256,
        "grace_seconds": 40,
    },
]


def lab_policy_pass(pod):
    if not all(
        [pod["has_startup"], pod["has_readiness"], pod["has_liveness"]]
    ):
        return False
    if pod["privileged"] or pod["allow_priv_escalation"]:
        return False
    if not pod["run_as_non_root"]:
        return False
    if not (0 < pod["cpu_request_m"] <= pod["cpu_limit_m"]):
        return False
    if not (0 < pod["mem_request_mib"] <= pod["mem_limit_mib"]):
        return False
    if not (5 <= pod["grace_seconds"] <= 120):
        return False
    return True


results = {pod["name"]: lab_policy_pass(pod) for pod in records}
print(results)
assert results == {
    "unsafe-privileged": False,
    "no-resource-budgets": False,
    "health-and-security-baseline": True,
}
~~~

### 27.3. Do Not Apply Lab Policy Blindly

The 5–120 second bounds and requiring all three probes are merely an **illustrative baseline**. Not every container is a long-running HTTP service:

- Kubernetes Jobs/batch workers may not need HTTP readiness/liveness probes.
- Sidecars, init containers, and differing probe types have distinct lifecycles.
- An app legitimately needing a 15-minute graceful drain needs a specialized workflow rather than being blocked by a rigid 120-second limit without risk review.
- Liveness may be inappropriate if the app already has another supervised recovery mechanism.
- Memory/CPU sizing must follow measurements and QoS needs.

A production policy must classify workload types, support owner/expiry-tracked exceptions, and inspect the **effective PodSpec**, rather than trusting self-declared labels like `healthcheck_passed=true` as evidence.

### 27.4. Extension Exercises

Add fixtures:

1. An app with liveness but no readiness: can there be a valid reason or not?
2. An app with `terminationGracePeriodSeconds=1` yet 30s in-flight requests.
3. A Pod with 2 containers where one lacks resource limits.
4. A Job running once and legitimately exiting 0 with no liveness probe.
5. A Pod with limits exceeding node capacity or unschedulable requests.

Explain the policy by **workload type**, not just by counting fields.

## 28. Lab H — Tabletop: CPU Throttling → Probe Failure → Restart Storm

### 28.1. Synthetic Scenario

An API runs four replicas. After a traffic spike, metrics record:

~~~text
14:00:00 Traffic doubles (2×)
14:00:20 CPU throttling spikes across all replicas
14:00:30 HTTP request p99 latency climbs
14:00:40 Consecutive liveness /livez timeouts
14:00:50 Kubelet restarts 2 containers
14:01:10 Cold startup cache load → CPU/memory spike
14:01:20 Readiness of remaining replicas also fails
14:02:00 Service has very few ready endpoints left
~~~

**This is a synthetic timeline, not measurements from a real environment.**

### 28.2. Role Responsibilities

| Role | Core Question |
|---|---|
| App owner | Does `/livez` genuinely measure deadlock or just delay under CPU pressure? |
| SRE | How do CPU requests/limits compare against observed demand and node capacity? |
| Platform | Is anything unusual in Pod probes, rollout/cold-start behavior, and node conditions? |
| Security | Could removing limits/probes open DoS risks or eliminate runtime visibility? |
| Incident lead | Should traffic be throttled/shed, scaled by capacity, or rolled back? |
| Release owner | What tests are required before deploying the updated configuration? |

### 28.3. Options to Evaluate

- **Increase liveness `failureThreshold`:** may reduce restarts from transient timeouts, while ensuring real deadlocks are still detected.
- **Reduce health endpoint cost:** often the top priority if the current check is too heavy.
- **Increase CPU limit/request:** can reduce throttling, subject to node capacity/quotas/cost and performance testing.
- **Add replicas / HPA:** helps distribute load given sufficient nodes; does not fix every root cause.
- **Use `startupProbe`:** avoids restarts during cold startup, though it does not fix post-startup CPU starvation.
- **Tune readiness:** can pull genuinely degraded replicas out of rotation while avoiding a full-Service cascade.
- **Drop liveness completely:** acceptable for certain workloads with alternative supervision, but never an unconditional kneejerk fix.

### 28.4. Distinguishing Hotfix from Remediation

An incident mitigation might temporarily add replicas and shed traffic to restore availability. Closing the incident requires:

1. Analyzing CPU throttling, memory, and probe timing.
2. Reviewing health contracts with the App team.
3. Load testing in a lab/authorized workload, not in production.
4. Updating resources/probes/autoscaling/rollout via reviewed PRs.
5. Deploying a canary and comparing restart rate, readiness flapping, and p99 latency.
6. Observing a representative traffic cycle and recording evidence.

### 28.5. Security Question

A liveness probe easily triggered into failure by external input enables attackers to mount a **restart-based DoS**. If an application accepts requests capable of exhausting CPU/memory, resource limits reduce blast radius yet can still leave a Pod getting killed. Rate limiting, input constraints, auth, network isolation, and runtime monitoring are still needed alongside probes.

## 29. Runtime Safety: Probes and Limits Do Not Replace Security Layers

### 29.1. Linux Privileges and Cgroups

Resource controls limit a workload's ability to overconsume node resources, yet they **do not automatically block privilege escalation**. A `privileged=true` container can bypass boundaries enforced by non-root, capabilities, seccomp, and LSMs. Therefore:

- Run as non-root with explicit UID/GID.
- Set `allowPrivilegeEscalation=false` where compatible.
- Drop unneeded capabilities; avoid `CAP_SYS_ADMIN` and host namespaces.
- Apply `RuntimeDefault` seccomp and platform-appropriate AppArmor/SELinux.
- Never mount the host Docker socket or sensitive `hostPath` volumes.
- Restrict ServiceAccount/RBAC and secrets.

### 29.2. Probes Are Also Part of the Attack Surface

An endpoint like `/healthz?verbose=1` might expose database URLs or tokens. An exec probe invoking a shell command over arbitrary environment values can turn into command injection. A probe connecting to a public service with TLS verification disabled can leak credentials.

Safer practices:

- Return 200/503 status codes and brief non-sensitive bodies.
- Never print raw exceptions or stack traces in responses.
- Never include bearer tokens in URLs or command arguments.
- Avoid shell interpolation over untrusted inputs.
- Bound timeout, concurrency, and load of each probe.
- Block access to health endpoints via public Ingress unless needed.

### 29.3. Readiness vs. Security/Availability Tradeoffs

When compromise is suspected, a Pod can be marked Not Ready to isolate it from Service traffic, but **Not Ready does not directly block all network connections**. NetworkPolicies, service mesh controls, quarantine labels, node isolation, or incident runbooks must execute under proper authorization. Preserve evidence where feasible rather than reflexively killing all workloads on an unverified alert.

### 29.4. Resource Limits Are Not Rate-Limiting Controls

CPU/memory/PID limits operate at the host/container layer. They cannot distinguish attacker requests from legitimate user traffic and do not replace:

- API authentication and authorization.
- Per-client rate limiting/quotas.
- Connection and request timeouts.
- Payload size and decompression limits.
- Queue backpressure and bounded concurrency.
- Autoscaling and capacity planning.

Setting limits too low can **create a self-inflicted DoS**. Tuning limits is an empirical decision informed by threat models and production telemetry.

## 30. CI/CD and Admission Policies for Health, Lifecycle, and Resources

### 30.1. Pre-Deployment Verification Pipeline

~~~mermaid
flowchart TD
  SRC["Reviewed application + Dockerfile"] --> BLD["Build image from pinned trusted inputs"]
  BLD --> DIG["Capture image digest and platform"]
  DIG --> SCAN["SBOM, CVE, secrets and image config checks"]
  DIG --> TEST["Health/startup/SIGTERM tests in isolated lab"]
  TEST --> LOAD["Resource sizing + load/recovery tests"]
  SCAN --> G{"Required gates pass?"}
  LOAD --> G
  G -->|"No"| FIX["Fix config/code, rebuild and re-test"]
  FIX --> BLD
  G -->|"Yes"| SIGN["Authorized signature/provenance verification"]
  SIGN --> DEP["Promote exact digest + admission policies"]
  DEP --> CAN["Canary rollout, readiness and graceful drain"]
  CAN --> MON["Metrics, limits, restarts and Pod imageIDs"]
~~~

### 30.2. CI Tests That Should Be Separated

| Test Group | Question Answered | Does Not Replace |
|---|---|---|
| Dockerfile lint | Are exec form, non-root, and useful healthcheck present? | Runtime behavior tests |
| Unit health contract | Do `/startupz`, `/readyz`, `/livez` follow semantics? | End-to-end recovery |
| Graceful SIGTERM test | Does it stop within budget without losing in-flight state? | Resilience under SIGKILL/OOM |
| Resource/load test | Are CPU/memory/fd/PID peaks within budget? | Production capacity monitoring |
| Security config | Seccomp, capabilities, hostPath, readOnlyRootfs? | SBOM/CVE/secrets scanning |
| Canary deploy | Readiness, restarts, latency, and error rate? | Long-term security controls |
| Runtime imageID check | Is the approved digest actually running? | Application functional testing |

### 30.3. Pseudo-Policy by Workload Type

~~~yaml
# REQUIREMENT MODEL ONLY; not an applyable CI/K8s schema.
runtime_configuration_policy:
  workload_types:
    long_running_api:
      require_readiness_probe: true
      require_liveness_or_documented_supervision: true
      require_startup_budget_for_slow_boot: true
      require_graceful_sigterm_test: true
    queue_worker:
      require_bounded_concurrency: true
      require_shutdown_ack_recovery_test: true
      probe_strategy: workload_specific
    batch_job:
      require_job_deadline_or_timeout_policy: true
      require_idempotent_retry_strategy: true
      probe_strategy: workload_specific
  resources:
    require_requests: true
    require_appropriate_limits: true
    verify_memory_and_cpu_under_load: true
    record_pid_and_ephemeral_storage_risks: true
  security:
    require_non_root_when_supported: true
    prohibit_unapproved_privileged: true
    require_least_capabilities: true
    forbid_secret_data_in_health_response: true
  release:
    deploy_approved_digest: true
    require_canary_health_observation: true
    monitor_restart_and_oom_events: true
    record_effective_pod_configuration: true
~~~

These requirements must be translated into policy/lint/test rules within your active tooling, such as CI policy engines, Pod Security Admission, and custom admission checks. A YAML file named "policy" **blocks no deployments by itself**.

### 30.4. Classify Applications Before Mandating Probes

No single policy like "every container must have an HTTP liveness probe" fits all cases:

- A 30-minute Job that exits cleanly differs from a 24/7 HTTP server.
- An init container runs to completion and exits 0 without waiting for traffic.
- A sidecar has distinct signal/termination semantics.
- A TCP proxy may require readiness tied to downstream routes.
- A gRPC service can use gRPC health checking within its own deployment constraints.

Gates should evaluate **workload type, SLA, security profile, and resilience**, not merely count three probe fields.

### 30.5. Point-in-Time Limitations of Admission Policies

Kubernetes admission primarily inspects create/update requests, rather than continuously rescanning running Pods whenever vulnerability databases, kubelet configs, or node pressure change. You still need **runtime reconciliation** and drift monitoring. Never assume "compliant source YAML" guarantees the live Pod wasn't patched/mutated by webhooks or defaults.

## 31. Observability: Health Must Correlate with Resources and Lifecycle

### 31.1. Every Signal Needs a Timestamp and Subject

A solid incident record captures:

~~~text
Cluster / namespace / workload / Pod UID:
Container name and imageID:
Node and cgroup/runtime version:
Event timestamp + timezone:
Probe type, failure reason and count:
Container restart count, lastState, exit code:
CPU requested / limited / throttling metrics:
Memory request / limit / peak / OOM events:
Node MemoryPressure / DiskPressure / PIDPressure:
Ephemeral-storage and PIDs usage:
Application p95/p99 latency and error rate:
In-flight work / queue depth / dependency health:
Recent code, config, secret, image or node rollout:
~~~

Never record only the Pod name: a Pod can be recreated with a new UID. Container restarts reset counters; record the container instance identity and corresponding timestamps.

### 31.2. Useful Dashboard Panels

| Metric | When It Matters | Limitations |
|---|---|---|
| Ready replicas / desired replicas | Service serving capacity | May still fail business requests |
| Readiness/liveness/startup probe failures | Probe/contract instability | Must know which probe and interval |
| Container restarts / interval | Crash/restart loops | Does not identify root cause |
| CPU throttled time/rate | CPU quota blocking runnable execution | Depends on cgroup/source semantics |
| CPU utilization vs. request/limit | Scheduling/capacity | HPA has lag and smoothing filters |
| Memory working set/RSS/peak | Memory pressure | Snapshots can miss short spikes |
| cgroup OOM event count | Memory limit-related incidents | Depends on cgroup/cAdvisor exporter |
| Pod evictions by reason | Node pressure and stability | Does not equal container OOM |
| Container PIDs/fds | Leaks or concurrency spikes | Does not replace root-cause profiling |
| Ephemeral usage/disk pressure | Disk/cache/log growth | Layout/metrics depend on node setup |
| Startup latency p95/p99 | Tuning startup budgets | Cold start differs from warm start |
| Graceful shutdown duration | Tuning termination budgets | Does not capture forced SIGKILL prior to hooks |
| Error rate/latency | User-facing SLO | Requires correlation with probes/resources |

### 31.3. SLOs Must Be Measured from the User Perspective

A service with 100% passing probes can still return 5xx errors due to business logic bugs. SLOs should measure **request success and latency**, not just `Ready Pod count`.

Example:

~~~text
User-facing availability (example) =
  successful eligible requests
  ----------------------------
  total eligible requests
~~~

Service owners define eligible requests, business error semantics, and measurement windows; there is no universal SLO threshold for the entire module.

### 31.4. Actionable Alerts

- `Ready replicas` drops below calculated load capacity.
- `RestartCount` climbs rapidly alongside liveness failures.
- `OOMKilled` appears in one or more containers over a time window.
- Node `DiskPressure`/`MemoryPressure` occurs alongside Pod evictions.
- Sustained CPU throttling correlates with rising p99 latency.
- Graceful shutdown exceeds the termination budget.
- Startup probe failures rise right after rolling out a new image digest.
- Health endpoints show unusual access patterns or leak sensitive fields.

Avoid alerting on isolated single spikes; incorporate time windows, severity tiers, and noise suppression based on operational reality.

### 31.5. Logs and Privacy

Health endpoints should never log request/query strings carrying secrets. Pod failure logs may contain environment variables or auth stack traces, requiring redaction, RBAC, and retention policies. Never upload production logs to public services or submit raw kubeconfigs/ServiceAccount tokens in coursework.

## 32. Runbook for Troubleshooting Unhealthy Workloads

### 32.1. Triage Before Making Changes

~~~mermaid
flowchart TD
  A["Alert: Pod Not Ready / restarting"] --> B{"Has the container started?"}
  B -->|"No"| C["Image pull, scheduling, secret/config failures"]
  B -->|"Yes"| D{"Did the container die/restart?"}
  D -->|"Yes"| E{"Last reason / events?"}
  E -->|"OOMKilled"| M["Memory cgroup / leaks / spikes"]
  E -->|"Liveness/Startup fail"| P["Probe semantics / CPU / init"]
  E -->|"Other"| X["App logs, exit code, signal / config"]
  D -->|"No"| R{"Readiness failing?"}
  R -->|"Yes"| RD["Dependency/warming/draining/traffic routing"]
  R -->|"No"| U["User errors → application/network/business telemetry"]
  C --> J["Verify after remediation"]
  M --> J
  P --> J
  X --> J
  RD --> J
  U --> J
~~~

### 32.2. First Questions to Ask

1. Is the Pod `Pending`/`ImagePullBackOff`, or has the container actually run?
2. Which probe is failing: startup, readiness, or liveness?
3. What do the previous container's application logs say?
4. Are there `OOMKilled`, `Evicted`, node pressure, or exit signals?
5. How did CPU throttling, memory, ephemeral storage, or PID usage change?
6. Was there a recent deploy, config, secret, CA, or node upgrade around failure time?
7. Does the health endpoint actually reflect business-processing readiness?
8. Are there signs of attack/abuse or a traffic spike?

### 32.3. Temporary Mitigations and Post-Incident Verification

| Incident | Potential Mitigation | Post-Change Verification |
|---|---|---|
| Liveness restart storm | Shed traffic, tune probe based on evidence | Restart rate drops; p99/availability recover |
| Memory OOM | Shed load, raise memory budget reasonably, profile leaks | No more OOM; memory peaks remain within SLO |
| Node DiskPressure | Stop log/cache growth, rebalance workloads, add capacity | Node condition recovers; evictions subside |
| Readiness dependency cascade | Add fallbacks/circuit breakers, spare capacity | Ready endpoints and business success stabilize |
| Broken SIGTERM handler | Fix app/process tree, test graceful shutdown | Drains within budget; zero lost jobs |
| PIDs/fd leak | Bound concurrency, fix leaks, monitor pools | PIDs/fds plateau; no `EMFILE`/`EAGAIN` errors |
| Image/secret config error | Fix admission/config/secret permissions | Container starts and probe behavior matches contract |

Actions must follow authorization and runbooks. Never mass-delete Pods before knowing the cause, enable `privileged` to bypass permissions, or disable seccomp/LSM to work around probe failures.

### 32.4. When DoS or Compromise Is Suspected

An unusual traffic spike can induce CPU throttling and liveness failures. Coordinate AppSec/IR and SRE:

- Preserve logs, request patterns, and runtime telemetry.
- Rate-limit or block attack sources based on evidence and policy.
- Isolate suspected compromised workloads when needed, accounting for active transactions.
- Audit secrets, ServiceAccounts, and network egress.
- Never publish images, stack traces, or raw tokens.
- Rebuild and deploy a clean image if the root cause is a CVE, misconfiguration, or image compromise; verify digest and policy.

### 32.5. Closing an Incident with Evidence

An incident should only be closed when:

- Root cause or hypothesis has solid supporting evidence.
- Code/config/resource/probe fixes went through reviewed PRs.
- Before/after tests and canary rollout completed.
- Metrics confirm reduced errors/restarts/OOMs within SLOs.
- Actual Pod `imageIDs` and effective config are verified.
- An owner and preventive actions are assigned, rather than just "restarted Pod."

## 33. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Container Running means the service is healthy." | The process may be alive yet failing to process requests. |
| "Unhealthy Docker HEALTHCHECK automatically restarts the container." | Docker Engine does not restart by default solely from health state. |
| "Kubernetes uses Dockerfile HEALTHCHECK for liveness." | Kubernetes defines probes independently in PodSpec. |
| "Readiness failure restarts the container." | Readiness mainly controls receiving Service traffic. |
| "Liveness failure only removes the Pod from the Service." | Liveness failures can trigger container restarts. |
| "`startupProbe` and `initialDelaySeconds` are always identical." | `startupProbe` actively polls startup and gates liveness/readiness. |
| "One `/health` endpoint fits every purpose." | Readiness, liveness, and startup have distinct failure semantics. |
| "HTTP 302 means the probe failed." | Kubernetes HTTP probes can treat 200–399 as success. |
| "Passing a TCP probe proves the business API works." | TCP only checks port connectivity and can false-positive. |
| "Probes should query the DB 10 times/sec." | This can overload systems and cause cascading failures. |
| "Liveness should fail whenever an external API slows down." | Restarting rarely fixes a downstream outage. |
| "A `NotReady` Pod receives zero traffic immediately." | Direct connections and LB propagation can continue briefly. |
| "Apps catch SIGKILL to run cleanup." | SIGKILL cannot be caught. |
| "Shell-form ENTRYPOINT always forwards SIGTERM." | A shell PID 1 may fail to forward signals properly. |
| "Increasing `terminationGracePeriodSeconds` guarantees graceful shutdown." | Apps still need handlers/draining, and forced kills remain possible. |
| "`preStop` gets its own separate grace period." | The hook executes inside the termination budget. |
| "Exceeding CPU limit causes `OOMKilled`." | CPU gets throttled; memory OOM is a separate mechanism. |
| "Exit code 137 always means memory OOM." | Other SIGKILL causes also yield 137. |
| "`Evicted` means the container exceeded its memory limit." | It can be node memory or ephemeral-storage pressure. |
| "Requests are hard caps." | Requests govern scheduling/QoS; limits enforce ceilings. |
| "Low working-set snapshot means no spike occurred." | Point-in-time metrics can miss short peaks. |
| "Guaranteed QoS means a Pod can never be OOM-killed." | There is no absolute immunity. |
| "`emptyDir` Memory does not count toward RAM." | tmpfs consumes memory and contributes to OOM accounting. |
| "Read-only rootfs means the app cannot write anywhere." | Mounted volumes/tmpfs can provide writable paths. |
| "PIDs limit replaces reaping zombie processes." | Limits cap runaway growth; they do not fix leaks. |
| "`CrashLoopBackOff` is a root cause." | It is a backoff state; check logs, events, and exit reasons. |
| "HPA automatically fixes any probe failure." | HPA lags and depends on metrics/capacity. |
| "Health endpoint 200 means the image has no CVEs." | Runtime health and security scans are completely separate. |
| "Valid Deployment YAML guarantees live Pods match." | Defaults, webhooks, old replicas, and imageIDs must be checked. |
| "Just deleting Pods cures everything." | It can mask root causes, drop state, and cause downtime. |

## 34. Scenario Exercises with Answers

### Scenario 1 — Process Alive, Docker Reports Unhealthy

The main container still serves some endpoints, while `docker inspect` shows `State.Health.Status=unhealthy`.

**Approach:** inspect the healthcheck command, logs/output, and contract; do not assume Docker will restart or self-heal it. Check whether any external orchestrator reads health state.

### Scenario 2 — Slow-Starting App Restarted by Liveness

A service takes 90 seconds to warm its model, while liveness starts after 10 seconds and fails repeatedly.

**Approach:** configure a separate `startupProbe` budgeted from startup p99 and inspect why warmup is slow; liveness should only start after startup succeeds. Do not merely inflate liveness timeout endlessly.

### Scenario 3 — Database Outage Restarts Every Pod

Every replica's liveness runs a SQL query; the DB slows down and all replicas restart.

**Approach:** move external dependency checks to readiness where matching the contract; liveness should assess process recoverability, paired with graceful degradation and circuit breakers.

### Scenario 4 — Readiness False Without Process Restart

An app is draining and returns `/readyz=503`, `/livez=200`.

**Approach:** this can be intended behavior. Check EndpointSlices/Service and in-flight connections rather than using liveness to kill it prematurely.

### Scenario 5 — CPU Throttled, Liveness Times Out

A container has a low CPU limit, p99 latency climbs, and restart count increases.

**Approach:** correlate CPU throttling with probe failures; reduce health endpoint cost, profile/tune budgets, consider scaling and canary rollouts. Do not merely increase retries while ignoring saturation.

### Scenario 6 — OOMKilled, Exit 137

Container status shows `lastState.terminated.reason=OOMKilled` after a traffic peak.

**Approach:** perform memory profiling and inspect cgroup events, requests/limits, leaks, payload/queue controls, and testing; do not assume a SIGTERM handler ran.

### Scenario 7 — Exit 137 Without OOMKilled

A container is force-killed after termination timeout expires, leaving exit 137.

**Approach:** inspect deletion events, SIGTERM logs, grace-period expiry, and operator actions. Do not infer OOM solely from exit code 137.

### Scenario 8 — Pod Evicted, Node DiskPressure

A Pod floods logs into its writable layer, the node runs out of local storage, and the Pod is evicted.

**Approach:** check node conditions/storage usage, bound log retention, and configure ephemeral limits and capacities; raising `memory.limit` alone will not solve disk pressure.

### Scenario 9 — Memory-Backed EmptyDir Exceeds Expectations

An app writes large files to `emptyDir.medium: Memory`, causing memory usage to climb rapidly.

**Approach:** verify tmpfs size/accounting, limit temp files, and move persistent/large data to appropriate storage; do not treat tmpfs as disk independent from RAM.

### Scenario 10 — Fork/Exec Failures

A worker pool spawns children without bound, hitting `Resource temporarily unavailable`.

**Approach:** check PID limits/cgroup, thread/process counts, and zombie leaks; implement bounded pools and child reaping rather than disabling PID limits.

### Scenario 11 — Shell Wrapper Fails to Forward SIGTERM

A container runs `sh -c "python app.py"`, and `docker stop` kills it before the app drains connections.

**Approach:** use exec-form ENTRYPOINT or an `exec` wrapper, test SIGTERM handling, and consider an init wrapper when subprocesses exist.

### Scenario 12 — Slow Shutdown Caused by preStop Sleep

A Pod has 30s grace, `preStop` sleeps 30s, and the app needs 15s to drain.

**Approach:** insufficient budget. Redesign `preStop`/draining, application behavior, external LB propagation, and grace duration based on measurements.

### Scenario 13 — Health Endpoint Leaks Internal Info

`/healthz` returns JSON containing database URIs and worker secrets.

**Approach:** strip responses down to minimal needed status, protect routes/telemetry, and rotate exposed credentials; probes are not public debug APIs.

### Scenario 14 — ImagePullBackOff While Team Edits Liveness

A Pod has no running container due to a registry x509 error.

**Approach:** diagnose registry TLS/CAs on the node runtime and `imagePullSecrets`/auth if needed; liveness has not even run because the image never pulled.

### Scenario 15 — Legitimate Job Restarted Needlessly

A Job runs 10 minutes then exits 0, but its template includes an HTTP liveness probe on a non-existent endpoint.

**Approach:** classify the workload as batch; use Job deadlines/backoff/idempotency instead of forcing an inappropriate HTTP liveness probe.

### Scenario 16 — OOM After Rollout Despite Unchanged Requests/Limits

The new image loads more startup data/caches than before.

**Approach:** compare release digests, source changes, heap profiles, and startup metrics, benchmark before/after, and adjust memory budgets and gradual rollouts rather than blaming the node entirely.

### Scenario 17 — App "Ready" While Customers Receive 500s

The probe only tests the TCP/HTTP listener while a business endpoint has a logic bug.

**Approach:** expand application error/availability monitoring and integration tests, consider meaningful readiness contracts, and avoid turning liveness into an end-to-end load test.

### Scenario 18 — Container Works After Enabling Privileged

The app hit a permission error writing to `/tmp` under `readOnlyRootFilesystem`; an operator suggests `privileged=true`.

**Approach:** identify writable paths and ownership, use bounded `emptyDir`/tmpfs per policy, and keep non-root/dropped capabilities; never use `privileged` to fix file permission errors.

### Scenario 19 — Different Nodes Produce Different Outcomes

A Pod runs fine on node A yet OOMs/slows on node B with the same image digest.

**Approach:** compare node capacity, kernel/cgroup/runtime versions, NUMA/architecture, QoS, pressure, and placement; do not assume image signatures guarantee identical runtime resources or behavior.

### Scenario 20 — Alert Suspects Attacker Triggering Restart Storm

A client sends oversized payloads causing app CPU/memory spikes and probe timeouts.

**Approach:** initiate AppSec/SRE triage, verify traffic, enforce rate/payload limits, input validation, container isolation, and resource budgets; follow incident runbooks if exploitation is indicated.

## 35. Healthcheck, Lifecycle, and Limits Implementation Checklist

### A. Health Contract and Docker Image

- [ ] Clearly distinguish `/startupz`, `/readyz`, `/livez`, or equivalents.
- [ ] Keep healthcheck endpoints lightweight and bounded by timeouts without arbitrary heavy dependencies.
- [ ] Ensure health responses contain no tokens, stack traces, internal URIs, or customer data.
- [ ] Docker `HEALTHCHECK` uses an executable present in the image; distroless images are not forced to install a shell unnecessarily.
- [ ] Healthcheck exit codes match proper semantics rather than always returning `exit 0`.
- [ ] `interval`/`timeout`/`retries`/`start-period` are chosen from measurements.
- [ ] Team understands Docker `unhealthy` does not auto-restart under default Engine behavior.
- [ ] ENTRYPOINT/CMD uses exec form or a wrapper forwarding signals properly.
- [ ] Dockerfile puts no secrets in ENV/ARG/history/layers.
- [ ] Images are scanned, signed/provenance-verified, and digest-pinned on release.

### B. Kubernetes Probes

- [ ] Workload is classified as API, worker, batch, or sidecar before selecting probes.
- [ ] `startupProbe` has an adequate startup budget and verifies actual initialization.
- [ ] `readinessProbe` reflects whether the instance should take traffic, without requiring every dependency unconditionally.
- [ ] `livenessProbe` detects unrecoverable states requiring restart rather than transient dependency errors.
- [ ] `timeoutSeconds`/`periodSeconds`/`failureThreshold` fit observed latency and CPU pressure.
- [ ] `successThreshold` adheres to Kubernetes API constraints.
- [ ] HTTP probes connect cleanly via Pod IP/appropriate interface without needlessly exposing public routes.
- [ ] HTTP/TCP/exec/gRPC probes match the image/runtime without disabling TLS verification.
- [ ] Probes put no credentials in command args, URLs, or events.
- [ ] Tests cover slow startups, readiness flapping, liveness timeouts, and recovery.

### C. PID 1 Lifecycle and Shutdown

- [ ] Main process receives SIGTERM directly or via proper forwarding.
- [ ] If a shell wrapper is used, `exec` or child reaping is reviewed.
- [ ] Nothing relies on catching SIGKILL or cleaning up after OOM kills.
- [ ] SIGTERM handler is idempotent, stops new work intake, and drains.
- [ ] Grace period leaves margin above measured drain time.
- [ ] `preStop` does bounded work within the termination grace budget.
- [ ] In-flight requests have safe semantics if interrupted.
- [ ] Queue jobs define ACK/retry/idempotency and clear deadlines.
- [ ] Rollouts are tested under controlled realistic traffic, not merely idle apps.
- [ ] EndpointSlices/load balancer routing and old Pods are monitored during termination.

### D. CPU/Memory/PIDs/Storage

- [ ] Requests/limits are set from measurements and workload type.
- [ ] Team distinguishes CPU throttling from memory OOM.
- [ ] CPU throttling metrics and latency correlations exist.
- [ ] Memory peak/cgroup OOM metrics and backoff/restart events exist.
- [ ] Plans exist for node memory/disk pressure and Pod evictions.
- [ ] Exit code 137 is never used alone to conclude OOM.
- [ ] PIDs/fds are monitored and bounded; child processes are reaped.
- [ ] Caches/logs/local files are bounded; ephemeral storage cannot grow infinitely.
- [ ] Memory-backed `emptyDir` is accounted for in memory budgets and `sizeLimit`.
- [ ] Read-only rootfs pairs with needed writable tmp paths rather than enabling `privileged`.
- [ ] HPA, resource quotas, QoS, node capacity, and placement are evaluated together.

### E. Security, Deployment, and Evidence

- [ ] Container runs non-root with `allowPrivilegeEscalation=false` where compatible.
- [ ] Unneeded capabilities are dropped, seccomp/LSM applied, and host sockets unmounted.
- [ ] ServiceAccount/RBAC/network policies/secrets follow least privilege.
- [ ] Probe endpoints are not unintentionally exposed on public Ingress.
- [ ] CI tests probes, graceful shutdown, resource pressure, and image configuration.
- [ ] Admission validates Pod security/limits and artifact trust per active policy.
- [ ] Rollouts use exact scanned/approved image digests.
- [ ] Live Pod `imageIDs` (app/init/sidecar) and effective PodSpecs are verified.
- [ ] Incident runbooks cover OOM/eviction/restart storms/DoS/compromise.
- [ ] Logs and diagnostic artifacts are redacted and access-controlled.
- [ ] Owners, metrics, canaries, rollbacks, and time-bound exceptions are in place if needed.

## 36. Practical Lab Evaluation Rubric

| Criterion | Passing Evidence | Failing Conditions |
|---|---|---|
| Health semantics | Distinguishes startup, readiness, liveness, and Docker health | Treats a single static 200 endpoint as sufficient |
| Docker behavior | Explains why `unhealthy` does not auto-restart | Confuses `unhealthy` with container exit |
| Probe timing | Explains period/timeout/threshold/startup budget | Picks arbitrary numbers without measurement |
| Dependency handling | Avoids heavy external calls in liveness | Restarts all replicas whenever DB slows |
| Signal handling | PID 1 receives SIGTERM, exits with logs/timeout | Shell wrapper swallows signals or awaits SIGKILL |
| Graceful shutdown | Implements stop-intake, drain, bounded cleanup, idempotency | Just sleeps and hopes requests finish |
| Resource semantics | Distinguishes requests/limits and CPU throttling | Calls every limit hit `OOMKilled` |
| Memory OOM | Collects memory/`lastState`/cgroup evidence | Relies solely on exit 137 |
| Node eviction | Checks node conditions/storage pressure | Treats `Evicted` like a normal app crash |
| PIDs/fds/storage | Explains bounds, leak causes, and monitoring | Disables limits instead of fixing leaks |
| Runtime hardening | Non-root, read-only, drop capabilities, seccomp | Enables `privileged` on write failures |
| Labs A–D | Uses safe Docker lab flags and health markers | Induces OOM/fork bombs or touches production |
| Labs E–H | Uses read-only Kubernetes/fixtures and timeline tables | Claims live-cluster execution when only analyzing samples |
| Evidence | Reports PASS/FAIL/UNKNOWN with timestamps and scope | Hides scan/probe errors or fabricates outputs |
| Remediation | Verifies tests/canary/`imageID` after changes | Merely deletes Pods or restarts processes |

### 36.1. Submission Report Template

~~~text
Student / lab environment:
Docker/BuildKit versions (if executed):
Kubernetes/CRI version (if a lab cluster was available):

Health contract:
  startup condition:
  readiness condition:
  liveness condition:

Docker test:
  healthy at:
  unhealthy at:
  main process still running?:
  restart count:

Lifecycle test:
  PID1 command:
  stop signal observed:
  shutdown duration:
  cleanup confirmed:

Resource assessment:
  CPU request/limit/throttling evidence:
  Memory request/limit/OOM evidence:
  Node pressure/eviction evidence:
  PIDs/fd/storage risks:

Kubernetes evidence or fixture:
  Pod status and probe failure cause:
  actual imageID/platform:
  readiness vs liveness result:
  events/logs redacted:

Risk and remediation:
  root cause hypothesis:
  security implications:
  proposed fix and rollback:
  post-change verification:
  unknowns and coverage limits:
~~~

Never submit Kubernetes tokens, raw production logs, client credentials, or private keys. For any unexecuted section due to missing environment, mark **NOT_EXECUTED** with proposed verification steps rather than filling in PASS.

### 36.2. Scoped Lab Environment Cleanup

After finishing the Docker labs, remove only containers created for this lesson:

~~~bash
# Confirm the exact lab container before cleaning up:
docker ps -a --filter name=runtime-health-lab

# Only if this is the exact container created in Lab B:
docker rm -f runtime-health-lab

# Remove only the image built for this lab:
docker image rm local/runtime-health:lab
~~~

If the container no longer exists, Docker may return an error; that is never a reason to run `docker rm -f $(docker ps -aq)` or `docker system prune` on a shared host.

Verify the directory before deleting:

~~~bash
printf 'RUNTIME_LAB=%s\n' "$RUNTIME_LAB"
ls -la "$RUNTIME_LAB"

# Only if RUNTIME_LAB is the dedicated mktemp directory for this lesson:
rm -f -- "$RUNTIME_LAB/app.py"
rm -f -- "$RUNTIME_LAB/Dockerfile"
rm -f -- "$RUNTIME_LAB/.dockerignore"
rmdir -- "$RUNTIME_LAB"
~~~

Never run recursive wildcard deletes on unverified paths. If the directory contains non-lab files or the variable was lost, **halt cleanup** and inspect manually.

## 37. Technical References

Syntax and behavior can differ across Docker Engine, container runtimes, Kubernetes, and Linux kernel versions. Before applying in production, consult **documentation matching your deployed versions**, OS/cgroup v1/v2 support, security rules, and internal policies:

1. [Dockerfile reference — HEALTHCHECK, ENTRYPOINT, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/) — image health commands, process startup, and stop semantics.
2. [Docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--memory`, `--cpus`, `--pids-limit`, security options, and runtime health.
3. [Docker container stop reference](https://docs.docker.com/reference/cli/docker/container/stop/) — termination signals and stop timeouts.
4. [Docker — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/) — restart policies.
5. [Docker container stats reference](https://docs.docker.com/reference/cli/docker/container/stats/) — observing resource usage.
6. [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` and health conditions.
7. [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — probe types and semantics.
8. [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — HTTP/TCP/exec/gRPC and thresholds.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod states, container lifecycle, and termination.
10. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU/memory/ephemeral storage.
11. [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — QoS and eviction/OOM relationship.
12. [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — MemoryPressure/DiskPressure/PIDPressure and pod eviction behavior.
13. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates and availability.
14. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — completion, retry/backoff, and active deadlines.
15. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — ready/serving/terminating conditions.
16. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted/Privileged.
17. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, privilege escalation, seccomp.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network isolation and traffic restriction.
19. [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — `cpu.stat`, `memory.events`, `pids.max`, and cgroup semantics.
20. [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signal delivery and handling.
21. [Linux pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html) — PID namespaces and PID 1's role.
22. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — container hardening.
23. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Pod/runtime controls.
24. [OpenTelemetry Observability](https://opentelemetry.io/docs/) — traces/metrics/logs for correlation where deployed.

## 38. Summary: Accurate Healthchecks, Clean Shutdown, and Observable Limits

In container security, "Running," "Healthy," or "Ready" can never be treated as a security certification. These signals drive distinct operational decisions; confusing them turns probes and restart policies into outage amplifiers or denial-of-service vectors.

Eight core takeaways:

1. **Define the health contract first:** `startup` measures startup completion; `readiness` governs traffic routing; `liveness` decides when to restart.
2. **Never confuse Docker and Kubernetes:** Dockerfile `HEALTHCHECK` provides health status without auto-restarting under default Docker Engine; Kubernetes defines independent probes and actions in PodSpec.
3. **Design PID 1 and signals properly:** exec-form ENTRYPOINT, SIGTERM handler, child reaping, and time-bounded graceful shutdown; SIGKILL/OOM skips cleanup.
4. **Understand requests and limits:** requests drive scheduling, CPU limits throttle, memory limits can trigger OOM, and node pressure can evict Pods.
5. **Look for true causes during restarts:** `CrashLoopBackOff` is not a root cause; exit 137 alone does not prove OOM; `Evicted` does not automatically equal a container memory-limit breach.
6. **Protect both resources and privileges:** non-root, seccomp/LSM, dropped capabilities, read-only rootfs, secrets/RBAC, and network policies remain essential.
7. **Prove with evidence, never guess:** logs, events, container `lastState`, cgroup metrics, startup/shutdown timings, EndpointSlices, `imageID`, and canary telemetry must align chronologically.
8. **Build controlled recovery:** timeouts/retries/idempotency, bounded queues, incident runbooks, safe rollouts/rollbacks, and user-facing SLOs rather than green healthcheck badges alone.

Within **DEVSECOPS_CONTAINER_SECURITY**, the goal of this lesson is not memorizing `/livez`, `/readyz`, and `/startupz`, but proving with evidence: **"When the application starts slowly, loses a dependency, gets CPU throttled, exceeds its memory limit, or receives SIGTERM, what will the container do, how will Kubernetes react, is the disruption acceptable, and which controls keep that event from becoming a security risk?"**
