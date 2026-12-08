# Placing Granular Business Rules at the Appropriate Verification Level

**Chapter:** Unit and Integration  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A system can contain hundreds of business rules: promotion eligibility conditions, order quantity limits, fee calculations, state transition permissions, transaction recording timing, and duplicate request handling. If only end-to-end flows are checked, many condition combinations may go unverified. If only individual functions are checked in isolation, the team may miss defects when components collaborate with databases, queues, or external services.

Therefore, each rule must be placed at the verification level that matches where the rule is decided and what dependencies it uses. Pure rules with deterministic inputs and outputs generally belong in unit tests. Rules that depend on data transactions, database constraints, or cross-component interactions require additional coverage through integration tests. The most critical flows may also require end-to-end tests to verify behavior across the full stack.

This lesson explains how to decompose business rules, select verification levels, design test data and evidence, and avoid both extremes: testing too much at slow levels and testing too little at integration boundaries.

After this lesson, learners will be able to:

- Distinguish pure business rules from rules that depend on infrastructure or system interactions.
- Select unit, integration, contract, or end-to-end tests according to the behavior that needs to be proven.
- Translate multi-condition rules into readable and maintainable test cases.
- Verify consistency, transactions, idempotency, and failure behavior at integration boundaries.
- Use test doubles for their intended purpose and recognize their limitations.
- Build a test suite that balances feedback speed, reliability, and risk coverage.

## 1. Start from the Business Rule, Not the Test Level Name

A business rule describes a condition, constraint, or decision that the product must obey to meet organizational and user goals. For example:

- A discount code applies only when the order meets the minimum subtotal and the code is still valid.
- A customer cannot order a quantity exceeding the allowed limit.
- An order transitions to paid status only after receiving a valid confirmation.
- A retried payment request must not create a new transaction if it represents the same operation.
- Only users with the appropriate role may cancel a confirmed order.

Before choosing a test level, write down clearly:

1. **Input conditions:** which facts influence the decision?
2. **Decision or behavior:** how must the system allow, reject, calculate, or transition state?
3. **Observable outcome:** which return value, state, record, or event proves the rule was applied?
4. **Dependencies:** does the decision require stored data, a clock, external services, transactions, or multiple collaborating components?
5. **Risk if wrong:** could a bug cause incorrect amounts, data loss, privilege escalation, overselling inventory, or SLA breaches?

The name of a test level does not determine the nature of the rule. A rule such as "do not sell out-of-stock items" may have a pure decision part, yet ensuring no overselling occurs when two concurrent requests arrive depends on synchronization and data transactions. Both aspects must be verified in the appropriate places.

## 2. Distinguishing Verification Levels

### 2.1. Unit Tests

A unit test verifies a small part of a program within an isolatable scope, typically a function, method, object, or small group of objects with a clear responsibility. The goal is to test specific behavior with deterministic inputs and expected outcomes.

Unit tests are generally well suited for:

- Calculation rules such as totals, taxes, discounts, and fees.
- Eligibility conditions, limits, classifications, and priorities.
- State transition rules describable in terms of inputs and current state.
- Boundary value handling, invalid inputs, and condition combinations.
- Domain invariants, such as non-negative monetary amounts or end dates not preceding start dates.

A good unit test typically runs fast, is independent of networks and databases, is repeatable, and fails only when the behavior under test is broken.

### 2.2. Integration Tests

An integration test verifies that multiple components work properly when connected together. Depending on scope, the components may include application code and a real database, repositories, transaction managers, queues, serializers, or dependent services in a test environment.

Integration tests are appropriate when you need to prove:

- Queries and data mappings work properly with the database.
- Constraints, indexes, foreign keys, and transactions protect data invariants.
- An operation updating multiple records commits or rolls back properly.
- Events are emitted or saved to an outbox in the same business transaction.
- Callbacks, retried requests, or duplicate messages are handled safely.
- Configuration, data transformations, and inter-component communication behave as designed.

Integration tests are typically slower and require more careful environment setup than unit tests. However, they provide evidence of real behavior at boundaries that isolated tests cannot prove.

### 2.3. Contract Tests and End-to-End Tests

