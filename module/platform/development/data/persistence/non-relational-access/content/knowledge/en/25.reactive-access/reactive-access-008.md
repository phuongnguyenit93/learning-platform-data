# Preserving Order When Results Are Processed Concurrently

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — learn how Java applications access document, key-value, wide-column, and graph NoSQL models using MongoDB, Redis, Cassandra, and Neo4j; choose drivers, design reads/writes, and evaluate indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Asynchronous and Reactive. This lesson clarifies how to **preserve result ordering while tasks execute concurrently** using Project Reactor, Reactive Streams, and Java asynchronous APIs, while distinguishing **return ordering** from **write or side-effect ordering**.

A Java API receives a list of three product codes `[A, B, C]` and concurrently reads MongoDB, Redis, Cassandra, or Neo4j to assemble results. Query B takes 20 ms, C takes 70 ms, and A takes 200 ms. If the API returns in completion order `[B, C, A]`, the client can mismatch records against input rows. A developer swaps `flatMap` for `flatMapSequential`, sees the response come back `[A, B, C]`, and then applies the same trick to three account update commands. However, **all three writes could still have executed and committed in B, C, A order**. Preserving result emission order **does not automatically guarantee database side-effect order**.

This is a lesson about **ordering contracts**, not a lesson about "always picking the fastest Reactor operator." Every workflow must answer: *which ordering matters, where is it defined, is it protected within one JVM or across multiple instances, and what happens when an operation is slow, errors, retries, or cancels?*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input order**, **start order**, **completion order**, **downstream emission order**, and **commit/side-effect order**.
2. Choose `map`, `flatMap`, `concatMap`, `flatMapSequential`, and other operators matching exact ordering and concurrency requirements.
3. Write Reactor pipelines preserving input order across asynchronous NoSQL queries while bounding concurrency and memory.
4. Explain **head-of-line blocking** in `flatMapSequential`, when to accept it, and when to switch to out-of-order responses with correlation IDs.
5. Preserve order **per business key** (such as `customerId`/`orderId`) while running independent keys concurrently, along with the limits of `groupBy` and multi-instance deployments.
6. Never confuse an ordered response with **write ordering, read-your-writes, exactly-once, or transaction atomicity** in MongoDB/Redis/Cassandra/Neo4j.
7. Use sequence numbers, versions, conditional writes, idempotency keys, and event partitioning to protect state when completions arrive out of order.
8. Handle timeouts, retries, cancellation, backpressure, failing/missing items, and dead letters without shifting data positions.
9. Compare result ordering via `CompletableFuture` vs Reactor and evaluate the cost of waiting for the entire batch.
10. Write deterministic tests with `StepVerifier`/virtual time and integration tests for contention, commit ordering, and partial failures.

## 2. Order Is a Contract That Must Be Named

Suppose a source emits three requests in sequence:

```text
Input:
  index=0, key=A, delay=200ms
  index=1, key=B, delay=20ms
  index=2, key=C, delay=70ms
```

At least five orderings must be distinguished:

| Order Type | Question | Observable Example |
| --- | --- | --- |
| **Input/source order** | In what order does the source emit elements? | A → B → C |
| **Subscription/start order** | When do async operations start? | A, B, C nearly simultaneously |
| **Completion order** | Which I/O finishes first? | B → C → A |
| **Emission/downstream order** | In what order does the subscriber see results? | Either A → B → C or B → C → A |
| **Side-effect/commit order** | When did writes mutate stored data? | Possibly B → C → A |

**Reading a list** usually needs emission order matching input order to align positions; **updating state on the same aggregate** may require preserving *write/commit order*. Both problems carry different constraints and must not be solved with a generic "re-sort results" step.

### 2.1. Timeline Diagram

```mermaid
sequenceDiagram
    participant S as Flux input
    participant A as Task A
    participant B as Task B
    participant C as Task C
    participant D as Downstream
    S->>A: subscribe A
    S->>B: subscribe B
    S->>C: subscribe C
    B-->>D: complete B (20ms)
    C-->>D: complete C (70ms)
    A-->>D: complete A (200ms)
    Note over D: This is the order flatMap can emit
```

With `flatMapSequential`, B and C can still finish early, yet their results must **wait for A** before emitting downstream. With `concatMap`, B starts only after A's publisher finishes, changing both start times and throughput.

### 2.2. An Ordered Input List Does Not Make Everything Else Ordered

`List.of(A,B,C)` is ordered. Once tasks run across executors, network I/O, and databases, completion times no longer map cleanly to list positions. Even results from **one** NoSQL query lack stable order unless the database is explicitly asked to sort/read by key under a specific contract.

In MongoDB, stable pagination typically requires specifying `sort` with a unique tie-breaker. In Cassandra, meaningful row order binds to clustering columns **within an appropriate partition/query**, not arbitrary cluster-wide order. In Redis, ordering semantics depend on List/Stream/Sorted Set/Set structures; a `SET` preserves no list order. In Neo4j, `MATCH` guarantees no row order without `ORDER BY`. **Reactive operators can preserve only order that upstream actually defined.**

## 3. Reactive Streams: Elements Emit, Not Necessarily Process Sequentially

In Project Reactor:

- `Mono<T>` represents a source of at most one successful element (or empty/error).
- `Flux<T>` represents a source of 0..N elements plus a completion/error signal.
- `Publisher`/`Subscriber` belong to Reactive Streams; sources may be async and throttled by request demand.
- I/O does not begin merely because a *cold* `Mono` is created; it typically starts upon subscription. *Hot publishers* or already-started external futures behave differently.
- **Asynchronous** does not mean **parallel CPU**; many I/Os can wait asynchronously on few threads.
- **Parallel** does not automatically mean emitting out of order; how publishers and operators compose decides that.

Example ordered source:

```java
Flux<String> sourceIds = Flux.just("A", "B", "C");
```

If mapped synchronously:

```java
Flux<String> upper = sourceIds.map(String::toUpperCase);
// Emits A, B, C in upstream order.
```

Yet if each ID spawns a `Mono` with varying completion latencies, flattening operators behave differently:

```java
Flux<String> loaded = sourceIds.flatMap(
    id -> fetchNameAsync(id) // Service-provided Mono<String>.
);
```

`flatMap` subscribes to multiple inner publishers and **merges signals as they arrive**, so downstream must not assume input order.

## 4. Comparison Table of Reactor Operators on Ordering

| Operator / Usage | Runs Multiple Inners Concurrently? | Preserves Input Order Downstream? | Suitable For |
| --- | --- | --- | --- |
| `map(fn)` | Does not spawn inner async | Yes, follows upstream | Lightweight synchronous transforms |
| `flatMap(fn, concurrency)` | Yes, up to limit | **No** | Independent I/O; returns result with key |
| `concatMap(fn)` | **Subscribes inners sequentially** | **Yes** | Workflows needing task-by-task execution order |
| `flatMapSequential(fn, concurrency)` | Yes | **Yes** | Concurrent I/O reads returning in input order |
| `flatMap(...).sort(...)` | Yes | Only after buffering and sorting all | Small batches with clear indexes; never infinite streams |
| `parallel(n).runOn(...).sequential()` | Yes across rails | Not for promising overall input order | Independent CPU-bound transforms |
| `merge(publishers)` | Usually subscribes concurrently | No | Merging multiple sources by arrival |
| `concat(publishers)` | Subscribes one after another | Yes by source | Chaining sources sequentially |
| `zip(publishers)` | Can subscribe concurrently | Pairs by position per source | Pairwise positional joins where sources align |

