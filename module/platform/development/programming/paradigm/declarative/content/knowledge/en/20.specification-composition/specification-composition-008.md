# Associativity, Commutativity, and Conditions to Verify

When composing multiple declarative specifications, we often want to change how they are grouped or ordered while preserving meaning. For instance, a filter condition may be written as several small conditions; a constraint set may be built from multiple modules; configuration may be merged from defaults, environment, and command line; a pipeline may be split into intermediate steps.

These composition operations do not automatically share the same properties. An operation can be **associative** without being **commutative**. Another operation may be both associative and commutative. Some compositions are valid only when specifications share a domain, share a schema, or meet compatibility conditions. And even when mathematical results stay unchanged, evaluation order, exceptions, side effects, performance, or diagnostics can still change.

In declarative programming, algebraic properties tell us when we can split, regroup, merge, or optimize a specification. They also help verify whether an engine can reorder evaluation or run independent parts in parallel while preserving semantics.

Key point: **associativity and commutativity are properties of a specific operator together with its concrete semantics, not default properties of every specification.**

## 1. What Is Specification Composition?

A specification describes a condition, result, relationship, or desired state. Specification composition is the way multiple descriptions are combined into a larger one.

For example, an order is valid when:

- It has at least one line item.
- Every quantity is greater than 0.
- The total amount is greater than 0.
- The customer is allowed to place orders.

We can express each condition as a predicate and compose them using AND:

~~~java
Predicate<Order> hasLines =
    order -> !order.lines().isEmpty();

Predicate<Order> positiveQuantities =
    order -> order.lines().stream()
        .allMatch(line -> line.quantity() > 0);

Predicate<Order> positiveTotal =
    order -> order.total().isPositive();

Predicate<Order> validOrder =
    hasLines
        .and(positiveQuantities)
        .and(positiveTotal);
~~~

Each predicate is a small specification. The composed predicate is a larger specification.

In other domains, composition takes different forms:

| Domain | Small Specification | Common Composition Operators |
|---|---|---|
| Logic | Proposition or condition | AND, OR, implication |
| SQL | Predicate, subquery, relation | AND, UNION, JOIN, projection |
| Java Stream | Function, Predicate, stage | `map`, `filter`, `flatMap`, `reduce` |
| Constraint solving | Constraint over variables | Conjunction or constraint set |
| Configuration | Defaults, overrides | Precedence-based merge |
| Desired state | Resource or policy | Apply, merge, overlay, reconciliation |
| DSL | Expression or rule | Composition operators defined by the DSL |

To know whether a composition can be regrouped or reordered, first identify the exact operator being used.

## 2. Associativity

A binary operation \(\circ\) is associative if for all suitable values \(a\), \(b\), \(c\):

\[
(a \circ b) \circ c = a \circ (b \circ c)
\]

In other words, changing where parentheses are placed does not change the result.

For example, integer addition is associative:

\[
(2 + 3) + 4 = 2 + (3 + 4) = 9
\]

This allows partitioning a dataset into groups, computing each group's result, and combining group results.

### 2.1. Why Is Associativity Useful?

An engine can leverage associativity to:

- Split data into partitions.
- Compute each part independently.
- Combine results in a tree structure.
- Reduce depth or increase parallelism.
- Change how computations are grouped without altering semantics.

Revenue aggregation example:

~~~text
             sum
           /     \
        sum       sum
       /  \       /  \
      A    B     C    D
~~~

If the combining operation is addition over numbers without overflow or significant rounding error, the engine can sum groups and then sum group results.

However, associativity depends on numeric types and actual semantics. Fixed-width Java integer addition wraps on overflow; in modular arithmetic at the same bit width, addition remains associative and commutative, yet the result may differ from the unbounded arithmetic the business expects. If checked or saturating arithmetic is used, inspect the specific laws of that operation. Floating-point addition has rounding errors, so regrouping can yield different values. Never rely on mathematical notation while ignoring machine representation.

### 2.2. Function Composition Is Associative

For functions with compatible domains and codomains, function composition is associative:

\[
(f \circ g) \circ h = f \circ (g \circ h)
\]

where \(f \circ g\) means running \(g\) first and passing its result to \(f\).

