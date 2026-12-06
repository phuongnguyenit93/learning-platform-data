# Choosing Deduplication Keys and Uniqueness Scope

> **Chapter:** Deduplication  
> **Module:** DATA_PROCESSING  
> **Goal:** Choose keys that identify events or entities according to business semantics; define uniqueness scope by tenant, source, entity, and time; distinguish redeliveries from updates; and design verifiable deduplication using Java Collections, Stream API, batch, streaming, and distributed processing.

A payment system may send the same message twice because it did not receive an acknowledgment from the consumer. An order may also be updated twice because the price changed or it was cancelled. These two cases **are not the same**: redeliveries must avoid repeated side effects, whereas valid updates must be applied according to a versioning policy.

If you deduplicate solely by **orderId**, a multi-line order can lose data. If you deduplicate solely by **eventId** without considering the tenant or originating system, two distinct events can be merged by mistake. If you keep **every eventId forever** in a `HashSet` over an unbounded stream, memory will grow without bound.

This lesson focuses on the most important question to ask before choosing a `Set`, `Map`, or state store: **Within what scope are two records considered duplicates, and why?**

## 1. First, Identify Which Kind of Duplicate You Want to Remove

In `DATA_PROCESSING`, a pipeline may normalize, filter, transform, join, group, and aggregate data. Deduplication can occur at multiple levels:

| Duplicate Type | Example | Goal | Common Key / Mechanism |
| --- | --- | --- | --- |
| Event redelivery (*delivery replay*) | Queue redelivers the same transaction due to timeout | Apply the event's effect only once | Stable event identity |
| Business record imported twice | One invoice imported from two files | Do not create two invoices | Business key and source rules |
| Child rows multiplied by JOIN | One order line appears 3 times after joining 3 notes | Do not inflate item count or total amount | Child row key, or adjust JOIN cardinality |
| Entity with multiple versions | Same order line updated from 40.00 to 45.00 | Select/apply the right version without losing updates | Entity key + version/sequence |
| Duplicate reading within a window | Device sends the same measurement within a session | Drop redeliveries within the defined scope | Device + measurement ID or window key |
| Semantically duplicate events with different IDs | Two systems record the same business action | Reconcile and conditionally merge | Business identity, source-of-truth, conflict rules |

**Deduplication** is not synonymous with **`distinct` across all columns**, nor with **picking the latest value**. `distinct` uses value equality; picking the latest value is a form of materialization/upsert. They can complement each other, but they answer different questions.

### Three Easily Confused Identifiers

- **eventId / messageId:** Identifies a logical event; redeliveries of the same event must preserve the identifier under the source contract.
- **entityId / business key:** Identifies an entity, such as `orderId`, `shipmentId`, or `accountId`; a single entity can have many valid events.
- **version / sequence:** Source-guaranteed change order within a scope, such as the version number of an order line; used to distinguish newer updates from older ones.

If an order has `Created`, `Paid`, and `Refunded` events, deduplicating all three by `orderId` drops essential state transitions.

## 2. Running Dataset: Same ID Does Not Always Mean Same Event

Consider a stream of order-line changes, where each event is a **full after-image** of the line at that version. Amounts are expressed in USD with two decimal places. For `DELETE`, `amount = 0.00` is merely a placeholder; deletion must be determined via the `kind` field.

| Row | tenant | source | eventId | orderId | lineId | kind | version | amount | Interpretation |
| ---: | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | T1 | WEB | E01 | O01 | L01 | UPSERT | 1 | 40.00 | Create order line |
| 2 | T1 | WEB | E01 | O01 | L01 | UPSERT | 1 | 40.00 | Replay of row 1 |
| 3 | T1 | WEB | E02 | O01 | L02 | UPSERT | 1 | 60.00 | Second order line |
| 4 | T1 | WEB | E03 | O01 | L01 | UPSERT | 2 | 45.00 | Update price of line L01 |
| 5 | T1 | WEB | E04 | O02 | L01 | UPSERT | 1 | 30.00 | Line L01 of another order |
| 6 | T2 | WEB | E01 | O01 | L01 | UPSERT | 1 | 70.00 | E01 in a different tenant |
| 7 | T1 | POS | E01 | O03 | L01 | UPSERT | 1 | 20.00 | E01 from a different source |
| 8 | T1 | WEB | E05 | O01 | L02 | DELETE | 2 | 0.00 | Delete line L02 |
| 9 | T1 | WEB | E06 | O01 | L03 | UPSERT | 1 | 10.00 | Add line L03 |
| 10 | T1 | WEB | E07 | O02 | L01 | UPSERT | 2 | 32.00 | Update line O02/L01 |

**Fixture contract assumption:** An `eventId` is unique only within the pair **(tenant, source)**. Therefore, records carrying `E01` in `T2/WEB` and `T1/POS` are **not** replays of `T1/WEB/E01`. Meanwhile, row 2 is a genuine replay of row 1.

Expected results after deduplication and state materialization:

- **10 input messages**, **9 unique logical events**, **1 replay**.
- Line `O01/L01` of tenant `T1` has final value `45.00`, because version 2 is newer than version 1.
- Line `O01/L02` of `T1` was deleted at version 2; it no longer contributes `60.00`.
- Line `O01/L03` of `T1` has value `10.00`; order total **T1/O01 = 55.00**.
- Line `T1/O02/L01` has final value `32.00`; **T1/O02 = 32.00**.
- Line `T1/O03/L01` from POS has value `20.00`; **T1/O03 = 20.00**.
- Line `T2/O01/L01` has value `70.00`; **T2/O01 = 70.00**.
- The total of **currently active** order lines is **177.00 USD**, not the sum of `amount` across all messages.

