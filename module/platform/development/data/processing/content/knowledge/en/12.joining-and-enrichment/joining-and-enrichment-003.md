# Joining by Single Key or Composite Key

## 1. Why Choosing the Right Key Matters More Than JOIN Syntax

In **DATA_PROCESSING**, after reading, normalizing, and filtering data, pipelines commonly **join** transactional data with another source for **enrichment**, before grouping and aggregating. Java Collections, the Stream API, SQL, and batch/streaming/distributed engines all support joins; however, a query that executes without error does not guarantee business-correct output.

For example, an orders table stores only the customer ID, while a customers table stores membership tier. To calculate order value by tier, the pipeline must look up each order's customer tier. In a multi-tenant system, ID `C01` can exist simultaneously in tenant A and tenant B. Joining solely on `customerId` will assign the wrong tier or **multiply row counts**, corrupting revenue metrics.

The critical questions are not "how do I write a JOIN?" but:

1. **What does each row represent?** An order, a delivery, an event, or a historical version?
2. **Which fields jointly identify one object across both sources?** Is a single key sufficiently unique, or is a combination of multiple fields needed?
3. **How many rows may each key match?** One-to-one, many-to-one, one-to-many, or many-to-many?
4. **Which data unit must be preserved if no match exists?** Drop from output, retain as "unenriched", or route to an error branch?
5. **Does reference data change over time?** If so, version rules or effective-time intervals are needed rather than simply taking the "latest" record.

A **join contract** must establish these conditions before data enters aggregation.

## 2. Single Keys and Composite Keys

### 2.1. Single-column key

A single key consists of **one attribute**, such as `countryCode`, `eventId`, or `productSku`, and is used when that single value suffices to pinpoint the exact entity within the agreed scope.

For example, suppose a product catalog has **each `sku` globally unique across the entire system**:

~~~text
order_item.sku = product.sku
~~~

If `sku` truly carries that uniqueness scope, joining by a single key suffices. But if the same SKU can be reused across stores or suppliers, this condition no longer holds.

### 2.2. Composite key

A composite key combines **multiple attributes**, for instance:

\[
K_{\text{customer}}=(tenantId,\ customerId)
\]

Two records share the same key when **each corresponding component is equal** under the defined comparison rules:

\[
K(a)=K(b)\iff
a.tenantId=b.tenantId \land
a.customerId=b.customerId
\]

For example, `(A, C01)` and `(B, C01)` are **two distinct customers**, despite having the same `customerId`. A composite key must be complete: comparing only `tenantId` mixes all customers within a tenant; comparing only `customerId` mixes customers across tenants.

Other common composite keys:

| Problem | Candidate key | Why multiple components are needed? |
| --- | --- | --- |
| Customers in a multi-tenant system | `(tenantId, customerId)` | Customer ID is only unique within each tenant |
| Order line details | `(tenantId, orderId, lineNo)` | Each order has multiple product lines |
| Device readings over time | `(deviceId, eventTime, sequence)` | One device emits multiple readings, even at the same timestamp |
| Exchange rates by currency and date | `(currencyCode, businessDate)` | One currency has multiple rates across dates |
| Product attributes by market | `(marketId, productSku)` | SKU may be reused or have different meaning across markets |

These are **suggested keys**, not automatic proofs of uniqueness. Always verify against the source system contract. For example, `eventTime` may lack sufficient precision as a key if multiple events share a timestamp.

### 2.3. Do Not Build Composite Keys via Unruled String Concatenation

The approach below easily causes collisions:

~~~java
String key = tenantId + customerId;
~~~

For example, `("AB", "C")` and `("A", "BC")` both become `"ABC"`. Adding a delimiter is still unsafe if values can contain that delimiter:

~~~text
("A|B", "C")  -> "A|B|C"
("A", "B|C")  -> "A|B|C"
~~~

Use a tuple/record, or an explicit length-encoding/escaping scheme by convention. In Java 17, `record CustomerKey(String tenantId, String customerId)` provides `equals()` and `hashCode()` based on **each individual component**, suitable as a `HashMap` key. Ensure components are **immutable and already normalized**.

## 3. Determine Match Multiplicity (Cardinality) Before Joining

Let `L` be the left row set (*fact* or transactions), and `R` be the right row set (*dimension* or catalog). For each row `l`, let `m(l)` be the number of R rows matching its key.

