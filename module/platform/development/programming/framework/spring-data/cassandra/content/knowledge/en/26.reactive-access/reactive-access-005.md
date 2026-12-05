# Coordinating Writes with flatMap or concatMap by Ordering Requirements in Spring Data Cassandra

In a **Spring Data Cassandra** application using Project Reactor, batches of write requests are often modeled as `Flux<Event>` and executed through `ReactiveCassandraOperations.insert(...)`, `update(...)`, or a reactive repository. When processing each stream element, the two most common operators are **`flatMap`** and **`concatMap`**. Both turn an event into an asynchronous `Publisher`, but they differ fundamentally in **concurrency and the order in which operations start and complete**.

- **`flatMap`** can subscribe to multiple inner publishers concurrently. Independent mutations can leverage distribution across partitions and replicas, but **completion order and emitted result order are not guaranteed to match input order**.
- **`concatMap`** subscribes to one inner publisher at a time, waiting for it to finish before subscribing to the next element. It preserves **processing order within a single subscription** at the trade-off of lower concurrency on that stream.
- **`flatMapSequential`** lets inner publishers run **concurrently**, then **reorders emitted results** to match the source. That **does not mean Cassandra write side effects execute sequentially**.

This lesson belongs to the **Reactive Access** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Apache Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL. The goal is to coordinate write pipelines cleanly alongside **query-driven design, partition keys, consistency, paging, backpressure, retries, and timestamp conflicts** in a distributed database.

> **Selection rule:** Use `flatMap(..., maxConcurrency)` when mutations are **independent and may finish out of order**; use `concatMap` when **each mutation must wait for the previous mutation to reach completion per contract**; if ordering is only needed **per key**, consider partitioning the stream by key instead of serializing the entire stream. Never confuse Reactor emission order with the write order accepted by Cassandra, and never treat `concatMap` as a distributed transaction.

## 1. Distinguishing three kinds of ordering

When speaking of "ordered writes," you must specify **which order**:

| Order | Example | Guarantee scope |
|---|---|---|
| **Input order** | Source emits `E1, E2, E3` | Depends on producer, queue, merge, and upstream order |
| **Subscribe/request order** | DAO starts `INSERT E1` before `E2` | Determined by Reactor operators and request flow |
| **Completion/ACK order** | Cassandra acknowledges `E2` before `E1` | Depends on I/O, nodes, topology, CL, and timeouts |
| **Downstream result order** | Subscriber receives `E1` outcome then `E2` | Determined by `flatMap`/`concatMap`/`flatMapSequential` |
| **Final cell version order** | `state = REFUNDED` wins over `state = PAID` | Governed by Cassandra **write timestamps**, tombstones, and conflict resolution |

One critical takeaway: **downstream outcome order is not necessarily the order mutations executed or won conflict resolution in Cassandra**.

Business example:

```text
Source sends commands to the same account:
  C1 = set state NEW -> PAID
  C2 = set state PAID -> REFUNDED

If C1/C2 run concurrently:
  C2 may be acknowledged or written before C1.

If using concatMap:
  C2 is only subscribed after C1 finishes on the client side.
  However, you must still consider timestamps, retries, other producers,
  and business preconditions to guarantee valid state.
```

No Reactor operator automatically provides multi-partition isolation, uniqueness on regular columns, or multi-table SQL transactions in Cassandra.

## 2. Query-driven table design before optimizing write pipelines

Suppose a service ingests account events and queries lists by account/day:

```sql
CREATE TABLE account_events_by_day (
    tenant_id uuid,
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    amount_minor bigint,
    PRIMARY KEY (
        (tenant_id, account_id, bucket_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
```

For this table:

- `(tenant_id, account_id, bucket_day)` is the **composite partition key**. Omitting any component fails to locate the same partition.
- `occurred_at` and `event_id` are **clustering columns** defining read order within a partition.
- Events with distinct `event_id` values are typically **independent rows**; if only `INSERT`ed with unique primary keys, they contend on the same cell far less than status `UPDATE`s.
- Daily bucketing prevents a partition from growing unboundedly over an account's lifetime, though actual size depends on events/day and per-account traffic.
- `event_type` and `amount_minor` are regular columns; reactive access does not make them efficient global filter or sort columns.

Corresponding read CQL:

```sql
SELECT occurred_at, event_id, event_type, amount_minor
FROM account_events_by_day
WHERE tenant_id = ?
  AND account_id = ?
  AND bucket_day = ?
LIMIT 20;
```

This query supplies the **full partition key** and leverages clustering order. `LIMIT` caps total returned rows; driver/reactive paging controls **fetch page size**, not fixing a query missing an access path.

If business logic transitions an account's state, use a separate state table:

```sql
CREATE TABLE account_state_by_id (
    tenant_id uuid,
    account_id uuid,
    state text,
    last_event_id uuid,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, account_id))
);
```

An append-only event table and a mutable state table serve **different purposes**. A stream of independent event `INSERT`s can use `flatMap`; a stream of `UPDATE`s on the same `state` cell needs stricter ordering and preconditions.

## 3. ReactiveCassandraOperations and subscription principles

Spring Data Cassandra provides `ReactiveCassandraOperations`, typically implemented by `ReactiveCassandraTemplate`. In modern API releases:

```java
import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
```

`operations.insert(entity)` returns `Mono<T>` in matching API versions. When you write:

```java
Mono<AccountEventEntity> publisher =
    operations.insert(entity);
```

you are **building a publisher**. In the standard reactive model, I/O happens only when a subscriber actually subscribes and triggers execution. In Spring WebFlux, for example, the framework subscribes to the publisher returned by the controller.

Do not scatter ad-hoc `.subscribe()` calls inside service methods and return `void`; that leaves callers **unaware of when writes finish or fail**, making request scoping and graceful shutdown difficult.

### Distinguish mapping from side effects

