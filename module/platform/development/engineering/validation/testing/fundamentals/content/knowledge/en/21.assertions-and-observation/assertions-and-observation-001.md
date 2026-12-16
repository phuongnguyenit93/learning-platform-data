# What Is an Assertion and Its Relationship to Expected Results

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what an assertion is and distinguish an assertion from test input, action, actual result, and expected result.
2. Explain the role of the test oracle in determining the expected result.
3. Choose appropriate assertions to verify values, states, data relationships, exceptions, and side effects.
4. Write clear assertions with helpful failure messages and avoid checks that are too weak or too strict.
5. Reliably observe synchronous results, asynchronous results, and final states.
6. Analyze failed assertions and distinguish product defects from test, data, or environment issues.
7. Design test evidence that is readable, reproducible, and supports defect investigation.

## 1. What Is an Assertion?

A test case must perform several tasks: prepare data, execute an action, observe the system, and decide whether the result meets expectations. An **assertion** is a check that evaluates whether a condition expected to be true actually holds at a specific point in a test. If the condition is false, the assertion fails and the test is typically marked FAIL.

For example, suppose a customer orders two items. The test sends an order placement request, receives an order ID, and needs to verify:

- The response has a success status code per the contract.
- The returned order ID is non-empty.
- The order is saved with the correct customer and two items.
- The total amount matches the pricing rules.
- Inventory changes according to policy.

Each of these conditions can be expressed by one or more assertions. Assertions turn expectations into explicit, executable or verifiable checks.

Simple example:

~~~python
expected_total = 200000
actual_total = order.total

assert actual_total == expected_total
~~~

If the actual total equals 200,000, the assertion passes (PASS). Otherwise, the assertion fails (FAIL), and the test signals that the observed result does not match expectations.

An assertion does not decide on its own what is right. The test author must determine expectations from requirements, rules, contracts, or a reliable oracle. An assertion checking the wrong expected result can still turn green or red, yet fail to produce a trustworthy quality conclusion.

## 2. Distinguishing Assertion from Expected Result and Actual Result

These three concepts are closely related but not synonymous.

| Concept | Meaning | Example |
| --- | --- | --- |
| Expected result | Behavior or state expected according to the test basis/oracle. | The order has a total of 200,000 VND. |
| Actual result | Behavior or state observed after execution. | The API returns a total of 220,000 VND. |
| Assertion | The check comparing the actual result against the expected result or a defined property. | Verify that `order.total` equals 200,000. |

### 2.1. Expected Results Must Be Grounded

Expected results should be derived from:

- Confirmed requirements or acceptance criteria.
- Current business rules and policies.
- API contracts, schemas, or protocols.
- Independent calculations or reference models.
- Clearly defined invariants and relationships.
- Benchmark datasets or structured domain-expert criteria.

Do not use the current output of the system itself as the sole source for defining expected results. If the implementation is buggy, that approach can repeat the same discrepancy in the test.

### 2.2. Actual Results Must Be Observed from an Appropriate Source

Actual results can come from:

- A function's return value.
- An HTTP response or message.
- State on the user interface.
- A record persisted in the database.
- An event emitted or received.
- Logs, metrics, traces, or the state of a dependent service.

Choose the observation point according to what needs to be proven. If the goal is to verify that an order is durably persisted, merely looking at an "Order placed successfully" message on the UI may not be enough. You need to inspect the order state via a query API or an authorized data source.

### 2.3. Assertions Connect Expectations to Evidence

~~~mermaid
flowchart TD
    A["Requirements / rules / contracts"] --> B["Test oracle"]
    B --> C["Expected result"]
    D["Test execution"] --> E["Actual result"]
    C --> F["Assertion"]
    E --> F
    F --> G{"Does the condition hold?"}
    G -->|"Yes"| H["Assertion PASS"]
    G -->|"No"| I["Assertion FAIL and record evidence"]
~~~

