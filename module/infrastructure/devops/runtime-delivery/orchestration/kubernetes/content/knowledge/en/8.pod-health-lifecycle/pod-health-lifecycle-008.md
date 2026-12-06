# Lifecycle Hooks and Guarantee Limits of postStart and preStop

## Learning Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners explore Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and **safe operation** principles.

Within the **Health and Lifecycle** chapter, this lesson explains the two container-level lifecycle hooks: `postStart` and `preStop`. These let the kubelet invoke an action when a container starts or prepares to stop. They are useful for coordinating with applications, yet they are **not a startup, shutdown, or data-synchronization protocol with absolute guarantees**.

After this lesson, you will be able to:

- Distinguish `postStart` and `preStop` from `startupProbe`, `readinessProbe`, and `livenessProbe`.
- Describe the relative ordering between starting the main process, running hooks, sending the stop signal, and `terminationGracePeriodSeconds` expiration.
- Explain why hooks must be **idempotent**, time-bounded, and fault-tolerant.
- Write manifests illustrating hooks, observe rollouts/termination, and inspect status with `kubectl`.
- Choose safer shutdown coordination strategies for apps handling in-flight connections, queues, transactions, or critical data.

> **Practice scope:** Commands modifying Deployments run only in a **lab cluster** namespace. Exact behavior depends on Kubernetes version, runtime, image, app response speed, and cluster state. Examples do not replace testing graceful shutdown in production-like environments.

## 1. Where Do Hooks Fit in the Pod and Container Lifecycle?

Kubernetes operates on a **desired state** model: controllers create Pods matching `spec`; the scheduler picks nodes; the kubelet on each node works with the container runtime to run containers; controllers and kubelets update `status`. When a Pod is replaced during a rollout, scale-down, or deletion, the kubelet must also orchestrate container termination.

Lifecycle hooks are configured **per container** under `spec.containers[].lifecycle`, and may also apply to corresponding container types supported by the API. Each container has its own hooks, process, probes, and outcomes; there is no single mandatory Pod-wide `postStart`/`preStop` hook.

```yaml
spec:
  containers:
    - name: application
      image: nginx:1.27-alpine
      lifecycle:
        postStart:
          exec:
            command: ["/bin/sh", "-c", "echo started > /tmp/poststart-marker"]
        preStop:
          exec:
            command: ["/bin/sh", "-c", "echo terminating > /tmp/prestop-marker"]
```

This YAML snippet only illustrates field placement inside a Pod spec—it is **not a complete manifest**. The kubelet invokes hooks tied to container lifecycle events. The command itself performs **application/image-level work** and carries no special meaning to Kubernetes.

### 1.1. Easily Confused Components

| Mechanism | When Does It Run? | Primary Purpose | What Must Not Be Assumed |
| --- | --- | --- | --- |
| `postStart` | After runtime creates/starts the container | Execute an action at container start | Not guaranteed to run **before** ENTRYPOINT or mean the app is ready |
| `preStop` | When kubelet prepares to stop a container **during controlled termination** | Notify app of impending stop, assist draining | Not guaranteed to run when container exits on its own, node loses power, or force-killed |
| `startupProbe` | During startup phase, if declared | Confirm container started enough for other probes to run | Does not run setup tasks on the app's behalf |
| `readinessProbe` | While container is running | Determine whether Pod should be treated as ready for traffic | Does not terminate a container over a readiness failure |
| `livenessProbe` | While container is running, per config | Detect containers needing a restart | Does not directly control Service traffic routing |
| Standard `initContainers` | Before app containers, sequentially | Prepare prerequisites **before** the app runs | Not a short hook that auto-reruns on every app container restart |

**Assign responsibilities properly:** If you must create a file, fetch config, or complete mandatory setup *before* the main process runs, consider an `initContainer` or the app's own startup logic. To control when endpoints receive traffic, use `readinessProbe` and appropriate routing mechanics. Hooks are only one part of the plan.

## 2. postStart: Called at Launch, Not Guaranteed Before ENTRYPOINT

`postStart` is invoked by the kubelet immediately after a container is created. However, **Kubernetes does not guarantee the hook executes before the container's ENTRYPOINT**. The main process and the hook can start nearly concurrently:

```mermaid
flowchart TD
    A["Runtime starts container"] --> B["ENTRYPOINT starts running"]
    A --> C["Kubelet invokes postStart"]
    B --> D["App initializes itself"]
    C --> E{"postStart succeeded?"}
    E -- "Yes" --> F["Container continues lifecycle"]
    E -- "No" --> G["Kubelet handles hook failure and terminates container"]
    D --> H["Probes check health/readiness per config"]
    F --> H
```

The diagram splits into two branches from container launch to emphasize **there is no guaranteed ordering** between ENTRYPOINT and `postStart`. Having the kubelet wait for the hook in its startup tracking does not mean the main process inside the container hasn't already begun running.

### 2.1. Appropriate Use Cases

- Writing a small diagnostic marker or calling an internal endpoint designed to receive startup events.
- Performing an auxiliary task that is **safe to re-run** and not relied upon by the app as its sole prerequisite to work correctly.
- Triggering short-lived integrations with clear retry and error handling.

### 2.2. Common Misuse

Suppose ENTRYPOINT reads `/config/ready.flag` immediately at launch while `postStart` creates that file. Because `postStart` is not guaranteed to beat ENTRYPOINT, the app can crash or run with missing config.

**Better design:** Use an init container to populate a shared volume before the app starts, or have the entrypoint itself wait/check with bounds. When readiness reflects post-startup state, use `startupProbe`/`readinessProbe` to track progress accurately. Do not use `postStart` as a "hidden init container".

### 2.3. When postStart Fails

If a `postStart` hook fails (missing command, non-zero exit code, or failing HTTP request), the kubelet records the hook failure and **terminates the container** per lifecycle rules. The container/Pod may restart depending on Pod `restartPolicy` and owning controllers.

For example, a hook invoking `/bin/sh` in a minimal image **without a shell** will fail even if the main app runs fine. `kubectl get pods` may show rising restart counts; inspect Events and container details rather than looking only at ENTRYPOINT logs.

## 3. preStop: A Chance to Act Before Runtime Sends the Stop Signal

When the kubelet initiates **controlled termination** of a container, `preStop` is invoked if configured and grace budget remains. In the standard flow:

1. Pod deletion is requested or a controller begins terminating the Pod; the Kubernetes API records deletion intent, typically via `metadata.deletionTimestamp`.
2. The kubelet starts the shutdown countdown using the `terminationGracePeriodSeconds` budget.
3. The kubelet runs the container's `preStop` hook, if configured and applicable. Normally the hook must **finish** before the stop signal is sent to the main process.
4. The runtime sends the stop signal to the container's main process, commonly `SIGTERM` per image/runtime settings.
5. The application closes listeners, stops accepting new work, finishes or hands off in-flight work, and exits.
6. If the container has not exited when the grace period expires, the runtime/kubelet may **force-kill** the process, typically with `SIGKILL`.

### 3.1. The Grace Period Starts **Before** preStop Runs

This point is critical: time spent in `preStop` **counts against the Pod's same `terminationGracePeriodSeconds` budget**. Kubernetes does not grant a fresh grace period after the hook finishes.

```text
Example terminationGracePeriodSeconds: 30

T=0s         Termination begins; grace period countdown starts
T=0..8s      preStop runs, sets draining marker, pauses briefly for traffic reduction
T≈8s         Once hook finishes, runtime sends stop signal
T=8..30s     Application has ~22s left for shutdown steps
T≈30s        If still running, kubelet/runtime may force-kill
```

Timestamps `8s`/`30s` are illustrative, **not strict guarantees**. The kubelet may allow a brief extension in some implementations if `preStop` is still running when grace expires, yet **never design around relying on an extension**.

If `preStop` runs `sleep 25` against a `20s` grace period, the app gets almost zero time to handle `SIGTERM`. An overly long "safety sleep" hook can actually make shutdown **less safe**.

### 3.2. preStop Is Not Guaranteed to Run in Every Scenario

Cases to distinguish:

| Scenario | What to Expect? | Limitations |
| --- | --- | --- |
| `kubectl delete pod` with positive grace period and healthy kubelet | Kubelet usually runs `preStop` before stopping container | Node network issues, timeouts, script bugs, and hung processes still affect it |
| Deployment scale-down or rolling update | Old Pod enters termination; `preStop` can run | Does not guarantee networking has stopped sending connections to the Pod |
| Controlled Pod eviction | Kubelet can run termination within granted time | Actual grace time may be capped by eviction policy |
| Container exits on its own | `preStop` is not a "post-app-exit" callback | Do not rely on the hook to record completion of a Job |
| Node power loss, kernel panic, runtime crash, or hard kill | Hook may never have a chance to run | Cannot rely on hook to preserve sole copies of data |
| Force deletion or `grace-period=0` | Insufficient time to wait for hook completion | Object may vanish from API before node process stops |

**Design rule:** `preStop` is a **best-effort shutdown coordination hook during normal termination**, not a transaction commit, guaranteed callback, or substitute for durable storage/logs.

## 4. How Do Hooks Execute?

Common lifecycle handlers are `exec` and `httpGet`. Some Kubernetes versions also support an API-level `sleep` handler; check cluster version/features before using it. For broad compatibility across clusters, this lesson focuses on `exec`.

### 4.1. exec: Running a Command Inside the Container

```yaml
lifecycle:
  postStart:
    exec:
      command:
        - /bin/sh
        - -c
        - echo "container started" > /tmp/started
  preStop:
    exec:
      command:
        - /bin/sh
        - -c
        - echo "draining" > /tmp/draining; sleep 5
```

`exec` commands run **inside the container environment**, subject to binaries present in the image, UID/GID, mounted filesystems, permissions, and remaining container resources. Do not assume `bash`, `curl`, or even `/bin/sh` exist in distroless images.

Because hooks run while containers are starting or stopping, commands making network calls, reading Secrets, or writing volumes can fail right when the system is in flux. Avoid mandatory external network calls to unreliable services, unbounded wait loops, and heavy workloads.

### 4.2. httpGet: Kubelet Calls an HTTP Endpoint

```yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: 8080
      scheme: HTTP
```

When configured this way, the kubelet issues an HTTP request to the specified endpoint in the appropriate network context. The app must expose that endpoint and return a status kubelet treats as successful. If the app isn't listening, the port is wrong, the endpoint errors, or the network fails, the hook fails.

`httpGet` in a **lifecycle hook** differs from `httpGet` in a **`readinessProbe`**:

- A hook **requests an action** at a lifecycle transition.
- A probe **evaluates state** repeatedly on a schedule.

For instance, `/internal/drain` may switch the app to reject new work, while `/ready` only reports whether the app is ready for traffic. Define and secure these endpoints carefully.

### 4.3. Actions You Should Never Put in Hooks

- Updating a database "exactly once" without an idempotency key.
- Acknowledging queue messages before processing results are durably persisted.
- Calling external APIs without timeouts, blocking indefinitely.
- Modifying RBAC, nodes, or cluster resources as "cleanup" when a container stops.
- Writing unique data only to `emptyDir` or container writable layers assuming it survives Pod deletion.

Hooks should be **small, bounded, safe to repeat, and observable on failure**.

## 5. Guarantee Limits to Understand Before Using Hooks

### 5.1. No Exactly-Once Guarantee

Kubernetes aims to trigger lifecycle hooks on matching transitions, yet never assume "one event = one execution". In rare cases like a kubelet restart mid-hook, a hook may execute **more than once**. When a container is recreated, `postStart` also runs again for the new instance.

Therefore, actions like `postStart` "register session" or `preStop` "close session" must tolerate duplicate execution. Use idempotency keys, upserts, durable state, or business-level deduplication instead of treating each hook call as a unique transaction.

### 5.2. No Execution Guarantee Across All Failure Modes

During node loss, sudden OOM kills, runtime crashes, or force deletions, the kubelet may never run hooks. System-wise, **never make `preStop` the sole place flushing critical data**. Applications must checkpoint/commit/ack properly at their own protocol layer and tolerate unclean restarts.

### 5.3. No Guarantee of Finishing Before the Deadline

A slow `preStop` eats into the app's `SIGTERM` window, as shown in section 3.1. Once the grace period expires, the container can be force-killed even if the hook or app has not finished. For `postStart`, hook failures can terminate the container, creating restart loops that stall rollouts.

