# Component Testing (Unit/Component Testing) and Unit Boundaries

## 1. Why Define Unit Boundaries Properly?

An e-commerce application has an order total calculation feature. When a customer adds products, the system fetches prices, applies vouchers, computes tax and shipping, and displays the total. A developer writes a test for the discount calculation function, but the test boots the whole application, calls the API, connects to the database, and sends requests to an external voucher service. When the voucher service is slow, the test becomes slow and flaky. When the test fails, the team struggles to tell whether the bug is in the discount formula, API, data, or network.

Another team member extracts the discount calculation into a unit with clear inputs and outputs and tests it independently. Boundary cases, valid vouchers, and invalid vouchers run quickly and stably. Afterward, the team adds tests for the entire pricing component to verify how discount, tax, and fee rules interact with each other.

These two test layers answer two different questions:

- **Unit testing:** does a small, independently testable unit perform its assigned behavior correctly under defined conditions?
- **Component testing:** does a component with a clear boundary, consisting of internal parts working together, satisfy the component's contract and behavior?

A unit boundary is not necessarily a single method, class, or file. It is determined by **the behavior to test, degree of independence, code responsibility, and architectural boundaries**. Without clear boundaries, teams may write tests that are too broad, overly coupled to implementation, or miss important interactions.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build foundations on error, defect, failure, verification, validation, test levels, and test types; design test cases; prepare data/environments; choose manual or automated testing; log defects; and evaluate coverage by risk. This lesson belongs to the **Levels and Scope** chapter, focusing on unit/component testing and choosing appropriate boundaries for fast, clear, and reliable evidence.

After this lesson, you can:

- Explain the objectives and scope of unit testing and component testing.
- Identify a test unit based on behavior, contracts, and dependency boundaries.
- Distinguish unit tests from integration tests rather than relying solely on names or component counts.
- Use stubs, fakes, mocks, and spies for their intended purpose; avoid over-mocking.
- Design tests using equivalence partitioning, boundary values, decision tables, and state transitions.
- Write readable, independent, repeatable tests with behavior-focused assertions.
- Evaluate coverage, test brittleness, and limitations of unit/component tests.
- Combine unit and component tests in a risk-based testing strategy.

## 2. What Is Unit Testing?

**Unit testing** checks a small software unit within a defined scope, typically focusing on one behavior or responsibility. A unit can be:

- A calculation function or a business rule.
- A class or module with a clear responsibility.
- A data transformer (mapper/parser).
- A condition checker or state transition handler.
- An algorithm, validator, or standalone processor.

There is no fixed unit size across all languages and architectures. A single function may hold too many responsibilities and not be a good unit; conversely, a behavior requiring a few internal classes to coordinate can still be tested as a unit if the boundary is sensibly defined.

### 2.1. Objectives of Unit Tests

Unit tests are useful for:

1. Detecting logic defects close to where they originate, enabling fast isolation.
2. Checking boundary values and conditional branches at low cost.
3. Clarifying input/output contracts and business invariants.
4. Protecting behavior during refactoring or implementation changes.
5. Providing fast feedback during development and in CI.
6. Creating executable examples of how a unit is used.

For example, if the shipping fee function accepts the goods total and free-shipping threshold, unit tests can verify amounts just below, right at, and just above the threshold without creating a real order.

### 2.2. Commonly Desired Characteristics

| Characteristic | Meaning | Example |
| --- | --- | --- |
| **Focused** | Tests one behavior or a related group of behaviors | Only tests the free-shipping rule |
| **Fast** | Can run frequently in the development feedback loop | Does not boot external services |
| **Repeatable** | Same inputs, state, and environment yield consistent results | Clock and data are controlled |
| **Independent** | Does not depend on execution order or another test's data | Each test creates its own required data |
| **Clear oracle** | Expected result comes from a confirmed contract or rule | Expected total and fee are derived from policy |
| **Easy to diagnose** | On failure, message points to the wrong behavior | Assertion clearly states expected vs. actual fee |

These are design goals, not a definition requiring every unit test to have a single assertion or run in a few milliseconds. What matters is that the test's scope and cost fit its purpose.

## 3. What Is Component Testing?

**Component testing** evaluates a software component within a defined boundary, focusing on its behavior, interfaces, and the coordination of its internal parts. A component can be:

- A pricing service comprising rules, validators, calculators, and mappers.
- An inventory management module containing reservation logic and state updates.
- A service with an API, business logic, and repository configured for testing.
- A file-processing library consisting of parser, validator, and formatter.
- A UI component with its own state and interaction behaviors.

In component testing, teams typically test the component as a unit with an observable contract. Internal parts can run together for real; dependencies outside the boundary can be replaced with test doubles or provided by a controlled test environment.

### 3.1. Component Boundary Example

Suppose the **Order Pricing** component has this structure:

~~~text
Order Pricing Component
  ├── Request Validator
  ├── Membership Rule
  ├── Discount Calculator
  ├── Tax Calculator
  ├── Shipping Rule
  └── Price Response Mapper

External dependencies
  ├── Customer Profile API
  ├── Promotion Service
  └── Persistent Storage
~~~

Unit tests can test Discount Calculator or Shipping Rule individually. Component tests can run Request Validator, Membership Rule, Discount Calculator, Tax Calculator, Shipping Rule, and Price Response Mapper together, then verify the pricing response. Customer Profile API or Promotion Service can be replaced with stubs/fakes, or use an appropriate sandbox if the goal is to verify integration contracts.

The exact boundary depends on architecture. If Promotion Service is considered part of the pricing component in a modular monolith, the team may include it inside the boundary. If it is an external service owned by another team, a separate contract/integration test may be needed.

### 3.2. Component Testing Has No Absolute Size Definition

Some teams use "component test" for module/service testing larger than a unit; some frameworks or docs use the term in a way close to unit testing. Therefore, a project must explicitly state:

- Which component is being tested?
- Which modules make up the boundary?
- Which dependencies run for real, and which are replaced?
- Which interface/contract is observed?
- What lies outside the scope?

**A test's name is not enough to determine its level.** A test named `unit` that starts a database and makes real network calls may exhibit characteristics of an integration test. A test named `component` that only calls one pure function may actually be a unit test.

## 4. Comparing Unit Testing and Component Testing

| Criterion | Unit Testing | Component Testing |
| --- | --- | --- |
| **Target** | Small unit by behavior/responsibility | Component made of one or more coordinating units |
| **Objective** | Check local logic and small contracts | Check component behavior/contract |
| **Scope** | Narrow, focused | Broader, including internal interactions |
| **Dependencies** | Usually replaces or controls collaborators outside the unit | Allows many internal parts to run for real; controls external dependencies |
| **Speed** | Usually faster | May be slower due to setup and multiple parts running together |
| **Typical defects found** | Wrong conditions, wrong calculations, wrong data handling, wrong state transitions | Misaligned internal coordination, mapping, config, contracts, and intra-component flows |
| **Evidence** | Unit output for specific input/state | Component response, state, and side effects |
| **Limitations** | Does not prove integration between components or real systems | Does not prove the whole system or all production dependencies |

### 4.1. Relationship with Integration Testing

The terms unit, component, integration, and system testing describe test scope/targets, though categorization can vary by organization. A practical distinction:

- **Unit test:** verifies logic inside a small unit.
- **Component test:** verifies a component's behavior with its necessary internal parts.
- **Integration test:** verifies communication and interaction between components or with dependencies.
- **System test:** verifies the integrated system as a complete product against requirements.
- **Acceptance test:** provides evidence for acceptance criteria and user/business objectives.

Component and integration boundaries can overlap. For instance, if the pricing component calls a real running promotion service over HTTP, the test may simultaneously check the component and an integration boundary. Describe the exact objective and configuration rather than debating labels alone.

## 5. Defining Unit Boundaries Before Writing Tests

A good boundary reflects a meaningful responsibility and enables clear verification. You can use these questions:

1. **What behavior needs testing?** Describe it using a verb and observable outcome.
2. **What are the inputs and outputs?** Can the contract be specified without knowing the implementation?
3. **What state affects the outcome?** Is a database, clock, cache, or state machine needed?
4. **Which dependencies are inside the unit?** Which parts belong to the component and which are external collaborators?
5. **Can conditions be controlled?** Are data, time, randomness, network, and execution order isolated?
6. **If the test fails, is the cause scope narrow enough to investigate?**
7. **Is the test checking behavior or volatile implementation details?**

