# Arrange–Act–Assert and Separating Preparation, Execution, and Verification

## Learning Objectives

After this lesson, learners can:

1. Explain the Arrange–Act–Assert (AAA) structure and the role of each part in a test.
2. Distinguish data, preconditions, the action under test, and assertions verifying the result.
3. Write tests with a clear sequence, focused objective, and independent readability.
4. Organize setup, fixtures, helpers, and teardown without hiding important logic.
5. Apply AAA to positive testing, negative testing, exceptions, and asynchronous processing.
6. Identify tests with too many objectives, overly complex setup, weak assertions, or order dependencies.
7. Convert a test case from a manual description into an automatable and maintainable structure.

## 1. Why Does a Test Need Structure?

A test may perform the right checks yet still be hard to read, modify, and investigate when it fails. For example, an ordering test creates an account, adds products, changes inventory, applies a discount code, calls payment, sends an email, and checks multiple states in one long block of code. When the test FAILS, the reader has to trace back through many operations to understand the initial conditions and which action caused the wrong result.

A clear test needs to answer three questions in order:

1. **Before testing, what state is the system in?** What data and conditions need to be prepared?
2. **What action are we performing?** What is the main operation being tested?
3. **On what basis do we draw a conclusion?** What result is expected and where is it observed?

The **Arrange–Act–Assert (AAA)** pattern organizes a test around those exact three questions:

- **Arrange:** create the necessary data, state, and dependencies.
- **Act:** invoke the main behavior or operation to be tested.
- **Assert:** compare the actual result against the expected result using justified assertions.

AAA is not a mandatory framework or syntax. It is a way of organizing thinking and test structure that can be used in unit tests, API tests, integration tests, UI tests, and manual testing scenarios.

## 2. The Three Parts of Arrange–Act–Assert

### 2.1. Arrange

Arrange establishes the initial state so the action under test can occur under defined conditions. This part may include:

- Creating objects or records.
- Preparing accounts, permissions, and login state.
- Initializing reference data or fixtures.
- Configuring mocks, stubs, or test doubles for dependencies.
- Setting a simulated clock, timezone, or feature flag if needed.
- Verifying important preconditions.

Arrange should make clear the conditions that affect the outcome. If a test verifies reserving stock successfully, the reader needs to see that the product is ACTIVE and has sufficient stock. If a test verifies rejecting a locked customer, the locked account state must be prepared explicitly.

The main action should not be placed in Arrange. If the objective is to test the order creation API, order creation must not be executed in setup with the test only checking that the record exists. Doing so skips the behavior under test.

### 2.2. Act

Act contains the main action of the test. For example:

- Calling a function.
- Sending an HTTP request.
- Clicking a confirm button.
- Publishing a message.
- Invoking a state-transition command.
- Performing a user action through the interface.

Typically, a test should have one main action so the cause-and-effect relationship is easy to understand. The action may consist of several technical operations if they form a single business behavior, but avoid combining multiple independent objectives.

For example, "confirm order placement" may include calling an API, sending an idempotency key, and waiting for a response. This is still one main action if the objective is to verify the order confirmation flow.

### 2.3. Assert

Assert checks the actual result against the expected result or defined properties:

- Response code or return value.
- Business state.
- Persisted data.
- Relationships between fields.
- Side effects such as inventory, events, or transactions.
- The non-occurrence of prohibited effects.

The expected result must be grounded in requirements, rules, contracts, or a test oracle. Do not use the output of the implementation under test itself as the sole expected value.

Assertions need to be strong enough to detect meaningful discrepancies, yet not so rigid that tests fail over permitted variations such as auto-generated identifiers or unguaranteed ordering.

## 3. The AAA Flow Through a Simple Test

Suppose there is a function that calculates line item total:

~~~python
def line_total(unit_price, quantity):
    return unit_price * quantity


def test_line_total_for_two_items():
    # Arrange
    unit_price = 100000
    quantity = 2
    expected_total = 200000

    # Act
    actual_total = line_total(unit_price, quantity)

    # Assert
    assert actual_total == expected_total
~~~

This test snippet is easy to read because:

- Data and expected result are defined up front.
- The main action is solely calling the `line_total` function.
- The assertion compares actual with expected.

In real tests, it is not always necessary to write Arrange, Act, and Assert comments if the structure is already clear. Comments are useful when a test is long or boundaries need marking; do not add mechanical comments to every line.

### 3.1. AAA Diagram

