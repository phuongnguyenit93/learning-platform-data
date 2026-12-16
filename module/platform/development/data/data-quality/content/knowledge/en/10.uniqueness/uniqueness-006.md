# Distinguishing Duplicate Records from Multiple Valid Events for the Same Entity

> **Chapter:** Uniqueness  
> **Module:** DATA_QUALITY  
> **Goal:** Distinguish **invalid duplicate records** from **multiple valid events for the same entity** by properly establishing *grain*, business keys, event identity, version, and timestamps. Learners practice data profiling, uniqueness rule design, retry/CDC handling, metric calculation, fault detection, and pipeline control using SQL/Java.

## 1. Scenario: Is an Order Appearing Three Times a Duplicate?

An order management system sends an event stream:

| `event_id` | `order_id` | `event_type` | `event_seq` | `occurred_at` |
| --- | --- | --- | ---: | --- |
| `E101` | `O900` | `CREATED` | 1 | 09:00 |
| `E102` | `O900` | `PAID` | 2 | 09:05 |
| `E103` | `O900` | `SHIPPED` | 3 | 11:00 |

Running:

```sql
SELECT order_id, COUNT(*)
FROM order_events
GROUP BY order_id
HAVING COUNT(*) > 1;
```

reports `O900` has **three rows**. Yet this is **not yet a uniqueness error**: an order goes through multiple lifecycle events. In an **event table**, one row is **one event**; in a **current snapshot table**, one row is typically **one order**. The two tables have different grains.

Suppose the same `E102` is redelivered by the broker:

| `event_id` | `order_id` | `event_type` | `event_seq` | `occurred_at` |
| --- | --- | --- | ---: | --- |
| `E102` | `O900` | `PAID` | 2 | 09:05 |
| `E102` | `O900` | `PAID` | 2 | 09:05 |

These two rows may be **one event delivered twice** (*retry/replay*). However, if two records sharing `event_id = E102` carry **different amounts or statuses**, that may be an **event-identity conflict**; do not pick one row arbitrarily and delete the rest.

**Core rule:** Before asking "are there duplicates?", answer **"what does one row represent, and what is permitted to appear exactly once within what scope?"**

## 2. Uniqueness Always Depends on Grain and Scope

*Grain* is the meaning of **one record** in a dataset. A finer-grained table can legitimately hold more rows for the same entity while remaining completely valid.

| Dataset | One Row Represents | Candidate Unique Key | Multiple Rows Sharing `order_id` |
| --- | --- | --- | --- |
| `orders_current` | **Current** state of an order in a source | `(source_system, order_id)` | **Suspicious** if more than one row appears in the same snapshot. |
| `order_events` | One event with its own identity | `(source_system, event_id)` | **Normal** when events differ. |
| `order_status_history` | One version/status at a point in time | `(source_system, order_id, version)` if guaranteed by contract | **Normal** when versions differ. |
| `order_lines` | One line item in an order | `(source_system, order_id, line_id)` | **Normal** since an order has multiple line items. |
| `payments` | One charge/refund attempt or transaction | `(source_system, payment_id)` | **Normal** if an order is paid in multiple installments. |
| `raw_ingest` | One **payload delivery** | `(ingest_run_id, raw_row_id)` | Multiple deliveries of the same event may occur due to retries. |

The keys in the table are **illustrative assumptions** and must be confirmed via contracts and data profiling. In some systems `order_id` is unique only within a tenant, store, or year; in such cases, the key must include the corresponding dimension.

### 2.1. Entity Keys, Event Keys, and Version Keys

- **Entity key** identifies an order, customer, or account: `(source_system, order_id)`.
- **Event key** identifies an action that occurred: `(source_system, event_id)`.
- **Version key** identifies a state/change of an entity: `(source_system, order_id, version)`.
- **Delivery/ingest key** identifies one payload receipt: `(ingest_run_id, raw_row_id)`.
- **Idempotency key** may be supplied by the producer to recognize multiple requests/attempts that belong to **the same business operation**.

Never arbitrarily substitute one key for another. An `order_id` appearing in five events does not mean five orders; conversely, two different payloads sharing `event_id` cannot automatically be treated as two valid events.

### 2.2. Uniqueness Scope

A constraint may hold only:

- Within **one source** or **one tenant**.
- Within **one snapshot** or across **the entire event history**.
- Within **one version** or **an effective interval**.
- For **active** rows; closed historical records may share codes.
- On **finalized** data; live CDC update rows do not necessarily share the structure of a final snapshot.

For example, `payment_id` may be unique **within one gateway** rather than across all gateways. `event_seq` may increment from 1 **per order**, not system-wide.

### 2.3. `NULL` and Blank Keys Are a Separate Issue

`COUNT(DISTINCT order_id)` and `GROUP BY order_id` are not equivalent in how they handle `NULL`. In PostgreSQL, `COUNT(DISTINCT col)` skips `NULL`, whereas `GROUP BY col` collapses `NULL` rows into one group. Therefore, measure separately:

1. **Missing keys**: `NULL`, empty/whitespace, unapproved placeholders.
2. **Duplicate keys among known keys**.
3. **Expected source row count**, to detect lost data prior to checking.

Never assign the same `UNKNOWN` value to every missing key and treat it as a valid entity.

## 3. Types of "Duplication" Requiring Different Classifications

