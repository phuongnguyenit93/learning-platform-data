# Choosing Clear Inputs, Actions, and Expected Results

In **VALIDATION_TESTING_TEST_DESIGN**, a test case must be described clearly enough for others to prepare the right data, perform the right actions, and evaluate results consistently. The three core elements are **inputs**, **actions**, and **expected results**. If any element is missing, the test may become irreproducible, fail to trigger the right rule, or fail to yield a reliable pass/fail verdict.

Inputs define what data and context the system receives. Actions describe the events or operations that trigger the behavior under test. Expected results specify what must be observed after the action. All three elements must connect to the test objective, source requirements, and initial conditions.

After this lesson, learners will be able to:

- Select input data aligned with the test objective and rule under verification.
- Distinguish preconditions, input data, actions, and postconditions.
- Write clear, sequential, and reproducible execution steps.
- Describe specific, observable, and well-grounded expected results.
- Verify primary outputs as well as states, stored data, and important side effects.
- Complete a test case so others can execute and trace it.

## 1. Basic Structure of a Test Case

A test case typically consists of the following components:

| Component | Role | Question to Answer |
|---|---|---|
| Test ID and name | Uniquely identifies the case and behavior under test | Which behavior does this test verify? |
| Objective and source | Explains why the test is needed and links to requirement/risk | Why test this and where is the basis? |
| Preconditions | Establishes the state required before starting | What state must the system be in? |
| Input data | Supplies values and related data | Which concrete data is used? |
| Actions | Describes sequential steps or events | What must be done to trigger the behavior? |
| Expected result | States outcomes and effects to verify | What must be true after the action? |
| Postconditions and cleanup | Defines post-test state and how to return the environment to an appropriate state | Which data should be kept or cleaned up? |

Not every project uses these exact field names. However, a test case must preserve enough information to reproduce, execute, evaluate, and trace.

### Distinguishing Preconditions from Input Data

These two parts are related but not identical:

- **Precondition:** a state or condition that already exists before the test begins, such as an active account or an order in Awaiting Payment status.
- **Input data:** values supplied or used during the action under test, such as an entered password, order quantity, or transaction ID in a notification.

Example when testing a refund:

- Precondition: transaction is paid and not yet refunded; tester uses an account with appropriate permissions.
- Input data: transaction ID and requested refund amount.
- Action: submit the refund request.
- Expected result: request is processed according to policy, and status and refunded amount are recorded accurately.

Distinguishing them clarifies which data must be created beforehand and which data is exercised during testing.

## 2. Selecting Inputs Based on the Test Objective

Inputs must trigger the condition the test intends to verify. Do not choose data simply because it is convenient or makes the scenario pass.

### Identifying Influencing Data Fields

From requirements and business rules, list:

- Required and optional fields.
- Data types, formats, units, and precision.
- Valid and invalid value domains.
- Default values, empty values, and missing data.
- Relationships between fields.
- Roles, states, configurations, and timing that can affect outcomes.

For example, when testing shipping fees, inputs may include destination address, zone, weight, dimensions, shipping method, and customer tier. Changing only weight while keeping other factors constant isolates the effect of weight. Changing multiple factors simultaneously makes it hard to tell which condition caused the outcome change.

### Choosing Representative Values

When a data domain contains many values, choose representative values for each equivalence partition. Values within the same partition are expected to be handled by the same rule.

For example, for an order quantity that must be a positive integer:

| Data Partition | Input Example | Purpose |
|---|---:|---|
| Valid | 1, 5, 20 | Verify positive values within limits |
| Invalid (zero) | 0 | Verify rule requiring quantity greater than 0 |
| Invalid (negative) | -1 | Verify rejection of negative quantity |
| Invalid (wrong type) | "five" | Verify non-integer input handling |
| Over limit | 101 if limit is 100 | Verify maximum limit |

There is no need to test every integer if values in one partition are treated identically. However, there must be a clear basis for identifying partitions and selecting representatives.