- For **INNER JOIN**, the result row count is the sum of `m(l)` over all left rows.
- For **LEFT JOIN**, each left row produces `max(1, m(l))` result rows.
- If every right-side key is **unique**, `m(l)` can only be 0 or 1. Thus LEFT JOIN keeps **exactly one row per left row**.
- If the right side has multiple rows sharing a key, a fact row can be **multiplied**. Output data can exceed input data even when all syntax is valid.

| Relationship between sources | Example | Safety condition |
| --- | --- | --- |
| One-to-one (1:1) | One order joined with a finalized payment record | Both sides enforce matching uniqueness constraints |
| Many-to-one (N:1) | Many orders joined with one customer | Customer side must be unique by join key |
| One-to-many (1:N) | One order joined with multiple product lines | Output shifts to **line-item grain**, or must pre-aggregate |
| Many-to-many (N:M) | Many events joined with multiple catalog versions | Must account for all combinations or redesign to prevent duplication |

In order-enrichment flows, the commonly desired relationship is **many orders → one customer row**. If the customer table is not unique, the pipeline must **raise an error, select a valid version per agreed rules, or restructure the source**, never arbitrarily pick the first element.

### 3.1. A "Duplicate" Reference Row Cannot Simply Be Ignored

Suppose the customer table has two rows with key `(A, C01)` but differing tiers: `GOLD` and `SILVER`. Picking one randomly makes results depend on read order. Even if two rows are identical, silently keeping one can mask upstream bugs; explicitly define whether **identical copy deduplication** is allowed or if all duplicate keys must be rejected.

For multi-versioned sources, **uniqueness must be evaluated within the effective data slice**, not necessarily across the entire historical table. This topic is detailed in the temporal-joining section.

## 4. Running Example: Same `customerId` Across Two Tenants

Suppose there are **four normalized orders**. An `orderId` is unique only **within a tenant**, so the order key is also `(tenantId, orderId)`.

**Orders table (fact):**

| tenantId | orderId | customerId | amountDong |
| --- | --- | --- | ---: |
| A | DH01 | C01 | 100000 |
| A | DH02 | C02 | 200000 |
| B | DH01 | C01 | 300000 |
| B | DH03 | C03 | 400000 |

**Customers table (dimension):**

| tenantId | customerId | tier |
| --- | --- | --- |
| A | C01 | GOLD |
| A | C02 | SILVER |
| B | C01 | STANDARD |

Goal: **keep every order**, attach customer tier where found, and flag orders lacking a matching customer for reconciliation.

### 4.1. Wrong: Joining Only on `customerId`

Using condition `orders.customerId = customers.customerId`:

- Order `A/DH01` with `C01` matches **two** customers: `A/C01` and `B/C01`.
- Order `B/DH01` also matches **both** of those customers.
- Order `A/DH02` matches one customer.
- Order `B/DH03` matches none, yet LEFT JOIN retains one row with null customer attributes.

Total rows after the **wrong LEFT JOIN** is `2 + 1 + 2 + 1 = 6`, instead of four orders. Summing `amountDong` across all six rows yields **1400000 VND**, whereas total input was only **1000000 VND**. Furthermore, both `C01` orders get assigned tiers from another tenant, violating both **identity and data isolation**.

### 4.2. Right: Joining on `(tenantId, customerId)`

The right condition is:

\[
o.tenantId=c.tenantId \land o.customerId=c.customerId
\]

**Composite-key LEFT JOIN** result:

| Order | Customer key | tier | matched | amountDong |
| --- | --- | --- | --- | ---: |
| A/DH01 | (A, C01) | GOLD | true | 100000 |
| A/DH02 | (A, C02) | SILVER | true | 200000 |
| B/DH01 | (B, C01) | STANDARD | true | 300000 |
| B/DH03 | (B, C03) | null | false | 400000 |

The output has **4 rows**, **3 matched rows**, **1 unmatched row**, and preserves the total of **1000000 VND**.

Note that `tier = null` on the unmatched row represents an **incomplete enrichment state**, not that the customer actually has a null tier. If customer tier **can validly be null**, add a `matched` flag or `joinStatus` to distinguish "matched a customer with null tier" from "customer not found".

### 4.3. Distinguishing JOIN Types

