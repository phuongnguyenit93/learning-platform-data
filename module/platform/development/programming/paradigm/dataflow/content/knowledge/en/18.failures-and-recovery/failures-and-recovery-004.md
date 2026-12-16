# Retry Backoff, Attempt Limits, and Persistent Failed Records

## Lesson objectives

In **Dataflow Programming**, a record may pass through multiple operators and external services. A processing step sometimes fails due to network errors, temporary service outages, rate limiting, malformed data, or business rule violations. If every failure is retried immediately and indefinitely, pipelines trigger retry storms, saturate queues, and spread failures outward.

A recovery strategy must classify failures, choose when to retry, bound total attempts, and decide where to store unprocessable records. **Exponential backoff** widens wait intervals; **retry limits/budgets** stop a record from consuming resources forever; **dead-letter queues (DLQs)** retain persistent failures for controlled inspection or reprocessing.

After this lesson, learners will be able to:

- Distinguish transient, permanent, and unknown failures.
- Design exponential backoff, jitter, and `Retry-After` handling.
- Define max attempts, deadlines, retry budgets, and concurrency limits.
- Prevent retry storms, head-of-line blocking, and load amplification.
- Distinguish poison records from prolonged infrastructure outages.
- Design DLQ envelopes, retention, observability, and redrive flows.
- Preserve ACKs, checkpoints, ordering, and idempotency across retries.
- Implement a retry policy in Java 17 and test edge cases.

## 1. Why must retries be bounded?

Consider an order-processing dataflow:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> P["Persist"]
    P --> A["Acknowledge"]
    E -.->|"failure"| R["Retry policy"]
    R -.->|"retry"| E
    R -.->|"exhausted / permanent"| D["Dead-letter queue"]
~~~

Retries recover from transient disruptions without operator intervention—for example, a restarting database, TCP reset, or brief HTTP 503. However, retries cannot fix every error:

- A record missing a required field will still fail on attempt 100.
- Bad credentials will not heal by waiting.
- An overloaded database gets worse when every worker retries simultaneously.
- A failing record can stall a partition and block subsequent records.

Retries must answer four questions:

1. Can this failure self-heal?
2. When is another attempt allowed?
3. What are the maximum attempts or total elapsed duration?
4. If it still fails, how are the record and source progress handled?

### Retries are part of flow control

A record waiting to retry still holds resources: memory, retry queues, timers, connection pools, or processing slots. Retry policies must coordinate with backpressure, bounded queues, concurrency limits, and deadlines.

If workers ingest 10,000 records/second while downstream handles only 5,000 records/second, retrying creates zero extra capacity. It only swells pending work.

## 2. Classify failures before retrying

Never retry solely because an exception occurred. Classify by root cause and recoverability:

| Failure class | Examples | Handling direction |
|---|---|---|
| Transient | Connection reset, brief timeout, HTTP 503 | Retry with backoff |
| Throttling | HTTP 429, temporary quota exhaustion | Honor `Retry-After`, throttle rate |
| Permanent/data error | Invalid schema, missing required field | Do not retry; DLQ or reject |
| Authorization/configuration | Expired token, wrong permission, bad endpoint | Pause or retry after configuration fix |
| Resource pressure | Pool connection exhaustion, full queue | Backpressure, lower concurrency; bounded retry |
| Unknown | Unclassified exception | Conservative policy, log, and bound attempts |

Classification also depends on service contracts. HTTP 400 usually indicates a bad request, though some APIs return 400 for recoverable cases. HTTP 500 is often transient, yet an application logic bug throwing 500 will repeat forever.

### Retryable vs. non-retryable

~~~text
if failure is transient:
    schedule retry if budget remains
else:
    route to permanent-failure handling
~~~

A classifier should inspect:

- Exception type and root cause.
- Remote service response codes.
- `Retry-After` or quota reset headers.
- Circuit breaker state.
- Remaining deadline.
- Attempts consumed so far.

