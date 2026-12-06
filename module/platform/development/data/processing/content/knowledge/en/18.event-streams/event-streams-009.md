# Reference Data Changing While a Stream Is Running

In **DATA_PROCESSING**, an event stream often needs **enrichment** with reference data: looking up product prices when orders arrive, finding customer membership tiers, mapping devices to regions, reading exchange rates at payment time, or fetching active rules for an event type. In finite batch jobs, designers can pin a single finalized reference snapshot. In **continuous streaming**, reference data can change **right while** events are being processed.

This is not just a cache-refresh problem. The same event can produce **two different outputs** depending on whether you look up the latest reference value, the value effective at the event's occurrence time, or the value the system **already knew when closing a report**. When reference updates arrive late, retroactively, or delete entries, the pipeline must also decide whether to **preserve, update, retract, or recompute** published results.

This lesson in the **Event Streams** chapter guides managing dynamic reference data across normalization, filtering, transformation, joins, grouping, and aggregation using **Java Collections and Stream API**, while addressing time axes, state, watermarks, CDC, backpressure, checkpoints, replays, and correctness across batch, micro-batch, and distributed systems.

## 1. Running Example: Prices Changing Mid-Stream

Suppose we must attach **the unit price effective when an order was placed**. Times shown are Vietnam local time on the same day:

| Reference | Effective From | Price P1 | Time System Learned It |
|---|---|---:|---|
| Initial price | 10:00 | 100 | 10:00 |
| Price increase | 10:05 | 120 | 10:05 |
| Retroactive fix | **10:02** | **110** | **10:08** |

Order events:

| Event | Event time | Consumer receipt time | Quantity |
|---|---|---|---:|
| O1 | 10:03 | 10:06 | 2 |
| O2 | 10:06 | 10:06 | 1 |

If a worker at 10:06 grabs only **current price = 120**, it calculates O1 as 240. Yet under history **effective at event time** before the retroactive fix arrived, O1 uses price 100 for a total of 200. O2 uses price 120 for 120.

At 10:08, the source publishes a correction effective **from 10:02**. If business policy allows historical updates, O1 must be **corrected from 200 to 220**, while O2 stays 120. If the report closed on "what was known at 10:06," the 200 figure in that older report version may stay **unchanged**, while a new **adjusted** report version publishes 220.

You cannot judge 200 vs. 220 right or wrong from numbers alone; you must know **valid time, knowledge time, data versions, and report-finalization policies**.

### Four Time Axes Involved

~~~text
10:00       10:02      10:03      10:05    10:06       10:08
 |------------|----------|----------|--------|-----------|
 Price 100               O1        Price 120 Process O1 Learn fix
                                   O2       + O2       price 110
       \_______________________________________/
           Retroactive fix applies to [10:02,10:05)

Event time     : when the order actually occurred
Valid time     : when the price is effective in business terms
Knowledge time : when the source/system recorded that price version
Processing time: when the consumer actually processes the event
~~~

**First conclusion:** a reference change is a separate input stream to the pipeline, not merely an arbitrary overwrite into a Map.

## 2. Three Enrichment Semantics to Distinguish

| Semantics | Reference Selected By | Use Case | Risk |
|---|---|---|---|
| **Latest-at-processing-time** | Whatever worker sees at lookup time | Displaying current product names | Replaying the same fact later can yield different output |
| **Valid-time as-of** | Version effective at `fact.occurredAt` | Price when order was created, rules at transaction time | Needs history; retroactive edits may demand corrections |
| **As-known-at snapshot** | History known before a specific cutoff/version | Reproducing closed reports, auditing "what did we know then?" | Needs history indexed by knowledge time |

**Latest-at-processing-time** does not turn into a temporal join merely because the source table streams updates. A `Map<ProductKey,Price>` storing only the latest price cannot determine what price applied in the past.

**Valid-time as-of** answers: "Per currently known history, which price was effective when the order was created?" **As-known-at** additionally answers: "When closing the report, which historical versions did the system know?" Financial reports often need both dimensions.

### Minimum Contract Before Choosing an Architecture

- **Correlation key:** `(tenantId,productId)` or only `productId`? Are IDs globally unique?
- **Lookup time:** `occurredAt`, `ingestedAt`, `processingTime`, or snapshot cutoff?
- **Retroactive edit window:** How far into the past can sources revise effective values?
- **Cardinality:** Can a fact match 0, 1, or multiple references?
- **Finality:** When is output `PROVISIONAL` vs. `FINAL`?
- **Missing ref:** Wait, quarantine, leave unmatched, labeled fallback, or reject?
- **On reference change:** Update output, emit correction, publish new report version, or keep unchanged?
- **Checkpoints/replay:** Which positions, versions, and results must persist for duplicate-free reprocessing?

No single policy fits every case. Product display names may permit latest lookup; billing prices normally demand historical tracking and strict auditing.

## 3. Reference Data Has Varying Volatility

| Category | Examples | Typical Implementation |
|---|---|---|
| Nearly immutable | Units of measure or country codes | Versioned snapshots, planned upgrades |
| Slowly changing (*SCD*) | Product names, customer tiers | Cache/CDC, valid-time history |
| Frequently changing | Device status, spend limits | Keyed state/CDC, freshness SLAs |
| Time-sensitive | FX rates, pricing, fraud rules | Event-time semantics, versions, audit |
| Deletable | Deactivated customers/products | Tombstones, effective windows, retention policies |

Distinguish **display attribute changes** from **calculation-impacting changes**. If a product name changes, many reports simply update the label. If a unit price changes retroactively, previously calculated figures and aggregates may require revision.

Never use the same cache TTL for static catalogs, live inventory, and transaction pricing. Correctness depends directly on reference freshness and business meaning.

## 4. Join Keys and Tenant Boundaries Must Be Exact

Fact and price reference structures:

~~~text
Order:
  tenantId, productId, eventId, occurredAt, quantity

PriceReference:
  tenantId, productId, validFrom, validTo, price, revision
~~~

Matching entity condition:

~~~text
order.tenantId = price.tenantId
AND order.productId = price.productId
~~~

Temporal condition:

~~~text
price.validFrom <= order.occurredAt
AND (price.validTo is open OR order.occurredAt < price.validTo)
~~~

