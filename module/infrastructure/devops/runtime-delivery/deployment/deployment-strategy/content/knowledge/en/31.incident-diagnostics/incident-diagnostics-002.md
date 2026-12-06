# Diagnosing Error Spikes During Instance Drain Due to Drain and Timeout Mismatches

During a Rolling Update, Blue-Green, or Canary rollout, systems typically drain old Pods/VMs from the load balancer (LB) before stopping or updating the instances. If drain time, request timeout, idle timeout, graceful shutdown, and termination grace period are not coordinated, errors can spike at the exact moment an instance leaves the pool: requests get reset, gateways return 502/504, clients time out, gRPC streams break, or workers reprocess messages.

A misleading symptom is when an instance is already marked `draining` or has disappeared from the target list, yet requests continue failing for several seconds afterward. This can occur because LBs, proxies, clients, and applications manage different connection layers; endpoint removal does not automatically close already open connections, and a process stopped before in-flight requests finish will produce errors even if health checks were green moments earlier.

This lesson walks through timeline-based diagnostics, distinguishing timeout types, collecting evidence from Kubernetes/cloud LBs/applications/clients, isolating the root cause, and recovering safely. The goal is to pinpoint exactly which layer terminates requests prematurely, why the rollout triggers errors, and how to reconfigure drain/shutdown budgets so the incident does not recur.

## Learning Objectives

After this lesson, learners can:

1. Identify error spikes tied to deregistering/removing instances from an LB.
2. Distinguish deregistration delay, connection drain, request timeout, idle timeout, client timeout, and termination grace period.
3. Build a timeline across LB, EndpointSlice, `preStop`, SIGTERM, application shutdown, and client requests.
4. Use status codes, reset reasons, request durations, and in-flight metrics to isolate the cause.
5. Diagnose cases where LB drain is shorter than requests, processes exit early, or grace periods are exhausted.
6. Inspect HTTP keep-alive, HTTP/2/gRPC, WebSockets, and background workers during drain.
7. Recover a rollout by pausing, preserving capacity, and shifting traffic back to stable targets.
8. Design a timeout hierarchy, idempotent retries, and deadline-bound graceful shutdown.
9. Write post-incident evidence and re-test on Kubernetes or cloud.

## 1. Identifying Drain/Timeout Mismatch Incidents

### 1.1. Common Symptoms

Incidents typically appear during rollouts, scale-in, node drains, instance group replacements, or traffic shifts between Blue and Green. Symptoms include:

- 5xx or timeouts spike right when targets transition to `draining`/`deregistering`.
- Requests succeed on remaining instances but fail on the instance being drained.
- Application logs record client disconnect, broken pipe, connection reset, or canceled requests.
- LB reports target unhealthy/unused while the application still has in-flight requests.
- Pod/VM is stopped before long-running requests complete.
- Container exits with a code typically linked to force kill; logs lack `shutdown completed`.
- gRPC streams/WebSockets close when targets are drained.
- Worker messages are redelivered or side effects show duplicate execution after an instance terminates.
- Error rate spikes in waves per batch, then drops when the rollout is paused or traffic returns to the old pool.

Not every 502/504 is caused by drain. You must correlate timing, target identity, request traces, and lifecycle events. Status codes depend on the product/proxy; for instance, 499 is commonly used by some proxies when the client closes the connection, not a standard HTTP code emitted by all LBs.

### 1.2. Why Do Errors Concentrate at Instance Removal Time?

While an instance is `IN_SERVICE`, the LB selects it for new connections or requests. On deregistration, the LB stops selecting the target per product semantics, but already open connections may remain. Meanwhile, the rollout controller may send a service stop command or delete the Pod. If the application process exits before requests finish, the LB/client observes an upstream reset or timeout.

Conversely, if the LB continues sending new requests while the application has already closed its listener, new requests can also fail. Both situations look similar on dashboards, yet their causes and fixes differ.

### 1.3. Distinguishing Newly Originated Errors from Late-Logged Errors

A request may start before deregistration, while the error log only appears when the client times out or the server closes the socket later. Therefore, do not merely compare error log timestamps against rollout timestamps. Inspect:

- Request start time and end time.
- Initially selected target/instance.
- When the target started draining.
- When the server received SIGTERM or closed its listener.
- Timeouts on LB, proxy, and client sides.
- Trace/span or request ID across layers.

If a request started before target removal and ended afterward with a reset, it is likely a connection drain/shutdown mismatch. If a request started after the app stopped accepting connections yet the LB still routed to the target, investigate propagation or routing state.

## 2. Understanding Timeout Types Properly

### 2.1. There Is No Single Timeout

Systems typically have multiple independent timers:

| Timeout | Owning Component | What It Limits |
| --- | --- | --- |
| Request/application deadline | Application | Maximum time the app allows to process a request/operation |
| Upstream/proxy request timeout | Reverse proxy/API gateway | Time waiting for a backend response per proxy semantics |
| LB idle timeout | Load balancer | Duration a connection has no data transmitted |
| Client timeout/deadline | Client/SDK/browser | Time the caller waits for a response before canceling or timing out |
| Deregistration delay/drain timeout | LB/target group | Time allotted to process existing connections/requests after target removal |
| Keep-alive timeout | Server/proxy/client | Time an idle connection is kept open for reuse |
| Stream/session lifetime | Application/proxy | Maximum duration for long-lived streams/WebSockets/sessions |
| `preStop` duration | Kubernetes lifecycle hook | Time the hook runs before kubelet sends the termination signal |
| `terminationGracePeriodSeconds` | Kubernetes Pod | Total graceful termination window, including `preStop` duration |
| Service stop timeout | systemd/service supervisor | Time waiting for process stop before forced termination |

Names and semantics vary by platform. Read the actual configuration and verify behavior rather than relying solely on field names.

### 2.2. Request Timeout Differs from Idle Timeout

