# Recording Attempt Counts, Failure Causes, and Final Outcomes

In systems with retries, a single business request can execute multiple times before succeeding or ending in failure. For example, an order update transaction might encounter a deadlock, be re-run, and succeed on the third attempt. If the system only logs a line saying "request failed" or counts only requests, operations teams struggle to tell how many attempts occurred, which error triggered retries, and what the final outcome of the request was.

To properly observe and handle retries, distinguish three concepts:

- **Request/operation:** a business unit that a user or system wants to complete, such as creating an order with request ID `REQ-123`.
- **Attempt:** a single execution of the operation. The initial run is attempt 1; each retry creates a subsequent attempt.
- **Final outcome:** the terminal state of the operation once it has succeeded, failed permanently, exhausted its retry budget, been canceled, or requires further handling in an error queue.

One operation can have multiple attempts, yet only one published final outcome. Recording the full history helps answer: how many times the operation ran, why each attempt failed, whether the error was considered retryable, which attempt succeeded, and what result the user ultimately received.

## 1. Distinguishing Operation, Attempt, and Retry

Suppose an API receives a money transfer request. The application tries to execute the transaction, but on the first try the database reports a deadlock. Policy permits up to two retries after the initial run. The second attempt hits a lock timeout; the third succeeds.

```text
Operation: transfer-REQ-123

Attempt 1: start -> deadlock -> failed, retryable
    |
    +-- backoff
         |
Attempt 2: start -> lock timeout -> failed, retryable
    |
    +-- backoff
         |
Attempt 3: start -> commit succeeded
    |
Final outcome: SUCCEEDED
Total attempts: 3
Retries: 2
```

Conventions should be consistent across the entire system:

- `attempt_number` starts at 1, including the initial execution.
- `retry_count = attempt_count - 1` once the operation has at least one attempt.
- `max_attempts` is the maximum total number of executions, not additional retries. For example, `max_attempts = 3` means one initial run and up to two retries.
- Each attempt has its own identifier, yet all attempts of the same operation share the same `operation_id` or `correlation_id`.
- The final outcome belongs to the operation, not confused with the outcome of an individual attempt.

Inconsistent counting often leads to misleading metrics. A dashboard showing "retry count = 3" might be interpreted as three total runs or three re-runs after the first. Record `attempt_count` and `retry_count` as two separate fields if both are needed.

## 2. Classifying Failure Causes

Not every error should be retried. Before recording an error, the application should classify its cause so retry policies and reports accurately reflect reality.

| Error category | Examples | Retryable? | Handling approach |
|---|---|---|---|
| Transient concurrency conflict | Deadlock, serialization failure, optimistic version conflict | Usually yes, if entire operation can re-run safely | Roll back, re-read data, and retry entire transaction |
| Resource wait timeout | Lock wait timeout, pool acquisition timeout | Possible, depending on budget and contention | Backoff, cap attempts and total time |
| Connection/transient error | Connection loss, database failover, HTTP 503 | Possible, provided prior outcome clarity is checked | Controlled retry with idempotency |
| Invalid data/business rule | Constraint violation, insufficient balance, disallowed state | Usually no | Return business error or ask user to fix input |
| Auth/authorization | Bad credentials, missing privileges | Usually no | Fix config or permissions; do not retry continuously |
| Expired or canceled | Request deadline, user cancel, worker stopped | Do not auto-retry if budget exhausted or request canceled | Record canceled/expired status and escalate if needed |
| Unknown outcome | Connection lost while sending COMMIT or calling external service | Cannot conclude from error alone | Query state via idempotency key or reconciliation |

`retryable` is an application policy decision, not something to infer merely from the presence of an exception. For example, a connection error can occur before the database receives the command, or after the database committed while the response had not yet reached the client. The two cases require different handling.

### Recording Structured Error Codes

Instead of logging only free-form messages like `Something went wrong`, record filterable and aggregatable fields:

- `failure_category`: `DEADLOCK`, `LOCK_TIMEOUT`, `SERIALIZATION_FAILURE`, `VALIDATION`, `CONNECTION`, `DEADLINE_EXCEEDED`...
- `error_code`: SQLSTATE, vendor error code, HTTP status, or business error code.
- `exception_type`: exception class name or library error type.
- `failure_phase`: `START`, `DATABASE`, `COMMIT`, `REMOTE_CALL`, `CANCELLED`...
- `retryable`: the policy decision at the moment of failure.
- `safe_message`: short message stripped of sensitive data.

