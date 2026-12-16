# Choosing Data Grain, Keys, and State Boundaries

> **Key Idea:** A dataflow program must explicitly define the unit of data each operator processes, which keys identify records belonging to the same entity or group, and within what scope state is retained. Data grain determines what a single processing step means; keys determine how records are joined, partitioned, and updated together; state boundaries determine how long data lives, who owns it, and when it can be deleted. Getting any of these three wrong can cause double-counting, lost ordering, unbounded state growth, or incorrect business results.

This lesson belongs to the **Program Design** chapter of the **DATAFLOW_PROGRAMMING** module. It connects data design with dataflow graphs, pipelines, stream joining, scheduling, backpressure, distributed execution, and implementations using CompletableFuture or Reactive Streams. The focus is on distinguishing event identity from entity keys and partition keys, determining business-aligned grain, designing keyed/windowed state, and ensuring state lifecycles fit ordering, replay, and scalability requirements.

## 1. Why Must Data Grain, Keys, and State Be Designed Together?

Consider an order processing system. A single order can emit several events:

- `OrderCreated`: the order is created.
- `PaymentCaptured`: payment is recorded.
- `ItemPacked`: an item is packed.
- `OrderShipped`: the order is handed off for shipping.
- `OrderCancelled`: the order is cancelled.

If the program treats each message as a complete order, it might count one order multiple times. If it groups all events by `customerId`, state from different orders can get mixed together. If it keeps state indefinitely, memory grows with every order that has ever appeared.

A design may use different keys at different stages:

~~~mermaid
flowchart LR
    S["Order events"] --> D["Deduplicate by eventId"]
    D --> O["Order lifecycle<br/>key: orderId"]
    O --> R["Revenue aggregate<br/>key: storeId + window"]
    R --> K["Sink"]
~~~

- `eventId` identifies a single emission to prevent duplicate processing.
- `orderId` identifies an entity with its own lifecycle and state.
- `(storeId, windowStart)` identifies a revenue group by store and time window.
- Partition key is the routing rule directing logical keys to executing tasks/workers.

A pipeline can change keys at each operator. No single key fits the entire graph.

### Learning Objectives

After this lesson, you will be able to:

1. Determine the grain appropriate to the business meaning of each record.
2. Distinguish event ID, entity key, grouping key, join key, partition key, and window key.
3. Choose keys that are stable, semantically clear, and suitable for load distribution.
4. Design state boundaries per entity, operator, or window.
5. Manage state lifecycles, TTLs, deduplication, and late events.
6. Verify ordering, concurrency, cardinality, and rescalability before deployment.

## 2. What Is Data Grain?

**Data grain** is the level of detail that a single record represents. It answers the question: "What business unit does one row or event correspond to?"

Example in a retail system:

| Grain | What One Record Represents | Typical Identifying Fields |
| --- | --- | --- |
| Event grain | A single event occurrence | `eventId` |
| Order grain | A single order | `orderId` |
| Order-line grain | A line item within an order | `orderId` + `lineId` |
| Payment grain | A payment or refund transaction | `paymentId` |
| Customer snapshot grain | Customer state at a point in time | `customerId` + snapshot version |
| Store-window grain | Store aggregate within a window | `storeId` + `windowStart` |

A record at event grain is not the same as a record at entity grain. One order can emit multiple events; multiple order lines can belong to the same order.

### 2.1. Choosing Grain from Business Questions

Start with the questions downstream needs to answer:

- Need to know how many successful payments occurred? The right grain is a payment event or payment transaction.
- Need to know the current status of each order? The right grain is an order lifecycle.
- Need to know how much money each store collected in 5 minutes? Input grain is payment/order events; output grain is store-window aggregate.
- Need to know how many times a product was ordered? You may need order-line grain instead of order grain.

If the grain is too coarse, information needed for joins or audits can be lost. If the grain is too fine, record counts, keys, and state can grow rapidly.

### 2.2. Distinguishing Events, Commands, and Snapshots

