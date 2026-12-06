# Guarantee Limits When Calling HTTP or Writing to Databases Outside Kafka

Kafka supports producer idempotence and transactions to govern record writes, replication, and offsets within Kafka's scope. However, when a consumer calls an HTTP API or updates an external database, that side effect sits outside Kafka's transaction. Consequently, a processing attempt can succeed in the external system yet fail before the offset commits, or the offset can commit while the side effect has not happened.

This is a critical boundary of processing semantics: **Kafka does not automatically guarantee exactly-once for HTTP requests or database writes outside Kafka**. To avoid losing business operations and to control duplicates, applications typically combine at-least-once delivery with idempotency, inbox/outbox, bounded retries, and reconciliation.

## 1. Distinguishing delivery from side effects

A consumer reads a record from a partition, executes business logic, and then commits the offset. The offset commit records the next position to read. Kafka and external systems (databases or HTTP services) have two independent commit mechanisms, so there is no default transaction spanning both.

For example, a consumer reads `OrderPaid`, updates a database, and then commits the offset:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant D as Database

    K->>C: Deliver OrderPaid at offset 120
    C->>D: BEGIN + update order
    D-->>C: COMMIT successful
    C->>K: Commit next offset 121
    K-->>C: Offset commit successful
```

There are two independent operations:

- **Side effect:** updating a database, calling a payment API, sending an email, or performing an action in another system.
- **Offset commit:** recording how far the consumer group has processed in Kafka.

A Kafka transaction can coordinate multiple Kafka outputs and input offsets for a consumer group. It does not automatically enlist a regular database or an HTTP server into the same transaction.

## 2. Two commit orders and failure windows

When processing a record and writing to a database, there are two basic orders. Each carries its own risk.

### Side effect first, commit offset second

This is the common way to achieve at-least-once:

1. Consumer receives the record.
2. Database transaction updates successfully.
3. Consumer commits the offset.

If the process dies after step 2 but before step 3, Kafka still treats the old offset as uncommitted and redelivers the record. The database may receive the same business operation a second time.

```mermaid
flowchart TD
    A["Poll record"] --> B["Write database succeeded"]
    B --> C{"Process still alive?"}
    C -->|Yes| D["Commit offset"]
    C -->|No, crash before commit| E["Record is redelivered"]
    E --> F["Side effect may repeat"]
```

This behavior avoids skipping records due to prematurely persisted offsets, but requires idempotent side effects or duplicate detection.

### Commit offset first, side effect second

If a consumer commits the offset before calling a database or HTTP API:

1. Consumer receives the record.
2. Consumer commits the offset successfully.
3. Process dies before the side effect completes.

Upon restart, the consumer resumes after the committed offset. The record is not redelivered per group progress, so the business operation may be lost.

```mermaid
flowchart TD
    A["Poll record"] --> B["Commit offset succeeded"]
    B --> C{"Side effect completed?"}
    C -->|Yes| D["Processing finished"]
    C -->|No, crash or error| E["Offset advanced past record"]
    E --> F["Business operation may be lost"]
