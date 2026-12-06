# Defining Sort Keys and Sort Orders

## 1. Sorting Must Answer a Business Question

In the **DATA_PROCESSING** module, a pipeline typically reads data, normalizes, filters, transforms, joins, groups, and aggregates before outputting a result table or selecting records that need to be processed first. Java Collections and the Stream API provide `List.sort`, `Comparator`, `Stream.sorted`, and `limit`; these operations are only meaningful once you have defined **which attributes to sort by, in which direction, and how to handle equal records**.

For example, the requirement "Display orders that need to be delivered first" is not yet a sufficiently clear technical contract:

- Is "first" measured by the **committed delivery deadline**, order creation time, or priority score?
- Should sorting be done **separately per region** or across all orders in a single shared queue?
- If two orders have the same delivery deadline, should VIP orders or higher priority scores take precedence?
- If two orders match on both delivery deadline and priority score, should the order ID be used to determine a deterministic order?
- Are cancelled orders, held orders, malformed records, or records missing a delivery deadline included in the list?
- Does a paginated table or a rerun need to produce the **same order** and **avoid dropping or duplicating orders**?

A correct filter might select the exact 1,000 orders, yet an ambiguous sort will cause the **top 10**, the next page, or work-assignment order to fluctuate between runs. Especially when data is processed in parallel, the order produced by the source or by workers is not a business order you can rely on.

A **sort key** is the set of attributes that determines the relative position of two records. A **sort order** specifies the ascending/descending direction of each key, how comparisons are performed, how missing data is handled, tie-breaking rules, and the scope of application. The expected output of the design is a **testable sorting contract**, not merely a call to `sorted()`.

## 2. From Business Goal to Sort Key

There is no single best order for every task. You must choose keys based on the decision the result supports.

| Need | Example sort key | Meaning |
| --- | --- | --- |
| Delivery list per region | `region ASC, due_at ASC, priority DESC, order_id ASC` | Group by region, earliest deadline first; when deadlines match, higher score first |
| Largest revenue report | `revenue DESC, customer_id ASC` | Pick largest values and break ties with a stable key |
| Chronological event log | `event_time ASC, event_id ASC` | Display by business time, determine order when timestamps match |
| SLA processing queue | `deadline ASC, severity DESC, ticket_id ASC` | Respect handling deadline first, use severity when deadlines collide |
| Name list for user lookup | Language-specific collation rules, then ID | Sorting must match Vietnamese or requested language reading conventions |
| Keyset-paginated query | Ascending/descending key tuple and a unique tie-breaker | The next page resumes right after the last returned position |

**Watch the scope:** placing `region ASC` before `due_at ASC` puts all HCM orders ahead of HN if HCM precedes HN according to the comparator. This fits a **per-region list**, but does not fit if the goal is "pick the order with the earliest deadline across the entire network." When ranking a network-wide queue, put `due_at` first and use `region` elsewhere only if the business requires it.

### 2.1. Single Keys and Composite Keys

A **single key** uses one attribute, such as `dueAt ASC`. If multiple orders share the same deadline, a comparator using only the delivery deadline will return equal results for them. The sorted output may still be valid at the "delivery deadline" level, but it leaves the relative positions among tied orders unspecified.

A **composite key** evaluates from left to right, for example:

\[
K(o)=(\text{region ASC},\ \text{dueAt ASC},\
\text{priority DESC},\ \text{orderId ASC})
\]

To compare two orders, check `region` first; only when equal check `dueAt`; continue to `priority`, then `orderId`. This is **lexicographic order over tuples**, not averaging or summing attribute scores.

A **tie-breaker** is usually a unique entity identifier, such as `orderId`. If the key tuple cannot distinguish two different records, their order still depends on the source and execution. For reports, top-K, or pagination requiring reproducible results, choose a tie-breaker that is stable and unique **within the result scope**.

Never arbitrarily generate a random UUID during sorting as a tie-breaker: each run will produce a different order. If multiple event versions exist for the same `orderId`, you must determine the unit of observation (one row per order or one row per event); the final key may need `revision` or `eventId`, or records must be deduplicated before sorting.

### 2.2. ASC/DESC Applies Per Component

The rule `dueAt ASC, priority DESC` means:

- Orders with an **earlier** delivery deadline always come before orders with a later deadline.
- Only **when delivery deadlines are equal** is `priority` evaluated; higher values are ranked first.
- If both deadline and priority score are equal, evaluate the identifier ascending to break ties.

