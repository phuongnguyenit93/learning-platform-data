# Distinguishing Test Levels, Test Types, and Design Techniques

## Objective and Scope

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, test design is the process of transforming requirements, acceptance criteria, and business rules into test cases with clear inputs, execution conditions, expected results, and traceability links. The goal is to produce reliable evidence that the product meets requirements while detecting discrepancies affecting users and business operations early.

Three frequently confused concepts must be separated:

- **Test level** answers: which part of the product is being tested, at what scope, and typically by which team?
- **Test type** answers: testing to evaluate which quality characteristic or find which kind of risk?
- **Test design technique** answers: based on what method are conditions, data, and test cases selected?

These three concepts complement each other. A test case can always be described along all three dimensions. For example: functional testing at the component integration testing level, using a decision table to verify discount code application rules between the cart service and the promotion service.

## 1. Test Levels: Scope of the Object Under Test

Test levels describe the scope and degree of combination of the components under test. Each level focuses on a different group of risks. Level names can be organized flexibly according to project architecture and process, yet the goal of distinguishing scope must remain clear.

| Level | Target and Objective | Example |
|---|---|---|
| Component testing | Test an individual unit or component; focus on internal logic, data handling, and component contracts. | Test the discount amount calculation function with different order totals. |
| Component integration testing | Test communication and interaction between components or modules. | Verify the cart module sends the correct total and customer ID to the promotion module. |
| System testing | Test the complete system against functional and non-functional requirements. | Execute the flow from selecting products and entering a discount code to confirming the order in an integrated environment. |
| System integration testing | Test data exchange and behavior between the system under test and external systems. | Verify the order is routed properly to the payment gateway and transaction results are received back. |
| Acceptance testing | Evaluate how well the product satisfies user or business needs, workflows, and acceptance criteria. | Operations staff confirm the order creation and promotion application workflow meets sales policies. |

Some projects may merge or split levels depending on architecture. For instance, a small product might not have a separate phase named system integration testing. What matters is identifying the target, boundaries, dependencies, and exit criteria of each level.

**How to choose the appropriate level**

- When you need to verify an independent calculation or processing branch, start at the component level.
- When defects may arise from interfaces, contracts, or call order between modules, focus on component integration testing.
- When you need to demonstrate end-to-end flows and whole-system requirements, perform system testing.
- When depending on external services, platforms, or organizations, test system integration.
- When you need to confirm the product fits user workflows and goals, organize acceptance testing.

Do not view test levels as a hierarchy of quality. System testing cannot replace component testing: a small logic bug can be caught faster and localized more easily at the component level. Conversely, all individual components passing their tests does not yet prove they collaborate properly when running as one system.

## 2. Test Types: Objective or Characteristic to Evaluate

Test types describe the quality aspect that testing targets. One level can include multiple test types; one test type can also appear across multiple levels.

### Functional Testing

Evaluates what the system does compared to requirements and business rules. Typical scope includes:

- Input and output behavior.
- Calculation rules, allowance or rejection conditions.
- Main flows, alternative flows, and error handling.
- Access permissions, roles, and related business rules.

Example: for an eligible order, the system applies the right discount amount; for an order below the threshold, the system rejects the code and explains the reason.

### Non-Functional Testing

Evaluates how the system operates and how well it meets quality characteristics. Common groups include:

- **Performance:** response time, throughput, load capacity, and stability under load.
- **Security:** authentication, authorization, data protection, and resistance to exploitation.
- **Usability and experience:** understandability, learnability, ease of operation, and recovery when users make mistakes.
- **Compatibility:** operation across supported browsers, devices, operating systems, or environments.
- **Reliability and resilience:** behavior when a service is interrupted, data is malformed, or a component stops responding.
- **Accessibility:** usability across diverse needs and assistive technologies.

Example: verify the checkout page still responds within the agreed latency threshold under expected traffic; error messages do not leak sensitive information.

### Structural Testing

Evaluates the internal structure of code or components, typically based on coverage criteria such as:

- **Statement coverage:** whether executable statements have been run.
- **Branch coverage:** whether decision branches, such as true and false outcomes of a condition, have been executed.
- **Condition coverage:** whether atomic conditions inside a logical expression have taken the required values.

Example: for a condition checking whether the account is active and the order meets the threshold, data is needed so each processing branch executes. Structural coverage helps locate untested code regions, yet a high coverage rate alone does not prove expected results are right or requirements are complete.

### Change-Related Testing

Evaluates the impact of a change on the existing product:

- **Confirmation testing:** re-running a case that previously detected a defect to verify the fix.
- **Regression testing:** checking related areas to detect unintended side effects caused by changes.

