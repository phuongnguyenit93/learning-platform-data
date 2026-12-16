# What Is Test Design and the Problem of Selecting Test Situations

Test design is the activity of transforming requirements, business rules, and system constraints into testable and evaluable situations. Each situation needs to clarify input data, initial conditions, actions to perform, and expected results. When linked to the corresponding requirements, the test suite also shows why a case was chosen and which parts of the product have been tested.

In software testing, test design helps answer three questions:

- **What needs to be tested?** Identify the conditions, rules, processing flows, and risks that need to be verified.
- **How should it be tested?** Choose the data, initial state, execution steps, and expected results.
- **How do we know whether enough of the important parts have been tested?** Track coverage, priority, and the relationships between requirements and test cases.

The goal is not to produce the largest number of test cases. The goal is to select a strong enough set of cases to detect meaningful defects within the limits of time, data, and test environments.

## 1. Where Does Test Design Sit Within Testing Activities?

Test design is part of the testing process, typically carried out after the team has understood the objectives and analyzed the test basis.

| Activity | Key Question | Typical Output |
|---|---|---|
| Test analysis | Which parts need to be tested? | Test conditions, rules, and risks |
| Test design | Which cases should be used to test? | Test cases, data, and expected results |
| Test preparation | What needs to be arranged to execute? | Test suites, procedures, data, and environments |
| Test execution | How does the actual system respond? | Pass/Fail results, evidence, and defects |

These activities can iterate when requirements change or when a test run uncovers unclear points. Even so, test conditions must be clearly distinguished from test cases:

- **Test condition** describes an aspect that needs to be verified, for example: the system only accepts a discount code when the order reaches the minimum value.
- **Test scenario** describes a flow or situation at a high level, for example: a customer applies a valid discount code at checkout.
- **Test case** concretizes the situation with preconditions, data, execution steps, and expected results.

A good test case is clear enough that another team member can execute it and understand the result without having to guess the business rules.

## 2. The Basis for Test Design

Test cases need to originate from a test basis, such as:

- Functional and non-functional requirements.
- User stories, acceptance criteria, and business rules.
- API specifications, data contracts, and data models.
- UI flows, process diagrams, and state transition diagrams.
- Past defects, user feedback, and operational constraints.

Before writing test cases, carefully read the conditions, applicable subjects, exceptions, and how the system responds. A requirement like "eligible orders can use a discount code" is not sufficient for accurate design without knowing what "eligible" means, whether the order value is calculated before or after shipping fees, at what exact time the code expires, and whether a user can reuse the code.

When information is unclear, record questions or assumptions and confirm them with the business authority. Do not turn an unconfirmed interpretation into an expected result on your own. Approved assumptions should be stored alongside the test cases or related documentation so executors and reviewers share the same understanding.

### Running Example: Applying a Discount Code

Suppose an online store's requirements specify:

1. The customer account must be active.
2. The merchandise value in the cart must be 500,000 VND or more.
3. The discount code must be active and within its validity period.
4. Each customer may use the code only once.
5. A valid code gives a 10% discount on the merchandise value; shipping fees are excluded from the discount calculation basis.

This is an illustrative set of rules to demonstrate how to design tests. In a real project, the team needs to confirm how cart value is calculated, the exact expiration cutoff time, and how the system handles multiple conditions failing simultaneously.

From the requirements above, test conditions can be identified such as account status, cart value, code status, code validity period, and code usage history. Each condition may require multiple test cases to check valid cases, invalid cases, and error-prone points.

## 3. Why Must Test Situations Be Selected?

A feature often has many inputs and states. If every combination is tried, the number of cases can grow very quickly. For example, just five conditions with two states each can already produce 32 combinations. As the number of conditions increases, testing all combinations is usually not feasible within the project timeline.

Therefore, test design needs to select representative cases based on:

- **Importance of the requirement:** core functionality, pricing calculation rules, access permissions, or critical data usually need priority.
- **Likelihood of defects:** new logic, complex processing, multi-component integrations, or frequently changing areas may carry high risk.
- **Impact severity:** defects that could cause financial loss, data exposure, data corruption, or operational disruption need to be examined early.
- **Diversity of inputs and states:** different value domains, boundary points, decision branches, and state transitions need appropriate representation.
- **Cost of testing:** data, environments, manual operations, and execution time all affect how many cases can be performed.

Intentional selection helps avoid two problems. The first is missing critical cases because only the happy path is tested. The second is creating many nearly duplicate test cases while the primary risks remain untested.

## 4. Common Techniques for Selecting Test Cases

No single technique fits every requirement. Choose techniques according to the structure of the rules and the types of defects to detect.

### 4.1. Equivalence Partitioning

Equivalence partitioning divides an input domain into groups where values within the same group are expected to be processed by the same rule. Instead of trying every value, the tester selects one or a few representative values from each partition.

For the minimum cart value condition of 500,000 VND, we can identify:

| Input Partition | Representative Example | Expected Result |
|---|---:|---|
| Less than 500,000 | 300,000 | Code not applied |
| 500,000 or more | 700,000 | Cart value condition met |

Other conditions can also be partitioned. For example, account status consists of an active partition and a locked partition; code status consists of an active partition and an inactive partition. When partitioning, ensure the partitions cover the relevant input domain and each partition has a clearly defined handling behavior. If a partition contains values with different behaviors, split the partition.

### 4.2. Boundary Value Analysis

Defects often appear at the boundary between two partitions, such as mistakenly using greater-than instead of greater-than-or-equal-to. Boundary value analysis focuses on values immediately below, exactly at, and immediately above the boundary.

With a threshold of 500,000 VND, the three values to test are:

| Value | Purpose | Expected Result |
|---:|---|---|
| 499,999 | Immediately below threshold | Code not applied |
| 500,000 | Exactly at threshold | Code applied |
| 500,001 | Immediately above threshold | Code applied |

If the data domain has a minimum or maximum value, also examine the outer boundaries of the valid domain. For code validity periods, clearly determine whether the start and end timestamps are inclusive or exclusive, then test immediately before, exactly at, and immediately after each milestone. The precision of time data (seconds, milliseconds, or days) must also match the specification.

### 4.3. Decision Tables

Decision tables are suitable when outcomes depend on multiple combined conditions. Each column represents a rule or a combination of conditions; rows record the conditions and corresponding actions.

For the discount code example, the condensed table below illustrates the case where all conditions pass and cases where one condition fails at a time:

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| Account is active? | Yes | No | Yes | Yes | Yes | Yes |
| Cart meets threshold? | Yes | Yes | No | Yes | Yes | Yes |
| Code is active? | Yes | Yes | Yes | No | Yes | Yes |
| Code is within validity period? | Yes | Yes | Yes | Yes | No | Yes |
| Code is unused? | Yes | Yes | Yes | Yes | Yes | No |
| Apply discount? | Yes | No | No | No | No | No |

This table generates test cases for the success flow and each rejection reason. It does not yet represent every combination where multiple conditions fail simultaneously. If business rules specify an error message priority order, or the system needs to handle those combinations specially, add corresponding columns and test cases. Do not assume the system must display a specific reason when the requirement has not defined it.

### 4.4. State Transition Testing

State transition testing suits features that have states and state transition rules, such as orders, accounts, support tickets, or approval workflows.

An order can go through the flow:

~~~text
Pending payment -> Paid -> Processing -> Shipped -> Completed
       |
       +-> Cancelled
~~~

From the state model, design tests to check:

- Whether each state can be reached under the right conditions.
- Whether each valid state transition is accepted.
- Whether invalid state transitions are rejected.
- Whether repeated events cause double updates or double charges.
- Whether data and side effects (notifications, payments, inventory) remain consistent after state transitions.

For example, once an order is completed, a request to transition back to "Processing" must be rejected if the business model does not allow it. Test cases should check both the final state and related side effects, rather than checking only the UI message.