### 5.1. Examples of Good vs. Poor Boundaries

| Objective | Poor Boundary | Better Boundary |
| --- | --- | --- |
| Calculate shipping fee | Boot entire app, log in, create cart, call API, and query DB just to check one condition | Unit test fee function with clear inputs; component test pricing when checking rule interactions |
| Check order view permission | Mock everything and only assert `hasAccess()` returns true | Unit test policy; component/integration test API to verify user context and resource access |
| Check payment retry | Test a function that builds a log string | Component test payment handler with transaction/idempotency store; integration test with queue/DB when needed |
| Check UI | Only assert a text-formatting helper | Component test UI checking state, events, and rendering; E2E for critical journeys |

### 5.2. Units Should Be Defined by Behavior, Not Line Count

There is no need to write tests for every getter/setter or every method just to boost numbers. One test can exercise multiple internal branches if they all serve a meaningful behavior. Conversely, one large method may need many test cases because it contains multiple rules and input partitions.

The goal is tests that express the **observable contract**. If the implementation is refactored without changing behavior, good tests keep passing without requiring mass rewrites.

## 6. Isolating Dependencies and Test Doubles

Unit/component tests often need to control dependencies such as databases, networks, clocks, random number generators, message brokers, or third-party services. A **test double** is a replacement object used in tests to control a dependency's behavior.

### 6.1. Common Types of Test Doubles

| Type | Purpose | Example |
| --- | --- | --- |
| **Dummy** | Value passed in but never used | An empty context to satisfy an interface in a test that does not call it |
| **Stub** | Returns predefined results to steer scenarios | Promotion API always returns a valid voucher |
| **Fake** | Simplified implementation that actually works within a small scope | In-memory repository supporting saving and querying data |
| **Mock** | Sets interaction expectations and verifies calls | Verify payment gateway was called exactly once with the calculated amount |
| **Spy** | Records calls/arguments for later inspection | Record emitted events and payload contents |

Terminology may vary slightly across frameworks. What matters is knowing what the test double replaces and what evidence it provides.

### 6.2. Stub and Fake Examples

A shipping fee unit needs to know the membership tier and voucher. In a unit test, data can be passed directly or a stub can be used for collaborators:

~~~python
class StubMembership:
    def get_tier(self, customer_id):
        return "Gold"

class StubPromotion:
    def get_discount(self, cart_id):
        return 10_000
~~~

These two stubs always return predefined outcomes. They are useful for testing logic when the tier is Gold and discount is 10,000 VND, but they do **not** prove the real membership API or real voucher service returns accurate data.

A fake repository can hold data in memory:

~~~python
class FakeOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.id] = order

    def get(self, order_id):
        return self.orders.get(order_id)
~~~

Fakes help test component logic without a real database. However, they may not simulate transactions, isolation levels, unique constraints, or connection errors of a real DB. When those are risks, integration tests with an appropriate DB are required.

### 6.3. When to Use Mocks?

Mocks fit when interaction with a collaborator is part of the contract to verify, for example:

- Payment gateway is called only once per transaction.
- No notification is sent when an order is unconfirmed.
- The right idempotency key is sent to an external service.

Do not mock every internal call and assert method call order. Tests can pass when the implementation calls the right method sequence yet produces wrong business results, or fail during internal refactoring even when external behavior is unchanged.

**Prefer checking outputs and meaningful side effects.** Only verify interactions when call counts, ordering, or arguments are part of an important contract.

### 6.4. Over-Mocking and Its Risks

Excessive mocking can:

- Create tests tightly coupled to class/method structure.
- Hide mapping, serialization, transaction, or contract defects.
- Make tests mirror implementation rather than behavior.
- Cause mocks to return outcomes impossible in the real system.
- Create a false sense of security because all collaborators "work properly" per test-authored scripts.

Use test doubles at boundaries that need isolation, and keep enough internal parts together to test the real behavior of the unit/component.

## 7. Behavior-Driven Unit Test Design

A test case typically has three parts:

- **Arrange:** prepare objects, state, data, and dependencies.
- **Act:** execute the action under test.
- **Assert:** verify outcomes and important side effects.

