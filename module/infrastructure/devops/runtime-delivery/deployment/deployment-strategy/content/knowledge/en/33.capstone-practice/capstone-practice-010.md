# Replacing Consumers Under Load and Verifying Backlog, Duplicate Processing, and Data Consistency

Replacing a consumer version while producers continue publishing messages is a stateful deployment problem. During the transition, queues or streams keep receiving new events, old consumers may be mid-batch, messages may be redelivered, and the new consumer must process both backlogged legacy messages and newly published ones. Merely swapping the image and verifying the process is Ready does not prove zero messages were lost, zero business actions ran twice, or final data remains consistent.

This capstone belongs to the **Capstone Practice** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners replace consumers under live load, manage backlog and in-flight messages, transition producers/consumers within compatibility windows, control retries and duplicate deliveries, reconcile business outcomes, observe queues/streams, and perform controlled rollback on Kubernetes or the cloud.

## 1. Objectives and Success Criteria

In this exercise, an Order Processing system continuously receives orders. Consumer v1 processes queue events to update orders, reserve inventory, and emit downstream commands. The team must deploy consumer v2 with schema and processing logic changes without stopping producers.

Outcomes to prove:

1. Producers continue publishing events throughout the release within agreed limits.
2. Consumer v1 and v2 coexist safely during the compatibility window.
3. Consumer v2 handles legacy messages remaining in the backlog.
4. In-flight messages complete, acknowledge, or retry under clear semantics.
5. Redeliveries/duplicates create zero duplicate orders, reservations, or side effects.
6. Backlog does not grow uncontrollably and oldest message age stays within SLO.
7. Zero events are lost between receive, processing, and acknowledgement/checkpoint.
8. Business data reconciles by event ID and business key.
9. Rollout can pause, roll back, or roll forward without corrupting checkpoints and state.
10. Release includes sufficient telemetry and evidence to reconstruct every step.

Do not treat successful invocation counts as sole proof. One invocation may receive an already-processed message; conversely, one invocation may process a batch where only some items succeed. Distinguish delivery, processing attempt, and business completion.

## 2. Practice System Context

### Architecture

~~~text
                 Web / Mobile / Partner
                           |
                           v
                     Order API
                           |
                           v
                     Order Database
                           |
                           v
                    Outbox Publisher
                           |
                           v
                   Order Events Queue
                           |
                 +---------+---------+
                 |                   |
                 v                   v
            Consumer v1          Consumer v2
            Stable pool          Candidate pool
                 |                   |
                 +---------+---------+
                           |
                           v
                 Processing Database
                           |
              +------------+------------+
              |                         |
              v                         v
       Inventory Service          Fulfillment Event
              |
              v
       Reservation Ledger
~~~

Producers write Orders and outbox events in one transaction. Publishers push events to the queue. Consumers read events, check idempotency, update processing state, and call required dependencies. Consumers may run on a Kubernetes Deployment, VM worker pool, or serverless event source.

### Assumed Parameters

| Attribute | Exercise Value |
| --- | ---: |
| Producer arrival rate | 250 events/second |
| Initial backlog | 180,000 messages |
| Consumer v1 | 10 workers |
| Sustainable throughput per worker | 35 events/second |
| Theoretical v1 total throughput | 350 events/second |
| p95 processing duration | 450 ms |
| Batch size | 10 messages |
| Message visibility/lease | 60 seconds |
| Function/worker processing deadline | 40 seconds per batch |
| Retry policy | Bounded, with backoff and DLQ |
| Candidate v2 | Starts with 2 workers |

These numbers are solely for calculations and drills. In real systems, measure throughput at SLO, processing latency, concurrency, queue semantics, and dependency limits. Never treat short-term burst peaks as safe sustained capacity.

### Changes in v2

Consumer v2 must:

- Read both v1 and v2 event schemas.
- Store a processing source/version field for auditing.
- Add a reservation reference to processing records.
- Call the Inventory API using the new contract.
- Emit `FulfillmentRequested` v2 once an order is confirmed.

During the compatibility window, v1 may still receive v1 events. v2 must not require producers to emit schema v2 before all necessary consumers can read it.

## 3. Data Invariants to Preserve Throughout the Exercise

Before deploying, define verifiable invariants. These business conditions must never break even if consumers retry, restart, or switch versions.

### Event Invariants

- Each event carries a stable `event_id` from the producer.
- One event may have multiple delivery attempts.
- Each event has at most one valid business completion outcome.
- Incomplete events must remain traceable in pending, in-flight, retry, or DLQ states.
- Never mark an event completed before required side effects are durably persisted.

### Order and Reservation Invariants

- Each `order_id` has one canonical order record.
- Inventory reservation operations carry a stable idempotency key.
- Reservations must never be duplicated on event redelivery.
- Fulfillment events emit only once order state meets preconditions.
- If side-effect outcome is unknown, reconcile before retrying.

### Event Ledger Invariants

At any point in time, for the set of unique events published within exercise scope, every event must have an explainable state:

~~~text
PUBLISHED
   |
   +--> PENDING
   |
   +--> IN_FLIGHT
   |
   +--> COMPLETED
   |
   +--> RETRY_WAIT
   |
   +--> DLQ / QUARANTINED
   |
   +--> EXPLICITLY_CANCELLED (only when business rules permit)
~~~

A delivery attempt is not a unique event. One event delivered three times remains one `event_id`. When reconciling, count distinct `event_id`s by final state and track attempt counts separately.

Conceptual reconciliation check:

$$
UniquePublished =
Completed + Pending + InFlight + RetryWait + DLQ + ExplicitlyCancelled
$$

States in this equation must be mutually exclusive at the same point in time and scope. Queue metrics are often approximate; use the event ledger or authoritative business data store for exact verification.

## 4. Distinguishing Backlog, In-Flight, Retries, and Duplicates

| Concept | Meaning | How to Observe |
| --- | --- | --- |
| Backlog | Messages waiting for consumer processing | Visible count, stream lag, oldest age |
| In-flight | Messages received but not yet acked/checkpointed | Invisible count, leases, active batches |
| Retry | A new attempt after error/pause | Receive count, retry counter, retry schedule |
| Duplicate delivery | Same event delivered multiple times | Stable `event_id` appearing across attempts |
| Duplicate business effect | Multiple side effects created for one operation | Unique business keys, ledgers, provider references |
| DLQ | Events isolated from the main flow per policy | DLQ depth, reason, oldest age |
| Replay | Old events resubmitted for processing | Replay batch ID, source event ID, target version |

Duplicate delivery can be normal behavior on an at-least-once queue. The goal is preventing duplicate business effects. Never set a target of "zero messages ever see receive count > 1" if the platform does not guarantee exactly-once delivery.

## 5. Assessing Backlog and Processing Capacity Before Release

Backlog shrinks only when successful processing rate exceeds incoming message rate. Let:

- B: messages waiting in backlog.
- λ: incoming message arrival rate per second.
- μ: total consumer throughput per second.

When μ exceeds λ, ideal approximate drain time is:

\[
T_{drain} \approx \frac{B}{\mu-\lambda}
\]

With a 180,000-message backlog, 250 events/s arrival rate, and 350 events/s consumer throughput:

\[
T_{drain} \approx \frac{180.000}{350-250}
= 1.800 \text{ seconds} = 30 \text{ minutes}
\]

This is an idealized estimate. It ignores retries, poison messages, batch overhead, throttling, partition skew, downstream latency, scale-out delays, and uneven arrival bursts.

### When Throughput Is Less Than Arrival Rate

If consumers process only 220 events/s while producers emit 250 events/s:

\[
\Delta B = 250 - 220 = 30 \text{ events/s}
\]

Backlog grows by roughly 30 messages per second. Raising consumer concurrency helps only if the database, Inventory API, and broker retain capacity. When dependencies are saturated, adding workers can worsen performance.

### Capacity Gate

Before ramping candidate traffic or migrating more consumers:

- Measured throughput at SLO exceeds arrival rate with headroom.
- Oldest message age is not rising continuously.
- Database connections/query latency remain within budget.
- Inventory API retains quota/concurrency headroom.
- Retry rates and DLQ are not spiking abnormally.
- Ready worker counts and partition assignments match expectations.
- Stable consumers retain enough capacity for rollback.

## 6. Producer-Consumer Compatibility Matrix

During rollout, producers and consumers may run multiple versions concurrently. Build the matrix before deploying.

| Producer | Consumer v1 | Consumer v2 | Verification Requirement |
| --- | --- | --- | --- |
| Producer v1 / event schema v1 | Supported | Must support | Candidate reads legacy backlog |
| Producer v2 / event schema v2 | Supported only if expanded | Supported | Never send new schema to incompatible old consumers |
| Retry event v1 | Supported | Must support | Retries must not depend on current producer version |
| DLQ replay event v1 | Supported per policy | Must support or adapt | Historical events still have a valid path |

### Safe Ordering

1. Expand consumer v2 to read both schema v1 and v2.
2. Deploy candidate v2 receiving zero production messages or a small cohort.
3. Run contract tests with both old and new events.
4. Transition consumers as planned.
5. Only after all required consumers support schema v2, allow producers to emit v2.
6. Retain v1 support throughout queue retention, retry, and DLQ replay windows.

Do not equate application version with schema version. Producer v1 may emit schema v2 if configured, and producer v2 may continue emitting schema v1 to maintain compatibility.

## 7. Choosing a Consumer Transition Pattern

No single pattern fits every queue/stream. Choose based on ordering, partitions, consumer groups, acknowledgement semantics, and message routing capability.

