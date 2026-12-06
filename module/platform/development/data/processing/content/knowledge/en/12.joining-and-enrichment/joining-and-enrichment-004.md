# One-to-One, One-to-Many, and Many-to-Many Relationships When Joining

> **Joining and Enrichment · DATA_PROCESSING** — Joining (*join*) enriches information from multiple sources in a **normalization → filtering → transformation → grouping → aggregation** pipeline. However, a join not only decides **which fields appear** but can also change **the number of rows and the meaning of a single row**. To obtain accurate results in Java Collections, the Stream API, SQL, batch, streaming, or distributed systems, you must determine whether the key relationship is **one-to-one (1:1)**, **one-to-many (1:N)**, **many-to-one (N:1)**, or **many-to-many (N:M)** before summing amounts, counting orders, or publishing reports.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **record grain**, **primary keys**, **foreign keys**, **business keys**, and **cardinality** in a join.
2. Predict inner-join and left-join row counts across **1:1**, **1:N**, and **N:M** data, including when keys are missing or reference keys are duplicated.
3. Detect and prevent **revenue multiplication**, **double counting**, **dropped records after inner joins**, and **cross-multiplication of two child sets**.
4. Design one-to-many representations using Java `Map<K,List<V>>` and many-to-many relationships through a **bridge/junction table** with explicit keys.
5. Write Java 17 examples using Collections, the Stream API, `flatMap`, `groupingBy`, `toMap`, and `BigDecimal` to join and verify results.
6. Explain the differences between joining batch snapshots and joining event streams with state, event time, windows, watermarks, replay, and backpressure.

## 2. What Is a Join, and What Determines "Row Count"?

A join combines records from two sets based on a **matching condition**. For example, `orders.customerId = customers.customerId` attaches the customer's region to each order.

- **Left side:** orders dataset, one row represents one **order**.
- **Right side:** customers dataset, one row represents one **customer**.
- **Join key:** `customerId` present on both sides.
- **Enrichment attribute:** `region` taken from the customer record.
- **Output unit:** if each customer has a single unique row, each matched order yields one enriched order.

A `join` condition only states that records **have equal keys**; it does not guarantee a key appears only once in each dataset. If two customer rows share the same `customerId`, one order can turn into two post-join rows.

### 2.1. Cardinality Is Independent of Join Type

There are two independent classifications:

| Question | Cases | What does it govern? |
|---|---|---|
| **Cardinality** | 1:1, 1:N, N:1, N:M | How many records share a key on each side? |
| **Join type** | inner, left outer, right outer, full outer (engine-dependent) | How are **unmatched** records kept or dropped? |

For example, a **left join** on a **1:N** relationship can still turn one order into three rows, whereas an **inner join** on a **1:1** relationship can drop orders that lack a counterpart. These two dimensions do not replace one another.

### 2.2. Row-Count Formula Per Key

Let `a(k)` be the number of left rows with key `k` and `b(k)` be the number of right rows with the same key. For a standard **equality inner join**, the number of result pairs for that key is:

\[
\operatorname{joinRows}(k)=a(k)\times b(k).
\]

Example:

| Key | Left rows `a(k)` | Right rows `b(k)` | Inner join rows |
|---|---:|---:|---:|
| C01 | 2 | 1 | 2 |
| C02 | 1 | 1 | 1 |
| C03 | 1 | 0 | 0 |
| C04 | 2 | 3 | 6 |

The total inner-join row count is the sum of products across all matching keys. With a **left outer join**, each **unmatched** left row keeps one output row with `NULL` right columns; if it matches multiple rows, it still expands into multiple rows.

The formula above assumes an equality join with well-defined matching semantics. SQL `NULL = NULL` does not match under standard `=`; normalization, key comparison, collation, and time rules can alter the matched pair set.

## 3. One-to-One Relationship (1:1)

Two tables have a **1:1** relationship when each record on side A relates to **at most one** record on side B, and vice versa. Simple contract example:

- Table `orders`: each `orderId` is unique.
- Table `receipts`: each `orderId` appears **at most once**, representing the final invoice/receipt for the order.
- Some orders may not have a receipt yet, so in the order → receipt direction the actual relationship can be **0..1**, not automatically "guaranteed one".

```text
orders                   receipts
O-101 ────────────────>  O-101 / R-101
O-102 ────────────────>  O-102 / R-102
O-103                     (none yet)
```

With an **inner join**, `O-103` is dropped; with a **left join**, `O-103` is kept with absent receipt info. You can define an output schema `OrderWithOptionalReceipt` to model the receipt as optional.

### Crucial Constraint

A valid 1:1 relationship **is not created merely by naming it so**. It must be enforced by data constraints, such as `UNIQUE(receipts.order_id)`, alongside identity constraints on `orders.order_id`. Having only a foreign key without uniqueness on `receipts` still allows one order to match multiple receipts.

In a Java application using `Map<String,Receipt>`, a map retains only one value per key; if multiple different receipts exist and code builds the map with `(old,newValue)->old`, records are dropped **silently**. When the contract mandates 1:1, **detect and raise an error on duplicate keys** instead of picking arbitrarily.

## 4. One-to-Many (1:N) and Many-to-One (N:1) Relationships

An order can contain multiple line items:

```text
order O-101 (one)
   ├── item L-1: PEN,  2 × 10000  = 20000
   └── item L-2: BOOK, 1 × 100000 = 100000

order O-102 (one)
   └── item L-1: BAG,  1 × 80000  = 80000
```

Here:

- From `orders` to `order_items`: **1:N**.
- From `order_items` to `orders`: **N:1**.
- `order_items` typically requires key `(orderId,lineId)` if `lineId` is unique only within each order.
- An order with **0 line items** may exist in certain business states; an inner join would drop that order.

### 4.1. Why Does One-to-Many Easily Multiply Money?

Suppose `orders.amount` already holds the **order-level total**: order `O-101` has `amount=120000`. Joining it with two line items produces:

| orderId | order.amount | lineId | item.lineAmount |
|---|---:|---|---:|
| O-101 | 120000 | L-1 | 20000 |
| O-101 | 120000 | L-2 | 100000 |

Post-join, calling `SUM(order.amount)` across the two rows yields the wrong result `240000`. Calling `SUM(item.lineAmount)` gives `120000` — provided **items are complete, non-duplicate, and accurately add up to the order total**.

You must determine the **grain (row unit)** at each stage:

| Stage | What is one row? | Which monetary field can be summed? |
|---|---|---|
| `orders` before join | One order | `order.amount`, when orders are unique |
| `orders JOIN order_items` | One line item of one order | `item.lineAmount` if each item is unique |
| `GROUP BY orderId` after join | One order aggregated from items | Sum of `item.lineAmount`, reconciled against `order.amount` |
| `GROUP BY region` from clean orders | One region | `SUM(order.amount)` from the deduplicated **orders** set |

**Practical rule:** never sum a **parent-level** numeric field after the parent has been multiplied into multiple child rows, unless contract-approved allocation or deduplication logic is applied.

### 4.2. Order → Customer Is Usually N:1

Many orders can belong to one customer, whereas a clean customer table typically has only one row per `customerId` in a snapshot. If `customers` has a unique key, joining orders with customers **preserves the row count of matched orders**.

However, **business-level N:1** does not guarantee every record matches: `customerId=C99` may be absent from the snapshot, causing dropped rows in an inner join. Therefore, track both **matched** and **unmatched** counts, not just final revenue totals.

## 5. Many-to-Many (N:M) Relationships and Bridge Tables

An order can use multiple promotions; a promotion can apply to multiple orders. This is an **N:M** relationship.

Instead of stuffing a list of IDs into a single field and struggling to join it, a standard relational model uses a **bridge table**:

```text
orders                       order_promotions                promotions
O-101 ───────────────┐       (O-101, P10)  ────────────────> P10
                     └─────> (O-101, P20)  ────────────────> P20
O-102 ─────────────────────> (O-102, P20)
O-103 ─────────────────────> (O-103, P10)
```

| orderId | promoId |
|---|---|
| O-101 | P10 |
| O-101 | P20 |
| O-102 | P20 |
| O-103 | P10 |

The natural key of the bridge table here is `(orderId,promoId)`. One bridge row represents a promotion applying to an order, **not a new order**.

### 5.1. Metrics by Promotion Can Overlap

Suppose three accepted orders have amounts:

| orderId | amount | Promos |
|---|---:|---|
| O-101 | 120000 | P10, P20 |
| O-102 | 80000 | P20 |
| O-103 | 50000 | P10 |

If each promo reports the **total revenue of orders using that promo**:

- `P10`: `120000 + 50000 = 170000`.
- `P20`: `120000 + 80000 = 200000`.
- Sum of the two metrics: `370000`, which is **greater than** the actual revenue of the three orders `250000`.

This is not necessarily an error: a report of **revenue associated with each promo** can **overlap** because `O-101` belongs to both groups. However, publishing `370000` as **non-overlapping total revenue** is wrong.

To allocate without overlap, you need a business policy, such as splitting `O-101` evenly across two promos: `60000` each; then `P10 = 60000 + 50000 = 110000`, `P20 = 60000 + 80000 = 140000`, summing to `250000`. Even splitting is merely **one illustrative rule**; real systems may use priority-based attribution, discount weighting, or other policies, along with rounding rules and handling for orders without promos.

### 5.2. Joining Two Child Branches Causes Per-Order Cartesian Products

Order `O-101` has **2 line items** and **2 promo links**. Joining both simultaneously:

```text
orders
  JOIN order_items ON orders.id = order_items.order_id
  JOIN order_promotions ON orders.id = order_promotions.order_id
```

causes `O-101` to expand into `2 × 2 = 4 rows`:

| order | item | promo | item.lineAmount |
|---|---|---|---:|
| O-101 | L-1 | P10 | 20000 |
| O-101 | L-1 | P20 | 20000 |
| O-101 | L-2 | P10 | 100000 |
| O-101 | L-2 | P20 | 100000 |

The sum of `item.lineAmount` over these four rows is `240000`, double the actual item value of `O-101`. This is **fan-out from joining two independent child sets**, often mistaken for a bug in `SUM`.

**The right solution depends on the question**: if you need revenue by region, aggregate at **order grain or unique line-item grain**, avoiding unnecessary promo joins; if you need attributed revenue per promo, apply an explicit allocation rule **before** aggregating.

## 6. Comparing Join Types and Unmatched Behavior

