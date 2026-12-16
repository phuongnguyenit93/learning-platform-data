# Does a Timeout Cancel Background Work or Only Stop Waiting for the Result?

A timeout is often misunderstood as an operation that automatically halts work. In reality, a timeout only sets a time limit on a specific wait or processing activity. When that limit expires, a client may stop waiting for a response, an HTTP client may close the request, a gateway may stop waiting on an upstream service, or a worker may mark an attempt as expired. None of these actions automatically guarantee that downstream work has stopped.

To truly cancel work, the system must propagate a cancellation signal to the executing component, that component must recognize the signal, check it at safe points, and halt or compensate side effects according to business rules. In distributed systems, cancellation signals can arrive late, fail to reach the worker, or arrive after results have already committed. Therefore, the caller's timeout state and the job's actual state must be tracked separately.

This lesson distinguishes timeout, deadline, and cancellation; analyzes behavior across frontend, HTTP client, gateway, server, queue, worker, and dependencies; explains why retrying after a timeout can spawn duplicate work; and guides how to design, test, and record evidence so you know whether work stopped, is still running, or completed after the caller timed out.

## 1. Timeout, Deadline, and Cancellation Are Three Distinct Concepts

These three concepts often appear together, yet they are not synonymous:

| Concept | Meaning | Direct effect |
|---|---|---|
| Timeout | Time limit on waiting for or executing an operation | Upon expiry, the wait or attempt reports a timeout |
| Deadline | Absolute point in time by which work must finish or stop continuing | Components share a timestamp to decide how much processing time remains |
| Cancellation | Request to stop running or pending work | Executing component must receive and handle the cancel signal |

Example: a client sets a 5-second timeout when calling an API. After 5 seconds, the client stops waiting. That only proves the response did not arrive within 5 seconds; the server may still be processing.

If a request carries a 5-second deadline and the server propagates that deadline to dependencies, each component can proactively stop when remaining time hits zero. However, a deadline will not stop code that never checks the deadline.

If a client sends a cancel request for a job, the worker must receive that signal and stop at a safe point. If the worker already committed a transaction or sent an email, cancellation may arrive too late to reverse the side effect.

## 2. At Which Layer Does a Timeout Occur?

A single request flow can involve multiple independent timeouts:

~~~text
Browser / Client
    |
    | client request timeout
    v
Load balancer / Gateway
    |
    | upstream response timeout
    v
API server
    |
    | server execution deadline
    v
Queue / Broker
    |
    | message visibility / lease timeout
    v
Worker
    |
    | job deadline / step timeout
    v
Database / External dependency
      connection, query, read, write timeout
~~~

Each timeout has its own meaning:

- Client timeout: caller stops waiting for a response.
- Gateway timeout: gateway stops waiting on upstream and may return 504.
- Server deadline: application limits request processing duration.
- Queue visibility/lease timeout: message may be redelivered if unacknowledged or if lease is not renewed.
- Worker timeout: an attempt or job exceeds its allowed time.
- Dependency timeout: database or external service call fails to finish in time.

An outer-layer timeout does not prove inner layers stopped. For example, a gateway returns 504 while the backend continues querying the database and committing results. A message whose visibility timeout expires can be redelivered while the old worker keeps running if that worker never actually stopped.

## 3. Client Timeouts Usually Only Stop Waiting

Suppose a client calls a report-generation endpoint:

~~~http
POST /reports
~~~

The client waits at most 5 seconds. After 5 seconds, the HTTP library throws a timeout exception. At least three possibilities exist:

1. The request never reached the server.
2. The server received it but has not started processing.
3. The server received it and is still processing, or already finished but the response was delayed/lost.

The client usually cannot distinguish these cases from the timeout exception alone.

For side-effect-free GETs, the caller may retry per policy. For POSTs creating orders, payments, or jobs, blind retries can create a second record or task. The client needs an idempotency key or operation ID to look up the outcome of the previous submission.

Exception names like `SocketTimeoutException`, `TimeoutException`, or `AbortError` indicate which wait expired or was aborted on the client side; they are not proof that the server cancelled the work.

