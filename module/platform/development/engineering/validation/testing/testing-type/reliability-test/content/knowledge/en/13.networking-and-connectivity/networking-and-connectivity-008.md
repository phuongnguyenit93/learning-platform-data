# Reconciling client-side timeouts with server-side work state

## Lesson objectives

When a client times out, the only immediate conclusion is that the client did not receive a result within its configured wait window. It does not prove the server stopped processing, skipped committing data, or avoided side effects. The request may have reached the server, work may still be running, the transaction may have committed while the response dropped, or a proxy may have timed out while upstream kept executing.

In distributed systems, separate the state of a network call from the state of business work. This lesson teaches how to reconcile both sides, propagate deadlines and cancellations, handle retries safely, and gather evidence confirming the final outcome of an operation.

After this lesson, you can:

- Distinguish client timeouts, proxy timeouts, server timeouts, and business completion states.
- Explain why timeouts or disconnections do not automatically cancel server-side work.
- Track a logical operation across multiple request attempts using operation IDs and idempotency keys.
- Design server-side job state models and status lookup APIs.
- Propagate deadlines/cancellations across tiers and identify safe cancellation points.
- Handle retries when prior call outcomes are unknown without creating duplicate transactions.
- Design fault-injection tests verifying timeouts, commits, response loss, and recovery.

## 1. Client-side timeouts are not final work outcomes

A client sends a request and waits for a response within a timeout. Once time expires, the client library may throw a timeout error, close the connection, or stop waiting. Yet the request may have traversed the network and entered server processing beforehand.

For example, a user submits an order creation request. Order Service reserves stock, writes the order to the database, and commits. Immediately afterward, the connection drops before the response reaches the client. The client sees a timeout, yet the order already exists. If the client resends a fresh request without idempotency, the system may create a second order.

### 1.1. Situations that can cause a client timeout

- The request was delayed or dropped on the network before reaching the server.
- The server received incomplete data or is waiting for resources before starting.
- The server accepted the request, yet a downstream dependency responded slowly.
- The server finished processing, yet the response was delayed, dropped, or blocked.
- A proxy/gateway timed out waiting on upstream and returned an error to the client while upstream kept running.
- The client hit its own deadline or cancelled without the server receiving cancellation.
- The connection closed while the server was processing or committing data.

Hence, a timeout describes a call outcome from the client's perspective. Work state must be determined from the server or authoritative data store.

### 1.2. Distinguishing timeout types

| Type | Where it occurs | What it indicates | What cannot be inferred alone |
|---|---|---|---|
| Connect timeout | Client during connection setup | Could not establish connection within limit | Whether server received a request in architectures with proxies/connection reuse |
| Request/write timeout | Client while sending request | Sending did not finish within limit | That server definitely received none or part of the request |
| Client read/response timeout | Client waiting for response | Client did not receive response in time | That server stopped or work failed |
| Proxy/gateway timeout | Proxy waiting on upstream | Proxy did not get upstream response in time | That upstream cancelled or rolled back work |
| Server processing timeout | Server or framework | Server enforced execution time cap | Whether side effects prior to timeout rolled back |
| Dependency timeout | Server calling downstream dependency | Downstream call missed its deadline | That the overall operation definitely failed |
| Job/queue deadline | Worker or orchestrator | Work exceeded its defined processing deadline | Whether the message is unprocessed, committed, or retrying |

Exact names and semantics depend on libraries, protocols, and configurations. When investigating, record where the timeout originated rather than logging a generic `TIMEOUT` label.

### 1.3. HTTP responses do not confirm upstream state

A gateway may return `504 Gateway Timeout` when it receives no timely upstream response. This does not prove upstream stopped. Likewise, a client may throw a timeout exception without receiving any HTTP status code.

`202 Accepted` normally indicates the server accepted work for processing, not that work finished. If an API uses asynchronous processing, return an operation ID and expose a way to poll terminal state.