The diagram illustrates the role of an assertion: it checks the actual result against a grounded expectation. If the oracle or data is wrong, an assertion can still produce an incorrect conclusion. Therefore, assertion quality depends on the quality of the test basis, the data, and the observation point.

## 3. Running Scenario: Testing Online Ordering

We use a hypothetical store with confirmed rules for our examples:

| ID | Rule |
| --- | --- |
| BR-01 | A product must be in ACTIVE status to be ordered. |
| BR-02 | Order quantity must be an integer from 1 to 5 and must not exceed available inventory. |
| BR-03 | The merchandise subtotal equals the sum of unit price multiplied by quantity for each line item. |
| BR-04 | When an order is placed successfully, the system generates a unique order ID. |
| BR-05 | Resending a request with the same idempotency key does not create a duplicate order. |
| BR-06 | Inventory is reduced only by the quantity confirmed for reservation or fulfillment according to the defined workflow. |

Suppose the test prepares:

- Customer C-101 is ACTIVE and logged in.
- SKU-100 is ACTIVE.
- Unit price is 100,000 VND.
- Initial inventory is 5.
- No discount code is applied and the shipping fee is 0.
- The customer orders two units.

Expected result:

- The system accepts the request.
- An order ID is returned.
- The order contains SKU-100 with quantity 2.
- The merchandise subtotal is 200,000 VND.
- Remaining inventory is 3 according to the illustrative rule.

The actual result is retrieved from the response and persisted state. Assertions compare each required condition.

## 4. Common Types of Assertions

### 4.1. Equality and Inequality Assertions

Check whether a value equals or differs from an expected value:

~~~python
assert response.status_code == 201
assert order.total == 200000
assert order.customer_id != ""
~~~

Use these when the result can be determined exactly, such as status codes, quantities, category codes, or totals calculated independently.

Do not use exact equality comparisons for data with valid tolerances or variation, such as floating-point numbers, processing times, or randomly generated identifiers.

### 4.2. Boolean Assertions

Check a Boolean condition:

~~~python
assert order.is_confirmed
assert inventory.available_quantity >= 0
assert customer.is_active is True
~~~

Assertions should express meaningful conditions. A generic assertion such as checking that a variable exists can be too weak if the goal is to verify business state.

### 4.3. Collection Assertions

Check element count, presence of elements, absence of unexpected elements, or sets of values:

~~~python
assert len(order.items) == 1
assert order.items[0].sku == "SKU-100"
assert {item.sku for item in order.items} == {"SKU-100"}
~~~

Determine whether order matters. If the contract does not guarantee ordering, positional list comparison can cause false FAILs. When only set membership matters, compare as sets or normalize ordering.

### 4.4. Relational Assertions

Sometimes you need to verify relationships among multiple values rather than a fixed value:

~~~python
assert order.total == order.subtotal + order.shipping_fee - order.discount
assert inventory_after == inventory_before - reserved_quantity
~~~

Relationships must originate from business rules. For example, inventory may decrease upon reservation or upon shipment depending on the model; do not apply a formula unless the business rules specify when the update occurs.

### 4.5. Exception and Error Assertions

A test may expect the system to reject input or raise an exception per contract:

~~~python
with pytest.raises(ValueError):
    calculate_quantity(0)
~~~

Do not merely check that "an exception was raised" if error type and semantics matter. An unexpected connection error could cause a test to false-PASS if the test only checks for any exception.

You can additionally check:

- Exception type.
- Error code.
- Data state after the error.
- No unwanted side effects were created.
- The message does not leak sensitive data.

### 4.6. Side-Effect Assertions

An operation may return the right response yet produce unintended effects. For instance, an order-creation API returns 201 but creates two records or emits two events. In such cases, verify:

- Number of records created.
- Number of events emitted.
- Number of calls to dependent services.
- Inventory or account balance after the operation.
- No out-of-scope notifications or transactions were sent.

Side-effect assertions are especially critical for payments, reservations, inventory, and non-repeatable operations.

## 5. Assertions at Different Observation Points