### 5.4. No Guarantee That Traffic Has Fully Drained

Terminating Pods are normally updated in EndpointSlices so endpoints are no longer treated as ready for normal traffic. Still:

- EndpointSlice, kube-proxy/dataplane, gateway/Ingress, and client updates **are asynchronous, not instantaneous**.
- Existing TCP/HTTP keep-alive connections can continue sending or receiving requests.
- Clients may cache DNS, hold connections open, or connect directly to Pod IPs.
- External controllers, proxies, and load balancers have their own drain timers.

Thus, `sleep` inside `preStop` can provide a brief buffer while network components converge, yet **does not prove** zero requests remain in flight. Apps need strategies to stop taking new work, finish accepted requests, combine client retries, and test under realistic rollout traffic.

### 5.5. No Ordering Guarantee Across Arbitrary App Containers

For two regular containers in one Pod, each with its own `preStop`, **there is no general sequential stop order** implied by position in the `containers` array. If the main app depends on a sidecar proxy/log collector, design shutdown coordination carefully; on clusters supporting **native sidecars** (`initContainers[]` with `restartPolicy: Always`), Kubernetes provides specific sidecar shutdown ordering, though that still does not replace app-level durability guarantees.

## 6. Coordinating With Readiness, Services, Deployments, and SIGTERM

Safe shutdown usually requires multiple layers cooperating, each handling its part:

```mermaid
flowchart TD
    A["Deployment rollout / scale down / Pod delete request"] --> B["Pod gets deletionTimestamp; grace period starts"]
    B --> C["EndpointSlice reflects terminating/not-ready; dataplane updates asynchronously"]
    B --> D["Kubelet invokes preStop if possible"]
    D --> E["App marks draining or waits briefly within budget"]
    E --> F["preStop finishes; runtime sends SIGTERM"]
    F --> G{"Did app exit cleanly?"}
    G -- "Yes" --> H["Container stops; Pod reclaimed"]
    G -- "No, grace expired" --> I["Runtime may force-kill container"]
```

### 6.1. Do Not Substitute preStop for SIGTERM Handling

The application itself should handle stop signals according to business needs:

1. Mark **stop accepting new work**, ensuring readiness reflects the new state where appropriate.
2. Stop accepting new connections or polling new messages from queues.
3. Finish in-flight requests/messages, checkpoint or commit within a bounded timeout.
4. Flush volatile state without relying on hooks as the sole durability guarantee.
5. Exit with an appropriate code so controllers can observe termination cleanly.

If the main process fails to forward or handle `SIGTERM` (e.g., a shell wrapper not using `exec`), shutdown may end in `SIGKILL`. That is an entrypoint/signal-handling issue **that a `preStop` hook alone cannot cure**.

### 6.2. Active Readiness Helps Stop Incoming Requests

Apps can maintain a `draining` flag: upon receiving a drain request or `SIGTERM`, the readiness endpoint returns "not ready" and the app stops taking new work. Kubernetes and proxies take time to propagate this state. Do not turn the readiness endpoint into a mutating action; let a hook hit `/drain` while `/ready` stays **read-only**.

**Limitation:** Terminating Pods also trigger dedicated endpoint state updates; flipping readiness False is only one signal, not an instant contract blocking all clients. Design clients with appropriate retries, idempotency, and timeouts for interrupted connections.

### 6.3. Deployment Settings Support Availability, Yet Do Not Solve Everything

`strategy.rollingUpdate.maxSurge` and `maxUnavailable` control how many replicas roll concurrently. `minReadySeconds` requires Pods to remain stably Ready for a period before counting as Available. `PodDisruptionBudget` limits voluntary disruptions via the Eviction API, yet **does not block all direct Pod deletes, rollouts, node failures, or force deletions**.

A successful rollout only shows the controller met its update rules; keep monitoring error rates, in-flight requests, and connection behavior to verify **zero/minimal downtime**. These settings complement safe termination—they do not replace it.

## 7. Hands-On Lab: postStart Marker and Bounded preStop Drain