~~~mermaid
flowchart TD
    A["Arrange: initial data and state"] --> B["Verify preconditions"]
    B --> C["Act: execute action under test"]
    C --> D["Capture actual result"]
    D --> E["Assert: compare against expected/oracle"]
    E --> F{"Are all checked conditions satisfied?"}
    F -->|"Yes"| G["PASS"]
    F -->|"No"| H["FAIL and save evidence"]
    G --> I["Teardown / cleanup"]
    H --> I
~~~

Teardown usually happens after assertions and may be invoked automatically by the framework. However, cleanup still needs to be designed right from Arrange so you know which resources must be released.

## 4. Distinguishing Arrange from Act by Test Objective

An operation may belong to Arrange in one test yet be Act in another. The boundary depends on the behavior the test aims to prove.

For example, with a login feature:

- Order placement test: logging in may be an Arrange step to establish a valid session.
- Authentication test: entering login credentials is the main Act.
- Account lock test: preparing the account in a locked state is Arrange; submitting login credentials is Act.

Ask: **If this operation is removed, can the test still perform the target behavior?** If not, and that operation is the behavior being evaluated, it likely belongs to Act. If the operation only creates the condition for the target behavior to run, it usually belongs to Arrange.

### 4.1. Classification Example

| Operation | Login test | Order placement test |
| --- | --- | --- |
| Create account | Arrange | Arrange |
| Set account to ACTIVE | Arrange | Arrange |
| Enter email and password | Act | May be Arrange if used to log in beforehand |
| Click Log In | Act | May be Arrange |
| Add product to cart | Likely unrelated | Act if objective is adding to cart; Arrange if objective is confirming order |
| Confirm order placement | Unrelated | Act if objective is placing an order |
| Check order ID | Unrelated | Assert |

There is no rigid classification for every test. The objective and scope determine the boundary.

## 5. Designing Clear and Reproducible Arrange

Arrange needs to create a deterministic state, avoiding reliance on leftover data from previous tests.

### 5.1. Prepare Exactly What the Test Needs

A test verifying ordering two products when stock is sufficient may need:

- An ACTIVE customer.
- An ACTIVE product.
- A defined unit price.
- Initial stock of 5.
- An initially empty cart.
- No discount code applied if the test is not testing discount codes.

If the test is not testing discount codes, explicitly prepare the state without a discount code. Leaving the state dependent on old data can cause the total amount to vary across runs.

### 5.2. Do Not Over-Prepare

Too much Arrange can make tests slow and hard to understand. For example, a test for a line total calculation function does not need to create an account, call a login API, create an order, and connect to a message broker.

Only prepare data and dependencies relevant to the behavior under test. For integration or end-to-end tests, more components may be needed, but you must still state why they are necessary.

### 5.3. Fixtures and Factories

Fixtures or factories help reuse setup:

~~~python
@pytest.fixture
def active_customer():
    customer = create_customer(status="ACTIVE")
    yield customer
    delete_customer(customer.id)


@pytest.fixture
def available_product():
    product = create_product(
        status="ACTIVE",
        unit_price=100000,
        stock=5,
    )
    yield product
    delete_product(product.id)
~~~

This is illustrative pytest-style code. In real projects, cleanup needs to be scoped by owner/run ID and retain data if a failed test requires investigation.

Fixtures help reduce duplication but should not hide important state. When reading the test, the reader must know the customer is ACTIVE, the product has stock 5, and what the price is. This information can be expressed through fixture names, parameters, or short setup directly inside the test.

### 5.4. Checking Preconditions

If setup has multiple steps or uses external services, verify important conditions before Act:

~~~python
assert customer.status == "ACTIVE"
assert product.status == "ACTIVE"
assert product.stock == 5
~~~

These assertions confirm that setup created the right state. If they fail, the test should not proceed to evaluate ordering behavior. It should be classified as a setup failure or BLOCKED according to convention rather than attributing a defect to the ordering feature.

## 6. Act Should Focus on One Behavior

A good test usually has one main Act. For example:

~~~python
response = order_api.create_order(
    customer_id=customer.id,
    items=[{"sku": product.sku, "quantity": 2}],
    idempotency_key=request_id,
)
~~~

This action expresses the objective: creating an order with a specific request.

### 6.1. When Does an Act Span Multiple Lines?

Act can span multiple lines if the lines together form an inseparable behavior from the test's perspective:

- Opening a database session and committing.
- Filling out a form and clicking submit.
- Sending a request and waiting for the corresponding response.
- Publishing a message and waiting for the consumer to finish within a deadline.

What matters is that the reader can still recognize the behavior being tested.

### 6.2. Avoid Multiple Independent Behaviors in One Test

For example, a test doing all of these at once:

1. Create an account.
2. Change password.
3. Add a product.
4. Place an order.
5. Cancel the order.

