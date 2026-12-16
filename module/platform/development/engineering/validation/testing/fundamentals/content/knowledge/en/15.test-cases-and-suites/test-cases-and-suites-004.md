# Input Data and Execution Steps

## Learning Objectives

After this lesson, learners can:

1. Distinguish input data, preconditions, execution steps, and expected results in a test case.
2. Select representative data using equivalence partitioning, boundary values, decision tables, and state transitions.
3. Identify valid data, invalid data, missing data, duplicate data, and special-state data.
4. Write execution steps that are clear, repeatable, and detailed enough for others to reproduce.
5. Control data independence, reproducibility, privacy, and post-run cleanup.
6. Organize data and execution steps to support manual testing, automated testing, and maintainable test suites.

## 1. What Must a Test Case State About Inputs and Actions?

A test case describes a test objective along with the conditions needed to execute and evaluate that objective. Two parts that often determine reproducibility are **test input/data** and **execution steps (test steps)**.

For example, an online store lets customers add products to a cart and place orders. The statement "Verify customer can buy product" is not enough to run:

- Which product is selected? What is the price? Is it in stock?
- Is the customer logged in? Is the account locked?
- Is the purchase quantity 1, 0, or exceeding stock?
- Is the promo code valid?
- In what sequence must the tester act?
- After the actions, which total amount, order, stock count, or message needs to be observed?

If data is not specified, each person may pick a different product and a different account. If steps are vague, each person may act in a different sequence. When results differ, the team struggles to tell whether the cause lies in the product, the data, or the execution method.

A test case can be expressed using the structure:

| Component | Question to Answer | Example |
| --- | --- | --- |
| Objective | Which behavior do we want to verify? | Customer can order product when stock is sufficient. |
| Test basis | Which requirement or rule is the expectation based on? | Rule that order quantity must not exceed stock. |
| Preconditions | What state is required before starting? | Customer is logged in; product is active and has 5 units in stock. |
| Input data | Which specific values are used? | SKU-100, quantity=2, customer=C-101. |
| Steps | What must the tester or script do? | Open product, enter quantity, add to cart, confirm order. |
| Expected result | What must be observed? | Order is created with 2 items; stock decreases by exactly 2. |
| Evidence | Where is the proof obtained? | Order ID, API response, and stock state. |

Not every case needs many steps or many data fields. A unit test may only need one input value and one assertion. An end-to-end case may need accounts, data, devices, actions across multiple screens, and state checks across multiple systems. The level of detail must match the test objective and level.

## 2. Distinguishing Input Data, Preconditions, and Expected Results

These three concepts often appear together but serve different roles.

### 2.1. Test Input Data

Input data are the values supplied to the system or component during testing. They can include:

- User-entered data: name, email, quantity, dates, promo codes.
- Request data: path, query parameters, headers, body, or messages.
- System-selected data: products, accounts, orders, records.
- Environment data: timezone, configuration, feature flags, thresholds, or simulated time.
- Pre-staged state data: stock, balance, permissions, order status.

An input value should be recorded with full format and units. For example, **price=100000** does not state currency unit, data type, or rounding rules. Writing "100,000 VND, stored in whole VND units, integer type" is clearer if that is the system's contract.

### 2.2. Preconditions

Preconditions describe the state required before executing the case. For example:

- Customer C-101 is logged in.
- SKU-100 is allowed for sale.
- Initial stock is 5 units.
- Cart does not contain SKU-100 yet.
- No other process alters stock while preparing the case.

Preconditions can be created by input data or by a setup step. However, not every condition is a value entered directly during the action. Having 5 units in stock may be a state established in the test database, whereas **quantity=2** is the value submitted by the user.

### 2.3. Expected Result

The expected result is the behavior or state to be achieved after execution. It must be derived from requirements, rules, or an agreed reference source, not taken arbitrarily from the software's current output.

For example:

- Request is accepted.
- Order has exactly two units of SKU-100.
- Stock decreases from 5 to 3.
- System returns a unique order ID.
- A second order is not created when the same request is resent.

A good test case clearly distinguishes **input** from **expectation**. Do not write "enter quantity 2 and the system must display 2" without specifying whether the number 2 represents cart quantity, remaining stock, or ordered quantity.

## 3. Running Scenario: Ordering Products Online

We use a hypothetical store for practice. The rules below are confirmed assumptions for the example, not universal policies for every store.