This experiment deploys a simple **two-replica NGINX Deployment**, an `emptyDir` volume recording hook timestamps, and a readiness probe checking both the HTTP endpoint and the draining marker.

### 7.1. Create Namespace and Manifest

Create `lifecycle-hooks-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hook-demo
  labels:
    app: hook-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: hook-demo
  template:
    metadata:
      labels:
        app: hook-demo
    spec:
      terminationGracePeriodSeconds: 30
      volumes:
        - name: lifecycle-state
          emptyDir: {}
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: lifecycle-state
              mountPath: /hooks
          lifecycle:
            postStart:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - date -u > /hooks/poststart-at.txt
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - date -u > /hooks/prestop-at.txt; touch /hooks/draining; sleep 8
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test ! -f /hooks/draining && wget -q -O /dev/null http://127.0.0.1:80/
            periodSeconds: 2
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

**Manifest design notes:**

- `postStart` writes a timestamp only for observation; the app does not require that file to start, avoiding a broken startup dependency.
- `preStop` creates `/hooks/draining` and sleeps **8 seconds** before returning. This is an *illustrative buffer*, not a complete production draining strategy.
- Readiness fails if `draining` exists, while also checking that NGINX responds over HTTP. Once `preStop` creates the marker, readiness can turn False if the kubelet still runs a check cycle in time.
- The **30-second** grace period covers both the hook and NGINX shutdown. In real systems, choose these numbers after measuring request durations, network propagation, and shutdown time.
- `emptyDir` is only for observing while the Pod is alive; once the Pod is deleted, those markers are **not durable data**.

Apply on the lab cluster:

```bash
kubectl create namespace lifecycle-lab
kubectl apply -n lifecycle-lab -f lifecycle-hooks-demo.yaml
kubectl rollout status deployment/hook-demo \
  -n lifecycle-lab --timeout=180s

kubectl get deployment,replicaset,pods -n lifecycle-lab -o wide
kubectl get pods -n lifecycle-lab -l app=hook-demo --show-labels
```

If `2/2` Ready replicas do not come up, check `kubectl describe pod`, `FailedScheduling`/image pull events, probes, and write permissions on `/hooks`. Do not start shutdown experiments while startup errors remain unresolved.

### 7.2. Observe postStart

Pick a running Pod name and inspect the marker written when `postStart` ran:

```bash
kubectl get pods -n lifecycle-lab -l app=hook-demo
kubectl exec -n lifecycle-lab POD_NAME -c web -- \
  cat /hooks/poststart-at.txt

kubectl describe pod POD_NAME -n lifecycle-lab
```

Replace `POD_NAME` with an actual name from the output. The file proves the hook ran **during this startup**, not its ordering relative to ENTRYPOINT or that hooks run in every failure mode.

### 7.3. Observe preStop During a Rolling Restart

Open **Terminal A** to watch Pod changes:

```bash
kubectl get pods -n lifecycle-lab -l app=hook-demo \
  -w -o wide
```

In **Terminal B**, run:

```bash
kubectl rollout restart deployment/hook-demo -n lifecycle-lab
kubectl rollout status deployment/hook-demo \
  -n lifecycle-lab --timeout=180s
kubectl get events -n lifecycle-lab \
  --sort-by=.metadata.creationTimestamp
```

During rollout, old Pods enter Terminating and new Pods spawn per rollout policy. With the hook active, you can see a brief pause before old Pods vanish. Within a narrow window while an old container is still running and `kubectl exec` is allowed, you might inspect `/hooks/prestop-at.txt` and `/hooks/draining`, though **timing is not guaranteed** since the Pod is terminating.

Notes:

- `kubectl get pods -w` shows API status transitions, not necessarily every internal kubelet step on its own line.
- An old Pod can remain Terminating after its replacement becomes Ready; that is not necessarily a rollout error.
- Stop watching with **Ctrl+C**. Do not run `--force --grace-period=0` to "speed up the demo," as that bypasses controlled shutdown.

### 7.4. Clean Up Resources

```bash
kubectl delete -n lifecycle-lab -f lifecycle-hooks-demo.yaml
kubectl delete namespace lifecycle-lab
```

**Delete the namespace only if you created it solely for this lab** and confirmed no data to retain exists inside. Deleting a namespace deletes all namespaced resources within it; in production, deleting Deployments/namespaces must go through controlled change processes.

## 8. Bad Examples and How to Fix Them

### 8.1. postStart Creating a Mandatory File Read Immediately by the App

```yaml
# Broken idea: app may read /shared/config.json before hook creates it
containers:
  - name: app
    image: example.invalid/app:demo
    lifecycle:
      postStart:
        exec:
          command: ["/bin/sh", "-c", "generate-config > /shared/config.json"]
