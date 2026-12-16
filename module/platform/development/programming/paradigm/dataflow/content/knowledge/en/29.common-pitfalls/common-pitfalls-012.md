# Claiming Exactly-Once Without Accounting for External Sources and Sinks

A pipeline can restore state accurately from a checkpoint yet still insert the same order twice into a database, send two emails, or call a partner API repeatedly. This happens when teams treat "exactly-once" as a system-wide guarantee without examining boundaries between sources, runtime state, and sinks.

In dataflow, an event typically crosses several steps: a source emits the event, an operator updates state, the runtime takes a checkpoint, a sink writes outputs, and the source acknowledges the offset. These steps may span separate processes and independent systems. If a component fails between two steps, the system must decide whether to replay, retry, or recover. Processing once inside the runtime does not equal a single external effect.

This lesson belongs to the **Common Pitfalls** chapter of the DATAFLOW_PROGRAMMING module. It distinguishes delivery guarantees, processing guarantees, and external effects; analyzes failure windows across source offsets, state/checkpoints, sink commits, and acknowledgments; covers transactions, idempotency, deduplication, inbox/outbox, retry ambiguity, reconciliation, and the limits of exactly-once claims.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish at-most-once, at-least-once, exactly-once processing, and effectively-once effect.
2. Identify the exact scope where a framework genuinely guarantees exactly-once.
3. Explain why replays can produce duplicate side effects.
4. Analyze the ordering between sink writes and source offset commits during crashes.
5. Understand the roles of checkpoints, source positions, operator state, and sink transactions.
6. Distinguish transactional sinks from sinks that only support retries.
7. Design idempotency keys stable across retries and replays.
8. Use inbox/deduplication to prevent duplicate processing.
9. Use transactional outbox to bridge database updates and event publishing.
10. Recognize ambiguous outcomes when HTTP requests time out.
11. Handle late events, updates/retractions, and window outputs.
12. Design crash tests and reconciliation for multi-service systems.

## 2. Three Scopes Commonly Conflated

Always ask "exactly once where?" before evaluating a guarantee claim.

| Scope | Question | Example |
| --- | --- | --- |
| Delivery | How many times can the source emit the same event? | Broker redelivery when consumer hasn't acked |
| Processing | Can the runtime re-run an operator for the same event? | Worker restores checkpoint and replays |
| Effect | How many times can the target system observe the same change? | Same order inserted twice or same payment request sent twice |

At-most-once means the system does not retry after certain failures; events or effects may be lost, yet not duplicated by retries.

At-least-once means the system keeps retrying until acknowledged per contract; events or operations may execute multiple times.

Exactly-once processing usually describes the runtime restoring state and progress consistently within a supported scope. It does not automatically prove emails, HTTP requests, database writes, or device commands happen only once.

Effectively-once describes an observable outcome equivalent to happening once through transactions, idempotency, deduplication, or target-system coordination. State the scope and assumptions of that mechanism explicitly.

## 3. Why Does Processing Once Not Equal One Effect?

Suppose a pipeline receives `OrderCreated`, updates total revenue, and calls a partner API to create an invoice.

- The runtime may have processed the event and updated in-memory state.
- The worker may have sent the request to the partner.
- The partner may have created the invoice.
- The worker may crash before checkpointing or source acknowledgment completes.

Upon recovery, the runtime cannot be sure whether the partner created the invoice unless a shared transaction or idempotency protocol exists. Replaying is right for avoiding lost events, yet can produce duplicate effects.

~~~mermaid
flowchart LR
    A["Source event"] --> B["Dataflow operator"]
    B --> C["Runtime state / checkpoint"]
    B --> D["External API or database"]
    C --> E["Restore and replay"]
    E --> D
    D --> F["Duplicate side effect risk"]
~~~

A guarantee is meaningful only when you define:
- Logical unit: event, record, transaction, or business command.
- Boundary: one operator, one job, one database, or multiple services.
- Commit point: when the system considers the result durable.
- Crash behavior: replay, retry, rollback, or reconcile.
- Whether target systems support transactions or idempotency.

## 4. Failure Windows Between Source and Sink

