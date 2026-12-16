# Work Continuing to Run After the Caller Has Stopped Waiting

A request can time out on the caller side while server-side work keeps running. The caller receives a timeout, closes the connection, or cancels a future, yet database queries, workers, external API calls, or background tasks may continue. If the client immediately resends the request, the system may execute the same business operation a second time while the first is still running. As a result, two jobs run concurrently, data gets updated twice, resources stay locked, or the caller does not know whether the operation succeeded.

Timeout and cancellation are two distinct events. A timeout usually only means the caller did not receive a result within the time limit. It does not automatically prove the server stopped processing. Cancellation is a request to abort work, yet that request only takes effect if propagated to the right component and that component can stop safely. Even when cancellation is delivered, a committed operation or already-executed side effect cannot be undone merely by closing a socket.

Reliability testing must prove the system properly handles cases where the caller stops waiting while work continues: work cancels at a safe point, is allowed to complete and record its result, or transitions to durable tracking. When the caller retries, the system must recognize the same operation, avoid creating duplicate side effects, and provide a way to look up the outcome. This lesson focuses on operation lifecycles, deadlines, cancellation propagation, idempotency, orphan work, resource cleanup, and evidence collection.

## 1. Distinguishing Timeout, Cancellation, and Completion

Three concepts must be kept distinct:

| Concept | Meaning | What Cannot Be Inferred |
|---|---|---|
| Timeout | One side did not receive a result within the defined limit | Does not prove the server or worker stopped |
| Cancellation | A request to abort execution was sent to the work | Does not prove all components stopped or side effects rolled back |
| Completion | Work reached a terminal state per contract | Does not guarantee the caller received the response |

For example, a report-generation API receives a request and enqueues a job to a worker. The caller waits 2 seconds and times out. The worker keeps processing for another 30 seconds and saves the file. If the client resends the request without a stable operation identity, the system can generate two reports and consume double the CPU, I/O, and storage.

### 1.1. Caller Timeout Is Not Server Timeout

A request can involve multiple deadlines:

- Caller or browser timeout.
- API gateway timeout.
- Reverse proxy timeout.
- HTTP client response timeout.
- Server request deadline.
- Database statement timeout.
- External dependency timeout.
- Worker execution timeout.

These timeouts can differ. If the gateway times out after 10 seconds while the server never receives a corresponding deadline, the server can keep processing for minutes. If a database query has a longer timeout than the request, the query can keep running after the client disconnects.

### 1.2. Cancellation Is Cooperative

Many runtimes and libraries use cancellation tokens, interrupts, contexts, or equivalent signals. A signal merely informs work that continuation is no longer needed. Code must check the signal at appropriate points and clean up resources.

Code that never checks cancellation can run to completion. Blocking calls or native libraries may not react immediately. An external API that already received a request may complete even if the caller closes the connection.

### 1.3. Completion Can Occur After Timeout

If the server finishes after the caller timed out, the system must preserve the ability to determine the outcome. The caller can query operation status, use an idempotency key to retrieve the saved result, or receive an event upon job completion. A lost response must not be treated as proof that the work failed.

## 2. Lifecycle of an Operation

An operation may have the following states:

```text
RECEIVED
   |
   v
ACCEPTED -> QUEUED -> RUNNING
                       |
             +---------+----------+
             |         |          |
             v         v          v
         COMPLETED   FAILED   CANCELLING
                                  |
                                  v
                           CANCELLED / COMPLETED
                                  |
                                  v
                         CLEANUP / RECONCILIATION
```

This diagram is illustrative. Actual states must reflect system semantics. For example, when cancellation arrives post-commit, the business outcome can be COMPLETED even though the caller timed out. If work cannot stop immediately, CANCELLING should remain until the worker confirms it stopped or reached a safe point.

A durable operation record should contain:

- Operation ID or idempotency key.
- Principal/tenant and business operation type.
- Current state.
- Received, started, completed, and last-updated timestamps.
- Deadline or validity expiration.
- Worker/attempt currently owning the work.
- Version or fencing token.
- Queryable result or error code.
- Cancellation and cleanup metadata.

