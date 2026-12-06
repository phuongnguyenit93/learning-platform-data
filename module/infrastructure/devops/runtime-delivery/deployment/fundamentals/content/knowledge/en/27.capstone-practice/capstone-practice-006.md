# Switching Versions While Requests and Tasks Are In-Flight

A production application does not only serve requests that begin cleanly at deployment time. When a new version is introduced, the old version may still be handling long HTTP requests, WebSockets, gRPC streams, background tasks, or messages already pulled from a queue. If old Pods are terminated the moment new Pods become ready, users may experience timeouts, jobs may terminate mid-execution, and messages may be lost or processed twice. A safe deployment must transition traffic and in-flight work in a controlled manner.

This capstone simulates upgrading the orders API from v1 to v2 while the system continues receiving orders, processing payments, and running background workers. Learners design the rollout, verify cross-version compatibility, drain in-flight requests, hand off jobs, and verify rollback safety. The practice integrates artifacts, orchestration, health checks, queues, database migrations, observability, and incident recovery.

## 1. Practice Objectives

After this practice, learners will be able to:

- Explain why a new Pod becoming Ready is insufficient to safely terminate an old Pod.
- Design readiness and graceful shutdown to stop accepting new work while finishing active work.
- Handle long HTTP requests, streaming connections, and background jobs during rollout.
- Ensure messages are acknowledged, requeued, or retried properly when a worker stops.
- Maintain compatibility between v1 and v2 while both coexist.
- Plan database migrations following expand–migrate–contract.
- Monitor draining, in-flight work, error rates, and queue backlogs.
- Choose rollback or roll-forward based on side effects and data state.
- Provide acceptance evidence for a zero-disruption version transition for active work.

## 2. System Context

The Orders API runs on Kubernetes. Clients send requests through a gateway to multiple Pods. Some requests are read-only and finish in hundreds of milliseconds; order-creation requests can take several seconds calling inventory and payment providers. Additionally, the API publishes messages for workers to handle order confirmations, notifications, and data synchronization.

In this practice:

- v1 is running and serving production traffic.
- v2 adds a `fulfillmentMode` field and modifies part of the order processing logic.
- Deployment uses a rolling update without intentionally taking down the whole service.
- HTTP requests may be in flight when a Pod receives a termination signal.
- Workers may be processing messages when Pods terminate.
- v1 and v2 must read/write the same database during the rollout window.
- Queues may hold messages produced by both versions.

~~~mermaid
flowchart LR
    U["Client / partner"] --> G["Gateway / load balancer"]
    G --> V1["Orders API v1"]
    G --> V2["Orders API v2"]
    V1 --> DB[("Orders database")]
    V2 --> DB
    V1 --> Q[["Orders queue"]]
    V2 --> Q
    Q --> W1["Worker v1"]
    Q --> W2["Worker v2"]
    W1 --> EXT["Inventory / payment / notification"]
    W2 --> EXT
~~~

The diagram shows the transition phase: two API and worker versions may coexist. This is safe only when database schemas, message contracts, and side effects remain compatible throughout that period.

## 3. Version Transition Scenario

Release v2 introduces these changes:

1. API adds an optional `fulfillmentMode` field to responses and order-creation requests.
2. Database adds a `fulfillment_mode` column, initially nullable.
3. The `OrderCreated` event adds an optional field of the same name.
4. Worker v2 understands the new field while still reading old messages lacking it.
5. Certain order confirmation requests can take 20–40 seconds due to external dependencies.
6. Worker message processing can take 1–2 minutes.

The goal is to deploy v2 while v1 finishes active requests and jobs, then stop v1 once no work needs to be retained. Never assume all requests complete before Pods are deleted.

### Constraints

- Do not lose confirmed orders.
- Do not create duplicate payments or shipments on retry.
- Do not drop unprocessed messages.
- Do not expose v1 to schemas or events it cannot parse.
- Do not terminate old Pods before draining or handing off work per policy.
- Retain the ability to pause rollout and recover if guardrails fail.

## 4. Why Rolling Updates Can Still Cause Disruption

Rolling updates replace Pods incrementally, but replacing Pods does not automatically guarantee in-flight requests and jobs finish.

Possible failure modes:

- Old Pods are removed from endpoint lists while open connections persist.
- Clients send requests during endpoint propagation delays.
- Containers receive `SIGTERM` while handlers are actively processing requests.
- Processes exit before responses finish transmitting.
- Workers stop after claiming a message but before acknowledging it.
- Visibility timeouts expire and messages are redelivered to another worker while the old worker is still running.
- WebSockets or gRPC streams close mid-flight.
- Background jobs terminate after triggering external provider side effects but before saving local results.

