# Reconciling Sent, Completed, Failed, and Pending Requests

In load and reliability testing, the number of requests emitted by a tool does not necessarily equal the number of requests the system accepts, completes, or replies to. A request can be lost in transit, rejected, time out while the server is still processing it, be retried multiple times, or be accepted yet remain sitting in a queue. Looking solely at throughput or HTTP 2xx ratios can lead a team to conclude the system handles everything well even while work piles up, transactions disappear, or some outcomes remain indeterminate.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO targets, long-running tests, fault injection, failover, and post-incident recovery. Its goal is to distinguish request attempts from business operations, define sent, accepted, completed, failed, and pending states, build quantity reconciliation across both client and server, and use that evidence to uncover lost requests, backlogs, retry storms, and indeterminate timeout outcomes.

## 1. Why Reconcile Quantities?

A test might report the tool sent 10,000 requests per second while the server only accepted 8,000 requests per second. If the remaining 2,000 requests were blocked before sending, dropped due to load generator limits, or timed out on the network, server-side metrics alone cannot account for the planned load. Conversely, the server might accept 10,000 tasks per second yet complete only 7,000; queues will grow steadily even as the API keeps returning `202 Accepted` quickly.

Quantity reconciliation helps answer:

- How many requests did the tool schedule to emit, and how many were actually sent?
- How many valid requests did the server or gateway accept?
- How many operations completed with accurate business outcomes?
- How many operations ended in terminal failure, and what caused them?
- How many operations remain queued or in progress at snapshot time?
- How many requests timed out or disconnected without knowing whether the server executed them?
- Did retries increase attempt counts, trigger duplicate side effects, or mask initial errors?
- After stopping load generation and letting the system drain backlog, do any unresolved tasks remain?

Reconciliation is particularly vital in soak tests, overload tests, fault injection, failover, and asynchronous processing tests. It reveals whether the system actually finishes accepted work or merely keeps ingesting requests while downstream processing degrades.

## 2. Distinguishing Request Attempts from Business Operations

Before counting, define the counting unit. An **attempt** is a single network request transmission. A **logical operation** is the business action the user intends to perform, such as placing an order. One logical operation can produce multiple attempts via retries, redirects, or post-timeout re-calls.

For example, a user submits an order creation request with idempotency key `order-request-781`. The client times out and retries the same request twice. The system sees three request attempts, yet in business terms there is only one logical operation and at most one order should be created.

| Unit | When Counted | Used to Answer |
|---|---|---|
| Offered request | Load generator schedules emitting a request | Requested target load level |
| Sent attempt | Client actually starts sending one request attempt | Load emission capability and network attempts |
| Accepted request/job | Ingestion point confirms receipt of valid request or creates job | Volume of work the system took responsibility to process |
| Logical operation | One unique business operation per operation ID/idempotency key | Actual work requested by users |
| Completion | Operation reaches successful terminal state per business rules | Useful completed throughput |
| Terminal failure | Operation ends in failed state per rules | Volume of work unable to succeed |
| Pending | Operation accepted but lacking terminal state | Backlog and remaining work |
| Unknown | Insufficient evidence to determine whether server accepted or completed | Reconciliation gap needing investigation |

Never add attempts and logical operations in the same balance equation. Keep `attempt_id`, `request_id`, and `operation_id` or idempotency keys distinct. On retry, each transmission gets a separate attempt ID while linking to the same logical operation.

## 3. Request Lifecycle and State Model

A simple synchronous request may travel from client through gateway to service and return a result. An asynchronous request may be accepted, enqueued, handled by a consumer, and complete only after some delay. Therefore, define states by observation point.

### 3.1. Core Milestones

1. **Offered:** load generator schedules request creation per profile.
2. **Sent:** client begins transmitting the request; this timestamp must be recorded client-side.
3. **Received/accepted:** gateway or service confirms receipt and assumes processing responsibility per contract.
4. **Queued:** work is persisted into a queue or outbox awaiting a worker.
5. **Processing:** worker or service is actively executing the operation.
6. **Completed:** operation reaches final successful state and is verified.
7. **Failed:** operation ends in failure, with no remaining automatic retries within workflow scope.
8. **Cancelled:** operation is cancelled per supported rules.
9. **Unknown:** client does not know the outcome or cannot find terminal state via reconciliation sources.

