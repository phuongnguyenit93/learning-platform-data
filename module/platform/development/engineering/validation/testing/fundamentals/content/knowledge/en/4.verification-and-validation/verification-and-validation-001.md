# Verification: Checking the Product Against the Specification

Suppose a promo code feature returns a payment total of **747,000 VND**, whereas the agreed documentation specifies **750,000 VND** for the same cart and shipping fee. To conclude whether the software is right or wrong, the tester must identify the **applicable specification**, **execution conditions**, **expected result**, and **observed evidence**. This activity belongs to **verification**: finding evidence that a product or work product meets its specified requirements.

In software testing fundamentals, verification is an essential perspective alongside validation (confirming fitness for intended use), static/dynamic testing, test case design, defect management, and risk-based coverage assessment. This lesson focuses on how to **compare outputs against the specification in a verifiable way**, from requirements to source code and running systems.

## 1. Learning Objectives

After this lesson, you can:

1. Explain verification and clearly state the specification, target object, conditions, criteria, and evidence of a verification activity.
2. Distinguish the goal of verification from validation without rigidly tying them to a single phase or testing technique.
3. Choose verification activities suited to requirements documents, designs, source code, APIs, user interfaces, and non-functional attributes.
4. Turn verifiable requirements into test conditions, test cases, test data, and clear **test oracles**.
5. Establish traceability between requirements and evidence, detect coverage gaps, and report discrepancies accurately.
6. Identify the limits of a “verified” conclusion when specifications are ambiguous, tests lack coverage, or environments are not representative.

## 2. What Is Verification?

**Verification** is the confirmation, through **objective evidence**, that **specified requirements have been fulfilled**. In software development, the target object can be a document, design, code snippet, build, API, entire system, or a configuration/deployment artifact.

An easy question to remember is:

> **“Are we building the product right according to the established specification?”**

This phrasing is helpful for beginners, but it must be understood completely: it is not only the final product that gets verified. A design can be verified against approved requirements; source code can be verified against the design and business rules; deployment configuration can be verified against environment standards.

In a verification activity, five questions must be answered:

| Component | Question | Example |
|---|---|---|
| **Target of verification** | What is being evaluated, and which version? | Pricing calculation API of build 2.4.1 |
| **Basis / specification** | Which requirements must be met? | 10% discount on merchandise subtotal, capped at 100,000 VND, no discount on shipping fee |
| **Conditions** | Which conditions, states, and data apply? | Valid promo code, merchandise subtotal 800,000 VND, shipping fee 30,000 VND |
| **Method** | How is evidence collected? | Formula review, running unit tests, or calling the API |
| **Result and evidence** | What was observed and how does it compare against criteria? | API returned 747,000 VND; expected is 750,000 VND; save response and version |

If no requirement has been identified as the basis, a test can help **explore behavior**, but it is not yet enough to conclude whether that behavior is **right or wrong according to the specification**.

### 2.1. What Can a “Specification” Be?

A specification is not just a long document file. Valid bases can include:

- Agreed functional requirements, user stories, and **acceptance criteria**.
- Business rules with input/output examples and decisions from an authorized stakeholder.
- Interface/API specifications: data types, error states, contracts, and compatibility rules.
- Approved design or architecture: data flows, protocols, consistency.
- Non-functional requirements with clear measurement levels: performance, security, reliability, usability.
- Applicable organizational standards, contracts, and legal/regulatory constraints.

A requirement that can be verified must be **clear, non-contradictory, observable or measurable**, and have defined pass/fail criteria. The requirement source must have a version, applicable scope, and confirmation from an authorized person when needed.

For example, “the system must be fast” is not sufficient for consistent verification; “95% of quote requests must respond within 2 seconds under sustained load of 100 requests/second on the specified environment” can become a measurable criterion.

### 2.2. Verification Does Not Mean “Only Running Tests”

Verification can be performed using:

1. **Review/inspection:** reading documents, designs, code, or configurations and checking them against requirements.
2. **Static analysis:** using tools or logical analysis to find rule violations without executing the program.
3. **Dynamic testing:** running the software under selected conditions and comparing actual against expected results.
4. **Analysis/measurement:** proving attributes via performance measurements, log inspection, configuration tracing, or other suitable technical analyses.

Some organizations use the term verification primarily for review activities; some use it for all forms of demonstrating compliance. In this lesson, understand it by **the goal of checking against requirements and evidence**, not limited to a single technique.

