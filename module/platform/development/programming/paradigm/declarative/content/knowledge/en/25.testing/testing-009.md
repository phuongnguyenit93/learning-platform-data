# Contract Testing Between Specifications and Diverse Execution Engines

A declarative specification describes results, relationships, or rules that must hold. The exact same specification can execute across multiple engines: SQL databases, Java Streams, logic/rule engines, constraint solvers, or desired-state controllers. When multiple engines are expected to honor the same contract, they must yield equivalent outcomes across the published data domain and preconditions.

Contract testing defines the exact semantics a specification commits to, then verifies whether each execution engine complies. Differential testing runs the same input across multiple backends and compares outcomes; conformance testing runs a standard suite against each backend; property-based and metamorphic testing verify general laws rather than just a few fixed examples.

The challenge is that backends have distinct native semantics. SQL uses three-valued logic and gives no row-order guarantee without ORDER BY; Java Streams typically operate on ordered collections using two-valued Booleans; constraint solvers may emit multiple solutions in unspecified order; desired-state controllers may converge asynchronously over multiple reconcile cycles. Before comparing results, therefore, you must define the shared contract, portability domain, and permitted differences.

## 1. Why Is Multi-Backend Contract Testing Needed?

Suppose a system stores an order-lookup rule as a DSL:

~~~text
status = PAID AND total > money(500000, "VND")
~~~

This specification can be:

- Compiled to SQL so a database filters orders.
- Executed via Java Predicates or Streams over an in-memory collection.
- Translated into rules for a logic engine.
- Used as a condition inside an event-processing pipeline.

If each backend interprets currency, nulls, numeric types, or PAID status differently, the same specification produces conflicting results. This is especially hazardous when switching backends via configuration, running shadow comparisons, or using one backend to test another.

Contract testing catches semantic drift before rollout. It also clarifies which backends support the specification fully, which support only a subset, and which conditions must be rejected.

## 2. What Does a Contract Include?

A semantic contract is more than sample inputs and outputs. It must define:

| Component | Questions to Answer |
|---|---|
| Input domain | Which data types and input states are valid? |
| Expression semantics | What does each operator, function, and construct mean? |
| Type rules | What are operand types, conversions, and result types? |
| Null/missing | How are null, missing, and empty handled? |
| Collection semantics | Is the output a set, bag, or sequence? Are duplicates kept? |
| Ordering | When does order matter and when is it guaranteed? |
| Numeric/time | How are precision, rounding, timezones, and boundaries defined? |
| Error contract | Which errors are rejected vs. treated as valid outcomes? |
| Side effects | May execution mutate external state? |
| Consistency | Must results be synchronous or may they converge later? |
| Capability | Which operators or features must a backend support? |
| Version | How are contract and schema versions identified? |

If these points go undefined, tests comparing two outputs can report false alarms or miss critical bugs.

## 3. Specification and Executor Must Be Tested Separately

The specification defines meaning; the executor implements that meaning in a concrete runtime:

~~~text
                  Semantic contract
                         |
              +----------+----------+
              |          |          |
              v          v          v
          SQL backend  Java backend  Rule backend
              |          |          |
              v          v          v
           Result A   Result B   Result C
              |          |          |
              +----------+----------+
                         |
                 Contract assertions
~~~

There are two separate questions:

1. Does the specification describe the business requirement accurately?
2. Does each executor implement the described semantics faithfully?

If both the SQL and Java backends return the exact same wrong answer because the DSL specification is flawed, pure differential tests will still pass. Independent test oracles—such as outcomes calculated from verified business examples or a simple, reviewable reference evaluator—are essential.

## 4. Conformance Testing vs. Differential Testing

**Conformance testing** runs a standard test suite against each backend. Every backend must pass the contract assertions.

**Differential testing** feeds the same inputs through two or more backends and compares outputs. It helps when independent oracles are unavailable for every scenario.

