# Reconciling Received Messages Against Completed Business Operations

## Lesson Objectives

In event-processing systems, the number of messages delivered by a broker to consumers does not equal the number of completed business operations. One message may be delivered multiple times; multiple messages may jointly describe one business operation; one message may spawn many subtasks; or a business operation may complete only after multiple messages from different sources are processed. Consumers might also acknowledge messages before business side effects commit, or commit data yet lose connectivity before acknowledging. Comparing raw received message counts against successful response counts misses incomplete operations, double-counts retries, overlooks quarantined messages, or leaves side effects unreconciled.

This lesson explains how to construct verifiable reconciliation between received messages and completed business operations. It emphasizes defining counting units, modeling relationships between messages and business operations, lifecycle states, deduplication and idempotency rules, handling retries/replays/DLQs, selecting authoritative data sources, and reconciling accepted operations with final outcomes. The objective is to ensure every business request is fully accounted for: properly completed, terminally failed, cancelled, pending, or unknown.

After this lesson, you will be able to:

- Distinguish message delivery, message receipt, broker acknowledgement, and business completion.
- Identify message IDs, event IDs, correlation IDs, idempotency keys, and business operation IDs.
- Explain one-to-one, one-to-many, and many-to-one relationships between messages and business operations.
- Design states and counts that avoid double-counting retries or redeliveries.
- Reconcile accepted, completed, rejected, failed, pending, expired, and unknown operations.
- Handle fan-out, fan-in, batching, event aggregation, and multi-step workflows.
- Protect outcomes using inbox/outbox, transaction boundaries, and idempotency.
- Reconcile late messages, DLQs, replays, poison messages, and partition lag.
- Build repeatable reconciliation queries, invariants, and reports.
- Evaluate data, resources, SLIs/SLOs, and recovery times in fault tests.

## 1. Why Reconcile Messages Against Business Operations?

Message brokers manage message transport. Applications manage the business meaning of messages. The two layers have distinct lifecycles and counting units.

For example, an order-intake system records requests in an API and emits `OrderRequested`. Consumers receive the message, check inventory, reserve stock, call a payment service, update the order, and emit `OrderConfirmed`. Along the way:

- The broker may deliver `OrderRequested` multiple times if consumers finish yet fail to commit acknowledgements.
- Consumers may receive and record the message in an inbox without completing business processing.
- One message may spawn multiple reservations or notification tasks.
- The payment provider may have executed the transaction even if the response timed out.
- The order may sit in `PENDING` or `PAYMENT_UNKNOWN`, not completed.
- Consumers may ack messages after merely enqueuing internal jobs while business work remains pending.
- A message may route to a dead-letter queue yet still require a final outcome or operational decision.

Therefore, “100,000 messages received” does not prove 100,000 completed orders. Messages must be linked to business operations and their final states.

### 1.1 Four Concepts to Separate

| Concept | Meaning | Common Evidence |
|---|---|---|
| Message delivered | Broker delivers message to consumer | Delivery tag, offset, partition, receive logs |
| Message received/recorded | Application received and recorded message per contract | Inbox/receipt record, message ID |
| Message acknowledged | Consumer confirmed with broker per broker semantics | Ack/commit offset, consumer offset |
| Business operation completed | Business outcome reached a valid terminal state | Business record, transaction ID, invariants, external confirmation |

A message may be acked before the business operation finishes if a consumer acks after handing off work to a downstream queue. That can be valid if the current layer's contract is strictly “durably handed off.” Reconciliation must then continue on the downstream queue; never report the end-to-end business operation as completed yet.

Conversely, a business transaction may commit before the consumer acks. The broker will redeliver the message, and consumers must detect the repeat to avoid creating a second side effect.

### 1.2 Defining “Completed” in Business Terms

Completion states must be defined before measuring. Examples:

- Orders: order record committed, required preconditions verified, status reached `CONFIRMED`.
- Payments: provider confirmed outcome and internal payment ledger matches.
- Notifications: provider accepted delivery request per contract; does not necessarily mean the recipient read the email.
- Data sync: target record updated to required version/watermark.
- Reports: artifact generated, durably stored, and verifiable.

Avoid a generic `SUCCESS` status if it means different things at different stages. Distinguish “message handled”, “operation accepted”, “side effect submitted”, and “business completed”.

## 2. Defining Counting Units and Identifiers

Wrong counting units are the most frequent cause of reconciliation discrepancies. Before writing queries, clarify IDs and relationships.

### 2.1 Identifier Types

| ID | Scope | Purpose |
|---|---|---|
| `message_id` | One specific message | Identifies message across deliveries/retries |
| `event_id` | One emitted logical event | Deduplicates the same event |
| `business_operation_id` | One business request | Counts a business operation once |
| `idempotency_key` | One operation intent from client or producer | Prevents duplicate side-effect execution |
| `correlation_id` | One user journey or related chain | Links logs/traces across services |
| `causation_id` | Message/event triggering the current event | Traces origin |
| `delivery_attempt_id` | One broker delivery attempt | Separates redeliveries |
| `batch_id` | One group of work | Reconciles batches and items |
| `child_operation_id` | One subtask | Tracks fan-out or workflows |

Never use `message_id` as a business key if multiple messages can represent the same operation. Nor should `correlation_id` serve as an idempotency key if one correlation covers multiple independent operations.