## 3. Distinguishing Verification and Validation

The two activities are commonly remembered through a pair of questions:

- **Verification:** “Are we building the product right?” — **Does the product/result meet the specified requirements?**
- **Validation:** “Are we building the right product?” — **Does the product fit the intended needs and purpose in the real-world context?**

| Perspective | Verification | Validation |
|---|---|---|
| Focus | Degree to which **specified requirements** are met | Degree to which **intended use needs** are met |
| Primary basis | Specifications, contracts, standards, acceptance criteria | User goals, operational context, business needs |
| Question | “Did we build it as specified?” | “Does what was specified and built solve the right problem?” |
| Example | Promo code formula returns 750,000 VND as required | Do the promo policy and checkout experience help customers buy easily and clearly understand costs? |
| Common evidence | Reviews, test cases with expected results, measurements against defined thresholds | User surveys/research, real-world usage trials, acceptance testing against intended purpose |
| Possible conclusion | Conforms / does not conform to requirements within the checked scope | Fit / not yet fit for intended use in the evaluated context |

Example: a specification requires customers who want to cancel an order to call by phone. The system provides the right phone number, connects the call, and records the cancellation request per the workflow. **Verification may pass** because the feature follows the specification. However, a survey may reveal that users need quick self-service cancellation in the app; in that case, **validation may fail** because the solution does not meet the intended need.

The reverse can also happen: a prototype delivers a great experience in user trials but still violates a committed security requirement or retention rule; favorable validation **does not eliminate** a verification discrepancy.

**Note:** both verification and validation can occur early or late in the development lifecycle; both can use reviews, analysis, or dynamic testing. Acceptance testing can simultaneously provide evidence for both if it checks approved criteria **and** real-world needs. Do not equate “verification = unit testing” or “validation = UAT” in every case.

### 3.1. How Does Verification Relate to QA, QC, and Testing?

- **QA (Quality Assurance)** establishes and improves ways of working to build confidence, such as requiring every user story to have verifiable acceptance criteria before development.
- **QC (Quality Control)** evaluates whether outputs meet quality criteria, such as checking a build against release conditions.
- **Testing** provides methods and evidence to detect discrepancies, including static reviews and dynamic execution.
- **Verification** describes the **purpose** of many QC/Testing activities: demonstrating that outputs conform to specified requirements.

Therefore, the same activity of “calling an API and comparing the response with the contract” can be **dynamic testing**, serve as **QC evidence**, and simultaneously fulfill **verification**. The classification depends on the question being answered, not on the job title of the person performing it.

## 4. Verification Across Work Products

Verification should begin **as soon as an evaluable artifact exists**, rather than waiting for the complete system.

| Artifact / Target Object | Comparison Basis | Verification Activity | Evidence |
|---|---|---|---|
| Detailed requirements | Higher-level goals, business rules, and requirement quality standards | Review consistency, completeness, testability, and traceability | Discrepancy list, review minutes, clarification decisions |
| Payment processing design | Pricing, retry handling, data, and security requirements | Review formulas, state diagrams, error flows, integrity | Review checklist, diagrams, and approval decisions |
| Source code | Design, coding standards, and component criteria | Code review, static analysis, unit tests | Diffs, analysis results, unit test reports |
| Integration APIs | API contract, functional requirements, and data rules | Check requests/responses, error states, boundary data | API test suite, logs, contract checks |
| Complete system | Functional / non-functional requirements | System testing, performance and security testing per requirements | Execution results, measurements, defect reports |
| Deployment configuration | Configuration baseline, access permission requirements, operational parameters | Cross-check environment, permissions, configuration variables | Version list, verified configurations, deployment logs |

For example, reviewing a requirements document helps uncover a formula missing a rounding condition **before writing code**. This is verifying the quality of an intermediate work product. If a document is merely ambiguous without a defined expected result, the requirement must be clarified before concluding whether the implementation is right or wrong.

## 5. An Actionable Verification Process

A lean yet traceable process consists of seven steps:

### Step 1 – Lock Down the Target Object, Version, and Scope

Specify the component/flow under evaluation, build ID, commit, configuration, and environment. Verifying an API on an old build does not automatically prove the new release behaves the same way.

Example: “API **POST /checkout/quote**, build **2.4.1**, staging environment with the prepared discount dataset.”

### Step 2 – Select the Right Specification Version

