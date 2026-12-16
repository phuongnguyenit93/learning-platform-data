# Transactional Outbox and Event Publication Timing

In a distributed system, a business operation often both updates data in a database and needs to emit an event for other services to continue processing. For example, an Order service creates an order and emits `OrderCreated` so Inventory reserves stock, Payment initiates payment, and Notification sends a confirmation. If the application commits the database successfully but crashes before sending the message, the order data exists, yet dependent services do not receive the event. If the message is sent first and the database transaction rolls back, consumers may process an event describing a change that was never committed.

The transactional outbox solves this gap by writing both the business change and the event record inside the same database transaction. A relay process reads the outbox after commit and publishes the event to the message broker. This approach does not create an atomic transaction spanning the database and broker, but it ensures business data and the intent to emit the event are persisted together. The relay can retry when the broker fails; consumers need to handle duplicate messages safely because publishing and confirming outbox status may not occur at the exact same moment.

For reliability testing, it is necessary to measure and distinguish the milestones: business commit, outbox record commit, relay claiming the record, broker confirming publish, consumer receiving the message, and consumer completing the effect. Each milestone has its own latency and failure mode. This lesson presents how to design an outbox, control ordering and duplicates, test crashes/failover, measure event publication latency, and verify post-recovery consistency.

## 1. The Dual-Write Problem

A dual write occurs when a service needs to write to two independent systems for the same business action—typically a database and a message broker. Because the two systems do not participate in a single atomic transaction, there is always a window where one side has succeeded while the other has not.

Both common write orders carry risks:

**Write to the database first, then publish:**

1. The service commits the business change.
2. The process crashes before publishing.
3. The database holds the new state, but the broker does not have the event.
4. Consumers do not know the change happened.

**Publish first, then write to the database:**

1. The service publishes the event.
2. The broker acknowledges the message.
3. The database transaction rolls back or the process fails before committing.
4. Consumers see an event for a change that does not exist in the database.

Trying to wrap both operations in a local transaction does not make them atomic if the database and broker do not support the same distributed transaction protocol. Using distributed transactions may fit some systems, but it brings its own coordination overhead, coupling, and operational constraints.

The transactional outbox turns a dual write into a single database write transaction: updating business data and recording the intent to emit an event commit together. Moving the event from the outbox to the broker happens asynchronously and can be retried.

## 2. What Does the Transactional Outbox Guarantee?

A proper outbox design typically guarantees:

- If the business change commits, the corresponding outbox record commits in the same transaction.
- If the transaction rolls back, neither the business change nor the outbox record appears.
- The relay can recover unpublished records after a process restart.
- Publishing can be retried when the broker is temporarily unavailable.
- The event has a stable identifier so consumers can detect duplicates.
- Publication status and publication timing can be observed.

The outbox does not by itself guarantee:
- That the event is published exactly once.
- That the consumer processes it exactly once.
- That events arrive at all consumers in exact order without an ordering design.
- That the broker and database commit together in a single transaction.
- That consumers complete business processing as soon as the broker confirms publish.
- That events are always published within a fixed duration if the relay, broker, or infrastructure keeps failing.

The model usually targets **at-least-once delivery**: an event committed to the outbox continues to be retried for publication until the relay confirms it per policy. Because a crash can occur after the broker receives the message but before the relay marks the record as sent, the same event may be republished. Consumers need idempotency or deduplication.

## 3. Distinguishing Event Timing Milestones

The phrase "the event has been published" can be interpreted in multiple ways. When measuring reliability, each milestone must be named separately:

| Milestone | Meaning | Source of Evidence |
|---|---|---|
| `T_business_start` | Start of the business operation | Application trace/log |
| `T_db_commit` | Database commits the business transaction | DB transaction/commit metadata or application recording post-commit |
| `T_outbox_commit` | Outbox row becomes durable with the transaction | Database record and commit boundary |
| `T_relay_claim` | Relay acquires ownership to process the row | Lease/lock event or claim status |
| `T_publish_start` | Relay starts sending the message | Relay log/trace |
| `T_broker_ack` | Broker acknowledges receipt per its semantics | Producer confirmation/ack |
| `T_outbox_marked` | Outbox record is marked as published | Database update |
| `T_consumer_received` | Consumer receives the message | Consumer log/trace |
| `T_consumer_committed` | Consumer completes the business effect | Consumer transaction/ledger |
| `T_end_to_end` | Dependent journey reaches final outcome | Business state and synthetic check |