Example:

- `parse`: String → Integer.
- `doubleValue`: Integer → Integer.
- `format`: Integer → String.

We can group:

\[
format \circ (doubleValue \circ parse)
\]

or:

\[
(format \circ doubleValue) \circ parse
\]

Both describe the same transformation sequence: parse, double, then format.

Java:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = value -> value * 2;
Function<Integer, String> format = value -> value.toString();

Function<String, String> first =
    parse.andThen(doubleValue).andThen(format);

Function<String, String> second =
    parse.andThen(doubleValue.andThen(format));
~~~

For pure functions, both expressions produce the same result for the same valid input.

### 2.3. Associative Does Not Mean Commutative

Associativity does not imply commutativity. Function composition is typically associative yet not commutative.

Example:

~~~java
Function<Integer, Integer> addOne = value -> value + 1;
Function<Integer, Integer> doubleIt = value -> value * 2;

int left = addOne.andThen(doubleIt).apply(3); // 8
int right = doubleIt.andThen(addOne).apply(3); // 7
~~~

Transformation order yields different results. Therefore, an engine can change parenthesization when composition is associative, but must not arbitrarily swap function order.

## 3. Commutativity

An operation \(\circ\) is commutative if:

\[
a \circ b = b \circ a
\]

Meaning swapping the two operands does not change the result.

For example, ideal real-number addition and multiplication are commutative:

\[
3 + 5 = 5 + 3
\]

\[
3 \times 5 = 5 \times 3
\]

In declarative specifications, commutativity can allow an engine to reorder conditions or combine independent parts while preserving results.

### 3.1. Logical AND Is Commutative

In Boolean logic:

\[
P \land Q = Q \land P
\]

Example:

- P: the order has at least one line.
- Q: total amount is greater than 0.

In terms of truth value, checking P then Q or Q then P defines the same set of valid orders, provided both predicates are evaluated purely and totally.

### 3.2. Logical OR Is Commutative

Similarly:

\[
P \lor Q = Q \lor P
\]

For example, a request is accepted if the user is a manager or the owner of the resource. Swapping the two conditions does not change the Boolean outcome.

### 3.3. String Concatenation Is Not Commutative

String concatenation is generally not commutative:

~~~java
String first = "declarative" + " programming";
String second = " programming" + "declarative";
~~~

The two results differ. However, ordered string concatenation is associative in content:

\[
("a" + "b") + "c" = "a" + ("b" + "c")
\]

Thus, list or string concatenation can be regrouped without arbitrarily reordering elements.

## 4. Identity and Idempotence Must Also Be Considered

Beyond associativity and commutativity, two properties often useful in specification composition are identity and idempotence.

### 4.1. Identity Element

An element \(e\) is an identity of an operation if:

\[
e \circ a = a \circ e = a
\]

Examples:

- 0 is the identity of addition.
- 1 is the identity of multiplication.
- The identity function returns its input under function composition.
- The always-true predicate is the identity of AND.
- The empty set is the identity of set union.

Identities help handle cases with zero sub-specifications or empty datasets without special branches.

### 4.2. Idempotence

An operation or application is idempotent if:

\[
a \circ a = a
\]

Examples:

- Unioning a set with itself does not change the set.
- Predicate `P AND P` has the same value as `P`.
- Setting a desired state identical to the current state does not change the final state.

Idempotence is especially useful in retry or reconciliation systems. If the same request is applied multiple times without changing the final outcome, recovering from failures is much easier.

However, distinguish idempotence of **final state** from the number of times side effects run. A command setting desired state twice may yield the same state while still emitting two notifications if the implementation is not designed to be idempotent.

## 5. What Properties Can a Composition Operation Have?

| Operation | Associative? | Commutative? | Idempotent? |
|---|---:|---:|---:|
| Boolean AND | Yes | Yes | Yes |
| Boolean OR | Yes | Yes | Yes |
| Mathematical integer addition | Yes | Yes | Not in general |
| String concatenation | Yes | No | Not in general |
| Set union | Yes | Yes | Yes |
| List concatenation | Yes | No | Not in general |
| Function composition | Yes | No in general | No in general |
| Right-biased map merge | Yes under consistent merge rules | No | Yes for identical map |
| Precedence-based config replacement | Depends on rules | Usually no | Depends on semantics |