Therefore, handle three concerns separately:

1. **Stop accepting new work:** readiness, endpoint removal, and stopping new connections/messages.
2. **Finish or hand off active work:** graceful drain, deadlines, ack/requeue, and idempotency.
3. **Terminate process on time:** shutdown deadline and forced termination if exceeded.

## 5. Readiness Is Not Shutdown

Readiness tells routing whether a Pod can accept new traffic. When draining begins, the app must transition to unready so routing stops sending new requests. However, `EndpointSlice` and load balancer updates have propagation lag; existing persistent connections may also keep sending requests.

Applications need a dedicated lifecycle mechanism:

- Transition internal state to draining.
- Have the readiness endpoint return unready status.
- Stop accepting new connections or reject new requests in a controlled manner.
- Allow in-flight requests to finish within a time budget.
- If requests exceed the deadline, apply the defined cancel/terminate policy.
- Close connections and resources once draining completes.

Do not merely flip readiness to false and assume the process automatically stops receiving requests. Verify how your server framework, gateway, and connection pools actually behave.

## 6. Graceful Shutdown for HTTP Requests

An HTTP server can track active in-flight requests. Upon receiving a shutdown signal:

1. Mark the instance as draining.
2. Flip readiness to false.
3. Stop accepting new connections or dispatching new requests.
4. Let active requests complete up to the deadline.
5. For requests exceeding the deadline, apply the defined cancel/terminate policy.
6. Close servers, connection pools, and telemetry exporters.

Pseudo-code example:

~~~text
onShutdownSignal():
    draining = true
    readiness = false
    stopAcceptingNewConnections()
    waitForInflightRequests(until = shutdownDeadline)
    cancelOrAbortRemainingRequests()
    closeDependencies()
~~~

This is an illustrative model, not an API for a specific framework. In practice, use your runtime/server's graceful shutdown mechanism and verify callback ordering.

### Requests Longer Than the Shutdown Deadline

Pods cannot remain alive indefinitely waiting on hung requests. Define:

- Maximum request timeout.
- Shutdown grace period.
- Business deadline of the operation.
- How clients handle interrupted responses.
- How to query outcome if the client does not know whether the operation committed.

For order creation or payment operations, a client timeout does not mean the server failed to commit. APIs need operation IDs/idempotency keys and a status lookup endpoint so clients do not submit duplicate transactions.

## 7. Connection Draining for Streaming and Long-Lived Connections

Short HTTP requests typically finish within seconds, whereas WebSockets, server-sent events, and gRPC streams can live much longer.

Options:

- Stop accepting new connections while allowing existing connections a grace period.
- Send controlled reconnect/retry signals if the protocol supports it.
- Send proper close frames or gRPC status codes prompting clients to reconnect.
- Store session state in shared storage rather than Pod-local memory.
- Use resume tokens, cursors, or sequence numbers so clients resume safely.
- Set a maximum connection lifetime if business requirements allow.

Session affinity can pin clients to a Pod, but does not replace graceful draining. When a Pod is deleted, clients must still reconnect and restore sessions.

## 8. Background Workers and Message Queues

Workers require a different shutdown flow than HTTP servers. On termination signal:

1. Stop claiming/fetching new messages.
2. Track messages currently being processed.
3. Finish processing if within deadline and state can commit safely.
4. Acknowledge messages only after side effects and outcomes are durably saved.
5. If unable to finish, do not acknowledge; allow redelivery or explicitly release per broker semantics.
6. Close consumers and connections once state is settled.

Never acknowledge a message before critical work commits. If a worker acks first and crashes before writing to the database, the message can be lost from the queue while work remains incomplete.

### Visibility Timeouts and Leases

Some queues hide messages while a worker processes them. If a task exceeds visibility timeout, the broker may redeliver it to another worker. Heartbeat-based visibility timeout/lease extensions may be needed. Workers must still be idempotent because leases can expire or renewal responses can be lost.

If shutdown happens near lease expiration:

- Finish and ack if certain the commit succeeded.
- If unable to finish, stop processing safely and let the message be redelivered.
- Never allow two workers to execute the same side effect without idempotency or fencing.

## 9. Idempotency for In-Flight Requests and Jobs

During rollout, requests may be retried by clients, gateways, or workers. The same operation might be attempted by the old version and retried against the new version.

An idempotent design should:

- Use stable idempotency keys per business operation.
- Store operation state and results atomically as appropriate.
- Return the known result on duplicate key submissions.
- Avoid executing side effects a second time once completed.
- Retain keys long enough to cover the retry window.
- Bind keys to user/tenant and payload hash to prevent misuse.

