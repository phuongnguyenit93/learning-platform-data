# Grouping Data by a Single Key or Composite Key

> **Chapter:** Grouping and Aggregation  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **group-by** as partitioning records into groups based on **key values**, distinguishing **single keys** from **composite keys**.
2. Choose keys from the **data contract** and **unit of observation (grain)** to avoid accidentally merging records from different business scopes.
3. Distinguish **creating data groups** from **aggregating by group**; know when to retain the list of elements and when a single accumulator suffices.
4. Use Java 17, `Map`, `record`, `Collectors.groupingBy`, and `Collectors.toMap` to group, count, and sum by one or more fields.
5. Design composite keys correctly with respect to **data types, immutability, `equals`/`hashCode`, null, timezone, currency unit, and event revision**.
6. Understand the impact of distinct key counts, joins, late data, updates, partitioning, checkpointing, and backpressure on **group state** in batch, micro-batch, and streaming processing.
7. Verify **no lost/duplicated records**, pre- and post-grouping totals, cardinality, output ordering, and idempotent replay.

## 2. Running Scenario: Total Payment Amount by Account and Minute

Suppose a system emits confirmed collections. Each valid event has a unique `eventId`, `accountId`, `occurredAt` in UTC, and `amountVnd` representing the collected amount in VND. A small dataset of five records:

| eventId | accountId | occurredAt (UTC) | amountVnd |
| --- | --- | --- | ---: |
| EVT-01 | A | 2026-11-29T10:00:05Z | 100000 |
| EVT-02 | A | 2026-11-29T10:00:40Z | 50000 |
| EVT-03 | B | 2026-11-29T10:00:55Z | 70000 |
| EVT-04 | A | 2026-11-29T10:01:02Z | 30000 |
| EVT-05 | B | 2026-11-29T10:01:11Z | 40000 |

The total for the entire dataset is:

\[
100000+50000+70000+30000+40000 = 290000\ \text{VND}.
\]

There are at least three different reporting questions:

- **By account:** How much did account A collect and how much did B collect within the dataset scope?
- **By minute:** What is the total amount collected across all accounts in each minute?
- **By account and minute:** How much did each account collect in **each minute**?

Each question requires a **different grouping key**, even though the input and addition operation remain unchanged.

### 2.1. Grouping by a Single Key

If the grouping key is only `accountId`, we get:

| accountId | Events in group | Total amount (VND) | Event count |
| --- | --- | ---: | ---: |
| A | EVT-01, EVT-02, EVT-04 | 180000 | 3 |
| B | EVT-03, EVT-05 | 110000 | 2 |
| **Total** | 5 events | **290000** | **5** |

Meaning: records with the same **account ID** belong to the same group, regardless of which minute within the selected dataset scope they occurred in.

### 2.2. Grouping by Timestamp Truncated to Minute

If the key is only `minuteStartUtc`, we get:

| minuteStartUtc | Total amount (VND) | Event count |
| --- | ---: | ---: |
| 2026-11-29T10:00:00Z | 220000 | 3 |
| 2026-11-29T10:01:00Z | 70000 | 2 |

Meaning: all accounts are combined together if events fall in the same minute. If the report needs to separate accounts, **a single minute field key is insufficient**.

### 2.3. Grouping by a Composite Key

With the key `(accountId, minuteStartUtc)`, we obtain:

| accountId | minuteStartUtc | Total amount (VND) | Event count |
| --- | --- | ---: | ---: |
| A | 2026-11-29T10:00:00Z | 150000 | 2 |
| A | 2026-11-29T10:01:00Z | 30000 | 1 |
| B | 2026-11-29T10:00:00Z | 70000 | 1 |
| B | 2026-11-29T10:01:00Z | 40000 | 1 |

This is the right table for the requirement **“total collected amount by account and transaction minute”**. Grouping by `accountId` alone mixes the two minutes; grouping by minute alone mixes the two accounts.

**Key takeaway:** a composite key is not merely “multiple fields for convenience”; it defines the **grain of the result**. Each output row corresponds to **one specific pair of key values**.

## 3. What Does Group-By Actually Do?

### 3.1. From a Record Set to Equivalence Classes

Given a record set \(R\) and a key extraction function \(k(r)\). Two records \(r_1\) and \(r_2\) are placed in the same group when:

\[
r_1 \sim r_2 \iff k(r_1)=k(r_2).
\]

If the key is account, `EVT-01` and `EVT-04` are in the same group because both belong to A. If the key is `(account, minute)`, they are **not in the same group** because their minutes differ.

Conceptually, group-by produces a mapping:

~~~text
key K1 -> elements belonging to K1
key K2 -> elements belonging to K2
...
key Kn -> elements belonging to Kn
~~~

