# Maintaining Aggregations and Joins on Changes

## Lesson Objectives

In **Dataflow Programming**, a node can produce aggregated results or join results from multiple upstream nodes. When source data changes, the system must update downstream results. The simple way is to rerun the entire computation; the more efficient way is to compute only the parts affected by the change.

That is **incremental view maintenance**. Rather than recomputing the whole view after every data change, the system identifies added, deleted, or updated records and propagates deltas through the graph to update state and results.

After this lesson, learners can:

- Distinguish full recomputation from incremental maintenance.
- Model inserts, deletes, and updates using signed deltas.
- Update count, sum, average, and group-by without rescanning all data.
- Understand why distinct, min, and max require auxiliary state when deletions occur.
- Compute join deltas when one or both relations change.
- Use indexes to locate affected join records accurately.
- Handle group key changes, outer joins, duplicates, and retractions.
- Ensure checkpoints, replays, and incremental results match full recomputation.

## 1. Full Recomputation vs. Incremental Maintenance

Suppose an orders table has millions of records and a view computes total revenue per customer:

~~~sql
SELECT customer_id, SUM(amount)
FROM orders
GROUP BY customer_id;
~~~

If only one new order is added, full recomputation re-reads the entire table to recalculate every group. Incremental maintenance only finds the new order's group and adds its amount to that group's state.

~~~mermaid
flowchart LR
    S["Orders source"] --> D["Change / delta"]
    D --> A["Incremental aggregate"]
    A --> V["Revenue by customer"]
~~~

For example:

| Time | Source change | Total for customer-A |
|---|---|---:|
| Initial | Two orders 100 and 150 | 250 |
| t1 | Insert order 50 | 300 |
| t2 | Delete order 100 | 200 |
| t3 | Update order 150 to 170 | 220 |

Each step applies only the corresponding change to the current state.

### Comparing the Two Approaches

| Criterion | Full recomputation | Incremental maintenance |
|---|---|---|
| Work | Recompute the entire view | Compute only the changed part |
| Update latency | Can be high on large data | Usually lower if deltas are small |
| State | May need only source and output | Needs state/indexes to apply deltas |
| Data deletion | Natural when rescanning | Needs knowledge of prior contributions |
| Implementation complexity | Usually simpler | More complex, especially with distinct/joins |
| Suitable for | Periodic batches, small data | Streams/change feeds, frequently updated views |

Incremental is not always faster. If one change affects nearly the whole view, delta computation and index maintenance costs can equal or exceed full recomputation. Practical systems often combine both: continuous incremental updates plus periodic reconciliation or rebuilds.

## 2. Deltas and Signed Changes

A delta describes changes to a relation or view. A change can be represented by a record paired with a weight:

- Positive weight: adds a record.
- Negative weight: retracts/deletes a record.
- Update: retracts the old record then adds the new record.

~~~text
Insert:  +1 × (order-7, customer-A, 50)
Delete:  -1 × (order-7, customer-A, 50)
Update:  -1 × (order-7, customer-A, 50)
         +1 × (order-7, customer-B, 60)
~~~

The signed-delta model works naturally for **bag/multiset semantics**, where a relation may contain multiple copies of the same tuple. If the system uses set semantics, duplicates must be eliminated or tracked by identity before applying deltas.

### Relation After Change

Notation:

- R: relation before change.
- ΔR: signed delta.
- R': relation after change.

We have:

\[
R' = R + \Delta R
\]

Addition here is multiset addition: tuple weights are summed. Tuples whose weight becomes 0 no longer appear in the resulting relation.

### Updates Must Include the Old Value

If an order's amount changes from 100 to 130, the delta is:

~~~text
-1 × (order-1, customer-A, 100)
+1 × (order-1, customer-A, 130)
~~~

Emitting only +1 for the new value adds 130 to the sum without retracting the old contribution of 100. Thus, the change feed must provide the old value, before-image, a key to look up the old record, or an equivalent mechanism.

### Ordered Deltas and Transaction Boundaries

If a transaction modifies multiple related records, the runtime must decide whether they apply as an atomic group or in individual order. With batch deltas, the view should transition from the old consistent state to the new consistent state along the chosen transaction boundary.