This example computes **current values from full after-images**, not a complete revenue accounting model. In production, booked amounts and refunds have their own contracts.

~~~mermaid
flowchart TD
    A["10 messages"] --> B["Validate + normalize"]
    B --> C["Dedup by tenant + source + eventId"]
    C -->|"Replay"| D["1 replay, do not apply effect"]
    C -->|"9 logical events"| E["Build state by tenant + orderId + lineId"]
    E --> F["Select latest valid version"]
    F --> G["Retain DELETE tombstone"]
    G --> H["5 active lines"]
    H --> I["Group and sum by tenant + orderId"]
~~~

## 3. “Unique” Always Needs a Scope

Stating “eventId is unique” is not enough. You must ask **unique within which set, for how long, and guaranteed by whom**.

| Scope | Example Key | Valid Case | Risk If Misapplied |
| --- | --- | --- | --- |
| System-wide | globallyUniqueEventId | Source genuinely generates globally unique IDs | Accidentally merges events if IDs are only locally unique |
| Per tenant | (tenantId, eventId) | Each tenant generates its own eventIds | Tenant A causes loss of Tenant B's events |
| Per tenant and source | (tenantId, sourceId, eventId) | Each source has its own ID namespace | WEB/E01 merged with POS/E01 |
| Per entity | (tenantId, orderId, lineId) | One current-state row | Drops multiple valid event versions |
| Per entity and version | (tenantId, orderId, lineId, version) | Checking version uniqueness | Two payloads at the same version need conflict reporting |
| Per business operation | (tenantId, operationType, requestId) | Idempotency per command | Different command types reusing the same requestId get confused |
| Per time interval | (deviceId, measurementId, windowId) | IDs are reused across measurement sessions | Incorrectly drops events from a different window |
| Per file/batch | (batchId, rowId) | Identifying physical rows for reconciliation | Fails to detect replays across batches |
| Per partition and offset | (topic, partition, offset) | Identifying a record's position in a specific log | Fails to dedup the same event published at another offset |

**Event uniqueness scope** can differ from **entity scope**. In the fixture, the event key is `tenant + source + eventId`, while an active order line is identified by `tenant + orderId + lineId`. Do not force both purposes into a single key.

### Uniqueness Across Space and Time

Some sources guarantee IDs do not repeat **for 24 hours**, some guarantee non-repetition **over the object's lifecycle**, and some generate globally unique IDs. Choosing a dedup window must be based on the **maximum duration the source may redeliver** and business requirements, not merely the length of a metric aggregation window.

For instance, a topic may have retry/redelivery up to **72 hours**. If `eventId` state is kept for only 30 minutes, a replay after one day can be treated as a new event. Even with a **72-hour TTL**, you still must consider real latency, recovery from backups, and older backfill events; if full historical replay is required, a bounded TTL may not suffice.

**Same key at different times** is an identity-design question: if the same `requestId` is allowed to be reused after one year, that must be stated in the contract, including how time boundaries are calculated and how replays crossing boundaries are handled.

## 4. Process for Choosing a Deduplication Key

Ask these questions in order:

1. **What repeated action are we preventing?** Recording a payment, adding inventory, sending an email, creating an order, or appending a measurement?
2. **What stable identity represents one logical execution?** `eventId`, `paymentId`, `requestId`, or `operationId` supplied by the source?
3. **Who issues the key and what does it guarantee?** Global, tenant, source, entity, transaction session, or only per connection?
4. **How many valid events can one entity have?** Are there creates, updates, cancellations, deletes, or adjustments?
5. **Is the same key with a different payload valid?** If it is an update, where is the version? If not, fail/quarantine.
6. **How long afterward can the source redeliver?** Does the dedup TTL match replay, backfill, and operational recovery?
7. **Are there multiple sources or tenants?** Must the key be extended with source/tenant/namespace?
8. **What if the key is missing?** Reject, quarantine, use a justified secondary key, or require an upstream fix?
9. **If partitioning is needed, which key keeps the same identity consistently co-located?**
10. **How do we verify it?** Do we have an independent fixture covering replays, collisions, updates, and conflicts?

### Simple Decision Tree

~~~mermaid
flowchart TD
    A["What should be eliminated?"] --> B{"Same event redelivered?"}
    B -- "Yes" --> C["Find stable event identity"]
    C --> D["Lock tenant/source/time scope"]
    D --> E["Compare canonical content to detect conflicts"]
    B -- "No" --> F{"Want latest state?"}
    F -- "Yes" --> G["Entity key + version + update/delete rules"]
    F -- "No" --> H["Check business key and grouping semantics"]
    E --> I["Design TTL/replay and idempotent sink"]
    G --> I
    H --> I
~~~

When no reliable `eventId` exists, do not rush to substitute a hash of the entire payload. Two valid actions **can have identical content**—for example, the same customer making two purchases for the exact same amount. Merging based on identical payloads will lose real transactions.

## 5. Canonicalization: Normalize Correctly Without Blurring Identity

A source may send **“  E01 ”** or **“E01”**; a monetary amount may be written **40.0** or **40.00**. If the contract permits, we can normalize before comparing.

However:

- **Do not automatically lowercase all IDs.** In some sources, codes `"ab"` and `"AB"` are two distinct entities.
- **Do not arbitrarily trim entire payloads.** Whitespace can be significant in text content or part of a key.
- **Do not equate `null`, empty string, and missing field** when business logic distinguishes them.
- **Do not compare amounts in different currencies** or different units before normalizing to the proper measure.
- **Do not rely solely on `BigDecimal.equals`** without normalizing scale: `BigDecimal` values for `"40.0"` and `"40.00"` differ under `equals` even though `compareTo` returns `0`.
- **Do not use unseparated string concatenation** to build composite keys. For example, `("AB", "C")` and `("A", "BC")` both yield `"ABC"`. Use a record/tuple or unambiguous length-delimited encoding.
- **Do not treat a hash as absolute proof of no conflict.** Hashing used to optimize comparisons must consider collisions, algorithm, version, and exact verification when strict accuracy is required.

Two checking layers should be kept separate:

**Same-event check (identity):** Given the same `tenant + source + eventId`, does this represent the same logical change?

**Same-content check (equivalence):** Given the same identity, are the after-image or business fields equivalent under the published canonicalization and schema version?

If the identity matches while the content differs, raise **CONFLICT_EVENT_ID** rather than picking one arbitrarily and calling it a replay.

### Duplicate Data That Should Not Be Dropped

For example, a customer submits two orders for product A, each 40.00 USD, in two separate clicks with **two different `operationId` values**. These may be two genuine transactions. Using `(customerId, amount, productId)` as a dedup key will drop a valid transaction.

Conversely, if a user retries **the same command** due to a timeout and the client preserves the idempotency key, the server must return the same result rather than creating a new transaction.

An **idempotency key** represents the identity of a **logical request**, not proof that every request with matching parameter values is the same request.

## 6. Replay, Update, Correction, and Conflict Are Four Different Decisions

| Scenario | Identity | Content | Correct Action per Contract |
| --- | --- | --- | --- |
| Replay | Same event key | Same canonical content | Ignore repeated effect |
| Conflict | Same event key | Different canonical content | Error/quarantine or apply validated source fix |
| Update | Different event key; same entity key | Newer version | Apply valid update |
| Stale update | Different event key; same entity key | Older version than current state | Do not overwrite newer state; optionally log late arrival |
| Same-version collision | Different event key; same entity key/version | Competing changes | Flag ordering violation or resolve per contract |
| Delete | New event key; same entity key | Tombstone/new version | Remove from projection while retaining version marker |
| Business correction | New event or adjustment referencing old event | May revise published metrics | Recompute/retract or post adjusting entry |

With **full after-images**, the record with the highest version can determine the latest state if versions guarantee order and snapshots contain all fields. With **deltas** (“add 5”, “subtract 2”), you must not simply pick the highest-version record, because all necessary changes must be applied once and in the proper order.

### Deletes and the Risk of Resurrection

Suppose line `O01/L02` is deleted at version 2. If the delete marker is purged from state and version 1 later arrives late, that line could reappear. To prevent **resurrection**, retain a tombstone with version 2 long enough, or use a source/sink with equivalent ordering/versioning guarantees. Retention must align with replay and data-correction windows.

## 7. Java 17: Two Distinct Keys for Event Dedup and Order-Line State

The following Java example clearly demonstrates:

- **EventKey = (tenantId, sourceId, eventId)** to block redeliveries.
- **LineKey = (tenantId, orderId, lineId)** to build the current state of an order line.
- **version** to select the latest full after-image and prevent stale overwrites.
- **DELETE** to retain tombstones and exclude deleted lines from totals.
- **BigDecimal** to avoid floating-point representation errors in monetary calculations.
- **Collections/Stream API** to group and sum.