Do not retry programming bugs such as `NullPointerException` or invariant violations by default. Those typically require code or data fixes.

### Distinguishing record failures from partition failures

A single record can fail independently, such as schema-invalid JSON. An entire partition can fail due to a dropped broker connection or unavailable state backend. The two require different recovery scopes:

- Record-level failures can be routed to a DLQ without stopping valid records when semantics allow.
- Partition-level failures generally require pausing/retrying the partition, restoring state, or failing the task for runtime restart.

Never dump an entire partition's records into a DLQ just because the broker briefly dropped connection.

## 3. Exponential backoff

**Exponential backoff** increases the wait interval after each failure. Given:

- `d0`: initial wait duration.
- `n`: failure count so far.
- `dmax`: maximum wait duration.

Base wait duration:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Example with `d0 = 500 ms` and `dmax = 8 seconds`:

| Failure # | Base wait duration |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6+ | 8 seconds |

Growing intervals give the system time to recover and avoid hammering an overloaded service.

### Why not retry immediately?

If 5,000 workers hit timeouts and all retry after 100 ms, they hit the same service in unison. If it has not recovered, the retry wave generates even heavier load. Backoff spaces out attempts and eases pressure.

### Caps are mandatory

Never let delays grow without limit. Bound:

- Max delay per wait.
- Max attempts per record.
- Max elapsed time/deadline for the entire operation.
- Retry budgets per worker, partition, tenant, or service.

Max delay caps the gap between two attempts; it does not replace max attempts or deadlines.

## 4. Jitter to prevent synchronized retries

Pure backoff still lets many workers retry at the exact same instant if they failed together with identical settings. **Jitter** adds random variation to spread requests across time.

Symmetric jitter:

\[
d'_n = d_n \times U(1-j,\;1+j)
\]

Where `U` is a uniform random draw and `j` is the jitter ratio between 0 and 1. The final result remains capped by max delay.

Full jitter:

\[
d'_n = U(0,\;d_n)
\]

Full jitter samples randomly between 0 and the backoff cap. Decorrelated jitter computes the next delay from the prior delay and configured cap, preventing clients from locking into identical cycles.

### Illustration

~~~text
Without jitter:
  worker A retries at 10:00:02
  worker B retries at 10:00:02
  worker C retries at 10:00:02

With jitter:
  worker A retries at 10:00:01.4
  worker B retries at 10:00:02.2
  worker C retries at 10:00:01.8
~~~

Timestamps are illustrative. Jitter does not increase service capacity; it breaks synchronization across retry traffic.

### Retry-After

Some APIs return `Retry-After` or quota-reset timestamps. Clients should respect valid hints:

- Do not retry before the requested time.
- Still enforce client-side deadlines and max delays.
- Add small jitter after the allowed timestamp if many clients may wake together.
- Handle malformed or excessive header values per policy.

Never let `Retry-After` override pipeline deadlines or retry budgets.

## 5. Max attempts, deadlines, and retry budgets

These three bounds address separate concerns:

| Bound | Meaning | Example |
|---|---|---|
| Max attempts | Maximum total operation calls, including the first | 5 attempts |
| Deadline | Latest timestamp by which the operation may continue | Complete within 20 seconds |
| Retry budget | Total retries allowed within a scope/ratio | Max 100 retries per minute |

### Count attempts consistently

If `maxAttempts = 4`:

~~~text
Attempt 1: initial execution
Attempt 2: first retry
Attempt 3: second retry
Attempt 4: third retry
After attempt 4 fails: exhausted
~~~

Some libraries use `maxRetries` to count retries excluding the initial attempt. Align counting definitions across layers so you do not accidentally allow more calls than intended.

### End-to-end deadlines

Propagate deadlines through downstream stages instead of creating fresh timeouts at every hop:

~~~text
remaining = deadline - now

If remaining <= 0:
  do not start a new attempt
If retryDelay >= remaining:
  do not schedule that retry
~~~