If downstream observes intermediate states mid-transaction, it may see temporary state that does not correspond to any complete business snapshot.

## 3. Maintaining Aggregates with Deltas

Many aggregations can be updated from compact state. For group key `k`, store the group's aggregate values:

~~~text
state[k] = {count, sum}
~~~

When receiving a tuple with value `x` and weight `w`:

\[
count' = count + w
\]

\[
sum' = sum + w \times x
\]

Where `w=+1` for insert and `w=-1` for delete. For a delta containing multiple tuples, sum all their contributions.

### Count

~~~text
count = number of records in the group

Insert one record: count += 1
Delete one record: count -= 1
~~~

If `count` reaches 0, the group may be removed from the view depending on semantics. Never allow negative counts; that usually indicates a delete mismatch against existing data or a duplicate delta application.

### Sum

~~~text
sum = total amount in the group

Insert amount=50: sum += 50
Delete amount=20: sum -= 20
Update 100 -> 130: sum += -100 + 130
~~~

Sum supports inserts, deletes, and updates efficiently because each record contributes an additive/subtractive value.

### Average

Do not store only `average` if deletes must be handled. Store `sum` and `count`:

\[
avg = \frac{sum}{count}, \qquad count > 0
\]

On insert/delete, update `sum` and `count`, then recompute `average`. For example, a group has `[10, 20, 30]`:

~~~text
sum = 60
count = 3
avg = 20

Delete 10:
sum = 50
count = 2
avg = 25
~~~

Keeping only `average=20` makes it impossible to deduce the new average after deleting 10 without knowing more about the remaining values.

### Group-By Example

| customer | amount | Delta | Count change | Sum change |
|---|---:|---:|---:|---:|
| A | 100 | +1 | +1 | +100 |
| A | 50 | +1 | +1 | +50 |
| B | 70 | +1 | +1 | +70 |
| A | 100 | -1 | -1 | -100 |

After the four deltas:

| customer | count | sum | average |
|---|---:|---:|---:|
| A | 1 | 50 | 50 |
| B | 1 | 70 | 70 |

Each group updates independently by key.

## 4. Harder Aggregates: Distinct, Min, and Max

Not every aggregate can be maintained with just a single summary number.

### Distinct Count

Suppose we count distinct products purchased in a group. If product P1 appears in three orders and one order is deleted, the distinct count must still include P1 because two orders still reference it.

Storing only the current distinct count is insufficient to know when a value disappears completely. A per-value reference count can be maintained:

~~~text
refCount[k, value] = occurrences of value in group k

Insert value:
  if refCount transitions 0 -> 1: distinctCount += 1
  refCount += 1

Delete value:
  if refCount is 0 or missing: report invalid delta
  refCount -= 1
  if refCount transitions 1 -> 0: distinctCount -= 1
~~~

Example:

| Delta | refCount(P1) | distinctCount |
|---|---:|---:|
| Insert P1 | 1 | 1 |
| Insert P1 | 2 | 1 |
| Insert P2 | 1 | 2 |
| Delete one P1 | 1 | 2 |
| Delete last P1 | 0 | 1 |

Reference counts must be keyed accurately by group key and value identity.

### Min and Max

If only `min=10` is stored, when the record with value 10 is deleted, the system does not know the next smallest value.

Options:

- Maintain a multiset or ordered index holding values and occurrence counts.
- Use a heap with lazy deletion, paired with versions/identities to skip deleted elements.
- When an extremum is deleted, rescan the group if the group is small and cost is acceptable.
- Combine incremental updates with periodic rebuilds for large groups or hard-to-maintain state structures.

With duplicates, the multiset must track occurrence counts. If three records share value 10, deleting one must not remove value 10 entirely from the structure.

### Variance and Other Statistics

Variance can be maintained using count, sum, and sum of squares:

\[
variance = \frac{\sum x^2}{n} - \left(\frac{\sum x}{n}\right)^2
\]

However, this formula can suffer numerical precision loss when numbers are large and close together. For precision-sensitive data, use numerically stable algorithms such as Welford's or suitable mergeable statistics structures.

### Choosing State by Aggregation