| Type | On this example | Appropriate when |
| --- | --- | --- |
| **INNER JOIN** | Returns 3 matched orders, drops `B/DH03` | Only interested in orders with referenced customers |
| **LEFT JOIN** | Keeps all 4 orders; unmatched row carries missing-dimension flag | Enriching while measuring fact completeness |
| **SEMI JOIN** | Keeps only the 3 orders whose customer key exists, without bringing dimension columns | Checking existence conditions |
| **ANTI JOIN** | Returns only `B/DH03` | Auditing keys missing from the dimension |
| **FULL OUTER JOIN** | Retains keys present only in facts or only in dimension | Reconciling two datasets from both sides |

Never use INNER JOIN when the goal is "keep all orders and attach tier", as it **silently changes the denominator** when computing valid order ratios or total revenue.

## 5. Illustrative SQL Syntax and Condition Placement

With normalized data and the schema used in the example, join using the proper composite key:

~~~sql
SELECT
    o.tenant_id,
    o.order_id,
    o.customer_id,
    o.amount_dong,
    c.tier,
    CASE WHEN c.customer_id IS NULL THEN FALSE ELSE TRUE END AS matched
FROM orders AS o
LEFT JOIN customers AS c
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id;
~~~

The example assumes `customers.customer_id` is **NOT NULL** and `(tenant_id, customer_id)` is unique. If the referenced column allows null, use a non-null identifier column or another match-check mechanism to derive the `matched` flag.

### 5.1. Do Not Accidentally Turn a LEFT JOIN into an INNER JOIN

Wrong when aiming to keep all orders:

~~~sql
SELECT o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
~~~

`WHERE c.tier = 'GOLD'` eliminates **unmatched** rows (because the predicate evaluates to UNKNOWN/not TRUE on null) as well as matched rows with tiers other than GOLD. This query fits if the goal is "select only orders with GOLD customers"; it does **not** fit if the goal is "keep all orders and look up GOLD info only".

To keep all orders and enrich only GOLD customers when present:

~~~sql
SELECT o.tenant_id, o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
 AND c.tier = 'GOLD';
~~~

These two queries carry **two different meanings**. A null tier in the second example can mean "no GOLD customer", even if a SILVER/STANDARD customer exists; therefore, the output status must be named according to the **actual condition tested**.

### 5.2. Nulls in Join Keys

In standard SQL, `NULL = NULL` does not return TRUE, so two null keys **do not auto-match** on `=`. Some databases offer null-safe equality operators, which make sense only if **null carries the meaning of a corresponding key** per contract.

In Java, a `record` key can hold null fields and `Objects.equals` on the record treats two nulls as equal. This **differs** from SQL `=` behavior on NULL. For mandatory customer keys, **reject or quarantine** missing/null fields rather than treating two null keys as the same customer.

Another error-prone shortcut is `COALESCE(customer_id, 'UNKNOWN')` on both sides: all records missing an ID get falsely joined onto a single `UNKNOWN` customer. Use sentinel values only when domain ranges, collision freedom, and substitution semantics are strictly specified.

## 6. Java 17: Lookup Using a Structured Composite Key

When dimension data fits in memory for indexing, build a `Map<CustomerKey, Customer>` and look up once per order. A Java `record` keeps each key component separate, avoiding string-concatenation collisions.

