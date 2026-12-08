# Testing Asynchronous Message and Event Contracts

In the `VALIDATION_TESTING_STRATEGY` testing strategy, systems do not communicate solely through synchronous API calls. Many architectures use message brokers, queues, or event-publishing mechanisms so components can exchange information without waiting for immediate processing by the receiver. This communication style reduces temporal coupling between parties, yet introduces risks around schemas, versioning, routing, ordering, duplicate delivery, retries, and error handling.

**Asynchronous message and event contract testing** verifies that producers and consumers agree on message structure, meaning, and exchange rules. A contract must describe enough for the producer to emit messages the consumer can understand and process; simultaneously, the consumer must know how to react to valid, invalid, duplicate, late-arriving, or incompatible messages.

Contract testing catches mismatches between parties earlier, before bugs surface in cross-system workflows. However, a valid contract does not automatically prove that the broker, network, deployment configuration, or full business workflow operates properly. Therefore, contract tests must be combined with integration tests, fault tests, and operational checks proportional to risk.

## 1. Messages and Events in Asynchronous Communication

In asynchronous communication, the sender typically writes a message to a broker or intermediary channel. The consumer receives the message at a later time, either almost immediately or after a delay. The producer does not wait for the consumer to finish processing before continuing its work.

Two common terms:

- **Message:** a unit of data sent to one or more receivers to request an action, transfer data, or announce something. A message can carry a command, request, reply, or event.
- **Event:** a record indicating something has happened in the business domain, usually named in the past tense, such as `OrderPlaced` or `PaymentCaptured`. An event describes a fact that occurred; consumers decide how to react based on their needs.

In practice, events are often transmitted as messages through a broker. However, not every message is an event. For example, `ReserveInventory` may be a command requesting an action, whereas `InventoryReserved` is an event announcing that inventory reservation has completed.

### Components in a Message Flow

A typical flow includes:

1. **Producer:** creates and sends messages or events.
2. **Broker or transport:** accepts, temporarily stores, routes, and delivers messages per configuration.
3. **Topic, queue, or channel:** where messages are published or held for consumers.
4. **Consumer:** receives and processes messages.
5. **Schema or contract:** defines structure, data types, required fields, meaning, and compatibility rules.
6. **Dead-letter queue (DLQ):** where messages that cannot be processed after retry policy or rejection rules are stored.

```text
Producer
   |
   | publish message/event
   v
Broker / Topic / Queue
   |
   +------> Consumer A
   |
   +------> Consumer B
   |
   +------> Consumer C
              |
              +---- failures exceed retry limit ----> Dead-letter queue
```

Depending on the platform, brokers may use topics and subscriptions, competing queues, partitions, or routing keys. These details affect delivery guarantees, ordering, delivery counts, and testing scope.

## 2. What Must a Message Contract Specify?

A contract is not just a JSON schema. It must describe data structures and exchange rules so producers, brokers, and consumers share the same understanding.

### Envelope and Metadata

The envelope wraps the payload and contains message identification and control information. Common fields include:

- `messageId` or `eventId`: unique identifier of the message/event.
- `eventType` or `messageType`: message type, such as `OrderPlaced`.
- `occurredAt`: timestamp when the event occurred; may differ from broker receipt or consumer processing time.
- `schemaVersion`: schema or contract version.
- `producer` or `source`: system that emitted the message.
- `correlationId`: identifier linking steps belonging to the same workflow.
- `causationId`: identifier of the message or action that caused the current message.
- `contentType`: payload format, such as `application/json` or a binary format.
- `partitionKey`, `routingKey`, or equivalent key: information used for routing or preserving ordering within a group.

Not every platform uses the same field names. The contract must specify the name, type, format, meaning, requirement status, and generation rules for each piece of metadata.

### Payload and Schema

The payload holds business data. The contract must specify:

- Required and optional fields.
- Data types, formats, units, and value ranges.
- Business meaning and relationships between fields.
- Rules for null, omitted fields, and default values.
- Formats for timestamps, time zones, currencies, and decimals.
- Encoding rules, size limits, and sensitive data handling.
- Compatibility rules when adding, removing, or changing fields.