This is an exercise on a **finite batch**. It does not assume the Java Stream API provides checkpointing or exactly-once guarantees for production streaming systems.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class DedupScopeDemo {
    enum Kind { UPSERT, DELETE }

    record RawChange(
        String tenantId, String sourceId, String eventId,
        String orderId, String lineId, long version,
        Kind kind, String amountText
    ) {}

    record EventKey(
        String tenantId, String sourceId, String eventId
    ) {}

    record LineKey(
        String tenantId, String orderId, String lineId
    ) {}

    record OrderKey(String tenantId, String orderId) {}

    record Change(
        EventKey eventKey, LineKey lineKey, long version,
        Kind kind, BigDecimal amount
    ) {}

    record DedupResult(List<Change> uniqueEvents, int replayCount) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value.trim();
    }

    static Change normalize(RawChange raw) {
        Objects.requireNonNull(raw, "raw");
        String tenant = required(raw.tenantId(), "tenantId");
        String source = required(raw.sourceId(), "sourceId");
        String eventId = required(raw.eventId(), "eventId");
        String orderId = required(raw.orderId(), "orderId");
        String lineId = required(raw.lineId(), "lineId");

        if (raw.version() < 1 || raw.kind() == null) {
            throw new IllegalArgumentException(
                "Invalid version or kind"
            );
        }

        // Common scale allows canonical payload comparison via record.equals.
        BigDecimal amount = new BigDecimal(
            required(raw.amountText(), "amountText")
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (raw.kind() == Kind.UPSERT && amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "UPSERT requires positive amount"
            );
        }
        if (raw.kind() == Kind.DELETE && amount.signum() != 0) {
            throw new IllegalArgumentException(
                "DELETE requires placeholder amount 0.00"
            );
        }

        return new Change(
            new EventKey(tenant, source, eventId),
            new LineKey(tenant, orderId, lineId),
            raw.version(), raw.kind(), amount
        );
    }

    static DedupResult dedupEvents(List<RawChange> rows) {
        Map<EventKey, Change> seen = new LinkedHashMap<>();
        int replay = 0;

        for (RawChange row : rows) {
            Change change = normalize(row);
            Change first = seen.putIfAbsent(
                change.eventKey(), change
            );
            if (first == null) {
                continue;
            }
            if (first.equals(change)) {
                replay++;
            } else {
                // Fail entire batch: do not arbitrarily publish the first one.
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + change.eventKey()
                );
            }
        }
        return new DedupResult(
            List.copyOf(seen.values()), replay
        );
    }

    static Map<LineKey, Change> materialize(
            List<Change> events) {
        Map<LineKey, Change> latest = new HashMap<>();

        for (Change event : events) {
            LineKey key = event.lineKey();
            Change previous = latest.get(key);

            if (previous == null ||
                    event.version() > previous.version()) {
                latest.put(key, event);
            } else if (event.version() == previous.version()) {
                // Contract requires one logical change per version.
                throw new IllegalStateException(
                    "CONFLICT_LINE_VERSION: " + key
                );
            }
            // Lower-version event is stale state and
            // must not overwrite state with a higher version.
        }
        return latest;
    }

    static Map<OrderKey, BigDecimal> totalsByOrder(
            Map<LineKey, Change> latest) {
        return latest.values().stream()
            .filter(event -> event.kind() == Kind.UPSERT)
            .collect(Collectors.groupingBy(
                event -> new OrderKey(
                    event.lineKey().tenantId(),
                    event.lineKey().orderId()
                ),
                Collectors.reducing(
                    BigDecimal.ZERO, Change::amount, BigDecimal::add
                )
            ));
    }

    static RawChange upsert(
        String tenant, String source, String eventId,
        String order, String line, long version, String amount
    ) {
        return new RawChange(
            tenant, source, eventId, order, line, version,
            Kind.UPSERT, amount
        );
    }

    static RawChange delete(
        String tenant, String source, String eventId,
        String order, String line, long version
    ) {
        return new RawChange(
            tenant, source, eventId, order, line, version,
            Kind.DELETE, "0.00"
        );
    }

    public static void main(String[] args) {
        List<RawChange> raw = List.of(
            upsert("T1", "WEB", "E01", "O01", "L01", 1, "40.00"),
            upsert("T1", "WEB", "E01", "O01", "L01", 1, "40.00"),
            upsert("T1", "WEB", "E02", "O01", "L02", 1, "60.00"),
            upsert("T1", "WEB", "E03", "O01", "L01", 2, "45.00"),
            upsert("T1", "WEB", "E04", "O02", "L01", 1, "30.00"),
            upsert("T2", "WEB", "E01", "O01", "L01", 1, "70.00"),
            upsert("T1", "POS", "E01", "O03", "L01", 1, "20.00"),
            delete("T1", "WEB", "E05", "O01", "L02", 2),
            upsert("T1", "WEB", "E06", "O01", "L03", 1, "10.00"),
            upsert("T1", "WEB", "E07", "O02", "L01", 2, "32.00")
        );

        DedupResult result = dedupEvents(raw);
        Map<LineKey, Change> latest =
            materialize(result.uniqueEvents());

        Map<OrderKey, BigDecimal> totals = totalsByOrder(latest);
        BigDecimal grandTotal = totals.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long activeLines = latest.values().stream()
            .filter(event -> event.kind() == Kind.UPSERT)
            .count();

        System.out.println("raw=" + raw.size());
        System.out.println(
            "uniqueEvents=" + result.uniqueEvents().size()
            + ", replays=" + result.replayCount()
        );
        System.out.println("activeLines=" + activeLines);
        totals.entrySet().stream()
            .sorted(Comparator.comparing(
                entry -> entry.getKey().tenantId() + "/"
                    + entry.getKey().orderId()
            ))
            .forEach(entry -> System.out.println(
                entry.getKey() + "=" + entry.getValue()
            ));
        System.out.println("total=" + grandTotal);
    }
}
~~~

Key output:

~~~text
raw=10
uniqueEvents=9, replays=1
activeLines=5
OrderKey[tenantId=T1, orderId=O01]=55.00
OrderKey[tenantId=T1, orderId=O02]=32.00
OrderKey[tenantId=T1, orderId=O03]=20.00
OrderKey[tenantId=T2, orderId=O01]=70.00
total=177.00
~~~

**Explanation:** `E01` of `T1/WEB` was redelivered, so only one event is kept. `E01` of `T2/WEB` and `T1/POS` remain two valid events because they lie in different ID scopes. `E03` raises the price of `O01/L01` from `40.00` to `45.00`. `E05` deletes `O01/L02`; materialization keeps the version 2 `DELETE` record, while aggregation selects only active `UPSERT` lines.

### Why Does the Example Not Just Use `distinct` or a `Set`?

Using a `Set` of **all `RawChange` instances** detects only identical records; it cannot prove two records with the same `eventId` have conflicting content. Using a `Set` of **`eventId` alone** mistakenly drops `E01` records belonging to other tenants or sources. Using a `Set` of **`LineKey`** drops `E03`, `E05`, and `E07` even though they are valid updates.