Two important latency intervals:

- **Outbox publish latency:** `T_broker_ack` minus `T_outbox_commit`.
- **End-to-end event processing latency:** `T_consumer_committed` minus `T_outbox_commit`.

You can also measure relay wait time, publish time to the broker, time spent in the broker, and consumer processing time. Do not use a single `published_at` timestamp to represent all milestones.

Exact database commit time is typically managed by the database. A timestamp recorded by the application before commit is only an intended time; the transaction may commit later or roll back. When precise measurement is needed, combine the time the application receives commit success with database metadata, broker metadata, and traces; document clock skew and time synchronization methods.

## 4. Overall Processing Flow

A typical outbox flow:

~~~text
Client
  |
  v
Business Service
  |
  | BEGIN TRANSACTION
  | update business tables
  | insert outbox event
  | COMMIT
  v
Database
  |                         |
  | business state          | outbox row
  |                         v
  |                    Outbox Relay
  |                         |
  |                         | publish
  |                         v
  |                    Message Broker
  |                         |
  |                         v
  |                      Consumer
  |                         |
  |                         | process + commit
  |                         v
  |                  Downstream State
~~~

The critical boundary is the database transaction. Business state and outbox row must commit or roll back together. The relay should only read committed rows. Consumers should only mark completion after their business effect has been durably persisted according to consumer semantics.

An API can return success immediately after the database commit if the contract only requires recording the business action and storing the event in the outbox. The API should not claim all downstream services have finished unless it waits for and verifies those outcomes.

## 5. Outbox Table Design

An outbox table typically has fields similar to:

~~~sql
CREATE TABLE outbox_event (
    event_id         VARCHAR(100) PRIMARY KEY,
    aggregate_type   VARCHAR(100) NOT NULL,
    aggregate_id     VARCHAR(150) NOT NULL,
    aggregate_seq    BIGINT,
    event_type       VARCHAR(150) NOT NULL,
    payload          TEXT NOT NULL,
    schema_version   INTEGER NOT NULL,
    occurred_at      TIMESTAMP NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    published_at     TIMESTAMP NULL,
    status           VARCHAR(20) NOT NULL,
    attempts         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMP NULL,
    last_error_code  VARCHAR(100) NULL
);
~~~

This is an illustrative structure. Data types, indexes, partitioning, and statuses must be adapted to the database and throughput. The payload can use JSON/JSONB or an appropriate binary schema.

Key fields:
- `event_id`: unique identifier, stable across all retries.
- `aggregate_id`: identifier of the business entity emitting the event.
- `aggregate_seq`: sequence number within an aggregate if ordering is needed.
- `event_type`: type of event.
- `payload`: event data or reference to data.
- `schema_version`: event schema version.
- `occurred_at`: when the business event occurred per application definition.
- `created_at`: when the outbox record was created.
- `published_at`: when the relay recorded broker confirmation of publish.
- `status`: relay status.
- `attempts`: number of publish attempts.
- `next_attempt_at`: next retry timestamp.
- `last_error_code`: normalized error code, avoiding sensitive data.

Not every field is necessary in every system. However, there must be enough information for retries, ordering, deduplication, latency observability, and investigating stuck records.

## 6. Writing Business State and Outbox in the Same Transaction

Conceptual example with Spring/JDBC:

~~~java
@Transactional
public Order createOrder(CreateOrderCommand command) {
    Order order = orderRepository.insert(command);

    OutboxEvent event = OutboxEvent.orderCreated(
        eventIdGenerator.newId(),
        order.getId(),
        order.getVersion(),
        order.toEventPayload()
    );

    outboxRepository.insert(event);
    return order;
}
~~~

Important conditions:
- Both repositories must participate in the same transaction manager and the same database transaction.
- Do not publish directly to the broker before the transaction commits.
- If the outbox insert fails, the business transaction must roll back.
- If the business update fails, the outbox row must not exist.
- The event payload must reflect the committed business state per the contract.

