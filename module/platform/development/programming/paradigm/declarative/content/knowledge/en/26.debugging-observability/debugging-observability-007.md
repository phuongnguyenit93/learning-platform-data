# Tracking Side Effects, Data Queries, and Retry Counts

A declarative specification can look remarkably brief: filter paid orders, sum totals per customer, or instruct a controller to reconcile replicas to three. Yet at runtime, the engine may issue multiple queries, call external services, write events, open transactions, and retry operations after transient errors. Observing only the final output hides how much work the system performed, which actions committed, which operations repeated, and why queries ran slowly.

Tracking side effects, data queries, and retries requires an end-to-end view from specification to runtime. Traces show which components a logical operation traversed; logs record events and investigative context; metrics expose trends and load; audit logs capture business-meaningful actions. Query telemetry explains what the database did, while retry telemetry separates one logical operation from multiple physical attempts.

Crucially, you must distinguish **a business request**, **an execution**, **a retry attempt**, and **a confirmed side effect**. A payment capture may be a single logical operation yet generate three network attempts; the first two may time out after the provider already processed them; the third may receive the stored result via an idempotency key. Counting only HTTP requests or inspecting only final state easily leads to wrong conclusions about how many times a payment executed.

## 1. Why Does a Declarative System Need Observability?

In declarative programming, the author states desired conditions or results while the engine decides how to carry them out. This creates a gap between source code and physical work:

- A short SQL query can produce a plan with scans, joins, sorts, and aggregates.
- A query builder can trigger numerous queries via lazy loading or N+1 patterns.
- A single rule can trigger actions across multiple event consumers.
- A reactive pipeline can re-run upon every new subscription.
- A controller can reconcile the same desired state repeatedly.
- An operation can be retried across HTTP clients, service clients, and message consumers.

Consequently, reading source code or DSL specs is not enough to understand runtime behavior. You must observe execution plans, queries, transactions, events, side effects, and retry attempts within one unified context.

## 2. Distinguishing Logical Operations, Attempts, and Side Effects

Three conceptual units must remain separate:

- **Logical operation:** the business request the caller intends to complete, such as ConfirmOrder or CapturePayment.
- **Attempt:** a single trial to execute all or part of the operation, which may fail and be retried.
- **Side effect:** an externally observable state change, such as writing a database record, publishing an event, sending an email, or capturing funds.

One logical operation can span multiple attempts. One attempt can call multiple dependencies and trigger multiple side effects. One side effect may be attempted several times yet commit only once with proper idempotency and deduplication.

~~~text
Logical operation: CapturePayment
             |
             +---- Attempt 1 ----> timeout (outcome unknown)
             |
             +---- Attempt 2 ----> provider returns stored result
             |
             +---- Final outcome -> captured

Idempotency key: same for all attempts of this logical operation
~~~

When designing telemetry, never lump all three into a single counter. Measure logical operations, attempts, side effects attempted, side effects committed, and duplicate requests suppressed separately.

## 3. Building Traces Across an Entire Operation

Distributed traces link spans into a tree of work. A trace can represent:

~~~text
HTTP request
  |
  +-- application.confirm-order
        |
        +-- dsl.compile
        |
        +-- dsl.evaluate
        |
        +-- db.query-orders
        |
        +-- db.update-order
        |
        +-- outbox.insert-event
        |
        +-- transaction.commit
              |
              +-- message.publish
                    |
                    +-- notification.send
~~~

Each span should represent a meaningful unit of work: start/end timestamps, outcome, dependency, errors, and safe diagnostic attributes. Parent spans model logical operations; child spans model queries, RPCs, transactions, or side effects.

Do not create spans for every line of code. Overly granular traces inflate overhead and obscure the main flow. Choose boundaries around work with meaningful latency, failures, resource consumption, or side effects.

## 4. Propagating Trace Context Across Boundaries

Traces are only useful if context travels with work across:

- HTTP/gRPC requests.
- Message broker headers.
- Async executors or task queues.
- Reactive subscriptions.
- Database instrumentation.
- Scheduled jobs and controller reconciliations.
- Outbox publishers and downstream consumers.

Example:

~~~text
API request
  trace_id = T1
      |
      v
Application service
      |
      +--> Database query (T1)
      |
      +--> Outbox event (trace context stored)
                 |
                 v
           Message broker
                 |
                 v
           Consumer span (linked to T1)
~~~

When async work runs long or a consumer executes after the initial request completes, use span links instead of pretending everything belongs to one synchronous call stack. Distinguish parent-child relationships from causal links across messages or batches.

Never generate a brand-new trace ID at every layer and lose connection to the originating operation. Likewise, do not blindly trust trace context from untrusted external callers if it could spoof identity or abuse sampling/telemetry; validate and enforce policies at boundaries.

## 5. Trace ID, Operation ID, Event ID, and Idempotency Key Differ

Each identifier serves a distinct purpose:

| Identifier | Purpose |
|---|---|
| Trace ID | Groups spans belonging to a single distributed trace |
| Span ID | Identifies a single unit of work within a trace |
| Operation ID | Identifies one logical business operation |
| Attempt number/ID | Distinguishes retry attempts of an operation |
| Event ID | Identifies an event for deduplication or auditing |
| Idempotency key | Ensures the same logical command does not duplicate side effects |
| Entity ID | Identifies a business order, customer, or resource |

Do not use trace ID as an idempotency key. One logical operation can be retried across multiple traces—for instance, when a caller retries after losing a response. Idempotency keys must stay stable per operation; trace IDs support investigating a single execution flow.

## 6. Observing Side Effects by Lifecycle

A side effect should have observable lifecycle states:

~~~text
created
  |
  v
attempted
  |
  +----> rejected
  |
  +----> outcome unknown
  |
  v
accepted
  |
  v
committed / confirmed
~~~

Not every system tracks all of these states, yet you must distinguish at least:

- Attempted invocation.
- Accepted by dependency.
- Committed in local transaction.
- Confirmed completed in external system.
- Outcome unknown due to timeout or lost connection.

For example, HTTP 200 from an API may confirm the provider accepted the request, without guaranteeing that downstream settlement completed. Telemetry must reflect states accurately according to the dependency's contract.

## 7. Separating Pure Computation from Effect Boundaries

Predicates, mappers, projections, and derived values should be pure whenever possible. If a function both evaluates a condition and sends an email, an optimizer or runtime may invoke that function multiple times while re-evaluating expressions.

A more observable flow:

1. Read inputs and evaluate pure specifications.
2. Produce a structured decision or command.
3. Execute side effects at the application/effect boundary.
4. Record results, events, or outbox entries.
5. Emit telemetry on attempts and outcomes.

~~~text
Input data
   |
   v
Pure specification evaluation
   |
   v
Decision / command
   |
   v
Effect boundary
   |
   +--> database mutation
   +--> external API
   +--> event publication
   |
   v
Outcome + audit + telemetry
~~~

When an engine can reorder, cache, or re-evaluate expressions, placing side effects inside predicates makes execution counts unpredictable. Separating effects lets telemetry accurately record when an action was requested and when it was actually confirmed.

## 8. Audit Logs Differ from Application Logs

Application logs help engineers diagnose technical behavior. Audit logs record business- or security-significant actions:

- Who requested the change?
- Which resource was affected?
- What were the before and after states?
- Which rule/policy version authorized the action?
- Was the action accepted or rejected?
- Which timestamp and correlation/operation ID apply?

Audit records must be durable with explicit access controls and retention policies. Never rely on sampled or rotated debug logs to satisfy audit requirements.

Conversely, do not turn audit logs into a dumping ground for every query or payload. Record only the fields needed for auditing; avoid storing secrets, payment details, or excessive personal data.

## 9. Tracking Data Queries: Specifications Hide Physical Cost

A declarative query can look simple:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Yet runtime may:

- Scan the entire table or use an index.
- Read many rows before filtering.
- Join with other tables.
- Sort or aggregate in memory/disk.
- Wait on locks or connections.
- Spill temporary data to disk.
- Return few rows while reading huge source volumes.

Query observability must capture duration, data volume, plans, and waits. Measuring only end-to-end latency hides whether the bottleneck sits in the application, pool, network, or database.

