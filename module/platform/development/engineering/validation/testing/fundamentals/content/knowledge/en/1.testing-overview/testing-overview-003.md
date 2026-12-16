# Mental Model: Object, Conditions, Actions, Observations, and Verdict

A good test does not start with “where do I click?”—it starts with “which behavior am I checking, under what conditions, and what evidence allows a conclusion?” If you merely interact with the software and see a screen that “looks right,” it is easy to miss bugs in data, state, integrations, or boundary cases. Conversely, by clearly defining the object, conditions, actions, observations, and verdict, you turn a requirement into a repeatable, explainable, and evaluable test.

This lesson belongs to **The Testing Picture** in module **VALIDATION_TESTING_FUNDAMENTALS**. The five-part model here forms the foundation for learning how to distinguish error, defect, and failure; verification and validation; test levels and types; test case design, data and environment preparation; choosing manual or automated testing; defect reporting; and risk-based coverage evaluation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role and boundaries of **object – conditions – actions – observations – verdict** in a test.
2. Turn a business rule into a test case with clear input data, execution steps, expected results, and judgment criteria.
3. Distinguish **what was observed** from **what was expected**, as well as distinguish a FAIL result from a conclusion about root cause.
4. Recognize when a test can be concluded as PASS, FAIL, BLOCKED, or INCONCLUSIVE.
5. Apply the same model to manual testing, automated testing, test levels, and risk-based scenario selection.

## 1. Five Questions That Form a Test

Each test can be viewed as a controlled experiment. We set up initial conditions, stimulate the system, observe its response, and compare against criteria defined **before running**.

| Component | Question to Answer | Artifact to Record | Common Mistake |
| --- | --- | --- | --- |
| **1. Object under test** | Which component/behavior is being checked? Where are its boundaries? | Feature name, version, interface, or rule to verify | Writing vaguely “test the website” |
| **2. Conditions** | What state must the system and data be in? What factors can change the outcome? | Preconditions, environment, data, permissions, config, assumptions | Ignoring prior state or dependent data |
| **3. Actions** | Who/what stimulates the system, and in what sequence? | Step sequence, API requests, events, or controlled inputs | Listing clicks without stating intent |
| **4. Observations** | Which signals will be measured/recorded; what actually happened? | Actual results, responses, state changes, timing, evidence | Treating screen display as the only evidence |
| **5. Verdict** | Do actual results satisfy trustworthy expected criteria? | PASS/FAIL/BLOCKED/INCONCLUSIVE, rationale, and linked evidence | Marking PASS without measuring or FAIL when rules are unclear |

~~~mermaid
flowchart LR
    A["Requirements and risks"] --> B["Object"]
    B --> C["Conditions"]
    C --> D["Actions"]
    D --> E["Actual observations"]
    E --> G["Compare and conclude verdict"]
    F["Expected result / test oracle"] --> G
~~~

**Key point:** “Observation” is evidence of what the software **did**, whereas “expectation” is the standard for what the software **must do**. A verdict is meaningful only when both sides are compared under the right conditions. This model applies to a small function, an API, an entire business flow, or a quality attribute such as performance.

### 1.1. Narrowing the Object Enough to Know What Is Being Checked

The **object under test** (system/component under test, often written SUT) can be:

- **Code unit:** shipping fee function, password validation function, discount rule.
- **Integration point:** order API calling payment service; state sync between UI and database.
- **End-to-end flow:** customer creates order, pays via sandbox, and receives confirmation.
- **Attribute:** only authorized users can download reports; 95% of requests respond below the agreed threshold.

The object should have **observable boundaries**. “Test the cart” is not specific enough; “check how checkout total is calculated when applying a promo code” clarifies what data to prepare, what steps to run, and what comparisons to make. For integration tests, specify what is real and what is simulated (mock/stub), because that boundary affects the verdict.

