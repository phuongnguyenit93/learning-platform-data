# Comparing Against a Simple Reference Calculation on the Same Inputs

A powerful way to test declarative programs is running two implementations on the same input and comparing their results. The first is the production implementation: an SQL query, Java Stream pipeline, DSL engine, rule engine, or optimized query plan. The second is a small, direct, readable reference calculation written to express the business rules clearly.

This reference calculation is often called a reference implementation or oracle. It does not need to be fast or general-purpose. Its job is to make the right outcome unambiguous according to the specification. When the two calculations disagree, tests uncover bugs in the implementation, semantic assumptions, or sometimes the specification itself.

Running multiple implementations on the same data to detect divergences is widely known as differential testing. It is especially valuable when an engine uses complex optimizations and manually writing expected outputs for every case is impractical.

## 1. The Idea Behind Reference Comparison

Suppose a system selects orders eligible for free shipping:

- The order is paid.
- The order is not cancelled.
- The customer exists and is active.
- The total meets a threshold, or the customer is a priority member.
- The delivery method is supported.

You can implement the rule in SQL, Java Streams, or a DSL. To test it, write a reference function using a straightforward loop where each rule is expressed directly.

~~~text
                 Same input snapshot
                          |
               +----------+----------+
               |                     |
               v                     v
     Real implementation     Reference calculation
       SQL / DSL / Stream         simple loop
               |                     |
               v                     v
           Result A              Result B
               |                     |
               +----------+----------+
                          |
                          v
                 Normalize results
                          |
                          v
                   Compare A and B
                          |
                +---------+---------+
                |                   |
                v                   v
              Match             Mismatch
                |                   |
                v                   v
              PASS            Analyze bug
~~~

The essential point is that both calculations must receive the exact same data, parameters, and semantic contract. If one reads a newer snapshot, uses a different timezone, or handles NULLs differently, the comparison is no longer fair.

## 2. What Is a Reference Implementation?

A reference implementation is an independent, simple, verifiable implementation representing expected behavior.

A good reference implementation typically has these traits:

- Uses straightforward control flow such as loops and conditionals.
- Prioritizes readability over performance.
- Never calls the optimizer or execution engine under test.
- Expresses each business condition explicitly.
- Has a narrow scope and tightly controlled inputs.
- Runs over small datasets rich in edge cases.
- Produces deterministic results when inputs and parameters are fixed.

For instance, if the production implementation uses SQL with multiple joins, subqueries, and indexes, the reference can iterate over orders in memory, look up customers in a map, and check each condition one by one.

### A Reference Implementation Is Not a Second Copy

If you copy the SQL query into another query builder, both can suffer from the exact same join or NULL bug. If the reference calls the DSL evaluator under test, it does not form an independent oracle.

Implement the same rule using a different, simpler formulation. The goal is to minimize the chance of both implementations sharing a bug due to identical structure or technical assumptions.

### The Reference Can Be Slow

A reference may use brute force, nested loops, or simple data structures. Over a few hundred records, an O(n²) calculation is perfectly acceptable if it is clear and runs fast in tests.

Production code may rely on indexes, hash joins, parallel execution, or incremental computation. Both sides differ in mechanics yet must remain equivalent in results under the contract.

## 3. Start with an Input/Output Contract

Before writing the reference, explicitly state what the calculation accepts and returns.

Example:

~~~text
Input:
  orders: list of orders from one snapshot
  customers: map of customers by customerId
  threshold: currency threshold in VND

Output:
  list of orderIds eligible for free shipping

Semantics:
  NULL status is ineligible
  nonexistent customer is ineligible
  NULL total is ineligible
  threshold is required and uses currency VND
  total equal to threshold counts as eligible
  priority customers waive the monetary threshold
  only HOME and STORE_PICKUP are supported
  result does not depend on input order
~~~

This contract matters more than SQL or Java syntax. Without agreement on missing data, currency, ordering, or duplicates, two implementations can disagree with no way to tell which one is wrong.

### Distinguish Input Data from Execution Environment

Calculation inputs can include:

- Business records.
- Parameters such as thresholds, timezones, or time intervals.
- Policy or DSL version.
- Data source snapshot/version.
- Fixed clock if rules depend on current time.

The execution environment includes the database, driver, engine, optimizer settings, and runtime. Tests must fix or record factors that could alter outcomes.

