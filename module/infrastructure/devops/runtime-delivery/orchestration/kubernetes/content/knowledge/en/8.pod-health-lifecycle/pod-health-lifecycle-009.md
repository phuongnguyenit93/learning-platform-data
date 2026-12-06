# Handling SIGTERM, Termination Timing, and terminationGracePeriodSeconds

Suppose an API is processing a payment request that takes 10 seconds. Right then, you roll out a new version via a Deployment. Kubernetes needs to stop the old-version Pod to make room for the new Pod. If the process stops immediately, the in-flight request can abort mid-way, connections drop, and the task fails to record its outcome. If the Pod waits forever, the rollout can never complete.

**Graceful shutdown** solves that trade-off: the application receives notice of impending termination, stops accepting new work, finishes or hands off active work, releases resources, and exits within the allowed window. In Kubernetes on Linux, the standard mechanism is sending **`SIGTERM`** before force-killing with **`SIGKILL`** when the timeout expires.

This lesson belongs to the **Health and Lifecycle** chapter, connecting Pod/Container mechanics to Deployment rollouts, Service networking, scheduling, storage, monitoring, and workload operations under **desired state**. The focus is understanding precisely **who sends the signal, when, how much time remains, and what the application must do**.

After this lesson, you will be able to:

- Explain the differences among `SIGTERM`, `SIGKILL`, exit codes, and Pod `Terminating` status.
- Describe the Pod termination flow: deletion request, endpoint removal from new traffic, `preStop`, stop signal, grace period expiration, and forced termination.
- Read and size `terminationGracePeriodSeconds` according to request latency, hooks, and cleanup time.
- Design a SIGTERM handler to drain requests, close connections, and hand off work without data loss.
- Practice observing signals using a BusyBox Pod, comparing logs before and after Pod deletion.
- Distinguish application shutdown bugs from kubelet, readiness, endpoint propagation, rollout, or node disconnect issues.

## 1. What Are SIGTERM and SIGKILL?

On Linux operating systems, a **signal** notifies a process of an event. Two signals matter when Kubernetes terminates a container:

| Signal | Common Value on Linux | Meaning | Can the Process Handle It? |
| --- | --- | --- | --- |
| `SIGTERM` | 15 | Requests controlled process termination | **Yes**: the app can register a handler, clean up, and exit cleanly |
| `SIGKILL` | 9 | OS forces immediate process termination | **No**: cannot be caught, ignored, or delayed by a signal handler |

For example, upon receiving `SIGTERM`, an application may execute in order:

1. Mark itself as **shutting down**.
2. Stop accepting new requests or tasks.
3. Wait for in-flight requests to finish within a bounded timeout.
4. Flush buffers, commit/roll back transactions appropriately, close connection pools, and release resources.
5. Exit with an appropriate status before being force-killed.

Kubernetes **does not know which business tasks have finished**. The kubelet sends signals and waits; actual graceful shutdown logic must be implemented by the application or its runtime.

### 1.1. Which Process Receives the Signal?

Normally the container runtime sends the stop signal to the **container's main process**, usually **PID 1 inside the container's PID namespace**. How you write your entrypoint therefore matters greatly:

~~~dockerfile
# Exec form: the application is the main process
ENTRYPOINT ["/app/server"]
~~~

With shell form:

~~~dockerfile
# Verify whether the shell forwards signals
ENTRYPOINT /app/server
~~~

If a shell stands as PID 1 and launches the app as a child process without forwarding signals, the app may **never receive SIGTERM directly**. When a shell wrapper is needed solely to prepare environment setup, typically use `exec`:

~~~sh
#!/bin/sh
set -e
# Prepare environment variables or config if needed.
exec /app/server
~~~

`exec` replaces the shell process with the application so the app becomes PID 1 and receives signals directly. If a wrapper must run custom shutdown steps, implement signal trapping/forwarding and `wait` properly while managing child processes. On Linux, PID 1 also has special default signal-handling rules compared to normal processes, so **never** assume an app without an explicit handler will always exit as expected.

**Scope:** descriptions here assume Linux containers and standard signal flows. Images may override the stop signal via `STOPSIGNAL`, and some Kubernetes versions support configurable stop signals via lifecycle settings. Check your image, runtime, and cluster version if relying on a specific signal. Windows containers use different termination mechanics and should not be assumed to follow POSIX signal rules verbatim.

### 1.2. SIGTERM vs. Crashes and OOM

Containers can exit for many reasons:

| Phenomenon | What May Be Happening? | What to Verify |
| --- | --- | --- |
| Pod deleted with grace period | Kubelet asks container to stop via stop signal | `deletionTimestamp`, Events, app logs |
| App crashes on its own | Process exits with error exit code | Logs, `lastState.terminated`, stack traces |
| Memory exceeds limit | Container may be OOM killed | Reason `OOMKilled`, usage/limits, Events |
| Grace period expires | Runtime may force-kill process with SIGKILL | TERM/KILL timing, grace cap, interrupted cleanup logs |
| Container restarted in Pod | Kubelet recreates container instance per restart policy | Pod UID stays same, `restartCount` increments |

Exit code **143** commonly reflects the `128 + SIGTERM (15)` convention when a process is terminated by TERM without choosing another exit code; **137** commonly relates to SIGKILL (9), though it can also appear on OOM. Numbers alone are **clues**, insufficient to confirm root cause without `Reason`, Events, and logs.

