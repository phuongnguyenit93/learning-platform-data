# Monotonicity When Adding Input Facts

## 1. Why care about monotonicity?

In declarative systems, programs typically describe facts and rules so the engine can derive results. Input data can grow over time: a new order is recorded, a new graph edge appears, a late event arrives, or a record is synced from another system.

When adding data, an important question arises: **do previously derived conclusions remain true and stay in the result?** If adding facts never retracts earlier conclusions, the computation is monotonic. If a new fact can make an old conclusion vanish or change, the computation is non-monotonic.

This property affects how rule engines, SQL queries, event stream processing, incremental updates, and distributed systems are designed. It helps predict whether results can be grown incrementally or require retraction, coordination, or confirmation that data is complete.

## 2. Formal definition

Let `D` be the set of input facts and `Q(D)` be the set of conclusions derived by a query or program from `D`.

A query `Q` is monotonic if for any two data states `D` and `D'` satisfying `D ⊆ D'`, we always have:

\[
Q(D) \subseteq Q(D')
\]

In other words, when only adding facts, every existing conclusion remains in the result; the system may only find additional new conclusions.

For example:

```text
D  = { parent(mai, an) }
Q(D) = { ancestor(mai, an) }

D' = { parent(mai, an), parent(an, binh) }
Q(D') = { ancestor(mai, an), ancestor(an, binh), ancestor(mai, binh) }
```

We have `D ⊆ D'` and `Q(D) ⊆ Q(D')`. The conclusion `ancestor(mai, an)` is not retracted when more parent facts are added.

A non-monotonic query can violate the subset relation:

```text
D  = { person(mai) }
Q(D) = { eligible(mai) }

D' = { person(mai), blocked(mai) }
Q(D') = { }
```

When `blocked(mai)` is added, the conclusion `eligible(mai)` disappears. Therefore, the query is non-monotonic.

### Monotonicity depends on how inputs and outputs are defined

The definition above assumes:

- Inputs grow strictly by adding facts; no facts are deleted or mutated.
- Outputs are compared under the chosen inclusion order, typically sets of facts.
- Rule semantics and data scope do not change between evaluations.

If the system allows deleting facts, mutating values, changing schemas, or altering policies, outputs can shrink even for programs that are monotonic under an append-only model. Monotonicity does not mean outputs are invariant under arbitrary changes; it characterizes a specific kind of input growth.

## 3. Positive rules in Datalog are generally monotonic

Datalog represents knowledge with facts and rules. A positive rule uses only positive relations in its conditions, without negation or absence checks.

For example:

```prolog
parent(mai, an).
parent(an, binh).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).
```

The two rules state:

1. If X is a parent of Y then X is an ancestor of Y.
2. If X is a parent of Y and Y is an ancestor of Z then X is an ancestor of Z.

When a `parent` fact is added, the engine can derive additional `ancestor` relations. Previously proved ancestry relations remain true in the expanded knowledge base.

Constructs that generally preserve monotonicity under set semantics include:

- **Selection:** filtering facts by conditions depending solely on existing facts.
- **Projection:** selecting a subset of attributes of a fact.
- **Join:** combining facts with matching keys or attributes.
- **Union:** merging results.
- **Existential query:** concluding that a matching fact or inference path exists.
- **Positive recursion:** repeatedly applying positive rules to discover additional conclusions.

For instance, if edges are only added to a graph, the set of vertices reachable from a source vertex only grows. With new edges, the engine may find additional paths and reachable vertices; previously known paths are never lost just because new edges appear.

## 4. Why does positive recursion remain monotonic?

Recursive rules can be viewed as a transformation over a set of facts. The engine starts from known facts, applies rules to generate new facts, and repeats until no new facts arise.

For a positive Datalog program, the immediate consequence operator is monotonic: as input facts grow, derivable facts never shrink. Iteration converges toward the least fixed point of the rule system.

```text
Initial facts
    |
    v
Apply positive rules
    |
    v
Add newly derived facts
    |
    v
No new facts? ---- No ----> Repeat
    |
   Yes
    v
Fixed point: inference result
```

With a finite data domain and classical Datalog without function symbols generating infinitely many new values, the number of derivable facts is finite so iteration terminates. If language extensions allow unbounded term or value generation, termination must be analyzed separately.

The fixed point describes the result of evaluating the current database. When new facts arrive, the engine can resume inference to expand the results. If the system supports incremental maintenance, it does not necessarily have to recompute everything from scratch.

## 5. Example: graph path queries

Suppose we have edge facts:

```prolog
edge(a, b).
edge(b, c).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- edge(X, Y), reachable(Y, Z).
```

Initially the engine derives:

```text
reachable(a, b)
reachable(b, c)
reachable(a, c)
```

If `edge(c, d)` is added, the results gain:

```text
reachable(c, d)
reachable(b, d)
reachable(a, d)
```

The old relations remain. This is a classic example of a monotonic positive recursive query.

Monotonicity is helpful in problems such as:

- Finding all reachable nodes in a graph.
- Deriving ancestry, dependency, or hierarchical relations.
- Computing sets of authorized users from positive grant relations.
- Propagating labels or attributes across edges.
- Aggregating knowledge from multiple append-only fact sources.

## 6. Negation and absence checks break monotonicity

A rule with negation typically asks that some fact **does not exist**:

```prolog
eligible(X) :- person(X), not blocked(X).
```

The rule states that X is eligible if X is a person and there is no `blocked(X)` fact.

With current data:

```prolog
person(mai).
```

the engine can derive `eligible(mai)`. However, when another source sends:

```prolog
blocked(mai).
```

the conclusion `eligible(mai)` must be retracted. Adding input caused the output to shrink, so the query is non-monotonic.

### Negation under the closed-world assumption

Many rule systems use the closed-world assumption: if a fact cannot be found in the knowledge base under consideration, the system treats it as false within that knowledge base's scope.

This assumption is useful when data is considered complete for a specific scope and point in time. For instance, the list of blocked employees has been completely synchronized for the current business day. If `blocked(user)` is absent, the system can treat that user as unblocked in that snapshot.

In systems receiving continuous events, not finding a fact may simply mean the event has not arrived yet. If the system concludes too early, a late-arriving event can invalidate the earlier conclusion.

### Negation as failure in Prolog

In Prolog, `\+ Goal` is typically understood as negation as failure: if `Goal` fails, the negation succeeds. This differs from classical logical negation with explicit proof that the opposite proposition holds.

For example, `\+ blocked(mai)` may succeed because the engine does not currently find `blocked(mai)`. If that fact is loaded later, the query may yield a different answer. Therefore, understand data scope and fact-loading order when using negation as failure.

## 7. Closed-world and open-world lead to different conclusions

These two assumptions answer the question: when a fact is missing, what are we permitted to conclude?

| Assumption | When a fact is not found | Common context |
| --- | --- | --- |
| Closed-world | Treated as false within a knowledge base considered complete | Business DB with defined snapshots and scope |
| Open-world | Unknown; other sources may exist or data may not have arrived yet | Knowledge graphs, multi-source integration, incomplete knowledge |

For example, if `hasLicense(mai)` is absent:

- Under closed-world, the system may treat Mai as lacking a license in the synchronized catalog.
- Under open-world, the system only knows there is no evidence yet of Mai's license.

This is a critical business distinction. "No evidence yet" does not always mean "confirmed absent". When granting permissions, declining transactions, or making safety decisions, define explicitly how the unknown state is handled.

## 8. Stratified negation establishes evaluation order

Some Datalog systems support stratified negation. The idea is partitioning rules into strata so that any relation negated in a rule has already been completely computed in a lower stratum before higher strata use the negated result.

For example:

```prolog
person(mai).
person(an).
blocked(an).

eligible(X) :- person(X), not blocked(X).
```

The engine can compute `person` and `blocked` first, then compute `eligible` by excluding anyone appearing in `blocked`.

Stratification avoids cyclic negation dependencies that cause contradictions or lack stable semantics in simple models. It yields deterministic results for a given database snapshot if the program is stratifiable.

However, **stratification does not make a negated query monotonic with respect to input data**. If `blocked(mai)` is later added, `eligible(mai)` in the new snapshot must still disappear. Stratification resolves how to evaluate a single data state; it does not guarantee results only grow as data is added.

## 9. Aggregation: not every count is non-monotonic

Aggregation often changes results when more data arrives, yet you must distinguish how the aggregate is used and how outputs are compared.

Suppose we group orders by customer and count orders:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
```

When an order is added, a customer's `order_count` can change from 2 to 3. Viewing the result as a set of tuples, `(customer, 2)` disappears and `(customer, 3)` appears. Under standard tuple-set inclusion, this aggregate query is non-monotonic.

Yet a threshold query:

```sql
SELECT customer_id
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 3;
```

With append-only order inputs, a customer who has already reached at least 3 orders will not lose threshold status just because more orders arrive. Under the semantics of the set of qualifying customers, this query is monotonic.

Other examples:

| Expression | When adding data | Typical property |
| --- | --- | --- |
| `COUNT(*) >= 3` | Once true, count does not decrease | Monotonic under append-only rows |
| `COUNT(*) = 3` | Adding a fourth row makes condition false | Non-monotonic |
| `NOT EXISTS (...)` | Adding a matching row can remove conclusion | Non-monotonic |
| `SUM(amount)` returning value | Sum can change; with negative numbers can rise or fall | Non-monotonic under ordinary tuple sets |
| `MAX(amount)` returning value | Maximum can change when a larger row arrives | Non-monotonic under ordinary tuple sets |

If value domains and output orderings are defined differently, an aggregate may be monotonic with respect to a specific ordering. Therefore, whenever calling a computation monotonic, state the ordering relations on inputs and outputs.

## 10. Query constructs that are typically non-monotonic

Beyond negation and aggregates, several other constructs can cause earlier results to disappear when data is added:

### Difference and EXCEPT

A query fetching customers without orders:

```sql
SELECT customer_id FROM customers
EXCEPT
SELECT customer_id FROM orders;
```

When an order is added for a customer, that customer ID is removed from the result. This is set difference and is therefore non-monotonic in order data.

### NOT EXISTS

```sql
SELECT c.customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

A customer initially lacking orders appears in the result. When their first order is added, that conclusion disappears.

### LEFT OUTER JOIN

A left-side row with no matching right-side row appears with NULL-padded right-side columns. When a matching right-side row is added, the earlier NULL-extended row disappears and is replaced by the joined row. Since the old tuple vanishes, the result is non-monotonic under standard tuple sets.

### Top-k and LIMIT

```sql
SELECT product_id, score
FROM product_scores
ORDER BY score DESC
FETCH FIRST 5 ROWS ONLY;
```

When a product with a higher score is added, a product previously in the top 5 can be pushed out. Top-k results are non-monotonic in the returned item set.

### Condition negation and exact thresholds

Conditions such as "no violations", "no newer record", or "exactly 3 members" can all be invalidated by additional data. Identify every conclusion that relies on absence or dataset completeness.

## 11. SQL can contain both monotonic and non-monotonic parts

Do not classify all of SQL as monotonic or non-monotonic. The property belongs to specific queries, data semantics, and how results are compared.

Positive queries are generally monotonic under set semantics:

```sql
-- Adding orders can add rows to the result
SELECT order_id, customer_id
FROM orders
WHERE status = 'PAID';

-- Adding matching relations can add joined rows
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

The following queries are typically non-monotonic:

```sql
-- Conclusion based on absence
SELECT c.id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM orders o WHERE o.customer_id = c.id
);