In the code:

1. **`LinkedHashMap` keyed by `EventKey`** deduplicates events, detects payload conflicts, and preserves a stable order for inspection.
2. **`HashMap` keyed by `LineKey`** builds state from deduplicated full after-images.
3. **`version`** prevents stale records from overwriting newer state, without replacing the need to check `eventId`.
4. **Stream API** handles filtering, `groupingBy`, and `reducing` when summing from properly keyed state.
5. **`BigDecimal`** and standardized scale enable consistent value comparison and addition per the decimal contract.

**Scope of the code:** A single finite batch with reliably increasing versions and event payloads containing full state. There are no multi-currency joins, refunds, out-of-memory state, offsets, checkpoints, watermarks, or transactional sinks. This is a pedagogical model for separating **event deduplication** from **entity state materialization**.

### Trying a Realistic Conflict

Append this record to the end of the list:

~~~java
upsert("T1", "WEB", "E03", "O01", "L01", 2, "46.00")
~~~

It shares **`EventKey = (T1, WEB, E03)`** with the `45.00` record, but its content differs. `dedupEvents` must throw **CONFLICT_EVENT_ID** and avoid publishing a result based on “first seen.” If the same line genuinely had a price change from `45.00` to `46.00`, the source must emit a **new `eventId` and new `version`** (or an explicitly described correction mechanism).

## 8. When Does Processing Order Matter?

Not all deduplication operations are order-invariant.

**Identical payloads:** A replay arriving earlier or later does not alter the logical event set if event key and canonical payload match.

**Conflicting payloads:** With a “first wins” policy, changing input order can change the result. Therefore, for financial or critical state data, detect and handle conflicts rather than implicitly picking the first or last record.

**Different events for the same entity:** Select the latest state using a **reliable version**, not the order in which a worker receives messages. This is especially critical during distributed processing or replay.

**Delta updates:** Adding `+5` and `-2` yields the right sum only if both are applied once against an appropriate baseline state; many other updates also depend on order. A state store that keeps only the “highest seen version” and drops lower versions can lose **missing deltas**.

### Late Records Are Not Automatically Duplicates

An event occurring at `09:04` but arriving at `09:10` may be a **valid late event**, not a duplicate. Evaluate along two separate axes:

- **Identity:** Has this event already been processed?
- **Timeliness:** Which business window does it belong to, and is it still allowed to update results?

An event that is **both duplicate and late** can be classified with one primary reason and multiple secondary findings, provided precedence rules are transparent so per-branch counts reconcile.

## 9. Batch: Choosing a Reproducible Snapshot Scope

In batch processing, a finite input set allows verifying dedup with counts and reconciliation tables. Workflow:

1. **Lock input:** source snapshot, file checksum, `batchId`, offset/transaction boundaries, and schema version.
2. **Normalize:** identifiers, data types, units, timezones, rule version.
3. **Determine identity:** composite key per contract, not based on line position in a file unless the goal is physical row identification.
4. **Classify:** unique, replay, conflicting-key, invalid; distinguish valid records filtered later by business steps.
5. **Materialize state/aggregate:** if latest state is needed, apply versioning or event sourcing according to event type.
6. **Reconcile:** row count, unique key count, aggregated totals, and counts per rejection reason.
7. **Write target:** merge/upsert or replace snapshot/partition safely for reruns.
8. **Reprocess:** the same input and `ruleVersion` yield equivalent results; publish only when batch checks pass.

### Illustrative SQL for Checking Keys and Conflicts

Suppose a raw table holds `tenant_id`, `source_id`, `event_id`, `payload_hash`, and `batch_id`. A first step can group to detect repeated keys:

~~~sql
SELECT
    tenant_id,
    source_id,
    event_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT payload_hash) AS distinct_payload_hashes
FROM raw_events
WHERE batch_id = :batch_id
GROUP BY tenant_id, source_id, event_id
HAVING COUNT(*) > 1;
~~~

**Interpretation:** If `distinct_payload_hashes > 1`, payloads likely conflict and require canonical inspection. If equal to 1, that is **not yet proof of complete equivalence** when hash collisions are possible or hashing omits business fields. For critical data, compare canonical content and identity/version fields per contract.

In many engines, `ROW_NUMBER() OVER (PARTITION BY tenant_id, source_id, event_id ORDER BY ...)` can retain one row per key. However, **`ORDER BY` must be meaningful and stable**—do not use arbitrary ingestion order to resolve genuine conflicts. Classify conflicts before selecting a retained row.

**Warning about `batchId`:** If an event is received across two different batches, using `(batchId, eventId)` as identity treats them as two distinct events. `batchId` is suitable for identifying an **ingest attempt**, not always as part of a business event key.

## 10. Streaming: Dedup Windows Differ From Metric Windows

A streaming system may have:

- **Metric window:** e.g., 5-minute event-time windows to count paid orders.
- **Dedup horizon:** e.g., 72 hours to block redelivery of an event.
- **Allowed lateness:** e.g., 10 minutes allowing updates to emitted metric window results.
- **State TTL:** retention time for `eventId` and line state; must cover replay/correction per contract.

These four durations **do not have to be equal**. Setting a 5-minute TTL merely because the metric window is 5 minutes can cause a replay after 6 minutes to be counted as a new event.