Obtain the approved and effective requirements for the target under test. Check whether requirements have changed, conflict, or omit key parameters.

If a requirement says “10% off the order total” without stating whether the order total includes shipping, **do not invent an expected result and conclude the product is defective**. Log the clarification issue, align on the interpretation, and update the baseline under change control.

### Step 3 – Decompose Requirements into Testable Conditions

Turn each rule into clear propositions: which data, which limits, which states, and which outcomes. For “maximum discount 100,000 VND”, you must at minimum check **below, at, and above** the threshold to catch boundary errors.

For non-functional requirements, specify the measurement unit, tool, load volume, configuration, measurement window, and pass threshold.

### Step 4 – Choose the Method and Design Evidence

Select review, static analysis, dynamic testing, measurement, or a combination. Pre-determine the **test oracle** source (approved specification, API contract, independent calculation, accepted regulation), test data, input state, and how actual results will be recorded.

Design test cases that **distinguish a correct implementation from an incorrect one**; do not pick only easy-to-run data.

### Step 5 – Execute Under Controlled Conditions

Prepare accounts, data, system clock, service dependencies, and configuration sets. Run the checks and record expected and actual results, logs, screenshots, or measurement data.

Re-running a check under different conditions without recording changes can make results non-comparable.

### Step 6 – Evaluate Conformance and Classify Discrepancies

Compare actual against expected for each criterion. A failing test result may be caused by a **product defect**, or it may come from an invalid **test oracle**, script, data, or environment. Investigate before assigning blame.

Distinguish clearly:

- **Pass:** evidence conforms to criteria **within the tested scope and conditions**.
- **Fail:** evidence of deviation from applicable criteria.
- **Blocked / Inconclusive:** missing data, broken environment, ambiguous requirement, or not executed.
- **Not tested:** outside execution scope; must never be counted as pass.

### Step 7 – Record Conclusions with Limitations and Traceability

Link each requirement to reviews/tests/measurements and outcomes. Report counts of passed, failed, and blocked cases, uncovered risks, and related defects.

A properly scoped conclusion: “**R-F01 and R-F04 were verified by T01 on build 2.4.1 in staging; T01 passed. Live production payment paths have not been verified.**”

Never claim “the product has been completely verified” simply because a set of test cases passed.

## 6. End-to-End Scenario: Verifying a Promo Code Quote Feature

Suppose an e-commerce system has a checkout quote endpoint. The team agrees on a specification with numbered requirement IDs as follows:

| Requirement ID | Agreed Specification | Verifiable Criterion |
|---|---|---|
| **R-F01** | With a valid **SAVE10** code, apply a 10% discount on the **merchandise subtotal** | Pre-cap discount equals 10% of the merchandise subtotal per the rounding rule |
| **R-F02** | Discount must not exceed **100,000 VND** | Discount is the lesser of the rounded 10% amount and 100,000 VND |
| **R-F03** | Currency is represented in **whole VND**; fractional parts of the discount are **rounded down (floor)** | For inputs producing decimals, the result is not rounded up |
| **R-F04** | No discount applies to the **shipping fee**; shipping is added after discount | Payment total = merchandise subtotal − discount + shipping fee |
| **R-F05** | Code is invalid if the check timestamp in **UTC is greater than or equal to** the expiry timestamp in UTC | An expired code yields no discount and returns appropriate status info |
| **R-NF01** | Under 100 requests/second sustained for 5 minutes on the agreed performance environment, **p95 latency ≤ 2 seconds** | Measured from client, with representative test data, sample report, and configuration |

These rules are **exercise specification assumptions**, not a universal policy for every shopping website. Real systems also need rules for taxes, negative amounts, stacked promotions, account eligibility, cross-service rounding, and other cases.

### 6.1. Building the Test Oracle Before Execution

For a valid code, expected values are calculated independently:

~~~text
raw_discount = floor(tien_hang * 10 / 100)
discount     = min(raw_discount, 100000)
total        = tien_hang - discount + phi_van_chuyen
~~~

For an expired code, **discount = 0**; the remaining total calculation rules stay the same. All values use whole VND units.

Preconditions for these pricing checks: cart data is valid, code is actually accepted by the system, no additional promotions or taxes/fees apply, and the rule version matches the agreed specification.

### 6.2. Designing Test Cases and Expected Results

