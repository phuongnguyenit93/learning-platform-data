# Converting Each Feasible Rule into One or More Test Cases

A decision table represents the relationship between business conditions and actions the system must perform. Each rule column describes a combination of conditions along with its corresponding outcome. When converting a table into test cases, testers must determine whether that combination can occur, prepare data to trigger it, and describe expected results concretely enough to execute and evaluate.

The goal is to ensure **each feasible rule has at least one representative test case**, while adding more test cases when a rule requires multiple data sets, states, or execution paths for complete verification. Not every logical combination is a situation that can occur in the business domain; infeasible combinations must be identified and documented with reasons rather than turned into hypothetical test cases.

## 1. From decision tables to test cases

A decision table typically has three parts:

- **Conditions:** factors affecting the decision, usually expressed as Yes/No or categorical values.
- **Actions:** what the system must perform or must not perform.
- **Rules:** each column represents a condition combination and its corresponding set of actions.

For example, a store applies a discount code only when the account is valid, the cart reaches the threshold, the code is still valid, and the customer has not used the code yet. From this rule, the team can build a decision table, identify feasible columns, and then convert each column into test cases.

Three concepts must be distinguished:

| Concept | Role | Example |
|---|---|---|
| Condition combination | One way of combining condition values | Active account, cart meets threshold, code valid, unused |
| Feasible rule | Combination that can occur within business scope and has defined behavior | Customer meets all conditions to use code |
| Test case | Concrete procedure to trigger and verify the rule | Create active account, 600,000 VND cart, valid unused code, enter code and check discount amount |

A column in a decision table is not automatically a complete test case. That column only describes logic. A test case must add preconditions, concrete data, steps, expected results, and evidence to check.

## 2. Validating the decision table before creating test cases

If a decision table is not yet accurate, converting each column into test cases will produce a flawed test suite from the start. First, check:

1. Do the conditions originate from confirmed requirements or business rules?
2. Does each condition have clear, non-overlapping values?
3. Do the actions describe observable outcomes?
4. Do rule columns distinguish differing behaviors?
5. Have important combinations been covered?
6. Are there columns that cannot occur due to business constraints or system states?
7. Are there combinations with missing actions or multiple conflicting actions?
8. Do rules depend on precedence order?

### 2.1. Conditions must be testable

Conditions must be written in a way whose value can be determined before running the test. Examples:

- Is the account active?
- Does the merchandise value in the cart reach at least 500,000 VND?
- Is the discount code valid at verification time?
- Has the customer not used this code yet?

Avoid conditions like "valid customer?" if what "valid" includes is undefined. If a condition combines multiple independent rules, consider splitting it so the decision table expresses distinct cases.

### 2.2. Actions must describe outcomes

Actions should use verifiable verbs such as:

- Apply the discount amount.
- Reject the code and return a reason.
- Create a transaction record.
- Keep balance unchanged.
- Mark the code as used.
- Send a confirmation notification.

An action like "process appropriately" is not specific enough to serve as an expected result. It is necessary to know which data the system modifies, what it responds with, and which side effects are permitted.

## 3. Decision table example for discount codes

Suppose business requirements have confirmed the following rules:

1. Only active accounts may apply the code.
2. Merchandise value in the cart must be 500,000 VND or higher.
3. The discount code must be active and within its validity period.
4. Each customer may use the code only once.
5. When eligible, the system discounts 10% of merchandise value; shipping fees are not discounted.
6. If multiple conditions fail, the system reports the first reason in order: account, cart value, code validity, usage history.

The sixth condition defines the error-message priority order. If the business does not specify this order, do not invent it in test cases; the team needs to clarify behavior when multiple conditions fail simultaneously.

### 3.1. Decision table

The "—" symbol means the condition does not need to be considered to determine the rule in that column, because an earlier condition has already decided the outcome.

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Is account active? | Yes | No | Yes | Yes | Yes |
| Cart reaches 500,000 VND? | Yes | — | No | Yes | Yes |
| Code active and within validity? | Yes | — | — | No | Yes |
| Customer has not used code? | Yes | — | — | — | No |
| Apply 10% discount? | Yes | No | No | No | No |
| Rejection reason | — | Account | Cart value | Code invalid | Already used |

The rules are arranged in the agreed validation order. Consequently, each combination falls into exactly one column:

- R1: all conditions are met.
- R2: account is inactive, so later conditions do not decide the outcome.
- R3: account is active, but cart has not reached the threshold.
- R4: account and cart meet criteria, but code is no longer valid.
- R5: earlier conditions are met, but the customer has already used the code.

