# Receiving Stop Signals and Graceful Termination Within the Granted Window

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, workloads must not only start up and serve requests, but also terminate cleanly when updated, scaled down, deleted, or moved off a node. A Pod instructed to stop is given a window to stop accepting new work, finish in-flight work, close connections, and release resources. Kubernetes grants this window via `terminationGracePeriodSeconds`.

Graceful termination is a coordination between the control plane, kubelet, the container runtime, and the application itself. Kubernetes sends the stop signal and drives the termination sequence; the application must actively handle the signal, stop taking new work, and exit before the deadline expires. If the process fails to exit on time, the container may be forcibly killed with `SIGKILL`, interrupting in-flight requests or unfinished work.

## 1. Why is graceful termination needed?

A serving process may hold active HTTP requests, database transactions, unacknowledged messages, open file writes, or resource locks. If the process is terminated abruptly, these operations can fail mid-flight. Consequences can include:

- Clients receive connection errors or incomplete responses.
- In-flight requests are dropped and clients must retry.
- Workers pull a message without finishing or acknowledging it, leading to duplicate processing or lost work if the queue design is unsafe.
- Connections to databases, caches, or external services are left unclosed.
- Buffered data is not flushed to durable storage.
- A new version begins serving while the old version still holds unclosed requests or unreleased resources.

Common Pod termination triggers include Deployment rollouts, replica scale-down, workload deletion, `kubectl drain` for node maintenance, eviction due to resource pressure, and automated Pod replacement workflows. Therefore, graceful termination is part of application design and cluster operations, not just machine shutdown handling.

## 2. Pod termination flow

When Pod deletion is requested, the API Server records the request and sets `deletionTimestamp` along with the grace period deadline. The Pod enters the terminating state. Meanwhile, networking components update EndpointSlice to mark the endpoint as terminating and no longer a normal ready serving endpoint. Kubelet on the node executes the container shutdown sequence.

```mermaid
flowchart TD
    A[Pod delete request received] --> B[API Server sets deletionTimestamp and grace period]
    B --> C[EndpointSlice marks endpoint terminating, not Ready]
    B --> D[Kubelet starts termination countdown]
    D --> E{Is preStop hook present?}
    E -->|Yes| F[Run preStop]
    E -->|No| G[Send SIGTERM]
    F --> G
    G --> H[App stops taking new work and drains in-flight work]
    H --> I{Process exits before deadline?}
    I -->|Yes| J[Runtime finishes stopping container]
    I -->|No| K[Send SIGKILL to remaining processes]
    J --> L[Complete Pod deletion and resource cleanup]
    K --> L
```

Several actions in the diagram occur in parallel. Updating EndpointSlice and running kubelet's stop hooks are not a cluster-wide synchronous barrier. Endpoint updates must propagate to `kube-proxy`, the network data plane, or external load balancers; this propagation has latency. Consequently, the application must still tolerate receiving additional connections for a brief window after shutdown starts.

## 3. `terminationGracePeriodSeconds` is a time budget

`spec.terminationGracePeriodSeconds` specifies how many seconds Kubernetes allocates for terminating the Pod. The default is 30 seconds if omitted. This timer starts when Pod termination begins; execution time of the `preStop` hook is included inside that budget.

For example, if a Pod has a 30-second grace period and `preStop` takes 8 seconds to switch the application into drain mode, the application has roughly 22 seconds left after receiving `SIGTERM` to finish and exit. Do not design around the assumption that hooks get an independent extra window. Kubelet may request a short one-time extension (typically 2 seconds) in certain cases if a hook is still running, but that is a fallback mechanism, not a budget to rely on.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: ghcr.io/example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

In this example, the Pod has at most 45 seconds for the entire termination process. The `/internal/drain` endpoint is implemented by the application: when invoked by the hook, the application enters draining mode and stops accepting new requests. Kubelet then sends the stop signal; the application finishes in-flight requests, closes connections, and exits. The endpoint should respond quickly rather than blocking for the full drain duration if draining can proceed after `SIGTERM`.

The deadline should reflect actual maximum processing duration, connection draining time, pool shutdown time, and disruption tolerance. If set too short, processes get killed while work remains. If set too long, rollouts, scale-downs, or node drains can drag out and hold resources longer than expected.

## 4. `preStop`: preparing before receiving the stop signal