## 4. Truly Share the Same Snapshot

"Same input" does not mean giving two implementations the same description of where to read data. They must read the exact same logical dataset.

A common mistake:

1. Run SQL against the database.
2. Moments later, read data in Java for the reference calculation.
3. In between, a new order arrives or a customer status changes.
4. Results differ even though each implementation was correct at its own read time.

### How to Lock Inputs

For small tests:

- Build an immutable in-memory fixture.
- Pass the exact same fixture to both reference and engine under test.
- Do not mutate the fixture between runs.

For databases:

- Load data into an isolated test database.
- Run both calculations on the same snapshot or transaction snapshot if supported by the DBMS.
- Or export a versioned dataset and pass it to the reference.
- Fix parameters and timestamps.

For streams:

- Use the exact same event trace, event IDs, and timestamps.
- Fix the emission order into the source.
- Control watermarks, processing clocks, and checkpoints.

For desired-state controllers:

- Use the exact same desired state and observed-state fixture.
- Compare the computed action plans.
- Use a fake actuator to verify intent before applying side effects.

### Snapshots and Transaction Isolation

An SQL query sees data under its transaction isolation level. A reference reading from a separate export may not share the same snapshot. For accurate comparisons, record transaction boundaries or snapshot identifiers.

Never run two calculations concurrently against mutating data while assuming they observe identical state.

## 5. Example: SQL vs. a Simple Java Loop

Suppose the data model has these fields:

~~~text
Order:
  id
  customerId
  paymentStatus
  orderStatus
  total
  deliveryMethod

Customer:
  id
  active
  priorityMember
~~~

The contract states NULL values are ineligible. The threshold is required and totals are Money in VND; this example assumes all table totals use VND, customer.id is unique, customerId references at most one customer, and active and priority_member are NOT NULL.

### SQL Implementation

~~~sql
SELECT o.id
FROM orders o
JOIN customers c
  ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND o.order_status IS NOT NULL
  AND o.order_status <> 'CANCELLED'
  AND c.active = TRUE
  AND o.total_amount IS NOT NULL
  AND (
      o.total_amount >= :threshold
      OR c.priority_member = TRUE
  )
  AND o.delivery_method IN ('HOME', 'STORE_PICKUP')
ORDER BY o.id;
~~~

The query describes the qualifying set of orders. The database chooses its own join algorithm, indexes, and execution plan.

### Java Reference Implementation

~~~java
List<Long> referenceEligibleOrderIds(
    List<Order> orders,
    Map<Long, Customer> customers,
    BigDecimal threshold
) {
    List<Long> result = new ArrayList<>();

    for (Order order : orders) {
        if (order.paymentStatus() != PaymentStatus.PAID) {
            continue;
        }

        if (order.orderStatus() == null
                || order.orderStatus() == OrderStatus.CANCELLED) {
            continue;
        }

        Customer customer = customers.get(order.customerId());
        if (customer == null || !customer.active()) {
            continue;
        }

        if (order.total() == null) {
            continue;
        }

        boolean meetsThreshold =
            order.total().compareTo(threshold) >= 0;

        if (!meetsThreshold && !customer.priorityMember()) {
            continue;
        }

        boolean supportedDelivery =
            order.deliveryMethod() == DeliveryMethod.HOME
            || order.deliveryMethod() == DeliveryMethod.STORE_PICKUP;

        if (!supportedDelivery) {
            continue;
        }

        result.add(order.id());
    }

    result.sort(Long::compareTo);
    return result;
}
~~~

The reference deliberately uses a loop and continue statements. Every rule is checked directly per contract. It needs no join optimization or SQL planner.

### Comparing Results

~~~java
List<Long> expected =
    referenceEligibleOrderIds(fixture.orders(),
                              fixture.customers(),
                              threshold);

List<Long> actual =
    repository.findEligibleOrderIds(threshold);

assertEquals(expected, actual);
~~~

In real tests, both the repository and reference must read from the same fixture/snapshot. If the SQL lacks ORDER BY, normalize ordering before comparing because relations guarantee no row order unless explicitly requested.

## 6. Compare the Right Result Structure

Not every output should be compared directly with equals.

### Sequence: Order Matters

If the output is an ordered list, ordering is part of the contract. Compare elements position by position.