For example, an `amount` field must explicitly state whether it uses the smallest currency unit or decimals, `currency` must specify which currency code standard is used, and `occurredAt` must state whether it uses UTC or an offset. Without these definitions, two systems can read the exact same message and interpret it differently.

### Operational Rules and Semantics

Beyond structure, the contract must specify rules affecting processing:

- Topics, queues, subscriptions, or routing keys used.
- Which producers are authorized to emit that message type and which consumers may receive it.
- Committed or assumed delivery semantics: at-most-once, at-least-once, or other mechanisms.
- Whether message ordering is guaranteed globally or only within a partition/key.
- Retry, backoff, timeout, poison message, and DLQ policies.
- Idempotency rules and how consumers handle duplicate messages.
- Acknowledgement conditions and when processing is considered complete.
- Retention, replay, and legacy-message handling policies.
- Security, authorization, encryption, and audit rules.

A good contract aligns parties on both "what the message looks like" and "how it must be interpreted and handled upon receipt."

## 3. Example Event Contract

Suppose a sales system emits an event when an order is created. An illustrative JSON payload:

```json
{
  "eventId": "evt-8f31",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-16T08:30:00Z",
  "producer": "order-service",
  "correlationId": "checkout-2048",
  "payload": {
    "orderId": "ord-2048",
    "customerId": "cus-105",
    "totalAmountMinor": 259900,
    "currency": "VND",
    "items": [
      {
        "productId": "prd-17",
        "quantity": 2
      }
    ]
  }
}
```

A corresponding contract must clearly explain:

- `eventId` is unique per logical event and is used to detect duplicate messages.
- `eventType` identifies the event; consumers should not infer message type solely from the topic name.
- `schemaVersion` identifies the payload structure version.
- `occurredAt` is the order creation timestamp in UTC, not when the consumer received the message.
- `totalAmountMinor` is the total amount in the smallest unit of the currency; consumers must use `currency` to interpret it.
- `items` contains at least one line item; `quantity` is a positive integer per business rules.
- Consumers may receive the same `eventId` multiple times and must process idempotently.

This example merely illustrates event organization. Real systems must define exact identification, privacy, currency unit, and schema rules tailored to the business domain.

## 4. Testing Contracts on Both Producer and Consumer Sides

Contract testing must examine both sides because each side can violate the contract in different ways.

### Producer Checks

The objective is to confirm the producer emits messages conforming to the published schema and semantics. Checks may include:

- Does the message have the right `eventType`, `schemaVersion`, and content type?
- Are required fields present with the right types and formats?
- Are values within valid ranges and compliant with business rules?
- Are metadata such as event ID, correlation ID, and partition key generated accurately?
- Does the producer publish to the right topic or routing key?
- Does a transaction emit an event only when corresponding business conditions are satisfied?
- If data persistence succeeds yet publishing fails, does the system have appropriate guarantees or recovery mechanisms?

Producer tests can use schema validators, real serializers, test brokers, or controlled adapters. For critical flows, verify that events reflect committed state to avoid announcing a transaction that is subsequently rolled back.

### Consumer Checks

The objective is to confirm the consumer can read and process messages within the contract the producer is allowed to emit. Checks may include:

- Can the consumer deserialize valid payloads of supported versions?
- Does the consumer properly handle required fields, optional fields, and default values?
- Are messages with new unknown fields handled per policy?
- Are messages missing fields, having wrong types, or carrying invalid values rejected, quarantined, or routed to the DLQ properly?
- How does the consumer handle duplicate, late-arriving, and out-of-order messages?
- Does the consumer acknowledge only after completing work as committed?
- When processing fails, are retries bounded and free of duplicate side effects?

Consumer tests should include sample messages from all still-supported producer versions, not just the latest payloads authored by the team. This helps catch failures when older messages remain in the broker or are replayed.

### Contract Testing Between Producer and Consumer

Whenever possible, use contract tests to verify producer and consumer are compatible with the same managed contract. You can verify that the producer emits messages the consumer understands, or let the consumer declare acceptable messages/schemas while the provider verifies its ability to satisfy them.

Contracts may be stored in a schema registry, specification repository, or API/event catalog. Establish processes for reviewing, versioning, approving changes, and verifying compatibility before deploying new producers or consumers.

## 5. Testing Schema Compatibility and Version Evolution

