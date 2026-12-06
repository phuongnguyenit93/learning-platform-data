# Coordinating Termination Grace Period, preStop, and Endpoint Traffic Removal

When Kubernetes replaces a Pod during a Rolling Update, scales down a workload, or deletes a Pod for node maintenance, the application needs time to stop accepting new requests and complete in-flight ones. If a container stops the instant its endpoint is removed from a Service, requests traversing existing connections may be reset; if the process exits before routing updates converge, new traffic can still arrive at a terminating Pod. For background workers, abrupt termination can also cause message redelivery or duplicate side effects.

To terminate Pods safely, three mechanisms must be coordinated: **removing the Pod from endpoints/traffic**, **`preStop` to initiate draining before the termination signal**, and **`terminationGracePeriodSeconds` to give the application enough time to handle SIGTERM and exit**. Because these mechanisms span multiple Kubernetes components and proxies/load balancers, there is no single instant at which every component simultaneously stops sending traffic. Applications must tolerate that propagation window and manage existing requests/connections themselves.

## Learning Objectives

After this lesson, learners can:

1. Describe the Pod termination sequence from receiving a deletion request to container stop.
2. Explain the relationship among EndpointSlice, readiness, `preStop`, SIGTERM, and the grace period.
3. Design an idempotent, bounded drain endpoint to remove a Pod from traffic before closing its listener.
4. Calculate `terminationGracePeriodSeconds` from propagation delay, request draining, and cleanup.
5. Handle HTTP keep-alive, HTTP/2/gRPC, WebSockets, and queue consumers during shutdown.
6. Coordinate readiness probes, Deployment RollingUpdate, `maxSurge`, `maxUnavailable`, and PDB.
7. Detect hook failures, grace period expirations, or force-deleted Pods.
8. Test and observe termination to avoid request resets, lost tasks, or rollout disruption.

## 1. Three Mechanisms to Coordinate

### 1.1. Removing the Endpoint from Traffic

When a Pod is deleted, Kubernetes sets `deletionTimestamp` and marks the Pod as terminating. The EndpointSlice controller updates the corresponding endpoint; terminating endpoints are normally marked `ready: false` so Service proxies stop selecting them as ready endpoints for new connections. EndpointSlice also includes `terminating` and `serving` conditions so consumers can distinguish endpoints that are stopping yet may still serve active requests.

Updates across EndpointSlice, kube-proxy, ingress controllers, service meshes, and cloud load balancers do not happen simultaneously. Each component has its own watch/reconcile loop and propagation delay. Thus, "the Pod was removed from EndpointSlice" does not mean every proxy everywhere instantly stopped sending requests to it.

### 1.2. `preStop`

`preStop` is a lifecycle hook that runs before kubelet sends the termination signal to the container. The hook can call an internal endpoint or execute a command inside the container to instruct the application to enter a draining state. For example, the app sets `draining=true`, its readiness endpoint begins returning unready, it stops picking up new tasks, and waits for a bounded propagation interval.

`preStop` does not automatically drain HTTP connections, stop queue consumers, or guarantee that load balancers have updated. It is strictly a hook point to coordinate application shutdown with Pod lifecycle. If the hook fails or stalls, Kubernetes still proceeds with termination once the grace period expires.

### 1.3. `terminationGracePeriodSeconds`

This is the maximum duration a Pod is allowed to shut down gracefully after termination begins. The countdown starts when Pod deletion is requested and **includes the execution time of `preStop`**. Once the hook completes, kubelet sends the termination signal (usually SIGTERM) to processes in the container. If a process has not exited when the grace period expires, the container runtime forcibly kills it, usually via SIGKILL.

The default is typically 30 seconds if unconfigured. Too short a grace period cuts requests mid-flight; too long stretches rollouts, scale-downs, or node drains and holds resources longer. Base the setting on measured drain durations plus a safety margin.

## 2. Pod Termination Sequence

### 2.1. What Happens When a Pod Is Deleted?

A typical flow:

1. The API server records the Pod deletion request and sets `deletionTimestamp` alongside the grace period.
2. Control plane updates endpoint state; terminating endpoints normally cease to be marked Ready for new traffic.
3. Kubelet on the node starts container termination and executes `preStop` if configured.
4. The application receives the drain instruction from the hook: flips readiness to false, stops accepting new jobs, and waits for a bounded propagation buffer.
5. Once `preStop` finishes, kubelet sends SIGTERM to the container process.
6. The application stops accepting new connections, drains in-flight requests/streams, persists needed state, and closes resources.
7. The process exits before the deadline; kubelet completes container teardown and the Pod is cleaned up from the node.
8. If the grace period expires before process exit, the process is force-killed.

EndpointSlice updates and hook execution across different components proceed in parallel. Do not assume EndpointSlice propagation definitely finishes before `preStop` starts. Application design must include a buffer and tolerate requests arriving during the transition window.

```mermaid
sequenceDiagram
    participant API as API Server
    participant EP as EndpointSlice / Proxy
    participant K as Kubelet
    participant H as preStop hook
    participant APP as Application
    API->>API: Set deletionTimestamp + grace deadline
    par Update routing state
        API->>EP: Mark endpoint terminating / not ready
        EP->>EP: Propagate update to proxy / LB
    and Start container termination
        K->>H: Execute preStop
        H->>APP: Enter drain mode
        APP->>APP: Readiness false, stop new work
        H->>H: Wait bounded propagation buffer
        H-->>K: Hook complete
        K->>APP: Send SIGTERM
        APP->>APP: Drain in-flight work and close
    end
    APP-->>K: Process exits before deadline
```

This diagram shows the conceptual flow. Exact ordering between EndpointSlice propagation and hook execution is not strictly guaranteed; the grace deadline ticks throughout the entire window.

### 2.2. EndpointSlice Conditions

Key conditions:

| Condition | Meaning during termination |
| --- | --- |
| `terminating` | Endpoint belongs to a Pod currently terminating |
| `ready` | Whether the endpoint is considered ready for new traffic; terminating endpoints normally have `ready: false` |
| `serving` | Indicates whether a terminating endpoint is still serving; useful for consumers aware of drain state |

Service proxies and routing components may handle `serving`/`terminating` differently by version and configuration. Some consumers may fall back to `serving` endpoints when no `ready` endpoints remain. Verify the actual behavior of kube-proxy, ingress, service mesh, and cloud load balancers in your environment rather than relying on a single EndpointSlice flag.

### 2.3. Readiness Failure vs. Pod Deletion

A failing readiness probe marks the Pod NotReady and updates endpoints accordingly while keeping the container running. This is useful when an application proactively pulls itself from a Service prior to termination.

When a Pod is deleted, Kubernetes also updates endpoint states as part of termination. Readiness does not replace `preStop`: readiness only signals status, whereas the app still needs to stop accepting connections, drain active work, and close cleanly. Conversely, having `preStop` without reflecting drain state in readiness can cause other components to keep treating the Pod as ready.

### 2.4. Removing an Endpoint Does Not Close Open Connections

Services/EndpointSlices determine which endpoints are selected for new traffic. Removing an endpoint does not close established TCP connections, HTTP keep-alive sessions, HTTP/2 connections, gRPC streams, or active WebSockets. Clients or proxies may keep sending requests over existing connections.

Applications must actively drain at the protocol layer: stop accepting new connections, stop accepting new requests on idle connections per policy, send HTTP/2 `GOAWAY` where appropriate, close WebSockets with close frames, and allow in-flight requests time to finish. Closing the listener immediately upon receiving SIGTERM can reset requests traveling over existing connections.

## 3. What Should `preStop` Do?

### 3.1. Calling an Internal Drain Endpoint

A common implementation exposes an internal administrative endpoint, such as `/internal/drain`. Upon invocation:

1. Set the drain flag idempotently (once).
2. Make the readiness endpoint return unready.
3. Stop polling/accepting new tasks from queues/schedulers.
4. Keep the listener open long enough for measured routing propagation.
5. Return so the hook completes; SIGTERM continues the graceful shutdown sequence.