| Code | Business Rule |
| --- | --- |
| BR-01 | Quantity per order line item is an integer from 1 to 5. |
| BR-02 | Customers can only order products in ACTIVE status with sufficient stock at order confirmation time. |
| BR-03 | Subtotal equals unit price times quantity per line item, summed across line items; shipping fee and discount are calculated per separate published rules. |
| BR-04 | If a promo code is valid and eligible, the system applies the exact discount amount; invalid or expired codes are not applied. |
| BR-05 | Upon successful ordering, the system creates exactly one order with consistent line items, total amount, and order ID. |
| BR-06 | Resending the same order request with the same request_id does not create duplicate orders. |

A test case can focus on one rule, or combine several rules when the objective requires verifying interactions. Avoid putting too many unrelated objectives into the same case because upon FAIL it becomes hard to identify which part is wrong.

### 3.1. Sample Dataset

| Identifier | Attribute | Pre-Run Value |
| --- | --- | --- |
| C-101 | Customer account | ACTIVE, logged in |
| SKU-100 | Unit price | 100,000 VND |
| SKU-100 | Stock | 5 units |
| SKU-100 | Status | ACTIVE |
| SKU-200 | Unit price | 250,000 VND |
| SKU-200 | Stock | 0 units |
| SKU-200 | Status | ACTIVE |
| SKU-300 | Unit price | 80,000 VND |
| SKU-300 | Stock | 10 units |
| SKU-300 | Status | INACTIVE |
| SAVE10 | Promo code rule | 10% off when cart reaches at least 200,000 VND |

In the example, unit prices and stock are pulled from an authoritative test data source. Before each run, the tester must verify these values; do not assume data remains unchanged after a previous execution.

## 4. Selecting Data Using Equivalence Partitioning

Equivalence partitioning divides the input domain into groups where values within the same group are expected to be processed similarly. Testers pick one or a few representative values from each group rather than trying every value.

### 4.1. Partitioning Product Quantity

Per BR-01, valid quantities are integers from 1 to 5.

| Partition | Data Examples | Expectation |
| --- | --- | --- |
| Valid | 1, 2, 4 | Accept if other conditions are met. |
| Valid at upper limit | 5 | Accept if stock is sufficient. |
| Invalid: zero | 0 | Reject. |
| Invalid: negative | -1 | Reject. |
| Invalid: exceeds limit | 6 | Reject. |
| Invalid: wrong type | "two", 2.5, null | Reject or report validation error per contract. |

There is no need to test every integer from 1 to 5 if the objective is solely verifying the basic partition. However, boundary values must be added because defects often cluster around limits.

### 4.2. Partitioning Product Status

| Partition | Data | Expectation |
| --- | --- | --- |
| Active, in stock | SKU-100 | Can order if other conditions are valid. |
| Active, out of stock | SKU-200 | Reject due to insufficient stock. |
| Discontinued, physical stock remains | SKU-300 | Reject due to INACTIVE status. |
| Non-existent | SKU not in catalog | Return not-found error per contract. |

Stock quantity and product status are two different conditions. A product may have stock yet not be allowed for sale; an active product can still be out of stock. Do not merge these two partitions into one "cannot order" group if you need to identify the exact processing branch.

### 4.3. When Is Equivalence Partitioning Insufficient?

Equivalence partitioning is useful when many values share the same handling, but can miss:

- Bugs right at the threshold.
- Bugs from interactions between two fields.
- Bugs when state changes between read and write.
- Bugs from duplicate submissions or concurrent processing.
- Formatting bugs dependent on locale, timezone, or units.

Combining partitioning with boundary values, decision tables, and state transition testing creates a dataset with stronger discriminating power.

## 5. Selecting Data Using Boundary Value Analysis

Boundary value analysis focuses on values at, immediately below, and immediately above limits. For BR-01, values to watch:

| Position | Quantity | Expectation |
| --- | ---: | --- |
| Just below lower limit | 0 | Reject |
| Lower limit | 1 | Accept if stock suffices |
| Interior value | 3 | Accept if stock suffices |
| Upper limit | 5 | Accept if stock suffices |
| Just above upper limit | 6 | Reject |

For stock, if 5 units remain:

- Order 4: may succeed, 1 left.
- Order 5: may succeed, 0 left.
- Order 6: must reject.

