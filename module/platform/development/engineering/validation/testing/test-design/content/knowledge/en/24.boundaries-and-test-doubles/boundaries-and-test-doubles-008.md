# Separating Fixtures from Expected Results to Avoid Self-Confirmation

## Learning Objectives

After this lesson, you will be able to distinguish setup data (fixtures) from expected results; recognize how tests become self-confirming when expected values are derived from the code under test; design oracles independent of the implementation; use factories, builders, stubs, fakes, mocks, and spies in their proper roles; control dynamic data and shared state; and document the source of expected results so tests trace back to requirements or business rules.

## 1. Fixtures and Expected Results Solve Two Different Problems

A reliable test requires input data, execution context, an action, and a way to determine the right outcome. Within this structure, **fixtures** and **expected results** play distinct roles.

- **Fixture** prepares the context so the test can run: objects, initial data, configuration, dependencies, database state, or test doubles.
- **Expected result** describes what must happen according to requirements, contracts, business rules, or verified invariants.
- **Actual result** is the outcome observed after calling the system under test.
- **Assertion** compares the actual result against the expected result or checks a justified invariant.

For example, when testing order total calculation, a fixture might build a cart with two items, unit price 100, and a 10% discount rate. The expected result is 180 per the pricing rule. The test invokes the total calculation function and compares the output against 180.

A fixture answers: **What initial data and conditions does this test need?**

An expected result answers: **Given those data and conditions, what must the right behavior be?**

Both may live in the same file or test-data table, yet their provenance and responsibilities must stay separate. A fixture must never silently invoke the function under test to compute the expected result.

## 2. What Is Self-Confirmation?

A self-confirming test occurs when a test uses the implementation under test itself to generate what it treats as the reference result. When the implementation is buggy, the expected value is equally wrong, so the comparison still passes.

Example:

~~~python
def test_calculate_total(order):
    expected = order.calculate_total()
    actual = checkout_service.calculate_total(order)

    assert actual == expected
~~~

If both calls share the same function or calculation logic, the test merely compares one output against itself. When the calculation is wrong, both sides are wrong and the test passes.

Another form:

~~~python
def test_discounted_total(order):
    expected = pricing_service.calculate_total(order)
    actual = pricing_service.calculate_total(order)

    assert actual == expected
~~~

This assertion does not test the discount rule. It only proves calling the same method twice in one run returns the same result.

Self-confirmation also happens indirectly:
- A factory building fixtures calls production functions to populate expected fields.
- Snapshots are regenerated from current output on every test run.
- A test reads state after the action and uses that state as the expected value.
- A test uses the same helper, algorithm, or implementation-transformed data on both sides.
- A mock returns a value and the test only verifies the system returns that exact mock object, even though the contract requires transformation or different state updates.

The common thread is that the expected result lacks an independent source. The test loses the ability to indicate which rule the implementation violated.

## 3. Why Separating Fixtures from Expected Results Matters

### 3.1. Preventing the Same Bug on Both Sides

Suppose production code applies a discount by adding instead of subtracting. If the fixture uses that same function to compute expected values, the test accepts the wrong result.

Only when expected values come from an independent requirement does the discrepancy surface.

### 3.2. Clarifying the Test's Purpose

A large fixture can contain dozens of fields while the test verifies a single behavior. If expected values are computed inside the fixture, readers struggle to see which rule the assertion protects.

Separating them makes clear:
- Which data sets up the test condition.
- Which rule is under verification.
- Which value is the mandatory outcome.
- Which source validates that value.

### 3.3. Reducing Implementation Coupling

Tests should protect required behavior. If expected values come from an internal helper, changing or breaking that helper causes the test to shift alongside the implementation.

Independent expected values keep tests validating the contract across refactors.

### 3.4. Improving Traceability and Reviewability

Reviewers can cross-check expected values against requirements, decision tables, business formulas, or stakeholder-approved examples. This helps distinguish buggy tests from buggy production code.

### 3.5. Supporting Mutation Testing

If a mutant alters an arithmetic operation yet the test still passes, check whether the expected result was generated by the same logic. Separating fixtures from expected results is key to catching meaningful mutations.

## 4. Structure of a Non-Self-Confirming Test

Follow the Arrange – Act – Assert pattern:

1. **Arrange:** set up fixtures, initial data, and test doubles.
2. **Act:** invoke the exact action under test.
3. **Assert:** compare observed results against an independent expected value or check a defined invariant.

Example:

~~~python
from decimal import Decimal

def test_order_total_after_discount():
    # Arrange: input data and initial conditions
    order = {
        "unit_price": Decimal("100.00"),
        "quantity": 2,
        "discount_rate": Decimal("0.10"),
    }

    # Expected: determined independently from business rules
    expected_total = Decimal("180.00")

    # Act: invoke the implementation under test
    actual_total = calculate_total(order)

    # Assert: compare actual output with expected
    assert actual_total == expected_total
~~~

The expected result is explicitly stated from the rule: 100 × 2 × (1 − 0.10) = 180. In real tests, agree on rounding rules and currency data types.

### 4.1. Can Inputs and Expected Values Live in the Same Test Case?

Yes. Separation here means separating **roles and provenance**, not necessarily placing them in separate files.

Parameterized example:

~~~python
import pytest
from decimal import Decimal

@pytest.mark.parametrize(
    "unit_price, quantity, discount_rate, expected",
    [
        (Decimal("100.00"), 2, Decimal("0.10"), Decimal("180.00")),
        (Decimal("50.00"), 1, Decimal("0.00"), Decimal("50.00")),
        (Decimal("25.50"), 2, Decimal("0.20"), Decimal("40.80")),
    ],
)
def test_calculate_total(unit_price, quantity, discount_rate, expected):
    actual = calculate_total(unit_price, quantity, discount_rate)

    assert actual == expected
~~~

The expected values come from independently calculated business examples. They are not generated by calling `calculate_total` during data setup.

For large suites, test vectors can live in separate data files or tables. Wherever they are stored, track who confirmed the expected values and based on which rule.

## 5. What Fixtures Should and Should Not Do

Good fixtures prepare data readably, repeatably, and cleanly in isolation. They should not obscure the behavior under test or generate expected results from the implementation.

### 5.1. Appropriate Fixture Responsibilities

Fixtures can:
- Construct objects with known initial values.
- Initialize a test database and seed data.
- Configure clocks, timezones, locales, or environments.
- Create users with specific permissions.
- Instantiate fake repositories or clients.
- Set up state prior to the action.
- Supply fixed input payloads.
- Clean up resources after tests.

### 5.2. Responsibilities Fixtures Should Avoid

Fixtures should not:
- Call the function under test to compute expected results.
- Run the same production algorithm to build reference data.
- Read post-action state and store it as expected.
- Auto-update snapshots from test output without review.
- Swallow errors by catching all exceptions.
- Execute extra business actions that obscure what the test is checking.

### 5.3. Factories and Builders

Factories or builders construct complex objects with valid defaults. They are helpful when objects have many mandatory fields.

~~~python
def make_customer(customer_id="C-100", active=True):
    return Customer(
        customer_id=customer_id,
        active=active,
        email="customer@example.test",
    )
~~~

This factory builds a fixture. It does not decide the expected result of the feature under test.

A more dangerous factory:

~~~python
def make_order_with_expected_total(items, discount):
    order = Order(items=items, discount=discount)
    expected = order.calculate_total()
    return order, expected
~~~

If `calculate_total` is the implementation under test, `expected` now depends on that exact logic. Tests can pass even when the method is broken.

A better approach lets the factory build only the order while the test vector supplies an independent expected value:

~~~python
def make_order(items, discount):
    return Order(items=items, discount=discount)

def test_order_total():
    order = make_order(
        items=[Item(price=Decimal("100.00"), quantity=2)],
        discount=Decimal("0.10"),
    )

    expected = Decimal("180.00")
    assert order.total() == expected
~~~

If a factory calculates or normalizes data, examine whether that manipulation alters the condition the test aims to check. For validation tests, do not let factories silently sanitize invalid inputs into valid ones before calling the system.

## 6. Independent Sources for Expected Results

Expected results must be grounded. Depending on behavior type, use one or a combination of sources.

### 6.1. Requirements and Business Rules

This is the primary source when testing product behavior:
- Confirmed pricing formulas.
- Quantity limit rules.
- Access control decision tables.
- State transition conditions.
- API contracts.
- Error handling rules.
- Retry or idempotency policies.

