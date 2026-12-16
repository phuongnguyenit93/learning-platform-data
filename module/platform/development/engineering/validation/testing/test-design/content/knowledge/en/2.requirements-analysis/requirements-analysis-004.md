# Turning Acceptance Criteria into Testable Conditions

## Objective

Acceptance criteria describe what must be true for a feature to be considered fit for need. A test case has value only when each important criterion is translated into observable conditions, deterministic input data, and clear expected results.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, this task bridges business requirements and test design: analyzing wording, identifying rules, choosing representative data, describing expected behavior, and keeping links from test cases back to source criteria. The service's goal is to turn requirements and business rules into test cases with clear inputs, expectations, and traceability. Techniques such as equivalence partitioning, boundary value analysis, decision tables, state transitions, and risk-based testing build meaningful coverage rather than merely increasing test case counts.

## 1. Distinguishing Acceptance Criteria from Test Conditions

Acceptance criteria answer the question: **What must happen for users or the business to accept the feature?** Test conditions express that answer in a verifiable form: **Under what circumstances, with what data, performing which action, and observing which outcome?**

For example, the criterion "a valid promo code is applied to the order" is not yet ready for test case writing. "Valid" may depend on expiration dates, customer segments, product categories, shipping addresses, or order totals. "Applied" also needs to clarify which monetary components change and what the UI displays.

A testable criterion typically contains the following components:

| Component | Question to Answer |
|---|---|
| Subject and scope | Who performs the action? Which feature, user type, or transaction type is in scope? |
| Preconditions | What data, state, or permissions must exist before the operation? |
| Trigger | What action does the user or system perform? |
| Decision rules | Which conditions cause the system to accept, reject, or pick a processing branch? |
| Observable outcomes | What screen content, data, state, message, or side effect must appear? |
| Limits and exceptions | What are the minimum/maximum values, effective period, and invalid cases? |

Not every criterion requires every component. However, if a missing detail alters the test outcome, that detail must be clarified before finalizing test cases.

## 2. Conversion Process

### Step 1: Identify Sources and Scope

Read related user stories, functional requirements, business rules, prototypes, or UI specifications. Record source IDs and versions to enable backward tracing when requirements change. Clarify which features are in scope, which roles are used, and which environment conditions are needed.

Do not add rules merely because they are common in other products. If documentation does not specify currency rounding, expiration time zones, or discount stacking order, log them as questions for confirmation.

### Step 2: Split Compound Criteria into Atomic Clauses

A criterion often bundles multiple rules joined by "and", "or", "if", or "unless". Split them into independently testable clauses while preserving their relationships.

For example: "Eligible customers can apply an unexpired code to domestic orders meeting the threshold; otherwise, the system displays the reason and keeps the shipping fee unchanged." This can be split into:

1. The system correctly identifies eligible customers.
2. The system verifies the code is active at the time of application.
3. The system verifies the shipping address scope.
4. The system compares the order value against the defined threshold.
5. When all conditions pass, shipping fee is waived.
6. When any condition fails, the code is rejected, the reason is displayed, and the shipping fee remains unchanged.

Splitting clauses helps expose undocumented branches and avoids long test cases that obscure which rule is being verified.

### Step 3: Normalize Using Given–When–Then

For each clause, restate it in three parts:

- **Given (Context):** initial state, data, permissions, and preconditions.
- **When (Action):** triggering operation or event.
- **Then (Outcome):** observable results, including related data and states.

Example: "Given an order has a domestic shipping address, eligible item value meeting the threshold, and an active code; When the customer applies the code; Then the order's shipping fee becomes 0 and the total is recalculated per published rules."

Given–When–Then standardizes context; it is not an excuse to omit concrete data. During test case design, replace phrases like "meeting the threshold" or "active" with explicit values, timestamps, and states.

### Step 4: Identify Input Variables and Outcomes to Observe

List factors that can alter the outcome. For a promo code, factors might include order value, address type, code status, customer segment, and application timestamp. For each factor, identify:

- Valid domain or possible states.
- Representative values for each case.
- Corresponding result when varying only that factor.
- Relationships with other factors—for example, one condition is evaluated only after a prior condition passes.

Also identify where outcomes are observed: UI messages, totals, order records, transaction states, or logged events. An expectation like "processed successfully" is usually too vague; specify which data changes and which data must remain untouched.

### Step 5: Select Appropriate Design Techniques

Choose techniques based on rule structure rather than habit. Criteria with numeric thresholds suit equivalence partitioning and boundary value analysis; combined conditions suit decision tables; state-dependent behavior suits state transition testing.

### Step 6: Write Test Cases and Attach Traceability Links

Each test case needs a unique ID, source criterion, preconditions, data, execution steps, and concrete expected results. Tag the criterion or rule ID onto the test case so that when requirements change, the team can locate tests requiring review.

## 3. End-to-End Example: Free Shipping Promo Code

Suppose the product team has confirmed the following illustrative rules:

- Code `SHIPFREE` applies only to domestic shipping addresses.
- Eligible merchandise value after per-item discounts must be at least 300,000 VND.
- The code must be within its validity period and the customer must belong to an allowed segment.
- When all conditions are met, the order's shipping fee is 0 and the total is recalculated.
- When conditions are not met, the system rejects the code, displays an appropriate reason, and keeps the current shipping fee unchanged.

These are hypothetical rules confirmed for this example. In real projects, use values and formulas from approved business documentation.

### 3.1. Rewriting Criteria into Test Conditions

| Criterion ID | Conditions | Action | Expected Result |
|---|---|---|---|
| AC-SHIP-01 | Domestic address; eligible item value at least 300,000 VND; code unexpired; eligible customer | Apply `SHIPFREE` | Code accepted, shipping fee becomes 0, total recalculated |
| AC-SHIP-02 | Eligible item value less than 300,000 VND | Apply `SHIPFREE` | Code rejected, message states order value threshold not met, shipping fee unchanged |
| AC-SHIP-03 | Shipping address outside domestic scope | Apply `SHIPFREE` | Code rejected, message states shipping scope ineligible, shipping fee unchanged |
| AC-SHIP-04 | Code expired or customer not in allowed segment | Apply `SHIPFREE` | Code rejected for the matching reason, shipping fee unchanged |

Criterion AC-SHIP-04 contains two distinct rejection causes. When their messages or handling differ, split them into two sub-criteria so they can be verified independently.

### 3.2. Applying Equivalence Partitioning and Boundary Values

Equivalence partitioning divides the input domain into groups whose values are expected to be handled identically. For the 300,000 VND threshold, there are two basic partitions:

- Ineligible: values less than 300,000 VND.
- Eligible: values equal to or greater than 300,000 VND.

Boundary value testing focuses on the transition point between the two partitions. Representative values should include:

| Eligible Merchandise Value | Purpose | Expected Result |
|---:|---|---|
| 299,999 VND | Immediately below threshold | Reject code for not meeting threshold |
| 300,000 VND | Exactly at threshold | Accept if remaining conditions pass |
| 300,001 VND | Immediately above threshold | Accept if remaining conditions pass |

These values assume currency is stored and calculated in whole VND. If the system supports fractional amounts, confirm precision and rounding rules before selecting boundary data. Beyond numeric boundaries, also test time boundaries such as just before, exactly at, and just after expiration if the validity rule specifies exact time precision.

### 3.3. Using Decision Tables for Combined Conditions

A decision table illustrates condition combinations and corresponding actions. In this example, any single failing condition causes the code to be rejected:

| Condition | Rule 1 | Rule 2 | Rule 3 | Rule 4 | Rule 5 |
|---|---:|---:|---:|---:|---:|
| Domestic address? | Yes | No | Yes | Yes | Yes |
| Value meets threshold? | Yes | Yes | No | Yes | Yes |
| Code unexpired? | Yes | Yes | Yes | No | Yes |
| Eligible customer? | Yes | Yes | Yes | Yes | No |
| **Result** | **Accept** | Reject | Reject | Reject | Reject |