| Aggregate | Incremental state | Challenge on delete |
|---|---|---|
| Count | Counter | Non-negative check |
| Sum | Signed sum | Requires accurate old value |
| Average | Sum + count | Must retract both sum and count |
| Distinct count | Per-value reference count | Decrement distinct only when refcount hits 0 |
| Min/Max | Ordered multiset/index | Find new extremum when old extremum is deleted |
| Variance | Count, sum, sum of squares, or stable state | Numerical error and old value |

## 5. Maintaining Join Results

Consider two relations:

- Orders(orderId, customerId, amount)
- Customers(customerId, name)

Join view:

~~~sql
SELECT o.order_id, c.name, o.amount
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;
~~~

When a new order is added, there is no need to re-join all of Orders with Customers. Only look up the matching customer and emit the joined row for that order.

~~~mermaid
flowchart LR
    O["Orders + delta Orders"] --> J["Incremental join"]
    C["Customers + delta Customers"] --> J
    J --> V["Joined view"]
~~~

### Only One Side Changes

If only Orders changes:

\[
\Delta V = \Delta Orders \bowtie Customers
\]

If only Customers changes:

\[
\Delta V = Orders \bowtie \Delta Customers
\]

For example, if `customer-A` changes name, every order belonging to `customer-A` gets a new joined result with the new name. The system must retract old results and insert new results for those related orders.

### Both Sides Change Simultaneously

If both relations change within the same transaction/batch, let:

\[
Orders' = Orders + \Delta Orders
\]

\[
Customers' = Customers + \Delta Customers
\]

Then the exact join delta is:

\[
\Delta V =
(\Delta Orders \bowtie Customers)
+ (Orders \bowtie \Delta Customers)
+ (\Delta Orders \bowtie \Delta Customers)
\]

The third term handles cases where a new order matches a new customer in the same batch. Omitting this term misses pairs that appear only when both sides change simultaneously.

Addition and subtraction here use signed multiset semantics. If the runtime applies deltas transaction by transaction sequentially, each step can operate against current state; the crucial rule is neither missing nor double-counting the intersection of the two deltas.

### Example When Both Sides Change Together

Initially:

~~~text
Orders = {}
Customers = {}
~~~

A batch contains:

~~~text
ΔOrders = +1 × (O1, C1, 100)
ΔCustomers = +1 × (C1, "Lan")
~~~

Both relations have one record after the batch. The joined view must contain:

~~~text
(O1, "Lan", 100)
~~~

The term `ΔOrders ⋈ ΔCustomers` generates this pair. Joining only `ΔOrders` with old `Customers` and old `Orders` with `ΔCustomers` yields two empty results and misses the row.

## 6. Indexes and Join Update Scope

Incremental joins are efficient when the system can quickly locate tuples matching the join key.

For a join on `customerId`, maintain:

~~~text
ordersByCustomer[customerId] -> orders
customersById[customerId]    -> customer
~~~

When an order changes:

1. Look up the customer by `customerId`.
2. If the customer exists, create the joined row.
3. If the old order was already in the view, retract the old joined row.
4. Update the index and view.

When a customer changes:

1. Find all orders with matching `customerId`.
2. Retract joined rows with the old customer.
3. Update the customer index.
4. Insert joined rows with the new customer for each related order.

### Update Cost Depends on Fan-Out

If a customer has 2 orders, renaming the customer affects only 2 joined rows. If a customer has 10 million orders, the same change affects 10 million results.

Incremental maintenance does not eliminate the cost of a change with huge impact scope. It only avoids recomputing unrelated parts.

### Java 17: Keyed Join Maintenance

The example below maintains two-sided indexes and emits retractions/insertions when orders or customers change. This is an in-memory illustration; production systems require transactions, persistence, and concurrency handling.

~~~java
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

record Customer(String id, String name) {}
record Order(String id, String customerId, long amount) {}
record JoinedOrder(String orderId, String customerName, long amount) {}

public class IncrementalJoin {
    private final Map<String, Customer> customers = new HashMap<>();
    private final Map<String, Order> orders = new HashMap<>();
    private final Map<String, Map<String, Order>> ordersByCustomer =
        new HashMap<>();
    private final Map<String, JoinedOrder> view = new HashMap<>();

