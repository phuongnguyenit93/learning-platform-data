# In-Flight Requests During Switchover

When a service switches from an active instance, node, or zone to a standby component, some requests may have been received but not yet completed. In-flight requests may sit in server queues, await databases, have issued commands to dependencies, have committed data without returning responses, or be streaming data over long-lived connections. Shifting new traffic to the standby target does not automatically resolve old requests already on the execution path.

This is one of the most error-prone situations during failover. Clients may see timeouts even though operations committed; requests may be retried and create duplicate side effects; old connections may keep hitting an instance that lost serving authority; or requests may be cancelled mid-way through a multi-step workflow leaving business state ambiguous. Conversely, waiting for every request to finish before switching can stretch outages beyond RTO, and a single hung request can block the entire switchover.

Reliability testing must clarify how in-flight requests are completed, cancelled, resumed, or retried across each transition type. This lesson covers the request lifecycle, client and load balancer behavior, commit boundaries, idempotency, connection draining, streaming, consistency, test scenarios, and recovery evidence. The goal is preserving accurate business outcomes during transition while returning the service to SLI/SLO within set limits.

## 1. What Are In-Flight Requests?

An in-flight request is a request that has been received or started processing by a component but has not yet reached a terminal state per contract. A request may be at any stage:

1. The client sent the request without knowing whether the server received it.
2. The load balancer selected a backend, but the request has not reached the application.
3. The application received the request and is waiting for a thread-pool or connection-pool slot.
4. The application is executing logic, reading/writing databases, or calling dependencies.
5. Side effects committed, but the response has not been sent or has not reached the client.
6. The server sent the response, but the client has not received all bytes.
7. A streaming request keeps the connection open and transfers data over a long period.

Do not count only requests executing inside the process. At failover time, requests may reside in clients, proxies, load balancers, service meshes, application servers, databases, or external dependencies. Each layer may observe a different state.

### 1.1. States to Distinguish

| State | Meaning | Risk during switchover |
|---|---|---|
| Not sent | Client has not dispatched request | No side effect from this request |
| In transit | Request is traversing the network | May drop connection or hit old backend |
| Received, queued | Server received but has not started logic | May be cancelled or re-queued |
| Processing | Logic or dependencies are executing | May be interrupted mid-step |
| Committing | Transaction or side effect is confirming | Outcome may be ambiguous to client |
| Committed, unacknowledged | Side effect finished, response missed client | Retry may create duplicates without idempotency |
| Returning response | Server sent partial or full response | Client may receive only a partial response |
| Completed | Client and server confirmed outcome per contract | No reprocessing needed unless client sends a new op |

For write requests, the most critical boundary is usually the side-effect commit. For read requests, risks mainly involve dropped responses, reading from unsynchronized sources, or returning data from a different version. For streaming, completion boundaries may be the entire stream or individual messages/chunks per protocol.

## 2. What Happens When Failover Occurs Mid-Request?

Suppose a client sends a request to instance A. While A is processing it, the system detects A or zone A has failed and shifts new traffic to B. Requests already received by A do not automatically migrate to B. Depending on timing and architecture, the request may:

- Complete on A if A remains running and permitted to continue.
- Be aborted when A stops or loses connectivity.
- Time out at the proxy or client.
- Be retried to B.
- Be reprocessed by a worker or queue if work was handed off asynchronously.
- Have committed side effects on A whose state has not yet replicated to B.

A request can resume on B only if the application explicitly persists progress state and supports resumption. In most request-response APIs, failover does not migrate an execution stack from an old process to a new process. Clients must receive an outcome, retry safely, or query status via transaction ID.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant LB as Load balancer
    participant A as Instance A
    participant DB as Database
    participant B as Instance B
    C->>LB: Request R
    LB->>A: Forward R
    A->>DB: Execute transaction
    Note over A,DB: Failover occurs while R is processing
    LB->>B: New requests routed to B
    DB-->>A: Commit or ambiguous outcome
    A--xC: Response may be lost
    C->>LB: Retry R with same idempotency key
    LB->>B: Forward retry
    B->>DB: Look up result or execute safely
    DB-->>B: Consistent result
    B-->>C: Return result of R
~~~

The diagram illustrates one possible scenario. In practice, A may be fenced before committing, or the request may finish before failover begins. Tests must induce different transition points to verify each outcome.

## 3. Separating Traffic Shifting from Old-Request Handling

