# Draining Instances from the Load Balancer and Handling In-Flight Connections

> **Chapter: Rolling Deployment.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud platforms. This lesson focuses on a detail that determines the continuity of a Rolling Update: **stopping new requests from reaching an instance about to terminate, while giving active requests and connections enough time to finish safely**.

## 1. Why Is Removing a Pod from the Backend List Not Enough?

In a load-balanced system, distinguish two separate concerns:

- **Stopping new traffic:** the load balancer or service discovery stops selecting the instance for new connections or requests.
- **Handling existing traffic:** already-sent requests, open TCP connections, HTTP keep-alive, HTTP/2 streams, gRPC calls, WebSockets, or running background tasks must be completed, closed gracefully, or handed off to a recovery mechanism.

When a Pod is removed from an EndpointSlice or deregistered from a target group, established TCP connections are not necessarily closed immediately. A keep-alive connection can continue carrying new requests; a WebSocket can remain open for hours; a gRPC stream may still be transferring data. If the process terminates immediately, clients can hit connection resets, timeouts, failed requests, or uncertainty over whether an operation succeeded.

Therefore, a safe procedure must coordinate **routing, connection draining, and application shutdown**. Readiness only controls backend selection for new routing; it does not finish in-flight requests on its own.

## 2. Concepts to Distinguish

| Concept | Meaning | Question answered |
| --- | --- | --- |
| Readiness | Whether a Pod is eligible to receive new traffic | Should this instance be placed in the backend list? |
| Deregistration / endpoint removal | Stopping selection of the instance in routing | Does the load balancer still send new connections/requests to this instance? |
| Connection draining | Letting current connections/requests complete within an allowed window | Which connections may continue and for how long? |
| Graceful shutdown | Application stops accepting new work, finishes in-flight work, and frees resources | Does the process exit cleanly before being forcefully killed? |
| Termination grace period | Time window Kubernetes gives a Pod to terminate | How long does the application have before SIGKILL? |

These mechanisms work together but do not replace one another. For instance, failing readiness removes a Pod from backends for new requests, yet does not send an HTTP/2 GOAWAY, close WebSockets, or wait for an in-progress database write transaction to finish.

## 3. Lifecycle of an Instance During Rolling Update

A typical flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant D as Deployment Controller
    participant K as Kubernetes API / EndpointSlice
    participant L as Load Balancer / Proxy
    participant P as Pod / Application
    participant C as Client
    D->>K: Start replacing old Pod
    K-->>L: Endpoint transitions to terminating / not Ready
    Note over L: Updates backend list asynchronously
    P->>P: Enable drain mode, readiness = false
    L-->>C: New requests route to other Ready backends
    C->>P: Existing requests/streams continue
    P->>P: Finish requests, close streams gracefully
    P-->>K: Pod exits after drain
    K-->>D: Old Pod stopped
    D->>K: Rollout progression continues
