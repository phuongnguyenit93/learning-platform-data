# Equivalent Transformations and Result-Preservation Obligations

In declarative programming, the author describes the data to retrieve, the conditions to satisfy, or the desired state. The engine may choose an execution plan that differs from how the specification is written: pushing filters down to the source, reordering joins, fusing transformations, precomputing expressions, running branches in parallel, or eliminating work that does not affect the result.

These optimizations are valid only when the transformation preserves the semantics promised by the program. A faster query that drops rows, changes values, alters a promised ordering, hides errors, or emits different side effects is an incorrect implementation. Therefore, each transformation carries an obligation: apply it only when equivalence-preservation conditions are met.

This lesson covers observational equivalence, common algebraic transformations in SQL and Java Stream, constraints imposed by null, ordering, arithmetic, errors, and side effects, and how to prove and test optimizations.

## 1. Optimization changes how work is executed, not the result contract

Suppose a specification asks for paid orders above a threshold, followed by a sum grouped by customer. The engine may:

- Filter data before feeding it into the aggregation step.
- Read only the required columns.
- Use an index instead of a full table scan.
- Reorder joins to reduce intermediate row counts.
- Fuse multiple consecutive transformations into a single loop.
- Partition data across multiple partitions for parallel processing.

These are physical plan changes. They are acceptable as long as the observable result still conforms to the original specification.

```mermaid
flowchart TD
    A[Declarative specification] --> B[Logical plan]
    B --> C[Candidate rewrites]
    C --> D{Preserves semantics?}
    D -->|Yes| E[Cost and resource estimate]
    D -->|No| F[Reject rewrite]
    E --> G[Choose physical plan]
    G --> H[Execute]
```

The optimizer needs two distinct kinds of justification:

1. **Correctness:** does the transformation preserve semantics?
2. **Benefit:** does the new plan have a lower estimated cost?

An equivalent but slower plan is still correct, even if not optimal. A fast plan that is not equivalent must not be used.

## 2. Equivalence must be defined in terms of what is observable

Two programs do not need to have the same code or the same number of steps. They are equivalent if every observation belonging to the contract is identical within the stated scope of conditions.

Observable aspects may include:

- Return values.
- Content and multiplicity of each element in the result.
- Element order if ordering is guaranteed.
- Observable errors or exceptions.
- Changes to state, files, databases, or external systems.
- Emitted events and event ordering if an ordering contract applies.
- Whether the program terminates within the supported input domain.

This concept is commonly called **observational equivalence**. The scope of observation must be defined upfront. For example, if an API only promises an unordered result set, changing internal order does not violate the contract. If the API promises ordering by `created_at`, changing that order changes semantics.

### 2.1. Value equivalence vs. behavioral equivalence

Two computations may return the same number yet not be behaviorally equivalent:

```text
A: update balance then write audit log
B: write audit log then update balance
```

The final balance may be identical, but the log records the state at different points in time. If the audit log is part of the contract, this order matters.

Similarly, two queries may return the same distinct values yet differ in row counts because duplicates are removed or retained. One must compare the exact result type specified by the language.

### 2.2. Unconditional equivalence vs. conditional equivalence

A rewrite may be valid only under certain assumptions:

- Expressions are pure and do not throw errors.
- Columns do not contain null.
- Two relations have unique keys.
- No output order is promised.
- Aggregation functions are associative.
- The connector supports the same semantics as the engine.

The optimizer must know whether these assumptions hold. If they cannot be proven, it must keep the original plan or choose a safer rewrite.

## 3. Distinguishing logical plan and physical plan

A logical plan represents the meaning of a specification at the operator level: scan, filter, project, join, aggregate, sort. A physical plan describes the concrete execution method: index scan, hash join, nested-loop join, hash aggregate, in-memory sort, or external sort.

Example query:

```sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Conceptual logical plan:

```text
Aggregate by customer_id
        |
Filter status = 'PAID'
        |