## 10. Query Fingerprints and Normalized SQL

To group structurally identical queries, generate a query fingerprint from normalized SQL:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND customer_id = ?;
~~~

Literals are replaced with placeholders so queries of the same shape share a fingerprint. Telemetry can group by:

- Fingerprint/hash.
- Database system and operation.
- Logical table/collection if permitted.
- Application component.
- Duration, row counts, and error category.

Never use raw SQL containing literals as metric labels or default logs. Literals may contain emails, names, tokens, or sensitive values while exploding cardinality.

Fingerprints can collide if short hashes or overly aggressive normalization are used. When deeper investigation is needed, store sanitized SQL templates in access-controlled storage; do not treat fingerprints as sole proof of the exact statement.

## 11. Essential Database Query Metrics

Useful metrics:

| Metric | Meaning |
|---|---|
| Query count | Invocation count per query fingerprint |
| Query duration | Execution elapsed time |
| Rows returned | Number of rows returned |
| Rows affected | Number of rows modified |
| Rows scanned/read | Volume of rows read by the database if measurable |
| Connection acquire time | Time waiting for a connection |
| Lock wait time | Time waiting on locks |
| Transaction duration | Transaction lifetime |
| Timeout/error count | Failed queries |
| Retry count | Query/transaction retries |
| Pool utilization | Connection pool usage ratio |

Not every database exposes every metric with identical definitions. Document measurement sources and units. rows returned does not equal rows scanned; client-side duration can include network and pool waits, whereas server execution time measures only database work.

## 12. Distinguishing Application Latency from Database Execution Time

A request can take 800 ms even when the database query runs in 80 ms:

~~~text
Total request: 800 ms
  connection pool wait: 300 ms
  network/driver overhead: 40 ms
  database execution: 80 ms
  object mapping: 120 ms
  application logic: 160 ms
  response serialization: 100 ms
~~~

Checking only slow query logs misses the 300 ms connection wait plus mapping and serialization. Traces should isolate connection acquisition, database calls, and result processing when significant.

Measuring across layers directs optimization accurately. Adding indexes will not cure pool exhaustion; enlarging the connection pool can overload a CPU-bound database.

## 13. N+1 Queries and Query Counts

A query fetching 100 orders followed by lazy-loading each order's customer produces:

~~~text
1 query: load 100 orders
100 queries: load customer for each order
Total: 101 queries
~~~

Each individual query may run fast, yet total latency and database load are substantial. Track query count per logical operation rather than watching slow single queries alone.

Warning signs:

- The same query fingerprint repeats heavily inside one trace.
- Query count scales linearly with returned entities.
- Many small round trips appear inside one service span.
- Queries per request exceed expected budgets.

Fixes include proper joins/fetches, batch loading, narrow projections, or DataLoader-style batching. Check row duplication, pagination, and memory impact before applying fetch joins.

## 14. Query Plans and EXPLAIN

Execution plans reveal how the database intends or chose to run a query:

- Table/index scans.
- Join algorithms.
- Sorts/aggregates.
- Estimated vs. actual rows.
- Filter selectivity.
- Buffer/cache hits.
- Spills or temporary work.

EXPLAIN typically gives the estimated plan; EXPLAIN ANALYZE on many databases executes the statement to measure actual rows and timing. Never run ANALYZE casually on write statements or in production: statements can mutate data, fire triggers, or invoke side effects. Transaction rollback does not necessarily reverse external side effects triggered by functions or triggers.

Capture plans in safe environments or via database-provided non-invasive observability features. Record database version, statistics freshness, and parameter shapes since plans depend on data and configuration.

## 15. Tracking Parameters Without Exposing Data

To debug queries, you sometimes need parameter types and shapes. You can record:

- Parameter position/name.
- Data type.
- Null/non-null status.
- Length buckets or numeric range buckets if safe.
- Redacted or synthetic values.

Avoid logging raw parameter values by default. Emails, access tokens, addresses, or payment references frequently appear in WHERE clauses. If value sampling is required for debugging, enforce explicit policies, access controls, retention limits, and redaction.