| Technique | Goal | Key Caveat |
|---|---|---|
| Golden/example tests | Verify known outcomes | Depends on expected result quality |
| Conformance suite | Verify backends against the contract | Must share common test definitions |
| Differential tests | Detect divergences across backends | Backends can still be wrong together |
| Property-based tests | Verify laws across many inputs | Needs domain-accurate generators and shrinkers |
| Metamorphic tests | Verify relationships across runs | Apply only semantically valid laws |
| Integration tests | Verify real backends and transactions | Slower, requires proper environment |

Combine multiple techniques rather than relying on one test style.

## 5. Defining a Portable Semantic Subset

Not every specification runs equivalently on every backend. A system can publish a portable subset—the set of operators, types, and constructs with unified semantics across all supported executors.

Example:

| Feature | SQL | Java Evaluator | Logic Engine | Portable? |
|---|---|---|---|---|
| Equality on non-null scalars | Yes | Yes | Yes | Yes |
| Boolean AND/OR | Yes | Yes | Yes | Yes, if null policy aligns |
| Specific string collation | Per database | Per Java/locale | Per engine | Only when explicitly normalized |
| Engine-specific regex | Per dialect | Per library | Per extension | Not by default |
| Unordered results | Yes | Collection-dependent | Engine-dependent | Requires canonicalization |
| Side-effecting functions | Unsafe in predicates | Possible yet dangerous | Engine-dependent | Should not be portable |

The portable subset must be documented and versioned. When an expression falls outside the subset, the compiler should raise UnsupportedFeature or require explicit backend capabilities—never silently swap in approximate semantics.

## 6. Capability Matrices Help Pick the Right Backend

Backends may support only part of a DSL. Engines should publish capabilities:

~~~text
Backend: SQL-Postgres
  equality: yes
  interval-overlaps: yes
  regex: dialect-specific
  window-functions: yes
  recursive-rules: no

Backend: JavaEvaluator
  equality: yes
  interval-overlaps: yes
  regex: library-defined
  window-functions: no
  recursive-rules: limited
~~~

A capability matrix should describe semantics, not merely feature flags. Regex may exist on both backends yet differ in dialect, Unicode classes, and timeout behavior.

During compilation, the engine can:

- Accept the expression if the backend fulfills the full contract.
- Rewrite using a proven equivalence.
- Split execution between backend and application if semantics hold.
- Reject with clear diagnostics.

Never silently fall back to an in-memory Java evaluator if loading full tables into application memory breaks security, consistency, or resource contracts.

## 7. Building a Shared Conformance Test Harness

A harness can define an interface for each backend:

~~~java
interface SpecificationExecutor {
    String backendId();
    Capabilities capabilities();
    ExecutionResult execute(
        CompiledSpecification specification,
        TestDataset dataset,
        ExecutionContext context
    );
}
~~~

This API is illustrative. The harness prepares datasets, compiles specifications, runs each executor, and normalizes outputs before comparison.

A test case can be stored as:

~~~yaml
id: paid-orders-over-threshold
contractVersion: 1
expression: status = PAID AND total > money(500000, "VND")
dataset: orders-basic
expected:
  ids: [O-2, O-5]
assertions:
  resultKind: unordered-bag
  errors: none
~~~

Test cases should be structured data runnable across backends. Avoid writing separate test suites per implementation where each backend quietly ends up verifying different semantics.

## 8. Normalizing Outputs Before Comparison

Two backends can return the same rows in different orders. If the contract promises no ordering, direct list comparison produces false failures.

You can normalize by:

- Sorting by a stable key when results lack order semantics.
- Preserving duplicates when the contract specifies a bag/multiset.
- Converting to a set only when the contract confirms duplicates do not matter.
- Normalizing decimals to published precision/scale.
- Normalizing timestamps to instants or a standard timezone.
- Comparing error codes and categories instead of stack traces/internal messages.

Canonicalization must never erase differences the contract protects. If a query specifies ORDER BY, ordering is part of the result and must not be re-sorted prior to comparison. If bag semantics preserve multiplicity, converting to a set hides duplicate bugs.

## 9. Distinguishing Set, Bag, and Sequence Semantics

Three common collection models:

- **Set:** unique elements, unordered.
- **Bag/multiset:** duplicates allowed, unordered.
- **Sequence:** ordered, duplicates allowed.