```

The exact sequence depends on when the Pod receives `deletionTimestamp`, the EndpointSlice controller, kube-proxy, Ingress/gateway, service mesh, and external load balancers. Components update state asynchronously; there is no single atomic operation that removes a Pod from every routing point simultaneously.

### 3.1. What Does Kubernetes Do When a Pod Terminates?

At a high level, when a Pod is deleted:

1. The API server records the deletion request and termination timestamp.
2. The EndpointSlice controller updates endpoint conditions. A terminating endpoint is marked `terminating`; the `ready` condition of the terminating endpoint becomes false to avoid selecting it for normal traffic. The `serving` condition may indicate the endpoint is still serving during termination, depending on whether consumers use that field.
3. Kubelet on the node starts the container shutdown sequence. If a `preStop` hook exists, it runs before sending the termination signal to the process.
4. The container receives the termination signal (usually SIGTERM, depending on image/runtime), giving the application a chance to shut down cleanly.
5. Once `terminationGracePeriodSeconds` expires, any running process can be forcefully terminated with SIGKILL.

EndpointSlice updates and `preStop` execution happen asynchronously. Load balancers, Ingress controllers, or service meshes need time to observe changes and update their configuration/data plane. Hence, the application should allow a measured propagation window before completely stopping connection acceptance.

**Note:** proxies and controllers do not necessarily handle `serving`/`terminating` identically. Some may continue using terminating endpoints in edge cases, such as when all endpoints are terminating. Verify the behavior of your Kubernetes version, CNI, Ingress, and load balancer; do not rely on a universal assumption across platforms.

## 4. Safe Instance Draining Procedure

A drain procedure should include these stages:

### Stage 1 — Mark as Not Accepting New Traffic

The application enters drain mode and its readiness endpoint returns not ready. Kubernetes updates EndpointSlice; Ingress, service mesh, or cloud load balancer updates backend lists. If using an external target group, the integration controller must execute proper deregistration.

During propagation, the instance may still receive some requests due to routing caches, health check intervals, or already-open connections. The application must still handle them safely during this transition window.

### Stage 2 — Wait for Routing and Deregistration Propagation

Wait for routing components to stop selecting the instance. Wait time should be measured in a realistic environment, accounting for:

- Readiness probe interval and NotReady detection time.
- Time for EndpointSlice controller updates and proxies to observe changes.
- Time for Ingress/service mesh to update routes or endpoints.
- Cloud load balancer health check interval, deregistration delay, and propagation.
- DNS or service discovery caches if used.

Do not pick an arbitrary `sleep` and treat it as a guarantee. If using a wait in `preStop`, measure actual propagation time and monitor errors during rollouts.

### Stage 3 — Stop Accepting New Connections/Work, Keep Existing Work Running

After new routing flows leave the instance, the application:

- Stops accepting new TCP connections or new streams/requests on existing connections.
- Completes in-flight requests within a deadline.
- Sends protocol-appropriate shutdown signals, such as HTTP/2 GOAWAY.
- Waits for WebSocket/gRPC streams to close per agreed policy.
- Finishes or checkpoints background tasks; acknowledges messages only after results are durably persisted.

Not every connection can wait indefinitely. Define deadlines, connection close notifications, and client reconnect/retry mechanisms.

### Stage 4 — Close Resources and Exit Process

The application closes listeners, connection pools, consumers, files, telemetry exporters, and other resources in order. Log when draining started, remaining request/connection counts, completion time, and any reason for forced closure.

If the deadline expires while connections remain open, enforce the defined policy: force close, return a retryable error, checkpoint, or return work to the queue. Kubernetes will ultimately terminate the container once the grace period expires.

## 5. Handling by Connection Type

| Connection type | Risk on abrupt termination | Appropriate drain approach |
| --- | --- | --- |
| Short HTTP/1.1 requests | In-flight requests reset or time out | Stop accepting new requests, finish current request, close keep-alive cleanly |
| HTTP keep-alive | Clients keep sending new requests over old TCP connection | Mark connection as not accepting new requests; after current response send `Connection: close` and close cleanly |
| HTTP/2 | Multiple streams share one TCP connection; closing socket breaks many streams | Send GOAWAY with appropriate last-stream ID, reject new streams, wait for active streams to complete |
| gRPC | Unary calls or streaming RPCs canceled mid-flight | Use server graceful stop; let running RPCs finish within deadline, client reconnects with backoff |
| WebSocket | Interactive sessions drop, clients may lose unsynced state | Send close frame with proper code/reason, persist needed state, support reconnect/resume |
| Long-lived TCP | FIN/RST breaks session or loses unflushed data | Stop accepting, use protocol-level shutdown, flush buffers, enforce clear timeout |
| Worker/queue consumer | Messages lost, acked early, or double-processed | Stop polling new messages, complete/checkpoint, ack after commit, support retries and idempotency |

### 5.1. HTTP/1.1 and Keep-Alive

A load balancer may stop opening new connections to an instance, yet an existing HTTP keep-alive connection can continue being reused. The server needs to know when draining begins so it can:

1. Let the current request finish.
2. Reject or stop accepting new requests on that connection after drain begins.
3. Send `Connection: close` in the appropriate response and close the socket cleanly.

Do not close all sockets immediately when readiness turns false; that can fail valid in-flight requests. Nor should connections be held open indefinitely, as clients may not send another request or close proactively.

### 5.2. HTTP/2 and gRPC

HTTP/2 multiplexes multiple streams over a single connection. Closing the TCP connection immediately can break many concurrent requests. GOAWAY informs clients that the server will not accept new streams on that connection while already-accepted streams can finish. For gRPC, use the runtime's graceful shutdown API (e.g., graceful stop) with a maximum deadline, falling back to force stop after the deadline.

Clients need retries with backoff and jitter. For non-idempotent requests, use idempotency keys or status checks to prevent executing a transaction twice when a client does not know whether the server committed.

### 5.3. WebSockets and Long-Lived Interactive Connections

Setting readiness to false does not automatically close open WebSockets. The application should notify clients that the session is ending via a close frame or custom message, giving clients time to save state and reconnect. When resume is needed, use session IDs/sequence numbers and store state in shared storage—never rely on memory inside a Pod about to be deleted.

If the product does not support reconnect/resume, enforce maximum session lifetimes or schedule rollouts during low-traffic windows. A multi-hour WebSocket cannot be kept open indefinitely when a Pod has a finite grace period.

### 5.4. Workers and Background Tasks

For consumers, draining typically involves: stopping polling for new messages, waiting for active message processing to finish, committing offsets/acks after durable writes, and closing the consumer. If the deadline expires, do not ack unfinished messages; the queue must support redelivery and the application must be idempotent for safe reprocessing.

For long jobs, checkpoint progress or persist state so another worker can resume. Exit the Pod only after confirming work is completed, checkpointed, or returned to the queue per designed semantics.

## 6. Coordinating Readiness, preStop, and SIGTERM on Kubernetes

These three mechanisms have distinct responsibilities:

- **Readiness probe:** signals whether the Pod should receive new traffic. In drain mode, the readiness endpoint should fail immediately.
- **preStop hook:** invoked by kubelet before sending the termination signal to the container. It can call an internal endpoint to trigger drain or wait for a measured propagation interval.
- **SIGTERM handler:** performs graceful shutdown in the application—stops accepting work, completes requests, closes connections, and releases resources.

`preStop` execution time **counts toward** `terminationGracePeriodSeconds`; it is not added on top. For example, with a 60-second grace period and a 15-second preStop, the application has at most about 45 seconds after receiving SIGTERM (excluding other runtime overhead/behavior). Leave enough budget for both drain and cleanup.

### 6.1. Illustrative Deployment Template

The following manifest assumes the application provides:

- `/readyz`: returns HTTP 200 when eligible for traffic; returns failure when drain mode is enabled.
- `/startupz`: returns success once startup finishes.
- `/healthz`: verifies the process is alive.
- `/internal/drain`: internal endpoint initiating drain. Its handler flips readiness to false, waits for routing propagation per measured threshold, stops accepting new requests/streams, waits for in-flight requests within a deadline, and returns. Protect this endpoint so only kubelet or trusted components can invoke it.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

These values are illustrative, not universal defaults. `/internal/drain` must be implemented in the application; Kubernetes only calls the HTTP hook and waits for a response without understanding drain logic itself. The handler needs a deadline shorter than the grace period, must exclude the drain control request itself from active-request tracking, and must return before its allowed timeout.

In the 90-second example, the team might allocate up to ~60 seconds for routing propagation and draining, 20 seconds for post-SIGTERM cleanup, and the remainder as a safety buffer. Remeasure values against the longest requests and actual load balancer. If the drain handler has already closed listeners, the SIGTERM handler must be idempotent and proceed with cleanup without re-enabling traffic acceptance.

If the application lacks a drain endpoint, `preStop` can wait a measured propagation interval before the process receives SIGTERM; upon receiving SIGTERM, the application must still stop accepting and drain requests itself. A bare `sleep` **does not** handle in-flight connections and does not replace graceful shutdown.

### 6.2. Why Must Readiness and Liveness Be Separate?

When the application enters drain mode:

- Readiness must flip to false to stop new traffic.
- Liveness should keep succeeding while the process is healthy and draining normally.

If the liveness probe also fails during drain, kubelet can restart the container while the application is trying to finish in-flight requests, defeating graceful shutdown. The startup probe protects slow-starting apps before normal periodic readiness/liveness checks begin.

### 6.3. Note on PodDisruptionBudget

A PodDisruptionBudget (PDB) limits disruptions caused by certain voluntary eviction operations via the Eviction API, such as draining a node. A PDB does not govern a Deployment's RollingUpdate strategy and does not replace `maxUnavailable`, readiness, or connection draining. Configure both rollout settings and node maintenance protections separately.

## 7. Load Balancer and Service Mesh Configuration

Kubernetes Service/EndpointSlice typically handles cluster-internal routing. A production application may also sit behind an Ingress controller, API gateway, service mesh, or cloud load balancer. Each layer has its own timeouts and drain policies.

| Layer | What to verify |
| --- | --- |
| Service / EndpointSlice | How NotReady/terminating endpoints are handled; how fast proxies observe updates |
| Ingress / gateway | Whether it stops selecting new backends; how keep-alive, HTTP/2, and timeouts behave |
| Service mesh sidecar | Whether the proxy drains listeners/connections and waits for upstream/downstream; shutdown order of sidecar vs. app |
| Cloud load balancer | Target deregistration delay, health check interval, connection draining, and WebSocket/gRPC behavior |
| DNS / service discovery | How long TTL/caches retain stale addresses; whether clients retry when endpoints leave |

### 7.1. Aligning Timeouts

Timeouts should follow a unified time budget:

```text
terminationGracePeriodSeconds
  >= preStop duration
   + application drain duration after SIGTERM
   + safety margin