This pattern is commonly called **AAA**. Some teams use Given–When–Then to express the same structure at the behavioral level.

### 7.1. Example: Free-Shipping Rule

Suppose an illustrative requirement:

- Standard customers get free shipping when the post-discount total is 500,000 VND or higher.
- Gold customers get free shipping when the post-discount total is 400,000 VND or higher.
- Below the threshold, the shipping fee is 30,000 VND.
- Post-discount total cannot be negative; input money values must be non-negative VND integers.

This is an example rule, not a universal store policy. Test oracles must come from approved requirements.

~~~python
def shipping_fee(tier: str, net_amount_vnd: int) -> int:
    if isinstance(net_amount_vnd, bool) or not isinstance(net_amount_vnd, int):
        raise TypeError("net_amount_vnd must be an integer")
    if net_amount_vnd < 0:
        raise ValueError("net_amount_vnd must not be negative")

    thresholds = {
        "Standard": 500_000,
        "Gold": 400_000,
    }
    if tier not in thresholds:
        raise ValueError("unsupported membership tier")

    return 0 if net_amount_vnd >= thresholds[tier] else 30_000
~~~

Data-driven unit tests:

~~~python
import pytest

@pytest.mark.parametrize(
    "tier,net,expected",
    [
        ("Standard", 499_999, 30_000),
        ("Standard", 500_000, 0),
        ("Standard", 500_001, 0),
        ("Gold", 399_999, 30_000),
        ("Gold", 400_000, 0),
        ("Gold", 400_001, 0),
    ],
)
def test_shipping_fee_at_threshold(tier, net, expected):
    assert shipping_fee(tier, net) == expected

def test_shipping_fee_rejects_negative_amount():
    with pytest.raises(ValueError):
        shipping_fee("Gold", -1)

def test_shipping_fee_rejects_boolean_amount():
    with pytest.raises(TypeError):
        shipping_fee("Gold", True)
~~~

These tests check the relevant boundaries and data types. They do not verify that vouchers are computed correctly, membership is queried properly, or the fee is persisted to the order. Those behaviors belong to different scopes.

### 7.2. Good Tests Have an Independent Expected Result

Avoid generating expected values by calling the same production function:

~~~python
# Not useful: expected and actual use the same logic under test
expected = shipping_fee("Gold", 400_000)
actual = shipping_fee("Gold", 400_000)
assert actual == expected
~~~

Such a test can pass even if the function is wrong. Expected results should come from requirements, decision tables, or a verified independent oracle.

### 7.3. Each Test Should Have One Clear Reason to Fail

If one test checks 12 unrelated behaviors, failures can be hard to diagnose. Multiple assertions are fine in one test when they collectively prove a single outcome/contract, but avoid bundling independent scenarios just to reduce test counts.

Assertion messages should help readers understand:

- What were the input data?
- What was the expected result?
- What was the actual result?
- Which rule was being checked?

## 8. Techniques for Selecting Unit Test Cases

Even fast unit tests require methodical design. These techniques help choose valuable data:

### 8.1. Equivalence Partitioning

Divide the input domain into groups expected to behave similarly, then pick representatives from each group.

Example with `net_amount_vnd`:

| Partition | Example | Expectation |
| --- | ---: | --- |
| Standard below threshold | 450,000 | Fee 30,000 |
| Standard at/above threshold | 500,000, 550,000 | Fee 0 |
| Gold below threshold | 350,000 | Fee 30,000 |
| Gold at/above threshold | 400,000, 450,000 | Fee 0 |
| Negative value | -1 | Rejected |
| Wrong data type | `None`, `"400000"`, `True` | Rejected per contract |
| Unsupported tier | `"Silver"` if not in policy | Rejected or handled per defined rule |

Do not assume every string or null value must be rejected if the contract defines conversion rules. Derive expected results from the contract.

### 8.2. Boundary Value Analysis

Defects often appear at condition boundaries: `>` instead of `>=`, rounding, off-by-one errors, or mishandling timestamps.

For the Gold threshold of 400,000 VND, the three key values are:

- 399,999: just below.
- 400,000: right at threshold.
- 400,001: just above.

Apply the same principle to time, file size, quantity, retry limits, and capacity.

### 8.3. Decision Tables