| Observed Pattern | Is It a Uniqueness Error? | How to Verify |
| --- | --- | --- |
| **Multiple valid events for one order** | **No**, if each event has its own ID and satisfies the event contract. | Compare `event_id`, event type, sequence, version. |
| **Broker redelivering the same event** | **May duplicate at delivery layer**, yet is valid *at-least-once* behavior. | Same event key, semantically matching payload, different attempt/ingest ID. |
| **One event ID with two different payloads** | **Conflict**, must not be merged yet. | Compare business fields, version, source, event time, producer evidence. |
| **Two different event IDs with identical messages** | **Insufficient evidence** to claim duplication. | May be two real transactions of the same amount; check idempotency key. |
| **Two rows for one order in a current table** | **Violation** if the contract specifies one row/snapshot and key scope is right. | Group by business key in finalized snapshot. |
| **Two versions of the same order** | **Valid** in a history table if version/time differs. | Check version and effective interval; do not apply current uniqueness to history. |
| **One entity with multiple CDC updates** | Can be valid in a CDC log. | Distinguish `op`, commit position, transaction, and version key. |
| **One row multiplied after a JOIN** | Not necessarily duplicated at source; may be **fanout** from a 1-n relation or wrong join condition. | Check row counts on each input, join grain, and lookup records. |

**Technical duplication** is not always **business duplication**. For example, Kafka or a queue may redeliver valid messages; consumers must handle them idempotently. However, a payment created twice due to an un-idempotent retry can be a **severe business bug**, even if each transaction receives a different `payment_id`.

## 4. Order-Status Event Example

Suppose source `WEB_A` provides an event log with this illustrative schema:

```text
order_events(
    batch_id text,
    ingest_id text,             -- each payload receipt
    source_system text,
    order_id text,              -- entity identity
    event_id text,              -- producer-issued event identity
    event_seq bigint,           -- sequence per order_id
    event_type text,
    event_time timestamptz,
    payload_hash text,          -- fingerprint of normalized business content
    ingested_at timestamptz
)
```

**Contract for this example:** `event_id` is unique per `source_system`; `event_seq` increases **per order**; `payload_hash` is computed from a clearly defined set of business fields, excluding delivery-only metadata such as `ingested_at` and `ingest_id`.

### 4.1. Observed Set

| Ingest | Event | Order | Seq | Type | Hash | Preliminary Assessment |
| --- | --- | --- | ---: | --- | --- | --- |
| I01 | E01 | O100 | 1 | CREATED | H1 | First valid event. |
| I02 | E02 | O100 | 2 | PAID | H2 | Next valid event. |
| I03 | E03 | O100 | 3 | SHIPPED | H3 | Next valid event. |
| I04 | E02 | O100 | 2 | PAID | H2 | Possible **same-event replay**, needs verification. |
| I05 | E02 | O100 | 2 | CANCELLED | H4 | Event ID/payload **conflict**. |
| I06 | E04 | O100 | 4 | NOTE_ADDED | H5 | New event, same order: **not duplicate**. |
| I07 | E05 | O101 | 1 | CREATED | H6 | Different order. |

Counting `COUNT(*)` by `order_id` gives O100 multiple rows because **it has multiple valid events**. Counting by `event_id` shows E02 appearing three times: two records with hash H2 and one with H4. Do not delete the entire E02 group down to an arbitrary row because the group contains a **conflict**.

### 4.2. `payload_hash` Is Not Absolute Proof

Hashes help recognize identical bytes/normalized values, yet:

- Two events with **different IDs** and identical payloads can still be two real events.
- Two payloads differing in transport metadata can still represent the same event.
- Two differing payloads may be a valid update **if the producer contract permits editing under the same ID**; a version/change ID is required.
- Hashes carry collision probability; never use a hash alone as legal or high-stakes financial identity.
- Record the **normalization algorithm version and hashed field list**; otherwise results are not reproducible.

**Prefer stable producer-confirmed keys** over inferring identity from "near similarity." If a producer provides neither event IDs nor idempotency keys, renegotiate the protocol rather than silently guessing that events sharing time/amount are duplicates.

## 5. Event Logs, Snapshots, State History, and CDC

### 5.1. Event Logs: Multiple Rows per Entity Is by Design

An order can emit `CREATED`, `CONFIRMED`, `PAID`, `SHIPPED`, `DELIVERED`; even two distinct `PAYMENT_ATTEMPTED` events can be valid. Uniqueness rules usually live on **event ID**, whereas state-transition ordering is a separate **consistency/validity** rule.

Never run `SELECT DISTINCT order_id` on an event log to "fix duplicates": that erases nearly the entire event history.

### 5.2. Current Snapshots: One Row per Entity Within Scope

In `orders_current`, the contract may require one row per `(source_system, order_id)`. When ingesting multiple events, the consumer updates each order's **verified** latest state. Consequently, two current rows for the same key within the same snapshot version is a uniqueness error requiring investigation.

Nevertheless, a current table cannot simply pick "the row with the latest `ingested_at`": a **late-arriving** event can have a newer `ingested_at` yet an older `event_seq`. Determine ordering using **trusted event version/sequence** and explicit replay/backfill policies.

### 5.3. State History / SCD Type 2

A customer can have multiple address versions. History table:

| `customer_id` | `valid_from` | `valid_to` | `address` |
| --- | --- | --- | --- |
| C10 | 2026-01-01 | 2026-06-01 | A |
| C10 | 2026-06-01 | `NULL` | B |

Two C10 rows are **valid** if they represent two **non-overlapping** time intervals. A sensible rule is not "`customer_id` appears only once across the table" but rather: each version has its own key, and at any point in time there is **at most one active record** per contract.

### 5.4. CDC: Distinguishing Changes from Replays

