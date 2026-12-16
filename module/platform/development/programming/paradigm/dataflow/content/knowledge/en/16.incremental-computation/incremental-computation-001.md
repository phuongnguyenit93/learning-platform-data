# Full Recomputation vs. Updating Only Affected Parts

## Learning Objectives

After this lesson, learners can:

- Explain incremental computation and the relationship between a dependency graph, cache, and derived results.
- Compare full recomputation with incremental recomputation of affected parts.
- Identify the set of nodes requiring invalidation when a data source changes and order them by dependency.
- Distinguish invalidation-based recomputation from change propagation and delta-based aggregate updates.
- Estimate costs in terms of the number of affected nodes, change detection overhead, state storage, and coordination.
- Ensure correctness in the presence of deleted data, dynamic dependencies, concurrent updates, failures, and retries.
- Recognize scenarios where incremental computation yields no benefit or makes the system more complex.
- Implement a small dependency graph in Java 17 and recompute only affected derived nodes.

In **Dataflow Programming**, the result of a task often depends on data produced by other tasks. When an input changes, the system has two fundamental choices: rerun the entire graph to produce a new result, or follow dependency relationships to update only the parts that may be affected. The second approach is called **incremental computation**.

For example, consider a spreadsheet with thousands of formula cells. If a user changes only the shipping fee, there is no need to recalculate every cell; only the cells that depend on the shipping fee need to be updated. The same principle appears in build systems, spreadsheets, database materialized views, reactive UIs, dependency-aware caches, and data analytics pipelines.

Incremental computation can significantly reduce work when changes are small and the graph is sparse. In return, the runtime must track dependencies, store intermediate results, determine which data is stale, and handle concurrent updates. When a change propagates to nearly the entire graph, full recomputation is sometimes simpler and faster.

## 1. The Problem: When Inputs Change, Derived Results Must Update

Consider an order pricing pipeline. The source values are unit price, quantity, discount rate, tax rate, and shipping fee:

```mermaid
flowchart TD
    PRICE["Unit price"] --> SUB["Subtotal"]
    QTY["Quantity"] --> SUB
    SUB --> DISC["Discount"]
    RATE["Discount rate"] --> DISC
    SUB --> TAXABLE["Taxable amount"]
    DISC --> TAXABLE
    TAXABLE --> TAX["Tax"]
    TAXRATE["Tax rate"] --> TAX
    TAXABLE --> TOTAL["Total"]
    TAX --> TOTAL
    SHIP["Shipping fee"] --> TOTAL
```

The formulas are:

\[
Subtotal = UnitPrice \times Quantity
\]

\[
Discount = Subtotal \times DiscountRate
\]

\[
Taxable = Subtotal - Discount
\]

\[
Tax = Taxable \times TaxRate
\]

\[
Total = Taxable + Tax + ShippingFee
\]

Suppose only **ShippingFee** changes. **Total** must update, but **Subtotal**, **Discount**, **Taxable**, and **Tax** do not depend on the shipping fee and therefore remain valid. Rerunning everything causes the system to perform many unnecessary calculations.

### 1.1. Dependency Graph

A dependency graph represents the relationship "this value needs that value":

- Source nodes hold input data.
- Derived nodes hold results computed from other nodes.
- An edge A → B means B depends on A.
- Derived nodes in a DAG can be evaluated in topological order.

The graph in the example above is a DAG because there is no dependency path looping back to an earlier node. In a graph with feedback cycles, dedicated iteration/fixpoint semantics are required; a single topological traversal is not sufficient.

### 1.2. Derived Values and Cache

The runtime often stores the result of a computed node so it does not have to recompute it every time a consumer requests it. This stored value is a form of cache, but it is only valid while all dependencies it relies on remain at the exact versions used.

If Tax was computed from Taxable version 7 and TaxRate version 3, the cache can store that version pair. When TaxRate changes to version 4, the old cache is no longer valid even if the value of Taxable has not changed.

## 2. Full Recomputation

Full recomputation recalculates every derived node from the current sources, usually in topological order:

1. Read the input snapshot.
2. Start from the source nodes.
3. Compute every derived node sequentially in dependency order.
4. Publish the new result snapshot once all computations succeed.

```mermaid
flowchart TD
    CHANGE["Source changed"] --> READ["Read current inputs"]
    READ --> ALL["Recompute every derived node"]
    ALL --> COMMIT["Commit complete result"]
```