Not every system needs every field, yet enough information must exist to determine whether an operation was received, is running, completed, or has an unknown outcome.

## 3. Orphan Work

Orphan work is work that continues consuming resources or creating side effects while no caller, workflow, or owner is tracking its result. Examples:

- Client closes the connection while the server keeps running a CPU-intensive algorithm.
- Gateway times out while a database query remains uncancelled.
- Request retry spawns a second job while the first is still running.
- Worker loses its lease yet keeps writing data.
- Process spawns a subprocess without stopping it when the request is cancelled.
- Background task runs after the tenant or operation is no longer valid.

Orphan work increases load without delivering user value. Accumulated orphan work can exhaust threads, connections, memory, file descriptors, quotas, and worker slots, triggering cascading failures.

### 3.1. Observable Symptoms

- RUNNING job count exceeds valid active operations.
- Workers run longer than business deadlines.
- Database queries continue after request timeouts.
- CPU or I/O rises without matching incoming requests.
- Jobs with duplicate operation IDs or identical business keys.
- Lease expires while the old worker keeps sending heartbeats or writing data.
- Connection pool usage does not drop after callers stop waiting.
- Cancellation requested rises while cancellation acknowledged does not.

### 3.2. Distinguishing Orphan Work from Valid Background Jobs

A background job may legitimately continue after an HTTP request ends by design. For example, an API returns 202 Accepted with an operation ID and the job is tracked independently. This is not orphan work if:

- Job acceptance was durably persisted.
- The caller has an operation ID and status lookup mechanism.
- The job has an owner, deadline, or retention policy.
- Retry, cancellation, or reconciliation mechanisms exist.
- Outcomes and side effects are recorded.

The problem is not work outliving the request, but work continuing unmanaged without a clear contract.

## 4. End-to-End Deadline Propagation

A deadline is the final instant an operation retains value or permission to proceed. Rather than each layer setting independent timeouts, the caller should propagate remaining time or an absolute deadline to dependencies.

Example:

```text
Caller deadline: 5 seconds
  API gateway has 4.5 seconds left
    Application has 4.2 seconds left
      Inventory call has 1.0 second left
      Database transaction has 2.0 seconds left
      Payment sandbox has 1.0 second left
```

Numbers are illustrative. Total duration of sequential calls, retries, queue waits, and cleanup must fit inside the overall deadline. Resetting timeouts to 5 seconds at every layer allows requests to run longer than expected.

### 4.1. Absolute Deadlines and Remaining Time

An absolute deadline can be expressed using a shared clock or protocol metadata. Remaining time is calculated at each hop to avoid accumulating fixed timeouts. Across machines, account for clock skew; many RPC frameworks provide built-in deadline or timeout-budget propagation.

Within one process, a monotonic clock is suitable for measuring durations. Do not compare monotonic timestamps across different hosts.

### 4.2. Do Not Start Expired Work

A request can sit in a queue long enough for its deadline to expire before a worker starts. Workers must check the deadline before executing side effects. If expired, transition to EXPIRED or REJECTED per contract rather than starting wasteful resource-consuming work.

### 4.3. Deadlines and Cleanup

Reserve part of the budget for cleanup: rolling back uncommitted transactions, returning connections, releasing leases, closing files, terminating subprocesses, and persisting final state. If the deadline leaves too little time for full cleanup, rely on durable recovery mechanisms instead of assuming the process will always have time.

## 5. Cancellation Propagation

Cancellation must propagate from the caller down to child activities:

1. Caller times out or actively cancels.
2. API detects the request is no longer awaited or receives a cancellation signal.
3. Application propagates the signal to service calls, queries, and workers if contract permits.
4. Components check the signal at safe points.
5. Pending activities abort or terminate per deadline.
6. Resources are cleaned up.
7. Operation state updates to CANCELLED, COMPLETED, or UNKNOWN based on actual outcome.