In Change Data Capture, records may carry `op = INSERT/UPDATE/DELETE`, transaction ID, log sequence number (LSN), or commit position. An entity updated multiple times produces multiple valid CDC records. If the same **identifying change event ID or commit position** appears multiple times with identical content, it may be a replay. If the same position carries conflicting content, trace the CDC source rather than discarding arbitrarily.

A `DELETE` and an `INSERT` for the same key can be two valid events; understand lifecycle, transaction, and ordering contracts.

## 6. Decision Workflow: Classify Instead of Immediate Deletion

```mermaid
flowchart TD
    A["Multiple rows observed sharing a key"] --> B{"Does that key identify entity, event, version, or ingest?"}
    B -->|Unclear| C["INSUFFICIENT_DATA: confirm grain and contract"]
    B -->|Entity key on event/history| D["Check each event/version individually"]
    D --> E{"Do events/versions have valid distinct identities?"}
    E -->|Yes| F["MULTIPLE_VALID_EVENTS: do not dedup by entity"]
    E -->|Unclear| C
    B -->|Event key or snapshot business key| G{"Truly same scope and same key?"}
    G -->|No| H["Not duplicate under this rule"]
    G -->|Yes| I{"Do payload/version conflict?"}
    I -->|Yes| J["CONFLICT: quarantine and reconcile producer"]
    I -->|No| K{"Replay/idempotency evidence present?"}
    K -->|Yes| L["DUPLICATE_DELIVERY: handle idempotently"]
    K -->|Insufficient| C
```

To express evaluation outcomes clearly, these labels may be used:

| Analysis Label | Meaning |
| --- | --- |
| `UNIQUE` | One event/snapshot row for the rule's key and scope. |
| `MULTIPLE_VALID_EVENTS` | Multiple differently identified events for the same entity; does not violate entity-event cardinality. |
| `DUPLICATE_DELIVERY` | Same event/business intent redelivered with stable matching evidence. |
| `CONFLICTING_IDENTITY` | Same event identity with inconsistent business data. |
| `DUPLICATE_SNAPSHOT_ROW` | Multiple rows sharing an entity key in a snapshot requiring one row. |
| `INSUFFICIENT_DATA` | Missing key definition, version, evidence, or unknown scope. |

This is an **illustrative taxonomy for investigation**; when persisting quality-rule outcomes, categories can still map to `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` per approved policy. For instance, `MULTIPLE_VALID_EVENTS` is a **`PASS` for the event-cardinality rule**, which does not imply all those events are valid in status, amount, or timestamp.

### 6.1. Minimum Evidence Before Deduplicating

1. **Grain definition** of target and source tables.
2. **Producer-guaranteed key**; if keys are missing, know the explicit `NULL` policy.
3. **Scope** of uniqueness (tenant, source, date, snapshot, version).
4. **Distinction between delivery and event** plus retry/backfill mechanics.
5. **Conflict-handling rule** when keys match yet payloads differ.
6. **Ordering/versioning** to determine current state, avoiding arbitrary ingestion-time selection.
7. **Idempotent action**: replaying the same data must not create extra orders/payments.

Without most of this information, "deduplicating with `ROW_NUMBER()` and keeping the first row" risks losing valid data.

## 7. Data Profiling: Measuring Duplicates in the Right Units

Profiling discovers multi-row key groups, while uniqueness conclusions must follow the contract.

| Measurement | Meaning | Interpretation Warning |
| --- | --- | --- |
| `received_rows` | Payload receipts in the batch. | Includes replays; not the count of unique events. |
| `distinct_entity_keys` | Distinct known entities. | One entity having multiple events is valid. |
| `distinct_event_keys` | Distinct known event IDs. | Excludes `NULL`; track missing event IDs separately. |
| `replayed_event_rows` | Receipts exceeding one copy per event key, backed by evidence. | Do not auto-classify as replay if the same ID has conflicting content. |
| `conflicting_event_keys` | Event-key groups with unexplained differing contents. | Never pick one payload and delete the rest. |
| `duplicate_snapshot_keys` | Entity keys with more than one current row. | Lock down snapshot/grain and exclude historical records from current. |
| `missing_key_rows` | Rows missing applicable keys. | Cannot prove uniqueness of missing keys. |
| `expected_events` | Expected event count/ID range from an independent source. | Fewer observed events than manifest indicates completeness issues. |

### 7.1. Denominators for Uniqueness

Suppose `orders_current` has 1,000 rows and all `(source_system, order_id)` keys are confirmed non-missing. Ten key groups appear twice, and 980 groups appear once. Then:

```text
observed_rows = 1,000
distinct_known_keys = 990
extra_rows_beyond_one_per_key = 1,000 - 990 = 10
duplicate_key_groups = 10
rows_in_duplicate_groups = 20

extra_row_rate = 10 / 1,000 = 1%
affected_row_rate = 20 / 1,000 = 2%
affected_key_rate = 10 / 990 ≈ 1.01%
```

These three rates measure **three distinct perspectives** and must never be vaguely lumped under "duplicate rate = 1%" without stating the denominator. If missing keys exist, report them separately; never subtract `COUNT(*) - COUNT(DISTINCT key)` while ignoring `NULL`.

For an event stream, compute by **event key** when measuring duplicate deliveries. Do not divide `COUNT(*)` by `order_id` and treat valid events as errors.

### 7.2. Source Data Coverage