An app that catches SIGTERM and exits with code `0` can be a **completely valid successful shutdown**; returning 143 is not required.

## 2. What Happens When Kubernetes Terminates a Pod?

Pods managed by a Deployment/ReplicaSet can be terminated during rollouts, scale-downs, node drains, or manual deletions. During normal termination, actions **occur roughly concurrently with no shared clock guaranteeing instantaneous updates across all components**.

### 2.1. Normal Termination Flow Diagram

~~~mermaid
flowchart TD
    A["Pod delete request / controller replacement"] --> B["API records deletionTimestamp and grace period"]
    B --> C["EndpointSlice/controller updates endpoint state"]
    B --> D["Kubelet begins Pod termination on node"]
    D --> E{"Container has preStop<br/>and grace > 0?"}
    E -->|Yes| F["Execute preStop hook"]
    E -->|No| G["Runtime sends stop signal, usually SIGTERM"]
    F --> G
    G --> H{"Process exits before deadline?"}
    H -->|Yes| I["Stop container, clean up Pod"]
    H -->|No| J["Timeout expired → SIGKILL"]
    J --> I
    C --> K["Endpoint generally excluded from new connections"]
~~~

Main sequence in practice:

1. **API server records Pod deletion.** The Pod receives `metadata.deletionTimestamp` and a corresponding grace period. `kubectl get pods` usually displays `Terminating`, though this is **not a distinct Pod phase value** in the API.
2. **Pod endpoints begin updating.** If the Pod backs a Service, EndpointSlice typically marks the endpoint terminating and `ready: false` to stop new traffic along standard routes. Updates and dataplane propagation are not instantaneous.
3. **Node kubelet starts local shutdown.** The grace countdown applies here; if a container defines `preStop` and grace > 0, the hook executes before the stop signal.
4. **Kubelet instructs runtime to send stop signal** (commonly SIGTERM). The application gets its window for controlled shutdown.
5. **Kubelet waits up to the limit.** If the process has not exited, the runtime force-kills it when grace expires. Pod resources are then cleaned up.

Tasks like endpoint updates and node-side shutdown run across different components. **There is no guarantee** every load balancer, DNS cache, ingress controller, or persistent client sees endpoint removal before SIGTERM arrives.

### 2.2. What Happens to Services and EndpointSlices?

When a Pod terminates:

- EndpointSlice may mark the endpoint with `terminating: true` and `ready: false`. In some scenarios, `serving` continues reflecting whether the draining endpoint can still serve.
- Standard Service routes stop selecting terminating endpoints for new connections per dataplane policy.
- **Already-established** connections, keep-alives, long HTTP requests, WebSocket/gRPC streams, or external load balancers may keep sending traffic briefly.
- Service endpoint removal **does not** automatically finish in-flight requests inside the app; the app still needs signal handling to close listeners, connections, and workers orderly.

Therefore distinguish two concepts:

**Stopping new connection routing** belongs to readiness, EndpointSlices, Services, and proxies/load balancers. **Finishing accepted work** belongs to application shutdown logic. Reliable systems coordinate both.

### 2.3. Pod Terminating Does Not Mean the Container Is Dead

After running `kubectl delete pod`, the Pod may display `Terminating` for several seconds. Meanwhile, the container **may still be running and processing requests**. If finalizers exist, the node disconnects, or cleanup stalls, the API Pod object can persist even longer than the app's shutdown window.

When investigating, separate:

1. **Has the Pod API object been marked for deletion?**
2. **Did the kubelet receive and process the termination request?**
3. **Did the process receive the signal and exit?**
4. **Is the object or resource held by a finalizer or cleanup step?**

Never try to answer all four from the `STATUS` column alone.

## 3. terminationGracePeriodSeconds: The Pod's Time Budget

`terminationGracePeriodSeconds` lives in **`Pod.spec`**, specifying how long containers get to terminate gracefully during Pod shutdown. It takes a non-negative integer in seconds; **the default is 30 seconds** if omitted.

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-app
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      image: example.invalid/company/app:1.0
~~~

This is an **illustrative example** because `example.invalid` is not a real image. Note that `terminationGracePeriodSeconds: 45` sits **at the Pod level**, not under individual containers.

### 3.1. One Shared Budget, Not One Timer Per Container

For Pods with multiple regular containers, the kubelet enforces the **Pod-wide** deadline. Never calculate `45s for container A + 45s for container B` expecting 90 seconds. Stop ordering across standard containers is also not guaranteed; if dependency ordering is needed, design a coordination protocol or use native sidecar support appropriate to your cluster version.

**`preStop` consumes time from the same grace period budget.** The timer starts when kubelet initiates termination, **before** running the hook. Do not treat `preStop` as free time followed by a separate 30-second countdown after SIGTERM.

### 3.2. Budgeting by Application Needs

Suppose an app needs:

- ~**4 seconds** for proxies/load balancers to update routes and a brief `preStop` pause.
- Up to **12 seconds** to finish active normal requests.
- Up to **5 seconds** to flush and close resources.
- **5 seconds of margin** for latency and jitter.

An illustrative budget:

\[
G \ge T_{\text{preStop}} + T_{\text{drain}} + T_{\text{cleanup}} + T_{\text{margin}}
\]

\[
G \ge 4 + 12 + 5 + 5 = 26\ \text{seconds}
\]

