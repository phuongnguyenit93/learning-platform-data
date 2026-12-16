# Property-Based Testing Instead of Only a Few Fixed Examples

## Objectives

After this lesson, you will be able to:

- Distinguish example-based testing from property-based testing.
- Translate rules of a declarative system into testable properties.
- Design generators that produce diverse, structured, and intentional data.
- Understand shrinking, seeds, and how to reproduce bugs triggered by automatically generated inputs.
- Test invariants of queries, stream pipelines, DSLs, constraint solvers, and desired-state reconcilers.
- Apply metamorphic testing when an exact oracle is hard to write for every input.
- Compare outputs across interpreters, optimizers, and backends using differential testing.
- Test properties concerning ordering, multiplicity, nulls, time, and side effects.
- Combine property-based testing with example-based, boundary, integration, and regression tests.
- Build a test suite that is reproducible, diagnosable, and faithful to system semantics.

## 1. Why a Few Fixed Examples Are Not Enough

Example-based testing selects specific inputs and verifies expected outputs.

Example testing an order-filtering function:

~~~java
@Test
void returnsPaidOrdersAboveThreshold() {
    List<Order> input = List.of(
        new Order("A", new BigDecimal("120"), Status.PAID),
        new Order("B", new BigDecimal("80"), Status.PAID),
        new Order("C", new BigDecimal("150"), Status.PENDING)
    );

    List<Order> result = filterPaidAbove(input, new BigDecimal("100"));

    assertEquals(List.of("A"), result.stream().map(Order::id).toList());
}
~~~

This test is useful because it describes an easy-to-follow scenario. Yet it checks only a tiny dataset:

- No empty list.
- No multiple orders with identical values.
- No threshold equal to 0.
- No decimals with differing scales.
- No data right near the threshold.
- No large lists or randomized orders.

A bug may only surface when inputs take an unusual shape that the test author did not anticipate.

Property-based testing adds a complementary approach: state a rule that must hold across many inputs in a defined domain, and let the framework generate numerous cases to test that rule.

### 1.1. Examples and Properties Answer Two Different Questions

- Example-based tests ask: "Given this input, does it produce the expected output?"
- Property-based tests ask: "For every valid input generated within the domain, does this rule still hold?"

The two approaches complement one another. Fixed examples are readable and tie directly to specific requirements. Property tests explore broad input combinations and frequently uncover edge cases the author did not foresee.

## 2. What Is Property-Based Testing?

A property is a testable statement about a program's behavior.

For a sort function:

- The result is in non-decreasing order.
- The result contains the exact same input elements, including duplicates.
- Sorting an already sorted result again leaves the result unchanged.
- Length remains unchanged.

For a filter function:

- Every element in the result satisfies the predicate.
- The result contains only elements present in the input.
- Relative order is preserved if the contract specifies a stable filter.
- Filtering with an always-true predicate returns the entire input.

For a query optimizer:

- The post-optimization plan yields results equivalent to the pre-optimization plan.
- Predicate pushdown does not alter the result set when the transformation is valid.
- Projection pushdown retains all fields needed by downstream operators.

For a desired-state reconciler:

- Reconciliation moves actual state closer to desired state per contract.
- Repeated reconciliation once desired state is reached produces no unnecessary changes.
- Out-of-scope resources are never modified.

### 2.1. Properties Need an Applicability Domain

Do not state absolute properties when a rule holds only under specific assumptions.

For example, "sort always preserves element order" is true only if the API promises a stable sort. "filter(P).filter(Q) equals filter(P AND Q)" requires pure predicates, matching null semantics, and the same data source.

A good property clearly specifies:

- Which inputs are considered valid?
- What are the preconditions?
- Which outputs or invariants must hold?
- Are there limits regarding order, multiplicity, precision, or side effects?

## 3. Translating Declarative Requirements into Properties

A declarative system typically accepts a description such as a query, rule, constraint, or desired state and lets an engine execute it. Tests should therefore focus on specification semantics and verify that the engine does not alter the meaning.

Workflow:

1. Write the rule in business terms.
2. Identify the input domain and assumptions.
3. Identify the output or invariant to preserve.
4. Choose how to generate representative inputs.
5. Write an independent oracle or a multi-run relation.
6. Generate many inputs and verify the property.
7. On failure, preserve the seed and shrunk input for reproduction.
8. Turn discovered bugs into permanent regression tests.

Example requirement: "Query paid orders whose total amount is greater than or equal to a threshold."

This can be expressed as a property:

~~~text
For every generated dataset and threshold:
  every returned order is PAID
  every returned order has total >= threshold
  no qualifying input order is omitted
  no input order is duplicated by the query engine
~~~

If the query contract does not guarantee order, the property should not compare lists by position. Compare multisets or specify an ORDER BY.

## 4. Generators: Producing Intentional Inputs

Generators produce data for the framework to test properties. Good generators produce both typical cases and edge cases while maintaining domain invariants when testing post-construction logic.

### 4.1. Generating Integers and Decimals

Example with jqwik:

~~~java
@Provide
Arbitrary<Integer> quantities() {
    return Arbitraries.integers().between(-10, 1000);
}
~~~

If you only want valid quantities:

~~~java
@Provide
Arbitrary<Integer> validQuantities() {
    return Arbitraries.integers().between(1, 1000);
}
~~~

If you only generate valid inputs, tests can miss rejection of bad data. Usually maintain two generator groups:

- Valid generators to test normal behavior and invariants.
- Invalid generators to test validation and error handling.

For money, use BigDecimal or a domain money type with explicit scale/currency instead of double.

### 4.2. Generating Domain Objects

Suppose we have:

~~~java
enum Status {
    PENDING,
    PAID,
    CANCELLED
}

record Order(
    String id,
    BigDecimal total,
    Status status
) {}
~~~

A jqwik generator can combine field generators:

~~~java
@Provide
Arbitrary<Order> orders() {
    return Combinators.combine(
        Arbitraries.strings().alpha()
            .ofMinLength(1).ofMaxLength(12),
        Arbitraries.bigDecimals()
            .between(BigDecimal.ZERO, new BigDecimal("100000")),
        Arbitraries.of(Status.values())
    ).as(Order::new);
}
~~~

To generate lists:

~~~java
@Provide
Arbitrary<List<Order>> datasets() {
    return orders().list().ofMaxSize(100);
}
~~~

This generator creates lists that may be empty and up to size 100. If you need to test duplicate IDs, unordered data, or large datasets, create specialized generators for those structures.

### 4.3. Generators Must Reflect the Real Domain

A generator that only produces short ASCII strings will not test Unicode, long strings, or escape characters. A generator producing only positive numbers will not test validation rejecting negative numbers.

Treat the generator as part of test design:

- Does the value set represent production data?
- Does it produce boundary values?
- Does it produce interacting field combinations?
- Does it produce malformed structures?
- Does it generate large sizes and skewed distributions?

### 4.4. Generating Relational Structures

Some inputs cannot generate fields independently:

- startDate must precede endDate.
- Sum of line items must equal total.
- Nodes in a graph must reference existing IDs.
- Events need timestamps and partition keys.
- Constraint solvers need both satisfiable and unsatisfiable constraint sets.

You can generate a simple seed and derive dependent fields from it. This preserves invariants and avoids discarding most inputs as nonsensical.

## 5. Shrinking: Minimizing Failing Inputs

When a framework finds an input that breaks a property, it usually tries to shrink the input to find a simpler example that still reproduces the bug. This process is called shrinking.

For example, a bug might occur only on an 80-element list. The framework can gradually reduce it:

~~~text
[Order A, Order B, Order C, ..., Order 80]
                  |
                  v
       [Order A, Order C, Order 17]
                  |
                  v
              [Order 17]
~~~

If the bug still triggers with a single element, understanding the root cause becomes far easier.

For integers, a shrinker might try 0, 1, or smaller magnitudes. For strings, it may shorten strings or simplify characters. For objects, it can shrink individual components.

### 5.1. Why Shrinking Matters

Without shrinking, a property test might catch a bug yet hand you an unreadable, giant input. Shrinking turns random failures into minimal examples suitable for regression tests.

### 5.2. Generators and Shrinkers Must Cooperate