```

This is an **illustrative YAML snippet, not a runnable manifest**. Because hooks are not guaranteed to execute before ENTRYPOINT, move file generation into an **init container** or the app's own startup sequence. If sourced from ConfigMap/Secret/CSI, configure mounts and readiness checks properly.

### 8.2. preStop Sleeping Longer Than the Grace Period

```yaml
spec:
  terminationGracePeriodSeconds: 15
  containers:
    - name: app
      image: nginx:1.27-alpine
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 30"]
```

This hook can exhaust the 15-second budget, leaving the app virtually zero time to handle `SIGTERM`. Fix by **shortening hook duration**, building app-level draining, and sizing grace periods from measurements—not by setting infinite waits.

### 8.3. preStop Depending Solely on Calling Another Service Over HTTP

If a hook calls an external API that is currently degraded, the hook may fail or hang right as the cluster shuts down the Pod. In production, prefer local state updates, strict timeouts, and data/application-layer retries. Never place critical commit confirmations on an unguaranteed network call.

### 8.4. preStop Killing the App Immediately, Then Sleeping

Running `kill -TERM 1; sleep 10` inside `preStop` can terminate the main process before the kubelet sends its own signal, causing shutdown to behave unexpectedly. Sending early signals requires deep knowledge of runtime/entrypoint semantics, exit events, and races between hook and kubelet; in most cases, let **the app expose a drain endpoint** or let the kubelet send TERM normally instead of arbitrarily killing PID 1.

## 9. Troubleshooting Lifecycle Hook Failures

First identify whether the container is failing at **startup**, **readiness**, or **termination**:

```bash
kubectl get pods -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --tail=100
```

Note that **stdout/stderr from `exec` lifecycle hooks do not necessarily appear in `kubectl logs`** of the main app process. Check kubelet Events, dedicated markers/logs, and observability tools for hook output. Never assume a hook did not run just because it isn't in main container logs.

| Symptom | Causes to Check | Investigation Direction |
| --- | --- | --- |
| Pod restarts repeatedly right after creation | `postStart` command error, write permissions, HTTP error, or timeout | `kubectl describe pod`, Events, shell/command presence in image, restart count |
| Pod Running yet not Ready | Broken readiness probe or app still initializing | Probe, port/path, logs, and container status; do not blame postStart for everything |
| Pod stuck in `Terminating` | Long `preStop`, app ignores TERM, slow volume/network/runtime cleanup | `deletionTimestamp`, grace period, Events, kubelet logs and processes if permitted |
| Pod killed before flushing completes | Grace too short or hook consumed budget, node disconnected | Recalculate time budget, signal handling, durable storage mechanisms |
| Request errors during rolling update | Endpoints haven't converged, connection reuse, app closed sockets too early | Readiness/draining, client retries, Ingress/LB, request latency, rollout strategy |
| Hook worked once then evidence vanished | Pod was replaced, `emptyDir` destroyed, or status/Events expired | Observe while Pod lives; ship logs/metrics externally |
| `preStop` `httpGet` fails | Wrong port, path, no listener, or network issue | Check app endpoints, readiness, and HTTP hook config |
| Hook runs repeatedly | Restarts/retries/kubelet re-processing event | Make idempotent; correlate container ID, restartCount, and events |

### 9.1. Inspecting Relevant Fields in Pod YAML

```bash
# Hook config and grace period
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'

kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.lifecycle}{"\n"}{end}'

# Container status and restart count
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\n"}{end}'