However, a pipeline **does not necessarily have to store all elements** in each group. If the goal is only to compute a sum, it can store:

~~~text
key K1 -> (count, sum)
key K2 -> (count, sum)
...
key Kn -> (count, sum)
~~~

This distinction determines memory consumption.

### 3.2. How Group-By Differs from Sort, Filter, and Partition

| Operation | Purpose | Result |
| --- | --- | --- |
| **Filter** | Keep records satisfying a condition | A subset of records |
| **Group-by** | Classify records by key value | Logical groups |
| **Aggregation** | Reduce each group to count/sum/min/max/... | One or a few values per group |
| **Sort** | Place records/groups in a deterministic order | Ordered list |
| **Partitioning** | Assign data to workers/partitions for execution | Physical distribution |
| **Windowing** | Bound an event stream by time | Groups with explicit time scope |
| **Join** | Combine two datasets by key relationship | Records may be multiplied |

`GROUP BY accountId` **does not guarantee order A then B**. When an ordered result is needed, you must `sort` or `ORDER BY` explicitly. `HashMap` and `Collectors.groupingBy` by default also **do not guarantee group iteration order**.

In a distributed system, **partition by accountId** only ensures records with the same account arrive at the same processing partition according to policy; it **does not automatically sum money**. A downstream aggregation step is required.

### 3.3. Input Grain and Identity Keys

Suppose an orders table has one row per order, but after joining with an items table two rows may appear for a single order. If you group by customer and sum the **order total** from each joined row, the total can be **doubled**.

Before grouping, you must identify the **input data grain**:

- Is one row **one payment event**, one **collection**, one **product line item**, or one **status update**?
- Can there be multiple rows with the same `eventId` due to replays?
- Can one `paymentId` have multiple valid `revision`s?
- Is there any one-to-many join or array explode that increases the row count?

Do not use group-by as a “quick fix” for duplicate data. If records are multiplied by two before entering groups, sums will be added twice unless there is a valid identity/revision resolution step.

## 4. Designing Contract-Compliant Grouping Keys

### 4.1. Single-Field Key

A single key can be `accountId`, `productId`, `countryCode`, or a normalized timestamp. It is appropriate when every record with the same key value **genuinely belongs to the same business group**.

For example:

~~~text
groupKey = accountId
result[A] = sum(amountVnd of all valid events with accountId=A)
~~~

If a report requires “total in November”, the source data scope must be **bounded to the month per the contract**. Grouping by `accountId` alone while reading multiple months yields a total **across months**, not specifically for November.

### 4.2. Multi-Field Composite Key

Common composite keys:

~~~text
(accountId, minuteStartUtc)
(region, category)
(storeId, salesDate)
(tenantId, productId, currency)
(customerId, windowStart, windowEnd)
~~~

Key components must have **clear order and semantics**. For instance, `(accountId=A, minute=10:00)` and `(accountId=B, minute=10:00)` are two distinct keys.

In Java, represent this with a typed `record`:

~~~java
record GroupKey(String accountId, Instant minuteStartUtc) {}
~~~

A `record` generates `equals` and `hashCode` from its declared components, making it suitable as a `HashMap` key provided **all components have consistent equality semantics and are immutable**.

### 4.3. Avoid Manual String Concatenation for Keys

An error-prone approach:

~~~java
String key = accountId + "|" + minuteStartUtc;
~~~

This is unsafe if input values contain the delimiter, components are missing, time formatting is inconsistent, or reverse parsing is required. For example, concatenating `("A|B", "C")` and `("A", "B|C")` with `|` can produce the exact same string.

Use a **composite key type** such as a `record`, a schema-bound tuple, or a defined key structure. In SQL, group directly by the separate columns:

~~~sql
GROUP BY account_id, minute_start_utc
~~~

If constructing a string key is unavoidable for external interoperability, use **unambiguous encoding, escaping, versioning**, and verify uniqueness. Never assume string concatenation is a durable key contract.

### 4.4. Normalize Before Grouping

Different representations may belong to the **same business group**:

| Received data | Issue | Rule to confirm |
| --- | --- | --- |
| `"A"` and `" A "` | Extra whitespace | Is `trim` allowed? |
| `"vn"` and `"VN"` | Case difference | Is `countryCode` case-insensitive? |
| `"2026-11-29T17:00:05+07:00"` and `"2026-11-29T10:00:05Z"` | Same instant, different offsets | Parse to `Instant` before grouping in UTC |
| `"001"` and `"1"` | Leading zeros | Is it a string ID or a numeric quantity? |
| `"100000"` and `100000` | Different data types | Convert with domain/unit validation |
| `"USD"` and `"VND"` | Different currencies | Do not sum together without a conversion policy |

