# Distinguishing Test Condition, Test Scenario, Test Case, and Test Procedure

## Learning Objectives

After this lesson, you will be able to distinguish four concepts that frequently appear in test design, know which question each concept answers, and translate a business requirement into conditions, scenarios, test cases, and execution procedures with traceability links.

## Why Distinguish Them?

When reading a requirement, the testing team typically has to answer four sequential questions:

1. **Which aspect needs to be tested?** This is the scope of a *test condition*.
2. **Which business situation brings that aspect under test?** This is a *test scenario*.
3. **Given specific initial state and data, what result must the system produce?** This is a *test case*.
4. **In what order must the tester perform actions to run that case?** This is a *test procedure*.

If all four are collapsed into a single list of action steps, the team easily misses business scope, uses unrepresentative data, or loses track of which requirement a test case proves. If only high-level situations are written, others also struggle to execute and verify results consistently.

The four concepts are related but not synonymous. They form a chain from scope to be verified to how execution happens. In practice, relationships can be one-to-many: one condition can have many scenarios; one scenario can have many cases with different data; one procedure can be reused to run many cases.

## 1. Test Condition

A **test condition** is a testable aspect of a product, requirement, business rule, or risk. It specifies *what needs to be tested*, without necessarily describing an action flow or a specific dataset.

For example, for a discount code application feature, test conditions might be:

- Only active members are eligible to use the code.
- The code must be within its validity period at the time of application.
- The order value must reach the minimum threshold.
- The discount is calculated at the right rate and does not exceed the cap.
- Two promotional offers that cannot be combined cannot be applied simultaneously.
- Shipping fees are excluded from the value used to evaluate the threshold, if business rules stipulate so.

A good condition must be grounded in an identified requirement or risk, be testable, and be clear enough for further design. "Test discount code" is too broad; "verify that a code is applied only when the member is active and the code has not expired" expresses the aspect to test much more clearly.

Test conditions are often recorded with identifiers, such as **COND-COUPON-ELIGIBILITY**, along with a link to the source requirement. Identifiers help the team track which scenarios and cases cover that condition.

## 2. Test Scenario

A **test scenario** describes a high-level business situation or flow to verify one or more conditions. It answers the question *under what circumstances is the user or system attempting to do what?*

Examples for the condition "order value must reach the minimum threshold":

- A member with a valid code applies it to an order below the threshold.
- A member with a valid code applies it to an order exactly at the threshold.
- A member with a valid code applies it to an order above the threshold.

The scenarios above describe situations to explore. They do not yet specify exact input values, data states, expected messages, or how to execute them. Those details are determined when designing test cases.

One scenario can cover multiple conditions. For instance, "a member applies a code when the order already has another promotion" simultaneously tests member eligibility, code validity, and the non-stacking rule. Conversely, a single condition like "code is valid" can appear in many scenarios across different contexts.

Scenarios should be written in business language, clearly stating the relevant roles or states and the verification objective. Avoid turning scenarios into detailed action step lists; that belongs in test cases and procedures.

## 3. Test Case

A **test case** is an executable specification to verify one or more conditions in a specific situation. A case must contain enough information for others to know the initial state, required data, action to verify, and expected result.

A test case typically includes the following components:

| Component | Content to Record |
|---|---|
| Case ID and name | Unique ID and concise objective, e.g., **TC-COUPON-THRESHOLD-01**. |
| Traceability links | Related requirement, rule, test condition, and test scenario. |
| Preconditions | System state, account, data, or permissions needed before running. |
| Input data | Specific values, including related data such as membership status, code, and order value. |
| Steps or execution reference | Actions to perform or the test procedure ID to use. |
| Expected result | Observable and verifiable outcome, including values, states, messages, or data changes. |
| Priority / risk level | Importance level to determine execution order. |

The core point of a test case is that **inputs and expected results must be specific enough to judge pass or fail**. "System processes properly" is not a verifiable expected result. "Code is accepted and the displayed discount is 50,000 VND before shipping fees" is much clearer.

Expected results must be derived from confirmed requirements or rules. If the requirement has not defined whether the system rejects the new code or drops an existing promotion when two promotions conflict, the designer must log an unclear point to clarify with the business owner. Do not pick one behavior on your own and treat it as the correctness criterion.

Distinguish **expected result** from **actual result**: expected result belongs to case design; actual result is recorded during execution. Comparing the two is the basis for marking a case passed, failed, or blocked.

## 4. Test Procedure

A **test procedure** is an ordered set of instructions to prepare, execute, observe, and conclude testing. It answers the question *how to run a test case reproducibly?*

A procedure may include:

- Required environment, version, and tools.
- How to prepare or restore initial data.
- Sequence of actions and observation points.
- How to collect evidence such as screenshots, logs, or transaction IDs.
- How to clean up data or return the environment to a ready state for the next run.
- List of test cases using that procedure.