- **Event:** something that has already happened, usually represented as an immutable fact.
- **Command:** a request for the system to perform an action; it can be accepted or rejected.
- **Snapshot:** the state of an entity at a point in time.

For example, `PaymentCaptured` is an event; `CapturePayment` is a command; `OrderSnapshot(status=PAID)` is a snapshot. Do not treat these three types as having the same semantics during deduplication, replay, or state updates.

### 2.3. Deltas and Snapshots

A delta describes a change, such as `amount += 500`. A snapshot describes the value at a point in time, such as `balance = 1500`.

- Deltas typically require strict ordering or idempotency so they are not added twice.
- Snapshots can use versions to discard older versions that arrive late.
- Mixing deltas with snapshots without versioning rules can easily cause state to regress or over-increment.

## 3. Distinguishing Types of Keys

A system typically needs several kinds of keys. They may share the same value in one case, but they should not be assumed to be identical.

| Key Type | Question Answered | Example | Purpose |
| --- | --- | --- | --- |
| **Event ID** | Is this the exact same emission? | `evt-9001` | Deduplication, idempotency, replay |
| **Entity key** | Which entity does this record belong to? | `order-42` | State machines and entity updates |
| **Grouping key** | Which records should be aggregated together? | `store-17` | Aggregation, count, sum |
| **Join key** | By which attribute do two streams match records? | `customer-8` | Joining two sources |
| **Partition key** | Which partition/task is the record routed to? | Hash of `orderId` | Data distribution |
| **Window key** | Which entity and time interval does state belong to? | `(store-17, 10:00)` | Windowed aggregation |
| **Correlation ID** | Which operations belong to the same workflow/request? | `checkout-abc` | Cross-service tracing and tracking |
| **Sequence/version** | Is this record newer than or following another? | `version=12` | Ordering and rejecting stale updates |

### 3.1. Event ID Is Not the Entity Key

One order can have multiple distinct event IDs:

~~~text
evt-1 -> order-42 -> OrderCreated
evt-2 -> order-42 -> PaymentCaptured
evt-3 -> order-42 -> OrderShipped
~~~

If you use `eventId` as the key for order state, the three events go to three separate states and cannot update the same order lifecycle. If you use `orderId` to deduplicate events, distinct valid events for the same order may be misidentified as duplicates.

Keep both: event ID for event identity, entity key for state identity.

### 3.2. Grouping Key Is Not Necessarily the Entity Key

Aggregating revenue by `storeId` groups many different orders together. This is a grouping key, not the identity of a single order.

An order might transfer stores or be reallocated according to business rules. If an aggregate must reflect that, you must define which events adjust the old group and the new group.

### 3.3. Partition Key Is Not Always the Business Key

A partition key is an implementation choice for routing. It is often derived from the entity/grouping key, but may include a shard or salt to distribute load.

Examples:
- Business key: `storeId`.
- Partition key for normal aggregation: `storeId`.
- Partition key for a salted hot store: `(storeId, salt)`.
- Final key for merging results: `storeId`.

When changing the partition key, you must account for state migration, ordering, and how results are merged.

## 4. Criteria for Choosing a Good Key

A key should meet the following criteria:

1. **Semantically accurate:** two records sharing the same key genuinely need to share state or be grouped together.
2. **Stable:** the value does not change depending on serialization, locale, or processing time.
3. **Deterministic:** producers and consumers compute the same key from the same input.
4. **Sufficiently distinct:** does not unintentionally merge different entities.
5. **Normalizable:** clear rules for casing, whitespace, timezone, and encoding.
6. **Suitable distribution:** avoids a single key taking most of the load if state can be sharded.
7. **Data protection:** do not put sensitive information directly into logs or metric labels.

### 4.1. Avoiding Unstable Keys

Avoid using:
- Object identity or memory addresses.
- Random values regenerated on each retry.
- Current timestamps if not part of the business domain.
- Mutable fields such as display names or addresses.
- Default hashes of mutable objects if the hash depends on changing fields.