Choosing `terminationGracePeriodSeconds: 30` fits these assumptions. However, this is a **budgeting model**, not a universal guarantee. If 2-minute requests, long-lived streams, or unbounded background jobs exist, design timeouts/handoffs and measure real runs before setting grace periods.

### 3.3. Zero Value and Force Deletion

With a grace period of 0, Kubernetes grants no normal cleanup window; `preStop` may be skipped and termination can be forceful. A particularly dangerous operational command is:

~~~bash
# SYNTAX ILLUSTRATION ONLY - do not use on live workloads just to delete faster
kubectl delete pod POD_NAME --grace-period=0 --force
~~~

Force deletion can remove the Pod object from the API **before confirming the process stopped on the node**. If the node is unreachable, the old workload process or writes may keep running for a time. For stateful apps or shared volumes, skipping grace risks data corruption or split-brain dual instances.

Use force deletion only when consequences are fully understood, per incident runbook, after assessing data safety. Never use it as a routine fix for slow-terminating Pods.

### 3.4. Does Kubernetes Always Grant the Exact Number of Seconds?

Do not treat the grace value as a "millisecond-exact timing contract." Runtime, kubelet, scheduler, networking, node shutdown, and API state all affect observed timing. If `preStop` is still running when grace expires, the kubelet may grant a small extension in some implementations; **never depend on that extension for safe shutdown**.

Grace period governs the **node termination window**—it does not guarantee:

- The API object vanishes in exactly that many seconds if finalizers or node errors exist.
- All external proxies stop sending traffic before the app exits.
- Data is committed or replicated successfully.
- A replacement Pod immediately becomes Ready or lands on another node.

## 4. preStop Hook: What to Do Before Sending SIGTERM?

`lifecycle.preStop` is an optional hook executed **before the stop signal** during container termination when grace > 0. Handlers can use `exec` or another mechanism supported by your Kubernetes version.

Illustrative example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: web
      image: example.invalid/company/web:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 4"]
~~~

This is a **configuration snippet**, not a full deployment manifest. `sleep 4` uses ~4 seconds of the **30-second** grace budget before kubelet sends the stop signal to the main process. It **does not replace** a SIGTERM handler and does not guarantee every proxy converged within 4 seconds.

### 4.1. When Is preStop Useful?

- Calling an **internal drain** mechanism when an app needs prep work prior to receiving the signal.
- Reducing overlap between endpoint removal and the app closing its listener immediately.
- Performing mandatory cleanup impossible inside the app's own handler, knowing hook limits.

However, if the app already handles SIGTERM properly and traffic routing coordinates cleanly, **`preStop` is not strictly required**. Unmeasured long `sleep` hooks slow rollouts/scale-downs and steal time from request draining.

### 4.2. How preStop Differs From an App SIGTERM Handler

| Criterion | preStop Hook | In-App SIGTERM Handler |
| --- | --- | --- |
| Configuration site | `lifecycle.preStop` in Pod manifest | Main process code or runtime |
| Timing | Normally before stop signal is sent | When process receives the signal |
| How it runs | Kubelet invokes hook (e.g., `exec` command in container) | Main process catches signal and executes logic |
| Purpose | Prep/draining or controlled pause | Stop new work, finish active work, close resources |
| Budget | Consumes grace period | Uses **remaining time** left after hook |
| Limiting cases | Skipped if grace=0, node unreachable, or container cannot exec | Fails to run if process misses signal or already crashed/killed |

**`preStop` is not guaranteed to run exactly once across every failure mode.** If a hook mutates external state, make it idempotent and resilient to duplicate or partial execution.

### 4.3. Hooks Cannot Fix an App That Does Not Know How to Stop

If `preStop` merely runs `sleep 10` while the app keeps accepting and starting long requests right up until SIGTERM, requests may still be cut off when grace expires. Hook and application must agree on **draining** state.

A sound coordination pattern looks like:

1. App or controller sets "draining" state.
2. Readiness stops allowing the backend for new requests; endpoints update and propagate.
3. App stops accepting new work and waits for accepted work.
4. App closes resources and exits before the deadline.

Exact ordering across readiness/endpoints, preStop, and SIGTERM is not globally synchronized across all proxies, so clients also need sensible timeouts, bounded retries, and idempotency for critical operations.

## 5. Designing Graceful Shutdown for an HTTP API

A web API usually exposes at least two health concepts:

- **Liveness:** whether the process is healthy enough to keep running or needs restarting.
- **Readiness:** whether the process **should receive additional new requests right now**.

When SIGTERM arrives, the app should switch internal state to **draining**, make readiness return **unready** (e.g., HTTP 503), and stop accepting new work. Only then should it wait for active requests to finish within budget.

Note that Kubernetes actively updates endpoint state while a Pod is terminating; updating in-app readiness remains helpful for internal logic, non-standard access paths, and observability. It does not eliminate proxy propagation lag or already-open connections.

### 5.1. In-Flight Request Diagram

~~~text
Before termination:
  Client → Service → Pod A (ready)
                     Pod A accepts request R1 (8-second processing)

Kubernetes initiates Pod A termination:
  Pod A/endpoint enters terminating, readiness stops new traffic
  preStop hook runs if present; then process receives SIGTERM
  Pod A stops taking new requests, works to complete R1
  Pod A closes connections and exits before grace expires

If R1 isn't done when grace expires:
  Runtime may SIGKILL → R1 risks interruption
~~~