Scan orders
```

One physical plan may use an index on `status`, read the required columns, and run a hash aggregate. Another physical plan may scan the table and use a sort aggregate. Both can execute the same logical query.

### 3.1. Optimization should not depend on surface syntax

Two differently written queries may normalize to the same logical plan. Conversely, two visually similar queries may differ in semantics due to null, duplicates, ordering, or outer join scope.

An optimizer should operate on an AST/logical plan with well-defined semantics rather than applying naive text replacement.

### 3.2. Cost-based optimization comes after correctness checks

The optimizer can estimate row counts, record width, selectivity, and I/O, CPU, memory, and network costs. These estimates help choose among equivalent plans.

Stale or inaccurate statistics can cause the engine to pick a slow plan. That is an optimization quality issue; it is distinct from a semantically invalid rewrite. The two issues must be diagnosed separately.

## 4. Relational algebra provides the foundation for many rewrites

Relational operators such as selection, projection, join, and aggregation have algebraic laws. An optimizer can apply these laws to transform the logical plan.

Common notation:

- \(\sigma_p(R)\): select rows of relation `R` satisfying predicate `p`.
- \(\pi_A(R)\): project the columns in set `A`.
- \(R \bowtie_p S\): join two relations under condition `p`.
- \(R \cup S\): union of two relations under set semantics.

In practical SQL, remember that query results typically have **bag/multiset semantics**: a row may appear multiple times. Classical relational algebra is often presented with set semantics, so not every set law transfers directly to SQL without accounting for duplicates.

## 5. Predicate pushdown

Predicate pushdown moves filtering closer to the data source to reduce the number of rows flowing through subsequent operators.

Before:

```text
Project customer_id, amount
        |
Filter status = 'PAID'
        |
Scan orders
```

After:

```text
Project customer_id, amount
        |
Scan orders with predicate status = 'PAID'
```

If the connector can evaluate the predicate with the same semantics, the engine reduces the amount of data read or transferred over the network.

### 5.1. Conditions for safe pushdown

- The predicate is evaluated with the same null and data-type rules.
- The connector and engine have compatible comparison semantics.
- The predicate does not rely on side effects or invocation counts.
- Pushing the predicate does not change contractually observable errors.
- The data source applies the same collation, timezone, and relevant conversion rules.

### 5.2. Collation differences can produce wrong results

Suppose the engine compares strings case-sensitively, whereas the source database uses a case-insensitive collation. The predicate `name = 'An'` can return different results in the two places.

If the engine pushes the predicate down to the database without checking collation, the result can change. The remedy is to push down only when semantics are compatible, or keep the filter in the engine.

### 5.3. Predicates that can fail

An expression converting a string to a number can fail on invalid data. If pushdown causes the expression to be evaluated on more rows or in a different order, the error can appear at a different time.

For safe rewrites, prefer conversions with clear error semantics, use safe casts, or validate data beforehand. Do not rely on condition ordering in `WHERE` to guard a potentially failing computation.

## 6. Projection pushdown: reading only needed columns

Projection pushdown eliminates unused columns as early as possible.

Example:

```sql
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

The engine only needs `customer_id`, `amount`, and `status`. Columns like `shipping_address`, `notes`, or `internal_metadata` do not need to be read if they are not used later.

Safety conditions:

- Do not drop columns used in predicates, joins, grouping, sorting, or output.
- Do not drop columns used by expressions or UDFs whose contract depends on the full record.
- The connector must return the exact types and semantics of the retained columns.
- Do not change error behavior if reading a dropped column has a contractually observable error.

Projection pushdown typically reduces I/O, memory, and network transfer, especially with columnar sources.

## 7. Join reordering and preservation conditions

For inner joins, reordering is commonly used to shrink intermediate data size:

```sql
SELECT *
FROM orders o
JOIN customers c ON c.id = o.customer_id
JOIN regions r ON r.id = c.region_id;
```

The optimizer may choose to join `customers` with `regions` first and then join the result with `orders`, provided the rewrite preserves semantics and join conditions.

### 7.1. Inner joins are associative under appropriate conditions

With appropriate relations and predicates, joins can be regrouped:

\[
(R \bowtie S) \bowtie T \equiv R \bowtie (S \bowtie T)
\]

However, the optimizer must preserve the corresponding predicates and not drop join conditions. If there are failing expressions, volatile UDFs, or side effects in the conditions, changing evaluation order can alter behavior.

### 7.2. Outer joins cannot be reordered arbitrarily

`LEFT JOIN` preserves unmatched rows from the left side and fills null for columns on the right side. Converting it to an inner join or moving predicates across the outer join boundary can drop unmatched rows.

Example:

```sql
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

The condition `WHERE o.status = 'PAID'` eliminates rows where `o.status` is null, so this query does not keep customers without matching orders. Moving the condition into `ON`:

```sql
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
```

returns customers without PAID orders as well, with null for `o` columns. The two queries are not equivalent.

### 7.3. Duplicates and cardinality

A join can multiply rows if a key on the right side matches multiple rows. You cannot replace a join with a one-to-one lookup or add `DISTINCT` just because current test data has no duplicates. Schema constraints or proof of uniqueness are required.

## 8. Fusing and distributing projection, filtering, and aggregation

Some transformations can be fused or distributed to reduce intermediate data.

For example, two filters:

```text
Filter status = 'PAID'
  -> Filter amount > 100
```

can be fused into:

```text
Filter status = 'PAID' AND amount > 100
```

This is generally valid for pure, total predicates with matching semantics. If a predicate can throw an error or cause side effects, evaluation order and short-circuiting may be observable. In that case, automatic fusion cannot be applied unconditionally.

### 8.1. Aggregate pushdown

If the data source supports the same aggregation semantics, the engine can ask the source to return aggregated results instead of all records. However, one must check:

- Numeric types and precision.
- Nulls and empty sets.
- Overflow.
- Duplicates.
- Timezone and collation if group keys are involved.
- Semantics of custom aggregate functions.

### 8.2. Partial aggregation

In distributed processing, each partition can compute a partial aggregate and the engine then combines the results.

```text
Partition A -> partial sum A --+
                               +--> combine -> final sum
Partition B -> partial sum B --+
```

The combine operation requires a proper identity and associativity. For example, non-overflowing integer addition is associative; subtraction is not.

## 9. Bag semantics, duplicates, and DISTINCT

SQL typically preserves duplicates unless `DISTINCT` is specified. This directly affects equivalence.

For example:

```sql
SELECT region FROM orders;
```

may return `NORTH` multiple times. The query:

```sql
SELECT DISTINCT region FROM orders;
```

eliminates duplicates. The two queries are not equivalent if the consumer observes row counts or multiplicity.

A rewrite must preserve multiplicity, not just the set of distinct values. Similarly, `UNION` removes duplicates whereas `UNION ALL` preserves them. Replacing `UNION ALL` with `UNION` changes semantics.

## 10. Null and three-valued logic in SQL

SQL uses three-valued logic for many expressions: `TRUE`, `FALSE`, and `UNKNOWN`. Comparing `NULL = 5` normally yields `UNKNOWN`, not `FALSE`.

In `WHERE`, only rows whose predicate evaluates to `TRUE` are kept; both `FALSE` and `UNKNOWN` are filtered out. This affects logical transformations.

For example:

```sql
WHERE NOT (status = 'PAID')
```

does not keep rows where `status IS NULL`, because `status = 'PAID'` is `UNKNOWN` and `NOT UNKNOWN` remains `UNKNOWN`.

If replaced with:

```sql
WHERE status <> 'PAID'
```

the result still excludes null under standard semantics. However, if a rewrite adds `OR status IS NULL`, the result set changes.

The optimizer must apply three-valued logic rules rather than mechanically applying two-valued Boolean laws.

### 10.1. `NOT IN` and null

`NOT IN` can yield `UNKNOWN` if the list or subquery contains null. Rewriting `NOT IN` to `NOT EXISTS` is not always equivalent if nulls are not handled identically.

### 10.2. Null in joins

The condition `a.key = b.key` does not match two null values under standard SQL semantics. Using null-safe equality or `IS NOT DISTINCT FROM` has different semantics. Join rewrites must preserve the exact comparison operator semantics.

## 11. Output order is part of the contract when declared

SQL does not guarantee row order without `ORDER BY`. The optimizer can change indexes, join plans, parallel workers, or table scan methods and alter physical row order.

If the application needs a deterministic order, it must declare it:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at, order_id;
```

The secondary key `order_id` ensures deterministic ordering when multiple rows share the same `created_at`.

### 11.1. `LIMIT` and `ORDER BY`

`LIMIT 10` without `ORDER BY` can return any 10 rows depending on the execution plan. One must not assume it takes the first 10 rows in insertion order.

Changing the order of filters, joins, or scans before `LIMIT` can alter which rows are chosen. The optimizer must preserve the semantics of the entire query, including limit/top-N.

### 11.2. Window functions