Request timeout typically bounds waiting for a response or a request operation. Idle timeout bounds the period with no bytes passing over the connection. A streaming request can run for a long time while remaining active if it sends data regularly; conversely, a hung request sending no bytes can be closed by idle timeout even if total elapsed time is not long.

For HTTP/2/gRPC, multiple streams can share a single TCP connection. An idle/connection timeout can affect multiple streams; check timeouts at both connection and stream layers.

### 2.3. Deregistration Delay Is Not a Request Deadline

Deregistration delay is the window the LB grants a removed target to handle existing connections per LB policy. It does not set a business processing limit inside the application, nor does it guarantee all requests will finish. When the delay expires, the LB may close connections or transition the target state depending on the product; the application must still enforce its own deadline and graceful shutdown.

If valid requests can run for 120 seconds while drain timeout is only 30 seconds, requests risk being cut off when the target is removed. If drain timeout is 300 seconds while the Pod is only allowed 30 seconds of graceful termination, the process can still be killed before the LB finishes draining.

### 2.4. Client Timeout and Server Completion Can Diverge

A client timeout does not prove the server aborted the operation. The server may have already committed side effects even though the response never reached the client. A client retrying a non-idempotent operation can create duplicate orders, payments, or jobs.

For operations with side effects:

- Use a stable idempotency key across retries.
- Persist operation state so callers can query the outcome after a timeout.
- Check commit status before retrying.
- Do not infer "failure" solely from the client not receiving a response.

## 3. Timeline of an Instance Removal

### 3.1. General Timeline

A rollout can produce the following milestones:

1. Rollout controller asks the LB to deregister the target or Kubernetes starts deleting the Pod.
2. LB/EndpointSlice updates routing state; proxies take time to receive the change.
3. Application enters drain, sets readiness to false, and stops accepting new work.
4. Existing connections continue processing within drain/request/session limits.
5. `preStop` completes; kubelet sends SIGTERM to the process.
6. Application graceful shutdown waits for in-flight requests/streams/tasks to finish and closes resources.
7. Process exits; if the grace deadline expires beforehand, the process may be force-killed.
8. LB confirms the target is fully drained; rollout controller updates/installs the artifact or proceeds to the next batch.

These activities can run in parallel, and exact ordering depends on controller, LB, and runtime integration. Always record the actual timeline instead of assuming every step is strictly sequential.

```mermaid
sequenceDiagram
    participant R as Rollout Controller
    participant LB as Load Balancer
    participant K as Kubernetes / Host
    participant A as Application
    participant C as Client
    C->>LB: Request starts
    LB->>A: Forward to target
    R->>LB: Deregister target
    LB->>LB: Stop selecting target for new flows
    Note over LB,A: Existing connections may continue
    R->>K: Delete Pod / stop instance
    K->>A: preStop / drain signal
    A->>A: Readiness false, stop accepting new work
    A-->>C: Complete response if within deadline
    K->>A: SIGTERM
    A->>A: Drain in-flight and cleanup
    alt Exits before grace deadline
        A-->>K: Process exit
    else Grace deadline expires
        K->>A: Force termination
        A--xC: Connection may reset/timeout
    end
```

The diagram illustrates one flow. In practice, EndpointSlice propagation, LB deregistration, and hooks can occur concurrently. The Pod grace countdown starts when termination is requested and includes `preStop` duration.

### 3.2. Timeline Data to Collect During an Incident

Record UTC timestamps for at least:

| Milestone | Source | Data to Collect |
| --- | --- | --- |
| `t_release` | CI/CD/GitOps | Release ID, commit, artifact digest, stage/batch |
| `t_deregister_requested` | Rollout/LB API | Target ID, request ID, desired state |
| `t_target_draining` | LB | Actual health/target state |
| `t_endpoint_not_ready` | Kubernetes | Pod conditions, EndpointSlice conditions |
| `t_prestop_start/end` | Kubelet/application | Hook duration and exit result |
| `t_sigterm` | Application/host | Signal received, shutdown started |
| `t_last_new_request` | App/proxy | Last new request reaching the target |
| `t_last_inflight_end` | Application | Last in-flight request/stream/task completion |
| `t_process_exit` | Runtime/systemd | Exit code, signal, duration |
| `t_drain_complete` | LB | Target state after drain |
| `t_error_start/end` | LB/client/app | Error window and error class |

Not every platform provides all milestones. Explicitly note which sources are missing and use correlated logs/traces to estimate; do not fabricate assumed timestamps.

## 4. Common Timeout Mismatch Patterns

### 4.1. LB Drain Shorter Than Running Requests

**Symptom:** long requests fail when targets leave the pool; short requests still succeed. Errors appear near the end of the deregistration delay.

**Mechanism:** the LB grants existing connections only a short drain window. Valid requests are still running when the drain deadline expires; the LB/proxy closes the connection or stops maintaining the target, causing clients to receive resets/5xx/timeouts.

**Evidence:** request duration exceeds drain timeout; error timestamps align with the drain deadline; active connection/in-flight counts remain high at `drain complete`; application logs do not record a completed response.

**Fix:** set reasonable request deadlines, increase drain timeout if platform and capacity permit, or offload long tasks to async processing. For streaming, define heartbeats/max stream lifetime and reconnect/resume. Do not set infinite timeouts to hold unbounded requests.

### 4.2. Application Stops Before LB Stops Sending Requests

**Symptom:** new requests arrive at the target after the listener has closed; app or LB logs `connection refused`, upstream reset, or fluctuating target health.

**Mechanism:** the app receives SIGTERM/closes its listener before deregistration/endpoint propagation finishes. The LB or proxy still holds stale routing state or upstream connection pools still pick the target.

**Evidence:** `t_process_exit` or `t_listener_closed` is earlier than `t_last_new_request`; EndpointSlice/LB state updates late; request start time occurs after the app entered drain.

