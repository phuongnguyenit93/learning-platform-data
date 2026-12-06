# Tracking Exit Codes, Termination Reasons, and the PID 1 Process

## Lesson Objectives

A Pod may report `CrashLoopBackOff` after running only a few seconds; a container may terminate with code `137`; or a Deployment may take far too long to update because the application ignores `SIGTERM` when asked to stop. These symptoms share a common root: **Kubernetes manages container lifecycles, yet does not inherently understand the application logic causing the main process to stop or react slowly**. To troubleshoot accurately, operators must read termination fields and know which process serves as **PID 1** inside the container.

After this lesson, you will be able to:

- Distinguish **Pod phase**, container state, the `kubectl` `STATUS` column, `restartCount`, and restart-related events.
- Read `state.terminated`, `lastState.terminated`, `exitCode`, `reason`, `signal`, `startedAt`, `finishedAt`, and `message`.
- Interpret common exit codes such as `0`, `1`, `2`, `126`, `127`, `137`, `139`, and `143` without drawing false conclusions from a number alone.
- Describe how Linux and container runtimes deliver stop signals, along with the roles of `SIGTERM`, `SIGKILL`, and **PID 1**.
- Write `ENTRYPOINT`/`CMD` or `command`/`args` properly, use `exec` where appropriate, and understand child process *reaping*.
- Explain `terminationGracePeriodSeconds`, `preStop`, readiness, liveness, `restartPolicy`, and backoff mechanics.
- Distinguish application crashes from OOM kills, liveness-triggered restarts, Node-level evictions, and controller Pod replacements.
- Practice creating Pods that exit cleanly, fail, crash-loop, and trap TERM signals, analyzing them with `kubectl`.
- Follow a safe diagnostic workflow before restarting, scaling, rolling back, or adjusting resource limits.

**Scope:** This lesson belongs to the *Health and Lifecycle* chapter of the Kubernetes module. It focuses on Linux processes inside containers and kubelet/container runtime mechanics, connecting to Deployments, Services, networking, scheduling, RBAC, resource limits, autoscaling, and desired-state operations. Signal and PID 1 examples apply to **Linux containers**; Windows containers follow a different process and termination model.

## 1. Starting From an Incident: Why Did the Container Terminate?

Suppose Deployment `payments-api` requests three replicas. After an image update, an engineer sees:

```text
NAME                            READY   STATUS             RESTARTS   AGE
payments-api-7c9db7f5b7-bk2sz   0/1     CrashLoopBackOff   5          9m
payments-api-7c9db7f5b7-f8ncq   0/1     CrashLoopBackOff   4          9m
payments-api-7c9db7f5b7-zlmnp   0/1     CrashLoopBackOff   5          9m
```

Questions unanswered by that summary line alone:

- Did the app process exit on its own, or did the kubelet ask it to stop?
- If exit code `137` appears, was it out-of-RAM or another `SIGKILL`?
- How did the previous run terminate, and are its logs still readable?
- Was the container killed by a liveness probe, OOM, or a bad startup command?
- Did the main container process receive stop signals?
- Did the controller create a **new Pod**, or did the kubelet simply **restart the container inside the same Pod**?

A solid first command:

```bash
# Replace namespace/pod with verified objects on your cluster.
kubectl -n payments get pod payments-api-7c9db7f5b7-bk2sz -o yaml
```

The goal is inspecting `status.containerStatuses` and `Events` rather than blaming Kubernetes for every `CrashLoopBackOff`.

## 2. Four Status Layers to Distinguish

Kubernetes tracks multiple status layers because **the Pod is the scheduling/orchestration unit** while **containers are where processes execute**.

| Observation Layer | Example | What Does It Tell You? |
|---|---|---|
| **Pod phase**: `status.phase` | `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown` | High-level Pod lifecycle stage in the API |
| **Container state** | `waiting`, `running`, `terminated` | State of each specific container |
| **Previous run**: `lastState` | `terminated.exitCode: 1` | Outcome/cause recorded for the preceding container run |
| **`kubectl get pods` display** | `CrashLoopBackOff`, `Completed`, `Error`, `ContainerCreating` | Convenient human summary, **not always the Pod phase** |

**`CrashLoopBackOff` is not a Pod phase.** It appears as a container waiting reason during restart backoff. The `STATUS` column in `kubectl get pods` prioritizes container-level reasons rather than printing `status.phase` literally.

### 2.1. Pod Phase

| Phase | Basic Interpretation |
|---|---|
| `Pending` | Pod accepted by Kubernetes, yet one or more containers have not finished starting/creating; may be waiting for scheduling, image pull, volumes, or runtime |
| `Running` | Pod bound to a Node; containers created and at least one container is running, starting, or restarting |
| `Succeeded` | All containers exited successfully and will not be restarted |
| `Failed` | All containers terminated and at least one failed, or Pod failed per termination rules |
| `Unknown` | Pod status cannot be determined, e.g., lost communication with the Node |

A Pod whose container crash-loops under `restartPolicy: Always` can still report `phase: Running`. A completed Job Pod can display `STATUS=Completed` while its `phase=Succeeded`.

### 2.2. Container State

Inside `status.containerStatuses[]`, each container reports its current state:

```yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 3
      state:
        waiting:
          reason: CrashLoopBackOff
          message: back-off restarting failed container
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          startedAt: "2026-01-01T10:00:00Z"
          finishedAt: "2026-01-01T10:00:02Z"
```

This is an **illustrative status snippet**, not an applyable manifest. Common fields:

- `state.waiting`: container is not running yet, often with `reason` and `message`.
- `state.running.startedAt`: container is running and when it started.
- `state.terminated`: container has exited, with outcome details.
- `lastState`: previous state of the container, typically the run before kubelet restarted it.
- `restartCount`: recorded container restarts in this Pod, not newly created Pods.
- `ready`: whether the container satisfies its readiness criteria.

**`lastState` does not store complete history across all crashes.** It is not a log database. When a container restarts many times, combine logs, Events, and observability history to reconstruct the timeline.

### 2.3. Is the Exit Code in `state` or `lastState`?

For a Pod with `restartPolicy: Never` that has finished, you usually read:

```text
status.containerStatuses[0].state.terminated.exitCode
```

For a Pod with `restartPolicy: Always` where the container is waiting or has restarted, the previous exit usually sits in:

```text
status.containerStatuses[0].lastState.terminated.exitCode
```

Never assume one of these paths is always populated. While a container is running for the first time, neither `terminated` nor `lastState.terminated` may exist yet.