The table assumes each `flatMap`/`flatMapSequential` inner emits one result, or all results of one inner form a group. When an inner emits multiple elements, `flatMapSequential` preserves **inter-inner order per source** as well as the internal order within each inner. `flatMap` can interleave elements across inners.

**Important note:** `flatMapSequential` does not protect write ordering. It coordinates only **when results emit downstream**, while inner operations have already executed concurrently.

## 5. Deterministic Timing Example: `flatMap`, `flatMapSequential`, `concatMap`

Use `Mono.delay` to simulate async I/O. Because this touches no database, it cleanly illustrates ordering without a cluster.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

record Job(int index, String id, long delayMs) {}

static Mono<String> loadAsync(Job job) {
    return Mono.delay(Duration.ofMillis(job.delayMs()))
        .map(tick -> job.id());
}

var jobs = Flux.just(
    new Job(0, "A", 200),
    new Job(1, "B", 20),
    new Job(2, "C", 70)
);

Flux<String> completionOrder =
    jobs.flatMap(job -> loadAsync(job), 3);

Flux<String> orderedResults =
    jobs.flatMapSequential(job -> loadAsync(job), 3);

Flux<String> serialResults =
    jobs.concatMap(job -> loadAsync(job));
```

Each pipeline is **cold** here, restarting `Mono.delay` when subscribed individually. Expected output under non-blocked timers:

```text
flatMap:           B, C, A
flatMapSequential: A, B, C
concatMap:         A, B, C
```

### 5.1. Why Total Elapsed Time Differs

With delays 200, 20, and 70 ms:

- `flatMap` and `flatMapSequential` can subscribe all three promptly, so total time is dominated by **200 ms** plus overhead.
- `concatMap` subscribes B after A, and C after B, taking roughly **290 ms** plus overhead.
- `flatMapSequential` withholds B/C despite finishing early; downstream must wait for A, causing **head-of-line blocking**.

Numbers are illustrative, not a pledge schedulers finish at exact millisecond marks on a busy JVM.

### 5.2. Never Turn Sleep-Based Examples into Flaky Tests

Running `Thread.sleep(250)` and asserting order flakes easily under CPU load and OS thread scheduling. Use Reactor `StepVerifier.withVirtualTime` for timer behaviors, or test-controlled publishers via `Sinks.One` to drive completion order explicitly. Tests must verify operator logic rather than demanding schedulers finish at exact wall-clock milestones on CI machines.

## 6. `flatMap`: High Throughput When Order Does Not Matter

An independent lookup by product ID, where `ids` is an ordered list from an HTTP request:

```java
record ProductResult(String requestedId, String name) {}

List<String> ids = List.of("A", "B", "C");

Flux<ProductResult> output = Flux.fromIterable(ids)
    .flatMap(id ->
        mongoProductRepository.findById(id)
            .map(product -> new ProductResult(
                id, product.getName()
            ))
    , 16);
```

Assume `mongoProductRepository.findById` returns `Mono<Product>` from a true reactive repository. `flatMap(...,16)` caps concurrent inner subscriptions, yet:

- Results may emit **out of input position**.
- If an ID has no product and returns `Mono.empty()`, output **drops the row** with no placeholder.
- If one lookup errors, default behavior **terminates the whole pipeline** and cancels sibling inners.
- Including `requestedId` in the DTO saves the client from guessing which index matched which ID.

If the API contract is "return whichever results exist" and the client correlates by `requestedId`, `flatMap` can fit well. If the API contract requires **one result per input in exact position**, change the mapping strategy and operator.

## 7. `flatMapSequential`: Concurrent Execution, Exact Input-Order Emission

A commonly suitable option for batch reads:

```java
record ProductRow(
    String requestedId,
    boolean found,
    String name,
    String errorCode
) {}

Mono<ProductRow> lookup(String id) {
    return mongoProductRepository.findById(id)
        .map(product ->
            new ProductRow(id, true, product.getName(), null)
        )
        .switchIfEmpty(Mono.just(
            new ProductRow(id, false, null, "NOT_FOUND")
        ));
}

Flux<ProductRow> results = Flux.fromIterable(ids)
    .flatMapSequential(id -> lookup(id), 8);
```

- Up to **8 lookups** can run concurrently without losing input order on emission.
- `switchIfEmpty` ensures missing inputs still emit **one output** at their matching position.
- To represent per-item errors without aborting the batch, add typed error handling (see error handling section).
- If a request repeats identical IDs, each occurrence remains one position; if deduplicating queries, map results back to every original position.

### 7.1. One Slow Result Can Hold Back Many Finished Results

Suppose A takes 5 seconds while 7 other queries finish in 50 ms. `flatMapSequential` must buffer them until A can emit first, causing:

- Higher downstream-observed latency for B–H.
- Growing internal buffers if upstream keeps emitting and concurrency/prefetch are high.
- Client disconnect cancellations discarding already-computed results.
- If one inner never finishes, the pipeline stalls at the head of the line.

Thus "ordered yet concurrent" **has a cost**. Put `timeout` on each inner, cap concurrency, and check whether UX truly needs global ordering or just correlation keys.

### 7.2. Order Is Preserved from the **Source `Flux`**

`flatMapSequential` does not sort by `createdAt`, `id`, `sequenceNumber`, or any "business order." It only preserves **the order elements emitted from upstream**. If a MongoDB/Neo4j query returns unsorted rows, applying `flatMapSequential` simply preserves an arbitrary order.

For business ordering:

```java
Flux<Order> orders = Flux.from(
    mongoCollection.find(filter)
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
);
```

Here `Sorts` comes from the MongoDB Java driver; the snippet illustrates sort criteria on reads. Choose meaningful sort keys with tie-breakers and matching indexes. Never use `Flux.sort` to fix unbounded streams or queries fetching excessive rows.

## 8. `concatMap`: When Work Must Execute Sequentially in Upstream Order

If an account has three **dependent** changes:

```text
event seq=41: balance 100 -> 150
event seq=42: balance 150 -> 120
event seq=43: balance 120 -> 140
```

Running three concurrent writes on the same account can corrupt final state. Given a source guaranteed to emit events in increasing `seq` order and **a single owner processing that account**, you can use:

```java
Flux<AccountEvent> eventsForOneAccount = ...;

Flux<WriteAck> acknowledgments = eventsForOneAccount
    .concatMap(event ->
        persistEventInDatabase(event)
    );
```

`concatMap` subscribes to the publisher for seq 42 **only after** seq 41's publisher finishes. Provided `persistEventInDatabase` **completes only after database write acknowledgment** per driver contract and does not spawn detached fire-and-forget writes, sequential subscription preserves **dispatch and ACK observation order** inside this pipeline.

**Yet** never infer that everything is universally ordered:

- Another Java instance can still write the same account unless partitioning/locks/conditional versions prevent it.
- An ACK can be lost after the server committed; outcomes need reconciliation.
- Side effects inside the publisher can still detach if code sneaks in `subscribe()` or calls an async API and returns `Mono.just(...)` early.
- A replayed seq 41 arriving after seq 43 can overwrite backward without version/idempotency guards.
- If the source emitted seq 43 before seq 42, `concatMap` executes in that **wrong order**.

### 8.1. Anti-Pattern: `subscribe` Inside `map`

```java
Flux<WriteAck> broken = events.map(event -> {
    persistEventInDatabase(event).subscribe(); // Fire-and-forget.
    return new WriteAck(event.id(), "SENT");
});
```

`map` emits `SENT` before the write may have finished. Wrapping with `concatMap` outside **cannot manage** a self-subscribed task. Write errors may never reach the caller, cancellation is detached, and retries easily duplicate side effects.

**Right:** return the work publisher into the pipeline:

```java
Flux<WriteAck> controlled = events
    .concatMap(event -> persistEventInDatabase(event));