If the business table and outbox reside in two different databases, simply annotating two methods with `@Transactional` does not automatically make them atomic. You must verify the actual transaction manager, datasource, and propagation. A misconfiguration causing the outbox to write in a different transaction can recreate the dual-write gap.

If the event payload is built from an entity after an update, ensure the entity already has the final version and values to be emitted. Avoid emitting events containing pre-commit state or values not yet computed by the database.

## 7. Transaction Rollback and Outbox Atomicity

Cases to test at the transaction boundary:

| Scenario | Business State | Outbox Row | Expected Outcome |
|---|---|---|---|
| Business update succeeds, outbox insert succeeds, commit succeeds | Present | Present | Relay can publish the event |
| Business update fails before outbox | Not committed | Absent | No event emitted |
| Outbox insert fails | Rolled back | Absent | No new business state |
| Error before commit | Rolled back | Absent | No event |
| Commit succeeds, API response lost | Present | Present | Client retry does not create duplicate business entity/event |
| Process crashes after commit | Present | Present | Relay publishes event after recovery |

Rollback testing must verify database state and the outbox table directly. Checking only HTTP 500 is insufficient because an error can occur after the transaction has committed but before the response is sent.

For API retries after a lost response, use an idempotency key or unique business command ID to ensure repeated requests do not create two orders and two distinct events for the same business operation.

## 8. Polling Relay and Record Claiming

A polling relay periodically queries unpublished outbox rows, claims a batch of records, sends them to the broker, and updates their status. This approach is easy to implement, but contention must be handled when multiple relay instances exist.

A naive query selecting unpublished rows can cause multiple workers to read the same row. A safe claiming mechanism is needed, such as row-level locks, leases, or claim states with tokens.

Illustrative pseudo SQL:

~~~sql
SELECT event_id, aggregate_id, event_type, payload
FROM outbox_event
WHERE status = 'PENDING'
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

Syntax and semantics depend on the database. `SKIP LOCKED` does not behave identically across all DBMSs. Another design updates `claimed_by`, `lease_until`, and `claim_token` in a short transaction and then publishes outside the transaction.

Do not hold database row locks while waiting on slow network publishing if doing so causes lock contention or long-running transactions. A common pattern:
1. Claim a batch in a short transaction.
2. Commit the claim/lease status.
3. Publish outside the transaction.
4. Once the broker confirms, update status to published.
5. If the worker dies, the lease expires so another worker can reclaim it.

Claim leases need an expiry and a generation token so an old worker cannot overwrite the status of a new worker after the lease is reassigned. This is a fencing problem similar to distributed resource coordination.

## 9. Publish, Broker Acknowledgement, and Published State

The relay should only mark a row as published after receiving an acknowledgement matching the chosen semantics from the broker. "Sending a publish request" and "the broker durably received the message" are two different things.

Things to specify:
- Which acknowledgement mode the producer uses.
- Whether the broker acknowledges when the message is in memory or replicated/persisted.
- Whether producer idempotence or transactions are enabled.
- Whether a timeout means the broker did not receive it or the outcome is unknown.
- How message keys and partitions are selected.
- Whether the broker can acknowledge and then the relay loses connection before updating the database.

If the broker received the message but the acknowledgement is lost, the relay may retry and publish a duplicate. If the broker acknowledges and the relay crashes before updating `published_at`, the row remains pending and can be republished. This is why outbox typically provides at-least-once rather than end-to-end exactly-once delivery.

Do not mark as published merely because the producer API returned a future or registered a callback. You must wait for the actual confirmation result per the client library.

## 10. CDC Relay and the Transaction Log

Another approach is using Change Data Capture (CDC) to read outbox changes from the database transaction log, for example via a compatible connector. CDC can reduce polling and leverage commit order in the log, but it adds dependencies on the connector, replication slot/binlog/WAL retention, and checkpoints.

Points to test:
- The connector only emits committed rows.
- Offsets/checkpoints are stored and restored properly.
- Connector restarts do not skip events.
- Replaying from an old offset may produce duplicates, and consumers handle them safely.
- The transaction log is not retained indefinitely when the connector lags.
- Schema changes do not break the connector's ability to read.
- Initial snapshots do not unintentionally replay or miss data.
- Database failover does not lose or duplicate events outside defined semantics.