## 3. Reading Exit Codes: What Is an Exit Code?

In the Unix/Linux process model, a program exits by:

1. Returning a status code from `main` or calling `exit(n)`.
2. Being terminated by a *signal*.
3. Hitting an error causing it to exit or be force-stopped by the OS.

The container runtime and kubelet record the exit code alongside contextual status fields. **Exit codes are clues; understanding the cause requires context.**

### 3.1. Common Exit Codes

| Exit Code | Common Meaning | Follow-Up Questions to Ask |
|---:|---|---|
| `0` | Process exited successfully by application convention | Is this a run-to-completion Job, or a long-lived service that shouldn't exit? |
| `1` | General error returned by app or shell | Do logs show exceptions, missing env vars, or connection errors? |
| `2` | Commonly CLI usage/syntax error in some programs/shells | Are `command`/`args`, flags, or entrypoint syntax wrong? |
| `126` | Shell found command yet could not execute it | Execute permissions, binary format, architecture, or interpreter mismatch? |
| `127` | Shell could not locate command | Wrong path, missing binary, broken `PATH`? |
| `128 + N` | Common shell convention when killed by signal N | Which signal? Why was it sent? |
| `137` | Often associated with `128 + 9` = SIGKILL | OOM kill, grace period expiration, or manual SIGKILL? |
| `139` | Often associated with `128 + 11` = SIGSEGV | Invalid memory access in native code? |
| `143` | Often associated with `128 + 15` = SIGTERM | Rollout, delete, scale-down, probe failure, or intentional stop? |

**Important:** codes like `126`/`127` and `128 + signal` are **common Linux shell/runtime conventions**, not strict laws binding every program. An app can also **explicitly call `exit(137)`**. Never jump to "137 definitely means OOM" or "143 definitely means kubelet stopped the Pod."

### 3.2. Even Exit 0 Can Be a Problem

For a finite batch Job, `exitCode: 0` is usually desired. Yet for an HTTP server inside a Deployment, a process calling `exit 0` after five seconds signals a design or command error: a service must stay alive to serve requests.

If a Deployment Pod has `restartPolicy: Always`, the kubelet tries to restart the container on exit **even when exit code is 0**. Seeing code 0 in `lastState` therefore does not prove a Deployment is healthy.

### 3.3. `reason` and `message` Add Crucial Context

Terminated container status can include:

```yaml
state:
  terminated:
    containerID: containerd://...
    exitCode: 137
    reason: OOMKilled
    message: ""
    startedAt: "2026-01-01T11:00:00Z"
    finishedAt: "2026-01-01T11:03:04Z"
```

When `reason: OOMKilled` appears, the runtime/kubelet reports an OOM-related termination—far stronger evidence than `137` alone. Still, inspect resource limits, memory graphs, Node status, and app logs.

Other common `reason` values include `Completed` or `Error`. Never hardcode logic assuming only these three strings exist: reasons vary with conditions and runtime/kubelet reporting.

### 3.4. `signal`, `startedAt`, and `finishedAt`

`signal` may record the terminating signal number if reported by the runtime; it is not always populated or non-zero across all statuses. `startedAt` and `finishedAt` bracket the duration of **that specific run**.

For example, a container runs for 2 seconds, exits 1, and restarts after growing backoff delays. The 2-second runtime and the backoff intervals between restarts are **two separate measurements**: container runtime duration excludes kubelet backoff waits.

## 4. Path of Container Termination

When a Pod needs to stop, multiple Kubernetes control layers participate:

```mermaid
sequenceDiagram
    participant O as Operator / Controller
    participant A as Kubernetes API
    participant K as Kubelet on Node
    participant R as Container runtime
    participant P as PID 1 / main process
    O->>A: Request Pod delete / replacement
    A-->>K: Pod marked for termination
    K->>K: Start grace period
    K->>P: Run preStop if configured
    K->>R: Request container stop
    R->>P: Send stop signal (usually SIGTERM)
    alt Process exits in time
        P-->>R: Exit code / status
    else Still running at deadline
        K->>R: Force stop on grace expiration
        R->>P: SIGKILL (Linux)
    end
    R-->>K: Terminated status
    K-->>A: Report status when possible
```

This simplifies the sequence. EndpointSlice/Service updates, multi-container Pods, sidecars, unresponsive Nodes, and force deletions can alter exact ordering. **Not every container termination comes from Pod deletion**; processes also crash, get restarted by liveness, or hit OOM.

### 4.1. What Is Graceful Shutdown?

A server implementing graceful shutdown typically:

1. Catches the stop signal, commonly `SIGTERM` on Linux.
2. Stops taking new work/requests or marks itself unready per design.
3. Lets active requests or critical transactions finish within a bounded timeout.
4. Closes listeners, connections, and workers, freeing resources.
5. Exits before the grace period expires.

This helps during Deployment rollouts, scale-downs, orderly Node drains, or Pod replacements. However, graceful shutdown **is not guaranteed** if a Node loses power, panics, or suffers a severe runtime crash.

### 4.2. `terminationGracePeriodSeconds`

In PodSpec:

```yaml
spec:
  terminationGracePeriodSeconds: 30
```

If omitted, Kubernetes typically defaults to **30 seconds**. When terminating a Pod, the kubelet gives the app up to this duration to stop cleanly before force-killing containers.

**Do not interpret this as "30 seconds starting after SIGTERM."** The grace period begins when Pod termination starts; if a `preStop` hook is configured, hook execution time **counts inside** that grace window. A slow hook can starve the app of time to exit cleanly.

### 4.3. Lifecycle Hook `preStop`

Example:

```yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: api
      image: example.invalid/orders-api:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "echo 'preStop invoked'; sleep 3"]
```

`example.invalid` is just a placeholder image. During graceful termination, the kubelet runs `preStop` (if configured and applicable) before telling the runtime to stop the container. **Never use `preStop` to mask an app that ignores SIGTERM.** Hooks should stay short, safe to re-run, and never exhaust the grace budget.

Do not rely solely on a fixed `sleep` as your only protection against dropped requests. Combine readiness, endpoint propagation awareness, connection draining, and true graceful shutdown logic.

### 4.4. `Terminating` Is Not a Pod Phase

When you see:

```text
NAME          READY   STATUS        RESTARTS
orders-api    0/1     Terminating   0
```

`Terminating` is a presentation label indicating Pod deletion is underway, tied to `metadata.deletionTimestamp`. It is **not** a standalone `status.phase` value. When diagnosing a Pod "stuck Terminating," inspect finalizers, kubelet/Node health, volume unmounts, networking, and related causes rather than Pod phase alone.