For instance, pathfinding results or ranked lists must preserve order.

### Set: Order Does Not Matter, No Duplicates

If the specification asks only for a set of unique IDs, set comparison works. However, sets conceal duplicate-row bugs.

### Multiset: Order Does Not Matter, Counts Matter

A join query can accidentally return the same orderId multiple times. Converting both results into a Set hides that bug.

For a query expected to return one row per order, you can sort both lists while preserving duplicates and then compare:

~~~java
expected.sort(Long::compareTo);
actual.sort(Long::compareTo);
assertEquals(expected, actual);
~~~

If the contract requires uniqueness, also verify:

~~~java
assertEquals(actual.size(), new HashSet<>(actual).size());
~~~

### Maps or Tables

For keyed aggregations, compare keys and values. If column ordering or alias names are part of the API, test those separately.

### Structural Comparison

For ASTs, plans, or constraint trees, you may not need object identity equality. Normalize into semantic structures and compare nodes, operators, types, and key parameters.

Do not over-normalize to the point of erasing meaningful differences. For instance, sorting a business-ordered list masks ordering bugs.

## 7. Normalizing Data Before Comparison

Two results may express the same value in different formats. Normalization lets you compare the semantics that truly matter.

Factors commonly needing normalization:

- Row order when the contract specifies none.
- Numeric types and precision.
- Timestamps and timezones.
- Field/alias names if the API treats them as equivalent.
- Enum representations.
- Nulls and absent values.
- Map or object key ordering.

### Never Normalize Away Real Bugs

Only normalize differences outside the contract.

If the output must preserve currency, do not strip currency when comparing. If the output requires stable order, do not sort just to make outputs match. If duplicates are bugs, do not convert to a Set.

### Money and Decimals

Java BigDecimal can represent 10.0 and 10.00. equals distinguishes scale; compareTo treats them as numerically equal.

~~~java
new BigDecimal("10.0").equals(new BigDecimal("10.00"));    // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")); // 0
~~~

If the contract cares only about monetary value, normalize scale/currency or compare using compareTo. If scale is part of the output format, check it separately.

Do not use arbitrary epsilons for money. For currency arithmetic, specify precision, rounding mode, and when rounding occurs.

### Floating-Point Numbers

With float/double, addition order can change results due to representation error and non-associativity of floating-point addition.

If the contract permits error bounds, define absolute tolerance and relative tolerance explicitly:

~~~text
abs(actual - expected)
    <= max(absTolerance,
           relativeTolerance * abs(expected))
~~~

If the contract demands exact results, use appropriate numeric types and deterministic arithmetic rather than loosening tolerances to make tests pass.

### Time

Normalize timestamps to the same instant and timezone before comparison. Distinguish:

- Instants on a timeline.
- Local dates/times without a timezone.
- Calendar dates in a business timezone.
- Timestamps with second, millisecond, or microsecond precision.

Never truncate milliseconds or timezones if they matter to the contract.

## 8. NULL, Missing, and Semantic Differences Across Engines

This is one of the biggest sources of discrepancy when comparing SQL against Java or a DSL.

SQL has three-valued logic: TRUE, FALSE, and UNKNOWN. Comparisons against NULL usually yield UNKNOWN; WHERE keeps only rows yielding TRUE.

Java primitive boolean has two values. Java Boolean can be null; unboxing null throws NullPointerException. An enum comparison with != can return true when one side is null, depending on the expression.

Example:

~~~sql
WHERE status <> 'CANCELLED'
~~~

Rows with NULL status fail WHERE because the expression evaluates to UNKNOWN.

In Java:

~~~java
status != OrderStatus.CANCELLED
~~~

if status is null, this evaluates to true. To match SQL semantics here, write an explicit guard:

~~~java
status != null && status != OrderStatus.CANCELLED
~~~

### Tabulate Semantics Before Comparing

| Case | SQL WHERE | Java per Example Contract |
|---|---|---|
| status = PAID | TRUE | true |
| status = CANCELLED | FALSE | false |
| status = NULL | UNKNOWN, excluded | false via guard |
| customer missing | Depends on JOIN | false per reference |
| total = NULL | Comparison UNKNOWN | false via guard |

Never assume Java, SQL, and a DSL share identical default semantics. The domain contract must decide how missing/unknown values behave, and each implementation must follow that contract.

