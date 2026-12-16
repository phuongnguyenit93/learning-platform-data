# Sample Data, Empty Sets, Boundary Values, Duplicates, and Nulls

Testing a declarative program is not just passing in a few normal records and comparing outputs. The result of an SQL query, Java Stream pipeline, rule engine, constraint solver, or desired-state controller depends heavily on the shape and characteristics of input data.

A small yet intentionally designed dataset can uncover many bugs that are hard to catch in production: mishandling empty sets, confusing null with default values, dropping duplicate records, getting boundary conditions wrong at exact thresholds, or assuming input order is always stable.

This lesson focuses on five foundational fixture categories:

- **Sample data:** small, understandable sets of records with clear expected results.
- **Empty sets:** zero elements or zero rows matching a condition.
- **Boundary values:** values just below, exact at, and just above a threshold.
- **Duplicate data:** repeated elements, duplicate keys, or multiple records satisfying the same condition.
- **Nulls:** unknown or absent values under system semantics; must be distinguished from missing fields.

These categories must be tested at every layer: parser/schema validation, logical expressions, execution engine, connectors, and integration with external state. A good fixture not only shows what the program returns, but also helps explain why that result is correct.

## 1. Why Sample Data Quality Matters

A test case has three parts:

1. **Input:** data, parameters, schema, and environment state.
2. **Operation:** the query, pipeline, rule, constraint, or desired state under test.
3. **Oracle:** the expected result or invariant that must always hold.

Example:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

If the fixture only has one customer with one paid order, the test may confirm the query runs, yet fail to test grouping, duplicates, empty input, null totals, or filter boundaries.

An intentional fixture should contain cases that distinguish commonly confused implementations:

- Two different customers to test group keys.
- Two orders from the same customer to test aggregation.
- An unpaid order to test filtering.
- A total equal to 0 to test a valid boundary value.
- A null total to verify null policy.
- Two identical records to verify whether the query uses bag semantics or deduplication.

### Small Fixtures Should Be Discriminating

You do not need thousands of records to verify every rule. A small set can suffice if each record is chosen to isolate one scenario. Avoid fixtures where multiple distinct cases yield the same expected result, because when the test fails it becomes hard to tell which logic is broken.

### Separate Test Data from Expected Results

Expected results should be authored independently of the implementation under test. If a test generates expected output by invoking the same transform function or query logic, a bug can be duplicated in both the implementation and the oracle.

For complex calculations, use a simple reference oracle, hand-computed values on small fixtures, or an independently verified implementation.

## 2. Define Semantics Before Creating Fixtures

Before writing test data, establish the contract:

- Does the dataset preserve duplicates or treat items as a set?
- Does null mean unknown, not applicable, missing field, or empty value?
- Does an empty set yield an empty result, a default value, or an error?
- Are boundaries inclusive or exclusive?
- Is result ordering guaranteed?
- Do aggregates ignore null or propagate null?
- When multiple rules match, are they combined or is one selected?
- If desired state omits a resource, does the controller delete it, keep it, or report an error?

These questions must be answered from the semantics of the DSL, database, API, or domain contract. Do not choose expected results simply by observing what the current implementation happens to do.

### Distinguishing Commonly Confused Concepts

| Concept | Typical Meaning | Example |
|---|---|---|
| Empty | No elements/rows | A list with 0 elements |
| Null | No defined value | SQL NULL |
| Missing | Field is absent | JSON without the key |
| Blank | String exists but has no meaningful characters | Empty string or whitespace only |
| Zero | Numeric value equal to 0 | Quantity of 0 |
| Duplicate | A value/record appears multiple times | Two orders with identical content |

An empty collection is not a collection containing one null element. An empty string is not null. Zero is not missing. Tests must distinguish them whenever the domain can receive those states.

## 3. Designing a Basic Sample Dataset

Suppose a domain has customers and orders. A small fixture:

~~~text
Customers
customer_id | segment
------------|---------
C01         | MEMBER
C02         | GUEST
C03         | MEMBER