A common pitfall is writing to a sink and committing source offsets as two independent actions.

### 4.1. Write sink first, commit offset later

Sequence:
1. Consumer reads event E.
2. Sink writes E successfully.
3. Worker crashes before source offset commits.
4. Source redelivers E.
5. Sink receives E again.

If the sink neither deduplicates nor is idempotent, effects can double.

### 4.2. Commit offset first, write sink later

Sequence:
1. Consumer reads event E.
2. Source offset is committed.
3. Worker crashes before sink writes E.
4. Source does not redeliver E because offset already advanced.

Result: event E can be lost at the sink.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Worker
    participant K as Sink
    S->>W: Read event E
    W->>K: Write E
    K-->>W: Write committed
    Note over W: Crash before source offset commit
    S->>W: Replay event E
    W->>K: Write E again
    K-->>W: Duplicate effect possible
~~~

Swapping the two steps merely swaps failure modes. To avoid both loss and duplication, coordinate source progress with sink outcomes or make sinks replay-safe.

## 5. Exactly-Once Processing in the Runtime

A runtime may persist together:
- Source positions or offsets.
- Operator state.
- Timers and window state.
- Checkpoint progress.
- Metadata needed for recovery.

When a worker fails, the runtime restores a consistent snapshot and replays inputs not yet included in that snapshot. This makes post-recovery state equivalent to a single uninterrupted pass under framework semantics.

### 5.1. Checkpoints are not system-wide transactions

Checkpoints generally protect runtime-managed state. They do not automatically cover:
- An already-sent HTTP request.
- An email accepted by an SMTP server.
- A file written to a system lacking a commit protocol.
- An action on a physical device.
- An independent database transaction uncoordinated with checkpoints.

If a connector supports checkpoint-aware transactions, it can hold outputs pending until the checkpoint succeeds. If the connector simply calls an API and returns, the runtime cannot roll that effect back on its own.

### 5.2. Source replay is part of recovery

Replay is not a bug. It is the mechanism that recovers events when the runtime could not confirm durable progress. Sink designs must expect the same logical event to arrive again.

## 6. Checkpoint Barriers and State Consistency

In some streaming engines, checkpoint barriers travel through the graph to mark snapshot boundaries. In graphs with multiple inputs, the runtime coordinates progress so snapshots do not mix state from incompatible points in time.

Key elements:
- Barrier alignment or an equivalent snapshotting mechanism.
- Source offsets captured together with operator state.
- In-flight records and channel state if supported by the engine.
- Timers, watermarks, and window state.
- Sink transactions bound to checkpoints.
- Recovery metadata sufficient to commit or abort pending transactions.

Unaligned checkpoints can capture channel state instead of waiting for all inputs to align; that changes how in-flight data is snapshotted, not whether external systems participate in a transaction.

## 7. Sink Transactions and Commit Protocols

A sink may offer varying levels of guarantees:

| Sink type | Behavior on retry | Risk |
| --- | --- | --- |
| Append-only, no dedup | Inserts another row/record | Duplicate rows/events |
| Upsert by business key | Overwrites same key | Possible lost updates if key lacks specificity |
| Idempotent write | Repeated identical request yields same result | Requires clear key and payload rules |
| Transactional sink | Commits/aborts per transaction | Requires transaction and recovery coordination |
| Non-idempotent external API | Repeated requests can create new effects | Timeouts leave ambiguous outcomes |

### 7.1. Two-phase commit conceptually

A transactional sink can:
1. Open a transaction for the current checkpoint.
2. Write outputs into the pending transaction.
3. On checkpoint success, commit the transaction.
4. On checkpoint failure, abort the transaction.
5. On restore, decide which pending transactions to commit or abort.

~~~mermaid
sequenceDiagram
    participant R as Runtime checkpoint
    participant S as Transactional sink
    R->>S: Begin transaction for checkpoint N
    R->>S: Write records
    S-->>R: Prepared / pending
    R->>R: Snapshot succeeds
    R->>S: Commit transaction N
    S-->>R: Commit acknowledged
~~~