If the test fails at step 5, it is unclear whether the bug is in changing the password, adding to cart, placing the order, or canceling the order. Split into separate tests by behavior, or create an end-to-end scenario with an overarching objective and clear verification points if testing an integrated flow is the requirement.

### 6.3. Act Should Not Contain Hidden Assertions

A helper named `create_order_and_verify_success` both performs the operation and asserts success internally. When used in another test, the Act/Assert boundary is hidden. It can be split:

- `create_order(...)` only performs the action and returns the response.
- `assert_order_created(...)` checks state and data.

Not every helper needs a hard split, but its name and responsibility must tell the reader what it is doing.

## 7. Asserting Across Multiple Result Levels

Assertions should focus on the necessary commitments of the test. For a successful order creation test, they can be divided into:

### 7.1. Direct Result

~~~python
assert response.status_code == 201
assert response.body["orderId"]
~~~

Verifies that the API accepts the request and returns an order ID.

### 7.2. Business State

~~~python
order = order_api.get_order(response.body["orderId"])

assert order.status == "PENDING_PAYMENT"
assert order.customer_id == customer.id
assert len(order.items) == 1
assert order.items[0].sku == product.sku
assert order.items[0].quantity == 2
~~~

Verifies that the order has the expected status and contents.

### 7.3. Relationships and Side Effects

~~~python
assert order.total == 200000
assert inventory_api.get_stock(product.sku) == 3
assert order_api.count_by_request_id(request_id) == 1
~~~

Verifies the total amount, inventory, and uniqueness by request ID.

Assertions need a clear expected source. If the system uses a stock reservation state instead of deducting stock immediately, the inventory assertion must reflect that rule.

### 7.4. Do Not Check Too Many Internal Details

Tests can become brittle if they check:

- Internal variable names.
- Call order of private methods not part of the contract.
- Intermediate object structures meaningless to users or callers.
- Frequently changing log strings.

Prefer checking observable behavior at an appropriate boundary. Internal checks are acceptable when that is the objective of a unit test or when an internal property directly relates to risk.

## 8. AAA for Negative Testing and Exceptions

Negative testing verifies that the system rejects invalid inputs or states in the right way.

For example, a customer orders quantity 0:

~~~python
def test_order_rejects_zero_quantity(active_customer, available_product):
    # Arrange
    request_id = unique_request_id()
    initial_stock = available_product.stock

    # Act
    response = order_api.create_order(
        customer_id=active_customer.id,
        items=[{"sku": available_product.sku, "quantity": 0}],
        idempotency_key=request_id,
    )

    # Assert
    assert response.status_code == 400
    assert response.body["errorCode"] == "INVALID_QUANTITY"
    assert order_api.count_by_request_id(request_id) == 0
    assert inventory_api.get_stock(available_product.sku) == initial_stock
~~~

The test has three parts:

- Arrange: prepare the customer, product, and initial stock.
- Act: send a request with `quantity=0`.
- Assert: verify the right error, no order created, and unchanged stock.

### 8.1. Checking Exceptions in Unit Tests

~~~python
def test_quantity_validator_rejects_zero():
    # Arrange
    quantity = 0

    # Act + Assert
    with pytest.raises(ValueError, match="quantity must be positive"):
        validate_quantity(quantity)
~~~

In some frameworks, Act and Assert are written together inside a context manager because the exception is the result to verify. Conceptually, you can still distinguish the prepared input, the call triggering the behavior, and the condition verifying the exception.

Do not catch all exceptions too broadly. If a test only requires "an exception occurred," a database error or unexpected programming bug can cause a false PASS. Check the exact error type or error code according to the contract.

## 9. AAA for Asynchronous Processing

With events or background tasks, Act may finish before the final state appears. Assertions need to wait for a condition with a deadline.

~~~python
def test_order_becomes_paid_after_payment_event():
    # Arrange
    order = create_order(status="PENDING_PAYMENT")
    payment_event = approved_payment_event(order.id)

    # Act
    event_bus.publish(payment_event)

    # Assert
    final_order = wait_until(
        lambda: order_api.get_order(order.id),
        predicate=lambda item: item.status == "PAID",
        timeout_seconds=30,
    )
    assert final_order.status == "PAID"
~~~

This is illustrative pseudocode. In practice, determine:

- Was the event received or only published?
- Does the correlation ID match the order?
- Is the 30-second deadline grounded in a contract or SLO?
- If the deadline expires, which traces and intermediate states does the test save?
- Does cleanup wait for the consumer to finish or handle remaining events?

Do not use `sleep(30)` and check once if conditional waiting is possible. Fixed sleeps usually make tests slow and unstable.