Standard SQL queries use bag semantics: identical rows appear twice unless DISTINCT is applied. Java List uses sequence semantics; Java Set uses set semantics; Streams carry encounter order depending on source and operations.

Logic engines may emit substitutions or facts in search-strategy order. Constraint solvers may emit solutions in heuristic order. The contract must declare which model applies.

## 10. SQL Promises No Order Without ORDER BY

Query:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

does not guarantee row order. Databases may alter order based on indexes, plans, parallel execution, or data layout.

When ordering is contracted:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at, id;
~~~

Include a stable tie-breaker like id if created_at can tie. In the Java backend, apply the matching comparator. Canonicalizing by sorting in tests when the specification has no ORDER BY is acceptable; when ORDER BY is present, canonicalization must never override that order.

## 11. NULL and Three-Valued Logic Are Common Divergence Sources

SQL uses TRUE, FALSE, and UNKNOWN. For example:

~~~sql
email = 'a@example.com'
~~~

if email is NULL, the condition yields UNKNOWN. WHERE retains only TRUE rows.

Java Predicates normally return boolean true/false. If a Java evaluator treats null as false, some expressions match SQL inside WHERE yet diverge inside NOT, OR, or projections.

Example:

~~~text
NOT (email = "a@example.com")
~~~

In SQL, NOT UNKNOWN stays UNKNOWN. If a Java evaluator turns null comparison into false and negates it, the result becomes true—a semantic divergence.

The contract must choose one model:

- Three-valued TRUE/FALSE/UNKNOWN.
- Forbidding nulls in predicate operands.
- Defining dedicated null-safe operators.

Every backend must implement the chosen model faithfully.

If three-valued logic is chosen, the Java evaluator cannot represent every expression as a boolean-returning Predicate<T>. Use a dedicated result type:

~~~java
enum TruthValue {
    TRUE, FALSE, UNKNOWN
}
~~~

AND, OR, and NOT must implement the contract's truth table. At the row-filtering step corresponding to SQL WHERE, retain only TruthValue.TRUE; both FALSE and UNKNOWN exclude the row. This avoids collapsing UNKNOWN into false prematurely and breaking NOT relative to SQL.

## 12. Missing, Null, and Empty Need Dedicated Tests

At JSON or configuration boundaries, these states differ:

| Input | Meaning |
|---|---|
| Field missing | Field not supplied |
| Field null | Field present with null value |
| Empty string | String with zero length |
| Empty list | Empty collection |
| Value | Concrete value |

A serializer may map missing and null to the same Java null unless presence bits are preserved. Contract testing must build fixtures for each case and confirm every backend/adapter treats them identically.

In PATCH payloads, missing may mean keep unchanged, null may mean clear, and an empty list may mean delete all elements. Losing that distinction is a boundary-mapping bug, not necessarily a predicate-engine bug.

## 13. Numeric Semantics: Precision, Overflow, and Rounding

Backends use varying numeric types:

- SQL DECIMAL/NUMERIC with fixed precision and scale.
- Java BigDecimal with arbitrary precision and explicit scale.
- Java double using binary floating point.
- Solvers using integer domains or rational arithmetic.

Do not compare money using double if the contract requires exact decimals. Specify:

- Precision and scale.
- Rounding mode.
- Overflow behavior.
- Numeric promotion.
- Whether scale affects equality.
- Whether units/currencies may convert.

For instance, BigDecimal represents 1.0 and 1.00 with different scales; equals and compareTo behave differently. The contract must state whether equality is numeric equality or representation equality.

## 14. Date, Timezone, and Clock Semantics

An expression such as:

~~~text
createdAt >= startOfDay(today())
~~~

depends on timezone and clock. An SQL database may use session timezone; a Java backend may use the JVM default ZoneId; another worker may run in UTC.

For consistent outcomes:

- Inject Clock instead of calling system clocks directly.
- Pass ZoneId explicitly.
- Distinguish Instant, LocalDate, LocalDateTime, and ZonedDateTime.
- Define timestamp precision.
- Define DST gap/overlap policies.
- Share one reference time across a test run.

Never let tests depend on wall-clock execution time. Use fixed clocks or parameterized timestamps so identical inputs yield identical outputs.

