# Distinguishing Record Counts from Distinct Value Counts

In a data pipeline, the question “how many?” can refer to the **number of rows read**, the **number of distinct values of a field**, the **number of entities**, or the **number of actual business events**. Those four numbers are not necessarily equal. For instance, one customer buying multiple times generates multiple transactions; a redelivered event creates extra deliveries; two independent transactions can still have the same amount. Using the wrong counting method can corrupt customer metrics, revenue reports, conversion rates, and operational alerts.

Within the **Grouping and Aggregation** chapter of the **DATA_PROCESSING** module, this lesson guides you in precisely identifying the unit being counted, distinguishing `COUNT(*)` from `COUNT(DISTINCT ...)`, implementing them with Java Collections/Stream API, controlling `null` handling and equality rules, and scaling to batch, streaming, time windows, and distributed processing.

## 1. One Word “Count” Can Mean Many Different Quantities

Before writing `count()`, determine the **target entity** and **data domain**.

| Business question | Unit being counted | Right mental model |
|---|---|---|
| How many rows did the pipeline receive today? | Deliveries or input rows | Count physical records, including redeliveries prior to deduplication |
| How many unique payment events occurred? | Event identity key | Count `(sourceId,eventId)` pairs per source contract |
| How many customers generated transactions? | Normalized customer key | Count distinct `customerId` values within the analysis scope |
| How many sales channels were used? | Distinct valid `channel` values | Count the set of channel values, not row count |
| How many orders did a customer place? | Valid order events per customer | Group by customer, count order/event IDs within the exact scope |
| How many customer–transaction-day pairs occurred? | `(customerId,businessDate)` pair | Distinct over the **composite key**, not each field independently |

Two foundational concepts:

- **Record count (*row count*):** size of the set or sequence of records at a specified boundary. If a record is delivered twice, two elements can exist in the sequence.
- **Distinct value count (*distinct cardinality*):** number of elements in the **set of unique values** under a defined equality rule. Only the fields chosen as the distinct key determine whether two values match.

Given a record sequence `R` and key function `k(r)`, excluding invalid/missing keys per policy:

\[
\text{rowCount}(R) = |R|,\qquad
\text{distinctCount}_k(R)=\left|\{k(r)\mid r\in R,\;k(r)\text{ valid}\}\right|.
\]

If each record yields at most one key, `distinctCount` never exceeds the valid record count; equality holds only when all valid keys are unique. Still, **“distinct” is a contract-defined relation**, not merely whether two character strings look different.

## 2. Example Dataset: 7 Deliveries but Only 6 Events

Suppose a payment source sends the following rows. `amountCents` is normalized USD cents. `receivedRow` is merely the **delivery** ID; `eventId` is the event ID the producer guarantees to preserve on retries. `channel` may be omitted, represented by `null`.

| receivedRow | sourceId | eventId | customerId | channel | amountCents | Explanation |
|---|---|---|---|---|---:|---|
| r1 | GW | e01 | KH01 | WEB | 1000 | First event |
| r2 | GW | e02 | KH01 | WEB | 1200 | Second event |
| r3 | GW | e02 | KH01 | WEB | 1200 | **Redelivery of e02**, not a new payment |
| r4 | GW | e03 | KH02 | APP | 2000 | Another event |
| r5 | GW | e04 | KH02 | *null* | 2500 | Channel unknown |
| r6 | GW | e05 | KH03 | WEB | 700 | Another event |
| r7 | GW | e06 | KH03 | WEB | 600 | Another event |

From this table:

| Measure | Result | Reason |
|---|---:|---|
| Total rows received | **7** | Rows r1 through r7 |
| Rows with non-`null` `channel` | **6** | Only r5 lacks a channel |
| Distinct `channel` values, excluding `null` | **2** | `WEB` and `APP` |
| Distinct customers | **3** | `KH01`, `KH02`, `KH03` |
| Distinct events by `(sourceId,eventId)` | **6** | e02 appears twice yet is the same event |
| Raw sum across all seven deliveries | **9200 cents** | Includes r3's 1200 cents a second time |
| Sum after deduplicating event e02 | **8000 cents** | Excludes redelivery r3 |