**Contract tests** verify that communicating parties adhere to an agreed structure and exchange rules. They are useful when services are developed independently or an API has multiple consumers.

**End-to-end tests** verify a critical flow across multiple layers of the system, from the user entry point to the final outcome. For example: a buyer creates an order, applies a promotion, pays, and receives confirmation.

These two test types complement unit and integration tests. You should not use a handful of end-to-end tests to replace granular rule testing at lower levels, because diagnosing failures there is usually harder and more time-consuming.

### 2.4. Comparison by Required Evidence

| Question to Prove | Appropriate Level to Start | Primary Evidence |
|---|---|---|
| Is the pricing calculation rule correct for specific inputs? | Unit | Calculation results and boundary cases |
| Are promotion condition combinations handled properly? | Unit | Input case table and apply/reject decisions |
| Is data saved and read back properly? | Integration | Database records after the operation |
| Can two concurrent requests exceed inventory limits? | Integration with real database and transactions | Inventory state and outcomes of both requests |
| Do services send and receive messages complying with the contract? | Contract and integration | Payloads, status codes, and compatibility behavior |
| Can a customer complete the critical checkout flow? | End-to-end | End-to-end result from UI to final state |

## 3. Placing Pure Rules Where They Are Easy to Test

A pure business rule produces a decision or result from input data without directly accessing databases, networks, file systems, or global state. The same inputs yield the same outputs.

For example, a discount policy can take the item subtotal, customer tier, promo code details, and evaluation date, then return an applicability decision and discount amount. If the policy needs the current date, pass the evaluation date in as an input so tests do not depend on the real clock.

### 3.1. Separating Decisions from Infrastructure Operations

A testable design can divide responsibilities as follows:

- **Domain layer:** defines rules, eligibility conditions, and decisions.
- **Application layer:** orchestrates the flow, fetches required data, invokes rules, and requests saving results.
- **Infrastructure layer:** accesses databases, queues, system clocks, and external services.

For instance, a promotion policy should decide whether an order is eligible. A repository is responsible for retrieving code usage history. The application layer combines the data and invokes the policy. Unit tests verify the policy; integration tests verify the repository and ensure recording code usage does not exceed limits.

```mermaid
flowchart TD
    A[ Order Request ] --> B[ Application Layer Fetches Data ]
    B --> C[ Business Policy Decides ]
    C --> D{ Eligible? }
    D -- Yes --> E[ Calculate Price and Create Decision ]
    D -- No --> F[ Return Rejection Reason ]
    E --> G[ Application Layer Persists Result ]
    G --> H[ Repository / Database ]
    H --> I[ Integration Outcome Verified ]
```

The diagram shows one way to separate responsibilities. Actual architectures may vary, but the boundary between business decisions and infrastructure operations should be clear enough to test each part.

### 3.2. Unit Test Example for a Discount Policy

Suppose the rule includes these conditions:

- The code must be active within its validity date range.
- The order must meet the minimum value.
- The customer must belong to an eligible tier.
- Certain product categories are excluded.
- The discount amount must not exceed the maximum cap.

We can test the policy with concrete inputs. The snippet below illustrates the structure with Java and JUnit 5; actual types and APIs depend on the project.

```java
enum CustomerTier { GUEST, MEMBER }

record DiscountInput(
    long subtotal,
    CustomerTier tier,
    boolean containsExcludedCategory,
    LocalDate evaluationDate,
    LocalDate startsOn,
    LocalDate endsOn,
    long minimumSubtotal,
    long maximumDiscount
) {}

record DiscountDecision(boolean eligible, long discount, String reason) {}

final class DiscountPolicy {
    DiscountDecision evaluate(DiscountInput input) {
        if (input.evaluationDate().isBefore(input.startsOn())
                || input.evaluationDate().isAfter(input.endsOn())) {
            return new DiscountDecision(false, 0, "OUTSIDE_VALIDITY_PERIOD");
        }
        if (input.subtotal() < input.minimumSubtotal()) {
            return new DiscountDecision(false, 0, "BELOW_MINIMUM");
        }
        if (input.tier() == CustomerTier.GUEST) {
            return new DiscountDecision(false, 0, "TIER_NOT_ELIGIBLE");
        }
        if (input.containsExcludedCategory()) {
            return new DiscountDecision(false, 0, "EXCLUDED_CATEGORY");
        }

        long calculated = input.subtotal() * 10 / 100;
        long discount = Math.min(calculated, input.maximumDiscount());
        return new DiscountDecision(true, discount, "ELIGIBLE");
    }
}
```