This is a general model. Exact protocols depend on connectors, runners, and sinks. Some systems require a coordinator and transaction log to handle crashes after prepare or after commit before acknowledgment.

### 7.2. Limits of two-phase commit

Two-phase commit does not turn every API into a transactional one:
- The sink must support prepare/commit or an equivalent mechanism.
- The coordinator needs durable transaction-state storage.
- Transactions may hold resources for extended periods.
- Timeouts and network partitions can leave participants waiting for decisions.
- Recovery must know which transactions already committed.

You cannot achieve 2PC merely by wrapping an HTTP call in try/catch.

## 8. Side Effects Outside Transactions

These operations usually cannot be rolled back simply:
- Sending emails or SMS.
- Creating invoices via partner APIs.
- Sending webhooks.
- Issuing device control commands.
- Sending push notifications.
- Creating shipments or bookings.
- Calling payment services.
- Writing files to storage lacking compatible commit protocols.

Even when an API returns HTTP 200, a worker can still crash before saving the result to state or acking the source. Upon replay, the same request can be sent again.

For these operations, rely on one of these mechanisms:
- Client-supplied idempotency keys.
- Upsert/put APIs with deterministic semantics.
- Receiver-side inboxes/deduplication.
- Durable outboxes and idempotent consumers.
- Queries/reconciliation to determine outcomes after timeouts.
- Compensation if business rules allow reversing effects.

## 9. Retries and Ambiguous Outcomes

A timeout does not prove a request failed. It only tells you the caller received no response within its wait window.

At least three scenarios exist:
1. Request never reached the server.
2. Server received it yet did not execute it.
3. Server executed it, and the response was lost or the caller timed out.

~~~mermaid
flowchart TD
    A["Send request"] --> B{"Did caller receive response?"}
    B -->|Yes| C["Handle known result"]
    B -->|No / timeout| D["Outcome is unknown"]
    D --> E["Query by operation ID"]
    D --> F["Retry with same idempotency key"]
    E --> G["Reconcile state"]
    F --> H["Provider returns original result or applies once"]
~~~

Never retry a non-idempotent operation with a new request ID after a timeout. Doing so can create a second operation when the first already succeeded.

### 9.1. Classify errors before retrying

- Validation error: typically do not retry.
- Authentication/authorization error: refresh credentials or fix permissions per policy; do not retry endlessly.
- Rate limit: retry per `Retry-After`/backoff.
- Network timeout: outcome may be unknown; need idempotency keys or status queries.
- Server 5xx: retry only per the API contract.
- Conflict: read current state and handle per business rules.

## 10. Idempotency: Repeating Requests While Keeping One Effect

An idempotent operation satisfies: executing once or multiple times with the same logical input yields the same final state.

Examples:
- `PUT` order status to a fixed value can be idempotent.
- `SET` balance to a fixed value can be idempotent with proper versioning.
- `INCREMENT` balance is not idempotent.
- `POST` creating an invoice is usually not idempotent without an idempotency key.

Idempotency does not mean requests are sent only once. It means the target system recognizes the same logical operation and avoids applying duplicate business effects.

### 10.1. Designing idempotency keys

Keys must:
- Stay stable across retries and replays.
- Represent one logical operation.
- Have clear scope by tenant/account/API.
- Not depend on worker ID or retry attempt.
- Contain no secrets or direct personal data.
- Have retention matching the replay window.

Keys can be built from event ID plus operation type and tenant scope. If one event produces multiple distinct effects, give each effect its own key.

Never generate a random UUID per retry attempt; the target system will treat each retry as a distinct operation.

### 10.2. Payload conflicts

If the same idempotency key arrives with a different payload, the API should return a conflict or clear error. Never silently return an old result for a differently worded request.

Target systems should store a payload hash or fingerprint alongside the key to detect improper reuse.

## 11. Databases: Deduplication and Business Updates in One Transaction

A common pattern stores processed event IDs and updates business tables in the same database transaction.

The example below uses PostgreSQL. The `processed_events` table needs a unique constraint on `event_id`; the insert and aggregate update must sit in the same transaction.

