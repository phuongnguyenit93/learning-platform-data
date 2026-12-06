# Deduplicating by Business Key and Version

## 1. Integrated Practice Problem

A sales system emits order updates into a data pipeline. Each update contains the order's **business key**, a **version number**, and the status at that version. Producers may resend records after network failures; message brokers may redeliver on consumer restarts; some partitions or batches may arrive out of order. Reports must reflect **the latest version of each order**, rather than counting every update as a new order.

This exercise belongs to the **Integrated Practice** chapter of the **DATA_PROCESSING** module. Learners combine normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API, while considering batch, streaming, distributed execution, state, time windows, backpressure, failures, and result verification. The goal is to complete a small pipeline whose principles scale to production.

After this exercise, learners should be able to:

- Distinguish **duplicate replays**, **newer updates**, **late-arriving older versions**, and **conflicts with the same key + version**.
- Choose the right **business key** and version-comparison rule rather than picking by arrival order.
- Implement a Java 17 pipeline that retains the latest version, computes aggregations, and detects conflicting inputs.
- Write tests for replay, order permutation, multi-tenancy, status updates, cancellation/deletion, and conflicts.
- Explain how to migrate an in-memory batch algorithm to streaming/distributed execution with durable state, transactions, idempotent sinks, and operational monitoring.

## 2. Data Contract and Deduplication Semantics

Assume an order is uniquely identified by the pair:

~~~text
businessKey = (tenantId, orderId)
revisionKey = (tenantId, orderId, version)
~~~

Each version record has the following fields:

| Field | Type | Meaning and constraints |
| --- | --- | --- |
| `tenantId` | String | Normalized tenant identifier; non-blank |
| `orderId` | String | Order ID unique **within a tenant**; non-blank |
| `version` | Positive integer | Monotonically increasing version per `businessKey` from an authoritative source |
| `status` | Enum | `PENDING`, `PAID`, or `CANCELLED` |
| `amountVnd` | `long` | Non-negative VND amount; integer to avoid floating-point errors |

In this exercise, `version` is the version sequence **assigned by the source system**, not the consumer's arrival timestamp. A mandatory source rule is: one `revisionKey` represents **one immutable business payload**. If the same `revisionKey` carries two different payloads, the pipeline must detect a conflict rather than silently picking whichever arrives later.

Distinguish three identifier levels:

1. **Business key** `(tenantId, orderId)` identifies the entity whose latest state must be kept.
2. **Revision key** `(tenantId, orderId, version)` identifies a specific revision of that entity.
3. **Broker message ID / attempt ID**, if present, is only for transport; a replay may have a different message ID while still representing the same revision.

Do not use `orderId` alone as the key if multiple tenants can share IDs. Nor use `status`, `amountVnd`, or arrival time as keys: two independent orders can share an amount, and arrival time changes on replay.

### Decision Table for an Incoming Record

| Incoming record vs. known state for the same business key | Recommended handling | Impact on current snapshot |
| --- | --- | --- |
| Business key not yet seen | Accept revision | Add new entity |
| `version` greater than stored version | Accept revision, replace latest state | Update entity, recompute aggregate contribution |
| `version` equal, identical payload | Replay; ignore business change | Unchanged |
| `version` equal, different payload | **Data conflict**; raise error / quarantine | Do not silently overwrite |
| `version` lower | Late older revision; do not replace latest | Unchanged |
| Newer revision has `status=CANCELLED` | Update status as latest version | Remove order from `PAID` metrics if previously counted |

In full batch processing, all distinct revisions can be verified before picking the latest. In streaming systems that retain only the latest state, detecting conflicts **on a historical version already evicted from memory** requires a revision log or additional fingerprint/retention store; do not claim that capability without retaining evidence.

## 3. Sample Data and Expected Results

Consider an input batch in **arrival order**, intentionally containing a replay and an older version arriving after a newer one:

| Row | Tenant | Order | Version | Status | amountVnd | Role |
| ---: | --- | --- | ---: | --- | ---: | --- |
| 1 | T1 | O-101 | 1 | PENDING | 120000 | Initial state |
| 2 | T1 | O-101 | 2 | PAID | 120000 | Newer update |
| 3 | T1 | O-101 | 2 | PAID | 120000 | Replay of row 2 |
| 4 | T1 | O-102 | 1 | PAID | 80000 | Paid state |
| 5 | T1 | O-103 | 2 | PAID | 50000 | Version 2 arrives first |
| 6 | T1 | O-103 | 1 | PENDING | 50000 | Old version arrives late |
| 7 | T1 | O-102 | 2 | CANCELLED | 80000 | Order cancelled |
| 8 | T2 | O-101 | 1 | PAID | 30000 | Same orderId, different tenant |
| 9 | T1 | O-104 | 1 | PAID | 60000 | New order |

Across the nine input rows, there are **eight unique revisions** by `revisionKey` and **five business keys**. After selecting the highest version per key, the final states are:

| Business key | Retained version | Status | Contribution to PAID revenue |
| --- | ---: | --- | ---: |
| T1/O-101 | 2 | PAID | 120000 |
| T1/O-102 | 2 | CANCELLED | 0 |
| T1/O-103 | 2 | PAID | 50000 |
| T1/O-104 | 1 | PAID | 60000 |
| T2/O-101 | 1 | PAID | 30000 |

Results **computed from latest state**, without summing across revisions:

| Tenant | PAID orders | Total PAID (VND) |
| --- | ---: | ---: |
| T1 | 3 | 230000 |
| T2 | 1 | 30000 |
| **Total** | **4** | **260000** |

Summing every row with `status=PAID` would count O-101 twice due to replay, and O-102 version 1 would still be counted even though it was cancelled in version 2. This is a very common bug when pipelines run `filter(PAID)` before resolving the final version.

## 4. Pipeline Step Order

A processing flow matching the exercise requirements:

~~~mermaid
flowchart TD
    A["Read updates from source"] --> B["Normalize and validate contract"]
    B --> C{"Revision key already seen?"}
    C -->|"Yes, same payload"| D["Drop replay"]
    C -->|"Yes, different payload"| E["Report conflict / quarantine"]
    C -->|"No"| F["Keep unique revision"]
    F --> G["Group by business key"]
    G --> H["Select highest version per group"]
    H --> I["Filter status PAID"]
    I --> J["Aggregate by tenant"]
    J --> K["Write snapshot/upsert to sink"]
~~~

Order matters:

- **Normalize before comparing keys:** if source conventions treat `"O-101"` and `" O-101 "` as the same ID, normalize consistently before deduplicating. Do not fold uppercase/lowercase automatically if the business distinguishes them.
- **Detect conflicts at the revision layer:** same `tenantId + orderId + version` with different payloads is a contract violation.
- **Select latest before filtering status:** filtering `PAID` first drops the newer `CANCELLED` record, retaining cancelled revenue.
- **Aggregate after resolving one final state per business key:** avoids double-counting old versions and replays.
- **Write to sink using snapshots or idempotent operations:** rerunning the same input must produce identical results.

For an input batch requiring consistency, the illustrative policy here is to **fail the entire batch on a revision conflict** before writing to the sink. Operational systems may choose per-key quarantine and continue processing unaffected keys, provided consistency guarantees and partial publication semantics are clearly defined.

## 5. Java 17 Implementation Using Collections and Stream API

The code below can be placed in `src/main/java/example/OrderRevisionDedup.java`. It demonstrates building a snapshot from **a complete in-memory set of input records**.

~~~java
package example;