If each of 5 stages sets a 10-second timeout independently, total latency can exceed 50 seconds. A shared deadline keeps the pipeline within end-to-end SLAs.

### Retry budget

Per-record attempt limits can still generate massive load when millions of records fail together. Retry budgets cap retries at broader scopes:

- Per request/record.
- Per partition or worker.
- Per service/tenant.
- System-wide over a sliding window.

For instance, allow retries up to 10% of recent requests. When exhausted, workers fail fast, open circuit breakers, or shift records into slower wait states.

### Never let retries run forever

A record must never hold resources indefinitely. Combine max attempts, deadlines, and retry budgets. Define what happens on exhaustion: route to DLQ, fail partition, stop pipeline, or escalate.

## 6. Retry queues, backpressure, and head-of-line blocking

If a worker holds failed records in memory and sleeps while waiting to retry, it cannot process other records. As failures accumulate, the worker pool fills with sleeping tasks.

~~~mermaid
flowchart LR
    I["Input"] --> W["Worker"]
    W -->|"success"| O["Output / ACK"]
    W -->|"transient failure"| Q["Delayed retry queue"]
    Q -->|"due and budget available"| W
    W -->|"permanent / exhausted"| D["DLQ"]
~~~

### Delayed retry queue

Instead of blocking threads with sleep, persist retry items with a due timestamp and let a scheduler re-emit them when due. Bound the queue by both item count and bytes.

Minimum metadata per retry item:

- Event ID and payload or payload reference.
- Attempt count.
- Next eligible timestamp.
- Deadline and retry policy version.
- Partition/key/sequence if ordering matters.
- Last failure classification and error code.

### Head-of-line blocking

When a partition enforces strict ordering, one failing record can block every record behind it. Options:

- Pause the partition until the record succeeds or reaches a durable DLQ.
- Move the record to a separate retry lane and continue subsequent records if business rules permit out-of-order execution.
- Use sequences/versions so downstream detects gaps.
- Partition more granularly by key so one failing key does not block unrelated keys.

Never skip a failing record silently if downstream calculations depend on order or cumulative prior state.

### Bounded retry queues

A retry queue is still a buffer. When it fills up:

- Stop admitting new work or pause the source partition.
- Propagate backpressure upstream.
- Spill retry state durably if the architecture supports it.
- Reject or route via a defined overflow policy.

Never turn a retry queue into unbounded memory.

## 7. Poison records and persistent failures

A **poison record** is one that repeatedly fails a stage due to properties inherent to that record. Examples:

- Unparseable JSON.
- Missing required fields.
- Unsupported enum values.
- Oversized payloads.
- References to non-existent entities that will never appear.
- A record triggering a reproducible processing bug.

A record can be poisonous to the current consumer version yet become processable after a schema or code fix. Store raw records and metadata cleanly so they can be redriven later.

### Poison records vs. transient failures

| Signal | Transient failure | Poison record |
|---|---|---|
| Infrastructure dependency | Usually involved | Not necessarily |
| Likely to self-heal on retry | Possibly | Usually no |
| Impact scope | Often many records | Usually one record or payload group |
| Handling direction | Backoff and retry | Reject/DLQ or repair data |
| Investigation focus | Service health, network, quota | Payload, schema, business rules, code |

Do not label a record poisonous merely because it hit its retry limit. A prolonged dependency outage can fail thousands of healthy records. Classify root causes so valid data is not flushed into the DLQ during outages.

## 8. Dead-letter queue (DLQ)

A DLQ durably stores records that cannot continue down the main path after retry policies exhaust or classify the error as permanent.

~~~mermaid
flowchart TD
    E["Incoming record"] --> H["Handler"]
    H --> S{"Success?"}
    S -->|"Yes"| A["Commit output and ACK"]
    S -->|"No"| C{"Failure classification"}
    C -->|"Transient + budget"| R["Backoff / retry"]
    R --> H
    C -->|"Permanent or exhausted"| D["Persist DLQ envelope"]
    D --> K["ACK source after durable handoff"]
    K --> I["Inspect / repair / redrive"]
