# Representing Insert, Update, and Delete Data

## 1. Why Does Incremental Computation Need Change Representation?

In **DATAFLOW_PROGRAMMING**, data passes through a graph of tasks and produces intermediate or final results. If a source only appends data, some computations can continue from existing results. However, real-world data is also updated and deleted: customers change addresses, orders change status, transactions are canceled, or records are corrected after reconciliation.

If every change forced the system to re-read all data and recompute every result, costs would grow with total dataset size rather than with the data that actually changed. **Incremental computation** solves this by representing changes as deltas and updating only the affected state and results.

For example, consider an orders table with three records. Initial total revenue is 1,500,000 VND. One order increases in value from 500,000 to 650,000 VND. The system can update the total by subtracting 500,000 and adding 650,000 instead of scanning the entire table again.

The three fundamental data operations are:

- **Insert:** add a new record to the dataset.
- **Update:** modify the value of an existing record.
- **Delete:** remove a record from the current dataset.

In the signed-delta model, insertion is typically represented by weight +1 and deletion by -1; an update is represented by a negative delta for the old value and a positive delta for the new value.

```mermaid
flowchart LR
    S["Current snapshot"] --> D["Apply delta"]
    C["Insert / Update / Delete"] --> D
    D --> N["New snapshot"]
    N --> A["Update aggregate / join"]
    A --> O["Incremental result"]
```

This lesson belongs to the **Incremental Computation** chapter of the **DATAFLOW_PROGRAMMING** module. After this lesson, you can:

- Represent inserts, updates, and deletes using change events or signed deltas.
- Distinguish snapshots, change logs, and current state.
- Compute updates for count, sum, group-by, and joins without scanning all data.
- Handle updates by retracting the old value and inserting the new value.
- Use versions, event IDs, tombstones, and transaction boundaries to control replay, duplicates, and ordering.
- Implement an incremental state maintainer in Java.

## 2. Snapshots and Change Logs

A **snapshot** describes the state of data at a point in time. For example, an orders table currently has rows O-1, O-2, and O-3 along with each row's current value.

A **change log** describes changes occurring over time. A log may record INSERT O-4, UPDATE O-2, or DELETE O-1. Applying valid changes sequentially onto an initial snapshot yields the new snapshot.

| Concept | Content | Question answered |
|---|---|---|
| Snapshot | Existing records | What is the current data? |
| Change event | A single operation or change | What just changed? |
| Change log | Ordered sequence of changes | Which changes occurred? |
| Delta batch | Set of changes in one epoch/transaction | What must be updated in this computation? |
| Materialized result | Result maintained from source data | What is the current result after changes? |

Snapshots are suitable for initializing or restoring state. Change logs are suitable for continuous updates. Systems often combine both: load a consistent snapshot at a log position, then continue reading changes newer than that position.

### 2.1. A Delta Is a Change, Not Necessarily the Full Record

A delta only needs to carry enough information for an operator to update its state. For a sum, the delta may only need the difference. For a join, the operator may need the key and fields involved in the join condition. For a record needing auditing, the system may need both the before-image and after-image.

For example, if an order amount changes from 500,000 to 650,000:

| Representation | Content |
|---|---|
| Before/after | before=500000, after=650000 |
| Signed delta | (500000, -1) and (650000, +1) |
| Numeric difference | +150000 |

Numeric difference suffices for summing, but not for updating every other structure. If the record participates in a status-based join or grouping by region, the operator needs both old and new values to remove it from the old group and add it to the new group.

## 3. Signed Delta Representation

A common model views data as a **multiset (bag)**: each tuple can appear multiple times. A delta is a set of `(tuple, weight)` pairs, where positive weight indicates adding multiplicity and negative weight indicates retracting multiplicity.

Notation:

- S: current multiset.
- ΔS: delta to apply.
- ⊎: multiset addition.

New state:

\[
S'=S\uplus\Delta S
\]

For example:

| Delta | Meaning |
|---|---|
| (Order(O-1, 500000), +1) | Insert one order record |
| (Order(O-1, 500000), -1) | Retract one record with that value |
| (Order(O-1, 650000), +1) | Insert the new version of the order |

### 3.1. An Update Is Retracting Old and Inserting New

Suppose the current relation contains:

```text
Order(O-1, amount=500000, region=North)
```

After updating:

```text
Order(O-1, amount=650000, region=South)
```

The equivalent delta is:

```text
- Order(O-1, 500000, North)
+ Order(O-1, 650000, South)
```

The old element is retracted from all dependent calculations; the new element is inserted. The same delta mechanism can handle insert, update, and delete uniformly:

| Operation | Delta |
|---|---|
| Insert x | +x |
| Delete x | -x |
| Update x to y | -x, +y |

### 3.2. Weights and Multiplicity

If a tuple appears twice in a multiset, its multiplicity is 2. A delta of -1 reduces multiplicity to 1; a delta of -2 removes both occurrences. In a relation with set semantics, multiplicity is typically only 0 or 1. In SQL and many data-processing systems, bag semantics matter because duplicate records can be valid.

After applying a delta, multiplicity must not become negative if the model disallows negative data. A negative delta exceeding existing records usually indicates an ordering bug, replay issue, duplicate, or missing initial snapshot.

### 3.3. Deltas with Timestamps or Epochs

In distributed systems, changes can be tagged with logical timestamps, epochs, or transaction IDs. Logical time identifies which update round a delta belongs to and ensures operators process changes under consistent rules.

Do not equate event-time timestamps with commit order. An event with an older event time can still be committed later. If the goal is maintaining database state, commit sequence/LSN or per-key version is usually more meaningful for determining application order.

## 4. Representing Insert, Update, and Delete at the Application Layer

At API or CDC boundaries, changes are commonly represented by operation type along with key and related data.

A change event may contain:

| Field | Role |
|---|---|
| eventId | Unique identifier recognizing this change emission |
| entityKey | Key of the modified record |
| operation | INSERT, UPDATE, or DELETE |
| before | Old value image, if supplied by the source |
| after | New value image, if present |
| version / sequence | Change order per record or partition |
| transactionId | Groups changes belonging to the same transaction |
| commitPosition | Log position/LSN/offset of the change |
| eventTime | Business occurrence time, if supplied by the source |

Not every source provides all fields. For example, a CDC connector may emit before-images for updates/deletes; a webhook API might emit only after-images. When only the after-image is present, a consumer maintaining aggregates must read the old value from current state before replacing it.

### 4.1. Insert

Insert adds a new key. For tables with unique keys, inserting an already-existing key is usually a conflict or must be defined as an upsert. Never silently treat every duplicate-key insert as an update unless the source explicitly commits to those semantics.

### 4.2. Update

Update replaces the current value of a key. With signed deltas, the operator must retract the old contribution before adding the new one. If only an after-image is provided, the stateful operator must store the old value to compute the retracted part.

### 4.3. Delete

Delete removes a key from the current snapshot. With signed deltas, it retracts the existing record. In a change log, a delete event usually still needs the key and version even when the old payload is absent.

### 4.4. Soft Delete and Physical Delete

Soft delete retains the record but marks `deleted=true` or an equivalent status. Physical delete removes the record from the snapshot. In either case, downstream semantics must be clear: does a deleted record still participate in aggregates, joins, or current queries?

Soft delete helps with auditing and recovery, but operators must filter by the deletion flag when building business views. Otherwise, records marked deleted will still be counted in totals.

## 5. Tombstones: Recording Deletions

In logs or key-value systems with replication/compaction, a delete operation can be represented by a **tombstone**. A tombstone is a marker indicating that a key was deleted at a specific version or log position.

Tombstones matter when data is replicated asynchronously. If a key is simply removed from local memory without emitting a delete marker, a lagging replica might re-send an older version and resurrect the record.

```mermaid
sequenceDiagram
    participant A as Replica A
    participant L as Change log
    participant B as Replica B
    A->>L: Upsert key K, version 4
    L-->>B: Upsert K, version 4
    A->>L: Tombstone K, version 5
    L-->>B: Tombstone K, version 5
    B->>B: Remove value, retain delete version
    L-->>B: Delayed upsert K, version 4
    B->>B: Ignore stale version 4
```

### 5.1. Retaining the Version of a Deleted Key

If both the value and the version are deleted, the consumer cannot tell whether a late-arriving older upsert is stale. Therefore, state can keep the tombstone along with the highest observed version. When receiving a change whose version is less than or equal to the current version, the consumer ignores it per source versioning rules.

Tombstones do not need to be retained forever. They can be cleaned up after every replica/consumer has passed a safe log position or after a retention period proven long enough. Cleaning up too early can cause deleted data to come back to life when a replica recovers late.

### 5.2. Delete Is Not a Null Value

