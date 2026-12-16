# Relationship Between Test Analysis, Test Design, and Test Implementation/Execution

A valuable test suite must move from requirements to results along a chain that can be explained and traced. Test analysis determines **what needs to be tested**; test design determines **which cases to test with and what to expect**; test implementation prepares **how to organize and enable running those cases**. Test execution runs them, records results, and feeds information back to earlier activities.

The first three activities have distinct outputs yet are tightly connected. If analysis misses a business rule, design cannot create a test case for that rule. If design fails to specify data and expected results, implementation cannot easily build reliable execution scripts. If implementation prepares the wrong environment or data, execution results do not accurately reflect product quality.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, the objective is to turn requirements and business rules into test cases with clear inputs, expected results, and traceability. Techniques such as equivalence partitioning, boundary value analysis, decision tables, state transitions, and risk-based testing give this process meaningful coverage rather than merely increasing test case count.

## 1. The Big Picture

| Activity | Key Question | Core Work | Typical Outputs |
|---|---|---|---|
| Test analysis | What needs to be tested? | Read test basis, identify test conditions, assess testability, find unclear points, and identify risks | Test conditions, rules to verify, risks, questions to clarify |
| Test design | How should it be tested? | Select techniques, specify data, test steps, and expected results; build test cases | Test cases, test data, coverage criteria, links to requirements |
| Test implementation | What needs to be prepared to run? | Organize test cases, build procedures or scripts, prepare data and environments, determine execution order | Test procedures, test scripts, test suites, ready data and environments |
| Test execution | How does the actual system respond? | Run tests, compare actual results with expected results, record evidence, and report defects | Run results, logs, evidence, defect reports, completion status |

These terms describe different work objectives, not necessarily four strictly separated calendar phases. In Agile or CI/CD teams, they often happen iteratively and overlap. A test case might be designed during refinement, implemented as a script in the same sprint, and run automatically on every integration. Regardless of how the process is organized, keep the outputs of each activity distinct so you know where testing decisions originate.

### 1.1. Workflow and Feedback Loop

~~~mermaid
flowchart TD
    A["Test Basis<br/>Requirements, acceptance criteria, business rules"] --> B["Test Analysis<br/>Conditions, risks, unclear points"]
    B --> C["Test Design<br/>Test cases, data, expected results"]
    C --> D["Test Implementation<br/>Procedures, scripts, suites, environment"]
    D --> E["Test Execution<br/>Run and collect results"]
    E --> F["Result Evaluation<br/>Pass, fail, blocked, defect"]
    F --> B
    F --> C
    F --> D
~~~

The return arrows represent the feedback loop. Execution results can reveal that requirements are still ambiguous, test cases lack conditions, prepared data is incorrect, or the environment falls short. The testing team needs to loop back to the right activity to address the root cause. For example, if the timezone used for voucher expiration is unknown, that is a question to clarify during analysis; do not pick a timezone on your own and treat execution results as a conclusion about the product.

## 2. Test Analysis: Determining What Needs to Be Tested

Test analysis starts from the **test basis**: requirement documents, user stories, acceptance criteria, business processes, regulations, UI designs, or API contracts. Testers read these sources to find verifiable behaviors, input conditions, processing rules, states, outputs, and limits.

A single feature description often contains multiple test conditions. For instance, "eligible customers can apply a voucher to an order" is not specific enough to write test cases. You need to clarify what "eligible" means, whether the order value is calculated before or after shipping fees, which vouchers are accepted, how already-used vouchers are handled, and how the system responds when ineligible.

### 2.1. From Requirements to Test Conditions

Suppose we have the following illustrative business rules:

- The voucher applies only when in **ACTIVE** state.
- The account must belong to tier **GOLD** or **PLATINUM**.
- The merchandise subtotal before shipping fees must be 500,000 VND or more.
- The account has not already used that voucher.
- When valid, the system discounts 10% of the merchandise subtotal, up to a maximum of 100,000 VND.

From these rules, test analysis can identify the conditions to verify:

1. Does the system correctly distinguish eligible and ineligible membership tiers?
2. Is the merchandise subtotal threshold applied accurately, including at boundary values?
3. Does voucher status properly affect applicability?
4. Does the system prevent an account from reusing an already-redeemed voucher?
5. Are the discount percentage and maximum cap calculated accurately?
6. Does the subtotal used to evaluate the condition exclude shipping fees?