### 2.1. Advantages

- **Simplicity:** no need to determine exactly which nodes are affected.
- **Easy verification:** every derived value is regenerated from the same input snapshot.
- **Lower stale-cache risk:** does not depend on complex invalidation logic.
- **Batch-friendly:** if a large portion of input data changes or the entire dataset is reloaded, rerunning everything can be reasonable.
- **Easy recovery:** when dependency metadata is suspected to be wrong, results can be rebuilt from the authoritative source.

### 2.2. Limitations

- Wastes CPU and I/O when only a small fraction of inputs changes.
- Can increase latency if the graph is large or contains expensive nodes.
- Wastes energy and resources on results that did not change.
- If the graph is distributed, full recomputation may re-read many partitions and transfer large amounts of data over the network.

### 2.3. Basic Cost

Let V be the set of nodes and E the set of edges. For a DAG, traversing and recomputing the entire graph typically costs:

\[
C_{full} \approx O(|V|+|E|)+\sum_{v\in V_d} c(v)
\]

Where Vd is the set of derived nodes and c(v) is the cost of computing node v. The formula only describes a single traversal; data reading, network, storage, and snapshot commit costs can dominate in real systems.

## 3. Incremental Recomputation

Incremental recomputation uses the dependency graph to identify which derived nodes may be affected by a change. Instead of running the entire graph, the system:

1. Receives a change at a source node.
2. Follows dependency edges in the direction of data flow (reverse dependencies) to find descendants.
3. Marks the derived nodes in that set as dirty/invalid.
4. Recomputes the dirty nodes in topological order.
5. Publishes the new result after the necessary nodes have been updated.

```mermaid
flowchart TD
    CHANGE["Source changed"] --> FIND["Traverse reverse dependencies"]
    FIND --> DIRTY["Mark affected nodes dirty"]
    DIRTY --> ORDER["Order dirty nodes topologically"]
    ORDER --> RECOMP["Recompute only dirty nodes"]
    RECOMP --> COMMIT["Commit updated result"]
```

### 3.1. Affected Set

For a changed source node s, the set of derived nodes that may be affected is the set of nodes reachable from s along dependency paths:

\[
A(s)=\{v\in V_d\mid s\leadsto v\}
\]

A(s) is the candidate affected set. If multiple sources change together in a single transaction, take the union:

\[
A(S)=\bigcup_{s\in S} A(s)
\]

In the pricing example:

| Changed source | Derived nodes needing re-evaluation |
| --- | --- |
| ShippingFee | Total |
| TaxRate | Tax, Total |
| DiscountRate | Discount, Taxable, Tax, Total |
| Quantity | Subtotal, Discount, Taxable, Tax, Total |
| UnitPrice | Subtotal, Discount, Taxable, Tax, Total |

If ShippingFee changes, the system does not need to recompute Subtotal or Tax. If UnitPrice changes, the entire downstream pricing branch is affected.

### 3.2. Invalidation and Recomputation

These two steps are often separated:

- **Invalidation:** marking cached results as potentially stale.
- **Recomputation:** actually recalculating the values when needed.

A runtime may invalidate immediately when a source changes but defer recomputation until a consumer requests the result (lazy evaluation). Another option is to recompute immediately after each change (eager evaluation). Lazy avoids computing dirty nodes that nobody reads; eager keeps results ready but can do extra work when updates arrive in rapid succession.

### 3.3. Why Must Topological Order Still Be Used?

Suppose UnitPrice changes. Subtotal must be computed before Discount and Taxable; Taxable must be computed before Tax and Total. If Total is computed before Tax updates, the result may use the stale value.

Incremental computation only reduces the number of nodes that must be computed. It **does not eliminate ordering dependencies** among the affected nodes.

## 4. Invalidation, Change Propagation, and Delta Update

These three techniques are related but distinct.

### 4.1. Invalidation-Based Recomputation

When an input changes, mark all descendants as dirty. Then recompute the dirty nodes from scratch based on the new dependency values.

For example: Quantity changes from 2 to 3, Subtotal becomes dirty and is recalculated as UnitPrice × 3; downstream dependent nodes are also recomputed.

The advantage is ease of reasoning, and it usually preserves the same semantics as full recomputation if the dependency graph is accurate. The disadvantage is that a descendant may still be recomputed even when its final output value does not change.

