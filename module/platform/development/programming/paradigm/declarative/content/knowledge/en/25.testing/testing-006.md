# Testing Equivalence Before and After Optimization

In declarative programming, authors describe desired results or rules to satisfy, while the engine decides how to execute them. To run faster, the engine may rewrite expressions, push filters down to data sources, fuse transformation steps, reorder joins, normalize constraints, or compile a DSL into another representation. An optimization is valid only if the transformed program preserves the observable semantics committed in the published contract.

Therefore, testing an optimizer goes beyond confirming that the rewritten statement compiles or passes a few sample rows. Tests must demonstrate that expressions before and after transformation are equivalent across the relevant input domain, including boundary values, NULLs, ordering, errors, timing, and side effects. A rewrite may work for normal data yet break on NULLs; work for sequential streams yet fail under parallel execution; preserve the solution set yet alter the selected solution or solver latency.

This lesson develops a methodology for testing equivalence transformations before and after optimization. We distinguish syntactic, result, and observable behavioral equivalence; design reference evaluators; apply differential testing, property-based testing, and metamorphic testing; test SQL, Java Stream, constraint, and DSL optimizations; and integrate checks into regression gates so every optimizer change has clear evidence.

## 1. Why Do Optimizations Require Equivalence Testing?

Suppose a query specifies:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'READY'
  AND total > 0;
~~~

The optimizer may swap the two filter conditions, pick an index, or push the filter closer to the data source. The execution plan changes, yet results under the contract must remain unchanged.

Similarly, a pipeline:

~~~java
events.stream()
        .map(Event::amount)
        .filter(amount -> amount.signum() > 0)
        .map(Money::from);
~~~

may fuse map/filter steps to reduce intermediate allocations. If functions are pure and semantics are preserved, results must match the original pipeline.

### 1.1. Optimization Is a Program Transformation

We can model this as:

\[
P \xrightarrow{T} P'
\]

Where P is the original program or expression, T is an optimizer pass, and P' is the transformed program. Testing aims to verify:

\[
Obs(P, x, c) = Obs(P', x, c)
\]

for inputs x and contexts c in the contract's supported domain. Obs denotes observable outcomes, including return values, errors, output ordering, persisted state, and published side effects.

### 1.2. Running Faster Does Not Prove Correctness

A rewrite may cut runtime while dropping a row, changing NULL behavior, or emitting a message twice. That makes the optimizer faster yet wrong. Correctness testing must stay separate from performance benchmarking.

### 1.3. Every Optimizer Pass Needs a Contract

For each pass, document:

- Which expression forms are eligible for rewriting;
- Preconditions;
- Semantics that must be preserved;
- Cases where the pass must not apply;
- Expected output form;
- Test evidence and known limitations.

Never let a pass fire heuristically without verifiable safety preconditions.

## 2. Levels of Equivalence

"Equivalence" can mean different things. Choose the level appropriate to the engine and API.

| Level | What Is Preserved | Example |
|---|---|---|
| Syntactic equivalence | Same meaning per grammar or AST | Two AND notations if DSL defines them identically |
| Logical equivalence | Same truth values | NOT (p OR q) and NOT p AND NOT q in two-valued Boolean logic |
| Result equivalence | Same output set or values | Two queries returning the same row set |
| Order equivalence | Same guaranteed output ordering | Ordered stream returning elements in identical encounter order |
| Error equivalence | Same error category per contract | Both reject invalid types |
| Effect equivalence | Same observable side effects | Same number of writes or publishes |
| Temporal equivalence | Preserves timestamp/window/timeout semantics | Events still fall into the same windows |

### 2.1. Set Equivalence vs. Sequence Equivalence

SQL typically treats results as a set or bag of rows; without ORDER BY, row order is unspecified. Java Streams can carry encounter order. A transformation preserving elements while altering order may be valid in an unordered SQL context, yet invalid for a stream API committed to preserving order.

### 2.2. Value Equivalence Is Insufficient with Side Effects

Two pipelines might return the exact same list while one writes audit logs twice. If auditing is an observable or business-critical behavior, the two pipelines are not equivalent.

### 2.3. Equivalence Depends on Context

A rewrite may hold when a field is non-nullable, yet break when NULLs appear. It may hold under a fixed locale, yet break when collation changes. Record context preconditions in the pass contract and test those exact conditions.

## 3. Defining the Input Domain and Assumptions

You cannot verify equivalence without knowing which inputs may occur.

For an order-filtering query, the input domain may include:

- Empty tables;
- One or many rows;
- Normal field values;
- NULL fields;
- Negative numbers, zero, very large numbers;
- Unicode strings;
- Duplicate values;
- Data violating constraints if legacy dirty data can exist.

For streams, also include:

- Empty streams;
- Single-element streams;
- With and without encounter order;
- Duplicate elements;
- Exceptions thrown by mappers;
- Late or out-of-order events;
- Finite and infinite streams;
- Sequential and parallel execution.

### 3.1. Distinguish Guaranteed Invariants from Optimizer Assumptions

If the database schema declares total NOT NULL, an optimizer may rely on that invariant when queries strictly go through that schema. Yet if the same query engine also reads sources lacking NOT NULL guarantees, the pass must inspect source metadata or keep NULL-safe semantics.

### 3.2. Assumptions Must Be Verifiable

Never write preconditions like "data usually has no NULLs." Express them as metadata, schema constraints, type information, or real validation. If an assumption cannot be verified, the optimizer must not apply rewrites that depend on it.

### 3.3. Separate Valid Inputs from Out-of-Contract Inputs

Out-of-contract inputs still need tests if the engine must reject them safely. Do not compare two programs on invalid inputs and blame the optimizer when one raises a different error under undefined behavior.

## 4. Oracles: How to Know the Right Result

An oracle defines expected behavior. Optimizer testing usually requires multiple oracles rather than a single source.

### 4.1. Reference Implementation

A simple, lightly optimized evaluator can serve as a baseline. For instance, a DSL AST evaluated by a direct interpreter; the optimizer builds a new AST and the same evaluator runs both.

### 4.2. Independently Computed Expected Results

For small fixtures, compute expected outputs manually or write a simple reference query. Never generate the oracle using the optimizer under test, as both would share the same bugs.

### 4.3. Independent Engines

Run the same expression on two independent engines or two execution modes. This works well for SQL dialects or query planners, provided valid engine differences are normalized.

### 4.4. Metamorphic Relations

When expected outputs are hard to write for large datasets, verify relationships across multiple runs. For example, adding an AND TRUE filter must not change results; re-running the same query on an unchanged snapshot must give identical output.

### 4.5. Oracles Must Be Independent of the Rewrite

If the reference evaluator and optimizer share a buggy NULL helper, differential tests may pass even though both are wrong. Separate critical logic or add expected fixtures derived directly from defined semantics.

## 5. Differential Testing Before and After Optimization

Differential testing runs the same input through two versions:

1. The original expression or unoptimized engine;
2. The optimizer-transformed expression.

Then compare outputs and committed observations.

~~~text
                  same input and context
                           |
                 +---------+---------+
                 |                   |
             Original P          Optimized P'
                 |                   |
              Output A             Output B
                 |                   |
                 +---------+---------+
                           |
                  Compare observations
                           |
                    Pass / mismatch
~~~

### 5.1. AST Example

~~~java
Expr original = parser.parse(source);
Expr optimized = optimizer.optimize(original);

for (Order order : generatedOrders) {
    Value before = referenceEvaluator.evaluate(original, order);
    Value after = referenceEvaluator.evaluate(optimized, order);
    assertEquals(before, after);
}
~~~

Here the same reference evaluator executes the AST before and after rewriting. This isolates bugs in optimizer passes; to verify backends separately, add tests running compiled programs or generated SQL.

### 5.2. Compare the Right Output Structure

If the output is an unordered set of rows, normalize to a multiset or keyed map before comparing. Never sort arbitrarily when ordering is part of the contract.

If duplicates can appear, comparing sets hides dropped or duplicated rows. Use bags/multisets whenever multiplicity matters.

### 5.3. Comparing Errors

Even when both programs fail, they are not necessarily equivalent. Compare error category, error location, and failure timing per contract. A query that originally fails type checking before reading data vs. an optimized query that writes data before failing exhibits different behavior.

## 6. Property-Based Testing

Property-based testing generates numerous inputs from generators and checks general properties instead of just fixed examples.

Example filter property:

\[
filter(q)(filter(p)(S)) = filter(x \mapsto p(x) \land q(x))(S)
\]

This property applies only when p and q are pure predicates evaluating the same snapshot with compatible error semantics.

### 6.1. Generators Should Produce Both Normal and Boundary Data

For an Order:

- customerId present or absent if allowed by the model;
- status from enum values plus unknown values;
- negative, zero, positive, very large, or null totals;
- empty, single-item, or multi-item lists;
- duplicate items or boundary quantities.

Generators need weights skewed enough to hit hard cases frequently, not just uniform random data.

### 6.2. Shrinking

When a property fails, the framework can shrink the input to find the simplest failing case—for example, reducing 500 rows to 2 rows and a NULL that expose a predicate-pushdown bug.

Good shrinking helps engineers pinpoint root causes and turn bugs into readable regression fixtures.

### 6.3. Seeds and Reproducibility

Record the random seed, generator version, shrunk input, source query, and optimizer pass. Without reproducibility, confirming an optimizer fix is difficult.

### 6.4. Do Not Mistake Test Volume for Generator Quality

A million inputs with only positive numbers will not uncover NULL or overflow bugs. Generators must cover the domains and boundaries an optimizer can encounter.

## 7. Metamorphic Testing

Metamorphic testing verifies relationships between related inputs/outputs, especially useful when exact oracles are costly to compute.

Examples:

- Adding AND TRUE leaves results unchanged;
- Adding OR FALSE leaves results unchanged;
- Duplicating a pure filter leaves the result set unchanged;
- Swapping two pure predicates leaves results unchanged;
- Adding an unused field projection does not alter selected output fields;
- Re-running on the same snapshot yields identical deterministic results.

### 7.1. Relations Must Match Specific Semantics

In SQL three-valued logic, p AND TRUE remains equivalent to p, yet several two-valued Boolean laws cannot be applied blindly when UNKNOWN is possible. Metamorphic tests must respect the engine's exact logic.

### 7.2. Stream Metamorphic Tests

For streams with encounter order:

- map(identity) preserves elements and order;
- two pure filters can be swapped;
- map(f).map(g) equals map(g compose f) without side effects;
- sorted().limit(n) is not generally equivalent to limit(n).sorted().

### 7.3. Constraint Metamorphic Tests

Adding a tautological constraint must not alter the solution set. Reordering independent constraint declarations must not alter the solution set. However, the first solution returned or solving time may change due to heuristics; clarify whether the test checks the solution set or the selected solution.

## 8. Testing Algebraic Transformations in Optimizers

Optimizers rely on algebraic laws to rewrite expressions. Each law needs both direct unit tests and contextual tests.

### 8.1. Constant Folding

Reduces literal-only expressions to values:

~~~text
3 * (4 + 2)  ->  18
~~~

Tests should check:

- numeric types and precision;
- overflow;
- division by zero;
- rounding rules;
- whether errors surface at compile time or runtime.

If the unoptimized runtime only throws when evaluating a row, constant folding can surface errors earlier. That is equivalent only if the contract permits shifting error timing.

### 8.2. Boolean Simplification

Laws such as:

~~~text
p AND TRUE  -> p
p OR FALSE  -> p
NOT (NOT p) -> p
~~~

apply in two-valued Boolean logic. With SQL NULLs, verify against the three-valued truth table and ensure p has an appropriate nullable Boolean type.

### 8.3. De Morgan

~~~text
NOT (p OR q) -> (NOT p) AND (NOT q)
NOT (p AND q) -> (NOT p) OR (NOT q)
~~~

Tests must supply TRUE, FALSE, and UNKNOWN for both operands if the engine supports NULL logic.

### 8.4. Predicate Combination

Two filters may merge into one predicate. Test short-circuit order, exceptions, and side effects. If the optimizer allows only pure predicates, tests must verify purity metadata or ensure the pass rejects impure predicates.

### 8.5. Common Subexpression Elimination

Repeated expressions may be computed once and reused:

~~~text
expensivePure(x) > 10 AND expensivePure(x) < 100
~~~

Safe only if expensivePure is genuinely pure, deterministic, and invocation count is unobservable. Never apply to functions reading clocks, RNGs, sequences, mutable state, or emitting side effects.

## 9. SQL Optimizer: Rewrites Requiring Testing

An SQL optimizer can alter join order, filter placement, projections, aggregations, and subqueries. Transformations must preserve the semantics of the target SQL dialect.

### 9.1. Predicate Pushdown

Pushing filters toward data sources:

~~~sql
SELECT *
FROM (
    SELECT *
    FROM orders
) AS source
WHERE total > 0;
~~~

can be simplified into a flatter query. Tests should cover:

- NULLs;
- expressions that may throw;
- volatile functions;
- LIMIT/OFFSET;
- aggregations;
- outer joins and predicate placement in ON vs. WHERE.

Pushing a predicate across an outer join can drop null-extended rows unless semantics are carefully preserved.

### 9.2. Join Reordering

For pure inner joins under matching conditions, an optimizer may reorder joins to shrink intermediate results. Tests must include duplicate keys, unmatched keys, NULL join keys, and realistic data types.

Outer joins, lateral joins, and side-effecting functions obey stricter rules; never apply inner-join laws to them.

### 9.3. Projection Pushdown

Reading only needed columns cuts I/O. Verify tests ensure fields used in filters, joins, grouping, ordering, or outputs are never pruned.

### 9.4. Aggregate Rewrites

Some aggregates can compute per partition and then merge. Check identity, associativity, numeric precision, and overflow. SUM over integers, decimals, and floating-point types can carry different semantics.

### 9.5. Query Results vs. Query Plans

Result equivalence is correctness. Plan shape and runtime metrics are performance data. Avoid asserting on a rigid plan text if the optimizer is allowed to pick different plans based on statistics or versions; instead check key invariants such as avoiding full scans when an index is required, or use controlled regression thresholds.

## 10. NULL and Three-Valued Logic

SQL uses TRUE, FALSE, and UNKNOWN. An optimizer applying two-valued Boolean rules without accounting for NULLs can corrupt results.

| p | q | p AND q | p OR q |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

### 10.1. Test the Full Truth Table

For each Boolean law, test every combination of TRUE, FALSE, and UNKNOWN. For instance:

~~~sql
NOT (a = 1 OR b = 2)
~~~

must equal:

~~~sql
(NOT (a = 1)) AND (NOT (b = 2))
~~~

in three-valued logic per the truth table. Do not test only rows where a and b are non-NULL.

### 10.2. NULL in Joins and Equality

NULL = NULL does not yield TRUE in standard SQL. If the engine supports null-safe equality like IS NOT DISTINCT FROM, the optimizer must preserve that exact operator semantics.

### 10.3. Schema Constraints Can Narrow Test Domains Only When Proven

If a column is guaranteed NOT NULL by a database constraint, optimizations valid only on non-null domains may apply. Tests must include schema metadata plus a negative test ensuring the pass backs off when metadata is missing or nullable.

## 11. Floating-Point, Decimal, and Overflow

Algebraic rewrites can alter arithmetic results due to number representations.

### 11.1. Floating-Point Addition Is Not Strictly Associative

~~~text
(a + b) + c
~~~

can differ from:

~~~text
a + (b + c)
~~~

due to rounding. An optimizer regrouping additions can introduce small differences that matter near decision thresholds.

### 11.2. Decimals Still Have Scale and Rounding

BigDecimal or SQL DECIMAL provides cleaner semantics than binary floating-point, yet division, scale, rounding modes, and precision limits still require testing.

### 11.3. Integer Overflow

When integers have bounded domains, a + b can overflow. Constant folding and reassociation must follow exact language/engine semantics: wrapping, checked exceptions, or numeric promotion.

### 11.4. Tolerances Must Be Justified

Never pick arbitrary epsilons just to make tests pass. If the contract permits approximation, define tolerances from units, scale, algorithms, and business impact; otherwise require exact comparison.

## 12. Ordering, Duplicates, and Result Limits

Some optimizations preserve the value set yet alter ordering or multiplicity.

### 12.1. Bag Semantics

SQL preserves duplicates by default unless DISTINCT is specified. Comparing outputs with a Set ignores multiplicity and hides bugs.

### 12.2. ORDER BY and Stable Ordering

If a query specifies ORDER BY, the optimizer must respect sort keys and tie rules. When sorting on a non-unique key, order among tied rows may be unspecified; tests should assert only what the contract guarantees.

### 12.3. LIMIT and TOP-N

Reordering sort, distinct, filter, and limit frequently alters results. Create fixtures with duplicates, ties, and elements right at the N boundary.

### 12.4. Parallel Execution

Outputs may share the same elements while emitting in a different order. Determine whether the API commits to encounter order before normalizing outputs for comparison.

## 13. Time and Nondeterminism

Expressions depending on current time, randomness, sequences, or external state cannot blindly be treated as pure.

### 13.1. Fix the Clock in Tests

Instead of calling now() in multiple nodes, pass a fixed evaluatedAt timestamp into both versions. If the optimizer merges or defers evaluations, both programs still observe the same instant.

### 13.2. Timezones and Daylight Saving Time

Rewriting date/time expressions must test:

- UTC and offsets;
- timezones with daylight saving time;
- midnight day rollovers;
- half-open time intervals;
- timestamp precision;
- late-arriving events.

### 13.3. Random and Sequences

If an expression calls random or sequences, changing evaluation counts changes outcomes. Optimizers must track function volatility and never merge or reorder volatile calls when semantics require preserving invocation counts.

### 13.4. Snapshot Consistency

Both differential branches must read the exact same data snapshot. If data mutates between runs, mismatches reflect shifting inputs rather than optimizer defects.

## 14. Side Effects and Exceptions

Optimizer passes are far easier to prove safe when transforming pure expressions. With side effects, execution order and counts must be explicitly defined.

### 14.1. Do Not Merge Effectful Functions

~~~text
auditAndCheck(order) AND isEligible(order)
~~~

If auditAndCheck is dropped due to short-circuiting or called a different number of times after optimization, observable behavior changes. Separate auditing into an explicit effect step after making the decision.

### 14.2. Exception Timing

Constant folding can shift runtime errors to compile time. Predicate pushdown can evaluate expressions on rows that previously short-circuited away. Define the error contract and apply rewrites only when error semantics remain compatible.

### 14.3. Idempotency Does Not Imply Equivalence

An idempotent effect may be safe to retry, yet running it extra times can still alter logs, costs, or audit events. Tests must verify both output and effect counts when contracted.

## 15. Testing Rewrites on AST/IR

When an optimizer operates over an AST or intermediate representation, tests can span three layers.

### 15.1. Unit Tests per Rewrite Rule

Feed a before-AST into the pass and assert the output AST matches the target shape:

~~~text
AND(x, TRUE)  -> x
OR(x, FALSE)  -> x
~~~

This verifies that the pass performs the rewrite; it does not yet prove the rewrite preserves semantics across all inputs.

### 15.2. Semantic Tests

Evaluate both the original and rewritten ASTs over generated datasets and compare Obs. This is true equivalence testing.

### 15.3. Negative Applicability Tests

Feed ASTs containing volatile functions, nullable fields, or unsupported operators into the pass. Verify the optimizer refuses unsafe rewrites or emits appropriate diagnostics.

### 15.4. Optimizer Idempotence

Many optimizers expect re-running a pass leaves the AST unchanged:

\[
T(T(P)) = T(P)
\]

This is a helpful property, though not every individual pass must be idempotent in isolation. When passes run in phases or iterative canonicalization, define stopping conditions and test convergence instead of assuming idempotence blindly.

## 16. Testing Multi-Pass Optimizer Pipelines

A program may traverse a pipeline of passes:

~~~text
Parse
  -> Type check
  -> Constant fold
  -> Predicate simplify
  -> Pushdown
  -> Join reorder
  -> Code generation
~~~

Each pass can be right individually yet fail in combination if a later pass misreads metadata or an earlier pass discards required info.

### 16.1. Verify After Every Pass

In debug pipelines, inspect the IR after each pass and check invariants:

- AST is well-formed;
- type checking still passes;
- no references point to pruned fields;
- effect/volatility metadata stays intact;
- source spans or lineage suffice for diagnostics.

### 16.2. End-to-End Pipeline Tests

Run source text through the full optimization pipeline and compare against a reference interpreter. This uncovers cross-pass interaction bugs.

### 16.3. Pass Ordering

Some passes must run after others. For instance, type inference may need to finish before type-dependent rewrites. Document dependencies and test orchestration order; never depend on accidental registration order.

### 16.4. Randomize Pass Order When Allowed by Contract

If two passes are declared independent, try alternative application orders to expose hidden dependencies. Do this only for passes with compatible preconditions; never randomize passes with mandatory ordering.

## 17. Testing Constraint Solvers

In constraint programming, a rewrite may preserve the solution set while changing the search path.

### 17.1. Solution-Set Equivalence

On small finite domains, enumerate every assignment and check:

\[
Solutions(C) = Solutions(T(C))
\]

This is a strong oracle for constraint rewrites.

### 17.2. Comparing Only One Solution Is Insufficient

Two constraint sets may share the same solution set while the solver picks different solutions due to heuristics. If the contract only needs any valid solution, that is fine. If an optimal solution or stable tie-breaker is needed, test objectives and selected solutions.

### 17.3. Timeouts and Solvability

Reordering constraints can preserve solutions while making the solver drastically slower or causing timeouts. Correctness and performance need separate test suites:

- correctness of the solution set;
- runtime, memory, and solved/unsolved status under budgets.

### 17.4. Unsat Cores and Diagnostics

If the solver reports explanations for contradictions, rewrites may change the explanation or listed constraints. If unsat cores are part of the published API, test diagnostic semantics/stability per contract.

## 18. Testing SQL and Java Streams on the Same Dataset

One module may expose multiple backends for the same specification. Build a standard fixture and execute across backends.

~~~text
Specification
   |
   +--> SQL compiler --> Database result
   |
   +--> Java evaluator --> In-memory result
   |
   +--> Stream pipeline --> Stream result
~~~

### 18.1. Align Data Types

Before comparing, define mappings among SQL DECIMAL, Java BigDecimal, timestamps, NULLs, and enums. Never coerce everything to String, as stringification hides type or precision bugs.

### 18.2. Compare Duplicates and Ordering

Normalize as bags when ORDER BY is absent; preserve sequences when APIs specify encounter order; compare keys and values for record outputs.

### 18.3. Test Against Real or Compatible Databases

Mock databases do not test query planners, NULL semantics, collation, or dialects. Critical integration tests should run against supported database versions.

### 18.4. Never Assume SQL and Java Share Default Semantics

Java Booleans lack SQL's UNKNOWN. String comparisons, timezones, and numeric overflow also differ. When multiple backends execute one specification, define neutral semantics and write consistent adapters.

## 19. Performance Testing and Regression Detection

Once correctness passes, measure performance on representative data.

Metrics to track:

- wall-clock latency;
- throughput;
- CPU time;
- peak memory;
- read/write counts;
- intermediate row counts;
- query plans and index usage;
- state size and checkpoint duration;
- compilation/optimization time.

### 19.1. Benchmarks Do Not Prove Correctness

A faster benchmark never proves outputs are right. Always pass equivalence suites before benchmarking.

### 19.2. Benchmark Data Must Be Representative

Include skewed distributions, realistic cardinalities, duplicates, NULLs, payload sizes, warm/cold caches, and appropriate concurrency. Query planners choose different plans when statistics shift.

### 19.3. Use Controlled Regression Thresholds

Do not fail builds over minor wall-clock noise on shared CI runners. Use stable benchmarks, repeated runs, justified thresholds, and trend tracking.

## 20. Regression Corpus and Bug Reproduction

Every optimizer bug discovered should become a lasting fixture.

A regression case should capture:

- source query or DSL;
- relevant schema and metadata;
- minimal input data reproducing the bug;
- optimizer pass and configuration;
- expected output or invariant;
- random seed if generated by a property test;
- engine/database version if it affects semantics.

### 20.1. Shrink Failing Tests into Small Examples

When a property test detects a mismatch, use shrinking to reduce tables, rows, fields, and AST nodes. A compact case lets reviewers clearly see the faulty transformation.

### 20.2. Keep Tests at the Right Layer

If the bug came from a Boolean rewrite, add a unit/semantic test for that pass. If the bug occurred only when multiple passes interacted, keep an end-to-end regression test as well. Do not dump every regression into giant integration fixtures alone.

### 20.3. Never Delete Regression Fixtures Just Because a Pass Was Fixed

Fixtures are proof of bugs that occurred. Remove them only when semantics intentionally change and tests are replaced with the clear new contract.

## 21. Integrating Testing into the Optimizer Pipeline

A multi-layered regression gate can run:

1. Unit tests for lexer/parser/AST and individual rewrites.
2. Property tests on generators with fixed seeds in CI.
3. Differential tests with a reference evaluator.
4. Integration tests on real backends.
5. Stress tests for resource and state limits.
6. Benchmarks after correctness passes.

### 21.1. Gate by Pass Risk

Passes altering arithmetic, NULLs, or join semantics need heavier testing than passes merely renaming nodes. New passes can roll out behind feature flags, run in shadow mode, and compare outputs before becoming defaults.

### 21.2. Shadow Execution

In shadow mode, the system runs both the old path and the optimized path on the same snapshot while returning only one result to users. The other result is compared and mismatches logged. Never shadow-run pipelines with side effects that cannot be safely duplicated.

### 21.3. Canary and Rollback

When rolling out a new optimizer, enable it for a small share of traffic, monitoring mismatches, errors, latency, and resources. If invariants break, disable the pass or roll back the release.

## 22. Common Testing Mistakes

- **Testing only AST output:** achieving the expected tree shape does not prove semantic equivalence.
- **Testing only a few happy-path fixtures:** misses NULLs, duplicates, overflow, and edge values.
- **Using the same implementation as the oracle:** both sides can share the same bug.
- **Comparing as Sets when duplicates matter:** hides dropped or duplicated rows.
- **Ignoring output ordering:** violates ordered-stream contracts.
- **Applying two-valued Boolean laws to SQL without UNKNOWN:** breaks rewrites on NULLs.
- **Ignoring function volatility:** merges or reorders clock/random calls.
- **Failing to lock snapshots:** causes differential mismatches when data mutates between runs.
- **Using arbitrary epsilons:** masks genuine arithmetic discrepancies.
- **Treating equal solution sets as equal selected solutions:** ignores objectives and tie-breakers.
- **Benchmarking only after optimization:** neglects correctness verification first.
- **Failing to save seeds and minimized inputs:** makes bugs hard to reproduce.
- **Shadow-running side effects:** duplicates writes or published events.
- **Never testing pass combinations:** individual passes work, yet the pipeline breaks.

## 23. Workflow for Testing an Optimizer Pass

When adding or modifying a pass, follow these steps:

1. Write before/after rewrite rules and applicability preconditions.
2. Identify observable semantics to preserve.
3. Document assumptions on schemas, types, NULLs, ordering, volatility, and context.
4. Write unit tests confirming the rewrite shape.
5. Write negative tests confirming the pass rejects unsafe cases.
6. Build an independent reference evaluator or oracle.
7. Generate inputs via property-based tests and check differential equivalence.
8. Add metamorphic properties aligned with semantics.
9. Run the regression corpus and end-to-end pipeline.
10. Measure performance separately after correctness passes.
11. Record seeds, minimal inputs, and engine versions for any mismatch.
12. Enable the pass only after required gates pass.

~~~mermaid
flowchart TD
    A["Optimizer rewrite rule"] --> B["State assumptions and contract"]
    B --> C["Unit test: expected rewrite"]
    C --> D["Negative applicability tests"]
    D --> E["Reference vs optimized execution"]
    E --> F["Property / differential / metamorphic tests"]
    F --> G["Regression and integration suite"]
    G --> H{"Equivalent?"}
    H -->|"No"| I["Minimize case and fix pass"]
    I --> C
    H -->|"Yes"| J["Benchmark performance"]
    J --> K["Canary / release gate"]
~~~

## 24. Self-Check Exercises

### Exercise 1: Choosing the Equivalence Level

An optimizer alters output order while keeping all rows intact. When does it pass? When does it fail? Contrast SQL without ORDER BY against a Java Stream with encounter order.

### Exercise 2: Independent Oracle

Design a reference evaluator for a DSL supporting AND, OR, NOT, and comparisons. How do you ensure the evaluator avoids sharing the helper modified by the optimizer?

### Exercise 3: NULL Semantics

Verify the law NOT (p OR q) = NOT p AND NOT q where p, q take TRUE, FALSE, and UNKNOWN. Write out the necessary truth table.

### Exercise 4: Predicate Pushdown

A query has an outer join and a filter in WHERE. Construct a fixture with unmatched rows on the right side and explain why pushing predicates between ON and WHERE can alter results.

### Exercise 5: Floating Point

Find three numbers making (a + b) + c differ from a + (b + c). Explain why optimizers need dedicated rules for floating-point arithmetic.

### Exercise 6: Property-Based Testing

Design a generator for Order with NULLs, duplicates, negative/zero/positive totals, and empty item lists. Which properties compare filters before and after optimization?

### Exercise 7: Constraint Solvers

Two constraint sets share the same solution set, yet the solver returns two different solutions. When is this a pass, and when is it a fail? Consider objectives and tie-breakers.

### Exercise 8: Side Effects

A pass merges two calls to auditAndCheck. State the conditions for a safe rewrite and design a negative test when the function is impure.

### Exercise 9: Regression Gate

Propose the test layers required before enabling a new join-reordering pass in production. Explain the roles of differential tests, integration tests, and benchmarks.

## 25. Key Takeaways

Equivalence testing before and after optimization must state clearly which semantics must hold: values, result sets or sequences, errors, timing, and side effects. Clean rewritten ASTs or faster benchmarks alone do not prove an optimizer is right. Use independent reference implementations, differential testing, property-based testing, metamorphic relations, and regression corpora across both normal and boundary data.

Every rewrite must document applicability conditions and verifiable assumptions. Pay special attention to SQL NULLs, duplicates, ordering, numeric precision, overflow, function volatility, event time, and stateful operations. For constraint solvers, distinguish the solution set from the selected solution; for pipelines with side effects, verify both effect counts and ordering. Measure performance and enable optimizers only after appropriate correctness gates pass.