Do not blindly normalize every ID by trimming, lowercasing, or casting to a number: `"001"` and `"1"` **can be two distinct IDs**. The data contract must specify exactly which normalizations are valid.

### 4.5. Null, Missing, and Invalid Values

If `accountId` is missing or null:

- **Quarantine/reject** is usually the right choice when the ID is required.
- An `UNKNOWN` group is valid only if the business permits it and **does not lose the ability to distinguish** different kinds of missing data.
- If a null `accountId` means “unidentified”, do not turn it into a real account such as `"0"`.

In Java's `Collectors.groupingBy`, **a classifier returning null can cause a `NullPointerException`**. Therefore, validate required fields and null policies **before grouping**. Also, `Map` and SQL can behave differently with nulls; do not equate their semantics.

## 5. Java 17: Grouping by a Single Key and a Composite Key

The following example **runs standalone in Java 17**, using the exact five collections from Section 2. It demonstrates:

- `record` defining the record and typed composite key.
- `Collectors.toMap` to **aggregate directly by key** without retaining the entire `List<Payment>` per group.
- `Collectors.groupingBy` to **count records per key**.
- Sorting on display so results do not depend on `HashMap` iteration order.
- `Math.addExact` to detect `long` overflow during summation.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingKeysExample {

    record Payment(
        String eventId,
        String accountId,
        Instant occurredAt,
        long amountVnd,
        String currency
    ) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || occurredAt == null
                    || amountVnd <= 0
                    || !"VND".equals(currency)) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.occurredAt().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment(
                "EVT-01", "A",
                Instant.parse("2026-11-29T10:00:05Z"),
                100_000L, "VND"
            ),
            new Payment(
                "EVT-02", "A",
                Instant.parse("2026-11-29T10:00:40Z"),
                50_000L, "VND"
            ),
            new Payment(
                "EVT-03", "B",
                Instant.parse("2026-11-29T10:00:55Z"),
                70_000L, "VND"
            ),
            new Payment(
                "EVT-04", "A",
                Instant.parse("2026-11-29T10:01:02Z"),
                30_000L, "VND"
            ),
            new Payment(
                "EVT-05", "B",
                Instant.parse("2026-11-29T10:01:11Z"),
                40_000L, "VND"
            )
        );

        // Single key: accountId.
        Map<String, Long> totalByAccount = payments.stream()
            .collect(Collectors.toMap(
                Payment::accountId,
                Payment::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        // Composite key: (accountId, minuteStartUtc).
        Map<GroupKey, Long> totalByAccountMinute = payments.stream()
            .collect(Collectors.toMap(
                GroupingKeysExample::keyOf,
                Payment::amountVnd,
                Math::addExact,
                HashMap::new
            ));

        // Count events in each group using groupingBy.
        Map<GroupKey, Long> countByAccountMinute = payments.stream()
            .collect(Collectors.groupingBy(
                GroupingKeysExample::keyOf,
                Collectors.counting()
            ));

        long totalInput = payments.stream()
            .mapToLong(Payment::amountVnd)
            .reduce(0L, Math::addExact);

        long totalOutput = totalByAccountMinute.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        System.out.println("By account: " + totalByAccount);
        System.out.println("By account and minute:");

        totalByAccountMinute.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Long> e) ->
                        e.getKey().accountId()
                ).thenComparing(e ->
                    e.getKey().minuteStartUtc()
                )
            )
            .forEach(e -> System.out.printf(
                "%s | %s | sum=%d | count=%d%n",
                e.getKey().accountId(),
                e.getKey().minuteStartUtc(),
                e.getValue(),
                countByAccountMinute.get(e.getKey())
            ));

        System.out.println(
            "Input total=" + totalInput
                + "; grouped total=" + totalOutput
        );
    }
}
~~~

Expected output:

~~~text
By account: {A=180000, B=110000}
By account and minute:
A | 2026-11-29T10:00:00Z | sum=150000 | count=2
A | 2026-11-29T10:01:00Z | sum=30000 | count=1
B | 2026-11-29T10:00:00Z | sum=70000 | count=1
B | 2026-11-29T10:01:00Z | sum=40000 | count=1
Input total=290000; grouped total=290000
~~~

### 5.1. Explanation of Design Decisions

1. **Single key:** `Payment::accountId` groups all collections for the same account in the dataset.
2. **Composite key:** `keyOf` combines `accountId` and the UTC minute derived from `occurredAt`. `Instant.truncatedTo(MINUTES)` gets the start of the minute on the absolute timeline, independent of the host machine's default timezone.
3. **`record GroupKey`:** provides `equals/hashCode` over both fields; two keys are considered equal when **both account and minute** match.
4. **`toMap` with merge:** when multiple collections share a key, `Math.addExact` adds the old and new values; on `long` overflow, it throws an error instead of silently producing a negative or incorrect sum.
5. **`groupingBy(..., counting())`:** stores a counter per key rather than a list of events.
6. **Sorted output:** the output map has no guaranteed default order; the `Comparator` explicitly orders by account ascending then minute ascending.
7. **Reconciliation:** the pre-grouping total of 290000 VND must equal the sum across all groups after grouping, assuming valid input, uniform unit, and no filtering or business adjustments.

