# Adding Optimizations to a DSL and Testing Semantic Preservation

## Exercise Objectives

A DSL (Domain-Specific Language) often starts with a simple interpreter: parsing expressions, building a syntax tree, and evaluating each node. As expression complexity or data volume grows, we want optimizations to reduce computation, read less data, and leverage underlying engine capabilities. Every optimization risks altering results if it overlooks type rules, null values, ordering, numeric precision, or error behavior.

This exercise builds a small order-query DSL, then adds optimizations over the expression tree and query plan. We use the baseline evaluator as a reference oracle, compare results before and after optimization, and add property-based tests and performance measurements.

After this lesson, you will be able to:

- Define DSL semantics before writing an optimizer.
- Represent expressions as a typed AST and separate parser, validator, evaluator, and optimizer.
- Implement constant folding, boolean simplification, common subexpression elimination, predicate pushdown, and projection pruning.
- Identify conditions that make a transformation unsafe, such as nulls, overflow, volatile functions, ordering, or side effects.
- Test an optimizer with differential testing, property-based testing, and boundary cases.
- Measure performance gains and preserve provenance/explainability of results.

## 1. Defining the DSL and Semantic Contract

We build an order-reading DSL with an illustrative syntax:

```text
orders
  where status == "PAID"
    and total >= 100000
    and (country == "VN" or priority == true)
  select id, total, createdAt
  order by createdAt desc, id asc
  limit 50
```

The DSL describes the set of records to fetch. The engine decides how to read data, evaluate conditions, and organize physical operators. For the optimizer to transform expressions reliably, semantics must be documented as a contract upfront.

### 1.1. Data and Expression Semantics

In this version of the DSL, we specify:

- `id` and `status` are strings; `country` is a country-code string; `priority` is boolean; `total` is a `Decimal`; `createdAt` is a timezone-aware timestamp.
- No implicit coercion between string, integer, decimal, and boolean. Currency literals are parsed directly into `Decimal`, never through `double`.
- String comparison is exact and case-sensitive; no automatic Unicode normalization, locale switching, or language-specific collation. For case-insensitive comparisons, the DSL must use a function with explicitly defined semantics.
- Null values are supported, and ordinary comparisons with null evaluate to `UNKNOWN`, following SQL-style three-valued logic.
- `and`, `or`, and `not` follow the three-valued truth table. A filter retains a record only when the condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` are excluded.
- `order by` must have deterministic rules for nulls and tie-breaking. In the example, `createdAt desc` places nulls last; ties are broken by `id asc`. `id` is assumed unique.
- `limit` is a non-negative integer. `limit 0` returns an empty set.
- Expressions in `where` may only use registered operators and functions. The DSL forbids arbitrary expressions from performing I/O or mutating state.

Truth tables that must stay consistent across parser, evaluator, and optimizer:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

For example, `country == "VN"` when `country` is null yields `UNKNOWN`, rather than silently turning into `FALSE`. Changing how null is handled can change the query's result set.

### 1.2. Separating Processing Stages

A processing pipeline should have distinct stages:

1. **Parse:** turn DSL text into an AST, retaining source locations for error reporting.
2. **Validate and type check:** verify fields exist, operand types match, functions are permitted, and resource limits are respected.
3. **Normalize:** convert equivalent spellings into a canonical AST form.
4. **Optimize:** apply transformations governed by rules and safety preconditions.
5. **Plan:** pick an execution strategy, such as an in-process evaluator or pushing part of the query down to a database.
6. **Execute:** run the plan and produce results.

```mermaid
flowchart TD
    A[DSL text] --> B[Parser]
    B --> C[AST]
    C --> D[Validate and type check]
    D --> E[Normalized AST]
    E --> F[Optimizer]
    F --> G[Optimized AST or logical plan]
    G --> H[Planner]
    H --> I[Execution plan]
    I --> J[Execution engine]
    J --> K[Results]
```

Never optimize an AST that has not passed type checking. If `total` is a Decimal and the AST adds a string to it, the validator must fail before the optimizer attempts constant folding or type inference.

## 2. Building a Minimal AST Representation

The AST is a data structure representing the meaning of the DSL. It should not depend on how the user wrote whitespace or temporary variable names in the source text.

Abbreviated Java 17 example:

```java
enum ValueType {
    BOOLEAN, DECIMAL, STRING, INSTANT
}