Example:

~~~http
POST /v1/orders
Idempotency-Key: checkout-9032-submit
Content-Type: application/json

{
  "customerId": "test-customer-01",
  "items": [{"sku": "SKU-01", "quantity": 1}]
}
~~~

v1 and v2 must share the same key semantics. If each version uses a separate idempotency store, retries across versions can create duplicate orders. Idempotency state must be shared or kept compatible throughout the rollout.

## 10. Cross-Version Compatibility

During rolling deployments, v1 and v2 run concurrently for some time. Therefore, all interface changes must be backward and forward compatible during transition.

Check:

- Can v2 read records created by v1?
- Can v1 read the expanded schema?
- Does v1 ignore new event fields, or will its parser fail?
- Does v2 emit messages that worker v1 cannot understand?
- Do old clients send requests omitting new fields?
- Can retries shift requests from v1 to v2 and preserve outcomes?
- If rolling back v2 to v1, can v1 read data written by v2?

A safe rule is to emit new data only when every active consumer can ignore or handle that field. Remove old fields only after verifying no consumers need them.

## 11. Database Migration via Expand–Migrate–Contract

Do not deploy v2 code requiring a new column before the database has that column. Nor should you drop an old column while v1 can still read or write it.

Common workflow:

1. **Expand:** add nullable/defaulted new columns while keeping old columns.
2. **Deploy compatible code:** v1 keeps operating; v2 reads both old and new data.
3. **Migrate:** backfill data in batches with checkpoints.
4. **Dual-read/dual-write if needed:** establish clear rules for the primary data source and reconciliation.
5. **Verify:** confirm data migration is complete and no old consumers remain.
6. **Contract:** drop old columns/fields in a separate release once backed by evidence.

If v2 writes `fulfillment_mode` while v1 ignores it, ensure v1 is never forced to parse new values in a breaking way. Systems requiring writes to both old and new fields during transition must define update ordering and reconciliation.

Code rollback does not automatically roll back schemas. Migrations need separate compatibility, roll-forward, or restore plans.

## 12. Kubernetes Termination Lifecycle

In Kubernetes, when a Pod is deleted or replaced, `kubelet` executes termination. `terminationGracePeriodSeconds` bounds total termination duration. If a container defines a `preStop` hook, it runs within the grace period before the container receives the termination signal per kubelet's lifecycle. If the deadline expires, the container may be forcefully killed.

Key points:

- `preStop` does not replace `SIGTERM` handling in the application.
- Hook execution time counts toward the termination grace period.
- Endpoint removal and load balancer updates are not always instantaneous.
- Applications should proactively stop accepting new work and track in-flight work.
- Grace period must be long enough for expected drains without being infinite.

Condensed configuration example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 3
            failureThreshold: 1
~~~

This example assumes the application exposes a protected drain endpoint with clear semantics. That endpoint should switch the instance to draining, flip readiness false, and stop accepting new work. Never expose this internal endpoint publicly. Grace period values must reflect real request/job durations, never copied blindly.

### Choosing Termination Grace Period

The grace period must cover:

- Time for endpoints/load balancers to stop routing new traffic.
- Maximum wait for in-flight requests.
- Time to finish or release active jobs.
- Time to close connections and flush telemetry.
- Buffer for scheduling and shutdown overhead.

If requests take up to 40 seconds and worker jobs take 2 minutes, a single short grace period cannot let all tasks finish. Separate API and workers into distinct Deployments with different lifecycles/deadlines, or design jobs with checkpoints and handoffs.

## 13. Rolling Updates and Selecting a Rollout Strategy

Rolling updates spin up new Pods in batches and gradually replace old Pods. `maxSurge` and `maxUnavailable` control how many extra Pods can be added and how many can be unavailable during rollout.

Setting `maxUnavailable: 0` keeps available Pods at desired replicas provided the cluster has capacity, yet does not alone guarantee zero failed requests. Accurate readiness, spare capacity, compatibility, and graceful shutdown are still required.

Canary reduces blast radius:

1. Deploy v2 with one Pod or a small traffic fraction.
2. Verify both new and old requests work together.
3. Monitor in-flight requests, errors, latency, and job completion.
4. Increase traffic in steps as guardrails pass.
5. Terminate v1 only after traffic and active work drain.

Blue/green switches traffic rapidly between two version pools, yet still must handle long-lived connections and already-claimed jobs on the old pool. Flipping routing does not instantly close open connections.