Application drain duration
  >= routing propagation duration (if app must still handle forwarded traffic)
   + max allowed duration for in-flight requests/streams to finish
   + cleanup duration
```

Load balancers can have their own deregistration delay. If the LB delay is shorter than valid request durations, the LB may close connections before the app finishes. If the delay exceeds the Pod's grace period, the Pod may get SIGKILLed while the LB still assumes the backend is draining. Align values per controller/cloud provider documentation and validate via testing.

No finite timeout can cover infinitely long connections. For streams or WebSockets, choose a policy: cap maximum duration, send reconnect notices, support resume, or schedule rollouts during low-impact windows.

### 7.2. Cases That Bypass Readiness Routing

If clients connect directly to Pod IPs, use a headless Service, cache backend addresses locally, or maintain connection pools that ignore EndpointSlices, setting readiness to false may not prevent clients from hitting the instance. Update discovery at the client/gateway and enforce server-side drain policies. Never assume all traffic flows through a single Kubernetes Service.

## 8. Monitoring Drains with Metrics and Logs

To confirm draining works, each instance should emit or expose signals for:

| Metric / event | Purpose |
| --- | --- |
| Readiness transition and endpoint removal time | Measure how quickly new traffic stops |
| Active in-flight request count | Track how many requests remain to finish |
| Open TCP connection / HTTP session count | Detect unclosed keep-alive or long-lived connections |
| Active HTTP/2 streams / gRPC RPCs | Monitor multiplexed requests |
| Open WebSocket/session count | Assess impact on interactive users |
| Drain duration p50/p95/p99 | Data-driven tuning of grace periods |
| Request resets / timeouts / 5xx during rollout | Measure real user errors caused by version transition |
| Worker in-flight jobs, queue lag, redeliveries | Confirm background tasks are not lost |
| Force closes / SIGKILLs | Detect drains exceeding deadlines |

Logs should include Pod name, release/version, drain start/end times, remaining request count, and force-close reasons. Avoid high-cardinality labels like user IDs or connection IDs on metrics; keep detailed context in controlled logs.

Client-side or synthetic measurements are equally vital. Pod-internal metrics may report drain completion while an external load balancer still routes requests to an old backend due to slow propagation.

## 9. Verifying Backend Removal

### 9.1. Observing Pods and EndpointSlices

During a rollout, run watch commands:

```bash
# Watch Pod state transitions
kubectl get pods -n production -l app=orders-api -w