### Missing Differs from NULL

In JSON or DSLs, an omitted field can differ from an explicitly present field set to null. In a patch payload, "omitted" may mean keep existing value, while null may mean delete value.

The reference must represent both if they differ in business meaning.

## 9. Comparing Aggregations and Empty Data

Engines can differ when no rows match.

For example, SQL:

~~~sql
SELECT SUM(amount)
FROM payments
WHERE status = 'SUCCESS';
~~~

When no rows qualify, SUM normally returns NULL under SQL semantics. Java reduce with a zero identity returns BigDecimal.ZERO:

~~~java
BigDecimal total = payments.stream()
    .filter(Payment::successful)
    .map(Payment::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Both results differ even though each is reasonable in isolation. If the contract wants an empty sum to be 0, SQL can write:

~~~sql
SELECT COALESCE(SUM(amount), 0)
FROM payments
WHERE status = 'SUCCESS';
~~~

If the business distinguishes "no data yet" from "total is 0," the reference must preserve that distinction.

Cases to check:

- Empty collections.
- Zero groups.
- Existing groups where every value is null.
- Count over an empty set.
- Min/max when no values exist.
- Joins finding no matching records.

## 10. References for SQL, Java Streams, and DSL Engines

Each implementation can be cross-checked against a different kind of reference.

### SQL vs. In-Memory Calculation

SQL processes data inside the database; the reference loads a small fixture into memory and computes via loops. This works well for testing queries, joins, group by, aggregates, and null handling.

Do not use an in-memory reference over massive datasets in every test. Use it as an oracle for small data and controlled integration tests.

### Java Stream vs. Imperative Loop

Implementation:

~~~java
long count = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total() != null)
    .filter(order -> order.total().signum() > 0)
    .count();
~~~

Reference:

~~~java
long referenceCount(List<Order> orders) {
    long count = 0;
    for (Order order : orders) {
        if (order.status() == OrderStatus.PAID
                && order.total() != null
                && order.total().signum() > 0) {
            count++;
        }
    }
    return count;
}
~~~

Structurally different, yet checking the exact same rule. The reference must faithfully reflect null and status semantics.

### DSL Engine vs. Simple Interpreter

A DSL may compile to SQL or an optimized IR. You can build a direct reference interpreter over the AST:

~~~text
evaluateReference(expression, row):
  match expression:
    Equals(path, value):
      return compare(resolve(path, row), value)
    And(left, right):
      return andWithDeclaredNullSemantics(
          evaluateReference(left, row),
          evaluateReference(right, row))
    Or(left, right):
      return orWithDeclaredNullSemantics(
          evaluateReference(left, row),
          evaluateReference(right, row))
    Not(inner):
      return negateWithDeclaredNullSemantics(
          evaluateReference(inner, row))
~~~

The interpreter may be slow, yet it is easy to inspect. It helps cross-check:

- Unoptimized AST interpreter.
- Optimized IR.
- Generated SQL.
- Actual database execution results.

If the interpreter and SQL diverge, the bug may lie in lowering, optimization, SQL generation, or adapter semantics.

## 11. Using Brute Force as a Reference for Constraint Solvers

Constraint solvers use complex optimization, propagation, or search algorithms. On small domains, a simple reference can enumerate every combination and filter those satisfying constraints.

Example scheduling problem:

- Three employees.
- Three shifts.
- Each shift needs one person.
- Each person works at most one shift.
- Some employees are ineligible for certain shifts.

The reference can enumerate all permutations, check constraints, and collect valid solutions.

Solver implementations may return one or many solutions depending on the API. Compare according to contract:

- If asking for any single solution: verify the returned solution satisfies all constraints.
- If asking for optimization: verify validity and optimal objective value on small domains.
- If asking to enumerate all solutions: compare the full solution set.
- If asking for unsatisfiability: confirm the reference also finds zero solutions.

Do not compare solution order directly if the solver promises no specific order.

## 12. Using a Reference for Stream Processing

Stream engines can be distributed, parallel, and stateful. A reference can process a small event trace in a straightforward sequential loop.

For example, summing payments across five-minute tumbling windows based on event time:

~~~text
reference:
  for event in eventTrace:
    if event is a valid payment:
      windowStart = floorToFiveMinuteBoundary(event.eventTime)
      totals[event.merchantId, windowStart] += event.amount
  return totals
~~~

The real implementation may use partitions, watermarks, checkpoints, and state backends. The reference uses a simple map.

For a fair comparison, verify:

- Event traces share identical IDs and timestamps.
- Whether duplicates are removed by event ID.
- Whether windows use event time or processing time.
- Whether window bounds are [start, end) or another convention.
- Whether late events are accepted.
- At which watermark timestamp results are compared.
- Whether output mode is append, upsert, or retract.

The reference must not assume all events arrive in order if the test is exercising out-of-order delivery.

### Simulating a Simple Watermark

The reference can hold a small set of events, sort by event time, and apply a specified watermark rule. When testing late events, inject an event after the watermark has passed its timestamp and verify the correction/drop policy.

Do not use a reference that merely sorts all events upfront if the production engine must run online and emit provisional outputs. Pre-sorting may match final totals yet miss emission timing and changelog bugs.

## 13. Reference for Desired-State Reconciliation

For a desired-state controller, the output is not just a value—it can be an action plan moving observed state toward desired state.

Example:

~~~text
desired:
  replicas = 3

observed:
  replicas = 2
~~~

Simple reference:

~~~text
if observed.replicas < desired.replicas:
    expectedAction = CREATE_REPLICAS(
        desired.replicas - observed.replicas)
else if observed.replicas > desired.replicas:
    expectedAction = REMOVE_REPLICAS(
        observed.replicas - desired.replicas)
else:
    expectedAction = NO_OP
~~~

The real controller may have more complex logic due to quotas, rollouts, health checks, and dependencies. The reference checks the pure decision logic: turning desired/observed state into an action plan.

Never run both the reference and the controller against a real environment to compare side effects. Use a fake actuator or dry-run mode to compare plans, plus separate integration tests for executing actions.

## 14. Designing Intentional Test Data

Reference testing is far stronger when data covers edge cases instead of just normal records.

For the order example, include cases:

| Case | Expectation |
|---|---|
| Paid, active, meets threshold, HOME delivery | Selected |
| Exactly at threshold | Selected |
| One currency unit below threshold | Excluded unless priority |
| Priority customer with low total | Selected |
| Unpaid | Excluded |
| Cancelled | Excluded |
| NULL status | Excluded per contract |
| Nonexistent customer | Excluded |
| Inactive customer | Excluded |
| NULL total | Excluded |
| Unsupported delivery method | Excluded |
| Empty input | Empty result |
| Multiple orders for same customer | Each order evaluated independently |

### Boundary Tests

With a threshold of 500,000 VND, test:

- 499,999.
- 500,000.
- 500,001.

When using decimals with fractional units, test precision and rounding per contract. If money is stored in minor units, use the corresponding integers.

### Combination Tests

Do not test each condition solely in isolation. Combine conditions:

- Priority customer, but order is cancelled.
- Order is paid, but customer is inactive.
- Total meets threshold, but delivery method is unsupported.
- Multiple conditions failing simultaneously.

These tests uncover AND/OR grouping and precedence errors.

## 15. Property-Based Testing: Generating Many Inputs and Comparing

Handwritten fixtures document key examples. However, combinations explode quickly with multiple fields, enums, and boundaries.

Property-based testing uses generators to produce numerous valid or targeted inputs, runs both the implementation and reference, and compares results.

~~~text
for seed in deterministicSeeds:
    input = generateOrders(seed)
    expected = reference(input, parameters)
    actual = productionImplementation(input, parameters)
    assert equivalent(expected, actual)
~~~

### Generators Should Produce Meaningful Data

Do not rely solely on uniform random numbers. Generators should increase frequency of:

- NULL or missing values where permitted by schema.
- Values immediately below/above boundaries.
- Every enum state.
- Empty collections and large collections.
- Duplicate keys or duplicate events.
- Timestamps near window boundaries.
- Unicode and varying string lengths when string semantics apply.
- Combinations of multiple failing conditions.

### Shrinking to Find Minimal Examples

When a large input causes the two implementations to diverge, the property-testing framework can shrink:

- Fewer orders.
- Fewer customers.
- Simpler statuses.
- Amounts closer to boundaries.
- Stripping unrelated fields.