Shifting traffic decides where new requests go. Handling old requests decides the fate of requests received before switchover. These two concerns require separate policies.

| Activity | Objective | Test question |
|---|---|---|
| Stop accepting new traffic | Stop sending new requests to the instance about to stop | Does the router stop picking the instance at the right time? |
| Connection draining | Let requests on existing connections finish within limits | Are long requests drained or severed? |
| In-flight handling | Complete, cancel, or persist state of received requests | Are any requests hung or losing outcomes? |
| Traffic cutover | Send new requests to the failover target | How long do clients and proxies take to converge? |
| Retry/reconciliation | Handle requests with ambiguous outcomes | Do retries create duplicate side effects? |
| Recovery verification | Confirm business logic and data stabilize | Do SLIs and data return to target? |

Testing only that the load balancer switched to B does not prove in-flight requests on A were handled properly. Conversely, draining requests on A cleanly while the router still sends new requests to A after A loses write authority is also unsafe.

## 4. Graceful Draining During Planned Transitions

During rolling restarts or planned switchovers, an instance can typically execute a graceful drain:

1. Mark the instance unready so routers stop sending new requests.
2. Wait for readiness and routing updates to take effect.
3. Stop accepting new requests on listeners or new connections.
4. Let in-flight requests complete within the shutdown deadline.
5. Cancel or forward requests exceeding the deadline per contract.
6. Close connections and release resources.
7. Stop the process.

Not every architecture can wait for all requests. Streaming, long-polling, or large export requests may outlive the allotted shutdown window. Set clear deadlines and design resume or retry mechanisms for long operations.

### 4.1. Readiness Before Drain

Readiness must flip to false before the instance stops accepting new traffic. However, readiness status takes time to propagate through service discovery, load balancers, or control planes. During convergence, requests can still arrive at the old instance.

Measure the time from readiness flip until the last request routed to the instance. If multiple proxy layers exist, observe both external routers and sidecar/service meshes. Never assume a probe state flip means all clients have updated.

### 4.2. Connection Draining

A keep-alive connection can carry multiple sequential requests. HTTP/2 can carry multiple concurrent streams over one connection. Stopping new connections does not mean existing open streams have finished.

Testing should inspect:

- Does the server stop accepting new streams on old connections?
- Does the proxy send GOAWAY or equivalent signals when needed?
- Are in-flight requests allowed to proceed during the drain window?
- Does closing connections trigger client or proxy retries?
- Can a request with a partially sent body resume, or must it resend completely?

### 4.3. Shutdown Deadline

Total drain duration must fit within the environment's shutdown limit. Once the deadline expires, the process may be force-killed. Measure p95/p99 request duration, the longest request, and how many requests were aborted at deadline expiry.

A cancelled request needs an explicit outcome for the client. For writes, the server may not know if the client received the response; idempotency or a status-lookup endpoint is required for this case.

## 5. Abrupt Failover and Dropped Connections

When an instance or zone fails abruptly, graceful draining may not run. In-flight requests can drop at any point. Network layers may surface different errors:

- Connection reset or connection refused.
- TCP timeout or retransmission failure.
- HTTP 502/503/504 from proxies.
- gRPC UNAVAILABLE or DEADLINE_EXCEEDED.
- Client timeout with no HTTP response.
- Truncated response body mid-transfer.

Never treat every network error as proof the request was not processed. The server may have received and committed before the return path broke. This is an **ambiguous outcome**.

### 5.1. Request Never Reached the Server

If the connection fails before reaching the server, retrying may be safer for operations without side effects. However, clients usually cannot tell solely from a connection error whether the request arrived.

### 5.2. Request Arrived but Did Not Commit

If the server stops before transaction commit, the database typically rolls back incomplete transactions. Retrying can re-execute the operation, though external side effects outside the local transaction still need checking.

### 5.3. Commit Succeeded but Response Was Lost

This is the riskiest case for write operations. The client sees a timeout and retries while the data already committed. Without an idempotency key or deduplication, retries can create a second order, charge, or refund.

### 5.4. Partial Response

For streaming responses or file downloads, the client may receive partial data before connection drop. Do not blindly append from an arbitrary byte offset if content can mutate or the server lacks range/resume support. Use checksums, versions, or cursors to verify received versus remaining data.

## 6. Safe Retries and Idempotency