**Fix:** initiate deregistration/mark unready early enough; use `preStop`/drain endpoints to notify the app; wait for a measured propagation buffer; keep the process alive while proxies stop sending new requests. Inspect integration between cloud LB, ingress/service mesh, and Pod termination.

### 4.3. Pod Grace Period Shorter Than Total Shutdown Budget

**Symptom:** container is terminated with SIGKILL/exit 137, shutdown logs are cut off, worker tasks redeliver, or requests reset after a fixed interval.

**Mechanism:** `terminationGracePeriodSeconds` is the total time from when Pod termination starts and includes `preStop`. If the hook waits 20s, app drain needs 30s, and cleanup needs 5s, but grace is only 30s, the app lacks sufficient time.

**Evidence:** hook duration consumes most of the grace period; `shutdown started` appears without `shutdown completed`; Pod events record grace period expired or forced container kill.

**Fix:** recalculate the total budget, bound the hook, set the app deadline below Pod grace, and keep a safety margin. Check whether PID 1 receives/forwards SIGTERM.

### 4.4. LB Drain Longer Than Process Lifetime Allowance

**Symptom:** the LB still reports the target as draining while the process has already exited or been force-killed; remaining requests reset near Pod/VM stop time.

**Mechanism:** deregistration delay is configured long, but Pod grace or systemd stop timeout is shorter. The LB waits for the target to drain; the runtime does not wait for the LB and terminates the process on its own deadline.

**Evidence:** `t_process_exit` is earlier than `t_drain_complete`; target state is still draining when the app logs shutdown complete/connection reset; grace deadline or `TimeoutStopSec` is smaller than the drain window.

**Fix:** align LB drain with application shutdown and host/Pod grace. Alternatively, have the app proactively finish/close protocol connections earlier within a defined budget before exiting. Do not merely raise LB timeout if the runtime still force-kills early.

### 4.5. Client Timeout Shorter Than Server Operation

**Symptom:** client reports timeout, while server logs show the operation completed afterward; retries create duplicate transactions or jobs.

**Mechanism:** client gives up waiting before the application deadline expires. The server continues executing side effects; a second retry runs concurrently or afterward.

**Evidence:** the same business key has multiple request IDs; server completion timestamp is after client timeout; provider/database records a successful operation.

**Fix:** standardize the deadline hierarchy, propagate cancellation where possible, and use idempotency keys and operation status. Long tasks should return 202 + operation ID instead of holding HTTP requests open.

### 4.6. Idle Timeout Cuts Long Streams or Connections

**Symptom:** WebSocket/gRPC streams or streaming requests close after a nearly fixed interval even though the application request deadline has not expired.

**Mechanism:** LB/proxy/client idle timeout is shorter than periods with no data; streams do not send heartbeats/keepalives or timeouts across layers are incompatible.

**Evidence:** connections close after a nearly fixed idle period; the app has no processing errors; proxy/LB logs indicate idle timeout/reset; streams with long silent intervals are disproportionately affected.

**Fix:** configure appropriate heartbeats/keepalives, adjust idle timeouts per policy, and bound max stream/session lifetime. Check both traffic directions and timeouts at every hop.

### 4.7. Keep-Alive Connections Stay Alive After Target Removal

**Symptom:** some new requests still reach a draining instance even though the LB stopped opening new connections.

**Mechanism:** proxies/clients reuse established connections; deregistration usually does not tear down all existing connections. HTTP/2 can also multiplex multiple streams over the same connection.

**Evidence:** new requests use an old connection ID/HTTP2 connection; target state is draining while active connections remain; connection lifetime spans past deregistration time.

**Fix:** use protocol-aware drain, stop accepting new streams/send GOAWAY when appropriate, set keep-alive/max connection age, and let clients reconnect. Check sticky session and upstream connection pool semantics.

### 4.8. Retry Storms Amplify Errors Beyond the Initial Cause

**Symptom:** a small rate of reset requests leads to a surge in request rate, 429/5xx downstream, and errors spreading to Stable.

**Mechanism:** clients, SDKs, gateways, and services all retry independently; backoff lacks jitter or retries are unbounded. One request failing due to drain multiplies into many attempts.

**Evidence:** attempt count/request ID ratio rises; retry rate spikes in sync with drain; downstream QPS exceeds baseline; multiple requests share the same business key.

**Fix:** enforce a global retry budget, exponential backoff + jitter, retryable error classification, deadlines, and idempotency. Avoid simultaneous uncoordinated retries at every layer without a shared budget.

### 4.9. Symptoms Differ by Deployment Strategy

| Strategy | When Drain Errors Typically Appear | Characteristic Risks | Priority Evidence |
| --- | --- | --- | --- |
| **Recreate** | When the entire old pool stops and the new pool is not ready, or failover/cutover ends too early | May leave zero healthy targets; downtime and errors cluster in a clear window | Pool stop/start timestamps, healthy target count, startup/readiness, synthetic success, and recovery duration |
| **Rolling Update** | Each time a Pod/VM is removed from the pool or when the next batch begins | Repeated small waves of errors; oversized batches overload remaining capacity | Errors by target/version/batch, EndpointSlice/LB state, drain duration, in-flight count, and headroom |
| **Blue-Green** | When shifting routing from Blue to Green or holding Blue during the rollback window | Old connections may remain on Blue; Green may lack warmup/capacity; rollback may face data incompatibility | Actual traffic distribution, sticky/keep-alive connections, health/capacity of both pools, cutover/cutback timeline, and schema compatibility |
| **Canary** | When candidate weight increases or when decreasing weight/removing candidate after a gate fails | Candidate carries small traffic yet shared dependencies are affected; retries can spill into Stable | Candidate-vs-Stable error/latency, actual weight, sample count, shared dependency saturation, and retry rate |

Recreate may use standby/failover pools so it does not always incur downtime; Blue-Green and Canary can also have long-lived connections persisting after routing changes. Strategy names do not define timeout semantics: inspect the actual LB, proxy, and application.