```java
// Pure in-memory value transformation.
Flux<String> labels = source.map(Event::eventType);

// Each event produces an independent I/O Mono.
Flux<AccountEventEntity> writes =
    source.flatMap(e -> operations.insert(toEntity(e)), 16);
```

`map` fits **synchronous functions** returning data; `flatMap`/`concatMap` fit **functions returning a Publisher**, such as a Cassandra write.

An anti-pattern:

```java
// Wrong intent: map subscribes manually and drops completion/error signals.
Flux<Event> bad = source.map(event -> {
    operations.insert(toEntity(event)).subscribe();
    return event;
});
```

The `bad` stream can complete while `INSERT`s are still running or have silently failed. Always **return the publisher from the lambda** and let Reactor orchestrate it.

## 4. flatMap: concurrent writes when events are independent

For events with stable IDs that do not need to form an atomic group together, `flatMap` is usually a sound starting point:

```java
public Flux<AccountEventEntity> saveIndependent(
        Flux<AccountEventEntity> source,
        ReactiveCassandraOperations operations) {

    int maxConcurrency = 32;

    return source.flatMap(
        entity -> operations.insert(entity),
        maxConcurrency
    );
}
```

Meaning:

1. When subscribed downstream, `flatMap` subscribes to multiple insert `Mono`s concurrently.
2. `maxConcurrency = 32` caps the number of **concurrently subscribed inner publishers** in this operator.
3. Whichever completes first can emit first; **source event order is not guaranteed**.
4. When one write fails, by default the error terminates the pipeline and cancels active upstream/inner subscriptions; mutations already sent may still be applied by Cassandra.
5. `maxConcurrency` does not replace a **rate limiter**, **bounded upstream queue**, or cluster-wide load cap.

If the service runs 10 replicas and each allows 32 concurrent writes, cluster-wide concurrency can reach many times 32. This cap is **local to one operator/subscription**, not a global distributed rate limit.

### flatMap timeline

```text
Source:             E1 -------- E2 -------- E3
Subscribe:          |E1|       |E2|        |E3|
I/O:                [----E1-------]
                        [--E2--]
                                     [-E3-]
Downstream outcome:      E2         E3       E1
```

This timeline illustrates latency-driven reordering, not a benchmark. **If `E1`/`E2`/`E3` are immutable rows with distinct keys, reordered outcomes are acceptable.** If they overwrite the same `state`, the design must handle conflicts.

## 5. concatMap: serializing within a single pipeline

When one mutation must finish **before** the next mutation starts, use `concatMap`:

```java
public Flux<AccountEventEntity> saveSequential(
        Flux<AccountEventEntity> source,
        ReactiveCassandraOperations operations) {

    return source.concatMap(entity ->
        operations.insert(entity)
    );
}
```

`concatMap` waits for `E1`'s inner publisher to complete before subscribing to `E2`'s publisher. It remains **asynchronous and does not hold a thread blocked**: Reactor chains the next subscription when the inner publisher emits its terminal signal.

```text
Source:             E1 -------- E2 -------- E3
Subscribe:          |E1|
I/O:                [-----E1-----]
                               |E2|
                               [--E2--]
                                      |E3|
                                      [---E3---]
Downstream outcome:           E1      E2        E3
```

Trade-offs:

- Easy to reason about ordering within one subscription.
- Appropriate when sequential writes depend on each other.
- **Only one active inner Publisher at a time**, underutilizing multi-partition parallelism on large streams.
- One slow mutation stalls every event behind it, causing **head-of-line blocking**.
- One unhandled error stops subsequent unexecuted events; an explicit error policy is needed.

**Key limitation:** `concatMap` guarantees subscribe/completion sequence **only inside the current stream**. It does not lock the account across the JVM, coordinate other service instances, block concurrent requests writing the same cell, or turn multiple writes into a transaction.

## 6. flatMapSequential: preserves output order, not side-effect order

Here is an operator frequently chosen by mistake:

```java
Flux<AccountEventEntity> orderedResults =
    source.flatMapSequential(
        entity -> operations.insert(entity),
        32
    );
```

It lets **multiple INSERTs start concurrently** like `flatMap`, while buffering early completions so it **emits in exact source order**.

```text
Source:             E1      E2      E3
Inner subscribe:    |E1|    |E2|    |E3|     (concurrent)
Cassandra ACK:                      E3, E2, then E1
Downstream emit:                    E1, E2, E3
```

If `E1` and `E2` `UPDATE` the **same cell**, `flatMapSequential` **does not guarantee `E1` is written before `E2`**; it only orders the **Java outcomes** observed downstream. Picking `flatMapSequential` to "guarantee ordered writes" is a serious design bug.

| Operator | Inner subscribe | Emitted outcome | Serializes side effects? |
|---|---|---|---|
| `flatMap` | Potentially concurrent | Completion order | **No** |
| `concatMap` | One by one, waiting on prior completion | Input order | **Yes within one subscription, starting after prior completion** |
| `flatMapSequential` | Potentially concurrent | Input order via buffering | **No** |
| `map` | Synchronous per item; does not flatten Publishers | Matches input stream | Not for running I/O publishers |

Preserving output order is not equivalent to serializing database writes.

## 7. Operator selection decision diagram

```mermaid
flowchart TD
    A["Stream needing Cassandra writes"] --> B{"Do writes depend on each other?"}
    B -->|No| C["flatMap with maxConcurrency"]
    B -->|Yes| D{"Global order or per-key order?"}
    D -->|All events| E["Stream-wide concatMap"]
    D -->|Per key| F["Partition stream by key"]
    F --> G["concatMap within each key"]
    G --> H["Bounded flatMap across keys"]
    C --> I["Retry/Idempotency/Backpressure"]
    E --> I
    H --> I
    I --> J["Check Cassandra timestamps, CL, LWT if needed"]
```

Before deciding "they depend on each other," classify the mutation type:

- **INSERT immutable event rows with distinct UUIDs:** usually parallelizable.
- **UPDATE the same state cell:** may require serialization or CAS/LWT preconditions.
- **Increment counters:** timeouts/retries risk double counting regardless of operator.
- **Two different projection tables:** no multi-partition atomicity from Reactor alone.
- **TTL/tombstone writes:** evaluate write timestamps, expiration, and retry impact.

Operators only govern **how the application dispatches requests**; Cassandra still applies its storage engine semantics.

## 8. Reactive mapping: entity and composite primary key

For `account_events_by_day`, mapping can use `@PrimaryKeyClass`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class AccountEventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "account_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID accountId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructors, getters/setters, equals/hashCode based on key fields.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("account_events_by_day")
public class AccountEventEntity {
    @PrimaryKey
    private AccountEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("amount_minor")
    private Long amountMinor;

    // Constructors, getters/setters, validation per contract.
}
```

When integrating into a project, complete constructors, accessors, equality, and mapping setup matching your dependencies. **Never identify a partition by `accountId` alone**; in this schema `tenantId` and `bucketDay` are also required.

With reactive object mapping and repositories, Spring Data handles entity-to-column conversion. However, **choosing the right operator and controlling ordering** remains the service/pipeline's responsibility.

## 9. Service with two write strategies: independent and ordered

Assume `EventInput` is a validated, authorized input DTO, and `EventMapper` creates entities with stable primary keys.

```java
import java.util.UUID;

public record EventInput(
    UUID tenantId,
    UUID accountId,
    java.time.LocalDate bucketDay,
    java.time.Instant occurredAt,
    UUID eventId,
    String eventType,
    long amountMinor
) {}

public record WriteOutcome(
    UUID eventId,
    boolean acknowledged,
    Throwable failure
) {
    public static WriteOutcome success(UUID id) {
        return new WriteOutcome(id, true, null);
    }

    public static WriteOutcome failed(UUID id, Throwable error) {
        return new WriteOutcome(id, false, error);
    }
}
```

Reactive service:

```java
import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class EventWriteService {

    private final ReactiveCassandraOperations operations;
    private final EventMapper mapper;

    public EventWriteService(
            ReactiveCassandraOperations operations,
            EventMapper mapper) {
        this.operations = operations;
        this.mapper = mapper;
    }

    private Mono<WriteOutcome> writeOne(EventInput input) {
        // defer keeps synchronous mapping/validation inside the error flow.
        return Mono.defer(() ->
                operations.insert(mapper.toEntity(input)))
            .map(saved -> WriteOutcome.success(input.eventId()))
            .onErrorResume(error -> Mono.just(
                WriteOutcome.failed(input.eventId(), error)
            ));
    }

    public Flux<WriteOutcome> writeIndependent(
            Flux<EventInput> source, int concurrency) {

        if (concurrency < 1 || concurrency > 256) {
            return Flux.error(new IllegalArgumentException(
                "Invalid concurrency"));
        }
        return source.flatMap(this::writeOne, concurrency);
    }

    public Flux<WriteOutcome> writeInSourceOrder(
            Flux<EventInput> source) {

        return source.concatMap(this::writeOne);
    }
}
```

`EventMapper` and `mapper.toEntity` are application components needing concrete mapping and validation. `writeOne` intentionally **converts each write error into an outcome** so the pipeline can continue to subsequent events. **That is a business policy**, not a mandatory rule: if one corrupted event must halt the entire stream, let the error propagate rather than using `onErrorResume`.

Note that `WriteOutcome.failed` **is not a success ACK**. Callers must only commit offsets or ACK a failed event after durably storing a retry/DLQ record or executing an approved handling procedure.

### writeOne's result does not prove all replicas have converged

`Mono` completes successfully when the driver/Spring receives completion per the consistency level. It **does not prove** every replica holds the data, two projection tables are in sync, or this mutation's timestamp beat all other writers.

## 10. concatMap for dependent writes on the same account

Example state transition flow on one account:

```text
S1: account NEW     -> ACTIVE
S2: account ACTIVE  -> FROZEN
S3: account FROZEN  -> CLOSED
```

If the service starts updating `S2` before `S1` finishes, unintended states can occur. An ordered pipeline:

```java
Flux<StateCommand> commands = loadOrderedCommands(accountKey);

Flux<StateCommand> acknowledged =
    commands.concatMap(command ->
        operations.update(toStateEntity(command))
            .thenReturn(command)
    );
```

This assumes `loadOrderedCommands` supplies valid domain order, `toStateEntity` maps a full-key state row, and the `update` overload matches your version. `concatMap` only ensures the **previous command completes per CL** before subscribing to the next.

**Do not treat this as an unconditionally safe state machine.** Additional concerns to handle:

1. Another instance may update the same account concurrently.
2. Retries/timeouts can leave the client unsure whether a prior mutation applied.
3. Cassandra uses **last-write-wins by write timestamp** per cell; clock skew or externally supplied timestamps can let an "older" value win.
4. Separate fields can end up with different timestamps if updates do not write them in the same mutation.
5. If transitions require "update only when currently ACTIVE," use LWT or a reliable optimistic state-versioning mechanism.

**Distinguish "submission order" from "state-transition precondition."** `concatMap` helps one source send requests sequentially; LWT checks **the condition inside Cassandra** on the target row. Both tools solve different halves of the problem.

## 11. Per-key ordering: concatMap within a group, flatMap across groups

Serializing an **entire** stream of 1,000 accounts can needlessly throttle throughput. When only events for the **same account** depend on each other, the logical model is:

```text
Event source
    |
    v
Group by (tenantId, accountId)
    |                     |                       |
    v                     v                       v
Account A            Account B               Account C
concatMap            concatMap               concatMap
A1 -> A2 -> A3       B1 -> B2                 C1 -> C2
    |                     |                       |
    +--------- bounded flatMap across groups -------+
                            |
                            v
                      Write Cassandra
```

A Reactor example:

```java
import java.util.UUID;

public record AccountKey(UUID tenantId, UUID accountId) {}