Retries contribute to fault tolerance, yet retries do not make operations safe by themselves. Distinguish retrying the same logical operation from issuing a brand-new operation.

### 6.1. Idempotency Keys

The client generates a stable idempotency key for a logical operation and reuses that key on retries. The server stores the key alongside the outcome or processing state to recognize duplicate requests.

Rules typically needing definition:

- Same key, same payload: return the original operation's result or status.
- Same key, different payload: reject per contract, typically as a conflict error.
- New key: represents a new logical operation.
- Key in progress: return pending status or allow lookup without running concurrent side effects.
- Key expiration: expiration window must exceed retry and reconciliation horizons.

Example pseudocode:

~~~text
handle(request):
    key = request.idempotency_key

    existing = idempotency_store.find(key)
    if existing.completed:
        return existing.result
    if existing.in_progress:
        return pending_status(existing.operation_id)

    claim = idempotency_store.claim(key, request.payload_hash)
    if claim.conflict:
        return conflict

    result = execute_business_operation(request)
    persist_result_and_mark_completed(key, result)
    return result
~~~

This is a conceptual flow. In production implementations, claiming, side effects, and saving outcomes need consistent boundaries. If the idempotency record and side effect live in separate systems, use outbox patterns, transactions, sagas, or reconciliation to bridge the gap between writes.

### 6.2. Classifying Operations Before Retrying

| Operation type | Automatic retry | Conditions |
|---|---|---|
| GET read | Usually safe | Results may vary by replica/version; deadlines and consistency still apply |
| PUT set state to value | Safe | Operation is genuinely idempotent per contract |
| POST create transaction | Do not retry blindly | Requires idempotency key or status lookup |
| Send payment/refund | No blind retry | Provider supports idempotency or transaction lookup exists |
| Large body upload | Conditional | Resumable upload, checksums, and upload ID supported |
| Streaming command | Usually custom logic | Sequence/cursor and deduplication required |

### 6.3. Backoff, Jitter, and Retry Budgets

When many clients retry simultaneously after failover, load surges onto the new target and causes a retry storm. Use bounded exponential backoff, jitter, and retry budgets to spread requests and cap total attempts.

A retry policy must define:

- Which errors are retryable and which are not.
- Maximum attempts.
- Minimum/maximum backoff.
- Overall request deadline.
- Jitter to prevent synchronized client waves.
- Retry budget per client, service, or dependency.
- How idempotency keys and correlation IDs propagate across every attempt.

Do not let proxies, clients, services, and SDKs retry independently without a shared budget. Multi-layer retries multiply attempt counts rapidly.

## 7. Deadlines, Timeouts, and Ambiguous Outcomes

Requests need an overall deadline to cap resource usage. Timeouts at each dependency must fit within that deadline while leaving room for error handling or response serialization.

For example, an API with a 3-second deadline might allocate 500 ms for data reads, 1.5 seconds for the payment dependency, and the remainder for processing and response. This is illustrative only; base timeouts on SLOs and real latency distributions.

When failover happens, requests may exhaust their deadline before clients receive outcomes. Servers should distinguish:

- Operations that definitely never started.
- Operations that definitely failed and rolled back.
- Operations that completed.
- Operations with ambiguous outcomes requiring lookup.

Do not turn every timeout into a terminal failed state. For financial or order transactions, unknown/pending status may require reconciliation against providers or authoritative data sources.

## 8. Transactions and Consistency During Switchover

Failover may happen while a request holds a transaction or spans multiple systems in a workflow. Distinguish local transactions from distributed workflows.

### 8.1. Database Transactions

If the connection closes before commit, the database typically rolls back uncommitted transactions. If commit succeeded but the commit response was lost, the client does not know the outcome. Use transaction IDs or idempotency keys to query state.

### 8.2. Outboxes and Messages

If a request writes business data and emits messages, the outbox pattern saves business changes and events in the same local transaction. A dispatcher publishes events after a new process starts. Consumers need idempotency because messages may be redelivered.

### 8.3. Sagas and External Side Effects

If a request calls multiple systems, rolling back one database cannot be assumed to undo provider side effects. Use sagas, pending states, compensating actions, or reconciliation. Failover testing must pause at multiple workflow steps to confirm workflows are not left stranded.

### 8.4. Reading from Replicas Post-Failover

Read requests immediately after switchover may hit lagging replicas or stale caches. If an API guarantees read-your-writes, route reads to consistent sources or pass version/commit tokens to wait for data convergence.