## 16. Transactions and Query Telemetry

One transaction can contain multiple queries and local side effects:

~~~text
transaction.begin
  SELECT order
  UPDATE order
  INSERT outbox_event
transaction.commit
~~~

Measure:

- Transaction duration.
- Query count inside the transaction.
- Commits/rollbacks.
- Deadlocks/serialization failures.
- Lock waits and connection hold time.
- Rows modified.

Long transactions hold locks and connections excessively. Tie query telemetry to transaction/operation IDs to see which query prolonged the transaction.

Never log transaction commit as a confirmed side effect before commit succeeds. If the connection drops right at commit, the outcome may be unknown; verify status or rely on operation keys to avoid duplicate mutations.

## 17. Tracking Retries: Count Both Logical Operations and Attempts

A retry policy should emit:

- Logical operation ID.
- Attempt number (typically starting at 1).
- Maximum attempts.
- Retry reason/category.
- Delay before next attempt.
- Remaining deadline.
- Attempt outcome: success, failure, timeout, cancelled, or unknown.
- Final outcome of the logical operation.

Example:

~~~text
operation_id = OP-42
attempt 1 -> connection reset -> retry
attempt 2 -> timeout -> retry
attempt 3 -> success
final outcome -> completed
~~~

Metrics should separate operation_started, attempt_started, attempt_failed, retry_scheduled, attempt_succeeded, and operation_completed. Counting only successful requests masks high retry rates.

## 18. Retries Are Not New Business Invocations

A retry is another execution attempt of the same logical operation when continuing the same intent. Therefore:

- Keep the operation ID stable across attempts.
- Keep the idempotency key stable for the same command.
- Assign a fresh attempt ID/number per invocation.
- Do not emit new business events merely for transport retries.
- Record the final outcome of the logical operation clearly.

If a user deliberately initiates a new transaction, that is a new logical operation requiring a new key. Never reuse an idempotency key across two independent business actions.

## 19. Retryable vs. Non-Retryable Errors

| Error | Typical Policy |
|---|---|
| Connection reset before sending request | Safe to retry |
| HTTP 429 / rate limit | Retry per Retry-After or policy |
| Transient HTTP 503 | Retry with backoff |
| Database deadlock | Retry entire transaction |
| Serialization failure | Retry entire transaction within limits |
| Validation error | Do not retry |
| Authorization denied | Do not retry |
| SQL syntax/type error | Do not retry |
| Resource budget exceeded | Usually do not retry immediately |
| Timeout after sending command | Outcome may be unknown; requires idempotency/reconciliation |

Do not classify solely by broad exception classes like IOException. Determine whether the request was transmitted, whether the dependency may have processed it, and whether the operation is idempotent.

## 20. Exponential Backoff, Jitter, and Deadlines

Immediate continuous retries can overload an already degraded dependency. Exponential backoff increases wait intervals between attempts:

~~~text
delay(n) = min(maxDelay, baseDelay * 2^(n - 1))
~~~

Jitter adds randomness so clients do not retry in lockstep:

~~~text
actualDelay = random(0, delay(n))
~~~

This represents one full-jitter variant; systems may adopt other policies. Enforce caps on max attempts, max delay, and overall deadline. If 100 ms remain in the deadline while backoff schedules 2 seconds, do not schedule a futile attempt.

Telemetry should capture chosen delays and actual wait times. Never put random delay values into metric labels; use histograms or sampled logs.

## 21. Nested Retries Can Amplify Request Counts

Suppose an HTTP client retries up to 3 times, service B retries database calls 3 times, and a message consumer retries messages 3 times. When each layer repeats all downstream work, a single logical operation can trigger up to 27 deep-layer calls in the worst case.

~~~text
Consumer: 3 attempts
  Service: 3 attempts per consumer attempt
    Database: 3 attempts per service attempt

Worst-case downstream calls = 3 x 3 x 3 = 27
~~~

Define retry ownership per error type. Often only one layer should own retries while lower layers surface clearly classified failures. If multiple layers must retry, propagate shared deadlines and retry budgets to curb amplification.

## 22. Database Retries Must Respect Transaction Boundaries

