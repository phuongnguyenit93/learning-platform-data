# Interpreting Insert, Update, and Delete Events

## 1. Why Must Incremental Processing Understand Event Semantics Properly?

In the **DATA_PROCESSING** module, pipelines read data from collections, files, queries, or event sources; then normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or distributed batch/streaming systems. With continuously mutating data, reprocessing the entire history on every insert, update, or delete wastes time and resources. **Incremental processing** updates results based on the **changed subset of data** rather than recomputing everything from scratch.

However, change events do not share identical semantics:

- **Insert — INSERT/CREATE:** a new entity or record appears.
- **Update — UPDATE:** an entity's current state transitions from a prior value to a new value.
- **Delete — DELETE:** the entity no longer belongs to the active dataset or carries a deletion marker retained per contract.

If total revenue currently holds 10.00 USD for order A, and the source sends `UPDATE amount = 15.00`, the new result is **15.00 USD**, not `10.00 + 15.00 = 25.00`. If a `DELETE` arrives later, order A's contribution must be **retracted from** the current total. If that delete event replays, it must not be subtracted a second time.

This lesson focuses on **accurately interpreting insert, update, and delete events**, distinguishing domain events from CDC (*Change Data Capture*), maintaining state, updating aggregates incrementally, and verifying correctness when reprocessing data.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish between **current snapshot**, **event log**, **CDC changelog**, **upsert stream**, and **append-only stream**.
2. Describe an event contract including entity key, operation, version, `before`, `after`, source position, and timestamps.
3. Compute incremental results for INSERT, UPDATE, and DELETE using the rule **retract old value then apply new value**.
4. Use Java 17 `record`, `Map`, `BigDecimal`, Collections, and the Stream API to build a version-checked materialized view.
5. Handle duplicates, late-arriving events, out-of-order arrivals, tombstones, conflicts, and history gaps.
6. Design a consistent handoff from an initial snapshot to a change log, checkpoints, retries, and idempotent sinks.
7. Reconcile incremental results against *full recomputation* in batch and distributed streaming.

## 2. Distinguishing Event Logs, CDC, and Current State

The words "event" and "change" are often used interchangeably, yet they describe very different datasets.

| Source/model | Record meaning | Example | Usage |
| --- | --- | --- | --- |
| **Append-only event log** | A business event that occurred; does not necessarily replace prior events | `PaymentCaptured`, `PaymentRefunded` | Reconstruct state per business rules; supports audits |
| **CDC changelog** | A row-level mutation at the source | `INSERT`, `UPDATE`, `DELETE` on `orders` | Sync projections, indexes, caches, materialized views |
| **Snapshot** | State set at a specific point/version | All active orders at an LSN cut | Initialize state and reconcile |
| **Upsert stream** | New value replaces old value for the same key | `orderId=o-1, amount=15` | Build current table; may require retaining old value |
| **Changelog with retractions** | Pair of actions retracting old contribution and adding new | `UPDATE_BEFORE(10)` + `UPDATE_AFTER(15)` | Update aggregates accurately |
| **Tombstone stream** | Message indicating a key has no value or needs compaction | `key=o-1, value=null` in certain topics | Delete materialized state when source contract specifies |

**Do not mechanically convert every domain event into UPDATE/DELETE.** For example, `PaymentCaptured(100)` and `PaymentRefunded(20)` are two business events; a balance projection may add 100 and subtract 20 per contract. By contrast, `OrderUpdated(amount=120)` is usually a replacement state overriding the prior value, not adding another 120.

### 2.1. Current State Is the Result of Event Interpretation

Let `S_t` be the state after applying accepted changes up to logical time `t`:

\[
S_{t+1}=\operatorname{apply}(S_t,e_{t+1},policyVersion).
\]

Where `e` can be INSERT, UPDATE, or DELETE, and `policyVersion` defines the interpretation contract. This formula looks simple formally, yet correctness demands **key identity**, **ordering/versioning**, **deduplication rules**, and **commit boundaries**.

If `S_t` resides in a Java `HashMap`, it is in-memory state. If written to a database or recoverable checkpointed state store, it is **materialized state** within that durability scope. Distinguish this from source snapshots and job execution state.

## 3. Contract for a Change Event

A well-structured envelope ensures consumers interpret the same change consistently across batch and streaming.

~~~json
{
  "changeId": "chg-o-17-v3",
  "entityType": "ORDER",
  "entityId": "o-17",
  "operation": "UPDATE",
  "revision": 3,
  "before": {
    "customerId": "c-A",
    "currency": "USD",
    "amount": "10.00"
  },
  "after": {
    "customerId": "c-A",
    "currency": "USD",
    "amount": "15.00"
  },
  "source": {
    "system": "order-db",
    "partition": "orders-2",
    "position": "LSN-1042",
    "transactionId": "tx-81"
  },
  "eventTime": "2026-11-29T09:05:00Z",
  "schemaVersion": "order-change-v2",
  "policyVersion": "incremental-v1"
}
~~~

This is an **illustrative contract**. Real CDC systems may use other operation names or layouts. Whether full `before`, full `after`, log ordering, transaction metadata, or schema versions are present depends on source configuration.

| Field | Role | Notes |
| --- | --- | --- |
| `changeId` | Identifies one logical change to catch retries | Never reuse for two changes with different content |
| `entityId` | Key of the row/entity holding current state | May need `(tenant,table,primaryKey)` namespace |
| `operation` | INSERT, UPDATE, DELETE | Must align on meaning with the source |
| `revision` | Entity state version | Comparable only if source guarantees monotonicity |
| `before` | Content prior to edit/delete | May be absent in some CDC/upsert streams |
| `after` | Content after insert/edit | Usually absent on DELETE |
| `sourcePosition` | Log/cursor position for resume/audit | Compare only across positions in the same order domain |
| `transactionId` | Links changes from the same source transaction | Useful for cross-table consistency |
| `eventTime` | Business or recording timestamp | Does not automatically reflect commit order |
| `schemaVersion` | How to decode and interpret payload | May evolve over time |
| `policyVersion` | Rules for updating state and aggregates | Needed for replay/backfill |