Never infer business state solely from an intermediary's HTTP status code. Reconcile responses against operation state and committed data.

## 2. Separating request attempts from logical operations

A logical operation represents a single business intent, such as "create order X." A request attempt is one try by a client or service to execute that operation. Retries, reconnects, or redeliveries can spawn multiple attempts for one operation.

```mermaid
flowchart TD
    O[Logical operation: create one order] --> A1[Attempt 1]
    A1 --> T[Client timeout]
    O --> A2[Attempt 2 with same idempotency key]
    A2 --> S[Server looks up operation status]
    S --> R[Returns stored outcome or in-progress status]
```

Counting every attempt as an operation skews throughput and success metrics. Every attempt sharing one intent must reference a stable operation ID.

### 2.1. Required identifiers

| Identifier | Role |
|---|---|
| `operation_id` | Identifies the logical operation across its full business lifecycle |
| `idempotency_key` | Key identifying retries of the same intent within the defined API scope |
| `attempt_id` | Unique ID for each individual call or retry attempt |
| `request_id` | Identifies a request at a single hop or service |
| `trace_id` | Links spans across a distributed execution flow |
| `correlation_id` | Links logs/events belonging to the same operation or workflow |

Systems need not maintain six separate values, provided each ID's semantics and uniqueness scope are clear. A `trace_id` may change when a retry starts a new trace; `operation_id` must stay stable across attempts.

### 2.2. Scoping idempotency keys

Idempotency keys normally need scoping by tenant or principal, operation type, and endpoint. Servers should store the key alongside a request fingerprint. If the same key arrives with a different payload, reject or handle it per contract rather than silently returning another request's result.

Idempotency record retention must outlast the client's allowed retry and lookup window. If records expire too early, a late retry can re-execute side effects.

Idempotency keys do not replace authentication and authorization. Clients must be authorized for the operation before querying or receiving stored results.

## 3. Server-side work state model

Servers must persist business state independently of open HTTP/RPC sockets. A clean state model might include:

| State | Meaning |
|---|---|
| `RECEIVED` | Server received and identified the operation |
| `ACCEPTED` | Operation was accepted for processing |
| `RUNNING` | Work is actively executing |
| `COMMITTING` | Executing the commit point or final persistence step |
| `SUCCEEDED` | Work completed per business contract |
| `FAILED` | Work ended in a confirmed terminal failure |
| `CANCEL_REQUESTED` | Cancellation was requested, not yet confirmed stopped |
| `CANCELLED` | Work stopped and created no further side effects per contract |

`UNKNOWN` is typically an observer-side classification when authoritative state cannot be fetched yet, rather than a terminal state stored by the server. Never mark an operation `FAILED` solely due to a client timeout before the server determines the outcome.

### 3.1. State transitions must follow strict rules

An operation must not jump arbitrarily between states. For example:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> ACCEPTED
    ACCEPTED --> RUNNING
    RUNNING --> COMMITTING
    COMMITTING --> SUCCEEDED
    RUNNING --> FAILED
    ACCEPTED --> FAILED
    RECEIVED --> CANCELLED
    ACCEPTED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
```

Transitions from `CANCEL_REQUESTED` to `SUCCEEDED` or `FAILED` reflect race conditions: cancellation arrived as work approached commit or hit a terminal error. Terminal states must reflect reality rather than merely echoing that the client asked to cancel.

Never allow `SUCCEEDED` to revert to `CANCELLED` due to a late cancel request. If business rules require undoing a committed outcome, that is a separate compensating operation with its own ID and audit trail.

### 3.2. Durable state persistence

If operation state lives only in process memory, a server restart destroys lookup capability. For operations with important side effects, persist state and result references in durable storage.

Useful fields:

- Operation ID, idempotency key, and request fingerprint.
- Tenant/principal and operation type.
- Current state and state version or sequence number.
- Received, started, committed, and completed timestamps.
- Deadline, cancellation request, and terminal outcome.
- Related transaction, record, or message references.
- Normalized terminal error and retry eligibility metadata.

State updates require atomicity or concurrency control. Two workers must never overwrite terminal state in arbitrary order.

## 4. Reconciling state via APIs

For long-running operations or calls vulnerable to response loss, clients need a status lookup path independent of the original request.

### 4.1. Synchronous API pattern with operation IDs

The client sends a stable operation ID or idempotency key. The server returns the terminal result if finished, returns an in-progress status if still running, or creates a new operation if unseen and valid.

Example:

```http
POST /orders
Idempotency-Key: order-intent-8f31
X-Operation-ID: op-order-8f31
Content-Type: application/json