Do not interpret "`priority DESC`" as prioritizing high-priority orders ahead of **every order with an earlier deadline**. If the business truly needs to prioritize severity over deadline, change the key order to `priority DESC, dueAt ASC` after confirming.

## 3. What Must an Ordering Contract Define?

| Component | Question to answer | Agreed example |
| --- | --- | --- |
| Record unit | Is each row an order, a delivery attempt, or an event? | One row per `orderId` after version resolution |
| Scope | Sort globally or within each group? | Shared list grouped by `region` |
| Key source | Where is each attribute taken from and which version? | `dueAt` from the order's committed promise |
| Direction per key | Ascending or descending? | Region ascending, deadline ascending, score descending, ID ascending |
| Comparator semantics | Numbers, strings, instants, and which units? | `Instant`, integers, normalized codes |
| Null and bad data | Reject, quarantine, or place first/last? | Missing `dueAt` routed to error branch before sorting |
| Tie-breaking | Which key guarantees stability? | `orderId ASC`, unique within snapshot |
| Versioning and freshness | Can order change when data updates? | Snapshot and `sortRuleVersion` are pinned |
| Output consumer | Pagination, top-K, report, or processing queue? | Filtered queue, resumable by key |

The sorting contract should be finalized alongside **filtering and normalization rules**. For example, if `dueAt` is not parsed into a common timezone, string comparison on timestamps can produce the wrong real-world order. If `priority` is represented as strings `"10"` and `"9"`, lexicographic comparison places `"10"` before `"9"` in ascending order, whereas numeric comparison places 9 before 10.

### 3.1. Handling Null, Missing Fields, and Invalid Codes

Four situations must be distinguished:

1. **Missing key:** JSON omits `dueAt`.
2. **Explicit null:** JSON has `"dueAt": null`.
3. **Empty/malformed string:** JSON has `"dueAt": ""` or an unparseable timestamp.
4. **Valid value:** timestamp has been normalized to an `Instant`.

For a delivery queue, the first three cases generally cannot be meaningfully sorted by delivery deadline. The contract may choose **quarantine** or a separate "no deadline yet" status; do not fabricate a deadline using the current timestamp just to force the record into the list.

If the business truly requires null records to appear at the end, Java provides:

~~~java
Comparator<Order> byNullableDeadline =
        Comparator.comparing(
                Order::dueAt,
                Comparator.nullsLast(Comparator.naturalOrder()));
~~~

This is only an example of declaring a comparator, where `Order` has `dueAt` of type `Instant`. **Nulls last** does not mean "lowest-priority order" unless the contract defines it as such. When the output is intended as an execution queue, it is often better to separate records missing deadlines out of the queue before sorting.

### 3.2. Strings, Locale, and Unicode

`String.compareTo` in Java compares lexicographically by UTF-16 code units, not by the alphabetical rules users expect across languages. For instance, letter casing, Vietnamese diacritics, combining Unicode characters, and numbers within display names may require dedicated policies.

For **technical codes** such as `HCM`, `HN`, `DN`, you can canonicalize to a consistent code format and then use `String.compareTo`. For **localized display names**, consider `Collator` with an appropriate locale, configure comparison strength, and add an ID tie-breaker when names are treated as equivalent. Pin the collation rules and related data/algorithm versions if reproducibility across environments is required. Do not share a mutably configured `Collator` instance across threads without synchronization.

### 3.3. Time and Numeric Values

Time ordering must decide whether to compare **actual instants** or **wall-clock local dates/times**. If strings carry different offsets, parse them into `Instant` before comparing actual instants; directly comparing ISO strings with differing offsets does not always yield true chronological order.

For currency or weight, normalize **units** before sorting. Do not compare monetary amounts in two different currencies as if they were directly comparable. For floating-point numbers, explicitly handle `NaN`, infinity, negative/positive zero, and rounding policies; those values can cause sort results to diverge from business expectations. For numbers requiring exact precision, use integer minor units or `BigDecimal` as specified by the contract.

## 4. End-to-End Example: Per-Region Delivery Queue

Suppose data has been normalized to one row per order, with fields `orderId`, `region`, `dueAt`, `priority`, and `active`. The contract states:

> Include only active orders with a region in the valid catalog and a valid delivery deadline. Sort by **region ascending**, within each region by **dueAt ascending**, on tied deadlines by **priority descending**, and if still tied by **orderId ascending**. Each `orderId` is unique in the deduplicated input dataset.