Example: after fixing a discount formula, re-run the failed case to confirm the right result; simultaneously check total amount, tax, shipping fee, and data sent to payment to detect regressions.

Test types can overlap. An API security test can be non-functional testing at the system or system integration level. A structural test can be used during component testing. Therefore, do not force every test case into a single exclusive label if it serves multiple objectives.

## 3. Test Design Techniques: How to Select Test Cases

Design techniques help convert requirements into purposeful datasets and situations. They can be grouped into three broad families: black-box, white-box, and experience-based techniques.

### 3.1. Black-Box Techniques

Black-box techniques rely on requirements, rules, and observable behavior. The designer does not need to know internal code structure.

**Equivalence partitioning**

Divides the input or output domain into classes where values in the same class are expected to be handled similarly. Pick one or a few representatives from each class to reduce case count while still covering distinct behaviors.

For example, the discount code rule allows application only when the code is valid, within its validity period, and the order meets the minimum threshold of 500,000 VND. Order subtotal can be partitioned as follows:

| Partition | Value Range | Expectation |
|---|---|---|
| Invalid | Less than 500,000 VND | Reject code for not reaching threshold. |
| Valid | 500,000 VND or more | Continue checking remaining conditions and apply discount if all pass. |
| Data-invalid | Empty, non-numeric, or negative value | Reject data or return validation error per input contract. |

A partition may need further splitting if values inside it produce different behaviors. For example, a very large order may hit the maximum discount cap, requiring a separate partition or check point.

**Boundary value analysis**

Defects tend to cluster at boundaries between partitions, especially at greater-than, less-than, or equal-to conditions. With a minimum threshold of 500,000 VND, values to test include:

| Input Value | Expectation |
|---:|---|
| 499,999 VND | Ineligible. |
| 500,000 VND | Eligible. |
| 500,001 VND | Eligible. |

If the discount formula is 10% capped at 150,000 VND, the transition to the maximum discount cap occurs at a subtotal of 1,500,000 VND. Test 1,499,999, 1,500,000, and 1,500,001 VND to catch rounding defects or wrong boundary operators. For multi-dimensional inputs, examine boundaries along each dimension and high-risk combinations; do not assume testing only three values is always enough.

**Decision table testing**

Used when outcomes depend on multiple combined conditions. Each column represents a rule; each row represents a condition or action. Tables help detect missed combinations and clarify priority conditions.

Suppose the discount policy has these rules: the code must be valid and active; the account has not used the code; the order reaches at least 500,000 VND; no other code is currently applied. Valid codes give 10% off, up to 150,000 VND.

| Condition / Rule | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| Code valid and active | Yes | No | Yes | Yes | Yes | Yes |
| Code within validity period | Yes | - | No | Yes | Yes | Yes |
| Account has not used code | Yes | - | - | No | Yes | Yes |
| Order meets minimum threshold | Yes | - | - | - | No | Yes |
| Another code is applied | No | - | - | - | - | Yes |
| Expected action | Apply code | Reject | Reject | Reject | Reject | Reject |

The dash means that condition does not affect the outcome of that rule. If multiple conditions fail simultaneously, clearly define the precedence order or returned reason per requirements. When creating real test cases, verify the specific error message or error code for each reason, not merely that the action was rejected.

**State transition testing**

Used when behavior depends on current state and occurring events. This technique tests valid states, valid transitions, invalid transitions, and event sequences.

Example order lifecycle:

| Current State | Event | Expected Next State |
|---|---|---|
| Cart | Confirm order placement | Pending payment |
| Pending payment | Payment succeeded | Paid |
| Pending payment | Valid order cancellation | Cancelled |
| Paid | Refund request approved | Refunded |
| Cancelled | Resend old payment-succeeded event | Must not automatically transition to paid; handle per duplicate-event protection rules |

Test both valid state transition paths and events arriving at the wrong time. For example, a cancelled order must not become paid simply because an old message is redelivered. If the system supports safe repeated processing, the outcome after sending the same event multiple times must follow defined idempotency rules.

**Use-case testing**

Designs tests around interaction flows between actors and the system. Start from the happy path, then expand to alternative and exception flows.

Example use case "Place order with discount code":

1. User logs in and opens the cart.
2. User enters the discount code.
3. System checks validity, account eligibility, and order value.
4. System displays the discount amount and updated total.
5. User confirms the order and proceeds to payment.

Alternative flows include invalid code, expired code, order below threshold, account already used the code, or promotion service unresponsive. Each flow needs expected results and system recovery behavior.

### 3.2. White-Box Techniques