### 4.2. Change Propagation

Change propagation pushes changes through the graph node by node. When a node is recomputed:

1. Compare the new value with the old value.
2. If unchanged according to the defined semantics, propagation can stop along that branch.
3. If changed, notify downstream consumers and continue propagation.

For example, DiscountRate changes, but Subtotal = 0. The Discount value before and after remains 0. If the system detects that Discount did not change, it can skip recomputing nodes downstream of the discount branch, provided other dependencies also did not change and the comparison semantics are valid.

This requires clear equality rules. With floating-point numbers, bit-for-bit comparison may not reflect business semantics; decimal arithmetic, a tolerance, or a version/change token may be needed depending on the problem.

### 4.3. Delta Update

For some operations, there is no need to recompute an aggregate from all data. The result can be updated using the difference.

For example, a sum:

\[
Sum_{new}=Sum_{old}+\Delta
\]

If a record changes from 10 to 14:

\[
\Delta=14-10=4
\]

Thus, we only need to add 4 to the sum instead of reading and summing every record again.

For counting:

- Insert: increment count by 1.
- Delete: decrement count by 1.
- Update: if the record stays in the set, count is unchanged; if membership changes, apply -1 or +1.

Delta updates can be very efficient, but you must manage duplicates, event ordering, deletes, replays, and durable state. Not every operation has a simple delta; median, exact distinct count, or logic with global dependencies may require specialized data structures or broader recomputation.

### 4.4. Comparing the Three Approaches

| Approach | Work when input changes | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Full recomputation | Recompute the entire derived graph | Simple, easy to rebuild | Wastes resources on small changes |
| Invalidation + recomputation | Mark descendants dirty then recompute from scratch | Easy to apply to DAGs and caches | May recompute nodes whose output did not change |
| Change propagation / delta | Propagate changes or deltas through the graph | Can drastically reduce work | Requires update semantics, state, and exact delete/replay handling |

## 5. Cost Model and When Incremental Pays Off

Incremental computation is not free. It requires storing reverse dependencies, tracking versions, invalidation, synchronizing state, and potentially managing more metadata.

Let:

- A be the set of candidate affected nodes.
- c(v) be the cost of computing node v.
- C_detect be the cost of detecting changes and finding the affected set.
- C_state be the cost of storing/reading cache, versions, and dependency metadata.
- C_coord be the cost of coordination, synchronization, and commit.

Approximate incremental cost:

\[
C_{inc}=C_{detect}+C_{state}+C_{coord}+\sum_{v\in A}c(v)
\]

Incremental is beneficial when:

\[
C_{inc}<C_{full}
\]

You cannot compare node counts alone. A single node might execute a full table query or expensive model inference; many cheap nodes might still cost less. Both per-node computation cost and incremental state management overhead must be considered.

### 5.1. Example: Large Graph with Small Changes

Suppose a graph has 10,000 derived nodes. Each shipping fee update affects only one Total node for a single order. If computing the entire graph takes 2 seconds while invalidation and recomputing that node take 3 ms, incremental dramatically reduces latency and CPU.

However, if a shared source such as TaxPolicy changes and affects 9,500 nodes, incremental still has to compute nearly the whole graph, plus the overhead of finding the affected set. In that case, batch full recomputation or partitioning can be simpler and more efficient.

### 5.2. Affected Set Ratio

An intuitive metric:

\[
AffectedRatio=\frac{|A|}{|V_d|}
\]

A low ratio is usually a good signal for incremental, but it is not the sole decision criterion. For instance, an AffectedRatio = 0.01 where the affected nodes are extremely expensive can still be costly. Conversely, a ratio of 0.8 with very cheap nodes can sometimes still be acceptable.

### 5.3. Cases Where Full Recomputation Can Be Better

- Most sources change in a single batch.
- The dependency graph is small and each node is very cheap to compute.
- Most nodes are affected after each update.
- Dependency metadata is hard to store or changes continuously.
- A rebuild from authoritative data is needed after suspecting inconsistent cache/state.
- Full computation can vectorize or leverage bulk I/O better than many small updates.

A real-world system can select the strategy based on the size of the affected set: incremental when changes are small, full recompute when exceeding a benchmarked threshold.

## 6. Multi-Source Updates and Change Coalescing

If multiple sources change close together in time, recomputing after each individual change can repeat the same work.