CDC does not eliminate the at-least-once problem. If the connector emits a message and crashes before checkpointing, it can re-emit it. Stable event IDs and consumer idempotency are required.

During database failover, verify the replication mode and commit durability. If a transaction was acknowledged to the client but failover loses data within the RPO window, the outbox row can be lost alongside the business update. That is a database durability risk, not purely a relay bug.

## 11. Event Ordering per Aggregate

Brokers typically guarantee ordering within a specific partition or key, not global ordering across all events. If multiple relay workers process in parallel, events for the same aggregate can be published out of order without coordination.

Example:
- Order version 1: `OrderCreated`.
- Order version 2: `AddressChanged`.
- Order version 3: `OrderCancelled`.

If `OrderCancelled` arrives before `AddressChanged`, the consumer may update state incorrectly or reject a valid event.

Ways to preserve order:
- Use `aggregate_id` as the message key so events for the same aggregate go to the same partition.
- Write a monotonically increasing `aggregate_seq` within the same transaction.
- Have the relay only publish the next event for an aggregate after the previous event is acknowledged.
- Partition by aggregate and use an appropriate consumer ordering model.
- Have consumers check sequences and handle gaps or duplicates per policy.

Global ordering is unnecessary if business logic only requires per-aggregate ordering. Enforcing global ordering reduces concurrency and throughput. Define the ordering contract before choosing an architecture.

## 12. Consumer-Side Idempotency and Deduplication

Consumers can receive the same event multiple times due to retries, replays, or failover. Idempotent processing means applying a repeated event does not alter the final business outcome unintentionally.

An inbox/deduplication table can store processed events:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer processes inside a database transaction:
1. Attempt to insert `(consumer_name, event_id)`.
2. On unique conflict, the event was already processed; skip repeating the effect.
3. If newly inserted, apply the business update.
4. Commit both the deduplication record and the business update in the same transaction.
5. Only ACK the message after the transaction commits per broker semantics.

If the deduplication record commits separately from the business update, a crash can create one of two dangerous states: the event is marked processed while the business update never committed; or the business update committed while the deduplication record is missing and event replay causes duplicate effects.

If the consumer subsequently calls an external system, the local transaction does not cover that side effect. You need a downstream idempotency key, a second outbox, or an appropriate reconciliation mechanism.

## 13. Event Schemas and Deployment Compatibility

Outbox records can outlive a single application version. Relays or consumers may process events generated by an old version after a new deployment completes.

Need to manage:
- Event type and schema version.
- Rules for backward/forward-compatible field additions.
- Handling missing fields or new enum values.
- Consumers supporting both old and new schemas during rolling deployments.
- Serializer versions and content types.
- Handling unparseable events.
- Schema registry retention, if applicable.

Do not change the semantics of an event type without versioning or a migration plan. A consumer that does not understand an event should not ACK it as processed. It can route the message to retry or dead-letter per policy, while alerting and preserving evidence.

## 14. Backlogs, Retries, and Poison Events

When the broker or consumer slows down, the outbox backlog grows. The relay can retry transient failures, but a record that persistently fails (poison event) can occupy slots or block ordering for an aggregate.

Policies must define:
- Retryable errors vs. permanent errors.
- Backoff, jitter, and max attempts.
- Next attempt time.
- Dead-letter or quarantine state.
- How to fix data/schema and replay safely.
- Whether skipping a failed event to unblock an aggregate is allowed.
- How to maintain order when an event is quarantined.
- Alerts based on oldest record age and backlog growth.

Do not delete failed records just to shrink the backlog. A dropped event can cause lost business changes at consumers. If there is a skip or tombstone operation, record an audit trail and specify how consumers converge.

Backlog age is often more useful than just counting rows. A queue of 10,000 events drained in seconds may be less severe than 20 critical events waiting for hours.

## 15. Measuring Publication Timing and Outbox Latency

To test event publication timing, record timestamps and measure each interval:

- Outbox age: time from outbox commit to relay claim.
- Publish duration: time from publish start to broker acknowledgement.
- Marking delay: time from broker acknowledgement to updating published state.
- Consumer lag: time from broker publish/record timestamp to consumer receive.
- Processing duration: time from consumer receive to consumer commit.
- End-to-end lag: time from business commit to business effect at the consumer.