-- Result constrained by ranking
SELECT order_id
FROM orders
ORDER BY created_at DESC
FETCH FIRST 10 ROWS ONLY;
```

SQL defaults to bag (multiset) semantics, meaning tuple multiplicity is significant. When assessing monotonicity, specify the inclusion relation for multisets or analyze under set semantics if reasoning about sets of facts. `DISTINCT`, duplicate elimination, aggregates, and other operators can change how results compare.

## 12. Monotonicity and incremental updates

If a query is monotonic, the system can update results in an append-only manner. When a new fact arrives, the engine computes new conclusions triggered by that fact and merges them with existing results.

For example, with a positive reachability query, when edge `c → d` is added, the system only needs to find new paths arising from this edge and already-known paths. An incremental engine can avoid recomputing the entire graph.

With non-monotonic queries, incremental maintenance is harder. The system may need to:

- Delete or invalidate old conclusions.
- Recompute affected groups or result regions.
- Maintain support counts (proof multiplicities) for each conclusion.
- Track dependencies to know which conclusions a new fact alters.
- Wait until data for a scope is known to be complete before concluding absence.

For example, if `eligible(mai)` was derived from multiple independent reasons, when `blocked(mai)` appears, the engine must remove the conclusion if the rule requires not being blocked. Yet if another system has multiple grant rules, deleting one proof must not delete the final conclusion as long as another proof still supports it.

## 13. Multiple proofs for the same conclusion

In a rule system, a fact can be derived along multiple paths. For example, someone may be granted permission through a direct role or through a group:

```prolog
allowed(User, Resource) :- direct_grant(User, Resource).
allowed(User, Resource) :- member_of(User, Group), group_grant(Group, Resource).
```

If Mai has access through both paths, `allowed(mai, report)` has two proofs. When a `direct_grant` is removed, the conclusion remains true if the group path is still valid.

Therefore, the system must distinguish:

- Input facts (base facts).
- Inferred facts (derived facts).
- Proofs or dependencies supporting derived facts.

When data is strictly added, monotonic programs keep old conclusions. When deleting or modifying data is permitted, the engine needs truth maintenance or a recomputation mechanism to know when a conclusion truly has no remaining proofs.

## 14. Monotonicity in event stream processing

In stream processing, events often arrive in processing time, yet arrival order can differ from event time. A system may receive "order delivered" before "order created", or receive data from a slower partition.

Positive conclusions are typically easy to update incrementally:

- Have seen at least one order from the customer.
- There was a successful transaction.
- A path exists between two nodes.
- At least one alert exists in a group.

Absence-based conclusions are harder:

- Customer had no transactions in 30 minutes.
- No response after sending a request.
- No cancellation event before a deadline.
- A time window contains no errors.

Before a data window closes, not having seen an event does not prove the event will not arrive. If a "no transactions" conclusion is emitted too early, a late event may force the system to emit retractions or corrections.

## 15. Watermarks and window completion signals

A watermark is a signal estimating or asserting event-time progress in a data stream. It helps the engine decide when a time window can be considered complete enough to emit final results under a chosen policy.

For example, a system counts transactions in the 10:00–10:05 window. Once the watermark passes 10:05 plus allowed lateness, the engine can close the window and emit aggregated results. However, if late events after the watermark are permitted, the system needs a clear policy:

- Drop events arriving too late.
- Update results and emit revised outputs.
- Emit a retraction for the old result followed by the new result.
- Route late events to a separate handling stream.

Watermarks do not make non-monotonic queries monotonic. They provide completeness information so the engine can decide when to finalize an absence-dependent conclusion within a window.

## 16. Monotonicity and distributed systems

In distributed systems, data can arrive from multiple nodes without a natural global order. If results only grow as facts are added, nodes can exchange facts and merge results forward with minimal coordination to retract conclusions.

A related idea is CALM (Consistency As Logical Monotonicity). Conceptually, this principle connects the monotonicity of a computation with the ability to achieve consistency without synchronous coordination for every conclusion. Non-monotonic computations generally require some form of coordination or confirmation signal that no more relevant data can arrive.

For example:

- "At least one valid piece of evidence exists" can be concluded as soon as a node receives that evidence.
- "No node reported an error" requires knowing every relevant node has reported its status and no messages remain in flight.

In the second example, lacking a message is insufficient to conclude zero errors. The system needs barriers, quorums, epochs, timeouts under explicit assumptions, or another completion mechanism depending on the consistency model.

CALM is a theoretical principle guiding design, not a promise that every monotonic program automatically distributes efficiently or requires zero communication. Data transfer costs, node failures, availability, and consistency models still require engineering.

## 17. Constraints and monotonicity

In constraint programming, a model has variables and a set of conditions. If constraints are only added, the feasible solution set typically shrinks or stays the same:

\[
Solutions(C \cup \{c\}) \subseteq Solutions(C)
\]

This is monotonic in the direction of growing constraint sets and shrinking solution sets. It differs from the logic query definition above, where input data grows and the conclusion set is required not to shrink.

This shows that monotonicity always depends on:

- Which component is considered the growing input.
- Which output is being compared.
- Which ordering relation is used for comparison.

When saying "monotonic solver" or "monotonic model", specify whether referring to constraint sets, solution sets, objective values, or search progression. Avoid applying a single definition across models with opposite growth/shrinkage directions.

## 18. Design patterns when business rules require non-monotonic conclusions

Not every problem can be turned into positive rules. Many business requirements genuinely need negation, exact counts, or confirming an absence of events. They can be managed in several ways:

### Use clearly bounded snapshots

Evaluate rules on a snapshot defined by timestamp, version, or data period. Once a snapshot is closed, a "fact absent" conclusion applies only within that snapshot's scope.

### Wait for completion signals

For event streams, use watermarks, barriers, or source completion statuses to know when a data scope is complete before evaluating negation.

### Represent the unknown state explicitly

Instead of immediately concluding "absent", use states like `PENDING`, `UNKNOWN`, or `NOT_CONFIRMED`. Once data is complete, transition to `PRESENT` or `ABSENT`.

### Emit corrections/retractions

If the business accepts provisional results, allow the system to emit revised outputs when new facts alter conclusions. Consumers must understand versions, event IDs, and how old and new outputs relate.

### Maintain dependencies and provenance

Store supporting proofs for each conclusion. When data changes, the engine identifies affected conclusions rather than recomputing everything. For conclusions with multiple proofs, retract only when zero valid proofs remain.

### Separate positive rules from negated rules

Keep positive inference in a layer that updates incrementally. Apply negation or aggregates only at boundaries backed by a snapshot or completion signal. This clarifies which parts can grow incrementally and which must wait for data.

## 19. Testing monotonicity

Monotonicity can be tested as a form of metamorphic test: prepare a dataset `D`, construct an extended dataset `D'` by only adding facts, and verify `Q(D) ⊆ Q(D')` if the query is claimed to be monotonic.

Sample procedure:

1. Generate or prepare an initial fact set `D`.
2. Run the rule engine and record the conclusion set `Q(D)`.
3. Add one or more valid facts to produce `D'`.
4. Re-run or incrementally update and collect `Q(D')`.
5. Check that every previous conclusion remains in the new results.
6. Repeat across varied fact types, insertion orders, and dataset sizes.