`ORDER BY` inside a window function's `OVER(...)` clause defines ordering for the window calculation. That is separate from the query's final `ORDER BY`, which determines the returned row order. These two orderings must not be confused.

## 12. Java Stream: transformations are equivalent only when encounter order and semantics are preserved

Java Stream provides `filter`, `map`, `flatMap`, `sorted`, `distinct`, `limit`, `skip`, and reductions. Many operations can be pipelined or optimized, but not all can be reordered.

Example:

```java
List<String> result = names.stream()
    .filter(name -> name.startsWith("A"))
    .map(String::toUpperCase)
    .toList();
```

Swapping `filter` and `map`:

```java
List<String> result = names.stream()
    .map(String::toUpperCase)
    .filter(name -> name.startsWith("A"))
    .toList();
```

These two pipelines may produce the same result for `toUpperCase` and a corresponding predicate over a specific data domain, but it is not a generally valid rewrite for all predicates. For example, a case-sensitive predicate can produce different results.

### 12.1. Conditions for swapping `filter` and `map`

Let `f: A -> B` be a mapper and `p: A -> boolean`, `q: B -> boolean` be predicates. Two pipelines:

```text
filter(p).map(f)
map(f).filter(q)
```

can be equivalent if, for every input in the supported domain:

\[
p(x) \Leftrightarrow q(f(x))
\]

and `f`, `p`, `q` have no side effects, do not depend on invocation counts, and do not produce different observable errors. This condition is a proof obligation, not a default assumption.

### 12.2. Fusing two filters

```java
stream.filter(p).filter(q)
```

can be expressed as:

```java
stream.filter(x -> p.test(x) && q.test(x))
```

For pure predicates with identical Boolean and short-circuit semantics, the result stays the same. If a predicate has side effects or throws exceptions, invocation order and counts must be accounted for.

### 12.3. Do not swap `limit` arbitrarily

```java
stream.filter(p).limit(10)
```

differs from:

```java
stream.limit(10).filter(p)
```

The first pipeline takes up to 10 elements matching `p`; the second inspects only the first 10 elements and then filters them. The result set can be smaller and different.

### 12.4. `sorted`, `distinct`, and encounter order

`sorted` reorders elements by comparator. `distinct` removes duplicates by equality semantics. Moving `limit` before or after these operations generally alters the set of retained elements.

If the source has no encounter order, do not promise a stable order. If encounter order exists and the API requires preserving it, rewrites must respect that property or use operators with explicit ordering semantics.

## 13. Parallel reduction requires associativity and a valid identity

A parallel reduction splits data into chunks, computes partial results, and combines them. This is valid only when the operation satisfies reduction requirements.

For combining operator `⊕` and identity `e`:

\[
e \oplus x = x \quad\text{and}\quad x \oplus e = x
\]

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

For instance, integer addition in a non-overflowing range has identity 0 and associativity. Subtraction is not associative:

\[
(10 - 3) - 2 = 5
\]

\[
10 - (3 - 2) = 9
\]

One cannot use subtraction as a parallel combiner and expect results to always match sequential reduction.

### 13.1. Floating-point numbers

Floating-point numbers have rounding errors. Therefore:

\[
(a+b)+c
\]

can differ bitwise from:

\[
a+(b+c)
\]

For example, when a very large number is added to two small numbers, addition order can lose the small contributions. Parallel reduction can produce a grouping order different from sequential execution.

If the contract permits error within a defined tolerance, this may be an acceptable optimization. If bit-for-bit reproducible results are required, use a deterministic summation algorithm or an appropriate numeric representation, such as decimal/fixed-point in monetary domains.

### 13.2. Collectors and mutable reduction

A collector must fulfill its contract for supplier, accumulator, combiner, and characteristics. Never share a mutable container across multiple workers unless the collector is designed for concurrency.

A proper mutable reduction typically creates a separate container per partition and combines them. Using an external `ArrayList` and calling `add` inside `parallelStream().forEach(...)` is not a safe substitute.

## 14. Purity and totality facilitate rewrites

A *pure function* produces a result depending solely on its inputs and mutates no external state. A *total function* yields a well-defined result for every input in its declared type domain.

These two properties make it easier for the optimizer to prove transformations:

- Results can be precomputed or memoized.
- Multiple transformations can be fused.
- Independent operations can be reordered when data conditions allow.
- Operations can run in parallel without state contention caused by the function.
- Computations can be eliminated if their results are unused.