This table reflects common definitions. For real data types, check overflow, equality, nulls, exceptions, side effects, and specific merge rules.

## 6. Predicate Composition in Java

`Predicate<T>` describes a condition taking `T` and returning `boolean`. Java provides `and`, `or`, and `negate` combinators.

~~~java
Predicate<Order> hasLines =
    order -> !order.lines().isEmpty();

Predicate<Order> totalIsPositive =
    order -> order.total().isPositive();

Predicate<Order> isValid =
    hasLines.and(totalIsPositive);
~~~

Logically, the two predicates are combined with AND.

### 6.1. When Can Predicates Be Reordered?

If both predicates are:

- Pure (modifying no external state).
- Deterministic (same input always yields same result).
- Total (throwing no exceptions on inputs within the specified domain).
- Independent of time or mutable data.

then:

~~~java
Predicate<Order> first = hasLines.and(totalIsPositive);
Predicate<Order> second = totalIsPositive.and(hasLines);
~~~

produce the same Boolean outcome for the same `order`.

This justifies condition-order optimization if the engine can prove conditions are safe.

### 6.2. Short-Circuiting Makes Evaluation Order Matter

`Predicate.and` evaluates the left condition first. If the left condition is false, the right condition is not called.

Suppose:

~~~java
Predicate<Order> hasCustomer =
    order -> order.customer() != null;

Predicate<Order> customerCanBuy =
    order -> order.customer().canBuy();

Predicate<Order> valid =
    hasCustomer.and(customerCanBuy);
~~~

Swapping order can cause a `NullPointerException` if `customer` is null:

~~~java
Predicate<Order> unsafe =
    customerCanBuy.and(hasCustomer);
~~~

The two expressions are no longer equivalent across the full input domain because one predicate is not total. The first condition in the original expression guards the second.

### 6.3. Side Effects Also Alter Semantics

If a predicate writes logs, increments counters, calls APIs, or mutates state, swapping order can change the count and order of side effects.

In that case, comparing Boolean values alone is insufficient. Evaluate all observable behavior: results, exceptions, logs, requests, mutations, and timing.

### 6.4. Evaluation Cost Can Differ

Even when two predicates are pure and total, ordering can affect performance due to short-circuiting.

For example, placing a cheap condition that rejects most inputs before an expensive condition reduces computation count. Yet this optimization is only safe when ordering does not alter semantics.

## 7. SQL: Algebraic Properties of Conditional Queries

SQL is grounded in relations and logic, yet query results are also affected by bag semantics, NULL, ordering, and operators like `LIMIT`.

### 7.1. AND in WHERE

Two predicates:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID'
  AND total > 0;
~~~

and:

~~~sql
SELECT *
FROM orders
WHERE total > 0
  AND status = 'PAID';
~~~

have the same filter condition under SQL three-valued logic (TRUE, FALSE, UNKNOWN). Regarding the retained row set, AND is commutative.

The database optimizer may pick an execution order different from the order written in source.

Do not rely on textual order in `WHERE` to guarantee a dangerous expression only runs after a guard condition. The SQL engine may optimize and evaluate expressions differently. Use safe expressions, checked conversions, or query structures supported by the DBMS.

### 7.2. Relational Selection Is Associative and Commutative

In relational algebra, selection \(\sigma_P\) filters rows satisfying `P`. For pure predicates:

\[
\sigma_P(\sigma_Q(R)) = \sigma_Q(\sigma_P(R))
\]

and:

\[
\sigma_P(\sigma_Q(R)) = \sigma_{P \land Q}(R)
\]

Hence, two filters can be merged or reordered under relational semantics.

This is one foundation enabling query optimizers to push filter conditions closer to data sources (predicate pushdown).

### 7.3. LIMIT and ORDER BY Make Transformations Sensitive

You cannot arbitrarily reorder all SQL operators.

Example:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC
LIMIT 10;
~~~

differs from picking 10 arbitrary rows first and then sorting them. `LIMIT` depends on the input row set and the defined order.

