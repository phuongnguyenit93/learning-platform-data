# From User Needs to Actual Product Behavior

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a user need alone is not enough to write test cases directly.
2. Translate a need into expected behavior, business rules, acceptance criteria, and testable conditions.
3. Design a test case with input data, expected results, and a way to observe actual results.
4. Distinguish **verification** (whether the product conforms to the specification) from **validation** (whether the product solves the right need).
5. Use testing evidence to detect discrepancies, log defects, and identify uncovered portions of a user need.

## 1. Why Do We Need a Bridge from Needs to Testing?

Users usually express what they want to achieve: “I need to know exactly how much I have to pay before placing an order.” The product team may turn that need into a feature displaying subtotal, shipping fee, and total amount. Developers implement the calculations; testers need to define **when the system is considered to be working correctly**.

If you start by clicking through the UI without clarifying expectations, a screen that “looks like it works” can easily be marked as passing. Yet the amounts might be wrong at boundary prices, change upon order submission, or mismatch the saved order record. Conversely, a feature may follow a requirements document to the letter and still fail to give users confidence to decide.

The end-to-end journey to keep in view:

~~~mermaid
flowchart LR
    A["User needs and context"] --> B["Desired user outcome"]
    B --> C["Clear requirements and rules"]
    C --> D["Acceptance criteria"]
    D --> E["Test conditions and test cases"]
    E --> F["Execution in a defined environment"]
    F --> G["Actual behavior and evidence"]
    G --> H{"Compare against expectation"}
    H -->|"Matches"| I["Record pass and coverage"]
    H -->|"Does not match"| J["Investigate, log defect"]
    H -->|"Expectation ambiguous"| K["Clarify requirement"]
    J --> C
    K --> C
~~~

This diagram is not a one-way process. Test results can expose both defects in the program **and** gaps in the requirements. Testers need to provide early feedback while rules are still on paper.

### Concepts Easily Confused

| Concept | Question to Answer | Example in the Ordering Flow |
| --- | --- | --- |
| **User need** | What goal is the user trying to achieve? | Knowing the final amount before confirming a purchase. |
| **Requirement** | What must the system provide? | Display subtotal, shipping fee, and total before the confirm button. |
| **Business rule** | Under what condition must the system calculate or act? | Free shipping when subtotal is 500,000 VND or more. |
| **Acceptance criterion** | By what observable sign can we agree the feature passes? | With a 500,000 VND subtotal, shipping fee displays 0 VND and total is 500,000 VND. |
| **Test condition** | Which situation or rule needs to be checked? | Subtotal right at the free-shipping threshold. |
| **Test case** | What data and steps are used, and what is expected? | Product priced at 250,000 VND, quantity 2; verify fee and total. |
| **Actual result** | How did the product actually respond? | The UI displayed a shipping fee of 30,000 VND. |

A **test case** is a tool to check a condition; a **test result** is what was observed when running that case. Having written test cases should never be treated as proof that the product has been tested.

## 2. Running Example: Calculating Order Total Before Placing an Order

Consider the checkout page of a physical-goods store in Vietnam. The customer is logged in, selects cash on delivery (COD), and wants to verify the payable amount before confirming.

**Assumptions for the example scope:** Prices are in Vietnamese Dong (VND) as integers; no tax, promo codes, or other surcharges apply; all orders considered use a single flat shipping rate; each cart line has a positive integer unit price and quantity. These assumptions ensure the exercise has a single unambiguous expected result, not default rules for every e-commerce system.

The product team agrees on these rules:

| ID | Verifiable Rule |
| --- | --- |
| R1 | **Subtotal** equals the sum of (unit price × quantity) across all valid line items. |
| R2 | If subtotal is **500,000 VND or more**, shipping fee is **0 VND**; if below 500,000 VND, shipping fee is **30,000 VND**. |
| R3 | **Total = subtotal + shipping fee**; all three values must appear on the confirmation screen before order creation. |
| R4 | Upon confirmation, if all items have sufficient stock, the system creates an order with a total matching the confirmed amount and returns an order ID. If stock is insufficient, show a clear message and **do not create an order**. |
| R5 | When the user clicks confirm repeatedly while the same submission request is still processing, the system does not create duplicate orders. |

