# Testing Internal DSLs

## 1. Why Test Internal DSLs?

An internal DSL (internal Domain-Specific Language) is a way of expressing a business domain using the syntax of an existing programming language. In Java, internal DSLs are commonly built from fluent APIs, method chaining, builders, lambdas, domain data types, and functions named close to business terminology.

Example:

~~~java
Policy policy = policy("Gold member discount")
    .when(customerTier().atLeast(GOLD))
    .and(orderTotal().atLeast(Money.of(2_000_000, VND)))
    .then(discountPercent(10));
~~~

The snippet looks like a policy statement, yet it remains a Java program. The compiler checks Java syntax and types; the DSL library defines the functions, types, and rules that establish business meaning. Consequently, testing an internal DSL must verify both layers:

- **How the DSL is written:** whether the API is clear, chains properly, rejects invalid structures, and leverages the host language's type system.
- **What the DSL means:** whether constructed expressions accurately represent domain rules and produce the right results when evaluated or executed.

A fluent API can compile cleanly and still construct the wrong model. A builder might allow skipping a mandatory step. An expression might evaluate incorrectly right at a threshold or handle null inconsistently. Checking only that a DSL snippet compiles lets many critical bugs slip through.

Testing internal DSLs ensures users can express intent accurately, the compiler catches errors within the host type system's reach, the DSL library preserves domain semantics, and integrated components deliver correct outcomes.

## 2. Which Layers Should Be Tested?

Do not lump every check into one large test. Divide tests according to DSL responsibilities and execution architecture.

| Testing Layer | What to Verify | Example |
|---|---|---|
| Domain data types | Values and operations have valid semantics | `Money` cannot be added to `Duration` |
| Expression components | DSL functions create the expected nodes or objects | `customerTier().atLeast(GOLD)` creates a membership-tier condition |
| Fluent API and builders | Calls chain in valid order and state | `when(...).and(...).then(...)` forms a complete policy |
| Semantic validation | Names, types, scopes, and validity rules | Nonexistent attribute is rejected |
| Evaluation or execution | Expressions return expected results | Order at exact threshold is accepted |
| Compile-time checks | Invalid usages are rejected by the compiler | Passing a string to an API expecting `Money` fails to compile |
| Integration | DSL connects properly with applications and services | Policy loads and applies inside the order-creation flow |
| Compatibility and docs | Public examples still compile and work | Code samples in documentation run cleanly |

Each layer answers a different question. Testing expression components does not replace behavioral testing; behavioral tests do not prove good API ergonomics; integration tests do not quickly pinpoint a bug in a single operator.

## 3. Designing DSLs for Testability

Testability begins with how the library is organized. A testable DSL cleanly separates **building a specification**, **validating a specification**, and **executing a specification**.

### 3.1 Separating Construction and Execution

If every DSL call immediately queries a database, sends HTTP requests, or mutates external state, tests become hard to isolate and overly environment-dependent.

A generally more convenient design lets the DSL produce an inspectable model or expression first:

~~~java
Policy policy = policy("Gold member discount")
    .when(customerTier().atLeast(GOLD))
    .and(orderTotal().atLeast(Money.of(2_000_000, VND)))
    .then(discountPercent(10));

EvaluationResult result = evaluator.evaluate(policy, context);
~~~

In this design:

- DSL functions construct the descriptive structure.
- A validator checks structure and constraints.
- An evaluator takes the specification and input data and returns a result.
- An adapter or application decides how to act on the result.

This allows testing structure without connecting to live systems, testing the evaluator with small datasets, and reserving integration tests for wiring.

Not every DSL needs a custom AST. A DSL can use an object model, specification pattern, predicate, or configuration structure. What matters is a clear boundary for validating meaning before causing side effects.

### 3.2 Prefer Domain Data Types

Data types eliminate certain misuse right at compile time. For example, if currency is represented as `Money`, the API avoids passing a unitless `double`:

~~~java
Money threshold = Money.of(2_000_000, VND);
Condition condition = orderTotal().atLeast(threshold);
~~~

This design is clearer than an API accepting everything as `Object` or `String`:

~~~java
Condition condition = compare("order.total", ">=", "2000000");
~~~

Strong typing does not eliminate every business error. A type-valid `Money` value can still use the wrong currency or wrong conversion timestamp. Such rules must still be verified separately.

### 3.3 Keep DSL Objects Immutable When Appropriate