```

In Reactor, compose rather than manually calling `subscribe` deep inside services.

## 9. Result **Emission** Order Does Not Protect **Commit** Order

Consider async writes finishing unevenly:

```java
Flux<WriteAck> visibleInInputOrder = events
    .flatMapSequential(event -> saveToNoSql(event), 8);
```

Suppose three events target the same document:

```text
input:           V7, V8, V9
save completes:  V9, V7, V8
emitted result:  ACK(V7), ACK(V8), ACK(V9)
final DB value:  Possibly V8 instead of V9
```

**Key point:** `flatMapSequential` sorts **ACKs** before emitting them, yet the writes were dispatched concurrently. It **does not roll back**, **does not serialize commits**, and **does not automatically enforce last-write-wins by event version**.

When the invariant is "final state must reflect the latest event," you usually need one of:

1. **Serialize per key:** a single writer processes events for the same aggregate in meaningful source order.
2. **Conditional write/CAS:** update only if source version is newer than stored version.
3. **Operation ID + idempotency:** never re-apply the same effect when an event redelivers.
4. **Aggregate transaction/lock:** related mutations commit atomically per database capabilities.
5. **Reconciliation:** verify against source-of-truth after errors, timeouts, or late events.

Sorting results downstream **never replaces** those mechanisms.

## 10. Keeping Order per Key While Running Different Keys Concurrently

A system serves many customers:

```text
customer-A: events A1, A2, A3  (must keep order)
customer-B: events B1, B2     (independent of A)
customer-C: events C1, C2     (independent of A/B)
```

We want **serial processing per customer**, without locking the whole system. If the event source is a `Flux` validly ordered per key, one Reactor approach:

```java
Flux<AccountEvent> source = ...;

Flux<WriteAck> acks = source
    .groupBy(AccountEvent::accountId)
    .flatMap(group ->
        group.concatMap(event ->
            writeAndAck(event)
        ),
        32
    );
```

Meaning:

- `groupBy` creates `GroupedFlux` instances per `accountId`.
- `concatMap` inside each group preserves the order **events arrived in that group** and runs one inner at a time.
- `flatMap(...,32)` allows up to 32 groups to process concurrently.
- There is **no global order** across acks for accounts A/B/C; that is valid when invariants are independent per account.

### 10.1. Critical Limits of `groupBy`

`groupBy` is not a distributed partitioning system. It runs inside **one subscription/pipeline** and creates trouble when:

- Millions of distinct keys exist (high group cardinality).
- Emitted groups exceed concurrency so groups wait unconsumed, triggering backpressure/stalls.
- One group hits a slow task stalling subsequent events for that key.
- The source is infinite; groups retain resources until completion/cancel per operator semantics.
- Two JVM instances receive events for the same account without shard/key ownership; each runs its own `groupBy`, causing concurrent write races.

With very high key cardinality, prefer **key-partitioned brokers**, fixed worker/shard counts, bounded per-key queues, or conditional writes instead of spawning long-lived `GroupedFlux` per ID.

### 10.2. Within-Group Order Still Depends on Arrival Order

If the broker/event source delivers:

```text
account-A seq=13, then seq=12
```

`concatMap` processes 13 before 12. It **does not automatically know `sequenceNumber` must increase**. Order must be established **before processing**, or the writer must enforce version conditions rejecting seq 12 over seq 13. Never rely on `groupBy` alone to fix an out-of-order source.

## 11. Preserving Order Across JVMs and Services

One Java process can preserve order inside its own pipeline, yet distributed systems face multiple producers/consumers, retries, and network delays. Contracts outside Reactor are required.

### 11.1. Broker Partition Keys

When using Kafka or a similarly partitioned event bus:

```text
event key = tenantId + "|" + accountId
same-key events -> same partition (per config/contract)
consumer reads partition in offset order
```

This preserves order **within a partition** when producer/broker configuration and protocols hold. It **does not** guarantee order across partitions, and reading in offset order does not force parallel DB writes for the **same key** to commit in order.

Watch out for producer retries, multiple producers sharing a key, partition reassignments, consumer rebalances, and deduplication. If a consumer reads offsets in order and then runs `flatMap(save, 32)` on the **same key**, writes can still invert.

### 11.2. Business Sequence Numbers Differ from Broker Offsets

An event can carry:

```json
{
  "eventId": "ev-1048",
  "tenantId": "tenant-a",
  "aggregateId": "account-17",
  "aggregateVersion": 42,
  "type": "BalanceChanged"
}
```

`aggregateVersion` is the **business** sequence assigned by the source of truth inside a transaction/aggregate update. Broker offsets/sequences mark log position only and cannot replace database versions across topology changes, replays, or multi-source ingestion.

### 11.3. What If Event Versions Are Missing?

You can assign an **ingestion sequence** before parallelizing if every event passes through a single sequencer and the business contract only requires arrival order. However, an index generated by `Flux.index()` after merging two streams **cannot recover** earlier business order. Establish the sequence origin explicitly instead of stamping numbers and treating them as a system-wide timeline.

## 12. Conditional Writes: Protecting State from Out-of-Order Completions

Suppose MongoDB holds a projection document:

```json
{
  "_id": "tenant-a|account-17",
  "aggregateVersion": 42,
  "balanceMinor": 14000
}
```

When event version 41 arrives after version 42, the application must not apply the stale state. One approach is a **conditional** update by business version:

```java
// MongoDB Java Reactive Streams Driver: Publisher<UpdateResult>.
// Example applies when the target document already exists.
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import reactor.core.publisher.Mono;

Mono<UpdateResult> applyIfNewer(AccountEvent event) {
    String id = event.tenantId() + "|" + event.accountId();

    return Mono.from(collection.updateOne(
        Filters.and(
            Filters.eq("_id", id),
            Filters.lt("aggregateVersion", event.version())
        ),
        Updates.combine(
            Updates.set("balanceMinor", event.balanceMinor()),
            Updates.set("aggregateVersion", event.version())
        )
    ));
}
```

**This is Java pseudocode following the driver API**, assuming `collection` is a reactive Mongo collection and types like `UpdateResult`/`AccountEvent` are defined. It **does not** upsert an absent document; `matchedCount=0` can mean the document is missing **or** its version is already ≥ event version. The caller must distinguish these per policy or manage creation with proper uniqueness/conditions. If an event shares the same version with a different payload, that is a conflict to investigate—never blindly report a safe duplicate.

MongoDB guarantees atomicity on **one document** per its update/transaction mechanisms. When a mutation spans multiple documents and relationships, design transaction scope and idempotency explicitly; one conditional update does not solve multi-store atomicity.

### 12.1. Different NoSQL Stores, Different Guards

| Store / Access Path | Mechanisms to Consider | Scope to Verify |
| --- | --- | --- |
| MongoDB | Filter `_id + version` in one update; transaction for multi-document | Document atomicity, transaction config, and retry semantics |
| Redis | Lua script/transaction comparing version and setting atomically where supported | Single-key/shard scope, failover/durability, script behavior |
| Cassandra | LWT `IF`/conditional update when compare-and-set is truly required | Paxos cost, partition scope, consistency, timeouts |
| Neo4j | Write transactions, constraints, locks/optimistic versions on aggregate nodes | Writer order and relationship cardinality |
| DynamoDB | `ConditionExpression` on `UpdateItem`/`PutItem` | Item atomicity, conflicts vs throttling/timeouts |
| Search/vector projection | Engine-side version/seq conditions or per-ID sequencer | Prevent late events overwriting, deletes/tombstones, and refreshes |

Never assume every store shares an identical "setIfNewer" API. Choose mechanisms by invariant and **deployed version documentation**, measuring cost under contention.

### 12.2. Never Check Version Separately and Then Write

Wrong:

```text
GET aggregateVersion = 41
if event.version == 42:
    UPDATE document with version 42  // unconditional