Example: requirements state inactive accounts must be rejected. The test's expected result is rejection, regardless of what the current implementation returns.

### 6.2. Approved Test Vectors

A test vector is a predetermined pair of inputs and expected results. Example:
- Unit price 100.
- Quantity 2.
- Discount 10%.
- Expected total 180.

Test vectors can be reviewed and reused across unit tests, integration tests, or API testing.

### 6.3. Independent Calculation

Expected results can be computed manually or via a different method than the implementation. Avoid copying the production algorithm verbatim into tests.

For example, if the implementation uses an optimized pagination algorithm, expected values can be derived from a small fixed dataset with explicit ordering. If another library function computes expected values, confirm that library does not share the same bug or assumptions.

### 6.4. Reference Models

A reference model is a simple, independent model expressing the rules that must hold. It suits stateful testing or property-based testing.

For example, testing an e-wallet can use a simple balance model:
- Depositing 100 increases balance by 100.
- Transferring 30 decreases source by 30 and increases target by 30.
- Rejected transactions leave balances unchanged.

The model must not call the production service or repository under test. Keep the model simple enough for reviewers to verify its correctness directly.

### 6.5. Invariants and Metamorphic Relations

When exact outputs are hard to know for arbitrary inputs, verify an invariant or relation across multiple runs.

Examples:
- Total balance across two accounts is conserved after a zero-fee transfer.
- Sorting does not alter element count.
- Executing an idempotent operation twice produces the same state as executing it once.
- Parsing then serializing preserves data meaning.

These relations must also be defined independently from the contract. Never construct an invariant by calling the function under test on both sides.

### 6.6. Reviewed Golden Data

Golden files or snapshots can serve as expected results when generated from a trusted source and reviewed. Track:
- Who created the baseline data.
- Which version or rules generated it.
- Which changes are acceptable.
- Who approves updates.

If tests automatically overwrite snapshots with fresh output on every run, snapshots cease to be independent oracles.

## 7. Example: Cart Fixture and Expected Total

Suppose requirements state:
- Each item has a unit price and quantity.
- Subtotal before discount is the sum of unit price times quantity.
- A 10% discount applies to the pre-discount subtotal.
- No tax or shipping fees apply in this example.

### 7.1. Self-Confirming Pattern

~~~python
@pytest.fixture
def cart():
    return Cart(
        items=[
            Item(price=Decimal("100.00"), quantity=2),
        ],
        discount_rate=Decimal("0.10"),
    )

def test_cart_total(cart):
    expected = cart.total()
    actual = checkout_service.calculate_total(cart)

    assert actual == expected
~~~

If `cart.total()` and `checkout_service.calculate_total()` share logic or one delegates to the other, the test cannot catch a wrong formula.

### 7.2. Separating Fixture and Expected

~~~python
@pytest.fixture
def cart():
    return Cart(
        items=[
            Item(price=Decimal("100.00"), quantity=2),
        ],
        discount_rate=Decimal("0.10"),
    )

def test_cart_total(cart):
    expected = Decimal("180.00")

    actual = checkout_service.calculate_total(cart)

    assert actual == expected
~~~

The fixture only sets up the cart. The expected value comes from requirements and independent calculation.

### 7.3. When Expected Values Should Be a Data Table

For multiple cases, use a test vector table to clearly express input-to-expected relationships:

| Case ID | Unit price | Quantity | Discount | Expected total |
|---|---:|---:|---:|---:|
| PRICE-01 | 100.00 | 2 | 10% | 180.00 |
| PRICE-02 | 50.00 | 1 | 0% | 50.00 |
| PRICE-03 | 25.50 | 2 | 20% | 40.80 |
| PRICE-04 | 100.00 | 1 | 100% | 0.00 |

This table can feed parameterized tests. Expected values must be verified against active pricing, tax, and rounding policies. Never copy outputs from the current program and treat them as ground truth.

## 8. Fixtures for Initial State and Expected Final State

For state-mutating tests, fixtures typically create initial data. Expected results describe the state that must exist after the action.

Example: transferring 40 from account A to B:
- Initially A has 200.
- Initially B has 50.
- No fees.
- Expected outcome: A has 160, B has 90.

### 8.1. Fixture Creates Only Initial State