Not all work is cancellable. A transaction may have committed; a payment provider may already have received the request; a file upload may be partially written. Distinguish execution cancellation from business compensation.

### 5.1. Cancellation Tokens

Cancellation tokens or contexts should be passed explicitly across functions and dependencies. Avoid creating disconnected tokens at each layer unlinked to the caller's token. When a parent is cancelled, child operations should receive the signal per policy.

### 5.2. Checking Cancellation at Safe Points

Appropriate checkpoints include:

- Before dequeuing work.
- Before starting a transaction.
- Between batch chunks.
- Before calling an external API.
- Immediately after a blocking call returns.
- Before committing if the transaction is uncommitted.
- Before emitting events or executing the next side effect.

Do not check the token once at the start of a function and then run a long loop without rechecking.

### 5.3. Cancellation Acknowledgement

Sending cancellation does not equal stopping. Track confirmation signals or states:

- Cancellation requested.
- Cancellation observed.
- Work stopped at a safe point.
- Cleanup completed.
- Final state persisted.

If a worker fails to acknowledge within a limit, alert and enforce lease or process handling policies. Never mark CANCELLED merely because the API sent a signal.

## 6. Cancelling Database Transactions and Queries

Database queries may keep running after a client connection closes, depending on the driver, server, transaction, and cancellation implementation. Tests must confirm cancellation reaches the database and frees resources.

### 6.1. Statement Timeout

Statement timeouts bound how long a single statement is permitted to run under database semantics. They differ from HTTP response timeouts. Timeouts can be configured at session, transaction, driver, or query levels.

Verify:

- The query is genuinely stopped in the database.
- Locks are released.
- Uncommitted transactions roll back.
- Connections return to the pool or are discarded if unsafe.
- No queries keep burning CPU past limits after caller timeout.

### 6.2. Committed Transactions

If a commit finishes while the response is lost, the caller cannot conclude the transaction failed. Retrying can perform a second write. Use transaction IDs, idempotency keys, or unique constraints to look up outcomes.

### 6.3. Mid-Transaction Cancellation

If cancellation happens prior to commit, transactions typically roll back. If external side effects already occurred while the transaction was open, database rollback cannot automatically undo them. Avoid calling external APIs inside long transactions when possible; use outboxes, sagas, or compensation by design.

## 7. External APIs and Unknown Outcomes

When a caller times out while calling a payment, shipping, or identity provider, the outcome may be UNKNOWN:

- Request never reached the provider.
- Provider received the request without processing yet.
- Provider processed it, but the response was lost.
- Provider processed and returned a response, which the proxy/client never received.

Do not retry write operations with a new operation ID just because the caller timed out. Instead:

1. Use a stable idempotency key across retries.
2. Query operation status at the provider if a lookup API exists.
3. Reconcile webhooks, ledgers, or transaction references.
4. Retry only after verifying the operation was not executed or the provider guarantees idempotency.
5. Retain UNKNOWN status if evidence is insufficient.

### 7.1. Do Not Treat Timeout as Business Failure

A timeout reflects a communication channel outcome. It does not prove whether business effects occurred. UIs and APIs should display "verifying" or "unknown outcome" where appropriate, instead of automatically declaring failure and prompting users to create duplicate transactions.

### 7.2. Reconciliation

A reconciliation worker can locate UNKNOWN operations, query authoritative sources, and update states. Enforce retry limits, audit trails, and manual review paths when providers cannot resolve outcomes.

## 8. Idempotency When the Caller Retries

Idempotency guarantees the same operation identity creates no extra business effects upon resubmission. This is critical when a caller times out while initial work may still be running.

An idempotency record should bind:

- Key unique within tenant/client and operation type.
- Payload hash or fingerprint to catch key reuse with different data.
- Operation state.
- Final result or reference to the result.
- Key retention exceeding the maximum possible retry window.

### 8.1. Duplicate Requests While Operation Is RUNNING

When another request arrives with the same key:

- If COMPLETED, return the saved result.
- If RUNNING, return in-progress status or the same operation ID.
- If FAILED_RETRYABLE, permit retries only per policy.
- If UNKNOWN, look up before re-executing.
- If payload differs from original, return conflict.

Do not spawn a second worker just because the caller resent the request before the first responded.

### 8.2. Idempotency Does Not Replace Cancellation

Idempotency prevents duplicate side effects, yet does not automatically free CPU, threads, connections, or locks held by orphan work. Both cancellation/timeout cleanup and operation deduplication are needed.

### 8.3. Idempotency Key Retention

If keys are purged too early, late retries can repeat side effects. Size retention to maximum retry durations, client behavior, queue delays, and reconciliation times. Document policies for expired keys.

## 9. Queues, Workers, and Jobs Outliving Requests

An async API can return 202 Accepted right after durably persisting a job. The caller does not hold a connection until completion. In that case:

- The job has an operation ID.
- Job state is durably persisted.
- Workers hold leases or ownership.
- Callers have polling endpoints or status events.
- Cancellation is represented as a request against the job.
- Retries and redeliveries create no duplicate side effects.

### 9.1. Workers Not Receiving Cancellation

If an HTTP request ends after the job was enqueued, the job may continue per contract. Do not automatically cancel every job on connection close if the API already committed to async processing.

Conversely, if work is strictly synchronous tied to the request and the caller cancels, the worker must receive the signal or deadline and stop at a safe point.

### 9.2. Leases and Worker Ownership

Workers can hold leases proving execution ownership. If a lease expires, a new worker can claim the job. The old worker may keep running after pauses or network partitions; fencing tokens or version checks at write targets are required so stale workers cannot write after losing ownership.

### 9.3. Job Cancellation

Job cancellation must distinguish:

- Not started: can transition to CANCELLED immediately.
- Running with no side effects yet: request the worker to stop.
- Side effects already created: needs compensation or completion state.
- At commit point: verify outcome before concluding.
- Worker unreachable: hold CANCELLING/UNKNOWN until lease expiry or reconciliation resolves it.

## 10. Subprocesses, Threads, and Local Resources

A request can spawn subprocesses, threads, files, or temporary artifacts. When the caller times out:

- Subprocesses may keep running.
- Threads may retain references and memory.
- File descriptors may remain unclosed.
- Temporary files may persist forever.
- Locks or semaphores may remain unreleased.
- Connection pools may keep sockets open to dependencies.

### 10.1. Lifecycle Management

Tie child processes/tasks to an operation owner. On cancellation, send a stop signal, wait for a grace period, confirm process termination, and clean up resources. If forced termination is required, log exit reason and job state.

### 10.2. Do Not Swallow Interrupts/Cancellation

In some runtimes, interrupts are cooperative signals. Catching and ignoring exceptions allows work to run indefinitely. If caught for cleanup, re-propagate cancellation or exit per contract.

### 10.3. Cleanup Must Be Idempotent

Cleanup may run multiple times due to timeouts, retries, or process shutdowns. It must be safe to repeat: closing already-closed connections, removing temporary artifacts only for matching owners, releasing leases only for matching versions, and never deleting committed data.

## 11. Grace Periods and Points of No Return

Work may need time to stop safely. A grace period lets it finish the current step, roll back, or persist final state. Too short a grace period risks killing processes mid-side-effect; too long holds orphan work resources too long.

Define:

- Maximum time to observe cancellation.
- Maximum time to stop dependency calls.
- Rollback/cleanup duration.
- Time to confirm final state.
- Forced termination point.

### 11.1. Point of No Return

Certain steps cannot be cancelled or undone once executed:

- Payment provider captured funds.
- Email was sent.
- Event was published to consumers outside control boundaries.
- File was shared or downloaded.
- Transaction committed.

Before that point, cancellation can stop work. Beyond that point, complete and record the outcome or run compensation. Never report CANCELLED if irreversible side effects already occurred.

### 11.2. Compensation Is Not Rollback

Transaction rollback undoes changes inside an uncommitted transaction. Compensation is a new business action offsetting an effect that already happened—such as a refund after payment capture. Compensation can fail and need retries or manual review; do not present it as instantaneous restoration of initial state.