Similarly, pushing a filter past `LIMIT` can alter the result set. Optimizers may apply transformations only when equivalence is proven.

### 7.4. UNION, UNION ALL, and Multiplicity

`UNION` removes duplicate rows according to SQL semantics; `UNION ALL` preserves multiplicity. When viewing results purely as a bag of rows, swapping two `UNION ALL` branches does not change multiplicity, though display order is not guaranteed without `ORDER BY`.

With deduplicating `UNION`, database equality and NULL semantics play a role. Do not equate an unordered relational result with a positional list.

## 8. Java Stream: Combining Stages and Reordering Pipelines

The Stream API lets you describe a pipeline of transformations and filters. Some pure filters can be reordered without changing results; other operations alter semantics.

Example:

~~~java
List<String> result = names.stream()
    .filter(name -> !name.isBlank())
    .map(String::trim)
    .map(String::toUpperCase)
    .toList();
~~~

The pipeline represents a sequence of operations. Each stage has its own semantics.

### 8.1. Function Mapping Composes in Order

Two `map` calls can be composed functionally:

~~~java
Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

Function<String, String> combined =
    trim.andThen(upper);
~~~

`map(trim).map(upper)` and `map(combined)` can yield identical results if the functions are pure, total, and have no observable differences in exceptions or side effects.

### 8.2. Two Filters Can Be Reordered When Predicates Are Pure

~~~java
stream
    .filter(isActive)
    .filter(hasPermission)
~~~

Regarding the retained set of elements, two filters are equivalent to a single filter using conjunction if predicates are pure and total.

However, order can still affect:

- How many times an expensive predicate is called.
- Short-circuiting at each stage.
- Exceptions if a predicate is unsafe for some values.
- Side effects if a predicate mutates or logs.
- Processing order when the stream has an encounter order.

### 8.3. `map` and `filter` Usually Do Not Commute

Suppose `map` transforms data and `filter` inspects the transformed value. Swapping order may fail to type-check or alter the outcome.

~~~java
stream
    .map(String::trim)
    .filter(value -> !value.isEmpty())
~~~

differs from filtering on the raw string if strings contain whitespace. You cannot swap stages merely because both are intermediate operations.

### 8.4. Parallel Streams Require Properly Associative `reduce`

Parallel `reduce` typically splits data into chunks and merges results. The combiner must match the accumulator and satisfy the required algebraic properties so grouping does not corrupt the result.

If the combining operation is not associative, results can depend on partitioning. If it is not commutative, element order and encounter order must be respected; you cannot assume the engine is allowed to reorder arbitrarily.

With floating-point addition, changing grouping can introduce rounding differences. With unsafe mutable accumulators, parallel execution can cause race conditions.

## 9. Constraint Composition: Conjunction of Constraints

In constraint solving, each constraint restricts the valid solution set. Composing constraints with AND corresponds to intersecting solution sets.

Suppose:

- C1: age from 18 to 65.
- C2: employee holds a certification.
- C3: employee is not on leave.

Solutions of `C1 AND C2 AND C3` are people satisfying all three.

AND is semantically associative and commutative:

\[
(C_1 \land C_2) \land C_3
=
C_1 \land (C_2 \land C_3)
\]

\[
C_1 \land C_2 = C_2 \land C_1
\]

### 9.1. Constraint Sets Can Be Modularized

~~~text
Eligibility constraints
    - age range
    - required certification

Availability constraints
    - work calendar
    - leave schedule

Resource constraints
    - capacity
    - equipment

Combined model
    = Eligibility AND Availability AND Resource
~~~

Each group can be developed and tested separately, then composed into the combined model.

### 9.2. Identical Logical Results, Different Solver Performance

A solver may process constraints using different internal orders, heuristics, or propagation strategies. The order in which constraints are added can affect:

- Time to find a solution.
- Number of backtracks.
- Intermediate state size.
- Diagnostics or unsat core returned.
- The first solution found when multiple solutions exist.

If the goal is solely satisfiable/unsatisfiable, constraint orders are logically equivalent. However, if a specific or optimal solution is required, objectives, tie-breaking, and solver configuration must also be considered.

### 9.3. Do Not Confuse Unknown with Unsatisfiable