**Illustration limitations:** the `payments` list is small, already contains only valid records, and has no duplicate deliveries or changing revisions. The program does not handle refunds, multi-currency, source read errors, checkpointing, or sink writes. It models a **bounded batch** in the JVM; `java.util.stream.Stream` does not by itself provide **distributed event streaming**.

### 5.2. When to Use `groupingBy` vs. `toMap`?

Both can be used to group, but **the values stored per key** differ:

~~~java
// Each group retains all records: memory can grow with record count.
Map<String, List<Payment>> allByAccount = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));

// Each group retains only the sum: memory grows mainly with key count.
Map<String, Long> sumByAccount = payments.stream()
    .collect(Collectors.toMap(
        Payment::accountId,
        Payment::amountVnd,
        Math::addExact
    ));

// Each group retains only the count, using a downstream collector.
Map<String, Long> countByAccount = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::accountId,
        Collectors.counting()
    ));
~~~

These are **supplementary snippets within the same scope as `Payment`**, not a standalone Java program. `groupingBy(classifier)` defaults to grouping into a `List`, which fits when you must inspect individual elements; however, if you only need `count/sum/min/max`, retaining every record in the group is unnecessary and can exhaust the heap.

### 5.3. Aggregating Multiple Metrics in a Single Pass

When you want to compute `count`, `sum`, and `min/max` simultaneously, use an accumulator with the corresponding fields and a proper combine function. Descriptive example:

~~~text
State for GroupKey:
    count: number of valid events
    sumVnd: total amount collected
    minVnd: minimum amount
    maxVnd: maximum amount

When reading an event p:
    count <- count + 1
    sumVnd <- sumVnd + p.amountVnd
    minVnd <- min(minVnd, p.amountVnd)
    maxVnd <- max(maxVnd, p.amountVnd)
~~~

Group state does not need to keep the event list if only these four operations are needed. However:

- **Average** must not be computed by taking the “average of averages” if data partitions have different counts. Merge **sum and count** and then compute `sum/count`.
- Exact **distinct count** may require remembering the set of IDs or a durable state store; local distinct counts cannot simply be summed if keys appear across multiple partitions.
- **Min/max** cannot be easily inverted on updates/deletes: if the record holding the current min is removed, you must know the remaining candidates.
- Additions should check for overflow, currency units, and rounding/precision per contract.

## 6. SQL: Single Keys, Composite Keys, and Group Filters

### 6.1. Grouping by a Single Field

Suppose table `payment_events` already holds **one row per valid collection**, with amounts in VND:

~~~sql
SELECT
    account_id,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id
ORDER BY account_id;
~~~

Expected result: A has 3 events, 180000 VND; B has 2 events, 110000 VND. `WHERE` runs before grouping to select input rows; `GROUP BY` groups by account; `SUM/COUNT` aggregates each group; `ORDER BY` sorts the output for display.

### 6.2. Grouping by Account and Minute

In a SQL engine supporting `date_trunc` on timestamps with clear UTC semantics, for example in PostgreSQL syntax:

~~~sql
SELECT
    account_id,
    date_trunc('minute', occurred_at) AS minute_start_utc,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id, date_trunc('minute', occurred_at)
ORDER BY account_id, minute_start_utc;
~~~

**Important note on timezones:** with timezone-aware timestamp types, display or truncation behavior can depend on session/database settings. The example contract requires **UTC** minutes; before running a production query, standardize session/expression timezones and verify that two timestamps with different offsets representing the same instant fall into the same group. Exact syntax will vary on other SQL engines.

Do not substitute `occurred_at` with `ingested_at` or `processed_at` simply because those columns are handier; when data arrives late, per-minute group results will shift.

### 6.3. `WHERE` vs. `HAVING`

`WHERE` filters **records before grouping**. `HAVING` filters **groups after computing aggregates**:

~~~sql
SELECT account_id, SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id
HAVING SUM(amount_vnd) >= 150000
ORDER BY account_id;
~~~

On the sample dataset, only A is retained because its total is 180000 VND. Pushing the condition “group total ≥ 150000” into `WHERE amount_vnd >= 150000` would **eliminate all three transactions for A**, since no individual transaction reaches that threshold. These are two different business requirements.

### 6.4. Grouping Keys Can Have More Than Two Fields