If a generator creates data with cross-field invariants, the shrinker must preserve those invariants or shrink structurally.

For example, if a generator creates an interval where start precedes end, shrinking the two timestamps independently can yield an invalid interval. Shrink one value and derive the other, or use a type representing valid intervals.

Avoid overusing post-generation filters to discard invalid inputs. Overly strict filters force excessive retries and reduce exploration effectiveness.

## 6. Seeds, Reproducibility, and Try Counts

Property-based testing usually uses a random seed to generate inputs. When a test fails, the framework should print the seed or failing sample for replay.

Retain:

- Framework and version.
- Seed.
- Try count.
- Shrunk input.
- Environment or clock affecting results.
- Code and schema versions.

Avoid uncontrolled randomness such as Math.random() or wall-clock time inside properties. Use framework generators and controllable clocks.

Higher try counts increase bug-finding odds at the cost of runtime. Allocate them wisely:

- Fewer tries for tests running on every commit.
- More tries for nightly or deep pipelines.
- Fixed regression suites for previously discovered bugs.

Increasing try counts never substitutes for generator and property quality.

## 7. jqwik Example: Testing a General Rule

Simple example: reversing a list twice must return the original list.

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ListProperties {

    @Property
    void reversingTwiceReturnsOriginal(@ForAll List<Integer> values) {
        List<Integer> once = new ArrayList<>(values);
        Collections.reverse(once);

        List<Integer> twice = new ArrayList<>(once);
        Collections.reverse(twice);

        assertEquals(values, twice);
    }
}
~~~

The framework generates many lists, including empty lists, singletons, duplicates, and longer lists. The property needs no manual enumeration of cases.

### 7.1. Testing Idempotence

A normalization operation may require:

~~~text
normalize(normalize(x)) = normalize(x)
~~~

Example:

~~~java
@Property
void normalizationIsIdempotent(@ForAll("rawNames") String input) {
    String once = normalize(input);
    String twice = normalize(once);

    assertEquals(once, twice);
}
~~~

The rawNames provider could use Arbitraries.strings().alpha().ofMinLength(0).ofMaxLength(40) in this example. This property fits if normalize is defined as stable canonicalization. If a second run intentionally mutates data further, the property does not apply and the contract should be updated.

## 8. Properties for Query and Filter Engines

A query engine accepts a declarative description and returns a result set. Properties can be checked independently of execution mechanics.

### 8.1. Every Returned Item Must Satisfy the Predicate

For a query filtering PAID orders with total >= threshold:

~~~text
For every order in result:
  order.status = PAID
  order.total >= threshold
~~~

This is soundness: the engine does not return records failing the condition.

### 8.2. No Valid Result Is Omitted

Second property:

~~~text
For every input order:
  if order satisfies predicate
  then it appears in result with the same multiplicity
~~~

This is completeness relative to the defined query semantics. Checking soundness alone misses bugs where the engine returns an empty list for every input.

### 8.3. Multiplicity Preservation

SQL uses bag semantics in many queries: duplicate rows may persist without DISTINCT. Therefore, properties must distinguish sets from multisets.

If the input has two orders identical across selected columns, the query may return two matching rows. Do not compare via Set if the contract requires preserving duplicates.

### 8.4. Result Ordering

If a query lacks ORDER BY, SQL guarantees no row order. Tests must not assert a specific order.

If the contract specifies ORDER BY, check:

- Ascending/descending order is accurate.
- Tie-breakers are defined.
- Null ordering is clear.
- Whether rows tied on sort keys require stable ordering.

Property tests must mirror the contract rather than enforcing accidental behavior of one database.

### 8.5. Example Testing Against a Reference Model

One technique compares the engine against a simple reference implementation:

~~~java
@Property
void queryMatchesReference(
        @ForAll("datasets") List<Order> rows,
        @ForAll("thresholds") BigDecimal threshold) {

    List<Order> expected = new ArrayList<>();

    for (Order order : rows) {
        if (order.status() == Status.PAID
                && order.total().compareTo(threshold) >= 0) {
            expected.add(order);
        }
    }

    List<Order> actual = queryEngine.findPaidAtLeast(rows, threshold);

    assertEquals(frequencies(expected), frequencies(actual));
}
~~~