A solver timeout or UNKNOWN outcome does not mean the constraint set has no solution. When combining solvers or partitioning models, preserve status distinctions: SAT, UNSAT, or UNKNOWN.

## 10. Configuration Merging: Precedence Makes Commutativity False

Configurations are typically built from layers:

1. Default values.
2. Environment configuration.
3. Deployer-supplied values.
4. Command-line flags or temporary overrides.

A common rule is that later layers override earlier ones.

~~~yaml
# defaults
service:
  replicas: 2
  logLevel: INFO
~~~

~~~yaml
# production
service:
  replicas: 5
  logLevel: WARN
~~~

If merged under a right-biased rule, `production` overrides `defaults`. Reversing the two configurations yields a different result.

### 10.1. Right-Biased Map Merge

Suppose merging selects the value from the right-hand map when keys match:

~~~text
defaults ⊕ production
~~~

`replicas` is 5.

Conversely:

~~~text
production ⊕ defaults
~~~

`replicas` is 2.

Thus, precedence-based merge is not commutative.

### 10.2. Some Merges Remain Associative

With shallow right-biased map merge under consistent rules, the rightmost map containing each key wins. Then:

\[
(A \oplus B) \oplus C = A \oplus (B \oplus C)
\]

Because for every key, both groupings select the value from the rightmost map containing that key.

However, this property can break under custom merges such as:

- Positional list merging.
- Deleting keys via tombstones.
- Merging nested objects with mixed strategies.
- Applying defaults based on null/missing status.
- Running callbacks or validation after each merge step.

Always check the system's exact merge algorithm.

### 10.3. Missing, Null, and Empty Must Have Clear Semantics

An omitted field, a `null` field, and an empty collection can carry three different meanings:

- Missing: retain the default value.
- Null: clear or disable the value, depending on contract.
- Empty list: set the list to empty.

If the merge engine treats these three differently, composition results can depend on grouping and order.

### 10.4. Document Precedence Explicitly

A configuration system should define a priority order, for example:

~~~text
defaults < environment < deployment file < command line
~~~

The less-than sign indicates the right-hand layer has higher override authority. Never leave precedence to be inferred solely from file-loading order in code.

## 11. Desired State: Composing Resources and Policies

In desired-state systems, multiple manifests or policies can be composed to describe an application's state.

Example:

- One specification declares replica count.
- One specification declares image version.
- One policy requires resource limits.
- One policy prevents running untrusted images.

Logically, policies can be composed with AND. Yet merging two resources with the same identity can depend on precedence and patch semantics.

### 11.1. Separate Policy Composition from Object Composition

Policy composition:

\[
Allowed = P_1 \land P_2 \land P_3
\]

If policies are pure with shared semantics, logical order does not affect the outcome.

Object merge:

~~~text
base manifest
    + environment overlay
    + deployment patch
~~~

The result can depend on override order. This is a different operation and must not be treated with the commutativity of AND.

### 11.2. Reconciliation Has Side Effects Over Time

A controller reads desired state, compares observed state, and creates or modifies resources. Reapplying the same desired state may leave the final state unchanged.

However, the controller may:

- Call external APIs.
- Emit events.
- Write audit records.
- Retry.
- Delete old resources.
- Update status fields or timestamps.

Therefore, idempotence of desired-state operations must be assessed across both final state and observable side effects.

### 11.3. Manifest Application Order Can Matter

If resource B requires resource A to exist first, the engine needs dependencies or readiness conditions. Two manifests sitting in the same directory does not guarantee resource creation order.

A good controller expresses dependencies and retries when prerequisites are not ready, rather than relying on incidental file ordering.

## 12. Conditions to Check Before Applying Algebraic Laws

Do not assume associativity or commutativity just because an operation is named `merge`, `combine`, `and`, `union`, or `reduce`.

### 12.1. Same Domain and Data Types

Do the operands share the same type and domain semantics? If one predicate checks `Order` and another checks `Customer`, define conversion or combination first.

Function composition is valid only when the previous function's output type fits the next function's input type.

### 12.2. Identify the Exact Operator

AND, OR, union, list concatenation, right-biased merge, function composition, and transaction sequences obey different laws.