## 14. Monitoring Draining and Rollout Progress

Watching Pod Ready alone is insufficient. Metrics must reflect active work and Pod termination:

| Metric | Meaning |
| --- | --- |
| http_inflight_requests | Number of requests currently being processed |
| http_request_duration_seconds | Request processing duration distribution |
| active_stream_connections | Open streaming connections |
| worker_active_jobs | Jobs currently processed by workers |
| worker_message_ack_total | Messages acknowledged |
| worker_message_redelivery_total | Messages redelivered |
| queue_oldest_message_age_seconds | Age of oldest message in the queue |
| pod_shutdown_duration_seconds | Time from drain start until process exit |
| pod_forced_termination_total | Count of processes forcefully killed |
| deployment_revision | Version serving requests/jobs |

Attach release ID, Pod UID, request ID, job ID, and trace ID to correlate metrics with logs. Monitor both v1 and v2 while they coexist to pinpoint which version produces errors.

### Conditions Under Which v1 Can Terminate

Do not rely solely on v2 becoming Ready. Verify:

- New traffic is routed to v2.
- v1 receives no new requests outside permitted draining connections.
- v1 in-flight requests have completed or been handled by deadline.
- v1 workers no longer claim new messages.
- Active jobs completed, checkpointed, or safely requeued.
- No operations remain in an unreconciled unknown state.
- Error and queue metrics are stable.

## 15. Phased Practice Workflow

### Phase A – Preparation

1. Record release IDs, image digests, and config revisions for v1/v2.
2. Verify v2 is compatible with the current schema.
3. Verify v1 can read the expanded schema.
4. Verify event/message contracts between v1 and v2 workers.
5. Verify the idempotency store is shared.
6. Determine maximum timeouts for HTTP, streams, and jobs.
7. Configure readiness, drain endpoints, and termination grace periods.
8. Set up dashboards and alerts for in-flight requests, active jobs, redelivery, and forced termination.
9. Prepare rollback/roll-forward plans and owners.

### Phase B – Expand Schema

1. Add the `fulfillment_mode` column without breaking v1.
2. Verify migration completion.
3. Do not delete or alter meanings of old columns.
4. Confirm queries and indexes do not push latency past thresholds.

### Phase C – Deploy v2 Canary

1. Deploy a subset of v2 Pods using the verified digest.
2. Wait for readiness and verify release ID.
3. Shift a small percentage of traffic.
4. Send test requests with idempotency keys.
5. Monitor running v1 requests and newly received v2 requests.
6. Verify v1/v2 workers read compatible messages together.
7. Halt rollout if guardrails breach thresholds.

### Phase D – Expand and Drain v1

1. Increase v2 traffic incrementally.
2. When a v1 Pod is selected for termination, transition it to draining.
3. v1 readiness returns false and the server stops accepting new requests.
4. Allow active requests to finish up to deadline.
5. v1 workers stop claiming new messages.
6. Workers finish jobs or let the broker redeliver per tested semantics.
7. Verify no operations remain in unknown state.
8. Terminate v1 Pods once drain criteria are satisfied.

### Phase E – Verification

1. Verify all new requests go to v2.
2. Inspect orders created during the version switch.
3. Reconcile payment/inventory operation IDs to detect duplicates.
4. Check queue backlog, redeliveries, and DLQ.
5. Verify event consumers process messages from both versions.
6. Monitor latency, error rate, and user journeys.
7. Store evidence in the release record.

### Phase F – Finalizing Transition

1. Plan schema contraction only after no consumers depend on v1.
2. Complete any remaining data backfill and reconciliation.
3. Remove old fields/events in a separate change.
4. Retain v1 artifacts and old configs for the rollback policy window.
5. Document lessons learned and update runbooks.

## 16. Handling Failures During Drain

Several scenarios require pre-made decisions:

| Scenario | Recommended Handling |
| --- | --- |
| Request completes before deadline | Send response, log result, and close connection |
| Request exceeds deadline | Cancel per policy; client queries by operation ID before retrying |
| Worker job completes | Commit results, then acknowledge message |
| Worker job incomplete | Checkpoint/release/requeue; never ack before committing |
| Provider processed but response timed out | Reconcile using operation ID/idempotency key |
| Stream remains open | Signal reconnect or close gracefully |
| Pod exceeds grace period | Log forced termination, assess potentially interrupted jobs/requests |
| Queue redeliveries spike | Check leases, visibility timeouts, idempotency, and worker health |

Do not extend grace periods infinitely to avoid every error. If a job can run for hours, implement checkpoints, leases, and resume mechanisms rather than keeping old Pods alive indefinitely.