This example highlights what must be asked before testing: Is “500,000 VND” evaluated **before or after discounts**? Does the shipping fee vary by region? Does the user see the total before confirming or only after the order is created? If a real specification does not answer these, do not silently pick one interpretation and call it the expected result.

### 2.1. From User Story to Acceptance Criteria

A way to describe the context:

> **As a** shopper, **I want** to see the full subtotal, shipping fee, and total before confirming, **so that** I know the exact amount to prepare and avoid placing an unintended order.

Turning the story into testable criteria:

**AC1 — Free shipping at threshold:**

~~~gherkin
Given the shopper has a valid cart with subtotal 500000 VND
And all items have sufficient stock
When the shopper opens the order confirmation screen
Then the system displays subtotal 500000 VND
And shipping fee 0 VND
And total 500000 VND
And the order has not yet been created
~~~

**AC2 — Reject when out of stock:**

~~~gherkin
Given the cart requests 3 units of product A but available stock is only 2
When the shopper confirms the order
Then the system informs that stock is insufficient for product A
And does not create an order
~~~

**AC3 — Prevent duplicate orders:**

~~~gherkin
Given a valid cart and no order yet from the current confirmation attempt
When the shopper clicks confirm multiple times before receiving a response
Then at most 1 order is created for that confirmation attempt
And the shopper receives the result corresponding to that order
~~~

Given–When–Then specifications do not require using a BDD tool. Their value lies in forcing the team to clarify the **initial context**, the **triggering action**, and **what must be observable**. A criterion like “the system works fast and stably” is insufficient; measurable conditions, acceptance thresholds, and target environments are needed if performance is to be tested.

### 2.2. Splitting Test Conditions and Choosing Data

It is impossible to test every total, quantity, and stock state. We select representative groups according to the rules:

- **Equivalence partitioning:** valid subtotals below 500,000 VND and valid subtotals of 500,000 VND or more.
- **Boundary values:** 499,999 VND, **500,000 VND**, and 500,001 VND to distinguish less-than, equal-to, and greater-than branches.
- **Meaningful combinations:** multiple line items, quantity greater than 1, sufficient vs. insufficient stock.
- **States and actions:** viewing total only, clicking confirm, clicking repeatedly before response.
- **Invalid data:** empty cart, quantity 0 or negative if reachable via API.

Initial test case design table:

| ID | Data or Scenario | Primary Expected Result | Rules |
| --- | --- | --- | --- |
| TC-01 | One line item, subtotal 499,999 VND; sufficient stock | Fee 30,000 VND; total 529,999 VND | R1–R3 |
| TC-02 | One line item, subtotal 500,000 VND; sufficient stock | Fee 0 VND; total 500,000 VND | R1–R3 |
| TC-03 | One line item, subtotal 500,001 VND; sufficient stock | Fee 0 VND; total 500,001 VND | R2–R3 |
| TC-04 | Unit price 250,000 VND × quantity 2; sufficient stock | Subtotal 500,000 VND; fee 0 VND; total 500,000 VND | R1–R3 |
| TC-05 | Order 3 of product A; available stock 2 | Insufficient stock message; no order created | R4 |
| TC-06 | Valid cart; repeated clicks on confirm while waiting | Only one order created; consistent order ID and total | R4–R5 |
| TC-07 | Attempt sending quantity 0 or negative via accessible entry point | Input rejected; no order created | R1 and input constraints |

TC-07 checks system resilience against invalid input; the team needs to verify exact error messages and API status codes in the UI/API contract documentation. Do not assume the app must display a specific wording or HTTP status if it has not been agreed upon.

Boundary values matter greatly: if the fee code uses the condition “subtotal **less than or equal to** 500,000 VND incurs 30,000 VND,” TC-01 and TC-03 still pass, and only TC-02 catches the discrepancy. Testing only one “small order” and one “large order” can miss defects right at the threshold.

### 2.3. A Test Case Complete Enough for Someone Else to Re-Execute

**TC-02 — Verify free shipping when subtotal is exactly 500,000 VND**