Example Java check for a conclusion set:

```java
Set<Fact> before = evaluate(initialFacts);
Set<Fact> after = evaluate(extendedFacts);

if (!after.containsAll(before)) {
    throw new AssertionError("Query is not monotone for this input extension");
}
```

If a query is intentionally non-monotonic, write tests confirming which conclusions must be retracted when negating facts are added or snapshots change. Do not merely check whether result counts rose or fell; compare identities and contents of individual conclusions.

### Test cases to include

- Adding unrelated facts: are old results preserved?
- Adding facts creating another inference path: do new conclusions appear?
- Adding duplicate facts or an alternate proof: are results unintentionally duplicated?
- Adding negating facts: do absence-based rules retract properly?
- Adding late events: are window results corrected properly?
- Changing load order: is the final result order-independent if semantics require?
- Removing one supporting fact: does the conclusion survive if another proof path remains?

## 20. Diagnosing whether a rule may be non-monotonic

When reading a rule or query, look for these signs:

1. Are there `NOT`, `NOT EXISTS`, `NOT IN`, or negation as failure?
2. Are there questions like "none", "never", "no longer", or "no newer record"?
3. Are there `COUNT = n`, `MAX`, `MIN`, `SUM`, `AVG`, or aggregate conditions?
4. Are there set differences, anti-joins, or outer joins producing NULL-extended rows?
5. Are there `LIMIT`, `TOP`, `FETCH FIRST`, or rank-dependent top-k clauses?
6. Are any conclusions made before knowing input for a scope is complete?
7. Is there a retraction, correction, or recomputation mechanism when new facts arrive?