```

Therefore, committing before side effects yields near at-most-once semantics for that business step: avoiding reprocessing while accepting the risk of omission. For most workflows requiring reliability, choose side effect first followed by offset commit, then resolve duplicates via idempotency.

| Order | If process dies in between | Consequence |
|---|---|---|
| Side effect → commit offset | Side effect succeeded, offset uncommitted | Record may be redelivered; duplicate prevention needed |
| Commit offset → side effect | Offset committed, side effect failed/unfinished | Record may be skipped; risk of lost business work |

## 3. Exactly-once in Kafka has clear boundaries

Kafka provides these mechanisms:

- **Idempotent producer:** uses producer ID, epoch, and sequence so brokers recognize producer retries/duplicates within the supported protocol scope.
- **Kafka transaction:** atomically writes multiple records across Kafka topics/partitions and coordinates consumer offsets via `sendOffsetsToTransaction()`.
- **Consumer isolation `read_committed`:** reads only records from committed transactions while honoring transaction visibility and the Last Stable Offset.
- **Kafka Streams exactly-once processing:** coordinates input offsets, output records, and state changelogs managed within Kafka Streams when the corresponding processing guarantee is configured.

Those mechanisms do not automatically cover:

- Writing a row to PostgreSQL, MySQL, or another database.
- Calling a REST/gRPC API of a payment provider or internal service.
- Sending emails, SMS, push notifications, or writing files to external systems.
- Executing physical or business side effects lacking transaction/idempotency support.

For instance, Kafka Streams can guarantee processing state and Kafka outputs under exactly-once v2, yet if a processor makes a direct HTTP call to charge money, that HTTP request is not rolled back when a Kafka transaction aborts. If the task reruns, the API may be called again.

**Exactly-once processing in Kafka does not mean exactly-once effect across the entire distributed system.** To protect external side effects, use mechanisms supported by the target system or design a retryable and reconcilable workflow.

In theory, some databases and middleware supporting XA/2-phase commit can join distributed transactions if all resource managers and transaction coordinators integrate properly. That approach adds coordination overhead, increases complexity, and can hold resources in prepared states when coordinators fail. A regular HTTP API is not an XA resource and cannot be enlisted simply through a REST call. Thus, XA is not a default Kafka guarantee and does not replace checking each system's actual transactional capabilities.

## 4. Writing to a database via inbox/idempotent consumer

A common approach for Kafka → database is recording processed event markers and updating business data in the **same database transaction**. This pattern is commonly called inbox or idempotent consumer.

### Inbox table and unique event ID

Every event should have a stable `eventId`, unique within its emission scope. The database stores applied event IDs under a unique constraint. When Kafka redelivers the same event, inserting into the inbox adds no new row and the application skips the already-completed side effect.

PostgreSQL schema example:

```sql
CREATE TABLE processed_events (
    event_id       VARCHAR(100) PRIMARY KEY,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders (
    order_id       VARCHAR(100) PRIMARY KEY,
    status         VARCHAR(40) NOT NULL,
    version        BIGINT NOT NULL
);
```

Inside a database transaction, insert into the inbox first, then update the order. If the event already exists, skip the update. If the business update fails, the transaction rolls back the inbox row as well so a redelivery can retry.

Java example using Spring `JdbcTemplate` and PostgreSQL `ON CONFLICT DO NOTHING`:

```java
@Service
public class OrderEventHandler {
    private final JdbcTemplate jdbc;

    public OrderEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderEvent event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, event.eventId());

        if (inserted == 0) {
            // Event was already applied in a previous transaction.
            return;
        }

        jdbc.update("""
            UPDATE orders
               SET status = ?, version = ?
             WHERE order_id = ?
            """, event.status(), event.aggregateVersion(), event.orderId());
    }
}
```

`ON CONFLICT DO NOTHING` is PostgreSQL syntax; other databases have their own upsert/ignore syntax. Crucially, the inbox insert and business update must share the same transaction on the same database. Never rely solely on a `SELECT` check for event ID followed by a later insert, as two consumers could pass the check concurrently; the unique constraint is the final safeguard.

### Consumer commits after database transaction completes

With Spring Kafka, the listener calls a database-transactional service. When the service method returns successfully, the database transaction has committed; the container then commits the offset per the configured acknowledgment mode.

```java
@Component
public class OrderListener {
    private final OrderEventHandler handler;

    public OrderListener(OrderEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "order-events", groupId = "order-projection")
    public void onMessage(OrderEvent event) {
        handler.applyOnce(event);
    }
}
```

Illustrative configuration:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      group-id: order-projection
    listener:
      ack-mode: record
```

Verify the container configuration and transaction manager of your Spring Kafka version. This example assumes a synchronous listener where the database transaction commits before the listener returns and the container commits the offset only after the listener succeeds.

If the process dies after the database commit but before the offset commit, Kafka redelivers the event. The inbox unique constraint recognizes the event was already applied and avoids running the side effect twice; the listener returns successfully and the offset can advance. If the database transaction rolls back, the inbox marker also rolls back and the record is retried per the error-handling policy.

### Limits that must be managed