Illustrative dataset:

| orderId | region | dueAt (UTC) | priority | active |
| --- | --- | --- | ---: | --- |
| DH01 | HCM | 30/11/2026 03:00 | 8 | true |
| DH02 | HCM | 30/11/2026 03:00 | 10 | true |
| DH03 | HCM | 30/11/2026 02:30 | 6 | true |
| DH04 | HN | 30/11/2026 02:30 | 10 | true |
| DH05 | HCM | 30/11/2026 03:00 | 10 | true |
| DH06 | HN | 30/11/2026 01:00 | 5 | true |
| DH07 | HCM | 30/11/2026 01:00 | 10 | false |

`DH07` is excluded because it is inactive. The order of the remaining six orders is:

| Position | orderId | Why it sits here |
| ---: | --- | --- |
| 1 | DH03 | Within HCM, has the earliest deadline |
| 2 | DH02 | Shares deadline with DH05 and DH01, priority 10; ID precedes DH05 |
| 3 | DH05 | Shares deadline and priority with DH02, follows by ID |
| 4 | DH01 | Shares deadline, but priority 8 |
| 5 | DH06 | Moves to HN group; 01:00 deadline is earliest in HN |
| 6 | DH04 | Within HN, 02:30 deadline |

This order does **not** indicate that DH03 has an earlier deadline than DH06 network-wide; it prioritizes grouping by region. If you want to pick the three orders with the earliest deadlines across the entire network, you must use a different comparator with `dueAt` first. Changing the comparator changes the **meaning of the output**, not just its presentation.

## 5. Implementation with Java 17 Collections and Stream API

The example uses a `record` for immutable input data and `Comparator` to express the keys. Parsing/reading has already normalized `dueAt` to `Instant` and `priority` to `int`; duplicate-ID records must be resolved according to source rules before ranking.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class SortingSelection {
    private SortingSelection() {}

    public record Order(
            String orderId,
            String region,
            Instant dueAt,
            int priority,
            boolean active) {}

    private static final Set<String> REGIONS =
            Set.of("HCM", "HN", "DN");

    // A pinned order for the per-region display queue.
    public static final Comparator<Order> QUEUE_ORDER =
            Comparator.comparing(Order::region)                // ASC
                    .thenComparing(Order::dueAt)                // ASC
                    .thenComparing(
                            Comparator.comparingInt(
                                    (Order o) -> o.priority()).reversed()) // DESC
                    .thenComparing(Order::orderId);             // ASC

    public static Order validate(Order o) {
        Objects.requireNonNull(o, "order");
        if (o.orderId() == null || o.orderId().isBlank()
                || o.region() == null || !REGIONS.contains(o.region())
                || o.dueAt() == null
                || o.priority() < 0 || o.priority() > 10) {
            throw new IllegalArgumentException("Invalid order: " + o);
        }
        return o;
    }

    public static List<Order> sortActive(List<Order> input) {
        Objects.requireNonNull(input, "input");
        return input.stream()
                .map(SortingSelection::validate)
                .filter(Order::active)
                .sorted(QUEUE_ORDER)
                .toList();
    }

    // Top-K under the same pinned order, using a heap keeping the worst candidate
    // at the head. Input must already have a single unique row per orderId.
    public static List<Order> firstK(List<Order> input, int k) {
        Objects.requireNonNull(input, "input");
        if (k < 0) throw new IllegalArgumentException("k must be >= 0");
        if (k == 0) return List.of();

        PriorityQueue<Order> worstFirst =
                new PriorityQueue<>(QUEUE_ORDER.reversed());
        for (Order raw : input) {
            Order o = validate(raw);
            if (!o.active()) continue;

            if (worstFirst.size() < k) {
                worstFirst.add(o);
            } else if (QUEUE_ORDER.compare(o, worstFirst.peek()) < 0) {
                worstFirst.poll();
                worstFirst.add(o);
            }
        }
        return worstFirst.stream().sorted(QUEUE_ORDER).toList();
    }

    public static void main(String[] args) {
        Instant t0300 = Instant.parse("2026-11-30T03:00:00Z");
        Instant t0230 = Instant.parse("2026-11-30T02:30:00Z");
        Instant t0100 = Instant.parse("2026-11-30T01:00:00Z");

        List<Order> orders = List.of(
                new Order("DH01", "HCM", t0300, 8, true),
                new Order("DH02", "HCM", t0300, 10, true),
                new Order("DH03", "HCM", t0230, 6, true),
                new Order("DH04", "HN", t0230, 10, true),
                new Order("DH05", "HCM", t0300, 10, true),
                new Order("DH06", "HN", t0100, 5, true),
                new Order("DH07", "HCM", t0100, 10, false));

        List<String> orderedIds = sortActive(orders).stream()
                .map(Order::orderId).toList();
        System.out.println(orderedIds);
        // [DH03, DH02, DH05, DH01, DH06, DH04]

        List<String> selected = firstK(orders, 3).stream()
                .map(Order::orderId).toList();
        System.out.println(selected);
        // [DH03, DH02, DH05]

        Map<String, List<Order>> byRegion = sortActive(orders).stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.toList()));
        byRegion.forEach((region, queue) -> System.out.println(
                region + ": " + queue.stream()
                        .map(Order::orderId).toList()));
    }
}
~~~