`Queued` and `Processing` are usually sub-states of `Pending`. An accepted job is not a completed job. For instance, `202 Accepted` proves the server ingested the request per API contract; it does not prove a consumer finished processing it.

### 3.2. Illustrative State Diagram

```mermaid
stateDiagram-v2
    [*] --> Offered
    Offered --> Sent: Client emits request
    Sent --> Rejected: Gateway rejects
    Sent --> Accepted: Server confirms acceptance
    Sent --> Unknown: Timeout or connection lost
    Accepted --> Queued: Store job/message
    Accepted --> Processing: Process synchronously
    Queued --> Processing: Worker picks up job
    Processing --> Completed: Valid business outcome
    Processing --> Failed: Terminal failure
    Processing --> Queued: Controlled retry
    Queued --> Cancelled: Accepted cancellation
    Unknown --> Completed: Reconciliation shows completed
    Unknown --> Failed: Reconciliation shows failed
    Unknown --> Pending: Confirmed still processing
```

This diagram illustrates generalized states. Every system must explicitly define when a request counts as accepted, when errors become terminal failures, and the procedure for resolving `unknown` outcomes. Never turn `unknown` into `failed` solely because the client timed out: the server may have committed side effects before the connection dropped.

## 4. Client-Side Quantity Balance

For a cohort of request attempts emitted over a defined interval, at snapshot time, every attempt should classify into an observable state. A client-side balance equation can be written as:

\[
N_{sent} = N_{response\_success} + N_{response\_error} + N_{timeout/disconnect} + N_{in\_flight}
\]

Where:

- `N_sent`: attempts actually transmitted by the client.
- `N_response_success`: attempts receiving a response meeting defined technical criteria.
- `N_response_error`: attempts receiving an error or rejection response.
- `N_timeout/disconnect`: attempts timing out, resetting connections, or losing replies before outcomes are known.
- `N_in_flight`: attempts still awaiting a response at snapshot time.

This balances at the attempt level. If the load generator missed its schedule prior to sending, those belong to `offered_but_not_sent` and must be reported separately:

\[
N_{offered} = N_{sent} + N_{not\_sent}
\]

`N_not_sent` can stem from an overloaded generator, worker limits, tool rate limiters, or delayed schedules. Never count unsent requests as server errors, yet disclose them transparently because the test failed to deliver the planned load.

A technically successful response does not guarantee a successful logical operation. For instance, a `202` response counts toward accepted responses, while the logical operation remains pending until the final outcome is verified.

## 5. Server-Side Quantity Balance

On the server side, balance across unique accepted logical operations. At a snapshot timestamp, you can use:

\[
N_{accepted} = N_{completed} + N_{failed} + N_{pending} + N_{cancelled} + N_{unresolved}
\]

Where:

- `N_accepted`: unique operations acknowledged by the ingestion point and taken under processing responsibility.
- `N_completed`: operations completed successfully per business criteria.
- `N_failed`: operations ending in a terminal failure state.
- `N_pending`: operations still queued or processing without a terminal state.
- `N_cancelled`: operations cancelled per rules with confirmed cancellation state.
- `N_unresolved`: accepted operations whose state cannot yet be reliably determined due to missing logs, state bugs, or lost reconciliation data.

Categories in this equation must be mutually exclusive at the same point in time. When an operation transitions from pending to completed, it must leave the pending bucket and enter completed; do not sum cumulative state counters as if they were independent events.

`N_unresolved` is not a desirable business state. It is a reconciliation bucket exposing evidence gaps. If unresolved operations exist, never report that all work completed merely because completed plus failed appears to match some expected number.

### 5.1. Decomposing Pending

To locate where backlog sits, split pending into:

\[
N_{pending} = N_{queued} + N_{processing}
\]

If the system has multiple queues or stages, break it down further by queue, consumer group, partition, or task type. Ensure each operation is counted once per snapshot; a message currently retrying must not be counted simultaneously in both the primary queue and retry queue if it is the same logical operation.