For deadlocks or serialization failures, you generally must retry the entire transaction because prior reads may no longer be valid:

~~~text
begin transaction
  read account balance
  validate transfer
  debit source
  credit destination
commit
~~~

If a transaction fails serialization, do not retry only the final UPDATE statement. Re-run the read/check/write logic inside a fresh transaction to uphold invariants.

Never place external API calls or email sends mid-transaction and then retry the entire transaction, or external side effects will repeat. Writing an outbox row inside the transaction and publishing post-commit cleanly separates the boundary.

## 23. Idempotency Keys Protect Side Effects When Outcomes Are Unknown

A timeout does not prove the provider never processed the command. A payment capture request might succeed at the provider while the response gets lost.

Idempotency keys let providers recognize re-transmissions of the same logical command:

~~~text
CapturePayment
  operation_id = OP-42
  idempotency_key = PAY-ORDER-9001

Attempt 1 -> provider captures -> response lost
Attempt 2 -> same key -> provider returns stored result
~~~

Keys must be stable, properly scoped per merchant/resource, and retained long enough for retry/reconciliation windows. Submitting the same key with a different payload must be rejected or handled per contract; never silently return a cached result for a different command.

## 24. Outbox/Inbox and Tracking Event Publication

A transactional outbox writes business mutations and events to publish within the same database transaction:

~~~text
Database transaction
  UPDATE orders
  INSERT outbox(event_id, payload, status)
COMMIT
      |
      v
Outbox publisher
      |
      v
Message broker
      |
      v
Consumer inbox/deduplication
~~~

A publisher may send an event more than once if it crashes after publishing but before marking the outbox row sent. Consumers use event IDs and an inbox to deduplicate side effects.

Telemetry should measure:

- Outbox pending count and oldest age.
- Publish attempts and publish latency.
- Broker acknowledgements.
- Consumer delivery counts.
- Duplicate events suppressed.
- Inbox processing status.
- Dead-letter counts.

Never equate inserting an outbox row with delivering the event. They are distinct lifecycle milestones.

## 25. Reactive Resubscription Can Re-Run Side Effects

In reactive pipelines, retry operators typically resubscribe upstream. If upstream contains side effects, those side effects may execute again:

~~~java
Mono<Receipt> flow =
    createPaymentRequest()
        .flatMap(paymentClient::capture)
        .retryWhen(retryPolicy);
~~~

This illustrates a Reactor-style API. On retry, the upstream publisher may be resubscribed and paymentClient.capture invoked again. Ensure commands carry the same idempotency key or isolate side effects outside replayable segments.

Never assume a pipeline executes once merely because source code writes it once. Subscription counts and retry/resubscriptions are lifecycle events to monitor.

## 26. Recording Query Counts per Logical Operation

One request can trigger many queries. Recording query counts per trace/operation helps uncover:

- N+1 loading.
- Redundant queries.
- Unexpected ORM flushes.
- Query/transaction retries.
- Lazy loads occurring after service logic seemingly finished.

You can set budgets like "at most 5 queries for this use case" in tests or dashboards, though avoid enforcing one rigid number across all datasets. Read query counts alongside query fingerprints, row counts, and latency.

A single multi-join query may outperform 50 small queries, or conversely trigger row explosions and heavy memory usage. Never optimize purely on query count alone.

## 27. Slow Queries, Query Plans, and Wait Events

When a query slows down, investigate in order:

1. Does client latency include pool wait or network overhead?
2. What is the actual database execution time?
3. Did the query fingerprint's latency or call count increase?
4. Did the plan change after a deploy, statistics update, or schema change?
5. Do estimated rows diverge sharply from actual rows?
6. Are there lock waits, I/O waits, CPU saturation, or temp spills?
7. Does the query return few rows while scanning many rows?

Not every slow query needs an index. Bottlenecks can be locks, parameter-sensitive plans, stale statistics, pool exhaustion, or application-side mapping.

## 28. Structured Logging for Queries and Retries

A log event should be a structured record with stable fields:

~~~json
{
  "event": "dependency.attempt.failed",
  "operation_id": "OP-42",
  "attempt": 2,
  "dependency": "payment-provider",
  "error_category": "timeout",
  "retry_scheduled": true,
  "delay_ms": 400,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is an illustrative example. Never log raw payment payloads or secrets. Use stable enums/categories rather than parsing free-text messages in dashboards.

Query logs can include fingerprints, duration, rows, database system, operation, and transaction ID. Redact parameter values; if logging SQL templates, sanitize literals and enforce access controls.

## 29. Metrics: Measuring Counts, Latency, and Success Rates

Metrics can be organized by category:

| Category | Suggested Metrics |
|---|---|
| Logical operation | started, completed, failed, duration |
| Retry | attempts, retries, exhausted, delay |
| Side effect | attempted, accepted, committed, duplicate-suppressed |
| Query | count, duration, rows returned/affected, timeouts |
| Transaction | commit, rollback, deadlock, duration |
| Outbox/inbox | pending, oldest age, publish attempts, duplicates |
| Resource | pool wait, active connections, queue depth |

Use counters for event totals, histograms for latencies/sizes/delays, and gauges for point-in-time states like queue depth. Retry ratios can be computed from attempt counts and logical operation counts, provided the denominator is clearly defined.

Never put operation ID, trace ID, user ID, order ID, or raw queries into metric labels. Those carry high cardinality; rely on traces and logs to inspect individual operations.

## 30. Tracking Retry Rates and Retry Amplification

A dashboard should show:

- Logical operations per second.
- Attempts per operation (histogram).
- Retry rate by dependency and error category.
- Retry exhaustion counts.
- Time spent waiting between attempts.
- Downstream request amplification.
- Success-after-retry ratio.
- Unknown outcome count.

Rising retry rates often signal dependency degradation well before final error rates spike. If every retry succeeds on the third attempt, users may not see errors yet, while latency and system cost silently climb.

Alerts should trigger on rates, sustained duration, and impact rather than a single isolated retry. A high retry rate on a critical dependency warrants alerting even when final success rates stay high.

## 31. Correlating Queries, Side Effects, and Retries

When investigating an order, you should be able to reconstruct:

~~~text
operation_id = OP-42
  trace_id = T1
    db.select-order
    db.update-order
    transaction.commit
    outbox.insert
  event_id = E9
    publish attempt 1 -> timeout
    publish attempt 2 -> acknowledged
  consumer operation
    inbox duplicate check
    notification attempt 1 -> success
~~~

Operation IDs tie logical executions together; trace IDs tie one execution flow; event IDs tie publication and delivery; attempt numbers distinguish retries. One operation may span multiple traces when replayed or processed asynchronously, so avoid relying on a single ID for everything.

## 32. OpenTelemetry and Semantic Attributes

OpenTelemetry supplies APIs and conventions for traces, metrics, and logs. When instrumenting:

- Pick appropriate span kinds: server, client, producer, consumer, or internal.
- Attach service name/version and dependency attributes.
- Record error categories, statuses, and exceptions safely.
- Propagate context across supported protocols.
- Follow the semantic conventions of the adopted version.
- Avoid putting personal data or high-cardinality IDs into metric labels.

Attribute names for databases, messaging, and RPCs can evolve across semantic convention versions. Pin convention versions in instrumentation and upgrade deliberately instead of inventing ad-hoc variations.

## 33. Java Example Creating Spans for a Logical Operation and Attempt

The example below illustrates the OpenTelemetry Java API. paymentClient, operationId, attemptNumber, and capture belong to the application:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Span operation = tracer.spanBuilder("payment.capture")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope ignored = operation.makeCurrent()) {
    operation.setAttribute("operation.id", operationId);

    Span attempt = tracer.spanBuilder("payment.provider.attempt")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    try (Scope attemptScope = attempt.makeCurrent()) {
        attempt.setAttribute("retry.attempt", attemptNumber);
        paymentClient.capture(command);
    } catch (RuntimeException error) {
        attempt.recordException(error);
        attempt.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        attempt.end();
    }
} catch (RuntimeException error) {
    operation.recordException(error);
    operation.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    operation.end();
}
~~~