| Join type | Unmatched left row | Unmatched right row | Typical use case |
|---|---|---|---|
| **Inner join** | Dropped | Dropped | Count only orders with valid customers |
| **Left outer join** | Kept with `NULL` right fields | Not kept separately | Keep all orders, even without receipts |
| **Right outer join** | Not kept separately | Kept with `NULL` left fields | Keep all right records (per requirement) |
| **Full outer join** | Kept | Kept | Reconcile two sources, find mismatches on both sides |
| **Semi join / EXISTS** | Kept at most once if matched | No right rows added | Filter orders with at least one promo, **without multiplying orders** |
| **Anti join / NOT EXISTS** | Kept if unmatched | No right rows added | Find orders missing receipts/reference customers |

The Java Stream API does not provide all of these join operators out of the box; you can use `Map`, `Set`, `flatMap`, and `Optional` to implement them in memory. For large data, SQL or dedicated engines are typically better suited thanks to optimizers, indexes, streaming capabilities, and distributed joins.

### Avoid Misinterpreting `COUNT(*)` After a Left Join

When left-joining an order that has no items, SQL still emits **one output row** representing that order, with `NULL` item fields. Therefore:

- `COUNT(*)` counts join output rows, including rows without items.
- `COUNT(item.line_id)` counts only rows with a non-`NULL` item ID.
- `COUNT(DISTINCT order.order_id)` counts distinct orders, yet **does not protect `SUM(order.amount)`** from multiplication.

The distinctions among `COUNT(*)`, `COUNT(nonNullColumn)`, and `COUNT(DISTINCT key)` must be documented in the reporting contract.

## 7. Safe Join Design Workflow

```mermaid
flowchart LR
    A["Determine grain<br/>and keys per source"] --> B["Normalize + validate<br/>keys, types, statuses"]
    B --> C["Verify uniqueness<br/>and version"]
    C --> D["Confirm cardinality<br/>1:1, 1:N, N:M"]
    D --> E["Choose inner/outer/<br/>semi/anti join"]
    E --> F["Track matched, unmatched,<br/>fan-out, duplicate keys"]
    F --> G["Select aggregation grain"]
    G --> H["Reconcile row counts,<br/>order counts, amounts"]
```

Each step must be answered by the **data contract**, not merely field names:

1. **What does a record represent?** An order, a line item, an event, a customer version, or a link?
2. **Which key uniquely identifies a record?** `orderId`, `(orderId,lineId)`, `eventId`, `(customerId,validFrom)`...?
3. **Is the key truly unique?** Enforced by database constraints or verified in-pipeline before joining?
4. **What is the reference point in time?** Join with the current snapshot or the history effective when the transaction occurred?
5. **When unmatched, what happens to a record?** Dropped, quarantined, tagged `UNKNOWN`, or retained with optional values?
6. **Can one match produce multiple rows?** If so, which numeric fields may be summed and which groups can overlap?
7. **On retry, could joins or sink writes duplicate?** Maintain IDs, versions, and rewrite policies.
8. **How is it verified?** Left/right record counts, unique keys, matched, unmatched, average/max fan-out, and grain-accurate monetary sums.

## 8. Java 17 Example: Three Cardinalities in One Pipeline

We construct an illustrative dataset:

- `Order`: one order-level row containing total `amount`.
- `Customer`: one row per `customerId`; `Order → Customer` join is **N:1**.
- `Receipt`: at most one row per `orderId`; `Order ↔ Receipt` join is **partial 0..1/1:1**.
- `Item`: multiple rows per order; `Order → Item` join is **1:N**.
- `OrderPromo`: bridge table `(orderId,promoId)`; creates an **N:M** relationship between orders and promos.

**Contract:** compute revenue of `PAID` orders that have a reference region; `Order.amount` is pre-reconciled against items for the example; each order ID, customer ID, receipt, and bridge pair is unique within its scope. Production systems must include parsing/normalization/validation, version selection, and quarantine routing ahead of the code below.

### 8.1. Standalone Java 17 Snippet