Orders
order_id | customer_id | status  | total
---------|-------------|---------|------
O01      | C01         | PAID    | 100
O02      | C01         | PAID    | 50
O03      | C02         | PENDING | 80
O04      | C03         | PAID    | 0
O05      | C03         | PAID    | NULL
~~~

This fixture allows testing:

- C01 has multiple orders totaling 150.
- C02 has no PAID orders.
- C03 has an order with total 0 and one with null total.
- Inner joins, left joins, and group keys can be tested.
- Differences among COUNT(*), COUNT(total), and SUM(total) can be verified.

Expected results must state assumptions explicitly. Under standard SQL semantics, SUM ignores nulls; for a group containing only null values, SUM returns null. COUNT(*) counts rows, while COUNT(total) counts only non-null total values. If nulls should be replaced with 0, COALESCE or an equivalent rule must be written in the query.

### Fixture Names Express Purpose

Name tests after the behavior they verify:

- empty_orders_returns_no_groups
- paid_orders_group_by_customer
- sum_ignores_null_but_preserves_all_null_group
- duplicate_rows_are_counted_by_bag_semantics
- amount_at_limit_is_included

Clear names help reviewers understand which contract each test protects.

## 4. Testing Empty Sets

An empty set is a valid input in many systems. It often reveals bugs that assume at least one element is always present.

### Empty Collections in Java

~~~java
List<Integer> values = List.of();

long count = values.stream()
    .filter(value -> value > 10)
    .count();

int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

Count is 0; sum on an empty IntStream is 0. However, reduce without an identity returns Optional.empty. Clearly identify which operations have an identity and which need to represent the absence of a result.

~~~java
Optional<Integer> maximum = values.stream()
    .max(Integer::compareTo);
~~~

maximum has no value. Never call get without checking Optional.

### Empty Relations in SQL

~~~sql
SELECT COUNT(*) FROM orders WHERE status = 'UNKNOWN';
~~~

COUNT(*) over an empty result set returns 0.

~~~sql
SELECT SUM(total) FROM orders WHERE status = 'UNKNOWN';
~~~

SUM over an empty set returns NULL in SQL. This is an important difference between COUNT and SUM/AVG/MIN/MAX.

If the application expects a sum of 0, express that explicitly:

~~~sql
SELECT COALESCE(SUM(total), 0)
FROM orders
WHERE status = 'UNKNOWN';
~~~

Tests should distinguish empty input from input containing records where every total is null. Both cases can return the same SUM result while COUNT(*) differs.

### Empty in Logic and Constraints

In logic, conjunction over an empty set is typically true by vacuous truth, whereas disjunction over an empty set is false. In programming, allMatch on an empty stream returns true and anyMatch returns false.

~~~java
boolean allPositive = values.stream()
    .allMatch(value -> value > 0);

boolean anyNegative = values.stream()
    .anyMatch(value -> value < 0);
~~~

When values is empty, allPositive is true and anyNegative is false. If the domain requires "there must be at least one element and all must be positive," check non-emptiness explicitly.

~~~java
boolean nonEmptyAndAllPositive =
    !values.isEmpty() &&
    values.stream().allMatch(value -> value > 0);
~~~

An empty constraint set is usually considered SAT because no constraint is violated. Tests must distinguish "no solution exists" from "no constraints were declared."

### Empty in Desired State

For a resource-managing controller, an empty desired resources list might mean:

- No resources need to be created.
- Delete existing managed resources in scope.
- Do not manage that resource group.

These three meanings differ. An empty configuration must not automatically be treated as a delete command if the API distinguishes a missing field, an empty list, and explicit deletion.

### Empty-Set Test Matrix

| Input | Question to Check |
|---|---|
| Empty collection | What do count, sum, all/any, and min/max return? |
| Query with zero rows | Does aggregate return 0 or NULL? |
| Filter removes all rows | Does it produce a spurious group? |
| Join with no matches | How do inner join and left join differ? |
| Empty rule set | What is the default decision? |
| Empty desired resource list | No-op or delete? |