Do not check only HTTP 200. Compare versions, sequences, or transaction IDs to ensure responses do not regress to stale state.

## 9. Routing, DNS, and Client Connections

Post-failover, clients do not necessarily switch to the new target together. Residual state may include:

- DNS caches with unexpired TTLs.
- Connection pools retaining connections to old backends.
- Open HTTP keep-alive or HTTP/2 connections.
- Service mesh sidecars holding stale endpoint state.
- Unupdated client-side discovery caches.
- Session affinity pinning clients to old instances.
- Proxies retrying requests to another backend unaware a side effect already occurred.

Measure convergence time from when the new target becomes ready until new requests are actually processed there. Track both post-cutover requests still hitting the old backend and when old connections close.

### 9.1. DNS TTL

DNS TTL is only one factor in switchover time. Resolvers, runtimes, and connection pools can cache longer or apply custom rules. Never conclude failover is fast solely because a DNS record updated cleanly.

### 9.2. Session Affinity

Sticky sessions can keep users on old instances. If session state lives only in process memory, restarts lose sessions. Test externalized sessions, stateless cookies/tokens, or session migration mechanisms.

### 9.3. Proxy Retries

Proxies may auto-retry when backends reset connections. For writes, proxies do not always know whether the backend committed. Enable automatic retries only for safely retryable methods/cases; pass idempotency keys through proxies and verify zero duplicate side effects.

## 10. Request Types with Special Behavior

### 10.1. Read Requests

Reads are generally easier to retry than writes, though results may vary if the failover target reads from an unsynchronized replica. Define consistency requirements: eventual, read-your-writes, monotonic reads, or strong consistency.

### 10.2. Write Requests

Writes require commit boundaries, idempotency, and status lookup. Test commits before failover, commits during failover, and rollbacks after failover starts.

### 10.3. Uploads and Downloads

Uploads may send partial bodies when connections break. Use upload IDs, chunk indices, checksums, and resume support. Downloads need range requests or cursors if supported; otherwise clients must restart and verify content versions.

### 10.4. Streaming and WebSockets

Streaming responses, server-sent events, and WebSockets hold long-lived connections. Failover can sever connections even after the new service is ready. Specify client reconnect rules, cursors/sequences for resumption, deduplication, and gap detection.

### 10.5. gRPC

gRPC uses HTTP/2 and has distinct deadlines, status codes, and retry policies. A broken stream does not mean the server skipped the last message. For streaming RPCs, use sequence numbers, application-level ACKs, or resumption mechanisms to avoid message loss/duplication.

### 10.6. Long Polling

Long polling holds requests until data arrives or timeout expires. When draining, servers may close requests so clients issue fresh polls. Throttle reconnects and avoid all clients synchronizedly polling together.

## 11. Designing In-Flight Request Test Scenarios

A good test generates identifiable requests and deliberately triggers failover at different processing points.

| Scenario | Failover timing | What to verify |
|---|---|---|
| Request not yet at backend | After client send, before backend receive | Retries do not create invalid state |
| Request queued at server | Inside server queue | Request cancelled or continued per contract |
| In-flight read | While query runs | Timeouts, retries, and result consistency |
| In-flight write pre-commit | Before transaction commit | Consistent rollback or completion |
| In-flight write post-commit | After commit, before response | Retry returns original result, no duplicates |
| Request calling provider | After provider receives command while response is slow | Status lookup and idempotency |
| Streaming request | While sending/receiving chunks | Reconnect/resume, sequence, and checksums |
| Long-running request | Mid-workflow step | Safe job/checkpoint continuation |
| Many concurrent requests | During rolling or regional failover | Capacity, queues, retry storms, and SLIs |

### 11.1. Preparing the Workload

Generate a request set with:

- Unique request IDs and correlation IDs.
- Idempotency keys for side-effecting operations.
- Operation types and payload classes.
- Timestamps for client send, server receive, and dependency start.
- Expected states and completion deadlines.
- Data reconcilable after switchover.

Include short requests, long requests, and write requests to test different boundaries. Load must be representative yet stay within safe test environment limits.

### 11.2. Selecting Failover Trigger Points

Do not rely solely on random sleeps to hit timing windows. Use test hooks, barriers, or dependency stubs to pause requests at deterministic steps. Once confirming a request is in the target state, trigger failover and record timestamps.

### 11.3. Repeated Runs