These are **test conditions**—aspects that can be tested. Conditions can be broken down into smaller conditions when rules are complex. For example, "calculate discount accurately" can split into calculating the percentage, applying the cap, and calculating the final payable amount.

### 2.2. Assessing Testability and Unclear Points

A requirement is only useful for testing when input data and observable outcomes can be determined. During analysis, record missing, contradictory, or ambiguous points.

For the voucher example, questions needing confirmation may include:

- Is the 500,000 VND threshold calculated on the merchandise total before or after other promotions?
- Does the voucher expire at the start or end of the configured timestamp? Which timezone is used?
- If the account lacks the required tier and the order is also below the threshold, which error does the system display first?
- When two requests to redeem the same voucher arrive nearly simultaneously, does the system guarantee only one succeeds?
- By which rule is the discount amount rounded?

These questions directly affect expected results. Testers should record the question, its impact, and the person responsible for confirming it. Do not silently turn a personal assumption into a product rule.

### 2.3. Linking Analysis to Risk

Not all conditions carry the same importance. Test analysis must consider defect likelihood and defect consequences. In the voucher example, a discount calculation bug or allowing duplicate redemptions could cause revenue loss; an instructional text display issue is less critical though it still affects user experience.

A simple way to prioritize is to evaluate:

- **Impact:** how severely could a defect cause financial loss, data corruption, regulatory violation, or business flow disruption?
- **Likelihood:** is the logic complex, frequently changed, heavy on integrations, or historically defect-prone?
- **Detectability:** is the defect easy to spot in operations, or could it silently persist?

Risk analysis results help the team decide which conditions need deeper design, earlier execution, or automation.

## 3. Test Design: Turning Conditions into Test Cases

Once what needs to be tested is determined, test design answers how to test it. A good test case states preconditions, input data, actions or execution steps, and expected results. Someone else can read the test case and understand why it exists, what to prepare, and on what basis to conclude pass or fail.

It is not a one-to-one mapping where each test condition needs only one test case. One condition may need multiple test cases to cover different data partitions, boundary values, rule combinations, and state transitions. Conversely, one test case can verify multiple conditions if that combination remains clear and easy to diagnose on failure.

### 3.1. Choosing Suitable Techniques

**Equivalence partitioning** divides the data domain into classes where values in the same class are expected to be processed similarly. For membership tier, there can be a **GOLD/PLATINUM** partition and a **SILVER/BRONZE/guest** partition. For voucher status, there is an **ACTIVE** partition and inactive partitions such as **DRAFT** or **EXPIRED**. Picking one or a few representatives from each partition reduces case count while still testing distinct behavior groups.

**Boundary value analysis** focuses on boundaries between partitions, where defects often arise from wrong comparison operators, rounding, or limit handling. With a merchandise subtotal threshold of 500,000 VND, representative values are 499,999, 500,000, and 500,001 VND. If the requirement specifies "500,000 VND or more", a value of exactly 500,000 must be accepted. Testing the exact threshold value helps catch defects using greater-than instead of greater-than-or-equal-to.

**Decision tables** fit when outcomes depend on multiple combined conditions. With the voucher, conditions include eligible membership tier, subtotal meeting threshold, active voucher, and unused by account. A decision table clarifies which combinations are accepted and which must be rejected. It also helps detect forgotten rules or combinations with undefined outcomes.

| Condition / Outcome | R1: valid | R2: wrong tier | R3: below threshold | R4: expired | R5: already used |
|---|---:|---:|---:|---:|---:|
| **GOLD/PLATINUM** tier | Yes | No | Yes | Yes | Yes |
| Merchandise subtotal >= 500,000 VND | Yes | Yes | No | Yes | Yes |
| Voucher **ACTIVE** | Yes | Yes | Yes | No | Yes |
| Voucher unused | Yes | Yes | Yes | Yes | No |
| **Expected outcome** | **Apply** | **Reject** | **Reject** | **Reject** | **Reject** |