One requirement can generate multiple test cases. Each test case should have a **clear verdict objective**; when consistency across multiple places must be verified, multiple assertions can check that same objective.

### 1.2. Conditions: Designing the Starting Point, Not Just Picking Inputs

Conditions are factors that must hold **before** or **during** actions for the test to be meaningful. Consider at least:

| Condition Group | Check Question | Example |
| --- | --- | --- |
| Data | What are the values, format, boundaries, and data relationships? | Goods subtotal 600,000 VND, code SALE10 active |
| State | What already exists in the system beforehand? | Cart has items; user has not used the code before |
| Identity and permissions | Who acts, and what are they permitted to do? | Account eligible for the promo code |
| Environment and version | Where does it run, on which build? | Staging, app version X, API version Y |
| External dependencies | Which services can determine the outcome? | Pricing service, inventory, sandbox payment |
| Time and configuration | Does it depend on clock, timezone, or feature flags? | Code not expired under the business timezone |
| Device and connectivity | Do OS, browser, or network speed matter? | Supported browser, stable network |

You do not need to write down every property of the world in every test case. Record the conditions that **can alter the result** or are needed for someone else to reproduce the test. A pure calculation logic test might not need a browser specified; a mobile-only bug definitely requires platform and version.

Distinguish two types of conditions:

- **Precondition:** must hold to begin. For example, user is logged in and cart already contains items.
- **Input data/stimulus:** values supplied during execution. For example, entering SALE10 at the apply-code step; goods subtotal was set during preparation.

Good conditions are usually **reproducible** via seed data, fixtures, or setup steps, and **cleanable** after execution. Sharing mutable accounts or orders across runs causes two people executing the same test case to get different results.

### 1.3. Actions: Ordered and Repeatable Stimuli

Actions describe concrete user or system steps, such as sending an HTTP request, clicking “Apply code,” scheduling a job, or intentionally making a dependency return an error.

A good action sequence:

1. Has a **clear order**; if order is the essence of the bug, represent it accurately.
2. States **necessary inputs** at each step; do not write “enter valid info” if exact values determine the result.
3. Specifies **observation points** after critical steps; do not assume clicking a button means processing has completed.
4. Avoids relying on random clicks, arbitrary sleeps, or steps unrelated to the test objective.

For example, “log in and try code” cannot be reliably reproduced. “Log in with eligible account A, prepare a 600,000 VND cart, enter SALE10, and select Apply” is much clearer. In automation, wait for the **business condition to occur** (API response, updated state) instead of a fixed two-second sleep.

### 1.4. Observations: Collecting Signals Strong Enough to Catch Discrepancies

Not every right or wrong behavior appears on screen. Define **observation points** based on the test objective:

- **Direct outputs:** return values, HTTP status codes, message content, displayed amounts.
- **Side effects:** order records, inventory deduction counts, notification emails, queue events.
- **Post-action state:** access permissions, login session, remaining failed-attempt count, persistence after page reload.
- **Non-functional attributes:** response time, error rate, resource usage, whether sensitive data is leaked.
- **Supporting evidence:** timestamps, request/order IDs, relevant logs, screenshots or network captures with secrets redacted.

Observations are **factual data**: “API returned total 630,000 VND” is an observation; “API is buggy” is an interpretation that must be backed by the expected rule. A success toast does not prove a transaction was persisted; conversely, a saved record does not prove the UI returned the right status to the user. Select the number of measurement points according to the **risk of the behavior**.

Before executing, define the **test oracle**: the source or principle distinguishing right from wrong results. An oracle can be an approved specification, acceptance criterion, business formula, API contract, mathematical invariant, or a verified reference system. Record both **source and version of the rule** when they can change.

An oracle is never simply “whatever the system currently does.” If the spec does not define currency rounding, two testers measuring the same amount could reach opposite conclusions. When an oracle is missing, clarify the requirement or mark the result **INCONCLUSIVE**—do not invent a rule and declare the software broken.