If a policy or expression can be mutated after creation, another part of the program could accidentally alter test outcomes or runtime behavior.

For declarative models, consider:

- Using immutable objects once the builder finishes.
- Copying input collections instead of holding mutable references.
- Never letting getters return modifiable internal collections.
- Separating mutable builder configuration from the finalized model.

Tests should verify these properties if they form part of the API contract.

### 3.4 Inject Variable Dependencies

A DSL may depend on the system clock, customer services, data stores, or configuration. Supplying those dependencies through interfaces or a context lets tests control inputs.

For example, if a policy checks expiration deadlines:

~~~java
EvaluationContext context = EvaluationContext.builder()
    .clock(Clock.fixed(
        Instant.parse("2026-12-10T10:00:00Z"),
        ZoneOffset.UTC
    ))
    .build();
~~~

A fixed clock keeps tests from changing depending on the day they run. The same approach applies to exchange rates, membership data, or external services via fakes or stubs.

## 4. Testing Domain Data Types and Operators

Domain data types are the foundation of an internal DSL. Test value-creation rules, immutability, and the operations used by the DSL.

### 4.1 Testing Valid and Invalid Values

Example with `Money`:

~~~java
class MoneyTest {
    @Test
    void createsMoneyWithCurrency() {
        Money money = Money.of(1000, VND);

        assertEquals(VND, money.currency());
        assertEquals(new BigDecimal("1000"), money.amount());
    }

    @Test
    void rejectsNegativeAmountWhenDomainDisallowsIt() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Money.nonNegative(-1, VND)
        );
    }
}
~~~

This example assumes the domain provides `Money.nonNegative` for non-negative amounts. If the domain allows negative amounts in cases like adjustment entries, do not impose one blanket rule on all monetary values. Place invariants on the appropriate value type or business operation.

### 4.2 Testing Units and Rounding Rules

For monetary values, verify:

- Adding and subtracting values with the same currency.
- Behavior when currencies differ.
- Decimal precision.
- Rounding rules and scale.
- Comparisons right at thresholds.
- Very large or very small values within domain limits.

Do not use `double` for money merely because small examples look accurate. Numeric types and rounding rules must be clearly defined by the domain.

### 4.3 Testing Logical Operators

If the DSL provides `and`, `or`, `not`, `before`, `after`, or comparison operators, test truth tables and edge cases.

Example with `AND`:

| Condition A | Condition B | AND Result |
|---|---|---|
| true | true | true |
| true | false | false |
| false | true | false |
| false | false | false |

If the DSL includes an unknown state—such as a missing attribute—define the extended truth table and test it separately. Never silently treat `null` as `false` unless domain semantics explicitly specify so.

## 5. Testing Expression Components

Many internal DSLs build expressions from factory functions or methods. Tests should confirm each function creates the right expression kind, stores the right operands, and preserves data types.

Suppose the API has:

~~~java
Expression<Boolean> eligible =
    customerTier().atLeast(GOLD);
~~~

Checks can include:

- Does the expression have type `Boolean`?
- Does the referenced attribute carry the expected identifier?
- Is the `GOLD` value stored accurately?
- Is the operator `AT_LEAST` or `GREATER_THAN`?
- Is the expression immutable after creation?
- Can the expression be combined with valid logical operators?

If expression structure is an implementation detail, avoid coupling every test to internal classes. You can inspect via a visitor, debug renderer, or public behavior. Test AST/model internals directly only when that structure is an intentional contract or when diagnosing faults.

### 5.1 Testing Method Chaining

Method chaining can make an API feel natural, yet call order and return types matter greatly.

Example:

~~~java
Policy policy = policy("Shipping")
    .when(orderTotal().atLeast(Money.of(500_000, VND)))
    .and(destination().isWithin("HCMC"))
    .then(freeShipping());
~~~

Tests should verify:

- Both conditions are combined with `AND`.
- The action is attached to the right policy.
- The policy name is preserved or normalized per contract.
- Calling `and` multiple times does not drop conditions.
- Condition order does not alter results if semantics specify pure `AND`.

If ordering matters due to short-circuiting or precedence, test that behavior explicitly.

### 5.2 Testing Builders

Builders typically have states: no condition yet, condition added, action added, or built. Test state transitions:

- Building with missing required fields.
- Calling `then` before `when`.
- Calling `when` multiple times.
- Adding conditions after building.
- Calling `build` multiple times.
- Reusing a builder for two policies.
- Passing empty collections or `null`.