A key must be reproducible after restarts and replays. If a producer generates a different key on every retry, the system may treat the same event as two distinct events.

### 4.2. Normalizing Before Partitioning

For instance, `Store-A` and `store-a` might represent the same store in the domain yet land in two different partitions if not normalized.

Define:
- Case sensitivity.
- Unicode normalization when receiving multilingual inputs.
- Whitespace and leading/trailing spaces.
- Canonical format of UUIDs or identifiers.
- Timezone and timestamp precision.
- Rules for handling null/empty values.

Normalization must be performed consistently across all producers, consumers, and replay paths.

## 5. Composite Keys

When a single field is not enough to identify state, use a composite key.

Example for revenue by store and 5-minute window:

~~~text
(storeId, windowStart)
~~~

An order with multiple line items:

~~~text
(orderId, lineId)
~~~

A customer payment:

~~~text
(customerId, paymentId)
~~~

Composite keys should be represented as structured types with separate fields, not arbitrary string concatenation.

For example, `customerId + "-" + paymentId` can be ambiguous if one component contains a `-`. A tuple/record structure preserves field boundaries clearly and ensures consistent equality/hashing.

### 5.1. Choosing the Right Components

Every component must have a business or technical reason:

- Add `windowStart` if state is separated by window.
- Add `tenantId` if IDs are only unique within a tenant.
- Add `version` when distinguishing snapshot versions, but avoid adding version to entity state keys when the goal is updating the same entity.
- Add `salt` when hot keys need sharding followed by a merge step.

Do not add fields just because they are available. Overly granular keys fragment state; overly coarse keys mix state across entities.

## 6. Choosing Grain by Operation

Each operator may require a different grain.

| Operator | Input Grain | Output Grain / State |
| --- | --- | --- |
| Parse/validate | One message/event | One valid record or error |
| Deduplicate | One event | One observed event ID |
| Order lifecycle | Multiple events for one order | One state per `orderId` |
| Join customer | Order and customer updates | Joined record by `customerId` |
| Aggregate revenue | Payment/order events | Total by `storeId` and window |
| Sink upsert | Snapshot/aggregate | One row per output key |

Do not force the same grain from source to sink. Operators can change grain during map, flatMap, group, join, or aggregate; document those grain transitions in the graph.

### 6.1. One-to-One, One-to-Many, and Many-to-One

- **Map:** typically one input produces one output.
- **FlatMap:** one input can produce zero, one, or many outputs.
- **Group/Aggregate:** many inputs produce one result per key.
- **Join:** one input can match multiple records on the other side depending on cardinality.
- **Window:** one event can belong to multiple windows when using sliding windows.

These operations change multiplicity. When choosing grain, account for potential output counts and how deduplication is handled.

## 7. What Is a State Boundary?

A **state boundary** defines what data is held together, who owns the state, its access scope, and the conditions ending its lifecycle.

Common scopes:

| State Type | Scope | Example |
| --- | --- | --- |
| **Record-local state** | Single record processing | Parse/validation result |
| **Keyed state** | An entity/group key | Order status by `orderId` |
| **Window state** | A key within a time window | Store revenue total in 5 minutes |
| **Operator state** | A subtask/operator | Auxiliary offsets, caches, or partition lists |
| **Global/reference state** | Shared data across graph or service | Country codes, configuration |
| **External state** | Systems outside the runtime | Databases, object stores, distributed caches |

### 7.1. Record-Local State

Used when data is needed only while processing a single record and not afterward. For example, parsing JSON into an object and forwarding it.

Record-local state does not require key partitioning or separate TTLs, though objects should remain immutable or unshared improperly across tasks.

### 7.2. Keyed State

Used when events for the same entity/group need to update shared state. For instance, an order lifecycle keyed by `orderId`.

Keyed state allows the runtime to distribute state by key and recover it via checkpoints. Ensure all events updating the same state reach the right owner.

### 7.3. Window State

Window state bounds aggregations by both key and time interval, e.g. `(storeId, windowStart)`.