Here there are two different limits: the maximum quantity limit per BR-01 is 5 and the current stock quantity. Ordering 6 units violates both; if you want to isolate the stock rule bug, use a quantity valid per BR-01 yet greater than stock, such as stock 2 and order 3.

### 5.1. Monetary Boundaries

If code SAVE10 requires a minimum cart of 200,000 VND:

| Cart Value | Expectation |
| ---: | --- |
| 199,999 VND | Not eligible for promo code |
| 200,000 VND | Eligible |
| 200,001 VND | Eligible |

Currency unit, rounding method, and discount calculation order must be specified. For instance, 10% off line subtotal before shipping can differ from 10% off after adding shipping. If requirements are unclear, ask the rule owner rather than picking a calculation yourself.

## 6. Combining Conditions Using Decision Tables

When outcomes depend on multiple conditions simultaneously, decision tables help identify key combinations.

Example applying SAVE10:

| Condition | Case A | Case B | Case C | Case D |
| --- | --- | --- | --- | --- |
| Promo code exists | Yes | Yes | No | Yes |
| Promo code is valid/active | Yes | Yes | Don't care | No |
| Cart value reaches 200,000 VND | Yes | No | Don't care | Yes |
| Outcome | Apply 10% off | Not applied due to threshold unmet | Report invalid code | Not applied due to expired code |

Each column can become one test case or one dataset in a parameterized test case. Decision tables help avoid writing duplicate cases and uncover overlapping condition scenarios.

There is no need to list every combination if the number of conditions is large. Prioritize combinations with business significance and high risk; pairwise or other combinatorial techniques can be used when reducing volume while still covering parameter interactions.

## 7. State Data and State Transitions

Not all data is a single scalar value. Many cases depend on an object's state before and after an action.

Example order lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: confirm order
    PENDING_PAYMENT --> PAID: payment succeeds
    PENDING_PAYMENT --> CANCELLED: cancel or expire
    PAID --> FULFILLED: delivery completed
    PAID --> REFUNDED: refund
~~~

When testing state transitions, record:

- Initial state.
- Action triggering the transition.
- Conditions for allowance or rejection.
- Expected final state.
- Related data effects.

For example, you cannot test "cancel a paid order" simply by entering any arbitrary order ID. You must prepare an order in the PAID state, with payment details and valid cancellation conditions per the rules.

### 7.1. State Table for Order Data

| Initial State | Action | Expected State | Notes |
| --- | --- | --- | --- |
| DRAFT | Confirm order | PENDING_PAYMENT | Create order ID and payment details. |
| PENDING_PAYMENT | Payment succeeds | PAID | Update status once. |
| PENDING_PAYMENT | Payment expires | CANCELLED | Release inventory hold per rule. |
| PAID | Resend payment request with same ID | PAID | Do not create duplicate transaction/order. |
| CANCELLED | Late payment | Per confirmed reconciliation policy | Must be clearly defined, do not guess. |

A suite must check both valid and invalid actions. For instance, if an order is CANCELLED, is transitioning back to PAID allowed? The answer must come from business rules, not from the test author's guesswork.

## 8. Combined Data and Prioritization

In practice, defects can emerge when multiple fields interact together:

- Valid quantity but insufficient stock.
- Valid promo code but cart below threshold.
- Valid account but product discontinued.
- Product in stock when page opens but out of stock before confirmation.
- Request sent twice due to user clicking button or network timeout.

As parameter count grows, full combinations can explode. With 4 parameters having 5 values each, full combinations equal \(5^4 = 625\). With 7 parameters having 4 values each, combinations equal \(4^7 = 16,384\).

Running every combination is unnecessary. You can:

1. Exclude combinations impossible per rules.
2. Pick high-risk or high-impact combinations.
3. Use pairwise testing to cover every pair of values when multi-parameter interaction matters.
4. Use decision tables for rules with clear branches.
5. Use exploratory testing to find unusual combinations missing from the list.

Pairwise does not guarantee finding bugs that only appear when three or more conditions combine. If a high-risk rule depends on multiple parameters simultaneously, create a dedicated case for that combination.

## 9. Writing Clear Execution Steps

Execution steps (test steps) describe actions in sequence so others can repeat them. A step should:

- Start with a concrete action.
- Specify the target object, screen, or API operated on.
- State the data to use if not already specified in the inputs section.
- Avoid packing unrelated actions into the same step.
- Include intermediate checkpoints when states between steps matter.