Here frequencies builds a map from value to occurrence count, comparing multisets independently of order. The reference model should be simple and independent of the engine under test; sharing the same algorithm risks repeating the same bug on both sides.

In the test class, datasets can reuse the provider defined in the Generator section; thresholds and the frequency counter can be written as:

~~~java
@Provide
Arbitrary<BigDecimal> thresholds() {
    return Arbitraries.bigDecimals()
        .between(BigDecimal.ZERO, new BigDecimal("100000"));
}

static <T> Map<T, Long> frequencies(List<T> values) {
    return values.stream().collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));
}
~~~

This example requires importing Map, List, Function, and Collectors from the Java standard library along with jqwik annotations/APIs. If the query backend returns rows in unspecified order, compare multisets as shown; if the contract specifies ORDER BY, test ordering separately.

## 9. Metamorphic Testing for Declarative Systems

Some systems cannot easily supply an oracle for every input. For example, a query optimizer has many valid plans and outputs may be huge.

Metamorphic testing checks relationships among outputs of multiple runs after transforming inputs or expressions according to a known rule.

### 9.1. Chained vs. Combined Filters

For pure predicates P and Q:

~~~text
filter(Q, filter(P, rows))
=
filter(P AND Q, rows)
~~~

This property verifies filter and optimizer semantics.

Conditions:

- P and Q are pure with no side effects.
- Same null semantics.
- Same data source and snapshot.
- Order and multiplicity are preserved per contract.

If predicates have side effects or observable errors, evaluation order may differ and the transformation is no longer equivalent.

### 9.2. Adding Filter Conditions Never Enlarges Results

Under identical semantics:

~~~text
size(filter(P AND Q, rows))
<=
size(filter(P, rows))
~~~

This property needs no exact oracle yet catches bugs where a combined filter returns extra records.

### 9.3. Sort Idempotence

~~~text
sort(sort(rows)) = sort(rows)
~~~

Precondition: the comparator is consistent and sort keys do not mutate between runs.

### 9.4. Projection and Field Dependencies

If a query returns only fields A and B, changing field C must not alter the result, provided C plays no role in filtering, joining, ordering, authorization, or side effects.

This property detects query engines accidentally depending on unrelated fields.

## 10. Testing Optimizers via Equivalence Properties

An optimizer rewrites execution plans to reduce cost while preserving semantics.

Example:

~~~text
Plan A: Scan -> Filter -> Project
Plan B: Scan -> Project-needed-fields -> Filter -> Project
~~~

Both plans are equivalent only if projection preserves every field required by the filter and downstream operators.

### 10.1. Original Plan vs. Optimized Plan

Generate random datasets and queries, then check:

~~~text
execute(originalPlan, data)
=
execute(optimizedPlan, data)
~~~

This is the core property of an optimizer.

### 10.2. Predicate Pushdown

Pushing filters closer to the source reduces intermediate data:

~~~text
Scan -> Join -> Filter
~~~

can be transformed into:

~~~text
Scan -> Filter -> Join
~~~

However, this is valid only when the predicate references fields from one side, does not alter outer join semantics, and has no side effects.

### 10.3. Join Reordering

Inner joins are generally associative relationally under proper assumptions, whereas outer joins, null semantics, and duplicate behavior complicate rewrites.

Do not assert "reordering joins always gives the same result." Restrict the property to join types and conditions the optimizer genuinely guarantees.

### 10.4. Differential Testing

When multiple execution backends exist:

- Interpreter.
- SQL backend.
- In-memory engine.
- Distributed engine.

Run the same queries and generated datasets across each backend and compare outputs under shared semantics.

Normalize intentional differences such as row order, decimal precision, timezones, and null handling. Otherwise tests may emit false alarms or overlook real bugs.

## 11. Properties for Java Streams and Collection Pipelines

A Java Stream pipeline can be verified using general properties.

Filter:

- Output contains only elements matching the predicate.
- No extra elements are invented.
- Relative order is preserved if the source and contract require it.
- An always-true predicate preserves the input.
- An always-false predicate returns an empty list.

Map:

- Output count equals input count if the mapper does not drop elements.
- Each output corresponds to mapping the input at the same position if order is preserved.
- Pure mappers apply according to defined semantics.

Distinct:

- No two elements remain equal under the equality contract.
- Every output value appeared in the input.
- First-encounter order may be preserved depending on stream type and API.

Reduce:

- Output matches combination per contract.
- Identity must act as a neutral element.
- Combiner must be compatible with accumulator under parallel execution.

### 11.1. Associativity and Parallel Reduction

Parallel reduction splits inputs into partitions and combines results.

If combine is not associative:

~~~text
combine(combine(a, b), c)
!=
combine(a, combine(b, c))
~~~

then results can depend on how partitions are split.

For example, non-overflowing integer addition is associative. Floating-point addition can vary in rounding error when grouping changes. A reducer with side effects or order dependence is generally unsafe for parallel streams.

Property tests can generate varied partitioning layouts and verify outputs stay within tolerance or match per contract.

## 12. Properties for DSLs and ASTs

A DSL includes a parser, AST, type checker, and evaluator. Each layer can be checked with dedicated properties.

### 12.1. Parse, Pretty-Print, and Re-Parse

For valid ASTs:

~~~text
parse(prettyPrint(ast)) = normalize(ast)
~~~

If the formatter normalizes whitespace or parentheses, source text need not match character-for-character. What must hold is AST structure and semantics.

### 12.2. Round-Trip Serialization

If ASTs serialize to JSON or a binary schema:

~~~text
decode(encode(ast)) = ast
~~~

Test versioning, optional fields, enums, and nested nodes.

### 12.3. Type Checker Soundness

If the type checker confirms an expression has type BOOLEAN, the evaluator must return a Boolean value or a well-defined runtime error—never an unexpected type.

This property can be checked with generated valid ASTs and schema-compliant generated environments.

### 12.4. AST Invariants

Examples:

- UnaryExpr always has a non-null operand.
- BinaryExpr always has non-null left and right operands.
- Operators match their arity.
- Field references resolve in the symbol table.
- Typed ASTs carry a result type on every node.

Generate random ASTs from the grammar and check invariants prior to execution.

## 13. Properties for Constraint Solvers and Logic Rules

A constraint solver accepts variables and constraints, returning solutions or determining none exist under solver semantics.

Basic properties:

- Every returned solution satisfies all constraints.
- If the solver reports UNSAT, no solution exists within the modeled domain.
- If the solver reports SAT, at least one valid assignment is returned.
- With an optimization objective, the result satisfies constraints and has an objective no worse than a reference solution on small, exhaustively searchable domains.

### 13.1. Checking Soundness and Completeness

Soundness: the solver never returns an invalid solution.

Completeness: if a solution exists within the scope promised by the solver, it never falsely concludes no solution exists.

Full completeness is hard to verify on large domains. Generate small domains, search exhaustively by independent brute force, and compare with the solver.

### 13.2. Testing Logic Rules

For inference rules, check:

- Every conclusion derives from facts and rules.
- Adding an unrelated fact does not invalidate prior conclusions if the logic is monotonic.
- Re-running the rule engine produces no unintended duplicate effects beyond the contract.
- Rule order does not alter closure if the engine guarantees order-independent semantics.

Do not assume every rule engine is monotonic. Negation, absence checks, or side-effecting rules can break monotonicity.

## 14. Properties for Desired-State Reconciliation

A declarative controller compares desired state against observed actual state and creates actions to move toward the target state.

### 14.1. Idempotence

If actual equals desired:

~~~text
reconcile(desired, desired) = no-op
~~~

Once reconciliation reaches desired state, running again should emit no unnecessary changes if the environment has not changed.

### 14.2. Convergence

Under stable states and dependencies, repeated reconciliation should progress toward desired state or report why convergence cannot occur.

Do not claim every reconciler always converges. External controllers, resource quotas, broken dependencies, or conflicting controllers can prevent convergence.

### 14.3. Non-Interference

Changing the desired state of resource A should not mutate resource B if they have no dependency per contract.

This property catches controllers with overly broad selectors or ownership scopes.