~~~python
@pytest.fixture
def accounts(repository):
    source = repository.create_account("A", balance=Decimal("200.00"))
    target = repository.create_account("B", balance=Decimal("50.00"))

    return source.id, target.id
~~~

### 8.2. Test Verifies Final State

~~~python
def test_transfer_updates_both_accounts(accounts, repository, transfer_service):
    source_id, target_id = accounts

    transfer_service.transfer(source_id, target_id, Decimal("40.00"))

    assert repository.get_balance(source_id) == Decimal("160.00")
    assert repository.get_balance(target_id) == Decimal("90.00")
~~~

The fixture does not query post-transaction state to compute expected values. The numbers 160 and 90 follow from known initial state and the transfer rule.

### 8.3. When Initial State Is Dynamic

Sometimes fixtures generate IDs or values per run. You may read pre-action state to establish a baseline, yet never use post-action state as expected.

~~~python
def test_transfer_preserves_total(accounts, repository, transfer_service):
    source_id, target_id = accounts

    source_before = repository.get_balance(source_id)
    target_before = repository.get_balance(target_id)

    transfer_service.transfer(source_id, target_id, Decimal("40.00"))

    source_after = repository.get_balance(source_id)
    target_after = repository.get_balance(target_id)

    assert source_after == source_before - Decimal("40.00")
    assert target_after == target_before + Decimal("40.00")
    assert source_after + target_after == source_before + target_before
~~~

This works when the baseline is read prior to the action from independent setup data. Ensure pre-action values cannot be modified by another operation or concurrent test.

## 9. Separating Test Doubles from Expected Results

A test double replaces a dependency in a test. Common types include:
- **Dummy:** passed in but never used.
- **Stub:** returns preconfigured data.
- **Fake:** simple implementation with appropriate real behavior, e.g., an in-memory repository.
- **Mock:** enables verifying interactions or calls.
- **Spy:** records interactions while optionally forwarding behavior.

Test doubles isolate boundaries. They do not automatically become the source of expected results for the behavior under test.

### 9.1. Stubs Simulate Dependency Responses

For example, checkout service calls a payment gateway. A stub can return a preconfigured payment outcome:

~~~python
@pytest.fixture
def payment_gateway():
    gateway = Mock()
    gateway.charge.return_value = PaymentResult(
        approved=True,
        transaction_id="TX-100",
    )
    return gateway
~~~

The test must check checkout service behavior against the contract:

~~~python
def test_approved_payment_marks_order_paid(payment_gateway, order_repository):
    service = CheckoutService(payment_gateway, order_repository)

    result = service.checkout(order_id="O-100")

    assert result.status == "PAID"
    assert order_repository.get("O-100").status == "PAID"
    payment_gateway.charge.assert_called_once()
~~~

The stub defines a dependency condition: the payment gateway approves payment. The checkout service's expected result is that the order transitions to `PAID` per business rules. Do not merely assert `result` equals the stub's returned object.

### 9.2. Mocks Verify Interactions, Not Business Expectations

If the contract mandates the gateway is called once with a specific amount and currency, check:

~~~python
payment_gateway.charge.assert_called_once_with(
    amount=Decimal("180.00"),
    currency="VND",
)
~~~

This assertion verifies boundary interaction. It does not replace checking order state, transaction ID, or post-response processing.

Do not add assertions for every internal call. Verify only interactions meaningful to the contract or boundary under test.

### 9.3. Fake Repositories Need Independent Oracles

A fake repository can store accounts in a dictionary for service tests. The test can query the fake after the action and compare against known expected balances.

However:
- The fake must follow the repository contract where required.
- The fake must not call the production repository to generate expected values.
- If verifying SQL or transactions inside the repository itself, fakes are insufficient; integration tests with an appropriate database are needed.
- Query results from the fake represent actual state, not automatically expected state.

### 9.4. Distinguishing Stub Output from Expected Output

Suppose a stub returns status `APPROVED`. The system must:
- Save the transaction ID.
- Transition the order to `PAID`.
- Emit one `OrderPaid` event.

The test's expected results are those consequences. The stub only supplies an input condition from an integration boundary. If a test merely asserts `result.payment == stub_result`, it can miss bugs where the order was never updated or the event was never emitted.

## 10. Dynamic Data and Test Determinism

Fixtures often generate data with IDs, timestamps, or random values. Dynamic data is fine, provided expected results are determined without relying on buggy output.