### 1.5. Verdict: A Scoped Judgment Backed by Evidence

| Verdict | When to Use | Example |
| --- | --- | --- |
| **PASS** | Executed under valid conditions and **all mandatory criteria** match expectations | Displayed total and saved order total both equal 570,000 VND |
| **FAIL** | Executed validly, with a discrepancy between actual behavior and a reliable expected criterion | UI displays 570,000 VND but saved order records 630,000 VND |
| **BLOCKED** | Cannot execute/complete the test due to missing preconditions or dependencies | Staging environment cannot reach the order creation service |
| **INCONCLUSIVE** | Executed, yet evidence or oracle is insufficient to judge right/wrong | No rounding rule exists for fractional amounts; logs lost request trace |

Status names may differ across test management tools, but **their meanings must be defined consistently** within the team. FAIL is a test outcome, **not automatic proof** of a defect in product code: the cause could also be bad setup data, a buggy test script, an inconsistent environment, or a misunderstood requirement. Further analysis is needed to file an accurate bug report.

When stating a verdict, specify its **scope**: PASS for one test case on a specific build and environment does not mean the whole system has no bugs; BLOCKED must likewise never be counted as PASS.

## 2. Running Example: Testing a Promo Code at Checkout

Suppose the business specification is finalized as follows:

> Code SALE10 deducts **10% of the goods subtotal** when goods subtotal is **500,000 VND or more**, up to a maximum discount of **100,000 VND**. Shipping fee is flat at **30,000 VND** and is not discounted. Total payable equals goods subtotal minus discount plus shipping fee. Checkout UI and the saved order must be consistent.

In this example, the rule applies to eligible accounts, non-expired codes, no stacked promotions, and **no taxes or surcharges**. Goods subtotal and fees are integers in VND. These assumptions are **conditions of the example**, not default rules for every system.

Oracle formula:

~~~text
if goods_subtotal < 500000:
    discount = 0
else:
    discount = min(10% × goods_subtotal, 100000)

total_payable = goods_subtotal - discount + 30000
~~~

With 600,000 VND, discount is 60,000 VND; total payable must be **600,000 − 60,000 + 30,000 = 570,000 VND**.

### 2.1. Writing a Complete Test Case

**Test ID:** TC-PROMO-001  
**Name:** Apply SALE10 to a 600,000 VND cart and persist accurate total payable  
**Oracle source:** SALE10 rule and total formula above  
**Priority:** High, because monetary discrepancies directly affect customers and reconciliation.

| Component | Definition in Test Case TC-PROMO-001 |
| --- | --- |
| **Object** | Calculation, display, and persistence flow for total payable when applying SALE10 at checkout |
| **Conditions** | Staging environment with sandbox payment; eligible account; active unused code; cart goods subtotal exactly 600,000 VND; shipping fee 30,000 VND; no other promos, taxes, or fees |
| **Actions** | (1) Open checkout with prepared cart; (2) enter SALE10; (3) click Apply; (4) inspect totals section; (5) confirm order via sandbox payment; (6) retrieve created order by ID |
| **Observations to collect** | Discount amount, shipping fee, total payable on UI; order placement response; discount, fee, and total in saved order; order ID to link evidence |
| **Expected/oracle** | Discount 60,000 VND; fee 30,000 VND; total 570,000 VND on UI and in saved order; one matching order created |
| **Verdict** | PASS if all mandatory criteria match; FAIL on verifiable discrepancy; BLOCKED if unable to confirm order due to broken dependency; INCONCLUSIVE if observed data is not trustworthy enough |

**Hypothetical execution record:**

| Measurement Point | Expected | Actual Collected | Evaluation |
| --- | ---: | ---: | --- |
| Discount on UI | 60,000 VND | 60,000 VND | Match |
| Shipping fee on UI | 30,000 VND | 30,000 VND | Match |
| Total payable on UI | 570,000 VND | 570,000 VND | Match |
| Total saved on order | 570,000 VND | 630,000 VND | **Mismatch** |