## 5. PID 1 Inside a Container: Why It Matters So Much

In a Linux container, the first process launched inside its **PID namespace** normally gets PID 1. This acts as the namespace's **init process**, carrying special rules for signal handling and reaping exited child processes.

A container stays alive as long as its **main container process** stays alive. Once that process exits, the runtime marks the container terminated even if background child processes were spawned.

### 5.1. PID 1 Might Not Be Your Application

Compare two ways to launch a container:

```text
Approach A — application runs as PID 1:

PID 1  java -jar /app/orders-api.jar

Approach B — shell runs as PID 1:

PID 1  /bin/sh -c "java -jar /app/orders-api.jar"
  └── PID 7  java -jar /app/orders-api.jar
```

In Approach A, the runtime sends SIGTERM straight to the app. In Approach B, the signal goes to the **shell** at PID 1; whether the shell forwards it to Java depends on the command, shell implementation, traps, and how the child started.

Some shells optimize by `exec`-replacing themselves on the final command, so **never guess PIDs solely from command strings**. Inspect the live process tree inside the container if you need certainty.

### 5.2. First Issue: Catching and Forwarding Signals

Linux treats default signal actions differently for PID 1 than for regular processes. If PID 1 does not install an explicit handler for signals with default actions, sending that signal **may have no effect**. Furthermore, shell wrappers do not automatically forward SIGTERM to child processes.

Consequences:

- Kubelet/runtime asks to stop the container.
- Shell PID 1 fails to forward the signal to the app.
- The app never knows it should stop accepting requests.
- Grace period expires; runtime force-kills with SIGKILL.
- Logs/status may show `137`; correlate Events and timing to see why.

**Not every shell PID 1 is broken.** A shell script with proper trapping, forwarding, and waiting can work; however, the simplest setup for single-process apps is letting the main executable run as PID 1.

### 5.3. Second Issue: Reaping Child Processes

In Unix/Linux, when a child process exits, its parent must call `wait` to collect its exit status. Otherwise, the child remains a **zombie** (terminated yet still holding a process table entry until reaped).

Inside a PID namespace, PID 1 adopts orphaned child processes. Applications not written to act as an init process may fail to reap grandchildren spawned by libraries or subprocesses.

For example, a worker repeatedly spawning child commands without `wait` accumulates zombies over time. Impact varies with process models and runtimes, which is why many images include a **minimal init** dedicated to signal forwarding and reaping.

### 5.4. Common Solutions

| Launch Pattern | When Appropriate? | What to Verify |
|---|---|---|
| App executable directly as PID 1 | Single main process with proper SIGTERM handling and child cleanup | Does the app implement signal handlers and graceful shutdown? |
| Shell script ending in `exec` | Brief pre-start setup needed before launching app | Does the script genuinely use `exec` without leaving stray children? |
| Shell supervisor with trap/forward/wait | Deliberately coordinating multiple child processes | Does it handle forwarding, reaping, and exit status properly? |
| Minimal init like `tini`/`dumb-init` | App lacks complete PID 1/reaping support | Trusted binary, proper signal configuration, clean image packaging |

Kubernetes **does not automatically enable Docker `--init` on Pods**. If a container needs an init process, build it into the image or command; never assume the runtime injects `tini`.

## 6. Dockerfile: Exec Form vs. Shell Form

When building images, `ENTRYPOINT`/`CMD` syntax directly shapes the main process and stop signals.

### 6.1. Exec Form Recommended for Single-Process Apps

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This illustrative example assumes `app.jar` sits in the build context and the image meets security/operational standards. **Exec form** uses a JSON array and avoids spawning a `/bin/sh -c` wrapper.

With Java as the main process, the runtime sends signals directly to Java. The framework/app still needs shutdown hooks to drain requests and thread pools; exec form alone **does not create graceful shutdown** if the app ignores signals.

### 6.2. Risks of Shell Form

```dockerfile
# Caution: shell form typically introduces a shell wrapper.
ENTRYPOINT java -jar /app/app.jar
```

This usually executes inside a shell per image/runtime rules. PID 1 may become the shell, requiring verification of SIGTERM forwarding and child reaping.

### 6.3. Entrypoint Scripts: Use `exec`

When pre-launch setup is required:

```sh
#!/bin/sh
set -eu

echo "Preparing runtime settings"
# Short startup config, check required env vars...

exec java -jar /app/app.jar
```

Paired with a Dockerfile:

```dockerfile
COPY start.sh /usr/local/bin/start.sh
RUN chmod +x /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

`exec` replaces the shell process with Java at the same PID, making Java the main process receiving stop signals. **Never put an infinite loop or `sleep` before `exec`**, or the app will never launch.

### 6.4. When Multiple Processes Must Be Managed

Minimal shell example illustrating TERM forwarding:

```sh
#!/bin/sh
set -eu

child_pid=""
on_term() {
  echo "TERM received, stopping child"
  if [ -n "$child_pid" ]; then
    kill -TERM "$child_pid" 2>/dev/null || true
    wait "$child_pid" 2>/dev/null || true
  fi
  exit 0
}

trap on_term TERM INT

/app/server &
child_pid=$!
wait "$child_pid"
```

This is a **conceptual illustration**, not a production-grade supervisor. Spawning multiple processes or grandchildren involves process groups, restarts, timeouts, additional signals, and complex reaping. In such cases, prefer a battle-tested supervisor/init or split workloads into separate containers/Pods.

## 7. Kubernetes `command`/`args` and PID 1

In PodSpec, `command` overrides the image's executable/entrypoint, and `args` supplies arguments per Kubernetes conventions:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    command: ["java"]
    args: ["-jar", "/app/orders-api.jar"]
```

This is a PodSpec excerpt; the registry is illustrative. No shell is invoked; `java` launches directly as configured.

When a shell is needed for variable interpolation or chaining commands:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    command: ["/bin/sh", "-c"]
    args:
      - |
        echo "Starting API"
        exec java -jar /app/orders-api.jar