Example event timestamps:
- `occurred_at`: 10:00:00.000.
- `outbox_committed_at`: 10:00:00.025.
- `broker_acked_at`: 10:00:00.180.
- `consumer_received_at`: 10:00:00.240.
- `consumer_committed_at`: 10:00:00.310.

In this example, outbox-to-broker lag is 155 ms; end-to-end from outbox commit to consumer commit is 285 ms. Metrics must use reliable, synchronized timestamps. If the database, relay, broker, and consumer have clock skew, timestamp subtraction can be inaccurate or negative. Prefer measuring elapsed time within the same process where possible while monitoring clock synchronization.

Do not confuse `occurred_at` with commit time. An event can be constructed inside a transaction before committing; if the transaction stays open for a long time, the gap between `occurred_at` and commit is large. Name fields clearly according to their meaning.

## 16. SLIs/SLOs for Outbox and Event Pipelines

Separate SLIs can be defined:

| SLI | Measurement | Meaning |
|---|---|---|
| Outbox persistence success | Ratio of business transactions needing events that have an outbox row committed together | No lost publication intent |
| Publish completion ratio | Ratio of committed events acknowledged by the broker within the window | Relay capacity |
| Outbox age | Age of oldest pending record or percentile | Backlog and publication delay |
| Publish latency | Outbox commit to broker ack | Publication delay |
| Consumer processing latency | Broker publish/receive to consumer commit | Effect latency |
| Duplicate rate | Ratio of event IDs received repeatedly | Retry/replay behavior |
| Ordering violation | Number of inverted aggregate sequences or unresolved gaps | Ordering correctness |
| End-to-end completion | Ratio of downstream business actions completed on time | User/business outcome |

SLOs must state the window, denominator, event type scope, and how quarantined events are treated. For example, "99% of events committed by consumers within 30 seconds" must clarify whether measurement starts at outbox commit or broker ack.

Do not use average latency alone. p95/p99 and oldest pending age reveal long tails. Break down metrics by event type or priority when needed, but avoid unbounded labels like event ID.

## 17. Fault Injection Scenarios: Crashing at Critical Boundaries

Fault injection should target windows that can create uncertain states.

| Crash Point | Possible State | Expected Outcome After Recovery |
|---|---|---|
| Before business commit | No business update, no outbox | No event emitted |
| After outbox insert, before commit | Transaction not committed | Event not relayed |
| Immediately after commit | Business state and outbox exist | Relay publishes event after restart |
| After claim, before publish | Row is leased/claimed | Lease expires or claim is recovered |
| During publish, uncertain if broker received | Publish outcome unknown | Retry may create duplicate; consumer is idempotent |
| After broker ack, before mark published | Broker has event, row still pending | Relay may republish; dedup handles it |
| After mark published | Row recorded as published | Not republished unless intentional replay |
| Consumer receives, before business commit | Message not yet ACKed prematurely | Broker redelivers; consumer reprocesses safely |
| Consumer commits, before ACK | Business state changed, broker may redeliver | Inbox/dedup prevents duplicate effects |

Each run should use a distinct run ID, event ID, and aggregate ID. Log fault requested, fault confirmed, process restart, and fault removed. Do not just kill a process and glance at logs; reconcile database, broker, and consumer state.

## 18. Testing Broker Outage and Relay Recovery

A basic scenario:
1. Generate a steady workload creating business operations and outbox events.
2. Record baselines for outbox age, publish latency, and consumer lag.
3. Block relay connectivity to the broker or make the broker reject publishes in the test environment.
4. Verify business transactions still commit alongside outbox rows if the contract allows intake.
5. Observe retries, backoff, attempts, and backlog age.
6. Verify the relay does not mark records as published without broker acknowledgement.
7. Restore the broker.
8. Monitor the relay draining the backlog in a controlled manner.
9. Verify consumers complete and no events are lost.
10. Reconcile business state against events and downstream state.

Pass criteria:
- Business state and outbox rows remain consistent.
- Pending rows are not deleted or mislabeled.
- Retries are bounded and do not cause a request storm.
- The backlog drains within the defined recovery objective.
- Duplicates are handled safely by consumers.
- Event ordering per aggregate is preserved.
- No events are lost and no downstream state is corrupted.