Contract for the example: inputs are normalized; each customer has **one** row for `(tenantId, customerId)`; each order has one row for `(tenantId, orderId)`; amount is non-negative; when no customer is found, retain the fact with `matched=false`, **never inventing a fake tier**.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class CompositeKeyJoin {
    private CompositeKeyJoin() {}

    public record CustomerKey(String tenantId, String customerId) {}
    public record OrderKey(String tenantId, String orderId) {}

    public record Order(
            String tenantId, String orderId,
            String customerId, long amountDong) {}

    public record Customer(
            String tenantId, String customerId, String tier) {}

    public record EnrichedOrder(
            String tenantId, String orderId, String customerId,
            long amountDong, String tier, boolean matched) {}

    private static void requireId(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
    }

    public static List<EnrichedOrder> leftJoin(
            List<Order> orders, List<Customer> customers) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(customers, "customers");

        Map<CustomerKey, Customer> index = new HashMap<>();
        for (Customer c : customers) {
            Objects.requireNonNull(c, "customer");
            requireId(c.tenantId(), "customer tenantId");
            requireId(c.customerId(), "customer customerId");
            requireId(c.tier(), "customer tier");
            CustomerKey key =
                    new CustomerKey(c.tenantId(), c.customerId());

            if (index.putIfAbsent(key, c) != null) {
                throw new IllegalArgumentException(
                        "Duplicate dimension key: " + key);
            }
        }

        Set<OrderKey> seenOrders = new HashSet<>();
        List<EnrichedOrder> result = new ArrayList<>();
        for (Order o : orders) {
            Objects.requireNonNull(o, "order");
            requireId(o.tenantId(), "order tenantId");
            requireId(o.orderId(), "order orderId");
            requireId(o.customerId(), "order customerId");
            if (o.amountDong() < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            OrderKey orderKey = new OrderKey(
                    o.tenantId(), o.orderId());
            if (!seenOrders.add(orderKey)) {
                throw new IllegalArgumentException(
                        "Duplicate order key: " + orderKey);
            }

            Customer customer = index.get(
                    new CustomerKey(o.tenantId(), o.customerId()));
            result.add(new EnrichedOrder(
                    o.tenantId(), o.orderId(), o.customerId(),
                    o.amountDong(),
                    customer == null ? null : customer.tier(),
                    customer != null));
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", "DH01", "C01", 100000),
                new Order("A", "DH02", "C02", 200000),
                new Order("B", "DH01", "C01", 300000),
                new Order("B", "DH03", "C03", 400000));

        List<Customer> customers = List.of(
                new Customer("A", "C01", "GOLD"),
                new Customer("A", "C02", "SILVER"),
                new Customer("B", "C01", "STANDARD"));

        List<EnrichedOrder> enriched =
                leftJoin(orders, customers);
        enriched.forEach(e -> System.out.println(
                e.tenantId() + "/" + e.orderId()
                + " -> " + e.tier()
                + ", matched=" + e.matched()));

        Map<Boolean, Long> counts = enriched.stream()
                .collect(Collectors.groupingBy(
                        EnrichedOrder::matched,
                        Collectors.counting()));

        long sourceTotal = orders.stream()
                .mapToLong(Order::amountDong).sum();
        long outputTotal = enriched.stream()
                .mapToLong(EnrichedOrder::amountDong).sum();

        System.out.println(counts);                // {false=1, true=3}
        System.out.println(sourceTotal);           // 1000000
        System.out.println(outputTotal);           // 1000000
    }
}
~~~

In the example above, `CustomerKey("A", "C01")` differs from `CustomerKey("B", "C01")`. No filter drops missing-dimension rows: `B/DH03` is still emitted with `matched=false`. `List.copyOf` returns an unmodifiable list; the records used are immutable at the level of their declared fields.

**Limitations of the illustration:** it does not auto-normalize IDs, read from a database, verify tenant authorization, or resolve multi-versioned dimension tables. It assumes the customer list is small enough to build an in-memory `HashMap`; large datasets need an appropriate join solution. `long` can also overflow when summing amounts in practice; the example only uses small controlled numbers. Production systems should use `Math.addExact`, `BigInteger`, or an agreed financial data type.

### 6.1. How Does Error Manifest If Only a Single Key Is Used?

Dangerous snippet:

~~~java
Map<String, List<Customer>> wrongIndex = customers.stream()
        .collect(Collectors.groupingBy(Customer::customerId));
// wrongIndex.get("C01") contains both customers A/C01 and B/C01.
~~~

Picking the first element of list `C01` risks **assigning the wrong tier**; iterating over the whole list to join will **multiply fact rows**. To avoid this, do not just patch the lookup code—define the exact entity key directly in the contract.

### 6.2. Joining in the Stream API Is Not Just Filtering

A `stream.filter(...)` can test whether a customer exists, but cannot bring `tier` attributes onto the record. To enrich, you must **look up** and **map** to a new record as shown. `Collectors.toMap` can build an index with a merge function throwing on duplicate dimension keys, while avoiding `(a,b) -> a` when one-key-one-customer is mandatory, as that silently hides anomalous data.

## 7. Composite Keys with Effective Time: When a Single Row Lookup Is Not Enough

A customer table may store **membership tier history**: customer `(A,C01)` was SILVER before a cutoff and GOLD from that cutoff onward. In that case, `(tenantId, customerId)` is **not unique across the entire history table**, yet may be unique **at any single effective point in time**.

Suppose:

| tenantId | customerId | tier | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- | --- |
| A | C01 | SILVER | 01/11/2026 00:00 | 20/11/2026 00:00 |
| A | C01 | GOLD | 20/11/2026 00:00 | None |

For the requirement "attach customer tier **at order placement time**", an order at 19/11/2026 must receive **SILVER**, and an order at 21/11/2026 must receive **GOLD**. Joining solely on `(A,C01)` matches both rows and creates duplicates; picking the "latest" tier wrongly assigns GOLD to the 19/11 order.

Use a **temporal join** with a half-open effective interval:

\[
validFrom \le orderTime < validTo
\]

If null `validTo` means open-ended validity, SQL can be written as:

~~~sql
SELECT o.tenant_id, o.order_id, o.order_time, c.tier
FROM orders o
LEFT JOIN customer_tier_history c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
 AND o.order_time >= c.valid_from
 AND (c.valid_to IS NULL OR o.order_time < c.valid_to);
~~~

Mandatory condition: effective intervals for the **same customer key** must not overlap at any point in time if the contract requires a single tier. Two intervals covering `orderTime` will duplicate the order. If there is a gap in history, LEFT JOIN retains the order in a state where no tier was found at that time.

A **standard composite key** identifies the entity; an **effective-time condition** selects the appropriate reference version. You can view this as a multi-condition join contract, but never blindly cram time into an equality key when the problem calls for interval matching.

If results must reflect "customer tier at report generation time" instead of order placement time, the `asOf` timestamp must be stored with the report version. The two semantics—"as-at event time" and "as-of reporting time"—can yield different outputs with neither being wrong if their respective contracts differ.

## 8. Designing JOINs in a DATA_PROCESSING Pipeline

A suggested processing flow:

~~~mermaid
flowchart TD
    A["Facts and dimensions from sources"] --> B["Parse / validate schema and keys"]
    B --> C["Normalize codes, units, timestamps"]
    C --> D["Check key uniqueness or effective version"]
    D --> E{"Join preconditions met?"}
    E -- "No" --> F["Quarantine / alert / reconcile"]
    E -- "Yes" --> G["JOIN single/composite key + time if needed"]
    G --> H["Classify matched / unmatched / conflicted"]
    H --> I["Check row counts and denominators"]
    I --> J["GroupBy / aggregate / publish"]
~~~

This ordering catches errors **before** aggregation, where discrepancies could otherwise be masked by a single final number.

### 8.1. Normalize Keys on Both Sources Without Merging Distinct Entities

If fact has `tenantId = "A"` and dimension has `tenantId = " A "`, whitespace normalization may be required before comparing keys. However, converting `customerId = "c01"` to `"C01"` is valid only if the source defines IDs as **case-insensitive**. Do not try to "improve match rate" by stripping accents, removing hyphens, or trimming leading zeros without confirmation.

Join fields must agree on **type, units, and representation rules**. String `customerId` `"0012"` may differ from number 12; casting to an integer drops meaningful leading zeros. When joining by date, finalize timezone and business-date definitions. When joining by exchange rate or product price, finalize currency units and effective times.

### 8.2. Protecting Grain Before and After JOIN

For an expected **N:1** LEFT JOIN:

- Every valid fact row must appear **exactly once** in the output.
- Total post-join row count equals valid fact row count.
- The fact key remains unique, e.g., `(tenantId, orderId)`.
- Fact measure fields like `amountDong` remain unchanged when only adding dimension attributes.
- Post-join fact sum equals pre-join fact sum, given the same set and no overflow.

For an INNER JOIN, row counts can shrink due to missing dimensions. Pre/post row counts must reconcile against `matchedCount`; do not treat dropped rows as "unnecessary" if KPIs still include them in the denominator.

For an intentional 1:N join, those invariants must be **adapted to the grain**. For instance, an order joining three line items produces three rows; to obtain post-join order amount totals, you may need to aggregate line items back to order level first, or compute measures at the line-item grain rather than re-summing the order amount on every row.

## 9. Batch, Streaming, and Distributed: Same Key, Different Operational Conditions

### 9.1. Batch: Source Snapshots and Reproducibility

In batch, facts and dimensions should be pinned to **matching, appropriate data versions**. Re-running an old weekly report against the "latest" customer table means a customer who changed tier could alter historical reports even though facts did not change.