Null can mean many things: an omitted field, a genuinely empty field value, unknown, or a deleted record. Using null to represent deletion often causes ambiguity. Use an explicit operation type or tombstone.

## 6. Applying Deltas to Simple Computations

The benefit of deltas is updating results from changes alone. If `f` is a computation over a dataset, we find an output delta `δf` such that:

\[
f(S\uplus\Delta S)=f(S)\oplus\delta f(S,\Delta S)
\]

The combination operator `⊕` depends on the output type: for multiset outputs, it may be multiset addition; for numeric aggregates, it is addition/subtraction. The output delta may depend on both the current state `S` and `ΔS`.

### 6.1. Count

If each record has weight `w`, count changes by the sum of weights:

\[
count'=count+\sum_i w_i
\]

Inserting one record increments count by 1; deleting decrements count by 1. An update retracts one record and inserts one record, so total count may stay unchanged even if groups or other attributes change.

### 6.2. Sum

With numeric value `x` and weight `w`:

\[
sum'=sum+\sum_i w_i x_i
\]

For example, current total revenue is 1,500,000 VND. A 500,000 VND order changes to 650,000 VND:

\[
sum'=1.500.000-500.000+650.000=1.650.000
\]

### 6.3. Group-By

For group key `g`, maintain separate aggregates per group:

\[
count_g'=count_g+\sum_{i:key_i=g}w_i
\]

When a record moves from North to South, decrement North's aggregate and increment South's aggregate. Adding to the new group without retracting from the old group causes double-counting.

### 6.4. Average

Do not maintain average by directly adding new averages. Maintain sum and count:

\[
avg'=\frac{sum'}{count'}
\]

When `count` equals 0, average is undefined under normal division; the operator must represent an empty state or `Optional`.

### 6.5. Min and Max

Min/max cannot always be updated with a simple additive delta. If the smallest value is deleted, knowing only the old min and the deleted value is insufficient to find the new min. The operator needs an auxiliary structure such as an ordered multiset, a heap with lazy deletion, an index, or must rescan the relevant group.

This is a key distinction: some aggregates can be maintained with small state and invertible operations; others must retain additional information about candidate values.

## 7. Deltas Passing Through Transformations

Operators in the graph must propagate changes according to the computation's semantics.

### 7.1. Map

If an operator maps each record `x` to `f(x)`, weighted deltas transform as:

\[
(x,w)\mapsto(f(x),w)
\]

Weight remains unchanged; the tuple value is transformed.

### 7.2. Filter

Given predicate `P`, deltas pass through only if the value satisfies the condition. If a record updates from non-matching to matching, the output delta is an insert. If it updates from matching to non-matching, the output delta is a delete. If both match, the operator retracts the old record and inserts the new record.

| Before | After | Output delta |
|---|---|---|
| Does not match | Does not match | None |
| Does not match | Matches | +new |
| Matches | Does not match | -old |
| Matches | Matches | -old, +new |

### 7.3. Projection

Projection retains only a subset of fields. When an update modifies an unprojected field, an output delta may not need to be emitted if the projected value did not change. If the key or a projected field changes, retract the old tuple and insert the new tuple.

### 7.4. Join

Incremental joins are more complex because changes on one side can produce or remove many output pairs. Given two relations `R` and `S`, with changes `ΔR` and `ΔS` in the same epoch, the delta join under bag semantics can be written as:

\[
\Delta(R\Join S)=
(\Delta R\Join S)
\uplus(R\Join\Delta S)
\uplus(\Delta R\Join\Delta S)
\]

The final term accounts for pairs created by simultaneous changes on both sides. When changes are processed sequentially, the runtime can use the state updated by the prior step and express the equivalent in that sequence.

For example, `Orders` joined with `Customers` on `customerId`. If a customer's address changes, output rows containing the old address must be retracted and output rows with the new address must be inserted. If a customer is deleted, join results depending on that customer must also be retracted.

## 8. Propagating Retractions Through the Graph

A negative change does not stop at the first operator. It must propagate through every affected downstream computation. This is commonly called a **retraction** or negative update.

```mermaid
flowchart LR
    S["Orders"] --> J["Join Customers"]
    C["Customers"] --> J
    J --> G["Group by region"]
    G --> A["Revenue by region"]
```

If an order moves from North to South:

1. Join retracts the result row tagged with North.
2. Join inserts the result row tagged with South.
3. Group-by decrements North's sum/count.
4. Group-by increments South's sum/count.
5. Materialized aggregate emits the corresponding deltas to the sink.

If an operator supports only inserts and not retractions, downstream results can accumulate stale data. When designing the graph, identify which operators support negative weights, which must keep extra state, and where recomputation is needed.

### 8.1. Retractions and Corrections

In some systems, emitted results are not mutated in place. Instead, the system emits a versioned correction event or emits a retract-old / add-new pair. Sinks must understand these semantics so they do not display both versions as two independent results.

## 9. Change Data Capture (CDC)

**Change Data Capture** captures database changes and turns them into a stream. A CDC event typically contains the operation, key, before/after images, and metadata about the transaction or log position.

| Operation | Before image | After image | Interpretation |
|---|---|---|---|
| Insert | Absent | New record | Add record |
| Update | Old value | New value | Retract old, add new |
| Delete | Old record (if source provides) | Absent | Retract record |

Not every connector emits full before-images. Without a before-image, the consumer must store per-key state or query the source for the old value before applying updates/deletes. The cost and consistency of that lookup must be accounted for.

### 9.1. Transaction Boundaries

A single transaction can update multiple tables. If downstream processes each row change immediately upon arrival without respecting transaction boundaries, it may temporarily observe an inconsistent state. For example, a funds transfer transaction updates two account balances; receiving only one side does not represent a completed transfer.

If business logic requires atomicity, the CDC consumer must recognize transaction IDs, commit markers, or equivalent mechanisms to apply groups of changes along exact boundaries. Some connectors emit only row events with metadata; transaction semantics must be verified against the specific connector.

### 9.2. Log Position and Ordering

LSN, binlog position, or offset determines commit order in the log. Per-key sequence detects late-arriving old updates. Event time describes business occurrence time and does not replace commit position when reconstructing database state.

## 10. Idempotency, Duplicates, and Out-of-Order Changes

In distributed systems, a change event can be redelivered after a timeout or restart. Applying the same delta twice can double-add totals or over-delete. Therefore, idempotency is required.

Common mechanisms:

- Unique `eventId` to recognize already-processed events;
- Increasing `version`/`sequence` per key to ignore older changes;
- `transactionId` and commit position for controlled replay;
- Checkpoints combined with offsets to restore consistent state;
- Dedup store with retention covering the maximum replay window.

### 10.1. Per-Key Versioning

Suppose key `O-1` is at version 5. A late-arriving version 4 event must be ignored. If the key was deleted at version 6, a delayed version 5 upsert must also be ignored. Hence, state for a deleted key may need to keep a tombstone/version 6.

Do not compare versions across different keys if versions are scoped per key. Across multiple partitions, offsets from one partition do not inherently establish a global order with offsets from another partition.

### 10.2. Exactly-Once and Idempotent Apply

Exactly-once is an end-to-end guarantee requiring coordination across source, checkpoint/state, and sink. Deduplicating by event ID alone does not prevent duplicate sink writes if side effects occurred before the checkpoint committed. A common design is an idempotent sink keyed by entity key and version, or a transaction encompassing both state and output.

Without an end-to-end transaction, design for safe replay: applying the same event multiple times produces no further state change after the first time, or already-processed events can be detected and dropped.

## 11. Java 17: Maintaining Order Total with Upserts and Deletes

