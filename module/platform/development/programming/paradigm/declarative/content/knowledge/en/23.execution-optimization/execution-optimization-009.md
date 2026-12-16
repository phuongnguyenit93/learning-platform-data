# Incremental Optimization When Input Data Changes

In many declarative systems, results are derived from a dataset and a set of rules. When data changes, the simplest approach is recomputing everything from scratch. That approach is easy to understand and usually correct, yet can be wasteful when only a tiny fraction of input changes while most results remain valid.

Incremental optimization (incremental computation/maintenance) aims to compute only the changed part based on existing results. The engine tracks dependency relationships between inputs and outputs, identifies which parts are affected, and updates only those parts. A spreadsheet recalculates only cells depending on the edited cell; a build tool re-runs only tasks whose inputs changed; a database can maintain materialized views via deltas rather than re-querying entire tables.

This mindset fits declarative programming naturally because programs specify relationships or desired results while the engine manages updates when inputs shift. However, reusing results is safe only when the engine knows all dependencies, computation semantics, data versions, and side effects. Missing a single dependency can leave stale results in place silently without raising an error.

## 1. Full recomputation vs. incremental computation

Suppose an invoice has line items. Each line has quantity and unitPrice; the invoice has subtotal, discount, tax, and total.

A full computation might specify:

~~~text
subtotal = SUM(line.quantity * line.unitPrice)
discount = discountPolicy(subtotal, customer)
tax = taxPolicy(subtotal - discount, address)
total = subtotal - discount + tax
~~~

If the user changes only one line's quantity, full computation iterates every line again, then recalculates discount, tax, and total. An incremental approach only needs to:

1. Identify the modified line item.
2. Compute the subtotal difference caused by that line.
3. Update subtotal.
4. Re-evaluate discount and tax if they depend on subtotal.
5. Update total.

The final result must match full computation on the same data snapshot. Incremental optimization reduces the work performed; it must never change the specification's meaning.

## 2. Deltas represent changes in data or results

Rather than looking solely at new values, incremental computation typically models changes as deltas:

- A record inserted.
- A record deleted.
- A field updated from an old value to a new value.
- An element added to or removed from a collection.
- A configuration parameter or rule changed.

For instance, a line item's quantity changes from 2 to 5, with unitPrice 100,000:

~~~text
oldLineTotal = 2 * 100000 = 200000
newLineTotal = 5 * 100000 = 500000
deltaSubtotal = newLineTotal - oldLineTotal = 300000
~~~

If the prior subtotal was 1,200,000, the new subtotal is 1,500,000. The engine updates using deltaSubtotal instead of scanning every line item.

Deltas are not always numbers. For collections, a delta may be sets of added/removed records; for ASTs, added or replaced nodes; for configurations, keys with updated values.

## 3. Dependency graphs show what needs recomputation

The engine can model computations as a dependency graph:

~~~text
line.quantity ──┐
                ├──> line.total ──┐
line.unitPrice ─┘                 |
                                  v
                             invoice.subtotal
                                  |
                  ┌───────────────┴──────────────┐
                  v                              v
             discount                       taxableBase
                                                 |
                                                 v
                                                tax

invoice.subtotal ─────┐
discount ─────────────┼──> invoice.total
tax ─────────────────┘
~~~

When line.quantity changes, the engine follows dependency edges to find affected downstream nodes. Nodes off the dependency path keep their existing results.

The graph can be constructed statically from expressions, query plans, or build configs, or tracked dynamically as the engine observes runtime dependencies. Either way, the dependency graph must reflect every piece of data capable of influencing the output.

## 4. Dirty marking and recomputation

A common strategy marks affected nodes as dirty:

1. Receive input changes.
2. Find nodes directly depending on those inputs.
3. Mark downstream nodes as dirty.
4. When results are requested, re-evaluate dirty nodes in dependency order.
5. Store new outputs and mark nodes clean.

If a node has multiple dependencies, it can recompute only when required dependencies hold compatible versions. The engine must never compute a node by accidentally mixing new outputs with stale inputs.

Dirty marking can happen eagerly upon input edits or lazily when results are queried. Lazy recomputation batches multiple changes naturally; eager recomputation keeps results ready immediately yet may perform wasted intermediate work.