## 4. Does Aborting an HTTP Request Cancel Server Processing?

When a browser or HTTP client aborts a request, the connection may close or the stream may cancel. The server may detect that the client disconnected, but subsequent behavior depends on the server framework and application code.

Some servers can:

- Detect that the socket closed.
- Cancel response reads/writes.
- Emit a cancellation signal for the request scope.
- Cancel downstream calls if the framework supports propagation.

Yet application code may keep running if:

- Work was already handed off to an executor or queue.
- Running tasks do not check for cancellation.
- A database transaction is running detached from the request lifecycle.
- Messages were already published or external services called.
- The framework does not translate disconnect into cancellation.

Consequently, an HTTP abort primarily affects the client/server connection and request lifecycle. Do not assume it deletes an enqueued job or reverses committed side effects.

## 5. Synchronous and Asynchronous APIs Have Different Semantics

With synchronous APIs, the response typically represents the processing outcome within the same interaction. If the server supports cancellation, client disconnect may propagate into the request handler, though this is not universally guaranteed across frameworks.

With asynchronous APIs, the response typically confirms acceptance or operation creation:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-123
~~~

~~~json
{
  "operationId": "op-123",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-123"
}
~~~

After returning 202, the API request may already be over while the job sits in the queue. Client timeouts while polling status do not cancel the operation. To cancel, the API requires an explicit action, such as:

~~~http
POST /operations/op-123/cancellation
~~~

Or a clearly contracted cancel endpoint. The cancel request response may itself be 202 Accepted because cancellation also requires asynchronous worker handling.

## 6. State Model for Jobs and Cancellation Requests

Do not use a single boolean `cancelled` field to represent the entire process. Define an explicit state machine:

| State | Meaning |
|---|---|
| ACCEPTED | System recorded the operation |
| QUEUED | Waiting for a worker |
| RUNNING | Worker is processing |
| CANCEL_REQUESTED | Cancellation request has been recorded |
| CANCELLING | Worker is stopping at a safe point or running compensation |
| CANCELLED | Work stopped according to defined rules |
| SUCCEEDED | Work finished before cancellation took effect |
| FAILED | Work failed |
| TIMED_OUT | Job/attempt deadline expired per policy |
| UNKNOWN | Outcome undetermined after lost contact or crash |
| PARTIAL | Partial side effects completed and need follow-up |

Terminal states usually include SUCCEEDED, FAILED, CANCELLED, and TIMED_OUT, whereas UNKNOWN or PARTIAL may require reconciliation before closure.

A cancellation flow might look like:

~~~text
QUEUED -> CANCEL_REQUESTED -> CANCELLED

RUNNING -> CANCEL_REQUESTED -> CANCELLING -> CANCELLED
                                   |
                                   +-> PARTIAL
                                   |
                                   +-> SUCCEEDED
                                   |
                                   +-> FAILED
~~~

If the job completes before the cancel signal takes effect, the final outcome may still be SUCCEEDED. The API must clearly define precedence when completion and cancellation race.

## 7. Cancellation Must Be Propagated to Workers

To cancel an asynchronous job, the system needs a signaling mechanism:

- Update the operation state in the database.
- Send a cancellation message to a queue or control channel.
- Set a cancellation flag in a shared store.
- Call the worker's or dependency's cancel API.
- Pass a token/context across call layers.
- Revoke a lease or instruct the worker to stop per protocol.

A common approach stores the cancel request alongside the operation ID:

~~~sql
UPDATE operations
SET cancel_requested_at = now(),
    status = 'CANCEL_REQUESTED'
WHERE operation_id = :operation_id
  AND status IN ('QUEUED', 'RUNNING');
~~~

The worker checks status at safe points. If the job is already terminal, the update matches nothing or returns a conflict per contract.

Recording `CANCEL_REQUESTED` alone does not mean the job has stopped. The system needs worker confirmation or a reconciliation process before reporting `CANCELLED`.

## 8. Cooperative Cancellation and Safe Stop Points