### 14.1. Impure functions

Example:

```java
int nextSequence() {
    return sequence.incrementAndGet();
}
```

Calling the function twice produces two different values. The optimizer must not treat two calls as the same expression that can be evaluated once and reused.

### 14.2. Partial functions that can fail

```java
int parse(String value) {
    return Integer.parseInt(value);
}
```

This function is pure in the sense of having no side effects, yet it is not total over all strings: it can throw `NumberFormatException`. Moving the call before a filter can trigger an error on a row that the original plan never evaluated.

### 14.3. Environment-dependent functions

Functions reading the clock, random generator, default locale, default timezone, or environment variables may return different results across times and environments. If the optimizer wants to precompute or cache them, those factors must be captured in context or marked as volatile.

## 15. Dead-code elimination and constant folding

Compilers and engines can remove expressions that do not affect the result or precompute constant expressions.

Constant folding example:

```text
where amount > (10 * 5)
```

can become:

```text
where amount > 50
```

Dead-code elimination can remove an unused computation:

```java
int unused = 10 * 20;
return total;
```

However, if the removed expression can throw an error, write logs, update state, or call a volatile function, removing it can alter behavior.

A compiler may eliminate an expression only when it proves that its value and effects are not observable under language semantics.

### 15.1. Constant folding must preserve arithmetic semantics

If a DSL defines overflow as wraparound, checked error, or arbitrary precision, constant folding must use those exact rules. Do not use a host compiler numeric type with different semantics and write the resulting literal into the AST.

### 15.2. Do not eagerly evaluate data-dependent expressions

An expression may look constant at query level yet depend on session, parameter, current user, or execution time. Precompute only when all inputs are fixed and the contract permits it.

## 16. Common subexpression elimination and memoization

Common subexpression elimination (CSE) identifies identical expressions to avoid redundant evaluation.

Example:

```text
select tax(amount) + tax(amount)
```

can compute `tax(amount)` once and reuse it if the function is pure, deterministic, and has no errors or side effects that vary across calls.

Do not apply CSE by default to functions that:

- Read the clock or random numbers.
- Write logs or metrics with observable significance.
- Call external services.
- Depend on mutable global state.
- May return different values across invocations.

Memoization also requires a cache key containing all inputs affecting the result, policy versions, and necessary context. Omitting tenant, locale, or timestamp can cause the cache to return results from another context.

## 17. Short-circuit evaluation and changing execution counts

Boolean expressions often have short-circuit semantics:

```java
isValid(item) && expensiveCheck(item)
```

If `isValid` is false, `expensiveCheck` is not invoked under Java's `&&` semantics. Replacing it with eager evaluation or reversing the order can cause the second function to be called unnecessarily.

In a DSL, distinguish operators guaranteed to short-circuit from operators that represent logic only in a mathematical sense. If an expression has side effects or can error, this distinction is critical.

For example, do not rely on:

```text
where denominator != 0 AND numerator / denominator > 2
```

if the DSL does not promise predicate evaluation order. Use safe division or a `CASE`/guard construct with guaranteed semantics.

## 18. Rewriting across transaction and side-effect boundaries

Pure computations are much easier to restructure than state-mutating commands.

Example:

```text
A: compute order total
B: check credit limit
C: persist order
D: send confirmation email
```

If A and B are independent, the engine may run them in parallel. However, C requires valid results from A and B; D typically requires an appropriate commit state.

D cannot be moved before C simply because sending email can run concurrently. If C fails, the confirmation email would be wrong.

### 18.1. Transactions do not cover external side effects

A database rollback does not automatically recall a sent email, HTTP request, or published message. The optimizer must not assume such actions are reversible like a pure computation.

### 18.2. Retries and exactly-once

A rewrite or retry can cause a command to execute multiple times. For external side effects, use idempotency keys, outbox patterns, deduplication, or appropriate compensation. Do not promise exactly-once if the system only provides at-least-once delivery.

### 18.3. Annotating effects in IR or DSL

An engine can attach effect metadata to stages: pure, read, write, external, nondeterministic. The optimizer uses metadata and contracts to constrain rewrites. Metadata is helpful only when implementations declare it truthfully and the engine enforces actual capabilities.

## 19. Common rewrites and safety conditions