The following example maintains an order snapshot by key and total amount in cents. Each change carries an event ID and per-order version. Updates subtract the old value then add the new value; deletes subtract the current value and retain a tombstone version to ignore stale late upserts.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalOrderTotal {
    enum Operation { UPSERT, DELETE }

    record Change(
            String eventId,
            String orderId,
            long version,
            Operation operation,
            long amountCents) {}

    record Current(long version, long amountCents, boolean deleted) {}

    private final Map<String, Current> currentByOrder = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private long totalCents;

    public synchronized boolean apply(Change change) {
        if (seenEventIds.contains(change.eventId())) {
            return false;
        }

        Current current = currentByOrder.get(change.orderId());
        if (current != null && change.version() <= current.version()) {
            seenEventIds.add(change.eventId());
            return false;
        }

        long nextTotal = totalCents;
        if (current != null && !current.deleted()) {
            nextTotal = Math.subtractExact(nextTotal, current.amountCents());
        }

        if (change.operation() == Operation.UPSERT) {
            if (change.amountCents() < 0) {
                throw new IllegalArgumentException("amount must be non-negative");
            }
            nextTotal = Math.addExact(nextTotal, change.amountCents());
            currentByOrder.put(change.orderId(),
                    new Current(change.version(), change.amountCents(), false));
        } else {
            currentByOrder.put(change.orderId(),
                    new Current(change.version(), 0, true));
        }

        totalCents = nextTotal;
        seenEventIds.add(change.eventId());
        return true;
    }

    public synchronized long totalCents() {
        return totalCents;
    }

    public synchronized Current current(String orderId) {
        return currentByOrder.get(orderId);
    }

    public static void main(String[] args) {
        var state = new IncrementalOrderTotal();

        state.apply(new Change("evt-1", "O-1", 1, Operation.UPSERT, 50_000));
        state.apply(new Change("evt-2", "O-2", 1, Operation.UPSERT, 70_000));
        System.out.println(state.totalCents()); // 120000

        state.apply(new Change("evt-3", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 135000

        state.apply(new Change("evt-3", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 135000: duplicate ignored

        state.apply(new Change("evt-4", "O-1", 3, Operation.DELETE, 0));
        System.out.println(state.totalCents()); // 70000

        state.apply(new Change("evt-5", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 70000: stale upsert ignored
    }
}
```

Save as `IncrementalOrderTotal.java`, compile, and run with JDK 17:

```bash
javac IncrementalOrderTotal.java
java IncrementalOrderTotal
```

The total prints 120000, 135000, 135000, 70000, and 70000 cents respectively. This example uses a synchronized single-operator illustration of state transitions. In real applications:

- Versions must increment per order ID from a reliable source.
- Event IDs must be unique and stable across retries.
- `seenEventIds` cannot grow unboundedly; production needs checkpointed/bounded-retention dedup state or version/log-position tracking.
- Tombstones must be retained long enough to block stale events after replays/replication.
- If state and output must be atomic, use transactions or idempotent sinks.
- `synchronized` protects only one instance in a single process, providing no distributed synchronization across replicas.

## 12. Initializing from a Snapshot and Continuing via Change Log

An incremental pipeline often needs to initialize state from existing data. Reading both a snapshot and a change log without a consistent boundary can drop or double-apply changes.

A common procedure:

1. Select a consistent snapshot at log position `L`.
2. Load the snapshot into operator state.
3. Begin applying change events after `L`.
4. Commit state and log position in a consistent checkpoint.
5. On restart, restore state alongside the log position and replay subsequent changes.

If the source supports synchronized snapshots and CDC, the connector can provide the snapshot/offset boundary. Otherwise, locking, source watermarks, or another protocol is needed to avoid gaps between the snapshot and the log.

### 12.1. Replay

Replay means re-processing recorded changes. Replay must be deterministic or idempotent so the final state does not depend on how many times it runs. Additive/subtractive delta operations may not be idempotent if the same event is applied twice; deduplication or versioning is required.

### 12.2. Compaction

A log can be compacted to retain only the latest state per key rather than every historical version. Tombstones and retention decide when deleted keys can be removed from the log. Compaction saves storage but discards detailed history; if full auditing is needed, preserve historical logs separately.

## 13. Challenges When Maintaining Incremental State

Incremental computation avoids repeated work, but requires holding state and handling every kind of delta accurately.

| Challenge | Impact | Handling approach |
|---|---|---|
| Delete/update without before-image | Old contribution to retract is unknown | Maintain per-key state or fetch before-image from source |
| Duplicate events | Double-adding/subtracting, wrong aggregates | Event ID, version, idempotent sink |
| Out-of-order updates | Stale value overwrites newer value | Per-key sequence/version |
| Tombstone purged too early | Deleted record resurrects | Retention based on replay/replica horizon |
| Non-invertible aggregates | Cannot compute new result from small state | Keep multiset/index or recompute affected group |
| Large join fan-out | One change creates many deltas | Index by key, bound state, monitor cardinality |
| Multi-table transactions | Downstream sees intermediate state | Preserve transaction boundaries or commit markers |
| Snapshot inconsistent with log | Missing or duplicated changes | Consistent snapshot offset |
| Unbounded state growth | Growing RAM and checkpoint time | Proper TTL, compaction, partitioning, external storage |

### 13.1. When Is Recomputation Simpler?

Not every computation is worth maintaining incrementally. If changes are rare, data is small, computation is complex, or deltas propagate more widely than recomputing, recomputation can be easier to verify and cheaper. Incremental updates can be used for common aggregates while periodically reconciling against full recomputation to catch drift.

## 14. Testing Data Changes

A test suite should cover:

1. Inserting a new key increases state and aggregates accurately.
2. Updating only a field unrelated to the aggregate.
3. Updating an aggregate field retracts the old value and adds the new value.
4. Updating moves a record between two groups or join keys.
5. Deleting an existing record retracts its exact contribution.
6. Deleting a non-existent key follows the defined policy.
7. Duplicate events do not mutate state a second time.
8. Older events arriving after newer ones are ignored by version.
9. Tombstones block stale upserts after deletion.
10. Multi-row transactions do not expose intermediate states when atomicity is required.
11. Snapshot plus change log yields state identical to the source's latest snapshot.
12. Replaying the same log produces the same final result.
13. Aggregates with duplicate values handle multiplicities correctly.
14. Deleting min/max values updates auxiliary structures properly.
15. Numeric overflow or invalid negative deltas are detected.

A useful verification test runs two paths:

- Path A: apply the full change log via the incremental operator.
- Path B: construct the final snapshot and recompute from scratch.

Compare final results by key, multiplicity, and aggregate. If they differ, check duplicates, ordering, before-images, transaction boundaries, and delete semantics.

## 15. Practice Exercises

**Exercise 1 — Update Delta.** A record changes from `(id=7, region=North, amount=100)` to `(id=7, region=South, amount=140)`. Express the update as signed deltas.

**Exercise 2 — Aggregate.** Current total revenue is 1,000. A record of 120 is deleted and another record is inserted with value 180. Compute the new total. If the inserted record is emitted twice due to a retry, what mechanism prevents double-adding?

**Exercise 3 — Group-By.** Group North has count 4, sum 900. A record with amount 150 moves from North to South. Compute the new count and sum for North, and state the changes for South.

**Exercise 4 — Tombstone.** Key K has an upsert version 4, delete version 6, and then a late upsert version 5 arrives. Why must the consumer retain the tombstone's version and how should version 5 be handled?

**Exercise 5 — Join Delta.** Orders gets a new row and Customers gets a new row in the same epoch. Why does the delta join formula need the term `ΔOrders join ΔCustomers` in addition to the two single-sided change terms?

**Exercise 6 — CDC and Transactions.** A transfer transaction updates two account balances. If downstream processes and emits output after receiving only the first row change, what is the risk? What metadata or mechanism is needed?

**Exercise 7 — Snapshot Bootstrap.** Why is a consistent log position needed when loading a snapshot before continuing with CDC? What can happen if there is a gap between the snapshot and the log?

### Suggested Answers

- **Exercise 1:** `-(7, North, 100)` and `+(7, South, 140)`.
- **Exercise 2:** New total is `1,000 - 120 + 180 = 1,060`. Use event ID deduplication, versioning, or idempotent apply so retries do not add twice.
- **Exercise 3:** North drops to count 3, sum 750. South increases count by 1 and sum by 150.
- **Exercise 4:** Tombstone version 6 indicates the key was deleted at a newer version. Upsert version 5 is stale and must be ignored to prevent resurrecting the key.
- **Exercise 5:** This term represents result pairs formed by both new tuples together; omitting it misses joined results of records inserted in the same epoch.
- **Exercise 6:** Downstream may temporarily see one account debited before the other is credited. A transaction ID/commit marker is needed, publishing the group of changes only after the transaction completes if atomicity is required.
- **Exercise 7:** A consistent snapshot/offset boundary guarantees every change is either inside the snapshot or emitted after the offset. A gap drops changes occurring between the two; an overlap without deduplication applies changes twice.

## 16. Summary

In incremental computation, inserts, updates, and deletes are represented as deltas. With signed multisets, inserts have positive weights, deletes have negative weights, and updates retract the old tuple and insert the new tuple. Operators maintain aggregates, filters, group-bys, and joins by propagating deltas to affected state. Non-invertible operations such as min/max need extra state or targeted recomputation.

In **DATAFLOW_PROGRAMMING**, change events require keys, operations, versions/sequences, and identifiers to process replays and out-of-order arrivals accurately. Tombstones prevent deleted data from resurrecting; transaction boundaries preserve multi-change consistency; snapshots must align with change log positions. Verify incremental results against full recomputation and choose incremental maintenance when state maintenance overhead is lower than the computation saved.