## 12. Testing Work Continuing After Caller Timeout

### 12.1. Defining Hypotheses and Invariants

Example hypothesis: when the caller times out after 500 ms, the worker can still finish the job within 5 seconds. Retrying with the same idempotency key must reference the existing operation instead of creating a new job.

Invariants:

- One operation identity produces at most one business effect.
- Caller timeout does not turn an operation into FAILED while the outcome is unknown.
- Cancellation requests are recorded and acknowledged by workers within deadlines.
- Jobs do not keep holding resources after finishing.
- Final outcomes remain queryable.

### 12.2. Creating Synchronization Points in Tests

Use barriers, latches, or controllable dependencies to pause workers at deterministic points:

1. Send a request creating an operation with a distinct ID.
2. Worker starts and reports RUNNING.
3. Test pauses the worker before side effects or before commit.
4. Caller times out or sends cancellation.
5. Observe cancellation signal reaching the worker.
6. Release worker to proceed or stop per test branch.
7. Send retry with the same idempotency key.
8. Inspect operation counts, side effects, and final states.

Do not rely purely on fixed sleeps. Use states, latches, or events to pinpoint exact timing.

### 12.3. Branches to Test

- Timeout before server receives request.
- Timeout after server receipt but before worker starts.
- Timeout while worker is running prior to side effects.
- Timeout immediately before commit.
- Timeout immediately after commit but before response.
- Cancellation while waiting on a dependency.
- Cancellation while job sits in a queue.
- Caller disconnects after API returned 202 and durably accepted the job.
- Worker loses lease and keeps running.
- Process restarts while operation is RUNNING/CANCELLING.

## 13. Example: Timeout After Report Generation

Suppose an API generates large reports. Requests carry an operation ID and idempotency key. A worker reads data, builds the file, and saves metadata.

Scenario:

1. Caller sends POST with key K-100.
2. Server records operation K-100 as ACCEPTED.
3. Worker transitions to RUNNING.
4. Caller times out after 2 seconds.
5. Worker continues building the file and completes after 20 seconds.
6. Caller retries with the same key K-100.
7. Server returns the existing operation ID or completed result.
8. Only one valid report artifact and one business operation exist.

If the caller sends a different key for the same business request, the system cannot automatically recognize it as a retry unless business uniqueness rules apply. Idempotency keys must be kept stable by the client, or an operation identity must be pre-created and queryable.

### 13.1. Genuine Cancellation Branch

If the caller is permitted to cancel the report:

- API records cancellation requested.
- Worker checks token at batch boundaries.
- Worker stops reading new data.
- Temporary files are closed or deleted.
- Operation transitions to CANCELLED after cleanup.
- No complete artifact is published.

If the file was already published or metadata committed, it may need to transition to COMPLETED or COMPENSATING instead of CANCELLED. Criteria depend on the business point of no return.

## 14. Example: Payment Timeout with UNKNOWN Outcome

A caller submits a payment request. The payment provider processes it, yet the response does not arrive before client timeout.

Do not assume payment failed and submit a new payment. Safe workflow:

1. Persist operation ID and idempotency key before calling the provider.
2. On timeout, move operation to UNKNOWN or VERIFYING.
3. Query provider via reference or idempotency key.
4. If provider confirms success, update state to COMPLETED.
5. If provider confirms not received/failed, retry per policy.
6. If provider cannot confirm yet, keep UNKNOWN and route to reconciliation.
7. Announce final outcome only with reliable evidence.

Tests must simulate losing the response after provider processing, then verify no second capture occurs. Use sandboxes or stateful stubs; never execute real financial transactions for tests.

## 15. Metrics, Logs, and Traces to Detect Orphan Work

### 15.1. Metrics

Monitor:

- Active operation count by state.
- Operation age and count exceeding deadlines.
- Cancellations requested, observed, acknowledged, and completed.
- Active, idle, and blocked workers plus queue waits.
- Job retries, duplicate suppressions, and unknown outcomes.
- Database queries still running after request timeouts.
- Connection pool active/idle/waiting counts.
- Thread counts, subprocess counts, file descriptors, and memory.
- Lease expirations and fencing rejections.
- Temporary artifact counts/ages.
- Reconciliation backlogs and UNKNOWN resolution times.

Do not merely count cancellation requests. Measure cancellation acknowledgment rates and time from request until resources are actually released.

### 15.2. Logs and Traces

Attach operation ID, request ID, trace ID, attempt number, worker ID, lease version, and transaction ID. Log milestones:

- Accepted.
- Queued.
- Started.
- Caller timeout/disconnect.
- Cancellation requested/observed.
- Side effect started/committed.
- Cleanup started/completed.
- Final state persisted.
- Retry received.

Do not put high-cardinality IDs into metric labels; use logs and traces for detailed tracing. Never log tokens, secrets, or sensitive data.

### 15.3. Measuring Resources After Caller Stops Waiting

After a timeout, measure active workers, queries, connections, file descriptors, and subprocesses. Compare against baselines and wait until operations complete or cancel. If resources do not drop after reaching terminal state, inspect for cleanup leaks.

## 16. Testing Matrix

| Situation | Expected Behavior | Passing Evidence |
|---|---|---|
| Caller timeout before server receipt | Zero operations or side effects | Access logs and operation store |
| Timeout while queued | Job retained or cancelled per contract | Operation state and queue records |
| Timeout while running | Worker continues under management or stops on cancel | Worker state, deadline, and final state |
| Cancellation before side effect | Stops at safe point | Zero transactions/events/files created |
| Cancellation after commit | Outcome verified; no false CANCELLED report | Transaction ID and operation state |
| Response lost after commit | Retry retrieves old result | One operation and one side effect |
| Retry while RUNNING | References existing operation | No second worker/job spawned |
| Worker loses lease | Old worker fenced at write target | Token/version and rejected stale writes |
| Unresponsive dependency | Query/call times out or cancels per deadline | Dependency logs, pools, and query states |
| Process restart | Operation resumes, reconciles, or marked UNKNOWN | Recovery logs and final state |
| Unacknowledged cancellation | Alert and recovery policy triggered | Cancellation age and alerts |
| Cleanup failure | Resource leaks detected and handled | FDs, threads, files, connections, and cleanup logs |

## 17. End-to-End Testing Workflow

**Step 1 — Select operation.** Identify endpoints, jobs, or workflows that can outlive callers.

**Step 2 — Define contract.** What does caller timeout mean; does the job continue or cancel; which states are queryable; where is the point of no return?

**Step 3 — Define invariants.** One operation creates no duplicate side effects; UNKNOWN outcomes are not treated as failures; resources must be freed.

**Step 4 — Set up observability.** Capture operation ID, request ID, worker ID, transaction ID, state, and resource metrics.

**Step 5 — Establish baseline.** Run normal operations and record timings, resources, states, and side effects.

**Step 6 — Hold work at control points.** Use barriers or controllable dependencies to pause workers before/after side effects.

**Step 7 — Trigger caller timeout/disconnect.** Verify caller stops waiting and determine whether server/worker continues.

**Step 8 — Test cancellation.** Send cancellation; track propagation, acknowledgment, safe points, and cleanup.

**Step 9 — Test retries.** Resend with the same operation identity; verify deduplication and outcomes.

**Step 10 — Test crash/restart or lease expiry.** Verify operations resume, reconcile, or fence properly.

**Step 11 — Reconcile.** Verify transactions, events, files, payment sandboxes, queues, and side effects.

**Step 12 — Evaluate resources and SLOs.** Verify orphan work does not persist past limits, resources return to baseline, and latency/throughput stabilize.

**Step 13 — Retain evidence.** Preserve timelines, logs, traces, metrics, operation records, and conclusions.

## 18. Common Design and Evaluation Mistakes