- Event IDs must remain stable across retries and replays; never generate new UUIDs each time a consumer processes.
- Inbox tables require a retention/cleanup policy matching the maximum replay window. Deleting markers too early allows old events to run again.
- If multiple sources can emit the same ID, use a composite key such as `(source, event_id)`.
- If aggregates need ordering, store `aggregateVersion` and reject or separately handle out-of-order arrivals.
- An inbox protects transactions inside that database; it does not automatically protect side effects in another HTTP service.

## 5. Calling HTTP APIs: timeouts do not tell whether a side effect happened

HTTP calls introduce a specific ambiguity. A consumer sends a request to an external service and times out before receiving a response. Any of the following may have occurred:

1. The request never reached the server; the side effect did not happen.
2. The server received the request but has not executed the business logic.
3. The server executed the side effect, but the response was lost on the network.
4. The server is still processing and the response arrives after the client timeout.

In case 3, retrying with a new request can charge money or create an order twice. The consumer cannot infer from a timeout that the server did nothing.

### Idempotency keys for HTTP requests

If the target API supports idempotency keys, send a stable key tied to the event/command and reuse that same key across all retries.

```java
public PaymentResult charge(OrderPaid event) {
    String idempotencyKey = "charge:" + event.eventId();

    return httpClient.post()
            .uri("/payments")
            .header("Idempotency-Key", idempotencyKey)
            .body(event.toPaymentRequest())
            .retrieve()
            .body(PaymentResult.class);
}
```

This is an illustrative example; the `Idempotency-Key` header works only if the target API actually supports it and persists outcomes by key. Confirm with the provider:

- Whether the same key and same payload return the previous result.
- How the same key with a different payload is handled.
- How long keys are stored and whether that covers the entire retry/replay window.
- Whether in-flight requests can be queried by idempotency key or operation ID.
- Which errors are retryable and which represent final business outcomes.

Never assume every HTTP `POST` supports idempotency. Protocol-level idempotent semantics of HTTP methods do not guarantee every implementation or backend side effect is genuinely idempotent.

### When an API does not support idempotency

If the target service lacks idempotency keys or operation lookup capabilities, exactly-once side effects cannot be guaranteed by Kafka consumers alone. Practical options include:

- Generating a command ID at the source and requiring the target API to persist a unique command ID.
- Recording command state in a local database and having a worker execute HTTP calls with controlled retries.
- On timeout, querying business status before resending instead of blindly retrying.
- Periodically reconciling data between source and target systems to spot missing or duplicate commands.
- Using workflows/Sagas with compensating actions when already-executed side effects cannot be rolled back.

Without idempotency, operation lookups, or reliable reconciliation, you must accept that outcomes after a timeout can remain ambiguous. No Kafka setting removes that ambiguity by itself.

## 6. Routing HTTP commands through a database to control retries

A useful architecture is having the Kafka listener merely record a command in the database inside a transaction, and then commit the offset. A separate worker reads pending commands and calls the HTTP API.

```mermaid
flowchart LR
    K["Kafka event"] --> C["Consumer"]
    C --> TX["DB transaction"]
    TX --> I["Inbox: event received"]
    TX --> O["HTTP command: PENDING"]
    C -->|DB commit succeeded| OC["Commit Kafka offset"]
    O --> W["HTTP worker"]
    W --> API["External HTTP API"]
    API -->|Success / known result| DONE["Command = SUCCEEDED"]
    API -->|Transient / ambiguous| RETRY["Retry or reconcile"]
    RETRY --> W
```

Within the same database transaction:

1. Insert the event ID into the inbox with a unique constraint.
2. If the event is new, insert a command row with status `PENDING` and a stable idempotency key.
3. Commit the database transaction.
4. Consumer commits the Kafka offset after the listener finishes.

The worker picks up pending commands, calls the API, and updates status to `SUCCEEDED`, `FAILED`, or `UNKNOWN/RECONCILE`. It can store attempt count, `next_attempt_at`, response code, operation ID, and last error.

This pattern decouples the Kafka poll loop from slow HTTP latency, allowing backoff retries and command visibility. Still, the worker needs target-API idempotency keys or lookup capabilities to handle crashes after the API succeeds but before the database updates command status.

## 7. Transactional outbox for database → Kafka