## 5. Invalidation and recomputation are two separate steps

Invalidation answers: is the stored result still valid? Recomputation answers: if invalid, how do we compute the new result?

A cache can invalidate an entry when a dependency changes without knowing how to apply a delta. Once invalidated, the next read recomputes from scratch.

An incremental engine tracks both dependency graphs and delta algorithms to update locally. Thus:

- Cache invalidation is necessary to prevent serving stale results.
- Incremental recomputation reduces work once a result is known to be affected.
- Without accurate invalidation, incremental algorithms risk returning stale outputs.

TTLs or expiration timers do not substitute for dependency tracking. TTL merely caps cache age; it does not prove data stayed valid during that window.

## 6. Result reuse requires complete dependencies

A computation may depend on far more than arguments visible at the call site:

- File or record contents.
- Schema versions.
- Function/plugin versions.
- Configurations and feature flags.
- Locale, timezone, or clock.
- Principal/tenant and access permissions.
- Environment variables or operating system.
- Backend dialect and capabilities.

If any dependency is omitted, cache keys or invalidation graphs fail to reflect all conditions shaping the result. For example, a query plan cached solely by query text without schema version becomes invalid after a migration.

Principle: reuse computation only when every input affecting semantics has been identified, keyed, and version-checked.

## 7. Snapshots and versions keep results consistent

Suppose a query reads tables A and B. While the query runs, another transaction updates B. If the engine reads old A and new B without a consistent snapshot, the result may correspond to no valid database state.

Incremental maintenance must know which version each delta belongs to:

~~~text
Snapshot version 40
  A@40, B@40 -> View@40

Changes:
  A@41, B@41

Apply delta 40 -> 41
  View@41
~~~

Deltas must apply in exact order against the matching base version. If a delta is missed or duplicated, the engine must detect gaps/duplicates and recover from an appropriate snapshot or checkpoint.

In databases, transaction isolation, commit logs, or change data capture supply consistency boundaries. In build systems, input and output fingerprints play the role of data snapshots.

## 8. Incremental computation example in Java

A simple sum can update via deltas:

~~~java
final class RunningTotal {
    private BigDecimal total;

    RunningTotal(BigDecimal initialTotal) {
        this.total = initialTotal;
    }

    void replace(BigDecimal oldValue, BigDecimal newValue) {
        total = total.subtract(oldValue).add(newValue);
    }

    BigDecimal value() {
        return total;
    }
}
~~~

If a line item changes from 200,000 to 500,000, calling replace with both values adjusts the total by the difference. This snippet illustrates a stateful accumulator; it assumes oldValue accurately matches the previous contribution and each change event applies once.

In real applications, manage event IDs/versions to prevent duplicate delta application, handle concurrency, and commit base data mutations alongside accumulators consistently. Without those guarantees, incremental sums can drift from full computation.

## 9. Idempotency and delta application ordering

A delta is typically non-idempotent:

~~~text
total = total + 300000
~~~

Applying it twice inflates the total by 600,000. Engines therefore need one of these safeguards:

- Give every change a unique ID and deduplicate.
- Tag deltas with version sequences and apply only if the previous version matches.
- Commit delta application and processed state in a single transaction.
- Use an event log with offsets/checkpoints to track progress.

If delta version 42 arrives before version 41, the engine must buffer, reject, or rebuild per policy. Never apply out of order arbitrarily: addition commutes, yet many state updates do not.

## 10. Incremental builds: re-running only tasks with changed inputs

Build tools are a classic example of incremental computation. Each task declares inputs and outputs:

~~~text
source files + compiler options
              |
              v
          compileJava
              |
              v
          class files
              |
              v
             jar
~~~

If only one Java file changes, the build engine identifies affected compile tasks and compiles only what is necessary according to compiler capabilities. Packaging tasks depend on compile outputs and may re-run; independent tasks like license checks stay untouched.

To make this work, tasks must declare completely:

- Input files and relevant contents.
- Properties/options affecting outputs.
- Toolchain and plugin versions.
- Output files/directories.
- Task or project dependencies.

If a task reads an undeclared config file, the build tool may mark the task up-to-date even though its real output ought to change. That is a correctness bug from missing dependencies, not merely a performance issue.

## 11. Up-to-date checking vs. build cache