- **Treating caller timeout as cancellation:** server keeps running unmonitored.
- **Closing sockets to stop work:** queries or external APIs may continue.
- **Creating new cancellation tokens at every layer:** signals never reach child operations.
- **Catching and ignoring interrupts:** workers keep running after being asked to stop.
- **Marking CANCELLED immediately upon sending signal:** no confirmation work stopped.
- **Retrying with a new operation ID:** creates duplicate side effects.
- **Treating payment timeout as failure:** capture may already have succeeded.
- **Cancelling past the point of no return:** misreports business state.
- **Missing operation status:** callers cannot check outcomes after timeout.
- **Ignoring workers with expired leases:** old workers overwrite after new workers.
- **Skipping cleanup of subprocesses/files/connections:** resources leak.
- **Leaving orphan age unbounded:** ownerless work keeps occupying capacity.
- **Measuring only API latency:** ignores queries, jobs, and side effects still running behind the scenes.
- **Skipping process restart tests:** RUNNING operations can get stuck permanently.

## 19. Reporting Checklist

| Category | Verification Questions |
|---|---|
| Contract | Are caller timeout, cancellation, and completion defined separately? |
| Operation identity | Are operation IDs/idempotency keys stable across retries? |
| Deadline | Do deadlines propagate through gateway, app, DB, worker, and dependencies? |
| Cancellation | Do child operations receive signals and check at safe points? |
| Acknowledgement | Is there proof workers stopped and finished cleanup? |
| Transaction | Do queries/transactions stop or commit/rollback matching real state? |
| External side effects | Are UNKNOWN outcomes looked up before retrying? |
| Workers | Do leases, ownership, and fencing prevent stale writes? |
| Resources | Are threads, connections, subprocesses, FDs, and temp files freed? |
| Retries | Do retries of the same operation deduplicate and return consistent results? |
| Recovery | Can process restarts or worker crashes resume/reconcile? |
| Observability | Do operation age, cancellation lag, and orphan work have metrics/logs/traces? |
| Correctness | Are there zero lost, duplicated, or misreported business states? |
| SLIs/SLOs | Do timeouts, latencies, resources, and completion times meet targets? |

## 20. Conclusion Template

**Operation and scope:** [endpoint, job, workflow, dependency].

**Contract:** [caller timeout, cancellation semantics, operation status, and point of no return].

**Deadlines:** [caller, gateway, application, database, worker, and dependency].

**Scenarios:** [hold points, timeout timing, cancellation, retries, restarts, or lease expirations].

**Cancellation:** [requested, observed, acknowledged, safe point, and cleanup].

**Operation result:** [COMPLETED, CANCELLED, FAILED, UNKNOWN, or custom states].

**Idempotency:** [keys, operation count, side-effect count, and retry outcomes].

**Data correctness:** [transactions, events, files, payment sandbox, and reconciliation].

**Resources:** [workers, queries, connections, threads, FDs, subprocesses, and memory post-timeout].

**SLIs/SLOs:** [latency, completion, orphan age, cancellation lag, and error rate].

**Evidence and limitations:** [logs, traces, metrics, IDs, environment, and untested branches].

**Conclusion:** [pass/fail, remaining risks, owner, and next actions].

## 21. Key Takeaways

A caller timeout only indicates the caller stopped waiting; server-side, database, worker, or external provider work may still be running. Cancellation is a cooperative signal that must propagate to child operations, be checked at safe points, be acknowledged as stopped, and trigger resource cleanup. An operation that already committed or caused side effects cannot be treated as CANCELLED simply because the connection closed.

Reliable designs require deadline propagation, stable operation identities, idempotency, queryable status, fencing for leased workers, and reconciliation for UNKNOWN outcomes. Tests must inject timeouts before/after side effects and exercise cancellation, retries, worker crashes, and process restarts—then reconcile data and measure remaining resources. When callers stop waiting, the system must still know which work remains valid, which stopped, and which needs verification. Behavior after timeouts is only reliable when there is no out-of-policy orphan work, zero duplicate side effects, and verifiable final outcomes.