### 9.1. Overly Vague Steps and How to Rewrite Them

| Poor Writing | Why Hard to Reproduce | Clearer Writing |
| --- | --- | --- |
| Open page and place order. | Unknown which page, account, data, and actions. | Log in as C-101; open SKU-100 page; enter quantity 2; select Add to Cart. |
| Check cart. | Does not state what conditions to observe. | Verify cart has one SKU-100 line, quantity 2, and subtotal 200,000 VND. |
| Pay as usual. | "As usual" depends on the executor. | Select sandbox method TEST_CARD_APPROVED and confirm payment per environment guide. |
| Check data. | Does not specify data source or which fields. | Look up order by returned ID; compare customerId, sku, quantity, total, and status. |

### 9.2. Keep Step Count Appropriate

There is no need to describe every mouse click if an automated tool or human can perform a single clear action. Conversely, do not collapse an entire long process into one step "complete purchase".

The level of detail depends on:

- Whether the executor is familiar with the system.
- Whether the case requires reproducing exact timing or sequence.
- Whether each step has its own observation point.
- Whether the case is for manual testing, automation, or training documentation.
- The risk if a step is interpreted differently.

### 9.3. Separating Action from Verification

In a test case, separate actions from checks:

1. **Action:** enter SKU-100 and quantity 2.
2. **Verification:** cart displays the right SKU and quantity=2.
3. **Action:** confirm order.
4. **Verification:** response returns order ID; stored data has exactly one order.

If a case has no verification points, it may only be an operational script rather than a complete test verification.

## 10. Complete Test Case Example

**TC-ORD-01 — Order succeeds when stock is sufficient**

| Field | Content |
| --- | --- |
| Objective | Verify customer can order 2 active products when stock is sufficient. |
| Related rules | BR-01, BR-02, BR-03, BR-05. |
| Preconditions | C-101 ACTIVE and logged in; SKU-100 ACTIVE; initial stock 5; C-101's cart has no SKU-100; no promo code applied; shipping fee for this scenario is 0. |
| Input data | customer=C-101; sku=SKU-100; quantity=2; unit price=100,000 VND; discount=none; shippingFee=0; request_id=REQ-ORD-001. |
| Step 1 | Log in as C-101 and open SKU-100 page. |
| Step 1 result | Page shows SKU-100 is active and orderable. |
| Step 2 | Enter quantity=2 and add to cart. |
| Step 2 result | Cart has exactly one SKU-100 line, quantity=2, subtotal 200,000 VND. |
| Step 3 | Confirm order using request_id=REQ-ORD-001. |
| Step 3 result | System returns a unique order ID and appropriate status per order flow. |
| Step 4 | Look up order and stock state from an authorized data source. |
| Step 4 result | Order has exactly one SKU-100 line, quantity=2; total accurate; stock remaining is 3. |
| Evidence | Run ID, request ID, order ID, cart screenshot, secret-masked API response, and before/after stock state. |
| PASS criterion | All expected results match and preconditions were verified. |

### 10.1. Counter-Case: Quantity Exceeds Stock

**TC-ORD-02 — Reject when stock is insufficient**

| Field | Content |
| --- | --- |
| Objective | Verify system does not confirm an order when requested quantity exceeds stock. |
| Preconditions | C-101 ACTIVE; SKU-100 ACTIVE; stock set to 2; cart does not contain SKU-100. |
| Data | sku=SKU-100; quantity=3; request_id=REQ-ORD-002. |
| Step 1 | Log in as C-101 and open SKU-100. |
| Step 2 | Enter quantity=3 and submit order request. |
| Expected result | Request is rejected due to insufficient stock; no order is confirmed; stock remains 2. |
| Observation points | API/UI response, order list, and stock quantity after action. |

TC-ORD-02 uses quantity 3, which is valid per BR-01 but exceeds stock of 2. This choice isolates the stock rule better than entering quantity 6, which simultaneously violates the maximum quantity limit.

## 11. Data for Manual vs. Automated Testing

### 11.1. Manual Testing

For manual testing, data and steps need to be readable, easy to prepare, and observable. Testers should:

- Clearly record accounts, products, and pre-run states.
- Use data with easily recognizable names or codes.
- Avoid relying on a record created by someone else without checking it.
- Record timestamp, device, and configuration when they affect outcomes.
- Have reset instructions or ways to pick fresh data for subsequent runs.

### 11.2. Automated Testing

For automated testing, data should:

- Be creatable via factories, fixtures, or API setup.
- Have unique identifiers per run or be isolated per test.
- Be independent of execution order.
- Have appropriate cleanup or rollback.
- Avoid unrecorded random values.
- Have assertions based on independent expected results.

Pseudocode example:

~~~python
def test_order_two_items_when_stock_is_available():
    customer = create_customer(status="ACTIVE")
    product = create_product(
        sku="SKU-100",
        price=100000,
        stock=5,
        status="ACTIVE",
    )

    response = place_order(
        customer_id=customer.id,
        items=[{"sku": product.sku, "quantity": 2}],
        request_id="REQ-ORD-001",
    )

    assert response.status_code == 201
    order = get_order(response.json()["orderId"])
    assert order.items == [{"sku": "SKU-100", "quantity": 2}]
    assert order.total == 200000
    assert get_stock("SKU-100") == 3
~~~

This is illustrative pseudocode; function names, frameworks, and data access methods must be adapted per project. In parallel test runs, fixed request IDs and SKUs can cause collisions if multiple runs share data. In such cases, generate identifiers per run or use isolated fixtures while logging generated values for investigation.

### 11.3. Avoiding Inter-Test Dependencies

An anti-pattern is:

- TC-01 creates customer C-101.
- TC-02 assumes TC-01 already created the customer.
- TC-03 assumes TC-02 already added the product to the cart.

If TC-01 is skipped or fails, subsequent cases fail too even though their features may work fine. Each case should prepare its own preconditions or use explicitly managed fixtures/setup. If a test sequence needs to share state, describe it as an ordered scenario with recovery mechanisms.

## 12. Data Management, Security, and Reproducibility

### 12.1. Test Data Is Not Arbitrary Data

Test data must align with the objective, have usage authorization, and pose no risk to real people or real systems.

- Prefer synthetic or mock data.
- Never use real passwords, tokens, cookies, or secret keys in test cases.
- Do not include unnecessary personal data in screenshots, logs, or reports.
- If anonymized data must be used, verify that anonymization preserves the properties under test.
- Never send real emails, SMS, payment transactions, or notifications from test environments without control mechanisms.

### 12.2. Cleanup and Restoration

After running, determine which data needs to be:

- Deleted via approved APIs or fixtures.
- Cancelled (orders), restored (stock), or transitioned back to initial state.
- Retained as evidence for defects.
- Retained for a defined retention period for investigation.

Do not delete defect-related data before saving necessary evidence. For relational data, clean up in safe order and procedure; do not delete a record currently used by another case.

### 12.3. Reproducibility

A case is reproducible when someone else can recreate:

- The same required version and configuration.
- The same initial data state.
- The same inputs and action sequence.
- The same time or load conditions when relevant.
- The same expected result source.

Not every system can completely reproduce a random or distributed event. In that case, log the seed, request ID, trace ID, timestamp, configuration, and observable factors to aid investigation.

## 13. Organizing Data for a Test Suite

### 13.1. Test Data Fixtures

A fixture is a prepared dataset or state for one or more test cases. For example:

- Fixture `available_product`: ACTIVE product, price 100,000 VND, stock 5.
- Fixture `out_of_stock_product`: ACTIVE product, stock 0.
- Fixture `inactive_product`: INACTIVE product, physical stock remains.
- Fixture `eligible_customer`: ACTIVE customer, verified.

Fixtures need descriptive names, usage scope, and reset methods. Avoid letting fixtures hide too much state, making tests hard for users to understand.

### 13.2. Parameterized Tests

When the same operation needs checking across multiple values, a parameterized test can be used:

~~~python
import pytest

@pytest.mark.parametrize(
    "quantity, expected_status",
    [
        (0, 400),
        (1, 201),
        (5, 201),
        (6, 400),
    ],
)
def test_order_quantity_boundaries(quantity, expected_status):
    response = submit_order(quantity=quantity)
    assert response.status_code == expected_status
~~~

This is an illustrative example. To check stock, the fixture must ensure enough items exist for valid values; otherwise, `quantity=5` may fail due to out-of-stock rather than the quantity rule. Separate conditions so results reflect only the objective under test.