# Watch Service EndpointSlices
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api -w

# Inspect detailed endpoint conditions
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api -o yaml

# Monitor Deployment progress
kubectl rollout status deployment/orders-api -n production --timeout=10m

# Inspect Pod events and status
kubectl describe pod <pod-name> -n production
```

When reading EndpointSlice, check endpoint addresses and `conditions.ready`, `conditions.serving`, and `conditions.terminating` if your cluster version exposes them. An endpoint leaving Ready does not prove external load balancers have updated; check target health and metrics at that layer too.

### 9.2. Testing Connections During Rollout

In staging, generate controlled load:

- Continuous short HTTP requests to measure error rate.
- HTTP keep-alive sending multiple requests over the same connection.
- HTTP/2 or gRPC unary and streaming calls.
- WebSockets holding sessions across a rollout.
- Workers processing a long-running message.

Record successes, errors, resets, timeouts, reconnects, duplicate operations, and recovery times. Repeat near peak load and when replacing multiple Pods consecutively. Also test scenarios with high node/Ingress update latency.

### 9.3. Acceptance Criteria

A rollout with proper draining should meet agreed criteria, for example:

- No new requests routed to a Pod after its endpoint leaves Ready, beyond expected in-flight propagation traffic.
- In-flight requests finish within the drain deadline or are safely retried by clients.
- Zero duplicate transaction commits from retries.
- WebSocket/gRPC streams terminate or resume per policy.
- Workers never ack messages before results are durably persisted.
- Zero containers killed by SIGKILL during normal rollouts.
- Service-wide 5xx, reset, and latency rates remain within release thresholds.

Specific thresholds must match SLOs, connection types, and business criticality; do not treat illustrative numbers as universal standards.

## 10. Common Pitfalls and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Flipping readiness false and deleting Pod immediately | Active requests/streams severed | Add draining and graceful shutdown |
| Assuming endpoint removal closes TCP connections | Keep-alive/WebSockets stay attached to Pod | Manage connections at app/proxy layers |
| `preStop` uses `sleep` without a SIGTERM handler | Wait finishes, process killed abruptly | Implement shutdown handler; use sleep only for measured propagation |
| Grace period shorter than longest request | Kubernetes sends SIGKILL mid-request | Set deadlines, cap request durations, or support resume |
| Liveness fails during drain | Container restarted mid-shutdown | Decouple readiness from liveness |
| LB deregistration delay mismatches grace period | LB closes early or Pod dies before LB finishes draining | Align timeouts and test end-to-end |
| Client retries all POST errors | Duplicate transactions executed | Use idempotency keys, transaction states, and conditional retries |
| Stopping worker without draining | Duplicate processing or lost state | Stop polling, checkpoint, ack after commit, support redelivery |
| Sidecar proxy exits before app | App loses network path or connections reset | Configure proxy drain and shutdown ordering |
| Watching only Pod Ready state | Misses user-facing errors | Track client/LB metrics and synthetic transactions |

## 11. Practice: Zero-Drop Rolling Update

### Scenario

`orders-api` runs three replicas behind a Kubernetes Service. The Deployment uses Rolling Update and each Pod has a readiness probe. The API supports HTTP/1.1 keep-alive and HTTP/2; some clients open gRPC streams lasting around 30 seconds. The operations team aims for zero dropped valid requests during updates.

Staging measurements:

| Component | Duration |
| --- | ---: |
| EndpointSlice and proxy update after Pod turns NotReady | p95 4s |
| Cloud load balancer deregistration completion | p95 8s |
| Longest normal HTTP request per policy | 10s |
| Allowed gRPC stream completion | 30s |
| Post-drain cleanup | 5s |

### Tasks

1. Design the sequence for readiness, deregistration, connection drain, and SIGTERM.
2. Propose `terminationGracePeriodSeconds` with a safety margin.
3. Define behavior for HTTP keep-alive, HTTP/2/gRPC, and client retries.
4. Choose how to observe EndpointSlices and target health during the rollout.
5. Set rollback criteria if 5xx, resets, or latency exceed thresholds.
6. Explain why `maxUnavailable: 0` does not by itself guarantee zero dropped requests.

### Solution Hint

Allocate around 10 seconds for propagation/deregistration, up to 30 seconds for gRPC streams, and 5 seconds for cleanup, then add a safety margin. For example, a 60-second grace period is a starting point for testing rather than a deduction from isolated percentiles; measure total drain duration distribution, tail latency, and high-load behavior before finalizing.

The app flips readiness to false, waits for routing updates, sends GOAWAY for HTTP/2/gRPC, stops accepting new requests on keep-alive, waits for active requests/streams within the deadline, and closes resources. Clients retry only safe requests or those carrying idempotency keys. Monitor EndpointSlices, target health, active requests/connections, resets, and client-side errors. `maxUnavailable: 0` helps the Deployment retain configured Available Pods during a normal rollout, yet cannot prevent application bugs, node failures, slow LB propagation, misconfigured probes, or abruptly severed in-flight requests.

## 12. Checklist Before Enabling Rolling Update

| Check | Required evidence |
| --- | --- |
| Readiness | Drain mode sets readiness false; liveness stays healthy |
| EndpointSlice | Team knows how to inspect Ready/Serving/Terminating and propagation |
| Load balancer | Deregistration/connection draining and timeouts configured |
| Application | SIGTERM handler, preStop/drain endpoint, and clear deadlines |
| HTTP | Current requests finish; keep-alive accepts no new requests after drain |
| HTTP/2/gRPC | GOAWAY/graceful stop and stream limits |
| WebSocket/TCP | Close protocol, reconnect/resume, or maintenance window |
| Worker | Stop polling, checkpoint, ack after commit, idempotency |
| Timeouts | preStop + drain + cleanup less than termination grace period |
| Client | Appropriate timeouts, retries, backoff, jitter, and idempotency keys |
| Observability | Metrics for active requests/connections, resets, 5xx, drain duration |
| Testing | Tests cover keep-alive, long streams, workers, and near-production load |

## Key Takeaways

Removing an instance from a load balancer only prevents **selecting it for new traffic**. A safe Rolling Update must also protect existing requests and connections. Coordinate readiness, EndpointSlices, load balancer deregistration, protocol-aware draining, SIGTERM, and the termination grace period, and verify with metrics from both Pods and clients.

Each protocol shuts down differently: HTTP completes active requests and closes keep-alive, HTTP/2/gRPC uses GOAWAY or graceful stop, WebSockets need close/reconnect handling, and workers need proper checkpointing and ack timing. When deadlines are aligned and tested under real load, rollouts can replace instances step by step without turning Pod updates into user-facing transaction failures.