```

Here `exec` **replaces the shell with Java** right after logging. If the image is *distroless* or lacks `/bin/sh`, this fails; invoke the binary directly or package an appropriate entrypoint.

### 7.1. Do Not Confuse Container `command` With `kubectl exec`

- `containers[].command/args`: applied **when creating the container**, defining its main process and PID 1.
- `kubectl exec pod -- sh`: spawns **a separate auxiliary process inside a running container** for debugging; it never changes PID 1.

For instance, running `exit 1` inside a `kubectl exec` shell ends the debug shell while the app process continues running. **A `kubectl exec` exit code is not the main container's exit code.**

## 8. RestartPolicy, Backoff, and Controller Behavior

When the main process exits, the kubelet decides whether to restart the container based on `spec.restartPolicy` and health/lifecycle context.

| restartPolicy | Behavior When App Container Exits | Appropriate Use Cases |
|---|---|---|
| `Always` | Restarts on both exit 0 and non-zero | Long-running Pods, Deployments (required for Deployment app containers) |
| `OnFailure` | Restarts only if container exits with error | Jobs or task Pods wanting in-Pod retries |
| `Never` | Never restarts exited container | Jobs/test Pods preserving per-run exit status |

If omitted, Pods default to `Always`. Special rules for **init containers**, modern sidecars, or container-level restart policies where supported depend on Kubernetes version; the table covers standard app containers.

### 8.1. What Is `CrashLoopBackOff`?

If a container fails repeatedly while `restartPolicy` allows restarts, the kubelet applies **backoff** to avoid infinite rapid restarts. `STATUS` can display `CrashLoopBackOff` while `restartCount` increments across new container attempts.

```text
Pod UID = abc... (unchanged)
  container #1: runs 2s -> exit 1
  wait backoff
  container #2: runs 2s -> exit 1
  wait longer backoff
  container #3: ...
```

**Do not rely on hardcoded backoff formulas**: Kubernetes versions, configs, and feature gates change delay intervals. Just because logs say "crashed after 2 seconds" does not mean it restarts every 2 seconds.

### 8.2. Container Restart Is Not Creating a New Pod

| Scenario | Primary Component | What Changes |
|---|---|---|
| Process exits 1 with `restartPolicy=Always` | Kubelet + runtime | **Container instance** restarted inside **same Pod UID** |
| Liveness probe fails past threshold | Kubelet + runtime | Container stopped and restarted inside same Pod |
| Deleting a Deployment Pod | ReplicaSet controller + scheduler + kubelet | **New Pod** created to maintain replicas; new UID |
| Changing Deployment Pod template | Deployment controller + ReplicaSet | Rolling out new Pods per strategy |
| Standalone Pod with `restartPolicy=Never` finishes | Kubelet updates status | Pod enters terminal phase; no controller recreates it |

From `restartCount=5`, you cannot infer five new Pods were created. Inspect `metadata.uid`, `ownerReferences`, and the workload's Pod list.

### 8.3. Jobs vs. Deployments

Jobs evaluate Pod exit outcomes to determine completion or failure and may create replacement Pods up to `backoffLimit` and retry rules. Deployments maintain continuously running services; they do not treat an HTTP server's `exit 0` as "Job complete."

When troubleshooting, identify whether a Pod belongs to a `Deployment`, `Job`, `StatefulSet`, `DaemonSet`, or has no controller, because restart/replacement rules differ.

## 9. Liveness, Readiness, and Startup: How Do Probes Affect Exit Codes?

The kubelet runs probes to evaluate container health. **Not every probe failure terminates a container.**

| Probe | Purpose | Consequence When Threshold Reached |
|---|---|---|
| **readinessProbe** | Checks whether container can serve new requests | Container/Pod marked unready; normally never triggers container restart alone |
| **livenessProbe** | Checks whether a hung container needs restarting | Kubelet stops container and restarts per restart policy |
| **startupProbe** | Gives slow apps time to initialize before liveness/readiness | If failures continue past threshold, container can be stopped/restarted |

When liveness fails, Events log `Unhealthy` and `Killing` even if application logs show no exceptions. The container may report exit codes tied to SIGTERM/SIGKILL depending on how runtime/kubelet stopped it. **Exit 143 alone therefore does not prove a planned rollout or manual deletion.**

### 9.1. Probe Configuration Example

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    startupProbe:
      httpGet:
        path: /started
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

These endpoints only work if implemented by the application. If a database temporarily drops while the HTTP server stays healthy, reflect that in readiness rather than letting liveness trigger mass restarts. Tune `timeoutSeconds`, `initialDelaySeconds`, `periodSeconds`, and `failureThreshold` to workload behavior instead of reusing one static preset everywhere.

### 9.2. Self-Exit vs. Probe-Induced Termination

Two Pods showing `restartCount=3` might have completely different causes:

- App called `exit(1)` itself after detecting bad configuration.
- App stayed running, yet repeated liveness failures caused the kubelet to kill and restart it.

To tell them apart, inspect **Events**, `lastState.terminated`, previous logs, probe statuses, and recent changes. Looking only at `restartCount` misses the root cause.

## 10. OOMKilled, Eviction, and Signal 137: Do Not Conflate Them

When containers specify memory limits, the kernel and runtime enforce memory ceilings. A container exceeding its limit and killed by OOM may report:

```yaml
lastState:
  terminated:
    reason: OOMKilled
    exitCode: 137