Record `sourceSnapshot`, `dimensionVersion` or temporal join rule, `joinRuleVersion`, key-normalization version, and time parameters. A backfill using a different dimension version may be valid, but must be treated as an **intentional recalculation**, not a retry expecting identical output.

Check uniqueness constraints on the dimension side before joining. If dimensions are missing, specify clearly whether to hold facts pending backfill or quarantine them. Never overwrite published outputs without versioning or a safe commit mechanism.

### 9.2. Streaming: Two-Sided State and Late Arrivals

In streaming, facts and dimensions can arrive at **different times**. For instance, order event `B/DH03` arrives before customer-creation event `B/C03`. A lookup at order arrival time sees **no match**, even though the dimension arrives minutes later.

Every approach requires an explicit contract:

- **Stream–table lookup:** uses the current dimension snapshot; accepts point-in-lookup results or retains state to adjust when the dimension updates.
- **Stream–stream join:** stores state for both sides by key, joins when conditions are met, and resolves **time windows** if required by business logic. Wait intervals/TTLs must accommodate committed lateness bounds.
- **Temporal/as-of join:** joins events with dimensions effective at event time or a defined cutoff; requires corresponding dimension history, not just the latest value.
- **Replay:** when the same event arrives twice, event keys and sink state must prevent unintended duplicate enrichment and writes.

**Watermarks** track event-time progress and late-event acceptance policies; they **do not validate join key uniqueness** and do not replace state storage. If a dimension arrives past the watermark or TTL, the pipeline must define a policy: ignore, reprocess, emit corrections, or route to an investigation queue.

When an order initially tagged SILVER updates to GOLD per reporting rules, downstream aggregations by tier must **retract the contribution from SILVER** and add it to GOLD, rather than merely adding a new GOLD row.

### 9.3. Distributed Processing: Partitioning, Shuffling, and Data Skew

With composite-key joins, workers must **uniformly normalize and hash the full composite key**. If facts are partitioned only by `customerId` while dimensions are partitioned by `(tenantId, customerId)`, a co-partitioned join may fail to route matching records to the same task. The engine may need to **shuffle** by the shared key or broadcast a sufficiently small dimension.

Common options:

| Strategy | Description | Aspects to evaluate |
| --- | --- | --- |
| Hash join/shuffle join | Partition both sides by the same key | Network cost, memory, key distribution skew |
| Broadcast join | Send small dimension to workers processing facts | Dimension size and version consistency |
| Sort-merge join | Both sides partitioned/sorted by key, then merged | Comparison rules and sort/shuffle overhead |
| Lookup join | Query dimension in an external data store | Latency, load limits, snapshots, and timeouts |

If one key appears excessively (**data skew**), the worker owning that key can overload. Adjusting partitioning or adding salt can balance load, but **must not** alter join key semantics or drop matching pairs. Salting requires corresponding handling on **both sides**, especially for N:1 joins.

**Backpressure** and lookup errors must not be turned into "customer not found". Timeouts or connection errors are **technical failures**, distinct from a successful lookup finding no key. Distinguish at least `MATCHED`, `NOT_FOUND`, `INVALID_KEY`, and `LOOKUP_ERROR` for proper retries and reporting.

## 10. Testing Single-Key and Composite-Key JOINs

### 10.1. Test Matrix

| Scenario | PASS condition |
| --- | --- |
| Globally unique single key | Single-field join identifies the exact entity |
| Duplicate ID across two tenants | Never cross-joins across tenants |
| Composite keys differ in one component | Never treated as the same key |
| Two concatenated strings yield same text | Record/tuple prevents collision |
| Dimension lacks customer | LEFT JOIN retains fact and reports `NOT_FOUND` |
| Dimension duplicates same key | Raises error or resolves version per contract |
| Fact duplicated by retry | Deduped by source unit before computing KPIs |
| Unexpected one-to-many | Detects row inflation and changed totals |
| Null/missing key component | Never falsely matched into an "unknown" key |
| Wrong type or unnormalized ID | Validation/normalization per rule version |
| Dimension has valid null tier | `matched` flag still distinguishes from not found |
| INNER vs LEFT | Matched and unmatched counts match contract |
| Dimension predicate in ON vs WHERE | Does not accidentally drop facts meant to be kept |
| Historical dimension has non-overlapping intervals | Each fact has at most one effective version |
| Late-arriving dimension event | Wait/correction/TTL behavior matches policy |
| Repartitioning or changing worker count | Identical enriched record set and metrics |
| Retry after writing output | Does not double orders or total amounts |