For example, total amount by **tenant, currency, and business date**:

~~~sql
SELECT
    tenant_id,
    currency,
    business_date,
    SUM(amount) AS total_amount
FROM valid_transactions
GROUP BY tenant_id, currency, business_date;
~~~

If you do not group by `currency` yet still sum amounts in USD and VND, the total is meaningless unless converted using an approved **exchange rate, effective timestamp, and rounding rule**. Likewise, do not omit `tenantId` if the same `accountId` can exist across multiple tenants.

## 7. Double Counting, Updates, and Joins Before Grouping

### 7.1. Redeliveries vs. Status Revisions

An event log may replay `EVT-02` due to a retry. If we add both deliveries, group `(A, 10:00)` becomes 200000 VND instead of 150000 VND.

There can be two kinds of identifiers:

- **`eventId`:** identifies a single emitted event; identical ID/payload is typically a duplicate delivery.
- **`paymentId + revision`:** identifies a business state or version; the same payment with a newer revision **is not a duplicate to drop**.

If the source is snapshot/upsert, you must select the latest valid version for each payment before aggregating. If the source is **delta events**, updates may need to be added or subtracted according to delta semantics. Do not infer snapshot vs. delta solely from field names.

Example:

~~~text
PAY-01 rev1 capturedAmount = 100000
PAY-01 rev2 capturedAmount = 80000

If rev2 replaces rev1:
    final contribution = 80000
    not 100000 + 80000.
~~~

In streaming with upserts, when a new revision moves `accountId` or `eventTime` to a different group, you must **retract the contribution from the old group** and **update the new group** (or recompute affected groups). Simply adding the new revision to the new group leaves an incorrect total in the old group.

### 7.2. Joins Can Multiply Rows Before Summation

Suppose a collection is tied to an order with two product line items. Joining `payment` with `order_items` on `orderId` can produce:

~~~text
PAY-01 100000 + item P1
PAY-01 100000 + item P2
~~~

If you then group by account and run `SUM(payment.amount)`, PAY-01's total becomes **200000**.

The right approach depends on intent:

- Need **total collections**: sum over the payments set at the payment grain, not over copies after a one-to-many join.
- Need **revenue by product**: define an explicit **allocation rule** down to product lines, including discounts, taxes, and refunds where applicable.
- Need **many-to-one** reference attributes: ensure the reference table has only one valid version per join key/timestamp.

Check row counts and total amounts **before and after the join**. Having `GROUP BY` produce fewer final rows does not prove that input records were not multiplied.

### 7.3. Filtering and Grouping Are Distinct Decisions

You can exclude `FAILED` records from the collected-amount report while still routing them to another monitoring branch. That belongs to **filter/routing** before group-by. Do not put a `FAILED` group in a collections report and then sum failed transaction amounts into the `CAPTURED` KPI.

The conceptual order should be:

~~~mermaid
flowchart LR
    S["Source data"] --> V["Validate and normalize"]
    V --> D["Dedup / apply revision"]
    D --> F["Filter event types matching KPI"]
    F --> J["Join reference data if needed"]
    J --> K["Build group key"]
    K --> A["Accumulate / aggregate"]
    A --> O["Write output by key + version"]
    V --> Q["Quarantine invalid data"]
~~~

In implementation, step ordering can be optimized as long as semantics are preserved. For instance, if a join can multiply rows, protect the grain before summing. Do not let a filter drop fields needed for reconciliation without data-owner approval.

## 8. Memory and Grouping Algorithm Choices

### 8.1. Memory Grows with Key Count, Not Just Record Count

There are two implementation styles:

~~~text
A) Map<Key, List<Row>>
   Retains every row in each group.
   Memory can grow with total row count N.

B) Map<Key, AggregateState>
   Retains only count/sum/min/max/... per group.
   Memory grows primarily with distinct key count K
   and the state size per key.
~~~

With 100 million events across only 10 accounts, per-account sum state can be tiny. However, if 100 million events belong to nearly 100 million distinct keys, a **`HashMap` can still exceed RAM** even if each state holds just a single `long`.

Composite keys can increase `K` very quickly. With 1 million accounts and many open minute windows, `(accountId, minuteStartUtc)` can hold tens of millions of keys, even when the accounts table itself has only 1 million groups.

### 8.2. Grouping with Pre-Sorted Input

If data is guaranteed to be sorted by `(accountId, minuteStartUtc)`, you can:

1. Read one record at a time.
2. Compute the record's key.
3. While the key equals the current key, update the accumulator.
4. When the key changes, emit the previous group's result and reset the accumulator.
5. At end of input, emit the final group.