When a producer reports 1,200 generated events yet the consumer sees only 1,100 event IDs, 100 events may be delayed or lost. A consumer receiving 1,300 **deliveries** due to retries can still miss real events; `received_rows > expected_events` does not prove completeness. Manifests, event sequences, or watermarks are required alongside scope and source keys.

## 8. PostgreSQL SQL: Checking Duplicates at the Right Grain

The examples below use two illustrative tables:

- `orders_current(batch_id, source_system, order_id, order_status, updated_at)`: finalized current data, grain one row per `(batch_id, source_system, order_id)`.
- `order_events(batch_id, ingest_id, source_system, order_id, event_id, event_seq, event_type, event_time, payload_hash, ingested_at)`: each row is an event **delivery**, not necessarily a distinct event.

Placeholders `:batch_id`, `:source_system` are **application/driver-bound parameters**, not auto-generated PostgreSQL variables.

### 8.1. Entity Keys in Current Snapshots

```sql
-- Step 1: measure missing keys (key completeness).
SELECT
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_business_key_rows
FROM orders_current
WHERE batch_id = :batch_id;
```

```sql
-- Step 2: find duplicate business key groups within the same snapshot.
SELECT
    source_system,
    order_id,
    COUNT(*) AS rows_per_key,
    MIN(updated_at) AS first_update,
    MAX(updated_at) AS last_update
FROM orders_current
WHERE batch_id = :batch_id
  AND source_system IS NOT NULL
  AND BTRIM(source_system) <> ''
  AND order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
GROUP BY source_system, order_id
HAVING COUNT(*) > 1
ORDER BY rows_per_key DESC, source_system, order_id;
```

The output lists **keys duplicated under the current contract**, without directly telling you which record is right. If two rows share a key yet have different `order_status`, verify the current status from source/version rather than picking the newer row by an ambiguous `updated_at`.

### 8.2. Counting Three Duplicate Metrics in a Snapshot

```sql
WITH key_counts AS (
    SELECT source_system, order_id, COUNT(*) AS n
    FROM orders_current
    WHERE batch_id = :batch_id
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY source_system, order_id
)
SELECT
    COALESCE(SUM(n), 0) AS rows_with_known_keys,
    COUNT(*) AS distinct_known_business_keys,
    COUNT(*) FILTER (WHERE n > 1) AS duplicate_key_groups,
    COALESCE(SUM(n) FILTER (WHERE n > 1), 0)
        AS rows_in_duplicate_groups,
    COALESCE(SUM(n - 1) FILTER (WHERE n > 1), 0)
        AS extra_rows_beyond_one_per_key
FROM key_counts;
```

If there are zero rows, counts return 0; **rates must not default to 100% pass** when data expectations are unclear. To compute percentages, divide the corresponding counts by denominators guarded by `NULLIF(...,0)`, while checking manifests and missing-key counts.

### 8.3. Classifying Replays and Event-ID Conflicts

```sql
WITH event_groups AS (
    SELECT
        source_system,
        event_id,
        COUNT(*) AS delivery_rows,
        COUNT(DISTINCT payload_hash) AS known_hash_variants,
        COUNT(*) FILTER (
            WHERE payload_hash IS NULL
        ) AS missing_hash_rows,
        MIN(ingested_at) AS first_delivery,
        MAX(ingested_at) AS last_delivery
    FROM order_events
    WHERE batch_id = :batch_id
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY source_system, event_id
)
SELECT
    source_system,
    event_id,
    delivery_rows,
    known_hash_variants,
    missing_hash_rows,
    CASE
        WHEN delivery_rows = 1 THEN 'ONE_DELIVERY'
        WHEN missing_hash_rows > 0 THEN 'INSUFFICIENT_DATA'
        WHEN known_hash_variants > 1 THEN 'CONFLICTING_IDENTITY'
        ELSE 'DUPLICATE_DELIVERY_CANDIDATE'
    END AS classification
FROM event_groups
WHERE delivery_rows > 1
ORDER BY delivery_rows DESC, source_system, event_id;
```

This is a **screening step**, not final proof:

- `COUNT(DISTINCT payload_hash)` skips `NULL`, so `missing_hash_rows` must be counted separately.
- `DUPLICATE_DELIVERY_CANDIDATE` becomes a confirmed replay only if `event_id` is a stable identity guaranteed by the producer and hashes share semantics. A hash does not prove absolute payload equivalence.
- `CONFLICTING_IDENTITY` requires investigation: the producer may have misused an ID, the contract may allow same-ID payload edits without versioning, or hashing may lack normalization.
- The query checks duplicate event IDs **only within the filtered batch**. If replays occur **across batches**, check across the entire retention window matching the identity scope rather than grouping batch by batch.

### 8.4. Analyzing Duplicate Event Keys Across Batches

If `event_id` is lifetime-unique within each `source_system`, check across batches in the **agreed window**, without restricting to one batch:

```sql
SELECT
    source_system, event_id,
    COUNT(*) AS total_deliveries,
    COUNT(DISTINCT batch_id) AS batches_seen,
    MIN(ingested_at) AS first_seen,
    MAX(ingested_at) AS last_seen
FROM order_events
WHERE ingested_at >= :window_start
  AND ingested_at < :window_end
  AND event_id IS NOT NULL
  AND source_system IS NOT NULL
GROUP BY source_system, event_id
HAVING COUNT(*) > 1
ORDER BY total_deliveries DESC;
```

Even this window **does not prove zero duplicates outside the window**; retention and backfills can span further. Strong deduplication requires an **idempotency state** store or a unique constraint covering the contracted lifespan.

### 8.5. Never Use `SELECT DISTINCT` to Mask JOIN Bugs