```java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class JoinCardinalityDemo {
    record Order(String orderId, String customerId,
                 String status, BigDecimal amount) {}
    record Customer(String customerId, String region) {}
    record Receipt(String orderId, String receiptNo) {}
    record Item(String orderId, String lineId, String sku,
                int quantity, BigDecimal unitPrice) {
        BigDecimal lineAmount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }
    record OrderPromo(String orderId, String promoId) {}
    record EnrichedOrder(Order order, String region) {}
    record PromoShare(String promoId, String orderId,
                      BigDecimal orderAmount) {}

    record Totals(long orderCount, BigDecimal revenue) {
        static Totals add(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.orderCount(), b.orderCount()),
                a.revenue().add(b.revenue()));
        }
    }

    static BigDecimal amount(String value) {
        return new BigDecimal(value);
    }

    static BigDecimal sum(Collection<BigDecimal> amounts) {
        return amounts.stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-101", "C01", "PAID", amount("120000")),
            new Order("O-102", "C02", "PAID", amount("80000")),
            new Order("O-103", "C01", "PAID", amount("50000")),
            new Order("O-104", "C99", "PAID", amount("40000")),
            new Order("O-105", "C03", "CANCELLED", amount("60000"))
        );
        List<Customer> customers = List.of(
            new Customer("C01", "Bắc"),
            new Customer("C02", "Nam"),
            new Customer("C03", "Trung")
        );
        List<Receipt> receipts = List.of(
            new Receipt("O-101", "R-101"),
            new Receipt("O-102", "R-102"),
            new Receipt("O-104", "R-104")
        );
        List<Item> items = List.of(
            new Item("O-101", "L-1", "PEN", 2, amount("10000")),
            new Item("O-101", "L-2", "BOOK", 1, amount("100000")),
            new Item("O-102", "L-1", "BAG", 1, amount("80000")),
            new Item("O-103", "L-1", "BOOK", 1, amount("50000")),
            new Item("O-104", "L-1", "PEN", 2, amount("20000")),
            new Item("O-105", "L-1", "MUG", 1, amount("60000"))
        );
        List<OrderPromo> bridges = List.of(
            new OrderPromo("O-101", "P10"),
            new OrderPromo("O-101", "P20"),
            new OrderPromo("O-102", "P20"),
            new OrderPromo("O-103", "P10")
        );

        // Validate keys requiring uniqueness before building Maps.
        if (orders.stream().map(Order::orderId).distinct().count()
                != orders.size()) {
            throw new IllegalStateException("DUPLICATE_ORDER_ID");
        }
        if (bridges.stream().distinct().count() != bridges.size()) {
            throw new IllegalStateException("DUPLICATE_BRIDGE_PAIR");
        }
        record ItemKey(String orderId, String lineId) {}
        if (items.stream()
                .map(x -> new ItemKey(x.orderId(), x.lineId()))
                .distinct().count() != items.size()) {
            throw new IllegalStateException("DUPLICATE_ITEM_KEY");
        }

        // toMap without a merge function: duplicate customer/receipt keys
        // are caught instead of silently dropping a row.
        Map<String, Customer> customerById = customers.stream()
            .collect(Collectors.toMap(
                Customer::customerId, Function.identity()));
        Map<String, Receipt> receiptByOrder = receipts.stream()
            .collect(Collectors.toMap(
                Receipt::orderId, Function.identity()));

        Map<String, List<Item>> itemsByOrder = items.stream()
            .collect(Collectors.groupingBy(Item::orderId));
        Map<String, List<OrderPromo>> promosByOrder = bridges.stream()
            .collect(Collectors.groupingBy(OrderPromo::orderId));

        List<Order> paid = orders.stream()
            .filter(order -> order.status().equals("PAID"))
            .toList();

        // N:1 Order -> Customer; inner join: one Order produces 0 or 1 row.
        List<EnrichedOrder> matched = paid.stream()
            .flatMap(order -> Optional.ofNullable(
                    customerById.get(order.customerId()))
                .map(customer ->
                    new EnrichedOrder(order, customer.region()))
                .stream())
            .toList();

        List<String> unmatched = paid.stream()
            .filter(order ->
                !customerById.containsKey(order.customerId()))
            .map(Order::orderId)
            .toList();

        Map<String, Totals> byRegion = matched.stream().collect(
            Collectors.toMap(
                EnrichedOrder::region,
                row -> new Totals(1, row.order().amount()),
                Totals::add,
                TreeMap::new
            )
        );

        // Partial 1:1: check receipts on orders matched to a customer.
        long receiptMatched = matched.stream()
            .filter(row ->
                receiptByOrder.containsKey(row.order().orderId()))
            .count();
        long receiptMissing = matched.size() - receiptMatched;

        // 1:N Order -> Item: SUM(item.lineAmount),
        // DO NOT SUM(order.amount) over multiplied rows.
        List<Item> matchedItems = matched.stream()
            .flatMap(row -> itemsByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream())
            .toList();
        BigDecimal itemRevenue = sum(matchedItems.stream()
            .map(Item::lineAmount).toList());

        // N:M Order -> Promo via bridge: one order can appear multiple times.
        List<PromoShare> promoRows = matched.stream()
            .flatMap(row -> promosByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream()
                .map(link -> new PromoShare(
                    link.promoId(),
                    row.order().orderId(),
                    row.order().amount())))
            .toList();

        // Revenue of orders WITH promos, overlapping across promos.
        Map<String, Totals> byPromo = promoRows.stream().collect(
            Collectors.toMap(
                PromoShare::promoId,
                row -> new Totals(1, row.orderAmount()),
                Totals::add,
                TreeMap::new
            )
        );

        BigDecimal repeatedOrderRevenue = sum(promoRows.stream()
            .map(PromoShare::orderAmount).toList());

        // Counter-example: joining 2 child branches simultaneously (items x promos).
        List<BigDecimal> crossChildAmounts = matched.stream()
            .flatMap(row -> itemsByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream()
                .flatMap(item -> promosByOrder
                    .getOrDefault(row.order().orderId(), List.of())
                    .stream()
                    .map(promo -> item.lineAmount())))
            .toList();
        BigDecimal repeatedLineRevenue = sum(crossChildAmounts);

        System.out.printf(
            "rawOrders=%d paidOrders=%d customerMatched=%d " +
            "customerUnmatched=%d regions=%d%n",
            orders.size(), paid.size(), matched.size(),
            unmatched.size(), byRegion.size()
        );

        byRegion.forEach((region, total) ->
            System.out.printf(
                "REGION %s orders=%d revenue=%s%n",
                region, total.orderCount(),
                total.revenue().toPlainString()));

        System.out.printf(
            "ONE_TO_ONE_RECEIPT matched=%d missing=%d%n",
            receiptMatched, receiptMissing);

        System.out.printf(
            "ONE_TO_MANY_ITEMS lines=%d itemRevenue=%s%n",
            matchedItems.size(), itemRevenue.toPlainString());

        System.out.printf(
            "MANY_TO_MANY_PROMO rows=%d repeatedOrderRevenue=%s%n",
            promoRows.size(), repeatedOrderRevenue.toPlainString());

        System.out.printf(
            "CROSS_CHILDREN rows=%d repeatedLineRevenue=%s%n",
            crossChildAmounts.size(), repeatedLineRevenue.toPlainString());

        byPromo.forEach((promoId, total) ->
            System.out.printf(
                "PROMO %s orders=%d gross=%s%n",
                promoId, total.orderCount(),
                total.revenue().toPlainString()));

        unmatched.forEach(id ->
            System.out.println("UNMATCHED_CUSTOMER " + id));
    }
}
```