Business state can stay near \(O(1)\) with one open group and **bounded record size**. However, the ordering must be proven by contract or verified at runtime. A group reappearing after its result was already emitted produces multiple output records for the same key, requiring an extra merge pass if sorting was incomplete.

### 8.3. Unsorted Input Exceeding Memory

Options:

| Approach | Suitable when | Trade-offs |
| --- | --- | --- |
| **In-memory hash aggregation** | Key count K is small enough | Memory grows with K |
| **External sort + group scan** | Large input, exact result needed | Disk and I/O cost for sort/merge |
| **Hash partition + group each partition** | Keys can be stably distributed | A single partition can still be too large; may need spill/re-partitioning |
| **Off-heap key-value state store** | Large K, continuous updates | I/O management, durability, checkpointing |
| **Local partial aggregation then merge** | Aggregation has mergeable state | Must merge **state properly**, not arbitrarily merge finalized values |

For example, splitting input into 10 batches and summing A in each batch yields **10 partial sums** for A. They must not be emitted as 10 final results; they must be merged by key.

**Important:** chunking bounds the number of records **currently being read**, not the group map across the whole run. If each chunk accumulates into one global `HashMap` without spilling, memory still grows with new keys.

### 8.4. Partial Aggregation and Associativity

To compute a sum, partial sums can be merged:

\[
\operatorname{sum}(A\cup B) =
\operatorname{sum}(A) + \operatorname{sum}(B),
\]

when A and B are disjoint sets of contributions, values share the same unit, and there is no overflow. `count` also merges by addition; `min` by `min`; `max` by `max`.

**Average** must merge `(sum, count)` before dividing:

~~~text
Partition 1: sum=300, count=2, average=150
Partition 2: sum=100, count=1, average=100

Wrong:   (150 + 100) / 2 = 125
Correct: (300 + 100) / (2 + 1) = 133.333...
~~~

Exact **distinct count** cannot simply add two distinct counts if the same ID appears in multiple partitions. You need key-set design, proper key shuffling, or an approximate algorithm **approved by the business**.

### 8.5. Overflow, Precision, and Currency

- `Collectors.summingLong` is convenient, but integer addition can **overflow silently**; the sample code uses `Math.addExact` in the collector merge to check for it.
- If amounts have fractional parts, consider `BigDecimal` with contract-defined scale/rounding rather than `double`.
- Do not sum values from multiple currencies without converting under approved rules.
- For time-based grouping, parse timezones and normalize instants first; strings representing the same instant must not land in two different minutes simply because of differing offsets.
- Factor buffers, worker counts, and key/window counts into the **heap/RSS budget**. A good collector does not guarantee low pipeline RAM usage if joins, queues, or sinks buffer unboundedly.

## 9. Grouping in Batch, Micro-Batch, and Streaming

### 9.1. Batch: Grouping Over a Bounded Dataset

A batch job can read a daily snapshot, validate input, deduplicate, group, and write results. Guarantees to enforce:

- Data scope/snapshot is clearly closed; **same input and same contract** must reproduce the same result.
- Data split across multiple files/partitions must have its **partial sums merged** under the same key.
- On reruns, output should overwrite/upsert by **group key + scope** rather than appending duplicate totals.
- Groups can be recomputed when historical sources are adjusted, provided there is a manifest/source version for reconciliation.

### 9.2. Micro-Batch: One Group Can Span Multiple Batches

Suppose EVT-01 is in batch 1 and EVT-02 is in batch 2. Group `(A, 10:00)` must reach **150000** VND, not two independent results treated as final.

If batches update state on disk or in a database, you need:

1. Stable group keys across batches.
2. Rules identifying which events have already been applied to avoid double counting on retry.
3. Checkpoints/offsets or batch IDs to track read scope.
4. Upsert writes or versioned outputs so consumers understand provisional results and updates.
5. Policies for late batches and business revision changes.

You cannot conclude the whole report is right just because “each micro-batch is right”; you must verify **cross-batch merging**.

### 9.3. Streaming: Group-By Creates Long-Lived State

In a continuous event stream, an all-time `groupBy(accountId)` can retain state **forever** without a closing/eviction policy. When windowing is added, the key typically becomes:

~~~text
(accountId, minuteStartUtc)
~~~

For each event:

~~~text
p = validateAndNormalize(input)
if validCaptured(p):
    key = (p.accountId, eventTimeMinute(p.occurredAt))
    state[key] = updateAggregate(state[key], p)
    emitUpsertOrCorrection(key, state[key], version)
~~~

This is pseudocode for **stateful streaming**, not `java.util.stream.Stream` code running directly over a `List`.

Decisions that must be specified:

| Component | Decision to lock down |
| --- | --- |
| **Event time** | Use source occurrence time or ingestion time? |
| **Window** | 1-minute tumbling, sliding, or session window? |
| **Key** | `accountId`, `accountId+window`, or also tenant/currency? |
| **State retention** | How long to retain? When can it be evicted? |
| **Watermark** | Rule estimating event-time progress; does not strictly guarantee no more late data |
| **Late events** | Update old window, emit correction, backfill, quarantine, or drop per contract? |
| **Updates/retractions** | Must a collection revision retract the prior contribution? |
| **Output** | Provisional, final, revision/upsert, emission timing |
| **Checkpoint** | How are state and offsets recovered on crash? |

If EVT-02 occurred at 10:00:40 but reaches the consumer at 10:02, its **event-time** group is still `(A, 10:00)` if the late-data policy permits. If the 10:00 minute state has already been closed and evicted, a correction/backfill mechanism or approved out-of-band handling is required.

### 9.4. Distributed Processing: Partition by Key, State by Group

In distributed processing, the same `GroupKey` must be aggregated **consistently**. You can:

1. Normalize and compute keys at each worker.
2. **Locally combine** records sharing a key within a source partition to reduce shuffle traffic.
3. **Shuffle/partition** by key hash so states for the same key converge.
4. Merge states using valid rules.
5. Write idempotent output by key and version.

Do not confuse **hash(accountId)** with **hash(accountId, minuteStartUtc)**: the partitioning key may differ from the logical aggregation key, provided the execution plan guarantees proper merging of all records sharing the **same final group key**.

**Data skew:** a very hot account can concentrate data/updates on one worker. Local combines, staged aggregation, or hot-key state splitting can help, but each requires a consistent merge mechanism. Never change the partition key arbitrarily and allow two independent states to publish two different totals for the same `GroupKey`.

### 9.5. Backpressure and State Bounds

Suppose a source produces **15,000 events/second** while the aggregation and sink pipeline handles only **11,000 events/second**. Queues grow by roughly **4,000 events/second** without throttling.

A sound design needs:

- **Bounded** buffers/queues and mechanisms to pause sources, apply backpressure, or buffer durably.
- Monitoring of group cardinality, state size, open windows, heap/RSS, GC, checkpoint duration, lag, backlog, and sink latency.
- Eviction/TTL policies aligned with late data; infinite state retention risks resource exhaustion, while premature eviction compromises correctness.
- Handling transient sink errors separately from schema-invalid records; never drop valid financial events just to “free RAM”.

## 10. Reconciling and Testing Grouping Results

### 10.1. Key Invariants

**Invariant 1 — Every valid record belongs to exactly one group for a given group-by.** With a deterministic key and no explode/fan-out, each record yields one `keyOf` value. If a key is missing, the reject/quarantine policy must be explicit.

**Invariant 2 — Totals are conserved when there is no filtering, row multiplication, or adjustment.** For a set of valid collections in the same unit after deduplication:

\[
\sum_{r\in R}\operatorname{amount}(r)
=
\sum_{k\in\operatorname{keys}(R)}\operatorname{sumAmount}(k).
\]

In the example: both sides equal **290000 VND**. If filtering, refunds, or adjustments exist, the scope/contribution set on both sides must be stated correspondingly.

**Invariant 3 — The number of groups equals the number of distinct valid keys.** Across the five events, grouping by account yields **2 groups**, and grouping by `(account, minute)` yields **4 groups**.

**Invariant 4 — The sum of record counts across groups equals the number of valid records.** Counts across the composite keys are `2+1+1+1=5`.

**Invariant 5 — Accumulation does not depend on read order.** With exact integers, no overflow, and the same deduplicated collections and keys, permuting input order does not change sums or counts. Display output row order may change unless sorted explicitly.

**Invariant 6 — Replay does not inflate totals.** Reprocessing an already confirmed event must not add money again. Deduplication, revision/state management, and an idempotent sink are required; calling `groupingBy` alone does not guarantee this invariant.

**Invariant 7 — Time is unified.** Two timestamps representing the same instant must fall into the same UTC minute window, regardless of their original offset representation.

### 10.2. Test Matrix