The table above shows one valid case and four cases that change only one condition relative to the valid case. This selection isolates the effect of each individual condition. If the business has an error message priority rule or special handling for multiple simultaneous failures, corresponding combinations must be added; message order cannot be inferred from this table alone.

**State transition testing** fits when behavior depends on current state and state-changing events. For the illustrative voucher lifecycle, you can test transitioning from **DRAFT** to **ACTIVE** when published by an admin, and from **ACTIVE** to **EXPIRED** when the expiration time is reached. Verify both the post-transition state and voucher usage behavior in each state. A **DRAFT** or **EXPIRED** voucher must not be applied under the stated rules.

**Risk-based testing** determines testing depth and order based on risk. Cases involving miscalculating the maximum cap, redeeming a voucher twice, or applying a voucher after expiration typically deserve higher priority than a notification wording variant. This technique does not replace other design techniques; it helps choose where to invest depth and resources first.

### 3.2. Creating Test Cases with Inputs and Expected Results

A test case should have a stable identifier, objective, link to requirements or conditions, preconditions, data, execution steps, and expected results. When needed, add priority, test type, environment, and notes.

The example below illustrates part of a test suite for the voucher rules:

| ID | Data / Preconditions | Action | Expected Result |
|---|---|---|---|
| TC-VCH-01 | **GOLD** account; **ACTIVE**, unused voucher; merchandise subtotal 800,000 VND | Apply voucher | Applied; 80,000 VND discount; shipping fee excluded from discount basis |
| TC-VCH-02 | Same as TC-VCH-01 but merchandise subtotal 499,999 VND | Apply voucher | Rejected for not meeting minimum threshold |
| TC-VCH-03 | Same as TC-VCH-01 but merchandise subtotal exactly 500,000 VND | Apply voucher | Applied since threshold is "500,000 VND or more" |
| TC-VCH-04 | **SILVER** account; other conditions valid | Apply voucher | Rejected due to ineligible membership tier |
| TC-VCH-05 | Account already used the voucher; other conditions valid | Re-apply voucher | Rejected; no second redemption occurs |
| TC-VCH-06 | **EXPIRED** voucher; other conditions valid | Apply voucher | Rejected because voucher has expired |
| TC-VCH-07 | **GOLD** account; valid voucher; merchandise subtotal 1,500,000 VND | Apply voucher | Discount is 100,000 VND due to maximum cap |
| TC-VCH-08 | Voucher in **DRAFT** state | Attempt to apply before publishing | Rejected; after transitioning to **ACTIVE**, behavior must match remaining conditions |

TC-VCH-01 checks the success flow; TC-VCH-02 and TC-VCH-03 focus on both sides of the threshold; TC-VCH-04 through TC-VCH-06 verify each exclusion condition; TC-VCH-07 verifies the maximum discount cap; TC-VCH-08 tests state effects.

The test suite above does not invent rounding rules for fractional discounts, expiration timezones, or message precedence when multiple conditions fail. Those items must be confirmed in the test basis before writing precise expected results. This is an example of how good design loops back to analysis when missing information is discovered.

### 3.3. Defining Meaningful Coverage

Counting test cases does not fully tell design quality. Examine what the test suite actually covers:

- **Requirement coverage:** every critical requirement or acceptance criterion has related test cases.
- **Condition coverage:** each business condition has appropriate cases verifying true and false outcomes.
- **Boundary value coverage:** values immediately below, exactly at, and immediately above boundaries are tested.
- **Decision coverage:** critical decision branches and risky condition combinations are tested.
- **State and transition coverage:** valid states, transition events, and behaviors in key states are verified.
- **Risk coverage:** high-impact situations are prioritized and backed by test evidence.

Coverage levels must tie to the agreed scope and criteria. For example, the five-rule decision table above does not mean every combination of the four conditions has been tested. If full combinatorial coverage is needed, define that criterion explicitly and design enough cases; if using risk-based or single-condition coverage, document the boundaries clearly.

## 4. Test Implementation: Turning Test Cases into Executable Assets

Test implementation prepares the assets and operational conditions so test cases can be executed repeatedly. This step bridges design and actual execution.

### 4.1. Organizing Test Procedures, Test Suites, and Scripts