A few test cases:

```java
class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsOrderBelowMinimum() {
        var input = new DiscountInput(
            90_000, CustomerTier.MEMBER, false,
            LocalDate.of(2026, 11, 16),
            LocalDate.of(2026, 11, 1), LocalDate.of(2026, 11, 30),
            100_000, 50_000
        );

        var decision = policy.evaluate(input);

        assertFalse(decision.eligible());
        assertEquals(0, decision.discount());
        assertEquals("BELOW_MINIMUM", decision.reason());
    }

    @Test
    void capsDiscountAtMaximumAmount() {
        var input = new DiscountInput(
            1_000_000, CustomerTier.MEMBER, false,
            LocalDate.of(2026, 11, 16),
            LocalDate.of(2026, 11, 1), LocalDate.of(2026, 11, 30),
            100_000, 60_000
        );

        var decision = policy.evaluate(input);

        assertTrue(decision.eligible());
        assertEquals(60_000, decision.discount());
    }
}
```

This example illustrates passing the evaluation date into the policy so tests do not depend on the date they run. The conditions in the code treat both the start date and end date as inclusive. The `long` monetary amounts represent the smallest currency unit; integer division in the example truncates downward. Production systems must standardize rounding rules, money types, and overflow protection. You should also test a maximum cap of 0, boundary amounts, and cases with excluded categories.

### 3.3. Using Parameterized Tests for Multiple Conditions

When a rule has many input combinations, parameterized tests help avoid code duplication and keep case tables readable.

| Case | Customer | Evaluation Date | Order Value | Expected Outcome |
|---|---|---|---:|---|
| Valid code and eligible | Member | Within validity period | Meets threshold | Apply |
| Before start date | Member | Before validity period | Meets threshold | Reject |
| Expired | Member | After validity period | Meets threshold | Reject |
| Below minimum value | Member | Within validity period | Below threshold | Reject |
| Ineligible customer tier | Guest | Within validity period | Meets threshold | Reject |
| Eligible but exceeds max discount | Member | Within validity period | High value | Cap at maximum limit |

Each case should have a name or identifier helping readers understand the rule being verified. For very large combinations, there is no need to enumerate every combination mechanically. Use equivalence partitioning, boundary values, decision tables, and risk analysis to select high-value cases.

### 3.4. Testing Invariants and Properties

Beyond concrete examples, you can verify properties that must always hold:

- Discount amount is non-negative.
- Discount amount does not exceed the maximum limit or order value per the rule.
- Total amount equals the sum of its components under the same rounding rule.
- A policy evaluated with the same inputs produces the same decision.
- Applying the same normalization multiple times does not change the result after the first application.

Property-based testing can generate many input datasets to uncover edge cases. It is useful when the input domain is large, provided the properties accurately reflect the rules. A flawed property produces passing tests that verify the wrong requirement.

## 4. When Does a Rule Need Integration Testing?

A rule may be described in a single sentence while its enforcement depends on multiple components. In such cases, unit tests for local logic are necessary but not sufficient.

### 4.1. Rules Depending on Persisted Data

For example: each customer may use a promotion code only once. A policy can decide whether a customer is eligible if given the usage count. However, the system must prove that:

- Usage history is queried accurately.
- Recording a usage is persisted durably.
- Two concurrent requests cannot both pass the check and both record usage.
- If saving the order fails, the code usage status is not wrongly recorded.

These behaviors require integration tests against the repository and a realistic database for the test environment.

### 4.2. Rules Depending on Transactions and Consistency

Suppose when creating an order, the system must save the order, line items, promotion usage, and an outbox record to publish an event. If a mandatory operation fails, the system must not leave partial data behind.

Unit tests can verify that the application layer invokes operations in the right order, but a mock repository does not prove that the database actually rolls back. Integration tests must verify:

- When all operations succeed, related data is fully committed.
- When an intermediate operation fails, changes within the same transaction are rolled back.
- The outbox record is saved in the same transaction as the business change.
- Reading data back after commit reflects the final state accurately.

### 4.3. Rules Depending on Concurrency

The rule "never sell more than available inventory" is especially prone to under-testing. A sequential unit test can prove that a single request is rejected when stock is 0. However, it does not prove that two concurrent requests cannot read the same stale stock count and both deduct inventory.

To verify this scenario, integration tests need a database and transaction mechanism close to production. Create a small stock quantity, send two concurrent order requests, and verify that the total accepted quantity does not exceed the initial stock. Checks should include:

- Only the permitted quantity is successfully ordered.
- Final inventory count is non-negative.
- No orphaned reservations or orders exist.
- Rejected requests receive an appropriate reason.

Do not assume a test using an in-memory simulated database proves locking, transaction isolation levels, or concurrency behavior of a production database. Use the same technology or a sufficiently similar environment to verify infrastructure-dependent properties.

### 4.4. Rules Depending on Time or External Services

If a rule involves expiration times, business calendars, time zones, or timeouts, control the time source. Unit tests can pass a simulated `Clock` or evaluation timestamp to verify logic. Integration tests can verify how timestamps are stored and queried, time zone conversions, and real configurations.

If a decision depends on an external service, unit tests should verify the logic with controlled input data. Contract or integration tests must verify the protocol, response mapping, errors, timeouts, and retry behavior. Avoid calling real external services in every unit test, as results become slow, costly, and flaky.

## 5. Designing Meaningful Integration Tests

Integration tests must verify a boundary where real failures can occur. Running multiple components together does not automatically make a test valuable; you need to know what would fail if integration were wrong.

### 5.1. Choosing Integration Boundaries

Common boundaries that need verification:

- Repository with database.
- Transaction manager with multiple write operations.
- Data serializers and deserializers.
- APIs with authentication and authorization.
- Application with queues or event systems.
- Internal services with vendor APIs.
- Schedulers with clocks, time zones, and business calendars.

Each test should have one clear goal. If a test spans too many components and behaviors, pinpointing the failing boundary when it fails becomes difficult.

### 5.2. Preparing Initial Data and State

Tests should prepare their own data or use controlled fixtures. Avoid depending on data created by previous tests or execution order. Use unique identifiers per test, initialize required records, and clean up afterward if the environment permits.

For databases, keep in mind:

- Use migrations and schemas compatible with the application.
- Prepare enough data to verify foreign keys, unique constraints, and indexes.
- Verify data via queries or read-back APIs, rather than relying only on in-memory return values.
- Avoid sharing a single database with unpredictable state across tests.
- Check rollback and cleanup when a test fails mid-execution.

### 5.3. Verifying Both Outcomes and Side Effects

An operation can return a correct result while leaving wrong side effects. For example, an API returns "order placed successfully" without creating an inventory record, or emits two payment events.

For critical business rules, verify:

- Return value or status code.
- State of related records after the operation.
- Number of events or messages created.
- Data remains unchanged when the operation fails.
- Read-back and reconciliation accuracy after commit.

### 5.4. Testing Rollback and Mid-Operation Failures

Do not test only the happy path. Deliberately cause an intermediate operation to fail to verify designed atomicity. For example, if inserting the order succeeds but inserting order line items fails, the transaction must roll back all data belonging to that transaction.

If an action calls an external service that cannot be rolled back, verify compensation mechanisms, intermediate states, or reconciliation workflows. Do not model a distributed process as if it had a single ACID transaction.

### 5.5. Integration Test Example for Inventory Limits

Suppose the repository uses a relational database and the ordering service updates inventory within a transaction. An integration test can:

1. Create a product with stock equal to 1.
2. Prepare two requests to order the same product, one unit each.
3. Launch both requests nearly simultaneously through the application layer.
4. Wait for both to finish and read back inventory, orders, and reservation records.
5. Verify that only one request is accepted, stock equals 0, and no excess reservation data remains.