Keep both the raw error code and normalized classification. Raw codes aid database/driver-level debugging; normalized classifications enable cross-service error dashboards.

## 3. Distinguishing Attempt Failures from the Operation's Final Outcome

A failed attempt does not mean the operation failed permanently. If attempt 1 hits a deadlock yet attempt 2 succeeds, attempt history must preserve both outcomes while the operation's final outcome is `SUCCEEDED`.

Common operation states:

| Final outcome | Meaning |
|---|---|
| `SUCCEEDED` | Operation completed and outcome was confirmed |
| `FAILED_PERMANENT` | Error cannot be resolved by retrying, e.g., invalid data or insufficient permissions |
| `FAILED_RETRY_EXHAUSTED` | Exhausted attempt limit or retry budget without succeeding |
| `TIMED_OUT` | Overall operation deadline expired |
| `CANCELLED` | Operation canceled per request or policy |
| `PENDING_RECONCILIATION` | Outcome undetermined; requires lookup or reconciliation before concluding |
| `DEAD_LETTERED` | Work moved to an error queue for investigation or manual handling |

Not every system needs all of these states. Choose a minimal set sufficient for the domain and clearly define permitted state transitions. In particular, never mark `FAILED_PERMANENT` when the actual outcome is still undetermined.

Example state flow:

```text
PENDING
   |
   v
RUNNING (attempt 1)
   |
   +-- success ------------------------> SUCCEEDED
   |
   +-- permanent failure -------------> FAILED_PERMANENT
   |
   +-- retryable failure
          |
          +-- budget remaining --------> WAITING_RETRY -> RUNNING (attempt 2...)
          |
          +-- budget exhausted --------> FAILED_RETRY_EXHAUSTED
   |
   +-- outcome unknown ---------------> PENDING_RECONCILIATION
```

An operation may transition into only one terminal state according to business rules. If multiple workers process concurrently, updating the final state must be protected by optimistic versioning, locks, or conditional updates so two workers do not record conflicting outcomes.

## 4. Data Design for Persisting Attempt History

For critical operations, application logs may not suffice because logs can rotate, be dropped, or live apart from business state. An operation record and an attempt history table can be persisted in the database.

Illustrative PostgreSQL-style schema:

```sql
CREATE TABLE operation_run (
    operation_id UUID PRIMARY KEY,
    idempotency_key VARCHAR(120) UNIQUE,
    operation_type VARCHAR(80) NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    final_error_category VARCHAR(60),
    final_error_code VARCHAR(120),
    result_reference VARCHAR(200),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE operation_attempt (
    attempt_id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES operation_run(operation_id),
    attempt_number INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    failure_category VARCHAR(60),
    error_code VARCHAR(120),
    exception_type VARCHAR(200),
    failure_phase VARCHAR(40),
    retryable BOOLEAN,
    next_retry_at TIMESTAMPTZ,
    duration_ms BIGINT,
    UNIQUE (operation_id, attempt_number)
);
```

`operation_run` stores overall state and final outcome. `operation_attempt` records each individual execution. The `UNIQUE (operation_id, attempt_number)` constraint prevents duplicate attempt numbering for the same operation.

Additional fields can be added as needed:

- `correlation_id` or `trace_id` to link with logs and distributed traces.
- `worker_id` or `instance_id` to identify which worker handled the attempt.
- `scheduled_at` and `next_retry_at` to inspect retry scheduling.
- `retry_delay_ms` to observe actual backoff intervals.
- `input_hash` or `payload_reference` to correlate payloads without copying sensitive data.
- `result_reference` to point to the created order, transaction, or business artifact.

Do not store full sensitive payloads, access tokens, passwords, or payment card data in error history tables. Store only reference IDs or filtered fields needed for investigation.

## 5. Recording Attempt Start and Completion

An attempt follows a clear lifecycle:

1. Create an attempt record with `status = RUNNING`, attempt number, and start timestamp.
2. Execute the transaction or service call.
3. On success, record `status = SUCCEEDED`, `finished_at`, `duration_ms`, and result reference.
4. On failure, record `status = FAILED`, failure category, error code, failure phase, and retry decision.
5. If retrying, record `next_retry_at` and update the operation to wait for retry.
6. If not retrying further, update the operation's final outcome.