public Flux<WriteOutcome> writeOrderedPerAccount(
        Flux<EventInput> source, int maxActiveGroups) {

    if (maxActiveGroups < 1) {
        return Flux.error(new IllegalArgumentException(
            "maxActiveGroups must be positive"));
    }

    return source
        .groupBy(e -> new AccountKey(e.tenantId(), e.accountId()))
        .flatMap(group ->
            group.concatMap(this::writeOne),
            maxActiveGroups
        );
}
```

Under suitable conditions, this approach:

- Preserves **event order within each group** as received by `groupBy`.
- Allows **different groups** to execute in parallel.
- Caps how many groups are actively subscribed by the outer `flatMap`.

**Important warning:** `groupBy` is not free. With very high key cardinality, long-lived groups, or more groups than downstream can drain, memory and backpressure can grow; combining `groupBy` with too low a `flatMap` concurrency can even deadlock/stall because new groups never get consumed. Do not apply this pattern unconditionally to unbounded streams with millions of distinct accounts.

### Required preconditions

1. **The source must already be validly ordered per key** before `groupBy`. If upstream already used `flatMap`/merge and scrambled order, `groupBy` will not restore domain order.
2. One account may appear across **multiple processes or broker partitions**; `groupBy` inside one JVM **does not** synchronize cluster-wide.
3. Pick the right **serialization key**. If account state spans all days, do not group by `bucketDay`; if ordering is only per day partition, a different key may fit better.
4. In multi-tenant systems, the key must include `tenantId` to prevent cross-tenant mixing.
5. You must bound **active keys**, queues/buffers, and group lifetimes by design.

A more stable production pattern for high cardinality is **partitioning the message stream by business key** so a single consumer processes each partition sequentially, paired with bounded concurrency across partitions, rather than creating endlessly lived Reactor groups per account.

## 12. If the source already lost order, concatMap cannot recover it

Example of a flawed pipeline:

```java
Flux<EventInput> unordered =
    originalSource.flatMap(this::enrichRemotely, 32);

Flux<WriteOutcome> writes =
    unordered.concatMap(this::writeOne);
```

If `enrichRemotely(E2)` finishes before `enrichRemotely(E1)`, `unordered` can emit `E2` before `E1`. Downstream `concatMap` only preserves the **already-reordered sequence of `unordered`**; it has no awareness of business sequence numbers.

Solutions depending on requirements:

- Place `concatMap` before order-sensitive I/O steps.
- If enrichment is independent and parallelizable yet **output order must be preserved**, consider `flatMapSequential` for **enrichment**, followed by `concatMap` for writes—watching memory and buffering.
- If per-key order is required, use partitioned streams and reliable sequence numbers.
- If input order is untrusted or multiple independent writers exist, rely on **Cassandra conditions** (LWT/version checks) rather than `Flux` ordering.

Example of parallel enrichment with sequential writes:

```java
Flux<WriteOutcome> result = source
    .flatMapSequential(this::enrichRemotely, 16)
    .concatMap(this::writeOne);
```

Here `enrichRemotely` must not perform side effects that require strict ordering; if it **also writes to Cassandra**, `flatMapSequential` already triggered concurrent side effects before `concatMap` began, violating ordering.

## 13. Comparing throughput, head-of-line blocking, and latency

Suppose 100 independent events each average 20 ms round-trip latency under steady cluster conditions. To illustrate the trade-off:

- Stream-wide `concatMap` launches one after another, so total completion time scales with the **sum of write latencies**.
- `flatMap(..., 16)` keeps up to 16 writes in flight, exploiting parallel I/O.
- Yet if concurrency climbs too high, cluster/driver overload sets in; p95/p99 latency, queuing, and timeouts rise, and throughput eventually **stops scaling linearly**.

This is a conceptual model, **not a real benchmark result**.

| Factor | Stream-wide `concatMap` | `flatMap` with K | Per-key `concatMap` + cross-key `flatMap` |
|---|---|---|---|
| Concurrency per subscription | 1 inner | Up to K inners | 1 inner/key, multiple keys concurrently |
| Outcome order | Matches source | Can reorder | Matches source **within each key** |
| Multi-partition utilization | Low parallelism | Higher parallelism | Balanced across keys |
| Slow event impact | Blocks all following events | Does not necessarily block others | Blocks events on the same key |
| Buffer overhead | Generally lower | Depends on prefetch/inners | Depends on group count/queues |
| Same-cell write risk | External writers can still collide | High if uncontrolled | Cross-process writers/clock skew still apply |
| When to consider | Single dependent chain | Independent events | Per-key dependencies, bounded key space |

**Never use throughput as the sole criterion.** When business correctness demands valid state, a fast pipeline writing out of order is a correctness bug.

## 14. Backpressure: a concurrency cap alone is not enough

A Reactor pipeline spans multiple layers:

```mermaid
flowchart LR
    A["Queue or HTTP ingest"] --> B["Source Flux"]
    B --> C["flatMap(maxConcurrency=K)"]
    C --> D["ReactiveCassandraOperations"]
    D --> E["CqlSession / Driver"]
    E --> F["Coordinator + replicas"]
    F --> G["Completion / error"]
    G --> H["Source ACK / Retry / DLQ"]