### 4.5. Risk-Based Design

Risk-based testing uses risk levels to decide which cases need to be designed and executed first. Risk can be evaluated using two basic factors:

- **Likelihood:** are defects likely to arise in this feature or change?
- **Impact:** if a defect occurs, what are the consequences for users, data, finances, or operations?

A simple approach is to classify each risk as high, medium, or low based on these two factors, while clearly recording the rationale. For example:

| Risk | Likelihood / Impact | Test Priority |
|---|---|---|
| Discount code applied to an ineligible account | Medium / High | High |
| Code used twice and amount deducted incorrectly | Medium / High | High |
| Incorrect condition at cart value threshold | High / High | High |
| Code description text misaligned | Low / Low | Low |

Risk assessment helps allocate time sensibly, but it needs to be updated when there are changes in scope, data, architecture, or defect history. Low priority does not mean the case does not need testing; any decision to exclude or defer must have a rationale and be agreed upon.

## 5. Writing an Executable and Evaluable Test Case

A test case should contain enough information for someone else to re-execute it and compare results. Depending on the team's process, common fields include:

| Component | Content to Record |
|---|---|
| ID and name | Unique identifier and brief description of the situation |
| Requirement link | Requirement ID, acceptance criteria, or related rule |
| Objective / priority | What to verify and level of importance |
| Preconditions | Account state, existing data, configuration, and required permissions |
| Test data | Specific input values, including boundary data |
| Execution steps | Ordered actions to reproduce the situation |
| Expected result | State, data, messages, and effects to observe |
| Actual result | Recorded after execution, with evidence if needed |

The example below illustrates how to write a test case for the discount threshold:

**TC-VCH-01 — Apply code at the exact minimum threshold**

- **Related requirement:** Code applies only when cart merchandise value is 500,000 VND or more.
- **Preconditions:** Account is active; code is active, within validity period, and unused; cart is ready for checkout.
- **Data:** Merchandise value is 500,000 VND; 10% discount code; shipping fee calculated separately.
- **Execution steps:** Log in, add merchandise totaling 500,000 VND, enter the code, and view the checkout summary.
- **Expected result:** Code is accepted; discount amount is 50,000 VND; merchandise amount after discount is 450,000 VND; shipping fee is not discounted; code is recorded as used according to the rule.

Another test case can use the value 499,999 VND and expect the code to be rejected with the total amount undiscounted. During verification, observe stored data or API responses if they are reliable sources of confirmation; looking only at UI messages may not be enough to catch calculation or data-update defects.

### Expected Results Must Be Measurable

Phrases such as "system works properly", "displays reasonably", or "processes successfully" are usually too vague. Describe what can be observed or verified:

- Which status is returned or saved?
- What exact value must a field equal?
- Which record is created, updated, or left unchanged?
- Which message appears and under what conditions?
- Are there any side effects that must not occur, such as charging twice?

Expected results must derive from agreed requirements. If Pass/Fail criteria are not yet defined, the test case is not ready for reliable execution.

## 6. Traceability to Know What Has Been Tested

Test traceability links requirements to test conditions, test cases, and execution results. This linkage helps the team identify which requirements have no tests yet, which test cases need updating when requirements change, and which areas are affected by discovered defects.

Example of a condensed traceability matrix:

| Requirement | Test Condition | Illustrative Test Case |
|---|---|---|
| REQ-01: Account must be active | Valid and invalid accounts | TC-VCH-02, TC-VCH-03 |
| REQ-02: Cart from 500,000 VND | Below threshold, at threshold, above threshold | TC-VCH-04, TC-VCH-01, TC-VCH-05 |
| REQ-03: Code within validity period | Before, during, and after validity period | TC-VCH-06, TC-VCH-07 |
| REQ-04: One use per customer | Unused and already used | TC-VCH-08, TC-VCH-09 |