```text
Create operation
   |
Create attempt 1: RUNNING
   |
Execute business logic
   |
   +-- success --> attempt 1 SUCCEEDED --> operation SUCCEEDED
   |
   +-- failure --> attempt 1 FAILED
                       |
                       +-- retryable and budget remaining
                       |      -> WAITING_RETRY
                       |      -> create attempt 2
                       |
                       +-- no retry
                              -> operation FAILED_...
```

`started_at` and `finished_at` measure each attempt's duration. `next_retry_at` shows when the system expects to re-run. If a worker crashes mid-run, the attempt may stay `RUNNING`; the system needs leases, heartbeats, or timeouts to detect abandoned attempts and recover safely.

## 6. Recording History When a Transaction Rolls Back

A practical issue is that if attempt history is written inside the business transaction itself and that transaction rolls back, the history record rolls back too. The system then loses the failure cause.

Several design options exist:

### Write History in a Separate Transaction

Once the business transaction fails and rolls back, the application opens a separate transaction to write the attempt failure. This is simple, though a brief window exists between the failure and writing history. If the process dies during that window, the attempt may lack a completion record.

### Record Attempt Start Before Execution

Create the `RUNNING` record before starting the business transaction. If the worker crashes or the transaction rolls back, a supervisor can detect stale attempts not updated within a threshold and mark them `ABANDONED`/`TIMED_OUT` per policy. Heartbeats or leases are needed to distinguish a dead worker from a long-running active task.

### Use Events/Outbox or an External Observability System

Attempt started/failed events can be emitted to a logging pipeline or message broker. If events must be emitted atomically with committed business changes, use a transactional outbox: write the outbox event inside the same transaction as business data, then have a worker publish after commit. For events about rolled-back transactions, write them in a separate transaction or emit to an external observability pipeline after confirming rollback.

No approach guarantees complete history if a process can crash strictly between any two steps. Therefore, combine start records, leases/heartbeats, recovery jobs, and reconciliation to catch abandoned attempts.

## 7. Structured Logging per Attempt

Logs should be structured data so they can be filtered by operation, attempt, error type, or time. JSON example:

```json
{
  "event": "operation_attempt_failed",
  "operation_id": "7e2c1b7a-8a3d-4b22-9a0c-1d6d10c00001",
  "attempt_id": "c12b5d80-5c9a-4e4d-9c3e-3a1d5f000002",
  "attempt_number": 2,
  "max_attempts": 4,
  "operation_type": "TRANSFER",
  "failure_category": "DEADLOCK",
  "error_code": "40P01",
  "failure_phase": "DATABASE",
  "retryable": true,
  "duration_ms": 184,
  "next_retry_delay_ms": 250,
  "trace_id": "trace-example-001"
}
```

These fields tell operators this was the second attempt of a specific operation, what failed, whether it was retried, and when it is scheduled to run again. Do not dump full exception contents into every log if they might contain SQL parameters or personal data. Log `exception_type`, error code, and sanitized messages.

Distinguish event logs from access logs. A single request may emit multiple events: operation accepted, attempt started, attempt failed, retry scheduled, and operation completed. Each event has its own timestamp while sharing `operation_id` to stitch the sequence together.

## 8. Linking Attempts with Trace and Correlation IDs

In multi-service systems, an operation can traverse an API gateway, business services, databases, and worker queues. Each attempt might run in a different process or instance. Relying solely on thread IDs or the initial HTTP request ID breaks traceability once messages enter queues.

Maintain these identifiers:

- `operation_id`: stable identifier for one business request across all retries.
- `attempt_id`: unique identifier for a single execution attempt.
- `correlation_id`: identifier linking components participating in the same business flow.
- `trace_id` and `span_id`: distributed tracing identifiers; each attempt or downstream call can create its own span within the appropriate trace.
- `idempotency_key`: deduplication key for the operation from the client or producer.

Never use `attempt_id` as an idempotency key, because each retry gets a different attempt ID. Using a different key on every resend can cause the target service to treat them as brand-new business requests and execute duplicates.

## 9. Recording Causes and Retry Decisions Separately

The failure cause and the retry decision should be two distinct pieces of data:

- `failure_category = DEADLOCK` describes what happened.
- `retryable = true` describes that application policy permitted a retry.
- `retry_policy = DB_TRANSIENT_V2` indicates which rule produced the decision.
- `next_retry_at` or `retry_delay_ms` records the chosen retry schedule.

The same error type may receive different retry decisions depending on the operation. For instance, a lock timeout in a report-reading task might retry once; a lock timeout when the request deadline is almost up might not retry. Persisting both the decision and policy version explains why two operations with the same error code had different outcomes.

Examples:

| Error | Context | Possible decision |
|---|---|---|
| Deadlock | Update transaction safe to re-run | Retry entire transaction |
| Optimistic version conflict | User editing a form | Return conflict so user can merge changes |
| Lock timeout | Worker queue has ample time left | Backoff then retry |
| Validation/constraint violation | Invalid input data | Do not retry |
| HTTP 503 | Target service supports idempotency | Retry with backoff and same idempotency key |
| Timeout during commit | Unknown whether database committed | Query status, do not create new operation |

## 10. Final Outcomes and Undetermined Cases

An operation should only be marked `SUCCEEDED` when the application has proof the business outcome was confirmed. For database transactions, that is normally a confirmed commit. For external service calls, rely on the response or a status lookup mechanism supported by that service.

If the connection drops right while sending `COMMIT`, the application may not know whether the transaction committed. Marking `FAILED` and re-running under a new operation ID risks executing a money transfer or order creation twice. Marking `SUCCEEDED` when the database actually rolled back falsely reports success.

In this situation, record an intermediate state such as `PENDING_RECONCILIATION` or `UNKNOWN_OUTCOME`, then look up by idempotency key, business reference, or transaction reference. Only after confirming state should the operation transition to `SUCCEEDED` or `FAILED_PERMANENT`.

Example flow:

```text
Send COMMIT
   |
   +-- commit confirmed --------------> SUCCEEDED
   |
   +-- explicit rollback error -------> FAILED / possibly retryable
   |
   +-- connection lost, outcome unclear -> PENDING_RECONCILIATION
                                             |
                                             +-- lookup shows committed -> SUCCEEDED
                                             +-- lookup shows uncommitted -> safe retry
                                             +-- still unclear -> continue reconciliation
```

## 11. Preventing Duplicate Execution via Idempotency

Recording attempts only provides observability; it does not by itself stop an operation from executing twice. Operations that create data or call external services need a stable idempotency key.

Example table storing idempotency results:

```sql
CREATE TABLE idempotency_record (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    result_reference VARCHAR(200),
    created_at TIMESTAMP NOT NULL
);
```

Upon receiving a request:

1. Check if `idempotency_key` already exists.
2. If absent, create the record and execute the operation inside an appropriate transaction.
3. If already completed, return the stored outcome.
4. If in progress, return an in-progress status or allow the caller to poll later.
5. If the key exists with a different request hash, reject because the same key is being used for a different payload.

Every retry of the same operation must reuse the idempotency key. If each attempt uses a new key, the idempotency layer cannot recognize retries as the same business request.

## 12. Metrics to Understand Retry Quality

Logs tell the story of an individual operation; metrics reveal system-wide trends. Separate operation counts from attempt counts.

Useful metrics:

| Metric | Meaning |
|---|---|
| `operations_started_total` | Total operations accepted |
| `operations_succeeded_total` | Total operations ending in success |
| `operations_failed_total` | Total operations ending in failure |
| `attempts_started_total` | Total attempts started, including initial runs and retries |
| `attempts_failed_total` | Total failed attempts |
| `retries_scheduled_total` | Number of scheduled retries |
| `retry_exhausted_total` | Number of operations exhausting their retry budget |
| `attempt_duration_seconds` | Duration of each attempt |
| `operation_duration_seconds` | Total elapsed time from operation receipt to final outcome |
| `retry_delay_seconds` | Wait intervals between attempts |
| `unknown_outcome_total` | Operations requiring reconciliation due to unclear outcomes |

Derived calculations:

\[
\text{Average attempts per operation} =
\frac{\text{attempts started}}{\text{operations started}}
\]

\[
\text{Retry rate} =
\frac{\text{retries scheduled}}{\text{operations started}}
\times 100\%
\]