In this hypothetical scenario, **TC-PROMO-001 = FAIL**: there is evidence that the saved total diverges from the agreed rule, even though the screen looks right. The tester records the order ID, build, input data, and relevant responses; the team then investigates whether the discrepancy lies in order persistence logic, data transfer, configuration, or another cause. Avoid asserting “the save-order function is buggy” before investigating.

### 2.2. Varying Conditions to Explore Behavior Classes

Keeping the object and rules fixed, vary **goods subtotal** to create independent tests:

| Case Group | Goods Subtotal | Expected Discount | Total Payable (with 30,000 fee) | What It Verifies |
| --- | ---: | ---: | ---: | --- |
| Below threshold | 400,000 | 0 | 430,000 | No discount when ineligible |
| Just below boundary | 499,999 | 0 | 529,999 | Distinguishes less-than from at-or-above |
| Exact boundary | 500,000 | 50,000 | 480,000 | “≥ 500,000” condition applied properly |
| Typical case | 600,000 | 60,000 | 570,000 | 10% calculation and independent fee |
| Exceeds discount cap | 1,500,000 | 100,000 | 1,430,000 | Discount capped at maximum limit |

Each row is a **set of conditions** for a distinct test case; steps and observation points can be shared. This combines **equivalence partitioning** (representing input groups expected to behave alike) with **boundary value analysis** (targeting transition points between groups).

At 500,001 VND, 10% yields a fractional VND value. Because the example spec **does not specify rounding**, do not assert a final number on your own. Add the rounding rule first, then define the oracle for that case. Spotlighting a gap in the spec is itself a valuable outcome of test design.

### 2.3. Same Objective, Two Execution Styles

**Manual testing:** the tester prepares the cart, enters the code, observes totals, uses authorized internal tools to read the saved order, and records evidence. Well suited when flows are new, UI changes rapidly, or perceptual aspects like message clarity need judgment.

**Automated testing:** a script sets up fixtures, calls equivalent actions, waits for business state to settle, and compares results against the oracle. Illustrative pseudocode:

~~~text
givenAccount(eligible = true, couponUnused = true)
givenCart(goodsTotal = 600000, shippingFee = 30000)

checkout.applyCoupon("SALE10")
checkout.waitUntilTotalsUpdated()
assert(checkout.discount == 60000)
assert(checkout.shipping == 30000)
assert(checkout.total == 570000)

orderId = checkout.placeOrderWithSandboxPayment()
savedOrder = orders.readById(orderId)
assert(savedOrder.discount == 60000)
assert(savedOrder.total == 570000)
~~~

This is **pseudocode**, not commands meant to run directly on a specific project. Valuable automation must control data, synchronize at the right moment, and assert **the right outcomes**, rather than merely confirming the browser opened the page or a button click threw no error. If a script computes expectations using the very function under test, the same mistake can appear on both sides and create a **false PASS**; derive expectations from an independent rule whenever feasible.

## 3. Which Thinking Biases Does the Five-Part Model Prevent?

### 3.1. Confusing Actions with Evidence

**Weak statement:** “Clicking Place Order succeeded, so the pricing calculation is right.”

**Problem:** That is only an action and possibly a UI signal. We do not yet know whether the saved total, added fee, or single-use code enforcement worked.

**Fix:** State the object as calculating and saving the order total; prepare the cart and code; submit the order via sandbox; observe totals on UI and saved order; compare against the oracle. If the order was not created due to a gateway outage, mark the verification part BLOCKED instead of inferring PASS.

### 3.2. Confusing Actual Results with Expected Results

**Weak statement:** “The system displays 630,000 VND, so the expected result is 630,000 VND.”

**Problem:** Treating the software itself as the baseline hides defects.

**Fix:** Determine 570,000 VND from the rules beforehand; record 630,000 VND under **actual**; analyze the discrepancy. If the business hasn't agreed on the formula, flag the oracle as incomplete and clarify before grading.