If `productId=P1` is unique only per tenant, omitting `tenantId` joins tenant A's orders with tenant B's price list—a serious data isolation breach, not merely wrong math.

Check:

1. Are keys normalized under a unified schema? Could casing/whitespace/encoding differ?
2. Are `null` or missing keys routed separately rather than grouped into one shared `null` bucket?
3. Can reference records have overlapping validity intervals?
4. Is **at most one** valid version found at lookup time?
5. If reference IDs are reused, do we need namespaces or entity lifecycles?

**Event ID** identifies an event to prevent replay duplication; reference keys are **entity keys**. Joining on event ID won't find references, while deduplicating on entity keys wipes valid updates.

## 5. Effective History with Half-Open Intervals

Before retroactive correction:

| SKU | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 10:00 | 10:05 | 100 |
| P1 | 10:05 | ∞ | 120 |

After receiving correction effective at 10:02:

| SKU | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 10:00 | 10:02 | 100 |
| P1 | 10:02 | 10:05 | 110 |
| P1 | 10:05 | ∞ | 120 |

Convention `[validFrom,validTo)` **includes the left endpoint and excludes the right**. Orders at exactly 10:02 use 110; orders at 10:05 use 120. Never use `"23:59:59.999"` for end-of-day/version bounds, as timestamps may carry microsecond or nanosecond precision.

### Edge Cases Needing Explicit Policies

| Scenario | Consequence | Handling |
|---|---|---|
| Overlapping versions | One fact matches two prices | Reject conflict or pick via audited policy |
| Validity gap | No price at event time | PENDING/UNMATCHED, never silently stretch old price |
| Two records share `validFrom` | Ambiguous without revision | Reliable version/tie-breaker |
| `validTo <= validFrom` | Inverted/empty interval | Validate; never swap endpoints silently |
| Retroactive fix | Processed facts change price | Correction/replay within horizon or pinned snapshot |
| Reference deleted | Active state changes | Tombstone and historical policy |
| Timestamp missing zone | Wrong temporal comparison | Use `Instant`/UTC or contracted zone |
| Schema change | Reader misparses payload | Schema versioning/migration |

**As-of does not mean storing infinite history.** If sources allow backdates up to 7 days and facts lag at most 2 days, retain history over the **actual horizon**; longer audits/backfills need archival stores or history lookups.

## 6. Valid Time and Knowledge Time Are Two Independent Axes

A retroactive fix arrives at 10:08 yet takes effect at 10:02. Hence think **bitemporally**:

- **Valid time:** price took business effect at 10:02.
- **Knowledge/system time:** the source recorded this historical version at 10:08 under a reliable commit/version protocol.

For O1 occurring at 10:03:

| Question | Answer |
|---|---:|
| At 10:06, what price did the system know was effective at 10:03? | 100 |
| Per latest history after the 10:08 edit, what was the price at 10:03? | 110 |
| Re-running a report closed at the 10:06 snapshot, which price? | 100, if contract demands reproducing old snapshots |
| Adjusted report at the 10:09 snapshot uses which price? | 110, if retroactive edits are accepted |

One way to represent bitemporal intervals:

~~~text
Valid [10:00,10:05), known [10:00,10:08) -> 100
Valid [10:05,+inf),  known [10:05,+inf)  -> 120

After the fix:
Valid [10:00,10:02), known [10:08,+inf) -> 100
Valid [10:02,10:05), known [10:08,+inf) -> 110
~~~

`known` timestamps should not be invented from worker CDC receipt time if the contract requires **source transaction commit time**: CDC can lag by seconds or minutes. When a DB lacks reliable ordered commit timestamps, use snapshot IDs, transaction log positions, or explicit versions.

## 7. Architectural Patterns for Dynamic Reference Data

| Pattern | Operation | Strength | Weakness |
|---|---|---|---|
| **Synchronous lookup** | Fact calls DB/API directly | Close to current source state at call time | Latency/QPS limits, timeouts, non-deterministic replay |
| **Async lookup** | Fires concurrent requests and awaits callbacks | Higher throughput under heavy I/O | In-flight/timeout limits, out-of-order, tricky checkpoints |
| **TTL/refresh cache** | Keeps worker Map, refreshes periodically | Fast, shields source load | Staleness, races, version skew across workers |
| **Broadcast reference state** | Pushes changes to all workers | Fast local lookups if small | RAM multiplied per worker, version synchronization |
| **CDC → keyed table** | Builds state from INSERT/UPDATE/DELETE | Tracks log changes, replayable | Bootstrap, retention, tombstones, state size |
| **Event-time temporal join** | Looks up version effective at event time | Suits historical transactions | Version storage, late/correction handling |
| **Version-pinned micro-batch** | Whole batch uses one ref snapshot | Reproducible per batch | Differs across batches; insufficient for as-of |

A **stream–table join** against latest state differs from a **temporal table join** over validity history. A **stream–stream interval join** differs yet again: retaining events from both sides over time bounds and managing state/windows. Calling all three "joins" hides vital semantic differences.

### When Should You Broadcast?

If a reference catalog is small and changes rarely, broadcasting to all workers avoids millions of DB queries. Yet a 100-million-customer table does not fit in every worker's RAM. Large references call for keyed state partitioned by reference key, external indexed stores, partition-aware lookups, or bounded caches.

Even when broadcasting, workers do not automatically observe a new revision at **the exact same processing instant**. Reports needing a consistent snapshot still require version pinning or explicit cutover barriers.

## 8. Cache TTL Is Not a Data Correctness Contract

Suppose:

~~~text
10:05:00  Source writes P1=120.
10:05:01  Worker A refreshes -> P1=120.
10:05:10  Worker B hasn't refreshed -> P1=100.
10:05:12  Two identical orders hit two workers.
~~~

If business tolerates slight staleness, tag `referenceAge` or `stale=true`. If billing demands consistent prices by snapshot/valid time, two workers computing different prices cannot both emit FINAL.

### Consistency Levels to Specify