- **Test procedure** describes the sequence to execute one or more test cases, including setup, action steps, checks, and cleanup.
- **Test suite** groups test cases by objective, feature, risk level, or run timing, such as a suite testing voucher applicability conditions.
- **Test script** consists of instructions or code automating part or all of the actions and checks.
- **Test data** is the data required to establish preconditions and inputs, such as a **GOLD** account, an active voucher, and a cart with a specific subtotal.
- **Test environment** includes the application, dependent services, configuration, database, access permissions, and components needed to run tests.

Not every test case needs automation. A case can be run manually if actions are hard to automate or only require one-time verification. Conversely, stable, frequently repeated rules with deterministic outcomes are well suited for automation.

### 4.2. Preparing Data and Environments

For TC-VCH-01, the implementer must prepare a **GOLD** account, an **ACTIVE** voucher unused by that account, and a cart with an 800,000 VND merchandise subtotal. Data must be controlled so the test case does not depend on leftover state from a prior run.

An implementation procedure might include:

1. Create or select a test account with **GOLD** tier.
2. Create a voucher with the specified status, discount rate, and maximum cap.
3. Ensure the account has no existing voucher redemption record.
4. Create a cart with the exact merchandise subtotal to test.
5. Confirm the environment is running the right application version and configuration.
6. Run the test case, saving input data and observed results.
7. Delete or restore test data so subsequent runs have identical preconditions.

For time-dependent testing, have a way to control the clock or explicitly configure data timestamps. For concurrent testing, prepare a way to send requests nearly simultaneously and collect results from both. If the environment cannot reproduce preconditions, the test case may be marked **blocked**; do not record **fail** without evidence that the product behaved incorrectly.

### 4.3. Preserving Test Case Intent During Automation

When converting test cases into scripts, the designed conditions and expected results must be preserved. A script that checks only the HTTP response code while ignoring the voucher status or actual discount amount does not fulfill the test case's objective.

Clearly separate:

- Preparing data and preconditions.
- Performing actions or calling APIs.
- Verifying actual results against expected results.
- Collecting logs, transaction IDs, and evidence.
- Cleaning up or restoring data.

Scripts should be safe to re-run. If one run transitions a voucher to used state, the next run must recreate data or restore state in a controlled manner. Otherwise, results may vary solely due to execution order.

## 5. Execution and Result Feedback

During execution, the tester or automation system runs the test procedure/script in the prepared environment. Actual results are compared against the test case's expected results. Each run needs to store enough information so others can understand and reproduce the outcome.

Commonly used statuses:

- **Pass:** actual results satisfy expected results.
- **Fail:** there is evidence that actual results differ from expected results due to product behavior.
- **Blocked:** cannot run or conclude due to missing environment, data, access permissions, or dependencies.
- **Not run:** has not yet been executed in the test cycle.

When a test fails, record the application version, environment, data, reproduction steps, expected results, actual results, and relevant evidence. Defect reports should link to the corresponding test case and requirement. After a defect is fixed, re-run the test case to verify; also consider running related tests to detect regressions.

A **blocked** result must be treated differently from **fail**. For example, if a test payment service goes down, you cannot conclude the voucher logic is defective just because the test could not finish. Recording accurate statuses keeps reports truthful regarding the extent of testing performed.

## 6. End-to-End Traceability Across Activities

Traceability links the test basis to conditions, test cases, execution assets, and results. The goal is to answer three questions: which requirement is being tested, which test case verifies that requirement, and which test run proves verification took place.

For example, for the 500,000 VND threshold rule:

| Traceability Level | Example |
|---|---|
| Requirement | BR-VCH-02: merchandise subtotal must be from 500,000 VND |
| Test condition | CON-VCH-02: only accept orders meeting the threshold |
| Test case | TC-VCH-02: 499,999 VND rejected; TC-VCH-03: 500,000 VND accepted |
| Implementation asset | PROC-VCH-BOUNDARY and threshold verification script |
| Execution result | RUN-2026-001: status of each test case, version, environment, and evidence |
| Defect if any | BUG-123 linked to the failed test case and the run that detected it |

This linkage supports impact analysis when requirements change. If the threshold changes from 500,000 to 600,000 VND, the team can locate related conditions, test cases, and scripts to update. Traceability also helps uncover requirements lacking tests or test cases no longer tied to current needs.