| Pattern | Description | Best Fit | Risks to Control |
| --- | --- | --- | --- |
| Rolling consumer pool | Replace workers in batches; old and new overlap | Shared queues, independent messages, compatible consumers | Same event may redeliver; drain and idempotency |
| Blue-Green consumer pool | Build new pool, validate, then switch subscription/traffic | Controllable consumer ownership or queue subscriptions | Two pools polling together may duplicate work without distribution control |
| Canary consumer cohort | Shift a slice of partitions/message groups/queues to v2 | Clear routing/cohorts with ordering preserved | Splitting groups/partitions wrongly breaks ordering |
| Shadow consumer | Read event copies to compare outputs without side effects | Safe event replication/fan-out exists | Must create zero real side effects; outputs may drift by timing/data |
| Recreate consumer | Stop v1, then start v2 | Maintenance window or large queue buffer available | Backlog grows during gap; restarts redeliver in-flight items |

### Rolling Consumer Pool

Fits independent messages with idempotent consumers. Stop polling new batches on a v1 group, drain active batches, then scale down v1 and scale up v2. Monitor version mix and partition/lease ownership.

### Blue-Green Consumer Pool

Switch queue subscriptions or consumer groups per broker semantics. If v1 and v2 poll the same queue simultaneously, the broker distributes messages across both; that can serve canary goals, yet must not be mistaken for controlled isolation without idempotency.

### Canary Consumer Cohort

Prefer splitting by message group or partition when ordering matters. Pick a measurable, rollbackable cohort. Never split individual messages randomly if business flows require per-`order_id` ordering.

### Shadow Consumer

Shadow processing helps compare v2 outputs against v1 before allowing v2 to trigger side effects. Shadow consumers must run read-only or against dependency sandboxes. Calling real Inventory reserve or Payment APIs during shadow creates duplicate transactions.

## 8. Designing Idempotency and Preventing Duplicate Business Effects

Consumers must assume any event can be redelivered. Use a stable `event_id` or operation key preserved by the producer across all retries.

### Inbox / Processed Event Table

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name       VARCHAR(100) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    schema_version      INTEGER NOT NULL,
    processing_status   VARCHAR(24) NOT NULL,
    result_reference    VARCHAR(128),
    first_seen_at       TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The unique key protects event claiming per consumer. When two workers receive the same event concurrently, only one can claim it. The other reads the existing status and skips re-executing side effects.

### Consumer Pseudocode

~~~text
handle(event):
    validate_schema(event)
    key = stable_event_id(event)

    begin transaction
      claimed = insert_inbox_if_absent(key, status="IN_PROGRESS")
      if not claimed:
          existing = read_inbox(key)
          if existing.status == "COMPLETED":
              return ALREADY_PROCESSED
          if existing.status == "IN_PROGRESS":
              return RETRY_LATER_OR_CHECK_LEASE

      apply_local_business_update(event)
      write_outbox_event_if_needed(event)
      mark_inbox_completed(key)
    commit transaction

    acknowledge_message()
~~~

This is conceptual pseudocode. When side effects invoke external services, a local database transaction cannot span those calls. Use provider idempotency keys, transactional outbox, operation state machines, or reconciliation.

### `IN_PROGRESS` State

If a worker claims an event and crashes, the record remains `IN_PROGRESS`. Store owner, lease expiry, or heartbeat so recovery identifies stale claims. Never delete `IN_PROGRESS` immediately because the old worker might still be executing the side effect.

### Distinguishing Duplicate Delivery from Duplicate Operation

Track attempt counts separately:

~~~text
event_id=evt-1001
delivery_attempts=3
business_effect_count=1
final_status=COMPLETED
~~~

Expected result: multiple deliveries may occur, yielding one valid business effect.

## 9. Handling Side Effects Across Inventory and Fulfillment

In this exercise, consumers create reservations and emit `FulfillmentRequested`. Both actions require deduplication.

### Inventory Reservation

- Derive the operation key from `order_id` and reservation operation.
- Inventory service must deduplicate keys or return existing reservations.
- Persist the reservation reference in the processing record.
- On timeout, query reservation state before retrying.

### Fulfillment Events

- Write outbox records inside the same transaction updating order/processing state.
- Publishers emit events from outbox under retry policies.
- Events carry stable `event_id`s.
- Downstream consumers also implement inbox/idempotency.

### Never Assume End-to-End Exactly-Once

Queues may offer scoped deduplication features, yet cannot wrap your database, Inventory API, and Fulfillment consumers in a single atomic transaction. Practical designs combine at-least-once delivery with idempotent business operations.

## 10. Batch Processing and Proper Acknowledgements

Consumers may receive multiple messages per batch. When one item fails, check what the event source supports:

- Ack entire batch on handler success.
- Retry entire batch when one item fails.
- Partial batch response listing only failed items.
- Checkpoint up to the last contiguous processed record in a stream.

Never ack an entire batch while an item remains incomplete. Equally, never blindly retry the whole batch if other items already produced side effects unless per-event idempotency is in place.

### Safe Batch Workflow

1. Validate each item.
2. Claim each item's idempotency key.
3. Process and durably store outcomes.
4. Record succeeded and failed items.
5. Return partial failures/checkpoints matching the broker contract.
6. Keep succeeded items idempotent when the batch redelivers.

### Batch Size and Processing Duration

Larger batches lower overhead yet increase:

- Invocation duration.
- Messages retried together on failure.
- Memory footprint and payload size.
- Blast radius on schema/logic bugs.
- Concurrent operations hitting dependencies.

Size batches based on p95 processing time, visibility/lease duration, timeouts, downstream capacity, and ordering.

## 11. Draining Consumer v1 Before Scaling Down or Stopping

Consumers need a dedicated graceful shutdown sequence:

1. Stop polling/accepting new batches.
2. Mark the worker `Draining`.
3. Finish in-flight messages within the deadline.
4. Persist business state and inbox/outbox entries.
5. Ack completed messages.
6. For unfinished messages, let leases expire or explicitly release/requeue per supported semantics.
7. Commit stream checkpoints up to the last contiguous processed offset.
8. Close connections and exit the process.

### Queue Visibility Timeouts

Visibility/lease duration must exceed maximum processing time plus margin, or the consumer must renew leases properly. If a lease expires while an old worker is still running, another worker can pull the same event. Idempotency remains mandatory even with well-tuned timeouts.

### Stream Checkpoints

Advance checkpoints only past records durably processed in required order. If a record fails, do not checkpoint past it when ordering is required. After a rebalance, uncheckpointed records may redeliver.

### Kubernetes Shutdown

For Kubernetes-hosted workers, configure:

- Readiness/consumer serving state.
- `preStop` or shutdown hook to stop polling.
- `SIGTERM` handler.
- `terminationGracePeriodSeconds` long enough for the slowest batch.
- PodDisruptionBudget where appropriate.
- Rollout `maxSurge`/`maxUnavailable` aligned with partitions/consumer groups.

Never scale a Deployment to 0 before draining or checkpointing. On forced termination, prepare for redeliveries and verify idempotency.

## 12. Data Compatibility and Schema Migration

Consumer v2 must read messages already sitting in the queue, including events produced by old releases. Never assume the backlog contains only the latest schema.

### Schema Rules

- Include an explicit `schema_version`.
- Add optional fields before making fields required.
- Consumers handle defaults/unknown fields per contract.
- Never alter field meanings without versioning.
- Keep legacy readers active throughout queue retention and DLQ replay windows.
- Producers emit new schemas only after required consumers support them.
- Provide adapters/upcasters if historical events cannot be parsed directly.

### Event Example

~~~json
{
  "event_id": "evt-order-9001",
  "event_type": "OrderSubmitted",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:15:00Z",
  "data": {
    "order_id": "ord-9001",
    "tenant_ref": "cohort-enterprise",
    "currency": "VND",
    "total_minor_units": 2450000,
    "delivery_window": {
      "start": "2026-12-01T08:00:00Z",
      "end": "2026-12-01T12:00:00Z"
    }
  }
}
~~~

Consumer v2 must read schema v1 lacking `delivery_window` and apply safe defaults. Do not treat `tenant_ref` in this example as raw identity; real systems require data classification and privacy controls.

### Expand–Migrate–Contract

1. Expand the database schema so v1 and v2 coexist.
2. Deploy v2 supporting old and new event schemas.
3. Backfill or convert data in batches.
4. Switch producers to emit new events.
5. Drain queues, retries, and DLQ of legacy events.
6. Confirm zero consumers remain needing old fields/schemas.
7. Contract in a separate release after the rollback window.

## 13. Monitoring Backlog and Drain Capability

Do not watch queue depth alone. A large backlog with stable oldest message age may be benign; a small backlog with messages aging past SLO indicates stuck partitions.

### Required Metrics

| Metric | Meaning |
| --- | --- |
| Visible/backlog count | Messages waiting |
| In-flight/invisible count | Messages received, unacked |
| Oldest message age | Age of the oldest queued message |
| Arrival rate | Producer publish rate |
| Completion rate | Consumer completion rate |
| Consumer lag | Distance behind stream head |
| Active workers/partitions | Active processing capacity |
| Processing duration p50/p95/p99 | Execution latency |
| Retry/receive count | Redelivery volume |
| DLQ depth/age | Quarantined messages |
| Duplicate idempotency hits | Redelivered events already completed |
| Business completions | Orders/reservations finalized |

### Calculating Net Drain Rate

$$
NetDrainRate = CompletionRate - ArrivalRate
$$

If `NetDrainRate` is less than or equal to 0, backlog will not shrink. Add workers only when dependencies retain capacity and throughput can genuinely scale.

### Forecasting Drain Time

Re-measure each window:

- Current backlog.
- Recent arrival rate.
- Successful completion rate.
- Retry overhead.
- Oldest message age.

Do not extrapolate from short intervals if traffic is seasonal. Use p95/p99 or peak-hour forecasts for deadline-bound releases.

## 14. Autoscaling Consumers Under Load

Consumers can scale on queue depth, oldest age, stream lag, or custom metrics. Low CPU does not prove backlog is draining smoothly; workers may be I/O-bound or blocked on dependencies.

### Worker Capacity Math

If one worker completes an average of 35 events/s and producers emit 250 events/s, achieving a 100 events/s net drain requires 350 events/s total completion:

\[
N = \left\lceil \frac{350}{35} \right\rceil = 10 \text{ workers}
\]

This is an ideal calculation. Add headroom for p95 processing times, retries, batch inefficiencies, and dependency limits. Check concurrency quotas and connection budgets.

### Autoscaling Bounds

- Min/max workers.
- Max concurrency against Inventory/database.
- Queue partition/message group parallelism.
- Batch size.
- Scale-up stabilization.
- Scale-down stabilization.
- Worker warm-up and image pull time.
- Broker and downstream quotas.

If a queue has 8 partitions, scaling consumers to 30 may yield zero extra throughput. With FIFO message groups, ordering constrains parallelism.

### Preventing Retry Storms

When Inventory API errors, aggressive consumer retries can overwhelm the dependency. Use backoff/jitter, concurrency caps, circuit breakers, and DLQ policies. Never autoscale aggressively just to burn down backlog while a dependency is still impaired.

## 15. Canarying Consumers Under Load

Canary requires a message-splitting approach that preserves ordering and observability. Options:

- Separate message group/partition cohorts.
- Use a dedicated queue/subscription receiving event copies.
- Route a specific tenant cohort to the new consumer.
- Use weighted invocations/aliases if supported by the event source and semantics permit.

### Canary by Partition/Message Group

Fits when partition/group keys stay stable on `order_id` or tenant. Each key preserves deterministic ordering. Move selected groups to v2 while keeping the rest on v1.

### Canary by Shadow Queue

Producers or brokers fan out events to a shadow subscription. Consumer v2 runs read-only/sandboxed to compare outputs against v1. Never create real reservations or payments in shadow mode.

### Canary by Weighted Invocation

On some serverless platforms, aliases split invocations across versions. However, invocation share rarely equals business-message share due to varying batch sizes, retries, and durations. Measure distinct event IDs and business completions per version.

### Promotion Gates

- Candidate reads old and new schemas cleanly.
- Zero duplicate business effects in validation samples.
- Errors/timeouts remain within thresholds.
- Oldest age and consumer lag do not climb continuously.
- Candidate throughput exceeds its arrival share.
- Inventory/database retain headroom.
- Data reconciliation passes.
- Stable consumers retain rollback capacity.

Never promote solely because candidate processes are healthy or invocation success rates look high.

## 16. Reconciling Data and Detecting Lost/Duplicate Messages

Reconciliation compares event emission, consumer ledgers, and business states.

### Datasets to Cross-Check

- Producer outbox or event publication ledger.
- Broker/queue/stream inventory.
- Consumer inbox/processed event ledger.
- Order processing state.
- Inventory reservation ledger.
- Fulfillment outbox/event ledger.
- DLQ and replay records.

### Distinct Event Counting

Reconcile by `event_id`:

- Unique published events.
- Unique completed events.
- Pending/in-flight/retry events.
- DLQ/quarantined events.
- Explicitly cancelled events.

Never compare raw delivery attempts against order counts. One event may deliver multiple times; one order may emit multiple events.

### Business Key Checks

Examples:

- Each `order_id` has one order creation.
- Each `order_id` has one active inventory reservation per operation.
- Each fulfillment request has one logical event.
- Payment operations carry unique provider references.

If duplicates appear, determine whether they are duplicate event deliveries, duplicate inbox rows, or duplicate external side effects. Each requires distinct remediation.

### Data Consistency Queries

~~~sql
SELECT
    event_id,
    COUNT(*) AS inbox_rows
FROM consumer_inbox
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

If the primary key is `(consumer_name, event_id)`, this query detects duplicates across consumer namespaces. Filter by specific consumers and cross-check operation states as needed.

Check duplicate reservations per order:

~~~sql
SELECT
    order_id,
    operation_type,
    COUNT(*) AS active_reservations
FROM inventory_reservations
WHERE status IN ('ACTIVE', 'CONFIRMED')
GROUP BY order_id, operation_type
HAVING COUNT(*) > 1;
~~~

This is an illustrative query. Business rules may legitimately allow multiple reservations per SKU/warehouse; add appropriate business keys before concluding duplication.

### Reconciliation Must Not Add Dangerous Load

Run queries on replicas/warehouses or in bounded batches. Avoid full-table scans on primary during incidents if latency could degrade. Save query IDs, time windows, and snapshots/references for reproducibility.

## 17. DLQ and Replays During Consumer Transitions

The DLQ may hold events produced by legacy producers or old schemas. Consumer v2 must handle them or have an explicit adapter.

Before replaying:

1. Classify why messages landed in the DLQ.
2. Check `schema_version` and producer version.
3. Determine whether business operations partially completed.
4. Inspect reservation/payment/fulfillment state.
5. Select the matching consumer version or adapter.
6. Replay a small batch preserving original event IDs.
7. Monitor duplicates, retries, and dependency capacity.
8. Record replay batch ID and reconciliation results.

Never replay the entire DLQ immediately after deploying v2. Messages may sit in the DLQ due to permanent business errors rather than bugs fixed in v2.

## 18. Rolling Back Consumers Without Losing Checkpoints