    public void upsertCustomer(Customer next) {
        Customer previous = customers.get(next.id());
        if (previous != null) {
            for (Order order : ordersByCustomer
                    .getOrDefault(next.id(), Map.of()).values()) {
                retract(order);
            }
        }

        customers.put(next.id(), next);

        for (Order order : ordersByCustomer
                .getOrDefault(next.id(), Map.of()).values()) {
            insert(order, next);
        }
    }

    public void upsertOrder(Order next) {
        Order previous = orders.get(next.id());
        if (previous != null) {
            retract(previous);
            removeFromIndex(previous);
        }

        orders.put(next.id(), next);
        ordersByCustomer
            .computeIfAbsent(next.customerId(), ignored -> new LinkedHashMap<>())
            .put(next.id(), next);

        Customer customer = customers.get(next.customerId());
        if (customer != null) {
            insert(next, customer);
        }
    }

    public void deleteOrder(String orderId) {
        Order previous = orders.remove(orderId);
        if (previous == null) {
            return;
        }
        retract(previous);
        removeFromIndex(previous);
    }

    public void deleteCustomer(String customerId) {
        Customer previous = customers.remove(customerId);
        if (previous == null) {
            return;
        }
        for (Order order : ordersByCustomer
                .getOrDefault(customerId, Map.of()).values()) {
            retract(order);
        }
        // Orders remain in the index; if the customer is re-added,
        // upsertCustomer will recreate the corresponding joined rows.
    }

    private void removeFromIndex(Order order) {
        Map<String, Order> byCustomer =
            ordersByCustomer.get(order.customerId());
        if (byCustomer != null) {
            byCustomer.remove(order.id());
            if (byCustomer.isEmpty()) {
                ordersByCustomer.remove(order.customerId());
            }
        }
    }

    private void retract(Order order) {
        JoinedOrder old = view.remove(order.id());
        if (old != null) {
            System.out.println("- " + old);
        }
    }

    private void insert(Order order, Customer customer) {
        JoinedOrder joined = new JoinedOrder(
            order.id(), customer.name(), order.amount()
        );
        view.put(order.id(), joined);
        System.out.println("+ " + joined);
    }

    public static void main(String[] args) {
        IncrementalJoin join = new IncrementalJoin();
        join.upsertCustomer(new Customer("C1", "Lan"));
        join.upsertOrder(new Order("O1", "C1", 100));
        join.upsertCustomer(new Customer("C1", "Linh"));
        join.deleteOrder("O1");
    }
}
~~~

Main output sequence:

~~~text
+ JoinedOrder[orderId=O1, customerName=Lan, amount=100]
- JoinedOrder[orderId=O1, customerName=Lan, amount=100]
+ JoinedOrder[orderId=O1, customerName=Linh, amount=100]
- JoinedOrder[orderId=O1, customerName=Linh, amount=100]
~~~

When a customer renames, the code looks up orders by index, retracts old joined rows, and inserts new rows. When an order is deleted, the joined row is retracted and the index updated.

This example assumes `orderId` is a unique key and inner join semantics. If the customer does not yet exist, the order is stored in the index with no joined row; when the customer is inserted, `upsertCustomer` creates joined rows for waiting orders.

## 7. Deletes, Updates, and Outer Joins

### Deletes in Inner Joins

A joined row exists when both sides have matching tuples. Deleting an order retracts only joined rows containing that order. Deleting a customer retracts all joined rows depending on that customer.

Under bag semantics, if multiple tuples share the same key on both sides, the number of joined tuples is the product of occurrence counts:

\[
count(R \bowtie S)_{k} = count(R)_{k} \times count(S)_{k}
\]

Deleting one tuple from `R` must retract the exact number of matching tuples in `S`; do not assume one row per key unless the schema guarantees uniqueness.

### Outer Joins with Null-Extended Rows

A left outer join preserves left-side rows even when no right-side row matches:

~~~sql
SELECT o.order_id, c.name
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id;
~~~

If order `O1` has no matching customer yet, the view contains `(O1, NULL)`. When the customer arrives:

1. Retract `(O1, NULL)`.
2. Insert `(O1, customerName)`.

If the customer is deleted and no matches remain:

1. Retract joined rows with the customer.
2. Re-insert `(O1, NULL)` for each remaining left-side order.