### 14.4. Drift Correction

If actual state is altered outside the controller, the next reconcile must detect and repair drift per policy.

If a field is marked unmanaged or user-owned, the reconciler must not overwrite those edits. Properties must reflect the ownership model.

## 15. Properties for Time and Stream Windows

Stream processing has many rules tied to timestamps, watermarks, and late events. Check:

- Each event maps to the right window by boundary rules.
- An event at the end boundary of a half-open window belongs to the next window.
- Sum of counts across tumbling windows equals accepted event count if late events are not dropped or deduplicated.
- Sliding windows assign events only to windows whose intervals contain the timestamp.
- Events rejected past allowed lateness do not modify closed aggregates.
- When late events are accepted, output revisions reflect updated aggregates.
- Replaying the same inputs and watermark schedule yields deterministic results if promised by the engine.

### 15.1. Properties Must Specify Duplicate Semantics

If a stream uses at-least-once delivery, an event may arrive multiple times. Total counts can include duplicates unless the pipeline deduplicates by event ID or the sink is idempotent.

Do not write a property asserting "every event is counted exactly once" unless the system guarantees exactly-once or equivalent deduplication.

### 15.2. Use a Virtual Clock

Window tests should drive simulated clocks and watermarks. Never use sleep to wait for wall-clock time, because tests become slow and hard to reproduce.

## 16. Metamorphic Testing Without an Oracle

Metamorphic testing shines when outputs are too big or hard to compute independently.

| Transformation | Expected Relation | Precondition |
|---|---|---|
| Sort already sorted results again | Unchanged | Stable comparator |
| Normalize twice | Unchanged after first pass | Idempotent normalization |
| Add an AND predicate | Result set does not grow | Pure predicate, same null semantics |
| Increase limit | Previous result is prefix or subset | Stable ordering and same snapshot |
| Re-run reconcile | No-op after convergence | Unchanged actual/desired and dependencies |
| Parse after pretty-print | Equivalent AST | Semantics-preserving formatter |
| Partition dataset and combine aggregates | Equals whole-dataset aggregate | Valid aggregate combiner |

Metamorphic relations must follow from semantics, not intuition alone.

## 17. Testing Errors, Nulls, and Boundaries

Property generators should focus on error-prone values:

- Empty lists and singletons.
- Duplicates.
- Null or missing fields if permitted by contract.
- Min/max values.
- Very large and negative numbers.
- Decimals with differing scales.
- Unicode, whitespace, and very long strings.
- Timestamps right on window boundaries.
- Very late events or future timestamps.
- Graphs with cycles or isolated nodes.
- Contradictory constraints.
- Deeply nested ASTs.
- Queries with high cardinality.

Not every value needs to be accepted. For invalid inputs, the property may require the validator to reject safely, return the proper diagnostic category, and emit no side effects.

## 18. Testing Side Effects and Determinism

A declarative engine describes results, yet execution can emit side effects such as database writes, messages, or resource changes.

Check:

- Failed validation emits no side effects.
- Retries create no duplicates if the contract demands idempotency.
- Re-running pure queries on the same snapshot returns identical results.
- Caches never leak data across tenants.
- Optimizations do not alter invocation counts of effectful functions if semantics forbid it.
- Reconciliation modifies only owned resources.
- Cancellation leaves no partial state violating the contract.

If an engine allows effectful functions, properties must model an effect log or fake boundary instead of calling real services on every generated run.

### 18.1. Using Fakes and Models

Replace databases, clocks, brokers, or external APIs with observable fakes:

- Invocation counts.
- Call ordering.
- Payloads.
- Transaction commit/rollback.
- Retries and idempotency keys.

Fakes must preserve key dependency semantics. Overly simplistic fakes can mask concurrency or transaction bugs that only show up on real databases.

## 19. Combining Property Tests with Other Test Types

Property-based testing does not replace all other tests.

| Test Type | Role |
|---|---|
| Example-based | Document concrete business scenarios |
| Boundary test | Verify exact values at boundaries |
| Property-based | Verify general rules across many inputs |
| Metamorphic | Verify relationships across multiple runs |
| Differential | Compare multiple implementations/backends |
| Integration | Verify integration with databases, brokers, or frameworks |
| End-to-end | Verify behavior across the full system |
| Regression | Lock down discovered bugs so they do not recur |
| Load/stress | Measure throughput, memory, and behavior under load |