| Transformation | Benefit | Preservation obligation |
| --- | --- | --- |
| Predicate pushdown | Fewer rows flowing through pipeline | Preserve comparison, null, collation, error, and side-effect semantics. |
| Projection pushdown | Fewer columns read and less memory | Keep all columns needed for filter/join/group/output and UDF contracts. |
| Inner join reordering | Smaller intermediate size | Preserve predicates, multiplicity, null semantics, and expression behavior. |
| Filter fusion | Fewer stages/loops | Equivalent predicates; preserve short-circuiting, errors, and observable call counts. |
| Constant folding | Compute constants before runtime | Preserve numeric type, overflow, exception, and environment semantics. |
| Common subexpression elimination | Avoid redundant computation | Pure, deterministic expression with no observable effects. |
| Partial aggregation | Distribute work | Combiner has identity/associativity; preserve null, precision, and multiplicity. |
| Parallel execution | Increase throughput | Do not violate dependencies, ordering, thread safety, or effect contracts. |
| Dead-code elimination | Skip unnecessary work | Expression has no contractually observable effects/errors. |
| Limit pushdown | Reduce data read | Preserve ordering, duplicates, and top-N semantics. |

## 20. When must the optimizer reject a rewrite?

A rewrite should be rejected or applied only under guards when:

- Types or nullability are insufficiently known to prove safety.
- Connector semantics differ from engine semantics.
- Expressions have uncontrolled side effects or nondeterminism.
- Output order is promised and the rewrite alters it.
- Functions can fail and changing evaluation placement alters observable errors.
- A non-associative operation is split for parallel reduction.
- Required uniqueness or cardinality cannot be proven.
- Transaction boundaries or commit order would change.
- There is no proof that the rewrite preserves bag multiplicity.

Keeping the original plan is a valid choice when the optimizer lacks information. Optimization should be conservative about correctness and flexible about cost.

## 21. Proving equivalence

There are several levels of evidence:

### 21.1. Proven algebraic laws

The optimizer can apply rewrite rules proven for specific semantics, such as inner join associativity under defined conditions.

Rules must state their assumptions clearly: set vs. bag semantics, null behavior, purity, and type domain.

### 21.2. Metadata-based guards

A rewrite may be safe only if `customer_id` is unique or a function is marked deterministic. The optimizer checks constraints/metadata before applying it.

Metadata must be trustworthy. If a schema declares uniqueness but actual data violates it and the engine does not enforce the constraint, the rewrite can fail.

### 21.3. Equivalence checking

For small DSLs or compilers, two expressions can be compared using symbolic reasoning, SMT solvers, or normalized AST checks. The right technique depends on language complexity and data domains.

### 21.4. Differential testing

Run the same inputs through both the original plan and the rewritten plan, then compare results and effect logs. This helps uncover bugs, though it does not replace a general proof across all inputs.

## 22. Testing optimizations

A test suite should span multiple layers.

### 22.1. Unit tests for each rewrite rule

For each rule, verify:

- Input AST pattern.
- Guard conditions.
- Expected output AST.
- Cases where rewriting must not happen.
- Optimizer idempotence when rules are applied repeatedly.

### 22.2. Semantic equivalence tests

Generate data containing:

- Duplicates.
- Nulls and missing values.
- Boundary values.
- Strings with different Unicode/collation rules.
- Large numbers, negatives, overflow, and precision edge cases.
- Data violating uniqueness assumptions.
- Parse or conversion errors.

Run the original logical plan and the optimized plan, comparing under true semantics: bag equality, ordered equality when ordered, and errors/effects when part of the contract.

### 22.3. Property-based testing

For `filter(p).filter(q) -> filter(p && q)`, generate diverse inputs and pure predicates to check that both pipelines yield the same output.

For partial aggregation, generate varied partitionings and verify that the final result matches within the defined tolerance or exactness contract.

### 22.4. Differential testing against source engines

If the engine pushes queries down to a database or connector, compare:

- Evaluating the expression in the engine.
- Evaluating the pushed-down expression at the source.

Fixtures should cover collation, timezone, decimal, null, and conversions. When semantics differ, connector capabilities must reflect that so the optimizer does not push down incompatible operations.

### 22.5. Regression tests

Every rewrite bug discovered needs a reproducible fixture. Keep the query, minimal dataset, before/after plans, and expected result to prevent regressions.