**Warning:** `COUNT(DISTINCT customerId) = 3` does not tell you how many payment transactions occurred. Conversely, `COUNT(*) = 7` on received data does not reflect actual transactions because one event was redelivered. One person can have multiple events, and one event can be delivered multiple times.

## 3. SQL: Three COUNT Expressions with Three Different Meanings

Suppose table `payment_deliveries` has columns matching the sample data:

```sql
SELECT
    COUNT(*)                    AS received_rows,
    COUNT(channel)              AS rows_with_channel,
    COUNT(DISTINCT channel)     AS distinct_channels,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    COUNT(DISTINCT event_id)    AS distinct_event_ids
FROM payment_deliveries;
```

On the sample table, the results are `7, 6, 2, 3, 6` respectively.

Key differences to remember:

- `COUNT(*)` counts **every row** produced by `FROM / WHERE`, even when one or more columns are `NULL`.
- `COUNT(channel)` counts only rows where `channel` is **not `NULL`**; empty strings are still counted if stored as empty strings by the DB and permitted by contract.
- `COUNT(DISTINCT channel)` counts **distinct non-NULL values** of `channel` under the database's comparison/collation rules.

In the sample, all `eventId`s are assumed unique **within source GW**. If the table combines multiple sources where `eventId` is unique only per source, `COUNT(DISTINCT event_id)` can **undercount** when two sources happen to use the same ID. Count by composite key instead:

```sql
SELECT COUNT(*) AS unique_source_events
FROM (
    SELECT DISTINCT source_id, event_id
    FROM payment_deliveries
    WHERE source_id IS NOT NULL AND event_id IS NOT NULL
) AS event_keys;
```

This is portable SQL syntax for counting distinct key tuples. Some engines support dialect-specific syntax like `COUNT(DISTINCT a, b)`, but `NULL` semantics and support vary across systems; do not assume multi-column syntax behaves identically across all DBs. Here, missing keys are **excluded from valid stats** via `WHERE` and should be routed to an error group.

### DISTINCT Does Not Automatically Deduplicate Business Events

```sql
SELECT COUNT(DISTINCT amount_cents)
FROM payment_deliveries;
```

This returns **6** because `1000, 1200, 2000, 2500, 700, 600` are distinct, but that measures **distinct monetary amounts**, not transaction count. Two independent transactions of `1200 cents` count `1200` only once under distinct-by-amount. Similarly, `SELECT DISTINCT *` fails to eliminate redeliveries when metadata like `received_at` or `delivery_attempt` differs.

## 4. Java 17: Separating Row Count from Distinct Count

In Java Collections/Stream API, a structured record clarifies which field is being counted. This example uses `record` on **already decoded/normalized** data, with `channel = null` allowed to illustrate differences among counting methods.

```java
import java.util.List;

record PaymentRow(
    String receivedRow,
    String sourceId,
    String eventId,
    String customerId,
    String channel,
    long amountCents
) {}

record EventKey(String sourceId, String eventId) {}

class SampleRows {
    static List<PaymentRow> rows() {
        return List.of(
            new PaymentRow("r1", "GW", "e01", "KH01", "WEB", 1000),
            new PaymentRow("r2", "GW", "e02", "KH01", "WEB", 1200),
            new PaymentRow("r3", "GW", "e02", "KH01", "WEB", 1200),
            new PaymentRow("r4", "GW", "e03", "KH02", "APP", 2000),
            new PaymentRow("r5", "GW", "e04", "KH02", null, 2500),
            new PaymentRow("r6", "GW", "e05", "KH03", "WEB", 700),
            new PaymentRow("r7", "GW", "e06", "KH03", "WEB", 600)
        );
    }
}
```

Counting records:

```java
List<PaymentRow> rows = SampleRows.rows();

long receivedRows = rows.stream().count(); // 7
// With an existing List, rows.size() also returns 7 (as int).
```

Counting **non-null** or **distinct** values:

```java
import java.util.Objects;

long rowsWithChannel = rows.stream()
    .map(PaymentRow::channel)
    .filter(Objects::nonNull)
    .count();                       // 6

long distinctChannels = rows.stream()
    .map(PaymentRow::channel)
    .filter(Objects::nonNull)
    .distinct()
    .count();                       // 2

long distinctCustomers = rows.stream()
    .map(PaymentRow::customerId)
    .filter(Objects::nonNull)
    .distinct()
    .count();                       // 3

long distinctEventKeys = rows.stream()
    .map(r -> new EventKey(r.sourceId(), r.eventId()))
    .distinct()
    .count();                       // 6
```

**Read the operation order carefully:** `map(PaymentRow::channel)` projects each record to a channel value; `filter(Objects::nonNull)` drops unknown values; `distinct()` keeps each distinct value once; `count()` counts the remaining values.

`Stream.distinct()` relies on `equals/hashCode` (for object streams) to determine uniqueness. Java's `distinct()` **retains one `null`** as a distinct value; therefore, to match SQL's `COUNT(DISTINCT channel)`, filter out `null` before calling `distinct()`, as shown. Calling `rows.stream().map(PaymentRow::channel).distinct().count()` yields **3** on the sample because it counts `WEB`, `APP`, and one `null`.

**Counting customers does not equal counting events.** `distinctCustomers` is 3, while `distinctEventKeys` is 6. Both are right for **the unit each operation uses as its key**.

## 5. “Distinct” Depends on Comparison and Normalization Contracts

Two values that look equivalent to a reader may differ under Java `equals`, or be compared differently under DB collations.

| Value A | Value B | Can mean the same? | Rule to declare |
|---|---|---|---|
| `"KH01"` | `" kh01 "` | Yes, **if** ID is case-insensitive and whitespace is trimmed | Normalize ID before distinct |
| `"Web"` | `"WEB"` | Yes, if channel is a case-insensitive enum | Map to canonical enum/value |
| `"1.0"` | `"1.00"` | Same numeric value arithmetically | Parse to numeric/canonical unit |
| `1000 ms` | `1 s` | Same duration | Convert units |
| `"2026-11-29T09:00+07:00"` | `"2026-11-29T02:00Z"` | Same instant | Parse to `Instant` |
| `null` | `""` | **Not by default** | Separate missing data from empty string |

Example normalizing customer IDs **only when permitted by the source contract**:

```java
import java.util.Locale;
import java.util.Objects;

long normalizedDistinctCustomers = rows.stream()
    .map(PaymentRow::customerId)
    .filter(Objects::nonNull)
    .map(String::strip)
    .filter(id -> !id.isEmpty())
    .map(id -> id.toUpperCase(Locale.ROOT))
    .distinct()
    .count();
```

Never blindly uppercase or strip accents from person names or technical identifiers: `"ab"` and `"AB"` may identify two different entities in a case-sensitive system. The policy must come from the **identity contract**. In a multi-tenant system, the counting key usually must include `(tenantId, customerId)` to avoid merging IDs across tenants.

### Decimal Pitfall with `BigDecimal`

Java distinguishes `equals` from value comparison via `compareTo`:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