Apps using long polling, streams, WebSockets, gRPC, or multi-minute jobs need tailored strategies: signaling clients to reconnect, closing streams cleanly per protocol, checkpointing, or handing off work. Never assume grace periods can wait indefinitely for every job.

### 5.2. HTTP Server Pseudocode

~~~text
draining = false

GET /readyz:
    if draining: return 503
    else: return 200

On SIGTERM:
    draining = true
    stop accepting new connections and tasks
    wait for active requests up to T_drain
    flush/commit/rollback per data policy
    close workers, queue consumers, connection pools
    exit before terminationGracePeriodSeconds expires
~~~

This is a **processing pattern**, not copy-paste code. Each framework provides its own shutdown API—Go's `http.Server.Shutdown`, JVM/Spring graceful shutdown, Node.js `server.close`, or ASGI lifecycle hooks. Use your framework's idiomatic mechanism, avoid busy-wait loops, and never leave signal handlers hanging indefinitely.

### 5.3. Go Example: Catching Signals and Draining HTTP

This example shows a minimal Go server using `http.Server.Shutdown`. Running it requires a Go environment and `main.go`; building/running app binaries is separate from the Kubernetes lab below.

~~~go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    var draining atomic.Bool
    mux := http.NewServeMux()

    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if draining.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready"))
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Simulate an in-flight request.
        select {
        case <-time.After(8 * time.Second):
            _, _ = w.Write([]byte("done"))
        case <-r.Context().Done():
            log.Printf("request canceled: %v", r.Context().Err())
        }
    })

    server := &http.Server{Addr: ":8080", Handler: mux}
    signals := make(chan os.Signal, 1)
    signal.Notify(signals, syscall.SIGTERM, syscall.SIGINT)
    shutdownDone := make(chan struct{})

    go func() {
        <-signals
        log.Println("shutdown signal received")
        draining.Store(true)

        ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("graceful shutdown incomplete: %v", err)
            _ = server.Close()
        }
        close(shutdownDone)
    }()

    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }

    // Wait for shutdown goroutine to finish before main exits.
    if draining.Load() {
        <-shutdownDone
    }
    log.Println("process exited")
}
~~~

Key highlights:

1. `signal.Notify` listens for `SIGTERM` and `SIGINT`. Shutdown runs off the HTTP handler goroutine.
2. `draining.Store(true)` makes `/readyz` return 503 if any check hits it.
3. `server.Shutdown` stops accepting new connections and waits for active HTTP connections until context timeout.
4. `shutdownDone` keeps `main` **from exiting early** as soon as `ListenAndServe` returns `http.ErrServerClosed`.
5. The app's 20-second deadline must be **shorter than the time remaining** after `preStop` inside the Pod grace period, with headroom.

This covers standard HTTP connections only. Hijacked connections, WebSockets, special streams, and background tasks need extra handling; `Shutdown` does not automatically stop queue consumers or guarantee transaction commits. In payment systems, request retries must pair with idempotency keys and proper transaction state tracking.

## 6. Hands-On Practice: Observing SIGTERM With a Test Pod

To avoid external app dependencies, this lab uses `busybox:1.36` with a shell as the main process. The shell registers a `trap` for SIGTERM, logs, waits 8 seconds simulating cleanup, and exits. `preStop` pauses another 4 seconds. Total expected time is ~**12 seconds**, below `terminationGracePeriodSeconds: 20`.

### 6.1. Prepare and Verify Scope

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace shutdown-lab
~~~

The last command may return `NotFound`; that is expected if no test namespace exists yet. Proceed only when context points to a cluster **you are authorized to test on** and the namespace does not belong to someone else:

~~~bash
kubectl create namespace shutdown-lab
kubectl auth can-i create pods -n shutdown-lab
kubectl auth can-i delete pods -n shutdown-lab
kubectl auth can-i create pods/exec -n shutdown-lab
~~~

If lacking RBAC permissions, use your assigned test namespace and substitute its name in commands. Never escalate privileges or delete populated namespaces just to run a lab.

### 6.2. Manifest With SIGTERM Handler and preStop