## 5. Testing Boundary Values

Bugs frequently appear at condition boundaries: greater-than vs. greater-than-or-equal, inclusive vs. exclusive min/max, overflow, maximum length, or expiration timestamps.

For a threshold T, test at least:

- T - 1 representation unit.
- T.
- T + 1 representation unit.

The unit must match the data type. For integers it may be 1; for decimals it may be the smallest scale accepted by the domain; for timestamps it may be 1 millisecond, microsecond, or tick depending on precision.

### Predicate Boundaries

~~~sql
SELECT order_id
FROM orders
WHERE total >= 100;
~~~

The fixture should include totals 99, 100, and 101. Expected results are 100 and 101. If the query changes to total > 100, only 101 is selected.

### Interval Boundaries

~~~sql
WHERE created_at >= :start_time
  AND created_at < :end_time
~~~

This is a half-open interval [start, end). Tests need records exactly at start, immediately before end, and exactly at end. Half-open intervals commonly allow adjacent time ranges to concatenate without overlap.

Specifically for timestamps, define timezone, storage precision, and daylight saving transition rules if applicable. Serializing values with milliseconds when the database stores microseconds can introduce bugs at boundaries.

### Numeric and Data Type Boundaries

Test:

- Type minimum/maximum values.
- Negative values if allowed by the domain.
- Zero.
- Decimals at maximum scale.
- Multiplication/addition with overflow risk.
- NaN and positive/negative infinity if floating-point types are used.
- Conversions among integer, decimal, and floating-point types.

Do not use arbitrary epsilons when checking financial decimals. If the domain requires exact decimals, use a decimal type and the specified rounding policy.

### String and Collection Boundaries

With minLength = 1 and maxLength = 20, test:

- Length 0.
- Length 1.
- Length 20.
- Length 21.
- Multi-byte Unicode characters or combining characters.
- Whitespace-only strings.
- Strings containing characters disallowed by the pattern.

Length can be measured in bytes, UTF-16 code units, Unicode code points, or grapheme clusters. The contract must state the unit clearly.

### Count and Concurrency Boundaries

For a batch size limit N, test N-1, N, and N+1. For max retries = 3, test 2, 3, and 4 failures. For a concurrency limit = 10, test 9, 10, and 11 concurrent requests.

Values right at the limit are commonly missed due to wrong comparison operators or checking before vs. after incrementing a counter.

## 6. Testing Duplicates

Duplicates take several forms:

- Two records identical across all fields.
- Two records sharing a business key with different payloads.
- Multiple rows sharing a group key.
- Two rules with identical conditions.
- Two events sharing an event ID.
- Two desired resources sharing an identity.

Do not collapse all forms into a single "duplicate" test. Each form has distinct semantics.

### SQL Uses Bag Semantics by Default

Standard SQL queries preserve duplicates. Example:

~~~sql
SELECT status FROM orders;
~~~

If three rows have status PAID, the result has three PAID rows. Only DISTINCT removes duplicate values in the projection:

~~~sql
SELECT DISTINCT status FROM orders;
~~~

Tests must verify whether a query intentionally uses DISTINCT or needs to preserve occurrence counts.

### COUNT and COUNT DISTINCT

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(customer_id) AS non_null_customer_count,
  COUNT(DISTINCT customer_id) AS unique_customer_count
FROM orders;
~~~

All three values can differ. COUNT(*) counts rows; COUNT(column) skips nulls; COUNT(DISTINCT column) counts distinct non-null values.

### GROUP BY and Duplicates

GROUP BY groups rows sharing the same key. If two orders have the same customer_id, aggregates must include both according to contract semantics.

A common mistake is converting data into a Set before aggregating, unintentionally dropping duplicate records. If the input contains repeated events where each event represents a separate transaction, deduplication can lose revenue or counts.

### Joins Can Multiply Rows