### Why Is a Match Count Needed?

For a key, the system can track how many right-side tuples match each left-side tuple. State transitions:

- Match count `0 → positive`: retract the null-extended row and emit joined rows.
- Match count `positive → 0`: retract joined rows and emit the null-extended row.
- Match count stays positive: update affected joined rows according to the delta.

Outer joins therefore require extra state to know when to produce or remove `NULL`-extended rows. Inner join logic cannot simply be reused verbatim.

### Semi Joins and Anti Joins

- **Semi join:** emit a left-side tuple if there is at least one match on the right.
- **Anti join:** emit a left-side tuple if there are no matches on the right.

When match count changes from 0 to 1 or 1 to 0, semi/anti join results change. Simply counting matches without tracking `0/non-zero` transitions can emit duplicates or omit retractions.

## 8. Group Key Changes and Multiple Dependent Views

An update can change both value and group key:

~~~text
Old: (order-9, customer-A, amount=100)
New: (order-9, customer-B, amount=120)
~~~

For aggregates grouped by customer:

~~~text
customer-A: count -= 1, sum -= 100
customer-B: count += 1, sum += 120
~~~

For join views, retract the old result under `customer-A` and insert the new result under `customer-B`. Updating only `amount` while ignoring the key change leaves wrong results in both groups.

### Deltas Propagating Through a Graph

~~~mermaid
flowchart TD
    O["Orders changes"] --> J["Join Orders-Customers"]
    C["Customers changes"] --> J
    J --> A["Aggregate by customer"]
    J --> D["Dashboard detail view"]
    A --> R["Revenue summary"]
~~~

When the join emits signed deltas, downstream aggregates consume those deltas using the same count/sum rules. This is a benefit of dataflow: deltas pass from node to node instead of forcing every view to rescan sources independently.

If a downstream node has multiple inputs, define transaction boundaries and delta application order so intermediate states are not exposed as final results.

### Fan-Out and Multiple Subscribers to One Delta

One delta may update multiple independent views. Each branch needs its own checkpoint/offset or a shared commit mechanism so no branch is missed on process crash.

If one branch lags, backpressure may slow upstream or the runtime must durably buffer deltas for that branch. Never discard a delta merely because one branch finished processing if another branch still needs it.

## 9. Correctness: Incremental Results Must Match Recomputation

Core correctness property:

\[
IncrementalView(R, \Delta R) = FullView(R + \Delta R)
\]

For joins or multi-relation graphs, compare incremental results after a transaction against the full query over the new snapshot.

### Differential Validation

A verification workflow:

1. Create an initial source snapshot R.
2. Compute the full view from R as a baseline.
3. Generate a sequence of insert/delete/update deltas.
4. Apply each delta to incremental state.
5. Simultaneously apply deltas to a copy of the source.
6. Compute the full view from the updated source.
7. Compare contents and multiplicities of both results.

Do not compare row counts alone. Two results can have identical cardinality yet differ in values or tuple multiplicities.

### Invariants for Aggregates

- Count is non-negative.
- Sum equals the total contribution of existing records.
- Average equals `sum/count` when `count > 0`.
- Distinct count equals the number of values with positive reference count.
- Min/max equals the extremum of the current multiset.
- Groups with `count == 0` are handled per defined semantics.

### Invariants for Joins

- Every joined tuple has valid input tuples matching the join predicate.
- Deleting a tuple retracts the exact number of dependent results.
- Updates retract old results before inserting new ones according to transaction semantics.
- Multi-record joins sharing a key preserve exact multiplicities.
- Outer joins produce `NULL` rows accurately when match count is 0.
- Two-sided deltas in the same transaction do not omit the intersection term.

## 10. Transactions, Ordering, and Idempotency

Incremental maintenance updates multiple state structures together:

- Source relation or changelog offset.
- Aggregate state.
- Join indexes.
- Materialized view.
- Checkpoints or commit markers.

If the process crashes between steps, structures become inconsistent. For instance, an aggregate adds 100 before the offset commits; after restart, the delta replays and adds 100 again.

### Protections