boolean sameByEquals = a.equals(b);            // false
boolean sameNumericValue = a.compareTo(b) == 0; // true
```

`HashSet` and `Stream.distinct()` rely on `equals/hashCode`, so running `distinct` directly on `BigDecimal` counts `1.0` and `1.00` as **two distinct values** because their `scale` differs. If you need distinct **numeric values**, convert to a canonical numeric representation (e.g., **integer cents** for two-decimal USD amounts) before inserting into a `Set`. Do not blindly call `stripTrailingZeros()` on all inputs if source precision/scale carries business meaning.

## 6. Grouping and Counting: Two Metrics per Group

Suppose we want to see how many rows each channel receives and how many distinct customers it serves. For `null` data, we choose to route those rows into a **`MISSING` group** so we can still reconcile total input.

`Collectors.groupingBy` does not allow a classifier to return a `null` key. Therefore, do not pass `PaymentRow::channel` directly into `groupingBy` if `channel` can be null; normalize to a declared **non-null** group.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

enum ChannelGroup { WEB, APP, MISSING }

class ChannelCounts {
    static ChannelGroup groupOf(PaymentRow row) {
        if (row.channel() == null) {
            return ChannelGroup.MISSING;
        }
        return switch (row.channel()) {
            case "WEB" -> ChannelGroup.WEB;
            case "APP" -> ChannelGroup.APP;
            default -> throw new IllegalArgumentException(
                "Unsupported channel: " + row.channel());
        };
    }

    static Map<ChannelGroup, Long> rowsByChannel(
            List<PaymentRow> rows) {
        return rows.stream().collect(Collectors.groupingBy(
            ChannelCounts::groupOf,
            Collectors.counting()
        ));
    }

    static Map<ChannelGroup, Long> customersByChannel(
            List<PaymentRow> rows) {
        return rows.stream().collect(Collectors.groupingBy(
            ChannelCounts::groupOf,
            Collectors.mapping(
                PaymentRow::customerId,
                Collectors.collectingAndThen(
                    Collectors.toSet(),
                    set -> (long) set.size()
                )
            )
        ));
    }
}
```

Result:

| Channel group | Received rows | Distinct `customerId`s |
|---|---:|---:|
| WEB | 5 | 2 (`KH01`, `KH03`) |
| APP | 1 | 1 (`KH02`) |
| MISSING | 1 | 1 (`KH02`) |
| **Sum across groups** | **7** | **4 if added mechanically** |

**Key subtlety:** the total number of distinct customers across the whole table is **3**, not 4. Customer `KH02` appears in both APP and MISSING, so it is counted in **both groups**, yet counts as **one customer** globally.

\[
|A \cup B| = |A| + |B| - |A \cap B|.
\]

Never sum per-region, per-product, per-channel, or per-window `distinct customers` to derive global distincts if a customer can appear in multiple groups. For an exact global count, merge the **sets of customer keys** or use a mergeable distinct estimation algorithm.

**Precondition of `customersByChannel`:** `customerId` has already been validated non-null and normalized. Otherwise, `Collectors.toSet()` could store a `null` as a value, violating the “count valid customers” contract; filter or route invalid rows to an error stream before grouping. For large datasets, `toSet()` retains every distinct ID in memory; alternatives are covered below.

## 7. Real Event Count vs. Delivery Count: Handle Replays Before Aggregation

In the sample table there are **7 deliveries but 6 event IDs**. However, `distinct` by ID alone only tells you “there are 6 keys”. It does not prove that the payloads of two rows sharing an ID **actually represent the same event**. If a producer accidentally reuses an `eventId` for two different amounts, silently dropping the second row masks a bug.

A deduplication step can retain the first occurrence's payload, inspect subsequent rows with the same key, and raise conflicts. For the illustrative dataset, `receivedRow` is **delivery** metadata and must **not** be included in business payload equality:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

class UniquePayments {
    static List<PaymentRow> onePerEvent(List<PaymentRow> rows) {
        Map<EventKey, PaymentRow> first = new LinkedHashMap<>();
        for (PaymentRow row : rows) {
            if (row.sourceId() == null || row.sourceId().isBlank()
                    || row.eventId() == null || row.eventId().isBlank()
                    || row.customerId() == null || row.customerId().isBlank()
                    || row.amountCents() <= 0) {
                throw new IllegalArgumentException("Invalid payment identity");
            }

            EventKey key = new EventKey(row.sourceId(), row.eventId());
            PaymentRow old = first.putIfAbsent(key, row);
            if (old != null) {
                boolean sameBusinessPayload =
                    Objects.equals(old.customerId(), row.customerId())
                    && Objects.equals(old.channel(), row.channel())
                    && old.amountCents() == row.amountCents();

                if (!sameBusinessPayload) {
                    throw new IllegalStateException(
                        "Same event key, conflicting payload: " + key);
                }
            }
        }
        return List.copyOf(first.values());
    }
}
```

Usage:

```java
List<PaymentRow> received = SampleRows.rows();
List<PaymentRow> uniqueEvents = UniquePayments.onePerEvent(received);