If the left table has one record and the right table has two records with the same join key, an inner join produces two result rows. If one row is desired, an explicit record-selection rule or aggregation is needed.

Join fixtures should include:

- A key with a single match.
- A key with multiple matches.
- A key with no match.
- A null join key.

### Duplicates in Java

Lists preserve order and duplicates; Sets typically deduplicate elements via equals/hashCode or a comparator. Tests must verify collection type and equality semantics.

~~~java
List<String> values = List.of("A", "A", "B");

long listCount = values.stream().count();
long distinctCount = values.stream().distinct().count();
~~~

listCount is 3, distinctCount is 2. If object equality is not properly overridden, distinct may fail to recognize objects sharing the same business key.

### Duplicates in Events and Desired State

Consumers may receive the same event multiple times due to at-least-once delivery. Tests must verify idempotency/deduplication keys. A desired-state controller may receive the same spec repeatedly; repeated reconciliation should not create duplicate resources if operations are designed to be idempotent.

## 7. Testing Null, Missing, and Unknown

Nulls are error-prone because different systems use similar notation with different semantics.

### SQL NULL and Three-Valued Logic

In SQL, comparisons against NULL normally return UNKNOWN rather than TRUE or FALSE:

~~~sql
SELECT *
FROM orders
WHERE total = NULL;
~~~

This predicate selects zero rows. To check for null, use:

~~~sql
WHERE total IS NULL
~~~

or:

~~~sql
WHERE total IS NOT NULL
~~~

In WHERE, only rows whose predicate evaluates to TRUE are retained; both FALSE and UNKNOWN are filtered out. Thus:

~~~sql
WHERE NOT (total > 100)
~~~

does not select rows with total NULL, because NOT UNKNOWN is still UNKNOWN.

### NULL in Aggregates

SUM, AVG, MIN, and MAX normally ignore null values; COUNT(column) also ignores nulls; COUNT(*) counts rows regardless of null columns. When there are no non-null values, SUM/AVG/MIN/MAX return NULL under SQL semantics.

Tests should distinguish:

- No rows.
- Rows present, but all totals null.
- Both null totals and zero totals present.
- One or more valid totals.

### NULL in Joins

In standard equality joins, NULL does not equal NULL; two null keys do not match. If the domain requires null-safe equality, a database-supported operator or syntax must be used, and tests must target the specific dialect.

GROUP BY follows a different rule than equality joins: rows with null values in the same grouping key are placed into the same group. Therefore, testing null join keys and testing null group keys must be separate tests; do not infer GROUP BY behavior from equality comparison.

### NULL in Database Constraints

A CHECK constraint generally rejects expressions that evaluate to FALSE, while expressions yielding UNKNOWN due to NULL may be accepted. For example, CHECK (total >= 0) does not replace NOT NULL if total is required. Tests should exercise negative totals, zero totals, and null totals.

UNIQUE rules with multiple null values differ across databases and dialects. If uniqueness is a business invariant, test on the real database and consider expressing the invariant more explicitly instead of relying on generic assumptions about null.

### Null in Java

Java references can be null. A Stream pipeline can throw a NullPointerException if a method reference or lambda dereferences a null value:

~~~java
List<String> names = Arrays.asList("Ada", null, "Lin");

long nonNullCount = names.stream()
    .filter(Objects::nonNull)
    .count();
~~~

Optional represents the absence of a single value, but does not automatically replace collections that may contain nulls. Optional.empty differs from Optional.of("") and from an omitted field in JSON.

### Null in JSON and APIs

These three payloads can have distinct meanings:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

A missing field may mean keep the existing value in a PATCH; explicit null may request clearing the value; an empty string may be a valid string or be rejected by validation. The API contract must specify this clearly.

### Null in Constraints

A schema may allow null as a type alternative, or forbid null while keeping the field optional. Optional field and nullable field are two orthogonal axes:

- Optional: the field may be omitted.
- Nullable: if present, the value may be null.

JSON Schema example:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    }
  }
}
~~~