- Apply deltas and update offsets within the same transaction if the backend supports it.
- Use transaction IDs or change sequences to identify already-applied deltas.
- Persist a state changelog for recovery.
- Use idempotent upserts by key and version.
- Place consistent checkpoint barriers across related nodes.
- Rebuild views from snapshots/changelogs when state cannot recover safely.

### Delta Ordering

Two deltas for the same key may not commute if the operator has order-dependent state, such as last-seen timestamps or session boundaries. For pure sum/count, arithmetic delta addition commutes, yet commits and duplicates still need management.

If sources provide sequence numbers, define:

- Are gaps permitted?
- Do we buffer while awaiting missing sequences?
- Are late older deltas ignored or replayed?
- Is a multi-sequence transaction applied atomically?

## 11. Cost, Optimization, and When to Rebuild

Incremental maintenance cost depends on the number of affected tuples, indexes, and state structures.

| Change | Typical incremental work |
|---|---|
| Insert an order | Look up customer by key, insert one joined row, update one aggregate group |
| Delete an order | Look up old joined row, retract, subtract contribution from group |
| Update customer name | Find all orders of customer, retract and insert corresponding joined rows |
| Delete min value | Find next extremum from multiset/index or rescan group |
| Change keys of many tuples | Retract contributions from old groups and insert into new groups |

### Choosing Indexes

- Hash indexes suit equality joins and key lookups.
- Ordered indexes support range queries, min/max, and ordered lookups.
- Inverted indexes map values to sets of tuples containing those values.
- Reference counts support distinct and outer/semi/anti join state.

Indexes increase write amplification, memory usage, and maintenance work. Create indexes only for required query/update paths.

### When Is Full Recomputation Reasonable?

- Deltas are huge relative to the entire relation.
- A single change affects nearly every group or joined row.
- Aggregate state is corrupted or missing old values.
- View logic changes, requiring a rebuild under the new definition.
- Periodic reconciliation to detect drift or bugs.

A common strategy uses incremental updates for low latency, alongside periodic reconciliation/rebuilds or triggered rebuilds upon detecting discrepancies.

## 12. Java 17: Incremental Aggregate with Signed Deltas

The example below maintains count and sum per customer. Positive weights add contributions; negative weights retract contributions. Average is derived from `sum/count`.

~~~java
import java.util.HashMap;
import java.util.Map;

record Sale(String orderId, String customerId, long amount) {}

class AggregateState {
    long count;
    long sum;

    void apply(Sale sale, long weight) {
        long nextCount = Math.addExact(count, weight);
        long nextSum = Math.addExact(
            sum, Math.multiplyExact(sale.amount(), weight)
        );

        if (nextCount < 0) {
            throw new IllegalStateException("Negative count");
        }
        if (nextCount == 0 && nextSum != 0) {
            throw new IllegalStateException("Empty group has non-zero sum");
        }
        count = nextCount;
        sum = nextSum;
    }

    double average() {
        if (count == 0) {
            throw new IllegalStateException("Average of empty group");
        }
        return (double) sum / count;
    }
}

public class IncrementalAggregate {
    private final Map<String, AggregateState> groups = new HashMap<>();

    public void apply(Sale sale, long weight) {
        AggregateState state = groups.get(sale.customerId());
        if (state == null) {
            if (weight < 0) {
                throw new IllegalStateException("Delete for unknown group");
            }
            state = new AggregateState();
        }
        state.apply(sale, weight);

        if (state.count == 0) {
            groups.remove(sale.customerId());
            System.out.println("Remove empty group " + sale.customerId());
        } else {
            groups.put(sale.customerId(), state);
            System.out.printf(
                "%s count=%d sum=%d avg=%.2f%n",
                sale.customerId(), state.count, state.sum, state.average()
            );
        }
    }

    public static void main(String[] args) {
        IncrementalAggregate aggregate = new IncrementalAggregate();
        Sale first = new Sale("O1", "A", 100);
        Sale second = new Sale("O2", "A", 50);

        aggregate.apply(first, +1);
        aggregate.apply(second, +1);
        aggregate.apply(first, -1); // Delete/retract O1.
        Sale updatedSecond = new Sale("O2", "A", 70);
        aggregate.apply(second, -1); // Retract old amount 50.
        aggregate.apply(updatedSecond, +1); // Insert new amount 70.
    }
}
~~~