~~~sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE customer_totals (
    customer_id TEXT PRIMARY KEY,
    total_cents BIGINT NOT NULL
);
~~~

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class IdempotentOrderWriter {
    private final DataSource dataSource;

    IdempotentOrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean apply(
            String eventId,
            String customerId,
            long amountCents) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int inserted;
                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO processed_events(event_id) VALUES (?) " +
                        "ON CONFLICT (event_id) DO NOTHING")) {
                    statement.setString(1, eventId);
                    inserted = statement.executeUpdate();
                }

                if (inserted == 0) {
                    connection.rollback();
                    return false; // Duplicate logical event.
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO customer_totals(customer_id, total_cents) " +
                        "VALUES (?, ?) " +
                        "ON CONFLICT (customer_id) DO UPDATE SET " +
                        "total_cents = customer_totals.total_cents + EXCLUDED.total_cents")) {
                    statement.setString(1, customerId);
                    statement.setLong(2, amountCents);
                    statement.executeUpdate();
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

If the transaction commits yet the response back to the worker is lost, replay attempts to insert the same `eventId`. The unique constraint prevents inserting a new row; the business update does not run again either.

If inserting into `processed_events` and the business update run in two separate transactions, crashes can leave dedup recorded without the business effect, or vice versa. Both changes must be atomic within one transaction.

### 11.1. Limitations of the example

- This uses PostgreSQL-specific SQL.
- `eventId` must be unique within the proper business scope.
- Accumulated totals can overflow; arithmetic overflow policies are needed.
- Transaction isolation and serialization/deadlock retries must be handled.
- The dedup table must retain records long enough to cover the replay window.
- If the business effect is calling an external API, a database transaction cannot roll that API call back.

## 12. Transactional Outbox: Writing Data and Event Intent Together

A service can update business rows and insert an outbox row inside one database transaction. A separate relay reads the outbox and sends events to a broker or API.

~~~mermaid
flowchart LR
    A["Business command"] --> T["One DB transaction"]
    T --> B["Update business tables"]
    T --> O["Insert outbox row"]
    O --> R["Outbox relay"]
    R --> Q["Broker / downstream"]
    Q --> C["Idempotent consumer"]
~~~

If the transaction commits, both business updates and outbox rows exist. If it rolls back, both roll back together. Relays can re-send outbox records after crashes; therefore consumers still need deduplication or idempotent processing.

Outbox closes the gap between "writing to the database" and "emitting an event" inside a single service. It does not by itself guarantee the broker, every consumer, and every downstream API see each event only once.

### 12.1. Outbox schema

A table typically holds:
- Unique `outbox_id` or `event_id`.
- Aggregate/business key.
- Event type.
- Payload.
- `created_at`.
- `published_at` or delivery state.
- Attempt count and `next_attempt_at` if needed.

Payloads should not contain credentials. For sensitive data, apply appropriate schemas, encryption, and retention.

### 12.2. Relays must be crash-safe

If a relay sends an event and crashes before marking it published, it will resend it. This is at-least-once delivery. Consumers use the event ID as an inbox key and commit dedup alongside business effects to achieve non-repeating effects inside the consumer's transaction.

## 13. Consumer Inbox Pattern

An inbox is a table recording message/event IDs already applied by a consumer. Inside one transaction, the consumer:
1. Inserts the event ID into the inbox guarded by a unique constraint.
2. If already present, skips the business effect.
3. If newly inserted, updates business state.
4. Commits both changes.

This resembles the `processed_events` example above applied at message ingestion boundaries. It is especially useful when brokers deliver at-least-once.

### 13.1. Deduplication retention

If inbox records are purged too early, an old replay looks like a brand-new event and repeats side effects. Retention must outlast replays, DLQ redrives, and backup restores.

If historical replay windows are unbounded, use versions/epochs or separate replay namespaces to control reapplication.

## 14. Idempotency Keys with External APIs

When partners support idempotency keys:
- Derive a stable key from the logical operation.
- Send the identical key on every retry.
- Send the identical payload.
- Store the provider's operation ID and result.
- On timeout, query by key/operation ID if supported.
- Respect the provider's key retention window.

Do not assume every API keeps idempotency keys forever. If a provider keeps keys for 24 hours while your pipeline can replay after 7 days, old retries can create new effects.

### 14.1. APIs without idempotency support

When an API lacks idempotency or status queries:
- Use an internal gateway/proxy with database dedup if you control access to the effect.
- Persist a durable operation record before calling.
- Record a request fingerprint and `pending`/`confirmed`/`unknown` status.
- Reconcile against provider records.
- Design manual handling workflows for unknown states.
- Avoid auto-retrying commands with irreversible impacts.

There is no general way for a caller to distinguish "server never executed" from "server executed yet response was lost" from a timeout alone.

The example below shows attaching one stable key to a request. On retry, callers must reuse the original payment command ID and payload; never create a new key per attempt.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class IdempotentPaymentClient {
    private final HttpClient httpClient;

    IdempotentPaymentClient(HttpClient httpClient) {
        this.httpClient = httpClient;
    }

    HttpResponse<String> submit(
            URI endpoint,
            String paymentCommandId,
            String jsonBody) throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", paymentCommandId)
            .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
            .build();

        return httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
~~~

This is a client-side Java 17 example; the `Idempotency-Key` header name is purely illustrative—use the provider's exact header/API contract. The provider must actually enforce idempotency, bind keys to payloads, and retain keys long enough. If `send` times out, never infer the payment failed. Query operation status or retry with the same key per provider contract; if the provider has no status query and key retention expired, send the operation to reconciliation rather than minting a new key.

## 15. Windows, Late Events, and Result Updates

Record-level exactly-once does not mean a window emits only one output. Streaming windows can emit multiple panes:
- Early firings.
- On-time firings.
- Late firings.
- Retractions or updates depending on framework/sink.

If a sink appends every pane as a brand-new row, dashboards may sum the same total multiple times. Specify whether the sink receives:
- Deltas: changes only.
- Snapshots: latest value for key/window.
- Upserts: overwrites by key/window.
- Retractions: records cancelling or adjusting prior results.

### 15.1. Window output keys

A key typically includes:
- Business key.
- Window start/end.
- Pane/version if the sink stores pane history.
- Output revision or sequence.

If the sink needs only final state, upserting by business key + window fits. If auditing every update is needed, store separate revisions and define how consumers compute the final state.

### 15.2. Late data

Late-arriving events can change window outputs after prior emission. These are semantically valid updates, not necessarily duplicates. Distinguish:
- Replaying the same event.
- A new event with an older timestamp.
- A pane update for the same window.
- A retraction/correction.

Event ID deduplication does not replace window update logic.

## 16. Replay, Backfill, and Pipeline Reruns

Replays occur during:
- Checkpoint restores.
- Source offset resets.
- Historical backfills.
- Reprocessing after bug fixes.
- Dead-letter queue redrives.
- Re-running jobs for the same time range.

Not every replay should be deduplicated away. Backfills may need to produce new result versions or update existing outputs.

Distinguish clearly:
- Operational retry: recovering the same logical operation.
- Source replay: re-reading uncommitted events.
- Historical backfill: intentionally reprocessing a data slice.
- Correction/reprocessing: recomputing outputs under updated logic.

Use pipeline versions, replay epochs, or output namespaces to isolate backfill outputs from live production outputs. Do not mint random event IDs if idempotency is desired; define business identity and run identity separately.

## 17. Exactly-Once and Distributed Transactions

Atomically committing across independent systems requires a protocol in which all participants take part. If an API or broker lacks shared transaction support, the runtime cannot stretch a database transaction across it.

### 17.1. Practical limits

- Database transactions do not cover ordinary HTTP APIs.
- Broker transactions do not commit database transactions on their own.
- Checkpoints do not commit email providers.
- Transactional sinks protect only sinks participating in that protocol.
- Multi-service workflows often require outbox/inbox or sagas.

Never document a pipeline as "end-to-end exactly once" if only sources and state are checkpointed while external side effects lack dedup/transactions.

## 18. Sagas and Compensation

When global transactions are infeasible, workflows can use sagas:
1. Execute a business step.
2. Record the outcome.
3. If a later step fails, run defined compensations.
4. Continue or move the workflow to manual intervention.

Compensation is not a physical rollback. Cancelling a shipment does not erase the fact a shipment was created; it executes a new business action reversing the state.

Each compensation can also be retried, so it needs its own idempotency key and clear state machine.

## 19. Observability for Duplicates and Ambiguous Outcomes

Track:
- Duplicate event counts by consumer/stage.
- Dedup hit rate.
- Idempotency conflict counts.
- Outbox pending age and retry counts.
- Inbox insert conflict counts.
- Sink transaction commits/aborts/recoveries.
- Unknown outcome counts after timeouts.
- Reconciliation mismatches.
- DLQ redrive counts.
- Source replay volumes.
- Window pane/update/retraction counts.

Never put raw secrets or personal data in labels. Use event type, connector, outcome category, and stage with bounded cardinality.

Correlation IDs trace an event across sources, operators, outboxes, brokers, and sinks. Event IDs and idempotency keys are business identities; trace IDs are observability identities. Do not interchange them when their semantics differ.

## 20. Testing Failure Windows

Normal tests verify only the happy path. Exactly-once designs must test crashes at every boundary.

| Failure point | What to verify |
| --- | --- |
| After reading source, before processing | Event is replayed |
| After updating state, before checkpoint | Restored state neither undercounts nor double-counts |
| After writing sink, before source ack | Replay creates no duplicate effect |
| After committing sink, before worker receives response | Retry resolves outcome or stays idempotent |
| After prepare, before transaction commit | Recovery commits/aborts properly |
| After outbox publish, before marking published | Relay resends and consumer deduplicates |
| After inbox insert, before business update | Both roll back together in one transaction |
| After business update, before commit | Business update never persists without inbox |
| When API times out | Unknown state gets reconciled |
| When replaying late events | Window updates follow semantics |

### 20.1. Fault injection

Use test hooks or proxies to inject controlled faults:
- Drop responses after server commit.
- Kill workers after sink writes.
- Restart workers mid-checkpoint.
- Force broker redeliveries.
- Crash relays before updating published flags.
- Run two consumers concurrently on the same event.

Do not only throw exceptions before side effects execute; the hardest case is when the side effect executed yet the caller never learned of it.

### 20.2. Concurrency checks

Two workers can receive the same event simultaneously. Deduplication needs unique constraints or authoritative atomic compare-and-set. The pattern "SELECT to see if absent, then INSERT" is unsafe under concurrency without proper constraints or isolation.

## 21. Guarantee Design Checklist

Before claiming exactly-once, answer:

1. How are logical events uniquely identified?
2. Does the guarantee apply to source, runtime, state, sink, or the whole workflow?
3. How are source offsets committed alongside checkpoints?
4. Does the sink have checkpoint-tied transactions?
5. What happens if the sink commits yet the acknowledgment is lost?
6. What does the sink do if the source replays events?
7. Do external APIs support idempotency keys or operation status queries?
8. Are idempotency keys stable across worker restarts and replays?
9. How long are deduplication records retained?
10. How are window panes, late events, and retractions represented?
11. Are outbox/inbox tables atomic with business updates?
12. Do historical backfills and replays have separate semantics?
13. Is there reconciliation for unknown outcomes?
14. Have crash tests covered all failure windows?

If you cannot answer the sink and external-effect questions, claim guarantees only within the verified runtime/state scope.

## 22. Common Misconceptions

| Misconception | Reality | Fix |
| --- | --- | --- |
| Runtime exactly-once means API is called once | APIs can receive repeat requests on replay | Idempotency keys or transaction boundaries |
| Successful checkpoint means sink committed | Checkpoints and sinks may be independent systems | Use checkpoint-aware transactional sinks |
| Timeouts mean requests failed | Server may have committed while response was lost | Query status or retry with same key |
| Retries make systems unconditionally more reliable | Retries can double side effects | Error classification and idempotency |
| Deduplicating by worker ID | Replays can land on different workers | Use stable logical event IDs |
| In-memory cache is enough for dedup | Restarts wipe caches | Durable and atomic dedup storage |
| Outbox guarantees downstream receives once | Relays can publish duplicates | Consumer inboxes/dedup |
| Upserts are always idempotent | Incremental updates or poor keys still duplicate | Define business keys and operation semantics |
| Windows emit a single final result | Triggers/late events can emit multiple panes | Use snapshots/upserts/revisions |
| 2PC works for every API | APIs rarely support prepare/commit | Outbox, idempotency, or sagas |
| Removing duplicates on dashboards is enough | External side effects already happened | Reconcile and fix source/target records |

## 23. Practice Exercise

A pipeline consumes `PaymentRequested` from a broker. It runs fraud checks, updates order status in PostgreSQL, and calls a payment provider API to charge money. The provider supports idempotency keys yet retains them only for a limited window. Workers can restart and sources can replay.

Currently the pipeline:
- Commits source offsets after calling the payment API.
- Generates a fresh random UUID for each API call.
- Updates order status in a separate transaction.
- Does not persist provider operation IDs.
- Retries every timeout as a definite failure.
- Has no reconciliation job.

Requirements:

1. Identify current guarantees for source, processing, and external effects.
2. Map the failure window if the provider charged money yet the response timed out.
3. Design a stable idempotency key per payment command.
4. Define handling for same key with a different payload.
5. Design a transaction updating order state and writing an outbox row.
6. Design a relay publishing payment commands and a consumer inbox.
7. Identify which boundaries can commit transactionally and which cannot.
8. Design retry/backoff for timeouts, 429, 5xx, 401, and conflicts.
9. Persist provider operation IDs and query status on unknown outcomes.
10. Design reconciliation comparing orders, outboxes, and provider records.
11. Size dedup retention relative to replay/backfill windows.
12. Write a fault-injection test for crashes after API success before source ack.
13. Explain why saga compensation cannot erase charge history.
14. Rewrite an accurate guarantee statement for each boundary.

### Reference Hints

- The runtime can replay `PaymentRequested`; random UUIDs per retry make the provider treat retries as new operations.
- Use a stable payment command ID as the idempotency key, scoped by merchant/account.
- Same key with a different payload requires conflict reporting and auditing.
- Order update and outbox insert sit in one PostgreSQL transaction.
- Relays may publish at-least-once; consumers use inboxes/unique keys to prevent duplicate processing in their own transactions.
- Payment API is an external boundary; idempotency keys let the provider return the same operation result within provider key retention.
- Timeouts must query operation status or retry with the same key, never mint a new key.
- Reconciliation resolves cases where the provider charged money yet internal state stayed outdated.
- Dedup retention must cover replay windows and provider idempotency retention.
- Compensation can issue a refund command, yet a refund is a new business effect needing its own idempotency.
- The guarantee should state: at-least-once delivery, runtime state recovery, idempotent payment commands within provider key retention, and transactional order/outbox updates.

## 24. Key Takeaways

- Exactly-once must always specify an explicit scope and boundary.
- Delivery, processing, and external effects are three distinct guarantees.
- Checkpoints protect state/positions per runtime semantics; they do not roll back APIs or emails.
- Writing sinks then acking sources risks duplicates; acking sources before sinks risks data loss.
- Transactional sinks require coordinating commits with checkpoints and recovery protocols.
- Timeouts can leave unknown outcomes; never assume requests failed.
- Idempotency keys must remain stable across retries, replays, and worker restarts.
- Deduplication must be durable and atomic with business effects.
- Transactional outboxes bridge business updates and event intent; consumer inboxes handle redeliveries.
- Window panes, late events, and retractions are valid updates needing clear sink semantics.
- Replays and backfills need separate policies and identities.
- Saga compensations execute new business actions rather than erasing history.
- Fault injection must test cases where side effects succeed yet acknowledgments are lost.
- When sinks or APIs lack transactions/idempotency, state guarantees over the smaller verified scope and add reconciliation.

When evaluating a pipeline, do not ask vaguely "is the system exactly-once?". Ask **how events are replayed, where state is committed, how sinks confirm writes, and how target systems identify a single logical operation**. Only when these boundaries are defined and tested does an exactly-once claim match what end users actually observe.