Window boundaries, event time, watermarks, allowed lateness, and cleanup together determine how long state is kept. Keying only by `storeId` without windows or reset rules can cause state to grow without bound.

### 7.4. Operator State and Global State

Operator state is usually tied to a subtask, not necessarily partitioned by entity key. During rescaling, the runtime redistributes operator state according to framework semantics.

Global/reference state suits small, shared data with explicit versioning. Avoid turning an operator into a bottleneck or a place where all tasks contend on one mutable object.

## 8. Setting State Boundaries by Business Invariants

A good way to choose state boundaries is to identify the invariants that need protection.

Examples:
- Each `orderId` has only one valid current status.
- A `paymentId` can only be captured once.
- A store's total in a window equals the sum of valid payments belonging to that window.
- An inventory item cannot drop below the permitted threshold.

Then ask: what data must be coordinated together to uphold the invariant?

If the invariant is order status, state usually belongs to `orderId`. If the invariant is store-window revenue, state belongs to `(storeId, window)`. If an invariant spans multiple entities simultaneously, you need transactions, coordination, or an appropriate consistency model; simply picking a key does not automatically make cross-entity operations atomic.

### 8.1. Avoiding Overly Broad State Boundaries

A global state holding every order can:
- Become a bottleneck.
- Be hard to scale horizontally.
- Increase lock contention.
- Make checkpoints huge.
- Create a wide blast radius on failure.

Partition state by independent keys whenever semantics permit. However, do not split state if an invariant requires atomic updates across multiple keys without a coordination protocol.

### 8.2. Avoiding Overly Narrow State Boundaries

If every event ID gets its own state while business logic needs to aggregate by `orderId`, state becomes fragmented and valid state transitions cannot be applied.

The state boundary must match the unit within which operations must read and write together.

## 9. State Ownership and Partitioning

In distributed dataflows, keyed state typically has one logical owner at a time. The partition key determines which task/subtask receives events and owns the state.

~~~mermaid
flowchart LR
    E["Events"] --> P["Partition by orderId"]
    P --> A["Subtask 0<br/>orders A, D"]
    P --> B["Subtask 1<br/>orders B, E"]
    P --> C["Subtask 2<br/>orders C, F"]
    A --> SA["State for owned keys"]
    B --> SB["State for owned keys"]
    C --> SC["State for owned keys"]
~~~

If an event for `order-42` is sent to a different subtask than the current state, the runtime must route it to the owner or migrate the state. If two workers update the state concurrently without coordination, lost updates or races can occur.

### 9.1. Logical Keys vs. Physical Partitions

Logical keys represent business identity. Physical partitions are execution placements. Runtimes typically map keys to key-groups/partitions and then map those to subtasks.

When parallelism changes, logical keys stay the same while physical owners may change. Therefore:
- Do not store worker IDs as part of business keys.
- Do not assume a key always resides on the same machine.
- Use checkpoints/state migration when rescaling.
- Use routing versions or fencing when transferring ownership.

### 9.2. A Key Can Become a Hot Key

An overly coarse key can concentrate too much data onto one owner. For example, `country=VN` could receive nearly all traffic for a market.

Composite keys or salting can be used if the computation can be merged afterward. However, for state machines requiring a single strict order per entity, you cannot arbitrarily split an entity across multiple owners.

## 10. Cardinality and State Cost

The number of active keys directly affects memory and checkpoints.

A simple estimate:

\[
StateMemory \approx N_{\text{active keys}} \times S_{\text{average state}}
\]

Where:
- \(N_{\text{active keys}}\) is the number of keys holding state.
- \(S_{\text{average state}}\) is the average state size per key.

With 2 million customer keys averaging 600 bytes each, the state payload alone is around 1.2 GB, excluding indexes, object overhead, serialization, checkpoint buffers, and replicas.

For window state, the number of combinations can approach:

\[
N_{\text{active key-window}} \approx
N_{\text{active keys}} \times W_{\text{concurrent windows per key}}
\]