| Field | Content |
| --- | --- |
| Purpose | Verify the free-shipping threshold applies inclusively at the boundary value. |
| Preconditions | Test user logged in; product A has at least 1 unit in stock; cart has no other items; shipping config follows R2. |
| Data | Product A: price 500,000 VND, quantity 1; payment method COD. |
| Steps | (1) Add A to cart; (2) go to confirmation screen; (3) read subtotal, shipping fee, and total. |
| Expected | Subtotal 500,000 VND; fee 0 VND; total 500,000 VND; **no order created yet** before user confirms. |
| Observation point | Confirmation screen; to verify no order was created, use an authorized API or order data source. |
| Pass criteria | All checked results match expectations; no anomalies affecting this condition. |

If extending this case to test R4, add a “confirm once” step, then check the order ID, total in order details, and persisted data. **Do not** use the single observation “screen shows 500,000 VND” to conclude that the backend saved 500,000 VND: those are two different observation points.

### 2.4. Needing a Source of Truth for Correct Results (Test Oracle)

A **test oracle** is a source or principle for determining what behavior is considered correct: approved rules, acceptance criteria, API contracts, independent spreadsheets, or confirmation from a business owner. In this example, R1–R3 serve as the oracle for the calculation.

For TC-01, the tester can compute independently: 499,999 + 30,000 = **529,999 VND**. Taking the total output by the application itself as the “expected value” removes the test's ability to catch miscalculations. Also avoid writing expectation logic using the exact same code or function under test, as both could share the same bug.

For perceptual requirements like “easy-to-understand ordering flow,” an oracle cannot be just a number. It requires observing users completing tasks, checking information comprehension, or applying agreed usability criteria.

## 3. From Execution to Actual Behavior: What Is Observed?

Each test run involves at least four elements: **inputs and initial state**, **environment/version**, **expected result**, and **actual result with evidence**.

Example execution log for TC-02:

| Field | Illustrative Value |
| --- | --- |
| Version/environment | Test build 1.8.3, staging environment, Chrome browser |
| Input | Price 500,000 VND × 1, stock sufficient, COD |
| Expected | Fee 0 VND; total 500,000 VND |
| Hypothetical actual | Fee 30,000 VND; total 530,000 VND |
| Verdict | **FAIL** for TC-02; defect must be logged and investigated |
| Evidence | Screenshot of totals section, cart data, and run timestamp; request/response info if authorized |

This is an **illustrative result** for the lesson, not a bug recorded on a real product.

Commonly used reporting statuses:

- **PASS:** Observed results match all checked conditions.
- **FAIL:** Deviation from defined expectations; must record evidence and investigate.
- **BLOCKED:** Cannot execute or conclude due to missing environment, data, permissions, or required dependencies.
- **NOT RUN:** Not yet executed; must not be counted as verified.

Do not equate “clicked through all steps” with “PASS.” If an unrelated environment error prevents reaching the total screen, that may be **BLOCKED** for TC-02; meanwhile, that blocking error still needs to be reported to the appropriate team.

### 3.1. A Single Behavior Has Multiple Observation Layers

For order creation, signals can differ across layers:

| Observation Layer | What We Learn | What Cannot Yet Be Inferred |
| --- | --- | --- |
| User interface (UI) | The buyer sees the total, message, and order ID. | Does not prove the value stored in the system is correct. |
| API | Request and response, status code, returned order data. | Does not guarantee data was persisted durably or UI displays it accurately. |
| Data/order store | Number of orders created, saved total, and saved order status. | Does not guarantee the user received clear, understandable information. |
| User observation | Whether the user notices and understands the payable amount. | Does not prove all rule branches are processed accurately. |

Choose observation points matching the claim you want to make. For example, to prove R5 “no duplicate orders created,” checking only that the UI button becomes disabled is insufficient; you need to check the number of created orders or equivalent idempotency mechanism at the API/persistence layer.

### 3.2. Where Do Error, Defect, and Failure Sit?

The three terms describe different links:

1. **Error (human mistake):** A developer misunderstands or miswrites that the exact value **500,000 VND** still incurs a shipping fee.
2. **Defect (flaw in an artifact):** The condition in fee calculation code or configuration uses the wrong threshold, e.g., charging 30,000 VND when subtotal is *less than or equal to* 500,000 VND.
3. **Failure (incorrect behavior at runtime):** When TC-02 runs, the buyer actually sees a total of 530,000 VND instead of 500,000 VND.

A defect can exist without producing a failure in previously run tests; a failure can also stem from configuration, data, or a dependent system, not necessarily the piece of code currently being inspected. Reports should separate **what was observed** from **assumed root cause**.