Consumer rollback must distinguish code version, subscription ownership, and message state.

### Pre-Rollback Conditions

- Consumer v1 can read data written by v2.
- v1 understands events/schemas emitted while v2 ran.
- Checkpoints/offsets were never committed past unfinished records.
- In-flight messages are acked, released, or safe for redelivery.
- Idempotency store is shared or compatibly migrated.
- External side effects have been reconciled.
- Stable capacity suffices for backlog and arrival rate.

### Rollback Sequence

1. Pause promotion and record release/version state.
2. Stop moving additional partitions/message groups to v2.
3. Stop polling on candidate via graceful shutdown.
4. Drain active batches; ack completed items.
5. Do not advance checkpoints past unprocessed records.
6. Transfer subscription/ownership back to v1 per broker semantics.
7. Verify v1 picks up pending/retry messages.
8. Monitor backlog, oldest age, duplicates, and business completions.
9. Reconcile events, orders, reservations, and fulfillments.
10. Keep v2 evidence for investigation; do not delete needed state.

### When Rollback Is Impossible

If v2 wrote schemas/events v1 cannot parse, or side effects cannot be reversed:

- Pause consumers or throttle producer rate if business allows.
- Hold messages in the queue or quarantine them.
- Ship a compatible v2 hotfix.
- Use an adapter to translate schemas.
- Roll forward the consumer.
- Reconcile and compensate side effects.

Never rewind checkpoints arbitrarily. Replaying from old offsets can create duplicates; advancing checkpoints can skip unprocessed messages.

## 19. Comparing Consumer Deployment Strategies

| Strategy | How Consumers Transition | Pros | Primary Risks |
| --- | --- | --- | --- |
| Recreate | Stop v1, then start v2 | Simple; two versions never poll concurrently during gap | Backlog grows; in-flight redelivery; processing downtime |
| Rolling Update | Replace workers in batches | Continuous consumers; gradual rollout | Version overlap, duplicates, and partition rebalances |
| Blue-Green | Build v2 pool, then switch subscription/ownership | Pre-validate candidate; clear rollback pool | Requires ownership control and state compatibility |
| Canary | Shift subset of partitions/groups/cohorts | Bounded blast radius; observe v2 behavior | Ordering, cohort skew, and per-version metrics |

### Recreate

Fits only when queues can buffer during downtime, backlog age stays within SLO, and message semantics support redelivery. Requires drain/checkpoint before stopping.

### Rolling Update

Fits stateless or externalized-state consumers with idempotency and safe rebalancing. Set `maxUnavailable`/`maxSurge` according to partitions/concurrency and downstream capacity.

### Blue-Green

Fits when a separate candidate pool can stand up and switch subscriptions/consumer groups cleanly. Never let two pools consume the same logical partition without ownership controls.

### Canary

Fits when cohorts split cleanly while preserving ordering. Monitor business completions and duplicate effects rather than invocation counts alone.

## 20. Testing Under Load and Failure Injection

A capstone must test both nominal runs and controlled failures.

### Test Matrix

| Scenario | How to Execute | Expected Result |
| --- | --- | --- |
| High backlog | Build queue backlog pre-release | Candidate drains backlog per net drain math |
| Continuous producer | Sustain steady arrival rate during deploy | Zero lost events; oldest age within SLO |
| Consumer crash | Kill worker after claiming event | Redelivery causes zero duplicate effects |
| Timeout after side effect | Inject timeout after successful reservation | Retry checks state and skips second reserve |
| Partial batch failure | Fail one item inside a batch | Only failed item retries if broker supports it |
| Legacy schema | Feed v1 event to v2 | v2 parses and processes accurately |
| New schema | Feed v2 event to supported consumers | Zero parse/contract failures |
| Partition rebalance | Restart consumer mid-processing | Checkpoints and ordering preserved |
| DLQ replay | Replay legacy events | Idempotency and schema adapters work |
| Rollback | Return ownership to v1 | Backlog continues draining and data stays consistent |
| Dependency throttling | Rate-limit Inventory API | Backpressure, retries, and backlog behave safely |
| Duplicate publish | Publish identical `event_id` repeatedly | Single valid business completion |

### Safe Failure Injection

- Use test tenants and sandbox dependencies.
- Cap event volume and test duration.
- Never kill workers arbitrarily in production.
- Never trigger real payments/shipments when testing duplicates.
- Tag correlation IDs and test run IDs.
- Clean up and reconcile after every run.

## 21. Observability and Release Campaign Dashboard

Dashboards must link release versions to queue health and business outcomes.

### Row 1 — Producer and Queue

- Arrival rate by producer version.
- Unique published event count.
- Visible backlog.
- Oldest message age.
- In-flight/invisible count.
- Partition/consumer lag.

### Row 2 — Consumer

- Active workers/replicas.
- Consumer version and config revision.
- Completion rate by version.
- Processing duration p50/p95/p99.
- Retry/receive counts.
- Batch partial failures.
- Checkpoint/rebalance events.

### Row 3 — Data Correctness