This schema allows nickname to be omitted or hold a string/null because the field is not listed in required. To make the field mandatory while still nullable, add nickname to required.

## 8. Test Data Matrix

A baseline matrix can serve as a starting point:

| Category | Fixture | Question |
|---|---|---|
| Empty | 0 records, filter removes all | Empty result or default? |
| Singleton | 1 record | Any bug assuming multiple elements? |
| Boundary low | Just below min | Wrongly accepted? |
| Boundary exact | Exactly at min/max | Inclusive or exclusive? |
| Boundary high | Just above max | Properly rejected? |
| Duplicate exact | Two identical rows | Multiplicity preserved? |
| Duplicate key | Same key, different payload | Pick, merge, or report conflict? |
| Null field | Field has value null | Unknown, skipped, or error? |
| Missing field | Key absent | Default, preserved, or error? |
| Mixed null | Null and non-null present | How do aggregates/predicates behave? |
| Reordered | Same data, different order | Does result depend on order? |
| Large/skewed | Many records, skewed keys | Resource limit or wrong plan? |

The matrix is not a rigid checklist. Select cases based on domain semantics and risk.

## 9. Creating Reproducible Fixtures

A good test must be repeatable with the same inputs and equivalent environment.

### Use Fixed Data for Unit Tests

- Specify records and expected output explicitly.
- Use stable IDs.
- Use fixed timestamps instead of the current clock.
- Specify timezones explicitly.
- Do not depend on row order if the query has no ORDER BY.
- Do not depend on live data in developer environments.

### Seed Automatically Generated Data

Property-based tests or performance tests may generate data. Use a fixed seed to reproduce failures:

~~~java
Random random = new Random(20261209L);
~~~

When a test fails, record the seed and the minimal failing input. For complex generators, save the shrunk example for regression.

### Builder/Factory Fixtures

Builders help create data whose intent is obvious:

~~~java
Order paidOrder(String id, String customerId, BigDecimal total) {
    return new Order(id, customerId, Status.PAID, total);
}
~~~

Avoid hiding too many defaults inside a factory. Tests should make it easy to see which fields matter and which fields use defaults.

### Isolate Fixtures from the Environment

Integration tests may need a real database or service. Use isolated containers or test environments, fixed migration/schema versions, and explicit cleanup. Never let tests depend on records left over from a previous run.

## 10. Expected Results and Test Oracles

An oracle can be:

- Expected rows or collections.
- Expected counts or aggregates.
- Expected error codes.
- Invariants that must hold.
- Expected state transitions.
- Plan properties such as creating no duplicate resources.

### Order-Independent Result Comparison

If a query has no ORDER BY, SQL does not guarantee output order. Tests should compare multisets or sort results inside the test before comparing, while preserving multiplicity.

Do not use a Set if duplicates are meaningful. A Set can mask bugs where a query returns extra or missing duplicate rows.

### Checking Types and Nullability

Do not compare only formatted display text. Verify data types, decimal scales, timestamp precision, nullability, and encoding if required by the contract.

### Checking Errors

Negative test cases should verify the exact error category and source location. For example, constraint violations should differ from parse errors; invalid null should differ from a missing field if the API distinguishes them.

## 11. Testing SQL Queries

SQL requires fixtures covering bag semantics, null logic, join cardinality, and aggregate behavior.

### COUNT and SUM Example

~~~sql
SELECT
    customer_id,
    COUNT(*) AS rows_count,
    COUNT(total) AS totals_present,
    SUM(total) AS total_sum
FROM orders
GROUP BY customer_id;
~~~

With fixture:

~~~text
customer_id | total
------------|------
C01         | 100
C01         | 50
C02         | NULL
~~~

Expected:

~~~text
customer_id | rows_count | totals_present | total_sum
------------|------------|----------------|----------
C01         | 2          | 2              | 150
C02         | 1          | 0              | NULL
~~~

Add a zero-row test to verify aggregates without GROUP BY: COUNT(*) is 0 and SUM(total) is NULL.