For example, procedure **TP-CHECKOUT-APPLY-COUPON** can instruct the tester to log in with the prepared account, open the cart, load the case's data, enter the code, confirm the order, and record the displayed discount. Each case supplies a different dataset while sharing this same action sequence.

In some teams, execution steps are written directly inside each test case. That organization can still work well. Whether stored in one document or separated, keep both ideas clear: **the test case defines the conditions, data, and results to prove; the test procedure standardizes how to execute**. An automated script can implement part or all of a procedure.

## 5. Quick Comparison of the Four Concepts

| Concept | Key Question | Description Level | Typical Output |
|---|---|---|---|
| Test condition | Which aspect needs to be tested? | Scope / verification point | List of testable conditions |
| Test scenario | Which business situation needs exploring? | High-level situation or flow | Test situations |
| Test case | What are the specific data and results? | Executable and evaluable specification | Preconditions, inputs, expected results, traceability links |
| Test procedure | In what sequence is it executed? | Operational instructions | Preparation, action, observation, and teardown steps |

Use this short test to tell them apart: if a statement starts with "verify that..." and names an aspect, it is likely a condition; if it describes a usage situation, it is likely a scenario; if it has specific data and expected results, it is a case; if it instructs a sequence of actions for execution, it is a procedure. Inspect actual content rather than relying solely on document titles.

## 6. Running Example: Test Design for a Discount Code

Suppose the confirmed business requirement is as follows:

> Active members can apply a valid discount code to orders with merchandise value of 500,000 VND or more. The discount is 10% of the merchandise value, capped at 100,000 VND. This code cannot be combined with other offers. Shipping fees are not included in the merchandise value when checking the threshold or calculating the discount.

### 6.1. Extracting Test Conditions from the Requirement

| ID | Test Condition | Basis in Requirement |
|---|---|---|
| **COND-01** | Account must be an active member. | Membership condition |
| **COND-02** | Code must be valid at the time of application. | Code condition |
| **COND-03** | Merchandise value must reach at least 500,000 VND. | Order threshold |
| **COND-04** | Discount equals 10% and does not exceed 100,000 VND. | Formula and cap |
| **COND-05** | Code cannot be used together with another offer. | Combination rule |
| **COND-06** | Shipping fee does not participate in threshold or discount calculations. | Calculation basis |

### 6.2. Building Test Scenarios

From the conditions above, scenarios can be created such as:

- **SCN-01:** An active member applies a valid code to an order with merchandise value exactly at the threshold.
- **SCN-02:** A member applies a code to an order one currency unit below the threshold.
- **SCN-03:** A member applies a code to an order large enough for the discount to hit the cap.
- **SCN-04:** A member applies a code when the order already has another offer.
- **SCN-05:** An inactive account or an expired code attempts code application.
- **SCN-06:** Merchandise value is below threshold, yet total after adding shipping fee exceeds threshold.

These scenarios identify situations to test. They are not yet a complete case suite because data states, specific values, and expected results still need to be finalized.

### 6.3. Turning Scenarios into Test Cases

| Case ID | Key Data and Preconditions | Expected Result |
|---|---|---|
| **TC-01** | Active member; valid code; no other offer; merchandise value 500,000 VND. | Code accepted; discount amount is 50,000 VND. |
| **TC-02** | Same as TC-01, except merchandise value is 499,999 VND. | Code not applied because threshold is not met. |
| **TC-03** | Same as TC-01, except merchandise value is 1,200,000 VND. | Proportional discount would be 120,000 VND, but actual discount is capped at 100,000 VND. |
| **TC-04** | Active member; valid code; order already has another offer; merchandise value 800,000 VND. | Two offers are not applied simultaneously. How the rejection or existing offer is handled must follow confirmed UI/business rules. |
| **TC-05** | Active member; valid code; merchandise value 480,000 VND; shipping fee 30,000 VND. | Code not applied because merchandise value remains below 500,000 VND, even though total with shipping is 510,000 VND. |
| **TC-06** | Inactive account; valid code; merchandise value 700,000 VND. | Code not applied because account is ineligible. |

The values in TC-01 and TC-02 test both sides of the threshold; a 500,001 VND case can be added to confirm above the threshold. TC-03 checks the cap. TC-05 verifies the system uses merchandise value as the proper calculation basis. Each case can link to multiple conditions, and each condition can be tested by multiple cases.

### 6.4. Writing a Test Procedure for Execution

Example procedure **TP-01 — Apply code at checkout screen**:

1. Select the test environment and confirm the application version under test.
2. Prepare the account, discount code, validity status, and cart according to the preconditions of the test case being run.
3. Log in with the prepared account and open the cart.
4. Verify the merchandise value and shipping fee before applying the code.
5. Enter the discount code and perform the apply action.
6. Record acceptance/rejection status, discount amount, total amount, and displayed message.
7. Compare actual results with the test case's expected results; save evidence and transaction ID if available.
8. Delete or restore test data per environment guidelines.