## 15. String Comparison and Collation

String equality and ordering can diverge due to:

- Case sensitivity.
- Accent sensitivity.
- Unicode normalization.
- Locale-specific collation.
- Trailing spaces.
- Database collation.

Java String.equals compares UTF-16 code units; databases may use case-insensitive or accent-insensitive collations. A query name = "Lan" can return differently between SQL and Java.

If a DSL requires portable semantics, restrict comparisons to normalized Unicode with a defined case policy, or declare collation explicitly in expressions. Never assume database collation matches String.equals.

## 16. Floating-Point and NaN

IEEE 754 defines NaN, positive infinity, and negative infinity. SQL engines handle NaN differently depending on DBMS; Java primitive double follows IEEE rules; solvers usually avoid floating point or use different domains.

If a DSL allows floating point, the contract must specify:

- Are NaNs allowed?
- Does NaN equal itself?
- Is infinity valid?
- Which epsilon applies for approximate comparisons?
- May optimizers algebraically transform floating-point operations?

Algebraic laws like associativity do not always hold for floating point. (a + b) + c can differ from a + (b + c) due to rounding. Optimizers must not apply real-number laws blindly to floating point without checking semantics.

## 17. Logic Engines and Closed-World vs. Open-World Assumptions

A logic engine may run inference rules:

~~~text
eligible(X) :-
    customer(X),
    paid_order(X),
    not blocked(X).
~~~

A critical distinction lies in assumptions about missing facts:

- Closed-world assumption: anything absent/unknown in the database is treated as false within the model.
- Open-world assumption: missing facts do not prove falsehood; truth may simply be unknown.

SQL processes existing tables under schema and NULL semantics; logic engines may use negation-as-failure or other semantics. Define what "absent fact" means before comparing outputs.

Do not assume SQL NOT EXISTS always equals every form of logic-engine negation when unknown handling, recursion, and stratification differ.

## 18. Constraint Solvers Can Return Multiple Solutions in Unspecified Order

A constraint specification defines domains and rules:

~~~text
x in 1..10
y in 1..10
x + y = 10
~~~

Many solutions are valid. One solver might emit (1,9) first; another emits (9,1). If the contract asks only for any valid solution, tests must not demand a specific order. If optimization is needed, define an objective function and tie-breakers.

Tests should check:

- Returned solutions satisfy every constraint.
- Zero solutions when domains/constraints contradict.
- If enumerating all solutions, the set is complete and duplicate-free.
- If optimizing, the objective reaches the right value with published tie-breaking.
- Solver timeout/unknown is distinct from proven unsatisfiable.

Never equate "no solution found within time budget" with "proven no solution exists."

## 19. Desired-State Controllers Are Tested by Convergence, Not Instant Output

A controller receives desired replicas = 3 while observed replicas = 1. After the first reconcile, observed may only reach 2 due to asynchronous actions or unready resources.

Controller contracts typically specify eventual convergence:

~~~text
Desired: replicas = 3
Observed: 1
      |
      v
Reconcile
      |
      v
Observed: 2
      |
      v
Reconcile again
      |
      v
Observed: 3
~~~

Do not require final state after a single reconcile if runtime contracts allow multiple rounds. Instead, assert within a finite deadline that state converges toward desired, stays within invariants, and repeated reconciles emit no spurious mutations.

Controllers also need drift tests: when observed state changes externally, reconciliation restores desired state per policy.

## 20. Idempotency and Side Effects Are Part of the Contract

Two executors may return identical data while producing different side effects:

- Sending emails twice.
- Writing differing audit record counts.
- Creating duplicate resources.
- Updating databases outside transactions.

If a specification expresses only a pure predicate, keep side effects outside the evaluation contract. If a DSL describes actions, the contract must specify:

- When actions trigger.
- Idempotency keys.
- Retry semantics.
- Transaction boundaries.
- Compensation on failure.
- Event delivery guarantees.

Tests must verify not only outputs, but also side-effect counts, ordering, and post-retry/cancellation state.

## 21. Error Contracts Across Backends