Producers and consumers are often deployed independently. An older consumer may still be running when a new producer starts emitting messages; or older messages may linger in queues for hours before processing. Schema changes must therefore account for both running versions and already-published data.

### Common Compatibility Types

| Compatibility Type | General Meaning | Examples of Typically Safer Changes |
|---|---|---|
| Backward compatibility | New consumers can read data produced under the old schema | Adding an optional field with clear default handling |
| Forward compatibility | Old consumers can read data produced under the new schema | Producer adds a field that old consumers can ignore |
| Full compatibility | Satisfies both backward and forward compatibility per registry rules | Changes designed so two generations of producers/consumers interoperate |

Naming and compatibility algorithms can differ across JSON Schema, Avro, Protobuf, or schema management platforms. Confirm the exact rules enforced by your tools and organization; never assume a change is compatible just because a new field is marked optional.

### Typically Lower-Risk Changes

- Adding an optional field when old consumers can ignore it and new consumers handle its absence.
- Adding an enum value only when old consumers have a strategy for unknown values.
- Adding a new event type without altering the meaning of old events.
- Adding non-required metadata that does not affect routing or security.

Even these changes must be tested against actual tooling, languages, and deserialization behavior. Some consumers may reject unknown fields or unrecognized enums.

### Changes Risking Compatibility Breaks

- Renaming or removing a field used by consumers.
- Changing a field's data type, unit, format, or meaning.
- Making an optional field required without a transition period.
- Renaming events, topics, routing keys, or partitioning rules.
- Changing business meaning while keeping field names and types identical.
- Changing ordering or emission rules that consumers depend on.

Changing `amount` from dong to thousands of dong while keeping it an integer is a semantic change that can cause severe errors even while schema validators pass. Contract tests must check meaning and units, not just structure.

### Change Rollout Strategy

For changes carrying breaking risk, use an expand-then-contract process:

1. Expand the schema with new fields or a new event version while preserving the ability to read old data.
2. Deploy consumers capable of reading both old and new formats.
3. Switch producers to emit the new format after consumers are ready.
4. Monitor error messages, processing rates, and compatibility during transition.
5. Stop emitting the old format and remove legacy support only when no consumers or backlog messages need it.

If using a new event version, define whether the version lives in the event name, metadata, or schema subject, and how consumer routing works. Do not create a new version merely to bypass compatibility management; versions must reflect meaningful changes and carry a lifecycle policy.

## 6. Testing Delivery Semantics, Duplicates, and Ordering

Asynchronous contracts must explicitly state how messages are delivered and what consumers must assume.

### At-Most-Once, At-Least-Once, and Exactly-Once

- **At-most-once:** a message is delivered no more than once, though it may be lost if failures happen at an inopportune time.
- **At-least-once:** a message may be redelivered until acknowledged; consumers must tolerate duplicate deliveries.
- **Exactly-once:** some platforms provide once-only processing or recording guarantees within defined scopes and conditions. Do not interpret this as an absolute guarantee for external side effects outside the broker or across integrated systems.

In many real-world systems, at-least-once combined with idempotent processing is the common choice. Contracts must specify guarantee scope, message retention limits, and what happens when a consumer succeeds yet its acknowledgement is lost.

### Idempotency and Duplicate Message Handling

Consumers can receive the same message again due to timeouts, retries, redeliveries, or broker recovery after incidents. Idempotency ensures repeated processing of the same message produces no unintended extra side effects.

A common approach is storing processed `eventId` values within the same transactional boundary as the business change. When that event ID arrives again, the consumer detects prior processing and skips repeating side effects. If operations span multiple systems, design idempotency keys, outbox/inbox tables, or appropriate reconciliation mechanisms.

Tests should send the same message multiple times, including concurrent duplicates, and verify stored data and side effects appear only per defined rules. Checking handler invocation counts alone is insufficient; inspect persisted state, transactions, and downstream messages emitted.

### Message Ordering

Not every broker guarantees global ordering. Some platforms only guarantee ordering within a queue, partition, or shared key. If consumers require ordered processing, the contract must specify the guarantee scope and how stale events are detected.

For example, an order emits `OrderCreated`, `OrderPaid`, and `OrderCancelled`. If `OrderCancelled` arrives before `OrderPaid`, the consumer must not automatically move the order back to paid status merely because that event arrived later. Sequence numbers, aggregate versions, or state transition rules can detect and handle out-of-order events.