| Level | Published Guarantee |
|---|---|
| **Best effort** | Uses whatever is available; may go stale on refresh failures |
| **Bounded staleness** | Reference is never older than a measured and enforced bound |
| **Version-pinned** | A run/window/batch uses one pinned reference snapshot/version |
| **Valid-time as-of** | Reference effective at event time; requires history |
| **As-known-at** | History known at a specific source snapshot/commit cutoff |
| **Transactional consistency** | Requires source/lookup/sink protocols meeting strict consistency |

**TTL controls only how long a cache keeps an entry**, not whether the source is up to date. Refreshing may hit a lagging replica or fail with timeouts and retain old entries. If stale-if-error is enabled, bound staleness, flag status, and surface anomalies.

### Mixed Versions Mid-Batch

A 10,000-order micro-batch running for 30 seconds might price the first 4,000 orders with v5 and the remaining 6,000 with v6 after a cache refresh. If one snapshot is required per batch, pin versions or read from snapshot transactions. If current-at-lookup is permitted, record **the exact version used on each fact** for replay and auditing.

## 9. Snapshot Bootstrap and CDC: Never Lose Boundary Changes

One way to maintain reference state is loading a table snapshot first and then consuming **Change Data Capture**.

~~~mermaid
flowchart TD
    A[Reference DB] --> B[Snapshot + log position]
    A --> C[CDC INSERT / UPDATE / DELETE]
    B --> D[Reference state store]
    C --> E[Validate key, schema, version]
    E --> D
    F[Fact stream] --> G[Validate / dedup fact]
    G --> H[Lookup per policy & time]
    D --> H
    H --> I[Enriched + reference provenance]
    I --> J[Upsert / retraction / audit sink]
    D --> K[Checkpoint ref state + CDC position]
    J --> L[Coordinated commit / checkpoint]
    K --> L
~~~

The diagram shows **components that must coordinate**, not an automatic atomic transaction supplied across everything by a framework.

### The Handoff Problem

**Taking a snapshot first and starting CDC later** drops updates occurring in between. Starting CDC earlier without a reconciliation protocol applies changes appearing in both snapshot and log twice.

A proper handoff protocol:

1. Capture a consistent snapshot tied to a **log position** or equivalent source marker.
2. Build baseline state and record the snapshot ID/version.
3. Start/resume CDC from the specified position so **no update gaps occur**.
4. Deduplicate/reconcile changes spanning both snapshot and log per protocol.
5. Checkpoint ref state and CDC position together recoverably.
6. Mark the reference `READY` only after bootstrap and catch-up reach the required mark.

A reference table that looks populated without verified handoff proof **cannot guarantee zero missed updates**.

### INSERT, UPDATE, DELETE, and Tombstones

- **INSERT:** creates a new key/version.
- **UPDATE:** changes attributes, adjusts validity intervals, or adds a version; clarify snapshot vs. delta semantics.
- **DELETE:** removes current state or records a tombstone, while possibly retaining history for older facts.
- **Schema change:** consumers must migrate/decode new types properly or fail cleanly.
- **Log compaction/retention:** older history may become un-replayable; pair with snapshots/archival.

CDC alone does not prevent downstream errors: wrong join keys, missing provenance, duplicate writes, or bad checkpoints still yield wrong numbers.

## 10. Reference Update Ordering Needs Reliable Revisions

Two change events can reach a worker out of order:

~~~text
Reference source:
  revision 7: P1.price=100
  revision 8: P1.price=120

Worker receives:
  revision 8 then revision 7
~~~

Naive `map.put(key, value)` overwrites revision 8 with revision 7.

When the source defines **increasing revisions per key or version slot**:

~~~text
incomingRevision > storedRevision -> apply
incomingRevision = storedRevision:
    same payload             -> replay no-op
    different payload        -> conflict/quarantine
incomingRevision < storedRevision -> stale, do not overwrite
~~~

This rule holds only if source-issued revisions **reflect the ordering that must be preserved**. Sequences allocated pre-commit can finish out of order. Timestamps across hosts can jump backward. Per-partition changelogs require checking exact source order/transaction/commit position semantics.

### Snapshot Updates Differ from Delta Updates

If revision 8 is a **full state** `{name,price,active}`, it can supersede revision 7 once trusted and complete. If revision 8 is a **delta** `price += 20`, skipping revision 7 corrupts the sum. Delta events generally require contiguous ordering or recovery from valid snapshots.

Multi-writer reference tables need a single source of truth and explicit conflict rules; `updated_at` alone creates no cross-service consensus.

## 11. Retroactive Updates Can Alter Already-Processed Facts

Suppose:

~~~text
Reference before fix:
  P1 [10:00,10:05) -> 100
  P1 [10:05,+inf)  -> 120

Reference after fix:
  P1 [10:00,10:02) -> 100
  P1 [10:02,10:05) -> 110
  P1 [10:05,+inf)  -> 120
~~~

Facts in `[10:02,10:05)` may need updates. Facts in `[10:05,+∞)` remain unaffected if nothing else changed.

To avoid scanning **every** fact on each update, maintain an index:

~~~text
Map<ProductKey, NavigableMap<Instant, List<FactReference>>>
            |                    |
            |                    +-- event-time range
            +-- (tenantId,productId)
~~~

Or index a state store/DB by `(tenantId,productId,occurredAt)`. When a reference changes, identify the **affected time range** and query only matching facts in that key and interval.

Updating a **hot reference key** such as a shared FX rate or bestselling SKU can trigger millions of corrections. Estimate fan-out, queue depth, storage, and sink throughput before allowing unbounded retroactive corrections.

The **allowed retroactive horizon** must be part of the contract; allowing infinite backdating while keeping facts for only 24 hours makes historical updates impossible to honor.

## 12. Java 17: Simulating Enrichment While References Change Mid-Stream

The example below can live in `DynamicReferenceEnrichmentDemo.java` and run with **Java 17** without streaming libraries. It keeps price history keyed by `(tenantId,productId)`, selects the latest version whose `validFrom` is not after `order.occurredAt`, and **detects outputs needing correction** when late price versions arrive.

**Example assumptions:**

- Prices apply from `validFrom` until the next version's `validFrom` for the same `ProductKey`. The example **does not** handle validity gaps, explicit `validTo`, or DELETEs.
- `revision` increments within the **same `(product,validFrom)` slot**, not a global CDC position.
- Order `eventId` is unique in the sample dataset; replays of the same ID must carry immutable content.
- Orders finding no price are **PENDING**, not final unmatched.
- The program holds all facts in RAM and prints corrections. Production needs state stores, indexes, TTLs, and idempotent/transactional sinks.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;