Two mechanisms often work together yet differ:

- **Up-to-date checking:** compares a task's input/output snapshots in the current workspace to decide whether to re-run.
- **Build cache:** retrieves outputs already produced by an equivalent run with the same input fingerprint, possibly in another workspace or machine.

A task can be up-to-date locally without fetching from a remote cache. Conversely, a task may not be up-to-date in the current workspace yet restore matching outputs from a build cache.

Caching is safe only when tasks are deterministic over declared inputs, outputs are fully managed, and there are no hidden side effects. Tasks that deploy or send emails must never be treated as pure cacheable tasks to skip arbitrarily.

## 12. Memoization at the expression level

Memoization caches a computation's result keyed by input:

~~~text
f(x) -> result
cache[x] = result
~~~

When f is called again with the same x, the engine reuses the stored result. When f is pure and deterministic, this is usually a safe optimization.

However, the key must include every dependency. If f(x) also reads locale, schema version, or principal, keying solely on x is incomplete and risks serving wrong results across contexts.

Memoization also differs from incremental computation:

- Memoization reuses results for identical inputs.
- Incremental computation updates prior results when inputs change, typically via deltas or partial recomputation.

Both can combine: memoize unchanged nodes and incrementally recompute nodes depending on modified inputs.

## 13. Incremental view maintenance in databases

Materialized views pre-store query results for fast reads. When source tables change, the database can update the view using deltas instead of re-running the entire query.

Example:

~~~sql
CREATE MATERIALIZED VIEW customer_totals AS
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
GROUP BY customer_id;
~~~

When a new order arrives, the view adds to that customer's total_amount. If amount changes from 100 to 150, the delta is +50. If an order is deleted, the delta is -old_amount.

For a SUM aggregate, incremental maintenance is straightforward if the engine knows old/new values and group keys. COUNT also increments/decrements with row inserts/deletes.

Not all database materialized views support automatic incremental refresh for every query. Support varies by DBMS, view type, and query shape; some support only full refreshes or require dedicated change logs/features.

## 14. How are deltas combined for joins?

For relations A and B, consider view A ⋈ B. If only A changes, output deltas come from added/deleted rows of A joined with current B. If both A and B change within one batch, their deltas also interact.

Under join and bag semantics, one representation when both sides mutate is:

~~~text
Δ(A ⋈ B) =
    (ΔA ⋈ B)
  + (A ⋈ ΔB)
  + (ΔA ⋈ ΔB)
~~~

where addition combines contributions under the delta model; deletions may carry negative weights in signed-multiset systems. Exact formulas depend on how old/new snapshots and batch updates are defined, but the key point is pairing each side's change with the matching state of the other side.

Omitting ΔA ⋈ ΔB when both sides update simultaneously can miss row pairs formed by two newly inserted records in the same batch.

## 15. COUNT, SUM, AVG, MIN, and MAX have different maintenance costs

| Aggregate | Row insert | Row delete |
|---|---|---|
| COUNT | Increment by 1 | Decrement by 1 |
| SUM | Add value | Subtract value |
| AVG | Update sum and count | Update sum and count |
| MIN | Compare with current min | May need to find new min if min deleted |
| MAX | Compare with current max | May need to find new max if max deleted |

To maintain AVG, do not store only the average itself. Store sum and count:

~~~text
avg = sum / count
~~~

On insert/delete, update sum and count then recompute avg; if count hits 0, drop the group or mark avg null/empty per view contract. For MIN/MAX, deleting the current extreme requires an auxiliary structure like an ordered index or multiset to locate the next extreme.

Aggregates like COUNT DISTINCT or percentiles can require larger state and specialized algorithms. Incremental maintenance is not automatically cheap; evaluate state storage and update costs.

## 16. Deletions are harder than insertions in some computations

Many computations are monotonic under insertions alone: results only expand without retracting prior conclusions. Deletions invalidate conclusions that previously held.

Examples:

- COUNT and SUM shrink on deletion.
- MIN may need to search for the next smallest element.
- NOT EXISTS can flip to true when the final matching record is deleted.
- DISTINCT may need reference counts to track whether a value still appears elsewhere.
- Top-N may need the next candidate after deleting a top element.