## 23. Separating correctness verification from performance benchmarking

Benchmarks answer "which plan is faster under measured conditions?". They do not prove two plans are equivalent.

An appropriate workflow:

1. Verify that the rewrite preserves semantics.
2. Measure cost and performance on representative workloads.
3. Check whether plan choices remain stable across varying statistics and data.
4. Track latency, throughput, memory, spill, I/O, and network.
5. Evaluate regressions and variance across engine versions.

Do not adopt a rewrite solely because a benchmark on a small dataset is faster. Cardinality, skew, cache state, and concurrency can change real outcomes.

## 24. End-to-end example: optimizing a revenue query

Original query:

```sql
SELECT c.region, SUM(o.amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region;
```

The optimizer may:

1. Push `o.status = 'PAID'` down near the `orders` scan.
2. Push `c.active = TRUE` down near the `customers` scan.
3. Read only `customer_id`, `id`, `region`, `amount`, `status`, and `active`.
4. Choose inner join order based on estimated cardinality.
5. Use partial aggregation if semantics and `SUM` type allow.

Conditions to verify:

- Do `active` and `status` have the same Boolean/String semantics at the source?
- Does `amount` have the same precision and overflow behavior?
- Does the join preserve duplicates properly?
- Can `customer_id` be null, and does join equality handle it as in SQL?
- Does `SUM` ignore null according to the SQL contract?
- If executed in parallel, is the Decimal result exact or within what tolerance?
- Are any UDFs or side effects changing invocation counts?

If a connector does not guarantee the same collation or decimal semantics, push down only the operations proven compatible. Keep the remainder in the engine.

## 25. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| Two expressions returning the same value in an example are equivalent. | Equivalence must hold across the entire input domain and all contractual observations. |
| SQL can reorder any operation because no order is written. | Nulls, duplicates, outer joins, limits, windows, and effects still constrain rewrites. |
| SQL relations are always sets. | SQL typically preserves duplicates under bag semantics. |
| `WHERE` evaluates conditions left to right. | Optimizers can alter plans; do not rely on predicate order to guard failing expressions. |
| Swapping `filter` and `map` is always safe. | Requires corresponding predicates and pure mappers/predicates without out-of-contract errors. |
| Parallel reduction only needs a combiner of the same type. | Requires an identity and associativity; mutable state must be safe. |
| Floating-point addition is strictly associative. | Rounding errors mean grouping order can change results. |
| Any computation with unused results can be removed. | Only when it has no observable effects or errors. |
| Pushdown is always better. | Only when semantics match and cost actually decreases. |
| Faster benchmark proves the rewrite is valid. | Benchmarks measure cost, not equivalence. |
| When unsure, the optimizer should try the rewrite. | When conditions cannot be proven, keep the safe plan. |

## 26. Process for evaluating a transformation

For each new rewrite, follow these steps:

1. **State the optimization goal:** reduce scan, memory, network, CPU, or stage count?
2. **Define original semantics:** types, null, duplicates, order, errors, and effects.
3. **Write the rewrite rule:** AST/logical plan before and after.
4. **List assumptions:** purity, totality, uniqueness, collation, precision, or capabilities.
5. **Create guards:** apply only when metadata and runtime contracts prove assumptions hold.
6. **Check observations:** output, multiplicity, order, errors, and side effects.
7. **Test:** unit, property-based, differential, and regression tests.
8. **Benchmark:** measure on representative workloads and data.
9. **Observe in production:** plans, latency, cardinality estimates, spills, and errors.
10. **Keep a fallback:** when information is insufficient, use the unrewritten plan.

## Conclusion

An optimizing transformation is valid only when it preserves the semantics the program promises to observers. Those semantics may include values, multiplicity, guaranteed ordering, errors, termination, and side effects. The logical plan provides the foundation for algebraic rewrite rules; the physical plan chooses execution strategies based on cost.

Predicate/projection pushdown, join reordering, filter fusion, constant folding, common subexpression elimination, and parallel aggregation all require specific correctness conditions. Nulls, bag semantics, outer joins, order/limit, floating-point arithmetic, impure functions, and transaction boundaries can turn an apparently reasonable rewrite into a bug. State assumptions explicitly, verify guards, test equivalence before measuring performance, and when proof is lacking, keeping the safe plan is the right choice for the engine.