### Choosing Boundary Values

Defects often appear at the edges of a valid domain. If the limit is 1 to 100, key values include 0, 1, 2, 99, 100, and 101.

| Position | Value | Expectation if Valid Range Is 1–100 |
|---|---:|---|
| Just below lower bound | 0 | Reject |
| At lower bound | 1 | Accept |
| Just above lower bound | 2 | Accept |
| Just below upper bound | 99 | Accept |
| At upper bound | 100 | Accept |
| Just above upper bound | 101 | Reject |

For dates, times, currency, percentages, or decimals, determine the smallest unit and rounding rule before choosing near-boundary values.

### Testing Condition Combinations

When outcomes depend on multiple fields, choose inputs using decision tables or combination rules. For instance, refund eligibility may depend on role, transaction status, and refund window. One test changing only the role while keeping other conditions valid isolates permission checks; other combinations must be selected to verify interactions.

Do not create random combinations untethered from business conditions. Every input set should have a clear objective: verifying a partition, a boundary, a condition combination, or a risk.

## 3. Making Input Data Clear and Reproducible

Reproducible input needs concrete values, units, and data sources. Phrases like "a valid customer," "a large amount," or "a recent date" are usually insufficient for consistent execution.

### Recording Values and Units

Examples:

- Good: **subtotal = 650000 VND**, **shippingFee = 30000 VND**.
- Unclear: **subtotal = 650000**, because currency unit is unknown.
- Good: **createdAt = 2026-12-10T09:00:00+07:00**.
- Unclear: **createdAt = this morning**, because it depends on execution date and time zone.

For decimals, timestamps, currency, and measurements, record format, precision, and time zone if relevant.

### Using Identifiable Data

Inside a test case, you can reference fixture IDs or prepared datasets:

| Data ID | Description | Key Value or State |
|---|---|---|
| CUST-GOLD-01 | Gold-tier customer | Active account, Gold tier |
| ORDER-PENDING-01 | Order awaiting payment | Status Awaiting Payment, no successful transaction |
| ITEM-STOCK-01 | Product with one unit left | Available quantity equals 1 |

If reference IDs are used, corresponding documentation or fixtures must be managed and accessible. Avoid real personal data unless necessary; prefer synthetic or properly anonymized and approved data.

### Controlling Time- and Environment-Dependent Data

A test's outcome may vary by date, time zone, configuration, service version, or external data. Explicitly state these factors in preconditions or test configuration.

For example, testing an expired promo code requires knowing the expiration timestamp and the time at which the system evaluates it. Without fixing test time or specifying the time zone, the exact same test may pass at one time and fail at another.

### Keeping Unrelated Factors Constant

When the goal is testing one variable, hold other variables steady. This reduces noise and enables causal conclusions.

For instance, to verify that shipping fees do not enter the discount base, create two cases differing only in shipping fee while keeping membership tier and merchandise value identical. The discount amount must remain unchanged per the rule.

## 4. Writing Clear and Sequential Actions

Actions (test steps) describe precisely what the tester or system performs to trigger the behavior. Each step should use a specific verb and clearly name the target object.

Example:

1. Open order DH-100 in Awaiting Payment status.
2. Send a payment success notification with transaction ID GD-100.
3. Query the status of order DH-100.
4. Check the count of successful transaction records for GD-100.

These steps have a clear sequence and produce verifiable evidence.

### One Step Should Have One Primary Action

Avoid bundling unrelated actions into one step:

- Poor: "Log in, create order, pay, open history, and check refund."
- Better: split each action into its own step, or divide into separate test cases by objective.

Splitting steps helps pinpoint failure locations and supports rerunning from an appropriate step.

### Explicitly State Targets and Action Values

Do not write "enter data" without specifying which data. Do not write "update status" without stating the target status.

Examples:

- Unclear: "Enter quantity."
- Clear: "Enter order quantity 101 for product ITEM-01 whose maximum limit is 100."
- Unclear: "Send request."
- Clear: "Send a refund request of 200,000 VND for transaction TX-100."

### Separate Actions from Expected Results

Execution steps describe what is done; expected results describe what the system must produce. Do not mix the two:

~~~text
Step: Send a refund request of 200,000 VND for transaction TX-100.
Expected: System creates a 200,000 VND refund request and updates status per policy.
~~~

Do not write "Click refund and system completes successfully" inside the action section, as that embeds the conclusion inside the execution step.

### Specify the Appropriate Execution Method

If verifying business behavior, actions can be described at a business level. If verifying APIs, protocols, or UI, specify the endpoint, method, payload, or UI interaction when that is part of the objective.

API contract test example:

~~~text
1. Send POST /orders with payload quantity = 101.
2. Record HTTP status and response body.
~~~

Business behavior test example:

~~~text
1. Customer submits an order for 101 units when the allowed limit is 100.
~~~

The level of detail must match the test layer, avoiding coupling all business tests to UI layouts or internal function names.

## 5. Writing Evaluable Expected Results

Expected results describe the outcomes the system must produce. Results must be clear, observable, and grounded in confirmed requirements, rules, or oracles.

### Avoiding Vague Expectations

| Vague Expected Result | Verifiable Expected Result |
|---|---|
| Order created successfully | A new order is created with Awaiting Payment status and a non-empty order ID |
| Payment failed | Order does not transition to Confirmed and no successful payment record exists |
| Price calculated correctly | Total payable is 615,000 VND based on the stated components |
| User not allowed | API returns rejection per contract; approval data remains unchanged |
| System works normally | Response time does not exceed the defined threshold under the specified load |

Words like "success," "failure," "correct," or "normal" only carry meaning when paired with observable criteria.

### Checking Multiple Outcome Layers

A single action can produce multiple effects requiring verification:

1. **Direct output:** return value, status code, message content.
2. **Business state:** which status an order, transaction, or record transitions into.
3. **Stored data:** which records are created, which fields change, and which data must remain unchanged.
4. **Events and integrations:** which messages are emitted, emission count, and related identifiers.
5. **Resources:** inventory, quota, or balance reserved, consumed, or released.
6. **Forbidden effects:** no duplicate records created, no double charging, no unauthorized permissions granted.

Not every test needs to check every layer. Select the layers directly tied to the test's objective and risk.

### Stating Cardinality and Uniqueness

If a requirement specifies creating only one record, the expected result must verify the count equals one. Checking merely that "the record exists" fails to catch duplicate creation.

If a requirement states data must not change upon rejection, compare before-and-after data or inspect relevant fields for invariance. Do not infer data invariance solely from an error response code.

### Expectations for Timing and Asynchronous Processing

If there are timing requirements, state the threshold and measurement conditions. If the system processes asynchronously, specify the terminal state, wait timeout, and how completion is observed.

Avoid arbitrary wait durations. For example, if a requirement specifies processing within 5 seconds maximum, the test must measure under the stated environment and load with clear start/end markers.

## 6. Complete Example: Order Pricing Calculation

Suppose the following rules are confirmed:

- Gold customers receive a 10% discount on merchandise value.
- Shipping fees do not enter the discount base.
- Maximum discount is 100,000 VND.
- Silver tier does not receive the Gold member discount.

### Test Case: Gold Discount Applied to Merchandise Value

~~~text
Test ID: TC-DIS-01
Name: Promotion - Calculate 10% discount on merchandise value for Gold customer

Objective:
Verify the discount is calculated on merchandise value, excludes
shipping fees, and respects the maximum cap.

Source:
BR-DISCOUNT-01, BR-DISCOUNT-02

Preconditions:
- Customer CUST-GOLD-01 is active and holds Gold tier.
- Cart is eligible for checkout.