The IDs in the table are illustrative examples only. In a real project, use actual IDs from your requirements and test management systems. One requirement can link to multiple test cases; a single test case can also verify multiple requirements if that relationship is clear and does not make the test case overly complex.

A traceability matrix is useful in both directions:

- **From requirement to test case:** identify which requirements lack test cases.
- **From test case to requirement:** explain why a case exists and assess impact when requirements change.

When a requirement changes, review the related test cases, data, expected results, and priorities. When a test case is dropped or deferred, record the reason so reviewers understand the affected coverage area.

## 7. Evaluating Coverage and Design Quality

Coverage indicates which parts of the test basis are represented in the test suite. Depending on the system type, the team can track:

- **Requirement coverage:** proportion of requirements with at least one linked test case.
- **Condition and decision coverage:** important conditions or outcome branches have been tested.
- **Boundary value coverage:** necessary boundaries have test data.
- **State and state transition coverage:** states, valid transitions, and transitions to be rejected have been examined.
- **Risk coverage:** critical risks have corresponding verification measures.

Clearly define the denominator and scope before reporting a percentage. For example, "100% of requirements covered" is only meaningful when the in-scope requirement list is finalized and each link has an appropriate test case. A high percentage alone does not prove test suite quality: a requirement might be linked to an overly generic test case, vague expected results, or data that never touches defect-prone scenarios.

Design quality also depends on the accuracy of the test oracle (the basis for determining the right result), reproducibility, data independence, clarity, and defect-detection capability. Review whether test cases check the right rules, can be executed repeatedly, have measurable results, and provide distinct value compared to other cases.

## 8. Practical Test Design Workflow

The following workflow can be applied to a requirement or feature:

1. **Gather the test basis:** read requirements, acceptance criteria, rules, flows, and known defects.
2. **Clarify scope:** identify actors, data, preconditions, exceptions, and unspecified points.
3. **Extract test conditions:** turn requirements into observable and verifiable conditions.
4. **Assess risks:** examine likelihood and impact to determine priority order.
5. **Select techniques:** use equivalence partitioning, boundary values, decision tables, state transitions, or a combination of techniques.
6. **Write test cases:** record preconditions, data, execution steps, and specific expected results.
7. **Establish traceability:** link test cases to the corresponding requirements and test conditions.
8. **Review and update:** find missing cases, duplicates, unconfirmed assumptions, and unsuitable data; update when requirements change.

Before handing off the test suite, self-check:

- Does every in-scope requirement have appropriate test conditions and links?
- Are success flows, failure flows, and important exception cases included?
- Have thresholds, condition combinations, and risky state transitions been examined?
- Are data and preconditions sufficient to reproduce the situation?
- Are expected results specific, measurable, and aligned with business rules?
- Are priorities and the rationale for selecting cases clear?

## 9. Common Pitfalls

**Testing only the happy path:** The test suite may miss invalid inputs, improper permissions, missing data, and abnormal states. Proactively design relevant rejection and exception cases.

**Choosing data arbitrarily:** A few typical values are not enough to test rules with thresholds or multiple input classes. Identify equivalence partitions and boundary points before selecting data.

**Writing vague expected results:** Executors may evaluate the same outcome in different ways. Describe the state, values, and effects to verify.

**Ignoring traceability:** When requirements change, the team struggles to know which test cases are impacted and which parts remain untested. Maintain bidirectional links between requirements and test cases.

**Equating test case count with coverage:** Many repetitive cases can create a false sense of completeness while still missing critical rules. Evaluate against actual conditions, boundaries, decisions, states, and risks.

**Failing to update after changes:** Outdated test cases may no longer reflect desired behavior. Every requirement change should trigger a review of related links, data, and expected results.

## Conclusion

Test design transforms requirements and business rules into executable, evaluable, and traceable cases. Testers need to understand the test basis, identify conditions, choose suitable techniques, write measurable expected results, and prioritize by risk. A valuable test suite is one that intentionally covers critical behaviors, helping the team clearly see what has been tested and what still needs verification.