## 5. Layer-by-Layer Diagnostic Procedure

### 5.1. Step 1 — Scope the Impact and Stop Spread

Before deep investigation:

1. Identify release ID, batch, strategy, and affected targets/Pods/VMs.
2. Pause the rollout or stop increasing Canary weight.
3. Maintain sufficient healthy capacity; if needed, scale up Stable or add verified targets.
4. Do not delete logs, mass-restart, or force-delete stateful instances.
5. If regression is severe, shift traffic back to the stable pool/version per runbook.
6. Save dashboard snapshots, event timelines, and sample traces before retention expires.

The initial goal is reducing impact and preserving evidence. Do not proceed to the next batch before verifying the current batch drained safely.

### 5.2. Step 2 — Classify Errors by Source

Group errors into:

- **Client-side:** timeout, cancellation, connection reset, retry.
- **LB/proxy:** target reset, no healthy upstream, 502/503/504, idle timeout.
- **Application:** panic/crash, shutdown deadline, listener closed, request canceled.
- **Platform:** Pod termination, SIGKILL, OOM, node shutdown, endpoint propagation.
- **Dependency:** DB pool exhausted, downstream timeout, queue lag, or throttling.
- **Business:** duplicate operation, payment mismatch, incomplete workflow.

A single request may appear in multiple groups. Use trace/request IDs and timestamps to find the first layer originating the error, not just the last layer returning a status code.

### 5.3. Step 3 — Compare Error Timing Against the Drain Lifecycle

Build a timeline for at least one successful request and one failed request on the same target. Mark:

- Request start/end.
- Target deregister request/actual state.
- Pod readiness/EndpointSlice change.
- `preStop` start/end.
- SIGTERM/listener close.
- Grace/drain timeout expiry.
- Client timeout/retry.

If errors cluster at a fixed deadline, inspect the corresponding timeout. If errors begin right when readiness turns false but before SIGTERM, inspect routing/connection reuse. If errors begin after SIGTERM, inspect application shutdown behavior.

### 5.4. Step 4 — Inspect LB and Routing

Verify:

- When target deregistration was requested and when it was confirmed.
- Whether actual target state is healthy, draining, unused, or unhealthy.
- Where drain/deregistration delay is configured.
- Whether the LB stops new requests while keeping existing connections.
- How sticky sessions, HTTP/2, WebSockets, or connection pools behave.
- Whether health checks failed before the rollout initiated deregistration.
- Whether proxies/service mesh have separate timeouts differing from the external LB.

Do not treat a successful deregister API response as proof that drain is complete. Poll target state and cross-check access logs/active connections.

### 5.5. Step 5 — Inspect Application and Runtime

Collect:

- `preStop` hook duration/result.
- Readiness/draining state transitions.
- SIGTERM received timestamp.
- In-flight request/stream counts at shutdown.
- Listener close and graceful server shutdown logs.
- Process exit code/signal.
- Pod grace or systemd `TimeoutStopSec`.
- Worker poll/lease/checkpoint/ack state.

If the app does not log receiving SIGTERM, check PID 1, shell wrappers, process supervisors, and container entrypoints. If the hook waits on external dependencies, check the hook's timeout and fallback path.

### 5.6. Step 6 — Audit the Timeout Hierarchy

List actual timeouts at every hop rather than relying on outdated documentation:

| Hop | Current Value | Verification Source | Can It Cut the Request? |
| --- | --- | --- | --- |
| Client/SDK | Record measurement/config | Client config/log | Yes |
| API gateway/edge proxy | Record measurement/config | Gateway config/log | Yes |
| External LB | Drain, idle, request timeout | LB config/target log | Yes |
| Ingress/service mesh | Upstream/read/stream timeout | Proxy config/access log | Yes |
| Application server | Request/keep-alive/shutdown deadline | App config/log | Yes |
| Pod/host supervisor | Grace/stop timeout | Pod spec/systemd event | Yes |
| Dependency | DB/HTTP/queue timeout | Client library config | Yes |

When multiple timeouts exist, determine the earliest deadline capable of terminating the request/connection. That is usually what triggers the error, though retries and cancellations can generate additional requests.

### 5.7. Step 7 — Inspect Dependencies and Side Effects

A drain mismatch can trigger a retry storm that overloads databases/caches/external APIs. Check:

- DB connection pool, lock waits, transaction timeouts.
- Downstream latency, 429/5xx, and retry counts.
- Queue depth, visibility timeout, redelivery, and DLQ.
- Idempotency records and business operation states.
- Payment/order/inventory reconciliation.
- Cache/session state after instance removal.

If the client timed out while the server committed, perform reconciliation before allowing bulk retries.

## 6. Tools and Commands for Collecting Evidence

### 6.1. Kubernetes Pod Lifecycle

Reference read-only commands:

```bash
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production logs <pod-name> -c api --since=30m
kubectl -n production logs <pod-name> -c api --previous
```

Check:

- `deletionTimestamp` and `terminationGracePeriodSeconds`.
- Container state, exit code, reason, and restart count.
- Lifecycle hooks and related events.
- Readiness/liveness/startup probe transitions.
- Logs for `drain started`, `SIGTERM received`, `shutdown completed`.
- `OOMKilled`, Error, or signal-induced exit.

`--previous` is only useful if the container restarted and the runtime still retains logs from the previous container. Do not assume old logs are always available.

### 6.2. EndpointSlice and Service Routing

```bash
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml

kubectl -n production get svc orders-api -o yaml
kubectl -n production get endpoints orders-api -o wide
```

Cross-check endpoint conditions such as `ready`, `serving`, and `terminating` alongside Pod labels/targets. An EndpointSlice update does not prove ingress, service mesh, or cloud LB has received the change; inspect logs and target states at those layers.