## 10. Given–When–Then and Its Relationship to AAA

Given–When–Then (GWT) is a way to describe scenarios in business language:

- **Given:** initial context and conditions.
- **When:** action.
- **Then:** expected result.

GWT corresponds closely to AAA:

| GWT | AAA | Meaning |
| --- | --- | --- |
| Given | Arrange | Prepare state and data. |
| When | Act | Execute the action under test. |
| Then | Assert | Verify the result. |

Example:

~~~gherkin
Scenario: Customer orders two products when stock is sufficient
  Given customer C-101 is active
  And SKU-100 is on sale with stock 5
  When customer orders 2 units of SKU-100
  Then the system creates one order
  And the order has total 200000
  And remaining stock is 3
~~~

GWT is suitable for collaborating with business stakeholders and describing acceptance criteria. AAA is commonly used to organize test code. The two complement each other: GWT expresses readable scenarios, while AAA structures the implementation.

## 11. Organizing Helpers Without Hiding AAA

Helpers reduce duplication, but if their names are too generic or hide many behaviors, tests become hard to read.

### 11.1. Descriptive Helper Names

A name like `an_active_customer_with_empty_cart()` indicates the prepared state. A name like `setup_data()` does not tell what data is created.

Similarly:

- `submit_order(...)` represents Act.
- `assert_order_contains_items(...)` represents Assert.
- `create_customer(...)` represents setup.

### 11.2. Avoid Helpers Doing Too Much

A helper like `prepare_and_place_order_and_assert_success()` combines Arrange, Act, and Assert. This may be convenient in some scenarios, but it is hard to reuse for tests checking different outcomes.

Prefer helpers with one clear responsibility. If a helper combines multiple parts because it represents a shared business operation, name and document it clearly enough so readers know its side effects.

### 11.3. Do Not Turn Tests into a Meaningless List of Helpers

The following test is hard to understand:

~~~python
def test_order():
    a()
    b()
    c()
    d()
    e()
~~~

Without knowing what the helpers do, the reader cannot tell what is Arrange, Act, and Assert. Rename them:

~~~python
def test_order():
    customer = create_active_customer()
    product = create_available_product(stock=5)

    result = submit_order(customer, product, quantity=2)

    assert_order_was_created(result)
    assert_stock_is(product, 3)
~~~

Clear names expose the structure without needing many comments.

## 12. Should a Test Check One Behavior or One Assertion?

"One test checks one thing" is a useful guideline, but should not be interpreted mechanically as "one test must have exactly one assertion."

A successful order creation test may have multiple assertions:

- Response succeeds.
- Order ID exists.
- Line items are correct.
- Total is correct.
- Stock changes appropriately.

These assertions together verify a single business behavior: placing an order successfully.

Conversely, a test verifying order placement, password change, and refund together has multiple independent objectives. When one part fails, the overall result is hard to interpret.

### 12.1. Signs a Test Should Be Split

- Assertions check unrelated behaviors.
- The test has multiple independent Acts.
- The test requires very different preconditions.
- One failing assertion renders the rest meaningless.
- The test is long and its objective is hard to tell from its name.
- The test is hard to run in isolation or hard to reproduce.

### 12.2. Signs Assertions Can Stay Together

- Multiple assertions together verify a single business outcome.
- Steps form an overarching scenario that must be tested end-to-end.
- Splitting would lose important interaction conditions.
- The test remains readable and clearly diagnosable.

Optimize for comprehension and diagnosability, not assertion count.

## 13. Where Do Teardown and Cleanup Belong?

Teardown releases resources or restores state after a test. In AAA writing, teardown is usually managed by fixtures, hooks, or a `finally` block rather than being a mandatory fourth inline section of every test.

Example:

~~~python
resource = None
try:
    # Arrange
    resource = create_test_resource()

    # Act
    result = perform_action(resource)

    # Assert
    assert result.status == "COMPLETED"
finally:
    # Teardown
    if resource is not None:
        delete_test_resource(resource.id)
~~~

Cleanup must:

- Only affect resources belonging to the test/run.
- Run even when assertions or Act fail.
- Be safe to run repeatedly when appropriate.
- Not delete evidence that must be preserved to investigate defects.
- Report cleanup errors separately without masking the primary error.

In asynchronous or multi-service systems, teardown may need to wait for processing to finish or execute compensating actions. Rolling back a transaction does not automatically undo side effects in a message broker or external service.

## 14. Anti-Patterns in Test Structure