An engine optimized solely for insertions may mishandle deletions. Delta contracts must cover inserts, deletes, and updates (often modeled as delete-old + insert-new). If an update alters a group key or join key, the engine must retract the contribution from the old group/relation and add it to the new one.

## 17. Non-monotonic queries need careful state and invalidation

Consider a query like:

~~~sql
SELECT customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.id
);
~~~

Inserting an order removes that customer from the view. Deleting a customer's final order brings the customer back. Changes can flip conclusions.

The engine must track existence or match counts per customer. Remembering only "this customer currently has no orders" without tracking orders changes leaves the view stale.

In logic rules, negation and aggregation typically demand stratification, dependency layering, or explicit recomputation strategies. Not every rule can update solely by adding new conclusions.

## 18. Reactive systems and spreadsheets

Spreadsheets offer an intuitive picture:

~~~text
A1 = 10
B1 = 20
C1 = A1 + B1
D1 = C1 * 2
~~~

When A1 changes from 10 to 15, the engine marks C1 and D1 dirty and recalculates them along the dependency graph. Cells independent of A1 stay untouched.

Reactive systems apply the same concept using signals, observables, or derived state. When a source signal changes, subscribers or derived computations are notified.

Key points to manage:

- Subscriptions must be disposed when no longer needed.
- Dynamic dependencies must update when conditional branches switch.
- Rapid successive edits can be batched/coalesced.
- Notification order and consistency models must be explicit.
- Side effects should not live inside derived computations that can re-run.

## 19. Dynamic dependencies and conditional branches

A computation may depend on one of two sources depending on a condition:

~~~text
result =
  if mode == "A"
  then sourceA.value
  else sourceB.value
~~~

When mode is A, active dependencies are mode and sourceA.value. If mode switches to B, the engine must:

1. Unregister the unused dependency on sourceA.value.
2. Register the dependency on sourceB.value.
3. Recompute result.

If the engine retains only dependencies seen on the first run, later changes to sourceB fail to trigger updates. Conversely, keeping every dependency ever touched without pruning causes excessive recomputation.

Dynamic dependencies must be collected during evaluation or modeled explicitly in the AST. When the dependency set shifts, cache entries must update alongside outputs.

## 20. Batching and coalescing multiple changes

If a user edits 10 fields in quick succession, the engine need not recompute after every keystroke. Changes can coalesce within a transaction or event-loop tick:

~~~text
Changes:
  quantity: 2 -> 3
  unitPrice: 100 -> 120
  discountRate: 5% -> 10%

Coalesce changes
       |
       v
Compute affected subgraph once
       |
       v
Publish consistent result
~~~

Batching cuts duplicate work and prevents exposing half-updated intermediate states. It does increase latency before new results surface, so engines must pick consistency/latency trade-offs suited to the use case.

In database transactions, committed edits group at commit boundaries. In reactive UIs, edits coalesce within one event-loop tick. In streaming data, micro-batches can group by time window or event count.

## 21. When should you do a full recomputation?

Incremental maintenance carries overhead:

- Tracking dependencies and versions.
- Storing intermediate state.
- Processing deltas and deduplication.
- Managing invalidation.
- Synchronizing concurrent writers.
- Recovering from lost events or caches.

When most inputs change, incremental overhead can exceed full recomputation. A practical engine may choose:

- Incremental when deltas are small and state is trustworthy.
- Partition recompute when edits concentrate in one partition.
- Full recompute when deltas are huge, dependencies are missing, or checkpoints are invalid.

You can track a change ratio:

~~~text
changeRatio = affectedInputSize / totalInputSize
~~~

Thresholds for switching strategies must rest on benchmarks and cost models, not a fixed ratio across all workloads.

Crucially, full recompute is an indispensable correctness fallback. When the engine cannot prove incremental state valid, recomputing from a trusted snapshot is far safer than continuing to patch suspect state.

## 22. Query plan reuse vs. incremental result maintenance

Database query optimizers cache and reuse execution plans when query shapes and metadata align. That does not mean query results are maintained incrementally.

Distinguish:

- **Plan reuse:** reusing the execution plan for equivalent queries.
- **Result cache:** reusing computed results while cache keys and invalidations remain valid.
- **Incremental view maintenance:** updating persisted results from source data deltas.
- **Adaptive optimization:** adjusting execution choices based on runtime observations like actual cardinalities.