- Inbox completed unique events.
- Duplicate idempotency hits.
- Business operation counts.
- Reservation duplicate checks.
- Outbox pending/published.
- Reconciliation mismatches.

### Row 4 — Recovery

- DLQ depth/oldest age.
- Replay batch status.
- Rollback/roll-forward events.
- Stable/candidate capacity.
- Dependency throttling/latency.
- Data repair/compensation status.

### Labels and Privacy

Attach `release_id`, `consumer_version`, `queue`, `region`, and `partition_group` where cardinality stays bounded. Never put raw `order_id`, `event_id`, or `tenant_id` into metric labels; use access-controlled structured logs/traces to inspect individual records.

## 22. Runbook for Replacing Consumers Under Load

### Pre-Release

1. Identify queue/stream, producers, consumers, and owners.
2. Record baseline backlog, oldest age, arrival/completion rates, in-flight count, and DLQ.
3. Identify all active event schema versions.
4. Verify v1/v2 compatibility and contract tests.
5. Verify idempotency/inbox/outbox and side effects.
6. Calculate capacity, drain duration, and downstream connection budgets.
7. Define partition/group routing or consumer ownership.
8. Prepare rollback, pause triggers, and reconciliation.

### During Release

1. Deploy v2 in candidate state.
2. Run smoke/contract tests with old and new events.
3. Pre-scale workers and verify dependency headroom.
4. Shift cohorts/partitions or replace batches per strategy.
5. Drain v1 and confirm checkpoints/acks.
6. Watch backlog, oldest age, completions, retries, and duplicates.
7. Ramp percentage only when business/data gates pass.
8. Pause or roll back on regressions.

### Post-Release

1. Verify v2 handles pending/retry messages.
2. Reconcile unique published events against terminal business states.
3. Inspect DLQ, replays, and oldest age.
4. Check for duplicate orders/reservations/fulfillments.
5. Close compatibility window once old queues/DLQs clear per policy.
6. Archive release evidence and retire consumer v1 after the rollback window.

## 23. Integrated Practice: Replacing Order Consumer v1 with v2

**Scenario:** Order Events Queue holds 180,000 messages. Producers emit 250 events/s. Consumer v1 runs 10 workers, each completing an average of 35 events/s. Consumer v2 adds `delivery_window`, updates the Inventory reservation call, and emits `FulfillmentRequested` v2. Several v1 events sit in the backlog and DLQ.

### Part A — Preparation and Baseline

1. Record queue depth, oldest message age, in-flight count, arrival rate, and completion rate.
2. Record unique event count in the producer outbox.
3. Record consumer v1 version, config revision, worker count, and partition/group ownership.
4. Record retry policy, visibility/lease, batch size, and DLQ state.
5. Determine database connection budget and Inventory API quota.
6. Run baseline queries on orders, reservations, and fulfillment ledgers.

**Question to answer:** At 250 events/s arrival and 350 events/s theoretical throughput, does backlog shrink? Roughly how long is the ideal drain time? What factors lengthen real drain time?

### Part B — Prepare Consumer v2

1. Deploy v2 with a schema reader supporting events v1/v2.
2. Add inbox/idempotency claiming by `event_id`.
3. Use idempotency keys for Inventory reservations.
4. Write `FulfillmentRequested` to the outbox.
5. Configure graceful shutdown to stop polling and drain batches.
6. Run contract tests, duplicate tests, and sandbox business journeys.
7. Verify v1 can read state written by v2 during the rollback window.

### Part C — Canary Under Load

1. Pick partitions/message groups or cohorts preserving ordering.
2. Launch 2 v2 workers and pre-warm dependencies.
3. Route a small cohort to v2 or run read-only shadow first.
4. Watch completion rate, retries, duplicates, oldest age, and dependencies.
5. Ramp cohorts per gates while keeping v1 capacity for the remainder.
6. Do not switch producers to schema v2 until relevant consumers are ready.

### Part D — Full Cutover and Draining v1

1. Scale candidate capacity per arrival forecast.
2. Move remaining partitions/groups to v2.
3. Stop polling on v1.
4. Wait for in-flight batches to complete or redeliver safely.
5. Confirm checkpoints/acks never advance past unfinished messages.
6. Confirm backlog and oldest age drop as projected.
7. Keep v1 in rollback standby per RTO.

### Part E — Data Reconciliation

1. Compare unique published `event_id`s against completed/pending/in-flight/DLQ counts.
2. Check duplicate idempotency hits.
3. Verify each order holds a valid processing state.
4. Verify zero duplicate reservations by business key.
5. Verify `FulfillmentRequested` outbox and consumer outcomes.
6. Reconcile timeout/unknown events before replaying.
7. Log exceptions and owners for any unclassified events.

### Part F — Rollback Rehearsal

1. Simulate v2 errors when Inventory API throttles.
2. Pause promotion and reduce concurrency if needed.
3. Drain candidate v2 and preserve unfinished messages.
4. Verify v1 can read current events/state.
5. Return ownership/cohorts to v1 per broker semantics.
6. Watch backlog, duplicates, business completions, and DLQ.
7. If v1 is incompatible, hold consumers safely and roll forward/adapt instead of rolling back blindly.

