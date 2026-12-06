# Distinguishing Record-Set Concatenation from Keyed Joins

> **Chapter:** Joining and Enrichment  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **record-set concatenation** (append/concatenate/union) from **keyed joins** (keyed join/enrichment): one operation appends **rows**, while the other combines **related** records.
2. Explain `UNION ALL`, `UNION DISTINCT`, `Stream.concat`, and the join variants `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, and `FULL OUTER JOIN` within their appropriate scopes.
3. Determine **schema, grain, identity keys, cardinality, nullability, authoritative data sources, and versioning rules** before concatenating or joining.
4. Write **Java 17 + Collections/Stream API** examples to concatenate two order sets, build a lookup with duplicate-key checking, perform left/inner enrichment, and reconcile results.
5. Avoid common pitfalls: **treating append as join**, using `UNION` for "business deduplication", multiplying rows in a one-to-many join, losing records through inner joins, and miscalculating monetary totals.
6. Choose algorithms suitable for large datasets, batch, micro-batch, streaming, or distributed execution; handle **state, effective time, late-arriving data, backpressure, checkpoints, and replay**.
7. Verify data before and after transformation using row counts, keys, total values, and source traceability.

## 2. A Running Example

The system has two valid order sets across two days. Each row in the source sets represents **one order**, and `amountVnd` is the order value (not automatically a successfully paid amount).

**Source A — orders on Nov 28:**

| orderId | customerId | amountVnd |
| --- | --- | ---: |
| O100 | A01 | 100000 |
| O101 | A02 | 200000 |

**Source B — orders on Nov 29:**

| orderId | customerId | amountVnd |
| --- | --- | ---: |
| O102 | A01 | 80000 |
| O103 | A99 | 50000 |

There is a customer table for data enrichment:

| customerId | segment |
| --- | --- |
| A01 | VIP |
| A02 | REGULAR |
| A03 | VIP |

First objective: **combine the orders from both days** to compute order count and total value. Second objective: **attach the customer segment to each order**, keeping even orders whose customer ID is not found.

Result of concatenating sources A and B:

~~~text
O100  A01  100000
O101  A02  200000
O102  A01   80000
O103  A99   50000
------------------
4 orders, total 430000 VND
~~~

Result of enriching with the customer table:

| orderId | customerId | amountVnd | segment | Customer found? |
| --- | --- | ---: | --- | --- |
| O100 | A01 | 100000 | VIP | Yes |
| O101 | A02 | 200000 | REGULAR | Yes |
| O102 | A01 | 80000 | VIP | Yes |
| O103 | A99 | 50000 | null | No |

This is a **LEFT JOIN** on `customerId`, with the orders table on the left and the customer table on the right. The target structure retains **four orders**, the total remains **430000 VND**, while the number of orders that found a customer record is **three**.

If **INNER JOIN** is used, order O103 is dropped because A99 does not exist in the customer table. The result only has **three rows**, and the sum of the remaining rows is **380000 VND**. INNER JOIN is not technically wrong, but it can **produce the wrong KPI** if the requirement is to count all orders, including orders without reference data.

## 3. What Is Record-Set Concatenation?

### 3.1. Vertical concatenation: append/concatenate

Record-set concatenation places records from multiple sets into **a single output set of the same type/semantics**.

~~~text
Set A: [O100, O101]
Set B: [O102, O103]

Append A + B:
[O100, O101, O102, O103]
~~~

Conceptually, the row count of an **all-row-preserving concatenation** is:

\[
|A \mathbin{+\!\!+} B| = |A| + |B|.
\]

In the example: \(2 + 2 = 4\) rows. The `++` notation here refers to **concatenating sequences of records**, not adding monetary amounts or joining by a key.

Commonly used tools:

- SQL: `UNION ALL` when you want to keep all rows from queries with compatible columns.
- Java Stream API: `Stream.concat(a.stream(), b.stream())` to concatenate two streams.
- Batch processors: appending partitions/datasets that have a normalized schema.
- Event streaming: merging multiple event sources into a single processing stream, accompanied by **metadata on source, schema version, and offset**.

**Two rows do not need the same `customerId` to be appended.** Orders O100 and O101 still appear in the output even without a shared key. Append does not ask "who is the customer?" to decide whether to combine rows.

### 3.2. `UNION ALL` vs. `UNION`

In SQL:

- `UNION ALL` keeps all result rows from both query branches, **including rows with identical values**.
- `UNION` (typically equivalent to `UNION DISTINCT` depending on the dialect) eliminates rows that **duplicate all selected columns** according to the database's comparison semantics.

Example:

~~~text
A: (O100, A01, 100000)
B: (O100, A01, 100000)

UNION ALL -> 2 rows
UNION     -> 1 identical row
~~~

However, suppose source B carries an adjustment:

~~~text
A: (O100, A01, 100000, revision=1)
B: (O100, A01,  90000, revision=2)
~~~

`UNION` **cannot automatically decide** which is the current version of order O100; the two rows have different values, so both may remain. Conversely, two genuinely distinct orders whose IDs/keys were omitted from the projection and whose remaining columns happen to match may be mistakenly eliminated by `UNION`.

Therefore:

> **Deduplicating rows by full value is not synonymous with deduplication by business key and version.**

To handle replays, CDC, or updates, you must specify `eventId`, `orderId`, `revision`, status, and record-selection policy according to the **data contract**, rather than using `UNION DISTINCT` as a generic bug-fixing tool.

### 3.3. Preconditions Before Concatenating

Two sets can be appended when their records **are interpreted as the same target data type**. You need to check:

| Topic | Question |
| --- | --- |
| **Schema** | Do both sources have the same field names, types, and nullability according to the target contract? |
| **Units** | Is `amountVnd` in VND in both sources, or is one side in cents/USD? |
| **Semantics** | Does one side hold placed order amounts while the other holds collected payments? If so, should they really be concatenated? |
| **Identity** | Is `orderId` unique across days/tenants? |
| **Time** | Do `occurredAt`, `businessDate`, and timezone share the same definition? |
| **Provenance** | Can a record be traced back to which source/day/processing run it came from? |
| **Version** | Do the two sources have different schema versions requiring mapping before concatenation? |
| **Duplicates** | Does the same transaction appear in two snapshots or a retransmission? |

When concatenating sets, you may need to add `sourceSystem`, `sourcePartition`, or `ingestionBatchId` in metadata for traceability. Do not introduce a new field that breaks compatibility with consumers without updating the contract.

### 3.4. Concatenation Does Not Guarantee Business Order

`Stream.concat` can preserve encounter order based on the characteristics of two ordered streams, but it **does not automatically sort all records by time**. If A has an event at 11:00 and B has an event at 10:00, appending A before B can still output the 11:00 record before the 10:00 one.

Similarly, `UNION ALL` in SQL **does not guarantee result ordering** without an outermost `ORDER BY`. When event-time windowing or display ordering is needed, sort or construct an explicit time key rather than inferring order from source arrival or concatenation order.

## 4. What Is a Keyed Join?

### 4.1. Horizontal combination based on relationships

`JOIN` uses a **join condition** to determine which record in the left set relates to which record in the right set.

In the example:

~~~text
Orders (left)              Customers (right)

O100  A01  100000   ---->  A01  VIP
O101  A02  200000   ---->  A02  REGULAR
O102  A01   80000   ---->  A01  VIP
O103  A99   50000   -X->   not found

Condition: Orders.customerId = Customers.customerId
~~~

Unlike append, a join **can change both the number of columns** and **the number of rows**. One row on the left can match zero, one, or many rows on the right.

**Enrichment** is a join use case that uses reference data to add attributes: segment name, region, product status, category, approved exchange rate, etc. However, not all enrichment is a simple table join: it may require API lookups, temporal joins, or rules for handling missing reference data.

### 4.2. Common Join Types

| Type | Which records are kept? | For O103/A99 in the example |
| --- | --- | --- |
| **INNER JOIN** | Only pairs satisfying the join condition | O103 does not appear |
| **LEFT JOIN** | All left records; adds right attributes if found | O103 kept, `segment=null` |
| **RIGHT JOIN** | All right records; adds left records if found | A03 may appear even without an order |
| **FULL OUTER JOIN** | All records from both sides, paired where matched | Keeps O103 and also customer A03 with no orders |
| **CROSS JOIN** | Every left × right pair, no key required | 4 orders × 3 customers = 12 pairs |

With RIGHT/FULL JOIN, the result can contain records **without an orderId**; you must not treat every output row as an order. When enriching order data, `LEFT JOIN` is usually appropriate if the requirement is to **keep all orders**.

A `LEFT JOIN` can also produce **multiple rows for one order** if the key on the right is not unique. It does not automatically guarantee "output equals order count" unless the reference table contract is verified.

### 4.3. Cardinality: The Condition Determining Correctness

For `Orders.customerId = Customers.customerId`, we expect:

- One customer can have **many orders**.
- Each order, at the selected point in time, looks up **at most one valid customer row**.

That is a **many-to-one** relationship from orders to customers. If the customer table contains two rows for A02 with duplicate keys and both are joined, O101 will have two result rows.

| Left key | Matching rows on right | INNER JOIN produces | LEFT JOIN produces |
| --- | ---: | ---: | ---: |
| O100 → A01 | 1 | 1 | 1 |
| O103 → A99 | 0 | 0 | 1 row, right attributes null |
| O101 → A02 | 2 | 2 | 2 |

If A02 appears twice in the customers table, the total after `LEFT JOIN` becomes **630000 VND** if we sum `amountVnd` across all result rows (inflated by 200000 from O101). This is **row multiplication caused by join**, not a new payment.

**Rule:** Before summing amounts after a join, you must know the **grain and cardinality** of the post-join dataset. For many-to-one enrichment, ensure lookup yields a single unique value per key/point-in-time; otherwise quarantine or select the authoritative record by version/time.

## 5. Comparing Append and Keyed Join

| Criterion | Record-set concatenation (append/union) | Keyed join (join/enrichment) |
| --- | --- | --- |
| **Combination direction** | Primarily increases **row** count | Primarily adds **attributes**, though row count can also change |
| **Matching condition** | No shared key required | Requires an explicit relationship/key condition |
| **Schema** | Branches require a compatible/canonical schema | Both sides can have different schemas; typically selects needed columns |
| **Output grain** | Usually preserves the grain of each source record | Depends on cardinality and join type |
| **Row count** | When preserving all rows: \(|A|+|B|\) | Can be 0, less than, equal to, or greater than \(|A|\) |
| **Unmatched data** | No concept of matching | Inner drops, left keeps with null per policy |
| **Duplicates** | `UNION ALL` retains duplicate rows | Duplicate right keys in join can multiply rows |
| **Use cases** | Merging daily logs/files, combining data partitions | Attaching customer segment, product info, exchange rates |
| **Memory** | Can process record-by-record without holding large state | Hash join must hold build side; streaming join needs state/waiting |
| **Reconciliation** | Count/contribution from each source set | Matched/unmatched counts, cardinality, pre/post totals |

You can **append first, join later**, or join each source then append results. The two approaches are **not automatically equivalent**: if the reference table changes between joins, or sources use different key schemas/definitions, results may differ. Operation ordering must follow the data contract and effective time.

## 6. Java 17 Example: From `Stream.concat` to Left/Inner Join

The following Java 17 program simulates:

1. **Concatenating** two `List<Order>` instances using `Stream.concat`.
2. Building a lookup table `Map<customerId, Customer>`; **rejecting duplicate customer IDs** instead of overwriting.
3. **LEFT JOIN** keeping all orders; the segment field is null if no customer is found.
4. **INNER JOIN** keeping only successfully enriched orders.
5. Reconciling order counts and total amounts across stages.

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class AppendVsJoinExample {

    record Order(String orderId, String customerId, long amountVnd) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || amountVnd < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Customer(String customerId, String segment) {
        Customer {
            if (customerId == null || customerId.isBlank()
                    || segment == null || segment.isBlank()) {
                throw new IllegalArgumentException("Invalid customer");
            }
        }
    }

    // segment=null only when no customer is found, with matched=false.
    record EnrichedOrder(Order order, String segment, boolean matched) {}

    static long totalAmount(List<Order> orders) {
        return orders.stream()
            .mapToLong(Order::amountVnd)
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Order> day28 = List.of(
            new Order("O100", "A01", 100_000),
            new Order("O101", "A02", 200_000)
        );
        List<Order> day29 = List.of(
            new Order("O102", "A01", 80_000),
            new Order("O103", "A99", 50_000)
        );

        // VERTICAL APPEND: no lookup by key.
        List<Order> appended = Stream
            .concat(day28.stream(), day29.stream())
            .toList();

        List<Customer> customers = List.of(
            new Customer("A01", "VIP"),
            new Customer("A02", "REGULAR"),
            new Customer("A03", "VIP")
        );

        // Right-side lookup: one customer has exactly one current row.
        // Throw an error if duplicate customerId exists instead of picking arbitrarily.
        Map<String, Customer> customerById = customers.stream()
            .collect(Collectors.toMap(
                Customer::customerId,
                Function.identity(),
                (first, second) -> {
                    throw new IllegalStateException(
                        "Duplicate customerId: " + first.customerId()
                    );
                }
            ));

        // LEFT JOIN: all orders are preserved.
        List<EnrichedOrder> leftJoined = appended.stream()
            .map(order -> {
                Customer customer = customerById.get(
                    order.customerId()
                );
                return new EnrichedOrder(
                    order,
                    customer == null ? null : customer.segment(),
                    customer != null
                );
            })
            .toList();

        // INNER JOIN: keep only orders where a customer was found.
        List<EnrichedOrder> innerJoined = leftJoined.stream()
            .filter(EnrichedOrder::matched)
            .toList();

        System.out.println(
            "Appended=" + appended.size()
                + ", amount=" + totalAmount(appended)
        );

        leftJoined.forEach(row -> System.out.println(
            row.order().orderId() + " -> "
                + (row.matched() ? row.segment() : "<UNMATCHED>")
        ));

        long leftAmount = leftJoined.stream()
            .mapToLong(row -> row.order().amountVnd())
            .reduce(0L, Math::addExact);
        long innerAmount = innerJoined.stream()
            .mapToLong(row -> row.order().amountVnd())
            .reduce(0L, Math::addExact);

        System.out.println(
            "LEFT count=" + leftJoined.size() + ", amount=" + leftAmount
        );
        System.out.println(
            "INNER count=" + innerJoined.size() + ", amount=" + innerAmount
        );
    }
}
~~~

Expected output:

~~~text
Appended=4, amount=430000
O100 -> VIP
O101 -> REGULAR
O102 -> VIP
O103 -> <UNMATCHED>
LEFT count=4, amount=430000
INNER count=3, amount=380000
~~~

### 6.1. Explaining Each Operation

- `Stream.concat` **concatenates** two streams without inspecting `customerId`. Orders O100 and O102 belong to the same customer A01 yet remain **two distinct orders**.
- `Collectors.toMap` builds a **hash lookup** for the customer side; the merge function rejects duplicate customer IDs. Without checking, code might pick a record based on ingestion order, making results hard to reproduce.
- `map` looks up `customerById.get(order.customerId())` and **enriches** the segment attribute. With the right table having one row per key, each order produces one output; this is a property of the verified data and lookup, not a universal guarantee for every join.
- `leftJoined` preserves O103, with `segment=null` and `matched=false` to **distinguish missing reference data from an actual segment label**.
- `innerJoined` drops O103; consequently, the total decreases from 430000 to 380000. This is a **different scope** and should not be reconciled against all orders without explanation.
- `toList()` in the example holds the entire result of a small set in memory, which is **not directly suitable for unbounded data**. Large inputs require streaming/batching/chunking and a bounded-buffer sink.
- `Math.addExact` detects overflow when summing `long` values. Number ranges and currency units must be controlled from the outset.

**Explicit limitations of the example:** the customer table is a **current snapshot**, without effective times or versions. The program does not yet deduplicate `orderId` or process CDC updates, does not query a broker/database, has no checkpoints, and does not simulate distributed storage. This is a **Java Stream API on Collections** example, not an event streaming engine.

### 6.2. Do Not Use `Stream.concat` to Simulate a Join

The code below only **concatenates two sets of data types**; it does not pair corresponding rows:

~~~java
// Does not produce an Order paired with its corresponding Customer.
// Conceptual example: if cast to Object, it only concatenates objects.
Stream<Object> mixed = Stream.concat(
    orders.stream().map(x -> (Object) x),
    customers.stream().map(x -> (Object) x)
);
~~~

If consumers need the `segment` field on an order, you must **look up by key** and specify the join type. Also do not rely on row indices `orders.get(i)` and `customers.get(i)` unless there is a very specific positional-alignment contract; the two sets can differ in row count and ordering.

## 7. SQL: `UNION ALL` and `JOIN` Solve Two Different Problems

### 7.1. Concatenating Sets with Compatible Schemas

~~~sql
SELECT order_id, customer_id, amount_vnd
FROM orders_2026_11_28

UNION ALL

SELECT order_id, customer_id, amount_vnd
FROM orders_2026_11_29;
~~~

The standard requirement is that `UNION ALL` branches have the **same number of columns**, compatible types at each position, and values with the same semantics. **Display column names are usually determined by the first branch**, though this should be checked for the specific SQL dialect.

Dangerous example:

~~~sql
-- Risk of mismatch when both columns are strings:
SELECT order_id, customer_id, amount_vnd FROM orders_day_1
UNION ALL
SELECT customer_id, order_id, amount_vnd FROM orders_day_2;
~~~

Two string columns `order_id` and `customer_id` can be **misaligned positionally without any type error**. You must use **projection/aliases in the exact order**, never inferring schema from an arbitrary source column order.

If sources have two different field names for the same value, convert to a **canonical schema** before `UNION ALL`. If one side has `amount_vnd` and the other has `amount_usd`, do not append values under a single currency column without a currency conversion rule.

### 7.2. Keyed Join After Concatenation

~~~sql
WITH all_orders AS (
    SELECT order_id, customer_id, amount_vnd
    FROM orders_2026_11_28
    UNION ALL
    SELECT order_id, customer_id, amount_vnd
    FROM orders_2026_11_29
)
SELECT
    o.order_id,
    o.customer_id,
    o.amount_vnd,
    c.segment
FROM all_orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
ORDER BY o.order_id;
~~~

In the example, `LEFT JOIN` returns four rows. Replacing `LEFT JOIN` with `INNER JOIN` drops O103 if `customers` lacks A99.

**Cardinality warning:** the SQL snippet assumes `customers.customer_id` is unique **within the snapshot being used**. If the customer table has multiple versions for the same ID, you must add an effective-time condition or select the appropriate version; do not arbitrarily use `DISTINCT` to hide multiplied rows.

### 7.3. `LEFT JOIN` Combined with `WHERE` Can Drop Unmatched Rows

~~~sql
-- Only retrieve orders whose customer is VIP:
SELECT o.order_id, c.segment
FROM all_orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE c.segment = 'VIP';
~~~

`WHERE c.segment='VIP'` filters out rows where the right-side column is null; when the goal is to **keep all orders**, this query no longer preserves unmatched orders. If you need to **keep all orders while only attaching customer attributes when the customer is VIP**, you can place the corresponding condition in `ON` (and must distinguish "customer not found" from "non-VIP customer" per business rules).

There is no rigid rule that "right-side conditions must always go in ON": the right placement depends on whether you want to **filter the output** or **restrict matched right records while preserving the left side**.

### 7.4. Anti-Join to Inspect Missing Reference Data

You can query orders for which no customer was found:

~~~sql
SELECT o.order_id, o.customer_id
FROM all_orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM customers c
    WHERE c.customer_id = o.customer_id
);
~~~

`NOT EXISTS` expresses **"no matching record exists"**, typically avoiding `NULL`-related traps found in some `NOT IN` formulations. In the example, the result is O103/A99. This is an **unmatched count** measurement step, not necessarily an error: depending on the contract, some records may be accepted as awaiting enrichment or left with `segment=null`.

## 8. Join Keys and Data Granularity (Grain)

### 8.1. Choosing Keys by Business Semantics

A join key is not merely "two fields with the same name":

| Question | Example |
| --- | --- |
| Which **entity** do both sets refer to? | `orders.customerId` ↔ `customers.customerId` |
| Is the key unique within a **tenant scope**? | May require `(tenantId, customerId)` |
| Is **schema/version** needed? | Source changed IDs or aliases across versions |
| Can the key be null/blank? | Missing keys must not be mapped to an arbitrary customer |
| Are type/comparison rules consistent? | `"001"` may differ from `"1"` if treated as an identifier |
| Should the join use **effective time**? | Customer segment at the time the order was placed |
| Are there multiple records on each side? | Many-to-many can cause pair explosion |

With multiple tenants, `customerId=A01` in tenant X is not necessarily the same person as A01 in tenant Y. Joining without `tenantId` can **match the wrong entity** even without producing duplicates.

### 8.2. Pre-Join and Post-Join Grain

- `orders`: **one row per order**.
- `customers`: assumed **one row per customer** in the snapshot.
- `orders LEFT JOIN customers`: can maintain **one row per order** if the right side is unique per lookup key.
- `orders JOIN order_items`: **one row per order–line item pair**; an order with two items becomes two rows.

If you join payments with items and then compute `SUM(payment.amountVnd)`, the collected amount may be **repeated by the number of items**. To compute revenue per product, you need a rule to **allocate** money down to items rather than copying the payment amount onto every row and summing.

Do not judge a join solely by whether it "runs". You must measure **pre/post row counts**, unique keys, unmatched counts, matches per key, total amount differences, and **output grain**.

### 8.3. When the Right Side Has Multiple Versions

Suppose customer A01 changes segment over time:

| customerId | segment | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- |
| A01 | REGULAR | 2026-01-01 | 2026-11-01 |
| A01 | VIP | 2026-11-01 | null (current) |

For a report of "segment **at the time the order occurred**", joining solely on `customerId` is insufficient: both historical rows can match. You must have `order.occurredAt` and a condition like:

~~~text
customerId matches
AND validFrom <= order.occurredAt
AND (validTo IS NULL OR order.occurredAt < validTo)
~~~

This is a **temporal/as-of join** using a half-open effective interval `[validFrom, validTo)`. The contract must ensure that effective intervals for the same ID **do not overlap** or define a precedence/conflict-detection rule.

If a KPI asks for "total historical revenue of customers who are currently VIP", using the current snapshot may be appropriate. The two queries serve **two different business definitions**; do not treat one as a bug fix for the other.

## 9. Memory, Join Algorithms, and Large Data

### 9.1. Append Is Often Cheaper Than Join in State

To append two sources with validated schemas, we can **read record-by-record and write record-by-record** to an appropriate sink without holding both sets in RAM.

Keyed joins typically require **state for one or both sides**, or an out-of-memory lookup mechanism:

| Scenario | Common approach | Costs to consider |
| --- | --- | --- |
| Small reference table, large fact set | In-RAM hash lookup / small broadcast | Memory proportional to dimension size |
| Both sides large, sortable | Sort-merge join | Sort/spill, disk I/O, merge buffers |
| Both sides large, unsorted | Partitioned hash join / shuffle | Network, skew, partitioning, spill |
| Reference already indexed | Keyed lookup / batched lookups | Latency, QPS, timeouts, versioning |
| Stream with current table snapshot | Stream-table lookup/join | Table state, consistency |
| Two streams waiting to match | Windowed stream-stream join | Left/right state, late data, TTL |

`java.util.stream.Stream` helps write `map`/`filter`/`concat` over collections, but **does not automatically provide a distributed join with checkpointing**. For large data, use an appropriate engine/storage mechanism and avoid calling `collect(toList())` on an entire dataset.

### 9.2. Preventing Pair Explosion from Many-to-Many

Suppose a key appears 500,000 times on the left and 200,000 times on the right. A full join can produce:

\[
500000 \times 200000 = 100000000000
\]

that is, **100 billion record pairs** for that single key alone. Simply adding RAM or workers will not shrink this output if the business logic truly demands every pair.

You should:

1. Check **expected cardinality** before joining.
2. Verify that the side treated as a dimension is genuinely unique per key/version.
3. Choose the right **grain**; sometimes you only need to aggregate the many side before joining.
4. Use limits, spilling, partitioning, or time/version-constrained joins.
5. Fail fast when cardinality exceeds the contract rather than silently multiplying totals.

### 9.3. Memory Budgets and Backpressure

A batch join may push records through buffers/shuffles; a streaming join may store **pending unmatched events** in state. If the source receives 10,000 records/second while the sink only processes 7,000, the backlog grows by 3,000 records/second without throttling.

You must bound queue/batch sizes, control worker counts, and monitor state size, heap/RSS, spill, network lag, checkpoint duration, and hot keys. **A queue bounded by element count does not bound the byte size of each record**; a record size limit is still needed.

Distributing by key brings records that need to be joined to the same processor, but a **hot key** can overload one partition. You need a plan to handle skew and ensure the final result is not split into two unmerged records for the same key.

## 10. Batch, Micro-Batch, and Streaming: Differences in Time and State

### 10.1. Batch: Multiple Finite Sets

Batch processing typically ingests multiple daily files/snapshots, then appends, normalizes, and joins them with a dimension snapshot.

Illustrative flow:

~~~mermaid
flowchart LR
    A["Orders Nov 28"] --> U["UNION ALL / append"]
    B["Orders Nov 29"] --> U
    U --> V["Validate + dedup per contract"]
    V --> J["Join customers by key/time"]
    C["Customers snapshot / history"] --> J
    J --> O["Output + unmatched metrics"]
    V --> Q["Quarantine invalid records"]
~~~

When re-running on the same snapshot, it must produce identical results. For sinks, use **partition overwrite / keyed upsert and output versioning** instead of blind appends that write duplicate rows. If two source files have overlapping ranges, apply a **dedup or version-selection** policy before publishing.

### 10.2. Micro-Batch: Related Data Across Batches

In micro-batching, an order might arrive in batch 1 while customer information arrives in batch 2. If the goal requires full enrichment, the pipeline must decide:

- Should the order be **emitted provisionally with segment=null**?
- When the customer arrives later, should **the previously emitted record be updated**?
- How long should the pipeline wait for an unmatched customer?
- If batch 1 is replayed, what mechanism prevents emitting duplicate records?
- When a dimension changes version, should records join by **order time** or **current value**?

Separate batches do not automatically perform **cross-batch joins** without maintaining persistent state or a reference store.

### 10.3. Stream–Table Join and Stream–Stream Join

**Stream–table join**: each order event looks up the customer table state at a point determined by policy. You must know whether the lookup uses the **current snapshot**, the snapshot at processing time, or the **historical record at event time**. Asynchronous lookups require retries, timeouts, request limits, and a policy when the reference table is unavailable.

**Stream–stream join**: two event streams arrive independently and may be **out of order or delayed**. For example, `OrderCreated` and `PaymentCaptured` joined on `orderId` within an allowed time interval. The processor must hold pending state for both sides, enforce join keys and time rules, and decide when a record is considered finally unmatched.

An example time-bounded join rule:

~~~text
joinKey = orderId
match if payment.eventTime >= order.eventTime
     and payment.eventTime < order.eventTime + 30 minutes
~~~

The rule above is solely an **educational assumption**; the 30-minute duration and whether payment is allowed before order creation time must be confirmed with actual business requirements. Without bounded wait times or retention, state on both streams can grow indefinitely.

### 10.4. Watermarks, Late Data, and Record Corrections

If a `PaymentCaptured` event occurred at 10:01 but reaches the consumer at 10:10, an **event-time** join still evaluates the contracted validity interval rather than automatically moving the record into the 10:10 window.

- **Watermark** estimates event-time progress according to policy to decide when to close state; it **does not guarantee all old events have arrived**.
- **Allowed lateness** and **state retention** determine whether late data is retroactively joined or routed to correction/backfill/quarantine.
- **CDC updates/deletes** for customers change the dimension; if output represents current state, previous enrichment results may need to be updated/retracted.
- If **history at event time** is required, you need a versioned dimension or temporal lookup; keeping only the latest customer state is insufficient to reconstruct history.

Difference from append: merging rows from two topics may not require maintaining a large lookup table, whereas **joins must maintain/look up relationships between both sides by key and time**.

### 10.5. Exactly-Once and Idempotency

Suppose the program successfully emits O100 with VIP, then fails before committing the checkpoint. Upon restart, the source redelivers O100.

If the sink only **appends** join results, O100 may appear **twice** even though the business source only has one order. The design can use:

1. **Stable source identifiers** (`orderId`, `eventId`, `revision` depending on event type).
2. **Stable output keys** for an enrichment result, e.g., `(orderId, referenceVersion)` or `(orderId, outputRevision)` per contract.
3. **Upserts/transactions** when supported by the sink, or durable deduplication and consistent checkpointing.
4. **Manifests/offsets/batch IDs** to trace read ranges and perform controlled replays.
5. **Correction policies** when dimensions change or records arrive late.

Simply having an engine with exactly-once processing for internal state does not mean **every external API sees exactly-once**. You must verify end-to-end across source, state, outbox/broker, and sink.

## 11. Data Quality, Lineage, and Access Control

### 11.1. What Traceability Metadata Should Be Kept?

For `EnrichedOrder` output, alongside business fields, metadata or traceability links should capture:

- Fact source, date/partition, `orderId`, schema version, and batch/offset.
- Dimension source, `customerId`, snapshot/version, or effective interval.
- `joinType`, `joinKey`, rule version, enrichment timestamp.
- `matched/unmatched`, status indicating pending enrichment or correction.
- Run ID/checkpoint/output revision for replay and reconciliation.

It is not necessary to duplicate full raw records or sensitive customer details into every output. Apply **projections/allowlists**, access permissions, and retention periods per actual requirements. **Lineage** can use manifests, source IDs, and durable metadata instead of storing sensitive payloads everywhere.

### 11.2. Three Types of Non-Matching Situations

| Situation | Example | Required handling definition |
| --- | --- | --- |
| **Fact missing key** | Order without `customerId` | Reject/quarantine; never assign an arbitrary customer |
| **Valid key, dimension not yet found** | O103 → A99 | Keep unmatched, await backfill, or filter per approved KPI |
| **Key matches multiple dimension rows** | Duplicate A02 or two overlapping versions | Conflict/quarantine or pick record by version/time rule |

Do not assume every unmatched record is a source error: for example, an order can arrive before the customer system syncs. Conversely, do not silently turn null into `"REGULAR"` unless that is explicit business policy, as doing so skews segment reports.

### 11.3. Metrics to Monitor

| Metric | Purpose |
| --- | --- |
| Row count per source before append | Verify read scope and data volume |
| Row count after append, duplicate business keys | Detect overlapping ranges, retries |
| Fact row count before join | Reconciliation baseline |
| Match/unmatched count/rate | Assess enrichment completeness |
| Max/average matches per key | Detect unexpected cardinality |
| Duplicate dimension keys, version conflicts | Detect corrupted reference data |
| Total amount pre/post join | Detect dropped or multiplied monetary values |
| Latency/lag per join side | Monitor waiting and late-arriving data |
| State size/spill/checkpoint duration | Ensure resource limits and recoverability |
| Output revision/retraction count | Track enrichment adjustments |

These metrics help distinguish **data errors**, **execution failures**, **contract changes**, and **synchronization lag between sources**.

## 12. Correctness Testing and Invariants

### 12.1. Invariants of Append

Using `UNION ALL`/all-row concatenation on two sets of 2 records each:

\[
N_{\text{appended}}=N_A+N_B=2+2=4.
\]

With valid VND data and **no other filtering/dedup/conversion**:

\[
\operatorname{sum}(A \mathbin{+\!\!+} B)
=\operatorname{sum}(A)+\operatorname{sum}(B)
=300000+130000=430000.
\]

If you choose `UNION DISTINCT` or dedup by business key, row counts and totals can decrease; you must then explain **why a record was dropped and under which contract**.

### 12.2. Invariants of a Valid Many-to-One Left Join

If each `customerId` in the dimension has **at most one matching record**, and fact data is preserved:

- `LEFT JOIN` row count equals fact row count: **4**.
- Each `orderId` appears exactly once in the output.
- Total `amountVnd` across order rows is unchanged: **430000 VND**.
- Match count = **3**, unmatched count = **1**.
- Inner join count = **3**, matched total = **380000 VND**.

These invariants **do not hold in the same form** when the many-to-one dimension constraint is violated, facts contain duplicates, or the join is intentionally one-to-many. In such cases, rewrite KPIs to match the **actual grain** rather than forcing results through a `DISTINCT` operation.

### 12.3. Test Matrix

| Scenario | Expected outcome | Bug to catch |
| --- | --- | --- |
| 2 order sets, 2 rows each | Append 4 rows, total 430000 | Dropping a set or misreading schema |
| Two sources with same column names in swapped positions | Normalize before `UNION ALL` | Swapping order/customer while passing type check |
| A record reappears in set B | Kept by `UNION ALL`; deduped per contract in separate step | Mistaking `UNION` for business dedup |
| O103/A99 has no customer | LEFT keeps O103, `segment=null` | Using INNER and dropping O103 |
| INNER on example dataset | 3 rows, total 380000 | Reporting total of all orders as 380000 |
| A02 duplicated across two dimension rows | Detect conflict or intentional join; do not inflate KPIs | Total inflated to 630000 |
| Join missing `tenantId` when IDs repeat across tenants | Never cross-join tenants | Assigning wrong segment |
| Dimension has two overlapping effective versions | Conflict or contract-defined handling | One order matching two segments |
| Order timestamps with different offsets representing same instant | Temporal join picks same version | Incorrect string time comparison |
| Dimension updates after publication | Correction/replay per contract | Using new record to silently alter history |
| Two join sides arrive out of order | Result follows wait/late-event policy | Dropping valid facts because dimension arrived late |
| Restart after sink write | Do not write duplicate confirmed outputs | Duplicate appends |
| Join with one-to-many items table | Do not miscount order totals | Adding order amount once per item |
| Dataset larger than heap | Bounded state, spill/partition, skew control | `toList()` causing OOM |

### 12.4. Sample Dataset Verification

~~~text
Orders Nov 28: 2 rows, total 300000
Orders Nov 29: 2 rows, total 130000
Append:        4 rows, total 430000

Customers has: A01, A02, A03
LEFT JOIN:
  O100 -> VIP
  O101 -> REGULAR
  O102 -> VIP
  O103 -> null (unmatched)
  Count=4, Sum=430000

INNER JOIN:
  O100 -> VIP
  O101 -> REGULAR
  O102 -> VIP
  Count=3, Sum=380000

LEFT JOIN if A02 is duplicated in dimension:
  O101 is multiplied by an extra row
  Count=5, Sum=630000 (wrong if KPI is still at order grain)
~~~

**Note:** 630000 is the sum of rows after a cardinality-violating join, not the actual total of the orders. This is a signal to investigate reference data and join conditions.

## 13. Practice Exercises

**Exercise 1 — Append or join?** You have October and November transaction files with the same schema. You want one transaction set covering both months without adding new attributes. Which operation do you choose?

**Answer hint:** Append/`UNION ALL` after verifying schema and scope; define duplicate-handling rules if the two sources have overlapping history. No ID-based join is needed.

**Exercise 2 — Enrichment.** You want to add `customerSegment` to each order using `customerId` and retain all orders even when no customer is found. Which join do you use?

**Answer:** `LEFT JOIN` from orders to the customer table or an equivalent lookup. You must verify the dimension has at most one valid record per key/point-in-time.

**Exercise 3 — Two sources have duplicate `orderId` with different amounts.** Does `UNION` resolve the revision?

**Answer:** No. Because the values differ, both rows may persist. You need to define the business key/revision, authoritative source, snapshot/delta semantics, and version-selection policy.

**Exercise 4 — Multiplicative join.** A 200000 VND order matches two customer rows sharing the same ID. What is `SUM(amountVnd)` after the join, and is it correct?

**Answer:** It can become 400000 VND for that single order alone; this is **join row multiplication** and is wrong for an order-value KPI. You must enforce dimension uniqueness/versioning before aggregating.

**Exercise 5 — Filtering after left join.** Why does `WHERE c.segment='VIP'` cause orders whose customer does not exist to vanish?

**Answer:** `c.segment` is null on unmatched rows; the WHERE condition evaluates to non-true, so those rows are filtered out. To keep all orders while matching only the VIP segment, place the condition in ON or handle matched/unmatched states explicitly.

**Exercise 6 — Temporal join.** Customer A01 was REGULAR before Nov 01 and VIP afterward. Which group should an October order receive when reporting "segment at time of placement"?

**Answer:** REGULAR, per the version effective when the order was placed. Joining only by ID against the current snapshot would falsely assign VIP retroactively.

**Exercise 7 — Streaming join.** `OrderCreated` arrives minutes before `CustomerUpdated` or `PaymentCaptured`. What needs to be designed?

**Hint:** Join keys, wait-state bounds, event time, watermark/allowed lateness, dimension snapshot/versioning, checkpoints, unmatched handling, and an idempotent sink on replay.

**Exercise 8 — Large data.** A fact table has 500 million rows and a dimension table has 20,000 rows. Must the entire fact table be loaded into RAM to join?

**Answer:** No. You can load the **validated small dimension** into a map and stream the fact table record-by-record, or use the engine's hash/broadcast join. You still must measure actual sizes and control buffers/parallelism.

---

**Takeaway:** **Record-set concatenation** combines rows from multiple sources into one stream/set with a compatible schema; **keyed joins** link records based on business relationships to add attributes or combine facts. `UNION ALL` and `Stream.concat` do not replace `JOIN`; `JOIN` does not automatically guarantee cardinality or preserve sums. In DATA_PROCESSING, results are trustworthy only when **grain, keys, join type, data version, effective time, unmatched policy, memory/state, and replay/reconciliation capabilities** are explicitly established.