### 10.1. Time

Avoid calling current wall-clock time in multiple places if logic depends on deadlines or expiration dates.

A better approach injects a clock or freezes time:

~~~python
@pytest.fixture
def fixed_clock():
    return FrozenClock("2026-12-10T09:00:00Z")

def test_token_expires_after_ttl(fixed_clock):
    token = create_token(clock=fixed_clock, ttl_seconds=300)

    assert token.expires_at == "2026-12-10T09:05:00Z"
~~~

The expected timestamp is calculated from the fixed time and contract TTL. Never read `token.expires_at` and add 300 to derive an expected value for that same field.

### 10.2. Random IDs

When IDs are randomly generated:
- Inject a fake ID generator for deterministic values when testing specific IDs.
- If exact IDs are not part of the contract, check format, uniqueness, or referential integrity.
- Never copy an actual ID as expected for an assertion verifying ID generation.

For example, if the requirement only calls for non-empty unique IDs, assert those exact properties. If a prefix or format is required, check concrete contract values.

### 10.3. Random Data

When generators produce random test data:
- Save the seed or concrete failing data.
- Separate input data from expected values.
- Use independent properties or invariants when expected values cannot be enumerated for all inputs.
- Bound domains and control distributions.
- When a bug surfaces, save a fixed test vector to reproduce it.

Never use a production generator to produce expected results for the test verifying that generator.

### 10.4. Floating Point and Currency

Floating-point numbers carry representation errors. Expected values must adhere to defined precision policies.

For money:
- Prefer `Decimal` or integer minor units.
- Explicitly define when rounding happens.
- Specify scale and currency.
- Never use overly wide tolerances to mask discrepancies.
- Expected values must follow approved rules, not current outputs.

### 10.5. Locale and Timezone

Fixtures should explicitly set locale/timezone when features depend on them. Expected results must specify format, timezone, and conversion rules. Never leave date or number formatting up to uncontrolled host machine defaults.

## 11. Database Fixtures and Isolation

Database fixtures typically seed pre-test data and roll back or delete data post-test. Ensure expected values are never read from state already mutated by the action under test.

### 11.1. Creating Known Initial State

Example:
- Create customer `C-100`.
- Create product `A-1` with stock 10.
- Create order in `PENDING` state.
- No prior payment transactions exist.

Expected results after actions derive from rules:
- Reserving 2 units leaves stock at 8.
- Successful payment moves the order to `PAID`.
- Failed payment keeps the order `PENDING` and restores stock if mandated by the contract.

### 11.2. Never Read Post-Operation State as Expected

Bad pattern:

~~~python
def test_reserve_inventory(inventory_fixture, inventory_service):
    inventory_service.reserve("A-1", 2)
    expected = inventory_fixture.get_stock("A-1")

    assert inventory_fixture.get_stock("A-1") == expected
~~~

The test merely compares state with itself. It fails to verify whether stock actually decreased properly.

Good pattern:

~~~python
def test_reserve_inventory(inventory_fixture, inventory_service):
    inventory_service.reserve("A-1", 2)

    assert inventory_fixture.get_stock("A-1") == 8
~~~

The fixture initialized stock at 10. The expected value 8 follows from the rule for reserving 2 units.

### 11.3. Isolation Across Tests

If tests share a database or overly broad fixtures, one test can mutate data relied on by another. This creates order-dependent tests and unreliable expectations.

Best practices:
- Reset data or roll back transactions according to an appropriate strategy.
- Use distinct IDs per test.
- Avoid unintended shared mutable fixtures.
- Clean up queues, caches, files, and dependent resources.
- Never use mutable production data.
- Verify tests pass independently and in varied execution orders.

## 12. Golden Files and Snapshot Testing

Golden files or snapshots store reference outputs for comparison in future runs. They are useful when outputs are large, structured, or tedious to assert field-by-field.

However, snapshots become self-confirming if tooling auto-updates them to match new output without review.

Safer workflow:
1. Generate the snapshot from an approved source or verified version.
2. Review the initial contents.
3. Have tests compare current output against the stored snapshot.
4. When a snapshot diff occurs, inspect the diff and verify whether the change matches requirements.
5. Update the snapshot only after accountable approval.
6. Record a link to the requirement or change explaining why the new expected output is valid.