public final class DynamicReferenceEnrichmentDemo {

    record ProductKey(String tenantId, String productId) {
        ProductKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(productId, "productId");
            if (tenantId.isBlank() || productId.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record Order(
            String eventId, ProductKey product,
            Instant occurredAt, int quantity) {
        Order {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(product, "product");
            Objects.requireNonNull(occurredAt, "occurredAt");
            if (eventId.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record PriceChange(
            ProductKey product, Instant validFrom,
            long revision, BigDecimal unitPrice) {
        PriceChange {
            Objects.requireNonNull(product, "product");
            Objects.requireNonNull(validFrom, "validFrom");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (revision < 1 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid price change");
            }
        }
    }

    record Enriched(
            String eventId,
            String state,
            Optional<BigDecimal> total,
            Optional<Instant> priceValidFrom,
            Optional<Long> priceRevision) {}

    static final class PriceHistory {
        private final Map<ProductKey,
                NavigableMap<Instant, PriceChange>> history =
                new HashMap<>();

        // true if updated; false on identical replay or older revision.
        boolean apply(PriceChange incoming) {
            NavigableMap<Instant, PriceChange> timeline =
                    history.computeIfAbsent(
                            incoming.product(), key -> new TreeMap<>());

            PriceChange previous = timeline.get(incoming.validFrom());
            if (previous != null) {
                if (incoming.revision() < previous.revision()) {
                    return false;
                }
                if (incoming.revision() == previous.revision()) {
                    if (!incoming.equals(previous)) {
                        throw new IllegalStateException(
                                "Reference conflict: "
                                + incoming.product());
                    }
                    return false; // Replay of the same version.
                }
            }

            timeline.put(incoming.validFrom(), incoming);
            return true;
        }

        Optional<PriceChange> asOf(
                ProductKey product, Instant eventTime) {
            NavigableMap<Instant, PriceChange> timeline =
                    history.get(product);
            if (timeline == null) {
                return Optional.empty();
            }
            Map.Entry<Instant, PriceChange> entry =
                    timeline.floorEntry(eventTime);

            return entry == null
                    ? Optional.empty()
                    : Optional.of(entry.getValue());
        }
    }

    static final class EnrichmentService {
        private final PriceHistory reference = new PriceHistory();
        private final Map<String, Order> facts = new LinkedHashMap<>();
        private final Map<String, Enriched> results =
                new LinkedHashMap<>();

        private Enriched calculate(Order order) {
            Optional<PriceChange> matched = reference.asOf(
                    order.product(), order.occurredAt());

            if (matched.isEmpty()) {
                return new Enriched(
                        order.eventId(), "PENDING",
                        Optional.empty(), Optional.empty(),
                        Optional.empty());
            }

            PriceChange price = matched.orElseThrow();
            BigDecimal total = price.unitPrice()
                    .multiply(BigDecimal.valueOf(order.quantity()));

            return new Enriched(
                    order.eventId(), "MATCHED",
                    Optional.of(total),
                    Optional.of(price.validFrom()),
                    Optional.of(price.revision()));
        }

        void onOrder(Order order) {
            Order old = facts.putIfAbsent(order.eventId(), order);
            if (old != null) {
                if (!old.equals(order)) {
                    throw new IllegalStateException(
                            "Conflicting fact event ID: " + order.eventId());
                }
                System.out.println("FACT REPLAY " + order.eventId());
                return;
            }

            Enriched result = calculate(order);
            results.put(order.eventId(), result);
            System.out.println(
                    "FACT " + order.eventId() + " -> " + result);
        }

        void onReferenceChange(PriceChange change) {
            if (!reference.apply(change)) {
                System.out.println(
                        "REFERENCE REPLAY/OLD " + change.validFrom());
                return;
            }

            // Illustrates O(retained facts). Real systems need indexes
            // by product and affected event-time range.
            for (Order order : facts.values()) {
                if (!order.product().equals(change.product())) {
                    continue;
                }

                Enriched previous = results.get(order.eventId());
                Enriched current = calculate(order);
                if (!current.equals(previous)) {
                    results.put(order.eventId(), current);
                    System.out.println(
                            "CORRECT " + order.eventId() + ": "
                            + display(previous.total())
                            + " -> " + display(current.total()));
                }
            }
        }

        static String display(Optional<BigDecimal> amount) {
            return amount.map(BigDecimal::toPlainString)
                    .orElse("N/A");
        }

        Enriched get(String eventId) {
            return results.get(eventId);
        }
    }

    private static Instant at(String isoUtc) {
        return Instant.parse(isoUtc);
    }

    public static void main(String[] args) {
        // 03:xx UTC corresponds to 10:xx Asia/Ho_Chi_Minh.
        ProductKey key = new ProductKey("tenant-a", "P1");
        EnrichmentService service = new EnrichmentService();

        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:00:00Z"),
                1, new BigDecimal("100")));

        Order o1 = new Order(
                "O1", key, at("2026-11-29T03:03:00Z"), 2);
        service.onOrder(o1); // O1 = 200.

        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:05:00Z"),
                1, new BigDecimal("120")));

        service.onOrder(new Order(
                "O2", key, at("2026-11-29T03:06:00Z"), 1));
        // O2 = 120.

        // At 10:08, receive price version effective from 10:02.
        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:02:00Z"),
                1, new BigDecimal("110")));
        // CORRECT O1: 200 -> 220.

        // Revise the same validFrom with a higher revision.
        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:02:00Z"),
                2, new BigDecimal("115")));
        // CORRECT O1: 220 -> 230.

        // Redelivered event does not multiply output.
        service.onOrder(o1);

        System.out.println("FINAL O1=" + service.get("O1"));
        System.out.println("FINAL O2=" + service.get("O2"));
    }
}
~~~

Key output lines:

~~~text
CORRECT O1: 200 -> 220
CORRECT O1: 220 -> 230
FACT REPLAY O1
~~~

Final results: O1 uses price 115 for quantity 2, totaling **230**; O2 uses price 120 for quantity 1, totaling **120**.

### Read Technical Limitations Carefully