If the answer to any of the first several questions is yes, define the exact semantics and try extending the data to observe whether earlier conclusions can vanish. Some aggregates or thresholds can still be monotonic under specific conditions, so do not classify solely by operator name.

## 21. Comprehensive example: detecting customers with no purchases

Business requirement: find customers who have never made a purchase.

A rule might be written as:

```prolog
customer(mai).
customer(an).
purchase(an, order_01).

no_purchase(X) :- customer(X), not purchase(X, _).
```

With current data, the engine derives `no_purchase(mai)`. When adding:

```prolog
purchase(mai, order_02).
```

the conclusion `no_purchase(mai)` must disappear. This is a non-monotonic rule because it relies on the absence of purchase facts.

If purchase data is synced from multiple systems with lag, states can be designed as:

```text
CUSTOMER_CREATED
    |
    v
PURCHASE_STATUS_PENDING
    |
    +---- Purchase in period ----> HAS_PURCHASE
    |
    +---- Period closed, no purchase ----> NO_PURCHASE_CONFIRMED
```

The conclusion `NO_PURCHASE_CONFIRMED` is emitted only after the data period closes per the sync contract. If late adjustment data arrives afterward, the system must emit a correction or reopen the period according to defined policy.

## Conclusion

A query or rule program is monotonic when adding facts never invalidates old conclusions: `D ⊆ D'` implies `Q(D) ⊆ Q(D')`. Positive rules and positive recursion typically share this property, fitting incremental inference and merging data from multiple sources.

Negation, absence checks, certain aggregates, outer joins, differences, and top-k clauses can make earlier conclusions vanish as data grows. They remain essential in many domains, yet demand snapshots, completion signals, retractions, or corrections. When designing declarative systems, specify input/output orderings clearly, test by adding facts, and choose update strategies matching each rule's monotonicity.