`sortActive` filters for active orders **before** sorting. The expression `thenComparing(Comparator.comparingInt(...).reversed())` reverses only the **priority key**, not the entire key tuple. Placing `.reversed()` after chaining the full comparator would accidentally reverse `region`, `dueAt`, and `orderId` as well.

`firstK` maintains a heap whose head is the **worst candidate among the K best candidates seen so far** under `QUEUE_ORDER`. When an order better than the heap's root is encountered, replace the root. Finally, sort the K elements to emit them in exact order. For small K, this uses roughly `O(K)` extra memory for the heap instead of sorting the entire dataset, and processes n records in roughly `O(n log K + K log K)` time. Since the source data is already in a `List` in the example, this is the **additional** selection cost; streaming directly from the source can reduce the need to load everything into RAM.

**Assumptions of the example:** `REGIONS` is an illustrative catalog; a production system must pin the code-table version. `validate` checks critical fields but **does not automatically deduplicate `orderId`**, so duplicate input records must be resolved beforehand. If the input contains the same order ID multiple times, the output may count it multiple times even when the comparator is correct.

## 6. Mandatory Properties of a Comparator

A consistent comparator must yield an ordering relation aligned with the rules, and in particular must satisfy **sign antisymmetry** and **transitivity**:

- If `compare(a, b) < 0`, then `compare(b, a) > 0`.
- If `a < b` and `b < c`, then `a < c` must hold.
- If `compare(a, b) == 0`, the two objects are treated as equivalent by the comparator under that ordering; this **does not necessarily** mean `a.equals(b)`.

If a comparator is not transitive, some sort implementations may detect it and throw an exception, or produce unreliable results. For example, a comparator depending on `Instant.now()`, random values, or data mutated during comparison will evaluate the same pair of elements differently at different times.

### 6.1. Common Implementation Mistakes

**Using subtraction to compare integers:**

~~~java
// Avoid: can overflow int at extreme values.
Comparator<Integer> unsafe = (a, b) -> a - b;

// Prefer:
Comparator<Integer> safe = Integer::compare;
~~~

In the example `priority` is bounded to 0–10 so overflow cannot occur, yet using `comparingInt` or `Integer.compare` remains clearer and safely reusable.

**Letting the comparator return 0 when ID keys differ:** a comparator examining only `priority` will return 0 for many distinct orders. `List.sort` and `Stream.sorted` on an ordered source can preserve the original relative order of tied elements, but you **should not rely on that** for stable ordering across distributed sources or repeated queries. Add a unique tie-breaker key.

**Inserting elements that compare equal into a `TreeSet`:** `TreeSet` relies on the comparator to decide which elements are considered duplicates. Two orders with different IDs for which the comparator returns 0 may be retained as **a single element**, dropping records. With `TreeMap`, you must likewise ensure comparison keys accurately reflect the desired uniqueness. When you need to keep all records, use a `List` and sort it, or design a comparator that distinguishes them.

**Using a comparator inconsistent with `equals` in ordered set structures:** Java allows comparators that are inconsistent with `equals`, but containment behavior in ordered collections will differ from standard `Set` expectations. You must explicitly decide whether uniqueness is "by `orderId`," "by sort key," or "allow multiple events with the same timestamp."

**Mutating keys while sorting:** data or lookup tables changing during comparison break consistency guarantees. Use immutable records/objects, freeze the snapshot, and convert all keys into canonical form before sorting.