When outcomes depend on multiple conditions, use decision tables to avoid missing important combinations.

Example voucher policy:

| Tier | Valid Voucher? | Net Meets Threshold? | Outcome |
| --- | --- | --- | --- |
| Standard | Yes | Yes | Free shipping |
| Standard | Yes | No | Charged fee |
| Gold | Yes | Yes | Free shipping |
| Gold | Yes | No | Charged fee |
| Any valid tier | No | Per rules after excluding voucher | Calculated from remaining valid net |
| Invalid tier | Any | Any | Rejected per contract |

Tables need specific conditions added if vouchers can expire, be revoked, apply to specific products, or combine.

### 8.4. State Transition Testing

For an order, unit tests for a state machine or transition function can check:

~~~text
PENDING_PAYMENT -> PAID
PENDING_PAYMENT -> CANCELLED
PAID -> REFUND_PENDING
REFUND_PENDING -> REFUNDED
~~~

Invalid transitions must be clearly defined. For instance, if requirements forbid `CANCELLED -> PAID`, tests must verify the system rejects late callbacks or routes them to reconciliation per policy. Do not infer all transitions solely from state names.

### 8.5. Property-Based Testing

Instead of listing only a few inputs, property-based testing generates many inputs via strategies and checks a general property.

Examples of properties applicable to fees:

- The fee can only be 0 or 30,000 per policy.
- For the same valid tier, as net increases across the threshold, the fee does not increase.
- No negative or mistyped input is accepted if the contract forbids it.

Pseudocode:

~~~python
def property_fee_is_allowed(tier, net):
    fee = shipping_fee(tier, net)
    assert fee in (0, 30_000)
~~~

This is a simple illustration. In practice, use generators, domain bounds, seeds, and save minimal counterexamples when failures are found. Properties must align with policy; a general property that is wrong for the business produces wrong tests.

## 9. Designing Component Tests Around Component Contracts

Unit tests for Shipping Rule do not prove the whole Pricing Component coordinates properly. Component tests should check the observable contract across the component boundary.

### 9.1. Pricing Component Example

The component receives a request containing:

~~~json
{
  "customer_id": "cust-test-01",
  "tier": "Gold",
  "gross_amount_vnd": 410000,
  "discount_vnd": 10000
}
~~~

Suppose the component has internal parts:

1. Validate request and monetary data.
2. Determine threshold by tier.
3. Calculate net after discount.
4. Calculate shipping fee.
5. Build response with clear breakdown.

Component tests can exercise the whole internal flow and use fakes/stubs for external data sources. Expected response per the example policy:

~~~json
{
  "net_amount_vnd": 400000,
  "shipping_fee_vnd": 0,
  "total_before_shipping_vnd": 400000
}
~~~

If the component also computes taxes or other fees, the response and oracle must include those corresponding verified rules. Do not ignore an important field simply because the current test does not observe it.

### 9.2. What Should Component Tests Check?

- Input contracts: required fields, types, values, and error codes.
- Business rules across multiple internal parts.
- Response mapping and serialization.
- State or side effects within component scope.
- How the component handles errors from simulated dependencies.
- Important logging/metrics/events if they are part of the operational contract.

Do not test every internal detail. If the component changes from three classes to one while keeping the contract intact, tests should continue passing.

### 9.3. Component Test Example with Replaced Dependencies

Pseudocode:

~~~python
def test_pricing_component_uses_verified_membership_and_discount():
    membership = StubMembership(tier="Gold")
    promotions = StubPromotion(discount_vnd=10_000)
    component = PricingComponent(
        membership=membership,
        promotions=promotions,
    )

    response = component.quote(
        customer_id="cust-test-01",
        gross_amount_vnd=410_000,
        voucher_code="VOUCHER-TEST",
    )

    assert response.net_amount_vnd == 400_000
    assert response.shipping_fee_vnd == 0
~~~

This test verifies internal pricing parts coordinating with controlled collaborator results. It does **not** prove the real membership service returns the right tier, the real voucher service validates vouchers accurately, or HTTP/API serialization contracts work properly. Those boundaries require other suitable tests.

### 9.4. When to Use Real Dependencies?