~~~mermaid
flowchart LR
    A["Event stream"] --> B["Validate + normalize"]
    B --> C["Dedup keyed state by EventKey"]
    C -->|"Replay"| R["Duplicate counter"]
    C -->|"Unique event"| D["Materialize by LineKey/version"]
    D --> E["Event-time window / aggregate"]
    E --> F["Upsert result + revision"]
    B --> X["Quarantine invalid/conflict"]
    C --> S["Checkpoint state/offset"]
~~~

### 10.1. Choosing TTL Using a Risk Model

Suppose a producer can retry up to 24 hours, yet operations occasionally replay a topic after a 5-day incident. A 24-hour dedup TTL **only** covers normal redeliveries; it does not cover a 5-day operational replay. Options include:

- Increase TTL and accept the state cost.
- Use sink idempotency with a durable key tied to business time.
- Rebuild from snapshots and versioned logs rather than blindly adding increments.
- Explicitly bound replay/backfill support; beyond that scope, use a rebuild/replace procedure rather than continuing to append.

There is no single universal optimal TTL. Choose based on actual source guarantees, log retention, allowed lateness, state cost, and replay error risk.

### 10.2. Duplicate Keys Across Windows Can Be Two Valid Events

A device sends `measurementId = 17` at `09:01` and reuses number `17` at `10:01` because its counter resets hourly. If the contract states `measurementId` is unique only within an **active session**, the key must include `sessionId` or equivalent scope. Using `(deviceId, measurementId)` without `sessionId` mistakenly merges two readings.

Conversely, if an event is redelivered after crossing into another metric window, including `windowId` in the event key can give the same event **two identities** and count it twice. So ask: is `windowId` part of the **source-established identity** or merely a processing attribute assigned at compute time?

### 10.3. Watermarks Do Not Replace Identity

Watermarks estimate event-time progress to decide when to trigger or close windows per policy. They do not confirm that a record has never appeared before or that the source has sent all events. Deduplication still requires event identity and appropriate state; late-event handling needs its own policy.

## 11. Distributed: Keys Determine State Placement

If two copies of the same `EventKey` are routed to two workers that do not share state, each worker may treat its copy as unique. The result is duplicated effects.

A common strategy:

1. Partition or repartition by **EventKey** to deduplicate events.
2. After dedup, optionally repartition by **LineKey** to build latest order-line state.
3. After materialization, group or shuffle by **OrderKey** to compute order totals.

~~~mermaid
flowchart LR
    A["Source partitions"] --> B["Shuffle by EventKey"]
    B --> C["Dedup event state"]
    C --> D["Shuffle by LineKey"]
    D --> E["Current line state"]
    E --> F["Group by OrderKey"]
    F --> G["Aggregate and sink"]
~~~

Each repartition incurs network shuffle, key distribution, and checkpoint costs. If keys are skewed (hot keys), one worker can become a bottleneck. Do not arbitrarily widen or narrow `EventKey` just for load balancing if doing so breaks dedup guarantees.

**Source offset is not inherently event identity.** A replayed event may sit at a new offset in the same topic; offset identifies log position, not a single logical transaction. It remains useful for tracking read progress and reconciling consumed data.

## 12. Counting Duplicates, Valid Results, and Publication Status

A system should track at least three metric groups:

| Group | Example Metrics | Question |
| --- | --- | --- |
| Source / processing flow | `received_rows`, `processing_attempts` | How many messages were received/processed? |
| Dedup decisions | `unique_events`, `replay_events`, `conflicting_keys` | How many logical identities and conflict cases? |
| State and sink | `active_entities`, `output_upserts`, `sink_failures` | What is the outcome after materialization and external writes? |

On the fixture without invalid records or conflicts:

\[
N_{\text{raw}} =
N_{\text{unique events}} + N_{\text{replay}}
= 9 + 1 = 10
\]

However:

\[
N_{\text{unique events}} = 9 \neq N_{\text{active lines}} = 4
\]

because updates, deletes, and multiple events across different sources do not correspond one-to-one with active state lines.

### An Event Can Be Processed Multiple Times Yet Take Effect Once

When a worker crashes after writing to the sink but before committing its offset, an event can be reprocessed. Distinguish **attempt counter** from **logical committed effect**.

Coordinating mechanisms may include:

- Consistent state and offset checkpointing.
- Upsert/transactional sink keyed appropriately with versioning.
- An idempotency table with a unique constraint for `operationId`.
- Replay from batch snapshots replacing outputs rather than unconditionally incrementing.
- Reconciling outputs against canonical logical events from the authoritative source.

Enabling an “exactly-once” flag in a framework does not guarantee end-to-end semantics if an external sink does not participate in transactions or lacks proper idempotency.

## 13. Do Not Use Approximate Techniques to Drop Critical Events

Some data structures like a **Bloom filter** can test whether a key may have been seen using little memory. However, Bloom filters have **false positives**: they can report “seen” even when a new key has never actually appeared.

If a Bloom filter is used as the **sole decision authority** to drop payment transactions, false positives can lose valid transactions. A safer approach when exactness is required:

1. Use the Bloom filter as a preliminary filter to reduce lookups.
2. When the filter reports “possibly present,” verify against an **exact state store or unique index**.
3. Drop only when the exact authoritative store concludes the same identity was already processed.
4. Still handle payload conflicts, TTL, and redeliveries beyond retention.

**HyperLogLog** estimates the count of distinct elements; it does not tell you **which specific elements** appeared. It is useful for cardinality dashboards, not as an authoritative dedup mechanism to decide whether to drop individual events.