A small failing example is far easier to understand than a fixture with thousands of records. Save shrunk inputs as regression tests so bugs never return.

### Record Seeds

When tests use random generators, save failing seeds and inputs. Never leave failures as one-off mysteries that cannot be reproduced.

## 16. Metamorphic Testing: Checking Relationships Across Runs

Sometimes exact expected outputs are hard to determine for huge inputs. Metamorphic testing verifies relationships that must hold when transforming inputs or parameters.

For the free-shipping policy:

### Adding an Ineligible Order

Adding a cancelled order must not alter the eligible ID set.

### Adding an Eligible Order with a New ID

The result must gain exactly that ID while all other IDs remain unchanged.

### Permuting Inputs

If the specification promises no input-dependent ordering, permuting the order list must not alter semantic results.

### Raising the Threshold

For non-priority customers, raising the threshold cannot make a previously ineligible order eligible. Scope this rule properly: priority customers waive the threshold and need not change.

### Adding Unrelated Data

Adding an unreferenced customer should not alter the result.

Metamorphic relations must come from the specification. An intuitively obvious relation can fail if business rules involve ranking, quotas, or global limits.

## 17. Differential Testing Across Multiple Implementations

When a specification has multiple engines, run the same fixture across all of them:

~~~text
                 Shared input + parameters
                    /       |       \
                   /        |        \
                  v         v         v
              SQL engine  Java API  DSL interpreter
                  \         |        /
                   \        |       /
                    v       v      v
                    Normalize outputs
                             |
                             v
                     Compare semantics
~~~

Useful pairs:

- SQL query vs. in-memory reference.
- Java Stream vs. imperative loop.
- DSL interpreter vs. optimized IR.
- DSL query vs. generated SQL.
- Constraint solver vs. brute-force enumerator on small domains.
- Stream engine vs. sequential event simulator.
- Desired-state controller vs. pure action planner.

### Do Not Compare Implementations with Different Contracts

For example, one engine using processing time and another using event time can diverge when events arrive late. Align time semantics before comparing, or test that difference intentionally.

If one engine uses exact decimals and another uses double, align precision or define valid tolerances.

### Use Multiple References for High Risk

For decisions affecting money or access control, combine:

- A simple in-memory reference.
- Golden examples reviewed by domain experts.
- A third independent implementation or invariant checks.

Multiple independent oracles reduce the risk of a single flawed reference letting bugs pass silently.

## 18. Testing the Reference Implementation Itself

The reference is also code and can contain bugs. Never assume it is right merely because it looks simple.

Test the reference using:

- Hand-calculated examples with clear expected outputs.
- Decision tables covering key branches.
- Unit tests for individual predicates.
- Boundary and NULL checks.
- Review independent from the author of the production implementation.
- Invariants or metamorphic relations.

### Avoid Common-Mode Failures

A common-mode failure happens when both implementations share the same bug due to shared logic, assumptions, or bad data.

Examples:

- Both call the same buggy currency parser.
- Both misinterpret "paid" as "payment requested."
- The reference invokes the same DSL evaluator.
- Both read from the same misconstructed fixture.

Mitigate this risk by keeping the reference independent, verifying fixtures, reviewing semantics, and including manually computed expected results.

## 19. Analyzing Mismatches on Failure

A good test does not merely report "expected != actual." It tells you where the divergence occurred.

Example:

~~~text
DIFFERENTIAL TEST FAILED
Case: order-policy-seed-1842
Input:
  orderId: 42
  paymentStatus: PAID
  orderStatus: NULL
  customerActive: true
  total: 700000 VND

Reference:
  order 42 excluded

SQL implementation:
  order 42 included

Possible cause:
  NULL orderStatus was treated as not-cancelled in one implementation.
~~~

Diagnostics should include:

- Seed or case ID.
- Shrunk input.
- Parameters and policy version.
- Output from each implementation.
- Extra or missing elements.
- Differing fields.
- Input snapshot/version.
- Relevant engine/version/configuration.

### Failure Categories

- Reference bug.
- Production implementation bug.
- Divergent semantics between the two sides.
- Inconsistent input fixture.
- Overly aggressive or overly weak normalization.
- Nondeterminism from concurrency or time.
- Specification too ambiguous to define expected behavior.