sealed interface Expr permits BoolLiteral, DecimalLiteral,
        StringLiteral, FieldRef, Eq, Gte, Add, And, Or, Not {}

record BoolLiteral(boolean value) implements Expr {}
record DecimalLiteral(BigDecimal value) implements Expr {}
record StringLiteral(String value) implements Expr {}
record FieldRef(String name, ValueType type) implements Expr {}
record Eq(Expr left, Expr right) implements Expr {}
record Gte(Expr left, Expr right) implements Expr {}
record Add(Expr left, Expr right) implements Expr {}
record And(Expr left, Expr right) implements Expr {}
record Or(Expr left, Expr right) implements Expr {}
record Not(Expr inner) implements Expr {}
```

In a real implementation, each node can carry a `SourceSpan` linking back to its position in the DSL document. The validator verifies that `Eq` takes compatible operands, `Gte` applies only to ordered types, and `And`/`Or` take only boolean expressions. `ValueType` in the example is illustrative; it can be replaced with a richer type system supporting nullable types and business domain types.

A query can be represented as relational operators:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC NULLS LAST, id ASC,
      Filter(predicate,
        Scan(orders)))))
```

`Scan`, `Filter`, `Project`, `Sort`, and `Limit` form a logical plan. The logical plan describes query meaning. The planner can lower it to a physical plan such as an index scan, table scan, hash filter, or database query.

## 3. Establishing the Baseline Evaluator as Reference Oracle

Before adding an optimizer, build a simple, readable evaluator. This evaluator serves as the reference oracle during testing. It does not need to be fast yet, but it must obey the published semantics.

A type representing three-valued boolean results:

```java
enum Truth {
    TRUE, FALSE, UNKNOWN
}

static Truth and(Truth a, Truth b) {
    if (a == Truth.FALSE || b == Truth.FALSE) return Truth.FALSE;
    if (a == Truth.UNKNOWN || b == Truth.UNKNOWN) return Truth.UNKNOWN;
    return Truth.TRUE;
}

static Truth or(Truth a, Truth b) {
    if (a == Truth.TRUE || b == Truth.TRUE) return Truth.TRUE;
    if (a == Truth.UNKNOWN || b == Truth.UNKNOWN) return Truth.UNKNOWN;
    return Truth.FALSE;
}

static Truth not(Truth value) {
    return switch (value) {
        case TRUE -> Truth.FALSE;
        case FALSE -> Truth.TRUE;
        case UNKNOWN -> Truth.UNKNOWN;
    };
}
```

Comparison functions must handle nulls before comparing values:

```java
static Truth decimalGte(BigDecimal left, BigDecimal right) {
    if (left == null || right == null) return Truth.UNKNOWN;
    return left.compareTo(right) >= 0 ? Truth.TRUE : Truth.FALSE;
}
```

When filtering a record, retain it only if the outcome is strictly `Truth.TRUE`:

```java
if (evaluatePredicate(predicate, row) == Truth.TRUE) {
    result.add(row);
}
```

For tests to be meaningful, the baseline evaluator must be independent of the optimizer. Never share rewrite functions or optimized logic between the two sides being compared; otherwise, a bug in the optimizer could be mirrored in the oracle and go undetected.

## 4. First Optimization: Constant Folding

Constant folding precomputes expressions containing only constants. For example:

```text
total >= (40000 + 60000)
```

can be rewritten to:

```text
total >= 100000
```

At the AST level, the rule has the form:

```text
Add(DecimalLiteral(a), DecimalLiteral(b))
    -> DecimalLiteral(a + b)

Gte(FieldRef(total), DecimalLiteral(100000))
    -> unchanged
```

Simplified rewrite function example:

```java
Expr fold(Expr expr) {
    if (expr instanceof Add add) {
        Expr left = fold(add.left());
        Expr right = fold(add.right());
        if (left instanceof DecimalLiteral a
                && right instanceof DecimalLiteral b) {
            return new DecimalLiteral(a.value().add(b.value()));
        }
        return new Add(left, right);
    }

    if (expr instanceof And and) {
        return new And(fold(and.left()), fold(and.right()));
    }

    if (expr instanceof Or or) {
        return new Or(fold(or.left()), fold(or.right()));
    }

    if (expr instanceof Not not) {
        Expr inner = fold(not.inner());
        if (inner instanceof BoolLiteral literal) {
            return new BoolLiteral(!literal.value());
        }
        return new Not(inner);
    }

    if (expr instanceof Eq eq) {
        Expr left = fold(eq.left());
        Expr right = fold(eq.right());
        if (left instanceof StringLiteral a && right instanceof StringLiteral b) {
            return new BoolLiteral(a.value().equals(b.value()));
        }
        if (left instanceof BoolLiteral a && right instanceof BoolLiteral b) {
            return new BoolLiteral(a.value() == b.value());
        }
        return new Eq(left, right);
    }

    if (expr instanceof Gte gte) {
        Expr left = fold(gte.left());
        Expr right = fold(gte.right());
        if (left instanceof DecimalLiteral a
                && right instanceof DecimalLiteral b) {
            return new BoolLiteral(a.value().compareTo(b.value()) >= 0);
        }
        return new Gte(left, right);
    }

    return expr;
}
```

This is an illustrative slice; a complete optimizer needs a visitor or pattern matcher covering all nodes and handling the three-valued return type of comparisons. Constant folding may run only when the computation uses the exact same arithmetic rules as runtime. Never replace Decimal arithmetic with `double`, round at a different step, or fold a time-dependent function into a constant.

Functions in the DSL should carry metadata. Only `pure`, `deterministic`, and `total` functions qualify for constant folding. `now()`, `random()`, or functions reading external state are not constants even if they take zero arguments.

## 5. Second Optimization: Boolean Simplification

Several logical expressions can be simplified according to the defined truth tables:

```text
x AND TRUE  -> x
x OR FALSE  -> x
x AND FALSE -> FALSE
x OR TRUE   -> TRUE
NOT NOT x   -> x
```

These rules hold under the three-valued logic defined earlier. For example, `UNKNOWN AND FALSE` yields `FALSE`, and `UNKNOWN OR TRUE` yields `TRUE`. However, truth-table validity alone is insufficient for safety when expressions can fail. `x AND FALSE` and `x OR TRUE` eliminate evaluation of `x`, so they may only be applied if `x` is pure, deterministic, and total (never throws on valid typed inputs). `x AND TRUE`, `x OR FALSE`, and `NOT NOT x` preserve evaluation of `x`.

Example:

```text
(status == "PAID") AND TRUE AND (total >= 100000)
```

simplifies to:

```text
(status == "PAID") AND (total >= 100000)
```

Do not arbitrarily reorder expressions just because one looks cheaper. If the DSL contains fallible functions, volatile functions, or callbacks with side effects, reordering can alter observable errors or invocation counts. In this lesson's DSL, predicate expressions must be pure and side-effect-free; if extended to impure functions, the optimizer must preserve order and neither eliminate nor duplicate those calls.

## 6. Third Optimization: Predicate Pushdown

Predicate pushdown moves filters closer to the data source to reduce the number of records flowing through subsequent operators. For the order query, `status == "PAID"` and `total >= 100000` can be pushed down to the database if the database evaluates them with identical semantics.

Initial logical plan:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      Filter(predicate,
        Scan(orders)))))
```

If `Scan(orders)` is a database adapter supporting the relevant predicates, the planner can produce a physical plan:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      DatabaseScan(orders, pushedPredicate=predicate))))
```

The relational result is unchanged, yet the database can filter early and return only needed rows. This optimization pays off when predicates are selective and data transfer cost is significant.

Never push conditions down to the source if the two engines differ in semantics. Check:

- String comparisons may differ due to collation or case sensitivity.
- Nulls and three-valued logic must be handled equivalently.
- Timezones, timestamp types, and time precision must match.
- Decimal precision, scale, and rounding must match.
- Functions called in predicates must have identical definitions in both engines.
- Database data types and implicit casts must not alter outcomes.

If equivalence cannot be proven, keep the predicate in the DSL evaluator. Performance optimizations must never change the result set.

## 7. Fourth Optimization: Projection Pruning

Projection pruning eliminates unused columns to reduce I/O and memory usage. In the example, the final output needs only `id`, `total`, and `createdAt`; columns like billing address or internal notes need not be loaded if they do not participate in filters or sorting.

However, the optimizer must retain intermediate columns needed by predicates and sorting. If the predicate uses `status` and sorting uses `createdAt`, the minimal source scan plan still requires `id`, `total`, `createdAt`, and `status`:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      Filter(status == "PAID" AND total >= 100000,
        ScanColumns(orders,
          id, total, createdAt, status)))))