If a broker outage outlasts retention or disk capacity, test admission control. The system may need to reject new operations when it can no longer safely store outbox records or the database nears full capacity.

## 19. Testing Database Failover and RPO

The outbox depends on the durability of the database storing business state. During database failover, verify that acknowledged transactions persist in accordance with the RPO and replication policy.

Scenario:
1. Write a set of transactions with event IDs and commit markers.
2. Confirm clients receive commit success.
3. Trigger database failover per test procedure.
4. Connect the relay to the new primary.
5. Reconcile business rows and outbox rows for the same transactions.
6. Verify no business state exists without its outbox row, and no outbox row exists without its business state.
7. Measure lost transactions against the defined RPO limit.
8. Start the relay and verify events are published.
9. Reconcile consumer state and duplicates.

If database replication is asynchronous, a transaction acknowledged by the primary may not yet exist on the replica at failover time. Data loss depends on durability mode and RPO. The outbox cannot recover a transaction lost by the database; business updates and outbox rows typically disappear together if they were in the same transaction. The conclusion must state the observed RPO and whether acknowledged commits were lost.

## 20. Testing Relay Failover and Multiple Workers

When multiple relay instances exist, prevent two workers from processing the same row uncontrollably. Even with proper claiming, duplicates can still occur at the broker ack / database update boundary.

Cases:
- Two relays start simultaneously and claim the same batch.
- The relay owner crashes while its lease is active.
- The lease expires while the old worker is still running.
- The old worker publishes after the new worker has already claimed the row.
- Database connection drops after broker ack.
- Relay restarts with an in-flight batch.
- A slow worker holds claims long enough to grow the backlog.
- Autoscaling scales relay instances up/down under high load.

Pass criteria:
- Claim/lease prevents invalid concurrent processing.
- Fencing tokens or owner validation prevent an old worker from updating state after losing ownership.
- Duplicate publishes are handled at consumers.
- No records are lost on relay restart.
- Throughput and backlog remain stable as worker count changes.
- Event ordering per aggregate is not broken.

Do not hold long database locks during publishing if that increases transaction duration and lock contention. Verify the exact claiming mechanism for the specific database.

## 21. Consumer Lag, Redelivery, and Poison Event Handling

An event acknowledged by the broker can still wait a long time before a consumer processes it. Monitor consumer lag, partition lag, queue depth, and oldest message age.

Tests:
- Stop consumers while the relay continues publishing.
- Restart consumers mid-message processing.
- Have consumers take longer than the visibility/ack deadline.
- Send an event with an invalid schema.
- Break a consumer's downstream dependency.
- Have the consumer commit to the database successfully, but drop the ACK.
- Have the consumer receive duplicates after replay.

Pass criteria:
- Unprocessed messages are redelivered per semantics.
- Consumers do not ACK before effects are durable.
- Inbox/dedup protects side effects from duplicates.
- Poison events are quarantined/dead-lettered with an audit trail.
- Held-back events do not break critical ordering without an explicit policy.
- After recovery, consumer lag returns within threshold and downstream state converges.

## 22. Retention, Cleanup, and Operating Large Outboxes

The outbox can grow continuously if the relay is slow or cleanup fails. Large tables inflate indexes, backups, replication lag, and query times. A retention policy aligned with audit, replay, and investigation needs is required.

Points to define:
- How long published records are retained.
- How long failed/quarantined records are retained.
- Whether to archive before deleting.
- Batch cleanup vs. partition drops.
- Whether cleanup contends with the relay.
- Whether to keep full payloads or metadata only after publishing.
- Whether replays come from the outbox or from the broker/archive.
- How deletion complies with retention and privacy policies.

Do not delete pending events simply for aging out. Pending records may be the only evidence of a business change that must be emitted. For permanently failed records, use quarantine and an audited handling procedure.

Testing cleanup under load:
- Relay reading while cleanup runs.
- Newly published records transitioning state concurrently with cleanup.
- Batch cleanup crashing midway.
- Partition archiving and retention not losing unpublished records.
- Indexes and query plans remaining performant as the table grows large.

## 23. End-to-End Example: Creating an Order and Emitting `OrderCreated`

Suppose the Order service saves orders in its database and needs to emit `OrderCreated` to Inventory and Notification.

