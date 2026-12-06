# Keeping In-Flight Transactions Safe When Instances Are Replaced

> **Lesson scope:** Sessions & Connections in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides replacing Pods/instances during Rolling Update, Canary, Blue-Green, Recreate, or node drains while protecting running requests, sessions, connections, and transactions. The focus is graceful shutdown, connection draining, readiness, load balancer propagation, database transactions, WebSocket/gRPC, and safe retries.

## 1. Why can replacing an instance break in-flight transactions?

An instance can be handling several types of work when the system decides to replace it:

- HTTP requests reading data or waiting on downstream services.
- Checkout transactions updating orders and payments.
- Open, uncommitted database transactions.
- Active gRPC calls or HTTP/2 streams.
- WebSockets/SSE holding long-lived connections.
- Consumers processing messages that have not yet committed and ACKed.
- Background jobs calling external services.
- Users holding sessions in instance memory.

If a Pod stops immediately during a rollout, requests can fail mid-flight. Clients may receive timeouts even though the database committed; unsafe retries can create duplicate transactions. A WebSocket connection may close without the client knowing where to restore state from. Workers may ACK messages before persisting results, causing lost work.

The goal of **graceful shutdown** is to remove the instance from receiving new work, allow running work to finish within a bounded window, close resources in the proper order, and force termination only once a policy exists for remaining work.

~~~text
          Before replacing instance
 Client ────────────────> Instance A
                            |
                            +── In-flight HTTP request
                            +── Open DB transaction
                            +── Connected WebSocket
                            +── Worker processing message

          Start drain
 Load Balancer ──> Instance B (Ready)
       |
       +── Stop routing new requests to A
                            |
                            +── In-flight requests continue
                            +── Transactions commit/rollback
                            +── WebSockets notified to reconnect
                            +── Worker stops claiming new jobs

          Finish drain
 Instance A ──> close listener/pools ──> process exit
~~~

Graceful shutdown does not guarantee every connection lives forever. It creates a controlled transition window to reduce severed requests, prevent duplicate side effects, and help clients resume work safely.

## 2. Distinguishing session, connection, request, and transaction

These concepts are often lumped together, yet each has a different lifecycle and recovery mechanism.

| Component | Meaning | When an instance is replaced |
|---|---|---|
| **Session** | User or application state across multiple requests | Must live in a shared store, token, or recovery mechanism |
| **Connection** | Open communication channel between client and server | Can be drained, closed with notice, or reconnected |
| **Request** | A single API call or protocol operation | Must complete, return a retryable error, or resume via operation ID |
| **Transaction** | A unit of data change with commit/rollback boundaries | Must commit or roll back cleanly |
| **Stream** | Multi-message data stream over one connection | Must stop accepting new streams, complete, or resume |
| **Background job** | Asynchronous work assigned by a scheduler/broker | Needs checkpoints, leases, proper ACK ordering, and idempotency |

A session can outlive a single connection. Users can open multiple connections within one session. An HTTP request can open a database transaction; a WebSocket connection can send many commands, each with its own transaction.

When replacing an instance, you do not strictly need to preserve the raw TCP connection. What matters is preserving business state and being able to finish or resume work without data loss.

## 3. Connection draining lifecycle

A solid drain process follows clear phases:

1. **Mark draining:** the instance transitions to stopping state; readiness returns not ready.
2. **Remove from new traffic:** EndpointSlice, ingress, service mesh, or load balancer stops choosing the instance for new requests.
3. **Wait for propagation:** wait for the data plane and connection pools to update routes.
4. **Stop accepting new work:** stop accepting new connections/requests; existing connections may continue within limits.
5. **Finish in-flight work:** let running requests, transactions, and jobs complete.
6. **Close long-lived connections:** send reconnect/GOAWAY notices or close streams per protocol.
7. **Close dependencies:** close database pools, broker connections, and internal clients after handlers finish.
8. **Exit before deadline:** process exits within the termination grace period.

### 3.1. Marking draining before closing the listener

The application should maintain internal states such as STARTING, READY, DRAINING, and STOPPED. Upon receiving a drain signal:

- The readiness endpoint returns unhealthy/not ready.
- Service discovery stops advertising the instance as a ready backend.
- Internal routers refuse to dispatch new work.
- Running handlers continue to a safe completion point.
- Metrics record remaining active requests/streams/jobs.

Do not use a liveness probe to indicate draining state. Failing liveness can make kubelet restart the container when the goal is controlled termination. Readiness removes the instance from traffic; liveness detects broken processes.