### 3.3. Confusing FAIL with Technical Root Cause

**Weak statement:** “The test FAILED, so the order API must be coded wrong.”

**Problem:** FAIL establishes that **a discrepancy exists** at an observation point. It does not yet pinpoint the origin of that discrepancy. Wrong account, stale data, differing environment fee config, or asserting the wrong field can also produce FAIL.

**Fix:** First verify conditions, oracle source, observation points, and test reliability. Once evidence shows product behavior violates requirements, log a defect and collaborate to find the root cause.

### 3.4. Confusing Running Steps with Covering Risks

One test case PASSing at 600,000 VND does not prove you checked the 500,000 VND boundary, 100,000 VND cap, code reuse, or order persistence. Quality testing means selecting **conditions and observation points by risk class**; raw click counts or test case counts say little about coverage.

## 4. Connecting to Core Testing Concepts

### 4.1. Where Do Error, Defect, and Failure Fit in the Model?

- **Error (human mistake):** someone misinterprets “500,000 and up” as “greater than 500,000.”
- **Defect/fault (flaw):** execution logic is written with condition “goods_subtotal > 500,000” instead of “goods_subtotal ≥ 500,000.”
- **Failure (runtime misbehavior):** under the exact condition goods_subtotal = 500,000 VND, the system fails to apply the required 50,000 VND discount.

The five-part model helps **set conditions** to expose the failure (pick the boundary), **trigger** it (apply code), **observe** the deviation (missing discount), and **conclude** via the oracle (FAIL). A defect can linger long without showing a failure if triggering conditions never occur; conversely, failures can arise from environment or interactions not immediately explained by a single defect.

### 4.2. Verification and Validation Are Different Kinds of Questions

**Verification** asks: *Was the product built according to defined specifications, designs, or contracts?* For SALE10, checking the saved total against the 10%, threshold, and cap formula is a verification activity.

**Validation** asks: *Does the product meet real usage needs and business purposes?* For instance, even with correct math, if changing totals surprise shoppers or the promotion doesn't fit buying habits, the product may miss its usability goal. Validation may require acceptance testing, user observation, or real-context evaluation beyond formula checks.

Both can use the five-part structure; **they differ in question, object evaluated, and oracle source**.

### 4.3. Test Levels Shift the Object Boundaries

| Level | Example Object | Conditions & Actions | Observations & Verdict |
| --- | --- | --- | --- |
| **Unit** | Discount calculation function | Pass goods subtotal 500,000, threshold, and cap | Function returns 50,000; compare with formula |
| **Integration** | Checkout coordinating with promo service | Prepare cart, configure real or explicitly mocked service, call API | Data crosses service boundary right; dependency errors follow contract |
| **System/end-to-end** | Full apply-code and order flow | Account, cart, checkout, sandbox payment | UI, responses, and saved order are consistent |
| **Acceptance** | Promotion flow from business perspective | Business representative executes agreed scenarios | Meets acceptance criteria and fits expected usage |

A PASS at unit does not replace integration; a PASS at end-to-end does not guarantee function boundaries were thoroughly checked. They complement one another because **objects and observation points differ**.

### 4.4. Test Types Shift the Observed Attributes

For the same checkout flow:

- **Functional:** are calculated and saved amounts accurate?
- **Security/authorization:** can an ineligible account apply a restricted code? Is payment data leaked in error responses?
- **Performance:** does applying a code meet agreed latency thresholds under target load?
- **Reliability/resilience:** if the promo service times out, does the system follow defined fallback rules?
- **Usability:** can buyers clearly see the discount and final total before confirming?

You cannot judge one attribute using another attribute's oracle: an accurate total says nothing about speed, security, or clarity.

## 5. A Practical Workflow to Design Test Cases from Requirements

### Step 1: Turn Requirement Statements into Verifiable Behavior