import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class OrderRevisionDedup {

    private OrderRevisionDedup() {}

    public enum Status { PENDING, PAID, CANCELLED }

    public record BusinessKey(String tenantId, String orderId) {}

    public record RevisionKey(BusinessKey businessKey, long version) {}

    public record OrderRevision(
            String tenantId,
            String orderId,
            long version,
            Status status,
            long amountVnd) {

        public OrderRevision {
            if (tenantId == null || tenantId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Business key is blank");
            }
            if (version <= 0) {
                throw new IllegalArgumentException("Version must be positive");
            }
            Objects.requireNonNull(status, "status");
            if (amountVnd < 0) {
                throw new IllegalArgumentException("Amount must be >= 0");
            }

            // Example trims only outer whitespace on identifiers.
            tenantId = tenantId.strip();
            orderId = orderId.strip();
        }

        public BusinessKey businessKey() {
            return new BusinessKey(tenantId, orderId);
        }

        public RevisionKey revisionKey() {
            return new RevisionKey(businessKey(), version);
        }
    }

    public record Summary(long paidOrders, long totalPaidVnd) {
        public Summary plus(Summary another) {
            return new Summary(
                    Math.addExact(paidOrders, another.paidOrders),
                    Math.addExact(totalPaidVnd, another.totalPaidVnd));
        }
    }

    // 1. One revision key may map to only one payload.
    public static Map<RevisionKey, OrderRevision> uniqueRevisions(
            Collection<OrderRevision> input) {

        Objects.requireNonNull(input, "input");

        return input.stream()
                .map(row -> Objects.requireNonNull(row, "row"))
                .collect(Collectors.toMap(
                        OrderRevision::revisionKey,
                        Function.identity(),
                        (existing, incoming) -> {
                            if (!existing.equals(incoming)) {
                                throw new IllegalStateException(
                                        "Conflicting payload for "
                                        + existing.revisionKey());
                            }
                            return existing; // Identical replay: keep one.
                        }));
    }

    // 2. Each business key retains only the revision with the highest version.
    public static Map<BusinessKey, OrderRevision> latestByBusinessKey(
            Collection<OrderRevision> input) {

        return uniqueRevisions(input).values().stream()
                .collect(Collectors.toMap(
                        OrderRevision::businessKey,
                        Function.identity(),
                        (left, right) ->
                                left.version() > right.version()
                                        ? left : right));
    }

    // 3. Only PAID orders in the final snapshot contribute to revenue.
    public static Map<String, Summary> paidByTenant(
            Map<BusinessKey, OrderRevision> latest) {

        return latest.values().stream()
                .filter(row -> row.status() == Status.PAID)
                .collect(Collectors.toMap(
                        OrderRevision::tenantId,
                        row -> new Summary(1, row.amountVnd()),
                        Summary::plus));
    }

    public static List<OrderRevision> sampleInput() {
        return List.of(
                new OrderRevision("T1", "O-101", 1, Status.PENDING, 120000),
                new OrderRevision("T1", "O-101", 2, Status.PAID, 120000),
                new OrderRevision("T1", "O-101", 2, Status.PAID, 120000),
                new OrderRevision("T1", "O-102", 1, Status.PAID, 80000),
                new OrderRevision("T1", "O-103", 2, Status.PAID, 50000),
                new OrderRevision("T1", "O-103", 1, Status.PENDING, 50000),
                new OrderRevision("T1", "O-102", 2, Status.CANCELLED, 80000),
                new OrderRevision("T2", "O-101", 1, Status.PAID, 30000),
                new OrderRevision("T1", "O-104", 1, Status.PAID, 60000));
    }

    public static void main(String[] args) {
        List<OrderRevision> input = sampleInput();

        Map<RevisionKey, OrderRevision> unique = uniqueRevisions(input);
        Map<BusinessKey, OrderRevision> latest =
                latestByBusinessKey(input);
        Map<String, Summary> report = paidByTenant(latest);

        System.out.println("Input rows: " + input.size());
        System.out.println("Unique revisions: " + unique.size());
        System.out.println("Business keys: " + latest.size());
        System.out.println("Paid by tenant: " + report);
    }
}
~~~

Expected output:

~~~text
Input rows: 9
Unique revisions: 8
Business keys: 5
Paid by tenant: {T1=Summary[paidOrders=3, totalPaidVnd=230000], T2=Summary[paidOrders=1, totalPaidVnd=30000]}
~~~

Element order in `Map.toString()` **is not guaranteed**, so the last line may print tenant T2 before T1. In tests, compare `Map` contents rather than comparing printed strings verbatim.

Key design choices explained:

- `record` provides value-based payload comparison across fields. Thus, two revisions sharing the same revision key but differing in `status` or `amountVnd` are detected.
- `Collectors.toMap` with a merge function combines identical replays while **throwing** if the same revision key carries different payloads.
- Selecting the latest version runs **after** deduplication and conflict detection, so the same `businessKey` cannot have two different values at the same `version`. The merge function picks the higher `version` regardless of input order.
- `Math.addExact` surfaces errors if the total exceeds `long` limits instead of silently overflowing.
- `PENDING` and `CANCELLED` records stay in the snapshot without contributing to `PAID` metrics; this prevents an older paid revision from being counted after cancellation.
- This is in-memory batch code; it does not persist state across restarts or directly prove atomicity across multiple workers or storage systems.

### Stream API Ordering Pitfall

This is business-logic incorrect:

~~~java
input.stream()
        .filter(row -> row.status() == Status.PAID)
        .collect(Collectors.groupingBy(
                OrderRevisionDedup.OrderRevision::tenantId,
                Collectors.summingLong(
                        OrderRevisionDedup.OrderRevision::amountVnd)));
~~~

This sums **all PAID revisions**, including replays and older cancelled revisions. `distinct()` only eliminates objects considered equal by `equals()`; it does not pick the highest version and does not resolve revision conflicts.

The proper order is **validate → deduplicate revisions → select latest per business key → filter PAID → aggregate → write result**.

## 6. Testing Algorithm Invariants

JUnit 5 tests can be placed at `src/test/java/example/OrderRevisionDedupTest.java` (with JUnit Jupiter configured in the project). Tests should assert **business invariants** rather than checking console output order.

~~~java
package example;

import static example.OrderRevisionDedup.latestByBusinessKey;
import static example.OrderRevisionDedup.paidByTenant;
import static example.OrderRevisionDedup.sampleInput;
import static example.OrderRevisionDedup.uniqueRevisions;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import example.OrderRevisionDedup.BusinessKey;
import example.OrderRevisionDedup.OrderRevision;
import example.OrderRevisionDedup.Status;
import example.OrderRevisionDedup.Summary;

class OrderRevisionDedupTest {

    @Test
    void keepsOnlyLatestRevisionAndCountsPaidOrdersOnce() {
        List<OrderRevision> input = sampleInput();
        Map<BusinessKey, OrderRevision> latest =
                latestByBusinessKey(input);

        assertEquals(9, input.size());
        assertEquals(8, uniqueRevisions(input).size());
        assertEquals(5, latest.size());
        assertEquals(2, latest.get(
                new BusinessKey("T1", "O-101")).version());

        assertEquals(Status.CANCELLED, latest.get(
                new BusinessKey("T1", "O-102")).status());

        assertEquals(Map.of(
                "T1", new Summary(3, 230000),
                "T2", new Summary(1, 30000)),
                paidByTenant(latest));
    }

    @Test
    void replayAndReorderingDoNotChangeSnapshot() {
        Map<BusinessKey, OrderRevision> expected =
                latestByBusinessKey(sampleInput());

        List<OrderRevision> replay = new ArrayList<>(sampleInput());
        Collections.reverse(replay);
        replay.addAll(sampleInput()); // Replay all revisions.

        Map<BusinessKey, OrderRevision> actual =
                latestByBusinessKey(replay);

        assertEquals(expected, actual);
        assertEquals(paidByTenant(expected), paidByTenant(actual));
    }

    @Test
    void olderRevisionDoesNotOverrideNewerRevision() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "O-200", 8, Status.PAID, 5000),
                new OrderRevision("T1", "O-200", 2, Status.PENDING, 5000));

        OrderRevision latest = latestByBusinessKey(input)
                .get(new BusinessKey("T1", "O-200"));

        assertEquals(8, latest.version());
        assertEquals(Status.PAID, latest.status());
    }

    @Test
    void detectsDifferentPayloadForSameBusinessKeyAndVersion() {
        List<OrderRevision> conflict = List.of(
                new OrderRevision("T1", "O-200", 3, Status.PAID, 5000),
                new OrderRevision("T1", "O-200", 3, Status.PAID, 9000));

        assertThrows(IllegalStateException.class,
                () -> latestByBusinessKey(conflict));
    }

    @Test
    void sameOrderIdInDifferentTenantsRemainsSeparate() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "SAME", 1, Status.PAID, 7000),
                new OrderRevision("T2", "SAME", 1, Status.PAID, 4000));

        assertEquals(2, latestByBusinessKey(input).size());
    }

    @Test
    void repeatedNewCancellationStillRemovesOldPaidRevision() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "O-300", 1, Status.PAID, 7000),
                new OrderRevision("T1", "O-300", 2, Status.CANCELLED, 7000),
                new OrderRevision("T1", "O-300", 2, Status.CANCELLED, 7000));

        assertEquals(Map.of(), paidByTenant(latestByBusinessKey(input)));
    }
}
~~~