The exact outcome of each individual request may depend on execution order, but the invariant must always hold: total accepted quantity never exceeds initial stock. This test must be designed to generate genuine concurrent contention, rather than calling two sequential operations and labeling it a concurrency test.

## 6. Using Test Doubles for Their Intended Purpose

A test double is an object replacing a dependency during testing. Common forms include:

- **Stub:** returns predefined data to steer a scenario.
- **Fake:** a simplified but working implementation, such as an in-memory repository.
- **Mock:** allows verifying expected interactions or calls.
- **Spy:** records interactions while retaining part of the real behavior.

Test doubles are useful for isolating logic and simulating hard-to-reproduce errors. However, they only prove the behavior of the code under test under simulated conditions.

### 6.1. When to Use a Mock or Stub?

Consider using them when:

- You need to simulate timeouts, network errors, or rare external service responses.
- You need to verify that the application layer requests an action or passes accurate data.
- You need to control time or input data.
- You want to isolate pure rules from infrastructure dependencies.

For instance, a unit test for an ordering service can stub the payment gateway to return success, decline, or timeout. The goal is to verify how the application service reacts to each outcome.

### 6.2. When Are Test Doubles Insufficient?

Mocking a repository can verify that the `save` method was called, but does not prove:

- The generated SQL is valid.
- Mapping between objects and table columns is correct.
- Unique constraints work.
- Transactions roll back on error.
- Transaction isolation levels prevent concurrent update anomalies.

These properties require testing with real components or a sufficiently similar implementation. A fake repository can be useful for unit tests, but should not be treated as evidence of production database behavior.

### 6.3. Avoiding Over-Testing Interactions

If unit tests verify every internal call, tests may break when the team refactors code even though business behavior has not changed. Prioritize verifying meaningful outcomes and interactions at critical boundaries. Only verify call counts or ordering when they are part of a contract or business requirement.

## 7. Translating Rules into a Test Case Suite

A granular rule often requires multiple cases to cover its conditions. You can follow this process:

1. Write the rule in condition-and-outcome form.
2. Identify inputs, states, and dependencies affecting the decision.
3. Partition input domains into equivalence classes.
4. Select boundary values and important condition combinations.
5. Identify the appropriate verification level for each part of the behavior.
6. Write observable expected results.
7. Link tests to requirements or risks.
8. Add failure, contention, and recovery scenarios at the integration level if needed.

### 7.1. Decision Table Example for Promotions

Suppose a code applies only to members, within the validity period, for orders meeting the threshold, and containing no excluded products.

| Member | Within Period | Meets Threshold | Has Excluded Product | Outcome |
|---|---|---|---|---|
| Yes | Yes | Yes | No | Apply |
| No | Yes | Yes | No | Reject |
| Yes | No | Yes | No | Reject |
| Yes | Yes | No | No | Reject |
| Yes | Yes | Yes | Yes | Reject or calculate only eligible items per defined rule |

The last case requires business clarification: does a single excluded product reject the entire code, or only exclude that product from the discountable amount? Do not guess and write tests based on unapproved assumptions.

Pure decision combinations can be tested with unit tests. If the "member" or "code already used" condition is fetched from a database, integration tests are needed to verify accurate data retrieval and recording.

### 7.2. Covering Boundary Values

For a minimum threshold of 100,000 VND, high-value cases are:

- 99,999 VND: below threshold.
- 100,000 VND: at threshold.
- 100,001 VND: above threshold.

For validity periods, clarify whether the start and end dates are inclusive, which time zone is used, and whether expiration is evaluated by date or timestamp. Unit tests can verify comparison logic against an injected timestamp; integration tests can verify how time is stored and converted.

### 7.3. Covering State Transitions

For order state transition rules, verify:

- Valid transitions.
- Forbidden transitions.
- Duplicate transitions.
- Out-of-order events.
- Two competing events.
- Failures occurring between updating state and emitting an event.

State transition decision logic can be unit tested. Persisting state, handling duplicate events, and maintaining consistency between data and messages require integration tests.

## 8. Balancing the Test Suite by Risk

An effective test suite usually has many unit tests, an appropriate number of integration tests, and a small set of end-to-end tests for critical flows. This is a common guideline, not a rigid ratio for every project.