### 6.3. Deployment Rollout State

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production rollout history deployment/orders-api
kubectl -n production get deployment,replicaset,pods -l app=orders-api -o wide
kubectl -n production describe deployment orders-api
```

Collect revisions, desired/available replicas, `maxSurge`, `maxUnavailable`, terminating Pods, and batch start times. Rollout status `complete` does not prove zero request resets; correlate with SLIs and traces.

### 6.4. Cloud Load Balancers

For cloud LBs, gather from the provider's official console/API/CLI:

- Target ID, target group/backend pool, and zone.
- Deregistration request/target state transitions.
- Deregistration delay/connection draining config.
- Health check results and unhealthy reasons.
- Access logs, connection logs, or request traces if available.
- Idle timeout, backend request timeout, and client-facing timeout.
- Sticky session, HTTP/2, WebSocket, and slow-start settings.

State names and log fields differ across AWS, Azure, Google Cloud, and self-managed LBs. Do not apply a single generic CLI or assume identical semantics across providers.

### 6.5. Application/Proxy Metrics

Recommended metrics:

| Metric | Used to Diagnose |
| --- | --- |
| `inflight_requests` | Requests still running when drain begins |
| `active_connections` | Open connections by target |
| `request_duration_seconds` | Whether long requests exceed drain/deadline |
| `drain_duration_seconds` | Time from drain start to complete |
| `shutdown_duration_seconds` | Time from SIGTERM to process exit |
| `new_requests_during_drain_total` | New requests still arriving after drain starts |
| `connection_reset_total` | Resets by direction/reason if instrumented |
| `client_disconnect_total` | Client closes connection before response |
| `forced_termination_total` | Processes force-killed/grace expired |
| `retry_attempts_total` | Retries increasing due to cut requests |
| `queue_redelivery_total` | Messages redelivered after worker shutdown |

Use controlled-cardinality labels such as service, version, zone, target group, and error class. Detailed request IDs, connection IDs, and Pod UIDs belong in logs/traces rather than metric labels if cardinality grows high.

## 7. Protocol-Specific Error Analysis

### 7.1. HTTP/1.1 Keep-Alive

A single TCP connection can serve sequential requests. When a target starts draining, in-flight requests can finish, yet subsequent requests on an already open connection may still arrive if clients/proxies reuse connections.

Check:

- Does the LB/proxy stop opening new connections or also stop requests on old connections?
- Does the server return `Connection: close` or limit keep-alive when draining?
- Does the client retry requests after a reset?
- Are connection max age/idle timeouts appropriate at each hop?

Do not close sockets immediately on SIGTERM if active handlers can complete within the deadline. Equally, do not hold connections indefinitely; set drain limits and retry semantics.

### 7.2. HTTP/2 and gRPC

HTTP/2 multiplexes many streams onto one connection. When a server or proxy closes a connection ungracefully, multiple RPCs can be impacted at once.

Check:

- Is GOAWAY sent when the server drains?
- Do clients stop creating new streams and reconnect?
- Do running RPCs have their own deadlines?
- Do long streams support checkpoint/resume?
- Do proxies hold HTTP/2 upstream connection pools to old targets?

Use the framework's graceful stop API if available; set max stream lifetimes and deadlines so Pods/VMs are not held indefinitely. RPC retries with side effects require idempotency.

### 7.3. WebSockets and Long-Lived TCP Sessions

LB deregistration does not necessarily close open WebSocket/TCP sessions. A session can outlive drain timeout if the LB holds the connection, or be abruptly severed when the timeout expires.

Design should include:

- Close frames/notifications before termination.
- Client reconnect with backoff/jitter.
- Session state stored outside the instance if resume is needed.
- Max session lifetime and heartbeats.
- Metrics for remaining sessions during drain.

### 7.4. Background Workers/Queues

Removing an instance from an HTTP LB does not stop queue pollers. If a worker is terminated mid-processing, the broker may redeliver the message after visibility timeout/lease expiry.

Check:

- Does the worker stop polling new messages on drain?
- Do current tasks have checkpoints/lease extensions?
- Is ack performed only after committing side effects?
- Is visibility timeout longer than the processing budget or properly extended?
- Is duplicate delivery idempotent?
- Do DLQ/redeliveries spike at rollout time?

HTTP request errors and worker redeliveries can be two manifestations of the same lifecycle mismatch, though separate dashboards/traces are needed to prove it.

## 8. Recovering an Ongoing Incident

### 8.1. Pause and Preserve Capacity

When an error spike occurs during a rollout:

1. Pause the batch or Canary promotion immediately.
2. Prevent automation from deregistering additional targets.
3. Identify failing targets and remaining stable targets.
4. Preserve/restore sufficient healthy capacity; scale up Stable if needed and quota allows.
5. Verify actual LB target state and routing.
6. Do not terminate instances holding in-flight requests/tasks without a containment plan.

### 8.2. Choosing Appropriate Containment

| Situation | Containment |
| --- | --- |
| New candidate causes errors | Set candidate weight to 0 or remove candidate via safe drain |
| Old targets terminated too early | Pause termination, retain more healthy targets, or increase surge capacity |
| LB still routes to closed app | Fix routing/deregister state, verify propagation before stopping processes |
| Drain timeout too short | Pause rollout, adjust timeout after checking capacity and platform semantics |
| Retry storm | Reduce retries/concurrency, enable backoff/jitter, and protect downstream |
| Worker redelivery/duplicate side effects | Pause consumer/replay, preserve DLQ, and run reconciliation |
| Unclear data compatibility | Keep state stable, do not hastily roll back destructive migrations |

### 8.3. Roll Back or Roll Forward?

Rolling back code can be safe if schema/config/messages remain compatible. If the candidate already wrote data in a new format, published new events, or ran a destructive migration, reverting to old code can worsen errors.

Before rolling back:

- Verify schema and data compatibility.
- Check requests that timed out yet may have committed.
- Reconcile payments/orders/side effects.
- Check published queue messages and consumer versions.
- Shift routing following proper drain protocols.
- Measure time until SLOs and business workflows recover.

If rollback is unsafe, use containment and roll-forward/adapter/reconciliation per runbook.

### 8.4. Do Not Force-Delete to Hide Drain Errors

Force-deleting Pods/VMs forfeits graceful shutdown, can leave old processes running on nodes, or cause split-brain with workers/stateful services. Use it only after verifying ownership/fencing with a clear operational reason. Drain errors must be solved through proper lifecycle/timeout/routing, not by bypassing termination.

## 9. Setting Up a Proper Timeout Hierarchy

### 9.1. Design Principles

Timeouts must be designed per request/connection class rather than copying one number across every layer. A reference relationship for typical HTTP requests is:

\[
T_{app\ deadline} < T_{proxy/LB\ request} < T_{client\ deadline}
\]

The application finishes processing before the proxy/LB gives up waiting; the client waits slightly longer to allow reasonable response transit to receive the server's result. This ordering is a reference, not a rigid rule for every architecture; account for gateway timeouts, retries, streaming, and deadline propagation.

For drain/shutdown:

\[
T_{app\ drain} \ge T_{max\ allowed\ in-flight} + T_{cleanup}
\]

\[
T_{pod\ grace} \ge T_{preStop} + T_{app\ drain} + T_{safety}
\]

`T_preStop` already includes any propagation wait executed inside the hook. Do not double-count the same wait window. If the LB must hold connections until requests finish, drain deadlines must cover valid requests or the app/proxy must proactively close protocol connections cleanly before the deadline.

### 9.2. Example Shutdown Budget Calculation

Suppose:

- `preStop` calls the drain endpoint and waits for propagation: max 8 seconds.
- Longest allowed in-flight request: 25 seconds from when application drain begins.
- Cleanup/telemetry flush: 4 seconds.
- Safety margin: 8 seconds.

Minimum Pod grace under this model:

\[
8 + 25 + 4 + 8 = 45\text{ seconds}
\]

You may choose 55 or 60 seconds if rollout/capacity allows. Measure actual p95/p99 drain durations and verify the application deadline does not exceed the time remaining after the hook.

### 9.3. Example Request Hierarchy

A hypothetical configuration:

| Layer | Hypothetical Timeout | Role |
| --- | ---: | --- |
| Application request deadline | 20 seconds | Stop processing operations exceeding budget |
| Ingress/proxy upstream timeout | 25 seconds | Bounded wait for backend |
| External LB request timeout | 30 seconds | Covers proxy/backend response per product semantics |
| Client deadline | 35 seconds | Allows receiving response plus network margin |

These numbers illustrate ordering only; idle timeout, keep-alive timeout, and deregistration delay are separate settings not shown in this request deadline table. Verify whether the actual gateway/LB has a request-style timeout or only idle/connection timeouts.

### 9.4. Drain Timeout for Long Requests

If requests exceed the drain budget:

- Cap request deadlines if business requirements allow.
- Move long tasks to async jobs and return an operation ID.
- Use chunking/checkpointing/resume for uploads/exports/streams.
- Isolate long-lived traffic to a pool with its own lifecycle if needed.
- Configure LB drain long enough for allowed durations and match runtime grace accordingly.

Do not set an infinite drain timeout. One hung connection can hold resources and prevent rollouts from ever completing.

### 9.5. Timeouts for Workers

For queue consumers, processing timeout, visibility timeout/lease, shutdown grace, and retry policies must align. If processing can be lengthy, workers need heartbeats/lease extensions and checkpoints. On drain, stop accepting new tasks, complete or checkpoint current tasks, and ack/release per semantics. Do not ack early just to speed up rollouts.

## 10. Reference Configuration on Kubernetes

### 10.1. Deployment with `preStop` and Grace Period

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
          image: registry.example.com/commerce/orders-api@sha256:<verified-digest>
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
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain?wait=5s
                port: http
```