### 3.2. Routing propagation delay

Readiness returning false does not make every load balancer stop sending requests instantly. Delays can come from:

- Kubernetes EndpointSlice controller and kube-proxy.
- Ingress controller or Gateway endpoint updates.
- Service mesh xDS propagation.
- Cloud load balancer health check intervals.
- Client connection pools holding old connections.
- DNS caches or service discovery caches.
- HTTP keep-alive and HTTP/2 connection multiplexing.

Measure actual latency at each layer. A fixed wait is only a buffer; it does not replace health/endpoint acknowledgements if the platform provides such signals.

### 3.3. Rejecting new requests while finishing old ones

Once an instance enters DRAINING, the server must distinguish:

- New connections: reject or stop accepting.
- New requests on old connections: reject with an appropriate status or terminate per protocol.
- Already-started requests: allow completion within bounds.
- Requests with ambiguous side effects: use operation IDs to reconcile before retrying.

Do not close all sockets immediately when readiness turns false. That cuts in-flight requests and destroys the chance to commit or roll back transactions cleanly.

## 4. Determining the drain time budget

The termination grace period must cover propagation, in-flight requests, transactions, and cleanup. However, setting it too long slows rollouts and ties up resources.

Illustrative budget:

| Phase | Sample duration | Completion condition |
|---|---:|---|
| Mark draining | 1 second | Readiness reports not ready |
| Route propagation | 10 seconds | Gateway/LB stops picking old backend |
| Finish short requests | 20 seconds | Bounded requests completed |
| Finish transactions/jobs | 30 seconds | Commit/rollback/checkpoint done |
| Close streams and pools | 10 seconds | Connections closed in order |
| Safety margin | 10 seconds | Time left for final shutdown |

Values are illustrative; do not mechanically sum stages that run concurrently. Measure p95/p99 request duration, longest transaction duration, real drain time, and load balancer limits.

### 4.1. Relationships between timeouts

Coordinate:

- Request timeouts at Gateway/client.
- Maximum application request duration.
- Database statement/transaction timeouts.
- Load balancer deregistration delay.
- Broker visibility timeouts or consumer leases.
- WebSocket/gRPC graceful shutdown timeouts.
- `preStop` hook duration.
- `terminationGracePeriodSeconds`.
- Pipeline/rollout deadlines.

The termination grace period must cover `preStop` execution plus the application's SIGTERM handling and exit. If `preStop` waits 20 seconds inside a 60-second grace period, the application has at most roughly 40 seconds left for the rest of shutdown.

### 4.2. Bounding long-running work

If a request can run for 20 minutes while a Pod only gets 60 seconds, graceful shutdown alone cannot protect the entire task. Design for:

- Splitting into checkpointed jobs.
- Durable progress persistence.
- Resuming from cursors/sequences.
- Idempotency keys per step.
- Moving long tasks to queues/background workers.
- Cancellation or ownership-transfer policies.

Do not hold an HTTP request open indefinitely just to avoid losing work. Turn long tasks into stateful workflows.

## 5. Kubernetes Pod termination and graceful shutdown

When a Pod is deleted or replaced, Kubernetes runs a time-bounded termination process. Applications must coordinate with kubelet, EndpointSlice, and load balancers.

### 5.1. General sequence

When a Pod is marked terminating:

- The control plane updates endpoint status; terminating endpoints are no longer treated as ready for ordinary traffic.
- Kubelet runs the lifecycle `preStop` hook if configured.
- After `preStop` finishes, kubelet sends SIGTERM to container processes.
- The application must stop accepting new work and drain running activities.
- Once the termination grace period expires, surviving processes may receive SIGKILL.

Endpoint updates and `preStop` happen during termination; propagation across proxies/load balancers is not instantaneously synchronous. Exact behavior depends on the Kubernetes version and data plane. Therefore, applications must still tolerate a brief window where new requests may hit a draining backend.

### 5.2. Deployment example with readiness, preStop, and grace period

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "curl --max-time 2 -fsS -X POST http://127.0.0.1:8080/admin/drain || echo drain-endpoint-unavailable; sleep 10"
~~~

In this example:

- `/readyz` must return not ready once the application enters DRAINING.
- `/admin/drain` is an internal application API and must have restricted access.
- The 10-second sleep is an illustrative propagation buffer; measure and tune against your actual Gateway/service mesh/LB.
- `preStop` runs inside the termination grace period, not on top of the 90 seconds.
- After `preStop`, the process receives SIGTERM and must continue graceful shutdown.
- `maxUnavailable: 0` and `maxSurge: 1` preserve capacity during Rolling Updates, but do not automatically ensure in-flight requests finish.