```

`flatMap(..., K)` caps concurrent inner publishers in **that subscription**, but does not automatically throttle all upstream producers or queues. Specifically:

- Event sources can produce too fast and **buffer unboundedly ahead of the pipeline**.
- `flatMap` has a `prefetch` parameter on some overloads affecting how many items are requested/buffered from inner publishers.
- `collectList()` retains **every result** in RAM regardless of how small concurrency is.
- Aggressive retries can add more load than fresh incoming events.
- Multiple service instances running together push total in-flight work well above K.
- A hot partition can absorb disproportionate writes even when the cluster overall looks underutilized.

Control layers should include:

1. **Replayable sources** or bounded input queues.
2. **Per-instance `maxConcurrency`** tuned to workload and replica count.
3. **Rate limiters** if the cluster needs a writes/sec ceiling.
4. **Bounded schedulers/executors** for CPU or blocking tasks outside the driver.
5. **Bounded retry budgets + exponential backoff**.
6. **Metrics** for partition/hot keys, p95/p99, queues, and errors.
7. **Graceful shutdown/drain procedures** so un-ACKed events are not dropped.

`onBackpressureBuffer` is unsafe if configured as an unbounded buffer. For non-backpressured sources, define an explicit overflow strategy: reject, pause producer, spill to a durable queue, or fail cleanly.

## 15. Error handling: should one write error stop the entire stream?

By default, when an inner publisher in `flatMap` or `concatMap` emits an error, Reactor propagates the error downstream and terminates the pipeline; already-dispatched inner writes are not "undone" by Cassandra merely because subscriptions were cancelled.

Example that risks silent data loss:

```java
// Do not use this to claim all events saved successfully.
return source
    .flatMap(event -> operations.insert(toEntity(event)), 32)
    .onErrorResume(error -> Flux.empty());
```

This swallows pipeline errors, drops failed event details, and misleads callers into thinking "everything completed."

### Capturing per-event outcomes

```java
Flux<WriteOutcome> outcomes =
    source.flatMap(event ->
        Mono.defer(() -> operations.insert(toEntity(event)))
            .map(saved -> WriteOutcome.success(event.eventId()))
            .onErrorResume(error ->
                Mono.just(WriteOutcome.failed(
                    event.eventId(), error))
            ),
        32
    );
```

Here, a failed write produces a failed outcome without tearing down the whole stream. Still:

- Upstream/source can fail before reaching the mapper.
- If persisting the failure outcome to a DLQ also fails, you need proper reporting and shutdown handling.
- If later events depend on earlier ones, **do not blindly continue as if the prior event succeeded**; `concatMap`/state-machine policy must decide.
- `WriteOutcome.failed` is just a Java record; the broker event can only be marked handled per your actual ACK/DLQ contract.

**`onErrorContinue` easily leads to unpredictable behavior** because not all operators support it uniformly and it can drop items unexpectedly. For critical writes, placing `onErrorResume` **inside each inner publisher** and recording explicit outcomes is much easier to audit.

## 16. Retries: ordering, idempotency, and post-timeout effects

A Cassandra timeout error does not prove the mutation was not applied. Some replicas may have received the write before the client timed out.

| Mutation | Can retries be safe? | Notes |
|---|---|---|
| `INSERT` event with **fixed UUID** and immutable payload | Can be designed idempotently | Keep exact primary key, values, and compatible timestamp/TTL policy |
| `UPDATE state = 'PAID'` | Depends on business rules | Concurrent writers may change state; use LWT/versioning if conditional |
| Counter `UPDATE views = views + 1` | **Not by default** | Retries can double-increment |
| `DELETE` row by full key | Often logically compatible | Must weigh timestamps, tombstones, and side effects |
| `INSERT`/`UPDATE` with TTL | Depends on expiration policy | Retries can shift expiration time |
| LWT `IF state = ?` | Must inspect outcome | Timeout may happen after the condition already applied |
| Writing two projection tables | Not an automatic transaction | Needs reconciliation, outbox, or appropriate batch semantics |

In a sequential pipeline:

```java
Flux<WriteOutcome> result = commands.concatMap(command ->
    writeCommand(command)
        .retryWhen(
            reactor.util.retry.Retry.backoff(
                2, java.time.Duration.ofMillis(100)
            ).filter(this::isTransientAndIdempotent)
        )
);
```

`writeCommand` and `isTransientAndIdempotent` are domain methods to implement. Enable retries only after **verifying mutation idempotency** and recoverable error classes. `Retry.backoff` limits retry attempts; production also requires request deadlines, jitter, metrics, and retry-storm safeguards.

**Warning:** `concatMap` **waits for the inner retry to finish** before moving to the next command. If a retry budget stretches too long, trailing commands stall. That may be right for preserving order, but it must be an explicit business decision.

With `flatMap`, many events can retry simultaneously and pile load onto the cluster. Never wrap the **entire `Flux`** in a single `retryWhen` when resubscription replays every event (including already succeeded writes) without idempotency/deduplication.

## 17. LWT checks conditions in Cassandra, not replaceable by operators

On `account_state_by_id`, "transition ACTIVE -> FROZEN only if current state is ACTIVE" can be written:

```sql
UPDATE account_state_by_id
SET state = 'FROZEN',
    last_event_id = ?
WHERE tenant_id = ?
  AND account_id = ?
IF state = 'ACTIVE';
```

This is a **lightweight transaction (LWT)**. It checks the condition inside Cassandra using conditional update semantics rather than relying solely on client send order.

In Spring Data Cassandra, to handle explicit conditional CQL, use the Reactive CQL/Driver layer appropriate for your version or verified conditional write APIs. With the Java Driver, conditional mutation results carry `[applied]`/`wasApplied()`; reactive code must **read and inspect that result**, never interpreting "Mono completed without error" as "condition was applied."

Distinguish:

- **`concatMap`:** ensures each inner publisher finishes before subscribing to the next **within one subscription**.
- **LWT:** evaluates and coordinates a precondition in Cassandra within the statement's scope.
- **`LOCAL_QUORUM`:** local datacenter replica acknowledgment threshold.
- **Write timestamp:** metadata used for cell-level conflict resolution.
- **Domain version/sequence:** business ordering defined by the application.

No single mechanism **replaces all others**. If commands carry sequence numbers from multiple producers, model sequence verification against current state rather than relying solely on Reactor outcome ordering.

### Why doesn't @Transactional help like in JPA?

Do not annotate a reactive service with `@Transactional` expecting Cassandra to gain RDBMS-style multi-table/multi-partition ACID transactions. Spring Data Cassandra does not turn multiple `INSERT`/`UPDATE` calls in a `Flux` into an all-or-nothing rollback transaction. For single-partition atomicity, logged/unlogged batches or LWTs have specific semantics and remain subject to Cassandra's limits.

## 18. Cassandra last-write-wins and clock skew

Apache Cassandra uses **cell-level write timestamps** to reconcile concurrent writes. Timestamps can originate from the client/driver or server depending on request settings and configuration. They are **not** the order in which Reactor emits outcomes.

Example:

```text
Producer A: set state='PAID'     with timestamp 2000
Producer B: set state='REFUNDED' with timestamp 1900
B sends its request after A, or B finishes after A.