## 7. Filtering, Joining, Grouping, and Selecting Results

### 7.1. Filter Before or After?

In the example, `active` is an eligibility condition. If the business wants "the first three active orders," you must **filter active before `limit(3)`**:

~~~java
List<Order> top3Active = orders.stream()
        .filter(Order::active)
        .sorted(SortingSelection.QUEUE_ORDER)
        .limit(3)
        .toList();
~~~

If you take the first 3 orders and only then filter active, an inactive order can occupy a slot and leave only 2 orders in the output. Note that the snippet above assumes already-validated data; complete code calls `validate` before comparing.

### 7.2. Sorting and `groupBy`

The order of records in the source set **does not automatically establish order across groups** after `groupingBy`, because a standard `HashMap` does not guarantee key iteration order. If you need groups emitted in ascending region code order, you can use `TreeMap::new` as shown in the Java example above.

When the goal is "select the top 3 **within each region**," the rule differs from "top 3 **overall**." You must group by region and then sort using the group's **internal** key tuple:

~~~java
Comparator<Order> withinRegion =
        Comparator.comparing(Order::dueAt)
                .thenComparing(
                        Comparator.comparingInt(
                                (Order o) -> o.priority()).reversed())
                .thenComparing(Order::orderId);

Map<String, List<Order>> top3ByRegion =
        SortingSelection.sortActive(orders).stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.collectingAndThen(
                                Collectors.toList(),
                                group -> group.stream()
                                        .sorted(withinRegion)
                                        .limit(3)
                                        .toList())));
~~~

Per-region top-K produces **per-group** results, not chunks of size K sliced from a network-wide list. When joining with catalogs or delivery statuses, resolve one-to-many relationships and effective records before sorting; otherwise a single `orderId` may appear multiple times in the top-K.

### 7.3. Sort Before or After Aggregating?

For a "top 5 regions by revenue" report, the right sequence is:

1. Normalize, filter valid orders, and resolve duplicates/refunds per the contract.
2. **Group and sum revenue** for each region.
3. **Sort total revenue descending**, adding region code as a tie-breaker.
4. **Take the first 5 regions**.

If you sort individual orders by amount and take 5 orders before grouping, that solves **the 5 highest-value orders**, not the 5 highest-revenue regions. Sorting and aggregation cannot be freely reordered when the business goals differ.

## 8. Selecting Top-K and Paginating by the Rules

### 8.1. Full Sort vs. Heap

| Strategy | Idea | Typical cost | When suitable |
| --- | --- | --- | --- |
| Full sort then take K | `sorted(comparator).limit(K)` | `O(n log n)` time; may need to buffer many elements | Small lists, full order needed |
| Bounded heap of K candidates | Maintain the K best elements | `O(n log K + K log K)` time; `O(K)` extra memory | K small relative to n, large source |
| Per-group Top-K | Each group has its own heap/top-K | Depends on number of groups and K | Ranking per region |
| Database with index | `ORDER BY ... LIMIT K` on a matching index | Depends on query plan and selectivity | Data already resides in the database |

The choice of algorithm **must not alter the final result** under the contract. If a comparator lacks a tie-breaker, two algorithms can pick different records at the K boundary that both compare "equal" on the leading keys; this is why establishing a total order matters.

### 8.2. Pagination: Stabilize First, Choose Cursor Second

Using `OFFSET` to fetch the second page of a changing dataset easily causes duplicates or skipped records when new records are inserted ahead in the list. **Keyset pagination** resumes from the key tuple of the last element on the previous page.

For example, with `region ASC, due_at ASC, priority DESC, order_id ASC`, the cursor cannot store only `due_at`; it needs **all four keys**, along with the contract version and filters. To fetch records after the cursor when all fields are non-null and have a deterministic order, the continuation predicate can be expressed as:

~~~sql
SELECT order_id, region, due_at, priority
FROM orders
WHERE active = TRUE
  AND (
       region > :last_region
       OR (region = :last_region AND due_at > :last_due_at)
       OR (region = :last_region AND due_at = :last_due_at
           AND priority < :last_priority)
       OR (region = :last_region AND due_at = :last_due_at
           AND priority = :last_priority AND order_id > :last_order_id)
  )
ORDER BY region ASC, due_at ASC, priority DESC, order_id ASC
LIMIT 50;
~~~