A test may verify multiple layers, but you must understand what each assertion proves.

| Observation Point | Example Assertion | What Is Proven |
| --- | --- | --- |
| Function return value | Fee calculation result equals 30,000 | Function logic returns the expected value for the chosen input. |
| HTTP response | Status 201 and body contains `orderId` | The API returns a response conforming to the contract. |
| User interface | Displays order ID and total | The user sees the expected information. |
| Persisted state | Order has one line item with the right quantity | Business data is recorded according to the observation source. |
| Event/message | One `OrderCreated` event exists with the right `orderId` | The event is emitted according to the contract. |
| Dependent service | Inventory reserves exactly two units | The effect on the dependency was executed properly. |

Not every test needs to access every layer. Choose observation points reliable enough for the objective, avoiding unnecessary internal checks that make tests brittle or coupled to implementation details.

### 5.1. Checking the Response Does Not Necessarily Prove Data Was Saved

An API may return 201 and an `orderId` before durable persistence completes. If the requirement is that the order must be saved, query it back via the API or an appropriate data source after the transaction completes.

Conversely, querying the database directly in every test can couple tests to internal schemas. Prefer supported observable interfaces and only use internal queries when the test objective or scope requires them.

### 5.2. Checking the UI Does Not Necessarily Prove Business State

The UI may display a success message from a local response even if the backend has not finished processing. If a test only checks text, it can miss persisted state and side effects. Determine which assertions suffice for user-experience goals and which are required for business correctness.

## 6. Writing Good Assertions: Clear, Meaningful, and Strong Enough

A good assertion should:

- Check a specific expectation.
- Use a grounded expected result.
- Observe the right object at the right time.
- Include a message that helps understand failure conditions.
- Avoid depending on unnecessary implementation details.
- Avoid being overly permissive of wrong results.
- Avoid hardcoding values allowed to vary.

### 6.1. Overly Weak Assertions

~~~python
assert response is not None
~~~

If the goal is to create an order successfully, checking that `response` is not `None` is insufficient. The response could be an error, an empty body, or wrong data. Check status, order ID, and relevant business fields.

### 6.2. Overly Strict Assertions

~~~python
assert response.json()["orderId"] == "ORD-000001"
~~~

If order IDs are generated uniquely, the concrete value may vary across runs. Assertions should check that the ID is present, has the right type/format, and can be queried, unless a test fixture intentionally fixes the ID.

### 6.3. Assertions with Helpful Messages

~~~python
assert order.total == expected_total, (
    f"Total mismatch for order {order.id}: "
    f"expected {expected_total}, got {order.total}"
)
~~~

Messages should include the necessary test/run identifiers and expected/actual values, without logging passwords, tokens, card details, or unnecessary personal data.

### 6.4. One Assertion or Multiple Assertions?

There is no rigid rule that each test may contain only one assertion. A test can verify multiple facets of the same objective. For example, a successful order-placement test can verify order ID, line items, total, and inventory.

However:

- Grouped assertions should be logically related to the test's objective.
- If an assertion fails, error information should indicate which condition failed.
- Do not bundle multiple independent objectives into one long test that makes investigation difficult.
- If the framework stops at the first assertion, consider splitting tests or using controlled soft assertions.

## 7. Hard Assertions and Soft Assertions

A **hard assertion** stops the test at the failed assertion. This fits when subsequent steps depend on the current condition or continuing would cause cascading errors.

A **soft assertion** records multiple assertion failures and summarizes them after the test completes. This is useful when checking a group of independent fields on the same response or page.

For example, a profile page might verify display name, email, and account status. If the name is wrong, the other two fields can still be checked.

Do not use soft assertions when:

- Subsequent steps depend on data validated by the earlier assertion.
- Continuing could cause dangerous actions or side effects.
- The test is in an unsafe state.
- An initial failure renders all subsequent results meaningless.

Whichever type is used, the final report must specify which assertions passed or failed. Never swallow exceptions or record only a generic message stating that the test failed.