### Join Cardinality

Create two rows with the same customer_id in the right-hand table to verify the join multiplies results as expected. Create a customer with no orders to distinguish inner join from left join.

### DISTINCT and Duplicates

Compare queries with and without DISTINCT. If input data consists of events, check whether duplicate event IDs are deduplicated per contract or counted twice.

### Dialect-Specific Behavior

Details such as null-safe equality, collation, timestamp types, and boolean semantics vary across databases. Integration tests must run against the actual dialect rather than mocking JDBC results alone.

## 12. Testing Java Streams and Collection Pipelines

Java Streams need tests for:

- Empty streams.
- Singletons.
- Duplicate values.
- Null elements if permitted by the collection.
- Encounter order.
- Stateful operations.
- Sequential and parallel behavior where applicable.
- Reduction identity and associativity.

### Reduce and Identity

~~~java
int sum = values.stream()
    .reduce(0, Integer::sum);
~~~

For an empty collection, the result is the identity 0. When using reduce without an identity:

~~~java
Optional<Integer> sum = values.stream()
    .reduce(Integer::sum);
~~~

An empty collection returns Optional.empty. The two APIs have different semantics and tests must reflect that choice.

### Duplicates and Distinct

Test that Lists keep duplicates, distinct removes items according to equality semantics, and custom object equality matches the right business key.

### Parallel Reduction

Accumulators/combiners must satisfy the collector contract. Test with multiple partitioning schemes or parallel streams to detect non-associative reductions, shared mutable state, or unintended dependence on encounter order.

## 13. Testing Logic Rules and Constraint Solvers

For logic/rule engines, fixtures should cover:

- Zero facts.
- One fact.
- Multiple duplicate facts.
- Facts with null or missing fields.
- Two rules matching simultaneously.
- Non-matching rules.
- Conditions right at boundaries.
- Contradictory constraints.
- Multiple solutions and zero solutions.

### Distinguishing SAT, UNSAT, and UNKNOWN

A solver can return:

- SAT: a solution was found.
- UNSAT: proved no solution exists.
- UNKNOWN/timeout: could not determine within current limits.

UNKNOWN is not equivalent to UNSAT. Tests must confirm that timeouts or resource limits are not misinterpreted as "no solution exists."

### Duplicate Facts

Some rule engines treat facts as a multiset and may fire rules multiple times; others deduplicate by identity or equality. Test multiplicity and rule firing counts.

### Null and Missing Facts

Do not assume every logic engine uses SQL three-valued logic. Some treat missing as false, some use unknown, and some reject incomplete data. Contracts and tests must match the specific engine.

## 14. Testing DSLs and Schema Validation

For DSLs, JSON/YAML configs, or schemas:

- Is an empty document/set valid?
- May optional fields be omitted?
- Do nullable fields accept null?
- Are unknown fields rejected or ignored?
- How are duplicate keys in YAML/JSON handled?
- Are number, string, and array boundaries enforced?
- Are enums and patterns validated properly?
- Do two rules with the same name or two routes with the same condition conflict?

A parser may accept a document syntactically while the semantic validator must reject it due to constraints. Tests should separate these two layers.

### Duplicate Keys in Documents

Some JSON/YAML parsers accept duplicate keys and pick the last value, whereas others raise an error. This is a source of divergence between validators and runtime. Choose a clear policy and test with the real parser used in production.

## 15. Testing Desired State and Reconciliation

A desired-state system receives a target state description and compares it against observed state to decide actions.

Fixtures should cover:

- Desired empty and observed empty.
- Desired has resource, observed lacks it.
- Desired and observed match.
- Resource exists but configuration has drifted.
- Resource with duplicate identity.
- Extra resource no longer in desired state.
- Missing/null/default fields.
- API timeout or stale observed state.

### Reconciliation Idempotency

Running reconcile repeatedly with the same stable desired and observed state should stop producing unnecessary changes. Tests should verify that the first run creates/updates and subsequent runs are no-ops once state matches.