Backends report failures differently: SQLException, Java exceptions, solver timeouts, or unsupported rules. Never compare raw messages or stack traces directly.

Normalize into error categories:

| Contract Category | Example |
|---|---|
| InvalidSyntax | DSL fails to parse |
| UnknownSymbol | Field/function does not exist |
| TypeMismatch | Incompatible operand types |
| ConstraintViolation | Input violates domain bounds |
| UnsupportedFeature | Backend lacks operator support |
| Unsatisfiable | Proven zero solutions exist |
| Unknown | Insufficient time/resources to conclude |
| Timeout | Execution deadline exceeded |
| Cancelled | Caller requested cancellation |
| BackendUnavailable | Database/service unreachable |

Contract tests should verify category, retryability, and source location when available. A solver timeout must remain distinct from unsatisfiable; backend unavailability must remain distinct from an empty query result.

## 22. Determinism and Reproducibility

A specification is expected to be deterministic if identical inputs, contexts, and versions yield identical results. Calls like now(), random(), UUID generation, or reading environment variables can break determinism.

For reproducible tests:

- Inject clocks and random sources.
- Fix timezones/locales.
- Fix schema and extension registry versions.
- Use dataset snapshots.
- Control concurrency or seeds.
- Record backend/dialect versions.
- Separate pure functions from side-effecting functions.

If the contract permits nondeterminism, test invariants instead of exact outputs. For example, solvers may return any valid solution; controllers may take multiple reconcile cycles; event consumers may process concurrently while maintaining per-key invariants.

## 23. Differential Testing with a Reference Evaluator

A reference evaluator should be simple, transparent, and favor correctness over performance. It executes the portable subset over test data structures:

~~~text
Test specification + fixture
            |
            +----> Reference evaluator -> Expected
            |
            +----> SQL backend --------> Actual A
            |
            +----> Java backend -------> Actual B
            |
            +----> Rule engine --------> Actual C
~~~

Compare each actual against expected. Comparing only SQL against Java misses bugs where both fail identically. Test the reference evaluator itself with golden examples and property tests so it never becomes a single point of silent error.

For backends supporting only part of the portable subset, run tests permitted by the capability matrix. Explicitly log skipped tests and reasons; never count unsupported features as passing.

## 24. Canonical Result Model

A harness can translate backend outputs into a canonical model:

~~~java
record CanonicalResult(
    ResultKind kind,
    List<CanonicalRow> rows,
    List<ContractError> errors,
    CompletionStatus completion
) {}
~~~

This model is illustrative. ResultKind can be ORDERED_SEQUENCE, UNORDERED_BAG, or SET; CompletionStatus can be COMPLETE, PARTIAL, TIMED_OUT, or CANCELLED.

Canonicalization must preserve:

- Duplicate counts if the contract uses bag semantics.
- Ordering if the query has an ordering contract.
- Decimal precision per rule.
- Timestamps at defined instants and precision.
- Null/missing distinctions.
- Error categories and completion statuses.

Never flatten everything into strings, as stringification destroys types, scales, timezones, and null/missing distinctions.

## 25. Property-Based Testing for Specifications

Property-based testing generates varied inputs within valid domains to check laws:

- Adding a row failing the predicate leaves filtered results unchanged.
- Raising an order total from below to above threshold moves the order from excluded to included.
- Adding an AND condition C cannot enlarge the result set under identical semantics.
- Adding an OR condition C cannot shrink the result set under identical semantics.
- Swapping operands of pure equality leaves results unchanged.
- When two backends support the contract, canonical outputs are equivalent.

Generators must produce well-typed data while actively hitting boundaries: nulls, empties, min/max values, decimal scales, timestamp edges, and duplicate rows. Shrinkers should reduce failing cases to pinpoint the smallest divergence example.

## 26. Metamorphic Testing Without Easy Expected Outputs

Metamorphic testing verifies relationships across executions:

~~~text
Q(data) = result
Q(data + unrelatedRow) = result
~~~

If unrelatedRow fails the predicate and affects no joins/aggregates, the result must stay unchanged.

Other examples:

- Adding an AND TRUE predicate leaves results unchanged.
- Re-associating parentheses per Boolean laws leaves results unchanged on two-valued domains.
- Running the same specification on identical snapshots and contexts yields identical results when contracted deterministic.
- Reconciling desired state twice consecutively produces zero extra mutations once converged.

Watch out for SQL NULLs, floating point, side effects, and bag semantics; never apply transformation laws whose preconditions are violated.

## 27. Testing Optimizers via Equivalence

Optimizers may rewrite specifications or physical plans. The contract must guarantee rewrites do not change observable outputs:

~~~text
Original expression
       |
       +----> Execute original -> Result A
       |
       +----> Optimize/rewrite -> Execute optimized -> Result B

Assert A equivalent to B
~~~

Equivalence covers:

- Row sets and multiplicity.
- Ordering if contracted.
- Null semantics.
- Error behavior if expressions can fail.
- Side effects if optimizers handle effectful expressions.
- Completion status and partial results.

In many DSLs, expressions must be pure so optimizers can reorder or eliminate them safely. Contracts should declare this explicitly and reject or isolate side-effecting extensions.

## 28. Testing SQL Queries on a Real Database

Mocking JDBC or asserting SQL strings cannot verify database semantics. Integration tests must run on target databases/dialects to test:

- NULLs and three-valued logic.
- Collation and case sensitivity.
- Decimal precision/scale.
- Timestamp precision and timezones.
- JOIN duplicates and DISTINCT.
- ORDER BY tie-breaking.
- Transaction isolation and snapshots.
- Parameter binding.
- Native functions/operators and dialect behavior.

If production supports multiple databases, run the conformance suite on every dialect. Testcontainers or equivalent environments reproduce production behavior closely; avoid using H2 in place of PostgreSQL/MySQL/SQL Server and assuming identical semantics.

## 29. Testing Java Streams and In-Memory Evaluators

Java backends must verify:

- Encounter order is preserved when required by contract.
- Parallel streams do not alter results.
- Predicates are pure and independent of invocation order.
- Null handling matches the contract.
- BigDecimal equality/ordering follows the right rules.
- Collection duplicates are preserved or removed per semantics.
- Streams are not reused after terminal operations.
- Exceptions map to the right error categories.

Parallel execution exposes race conditions if predicates or accumulators touch shared mutable state. A pure specification should produce results independent of parallel execution order.

## 30. Testing Logic Engines and Constraint Solvers

For logic engines:

- Test facts/rules and derived conclusions.
- Test negation, closed/open-world assumptions.
- Test recursion, duplicate proofs, and termination.
- Test result order only when contracted.
- Test fact updates/retractions and invalidation.

For constraint solvers:

- Verify every returned solution satisfies constraints.
- Verify UNSAT only when the solver proves zero solutions exist.
- Distinguish SAT, UNSAT, and UNKNOWN/TIMEOUT.
- Verify objective values and tie-breaking.
- Do not depend on solution order unless contracted.
- Test time budgets and cancellation.

A solver returning UNKNOWN after exhausting its budget does not violate an unsatisfiability contract; it simply marks an inconclusive state.

## 31. Testing Desired-State Controllers

Controllers have a different contract from query engines: they must drive observed state toward desired state while maintaining invariants.

Tests should verify:

- Valid desired states are accepted.
- Drift in observed state is detected.
- Reconciliation produces the right required actions.
- Repeated reconciliation after convergence emits no redundant mutations.
- Duplicate or coalesced events do not corrupt state.
- Resource dependencies execute in valid order.
- Mid-flight failures retry or continue reconciling.
- Stale generations/versions are never marked complete for newer desired state.
- Controllers never breach security boundaries.

Because runtimes are asynchronous, use fake clocks, fake APIs, and bounded eventual assertions instead of fixed sleeps. Tests must fail cleanly at deadlines and print the last observed state.

## 32. Testing Error Contracts and Cancellation

Beyond happy paths, verify:

- Syntax/type/constraint errors are caught prior to execution.
- Unsupported backend features are never silently skipped.
- Timeouts differ from empty results.
- Cancellation is never reported as success.
- Partial results are clearly flagged.
- Backend unavailability reports proper retryability.
- Unknown solver outcomes never turn into UNSAT.
- Connections, cursors, subscriptions, and transactions clean up on error.
- Retries create no duplicate side effects.