When reconciling the same cell:
  'PAID' can win because timestamp 2000 is greater than 1900.
```

Even if `concatMap` dispatches A then B, if B carries a lower timestamp due to clock skew or client-assigned timestamps, **B is not guaranteed to be the final value**. Having another JVM write the same key makes overall ordering even harder to guarantee.

Therefore:

- Synchronize clocks with NTP and monitor clock skew.
- Never fabricate future timestamps to "force" update ordering.
- Never treat a CQL `timestamp` column like `updated_at` as proof of every cell's writetime.
- When state-transition invariants matter, use conditional updates/LWT or domain coordination.
- For immutable events, give each event a distinct primary key to avoid overwriting the same cells.

A pipeline with flawless Reactor ordering **can still be business-incorrect** if it ignores Cassandra's conflict semantics.

## 19. Consistency, replication, and understanding completion

Assume a keyspace with replication factor 3 in one DC:

| Consistency level | Typical acknowledgment threshold | Does not automatically guarantee |
|---|---|---|
| `LOCAL_ONE` | One replica in local DC | All replicas have converged |
| `LOCAL_QUORUM` | Two of three local-DC replicas | Absence of other writers or clock skew |
| `ALL` | All partition replicas | Multi-partition transactions or domain ordering |

When `operations.insert(entity)` returns a successful `Mono` completion, that reflects the configured consistency/driver policy. **`concatMap` waits for this completion**, not for every replica across all datacenters to converge if CL is below `ALL`.

In multi-DC setups, a `LOCAL_QUORUM` write in DC1 can finish before DC2 observes the new value. If a `concatMap` pipeline writes in DC1 and a reader in DC2 queries immediately, you cannot assume instant cross-DC read-after-write consistency.

**Query design and routing matter:** a mutation with the full partition key lets the driver route properly; consistency levels cannot fix a missing partition key or a hot-partition table.

## 20. A reactive stream is not a CQL BATCH

Two distinct concepts:

```java
// Multiple independent requests, serialized on the client.
source.concatMap(e -> operations.insert(e));
```

versus:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO account_events_by_day (...) VALUES (...);
    INSERT INTO account_events_by_day (...) VALUES (...);
APPLY BATCH;
```

`concatMap` does not form an atomic batch; if the third event fails, the first two already-written events **are not rolled back**. Conversely, batches have specific grouping semantics, single-partition isolation, or logged batchlog completion depending on batch type, yet **never** become multi-partition ACID transactions.

| Goal | Approach to consider |
|---|---|
| Many independent events, high throughput | `flatMap(..., K)` |
| A command chain where each must wait for the previous | `concatMap` |
| Parallel across accounts, sequential per account | Per-key scheduling / partitioned stream |
| Two small mutations in the same partition needing group semantics | Appropriate Cassandra `BATCH` (check batch type) |
| Multi-partition workflow needing eventual completion | Small logged batch + reconciliation if suitable |
| State-condition comparison | LWT |
| Multi-partition bulk ingestion | Bounded async/retry/backpressure, not giant `BATCH`es |

Never pick an operator just because "Batch sounds like bulk processing" or "Reactive is always faster." Choose **correctness first, throughput second**.

## 21. Paging when reading before writing

A reactive pipeline might read prior events before writing a new projection:

```java
Flux<AccountEventEntity> existing =
    operations.select(
        "SELECT * FROM account_events_by_day " +
        "WHERE tenant_id = ...", AccountEventEntity.class
    );
```

This is a pseudo-query illustrating intent; **never concatenate tenant input** into production CQL. Use parameter binding or the `Query` API with the **full partition key** and explicit authorization.

Points to watch:

- The reading `Flux` can **emit items across multiple pages** fetched by the Java Driver.
- `flatMap` may start writing items immediately in parallel as pages arrive.
- `concatMap` preserves the order **emitted by the source publisher**, which does not guarantee domain order unless the `SELECT` has matching clustering order.
- `flatMapSequential` only reorders downstream outputs after I/O, not mutation order.
- If data changes during paging, Cassandra paging **is not a transactional snapshot**.
- Never `collectList()` an entire large partition just to write sequentially afterward, unless counts are strictly bounded.

If the API requires chronological order, design valid clustering keys and `ORDER BY` within the partition rather than sorting an unbounded dataset in RAM.

## 22. Threading: do not block Reactor callbacks or driver I/O

Reactive pipelines do not need every step wrapped in `subscribeOn(Schedulers.boundedElastic())`. `ReactiveCassandraOperations` uses asynchronous infrastructure; adding pointless schedulers increases context switching without improving I/O.

Anti-pattern:

```java
// Wrong: blocks each event and wraps it in a fake async Mono.
source.flatMap(event -> {
    operations.insert(toEntity(event)).block();
    return Mono.just(event);
});
```

Or:

```java
// Wrong: standalone subscribe makes write completion unobservable.
source.doOnNext(event ->
    operations.insert(toEntity(event)).subscribe()
);
```

Correct: **return the `Mono` from the lambda** and compose.

CPU-light mapping and validation can run inside `map` or the `flatMap` mapper. If calling a blocking library (e.g., legacy JDBC, file I/O) is unavoidable, isolate it on a dedicated bounded scheduler/executor and measure throughput. **Never use a blocking thread pool to turn the reactive Cassandra API into synchronous calls.**

Likewise, never assume adding `publishOn` fixes the order of mutations already started concurrently: schedulers pick **which thread processes signals**, whereas `flatMap`/`concatMap` control **subscription and concurrency**.