### 13.3. Data Identifiers and Lifecycles

A test suite may have long-lived data and per-run generated data:

| Data Type | Example | Management Method |
| --- | --- | --- |
| Reference data | Product catalog, delivery types | Has owner, version, and update procedure. |
| Shared fixtures | Test accounts with basic permissions | Prevent tests from altering state uncontrollably. |
| Per-test data | Orders, carts, request IDs | Created before or during setup, tagged with test/run ID. |
| Generated data | Order IDs, transaction IDs | Captured from results, stored in logs and evidence. |
| Defect data | Records reproducing defects | Isolated, protected, and cleaned up by decision. |

If multiple tests run in parallel, shared data can create race conditions. Use worker/run namespaces, lock resources only when truly needed, or create dedicated data for each test.

## 14. Common Mistakes When Designing Inputs and Steps

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Not specifying concrete data | Runners pick arbitrary data, yielding inconsistent results. | State values, formats, units, and identifiers. |
| Confusing input data with preconditions | Unclear which state must be prepared vs. which values are entered. | Separate initial state from action inputs. |
| Only using valid data | Misses rejection and validation branches. | Add invalid, missing, boundary, and special-state data. |
| One case tests too many rules | Hard to find root cause on FAIL. | Split objectives or list independent assertions clearly. |
| Steps say "do as usual" | Cannot be reproduced consistently. | Write concrete actions and verification points. |
| Not checking initial state | Results polluted by stale data. | Verify preconditions before running. |
| Test data depends on prior case | FAILS when run alone or becomes order-dependent. | Use independent setup/fixtures and reset. |
| Using real data or secrets | Risk of data exposure or triggering real transactions. | Use synthetic data, test credentials, and data masking. |
| Checking UI messages only | Does not prove business state persisted properly. | Pick appropriate observation points at API/data/logs. |
| Cleaning up before saving evidence | Loses ability to investigate defects. | Save evidence first, clean up afterwards per procedure. |

## 15. Practice Exercises

### Exercise 1 — Separating Input and Precondition

A test case requires customer C-101 to order 2 units of SKU-100 when stock has 5. List at least three preconditions and three input data items.

**Self-check hint:** Preconditions: C-101 ACTIVE and logged in; SKU-100 ACTIVE; initial stock 5; cart does not contain SKU-100. Input data: customerId=C-101; sku=SKU-100; quantity=2; unique request ID for the run.

### Exercise 2 — Selecting Boundary Values

BR-01 allows quantities from 1 to 5. Select values to test boundaries and state expectations.

**Self-check hint:** 0 is rejected; 1 is accepted if stock suffices; 2 or 3 is an interior value; 5 is accepted if stock suffices; 6 is rejected. You can add -1, 2.5, strings, and null to test type validation.

### Exercise 3 — Isolating Root Cause

SKU-100 has stock 2. You want to test that the system rejects due to out-of-stock. Should you send quantity=6 or quantity=3? Why?

**Self-check hint:** Choose quantity=3. This value is valid per BR-01 yet exceeds stock of 2, thereby testing BR-02. Quantity=6 simultaneously violates the quantity limit, leaving the rejection cause unisolated.

### Exercise 4 — Rewriting Steps

Rewrite the step "Log in and buy product as usual" into reproducible steps for TC-ORD-01.

**Self-check hint:** Log in as C-101; open SKU-100; verify product is ACTIVE; enter quantity=2; add to cart; verify one line item and subtotal; submit order request with a defined request ID; save order ID; look up order and stock to compare.

### Exercise 5 — Data Independence

TC-02 only PASSES if TC-01 ran beforehand and created the account. How would you improve the test suite?

**Self-check hint:** Create the account in TC-02's own setup/fixture or use independently managed data; verify state before running; each test can run standalone and in any order. If there is a state-dependent scenario, bundle it into one flow with setup/teardown and document the dependency explicitly.

## Key Takeaways to Apply

A reproducible test case must clearly describe **initial state, input data, ordered actions, and expected results**. Select data purposefully using partitioning, boundary values, decision tables, and state transitions; use values sufficient to isolate the rule under test.

Keep data independent, safe, and recoverable; write steps specific enough without redundant clicks; clearly record observation points and evidence. When inputs and steps are well designed, others can re-run the case, understand results, and integrate it into a maintainable test suite.