~~~

### What should a DLQ envelope contain?

| Field | Purpose |
|---|---|
| Original payload or immutable reference | Preserve data for inspection and replay |
| Event ID / source key | Identify record and prevent duplicates |
| Source topic/partition/offset or sequence | Trace source origin |
| Schema/version | Know how to decode payload |
| First/last failure timestamps | Track failure duration |
| Attempt count | Know how many tries occurred |
| Error class/code and classification | Categorize cause |
| Sanitized error message/stack reference | Aid debugging |
| Pipeline/operator/version | Identify the failing logic |
| Trace/correlation ID | Link logs and traces |
| Retry policy version | Know which policy applied |
| Redrive metadata | Audit who/when/how replayed |

Never store secrets, auth tokens, or unnecessary sensitive data in error messages. Apply access controls, encryption, retention, and auditing to DLQs as operational data stores.

### When to ACK the source?

Never ACK the source before the record has a durable outcome:

- Processing succeeded and output committed per contract; or
- The DLQ envelope was durably persisted.

If writing the DLQ fails, retain/retry the source record per source semantics. ACKing early before a crash causes permanent data loss.

If source and DLQ cannot share a transaction, use idempotent DLQ writes keyed by event ID plus reconciliation to handle crashes occurring after DLQ commit and before source ACK.

## 9. Redrive: replaying records from a DLQ

**Redrive** reintroduces records from a DLQ back into the pipeline once the underlying issue is fixed or a new handling policy is ready.

Before redriving:

1. Classify root cause: payload, schema, business rule, code, or dependency.
2. Identify affected record scope.
3. Fix the cause or deploy a compatible consumer version.
4. Verify schema compatibility and idempotency.
5. Set rate, batch size, and concurrency limits for redrive.
6. Monitor outcomes and cap redrive attempts.

### Redrive is not blind replay

If a record failed due to an old schema, replaying it into the same unchanged consumer will fail again. If the record caused partial side effects before failing, redriving can produce duplicates.

### Redrive pacing

Never dump an entire DLQ back into production at once. Redrive needs:

- Dedicated rate limits.
- Bounded queues and backpressure.
- Capped batch sizes.
- Circuit breakers or pauses if error rates climb.
- Tracking of success rates, retries, and re-DLQ'd items.

Run redrive in small batches—start with a test subset, then scale up once metrics stabilize.

### Preserve identity across redrive

Keep the original event ID so idempotency/deduplication recognizes it as the same event. Attach a redrive attempt ID or replay generation for traceability, but never mutate the business identity.

## 10. Idempotency and side effects on retry

Retries can invoke operations multiple times. If an operation has non-idempotent side effects, a record can be applied twice.

Example:

~~~text
Initial balance: 1,000
Event E: deduct 100

Attempt 1:
  database deducts 100 successfully
  response times out before client receives it

Attempt 2:
  client resends E
  database deducts another 100

Wrong balance: 800 instead of 900
~~~

A timeout does not prove the operation failed; the server may have committed and lost the response.

### Idempotency key

Send a stable event ID or idempotency key to the sink:

~~~text
apply(eventId, command):
  if eventId already committed:
    return stored result
  else:
    apply side effect and persist eventId in the same transaction
~~~

Other techniques:

- Upsert by business key and version.
- Unique constraints blocking duplicate inserts.
- Transactional inbox/outbox.
- Compare-and-set on sequence numbers.
- Persisting processed-event markers alongside state updates.

### Idempotency does not replace ordering

Two distinct events arriving out of order can still corrupt state. When business rules require order, enforce sequence numbers, versions, or partition ordering. Idempotency prevents one event from taking effect twice; it does not sort distinct events.

## 11. Retry storms, circuit breakers, and load shedding

When downstream stalls, retries from many upstreams amplify load. Combine defenses:

- **Exponential backoff + jitter:** spaces out and desynchronizes attempts.
- **Retry budget:** caps aggregate retries.
- **Concurrency limit:** caps simultaneous in-flight requests.
- **Rate limiter:** caps request rate.
- **Circuit breaker:** pauses calls once failure rates cross thresholds, probing in half-open state.
- **Bulkhead:** isolates pools/resources so one failing dependency cannot starve workers.
- **Backpressure:** slows upstream intake when queues or downstream fill up.

~~~mermaid
flowchart TD
    U["Upstream"] --> Q["Bounded queue"]
    Q --> L["Rate / concurrency limiter"]
    L --> CB["Circuit breaker"]
    CB --> D["Dependency"]
    D -->|"transient failure"| R["Retry scheduler"]
    R --> Q
    CB -->|"open"| P["Pause / fail fast"]
    P --> Q
~~~

A circuit breaker does not replace a retry policy. While a breaker is open, avoid spinning up tight short-delay retry timers against the same dependency. Hold work in bounded delayed queues or let sources redeliver under their own semantics.

### Retry vs. redrive

- Retry is automatic re-execution within a single processing lifecycle.
- Redrive is operational replay of records previously moved to a DLQ.

Keep separate budgets, rate limits, and metrics for both so redrives never starve live traffic.

## 12. Java 17: computing exponential backoff with jitter

This example models a pure retry policy: `maxAttempts` includes the initial attempt; base delay doubles per failure up to `maxDelay`; symmetric jitter spreads retry timestamps.

~~~java
import java.time.Duration;
import java.util.Random;

record RetryPolicy(
    int maxAttempts,
    Duration baseDelay,
    Duration maxDelay,
    double jitterRatio
) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }
        if (baseDelay.isNegative() || maxDelay.isNegative()
                || baseDelay.compareTo(maxDelay) > 0) {
            throw new IllegalArgumentException("Invalid delay range");
        }
        if (jitterRatio < 0.0 || jitterRatio > 1.0) {
            throw new IllegalArgumentException("jitterRatio must be in [0, 1]");
        }
    }

    boolean hasAnotherAttempt(int failedAttempt) {
        return failedAttempt < maxAttempts;
    }

    Duration delayAfterFailure(int failedAttempt, Random random) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("failedAttempt must be >= 1");
        }

        long cap = baseDelay.toMillis();
        long max = maxDelay.toMillis();

        for (int i = 1; i < failedAttempt && cap < max; i++) {
            cap = cap > max / 2 ? max : Math.min(max, cap * 2);
        }

        double multiplier =
            1.0 - jitterRatio + (2.0 * jitterRatio * random.nextDouble());
        long jittered = Math.round(cap * multiplier);
        return Duration.ofMillis(Math.min(max, jittered));
    }
}

public class RetryPolicyDemo {
    public static void main(String[] args) {
        RetryPolicy policy = new RetryPolicy(
            5,
            Duration.ofMillis(500),
            Duration.ofSeconds(8),
            0.25
        );

        Random random = new Random(42); // Fixed seed for reproducible output.
        for (int failedAttempt = 1; failedAttempt <= 5; failedAttempt++) {
            if (!policy.hasAnotherAttempt(failedAttempt)) {
                System.out.println("Attempts exhausted");
                break;
            }
            Duration delay = policy.delayAfterFailure(failedAttempt, random);
            System.out.printf(
                "Failure %d -> wait %d ms before next attempt%n",
                failedAttempt, delay.toMillis()
            );
        }
    }
}
~~~

Key takeaways:

- Attempt 1 runs with zero initial delay.
- After attempt 1 fails, the policy computes the delay before attempt 2.
- With `maxAttempts=5`, failing attempt 5 ends retries.
- Jitter varies actual timings; the fixed seed only makes the demo repeatable.
- This pure policy omits schedulers, deadlines, retry budgets, and DLQs; workers/orchestrators coordinate those bounds.

### Pseudocode for retries in a dataflow worker