This is a planning estimate, not an exact formula for every engine. Sliding windows, skew, and metadata can make actual state larger.

### 10.1. Low Cardinality vs. High Cardinality

- Low cardinality has few keys, but each key can receive high record volume, easily becoming a hot key.
- High cardinality has many keys, enabling better load distribution, though state metadata and checkpoints grow.
- High-cardinality keys that appear only once may not need long-lived keyed state.

Do not pick a key just to get more partitions. Choose keys based on invariants first, then evaluate capacity.

## 11. Event Ordering and State Updates

The same entity can emit multiple events. Consumer arrival order can differ from source emission order due to networks, retries, partitions, or parallel processing.

Example:
~~~text
OrderCreated(version=1)
PaymentCaptured(version=2)
OrderShipped(version=3)
~~~

If `OrderShipped` arrives before `PaymentCaptured`, the state machine needs rules:
- Buffer early events when dependencies are missing?
- Reject invalid transitions?
- Use versions/sequences to detect stale events?
- Replay once missing events arrive?
- Allow final state to be reconstructed from snapshots?

### 11.1. Sequences and Versions

If the source provides monotonically increasing sequences per entity, use them to detect:
- Duplicate events.
- Out-of-order events.
- Missing events.
- Old snapshots arriving after newer snapshots.

Do not rely arbitrarily on timestamp comparisons if source clocks can skew. Sequences/versions issued by an authoritative source are usually more reliable for entity ordering.

### 11.2. Per-Key Synchronization

Some runtimes guarantee sequential processing of records within a keyed partition inside an operator; some applications may process multiple futures concurrently for the same key. Understand your framework's guarantees.

If two updates for the same key run concurrently, use serialization, optimistic version checks, atomic updates, or transactions. Simply using a `ConcurrentHashMap` does not guarantee that multi-step business state transitions are atomic.

## 12. Event ID, Idempotency, and Deduplication State

Event IDs should remain stable across retries and replays. Deduplication state stores already-processed IDs for a period of time.

Example:
- Event ID: `evt-9001`.
- Entity key: `order-42`.
- Idempotency key for payment command: `capture-order-42-attempt-1`.

Questions to answer:
- Does the producer or consumer generate the ID?
- Is the ID globally unique or only unique within a tenant/source?
- How long is dedup state retained?
- Could a replay after 30 days re-encounter old IDs?
- Are dedup state and business state checkpointed/committed consistently?

If dedup TTL is shorter than the replay horizon, old events can be reapplied after dedup state expires. TTL must match retry durations, log retention, and replay policies.

## 13. State Lifecycle: Create, Update, Expire, and Delete

Every state needs an explicit lifecycle:

1. **Create:** what condition initializes state?
2. **Update:** which events are allowed to modify state?
3. **Read:** which operators are allowed to read it?
4. **Expire:** what condition makes state no longer needed?
5. **Cleanup:** when does the runtime delete state?
6. **Recover:** how do checkpoints/replays restore state?

TTLs can be based on processing time, event time, inactivity, or business rules. Not all TTLs behave equivalently.

### 13.1. Inactivity TTL

For example, session state expires after 30 minutes of inactivity. Determine whether inactivity is measured by processing time or event time, and whether late events can reopen a session.

### 13.2. Window/Retention TTL

For windowed aggregates, cleanup usually ties to watermarks and allowed lateness. For deduplication, TTL must be long enough to cover the retry/replay horizon.

Too short a TTL can lose needed state. Too long a TTL increases memory, checkpoint sizes, and recovery costs.

### 13.3. State Cleanup Does Not Replace Data Retention

Deleting runtime state does not mean deleting event logs or audit records. Separate:
- State needed for online processing.
- Event history needed for replay.
- Audit data needed for compliance/business.
- Caches that can be rebuilt from other sources.

## 14. Join Keys and Join State Boundaries