| Test ID | Merchandise Subtotal | Shipping Fee | Code Condition | Expected Discount | Expected Total | Focus Requirements |
|---|---:|---:|---|---:|---:|---|
| **T01** | 800,000 VND | 30,000 VND | Valid SAVE10 | 80,000 VND | **750,000 VND** | R-F01, R-F04 |
| **T02** | 1,500,000 VND | 30,000 VND | Valid SAVE10 | 100,000 VND | **1,430,000 VND** | R-F02, R-F04 |
| **T03** | 1,000,000 VND | 30,000 VND | Valid SAVE10 | 100,000 VND | **930,000 VND** | R-F02 at threshold |
| **T04** | 999,999 VND | 1 VND | Valid SAVE10 | 99,999 VND | **900,001 VND** | R-F03, R-F04 |
| **T05** | 800,000 VND | 30,000 VND | Check time **equals** expiry time | 0 VND | **830,000 VND** | R-F05 at boundary |
| **T06** | 800,000 VND | 30,000 VND | One second before expiry time (UTC) | 80,000 VND | **750,000 VND** | R-F05 before boundary |

Calculation for T04: **floor(999,999 × 0.1) = 99,999**, so **999,999 − 99,999 + 1 = 900,001 VND**. T03 tests the exact threshold value; T02 tests the discount cap above the threshold.

For T05–T06, you must **freeze time** using a mock clock or controlled configuration, and lock down how UTC timestamps are passed. Relying on the live wall clock at execution time makes time-boundary tests flaky and hard to reproduce.

R-NF01 requires a separate performance check (e.g., **T07**) with an appropriate load generator and measurement: run 100 requests/second for 5 minutes on the agreed configuration, and report p95 and request errors. **Meeting the threshold under these conditions does not imply meeting it at every load level or in other environments.**

### 6.3. Why Choose Data Capable of Revealing Defects?

Suppose the code mistakenly calculates the discount on the shipping fee as well:

~~~python
def tinh_bao_gia_loi(tien_hang: int, phi_van_chuyen: int) -> int:
    # Defect: includes shipping fee in the discount base.
    giam_gia = min((tien_hang + phi_van_chuyen) * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen
~~~

With T01, the buggy code calculates an **83,000 VND** discount and returns **747,000 VND** instead of 750,000 VND, so the test can detect a failure. However, with a **shipping fee of 0**, both the buggy and correct formulas give the same result. With T02, both formulas hit the 100,000 VND cap, so the test **still passes even though the defect exists**.

Conclusion: test cases must distinguish **expected behavior** from **plausible faulty implementations**. A high number of passing tests does not guarantee the system is defect-free.

### 6.4. Unit Tests Illustrating Comparison Against Specification

The correct logic version, assuming the code has already been validated:

~~~python
def tinh_bao_gia(tien_hang: int, phi_van_chuyen: int) -> tuple[int, int]:
    # Inputs are non-negative whole VND amounts; SAVE10 code is already valid.
    giam_gia = min(tien_hang * 10 // 100, 100_000)
    tong_thanh_toan = tien_hang - giam_gia + phi_van_chuyen
    return giam_gia, tong_thanh_toan


def test_giam_chi_tinh_tren_tien_hang():
    assert tinh_bao_gia(800_000, 30_000) == (80_000, 750_000)


def test_muc_tran():
    assert tinh_bao_gia(1_500_000, 30_000) == (100_000, 1_430_000)


def test_tai_nguong_tran():
    assert tinh_bao_gia(1_000_000, 30_000) == (100_000, 930_000)


def test_lam_tron_xuong():
    assert tinh_bao_gia(999_999, 1) == (99_999, 900_001)
~~~

Assertions take expected results from **approved requirements and independent calculations**. Never compute expected values by calling the very function under test, because that only repeats the software's own logic.

These unit tests verify **component logic within assumed boundaries**, not the entire business flow: SAVE10 validity, expiry timestamps, API responses, database persistence, shipping service integration, and duplicate-transaction protection must be checked by other appropriate methods.

### 6.5. Verifying Both Design Documents and API Contracts

You do not always have to run the application to verify requirements:

- **Design review:** check pricing diagrams against R-F01–R-F04; ensure the shipping fee is only added to the total **after** applying the discount.
- **Code review:** directly inspect operation order, integer division, cap limits, and monetary data handling.
- **API checks:** send a request with data equivalent to T01, comparing **discount**, **shippingFee**, **total**, code status, and data types against the API contract.
- **Cross-service checks:** compare the amount displayed in the UI, returned by the API, saved in the order database, and sent to payment. Each component may be individually correct while the data mapping between them is wrong.
- **Performance measurement:** use the method and conditions defined in R-NF01, saving p95 alongside sample count, error rate, and environment info.

Verification can rely on **multiple layers of evidence**, especially for rules involving money, personal data, access permissions, or legal requirements.

## 7. Traceability: How Do We Know Which Requirements Are Verified?

A **Requirements Traceability Matrix (RTM)** links requirements to verification activities, outcomes, and defects. A simple example:

| Requirement ID | Evidence or Check | Hypothetical Result | Notes |
|---|---|---|---|
| R-F01 | Formula review; T01 | Pass | Covers 10% discount in the normal case |
| R-F02 | T02, T03 | Pass | Checked at/above the cap threshold |
| R-F03 | T04 | Pass | Checked floor rounding case |
| R-F04 | T01, T02, T04 | **Fail** if build includes shipping fee | Link defect and re-verify after fix |
| R-F05 | T05, T06 | Blocked if clock cannot be controlled | Insufficient evidence to conclude |
| R-NF01 | T07 load test | Not run | No conclusion on performance yet |

**The statuses in the table are illustrative examples only**, not the results of an executed system. In a real project, each row must point to a specific test run/review/report with a concrete version and execution timestamp.

### 7.1. What Does Requirements Coverage Mean?

A reference formula:

~~~text
ty_le_yeu_cau_co_bang_chung =
    so_yeu_cau_co_it_nhat_mot_bang_chung_hop_le
    / tong_so_yeu_cau_trong_pham_vi * 100%
~~~

However, **having a linked test** does not mean **it has been tested enough**. A requirement with multiple branches, boundary conditions, and risks may need several different verification activities. A high rate of linked tests also does not mean a high **pass** rate: failed, blocked, or not-run cases must be reported clearly.

For critical features, add the dimensions **risk × test condition × execution status**. For example: R-F04 directly affects customer money; missing a test case with a positive shipping fee is a more severe gap than missing a low-impact test about label styling.

### 7.2. How Much Coverage Is Enough?

There is no single number applicable to every project. A team can base its judgment on:

1. Criticality and risk level of the requirement.
2. Complexity, boundary conditions, states, integrations, and rate of change.
3. Contractual, legal, or mandatory standard requirements.
4. Existing evidence, open defects, and detectability in production operations.
5. Cost and benefit of additional checks, plus residual risk accepted by an authorized stakeholder.

When making a release decision, present **which requirements passed**, **which cases have not run**, **which discrepancies remain**, and **potential impacts**, rather than stating only the total count of passing tests.

## 8. When Checks Do Not Match: Handling Discrepancies

If T01 returns 747,000 VND instead of 750,000 VND, the first conclusion is:

> “Under T01 conditions, the behavior of the tested build **does not conform to R-F01/R-F04**; expected 750,000 VND, actual 747,000 VND.”

There is not yet enough evidence to immediately conclude the root cause is a specific line of code. Proceed with:

1. **Verify the requirement:** confirm the specification is the right version and non-contradictory; expected 750,000 VND is confirmed.
2. **Check environment/data:** right code type, right cart, right shipping fee, no other promotions, right build.
3. **Reproduce:** re-run with recorded data; try a variant changing only the shipping fee.
4. **Collect actuals:** request/response, stored state, timestamps, logs, test ID, and reproduction context.
5. **Log the defect:** describe the observation and impact; distinguish suspected cause from verified cause.
6. **Fix and confirm:** review the fix, re-run T01 (re-test/confirmation test) and tests at risk of impact (regression tests).

### 8.1. Suitable Report Template

| Field | Illustrative Value |
|---|---|
| Title | SAVE10 applies discount to shipping fee as well, making payment total lower than specified |
| Requirement | R-F01, R-F04 |
| Build/environment | Record exact build ID, configuration, and actual environment |
| Conditions | Valid SAVE10; merchandise subtotal 800,000 VND; shipping fee 30,000 VND; no other promotions |
| Reproduction steps | Create cart → apply code → get quote via API or UI |
| Expected | Discount 80,000 VND; payment total 750,000 VND |
| Actual | Discount 83,000 VND; payment total 747,000 VND |
| Evidence | Redacted request/response, logs, and test run |
| Impact | Risk of miscalculating charges on orders with a positive shipping fee |
| Status | Newly logged, awaiting triage and processing per workflow |

**Never include passwords, tokens, payment details, or raw personal data in bug reports.** If you do not have access to inspect the code, write “suspected wrong discount base calculation” rather than asserting the root cause.

### 8.2. Error, Defect, and Failure in Verification

- **Error:** the implementer misunderstood the “discount on merchandise subtotal” rule.
- **Defect:** the formula in code adds the shipping fee into the discount base.
- **Failure:** during T01 execution, the software returned 747,000 VND instead of 750,000 VND.

Verification via review can catch a **defect** before running the software; verification via dynamic testing can observe a **failure**, thereby providing evidence to investigate the defect. Finding no failures in executed tests **does not prove there are no defects**.

## 9. Common Pitfalls in Verification

### 9.1. Missing or Contradictory Specifications

Two readers looking at “code expires at end of day” may interpret time zones, 23:59:59 boundaries, or exact expiry moment behavior differently. Without clear rules, test results **cannot have a reliable oracle**. The right action is to raise questions, request confirmation, update the specification, and only then verify the corresponding behavior.

### 9.2. Specification Does Not Match Real Needs

Verification can pass completely against a specification that fails to solve real user needs. For instance, the specification allows promo codes without clearly displaying the discounted amount; the software follows every pricing rule, yet users still do not understand the amount to pay. **Validation** is needed to evaluate fitness for intended use.

### 9.3. Expected Results Taken from the Software Itself

If a tester takes the 747,000 VND output from the running build and uses it as the expected value for subsequent tests, every test may pass even though the formula is wrong. Calculate expected values from approved rules, independent sources, or verified results.

### 9.4. Data Testing Only the Happy Path

A test case with zero shipping fee fails to distinguish between the right and wrong discount formulas. You need boundary data, invalid inputs, before/after states, retries, concurrency races, and high-risk condition combinations.

### 9.5. Ignoring Environment, Version, and Configuration

Test results from an environment with stubbed data, overly broad permissions, or mocked dependent services may not reflect real integration behavior. Always state context and inference limits clearly.

### 9.6. Equating “Tested” with “Passed”

A requirement with unexecuted test cases only has a **test plan**, not execution evidence. Blocked, skipped, or failed tests require distinct statuses. For reviews as well, you must know whether the review is complete, which issues remain open, and which criteria remain unproven.

### 9.7. Believing Automation Is Always Enough

Automation helps repeat checks quickly and consistently, but test scripts can still have wrong oracles, miss risks, or become flaky due to data/timing issues. Reviews, targeted manual testing, and automated checks must work together based on the target object's characteristics.

## 10. Risk-Based Verification and Release Decisions

For payments, violating a pricing formula can directly affect money and reconciliation data. A team may require **multi-layered evidence**: rule reviews, unit tests, integration tests, and system tests across UI/API/orders. For a low-impact decorative label, fewer verification layers may be needed.

| Risk | Priority Verification Activity | Evidence to Keep |
|---|---|---|
| Miscalculating total | Formula review and boundary tests, with/without shipping, discount cap | Test oracle, unit/integration results, actual amounts |
| Mishandling expired codes | Time rule review and tests before/at/after expiry | UTC timestamps, clock configuration, responses |
| Duplicate transactions on retry | Idempotency review, retry and concurrency tests | Transaction IDs, persisted state, logs |
| Unauthorized access | Permission checks per requirements and integration tests | Role–permission matrix, deny/allow results |
| Unmet performance | Load measurement per specification with representative data | p95, error rate, throughput, and environment config |

**Severity** describes the impact if a deviation occurs; **priority** describes the order in which it must be addressed in the current situation. Verification gathers compliance evidence, while the **decision to accept risk** belongs to the authorized release owner per project policy.

A useful exit criterion might be: requirements affecting money and access permissions have been verified with high-priority checks; no severe unresolved or formally unaccepted discrepancies remain; blocked tests and residual risks are explicitly stated.

One cannot conclude “proven bug-free” from a single verification pass. Evidence always carries a defined **scope, conditions, and confidence level**.

## 11. Practice Exercises

### Exercise 1 – Distinguish Verification vs. Validation

Classify the primary objective of each activity:

1. Reviewing a design against the requirement “each transaction is recorded at most once”.
2. Letting users try the quote feature and asking how easy to understand and useful it is in real work.
3. Calling the API with 800,000 VND merchandise subtotal, 30,000 VND shipping fee, and checking the 750,000 VND total against R-F01/R-F04.
4. Checking deployment permission settings against the approved authorization matrix.
5. Examining whether the policy requiring customers to call by phone to cancel an order fits their usage needs.

**Reference Answer:** (1) verification via review; (2) validation against usage needs; (3) verification via dynamic testing; (4) configuration verification; (5) validation. A single activity can serve both purposes if it simultaneously evaluates requirement compliance and fitness for intended use.

### Exercise 2 – Turn an Ambiguous Requirement into a Verifiable One

The specification states: **“The quote page responds quickly and promo codes apply accurately.”**

List at least three pieces of information that must be clarified to design verification.

**Hint:** specify the discount formula and base, discount cap, rounding rule, code validity conditions, maximum response time or percentile, measurement load, environment configuration, and sample data. Then write acceptance criteria with concrete expected outcomes.

### Exercise 3 – Design Boundary Tests

Specification R-F02 states a 10% discount up to 100,000 VND. With a 30,000 VND shipping fee and a valid code, calculate the payment total for carts of **999,990 VND**, **1,000,000 VND**, and **1,000,010 VND**.

| Merchandise Subtotal | Expected Discount | Total Payable |
|---|---:|---:|
| 999,990 VND | 99,999 VND | **929,991 VND** |
| 1,000,000 VND | 100,000 VND | **930,000 VND** |
| 1,000,010 VND | 100,000 VND | **930,010 VND** |

Values on both sides of the threshold help detect cap application and boundary condition bugs. However, you still need a test case with a positive shipping fee below the cap to catch mistakenly discounting shipping.

### Exercise 4 – Evaluate Insufficient Evidence

A team reports: “**100% of requirements have test cases, all tests passed, the product is verified.**” What additional information should you ask before accepting this conclusion?

**Hint:** you need to know which requirement version was used, which tests actually ran, the environment/build, data and boundary cases, oracle quality, skipped/blocked tests, open defects, non-functional scope, and uncovered risks. **100% of requirements linked to tests does not mean 100% of conditions/risks have been successfully verified.**

### Exercise 5 – Build a Simple Traceability Matrix

A login service has three requirements: (A) valid password returns a token, (B) wrong password returns no token, (C) locked account cannot log in. Write at least one test case for each requirement with preconditions, actions, expected results, and requirement links.

**Sample Answer:** A → active account, enter valid password → receive valid token; B → active account, enter wrong password → receive no token, specified error response; C → locked account, enter valid password → rejected per specification. In practice, also clarify rate limits, token management, security messages, and post-unlock state.

## 12. Project Application Checklist

- [ ] Clearly identified the **target object, version, and environment** of the verification activity.
- [ ] Reference requirements are locked down with source and version; ambiguities have been clarified.
- [ ] Reliable test oracles or quantitative criteria exist for every condition.
- [ ] Selected appropriate methods: review, static analysis, dynamic testing, measurement, or a combination.
- [ ] Test data covers main flows, boundaries, invalid inputs, states, and critical risks.
- [ ] Evidence includes expected–actual records and review/test results with reproducibility.
- [ ] Traceability exists from requirements to verification activities and actual results.
- [ ] Clearly distinguishes **pass**, **fail**, **blocked**, and **not run**.
- [ ] Discrepancies have defect reports and impact levels; fixes have confirmation and regression checks.
- [ ] Conclusions explicitly state **verified scope**, unassessed areas, and residual risks.

## 13. Key Takeaways

**Verification is confirming with evidence that specified requirements are fulfilled.** For verification to be meaningful, there must be a **sufficiently clear basis**, **defined target and conditions**, **suitable method**, **comparable results**, and **traceability to each requirement**.

Verification can take place from reviewing specifications, designs, and source code to running tests and measuring system characteristics. **Verification** answers “did we build it right according to the requirements?”, while **validation** answers “does the solution meet real usage needs?”. Both perspectives are required to avoid both implementing the specification incorrectly and accurately building a product users do not need.

Good verification results always state their limits honestly: **which requirements passed, under which conditions, by what evidence, and what risks remain**. This is the foundation for test design, choosing manual/automated checks, assessing coverage, and making risk-based quality decisions.