A related issue arises when a service both updates a database and emits a Kafka event. If the database commits first and the process dies before `producer.send()`, the database has changes without emitted events. If Kafka receives the event first and the database rolls back, Kafka contains an event for a nonexistent change.

Transactional outbox solves dual writes by storing business changes and an outbox row in the same database transaction:

```mermaid
flowchart TD
    A["Business command"] --> B["DB transaction"]
    B --> C["Update business tables"]
    B --> D["Insert outbox event"]
    C --> E["Commit in same transaction"]
    D --> E
    E --> F["Outbox relay / CDC"]
    F --> G["Publish Kafka event"]
    G --> H["Mark/persist relay progress"]
```

Outbox table example:

```sql
CREATE TABLE outbox_events (
    event_id       VARCHAR(100) PRIMARY KEY,
    aggregate_id   VARCHAR(100) NOT NULL,
    event_type     VARCHAR(100) NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at   TIMESTAMPTZ
);
```

The service updates the order and inserts the outbox event in the same transaction. A relay worker or CDC connector reads the outbox and publishes the event. If the relay publishes successfully but crashes before recording publication, the event may be emitted again; downstream consumers still require idempotency by `event_id`.

Outbox eliminates the gap between a database commit and recording the intent to emit an event. It does not turn Kafka and the database into a single transaction, nor does it automatically guarantee the relay publishes only once.

## 8. Retries, backoff, and dead-letter topics

Retries are necessary for transient errors like timeouts, HTTP 503, or database connection resets. However, infinite or immediate retries can stall partitions and trigger retry storms.

A retry policy should define:

- **Retryable errors:** timeouts, throttling, connection errors, and transient server errors.
- **Non-retryable errors:** schema-invalid payloads, missing required fields, or unrecoverable business errors.
- **Backoff:** exponential backoff with jitter to prevent multiple consumers from retrying simultaneously.
- **Retry budget:** maximum retry count or total retry duration before escalating to intervention.
- **DLT:** storing unprocessable records alongside error metadata, attempts, timestamps, and source topic/partition/offset.
- **Replay policy:** replaying only after the root cause is fixed; preserving event IDs so side effects remain idempotent.

If retrying in place by waiting long periods inside the listener, the consumer may miss poll deadlines and trigger rebalances. For slow retries, use tiered retry topics, controlled partition pause/resume, or pending command storage in a database.

When moving a record to a Kafka DLT and committing the source offset, avoid a failure window between the two operations. If DLT publishing succeeds while the offset remains uncommitted, the record may be sent to the DLT again. For purely Kafka-to-Kafka flows, Kafka transactions can coordinate DLT outputs and input offsets together. If the DLT is a database or external system, corresponding inbox/outbox/idempotency is required.

## 9. Sagas and compensating actions

A workflow may span side effects across multiple systems, such as creating an order, reserving inventory, and charging payment. No Kafka transaction can roll back all external systems when a later step fails.

Sagas break workflows into stateful local steps with defined compensating actions:

| Step | Action | Compensation if a later step fails |
|---|---|---|
| 1 | Create order in `PENDING` state | Cancel order or transition to `CANCELLED` |
| 2 | Reserve inventory | Release reservation |
| 3 | Charge payment | Refund/void payment per provider capabilities |
| 4 | Confirm order | Keep final status or emit outcome notification |

A compensating action is not a global database rollback. It is a new business action bringing systems back to an acceptable state. Compensating actions can also fail and need their own retries, idempotency, and state tracking.

Kafka can transport commands/events between Saga steps, while an orchestrator or choreography logic must manage correlation IDs, timeouts, retries, duplicates, and workflow state.

## 10. Failure matrix when combining Kafka with external systems