Do not say "specification composition is associative" without specifying which composition operator.

### 12.3. What Equality Is Being Used?

By what criterion are two results considered equal?

- Same scalar value?
- Same set of elements?
- Same list order?
- Same multiplicity?
- Same structure ignoring metadata?
- Same final state?
- Same full set of side effects?

For instance, two queries can return the same set of rows in different orders. If the caller observes order, the two results are not equivalent.

### 12.4. Are There Side Effects?

Do the functions or predicates:

- Write to databases?
- Make HTTP calls?
- Send messages?
- Write logs or metrics?
- Increment counters?
- Read a clock?
- Mutate shared state?

If so, reordering or parallelizing can alter observable behavior.

### 12.5. Are They Total and Deterministic?

A total operation succeeds for every input in the defined domain. A deterministic operation always produces the same result for the same input and context.

If functions can throw exceptions, time out, or read changing data, algebraic laws must be restricted to explicit domains or conditions.

### 12.6. Are There Short-Circuiting or Evaluation Order Rules?

AND/OR in many languages short-circuit. One branch may not be evaluated if an earlier branch already decides the outcome.

If branches can throw exceptions or cause side effects, order is part of semantics.

### 12.7. How Are Null, Missing, and Unknown Handled?

SQL has UNKNOWN; configs may distinguish missing from null; JSON can omit fields; domain objects can hold optional values.

Do not apply two-valued Boolean laws when actual semantics introduce extra states or special values unless corresponding laws have been proven.

### 12.8. Are Order and Multiplicity Preserved?

Sets are unordered and deduplicated; lists are ordered and allow duplicates; bags/multisets preserve occurrence counts without necessarily preserving order.

An operation may be commutative over sets yet non-commutative over lists.

### 12.9. Is There Dependence on Time or External State?

Examples:

- Reading current time.
- Checking permissions that change per session.
- Reading inventory levels.
- Calling an API returning fresh data.
- Observing a file updated by another process.

The same specification can yield different results at two points in time. Pin a snapshot or pass explicit context if you want algebraic laws to hold.

### 12.10. Are There Overflow, Precision, or Rounding Effects?

Ideal arithmetic addition is associative and commutative, yet machine data types have limits.

- Integers can overflow according to language semantics.
- Floating-point numbers suffer rounding errors.
- Decimals have precision/scale and rounding policies.
- Money requires explicit currency and rounding rules.

Optimizations that reorder computation can alter results at the bit level or smallest currency unit.

## 13. A Combined Example on Equivalence Conditions

Suppose we want to filter valid orders according to three conditions:

- Has line items.
- Total amount is positive.
- Customer is active.

We want to compare:

~~~java
Predicate<Order> a =
    hasLines.and(totalIsPositive)
        .and(customerIsActive);

Predicate<Order> b =
    hasLines.and(
        totalIsPositive.and(customerIsActive)
    );
~~~

To conclude the two specifications are equivalent, verify:

1. All three predicates accept the same `Order` type.
2. They do not mutate `order` or external data.
3. Same input always returns the same Boolean.
4. They do not throw exceptions within the defined input domain.
5. There is no logging/counter/API call whose invocation count is observed.
6. Result comparison considers only Boolean values.

If `customerIsActive` can dereference a null customer, both expressions above still preserve the same left-to-right evaluation order; however, regrouping does not by itself make a condition null-safe. Swapping order can introduce exceptions.

## 14. Testing Algebraic Laws

Associativity and commutativity fit property-based testing: generate many input sets and verify laws across the selected domain.

### 14.1. Testing Associativity

For a `combine` operation:

~~~java
assertEquals(
    combine(combine(a, b), c),
    combine(a, combine(b, c))
);
~~~

Tests should use values representative of the valid domain, including boundaries, empty values, nulls if supported, and exception cases.

### 14.2. Testing Commutativity

~~~java
assertEquals(
    combine(a, b),
    combine(b, a)
);
~~~

If the result is a list, decide whether to compare ordered lists or sets/multisets. Never use an order-ignoring assertion if order is part of the contract.

### 14.3. Testing Identity and Idempotence