Tests should cover in-order, reversed-order, late-arriving, missing-event, and concurrent-event scenarios. Expected outcomes must align with the business state model.

## 7. Testing Retries, Acknowledgements, and Dead-Letter Queues

Retries help handle transient failures, yet misconfiguration can create infinite loops, overload systems, or duplicate side effects.

### Controlled Retries

Contracts and configuration must define:

- Which error types are retryable and which must be rejected immediately.
- Maximum retry counts and intervals between attempts.
- Fixed vs. exponential backoff, and whether jitter is applied.
- Maximum duration a message is retained for retry.
- How to prevent simultaneous retries from causing load spikes (retry storms).
- How the consumer behaves if failures persist after the final attempt.

Transient network errors can be retried; malformed payloads usually will not heal themselves if resent unchanged. Error classification avoids wasting resources on unprocessable messages.

### Acknowledgements and Atomicity

If a consumer acknowledges before persisting business outcomes, messages can be lost from the workflow if the application crashes immediately afterward. If a consumer persists results and fails before acknowledging, the broker may redeliver and trigger duplicate processing. Therefore, define the boundary between business processing and acknowledgement, along with appropriate idempotency or transactions.

Tests should simulate failures at multiple points: before processing, mid-processing, after commit but before acknowledgement, and after acknowledgement. Verify final data and side-effect counts do not exceed rules.

### Dead-Letter Queues

DLQs store messages that cannot be processed after retry policies or due to rejection rules. Specify:

- Conditions for routing messages to the DLQ.
- Preserved metadata and error context.
- Who has permission to inspect and process messages.
- How data or consumer versions are fixed before replay.
- Rules preventing replays from causing duplicate side effects.
- Retention periods and safe deletion workflows.

Tests should verify failed messages reach the right DLQ, remain traceable by ID, carry helpful error reasons, and can be safely replayed after fixes. Never bulk-replay messages without assessing impact and idempotency.

## 8. Testing Message Security and Privacy

Messages may traverse brokers, sit in storage for long periods, or reach multiple consumers. Contract validation must therefore address both data and access permissions.

Items to verify:

- Producers can publish only to authorized topics or queues.
- Consumers can subscribe only to required channels.
- Broker authentication and authorization are properly configured.
- Sensitive data is minimized, encrypted, or tokenized as required.
- Secrets, tokens, payment details, or unnecessary personal data are excluded from payloads and logs.
- Signatures or origin verification are checked if messages arrive via webhooks or partially trusted channels.
- Retention, replay, DLQ, and administrative permissions comply with policy.

Security testing does not merely confirm consumers can read valid messages. Test unauthorized access, forged messages, oversized payloads, malicious field inputs, and replay permissions. Results must verify the system rejects or quarantines them safely without leaking information.

## 9. Process for Building a Contract Test Suite

A practical process can be implemented in the following steps:

### Step 1: Identify Producers, Consumers, and Business Flows

List who emits messages, who receives them, topics/queues, event types, business states, and consequences if messages are wrong, lost, or processed twice. Identify current consumers as well as likely future consumers.

### Step 2: Collect and Standardize Contracts

Choose a version-controlled contract source such as a schema registry, JSON Schema, Avro, Protobuf, or AsyncAPI specification. Document metadata, payload, semantic rules, delivery, ordering, retries, security, and compatibility.

### Step 3: Build a Sample Message Set

Prepare valid messages, boundary messages, legacy-version messages, messages with optional fields omitted, messages with unknown fields, mistyped payloads, and business-error messages. Sample data must contain no real sensitive information.

### Step 4: Test the Producer

Run the producer through business scenarios and verify emitted messages match expected schemas, metadata, topics, and emission timing. If using an outbox pattern, verify business records and outbox entries commit atomically, and that the publisher can retry without losing events.

### Step 5: Test the Consumer

Feed sample messages into the consumer or test harness. Verify deserialization, validation, business handling, idempotency, acknowledgement state, retries, and DLQ routing. Run messages from all still-supported versions.

### Step 6: Test Cross-Version Compatibility