### 5.2. Counting Unique Operations and Duplicate Attempts

In systems with retries, received request counts can exceed logical operation counts. Use operation IDs or idempotency keys to deduplicate at the business level, while keeping attempt counts to measure retry overhead.

Example: 1,000 logical operations generate 1,120 attempts. If all 1,000 operations complete, business throughput is 1,000 completions; the 120 extra attempts are retry overhead. Do not report 1,120 completed transactions.

## 6. Timeout Outcomes and Unknown State

Timeouts are frequently misinterpreted as terminal failures. When a client receives no response, at least three possibilities exist:

1. The request never reached the server or was lost before the ingestion point.
2. The server accepted it but has not finished; work remains pending.
3. The server completed side effects or committed, yet the response was lost on the way back to the client.

Consequently, a client timeout is an outcome of an attempt—not sufficient to determine the terminal state of the logical operation. Query status via operation ID, idempotency key, or correlation ID; reconcile server logs, transaction markers, and authoritative business data.

If undetermined, keep the state `unresolved`/`unknown` and report its count separately. Retries are safe only when the API supports idempotency or adequate deduplication. If a client generates a new operation ID on each retry, the system may produce duplicate side effects.

### 6.1. Timeout Classification Rules

| Client Observation | Server-Side Evidence | Logical Operation Classification |
|---|---|---|
| Timeout before response | Operation not found at ingestion point after thorough reconciliation | Acceptance unconfirmed; record separately alongside attempt timeout |
| Timeout | Operation in queued/processing state | Pending |
| Timeout | Operation committed with valid business result | Completed; attempt response was lost |
| Timeout | Operation in terminal failed state | Failed |
| Timeout | Missing logs or state unqueryable | Unresolved; do not guess |

Wait times for reconciliation must be defined. Waiting too briefly labels late completions as unresolved; waiting forever hides lost messages or stuck consumers. Record both snapshot-time states and final outcomes after the drain/settlement deadline.

## 7. Distinguishing Event Counts, Current State, and Cohorts

A common cause of mismatched balances is mixing event counters with current-state gauges.

- **Event counter:** counts events occurring during an interval, e.g., requests accepted in one minute.
- **Current-state gauge:** measures operations currently pending or processing at sampling time.
- **Cohort count:** counts operations grouped by emission or acceptance time, then tracks final outcomes of that exact group.

You cannot subtract completions in this minute from acceptances in the same minute to compute new backlog accurately, because completions in this minute may belong to requests accepted in the prior minute. To reconcile over time, attach operation IDs and track cohorts or maintain a timestamped, stateful event ledger.

### 7.1. Event-Time vs. Processing-Time Windows

An operation might be sent at 10:00, accepted at 10:00:01, and completed at 10:00:40. When bucketed by event timestamp, acceptance falls in the 10:00 window while completion may fall in the next window. This is normal and does not imply lost requests.

Store at least:

- `sent_at`: when client starts sending the attempt.
- `accepted_at`: when ingestion point confirms the operation.
- `started_at`: when a worker begins processing, if applicable.
- `completed_at` or `failed_at`: when terminal state is recorded.
- `observed_at`: when monitoring collects the event.

Separating event time from observation/processing time handles late-arriving events, telemetry lag, and clock skew. Clocks must be synchronized or skew-adjusted properly.

### 7.2. Tracking a Cohort to Completion

For thorough verification, select a cohort of operations sent within a defined time range. After stopping load generation, continue tracking until:

- Every operation reaches a terminal state; or
- The defined drain/settlement deadline expires, with remaining items reported as pending/unresolved.

Record counts separately at load-stop time and post-drain. Sampling only when load stops can misclassify valid in-flight operations as failures. Skipping an initial snapshot can cause pre-existing backlog to be misattributed to the new workload.

## 8. Throughput, Backlog, and Wait Time

Throughput must be measured at multiple points:

- Offered rate: rate requested by the profile.
- Sent rate: rate of attempts actually transmitted by the client.
- Accepted rate: rate of logical operations ingested.
- Completion rate: rate of logical operations finishing accurately.
- Failure rate: rate of operations entering terminal failure states.