| Crash/failure point | Possible state | Protection |
|---|---|---|
| Before side effect | No external change yet, offset uncommitted | Retry record |
| During HTTP call, client times out | External outcome unknown | Use idempotency key/operation lookup; mark ambiguous and reconcile |
| Side effect succeeded, before offset commit | Kafka redelivers record | Inbox/unique event ID or API idempotency |
| Offset committed before side effect | Record not redelivered despite missing side effect | Avoid this ordering for loss-intolerant workflows |
| DB transaction rolls back | No business update or inbox marker if sharing transaction | Allow record retry |
| DB committed, process dies before offset commit | Event redelivered while inbox marker exists | Duplicate becomes a no-op |
| Outbox committed, relay has not published | Event still pending in outbox | Relay continues reading and publishing |
| Relay published, not yet marked published | May publish duplicate | Stable event ID and idempotent consumer |
| DLT published, source offset uncommitted | Record may enter DLT again | Kafka transaction if both are in Kafka; otherwise deduplicate |

## 11. Examples of choosing semantics by business type

| Business case | Goal | Suitable design |
|---|---|---|
| Updating a read model in a database | No lost events, replays acceptable | DB transaction + inbox unique event ID; commit Kafka offset after DB commit |
| Charging via a payment provider | Avoid duplicate charges | Stable idempotency key, operation status queries, controlled retries, and reconciliation |
| Emitting events after updating a database | Never commit DB without event | Transactional outbox + relay/CDC; idempotent downstream |
| Consuming then emitting another Kafka event | Atomic input offset and Kafka output | Kafka transaction + `sendOffsetsToTransaction()`; `read_committed` downstream |
| Sending emails/notifications | Tolerate retries while avoiding duplicates | Notification command table, provider idempotency if available, dedup, and delivery status |
| Multi-service workflow | Recover when one step fails | Saga, state machine, timeouts, and compensating actions |

Choose semantics based on the business consequences of duplicates and data loss. For payments, duplicates cause direct financial damage; for cache projections, idempotent upserts usually suffice; for emails, decide whether occasional duplicates are tolerable or provider deduplication is required.

## 12. Observability and operations

To understand external side effects outside Kafka, tracking consumer lag alone is insufficient. Monitor workflow and target system state as well:

- Kafka: consumer lag, poll/processing latency, commit failures, rebalances, retry rates, and DLT rates.
- Database: transaction latency, deadlocks, unique constraint conflicts, inbox/outbox backlog, and connection pools.
- HTTP: request latency, timeouts, status codes, retry counts, idempotency conflicts, and operation statuses.
- Workflow: counts of `PENDING`, `UNKNOWN`, and `FAILED` commands, time spent per state, and reconciliation counts.
- Data: event ID, correlation ID, aggregate ID/version, and before/after states.

Logs and traces should carry the same `eventId`/`correlationId` across Kafka, consumers, databases, and HTTP requests. Do not log tokens, credentials, or full sensitive payloads.

## 13. Design checklist

- [ ] Clearly identify which side effects stay inside Kafka and which sit in external systems.
- [ ] Choose side effect → offset commit ordering when at-least-once is needed; never commit offsets before side effects complete.
- [ ] Assign stable event IDs and use unique constraints/inbox to prevent duplicate database writes.
- [ ] Write the inbox marker and business update in the same database transaction.
- [ ] For HTTP, use stable idempotency keys if supported by the API; verify TTL and differing-payload behavior.
- [ ] Provide operation lookup or reconciliation when HTTP timeouts produce ambiguous outcomes.
- [ ] Use an outbox when Kafka events must be emitted alongside database updates.
- [ ] Bound retries with backoff, jitter, and error classification; route poison messages to DLT/quarantine.
- [ ] Avoid blocking the poll loop for long periods; use retry topics or command workers for slow work.
- [ ] Use Kafka transactions strictly for atomicity within Kafka; never advertise them as spanning HTTP/DB.
- [ ] Use Sagas/compensation for multi-system workflows lacking distributed transactions.
- [ ] Maintain metrics, correlation IDs, runbooks, and crash tests across every window between side effects and offset commits.

Kafka can guarantee Kafka operations within producer/consumer transactions, yet external HTTP services and databases have separate commit lifecycles. A practical design prioritizes avoiding lost business operations with at-least-once, makes side effects idempotent via inbox or idempotency keys, uses outboxes for database → Kafka, and applies retries/reconciliation/Sagas when external outcomes are uncertain. As a result, systems withstand replays and crashes without assuming a Kafka transaction can control every external system.