Input data:
- Merchandise value: 650,000 VND
- Shipping fee: 30,000 VND
- Discount rate: 10%
- Maximum discount: 100,000 VND

Actions:
1. Log in as customer CUST-GOLD-01.
2. Open the cart with merchandise value 650,000 VND.
3. Select the shipping method costing 30,000 VND.
4. Request the system to calculate and display the total.

Expected result:
- Discount calculation base is 650,000 VND.
- Member discount is 65,000 VND.
- Shipping fee is 30,000 VND and is not discounted.
- Total payable is 615,000 VND.

Postconditions:
- No order or payment transaction is created if the action is only viewing the total.
~~~

Expected values are computed independently from the rules: 650,000 × 10% = 65,000; total payable = 650,000 + 30,000 - 65,000 = 615,000 VND. The test does not call the product's own pricing function to generate expected results.

### Additional Test Cases Around Boundaries

| Test ID | Key Inputs | Action | Expected Result |
|---|---|---|---|
| TC-DIS-02 | Gold; merchandise 999,990 VND; shipping 0 VND | Calculate total | Discount 99,999 VND; total payable 899,991 VND |
| TC-DIS-03 | Gold; merchandise 1,000,000 VND; shipping 0 VND | Calculate total | Discount capped at exact 100,000 VND; total payable 900,000 VND |
| TC-DIS-04 | Gold; merchandise 1,000,010 VND; shipping 0 VND | Calculate total | Discount does not exceed 100,000 VND; total payable 900,010 VND |
| TC-DIS-05 | Silver; merchandise 500,000 VND; shipping 30,000 VND | Calculate total | No Gold member discount; total payable 530,000 VND |

The values 999,990, 1,000,000, and 1,000,010 VND verify just below, right at, and just above the threshold where the 10% discount reaches 100,000 VND. These calculations produce no fractional VND units, so they do not depend on unstated rounding rules.

## 7. Example: Testing Invalid Input Data

Suppose order quantity must be an integer from 1 to 100. An upper-boundary test case can be written as:

~~~text
Test ID: TC-QTY-06
Name: Ordering - Reject quantity exceeding maximum limit

Objective:
Verify the system rejects quantities greater than 100 for a line item.

Preconditions:
- Product ITEM-01 is available for ordering.
- Inventory is sufficient so it does not interfere with the quantity limit check.

Input data:
- Product: ITEM-01
- Quantity: 101

Actions:
1. Open the shopping cart.
2. Add ITEM-01 with quantity 101.
3. Submit cart update request.

Expected result:
- System rejects quantity 101 per the limit rule.
- Cart does not record quantity 101.
- No order is created from the invalid request.
- User receives a message indicating the allowed limit.
~~~

The preconditions specify sufficient stock so the test isolates the quantity limit. If stock were only 10, the system might reject for out-of-stock before checking the quantity limit, preventing the test from proving the targeted rule.

## 8. Example: Verifying State Transitions and Post-Action Effects

When testing state transitions, record initial state, triggering event, and expected state. If an action is rejected, also specify which data must remain unchanged.

~~~text
Test ID: TC-PAY-04
Name: Payment - Keep order in pending status when transaction is declined

Objective:
Verify a payment decline does not confirm the order and does not
record a successful transaction.

Preconditions:
- Order DH-200 is in Awaiting Payment status.
- No successful transaction exists for DH-200.
- Test provider is configured to return a declined result.

Input data:
- Order ID: DH-200
- Transaction ID: GD-200
- Provider result: Declined

Actions:
1. Submit payment request for DH-200.
2. Receive declined response for GD-200.
3. Query order status and transaction records.

Expected result:
- DH-200 does not transition to Confirmed or Paid.
- No successful payment record exists for GD-200.
- Declined result is persisted or returned per integration contract.
- No payment confirmation notification is emitted.
~~~

If policy mandates releasing reserved stock when payment is declined, add that expectation. If policy is unstated, log a clarification question instead of inventing expectations.