Suppose `orders_current` has one row per order while `order_lines` has multiple line items:

```sql
-- One order has 3 line items -> JOIN returns 3 rows; that is a 1-n relation.
SELECT o.order_id, o.order_status, l.line_id
FROM orders_current AS o
JOIN order_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
WHERE o.batch_id = :batch_id;
```

Seeing `order_id` repeat in the JOIN result **does not mean `orders_current` has duplicates**. If the target grain is one row per order, **aggregate to the order grain before joining**:

```sql
WITH line_agg AS (
    SELECT
        source_system, order_id,
        COUNT(*) AS line_count,
        SUM(line_amount_minor::numeric) AS total_line_amount_minor
    FROM order_lines
    GROUP BY source_system, order_id
)
SELECT
    o.source_system, o.order_id, o.order_status,
    a.line_count, a.total_line_amount_minor
FROM orders_current AS o
LEFT JOIN line_agg AS a
  ON a.source_system = o.source_system
 AND a.order_id = o.order_id
WHERE o.batch_id = :batch_id;
```

If a lookup table like `line_agg` ought to be one row per key yet still causes fanout, inspect the data and join keys. **`SELECT DISTINCT` cannot fix broken logic**: it may merely strip identical rows while hiding multiplied counts and corrupting monetary totals or event counts.

## 9. Uniqueness Rules in the Database and Ingest Layer

### 9.1. Unique Keys in Current Tables

In a **current** table holding only one state per order per source:

```sql
-- Depending on the actual model, tenant_id or additional business scope may be needed.
CREATE UNIQUE INDEX uq_orders_current_source_order
ON orders_current (source_system, order_id);
```

**Example assumption:** `orders_current` does not store multiple snapshots by `batch_id`, only the system-wide current state. If the table **stores multiple snapshots**, indexing `(source_system, order_id)` alone would be wrong: include `snapshot_id` or `batch_id` per contract.

A simple PostgreSQL unique index allows multiple rows with `NULL` in a key column by default. Enforcing "key always present" requires `NOT NULL` or completeness checks; do not assume a unique index solves missing keys. If the table already has duplicates, index creation will fail and requires prior investigation.

### 9.2. Deduplicating Events by Event Key

For a target table designed to **keep only one canonical record per event**:

```sql
-- One canonical row per verified event.
CREATE TABLE canonical_order_events (
    source_system text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_seq bigint NOT NULL,
    event_type text NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (source_system, event_id)
);
```

Writes can be made idempotent:

```sql
INSERT INTO canonical_order_events (
    source_system, event_id, order_id, event_seq, event_type, payload_hash
)
VALUES (
    :source_system, :event_id, :order_id, :event_seq, :event_type, :payload_hash
)
ON CONFLICT (source_system, event_id) DO NOTHING;
```

**Warning:** `ON CONFLICT DO NOTHING` prevents inserting a **new row** for the same event key, yet **fails to detect duplicate-ID events carrying conflicting payloads**. For safety, after a conflict, read back the canonical record and compare `payload_hash` **and critical business fields**, logging `CONFLICTING_IDENTITY` if they differ; or use an atomic/transactional workflow designed not to drop conflict alerts.

In high-reliability systems, use an inbox table with the event key and processing status **in the same transaction** as business updates; on retry, operations must remain idempotent. This differs from assuming broker "exactly once" automatically ensures every external database/API side effect happens once.