### 3.3. Logging a Reproducible Defect

Example report based on the hypothetical result above:

> **Title:** [Checkout] Subtotal of exactly 500,000 VND is still charged 30,000 VND shipping fee  
> **Environment:** Staging, test build 1.8.3, Chrome; free-shipping threshold configured at 500,000 VND  
> **Preconditions:** Logged in; empty cart; product A priced at 500,000 VND in stock  
> **Steps to reproduce:** (1) Add 1 unit of product A; (2) open order confirmation screen  
> **Expected:** Subtotal 500,000 VND, shipping fee 0 VND, total 500,000 VND  
> **Actual:** Subtotal 500,000 VND, shipping fee 30,000 VND, total 530,000 VND  
> **Evidence:** Screenshot, timestamp, input data, and related request details  
> **Traceability links:** R2, AC1, TC-02

**Severity** describes the impact of the bug; **priority** describes the urgency in the fix schedule. Specific ratings depend on the business, frequency, affected users, and risk of erroneous orders. Do not state “wrong equals sign in code” as a fact in the report before investigating.

## 4. Verification and Validation: Two Complementary Questions

**Verification — “Are we building it right according to specifications?”**

- Check formulas, free-shipping conditions, and order-creation behavior against R1–R5.
- Inspect documents, acceptance criteria, tests at each level, and measured outcomes.
- Example: with subtotal 500,000 VND, the system shows shipping fee 0 VND as required by R2.

**Validation — “Does what was built actually help buyers accomplish their goal?”**

- Examine whether the flow helps users clearly understand the payable amount and confirm confidently.
- Observe users in realistic contexts; evaluate displayed content, information hierarchy, and interactions.
- Example: the math is right, yet the shipping fee appears only in a collapsed area hard to notice; buyers might place orders without realizing the total.

A product can **pass verification yet score poorly on validation**. The reverse can happen too: a user tries an order and feels it is “fine,” while the system still miscalculates at the 500,000 VND threshold. Both perspectives must be combined rather than substituted for one another.

## 5. Choosing Test Levels and Types by the Question to Answer

Instead of defaulting to testing every condition through UI clicks, choose the check point that produces the clearest evidence at a reasonable cost.

| Question | Suitable Test Level/Type | Example |
| --- | --- | --- |
| Is the fee function right at 499,999, 500,000, and 500,001 VND? | **Unit test**, functional testing, boundary values | Checking the shipping fee function's output with fixed inputs. |
| When placing an order, does the payment/order service use the right total? | **Integration test**, contract and data-flow checks | Sending an order creation request, comparing API and stored data. |
| What does the buyer see from cart to confirmation screen? | **System/end-to-end test** | Walking through the purchase flow and comparing amounts across screens. |
| Does the flow help buyers understand the payable amount? | **Acceptance test**, task/user observation | Test users locate the total and explain that amount. |
| After fixing the fee formula, do old branches still work? | **Regression test** | Re-running high-risk cases after the change. |
| On a slow network, does clicking repeatedly create two orders? | State, integration, and reliability testing | Introducing controlled latency; verifying order count and responses. |

**Manual testing** helps when exploring unpredictable behaviors, displayed copy, and how users understand information. **Automated testing** helps when a stable rule must run repeatedly, especially threshold and numeric checks. Automating TC-01–TC-04 at the function/API layer is usually faster and easier to diagnose than repeating everything in a browser; still maintain some end-to-end checks to catch integration defects between components.

Beyond functionality, user needs can imply **non-functional** requirements such as response time, keyboard accessibility, small-screen layout, and data safety. Only set PASS criteria once concrete acceptance limits exist; do not assume “fast” means a latency threshold invented by the tester.

## 6. Data, Environment, and Repeatability

A failure is only useful for diagnosis when others can reproduce the initial conditions closely enough:

1. **Data:** product, unit price, quantity, stock, test account, cart state, and existing orders. For TC-06, define what constitutes “the same confirmation attempt.”
2. **Configuration:** 500,000 VND threshold, 30,000 VND fee, COD method, feature flags on/off, timezone, or region when they affect rules.
3. **Versions:** app build, API version, browser/device, and environment (local, test, staging).
4. **System state:** test database, cache, order processing queues, mocked vs. real integrated services.
5. **Isolation and cleanup:** reset data before each run so TC-02 does not depend on a cart or order left over from a prior run.