This endpoint must only be reachable via internal lifecycle paths, never exposed on public Ingress. If authentication is required, use local/control sockets or internal policies; avoid embedding secrets in command lines or logs.

### 3.2. Example `preStop` with HTTP GET

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  minReadySeconds: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain?wait=5s
                port: http
                scheme: HTTP
```

This example assumes the app implements `/internal/drain?wait=5s`: the endpoint immediately sets drain state and readiness false, keeps serving existing connections for up to 5 seconds so proxies can update routing, and then returns a response. Kubelet then sends SIGTERM and the app shuts down the server. `wait=5s` is illustrative; measure propagation in your real environment and set a bounded wait accordingly.

Here, 60 seconds is the total grace period from termination start—not 60 seconds plus the 5-second hook. After the hook finishes, roughly 55 seconds remain for the SIGTERM handler and cleanup, minus other overhead. The application should set an internal shutdown deadline shorter than the remaining budget to keep a safety margin.

### 3.3. Example `preStop` with an Internal Executable

If the image provides a binary controlling the worker/server over a Unix socket, you can use an exec hook:

```yaml
lifecycle:
  preStop:
    exec:
      command:
        - /app/control
        - drain
        - --socket
        - /run/app/control.sock
        - --propagation-wait
        - 5s
```

This avoids shell dependencies in distroless images. The command must exist in the image, return within a bounded time, and reach the application control plane. If the command fails, the application must still handle SIGTERM as a fallback.

### 3.4. When to Use a `sleep` Hook

A short `sleep` in `preStop` is sometimes used to wait for endpoint propagation. However, `sleep` does not flip readiness to false, does not stop queue consumers, and does not drain connections. If used, it must have a measured justification, bounded duration, and readiness/drain logic handled elsewhere.

Prefer a hook that puts the application into drain mode and waits up to a deadline. Do not use long `sleep` hooks to mask an application lacking graceful shutdown support.

### 3.5. Hooks Must Be Idempotent and Bounded

Design hooks following these principles:

- Repeated calls do not corrupt state or trigger new side effects.
- Returns within a finite duration shorter than remaining grace period.
- Does not wait indefinitely on databases, queues, or external services.
- Does not print secrets or sensitive payloads to output.
- Logs start/end timestamps and drain outcome.
- If the hook fails, the SIGTERM handler can still drain safely.

`preStop` is a lifecycle hook, not a full workflow orchestrator. Never perform large migrations, long database backups, or irreversible tasks inside a hook.

## 4. Handling SIGTERM in the Application

### 4.1. The Process Must Receive the Signal

When kubelet sends SIGTERM, the main container process must receive and handle it. If the container runs a shell script as PID 1 and the shell fails to forward signals properly, the child application may never receive SIGTERM. Use exec-form entrypoints or a proper init process so signals reach the application.

Example Dockerfile:

```dockerfile
ENTRYPOINT ["/app/orders-api"]
```

Avoid shell-form wrappers that do not `exec` the child process:

```dockerfile
ENTRYPOINT /app/start.sh
```

If a wrapper script is needed for setup, `exec` the main application at the end of the script. Test signal delivery in the actual container image rather than only testing the binary on a developer machine.

### 4.2. Application-Layer Shutdown Flow

A server can execute:

1. Mark `draining=true` (if the hook hasn't already).
2. Return false from readiness.
3. Stop accepting new connections or begin protocol-specific drain.
4. Wait for in-flight requests and streams to finish within a deadline.
5. Cancel remaining requests/tasks per policy when the deadline hits.
6. Flush log/trace/metric buffers within bounds.
7. Close database pools, queue clients, and resources.
8. Exit the process.

If the hook already started draining, the SIGTERM handler should continue from that state; do not reset flags or restart a full wait cycle that pushes total time past the grace period.

### 4.3. HTTP Servers

For HTTP servers, graceful shutdown typically stops accepting new connections and waits for active handlers to finish. Note:

- HTTP/1.1 keep-alive can hold connections open for a long time.
- Client retries upon connection reset can create duplicate requests if operations are not idempotent.
- Proxies/load balancers may maintain their own upstream connection pools.
- Streaming requests or uploads can outlast normal request durations.
- The server shutdown deadline must be shorter than remaining grace period.

Enforce request deadlines and cap drain duration by endpoint class. For requests that cannot finish within the grace period, provide cancellation semantics and idempotency so clients/workers can retry safely.

### 4.4. HTTP/2 and gRPC

With HTTP/2, many requests/streams share a single TCP connection. Closing TCP abruptly severs multiple streams at once. Servers can send `GOAWAY` to instruct clients to stop opening new streams on that connection while finishing existing streams up to a timeout. With gRPC, use the framework's graceful stop/shutdown API if available; set a maximum drain duration so long streams do not pin the Pod indefinitely.

Clients and proxies must handle reconnect/retry semantics cleanly. Never auto-retry RPCs with side effects unless idempotency keys or deduplication are in place.

### 4.5. WebSockets and Long-Lived Connections

WebSockets do not automatically close simply because an endpoint leaves a Service. Applications need an explicit policy:

- Send close frames with appropriate codes/reasons so clients reconnect.
- Advise reconnect targets or retry backoff if the application protocol supports it.
- Allow sessions to wind down naturally within a bounded window.
- Store session state outside the Pod if clients must resume.
- Force close at the deadline and track forcibly disconnected sessions.

If uninterrupted sessions are required, design reconnect/resume at the application layer; Kubernetes termination grace periods cannot keep a connection alive forever.

## 5. Draining Workers and Background Tasks

### 5.1. Stopping New Task Intake

For queue consumers, Pod readiness does not automatically stop message polling. Upon entering drain:

1. Stop polling/fetching new messages and stop internal task schedulers.
2. Renew leases for in-flight tasks while ownership remains valid.
3. Safely complete a chunk or save a durable checkpoint.
4. Ack only after the task completes and results commit.
5. For unfinished tasks, release/nack or let visibility timeouts expire per broker semantics.
6. Stop heartbeats/lease renewals after yielding ownership.

If a Pod receives SIGKILL mid-task, the broker may redeliver the message. Handlers must be idempotent and use checkpoints/resume for long tasks. Never ack an incomplete message just to shut down faster.

### 5.2. CronJobs and Schedulers

Workers may receive new work from timers, CronJobs, internal schedulers, or external orchestrators. Draining must halt all sources of new work, not only queue pollers. Otherwise, a scheduler can launch a new task right as the worker shuts down.

For Kubernetes CronJobs, `concurrencyPolicy` governs overlapping runs of the same CronJob (`Allow`, `Forbid`, `Replace`), but does not replace distributed locks or idempotency across multiple schedulers/clusters.

### 5.3. Deadlines for In-Flight Tasks

If maximum task duration exceeds the grace period, you cannot wait for the entire task to finish. Split tasks into chunks, checkpoint at safe boundaries, or keep old workers running until tasks complete. Grace period is only a Pod termination limit, not a guarantee that workloads continue after process loss.

## 6. Calculating `terminationGracePeriodSeconds`

### 6.1. Adding Time Components Correctly

The grace period must cover:

\[
T_{grace} \ge T_{preStop} + T_{propagation} + T_{drain} + T_{cleanup} + T_{margin}
\]

In many designs, propagation time sits inside `preStop` because the hook enters drain mode and waits for proxies to update. Do not double-count propagation if `T_{preStop}` already includes the propagation wait. Use real measurements from production-like environments rather than averages alone.

### 6.2. Calculation Example

Suppose:

- Hook marks drain and waits for propagation: max 8 seconds.
- In-flight requests/streams need up to 30 seconds to finish.
- Flushing telemetry and closing connection pools: 5 seconds.
- Safety margin: 7 seconds.

Minimum expected total is 8 + 30 + 5 + 7 = 50 seconds. You can configure 60 seconds for extra headroom, while measuring p99 drain duration and verifying rollouts do not drag out excessively.

### 6.3. Using Percentiles and Deadlines

Measure the distribution of:

- Endpoint propagation time.
- Remaining request/stream duration when termination starts.
- Worker checkpoint/lease release time.
- Telemetry flush and client close time.
- Total time from `deletionTimestamp` to process exit.

Choose deadlines based on percentiles and request criticality. A 5-minute p99 request duration does not mean every Pod needs a 5-minute grace period; set request deadlines, bound streams, checkpoint work, or allow client retries. The goal is balancing reliability and rollout speed.

### 6.4. Grace Period Expiration

When the deadline expires, the process may receive SIGKILL with no chance to clean up. The system must recover cleanly from that state:

- Requests with side effects require idempotency.
- Unacked worker messages must be redelivered.
- Checkpoints/outputs must remain durable and consistent.
- Locks/leases must expire or use fencing so stale workers cannot keep writing.
- Telemetry should record forced terminations.

Do not treat bumping the grace period as the sole fix for unstoppable tasks. Design workloads with safe boundaries and recovery paths.

## 7. Coordinating with Deployment Rolling Update

### 7.1. `maxSurge` and `maxUnavailable`

When Deployment RollingUpdate replaces Pods:

- `maxSurge` limits how many Pods can exceed desired replicas during updates.
- `maxUnavailable` limits how many Pods can be unavailable during rollout.
- Readiness determines whether new Pods count as Ready/Available.
- `minReadySeconds` requires Pods to stay Ready for a duration before the Deployment counts them Available.

For instance, `maxUnavailable: 0`, `maxSurge: 1` generally creates new Pods first and waits for them to become Available before scaling down old Pods, given sufficient cluster capacity. Even then, old Pods still need graceful termination and endpoint propagation when replaced.

### 7.2. Grace Period Affects Rollout Speed

If each Pod takes 60 seconds to drain, rollouts can take longer than with a 30-second grace setting. With many replicas, the controller may terminate Pods in batches depending on strategy and availability. Setting a long grace period without actual draining keeps Terminating Pods around longer and consumes resources.

Monitor `Terminating` Pod counts, rollout progress, available replicas, and per-Pod exit durations. If Pods hang in Terminating, inspect hooks, process shutdown, and node/kubelet state before force-deleting.

### 7.3. PDB Does Not Replace Graceful Shutdown

PodDisruptionBudget limits voluntary disruptions via the Eviction API, such as node drains. PDB does not guarantee in-flight requests finish, does not control `preStop`, and does not replace Deployment rolling update strategies. Workload controllers have their own rollout rules; do not rely on PDB to protect every Pod during Deployment updates.

PDB also does not prevent Pod loss from node failures or force deletions. Graceful shutdown, spare capacity, and recovery logic remain necessary.

### 7.4. Node Drain and Maintenance

When `kubectl drain` requests Pod eviction, PDB can pause the operation until disruption budget allows. Once evicted, `preStop` and the grace period still apply. If a node fails abruptly or shuts down forcibly, applications may not get the full window; design for crash recovery.

## 8. Non-Graceful Cases and Risks

### 8.1. Force Delete

Commands like `kubectl delete pod --force --grace-period=0` remove the Pod object from the API without waiting for kubelet to confirm the process stopped. If the old process keeps running on the node, two instances can run concurrently or hold the same state/lease. For workloads with identity or node-attached storage, force deletion risks data corruption.

Only use it when you understand the node/process state and have split-brain handling procedures. For workers or Stateful workloads, enforce fencing/leases and confirm the old owner has stopped writing before launching a replacement.

### 8.2. Hung or Failing `preStop` Hooks

If a hook blocks indefinitely, it consumes the entire grace period and the process gets SIGKILLed. If a hook fails, Kubernetes logs the hook error yet continues termination. Therefore:

- Give hooks internal timeouts/deadlines.
- Avoid calling dependencies that can hang forever.
- Ensure the SIGTERM handler can drain as a fallback.
- Alert on hook errors or hook durations approaching the grace period.

### 8.3. PID 1 Failing to Forward SIGTERM

Shell wrappers or misconfigured supervisors can prevent the app from receiving signals. As a result, containers always wait until SIGKILL. Verify PID 1, exec-form entrypoints, init processes, and shutdown logs in the actual container image.

### 8.4. Liveness Probe Restarting Containers Mid-Drain

Liveness probes should not fail merely because an app is draining or a dependency briefly slows down. If liveness restarts a container during shutdown, in-flight requests/tasks can be severed and redeliveries spike. Readiness reflects ability to receive traffic; liveness reflects whether the process can keep running.

### 8.5. Proxy Sidecars and Multi-Container Pods

Pods may contain an app container, service mesh proxy, log agent, or other sidecars. Whether the app or proxy exits first affects traffic draining and telemetry flushing. Native sidecar containers have distinct shutdown rules depending on Kubernetes version; verify actual lifecycle and termination ordering. Coordinate app/proxy design so the proxy does not sever upstreams before the app finishes draining, and telemetry agents do not stop before logs/traces flush.

## 9. Configurations and Examples by Workload

### 9.1. Stateless API

A stateless API typically:

- Sets readiness false when drain starts.
- Waits for endpoint propagation for a bounded duration.
- Stops accepting new connections.
- Drains in-flight requests.
- Closes pools and exits.

If clients retry, write operations need idempotency keys. For long-running APIs, enforce request timeouts or provide async jobs so Pods aren't forced to hold connections indefinitely.

### 9.2. gRPC Services

gRPC servers should use graceful stop to send `GOAWAY`/stop accepting new RPCs and wait for existing RPCs up to a deadline. For long-lived streams, define max stream lifetimes or resume mechanisms. Clients must reconnect to new endpoints and handle retries per semantics.

### 9.3. Queue Workers

Workers must pause pollers, finish a chunk or checkpoint, ack in proper order, release leases, and close broker connections. Visibility timeouts/leases must be long enough or renewed while tasks run. If lease renewal fails, the worker must halt side effects to avoid stale ownership.

### 9.4. Stateful Workloads

StatefulSets have identities and volumes tied to ordinals; never force-delete just to free a Pod name without verifying the old node. Follow failover/storage fencing procedures and verify volume ownership before creating replacement instances. `preStop` does not replace database replication or failover mechanisms.

## 10. Observing Termination

### 10.1. Essential Metrics

| Metric | Purpose |
| --- | --- |
| `pod_termination_duration_seconds` | Time from termination start to process exit |
| `prestop_duration_seconds` | Hook execution duration |
| `app_drain_duration_seconds` | Time spent draining requests/streams/tasks |
| `inflight_requests` / active streams | Requests/streams still active when drain begins |
| `new_requests_during_drain_total` | New requests arriving during propagation window |
| `forced_termination_total` | Processes force-killed or failing to exit on time |
| `shutdown_hook_errors_total` | Hook failures |
| `terminating_pods` | Pods currently in Terminating state |
| `rollout_available_replicas` | Remaining available capacity during rollout |
| Queue redelivery/checkpoint metrics | Impact on workers/tasks |

Metric names are illustrative; keep label cardinality low and avoid putting Pod UIDs into metric labels if it causes unbounded series growth. Pod UID/trace ID belong in logs/traces instead.

### 10.2. Structured Shutdown Logs

Emit events:

- `shutdown.started` with Pod UID, release ID, and reason if available.
- `drain.started` and readiness state change.
- `endpoint.propagation.wait.completed` with duration.
- `server.stop_accepting`.
- `inflight.drained` with count/duration.
- `worker.checkpoint.saved` or `message.released`.
- `shutdown.completed` or `shutdown.deadline_exceeded`.

Never log secrets, raw payloads, or personal data. Include service version and trace context when shutdown relates to specific requests/tasks.

### 10.3. Inspecting EndpointSlice

In staging or during investigation:

```bash
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml

kubectl -n production get pods -l app=orders-api -w
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.lastTimestamp
```

Observe `ready`, `serving`, `terminating`, Pod deletion timestamps, and hook events. Correlate with ingress/load balancer or service mesh logs to see when each layer stops sending new requests. Do not rely solely on when the Pod disappears from `kubectl get pods`.

## 11. Testing Graceful Termination

### 11.1. Testing In-Flight Requests

In staging:

1. Issue controlled long-running requests and record trace IDs.
2. Delete a Pod or trigger a rollout.
3. Watch EndpointSlice and readiness.
4. Verify in-flight requests complete or cancel per defined deadlines.
5. Send continuous new requests during termination and verify routing lands on remaining Ready Pods.
6. Confirm Pods exit before the grace deadline without SIGKILL.

### 11.2. Testing Long-Lived Connections

Open HTTP keep-alive, HTTP/2/gRPC streams, or WebSockets. Trigger termination and verify:

- Clients receive protocol-appropriate drain/`GOAWAY`/close signals.
- In-flight requests/streams complete or resume per policy.
- Clients reconnect to new Pods.
- Retries produce no duplicate side effects.
- Grace deadlines are respected.

### 11.3. Testing Workers

Have a worker process a long task, trigger drain, and send SIGTERM. Verify the worker stops polling, saves a checkpoint, acks completed work or releases incomplete tasks. Then confirm a new worker resumes without duplicate side effects.

### 11.4. Testing Failure Paths

Test scenarios:

- Unresponsive `preStop` endpoint.
- Hook returning errors.
- SIGTERM handler failing to exit on time.
- Node lost before graceful shutdown finishes.
- Force delete in a fenced test environment.
- Proxy/sidecar stopping before or after the app container.

Measure forced terminations, request resets, redeliveries, and recovery. Do not test force delete on critical production workloads just to validate hypotheses.

## 12. Runbook When Pods Terminate

| Step | Action | Required evidence |
| --- | --- | --- |
| 1. Trigger | Identify rollout, scale-down, eviction, or node failure | Deletion timestamp, owner, events |
| 2. Route | Check EndpointSlice and proxy/LB propagation | `ready`, `serving`, `terminating`, route logs |
| 3. Hook | Verify `preStop` start/finish and any errors | Hook events, duration, app drain logs |
| 4. Signal | Verify process received SIGTERM | Shutdown logs / PID 1 behavior |
| 5. Drain | Inspect in-flight requests, streams, or tasks | Active count, request/trace IDs, checkpoints |
| 6. Deadline | Confirm process exited before grace period | Termination duration, exit code, SIGKILL/OOM |
| 7. Capacity | Check replacement Pods and remaining Ready endpoints | Available replicas, rollout status |
| 8. Recovery | Reconcile retried requests/tasks and side effects | Idempotency/reconciliation results |
| 9. Improve | Tune propagation wait, grace period, and app deadlines | Change record and test evidence |

### 12.1. If a Pod Receives SIGKILL

1. Determine whether the hook ran and where time was spent.
2. Check whether the process received SIGTERM and emitted shutdown logs.
3. Compare drain duration against the grace period.
4. Identify severed requests/tasks and potential duplicate retries/side effects.
5. Recover data/tasks via idempotency, checkpoints, or reconciliation.
6. Adjust hooks/deadlines or chunk workloads before the next rollout.

Do not merely raise the grace period if the root cause is PID 1 not forwarding signals or a hook waiting endlessly on a dependency.

## 13. Configuration Checklist

### Pod Lifecycle

- [ ] `terminationGracePeriodSeconds` covers hook, propagation, drain, cleanup, and margin.
- [ ] `preStop` is idempotent, bounded, and purposeful.
- [ ] Readiness flips false when drain starts.
- [ ] Application handles SIGTERM and enforces an internal deadline.
- [ ] PID 1 receives/forwards signals properly.
- [ ] Graceful shutdown has a fallback path if the hook fails.

### Traffic and Connections

- [ ] EndpointSlice/proxy/load balancer propagation is measured.
- [ ] Never assume endpoint removal closes existing connections.
- [ ] HTTP/gRPC/WebSockets implement protocol-specific draining.
- [ ] Client retries carry idempotency for operations with side effects.
- [ ] Ingress/service mesh sidecars have aligned drain ordering.

### Workers and Data

- [ ] Pollers/schedulers stop before shutdown.
- [ ] Durable checkpoints saved at safe boundaries.
- [ ] Ack occurs only after tasks finish and commit.
- [ ] Leases are released or visibility timeouts expire per broker semantics.
- [ ] Fencing/idempotency protects against stale workers and redeliveries.

### Rollouts and Operations

- [ ] `maxSurge`, `maxUnavailable`, and `minReadySeconds` fit capacity.
- [ ] PDB eviction scope is understood and not used in place of draining.
- [ ] Terminating Pods, hook duration, and forced terminations are monitored.
- [ ] Rollouts are tested under load and with long-lived connections.
- [ ] Runbooks exist for node failures and forced terminations.

## 14. Practice Exercises

### Exercise 1 — Calculating Grace Period

An API needs 6 seconds for endpoint propagation, up to 25 seconds to drain in-flight requests, 4 seconds to flush telemetry/close pools, and a 5-second safety margin. Calculate the minimum grace period. If `preStop` already includes the 6-second propagation wait, should 6 seconds be added a second time?

**Hint:** minimum total is 6 + 25 + 4 + 5 = 40 seconds. Do not add propagation twice if it is already inside hook duration. Choose a configured value with margin and validate against measured p95/p99.

### Exercise 2 — Why Requests Still Reach a Pod After Readiness Turns False

Readiness failed, yet over the next 3 seconds the Pod kept receiving requests. List possible causes and what to inspect.

**Hint:** EndpointSlice/proxy/LB propagation is not yet complete; clients reuse open keep-alive/HTTP2 connections; ingress/service mesh holds upstream pools; consumers fall back to terminating endpoints. Inspect EndpointSlice conditions, proxy logs, and connection behavior.

### Exercise 3 — `preStop` Consumes the Entire Grace Period

A Pod has a 30-second grace period. Its hook calls an admin endpoint that waits indefinitely on the database; containers regularly receive SIGKILL. Fix the design.

**Hint:** drain endpoint must not depend on the database to change state; set short deadlines without infinite retries; checkpoint/release tasks per policy; keep SIGTERM handler as fallback; ensure total hook + app drain + cleanup fits within the grace period.

### Exercise 4 — Long-Lived gRPC Streams

A gRPC stream can last 10 minutes while the grace period is only 60 seconds. Propose how to minimize disruption.

**Hint:** send `GOAWAY`/graceful stop, cap stream lifetime, let clients reconnect/resume using cursors or tokens, checkpoint state outside the Pod, and configure retries/idempotency properly. Do not extend the grace period indefinitely.

### Exercise 5 — Rolling Update and PDB

A Deployment uses `maxUnavailable: 0`, `maxSurge: 1`, and a PDB with `minAvailable: 3`. Old Pods take 45 seconds to drain. Explain the role of each setting and why PDB alone does not ensure requests won't be reset.

**Hint:** `maxSurge`/`maxUnavailable` govern rollout capacity; PDB limits voluntary evictions via the Eviction API; grace/`preStop`/app shutdown handle termination. Requests/connections still require protocol draining and endpoint propagation.

## Key Takeaways

- EndpointSlice removal, `preStop`, and SIGTERM are not a single synchronous event; propagation across proxies/LBs takes time.
- `preStop` runs before the termination signal; the grace countdown has already started and includes hook execution time.
- Readiness false removes a Pod from new traffic selection, but does not close existing connections.
- Applications must drain HTTP, gRPC, WebSockets, and queue consumers themselves; SIGTERM handling is a mandatory fallback.
- Grace period must cover propagation, in-flight work, cleanup, and safety margin; keep internal deadlines shorter than the Pod deadline.
- Hooks must be idempotent, bounded, and never wait indefinitely on dependencies.
- `maxSurge`/`maxUnavailable` govern Rolling Update; PDB protects voluntary evictions and does not replace graceful shutdown.
- Force delete can leave old processes running on nodes; verify ownership and fencing before using it.
- Measure hook/drain duration, endpoint propagation, request resets, and forced terminations to tune configuration.
- Test under real load and with long-lived connections before enforcing termination policies in Production.