Never accept a snapshot update merely because the test turned red. A red test may be evidence of a regression.

For large snapshots, add targeted assertions on key business fields so reviewers do not rely solely on a massive diff.

## 13. Avoiding Duplicated Implementation Logic in Expected Results

Computing expected values in code is not inherently wrong. What matters is the independence of the computation.

### 13.1. Copying the Same Algorithm

If production and tests share the same formula, operation order, and rounding logic, the same bug appears on both sides.

Example: production uses helper `calculate_discount` to produce the total, and tests also call `calculate_discount` to generate expected values. This creates a circular dependency.

### 13.2. Using Independent Calculations

Options include:
- Approved test vectors.
- Manual calculation with small inputs.
- Simple reference models.
- Complementary invariant checks.
- Independent, reviewed reference implementations.
- Cross-checking against official examples or outcomes confirmed by domain owners.

Verify that the independent oracle shares the same units, precision, rounding rules, and domain scope as the contract.

### 13.3. Be Careful with Reference Libraries

Using a different library to compute expected results can work if implementations are independent. Still, if both libraries share the same assumption or edge-case bug, tests can miss defects.

For high-risk features, combine multiple sources:
- Approved test vectors.
- Invariants.
- Boundary cases.
- Reference model outputs.
- Domain expert review.

## 14. Designing Traceable Test Cases

A test case should let reviewers see: which requirement the test checks, what conditions the fixture creates, where expected results originate, and what assertions verify.

Possible structure:

| Field | Content |
|---|---|
| Test ID | Unique test identifier |
| Requirement ID | Requirement or rule protected |
| Preconditions | Initial state |
| Fixture | Prepared data and dependencies |
| Input | Arguments or action |
| Expected result | Outcome per contract |
| Expected source | Confirming source for expected |
| Assertion | How actual is compared to expected |
| Evidence | Logs, reports, or defect links if applicable |

Example:

| Field | Value |
|---|---|
| Test ID | TC-PRICE-01 |
| Requirement ID | REQ-PRICE-04 |
| Preconditions | Cart has one item, price 100, quantity 2 |
| Fixture | Cart and 10% discount rate |
| Input | Calculate order total |
| Expected result | 180.00 |
| Expected source | Confirmed rule: total = price × quantity × (1 − discount) |
| Assertion | Actual total equals `Decimal("180.00")` |
| Evidence | Test report and commit |

If tests are generated from test vectors, keep the vector ID or data source so reviewers can trace why expected values change.

## 15. Example: Test Doubles at the Payment Boundary

Suppose the checkout service is responsible for:
- Sending a payment request to the gateway.
- If approved, moving the order to `PAID`.
- Saving the transaction ID.
- Emitting one `OrderPaid` event.
- If declined, not marking the order `PAID`.

Prepared fixture:
- A `PENDING` order with total 180.00.
- A payment gateway stub.
- Appropriate repository and event recorder.

### 15.1. Gateway Approval Case

~~~python
def test_approved_payment_marks_order_paid(
    pending_order,
    payment_gateway,
    order_repository,
    event_recorder,
):
    payment_gateway.charge.return_value = PaymentResult(
        approved=True,
        transaction_id="TX-100",
    )

    service = CheckoutService(
        payment_gateway,
        order_repository,
        event_recorder,
    )

    result = service.pay(pending_order.id)

    assert result.status == "PAID"
    assert order_repository.get(pending_order.id).status == "PAID"
    assert order_repository.get(pending_order.id).transaction_id == "TX-100"
    assert event_recorder.count("OrderPaid") == 1
~~~

The stub sets up the gateway response. Expected status `PAID`, transaction ID, and one event come from the checkout contract.

### 15.2. Gateway Decline Case

~~~python
def test_declined_payment_keeps_order_pending(
    pending_order,
    payment_gateway,
    order_repository,
    event_recorder,
):
    payment_gateway.charge.return_value = PaymentResult(
        approved=False,
        transaction_id=None,
    )

    service = CheckoutService(
        payment_gateway,
        order_repository,
        event_recorder,
    )

    result = service.pay(pending_order.id)

    assert result.status == "PAYMENT_DECLINED"
    assert order_repository.get(pending_order.id).status == "PENDING"
    assert event_recorder.count("OrderPaid") == 0