```

Another writer can commit version 43 between `GET` and `UPDATE`. To prevent **races**, evaluate the condition **inside the same atomic operation/transaction** that performs the write.

## 13. When Only JSON Return Order Must Be Preserved

Some use cases **do not need serialized database reads**:

```text
Input:  [ID-A, ID-B, ID-C]
Output: [Result-A, Result-B, Result-C]
```

Reactor solution:

```java
Flux.fromIterable(requestedIds)
    .flatMapSequential(id ->
        repository.findById(id)
            .map(doc -> Lookup.found(id, doc))
            .switchIfEmpty(Mono.just(Lookup.missing(id)))
            .onErrorResume(error ->
                Mono.just(Lookup.failed(id, errorCategory(error)))
            ),
        12
    )
    .collectList();
```

Output contains **one element per input** because each inner emits at most one result and errors convert into typed results. Lookups still overlap concurrently; the JSON response after `collectList()` matches input order.

If datasets are large, `collectList()` retains everything in memory; bound request size/page size. For streaming APIs, `flatMapSequential` still works, though you must plan for buffering and head-of-line latency.

### 13.1. Handling Duplicate Request IDs

Input `[A, B, A]` has three positions despite only two distinct IDs. If optimizing by deduplicating queries:

1. Preserve every `(index, requestedId)` position.
2. Build an `id → fetched value` map or a **request-scoped** `Mono.cache` if appropriate.
3. Map results back to every position without dropping the second occurrence.
4. Never share caches across tenants when identity/authorization differs.

Never call `distinct()` on input and return two results when the API promised three positions. Output ordering is a contract, not an accidental side effect of the database.

### 13.2. When the Response Accepts Completion Order

If an API streams SSE/WebSocket events like:

```json
{"requestIndex": 2, "id": "C", "state": "DONE"}
{"requestIndex": 1, "id": "B", "state": "DONE"}
{"requestIndex": 0, "id": "A", "state": "DONE"}
```

the client can render finished items immediately **without stalling behind A**, provided each message includes a correlation ID and the application contract allows out-of-order delivery. This often improves UX when one lookup is occasionally very slow.

## 14. Indexing Before Parallelizing and Reassembling Results

One way to retain positional binding while merging async results:

```java
record IndexedResult(long index, String id, Result value) {}

Flux<IndexedResult> completedAsReady =
    Flux.fromIterable(ids)
        .index()
        .flatMap(tuple -> {
            long position = tuple.getT1();
            String id = tuple.getT2();

            return lookupAsync(id)
                .map(value -> new IndexedResult(
                    position, id, value
                ))
                .switchIfEmpty(Mono.just(
                    new IndexedResult(
                        position, id, Result.missing(id)
                    )
                ));
        }, 16);
```

`index()` tags `0,1,2,...` in the **order upstream emitted at that point**. After `flatMap`, tuples may arrive out of order yet keep their original positions. This helps:

- Stream in completion order alongside indexes.
- Collect a **bounded batch** and sort by index.
- Trace by request position.
- Spot which specific query was slow/failed.

### 14.1. Re-Sorting Must Be Bounded

```java
Mono<List<IndexedResult>> ordered = completedAsReady
    .collectSortedList(
        java.util.Comparator.comparingLong(
            IndexedResult::index
        )
    );
```

Order is restored **after the entire `Flux` completes**. Tradeoffs:

- Cannot stream ordered results early.
- Retains every item in memory.
- One hanging inner blocks the entire batch.
- Errors terminating the pipeline need an explicit error policy.
- Does not protect write side-effect order.

For small bounded inputs, this is simple and exact; for long/unbounded inputs, prefer `flatMapSequential` or a bounded reorder buffer.

### 14.2. Reorder Buffer for Streaming

A stateful reorder buffer:

```text
nextExpectedIndex = 0
pending = map<index, result>

OnResult(i, value):
  pending[i] = value
  while pending contains nextExpectedIndex:
      emit pending.remove(nextExpectedIndex)
      nextExpectedIndex++

OnTimeout(i):
  emit a typed failure/timeout placeholder for i
  then release later buffered results in order
```

Making this production-safe requires bounding pending counts, handling duplicate indexes/gaps/cancellation, single-threaded state ownership or synchronization, and honoring demand/backpressure. That is why `flatMapSequential` is usually preferable to hand-rolling a reorder buffer unless the API has specialized per-item timeout/partial-release rules.

## 15. `CompletableFuture`: Concurrent Processing, Input-Order Return

Not every Java app uses Reactor. With `CompletableFuture`, output order stays intact if futures are stored in positional order:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record LookupResult(String id, String value) {}

ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    List<String> ids = List.of("A", "B", "C");
    List<CompletableFuture<LookupResult>> futures =
        new ArrayList<>();

    for (String id : ids) {
        futures.add(CompletableFuture.supplyAsync(
            () -> blockingRead(id),
            pool
        ));
    }

    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).join();

    List<LookupResult> results = futures.stream()
        .map(CompletableFuture::join)
        .toList();

    // results shares the same order as futures, hence the same order as ids.
} finally {
    pool.shutdown();
}
```

This snippet manages the executor in a **Java 17**-compatible style. In server apps, reuse a framework/lifecycle-managed executor instead of creating and closing a thread pool per HTTP request.

- Futures may **finish B, C, A**, yet `futures` was built in A, B, C order.
- `allOf().join()` waits for all, then `stream().map(join)` collects in list order.
- If one future fails, `allOf().join()` throws `CompletionException`; decide between failing the whole batch or returning per-item outcomes.
- If I/O is blocking, size the executor's threads, queue, and budget properly.
- `join()` blocks the calling thread; never call it casually on a Reactor event loop or non-blocking HTTP thread.
- Like `flatMapSequential`, an ordered result list **does not protect write commit order**.

### 15.1. Java 17: Explicit Executor Lifecycle

```java
ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    // Create futures, allOf().join(), map results as above.
} finally {
    pool.shutdown();
}
```

If shutdown requires awaiting/interrupting tasks, design shutdown and cancellation policies; `shutdown()` does not instantly kill running tasks. In server applications, use **long-lived managed executors** rather than creating a pool per HTTP request.

### 15.2. `allOf` Does Not Produce Completion Order