The requirement “SALE10 works properly” is too broad. Break it into **when – then** statements:

> When an eligible account applies SALE10 to an order with goods subtotal of 500,000 VND or more, then the discount equals 10% of goods subtotal but no more than 100,000 VND; the 30,000 VND shipping fee is not discounted.

Record the rule source, version, and open questions. Never treat the current implementation as the definition of “correct.”

### Step 2: Define Boundaries and Factors That Alter Behavior

Select the object under test (function, API, or flow); list goods subtotal, code status, identity, fees, and dependencies. Group conditions into **valid – invalid**, **below boundary – at boundary – above boundary**, and **unused – already used** if business rules cover reuse.

Never assume an expired code must return a specific message if documentation is silent; raise that to establish an oracle.

### Step 3: Select High-Value Tests First

Prioritize where **likelihood of error and severity of consequences are high**: e.g., wrong order totals hit money, broken authorization can leak data; isolated cosmetic glitches typically have different impact. High-value tests here include the 500,000 boundary, 100,000 cap, UI–saved-order consistency, and permission checks on codes.

### Step 4: Lock In the Oracle and Observation Points Before Acting

Write out the expected formula for each case, measurement timing, and appropriate observation sources. For async processing, define **completion criteria** and reasoned wait limits; do not declare FAIL just because you checked too early. For performance attributes, agreed thresholds, load profiles, and sampling methods are required.

### Step 5: Write Steps, Prepare Data, Run, and Record Results

Include at least: ID, objective, requirement source, build/version, environment, preconditions, data, steps, oracle, actual observations, verdict, evidence, and defect link if any. Test data must be reproducible; order-creation actions should use a sandbox or authorized safe mechanism. Mask or synthesize personal data, access keys, tokens, and payment details in screenshots/logs.

### Step 6: Analyze Unexpected Results

If FAIL, ask in order: is the requirement version right; are setup and data clean; does the observation point reflect the actual transaction; is the test assertion right; is the discrepancy reproducible? Once evidence shows product behavior violates requirements, file a bug report with **repro steps, expected/actual, impact, and evidence**. If unable to run, record BLOCKED with the dependency; if judgment criteria are lacking, record INCONCLUSIVE and clarify the oracle.

## 6. Evaluating Coverage by Risk, Not Click Counts

You can build a test matrix around behaviors and risks, for example:

| Business/Technical Risk | Priority Conditions | Core Actions and Observation Points | Rationale |
| --- | --- | --- | --- |
| Miscalculating amounts | Just below/at threshold; above discount cap | Apply code; compare total and discount | Direct impact on payment |
| UI and saved data mismatch | Typical and boundary cases | Place sandbox order; compare UI/API/order record | Can break reconciliation even if screen looks fine |
| Applying to wrong audience | Eligible and ineligible accounts | Apply code; observe allow/reject decision | Risk of misusing promotion rules |
| Illicit repeated code usage | Used code, concurrent sessions | Send consecutive/concurrent requests; check usage count | State bugs and race conditions |
| Dependent service failures | Promo service slow or unresponsive | Submit apply code; observe errors, timeout, recovery | Prevent orders stuck in unknown states |

Rows regarding permissions, repeated usage, and dependency errors can have **specific expectations** only after the business defines the respective rules. The matrix shows **what needs clarifying and checking**—it does not invent requirements on the product's behalf.

A simple prioritization approach is examining **impact × likelihood**, then factoring in detection capability with available tests. No single multiplier or coverage percentage guarantees quality; scoring scales must be consistent, transparent, and tailored to the project.

When reporting coverage, link test cases to **requirements, risks, data partitions, and observation points**. Saying “tested 5 subtotal groups including threshold and cap boundaries; concurrency not yet tested due to missing code-reuse rule” is far more helpful than “ran 20 test cases.” If using code coverage, remember that executing a line or branch **does not by itself prove** assertions are right or the oracle is strong enough.