# Has Pod deletion been requested?
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
```

Once a Pod is removed from the API, `get pod` will return `NotFound`. Investigating historical terminations requires centralized logs, events, metrics, audit logs, or telemetry collected beforehand.

### 9.2. Why Hook Failures Are Not Kubernetes Scheduler Errors

The scheduler only assigns a Pod to a node. Hooks are invoked by the **kubelet** on that node after container creation or during termination. If `spec.nodeName` is already set and the Pod reports `FailedPostStartHook`/`FailedPreStopHook` (exact event names depend on version), focus on **kubelet, runtime, image, hook command, and app**, rather than trying to tweak `nodeAffinity`.

Conversely, if the Pod has no node and sits `Pending` due to `FailedScheduling`, hooks have never had a chance to run. Resolve resource requests, taints/tolerations, affinity, topology, or capacity first.

## 10. Design and Safe Operating Principles

1. **Add hooks only for clear needs.** Essential startup/shutdown behavior should live in the app/entrypoint/worker protocol, not entirely in hooks.
2. **Never rely on postStart vs. ENTRYPOINT ordering.** Use init containers or app-side checks for mandatory pre-start setup.
3. **Bound preStop duration.** Budget the hook, propagation lag, and app shutdown inside `terminationGracePeriodSeconds`; validate on real systems.
4. **Handle SIGTERM in the main process.** Stop taking new work, finish in-flight work, persist durable state, and exit cleanly.
5. **Design for idempotency.** Hooks may be skipped or run multiple times; side-effecting operations must tolerate repeats and recover safely.
6. **Coordinate readiness and dataplane.** Drain traffic via draining state while accounting for gateways, client keep-alives, endpoint propagation, and retries.
7. **Follow least privilege.** Never grant cluster-admin, hostPath, or unnecessary Secrets just so hooks work.
8. **Observe hook failures independently.** Monitor Events/kubelet and dedicated metrics/logs; do not rely solely on `kubectl logs`.
9. **Test failure modes.** Beyond normal rollouts, test terminating long requests, failing hooks, container restarts, node disruptions, and client retries.
10. **Keep durable state outside hooks.** Never place sole transaction commits, queue ACKs, or data backups inside `preStop`.

## 11. Self-Check Questions

1. Why does creating a file in `postStart` not guarantee ENTRYPOINT will see it before running?
2. Does a container passing `startupProbe` mean the Pod is `Ready=True`?
3. If a Pod has `terminationGracePeriodSeconds: 30` and `preStop` takes 20 seconds, roughly how long does the app have to handle SIGTERM?
4. Why shouldn't `preStop` be used as the sole place to commit transactions or ACK queue messages?
5. In a Pod with two regular containers each defining `preStop`, does Kubernetes guarantee the second container's hook always runs after the first?
6. Why can a Terminating Pod still receive requests over existing connections?
7. What happens if `postStart` runs `/bin/sh` in a distroless image lacking a shell?
8. How does `httpGet` in `preStop` differ from `httpGet` in `readinessProbe`?
9. Why must you check `kubectl describe pod`/Events in addition to `kubectl logs` when diagnosing hook failures?
10. Is a Deployment reporting rollout success enough to prove zero requests failed during Pod replacement?

**Answer hints:** (1) no guaranteed ordering; (2) no, startup only verifies initialization while readiness is a separate check; (3) roughly 10 seconds in a simple model, potentially less due to overhead; (4) hooks are not guaranteed to run/finish or run only once; (5) no; (6) endpoints/gateways/clients converge asynchronously and connections can be reused; (7) hook fails, kubelet can terminate/restart the container; (8) one triggers an action, the other evaluates status; (9) hook output is not necessarily captured in app logs; (10) no, monitor live traffic and app behavior.

## Summary

`postStart` and `preStop` are **container lifecycle hooks orchestrated by the kubelet**. `postStart` runs at container creation yet **is not guaranteed to execute before ENTRYPOINT**. `preStop` runs during controlled termination yet **is not guaranteed to run in every failure mode**, and its execution time counts **inside** `terminationGracePeriodSeconds`.

Because hooks can fail, repeat, be skipped in crashes, or time out before finishing, safe design combines **idempotency, SIGTERM handling, readiness, traffic draining, timeouts, and durable persistence**. When deploying or troubleshooting, keep controller, scheduler, kubelet, and runtime responsibilities clear, and measure real workloads instead of treating hooks as a zero-downtime guarantee.