White-box techniques rely on implementation structure. They are useful when ensuring important processing paths are executed.

- **Statement testing:** select data to run executable statements.
- **Branch testing:** select data to traverse each outcome of a decision, such as both true and false branches.
- **Condition testing:** check that atomic conditions within a logical expression take appropriate values.

For example, code application logic may check code status, expiration date, and order threshold simultaneously. A single test case making the whole expression evaluate to true does not necessarily test each condition independently. Read the applicable coverage criterion to choose suitable datasets.

White-box techniques do not replace requirement-based testing. Code can be fully executed while still implementing business rules wrong; conversely, a black-box test case can catch wrong behavior before the designer knows where the bug sits in code.

### 3.3. Experience-Based Techniques

Use domain knowledge, defect history, and grounded intuition to uncover easily missed situations.

- **Error guessing:** think through common mistakes such as entering whitespace, Unicode characters, submitting requests twice, losing connection mid-flow, or misrounding currency.
- **Exploratory testing:** simultaneously learn the product, design, and execute tests based on observed results; record charter, data, and findings so they can be reproduced.
- **Checklist-based testing:** use checklists of items to verify, such as access permissions, error messages, logging, recoverability, and data consistency.

Experience improves the ability to catch unexpected defects, yet should not replace requirement analysis and evidence logging. Findings from exploratory testing should be converted into reproducible cases when appropriate.

## 4. Combining Levels, Types, and Techniques in One Plan

Treat the three dimensions as three independent questions when planning:

| Classification Dimension | Question to Answer | Discount Code Example |
|---|---|---|
| Level | Which scope is being tested? | Integration testing between cart and promotion service. |
| Type | Which characteristic or objective is evaluated? | Functional testing of code application conditions. |
| Technique | Which method selects test cases? | Decision table for combinations of valid code, expiration, account, and order threshold. |

The same rule can be tested at multiple levels. At the component level, test the discount calculation function at amount boundaries. At the integration level, verify account data and subtotals are passed accurately between services. At the system level, run the full ordering flow. At the acceptance level, confirm the workflow and messages match sales policies.

A good plan does not need to repeat every test case at every level. Place checks closest to where defects can be caught earliest, then add integration and end-to-end checks to verify risks arising from component interactions.

## 5. Turning Requirements into Traceable Test Cases

A test case can be recorded with the following structure:

| Field | Content to Record |
|---|---|
| Test case ID | Unique, stable ID for reference, e.g., TC-COUPON-001. |
| Requirement / rule ID | Requirement or rule under test, e.g., REQ-COUPON-01. |
| Objective | Behavior or risk to verify. |
| Level and type | Testing scope and objective. |
| Technique | Method for selecting data or situations. |
| Preconditions | Account state, configuration, data, and environment needed. |
| Input data | Specific values, including boundary or invalid data. |
| Execution steps | Ordered actions sufficient for another person to reproduce. |
| Expected result | Observable, accurate, and verifiable outcome. |
| Actual result | Recorded during execution; compared against expected result. |
| Priority / risk | Execution order based on defect impact and likelihood. |
| Evidence | Logs, screenshots, API responses, or relevant data when needed. |

Condensed example:

| Attribute | Value |
|---|---|
| Test case ID | TC-COUPON-001 |
| Requirement | REQ-COUPON-01: Valid code gives 10% off orders from 500,000 VND, capped at 150,000 VND. |
| Level / type | Component testing / functional. |
| Technique | Boundary value analysis. |
| Preconditions | Code DISCOUNT10 is active and unexpired; account has not used the code. |
| Data | Merchandise subtotal 500,000 VND. |
| Execution steps | Calculate or request applying the code to the order with the subtotal above. |
| Expected result | Code accepted; discount amount is 50,000 VND; subtotal after discount is 450,000 VND. |

Expected results should be specific enough to distinguish right from wrong. "System processes successfully" is usually insufficient. Specify which status, amount, message, record, or response must appear.

A **traceability matrix** links requirements to test conditions, test cases, and execution results. Example:

| Requirement | Test Condition | Illustrative Test Case |
|---|---|---|
| REQ-COUPON-01: Meet minimum threshold | Immediately below, exactly at, and immediately above 500,000 VND | TC-COUPON-001, TC-COUPON-002, TC-COUPON-003 |
| REQ-COUPON-02: 10% off, capped at 150,000 VND | Points before, at, and after hitting the cap | TC-COUPON-004, TC-COUPON-005, TC-COUPON-006 |
| REQ-COUPON-03: Code within validity period | Valid, expired, and disabled codes | TC-COUPON-007, TC-COUPON-008, TC-COUPON-009 |
| REQ-COUPON-04: One use per account | Unused and already used code | TC-COUPON-010, TC-COUPON-011 |