```mermaid
flowchart TB
    A[ Critical Business Flow ] --> B[ End-to-End Tests: a few representative journeys ]
    A --> C[ Component Boundaries: integration and contract tests ]
    A --> D[ Granular Rules: many fast unit tests ]
    D --> E[ Pure decisions and calculations ]
    C --> F[ Databases, transactions, messages, APIs ]
    B --> G[ End-to-end behavior verification ]
```

When selecting scope, consider:

- Severity if the rule is wrong.
- Likelihood of occurrence and scope of affected users.
- Complexity of conditions and number of combinations.
- Dependence on data, transactions, or external services.
- Ability to detect defects at lower levels.
- Cost and feedback time of each level.

Pricing rules have many boundary values and therefore many unit tests. Rules preventing overselling require additional concurrency integration tests. The complete checkout flow needs a few end-to-end tests to verify components connect properly. Verification effort should reflect risk rather than just lines of code.

## 9. End-to-End Example: Ordering, Promotions, and Payment

Suppose an online store has these rules:

1. The customer must be authorized to order the product.
2. Order quantity must not exceed sellable inventory.
3. Discount codes must be valid and within usage limits.
4. Total amount is calculated from product prices, taxes, fees, and discounts in the specified order.
5. An order is marked paid only after valid confirmation.
6. Retrying a payment request must not create duplicate transactions.

Testing activities can be divided as follows:

| Rule | Unit Test | Integration / Contract Test | End-to-End Test |
|---|---|---|---|
| Eligibility and discount codes | Test all conditions, validity dates, and boundary values | Test fetching usage history and recording usage limits | One purchase journey applying a code |
| Total calculation | Test calculation order, rounding, taxes, and fees | Test reading pricing data and configuration properly | Verify final displayed and persisted total |
| Inventory limit | Test decision with known quantities | Test concurrent updates, transactions, and data constraints | One representative checkout flow |
| Payment state transitions | Test valid and forbidden transitions | Test callbacks, state persistence, and duplicate handling | Verify order displays appropriate final status |
| Payment gateway contract | Test response mapping logic with fixed inputs | Test schema, signatures, error codes, and timeouts per contract | Use one critical sandbox flow if needed |

### 9.1. Distinguishing Expected Results by Level

For the inventory rule, unit tests can verify that the decision function rejects quantities larger than sellable stock. Integration tests must verify that two concurrent requests are not both accepted beyond stock limits. End-to-end tests only need to verify one representative checkout journey through the UI and final state.

With only end-to-end tests, concurrency defects may be hard to reproduce and diagnose. With only unit tests, the team lacks evidence of locking or transaction behavior. Combining levels lets each test answer a specific question.

### 9.2. Tracking Links Between Rules and Evidence

For each critical rule, record the requirement or risk ID, related unit tests, related integration tests, and execution reports. When a rule changes, the team can identify which tests need updating. When a test fails, investigators understand which business behavior is affected.

You do not need to maintain manual traceability tables if test management tools or source code already provide reliable links. What matters is that links are discoverable, current, and maintained as changes occur.

## 10. Organizing Data, Environments, and Stability

Even the right test level can produce misleading results if data or environments are not controlled.

### 10.1. Meaningful Test Data

Prepare data representing key conditions: eligible and ineligible customers, in-stock and out-of-stock products, active and expired codes, successful and failed transactions. Avoid using a single dataset representing only the happy path.

For sensitive data, use synthetic or sanitized data in accordance with policy. Do not expose secrets or real personal data in logs and reports without authorization.

### 10.2. Controlling Clocks and Time Zones

Expiration rules, business days, and cutoff times require controllable time sources. Unit tests should pass simulated timestamps or `Clock` instances. Integration tests should verify how timestamps, time zones, and time-range queries behave in the real technology stack.

### 10.3. Making Tests Independent and Repeatable

- Each test creates its own required data or uses explicitly managed fixtures.
- Do not rely on test execution order.
- Clean up state after each test, even on failure.
- Use unique identifiers to avoid collisions across parallel tests.
- Log context and correlation IDs to diagnose failures.
- Monitor flaky tests and distinguish environment issues from product defects.