Repeat each pause point multiple times to catch race conditions. Keep profiles, seeds, and configurations equivalent; preserve failed runs alongside successful ones. If processing times or replication lag shift, record actual conditions.

## 12. Pass Criteria for In-Flight Requests

Criteria must be set before running and tailored to request types.

| Attribute | Example criterion |
|---|---|
| Business outcome | Each logical request yields exactly one valid final outcome |
| Side effects | No duplicate transactions, charges, or events outside contract |
| Retries | Same idempotency key never creates a new operation |
| Ambiguous requests | Pending/unknown state exists with a lookup mechanism |
| Connections | New requests converge to the new target within deadline |
| In-flight | Requests drain, cancel, or retry per defined policy |
| Consistency | Read-after-write does not regress version beyond limits |
| Latency | p95/p99 and timeout rates return to target |
| Capacity | New target handles live load plus reasonable retry load |
| Recovery | Backlogs and pending transactions resolve within deadline |

Not all old requests must finish if the contract permits safe cancellation and retries. What is mandatory is that no ambiguous result is arbitrarily treated as success or failure.

## 13. Measuring Timing and Impact on RTO/SLO

Record milestones separately:

| Milestone | Meaning |
|---|---|
| T_send | Client begins sending request |
| T_receive | Backend receives request |
| T_start | Processing logic starts |
| T_commit | Side effect or transaction commits |
| T_response | Server sends response |
| T_client | Client receives full response |
| T_fault | Fault or failover begins |
| T_cutover | Router starts sending new requests to new target |
| T_new_ready | New target is ready for traffic |
| T_first_success | First request succeeds at new target |
| T_stable | SLIs remain stable over defined window |
| T_reconcile | Ambiguous requests finish reconciliation |

For a single request:

\[
\text{Client observed latency} = T_{client} - T_{send}
\]

For service recovery:

\[
\text{Service recovery time} = T_{stable} - T_{impact}
\]

Do not use T_cutover or T_new_ready as recovery time if end-to-end requests still fail. For writes with unknown status, report time to T_reconcile separately.

Track:

- In-flight request count at fault time.
- Completed, timed-out, reset, and retried request counts.
- Logical operations with multiple attempts.
- Requests with unknown outcomes.
- p50/p95/p99 during and after switchover.
- Error budget / burn rate of relevant SLIs.
- Routing and connection convergence time.
- Duplicate side effects or records needing reconciliation.

## 14. Observability and Evidence Correlation

Metrics show impact scope; logs and traces show which steps a request traversed. Propagate consistent correlation IDs and idempotency keys across clients, proxies, applications, and dependencies.

Useful metrics:

- In-flight requests by service/route.
- Request success/error/timeout and connection resets.
- Retry attempt count and retry budget consumed.
- Request duration histograms.
- Active, idle, and wait times for connection pools.
- Load balancer backend selection and connection draining.
- Database transaction commits/rollbacks.
- Dependency call latency and outcomes.
- Idempotency record states.
- Queue deliveries, ACKs, redeliveries, and lag.
- Readiness transitions, restarts, and instance lifecycle events.

### 14.1. What Should Logs Record?

Logs should include request ID, correlation ID, attempt number, appropriately masked/protected idempotency key, instance ID, processing status, and commit milestones. Never log secrets, tokens, or full sensitive payloads purely for testing.

An event logging a request timeout cannot tell you whether side effects committed. Reconcile with databases, provider sandboxes, or event logs.

### 14.2. Tracing Across Failover

Traces can break when an old process terminates. Client retries should start new spans while linking back to the original trace or operation ID if supported by the platform. This allows viewing multiple attempts as one logical operation.

Do not assume a broken trace means the request did not happen. Database, broker, or provider records may still confirm the side effect.

## 15. Complete Example: Checkout Awaiting Payment Gateway

Suppose a client submits a checkout request. The API creates a transaction, calls the payment provider, and updates order state. While the provider has received the command and is slow responding, the active API zone fails and traffic shifts to the standby zone.

### 15.1. Pre-Test Design

- Every checkout carries an order ID, transaction ID, and idempotency key.
- The payment stub supports accepting commands and delaying responses.
- The database records payment pending state and supports lookups.
- The standby zone API shares the same idempotency mechanism.
- Workload includes both reads and writes.
- Logs, traces, provider events, and database records join on IDs.

### 15.2. Creating the Scenario