### 9.3. `ROW_NUMBER()` Helps When Paired with a Row-Selection Policy

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY ingested_at, ingest_id
        ) AS delivery_rank
    FROM order_events AS e
    WHERE batch_id = :batch_id
)
SELECT *
FROM ranked
WHERE delivery_rank = 1;
```

This only **selects one representative delivery** and does not automatically prove the remaining rows are safe to discard. Before applying it:

- Ensure `ingest_id` has a stable ordering suitable as a tie-breaker.
- Prove rows sharing an event key **do not conflict**; if they do, route them to an investigation queue.
- Never use this to obtain the latest state of an **entity**: partition by entity key and order by verified `event_seq`/version, not ingestion order.
- Check across batches, CDC, and backfills; a per-batch run can miss copies in other batches.

## 10. Java 17: Distinguishing Replays from New Events

The code below models a simple classifier grounded in producer-guaranteed event identity. `Event` holds normalized business fields; `canonicalPayload` in this example is a consistent string built by the caller from a **fixed list of business fields**, excluding `ingestId` or receipt timestamp.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class EventUniquenessClassifier {
    enum Outcome {
        FIRST_EVENT,
        DUPLICATE_DELIVERY,
        CONFLICTING_IDENTITY,
        INSUFFICIENT_DATA
    }

    record Event(
        String sourceSystem,
        String eventId,
        String orderId,
        long eventSeq,
        String eventType,
        String canonicalPayload
    ) {}

    record Key(String sourceSystem, String eventId) {}

    record Assessment(Outcome outcome, String reasonCode) {}

    private final Map<Key, Event> seen = new HashMap<>();

    public Assessment assess(Event incoming) {
        Objects.requireNonNull(incoming, "incoming");
        if (blank(incoming.sourceSystem())
                || blank(incoming.eventId())
                || blank(incoming.orderId())
                || blank(incoming.eventType())
                || incoming.eventSeq() <= 0
                || incoming.canonicalPayload() == null) {
            return new Assessment(
                Outcome.INSUFFICIENT_DATA, "MISSING_EVENT_IDENTITY_OR_CONTEXT"
            );
        }

        Key key = new Key(incoming.sourceSystem(), incoming.eventId());
        Event previous = seen.get(key);
        if (previous == null) {
            seen.put(key, incoming);
            return new Assessment(Outcome.FIRST_EVENT, "NEW_EVENT_KEY");
        }

        boolean sameMeaning =
            Objects.equals(previous.orderId(), incoming.orderId())
            && previous.eventSeq() == incoming.eventSeq()
            && Objects.equals(previous.eventType(), incoming.eventType())
            && Objects.equals(previous.canonicalPayload(),
                              incoming.canonicalPayload());

        if (sameMeaning) {
            return new Assessment(
                Outcome.DUPLICATE_DELIVERY, "SAME_EVENT_ID_AND_CONTENT"
            );
        }
        return new Assessment(
            Outcome.CONFLICTING_IDENTITY, "EVENT_ID_REUSED_WITH_DIFFERENT_DATA"
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Interpretation:** E01, E02, and E03 share `orderId` yet have different `eventId`s, so all three initially return `FIRST_EVENT`. Resending E02 with the same payload yields `DUPLICATE_DELIVERY`. Resending E02 with different data yields `CONFLICTING_IDENTITY`.

### 10.1. Limitations of This Example

- `HashMap` lives only inside **one process**: restarts, scaling out consumers, or stream repartitioning lose state. Production requires **persistent state** or unique constraints with transaction handling and contracted retention.
- The code is **not thread-safe**. With concurrent threads, locking or atomic operations are needed so two threads do not both see "event absent" and trigger business effects twice.
- `canonicalPayload` is not a source of truth on its own; callers must normalize deterministically with a `schema_version` and clear rules. For financial flows, compare key fields directly rather than relying solely on hashes.
- If a producer may **modify the same event ID across versions**, the key must include or verify the version per contract; this code treats edits as conflicts.
- `FIRST_EVENT` does **not** mean the event is valid in content or sequence; check data types, allowed codes, `eventSeq`, states, and accuracy separately.
- `DUPLICATE_DELIVERY` can be expected transport behavior; whether the system reports `FAIL`, warns, or skips reprocessing depends on the contract and measurement layer.

### 10.2. Ensuring Business Effects Do Not Execute Twice

Suppose a consumer receives `PAYMENT_CAPTURED`. If a retry runs the event twice, it must **not** call an invoicing API twice or double-count revenue.

A *transactional inbox* pattern typically:

1. Starts a transaction on the target database.
2. Inserts `(source_system,event_id)` into an inbox table guarded by a unique constraint.
3. If the event was already processed, verifies payload/version and skips reapplying effects.
4. If new and valid, updates business tables and marks processed **in the same transaction**, then commits.
5. For **external side effects** (HTTP APIs, email, etc.), design idempotency keys or **outbox/retry** flows; a DB transaction alone cannot span external APIs.

Never assume a separate `SELECT` check followed by an independent `INSERT` is safe: concurrent consumers create *race conditions*. Atomic locking/constraints and conflict handling are essential.

## 11. Multiple Valid Events Can Still Violate Other Rules

An event log with unique `event_id`s can still contain other defects:

| Observed Data | `event_id` Uniqueness | Other Rules to Check |
| --- | --- | --- |
| `CREATED`, `PAID`, `SHIPPED` with distinct IDs | **Passes** | Sequence and timestamp validity. |
| Two `PAYMENT_CAPTURED` events with different IDs for the same order | **May pass** | Double charge, valid installment split, or broken business idempotency? |
| `PAID` event with `amount = -100` | Unique event ID | Amount validity, accuracy against documents. |
| `SHIPPED` arrives before `PAID` by ingest time | Unique event ID | Event sequence consistency and ingest lag; do not judge by ingest time. |
| Missing `CREATED` event due to dropped batch | Received events have unique IDs | Source-level completeness and timeliness. |
| Two different event IDs with identical `NOTE_ADDED` payload | Unique event ID | May be two valid notes; requires business identity to prevent duplicate actions. |

**Uniqueness** answers "does an identity at this grain and scope appear more times than allowed?". It does **not** directly answer "was each order charged only once?": payments can have installments, captures/refunds, and multiple attempts. Business rules must define which charges may repeat and how amounts sum.

### 11.1. Matching Timestamps Do Not Prove Replay

Two events sharing `order_id`, `event_type`, and `event_time` down to the millisecond can still be distinct if the source clock has coarse resolution, timestamps are batched, or a user genuinely acted twice. Likewise, identical `amount` or `payload_hash` does not prove a single event.

Prioritize business-meaningful IDs, transaction positions, idempotency keys, and producer evidence. When evidence is missing, mark `INSUFFICIENT_DATA` for investigation rather than deleting.

### 11.2. Effective Intervals in Entity History

With SCD Type 2, two records for the same entity can be valid if their `[valid_from, valid_to)` intervals **do not overlap** and the active record count matches the contract. Check open current records:

```sql
SELECT
    source_system,
    customer_id,
    COUNT(*) AS open_versions