For example:

```text
Update 1: UnitPrice changes -> dirty Subtotal, Discount, Taxable, Tax, Total
Update 2: Quantity changes  -> dirty Subtotal, Discount, Taxable, Tax, Total
Update 3: TaxRate changes   -> dirty Tax, Total
```

If recomputed immediately after every update, downstream nodes may run three times. If all three updates are grouped into one transaction/batch, we take the union of affected sets and compute each node at most once against the final snapshot:

\[
A(S)=A(UnitPrice)\cup A(Quantity)\cup A(TaxRate)
\]

### 6.1. Coalescing Updates

Coalescing merges multiple changes for the same source/key before recomputing. For example, a user drags a slider continuously, generating 50 values in 200 ms; the UI only needs to recompute using the final value after a debounce or animation frame rather than computing 50 times.

Coalescing is appropriate when:

- Only the latest state matters.
- Intermediate states do not need to be emitted downstream.
- Wait time can be bounded so latency does not degrade excessively.

It is unsuitable when every intermediate event carries business meaning, such as a transaction ledger or audit log that must record every change.

### 6.2. Transaction Boundaries and Snapshot Consistency

If an update modifies multiple related sources, downstream consumers should not observe a half-old, half-new state. Transactions/versions can be used:

1. Receive a group of source updates with inputVersion = n+1.
2. Compute the affected set for the entire group.
3. Compute derived nodes based on snapshot version n+1.
4. Commit results only when all required nodes complete.
5. Publish a new snapshot version.

This prevents Total from being computed using the new UnitPrice but the old TaxRate when both values belong to the same business change.

## 7. Dynamic Dependencies and Accurate Invalidation

Not every dependency graph is fixed. A node may depend on different nodes depending on data or runtime conditions.

For example:

```text
if customerType == "BUSINESS":
    tax = businessTaxPolicy(region)
else:
    tax = consumerTaxPolicy(region)
```

When customerType changes from BUSINESS to CONSUMER, the dependencies of tax also change. The runtime must update reverse dependencies:

- Remove the edge to businessTaxPolicy if no longer used.
- Add the edge to consumerTaxPolicy.
- Invalidate tax and its descendants.

If old dependencies are kept, a change in the business policy can trigger unnecessary invalidations; worse, a change in the consumer policy might fail to recompute tax because the necessary edge was never registered.

### 7.1. Dynamic Dependency Tracking

A common approach is to record which nodes are read while computing a derived node. When the tax node runs, the runtime collects the actual dependencies of that execution and replaces the old dependency set with the new one once the computation succeeds.

Dependency metadata must be updated atomically or by version so consumers never observe a graph in a half-old, half-new state.

### 7.2. Hidden Dependencies

A derived function might read environment variables, the current time, external files, configuration, or external services without declaring them in the graph. When a hidden source changes, the runtime does not know which nodes to invalidate.

For example, `calculateTax(amount)` reads `currentTaxRate` from a global singleton. If the tax rate changes without a corresponding source node or version dependency, the cache can become stale.

For incremental computation to be correct, every factor influencing the result must be represented as a dependency or included in the computation's key/version.

## 8. Insert, Update, and Delete in Incremental Computation

Incremental computation does not just handle new values. Data can be inserted, updated, or deleted.

### 8.1. Insert

When inserting a record, determine which aggregates/views the new record belongs to and apply the delta. For example, total revenue by store increases by the record's amount.

### 8.2. Update

If a record changes from an old value to a new value, the delta is usually:

\[
\Delta = NewValue - OldValue
\]

For conditional aggregates, membership must be evaluated before and after the update. If a record moves from store A to store B, it must be subtracted from aggregate A and added to aggregate B.

### 8.3. Delete

Delete requires information about the record's prior contribution. If only a tombstone containing the ID is received without the old value, the system must look up state/index to know how much to subtract from the aggregate.

For sum:

\[
Sum_{new}=Sum_{old}-DeletedValue
\]

For count, decrement by 1. For min/max, deleting the current extremum can force finding the new extremum from remaining elements; delta updates are not always O(1).

### 8.4. Duplicates and Replay

If an insert delta is applied twice, the sum can double. If a consumer retries after committing but before acknowledging, the system needs an idempotency key, event ID, offset, or transaction to avoid applying duplicate deltas.