### 8.2. Expected Output

```text
rawOrders=5 paidOrders=4 customerMatched=3 customerUnmatched=1 regions=2
REGION Bắc orders=2 revenue=170000
REGION Nam orders=1 revenue=80000
ONE_TO_ONE_RECEIPT matched=2 missing=1
ONE_TO_MANY_ITEMS lines=4 itemRevenue=250000
MANY_TO_MANY_PROMO rows=4 repeatedOrderRevenue=370000
CROSS_CHILDREN rows=6 repeatedLineRevenue=370000
PROMO P10 orders=2 gross=170000
PROMO P20 orders=2 gross=200000
UNMATCHED_CUSTOMER O-104
```

**Reading the output by grain:**

- **5 source orders**, including **4 `PAID` orders**. `O-105` is filtered by business rule.
- **3 `PAID` orders matched a customer**; `O-104` lacks `C99` so it is excluded from the region report: `120000+80000+50000=250000`.
- **Bắc** has `O-101` and `O-103` → `170000`; **Nam** has `O-102` → `80000`.
- Out of the 3 customer-matched orders, 2 have receipts (`O-101`, `O-102`), while `O-103` has none.
- The 3 orders have **4 line items**: `O-101` has two, `O-102` has one, `O-103` has one. `SUM(item.lineAmount)=250000`, matching `SUM(order.amount)` in the sample set.
- When joining promos, `O-101` appears twice; `SUM(order.amount)` over **4 promo rows** gives `370000`, while **standalone order revenue** remains `250000`.
- When joining **both items and promos**, `O-101` produces 4 rows instead of 2; the entire result has **6 rows** and `SUM(item.lineAmount)` wrongly becomes `370000`.
- Per promo: `P10=170000` and `P20=200000` are **revenues associated with each promo** (overlapping) and **must not** be added together and called non-overlapping total revenue.

The code keeps data in `List`s to clearly illustrate row counts. For large inputs, avoid materializing all fan-out rows when output only needs order-level grouping.

### 8.3. Verification via Identities

```text
rawOrders = paidOrders + cancelledOrders
          = 4 + 1 = 5

paidOrders = customerMatched + customerUnmatched
           = 3 + 1 = 4

SUM(byRegion.orderCount) = customerMatched = 3
SUM(byRegion.revenue) = 170000 + 80000 = 250000

matchedOrderAmount = 120000 + 80000 + 50000 = 250000
matchedItemAmount  = 20000 + 100000 + 80000 + 50000 = 250000

matchedOrders = receiptMatched + receiptMissing
              = 2 + 1 = 3

matchedItems = 2 + 1 + 1 = 4
promoRows = 2 + 1 + 1 = 4
crossRows = 2*2 + 1*1 + 1*1 = 6

promoGross(P10) + promoGross(P20) = 170000 + 200000 = 370000
370000 - 250000 = 120000  (O-101 was recorded under two promos)
```

These invariants rest on the **specific definitions of the example**: customers and receipts have unique keys, each item has key `(orderId,lineId)`, and each bridge has key `(orderId,promoId)`. If those conditions fail, revisit the reconciliation formulas instead of assuming post-join `SUM` is right.

## 9. SQL: Choosing the Right Grain Before Aggregating

### 9.1. Enriching Orders with an N:1 Customer Table

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.region,
    o.amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

This keeps one row per customer-matched `PAID` order **only when `customers.customer_id` is unique**. To retain orders missing customers for reconciliation:

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.region
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

Rows with `c.region IS NULL` can include two cases: **no matching customer** or **customer matched but its region itself is NULL**. To detect missing matches accurately, test a right-side key column known to be `NOT NULL`, such as `c.customer_id IS NULL`, rather than assuming `region IS NULL` means unmatched.

### 9.2. Aggregating One-to-Many Before Joining to the Parent Table

To verify line-item totals per order, **group first by `order_id`**:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS item_rows,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.amount AS order_amount,
    t.item_rows,
    t.item_amount
FROM orders AS o
LEFT JOIN item_totals AS t
    ON t.order_id = o.order_id;