long receivedCount = received.size();     // 7
long eventCount = uniqueEvents.size();    // 6

long rawTotalCents = received.stream()
    .mapToLong(PaymentRow::amountCents)
    .reduce(0L, Math::addExact);          // 9200

long uniqueTotalCents = uniqueEvents.stream()
    .mapToLong(PaymentRow::amountCents)
    .reduce(0L, Math::addExact);          // 8000
```

This function targets **bounded, normalized data** and omits event timestamps or business statuses; in production, all fields defining immutable event meaning must be compared, such as `eventTime`, `currency`, `type`, and schema version. If events support versioned updates, model `revision`/`sequence` per contract instead of treating any content change as an error.

**Important:** a redelivered event does not mean any two transactions with **identical payloads** are duplicates. Two rows with different `eventId`s and equal `amountCents` must still be counted as two valid events when IDs guarantee independence. Conversely, running `distinct().count()` on the entire `PaymentRow` treats r2/r3 as **two different records** because `receivedRow` differs.

## 8. Distinguishing COUNT Levels Across Joins and Filters

**At which boundary** you count determines the meaning of the numbers:

```text
Source: 7 deliveries
  |
  +-- validate --> 7 valid
  |
  +-- deduplicate by event identity --> 6 valid events
  |
  +-- filter by business status --> X eligible events
  |
  +-- join with catalog/customer --> can emit 0, 1, or N rows per event
  |
  +-- group/aggregate --> metrics by key
```

If `COUNT(*)` increases after a join, it does not mean more events arrived: one event may have matched **multiple reference rows**. For instance:

| Left side | Right side | Result |
|---|---|---|
| 3 unique payments | Each payment matches 1 customer | Join yields 3 rows |
| 3 unique payments | Each payment matches 2 customer tags (1:N) | Join yields **6 rows** |

`COUNT(*) = 6` after the second join is the **joined row count**, not six payments. `COUNT(DISTINCT eventKey) = 3` may recover the distinct payment count, yet it cannot fix a doubled monetary total if `SUM(amount)` runs over all six rows. Fix the **join cardinality**, choose the point-in-time reference record, or aggregate at the appropriate boundary.

Similarly, `filter` alters the record count within statistical scope. “Customers with successful orders” should count distinct `customerId` **after selecting successful orders**, not distinct customers across all events including failed attempts.

When reporting ratios, numerator and denominator must share the **same scope**:

```text
unique_customers_with_success / unique_customers_with_attempt
```

Do not mix `rows_with_success` in the numerator with `distinct_customers` in the denominator and call it “customer success rate”. One customer can make multiple attempts, producing ratios exceeding 100% or hard-to-interpret metrics.

## 9. Distinct Counting in Large Batches: Memory, Ordering, and Missing Data

For small `List`s, `map(...).distinct().count()` or `HashSet` is convenient. However, **exact distinct counting** generally requires remembering seen keys or an equivalent mechanism. At millions or billions of keys, choose deliberately:

| Approach | Characteristics | Trade-offs |
|---|---|---|
| In-RAM `HashSet<Key>` | Exact, simple, fast average lookup | Memory grows with distinct key count |
| Sort by key then count key transitions | Exact if sorted globally under contract | Requires `O(n log n)` sort; large data may need external sort |
| Database `COUNT(DISTINCT key)` | Leverages engine/indexes/optimizer | Depends on DB capacity and query resources |
| Hash partitioning by key | Splits into buckets, each key goes to one bucket | Must preserve hash/namespace and handle skew |
| HyperLogLog / cardinality estimation | Much smaller memory than exact key sets | **Approximate result**, cannot retrieve individual IDs |

**Do not use a Bloom filter as an exact distinct counter:** Bloom filters have false positives and do not directly track exact unique counts; dropping records based on “probably seen” risks losing real events.

Partitioning by key `k` and computing exact distincts per bucket allows **summing per-bucket distinct counts** only when **every key maps to exactly one bucket**. That differs from partitioning by data source or time, where the same customer can appear across multiple partitions and get double-counted.

### Missing Values

Three handling options exist depending on requirements:

1. **Exclude missing values:** match SQL `COUNT(DISTINCT col)` and track `missing_count` separately.
2. **Count “unknown” as a category:** route missing values to `MISSING` for data quality analysis, clearly stating it does not represent a real customer/entity.
3. **Reject records missing the key:** if `customerId` is mandatory for the report, quarantine it rather than distorting counts.

Never silently convert `null` to an empty string or a real ID. If using a sentinel like `"UNKNOWN"`, ensure it is **explicitly reserved** or use a separate enum/type so it cannot collide with source IDs.

## 10. Distributed Processing: COUNT Is Additive, DISTINCT Is Not

Row count is additive when partitions are **disjoint by delivery**:

\[
\text{rowsGlobal}=\sum_p \text{rowsInPartition}_p.
\]

Distinct counting is fundamentally different. Suppose:

```text
Partition A: {KH01, KH02}  -> distinct = 2
Partition B: {KH02, KH03}  -> distinct = 2