1. `floorEntry(eventTime)` works only when every price stays effective **contiguously until the next version starts**. If schemas include `validTo` and gaps, check `eventTime < validTo` rather than stretching old versions silently.
2. `revision` arbitrates only **updates sharing `validFrom`** in the example. It does not replace CDC commit ordering or provide bitemporal as-known-at semantics.
3. Two prices with the same revision yet differing payloads raise conflicts instead of arbitrary selection. With `BigDecimal`, `equals` checks scale; canonicalize if sources treat `100.0` and `100.00` as identical.
4. Storing all orders in `LinkedHashMap` and re-evaluating every SKU-matching fact fits only tiny demos. Unbounded streams need bounded state, indexes, and history retention policies.
5. The program runs **sequentially**. `HashMap` is not thread-safe across workers; production uses controlled state stores/transactions/upserts.
6. The demo lacks DELETEs, checkpoints, physical sources, and durable sinks. `println` output never proves exactly-once.
7. Reference updates can require revising outputs; if sinks only append `CORRECT` lines and downstream sums all rows, totals break. Use **result keys, revisions, and retractions/upserts**.
8. Records lacking a matching price are marked `PENDING`; define completion, timeout, or quarantine rules instead of holding indefinitely.

## 13. SQL: Validity Joins and As-Known-At Snapshots

History can be stored in a `product_price_versions` table with non-overlapping validity ranges per product.

~~~sql
SELECT
    o.order_id,
    o.tenant_id,
    o.product_id,
    o.occurred_at,
    o.quantity,
    p.unit_price,
    o.quantity * p.unit_price AS total_amount
FROM orders AS o
LEFT JOIN product_price_versions AS p
  ON p.tenant_id = o.tenant_id
 AND p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (
      p.valid_to IS NULL
      OR o.occurred_at < p.valid_to
 );
~~~

This SQL assumes `valid_to IS NULL` means **unbounded end validity** by contract. If the reference table contains overlapping intervals, one order generates **two rows** and inflates revenue. Enforce data constraints or resolve conflicts—never mask with `DISTINCT`.

To query "price at event time **as the source knew it at cutoff**," a bitemporal table can include `system_from/system_to`:

~~~sql
SELECT o.order_id, p.unit_price
FROM orders AS o
LEFT JOIN product_price_bitemporal AS p
  ON p.tenant_id = o.tenant_id
 AND p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (p.valid_to IS NULL
      OR o.occurred_at < p.valid_to)
 AND p.system_from <= :as_known_at
 AND (p.system_to IS NULL
      OR :as_known_at < p.system_to);
~~~

This is a **conceptual SQL pattern with named parameters**. Real databases vary in system-versioning support, transaction isolation, and timestamp types. `system_from/system_to` must reflect **consistent recorded history**, not app-assigned pre-commit timestamps.

### When Query by Snapshot ID?

If a DB/CDC source provides recoverable snapshot tokens or log positions, tie outputs to versions rather than converting everything to timestamps. This helps when transactions commit at coarse timestamp resolution or replays must read one immutable snapshot.

Whether using SQL or Java, verify **grain**: each valid fact should match at most one price under one-best/versioned lookup rules. If cardinality > 1, fail or resolve conflicts before aggregating.

## 14. Retractions and Corrections: Never Double-Add New Values

Suppose previously published results show:

~~~text
O1 -> VN, total=200
VN current total = 200
~~~

A new reference changes O1 to 220. Adding 220 directly is **wrong**:

~~~text
VN = 200 + 220 = 420   // Counts O1 twice.
~~~

**Right** for latest-state aggregation:

~~~text
VN = 200 - 200 + 220 = 220
~~~

If a reference change **moves a fact's group**—e.g., customer region shifts VN → SG—subtract from VN and add to SG. If deleting a reference invalidates a fact, define whether to retract its contribution or retain valid-time history.

| Sink Type | How Corrections Apply | Condition |
|---|---|---|
| **Upsert table** | `(eventId,policyVersion) → current enriched value` | Result revisions must not regress |
| **Changelog** | Emit `RETRACT old` and `ADD new` | Preserve order/transactions, idempotent |
| **Snapshot/partition recompute** | Replace table by period or group | Atomic publish and consistent snapshots |
| **Append-only audit** | Append correction event referencing old record | Readers interpret deltas/revisions instead of summing all rows |
| **Versioned reports** | Finalize v1, publish revised v2 | Never mix two versions in one sum |

### Provenance in Outputs

~~~json
{
  "factEventId": "O1",
  "tenantId": "tenant-a",
  "productId": "P1",
  "factOccurredAt": "2026-11-29T03:03:00Z",
  "quantity": 2,
  "unitPrice": "110",
  "amount": "220",
  "referenceValidFrom": "2026-11-29T03:02:00Z",
  "referenceRevision": 1,
  "referenceSnapshotId": "pricing-checkpoint-088",
  "joinPolicyVersion": "price-as-of-v2",
  "resultRevision": 2,
  "status": "MATCHED_PROVISIONAL"
}
~~~

This is an **example contract**, not a mandatory standard format. Retain `factEventId`, reference key, effective time, ref version/position, policy version, and result revision so any output value is explainable on replay. `resultRevision` must increment **per fact key**, never copied blindly from `referenceRevision`.

If a fact revises v2 then v3 consecutively, the sink must never let a delayed v2 correction overwrite v3. Use conditional upserts on revision or proper transaction/ordering controls.

## 15. When Reference Is Absent: Distinguish PENDING, MISSING, and FAILED

A `Map.get(key)` returning null does not explain **why**.

| Scenario | Meaning | Policy-Dependent Action |
|---|---|---|
| Reference snapshot not yet bootstrapped | Insufficient data to look up | PENDING/NOT_READY, wait or apply backpressure |
| Key absent in finalized snapshot | Likely genuinely nonexistent | UNMATCHED or quarantine |
| No version at event time | Possible gap or delayed update | PENDING or conditional unmatched |
| API returns HTTP 503/timeout | Cannot verify key existence | Retry/fail; never treat as missing |
| Expired cache | Stale copy exists without required freshness | Labeled STALE, fail closed, or retry |
| Key exists yet price is null | Data/unknown-value error | INVALID_REFERENCE; never coerce to 0 |
| Reference deleted | Current record absent | Tombstone, historical handling per policy |
| Two versions both valid | Ambiguous/conflict | Reject or arbitrate with evidence |
| Correction past horizon | Data no longer available to recompute | Side output, backfill/audit |