The columns represent rules to verify each rejection cause. If business logic involves condition interactions—for instance, checking code expiration only after verifying the account—add rules to verify precedence and message content. Do not generate all combinations mechanically if some are impossible or add no coverage value; document the reason for any exclusions.

### 3.4. Using State Transitions When Criteria Describe a Lifecycle

If requirements specify what happens after a code is applied, model the states and transition events. For instance, under an additional confirmed rule, a code may transition from `Not Applied` to `Applied`; when the customer removes the code, it returns to `Not Applied`; when cart updates cause conditions to fail, the system moves to `No Longer Valid` and recalculates fees.

| Current State | Event | Condition | Expected State |
|---|---|---|---|
| Not Applied | Apply code | All conditions pass | Applied |
| Not Applied | Apply code | At least one condition fails | Not Applied; display rejection reason |
| Applied | Remove code | Code is currently applied | Not Applied; fee recalculated |
| Applied | Update cart | No longer meets conditions after update | No Longer Valid; fee recalculated |

The last two transitions apply only when product requirements define code removal and cart-update behavior. If acceptance criteria do not mention them, ask the business owner rather than assuming the system behaves this way.

## 4. From Test Conditions to Executable Test Cases

A good test case tells testers what to prepare, which actions to perform, and where to verify results. Use the following structure:

| Field | Content to Record |
|---|---|
| Test case ID | Unique, stable identifier |
| Requirement link | Source acceptance criterion, rule, or requirement ID |
| Objective | Behavior or rule being verified |
| Preconditions | Account, configuration, state, and initial data |
| Test data | Concrete input values, including boundary data if applicable |
| Execution steps | Repeatable sequential actions |
| Expected results | Exact messages, states, amounts, and data effects |
| Priority | Importance based on impact and likelihood |
| Evidence | Screenshots, logs, transaction IDs, or permitted verification queries |

Example test case:

**TC-SHIP-002 — Accept code at exact threshold**

- **Link:** AC-SHIP-01.
- **Objective:** Verify the order value condition uses greater-than-or-equal-to 300,000 VND.
- **Preconditions:** Customer belongs to an eligible segment; code `SHIPFREE` is active; domestic shipping address; initial shipping fee greater than 0.
- **Data:** Eligible merchandise value after per-item discounts is 300,000 VND.
- **Execution steps:** Open cart; enter code `SHIPFREE`; select apply code.
- **Expected results:** Code is accepted; shipping fee equals 0; total payable is recalculated per confirmed checkout rules; merchandise value is unaltered by the free-shipping action.
- **Evidence:** Order ID, screenshot of checkout summary, and shipping fee data after applying.

Expected results should be independently verifiable. "Shows success" is insufficient if the rule also requires total recalculation. Conversely, do not include details absent from requirements—such as tax calculation order, stacking with other codes, or exact message wording—unless confirmed.

## 5. Risk-Based Test Prioritization

Not all conditions have equal impact. When resources are limited, prioritize testing based on:

- **Impact:** how severely could a defect affect money, data loss, access control violations, or transaction disruption?
- **Likelihood:** is the rule used frequently, dependent on multiple systems, or prone to past defects?
- **Detectability and recoverability:** is a failure easy to miss, hard to trace, or hard to recover from?
- **Complexity:** are there many combined conditions, states, or external integrations?

For the free-shipping code, threshold checks and total calculation may take high priority because errors directly affect what customers pay. Expiration checks also warrant careful testing because they can depend on time and time zones. A defect affecting only message wording may carry lower priority, unless the message is legally mandated or critical for helping users resolve the error.

Document prioritization rationale so the team can adjust when impact or usage data changes. Prioritization does not replace traceability: low-risk criteria still need to be logged with an explicit testing decision.

## 6. Managing Ambiguities in Acceptance Criteria

An unclear criterion should never be turned into assumptions guessed by the test author. Record specific questions, testing impact, and confirmation owners. For example:

| Ambiguity | Question to Confirm | Why It Affects Testing |
|---|---|---|
| Order value before or after discount? | Is the 300,000 VND threshold calculated on list price or price after per-item discounts? | Changes boundary data and acceptance outcomes |
| Code validity period | Which time zone governs expiration, and is the exact expiration timestamp inclusive or exclusive? | Changes time-boundary test cases |
| Eligible customer | Which data field or rule defines customer segment? | Requires deterministic account data and state |
| Cart changes after applying code | Does the system retain, auto-remove, or require reapplying the code? | Determines state model and expected results |
| Rejection message | Are there distinct messages per rejection cause or one generic message? | Affects decision tables and UI verification |

Before receiving an answer, flag the criterion as unclear or blocked per project workflow. If an assumption is needed to continue analysis, record the assumption separately along with its owner and confirmation deadline; never present an assumption as an approved requirement.

## 7. Maintaining Traceability and Assessing Coverage

Bidirectional traceability answers two questions: which tests verify each acceptance criterion, and which requirement does each test case verify? A simple matrix looks like this:

| Acceptance Criteria | Test Condition | Test Case | Coverage Status |
|---|---|---|---|
| AC-SHIP-01 | Eligible, value at threshold | TC-SHIP-002 | Covered |
| AC-SHIP-01 | Eligible, value above threshold | TC-SHIP-003 | Covered |
| AC-SHIP-02 | Value immediately below threshold | TC-SHIP-001 | Covered |
| AC-SHIP-03 | Out-of-scope address | TC-SHIP-004 | Covered |
| AC-SHIP-04 | Expired code | TC-SHIP-005 | Covered |
| AC-SHIP-04 | Ineligible customer | TC-SHIP-006 | Covered |

Do not judge coverage by test case count alone. Evaluate at least the following dimensions:

1. **Criteria coverage:** is each criterion linked to one or more test cases?
2. **Decision-branch coverage:** are key acceptance and rejection outcomes verified?
3. **Data coverage:** are equivalence partitions and high-risk boundary values represented?
4. **State coverage:** are required states and state transitions verified?
5. **Risk coverage:** do high-impact flows have tests with appropriate priority?

When acceptance criteria change, use traceability links to identify test cases to modify, add, or remove. Also check test cases sharing the same underlying rule so a minor change does not silently break coverage elsewhere.

## 8. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using vague words like "fast", "valid", "easy to use" without definitions | Testers interpret differently | Convert into measurable thresholds, conditions, or observable behaviors; ask owners when rules are missing |
| Testing only the happy path | Misses rejection branches and anomalous data | Partition inputs, build decision tables, and choose meaningful negative cases |
| Picking random values near thresholds | May miss exact transition points | Test immediately below, at, and immediately above boundaries per data precision |
| Bundling multiple causes into one test case | Hard to pinpoint cause on failure | Split by decision condition while preserving links to source criteria |
| Writing only "success" as expected result | Unclear what must be verified | Specify messages, states, data, and related side effects |
| Assuming missing requirements | Test cases may verify the wrong rule | Log questions, assumptions, and confirmation status clearly |
| Failing to update links when requirements change | Old test cases keep running for the wrong purpose | Maintain the traceability matrix and review change impact |

## 9. Checklist Before Moving to Execution

- [ ] Every test case links to a source acceptance criterion or rule.
- [ ] Compound criteria have been decomposed into testable conditions.
- [ ] Preconditions, actions, and expected results are clearly articulated.
- [ ] Test data represents key equivalence partitions and boundary values.
- [ ] Important condition combinations and decision branches have been examined.
- [ ] Required states and state transitions have corresponding tests.
- [ ] Expected results state what to observe and are verifiable.
- [ ] Ambiguities and assumptions are logged for confirmation.
- [ ] Priorities reflect risk impact and likelihood.
- [ ] Traceability matrix shows which criteria are covered and which remain uncovered.

Once this checklist passes, the test suite can proceed to data preparation and execution. If source criteria remain ambiguous or lack decision rules, resolve open questions before treating test results as acceptance evidence.