An expanded test suite should randomly generate valid revision sets, add duplicates, shuffle order, and split batches into multiple chunks. For **the same conflict-free revision set**, outputs must match:

~~~text
latest(S) == latest(shuffle(S + copiesOf(S)))
aggregate(latest(S)) == aggregate(latest(shuffle(S + copiesOf(S))))
~~~

If a revision conflict occurs, the algorithm must report the conflict per policy rather than **picking a random payload**. This differs from normal replays and warrants a separate data-quality alert.

These tests verify pure batch function semantics; they do not replace integration tests for concurrent upserts, checkpoints/offsets, transactions, windows, sink write failures, or crash recovery.

## 7. From Batch to Streaming: What State Must Be Kept?

In batch, we can read the full set of revisions and select the latest. In streaming, the pipeline updates incrementally as each message arrives:

~~~text
Receive revision R of businessKey K
    |
    v
Validate + normalize R
    |
    v
Read committed state latest[K]
    |
    +-- K absent --> attempt to commit R as latest
    |
    +-- R.version > latest.version --> attempt to update latest with R
    |
    +-- R.version = latest.version:
    |       identical payload --> drop replay
    |       different payload --> report conflict
    |
    +-- R.version < latest.version --> do not downgrade latest
~~~

Every successful update must use an **atomic** mechanism or transaction: if workers receive the same key across partitions/instances, separate check-then-write operations cause races. When source order is not guaranteed per key, still enforce compare-and-set or a `version` condition at the sink rather than relying on "last arrival wins."

### 7.1. Latest-Only State vs. Revision Log

| State storage option | Benefits | Limitations |
| --- | --- | --- |
| Only `latest[K] = (version, payload)` | Low memory; sufficient to block lower versions and replays of the latest version | Cannot compare payloads of older revisions already evicted |
| Store `revisionKey → fingerprint/payload` with TTL | Detects multi-revision conflicts within retention window | Uses more memory and needs explicit TTL/replay contracts |
| Durable revision log + latest snapshot | Auditable, detects historical conflicts, rebuilds snapshots | Higher storage/query cost, requires transactional consistency |
| Periodic snapshots of normalized input | Easy to recompute final output and reconcile | Batch latency; must control cut-offs and partition completeness |

Choose storage based on requirements: whether only current state is needed for reporting, or change history is needed for auditing and detecting invalid mutations.

### 7.2. TTL, Watermarks, and Late Data

You cannot arbitrarily expire `latest[K]` after 15 minutes if a producer might replay v1 of an order a day later: once state expires, the old record risks being treated as a brand-new order. Set TTLs only with **guarantees on lateness, replay/retention horizon, and business-key lifecycle**, or back it with another durable store that blocks old revisions.

Watermarks govern **event-time** completeness of windows; they **do not make business versions monotonically ordered**. If a report tracks daily revenue, clarify whether a new revision of an order from a prior day may amend a closed window. When corrections are allowed, aggregate adjustments must reflect the old-to-new state delta rather than re-adding the entire value.

### 7.3. Backpressure and Replay

If a sink slows down, queues grow and consumers retry, potentially increasing duplicate deliveries. Pipelines should bound concurrency, retry with backoff, persist checkpoints/offsets **after the designed durable boundary**, and monitor lag + duplicate counts. Never equate "message read" with "successfully committed to sink."

A process restart may redeliver unacknowledged messages. To keep final outputs stable, state sources and sink updates must coordinate via transactions or idempotent upserts; an in-JVM `HashMap` loses all state on restart.

## 8. Version-Safe Sink Writes

With PostgreSQL, a snapshot table can enforce **one state per business key**:

~~~sql
CREATE TABLE latest_orders (
    tenant_id  TEXT   NOT NULL,
    order_id   TEXT   NOT NULL,
    version    BIGINT NOT NULL CHECK (version > 0),
    status     TEXT   NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd >= 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

A conditional upsert replaces state only when the incoming version exceeds the current version:

~~~sql
INSERT INTO latest_orders (
    tenant_id, order_id, version, status, amount_vnd
) VALUES (
    :tenant_id, :order_id, :version, :status, :amount_vnd
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_vnd = EXCLUDED.amount_vnd
WHERE latest_orders.version < EXCLUDED.version;
~~~

`:name` tokens are **illustrative placeholders**; in JDBC implementations, use `PreparedStatement` parameters (`?`) or framework bind syntax—never concatenate input into SQL strings.

Upsert behavior:

- Newer version: updates once, regardless of arrival order.
- Older version: does not overwrite newer state.
- Same version: no write; prevents double-counting on retries.

**Important limitation:** this SQL **does not distinguish** an identical-payload replay from a same-version **different-payload** record: neither triggers an update. To enforce conflict detection, compare against stored state and/or write a **revision log** keyed uniquely by `(tenant_id, order_id, version)` checking payload/fingerprint consistency inside the transaction. Never rely on a standalone `ON CONFLICT DO NOTHING` and claim invalid mutations are detected.

### 8.1. Do Not Increment Aggregate Tables Directly on Upsert

Running this after every message:

~~~sql
UPDATE tenant_totals
SET total_paid_vnd = total_paid_vnd + :incoming_amount
WHERE tenant_id = :tenant_id;
~~~

causes replays of the same revision to inflate totals. Nor can you compute deltas from the snapshot after overwriting it, because the old state needed for the delta may be gone.

Two safer approaches:

1. **Recompute aggregates from `latest_orders`** when building reports, views/materialized views, or snapshot batches. For stable inputs, the output is a pure function of latest state.
2. **Incremental delta updates inside a transaction:** lock the latest row, compare revision and payload, compute the old contribution (e.g., PAID 80.000) and new contribution (CANCELLED → 0), and apply `newContribution - oldContribution` exactly once only if updating `latest` actually succeeded.

When writing to a DB and publishing events to a broker together, use a transactional outbox and appropriate idempotency keys; the outbox alone does not guarantee external consumers avoid duplicate side effects. Test these decisions under crashes at commit/ACK boundaries, especially in multi-worker streaming.

### 8.2. Concurrent Execution

Two workers may concurrently receive v7 and v8. If both read `latest=v6` and execute unconditional writes, v7 could write **after** v8 and regress the version. With `WHERE latest_orders.version < EXCLUDED.version`, the database evaluates the update against the locked current row, preventing older versions from replacing newer ones. Also verify transaction isolation, constraints, deadlock/timeout retries, and conflict detection to complete the contract.

## 9. Common Bugs and How to Spot Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `distinct()` then summing all records | Sums multiple revisions of the same order | Pick latest per business key before aggregating |
| Deduplicating only by `orderId` | Mixes orders across tenants | Use composite key `(tenantId, orderId)` |
| Picking record with latest `receivedAt` | Replayed old revisions can beat new ones | Use source-contract monotonic version |
| Filtering `PAID` before picking latest | Retains revenue for cancelled orders | Pick latest first, then filter `PAID` |
| "Last write wins" on same key + version, different payload | Outcome depends on arrival order, hiding source bugs | Reject/quarantine or follow formal resolution contract |
| Arbitrary TTL state eviction | Late older records look brand new | Tie TTL to replay horizon and durable snapshots |
| Updating totals with `total = total + amount` per message | Redelivery inflates revenue | Recompute or transactional delta exactly once |
| Keeping `HashMap` only in process memory | Restarts lose dedup state | Durable state/DB, checkpoint, and idempotent sink |
| Using `double` for money | Rounding errors in aggregations | Use smallest integer unit or `BigDecimal` |
| Testing only ordered batches | Misses replay, out-of-order bugs | Test permutations, replays, conflicts, and concurrency |

Also clarify whether **versions must be sequential** (v1, v2, v3) or merely **monotonically increasing** (v1 → v4). Selecting `max` requires only monotonic increase; if the business forbids missing versions, add gap detection. If an order can be deleted and recreated with the same `orderId`, enforce a **generation/epoch** rule or ensure versions continue increasing so keys are not improperly reused across lifecycles.

## 10. Operational Observability and Reconciliation

Suggested metrics:

- `source_rows_total`: total rows received, including duplicates.
- `unique_revisions_total`: unique revisions accepted within the measurement scope.
- `replay_dropped_total`: exact duplicate rows dropped.
- `stale_revision_total`: incoming revisions older than stored latest.
- `revision_conflict_total`: detections of same revision key with differing payloads.
- `latest_update_total`: times `latest` was replaced by a higher version.
- `sink_upsert_error_total`, `checkpoint_age_seconds`, `consumer_lag`: write errors, checkpoint staleness, and backlog.

Metric names are suggestions only. Distinguish **delivery attempts** from **unique business entities**; rising attempt metrics after replays are not necessarily errors, whereas rising target revenue/counts are. Never attach high-cardinality `orderId`, `tenantId`, or sensitive values as unbounded metric labels; keep correlation IDs in access-controlled logs.

When exporting results by tenant or day, reconcile business-key count in `latest`, `PAID` count, total amount, `CANCELLED` count, and conflicts against the source at the same cut-off. On mismatches, check key normalization, versions, late revisions, sink state, and batch/stream completeness.

## 11. Extending into an Assessed Practice Assignment

### Implementation Requirements

1. Create `OrderRevision` and keys as shown; reject blank keys, invalid versions, and negative amounts.
2. Ingest the nine-row dataset and use the Stream API to build the unique revision set; detect conflicts.
3. Select the highest-version record for each `(tenantId, orderId)` independent of input order.
4. Aggregate PAID order counts and PAID totals per tenant. Reconcile exact figures: T1=3 orders/230.000 VND, T2=1 order/30.000 VND.
5. Add a v3 revision cancelling O-101, proving T1's total drops by 120.000 VND after recomputing `latest`; replaying v3 must not subtract it a second time.
6. Test `shuffle`, duplicates, and conflicts; verify each behaves per contract.
7. Describe how to implement a version-guarded DB upsert, recover state after restarts, and avoid double-updating totals on retries.

### Extension Scenarios

**Scenario A – Two sources with incompatible ordering.** A CDC source uses an internal sequence number while an API source sends `updatedAt`. You cannot compare both fields directly to decide which is newer. Propose an *authoritative source* or unified version/sequence definition and explain how concurrent updates are handled.

**Scenario B – Late events after window close.** An order is paid on day D and cancelled on day D+2. Should day D metrics stay frozen at the close snapshot or be amended? Document the business contract before choosing watermarks, state retention, and correction publication.

**Scenario C – Optimizing large batches.** With millions of updates, `Collectors.toMap` holds too much data in RAM. Propose partitioning by business key, external sort/merge, database staging with a unique revision key, or distributed keyed processing. Explain conflict handling, memory/backpressure, and reconciliation.

**Scenario D – Race testing.** Create two concurrent writers updating the same order with versions 7 and 8; confirm the DB always retains version 8. Then send another version 8 with a different payload: require conflict detection rather than treating it as a normal replay.

### Completion Criteria

| Criterion | Observable outcome |
| --- | --- |
| Right key | Two tenants sharing an `orderId` remain two distinct orders |
| Right version | Each business key keeps the highest version even on reordered input |
| Right replay | Duplicates do not increase order counts or revenue |
| Right conflict | Same key + version with differing payload raises error / quarantines |
| Right cancellation | Latest=CANCELLED no longer contributes to PAID counts |
| Right aggregation | Sample dataset yields 4 PAID orders and 260.000 VND total |
| Right recovery | Durable state plan, idempotent sink, and retry tests present |
| Right observability | Metrics/reconciliation track duplicates, stale, conflicts, and sink errors |

**Expected outcome:** Learners can implement and explain a deduplication pipeline based on **business key + version**, test invariance under replays and reordering, and specify the additional guarantees needed when moving to streaming or distributed processing.