`preStop` is a lifecycle hook executed by kubelet immediately before requesting the container to stop. The hook can use `exec`, `httpGet`, or `tcpSocket` per the Kubernetes API. It is commonly used to signal the application to begin draining, call an internal endpoint to stop taking new work, or perform a brief preparation step.

Example with an in-container command:

```yaml
lifecycle:
  preStop:
    exec:
      command:
        - /app/bin/prepare-shutdown
        - --mode=drain
```

The hook runs within the same termination grace period budget. If the hook hangs or takes too long, the application has less time left to handle `SIGTERM`. Nor should a hook run a large backup job or wait indefinitely on an external system.

Principles when designing hooks:

- Perform a single short task with a timeout.
- Be safe to rerun if retries occur or shutdown has already started.
- Do not assume all network components have updated instantaneously.
- Log clearly enough to show when the hook started, completed, or failed.
- Avoid using a long `sleep` as a default workaround if the application can report draining state and handle signals directly.

A failed hook will not keep the Pod running indefinitely; the termination flow proceeds regardless. Therefore, the application must handle `SIGTERM` even if the hook did not complete successfully.

## 5. How do `SIGTERM` and `SIGKILL` differ?

Once `preStop` finishes or if none is declared, kubelet instructs the container runtime to send the stop signal to the container's main process. Normally that signal is `SIGTERM`.

`SIGTERM` is a request for orderly termination. The application can catch the signal and run cleanup: stop accepting new requests, finish in-flight requests, close connections, flush data, and exit with an appropriate status code. The process may exit early once finished.

`SIGKILL` forces immediate termination and cannot be caught or handled by the application. When the grace period expires and processes remain, kubelet/runtime forcibly stops remaining processes in the container. At that point, the application has no opportunity to run normal cleanup.

Therefore, the application must handle `SIGTERM` as part of its lifecycle contract. Do not verify only whether the container gets killed; confirm the program actually receives the signal and has enough time to exit.

## 6. Ensuring the main process receives signals

Inside a container, the main process typically runs as PID 1 in the PID namespace. This process must handle signals properly and manage child processes. A common mistake is launching an application through a shell wrapper where the shell does not forward signals to child processes.

For example, a Dockerfile should use exec form:

```dockerfile
ENTRYPOINT ["/app/server"]
```

If a shell script is needed as the entrypoint, use `exec` to replace the shell with the application process:

```sh
#!/bin/sh
set -eu

prepare-config
exec /app/server
```

This makes `/app/server` the main process so it receives stop signals directly. If a script runs the application in the background and exits, or leaves the shell as PID 1 without forwarding signals, the application may not receive `SIGTERM` as expected. A lightweight init process may be needed if the container must manage multiple child processes and reap zombies; test that choice with the runtime.

The application must also handle signals inside its own framework. For example, an HTTP server must stop accepting new connections and wait for active requests; a worker must stop polling new messages and finish or return messages according to queue semantics. Having PID 1 receive the signal does not automatically mean every child worker finishes safely.

## 7. Draining HTTP service requests and connections

An API server usually needs to coordinate three actions: leaving the ready backend pool, stopping new requests, and finishing in-flight requests. Readiness probes together with EndpointSlice inform the network that the Pod is no longer eligible for normal traffic. However, propagating state to all proxies and load balancers can take time.

A sequence an application can follow:

1. Receive shutdown trigger from `preStop` or `SIGTERM`.
2. Set `draining=true`; the readiness endpoint returns unready.
3. Stop accepting new connections or reject new requests with an appropriate response.
4. Continue processing active requests within a bounded timeout.
5. Close listeners, WebSockets, HTTP keep-alives, and downstream connections in proper order.
6. Close database/cache pools and flush critical telemetry and logs.
7. Exit before the Pod's deadline.

Not every application needs the exact same drain behavior. An API with short requests can shut down rapidly; streaming or WebSocket services need notification and session-closing policies; an upload server must decide whether to complete, abort, or let clients resume on another endpoint. If requests can exceed the grace period, bound request durations, support safe retries, or move work to asynchronous jobs.

## 8. Draining workers and message queues

Message-processing workers must ensure messages are not lost when a Pod stops. Upon receiving `SIGTERM`, the worker should stop polling or taking new messages, then finish already-fetched messages within the allotted window. If unable to finish, the worker should return the message to the queue or allow the visibility timeout/lease to expire so another worker can pick it up.