~~~

This test verifies an important consequence: when the gateway declines, the order must not be marked `PAID` and no success event is emitted.

If the fixture generated expected values by calling `service.pay` or reading post-action state to define expectations, the test would become self-confirming and lose bug-detection power.

## 16. Review Checklist for Self-Confirmation Risks

For each test, verify:

### Fixture
- Fixture sets up only necessary data, state, and dependencies.
- Factories/builders never call the implementation under test to produce expected values.
- Input data is not silently sanitized into valid values outside the test's goal.
- Fixtures have clear names and scopes.
- State is reset between tests.

### Expected Result
- Expected values originate from requirements, contracts, invariants, or reviewed test vectors.
- Expected values are never derived from actual output.
- Expected values do not reuse production helpers or algorithms when shared-bug risk exists.
- Rounding rules, units, timezones, and formats are explicitly stated.
- Dynamic expected values have an independent, reproducible derivation.

### Test Doubles
- Stubs provide only input responses from dependency boundaries.
- Mocks verify only contract-level interactions.
- Fakes are not confused with real implementations when the repository itself is under test.
- Assertions check business outcomes beyond simply verifying mocks were called.
- Test doubles do not generate expected values from actual results.

### Assertions and Traceability
- Tests have directly aligned goals and assertions.
- Actual values are captured post-action.
- Expected values are defined independently.
- Tests can catch meaningful mutants.
- Test IDs link to requirement IDs and expected sources.
- Snapshots or golden files undergo review on updates.

## 17. Common Mistakes

- **Fixtures computing expected via production functions:** the same bug can appear on both sides. Keep fixtures strictly for setup and determine expected values independently.
- **Reading post-action state as expected:** the test merely confirms its own output. Compare against predetermined values or invariants.
- **Reusing the same helper in production and tests:** tests repeat helper bugs. Use independent test vectors or reference models.
- **Auto-updating snapshots without review:** regressions get overwritten as the new baseline. Review diffs and change sources.
- **Factories fixing input data:** validation tests stop testing invalid inputs. Construct raw inputs when needed.
- **Mocking returns then comparing entire objects:** skips state-transition logic or service side effects. Assert postconditions per contract.
- **Mocking every dependency:** tests verify only a simulated system. Pick proper boundaries and add integration tests when needed.
- **Overly broad expected values:** tests pass despite critical discrepancies. Specify concrete values, states, or relationships.
- **Unsourced expected values:** reviewers cannot tell what justifies them. Link to requirements or rules.
- **Uncontrolled dynamic data:** time, IDs, locales, or seeds cause flakiness. Inject fixed clocks, generators, and configs.
- **Using floats for money without precision rules:** rounding noise makes expectations ambiguous. Use `Decimal` or minor units plus rounding rules.
- **Shared mutable fixtures:** tests become order-dependent. Isolate and reset state.

## 18. Practical Workflow for Fixing a Self-Confirming Test

1. Read the requirement and identify the behavior to test.
2. Locate fixtures, factories, builders, and test doubles used.
3. Trace how expected results are constructed.
4. Check whether expected values call or depend on the implementation under test.
5. Identify an independent source for expected results.
6. Refactor fixtures to set up only data and context.
7. Write explicit expected values or an independent reference model.
8. Keep test doubles at proper boundaries.
9. Run the test on original code and check whether assertions fail when targeted faults are injected.
10. Run mutation testing where appropriate to evaluate detection strength.
11. Verify test independence, data reset, and reproducibility.
12. Record requirement ID, test ID, and expected source.

You do not need elaborate expected-value calculations for every test. For small examples, a verified literal is often easier to review than a long formula. For broad input domains, independent invariants or reference models may fit better, provided the oracle is independent and verified.

## 19. Practical Principles

Fixtures establish conditions so the action under test can run. Expected results describe what must rightly occur per requirements. When one piece creates data, invokes the implementation, and computes expected values itself, the test risks confirming its own output.

Make the provenance of every part explicit: which initial state the fixture comes from, which dependency the test double simulates, which rule confirms the expected value, and where assertions observe behavior. Use explicit test vectors for concrete cases, independent reference models or invariants for broad domains, and mutation testing to uncover changes the suite fails to catch. This organization keeps tests readable, reviewable, less implementation-coupled, and traceable to business requirements.