{"cart_id":"cart-test-42"}
```

If the client times out, it can look up status:

```http
GET /operations/op-order-8f31
```

Illustrative status response:

```json
{
  "operation_id": "op-order-8f31",
  "status": "RUNNING",
  "accepted_at": "2026-12-10T03:00:00Z",
  "last_updated_at": "2026-12-10T03:00:02Z",
  "result": null
}
```

Once finished, querying the same operation ID returns the terminal state and result reference. The client never spawns a new operation just because the first POST timed out.

### 4.2. Asynchronous API pattern

For long jobs, the API may return `202 Accepted` with an operation ID and status URL:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-report-17
Retry-After: 2
Content-Type: application/json

{"operation_id":"op-report-17","status":"ACCEPTED"}
```

Clients poll with backoff or listen for callbacks/events if supported. Receiving `202` only proves acceptance; clients must still wait for `SUCCEEDED`, `FAILED`, or `CANCELLED`.

### 4.3. Status lookups require appropriate consistency

If an operation just committed on the primary database while the status endpoint reads a lagging replica, the client may observe `RUNNING` even though it succeeded. This is not necessarily a business bug, yet the API must define status staleness and handling.

For critical terminal states, read from the authoritative source or apply version/sequence checks so stale state never overwrites newer state. Under eventual consistency, return timestamps/versions and guide clients to retry status lookups rather than creating a new operation.

## 5. Client timeouts, server deadlines, and cancellation

Timeouts, deadlines, and cancellations are related yet distinct:

- **Timeout:** wait or execution cap on a single component.
- **Deadline:** absolute point in time beyond which the operation may no longer proceed per policy.
- **Cancellation:** explicit signal requesting active work to stop.

A client timeout does not automatically become a server cancellation. To halt work, cancellation signals must propagate to the executing tier and be honored in server code at safe checkpoints.

### 5.1. Propagating deadlines across tiers

Suppose a client holds a 3-second total deadline. The request crosses a gateway, Order Service, Inventory Service, and a database. Never give every tier its own 3-second timeout, or total execution can far overrun the client's deadline.

Instead, propagate the deadline or remaining time budget. Each downstream call uses a cap less than or equal to the remaining budget, reserving margin for upstream processing and response delivery.

Illustrative budget:

| Hop | Planned max budget |
|---|---:|
| Gateway and auth | 200 ms |
| Order Service internal work | 300 ms |
| Inventory dependency | 900 ms |
| Database commit | 700 ms |
| Response delivery and margin | 400 ms |
| Total | 2,500 ms |

The remainder of the 3-second deadline provides headroom for variance and overhead. Exact figures must reflect real latencies and system SLOs.

Across multiple hosts, avoid comparing absolute wall-clock deadlines if clock skew is significant. Protocols/frameworks may transmit remaining timeout or absolute deadlines via specific semantics; verify platform behavior.

### 5.2. Cancellation propagation

When a client cancels a request, the framework may emit a cancellation signal. Servers should actively check that signal and forward it to supporting dependencies or workers.

Key caveats:

- Closed HTTP connections are not always detected immediately by servers.
- Proxies may keep upstream connections open after the client disconnects.
- Some client libraries stop waiting without sending a cancel signal to the server.
- Queued jobs may keep running even after the originating HTTP request closes.
- Database queries or external API calls may not support immediate cancellation.