In a stable system after warm-up, long-term completion rate must match accepted rate if backlog is not permitted to grow indefinitely. If accepted rate exceeds completion rate for long periods, pending work accumulates.

Backlog is not merely a job count. Measure oldest pending age, queue wait time, queue depth per type, consumer lag, and drain rate. A queue with 10,000 jobs processing 5,000 jobs/second may pose less risk than a queue with 100 jobs and zero active consumers.

### 8.1. Relationship Between Backlog, Arrivals, and Completions

Over a time interval, the change in unfinished work can be expressed simply as:

\[
Backlog_{end} = Backlog_{start} + Accepted - Terminal\_outcomes
\]

Where `Terminal_outcomes` is the number of operations transitioning to completed, failed, or cancelled within the same scope and window. If acceptances exceed terminal outcomes, backlog grows; if smaller, backlog shrinks. Use consistent logical operation units and identical time ranges.

### 8.2. Little's Law

In a stable system, Little's relation is commonly expressed as:

\[
L = \lambda W
\]

Where:

- `L` is the average number of tasks in the system (waiting plus processing).
- `λ` is the average throughput of tasks passing through the system.
- `W` is the average time a task spends in the system.

For example, if a system is steady at 200 operations/second and average time from acceptance to completion is 2 seconds, the average number of operations in the system is roughly 400. This relation serves as a sanity check on queue and latency metrics.

Little's Law assumes a stable system and consistent measurement boundaries. When backlog grows unboundedly or workload is unstable, do not apply the formula mechanically to infer wait times.

## 9. Building Reconciliation with IDs and Event Ledgers

Explaining discrepancies between client and server requires end-to-end identifiers. A test data structure might include:

| Field | Meaning |
|---|---|
| `operation_id` | Unique ID for the logical operation |
| `attempt_id` | Distinct ID per transmission/retry |
| `idempotency_key` | Key preventing duplicate side effects on resubmission |
| `correlation_id` | Links events across gateways and multiple services |
| `sent_at` | Client send start timestamp |
| `accepted_at` | Server acceptance confirmation timestamp |
| `terminal_status` | completed, failed, cancelled, or no terminal state yet |
| `terminal_at` | Timestamp when terminal state was recorded |
| `result_reference` | Transaction code or business record for reconciliation |

An event ledger should store append-only events or serve as an independent expectation source reliable enough to reconstruct history. Each operation can produce multiple events such as accepted, queued, processing, retry, and completed. Overwriting history strips the team's ability to explain why an operation retried or transitioned states.

Example event record:

```json
{
  "operation_id": "op-000781",
  "attempt_id": "attempt-03",
  "idempotency_key": "create-order-781",
  "correlation_id": "trace-9af2",
  "event": "completed",
  "event_time": "2026-12-10T10:15:32.120+07:00",
  "result_reference": "order-781"
}
```

This is synthetic sample data. Do not place tokens, personal details, or payment data into test ledgers unnecessarily. Synthetic IDs suffice to join logs, traces, and business outcomes.

## 10. Reconciliation Across Reliability Test Types

### 10.1. Load and Capacity Tests

At each load level, record offered, sent, accepted, completed, failed, pending, and unresolved counts. If sent rate lags offered rate, inspect the load generator. If accepted rate lags sent rate, inspect gateways, networks, rate limits, and connection errors. If completion rate persistently lags accepted rate, inspect worker capacity, dependencies, queues, and databases.

Never claim a system sustains a given RPS based solely on offered rate. State clearly the rates actually sent, accepted, and accurately completed.

### 10.2. Soak/Endurance Tests

Monitor cumulative counters and pending gauges over time. A system may start with completion rate matching accepted rate yet slowly degrade due to memory leaks, pool exhaustion, or consumer lag. If pending climbs steadily despite constant offered rate, investigate the trend and oldest pending age.

After stopping load, measure drain time and confirm no operations vanished. A soak test is complete only after reconciling the cohort or explicitly noting unfinished work.

### 10.3. Overload and Backpressure

When load exceeds capacity, the system may reject early, bound queues, or apply backpressure. That can be correct behavior when designed to protect core functionality. Classify rejected requests clearly and ensure they are never miscounted as completed.