`CompletableFuture.allOf(...)` provides only a completion signal once all futures finish per its semantics. It **does not** return a sorted result list. Retaining `List<CompletableFuture<...>>` in input order and reading sequentially preserves output order.

## 16. Schedulers and Blocking I/O in Reactor

Changing operators does not make a blocking driver non-blocking. Notes:

- **Reactive MongoDB driver / Spring Data Reactive MongoDB** return Reactive Streams publishers; compose directly.
- **Lettuce reactive Redis** provides reactive-typed APIs with its own thread/event-loop model; never run blocking work on the event loop.
- **Cassandra async driver** returns futures/`CompletionStage`; bridge to `Mono`.
- **Neo4j reactive API** uses publishers/reactive transactions per driver version; pick the right abstraction instead of mixing reactive and blocking transactions.
- Other NoSQL SDKs may expose `CompletableFuture` or async APIs; bridge and manage cancellation/timeouts properly.

When forced to call a **blocking** function:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Product> product = Mono.fromCallable(
        () -> blockingRepository.loadProduct(productId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` hosts bounded/budgeted blocking work; it **does not** make blocking calls non-blocking at the resource level. When real reactive/async drivers exist, prefer them over wrapping thousands of blocking calls on worker threads.

### 16.1. `parallel()` Is Not an Ordering Tool

`Flux.parallel(n).runOn(Schedulers.parallel())` creates rails suited for CPU-bound transforms. When merging rails back via `sequential()`, never rely on global order as a business contract without specific operator/version/partitioning guarantees. For ordered async I/O, `flatMapSequential` or `concatMap` expresses intent far more clearly.

### 16.2. Never Use `block()` on the Event Loop

Wrong:

```java
Flux<Result> results = ids.map(id ->
    reactiveRepository.findById(id).block()
);
```

`block()` risks deadlocks/stalls, cuts throughput, and erases non-blocking benefits; on certain scheduler threads Reactor outright rejects blocking operations. Use `flatMapSequential`/`concatMap` to compose `Mono`s properly.

## 17. Backpressure, Concurrency, and Resources

**Preserving order** under concurrent execution usually requires buffering early completions. No operator turns finite memory into infinite capacity.

Example:

```java
Flux<ProductRow> rows = Flux.fromIterable(ids)
    .flatMapSequential(
        id -> lookup(id)
            .timeout(java.time.Duration.ofSeconds(2)),
        16,
        32
    );
```

The last argument is `prefetch` per the matching overload; its resource footprint depends on publisher traits and Reactor implementation. `concurrency=16` bounds concurrent inner subscriptions **within that pipeline**, not cluster-wide when 100 HTTP requests run simultaneously.

### 17.1. Sources of Buffer Growth

- Source emits too fast while downstream subscriber is slow.
- A slow head-of-line inner blocks many completed later inners.
- Each inner returns thousands of records with large prefetch.
- Calling `collectList()` materializes the whole stream.
- Retries/timeouts hold inner resources longer.
- Application code buffers outside Reactor in unbounded Lists/Maps.

### 17.2. Enforce Bounds Across Multiple Layers

| Layer | Limits to Consider | If Missing |
| --- | --- | --- |
| API | Max IDs/page size, deadline | Single request triggers millions of lookups |
| Reactor | Concurrency/prefetch, buffer bounds | Memory and scheduler overload |
| Driver | Connection pool, max in-flight requests | Throttling / pool exhaustion |
| Database | Query paging, indexes, rate limits | Latency spikes and timeouts |
| Service fleet | Global/per-tenant concurrency | 100 instances create coordinated spikes |
| Recovery | Retry attempts, backoff/jitter, DLQ | Retry storms and lost work state |

### 17.3. Backpressure Does Not Replace Business Quotas

Reactive Streams `request(n)` regulates downstream demand, yet:

- Hot producers/queues or already-created SDK futures may not pause with demand.
- Already-sent DB commands can keep running after cancellation.
- Fleet-wide throttling requires rate limiters/bulkheads elsewhere.
- Concurrency caps do not automatically ensure per-tenant fairness.

Never blindly raise `prefetch`/concurrency on low throughput without measuring connection pools, database saturation, and p99.

## 18. Error Handling: Ordering Does Not Mean Dropping Errors or Positions

Suppose a request carries `[A,B,C]`; B times out. Using:

```java
Flux.fromIterable(ids)
    .flatMapSequential(this::load, 8)
    .onErrorContinue((error, object) -> { /* ignored */ });
```

can **drop B** and skew result count/alignment. `onErrorContinue` also has tricky operator semantics and is rarely the right general way to manage I/O errors. Instead, produce a **typed outcome** per input:

```java
sealed interface LookupOutcome
    permits Found, Missing, Failed {}

record Found(String id, Product product)
    implements LookupOutcome {}

record Missing(String id)
    implements LookupOutcome {}

record Failed(String id, String errorCode)
    implements LookupOutcome {}

Mono<LookupOutcome> safeLookup(String id) {
    return reactiveRepository.findById(id)
        .<LookupOutcome>map(
            product -> new Found(id, product)
        )
        .switchIfEmpty(Mono.just(new Missing(id)))
        .timeout(java.time.Duration.ofSeconds(2))
        .onErrorResume(error ->
            Mono.just(new Failed(
                id, classifyError(error)
            ))
        );
}

Flux<LookupOutcome> outcomes = Flux.fromIterable(ids)
    .flatMapSequential(this::safeLookup, 12);
```

Benefit: every ID receives **one outcome**; response order stays intact even when lookups fail. Still, never treat every error as an acceptable `FAILED`: for authorization or misconfiguration errors, the API may need to fail the whole request. That is a business policy, not merely an operator question.

### 18.1. Timeouts and Ordering

If head-of-line A stalls, `timeout` converts A into `Failed(A,TIMEOUT)` at its deadline, letting already-completed B and C emit in order. Without a timeout, one hung publisher stalls the entire ordered stream. Pair per-item timeouts with an overall API deadline; never let 1,000 items time out sequentially for 2 seconds each.

### 18.2. Retries Alter Completion Timing

```java
Mono<Result> request = load(id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            3, java.time.Duration.ofMillis(100)
        ).maxBackoff(java.time.Duration.ofSeconds(1))
    );
```

Retries prolong an inner operation and swell `flatMapSequential`'s buffer. For read-only ops, transient retries are straightforward; for writes, **before retrying**, check idempotency, version/CAS, unknown outcomes, and external side effects.

### 18.3. Never Emit "Success" Before Database Confirmation

Returning `Mono.just(new Ack(...))` before the I/O publisher completes produces fake successes. Similarly, triggering email/Redis publish inside `doOnNext` and expecting a DB transaction to roll it back is a scope error. Maintain explicit ACK milestones: **accepted, persisted, committed, replicated, projection-visible** are distinct stages.

## 19. Cancellation: Stopping a Subscription Is Not a System-Wide Rollback

A client closes the HTTP connection while lookups/writes are in flight. The reactive framework cancels the subscription, yet:

- Database commands **already sent** may still execute/commit per driver and server.
- Canceling a `Mono` does not undo a write.
- `CompletableFuture.cancel(true)` does not guarantee remote cancellation.
- If a queue message was ACKed before DB commit, cancellation can lose the event.
- If the DB committed while the message remained unACKed, redelivery can cause duplicate work.

For **read-only batches**, cancellation saves resources when drivers support it. For **commands with business effects**, workflows need operation IDs, durable state, and reconciliation; never rely on the client staying connected to finish mandatory writes.

### 19.1. What Does Cancellation Do to Ordered Buffers?

`flatMapSequential` may already hold B/C results in its buffer when A cancels. If the entire subscription cancels, B/C never emit downstream. That matches reactive semantics, yet if B/C involved committed writes, missing downstream ACKs **do not** mean those writes never happened.

## 20. Transaction Scope and Ordering Across NoSQL Stores

| Context | Order to Protect | Better Design |
| --- | --- | --- |
| Read 20 independent MongoDB docs | Output order matching requested IDs | `flatMapSequential` or indexed batch mapping |
| Update same MongoDB doc by version | No backward state overwrites | Conditional update/CAS, serialize per ID |
| Refresh many independent Redis keys | Global order usually unneeded | Bounded `flatMap`, stable keys |
| Redis commands on one key | Command semantics, atomicity/ordering | Lua/transactions/version gates as needed |
| Cassandra writes on same partition | Business version and ordering | Query model, conditional writes where needed, consistency policy |
| Neo4j create/delete related edges | Transaction/cardinality invariants | Neo4j write transactions, locks/versions per aggregate |
| CDC updating search/vector projection | Event order per document ID | Key partitioning + `sourceVersion`/conditional index writes |
| Return HTTP batch of N outcomes | One outcome per input | `flatMapSequential` + typed outcomes |
| Emit SSE as each task finishes | Fast visibility, ID-tagged results | `flatMap` + correlation/sequence |
| Write MongoDB then Redis | No cross-store atomicity | Outbox/eventual consistency and idempotent consumers |

**No Reactive Streams operator turns multiple database writes into a distributed ACID transaction.** When updating MongoDB then Redis, or MongoDB and Neo4j, define sources of truth and outbox/reconciliation. `concatMap` serializes only the publishers your app runs; it grants no global rollback.

### 20.1. Reactive Transactions Depend on Context

In Spring Reactive Transaction Management, transaction context binds to Reactor context/subscriptions per framework/driver. Creating a manual `subscribe()` or calling a separate imperative client/session can **escape the transaction boundary** developers thought covered it. Verify actual transactional support of each reactive driver (Mongo, Neo4j, Redis…) and use `TransactionalOperator`/supported APIs within proper scope; never assume `@Transactional` covers every reactive source and store.

### 20.2. ACK Order Does Not Mean Read-Your-Writes on Replicas

Even when `concatMap` waits for write A to finish before reading B, a read routed to a replica or eventually consistent index may miss write A per database semantics. Configure read concerns, consistency levels, bookmarks/causal sessions, or read from the authoritative source. **Emission order ≠ visibility order.**

## 21. Designing Batch Responses: One Position, One Status

An API receives:

```json
{
  "ids": ["p-100", "p-101", "p-102"]
}
```

Recommended contract:

```json
{
  "results": [
    {"requestIndex": 0, "id": "p-100", "status": "FOUND", "name": "A"},
    {"requestIndex": 1, "id": "p-101", "status": "NOT_FOUND"},
    {"requestIndex": 2, "id": "p-102", "status": "TIMEOUT"}
  ]
}
```

Key rules:

1. Preserve **input order** if the contract promises an ordered batch.
2. Include `requestIndex` on every element to verify alignment and handle duplicate IDs.
3. Missing items get a `NOT_FOUND` placeholder; never omit them silently.
4. Timed-out/failed items get dedicated statuses; never convert them to `NOT_FOUND`.
5. If the API supports only all-or-nothing, fail the batch explicitly rather than disguising partial failures.
6. Never return cross-tenant documents if filtering/authorization fails.
7. Enforce `maxBatchSize` and an overall timeout; never hang an HTTP response indefinitely for one item.

### 21.1. Never Correlate by Result Index After Using `flatMap`

Wrong:

```java
List<Result> result = flatMapped.collectList().block();
for (int i = 0; i < ids.size(); i++) {
    render(ids.get(i), result.get(i));  // Can mismatch.
}
```

Because `flatMap` emits in completion order, `result.get(i)` may not correspond to `ids.get(i)`. Use `flatMapSequential` or tag `requestIndex` before parallelizing and perform a bounded sort.

## 22. Performance: Throughput, Head-of-Line Blocking, and Tail Latency

Consider three lookups A=400ms, B=10ms, C=10ms:

| Strategy | Concurrent I/O | Emit Order | When Does Client See B? |
| --- | --- | --- | --- |
| `flatMap` | Yes | B,C,A | ~10 ms |
| `flatMapSequential` | Yes | A,B,C | After A, ~400 ms |
| `concatMap` | No | A,B,C | After A then B, ~410 ms |
| futures + `allOf` | Yes | A,B,C on assembly | After all, ~400 ms |

Figures are illustrative, excluding queueing, network, scheduler/serialization, and database latency. Design choices:

- **Mandatory output order:** accept head-of-line delay or use a batch API awaiting completion.
- **Early visibility matters:** emit in completion order carrying keys/indexes.
- **Mandatory write order:** serialize per aggregate or use versioned/conditional writes, even if single-key throughput drops.
- **Strict tail-latency SLOs:** enforce per-item timeouts, max concurrency, bulkheads, and isolate hot keys from other tenants.

### 22.1. Why Can Raising Concurrency Make Latency Worse?

If the driver pool has 20 connections while each HTTP request runs `flatMapSequential(...,100)` across 50 concurrent requests, 5,000 inner publishers contend for resources. You get:

- Queue waits and timeouts.
- DB throttling and replica lag.
- Large pending head-of-line buffers.
- Memory/GC pressure.
- Synchronized retry storms.
- Poor tenant fairness.

Choose concurrency by **pool capacity, partition hotness, query size, memory, and real workload**, not CPU core count alone.

## 23. Observing Ordering and Tracing

A per-item trace should capture:

```text
requestId
requestIndex / sourceSequence
aggregateIdHash / tenantScope
operationId / eventId
subscribedAt
startedAt
dbAckAt
completedAt
emittedAt
attemptCount
outcome
database/partition
expectedVersion / observedVersion
```

This distinguishes:

- `completedAt(B) < completedAt(A)` while `emittedAt(A) < emittedAt(B)`: **ordered emission buffering**.
- `dbAckAt(V9) < dbAckAt(V8)`: **write ordering risk**, inspect final state/version.
- `requestIndex` vs `sourceSequence`: which order did the source emit?
- Did retries delay an inner or did driver pool contention stall it?
- Is one group hot and monopolizing resources?

Metrics to monitor:

| Metric | Meaning |
| --- | --- |
| `reactive_inflight_inner` | Active inner publishers |
| `reactive_ordered_buffer_items` | Finished results awaiting emission, if instrumented |
| `reactive_lookup_latency_p95_p99` | I/O latency |
| `reactive_emit_lag_p95_p99` | Delta from completion → emission |
| `reactive_batch_total_latency` | End-to-end duration |
| `reactive_timeout_total` | Item/batch timeouts |
| `reactive_retry_total` | Retries by error type |
| `reactive_cancel_total` | Client/downstream cancellations |
| `aggregate_stale_version_skipped` | Stale events rejected by version guard |
| `aggregate_out_of_order_detected` | Unexpected sequence transitions detected |
| `db_pool_wait_p95` | Connection wait time |
| `per_key_queue_depth` | Backlog for hot keys |

These are **suggested application metric names**, not all built into Reactor. Avoid high-cardinality raw `userId`/`tenantId` metric labels or logging sensitive data.

## 24. Deterministic Testing with `StepVerifier`

Verify ordering without waiting on real clocks using `reactor-test`.

### 24.1. Virtual Time for Delayed Publishers

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.time.Duration;

class OrderTests {
    record Job(String id, long delayMs) {}

    static Mono<String> work(Job j) {
        return Mono.delay(Duration.ofMillis(j.delayMs()))
            .map(ignore -> j.id());
    }

    static Flux<Job> jobs() {
        return Flux.just(
            new Job("A", 200),
            new Job("B", 20),
            new Job("C", 70)
        );
    }

    @Test
    void flatMapEmitsByCompletion() {
        StepVerifier.withVirtualTime(
            () -> jobs().flatMap(OrderTests::work, 3)
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("B", "C", "A")
        .verifyComplete();
    }

    @Test
    void flatMapSequentialPreservesInputOrder() {
        StepVerifier.withVirtualTime(
            () -> jobs().flatMapSequential(
                OrderTests::work, 3
            )
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("A", "B", "C")
        .verifyComplete();
    }

    @Test
    void concatMapSubscribesSerially() {
        StepVerifier.withVirtualTime(
            () -> jobs().concatMap(OrderTests::work)
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("A", "B", "C")
        .verifyComplete();
    }
}
```

`StepVerifier.withVirtualTime` requires creating the publisher **inside the `Supplier`** so timers bind to the virtual scheduler. Assertions verify expected order when timers expire; do not treat this as a guarantee that real network I/O finishes in exact B, C, A order on every run.

### 24.2. Testing Concurrent Results with Controllable Publishers

Another technique creates three `Sinks.One` instances, explicitly completes them in B, C, A order, and verifies `flatMapSequential` still emits A, B, C. This decouples completion order from OS scheduling, useful for testing mappers and cancellation.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.One<String> a = Sinks.one();
Sinks.One<String> b = Sinks.one();
Sinks.One<String> c = Sinks.one();

Flux<String> ordered = Flux.just(
    a.asMono(), b.asMono(), c.asMono()
).flatMapSequential(mono -> mono, 3);

StepVerifier.create(ordered)
    .then(() -> b.tryEmitValue("B"))
    .then(() -> c.tryEmitValue("C"))
    .then(() -> a.tryEmitValue("A"))
    .expectNext("A", "B", "C")
    .verifyComplete();
```

This test proves only **emission order**, not transaction commit order. Testing writes requires real integration tests with competing workers and version assertions.

## 25. Integration Tests: NoSQL, Failures, and Contention

| Case | Setup | What Must Be Proven |
| --- | --- | --- |
| Three async reads | A slow, B/C fast | `flatMapSequential` keeps input order |
| `flatMap` independent reads | Reversed completion order | Results carry correlation keys; client never mismatches |
| `Mono.empty` | Missing ID | `NOT_FOUND` placeholder present per contract |
| One lookup timeout | B hangs | A/B/C stay aligned; B reports `TIMEOUT` |
| One lookup error | Transient DB failure | Batch-fail policy or explicit per-item outcome works |
| Client cancel | Cancel subscription | Never claim unverified data/writes rolled back |
| High concurrency | Many requests, finite pool | Meets SLOs without unbounded memory |
| Unsorted read | Unsorted Mongo/Neo4j query | Never claim upstream has business order |
| Sorted read | Sort + unique tie-breaker | Source order sound before Reactor preserves it |
| Same-key writes via `flatMap` | V7/V8/V9 sent concurrently | Demonstrates out-of-order commit risk |
| Same-key writes via `concatMap` | Increasing source seq | Sequential subscription/ACK within one consumer |
| Competing writer bypasses consumer | Two JVMs write same ID | Version guard stops stale overwrite |
| `groupBy` per key | A1,A2,B1,B2,A3 | A1→A2→A3, B1→B2; A/B may interleave |
| `groupBy` many keys | High group count, low concurrency | Detection/backpressure prevents hangs/overload |
| Out-of-order event source | Seq 13 arrives before seq 12 | Never assume `concatMap` fixes source order |
| Duplicate event | Event V8 delivered twice | Idempotency policy handles safely |
| Timeout after commit | Lost ACK | No blind write retry; outcome reconciliation works |
| Cassandra conditional write | Two competing version updates | Conflict classified; no backward overwrite |
| Neo4j relationship update | Aggregate with multiple edges | Proper transaction/invariants, not just emission order |
| Cross-store write | Mongo commits, Redis fails | Outbox/retry consumer; no shared atomicity claimed |
| Response with duplicate IDs | `[A,B,A]` | Returns all three positions with indexes |
| Sort after `flatMap` | Bounded batch | Restores index order with measured buffer cost |
| Long-lived stream | Never completes | Never uses unbounded `collectSortedList` |
| Reactive transaction context | Nested `subscribe` inside tx | Test catches work escaping tx scope |

### 25.1. Testing Concurrent Writes on the Same Aggregate

```text
Given:
  Account account-17 version=40
  Events V41, V42, V43 describe exact snapshots
When:
  Two workers receive events in different orders
  Delay/throttling makes V43 finish before V42
Then:
  Final stored version is at least 43 if V43 succeeded
  Late V42 is skipped/conflicted per policy
  No duplicate event repeats side effects
  Stale-event logs/metrics are emitted
```

This test must run against a **real database**/integration environment, because a Reactor unit test cannot verify server-side atomicity or locking.

### 25.2. Testing Source Order Lost Before the Pipeline

```text
Given:
  Source emits events [V43, V41, V42]
When:
  .concatMap(write)
Then:
  Operator still subscribes in [V43, V41, V42] order
  Database stays safe only with version gates/ordering policies
```

This forces learners to separate **source order** from **semantic version order**.

## 26. Common Mistakes

1. **Using `flatMap` and promising results always align with input positions.** Completion order can differ.
2. **Swapping `flatMap` for `flatMapSequential` and assuming writes commit in order.** Only emission order is preserved.
3. **Using `concatMap` for all independent reads.** Unnecessarily lowers throughput and inflates latency.
4. **Thinking `parallel()` is the easiest way to keep order.** Rails do not replace sequence contracts.
5. **Omitting sorts in source NoSQL queries.** Reactor does not know what business order you wanted.
6. **Inferring order from natural IDs or display names.** Use sequence/sort keys.
7. **Dropping empty results.** Batch responses shift out of alignment.
8. **Using `onErrorContinue` to swallow errors.** Silently drops items.
9. **Calling `subscribe()` inside `map`.** Creates unmanaged fire-and-forget work.
10. **Calling `block()` on the event loop.** Breaks reactive execution and risks deadlocks.
11. **Omitting timeouts on head-of-line inners.** Stalls the entire ordered stream.
12. **Raising concurrency unboundedly.** Saturates pools, memory, and triggers DB throttling.
13. **Using `collectList()`/`sort()` on infinite streams.** Never finishes or causes OOM.
14. **Omitting correlation keys/indexes.** Impossible to debug requests with duplicate IDs.
15. **Using `groupBy` across millions of keys without resource planning.** Causes stalls/leaks/backpressure bugs.
16. **Treating single-JVM `groupBy` as cross-instance safety.** Other writers still race.
17. **Assuming `concatMap` repairs a source emitting seq 13 before 12.** It preserves arrival order.
18. **Reading version with `GET` then running unconditional `UPDATE`.** Races overwrite newer state.
19. **Treating sorted ACKs as a transaction.** Side effects already ran independently.
20. **Retrying non-idempotent writes.** Causes duplicates or overwrites after timeouts.
21. **Equating cancel with rollback.** Server may already have committed.
22. **Equating write ACK with all replicas/search projections being visible.** Consistency boundaries differ.
23. **Sharding one aggregate's events across multiple partitions without a sequencer.** Loses order and complicates recovery.
24. **Calling `allOf` assuming future results auto-sort.** Retain positional lists.
25. **Testing only the happy path.** Races, timeouts, and cancellations expose ordering bugs.
26. **Mixing reactive and imperative transactions assuming a shared scope.** Framework/driver contexts may diverge.

## 27. Practical Exercises

**Context:** A Java service stores `Product` in MongoDB, caches in Redis, writes a Cassandra activity feed, and maintains product-group relationships in Neo4j. The API takes a list of 50 product IDs, while a consumer processes `Product` mutation events. Requirements: the API preserves result order; the consumer never overwrites newer product versions when late events arrive.

### Exercise A — Compare Three Operators

Given:

```text
Input: A (200ms), B (20ms), C (70ms)
```

Predict order and timing for:

- `flatMap(work, 3)`.
- `flatMapSequential(work, 3)`.
- `concatMap(work)`.

Explain which operators subscribe concurrently, which makes A block B, and why you must **not** use `flatMapSequential` to guard three dependent writes.

### Exercise B — Ordered Batch Read API

Implement:

```java
Mono<List<ProductLookupOutcome>> findInRequestOrder(
    List<String> productIds, AuthenticatedPrincipal principal
);
```

Requirements:

1. Cap batch size at 100.
2. Use the reactive repository without `block()`.
3. Allow at most 16 in-flight lookups per batch.
4. Return **strictly one outcome per input ID**, including `NOT_FOUND`/timeout.
5. Never return another tenant's `Product`; enforce tenant/authorization checks.
6. Preserve duplicate IDs in position; do not call `distinct()`.
7. Test with virtual time and controllable publishers.

### Exercise C — Same-Key Writes and Version Guards

Consumer receives events:

```text
Product SKU-7: V8, V9, V10
Product SKU-8: V3, V4
```

Design processing per Product ID:

- Run both products concurrently while preserving order per product.
- If V9 arrives after V10 due to retry/rebalance, never overwrite V10.
- Use MongoDB conditional version updates or the store's equivalent guard.
- Distinguish duplicate events, stale versions, and data conflicts.
- Protect against consumers A and B running on two separate JVM instances.

### Exercise D — Reactor vs `CompletableFuture`

For the same 10 HTTP/DB lookups, write two versions:

- Reactor `flatMapSequential` with concurrency 4.
- `CompletableFuture.supplyAsync` using a 4-thread pool and a positional list of futures.

Compare throughput, memory, thread blocking, single-task failure, cancellation, and response timing. Explain why `CompletableFuture.allOf(...).join()` on the event loop does not fit WebFlux.

### Exercise E — Streaming Results in Completion Order

Design an SSE feed so clients display whichever result finishes first. Each event must carry `requestIndex`, `requestedId`, status, and correlation ID. Explain why this reduces perceived latency yet forbids clients from correlating by arrival position.

### Exercise F — Concurrency/Load Test

Run 100 requests, each reading 50 IDs, where 1% of IDs take 2 seconds. Compare:

```text
flatMap      concurrency=8
flatMapSeq   concurrency=8
concatMap
flatMapSeq   concurrency=32
```

Measure p50/p95/p99, in-flight count, buffers, driver pool waits, timeouts, memory, and queries/s. Explain why `concurrency=32` can perform worse than `8` against a throttling DB.

### Exercise G — Fault Injection and Recovery

Simulate:

1. MongoDB update V8 committed yet response lost.
2. Consumer retries V8 after V9 already committed.
3. Java client cancels batch mid-way.
4. Redis projection update arrives late.
5. An event is missing its sequence number.

Propose operation ledgers, version gates, outboxes, reconciliation, queue ACK rules, and metrics to avoid reporting false states.

**Grading bar:** submissions must name **which ordering is protected**, use Reactor operators accurately, avoid dropping items on async empty/error lookups, never confuse ordered responses with write ordering, and include concurrent write/idempotency tests on a real database.

## 28. Pre-Production Checklist for Ordered Concurrent Processing

- [ ] Defined input order, semantic version order, output order, and commit order, identifying invariants.
- [ ] Upstream source has explicit order (sort/sequence/partition), never relying on "natural" order.
- [ ] `flatMap` used only when out-of-order emission is allowed or correlation keys exist.
- [ ] `flatMapSequential` used for concurrent reads + ordered output, never confused with serial writes.
- [ ] `concatMap` or per-key serialization used where operations depend sequentially.
- [ ] If using `groupBy`, key cardinality and concurrency are bounded, avoiding stranded unconsumed groups.
- [ ] Partitioning / single-owner / version-guard strategy exists across multiple JVM instances.
- [ ] Every output carries `requestIndex`/ID if clients could misalign items.
- [ ] Missing/failed items produce typed outcomes rather than silent drops shifting indexes.
- [ ] No nested `subscribe()` in services; no `block()` on event loops.
- [ ] Reactive drivers and transaction managers use proper resources/contexts.
- [ ] Writes enforce per-aggregate versions/CAS/idempotency under races or retries.
- [ ] Never citing sorted ACKs as proof database commits ran in order.
- [ ] Never treating client timeout/cancel as rollback; unknown-outcome reconciliation exists.
- [ ] Retry budgets, backoff+jitter, error classification, and cancellation policies are defined.
- [ ] Per-item + overall timeouts, max batch sizes, and memory/buffer bounds are enforced.
- [ ] Concurrency/prefetch caps align with driver pools and DB throughput.
- [ ] Never calling `collectSortedList`/`collectList` on unbounded streams.
- [ ] NoSQL queries include sorts/tie-breakers whenever the API promises stable ordering.
- [ ] Read-your-writes/replica consistency configured per store, not inferred from operators.
- [ ] Output ordering kept distinct from multi-store transactions and CDC projection visibility.
- [ ] Tests use `StepVerifier` virtual time and controlled completions instead of flaky sleeps.
- [ ] Integration tests cover 2 writers, stale events, duplicates, post-commit timeouts, and failovers.
- [ ] Measure p95/p99 I/O, emit lag, head-of-line delay, queue depth, pool wait, and memory.
- [ ] Never sacrifice tenant/ACL checks for speed or log sensitive data.
- [ ] When throughput/latency conflicts with global ordering, product/API contracts document the tradeoff.

**Completion criteria:** Answering "I run 20 NoSQL queries concurrently yet want results in order" requires stating **(1)** what upstream order means, **(2)** choosing `flatMapSequential`, `concatMap`, or `flatMap` and why, **(3)** handling slow, failed, or missing elements without shifting positions, **(4)** why ordered results do not prove ordered write commits, and **(5)** which per-key serialization, version/CAS, idempotency, and tests protect invariants across multiple Java instances and NoSQL stores. Mastering these five points enables Java applications to process asynchronously with high efficiency **without trading correctness for completion speed**.