## 17. Rollback After v2 Has Processed Work

Rollback must consider data and side effects created by v2:

- Did v2 write new columns that v1 cannot read?
- Did v2 emit new events that worker v1 cannot parse?
- Did v2 change idempotency key formats?
- Did v2 call payment/shipping providers with new semantics?
- Are requests/jobs actively running on v2 when rollback is decided?

If v2 only added compatible data, traffic can shift back to v1 while keeping the expanded schema. If v2 wrote data v1 cannot understand, rolling back code can cause business failures. In that case, roll forward to fix the bug or maintain a compatibility layer/adapter.

Before rolling back:

1. Halt traffic expansion and stop v2 from claiming new jobs.
2. Drain v2 requests/jobs or hand them off per designed mechanisms.
3. Reconcile external side effects.
4. Verify schema and event compatibility with v1.
5. Restore traffic to v1 if safe.
6. Monitor retries, queues, and data.
7. Contract schema only after rollback needs end and evidence exists.

Rolling back an image does not undo payments, shipments, or published messages. Use compensation or reconciliation for those effects.

## 18. Controlled Fault Testing

Execute in staging or an isolated environment:

- Initiate a long-running HTTP request, then start a rollout.
- Open WebSocket/gRPC streams and observe termination behavior.
- Enqueue messages, stop a worker mid-processing, and verify redelivery.
- Force a provider timeout after accepting an operation to test reconciliation.
- Shorten termination grace period to observe forced termination.
- Send retried requests with the same idempotency key across both v1 and v2.
- Deploy v2, then roll back while new data exists in the database.
- Simulate queue backlog and verify worker draining.

Each test must record hypothesis, prior state, actions, expected outcome, and evidence. Never inject faults or create real transactions in production just to complete the lab.

## 19. Capstone Acceptance Criteria

The capstone passes when evidence exists for these conditions:

- [ ] v2 is deployed using an immutable artifact digest.
- [ ] v1 and v2 coexist during the rollout window.
- [ ] New database schema does not break v1.
- [ ] Readiness flips false when a Pod begins draining.
- [ ] Server stops accepting new requests upon entering draining.
- [ ] Active requests complete or are handled cleanly by deadline.
- [ ] Workers stop claiming new messages prior to shutdown.
- [ ] Uncommitted messages are not acknowledged and can be redelivered.
- [ ] Retried jobs and requests do not cause duplicate side effects.
- [ ] Queue backlog, active jobs, and in-flight requests are observed.
- [ ] Old Pods are not forcefully terminated during normal tests.
- [ ] Rolling back v2 to v1 does not force v1 to read incompatible data or events.
- [ ] Payment/inventory side effects are reconciled by operation ID.
- [ ] Release record includes digest, config revision, rollout timeline, and evidence.

If a criterion fails, document the blocker and impact scope. Never mark a rollout successful merely because the Deployment has all replicas.

## 20. Deliverables to Submit

Learners prepare:

1. Flow diagram of requests and background jobs before, during, and after rollout.
2. Compatibility matrix between v1/v2 for API, database, and message schemas.
3. Deployment configuration with readiness, lifecycle, and termination grace period.
4. Worker shutdown design covering ack/requeue, checkpoints, and idempotency.
5. Runbook for rollout, drain, hold, and rollback.
6. Dashboard/metric list proving in-flight work was handled.
7. Timeline of a test run containing active requests/jobs.
8. Results report and acceptance criteria verification.

## 21. Self-Assessment Questions

1. Why does Pod v2 becoming Ready not prove Pod v1 can be deleted immediately?
2. Does setting readiness to false automatically close open connections?
3. What roles do `preStop` and `SIGTERM` play in the termination lifecycle?
4. If an HTTP request times out at the client after the server committed the order, what should the client do?
5. Why must a worker acknowledge a message only after results are durably saved?
6. How do you prevent two workers from processing the same message when visibility timeout expires?
7. Why must v1 and v2 share compatible schemas during rollout?
8. When is code rollback unsafe and roll-forward required?
9. Which metrics prove draining has finished?
10. Which side effects must be checked before concluding a version switch lost no work?

## Conclusion

Switching versions while requests and tasks are in flight requires coordinating routing, readiness, graceful shutdown, queue semantics, idempotency, and data compatibility. New Pods becoming ready is only one rollout condition; old Pods should terminate only after stopping new work and finishing or handing off active work within deadlines. When v1/v2 are mutually compatible, side effects are reconcilable, telemetry shows drain progress, and rollback is tested, the deployment team can switch versions while protecting business continuity.