Create `sigterm-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sigterm-demo
  labels:
    app: sigterm-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 20
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "$(date -u +%FT%TZ) START pid=$$"
          touch /tmp/ready

          terminate() {
            rm -f /tmp/ready
            echo "$(date -u +%FT%TZ) SIGTERM received; cleanup begins"
            sleep 8
            echo "$(date -u +%FT%TZ) cleanup finished; exiting 0"
            exit 0
          }

          trap 'terminate' TERM
          while true; do
            sleep 1 &
            wait $!
          done
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 4"]
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /tmp/ready"]
        periodSeconds: 2
        failureThreshold: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Explanation:

| Setting | Meaning |
| --- | --- |
| `restartPolicy: Always` | If the container exits while the Pod should stay running, kubelet may restart the container. When the **Pod is being deleted**, restartPolicy does not keep a terminating Pod alive forever. |
| `terminationGracePeriodSeconds: 20` | Both hook and SIGTERM handling must complete within the Pod grace budget. |
| `trap 'terminate' TERM` | Shell traps SIGTERM, logs, and runs simulated cleanup. |
| `sleep 8` in handler | Simulated in-flight work/cleanup time, **not** a production shutdown pattern. |
| `preStop ... sleep 4` | Kubelet waits ~4 seconds before sending the stop signal, using the same grace budget. |
| `readinessProbe` | Checks `/tmp/ready` created by the app; once the handler starts, it deletes this file to signal unready. |

The shell in this lab registers its own trap, so it handles the signal even as PID 1. Commands inside `args` run in `/bin/sh` **inside the BusyBox image**; external `kubectl` commands run from Unix shells or PowerShell.

### 6.3. Deploy and Wait for Pod Readiness

~~~bash
kubectl -n shutdown-lab apply -f sigterm-demo.yaml
kubectl -n shutdown-lab wait --for=condition=Ready pod/sigterm-demo --timeout=120s
kubectl -n shutdown-lab get pod sigterm-demo -o wide
kubectl -n shutdown-lab logs pod/sigterm-demo -c worker
~~~

Expect Pod `Running` and `Ready 1/1`, with logs showing `START pid=1` or the shell's main PID. If `Pending` or `ImagePullBackOff`, fix scheduling/registry issues before testing termination; without a running container, you cannot test SIGTERM.

### 6.4. Open Two Terminals to Observe

**Terminal A**: start streaming logs **before deleting the Pod**:

~~~bash
kubectl -n shutdown-lab logs -f pod/sigterm-demo -c worker --timestamps
~~~

**Terminal B**: record the Pod UID and status, then request deletion:

~~~bash
kubectl -n shutdown-lab get pod sigterm-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n shutdown-lab delete pod sigterm-demo --wait=false
kubectl -n shutdown-lab get pod sigterm-demo -w
~~~

`--wait=false` returns prompt control immediately after submitting the delete request so you can watch transitions. It does **not** trigger force deletion. `get -w` may report `NotFound` if the Pod finishes deleting before watching begins; that is not a lab failure. Press `Ctrl+C` to stop watching when done.

In Terminal A logs, logically you will see:

~~~text
... START pid=1
... SIGTERM received; cleanup begins
... cleanup finished; exiting 0
~~~

Because `preStop` waits ~4 seconds, `SIGTERM received` typically appears **several seconds after the delete request**, not instantaneously. Then the handler waits ~8 seconds and exits. Exact timing varies with kubelet, runtime, clocks, and observation lag.

**PASS:** logs confirm SIGTERM arrival and cleanup completion; the Pod vanishes afterward without `--force`. If the Pod disappears too quickly and `logs -f` disconnects before printing the last lines, do not assume the handler failed to run; centralized logging or repeating in the lab namespace may be needed to capture them.

### 6.5. Supplement Logs With Events and Status

While the Pod still exists at inspection time:

~~~bash
kubectl -n shutdown-lab describe pod sigterm-demo
kubectl -n shutdown-lab get pod sigterm-demo -o yaml
kubectl -n shutdown-lab get events --sort-by=.lastTimestamp
~~~

Look for `metadata.deletionTimestamp` and `metadata.deletionGracePeriodSeconds` while terminating, plus Events about stopping/killing containers. Once the object is removed, `describe` and `get pod` return `NotFound`; that is normal.

Never rely solely on Events, as event retention is limited and emission/collection does not guarantee capturing every step. Combine app logs, metrics, Pod conditions, and kubelet status.

### 6.6. Optional Comparison With Container Restart

To distinguish **kubelet restarting a container within a Pod** from **Pod deletion**, recreate the Pod after the lab finishes:

~~~bash
kubectl -n shutdown-lab apply -f sigterm-demo.yaml
kubectl -n shutdown-lab wait --for=condition=Ready pod/sigterm-demo --timeout=120s
kubectl -n shutdown-lab get pod sigterm-demo -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Then, **only on this lab Pod**, send SIGTERM to PID 1 from inside the container:

~~~bash
kubectl -n shutdown-lab exec pod/sigterm-demo -c worker -- kill -TERM 1
~~~

This is **not** a Pod deletion request and **does not invoke `preStop`**. The shell runs its handler and exits after ~8 seconds; because `restartPolicy: Always` and the Pod is still desired, the kubelet typically restarts the container. Compare:

~~~bash
kubectl -n shutdown-lab get pod sigterm-demo
kubectl -n shutdown-lab describe pod sigterm-demo
kubectl -n shutdown-lab logs pod/sigterm-demo -c worker --previous
~~~

Expected: the Pod **keeps its UID**, while the container's `restartCount` can increment and previous logs remain readable unless pruned by the runtime. The `exec` command may exit with a disconnect error because the main container process stopped; that is expected here.

**Key distinction:** restarting a container does not delete the Pod, whereas `kubectl delete pod` initiates **Pod-wide termination**; if managed by a Deployment, the controller creates a **new** Pod to maintain desired replicas.

## 7. Integrating With Deployments and Rolling Updates

In real systems, Pods are usually managed by a Deployment. Updating an image gradually creates new-version Pods and terminates old Pods per rollout strategy. **Per-Pod graceful termination** works alongside **readiness/Services** and remaining serving replicas to minimize disruption.

Illustrative Deployment manifest snippet assuming an app image exposing `/readyz` and `/healthz` with a SIGTERM handler:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: payment-api
  template:
    metadata:
      labels:
        app: payment-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: api
          image: example.invalid/company/payment-api:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
~~~

Do not apply this verbatim: `example.invalid` does not exist and your app may not implement those endpoints. Notably, the container must include `/bin/sh` to use `preStop.exec` as shown; distroless images may lack a shell.

### 7.1. Relationship Between Rollouts and Shutdown

- `replicas: 3` requests maintaining three app replicas.
- `maxSurge: 1` allows creating up to one extra Pod above desired replicas during a rollout.
- `maxUnavailable: 0` instructs not reducing available Pods below desired count per rollout strategy, when conditions permit. This **does not promise** zero service disruption from unforeseen faults.
- New Pods must pass readiness probes before counting as available serving capacity under rollout rules.
- Terminating old Pods receive up to `terminationGracePeriodSeconds` to finish active work.
- **Terminating** Pods can temporarily keep consuming CPU/memory during rollouts alongside active replicas. Ensure node capacity headroom.

### 7.2. Monitoring Rollouts

~~~bash
kubectl -n NAMESPACE rollout status deployment/payment-api
kubectl -n NAMESPACE get deployment payment-api
kubectl -n NAMESPACE get pods -l app=payment-api -o wide
kubectl -n NAMESPACE describe deployment payment-api
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
~~~

These are **syntax templates**: replace `NAMESPACE` and workload names with real resources. Never run `rollout restart` or swap images in production merely to observe termination without an approved change plan.

If a rollout stalls, check both sides:

1. Have **new** Pods been scheduled, pulled images, cleared startup/readiness, and become available?
2. Are **old** Pods stuck in `preStop`, SIGTERM handlers, volume unmounts, or finalizers?

Do not assume every slow rollout is caused by a long `terminationGracePeriodSeconds`. Insufficient capacity for `maxSurge`, failing readiness, image pull errors, or admission policies can also block rollouts.

### 7.3. Does PodDisruptionBudget Solve Every Pod Deletion?

**PodDisruptionBudget (PDB)** restricts certain **voluntary disruptions** sent through the Eviction API, such as orderly node drains. However, PDB **does not block direct Pod deletions, prevent sudden node failures**, or replace Deployment rollout strategies.

Each mechanism owns a distinct layer:

| Mechanism | Goal |
| --- | --- |
| `terminationGracePeriodSeconds` | Gives each Pod time for controlled termination |
| SIGTERM handler | App stops work and closes resources cleanly |
| Readiness + EndpointSlice | Limits selecting unready/terminating Pods as new backends |
| RollingUpdate `maxSurge` / `maxUnavailable` | Controls new/old Pod counts during Deployment updates |
| PDB | Protects healthy Pod counts against voluntary Eviction API disruptions |
| HPA | Adjusts replica counts from metrics; does not guarantee clean shutdown |

## 8. Multi-Container Pods, Sidecars, and Shutdown Ordering

For Pods with **multiple regular app containers**, never assume the kubelet sends SIGTERM sequentially from container A to container B. Each container must handle its own termination and avoid hard-depending on another container staying alive throughout the entire grace period.

Example Pod layout:

~~~text
Pod
├── app: serves HTTP
└── helper: collects or ships auxiliary data
~~~

If `app` needs `helper` running to flush telemetry, stopping `helper` prematurely causes errors. Use proper coordination designs—such as network handoffs, external queues, or **native sidecar containers** where supported by your Kubernetes version.

### 8.1. Native Sidecars Have Dedicated Rules

With native sidecars declared as **init containers with `restartPolicy: Always`** on supported versions, the kubelet keeps sidecars alive while main app containers terminate, then stops sidecars in reverse declaration order. This prevents helpers from exiting before the app finishes flushing.

Still:

- The entire Pod shares **one common grace period budget**.
- If the main app or hooks consume nearly the whole budget, sidecars may be left with inadequate cleanup time.
- Do not assume these ordering rules apply to **two regular containers** merely because one is named "sidecar".
- Verify actual support and behavior on your target Kubernetes version.

### 8.2. Queue Workers: Stop Fetching New Work Before Exiting

For queue consumers, graceful shutdown goes beyond HTTP requests. Typical order:

1. Catch SIGTERM and enter **draining** state.
2. Stop polling or pulling new messages.
3. Finish current work and record checkpoints/acks **at the right time**.
4. If unable to finish in time, return work for safe retry or handoff per queue semantics.
5. Close connections and exit before the deadline.

**Never ack before business results are durably saved** if doing so risks losing tasks. Conversely, finishing a message without acking before Pod death causes redelivery. Therefore pair graceful shutdown with idempotency or deduplication rather than relying solely on longer grace periods.

### 8.3. Stateful Workloads and Volumes

A Pod using a PVC may need to flush data on exit; however, **a PVC does not automatically make shutdown a consistent transaction**. Databases need WAL/checkpointing, replication, fencing, leader election, and proper failover procedures. If a node loses power abruptly, SIGTERM is never sent, so durability guarantees must rest on fault-tolerant architecture rather than signal handlers alone.

## 9. Scenarios Where You Cannot Rely on SIGTERM

| Scenario | Why Different From Normal Shutdown? | Architectural Mitigation |
| --- | --- | --- |
| Node power loss or kernel panic | Kubelet/runtime has no chance to send signals | Replication, idempotency, durable storage, recovery, backups |
| Container OOM killed | Process may receive SIGKILL without draining | Measure memory, size requests/limits, lower footprint, handle retries |
| Pod force-deleted | Insufficient graceful shutdown budget; API object may vanish before process stops | Use only when data/risk impacts are understood |
| App misses SIGTERM | PID 1 or shell wrapper fails to forward, or process hung | Fix entrypoint and handlers; verify via lab |
| `preStop` fails or skipped | Missing command, no shell in image, unresponsive node, or grace=0 | Check Events/kubelet logs, inspect image and hook config |
| Grace period too short | In-flight requests still running when kubelet force-kills | Measure latency, enforce timeouts/handoffs, size grace reasonably |
| Proxies still send late requests | Endpoint propagation, keep-alive, or ingress/LB config | Drain in app, manage keep-alive, client retries and timeouts |

Key principle: **graceful shutdown mitigates disruption during planned terminations**, yet cannot alone prevent data loss across every failure mode such as sudden node crashes, OOM kills, or unexpected disconnects.

## 10. Troubleshooting Slow-Terminating Pods or Dropped Requests

When a Pod sticks in `Terminating` or active requests drop during rollouts, start from observed evidence:

~~~bash
kubectl -n NAMESPACE get pod POD_NAME -o wide
kubectl -n NAMESPACE describe pod POD_NAME
kubectl -n NAMESPACE get pod POD_NAME -o yaml
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
~~~

Substitute verified `NAMESPACE` and `POD_NAME` values. Once a Pod is gone, Pod-read commands return `NotFound`; rely on centralized logs/metrics and rollout history instead.

### 10.1. Symptom and Cause Matrix

| Symptom | Diagnostic Question | Next Check |
| --- | --- | --- |
| Pod stays `Terminating` longer than expected | Finalizers present? Node reachable? Kubelet cleaning containers/volumes? | `metadata.deletionTimestamp`, `metadata.finalizers`, Node Conditions, Events |
| App logs show no SIGTERM received | What is PID 1? Does shell forward signals? Is hook blocking TERM? | Dockerfile/entrypoint, `kubectl exec ... ps` if allowed, preStop duration, logs |
| `preStop` runs too long | Does hook have its own deadline, or consume nearly all grace? | Manifest, kubelet Events, log timestamps |
| SIGTERM received yet cleanup-finished log missing | Processing exceeded grace or app hung? | Timestamped logs, request latency, shutdown timeout |
| Exit code 137 | OOMKilled or post-grace SIGKILL? | `lastState.terminated.reason`, memory metrics, Events |
| Slow rollout despite old Pods exiting fast | New Pods not Ready/Available? Lacking surge capacity? | `rollout status`, describe Deployment/Pod, scheduler Events |
| Clients see 502/503 during rollout | Traffic propagation lag, app closed listeners too early, too few healthy backends? | EndpointSlice, ingress/LB logs, readiness, request tracing |
| Deleting Pod spawns a new Pod | Owned by Deployment/ReplicaSet? | OwnerReferences, `get rs`, `get deployment` |
| Old Pod gone yet storage unready for new Pod | Volume attach/detach or topology conflict? | PVC/PV, Events, CSI, old/new nodes |

### 10.2. API Fields Worth Checking

~~~bash
kubectl -n NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.deletionGracePeriodSeconds}{"\n"}'
kubectl -n NAMESPACE get pod POD_NAME -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'
kubectl -n NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

- `spec.terminationGracePeriodSeconds` is the Pod lifecycle setting; if empty because unset, default is usually 30 seconds.
- `metadata.deletionTimestamp` shows a deletion request was recorded in the API.
- `metadata.deletionGracePeriodSeconds` can reflect the grace period requested at deletion.
- `metadata.finalizers` can explain why an API object lingers after other steps finish.

Interpret missing or unreadable values against actual resource state and RBAC permissions. Never manually strip `finalizers` without confirming the owning controller and cleanup consequences.

### 10.3. Checking Services and Endpoints on Connection Drops

~~~bash
kubectl -n NAMESPACE get service SERVICE_NAME
kubectl -n NAMESPACE get endpointslices -l kubernetes.io/service-name=SERVICE_NAME
kubectl -n NAMESPACE get pods -l app=APP_LABEL -o wide
~~~

Match Pod labels against Service selectors; inspect ready/terminating endpoints and ingress/load balancer logs if present. When a Pod terminates, endpoints may flip `ready: false` while existing connections still need time to finish.

Reading `kubectl logs` only on **new** Pods misses logs from deleted old Pods. Include Pod UID, version, node, trace ID, and timestamps in centralized logs to trace cutover windows.

### 10.4. Common Mistakes in Readiness/Liveness Design

- Readiness returning 200 right up until process exit: proxies may continue picking the backend too long on some paths.
- Liveness treating "draining" as "dead": causes kubelet to restart a container actively trying to finish requests. Liveness checks **restart-worthy hangs**, while readiness governs new request intake.
- `preStop` sleeping longer than the budget: leaves the app insufficient time to catch TERM and clean up.
- Stopping the HTTP server while **background jobs** continue running: tasks get aborted mid-way when the process exits.
- Closing listeners without handling keep-alive, WebSockets, consumers, or active transactions.

## 11. Applied Exercises

1. **Signal distinction:** why does SIGTERM give an app a chance to clean up while SIGKILL does not? With incomplete exit logs, can you conclude for sure the Pod hit OOM?
2. **Budgeting:** a Pod has `terminationGracePeriodSeconds: 25`, `preStop` takes 8 seconds, longest request is 12 seconds, cleanup takes 7 seconds. In a simple sequential model, what total time is needed? Is 25 seconds safe?
3. **Timeline:** describe when EndpointSlice can mark `ready: false` relative to when kubelet runs `preStop`. Why can a client on an existing connection still send requests?
4. **PID 1:** a container runs through a shell wrapper without `exec` and without forwarding signals. Why might the app's SIGTERM handler never fire?
5. **Lab:** run `sigterm-demo.yaml`, record deletion time, `SIGTERM received` log time, and `cleanup finished` time. Which components account for gaps between those timestamps?
6. **Restart vs. Pod delete:** how do running `kill -TERM 1` via `kubectl exec` in the lab container and `kubectl delete pod` differ regarding `preStop`, Pod UID, and `restartCount`?
7. **Rollout:** a Deployment has `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. If the cluster lacks capacity to schedule a fourth Pod, how is the rollout affected?
8. **Sidecars:** why can't you always rely on stop ordering between two regular containers? What do native sidecars help with, and what limits remain?
9. **Queues:** if a consumer receives SIGTERM mid-message, why doesn't simply raising the grace period fully eliminate duplicate/requeued messages after crashes?
10. **Stuck Terminating:** list at least four data sources to check before considering `--force --grace-period=0`.