If the application lacks an admin endpoint, use an equivalent mechanism to trigger drain state. Do not let `preStop` call a nonexistent endpoint or fail silently while assuming the Pod is draining.

### 5.3. Do not overuse sleep in preStop

Sleeping only provides a propagation buffer. It does not:

- Confirm load balancers stopped sending traffic.
- Wait for database transactions to complete.
- Ensure WebSockets reconnected.
- Stop workers from claiming new messages.
- Replace a SIGTERM handler.
- Guarantee the process exits before the deadline.

If you sleep 30 seconds without handling SIGTERM properly, the Pod can still be SIGKILLed when the grace period expires. Monitor drain duration and active work counts.

### 5.4. SIGTERM and shutdown handlers

The application must trap SIGTERM to:

1. Transition state to DRAINING.
2. Stop accepting new connections or requests per protocol.
3. Wait for active handlers to finish.
4. Commit/roll back transactions.
5. Stop polling queues and finish/release leases.
6. Close outbound connection pools.
7. Flush required logs/telemetry.
8. Exit before the deadline.

If the process does not trap SIGTERM, the runtime may stop immediately or exit under default behavior, severing running requests.

### 5.6. Jobs and CronJobs can also re-run

A Kubernetes Job tracks completion counts and can spin up replacement Pods if a prior Pod fails. A CronJob can also spawn new scheduled runs; `concurrencyPolicy` only governs overlap across runs of the same CronJob and does not replace idempotency inside handlers. Thus, `completions: 1` does not guarantee a business operation executes only once.

For jobs with side effects:

- Derive a deterministic operation ID from the schedule or business key rather than generating a fresh key on every Pod start.
- Persist checkpoints and durable state before marking completion.
- Use unique constraints/idempotency keys to block two Pods from executing one logical operation concurrently.
- On SIGTERM, stop claiming new jobs; unfinished jobs must safely retry/resume.
- Review `concurrencyPolicy`, `startingDeadlineSeconds`, `activeDeadlineSeconds`, and `backoffLimit` for the workload.
- Reconcile side effects if a Pod is killed after an external system acted but before the Job persisted its result.

Never infer from Pod counts or Job `Complete` status that a payment, email, or shipment occurred only once. That guarantee must be enforced at the business layer.

### 5.5. Checking Pod status during rollout

~~~bash
kubectl -n production get pods -l app=checkout -w
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout
kubectl -n production describe pod <pod-name>
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Observe:

- New Pods become Ready before old Pods are removed.
- EndpointSlice updates endpoint conditions when Pods enter terminating state.
- Application logs emit drain-start, active-request counts, and shutdown-complete milestones.
- No unexpected traffic spikes hit terminating Pods.
- Pods exit before the grace period; SIGKILL/forced terminations do not occur routinely.

## 6. HTTP/1.1, HTTP/2, and gRPC

Each protocol has a mechanism to notify peers that the server is stopping new work.

### 6.1. HTTP/1.1 keep-alive

One TCP connection can be reused for many HTTP requests. When draining:

- Stop accepting new connections once route propagation finishes.
- Close idle keep-alive connections.
- Allow running requests to finish.
- Optionally send `Connection: close` so clients do not reuse connections.
- Clients must retry safe requests if a connection closes before receiving a response.

Never close the socket mid-response body. For streaming responses, use deadlines and resume/reconnect mechanisms.

### 6.2. HTTP/2 GOAWAY

HTTP/2 multiplexes many streams onto one connection. Closing TCP immediately impacts multiple concurrent requests.

`GOAWAY` tells clients the server will accept no new streams on that connection. The server can:

- Send `GOAWAY` with an appropriate `last-stream-id`.
- Allow accepted streams to finish.
- Let clients open new connections to other instances.
- Use a grace window to finish running streams.
- Close the connection when the deadline expires.

Clients must understand that unprocessed streams can be retried, whereas streams already processed with lost responses have ambiguous outcomes. For writes, use idempotency keys or operation status APIs.

### 6.3. gRPC graceful stop

gRPC servers must stop accepting new RPCs and let existing RPCs finish within a window. After the deadline, remaining RPCs can be force-stopped. Clients should:

- Retry eligible RPCs per retry policy.
- Set deadlines on every RPC.
- Avoid retrying writes without idempotency.
- Use request IDs to query results if a response is lost.
- Support reconnecting to new endpoints.