If risks lie in SQL queries, transactions, constraints, or serialization, in-memory fakes may be insufficient. Component tests can use a dedicated test database, container, or local service to check real contracts. When doing so:

- Initialize isolated data and clean up safely.
- Control schema/migration versions.
- Avoid test order dependencies.
- Do not use real production data unnecessarily.
- Explicitly note whether this is a component test with real dependencies or an integration test under the team's classification.

## 10. Readable and Maintainable Test Structure

### 10.1. Arrange – Act – Assert

~~~python
def test_gold_customer_at_free_shipping_threshold():
    # Arrange
    tier = "Gold"
    net_amount = 400_000

    # Act
    actual_fee = shipping_fee(tier, net_amount)

    # Assert
    assert actual_fee == 0
~~~

Each section has a clear purpose. Avoid setting up excessive unrelated data or performing multiple actions in one test that obscure failures.

### 10.2. Given – When – Then

~~~gherkin
Scenario: Gold gets free shipping right at threshold
  Given a customer with valid Gold tier
  And post-discount total is 400000 VND
  When the system calculates shipping fee
  Then shipping fee equals 0 VND
~~~

BDD is useful for sharing language among business, developers, and QA. Not every unit test needs Gherkin; pick the expression style that helps readers understand behavior.

### 10.3. Test Names Should Describe Behavior

| Unclear Name | Clearer Name |
| --- | --- |
| `test_shipping_1` | `test_gold_customer_gets_free_shipping_at_threshold` |
| `test_invalid` | `test_negative_net_amount_is_rejected` |
| `test_payment` | `test_duplicate_callback_does_not_create_second_payment` |

Test names should tell readers the conditions and expected outcome. Not every data detail needs to be in the name if parameter tables make them clear.

## 11. Causes of Unreliable Unit/Component Tests

### 11.1. Tests Depending on Real Time

Tests using `datetime.now()` or `sleep(5)` may fail depending on run time, timezone, or load. Inject a clock or use a controllable time provider:

~~~python
class FixedClock:
    def now(self):
        return "2026-12-14T10:00:00Z"
~~~

This is pseudocode. Use the project's appropriate time types and APIs, standardize timezones, and define time boundaries.

### 11.2. Tests Sharing Data or Depending on Order

If one test modifies data used by a subsequent test, results can depend on run order. Each test should prepare its own state, clean up, and avoid shared mutable resources under concurrent execution.

### 11.3. Weak Assertions

Merely checking that a response exists or status code is 200 can miss critical discrepancies. Verify values, states, invariants, and side effects per requirements.

### 11.4. Mocks Reflecting Wishes Instead of Real Contracts

A stub might return Gold tier even when the real API returns Standard. Without contract/integration tests, mapping bugs can slip through. Check boundaries with real dependencies at the right level.

### 11.5. Tests Too Coupled to Implementation

If a test asserts that a specific private method is called in a specific order, internal refactoring can break the test even when behavior is unchanged. Prefer assertions on observable contracts and outcomes.

### 11.6. Flaky Tests

Flaky tests produce varying results under supposedly equivalent conditions. Causes include:

- Race conditions in the product.
- Shared data.
- Fixed wait times.
- Network/external service dependencies.
- Uncontrolled randomness.
- Resource-starved environments.
- Assertions relying on unguaranteed ordering.

Do not automatically label them "broken tests" and ignore them. A failure appearing only in parallel runs may be a real concurrency defect. Save seeds, traces, builds, and execution conditions to investigate.

## 12. Evaluating Coverage of Unit/Component Tests

Coverage indicates how much code or behavior was exercised per a metric, but does not directly measure test quality.

### 12.1. Code Coverage Metrics

| Metric | Question | Example |
| --- | --- | --- |
| **Statement/line coverage** | Which lines/statements were executed? | Lines inside `shipping_fee` |
| **Branch coverage** | Were decision branches traversed? | Free-shipping branch and fee-charged branch |
| **Condition coverage** | Did Boolean subconditions evaluate to both true and false? | `tier == Gold` and `net >= threshold` |
| **Path coverage** | Which combined execution paths were tested? | Combinations of tier, voucher, state, and errors |

Full path coverage is usually infeasible for systems with many branches and loops. Choose based on risk and technical limits.

### 12.2. 100% Coverage Does Not Prove Zero Defects