### 3.1. Do Not Confuse Three Types of Identifiers

- **`entityId`** identifies the modified entity; multiple valid UPDATEs share the same entity ID.
- **`changeId`** identifies one logical modification; redelivered messages retain the same change ID when contracted.
- **`sourcePosition`** identifies where the change appeared in the log; the same change republished to a new topic gets a different offset.

For instance, `orderId=o-1` has revisions 1, 2, and 3. Deduplicating solely by `orderId` **wrongly drops two valid updates**. Deduplicating by `changeId` without checking revision still lets stale events arriving late overwrite newer state.

### 3.2. Clarify the Meaning of Null

A `null` value can mean several things:

- A field in `after` genuinely changed to SQL NULL.
- The field was omitted because the payload is a **partial update/patch**.
- A top-level `after=null` signals DELETE in certain changelogs.
- A broker tombstone message carrying `value=null` deletes a key in a compacted log.

These meanings **cannot be conflated**. If an update carries only `status`, never assume omitted fields became null or erase them. Establish an explicit contract for **full-row images**, **partial patches**, and distinguishing *missing* from *explicit null*.

## 4. Interpreting INSERT, UPDATE, and DELETE

### 4.1. INSERT: Adding an Entity to State

Under a current-snapshot model, an INSERT is valid when the key does not exist or meets published post-delete recreation rules (*recreate*).

~~~text
Before: state["o-1"] = absent
Event:  INSERT o-1, revision=1, amount=10.00
After:  state["o-1"] = {revision=1, amount=10.00}
~~~

Impact on current revenue aggregate:

\[
Total' = Total + 10.00.
\]

If the same INSERT replays, the consumer must recognize the duplicate and **avoid adding it again**.

When an INSERT arrives for a key that already has active state, it could be a duplicate, a key conflict, or a source upsert convention. **Never pick behavior arbitrarily** from the operation name alone; check version, payload, and contract.

### 4.2. UPDATE: Replacing State, Not Stacking

~~~text
Before: state["o-1"] = {revision=1, amount=10.00}
Event:  UPDATE o-1, revision=2, before=10.00, after=15.00
After:  state["o-1"] = {revision=2, amount=15.00}
~~~

Impact on total:

\[
Total' = Total - 10.00 + 15.00 = Total + 5.00.
\]

**`before`** can come from a full CDC payload or from stored state. With partial updates, merge changes into the confirmed current row to produce a complete `after` before computing affected groups/aggregates.

If an UPDATE moves `customerId` from A to B, the system does more than update amount: it must **retract the contribution from group A and add the contribution to group B**. If an UPDATE changes currency or business day, move groups accordingly.

### 4.3. DELETE: Retracting Contributions, Retaining Deletion Evidence

~~~text
Before: state["o-1"] = {revision=2, amount=15.00}
Event:  DELETE o-1, revision=3, before=15.00
After:  state["o-1"] = tombstone(revision=3)
~~~

Impact on current total:

\[
Total' = Total - 15.00.
\]

Removing the **active** value from a projection upon DELETE does not mean erasing every trace. If you also wipe the revision/tombstone, a late revision-2 UPDATE may be mistaken for a new record and "resurrect" the entity.

Tombstones retaining versions or source positions reject stale events. However, keeping tombstones forever consumes state; establish retention and anti-replay bounds, potentially backed by durable unique/version stores.

### 4.4. Soft Delete vs. Hard Delete

- **Hard delete:** the row disappears from the source table; CDC typically emits a delete event.
- **Soft delete:** the table keeps the row while flipping `deleted=true`, `isActive=false`, or `deletedAt`; in CDC this may appear as an **UPDATE**, not a DELETE.

If a report counts only active orders, an UPDATE flipping `deleted=false` to `deleted=true` must **retract its contribution** just like a DELETE. The interpreter must rely on **post-update business state**, not merely database operation labels.

## 5. Incremental Aggregate Update Formulas

For a record `r`, let `g(r)` be its group key and `v(r)` its contribution to the aggregate. An accepted event transitions state from `before` to `after`.

General rule:

\[
Aggregate' =
Aggregate
- Contribution(before)
+ Contribution(after).
\]

Where:

- INSERT: `before = absent`, add `after` contribution only.
- UPDATE: retract `before` then add `after`, even when they fall in different groups.
- DELETE: retract `before` contribution only.

For `COUNT` over active records:

\[
count'_g = count_g
- \mathbf{1}[g(before)=g]
+ \mathbf{1}[g(after)=g].
\]

For `SUM(amount)`:

\[
sum'_g = sum_g
- \mathbf{1}[g(before)=g]\cdot amount(before)
+ \mathbf{1}[g(after)=g]\cdot amount(after).
\]

These formulas hold when **each active entity contributes exactly once**, changes apply per contract, and data reflects a valid snapshot/changelog. They do not automatically solve duplicates, late events, ordering conflicts, or transactions.

### 5.1. Group Move Example

Initially:

| Entity | Customer | Amount (USD) |
| --- | --- | ---: |
| `o-1` | A | 10.00 |
| `o-2` | A | 5.00 |

Aggregate: group A has `count=2`, `sum=15.00`.

If `o-1` UPDATEs to 12.00, A becomes 17.00. Next, `o-2` UPDATEs `customerId` from A to B with amount still 5.00:

| Step | A count/sum | B count/sum |
| --- | --- | --- |
| Two INSERTs | 2 / 15.00 | None |
| UPDATE `o-1` 10 → 12 | 2 / 17.00 | None |
| UPDATE `o-2` A → B | 1 / 12.00 | 1 / 5.00 |
| DELETE `o-1` | Group A gone | 1 / 5.00 |

If a consumer updates group B yet forgets to retract from A, final revenue will be wrong.

### 5.2. Not Every Aggregate Has a Simple Inverse