### Payload Hash Is Not a Business Key

A hash of `(customerId, amount, productId)` can match for two distinct transactions. A full-payload hash can also change when an ingest timestamp or unimportant metadata field changes. Choose identity via **business rules**, using hashes only as comparison optimizations under clear constraints.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `eventId` when IDs are unique per source | Merges events across WEB/POS | Add source namespace |
| Omitting `tenantId` | Merges data across tenants | Use composite key `tenant + identity` |
| Using `orderId` to dedup events | Drops valid updates | Use event identity; `orderId` is for state |
| Using `lineId` without `orderId` | Mixes line items across orders | Use parent key + child key |
| Using full payload to dedup | Merges distinct commands with identical values | Use business request/event ID |
| Treating same key + changed payload as duplicate | Hides conflicts | Verify and quarantine conflicts |
| Picking later arrival as newest | Wrong when events arrive out of order | Use reliable version/sequence |
| Immediately deleting state along with tombstone | Stale records can resurrect entity | Retain delete marker and version |
| Setting TTL equal to metric window length | Late replays get counted again | Base TTL on retry/backfill policy |
| Using offset as event identity | Replay at a new offset gets double-counted | Use source's stable event key |
| Using Bloom filter for exact drops | False positives drop valid events | Confirm via exact state/index |
| Updating totals before checking replay | Double counting | Dedup before applying delta/aggregate |
| Using `parallelStream` with unsafe `Set` | Race conditions, non-reproducible results | Synchronized state or keyed processing |
| Not versioning normalization rules | Replays produce different keys | Pin `ruleVersion` and define migration strategy |
| Not distinguishing attempt vs. committed count | Metrics mismatch source | Define denominator and commit boundaries |

## 15. Testing the Right Key Scope and Outputs

A good test suite must include **true duplicates, false duplicates, valid changes, and conflicts**.

| Test | Input | Expected Result |
| --- | --- | --- |
| Replay in same scope | `T1/WEB/E01` appears twice identically | One unique event, one replay |
| Same eventId, different tenant | `T1/WEB/E01` and `T2/WEB/E01` | Two unique events |
| Same eventId, different source | `T1/WEB/E01` and `T1/POS/E01` | Two unique events |
| One order, multiple lines | `O01/L01` and `O01/L02` | Two state lines before deletion |
| Multiple orders, same lineId | `O01/L01` and `O02/L01` | Do not merge into one line |
| New event same line, new version | `E03` v2 after `E01` v1 | `L01` keeps `45.00` |
| Stale-version event arriving late | v1 after v2 | Does not overwrite v2 state |
| DELETE v2 | `O01/L02` deleted | `L02` does not contribute to total |
| Replay of DELETE record | Same `EventKey` and `DELETE` payload | Does not delete twice; tombstone keeps version |
| Event key conflict | `E03` same scope, prices 45 and 46 | Reports conflict, does not publish arbitrarily |
| Entity/version conflict | Two different events with same `LineKey`/version | Reports contract violation |
| Canonical decimal | `40.0` and `40.00` under scale rule | Treated as equivalent if same event |
| Missing key | Blank `eventId` | Invalid/quarantine, do not guess ID |
| Timezone or ID notation variance | Source variants | Follows specific canonicalization policy |
| TTL expired | Replay after state retention window | Behaves per policy or triggers rebuild |
| Crash before ack | Event redelivered | No duplicated sink effect |
| Repartition | Two copies of `EventKey` routed to new worker | Consistent deduplication |
| Mixed currencies | USD and VND | Do not add directly |
| Reordered input after normalization | Full after-images, valid versions | Same final state |
| Delta missing version | Missing intermediate change | Do not claim state is accurate |

### Reconciliation Invariants for the Fixture

From the 10 source rows:

~~~text
rawRows = 10
uniqueEventKeys = 9
replays = 1
conflicts = 0
currentLineStateKeys = 6
activeLineKeys = 5
deletedLineKeys = 1
orderTotals:
  T1/O01 = 55.00 USD
  T1/O02 = 32.00 USD
  T1/O03 = 20.00 USD
  T2/O01 = 70.00 USD
grandTotal = 177.00 USD
~~~

If a **conflict** occurs, do not treat either payload as valid. Row-count invariants can still hold by classifying each row under precedence rules, but **business outputs for a conflicting key** should be isolated or marked unfinalized.

### Order-Invariance Test

Generate multiple permutations of the fixture without changing identities or payloads. On conflict-free data with full after-image events and reliable versions, deduplication and materialization must yield the exact same set of line states. Iteration order may differ when using `HashMap`; compare maps by key or sort output.

For order-dependent deltas/patches, tests must verify complete buffering/replay policies rather than expecting max-version selection to produce the right result.

## 16. Cost, Backpressure, and Observability Considerations

The longer a dedup key's retention horizon, the larger state can grow. With a source producing 1 million unique events per hour and 72-hour retention, you need capacity to retain and query roughly **72 million keys** (assuming steady rate, excluding replays/cleanup overhead)—unsuitable for a plain `HashSet` in a single worker's RAM.

Operational options:

- **In-memory Set/Map:** Suited for small batches or bounded state; simple and fast, but not durable across restarts.
- **Database unique index:** Suited for exact constraints and sink idempotency; account for latency, write load, and contention.
- **Distributed state store:** Suited for long-running streams, partitioned keys, and checkpoints; needs TTL/compaction/recovery policies.
- **Snapshot + changelog:** Suited for controlled materialization and replay; must coordinate snapshot/log boundaries.
- **Batch external sort/grouping:** Suited for datasets exceeding RAM; trades I/O cost for processing capability.