A query can reuse a cached plan yet still scan all required data fresh. A materialized view can update incrementally even if the plan reading the view never changes.

## 23. Shifting statistics can make cached plans suboptimal

Even when query text and schema stay constant, data distributions evolve. For example, status PAID used to cover 1% of rows yet grows to 90% after a migration. An old plan using an index lookup may cease to be optimal.

Optimizers must account for:

- Statistics freshness.
- Cardinality and selectivity.
- Index and partition changes.
- Parameter values or parameter sensitivity.
- Backend versions and configurations.

Plan caches need invalidation or revalidation policies when key metadata shifts. Reusing an old plan may remain correct yet run far slower; after schema or capability changes, cached plans can become outright invalid and must be evicted.

## 24. Incremental optimization in desired-state reconciliation

A desired-state controller reads desired state and observed state, then computes the diff:

~~~text
Desired:
  replicas = 4
  image = v2

Observed:
  replicas = 4
  image = v1

Diff:
  update image to v2
~~~

The controller only updates the image if replica count already matches. After applying, the next reconcile loop re-compares desired and observed states.

Reconciliation must be idempotent: when observed already matches desired, subsequent runs emit no changes. Inter-resource dependencies must be explicit—for instance, ensuring secrets/configs exist before workloads mount them.

If desired state changes mid-reconcile, the controller needs versions or generations to know which revision it is applying. Never mark a newer generation complete after reconciling only an older generation.

## 25. Consistency under concurrent updates

Suppose two workers concurrently update subtotal:

~~~text
Initial subtotal = 100
Worker A delta = +20
Worker B delta = +30
~~~

If both read 100 and write 120 and 130, one update is lost. The true result must be 150.

Mitigations:

- Serialize updates through a single writer.
- Use atomic increments in storage.
- Use optimistic locking/versions with transaction retries.
- Partition state by key so each partition has a sequential event stream.
- Use an append-only event log and materialize sequentially by offset.

Incremental computation does not automatically solve concurrency. It requires a consistency model protecting against lost updates, duplicate deltas, and out-of-order events.

## 26. Side effects must not re-run like derived values

Derived computations may re-evaluate whenever dependencies shift. Placing side effects inside them:

~~~text
derivedResult = computeTotal(order)
  and sendEmail("total changed")
~~~

can resend emails on every recomputation, even when the output did not change or a computation retried.

Separate them instead:

1. Pure computation yields the derived value.
2. Compare new output against old output.
3. Emit a domain event only on meaningful state transitions.
4. Persist event/outbox inside the appropriate transaction.
5. Publisher dispatches external side effects with idempotency/deduplication.

An incremental engine can re-evaluate nodes freely, yet must never treat every re-evaluation as a business event. Attach side effects to meaningful transitions protected against duplicates.

## 27. Error propagation and recovery of incremental state

If a node fails during recomputation, downstream nodes must not keep using partial new outputs or mix old and new outputs without clear semantics.

Common policies:

- Retain prior output marked stale/error so callers never mistake it for current.
- Mark all downstream nodes dirty/error.
- Retry if failures are transient and operations are pure.
- Recompute from checkpoints or snapshots if a delta gap occurs.
- Fall back to full recomputation when incremental state cannot be trusted.

If a delta goes missing, you cannot simply wait for the next delta and carry on normally. Detect sequence gaps via versions/offsets and rebuild or replay from the source of truth.

## 28. Testing incremental computation with full computation as oracle

A strong testing strategy compares incremental results against full recomputation:

~~~text
Initial input
    |
    +--> Full compute --------> Expected result
    |
    +--> Incremental engine
             |
             v
        Apply sequence of deltas
             |
             v
          Actual result

Assert Expected == Actual
~~~

Across every sequence of edits, compare both results on identical snapshots. This is differential testing: full computation serves as the reference oracle.

Cases to cover:

- Inserts, deletes, and updates.
- Changes to key/group/join fields.
- Changes to unrelated fields.
- Multiple deltas in one batch.
- Duplicate, missing, or out-of-order deltas.
- Dynamic dependencies switching branches.
- Schema/function version upgrades.
- Mid-recomputation node failures.
- Concurrent writers and retries.
- Cache invalidation across restarts.