Adding 2 + 2 = 4 (wrong global distinct)
Set union: {KH01, KH02, KH03} -> distinct = 3
```

For an **exact** result, you must either:

- Merge the key sets then count, or
- Repartition by the **distinct key** so each value belongs to one owner/bucket and sum unique counts from those buckets.

When using an approximate sketch such as **HyperLogLog**, workers can merge compatible sketches to estimate global distincts. Sketches must share identical normalization, hash function/seed, and compatible precision configs; never simply add per-partition estimates.

A `COUNT(*)` sum distributes easily because each partition holds one integer counter. **DISTINCT requires per-key state**, making it far more sensitive to uneven distributions, key skew, late updates, and state retention limits.

### Determinism Across Workers

If worker A normalizes `"kh01"` to `"KH01"` while worker B leaves `"kh01"` as is, distinct counts vary depending on where data routes. Unify schema versions, locale/Unicode rules, source identifiers, units, timezones, and partition keys **before grouping and distinct counting**.

Standard mutable structures like `HashSet` are not thread-safe under concurrent modification. `parallelStream().distinct()` can help on bounded data, yet it provides no cross-worker shared state, no checkpointing, and no substitute for a distributed runtime.

## 11. Streaming: Windowed Distinct Counts, State, and Time

In continuous streams, “how many distinct customers?” must be anchored to a **time scope or dataset boundary**:

| Measure | Meaning | State required |
|---|---|---|
| “All-time” distinct | Unique keys over entire observed history | Grows unboundedly with keys; needs retention/approximation policy |
| Distinct in 5-minute event-time | Keys appearing in a specific window | Key set or sketch **per window** |
| Distinct in trailing 24 hours | Keys appearing at least once in sliding interval | Window/contribution tracking, handling keys leaving the interval |
| Currently active distinct | Entities currently in active state | Entity state, updates and deletes; not merely an append-only set of IDs |

One person appearing in two 5-minute windows is counted once **in each window**, yet remains one customer at the daily level. In overlapping sliding windows, one event can belong to **multiple windows**. Thus summing per-window distinct counts does not equal daily distinct counts.

### Watermarks and Late Events

With an event-time window `[10:00, 10:05)`, window assignment must use the normalized event timestamp, not ingestion time. **Watermarks** tell the runtime when to emit or close results per policy; they do not strictly guarantee no late events remain.

If a new customer for an old window arrives late, the system can:

- Allow **recomputing/updating the distinct count** and upserting by window key plus revision.
- Route late records to a reconciliation branch.
- Reject past the declared allowed lateness, logging counts and reasons.

Which option applies is part of the reporting contract. If a sink simply appends a new total on each window update, consumers may mistakenly sum totals that replace one another; define appropriate **update/retraction/upsert** semantics.

### Replay and TTL

Redelivered events may increase processing `COUNT(*)` if a counter tracks every delivery attempt. However, distinct event IDs should increment only on the first occurrence **within active state scope**. If deduplication state has a 24-hour TTL, a replay after one week may be treated as new; do not claim “eternal deduplication”.

When counting distincts per window, coordinate:

1. Event IDs and source deduplication policies;
2. The target distinct key, e.g., `customerId`;
3. Event-time windows, watermarks, and allowed lateness;
4. State/checkpoints, key retention TTL, and eviction logic;
5. Versioned/keyed output updates with idempotent sink writes.

**Java `Stream` does not provide** checkpoints, watermarks, backpressure, window state, or end-to-end exactly-once. The `distinct()`/`count()` examples shown here target bounded datasets; applying them to an unbounded stream without a completion boundary will not produce finite outputs as described.

## 12. Approximate Counting When Cardinality Is Massive

When counting distinct visitors at massive scale where bounded error is acceptable, **HyperLogLog (HLL)** is a common cardinality estimation family. Rather than storing every ID like a `HashSet`, HLL maintains a compact hash-based summary that supports merging compatible states.

| Criterion | Exact counting with Set | Estimation with HLL |
|---|---|---|
| Result | Exact over input key set and equality rules | Approximate; carries statistical error |
| Memory | Scales with distinct key count | Depends on configured sketch precision |
| Retrieve individual IDs? | Possible while retaining the set | No |
| Distributed | Merge key sets or repartition by key | Merge compatible sketches |
| Best suited for | Financial reconciliation, event deduplication, actionable user lists | Traffic dashboards, trend monitoring with error tolerance |

HLL **never replaces event deduplication**: knowing “roughly 1 million distinct IDs” does not identify which IDs to exclude from a sink. Never use approximate counts as the sole gate for payments, inventory transactions, or decisions requiring exact counts. When displaying estimates, label them clearly as **estimates**, along with configured precision and verified error bounds for the specific system.

## 13. Testing Things That Are Very Easy to Miscount

| Test case | Data / scenario | Required outcome |
|---|---|---|
| Multiple rows, one customer | 3 rows all `KH01` | Row count = 3; distinct customer = 1 |
| Same event redelivered | Two deliveries with same `(sourceId,eventId)` | 2 deliveries; 1 valid event if payloads do not conflict |
| Different events, same amount | Two different IDs with same `amountCents` | 2 events; 1 distinct amount value |
| NULLs | `WEB`, `APP`, `null`, `WEB` | `COUNT(*)=4`, `COUNT(channel)=3`, `COUNT(DISTINCT channel)=2` |
| Empty string | `""` distinct from `null` in source | Exclude/remap only if specified by contract |
| ID normalization | `"KH01"` and `" kh01 "` | One or two customers per declared identity rules |
| Multiple sources | Two sources using same eventId | Do not merge if IDs are source-scoped |
| BigDecimal | `1.0` and `1.00` | Account for `equals` vs. `compareTo` before distinct |
| Overlapping groups | `KH02` appears in two channels | Sum of per-channel distincts can exceed global distinct |
| 1:N join | One payment matches two reference rows | Post-join row count grows; do not double event count or sum |
| Partitioning | Same customer present in two partitions | Global distinct via set union, not summing local counts |
| Windows and late events | Late event brings new customer | Update/reject per event-time policy |
| Replay after TTL | Event redelivered after seen-state expires | Do not promise guarantees beyond configured retention |
| Huge sources | Millions of IDs | Scalable state/memory strategy and verifiable computation |

Core counts on the sample dataset can be verified in Java (using the types above):

```java
List<PaymentRow> rows = SampleRows.rows();
List<PaymentRow> unique = UniquePayments.onePerEvent(rows);