1. Client submits checkout with idempotency key K.
2. Zone A API receives the request and calls the payment stub.
3. Stub records the transaction without returning a response yet.
4. Confirm the request is in-flight and the provider received the command.
5. Trigger failover, fencing, or zone A disconnect per scenario.
6. Client receives timeout/reset and retries with the same key K to zone B.
7. Zone B looks up status for K instead of initiating a new payment.
8. Provider returns the transaction status received earlier.
9. API updates order state and returns a consistent outcome.

### 15.3. Reconciliation

Verify:

- Only one payment transaction exists for key K.
- Order ID links to the correct transaction ID.
- Outbox/events emit the exact count required by contract.
- Client eventually receives the verified status.
- No order is marked paid without provider confirmation.
- No pending transactions are orphaned.

### 15.4. Illustrative Pass Criteria

- Requests may time out without creating duplicate charges.
- Retries with the same key return the initial operation's outcome or status.
- New requests route to zone B within deadline.
- Checkout SLI recovers within set RTO.
- Unknown transactions reconcile within business deadlines.
- Logs, traces, and transaction evidence allow full timeline reconstruction.

## 16. Example: In-Flight Read During Database Failover

A client reads order status from the API. The API queries a replica in zone A. Mid-query, the database fails over primary to zone B.

Possible outcomes:

- Query gets connection reset before returning results.
- Query reads stale state from the old replica prior to the latest transaction.
- Client retries to zone B and receives newer data.
- First request finishes late and its response arrives after the retry, causing the client to apply stale data over newer data.

To test, attach a version or sequence to order state. Clients or APIs must ensure stale results never overwrite newer state when responses arrive out of order. If the contract requires read-your-writes, route to consistent sources or pass version tokens.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming requests auto-migrate from old to new process | Old requests lost or state ambiguous | Define completion, cancellation, retry, or resume rules |
| Retrying every timeout | Side effects executed multiple times | Use idempotency and status lookup |
| Testing only routing of new requests | Misses in-flight requests | Hold requests at multiple processing stages |
| Stopping new connections while ignoring open streams | HTTP/2 or streaming requests severed | Drain streams and test protocol handling |
| Checking only HTTP status | Unknown whether transactions committed | Reconcile transactions and side effects |
| Retrying at multiple layers without a budget | Retry storms and target overload | Enforce one unified retry policy |
| Switching to an uncaught-up replica | Reads return stale data | Check versions, lag, and consistency |
| Dropping correlation IDs across retries | Cannot link attempts together | Propagate operation IDs and trace links |
| Treating partial responses as complete | Clients consume incomplete data | Checksums, cursors, or resume protocols |
| Ending tests when new requests succeed | Unknown transactions remain unresolved | Reconcile until recovery completes |

## 18. Pre-Conclusion Checklist

- [ ] In-flight requests are defined per processing stage.
- [ ] Workload includes short, long, read, write, and dependency-calling requests.
- [ ] Readiness and routing are verified before draining.
- [ ] Keep-alive connections, HTTP/2 streams, and session affinity are accounted for.
- [ ] Graceful drain has a deadline and policy for remaining requests.
- [ ] Forced failover is tested at pre-commit and post-commit points.
- [ ] Timeouts are distinguished from failed business outcomes.
- [ ] Side-effecting operations use idempotency keys or equivalent mechanisms.
- [ ] Retries have backoff, jitter, attempt limits, and retry budgets.
- [ ] Pending/unknown requests have lookup and reconciliation paths.
- [ ] Queues, transactions, outboxes, and side effects are reconciled.
- [ ] Read requests meet consistency requirements post-switchover.
- [ ] Streaming/uploads/downloads have clear resume or restart rules.
- [ ] In-flight counts, timeouts, retries, latency, routing convergence, and RTO are measured.
- [ ] SLI/SLO remain stable and no unresolved transactions remain.
- [ ] Metrics, logs, traces, and data evidence are saved by experiment ID.

In-flight requests during switchover must be managed as part of the failover process. Shifting new traffic addresses only future paths; existing requests still need completion, cancellation, or retries per contract. For writes, idempotency and reconciliation handle ambiguous commit states; for reads, consistency and response ordering must be verified; for long-lived connections, draining or resumption needs explicit rules. Only when requests yield accurate business outcomes, produce zero duplicate side effects, and SLIs/SLOs recover on time does testing prove a safe transition.