For replayable sources, store checkpoints/versions and ensure each change is logically applied exactly once, or design appropriate idempotent/commutative operations.

## 9. Incremental Aggregation and Materialized Views

Incremental computation is especially useful for maintaining aggregated results over continuously changing data.

For example, an orders table and a materialized view of total revenue by storeId:

```sql
SELECT store_id, SUM(amount)
FROM orders
GROUP BY store_id;
```

If a new order arrives, it is unnecessary to rerun the query across the entire table. The view can be updated:

```text
store-1 total = old total + new order amount
```

If an order changes store or amount, apply a negative delta for the old value and a positive delta for the new value.

### 9.1. Change Logs and Change Data Capture

A database or event source can emit a change log containing inserts/updates/deletes. Consumers use those changes to update materialized state.

A useful change record typically includes:

- The modified entity/key.
- Operation type: insert, update, or delete.
- Before/after values or the required delta.
- Source version/sequence/offset.
- Event timestamp or commit timestamp.

If only the after-image is present, some computations can still update, while updates/deletes may need to read the old value from current state.

### 9.2. When Aggregations Are Not Easily Invertible

SUM and COUNT have simple deltas. MIN/MAX require finding the next element when deleting the extremum. Exact distinct count requires structures tracking membership and reference counts. Median requires ordered structures or may require recomputing a large portion of the data.

Therefore, "incremental" does not imply "every change costs O(1)." Cost depends on the operation, state structure, and type of change.

## 10. Correctness, Versioning, and Concurrency

Incremental computation must produce a result equivalent to recomputing from the same source snapshot. This is an important verification criterion:

\[
Result_{incremental}(S)=Result_{full}(S)
\]

given the same snapshot S, the same semantics, and the same configuration.

### 10.1. Snapshots and Versions

Each source update can increment a version. Derived nodes store the dependency versions they used. A cache entry is valid only if current versions match the recorded versions.

```text
Subtotal computed from UnitPrice@v8 and Quantity@v4
Tax computed from Taxable@v12 and TaxRate@v2
```

If TaxRate moves to v3, Tax must become dirty even if Taxable did not change.

### 10.2. Concurrent Updates

Two sources may change concurrently and both affect the same derived node. If two workers recompute the same node from different snapshots and commit without coordination, an older result can overwrite a newer result.

Common strategies:

- Serialize updates by key/partition.
- Use versions and compare-and-set on commit.
- Compute against an immutable snapshot and atomically publish the new snapshot.
- Use transactions or barriers for groups of updates requiring consistency.
- Cancel or discard computation results with a version older than the current version.

### 10.3. Purity and Side Effects

A derived computation should ideally be a pure function: same inputs produce the same outputs without side effects. During invalidation/retry, the runtime may run a node multiple times. If a node sends emails, charges money, or writes to external systems, recomputation can repeat side effects.

Separate:

- **Computation:** computes derived values and can be safely rerun.
- **Commit/effect:** performs side effects after the result is confirmed, with idempotency or transactions.

If a result depends on time, randomness, external service state, or external configuration, those factors must be included in versioned inputs or handled via an explicit snapshot boundary.

## 11. Java 17: Dependency Graph and Recomputing Affected Nodes

The example below implements a fixed dependency graph for order pricing. When ShippingFee changes, only Total is recomputed. When UnitPrice changes, downstream nodes in the pricing branch are marked dirty and computed in topological order.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;

public class IncrementalRecomputeDemo {
    enum Node {
        UNIT_PRICE, QUANTITY, DISCOUNT_RATE, TAX_RATE, SHIPPING_FEE,
        SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL
    }

    private static final EnumSet<Node> SOURCES = EnumSet.of(
        Node.UNIT_PRICE, Node.QUANTITY, Node.DISCOUNT_RATE,
        Node.TAX_RATE, Node.SHIPPING_FEE
    );

    private static final List<Node> TOPOLOGICAL_ORDER = List.of(
        Node.SUBTOTAL, Node.DISCOUNT, Node.TAXABLE, Node.TAX, Node.TOTAL
    );

    private final EnumMap<Node, Double> values = new EnumMap<>(Node.class);
    private final EnumMap<Node, EnumSet<Node>> dependents =
        new EnumMap<>(Node.class);
    private final EnumSet<Node> dirty = EnumSet.noneOf(Node.class);
    private final List<Node> lastRecomputed = new ArrayList<>();