Joining two streams requires defining:
- Join key: which records can match?
- Cardinality: one-to-one, one-to-many, or many-to-many?
- Time bound: within what interval can matches occur?
- State retention: how long are unmatched records retained?
- Late-data policy: how are events handled after state cleanup?

For example, joining `PaymentCaptured` with `OrderCreated` by `orderId`. Keeping every order without a payment indefinitely makes state grow forever. You can bound the join to 24 hours in event time if business permits, then route unmatched records to an exception flow.

Join keys must reflect the same identity in both streams. Avoid joining on display names or mutable fields when stable IDs exist.

### 14.1. Composite Join Keys

If IDs are only unique per tenant, the join key should be `(tenantId, orderId)`. Using only `orderId` can erroneously join records from two different tenants that happen to share an ID.

### 14.2. Join Skew

A key with many records on both sides can produce a massive number of output pairs. Monitor per-key cardinality, join output/input ratio, and state size; consider pre-aggregation, salting, or time bounds when semantics allow.

## 15. Designing State for Aggregations

Choose grouping keys and state based on the desired calculation.

| Computation | Key / State to Keep | Notes |
| --- | --- | --- |
| Count by store | `storeId` or `storeId + window` | Deduplicate events if retries can repeat |
| Sum revenue | `storeId + window` | Define refunds/corrections |
| Average order value | Sum + count | Do not take unweighted averages of partial averages |
| Min/max | Current min/max and needed metadata | Late corrections may require extra structures |
| Distinct customer count | Set/sketch per group | Exact sets can consume very large state |
| Top-K products | Candidate structure per group | Needs merge semantics and update handling |
| Inventory balance | Product/warehouse key | Needs ordering/versioning and stock invariants |

Not every aggregate needs only a scalar. If retractions/corrections are needed when old events change, you may need to store per-event-ID contributions or use structures supporting element deletion.

## 16. Process for Designing Keys and State Boundaries

1. **Describe outputs:** does downstream need an event, an entity snapshot, or an aggregate?
2. **Determine grain:** does each record represent an event, entity, line item, or window result?
3. **Choose identities:** event ID, entity ID, and correlation ID each have distinct roles.
4. **State invariants:** what data must be updated together?
5. **Choose state keys:** entity key, grouping key, or composite window key.
6. **Choose partition strategy:** hash/range/salt and logical owner.
7. **Define ordering:** sequences, versions, timestamps, and concurrent updates.
8. **Define lifecycle:** create/update/expire/cleanup/recover.
9. **Estimate capacity:** active keys, state sizes, window counts, and skew.
10. **Design replay/dedup:** event IDs, idempotency, and TTLs.
11. **Test:** duplicates, out-of-order, late events, restarts, and rescaling.
12. **Observe:** key cardinality, state size, hot keys, cleanup lag, and checkpoint size.

Every stateful operator should document its key schema, state schema, owner, retention, update semantics, and migration plan. This contract helps others understand how state is managed.

## 17. Java: Modeling Keys and State with Dedicated Types

The Java 17 example below illustrates a pipeline aggregating revenue by store and 5-minute window. Event ID is used for deduplication; store ID and window start form the aggregate key.

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record EventId(String value) {}
record OrderId(String value) {}
record StoreId(String value) {}

record OrderPaid(
    EventId eventId,
    OrderId orderId,
    StoreId storeId,
    Instant eventTime,
    long amountCents
) {}

record StoreWindowKey(StoreId storeId, Instant windowStart) {}

record RevenueState(long amountCents, long orderCount) {
    RevenueState add(long amount) {
        return new RevenueState(
            Math.addExact(amountCents, amount),
            Math.addExact(orderCount, 1)
        );
    }

    RevenueState merge(RevenueState other) {
        return new RevenueState(
            Math.addExact(amountCents, other.amountCents),
            Math.addExact(orderCount, other.orderCount)
        );
    }
}

class RevenueByStoreWindow {
    private final Set<EventId> seenEvents = new HashSet<>();
    private final Map<StoreWindowKey, RevenueState> totals =
        new HashMap<>();