## 7. Quick Diagnostics for Unreliable Test Cases

| Symptom | Weak Component | How to Improve |
| --- | --- | --- |
| “Test the ordering feature” | Object | State exact behavior and boundaries |
| “Use random data” | Conditions | Pick concrete data by partition and boundary |
| “Try a few times and check” | Actions | Specify step sequence and state setup |
| “Seeing a success message is enough” | Observations | Measure outputs and persisted state post-transaction |
| “The amount looks wrong” | Oracle/verdict | Document formula, expected, actual, and delta |
| “Automation passes sometimes and fails sometimes” | Conditions, sync, observations | Control fixtures, dependencies, confirmation timing; investigate flaky tests |
| “Could not run but marked PASS” | Verdict | Separate BLOCKED from PASS; record the blocker |

Ask yourself: **Can another person repeat this test and reach the same conclusion from the same evidence?** If the answer is no, strengthen one or more components of the model.

## 8. Self-Practice Exercise and Guided Solution

**Scenario:** A service allows logged-in users to upload PDF files **not exceeding 10 MiB** (10 × 1,024 × 1,024 bytes). On successful upload, the system must return a file link. The requirement does not yet state response time, duplicate-filename handling, or policy for non-PDF files.

**Tasks:**

1. Write the five components for a scenario that successfully uploads an 8 MiB PDF.
2. Propose three boundary data points to test the size limit.
3. Explain what verdict you would record if the storage service is unavailable; and what you would record if a `.pdf`-named file whose content is not PDF gets accepted when no content-inspection rule exists.

**Guided solution:**

| Component | 8 MiB PDF Upload Scenario |
| --- | --- |
| Object | PDF upload behavior of the upload API/flow and returning a link after successful save |
| Conditions | Valid logged-in account; test environment with functioning storage; valid PDF file of exact size 8 MiB; no conflicting test data |
| Actions | Select file, send upload request, wait for completion, and receive response |
| Observations | Response code/result, returned link; ability to access test resource under defined permissions if an oracle exists for that |
| Verdict | PASS when response and link satisfy requirements; FAIL if processing completes yet no link is returned as required; BLOCKED if storage service is unavailable and prevents completion |

Three appropriate boundary values: **10 MiB − 1 byte**, **exactly 10 MiB**, and **10 MiB + 1 byte**. Per “not exceeding 10 MiB,” the first two files must be permitted **in terms of size**, while the third must be rejected in terms of size. Exact error codes, messages, and post-rejection handling need further agreement to verify those details.

Regarding the “fake PDF,” if the requirement merely says “PDF file” without specifying validation by extension, MIME type, or file contents, there is **insufficient basis** to reach a definitive verdict across all interpretations. Clarify the oracle, record observations, and use INCONCLUSIVE when needed. You cannot declare the system secure solely because a filename extension check exists.

## 9. Checklist Before Finalizing a Test Case

- [ ] **Object** is clear enough: behavior, boundaries, and version to check?
- [ ] **Conditions** include relevant data, state, permissions, environment, and dependencies, and are reproducible?
- [ ] **Actions** have clear sequence and inputs for someone else to repeat?
- [ ] **Observations** cover measurement points for key outcomes, including post-action state if needed?
- [ ] **Oracle** has a trustworthy source, is defined beforehand, and does not blindly rely on the output under test?
- [ ] **Verdict** accurately reflects PASS/FAIL/BLOCKED/INCONCLUSIVE, with evidence and scope limits?
- [ ] **Risks** are reflected through boundary conditions, negative cases, permissions, integrations, and relevant quality attributes?

**Takeaway:** Any test can be stated as one complete sentence: *“For **object** X, under **conditions** Y, when performing **actions** Z, we **observe** signals A, B and reach a **verdict** based on conformance to oracle C.”* With that mindset, a test case stops being a list of clicks; it becomes a repeatable, explainable, and risk-prioritized verification.