FROM customer_address_history
WHERE valid_to IS NULL
GROUP BY source_system, customer_id
HAVING COUNT(*) > 1;
```

This query detects only **multiple open records**; it does not check **closed historical intervals that overlap**. Checking all intervals requires an overlap rule on the same key using consistent closed/open bounds, alongside verifying `valid_from`/`valid_to` completeness and chronological order.

## 12. Detecting False Positives, False Negatives, and Measuring Rule Quality

### 12.1. Common False Positives

Running `GROUP BY order_id HAVING COUNT(*) > 1` on an event log flags nearly every multi-state order as a "duplicate." That is a **grain-mismatch false positive**.

Deduplicating solely on payload can also drop two valid identical events—for instance, two survey responses to a question both answering `YES`, carrying two contract-permitted attempt IDs.

### 12.2. Common False Negatives

- Checking only `(batch_id,event_id)`, allowing **cross-batch** replays to go undetected even when event IDs must be history-wide unique.
- Checking duplicate `order_id` in `orders_current` without including `source_system` when scoped by source, causing false positives; or omitting `tenant_id` from the key, conflating tenants.
- Slapping `DISTINCT` after a broken `JOIN` and losing track of multiplied rows.
- Ignoring `NULL` inside `COUNT(DISTINCT)` without a key-completeness rule.
- Producer retrying a **payment** while generating a **new event ID** each time; event-ID deduplication misses the business duplicate, requiring a transaction idempotency key.

### 12.3. Evaluating Detectors Against Ground Truth

When a dataset labeled by business/producer owners is available:

```text
TP = predicted duplicate, and truly duplicate per contract
FP = predicted duplicate, yet actually multiple valid events
FN = predicted non-duplicate, yet actually duplicate
TN = predicted non-duplicate, and truly non-duplicate

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
```

If you inspect only groups flagged by the detector, **you cannot measure FN** in the unflagged portion. Labels must match the exact **grain/scope**: never use the count of *orders* having multiple events as ground truth for an *event-ID duplication* rule. Unidentified or inconclusive cases must not be pushed into `TN`.

## 13. Pipeline Operations and Handling Erroneous Records

```mermaid
flowchart LR
    A["Source + event contract + manifest"] --> B["Ingest raw, preserve delivery ID"]
    B --> C["Profile keys, grain, NULLs, versions"]
    C --> D["Uniqueness rules by event/snapshot"]
    D --> E{"Outcome"}
    E -->|Valid new event| F["Apply idempotently, update snapshot"]
    E -->|Confirmed replay| G["Skip reapplying effect; log metric"]
    E -->|Key/payload conflict| H["Quarantine and reconcile producer"]
    E -->|Missing evidence| I["INSUFFICIENT_DATA, owner, recheck"]
    F --> J["Check consistency, accuracy, completeness, freshness"]
    G --> J
    H --> K["Fix source/version, safe reprocess"]
    I --> K
    K --> D
    J --> L["Dashboard uniqueness, latency, coverage"]