| Aggregate | On insert | On update/delete |
| --- | --- | --- |
| `COUNT` | +1 | −1 if old record was previously counted |
| `SUM` | +amount | −oldAmount, +newAmount |
| `AVG` | Update `sum` and `count` | Retract old sum/count then add new; divide at the end |
| `MIN/MAX` | Compare against current candidate | If deleted record is min/max, must find replacement candidate |
| `DISTINCT COUNT` | Add new value if absent | Must track multiplicity/reference count or suitable structure |
| `MEDIAN` / exact percentile | Maintain order statistics structure | Delete/edit requires deletion-capable structure or recompute |
| `TOP-K` | Update ranking | When top candidate is deleted, must pull reserve candidate |

`SUM` and `COUNT` support retraction cleanly because old contributions subtract directly. `MIN/MAX` cannot store just **one min value** and deduce the new min when that value is deleted. Operations without easy inverses need auxiliary state, ordered indexes, multisets, or scoped recomputation.

## 6. Versions, Ordering, and Late Data

A source may emit changes for an entity in order 1, 2, 3, yet consumers observe 1, 3, 2 due to transport, retries, or distribution. Applying UPDATE revision 2 after DELETE revision 3 resurrects deleted data.

### 6.1. Revision vs. Source Position

A **revision** is trustworthy when the source guarantees:

- Monotonic increase per **exact entity key**.
- No two differing payloads share the same revision without being treated as a conflict.
- Explicit rules for entity resets/recreations.
- Handling for missing or out-of-order revisions.

A **source position** such as LSN, binlog offset, or Kafka offset establishes log order within **the source/partition scope**. Never compare two offsets from two different partitions to infer global business event order.

`eventTime` describes business occurrence time; it is not always the commit order of state changes. A record with an older event time may be committed later to correct data. Thus selecting "current state" should prioritize **authoritative version/commit order rules**, rather than defaulting to `max(eventTime)`.

### 6.2. Policies for Duplicate, Stale, New, or Missing History

| Situation | Reference action |
| --- | --- |
| Same revision, same changeId and content | **DUPLICATE**, do not reapply |
| Same revision, conflicting payload | **CONFLICT**, quarantine/alert |
| Revision lower than current state | **STALE**, do not overwrite; audit if needed |
| Revision higher by exactly 1 | Apply after checking before/after |
| Revision jumps ahead, intermediate missing | Bounded buffer, fetch/resnapshot, or quarantine per contract |
| State tombstoned, stale UPDATE arrives | Do not resurrect |
| State tombstoned, new INSERT with valid revision | Allow only if recreate rules are published |
| No trustworthy revision | Use log order, transaction sequence, or suitable reconciliation |

**No single "drop/skip missing revisions" policy fits every CDC system.** Some sources have non-contiguous or absent revisions. In those cases, interpret using source order and state reconstruction ability rather than forcing a `revision+1` assumption.

### 6.3. Should You Use Timestamp-Based Last-Write-Wins?

Use it only if the source confirms timestamps are decisive and provides a tie-breaker. System clocks skew; two updates can share a timestamp; a late-committed fix may bear an old event time. "Received last" at a worker is never proof of "newest" in business logic.

## 7. Java 17: State Model and Incremental Updates

The following example is **standalone, runnable on Java 17+**, and simulates materialized state in RAM. It intentionally adopts a simple contract so learners can verify outcomes:

- Each `orderId` has a revision starting at 1 and **incrementing contiguously by 1**.
- INSERT is allowed only when absent or recreating after a tombstone with a new version.
- UPDATE/DELETE must supply full `before` matching current state.
- INSERT/UPDATE carry full `after`; DELETE has `after=null`.
- `amount` is USD, non-negative, with scale 2.
- Each active entity contributes once to `(customerId,currency)`.
- Same revision and identical full content is a duplicate replay; same revision with different payload is a conflict.
- Lower `revision` than current state is ignored as stale without modifying state.