### 2.2 One Message Can Map to Many Operations

For instance, a `BulkImportRequested` message contains 500 records. Consumers may create 500 child business operations. Counting messages alone shows 1 message received for up to 500 business outcomes. Maintain a mapping table from `message_id` or `batch_id` to each `child_operation_id`.

### 2.3 Many Messages Can Map to One Operation

For instance, an order requires `InventoryReserved`, `PaymentAuthorized`, and `AddressValidated`. Each event comes from a different service. The operation completes only once all mandatory prerequisites are met. Never count three messages as three completed orders.

### 2.4 Duplicate Messages Are Not Duplicate Operations

Brokers may deliver the same message multiple times. If `message_id` stays constant, those are multiple delivery attempts of one logical message. If a producer retries publishing and mints a new message ID for the same business intent, `business_operation_id` or `idempotency_key` links them to the same operation.

Reconciliation must report separately:

- delivery attempt count;
- unique message ID count;
- unique event ID count;
- unique business operation count;
- operations with multiple deliveries or events;
- actual side-effect count.

## 3. Message and Business Operation Lifecycle Models

Explicit state models prevent treating every received message as completed work.

### 3.1 Message Lifecycle

A message may move through:

1. `PUBLISHED`: producer emitted message.
2. `AVAILABLE`: broker stored and queued for delivery.
3. `DELIVERED`: broker delivered to consumer.
4. `RECEIVED`: consumer recorded message.
5. `PROCESSING`: consumer actively executing.
6. `ACKNOWLEDGED`: broker received acknowledgement or offset commit.
7. `RETRIED`: message redelivered or retried per policy.
8. `DEAD_LETTERED`: message routed to DLQ.
9. `EXPIRED`: message passed retention/deadline per policy.
10. `DISCARDED`: message dropped per audited decision.

States vary by broker. For example, Kafka uses offset commits rather than individual message acks in the manner of some queues. Models must reflect actual semantics.

### 3.2 Business Operation Lifecycle

An operation may have:

- `REQUESTED`: business request created.
- `ACCEPTED`: system accepted processing responsibility per contract.
- `PENDING`: waiting on steps or dependencies.
- `IN_PROGRESS`: actively executing.
- `COMPLETED`: completion criteria satisfied.
- `FAILED_FINAL`: terminal failure, no further automatic retries.
- `REJECTED`: refused upfront before acceptance.
- `CANCELLED`: validly cancelled.
- `EXPIRED`: missed deadline and handled per policy.
- `UNKNOWN`: final outcome undetermined.
- `COMPENSATING` / `COMPENSATED`: executing or finished compensating prior side effects.

Not every operation needs every state. What matters is clear transition rules and definitions.

### 3.3 Distinguishing Accepted from Completed

`ACCEPTED` typically means the system durably persisted the request or message and will continue processing. It does not mean the business operation is finished.

For example, an API returns 202 Accepted after writing to an outbox. Until consumers process it, the operation stays `PENDING`. Reports must display accepted counts and completed counts separately, along with pending operation ages.

## 4. Cardinality Relationships Between Messages and Operations

Before reconciling counts, establish each flow's cardinality.

| Relationship | Example | Counting Rule |
|---|---|---|
| One message → one operation | Order confirmation event | One unique operation ID |
| One message → many operations | Bulk import or batch | Count each child operation per manifest |
| Many messages → one operation | Workflow needing multiple prerequisites | Count operation once all prerequisites complete |
| One operation → many messages | Single order emitting multiple events | Count one operation, track events separately |
| Many messages → many operations | Fan-out by tenant/partition | Use mappings and business keys |
| Message creating no operation | Telemetry, invalid event, control message | Classify separately; never add to business accepted |
| Operation with no message | Created directly via API/database | Scope separately in reconciliation |

### 4.1 Fan-Out

One incoming message may spawn N child operations. Persist a manifest or mapping specifying expected child counts. When reconciling:

\[
N_{\text{expected children}} =
N_{\text{completed}} +
N_{\text{failed final}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

Groups must be mutually exclusive within the same batch. If children can be cancelled or skipped, add explicit states and reasons.

### 4.2 Fan-In

An operation may await multiple events. For instance, a shipment completes only after confirmations from warehouse, carrier, and payment systems. Track received prerequisites, missing prerequisites, and workflow deadlines.

Do not mark completed solely because the chronologically last message arrived; verify every business condition and each source's version.

### 4.3 Aggregation and Coalescing

Some messages updating the same entity may be merged. For example, multiple `CacheRefreshRequested` events for the same key may coalesce into one latest refresh. Here, receiving more messages than executions is expected behavior.

Document coalescing policies and record which messages were covered by the merged execution. Never classify that difference as lost messages when evidence shows requests merged per contract.

## 5. Building Reconciliation Invariants

Reconciliation needs equations or validation rules whose violations pinpoint specific discrepancies.

### 5.1 Accepted Operations Balance

Over a defined scope and closed measurement window, accepted operations must partition into terminal or in-progress states:

\[
N_{\text{accepted}} =
N_{\text{completed}} +
N_{\text{failed-final}} +
N_{\text{cancelled}} +
N_{\text{expired}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

Key constraints:

- Each operation ID is counted exactly once.
- State buckets are mutually exclusive at snapshot time.
- Count only operations accepted per contract.
- `PENDING` and `UNKNOWN` must never be folded into completed.
- `REJECTED` normally falls outside accepted; report separately.
- Compensated operations require explicit rules determining final status.

This equation does not require every operation to finish immediately. It ensures every accepted operation is accounted for.

### 5.2 Message Receipt Balance

At the logical message level, classify unique recorded messages:

\[
N_{\text{unique received}} =
N_{\text{business-linked}} +
N_{\text{control}} +
N_{\text{invalid}} +
N_{\text{ignored-by-policy}} +
N_{\text{unclassified}}
\]

`business-linked` are messages linked to one or more operations. `control` are heartbeats or control events. `invalid` are malformed messages. `ignored-by-policy` are messages intentionally filtered per rules. `unclassified` must be investigated and never omitted from reports.

When one message can spawn multiple operations, total operations cannot be compared directly against total messages.

### 5.3 Publish and Consume Balance

At the event level, compare:

- events producers wrote to outbox;
- events publishers confirmed published;
- messages broker stored/delivered;
- unique message IDs consumers recorded in inbox;
- processed events;
- pending, retried, and DLQ events.

Do not expect these counts to match at any instant due to latency, retries, retention, and fan-out. Use watermarks or sufficiently aged windows to reconcile. Classify every discrepancy by state rather than reporting a raw subtraction.

### 5.4 Never Sum Overlapping Buckets

A single message can be both delivered multiple times and processed once. Adding delivery counts to completed counts double-counts the same message. Ensure each table measures one entity type:

- delivery attempt;
- logical message;
- business operation;
- side effect;
- child operation.

Use `COUNT(DISTINCT business_operation_id)` for operations when needed; never run `COUNT(*)` across multi-table joins without verifying cardinality.

## 6. Authoritative Data Sources

Different sources answer different questions. Broker metrics report offsets or deliveries, yet cannot prove a payment cleared. Consumer logs may print “processed” before transactions commit.

### 6.1 Sources by Layer

| Question | Preferred Source |
|---|---|
| Which events did producers create? | Transactional outbox or producer event ledger |
| Did broker accept/store events? | Broker metadata, publish confirmations, offsets |
| Which messages did consumers receive? | Inbox/receipt ledger, consumer offsets, and delivery metadata |
| Was the operation accepted? | Business operation table or durable command record |
| Did the operation complete? | Authoritative business datastore |
| Did external side effects occur? | External transaction reference, provider API/reports |
| Which messages need reprocessing? | Retry/DLQ ledger, offsets/watermarks |
| How far has data synced? | Version, sequence, watermark, or replication position |

Authoritative sources must be designated per business domain. For example, the payment provider is authoritative for external settlement, while the internal ledger is authoritative for internal accounting. Both must be reconciled.

### 6.2 Never Use Logs as the Sole Ledger

Logs help diagnose issues yet are not always durable or complete. Logs may be sampled, rotated, lost in outages, or emitted prior to commit. Use durable ledgers/state tables for counting; use logs/traces to explain discrepancies.

### 6.3 Snapshots and Consistency Boundaries

When querying multiple tables or systems, data shifts mid-query. Counting operations at T1 and messages at T2 creates artificial discrepancies.

Use:

- consistent database transaction snapshots;
- event-time watermarks;
- pinned broker offsets;
- batch/run IDs;
- per-partition high-water marks;
- cutoff timestamps with allowed lateness;
- reconciliation snapshot IDs.

Document snapshot timestamps and scope. Where sources lack a shared snapshot, account for skew and mark insufficient-data items as `PENDING`.

## 7. Idempotency, Deduplication, and Redelivery

Messaging systems typically provide at-least-once delivery or similar semantics. Consumers must tolerate receiving the same message repeatedly.

### 7.1 Delivery Attempts Are Not New Operations

A message may be redelivered due to:

- consumer crash before ack;
- ack/offset commit failure;
- dropped network response;
- visibility timeout expiration;
- partition rebalance;
- worker restart;
- retry policy returning the message to queue.

Counting every receipt as a new operation inflates counts. Track `delivery_attempt` separately and keep message/event IDs stable across redeliveries when supported by the broker.

### 7.2 Inbox Pattern

The inbox persists processed or recorded message IDs inside the same transaction as business updates wherever possible. Unique constraints on message ID/event ID detect duplicates.

General flow:

1. Consumer receives message.
2. Open database transaction.
3. Insert message ID into inbox with unique key.
4. If key exists, detect duplicate and skip side effects.
5. If new, apply business changes.
6. Write operation status and outbox events if needed.
7. Commit transaction.
8. After commit, ack/commit offset per broker semantics.

If the transaction rolls back, both inbox and business updates roll back. If commit succeeds yet ack fails, redelivery hits the inbox record and avoids repeating side effects.

Inbox retention must span retry/replay windows. Purging deduplication records too early allows older messages to be reprocessed as new.

### 7.3 Business-Operation Idempotency

Message IDs only deduplicate identical messages. Producers may emit two distinct message IDs for the same request. That requires a unique business operation ID or idempotency key.

For example, a client sends a payment request with key `pay-req-742`. If it times out and retries, both requests must resolve to the same operation. The database needs unique constraints or equivalent mechanisms to create only one payment operation.

### 7.4 Exactly-Once Is Not a Default Assumption

A broker may provide exactly-once within specific technical limits, yet side effects across databases, HTTP providers, or multiple systems rarely share one transaction automatically. Practical designs assume duplicates can occur and protect via idempotency, inbox/outbox, transaction boundaries, and reconciliation.

## 8. Acknowledgements and Transaction Boundaries

Ack timing dictates whether messages can be redelivered and whether the broker assumes consumers finished.

### 8.1 Ack Before Commit

If a consumer acks before committing the business transaction, a crash after ack and before commit stops broker redelivery while business state remains unsaved. This risks losing work.

Avoid early acks unless the message was durably handed off to another queue or ledger and the consumer's contract is purely responsibility transfer.

### 8.2 Commit Before Ack

If the business transaction commits yet the consumer crashes before ack, the broker may redeliver. This is why inbox/idempotency is essential to prevent duplicate side effects.

### 8.3 Ack After Enqueuing Downstream Work

A consumer may receive a message, persist a durable job into a downstream database/queue, and ack the original message. In that case:

- the original message completed at the transfer boundary;
- the business operation may remain pending;
- the downstream queue continues the reconciliation chain;
- business completion must not be counted at the first consumer.

Each tier requires its own completion contract.

### 8.4 Kafka Offsets and Queue Acknowledgements

In Kafka, committing an offset signals the consumer processed up to that partition position. Committing too early risks skipping unprocessed records; committing too late causes redeliveries on restart. Under parallel processing, avoid committing past earlier incomplete records when ordering semantics apply.

For per-message acknowledgement brokers, specify ack, nack, requeue, and visibility timeout semantics. Never apply a blanket rule ignoring broker differences.

## 9. Fan-Out, Fan-In, and Multi-Step Workflows

For workflows, business completion typically depends on multiple messages and multiple side effects.

### 9.1 Fan-Out with Manifests

When one message creates N child operations, store a manifest:

- parent operation ID;
- batch ID;
- expected child count;
- child operation IDs or deterministic ID rules;
- per-child status;
- completed/failed/pending/unknown totals;
- creation timestamp and deadline.

Mark the parent completed only when aggregation criteria pass. If partial success is allowed, track succeeded and failed child counts explicitly rather than a single boolean.

### 9.2 Fan-In and Correlation

When multiple messages converge onto one operation:

- use correlation/business operation IDs;
- track received prerequisites;
- check event versions and causation;
- handle late or out-of-order arrivals;
- enforce workflow deadlines;
- emit completion state once all conditions hold.

Never assume messages arrive in publish order when brokers or multiple partitions lack global ordering.

### 9.3 Sagas and Compensation

A saga may span multiple steps committing in separate services. If the final step fails, compensation may execute. Thus, messages having been processed does not mean the business operation succeeded.

Track separately:

- completed steps;
- pending steps;
- failed steps;
- requested compensations;
- completed compensations;
- final saga status.

Never count compensation as a new business operation. It is part of the original operation's lifecycle.

### 9.4 Partial Completion

If workflows permit partial success, define a `PARTIALLY_COMPLETED` state and acceptance criteria. Reports must show succeeded, failed, and unprocessed item counts. Never merge partials into fully completed.

## 10. Batching, Aggregation, and Mixed Message Types

A batch may use one message for the whole lot or one message per item. Reconciliation must rely on manifests.

### 10.1 One Message Containing Multiple Items

Record:

- batch ID;
- input item count;
- valid item count;
- rejected item count;
- accepted item count;
- completed/failed/pending item counts;
- duplicate item count;
- input checksum or aggregate totals.

When batches process item-by-item, the batch message cannot be marked completed merely because the worker parsed the payload. Persist per-item outcomes.

### 10.2 Multiple Messages Combined into One Batch

When consumers group messages for bulk processing, record the message IDs or offset range in the batch. Once the batch commits, every member message needs a matching status. On partial batch failure, identify which items are safe to retry.

### 10.3 Filtering and Business Rules

A message may be skipped intentionally because of tenant mismatch, stale version, or obsolescence. Classify it as `IGNORED_BY_POLICY` with a reason code and evidence. Never count filtered messages as business completions unless contracted.

Invalid messages must be recorded, quarantined, or routed to DLQ. Never silently drop messages and leave reconciliation reporting shortages.

## 11. Retries, DLQ, Replay, and Late Messages

Retry flows make received message counts exceed logical counts and stretch completion times.

### 11.1 Bounded Retries

Log each attempt separately while preserving operation ID. Track:

- attempt count;
- retry reason;
- retry timestamp;
- backoff;
- dependency/error category;
- deadline;
- final outcome.

Retries suit transient errors only. Validation or schema incompatibility errors belong in quarantine rather than infinite retries.

### 11.2 Dead-Letter Queues

A message entering DLQ does not automatically mean the operation failed terminally. DLQ only indicates automated processing stopped per policy. Determine:

- whether the message carries a business operation ID;
- DLQ reason;
- whether repair and replay are possible;
- whether partial side effects already occurred;
- who is authorized to replay;
- whether replay enforces idempotency and audits;
- when to mark `failed-final` or `cancelled`.

Report DLQ counts, oldest age, and affected operations separately. Never count DLQ messages as business failures before evaluating lifecycle state.

### 11.3 Replay

Replays occur during broker recovery, backfills, consumer bug fixes, or manual interventions. Each replay needs a run ID and reason. When replaying identical events, consumers must recognize prior execution or identify intentional reprocessing.

Never delete inbox/deduplication records just to force replays through. For intentional reprocessing, use distinct processing versions or replay namespaces and specify which side effects may repeat.

### 11.4 Late Arrivals and Watermarks

Messages can arrive late due to retries, networks, or upstream outages. Time-windowed reconciliation needs allowed lateness. Never close an insufficiently aged window as missing messages.

Use:

- event timestamp;
- processing timestamp;
- partition offset/watermark;
- deadline;
- late-arrival window;
- reconciliation statuses `PROVISIONAL` and `FINAL`.

Document which windows are closed and why. If late messages arrive after closure, issue an audited reconciliation adjustment rather than silently editing historical numbers.

## 12. Practical Reconciliation Procedure

A good process produces an actionable list of specific operations to investigate, not just a net count discrepancy.

### 12.1 Step 1 — Lock Scope

Define:

- test run or batch ID;
- topic/queue and consumer group;
- event-time and processing-time windows;
- partitions and offsets/watermarks;
- tenants or operation types;
- producer/consumer versions;
- fault window;
- deadlines and allowed lateness.

Never compare two datasets spanning different scopes.

### 12.2 Step 2 — Select Authoritative Sources

Identify where each record lives:

- received logical messages;
- accepted operations;
- final business states;
- external side effects;
- retries/DLQ/replays;
- watermarks and offsets.

Record sources and snapshot timestamps. Mark un-synced sources as provisional.

### 12.3 Step 3 — Normalize IDs and Deduplicate Deliveries

Normalize business operation IDs, event IDs, and message IDs. Count delivery attempts separately. Use unique keys or deduplication ledgers to distinguish:

- same message delivered repeatedly;
- producer republishing same operation under new message IDs;
- multiple valid events belonging to one operation;
- distinct events sharing a correlation ID.

Never deduplicate solely by payload hash when independent operations can share identical payloads.

### 12.4 Step 4 — Classify Operations

For every unique accepted operation, assign one snapshot status:

- `completed`;
- `failed-final`;
- `rejected` (if never accepted, report separately);
- `cancelled`;
- `expired`;
- `pending`/`in-progress`;
- `unknown`;
- `compensating`/`compensated`;
- `partial` if permitted by domain.

Each status requires a reason code, timestamp, and evidence source.

### 12.5 Step 5 — Find Discrepancies

Generate lists of:

- received messages lacking business operations;
- accepted operations lacking associated messages;
- operations pending past deadline;
- unknown operations past timeout;
- DLQ messages carrying partial side effects;
- completed operations with unacked messages;
- acked messages whose downstream operations remain incomplete;
- duplicate business operations;
- missing events or child operations.

Each item needs an ID for investigation and remediation.

### 12.6 Step 6 — Remediate and Re-Verify

Actions may include:

- waiting for messages within allowed lateness;
- safe retries;
- controlled replays;
- updating states after external provider lookups;
- executing compensations;
- marking `failed-final` per rules;
- repairing mappings or data;
- quarantining broken messages;
- opening incidents for data loss or duplicate side effects.

After remediation, rerun reconciliation under the same snapshot policy and record adjustments. Never manually tweak report totals just to force balances to match.

## 13. Example Queries and Data Structures

The examples below illustrate ledger tables for reconciliation. Adjust table names and syntax for your database.

### 13.1 Simple Data Model

~~~sql
CREATE TABLE message_inbox (
    message_id        VARCHAR(200) PRIMARY KEY,
    event_id          VARCHAR(200),
    business_operation_id VARCHAR(200),
    received_at       TIMESTAMP NOT NULL,
    processing_state  VARCHAR(40) NOT NULL,
    delivery_attempts INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE business_operation (
    business_operation_id VARCHAR(200) PRIMARY KEY,
    accepted_at       TIMESTAMP NOT NULL,
    status            VARCHAR(40) NOT NULL,
    completed_at      TIMESTAMP,
    final_reason      VARCHAR(200)
);

CREATE TABLE operation_message (
    business_operation_id VARCHAR(200) NOT NULL,
    message_id        VARCHAR(200) NOT NULL,
    relation_type     VARCHAR(40) NOT NULL,
    PRIMARY KEY (business_operation_id, message_id)
);
~~~

`message_inbox` stores unique logical messages; `delivery_attempts` tracks delivery/receipt counts when incremented properly. `business_operation` holds authoritative business status. The mapping table handles one operation spanning many messages and one message spanning many operations where domain permits.

Production systems require transaction boundaries, foreign keys, run/time/status indexes, and appropriate retention. These exact three tables are not mandatory; what matters is bidirectional traceability between messages and operations.

### 13.2 Counting Operations by Status

~~~sql
SELECT
    status,
    COUNT(*) AS operation_count
FROM business_operation
WHERE accepted_at >= :window_start
  AND accepted_at <  :window_end
GROUP BY status
ORDER BY status;
~~~

Because `business_operation_id` is the primary key, each operation is counted once. Filter windows by `accepted_at` rather than mixing event time or completion time when evaluating a cohort accepted in a specific interval.

### 13.3 Finding Accepted Operations Without Terminal Status

~~~sql
SELECT
    business_operation_id,
    accepted_at,
    status
FROM business_operation
WHERE accepted_at < :cutoff
  AND status IN ('PENDING', 'IN_PROGRESS', 'UNKNOWN')
ORDER BY accepted_at;
~~~

This yields an investigation list. Do not automatically convert old operations to failed; messages may still be delayed or external providers still processing.

### 13.4 Finding Unlinked Messages

~~~sql
SELECT
    i.message_id,
    i.event_id,
    i.received_at,
    i.processing_state
FROM message_inbox i
LEFT JOIN operation_message m
    ON m.message_id = i.message_id
WHERE m.message_id IS NULL
  AND i.processing_state NOT IN ('CONTROL', 'INVALID', 'IGNORED');
~~~

Remaining rows need classification. Some may be valid control events; others may represent missing mappings or consumers failing to create operations.

### 13.5 Avoiding Double-Counting in Joins

If one operation links to three messages, joining operations directly to inbox and calling `COUNT(*)` counts that operation three times. Use `COUNT(DISTINCT business_operation_id)` or pre-aggregate mappings before joining. Better yet, count operations from their own ledger and query messages separately.

### 13.6 Cohort Reconciliation

To measure completion rates of operations accepted within a window, evaluate the exact same cohort:

~~~sql
SELECT
    COUNT(*) AS accepted_operations,
    SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END)
        AS completed_operations,
    SUM(CASE WHEN status = 'FAILED_FINAL' THEN 1 ELSE 0 END)
        AS failed_final_operations,
    SUM(CASE WHEN status IN ('PENDING', 'IN_PROGRESS') THEN 1 ELSE 0 END)
        AS pending_operations,
    SUM(CASE WHEN status = 'UNKNOWN' THEN 1 ELSE 0 END)
        AS unknown_operations
FROM business_operation
WHERE accepted_at >= :window_start
  AND accepted_at <  :window_end;
~~~

If `CANCELLED`, `EXPIRED`, `COMPENSATING`, or `PARTIAL` exist, add dedicated columns. Verify the sum of buckets equals `accepted_operations`; otherwise unclassified states or overlapping buckets exist.

## 14. Testing Reconciliation Under Fault Scenarios

Reconciliation must be tested during normal runs and when faults interrupt publishing, consumption, commits, or acknowledgements.

| Scenario | Condition | What to Verify |
|---|---|---|
| Consumer crash before commit | Message received, transaction uncommitted | Broker redelivers; operation not counted completed |
| Commit succeeded, ack failed | Business update committed | Redelivery creates no duplicate side effects |
| Early ack before durable handoff | Consumer crashes after ack | Test uncovers risk of dropped operations |
| Producer retry publish | Same operation spawns multiple deliveries/messages | One business operation, duplicates detected |
| Late message | Consumer outage or network delay | Operation stays pending then finishes within allowed lateness |
| Poison message | Deserialization/validation always fails | DLQ carries reason; operation accounted for |
| DLQ replay | Message replayed after fix | Idempotency and audit preserved |
| Partial fan-out | Subset of child operations fail | Parent not reported fully completed |
| Fan-in missing event | One prerequisite absent | Workflow stays pending/expires per policy |
| External timeout | Provider may have executed side effect | Unknown operation reconciled |
| Broker failover | Offset/replication state transitions | Zero missed or double-counted logical operations |
| Partition lag | One partition processes slowly | Discrepancies broken down by partition |
| Duplicate delivery | Same message delivered repeatedly | Message ID and operation ID deduplicated |
| Worker restart | In-flight task interrupted | Lease/retries and operation states stay consistent |

### 14.1 Fault Injection by Interruption Point

For each flow, target these points:

1. Before consumer records message.
2. After recording inbox, before business update.
3. Inside business transaction.
4. After commit, before ack/offset commit.
5. After ack, before downstream handoff if applicable.
6. After external side effect, before recording local outcome.
7. While emitting outbox events.
8. During replay or reconciliation.

Inject one fault point at a time to isolate exact semantics. Avoid combining faults before understanding single-point discrepancies.

### 14.2 Pass Criteria

- Every accepted operation has an explainable status.
- No operation marked completed lacks required business evidence.
- Redeliveries cause zero duplicate side effects.
- Message ack occurs only after durable responsibility handoff per contract.
- DLQ and retries are reflected in reconciliation.
- Pending/unknown operations have deadlines, owners, or resolution paths.
- Fan-out/fan-in reconciled via manifests/prerequisites.
- Post-fault, backlog drains and reconciliation finishes within targets.
- Zero unexplained missing, duplicate, or partial operations.

## 15. Observability, SLIs/SLOs, and Resources

Reconciliation is not purely post-hoc auditing. Track metrics during tests to spot divergences early.

### 15.1 Message Metrics

- publish rate;
- unique message ID count;
- delivery attempt count;
- consumer receive rate;
- acknowledgement/offset commit rate;
- redelivery rate;
- retry rate;
- DLQ count and oldest age;
- partition lag;
- message age;
- event schema/version rejections.

### 15.2 Business Metrics

- accepted operation rate;
- completed operation rate;
- completion latency;
- pending/unknown count and age;
- failed-final/expired/cancelled counts;
- duplicate operation count;
- partial workflow count;
- reconciliation mismatch count;
- compensation count;
- external side-effect confirmation rate.

### 15.3 Resource Metrics

- active/in-flight consumers;
- worker concurrency;
- thread and connection pools;
- database transaction/lock wait;
- inbox/outbox table growth;
- broker disk and retention;
- queue depth and oldest age;
- CPU, memory, GC, and network;
- backlog drain rate.

If consumer receive rate is high while business completion rate is low, investigate whether messages are retrying, waiting downstream, or being acked before operations finish. If broker lag is low while pending operations are high, consumers may have handed work off to another queue or workflows are stalled outside the broker.

### 15.4 SLIs/SLOs for Asynchronous Business Operations

Example SLIs:

- proportion of accepted operations reaching valid terminal outcomes within deadline;
- p95/p99 duration from accepted to completed;
- proportion of unknown operations past timeout;
- duplicate side-effect rate;
- proportion of messages processed or classified within deadline;
- maximum age of pending operations.

SLOs must separate accepted from completed. An API can meet its latency SLO returning 202 Accepted while background processing violates SLOs by finishing too late.

## 16. Measuring Recovery, RTO, and RPO Through Reconciliation

After a fault, the broker may recover long before all business operations complete. Recovery times therefore require multiple milestones.

### 16.1 Recovery Milestones

- fault starts;
- consumers or broker impacted;
- fault detected;
- producers hit backpressure or rejections;
- fault removed;
- consumers ready;
- backlog starts shrinking;
- last message from fault window processed;
- pending/unknown operations reconciled;
- business completion rate returns to SLO;
- reconciliation mismatches return to 0 or approved status.

### 16.2 RTO

Business RTO should be measured until critical operations complete or reach defined serviceable states. A healthy broker or running consumer does not equal completed business recovery.

Report separately:

- broker recovery time;
- consumer recovery time;
- backlog drain time;
- business operation recovery time;
- reconciliation completion time.

### 16.3 RPO

RPO must be anchored on the last confirmed operations and recoverable data/events. Record:

- last producer outbox sequence;
- broker offset/watermark;
- consumer committed offset;
- last committed business transaction;
- accepted-but-incomplete operations;
- lost or replay-needed messages/events;
- verified external side effects.

Never conclude RPO = 0 merely because the broker reports zero lost messages. Prove every accepted or confirmed operation can be located and reconciled.

## 17. Comprehensive Example: Reconciling Asynchronous Orders

Suppose an Order API writes requests to the database and an outbox in the same transaction. The publisher emits `OrderRequested`. Consumers check inventory, call the payment service, and update order state.

In one test run:

- 10,000 requests sent to API;
- 9,700 operations accepted;
- 300 requests rejected pre-acceptance;
- 9,700 outbox events created;
- broker recorded 9,700 logical messages;
- consumers received 10,050 delivery attempts due to redeliveries;
- 9,500 orders completed;
- 100 orders terminally failed;
- 70 orders still pending;
- 30 orders with unknown payment outcome.

Correct balance:

\[
9,700 = 9,500 + 100 + 70 + 30
\]

10,050 delivery attempts do not represent 10,050 orders. There are 350 extra delivery attempts above unique messages; inspect redeliveries and duplicate handling. The 300 pre-acceptance rejections fall outside the accepted cohort and are reported separately.

### 17.1 Investigating 30 UNKNOWN Operations

1. Retrieve business operation IDs and idempotency keys.
2. Query the payment provider using external references.
3. Classify as authorized, unauthorized, or still unknown.
4. Compare provider outcomes against the internal payment ledger.
5. If authorized, update internal state idempotently.
6. If unauthorized, decide retry per policy.
7. If still unknown, keep `UNKNOWN` and continue reconciliation.
8. Never submit a new payment request under a fresh key just to “retry.”

### 17.2 Investigating 70 Pending Operations

Classify by stage:

- message not yet received by consumer;
- consumer received, not yet processed;
- waiting on inventory;
- waiting on payment;
- outbox not yet published;
- waiting in retry;
- message in DLQ;
- completed downstream, order not yet updated.

Each operation needs a next action and deadline. Never report merely “70 pending total.”

### 17.3 Run Conclusion

The report must state:

- 9,700 accepted operations fully categorized;
- 9,500 completed;
- 100 failed-final;
- 70 pending;
- 30 unknown;
- 300 rejected pre-acceptance;
- 10,050 delivery attempts and 9,700 logical messages;
- root causes of the 350 extra delivery attempts;
- DLQ/retry status;
- resolution times for pending and unknown;
- reconciled data and side effects;
- actual RTO/RPO.

If the 30 unknowns remain unresolved, the test may still not pass even though broker and consumers look healthy. Keep status explicit in the report.

## 18. Reconciliation Report Template

A report can be structured into sections:

### 18.1 Scope

- Test run ID:
- Topic/queue:
- Producer/consumer versions:
- Consumer group:
- Partitions/offsets or watermarks:
- Event-time/processing-time window:
- Fault ID and timestamps:
- Reconciliation snapshot ID:
- Allowed lateness/deadlines:

### 18.2 Message Ledger

| Metric | Count | Source | Notes |
|---|---:|---|---|
| Published logical events | | Outbox/publisher | |
| Broker accepted | | Broker confirmation | |
| Delivery attempts | | Consumer telemetry | May exceed unique messages |
| Unique messages received | | Inbox | |
| Retried | | Retry ledger | |
| Dead-lettered | | DLQ | |
| Expired/ignored/control | | Policy ledger | |

### 18.3 Business Operation Ledger

| Status | Count | Max Age | Evidence |
|---|---:|---:|---|
| Accepted | | | Durable operation record |
| Completed | | | Authoritative business source |
| Failed-final | | | Final reason |
| Pending/in-progress | | | Current workflow step |
| Unknown | | | Reconciliation reference |
| Cancelled/expired | | | Policy/audit |
| Partial/compensating | | | Child operation/saga ledger |

### 18.4 Discrepancies and Actions

| Discrepancy Category | Count | Cause | Action | Status |
|---|---:|---|---|---|
| Message without operation | | | | |
| Accepted operation without message | | | | |
| Pending past deadline | | | | |
| Duplicate delivery | | | | |
| Duplicate business effect | | | | |
| DLQ requiring action | | | | |
| External outcome unknown | | | | |
| Missing fan-out child | | | | |

### 18.5 Conclusion

- Total accepted operations:
- Total properly completed:
- Total failed-final:
- Remaining pending/unknown:
- Unexplained duplicate/missing/partial:
- Reconciliation status: `PROVISIONAL` / `FINAL` / `BLOCKED`
- SLIs/SLOs:
- RTO/RPO:
- Evidence references:
- Owner and due date per discrepancy:

## 19. Common Mistakes

- **Comparing message counts directly to business counts:** cardinality may be one-to-many or many-to-one. Map relationships first.
- **Counting every delivery as a new message:** redeliveries inflate counts. Separate delivery attempts from unique message IDs.
- **Counting ack as business completion:** ack may confirm only durable handoff. Define completion by business criteria.
- **Counting HTTP 202 as completed:** accepted/pending is not a terminal outcome. Track operations to terminal states.
- **Using message ID as business key:** producers may mint new message IDs for the same operation. Use business operation ID/idempotency key.
- **Joining multiple tables and calling `COUNT(*)`:** one-to-many joins double-count. Aggregate by the right entity or use distinct keys.
- **Ignoring fan-out/fan-in:** message counts miss child tasks or multi-event workflows. Use manifests and prerequisite ledgers.
- **Treating DLQ as `failed-final`:** messages may still be fixed and replayed. Track dispositions separately.
- **Acking before durable handoff:** crashes can drop operations. Establish clear transaction boundaries.
- **Committing without idempotency:** redeliveries can duplicate side effects. Use inbox and business idempotency.
- **Closing windows too early:** late messages get miscounted as lost. Use watermarks and allowed lateness.
- **Using logs as sole counting source:** logs can drop entries or misalign with commits. Use ledgers and authoritative business stores.
- **Folding pending and unknown into completed:** hides backlogs and unresolved transactions. Report each status separately.
- **Manually editing totals to match:** obscures real discrepancies. Issue audited adjustments and rerun reconciliation.
- **Concluding RPO = 0 from broker metrics:** brokers do not verify business side effects. Reconcile outbox, offsets, transactions, and external providers.

## 20. Completion Checklist

Before concluding that received messages are fully reconciled against completed business operations, verify:

- [ ] Message received, acknowledged, accepted, and business completed are defined.
- [ ] Appropriate message IDs, event IDs, business operation IDs, and idempotency keys exist.
- [ ] One-to-one, one-to-many, and many-to-one cardinalities are mapped.
- [ ] Delivery attempts are counted separately from unique messages and business operations.
- [ ] Accepted operations partition into completed, failed-final, cancelled, expired, pending, or unknown.
- [ ] Status buckets are mutually exclusive at identical snapshots/cutoffs.
- [ ] Fan-outs have manifests and child-operation reconciliations.
- [ ] Fan-ins/workflows have explicit prerequisites and deadlines.
- [ ] Retries, redeliveries, DLQ, and replays maintain ledgers/audits.
- [ ] Inbox/outbox and idempotency protect transaction boundaries.
- [ ] Ack/offset commits obey the durable handoff contract.
- [ ] Late messages and watermarks obey allowed lateness.
- [ ] Authoritative sources for business completion and external side effects are defined.
- [ ] Queries avoid double-counting from join cardinality.
- [ ] Every incomplete accepted operation has an ID, reason, age, and next action.
- [ ] Missing, duplicate, partial, and unknown outcomes are reconciled.
- [ ] Backlog drain, SLIs/SLOs, RTO/RPO, and resources are measured across fault/recovery.
- [ ] Reports include snapshots, counts, evidence references, and owners for discrepancies.

## Conclusion

Reconciling received messages against completed business operations requires counting the right entities and tracking exact lifecycles. Delivery attempts, logical messages, business operations, and side effects are distinct units; relationships among them may be one-to-one, one-to-many, or many-to-one. Using business operation IDs, inbox/outbox, idempotency, explicit pending/unknown states, watermarks, and reconciliation ledgers allows teams to account for every accepted operation without confusing acks with completion. Combining data reconciliation with queue metrics, fault timelines, SLIs/SLOs, and RTO/RPO proves the event flow recovered accurately in business terms—not merely stayed healthy at the broker layer.