| Anti-pattern | Problem | How to Improve |
| --- | --- | --- |
| Not distinguishing setup from main action | Unclear which operation the test is testing | Separate Arrange and Act with clear data/variables. |
| Setup performs the behavior under test | Test only checks state after behavior already occurred | Move target action to Act. |
| Overly long Arrange creating excess data | Slow, hard to understand, many dependencies | Prepare only needed data; use clearly named fixtures. |
| Act contains multiple independent behaviors | Hard to pinpoint root cause on FAIL | Split tests or define an overarching scenario. |
| Assert only checks response is not null | Misses wrong data or state | Verify status, content, state, and key side effects. |
| Expected derived from actual | Assertion is not independent | Use an oracle or reference calculation. |
| Helper hides all of AAA | Reader does not know what helper creates or mutates | Name by responsibility, return explicit data. |
| Test depends on previous test | Results vary with execution order | Self-setup preconditions or use managed fixtures. |
| No cleanup | Data accumulates and affects later tests | Design teardown alongside setup. |
| Cleanup runs before saving evidence | Loses reproducibility | Capture or retain evidence before cleanup. |
| Assertions continue after foundational failure | Cascading results are unreliable | Stop when critical preconditions are not met. |
| Async test uses fixed sleep | Slow or flaky | Wait on condition with a deadline. |

## 15. AAA Test Review Checklist

### Arrange

- [ ] Initial data and state are clearly defined.
- [ ] Important preconditions are verified.
- [ ] No leftover data from other tests is used.
- [ ] Fixtures/helpers have descriptive names and clear side effects.
- [ ] Dependencies are configured according to the test objective.

### Act

- [ ] The main action is easy to recognize.
- [ ] The action aligns with the objective and test basis.
- [ ] Multiple independent behaviors are not combined unnecessarily.
- [ ] Necessary IDs or correlations exist for traceability.

### Assert

- [ ] Expected result has a reliable oracle.
- [ ] Actual result is taken from an appropriate observation point.
- [ ] Assertions are strong enough without being overly brittle.
- [ ] Post-action side effects or states are checked when needed.
- [ ] Failure messages help identify expected and actual values.

### Teardown and Maintainability

- [ ] Cleanup only affects resources of the test/run.
- [ ] Cleanup runs even when the test fails.
- [ ] Evidence needed for investigation is saved before cleanup.
- [ ] Test runs independently and without order dependency.
- [ ] Others can understand the objective and reproduce the test.

## 16. Practice Exercises

### Exercise 1 — AAA Classification

A test has the steps: create an ACTIVE account, create a product with stock 5, send a request to order 2 products, check response 201, check the order has two products, and check remaining stock is 3. Classify each step.

**Self-check hint:** Creating the account and product belongs to Arrange; sending the request is Act; checking the response, order contents, and stock is Assert. If there is cleanup, that is teardown after the test.

### Exercise 2 — Find the Structural Flaw

A test calls helper `create_order_and_assert_success()` in the Arrange section, then only checks `order.status == "PENDING_PAYMENT"`. Why is this structure problematic?

**Self-check hint:** The helper already executed and possibly verified the order creation behavior before Act. The test does not clearly express its target operation. Separate the precondition data helper from the submit order function; place the order creation action in Act and assertions in Assert.

### Exercise 3 — One or Multiple Tests?

A test creates an order, cancels the order, changes the password, and logs in again. Propose how to split it.

**Self-check hint:** Create separate tests for placing an order, canceling an order, changing password, and logging in; each test prepares its own state. If the objective is to test the entire user journey, keep a separate end-to-end scenario with an overarching name, objective, and verification points.

### Exercise 4 — Assertions for a Negative Test

A customer sends `quantity=0`. Propose assertions to verify the system rejects it properly.

**Self-check hint:** Check status/error code per contract; no order created; stock unchanged; no order-created event or transaction published; appropriate error message without exposing sensitive data.

### Exercise 5 — AAA for Asynchronous Processing

After publishing a payment event, an order transitions from PENDING_PAYMENT to PAID within at most 30 seconds. Describe Arrange, Act, and Assert.

**Self-check hint:** Arrange creates a PENDING_PAYMENT order and an event with correlation ID; Act publishes the event; Assert waits for PAID status with a 30-second deadline, verifies the corresponding event/transaction, and ensures no duplicate effects. Clean up after saving evidence.

## Key Takeaways to Apply

Arrange creates the right initial conditions; Act performs the behavior under test; Assert compares the actual result against a justified expected result. Teardown releases resources after the test finishes and must be designed alongside setup.

A good test lets readers see data, action, and evidence in a natural sequence. Keep objectives focused, name helpers clearly, verify preconditions, check necessary side effects, and do not hide failures behind retries or cleanup. When AAA is applied consistently, tests are easier to read, reproduce, and diagnose.