### Missing, Null, and Default

In a configuration API, an omitted field may mean keep the current value; null may mean delete/clear; a default value may be applied upon creation. Tests must cover all three.

### Drift and Eventual Consistency

Observed state may lag behind. One reconcile pass may issue a resource-create call while an immediate subsequent read still does not show the resource. Tests should distinguish eventual consistency from true errors and avoid creating duplicates through blind retries.

## 16. Combining Boundaries with Duplicates and Nulls

Data categories should not always be tested in isolation. Complex bugs often hide at intersections:

- Two records with duplicate keys, one with a null amount.
- A set containing exactly one record at the max boundary.
- An empty set combined with a null parameter.
- Multiple rules with equal priority and one unknown condition.
- A desired resource with a missing field while observed has explicit null.
- Timestamp right at the end boundary combined with a duplicate event ID.

SQL example:

~~~sql
SELECT customer_id, COUNT(*), SUM(total)
FROM orders
WHERE total >= :minimum
GROUP BY customer_id;
~~~

The fixture should include a total equal to the threshold, a value just below it, two rows with duplicate keys, a null total, and a case where zero rows satisfy the predicate. A single test can simultaneously uncover inclusive-boundary bugs, duplicate counting bugs, and null-handling errors.

However, do not make every test overly complex. Keep simple tests for individual semantics, then add a few combined tests to check interactions.

## 17. Property-Based Testing and Generators

Manual tests suit understandable examples. Property-based testing generates many inputs to check invariants.

Example properties:

- Filters do not invent new records outside the input.
- Distinct never increases element count.
- Sorting preserves the input multiset.
- Partitioning input, summing each partition, and combining equals the whole-dataset sum when the operation is associative under contract semantics.
- Repeated reconciliation on the same stable state emits no new changes.
- A constraint solver never reports SAT for an assignment that violates constraints.

### Generators Must Produce Structured Data

Purely random data rarely hits boundaries or duplicates. Generators should proactively produce:

- Empty sets and singletons.
- Values close to thresholds.
- Duplicate keys with identical and differing payloads.
- Null/missing values at controlled rates.
- Skewed distributions.
- Unicode strings and boundary lengths.
- Timestamps near boundaries.

### Shrinking

When a property fails, the framework should shrink the input to find the smallest example still reproducing the bug. Save the shrunk example as a permanent regression test.

### Seed and Reproducibility

Record the seed, generator version, and shrunk input. If tests depend on a clock, randomness, or external services, inject a fixed clock, seeded RNG, or mock/fake provider for reproducibility.

## 18. Metamorphic Testing

Some queries or solvers cannot easily provide exact expected outputs for large inputs. Metamorphic testing checks relationships across outputs of multiple runs.

Examples:

- Adding a record that fails the filter leaves output unchanged.
- Permuting input leaves order-independent aggregate results unchanged.
- Adding a duplicate record increases COUNT by exactly one if the query uses bag semantics.
- Adding a record with a null amount leaves SUM unchanged under SQL semantics while increasing COUNT(*).
- Adding a new constraint can only keep or shrink the solution set, never expand it.
- Re-running reconcile after convergence produces no further actions.

Metamorphic relations must respect semantics. With floating-point addition or ORDER BY queries, permuting input may not preserve bitwise output or row order.

## 19. Test Data Quality and Fixture Lifecycle

Fixtures themselves can be buggy. Before using them, verify:

- Primary/business keys are unique when required by contract.
- Foreign keys point to existing records.
- Timestamps and timezones are valid.
- Decimals do not exceed precision/scale limits.
- Nullability matches the schema.
- Duplicates are created deliberately.
- Expected outputs do not go stale when schemas evolve.

When a schema evolves, update fixtures alongside migrations. Avoid sharing one giant fixture across all tests if doing so creates cross-test coupling.

### Isolation and Cleanup