### 10.4. Choosing Appropriate Integration Environments

Tests for SQL, locking, transactions, and isolation levels should use a database engine matching production or having sufficiently similar behavior. Message broker tests must verify key broker semantics such as delivery, ordering, or acknowledgements if part of the contract. A simple mock cannot prove these characteristics.

## 11. Evaluating Test Suite Quality

Do not merely count tests. A large suite can still miss critical rules or assert fragile implementation details.

Consider:

- **Rule coverage:** does every critical rule have appropriate tests and evidence?
- **Condition coverage:** are branches, boundary values, and rejection cases covered?
- **Reliability:** are tests stable and repeatable?
- **Diagnosability:** when failing, do messages identify the failing condition or boundary?
- **Feedback speed:** do tests run fast enough when needed?
- **Representativeness:** do environments and data reflect critical dependencies?
- **Maintainability:** do tests describe business behavior or depend too tightly on internal structure?

Code coverage can help spot unexecuted code, but it does not prove that rules have been verified. A branch can execute without meaningful assertions. Inspect the actual checks and expected outcomes alongside coverage metrics.

## 12. Common Mistakes

### 12.1. Putting Every Rule into Unit Tests

Unit tests do not prove database constraints, real transactions, or concurrency behavior if those parts are replaced with mocks. Add integration tests for infrastructure-dependent properties.

### 12.2. Putting Every Rule into End-to-End Tests

End-to-end tests are slow, sensitive to environments, and hard to diagnose. Verify granular rules in unit tests and at integration boundaries; reserve end-to-end tests for critical journeys.

### 12.3. Verifying Mock Calls Instead of Behavior

The fact that a method was called does not prove the business outcome is right. Prioritize verifying decisions, states, and critical side effects. Verify interactions only when they belong to a contract that must be protected.

### 12.4. Using Fake Databases to Conclude About Real Databases

In-memory fakes or substitutes may not accurately emulate data types, constraints, transactions, or concurrency. Use sufficiently similar technology for tests meant to prove those properties.

### 12.5. Testing Only the Happy Path

Business rules often show up most clearly in rejections, boundaries, and error cases. Verify those branches, especially when mistakes can impact money, data, or access permissions.

### 12.6. Mixing Too Many Behaviors in One Test

Tests checking multiple unrelated rules are hard to diagnose. Split goals so each failing test gives clear information. You can use a few broader tests to verify coordination, but do not make them the sole evidence.

### 12.7. Failing to Control Data Sources and Time

Tests depending on the current date, time zones, stale data, or execution order fail unpredictably. Inject time, prepare fresh data, and isolate state.

## 13. Checklist for Selecting Verification Levels

Before deciding where a rule will be verified, review:

- [ ] The rule and expected outcome are clearly described.
- [ ] Inputs, states, and boundary conditions are identified.
- [ ] Pure decision logic can be tested independently.
- [ ] Data, transaction, and external service dependencies are identified.
- [ ] Unit tests cover key conditions, branches, and invariants.
- [ ] Integration tests verify boundaries with genuine risk.
- [ ] Concurrency, rollback, and duplicate-handling properties are tested when needed.
- [ ] Contract tests verify communication between independent parties.
- [ ] End-to-end tests focus on a few critical journeys.
- [ ] Test doubles are not used as evidence for untested infrastructure behavior.
- [ ] Data, time, environments, and state are controlled.
- [ ] Test results can be traced to rules, risks, and versions.

## 14. Conclusion

Placing business rules at the right verification level starts with understanding the rule, its inputs, outcomes, and required dependencies. Pure decisions, calculations, conditions, and state transitions can be verified quickly with unit tests. Rules involving persisted data, transactions, concurrency, messaging, and external services require integration or contract tests to verify behavior at real boundaries. A few critical journeys need end-to-end tests to prove components collaborate properly.

No single level is sufficient to prove every aspect of a business rule. Let each test answer a specific question, use test doubles deliberately, verify invariants where they are enforced, and link results to requirements or risks. This separation delivers fast feedback while maintaining reliable evidence of system behavior.