```

Here, `item_totals` has **at most one row per `order_id`**, so joining back to order level will not multiply order amounts. An order with no items returns `t.item_rows=NULL`; if the business wants to display 0, use `COALESCE(t.item_rows,0)` after distinguishing "no data yet" from "genuinely 0 items".

### 9.3. N:M via Bridge Table: Counting Distinct Orders and Avoiding Duplicate Links

```sql
WITH eligible_orders AS (
    SELECT o.order_id, o.amount
    FROM orders AS o
    JOIN customers AS c
      ON c.customer_id = o.customer_id
    WHERE o.status = 'PAID'
),
unique_links AS (
    SELECT DISTINCT order_id, promo_id
    FROM order_promotions
)
SELECT
    b.promo_id,
    COUNT(*) AS participating_orders,
    SUM(o.amount) AS gross_associated_revenue
FROM eligible_orders AS o
JOIN unique_links AS b
  ON b.order_id = o.order_id
GROUP BY b.promo_id;
```

In this example, `eligible_orders` has exactly one row per `order_id`; otherwise, duplicates/versions must be resolved **before** calculating. `unique_links` eliminates duplicate **link pairs** to prevent accidental row multiplication, though `DISTINCT` must not be used to mask data conflicts without investigation.

Each promo's result is the revenue **associated** with orders using that promo, not exclusively allocated revenue. `COUNT(DISTINCT order_id)` helps when another join might yield multiple rows per order, yet **cannot fix** a multiplied `SUM(amount)`; achieving non-overlapping totals requires changing grain or applying an allocation rule.

### 9.4. Semi Join and Anti Join Avoid Unnecessary Fan-Out

If you only ask "which orders have at least one promo?", use `EXISTS` instead of joining multiple links and applying `DISTINCT`:

```sql
SELECT o.order_id, o.amount
FROM orders AS o
WHERE o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM order_promotions AS p
      WHERE p.order_id = o.order_id
  );
```

If you want "which orders still lack a receipt?", use `NOT EXISTS` accordingly. Both query patterns fit when the goal is **filtering by existence/non-existence**, not fetching every child record.

## 10. Designing Data Models to Prevent Join Errors

### 10.1. Keys Must Match the Data Unit

| Dataset | Grain | Recommended key in example |
|---|---|---|
| `orders` | One current state of an order | `orderId` |
| `customers` | One customer in snapshot | `customerId` |
| `receipts` | At most one final receipt per order | `orderId`, plus receipt identifier |
| `order_items` | One product line of an order | `(orderId,lineId)` |
| `order_promotions` | One order–promotion pair | `(orderId,promoId)` |
| `region_revenue` | One region in a reporting period | `(reportDate,region)` |

If customer data carries multi-version history, `customerId` is no longer unique across the history table. You can use `(customerId,validFrom)` to identify a version, but joins must include an **effective-time condition** rather than joining on ID alone.

### 10.2. Nulls and Unmatched Keys

Do not treat every `null` by arbitrarily substituting `"UNKNOWN"`:

- `customerId=null`: unknown which customer; cannot join deterministically.
- `customerId=C99` missing from snapshot: key exists, but **unmatched**.
- Customer matched with `region=null`: reference exists, but the enrichment attribute is **missing**.
- An order without items may be a valid state or incomplete sync data; define an explicit policy.

These situations can route to a **quarantine** stream, a pending-reference list, or an `UNKNOWN` group per business rules, always logging reason codes and reporting impact.

### 10.3. Normalizing Keys Before Joining

`" c01 "` and `"C01"` can be treated as the same code if the system publishes a `strip().toUpperCase(Locale.ROOT)` rule. Apply it consistently **on both sides** before building maps or partitioning to avoid false unmatched rates.

However, normalization must never **merge two distinct entities**: a system with case-sensitive codes must not blindly run `toUpperCase`. If two distinct raw IDs collapse into the same normalized key, distinguish true duplicates from key collisions.

## 11. Batch: Joining on Snapshots, Measuring Expansion, and Safe Re-runs

In batch, data typically arrives from files or databases for a period. A useful workflow:

1. Pin `sourceSnapshotId`, `referenceSnapshotId`, and `contractVersion` so later runs know which data was joined.
2. Normalize and validate keys on each source; verify grain uniqueness prior to joining.
3. Measure source row counts, distinct keys, and the distribution of **records per key**.
4. Choose the join type and policies for missing matches, invalid data, or multi-versioned reference tables.
5. Post-join, inspect **matched left records**, **unmatched left records**, **joined row count**, **fan-out ratio**, and count of multiplied keys.
6. Aggregate at the proper grain; never sum parent-level amounts if a join expanded them into child rows.
7. Write outputs using unique keys/snapshot versions so re-runs do not duplicate records.

For large datasets, building `Map<String,List<Item>>` as in the demo can exhaust heap memory based on child row counts. Indexed database joins, external sort/merge joins, memory-budgeted hash joins, or distributed engines may fit better. **Filter pushdown** like `status='PAID'` cuts data volume to join, but should be applied only when it does not drop records needed for quality checks or reconciliation.

### Joining a 100 GB File with a Small Reference Table

You can load the small reference table into a shared read-only `Map`, then stream or chunk through the large file, looking up each record once. This resembles a **broadcast lookup join**. However:

- The reference table must fit in memory with proper keys.
- The table version must be consistent; reloading the map mid-run can make the same reporting period mix two region definitions.
- If a key must hold **multiple child records**, use `Map<K,List<V>>` or a suitable join source; a plain `Map<K,V>` cannot fully model 1:N.
- If lookup requires an API call per row, you risk N+1 I/O and rate limits; use caching/batch fetching/snapshots with a consistency policy.

## 12. Streaming: Stateful Joins and Time Constraints

Joining in streaming is harder than joining two fixed collections because data can **arrive late, update, lack a global total order, and continue indefinitely**.

### 12.1. Stream–Table Join: Events Against Reference State

For instance, each `OrderPaid` event from Kafka is enriched with customer region. If the customer table can change, answer:

- Use the **current region at processing time** or the **region effective when the order was created**?
- If `OrderPaid` arrives before `CustomerCreated`, wait, drop, quarantine, or emit a provisional result?
- If a customer's region changes from North to South, should historical orders update their reports?
- If two customer versions coexist in state, what criterion selects the right one?

If historical accuracy is required, you may need a **temporal/as-of join**: using `customerId` and an effective interval, e.g., `validFrom ≤ order.occurredAt < validTo`. Ensure intervals **do not overlap for the same customer**, or an order may match multiple versions and inflate revenue. Engines have specific temporal-join semantics; do not infer that capability solely from the term "stream–table join".

### 12.2. Stream–Stream Join: Windows and Two-Sided State

When joining two streams, such as `OrderCreated` with `PaymentCaptured`, the two events can arrive in either order. Systems typically **hold state from both sides** until a match occurs within a business-defined time range.

```text
OrderCreated: orderId=O-101 at 09:00
PaymentCaptured: orderId=O-101 at 09:03