Integration tests should create data in isolated transactions or namespaces, clean up afterward, and avoid sharing IDs that collide with other tests.

Parallel tests must avoid sharing mutable fixtures or unisolated database state.

## 20. Common Mistakes in Test Data Design

**Testing only normal data.** Bugs with empty sets, boundaries, duplicates, and nulls go undetected. Add fixtures per semantic group.

**Confusing empty with null.** A set with zero records differs from a set with records whose fields are null. Write separate tests.

**Using a Set to compare all results.** Sets hide duplicate outputs. Use ordered lists or multisets depending on the contract.

**Not testing exact thresholds.** Include values immediately below, exactly at, and immediately above the threshold.

**Generating expected results with the implementation logic.** The oracle can repeat the same bug. Compute expected outputs independently.

**Fixtures relying on accidental ordering.** Assert order only when the DSL/query guarantees ordering.

**Using the current system clock.** Tests become flaky around midnight, timezones, or daylight saving transitions. Inject a fixed clock.

**Using unseeded randomness.** Failures become hard to reproduce. Record seeds and save failing examples.

**Overly simplistic connector mocks.** Mocks may miss nulls, pagination, collation, or transactions of the real backend. Add adapter contract tests.

**Ignoring duplicates from retries.** Events or reconciles can re-run. Test idempotency and deduplication.

## 21. Process for Building a Test Matrix

A practical workflow:

1. Read the operation contract and list semantics to protect.
2. Distinguish empty, missing, null, blank, and zero.
3. Identify thresholds, min/max, precision, and time intervals.
4. Define equality, business keys, and duplicate policies.
5. Create small fixtures for each individual behavior.
6. Write expected results independently.
7. Add combined tests for categories with high interaction risk.
8. Supplement with property-based/metamorphic tests for invariants.
9. Run integration tests on real connectors/dialects.
10. Save seeds and minimized examples for every discovered bug.

### Example Matrix for an Operation

Operation: compute the sum of totals for PAID orders with total greater than or equal to minimum.

| Case | Data | Expected |
|---|---|---|
| Empty | No orders | GROUP BY returns 0 rows; scalar aggregate returns SUM NULL or 0 with COALESCE |
| Below boundary | total = minimum - unit | Excluded |
| Exact boundary | total = minimum | Included if condition is >= |
| Above boundary | total = minimum + unit | Included |
| Duplicate | Two separate orders with the same total | Both counted if not deduplicated |
| Null total | PAID order with NULL total | Excluded from comparison; distinguish COUNT(*) and SUM |
| Wrong status | PENDING order with high total | Excluded |
| All null | Only PAID orders with NULL total | SUM is NULL without COALESCE |
| No match | Data exists, no order matches | No groups produced if GROUP BY query has zero matching rows |

This matrix can be realized with SQL fixtures, Java collections, or query engine data generators.

## 22. Self-Check Questions

1. Why is a small, discriminating fixture usually more helpful than a large, unfocused fixture?
2. Distinguish empty, null, missing, blank, and zero.
3. Why do COUNT(*) and SUM behave differently on empty sets?
4. For threshold T, which values should be tested?
5. How does SQL bag semantics affect comparing expected results?
6. Under what circumstances can a join produce duplicate output rows?
7. How does SQL NULL affect WHERE, NOT, and JOIN?
8. How does an optional field differ from a nullable field?
9. How should a desired-state controller test idempotency and empty desired state?
10. How do property-based testing and metamorphic testing complement manual fixtures?
11. Why should expected results not be generated by the implementation under test?
12. When are adapter contract tests needed instead of just mocking a connector?

Testing declarative data starts with semantics, then selects fixtures that distinguish correct from incorrect handling. Empty sets, boundary values, duplicates, and nulls are small categories with high bug-finding power; they should be tested individually and in high-risk combinations. Combining fixed fixtures, property-based testing, metamorphic relations, and integration tests on real backends lets teams confirm not only that a program runs, but that it upholds its contract when data is missing, repeated, near thresholds, or absent of values.