### Reference Answers

- **Q1:** SIGTERM can be caught and handled; SIGKILL cannot. Exit code 137 can stem from post-grace kill or OOM—verify `Reason` and Events.
- **Q2:** `8 + 12 + 7 = 27 seconds` before margin; 25 seconds is insufficient in that sequential model.
- **Q3:** API/EndpointSlice and kubelet operate asynchronously; load balancers/caches and open connections can continue sending traffic.
- **Q4:** Signals hit PID 1 (the shell); child apps won't receive them unless forwarded.
- **Q5:** Hook duration, signal dispatch delay, cleanup handler, kubelet/runtime work, and observation lag.
- **Q6:** In-container TERM is a process event that may restart the container per policy; deleting the Pod runs `preStop` and ends the entire Pod. Pod UID persists on restart.
- **Q7:** Lack of room for surge Pods leaves the new Pod `Pending`, stalling/slowing the rollout even though old Pods are healthy.
- **Q8:** Regular containers lack guaranteed shutdown order; native sidecars keep helpers alive until the app exits, yet still share the Pod's grace budget.
- **Q9:** Proper checkpointing/acking, idempotency, and retry/handoff are needed when abrupt crashes skip SIGTERM.
- **Q10:** `deletionTimestamp`, finalizers, node/kubelet health, Events, app/preStop logs, volumes/CSI, and controller state.