Production systems must adapt these rules if CDC omits `before`, revisions have gaps, or orders span multiple line items and currencies.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class IncrementalChangesExample {

    enum Operation { INSERT, UPDATE, DELETE }
    enum Outcome { APPLIED, DUPLICATE, STALE }

    record OrderData(
        String customerId, String currency, BigDecimal amount
    ) {}

    record Change(
        String changeId,
        String orderId,
        long revision,
        Operation operation,
        OrderData before,
        OrderData after
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // Retains last revision and last event even when entity is deleted.
    record Applied(long revision, Change lastChange, OrderData value) {}

    record State(
        Map<String, Applied> orders,
        Map<GroupKey, Summary> totals
    ) {
        static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    record Result(State state, Outcome outcome) {}

    static String required(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank " + field);
        }
        return value;
    }

    static void validateData(OrderData data) {
        Objects.requireNonNull(data, "order data");
        required(data.customerId(), "customerId");
        if (!"USD".equals(data.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        Objects.requireNonNull(data.amount(), "amount");
        if (data.amount().signum() < 0
                || data.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid amount");
        }
    }

    static void validateShape(Change c) {
        Objects.requireNonNull(c, "change");
        required(c.changeId(), "changeId");
        required(c.orderId(), "orderId");
        Objects.requireNonNull(c.operation(), "operation");
        if (c.revision() < 1) {
            throw new IllegalArgumentException("Invalid revision");
        }

        switch (c.operation()) {
            case INSERT -> {
                if (c.before() != null || c.after() == null) {
                    throw new IllegalArgumentException("Invalid INSERT");
                }
            }
            case UPDATE -> {
                if (c.before() == null || c.after() == null) {
                    throw new IllegalArgumentException("Invalid UPDATE");
                }
            }
            case DELETE -> {
                if (c.before() == null || c.after() != null) {
                    throw new IllegalArgumentException("Invalid DELETE");
                }
            }
        }
        if (c.before() != null) validateData(c.before());
        if (c.after() != null) validateData(c.after());
    }

    static void adjust(
            Map<GroupKey, Summary> totals,
            OrderData value, int direction) {
        GroupKey key = new GroupKey(
            value.customerId(), value.currency());
        Summary previous = totals.getOrDefault(
            key, new Summary(0L, new BigDecimal("0.00")));

        long nextCount = Math.addExact(
            previous.count(), direction);
        BigDecimal delta = value.amount()
            .multiply(BigDecimal.valueOf(direction));
        BigDecimal nextSum = previous.sum().add(delta);

        if (nextCount < 0) {
            throw new IllegalStateException("Negative group count");
        }
        if (nextCount == 0) {
            if (nextSum.signum() != 0) {
                throw new IllegalStateException(
                    "Non-zero sum for empty group");
            }
            totals.remove(key);
        } else {
            totals.put(key, new Summary(nextCount, nextSum));
        }
    }

    static Result apply(State original, Change change) {
        Objects.requireNonNull(original, "original state");
        validateShape(change);

        Applied previous = original.orders().get(change.orderId());
        if (previous != null) {
            if (change.revision() == previous.revision()) {
                if (change.equals(previous.lastChange())) {
                    return new Result(original, Outcome.DUPLICATE);
                }
                throw new IllegalStateException(
                    "Conflicting change at same revision");
            }
            if (change.revision() < previous.revision()) {
                return new Result(original, Outcome.STALE);
            }
            long expected = Math.addExact(previous.revision(), 1L);
            if (change.revision() != expected) {
                throw new IllegalStateException(
                    "Revision gap: need " + expected);
            }
        } else if (change.revision() != 1L) {
            throw new IllegalStateException(
                "Missing initial INSERT/revision");
        }

        if (previous == null || previous.value() == null) {
            if (change.operation() != Operation.INSERT) {
                throw new IllegalStateException(
                    "Expected INSERT for absent/deleted entity");
            }
        } else {
            if (change.operation() == Operation.INSERT) {
                throw new IllegalStateException(
                    "INSERT on active entity");
            }
            if (!previous.value().equals(change.before())) {
                throw new IllegalStateException(
                    "Before image does not match current state");
            }
        }

        // Build candidate state; return only when all operations succeed.
        Map<String, Applied> nextOrders =
            new HashMap<>(original.orders());
        Map<GroupKey, Summary> nextTotals =
            new HashMap<>(original.totals());

        if (previous != null && previous.value() != null) {
            adjust(nextTotals, previous.value(), -1);
        }
        if (change.after() != null) {
            adjust(nextTotals, change.after(), +1);
        }

        // DELETE stores value=null yet keeps revision and lastChange.
        nextOrders.put(change.orderId(),
            new Applied(change.revision(), change, change.after()));

        State next = new State(
            Map.copyOf(nextOrders), Map.copyOf(nextTotals));
        return new Result(next, Outcome.APPLIED);
    }

    public static void main(String[] args) {
        OrderData a10 = new OrderData(
            "A", "USD", new BigDecimal("10.00"));
        OrderData a12 = new OrderData(
            "A", "USD", new BigDecimal("12.00"));
        OrderData a5 = new OrderData(
            "A", "USD", new BigDecimal("5.00"));
        OrderData b5 = new OrderData(
            "B", "USD", new BigDecimal("5.00"));

        Change insert1 = new Change(
            "chg-1", "o-1", 1, Operation.INSERT, null, a10);
        Change insert2 = new Change(
            "chg-2", "o-2", 1, Operation.INSERT, null, a5);
        Change update1 = new Change(
            "chg-3", "o-1", 2, Operation.UPDATE, a10, a12);
        Change move2 = new Change(
            "chg-4", "o-2", 2, Operation.UPDATE, a5, b5);
        Change delete1 = new Change(
            "chg-5", "o-1", 3, Operation.DELETE, a12, null);

        List<Change> changes = List.of(
            insert1, insert2, update1, move2, delete1,
            delete1, // Replay with same revision and content: DUPLICATE.
            update1  // Revision 2 arriving after DELETE revision 3: STALE.
        );

        State state = State.empty();
        EnumMap<Outcome, Integer> counts =
            new EnumMap<>(Outcome.class);

        for (Change change : changes) {
            Result result = apply(state, change);
            state = result.state();
            counts.merge(result.outcome(), 1, Integer::sum);
        }

        System.out.println(counts);
        // APPLIED=5, DUPLICATE=1, STALE=1

        System.out.println(state.totals().size()); // 1
        System.out.println(state.totals().get(
            new GroupKey("B", "USD")));
        // Summary[count=1, sum=5.00]

        System.out.println(
            state.orders().get("o-1").value() == null); // true
        System.out.println(
            state.orders().get("o-1").revision()); // 3

        BigDecimal total = state.totals().values().stream()
            .map(Summary::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(total); // 5.00
    }
}
~~~

### 7.1. Why Does the Example Keep a Tombstone Instead of Removing the Map Entry?

After `DELETE o-1 rev3`, state holds:

~~~text
orders["o-1"] = {revision=3, value=null, lastChange=DELETE rev3}
totals = { (B,USD) -> (count=1, sum=5.00) }
~~~

When `UPDATE o-1 rev2` arrives late, the processor sees it is an older revision and ignores it. Calling `orders.remove("o-1")` without storing the version elsewhere would let the stale event be mistaken for a brand-new entity. For applications required to purge traces after retention, design a separate **replay horizon, durable unique/version store, and purge policy**.

### 7.2. Why Must Aggregate Updates Subtract First and Add Second?

When `o-2` moves from A to B keeping amount 5.00:

1. Retract one record and 5.00 USD from `(A,USD)`.
2. Add one record and 5.00 USD to `(B,USD)`.
3. Update current state `orders["o-2"]` to `revision=2`.

Only adding to B leaves 5.00 stranded in A. Only updating order state without updating aggregates leaves the customer view **stale**.

### 7.3. Limitations of the Simulation Code

This code uses **in-memory copy-on-write** to show an `apply` call never returning half-mutated state when validation fails. It does **not** provide durable transactions, cross-JVM coordination, or automatic concurrency safety. Copying entire maps per event is expensive and unsuitable for state with millions of keys.

In production, use a checkpointed state store, transactions, atomic compare-and-swap, log-backed materialized views, or databases with unique constraints. Preserve the **same state-transition and deduplication semantics**, not the performance profile of this demo.

The example also assumes **contiguous** per-order revisions and full before-images; many CDC connectors provide only non-contiguous source positions or after-images only. In those cases, adapt revision checks and `before` reconstruction to the real source contract.

### 7.4. Why Not Use `parallelStream().forEach` to Apply State?

`apply(state,event)` depends on the prior state of the **same orderId**. Multiple threads mutating a map without ordering/synchronization risk lost updates, revision conflicts, or corrupted totals.

The Java Stream API excels at pure transformations:

~~~java
List<OrderData> activeOrders = state.orders().values().stream()
    .map(Applied::value)
    .filter(Objects::nonNull)
    .toList();
~~~

This snippet sits within `IncrementalChangesExample` where `State` and `Applied` are defined. Incremental updates require **ordered processing per key** or a state store supporting atomicity and versioning. `parallelStream` provides neither checkpoints nor delivery guarantees.

## 8. When the Source Sends Only After-Images or Partial Updates

Not all CDC systems emit complete `before` and `after` images.

### 8.1. Full After-Image Without Before

If an UPDATE carries only the new values:

~~~json
{
  "entityId": "o-1",
  "operation": "UPDATE",
  "revision": 2,
  "after": {"customerId": "A", "currency": "USD", "amount": "15.00"}
}
~~~

The consumer must look up **version 1 current state** to find the prior value (10.00). Then compute:

~~~text
retract old(A,USD,10.00)
apply new(A,USD,15.00)
~~~

If prior state is missing due to a bad checkpoint or starting mid-log, it is **impossible** to know the old value for exact retraction. Initialize from a snapshot, recover sufficient history, or recompute affected groups from an authoritative source.

### 8.2. Partial Patches Are Not Full After-Images

Payload:

~~~json
{
  "entityId": "o-1",
  "operation": "UPDATE",
  "patch": {"amount": "15.00"}
}
~~~

means only `amount` changed **if the patch contract says so**. Other fields are inherited from current state. If a patch sends `"customerId": null`, distinguish "set to null" from "field omitted." Use structures with `presentFields`, JSON Patch, or explicit `Missing`/`Null` types.

In normalization pipelines, resolve patches into **full after-images** or explicit change lists before computing dependent projections.

### 8.3. When `before` Cannot Be Safely Reconstructed

A consumer that both lost old state and receives a DELETE without `before` cannot know how much to subtract. Controlled options:

- Restore state from checkpoints/changelogs.
- Re-read snapshot and CDC along a consistent boundary.
- Query authoritative source data if history remains, mindful of state/timestamp policies.
- Flag affected groups for **recompute** rather than guessing an estimated amount.
- Route the record to an inspection branch or halt when preconditions are missing.

Never default `beforeAmount=0` just to "keep running"; that silently corrupts aggregates in hard-to-trace ways.

## 9. Initializing from a Snapshot Then Transitioning to Continuous CDC

A common task is syncing a large table initially and then consuming incremental changes. Simply reading a snapshot and starting CDC afterward drops transactions occurring in between. Listening before and applying blindly without a boundary risks **double-counting** changes.

### 9.1. Snapshot/Log Boundary

~~~mermaid
flowchart TD
    A["Determine snapshot + log cut L"] --> B["Read consistent snapshot"]
    B --> C["Build materialized state"]
    C --> D["Reconcile snapshot"]
    D --> E["Replay CDC from valid boundary"]
    E --> F["Control duplicates / order / transactions"]
    F --> G["Apply INSERT / UPDATE / DELETE"]
    G --> H["Checkpoint progress and sink"]
~~~

Some CDC systems run snapshots concurrently with log streaming using dedicated high-watermark/low-watermark algorithms. Never assume running `SELECT` and recording `now()` establishes an accurate boundary. Follow your source's snapshot isolation, log positions, and transaction ordering mechanics.

### 9.2. Common Transition Errors

| Error | Consequence |
| --- | --- |
| Snapshot at time A, CDC starts after time B | Drops changes occurring during A–B |
| Snapshot already includes UPDATE, CDC replays that UPDATE | Risk of double-adding or transitioning twice |
| Snapshot and CDC decode under different schemas | Before/after fail to reconcile |
| Multi-table snapshot read outside shared transaction/snapshot | Initial joined materialized view is inconsistent |
| CDC begins mid-multi-row transaction | Projection may expose broken intermediate state |
| Normalization policy changes between snapshot and log | Same entity yields two different keys |

For snapshots spanning multiple related tables, you may need transaction-level checkpoints or commit-boundary alignment depending on projection consistency needs.

### 9.3. Backfills Differ from New Events

When backfilling historical fixes, inputs are not necessarily new events to add directly. They may be a **replacement snapshot** or versioned `UPSERT` set. Determine:

- Which historical data scope is replaced.
- How old aggregates are invalidated/retired.
- How source snapshots/versions link to new outputs.
- How to avoid publishing two conflicting report versions concurrently.
- How CDC resumes post-backfill without skips or duplicates.

## 10. Incremental Batch: Reading Only Changed Data

Not all incremental processing is streaming. An hourly batch job can read rows changed since the last committed watermark/CDC position, apply them to state, write outputs, and update progress.

### 10.1. Technical Watermarks vs. Event-Time Watermarks

- **Source/change watermark:** a change boundary in the source, such as transaction sequence, LSN, or snapshot version, tracking **which changes have been read**.
- **Event-time watermark:** a stream-processing event-time progress concept deciding when windows may close under late-data policies.

They do not replace each other. `MAX(updated_at)` is not always a safe source watermark: ties on timestamps, late commits, and clock skew happen; querying `WHERE updated_at > lastMax` risks dropping boundary ties.

An incremental batch needs a sound boundary, such as pagination key `(updatedAt, primaryKey)` **when the source guarantees ordering and consistent snapshots**, or preferably authoritative CDC log positions. For deleted rows removed from the table, scanning `updated_at` over surviving rows **cannot detect physical deletes** without logs or tombstones.

### 10.2. Job Run and Commit

A batch run might track state like:

~~~text
runId: orders-incremental-2026-11-29-10
sourceStart: LSN-1000
sourceEnd: LSN-1099
inputChangeEvents: 25000
applied: 24800
duplicates: 150
conflicts: 50
outputVersion: v42
status: READY_TO_COMMIT
~~~

Transition to `COMPLETED` only once outputs and required audit branches are durably written, reconciled, and source progress is committed per contract. If projection writes succeed yet commit position fails, the next run may re-read; sink/state must be idempotent.

### 10.3. Repartitioning Can Alter Observed Order

If a batch splits changes for parallel processing, all changes for the same `entityId` must apply in valid version order. Never use `parallelStream().forEach(change -> updateHashMap(change))` for ordering; partition by key and process sequentially per partition, or use versioned compare-and-swap/transactions.

## 11. Streaming: Checkpoints, Retries, and End-to-End Exactly-Once

In streaming, consumers re-read records after restarts/rebalances. Arithmetic precision alone does not protect aggregates from **applying the same change twice**.

### 11.1. Reference Processing Flow

1. Read change with `topic/partition/offset` or source position.
2. Parse schema, validate operation, normalize entity key.
3. Check change ID/revision; detect duplicates, stale arrivals, and conflicts.
4. Reconstruct before/after properly and compute aggregate delta.
5. Apply entity state and aggregate state within chosen atomicity scope.
6. Durably write projections, audit/quarantine records, and required side outputs.
7. Commit checkpoint/offset only per recovery protocol guarantees.

Broker transactions do not automatically cover **external databases or HTTP side effects**. Explicitly specify the exactly-once boundary — using same-DB transactions, outbox, idempotent upserts, optimistic locking, or checkpointed transactional sinks.

### 11.2. Retrying the Same Change ID

Suppose:

~~~text
t0: Read UPDATE o-1 revision=2
t1: Apply delta -10.00 +15.00, write sink
t2: Worker crashes before committing offset
t3: Broker redelivers UPDATE o-1 revision=2
~~~

If **applied revision/last change** is stored in durable state synchronized with the sink, at t3 the consumer sees `DUPLICATE` and skips re-adding the delta. Keeping revisions only in uncheckpointed RAM while the sink executes `total=total+5` leads to double updates.

A sink upserting **current projection values** with version, e.g., `total=15.00`, is usually easier to make idempotent than one accepting unkeyed `INCREMENT total BY 5`. Still, this depends on concurrency, transactions, and multi-group updates when keys move.

### 11.3. Atomicity Between Entity State and Aggregate State

Moving customer A to B logically performs three changes:

1. Entity `o-2` receives new revision and customerId B.
2. Aggregate A retracts one order and 5.00 USD.
3. Aggregate B adds one order and 5.00 USD.

Crashing after step 2 and before step 3 temporarily loses money, or permanently corrupts totals if checkpoints misalign. Solutions depend on architecture: shared transactions, changelogs paired with full operator recovery, event-sourced projections with idempotent updates, or staged outputs published atomically.

### 11.4. Backpressure and Large State

Every active entity needs state; every key-group/window may also hold state. With millions of orderIds, keeping all order state in a heap `HashMap` fails. Consider:

- Off-heap or disk-backed state stores.
- Limits on schema/payload size, key length, and in-flight updates.
- TTLs for tombstones/dedup aligned to replay horizons and retention.
- Checkpoint intervals, checkpoint byte sizes, and restore durations.
- Partitioning by entity key and handling hot keys/skew.
- Backpressure when sinks/transactions slow down; never commit source offsets ahead of durable writes.

**Too short a TTL can resurrect deleted records.** That is not a rounding bug or comparator flaw, but a state-retention contract violation.

## 12. Event Time, Windows, and Published Results

When aggregating by day or time window, UPDATE/DELETE can affect **already closed windows**.

### 12.1. Business Date Change Example

Order `o-1` initially belonged to 2026-11-29 for 10.00 USD. A valid update edits `eventTime` so it moves to 2026-11-30, still 10.00 USD.

If aggregating by `(customerId,currency,businessDate)`, you must:

~~~text
retract (A, USD, 2026-11-29): count -1, sum -10.00
apply   (A, USD, 2026-11-30): count +1, sum +10.00
~~~

Never increment the new day while forgetting the old day. Business days must derive from `Instant + ZoneId` per contract, never worker default timezones.

### 12.2. Watermarks and Late Corrections

Watermarks track **event-time** progress and framework window triggers. However, CDC updates can arrive after old windows publish:

- If the sink supports `upsert/retraction`, amend published outputs.
- If reports are immutable, produce a **new report version** and publish the correction.
- If policy limits edit horizons, route late corrections to side outputs/quarantine and disclose their exclusion.
- For financial reporting, specify accounting periods, adjustment posting dates, and permissions for modifying closed books.

A framework's **allowed lateness** alone does not determine business correction policy. In particular, a late DELETE may bear an old timestamp while committing recently; both **change ordering** and **reporting time rules** apply.

### 12.3. Hopping and Session Windows

When a record spans multiple hopping windows, an UPDATE must retract old contributions from **every prior window** and add new ones to every post-update window. For session windows, edits/deletes can merge or split sessions — requiring state reorganization beyond one record.

Never assume a single `sum -= oldValue` in one bucket suffices for every window type.

## 13. Deletes, Tombstones, Data Erasure Rights, and Retention

### 13.1. Two Layers: Business Delete vs. Physical Erasure

A `DELETE` event may mean an entity is no longer active in projections. Yet a **personal-data erasure** request may mandate deleting payloads, indexes, caches, replicas, and archives under legal/retention rules.

Keeping a tombstone holding `revision` to block resurrection **does not permit storing full personal info indefinitely**. You may need minimal tombstones or protected ID tokens with replay guards stripped of sensitive payloads.

### 13.2. Tombstones in Compacted Logs

In some brokers, `key=orderId, value=null` is a log-compaction tombstone. This differs from a **JSON business event** containing `"operation":"DELETE"`. Some CDC connectors emit both delete envelopes and tombstones; consumers must understand one deletion can generate **multiple transport messages** with distinct purposes.

Treating both as separate business DELETEs and subtracting aggregates twice yields wrong numbers. Know the source contract and enforce idempotency.

### 13.3. Deleting and Recreating the Same Key

Reusing an `orderId` may or may not be permitted by the business domain. When allowed, a post-tombstone INSERT must carry a clear new **revision/epoch**, never confused with a replayed old INSERT.

If the source resets revisions on recreate, comparing a single global revision fails; you may need `entityGenerationId` or key `(entityId,generation)` plus lifecycle rules. Design this before choosing tombstone retention.

## 14. Reconciling Incremental with Full Recomputation

One of the strongest ways to verify incremental processing is **comparing materialized views** against full recomputation from authoritative current state over the same data boundary.

### 14.1. Entity State Invariants

For a snapshot after applying all changes up to log cut L:

- Each `entityId` has **at most one current state**.
- Tombstoned records are excluded from the active set.
- Entity versions never regress from stale events.
- Duplicate changes leave projections untouched.
- Conflicting payloads at the same revision route to conflict handling rather than arbitrary selection.

### 14.2. Aggregate Invariants

If each active order belongs to one group and amounts share a valid currency:

\[
\sum_{g} count(g)
= |\{entity \mid active(entity)\}|.
\]

\[
\sum_{g} sum(g)
= \sum_{entity\ active} amount(entity).
\]

In the Java sequence from Section 7, after UPDATE/DELETE:

- `o-1` holds tombstone revision 3, contributing no revenue.
- `o-2` remains active in group B/USD with amount 5.00.
- Group A disappears from the summary.
- Total count across all groups is **1**, total amount is **5.00 USD**.
- The last two arrivals are **1 duplicate** and **1 stale**; totals stay unchanged.

With multiple currencies, reconcile sums **per currency**. With refunds/taxes, define explicit sign rules and domain constraints.

### 14.3. Event-Count Reconciliation

For a parsed change input set partitioned into mutually exclusive classifications:

\[
N_{\mathrm{input}}
= N_{\mathrm{applied}}
+ N_{\mathrm{duplicate}}
+ N_{\mathrm{stale}}
+ N_{\mathrm{conflict}}
+ N_{\mathrm{rejected}}.
\]

Where `conflict` and `rejected` may enter quarantine; infrastructure `pending` items must be tracked separately while unclassified. Never conflate processing *attempts* during retries with logical message counts.

### 14.4. Verification SQL

Given table `orders_current` holding only active orders with `customer_id`, `currency`, `amount`:

~~~sql
SELECT customer_id, currency,
       COUNT(*) AS active_orders,
       SUM(amount) AS total_amount
FROM orders_current
GROUP BY customer_id, currency;
~~~

This query must match incremental aggregates **at the identical snapshot/LSN and filter rules**. If CDC is ahead of the SQL snapshot or the table mutates mid-query, comparisons drift despite correct code; align boundaries first.

## 15. Test Matrix for Insert, Update, and Delete Events

| Case | Input / scenario | Expectation |
| --- | --- | --- |
| T01 | New INSERT `o-1 rev1 A 10.00` | Create entity; group A count+1, sum+10.00 |
| T02 | Exact replay of INSERT rev1 | DUPLICATE, count/sum unchanged |
| T03 | INSERT same revision, different payload | CONFLICT, never silently overwrite |
| T04 | INSERT on active entity | Rejected per sample contract |
| T05 | UPDATE `10 → 15` same group | Total rises by 5, count unchanged |
| T06 | UPDATE moves customer A → B | Retract A and apply B, no double count |
| T07 | UPDATE moves currency USD → EUR | Move groups by currency, never mix currencies |
| T08 | UPDATE missing `before` when contract mandates full image | Error or reconstruct `before` from state per alternate contract |
| T09 | Before image mismatches current state | Conflict/inspection branch, never blindly apply |
| T10 | DELETE existing entity | Retract contribution, retain tombstone/version |
| T11 | Replay same DELETE | Never subtract twice |
| T12 | Stale UPDATE arrives after newer DELETE | STALE, never resurrect entity |
| T13 | Revision jumps 1 to 3 under contiguous contract | Detect gap; buffer/recover/quarantine |
| T14 | Non-contiguous revisions from alternate source | Use proper source order, never enforce +1 |
| T15 | Recreation INSERT after tombstone | Allowed only if generation/revision satisfies policy |
| T16 | Soft delete via UPDATE `isActive=false` | Retract contribution from active projection per rules |
| T17 | CDC emits delete envelope plus broker tombstone | Never apply deletion twice |
| T18 | Snapshot and CDC overlap at cut | Apply only changes truly absent from state |
| T19 | CDC starts after a snapshot gap | Detect missing changes, never claim completeness |
| T20 | Sink write succeeds, offset commit fails | Replay causes no double count |
| T21 | Crash between retracting group A and applying group B | Atomicity/recovery preserves final consistency |
| T22 | Partial patch omits fields | Never treat omitted fields as null |
| T23 | UPDATE edits `eventTime` to another day | Retract from old window, add to new window |
| T24 | Late correction past watermark | Behavior follows edit/side-output policy |
| T25 | Tombstone state expires before replay horizon | Alert on resurrection risk; add safeguards |
| T26 | Same entity arrives across multiple partitions | Per-key ordering/versioning and concurrency control |
| T27 | Grouping policy changes | State migration/backfill and reconciliation |
| T28 | Section 7 Java sample | APPLIED=5, DUPLICATE=1, STALE=1; only B/USD sum 5.00 |
| T29 | Full recomputation at marker L | Matches incremental entity state and aggregates |
| T30 | Batch/stream rerun under same rules | Identical results, clean retry audits |

### 15.1. Metrics to Monitor

- `change_events_read`, `changes_applied`, `duplicate_changes`, `stale_changes`.
- `revision_gap_count`, `conflict_count`, `invalid_change_count`.
- `insert_count`, `update_count`, `delete_count` post-dedup.
- `active_entity_count`, `tombstone_count`, `state_store_bytes`.
- `aggregate_retractions`, `aggregate_additions`, `group_key_moves`.
- `snapshot_lsn`, `last_applied_lsn`, `source_lag`, `checkpoint_age`.
- `transaction_apply_latency`, `checkpoint_failure_count`, `sink_write_failures`.
- `late_corrections`, `recomputed_groups`, `reconciliation_mismatches`.
- `schemaVersion`, `stateSchemaVersion`, `incrementalPolicyVersion`.

High-cardinality labels like raw `orderId` should not be placed directly on monitoring metrics; use buckets or access-controlled investigative queries.

## 16. Practice Exercise: Order Materialized View

An e-commerce platform has:

- An `orders` table snapshot at CDC marker L0.
- A CDC topic emitting INSERT, UPDATE, and DELETE keyed by `orderId`.
- An aggregate table `daily_revenue(customerId,currency,businessDate)`.
- Late arrivals, retries, and occasional partial patches from the source.

**Design requirements:**

1. Sketch a change event envelope with `entityId`, `changeId`, `revision`, `operation`, `before`, `after`, `sourcePosition`, `transactionId`, and schema version.
2. Specify keys for order state, dedup state, aggregate state, and checkpoints. Clarify each key's uniqueness scope.
3. Describe the three transitions `INSERT`, `UPDATE`, `DELETE`, including handling `before=null` or `after=null` for each event type.
4. Prove with an A/B customer example why an UPDATE changing customer must retract the old group and add to the new group.
5. Propose handling for revision gaps, stale events after DELETE, and same-revision conflicts.
6. Design how snapshot and CDC log merge without losing or double-counting changes.
7. Identify commit/checkpoint points and recovery when aggregate writes succeed before committing source offsets.
8. Explain how to update published window revenue when a late DELETE or UPDATE arrives.
9. Compare incremental results against full recomputation at source marker L1.
10. Propose tests, metrics, tombstone TTL policy, and a schema/policy migration plan.

**Solution hints:**

- Keep keyed state by `orderId` storing revisions/tombstones; dedup changes by `changeId` or contracted source position.
- Obtain `before` from CDC or consistent state, and `after` from full-row images or governed patch merges.
- Update aggregates via `-Contribution(before) + Contribution(after)`.
- Apply version guards before mutating state, and never substitute event time for commit order when they differ.
- Ensure state/sink/checkpoint consistency via transactions, idempotent upserts, or outbox patterns.
- For event-time windows, support corrections/retractions or new report versions on late arrivals.
- Reconcile active entity counts, key counts, per-currency sums/counts, conflicts, and source position gaps.

### 16.1. Mini Lab from the Java Code

Using `IncrementalChangesExample`:

1. Add `INSERT o-3 rev1`, customer B, amount 2.50 USD. Final result must show B count 2, sum 7.50.
2. Try `UPDATE o-2 rev3` changing amount from 5.00 to 6.25 USD; B count stays unchanged, sum grows by 1.25.
3. Replay the exact UPDATE rev3: results remain unchanged.
4. Try UPDATE rev3 with `after.amount=9.00`: must report same-revision conflict.
5. Send `DELETE o-2 rev4` followed by a late revision 2 event; must not restore old state.
6. Feed a DELETE with null `before`; explain whether state recovery or a contract change is required before retracting.
7. Try `currency=EUR` and verify the parser/validator rejects it under the USD-only demo contract.

## 17. Pre-Production Checklist for Incremental Processing

- [ ] Distinguished event logs, CDC changelogs, snapshots, upsert streams, and tombstones.
- [ ] Contract specifies entity key, change identity, operation, revision/order, before/after, transaction, and schema version.
- [ ] Explicit policies cover partial updates, missing vs. null, soft deletes, and hard deletes.
- [ ] INSERT/UPDATE/DELETE are interpreted relative to current state, never stacking UPDATEs as new INSERTs.
- [ ] Aggregates implement retract-old/add-new rules, including across group-key or window moves.
- [ ] MIN/MAX, DISTINCT, TOP-K, or median operations retain enough state to handle deletes/edits accurately.
- [ ] Version guards, idempotency, conflict detection, and gap/stale handling are enforced.
- [ ] Tombstone retention covers the replay horizon so deleted data never resurrects.
- [ ] Snapshot and CDC use a consistent source boundary; handoff is tested for zero data loss.
- [ ] Source/state/sink/checkpoint recovery uses clear transactional or idempotent mechanisms.
- [ ] Policies cover event time, watermarks, late corrections, and published reports.
- [ ] Cardinality, state stores, backpressure, hot keys, and replay costs are bounded.
- [ ] Incremental results reconcile against full recomputation at identical data boundaries.
- [ ] Metrics, audit/quarantine channels, and schema/state migration plans exist for version changes.

**Conclusion:** Properly interpreting insert, update, and delete events is the foundation of **incremental processing** in DATA_PROCESSING. INSERT adds a new contribution; UPDATE replaces state and retracts the old contribution before adding the new one; DELETE retracts contributions while usually retaining version metadata to block stale events from resurrecting deleted data. Combining before/after, version, and source-order contracts with Java Collections, the Stream API, checkpoints, idempotency, windows, and reconciliation enables distributed batch/streaming pipelines to update efficiently while remaining provably correct.
