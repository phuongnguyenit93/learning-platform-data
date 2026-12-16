# Propagating Deltas Through Nodes

In a dataflow graph, when inputs change, the system can compute the difference instead of rerunning the entire computation. This lesson presents how to represent and propagate deltas through dependent nodes.

For example, a pipeline has processed one million transactions to compute revenue by region. When one new transaction arrives, rescanning the entire dataset just to add one amount is wasteful. If the pipeline maintains appropriate state, it only needs to propagate the new contribution through relevant nodes. When a transaction is canceled or modified, the pipeline can emit a negative delta to retract the old contribution and then emit a positive delta for the new value.

That is **incremental computation**. In the **DATAFLOW_PROGRAMMING** module, this technique ties into dependency graphs, stateful operators, stream composition, distributed processing, and recoverability. This lesson focuses on how to represent deltas and propagate them node by node so that incremental results remain equivalent to recomputing from the entire dataset.

## 1. From Full Recomputation to Computing Changes

Let the current dataset be R and the desired computation be function F(R). When input changes from R to R', the direct computation is:

\[
Result_{\text{new}} = F(R')
\]

Incremental computation finds the change ΔR and an update operation such that:

\[
F(R') = F(R) \oplus \Delta F
\]

Where R is the data before the change, R' is the data after the change, ΔR describes additions/deletions/modifications, ΔF is the output change, and \(\oplus\) is the operator that combines the delta with the current result.

```mermaid
flowchart LR
    A["Prior input R"] --> F["Compute F(R)"]
    B["Input delta"] --> D["Compute delta operator"]
    F --> O["Current result"]
    D --> O
    O --> N["New result"]
```

| Computation approach | Work on change | Typical cost |
| --- | --- | --- |
| Full recomputation | Recompute F over all of R' | Scales with input dataset size |
| Incremental computation | Compute ΔF from ΔR and required state | Typically scales with delta size and affected state |

Incremental computation is useful when data is large, each change affects only a small fraction, results require continuous updates, or full recomputation is very expensive. It may not pay off if each change affects nearly the entire dataset or if maintaining state costs more than recomputing.

## 2. Representing Deltas with Signed Weights

A general representation treats data as a **multiset** (bag), where each element has a weight. Deltas are elements paired with weight changes:

- Positive weight: adds occurrences of the element.
- Negative weight: retracts occurrences of the element.
- Zero weight: produces no change.

For example:

```text
Delta:
  (+1, Sale("north", 100))
  (+1, Sale("south", 250))
  (-1, Sale("north", 100))
```

The delta above means adding a sale of 100 in the north region, adding a sale of 250 in south, and then retracting one occurrence of the 100 sale in north. If the same record appears twice, the weight can be +2 or -2 rather than listing two identical lines.

### Insert, Delete, and Update

| Business change | Delta |
| --- | --- |
| Insert record x | +x |
| Delete record x | -x |
| Update x to y | -x then +y |
| Unchanged | Emit no delta |

For example, a transaction's amount changes from 100 to 130:

```text
-1 * Sale("north", 100)
+1 * Sale("north", 130)
```

Downstream operators do not need to know this came from a database UPDATE statement. They receive two signed changes: retract the old contribution and insert the new contribution.

If only the new element is emitted without retracting the old value, aggregates retain both contributions. After changing a transaction from 100 to 130, the sum would increase by 130 instead of only 30. Negative deltas enable correcting accumulated results without recomputing over the entire dataset.

To retract an element, the operator must be able to identify the element or old contribution. Identity can be an event ID, primary key, full tuple, or source-provided handle. If the record content was overwritten without keeping the old value, the system may be unable to produce an accurate retraction.

## 3. Propagating Deltas Through a Dependency Graph

Each node in the graph can support two operations: computing the initial result from inputs and state; and subsequently receiving input deltas, reading necessary state, emitting output deltas, and updating state.

Example graph computing revenue by region:

```mermaid
flowchart LR
    S["Transaction source"] --> M["Map: region, amount"]
    M --> F["Filter: amount > 0"]
    F --> A["Aggregate: sum by region"]
    A --> O["Revenue output"]
```

When the source emits a transaction delta:

1. Source emits a new transaction or retraction.
2. Map transforms the transaction delta into a contribution delta.
3. Filter decides whether the delta satisfies the predicate.
4. Aggregate adds or subtracts the contribution from per-region state.
5. Output emits the change in total revenue.

### Stateless and Stateful Nodes

**Stateless nodes** can transform deltas independently element by element. For example, mapping a transaction to a contribution:

\[
\Delta Map(R) = Map(\Delta R)
\]

**Stateful nodes** require state to compute accurate deltas. For instance, an aggregate must know the current total per region:

\[
total'_{region} = total_{region} + \Delta total_{region}
\]

Some operators such as join, distinct, top-k, or min/max must retain more than a scalar to handle retracted elements properly.

### Deltas Propagate Along Edges

If a node has multiple downstream consumers, deltas can be sent along all dependent edges. Each consumer maintains its own state and update rules. The system must attach an epoch/transaction ID or sequence to determine which deltas belong to the same logical update, especially when multiple branches must coordinate.

Do not assume delta propagation guarantees exactly-once delivery automatically. Networks can retry, workers can restart, and an edge may retransmit data. Identification, checkpointing, and idempotency mechanisms remain essential.

## 4. Deltas Through Fundamental Transformations

### Map

Map applies a transformation function to each element. If the input delta contains element x with weight w, the output delta contains f(x) with the same weight:

\[
\Delta Map = \{(f(x),w)\mid(x,w)\in\Delta R\}
\]

For example:

```text
+1 * Sale("north", 100)
        |
        v
+1 * RevenueContribution("north", 100)
```

If map is non-injective (multiple inputs produce the same output), output weights must be summed. Two distinct transactions that both map to contribution (north, 100) produce multiplicity +2.

A map used for delta propagation must be stable and deterministic: the same versioned input must produce the same output. If the transformation depends on mutable configuration or lookup data, the operator needs versioned lookups or saved old outputs to emit exact retractions when inputs are updated or deleted.

### Filter

Filter passes through only deltas of elements satisfying the predicate:

\[
\Delta Filter_p(R) = Filter_p(\Delta R)
\]

If an element is rejected by the filter on insert, it produces no output. If the element is later edited to satisfy the condition, the new version is inserted into the output. If an element previously passed through the filter is deleted or edited to no longer match, the filter must emit a corresponding retraction.

```text
Input:  +1 * Sale("north", -10)
Rule:   amount > 0
Output: empty

Input:  +1 * Sale("north", 100)
Rule:   amount > 0
Output: +1 * Sale("north", 100)

Later delete:
Input:  -1 * Sale("north", 100)
Output: -1 * Sale("north", 100)
```

### Union, Projection, and Distinct

The union of two weighted multisets accepts deltas from both branches and sums the weights of identical elements:

\[
\Delta Union(A,B)=\Delta A+\Delta B
\]

If an element is retracted from one branch while still existing in the other, the combined multiplicity may remain positive. Downstream must work with the summed weight rather than assuming a retraction on one input means the element disappears completely.

Projection selects a subset of fields from a tuple. It behaves like map but can cause multiple distinct tuples to collapse into the same output tuple; weights must be summed properly.

Distinct is more complex than a simple filter. It emits an element only when its multiplicity transitions from 0 to positive and emits a retraction only when multiplicity transitions from positive to 0. If multiplicity drops from 3 to 2, the element remains in the distinct set, so no change is emitted.

## 5. Deltas Through Joins

Join is an important operation because its output depends on both inputs. Suppose two relations R and S are joined on a key. After both change:

\[
R'=R+\Delta R,\qquad S'=S+\Delta S
\]

The new result is:

\[
R'\Join S' =
(R+\Delta R)\Join(S+\Delta S)
\]

Expanding:

\[
R'\Join S' =
R\Join S
+\Delta R\Join S
+R\Join\Delta S
+\Delta R\Join\Delta S
\]

Therefore, the exact output delta is:

\[
\boxed{
\Delta(R\Join S)=
\Delta R\Join S+
R\Join\Delta S+
\Delta R\Join\Delta S
}
\]

The three terms represent:

- Delta in R matched against the current state of S;
- Current state of R matched against delta in S;
- New delta in R matched against new delta in S.

The final term is needed when both inputs change in the same epoch/transaction and deltas are computed relative to the old snapshot. If the system applies each delta sequentially and updates the opposite state after each step, the cross-term can be captured through the subsequent update; the processing protocol must ensure nothing is missed or double-counted.

### Customer and Order Join Example

Relation R is customers, S is orders:

```text
Customers:
  (C1, "An")

Orders:
  (O1, C1, 500)

Join result:
  (C1, "An", O1, 500)
```

If order O2 is added for C1, the order delta joins with customer state to produce one output tuple. If customer C1's name changes from An to Bình, the system must retract the old joined tuples and emit new joined tuples for every order currently belonging to C1. This requires the join to retain or look up orders associated with key C1.

If customer C1 is deleted, the corresponding joined tuples must be retracted. One cannot simply delete a row in the customers table and ignore previously emitted join outputs.

### Join State and Indexes

To avoid scanning the entire input on every delta, joins usually maintain state indexed by the join key:

- R[key] holds tuples from side R with that key;
- S[key] holds tuples from side S with that key;
- When receiving a delta on R, only look up matching tuples in S[key];
- When receiving a delta on S, only look up matching tuples in R[key].

If keys have high cardinality, state/indexes can consume significant memory. If a key is very hot, one partition can become a bottleneck. TTL or cleanup should be used when semantics allow, and state must be checkpointed alongside input progress.

## 6. Deltas Through Aggregates

Aggregates can often be updated quickly if the aggregation has sufficient state to combine deltas.

### Count and Sum

For count, each element with weight w contributes w:

\[
count' = count + \sum_i w_i
\]

For sum, if an element carries value v:

\[
sum' = sum + \sum_i w_i v_i
\]

Example of total revenue by region:

```text
Prior state:
  north -> 1000

Delta:
  +1 * Sale("north", 200)
  -1 * Sale("north", 50)

New state:
  north -> 1000 + 200 - 50 = 1150
```

There is no need to rescan all transactions for north; the aggregate simply applies the changed contributions.

### Average

Average cannot be updated accurately merely by adding a delta to the current average. At least the sum and count must be retained:

\[
avg = \frac{sum}{count}
\]

Upon receiving a delta:

\[
sum' = sum + \sum_i w_i v_i
\]

\[
count' = count + \sum_i w_i
\]

Then recompute average from sum' and count'. If count' equals 0, the output must be defined as empty/null or a no-data state.

### Min, Max, and Distinct Count

Min/max are harder than sum. If the largest element is deleted, storing only the current max is insufficient to determine the next value. The operator needs to maintain a multiset with frequencies, an ordered index, a heap supporting deletion, or an equivalent structure.

Distinct count also requires tracking the multiplicity of each value. When receiving -1 for a value, decrement the distinct count only if that value's multiplicity drops from 1 to 0.

| Aggregate | Minimum state typically needed | Applicable delta |
| --- | --- | --- |
| Count | Count | Add total weight |
| Sum | Current sum | Add weight times value |
| Average | Sum and count | Update both then divide |
| Min/Max | Frequencies or ordered structure | Output changes only when boundary element is inserted/deleted |
| Distinct count | Multiplicity per value | Count 0↔positive transitions |

## 7. Signed Deltas in a Java Operator

A simple data type can represent a change via payload and weight:

```java
public record Delta<T>(T value, long weight) {
    public Delta {
        if (weight == 0) {
            throw new IllegalArgumentException("Zero weight is not a change");
        }
    }
}

record Sale(String region, long amount) {}

record RevenueContribution(String region, long amount) {}
```

The Java blocks are standalone snippets; when placing them into a project, put each public top-level type in its corresponding file or drop `public` if combining into one file.

The map operator preserves weight:

```java
import java.util.function.Function;

public final class DeltaMap {
    public static <A, B> Delta<B> map(
        Delta<A> input,
        Function<A, B> mapper
    ) {
        return new Delta<>(mapper.apply(input.value()), input.weight());
    }
}
```

Filter emits a delta only if the payload satisfies the predicate:

```java
import java.util.Optional;
import java.util.function.Predicate;

public final class DeltaFilter {
    public static <T> Optional<Delta<T>> filter(
        Delta<T> input,
        Predicate<T> predicate
    ) {
        return predicate.test(input.value())
            ? Optional.of(input)
            : Optional.empty();
    }
}
```

Aggregate sum by region:

```java
import java.util.HashMap;
import java.util.Map;

public final class RevenueByRegion {
    private final Map<String, Long> totalByRegion = new HashMap<>();

    // Assumes the operator serializes calls to apply.
    public void apply(Delta<RevenueContribution> delta) {
        RevenueContribution contribution = delta.value();
        long signedAmount = Math.multiplyExact(
            delta.weight(), contribution.amount()
        );
        totalByRegion.merge(
            contribution.region(), signedAmount, Math::addExact
        );
    }

    public long total(String region) {
        return totalByRegion.getOrDefault(region, 0L);
    }
}
```

Example composing the operators:

```java
RevenueByRegion revenueState = new RevenueByRegion();
Sale sale = new Sale("north", 200);
Delta<Sale> sourceDelta = new Delta<>(sale, 1);

Delta<RevenueContribution> mapped = DeltaMap.map(
    sourceDelta,
    value -> new RevenueContribution(value.region(), value.amount())
);

DeltaFilter.filter(mapped, value -> value.amount() > 0)
    .ifPresent(revenueState::apply);
```

If the transaction is canceled, the source emits the same payload with weight -1. If the transaction is modified from 200 to 250, the source emits two deltas: -1 for the old `Sale` and +1 for the new `Sale`. Filter must apply the predicate consistently to both the insert and the retraction of the same data version.

This code is an in-process example with sequential calls. It does not yet include checkpointing, deduplication, epoch coordination, or state distribution; those components must be added in a real runtime.

## 8. Retractions and Updates When Conditions Change

A retraction is a negative delta used to withdraw a previously emitted contribution. It occurs when a record is deleted or edited, when a join/filter condition no longer holds, or when a provisional result is replaced by a newer result.

### Retractions Must Follow the Dependency Path That Produced the Output

Suppose a filter passes only transactions with positive amounts. Transaction A with amount 100 passed through the filter and contributed to the sum. Later, the transaction is updated to -10:

```text
Old value: Sale("north", 100)  -> was forwarded
New value: Sale("north", -10)  -> fails filter

Input delta:
  -1 * Sale("north", 100)
  +1 * Sale("north", -10)

Filter output delta:
  -1 * Sale("north", 100)
```

The filter emits only the retraction of the old value because the new value fails the predicate. If the operator looked only at the new value and forgot the old retraction, total revenue would still include 100.

### Retraction and Keyed Updates

For tables with primary keys, an update usually needs the previous version. It can be represented as:

```text
Before:
  key=O-10, status=PENDING, amount=100

After:
  key=O-10, status=PAID, amount=120

Delta:
  -1 * (O-10, PENDING, 100)
  +1 * (O-10, PAID, 120)
```

If downstream only needs the latest state, a keyed and versioned upsert can be used instead of maintaining a full multiset. However, if downstream computes sums, joins, or history, retracting the old version is usually required to maintain accurate results.

### Not Every Output Supports Retraction

Some sinks only support append-only writes. Once a result is emitted, the sink cannot delete or modify old rows. Options include emitting keyed/versioned correction records, emitting signed deltas, writing outputs to a primary-key upsert table, or routing late corrections to a separate reconciliation process.

The sink contract must clearly state whether output consists of replacement snapshots, signed deltas, or adjustment events. Otherwise, consumers might mistakenly sum snapshots like deltas or treat negative deltas as new business records.

## 9. Epochs, Ordering, and Delta Consistency

In a multi-branch graph, related deltas can arrive at different times. For instance, one transaction simultaneously updates the customer relation, the order relation, and total revenue. If an operator emits intermediate output mid-way, downstream consumers may temporarily observe an inconsistent state.

One way to organize this is grouping changes belonging to the same logical update into an **epoch** or transaction:

```mermaid
flowchart TD
    E["Epoch e: source changes"] --> A["Operator A"]
    E --> B["Operator B"]
    A --> C["Join / aggregate"]
    B --> C
    C --> D["Commit output for epoch e"]
```

An epoch specifies which set of deltas must be processed together. An operator can collect epoch `e` deltas across inputs, update state under a consistency protocol, compute full contributions from all branches, emit outputs tagged with epoch `e`, and then commit or checkpoint progress. Frameworks may use transaction IDs, batch IDs, checkpoint barriers, or logical timestamps instead of the term epoch.

### Delta Application Order

For sum aggregates, adding deltas is usually associative, so application order does not affect the final result provided none are dropped or duplicated. For state-machine state like order statuses, order can matter:

```text
PENDING -> PAID -> SHIPPED
```

If `SHIPPED` arrives before `PAID`, the operator may reject or buffer the event for later processing. States cannot simply be summed arithmetically; sequence/version numbers and state transition rules are required.

### Deltas Can Arrive Out of Order

Every delta should carry sufficient metadata to verify order and provenance: event ID/change ID, entity key, source partition and offset/sequence, epoch/transaction ID, before/after versions, and business timestamp if ordering relies on event time.

If version 8 arrives before version 7, the operator must know whether it can apply version 8 immediately or wait/reconcile version 7. The policy depends on whether deltas are independent additive terms or replacing state updates.

## 10. Incremental Computation and Differential Dataflow

Incremental computation is the broad idea: maintaining results by updating from input changes. **Differential dataflow** is a specific family of techniques/models using weighted collections, deltas, and logical timestamps to propagate changes through graphs, including iterative computations.

Common ideas include:

- Data is represented as collections with multiplicities or weights;
- Changes are represented as signed differences;
- Operators maintain the state necessary to update outputs;
- Logical timestamps/epochs track the progress of changes;
- Frontiers or progress signals indicate when a set of changes is ready to finalize;
- Feedback/iteration loops can repeat until no new deltas remain.

### Why Are Logical Timestamps Useful?

In an iterative computation, the same key can change across multiple rounds. A logical timestamp can represent:

```text
(epoch=12, iteration=0)
(epoch=12, iteration=1)
(epoch=12, iteration=2)
```

This is a conceptual description; actual timestamp formats depend on the framework. It allows the runtime to distinguish which loop iteration a change belongs to and determine when a frontier has advanced past all necessary work.

### When Are Incremental Loops Needed?

A graph reachability problem can start from a set of source vertices and iterate:

1. From known vertices, find outgoing edges;
2. Emit new vertices not yet in the result set;
3. Feed new vertices as input to the next iteration;
4. Stop when an iteration produces no further deltas.

If every iteration rescans the entire graph, costs can be very high. If only the frontier/new deltas are propagated, each iteration focuses on newly discovered parts. Visited state is needed to deduplicate and terminate when deltas are empty.

Not every loop converges. If transformations continuously generate new changes or have uncontrolled cycles, iteration limits, cycle detection, or convergence proofs are needed.

## 11. End-to-End Example: Updating Regional Revenue

Suppose a source emits transaction events containing ID, region, and amount. The pipeline must maintain total revenue by region and emit only changes:

```mermaid
flowchart LR
    S["CDC / transaction events"] --> V["Validate + normalize"]
    V --> F["Filter eligible sales"]
    F --> G["Delta aggregate by region"]
    G --> O["Upsert / delta sink"]
```

Initially:

```text
State:
  north = 1000
  south = 500
```

Source receives a new transaction:

```text
Delta input:
  +1 * Sale(id=TX-9, region=north, amount=200)

Delta aggregate:
  +200 for north

New state:
  north = 1200
  south = 500
```

Later, transaction TX-9 is edited from 200 to 250:

```text
Delta input:
  -1 * Sale(id=TX-9, region=north, amount=200)
  +1 * Sale(id=TX-9, region=north, amount=250)

Delta aggregate:
  -200 + 250 = +50 for north

New state:
  north = 1250
  south = 500
```

If the transaction is canceled:

```text
Delta input:
  -1 * Sale(id=TX-9, region=north, amount=250)

Delta aggregate:
  -250 for north

New state:
  north = 1000
  south = 500
```

The pipeline updates only the affected portion. For accurate results, the source must emit adequate before-images for retractions or provide change records with both old and new values; the aggregate must maintain per-region state; the sink must support upserts or signed deltas; and event IDs/offsets must be managed so retries do not double-count.

## 12. State, Checkpointing, and Recovery

Delta operators typically need state to compute subsequent changes. If a worker fails after updating state but before sending output, or after sending output before checkpointing, the system can end up uncertain whether a delta was applied.

A consistent checkpoint must coordinate:

- Current state of each operator;
- Offsets or sequences consumed from sources;
- Pending deltas or in-flight channel data if required by the runtime;
- Open epochs/transactions;
- Commit progress of the sink or corresponding transactions.

```mermaid
flowchart TD
    A["Source offset"] --> C["Consistent checkpoint"]
    B["Operator delta state"] --> C
    D["Pending epoch / channel state"] --> C
    C --> P["Durable snapshot"]
    P --> R["Restore and replay"]
```

If only aggregate state is restored while the source replays already-applied deltas, totals can be double-counted. If the source offset advances ahead of state, some deltas can be skipped. Checkpoint barriers, transactional sinks, idempotent writes, or equivalent commit protocols are required to coordinate state and outputs.

### Replay and Idempotency

One way to prevent duplicate application is tracking processed event IDs or sequences. Watermarks/offsets of source partitions can be stored alongside state checkpoints. For sinks supporting upserts, use stable keys and versions so retries do not create extra rows.

Do not rely solely on timestamps for deduplication if two valid events can share the same timestamp. Identity must uniquely reflect the event per the source contract.

## 13. When Does Delta Propagation Not Pay Off?

Incremental computation has its own costs:

- Must maintain state, indexes, or contribution history;
- Must emit retractions when old data changes;
- Joins can produce output deltas much larger than input deltas;
- A single change can propagate to many downstream nodes;
- Checkpointing and migrations must persist large state;
- Debugging is harder because current output depends on the prior sequence of deltas.

Full recomputation may be more suitable when datasets are small, changes frequently affect most data, computations are hard to update incrementally, or the cost of storing state and handling retractions exceeds rescanning.

A practical strategy is frequent incremental updates combined with periodic full recomputation for reconciliation or fixing accumulated drift. Both results must be compared at the same snapshot/epoch to avoid comparing different points in time.

## 14. Testing Delta Correctness

An important test compares incremental results with full recomputation:

\[
Incremental(F,R,\Delta R)
\stackrel{?}{=}F(R+\Delta R)
\]

For each scenario, construct initial data R, compute the result, apply a sequence of deltas to obtain R', and compare the incremental state/output with recomputing from R'.

| Test case | What to verify |
| --- | --- |
| Insert an element | Positive delta increases output accurately |
| Delete an element | Negative delta retracts old contribution accurately |
| Update a record | Old retraction and new insertion produce accurate results |
| Filter predicate flips false to true | Output is added when new version satisfies condition |
| Filter predicate flips true to false | Old output is retracted |
| Single-sided join change | Delta joins with opposite side's state |
| Two-sided join change in same epoch | Cross-term is neither missed nor double-counted |
| Distinct multiplicity 2 to 1 | Element remains in distinct output |
| Distinct multiplicity 1 to 0 | Distinct output emits retraction |
| Duplicate delta/replay | State does not apply change twice |
| Out-of-order delta | Version/sequence policy handles it properly |
| Worker restart | Checkpoint and replay reconstruct exact result |
| Weight/sum overflow | Errors are detected or suitable numeric types are used |

Property-based testing can generate random sequences of inserts/updates/deletes and compare incremental results against a reference computation. This is an effective way to catch retraction, multiplicity, and ordering bugs that fixed examples might miss.

## 15. Observability and Operations

Metrics to track:

- Input/output delta counts per operator and edge;
- Ratio of positive/negative deltas;
- Delta size relative to current input size;
- Fan-out of a delta and number of output tuples generated;
- State size, index size, and active key count;
- Epoch processing latency and time spent waiting for all inputs;
- Mismatched retractions, negative multiplicities, or version gaps;
- Retries, duplicates, replays, and checkpoint duration;
- Sink commit latency and count of corrections/revisions emitted.

If a small delta generates millions of output tuples, a join or fan-out may be a bottleneck. If negative deltas spike, check source corrections, duplicate retractions, or update logic. If state grows continuously even after data expires, TTL/compaction or cleanup is needed.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Emitting only new value on update | Aggregates retain old contribution | Emit old retraction and new insertion |
| Not keeping identity/old value | Cannot retract emitted outputs | Store before-image, event ID, or keyed index |
| Omitting join cross-term when both sides change in same epoch | Missing tuples formed from two new deltas | Use full delta join formula or proper sequential protocol |
| Min/max storing only current scalar | Cannot find next value when extremum is deleted | Keep multiset/frequencies or ordered index |
| Distinct treating every retraction as output deletion | Loses elements still having positive multiplicity | Track multiplicity |
| Non-idempotent delta retries | State added/subtracted multiple times | Event ID, sequence, checkpoint, and dedup |
| Sink does not understand retractions | Old results not corrected or double-counted | Define output as delta, upsert, or revision |
| Desynchronized epochs across multiple inputs | Downstream sees invalid intermediate states | Transaction/epoch barriers and explicit commits |
| Unbounded state retention | Memory/checkpoint growth | TTL, compaction, and semantic cleanup |
| Using incremental for global changes | Deltas propagate too broadly, high overhead | Measure cost and consider full recomputation |

## 17. Self-Check Exercises

**Question 1.** A record with value 100 is updated to 130. What signed deltas should be emitted?

*Answer:* -1 for the old version 100 and +1 for the new version 130. A sum aggregate increases by a net 30.

**Question 2.** Why must a filter emit a retraction when an element that previously satisfied the predicate is updated to no longer satisfy it?

*Answer:* Because the old output was already forwarded earlier. Without retracting it, downstream retains the old contribution.

**Question 3.** Both inputs R and S change within one epoch. Why does the delta join include the term ΔR join ΔS?

*Answer:* Because new tuples can be formed from a new tuple in R and a new tuple in S; omitting the cross-term misses those results when both deltas are evaluated against the old snapshot.

**Question 4.** What state must an average aggregate retain to update accurately?

*Answer:* Sum and count. Average is recalculated as sum/count after applying deltas.

**Question 5.** A value with multiplicity 3 in a distinct operator receives a -1 delta. Should a retraction be emitted?

*Answer:* No. Multiplicity becomes 2, so the element still exists in the distinct result.

**Question 6.** A worker updated its aggregate state before crashing without committing output. What mechanism prevents lost or duplicated deltas?

*Answer:* Consistent checkpoints coordinating operator state and source progress, combined with transactional/idempotent sinks or a replay protocol with event IDs/sequences.

## Takeaways

**Delta propagation** pushes changes through the graph instead of recomputing everything. Positive weights represent inserts, negative weights represent retractions; updates usually retract the old version and insert the new version. Map and filter can transform deltas directly, while join, distinct, min/max, and aggregates need state to compute accurate changes.

For a reliable incremental pipeline, preserve necessary identities and before-images, handle join cross-terms, synchronize deltas within the same epoch, clearly define sink output/retraction semantics, and coordinate checkpoints with source progress. Test by comparing incremental results against full recomputation on the same snapshot. Incremental computation is truly effective only when delta and state overhead is smaller than the benefit of avoiding full recomputation.