## 23. Testing operator ordering with StepVerifier

Before hitting real Cassandra, test **operator semantics** using test-controlled publishers.

### Testing that concatMap subscribes to the second event only after the first finishes

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class OperatorOrderTest {

    @Test
    void concatMapSubscribesSequentially() {
        Sinks.One<String> first = Sinks.one();
        Sinks.One<String> second = Sinks.one();
        AtomicInteger subscribed = new AtomicInteger();

        Flux<String> result = Flux.just("A", "B")
            .concatMap(value -> {
                return (value.equals("A") ? first : second)
                    .asMono()
                    .doOnSubscribe(s -> subscribed.incrementAndGet());
            });

        StepVerifier.create(result)
            .then(() -> assertEquals(1, subscribed.get()))
            .then(() -> first.tryEmitValue("saved-A"))
            .expectNext("saved-A")
            .then(() -> assertEquals(2, subscribed.get()))
            .then(() -> second.tryEmitValue("saved-B"))
            .expectNext("saved-B")
            .verifyComplete();
    }
}
```

No Cassandra is involved here. The test uses `Sinks.One` to hold A's completion intentionally; B is subscribed only after A finishes. This verifies **Reactor ordering**, not Cassandra timestamps or consistency.

### Testing flatMapSequential can be misleading

With `flatMapSequential`, both A and B can be subscribed before A finishes. B can **finish writing first**, yet B's result is buffered and only emitted after A's result. Hence, an integration test that only asserts `List<WriteOutcome>` order **does not prove database write order in Cassandra**.

Write separate tests measuring subscribe/completion timestamps (using controlled synthetic delays) and real Cassandra tests with conflicts/sequences when needed.

## 24. Integration testing with ReactiveCassandraOperations

Integration tests should run on a **dedicated, cleanable keyspace**, never against production clusters and never generating synthetic load on user-facing databases.

JUnit skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.List;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveEventWriteIntegrationTest {

    @Test
    void independentEventsAreAcknowledged() {
        Flux<EventInput> events = Flux.just(
            fixture("E1"), fixture("E2"), fixture("E3")
        );

        StepVerifier.create(
                service.writeIndependent(events, 3)
                    .collectList()
            )
            .assertNext(outcomes -> {
                assertThat(outcomes).hasSize(3);
                assertThat(outcomes)
                    .allMatch(WriteOutcome::acknowledged);
            })
            .verifyComplete();

        // Read back each event by its full primary key.
    }
}
```

`fixture`, `service`, entity mapping, and schema must be implemented in the test project. Each event needs its own UUID and a clear data contract. `collectList` is fine in a test with **three elements**, not on unbounded production pipelines.

**Do not assert outcome order for `flatMap`**. When verifying results, match the set of `eventId`s regardless of list position.

### Test cases to include

| Case | Expectation |
|---|---|
| Three `INSERT`s of immutable rows with distinct keys using `flatMap` | All acknowledged and readable; do not assert completion order |
| Three `INSERT`s using `concatMap` | Each write starts after the prior write completes within that subscription |
| `flatMapSequential` where inner B is faster than A | Emits A then B, while side effects may run concurrently |
| Two `UPDATE`s to the same primary key | Final state can vary with timestamps/concurrency |
| Per-key `groupBy` on a small key set | Same key follows source order; different keys can run in parallel |
| Excessive group key cardinality | Monitoring/queue bounds or broker-level partitioning in place |
| One insert fails with inner `onErrorResume` | Failed outcome recorded; remaining events handled per policy |
| Unhandled error | Pipeline terminates; never claim already-sent writes rolled back |
| Idempotent retry | Does not mutate event UUID or immutable payload unintentionally |
| Counter retry | Not safe by default; double-count risk controlled |
| LWT condition false | Never confuse `false` with a driver error |
| Consumer cancels | Never assume already-sent writes rolled back |
| In-flight cap K | Not exceeded within the test subscription |
| Different RF/CL settings | Evaluate ACKs and read-after-write across replicas/DCs |
| Paging when reading before writing | No dropped pages or misread data ordering |

**`StepVerifier`** tests signals and completion; **Cassandra integration tests** verify CQL/schema/mapping and DB state; **fault tests** verify timeouts/network/replica failures in a multi-node lab. Do not mash all three into one unfocused test.

## 25. Benchmarking flatMap, concatMap, and per-key ordering

To make data-driven decisions, use a representative dataset and topology:

1. Create a test keyspace with target RF/CL.
2. Prepare identical event sets with **stable UUIDs**, realistic row sizes, and matching tenant/account/day distribution.
3. Include two workloads: (A) **independent append-only writes**, (B) **same-key mutations needing ordering**.
4. Warm up mappings, metadata, connections, and prepared statements.
5. Run stream-wide `concatMap`, `flatMap(..., K)` across multiple K values, and per-key serialization (on a controlled key set).
6. Wait for **all stages/pipelines to complete**, not just how fast the producer emits the `Flux`.
7. Record failed outcomes too; never strip errors out of throughput numbers.
8. Use cluster monitoring and driver metrics to watch hot partitions, coordinator load, and compaction.

### Metrics to collect

| Metric | Why it matters |
|---|---|
| `acknowledged writes/sec` | Throughput completing at target consistency |
| p50/p95/p99 latency | Latency and tail behavior as concurrency rises |
| In-flight requests | Confirms concurrency caps actually hold |
| Pending queue / buffer size | Prevents unbounded memory growth |
| Timeouts / unavailable / overload | Evaluates stability under pressure |
| Retry count / retry budget | Detects retry storms |
| App CPU, GC, network | Overhead from Reactor, mapping, and buffers |
| Replica/coordinator CPU, disk I/O | Real Cassandra cluster load |
| Compaction backlog, tombstones | Data-model cost and write amplification |
| Hot partitions | Raising concurrency alone cannot fix hotspots |
| State correctness / order violations | Ensures optimizations never break business invariants |