## 9. Common Mistakes When Writing Inputs, Actions, and Expected Results

| Mistake | Consequence | How to Improve |
|---|---|---|
| Input says "valid data" | Scenario cannot be reproduced | Specify concrete values, types, units, and data IDs |
| Omitting initial state | Results depend on leftover data from prior runs | State preconditions and setup method |
| Changing multiple unrelated variables | Hard to identify cause of outcome | Hold other variables steady or explain combination goal |
| Steps combine multiple actions | Hard to pinpoint failure point | Split into ordered steps with clear verbs |
| Actions omit target object | Executor may pick wrong data | Specify ID, field, and value to act upon |
| Expected only says "success" | No pass/fail criteria | State concrete values, states, and effects |
| Checking only response, ignoring stored data | May miss duplicate transactions or bad updates | Check outcome layers relevant to the objective |
| Using unstable environment data | Flaky pass/fail results | Use fixtures, snapshots, or controlled data |
| Deriving expected from the algorithm under test | Shared bugs stay hidden | Use an independent confirmed oracle |
| Missing postconditions or cleanup | Subsequent tests affected by prior test | Record state restoration or data isolation |

## 10. Reusable Test Case Template

Use the following template to standardize writing:

~~~text
Test ID:
Test name:
Objective:
Requirement / Rule / Risk ID:
Priority:

Preconditions:
-

Input data:
- Field / object name:
- Value:
- Type / unit / format:
- Source or Data ID:

Actions:
1.
2.
3.

Expected result:
- Output:
- State:
- Stored data:
- Events / integrations:
- Forbidden side effects:

Postconditions:
Data cleanup:
Environment / version:
Notes / assumptions:
~~~

Not every test case needs every line filled out. Omit irrelevant fields, but never omit essential information needed for reproduction and evaluation.

## 11. Reviewing a Test Case Before Execution

Before adding a test to the suite, review in order:

1. **Objective:** is the behavior under test clear and linked to a source?
2. **Preconditions:** is initial state sufficient and establishable?
3. **Input:** is data concrete, valid for the objective, and sufficient to trigger the condition?
4. **Actions:** are steps ordered, executable, and free of embedded expected conclusions?
5. **Expected:** are outcomes concrete, observable, and backed by a reliable oracle?
6. **Side effects:** do state, data, events, or forbidden effects need checking?
7. **Reproducibility:** can someone else rerun under the documented conditions?
8. **Cleanup:** does the test leave behind data or state affecting other tests?
9. **Traceability:** can outcomes trace back to requirements, rules, and risks?

If requirements are missing or expected results are unclear, halt finalizing the verdict for that case and log clarification questions. A seemingly detailed test case built on unapproved assumptions can still lead to wrong conclusions.

## 12. Checklist Before Finalizing a Test Case

- [ ] Test ID, name, and objective clearly define the behavior under test.
- [ ] Source requirement, rule, or risk is linked.
- [ ] Preconditions describe the state required before execution.
- [ ] Inputs specify concrete values, types, units, and formats where needed.
- [ ] Data is selected to test appropriate partitions, boundaries, or condition combinations.
- [ ] Unrelated factors are held constant or explained.
- [ ] Actions are ordered and use specific verbs.
- [ ] Each step clearly names the target object and action to perform.
- [ ] Expected result is observable and independently grounded.
- [ ] State, stored data, and key side effects are verified.
- [ ] Forbidden effects are explicitly stated where relevant.
- [ ] Postconditions and cleanup do not impact other tests.
- [ ] Someone else can reproduce the test from documented information.

## Conclusion

A clear test case connects input data, actions, and expected results under a single test objective. Inputs must accurately represent the condition, actions must be sequential, and expectations must have observable criteria. When paired with preconditions, postconditions, and traceability, the test case can be executed consistently, analyzed upon failure, and maintained as requirements evolve.