In cooperative cancellation, the executing component actively checks the cancel signal. Example:

~~~java
for (Record record : records) {
    cancellationToken.throwIfCancellationRequested();

    process(record);
    persistCheckpoint(record.id());
}
~~~

Workers only stop at points where data remains consistent. Stopping mid-way through a non-atomic operation can leave partial data behind.

Cancellation checkpoints should be placed:

- Before starting a side-effecting step.
- Between data batches or chunks.
- Before calling a slow dependency.
- After one step finishes and before the next begins.
- Before committing if a transaction can be safely aborted.
- Before emitting events or sending notifications.

Do not check cancellation only once at worker startup if the job can run long. Also avoid checking on every instruction if overhead is high; pick checkpoints aligned with business boundaries and recoverability.

## 9. Cancellation Is Not Rollback

Stopping work and undoing side effects are two different things.

Consider a 10,000-record import job:

- The worker already wrote 4,000 records.
- The caller sends cancel.
- The worker stops before the next batch.

The job stopped, yet the first 4,000 records remain. The accurate state may be `PARTIAL` or `CANCELLED_WITH_PARTIAL_RESULT` depending on the contract, along with the processed record count.

Full rollback requires all changes to reside inside a single uncommitted, rollback-capable transaction. For long-running or multi-system work, one giant transaction is usually impractical.

You may need:

- Checkpointing and resume.
- Compensating actions.
- Deleting operation-owned data by ownership.
- Marking resources as incomplete.
- Reconciliation to determine which side effects occurred.
- Preserving evidence for investigation.

Never report "fully cancelled" if an irreversible side effect already occurred.

## 10. Thread Interruption Does Not Guarantee Code Stopped

In Java, `Future.cancel(true)` requests interrupting the executing thread if the task is already running. It does not force the JVM to stop it immediately. Code must respond to interrupts or call blocking APIs that support interruption.

Cooperative handling example:

~~~java
void processItems(List<Item> items) {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Cancellation requested");
        }

        process(item);
    }
}
~~~

If code catches `InterruptedException`, it usually needs to restore the interrupt flag or propagate an exception up to the orchestrator:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Worker interrupted");
}
~~~

Never swallow interrupts and continue running as if nothing happened. Also never use `Thread.stop()` to force termination, as it can corrupt invariants and leave locks/resources in unsafe states.

`CompletableFuture.cancel()` likewise does not guarantee all upstream or downstream work stops. Understand how executors, suppliers, HTTP clients, and dependencies are wired together.

## 11. Cancellation in JavaScript and the Browser

With the Fetch API, `AbortController` lets you cancel waiting/reading responses on the client side:

~~~javascript
const controller = new AbortController();

const timeoutId = setTimeout(() => {
  controller.abort();
}, 5000);