## 8. Assertions for Data with Tolerance and Variation

### 8.1. Floating-Point Numbers and Rounding Error

Floating-point arithmetic can introduce representation errors. Instead of exact equality, use tolerance when allowed by requirements:

~~~python
assert abs(actual_ratio - expected_ratio) <= 0.000001
~~~

The tolerance threshold must be based on required precision. Do not arbitrarily choose a wide threshold just to make tests pass. For currency, prefer integer minor units or decimals with clear rounding rules over `float`.

### 8.2. Time

Response times or timestamps can vary. Assertions should check acceptable bounds:

~~~python
assert started_at <= completed_at
assert elapsed_seconds <= allowed_deadline
~~~

If requirements specify a maximum duration, the expected result is a deadline rather than a fixed response time. Use appropriate clocks, consistent timezones, and account for clock skew in distributed systems.

### 8.3. Non-Deterministic Ordering

If an API does not guarantee element order, check the set of elements or each element's properties rather than comparing the whole list positionally.

If order has business significance—such as search ranking—there must be a ranking oracle or sorting rule. Do not ignore order if it is part of the contract.

### 8.4. Probabilistic Results

For recommendation systems or machine learning models, a single run may not have a unique answer. Assertions may verify:

- Results belong to a valid domain.
- No prohibited items are included.
- Scores lie within a defined range.
- Metrics on an evaluation dataset meet approved thresholds.
- Relationships or invariants across multiple runs are maintained.

Thresholds must be defined beforehand. Do not choose thresholds after seeing results just to make tests pass.

## 9. Assertions in Asynchronous Systems

With queues, events, webhooks, or background processing, results may not appear immediately after an action. An immediate assertion can false-FAIL if checked too early.

### 9.1. Waiting for a Condition with a Deadline

Instead of sleeping for a fixed duration and checking once, wait for the expected condition with a bounded deadline:

~~~python
deadline = monotonic() + 30
actual_status = None

while monotonic() < deadline:
    actual_status = get_order_status(order_id)
    if actual_status == "PAID":
        break
    sleep(0.5)

assert actual_status == "PAID", (
    f"Order {order_id} did not reach PAID before deadline"
)
~~~

This is illustrative code. In a project, use the framework's wait/poll mechanism if available. The deadline should derive from SLAs or acceptable processing times; do not set it too long to mask slowness, nor too short to cause flaky tests.

### 9.2. Distinguishing Intermediate States from Final States

An order may pass through `PENDING_PAYMENT` before becoming `PAID`. If a test expects `PAID` immediately while the contract allows asynchronous processing, the assertion must wait for the final state within the deadline.

However, if the intermediate state exceeds the committed timeframe, the test must record a timeout. Do not wait indefinitely just because the system might eventually finish.

### 9.3. Assertions on Events and Duplicate Effects

For events, you can verify:

- Was the event emitted within the time limit?
- Are event type and schema correct?
- Do correlation ID and entity ID match?
- Is there exactly one business effect when a message is redelivered?
- Does the consumer handle processing idempotently?

An assertion that merely checks "event seen" is insufficient if the goal is to guarantee no duplicate effects. Check the corresponding record counts or final state.

## 10. Assertions for Errors and Unsuccessful States

Negative tests must check not only that the system rejects an action, but also how it rejects it.

For example, a customer orders quantity 0:

~~~python
response = place_order(quantity=0)

assert response.status_code == 400
assert response.json()["errorCode"] == "INVALID_QUANTITY"
assert count_orders_for_request(request_id) == 0
~~~

These three assertions verify:

1. Response code per contract.
2. Stable, meaningful error code.
3. No order was created as an erroneous side effect.

If you only check status 400, the system could return an unrelated error and the test would still pass. If you only check the error message text, wording changes across locales can make the test brittle. Prefer stable error codes or contracted fields.

### 10.1. Do Not Check for Just Any Exception

~~~python
with pytest.raises(Exception):
    place_order(quantity=0)