```

After filtering and sorting complete, the `status` column can be dropped from the final output. Such intermediate columns are sometimes called hidden columns in execution plans.

Never push `Project` past `Sort`, `Limit`, `Aggregate`, or other operators without proving that all required columns remain available and semantics are preserved. Projections containing computed expressions also require checking whether those expressions are pure, deterministic, and non-throwing.

## 8. Transformations Must Preserve Operator Ordering

An optimizer can apply many rewrites, yet not every pair of operators commutes.

### 8.1. Filter and Limit

In general:

```text
Limit(n, Filter(p, R))
```

is not equivalent to:

```text
Filter(p, Limit(n, R))
```

Suppose the source has 100 rows, the first 10 fail the condition, and row 11 passes. Filtering before limiting can return up to `n` matching rows; limiting before filtering might return fewer or zero rows. Therefore, never push a filter past a limit in this manner.

### 8.2. Filter and Sort

For pure, deterministic, non-throwing predicates, filtering before sorting generally yields the same result set as sorting before filtering, provided both operations use the same comparison rules. However, when `Limit` is present, reordering operators can change the resulting rows. The optimizer must transform the tree as a whole and prove equivalence rather than inspecting single nodes in isolation.

### 8.3. Filter and Project

A filter can be pushed past a projection if every field required by the predicate still exists in the intermediate projection and can be mapped accurately. If the projection dropped `status`, the optimizer cannot evaluate `status == "PAID"` on that output. If the projection renames or computes fields, references must be rewritten according to the mapping.

### 8.4. Reordering AND Conditions

If all conditions are pure, deterministic, and non-throwing, `p AND q` can be reordered by cost or selectivity while preserving truth-table results. If `p` can throw or `q` has side effects, reordering changes observable behavior. A safe optimizer checks expression metadata before rewriting.

## 9. Attaching Metadata to DSL Functions

When a DSL supports extensible functions, the optimizer needs to know their properties. Example metadata:

```java
record FunctionMetadata(
    boolean pure,
    boolean deterministic,
    boolean total,
    boolean mayThrow
) {}
```

Classification examples:

| Function | Pure | Deterministic | Total | Constant-foldable |
|---|---:|---:|---:|---:|
| `lower("ABC")` | Yes | Yes | Yes for valid strings | Yes |
| `abs(Decimal)` | Yes | Yes | Yes on defined Decimal domain | Yes |
| `now()` | No | No | Yes | No |
| `random()` | No | No | Yes | No |
| `lookupCustomer(id)` | Not guaranteed | Not guaranteed | May fail on I/O | No |
| `sendNotification(x)` | No | No | May fail | Disallowed in predicates |

`total` means the function does not fail for any valid input of its declared types; the validator should reject contradictory metadata such as `total=true` alongside `mayThrow=true`. Metadata must come from a trusted registry, not from free-form policy declarations. Impure functions should appear only in execution stages with explicit permissions and contracts; never mix them into predicate ASTs that an engine might re-evaluate or parallelize.

## 10. Fifth Optimization: Common Subexpression Elimination

Common subexpression elimination (CSE) identifies repeated expressions within the same scope and computes them once. Example:

```text
(total + 10000 >= 200000)
  and (total + 10000 <= 300000)