    public IncrementalRecomputeDemo() {
        for (Node node : Node.values()) {
            dependents.put(node, EnumSet.noneOf(Node.class));
        }

        // Edges point from a dependency to the derived node that reads it.
        addEdge(Node.UNIT_PRICE, Node.SUBTOTAL);
        addEdge(Node.QUANTITY, Node.SUBTOTAL);
        addEdge(Node.SUBTOTAL, Node.DISCOUNT);
        addEdge(Node.DISCOUNT_RATE, Node.DISCOUNT);
        addEdge(Node.SUBTOTAL, Node.TAXABLE);
        addEdge(Node.DISCOUNT, Node.TAXABLE);
        addEdge(Node.TAXABLE, Node.TAX);
        addEdge(Node.TAX_RATE, Node.TAX);
        addEdge(Node.TAXABLE, Node.TOTAL);
        addEdge(Node.TAX, Node.TOTAL);
        addEdge(Node.SHIPPING_FEE, Node.TOTAL);
    }

    private void addEdge(Node dependency, Node derived) {
        dependents.get(dependency).add(derived);
    }

    public void setSource(Node node, double value) {
        if (!SOURCES.contains(node)) {
            throw new IllegalArgumentException("Not a source node: " + node);
        }
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("Source must be finite");
        }