~~~text
onRecord(record):
  attempt = 1

  while attempt <= maxAttempts and before(deadline):
    result = invoke(record)

    if result.success:
      commitOutput()
      acknowledgeSource()
      return

    failure = classify(result.error)

    if failure is permanent:
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    if attempt == maxAttempts or retryBudgetExhausted():
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    delay = backoffWithJitter(attempt)
    if now + delay >= deadline:
      persistToDLQ(record, failure, attempt)
      acknowledgeSourceOnlyAfterDLQCommit()
      return

    scheduleRetry(record, attempt + 1, delay)
    return
~~~

Notice that retrying is scheduled asynchronously; the worker does not need to block a thread sleeping across the delay. ACKs happen strictly after output commit or DLQ commit per contract.

## 13. Observing and operating retries/DLQs

Metrics to track:

| Metric | Meaning |
|---|---|
| `retry_attempts_total` | Total additional attempts |
| `retry_success_total` | Records succeeding after retry |
| `retry_exhausted_total` | Records exhausting attempts or deadline |
| `retry_delay_seconds` | Wait time distribution |
| `retry_queue_depth` | Records waiting to retry |
| `retry_queue_oldest_age` | Age of oldest queued retry |
| `retry_budget_remaining` | Remaining retry budget |
| `dependency_error_rate` | Dependency failure rate |
| `circuit_breaker_state` | Closed/open/half-open |
| `dlq_records_total` | Records routed to DLQ |
| `dlq_oldest_age` | Age of oldest record in DLQ |
| `redrive_success_total` | Redriven records succeeding |
| `redrive_failure_total` | Redriven records failing again |

### Alert on trends and data age

- Retry rate spiking above baseline.
- Retry queue climbing steadily or hitting capacity.
- Oldest pending age exceeding SLA.
- Sudden DLQ spikes by pipeline, operator, or error class.
- A dependency stuck circuit-open.
- Redrives re-emitting DLQs with the same error fingerprint.

Do not alert blindly on total DLQ count; some pipelines have expected business rejections. Separate normal rejections from anomalous poison records or system faults.

### Error fingerprint

Group failures by:

- Operator/stage.
- Error class/code.
- Schema version.
- Dependency/endpoint.
- Sanitized message template.

Avoid putting raw exception messages or event IDs into metric labels due to high cardinality and sensitive data exposure. Keep full payloads and stack traces inside access-controlled logs or error stores.

## 14. Testing retries and recovery

### Test cases

1. Operation succeeds on first attempt: no retry scheduled.
2. Transient failure then success: retries follow calculated delay.
3. Permanent failure: no retry, routed directly to DLQ.
4. Fails through `maxAttempts`: DLQ or fail per policy.
5. Deadline expires before next retry is due: no new attempt scheduled.
6. Retry budget exhausted while record still has attempts: stops per budget.
7. `Retry-After` exceeds max delay/deadline: configured limits prevail.
8. DLQ write fails: source is not ACKed.
9. DLQ write succeeds but source ACK fails: retry avoids uncontrolled duplicate DLQ entries.
10. Side effect committed but response timed out: idempotency prevents double application.
11. Retry queue full: backpressure or overflow policy activates.
12. Redrive reuses original event ID: deduplication and tracing hold.

### Invariants

- Attempt count never exceeds `maxAttempts`.
- No new attempt begins past deadline.
- Delay never exceeds `maxDelay` after jitter/cap.
- Retry budget never goes negative or gets overspent.
- Permanent failures never retry infinitely.
- Source ACKs happen strictly after durable output or DLQ commit.
- Same event ID never applies duplicate side effects outside contract.
- Retry queues enforce count/byte bounds.
- DLQ envelopes carry enough metadata for investigation and redrive.
- Redrives enforce rate limits and honor required ordering.