```

can be rewritten to an IR form with a temporary binding:

```text
let adjustedTotal = total + 10000
in adjustedTotal >= 200000 and adjustedTotal <= 300000
```

Apply CSE only when the repeated expression is pure, deterministic, total, and receives identical inputs within the same snapshot of facts. Never share results of `now()`, `random()`, or functions reading external state. Never hoist an expression out of a conditional branch if doing so causes it to evaluate in cases where it previously would not. If the AST has scopes or bindings, CSE must respect variable scope and data lifetimes.

## 11. Building the Optimizer in Small Passes

Do not write one giant rewrite function holding every rule. Build independent, named, testable passes:

1. **Normalize:** standardize literal representations, types, and AST structure.
2. **Constant folding:** precompute safe constant expressions.
3. **Boolean simplification:** simplify logic expressions via truth tables.
4. **Common subexpression elimination:** share results of pure, deterministic, total expressions in the same scope.
5. **Predicate pushdown:** push filters to the data source when the adapter confirms semantic equivalence.
6. **Projection pruning:** read only columns needed for output and intermediate operators.
7. **Plan selection:** select physical operators based on data source capabilities and statistics.

```java
OptimizedPlan optimize(ValidatedQuery query, Catalog catalog) {
    Expr normalized = normalize(query.predicate());
    Expr folded = constantFold(normalized);
    Expr simplified = simplifyBoolean(folded);

    LogicalPlan logical = buildLogicalPlan(query, simplified);
    LogicalPlan pushed = pushPredicates(logical, catalog.capabilities());
    LogicalPlan pruned = pruneColumns(pushed, query.requiredColumns());

    return choosePhysicalPlan(pruned, catalog.statistics());
}
```

This structure is illustrative; each pass should return new nodes or existing immutable nodes without mutating the input AST in place. You can record node counts before/after, number of predicates pushed, number of pruned columns, and reasons rewrites were declined to aid observability.

Some optimizers iterate until a fixed point where no rewrites apply. In that case, define explicit termination criteria: maximum iteration cap, cycle detection via seen plan hashes, or pass ordering guaranteeing progress toward a normal form. If rewrites can regenerate prior structures, the optimizer risks infinite loops.

## 12. Testing Semantic Preservation

Optimizer tests must answer two independent questions:

- **Correctness:** does the optimized plan produce the exact same result as the original plan across the full semantic contract?
- **Usefulness:** does the optimized plan reduce execution cost on target workloads?

### 12.1. Golden Tests for Individual Rewrites

Create expected input/output AST pairs for each pass. Example:

```text
Input:
  And(Eq(Field(status), String("PAID")), BoolLiteral(true))

Expected:
  Eq(Field(status), String("PAID"))
```

For predicate pushdown, inspect the logical plan structure before and after, and confirm conditions are rejected when the adapter lacks matching null or collation support.

### 12.2. Differential Testing

Run the same query and dataset through two execution paths:

1. Parse/validate and run the baseline evaluator with the optimizer disabled.
2. Parse/validate, run the optimizer, and execute the optimized plan.

Compare results according to exact semantics: row contents, row count, order if `order by` is present, null values, and errors. If the query specifies no ordering, do not compare row sequence; compare as multisets because SQL and many engines guarantee no default order.

```java
List<Row> reference = referenceEngine.execute(query, dataset);
List<Row> optimized = optimizedEngine.execute(query, dataset);