Specifically, timeout tests must confirm downstream resources were released or cancellation propagated; checking for an HTTP 504 response alone is insufficient.

## 33. Contract Versioning and Compatibility Suites

When semantics evolve, track which tests belong to which version:

- Language version.
- Schema version.
- Function/operator extension version.
- Backend capability version.
- Canonicalization policy version.

Persisted expressions from older versions must be tested against their corresponding contract. When changing null policies, numeric conversions, or ordering semantics, never update expected outputs silently without documenting breaking changes.

Compatibility suites should retain key fixtures across releases. When upgrading database engines or libraries, re-run the suite to catch semantic drift.

## 34. Organizing Test Data and Fixtures

Good fixtures are compact yet cover boundaries:

~~~yaml
dataset: orders-boundaries
schema:
  total: Money<VND>
  currency: VND
rows:
  - id: O-1
    status: PAID
    total: 500000.00
  - id: O-2
    status: PAID
    total: 500000.01
  - id: O-3
    status: PENDING
    total: 900000.00
  - id: O-4
    status: PAID
    total: null
~~~

Test:

~~~text
status = PAID AND total > money(500000, "VND")
~~~

Expected IDs: O-2, given a contract where null comparisons yield UNKNOWN and WHERE keeps only TRUE.

Name fixtures descriptively with versions and expected semantics. Avoid reusing one huge, obscure dataset for every test; small fixtures make failing cases easy to analyze and shrink.

## 35. Test Matrix by Backend and Semantics

A test matrix can be structured as:

| Contract Feature | SQL | Java | Logic | Solver | Controller |
|---|---|---|---|---|---|
| Equality | Conformance | Conformance | If supported | N/A | N/A |
| Boolean composition | Conformance | Conformance | Rule semantics | Constraint form | Policy |
| Null behavior | 3-valued | Contract adapter | World assumption | Domain-dependent | Field policy |
| Ordering | ORDER BY | Comparator | Search strategy | Solution order | Reconcile sequence |
| Numeric precision | DECIMAL | BigDecimal | Engine-specific | Domain type | Resource quantity |
| Error category | SQL mapping | Exception mapping | Rule failure | SAT/UNSAT/UNKNOWN | Retry/reconcile |
| Side effects | Transactions | Application | Action engine | Usually none | Mutations |

Do not apply identical assertions across every column. The matrix highlights portable features vs. places needing backend-specific contracts or rejection.

## 36. Running Multi-Layered Tests in CI

A pipeline can execute:

1. Static contract/schema validation.
2. Unit tests for reference evaluator and type rules.
3. Fast conformance suite per backend.
4. Differential/property tests with fixed seeds.
5. Database integration tests per dialect.
6. Controller/stream tests with fake clocks and schedulers.
7. Concurrency, retry, and cancellation tests.
8. Performance/regression tests within budgets.
9. Compatibility suite for stored expressions.

Randomized tests must log seeds and failing fixtures for reproduction. Slow or environment-heavy tests can run in dedicated stages, yet must not be skipped in release gates when protecting critical contracts.

## 37. Managing Flaky Tests

Flaky tests commonly arise from:

- Unspecified row ordering.
- Real clocks and default timezones.
- Thread scheduling.
- Event delivery timing.
- Unseeded retry/backoff jitter.
- Solver heuristics or solution ordering.
- Shared mutable state.

Never fix flaky tests by cranking up sleeps or blindly retrying until green. Determine whether nondeterminism is permitted by the contract, then lock clocks/seeds, use bounded eventual assertions, canonicalize properly, or fix the race condition.

If ordering is genuinely unspecified, compare sets/bags; if ordering is contracted, tests must catch violations rather than sorting outputs to mask them.

## 38. Testing Observability and Diagnostic Consistency

Backends need not produce identical prose messages, yet must supply contract-compliant diagnostics:

- Stable error code/category.
- Backend identifier and version.
- Specification/contract version.
- Source span if errors originate from a DSL.
- Retryability and completion status.
- Trace/correlation ID.
- Resource usage if budgets were exceeded.