This is illustrative SQL using normalized values and the database's comparison rules; differences in collation, nulls, or temporal types can cause SQL and Java to order differently. The pagination contract must also pin a **snapshot/as-of** point or define a policy for accepting data mutations between pages. Keyset pagination by itself does not prevent a record whose sort key is modified or newly inserted ahead of the cursor.

**Caution:** when ascending and descending keys are mixed in `ORDER BY`, the continuation predicate must invert the comparison operator accordingly per component. In the example, `priority DESC` requires `priority < :last_priority` when preceding keys are equal.

## 9. Batch, Streaming, and Distributed Processing

### 9.1. Batch: Sorting on a Finalized Result Set

Batch fits periodic reports, file exports, or top-K computation over a bounded data snapshot. For reruns to produce equivalent results, fix the **source snapshot**, schema version, normalization rules, comparator, reference tables, and filter conditions. If an implementation changes sort keys or null handling, bump `sortRuleVersion` or the output contract version.

When data does not fit in memory, use **external sort**: read in chunks, sort runs on disk, and merge them using the same comparator. Splitting chunks or changing thread counts must not alter the order dictated by the pinned keys. Database indexes or specialized libraries can be used instead of loading the entire source into a `List`.

### 9.2. Streaming: Read Order Differs from Event Order

Streaming usually receives data asynchronously. An event arriving earlier in **processing time** did not necessarily occur earlier in **event time**. If you need to sort by event time, you must decide:

- Does the system retain state to wait for late events?
- Which window is sorted: 1 minute, 5 minutes, or a delivery session?
- What do the **watermark** and allowed lateness mean when publishing results?
- When a late event arrives after top-K has been published, do you emit a correction or retract the prior ranking?
- If ranking is based on the latest order state, does each corrective event update the order's position within its group properly?

An unbounded stream **cannot wait for every event to sort everything once** like a finite list. You typically sort over bounded windows, maintain stateful/keyed top-K, or emit versioned updates.

For example, within a 10-minute window, a newly arriving order event with an earlier deadline than the current third-place order pushes an order out of the top 3. If the sink only appends on every update, the list will contain both stale and new records. Outputs must be defined per snapshot/window and updated via keys, retractions, or corresponding transactions.

### 9.3. Distributed: Local Sort Is Not Global Sort

In a distributed system, each partition may be sorted locally, yet concatenating multiple partitions does not guarantee a **global order**. For instance, partition A holds deadlines 09:00 and 11:00; partition B holds 08:00 and 10:00. Concatenating the two sorted outputs yields 09:00, 11:00, 08:00, 10:00—**not globally ascending order**. You need a comparator-driven merge, range partitioning by key intervals, or an engine-level global sort step.

A global top-K problem can take the **local top-K from each partition** using the same comparator and then merge them to pick the global top-K, provided no candidates are misfiltered, data is cleanly partitioned, and the key set is fixed. If the comparator defines only a partial order without a tie-breaker, partitions may pick different boundary elements on retry. Adding a stable ID keeps results consistent.

Backpressure and resource limits must be accounted for: large sort/window buffers can consume heavy memory, and data arriving faster than it is processed drives latency up. You can use a K-heap, windowed state management, disk spill, checkpoints, and window bounds. On failure or rebalance, checkpoints must persist enough progress and top-K state to avoid losing candidates or double-counting.

## 10. Verifying Order and Result Equivalence Conditions

A sort can return the exact record count yet in the wrong order. You should verify at least three groups of conditions:

1. **Input-set correctness:** eligible record count, rejected count, and unique keys after deduplication match the contract.
2. **Ordering correctness:** for every adjacent pair `a_i`, `a_{i+1}` in the output, `compare(a_i, a_{i+1}) <= 0`; tie-breakers belong to the valid domain.
3. **Stability and reproducibility:** the same snapshot, comparator, and parameters yield the same sequence of IDs; permuting input order or partitions does not change the result under the contract.

### 10.1. Test Matrix