To update O2 from 50 to 70, the code retracts the old tuple and inserts the new tuple. Real applications should expose an `update` method taking both old and new values and applying both deltas in the same transaction so downstream never observes an intermediate state.

This example illustrates only count/sum. Distinct/min/max require extra state like reference counts or ordered multisets as described in Section 4.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Emitting only insert deltas | Deletes/updates inflate aggregates wrongly | Use signed deltas and old values |
| Storing only average | Cannot update accurately on delete | Store sum and count |
| Counting distinct with a single counter | Deleting one duplicate drops a still-present value | Per-value reference counts |
| Storing only current min/max | Deleting extremum loses the next extremum | Ordered multiset/index or group recomputation |
| Omitting the intersection term in two-sided join deltas | Missing new tuples when both sides change together | Use the full delta formula |
| Assuming join keys are always unique | Wrong multiplicities when duplicates exist | Define set/bag semantics and constraints |
| Ignoring group key changes | Values stay in the old group | Retract old key, insert new key |
| Updating outer joins like inner joins | Missing or extra NULL-extended rows | Track match counts |
| Committing offsets before state | Crashes can lose data | Commit state and offsets consistently |
| Non-idempotent delta replay | Aggregates double-count | Sequence/transaction IDs/versions |
| No indexes | Every delta scans large relations | Maintain indexes on join/filter keys |
| No reconciliation with full results | Drift persists unnoticed | Differential validation and periodic rebuilds |

## 14. Applied Exercises

### Exercise 1 — Signed Deltas for Average

A group initially has values `[10, 20, 30]`. Then insert 40, delete 10, and update 20 to 25. Compute count, sum, and average after each step.

**Hint:** store sum/count; updating 20 to 25 equals `-20 + 25`.

### Exercise 2 — Distinct Reference Count

A group has values `[A, A, B, C, C]`. Compute reference counts and distinct count. If one A and both Cs are deleted, what is the remaining distinct count? Why does deleting one C not reduce distinct count?

### Exercise 3 — Two-Sided Delta Join

Initially Orders and Customers are empty. One transaction inserts order `(O1, C1, 100)` and customer `(C1, Lan)`. Compute the three terms of the delta join formula and identify which term produces the joined row.

### Exercise 4 — Updating Customer

Customer `C1` changes name from `Lan` to `Linh` and has 3 orders. Which retractions/insertions must be emitted for the inner join view? Which index avoids scanning all of Orders?

### Exercise 5 — Outer Join

An order has no matching customer yet, so the view contains `(O1, NULL)`. Later the customer is added, then deleted. Describe the view changes at each step and the role of match count.

### Exercise 6 — Group Key Change

Order `O9` changes customer from `A` to `B` and amount from `100` to `120`. Write the signed deltas for customer aggregates and the joined view. Explain how to apply them atomically without exposing intermediate state.

### Exercise 7 — Incremental or Rebuild?

A customer name change affects 5 million orders. Compare the cost of index-based incremental updates against rebuilding the entire joined view. Which metrics should be measured to decide?

### Pre-Deployment Checklist for Incremental Views

- Does the change feed include inserts, deletes, and old/new values for updates?
- Does the view use set or bag semantics; how are duplicates handled?
- Does aggregate state hold enough information to handle deletes?
- Does distinct have reference counts; do min/max have structures to find the next extremum?
- Do join deltas handle both sides changing simultaneously?
- Do join indexes fit the keys and fan-out scope?
- Do group-key updates retract the old group and insert the new group?
- Do outer/semi/anti joins track match counts and NULL rows?
- Are state, view, and source offsets committed consistently?
- Are replays idempotent and able to detect duplicate deltas?
- Are there differential tests comparing incremental results with full recomputation?
- Are there thresholds for rebuild/reconciliation when deltas are too large or state drifts?

Maintaining aggregates and joins incrementally relies on representing every insert, delete, and update as signed deltas and propagating them through nodes to update only affected state. Count/sum/average require compact state; distinct/min/max require extra structures for deletions; joins require indexes and the complete delta formula, especially when both sides change simultaneously. When transactions, checkpoints, and replays are designed consistently, incremental results preserve full-recomputation semantics at far lower cost for small-delta workloads.