Evaluate new schemas against old consumers and old schemas against new consumers per compatibility policy. Test real version combinations that can coexist during rollouts.

### Step 7: Run Integration Tests with a Broker and Representative Environment

Use a real broker or suitable integration environment to verify routing, permissions, partitions, retention, retries, acknowledgements, DLQs, and behavior when broker connectivity drops. Pure schema contract tests do not replace this step.

### Step 8: Integrate Checks into Pipelines and Manage Changes

Run schema validation and contract compatibility checks whenever contracts or producers/consumers change. Require reviews for breaking changes, retain reports, and deploy only when affected consumers are ready.

## 10. End-to-End Example: Payment Events and Order Updates

Suppose Payment Service emits `PaymentCaptured` after the payment gateway confirms fund capture. Order Service consumes the event to transition the order to paid; Notification Service consumes the same event to notify the customer.

### Business Contract

The event may contain `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `paymentId`, `orderId`, `amountMinor`, `currency`, `paymentMethod`, and `correlationId`. The contract specifies:

- The event is emitted only after the payment transaction is confirmed and state is committed as designed.
- `eventId` is unique and remains stable if the same event is resent.
- `amountMinor` uses the smallest currency unit; `currency` is a standard currency code.
- `orderId` references the related order.
- Consumers may receive the event multiple times and must process idempotently.
- Events may arrive late; consumers must check current state and transition rules.

### Required Tests

| Objective | Scenario | Expected Result |
|---|---|---|
| Producer schema compliance | Payment succeeds and emits event | All required fields present with right types, units, and event type |
| Consumer schema reading | Emit supported event version | Deserializes and processes data accurately |
| Version compatibility | New consumer receives old event; old consumer receives new event with optional field | Behavior aligns with compatibility policy |
| Idempotency | Send same `eventId` two or more times | Order transitions state once; no duplicate notifications per policy |
| Ordering | `PaymentCaptured` arrives after `PaymentRefunded` or stale status event arrives late | Does not regress order status contrary to rules |
| Retries and ack | Consumer fails after commit but before ack | Redelivery produces no duplicate side effects |
| DLQ | Malformed schema payload or non-retryable failure | Message quarantined with context for investigation |
| Security | Producer lacks publish permission or forged message | Rejected; order is not updated |

### Analyzing a Potential Failure

Payment Service persists a successful transaction yet crashes before publishing the event. Without safeguards, Order Service never receives the notice and the order remains awaiting payment. A common solution is a transactional outbox: save business changes and an outbox record in the same transaction; a separate publisher reads the outbox and sends the event. The publisher may resend if unsure whether the broker received it, so consumers still require idempotency.

Contract tests verify event structure and meaning; integration tests verify outbox, broker, and consumer coordination; fault tests verify recovery when publishing or acknowledgements are disrupted. These layers of evidence reinforce one another.

## 11. Completion Criteria and Evidence to Retain

A contract test suite can be considered sufficient for its defined scope when:

- Message schemas and semantics are versioned, owned, and reviewed.
- The producer creates accurate messages, metadata, routing, and emission timing per contract.
- Consumers read supported versions and process valid messages accurately.
- Invalid messages, unknown fields, boundary values, and business errors follow policy.
- Schema compatibility is checked before deploying changes.
- Delivery, ordering, duplicates, retries, acknowledgements, and DLQs are tested according to risk.
- Access permissions, security, and payload privacy are reviewed.
- Environment limitations, mocked brokers, and untested scenarios are documented.

Retained evidence should include schema versions, producer/consumer versions, redacted sample messages, validation results, contract test outcomes, relevant broker settings, logs/traces, build IDs, and approved exceptions.

Never conclude "contract passed" merely because JSON parsing succeeded. Parsing proves only syntactic validity; it does not prove fields carry the right meaning, consumers process them properly, events emit at the right time, or the system survives redelivery.

## 12. Common Pitfalls

**Testing only schemas while ignoring semantics.** Two fields of the same numeric type can still differ in units or meaning. Contracts must clearly define value ranges, units, and business rules.

**Testing only the producer or only the consumer.** The producer may emit valid payloads that the consumer version does not support; the consumer may read team-crafted samples while the real producer omits fields. Evidence is needed for both sides.

**Assuming messages are delivered only once.** Many brokers and real configurations redeliver. Consumers need idempotency and duplicate-delivery tests, including concurrent duplicates.

**Treating global ordering as the default.** Ordering guarantees typically have limited scope. Specify partition/key guarantees and test out-of-order or late events.

**Changing schemas without checking running versions.** Producers and consumers may roll out at different times; queues may also hold legacy messages. Test version combinations during transitions.

**Retrying every error.** Malformed payloads or permanent business errors do not resolve on retry. Classify errors, bound retries, and use DLQs to avoid infinite loops.

**Acknowledging too early.** Consumers may acknowledge messages before saving results, causing lost work on crash. Define processing and acknowledgement boundaries and test failures at multiple points.

**Treating contract tests as replacements for broker and integration testing.** Contract tests do not prove topic configs, permissions, networking, retention, retries, or DLQs work properly. Verify these in appropriate environments.

**Replaying DLQs without assessing side effects.** Old messages can alter state or emit duplicate notifications. Fix root causes, verify idempotency, and assess scope before replaying.

## 13. Message and Event Contract Validation Checklist

When defining contracts:

- [ ] Producers, consumers, topics/queues, and business purpose are identified.
- [ ] Envelope, metadata, payload, schema, units, and semantics are clearly described.
- [ ] Required/optional fields, nulls, defaults, and valid ranges are defined.
- [ ] Schema versioning and backward/forward/full compatibility policies are clear.
- [ ] Delivery semantics, ordering, idempotency, retries, acks, and DLQs are specified.
- [ ] Access permissions, sensitive data, retention, and replay comply with policy.

When testing:

- [ ] Producers are tested for schema, metadata, routing, and emission timing.
- [ ] Consumers are tested with valid, invalid, and legacy-version messages.
- [ ] Tests cover duplicates, late arrivals, out-of-order delivery, retries, and failures before/after ack.
- [ ] Compatibility is tested across producer/consumer combinations that may coexist.
- [ ] Brokers, permissions, topics/queues, partitions, retention, and DLQs are tested in suitable environments.
- [ ] Test data leaks no real sensitive data and is reproducible.

Before deploying changes:

- [ ] Contract/schema changes are reviewed and checked for compatibility in pipelines.
- [ ] Affected consumers are ready before producers emit new formats.
- [ ] Rollout, monitoring, rollback, or roll-forward plans are defined.
- [ ] Evidence, limitations, and residual risks are recorded.

## 14. Self-Check Scenarios

**Scenario 1:** A producer adds an optional `salesChannel` field to an event. Old consumers ignore unknown fields, while new consumers read the field when present and still handle legacy messages when absent. This can be compatible, yet checks must run against the schema format and registry policy in use.

**Scenario 2:** A consumer persists a paid order and then crashes before acknowledging. The broker redelivers the event. The consumer must recognize `eventId` was already processed or use an equivalent mechanism to avoid creating duplicate orders or notifications.

**Scenario 3:** `OrderCancelled` arrives before `OrderPaid`. The consumer should not blindly apply events in arrival order. Use current state, sequence/version numbers, or business rules to handle stale and out-of-order events.

**Scenario 4:** A schema validator passes, yet the consumer treats `amount` as dong while the producer sends amounts in minor units. This is a semantic bug undetected by syntax checks. Contracts must define units and test concrete values.

**Scenario 5:** Schema-invalid messages are retried endlessly and slow down the queue. Teams must classify these as non-recoverable, bound retries, route messages to a DLQ with context, and establish investigation/replay procedures after fixes.

When evaluating an asynchronous contract, ask yourself: **do both sides understand the same message structure and meaning, are versions compatible when deployed at staggered times, and how does the system handle duplicate, delayed, out-of-order, or unprocessable messages?** Answering these questions helps contracts sustain reliable communication throughout the lifecycle of producers and consumers.

## Conclusion

Asynchronous message and event contract testing must cover schemas, metadata, business semantics, versioning, delivery, ordering, idempotency, retries, acknowledgements, DLQs, and security. Testing producers and consumers individually detects errors on each side; compatibility checks and broker integration tests confirm parties cooperate when deployed independently and under failure conditions. When contracts are versioned, automatically checked in pipelines, and paired with operational evidence, teams reduce the risk of communication defects cascading into business workflows.