assertEquals(reference, optimized);
```

The assertion above is valid only if the query has deterministic result ordering. For queries without `order by`, canonicalize or compare multisets so ordering differences are not misreported as semantic bugs.

### 12.3. Property-Based Testing

Randomly generate valid ASTs and small datasets containing diverse types, nulls, and boundary values. For each case:

- Run the reference evaluator and the optimized evaluator.
- Compare results under the query's semantics.
- Upon finding a discrepancy, shrink the input to find the minimal AST or dataset reproducing the bug.
- Save failing cases as permanent regression tests.

Generators should deliberately produce tricky shapes: nested predicates, multiple simultaneously true conditions, `UNKNOWN`, `limit 0`, tied sort keys, Decimals right at thresholds, and projections dropping fields used in filters.

### 12.4. Metamorphic Testing

Even without a separate oracle for every query, verify invariant relations:

- Optimizing twice must yield a plan equivalent to optimizing once (optimizer idempotence).
- `x AND TRUE` must yield the same result as `x` across all TRUE/FALSE/UNKNOWN values.
- Constant folding must never alter the result of constant expressions.
- Projection pruning must never drop fields required by filter, sort, or group.
- Disabling the optimizer must reproduce the reference execution path.

### 12.5. Boundary and Regression Tests

At a minimum, include these cases:

| Case | What to verify |
|---|---|
| Field is null | Comparison returns UNKNOWN; filter excludes row |
| Decimal at threshold | `>=` and `>` differ right at the boundary |
| `limit 0` | Returns zero rows |
| Multiple rows with equal sort key | Tie-breaking by `id` is stable |
| Nested AND/OR | Results match three-valued truth tables |
| Predicate referencing pruned field | Optimizer retains needed intermediate field |
| Adapter with different collation | Non-equivalent predicate is not pushed down |
| Volatile function | Never constant-folded, reordered, or CSE'd |
| Parse/type errors | Both paths return errors per contract before execution |

## 13. Testing Performance and Plan Quality

Identical results do not prove the optimizer helps. Measure across representative datasets of varying sizes and distributions.

Track metrics:

- Parse, validate, optimize, and execute durations separately.
- Rows read from source, rows after filter, and rows returned.
- Columns read, data transfer size, and intermediate memory usage.
- AST node count before/after, successful rewrites, and fallback counts.
- Plan construction cost versus savings from reusing cached plans.

Benchmarks should compare the same query across small, medium, and large datasets; run warm-up iterations; repeat enough times; and report medians and percentiles rather than single runs. Use identical database, index, statistics, and cache states when comparing two plans. Do not conclude an optimization is beneficial from a single faster run.

If the optimizer uses statistics to choose between an index scan and a table scan, the chosen plan may change as data grows or skews. That is a cost decision, yet it must still preserve results. When statistics are missing or stale, the planner may pick poor plans; monitor actual rows versus estimated rows and refresh statistics appropriately.

## 14. Tracing and Explaining Rewrites

When a query runs slowly or produces surprising results, operators need to understand what the optimizer did. Provide an `EXPLAIN` mode or diagnostic output showing:

- AST or logical plan after validation.
- Each applied rewrite, before/after nodes, and why preconditions passed.
- Why a rewrite was skipped, such as adapter lacking collation support or impure function.
- Chosen physical plan and cost estimates.
- Execution statistics such as rows read, rows filtered out, and per-operator duration.

Source locations such as `SourceSpan` should be preserved or mapped onto newly generated nodes so runtime errors and optimizer warnings point back to the original DSL expression. Diagnostics must not leak sensitive data inside literals or facts; redact values when logging.

## 15. Workflow for Adding a New Optimization

When adding a new rewrite, follow this sequence:

1. Write down the exact semantics of involved nodes and preconditions for the transformation to be valid.
2. Identify edge cases: nulls, numeric types, errors, volatile functions, ordering, and adapter limits.
3. Write golden tests for before/after ASTs and semantic tests on small datasets.
4. Implement an immutable pass with explicit applicability checks and rejection reasons.
5. Run differential and property-based tests comparing the baseline evaluator and optimized plan.
6. Benchmark representative workloads and verify real gains.
7. Add diagnostics, capture regression cases, and release with observability.

If you cannot prove a rewrite preserves semantics, keep the original plan. An optimizer may miss a speedup opportunity; an optimizer that changes query meaning destroys trust in the DSL.

## 16. Applied Exercise

Given the query:

```text
orders
  where (status == "PAID" and true)
    and (total >= (40000 + 60000))
    and country == "VN"
  select id, total
  order by createdAt desc, id asc
  limit 20
```

Complete the following tasks:

1. Draw the initial AST and annotate each node's type.
2. Apply constant folding and boolean simplification; write the AST after each pass.
3. Identify which predicates can be pushed down to the database if the adapter supports identical Decimal, null, and string semantics.
4. Identify the minimum columns needed to filter, sort, and build the final output.
5. Prove why `Limit` cannot be moved before `Filter`.
6. Create a dataset with null `status`, null `country`, `total` near the threshold, multiple rows sharing `createdAt`, and over 20 qualifying rows.
7. Run differential tests between the baseline evaluator and optimized plan; compare order too since the query specifies `order by` and tie-breaking.
8. Propose a benchmark proving fewer rows and columns are read while outputs remain identical.

## 17. Pre-Activation Checklist for the Optimizer

- [ ] Semantics for types, nulls, Decimal, ordering, limit, and errors are specified.
- [ ] AST is optimized only after parsing, validation, and type checking.
- [ ] Every rewrite has explicit applicability preconditions and rejection reasons.
- [ ] Volatile or impure functions are never folded, reordered, eliminated, or duplicated.
- [ ] Predicate pushdown verifies semantic equivalence between DSL and data source.
- [ ] Projection pruning retains all fields needed for filter, sort, group, and output.
- [ ] Reference evaluator exists independently of the optimizer.
- [ ] Golden, differential, property-based, metamorphic, and regression tests are in place.
- [ ] Result comparisons do not assume ordering when the DSL omits `order by`.
- [ ] Benchmarks measure optimization cost and execution cost separately on representative workloads.
- [ ] Diagnostics explain rewrites, physical plans, and fallback reasons.

Upon completing this exercise, you can add optimizations in small steps, prove equivalence against a reference evaluator, and measure the payoff of each change. DSL semantics are the contract that every engine and every optimizer version must uphold.