Observe:

- Offered-to-sent and sent-to-accepted ratios.
- Requests rejected due to rate limits or capacity.
- Pending counts, queue depth, and oldest age.
- Retry rates and attempts per operation.
- Completion rate after load subsides.
- Unresolved or lost operations.

A system that rejects in a controlled way and keeps backlog bounded can demonstrate better resilience than one that accepts everything yet never catches up.

### 10.4. Fault Injection and Failover

When slowing dependencies, stopping nodes, or partitioning networks, track each operation by ID. Some attempts may time out yet complete afterward. Verify whether client retries reuse the same idempotency key, whether the server deduplicates, and whether terminal states remain queryable.

After failover, reconcile:

- Operations accepted before the incident.
- Operations completed/failed/cancelled at snapshot.
- Operations pending in queues or processing.
- Operations unresolved due to lost responses or logs.
- Duplicate attempts and actual business side effects.
- RTO/RPO and final state after backlog drains.

### 10.5. Data Recovery Testing

After a restore, do not check only whether the database starts. Reconcile the manifest of pre-incident accepted operations against restored data, terminal states, and associated messages. Verify that acknowledged transactions survive, incomplete tasks can resume safely, and replaying does not trigger duplicate side effects.

## 11. Example: Reconciling an Order-Creation API Test

Suppose the load generator schedules 10,000 order-creation logical operations. Because operations can retry, total actual attempts reach 10,400.

Client-side observations:

| Metric | Count |
|---|---:|
| Offered logical operations | 10,000 |
| Sent attempts | 10,400 |
| Attempts receiving technical success response | 9,850 |
| Attempts receiving error response | 250 |
| Attempts timing out/disconnecting | 200 |
| Attempts still in-flight at snapshot | 100 |

Attempt buckets here refer to the same snapshot; if attempts yield multiple replies or retries, the event ledger must distinguish individual attempts from the operation's final outcome. Those 9,850 technical success responses do not imply 9,850 completed orders.

After reconciling operation IDs with the server, the team obtains:

| Logical Operation State at Snapshot | Count |
|---|---:|
| Completed per business rules | 8,900 |
| Terminal failed | 300 |
| Pending (queued or processing) | 650 |
| Validly cancelled | 50 |
| Unresolved | 100 |
| **Total accepted unique operations** | **10,000** |

The server-side balance matches 10,000 accepted operations. However, 650 pending and 100 unresolved operations mean the test cannot yet conclude all work finished. After stopping load and waiting until the drain deadline, the team reconciles again. If 600 pending complete, 30 end in terminal failure, and 20 remain pending past deadline; and investigating the 100 unresolved yields 70 completed, 20 failed, and 10 lacking sufficient evidence, the final report must reflect the updated states and retain the 10 unresolved.

The team also compares 10,400 attempts against 10,000 operations, confirming 400 extra attempts came from retries. If retries created zero duplicate orders, idempotency worked under test conditions. If 40 duplicate orders exist, even a high reported completion count fails business invariants.

## 12. Metrics to Report

| Category | Metrics | Meaning |
|---|---|---|
| Load generation | Offered rate, offered count, not-sent count | Did the generator achieve the target profile? |
| Client | Sent attempts, response success/error, timeouts, in-flight | What happened on each transmission? |
| Ingestion | Accepted unique operations, reject rate | How much work did the system agree to handle? |
| Outcomes | Completed, terminal failed, cancelled | How much work reached a terminal state? |
| Backlog | Pending, queued, processing, oldest pending age | How much work remains and how long has it waited? |
| Reconciliation | Unresolved, missing IDs, duplicate side effects | What are the evidence gaps or data discrepancies? |
| Retries | Attempts per operation, retry rate, deduplication count | What is the retry cost and idempotency effectiveness? |
| Performance | Completion throughput, latency p50/p95/p99 | At what speed and timing does valid work finish? |
| Recovery | Drain time, RTO, RPO, post-recovery backlog | How well does the system clear queued work post-fault? |

Segment by endpoint, operation type, tenant, dependency, region, and test phase where relevant. Avoid using operation IDs or request IDs as high-cardinality metric labels; retain IDs in logs/traces or ledgers for case-by-case tracing.