Not every RPC is safe to retry. Streaming or mutating RPCs need explicit protocols to resume or reconcile.

## 7. WebSockets, SSE, and long-lived connections

Long-lived connections can outlast the termination grace period. Do not expect an instance to keep every WebSocket alive until users close their browsers.

### 7.1. WebSocket draining

An appropriate sequence:

1. Mark the server DRAINING and reject new connection upgrades.
2. Send an application notice that the server is restarting soon.
3. Let clients save needed state or sequence cursors.
4. Close WebSockets with an appropriate close code, such as `1012` (Service Restart), before the deadline.
5. Clients reconnect with backoff and jitter.
6. Clients resume from their cursor/last acknowledged sequence.
7. The new server authenticates the session and continues the workflow.

Do not merely send a close frame and assume clients recover on their own. Define the reconnect protocol and message deduplication rules.

### 7.2. Server-Sent Events (SSE)

SSE clients can reconnect and send `Last-Event-ID`. The new server must retain event history long enough to resume from that cursor. If events have passed retention, return a clear status so the client resyncs a snapshot instead of silently dropping data.

### 7.3. Do not rely on sticky sessions to keep connections alive

Sticky sessions only bias routers toward the same backend for new requests. When an instance is replaced, existing connections still close. Session affinity does not replace shared state, reconnect, and resume.

## 8. Preserving sessions when instances are replaced

### 8.1. In-memory sessions

Storing sessions in Pod memory is simple, but easily lost when:

- Rolling Updates replace Pods.
- Nodes drain or crash.
- HPA scales down.
- Pods reschedule onto other nodes.
- Traffic shifts across regions.
- Processes restart.

If sessions contain carts, workflows, login state, or user progress, losing sessions drops user work or logs users out.

### 8.2. Shared session store

Sessions can live in Redis, a database, or a distributed cache:

~~~text
Client
  |
  +---- request 1 ----> Instance A
  |                       |
  |                       +---- read/write session ----+
  |                                                    |
  +---- request 2 ----> Instance B                     v
                                                   Shared Session Store
~~~

Design for:

- TTL and sliding expiration.
- Atomic updates or optimistic locking.
- Session versioning/schemas.
- Encryption and access control.
- HA/replication and backups.
- Session size limits.
- Expired session cleanup.
- Concurrent requests touching the same session.

Shared stores reduce coupling to Pod lifecycles, but become critical dependencies. If Redis or the session DB has an outage, the application needs clear fallback behavior.

### 8.3. Stateless sessions and signed tokens

JWTs or signed tokens can hold claims needed for authentication without hitting a server-side session on every request. However:

- Issued tokens still need expiration and key rotation.
- Revoking tokens may require a denylist or version check.
- Do not cram long-lived business state into tokens.
- Claims/schemas must stay compatible between old and new versions.
- Secrets/signing keys must be distributed before issuers sign with a new key.

Stateless authentication does not protect carts, transactions, or running workflows. That state still needs durable storage.

### 8.4. Sticky sessions

Sticky routing helps temporarily while applications still hold local state during migrations, but it has limits:

- Does not protect against sudden Pod/node failures.
- Does not keep open connections from closing.
- Can skew load across instances.
- Can slow failover or create affinity-cookie coupling.
- Does not solve session schema compatibility.

Use sticky sessions as a routing optimization, never as a persistence strategy.

## 9. Protecting in-flight database transactions

Database transactions must be handled before closing connection pools.

### 9.1. Do not close pools before handlers finish

If the shutdown handler closes the database pool immediately upon receiving SIGTERM, running requests hit connection errors mid-transaction. Correct order:

1. Stop accepting new requests/jobs.
2. Wait for running handlers to reach a completion point.
3. Commit or roll back transactions.
4. Close connection pools.
5. Flush telemetry and exit.

Connection pools may stop lending new connections once drain begins, but active transactions must be allowed to finish within bounds.

### 9.2. Long transactions and locks

Long transactions hold locks that degrade remaining instances. You should:

- Enforce appropriate `statement_timeout`/transaction timeouts.
- Avoid holding transactions open while waiting on slow external APIs.
- Break long tasks into smaller steps.
- Use outbox/sagas when coordinating multiple systems.
- Measure transaction durations and active transaction counts during drain.
- Have cancel/rollback policies on deadline expiration.

Do not hold one database transaction open across a multi-minute workflow when you can persist a state machine and execute short transactions.

### 9.3. Commit succeeds but response is lost

Scenario:

1. App sends `COMMIT`.
2. Database commits successfully.
3. Network/Pod stops before the client receives the response.
4. Client sees a timeout and retries.

Clients cannot infer a transaction failed simply because no response arrived. Use idempotency keys, unique constraints, and operation status endpoints to look up outcomes before re-executing.

### 9.4. Distinguishing graceful shutdown from crash recovery

Graceful shutdown can wait for transactions to finish. However, node crashes, OOM kills, or power loss give applications no chance to run handlers. Databases roll back uncommitted transactions when connections drop; committed transactions persist.

Designs must be safe under both cases. Never rely on `preStop` as the sole data protection mechanism.

## 10. Background jobs and queue consumers

Workers also need draining. Stopping new message intake must happen before closing broker connections.

A safe sequence:

1. Mark consumer DRAINING.
2. Stop polling or accepting new messages.
3. Let in-flight message processing finish within limits.
4. Commit business state/outbox.
5. ACK only after results are durably stored.
6. If unfinished, do not ACK; allow the broker to redeliver.
7. Close channels/connections.
8. New workers reprocess safely using idempotency keys.

### 10.1. Visibility timeouts and leases

If a job can outlive its visibility timeout, the broker may redeliver it to another worker while the old worker is still running. You need:

- Extend visibility/leases during processing.
- Progress checkpoints.
- Fencing tokens or conditional state transitions.
- Stable idempotency keys.
- Stop renewing leases once shutdown starts if completion cannot finish safely.

### 10.2. Do not ACK just to speed up rollouts

Early ACKs make the broker assume the job finished. If the Pod stops after ACK and before commit, work can be lost permanently. Accepting controlled redelivery is better than falsely marking completion.

### 10.3. CronJobs and schedulers

When replacing instances running embedded schedulers inside each Pod, prevent multiple replicas from running the same job. Use leader election, distributed locks, or a central scheduler; jobs need idempotency and leases. Never rely solely on shutdown lifecycles to prevent duplicate schedules.

## 11. Load balancers, service meshes, and connection pools

### 11.1. Deregistration delay

Some cloud load balancers support a deregistration delay/draining timeout. When an instance deregisters, the load balancer stops opening new connections and gives existing connections a window to finish.

Align the delay with:

- Maximum request duration.
- WebSocket/gRPC streams.
- HTTP keep-alive.
- Health check intervals.
- Client retry behavior.
- Instance termination deadlines.

If a load balancer waits 5 minutes while Kubernetes gives Pods only 60 seconds, Pods still terminate before the load balancer finishes draining. Align both timeouts.

### 11.2. Service mesh

A service mesh can manage endpoint propagation, connection pools, outlier detection, and retries. However, automatic retries can repeat side effects if methods are not idempotent. Verify:

- Retry policies by method/status.
- Request timeouts and per-try timeouts.
- Max connection age.
- Sidecar drain/termination behavior.
- Sidecar shutdown ordering and grace period.
- mTLS certificate/session compatibility.

If a sidecar stops before the application—or vice versa in the wrong order—in-flight outbound requests can fail. Check native sidecar/sidecar lifecycle behavior for your Kubernetes and mesh versions.

### 11.3. Client connection pools

Services calling each other often keep long-lived HTTP/gRPC connections. When backends are replaced, clients should:

- Refresh endpoints/connection pools.
- Respect `GOAWAY` or connection close signals.
- Stop sending requests to draining endpoints.
- Retry only safe operations.
- Limit reconnect storms via backoff/jitter.

## 12. Coordinating drain across Rolling Update, Canary, Blue-Green, and Recreate

### 12.1. Rolling Update

Multiple Pods replace gradually. Ensure:

- `maxSurge`/`maxUnavailable` match capacity.
- Readiness reports Ready only when the app truly serves requests.
- Old Pods enter drain before processes stop.
- New Pods are Ready and warmed up before taking traffic.
- Sessions and transactions do not depend on old Pod memory.
- Monitor active requests and terminating durations.

`maxUnavailable: 0` maintains available Pods per Deployment policy, yet it does not shield individual requests from being cut off if shutdown handlers are broken.

### 12.2. Canary

Canary may use a separate pool or a subset of Pods within the same service. When scaling down or aborting:

- Stop routing new requests to Canary.
- Drain open connections on Canary.
- Let transactions/jobs finish or transfer state.
- Inspect side effects and data written by Canary.
- Do not delete Canary Pods as soon as traffic weight hits 0 if active connections/streams remain.

### 12.3. Blue-Green

After cutting routes over to Green:

- Confirm route propagation.
- Keep Blue available during the rollback window.
- Drain remaining requests/connections on Blue.
- Verify Blue can read data written by Green if rollback occurs.
- Scale down Blue only after the retention window expires and no dependent connections/jobs remain.

Do not treat a short scale-down delay as proof every WebSocket or transaction has finished. Monitor active connection/request counts.

### 12.4. Recreate

Recreate stops all old Pods before creating new ones, which can cause downtime. Announce maintenance if no standby backend exists. Still drain transactions and connections before stopping; Recreate does not automatically finish running requests.

### 12.5. Node drain and eviction

When a node drains, Pods can be evicted. Verify:

- PodDisruptionBudget maintains enough healthy replicas.
- Application graceful termination works.
- Local storage/sessions are migrated or durably persisted.
- Workers can release leases.
- Stateful workloads have dedicated shutdown ordering.

PodDisruptionBudgets protect certain voluntary disruptions via the eviction API. They do not replace readiness, `preStop`, termination grace periods, or Deployment rolling update strategies; workload controllers manage rollouts under their own policies.

## 13. Shutdown handler implementation example

Pseudocode:

~~~text
on SIGTERM:
    state = DRAINING
    readiness = NOT_READY
    stop_accepting_new_jobs()
    stop_accepting_new_connections()

    wait_until(
        active_http_requests == 0
        and active_transactions == 0
        and active_jobs == 0
        and active_streams == 0
    ) until shutdown_deadline

    if deadline reached:
        cancel_only_operations_with_safe_cancel_policy()
        persist_checkpoints()
        leave_unfinished_messages_unacked()
        mark_unknown_external_operations_for_reconciliation()

    close_http_server()
    close_database_pool()
    close_broker_channels()
    flush_telemetry()
    exit
~~~

This illustrates logic, not runnable code. Counters must increment/decrement thread-safely, deadlines must use a process monotonic clock, and each work type needs explicit cancellation rules.

### 13.1. State machine pattern

| State | Accept new requests | In-flight requests | Worker accepts new jobs | Readiness |
|---|---|---|---|---|
| STARTING | No | No | No | False |
| READY | Yes | Yes | Yes | True |
| DRAINING | No/limited | Continue until deadline | No | False |
| STOPPING | No | Cleanup only | No | False |
| STOPPED | No | No | No | No endpoint |

State transitions must be monotonic: `READY -> DRAINING -> STOPPING -> STOPPED`. Never transition back to `READY` within the same termination cycle.

### 13.2. Counting active work accurately

- Increment each request counter at entry and decrement in `finally`/`defer`.
- Register and deregister every stream.
- Give every job a durable lease/operation state.
- Do not count connections alone; one HTTP/2 connection can hold many streams.
- Do not treat a request that already sent its response as complete if background side effects are still running.
- Separate active requests, active transactions, active jobs, and active streams to pinpoint bottlenecks.

## 14. Observability and drain completion criteria

Metrics are required to prove an instance genuinely stopped accepting work and can terminate safely.

| Signal | Purpose | Alert when |
|---|---|---|
| `readiness state` | Confirm instance was removed from endpoints | Still Ready after drain-start |
| `active_http_requests` | Count of running requests | Not decreasing or exceeds deadline |
| `active_db_transactions` | Unfinished transactions | Transactions hang abnormally |
| `active_streams` | Open WebSocket/gRPC/SSE streams | Not draining per plan |
| `new_requests_on_draining_instance` | New requests still hitting draining instance | Propagation or router issues |
| `connection_pool_in_use` | DB connections currently active | Fails to drop to pool-close threshold |
| `worker_inflight_jobs` | Jobs currently processing | Fails to finish or checkpoint |
| `termination_duration` | Time from drain-start to exit | Approaches/hits grace period |
| `forced_kill_total` | Processes KILLED after grace period | Spikes abnormally |
| `retry_after_shutdown` | Retries caused by closed connections | Increases or causes duplicates |
| `session_reconnect_success` | Clients restoring sessions | Reconnect rate drops |
| `transaction_unknown_total` | Ambiguous commit/side-effect outcomes | Requires reconciliation |

Logs should carry instance ID, Pod UID, version, region, drain reason, drain start/end, active counts, termination deadline, and operation references. Never log session tokens or sensitive data.

### 14.1. Drain completion criteria

An instance can be considered ready to terminate when:

- Readiness is false.
- Endpoints/routers stopped selecting the instance for new traffic or the measured propagation budget elapsed.
- No requests/transactions/jobs remain to finish.
- Streams closed or transitioned to reconnect/resume.
- Workers stopped polling and processed ACKs in proper order.
- Database pool has no remaining active transactions.
- `UNKNOWN` operations are persisted for reconciliation.
- Critical logs/telemetry have flushed.

If any criterion fails before the deadline, execute the defined timeout policy; never assume all work succeeded.

## 15. Runbook when an instance must be replaced

### Before rollout or node drain

- Determine maximum request duration and transaction timeouts.
- Measure p95/p99 drain time and propagation delay.
- Configure readiness, `preStop`, SIGTERM handler, and termination grace period.
- Confirm sessions do not rely on Pod memory.
- Verify WebSocket/gRPC reconnect/resume.
- Confirm post-commit queue ACKs and idempotency.
- Check database pool shutdown ordering.
- Verify PDB, `maxSurge`/`maxUnavailable`, and capacity.
- Test with long requests, streams, and transactions in staging.

### When drain begins

1. Record drain-start and replacement reason.
2. Flip readiness to false.
3. Stop accepting new work.
4. Wait for endpoint/LB/service mesh propagation.
5. Close idle connections and notify clients to reconnect.
6. Let running requests, transactions, and jobs finish.
7. Monitor active counts and deadlines.

### When grace period is nearly exhausted

- Do not ACK uncommitted jobs.
- Persist checkpoints for resumable tasks.
- Record `UNKNOWN` operations if external side effects are unconfirmed.
- Cancel work only where a safe cancel policy exists.
- Do not close DB pools while transactions remain active if completion time remains.
- Alert if forced termination is imminent.

### After the instance stops

- Confirm the Pod/process exited.
- Verify no endpoints still point to the old instance.
- Monitor request retries and duplicate suppression.
- Reconcile transactions/jobs in `UNKNOWN` state.
- Confirm client reconnects and session restoration.
- Check error rates, latency, and queue lag post-rollout.
- Record drain duration and adjust budgets if needed.

## 16. Lab exercise: replacing a Pod during active checkout transactions

### Objectives

- Observe running requests when a Pod is replaced.
- Verify readiness and EndpointSlice remove the Pod from new traffic.
- Test `preStop`/SIGTERM and termination grace periods.
- Protect database transactions and worker messages.
- Test WebSocket/gRPC reconnects.
- Measure drain duration and detect forced kills.

### Lab prerequisites

- Test Kubernetes cluster and `kubectl`.
- Checkout Deployment with at least 3 replicas.
- Readiness and admin drain endpoints.
- Sandbox PostgreSQL.
- An endpoint simulating a 20–30 second request.
- WebSocket or gRPC demo if available.
- Queue/worker demo with an in-flight message.
- Dashboards/logs segmented by Pod UID and active work.
- Never run kill tests or induce transaction errors on production.

### Exercise A — In-flight HTTP requests

1. Deploy checkout with readiness and graceful shutdown handlers.
2. Send a 20-second request to one Pod.
3. Confirm `active_http_requests` increments.
4. Delete the Pod or start a Rolling Update.
5. Observe readiness turning false and EndpointSlice updating.
6. Confirm the started request finishes.
7. Verify the client receives a successful response or controlled retryable error.
8. Repeat with `preStop` propagation buffers of 0s and 10s to compare.

### Exercise B — Database transactions

1. Start a transaction updating an order in the sandbox.
2. Keep the transaction open cleanly for a few seconds.
3. Start draining the Pod.
4. Confirm the handler finishes COMMIT or ROLLBACK before the pool closes.
5. Simulate losing the response after commit and retry with the same idempotency key.
6. Verify the order has only one successful logical operation.

### Exercise C — WebSocket reconnect

1. Open a WebSocket and exchange sequenced messages.
2. Start draining the Pod.
3. Server sends a restart notice and close frame.
4. Client reconnects to another Pod.
5. Client sends last acknowledged sequence.
6. Server resumes or resyncs a snapshot.
7. Confirm zero lost or duplicated messages.

### Exercise D — In-flight worker job

1. Publish a job with an operation key.
2. Worker picks it up and begins processing.
3. Trigger a rollout while the job runs.
4. Confirm the worker stops polling for new jobs.
5. Let the job finish, commit, and then ACK; or leave unfinished work to be redelivered.
6. Confirm new workers do not produce duplicate side effects.

### Exercise E — Grace period expiration