Message processing operations must be designed to be idempotent. When a worker finishes processing just before ACKing and gets stopped, the message may be redelivered. If the business operation cannot tolerate duplicate execution, use idempotency keys, transactions, or appropriate deduplication mechanisms.

A worker shutdown sequence can be:

- Enter `draining` state and stop pulling new jobs.
- Complete the active job if sufficient time remains.
- If the deadline is approaching, cancel cleanly or return the job to the queue per protocol.
- Record a checkpoint if the workload supports resumption.
- Close broker connections and exit.

Never ACK a message before the business work has been durably completed. Conversely, ACKing only after processing without idempotency means the worker can reprocess work if stopped between the operation and the ACK. Graceful shutdown lowers risk, but it does not replace transactional and error-handling design in workers.

## 9. Multiple containers in the same Pod

A Pod may contain multiple containers, such as a main application and a sidecar proxy or log collector. Do not assume regular containers will stop in the exact order the application expects. If the application needs a sidecar to stay running while draining, design an explicit coordination protocol or use native sidecars supported by the deployed Kubernetes version.

Native sidecars are declared as init containers with `restartPolicy: Always`; Kubernetes manages their lifecycle so sidecars start before application containers and stop after application containers in the appropriate sidecar order. Verify the exact cluster version and configuration before relying on this ordering behavior. For regular containers, design so that concurrent or out-of-order termination does not corrupt data.

## 10. Graceful termination during rollouts and scale-down

When a Deployment rolls out a new version, the controller creates new Pods and scales down the old ReplicaSet according to the update strategy. As old Pods are deleted, graceful termination begins. If the application drains slowly, rollouts can take longer even after new Pods are ready. `maxSurge` and `maxUnavailable` control how many Pods may be added or unavailable during a rollout; `terminationGracePeriodSeconds` governs how much time each terminating Pod receives.

During scale-down, Kubernetes must also select Pods to remove. If the application holds local state or shard assignments, ensure selected Pods can stop without losing data or work ownership. Readiness, `preStop`, and application-level coordination protocols can place the Pod into a state that stops taking new work before the process exits.

A `PodDisruptionBudget` (PDB) helps limit how many available Pods can be disrupted by voluntary disruptions using the Eviction API, such as `kubectl drain`. PDB does not extend the grace period, does not guarantee an application drains cleanly, and does not block every kind of Pod deletion; Deployment/StatefulSet rollout controllers also do not use PDB as a replacement for rollout strategies. Therefore, combine PDBs with readiness, update strategies, and application shutdown logic.

## 11. Node drain and graceful node shutdown

`kubectl drain` marks a node unschedulable and requests eviction of eligible Pods. The Eviction API may be constrained by PDBs. Once evicted, each Pod still goes through termination with its own grace period. Draining a node therefore needs enough time for eviction, creating replacement Pods on other nodes, and shutting down old workloads.

Graceful node shutdown is a separate kubelet-level mechanism when a node's operating system is preparing to shut down. When enabled and configured, kubelet can coordinate with OS shutdown to terminate Pods across separate time windows for regular workloads and critical Pods. This mechanism differs from deleting an individual Pod; check kubelet configuration, Kubernetes version, and how the platform performs node shutdowns.

## 12. Choosing deadlines and measuring shutdown

No single grace period fits every application. Measure shutdown duration under realistic conditions, including high load, long requests, slow dependencies, and concurrent multi-Pod rollouts.

A time budget can be broken down as follows:

| Stage | Example budget | Details |
|---|---:|---|
| Hook and transition to drain state | 5 seconds | Mark unready, notify proxies, or stop taking new jobs. |
| Drain in-flight requests/jobs | 25 seconds | Wait for active work to finish or safely return to queue. |
| Close dependencies and flush | 5 seconds | Close pools, flush critical data and telemetry. |
| Buffer | 10 seconds | Account for network latency, scheduler/runtime overhead, and load variance. |
| **Total** | **45 seconds** | Example setting for `terminationGracePeriodSeconds: 45`. |

These figures are only a budgeting example. If maximum request duration is 60 seconds, a 45-second grace period cannot guarantee every request completes. Adjust request timeouts, support retries, or extend the deadline to match operational requirements. Also verify that the shutdown deadline does not exceed timeouts imposed by the platform or external deployment tooling for rollouts/drains.

## 13. Diagnosing Pods that fail to terminate on time

When a Pod stays in `Terminating` for a long time or containers are frequently killed forcibly, determine which step it is waiting on.