This example assumes `/internal/drain` sets readiness to false, stops accepting new work, and waits a bounded propagation period. `terminationGracePeriodSeconds: 60` is the total duration, including the 5-second hook; the app has roughly the remaining time to handle SIGTERM and cleanup. Actual values must reflect request durations, proxy propagation, and rollout capacity.

### 10.2. Common Configuration Mistakes

- `preStop` sleeps for a long time without changing readiness or drain state.
- Hook waits on a dependency without a timeout and exhausts the grace period.
- App closes its listener immediately upon SIGTERM while the LB still routes traffic.
- Grace period is shorter than the request/stream deadline.
- Readiness only checks whether the port is open, reporting Ready before initialization finishes.
- Liveness fails during drain and restarts the container mid-request.
- `maxUnavailable` is too large, leaving remaining capacity unable to handle traffic.
- `maxSurge` lacks quota, preventing the candidate from becoming Ready before old Pods are deleted.

### 10.3. Readiness and Liveness Have Different Roles

Readiness false removes the Pod from ready endpoints for new traffic per Service semantics, but does not close existing connections. Liveness should only evaluate whether the process can keep running; do not use liveness to reflect drain state. The application still needs protocol-aware graceful shutdown.

## 11. Examples on VMs/Cloud Load Balancers

### 11.1. Target Group Procedure

For an LB with a target group/backend pool, the conceptual flow is:

1. Send target deregistration and record the request ID.
2. Poll target state until the LB confirms draining/stopped selecting target for new flows.
3. Monitor active connections/in-flight requests if exposed by the platform.
4. Allow the application to complete requests/tasks within its deadline.
5. Only stop the service/terminate the VM after drain completes or policy timeout triggers.
6. Update artifact, start, and verify local readiness.
7. Re-register target; wait for health checks to pass and warmup if applicable.

A successful API response may only acknowledge receipt of the request. Actual state transitions must be polled/observed.

### 11.2. Differences Across Cloud Providers