API rules must be decided explicitly. Some builders permit adding multiple conditions; others permit only a single block. Tests must reflect the published contract.

Example:

~~~java
@Test
void builderRejectsPolicyWithoutAction() {
    PolicyBuilder builder = policy("Missing action")
        .when(customerTier().atLeast(GOLD));

    assertThrows(
        IllegalStateException.class,
        builder::build
    );
}
~~~

If the API uses type-state to forbid missing-action states at compile time, this runtime test may not be needed; instead, include a negative compile test in the type-checking layer.

## 6. Testing DSL Semantics

Semantic testing verifies that a DSL expression reflects domain meaning and returns accurate results for concrete inputs.

Consider the policy:

~~~java
Policy goldDiscount = policy("Gold discount")
    .when(customerTier().atLeast(GOLD))
    .and(orderTotal().atLeast(Money.of(2_000_000, VND)))
    .then(discountPercent(10));
~~~

A behavioral test suite should cover passing, failing, and exact-boundary cases:

~~~java
class GoldDiscountPolicyTest {
    private final Evaluator evaluator = new Evaluator();

    @Test
    void appliesDiscountWhenBothConditionsAreSatisfied() {
        EvaluationContext context = context(
            GOLD,
            Money.of(2_500_000, VND)
        );

        EvaluationResult result =
            evaluator.evaluate(goldDiscount, context);

        assertTrue(result.isEligible());
        assertEquals(
            Money.of(250_000, VND),
            result.discount()
        );
    }

    @Test
    void rejectsOrderBelowMinimum() {
        EvaluationContext context = context(
            GOLD,
            Money.of(1_999_999, VND)
        );

        EvaluationResult result =
            evaluator.evaluate(goldDiscount, context);

        assertFalse(result.isEligible());
    }

    @Test
    void acceptsOrderAtExactMinimum() {
        EvaluationContext context = context(
            GOLD,
            Money.of(2_000_000, VND)
        );

        EvaluationResult result =
            evaluator.evaluate(goldDiscount, context);

        assertTrue(result.isEligible());
    }
}
~~~

The classes `Evaluator`, `EvaluationContext`, and `EvaluationResult` in this example are illustrative APIs. Real tests must use the actual interfaces and setup of the DSL.

### 6.1 Data-Driven Table Testing

For many input combinations, parameterized tests cut repetition:

~~~java
@ParameterizedTest
@CsvSource({
    "GOLD, 2500000, true",
    "GOLD, 2000000, true",
    "GOLD, 1999999, false",
    "SILVER, 2500000, false",
    "SILVER, 1500000, false"
})
void evaluatesEligibility(
    String tier,
    long total,
    boolean expected
) {
    EvaluationContext context =
        context(tier, Money.of(total, VND));

    EvaluationResult result =
        evaluator.evaluate(goldDiscount, context);

    assertEquals(expected, result.isEligible());
}
~~~

If number formatting or object setup is complex, use `@MethodSource` instead of `@CsvSource` to construct objects cleanly.

### 6.2 Testing Boundary Cases

Conditions frequently fail at boundaries:

- Exactly equal to the threshold.
- Just below or just above the threshold.
- Start dates and end dates.
- Empty or missing values.
- Empty collections.
- Maximum values for the data type.
- Decimals with many fractional digits.
- Strings with whitespace or case differences.

For time intervals, clarify whether endpoints are inclusive or exclusive. If a policy is active from 00:00 on the 1st until before 00:00 on the 1st of the following month, fix both timezone and clock in tests.

### 6.3 Testing Combination Rules

If a DSL supports combining multiple conditions, test each operator and nesting pattern:

~~~java
Condition condition =
    customerTier().atLeast(GOLD)
        .and(orderTotal().atLeast(minimum))
        .or(employeePurchase());
~~~

Tests must verify precedence and grouping. If the API does not define explicit operator precedence, require users to use parentheses or explicit grouping methods instead of relying on unpredictable call order.

### 6.4 Testing Short-Circuiting and Evaluation Counts

If conditions can fetch data or invoke functions, specify whether a `false` branch prevents evaluating the next branch. Tests can use a fake expression counting evaluation invocations to check:

- Does `AND` stop after a `false` condition?
- Does `OR` stop after a `true` condition?
- Is an expression evaluated multiple times unintentionally?
- Do any side effects trigger in unneeded branches?