    void accept(OrderPaid event) {
        if (!seenEvents.add(event.eventId())) {
            return; // duplicate event
        }

        Instant windowStart = floorToFiveMinutes(event.eventTime());
        StoreWindowKey key =
            new StoreWindowKey(event.storeId(), windowStart);

        totals.merge(
            key,
            new RevenueState(event.amountCents(), 1),
            RevenueState::merge
        );
    }

    private Instant floorToFiveMinutes(Instant time) {
        ZonedDateTime utc = time.atZone(ZoneOffset.UTC);
        int minute = (utc.getMinute() / 5) * 5;

        return utc.withMinute(minute)
            .withSecond(0)
            .withNano(0)
            .toInstant();
    }
}
~~~

Decisions expressed in the types:
- `EventId` identifies the event for deduplication.
- `OrderId` identifies the order entity.
- `StoreId` identifies the aggregate group.
- `StoreWindowKey` identifies a store's state within a window.
- `RevenueState` holds sum and count so partial results can be merged.

This is a single-JVM example illustrating the model. Production distributed runtimes require durable dedup/state storage, TTLs, checkpoints, and consistent source offsets; local `HashSet`/`HashMap` do not provide those guarantees. If the same event is received concurrently, dedup and aggregation must be handled atomically per the runtime's contract.

## 18. Common Design Mistakes

### 18.1. Using Event ID as Entity Key

Each event creates separate state, preventing events of the same entity from updating a shared lifecycle. Keep event ID for dedup and entity ID for keyed state.

### 18.2. Using Entity Key to Deduplicate

Different valid events for the same entity get wrongly discarded. Dedup requires the emission's identity, not the entity's identity.

### 18.3. Choosing an Overly Broad Key

Using `country` for per-customer state mixes multiple customers together. Choose keys according to the invariant being protected.

### 18.4. Choosing an Overly Granular Key

Including `eventId` in an aggregate key makes every event its own group, preventing aggregation and blowing up state size.

### 18.5. Using Mutable Fields

Using store name instead of store ID causes renames to create new keys and abandon old state. Use stable identifiers and plan migrations if business identities genuinely change.

### 18.6. Unbounded State Lifecycles

Keeping dedup IDs, sessions, or unmatched join records forever causes unbounded state growth. Set retention based on retry horizons, lateness, and business requirements.

### 18.7. Assuming Same Key Guarantees Global Ordering

Partitioning may route the same key to the same owner, but ordering also depends on sources, brokers, runtimes, and concurrency. Use sequences/versions or appropriate serialization.

### 18.8. Using Partition Keys to Mask Semantic Issues

Adding salt can increase aggregate parallelism, but if a state machine requires a single owner per entity, salting can break invariants. Shard only when a proper merge or coordination step exists.

## 19. Observability and Testing

Metrics to monitor:

- Active key count per operator.
- State bytes/counts per subtask or key-group.
- Key cardinality and top-K hot keys.
- Duplicate event rate and dedup hit count.
- Out-of-order/stale version counts.
- Window state count, oldest retained window, and cleanup lag.
- Join unmatched count and join output/input ratio.
- Checkpoint size/duration and restore time.
- State migration bytes and rescale duration.
- Backpressure/queue depth per operator.

Testing should cover:

| Case | What to Verify |
| --- | --- |
| Two different events with the same entity key | The same entity state is updated |
| Same event ID redelivered | Business update is not applied twice |
| Two tenants with the same local ID | Not mismatched when composite key requires tenant |
| Out-of-order events | Versions/sequences are handled correctly |
| Event arrives after window end | Late-data policy behaves properly |
| Event arrives after TTL | Dropped/side-output/corrected per contract |
| Scale up or down | State is transferred to the right owners |
| Restart from checkpoint | State, dedup, and source positions are consistent |
| Sudden hot key spike | Metrics and skew-mitigation mechanisms work |
| Schema/key normalization change | Versioning and migration plan exist |

## 20. Practice Exercise: Designing State for Orders and Revenue