        Double oldValue = values.put(node, value);
        if (oldValue == null || Double.compare(oldValue, value) != 0) {
            markDescendantsDirty(node);
        }
    }

    private void markDescendantsDirty(Node source) {
        var queue = new ArrayDeque<Node>();
        var visited = EnumSet.noneOf(Node.class);
        queue.add(source);

        while (!queue.isEmpty()) {
            Node current = queue.removeFirst();
            if (!visited.add(current)) {
                continue;
            }
            for (Node dependent : dependents.get(current)) {
                dirty.add(dependent);
                queue.addLast(dependent);
            }
        }
    }

    public void recompute() {
        lastRecomputed.clear();
        for (Node node : TOPOLOGICAL_ORDER) {
            if (dirty.remove(node)) {
                values.put(node, calculate(node));
                lastRecomputed.add(node);
            }
        }
    }

    private double calculate(Node node) {
        return switch (node) {
            case SUBTOTAL -> values.get(Node.UNIT_PRICE) * values.get(Node.QUANTITY);
            case DISCOUNT -> values.get(Node.SUBTOTAL) * values.get(Node.DISCOUNT_RATE);
            case TAXABLE -> values.get(Node.SUBTOTAL) - values.get(Node.DISCOUNT);
            case TAX -> values.get(Node.TAXABLE) * values.get(Node.TAX_RATE);
            case TOTAL -> values.get(Node.TAXABLE) + values.get(Node.TAX)
                    + values.get(Node.SHIPPING_FEE);
            default -> throw new IllegalArgumentException("Cannot derive source: " + node);
        };
    }

    public double value(Node node) {
        Double value = values.get(node);
        if (value == null) {
            throw new IllegalStateException("Node has not been computed: " + node);
        }
        return value;
    }

    public List<Node> lastRecomputed() {
        return List.copyOf(lastRecomputed);
    }

    public static void main(String[] args) {
        var graph = new IncrementalRecomputeDemo();
        graph.setSource(Node.UNIT_PRICE, 100.0);
        graph.setSource(Node.QUANTITY, 2.0);
        graph.setSource(Node.DISCOUNT_RATE, 0.10);
        graph.setSource(Node.TAX_RATE, 0.10);
        graph.setSource(Node.SHIPPING_FEE, 5.0);
        graph.recompute();
        System.out.println("Initial total = " + graph.value(Node.TOTAL));
        System.out.println("Computed = " + graph.lastRecomputed());

        graph.setSource(Node.SHIPPING_FEE, 8.0);
        graph.recompute();
        System.out.println("After shipping update = " + graph.value(Node.TOTAL));
        System.out.println("Recomputed = " + graph.lastRecomputed());

        graph.setSource(Node.UNIT_PRICE, 120.0);
        graph.recompute();
        System.out.println("After price update = " + graph.value(Node.TOTAL));
        System.out.println("Recomputed = " + graph.lastRecomputed());
    }
}
```

Run with JDK 17 or later:

```bash
javac IncrementalRecomputeDemo.java
java IncrementalRecomputeDemo
```

Key output to observe:

```text
Initial total = 203.0
Computed = [SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL]
After shipping update = 206.0
Recomputed = [TOTAL]
After price update = 245.6
Recomputed = [SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL]
```

The example uses invalidation-based recomputation: `markDescendantsDirty` traverses reverse dependencies; `recompute` runs only dirty nodes in topological order. If a source is reassigned the same value, the graph does not invalidate. It does not yet implement dynamic dependencies, concurrency, snapshot versions, or delta aggregation.

## 12. Verifying Incremental Against Full Recomputation

A strong testing approach uses full recomputation as a reference oracle. For the same input snapshot:

1. Compute the result via the full recomputation path.
2. Apply a sequence of source updates to the incremental runtime.
3. Compare all derived outputs published by the system.
4. Repeat with inserts, updates, deletes, multiple simultaneous source changes, and different event orders.

If results differ, check for:

- Missing reverse dependency edges.
- Unupdated dynamic dependencies.
- Invalidation missing downstream nodes.
- Recomputing in the wrong topological order.
- Caches using stale versions.
- Deletes not subtracting the exact old contribution.
- Deltas applied twice or out of order.
- Results computed from multiple inconsistent snapshots.

### 12.1. Property-Based and Randomized Testing

You can randomly generate small DAGs, source values, and update sequences. After each batch update, compare the incremental result against full recomputation. This helps catch cases where multiple sources affect the same node or graphs have converging branches.

With floating-point values, define a comparison tolerance. For monetary or data requiring decimal precision, use appropriate decimal/fixed-point types instead of comparing `double` values.

## 13. Observability and Operational Optimization

Useful metrics:

| Metric | Meaning |
| --- | --- |
| source_changes_total | Number of source updates |
| affected_nodes_per_update | Average number of nodes marked dirty per update |
| affected_ratio | Ratio of affected nodes to total derived nodes |
| recomputed_nodes_total | Number of nodes actually recomputed |
| recompute_duration_seconds | Recomputation duration per update/batch |
| invalidation_duration_seconds | Time spent finding and marking the affected set |
| cache_hit_ratio | Ratio of results that could be reused |
| stale_cache_rejected_total | Number of cache entries rejected due to version mismatch |
| full_rebuild_total | Number of fallbacks to full recomputation |
| incremental_fallback_total | Number of times incremental could not safely continue |

These are suggested metric names. Do not use unique `entityId` or `nodeId` values as unbounded-cardinality labels; use logs/traces to investigate a specific update.

### 13.1. Benchmark Scenarios

- A source changes and affects only one leaf.
- A root source affects nearly the entire graph.
- Multiple sources change in the same transaction.
- One very expensive node with a small affected set.
- A large update batch whose affected set exceeds the threshold.
- Dynamic dependencies changing frequently.
- Deletes removing an extremum or aggregate membership.
- Concurrent updates on the same key and different keys.
- Restart after invalidation is recorded but before recomputation commits.

Measure time spent detecting the affected set, recomputing nodes, committing, and waiting separately. Measuring only total time makes it hard to tell whether incremental overhead lies in dependency traversal, computation, or coordination.

## 14. Strategy Selection Process

1. **Model dependencies:** identify sources, derived nodes, edges, and hidden dependencies.
2. **Assess change frequency:** does each change affect a small part or most of the graph?
3. **Estimate costs:** node computation, traversal, cache/state, network, and commit costs.
4. **Choose the method:** full recomputation, invalidation/recompute, change propagation, or delta update.
5. **Choose eager/lazy:** compute immediately when sources change or wait until consumers request results.
6. **Define versions/snapshots:** ensure derived values use the same input version.
7. **Handle insert/update/delete:** define how deltas are applied and recovered on replay.
8. **Set fallback thresholds:** switch to full recomputation when the affected set or incremental cost becomes too large.
9. **Verify with an oracle:** compare incremental outputs with full outputs on the same snapshot.
10. **Monitor operations:** affected ratio, recompute duration, stale cache, backlog, and fallbacks.

## 15. Practice Exercises

### Exercise 1: Identify the Affected Set

Given the graph:

```text
A -> C -> E
B -> C
B -> D -> F
C -> F
```

1. If A changes, which derived nodes are affected?
2. If B changes, which nodes are affected?
3. If both A and B change in the same transaction, why should their affected sets be unioned before recomputing?

### Exercise 2: Cost Comparison

A graph has 5,000 derived nodes. Full recomputation takes 400 ms. A typical update affects 20 nodes; invalidation traversal and commit take 4 ms, and computing those 20 nodes takes 12 ms.

1. Estimate the total incremental cost.
2. Compare it with full recomputation.
3. If another update affects 4,800 nodes with similar per-node costs, should incremental be used by default?

### Exercise 3: Change Propagation

Discount = Subtotal × DiscountRate. Subtotal = 0. Discount rate changes from 10% to 20%.

1. Does the value of Discount change?
2. If the runtime compares outputs and sees no change, can propagation stop along this branch?
3. What conditions must hold for stopping safely?

### Exercise 4: Delta Update with Delete

A materialized view stores total revenue per store. A record at store A with amount 500 is deleted.

1. What delta applies to store A's aggregate?
2. If only a tombstone containing `orderId` is received, what information does the system need to update correctly?
3. Why can applying the same delete event twice corrupt the aggregate?

### Exercise 5: Dynamic Dependencies

A Tax node depends on BusinessPolicy when the customer is a business, and ConsumerPolicy when the customer is an individual. The customer changes type.

1. Why can invalidating descendants using only the old graph be insufficient?
2. What metadata must the runtime update?
3. When should the new dependency set be committed?

### Exercise 6: Versioning and Concurrency

Worker 1 computes Total from source version 10 but finishes slowly. Worker 2 has already computed and committed Total from source version 11.

1. Why must Worker 1 not be allowed to overwrite the version 11 result?
2. Name two ways to prevent stale commits.
3. Why does snapshot consistency matter when multiple sources change together?

### Exercise 7: Choosing Full vs. Incremental

Recommend a strategy for each scenario:

1. A small table with 50 rows where all rows usually change together.
2. A 1-million-node graph where each update typically affects only 3 nodes.
3. A nationwide tax policy changes and affects almost all orders.
4. A dashboard aggregate receiving thousands of inserts/updates/deletes per second.

### Reference Answers

- **Exercise 1:** A affects C, then E and F; B affects C, D, then E via C and F via both C and D; union the two affected sets so each node is marked/computed only once per transaction.
- **Exercise 2:** Incremental takes roughly 4 + 12 = 16 ms, significantly faster than 400 ms. With 4,800 nodes, computation alone approaches full cost plus traversal/commit overhead; benchmark and consider switching to full recomputation.
- **Exercise 3:** Discount remains 0. Propagation can stop if output equality matches semantics, other dependencies are unchanged, and downstream depends only on Discount's value rather than whether the rate/version changed. If downstream requires rate audit/version metadata, changes must still be propagated.
- **Exercise 4:** The delta is -500. You need the old amount and old storeId (or a state lookup by orderId). Applying delete twice subtracts 1,000 unless an event ID/version or idempotency mechanism prevents it.
- **Exercise 5:** The old graph may still have an edge to the old policy and lack an edge to the new policy. Update forward/reverse dependencies according to the actual branch, invalidate Tax and its descendants, and atomically commit the new dependency set after the new computation succeeds.
- **Exercise 6:** Worker 1 holds a stale snapshot and could overwrite newer results. Use version checks/compare-and-set or atomically publish snapshots only if the version is still current; serializing updates per key is another option. Multiple sources need the same snapshot to avoid mixing old and new values.
- **Exercise 7:** (1) Full recomputation is simple; (2) Incremental recomputation fits well; (3) Batch full recompute per partition may work better since the affected set is nearly everything; (4) Delta update/materialized view maintenance fits if the aggregate supports deltas, along with deduplication, ordering, and checkpointing.

## Summary

Full recomputation recalculates every derived node and is suitable when the graph is small, changes are widespread, or a rebuild from the authoritative source is needed. Incremental computation follows the dependency graph to invalidate and recompute only potentially affected parts; change propagation can stop when outputs do not change, while delta updates directly apply differences for suitable operations. Benefits depend on the affected set size and per-node cost, but must account for dependency, cache, version, and coordination overhead. To keep results accurate, every influencing dependency must be declared, updates must use consistent snapshots, deletes/replays must have clear semantics, and stale computations must never overwrite newer versions. A well-designed system can combine incremental updates for small changes with full recomputation when changes are broad or recovery is required.