The procedure references data from each case. When running TC-01, the setup step loads a merchandise value of 500,000 VND; when running TC-03, it loads 1,200,000 VND. Thus, the procedure is reusable while objectives and evaluation criteria stay managed per case.

## 7. Using Test Design Techniques to Increase Coverage

After identifying conditions and scenarios, the designer selects appropriate techniques to create test cases. You do not need one case for every possible value; select representative data for behavior classes and important risks.

### Equivalence Partitioning and Boundary Values

For the 500,000 VND threshold condition, merchandise value can be partitioned into an ineligible class (less than 500,000) and an eligible class (500,000 or more). Pick representative data in each partition, then use boundary value analysis to test right around the threshold: 499,999, 500,000, and 500,001 VND.

Equivalence partitioning reduces the amount of data to test; boundary values focus on points prone to defects from using greater-than instead of greater-than-or-equal-to, rounding, or unit mismatches.

### Decision Tables

Code applicability depends simultaneously on multiple factors: active member, valid code, order meeting threshold, and no other offer present. A decision table helps list combinations of conditions and corresponding actions. Ensure each rule has a representative case, especially for combinations that could be missed when checking each condition in isolation.

### State Transition Testing

If a discount code has a lifecycle such as "inactive → active → used" or "active → expired", test behavior at the relevant states and transitions. For example, a valid code can be applied; after the order completes, the code transitions to used and cannot be reused if the rule specifies single-use. Test cases need to state the initial state, triggering event, and expected state.

### Risk-Based Testing

Prioritize design and execution based on defect likelihood and impact. For discount codes, an incorrect cap can cause revenue loss; applying two offers simultaneously can cause wrong pricing; a messaging error may be less severe than a calculation error. Prioritization must be based on agreed risk assessment, not merely ease of writing or case count.

## 8. Tracing from Requirements to Execution Results

Traceability helps answer two directions: which conditions and test cases each requirement has; which requirement or risk each case is verifying. A chain of links can be maintained as follows:

**Requirement → Test condition → Test scenario → Test case → Test procedure → Execution result / Defect**

For example, the 500,000 VND threshold requirement links to COND-03, scenarios SCN-01 and SCN-02, and then to TC-01 and TC-02. Both cases can be executed using TP-01. During execution, the team records actual results, pass/fail/blocked status, and evidence. If a defect is found, link the defect back to the case, condition, and source requirement for impact analysis.

A minimal traceability matrix can use columns: requirement ID, condition ID, scenario ID, test case ID, procedure ID, and execution status. When requirements change, the team can identify which cases need updating or regression runs. When a condition has no linked cases, that signals a potential coverage gap.

Case count should not be treated as the sole measure of coverage. A requirement with many duplicate cases may still miss an important combination. Assess whether related conditions, equivalence partitions, boundary values, decision combinations, state transitions, and risks have been reasonably covered.

## 9. Common Design Mistakes

- **Calling everything a test case:** a high-level list of situations is treated as complete cases despite lacking data and expected results. Add the details needed to evaluate pass/fail.
- **Writing scenarios as action steps:** descriptions get locked to a specific UI or execution method. Keep scenarios at the business situation level and put action sequences in procedures.
- **Lacking measurable expected results:** phrases like "displays correctly" fail to define what is correct. Record specific values, states, or messages based on requirements.
- **Using unrepresentative data:** testing only a single value in the middle of the valid domain while skipping boundaries, invalid partitions, or condition combinations. Choose design techniques matching the rules.
- **Procedures hardcoding data for every case:** the procedure becomes non-reusable and prone to running the wrong case. Pull data from the test case or a dataset referenced by the case.
- **Missing traceability links:** a case does not show which requirement it proves. Attach requirement and condition IDs from the start of design.
- **Inferring missing requirement behavior on your own:** expected results may not be accepted by the business. Log questions and clarify before finalizing criteria.

## 10. Output Quality Self-Check

Before handing off a design suite, check:

- Every test condition originates from a specific requirement, rule, or risk.
- Every test scenario describes a business situation and the conditions to check.
- Every test case has preconditions, input data, clear expected results, and traceability IDs.
- Expected results are observable or measurable, not based on guesswork.
- Test procedures are clear enough for others to re-execute and collect evidence.
- Equivalence partitions, boundary values, decision combinations, and state transitions are considered where appropriate.
- High-risk cases are prioritized, and all gaps or unclear points are recorded.
- Links can be traced from requirements to cases and from cases to execution results.

When the four concepts are clearly distinguished, the team can transform requirements into a structured test suite: verification scope is defined, business situations are covered, data and results are concretized, execution is standardized, and evidence traces back to the original requirements.