For accepted asynchronous work, cancellation typically requires a dedicated endpoint—such as `POST /operations/{id}/cancel`—rather than relying on closing the initial socket.

### 5.3. Cancelling at safe points

Servers should check cancellation at boundaries where stopping preserves invariants:

- Before starting an expensive step.
- Between independent batches or items.
- Before persisting irreversible side effects.
- Right before transaction commit.
- After calling a dependency if results remain uncommitted.

Once a transaction commits, late cancellation cannot un-happen the outcome. The server must return success or trigger a compensating operation if business rules require reversal.

### 5.4. Deadlines do not automatically roll back

A server may abort waiting on a dependency at deadline expiration while earlier side effects already committed. Rollback occurs only within transactions and scopes supporting it. Across multiple services or message queues, no automatic distributed transaction rolls back every side effect.

Therefore, when a timeout strikes near commit, inspect actual data state rather than guessing from exceptions.

## 6. Handling retries when prior call outcomes are unknown

Retries improve completion rates on transient faults, yet uncontrolled retries amplify load and spawn duplicate side effects.

### 6.1. Never retry blindly after timeouts

When a client times out, possibilities include:

1. The request never reached the server.
2. The server received it but has not started.
3. The server is actively processing.
4. The server failed prior to commit.
5. The server committed, yet the response dropped.
6. The server finished, yet the status endpoint has not updated or a read replica lags.

Each case demands different handling. When uncertain, query the operation by stable ID first or resend the same idempotency key per API contract.

### 6.2. Safe retry rules

- Reuse the same idempotency key across all attempts of the same logical operation.
- Cap retry counts and total retry duration.
- Apply exponential backoff and jitter to avoid synchronized retries.
- Retry only recoverable errors per policy.
- Never retry validation or authorization failures as though they were transient network errors.
- Check operation status before creating a new operation when prior outcomes are unknown.
- Track attempt counts separately from logical operation counts.

### 6.3. Same key with differing payloads

If a client resends an existing idempotency key with a modified payload, the server must detect the fingerprint mismatch. Return a conflict error per contract without triggering new side effects.

If the key exists and the operation is still running, the server may return current status or wait/return stored results once complete. Never launch a second worker just because a client resent the key.

### 6.4. Idempotency retention windows

Key retention must cover client retry windows, operation runtime, post-timeout lookups, and potential redeliveries. For long-running operations, terminal states and keys may need longer retention than standard cache entries.

Purge idempotency records only once the operation is terminal and retry/lookup windows have expired per contract. Retention policies must balance deduplication safety, storage size, and data governance.

## 7. Commit boundaries and indeterminate outcomes

The commit point is the boundary after which business side effects take effect under the contract. Client timeouts before versus after this point carry sharply different semantics.

### 7.1. Timeout before commit

If the server confirms the operation did not commit and stopped safely, its state may be `FAILED` or `CANCELLED` depending on cause. Clients may retry if policy allows and the operation is protected by idempotency.

### 7.2. Timeout after commit

If data committed yet the response failed to reach the client, the server must keep state `SUCCEEDED` and let clients retrieve the outcome. Never roll back committed data just to make a client timeout look like a failure.

### 7.3. Timeout during commit

This is the hardest window: client or service does not know whether the transaction committed. Query status by transaction ID, operation ID, or business key at the authoritative source.

If the database exposes transaction status or commit records, rely on that evidence. While outcomes remain undetermined, hold `UNKNOWN` state in the orchestrator until reconciliation resolves it. Never fire a new transaction under a different ID just to "try again."

### 7.4. Multiple side effects across services

One operation may write to a database and emit events, or call multiple dependencies. If one step succeeds and the next times out, the operation may be partially applied.

Common patterns:

- Transactional outbox to couple data commits with event recording.
- Idempotent consumers so message redeliveries cause no duplicate side effects.
- Sagas/compensation to handle distributed steps needing reversal.
- Operation state machines to track progress and terminal state.

Never assume a single local ACID transaction spans multiple services and message brokers.

## 8. Practical example: client timeout during order creation

Suppose a client submits an order creation request. Order Service reserves stock, writes the order to its database, and emits `OrderCreated` so consumers update inventory and send notifications.

### 8.1. Possible sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Order DB
    participant B as Broker
    C->>G: POST /orders + idempotency key
    G->>O: Forward request + operation ID
    O->>D: Create operation and order
    D-->>O: Commit succeeds
    O->>B: Publish OrderCreated/outbox
    Note over C,G: Client times out before receiving response
    G--xC: Response never reaches client
    B-->>O: Publish confirmed
    C->>G: GET /operations/{operation_id}
    G->>O: Query status
    O->>D: Read operation status
    D-->>O: SUCCEEDED + order reference
    O-->>G: Return terminal state
    G-->>C: SUCCEEDED + order ID
```

The client timeout does not erase the order. Subsequent status lookup returns the committed outcome without creating a second order.

### 8.2. Correct client behavior

1. Generate an operation ID/idempotency key for the order intent.
2. Submit the request and persist the key before awaiting the response.
3. If a terminal result arrives, display that status.
4. On timeout, temporarily mark the result unknown.
5. Query the operation using the same ID or resend the same key per contract.
6. Allow creating a new intent only when the user genuinely starts a new operation.

Avoid displaying "order definitely failed" solely because the client timed out. Display verifying or processing states where supported by the product.

### 8.3. Correct server behavior

- Persist operation ID and idempotency key at or before the appropriate acceptance boundary.
- When receiving an existing key, return current status or the stored outcome.
- Create at most one side effect per logical operation.
- Record terminal state after commit and all mandatory business criteria succeed.
- Expose authenticated operation status lookups.
- Retain audit evidence for reconciliation if responses drop.

## 9. Designing reliability tests for timeouts and server states

Do not only verify that the client timed out. Verify server-side operation state, final data, retries, and status lookup behavior.

### 9.1. Scenario matrix

| Scenario | Fault/condition | Behavior to verify |
|---|---|---|
| Request never reaches server | Block connection before request intake | Zero operations/side effects; retry with same key succeeds cleanly |
| Server still processing | Increase dependency latency until client times out | Server state stays tracked; cancellation/deadlines act per design |
| Response lost after commit | Allow commit, then drop response on return path | Operation remains `SUCCEEDED`; retries create no duplicate data |
| Proxy timeout | Gateway times out before upstream | Verify whether upstream continues or halts per actual policy |
| Client cancels before commit | Send cancellation during a cancellable step | Operation transitions to `CANCELLED` if stopped safely |
| Cancel near commit | Send cancellation as transaction commits | Terminal state reflects actual commit, never falsely reports cancelled |
| Server restart | Restart after operation accepted | Durable state and worker recovery create zero duplicate side effects |
| Queue redelivery | Consumer finishes work, then ack drops | Idempotency blocks repeated business processing |
| Slow status store | Slow down status lookup store | Client does not spawn new operations just because status queries are slow |
| Concurrent retries | Multiple attempts share one key | Only one logical operation executes |

### 9.2. Example test: response loss after commit

Hypothesis: if the server commits an operation and the response drops, the client can look up the outcome and retry with the same idempotency key without creating a second side effect.

Steps:

1. Generate a unique operation ID and idempotency key for test data.
2. Send the request to the server in an isolated environment.
3. Wait for telemetry or test hooks confirming transaction commit.
4. Drop the response on the client return path or trigger a proxy timeout.
5. Verify the client saw a timeout while the server holds the operation record.
6. Query status by operation ID.
7. Resend the request with the same idempotency key.
8. Verify the server returns the stored outcome and creates no second record/side effect.
9. Reconcile the database, events, and downstream consumers.

Pass criteria: the operation ends with one valid business result; the client resolves the outcome; side effects never exceed one; states and timestamps match commit evidence.

### 9.3. Example test: cancellation before commit

1. Start an operation in the test environment.
2. Pause deterministically at a pre-commit step.
3. Trigger cancellation via the defined mechanism.
4. Verify the cancel signal reaches the server and supporting dependencies.
5. Confirm the operation transitions to `CANCELLED` once workers actually halt.
6. Reconcile to ensure zero unauthorized side effects occurred.
7. Verify resources are released and background work does not continue.

Never treat a closed client socket as proof that cancellation finished. Inspect server state and data.

## 10. Telemetry and evidence to collect

To reconcile both ends, capture a timeline linking client attempts, server operations, and dependencies.

### 10.1. Key timestamps

- `client_request_started_at`
- `server_request_received_at`
- `operation_accepted_at`
- `server_processing_started_at`
- `client_timeout_at`
- `cancellation_requested_at`
- `cancellation_observed_at`
- `commit_started_at`
- `commit_completed_at`
- `operation_completed_at`
- `response_sent_at`
- `client_response_received_at`

Not every system exposes every timestamp. Document measurement sources and clock sync accuracy. Use monotonic clocks for durations within one process; use synchronized wall-clock timestamps when correlating across hosts.

### 10.2. Metrics

Track at minimum:

- Client timeout rates by endpoint and timeout type.
- Server operation completion rates and goodput.
- Operations continuing to execute after client timeout.
- Operations completing after client timeout.
- Operations in unknown states and their ages.
- Cancellation requests, cancellation success rates, and cancellation latency.
- Retry attempts per logical operation.
- Duplicate operations/side effects and idempotency conflicts.
- In-flight work, queue depth, worker utilization, and dependency latency.
- Gap between commit time, operation completion, and response send time.

A helpful metric is the fraction of work continuing after client timeout. This need not be zero: some operations are designed to proceed asynchronously. Evaluate whether that work is intentional, resource-bounded, and queryable.

### 10.3. Logs and traces

Logs should include operation ID, attempt ID, request ID, trace ID, prior/new states, timeout source, and cancellation events. Traces should capture dependency spans and server processing duration even when clients never receive responses.

For async workers, propagate operation IDs and trace contexts in message headers. If a consumer starts a new trace, include a correlation ID linking back to the originating operation.

### 10.4. Data evidence

Reconcile authoritative stores using operation IDs/idempotency keys:

- Does a committed record exist?
- Do multiple records exist for one intent?
- Were matching messages/events published and consumed?
- Does operation state match transactions and side effects?
- Did any work continue running after reporting `CANCELLED`?

Never rely solely on application logs when a database or downstream system is the source of truth for commit state.

## 11. Evaluating timeouts against SLIs/SLOs and goodput

Timeout rate is a useful SLI yet insufficient for judging business outcomes. A client timeout can pair with server-side success; conversely, a fast client response can hide unfinished asynchronous work.

Evaluate together:

- **Client-perceived availability:** whether clients receive results within bounds.
- **Operation success:** whether logical operations finish cleanly per business rules.
- **Goodput:** valid operations completing on time per unit of time.
- **Latency:** client wait time, server processing time, and end-to-end completion time.
- **Cancellation effectiveness:** whether work actually stops once cancellation is accepted.
- **Correctness/consistency:** whether data is missing, duplicated, or mismatched after retries/timeouts.

Never strip client timeouts from SLIs simply because the server eventually finished. If users need results within deadlines, missing the deadline remains a failed user experience. Equally, do not mark an operation failed in server reports if data shows it committed. Report both perspectives separately and link them by operation ID.

## 12. Safety and post-test recovery

Timeout/cancellation scenarios can leave background jobs running or states undetermined. Before closing a run:

1. Stop issuing new operations and halt fault injection.
2. Identify any `RUNNING`, `CANCEL_REQUESTED`, or `UNKNOWN` operations.
3. Query authoritative sources and wait within defined bounds.
4. Cancel lingering work if permitted by policy and safe to do so.
5. Reconcile operation IDs, transactions, messages, and side effects.
6. Confirm zero operations marked `CANCELLED` produced delayed side effects.
7. Monitor workers, queues, connections, and resource utilization back to baseline.
8. Archive timelines, traces, logs, terminal states, and reconciliation reports.

If an operation remains indeterminate, log an exception and assign an owner; do not delete data or idempotency records needed for investigation. For incident-recovery tests, also measure RTO/RPO against agreed functional and data milestones.

## 13. Sample record for a timed-out operation

```yaml
experiment_id: REL-TIMEOUT-001
run_id: RUN-20261210-008
operation:
  operation_id: op-order-8f31
  idempotency_key_ref: key-order-8f31
  operation_type: create_order
  request_fingerprint: sha256:example