## 15. Common design pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Retrying every exception | Data errors loop endlessly | Classify transient vs. permanent |
| Immediate retries | Retry storms | Exponential backoff and jitter |
| Missing max attempts | One record pins workers forever | Max attempts and deadlines |
| Capping only per record | System-wide retries still overwhelm | Worker/service retry budgets |
| Sleeping on worker threads | Exhausts worker pool | Delayed queues/schedulers |
| Unbounded retry queues | Memory grows without bound | Bounded queues and backpressure |
| Sending every timeout straight to DLQ | Loses automatic infrastructure recovery | Budgeted transient retries |
| Dropping payloads or error metadata | Impossible to debug or redrive | Complete DLQ envelopes |
| ACKing before DLQ commit | Records can be lost | ACK only after durable handoff |
| Redriving everything at once | Triggers secondary overload | Rate limits and small batches |
| Retrying non-idempotent side effects | Duplicate payments/updates | Idempotency keys and transactions |
| Ignoring ordering | Corrupted downstream state | Sequence numbers and partition policies |

## 16. Practice exercises

### Exercise 1 — Computing exponential backoff

A worker uses an initial delay of 250 ms, multiplier 2, and max delay 4 seconds. Compute the base delays across five failures. With a 20% symmetric jitter ratio, what delay range applies before capping?

**Hint:** Base delays are 250 ms, 500 ms, 1 s, 2 s, 4 s. At the 4 s cap, 20% symmetric jitter yields 3.2–4.8 s pre-cap; final delay never exceeds 4 s.

### Exercise 2 — Max attempts and deadline

Policy allows 4 attempts including the initial try, with 3 seconds left on the deadline. After attempt 2, planned delay is 2 seconds and the next attempt's timeout is 2 seconds. Should attempt 3 be scheduled? Explain using end-to-end deadlines.

### Exercise 3 — Error classification

Classify: HTTP 503, HTTP 429 with `Retry-After`, JSON missing a required field, database connection reset, expired credentials, and `NullPointerException`. State which retry, which need config fixes, and which go to DLQ.

### Exercise 4 — Poison records vs. dependency outage

10,000 records in a partition fail together because the database is unavailable. How do you distinguish an outage from individual poison records? Why shouldn't all 10,000 go straight to the DLQ?

### Exercise 5 — ACK and DLQ

A worker writes the DLQ successfully but crashes before ACKing the source. On restart, the record is redelivered. Design DLQ keys/idempotency to prevent duplicates without losing records.

### Exercise 6 — Retry storm

1,000 workers call an API simultaneously and time out. Propose a combination of backoff, jitter, retry budget, rate limiter, circuit breaker, and concurrency limit to shed load.

### Exercise 7 — Redrive

A DLQ holds 2 million records from an old schema version. Once consumers support the new schema, design a batched redrive preserving event identity, controlling rate, and tracking re-failures.

### Pre-implementation retry checklist

- Are errors classified as transient, throttling, permanent, or unknown?
- Does `maxAttempts` include the initial attempt and match across layers?
- Does backoff define initial delay, multiplier, and max delay?
- Is jitter applied to avoid synchronized retries?
- Are `Retry-After` headers and end-to-end deadlines honored?
- Are retry budgets capped per record and at system scope?
- Do retry queues enforce bounded capacity and backpressure?
- Are poison records routed to DLQ under clear policies?
- Do DLQ records include payload/reference, event ID, source position, schema, and error metadata?
- Are source ACKs deferred until output commit or durable DLQ handoff?
- Do side effects carry idempotency keys and ordering/versions where required?
- Does redrive enforce rate limits, auditing, dedup, and redrive limits?
- Do metrics/alerts monitor retry rates, queue age, exhausted attempts, and DLQ growth?

Safe retries combine error classification, exponential backoff with jitter, max attempts, deadlines, and retry budgets. Unrecoverable data errors belong in a DLQ with rich metadata for investigation and redrive; infrastructure errors stay in backpressure-aware recovery paths so they do not amplify load. When source ACKs, output commits, idempotency, and ordering are designed together, retries let dataflows recover without losing or duplicating record effects.