```

Distinguish at least three distinct cases:

| Scenario | Signals / Evidence | Proper Response |
|---|---|---|
| **Container OOMKilled** | `reason: OOMKilled`, memory usage near limit, container restarts | Investigate memory leaks/spikes, caches/heaps, limits and requests |
| **Container SIGKILLed after missing grace** | Pod deletion/restart context, expired grace period, possible exit 137 | Check PID 1, signal handling, preStop, shutdown time, logs |
| **Node-pressure eviction** | Pod reports `Evicted`, Node `MemoryPressure`/`DiskPressure`, matching Events | Inspect Node health, resource usage, requests, priority, and capacity |

**Node-pressure eviction is not container OOMKilled.** When the kubelet protects a Node under resource pressure, it evicts entire Pods; controllers may recreate Pods elsewhere if capacity permits. By contrast, OOM-killing a single container restarts it **inside the same Pod** when `restartPolicy` allows.

### 10.1. Why Simply Raising Memory Limits Can Backfire

If an app leaks memory, raising limits merely postpones the next OOM kill. Raising limits past available Node capacity can also leave new Pods unschedulable. Examine heap/native memory, caches, concurrency, requests/limits, live metrics, and Node pressure.

### 10.2. Is Exit 143 Always an Alarm?

`143` commonly reflects `SIGTERM`. During rolling updates or scale-downs, exiting via SIGTERM can be **completely normal**. When a process traps TERM and calls `exit 0`, status can even be 0 despite receiving TERM.

Conversely, getting TERM due to repeated liveness failures warrants investigation. Correlate **who sent the stop request, why, and whether the Pod passed readiness/rollouts**.

## 11. Essential Diagnostic Commands

### 11.1. Inspecting Pod and Container Status

```bash
# Substitute verified namespace/pod; read-only commands.
kubectl -n <namespace> get pod <pod-name> -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get pod <pod-name> -o yaml
```

`<namespace>` and `<pod-name>` are **placeholders** to replace with real names before running.

JSONPath command checking restarts and previous termination:

```bash
kubectl -n <namespace> get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state.waiting.reason}{"\t"}{.lastState.terminated.reason}{"\t"}{.lastState.terminated.exitCode}{"\n"}{end}'
```

Column breakdown:

1. Container name.
2. Recorded restart count.
3. Current waiting reason (if waiting).
4. Previous termination reason (if available).
5. Previous exit code (if available).

If `lastState.terminated` is absent, fields print blank. That does **not** prove the kubelet never ran; the container may never have restarted or prior status may not be populated there.

### 11.2. Inspecting Terminated Container Status

For non-restarting Pods:

```bash
kubectl -n <namespace> get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\t"}{.state.terminated.message}{"\n"}{end}'
```

While a container is `Running` or `Waiting`, `state.terminated` does not exist yet. View `-o json` or `-o yaml` directly rather than guessing from empty columns.

### 11.3. Current and Previous Logs

```bash
kubectl -n <namespace> logs <pod-name> -c <container-name> --tail=100

# When container has restarted and previous logs are still retained:
kubectl -n <namespace> logs <pod-name> -c <container-name> \
  --previous --tail=100
```

`--previous` captures exceptions right before a crash, especially when current logs only show "Starting..." from the fresh run. However, previous logs may be absent or garbage-collected; use centralized logging for long-term retention.

For finished containers in `restartPolicy: Never` Pods, try regular `kubectl logs` first: that run may be the only instance, with no "previous container."

### 11.4. Events, Probes, and Nodes

```bash
kubectl -n <namespace> get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n <namespace> describe pod <pod-name>

# Find Node from NODE column of get pods -o wide, then inspect
kubectl describe node <node-name>
```

Look for `BackOff`, `Unhealthy`, `Killing`, `OOMKilling` (depending on environment/source), `FailedMount`, or `FailedScheduling`. Events expire over time, so missing Events **never prove** an incident never occurred.

### 11.5. Checking the Main Process While the Container Is Running

If the image includes a shell/`ps`:

```bash
kubectl -n <namespace> exec <pod-name> -c <container-name> -- ps

# On Linux containers with /proc:
kubectl -n <namespace> exec <pod-name> -c <container-name> \
  -- cat /proc/1/status
```

Check process name, `Pid: 1`, and related info. Distroless containers lack shells, `ps`, or `cat`. Use ephemeral debug containers or authorized Node-level inspection per runbook; **never modify production images solely to add a shell**.

`kubectl exec` requires proper RBAC and a running container. You cannot exec into an exited container to inspect PID 1 from a dead run; rely on status and logs there.

## 12. Hands-On Lab: Four Container Exit Patterns and One Probe Failure

This lab demonstrates:

1. Container **exiting 0** with `restartPolicy: Never`.
2. Container **exiting 42** with `restartPolicy: Never` and writing a termination message.
3. Container **repeatedly exiting 7** with `restartPolicy: Always`.
4. **PID 1 shell** catching SIGTERM, running a handler, and exiting deliberately.
5. Running container failing a **liveness probe**, causing the kubelet to restart it.

These are deliberate faults for a **lab cluster only**. Never induce real OOMs to study exit 137: memory pressure is unnecessary and risks impacting sibling workloads.

### 12.1. Prepare Cluster and Context

You need `kubectl`, a lab cluster allowing Namespace/Pod creation, and Node access to `busybox:1.36`. Examples use `kind` to create cluster `pid1-lab`. If using an existing lab, update contexts accordingly and **never delete shared clusters**.

```bash
# Check client and existing local clusters
kubectl version --client
kind version
kind get clusters

# Create only if no cluster named pid1-lab already exists for someone else
kind create cluster --name pid1-lab

# Verify target cluster precisely
kubectl --context kind-pid1-lab cluster-info
kubectl --context kind-pid1-lab get nodes -o wide
```

Before creating the namespace:

```bash
kubectl --context kind-pid1-lab get namespace process-lab
```

If `NotFound` and this cluster is dedicated to your lab:

```bash
kubectl --context kind-pid1-lab create namespace process-lab
```

If the namespace already exists and holds someone else's resources, stop, choose a distinct namespace name, and update manifests/commands consistently. Do not combine Namespace creation and server-side dry-run of namespaced Pods in one pass before the Namespace exists.

### 12.2. Manifest `pid1-lab.yaml`

Save on your admin workstation:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: success-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: success
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[success-demo] completed normally"
          exit 0
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: failure-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: failure
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[failure-demo] simulated bad configuration" >&2
          printf 'app_error=missing_required_setting\n' > /dev/termination-log
          exit 42
      terminationMessagePath: /dev/termination-log
      terminationMessagePolicy: File
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: crash-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: crash-loop
spec:
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[crash-demo] process started"
          sleep 3
          echo "[crash-demo] exiting with code 7"
          exit 7
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: pid1-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: pid1-signal
spec:
  restartPolicy: Never
  terminationGracePeriodSeconds: 20
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          trap 'echo "[pid1-demo] TERM received"; exit 0' TERM
          echo "[pid1-demo] shell is running as PID 1"
          while true; do
            sleep 2 &
            wait $!
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: liveness-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: liveness
spec:
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[liveness-demo] started; process stays alive"
          exec sleep 3600
      livenessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
        initialDelaySeconds: 5
        periodSeconds: 5
        failureThreshold: 2
        timeoutSeconds: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

**Why keep standalone Pods?** Without a Deployment, `Succeeded`/`Failed` states remain visible for `restartPolicy: Never`. For `crash-demo` and `liveness-demo`, restarts happen **within the same Pod**. Label `app=exit-learning` lets you list all lab resources easily.

`pid1-demo` runs a shell trapping TERM to demonstrate catching signals, while `liveness-demo` launches `sleep` via `exec`, replacing the shell so `sleep` becomes the main process.

### 12.3. Dry-Run and Apply

```bash
# Namespace process-lab already exists
kubectl --context kind-pid1-lab -n process-lab \
  apply --dry-run=server -f pid1-lab.yaml -o yaml