Examine these two ratios alongside final success rate, operation latency, and retry-exhausted counts. Rising retry rates can signal database overload, deadlocks, unstable dependencies, or an overly aggressive retry policy.

Avoid using `operation_id`, `attempt_id`, emails, user IDs, or idempotency keys as high-cardinality metric labels. Those belong in logs/traces; metrics should use bounded-cardinality labels such as `operation_type`, `failure_category`, `service`, and `final_outcome`.

## 13. Dashboards and Alerting

A retry dashboard should answer:

- What is the final operation success rate?
- How many operations require more than one attempt?
- Which error category generates the most retries?
- How are average, p95, and p99 durations changing for attempts and operations?
- How many operations are awaiting retry, out of retries, or awaiting reconciliation?
- Are any operations stuck with an attempt `RUNNING` too long without a heartbeat?
- Is the retry increase concentrated on a specific database, shard, endpoint, or operation type?

Example scenario requiring investigation:

```text
Operations started:           steady
Attempts per operation:       rose from 1.02 to 1.80
Deadlock failures:            spiked sharply
Final success rate:           dropped
Operation p99 duration:       increased

Interpretation:
Many operations are retrying due to deadlocks; retries add load and prolong completion time.
Find transactions locking resources in different orders, then align access order or shorten lock hold times.
```

Do not alert solely when `attempts_failed_total` increases. An operation might fail one attempt and succeed on the next; that counter rises while user experience remains fine. Monitor final outcomes, retry rates, completion times, and unresolved operations simultaneously.

## 14. Long-Term History Retention and Privacy

Attempt history can grow rapidly in high-traffic systems. Define retention periods based on investigation needs, auditing, and data regulations:

- Retain detailed attempt records for the window needed for incident investigation.
- Keep aggregated metrics longer for trend analysis.
- Partition attempt tables by time to purge old data efficiently.
- Store sanitized error messages; avoid storing full payloads or authentication secrets.
- Restrict read access to history containing sensitive business information.
- Ensure data deletion or anonymization complies with system retention policies.

Do not treat the attempt table as an unbounded archive for every request body. Record only the data necessary to explain causes and outcomes.

## 15. Designing Retry Observability

When building a retryable operation, establish upfront:

1. **Operation identity:** create an `operation_id` and stable idempotency key across all attempts.
2. **Attempt identity:** create an `attempt_id`, numbered from 1, and define `max_attempts` as total executions.
3. **Error classification:** standardize category, error code, exception type, and failure phase.
4. **Retry decision:** record `retryable`, retry policy version, and delay/next retry time.
5. **Attempt state:** record start, finish, duration, and outcome of each run.
6. **Final outcome:** conclude success or permanent failure only with proof; use a reconciliation state when unclear.
7. **History storage:** separate history transactions from rollback-prone business transactions; use leases/heartbeats to detect abandoned attempts.
8. **Tracing correlation:** propagate operation ID, correlation ID, and trace context across queues and downstream services.
9. **Metrics:** separate operation metrics from attempt metrics and avoid high-cardinality labels.
10. **Retention and access control:** retain enough to investigate without keeping unnecessary sensitive data.

## 16. Key Points to Remember

- An operation is a business request; an attempt is a single execution; a retry is an additional execution after the first.
- `attempt_count` includes the initial run; `retry_count` equals attempt count minus one.
- A failed attempt does not mean the operation failed finally.
- Record raw root causes, normalized classifications, and retry decisions.
- Distinguish retryable errors, permanent errors, and undetermined outcomes.
- Attempt history written inside a rolled-back transaction is lost too; design independent writes, leases/heartbeats, or appropriate events.
- Use a stable operation ID, distinct attempt IDs, and an unchanging idempotency key across retries.
- Never mark success unless commit is confirmed; unclear outcomes require reconciliation.
- Track operation metrics and attempt metrics separately so rising retries are not mistaken for rising traffic.
- Protect logs and history from sensitive payloads while enforcing appropriate retention.

Comprehensive retry recording enables systems to explain not just that one statement errored, but the entire journey of a business request from initial run to final outcome. When every attempt has clear identity, timing, cause, and decision metadata, engineering teams can distinguish transient glitches from permanent failures, spot abnormal retry spikes, and pinpoint exactly which operations require reconciliation or intervention.
