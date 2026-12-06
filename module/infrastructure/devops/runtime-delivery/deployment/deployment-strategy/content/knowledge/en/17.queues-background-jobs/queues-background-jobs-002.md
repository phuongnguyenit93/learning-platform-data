# Scoping Experiments by Consumer Group, Message Type, or Partition

**Chapter: Queues and Background Jobs**

This lesson belongs to service `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. When releasing a new version of a consumer or worker, traffic cannot always be split like HTTP requests. Messages reside in queues or logs with offsets/acknowledgements, processing order, retries, and side effects. Choosing the wrong experiment scope can cause two versions to execute the same business action twice, break event ordering, or allow backlogs to grow unnoticed.

Three scopes are commonly used to bound experiments: **consumer group**, **message type**, and **partition**. They solve different problems. Consumer group isolates an entire subscriber or pipeline; message type targets a specific class of events; partition keeps related messages within a single ordered stream or data cohort. You must understand broker semantics before choosing a deployment approach.

## 1. Why consumer rollouts differ from HTTP service rollouts

With HTTP, a gateway can pick a backend per request and return a response to the client. With queues and background jobs:

- Producers may keep writing messages while consumers are upgraded.
- Consumers often process asynchronously without a user waiting for an immediate response.
- A message can be redelivered if a worker crashes or ack/commit is incomplete.
- Ordering may only be guaranteed within a partition or message group.
- Retries, visibility timeouts, dead-letter queues (DLQs), and offset commits affect processing state.
- Side effects may include database updates, payment calls, event publishing, emails, or external API calls.
- Backlogs can keep growing even when new consumer Pods report Ready.

Therefore, rollouts do not merely measure the percentage of messages reaching the new version. They must track **who owns processing**, **which messages are processed**, **offset/ack state**, **ordering**, **side effects**, and **the ability to revert to the old consumer**.

## 2. Distinguishing the three experiment scopes

| Scope | Selection unit | Typical isolation method | Best suited when |
|---|---|---|---|
| Consumer group | Independent subscriber/pipeline | Create separate group or subscription for new version; coordinate which group receives messages | Testing a consumer as a standalone system |
| Message type | Event type or routing key | Route specific message types to a separate queue/topic/subscription | Only one business domain needs testing |
| Partition | Partition, shard, or message group | Select a subset of partitions/keys/cohorts and assign processing ownership | Preserving order for messages sharing a key or cohort |

No single scope is universally best. Choose based on where processing can be isolated without breaking business invariants.

A crucial principle: **the experiment unit must encompass the stateful or order-dependent unit**. If all events for an order must be processed sequentially, randomly splitting individual messages can send `OrderCreated` to the old version and `OrderPaid` to the new version.

## 3. Understanding broker semantics before splitting consumers

The term "consumer group" does not share identical semantics across systems. You must distinguish at least Kafka, RabbitMQ, and Amazon SQS.

| Broker | Multiple consumers in same group/queue | Creating separate group/queue/subscription |
|---|---|---|
| Apache Kafka | Consumers in the same group split partitions; each partition is assigned to at most one consumer in the group at a time | A different group ID has independent offsets and can read the entire topic per offset policy |
| RabbitMQ | Multiple consumers on the same queue compete for deliveries; prefetch and ack affect distribution | Separate queues bound to the same exchange/routing key can receive independent message copies |
| Amazon SQS Standard | Multiple workers polling the same queue compete for messages; visibility timeout and delete determine delivery lifecycle | Separate queues, often via SNS/EventBridge fan-out, create independent consumption streams |
| Amazon SQS FIFO | Workers on the same queue still compete, but ordering is maintained per `MessageGroupId`; one group can limit parallel processing | Separate queues/subscriptions must preserve `MessageGroupId` semantics and proper deduplication |

With Kafka, two different group IDs do not split the same message set 50/50. Each group can read the entire topic independently, starting from offsets determined by `auto.offset.reset` or stored offsets. If a new group is used for shadowing, it might replay historical data or consume the entire stream; start offset and retention must be explicitly defined.

With RabbitMQ and SQS, two workers on the same queue do not act as a broadcast. They compete for messages. To obtain independent copies, a separate queue/subscription or fan-out mechanism is required.

Never apply Kafka instructions to RabbitMQ/SQS simply because all three use the term "consumer." Verify actual broker semantics, client libraries, and acknowledgement configurations.

## 4. Experimenting by consumer group

Consumer group is the right scope when evaluating a complete subscriber or pipeline with its own processing logic.

### 4.1. Kafka: separate group ID for Candidate

Example:

~~~text
Stable consumer:
  topic = orders
  group.id = orders-processor-stable

Candidate shadow:
  topic = orders
  group.id = orders-processor-candidate-shadow
~~~

The two groups maintain independent offsets. Stable continues handling primary business logic; Candidate reads its own stream for comparison, writing results to a sandbox environment or emitting telemetry only if it is not permitted to perform side effects.

Notes:

- A new group does not automatically start at the current position. Initial offsets depend on configuration and group creation mechanics.
- If Candidate starts from earliest, it may process huge volumes of historical data.
- If it starts from latest, Candidate only sees new messages arriving after the group starts.
- If an identical comparison window is needed, record explicit offset/time ranges and ensure both sides process the same dataset.
- An independent Candidate group does not offload Stable; it adds another read and processing pass.

To switch actual production processing, you cannot simply add a group and let both write. You must decide which group owns side effects, how offsets are handed over, and how to prevent both groups from executing business actions concurrently.

### 4.2. RabbitMQ: separate queue for the new subscriber

In RabbitMQ, multiple consumers on the same queue receive different deliveries. Placing a new version on the same queue as the old version distributes messages based on consumer state, prefetch, and ack speed; this is not a stable cohort split by version or message type.

For independent shadowing, create a Candidate queue and bind it to the same exchange/routing key:

~~~text
Exchange: orders.events
  |-- binding --> orders.stable.queue
  |-- binding --> orders.candidate.shadow.queue
~~~

Both queues receive copies of deliveries. The Candidate queue needs its own policies for TTL, DLQ, retention, and access permissions. Candidate must isolate side effects so it does not create duplicate orders or update real state a second time.

### 4.3. SQS: separate subscription/queue

With SQS, multiple workers polling the same queue compete for messages. For a Candidate consumer to receive copies, a separate queue fed by SNS or EventBridge fan-out is typically used, along with filter policies if event types must be restricted.

The separate queue has its own visibility timeout, redrive policy, DLQ, and retention. Monitor age of oldest message and queue depth, because Candidate can back up even while the main queue remains healthy.

### 4.4. When to choose consumer group scope

Choose this scope when:

- The new consumer changes the entire logic of a subscriber.
- You need to compare an independent pipeline over the same stream.
- You want separate offset/queue state for testing and rollback.
- Message types within the subscriber are tightly coupled and should be processed together.
- Databases, downstream queues, and side effects can be isolated.

Do not pick this scope just because creating a new group ID is easy. If the new group replays the entire topic and executes production side effects, it can duplicate business operations at scale.

## 5. Experimenting by message type

Message-type scope limits the experiment by event type, routing key, topic, header, or schema type.

For example, an order flow contains:

- OrderCreated
- OrderPaid
- OrderCancelled
- InvoiceRequested
- ShipmentRequested

If the new version only changes invoice generation logic, you can scope the experiment to `InvoiceRequested` instead of shifting all order events.

### 5.1. Splitting by message type

- Kafka: use separate topics per domain/event type, or filter inside the consumer. Filtering in the consumer still requires reading records and consuming network/CPU; separate topics clarify routing and ownership.
- RabbitMQ: use exchanges and routing keys to bind specific message types to Stable/Candidate queues.
- SQS: use separate queues and SNS/EventBridge filter policies when architecture supports it; otherwise consumers must read and filter, increasing cost and latency.

Routing key example:

~~~text
orders.created
orders.paid
orders.cancelled
billing.invoice-requested
shipping.shipment-requested
~~~

You can route `billing.invoice-requested` specifically to Candidate while other message types continue going to Stable.

### 5.2. Preserving business workflows

Not every event type is independent. For example:

~~~text
OrderCreated -> OrderPaid -> InvoiceRequested
~~~

If only `InvoiceRequested` goes to Candidate while Candidate depends on state created by Stable consumers, ensure Candidate reads accurate state and has proper permissions. If Candidate processes the invoice and emits new events, control whether Stable continues receiving those downstream events.

Questions to answer:

- Does the message type depend on preceding events?
- Does the same version need to process all events for a single entity?
- Are there compensation or saga events that must stay on the same stream?
- Can events arrive late or out of order?
- Can producers emit new schemas before Candidate consumers are ready?
- Do other consumers understand outputs emitted by Candidate?

If a workflow spans multiple related events, consider routing by aggregate/entity key or partition rather than purely by event type.

### 5.3. When to choose message-type scope

Suitable when:

- Changes affect only a specific domain event or handler.
- Event types can be cleanly routed at the broker.
- Events have schema versions and contract tests.
- Side effects for that message type can be isolated.
- You want to test a low-risk business operation before expanding.

Do not split event types if doing so breaks ordering or corrupts an aggregate's state machine.

## 6. Experimenting by partition or shard

Partition scope fits systems requiring per-key ordering or aiming to limit a rollout to a specific subset of data.

In Kafka, messages with the same key are typically directed to the same partition by the partitioner. Kafka guarantees record ordering within a partition, not globally across all partitions.

Example:

~~~text
key = customer-100 -> partition 2
key = customer-101 -> partition 5
key = customer-102 -> partition 2
~~~

If partition 2 is assigned to Candidate, messages for `customer-100` and `customer-102` flow through Candidate together; partition 5 stays on Stable. This preserves per-partition ordering, though it may not form a balanced business cohort: one partition can contain multiple tenants or high-volume keys.

### 6.1. Kafka partition assignment

Within a consumer group, each partition is assigned to at most one consumer at a time. Adding new-version consumers to the same group triggers the group coordinator to rebalance and distribute partitions per the assignor. This typically does not produce a per-message Canary ratio; each consumer receives a subset of partitions.

If specific partition control is needed:

- Use a custom assignor or manual assignment if architecture permits.
- Explicitly define which partitions belong to Stable and which belong to Candidate.
- Prevent two consumers in the same group from processing the same partition concurrently.
- Monitor rebalances, offset commits, and partition ownership.
- Verify key/ordering semantics are not altered by increasing partition counts or changing partitioners.

A separate Candidate group can read a subset of partitions in shadow mode while the Stable group still reads all partitions. In that case, selected partitions are read twice by two groups; Candidate side effects must be isolated.

When shifting production ownership between two groups, stop or drain the old owner, verify committed offsets, transfer partition ownership, and start the new owner from the exact position. Never allow two groups to execute side effects for the same partition during overlap unless deduplication is guaranteed.

### 6.2. Partition skew and hot partitions

Partitions do not always carry equal traffic. A hot key or large tenant can cause one partition to consume most CPU and throughput.

Monitor:

- Message count and bytes per partition.
- Consumer lag per partition.
- Processing duration and retries per partition.
- Key distribution and hot keys.
- Number of assigned partitions.
- Rebalance frequency and unassigned partition duration.

If 10% of partitions are assigned to Candidate, never assume Candidate receives 10% of CPU or 10% of messages. Measure message counts, payload sizes, and processing costs.

### 6.3. When to choose partition scope

Suitable when:

- Per-key/per-partition ordering must be preserved.
- You want to scope tests by tenant/region if key mapping aligns.
- Consumer state is partitioned.
- Tools exist to clearly orchestrate assignments and offsets.
- Load and key distributions have been measured.

Do not pick partitions solely based on partition count. If a customer tenant spans multiple partitions or a workflow crosses multiple keys, partition scope may not align with business boundaries.

## 7. Comparing the three scopes by risk and operations

| Criterion | Consumer group | Message type | Partition |
|---|---|---|---|
| Blast radius | Entire subscriber or group stream | Specific event types | Subset of partitions/keys |
| Isolation method | Separate group/queue/subscription | Routing/filtering by event type | Partition assignment or cohort key |
| Ordering preservation | Per group/queue semantics | Must verify event chains | Strong within a partition if assigned properly |
| Offset/state | Usually independent with separate group | Depends on topic/queue and route | Offsets must be managed per partition |
| Test load | May reread the entire stream | Depends on routed message types | Depends on partition and key distribution |
| Complexity | Medium | Medium to high if events depend on one another | High during ownership handover |
| Best fit | Full subscriber changes | Single domain handler changes | Key/order-sensitive or cohort changes |
| Primary risks | Duplicate side effects and replay backlog | Broken workflows or schema mismatches | Rebalances, wrong offsets, skew, and ownership overlap |

Quick selection guide:

- Changing the entire consumer pipeline: start with a separate consumer group for shadowing.
- Changing an independent handler: consider message-type routing.
- Changing logic requiring entity ordering: consider partition/key scope.
- If safe side effects cannot be proven, run shadow/read-only first before transferring production ownership.

## 8. Distinguishing shadow consumption from production canary

Two consumers reading the same stream can serve two distinct purposes:

**Shadow consumption:** Candidate reads copies, writes metrics or sandbox results, and executes no production side effects. Stable remains the sole owner.

**Production canary:** Candidate genuinely owns a slice of messages and executes side effects. Stable must not process those same messages unless explicit idempotency/deduplication is designed.

Kafka example:

~~~text
Shadow:
  stable-group    -> topic orders -> production database
  candidate-group -> topic orders -> sandbox / compare-only

Production canary by partition:
  stable-group    -> partitions 0,1,2,3
  candidate-group -> partition 4
~~~

The diagram above is a conceptual ownership model. Standard Kafka consumer groups do not automatically split ownership between two groups; an orchestrator or explicit assignment/routing mechanism is needed. If both groups subscribe to the entire topic, both receive every record independently.

Do not treat shadow responses/results as proof that Candidate can safely commit production data. Shadowing only verifies behaviors that actually execute in the shadow environment.

## 9. Offsets, acknowledgements, and duplicate handling

Queue consumers typically operate under at-least-once or similar semantics. If a worker completes side effects but crashes before acking/committing, the message may be redelivered. Therefore, handlers must be idempotent.

### 9.1. Kafka offsets

- Offsets are stored per consumer group and partition.
- Committing before side effects complete can lose messages if the worker crashes after committing.
- Committing after side effects can cause duplicate processing if crashing before committing.
- Many applications choose at-least-once and design idempotent database writes.
- Kafka transactions can support exactly-once within properly configured Kafka pipelines; they do not automatically make transactions atomic with an external database or API.

### 9.2. RabbitMQ acknowledgements

- Consumers ack after successful processing so the broker deletes the delivery from the queue.
- If a worker crashes before acking, the message can be requeued and redelivered.
- Unbounded requeuing can create poison-message loops; use retry policies and DLQs.
- Excessively large prefetch values hold too many unacked messages on one worker and slow down failover.

### 9.3. SQS visibility timeout

- When a worker receives a message, the message is hidden for the visibility timeout.
- Once processed, the worker deletes the message.
- If the worker fails to delete before timeout expiration, the message can reappear for redelivery.
- Visibility timeout must align with processing duration; long-running jobs may need extensions.
- Standard queues can deliver duplicates; FIFO provides deduplication windows and per-`MessageGroupId` ordering, yet still requires idempotency for side effects outside the broker.

### 9.4. Business idempotency

Use a message ID or business key to guard against duplicate processing:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id, processed_at)
VALUES ('invoice-worker-v2', :message_id, now())
ON CONFLICT (consumer_name, message_id) DO NOTHING;

-- Execute business updates only if a new row was actually inserted.

COMMIT;
~~~

This is a conceptual example. In real code, inspect the insert result before executing side effects and ensure the marker shares the same transaction as database changes. For external APIs or emails, use destination idempotency keys or a transactional outbox.

Do not share the same idempotency namespace between two consumers if the goal is independent processing during shadowing; yet never allow both to execute real side effects. Keep sandbox and production boundaries isolated.

## 10. Ordering and message-type compatibility

A consumer rollout can handle schemas correctly yet violate ordering. For example:

~~~text
AccountCreated
BalanceCredited
BalanceDebited
AccountClosed
~~~

If `AccountClosed` is processed before `BalanceDebited`, business state can become corrupted even though each handler returns success.

Principles:

- Identify the ordering key: account ID, order ID, customer ID, or `MessageGroupId`.
- Keep sequential messages in the same partition/group.
- Do not assume global ordering across partitions.
- With RabbitMQ, multiple consumers and prefetch can make completion order differ from arrival order.
- With SQS Standard, do not rely on FIFO; if ordering is required, consider FIFO and `MessageGroupId`.
- New versions must understand old messages during producer/consumer overlap.
- Never emit new event schemas before all required consumers are compatible.

If message types have workflow dependencies, scope by aggregate key so all events for the same entity are handled by one version during a phase.

## 11. Schema evolution and producer/consumer compatibility

Producers and consumers are usually deployed independently. A new producer may emit new fields while old consumers still run.

Apply additive principles:

- Add optional fields; retain old fields during the compatibility window.
- Consumers ignore unknown fields when the serialization format allows.
- Never change the meaning of existing fields.
- Use schema registries and contract tests to verify backward/forward compatibility.
- Version events when making breaking changes.
- Maintain DLQs and replay plans when consumers fail to parse messages.

Compatibility must be evaluated across every active producer/consumer pair, not just new producers with new consumers.

Example matrix:

| Producer | Consumer v1 | Consumer v2 |
|---|---|---|
| Producer v1 | Supported | Supported if v2 is backward compatible |
| Producer v2 additive | Supported if v1 ignores new fields | Supported |
| Producer v2 breaking | Not supported without an adapter | Supported under new contract |

During rollout, producers may need to continue emitting the old format until old consumers are retired. Never enable dual-format or dual-publish without defining duplicate suppression and ordering controls.

## 12. Metrics and guardrails by experiment scope

Do not measure only received message counts. A new consumer may receive every message yet process slowly, retry heavily, or flood the DLQ.

| Metric | Consumer group | Message type | Partition |
|---|---|---|---|
| Consumer lag / oldest age | By group and topic | By route/type if available | By partition |
| Throughput | Messages/s and bytes/s | Count/bytes by event type | Count/bytes by partition |
| Processing latency | p50/p95/p99 by group/version | By handler/type | By partition |
| Error/retry | By version/group | By event type | By partition |
| DLQ rate | By subscriber | By message type | By partition/key |
| Rebalance/ownership | Rebalance count and duration | Route/binding changes | Assignment and unassigned duration |
| Side effects | DB writes/API calls | By business operation | By key/partition |
| Resources | CPU, memory, concurrency | By handler | By worker/partition |

Guardrails should include:

- Consumer lag stays within SLO.
- Oldest message age does not climb continuously.
- Errors, retries, and DLQ rates stay below thresholds.
- Processing throughput equals or exceeds arrival rate over the required window.
- Zero duplicate business operations.
- Ordering invariants remain unbroken.
- Downstream databases/HTTP services are not overloaded.
- Rebalances are neither prolonged nor continuously repeating.

Low overall queue depth does not always mean a healthy system; messages may be stuck in a single partition or message group. Track lag and oldest age per partition/type wherever the broker supports it.

## 13. Step-by-step consumer rollout procedure

**Step 1 – Survey message flows**

- Inventory topics, queues, exchanges, routing keys, and subscriptions.
- Identify producers, consumers, message schemas, and owners.
- Document ordering keys, partitioning strategies, and offset/ack semantics.
- Identify all side effects and downstream dependencies.

**Step 2 – Choose scope**

- Consumer group when changing an entire subscriber.
- Message type when handlers are independent with clear routing.
- Partition/key when per-entity ordering or cohort isolation is required.
- Document rationale and blast radius of the choice.

**Step 3 – Prepare Candidate**

- Pin image digest and release ID.
- Create separate groups/queues/subscriptions if running shadow mode.
- Set start offsets/times or capture windows.
- Isolate databases, output topics, emails, payments, and external APIs.
- Configure isolated DLQ/retry policies.

**Step 4 – Small shadow or canary**

- Start with a low-risk message type/partition or small cohort.
- If shadowing, commit no production side effects.
- If production canary, transfer ownership explicitly so each message has a single responsible processor.
- Monitor lag, latency, errors, retries, and output diffs.

**Step 5 – Expand**

- Add more message types, partitions, or consumer cohorts.
- Verify each wave before advancing.
- Preserve ordering and idempotency.
- Check downstream capacity and backlogs.

**Step 6 – Complete**

- Transfer ownership of remaining scopes.
- Verify Stable no longer processes migrated messages.
- Monitor DLQ, backlogs, and business invariants.
- Retain the old version for an appropriate rollback window.

## 14. Safe consumer rollback

Rollback must be planned before starting. It is not simply scaling the new version to 0 while it owns partitions, holds unacked messages, or has committed offsets.

General sequence:

1. Halt scope expansion and pause delivery of new messages to Candidate.
2. Identify which partitions/message types/groups Candidate owns.
3. Allow in-flight messages to finish or perform graceful worker shutdown.
4. Verify committed offsets or properly acked/deleted messages.
5. Audit persisted side effects and idempotency markers.
6. Return ownership to Stable or start Stable at the correct offset/queue state.
7. Monitor duplicates, missing messages, lag, and DLQ.
8. Preserve logs and checkpoints for investigation.

With Kafka, never arbitrarily reset offsets to earliest: this can reprocess massive message volumes and repeat side effects. If Candidate used a separate group for shadowing, Stable's offsets remain untouched; you can stop the shadow group without modifying Stable offsets.

With RabbitMQ, messages already acked on the main queue cannot be "put back" simply by scaling up the old consumer. Appropriate retry/replay mechanisms or message archives are required. With SQS, deleted messages do not automatically return; DLQs, event archives, or replay sources are needed if replay is required.

Code rollback does not undo data or events emitted by Candidate. If Candidate emitted new events, old consumers must be compatible with them, or adapters/compensations are required. Never let Stable and Candidate emit the same business events simultaneously without deduplication.

## 15. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Adding a new version to the same Kafka group expecting weighted per-message traffic splitting | Partitions are assigned by rebalance, not arbitrary request ratios | Understand partition assignment and use controllable scopes |
| Creating a new Kafka group and letting it write to production | Both groups process the same stream and create duplicate side effects | Use sandbox shadows or coordinated ownership transfer |
| Adding new workers to the same RabbitMQ/SQS queue to shadow | Workers compete for messages; Stable stops receiving those messages | Use separate queues/subscriptions with fan-out |
| Splitting message types while ignoring workflow dependencies | Subsequent events reach consumers lacking required state | Scope by aggregate/order or route the entire chain |
| Selecting 10% of partitions assuming 10% of load | Partition skew creates uneven load | Measure message counts, bytes, and processing costs |
| Committing offsets before side effects | Crashes can lose business work | Commit after processing or use proper transactions |
| Acking/deleting before persisting data | Messages vanish from queue before business operations finish | Atomic DB transactions/inbox/outbox and ack after commit |
| Retrying poison messages infinitely | Backlogs and costs spike | Enforce retry limits, backoff, and DLQs |
| Skipping schema compatibility checks | New or old consumers fail to parse events | Run contract tests and sequence producer/consumer rollouts |
| Arbitrarily resetting offsets on rollback | Duplicate or skipped messages | Save checkpoints and plan ownership/offset restoration |

## 16. Practice exercise: scoping an order-processing consumer

Perform in a lab or staging environment with a test broker. Use an order flow containing `OrderCreated`, `OrderPaid`, `InvoiceRequested`, and `ShipmentRequested`. Do not connect Candidate to production payments, emails, or webhooks.

**Step 1 – Survey the broker**

- Record broker type and version.
- List topics/queues/exchanges, partitions, and routing keys.
- Identify consumer groups, ack/offset mechanics, and retry/DLQ setups.
- Record ordering keys and schema versions.

**Step 2 – Test consumer group scope**

- Create a separate Candidate group or queue/subscription.
- Define start offset/time.
- Read the same message set as Stable.
- Write output to a sandbox.
- Compare business results and processing latency.
- Confirm Candidate triggers zero production side effects.

**Step 3 – Test message-type scope**

- Select `InvoiceRequested` as the test message type.
- Route or filter this message type to Candidate.
- Verify related events still retain required state.
- Monitor schema rejections, retries, and DLQ.

**Step 4 – Test partition scope**

- Select specific partitions or key cohorts.
- Verify ordering within each partition.
- Measure message counts, bytes, lag, and processing time.
- Simulate a hot partition in the lab and observe load skew.
- Confirm no two owners execute production side effects concurrently.

**Step 5 – Simulate failures**

- Slow down Candidate or crash it before commit/ack.
- Observe redeliveries, duplicates, and offsets.
- Inspect idempotency markers.
- Route failing messages to the DLQ per policy.

**Step 6 – Rollback**

- Pause Candidate.
- Return ownership to Stable for the chosen scope.
- Verify offsets/acks and in-flight messages.
- Compare received, completed, retried, and DLQ message counts.
- Verify zero missing or duplicate business operations.

### Record sheet

| Item | Result to record |
|---|---|
| Broker | Kafka, RabbitMQ, SQS, or other system |
| Scope | Consumer group / Message type / Partition |
| Routing | Group ID, topic/queue, routing key, or partition set |
| Ordering | Key, partition, `MessageGroupId`, and invariants |
| Offset/ack | Commit, ack, visibility timeout, and checkpoints |
| Candidate | Version, release ID, and image digest |
| Isolation | DB, output topics, APIs, and side effects |
| Throughput | Messages/s, bytes/s, and processing duration |
| Backlog | Lag, oldest age, retries, and DLQ |
| Rollback | Ownership, offset/ack, and outcome |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 17. Completion criteria

A consumer rollout has an appropriate experiment scope when the operations team proves:

- Broker and consumer group/queue/subscription semantics are explicitly identified.
- The experiment unit aligns with business boundaries and message ordering.
- Choosing consumer group, message type, or partition has clear rationale and blast radius.
- Shadow consumption is isolated from production side effects.
- Production canaries maintain clear ownership without unintended dual processing of any message.
- Offsets, acks, visibility timeouts, retries, and DLQs are controlled.
- Idempotency protects side effects upon redelivery.
- Ordering keys and schema compatibility are verified.
- Lag, throughput, latency, errors, retries, and DLQ are observed for the exact scope.
- Rollback restores ownership without arbitrary offset resets or message loss.
- Evidence supports decisions to proceed, hold, or roll back.

Selecting an experiment scope for a consumer is a decision about ownership and data consistency, not merely splitting a traffic percentage. Consumer groups isolate subscribers, message types bound a business class, and partitions preserve ordered streams. Only when broker semantics, offsets/acks, side effects, and ordering are clearly understood can operations expand incrementally and roll back without losing or duplicating messages.
