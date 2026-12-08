# Evaluating When to Use a Dedicated Messaging System

## Objectives and Scope

Redis can serve many message-processing needs: List for simple queues, Pub/Sub for live signals, and Streams for data logs with read positions, consumer groups, and pending tracking. As requirements grow, the question to answer is: **does keeping Redis still satisfy the data contract and operational cost, or should a dedicated messaging system be added?**

In the **Message Processing** chapter, this lesson provides an evaluation framework rather than product rankings. After this lesson, you will be able to:

- Translate business requirements into criteria for data loss, redelivery, ordering, and history.
- Recognize when the cost of building features around Redis becomes significant.
- Distinguish queue models, event-log models, and managed queue services.
- Calculate backlog, design experiments, and document a verifiable decision.
- Plan a migration while preserving identifiers, deduplication, and reconciliation.

RabbitMQ, Apache Kafka, and Amazon SQS serve as examples of different models. Specific products, versions, queue types, consumer modes, and service tiers offer differing capabilities; verify the exact configuration to be deployed. This lesson does not use a universal messages-per-second number as a mandatory threshold for switching technologies.

## 1. Write the Message Contract Before Picking a Product

### 1.1. Distinguish Jobs, Events, and Notifications

| Message Type | Meaning | Example | What Must Be Defined |
|---|---|---|---|
| Command or job | Requests an action to be performed | Generate thumbnail, send report | Who owns execution, when to retry? |
| Event | Records something that occurred | Order confirmed | Which services need to know, is replay needed? |
| Notification | Signals that new data exists | Dashboard should reload | Can it be missed if state resyncs later? |

One message may serve multiple services, yet each usage needs a clear contract. "Needs real-time" does not state whether messages can be lost, how long to keep them, or what happens if a consumer stops for a day.

### 1.2. Minimum Requirements Profile

| Requirement Group | Specific Questions |
|---|---|
| Data loss | After the producer sees success, which failures are allowed to lose messages? |
| Recovery | How long can a consumer be down and still process missed items? |
| Replay | Must history be replayed to build projections or onboard new services? |
| Distribution | Does one worker take a job, or do multiple groups receive the same event? |
| Ordering | Is ordering global, per partition, or per `orderId`? |
| Retry | Are backoff, attempt limits, DLQs, and replay workflows required? |
| Load | What are sustained rate, peak rate, payload size, and reader group count? |
| Operations | Who handles on-call, upgrades, recovery, capacity, and access control? |
| Integration | Are connectors, schemas, multiple languages, or multiple teams involved? |
| Cost | What infrastructure, managed service, and engineering time budgets are acceptable? |

Separate **mandatory** conditions from negotiable targets. For example, "never miss events committed in the source database" differs from "latency typically under 200 ms". A fast option with no recovery path for lost events fails the first condition.

### 1.3. Use Failure Scenarios to Clarify Requirements

Instead of writing "must be reliable", specify:

```text
Producer receives successful enqueue response.
Immediately afterward a node storing the message is lost.
Consumer was stopped for 2 hours.
When the system recovers, must the message still be readable?
```

Or:

```text
Consumer called the create-shipment API successfully.
Consumer dies before ack.
Another consumer receives the same message again.
May a second shipment be created?
```

The first scenario evaluates durability and recovery. The second evaluates side-effect idempotency. Switching brokers may improve the first mechanism without automatically solving the second.

## 2. When Redis Remains a Suitable Choice

### 2.1. Bounded Scope, Clear Contract, and Verifiable

Redis remains viable when practical conditions align, such as:

- Queue or Stream volumes are measured, retention durations are short enough, and memory budgets fit.
- Stream, producer, and consumer group counts remain manageable.
- The engineering team understands and operates pending entries, retries, claiming, retention, and idempotency.
- Persistence, replication, and recovery configurations have been tested against supported failures.
- Workloads are isolated or bounded so they cannot break other features sharing Redis.

This conclusion rests on operational evidence, not "Redis is already running so it is free". An existing Redis cluster still incurs resource, alerting, and on-call costs when messaging is added.