1. Create a request longer than the termination grace period in the lab.
2. Start draining and watch the deadline.
3. Confirm the app persists state/checkpoints or cancels per policy.
4. Check whether the Pod suffered a forced kill.
5. Reconcile the transaction/job and retry once new Pods serve traffic.
6. Adjust request/job timeouts or grace period from measured data.

### Lab log

| Scenario | Active work at drain | Grace period | Outcome | Forced kill | Evidence |
|---|---|---|---|---|---|
| 20s request | 1 request | 90s | Completed | No | HTTP response/logs |
| DB transaction | 1 transaction | 90s | Commit/rollback | No | DB state |
| WebSocket | 1 stream | 90s | Reconnect/resume | No | Sequence cursor |
| Queue job | 1 job | 90s | Commit then ACK | No | Operation ledger |
| Overlong request | 1 request | 30s | Cancel/checkpoint per policy | Per lab result | Drain logs |

Numbers are examples. Record Pod UID, version, request/operation ID, timestamps, and before/after states for reproducibility.

## 17. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Deleting Pods immediately on rollout | Running requests/transactions severed | Drain, readiness false, and graceful shutdown |
| Only adding sleep in `preStop` | No guarantee requests or transactions finish | Implement drain state and a real SIGTERM handler |
| Closing DB pool immediately on SIGTERM | Transactions fail mid-flight | Wait for handlers and transactions before closing pool |
| Assuming readiness false updates all LBs instantly | Requests still arrive during propagation window | Measure delay, add buffer, tolerate late arrivals |
| Using liveness to drain | Kubelet restarts container instead of shutting down | Use separate readiness and shutdown state |
| Allowing unbounded requests | Pods hang or get KILLED at grace expiry | Maximum durations, checkpoints, and resume |
| Relying on sticky sessions | Sessions/connections still lost on Pod death | Shared session store and reconnect protocol |
| Assuming WebSocket auto-reconnect is enough | Lost messages or duplicate processing | Sequences, cursors, ACKs, and idempotency |
| ACKing jobs before commit | Work lost when Pod stops | Persist commit durably before ACKing |
| Retrying every request after connection reset | Side effects duplicated | Retry only safely, using idempotency keys |
| Treating PDB as graceful shutdown | Pods can still stop without proper app drain | Combine PDB with lifecycles and rollout strategies |
| Testing only short requests | Misses long streams, transactions, and jobs | Test multiple types of active work |
| Not measuring forced terminations | Unknown whether drain budget is sufficient | Track termination duration and SIGKILL metrics |

## 18. Knowledge check

1. Distinguish session, connection, request, and transaction when replacing an instance.
2. Why does readiness false not guarantee load balancers stop sending requests immediately?
3. Is a `preStop` hook counted inside or added on top of the termination grace period?
4. Why does sleeping in `preStop` not replace a SIGTERM handler?
5. When should HTTP/2 `GOAWAY` be sent, and why not close the socket immediately?
6. What information does a WebSocket client need to reconnect and resume safely?
7. Why do sticky sessions fail to protect open connections when a Pod is replaced?
8. What is the correct shutdown order between database pools and running handlers?
9. If `COMMIT` succeeds but the response is lost, what must the client do before retrying?
10. Why must workers ACK only after results are durably persisted?
11. Does a PDB replace readiness, `preStop`, and graceful shutdown?
12. Which metrics confirm draining is complete?

**Reference answers:** (1) session is cross-request state; connection is an open channel; request is a single invocation; transaction is a commit/rollback unit; (2) EndpointSlice, proxies, health checks, and connection pools need propagation time; (3) `preStop` runs inside the grace period; (4) sleep only creates a buffer—it neither stops admission, completes requests, nor closes dependencies in order; (5) when drain starts so clients stop opening new streams while finishing accepted streams; (6) session/auth, last acknowledged sequence or cursor, and dedup rules; (7) replacing a Pod still closes TCP connections and loses local state; (8) stop new work, wait for handlers/transactions to finish, then close the pool; (9) query operation status by idempotency key before re-executing; (10) so the broker redelivers if the process dies before commit, preventing lost jobs; (11) no, PDB only limits certain voluntary disruptions via the eviction API; (12) readiness, active requests/transactions/streams/jobs, endpoint propagation, connection pools, termination duration, and forced kills.

---

**Operational principle:** before replacing an instance, pull it from new traffic, wait for route propagation, finish or checkpoint running work, and only then close connections and exit the process. Sessions must live independently of Pods; transactions need clear commit boundaries; streams need reconnect/resume; workers need post-commit ACKs and redelivery idempotency. Grace periods must rest on real measurements and define clear policies for unfinished work at expiration.