A payment system must never default price to 0 simply because CDC hasn't arrived. A display-name service might fall back to `"Unknown name"`, provided policy logs it and never confuses it with an empty string.

**No reference** differs from **reference with null attribute**; **lookup failure** differs from **lookup miss**; **no value** differs from **zero value**.

## 16. Fact Watermarks and Reference Progress Are Independent

A streaming join can receive facts up to event time 10:10 while the reference consumer has applied CDC only up to 10:04.

~~~text
Fact stream       : watermark/event-time progress ≈ 10:10
Reference CDC     : applied source up to 10:04
Fact at 10:08     : needs price version starting 10:05
~~~

Without knowing the update effective at 10:05, a worker can pick the wrong price. **A fact watermark does not prove reference completeness.** Conversely, CDC lag=0 does not prove sources won't send future retroactive edits.

Distinguish:

1. **Fact event-time watermark:** fact occurrence progress under out-of-order rules.
2. **Reference log position:** how far reference updates have safely applied.
3. **Knowledge of valid time:** do we hold complete validity history up to a point?
4. **Result finality:** until when can outputs change under the contract?

### Two Finalization Models

**Snapshot-pinned:** results are final **for a specific reference snapshot/version and policy**. Post-cutoff updates do not alter old runs; revisions issue new report versions.

**Late-correction horizon:** allows output updates within a span, e.g., 7 days; later edits route to audit/backfill. Calling results `FINAL` requires defining exceptions for edits past that horizon and publishing finalized reports cleanly.

If sources can backdate infinitely while sinks drop older facts, **no simple watermark** can prove zero future corrections.

## 17. Checkpoints Must Tie Facts, References, State, and Sinks Together

Enrichment tracks at least two source progress streams:

~~~text
Fact source:
  orders/P0 nextOffset=4800
  orders/P1 nextOffset=5190

Reference source:
  pricing-CDC logPosition=LSN-8891

State:
  referenceStateCheckpoint=R-218
  factDedupCheckpoint=D-217
  resultStateCheckpoint=J-217

Sink:
  outputCommitCheckpoint=C-217
~~~

Numbers are illustrative; frameworks may unify all into one consistent checkpoint, or require coordination protocols across separate stores.

### Two Crash Scenarios

| Failure | Consequence Without Design | Solution |
|---|---|---|
| Sink wrote correction, checkpoint failed | Replay re-writes correction → double-counting | Idempotent result key/revision or transaction |
| Checkpoint advanced, sink missed correction | Restart skips change → missing output | Coordinated commits, durable staging/outbox |

Checkpointing **only fact read positions** fails if reference state and CDC positions restore from incompatible versions. Replaying the same fact may see a different reference and emit wrong values.

Recoverable designs must:

- accurately restore reference state and history;
- restore fact dedup and published result/correction state;
- track checkpoints per source partition/cursor;
- coordinate output commits or enforce sink idempotency;
- manage ownership/fencing on worker rebalances;
- handle log retention expiration preventing replay.

Never say "exactly once" vaguely; specify **exact end-to-end boundaries** up to which sink and under what conditions.

## 18. Distributed Processing: Keyed State, Broadcast, and Rebalancing

Facts may partition by `orderId` to maintain order state, while prices partition by `productId`. To join, pick one approach:

1. **Repartition facts** by `(tenantId,productId)` at the enrichment stage to reach the price owner.
2. **Broadcast reference** to fact workers—suited for small data.
3. **External lookup/state store** by reference key, with cache/freshness bounds and transactions.

If worker A held P1 revision 8 and post-rebalance worker B takes P1 while restoring only revision 7, B enriches wrongly. Migrate/restore **prices, history, pending facts, correction indexes, watermarks/timers, and CDC positions** from aligned checkpoints.

### Zombie Workers and Fencing

Worker A may lose broker connectivity yet still write to the sink. Worker B takes over the partition and writes too. A new group assignment does not stop A from hitting an external database. Use generations/epochs, leases, transactions, or conditional writes so two owners never commit conflicting states concurrently.

### Hot Reference Keys

A shared reference entry can match millions of facts. A retroactive update causes:

~~~text
affectedFacts = count(facts of changed key within changed valid-time)
correctionWrites ≈ affectedFacts × outputFanoutPerFact
~~~

This is an estimation model. Chunk corrections, use time indexes, rate limits, bounded queues, partition rebuilds, or staging + atomic publish. Never drop corrections under overload and still publish totals as complete.

## 19. State Retention, TTL, and Resources

A `Map<ProductKey,NavigableMap<Instant,PriceVersion>>` keeping every version forever grows unboundedly on live streams. Beyond reference history, pipelines may also need raw facts to recompute outputs.

| Approach | Benefit | Limitation |
|---|---|---|
| Keep latest only | Tiny state | Cannot answer historical event-time as-of queries |
| Keep N days | Bounded memory | Events/backfills older than N days fail lookup |
| Keep by watermark/horizon | Fits event-time corrections | Must bound lateness of **both facts and refs** |
| Archive old versions | Shrinks hot state | Historical lookups incur higher latency |
| Periodic immutable snapshots | Easy replay/audit | Storage cost, snapshot/CDC handoff management |
| Index by key/time | Fast lookup of impacted facts | Index update/storage overhead |
| Recompute partitions from source | Minimizes real-time state | Higher I/O and correction latency |

Never size TTL to a 5-minute tumbling window if business permits reference edits after a week. Conversely, keeping years of facts in Java heap spikes cost and risks `OutOfMemoryError`.

### Backpressure Across Both Streams

- **Fast facts, slow refs:** PENDING facts swell.
- **Fast refs, slow facts:** history and snapshot state swell.
- **High fan-out ref updates:** correction backlogs, CPU, and sink writes spike.
- **Slow sink:** checkpoints stall, offset lag rises, logs risk hitting retention.