A system receives the events:

~~~text
OrderCreated(orderId, customerId, storeId, eventId, eventTime)
PaymentCaptured(orderId, paymentId, amountCents, eventId, eventTime)
OrderShipped(orderId, shipmentId, eventId, eventTime)
PaymentRefunded(orderId, paymentId, refundCents, eventId, eventTime)
~~~

Requirements:
- Track lifecycle status for each order.
- Never apply the same event twice when the broker retries.
- Aggregate net revenue by store in 5-minute windows.
- Accept payment events arriving up to 10 minutes late.
- Support scaling workers when traffic increases.

Answer:

1. What is the grain of each input record?
2. How should event ID, entity key, and grouping key be chosen?
3. Which key does the order lifecycle state need?
4. Which composite key does the revenue aggregate need?
5. Should refunds be represented as negative deltas or corrections? What rules are needed?
6. How long should dedup state be retained?
7. What version/sequence is needed to handle `OrderShipped` arriving before `PaymentCaptured`?
8. When scaling workers, which state requires migration?
9. Which metrics detect hot stores and rapid state growth?

<details>
<summary>Suggested Solution</summary>

Each input is a domain event; event ID identifies the emission. Order lifecycle uses `orderId` as the entity key. If IDs are only unique per tenant, use `(tenantId, orderId)`. Revenue aggregate uses `(storeId, windowStart)`; refunds must be modeled explicitly as negative contributions or corrections tied to payment/refund IDs to avoid subtracting twice.

Dedup state needs to cover the retry/replay horizon committed by the system. Event ordering should use source-issued sequences/versions; if absent, define transitions that wait or reject when dependencies have not arrived. When rescaling, keyed order state, dedup state, and window aggregate state must be checkpointed/migrated per runtime semantics. Monitor active key count, state bytes, top store traffic, duplicate rate, late-event rate, and checkpoint duration.

</details>

### Self-Check Questions

1. **What question does grain answer?** Which business unit a single record represents.
2. **How do event ID and entity key differ?** Event ID identifies a single emission; entity key identifies the stateful entity.
3. **Is a partition key a business key?** Not necessarily; it is a physical routing rule.
4. **When is a composite key needed?** When state/groups need multiple components for unique identification, such as tenant + entity or entity + window.
5. **What should state boundaries be based on?** Invariants and data that must be read/written together.
6. **What factors should TTL be based on?** Retry/replay horizon, lateness, inactivity, and business requirements.
7. **Does sharing the same key guarantee ordering?** Only if the source/runtime/concurrency contract guarantees it; use sequences/versions when order matters.

## 21. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Data grain** | Level of detail represented by a single record |
| **Event ID** | Unique identifier of a single emission |
| **Entity key** | Key identifying a stateful entity |
| **Grouping key** | Key grouping records for aggregation |
| **Join key** | Attribute used to match two streams |
| **Partition key** | Key routing records to partitions/tasks |
| **Window key** | Entity key combined with a time interval |
| **Composite key** | Key consisting of multiple components |
| **Keyed state** | State managed by key |
| **Operator state** | State belonging to an operator/subtask |
| **State boundary** | Scope of data managed together |
| **Cardinality** | Number of distinct keys/values |
| **State TTL** | State expiration policy |
| **Deduplication** | Eliminating repeated processing by event identity |
| **State migration** | Moving state when ownership/parallelism changes |
| **Sequence/version** | Information determining order or version |

## 22. Conclusion

Choosing data grain, keys, and state boundaries is a foundational decision in dataflow design. Grain determines what a record represents; event IDs, entity keys, grouping keys, join keys, and partition keys solve distinct identity and routing problems; state boundaries determine what data is kept together and for how long.

Start from business questions and invariants, then choose grain, keys, and state lifecycles. Also evaluate cardinality, hot keys, ordering, deduplication, late events, checkpoints, and rescaling before implementation. A clear design helps pipelines maintain accurate semantics, control state costs, and scale distributedly without confusing event identity with entity identity.