If a combination has multiple failing conditions simultaneously, priority order assigns it to the first failing rule. For example, a locked account with an expired code still belongs to R2 in this table. That is valid only when message priority order has been confirmed by requirements.

### 3.2. Each feasible rule produces a baseline test case

From the five columns above, five baseline test cases can be created:

| Test case | Rule | Key data and state | Expected result |
|---|---|---|---|
| TC-VCH-01 | R1 | Active account; cart 600,000 VND; valid code; unused | Apply 60,000 VND discount |
| TC-VCH-02 | R2 | Locked account; other data valid | Reject due to account |
| TC-VCH-03 | R3 | Active account; cart 499,000 VND; valid code; unused | Reject due to threshold not met |
| TC-VCH-04 | R4 | Active account; cart 600,000 VND; expired code; unused | Reject due to invalid code |
| TC-VCH-05 | R5 | Active account; cart 600,000 VND; valid code; already used | Reject due to code already used |

These test cases serve as initial representatives for each rule. They need to be written more completely before execution, especially preconditions and concrete data.

### 3.3. Detailed example of a test case

**TC-VCH-01 — Apply discount code when all conditions are met**

- **Related requirement:** 10% discount on merchandise value when account is active, cart reaches at least 500,000 VND, code is valid, and customer has not used the code.
- **Decision table rule:** R1.
- **Preconditions:** Account is active; code is active and within validity period; customer has no prior redemption transaction for this code; cart is eligible for checkout.
- **Data:** Merchandise value 600,000 VND; shipping fee 30,000 VND; discount rate 10%.
- **Execution steps:** Log in, add merchandise totaling 600,000 VND, enter code, confirm application, and view payment summary.
- **Expected result:** Code is accepted; discount amount is 60,000 VND; post-discount merchandise value is 540,000 VND; shipping fee remains 30,000 VND; total before other charges is 570,000 VND; code is marked used at the specified timing.
- **Evidence:** UI or API response, calculation breakdown, and code usage status in inspectable data.

This example shows that a table rule must be translated into concrete values and measurable outcomes. Do not just write "applied successfully", as doing so can miss bugs like miscalculating the discount amount or wrongly discounting the shipping fee.

## 4. When does one rule need multiple test cases?

Each feasible rule needs at least one representative test case. However, one test case is not always enough to verify all behavior belonging to that rule.

Multiple test cases may be needed when:

- A condition has multiple representative values or multiple ways to establish a state.
- A rule has limits requiring checks just below, right at, and just above the boundary.
- The same rule is executed across multiple channels, such as web UI, mobile app, and API.
- Multiple data types or configurations can alter processing.
- An action includes multiple effects requiring independent verification.
- Risk or defect history shows one representative is insufficient.
- Repeatability, concurrent requests, or retry after failure need to be tested.

### 4.1. One rule with multiple boundary values

R1 requires the cart to reach at least 500,000 VND. The baseline test case using 600,000 VND verifies the success flow inside the valid domain, but does not verify handling at the threshold.

Additional cases can be added:

| Test case | Cart value | Rule tested | Expected result |
|---|---:|---|---|
| TC-VCH-01A | 499,999 VND | R3 | Reject due to threshold not met |
| TC-VCH-01B | 500,000 VND | R1 | Accept |
| TC-VCH-01C | 500,001 VND | R1 | Accept |

These cases can be linked to R1 or R3 depending on the condition value, while clearly noting the boundary under test. They complement the representative test case and help detect comparison operator defects. When building a traceability matrix, a test case can link to a rule and a specific boundary objective.

### 4.2. One rule with multiple data types or execution channels

If the same rule R1 is executed via web and API, you can create:

- TC-VCH-01-WEB: apply code from checkout page.
- TC-VCH-01-API: send apply-code request via API.

Both test cases can use the same business conditions while verifying two execution paths. Outcomes must be consistent with each channel's contract. Do not create extra test cases merely for another channel if that channel is out of scope or has no distinct behavior to verify.

### 4.3. One rule with multiple actions

If a rule simultaneously applies a discount, updates total amount, marks the code used, and emits a confirmation event, a test case can check all actions in a single run. However, if effects can fail independently or require different evidence, add focused test cases for each effect.

For example, verifying that a code is marked used only after transaction completion may require a payment-failure scenario. That case belongs to a variant of the transaction-processing rule and needs its additional condition clearly described, rather than assuming the successful code-application test case covers it.

## 5. Identifying infeasible rules

Not every value combination in a decision table can occur. An infeasible rule is a combination that cannot appear in the valid business domain or valid system state.

Examples:

- An account cannot be simultaneously Active and Locked at the same time.
- An integer quantity cannot simultaneously be less than 1 and greater than or equal to 1.
- A code at the exact same timestamp cannot be both "expired" and "still valid" if time rules are unambiguously defined.
- A completed order cannot simultaneously be in Awaiting Payment status if the state model disallows it.

### 5.1. Distinguishing infeasible from currently unable to create data

A rule may be hard to set up in the test environment yet still valid from a business standpoint. For example, an account needing approval from two different roles. Creating data may require complex preparation, yet that does not make the rule infeasible.

Distinguish:

| Situation | Meaning | Handling |
|---|---|---|
| Logical contradiction | Conditions cannot be true simultaneously | Mark rule infeasible and record reason |
| Unable to create data currently | Rule can occur, but environment lacks data or permissions | Prepare fixtures, seed data, or ask environment owner for support |
| Rule unclear | Unknown whether combination is allowed | Send clarification question; do not lock test oracle yet |
| No defined action | Combination can occur, but requirements do not state what system must do | Add or confirm business rule |

Never mark a rule infeasible just because the team does not know how to create the data. Conversely, do not create test cases for a self-contradictory combination merely to match the column count in the table.

### 5.2. Documenting infeasible rules

An infeasible rule should have a separate ID or note in the decision table along with a verifiable reason.

Example:

| Rule | Condition combination | Status | Reason |
|---|---|---|---|
| R-IMP-01 | Account both active and locked | Infeasible | Two mutually exclusive statuses |
| R-IMP-02 | Quantity less than 1 and 1 or greater | Infeasible | Arithmetic conditions cannot both be true |
| R-IMP-03 | Account active, class open, seats available | Feasible | Valid data can be created |
| R-IMP-04 | Account locked, class open, seats available | Feasible | Locked account and open class with seats can be created |

If a rule is marked infeasible due to business constraints, there is no need to create an execution test case for that combination itself. However, the team may need to test data-protection or validation mechanisms to ensure an infeasible state cannot be created via API, import, or integration. That is a different testing objective and must have a corresponding requirement or risk.

## 6. Handling rules with don't care conditions