```

### 13.1. Information to Persist in Evaluation Results

```yaml
run_id: "dq-20261210-1200"
dataset: "sales.order_events"
batch_id: "orders-20261210-11"
grain: "one_delivery_of_order_event"
source_system: "WEB_A"
order_id: "O100"
event_id: "E02"
ingest_id: "I04"
rule_id: "EVENT_ID_UNIQUENESS"
rule_version: "1.0"
classification: "DUPLICATE_DELIVERY"
outcome: "PASS"
reason_code: "IDEMPOTENT_REPLAY_CONFIRMED"
canonical_payload_version: "v1"
reference_event_id: "E02"
evaluated_at: "2026-12-10T12:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-stream-platform"
```

In this example, `outcome: PASS` reflects a **consumer policy that accepts safely handled replays**, **not** that deliveries were unique in raw. If a KPI targets "one delivery per event," the same replay could be reported as `FAIL` by a separate **delivery operations rule**. Always disclose **which layer the rule measures and its acceptance policy**. This is an illustrative schema, not a mandatory convention.

### 13.2. Do Not Auto-Delete Records Without Sufficient Evidence

For **confirmed duplicate deliveries**: keep one canonical record for business processing without reapplying side effects; store redelivery events and metrics to monitor the broker.

For **conflicting event IDs**: quarantine the conflicting group and reconcile against producer/transaction logs; never apply `MIN`, `MAX`, or "first row wins" without justification.

For **duplicate snapshots**: trace the ingestion/upsert/JOIN root cause, verify the true state version, fix the source, or rebuild the snapshot safely.

For **multiple valid events**: retain all history; apply projections solely in confirmed sequence/version order.

For **missing keys**: retain raw records, completeness failures, and `INSUFFICIENT_DATA` for key-dependent rules; do not invent a shared fake key `UNKNOWN`.

### 13.3. What Metrics Belong on a Dashboard?

| Metric | Governance Question | Scope / Denominator |
| --- | --- | --- |
| Delivery count and distinct event IDs | Is the stream experiencing heavy retries? | By source, time window, and contract ID. |
| `replay_delivery_rows` | How many confirmed redeliveries occurred? | Deliveries, not entities. |
| `conflicting_event_keys` | Are event keys reused with differing contents? | Count of conflicting event-key groups. |
| `duplicate_snapshot_key_groups` | Does the current snapshot have multiple rows per business key? | Entity keys by snapshot and source. |
| `missing_event_id_rows` | How many events lack identity? | Total deliveries in scope. |
| `INSUFFICIENT_DATA` rate / age | How many groups remain inconclusive for duplication? | Groups needing evidence, wait duration. |
| Detector precision / recall | Are we raising false positives or missing true duplicates? | Labeled set at matching grain, published coverage. |
| Arrival / expected-event coverage | Are events missing despite high delivery counts? | Manifest event IDs/sequences and watermarks. |
| P95 processing latency and replay count | Is the idempotent pipeline slow or expensive? | By batch/consumer; measured from real telemetry. |

When computing rates, always disclose numerator/denominator, `NULL` exclusion, time window, and source completeness. Never share one vague "duplicate rate" across both event streams and snapshots.

## 14. Practice Exercises

### Exercise 1 — Classifying by Grain

A source sends these rows:

| `event_id` | `order_id` | `event_type` | `event_seq` | Hash |
| --- | --- | --- | ---: | --- |
| E10 | O20 | CREATED | 1 | H10 |
| E11 | O20 | PAID | 2 | H11 |
| E12 | O20 | SHIPPED | 3 | H12 |
| E11 | O20 | PAID | 2 | H11 |
| E11 | O20 | CANCELLED | 2 | H13 |
| E13 | O21 | CREATED | 1 | H14 |

**Task:** Classify group O20 by **entity key**, **event key**, redelivery, and conflict.

**Suggested answer:** O20 has multiple valid events E10/E11/E12 at the event-log grain. E11 redelivered with hash H11 is a duplicate-delivery candidate. E11 with hash H13 and a different status is an identity conflict requiring reconciliation. Never delete E10/E12 merely because `order_id = O20`.

### Exercise 2 — Choosing Uniqueness Keys

Propose the grain and key for:

1. Current snapshot of orders from multiple sources.
2. Event log where `event_id` is per-source.
3. Versioned status history of an order.
4. Line items within each order.
5. A payment request that may retry yet must execute at most one charge.

**Guidance:** (1) `(source_system,order_id)`; (2) `(source_system,event_id)`; (3) `(source_system,order_id,version)`; (4) `(source_system,order_id,line_id)`; (5) use a **payment-operation idempotency key** scoped to producer/merchant and contract, not just the per-send event ID.

### Exercise 3 — Computing Snapshot Duplicate Rates

A current table has 1,020 rows with zero missing keys. Twenty business keys appear twice, while all other keys appear once.

**Question:** How many distinct keys, excess rows, and what is the percentage of rows in duplicate groups?

**Answer:**

```text
duplicate_key_groups = 20
rows_in_duplicate_groups = 20 * 2 = 40
extra_rows_beyond_one_per_key = 20
distinct_known_keys = 1,020 - 20 = 1,000
affected_row_rate = 40 / 1,020 ≈ 3.92%
extra_row_rate = 20 / 1,020 ≈ 1.96%
affected_key_rate = 20 / 1,000 = 2.00%
```

The three denominators **are not interchangeable**. If missing keys exist, report them separately rather than treating them as one valid entity.

### Exercise 4 — Why Is `SELECT DISTINCT` Dangerous?

Order `O20` has three line items and one row in `orders_current`. Joining order to line items yields three `O20` rows.

**Task:** Explain why this is not a duplicate in the current table, and write a way to get **one row per order** without losing monetary totals.

**Hint:** Compute `SUM(line_amount_minor)` and `COUNT(*)` by `(source_system,order_id)` inside a CTE, then JOIN with current as in Section 8.5. Do not use `DISTINCT order_id` to drop two line items.

### Exercise 5 — Designing Idempotency for an Event Stream

Input: the broker delivers `PAYMENT_CAPTURED` with the same `event_id` three times, while consumers may run concurrently across two workers.

**Task:** Describe how to avoid adding revenue three times. Should each worker simply check an in-process `HashMap`?

**Answer:** No. Shared/persistent state and uniqueness constraints are required; use a transactional inbox to check and record the event key while updating revenue in one atomic transaction. For external APIs outside the DB, use corresponding idempotency keys/outbox patterns. Distinguish confirmed replays from two real charge transactions carrying different idempotency keys.

### Exercise 6 — True or False Assessment

| Statement | True/False | Reason |
| --- | --- | --- |
| "An `order_id` appearing multiple times in an event log is always duplicate data." | **False** | One order has multiple valid events. |
| "An event ID appearing twice with differing payloads can still safely keep the later row." | **False** | A version contract and evidence are required to determine the right record. |
| "`COUNT(DISTINCT order_id)` also checks `NULL` keys." | **False** | `NULL` is ignored; a separate completeness rule is needed. |
| "Two payment events with different IDs can be two real charges." | **True** | Check payment business logic and idempotency keys before merging. |
| "Retries from at-least-once delivery can create valid duplicate deliveries." | **True** | Consumers must be idempotent; it is not necessarily a business error. |
| "`SELECT DISTINCT` after a JOIN is a sure fix for fanout bugs." | **False** | Can hide wrong joins and lose multi-line item data. |
| "Passing uniqueness does not prove events are ordered, accurate, and complete." | **True** | Each quality dimension must be checked independently. |
| "A current table and an event log can use two different uniqueness keys." | **True** | Due to differing grain and storage purpose. |

## 15. Key Takeaways

- **Duplicate vs. valid depends on grain:** multiple events for one order is normal; multiple rows for one order in a **one-row-per-order snapshot** violates uniqueness under that contract.
- Clearly distinguish **entity key, event key, version key, ingest key, and idempotency key**; never use `order_id` to deduplicate event history blindly.
- **Same-event replay** differs from **same-event-ID conflict** and also differs from **two real business operations** with identical payloads. Never discard data when identity or evidence is unclear.
- Use **profiling, PostgreSQL SQL, Java 17, unique constraints, and idempotent processing** to control duplicates; report missing keys, duplicate groups, excess rows, properly denominated rates, and source coverage.
- DATA_QUALITY governance must continue evaluating **completeness, validity, accuracy, consistency, and timeliness**; a duplicate-free stream can still miss events, have wrong amounts, arrive out of order, or be late.