If a DSL is designed to be purely declarative, keep condition expressions free of side effects. Evaluation order then carries lower risk, yet still must be defined.

## 7. Testing Errors and DSL Validation

A good DSL must reject invalid usage with helpful diagnostics. Tests should confirm both error detection and diagnostic content.

Common error categories:

- Missing required conditions or actions.
- Wrong data types.
- Referencing nonexistent attributes.
- Using an unsupported operator for a type.
- Combining Boolean expressions with non-Boolean values.
- Incompatible currency units.
- Duplicate or conflicting configuration.
- Accessing out-of-scope data.
- Calling a builder in an invalid state.

Example:

~~~java
@Test
void reportsMissingRequiredCondition() {
    DslValidationException error = assertThrows(
        DslValidationException.class,
        () -> policy("Incomplete").then(discountPercent(10)).build()
    );

    assertTrue(error.getMessage().contains("condition"));
}
~~~

In real tests, avoid asserting exact full message strings if wording may be edited later. Assert stable error codes, error types, source locations, and meaningful parameters. Example:

~~~java
assertEquals("DSL_REQUIRED_CONDITION", error.code());
assertEquals("policy.discount", error.path());
~~~

### 7.1 Distinguishing Construction, Validation, and Execution Errors

| Stage | Example | How to Test |
|---|---|---|
| API construction | Calling `build` without an action | Assert exception or compile-time rejection |
| Semantic validation | Nonexistent attribute | Assert diagnostic and path |
| Evaluation | Missing input data | Assert outcome or error per contract |
| Integration | Data service unavailable | Assert infrastructure error handling |

Do not let every failure collapse into a generic `IllegalArgumentException`. An error model with codes and context helps users fix specifications while letting the application handle operational faults separately.

## 8. Testing Compile-Time Guarantees

A major benefit of internal DSLs is leveraging the host language's type system. Certain misuses can be rejected before the program ever runs.

Typed API example:

~~~java
Condition<Money> orderTotal();
Condition<CustomerTier> customerTier();

Money threshold = Money.of(2_000_000, VND);
Condition<Boolean> eligible =
    orderTotal().isAtLeast(threshold);
~~~

If the API accepts only `Money`, passing a `String` or `Duration` will not compile. This guarantee should be preserved across API changes.

### 8.1 Positive Compile Tests

Positive compile tests verify that valid examples still compile. Key examples should live in a test source set or sample project built in CI.

Example:

~~~java
@Test
void documentedPolicyExampleCompiles() {
    Policy policy = policy("Shipping")
        .when(orderTotal().atLeast(Money.of(500_000, VND)))
        .then(freeShipping());

    assertNotNull(policy);
}
~~~

Compile tests catch method renames, generic type changes, or overload changes that break DSL consumers.

### 8.2 Negative Compile Tests

Negative compile tests verify that invalid code is rejected by the compiler. Example:

~~~java
// This code is expected NOT to compile:
Condition<Boolean> condition =
    orderTotal().isAtLeast("2000000");
~~~

This can be implemented via the Java Compiler API, a compile-testing library, or a sample project built expecting a failure. Tests must confirm compilation fails for the right reason; failing due to a missing dependency or unrelated syntax error does not prove the type contract.

Do not assert exact full compiler diagnostic text because messages can change across JDK versions. Verify that compilation fails and, if tooling allows, confirm the expected location or error kind.

### 8.3 Type-State APIs

Some DSLs use generic or staged types to represent builder states. For example, a policy can only be built after setting a condition and an action. Each method's return type limits the next valid operation.

Concept:

~~~java
PolicyStart start = policy("Discount");
PolicyWithCondition configured = start.when(eligible());
PolicyComplete complete = configured.then(discountPercent(10));
Policy policy = complete.build();
~~~

The types above are illustrative. If type-state is used, write compile tests for both valid and invalid sequences. In exchange, the API can become more complex and introduce more generic types; weigh whether early error detection justifies reduced readability.

## 9. Testing Host-Language Lambdas, Generics, and Overloads

Internal DSLs often rely on advanced features of the host language. These can introduce subtle bugs as the API evolves.

In Java, watch out for:

- Overloads causing a lambda to resolve to an unintended functional interface.
- Generic type information lost due to type erasure.
- Method references failing to match after signature edits.
- `null` making overloads ambiguous or selecting the wrong branch.
- Checked exceptions inside lambdas making the API awkward to use.
- Varargs and generic overloads behaving unexpectedly when collections are passed.