In a decision table, the "—" (don't care) symbol means that condition's value does not affect the chosen action in the rule under consideration. For example, if an account is locked, the system rejects the code immediately without checking whether the cart meets the threshold.

When converting a rule with "—" into a test case:

- Choose a valid, stable value for the don't care condition.
- Do not let an auxiliary condition accidentally trigger another branch before the primary condition.
- If precedence order affects the outcome, explicitly state the order in preconditions or objective.
- Create additional test cases when needed to verify that different values of the "—" condition do not alter behavior.

For example, for R2, a 600,000 VND cart, valid code, and unused status can be used to isolate the rejection cause as a locked account. If the goal is to test message priority, add a case where the account is locked and the code is also expired, and verify the system reports the account reason as required.

Do not treat "—" as data that does not need preparation. It only means the value does not decide that rule; actual test data must still be valid or controlled so the test can run.

## 7. Converting each column into test cases using a consistent process

You can follow these steps:

### Step 1: Assign an ID to each rule

Each column needs a stable ID such as R1, R2, or RULE-VOUCHER-01. This ID will be used in test cases, traceability matrices, and coverage reports.

### Step 2: Determine feasibility

Check whether the condition combination can occur within the same scope, timing, and state. If infeasible, record the reason and do not create an execution test case for that combination.

### Step 3: Determine expected actions

Read the column's action rows and convert them into concrete outcomes. Distinguish actions that must occur, actions that must not occur, and data that must remain unchanged.

### Step 4: Choose representative data

Choose specific data satisfying all conditions of the rule. For don't care conditions, select stable data to avoid affecting the outcome.

### Step 5: Define preconditions and state setup

Specify accounts, data, permissions, configurations, transaction history, and resource states needed. If a test depends on already-used or expired data, prepare that state in a repeatable manner.

### Step 6: Write execution steps and expected results

Steps must be clear enough for another team member to execute. Expected results must include responses, data changes, and important side effects.

### Step 7: Assess whether additional test cases are needed

Consider boundary values, multiple ways to generate data, execution channels, integration errors, concurrency, and risk level. If there is an additional independent verification goal, create a separate test case and link it to the same rule.

### Step 8: Trace and review

Link test cases to rule IDs, conditions, actions, and source requirements. Review to ensure every feasible rule is represented and no test case lacks an expected result.

## 8. Rule-to-test-case conversion template

A tracking table helps control conversion progress:

| Rule ID | Feasible? | Primary action | Baseline test case | Additional test cases | Status |
|---|---|---|---|---|---|
| R1 | Yes | Apply discount | TC-VCH-01 | TC-VCH-01A, 01B, 01C | Designed |
| R2 | Yes | Reject due to account | TC-VCH-02 | Check error priority if needed | Designed |
| R3 | Yes | Reject due to cart value | TC-VCH-03 | TC-VCH-03A at threshold | Designed |
| R4 | Yes | Reject due to invalid code | TC-VCH-04 | Before/after validity if needed | Designed |
| R5 | Yes | Reject due to already used | TC-VCH-05 | Duplicate or concurrent sends if needed | Designed |
| R6 | No | Not applicable | Not created | Not applicable | Has infeasibility reason |

R6 is only an illustrative example of a combination determined to be infeasible after review. In an actual table, do not fabricate R6 if it does not exist in the source decision table.

A complete test case can use this template:

| Field | Content |
|---|---|
| Test case ID | Unique ID |
| Rule ID | Rule column in the decision table |
| Requirement ID | Source requirement |
| Objective | Behavior to verify |
| Preconditions | Initial state and data |
| Test data | Specific values for each condition |
| Execution steps | Ordered operations |
| Expected result | Actions, response, data, and effects |
| Evidence | Observation source of outcomes |
| Related test cases | Additional cases for the same rule |

## 9. Evaluating rule coverage

Rule coverage can be calculated as the proportion of feasible rules that have at least one designed or executed test case, depending on reporting purpose.

\[
\text{Rule coverage} =
\frac{\text{Number of covered feasible rules}}
{\text{Total number of feasible rules in scope}}
\times 100\%
\]

State clearly whether design coverage or execution coverage is being measured:

- **Design coverage:** each feasible rule has been linked to at least one test case.
- **Execution coverage:** each feasible rule has been run with recorded results.

For example, if there are 5 feasible rules and 1 documented infeasible rule, the denominator is 5. If test cases have been created for all 5 rules but only 4 rules have been executed, design coverage is 100%, while execution coverage is 80%.

This percentage does not prove test case quality. A test case could be tagged to R1 while its data does not actually satisfy R1's conditions, or its expected result fails to check all actions. Therefore, when reviewing coverage, confirm:

- Test cases actually trigger the exact rule column.
- Data and preconditions match all conditions in the column.
- Actions are completely verified.
- Disallowed effects are also verified when meaningful.
- Infeasible rules have clear reasons and justification.
- Rules without test cases yet are logged as gaps.

## 10. Managing changes to the decision table

When requirements change, a decision table can change in many ways:

- Adding or removing a condition.
- Changing thresholds or condition values.
- Adding actions or changing outcomes.
- Changing priority order when multiple conditions fail.
- A previously infeasible combination becomes feasible.
- A feasible rule becomes no longer applicable.

When changes occur, identify affected columns, review data and expected results of related test cases, and update traceability links. Do not update only success test cases; rejection cases and error priority order may also be affected.

Maintain versions or change history for the decision table if it serves as a key basis for testing and acceptance. This helps the team explain why a test case was added, modified, or removed.

## 11. Common pitfalls

**Creating a test case for every combination without checking feasibility:** This produces impossible data and wastes time. Distinguish logical combinations from rules that can occur in the business domain.

**Missing a feasible rule:** A column can be forgotten when converting the table into test cases. Use Rule IDs and a tracking matrix to check every column.

**Testing only the primary action:** A test case may verify that a code is accepted yet omit the discount amount, persisted data, or usage state. Turn all relevant actions into observable criteria.

**Failing to specify values for "—" conditions:** Even though the condition does not decide the rule, the test still needs concrete data. Pick a stable value and document it in the test case.

**Ignoring priority order:** When multiple conditions fail, the system may return a reason different from expectations. Test priority order only when the business has defined it; if not, clarify it.

**Using one test case for all variants:** One baseline representative may not check boundaries, other channels, or independent effects. Add test cases when there is a separate verification goal or high risk.

**Equating design coverage with execution coverage:** Test case existence does not mean the rule has been run. Report the two metrics separately.

**Failing to update when the decision table changes:** Outdated rules can leave test cases no longer reflecting current requirements. Review affected Rule IDs and links after every change.

## Conclusion

Converting a decision table into test cases is the process of turning each rule column into a scenario with concrete data, preconditions, execution steps, and expected results. Each feasible rule needs at least one representative test case; variants in boundaries, execution channels, states, or risks may require additional test cases. Infeasible rules must be documented with reasons, and coverage must be measured separately for design and execution. By maintaining links among requirements, Rule IDs, and test cases, the team can demonstrate which rules have been verified and clearly expose remaining gaps.