## 29. Property-based testing for delta rules

Properties worth asserting:

- Applying a delta sequence vs. full recomputation produces identical results.
- Merging two delta batches matches applying them sequentially when semantics allow.
- Modifying inputs outside the dependency set leaves outputs unchanged.
- Applying the same event ID twice does not double state updates if deduplication is required.
- Rebuilding from a snapshot matches incremental state prior to rebuild.
- Repeated reconciliation when desired state is unchanged creates no new side effects.

Not all delta operations commute or associate. Property tests must mirror true operator semantics rather than assuming arbitrary algebraic laws.

## 30. Benchmarks must include tracking overhead

Comparing incremental vs. full recomputation requires measuring:

- Delta ingestion and normalization time.
- Dependency graph maintenance cost.
- Number of nodes invalidated/recomputed.
- Memory consumed by caches and intermediate state.
- Throughput under sustained streams of edits.
- End-to-end propagation latency from input change to updated output.
- Checkpoint, replay, and recovery costs.
- Full-recompute fallback cost.

Incremental excels when edits are small, dependencies are stable, and outputs update locally. Full recompute can win when datasets are tiny, changes are widespread, or dependency tracking is expensive.

Never benchmark only a tiny delta on a huge dataset. Test varied change ratios, bursty workloads, deletions, skew, and concurrency.

## 31. Observing incremental engines in production

Useful metrics:

- Input changes and deltas applied.
- Dirty nodes, recomputations, and cache hits.
- Invalidations and full-recompute fallbacks.
- Delta lag or event offset lag.
- Version gaps, duplicate events, and replay counts.
- Propagation time from source edit to derived output.
- Memory usage of dependency graphs and materialized state.
- Recomputation errors and recovery events.
- Output staleness duration.

Logs and traces should carry snapshot/version, computation ID, node ID, and trace ID. Avoid high-cardinality raw payloads or sensitive data in metric labels.

Systems must distinguish current, stale, partial, and failed outputs. If dashboards show stale values without surfacing staleness status, operators can misread the data.

## 32. Common design mistakes

- Caching results without tracking complete dependencies.
- Treating TTL as a correctness guarantee.
- Confusing plan reuse with incremental result maintenance.
- Supporting inserts while neglecting deletes or updates in delta designs.
- Failing to version deltas and snapshots.
- Applying duplicate or out-of-order events.
- Failing to update dynamic dependencies when conditional branches shift.
- Serving old outputs without flagging staleness after recomputation errors.
- Reusing plans across schema or capability changes.
- Placing side effects inside re-evaluatable derived computations.
- Lacking a full-recompute fallback when incremental state loses integrity.
- Neglecting consistency under concurrent writers.
- Benchmarking only tiny-delta cases while ignoring broad-change workloads.

## 33. Incremental optimization design checklist

Before deploying incremental computation, verify:

1. Which outputs derive from which inputs and contexts?
2. Is the dependency graph complete and versioned?
3. How do deltas represent inserts, deletes, updates, and config/schema changes?
4. Are duplicate, out-of-order, and missing deltas handled?
5. Which snapshot/checkpoint acts as the source of truth?
6. Which nodes update via deltas and which require recomputation?
7. Do aggregates, joins, NOT EXISTS, DISTINCT, and top-N preserve incremental semantics?
8. Are dynamic dependencies added/removed when branches switch?
9. How are stale/failed outputs flagged when recomputation errors occur?
10. How are concurrent writers serialized, versioned, or deduplicated?
11. Are side effects isolated from derived computations?
12. When does execution fall back to full recomputation?
13. Do cache keys include schema, function, policy, and backend versions?
14. Are there differential/property tests against full recomputation?
15. Do benchmarks test varied change ratios, deletions, bursts, and concurrency?
16. Do metrics track lag, invalidations, recomputations, and fallbacks?

Incremental optimization lets engines update only affected outputs when data changes. Doing it right requires complete dependency tracking, versioned deltas, accurate insert/delete/update semantics, and synchronized recomputations. Caching, memoization, incremental builds, materialized views, and desired-state reconciliation share the idea of reusing work while holding distinct contracts. When incremental state becomes untrustworthy or local patching exceeds full-recompute cost, full recomputation remains the essential safety net for correctness.