### 2.2. Pick the Right Mechanism Inside Redis

| Need | Potentially Suitable Redis Mechanism |
|---|---|
| Signal for dashboards able to reload state on reconnect | Pub/Sub |
| Simple jobs with a regeneration source or explicit processing List | List |
| Needs backlog, multiple reader groups, and recovery of unacked work | Streams |

Pub/Sub has at-most-once semantics and does not hold messages for subscribers to catch up on missed items; see [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/). Streams offers an entry log and consumer groups for building recoverable processing; see [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/).

If using the wrong mechanism, switching from Pub/Sub to Streams may satisfy immediate needs. Not every gap demands adding a new product.

### 2.3. Know What the Application Carries on Its Own

With basic Streams APIs, engineering teams typically still define retry policies, backoff, poison-message handling, reclaiming, deduplication storage, retention, and alerting. Newer versions may add capabilities; evaluate on the exact running version rather than assuming all versions match.

Total cost of a Redis approach includes all code, tooling, and runbooks wrapped around the commands. A short prototype does not prove low long-term operational cost.

## 3. Signs to Evaluate a Dedicated System

| Observed Signal | Why Revisit the Architecture? |
|---|---|
| Backlog must stay for days or weeks | Storage capacity becomes a primary design factor |
| Many services need independent replay | Retention, read offsets, and access policies need systematic management |
| Code around queues increasingly looks like a homegrown broker | Self-maintaining scheduling, routing, retries, DLQs, and ops tooling |
| Queue capacity competes with cache/session | Messaging incidents can spill into user-serving paths |
| Cannot verify zero loss after failover | Durability contract mismatches business requirements |
| Teams invent custom enqueue, ack, and naming schemes | Lack of cross-service standards, hard to change and support |
| Complex routing, ACLs, or multi-tenant governance needed | May require a dedicated messaging layer and matching tooling |
| Recovery or replay routinely needs manual intervention | Operational risk and labor cost are climbing |
| One hot key or slow partition caps growth | Partitioning and distribution model needs re-evaluation |

One signal does not force a switch by itself. It triggers measurement and comparison. Sometimes separating messaging Redis from cache Redis suffices; sometimes shifting from a queue model to an event log is needed; sometimes a managed service reduces infrastructure toil.

### Caches Can Be Regenerated, Unprocessed Work Often Cannot