Monitor state entries/bytes, pending queues, CDC lag, checkpoint duration, and sink throughput. Use bounded queues, in-flight limits, retries/backoff, disk spill, or proper stores. Never silently drop facts or ref updates when RAM runs low.

## 20. References from External APIs

Not every reference source offers CDC. Systems often call APIs for customer tiers, device info, or FX rates.

| Response | Meaning | Action |
|---|---|---|
| HTTP 200, versioned record | Lookup succeeded | Enrich, record provenance |
| HTTP 404 per contract | Key absent in queried scope | UNMATCHED or quarantine |
| HTTP 200, invalid schema | Malformed data | Reject/quarantine |
| HTTP 429/503 or timeout | Unknown if key exists | Retry/circuit breaker, PENDING/FAILED |
| Authorization error | Denied lookup access | Fail/alert; never bypass |
| Cache expired + refresh fails | Only stale copy left | Stale-if-error **only if policy permits** |
| Different response on replay | Unpinned version/snapshot | Non-reproducible; add version pinning/audit |

For async lookups, bound in-flight requests, timeouts, and buffers; out-of-order responses must not overwrite newer results with older ones. An API returning **only latest state** cannot supply valid-time history for last week's facts on its own.

## 21. How Batch, Micro-Batch, and Streaming Differ

**Batch:** pins fact and reference snapshots, joins/aggregates under one version, writes a manifest, and commits. If references change mid-run, the batch remains consistent with its chosen snapshot. Historical fixes require re-running or publishing a new report version.

**Micro-batch:** can pin ref versions per offset batch, yet consecutive batches can use different versions. One **event-time window** can span multiple micro-batches, so per-batch pinning **is insufficient** if business requires uniform valid-time history.

**Continuous streaming:** facts and references advance independently; consumers decide pending timeouts, provisional/final emission rules, retroactive edits, and state retention.

| Question | Batch | Micro-batch | Streaming |
|---|---|---|---|
| Input scope | Finite snapshot | Per-batch offset range | Continuous source |
| Reference consistency | Pinned per run | Pinned per batch if policy allows | State/version/corrections |
| Late events | Backfill/re-run | May arrive in later batch | Watermarks/late handling |
| Ref changes mid-compute | Snapshot frozen | Controlled swap between batches | Apply updates/corrections |
| Recovery | Run manifest/checkpoint | Per-batch checkpoint | Coordinated fact/ref/state/sink checkpoints |
| Primary risk | Mismatched snapshots | Mixed versions within window | Out-of-order, backlog, and fan-out |

**Chunks/micro-batches are not event-time windows.** One offset range spans many windows, and one window ingests from many batches.

## 22. Reconciling Both Facts and References

Counting joined records alone does not prove correctness. If every valid logical fact has exactly one current status:

~~~text
uniqueValidatedFacts
  = matchedCurrent
  + pendingCurrent
  + unmatchedFinalCurrent
  + failedOrQuarantinedCurrent
~~~

This invariant holds when statuses are **mutually exclusive at the same checkpoint**, after deduplicating/filtering invalid facts per contract. One fact having multiple output revisions still counts **once** in current state.

For latest-state aggregation:

~~~text
aggregate(group)
  = sum(currentContribution(eventId, group))
    for all unique eventId with valid current contribution
~~~

Never sum appended audit/correction rows. If a fact moves groups, retract the old group before or in the same transaction as adding to the new group.

### Dimensions to Reconcile

1. **Facts:** input messages, unique event IDs, duplicates/conflicts, invalid records.
2. **References:** snapshot versions, CDC positions, applied updates, stale/replays, conflicts, DELETEs.
3. **Joins:** matched, pending, unmatched, stale, lookup failures.
4. **Corrections:** impacted facts, before/after values, committed vs. backlogged.
5. **Aggregates:** sum of active contributions per snapshot, zero double-counting.
6. **Provenance:** traceable fact source ID, ref version, validFrom, policy, and result revision for any output.

Consumer lag = 0 **does not prove** references are fresh, joins are right, or corrections finished writing.

## 23. Operational Metrics and Alerts

| Metric | Purpose |
|---|---|
| `reference_snapshot_ready` | Whether baseline bootstrap finished |
| `reference_cdc_lag_seconds` | Ref update lag behind source |
| `reference_changes_applied_total` | Accepted reference updates |
| `reference_conflicts_total` | Same slot/revision with differing payload |
| `reference_deletes_total` | Processed DELETEs/tombstones |
| `reference_cache_age_seconds` | Cache age |
| `reference_cache_hit_ratio` | Cache utilization |
| `reference_lookup_latency_seconds` | Lookup latency |
| `reference_lookup_failures_total{reason}` | Timeouts, schema, unavailable |
| `enrichment_pending_facts` | Facts awaiting references |
| `enrichment_unmatched_final_total` | Facts finalized without a reference |
| `enrichment_corrections_total` | Output update count |
| `enrichment_correction_backlog` | Uncommitted corrections |
| `enrichment_reference_stale_updates_total` | Older/replayed ref updates |
| `enrichment_state_bytes` | State footprint |
| `enrichment_checkpoint_age_seconds` | Age of last safe checkpoint |
| `enrichment_watermark_lag_seconds` | Event-time progress |
| `enrichment_sink_commit_errors_total` | Correction/output write failures |

Never use `eventId`, `productId`, or specific customer IDs as **metric labels** due to cardinality explosion. Use controlled logs/traces/audits when investigating individual records.

Alert when: CDC stops advancing while facts continue arriving; cache breaches freshness SLA; pending grows monotonically; correction fan-out exceeds budget; sink commits fail; checkpoints stall; or outputs are marked `FINAL` before reference bootstrap completes.

## 24. Mandatory Test Matrix