For instance, if two methods accept `Predicate` and `Function`, a concise lambda can cause ambiguity depending on its return type:

~~~java
builder.when(customer -> customer.isActive());
~~~

When an API has overloads, write compile tests covering expected lambda forms, method references, and argument types. Avoid adding overloads just to shorten syntax if doing so makes calls hard to resolve.

## 10. Integration Testing with the Application

Unit tests can prove an evaluator works against a mocked context, yet do not prove the DSL works inside the live application.

Integration tests should cover boundaries:

- DSL configurations load from storage.
- Builders or parsers produce the model expected by the application.
- Dependency injection wires the right evaluator and services.
- Real domain data maps accurately into `EvaluationContext`.
- DSL outputs translate into application decisions or actions.
- DSL errors are displayed or logged properly.

Example integration test for a policy:

~~~java
@SpringBootTest
class DiscountPolicyIntegrationTest {
    @Autowired
    DiscountService discountService;

    @Test
    void appliesConfiguredPolicyToEligibleOrder() {
        Order order = eligibleOrder();

        DiscountResult result =
            discountService.calculate(order);

        assertEquals(
            Money.of(250_000, VND),
            result.discount()
        );
    }
}
~~~

This Spring Boot example is illustrative. In real tests, control data, transactions, clocks, and external dependencies. Use real databases or services only when the test specifically aims to verify that integration.

### 10.1 Distinguishing Fakes, Stubs, and Mocks

- **Fake:** lightweight implementation with realistic behavior sufficient for tests, such as an in-memory repository.
- **Stub:** returns canned data to exercise a specific branch.
- **Mock:** records calls to assert specific interactions.

For expression-focused DSLs, favor checking outcomes over asserting internal method calls. Mocks are helpful when the contract requires a service to be invoked an exact number of times or skipped in a branch.

### 10.2 Testing External Service Failures

If a DSL has expressions that look up customer info or exchange rates, test:

- Timeouts.
- Missing records.
- Authentication errors.
- Transient service errors.
- Retries and retry limits.
- Behavior when results are indeterminate.

Never let tests depend on public networks or unstable external data. Use stubs/fakes in unit tests and reserve controlled integration tests for connection contracts.

## 11. Property-Based Testing and General Invariants

Concrete examples test known cases. Property-based testing generates many inputs to verify invariants that must hold across an entire value domain.

For example, adding monetary amounts in the same currency:

- The result preserves the currency.
- `amount(a + b)` equals `amount(a) + amount(b)` at the defined scale.
- `a + zero` equals `a`.

For comparison conditions:

- If `a` is greater than `b`, `a >= b` must hold.
- If `a` equals `b`, both `a >= b` and `a <= b` must hold.
- For valid values, negating `a < b` matches `a >= b` if semantics have no `unknown` state.

Pseudocode example with a property-based framework:

~~~java
@Property
void addingZeroPreservesMoney(
    @ForAll("validMoney") Money amount
) {
    assertEquals(
        amount,
        amount.plus(Money.zero(amount.currency()))
    );
}
~~~

Property-based tests must define valid generators. Never generate domain-forbidden values arbitrarily and conclude the implementation is broken.

### 11.1 Builder and Expression Invariants

Several general properties include:

- A successful `build()` always yields a policy with all required components.
- Mutating input collections after building does not alter an immutable policy.
- Identical policy and immutable context yield identical results.
- Serializing and deserializing preserves meaning if the DSL supports persistence.
- Logically equivalent condition chains produce equivalent results over the defined value domain.

These properties often catch bugs missed by a handful of hand-picked examples.

## 12. Regression Testing and API Compatibility

An internal DSL is an API used by other modules or applications. Renaming methods, changing generic types, or altering behavior can break consumer code.

Maintain:

- A suite of valid DSL examples compiled in CI.
- Negative compile tests for critical forbidden usages.
- Business-verified behavioral test cases.
- Binary compatibility checks if the library is distributed as an artifact.
- Migration tests whenever the API or semantics change.

If the DSL is published as a library, use an API compatibility checker suited to your build ecosystem. Changes to public methods or generic signatures should be evaluated against the library's versioning policy.

### 12.1 Golden Tests and Snapshots

If the DSL produces an AST, expression tree, or renderable representation, snapshot tests help detect structural shifts:

~~~text
AND
  CUSTOMER_TIER_AT_LEAST(GOLD)
  ORDER_TOTAL_AT_LEAST(Money(2000000, VND))