try {
  const response = await fetch("/api/reports", {
    method: "POST",
    signal: controller.signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  return await response.json();
} catch (error) {
  if (error.name === "AbortError") {
    // Client aborted the request.
    // Cannot conclude the server stopped processing.
  } else {
    throw error;
  }
} finally {
  clearTimeout(timeoutId);
}
~~~

This snippet aborts the browser request after 5 seconds. If the server already enqueued a job, the job may keep running. If the product requires cancelling background work, the frontend must call a cancellation endpoint with the operation ID and track cancellation status.

Distinguish `AbortError` triggered by your timeout from component unmount or user navigation. Those causes may carry different business meanings.

## 12. Database and Transaction Timeouts

A database query timeout can cancel a query, but the outcome depends on the driver, database engine, and transaction state.

Distinguish between:

- Connection timeout: could not acquire a connection.
- Statement/query timeout: statement exceeded allowed duration.
- Lock timeout: could not acquire lock within limit.
- Transaction timeout: transaction lived too long per policy.
- Client socket timeout: client stopped waiting for a response from the database.

If a statement timeout occurs inside a transaction, the transaction may enter an aborted state requiring rollback. Never proceed to commit a transaction after an error if the engine marked the transaction failed.

If the client loses connection during commit, the commit outcome may be unknown to the client: the database may have committed while the acknowledgement was lost. Query state using a transaction/business ID or idempotency key rather than retrying an unprotected mutation.

## 13. Timeouts in HTTP Clients and Downstream Calls

A worker may call multiple dependencies. Each call needs its own timeout contained within the job's overall deadline.

Example:

~~~text
Job deadline: 30 seconds
  |
  +-- Read source:       max 5 seconds
  |
  +-- Transform:        remaining budget
  |
  +-- Write storage:     max 10 seconds
  |
  +-- Publish event:     remaining budget
~~~

Do not set any step timeout longer than the overall deadline. If a job has 2 seconds left while a downstream client uses a 20-second timeout, the worker can run past the deadline.

Before each call, calculate remaining time and clamp the timeout to the budget. When a downstream call times out, determine whether the provider-side operation may have completed even though no response arrived. For resource-creating operations, use an idempotency key or query state before retrying.

## 14. Propagating Deadlines Across Services

In multi-service systems, deadlines should be propagated via request context or standardized metadata. Each service calculates remaining time instead of starting a fresh full timeout.

Example:

~~~text
Caller deadline: 12:00:10.000
  |
  +-- Gateway receives at 12:00:01.000
  |      remaining: 9 seconds
  |
  +-- Service A receives at 12:00:02.000
  |      remaining: 8 seconds
  |
  +-- Service B receives at 12:00:04.000
         remaining: 6 seconds
~~~

If every service sets an independent 10-second timeout, the entire flow can take far longer than the caller expects.

Absolute deadlines must account for clock skew across machines. Many RPC frameworks propagate deadlines as remaining duration or via metadata with dedicated semantics to minimize clock-skew effects. Use standard framework mechanisms rather than inventing ad-hoc headers without a contract.

## 15. Queue Visibility Timeouts and Worker Leases

With queues that use visibility timeouts or leases, the broker temporarily hides a message after delivering it to a worker. If the worker fails to ACK or renew the lease on time, the message may be redelivered.

This does not automatically stop the old worker.

A possible scenario:

1. Worker A receives the message.
2. Worker A takes longer than the visibility timeout.
3. Broker redelivers the message to Worker B.
4. Workers A and B process the same operation concurrently.
5. Both produce side effects unless deduplication or locking prevents it.

Choose an appropriate visibility timeout, renew leases for long jobs, and use idempotency/claim mechanisms so two workers cannot commit together. Once a worker loses its lease, it must stop or lose authority to commit.

## 16. Retrying After a Timeout Can Spawn Two Concurrent Jobs

This is the biggest risk when a timeout is mistaken for cancellation.

Example:

1. Client sends POST to create a report.
2. Server creates job A and enqueues a message.
3. Client times out after 5 seconds.
4. Client retries POST without an idempotency key.
5. Server creates job B.
6. Job A and job B run concurrently, potentially creating two reports or overwriting each other.

Even when the client supplies an idempotency key, the server must persist the key and operation ID durably and handle races when two requests with the same key arrive simultaneously.

If retry is a business requirement, define what retry means:

- Resume the same operation.
- Create a new attempt within the same operation.
- Create a new operation only after the previous operation reached a terminal state.
- Retry only a failed step.
- Replay a message from the DLQ.

Never leave the client guessing semantics.

## 17. Idempotency and Deduplication When the First Outcome Is Unknown

When a caller times out, the operation's state may be `UNKNOWN` from the caller's perspective. Idempotency prevents retried requests from duplicating side effects.

An idempotency record might include:

~~~sql
CREATE TABLE idempotency_records (
    scope_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope_id, idempotency_key)
);
~~~

Common rules:

- Same scope, same key, same request hash: return the existing operation.
- Same scope, same key, different payload: reject per contract.
- Expired retention for key: behavior must be clearly defined.
- First request still processing: return the same operation ID or in-progress status.
- First request terminal: return stored result or allow retry per policy.

An idempotency key does not cancel the old job. It stops repeated requests from creating a new operation; cancellation remains a separate workflow.

## 18. Races Between Timeout, Cancellation, and Completion

Events can happen nearly simultaneously:

- Deadline expires.
- Caller sends cancel.
- Worker commits result.
- Dependency returns a response.
- Queue redelivers the message.

Define a clear decision point for the final state. A common approach updates operation state using compare-and-set or a conditional transaction:

~~~sql
UPDATE operations
SET status = 'CANCEL_REQUESTED',
    updated_at = now()
WHERE operation_id = :operation_id
  AND status IN ('ACCEPTED', 'QUEUED', 'RUNNING');
~~~

Before committing, the worker can check status and lease ownership. However, checking then committing can still race unless enclosed in a proper transaction or locking protocol.

Define a linearization point or atomic state transition rule so completion and cancellation cannot both claim victory. If side effects already occurred before cancellation was recorded, the outcome may be `SUCCEEDED` or `PARTIAL`, not `CANCELLED`.

## 19. Hard Timeouts and Forced Termination

Some systems require hard limits to keep jobs from holding resources indefinitely. Mechanisms include:

- Process/container deadlines.
- Worker lease expiration.
- Request context cancellation.
- Query timeouts.
- Resource quotas.
- Orchestrator termination.

A hard stop terminates the process but does not guarantee side effects were rolled back. Database transactions typically roll back when the connection or process drops, yet published messages or HTTP calls already processed by external providers remain.

After a hard stop, the operation may be `UNKNOWN`. Reconciliation must check database, provider, or resource state before deciding to retry or mark failed.

Do not use process kills as a routine cancellation mechanism unless the application has checkpointing, cleanup, and recovery.

## 20. Designing a Clear Cancel API

An API supporting cancellation should answer:

- Which operation is being requested for cancellation?
- Does the current state allow cancellation?
- Has the cancellation request been recorded?
- Has the worker received the signal?
- Which side effects already completed?
- Does cancellation require compensation?
- Where is the final result confirmed?

Example:

~~~http
POST /operations/op-123/cancel
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-123",
  "status": "CANCEL_REQUESTED",
  "statusUrl": "/operations/op-123"
}
~~~