Test environments need not be identical to production, but differences affecting outcomes must be documented. Avoid placing real orders or using real personal data without authorized processes. For asynchronous systems, agree on the completion condition/time to inspect order counts; reading data too early can lead to false conclusions.

## 7. Requirements Traceability and Risk-Based Coverage Evaluation

A long list of test cases does not prove user needs have been thoroughly tested. **Traceability** from goals to evidence is required, along with visibility into what has not been executed.

| Need/Risk | Rule/Criterion | Test Cases | Required Evidence |
| --- | --- | --- | --- |
| Know exact total before buying | R1–R3, AC1 | TC-01–TC-04 | All three values on screen and verified arithmetic. |
| Cannot order out-of-stock items | R4, AC2 | TC-05 | Error message and confirmation that no order was created. |
| No duplicate orders from repeated clicks | R5, AC3 | TC-06 | API responses and corresponding order record count. |
| Reject invalid quantities | R1, input constraints | TC-07 | Rejection response, no order created. |
| Users clearly understand costs | Original user need | Acceptance check/user observation | Users accurately identify the amount and explain the shipping fee. |

Coverage review should ask: Which critical rules lack test cases? Which cases are written but not yet run? Which branches were checked only in the UI without checking persisted order state? Have slow-network or mid-flow data-change scenarios been considered?

**Risk-based prioritization** typically considers both likelihood and impact. Miscalculating money or creating duplicate orders has direct financial impact, so it needs early focus. A minor alignment glitch in delivery copy may be less urgent, though its potential to mislead users still warrants attention. No “100% of test cases executed” figure automatically proves overall quality: that number does not reflect scenarios never thought of.

## 8. Common Thinking Traps When Linking Needs to Testing

| Practice Leading to Gaps | Improvement |
| --- | --- |
| Checking only “clicking the button responds” | Specify business effect: total amount, whether order was created, post-action state. |
| Picking only happy-path data | Add valid/invalid partitions, boundary values, and risky state transitions. |
| Treating vague descriptions as PASS criteria | Discuss to establish clear rules, examples, and observable signs. |
| Taking the app's output as the expected value | Calculate independently from requirements/acceptance criteria and check the oracle source. |
| Seeing UI right and assuming whole system is right | Add API/data observation points when conclusions involve the backend. |
| Counting test cases without considering needs | Build a traceability table, assess risk, and highlight coverage gaps. |
| Immediately blaming developers for every failure | Record evidence, reproduce, and verify requirements, environment, and data before concluding root cause. |

## 9. Practice Exercises

**Exercise 1 — Clarifying requirements.** The product team adds: “Customers get free shipping for large enough orders.” Identify at least three points that need clarification before testing, and write one acceptance criterion for the threshold value.

**Self-check hint:** Need to know the exact threshold, whether “order value” is subtotal or post-discount total, and applicable regions/shipping methods. Once agreed on “subtotal from 500,000 VND, nationwide,” criterion: given a valid cart with subtotal exactly 500,000 VND, opening the confirmation screen must show shipping fee 0 VND.

**Exercise 2 — Designing test data.** For R2, write three cases representing two equivalence partitions and the boundary point; calculate the total when subtotals are 499,999 VND, 500,000 VND, and 500,001 VND.

**Reference answer:** Totals are **529,999 VND**, **500,000 VND**, and **500,001 VND** respectively. The 500,000 VND case is especially important because it distinguishes “from threshold and up” from “greater than threshold.”

**Exercise 3 — Evaluating evidence.** After running TC-06, the screen shows a single order ID. Can we conclude R5 passes? What else must be observed?

**Self-check hint:** Not yet sufficient. The UI might display one ID while the backend recorded multiple orders. Check the actual number of created orders via API or order data store, and correlate those records with the single confirmation attempt.

## Takeaways to Apply

An explainable testing chain always answers: **What does the user need? → Which rule represents that need? → Which scenarios test it? → What is expected? → What actually happened? → What evidence supports the verdict?**

When every link is clear, testers both uncover technical discrepancies and help the product team understand whether the feature truly serves user goals. This is the foundation for designing test cases, selecting test levels, reporting defects, and prioritizing coverage by risk in upcoming lessons.