~~~java
assertEquals(a, combine(identity, a));
assertEquals(a, combine(a, identity));
assertEquals(a, combine(a, a));
~~~

The last two assertions apply only if the operation is expected to have a two-sided identity and idempotence. Not every operation has both.

### 14.4. Testing Side Effects Separately

Beyond return values, record:

- Function call counts.
- Call order.
- Thrown exceptions.
- Emitted message counts.
- Database write counts.
- Time or resources read.

A transformation yielding the same output while calling an API twice instead of once is not necessarily behaviorally equivalent.

### 14.5. Testing Against the Real Engine

If a query optimizer, stream runtime, constraint solver, or desired-state controller can transform specifications, test both outputs and key operational conditions on the real engine.

Property tests of pure operators do not replace integration tests for framework semantics.

## 15. When Is an Engine Permitted to Optimize Order or Grouping?

An engine may alter evaluation only when the transformation preserves semantics under its contract.

Examples:

| Optimization | Required Condition |
|---|---|
| Merging multiple AND predicates | Predicates have equivalent semantics, with no observable order dependence |
| Reordering filters | Predicates are pure/total or the engine guarantees equivalent semantics |
| Splitting `reduce` across partitions | Accumulator/combiner satisfy associativity and API contract |
| Pushing SQL predicates toward sources | Valid relational rewrite preserving NULL/limit/join semantics |
| Merging constraint modules | Shared variable/domain semantics; conjunction unchanged |
| Merging config layers | Precedence and merge strategies preserved |
| Reconciling desired state | Safe apply, controlled idempotency and side effects |

### 15.1. Result Optimization vs. Side-Effect Optimization

A declarative engine is generally permitted to optimize based on result semantics rather than incidental source order. If an author embeds side effects into expressions the engine treats as pure, optimization can alter invocation counts or execution order.

Therefore, never hide side effects inside predicates, comparators, mappers, or expressions that an engine may re-evaluate, skip, or parallelize.

### 15.2. DSL Contracts Must State Explicitly

A DSL should specify:

- Composition operators.
- Equality and ordering semantics.
- Whether side effects are allowed.
- Whether short-circuiting is guaranteed.
- Whether the engine may reorder or parallelize.
- How exceptions and unknowns are handled.
- How defaults, overrides, and conflicts merge.
- Idempotency of apply operations.

Without these guarantees, DSL users cannot know which transformations are safe.

## 16. Workflow for Analyzing a Composition Operation

1. **Identify operands.** What condition, dataset, function, constraint, or resource does each specification represent?
2. **Identify the operator.** Combining with AND, OR, function composition, union, list append, or override?
3. **Identify domains and types.** Are the operands compatible?
4. **Define equality.** Comparing scalar values, sets, lists, multiplicity, states, or full behavior?
5. **Check associativity.** Compare both groupings across the full valid domain.
6. **Check commutativity.** Does swapping operand order preserve results and semantics?
7. **Check identity/idempotence if needed.** Is there an empty element, or is repeated application safe?
8. **Check purity and determinism.** Does it read external state, clock, random, or execute side effects?
9. **Check evaluation semantics.** Do short-circuiting, exceptions, NULL, missing values, and ordering affect outcomes?
10. **Check structured data.** Are ordering, duplicates, precision, and versions preserved?
11. **Write property tests.** Generate representative inputs and verify algebraic laws.
12. **Verify on the real engine.** Measure results, diagnostics, performance, and side effects under optimization.

## 17. Key Principles to Remember

Associativity allows changing how operands are grouped; commutativity allows swapping operand positions. The two properties are independent: function composition is associative without being commutative; pure logical AND is both associative and commutative; precedence-based config merge is usually not commutative. Identity and idempotence add useful laws for handling empty sets and retries.

In SQL, Java Streams, constraint solving, configuration, and desired state, always examine the exact semantics of each operator. Logical truth values can stay unchanged while evaluation order, exceptions, side effects, multiplicity, ordering, or performance change.

**Apply algebraic laws only after identifying the operator, value domain, equality, and observable conditions.** This is the foundation for splitting specifications, optimizing pipelines, parallelizing work, and merging configuration without accidentally altering program behavior.