AWS, Azure, Google Cloud, and self-managed LBs use different names and behaviors for deregistration delay, connection draining, idle timeout, health checks, and target states. When investigating, save a config snapshot from the incident window. Do not infer timeouts from provider defaults or staging environments if production uses different settings.

### 11.3. Nginx/HAProxy/Service Mesh

If multiple proxy layers exist, map the full path:

```text
Client -> Edge LB -> Ingress/Reverse Proxy -> Service Mesh -> Application
```

Each layer can have its own upstream timeout, idle timeout, keep-alive pool, and graceful reload. One layer stopping routing to a target does not mean downstream layers closed their connections. Identify the first layer emitting resets/timeouts via access logs, upstream timings, and traces.

## 12. Reproduction Testing and Verifying the Fix

### 12.1. Controlled Reproduction

In staging or a comparable test environment:

1. Run at least two instances behind an LB.
2. Create test endpoints with 10s, 30s, and 60s processing times, tagged with trace/request IDs.
3. Send steady traffic along with keep-alive/HTTP2 connections.
4. Start deregistering one target while requests are in flight.
5. Observe target state, app drain, SIGTERM, and client responses.
6. Test varying drain/grace/request timeouts to reproduce the failure.
7. Save logs, metrics, traces, and UTC timeline.

Do not create test endpoints with production side effects or use real sensitive data.

### 12.2. Test Matrix

| Test | Condition | Result to Verify |
| --- | --- | --- |
| D-01 | Request shorter than drain timeout | Request completes, no reset |
| D-02 | Request close to drain timeout | Outcome follows deadline, not cut outside policy |
| D-03 | Request longer than drain timeout | Clear cancellation/async/resume, no duplicate side effects |
| D-04 | App shutdown close to grace deadline | Process exits gracefully, no force kill |
| D-05 | LB still routes within propagation window | App still handles requests per policy or rejects cleanly |
| D-06 | Open keep-alive/HTTP2 streams | Drain/GOAWAY/reconnect behaves properly |
| D-07 | Long WebSocket/TCP sessions | Client receives close/reconnect/resume per contract |
| D-08 | Worker processing a message | Checkpoint/ack/lease and redelivery are safe |
| D-09 | Client retries after timeout | Idempotency prevents duplicate side effects |
| D-10 | Telemetry is stale | Rollout Hold/Unknown, does not promote |

### 12.3. Pass Criteria After Fixing

- No out-of-policy new requests reach targets after drain propagation.
- Valid in-flight requests complete or cancel cleanly before deadlines.
- Zero SIGKILL/forced terminations in normal tests.
- Error/timeout rates do not exceed rollout budgets.
- Queue redeliveries and duplicate side effects remain within policy, with reconciliation.
- Rollouts halt promptly when health/telemetry is untrustworthy.
- Rollback/recovery meets RTO and business invariants.

## 13. Symptom-to-Cause Reference Table

| Symptom | Possible Cause | Distinguishing Evidence | Action |
| --- | --- | --- | --- |
| 502/reset right when Pod terminates | App closed listener before LB stopped routing | New requests arrive after SIGTERM | Mark unready/deregister early, propagation wait |
| Long requests fail after fixed interval | Drain/request timeout too short | Request duration near drain deadline | Align deadlines or use async/chunking |
| Exit 137 during drain | Pod grace expires before shutdown | Hook/app drain duration exceeds grace | Right-size budget, shorten hook, fix PID 1 |
| Target draining long, Pod already exited | LB drain longer than runtime grace | `t_process_exit` before `t_drain_complete` | Align LB and runtime lifecycles |
| Client timeout while DB commits | Client deadline shorter than operation | DB record exists but response missing | Idempotency/status/reconciliation |
| Multiple gRPC streams fail together | HTTP/2 connection closed abruptly | Multiple streams share connection ID | GOAWAY/graceful stop/reconnect |
| WebSocket disconnects periodically | Idle/max connection timeout | Close time aligns with timeout | Heartbeat, session lifetime/resume |
| Queue redeliveries spike | Worker dies before ack/checkpoint | Visibility timeout aligns with process exit | Worker drain/idempotency/checkpoint |
| Errors spread to Stable | Retry storm/shared dependency saturation | Retry QPS and DB/queue saturation rise | Retry budget, backoff, concurrency limit |

## 14. Runbook: Drain/Timeout Mismatch Incident

| Step | Action | Evidence to Save |
| --- | --- | --- |
| 1. Detect | Confirm whether error spike aligns with rollout/target removal | Release ID, targets, error window |
| 2. Contain | Pause batch/Canary, preserve healthy capacity | Controller state, target list, traffic weights |
| 3. Preserve | Save dashboards, logs, traces, LB config, and Pod spec | Evidence snapshot, UTC timestamps |
| 4. Timeline | Correlate deregister, endpoints, hook, SIGTERM, process exit, and client timeout | Lifecycle timeline |
| 5. Classify | Identify request reset, idle timeout, app crash, dependency, or retry storm | Status/reset reason, traces, metrics |
| 6. Compare | Compare actual timeouts across client/LB/proxy/app/runtime | Timeout matrix and config revisions |
| 7. Recover | Shift traffic to Stable or safely roll forward/roll back | Recovery duration, SLOs, data checks |
| 8. Verify | Run synthetic/long-request/worker tests | Test reports and reconciliation |
| 9. Prevent | Fix timeout hierarchy, drain hook, and rollout gate | Change record, review/approval |
| 10. Close | Record root cause, impact, and action owners | Incident report and evidence bundle |

### 14.1. Incident Closure Criteria

Close the incident only when:

- Error rate and latency are back within SLO across the defined observation window.
- Healthy capacity covers peak demand.
- No targets/Pods remain in abnormal drain states.
- Timed-out requests that may have committed are reconciled.
- Queue redeliveries/DLQ and duplicate side effects are resolved.
- Timeout/drain fixes are tested in an appropriate environment.
- Remaining action items have owners and deadlines.