A practical strategy keeps example tests for critical rules, property tests for general invariants, integration tests for backend semantics, and regression tests for every bug found.

## 20. Organizing Property Tests in CI

Not every property test must run thousands of iterations on every commit.

You can split them:

- Pull request: small property suite, predictable runtime.
- Main branch: higher try counts.
- Nightly: diverse generators, large sizes, and fuzzing.
- Release: re-run saved failing seeds and integration suites.
- Performance pipeline: separate benchmarks, never mixed with correctness tests.

When a test fails:

1. Save the seed and framework version.
2. Save the shrunk input.
3. Determine whether the property or generator is buggy.
4. Reproduce with a regression test.
5. Fix the implementation—or the contract if the original assumption was wrong.
6. Keep the property to keep checking other inputs.

Never keep changing seeds just to make failures disappear. Save the failing seed and investigate.

## 21. Common Misconceptions

**"Property-based testing is just running random tests many times."** False. The heart of it is meaningful properties, input domains, and proper generators. Randomness is merely the exploration mechanism.

**"A property passing 1,000 inputs proves it holds for all inputs."** False. Tests give empirical evidence, not formal proof over the entire domain.

**"The more random the generator, the better."** False. Generators must create structured inputs covering important scenarios.

**"Only generate valid inputs."** Insufficient. You must also test validation and rejection of invalid data.

**"Shrinking only makes inputs shorter."** Not only that. Shrinkers must preserve or understand structural invariants so reduced examples remain meaningful.

**"Example-based tests are no longer needed."** False. Example tests document readable business scenarios; property tests explore broad input spaces.

**"Comparing result lists is always right."** False if queries do not promise ordering. Compare multisets or add ORDER BY.

**"Returning the same set of elements from an SQL query is enough."** Not necessarily. Duplicates, nulls, numeric precision, and collation are also part of semantics.

**"When an optimizer changes the plan, outputs may vary slightly."** False if the query contract mandates exact equivalence. Differences are valid only when semantics and tolerances are explicitly published.

**"Reconcile must always converge."** False if dependencies are unstable, permissions are missing, or another controller conflicts. Properties must state assumptions.

**"Exactly-once is the default stream property."** False. Check sources, checkpoints, sinks, and idempotency.

**"Random test failures cannot be reproduced."** False if you save the seed, shrunk input, and relevant environment details.

## 22. Property Test Design Workflow

When testing a declarative engine or DSL, follow these steps:

1. **Read the contract:** identify API semantics and assumptions.
2. **Choose invariants:** what must hold for outputs?
3. **Define the input domain:** valid, invalid, boundary, or stress.
4. **Write generators:** preserve cross-field relations and hit rare cases.
5. **Write an oracle:** independent reference model or metamorphic relation.
6. **Define equality:** ordering, duplicates, nulls, precision, and timezones.
7. **Run the property:** configure appropriate try counts and seeds.
8. **Inspect shrinking output:** find the smallest input explaining any bug.
9. **Check side effects:** ensure tests never touch unintended external systems.
10. **Reproduce bugs:** add regression examples and preserve seeds.
11. **Integrate into CI:** tier fast, deep, and nightly suites.
12. **Monitor generator quality:** verify input categories are actually explored.

## Conclusion

Property-based testing verifies program rules over many automatically generated inputs. It is especially valuable for declarative systems because query engines, optimizers, DSL interpreters, constraint solvers, and desired-state reconcilers all carry invariants expressible independently of implementation details.

The method's value lies not in sheer volume of random inputs, but in the quality of properties, generators, and oracles. Shrinking minimizes failures; seeds enable reproduction; metamorphic testing checks relations without direct oracles; differential testing spots divergences across backends.

Combine property tests with example, boundary, integration, and regression tests. When writing properties, state assumptions on nulls, ordering, multiplicity, precision, time, and side effects explicitly. Doing so catches unpredictable bugs while keeping test outcomes explainable and reproducible.