~~~

This assertion is too broad. The test can pass due to a database error, network error, or programming bug rather than the system rejecting an invalid quantity.

Check the specific exception type or error code and verify that state after the operation was not improperly modified.

## 11. Analyzing Assertion Failures

A failed assertion is a signal that warrants investigation. Before filing a defect, verify:

1. Do the expected results come from the right source and version?
2. Were inputs and preconditions prepared accurately?
3. Was the actual result retrieved from the right source at the right time?
4. Are the environment and build within scope?
5. Does the assertion check the right semantics, units, and state?
6. Is there valid variation, asynchronous processing, or clock skew?
7. Does the issue belong to the product, test harness, data, or external dependency?

### 11.1. Common Causes

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Expected 200,000, actual 220,000 | Wrong pricing logic or wrong expected value | Recalculate independently per policy; check fees/discounts and inputs. |
| Order not found immediately after response | Async processing or failed write | Wait up to deadline; inspect traces and persisted state. |
| API returns 400 instead of 409 | Contract or test data mismatch | Check version specification and request payload. |
| List order differs | Order is not guaranteed | Check contract and compare as sets if appropriate. |
| Test occasionally times out | Load, race condition, network, or slow product | Compare logs, metrics, traces, and runs. |
| String assertion fails | Locale or message wording changed | Check error code and stable semantics. |

### 11.2. Record Actual Results Before Interpreting

Record:

- Expected value or condition.
- Observed actual value or state.
- Test ID and run ID.
- Request/correlation ID.
- Build and configuration.
- Timestamp, observation source, and evidence.

Avoid writing only "expected is wrong" or "API error." Investigators need concrete data to reproduce and determine root cause.

## 12. Assertions and Test Quality

A test suite can achieve high code coverage yet have weak assertions. For example, tests execute every branch of a function but only check that the function throws no exception. If the output is wrong without appropriate assertions, the tests still pass.

### 12.1. Assertion Strength

You can evaluate assertion quality through questions such as:

- If the implementation returns the wrong result, will the test detect it?
- If an important field is missing, will the test fail?
- If a side effect happens twice, will the test detect it?
- If an error is mishandled while returning a success status code, will the test detect it?
- If input data is ignored, will the test detect it?

### 12.2. Mutation Testing

Mutation testing introduces small, deliberate changes in code, for example:

- Flipping `>` to `>=`.
- Replacing `+` with `-`.
- Removing an error-handling branch.
- Changing a return value.

If tests still pass when a mutation alters important behavior, assertions or data may not be strong enough. Mutation testing does not prove every defect will be caught, but it signals how well a test suite distinguishes right code from wrong code.

### 12.3. Coverage and Assertions Measure Different Things

| Metric / Perspective | What It Tells You |
| --- | --- |
| Statement/branch coverage | Which code structures were executed. |
| Assertion | Which result conditions were checked. |
| Mutation score | Proportion of mutations detected by tests within the measured scope. |
| Requirement coverage | Which requirements have corresponding tests or evidence. |

Do not use one metric as a substitute for the others. The goal is for tests both to exercise important logic and to verify outcomes with reliable oracles.

## 13. Assertion Anti-Patterns

| Anti-Pattern | Problem | How to Improve |
| --- | --- | --- |
| Checking only that response is non-null | Does not verify content or correct state | Verify status, key fields, and semantics. |
| Expected derived from the implementation itself | Oracle may repeat the same defect | Use an independent source or calculation. |
| Comparing volatile message strings | Tests break across locales or copy edits | Use stable error codes/fields. |
| Comparing dynamically generated IDs against hardcoded values | Tests fail even when the system works | Check format, uniqueness, and queryability. |
| Exact equality on floats | Representation error causes false failures | Use requirement-based tolerance or decimal types. |
| Checking events too early | Flaky due to asynchrony | Wait for conditions with a bounded deadline. |
| Checking response only, ignoring side effects | Duplicate records or transactions may occur | Verify related state and side effects. |
| Catching any exception | Test may pass due to unrelated errors | Verify specific error type and error code. |
| Assertions without messages | Hard to tell which value failed | Record expected, actual, and relevant IDs. |
| Soft assertions after foundational failures | Subsequent results are meaningless | Stop when critical preconditions fail. |
| Not checking data after negative tests | System may create side effects despite returning an error | Verify state was not improperly altered. |