Tests should confirm API mappings preserve categories. For instance, solver timeouts must reach clients as UNKNOWN/TIMEOUT rather than UNSAT; SQL timeouts must never become empty lists.

Never compare stack traces or internal message texts, which shift across libraries and locales.

## 39. End-to-End Example: One Specification Across Three Executors

Specification:

~~~text
orders where status = PAID
  and total > money(500000, "VND")
select id, total
~~~

The test dataset contains paid orders, unpaid orders, totals right at the threshold, above the threshold, and nulls.

Harness:

~~~text
                Specification + Dataset
                           |
            +--------------+--------------+
            |              |              |
            v              v              v
       SQL executor   Java evaluator  Rule engine
            |              |              |
            v              v              v
        Raw rows        Raw rows        Facts
            |              |              |
            +--------------+--------------+
                           |
                   Canonicalization
                           |
                           v
                  Contract assertions
                           |
                           v
                 PASS / semantic diff
~~~

Contract:

- Predicate retains only rows evaluating to TRUE.
- Null totals do not satisfy greater-than-threshold.
- Output is an unordered bag, preserving duplicates.
- Money uses defined decimal precision and currency must be VND.
- Backends lacking Money comparison support must fail compilation.

If SQL returns O-2 twice while Java returns it once, bag-semantics canonicalization detects the duplicate mismatch. If Java treats null as false where three-valued contracts demand UNKNOWN, null-specific tests catch it.

## 40. Common Design Mistakes

- Comparing two backends with no independent oracle.
- Failing to define a portable subset and capabilities.
- Comparing lists directly when the contract promises no ordering.
- Converting bags to sets and hiding duplicate mismatches.
- Ignoring SQL NULL vs. Java null semantics.
- Failing to fix decimal precision, timezones, locales, and clocks.
- Assuming database collation equals String.equals.
- Treating solver timeouts as unsatisfiable.
- Expecting controllers to converge in a single reconcile cycle.
- Neglecting side effects, retries, and idempotency.
- Asserting on error messages rather than error categories.
- Using mocked databases in place of production dialects without integration tests.
- Updating expected outputs when contracts change without versioning.
- Skipping unsupported tests while reporting full backend compliance.
- Masking flaky tests with sleeps or blind retries.

## 41. Multi-Backend Contract Testing Checklist

Before declaring a specification runnable across multiple executors, confirm:

1. Does the semantic contract define input domains, types, and operators?
2. Are null, missing, empty, and unknown semantics explicit?
3. Is result kind specified as set, bag, or ordered sequence?
4. Are numeric, string, date/time, and timezone rules unified?
5. Are the portable subset and backend capability matrix published?
6. Does every backend run the same conformance suite?
7. Is there an independent reference evaluator or oracle?
8. Do differential tests canonicalize accurately without masking differences?
9. Do property/metamorphic tests verify valid semantic laws?
10. Do SQL integration tests run on the target database/dialect?
11. Does the Java evaluator test parallelism, ordering, and null handling?
12. Does the logic engine test negation/world assumptions and recursion?
13. Does the solver distinguish SAT, UNSAT, and UNKNOWN/TIMEOUT?
14. Does the controller test eventual convergence, drift, and idempotency?
15. Do errors, cancellations, partial results, and retries honor the contract?
16. Do optimizer rewrites have equivalence tests?
17. Are contract/schema/backend versions recorded?
18. Does CI maintain compatibility suites, seeds, and reproducible fixtures?

Contract testing between specifications and diverse execution engines guarantees that declarative meaning stays intact when moving from SQL to Java, logic engines, solvers, or desired-state controllers. Accurate comparison begins with defining semantics for types, nulls, collections, ordering, arithmetic, time, errors, and consistency. Then use conformance suites, reference evaluators, differential/property tests, and real-backend integration tests. Non-portable differences must be published explicitly through capabilities and contract versions—never hidden via canonicalization or fallback behaviors that alter outcomes. With clear contracts and shared tests, engines can evolve independently while honoring the behavior specification authors expect.