The client continues querying status until receiving `CANCELLED`, `SUCCEEDED`, `FAILED`, or another terminal state. Do not display "Cancelled" immediately upon receiving 202 if the contract only confirms the cancel request was accepted.

If the job is already terminal, the API can return 409 Conflict or the current operation per contract. Keep behavior consistent across endpoints.

## 21. Testing Timeouts Where Work Still Completes

This is a critical test to confirm the system does not mistake caller timeout for job cancellation.

Scenario:

1. Start a job whose processing takes longer than the client timeout.
2. Client times out and stops waiting.
3. Verify the operation still exists.
4. Worker continues processing per policy.
5. Poll the operation using its saved ID.
6. Verify the job eventually `SUCCEEDED` or reached the expected state.
7. Verify no duplicate operation is created when the client retries with the same idempotency key.

Tests must verify both job state and business result—not just assert that the client threw a timeout exception.

## 22. Testing Successful Cancellation and Late Cancellation

Scenarios should cover:

| Scenario | Expected outcome |
|---|---|
| Cancel while job is `QUEUED` | Worker never starts or skips message based on state |
| Cancel while job is `RUNNING` at checkpoint | Worker stops safely, state `CANCELLED` |
| Cancel during an uninterruptible step | Cancellation recorded and applied at next safe point |
| Cancel after commit | Does not report `CANCELLED` if side effects already completed |
| Cancel when worker loses connectivity | State awaits reconciliation; do not confirm cancellation early |
| Cancel racing with completion | Only one terminal transition wins per contract |
| Cancel an already `FAILED` job | Return current state or explicit conflict |
| Cancel message delivered twice | Cancellation handling is idempotent |
| Cancel part-way through workflow | Record `PARTIAL` and compensate if applicable |

Verify when the worker actually receives cancellation, not merely when the API accepts the request.

## 23. Testing Retries While the First Attempt Is Still Running

Build a test dependency capable of holding the first request longer than the timeout. Then trigger a retry and verify:

- The same idempotency key returns the same operation.
- Whether the old worker keeps running.
- Whether two workers claim the same job.
- Whether duplicate business resources appear.
- Attempt history is recorded accurately.
- If the first attempt completes late, results are reconciled properly.
- Retries do not exceed the overall deadline.

For queues, simulate worker lease loss or crashes before/after commit. For HTTP, simulate lost responses after server commit. For databases, simulate client timeouts after commit succeeded. These scenarios expose "didn't know if the first attempt succeeded" bugs.

## 24. Testing Timeouts at Each Layer Independently

Do not have only a single "request timeout" test. Test separately:

- Browser/client timeout.
- Gateway upstream timeout.
- Server deadline.
- Database statement/lock timeout.
- Downstream HTTP timeout.
- Worker execution deadline.
- Queue visibility/lease expiration.
- Overall workflow deadline.

Each test should verify which component raised the timeout, which component received the signal, and which state was recorded. Assert response/error codes, job state, resource state, attempt counts, and side effects.

Use fake clocks or controllable dependencies where appropriate to avoid long real-time waits. For network/queue timeouts, run integration tests against real broker or client library behavior.

## 25. Evidence and Observability for Timeout/Cancellation

To prove whether work actually stopped, correlate:

- Request ID.
- Operation ID / Job ID.
- Cancellation request ID.
- Message ID and delivery attempt.
- Worker ID and lease/claim version.
- Trace ID / correlation ID.
- Deadline and timeout source.
- Timestamp when timeout was detected.
- Timestamps when cancellation was sent, received, and acknowledged.
- Last completed step.
- Business resource ID and commit status.
- Attempt history and retry reasons.

Logs should distinguish events:

~~~text
REQUEST_ACCEPTED
CLIENT_WAIT_TIMEOUT
CANCEL_REQUESTED
CANCEL_SIGNAL_RECEIVED
WORKER_STOPPED_AT_CHECKPOINT
BUSINESS_COMMIT_COMPLETED
JOB_TERMINAL_STATE
~~~

These are illustrative event names. Never log tokens, credentials, or sensitive payloads. A `REQUEST_TIMED_OUT` log alone is insufficient evidence to conclude a worker stopped.

## 26. Classifying Timeout Outcomes in Reports

Reports should separate caller observation from actual job state:

| Caller observation | Job state | Conclusion |
|---|---|---|
| Timeout | `RUNNING` | Caller timed out; job still running |
| Timeout | `SUCCEEDED` | Caller did not receive result in time; job completed |
| Timeout | `CANCEL_REQUESTED` | Cancellation requested, stop not yet confirmed |
| Timeout | `CANCELLED` | Job stopped per policy |
| Timeout | `FAILED` | Job failed; fetch error/attempt evidence |
| Timeout | `UNKNOWN` | Insufficient evidence to determine |
| Cancel API returns 202 | `CANCELLING` | Cancel request received, processing |
| Cancel API returns 202 | `SUCCEEDED` | Completion won the race or cancel arrived late |

Do not use a single `timedOut=true` field to represent every state. Store timeout source, caller outcome, and operation outcome separately.

## 27. Example Timeout and Cancellation Report

~~~yaml
test_execution:
  run_id: RUN-2026-042
  test_case_id: TIMEOUT-003
  request_id: req-81a2
  operation_id: op-123
  cancellation_request_id: cancel-55

  caller:
    wait_timeout_ms: 5000
    result: TIMEOUT

  cancellation:
    requested: false
    acknowledged: false

  job:
    state_after_client_timeout: RUNNING
    final_state: SUCCEEDED
    attempts: 1

  business_result:
    resource_id: report-902
    state: AVAILABLE

  evidence:
    - client-timeout-log
    - operation-history
    - worker-trace
    - resource-reference
~~~

This example shows a caller timing out without sending a cancel; the worker continued and succeeded. Real reports must store timestamps and redacted evidence links. If cancellation was requested, include request time, acknowledgement, and final status.