```bash
# Watch Pod during termination
kubectl get pod <pod-name> -w

# View deletion timestamp, grace period, and events
kubectl describe pod <pod-name>

# View application logs before container termination
kubectl logs <pod-name> --all-containers=true

# View logs of previous run if container restarted
kubectl logs <pod-name> -c <container-name> --previous

# Check Service endpoints
kubectl get endpointslice -l kubernetes.io/service-name=<service-name> -o yaml

# View Pod timing and lifecycle configuration
kubectl get pod <pod-name> -o yaml
```

| Symptom | Possible cause | What to check |
|---|---|---|
| Pod stuck `Terminating` | Hook hanging indefinitely, process not exiting, slow volume detach, or unresponsive node/kubelet | Inspect Events, kubelet/runtime logs, deletion timestamp, and grace period. |
| Container exits with common code 137 | May have received `SIGKILL` after timeout or `OOMKilled` | Check `reason`, `signal`, Events, and logs; code 137 alone is not conclusive. |
| Request errors during rollout | Slow endpoint propagation, app still taking requests while draining, or too short a grace period | Check readiness, EndpointSlice, request logs, and active processing times. |
| Worker duplicates messages | Message unacknowledged when stopped or non-idempotent operation | Check ACK/visibility timeout, leases, and idempotency keys. |
| Hook does not behave as expected | Wrong command/path/port, missing permissions, or unresponsive endpoint | Check lifecycle config, Events, and application logs. |
| App does not receive `SIGTERM` | Shell wrapper holds PID 1 or app registered no signal handler | Check entrypoint, process tree, and how the framework handles signals. |

Exit code 143 commonly appears when a process terminates due to `SIGTERM`, while 137 commonly corresponds to `SIGKILL`; these are only suggestive indicators. The OOM killer can also produce code 137. Combine exit codes with `reason`, `signal`, Events, and logs before concluding.

## 14. Why force delete should not be used as routine shutdown

A Pod delete command can specify a custom grace period, such as `kubectl delete pod <pod-name> --grace-period=10`. Running `kubectl delete pod <pod-name> --grace-period=0 --force` requests forced deletion and bypasses the normal waiting period. With force delete, the API object can be removed before confirming the process on the node has actually terminated. If the node is network-partitioned while the process is still running, the workload controller can create a replacement Pod while the old instance has not stopped.

That scenario is especially dangerous for stateful workloads, database writers, or processes holding leases/locks. Two instances may both believe they own the right to process the same data partition. Use force delete only when you know the node's state and accept the risk of duplicate instances; it is not a routine way to speed up rollouts.

## 15. Graceful termination design checklist

- Does the application catch `SIGTERM` and exit in a controlled manner?
- Is the real application process PID 1, or are signals forwarded properly to the main process?
- Does the application stop accepting new requests/jobs and drain in-flight work?
- Do readiness probes and EndpointSlice remove the Pod from normal backends?
- Is proxy/load-balancer propagation latency accounted for?
- Does `preStop` have a clear, bounded task without consuming the entire grace period?
- Is `terminationGracePeriodSeconds` sized against real load and processing durations?
- Do workers implement safe ACKs, retries, and idempotency?
- Do containers in the same Pod have shutdown ordering dependencies?
- Have rollouts, PDBs, node drains, and graceful node shutdowns been tested separately?
- Are logs, metrics, and traces shipped to centralized systems before the Pod disappears?

## 16. Key points to master

- When a Pod is deleted, Kubernetes sets the deletion timestamp and grace period; EndpointSlice updates while kubelet begins stopping containers.
- `terminationGracePeriodSeconds` defaults to 30 seconds; `preStop` execution time comes out of this budget.
- `preStop` runs before the stop signal; the application typically receives `SIGTERM` and must drain, close connections, and exit.
- If the process does not exit before the deadline, the runtime can forcibly stop it with `SIGKILL`, giving the application no cleanup chance.
- The container's main process must receive signals properly; shell entrypoints should use `exec` or a suitable init process.
- Readiness and EndpointSlice help halt new traffic, though propagation has latency, so the application must still handle incoming requests during transition.
- PDBs regulate voluntary evictions via the Eviction API; they do not replace shutdown logic or extend the grace period.
- Force delete can remove the API object before confirming the process on the node stopped; exercise caution with stateful workloads.

When termination workflows are designed properly, workloads can leave the cluster or roll across versions with fewer request errors, minimal lost work, and predictable resource release timelines.