# Diff may exit with code 1 when changes exist
kubectl --context kind-pid1-lab -n process-lab \
  diff -f pid1-lab.yaml

# Only after verifying target and manifest
kubectl --context kind-pid1-lab -n process-lab \
  apply -f pid1-lab.yaml

kubectl --context kind-pid1-lab -n process-lab \
  get pods -l app=exit-learning -o wide
```

Because this lab intentionally fails Pods and probes, do not run `kubectl wait --for=condition=Ready` across **all** Pods as a pass check—each Pod has a distinct expected outcome.

### 12.4. Observe the Pod Exiting Successfully

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod success-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs success-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod success-demo \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.reason}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Expected: Pod phase `Succeeded`; container terminated cleanly with exit code `0`. `STATUS` may display `Completed`. Kubelet has no reason to restart with `restartPolicy: Never`.

### 12.5. Observe the Failing Pod and Termination Message

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod failure-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs failure-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod failure-demo \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}{.status.containerStatuses[0].state.terminated.message}{"\n"}'

kubectl --context kind-pid1-lab -n process-lab \
  describe pod failure-demo
```

Expected: Pod `Failed` with exit code `42`. `message` should include `app_error=missing_required_setting` read from `/dev/termination-log`. Exit code `42` is **an arbitrary lab code**, not a fixed Kubernetes error code.

**Termination messages** provide quick status diagnostics yet have strict size limits and never replace full logging systems. `File` policy reads that termination file; `FallbackToLogsOnError` offers tail-log fallback under applicable conditions. Never write secrets into termination messages.

### 12.6. Observe CrashLoopBackOff and `lastState`

In terminal 1:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod crash-demo -w
```

In terminal 2:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  describe pod crash-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs crash-demo --tail=50

# Only works once the container has restarted at least once
kubectl --context kind-pid1-lab -n process-lab \
  logs crash-demo --previous --tail=50

kubectl --context kind-pid1-lab -n process-lab \
  get pod crash-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.exitCode}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}'
```

Expected after a few retries:

- `restartCount` rises as the **container restarts**.
- `lastState.terminated.exitCode` shows `7`.
- `state.waiting.reason` shows `CrashLoopBackOff` during backoff periods.
- `metadata.uid` stays unchanged across same-Pod restarts.
- Each new container gets a new ID; previous logs remain readable via `--previous` while retained.

Stop `-w` with `Ctrl+C`; avoid leaving unused watches open.

### 12.7. Observe PID 1 and the TERM Signal

First inspect processes:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo -o wide

kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- ps

kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- cat /proc/1/status

kubectl --context kind-pid1-lab -n process-lab \
  logs pid1-demo
```

Verify `Pid: 1` is the shell process. Here the shell registers a `trap` for TERM and uses `wait` on the `sleep` child.

To test the handler **without deleting the Pod**, send TERM to PID 1 from inside the lab cluster:

```bash
# Run only on lab Pod pid1-demo; intentionally stops the main process.
kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- sh -c 'kill -TERM 1'

kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs pid1-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Expected: logs show `[pid1-demo] TERM received`, the shell runs its handler and exits 0, and the Pod transitions to `Succeeded` under `restartPolicy: Never`. `exec` may drop mid-connection as PID 1 exits; simply re-check Pod status and logs afterward.

**Experiment limitation:** this signal was **sent manually inside the container**, not via the full `kubectl delete → preStop → kubelet/runtime → grace period` sequence. It proves **PID 1's handler processes TERM**, while full graceful shutdown under deletion still requires testing request paths, readiness, and deadlines in a suitable test setup.

### 12.8. Observe Liveness Restarting a Non-Failing Process

`liveness-demo` runs `sleep 3600` and never exits on its own. Yet its probe runs:

```sh
test -f /tmp/healthy
```

Because `/tmp/healthy` is never created, liveness fails continuously. Observe:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  describe pod liveness-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod liveness-demo \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}{.status.containerStatuses[0].lastState.terminated.exitCode}{"\n"}'

kubectl --context kind-pid1-lab -n process-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Look for `Unhealthy` and `Killing` Events. Once liveness crosses its failure threshold, the kubelet stops and restarts the container. Exit codes reflect the runtime stop signal; **never deduce cause solely from 143 or 137**. Cross-checking probes, Events, and PodSpec gives solid proof.

### 12.9. Comparing Results Across the Five Pods

| Pod | restartPolicy | Stop Mechanism | Expected Outcome |
|---|---|---|---|
| `success-demo` | `Never` | Process calls `exit 0` | Phase `Succeeded`, no restarts |
| `failure-demo` | `Never` | Process calls `exit 42` | Phase `Failed`, termination message populated |
| `crash-demo` | `Always` | Process repeatedly calls `exit 7` | `restartCount` climbs, `CrashLoopBackOff` appears |
| `pid1-demo` | `Never` | PID 1 receives manual TERM, handler calls `exit 0` | Phase `Succeeded` after TERM |
| `liveness-demo` | `Always` | Kubelet kills container due to probe failures | `Unhealthy`/`Killing` and restarts |

In lab notes, never write "Kubernetes fixed the app error" for `crash-demo`. The kubelet merely keeps trying to honor the PodSpec while the script's deliberate fault remains.

### 12.10. Safe Cleanup

Run only when cluster `pid1-lab` and namespace `process-lab` were created **solely** for this exercise:

```bash
kubectl --context kind-pid1-lab cluster-info
kubectl --context kind-pid1-lab -n process-lab \
  get pods -l app=exit-learning

# Delete exact lab Pods from your manifest
kubectl --context kind-pid1-lab -n process-lab \
  delete -f pid1-lab.yaml

# Delete Namespace only if nobody else has resources in it
kubectl --context kind-pid1-lab \
  delete namespace process-lab

# Delete local cluster only if nothing inside needs preserving
kind delete cluster --name pid1-lab
```

`kubectl delete -f` removes objects listed in the file. If the file changed since apply, double-check before deleting. `kind delete cluster` destroys the **entire local cluster**, not just the lab namespace.

## 13. Evidence-Based Diagnostic Method

When a Pod misbehaves, classify **before editing**:

```mermaid
flowchart TD
    A["Pod abnormal"] --> B{"Has container ever run?"}
    B -->|No| C["Check Pending, Events, image,<br/>volumes, runtime, scheduling"]
    B -->|Yes| D{"Is container running or terminated?"}
    D -->|Running yet NotReady| E["Readiness/startup,<br/>ports, and app errors"]
    D -->|Terminated/restarting| F["state / lastState.terminated<br/>exitCode, reason, restartCount"]
    F --> G{"OOMKilled?"}
    G -->|Yes| H["Memory limit, usage,<br/>heap, and Node conditions"]
    G -->|No| I{"Unhealthy/Killing<br/>from probes?"}
    I -->|Yes| J["Liveness/startup, PID 1,<br/>graceful shutdown"]
    I -->|No| K["logs --previous,<br/>command/args, PID 1, deps"]
    H --> L["Fix config/app source<br/>and verify rollout"]
    J --> L
    K --> L
    E --> L
    C --> L
```

### 13.1. Symptom Reference Matrix

| Symptom | Evidence to Check | Inference Direction |
|---|---|---|
| Container exits immediately with `127` | Logs, command/args, image filesystem | Bad command/path or missing executable via shell |
| Container exits with `126` | Logs, execute bit, binary format | Found command cannot execute |
| `lastState.exitCode=1` with rising restarts | Previous logs, env, config, dependencies | Likely startup or app logic fault |
| Repeated exit 0 in Deployment | RestartPolicy, entrypoint, logs | Main process exited "cleanly" though service should run continuously |
| Exit 137, reason `OOMKilled` | Resources, memory metrics, Node pressure | OOM evidence; check leaks/spikes/limits |
| Exit 137 without `OOMKilled` | Pod deletion, hooks, grace, runtime Events | Never conclude OOM from 137 alone |
| Exit 143 matching rollout timing | Deployment history, deletionTimestamp, app logs | Likely valid SIGTERM shutdown |
| Exit 143 alongside `Unhealthy` | Liveness/startup probes, Events | Kubelet likely stopped container over probes |
| Pod `Running` yet `READY 0/1` | Readiness, conditions, Service endpoints | Unready does not imply process exited |
| Pod `Evicted` | Node MemoryPressure/DiskPressure, Events | Node eviction differs from container crash |
| Pod stuck `Terminating` | preStop, PID 1, kubelet/Node, finalizers, storage | Likely hung shutdown or resource cleanup |
| Main process alive yet many zombies | Process tree, PID 1, child handling | Likely missing reaping / init supervisor |
| Replacement Pod has new name/UID | OwnerReferences/ReplicaSet/Deployment | Controller spawned a new Pod, not same-Pod container restart |

### 13.2. When Should You Adjust Liveness?

Do not immediately bump `failureThreshold` on every restart. Ask:

- Does the probe accurately measure an "unrecoverable" state?
- Does the endpoint depend on external services like a database, causing brief outages to restart the whole fleet?
- Does `startupProbe` cover valid startup durations?
- Is CPU throttling or resource pressure timing out probes while the app is fine?
- Should readiness be split from liveness so traffic stops without killing recovery?

The goal is accurate measurement and minimal disruption; raising timeouts won't fix business logic bugs.

### 13.3. When Should You Fix PID 1?

If an app keeps getting `SIGKILL` at grace expiration or requests break mid-rollout:

1. Check image `ENTRYPOINT`/`CMD` and PodSpec `command`/`args`.
2. Confirm actual PID 1 via `/proc/1/status` or process inspection.
3. Verify the app's SIGTERM handler, framework shutdown, and request timeouts.
4. If using a shell wrapper, add `exec` or proper forwarding/reaping.
5. If using `preStop`, ensure the hook isn't consuming most of the grace period.
6. Test rollouts/scale-downs under load in staging, watching in-flight requests and logs before production.

Avoid "just bumping `terminationGracePeriodSeconds` to several minutes": it drags out rollouts and drains without fixing broken handlers.

## 14. Connections to Services, Scheduling, Autoscaling, and Security

### 14.1. Services and Readiness

Deleting or stopping Pods must stop receiving new requests cleanly. Kubernetes/EndpointSlices and proxies use readiness/terminating flags to adjust backends, yet updates propagate **asynchronously**. Open connections, keep-alives, and proxies still require clean handling inside the app.

PID 1 trapping TERM and exiting cleanly still won't guarantee zero downtime if:

- Only a single replica is serving.
- Readiness or endpoint convergence lags.
- The app aborts in-flight requests when closing sockets.
- External components keep routing to the stopping Pod.

Combine multiple replicas, rollout strategies, readiness, PodDisruptionBudgets, and graceful shutdown rather than relying on exit codes alone.

### 14.2. Scheduling and Node Failures

The scheduler picks a Node for a Pod; that Node's kubelet runs containers. If a **Node loses power**, no process receives SIGTERM; graceful shutdown is impossible. Controllers replace Pods per Node lifecycle and workload rules, yet in-memory state/sessions do not migrate automatically.

Pods on a `MemoryPressure` Node may be evicted; rescheduling onto another Node depends on capacity, affinity, taints, requests, and volumes. Restarting containers never cures Node-wide resource exhaustion.

### 14.3. HPA and Restart Counts

HPA adjusts replicas from configured metrics—it is **not a tool for curing CrashLoopBackOff**. Scaling up when every Pod crashes from bad config simply spawns more crashing containers. Fix root causes before raising load or scaling out.

### 14.4. RBAC and Observability

`kubectl get/describe/logs/exec` require distinct permissions. `kubectl logs` usually needs `pods/log` read access; `kubectl exec` opens execution sessions inside containers and demands stricter privileges. Therefore:

- Prefer reading status, Events, and logs before execing.
- Never grant broad `pods/exec` permissions just to debug one failure.
- Never log tokens/passwords or write them to termination messages.
- Follow runbooks and least privilege when debugging distroless images.
- Never run `kill -9 1`, `kubectl delete --force --grace-period=0`, or restart kubelet in production merely to inspect exit codes; those risk dropping requests and corrupting data.

### 14.5. Logs Can Disappear With Containers

When a Pod is deleted, local Node logs can be reclaimed; `--previous` works only while the Pod exists and previous container logs remain on disk. For important workloads, ship logs, metrics, and traces centrally so investigations survive Pod replacement.

## 15. Synthesis Scenario: API Rollout Stalls and Shows 137

Suppose Deployment `checkout-api` runs four replicas. After a release:

- Old Pods get `deletionTimestamp` and linger in termination.
- One old Pod reports `exitCode: 137`, `reason: Error`.
- New Pods run yet fail to reach readiness.
- Operators worry the cluster is out of RAM.

Analyze layer by layer:

**Step 1 — Verify changes.** Check Deployment rollout timing, Pod replacement onset, and `terminationGracePeriodSeconds`/`preStop`. Because exit 137 coincides with Pod termination, **do not conclude OOM yet**.

**Step 2 — Check memory.** Inspect `lastState.terminated.reason`, memory limits/usage, Node `MemoryPressure`, and Events. With no OOM evidence, investigate termination mechanics.

**Step 3 — Check PID 1.** Check whether the old/new image uses shell form or exec form. If shell PID 1 failed to forward SIGTERM to the JVM, the app couldn't stop cleanly and the runtime force-killed it on timeout.

**Step 4 — Check preStop and draining.** Did a hook consume most of the grace budget? Did the app stop taking new work, drain in-flight requests, and close sockets? Did Service endpoints converge?

**Step 5 — Check the new Pods.** Why are new Pods unready—database dependency, HTTP route, or startup delay? Do not tweak PID 1 on old Pods to hide readiness bugs in new Pods.

**Step 6 — Fix cleanly.** For shell wrappers, update the Dockerfile/entrypoint to use `exec` or forwarding and verify graceful shutdown; for readiness bugs, fix the probe/app independently. Validate via canary/staging before rolling to production.

Takeaway: **exit codes are clues, never the final verdict**. Know who sent the signal, how PID 1 reacted, and what controllers are doing.

## 16. Self-Check and Analytical Exercises

### 16.1. Core Review Questions

1. How does `Pod.status.phase` differ from the `STATUS` column printed by `kubectl get pods`? Why isn't `CrashLoopBackOff` a Pod phase?
2. After a container restarts, why is the prior exit code usually in `lastState.terminated` instead of `state.terminated`?
3. Does `restartCount=5` mean five new Pods were created? Which UID/`ownerReferences` fields should you check?
4. Why is exit code `137` **insufficient** to prove a container hit OOM?
5. Which signal is `143` commonly associated with? When is it a sign of normal shutdown?
6. Is exit 0 always healthy for a long-running Deployment HTTP server?
7. Why can a shell running as PID 1 prevent an application from receiving SIGTERM?
8. How does PID 1's zombie-reaping responsibility differ from handling SIGTERM?
9. How does `exec java -jar app.jar` inside a shell script change the process tree?
10. Does `terminationGracePeriodSeconds` start before or after `preStop`? Why can a slow hook cause forced termination?
11. Does a failing readiness probe automatically restart a container? How do liveness and startup differ?
12. How do `OOMKilled` and Node-pressure eviction differ?
13. Why doesn't `kubectl exec ... -- exit 1` prove the main process exited 1?
14. Can you use `kubectl exec` on a dead container to inspect PID 1 from the previous run? What evidence should you inspect instead?
15. Which fields inside `containerStatuses` pinpoint termination cause and timing?

### 16.2. Exit Code Analysis Exercise

| Observed Data | Evidence-Based Conclusion | Next Investigation |
|---|---|---|
| `state.terminated.exitCode=0`, Pod `Succeeded`, `restartPolicy=Never` | Process exited successfully per convention | Should this be a finite Job? |
| `lastState.terminated.exitCode=7`, restarts climbing | Process exited 7 in an earlier run | Previous logs, app error codes, command/args |
| `exitCode=137, reason=OOMKilled` | Runtime/kubelet recorded an OOM kill | Memory usage/limits, heap/native memory, Node pressure |
| `exitCode=137, reason=Error`, Pod deleting | Cannot conclude OOM from code alone | Grace period, PID 1, preStop, Events |
| `exitCode=143` during scale-down | Likely SIGTERM during planned shutdown | Controller actions, app shutdown logs |
| `restartCount` climbs, Events show `Unhealthy` | Probe likely triggering restarts | Liveness/startup config, timeouts, dependencies |
| `Pod=Evicted`, Node has `DiskPressure` | Node-level pressure; differs from normal app exit | Node storage, eviction events, quotas and capacity |
| `Pod Running, READY 0/1`, `restartCount=0` | Container alive yet unready | Readiness, Service endpoints, app health |

### 16.3. Dockerfile Design Exercise

You receive:

```dockerfile
FROM eclipse-temurin:21-jre
COPY app.jar /app/app.jar
ENTRYPOINT java -jar /app/app.jar
```

Rewrite `ENTRYPOINT` in exec form and explain:

- Which process becomes PID 1 by design?
- What happens when the container runtime requests a stop?
- What does the Java app still need to shut down gracefully?
- If a config-prep script is needed, where does `exec` go?

**Hint:** `ENTRYPOINT ["java", "-jar", "/app/app.jar"]`, paired with app signal/graceful shutdown handling tested during rollouts.

### 16.4. Lab Extension Exercises

In the lab cluster you created:

1. Record `crash-demo`'s `metadata.uid` and check again after `restartCount` rises. Does UID change?
2. Compare `failure-demo`'s `state.terminated.exitCode` against `crash-demo`'s `lastState.terminated.exitCode`.
3. Explain why `liveness-demo` restarted even though `sleep` never exited on its own.
4. Read `/proc/1/status` inside `pid1-demo` before sending TERM.
5. Send TERM to PID 1 in `pid1-demo`, inspect logs, and note code 0 from the handler. Since the handler explicitly called `exit 0`, did it have to return 143?
6. Explain why this lab **avoids** intentionally triggering OOMs or force-deleting Pods with `--grace-period=0` on shared clusters.

## 17. Summary

When a Kubernetes container terminates, **reading the right fields at the right layer** comes first: Pod phase is not `kubectl`'s `STATUS` column, `state.terminated` differs from `lastState.terminated`, and `restartCount` counts container restarts rather than new Pods. Combine `exitCode`, `reason`, `message`, `startedAt`, `finishedAt`, Events, and logs to reconstruct root causes.

For Linux containers, **PID 1** plays a central role: the main process must receive/handle stop signals and reap child processes properly. Exec form in Dockerfiles or `exec` in entrypoint scripts lets the runtime deliver SIGTERM straight to the target process; supervisors require careful forwarding, reaping, and timeouts. Kubernetes honors the grace period before force-stopping unresponsive processes.

Finally, **137 does not automatically mean OOM, 143 does not automatically mean failure, and exit 0 does not automatically mean a healthy service**. Inspect `OOMKilled`, probe Events, PID 1, Node status, rollout triggers, and app behavior before deciding to restart, adjust limits, or roll back. Mastering exit codes and process lifecycles enables safe, evidence-based Kubernetes operations aligned with desired state.