THEN
  DISCOUNT_PERCENT(10)
~~~

Golden tests work well when output formatting is stable and easy to review. However, do not turn internal snapshots into a public contract unless the team intends to commit to that structure. When a snapshot changes, understand why rather than blindly accepting updates.

## 13. Mutation Testing and Test Sensitivity

Mutation testing introduces small implementation changes—such as changing `>=` to `>`, dropping an `AND` condition, or flipping `true` to `false`—and checks whether the test suite detects them.

Examples:

- Replacing greater-than-or-equal with strictly greater-than.
- Dropping a membership-tier condition.
- Changing `AND` to `OR`.
- Computing a discount before applying a cap.
- Altering timezone or dropping an expiration check.

If tests still pass after a rule-breaking mutation, the suite lacks sensitivity. Mutation testing is especially valuable for evaluators and domain operators where a single-character bug alters policy outcomes.

You do not need to run mutation testing on every minor edit. Prioritize components containing critical business logic or dense boundary conditions.

## 14. Performance and Resource Testing

If the DSL evaluates large numbers of expressions or runs on low-latency paths, measure performance on representative workloads.

Metrics to measure:

- Time to construct an expression or policy.
- Time to validate/build.
- Time to evaluate a single context.
- Throughput under batch evaluation.
- Allocations and retained memory.
- Caching or compilation overhead if applicable.
- Behavior with deeply nested conditions.

Benchmarks should separate construction cost from execution cost. Never compare two DSLs where one caches compiled expressions while the other re-parses or re-builds on every run.

Whenever possible, use a proper benchmark harness instead of timing a single `System.currentTimeMillis` call inside a unit test. Unit tests should not flake simply because a CI machine is slow.

## 15. Security and Execution-Limit Testing

An internal DSL may run in the same process as the application. If the API allows arbitrary callbacks or broad object access, DSL authors might perform unintended operations.

Verify:

- The API exposes only necessary operations.
- Sensitive repositories, credentials, or services are not accidentally exposed.
- Expressions cannot mutate data when only evaluation is permitted.
- Callbacks cannot execute more times than specified by contract.
- Large collections or deeply nested expressions do not cause excessive resource consumption.
- Errors do not leak sensitive data.
- Permissions of policy authors are checked at appropriate boundaries.

If an internal DSL is written solely by trusted developers in reviewed source code, the threat model differs from an end-user-configured DSL. Clarify who can author and execute DSL code before selecting control levels.

## 16. Concurrency and Reusability Testing

An immutable policy can be evaluated concurrently across many requests. Yet if an evaluator or builder retains mutable state, outcomes can bleed across runs.

Check that:

- Evaluating the same policy concurrently with different contexts yields independent results.
- The evaluator is safe to share across threads (or documented otherwise).
- Builders are not accidentally used concurrently.
- Caches do not return results from a prior context.
- Contexts are not mutated by the evaluator if disallowed by contract.

Concurrency tests should use deterministic inputs and properly shut down executors. Avoid `Thread.sleep` to wait for race conditions; use latches, barriers, or proper synchronization primitives.

If the API does not guarantee thread safety, document that explicitly and test according to the contract. Never declare code thread-safe merely because a simple concurrent test happened to pass.

## 17. Testing Documentation and Usage Examples

Internal DSL documentation typically includes copyable code samples. These examples are part of the API experience and should be compiled and run in CI whenever possible.

Verify that:

- Imports and function names in documentation remain valid.
- Minimal examples compile cleanly.
- Illustrated outputs match the implementation.
- Error examples demonstrate clear diagnostics.
- Examples do not depend on random data or wall-clock time.
- Library versions in guides match the sample project.

Examples can be stored in a `samples` directory and compiled via build tasks. When documentation spans multiple files, avoid duplicating the same snippet across pages so they do not drift out of sync.

## 18. A Balanced Test Suite

Not every DSL needs every test category at the same intensity. A reference layout:

| Test Type | Scope | Goal |
|---|---|---|
| Unit test | Value objects, operators, builders | Fast verification of small rules |
| Semantic test | Expressions and evaluator | Confirm business meaning |
| Compile test | API and type-state | Preserve compiler guarantees |
| Integration test | Application, repositories, services | Verify integration boundaries |
| Property-based test | Invariants and operators | Broaden input coverage |
| Regression test | Verified examples | Preserve behavior across changes |
| Performance test | Representative workloads | Measure latency and resource usage |
| Security test | APIs, callbacks, and data | Verify permission and effect boundaries |
| Documentation test | Code samples | Keep guide examples working |