| Scenario | Data / Action | Expected Outcome |
|---|---|---|
| Fact before price hike | O1 10:03, new price 10:05 | Uses 10:00 price under as-of |
| Fact after price hike | O2 10:06 | Uses 10:05 price |
| Late-arriving event | O1 occurred 10:03, received 10:06 | Does not pick 10:06 latest when policy is valid-time |
| Exact boundary | Event at exactly 10:05 | Uses version starting 10:05 |
| Retroactive reference | At 10:08 publish ref validFrom 10:02 | Corrects O1; O2 unchanged |
| Higher revision | Same validFrom, revision 1 → 2 | Revision 2 replaces revision 1 |
| Late stale revision | Revision 1 after revision 2 | Does not overwrite newer version |
| Same revision, differing payload | Two prices sharing slot/revision | Conflict/quarantine |
| Fact replay | Same eventId, identical payload | Does not multiply results |
| Fact ID conflict | Same ID, differing quantity | Conflict |
| Unbootstrapped reference | Fact arrives before state ready | PENDING/NOT_READY |
| Nonexistent key | Finalized snapshot lacks product | Unmatched per contract |
| Lookup timeout | API returns 503 | Not treated as missing key |
| Stale cache | Worker A v2, worker B v1 | Meets version/freshness policy; cannot both claim FINAL if pinned |
| Multi-tenant | T1/P1, T2/P1 | No cross-tenant join |
| Overlapping validity | Two prices active simultaneously | Ambiguity detected |
| Validity gap | Fact lacks active version | Never stretches prior price silently |
| DELETE | Reference deleted | Tombstone/historical policy |
| CDC snapshot handoff | UPDATE between snapshot and log | Neither lost nor duplicated |
| Expired log retention | Consumer offline too long | Raises error, triggers resnapshot/backfill |
| Independent fact/ref progress | Two sources at different offsets | Per-source/partition checkpoints |
| Fast fact watermark | Facts at 10:10, ref still 10:04 | Does not finalize wrong results |
| Correction past horizon | Multi-month backdate | Audit/backfill, never silently dropped |
| Hot reference key | Update affects millions of facts | Bounded queue/backpressure |
| Crash after sink write | Replay correction | Totals not multiplied |
| Crash before sink commit | Checkpoint must not jump ahead | Corrections not lost |
| Rebalance/fencing | P1 switches worker | Proper ref/fact state restored |
| Empty fact set | Zero facts, ref updates arrive | No phantom facts emitted |
| Bitemporal replay | Closed before and after 10:08 | As-known-at differs per contract |
| Group-shifting aggregate | Ref moves region VN → SG | Retracts VN, adds SG |
| Schema change | Price/currency type evolves | Versioned validation/migration |

A strong test asserts **results, ref versions, pending/final states, corrections, and checkpoints**—never just final row counts.

## 25. Common Mistakes

1. **Using current reference values for past events** when contracts require as-of semantics.
2. **Equating latest stream–table joins with temporal historical joins.**
3. **Keeping only `Map<key, latest>`**, erasing history needed for late facts.
4. **Treating cache TTL as a freshness guarantee**, ignoring failed refreshes or replica lag.
5. **Using arrival order to order revisions** without an authoritative source sequence.
6. **Treating `updated_at` as an absolute commit sequence** despite concurrent transactions and clock skew.
7. **Mixing snapshot updates with delta updates** and dropping intermediate events.
8. **Skipping snapshot + CDC handoffs**, losing boundary updates during bootstrap.
9. **Ignoring DELETEs/tombstones**, keeping deleted references alive.
10. **Defaulting price to 0 on lookup misses.**
11. **Treating API timeouts as nonexistent keys.**
12. **Omitting tenant/namespace keys in joins**, causing cross-tenant leaks.
13. **Ignoring overlapping/gapped validity intervals**, multiplying or dropping figures.
14. **Marking results final before ref state catches up.**
15. **Using fact watermarks to assume reference CDC is caught up.**
16. **Retaining unbounded fact/ref history on the JVM heap.**
17. **Setting TTL shorter than the correction horizon.**
18. **Adding new values to aggregates** without retracting old values.
19. **Omitting ref version/provenance**, preventing reproducibility.
20. **Checkpointing facts and refs out of sync with sinks.**
21. **Leaving hot reference keys unguarded**, causing correction fan-out storms.
22. **Expecting historical reports and live dashboards to match** despite different snapshots/policies.
23. **Monitoring only consumer lag** while ignoring cache freshness and correction backlogs.
24. **Masking reference conflicts with DISTINCT** instead of fixing data.

## 26. Dynamic Reference Design Checklist

- [ ] Chosen **latest-at-processing-time**, **valid-time as-of**, or **as-known-at snapshot**.
- [ ] Join keys include tenant/source/entity, normalized under a clear schema.
- [ ] References carry versions/revisions and validFrom/validTo; overlaps controlled.
- [ ] Distinguished event time, valid time, processing time, knowledge time, and CDC/log positions.
- [ ] Defined source of truth, INSERT/UPDATE/DELETE rules, conflicts, replays, and backdates.
- [ ] Snapshot bootstrap + CDC handoff is reliable, with recovery when log retention expires.
- [ ] Caches define freshness SLAs, version pinning, invalidation, and refresh/lookup failure behavior.
- [ ] Facts arriving before references wait as PENDING/UNKNOWN per policy; never coerce missing/null to 0.
- [ ] Explicit PROVISIONAL/FINAL publication contract, late-correction horizon, and backfill path.
- [ ] State/indexes locate impacted facts efficiently on retroactive reference changes.
- [ ] Corrections use result revisions, upserts/retractions, or consistent rebuilds; zero double-counting.
- [ ] TTL/retention for ref history, facts, dedup, and results aligns with replay/audit needs.
- [ ] For distributed execution, chosen keyed/broadcast/external lookup with rebalance and fencing plans.
- [ ] Checkpoints coordinate fact positions, ref positions, state, and sink commits.
- [ ] Enforced queue/in-flight limits, backpressure, QPS caps, and correction fan-out throttling.
- [ ] Tested late facts, late references, backdates, DELETEs, CDC handoffs, crashes, timeouts, and multi-tenancy.
- [ ] Emitted metrics for ref freshness/versions, pending, corrections, state bytes, lag, and reconciliation diffs.
- [ ] Every output traces back to fact event ID, ref version, policy, event time, and commit/revision.

**Key takeaway:** Reference data **is not constant** in an event stream. Accurate enrichment must answer *which reference version, effective when, known by the system since when, and how far results may be revised*. In **DATA_PROCESSING**, reference histories, snapshots/CDC, event time, checkpoints, idempotent upserts/retractions, and end-to-end reconciliation work together so pipelines stay accurate as reference data evolves mid-flight across batch, micro-batch, or distributed streaming.