A test can execute every line of code without asserting correct results. For example, calling the fee function across all branches while only checking that no exception is raised. High line coverage can still miss wrong operators or wrong values.

Combine:

- Code coverage (statement/branch/condition).
- Requirement/risk coverage.
- Boundary and partition data coverage.
- State and error coverage.
- Oracle/assertion quality.
- Defects detected and residual risks.

### 12.3. Mutation Testing

Mutation testing introduces small deliberate changes in code to see if tests catch them. For example, changing:

~~~python
net_amount >= threshold
~~~

to:

~~~python
net_amount > threshold
~~~

If the test suite still PASSES, there may be no test case right at the threshold. Mutation score signals how well the suite detects hypothetical fault mutations, not a certification that the test suite is perfect. Equivalent or unreachable mutants must be examined.

## 13. Combining Unit/Component Testing in a Test Strategy

A sound strategy typically layers tests with complementary objectives. Unit tests are usually numerous and fast; component tests are fewer but check component behavior; integration/system/acceptance tests check broader boundaries and objectives.

### 13.1. Reference Layering Model

~~~text
                 Acceptance / UAT
              System / end-to-end
           Integration / contract tests
             Component tests
                Unit tests
~~~

The pyramid shape is a common visualization, not a rigid ratio for every project. An event-driven system may need many contract/integration tests; an algorithmic library may rely heavily on unit/property-based tests. The mix depends on risk, architecture, and diagnostic cost.

### 13.2. Example Test Allocation for Fee Calculation

| Risk | Unit | Component | Integration / System |
| --- | --- | --- | --- |
| Wrong free-shipping threshold | Test 399,999/400,000/400,001 | Pricing component computes total and fee | Checkout displays and saves accurate total |
| Invalid voucher | Test validator | Pricing component handles voucher + tier | API calls promotion service per contract |
| Wrong currency mapping | Test converter | Component builds breakdown | API, DB, and invoice use same unit |
| Spoofed membership | Test policy logic | Component receives customer context | API verifies real identity/role |

There is no need to repeat the exact same assertion at every level if it adds no new evidence. However, if risk lies at an integration boundary, unit tests cannot replace integration tests.

### 13.3. Selecting Scope by Risk

Prioritize deep unit/component tests for:

- Monetary, tax, permission, and high-consequence rules.
- Logic with many branches, boundaries, or states.
- Code with defect history or frequent changes.
- Algorithms, parsers, and data transformations.
- Components with many callers and wide blast radius.

Prioritize component/integration tests when:

- Behavior depends on coordination across multiple modules.
- Transactions, serialization, schemas, or events pose risks.
- Test doubles could hide contract defects.
- Configuration or wiring between parts may be wrong.

## 14. Process for Building a Unit/Component Test Suite

1. **Read test basis:** requirements, acceptance criteria, API/contracts, state models, and risks.
2. **Choose boundaries:** identify unit/component, internal parts, and external collaborators.
3. **List test conditions:** normal behavior, boundaries, errors, states, invalid data.
4. **Select oracles:** derive expected results from verified sources.
5. **Design fixtures and test doubles:** isolate time, data, and dependencies needing control.
6. **Write clear tests:** AAA or Given–When–Then, behavior-describing names, strong assertions.
7. **Run tests and inspect failures:** determine whether the fault is product, test, data, or environment.
8. **Review and add to CI:** ensure stability, traceability, and suitable runtime.
9. **Update on changes:** when contracts, boundaries, requirements, or risks change, review related tests.

### 14.1. Checklist for Reviewing a Unit/Component Test