Redis commonly serves caches with eviction policies. When critical queues share resources, evicting a key can lose jobs rather than merely lowering cache hit rates. Under `noeviction`, applications must handle out-of-memory write errors. See [Redis key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Account for incident blast radius, not only enqueue speed when the system is idle.

## 4. Three Models Commonly Compared

The groupings below represent workload perspectives, not rigid product boundaries. RabbitMQ also offers Streams; Kafka adds job-sharing modes like share groups in supporting versions. Choosing the right data model and consumer mode matters more than product names alone.

### 4.1. Queues and Routing for Job Processing

RabbitMQ is a common example when exchanges, routing, and queues are needed. Producers publish to exchanges; bindings and exchange types determine which queues receive messages. See [RabbitMQ Exchanges](https://www.rabbitmq.com/docs/exchanges).

Points worth evaluating for job workloads include:

- Consumer acknowledgements and redelivery of unfinished work.
- Prefetch to limit delivered-but-unacked messages.
- Routing rules across multiple producers and queues.
- Dead-lettering and management of unprocessable messages.
- Queue types, replication mechanics, and publisher confirms.

Consumer prefetch bounds in-flight work held on the consumer; size it to processing capacity rather than setting it unbounded. See [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch/).

**Quorum queues** provide durable, Raft-replicated queues. Use publisher confirms and consumer acks properly to obtain corresponding guarantees; do not simply declare a queue and assume every message is safe under all failures. See [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

Dead-lettering also carries its own policies and safety limits depending on queue type and config. Never assume DLQ transfer is lossless or duplicate-free by default; see [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

This option is worth testing when the focus is job completion, delivery coordination, and routing. If the primary need is replaying deep history for many groups, also evaluate log models instead of replicating many queues.

### 4.2. Event Logs for History, Replay, and Multiple Reader Groups

Apache Kafka exemplifies an event streaming platform. Data is organized into topics and partitions; a consumer reading a record does not delete it by default. Retention duration is governed by retention policies. See [Apache Kafka Introduction](https://kafka.apache.org/intro/).

This model is worth evaluating when:

- Multiple groups need independent read progress over the same event source.
- Rebuilding projections, backfilling, or onboarding new services from retained data is required.
- Data must connect into stream-processing ecosystems and connectors.
- Explicit partition design is needed to spread storage and reads.

In traditional consumer groups, partitions are the key unit of assignment. Ordering is scoped within a partition; adding partitions does not create global order. If an application processes asynchronously and commits offsets past unfinished records, crashes can still miss side effects. The broker does not automatically track Java future completion.

Kafka also provides share groups for record-level work sharing in supported versions; that model differs from traditional consumer groups. When comparing, state exact APIs and modes selected. See [Kafka Design](https://kafka.apache.org/44/design/design/).

Long-term logs still require retention, capacity, schema, and replay-permission rules. Log compaction retains per-key state with different semantics from retaining full history; do not conflate the two goals.

### 4.3. Managed Queue Services

Amazon SQS illustrates offloading most broker operations to a provider. Applications still manage message contracts, retries, DLQs, permissions, quotas, API costs, and idempotency.

SQS Standard provides at-least-once delivery, so consumers must tolerate redeliveries; see [SQS at-least-once delivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html).

Visibility timeout temporarily hides a message upon receipt. If the consumer fails to process and delete it before timeout, the message becomes receivable again. This is neither a transaction with business databases nor a way to cancel an old worker's side effect. See [SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html).

SQS FIFO adds ordering per message group and deduplication within a defined send window. For instance, identical deduplication IDs within roughly 5 minutes follow the service's duplicate-send suppression rules. That does not guarantee an external API call runs once if a consumer dies after the call yet before deleting the message. See [SQS FIFO deduplication](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html).

Managed services deserve consideration when reducing cluster operations fits the deployment environment. Still test latency, limits, networking, cost, and application recovery.

## 5. Comparing Guarantees at Confirmation Points

### 5.1. "Publish Succeeded" Means Different Things

| Option | What Must Be Verified When Producer Sees Success? |
|---|---|
| Redis | Did the primary accept it, how is it persisted, how far did replication reach? |
| RabbitMQ | Was a publisher confirm received, did the message route to intended queues, what queue type? |
| Kafka | How are `acks`, replication, and in-sync replica conditions configured? |
| Managed queue | What guarantees does API success carry, and what are service limits and failure modes? |

Redis RDB/AOF carry differing save policies and data-loss windows; see [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/). Redis replication is asynchronous by default, so evaluate failover separately; see [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

In RabbitMQ, publisher confirms differ from consumer acks. A message routed to zero queues can still be confirmed; if the contract requires detecting unroutable messages, use corresponding mechanics like mandatory/return. See [RabbitMQ Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

With Kafka, `acks=all` awaits acknowledgement from in-sync replicas per system rules. Evaluate alongside replication factor and `min.insync.replicas` rather than reading one setting in isolation and concluding safety. See [Kafka Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/) and [Kafka Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/).

### 5.2. Ack Is Not Automatic Proof of External Side Effects

This failure window exists across technologies:

```text
receive message
    -> update database or call external service successfully
    -> consumer dies
    -> not yet acked / offset not committed / message not deleted
    -> redelivered
```

Design idempotency, an inbox, unique constraints, or idempotency keys at the side-effect target. Changing brokers does not automatically close transactions between the broker and external systems.

Kafka supports transactional processing within appropriate scopes, such as reading and writing across Kafka topics with matching config. External targets still require target coordination; see [Kafka message delivery semantics](https://kafka.apache.org/44/design/design/).

Whenever encountering the label "exactly once", ask: once at which layer, over what timeframe, for which failures, and does it cover application database/HTTP side effects?

## 6. Estimating Backlog and Data Retention Costs

### 6.1. Estimating from Sustained Load

Let:

```text
lambda = incoming messages per second
T      = duration consumers may be down, in seconds
s      = average payload size
```

Initial estimate:

```text
backlog_messages = lambda × T
payload_bytes    = backlog_messages × s
```

Example assuming sustained 100 messages/sec, 1 KiB average payload, and 24-hour retention:

```text
100 × 86,400 = 8,640,000 messages
8,640,000 × 1,024 = 8,847,360,000 payload bytes
```

That is roughly 8.85 decimal GB for payloads alone, before metadata, indexes, groups, pending entries, buffers, storage overhead, replication, or headroom. This is neither actual Redis RAM nor exact disk usage for another broker.

Measure with real sizes, real distributions, real retention policies, and the actual technology. Fanning out into multiple physical queues differs in storage from multiple groups reading one log. Never multiply capacity mechanically by consumer count without understanding how the product stores data.

### 6.2. Catch-Up Time Matters as Much as Retention Time

Suppose consumers stop for 2 hours while producers continue sending 500 messages/sec:

```text
backlog = 500 × 7,200 = 3,600,000 messages
```

Upon recovery, sustained processing throughput is 1,500 messages/sec while ingress continues at 500 messages/sec:

```text
backlog drain rate = 1,500 - 500 = 1,000 messages/sec
catch-up time      = 3,600,000 / 1,000 = 3,600 seconds
```

About one hour is needed under these steady assumptions. If processing speed only matches ingress, backlog never shrinks. A faster broker does not make the destination database process faster.

Retention must cover the outage, catch-up duration, retries, and safety margin. Retaining exactly two hours when two-hour consumer outages are permitted may fall short.

### 6.3. Total Costs to Account For

| Component | Examples to Measure or Estimate |
|---|---|
| Infrastructure | RAM, disk, network, replicas, and headroom |
| Managed services | Requests, storage, data transfer, security options, and quotas |
| Engineering | Clients, retries, reclaiming, routing, replay tooling, and fault tests |
| Operations | On-call, upgrades, node replacement, backups, recovery, and capacity |
| Risk | Downtime, lost or duplicate side effects, manual reconciliation |
| Migration | Bridges, parallel runs, verification, and training |

Exact costs need not be predicted upfront. Expose assumptions and compare under the same contract. Comparing Redis without persistence against a multi-node replicated broker is not an apples-to-apples data-safety comparison.

## 7. Decision Framework: Mandatory Gates First, Scoring Second

### 7.1. Pass/Fail Gate Table

| Mandatory Criterion | Current Redis | Option B | Evidence Needed |
|---|---|---|---|
| Retain enough data across required outage | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Backlog and recovery test |
| Survive required node-loss model | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Fault test and ID reconciliation |
| Prevent duplicate business side effects | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Stop consumer after commit before ack |
| Correct ordering within required scope | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Concurrency, retry, and handoff test |
| Clear operational ownership | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Runbooks, on-call rotation, and drills |

Never flip `UNKNOWN` to PASS just because marketing docs mention "reliable". Options failing mandatory gates must be fixed or eliminated, regardless of high speed or low cost scores.

### 7.2. Score Suitability Afterward

You can score 1–5 with team-agreed weights on:

- Backlog and replay storage cost.
- Java client and operational workflow complexity.
- Integration with existing systems.
- Scaling across producers, consumers, and engineering teams.
- Vendor, protocol, and service lock-in.
- Ease of testing, observability, and remediation.

Scores record judgment, not mathematical proof that one product is superior. Back each score with notes or test results; never use a weighted total to mask a failed mandatory gate.

### 7.3. Guidance Flowchart

```mermaid
flowchart TD
    A[Message contract clarified] --> B{Need only missable signals?}
    B -->|Yes| C[Evaluate Pub/Sub plus source resync]
    B -->|No| D{Does Redis meet durability, backlog, and recovery?}
    D -->|Yes, with evidence| E[Compare total cost of keeping Redis vs alternatives]
    D -->|No or unknown| F{What is the primary need?}
    F -->|Jobs, routing, delivery| G[Test dedicated queue model]
    F -->|History, replay, multiple groups| H[Test event-log model]
    F -->|Lower cluster operations| I[Test suitable managed service]
    G --> J[PoC with shared contract and fault tests]
    H --> J
    I --> J
    E --> J
```

The flowchart guides test selection; it does not replace checking exact versions, queue types, or consumer models.

## 8. What a Proof of Concept Must Test

### 8.1. Use Identical Workloads and Safety Levels

A PoC should fix or publish:

- Sustained rates, bursts, and sufficiently long run durations.
- Payload size distributions, hot keys, and reader group counts.
- Retention, replication, ack/confirm settings, and durability.
- Business processing durations, database pools, and dependency limits.
- Batch sizes, in-flight caps, and in-JVM queues.
- Network conditions and resource types used.

Measure confirmed publish latency, wait time, processing time, and event-creation-to-completion time separately. Never judge solely on a few seconds of enqueue throughput.

### 8.2. Meaningful Fault-Injection Suite

| Test | Question to Answer |
|---|---|
| Producer timeout after sending | Do retries create duplicates, and do IDs stay stable? |
| Consumer dies before side effect | Via which path is the message reclaimed? |
| Consumer dies after commit before ack | Is the side effect duplicated? |
| Node storing messages is lost | Are confirmed messages still readable per contract? |
| Long consumer outage | How large does backlog grow and how fast does it drain? |
| Slow downstream dependency | Does backpressure engage, or do JVM queues grow unbounded? |
| Poison message | Does it retry infinitely, block order, or lose failure evidence? |
| Replay old data | Does it repeat external side effects or exceed marker lifetimes? |

Perform infrastructure fault tests only in authorized test environments. Reconcile outcomes by event ID sets and business state, not merely "no exceptions seen".

### 8.3. Distinguish Broker Failures from Consumer Failures

If the database processes only 500 writes/sec, switching from Redis to a broker ingesting tens of thousands of messages/sec will not shrink backlog while producers send 1,000 messages/sec.

If consumers ack before commit, a better broker still receives false confirmations. If identifiers change per retry, consumers still struggle to deduplicate. A PoC must test the application as well, not just the message cluster.

## 9. Impact on Java Applications

### 9.1. Acknowledgement Commands Are Not Equivalent

| Mechanism | What the Consumer Must Clarify |
|---|---|
| Redis Streams | Which entries succeeded for `XACK`, which are pending, and who reclaims? |
| RabbitMQ | Which deliveries are acked/nacked on the matching channel context? |
| Kafka consumer group | Can committed offsets jump past unfinished records in a partition? |
| SQS | When to delete messages, manage visibility, and track delivery info? |

Never build a generic `ackAll()` abstraction assuming identical semantics. Batches can finish out of order; log checkpoints differ from per-entry acks. When using Java frameworks, read retry, auto-ack/auto-commit, thread safety, and lifecycle rules of the exact client.

### 9.2. Keep the Message Contract Independent of Transport

An envelope can maintain stable fields:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "order-42",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T09:00:00Z",
  "traceId": "trace-8a1c",
  "data": {}
}
```

The event ID supports business recognition across retries and migrations. Stream IDs, delivery tags, offsets, or receipts are transport metadata with separate meanings; never replace the event ID with a new transport value whenever changing brokers.

Define schema compatibility rules and plans for older consumers. Having a schema registry or connectors in an ecosystem does not automatically make application payloads compatible; contract governance remains required.

### 9.3. Bound Resources on Both Sides

Applications must bound prefetched messages, running tasks, executor queues, timeouts, and database connections. A broker holding backlog safely does not justify pulling all backlog into JVM RAM.

On shutdown, stop fetching new items, finish in-flight items within bounds, and acknowledge only succeeded items. Ambiguous outcomes recover using the same event ID and idempotent logic.

## 10. Migrating from Redis to Another System Without Gaps

### 10.1. Do Not Start with Uncoordinated Dual Writes

A simple yet flawed approach:

```text
commit database
    -> send to Redis
    -> send to new broker
```

The application can crash between the two sends, leaving data in only one place. Swapping their order does not close that window.

A commonly evaluated pattern is a transactional outbox in the source database: business changes and outbound records commit together, then a dispatcher forwards with retries. The dispatcher can still send duplicates if publish responses drop; keep event IDs stable and consumers idempotent.

### 10.2. Bridges Must Transfer Responsibility Explicitly

If running a bridge from Redis Streams to a new broker:

```text
read Redis entry
    -> publish to target and receive confirmation per contract
    -> persist checkpoint or ack Redis per design
```

A bridge dying after publish and before ack can resend to the target. Targets and consumers must tolerate duplicates sharing the same event ID. Conversely, acking the source before target confirmation risks gaps if forwarding fails.

Writing a bridge in one Java method does not create a cross-broker transaction. Define what publish success means, checkpoint durability, and policy when the source approaches retention expiry.

### 10.3. Reference Migration Roadmap

1. Lock down the message contract and stable identifiers.
2. Establish the source of truth and a recoverable publisher or bridge.
3. Provision target topology, permissions, retention, and alerts.
4. Run target consumers in dry-run mode without external side effects or on simulated data.
5. Reconcile ID sets, payloads, required ordering, lag, and business outcomes.
6. Cut over a controlled slice, such as one event type or tenant group.
7. Verify queued, pending, retry, and DLQ items before expanding.
8. Keep reconciliation paths and rollback rules until source responsibility concludes.

"Running in parallel" must never mean letting two consumers both send real emails or create real shipments without deduplication barriers. Shadow consumers need clear side-effect boundaries.

If changing partitions or routing keys, check whether old and new messages can execute concurrently for the same aggregate. When rolling back, never blindly replay everything from scratch; know which side effects already committed at the target.

## 11. Three Decision Scenarios

### Scenario A: Dashboard Update Signals

Requirement: clients may go offline and reload state on reconnect; notification history is unnecessary.

**Assessment:** Pub/Sub can fit if the resync step is well designed. Adding an event platform merely to avoid missing signals the app already tolerates missing can raise costs unnecessarily. Measure reconnect counts and post-sync state correctness.

### Scenario B: Document-Processing Queue with Rich Delivery Rules

Hypothetical requirement: multiple job types, routing by tenant and task type, in-flight bounds, policy-driven retries, tooling for failed messages, and replicated queues.

**Assessment:** Compare existing Streams plus supporting code against a dedicated queue like properly configured RabbitMQ or a managed queue. Focus the PoC on confirms/acks, routing, worker shutdowns, poison messages, and operational effort. Never decide solely because a product has "queue" in its name.

### Scenario C: Event Source for Multiple Data Consumers

Hypothetical requirement: multiple services tracking independent progress, retaining history to rebuild projections, and integrating data across systems.

**Assessment:** An event-log model like Kafka merits testing. Compare retention, partitioning, replay, connectors, schemas, and operational staffing against measured Streams. With small loads and short retention, Streams may still meet the contract; if long history and integration ecosystems dominate, account for the corresponding self-build costs.

These three scenarios illustrate reasoning patterns, not deployment recommendations for an organization lacking concrete workload data.

## 12. Documenting the Decision and Review Triggers

A concise decision record can follow this template:

```text
Context:
  Message types, producers, consumers, and source of truth.

Mandatory requirements:
  Acceptable loss, offline duration, replay, ordering, and idempotency.

Options tested:
  Current Redis, dedicated Redis, suitable queue/log/managed service.

Evidence:
  Sustained load, backlog, catch-up time, fault tests, and event ID reconciliation.

Decision:
  Chosen option, key configuration, and rationale tied to requirements.

Cost and self-built scope:
  Operations, retries, DLQ, schemas, replay, and supporting tooling.

Review triggers:
  Changes in backlog, retention, group count, cost, or recovery targets.
```

Practice exercise: choose a hypothetical Redis flow in a learning project, complete the template above, and design the three most important fault tests. For each option, state at least one condition under which it would no longer fit.

A sound decision proves which contract is satisfied, what evidence backs the conclusion, and who owns failures. The technology name is simply the outcome of that process.