Join key: orderId
Join time condition: e.g., paymentTime in [orderTime, orderTime + 10 minutes]
```

Key equality alone is **not enough** to bound state and match counts: if multiple payment events share an `orderId`, the join can become **1:N** or **N:M** across messages. Use `eventId`/`transactionId` and business rules to distinguish valid payments, retries, and refunds.

### 12.3. Event Time, Watermarks, Late Events

- **Event time:** when the event occurred; typically used to define windows or temporal join conditions.
- **Processing time:** when the operator processes it; can lag significantly due to network/backpressure.
- **Watermark:** represents an estimate of event-time progress; it is not a promise that all older events have arrived.
- **Late event:** data arriving after a window or join condition is deemed sufficiently complete; policy governs whether to update, drop, quarantine, or emit a correction.

If an order was reported as **unmatched** yet customer info arrives later within the allowed period, the system may have to revise the unmatched status and **move the amount into the region group**. That requires **upsert/retraction** mechanisms or versioned outputs, not merely appending a new row.

### 12.4. Checkpoints, Replay, and Idempotency

In an **at-least-once** model, an event can be reprocessed after failure. Multi-source joins can emit duplicate results if state and offsets are not properly managed. You need:

1. Event keys and business keys sufficient to identify a meaningful join result.
2. Two-sided state restored consistently with source read progress per the engine's guarantees.
3. State retention/TTL policies covering lateness, retries, and business requirements.
4. Sinks capable of safe re-writes (`UPSERT`, stable keys, or appropriate transactions/outbox).
5. Metrics for unmatched, late matches, duplicates, retractions, and expired items.

`java.util.stream.Stream` does not inherently provide brokers, watermarks, durable state, or exactly-once semantics. A Java application can use Kafka Streams or another engine for those capabilities, while still verifying connector and sink guarantee boundaries.

## 13. Distributed Execution, Fan-Out, Skew, and Backpressure

In distributed joins, records sharing a key may need to reach the same worker, or one side must be broadcast:

| Strategy | Appropriate when | Risks/costs |
|---|---|---|
| **Broadcast hash join** | One side is small, stable, fits in RAM | Each worker holds a copy; snapshot updates must be consistent |
| **Shuffle/hash partition join** | Both sides large, partitioned by join key | Network overhead, skew on hot keys |
| **Sort-merge join** | Large data that can be sorted/partitioned compatibly | Sort, I/O, and key-normalization overhead |
| **Stateful stream join** | Continuous streams requiring key-and-time matching | State, TTL, checkpoints, late events, replay |

**Skew:** if a single `customerId` has millions of orders or a promo code applies to most orders, the worker handling that key can overload. **Fan-out:** if each order has 100 items and 20 promos, joining both branches simultaneously can emit **2,000 rows per order**, even though the inputs contained only 121 related rows across three sets (one order, 100 items, 20 bridge rows). When source rate exceeds join/sink capacity, apply **backpressure**, limit concurrency, and monitor queue lag, state size, and storage.

Never use `parallelStream()` with a shared `HashMap` mutated inside lambdas to "speed up a join" without proper synchronization protocols. Parallelism inside a single JVM does not replace data distribution, worker recovery, or checkpoint protocols of a distributed system.

## 14. Pre- and Post-Join Verification

A minimal metric suite needs visibility at **every boundary**:

| Metric | Meaning | Example |
|---|---|---:|
| `source_order_count` | Total source orders | 5 |
| `eligible_paid_order_count` | Paid orders | 4 |
| `customer_matched_order_count` | PAID orders with exactly one matching customer | 3 |
| `customer_unmatched_order_count` | PAID orders missing reference customer | 1 |
| `matched_order_revenue` | Order-level revenue of the three matched orders | 250000 |
| `item_join_row_count` | Item rows of the three matched orders | 4 |
| `matched_item_revenue` | Sum of item amounts at proper grain | 250000 |
| `promo_bridge_row_count` | Promo links for the three orders | 4 |
| `promo_associated_gross` | Revenue summed per promo link (overlapping) | 370000 |
| `item_promo_cross_row_count` | Rows when joining both items and promos | 6 |
| `cross_join_naive_item_sum` | Wrong sum from adding multiplied items | 370000 |
| `receipt_matched_count` | Customer-matched orders with a receipt | 2 |
| `receipt_missing_count` | Customer-matched orders missing a receipt | 1 |

Beyond counts, monitor **duplicate reference keys**, **max rows per key**, **average and max fan-out**, pre/post-join revenue totals, unmatched rates, and in streaming: join latency, state size, watermarks, TTL evictions, and replays/retractions.

### Mandatory Test Scenarios

1. **Complete 1:1:** each order has exactly one receipt; join neither multiplies nor drops rows.
2. **1:1 missing match:** an order lacks a receipt; compare inner vs. left join.
3. **Duplicate right key:** add a second receipt for the same `orderId`; `Map<K,V>` builder must throw rather than hide the record.
4. **1:N:** an order has three items; check post-join row count and item-level amounts.
5. **Order with no items:** inner join drops the order, left join keeps it with absent items; `COUNT(*)` differs from `COUNT(itemId)`.
6. **N:M:** an order has two promos; verify per-promo metrics overlap while order totals are not inflated.
7. **Two child branches:** 2 items × 2 promos → 4 rows; do not use `SUM(itemAmount)` on that result as real revenue.
8. **Missing customer:** `C99` is counted in `unmatched`; never silently vanishes.
9. **Reference history:** two customer versions with adjacent effective times; each event must match exactly one version.
10. **Replay and late events:** test consumer recovery right after joining but before sink commit; ensure idempotency and proper result-update policies.

## 15. Common Pitfalls

- **Equating 1:1 with inner join:** one dimension is cardinality, the other is unmatched-row retention.
- **Assuming identical key names imply uniqueness:** duplicate reference keys can multiply revenue.
- **Using `Map<K,V>` to mask 1:N:** drops child records by keeping only one value.
- **Summing `order.amount` after joining items:** order-level amounts repeat per item.
- **Joining two child lists then running `SUM` directly:** each item multiplies by promo count and vice versa.
- **Treating `COUNT(*)` after left join as item count:** order rows without items still get counted.
- **Using `COUNT(DISTINCT orderId)` as a cure-all for sums:** `SUM(amount)` can still be multiplied.
- **Summing overlapping promo revenues:** the sum across promos does not automatically equal actual total revenue.
- **Silently dropping unmatched records:** inner joins can lose transactions that require investigation.
- **Assigning `UNKNOWN` without a contract:** hides referential failures and alters report semantics.
- **Using the current customer snapshot for all historical transactions:** can assign the wrong region at the time the order occurred.
- **Failing to check overlapping effective intervals:** as-of joins can produce multiple matches per event.
- **Forgetting dedup/replay before joining:** a twice-delivered event causes every downstream join branch to emit extra rows.
- **Assuming checkpoints handle all side effects:** you must also verify the sink and exact commit boundaries.

## 16. Practice Exercises and Self-Check Questions

1. If `orders` has two rows with `customerId=C01` and `customers` has three rows with `C01`, how many rows does an inner join on `customerId` produce? Is this still a contract-compliant N:1?
2. Distinguish the 0..1 `Order → Receipt` relationship from the 1:N `Order → Item` relationship. If an order has no receipt or no items, what do inner and left joins return?
3. An order has `order.amount=100000` and four items. Why is `SUM(order.amount)` post-join wrong? State the grain-appropriate aggregation.
4. An order has three items and two promos. How many rows does a simultaneous join create, and why is `DISTINCT` not a universal fix for all reports?
5. A bridge table `(orderId,promoId)` serves as a unique key. If the same pair appears twice, how should it be handled and verified?
6. Calculate the revenue associated with `P10`, `P20`, and the **non-overlapping** total revenue in the example. Why do the two totals differ?
7. Write a SQL query using `EXISTS` to find orders with at least one promo without inflating order row counts.
8. A customer moves from region North to South. Design the key and condition `validFrom ≤ occurredAt < validTo` to join orders by their region at transaction time.
9. A payment event arrives before an order-creation event in streaming. How should state, windows, and late-event policies be configured so the join neither drops nor duplicates records?
10. Design a reconciliation check given: `paidOrders=4`, `customerMatched=3`, `customerUnmatched=1`, `matchedOrderRevenue=250000`, `itemRevenue=250000`, but `promoGross=370000`. Which numbers signal an error, and which can be valid due to overlapping groups?

**Takeaway:** Joining not only combines columns—it determines **how many rows a single record can become**. A **1:1** relationship keeps at most one pair per key, **1:N** expands child rows, and **N:M** requires a bridge table and can create overlapping reports. Always establish **grain, keys, uniqueness, join type, unmatched handling, and fan-out** before counting or summing money. In `DATA_PROCESSING`, from Java Collections/Stream API to batch, streaming, and distributed processing, reconciling cardinality, state, time windows, backpressure, and re-runs is essential to keep joining and enrichment accurate.