## 28. Pre-Close Checklist for Test Runs

~~~markdown
# Timeout and cancellation verification checklist

## Contract and timeout scope
- [ ] Identified whether timeout belongs to client, gateway, server, worker, or dependency
- [ ] Distinguished timeout from deadline and cancellation
- [ ] API states clearly whether response timeout affects the operation
- [ ] Operation ID/status endpoint exists for async jobs
- [ ] Cancel API documents accepted and terminal states

## Cancellation propagation
- [ ] Cancel signal reaches necessary workers/dependencies
- [ ] Worker checks cancellation at safe checkpoints
- [ ] Thread interrupts/cancellation tokens are handled properly
- [ ] Queue lease/visibility timeout cannot let two workers commit together
- [ ] Cancellation is not confirmed before stop evidence exists

## Side effects and retry
- [ ] Known which side effects committed before timeout
- [ ] Rollback and compensation are distinguished
- [ ] Retries do not create duplicate operations or business effects
- [ ] Idempotency keys and deduplication are tested
- [ ] Late completion and unknown outcomes have reconciliation

## Verification and evidence
- [ ] Tests exist for caller timeout while job continues running
- [ ] Tests exist for successful cancellation and late cancellation
- [ ] Tests exist for retry while first attempt still runs
- [ ] Tests exist for timeouts at each critical layer
- [ ] Request, operation, cancellation, and worker IDs are correlated
- [ ] Attempt history and final business state are recorded
~~~

Adapt the checklist to your system's frameworks, brokers, databases, and side-effect types.

## 29. Maintaining Timeouts and Retries in CI/CD

Pipelines should include dedicated tests for each boundary:

- Unit tests verifying deadline calculation, state transitions, and cancellation tokens.
- Component tests verifying HTTP client aborts and timeout mapping.
- Integration tests verifying server disconnect detection, worker cancellation, database timeouts, and queue redelivery.
- Contract tests verifying operation status and cancel endpoints.
- End-to-end tests verifying caller timeouts while jobs continue or get cancelled upon request.
- Failure injection verifying worker crashes, lease expiry, late responses, and lost commit acknowledgements.
- Reconciliation tests verifying `UNKNOWN` or `PARTIAL` states.

Each test needs a deadline wide enough for CI while remaining bounded. Use fake clocks and controllable dependencies for timing logic; use real brokers/databases for engine-dependent behavior. Save seeds, environment details, request IDs, operation IDs, and attempt histories.

Monitor these metrics:

- Rate of client timeouts where jobs later succeed.
- Rate of confirmed cancellations.
- Time from cancel request to worker stop.
- Count of jobs past deadline still `RUNNING`.
- Count of message redeliveries due to lease expiry.
- Count of operations ending in `UNKNOWN`.
- Rate of retries creating duplicates vs. being deduplicated.
- Count of `PARTIAL` side effects needing compensation.
- Reconciliation duration.

Never automatically mark a test `PASS` merely because a retry succeeded. The initial timeout still requires reporting and investigation per acceptance criteria.

## 30. Summary Principles

Timeout does not equal cancellation. Client timeouts usually only stop waiting for a response; gateway timeouts may only stop waiting on upstream; database timeouts may abort a statement without stopping work in other services; queue lease expiry can redeliver a message while the old worker keeps running.

To cancel background work, you need a cancellation protocol: record the request, propagate the signal, check at safe checkpoints in the worker, handle side effects, and confirm the final state. Cancellation does not automatically roll back committed side effects. When outcomes remain undetermined after timeouts or disconnects, use `UNKNOWN` and reconciliation instead of guessing.

Retries are safe only when the system knows what the prior execution did or protects the action with idempotency/deduplication. In particular, retrying after a client timeout must not unconditionally create a new operation because the original job may still be running or already finished.

Maintain a trace chain from **timeout source → caller outcome → operation ID → cancellation request/signal → worker acknowledgement → side effect/commit → final job state → retry/reconciliation evidence**. Separating these milestones lets teams accurately answer whether a timeout merely stopped waiting or genuinely halted background work.