### 10.2. Invariants to Measure in Operations

For an N:1 LEFT JOIN contract:

\[
N_{\text{output}}=N_{\text{facts}}
\]

\[
N_{\text{matched}}+N_{\text{unmatched}}=N_{\text{facts}}
\]

If only adding attributes from the dimension without filtering or altering amounts:

\[
\sum amount_{\text{output}}=\sum amount_{\text{facts}}
\]

On the illustrative dataset:

~~~text
facts=4, dimensions=3
matched=3, unmatched=1
outputRows=4
factAmountSum=1000000
outputAmountSum=1000000
~~~

These invariants hold only for the **defined grain, data scope, and join type**. If a pipeline intentionally shifts from order grain to line-item grain, do not mechanically apply `N_output = N_facts`; substitute conditions matching the expected cardinality.

Beyond aggregate totals, compare **individual fact keys** post-join. Two runs can yield the same monetary total while one order was doubled and another dropped. Key-level reconciliation catches such discrepancies.

### 10.3. Java Test Example

~~~java
// Place inside a test method with the orders/customers lists
// from the example in Section 6.
var output = CompositeKeyJoin.leftJoin(orders, customers);

if (output.size() != orders.size()) {
    throw new AssertionError("LEFT JOIN changed fact row count");
}
long matched = output.stream()
        .filter(CompositeKeyJoin.EnrichedOrder::matched)
        .count();
if (matched != 3L) {
    throw new AssertionError("Wrong matched count");
}
var tenantB = output.stream()
        .filter(e -> e.tenantId().equals("B")
                && e.orderId().equals("DH01"))
        .findFirst().orElseThrow();
if (!"STANDARD".equals(tenantB.tier())) {
    throw new AssertionError("Cross-tenant join detected");
}
var missing = output.stream()
        .filter(e -> e.orderId().equals("DH03"))
        .findFirst().orElseThrow();
if (missing.matched()) {
    throw new AssertionError("Missing dimension was not detected");
}
~~~

In real projects, use JUnit or an equivalent framework and add cases for duplicate dimension keys, null fields, late data, overlapping temporal intervals, retries, and partition changes. The illustrative code does not replace domain reviews or integration tests against real databases/engines.

## 11. Self-Check Practice

Suppose a sales system has facts:

~~~text
tenant=A, product=P01, amount=100
tenant=B, product=P01, amount=200
tenant=A, product=P02, amount=300
~~~

Dimension:

~~~text
tenant=A, product=P01, category=BOOK
tenant=B, product=P01, category=TOY
tenant=A, product=P02, category=OFFICE
~~~

**Question 1.** Is joining solely by `product` sufficient? — **No**, because `P01` has different meanings between tenant A and B; each P01 fact row will match two dimension rows, both assigning the wrong category and multiplying rows.

**Question 2.** What is the right key? — `(tenant, product)` after normalizing types and values according to the source contract.

**Question 3.** If the dimension lacks `(A,P02)` and the goal is to keep all facts for reporting, which join should be used? — **LEFT JOIN**, along with a `NOT_FOUND` status to distinguish unenriched orders from matched ones.

**Question 4.** If the dimension has two versions of `(A,P01)`, how do you choose? — You need a timestamp and an authoritative version rule, e.g., interval `validFrom <= eventTime < validTo`; verify that no two versions are effective simultaneously.

**Question 5.** If an expected N:1 LEFT JOIN increases row count from 3 to 5, what should be checked? — Check for **duplicate dimension keys**, missing composite key components, un-filtered historical joins, and possible fact duplicates. Do not proceed to sum values until the root cause is resolved.

**Question 6.** In distributed processing, if both sides use the same data and keys but different partition counts, may the business result change? — **No**, provided the pipeline executes the join accurately, completely, and handles retries consistently. Shuffling or broadcasting may be required, but partitioning must not alter match relationships.

When designing a **joining and enrichment** step, document the **grain of each source, single vs. composite keys, uniqueness scope, match multiplicity, unmatched handling, versioning rules, and time conditions**. Only once these conditions are verified can joins in Java Streams, SQL, batch, streaming, or distributed engines enrich data without duplicating records, leaking tenant contexts, or corrupting aggregated results.