Never edit a test to make it pass before finding the root cause. If a contract gap is uncovered, update the specification and add tests codifying the new decision.

## 20. When Reference Comparison Alone Is Not Enough

Reference comparison is valuable, yet does not replace every other kind of testing.

### Does Not Prove Production Performance

References typically run on small datasets with simple algorithms. They prove nothing about production query plans, throughput, latency, or memory usage.

### Does Not Fully Verify Transaction Semantics

An in-memory loop does not reproduce database isolation, locking, deadlocks, race conditions, or commit behavior. Integration tests on the target database are still needed.

### Does Not Verify External Side Effects

A reference action plan does not prove an external API received a request exactly once. Contract and integration tests with fake sinks/actuators or test environments are needed.

### Does Not Cover All Distributed Behavior

A sequential reference does not reproduce partition failures, network partitions, clock skew, checkpoint recovery, or rebalancing. Failure-injection and distributed tests are still required.

### Does Not Replace Specification Review

Two implementations can match perfectly while both implement the wrong business rule. Domain owners must still verify the contract and canonical examples.

## 21. Process for Building a Reference Test Suite

1. Write the input, output, and semantic contract.
2. Pin snapshot/version, parameters, clock, and timezone.
3. Select the production implementation to test.
4. Write an independent reference with a simple algorithm.
5. Test the reference with hand-computed examples and boundary cases.
6. Build fixtures covering true, false, NULL, and combinations.
7. Run both on the exact same immutable input.
8. Normalize outputs only where allowed by the contract.
9. Compare sequences, sets, multisets, or maps appropriately.
10. Add generators and property-based tests.
11. Add metamorphic relations derived from the specification.
12. Save seeds/shrunk inputs upon failure.
13. Add regression tests for every fixed mismatch.
14. Supplement with integration, concurrency, recovery, and performance tests as needed.

### Sample Test Harness

~~~java
void assertEquivalent(InputSnapshot snapshot,
                      Parameters parameters) {
    Result expected =
        referenceCalculator.calculate(snapshot, parameters);

    Result actual =
        productionEngine.execute(snapshot, parameters);

    NormalizedResult normalizedExpected =
        normalizer.normalize(expected);

    NormalizedResult normalizedActual =
        normalizer.normalize(actual);

    assertEquals(
        normalizedExpected,
        normalizedActual,
        () -> describeDifference(
            snapshot,
            parameters,
            normalizedExpected,
            normalizedActual));
}
~~~

This is illustrative pseudocode. In real systems, the snapshot should be immutable or versioned; the normalizer must preserve duplicates and meaningful properties; and diff messages should avoid printing sensitive data.

## 22. Review Checklist

Before trusting a differential test suite, verify:

- Does the business specification clearly define inputs, outputs, and semantics?
- Is the reference independent of the production implementation?
- Is the reference simple enough to review easily?
- Do both use the exact same snapshot, parameters, clock, and timezone?
- Are null, missing, enum, and pending states clarified?
- Are result structures compared properly as sequence/set/multiset/map?
- Does normalization avoid stripping duplicates?
- Do precision, rounding, and timestamps share the same contract?
- Do fixtures cover boundaries, empty inputs, and condition combinations?
- Are property-based tests and reproducible seeds in place?
- Are metamorphic relations derived from the specification?
- Has the reference itself been tested independently?
- Is there any risk of common-mode failure?
- Do diagnostics help pinpoint failing inputs and differing elements?
- Are there integration tests for transactions, concurrency, recovery, and side effects?
- Is a regression test added after every bug fix?

## Conclusion

Comparing against a simple reference calculation on the same inputs is an effective technique for testing declarative programs. The real implementation may use an SQL optimizer, Java Streams, a DSL engine, a constraint solver, or a distributed runtime; the reference can simply be a loop, small interpreter, or brute-force enumerator. For meaningful comparisons, both sides must share the same snapshot, parameters, and semantic contract, normalizing irrelevant differences while keeping duplicates, order, and precision whenever required. Combining hand-computed examples, boundary cases, property-based testing, metamorphic testing, and differential testing uncovers deeper defects than checking a handful of fixed outputs. A reference does not replace integration, concurrency, recovery, or performance tests, and must be verified independently itself. When built properly, it becomes an understandable oracle for judging whether an engine faithfully executes its specification.