Metrics to monitor:

| Metric | Meaning |
| --- | --- |
| `input_events_total` | Number of source deliveries/reads within metric scope |
| `unique_events_total` | Number of new-event decisions |
| `replay_events_total` | Number of redeliveries with matching identity and payload |
| `conflicting_event_keys_total` | Number of conflicts by event identity |
| `stale_updates_total` | Number of updates with older versions |
| `dedup_state_entries` | Number of retained dedup keys |
| `dedup_lookup_latency` | State lookup latency |
| `dedup_ttl_evictions_total` | Number of keys expired per policy |
| `source_to_publish_lag` | Latency from source to finalized output |
| `checkpoint_failure_total` | Checkpoint failures |
| `sink_retry_total` | Sink write retry count |

Do not use `eventId`, `orderId`, or payloads as high-cardinality metric labels. Store event-level details in tables/logs with proper retention and access control.

When the sink is slow, **backpressure** throttles ingestion, but increases lag and can lengthen the effective replay window. If TTL is sized assuming consistently low latency, prolonged incidents can expire state before redeliveries are processed. Overload and recovery capacity must be factored into dedup scope design.

## 17. Practice Exercises from Simple to Distributed

### Exercise 1 — Distinguish Identities

From the fixture, identify the rows that share an `eventId` yet are **not** replays; explain why. Write `EventKey` and `LineKey` with the right scope.

**Pass criteria:** Computes 9 unique events and 1 replay without mistakenly dropping `E01` from `T2` or `POS`.

### Exercise 2 — Java Collections and Stream API

Implement the program in Section 7; add a conflict counter and a list of rejected keys. Normalize `"40.0"` to `"40.00"` per scale rules. Add a test case with the same key and different payload.

**Pass criteria:** Explicit behavior for canonical equivalence and conflicts; does not publish results for conflicting keys.

### Exercise 3 — Entity/Version State

Add an `UPSERT` version 3 for `O01/L01`, then test receiving version 2 afterward. Add a `DELETE` version 4 and test replaying version 1. Verify the tombstone prevents resurrection.

**Pass criteria:** State strictly follows version and event identity, independent of arrival order for full after-images.

### Exercise 4 — Batch SQL and Reconciliation

Load the fixture into a raw table, group by `tenant/source/eventId` to find replays and conflicts, and materialize latest state by `(tenant, orderId, lineId, version)`. Compare Java and SQL results on the same snapshot.

**Pass criteria:** Identical final state keys, 5 active lines, total 177.00 USD; conflicts are not silently picked by `ROW_NUMBER`.

### Exercise 5 — Streaming with Two Different Windows

Design a 5-minute event-time metric window, 48-hour dedup state, and 10-minute allowed lateness. Given an event redelivered after 20 minutes and a late new event, define how each is classified.

**Pass criteria:** Does not treat a late new event as a replay, and does not treat a replay after the metric window as a new event.

### Exercise 6 — Retries, Distributed Processing, and TTL

Partition by `EventKey` for dedup, then repartition by `LineKey` to build state. Simulate a crash after sink write before offset commit; simulate TTL expiration and replay a historical batch.

**Pass criteria:** Evidence from checkpoints/state/sink proves results do not inflate; if replay exceeds the guaranteed window, the system switches to a rebuild workflow instead of silently adding.

## 18. Pre-Production Checklist

- [ ] Exact **duplicate type** to eliminate has been defined.
- [ ] Event key is distinct from entity key and version key.
- [ ] Uniqueness scope by tenant, source, operation, entity, and time is documented in the contract.
- [ ] Issuing source of keys is identified and stability across retries/replays is verified.
- [ ] Versioned canonicalization exists without stripping key meaning.
- [ ] Same key with differing payload is recognized as a conflict, not automatically treated as a replay.
- [ ] Updates, deletes, and late events are distinguished from duplicates.
- [ ] For deltas, processing required changes in order and exactly once is guaranteed.
- [ ] Batch pipelines have snapshots/cutoffs, reconciliation policies, and safe rerun support.
- [ ] Streaming pipelines keep dedup TTL independent from metric windows and allowed lateness.
- [ ] Watermarks are not used as substitutes for event identity.
- [ ] Distributed repartitioning ensures matching keys meet consistent state.
- [ ] Checkpoints, offsets, and idempotent/transactional sinks coordinate on retries/crashes.
- [ ] Bloom filters or HyperLogLog are not used for authoritative event drops.
- [ ] Metrics exist for unique/replay/conflict/stale/state size with drift alerts.
- [ ] Fixtures cover true replays, false duplicates across tenants/sources, valid updates, and conflicts.
- [ ] Policies are finalized for replays/backfills exceeding state retention and for sources missing keys.

**Core point:** Proper deduplication starts with **the identity of a logical action and the scope within which that identity is guaranteed unique**. In `DATA_PROCESSING`, Java Collections and the Stream API implement dedup, filtering, transformation, grouping, and aggregation on finite batches; when moving to streaming and distributed execution, add state, TTL, versioning, watermarks, checkpoints, backpressure, and controlled sink writes. Only by separating replays from updates, conflicts, and late data can a pipeline protect both **result accuracy** and **business data completeness**.