## 12. Checklist Before Taking Graceful Shutdown to Production

| Check | Expected Evidence |
| --- | --- |
| App receives stop signal properly | Logs or metrics confirm SIGTERM reaches the main process |
| PID 1 and entrypoint are clean | No wrapper swallowing signals, or wrapper forwards properly |
| Readiness reflects draining state | Endpoints leave new traffic path; verified via Service/EndpointSlice and LB |
| Grace period matches measurements | Backed by latency distribution, timeouts, hook duration, cleanup, and margin |
| `preStop` does not exhaust budget | Hook has clear max runtime, works in image, never hangs |
| In-flight requests have exit policy | Finish cleanly, fail controlled, or retry safely |
| Background jobs/queues hand off cleanly | Stop polling, checkpoint/ack accurately, handle duplicates |
| Multi-container Pods coordinate properly | Do not assume stop order; sidecar support verified against version |
| Rollouts preserve serving capacity | Adequate readiness, replicas, maxSurge/maxUnavailable, node capacity |
| Monitoring and tracing are complete | Logs capture TERM arrival, completion, exit reason, request errors, trace IDs |
| Non-SIGTERM failures handled | OOM, node crashes, network loss, and force deletion handled architecturally |
| Incident runbook exists | Never force-delete before assessing finalizers, storage, and consistency |