| Scenario | Expected outcome | Bug to catch |
| --- | --- | --- |
| Five sample events | Total 290000 VND; 2 accounts; 4 composite keys | Misgrouping or dropping records |
| Two events for A in minute 10:00 | Same group, sum=150000 | Using raw second-precision `occurredAt` as key |
| Event for A in minute 10:01 | Separate group, sum=30000 | Grouping only by account |
| A and B in minute 10:00 | Two composite-key groups | Grouping only by minute |
| Reversed input order | Sum/count unchanged | Dependency on iteration order |
| Missing `accountId` | Quarantine/reject per contract | Dumping all missing IDs into a fake account |
| Two offsets for the same instant | Same UTC minute | Grouping by timestamp string |
| `currency=USD` in VND set | Reject or separate group by currency | Mixing units in addition |
| Same `eventId` replayed | Contributed only once after dedup | Multiplied total |
| `paymentId` rev2 replaces rev1 | Group reflects new snapshot | Adding both old and new versions |
| Joining one collection with 2 items | Does not double the collection amount | Grouping after join at wrong grain |
| Total exceeds `Long.MAX_VALUE` | Report overflow or use higher-precision type | Silent negative/wrong sum |
| Very high distinct key count | Spill/partition/state store within budget | Unbounded `HashMap` growth |
| Minute window receives late data | Correction/late policy applied | Assigning to processing-time minute |
| Crash after sink write before checkpoint | Replay does not double-add | Missing idempotent sink |

### 10.3. Multi-Level Reconciliation

For the sample dataset, the three aggregations must satisfy:

~~~text
Grand total:
  290000

By account:
  A = 100000 + 50000 + 30000 = 180000
  B = 70000 + 40000         = 110000

By minute:
  10:00 = 100000 + 50000 + 70000 = 220000
  10:01 = 30000 + 40000          = 70000

By (account, minute):
  (A, 10:00) = 150000
  (A, 10:01) = 30000
  (B, 10:00) = 70000
  (B, 10:01) = 40000

All totals:
  290000 VND
~~~

If a group total disagrees, trace step by step through `eventId`, business key/revision, group key, timezone, filter predicates, pre/post-join row counts, quarantined records, and output revisions. A pipeline that completes without throwing an exception can still be **business-incorrect** if the grouping key was defined improperly.

## 11. Practice Exercises

**Exercise 1 — Choosing keys.** You need to calculate sales by `storeId` and `businessDate`. Should you group by a single key or a composite key?

**Answer:** Composite key `(storeId, businessDate)`. Grouping only by `storeId` mixes dates; grouping only by date mixes stores.

**Exercise 2 — Determining grain.** An order has three product line items. After joining `orders` with `order_items`, is `COUNT(*)` by account equal to the number of orders?

**Answer:** No. `COUNT(*)` counts post-join rows at the line-item grain. To count orders, use distinct `orderId`, compute before joining, or choose an appropriate count. If you also need total amount, avoid multiplying collections via a one-to-many join.

**Exercise 3 — Time keys.** Two events `2026-11-29T17:00:30+07:00` and `2026-11-29T10:00:30Z` belong to the same account. When grouping by UTC minute, do they share the same key?

**Answer:** Yes. Both represent the same instant 10:00:30 UTC and belong to the 10:00 UTC minute group. Parse and normalize timestamps rather than grouping by raw string.

**Exercise 4 — Memory.** An input has 200 million rows but only 20 group keys. Why can `groupingBy(key, toList())` consume massive memory while `groupingBy(key, counting())` uses much less?

**Answer:** `toList` retains every element in each group, so memory scales with row count. `counting` mainly keeps one counter per key. Memory can still grow large if key count is high or downstream buffers are unbounded.

**Exercise 5 — Partitioned averages.** Worker 1 has `sum=300, count=2`; worker 2 has `sum=100, count=1`. Can you simply average the two local average values?

**Answer:** Not when workers have different element counts. The global average is `(300+100)/(2+1)=133.333...`, not `(150+100)/2=125`. Merge `sum` and `count`.

**Exercise 6 — Revision events.** `PAY-01` rev1 is 100000 VND; rev2 replaces it with 80000 VND. What goes wrong if you group by account and add both revisions?

**Answer:** A total of 180000 is wrong if revisions are replacement snapshots. You must pick the latest valid revision or retract the 100000 contribution and apply 80000, per contract and correction policy.

**Exercise 7 — Streaming.** An event has `occurredAt=10:00:40Z` but arrives at the consumer at 10:02:10Z. Which timestamp should be used for “total by transaction occurrence minute”?

**Answer:** Use **event time 10:00**; you need a late-event policy, watermarks, and a way to update/reconcile published groups. Using processing time assigns the wrong minute.

**Exercise 8 — Distributed processing.** Why can't you publish account A's sum from each partition as two final rows without merging?

**Answer:** Key A may have contributions across multiple source partitions; per-partition sums are only **partial aggregates**. They must be merged under the same key with a valid combine operation to yield one contract-compliant result.

---

**Remember:** Proper data grouping begins with defining the **grain, keys, and field semantics**. A single key fits when one attribute uniquely identifies a group; a composite key is required when reports split across multiple dimensions, especially **account + time**. In Java Collections/Stream API you can group using `record`, `Map`, and `Collectors`, but as data scales or moves to distributed batch/streaming, you must control **cardinality, state memory, replays, updates, windows, checkpoints, and reconciliation**.