| Scenario | Expectation |
| --- | --- |
| Two orders in different regions | Compare by region first, regardless of deadlines in the other group |
| Same region, different deadlines | Earlier deadline comes first |
| Same region and deadline, different priorities | Higher priority comes first |
| Same region, deadline, and priority | Ascending `orderId` decides order |
| Priority scores of 0 or 10 | Handled within bounds, never inverted by subtraction |
| Duplicate `orderId` in input | Detected/resolved per contract, never silently emits two rows |
| Missing `dueAt` or invalid schema | Handled before sorting, never assigns a fabricated deadline |
| Timestamp strings with different offsets for the same instant | Compared by identical instant after normalization |
| Region code strings with differing casing | Normalized per contract before comparison |
| Priority strings `"10"` and `"9"` | Parsed numerically, not compared lexicographically |
| Reversed input order | Sorted `orderId` sequence remains unchanged |
| Data split across multiple partitions | Merge produces the same global order if required |
| Selecting top-K | Exact same K best elements under the pinned order |
| Next page in keyset pagination | No duplicates or omissions within a static snapshot |
| Rule version or reference table change | Signals contract change, not compared as identical version |

### 10.2. Java Verification Example

~~~java
import java.util.List;

// Place inside a test method with the orders list from the example above.
List<SortingSelection.Order> result =
        SortingSelection.sortActive(orders);

List<String> ids = result.stream()
        .map(SortingSelection.Order::orderId).toList();

if (!ids.equals(List.of(
        "DH03", "DH02", "DH05", "DH01", "DH06", "DH04"))) {
    throw new AssertionError("Unexpected order: " + ids);
}

for (int i = 1; i < result.size(); i++) {
    if (SortingSelection.QUEUE_ORDER.compare(
            result.get(i - 1), result.get(i)) > 0) {
        throw new AssertionError("Not sorted at index " + i);
    }
}

List<String> top3 = SortingSelection.firstK(orders, 3).stream()
        .map(SortingSelection.Order::orderId).toList();
if (!top3.equals(ids.subList(0, 3))) {
    throw new AssertionError("Top-K differs from full sort");
}
~~~

This illustrative test needs to sit in a method with the `orders` variable; in a real project, use a testing framework like JUnit. Checking `compare(a, b) <= 0` is a necessary condition for a sorted list; you must **also verify the ID set** to ensure no records were lost, not merely that the remaining rows are ordered.

### 10.3. Operational Invariants

- Given the same record set and fixed comparator, the sorted `orderId` sequence is deterministic when the tie-breaker is unique.
- Sorting **never** adds, removes, deduplicates, or alters individual record values on its own.
- `firstK` returns at most K rows and matches the K-element prefix of the full sorted list when using the same input scope.
- When performing per-group top-K, each group's count never exceeds K and every record is assigned to the right group.
- Published ordering is never silently altered by default locale, timezone, catalog version, or worker count.
- For pagination over an immutable snapshot, the union of cursor pages yields the exact result set with no duplicate or missing keys.

## 11. Self-Check Exercise: Which Key Is Right?

A case-tracking system receives the requirement: **"Within each department, cases due sooner are handled first; if two cases share a deadline, the more urgent one comes first; if still tied, case ID ascending. Rank only incomplete cases."**

**Question 1.** Write the key tuple: `department ASC, deadline ASC, urgency DESC, caseId ASC`, after filtering `completed = false`. Here `department` groups/outputs by department; if each department has its own separate queue, the intra-group comparator does not need to include `department`.

**Question 2.** If an HN case has an earlier deadline than an HCM case, will the key tuple above always place HN ahead of HCM? **No.** This is a per-department list; `department` comes first. For a company-wide queue prioritizing the earliest deadline overall, the key order must change.

**Question 3.** Two cases share the same department, deadline, and urgency, but have different `caseId` values—what should happen? **Sort by `caseId` ascending** so top-K and pagination yield deterministic results.

**Question 4.** Should a case missing a deadline be treated as due tomorrow? **Only if** a business rule permits it and records the origin of the default deadline. Otherwise, route it to an error/pending-clarification branch instead of fabricating an artificial order.

**Question 5.** Is taking the company-wide top 5 cases and splitting them by department equivalent to the top 5 for **each** department? **No.** Global top-K and per-group top-K are two different results.

**Question 6.** Does a distributed job sorting each partition and simply concatenating the output files produce a global order? **Not guaranteed.** You must merge or range-partition under the same sort key tuple, or use the engine's global sort capability.

When designing the **sorting and selection** step, clearly define **the target entity, key precedence, direction of each key, tie-breaking rules, invalid-data handling, global vs. per-group scope, and cross-run stability**. Only after these conditions are tested will Java `Comparator`, `Stream.sorted`, top-K, pagination, and batch/streaming/distributed execution return a list that matches the business decision.