## 14. Checklist for Writing Assertions and Observations

### Before Writing Assertions

- [ ] Test objective and test basis are identified.
- [ ] Expected results have a clear oracle and version.
- [ ] Appropriate sources for actual results are identified.
- [ ] Values, states, and side effects to check are distinguished.

### While Writing Assertions

- [ ] Assertions express specific, meaningful conditions.
- [ ] Expected and actual share the same units, data types, and scope.
- [ ] Dynamic values are verified by appropriate format or relationships.
- [ ] Ordering is checked only when guaranteed.
- [ ] Negative tests verify both the error and post-error state.
- [ ] Assertions have helpful messages without leaking sensitive data.
- [ ] Hard/soft assertions are chosen based on safe continuation.

### During Test Execution

- [ ] Observations occur at the right time and within deadlines.
- [ ] For async processing, wait on conditions instead of fixed sleeps.
- [ ] Record actual results, run IDs, and evidence.
- [ ] Do not ignore or erase FAIL results during reruns.
- [ ] When an assertion fails, inspect the oracle, data, environment, and test harness as well.

## 15. Practice Exercises

### Exercise 1 — Distinguish Expected, Actual, and Assertion

Policy states that an order with two items priced at 100,000 VND each has no fees or discounts. The API returns a total of 220,000 VND. Identify the expected result, actual result, and assertion.

**Self-check hint:** Expected is 200,000 VND per independent calculation; actual is 220,000 VND from the API/saved order; the assertion checks that actual equals expected. If data and policy are right, the assertion FAILS.

### Exercise 2 — Choose Sufficiently Strong Assertions

An order-creation test only checks that the response is non-empty. List at least three additional assertions to verify successful order placement.

**Self-check hint:** Check status per contract; verify `orderId` format and queryability; verify the order has the right customer and line items; verify total amount; verify inventory changed properly; verify only one order was created.

### Exercise 3 — Assertions for Negative Tests

A customer sends `quantity=0`. Besides checking HTTP 400, what else needs to be verified?

**Self-check hint:** Error code must be `INVALID_QUANTITY` per contract; no order created; inventory unchanged; no `OrderCreated` event or payment transaction emitted; response does not leak sensitive information.

### Exercise 4 — Handling Asynchronous Assertions

After submitting a payment request, the order does not transition to `PAID` immediately. A test fails after a fixed 1-second sleep. How should this be improved?

**Self-check hint:** Determine a deadline per contract/SLA; poll status with a reasonable interval; record trace/correlation ID; if the deadline is exceeded, report FAIL or INCONCLUSIVE depending on observability and objective—do not wait indefinitely. Check events and final state.

### Exercise 5 — Analyzing Overly Strict Assertions

A test requires `orderId` to equal `ORD-000001`. Each run generates a different ID. The test keeps failing even though orders are created properly. Fix the assertion.

**Self-check hint:** Check that `orderId` is non-empty, matches the expected format, is unique within the required scope, and can be used to retrieve the right order. Only assert a fixed ID if a fixture or contract genuinely guarantees that exact value.

## Key Takeaways

Assertions turn expectations into executable checks. Expected results must rest on reliable oracles; actual results must come from appropriate observation points; assertions must compare what genuinely needs to be proven. Check values, states, relationships, and side effects according to your objective, using tolerances or deadlines when data has legitimate variation.

A test that runs through code without checking results can produce coverage without quality evidence. Write clear, sufficiently strong assertions with helpful messages; on failure, record expected, actual, data, and context to distinguish product defects from test or environment issues.