### 14.2. Evidence and Root Cause Conclusions

The root cause report should distinguish:

- **Confirmed:** proven by timelines/logs/configs/traces.
- **Contributing factor:** worsened the incident without being the initial trigger.
- **Hypothesis:** requires additional testing/data to confirm.
- **Unknown:** insufficient telemetry or retention expired.

Example conclusion: "Export requests have a p99 of 42 seconds, while the LB deregistration delay was 30 seconds. Error traces ended right at the drain deadline while the app still had in-flight requests. The 60-second Pod grace period was not the primary trigger; non-idempotent retries generated duplicate jobs. We paused the rollout, moved exports to async, and added drain tests." Use a similar conclusion only when backed by actual data.

## 15. Prevention Checklist

### Timeouts and Lifecycle

- [ ] Maintain a timeout inventory across client, gateway, LB, proxy, app, dependencies, and runtime.
- [ ] Distinguish request timeout from idle timeout and deregistration delay.
- [ ] Application deadline sits within the designed request budget.
- [ ] Drain covers valid requests/streams or provides cancellation/resume.
- [ ] `preStop` is bounded and grace period covers hook + app drain + cleanup + margin.
- [ ] PID 1 receives SIGTERM and shutdown handler has a deadline.
- [ ] LB drain, Pod grace, and systemd stop timeout are tested together.

### Traffic and Protocols

- [ ] Target state is verified after deregistration, not inferred solely from API responses.
- [ ] Endpoint/ingress/service mesh propagation is measured.
- [ ] HTTP keep-alive and HTTP/2/gRPC have graceful drain.
- [ ] WebSocket/TCP sessions have close/reconnect/resume policies.
- [ ] Sticky sessions and upstream connection pools are accounted for.
- [ ] Worker queues stop polling, checkpoint, and ack/release per semantics.

### Reliability and Evidence

- [ ] Retry budget/backoff/jitter and idempotency are defined.
- [ ] Metrics track in-flight, active connections, drain duration, and forced terminations.
- [ ] Logs/traces capture release ID, target ID, request ID, and UTC timestamps.
- [ ] Test long requests, timeout mismatches, and forced termination in staging.
- [ ] Rollback/roll-forward includes data compatibility and reconciliation.
- [ ] Rollout Holds when telemetry is stale or drain state is unverified.

## 16. Practice Exercises

### Exercise 1 — Finding Which Timeout Cut the Request

An export request can run for 50 seconds. LB deregistration delay is 30 seconds, app shutdown deadline is 45 seconds, and Pod grace period is 60 seconds. During rollouts, requests frequently reset near the 30-second mark. Identify the most likely cause and propose two fixes.

**Hint:** the LB drain deadline is shorter than valid requests, so connections may be terminated before the app finishes. You can adjust drain/request budgets if capacity permits, or move exports to async/chunked/resumable execution. Check actual LB semantics before altering config.

### Exercise 2 — Process Exits Before LB Drain Completes

The LB takes 90 seconds to drain, but the Pod has `terminationGracePeriodSeconds: 40`. Logs show SIGTERM at second 8 and process exit at second 40 while the target is still `draining`. Explain the timeline and propose changes.

**Hint:** the runtime terminates the process before the LB completes drain. Recalculate `preStop + app drain + cleanup + margin`, align Pod grace with drain behavior, or have the app close connections/requests cleanly earlier. Do not only increase LB delay.

### Exercise 3 — Client Timeout After Operation Committed

Client times out after 5 seconds; the server commits the order at second 7. The client retries with a new request ID and creates a second order. Identify the gaps and fixes.

**Hint:** client deadline is shorter than the operation and lacks a stable idempotency key. Use idempotency keys/operation IDs, status lookups, and a proper deadline hierarchy; do not treat timeout as proof of transaction failure.

### Exercise 4 — Distinguishing Request Timeout from Idle Timeout

A gRPC stream runs for 10 minutes, but if no data is sent during the first 60 seconds, it closes. The application request deadline is 15 minutes. Name the likely timeout type and the data to verify.

**Hint:** an LB/proxy/connection idle timeout may be shorter than the silent interval despite a long request deadline. Check per-hop idle timeouts, keepalive/heartbeats, GOAWAY/close reasons, and stream behavior.

### Exercise 5 — Retry Storm After Drain

When a batch of 2 Pods is drained, the reset rate rises by only 1%, yet the request rate to the database quadruples and Stable also starts timing out. Formulate a hypothesis and list evidence to verify it.

**Hint:** multi-layer retries across client/gateway/service without backoff/jitter or idempotency multiply DB load. Compare attempt counts, idempotency keys, downstream QPS, connection pools, traces, and timing. Pause rollout, cap retries/concurrency, and reconcile side effects.

## Key Takeaways

- Error spikes during instance removal are usually coordination issues across LB drain, existing connections, application shutdown, and multi-hop timeouts.
- Deregistration delay, request timeout, idle timeout, client deadline, and Pod grace are distinct timers.
- Endpoint removal does not automatically close open keep-alive, HTTP/2, gRPC, WebSocket, or TCP connections.
- `terminationGracePeriodSeconds` includes `preStop` duration; long-waiting hooks can leave the application with insufficient time to handle SIGTERM.
- Compare UTC timelines of deregister, EndpointSlice, `preStop`, SIGTERM, process exit, and request errors to find the first deadline cutting off requests.
- Pause the rollout and keep healthy capacity before tuning timeouts; do not force-delete to hide drain errors.
- A client timeout does not prove side effects did not commit; use idempotency, operation state, and reconciliation.
- Worker queues must drain pollers, checkpoint/lease, and ack at the right time; redelivery must be safe.
- Design timeout hierarchies by request class, stream lifetime, and platform semantics; never use one number for every layer.
- Only conclude root cause when backed by evidence; distinguish confirmed, contributing factor, hypothesis, and unknown.