## 13. Reconciliation Execution Workflow

1. **Lock counting units:** separate offered operations, sent attempts, accepted unique operations, and business outcomes.
2. **Define states:** explicitly state accepted, completed, failed, pending, cancelled, and unresolved.
3. **Establish IDs:** generate operation ID, attempt ID, idempotency key, and correlation ID end-to-end.
4. **Define cohorts and windows:** specify operation grouping by send/acceptance time, snapshot time, and drain deadline.
5. **Instrument both sides:** collect metrics/events from load generator, gateway, service, queues, workers, and data stores.
6. **Measure baseline:** verify quantities balance under normal load before increasing load or injecting faults.
7. **Run workload and faults:** monitor states, retries, timeouts, backlog, and outcomes across every phase.
8. **Stop sending and drain:** continue tracking the cohort until completion or the defined deadline.
9. **Reconcile:** compare IDs, event ledger, business data, and counters; investigate every discrepancy.
10. **Report:** state actual load, completed throughput, failures, pending, unresolved, retry overhead, and evidence gaps.

Overall flow:

```mermaid
flowchart TD
    A[Define operations and attempts] --> B[Generate load and record IDs]
    B --> C[Measure sent and accepted]
    C --> D[Track completed, failed, pending]
    D --> E[Capture snapshot and stop load]
    E --> F[Drain until deadline]
    F --> G[Reconcile client, server, and business data]
    G --> H{Balanced and invariants met?}
    H -->|Yes| I[Save evidence and conclude]
    H -->|No| J[Classify discrepancies and investigate]
```

## 14. Common Mistakes

- **Counting attempts as transactions:** retries inflate request counts beyond unique business operations.
- **Treating `202 Accepted` as completed:** work may still be queued or processing.
- **Treating timeouts as terminal failures:** the server may have committed while the response was lost.
- **Using only client counters:** fails to show what the server accepted and finished.
- **Using only server counters:** misses requests the load generator failed to emit or lost pre-ingestion.
- **Adding event counters with state gauges:** mixes units and windows, breaking reconciliation.
- **Comparing same-minute accepted vs. completed without cohorts:** completed items may belong to an earlier cohort.
- **Failing to track pending after stopping load:** backlog may persist even after the test finishes.
- **Lumping unknown into failed or ignoring it:** loses visibility into indeterminate outcomes and transaction risks.
- **Skipping side-effect reconciliation:** operations report completed yet create duplicate orders, payments, or messages.
- **Failing to check the load generator:** tool misses offered rate yet results are blamed on server limits.
- **Omitting end-to-end IDs:** makes it impossible to explain which requests were lost, retried, or finished late.

## 15. Completion and Reporting Criteria

A test with trustworthy reconciliation must record:

1. Clear definitions of request attempt, logical operation, and acceptance confirmation point.
2. Client-side and server-side balance equations with mutually exclusive categories.
3. Cohort, event-time window, snapshot time, and drain deadline.
4. Counts of offered, sent, not-sent, accepted, completed, failed, pending, cancelled, and unresolved.
5. Retry overhead, attempts per operation, and deduplication/idempotency results.
6. Completed throughput, latency, queue depth, oldest pending age, and drain time.
7. Evidence from load generator, gateway, service, queues, workers, and authoritative business data sources.
8. Reconciliation results for missing/duplicate operations, data, and side effects.
9. Telemetry limitations, clock skew, untraceable requests, and remaining assumptions.

Before concluding, verify that all counters use consistent units and scope, pending state is captured at a well-defined timestamp, timed-out operations are reconciled or retained as unresolved, and the cohort is tracked until the deadline. If counts do not match, report the exact discrepancy and missing evidence source; never fudge discrepancies into completed or failed buckets to force totals to balance.

Reconciling sent, completed, failed, and pending requests separates the load requested of the system from the work actually finished. By decoupling attempts from logical operations, tracking state end-to-end, measuring backlogs, and treating timeouts as potentially indeterminate outcomes, teams can uncover lost requests, duplicate-creating retries, slow consumers, and undrained backlogs—problems that a standalone RPS number or success response ratio cannot reveal.