- [ ] Test boundary and objective are clearly described.
- [ ] Expected result has an independent oracle source.
- [ ] Data covers risky partitions/boundaries.
- [ ] Test does not depend on execution order or another test's state.
- [ ] Time, randomness, network, and dependencies are suitably controlled.
- [ ] Test doubles do not obscure the behavior under test.
- [ ] Assertions check meaningful outcomes/side effects.
- [ ] Test names and failure messages are easy to understand.
- [ ] Test is stably repeatable and linked to requirements/risks.
- [ ] Test limitations are understood; integration boundaries have tests at appropriate levels.

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Treating every method as a mandatory separate unit to test | Fragmented, redundant, hard-to-maintain tests | Choose boundaries by behavior and responsibility |
| Calling tests with real DB/network unit tests | Confused scope, hard-to-understand speed and failures | Label component/integration and dependencies clearly |
| Mocking all collaborators | Hides integration and contract bugs | Mock at boundaries needing isolation, keep internals real |
| Asserting private implementation details | Brittle tests during refactoring | Verify observable behavior and contracts |
| Computing expected using the same production logic | Tests may repeat the same defect | Use independent oracles from requirements |
| Testing only the happy path | Misses boundaries, bad data, and states | Use partitioning, boundaries, decision tables, and state transitions |
| Equating high coverage with high quality | Code may execute without checking right outcomes | Check assertions, risk coverage, and mutation |
| Ignoring flaky tests via reruns | May mask real race conditions or defects | Investigate sources of nondeterminism and save evidence |
| Using fake DBs to conclude real transactions work | Fakes do not fully emulate DB semantics | Add integration tests with an appropriate DB |
| Forcing a test pyramid with rigid ratios | Mismatched with architecture and risk | Layer by cost, objective, and evidence |

## 16. Practice Exercises

### Exercise 1 — Choosing Test Boundaries

A voucher-application function directly calls the customer API, voucher API, and database. How would you define unit tests and component tests?

**Hint:** Separate calculation/validation rules into a unit with clear inputs and outputs for unit testing. Component tests can run validator, calculator, and mapper together using stubs/fakes for customer/voucher sources. Separate contract/integration tests verify the real APIs and database.

### Exercise 2 — Designing Boundary Values

Gold gets free shipping when net amount is from 400,000 VND. Write three boundary test cases, including data and expected results.

**Hint:** 399,999 → 30,000; 400,000 → 0; 400,001 → 0. Ensure units are VND and the oracle is approved.

### Exercise 3 — Choosing Test Doubles

You need to test:

1. Fee calculation function with Gold tier.
2. Component must call payment gateway exactly once.
3. Order saving logic needs a simple in-memory repository.
4. A test does not use a context value, but the interface requires that parameter.

**Hint:** (1) stub or pass data directly; (2) mock if call count is part of the contract; (3) fake; (4) dummy. Identify what the test proves before choosing a double.

### Exercise 4 — Spotting Over-Mocking

A test mocks every method inside PricingComponent, then asserts each method is called in the exact order. The test passes, yet customers still see wrong order totals. Explain why and propose a different test.

**Hint:** The test verifies call structure rather than pricing outcomes. Run internal parts for real with controlled inputs/discounts, assert the breakdown, and add component/integration tests for relevant contracts.

### Exercise 5 — Classifying Tests by Level

Assign the most suitable label: **UNIT**, **COMPONENT**, **INTEGRATION**, or **SYSTEM/E2E**:

1. Test a function parsing currency from strings per contract.
2. Test Pricing Component comprising validator, discount, tax, and shipping with a fake promotion provider.
3. Test order-saving service with a real test database and transactions.
4. Test a customer completing an order from UI through sandbox payment.

**Hint:** (1) UNIT; (2) COMPONENT; (3) INTEGRATION per team classification; (4) SYSTEM/E2E. Boundaries may vary across organizations; document configuration and objective explicitly.

### Exercise 6 — Evaluating Coverage

A module has 100% line coverage, but tests only verify the function throws no exceptions. What can you conclude? What evidence needs to be added?

**Hint:** Can only conclude lines were executed per tool measurement. Does not prove expected results, branches/conditions, boundaries, states, or risks. Add oracle-based assertions, branch/condition coverage, and partition/boundary tests.

## 17. Key Takeaways

**Unit testing checks the behavior of a small unit; component testing checks the behavior and contract of a component comprising coordinating parts within a defined boundary.** Boundaries are not decided solely by class names, line counts, or framework labels, but by objective, responsibility, dependencies, and what must be observed.

Choose boundaries narrow enough for fast tests and clear diagnosis, yet realistic enough not to mock away the very behavior under test. Use independent oracles, purposeful data, well-placed test doubles, and risk-based coverage. Unit/component tests establish a fast feedback foundation; integration, system, and acceptance tests continue checking broader boundaries and objectives.