A practical strategy typically pairs numerous fast unit and semantic tests with targeted compile tests, controlled integration tests, and separate benchmarks. Avoid turning everything into end-to-end tests, which slow down execution and obscure root causes.

## 19. Process for Building Tests for a New DSL

You can implement testing in this sequence:

1. **Define the API contract:** document valid constructs, builder states, and data types.
2. **Write usage examples:** create small snippets showing how users are expected to write DSL code.
3. **Verify types:** confirm valid calls compile and invalid calls fail where possible.
4. **Verify structure:** confirm builders and factories construct the right model.
5. **Verify semantics:** test the evaluator against business-confirmed examples.
6. **Verify errors:** confirm errors carry clear codes, locations, and causes.
7. **Verify integration:** wire the DSL with contexts, services, and application workflows.
8. **Expand inputs:** use parameterized or property-based tests for boundary conditions.
9. **Guard against regressions:** retain critical examples across API or semantic changes.
10. **Automate in CI:** compile samples, run tests, and publish results for review.

Whenever a bug surfaces in production, add a reproducing test before or alongside the fix. That test becomes a regression case ensuring the bug stays fixed.

## 20. Common Mistakes

### Checking Only That the DSL Compiles

The compiler only verifies host-language syntax and types. It does not automatically verify whether domain rules are right.

**Fix:** add semantic tests and behavioral tests with representative data.

### Testing Only Internal Implementation

Tests overly coupled to internal classes and fields break during refactoring even when the public API works properly.

**Fix:** prefer testing observable behavior and public contracts; inspect internal structure only when that structure is the explicit target.

### Skipping Boundary Cases

A `>=` condition can be changed to `>` while tests using only above-threshold values continue to pass.

**Fix:** always test values just below, equal to, and just above thresholds.

### Mocking Everything

Deep mocking can leave tests verifying pre-scripted calls rather than actual outcomes.

**Fix:** use real objects for pure expressions, fakes for simple dependencies, and mocks when interaction itself is part of the contract.

### Tests Dependent on Wall-Clock Time or External Data

Tests can pass or fail intermittently due to timezones, current dates, or external services.

**Fix:** inject `Clock`, use fixed test data, and control services via stubs/fakes.

### Accepting New Snapshots Without Review

Changed golden files can mask semantic changes.

**Fix:** review the cause and confirm expected outcomes before updating snapshots.

### Neglecting Documentation Examples

API changes can quietly break compilation of older guide snippets.

**Fix:** include critical samples in the build and CI pipeline.

## 21. Deliverables After Testing an Internal DSL

A maintainable test suite should include:

| Deliverable | Contents |
|---|---|
| API contract | Valid call patterns, builder states, and data types |
| Unit test suite | Checks for value objects, factories, builders, and operators |
| Semantic test suite | Input examples and expected business outcomes |
| Compile tests | Valid and invalid compile-time examples |
| Error test suite | Error codes, locations, and handling |
| Integration tests | Application and dependency wiring |
| Regression cases | Previously confirmed bugs and policies |
| Documentation tests | Compilable and runnable code examples |
| Performance/security reports | Measurements or audits when required by the system |

Tests should clearly state which business rule they protect. When a rule changes, reviewers can tell which tests need updating and why.

## 22. Self-Check Questions

1. Why must internal DSL testing verify both API usage and expression semantics?
2. Distinguish builder testing, semantic testing, and integration testing.
3. Why should policy construction be separated from policy execution?
4. Which cases must be tested for `AND`, `OR`, and `NOT` operators?
5. Why are tests right at exact thresholds essential?
6. What do positive compile tests and negative compile tests verify?
7. When should you use a fake, a stub, or a mock?
8. Which DSL invariants can property-based testing verify?
9. Why are snapshot tests alone insufficient to prove semantic correctness?
10. Which risks must be tested when a DSL accepts lambdas or callbacks?
11. How can documentation examples be kept compatible with the API?
12. How should a test suite adapt when a DSL is evaluated concurrently across many requests?

When building an internal DSL, treat usage examples as part of the library's contract. Test them from compilation, model construction, and rule evaluation through application integration. Doing so keeps the DSL both ergonomic and faithful to business meaning across changes.