The matrix helps answer two key questions: does every requirement have corresponding tests, and which requirement is each test case proving? When requirements change, you can identify which test cases need updating or re-running. When a test case no longer links to any requirement or risk, examine whether it still serves a clear testing purpose.

## 6. Risk-Based Test Design and Prioritization

Not all features carry the same importance. Risk-based testing prioritizes areas where defects are likely to occur and cause severe consequences.

Risk can be assessed using two factors:

- **Likelihood:** probability or ease of defects arising, based on complexity, recent changes, defect history, and dependency count.
- **Impact:** consequences for users, revenue, data, operations, compliance, or reputation if a defect occurs.

A simple ranking approach is risk score = likelihood × impact, using a scale agreed upon by the team. Scores aid discussion and prioritization; they do not replace professional judgment.

Example:

| Area | Likelihood | Impact | Illustrative Priority | Rationale |
|---|---|---|---|---|
| Calculating discount and payable total | Medium | High | High | Could make customers pay the wrong amount. |
| Checking expired code | Medium | High | High | Could allow applying promotions against policy. |
| Displaying rarely used help text | Low | Low | Lower | Limited impact on primary transactions. |
| Sending duplicate payment events | Medium | High | High | Risks updating status or recording transactions wrongly. |

When prioritizing, balance coverage and execution cost. Payment flows, authorization, sensitive data, and financial calculations generally need early testing and re-testing after changes. Lower-risk areas still need appropriate checks, though potentially with smaller scope.

Risk also guides technique selection. Rules with many combined conditions suit decision tables; stateful workflows suit state transition testing; numeric inputs with thresholds suit equivalence partitioning and boundary values. Recently changed areas or those with defect history may warrant additional exploratory and regression testing.

## 7. Practical Test Design Workflow

The following sequence can be applied to a requirement or feature:

1. **Read and clarify requirements:** identify actors, goals, rules, preconditions and postconditions, exceptions, data limits, and acceptance criteria. Log ambiguities for business owners to confirm.
2. **Identify test conditions:** break requirements into verifiable behaviors. Separate happy paths, alternative flows, errors, and related rules.
3. **Select level:** determine whether component, integration, system, or acceptance is the right place to verify each risk.
4. **Select test type:** decide whether to evaluate functional, non-functional, structural, or change-impact aspects.
5. **Select design techniques:** use equivalence partitioning, boundary values, decision tables, state transitions, use cases, white-box criteria, or experience depending on requirement nature.
6. **Create test data and expected results:** choose representative, boundary, invalid, and critical combined data. Pre-calculate results or identify authoritative sources for comparison.
7. **Assess risk and prioritize:** consider likelihood, impact, dependencies, defect history, and testing cost.
8. **Establish traceability and review:** link test cases to requirements; check clarity, reproducibility, needed independence, and coverage gaps.

Before handoff, verify that each test case has suitable preconditions, specific input data, executable steps, measurable expected results, and links to requirements or risks. Also ensure critical rules have both acceptance and rejection cases, and that risky boundaries, state transitions, and processing branches have been examined.

## 8. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Test level and test type are the same thing. | Level refers to target scope; type refers to the evaluated objective or characteristic. |
| System testing covers everything, so component testing is unnecessary. | Small-scope testing catches and localizes defects early; system testing verifies overall behavior. |
| Having test cases for every requirement means sufficient coverage. | Inspect test case quality and the conditions, boundaries, combinations, states, and risks they actually verify. |
| Black-box testing requires no business understanding. | Black-box techniques still require clear enough requirements and rules to determine inputs and expected results. |
| High statement coverage means the product is correct. | Structural coverage only shows which code parts executed per criteria; it does not prove business outcomes are right. |
| Regression testing and confirmation testing are identical. | Confirmation focuses on a fixed defect; regression hunts for unintended side effects of changes. |
| More test cases automatically mean higher quality. | Test cases need clear objectives, behavior-distinguishing data, and defect-detection value; many duplicates raise cost while adding little coverage. |

## Conclusion

Test levels, test types, and design techniques are three distinct dimensions of the same activity. Picking the right level places checks in the proper scope; picking the right type focuses on the quality characteristic to evaluate; picking the right technique generates data and situations with high defect-detection power.

By combining equivalence partitioning, boundary values, decision tables, state transitions, and risk-based testing with test cases that have clear expected results and traceability, the team can build a leaner, more targeted test suite delivering more trustworthy evidence of product quality.