### On Order Creation

1. Client sends `CreateOrder` with an idempotency key.
2. Service opens a transaction.
3. Inserts order in `CREATED` status.
4. Inserts outbox row with event ID, aggregate ID, and sequence.
5. Commits transaction.
6. API returns order ID and recorded status.

At step 5, order and outbox must be durable together. The API can return success if the contract only requires creating the order and storing the publication intent.

### When the Relay Publishes Events

1. Relay claims outbox row.
2. Serializes event per schema version.
3. Publishes with message key set to order ID.
4. Waits for broker acknowledgement.
5. Updates published status and timestamp.
6. Records publish latency and attempts metrics.

### When Consumers Process

1. Inventory consumer receives `OrderCreated`.
2. Checks event ID in inbox/dedup table.
3. Reserves stock by order ID.
4. Commits inventory update and processed event in the same transaction.
5. ACKs the message.
6. Notification consumer processes independently per its idempotency policy.

### On Failure

If the relay crashes after broker ack but before marking published, the event may be republished. The consumer must not reserve stock twice. On a broker outage, the outbox backlog grows, yet committed orders retain durable events to publish later. If database failover loses commits beyond RPO, document that both business transactions and outbox records are affected per durability semantics.

### Pass Criteria

- Every committed order has its required event in the outbox.
- No events exist for rolled-back transactions.
- All pending events are published after recovery.
- Duplicates do not create unintended reservations or notifications.
- Per-order event ordering is maintained.
- Publish and consumer latencies stay within SLO.
- Order, inventory, and event ledgers converge after recovery.

## 24. Evidence Set and Test Report

A report must link business transactions, outbox, broker, and consumers using stable identifiers.

Collect:
- Run ID, event ID, aggregate ID, and aggregate sequence.
- Business transaction ID or command ID.
- Transaction start/commit/rollback timestamps.
- Outbox row status, attempts, claim owner, and lease.
- Publish start, broker ack, and published update.
- Broker partition/offset or message reference.
- Consumer receive, dedup result, and commit.
- Post-processing downstream business state.
- Outbox backlog count, oldest age, and publish latency.
- Consumer lag, retry, and dead-letter count.
- Database failover timeline, replication lag, and RPO evidence.
- Fault requested/confirmed/removed.
- Logs, traces, and metrics sharing the same time window.

The report must distinguish:
- **Persisted:** business state and outbox committed.
- **Published:** broker acknowledged per producer configuration.
- **Consumed:** consumer received.
- **Applied:** consumer business effect committed.
- **Reconciled:** final states across systems verified against each other.

Do not call an event complete end-to-end simply because it has `published_at`. Nor should receiving a message at the consumer be treated as applying the business effect.

## 25. Transactional Outbox Testing Completion Checklist

- [ ] Business update and outbox insert share the same database transaction.
- [ ] Transaction rollback leaves no partial business state or event.
- [ ] Event IDs remain stable across all retries.
- [ ] Relay only claims committed records.
- [ ] Claim/lease and multiple workers do not cause conflicting status updates.
- [ ] Relay only marks published after valid broker acknowledgement.
- [ ] Crash after broker ack is tested and duplicates are handled.
- [ ] Consumer dedup and business update share a transaction where possible.
- [ ] ACK occurs only after effects are durable per contract.
- [ ] Per-aggregate ordering and sequence are verified.
- [ ] Broker outage creates a bounded backlog and recovers cleanly.
- [ ] Database failover is evaluated against durability and RPO.
- [ ] Relay failover and lease expiry do not lose events.
- [ ] Consumer lag, poison events, and dead-letters are observed.
- [ ] Retention/cleanup never deletes pending events.
- [ ] Publish latency and end-to-end processing latency meet SLO.
- [ ] Evidence distinguishes persisted, published, consumed, and applied.

The transactional outbox protects the link between business changes and the intent to emit events by storing them in the same database transaction. Because the relay and broker handle delivery post-commit, retries and duplicate handling must be expected and designed for. When commit, publish, consume, and apply milestones are measured separately; when crashes, broker outages, database failovers, and relay failovers are tested; and when consumer state is reconciled after recovery, teams can prove that events are not lost within the committed durability scope and that publication latency stays within SLO.