attempts:
  - attempt_id: attempt-1
    client_started_at: "2026-12-10T03:00:00Z"
    client_timeout_at: "2026-12-10T03:00:02Z"
    outcome: CLIENT_TIMEOUT
server:
  accepted_at: "2026-12-10T03:00:00.120Z"
  state_at_client_timeout: COMMITTING
  commit_completed_at: "2026-12-10T03:00:02.180Z"
  final_state: SUCCEEDED
  result_ref: order-test-00042
reconciliation:
  duplicate_side_effects: 0
  data_integrity: PASS
  status_query_matches_commit: true
```

These IDs and timestamps are illustrative. In practice, store timezones, clock skews, timestamp sources, and commit evidence references. Never put secrets or personal data into records.

## 14. Common mistakes

- **Treating client timeout as server failure:** ignores that the server may still be running or already committed.
- **Retrying with a new operation ID:** risks creating duplicate side effects.
- **Counting attempts instead of logical operations:** distorts throughput and goodput.
- **Assuming closing a TCP socket cancels work:** servers or proxies may continue executing.
- **Setting independent timeouts at every layer:** total runtime exceeds the end-to-end deadline.
- **Lacking a status lookup API:** clients cannot tell running, succeeded, and failed apart.
- **Storing state only in memory:** server restarts destroy reconciliation capability.
- **Marking cancelled immediately upon cancel request:** work may already be committed or still running.
- **Rolling back after timeout without checking commit:** corrupts data or triggers unneeded compensation.
- **Confusing accepted with completed:** mistaking `202 Accepted` for finished work.
- **Omitting attempt IDs and operation IDs:** breaks correlation across clients, servers, and workers.
- **Relying solely on client logs:** lacks proof of server-side data state.

## 15. Completion checklist

- [ ] Client, proxy, server, and dependency timeouts are distinguished.
- [ ] Logical operations are separated from individual request attempts.
- [ ] Operation IDs/idempotency keys remain stable across retries.
- [ ] Server state model and valid state transitions are defined.
- [ ] Critical operation states are persisted durably.
- [ ] Clients can look up operation status after timeouts.
- [ ] Deadlines propagate across layers within an end-to-end budget.
- [ ] Cancellations propagate and are checked at safe checkpoints.
- [ ] Retries use bounds, backoff/jitter, and create zero duplicate side effects.
- [ ] Timeouts before commit, after commit, and during commit are tested.
- [ ] Response loss, proxy timeouts, server restarts, and cancellation races are tested.
- [ ] Metrics/logs/traces correlate client attempts with operations and commits.
- [ ] Data, messages, duplicates, and unknown operations are reconciled.
- [ ] Background tasks, backlogs, and resources return to expected states.

Client timeouts indicate the client did not receive a result in time; server-side operation states reveal whether work was accepted, is running, committed, or failed. Linking both views with operation IDs, idempotency, and commit evidence allows safe retries, prevents duplicate transactions, and lets users determine outcomes even during network disruptions.