**A high-value test:** run a rolling update under controlled load in staging; measure request error rate, shutdown duration, ready endpoints, and available Pods. Also test long requests, slow clients, WebSockets/streams, or queue consumers if applicable. Seeing SIGTERM logged in a BusyBox lab Pod **is not enough** to certify zero disruption for real business systems.

## 13. Cleaning Up the Lab

If `sigterm-demo` still exists in your test namespace after the exercises:

~~~bash
kubectl -n shutdown-lab get pods
kubectl -n shutdown-lab delete pod sigterm-demo --ignore-not-found
~~~

Once certain `shutdown-lab` was **created by you and holds only lab resources**, you may delete it:

~~~bash
kubectl -n shutdown-lab get all
kubectl -n shutdown-lab get pvc
kubectl delete namespace shutdown-lab
~~~

`kubectl get all` does not list every resource type, so verify ownership and data before deleting a namespace. Never run this cleanup on shared namespaces; notably, deleting a namespace containing PVCs can trigger deletion of underlying physical volumes per storage reclaim policy.

## Key Takeaways

When Kubernetes terminates a Pod gracefully, **the API marks the Pod for deletion, endpoints drain from Service routing, the kubelet runs `preStop` (if configured), and then requests process termination—typically via SIGTERM**. Applications must stop taking new work, finish or hand off active tasks, and close resources. `terminationGracePeriodSeconds` is a **Pod-wide shared budget**, commonly **30 seconds** by default; `preStop` consumes part of that budget. If it expires, the runtime can send **`SIGKILL`**, so size grace periods from real latency measurements, timeouts, and retry tolerance. Readiness, EndpointSlices, rolling updates, PDBs, and SIGTERM handlers solve different layers of the problem; no single mechanism alone prevents lost requests or data during abrupt node crashes, OOMs, or network failures.