Never compare operators under mismatched RF/CL, datasets, or batch semantics and call it fair.

### When raising K stops helping

Increasing `flatMap` concurrency improves throughput up to a point; beyond that, request queues lengthen, p99 latency spikes, timeouts and retries climb. Choose K from **SLOs and error budgets**, not the highest default parameter of a Reactor overload.

## 26. Common mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `flatMap` for same-state `UPDATE` chains expecting order | Mutations/ACKs can reorder | `concatMap`, per-key serialization, and LWT if needed |
| Using `flatMapSequential` to enforce sequential writes | Only orders outputs; side effects still run concurrently | `concatMap` for side-effect ordering |
| Using `concatMap` for millions of independent events | Head-of-line blocking, poor throughput | `flatMap` with tuned K |
| Unbounded `groupBy` over millions of keys | Buffer/group overhead and stalls | Partitioned source or bounded key space |
| Calling `subscribe()` inside `doOnNext` or `map` | Fire-and-forget; drops errors and completion | Compose returned `Mono` |
| Calling `block()` in a reactive pipeline | Blocks threads, hurts scalability | Non-blocking chaining |
| Swallowing pipeline errors via `onErrorResume(... -> empty)` | Silent event loss | Explicit per-event outcomes / DLQ |
| Retrying the whole `Flux` without idempotency | Replays already-succeeded events | Per-event scoped retries with stable IDs |
| Retrying counter increments | Double counting | Deduplication or different counting model |
| Treating `concatMap` as a transaction | Earlier applied writes do not roll back | LWT/batch/reconciliation per semantics |
| Treating ACK as cluster-wide convergence | Cross-DC reads may be stale | Understand RF/CL and replication |
| Ignoring timestamps and clock skew | "Later" writes can lose | Synchronize clocks; use conditional state checks |
| Confusing `flatMap` concurrency with global rate limit | Total load across instances exceeds limits | Enforce system-wide quota/rate control |
| `collectList` on unbounded streams | Unbounded RAM growth | Stream outcomes + bounded buffering |
| Tests asserting only outcome list order | Hides concurrent DB writes | Test subscription timeline and Cassandra state |
| Skipping authorization because stream is grouped by `tenantId` | Risk of cross-tenant writes | Validate actor and partition key |
| Using async writes to fix a hot partition | Worsens hotspot contention | Design buckets/shards around queries |

## 27. Production checklist for coordinating reactive writes

1. **Goal:** do you need maximum throughput or strict per-command ordering?
2. **Dependencies:** which mutations are independent, and which touch the same cell/key?
3. **Source order:** does upstream guarantee per-key ordering, or was it scrambled by merge/`flatMap`?
4. **Partition key:** are tenant/account/bucket components verified against the schema?
5. **Operator:** is choosing `flatMap`, `concatMap`, or per-key serialization justified?
6. **Do not confuse `flatMapSequential`:** is downstream order distinguished from side-effect order?
7. **Concurrency:** is `maxConcurrency` capped and benchmarked against SLOs?
8. **Cardinality:** does `groupBy` bound active keys/buffers, or is a partitioned source used?
9. **Backpressure:** are upstream queues bounded/durable with no unbounded buffers?
10. **Mapping:** do `@Table` entities, composite keys, and converters match CQL types?
11. **Subscription:** no manual `subscribe()` in services or writes inside `doOnNext`?
12. **Threading:** no `block()` or blocking external I/O on Reactor/driver threads?
13. **Error handling:** are per-event outcomes and continue/stop policies explicit?
14. **Retries:** are idempotency, stable event IDs, backoff, and retry budgets verified?
15. **Counters/TTLs:** are retry impacts on counts and expirations understood?
16. **Consistency:** do RF/CL and multi-DC settings match read-after-write needs?
17. **Timestamps:** have clock skew and last-write-wins effects on business order been evaluated?
18. **LWT:** when state preconditions matter, are `IF` and `[applied]` checked?
19. **Batches:** are `Flux` operators never confused with atomic multi-partition batches/transactions?
20. **Testing:** do `StepVerifier` subscription-order tests, Cassandra integration tests, and failure labs exist?
21. **Observability:** are p95/p99, outstanding writes, errors, hot partitions, and compaction monitored?
22. **Shutdown:** are in-flight un-ACKed events drained and replay-safe on restart?
23. **Security:** are actors/tenants authenticated without trusting raw partition IDs or CQL identifiers?
24. **Documentation:** are Reactor guarantees clearly separated from Cassandra guarantees?

**Conclusion:** In **Spring Data Cassandra reactive**, `flatMap` fits writing many independent mutations with bounded concurrency, whereas `concatMap` fits steps that must wait for each other sequentially **within one subscription**. `flatMapSequential` only preserves **result emission order**, without serializing concurrent `INSERT`/`UPDATE` side effects. When ordering only matters **per account/tenant**, per-key pipelines can help, provided you manage key cardinality, partitioned sources, and multi-instance coordination. Regardless of operator choice, **Cassandra still resolves conflicts via write timestamps and conditional semantics**, consistency still defines replica acknowledgment thresholds, and Reactor creates no multi-partition transactions. A correct system combines **query-driven schemas, partition keys, idempotency, backpressure, LWT where needed, testing, and monitoring**.

## References

- [Spring Data Cassandra — Reactive Infrastructure](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra.html): `ReactiveCassandraTemplate`, `ReactiveCassandraOperations`, and composition/subscription.
- [Spring Data Cassandra — ReactiveCassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/ReactiveCassandraOperations.html): `insert`, `update`, and `select` APIs.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, `concatMap`, `flatMapSequential`, and concurrency semantics.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): backpressure, operator selection, and error handling.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): testing reactive signals and ordering.
- [Apache Cassandra — Dynamo Architecture](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html): distribution, replicas, consistency, and mutation timestamps.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys, clustering, and query-driven design.
- [Apache Cassandra — CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT`/`UPDATE`, LWT, timestamps, and batch semantics.