Use stable identifiers rather than relying solely on display names. When a test case is modified or split, preserve history and update links so reviewers can understand the changes. Not every project needs the same tool; spreadsheets, test management systems, issue trackers, or repository links all work if information is consistent and searchable.

## 7. Example of Coordination Across the Three Activities

Suppose during execution, TC-VCH-03 with a merchandise subtotal of exactly 500,000 VND is rejected. How to handle it depends on the evidence:

1. **Check actual results and data.** Confirm the cart has exactly 500,000 VND in merchandise, no shipping fee added or subtracted, an eligible account tier, and an active, unused voucher.
2. **Check the procedure and script.** If data was prepared incorrectly, fix the implementation step and re-run. This is not yet evidence of a product defect.
3. **If data and actions are correct, check the requirement.** If the test basis clearly states "500,000 VND or more", the expectation of acceptance is grounded. If the requirement only says "minimum order 500,000 VND" without defining the calculation basis, clarify it in analysis.
4. **Log a defect if product behavior contradicts confirmed requirements.** Link the defect to the test case and requirement, along with data, reproduction steps, and evidence.
5. **Update the test suite when needed.** After the fix, re-run TC-VCH-03 and related boundary cases like TC-VCH-02. If the root cause reveals an unexamined data partition, add a test case in design.

This example shows execution results can surface issues at any link in the chain. A sound testing process lets you pinpoint whether the issue lies in requirements, design, setup, or product behavior before drawing conclusions.

## 8. Common Misconceptions

| Misconception | Consequence | How to Address |
|---|---|---|
| Treating analysis and design as one task | Test conditions and test cases get mixed; hard to spot unclear requirements | Record conditions to test separately from specific cases used to test them |
| Writing test cases without expected results | Executors have no basis to conclude pass/fail | Define observable outcomes and acceptance criteria for each case |
| Treating test implementation as just writing scripts | Overlooks data, environments, procedures, and re-runnability | Consider all assets needed for execution |
| Using one test case for all data partitions | Misses boundaries, exceptions, or business branches | Choose techniques matching condition structure and risk |
| Judging quality by test case count | May have many tests while missing critical requirements | Track requirement, condition, boundary, state, and risk coverage |
| Marking **fail** when environment is unavailable | Misreports product quality | Use **blocked** when unable to execute or conclude |
| Not maintaining traceability links | Hard to assess impact when requirements change | Link requirement IDs, conditions, test cases, runs, and defects |

## 9. Output Quality Checklist

Before moving from one activity to the next, you can use the following questions:

**After test analysis**
- Have relevant requirements and business rules been read and sourced?
- Are test conditions observable and verifiable?
- Have ambiguities, assumptions, and dependencies been recorded for confirmation?
- Have risks been assessed to guide testing depth?

**After test design**
- Does each test case have an objective, preconditions, inputs, execution steps, and expected results?
- Have key equivalence partitions, boundary values, condition combinations, and states been considered?
- Is the chosen coverage appropriate for the requirements and risks?
- Do test cases link back to requirements or test conditions?

**After test implementation**
- Can data and environments stably recreate preconditions?
- Do test procedures or scripts preserve the intent of the test cases?
- Are test suites and execution order aligned with objectives and dependencies?
- Are there mechanisms to collect evidence and clean up data after runs?

**After test execution**
- Does every executed case have a clear status and actual result?
- Do failed cases have sufficient reproduction details and defect links?
- Do blocked cases have clear causes and follow-up actions?
- Are bug fixes properly retested and evaluated for regressions?

## 10. Conclusion

Test analysis, test design, and test implementation/execution are sequential in purpose and continuous in feedback. Analysis produces test conditions from requirements and business rules. Design turns conditions into test cases with data and expected results. Implementation prepares procedures, scripts, suites, data, and environments for running. Execution provides evidence of actual behavior and feedback to improve earlier activities.

By maintaining clear output boundaries, applying suitable design techniques, and keeping end-to-end traceability, the team can explain why a test case exists, which risk it covers, and what execution results prove. That is the foundation for increasing meaningful coverage and delivering reliable quality assessments.