## 24. Capstone Results Sheet

| Item | Evidence to Archive |
| --- | --- |
| Baseline | Queue depth, oldest age, arrival/completion, in-flight, DLQ |
| Producer | Version, schema, outbox event IDs, and publication rate |
| Consumer v1/v2 | Artifact digests, config revisions, worker counts, and owners |
| Compatibility | Matrix across old/new producers, consumers, and schemas |
| Capacity | Throughput/worker, concurrency, DB pools, Inventory quotas |
| Strategy | Rolling/Blue-Green/Canary/Recreate and rationale |
| Drain | Poll stop, active batches, acks/checkpoints, and termination |
| Retries | Attempts, backoff, visibility/lease, and partial batch failures |
| Idempotency | Event keys, claim results, duplicate hits, and business effects |
| Backlog | Net drain rate, projected drain time, and actual oldest age |
| Data | Orders, reservations, outbox, fulfillments, and reconciliation |
| DLQ/replay | Reasons, schema versions, replay batch IDs, and outcomes |
| Rollback | Target version, ownership, checkpoints, and verification |
| Observability | Version metrics, traces, alerts, and business SLIs |
| Closure | Compatibility window, cleanup gate, owner, and release record |

## 25. Acceptance Criteria and Stop Conditions

### Eligible to Promote When

- Candidate processes old and new event schemas per contract.
- Backlog maintains positive net drain rate or follows an approved drain plan.
- Oldest message age stays within SLO.
- Zero duplicate business effects occur.
- Event ledger accounts for every unique event in scope.
- In-flight/ack/checkpoint semantics are verified.
- Inventory/database and shared dependencies retain headroom.
- Business completions and reconciliation pass.
- Rollback/roll-forward paths are confirmed.

### Must Pause or Halt Promotion When

- Oldest message age climbs past threshold.
- Completion rate stays below arrival rate persistently.
- Candidate parse errors or DLQ rise.
- Duplicate reservations, payments, or fulfillments appear.
- Checkpoints advance past incomplete records.
- Consumer v1/v2 become incompatible with existing events/state.
- Dependencies throttle or saturate.
- Side-effect outcomes remain unknown after timeouts.
- Reconciliation shows unexplained mismatches.

If business data accuracy is at risk, prioritize containment and preserve messages for investigation. Never crank up concurrency or replays merely to make backlog drop on a dashboard.

## 26. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only worker Ready status | Unknown whether messages process accurately | Gate on backlog, business completions, and reconciliation |
| Killing v1 immediately | In-flight message redelivery or lost batch state | Graceful drain and checkpointing |
| Letting v1/v2 poll uncontrolled | Unpredictable ordering/ownership | Partition/group splitting or clear broker ownership |
| v2 cannot read legacy events | Old backlog dumps into retry/DLQ | Consumer-first compatibility |
| Using invocation ID as idempotency key | Retries generate fresh keys, causing duplicates | Stable event/business operation IDs |
| Acking before commit | Messages lost despite unpersisted state | Commit state first, then ack per transaction semantics |
| Advancing checkpoints too far | Skips unprocessed records | Checkpoint only contiguous completed offsets |
| Blindly replaying entire DLQ | Duplicate side effects | Reconcile and replay in small batches |
| Unbounded worker scaling | Database/API overload | Capacity budgets and concurrency caps |
| Watching queue depth alone | Misses aging messages or stuck partitions | Monitor oldest age and lag |
| Comparing attempts to orders | False duplicate/loss conclusions | Reconcile distinct event IDs and business keys |
| Rolling back code while ignoring state | Old consumer fails on new data | Compatibility matrix and recovery plans |

## 27. Exercise Completion Criteria

Learners complete the capstone when they can:

1. Measure backlog, in-flight count, arrival/completion rates, and oldest message age.
2. Compute net drain rate and estimate backlog drain time.
3. Build a producer/consumer/schema compatibility matrix.
4. Select Rolling, Blue-Green, Canary, or Recreate matching queue semantics.
5. Deploy a new consumer under live producer load.
6. Drain the old consumer while preserving acknowledgements/checkpoints.
7. Design inbox/idempotency and prevent duplicate side effects.
8. Handle partial batch failures, retries, visibility/leases, and DLQs.
9. Reconcile event IDs against order, reservation, and fulfillment state.
10. Observe consumer versions, queue lag, throughput, and business completions.
11. Execute rollback/roll-forward without dropping messages or checkpoints.
12. Archive evidence and account for every event not yet in a completed state.

Success in a consumer transition is not defined by the new version running or queue depth dropping. The team must prove backlogged messages process per contract, in-flight messages drain or redeliver safely, duplicate deliveries cause zero duplicate business actions, and every event ends in a traceable terminal state. When capacity, compatibility, idempotency, checkpoints, and reconciliation are managed together, consumers can be replaced under load without stopping producers or sacrificing data correctness.