In production implementations, create each attempt span inside the retry loop with its own attempt number, while the logical operation span wraps the entire retry loop. Choose span names and attributes matching semantic conventions, and keep sensitive payloads out of spans.

## 34. Example Retry with Telemetry and Idempotency

Pseudocode:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    recordAttemptStarted(operationId, attempt);

    try {
        Receipt receipt = provider.capture(
            command,
            idempotencyKey
        );
        recordAttemptSucceeded(operationId, attempt);
        recordOperationCompleted(operationId);
        return receipt;
    } catch (TransientFailure error) {
        recordAttemptFailed(operationId, attempt, category(error));

        if (attempt == maxAttempts || deadlineExpired()) {
            recordOperationFailed(operationId);
            throw error;
        }

        sleep(backoffWithJitter(attempt));
    }
}
~~~

This is pseudocode, not a complete retry library. In production code, never use thread-blocking sleep inside reactive/non-blocking flows; use an appropriate scheduler and check cancellation and deadlines before and after delays. The idempotency key must be created once per logical operation and kept identical across every attempt.

## 35. Sampling and Telemetry Costs

Full tracing for every request consumes storage and CPU. Sampling keeps costs bounded:

- Head sampling decides upfront whether to retain a trace per sampling policy.
- Tail sampling decides after observing the trace, retaining failing or high-latency traces.
- Error/slow traces can be retained preferentially.
- Metrics are usually collected at full fidelity compared to detailed traces.

Never sample only successes and drop errors; nor should you dump full payloads to compensate for missing spans. Ensure trace context still propagates downstream even when certain spans are not exported.

Sampling does not replace auditing. Critical audit events must be persisted per business and security requirements independent of trace sampling.

## 36. Cardinality and Data Protection

These fields are generally unsuitable as metric labels:

- Trace IDs, span IDs.
- User/customer/order IDs.
- Raw SQL or query parameters.
- URLs with dynamic path IDs.
- Arbitrary exception messages.
- Idempotency keys.

They can appear in access-controlled traces/logs when necessary, subject to redaction, retention, and access policies. Metrics should stick to low-cardinality dimensions like service, operation name, dependency, status category, and error type.

Telemetry itself is sensitive data. You must:

- Encrypt in transit and at rest where appropriate.
- Restrict read permissions on traces/logs/audits.
- Redact secrets and personal data.
- Cap retention according to purpose.
- Avoid logging request bodies by default.
- Secure telemetry exporters and receiving endpoints.

## 37. Debugging a Slow Operation or Duplicate Side Effect

An investigation workflow:

1. Locate the operation ID or trace ID.
2. Determine whether the logical operation completed, failed, or has an unknown outcome.
3. Count attempts and classify each attempt's error.
4. Verify whether the same idempotency key traveled across retries.
5. Inspect database spans: query counts, fingerprints, duration, pool waits, and rows.
6. Check transaction commits/rollbacks.
7. Trace outbox publishing, broker acknowledgements, and consumer deliveries.
8. Check event ID/inbox deduplication.
9. Compare attempted side effects against committed/confirmed side effects.
10. Reconcile audit records and final business state.

If two emails were sent, determine whether both sends share one operation ID, one event ID, or belong to two separate logical operations. Checking only the email provider's log cannot tell retries, duplicate events, and duplicate user commands apart.

## 38. Alerting Should Focus on Symptoms and Saturation

Signals worth monitoring:

- Query latency climbing alongside pool wait time.
- Unusual spikes in query count per request.
- Rising retry rates or attempts per operation.
- Retry budget exhaustion.
- Rising unknown side-effect outcomes.
- Growing outbox oldest age or pending counts.
- Sudden spikes in duplicate suppression.
- Rising transaction rollbacks/deadlocks.
- Growing consumer lag and queue depth.
- Rising error rates and p95/p99 latency.

Alerts should tie to impact: failing requests, slower completion, stale projections, or saturated dependencies. Avoid alerting on an isolated metric without baseline thresholds and clear remediation steps.

## 39. Testing Observability

Telemetry requires testing too:

- A logical operation emits the right trace/span hierarchy.
- Trace context propagates across async and messaging boundaries.
- Each attempt carries an attempt number and error category.
- Retries preserve the idempotency key.
- Query spans carry fingerprints and durations.
- Sensitive parameters are redacted.
- Transaction rollbacks are never recorded as commits.
- Outbox inserts are distinct from broker deliveries.
- Duplicate events are detected.
- Side-effect success, unknown, and failure states are distinguished.
- Cancellation closes spans and releases resources.
- Sampling never drops audit records.

Use in-memory or test exporters to assert spans and attributes, fake clocks for backoff, and fault injection to trigger timeouts and retries. Do not merely assert that "a log exists"; assert the exact contents, relationships, and states conveyed.

## 40. Testing Retries and Failure Boundaries

Critical scenarios:

| Scenario | Assertion |
|---|---|
| Error before sending request | Attempt fails; retries per policy |
| Timeout after provider receives command | Outcome unknown; retry uses identical key |
| Provider succeeds, response lost | Retry creates no second side effect |
| Max attempts exhausted | Operation clearly marked failed/exhausted |
| Deadline expires during backoff | No fresh attempt starts |
| Caller cancels | Cancellable work halts; no false success reported |
| Database deadlock | Transaction retried at proper boundary |
| Crash right after outbox publish | Event may resend; consumer deduplicates |
| Duplicate message | Handler is idempotent and records duplicate |
| Multi-layer nested retries | Total downstream attempts stay within budget |

Place fault injection right before and after commits, external calls, and acknowledgements. Those boundaries are where unknown outcomes and duplicate side effects typically appear.

## 41. Common Design Mistakes

- Logging only the final result without logging attempts.
- Reusing one ID for trace, operation, event, and idempotency.
- Counting retried requests as brand-new logical operations.
- Placing side effects inside predicates or replayable reactive pipelines.
- Retrying ambiguous timeouts without idempotency.
- Retrying transactions that issued external side effects mid-flight.
- Dropping trace context across messaging or async boundaries.
- Logging raw SQL parameters or sensitive payloads.
- Using trace IDs or entity IDs as metric labels.
- Measuring only query duration while ignoring pool wait and query counts.
- Running EXPLAIN ANALYZE on mutating statements without evaluating side effects.
- Treating outbox insertion as broker delivery.
- Treating HTTP acknowledgement as business completion.
- Failing to separate partial success, unknown outcomes, and failures.
- Retrying at multiple layers without a shared retry budget.
- Sampling traces and treating traces as audit logs.

## 42. Checklist for Tracking Side Effects, Queries, and Retries

Before shipping a use case to production, verify:

1. Does each logical operation have a stable ID linking all attempts?
2. Do traces/spans traverse databases, async tasks, brokers, and consumers?
3. Do side effects explicitly distinguish attempted, accepted, committed, and confirmed states?
4. Is pure computation isolated from effect boundaries?
5. Do audit records have dedicated purpose, retention, and access policies?
6. Do queries capture fingerprints, latency, row counts, and error categories?
7. Are pool wait, lock wait, and transaction duration measured?
8. Can N+1 patterns and query count per request be detected?
9. Are query plans captured in safe environments?
10. Are sensitive parameters and payloads redacted?
11. Are attempt numbers, retry reasons, delays, and deadlines recorded?
12. Do retries enforce max attempts, backoff, jitter, and total budgets?
13. Does the idempotency key stay constant across every attempt of the same command?
14. Do retry boundaries respect transactions and external side effects?
15. Do outbox/inbox and duplicate suppression emit telemetry?
16. Are unknown outcomes separated from failures and successes?
17. Do metrics enforce low cardinality and traces enforce sampling policies?
18. Do fault-injection tests cover crashes/timeouts around commits and acknowledgements?

Tracking side effects, data queries, and retry counts makes visible the real work generated by declarative specifications. Traces connect logical operations to queries and dependencies; metrics expose latency, load, and retry amplification; logs support investigation; audits preserve business actions; idempotency and outbox/inbox patterns handle duplicates and ambiguous outcomes. Separating logical operations, physical attempts, and committed side effects lets systems diagnose slow queries, excessive retries, and duplicate mutations without mistaking a single technical call for a distinct business action.