long customers = rows.stream()
    .map(PaymentRow::customerId)
    .distinct()
    .count();

long channels = rows.stream()
    .map(PaymentRow::channel)
    .filter(java.util.Objects::nonNull)
    .distinct()
    .count();

if (rows.size() != 7 || unique.size() != 6
        || customers != 3 || channels != 2) {
    throw new AssertionError("Wrong row/distinct count");
}

Map<ChannelGroup, Long> groupRows =
    ChannelCounts.rowsByChannel(rows);
if (groupRows.get(ChannelGroup.WEB) != 5L
        || groupRows.get(ChannelGroup.APP) != 1L
        || groupRows.get(ChannelGroup.MISSING) != 1L) {
    throw new AssertionError("Wrong group counts");
}
```

Beyond static fixtures, test with **shuffled input orders**, different batch/partition splits, empty keys, conflicting payloads on the same event ID, replayed historical data, and late records. If the global distinct count varies depending on which partition a customer lands in, your grouping rules or state merging is broken.

## 14. Metrics That Should Accompany a Report

A report may publish several counts; each must specify its **unit name, boundary, and method**:

| Metric | Suggested definition |
|---|---|
| `received_rows` | Rows read at ingress, possibly including replays |
| `accepted_rows` | Deliveries passing validation |
| `rejected_rows` | Deliveries failing validation, categorized by reason |
| `unique_event_keys` | Valid event IDs after namespace and conflict verification |
| `redelivery_count` | Duplicate deliveries of the same event within dedup scope |
| `distinct_customers` | Distinct normalized customers after business filtering |
| `missing_customer_count` | Rows missing customer key, not silently collapsed into one customer |
| `distinct_channels` | Distinct valid channels, with explicit null policy |
| `distinct_customer_window` | Distinct customers within a declared event-time window |
| `approx_distinct_customers` | Distinct estimate using a specific algorithm/sketch version |

When counts feed KPIs, also persist **snapshot/runId**, schema version, normalization rules, source, timezone/window, filters, replay policy, and completion cutoff. For drift monitoring, you can track `received_rows` relative to `unique_event_keys` or `distinct_customers` over time, noting that ratios depend on business patterns and do not automatically prove source failure.

### Self-Check Questions

1. Across the seven sample rows, why is `COUNT(*)` 7, `COUNT(DISTINCT customerId)` 3, and event count 6?
2. How does `COUNT(channel)` differ from `COUNT(DISTINCT channel)` when a row has `NULL`?
3. Why can't you use `COUNT(DISTINCT amountCents)` to count transactions?
4. If `eventId` is unique only within a `sourceId`, which fields must form the distinct event key?
5. Why can the sum of distinct customers per channel equal 4 while global distinct customers equal 3?
6. Why can a 1:N join double `COUNT(*)` and `SUM(amount)` even when the real event count hasn't changed?
7. How does `Stream.distinct()` differ from SQL `COUNT(DISTINCT col)` when encountering `null`?
8. Why might `BigDecimal("1.0")` and `BigDecimal("1.00")` be counted as two values by a `HashSet`?
9. When multiple workers compute local distincts, what must you do instead of summing local counts?
10. Can 5-minute windowed distinct counts be summed to yield a daily distinct count? When?
11. When can HyperLogLog estimation be used, and when must you retain keys for exact counts?

**Conclusion:** before every `count`, answer **“are we counting deliveries, events, entities, or values of which field?”** `COUNT(*)` measures row count, `COUNT(col)` skips `NULL`s in that column, and `COUNT(DISTINCT col)` counts unique values according to equality rules and missing-data policies. Deduplicate by **event identity** where needed, normalize keys before distinct counting, verify join cardinality, and merge key sets properly across partitions and windows. Only then can grouped and aggregated numbers be explained, reconciled, and reproduced.
